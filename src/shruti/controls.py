"""Human-recorded evaluator controls, never fabricated or TTS-reused."""

from __future__ import annotations

import hashlib
from dataclasses import asdict

from .models import Sentence
from .normalize import screen
from .provider import ProviderError, Sarvam, wav_duration
from .store import Store, approved


def run_control(
    store: Store,
    api: Sarvam,
    sentence: Sentence,
    recording: bytes,
    truth: str,
    reviewer: str,
    consent: bool,
    asr_cap: int,
) -> str:
    if not approved(sentence) or sentence.case_id == "P06":
        raise ValueError("Exact independently approved synthetic sentence required")
    if truth not in ("correct", "incorrect") or not consent or not reviewer.strip():
        raise ValueError(
            "Actual consenting human recording and independent known ground truth required"
        )
    if wav_duration(recording) > 30:
        raise ValueError("Recording exceeds 30 seconds")
    digest = hashlib.sha256(recording).hexdigest()
    for p in store.audio.glob("*.wav"):
        if (
            p.stat().st_size == len(recording)
            and hashlib.sha256(p.read_bytes()).hexdigest() == digest
        ):
            raise ValueError(
                "Duplicate audio or previously generated clip cannot be a new human control"
            )
    run = store.start(
        sentence,
        {"source": "consenting_human_recording", "asr_mode": "verbatim"},
        "control",
        "control",
    )
    try:
        audio = store.write_audio(run, recording)
        store.event(
            run,
            "control_truth",
            {"ground_truth": truth, "reviewer": reviewer, "consent_confirmed": True, **audio},
        )
        store.reserve(run, "asr", asr_cap)
        transcript, meta = api.transcribe(recording)
        store.event(
            run, "asr", {"provider": asdict(meta), "transcript": transcript, "mode": "verbatim"}
        )
        store.event(run, "screen", screen(transcript, sentence.assertions).model_dump(mode="json"))
    except ProviderError as e:
        store.event(
            run, "api_execution_error", {"stage": e.stage, "status": e.status, "kind": e.kind}
        )
        raise
    except (ValueError, OSError) as e:
        store.event(run, "api_execution_error", {"stage": "local", "kind": type(e).__name__})
        raise
    return run


def control_report(store: Store) -> dict:
    counts = {
        "TP": 0,
        "TN": 0,
        "FP": 0,
        "FN": 0,
        "unresolved_correct": 0,
        "unresolved_incorrect": 0,
        "unknown_truth": 0,
        "control_recordings": 0,
    }
    seen_audio = set()
    for row in store.rows():
        if row["phase"] != "control":
            continue
        counts["control_recordings"] += 1
        e = store.evidence(row["run_id"])
        truth = next((v["data"] for v in e["events"] if v["stage"] == "control_truth"), None)
        if not truth or truth.get("ground_truth") not in ("correct", "incorrect"):
            counts["unknown_truth"] += 1
            continue
        g = truth["ground_truth"]
        hash = truth.get("sha256")
        if hash in seen_audio:
            counts[f"unresolved_{g}"] += 1
            continue
        seen_audio.add(hash)
        result = next((v["data"]["status"] for v in e["events"] if v["stage"] == "screen"), None)
        if result not in ("automated_pass", "suspected_mismatch"):
            counts[f"unresolved_{g}"] += 1
            continue
        counts[
            {
                ("correct", "automated_pass"): "TN",
                ("correct", "suspected_mismatch"): "FP",
                ("incorrect", "automated_pass"): "FN",
                ("incorrect", "suspected_mismatch"): "TP",
            }[(g, result)]
        ] += 1
    correct = counts["TN"] + counts["FP"]
    incorrect = counts["TP"] + counts["FN"]
    return {
        **counts,
        "resolved_correct": correct,
        "resolved_incorrect": incorrect,
        "false_alarm_rate": counts["FP"] / correct if correct else None,
        "miss_rate": counts["FN"] / incorrect if incorrect else None,
        "limits": "Controls use actual consenting human recordings; duplicate audio and unresolved screens are excluded, rates are descriptive.",
    }
