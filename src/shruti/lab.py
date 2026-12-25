"""Controlled pair selection, review and execution planning for the local website."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .models import Review, RunSettings, Sentence
from .store import Store, approved, sentence_digest, utc

CASE = re.compile(r"[A-Z0-9_-]{1,40}\Z")
REP = re.compile(r"[a-z0-9_-]{1,40}\Z")


def sentence_file(root: Path, case: str, representation: str) -> Path:
    if not CASE.fullmatch(case) or case == "P06" or not REP.fullmatch(representation):
        raise ValueError("Invalid or held case")
    path = root / f"{case}-{representation}.json"
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise ValueError("Invalid sentence file")
    return path


def read_sentence(root: Path, case: str, representation: str) -> Sentence:
    path = sentence_file(root, case, representation)
    s = Sentence.model_validate_json(path.read_text(encoding="utf-8"))
    if (s.case_id, s.representation) != (case, representation):
        raise ValueError("Sentence filename mismatch")
    return s


def read_pair(root: Path, case: str, representation: str) -> tuple[Sentence, Sentence]:
    if representation == "baseline":
        raise ValueError("Select a variant")
    b = read_sentence(root, case, "baseline")
    v = read_sentence(root, case, representation)
    if b.assertions != v.assertions:
        raise ValueError("Typed assertions differ")
    return b, v


def eligible_pairs(root: Path) -> list[tuple[str, str]]:
    pairs = []
    for path in sorted(root.glob("*.json")):
        try:
            if path.is_symlink() or path.stat().st_size > 65536:
                continue
            v = Sentence.model_validate_json(path.read_text(encoding="utf-8"))
            if (
                v.representation == "baseline"
                or path.name != f"{v.case_id}-{v.representation}.json"
            ):
                continue
            read_pair(root, v.case_id, v.representation)
            pairs.append((v.case_id, v.representation))
        except (OSError, ValueError):
            continue
    return pairs


def record_pair_review(
    root: Path, b: Sentence, v: Sentence, reviewer: str, digests: tuple[str, str]
) -> int:
    """Review the exact displayed pair; existing valid approvals remain unchanged."""
    if not reviewer.strip() or len(reviewer) > 80:
        raise ValueError("Actual reviewer alias required")
    if digests != (sentence_digest(b), sentence_digest(v)):
        raise ValueError("Displayed sentence changed; refresh before review")
    if any(s.review is not None and not approved(s) for s in (b, v)):
        raise ValueError("Stale review; edit as a new revision and review again")
    affected = 0
    for s in (b, v):
        if approved(s):
            continue
        s.review = Review(
            reviewer=reviewer.strip(),
            approved_at=utc(),
            independent_human=True,
            approved=True,
            sentence_sha256=sentence_digest(s),
        )
        dest = sentence_file(root, s.case_id, s.representation)
        tmp = dest.with_suffix(".review.tmp")
        with tmp.open("x", encoding="utf-8") as f:
            f.write(s.model_dump_json(indent=2))
        try:
            tmp.chmod(0o600)
            tmp.replace(dest)
        finally:
            if tmp.exists():
                tmp.unlink()
        affected += 1
    return affected


def lifetime_budget(config: dict, store: Store) -> dict:
    budget = {}
    for stage in ("tts", "asr"):
        cap = int(config.get(f"SHRUTI_MAX_{stage.upper()}_CALLS", "2"))
        if cap < 0 or cap > 10000:
            raise ValueError("Invalid private lifetime cap")
        used = store.db.execute(
            "SELECT count(*) FROM reservations WHERE stage=?", (stage,)
        ).fetchone()[0]
        budget[stage] = {"cap": cap, "used": used, "remaining": max(0, cap - used)}
    return budget


def plan_pair(
    store: Store, b: Sentence, v: Sentence, settings: RunSettings, phase: str, config: dict
) -> dict:
    """Plan one freshly synthesized pair; never calls the provider."""
    if phase not in ("screening", "confirmation"):
        raise ValueError("Unknown phase")
    if (
        not approved(b)
        or not approved(v)
        or b.assertions != v.assertions
        or b.case_id != v.case_id
        or b.representation != "baseline"
        or v.representation == "baseline"
        or b.case_id == "P06"
    ):
        raise ValueError("Both exact sentences need review and matching assertions")
    budget = lifetime_budget(config, store)
    if any(x["remaining"] < 2 for x in budget.values()):
        raise ValueError("Insufficient lifetime budget for both arms")
    # Group confirmation repeats by exact private settings and sentence digests.
    # The opaque ID contains no raw model or speaker value.
    payload = json.dumps(
        [
            b.model_dump(mode="json"),
            v.model_dump(mode="json"),
            settings.model_dump(mode="json"),
            phase,
        ],
        sort_keys=True,
        ensure_ascii=False,
    )
    pair_id = hashlib.sha256(payload.encode()).hexdigest()[:32]
    existing = [r for r in store.rows() if r["pair_id"] == pair_id]
    # Recognize an earlier first pair from the original single-pair console.
    if phase == "screening":
        rows = store.rows()
        for row in rows:
            if (
                row["case_id"] == b.case_id
                and row["phase"] == "screening"
                and row["representation"] == "baseline"
            ):
                related = [r for r in rows if r["pair_id"] == row["pair_id"]]
                if len(related) == 1:
                    e = store.evidence(row["run_id"])
                    if e["sentence"] == b.model_dump(mode="json") and e[
                        "settings"
                    ] == settings.model_dump(mode="json"):
                        raise ValueError(
                            "A previous screening baseline is incomplete; inspect saved evidence"
                        )
        for row in rows:
            if (
                row["case_id"] != b.case_id
                or row["phase"] != "screening"
                or row["representation"] != v.representation
            ):
                continue
            e = store.evidence(row["run_id"])
            if e["sentence"] == v.model_dump(mode="json") and e["settings"] == settings.model_dump(
                mode="json"
            ):
                raise ValueError("Exact screening pair already attempted")
        if existing:
            raise ValueError("Exact screening pair already attempted")
    else:
        if len(existing) >= 10 or len(existing) % 2:
            raise ValueError("Confirmation set complete or interrupted; inspect saved evidence")
        for row in existing:
            e = store.evidence(row["run_id"])
            if not any(ev["stage"] == "asr" for ev in e["events"]):
                raise ValueError("Confirmation set interrupted; inspect saved evidence")
        if (
            existing
            and sum(r["representation"] == "baseline" for r in existing) != len(existing) // 2
        ):
            raise ValueError("Confirmation set has unequal arms")
    return {
        "pair_id": pair_id,
        "phase": phase,
        "completed_repeats": len(existing) // 2,
        "reverse": phase == "confirmation" and (len(existing) // 2) % 2 == 1,
        "tts_cap": budget["tts"]["cap"],
        "asr_cap": budget["asr"]["cap"],
    }
