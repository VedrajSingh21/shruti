"""Import the local, unapproved draft without marking it reviewed."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .models import Assertion, Sentence

ANCHORS = {
    "P01": [
        "इस बार आपकी किस्त",
        "आपकी किस्त",
        "आपकी किश्त",
        "आपका installment amount",
        "installment amount",
        "अभी की किस्त",
        "aapki kist",
    ],
    "P02": [
        "भुगतान की आखिरी तारीख",
        "भुगतान की अंतिम तारीख",
        "payment की due date",
        "due date",
        "aakhri taareekh",
    ],
    "P03": [
        "आपकी अपॉइंटमेंट",
        "आपकी अपॉइंटमेन्ट",
        "आपकी appointment",
        "your appointment",
        "aapki appointment",
    ],
    "P04": [
        "रेफरेंस नंबर",
        "रेफ़रेंस नंबर",
        "रेफरन्स नंबर",
        "reference number",
        "booking reference",
        "ref. no.",
        "ref no",
    ],
    "P05": ["ओटीपी", "ओ टी पी", "otp", "one-time password", "one time password"],
    "P07": ["लेबल पर मात्रा", "label पर strength", "लेबल पर स्ट्रेंथ", "maatra", "लेबल पर मात्रा"],
    "P08": ["पार्सल का वज़न", "पार्सल का वजन", "parcel का weight", "parcel ka vazan", "पार्सल का वेट"],
    "P09": ["आपके खाते से", "आपके account से", "aapke khaate se", "your account"],
    "P10": ["ई एम आई", "ईएमआई", "emi", "e m i"],
}


def assertions(case: dict) -> list[Assertion]:
    e = case["expected"]
    t = case["entity_type"]
    cid = case["id"]
    a = ANCHORS[cid]
    if t == "acronym_and_currency":
        return [
            Assertion(
                type="acronym", target_role="installment_acronym", expected=e["acronym"], anchors=a
            ),
            Assertion(
                type="currency",
                target_role="emi_amount",
                expected=e["amount"],
                unit=e["unit"],
                anchors=a,
            ),
        ]
    field = {
        "currency": "amount",
        "date": "date",
        "time": "time_24h",
        "identifier": "characters",
        "measurement": "value",
    }[t]
    return [
        Assertion(
            type=t, target_role=e["target_role"], expected=e[field], unit=e.get("unit"), anchors=a
        )
    ]


def import_draft(source: Path, target: Path) -> dict:
    doc = json.loads(source.read_text(encoding="utf-8"))
    target.mkdir(parents=True, exist_ok=True)
    n = 0
    held = []
    for c in doc["cases"]:
        if c["id"] == "P06" or c.get("review_status", "").startswith("HOLD"):
            held.append(c["id"])
            continue
        a = assertions(c)
        variants = {"baseline": c["baseline"], **c["variants"]}
        for rep, text in variants.items():
            s = Sentence(
                case_id=c["id"], representation=rep, text=text, assertions=a, synthetic=True
            )
            dest = target / f"{c['id']}-{rep}.json"
            if dest.exists():
                raise FileExistsError("Refuse overwriting an existing review file")
            dest.write_text(s.model_dump_json(indent=2), encoding="utf-8")
            n += 1
    return {"unapproved_written": n, "held_cases": held, "approved": 0}


def validate_suite(source: Path) -> dict:
    """Validate a suite JSON file (schema, assertions, held cases, and SHA-256 digest)."""
    raw = source.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    if not isinstance(doc, dict) or not isinstance(doc.get("cases"), list):
        raise ValueError("Suite must be a JSON object with a 'cases' list")
    seen_ids: set[str] = set()
    eligible_cases = 0
    eligible_sentences = 0
    held_cases: list[str] = []
    for c in doc["cases"]:
        cid = c.get("id")
        if not cid or cid in seen_ids:
            raise ValueError(f"Duplicate or missing case id: {cid}")
        seen_ids.add(cid)
        if cid == "P06" or str(c.get("review_status", "")).startswith("HOLD"):
            held_cases.append(cid)
            continue
        a = assertions(c)
        variants = {"baseline": c["baseline"], **c.get("variants", {})}
        for rep, text in variants.items():
            Sentence(case_id=cid, representation=rep, text=text, assertions=a, synthetic=True)
            eligible_sentences += 1
        eligible_cases += 1
    return {
        "valid": True,
        "suite": doc.get("suite", source.stem),
        "version": doc.get("version", "unversioned"),
        "review_status": doc.get("review_status", "UNREVIEWED_DRAFT"),
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "total_cases": len(doc["cases"]),
        "eligible_cases": eligible_cases,
        "eligible_sentences": eligible_sentences,
        "held_cases": held_cases,
    }
