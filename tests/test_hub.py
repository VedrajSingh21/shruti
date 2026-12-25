"""Private Hub data, integrity, reference provenance and explicit deletion."""

from __future__ import annotations

import hashlib
import io
import sqlite3
import struct
import wave

import pytest

from shruti.workspace import hub as module
from shruti.workspace.hub import HubDB


def fixture_wav(level=1000, frames=8000):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(8000)
        writer.writeframes(struct.pack("<h", level) * frames)
    return buffer.getvalue()


def fixture_analysis(value=-30, version="acoustics-v1", threshold=-60):
    # An explicitly constructed storage fixture, not a measured human recording.
    return {
        "version": version,
        "duration_seconds": 1,
        "sample_rate": 8000,
        "channels": 1,
        "settings": {"energy_frame_ms": 20, "silence_threshold_dbfs": threshold},
        "metrics": {"rms_dbfs": value, "median_pitch_hz": None, "silence_ratio": 0.25},
        "waveform": [{"time": 0, "min": -0.1, "max": 0.1}],
        "breath_candidates": [],
    }


def sample(db, dataset, **overrides):
    args = {
        "dataset_id": dataset["id"],
        "name": "Artificial storage fixture",
        "raw": fixture_wav(),
        "analysis": fixture_analysis(),
        "source": "synthetic",
        "rights_confirmed": True,
        "transcript": "Private fictional transcript.",
    }
    args.update(overrides)
    return db.add_sample(**args)


def test_dataset_pipeline_and_private_persistence(tmp_path):
    path = tmp_path / "hub.sqlite3"
    db = HubDB(path)
    d = db.create_dataset("Synthetic test dataset", "Fixture only", "hi-IN", "Test license")
    other = db.create_dataset("Other dataset")
    raw = fixture_wav()
    saved = sample(db, d, raw=raw)
    assert saved["visibility"] == "private"
    assert saved["sha256"] == hashlib.sha256(raw).hexdigest()
    assert saved["analysis"]["version"] == "acoustics-v1"
    assert saved["rights_confirmed"] is True
    assert saved["provenance"] == {"origin": "upload"}
    assert saved["transcript"] == "Private fictional transcript."
    assert saved["bytes"] == len(raw)
    assert db.read_audio(saved["id"]) == raw
    reopened = HubDB(path)
    assert reopened.sample(saved["id"]) == saved
    assert reopened.dataset(d["id"])["sample_count"] == 1
    overview = reopened.dataset(d["id"])["samples"][0]
    assert overview["transcript_present"] is True
    assert "transcript" not in overview and "analysis" not in overview and "audio" not in overview
    assert reopened.samples(other["id"]) == []
    assert len(reopened.datasets()) == 2
    assert reopened.validate_dataset(d["id"])["valid"] is True
    assert not reopened.validate_dataset(other["id"])["valid"]
    with pytest.raises(ValueError, match="Remove"):
        db.delete_dataset(d["id"])
    for invalid in ("../../secret.wav", "0" * 32, ""):
        with pytest.raises(LookupError):
            db.read_audio(invalid)
    with pytest.raises(LookupError):
        db.sample("a" * 32)
    with sqlite3.connect(path) as sql:
        assert sql.execute("PRAGMA user_version").fetchone()[0] == module.SCHEMA_VERSION
        assert sql.execute("SELECT count(*) FROM hub_samples").fetchone()[0] == 1
        assert sql.execute("SELECT typeof(audio) FROM hub_samples").fetchone()[0] == "blob"


def test_validation_and_storage_limits(tmp_path, monkeypatch):
    db = HubDB(tmp_path / "hub.sqlite3")
    d = db.create_dataset("Fixture")
    with pytest.raises(ValueError, match="consent"):
        sample(db, d, rights_confirmed=False)
    with pytest.raises(ValueError, match="consent"):
        sample(db, d, rights_confirmed="yes")
    with pytest.raises(ValueError, match="source"):
        sample(db, d, source="unvalidated")
    with pytest.raises(ValueError, match="RIFF"):
        sample(db, d, raw=b"not a recording")
    with pytest.raises(ValueError, match="Truncated"):
        sample(db, d, raw=fixture_wav()[:-10])
    with pytest.raises(ValueError, match="metadata"):
        sample(db, d, analysis={**fixture_analysis(), "sample_rate": 16000})
    with pytest.raises(ValueError, match="analysis JSON"):
        sample(db, d, analysis=fixture_analysis(float("nan")))
    with pytest.raises(ValueError, match="Unsupported recording provenance"):
        sample(
            db, d, provenance={"origin": "research_ledger", "run_id": "a" * 32, "model": "private"}
        )
    with pytest.raises(ValueError, match="Invalid research run"):
        sample(db, d, provenance={"origin": "research_ledger", "run_id": "bad"})
    with pytest.raises(ValueError, match="exceeds"):
        sample(db, d, transcript="a" * 4001)
    assert db.samples() == []
    monkeypatch.setattr(module, "MAX_AUDIO_BYTES", 100)
    with pytest.raises(ValueError, match="bounded"):
        sample(db, d)
    monkeypatch.setattr(module, "MAX_AUDIO_BYTES", 16 * 1024 * 1024)
    monkeypatch.setattr(module, "MAX_STORAGE_BYTES", 1000)
    with pytest.raises(ValueError, match="storage limit"):
        sample(db, d)
    assert db.samples() == []


def test_profiles_annotations_comparisons_and_deletion(tmp_path):
    db = HubDB(tmp_path / "hub.sqlite3")
    d = db.create_dataset("Fixture")
    a = sample(db, d)
    b = sample(
        db,
        d,
        raw=fixture_wav(2000),
        analysis=fixture_analysis(-20, threshold=-50),
        provenance={"origin": "research_ledger", "run_id": "a" * 32},
    )
    assert b["provenance"]["run_id"] == "a" * 32
    profile = db.create_profile("Acoustic template", [a["id"], b["id"]])
    assert profile["kind"] == "acoustic_reference"
    assert profile["sample_count"] == 2
    assert profile["metrics"]["rms_dbfs"] == {"mean": -25.0, "min": -30.0, "max": -20.0, "count": 2}
    assert "median_pitch_hz" not in profile["metrics"]
    assert profile["sources"][1]["sha256"] == b["sha256"]
    assert profile["sources"][1]["settings"]["silence_threshold_dbfs"] == -50
    assert db.profile(profile["id"]) == profile
    assert db.profiles() == [profile]
    with pytest.raises(ValueError, match="unique"):
        db.create_profile("Duplicate", [a["id"], a["id"]])
    incompatible = sample(db, d, analysis=fixture_analysis(version="different-v2"))
    with pytest.raises(ValueError, match="version"):
        db.create_profile("Different versions", [a["id"], incompatible["id"]])
    with pytest.raises(ValueError, match="Reviewer"):
        db.annotate(a["id"], 0, 0.1, "verified")
    with pytest.raises(ValueError, match="interval"):
        db.annotate(a["id"], -0.1, 0.1, "verified", reviewer="reviewer")
    with pytest.raises(ValueError, match="interval"):
        db.annotate(a["id"], 0, 1.2, "verified", reviewer="reviewer")
    with pytest.raises(ValueError, match="Unknown"):
        db.annotate(a["id"], 0, 0.2, "inferred", reviewer="reviewer")
    ann = db.annotate(a["id"], 0.1, 0.2, "unresolved", "Fixture note", "reviewer")
    assert db.sample(a["id"])["annotations"] == [ann]
    c = db.create_comparison(
        "Fixture comparison", "profile", profile["id"], "sample", b["id"], {"fixture": True}
    )
    assert c["report"] == {"fixture": True}
    assert c["left"]["metrics"] == profile["metrics"]
    assert c["right"]["sha256"] == b["sha256"]
    assert "report" not in db.comparisons()[0]
    assert db.comparison(c["id"]) == c
    with pytest.raises(ValueError, match="comparisons"):
        db.delete_profile(profile["id"])
    with pytest.raises(ValueError, match="profiles"):
        db.delete_sample(a["id"])
    db.delete_comparison(c["id"])
    db.delete_profile(profile["id"])
    db.delete_sample(a["id"])
    with pytest.raises(LookupError):
        db.delete_annotation(ann["id"])
    with pytest.raises(LookupError):
        db.read_audio(a["id"])
    db.delete_sample(b["id"])
    db.delete_sample(incompatible["id"])
    db.delete_dataset(d["id"])
    assert not db.datasets() and not db.samples() and not db.profiles() and not db.comparisons()


def test_dataset_validation_detects_duplicates_and_corruption(tmp_path):
    path = tmp_path / "hub.sqlite3"
    db = HubDB(path)
    d = db.create_dataset("Fixture")
    a = sample(db, d)
    b = sample(db, d, transcript="")
    summary = db.validate_dataset(d["id"])
    assert summary["duplicate_sha256_groups"] == 1
    assert summary["duplicate_samples"] == 1
    assert summary["missing_transcripts"] == 1
    assert summary["validated_samples"] == 2
    assert summary["source_counts"] == {"human": 0, "synthetic": 2, "unknown": 0}
    with sqlite3.connect(path) as sql:
        sql.execute("UPDATE hub_samples SET audio=? WHERE id=?", (b"invalid", b["id"]))
    summary = db.validate_dataset(d["id"])
    assert not summary["valid"]
    assert summary["invalid_sample_ids"] == [b["id"]]
    assert summary["validated_samples"] == 1
    with pytest.raises(ValueError, match="integrity"):
        db.read_audio(b["id"])
    assert db.read_audio(a["id"]) == fixture_wav()


def test_refuse_unrelated_database(tmp_path):
    path = tmp_path / "unrelated.sqlite3"
    with sqlite3.connect(path) as sql:
        sql.execute("CREATE TABLE unrelated (id INTEGER)")
    with pytest.raises(ValueError, match="unrelated"):
        HubDB(path)
