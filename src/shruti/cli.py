from __future__ import annotations

import getpass
import json
import os
import sys
import uuid
from pathlib import Path

import typer

from .experiment import confirmation, matched_report, run_one
from .models import RunSettings, Sentence
from .normalize import screen
from .provider import ProviderError, Sarvam
from .store import Store, approved, sentence_digest

app = typer.Typer(no_args_is_help=True, help="Shruti: evidence-first speech correctness research.")


def read_sentence(path: Path) -> Sentence:
    return Sentence.model_validate_json(path.read_text(encoding="utf-8"))


def out(x):
    rendered = json.dumps(x, ensure_ascii=False, indent=2)
    # A redirected Windows terminal may use a non-Unicode code page.
    # Preserve valid JSON rather than losing Hindi text or failing the CLI.
    try:
        rendered.encode(sys.stdout.encoding or "utf-8")
    except UnicodeEncodeError:
        rendered = json.dumps(x, ensure_ascii=True, indent=2)
    typer.echo(rendered)


def read_settings() -> RunSettings:
    model = os.getenv("SARVAM_TTS_MODEL", "")
    speaker = os.getenv("SARVAM_TTS_VOICE", "")
    if not model or not speaker:
        raise ValueError(
            "Set exact organizer-provided private model/voice values in environment; no fallback"
        )
    return RunSettings(model=model, speaker=speaker)


def get_key() -> str:
    key = os.getenv("SARVAM_API_KEY") or getpass.getpass("Sarvam API key (hidden; not saved): ")
    if not key.strip():
        raise ValueError("API key missing")
    return key


@app.command("inspect")
def inspect_audio(path: Path):
    """Inspect a local PCM WAV; candidate breaths are not confirmed events."""
    from .acoustics import MAX_WAV_BYTES, analyze_wav

    try:
        if path.stat().st_size > MAX_WAV_BYTES:
            raise ValueError("WAV exceeds 16 MiB")
        out(analyze_wav(path.read_bytes()))
    except (OSError, ValueError) as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(2) from None


@app.command("model-info")
def signal_model_info():
    """Show the original signal model's training and held-out calibration results."""
    from .acoustic_model import model_info

    out(model_info())


@app.command("model-inspect")
def signal_model_inspect(path: Path):
    """Inspect a local WAV with Shruti Signal; never classify human identity or breath."""
    from .acoustic_model import inspect_signal
    from .acoustics import MAX_WAV_BYTES

    try:
        if path.stat().st_size > MAX_WAV_BYTES:
            raise ValueError("WAV exceeds 16 MiB")
        out(inspect_signal(path.read_bytes()))
    except (ValueError, OSError) as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(2) from None


@app.command("compare-audio")
def compare_audio_cli(reference: Path, candidate: Path):
    """Compare two bounded local WAV recordings without provider requests."""
    from .acoustics import MAX_WAV_BYTES, analyze_wav
    from .comparison import compare_audio

    try:
        if any(p.stat().st_size > MAX_WAV_BYTES for p in (reference, candidate)):
            raise ValueError("WAV exceeds 16 MiB")
        out(compare_audio(analyze_wav(reference.read_bytes()), analyze_wav(candidate.read_bytes())))
    except (ValueError, OSError) as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(2) from None


@app.command("hub-validate")
def hub_validate(dataset_id: str, hub_path: Path = Path("private/hub.sqlite3")):
    """Verify saved private dataset audio and metadata integrity."""
    from .workspace.hub import HubDB

    try:
        out(HubDB(hub_path).validate_dataset(dataset_id))
    except (LookupError, ValueError, OSError) as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(2) from None


@app.command("setup-local")
def setup_local(
    sentence_dir: Path = Path("private/sentences"),
    config_path: Path = Path("private/runtime.env"),
    configure: bool = typer.Option(False, "--configure"),
):
    """Prepare an unapproved synthetic starter and optional private model configuration."""
    from .starter import prepare_pair, seed_public_examples, write_runtime_config
    from .web import private_config

    try:
        result = prepare_pair(sentence_dir)
        result["additional_example_sentences"] = seed_public_examples(sentence_dir)
        values = private_config(config_path)
        ready = bool(values.get("SARVAM_TTS_MODEL") and values.get("SARVAM_TTS_VOICE"))
        if configure and not ready:
            if config_path.exists():
                raise ValueError(
                    "Incomplete private runtime.env exists; edit it locally rather than overwriting."
                )
            typer.echo(
                "Use the exact private model and speaker identifiers from the organizer guide. No API key here."
            )
            model = getpass.getpass("Private model identifier (hidden; blank to skip): ").strip()
            if model:
                voice = getpass.getpass("Private speaker identifier (hidden): ").strip()
                write_runtime_config(config_path, model, voice)
                ready = True
        out({**result, "private_model_configuration_ready": ready, "live_requests": 0})
    except (ValueError, OSError) as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(2)


@app.command("workspace")
def workspace(
    port: int = 8766,
    database: Path = Path("private/workspace.sqlite3"),
    suite: Path = Path("datasets/pilot.json"),
    frontend: Path | None = None,
    evidence_dir: Path = Path("private/evidence"),
    hub_path: Path | None = None,
    lock: bool = typer.Option(False, "--lock"),
):
    """Launch the private Voice AI platform. No provider credentials are required."""
    from .workspace.server import serve

    passphrase = None
    if lock:
        passphrase = getpass.getpass(
            "Local workspace passphrase (8+ characters, hidden, not saved): "
        )
        typer.echo("Use username shruti and this passphrase in the browser. Loopback only.")
    serve(
        port,
        database,
        suite=suite,
        frontend=frontend,
        evidence_dir=evidence_dir,
        hub_path=hub_path,
        workspace_passphrase=passphrase,
    )


@app.command("console")
def console(
    port: int = 8766,
    store_dir: Path = Path("private/evidence"),
    sentence_dir: Path = Path("private/sentences"),
    private_config: Path = Path("private/runtime.env"),
    allow_live: bool = typer.Option(False, "--allow-live"),
):
    """Launch a private loopback-only console with no external browser requests."""
    from .web import serve

    serve(port, store_dir, sentence_dir, private_config, allow_live)


@app.command("import-pilot")
def import_pilot(source: Path, target: Path = Path("private/sentences")):
    """Import unapproved local draft; held identifiers are never emitted."""
    from .pilot import import_draft

    out(import_draft(source, target))


@app.command("validate")
def validate(
    suite: Path = typer.Option(Path("datasets/pilot.json"), "--suite", help="Path to suite JSON"),
):
    """Validate a dataset suite schema, assertions, held cases, and SHA-256 hash."""
    from .pilot import validate_suite

    try:
        out(validate_suite(suite))
    except (ValueError, KeyError, OSError) as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(2)


@app.command("digest")
def digest(path: Path):
    out({"sentence_sha256": sentence_digest(read_sentence(path))})


@app.command("screen-text")
def screen_text(path: Path, transcript: str):
    """Offline transcript demonstration. Not evidence about speech."""
    s = read_sentence(path)
    out(
        {
            "source": "user-supplied transcript; not synthesized evidence",
            **screen(transcript, s.assertions).model_dump(mode="json"),
        }
    )


@app.command("review-sentence")
def review_sentence(path: Path, reviewer: str, output: Path):
    """Record a real independent review interactively; never auto-approve."""
    from .store import utc

    s = read_sentence(path)
    if s.case_id == "P06":
        raise typer.BadParameter("P06 is held pending synthetic identifier replacement and review")
    out({"sentence": s.text, "assertions": [a.model_dump() for a in s.assertions]})
    confirm = typer.prompt(
        "Independent fluent Hindi reviewer: type APPROVE only after checking exact meaning, role and synthetic data"
    )
    if confirm != "APPROVE":
        raise typer.Abort()
    if not reviewer.strip():
        raise typer.BadParameter("Reviewer identifier required")
    data = s.model_dump(mode="json")
    data["review"] = {
        "reviewer": reviewer,
        "approved_at": utc(),
        "independent_human": True,
        "approved": True,
        "sentence_sha256": sentence_digest(s),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(Sentence.model_validate(data).model_dump_json(indent=2), encoding="utf-8")
    out({"approved_file": str(output), "sha256": data["review"]["sentence_sha256"]})


@app.command("suggest")
def suggest(
    baseline: Path,
    target: Path = Path("private/suggestions"),
    store_dir: Path = Path("private/evidence"),
    free_credit_confirmed: bool = typer.Option(False, "--free-credit-confirmed"),
):
    """Generate candidate text using a configured Sarvam chat model; never approve or evaluate it."""
    from dataclasses import asdict

    s = read_sentence(baseline)
    if s.case_id == "P06" or not approved(s) or s.representation != "baseline":
        raise typer.BadParameter("Use an independently approved synthetic baseline; P06 is held")
    if not free_credit_confirmed:
        raise typer.BadParameter("Verify available free credits first")
    cap = int(os.getenv("SHRUTI_MAX_LLM_CALLS", "0"))
    if cap < 1:
        raise typer.BadParameter("Set a bounded lifetime LLM call cap")
    model = os.getenv("SARVAM_CANDIDATE_MODEL", "")
    if not model:
        raise typer.BadParameter("Set the private configured candidate model")
    store = Store(store_dir)
    api = Sarvam(get_key())
    run = store.start(s, {"candidate_model": model}, "candidate", uuid.uuid4().hex)
    try:
        store.reserve(run, "llm", cap)
        items, meta = api.propose_variants(s.text, [a.model_dump() for a in s.assertions], model)
        store.event(
            run,
            "llm_candidates",
            {"provider": asdict(meta), "candidates": items, "status": "unapproved"},
        )
        target.mkdir(parents=True, exist_ok=True)
        for item in items:
            candidate = Sentence(
                case_id=s.case_id,
                representation=item["representation"],
                text=item["text"],
                assertions=s.assertions,
                synthetic=True,
                review=None,
            )
            p = target / f"{run}-{candidate.representation}.json"
            p.write_text(candidate.model_dump_json(indent=2), encoding="utf-8")
        out({"candidate_run_id": run, "unapproved_candidates": len(items)})
    except ProviderError as e:
        store.event(
            run, "api_execution_error", {"stage": e.stage, "status": e.status, "kind": e.kind}
        )
        raise typer.Exit(2)
    finally:
        api.close()
        store.close()


@app.command("run-pair")
def run_pair(
    baseline: Path,
    variant: Path,
    store_dir: Path = Path("private/evidence"),
    phase: str = "screening",
    pair_id: str | None = None,
    free_credit_confirmed: bool = typer.Option(
        False,
        "--free-credit-confirmed",
        help="Confirm verified remaining free credits and no paid billing.",
    ),
):
    """One baseline + one variant; no auto-retry, no fallback. Private data only."""
    try:
        b, v = read_sentence(baseline), read_sentence(variant)
        if (
            b.case_id != v.case_id
            or b.representation != "baseline"
            or v.representation == "baseline"
            or b.assertions != v.assertions
        ):
            raise ValueError("Pair must share case and exact assertions with one baseline")
        if not approved(b) or not approved(v):
            raise ValueError("Both exact sentences require independent reviewer approval")
        if phase not in ("screening", "confirmation", "remediation"):
            raise ValueError("Invalid phase")
        if b.case_id == "P06":
            raise ValueError("P06 held")
        if not free_credit_confirmed:
            raise ValueError(
                "Verify free credit balance and explicitly pass --free-credit-confirmed"
            )
        tts_cap = int(os.getenv("SHRUTI_MAX_TTS_CALLS", "0"))
        asr_cap = int(os.getenv("SHRUTI_MAX_ASR_CALLS", "0"))
        if min(tts_cap, asr_cap) < 2:
            raise ValueError(
                "Set lifetime TTS and ASR caps based on free budget, at least 2 each for a pair"
            )
        settings = read_settings()
        store = Store(store_dir)
        api = Sarvam(get_key())
        try:
            pair_id = pair_id or uuid.uuid4().hex
            existing = [r for r in store.rows() if r["pair_id"] == pair_id]
            if phase == "screening" and existing:
                raise ValueError("New screening pair ID required")
            if phase == "confirmation" and len(existing) >= 10:
                raise ValueError("Confirmation pair already has 10 runs")
            if phase == "confirmation" and existing:
                for r in existing:
                    e = store.evidence(r["run_id"])
                    target = b if r["representation"] == "baseline" else v
                    if (
                        r["phase"] != "confirmation"
                        or e["sentence"] != target.model_dump(mode="json")
                        or e["settings"] != settings.model_dump(mode="json")
                    ):
                        raise ValueError(
                            "Confirmation must keep exact text, review and settings fixed"
                        )
            # Reserve capacity for both arms before first request. Individual calls
            # reserve atomically and count even on failure (no billing ambiguity).
            for stage, cap in [("tts", tts_cap), ("asr", asr_cap)]:
                used = store.db.execute(
                    "SELECT count(*) FROM reservations WHERE stage=?", (stage,)
                ).fetchone()[0]
                if used + 2 > cap:
                    raise ValueError(f"{stage} insufficient call capacity for both arms")
            # Confirmation interleaves BA/AB; no cached clip reuse.
            order = (v, b) if phase == "confirmation" and len(existing) // 2 % 2 else (b, v)
            ids = [
                run_one(store, api, s, settings, phase, pair_id, tts_cap, asr_cap) for s in order
            ]
            # IDs only, no private metadata/expected values; blind review remains possible.
            out(
                {
                    "pair_id": pair_id,
                    "run_ids": ids,
                    "next": "Listen without viewing expected values or ASR. Record heard text first.",
                }
            )
        finally:
            api.close()
            store.close()
    except (ValueError, ProviderError) as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(2)


@app.command("control-recording")
def control_recording(
    sentence: Path,
    recording: Path,
    truth: str,
    reviewer: str,
    store_dir: Path = Path("private/evidence"),
    consent_confirmed: bool = typer.Option(False, "--consent-confirmed"),
    free_credit_confirmed: bool = typer.Option(False, "--free-credit-confirmed"),
):
    """Evaluate an existing consenting human recording, not generated speech."""
    from .controls import run_control

    if not free_credit_confirmed or not consent_confirmed:
        raise typer.BadParameter("Confirm consent and verified free credits first")
    if recording.suffix.lower() != ".wav" or recording.stat().st_size > 32 * 1024 * 1024:
        raise typer.BadParameter("Use a local WAV file under 32 MiB")
    s = read_sentence(sentence)
    cap = int(os.getenv("SHRUTI_MAX_ASR_CALLS", "0"))
    if cap < 1:
        raise typer.BadParameter("Set a bounded lifetime ASR call cap")
    store = Store(store_dir)
    api = Sarvam(get_key())
    try:
        out(
            {
                "control_run_id": run_control(
                    store, api, s, recording.read_bytes(), truth, reviewer, consent_confirmed, cap
                )
            }
        )
    finally:
        api.close()
        store.close()


@app.command("controls-report")
def controls_report(store_dir: Path = Path("private/evidence")):
    from .controls import control_report

    store = Store(store_dir)
    try:
        out(control_report(store))
    finally:
        store.close()


@app.command("listen")
def listen(run_id: str, reviewer: str, heard: str, store_dir: Path = Path("private/evidence")):
    """Record a human listener's own transcription before revealing expectation."""
    store = Store(store_dir)
    try:
        store.blind_listen(run_id, reviewer, heard)
        out({"recorded": True, "next": "Now use reveal, then verdict."})
    finally:
        store.close()


@app.command("reveal")
def reveal(run_id: str, reviewer: str, store_dir: Path = Path("private/evidence")):
    store = Store(store_dir)
    try:
        if not store.db.execute(
            "SELECT 1 FROM human_reviews WHERE run_id=? AND reviewer=?", (run_id, reviewer)
        ).fetchone():
            raise typer.BadParameter("Record blind listening first")
        out(store.evidence(run_id))
    finally:
        store.close()


@app.command("verdict")
def verdict(
    run_id: str,
    reviewer: str,
    status: str,
    note: str = "",
    store_dir: Path = Path("private/evidence"),
):
    store = Store(store_dir)
    try:
        store.verdict(run_id, reviewer, status, note)
        out({"recorded": True})
    finally:
        store.close()


@app.command("report")
def report(store_dir: Path = Path("private/evidence"), confirm_pair: str | None = None):
    store = Store(store_dir)
    try:
        out(confirmation(store, confirm_pair) if confirm_pair else matched_report(store))
    finally:
        store.close()


if __name__ == "__main__":
    app()
