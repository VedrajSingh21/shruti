"""Offline product actions: draft paired scripts and compare supplied text."""

from __future__ import annotations

import re
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation

from ..models import Assertion, Sentence
from ..normalize import screen
from .database import WorkspaceDB

REPRESENTATIONS = {
    "manual": "Custom variation",
    "number_format": "Number format",
    "code_mix": "Code mixing",
    "abbreviation": "Abbreviation",
    "punctuation": "Punctuation",
    "context": "Context",
    "devanagari_digits": "Convert ASCII digits to Devanagari",
    "latin_digits": "Convert Devanagari digits to ASCII",
}
ASCII_DIGITS = "0123456789"
DEVANAGARI_DIGITS = "०१२३४५६७८९"


def bounded(value: str, limit: int, label: str, *, required=True) -> str:
    value = value.strip()
    if len(value) > limit or (required and not value):
        raise ValueError(f"Enter {label} (up to {limit} characters).")
    return value


def new_project(db: WorkspaceDB, form: dict[str, str]) -> str:
    return db.create_project(
        bounded(form.get("name", ""), 80, "a project name"),
        bounded(form.get("description", ""), 400, "a description", required=False),
    )


def example_project(db: WorkspaceDB) -> str:
    a = Assertion(
        type="currency",
        target_role="installment",
        expected="100",
        unit="INR",
        anchors=["आपकी किस्त"],
    )
    return db.create_project(
        "Fictional installment demo",
        "Illustrative Hindi scripts, not synthesized speech.",
        (
            "Preserve ₹100",
            Sentence(
                case_id="DEMO",
                representation="baseline",
                text="आपकी किस्त सौ रुपये है।",
                assertions=[a],
            ),
            Sentence(
                case_id="DEMO",
                representation="number_format",
                text="आपकी किस्त ₹100 है।",
                assertions=[a],
            ),
        ),
    )


def _assertion(form):
    kind = form.get("kind", "")
    expected = bounded(form.get("expected", ""), 50, "an exact expected value")
    role = bounded(form.get("role", ""), 80, "a critical field name")
    anchors = list(
        dict.fromkeys(a.strip() for a in form.get("anchors", "").split("\n") if a.strip())
    )
    if not 1 <= len(anchors) <= 6 or any(len(a) > 100 for a in anchors):
        raise ValueError("Enter one to six role anchors, one per line (100 characters each).")
    unit = None
    if kind in ("currency", "measurement"):
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", expected):
            raise ValueError(
                "Expected numeric value must use ASCII digits and an optional decimal point."
            )
        try:
            value = Decimal(expected)
        except InvalidOperation:
            raise ValueError("Invalid decimal value") from None
        if kind == "currency":
            if value.as_tuple().exponent < -2:
                raise ValueError("INR values can contain at most two paise digits.")
            unit = "INR"
        else:
            unit = form.get("unit")
            if unit not in ("kg", "mg"):
                raise ValueError("Choose kg or mg for a fictional measurement.")
    elif kind == "identifier":
        if not re.fullmatch(r"[0-9]{1,8}", expected):
            raise ValueError(
                "Use a fictional 1–8 digit sample identifier, preserving leading zeros."
            )
    elif kind == "date":
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", expected):
            raise ValueError("Use YYYY-MM-DD for a date.")
        date.fromisoformat(expected)
    elif kind == "time":
        if not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", expected):
            raise ValueError("Use HH:MM in 24-hour format.")
    elif kind == "acronym":
        if expected != "EMI":
            raise ValueError("The current offline acronym checker supports EMI only.")
    else:
        raise ValueError("Choose one supported critical field type.")
    return Assertion(type=kind, expected=expected, target_role=role, anchors=anchors, unit=unit)


def create_case(db: WorkspaceDB, pid, form):
    if form.get("fictional") != "yes":
        raise ValueError("Confirm the scripts contain fictional, non-sensitive test data.")
    name = bounded(form.get("name", ""), 80, "a case name")
    baseline = bounded(form.get("baseline", ""), 500, "a baseline script")
    rep = form.get("representation", "")
    if rep not in REPRESENTATIONS:
        raise ValueError("Choose a representation.")
    if rep in ("devanagari_digits", "latin_digits"):
        src, dest = (
            (ASCII_DIGITS, DEVANAGARI_DIGITS)
            if rep == "devanagari_digits"
            else (DEVANAGARI_DIGITS, ASCII_DIGITS)
        )
        alternative = baseline.translate(str.maketrans(src, dest))
    else:
        alternative = bounded(form.get("variant", ""), 500, "a variation script")
    if alternative == baseline:
        raise ValueError("The variant must differ from the baseline.")
    a = _assertion(form)
    cid = "DRAFT-" + uuid.uuid4().hex.upper()
    b = Sentence(case_id=cid, representation="baseline", text=baseline, assertions=[a])
    v = Sentence(case_id=cid, representation=rep, text=alternative, assertions=[a])
    return db.add_case(pid, name, b, v)


def check_pair(db: WorkspaceDB, cid: str, form):
    case = db.case(cid)
    source = form.get("source")
    if source == "script":
        inputs = (case["baseline"].text, case["variant"].text)
    elif source == "manual_transcript":
        if form.get("fictional") != "yes":
            raise ValueError("Use fictional, non-sensitive material only.")
        inputs = (
            bounded(form.get("baseline_input", ""), 2000, "the baseline transcript"),
            bounded(form.get("variant_input", ""), 2000, "the variant transcript"),
        )
    else:
        raise ValueError("Choose a valid input source.")
    results = tuple(screen(text, case["baseline"].assertions) for text in inputs)
    return db.record_check(cid, source, inputs, results)


def export_project(db: WorkspaceDB, pid: str):
    p = db.project(pid)
    return {
        "format": "shruti-offline-workspace-v1",
        "speech_evidence": False,
        "project": {k: v for k, v in p.items() if k != "cases"},
        "cases": [
            {
                **{k: v for k, v in c.items() if k not in ("baseline", "variant")},
                "baseline": c["baseline"].model_dump(mode="json"),
                "variant": c["variant"].model_dump(mode="json"),
                "checks": db.checks(c["id"]),
            }
            for c in p["cases"]
        ],
    }
