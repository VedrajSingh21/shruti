from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .models import Sentence


def utc() -> str:
    return datetime.now(UTC).isoformat()


def sentence_digest(sentence: Sentence) -> str:
    data = sentence.model_dump(mode="json", exclude={"review"})
    return hashlib.sha256(
        json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def approved(sentence: Sentence) -> bool:
    return bool(sentence.review and sentence.review.sentence_sha256 == sentence_digest(sentence))


class Store:
    def __init__(self, path: Path):
        self.dir = path
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.audio = path / "audio"
        self.audio.mkdir(exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(path / "evidence.sqlite", timeout=10)
        try:
            os.chmod(path / "evidence.sqlite", 0o600)
        except OSError:
            pass
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS runs(run_id TEXT PRIMARY KEY, created TEXT NOT NULL, case_id TEXT NOT NULL, representation TEXT NOT NULL, sentence_json TEXT NOT NULL, digest TEXT NOT NULL, settings_json TEXT NOT NULL, phase TEXT NOT NULL, pair_id TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, created TEXT NOT NULL, stage TEXT NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS reservations(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, stage TEXT NOT NULL, created TEXT NOT NULL, UNIQUE(run_id,stage));
        CREATE TABLE IF NOT EXISTS human_reviews(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, created TEXT NOT NULL, reviewer TEXT NOT NULL, heard TEXT NOT NULL, verdict TEXT, note TEXT);
        """)

    def close(self):
        self.db.close()

    def start(self, sentence: Sentence, settings: dict[str, Any], phase: str, pair_id: str) -> str:
        run = uuid.uuid4().hex
        self.db.execute(
            "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?)",
            (
                run,
                utc(),
                sentence.case_id,
                sentence.representation,
                sentence.model_dump_json(),
                sentence_digest(sentence),
                json.dumps(settings),
                phase,
                pair_id,
            ),
        )
        self.db.commit()
        return run

    def reserve(self, run: str, stage: str, cap: int):
        if stage not in ("tts", "asr", "llm") or cap < 0:
            raise ValueError("invalid cap")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            count = self.db.execute(
                "SELECT count(*) FROM reservations WHERE stage=?", (stage,)
            ).fetchone()[0]
            if count >= cap:
                raise ValueError(f"{stage} lifetime call budget exhausted ({count}/{cap})")
            self.db.execute(
                "INSERT INTO reservations(run_id,stage,created) VALUES (?,?,?)", (run, stage, utc())
            )

    def event(self, run: str, stage: str, payload: dict[str, Any]):
        with self.db:
            self.db.execute(
                "INSERT INTO events(run_id,created,stage,payload) VALUES (?,?,?,?)",
                (run, utc(), stage, json.dumps(payload, ensure_ascii=False)),
            )

    def write_audio(self, run: str, raw: bytes) -> dict[str, Any]:
        self._has_run(run)
        p = self.audio / f"{run}.wav"
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
        return {"audio": p.name, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}

    def _has_run(self, run: str):
        if not self.db.execute("SELECT 1 FROM runs WHERE run_id=?", (run,)).fetchone():
            raise ValueError("Unknown run ID")

    def blind_listen(self, run: str, reviewer: str, heard: str):
        self._has_run(run)
        if not reviewer.strip() or not heard.strip():
            raise ValueError("Reviewer and heard text are required")
        if not (self.audio / f"{run}.wav").is_file():
            raise ValueError("No completed audio")
        review = self.db.execute("SELECT sentence_json FROM runs WHERE run_id=?", (run,)).fetchone()
        sentence = json.loads(review[0])
        author = (sentence.get("review") or {}).get("reviewer", "")
        if reviewer.strip().casefold() == str(author).strip().casefold():
            raise ValueError("Use a separate listener who has not reviewed the script")
        if self.db.execute(
            "SELECT 1 FROM human_reviews WHERE run_id=? AND reviewer=?", (run, reviewer)
        ).fetchone():
            raise ValueError("Blind listening has already been recorded for this reviewer")
        with self.db:
            self.db.execute(
                "INSERT INTO human_reviews(run_id,created,reviewer,heard) VALUES (?,?,?,?)",
                (run, utc(), reviewer, heard),
            )

    def verdict(self, run: str, reviewer: str, verdict: str, note: str = ""):
        if verdict not in (
            "human_verified_pass",
            "human_confirmed_speech_failure",
            "unresolved_evaluation",
            "ambiguous_input",
        ):
            raise ValueError("Unknown verdict")
        latest = self.db.execute(
            "SELECT id FROM human_reviews WHERE run_id=? AND reviewer=? AND verdict IS NULL ORDER BY id DESC LIMIT 1",
            (run, reviewer),
        ).fetchone()
        if not latest:
            raise ValueError("Record blind listening before verdict")
        with self.db:
            self.db.execute(
                "UPDATE human_reviews SET verdict=?,note=? WHERE id=?", (verdict, note, latest[0])
            )

    def rows(self) -> list[dict]:
        return [
            dict(zip(("run_id", "case_id", "representation", "phase", "pair_id"), r))
            for r in self.db.execute(
                "SELECT run_id,case_id,representation,phase,pair_id FROM runs ORDER BY created"
            )
        ]

    def latest_verdict(self, run: str) -> str | None:
        rs = self.db.execute(
            "SELECT DISTINCT verdict FROM human_reviews WHERE run_id=? AND verdict IS NOT NULL",
            (run,),
        ).fetchall()
        return rs[0][0] if len(rs) == 1 else None

    def evidence(self, run: str) -> dict:
        self._has_run(run)
        row = self.db.execute(
            "SELECT sentence_json,settings_json,created FROM runs WHERE run_id=?", (run,)
        ).fetchone()
        events = [
            {"stage": s, "timestamp": t, "data": json.loads(p)}
            for s, t, p in self.db.execute(
                "SELECT stage,created,payload FROM events WHERE run_id=? ORDER BY id", (run,)
            )
        ]
        return {
            "run_id": run,
            "created": row[2],
            "sentence": json.loads(row[0]),
            "settings": json.loads(row[1]),
            "events": events,
            "human_verdict": self.latest_verdict(run),
        }
