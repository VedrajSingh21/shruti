from __future__ import annotations

from dataclasses import asdict

from .models import RunSettings, Sentence
from .normalize import screen
from .provider import ProviderError, Sarvam, wav_duration
from .store import Store, approved


def run_one(
    store: Store,
    api: Sarvam,
    sentence: Sentence,
    settings: RunSettings,
    phase: str,
    pair_id: str,
    tts_cap: int,
    asr_cap: int,
) -> str:
    if not approved(sentence):
        raise ValueError("Independent human approval bound to the exact sentence is required")
    if sentence.case_id == "P06":
        raise ValueError("P06 remains held: do not synthesize a potentially real identifier")
    run = store.start(sentence, settings.model_dump(mode="json"), phase, pair_id)
    try:
        store.reserve(run, "tts", tts_cap)
        wav, meta = api.synthesize(sentence.text, settings)
        store.event(
            run,
            "tts",
            {
                "provider": asdict(meta),
                **store.write_audio(run, wav),
                "duration_seconds": wav_duration(wav),
            },
        )
        store.reserve(run, "asr", asr_cap)
        transcript, meta = api.transcribe(wav)
        store.event(
            run,
            "asr",
            {
                "provider": asdict(meta),
                "transcript": transcript,
                "mode": "verbatim",
                "model": "saaras:v4",
            },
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


def matched_report(store: Store) -> dict:
    pairs = {}
    for r in store.rows():
        if r["phase"] != "screening":
            continue
        pairs.setdefault(r["pair_id"], []).append(r)
    counts = dict(A=0, B=0, C=0, D=0, unresolved=0)
    passed = "human_verified_pass"
    failed = "human_confirmed_speech_failure"
    for pair, rows in pairs.items():
        bas = [r for r in rows if r["representation"] == "baseline"]
        var = [r for r in rows if r["representation"] != "baseline"]
        if len(bas) != 1 or len(var) != 1 or bas[0]["case_id"] != var[0]["case_id"]:
            counts["unresolved"] += 1
            continue
        b = store.latest_verdict(bas[0]["run_id"])
        v = store.latest_verdict(var[0]["run_id"])
        if b not in (passed, failed) or v not in (passed, failed):
            counts["unresolved"] += 1
            continue
        counts[
            {
                (passed, passed): "A",
                (passed, failed): "B",
                (failed, passed): "C",
                (failed, failed): "D",
            }[(b, v)]
        ] += 1
    n = sum(counts[k] for k in "ABCD")
    return {
        **counts,
        "N": n,
        "regression_rate": counts["B"] / n if n else None,
        "improvement_rate": counts["C"] / n if n else None,
        "net_regression": (counts["B"] - counts["C"]) / n if n else None,
        "limitations": "Only matched pairs with independent resolved human verdicts; no significance claim.",
    }


def confirmation(store: Store, pair_id: str) -> dict:
    rows = [r for r in store.rows() if r["phase"] == "confirmation" and r["pair_id"] == pair_id]
    b = [r for r in rows if r["representation"] == "baseline"]
    v = [r for r in rows if r["representation"] != "baseline"]

    def statuses(rs):
        return [store.latest_verdict(r["run_id"]) for r in rs]

    bv, vv = statuses(b), statuses(v)
    passed = "human_verified_pass"
    failed = "human_confirmed_speech_failure"
    ready = (
        len(b) == len(v) == 5
        and len(set(r["case_id"] for r in rows)) == 1
        and len(set(r["representation"] for r in v)) == 1
        and all(x in (passed, failed) for x in bv + vv)
    )
    # Fresh unique runs and matching exact text/voice/settings within arms are
    # audited in CLI before execution and confirmed again here.
    if ready:
        be = [store.evidence(r["run_id"]) for r in b]
        ve = [store.evidence(r["run_id"]) for r in v]
        ready = (
            len({str(x["settings"]) for x in be + ve}) == 1
            and len({x["sentence"]["text"] for x in be}) == 1
            and len({x["sentence"]["text"] for x in ve}) == 1
            and all(any(y["stage"] == "tts" for y in x["events"]) for x in be + ve)
        )
    bf = bv.count(failed)
    vf = vv.count(failed)
    result = (
        "unresolved"
        if not ready
        else "confirmed_regression"
        if vf >= 3 and bf <= 1
        else "confirmed_improvement"
        if bf >= 3 and vf <= 1
        else "not_confirmed"
    )
    return {
        "pair_id": pair_id,
        "baseline_runs": len(b),
        "variant_runs": len(v),
        "baseline_failures": bf,
        "variant_failures": vf,
        "status": result,
    }
