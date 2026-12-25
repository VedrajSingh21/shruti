"""Read-only views for local research data. Never render provider settings or credentials."""

from __future__ import annotations

import json
from pathlib import Path

from .console_view import esc, mascot_widget
from .controls import control_report
from .experiment import matched_report
from .models import Sentence
from .normalize import canon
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


def _pct(val: float | None) -> str:
    return f"{val * 100:.1f}%" if val is not None else "N/A"


def result_view(report: dict) -> str:
    m, c = report["screening"], report["controls"]
    mascot_state = (
        "completed"
        if m["N"] and not m["unresolved"]
        else ("review_needed" if report["completed_tts"] and not m["N"] else "idle")
    )
    text = (
        '<div class="eyebrow">Workspace / results</div><h1>Evidence, not assumptions.</h1>'
        '<p class="lede">Aggregate results from actual saved local records. A transcript discrepancy alone does not establish a speech error.</p>'
        + mascot_widget(mascot_state)
        + '<div class="grid">'
        + metric(report["completed_tts"], "Successful TTS records")
        + metric(m["N"], "Human-resolved screening pairs")
        + metric(m["unresolved"], "Unresolved screening pairs")
        + '</div><section class="card"><h2>Reliability matrix (matched pairs)</h2>'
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
    text += '</div><div class="grid">'
    text += metric(_pct(m["regression_rate"]), "Regression rate (B / N)")
    text += metric(_pct(m["improvement_rate"]), "Improvement rate (C / N)")
    text += metric(_pct(m["net_regression"]), "Net difference ((B - C) / N)")
    text += '</div><p class="muted">Resolved denominator only (N = A + B + C + D). Unresolved cases are separate. Descriptive counts only; not a statistical significance claim.</p></section>'
    text += '<section class="card"><h2>Evaluator controls</h2><div class="grid">'
    for key, label in (
        ("control_recordings", "Human control records"),
        ("FP", "False alarms"),
        ("FN", "Missed errors"),
    ):
        text += metric(c[key], label)
    text += "</div><p>Controls require consenting human recordings and independently verified ground truth.</p></section>"
    text += '<section class="card"><h2>Request ledger &amp; exports</h2><div class="grid">'
    for stage, count in report["reserved_calls"].items():
        text += metric(count, f"{stage.upper()} reserved calls")
    return (
        text
        + '<p class="muted">Reservations include failed attempts and do not establish billed credits.</p>'
        + '<a class="button" href="/results.json" download="shruti-aggregate.json">Download private aggregate JSON</a> '
        + '<a class="button secondary" href="/report.md" download="shruti-findings.md">Download Markdown report</a></section>'
    )


def runs_view(store: Store) -> str:
    rows = store.rows()
    text = (
        '<div class="eyebrow">Workspace / experiment runs</div><h1>Experiment runs.</h1>'
        '<p class="lede">Every synthesis attempt, verbatim ASR screen, audio checksum, and human verdict.</p>'
    )
    if not rows:
        return (
            text
            + mascot_widget("idle", "No experiment runs recorded yet.")
            + '<section class="card"><p class="notice">No runs recorded yet. Approve a pair in the <a href="/lab">Lab</a> or run <code>shruti run-pair</code>.</p></section>'
        )
    text += '<section class="card"><div class="table-wrap"><table><thead><tr><th>Run ID</th><th>Case</th><th>Variant</th><th>Phase</th><th>Screen</th><th>Human verdict</th><th>Audio</th></tr></thead><tbody>'
    for r in rows:
        rid = r["run_id"]
        events = {
            stage: json.loads(payload)
            for stage, payload in store.db.execute(
                "SELECT stage, payload FROM events WHERE run_id=? ORDER BY id", (rid,)
            )
        }
        screen_status = events.get("screen", {}).get("status")
        if "api_execution_error" in events:
            screen_status = f"api_execution_error ({events['api_execution_error'].get('kind', '')})"
        verdict = store.latest_verdict(rid) or "Pending review"
        has_audio = (store.audio / f"{rid}.wav").is_file()
        audio_cell = (
            f'<audio controls preload="none" src="/audio/{esc(rid)}" style="max-width:190px;height:32px"></audio>'
            if has_audio
            else '<span class="muted">None</span>'
        )
        text += (
            f'<tr><td><a href="/runs/{esc(rid)}"><code>{esc(rid[:10])}</code></a></td>'
            f"<td>{esc(r['case_id'])}</td>"
            f"<td>{esc(r['representation'])}</td>"
            f"<td>{esc(r['phase'])}</td>"
            f'<td><span class="pill">{esc(screen_status or "pending")}</span></td>'
            f"<td>{esc(verdict)}</td>"
            f"<td>{audio_cell}</td></tr>"
        )
    text += "</tbody></table></div></section>"
    return text


def run_detail_view(store: Store, run_id: str) -> str:
    row = store.db.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
    if not row:
        raise LookupError("Run not found")
    cols = [d[0] for d in store.db.execute("SELECT * FROM runs LIMIT 0").description]
    r = dict(zip(cols, row))
    sentence = json.loads(r["sentence_json"])
    events = [
        (stage, json.loads(payload), created)
        for stage, payload, created in store.db.execute(
            "SELECT stage, payload, created FROM events WHERE run_id=? ORDER BY id", (run_id,)
        )
    ]
    by_stage = {stage: payload for stage, payload, _ in events}
    verdict = store.latest_verdict(run_id)
    screen_status = by_stage.get("screen", {}).get("status", "pending")
    m_state = (
        "completed"
        if verdict
        else (
            "mismatch"
            if screen_status == "suspected_mismatch"
            else ("pass" if screen_status == "automated_pass" else "idle")
        )
    )
    text = (
        f'<a href="/runs">← All runs</a><div class="eyebrow" style="margin-top:12px">Run {esc(run_id)}</div>'
        f"<h1>{esc(r['case_id'])} · {esc(r['representation'])}</h1>"
        + mascot_widget(m_state)
        + f'<section class="card"><h2>Input &amp; metadata</h2>'
        f'<div class="script">{esc(sentence.get("text", ""))}</div>'
        f'<p class="muted">Phase: {esc(r["phase"])} · Pair ID: <code>{esc(r["pair_id"])}</code> · Created: {esc(r["created"])} · Digest: <code>{esc(r["digest"][:16])}</code></p></section>'
    )
    has_audio = (store.audio / f"{run_id}.wav").is_file()
    if has_audio or "tts" in by_stage:
        tts = by_stage.get("tts", {})
        text += '<section class="card"><h2>Synthesized audio</h2>'
        if has_audio:
            text += f'<audio controls src="/audio/{esc(run_id)}"></audio>'
        text += f'<p class="muted">SHA-256: <code>{esc(tts.get("sha256", "n/a"))}</code> · Duration: {esc(tts.get("duration_seconds", "n/a"))}s · Latency: {esc(tts.get("provider", {}).get("latency_ms", "n/a"))}ms</p></section>'
    if "asr" in by_stage:
        raw_asr = by_stage["asr"].get("transcript", "")
        text += (
            '<section class="card"><h2>Verbatim ASR transcript</h2>'
            f'<div class="script">{esc(raw_asr)}</div>'
            f'<p class="muted">Normalized: <code>{esc(canon(raw_asr))}</code> · Model: {esc(by_stage["asr"].get("model", ""))} ({esc(by_stage["asr"].get("mode", ""))})</p></section>'
        )
    if "screen" in by_stage:
        scr = by_stage["screen"]
        text += f'<section class="card"><h2>Typed verification ({esc(scr.get("status", ""))})</h2>'
        for res in scr.get("results", []):
            a = res["assertion"]
            text += (
                f"<p><strong>{esc(a['target_role'])}</strong> ({esc(a['type'])}) — "
                f"Expected: <code>{esc(a['expected'])} {esc(a.get('unit') or '')}</code> · "
                f"Observed: <code>{esc(res.get('observed'))}</code> · "
                f'<span class="pill">{esc(res["status"])}</span><br>'
                f'<span class="muted">{esc(res["detail"])}</span></p>'
            )
        text += "</section>"
    if "api_execution_error" in by_stage:
        err = by_stage["api_execution_error"]
        text += f'<section class="card"><h2>API / Execution error</h2><p class="error">{esc(err)}</p></section>'
    reviews = store.db.execute(
        "SELECT created, reviewer, heard, verdict, note FROM human_reviews WHERE run_id=? ORDER BY id",
        (run_id,),
    ).fetchall()
    text += '<section class="card"><h2>Human listening verdicts</h2>'
    if not reviews:
        text += '<p class="notice">No human listening recorded yet. Use <a href="/blind">Blind listening</a>.</p>'
    else:
        for created, reviewer, heard, v, note in reviews:
            text += f"<p><strong>{esc(reviewer)}</strong> ({esc(created)}): heard <code>{esc(heard)}</code> → <strong>{esc(v or 'listening only')}</strong> {esc(note or '')}</p>"
    text += "</section>"
    return text


def markdown_report(report: dict) -> str:
    m, c = report["screening"], report["controls"]
    lines = [
        "# Shruti — Speech Reliability Findings Report",
        "",
        f"> Scope: {report['scope']}",
        "",
        "## Summary",
        f"- Run records: {report['run_records']}",
        f"- Completed TTS: {report['completed_tts']}",
        f"- Completed ASR: {report['completed_asr']}",
        f"- Runs with API/execution errors: {report['runs_with_errors']}",
        "",
        "## Matched-Pair Reliability Matrix (Human-Resolved)",
        f"- Resolved pairs (N): {m['N']}",
        f"- Unresolved pairs: {m['unresolved']}",
        f"- A (Both correct): {m['A']}",
        f"- B (Baseline correct / Variant wrong): {m['B']}",
        f"- C (Baseline wrong / Variant correct): {m['C']}",
        f"- D (Both wrong): {m['D']}",
        f"- Regression rate (B / N): {_pct(m['regression_rate'])}",
        f"- Improvement rate (C / N): {_pct(m['improvement_rate'])}",
        f"- Net difference ((B - C) / N): {_pct(m['net_regression'])}",
        "",
        "## Evaluator Controls",
        f"- Human control recordings: {c['control_recordings']}",
        f"- False alarms (FP): {c['FP']}",
        f"- Missed errors (FN): {c['FN']}",
        "",
        "## Limitations",
        f"- {m['limitations']}",
    ]
    return "\n".join(lines) + "\n"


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
