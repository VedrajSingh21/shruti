"""Versioned SQLite persistence for draft projects and offline checks.

This database is deliberately separate from the live research evidence ledger.
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path

from ..models import Sentence
from ..store import utc

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
    name TEXT NOT NULL, baseline TEXT NOT NULL, variant TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS checks (
    id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
    source TEXT NOT NULL CHECK(source IN ('script','manual_transcript')),
    baseline_input TEXT NOT NULL, variant_input TEXT NOT NULL,
    baseline_result TEXT NOT NULL, variant_result TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS cases_project ON cases(project_id);
CREATE INDEX IF NOT EXISTS checks_case ON checks(case_id);
CREATE TABLE IF NOT EXISTS pilot_checks (
    id TEXT PRIMARY KEY, case_id TEXT NOT NULL, representation TEXT NOT NULL,
    dataset_sha256 TEXT NOT NULL, input_text TEXT NOT NULL, result_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
PRAGMA user_version=2;
"""


class WorkspaceDB:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        with self.connect() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1, 2):
                raise ValueError("Unsupported workspace database version")
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def projects(self):
        with self.connect() as db:
            return [
                dict(row)
                for row in db.execute(
                    """SELECT p.*, (SELECT COUNT(*) FROM cases c WHERE c.project_id=p.id) AS cases,
                (SELECT COUNT(*) FROM checks k JOIN cases c ON c.id=k.case_id
                WHERE c.project_id=p.id) AS checks FROM projects p ORDER BY p.created_at DESC, p.id"""
                )
            ]

    def create_project(self, name: str, description: str, pair=None) -> str:
        pid = uuid.uuid4().hex
        with self.connect() as db:
            db.execute("INSERT INTO projects VALUES (?,?,?,?)", (pid, name, description, utc()))
            if pair:
                self._insert_case(db, pid, *pair)
        return pid

    @staticmethod
    def _insert_case(db, pid, name, baseline: Sentence, variant: Sentence):
        cid = uuid.uuid4().hex
        # Store immutable, unapproved versions; new edits become new cases.
        db.execute(
            "INSERT INTO cases VALUES (?,?,?,?,?,?)",
            (cid, pid, name, baseline.model_dump_json(), variant.model_dump_json(), utc()),
        )
        return cid

    def add_case(self, pid, name, baseline, variant):
        with self.connect() as db:
            if not db.execute("SELECT id FROM projects WHERE id=?", (pid,)).fetchone():
                raise LookupError("Project not found")
            return self._insert_case(db, pid, name, baseline, variant)

    @staticmethod
    def _decode_case(row):
        c = dict(row)
        for field in ("baseline", "variant"):
            c[field] = Sentence.model_validate_json(c[field])
        return c

    def project(self, pid):
        with self.connect() as db:
            p = db.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
            if not p:
                raise LookupError("Project not found")
            result = dict(p)
            result["cases"] = [
                self._decode_case(row)
                for row in db.execute(
                    "SELECT * FROM cases WHERE project_id=? ORDER BY created_at, id", (pid,)
                )
            ]
            return result

    def case(self, cid):
        with self.connect() as db:
            row = db.execute("SELECT * FROM cases WHERE id=?", (cid,)).fetchone()
            if not row:
                raise LookupError("Case not found")
            return self._decode_case(row)

    def record_check(self, cid, source, inputs, results):
        kid = uuid.uuid4().hex
        with self.connect() as db:
            db.execute(
                "INSERT INTO checks VALUES (?,?,?,?,?,?,?,?)",
                (kid, cid, source, *inputs, *(r.model_dump_json() for r in results), utc()),
            )
        return kid

    def checks(self, cid):
        with self.connect() as db:
            rows = db.execute(
                "SELECT * FROM checks WHERE case_id=? ORDER BY created_at DESC, id DESC", (cid,)
            )
            result = []
            for row in rows:
                record = dict(row)
                for field in ("baseline_result", "variant_result"):
                    record[field] = json.loads(record[field])
                result.append(record)
            return result

    def record_pilot_check(self, case_id, representation, digest, text, result):
        kid = uuid.uuid4().hex
        with self.connect() as db:
            db.execute(
                "INSERT INTO pilot_checks VALUES (?,?,?,?,?,?,?)",
                (kid, case_id, representation, digest, text, result.model_dump_json(), utc()),
            )
        return kid

    def pilot_check_summary(self):
        with self.connect() as db:
            count = db.execute("SELECT COUNT(*) FROM pilot_checks").fetchone()[0]
            rows = db.execute(
                """SELECT id, case_id, representation, result_json, created_at
                FROM pilot_checks ORDER BY created_at DESC, id DESC LIMIT 10"""
            )
            recent = [
                {
                    "id": r["id"],
                    "case_id": r["case_id"],
                    "representation": r["representation"],
                    "status": json.loads(r["result_json"])["status"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
        return {"count": count, "recent": recent}
