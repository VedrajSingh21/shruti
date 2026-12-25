"""Private dataset and acoustic-reference library.

Local SQLite BLOBs make audio and metadata publication/deletion transactional.
No file path or user-provided filename is used to locate an asset. The Hub
never synthesizes voices, trains models, or uploads audio to a provider.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import os
import re
import sqlite3
import uuid
import wave
from contextlib import contextmanager
from pathlib import Path
from statistics import fmean
from typing import Any

from ..store import utc

MAX_AUDIO_BYTES = 16 * 1024 * 1024
MAX_ANALYSIS_BYTES = 4 * 1024 * 1024
MAX_STORAGE_BYTES = 256 * 1024 * 1024
MAX_DURATION_SECONDS = 60
MAX_DATASETS = 100
MAX_SAMPLES = 200
MAX_PROFILES = 100
MAX_PROFILE_SAMPLES = 32
MAX_ANNOTATIONS = 200
MAX_COMPARISONS = 100
MAX_COMPARISON_BYTES = 4 * 1024 * 1024
SCHEMA_VERSION = 2
APPLICATION_ID = 0x53485248

SCHEMA = """
CREATE TABLE IF NOT EXISTS hub_datasets (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
    language TEXT NOT NULL, license_note TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hub_samples (
    id TEXT PRIMARY KEY, dataset_id TEXT NOT NULL REFERENCES hub_datasets(id) ON DELETE RESTRICT,
    name TEXT NOT NULL, source TEXT NOT NULL CHECK(source IN ('human','synthetic','unknown')),
    rights_confirmed INTEGER NOT NULL CHECK(rights_confirmed=1),
    rights_confirmed_at TEXT NOT NULL, transcript TEXT NOT NULL,
    sha256 TEXT NOT NULL, size_bytes INTEGER NOT NULL,
    duration_seconds REAL NOT NULL, sample_rate INTEGER NOT NULL, channels INTEGER NOT NULL,
    analysis_version TEXT NOT NULL, analysis_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL DEFAULT '{}', audio BLOB NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS hub_samples_dataset ON hub_samples(dataset_id);
CREATE TABLE IF NOT EXISTS hub_profiles (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
    sources_json TEXT NOT NULL, metrics_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hub_profile_sources (
    profile_id TEXT NOT NULL REFERENCES hub_profiles(id) ON DELETE CASCADE,
    sample_id TEXT NOT NULL REFERENCES hub_samples(id) ON DELETE RESTRICT,
    PRIMARY KEY (profile_id,sample_id)
);
CREATE INDEX IF NOT EXISTS hub_profile_sources_sample ON hub_profile_sources(sample_id);
CREATE TABLE IF NOT EXISTS hub_annotations (
    id TEXT PRIMARY KEY, sample_id TEXT NOT NULL REFERENCES hub_samples(id) ON DELETE CASCADE,
    start_seconds REAL NOT NULL, end_seconds REAL NOT NULL,
    label TEXT NOT NULL CHECK(label IN ('verified','rejected','unresolved')),
    notes TEXT NOT NULL, reviewer TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS hub_annotations_sample ON hub_annotations(sample_id);
CREATE TABLE IF NOT EXISTS hub_comparisons (
    id TEXT PRIMARY KEY, name TEXT NOT NULL,
    left_type TEXT NOT NULL CHECK(left_type IN ('sample','profile')), left_id TEXT NOT NULL,
    right_type TEXT NOT NULL CHECK(right_type IN ('sample','profile')), right_id TEXT NOT NULL,
    left_json TEXT NOT NULL, right_json TEXT NOT NULL, report_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hub_comparison_samples (
    comparison_id TEXT NOT NULL REFERENCES hub_comparisons(id) ON DELETE CASCADE,
    sample_id TEXT NOT NULL REFERENCES hub_samples(id) ON DELETE RESTRICT,
    PRIMARY KEY (comparison_id,sample_id)
);
CREATE TABLE IF NOT EXISTS hub_comparison_profiles (
    comparison_id TEXT NOT NULL REFERENCES hub_comparisons(id) ON DELETE CASCADE,
    profile_id TEXT NOT NULL REFERENCES hub_profiles(id) ON DELETE RESTRICT,
    PRIMARY KEY (comparison_id,profile_id)
);
CREATE INDEX IF NOT EXISTS hub_compare_samples_ref ON hub_comparison_samples(sample_id);
CREATE INDEX IF NOT EXISTS hub_compare_profiles_ref ON hub_comparison_profiles(profile_id);
"""

_DATASETS = """
    SELECT d.*,
        (SELECT COUNT(*) FROM hub_samples s WHERE s.dataset_id=d.id) AS sample_count
    FROM hub_datasets d
"""

_SAMPLES = """
    SELECT id,dataset_id,name,source,rights_confirmed,rights_confirmed_at,sha256,
        size_bytes AS bytes,duration_seconds,sample_rate,channels,analysis_version,
        (length(transcript)>0) AS transcript_present,provenance_json,created_at
    FROM hub_samples
"""


def _text(value: str, field: str, limit: int, *, required: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    value = value.strip()
    if len(value) > limit or "\x00" in value:
        raise ValueError(f"{field} is invalid or exceeds {limit} characters")
    if required and not value:
        raise ValueError(f"{field} is required")
    return value


def _identifier(value: str, kind: str) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{32}", value) is None:
        raise LookupError(f"{kind} not found")
    return value


def _new_id() -> str:
    return uuid.uuid4().hex


def _number(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Expected a finite number")
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError("Expected a finite number") from exc
    if not math.isfinite(value):
        raise ValueError("Expected a finite number")
    return value


def _json(value: Any) -> str:
    try:
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        raise ValueError("Invalid analysis JSON") from exc


def _wav_metadata(raw: bytes) -> tuple[float, int, int]:
    # Defense in depth: the server runs its richer PCM analyzer first.
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_AUDIO_BYTES:
        raise ValueError("Audio must be a bounded WAV recording")
    if raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise ValueError("Audio must use RIFF/WAVE PCM")
    try:
        with wave.open(io.BytesIO(raw), "rb") as reader:
            channels, rate = reader.getnchannels(), reader.getframerate()
            width, frames = reader.getsampwidth(), reader.getnframes()
            if (
                channels not in (1, 2)
                or not 8000 <= rate <= 48000
                or width not in (1, 2, 3, 4)
                or not 0 < frames <= rate * MAX_DURATION_SECONDS
                or reader.getcomptype() != "NONE"
            ):
                raise ValueError("Unsupported or oversized PCM recording")
            frame_bytes = channels * width
            if len(reader.readframes(frames)) != frames * frame_bytes:
                raise ValueError("Truncated PCM recording")
    except (wave.Error, EOFError, OverflowError, OSError) as exc:
        raise ValueError("Invalid PCM WAV recording") from exc
    return frames / rate, rate, channels


def _validate_analysis(
    analysis: dict, duration: float, rate: int, channels: int
) -> tuple[str, str]:
    if not isinstance(analysis, dict) or not isinstance(analysis.get("metrics"), dict):
        raise ValueError("Acoustic analysis is required")
    version = _text(analysis.get("version"), "Analysis version", 80, required=True)
    if (
        abs(_number(analysis.get("duration_seconds")) - duration) > 0.01
        or isinstance(analysis.get("sample_rate"), bool)
        or analysis.get("sample_rate") != rate
        or isinstance(analysis.get("channels"), bool)
        or analysis.get("channels") != channels
    ):
        raise ValueError("Analysis metadata does not match the recording")
    encoded = _json(analysis)
    if len(encoded.encode("utf-8")) > MAX_ANALYSIS_BYTES:
        raise ValueError("Acoustic analysis exceeds storage limit")
    return version, encoded


def _dataset_row(row: sqlite3.Row) -> dict:
    return {**dict(row), "visibility": "private"}


def _sample_row(row: sqlite3.Row) -> dict:
    result = dict(row)
    result["rights_confirmed"] = bool(result["rights_confirmed"])
    result["transcript_present"] = bool(result["transcript_present"])
    result["provenance"] = json.loads(result.pop("provenance_json")) or {"origin": "upload"}
    result["visibility"] = "private"
    return result


class HubDB:
    """Versioned, local, consent-attested dataset storage.

    A rights attestation is recorded, not independently verified by Shruti.
    Profiles are descriptive acoustic summaries, not voice clones or identity
    models. Removing an asset is blocked while a profile references it.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.path.is_symlink():
            raise ValueError("Hub database cannot be a symbolic link")
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            if not self.path.is_file():
                raise ValueError("Hub database must be a regular file") from None
        else:
            os.close(fd)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass
        with self.connect() as db:
            app_id = db.execute("PRAGMA application_id").fetchone()[0]
            version = db.execute("PRAGMA user_version").fetchone()[0]
            tables = {
                row[0]
                for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                )
            }
            if (
                app_id not in (0, APPLICATION_ID)
                or version not in (0, 1, SCHEMA_VERSION)
                or (tables and "hub_datasets" not in tables)
            ):
                raise ValueError("Unsupported or unrelated Hub database")
            db.executescript(SCHEMA)
            # Version 1 introduced a private Hub; version 2 adds provenance
            # and immutable comparison history without discarding existing assets.
            columns = {row[1] for row in db.execute("PRAGMA table_info(hub_samples)")}
            if "provenance_json" not in columns:
                db.execute(
                    "ALTER TABLE hub_samples ADD COLUMN provenance_json TEXT NOT NULL DEFAULT '{}'"
                )
            db.execute(f"PRAGMA application_id={APPLICATION_ID}")
            db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA secure_delete=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _get_dataset(db, dataset_id: str) -> dict:
        did = _identifier(dataset_id, "Dataset")
        row = db.execute(_DATASETS + " WHERE d.id=?", (did,)).fetchone()
        if row is None:
            raise LookupError("Dataset not found")
        return _dataset_row(row)

    @staticmethod
    def _get_sample(db, sample_id: str) -> dict:
        sid = _identifier(sample_id, "Sample")
        row = db.execute(_SAMPLES + " WHERE id=?", (sid,)).fetchone()
        if row is None:
            raise LookupError("Sample not found")
        return _sample_row(row)

    def datasets(self) -> list[dict]:
        with self.connect() as db:
            return [
                _dataset_row(row)
                for row in db.execute(_DATASETS + " ORDER BY d.created_at DESC,d.id DESC")
            ]

    def create_dataset(
        self,
        name: str,
        description: str = "",
        language: str = "und",
        license_note: str = "Private / not licensed for redistribution",
    ) -> dict:
        name = _text(name, "Dataset name", 100, required=True)
        description = _text(description, "Description", 1000)
        language = _text(language, "Language", 40, required=True)
        license_note = _text(license_note, "License note", 500, required=True)
        did = _new_id()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT COUNT(*) FROM hub_datasets").fetchone()[0] >= MAX_DATASETS:
                raise ValueError("Private dataset limit reached")
            db.execute(
                "INSERT INTO hub_datasets VALUES (?,?,?,?,?,?)",
                (did, name, description, language, license_note, utc()),
            )
            return self._get_dataset(db, did)

    def dataset(self, did: str) -> dict:
        with self.connect() as db:
            result = self._get_dataset(db, did)
            result["samples"] = [
                _sample_row(row)
                for row in db.execute(
                    _SAMPLES + " WHERE dataset_id=? ORDER BY created_at DESC,id DESC", (did,)
                )
            ]
            return result

    def delete_dataset(self, did: str) -> None:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            result = self._get_dataset(db, did)
            if result["sample_count"]:
                raise ValueError("Remove this dataset's samples before deleting it")
            db.execute("DELETE FROM hub_datasets WHERE id=?", (did,))

    def samples(self, did: str | None = None) -> list[dict]:
        with self.connect() as db:
            if did is not None:
                self._get_dataset(db, did)
            sql = _SAMPLES + (" WHERE dataset_id=?" if did is not None else "")
            params = (did,) if did is not None else ()
            return [
                _sample_row(row)
                for row in db.execute(sql + " ORDER BY created_at DESC,id DESC", params)
            ]

    @staticmethod
    def _sample_detail(db, sid: str) -> dict:
        result = HubDB._get_sample(db, sid)
        extra = db.execute(
            "SELECT transcript,analysis_json FROM hub_samples WHERE id=?", (sid,)
        ).fetchone()
        result["transcript"] = extra["transcript"]
        result["analysis"] = json.loads(extra["analysis_json"])
        result["annotations"] = [
            dict(row)
            for row in db.execute(
                """SELECT * FROM hub_annotations WHERE sample_id=?
                   ORDER BY start_seconds,end_seconds,created_at,id""",
                (sid,),
            )
        ]
        return result

    def sample(self, sid: str) -> dict:
        with self.connect() as db:
            return self._sample_detail(db, sid)

    def add_sample(
        self,
        dataset_id: str,
        name: str,
        raw: bytes,
        analysis: dict,
        *,
        source: str = "unknown",
        rights_confirmed: bool = False,
        transcript: str = "",
        provenance: dict | None = None,
    ) -> dict:
        if rights_confirmed is not True:
            raise ValueError("Confirm consent and the right to use this recording privately")
        if source not in ("human", "synthetic", "unknown"):
            raise ValueError("Unknown recording source")
        provenance = {"origin": "upload"} if provenance is None else provenance
        if not isinstance(provenance, dict):
            raise ValueError("Invalid recording provenance")
        if provenance in ({"origin": "upload"}, {"origin": "local_upload"}):
            pass
        elif set(provenance) == {"origin", "run_id"} and provenance["origin"] in (
            "research_ledger",
            "research_run",
        ):
            try:
                _identifier(provenance["run_id"], "Run")
            except LookupError as exc:
                raise ValueError("Invalid research run provenance") from exc
        else:
            raise ValueError("Unsupported recording provenance")
        name = _text(name, "Sample name", 100, required=True)
        transcript = _text(transcript, "Transcript", 4000)
        duration, rate, channels = _wav_metadata(raw)
        version, analysis_json = _validate_analysis(analysis, duration, rate, channels)
        added_bytes = (
            len(raw) + len(analysis_json.encode("utf-8")) + len(transcript.encode("utf-8"))
        )
        sid = _new_id()
        now = utc()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._get_dataset(db, dataset_id)
            count, total = db.execute(
                """SELECT COUNT(*),COALESCE(SUM(length(audio) + length(CAST(analysis_json AS BLOB))
                + length(CAST(transcript AS BLOB))),0) FROM hub_samples"""
            ).fetchone()
            if (
                count >= MAX_SAMPLES
                or total + self._derived_bytes(db) + added_bytes > MAX_STORAGE_BYTES
            ):
                raise ValueError("Private audio and analysis storage limit reached")
            db.execute(
                """INSERT INTO hub_samples
                (id,dataset_id,name,source,rights_confirmed,rights_confirmed_at,transcript,
                 sha256,size_bytes,duration_seconds,sample_rate,channels,analysis_version,
                 analysis_json,provenance_json,audio,created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    sid,
                    dataset_id,
                    name,
                    source,
                    1,
                    now,
                    transcript,
                    hashlib.sha256(raw).hexdigest(),
                    len(raw),
                    duration,
                    rate,
                    channels,
                    version,
                    analysis_json,
                    _json(provenance),
                    raw,
                    now,
                ),
            )
            return self._sample_detail(db, sid)

    def read_audio(self, sid: str) -> bytes:
        _identifier(sid, "Sample")
        with self.connect() as db:
            row = db.execute(
                "SELECT audio,sha256,size_bytes FROM hub_samples WHERE id=?", (sid,)
            ).fetchone()
            if row is None:
                raise LookupError("Sample not found")
            raw = row["audio"]
            if len(raw) != row["size_bytes"] or len(raw) > MAX_AUDIO_BYTES:
                raise ValueError("Stored audio integrity check failed")
            if hashlib.sha256(raw).hexdigest() != row["sha256"]:
                raise ValueError("Stored audio digest does not match")
            return raw

    def delete_sample(self, sid: str) -> None:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._get_sample(db, sid)
            if db.execute(
                "SELECT 1 FROM hub_profile_sources WHERE sample_id=? LIMIT 1", (sid,)
            ).fetchone():
                raise ValueError("Delete referencing acoustic profiles before removing this sample")
            if db.execute(
                "SELECT 1 FROM hub_comparison_samples WHERE sample_id=? LIMIT 1", (sid,)
            ).fetchone():
                raise ValueError("Delete referencing comparisons before removing this sample")
            # Annotations cascade; WAV BLOB, transcript and analysis delete transactionally.
            db.execute("DELETE FROM hub_samples WHERE id=?", (sid,))

    @staticmethod
    def _profile_row(row: sqlite3.Row) -> dict:
        result = dict(row)
        result["sources"] = json.loads(result.pop("sources_json"))
        result["metrics"] = json.loads(result.pop("metrics_json"))
        result["kind"] = "acoustic_reference"
        result["sample_count"] = len(result["sources"])
        result["aggregation"] = (
            "Unweighted arithmetic mean across recordings; count is metric-specific."
        )
        result["visibility"] = "private"
        return result

    @staticmethod
    def _get_profile(db, pid: str) -> dict:
        _identifier(pid, "Profile")
        row = db.execute("SELECT * FROM hub_profiles WHERE id=?", (pid,)).fetchone()
        if row is None:
            raise LookupError("Profile not found")
        return HubDB._profile_row(row)

    def profiles(self) -> list[dict]:
        with self.connect() as db:
            return [
                self._profile_row(row)
                for row in db.execute("SELECT * FROM hub_profiles ORDER BY created_at DESC,id DESC")
            ]

    def profile(self, pid: str) -> dict:
        with self.connect() as db:
            return self._get_profile(db, pid)

    def create_profile(self, name: str, sample_ids: list[str], description: str = "") -> dict:
        name = _text(name, "Profile name", 100, required=True)
        description = _text(description, "Description", 1000)
        if not isinstance(sample_ids, list) or not 1 <= len(sample_ids) <= MAX_PROFILE_SAMPLES:
            raise ValueError(f"Select one to {MAX_PROFILE_SAMPLES} samples")
        ids = [_identifier(sid, "Sample") for sid in sample_ids]
        if len(set(ids)) != len(ids):
            raise ValueError("Profile samples must be unique")
        pid = _new_id()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT COUNT(*) FROM hub_profiles").fetchone()[0] >= MAX_PROFILES:
                raise ValueError("Private profile limit reached")
            sources = []
            by_metric: dict[str, list[float]] = {}
            versions = set()
            config_digests = set()
            for sid in ids:
                s = self._get_sample(db, sid)
                analysis = json.loads(
                    db.execute(
                        "SELECT analysis_json FROM hub_samples WHERE id=?", (sid,)
                    ).fetchone()[0]
                )
                versions.add(s["analysis_version"])
                config = analysis.get("config", analysis.get("settings", {}))
                # The implemented analyzer selects a silence threshold per
                # recording. Preserve that exact threshold in provenance while
                # comparing fixed method configuration, not adaptive outcomes.
                fixed_config = dict(config) if isinstance(config, dict) else config
                if isinstance(fixed_config, dict):
                    fixed_config.pop("silence_threshold_dbfs", None)
                config_digests.add(hashlib.sha256(_json(fixed_config).encode("utf-8")).hexdigest())
                sources.append(
                    {
                        "sample_id": sid,
                        "dataset_id": s["dataset_id"],
                        "name": s["name"],
                        "sha256": s["sha256"],
                        "source": s["source"],
                        "analysis_version": s["analysis_version"],
                        "duration_seconds": s["duration_seconds"],
                        "sample_rate": s["sample_rate"],
                        "channels": s["channels"],
                        "metrics": analysis["metrics"],
                        "settings": config,
                        "provenance": s["provenance"],
                    }
                )
                scalar_metrics = {**analysis["metrics"], "duration_seconds": s["duration_seconds"]}
                for key, value in scalar_metrics.items():
                    if not isinstance(value, (int, float)) or isinstance(value, bool):
                        continue
                    try:
                        numeric = _number(value)
                    except ValueError:
                        continue
                    by_metric.setdefault(key, []).append(numeric)
            if len(versions) != 1 or len(config_digests) != 1:
                raise ValueError("Profile requires the same acoustic analysis version and settings")
            metrics = {
                key: {
                    "mean": fmean(values),
                    "min": min(values),
                    "max": max(values),
                    "count": len(values),
                }
                for key, values in sorted(by_metric.items())
            }
            sources_json, metrics_json = _json(sources), _json(metrics)
            self._reserve_derived(db, len(sources_json.encode()) + len(metrics_json.encode()))
            db.execute(
                "INSERT INTO hub_profiles VALUES (?,?,?,?,?,?)",
                (pid, name, description, sources_json, metrics_json, utc()),
            )
            db.executemany(
                "INSERT INTO hub_profile_sources VALUES (?,?)",
                ((pid, sid) for sid in ids),
            )
            return self._get_profile(db, pid)

    def delete_profile(self, pid: str) -> None:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._get_profile(db, pid)
            if db.execute(
                "SELECT 1 FROM hub_comparison_profiles WHERE profile_id=? LIMIT 1", (pid,)
            ).fetchone():
                raise ValueError("Delete referencing comparisons before removing this profile")
            db.execute("DELETE FROM hub_profiles WHERE id=?", (pid,))

    def annotate(
        self,
        sid: str,
        start_seconds: float,
        end_seconds: float,
        label: str,
        notes: str = "",
        reviewer: str = "",
    ) -> dict:
        if label not in ("verified", "rejected", "unresolved"):
            raise ValueError("Unknown manual annotation label")
        notes = _text(notes, "Annotation notes", 1000)
        reviewer = _text(reviewer, "Reviewer alias", 80, required=True)
        start, end = _number(start_seconds), _number(end_seconds)
        aid = _new_id()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            sample = self._get_sample(db, sid)
            if not 0 <= start < end <= sample["duration_seconds"] + 1e-9:
                raise ValueError("Annotation interval must be within the audio")
            if (
                db.execute(
                    "SELECT COUNT(*) FROM hub_annotations WHERE sample_id=?", (sid,)
                ).fetchone()[0]
                >= MAX_ANNOTATIONS
            ):
                raise ValueError("Sample annotation limit reached")
            db.execute(
                "INSERT INTO hub_annotations VALUES (?,?,?,?,?,?,?,?)",
                (
                    aid,
                    sid,
                    start,
                    min(end, sample["duration_seconds"]),
                    label,
                    notes,
                    reviewer,
                    utc(),
                ),
            )
            return dict(db.execute("SELECT * FROM hub_annotations WHERE id=?", (aid,)).fetchone())

    def delete_annotation(self, aid: str) -> None:
        _identifier(aid, "Annotation")
        with self.connect() as db:
            if not db.execute("DELETE FROM hub_annotations WHERE id=?", (aid,)).rowcount:
                raise LookupError("Annotation not found")

    @staticmethod
    def _derived_bytes(db) -> int:
        return db.execute(
            """SELECT
                COALESCE((SELECT SUM(length(CAST(sources_json AS BLOB)) + length(CAST(metrics_json AS BLOB)))
                          FROM hub_profiles),0)
                + COALESCE((SELECT SUM(length(CAST(left_json AS BLOB)) + length(CAST(right_json AS BLOB))
                          + length(CAST(report_json AS BLOB))) FROM hub_comparisons),0)
            """
        ).fetchone()[0]

    @staticmethod
    def _reserve_derived(db, size: int):
        total = db.execute(
            """SELECT COALESCE(SUM(length(audio) + length(CAST(analysis_json AS BLOB))
                + length(CAST(transcript AS BLOB))),0) FROM hub_samples"""
        ).fetchone()[0]
        if total + HubDB._derived_bytes(db) + size > MAX_STORAGE_BYTES:
            raise ValueError("Private Hub storage limit reached")

    def validate_dataset(self, did: str) -> dict:
        """Recheck file integrity and saved metadata, not rights or spoken meaning."""
        with self.connect() as db:
            db.execute("BEGIN")
            dataset = self._get_dataset(db, did)
            count = dataset["sample_count"]
            source_counts = {"human": 0, "synthetic": 0, "unknown": 0}
            sample_rates: dict[str, int] = {}
            channels: dict[str, int] = {}
            digests: dict[str, int] = {}
            versions: set[str] = set()
            duration, size, missing_transcripts, failures = 0.0, 0, 0, []
            for row in db.execute("SELECT * FROM hub_samples WHERE dataset_id=?", (did,)):
                sid = row["id"]
                source_counts[row["source"]] += 1
                rate, channel = str(row["sample_rate"]), str(row["channels"])
                sample_rates[rate] = sample_rates.get(rate, 0) + 1
                channels[channel] = channels.get(channel, 0) + 1
                digests[row["sha256"]] = digests.get(row["sha256"], 0) + 1
                versions.add(row["analysis_version"])
                duration += row["duration_seconds"]
                size += row["size_bytes"]
                missing_transcripts += not bool(row["transcript"])
                try:
                    raw = row["audio"]
                    if (
                        len(raw) != row["size_bytes"]
                        or hashlib.sha256(raw).hexdigest() != row["sha256"]
                    ):
                        raise ValueError("Digest or byte count mismatch")
                    observed_duration, observed_rate, observed_channels = _wav_metadata(raw)
                    if (
                        abs(observed_duration - row["duration_seconds"]) > 1e-9
                        or observed_rate != row["sample_rate"]
                        or observed_channels != row["channels"]
                    ):
                        raise ValueError("Recording metadata mismatch")
                    version, _ = _validate_analysis(
                        json.loads(row["analysis_json"]),
                        observed_duration,
                        observed_rate,
                        observed_channels,
                    )
                    if version != row["analysis_version"]:
                        raise ValueError("Analysis version mismatch")
                except (ValueError, TypeError):
                    failures.append(sid)
            annotated_samples = db.execute(
                """SELECT COUNT(DISTINCT a.sample_id) FROM hub_annotations a
                    JOIN hub_samples s ON s.id=a.sample_id WHERE s.dataset_id=?""",
                (did,),
            ).fetchone()[0]
            duplicate_groups = sum(n > 1 for n in digests.values())
            warnings = [
                "Technical validation does not establish transcript correctness, speaker identity, or consent."
            ]
            if not count:
                warnings.append("There are no samples to validate.")
            if failures:
                warnings.append("Some saved audio or metadata failed integrity checks.")
            if duplicate_groups:
                warnings.append("Exact duplicate audio digests exist in this dataset.")
            return {
                "dataset_id": did,
                "sample_count": count,
                "duration_seconds": duration,
                "bytes": size,
                "source_counts": source_counts,
                "sample_rate_counts": sample_rates,
                "channel_counts": channels,
                "analysis_versions": sorted(versions),
                "duplicate_sha256_groups": duplicate_groups,
                "duplicate_samples": sum(n - 1 for n in digests.values()),
                "missing_transcripts": missing_transcripts,
                "annotated_samples": annotated_samples,
                "validated_samples": count - len(failures),
                "invalid_sample_ids": failures,
                "valid": bool(count and not failures),
                "warnings": warnings,
                "scope": "technical_integrity_only",
            }

    @staticmethod
    def _comparison_row(row: sqlite3.Row) -> dict:
        result = dict(row)
        result["visibility"] = "private"
        if "report_json" in result:
            result["left"] = json.loads(result.pop("left_json"))
            result["right"] = json.loads(result.pop("right_json"))
            result["report"] = json.loads(result.pop("report_json"))
        return result

    def create_comparison(
        self, name: str, left_type: str, left_id: str, right_type: str, right_id: str, report: dict
    ) -> dict:
        name = _text(name, "Comparison name", 100, required=True)
        if not isinstance(report, dict) or not report:
            raise ValueError("A calculated comparison report is required")
        cid = _new_id()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT COUNT(*) FROM hub_comparisons").fetchone()[0] >= MAX_COMPARISONS:
                raise ValueError("Private comparison limit reached")
            refs: dict[str, set[str]] = {"sample": set(), "profile": set()}

            def snapshot(kind, identifier):
                if kind not in refs:
                    raise ValueError("Comparison references must be samples or acoustic profiles")
                if kind == "sample":
                    result = self._get_sample(db, identifier)
                else:
                    result = self._get_profile(db, identifier)
                refs[kind].add(identifier)
                return {"type": kind, **result}

            left = snapshot(left_type, left_id)
            right = snapshot(right_type, right_id)
            left_json, right_json, report_json = _json(left), _json(right), _json(report)
            size = sum(len(value.encode("utf-8")) for value in (left_json, right_json, report_json))
            if size > MAX_COMPARISON_BYTES:
                raise ValueError("Comparison exceeds storage limit")
            self._reserve_derived(db, size)
            db.execute(
                "INSERT INTO hub_comparisons VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    cid,
                    name,
                    left_type,
                    left_id,
                    right_type,
                    right_id,
                    left_json,
                    right_json,
                    report_json,
                    utc(),
                ),
            )
            db.executemany(
                "INSERT INTO hub_comparison_samples VALUES (?,?)",
                ((cid, sid) for sid in refs["sample"]),
            )
            db.executemany(
                "INSERT INTO hub_comparison_profiles VALUES (?,?)",
                ((cid, pid) for pid in refs["profile"]),
            )
            row = db.execute("SELECT * FROM hub_comparisons WHERE id=?", (cid,)).fetchone()
            return self._comparison_row(row)

    def comparisons(self) -> list[dict]:
        with self.connect() as db:
            return [
                self._comparison_row(row)
                for row in db.execute(
                    """SELECT id,name,left_type,left_id,right_type,right_id,created_at
                        FROM hub_comparisons ORDER BY created_at DESC,id DESC"""
                )
            ]

    def comparison(self, cid: str) -> dict:
        _identifier(cid, "Comparison")
        with self.connect() as db:
            row = db.execute("SELECT * FROM hub_comparisons WHERE id=?", (cid,)).fetchone()
            if row is None:
                raise LookupError("Comparison not found")
            return self._comparison_row(row)

    def delete_comparison(self, cid: str) -> None:
        _identifier(cid, "Comparison")
        with self.connect() as db:
            if not db.execute("DELETE FROM hub_comparisons WHERE id=?", (cid,)).rowcount:
                raise LookupError("Comparison not found")
