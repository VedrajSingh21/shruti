"""Read-only views for local research data. Never render provider settings or credentials."""

from __future__ import annotations

from pathlib import Path

from .console_view import esc
from .controls import control_report
from .experiment import matched_report
from .models import Sentence
from .store import Store, approved


def corpus_summary(directory: Path) -> dict:
    rows = []
    invalid = 0
    held = 0
    for path in sorted(directory.glob("*.json")):
        try:
            if path.is_symlink() or path.stat().st_size > 64 * 1024:
                raise ValueError("Invalid corpus path")
            s = Sentence.model_validate_json(path.read_text(encoding="utf-8"))
            if path.name != f"{s.case_id}-{s.representation}.json":
                raise ValueError("Corpus file does not match its case and representation")
            if s.case_id == "P06":
                held += 1
                continue
        except (OSError, ValueError):
            invalid += 1
            continue
        rows.append(
            {
                "case": s.case_id,
                "representation": s.representation,
                "types": ", ".join(a.type for a in s.assertions),
                "approved": approved(s),
            }
        )
    return {
        "sentences": rows,
        "approved": sum(r["approved"] for r in rows),
        "invalid": invalid,
        "held": held,
    }


def results_summary(store: Store) -> dict:
    rows = store.rows()
    tts = asr = errors = 0
    for row in rows:
        # Read events only. Do not serialize raw evidence or per-run settings.
        stages = {
            stage
            for (stage,) in store.db.execute(
                "SELECT stage FROM events WHERE run_id=?", (row["run_id"],)
            )
        }
        tts += "tts" in stages
        asr += "asr" in stages
        errors += "api_execution_error" in stages
    reservations = {stage: 0 for stage in ("tts", "asr", "llm")}
    for stage, count in store.db.execute("SELECT stage,count(*) FROM reservations GROUP BY stage"):
        if stage in reservations:
            reservations[stage] = count
    return {
        "schema_version": 1,
        "scope": "Private aggregate report; inspect before sharing. Not a statistical significance test.",
        "run_records": len(rows),
        "completed_tts": tts,
        "completed_asr": asr,
        "runs_with_errors": errors,
        "reserved_calls": reservations,
        "screening": matched_report(store),
        "controls": control_report(store),
    }


def metric(value, label: str) -> str:
    return f'<div class="metric"><b>{esc(value)}</b><span>{esc(label)}</span></div>'


def corpus_view(summary: dict) -> str:
    rows = summary["sentences"]
    text = (
        '<div class="eyebrow">Workspace / corpus</div><h1>Research library.</h1>'
        '<p class="lede">Review sentence coverage and approval status without exposing raw research text.</p>'
        '<div class="grid">'
        + metric(len(rows), "Valid synthetic sentences")
        + metric(summary["approved"], "Independently approved")
        + metric(summary["invalid"] + summary["held"], "Invalid or held")
        + '</div><section class="card"><h2>Local corpus inventory</h2>'
    )
    if not rows:
        text += '<p class="notice">No eligible local sentences. Initialize the example or import the private pilot.</p>'
    else:
        text += '<div class="table-wrap"><table><thead><tr><th>Case</th><th>Representation</th><th>Target</th><th>Review</th></tr></thead><tbody>'
        for r in rows:
            state = "Approved" if r["approved"] else "Pending review"
            text += f'<tr><td>{esc(r["case"])}</td><td>{esc(r["representation"])}</td><td>{esc(r["types"])}</td><td><span class="pill {"ok" if r["approved"] else ""}">{state}</span></td></tr>'
        text += "</tbody></table></div>"
    return (
        text
        + '<p class="muted">Import further independently prepared drafts with the documented CLI. Reviews cannot be invented.</p></section>'
    )


def result_view(report: dict) -> str:
    m, c = report["screening"], report["controls"]
    text = (
        '<div class="eyebrow">Workspace / results</div><h1>Evidence, not assumptions.</h1>'
        '<p class="lede">Aggregate results from actual saved local records. A transcript discrepancy alone does not establish a speech error.</p>'
        '<div class="grid">'
        + metric(report["completed_tts"], "Successful TTS records")
        + metric(m["N"], "Human-resolved screening pairs")
        + metric(m["unresolved"], "Unresolved screening pairs")
        + '</div><section class="card"><h2>Matched outcomes</h2>'
    )
    if not m["N"]:
        text += (
            '<p class="notice">No human-resolved screening pairs yet. Rates are not available.</p>'
        )
    text += '<div class="grid four">'
    for code, label in (
        ("A", "Both correct"),
        ("B", "Baseline correct / variant wrong"),
        ("C", "Baseline wrong / variant correct"),
        ("D", "Both wrong"),
    ):
        text += metric(m[code], f"{code} · {label}")
    text += '</div><p class="muted">Resolved denominator only. Unresolved cases are separate.</p></section>'
    text += '<section class="card"><h2>Evaluator controls</h2><div class="grid">'
    for key, label in (
        ("control_recordings", "Human control records"),
        ("FP", "False alarms"),
        ("FN", "Missed errors"),
    ):
        text += metric(c[key], label)
    text += "</div><p>Controls require consenting human recordings and independently verified ground truth.</p></section>"
    text += '<section class="card"><h2>Request ledger</h2><div class="grid">'
    for stage, count in report["reserved_calls"].items():
        text += metric(count, f"{stage.upper()} reserved calls")
    return (
        text
        + '<p class="muted">Reservations include failed attempts and do not establish billed credits.</p><a class="button" href="/results.json" download="shruti-aggregate.json">Download private aggregate JSON</a></section>'
    )


METHOD_VIEW = """<div class="eyebrow">Workspace / protocol</div>
<h1>Listen, compare, verify.</h1>
<p class="lede">A controlled research method for Indian-language speech correctness.</p>
<div class="workflow">
<section class="card"><span class="pill">01 · Prepare</span><h2>Match the meaning</h2>
<p>Choose a fictional baseline and one representation change with identical typed assertions. Obtain independent fluent review.</p></section>
<section class="card"><span class="pill">02 · Generate</span><h2>Hold settings constant</h2>
<p>Use the organizer-authorized TTS and fixed settings. Confirm free credit availability before any live call.</p></section>
<section class="card"><span class="pill">03 · Screen</span><h2>Check critical values</h2>
<p>Use verbatim transcription and deterministic typed extraction. Uncertainty stays unresolved.</p></section>
<section class="card"><span class="pill">04 · Listen</span><h2>Review before revealing</h2>
<p>An independent listener records what they heard before seeing the reference. Never treat ASR as ground truth.</p></section>
<section class="card"><span class="pill">05 · Confirm</span><h2>Repeat and report</h2>
<p>Use five fresh baseline and five fresh variant recordings for candidate regressions. Report exact counts, controls and limitations.</p></section></div>
<p class="notice">No performance claim without resolved human evidence. Private beta identifiers, raw evidence and credentials never go into the public repository.</p>"""
