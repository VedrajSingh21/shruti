"""Initialize a private workspace from the public, synthetic example pair."""

from __future__ import annotations

import re
from pathlib import Path

from .models import Assertion, Sentence

_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}\Z")


def prepare_pair(directory: Path) -> dict:
    """Seed an unapproved example only if neither first-pair file exists."""
    directory.mkdir(parents=True, exist_ok=True)
    paths = [directory / f"P01-{rep}.json" for rep in ("baseline", "number_format")]
    if all(p.is_file() for p in paths):
        return {"created": 0, "existing_pair_preserved": True}
    if any(p.exists() for p in paths):
        raise ValueError(
            "Partial existing first pair; preserve it and inspect both files before continuing."
        )
    assertion = Assertion(
        type="currency",
        target_role="current_installment",
        expected="100",
        unit="INR",
        anchors=["आपकी किस्त", "आपकी किश्त", "installment amount"],
    )
    for path, rep, phrase in zip(
        paths, ("baseline", "number_format"), ("आपकी किस्त सौ रुपये है।", "आपकी किस्त ₹100 है।")
    ):
        sentence = Sentence(case_id="P01", representation=rep, text=phrase, assertions=[assertion])
        with path.open("x", encoding="utf-8") as f:
            f.write(sentence.model_dump_json(indent=2))
    return {"created": 2, "existing_pair_preserved": False}


def write_runtime_config(path: Path, model: str, voice: str) -> None:
    """Store only privately supplied identifiers, never an API key."""
    if not all(_TOKEN.fullmatch(value) for value in (model, voice)):
        raise ValueError(
            "Enter exact single model and speaker identifiers, not an access token or environment file."
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        f.write(
            "# Local organizer-provided identifiers. Never commit.\n"
            f"SARVAM_TTS_MODEL={model}\nSARVAM_TTS_VOICE={voice}\n"
            "SHRUTI_MAX_TTS_CALLS=2\nSHRUTI_MAX_ASR_CALLS=2\nSHRUTI_MAX_LLM_CALLS=0\n"
        )
    path.chmod(0o600)


def seed_public_examples(directory: Path) -> int:
    """Add separate public EX cases only when their whole case is absent."""
    from .sample_cases import public_examples

    directory.mkdir(parents=True, exist_ok=True)
    examples = public_examples()
    existing = {s.case_id for s in examples if any(directory.glob(f"{s.case_id}-*.json"))}
    created = 0
    for sentence in examples:
        if sentence.case_id in existing:
            continue
        dest = directory / f"{sentence.case_id}-{sentence.representation}.json"
        with dest.open("x", encoding="utf-8") as f:
            f.write(sentence.model_dump_json(indent=2))
        created += 1
    return created
