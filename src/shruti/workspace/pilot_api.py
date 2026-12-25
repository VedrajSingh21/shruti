"""Server-side pilot screening and read-only research evidence for Studio."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..dashboard import results_summary
from ..normalize import screen
from ..pilot import assertions
from ..store import Store
from .database import WorkspaceDB
from .service import bounded


class Pilot:
    """One loaded draft revision; held cases cannot be checked or disclosed."""

    def __init__(self, source: Path):
        raw = source.read_bytes()
        self.digest = hashlib.sha256(raw).hexdigest()
        data = json.loads(raw.decode("utf-8"))
        self.cases = {}
        self.public_cases = []
        for c in data["cases"]:
            cid = c["id"]
            if cid == "P06" or c.get("review_status", "").startswith("HOLD"):
                self.public_cases.append(
                    {"id": cid, "entity_type": c["entity_type"], "review_status": "HOLD"}
                )
                continue
            if cid in self.cases:
                raise ValueError("Duplicate case ID")
            self.cases[cid] = (assertions(c), {"baseline", *c["variants"]})
            self.public_cases.append(
                {k: c[k] for k in ("id", "entity_type", "baseline", "expected", "variants")}
            )

    def check(self, db: WorkspaceDB, form: dict[str, str]):
        cid, rep = form.get("case", ""), form.get("representation", "")
        if cid not in self.cases:
            raise ValueError("Unknown or held pilot case.")
        if form.get("dataset_sha256") != self.digest:
            raise ValueError("Pilot revision changed. Reload Studio before checking.")
        if form.get("fictional") != "yes":
            raise ValueError("Only fictional, non-sensitive transcripts are accepted.")
        typed, reps = self.cases[cid]
        if rep not in reps:
            raise ValueError("Unknown representation.")
        text = bounded(form.get("transcript", ""), 2000, "a supplied transcript")
        result = screen(text, typed)
        kid = db.record_pilot_check(cid, rep, self.digest, text, result)
        return {
            "id": kid,
            "case_id": cid,
            "representation": rep,
            "dataset_sha256": self.digest,
            "source": "manual_transcript",
            "speech_evidence": False,
            "result": result.model_dump(mode="json"),
            "saved": db.pilot_check_summary(),
        }


def evidence_runs(store: Store):
    """Only local aggregate and run status; not provider settings or raw review content."""
    runs = []
    for row in store.rows():
        rid = row["run_id"]
        events = {
            stage: json.loads(payload)
            for stage, payload in store.db.execute(
                "SELECT stage,payload FROM events WHERE run_id=? ORDER BY id", (rid,)
            )
        }
        p = store.audio / f"{rid}.wav"
        has_audio = not p.is_symlink() and p.is_file() and p.stat().st_size <= 32 * 1024 * 1024
        tts = events.get("tts", {})
        runs.append(
            {
                "run_id": rid,
                "case_id": row["case_id"],
                "representation": row["representation"],
                "phase": row["phase"],
                "screen_status": "api_execution_error"
                if "api_execution_error" in events
                else events.get("screen", {}).get("status", "pending"),
                "human_status": store.latest_verdict(rid),
                "audio_url": f"/audio/{rid}" if has_audio else None,
                "audio_sha256": tts.get("audio_sha256") or tts.get("sha256"),
                "duration_seconds": tts.get("duration_seconds"),
            }
        )
    return {"report": results_summary(store), "runs": runs}
