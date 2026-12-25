"""Loopback-only research console; secrets are held in the active process, not Git.

Start privately with `shruti console --private-config private/runtime.env`.
The console never sends or displays credentials, and does not expose a public server.
"""

from __future__ import annotations

import json
import os
import secrets
import threading
import time
import uuid
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .console_view import esc, mascot_widget, page
from .dashboard import (
    METHOD_VIEW,
    corpus_summary,
    corpus_view,
    markdown_report,
    result_view,
    results_summary,
    run_detail_view,
    runs_view,
)
from .experiment import confirmation, matched_report, run_one
from .lab import eligible_pairs, lifetime_budget, plan_pair, read_pair, record_pair_review
from .models import Review, RunSettings, Sentence
from .provider import ProviderError, Sarvam
from .store import Store, approved, sentence_digest, utc

_CONFIG = {
    "SARVAM_TTS_MODEL",
    "SARVAM_TTS_VOICE",
    "SARVAM_CANDIDATE_MODEL",
    "SHRUTI_MAX_TTS_CALLS",
    "SHRUTI_MAX_ASR_CALLS",
    "SHRUTI_MAX_LLM_CALLS",
}


def private_config(path: Path) -> dict[str, str]:
    vals = {k: os.environ[k] for k in _CONFIG if k in os.environ}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            k, sep, v = line.partition("=")
            if sep and k.strip() in _CONFIG:
                vals[k.strip()] = v.strip().strip("\"'")
    return vals


@dataclass
class ConsoleState:
    store_dir: Path
    sentence_dir: Path
    config: dict[str, str]
    allow_live: bool = False
    csrf: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    key: str | None = field(default=None, repr=False)
    key_deadline: float = 0.0
    busy: bool = False
    message: str = ""
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def has_key(self) -> bool:
        if self.key is not None and time.monotonic() >= self.key_deadline:
            self.key = None
        return bool(self.key)

    def read_pair(self) -> tuple[Sentence, Sentence]:
        return tuple(
            Sentence.model_validate_json(
                (self.sentence_dir / f"P01-{rep}.json").read_text(encoding="utf-8")
            )
            for rep in ("baseline", "number_format")
        )  # type: ignore


class Console(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, state: ConsoleState):
        self.state = state
        super().__init__(("127.0.0.1", port), Handler)


class Handler(BaseHTTPRequestHandler):
    server: Console
    max_request_size = 12000

    def log_message(self, *_):
        pass  # no credentials/requests in logs

    def _safe_host(self):
        port = self.server.server_port
        host = self.headers.get("Host", "")
        return host in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _headers(self, status=200, typ="text/html; charset=utf-8", length=None):
        self.send_response(status)
        self.send_header("Content-Type", typ)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; media-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.end_headers()

    def _send(self, body: bytes, status=200, typ="text/html; charset=utf-8"):
        self._headers(status, typ, len(body))
        self.wfile.write(body)

    def _reject(self, status=400):
        self._send(
            page(
                "Request blocked",
                "<h1>Request blocked.</h1><p>Only valid local research-console requests are accepted.</p>",
            ),
            status,
        )

    def _form(self, action: str, content: str, button: str, disabled=False):
        return f'<form method="post" action="{esc(action)}"><input type="hidden" name="csrf" value="{esc(self.server.state.csrf)}">{content}<button {"disabled" if disabled else ""}>{esc(button)}</button></form>'

    def _redirect(self):
        self.send_response(303)
        self.send_header("Location", "/")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _drain_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return
        if 0 < length <= self.max_request_size:
            self.rfile.read(length)

    def _read_form(self):
        # A no-referrer policy can cause browsers to emit Origin: null on
        # form navigations. same-origin preserves a real local Origin without
        # leaking a referrer off-site. Match the exact validated Host.
        if not self._safe_host() or self.headers.get("Origin") != f"http://{self.headers['Host']}":
            self._drain_body()
            return None
        if self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
            self._drain_body()
            return None
        if not self.headers.get("Content-Type", "").startswith("application/x-www-form-urlencoded"):
            self._drain_body()
            return None
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= self.max_request_size:
                return None
            parsed = {
                k: v[0]
                for k, v in parse_qs(
                    self.rfile.read(length).decode(), keep_blank_values=True, max_num_fields=20
                ).items()
                if len(v) == 1
            }
        except (ValueError, UnicodeError):
            return None
        if not secrets.compare_digest(parsed.get("csrf", ""), self.server.state.csrf):
            return None
        return parsed

    def do_GET(self):
        if not self._safe_host():
            return self._reject(403)
        route = urlsplit(self.path).path
        state = self.server.state
        if route == "/":
            return self._home()
        if route == "/blind":
            return self._blind()
        if route == "/corpus":
            return self._send(
                page(
                    "Research library",
                    corpus_view(corpus_summary(state.sentence_dir))
                    + self._form("/seed-examples", "", "Add unapproved public sample cases"),
                )
            )
        if route == "/lab":
            return self._lab()
        if route == "/method":
            return self._send(page("Research method", METHOD_VIEW))
        if route == "/runs":
            with_store = Store(state.store_dir)
            try:
                return self._send(page("Experiment runs", runs_view(with_store)))
            finally:
                with_store.close()
        if route.startswith("/runs/"):
            rid = route.removeprefix("/runs/")
            if len(rid) != 32 or not all(c in "0123456789abcdef" for c in rid):
                return self._reject(404)
            with_store = Store(state.store_dir)
            try:
                return self._send(page("Experiment runs", run_detail_view(with_store, rid)))
            except LookupError:
                return self._reject(404)
            finally:
                with_store.close()
        if route in ("/results", "/results.json", "/report.md"):
            with_store = Store(state.store_dir)
            try:
                report = results_summary(with_store)
                if route == "/results.json":
                    return self._send(json.dumps(report, indent=2).encode(), typ="application/json")
                if route == "/report.md":
                    return self._send(
                        markdown_report(report).encode("utf-8"),
                        typ="text/markdown; charset=utf-8",
                    )
                return self._send(page("Evidence report", result_view(report)))
            finally:
                with_store.close()
        if route.startswith("/audio/"):
            run = route.removeprefix("/audio/")
            if len(run) != 32 or not all(c in "0123456789abcdef" for c in run):
                return self._reject(404)
            s = Store(state.store_dir)
            try:
                s._has_run(run)
                p = s.audio / f"{run}.wav"
                if not p.is_file() or p.stat().st_size > 32 * 1024 * 1024:
                    return self._reject(404)
                self._send(p.read_bytes(), typ="audio/wav")
            except ValueError:
                self._reject(404)
            finally:
                s.close()
            return
        if route == "/health":
            return self._send(b'{"status":"ready"}', typ="application/json")
        self._reject(404)

    def _home(self):
        state = self.server.state
        s = Store(state.store_dir)
        try:
            rows = s.rows()
            stats = matched_report(s)
            num_audio = sum((s.audio / f"{r['run_id']}.wav").is_file() for r in rows)
            m_state = (
                "generating"
                if state.busy
                else (
                    "review_needed"
                    if num_audio and not stats["N"]
                    else ("completed" if stats["N"] and not stats["unresolved"] else "idle")
                )
            )
            top = f'<div class="eyebrow">Controlled speech research · Private workspace</div><h1>Listen carefully.<br>Preserve what matters.</h1><p class="lede">Compare a verified baseline and a controlled text variation. The transcript screens for risk; only independent human listening can confirm what the speech actually said.</p>{mascot_widget(m_state)}<div class="grid"><div class="metric"><b>{num_audio}</b><span>Actual saved audio clips</span></div><div class="metric"><b>{stats["N"]}</b><span>Human-resolved screening pairs</span></div><div class="metric"><b>{stats["unresolved"]}</b><span>Unresolved or incomplete pairs</span></div></div>'
            top += '<div class="hero-panel"><h2>Research workspace</h2><p>Review the local corpus, run a controlled pilot and record independent listening. The API key remains in the local Python process.</p><a class="button" href="/corpus">View corpus</a> <a class="button" href="/runs">View runs</a> <a class="button" href="/results">View evidence</a> <a class="button" href="/method">Read protocol</a></div>'
            if state.message:
                top += f'<p class="notice" role="status">{esc(state.message)}</p>'
            try:
                b, v = state.read_pair()
                is_approved = approved(b) and approved(v)
                pair_available = True
            except (OSError, ValueError):
                b = v = None
                is_approved = False
                pair_available = False
            if pair_available:
                review = f'<section class="card"><span class="pill {"ok" if is_approved else ""}">{"Approved" if is_approved else "Needs independent review"}</span><h2>01 · First controlled pair</h2><div class="row"><div><h3>Baseline</h3><div class="script">{esc(b.text)}</div></div><div><h3>Number format</h3><div class="script">{esc(v.text)}</div></div></div><p>Expected exact target: {esc("; ".join(f"{a.expected} {a.unit or a.type} ({a.target_role})" for a in b.assertions))}. A fluent independent human must confirm both sentences carry this meaning, with no real personal data.</p>'
                if not is_approved:
                    review += self._form(
                        "/review",
                        '<label>Reviewer alias (actual human)</label><input required type="text" name="reviewer" maxlength="80" autocomplete="off"><div class="checks"><label><input required type="checkbox" name="attest" value="yes">I am an independent fluent Hindi reviewer (or am accurately recording their explicit approval); I verified both displayed sentences, role and exact expected meaning.</label></div>',
                        "Record actual review",
                    )
                review += "</section>"
            else:
                review = '<section class="card"><h2>01 · Pilot unavailable</h2><p>Import the private unapproved pilot first. No real requests are enabled.</p></section>'
            key_ready = state.has_key()
            config_ready = bool(
                state.config.get("SARVAM_TTS_MODEL") and state.config.get("SARVAM_TTS_VOICE")
            )
            setup = '<section class="card" id="api-session"><h2>02 · Private API session</h2><p>Key input is masked and held in this local process for up to 30 minutes. It is not stored or displayed. No API request occurs on key entry. Do not paste a .env file or other secrets.</p>'
            if not state.allow_live:
                setup += '<p class="notice">Offline-only mode. Start explicitly with --allow-live to enable a free-credit pilot.</p>'
            elif key_ready:
                setup += '<p class="pill ok">Session key configured</p>' + self._form(
                    "/clear-key", "", "Clear session key"
                )
            else:
                setup += self._form(
                    "/key",
                    '<label>Sarvam API key</label><input required type="password" name="api_key" maxlength="512" autocomplete="off" spellcheck="false">',
                    "Configure in memory",
                )
            has_tts = bool(
                s.db.execute("SELECT 1 FROM events WHERE stage='tts' LIMIT 1").fetchone()
            )
            setup += f'<p class="muted">Private model configuration: {"ready" if config_ready else "missing"}. {"TTS access has been proven by a saved successful synthesis." if has_tts else "Access has not been proven until the first successful response."}</p>'
            if not config_ready:
                setup += '<p class="notice">Stop this console and run setup-local --configure to enter the private model and speaker identifiers from your organizer guide.</p>'
            setup += "</section>"
            pilot = '<section class="card"><h2>03 · First live run</h2><p>Exactly two freshly synthesized clips followed by two verbatim ASR calls. No retry, no substitution. Call reservations count even if an API request fails. An actual independent review, active key and verified free credits are required.</p>'
            already = bool([r for r in rows if r["phase"] == "screening" and r["case_id"] == "P01"])
            if state.busy:
                pilot += '<p class="notice">Run underway. Refresh this page to check status. No duplicate request will be sent.</p>'
            elif already:
                pilot += '<p class="notice">The first pair has already been attempted. Review evidence before any new run.</p>'
            else:
                pilot += self._form(
                    "/run",
                    '<label>Available free hackathon credits as shown in your account</label><input type="text" required name="credits" inputmode="decimal" maxlength="20"><div class="checks"><label><input type="checkbox" required name="free_only" value="yes">I verified the current account balance and that these calls use available free hackathon credits only, with no card charge or paid top-up. I authorize this one first pair.</label></div>',
                    "Run the reviewed pair",
                    disabled=not (state.allow_live and key_ready and config_ready and is_approved),
                )
            pilot += "</section>"
            review_runs = '<section class="card"><h2>04 · Blind listening evidence</h2><p>Use a separate listener who has not seen the test script or expected value. The listening workspace shows opaque clip IDs, not baseline/variant or expected values.</p><a class="button" href="/blind">Open blind listening workspace</a></section>'
            self._send(page("Research console", top + review + setup + pilot + review_runs))
        finally:
            s.close()

    def _lab(self):
        state = self.server.state

        query = parse_qs(urlsplit(self.path).query)
        pairs = eligible_pairs(state.sentence_dir)
        selected = query.get("pair", [""])[0]
        choices = {f"{case}/{rep}": (case, rep) for case, rep in pairs}
        if not selected and choices:
            selected = next(iter(choices))
        body = '<div class="eyebrow">Workspace / experiment lab</div><h1>Controlled experiment lab.</h1><p class="lede">Choose an eligible baseline and representation. Each live click authorizes one fresh pair only; budgets and independent review remain required.</p>'
        if state.message:
            body += f'<p class="notice" role="status">{esc(state.message)}</p>'
        if not choices:
            return self._send(
                page(
                    "Experiment lab",
                    body
                    + '<p class="notice">No eligible pairs. Import the private pilot or seed the public examples.</p>',
                )
            )
        if selected not in choices:
            return self._reject(400)
        options = "".join(
            f'<option value="{esc(k)}" {"selected" if k == selected else ""}>{esc(k)}</option>'
            for k in choices
        )
        body += f'<section class="card"><h2>Select experiment</h2><form action="/lab" method="get"><label for="pair">Eligible case and representation</label><select id="pair" name="pair">{options}</select><button>Open pair</button></form></section>'
        case, rep = choices[selected]
        b, v = read_pair(state.sentence_dir, case, rep)
        expected = "; ".join(
            f"{a.expected} {a.unit or a.type} ({a.target_role})" for a in b.assertions
        )
        fields = f'<input type="hidden" name="case" value="{esc(case)}"><input type="hidden" name="representation" value="{esc(rep)}"><input type="hidden" name="bdigest" value="{sentence_digest(b)}"><input type="hidden" name="vdigest" value="{sentence_digest(v)}">'
        body += f'<section class="card"><h2>Review this exact pair</h2><div class="row"><div><h3>Baseline</h3><div class="script">{esc(b.text)}</div></div><div><h3>Variant</h3><div class="script">{esc(v.text)}</div></div></div><p>Exact target: {esc(expected)}</p>'
        ready = approved(b) and approved(v)
        if ready:
            body += '<p class="pill ok">Both sentences independently approved</p>'
        else:
            body += self._form(
                "/lab/review",
                fields
                + '<label>Actual fluent independent reviewer alias</label><input required name="reviewer" maxlength="80"><div class="checks"><label><input required type="checkbox" name="attest" value="yes">The reviewer independently verified exactly these sentences, identical meaning and fictional data. I am accurately recording that approval.</label></div>',
                "Record exact review",
            )
        body += "</section>"
        s = Store(state.store_dir)
        try:
            try:
                budget = lifetime_budget(state.config, s)
                capacity = all(x["remaining"] >= 2 for x in budget.values())
                counters = " · ".join(
                    f"{stage.upper()}: {x['used']}/{x['cap']} reserved"
                    for stage, x in budget.items()
                )
            except ValueError:
                capacity = False
                counters = "Invalid configured lifetime caps"
            key_ready = state.has_key()
            cfg_ready = bool(
                state.config.get("SARVAM_TTS_MODEL") and state.config.get("SARVAM_TTS_VOICE")
            )
            body += f'<section class="card"><h2>Run next pair</h2><p>{esc(counters)}</p><p class="muted">Caps are in private/runtime.env; increase only after checking free-credit balance and actual provider charges. The initial default reserves at most two TTS and two ASR calls for the first pair.</p>'
            if not key_ready:
                body += '<p><a href="/#api-session">Configure the local session key</a> first.</p>'
            if not capacity:
                body += '<p class="notice">Insufficient lifetime reservations for both arms. No calls will be made.</p>'
            body += self._form(
                "/lab/run",
                fields
                + '<label>Phase</label><select name="phase"><option value="screening">Screening: new pair</option><option value="confirmation">Confirmation: one fresh repeat of five</option></select><label>Actual available free credits</label><input required type="text" name="credits" inputmode="decimal" maxlength="20"><div class="checks"><label><input required type="checkbox" name="free_only" value="yes">I verified enough free credits for exactly this pair; no paid charge or top-up.</label></div>',
                "Run one reviewed pair",
                disabled=not (
                    ready
                    and key_ready
                    and cfg_ready
                    and capacity
                    and state.allow_live
                    and not state.busy
                ),
            )
            groups = {
                r["pair_id"]
                for r in s.rows()
                if r["phase"] == "confirmation" and r["case_id"] == case
            }
            body += '</section><section class="card"><h2>Confirmation sets</h2>'
            if not groups:
                body += '<p class="muted">No confirmation records yet.</p>'
            for group in sorted(groups):
                result = confirmation(s, group)
                body += f"<p><code>{esc(group[:12])}</code> · {esc(result.get('baseline_runs', 0))} baseline / {esc(result.get('variant_runs', 0))} variant · {esc(result.get('result', result.get('status', 'Inspect evidence')))}</p>"
            body += "</section>"
        finally:
            s.close()
        return self._send(page("Experiment lab", body))

    def _blind(self):
        state = self.server.state
        s = Store(state.store_dir)
        try:
            rows = sorted(s.rows(), key=lambda r: r["run_id"])
            body = '<div class="eyebrow">Independent listening workspace</div><h1>What did you hear?</h1><p class="lede">Listen to each clip without seeing the research scripts or automated screen. Record your own heard text before requesting a reveal. Opaque IDs do not identify the representation.</p>'
            if state.message:
                body += f'<p role="status" class="notice">{esc(state.message)}</p>'
            if not rows:
                body += '<section class="card"><h2>No actual experiment evidence yet</h2><p>Return to the research console after an authorized run. No synthetic test fixture is treated as speech evidence.</p></section>'
            for r in rows:
                rid = r["run_id"]
                p = s.audio / f"{rid}.wav"
                body += f'<section class="card"><h2>Run {esc(rid[:12])}</h2>'
                if p.is_file():
                    body += f'<audio controls preload="none" src="/audio/{esc(rid)}"></audio>'
                    body += self._form(
                        "/listen",
                        f'<input type="hidden" name="run" value="{esc(rid)}"><label>Listener alias</label><input required name="reviewer" type="text" maxlength="80"><label>Write exactly what you heard</label><textarea required name="heard" maxlength="2000"></textarea>',
                        "Record blind listening",
                    )
                    body += self._form(
                        "/reveal",
                        f'<input type="hidden" name="run" value="{esc(rid)}"><label>Your same listener alias (only after recording heard text)</label><input required name="reviewer" type="text" maxlength="80">',
                        "Reveal this run",
                    )
                else:
                    body += '<p class="muted">No audio saved; execution incomplete or failed.</p>'
                body += "</section>"
            self._send(page("Blind listening", body))
        finally:
            s.close()

    def _reveal(self, run: str, reviewer: str):
        s = Store(self.server.state.store_dir)
        try:
            if not s.db.execute(
                "SELECT 1 FROM human_reviews WHERE run_id=? AND reviewer=?", (run, reviewer)
            ).fetchone():
                return self._reject(403)
            e = s.evidence(run)
            shown = {
                "reference": e["sentence"]["text"],
                "assertions": e["sentence"]["assertions"],
                "screen": [ev["data"] for ev in e["events"] if ev["stage"] in ("asr", "screen")],
            }
            body = f'<h1>Compare your recording.</h1><div class="card"><pre>{esc(json.dumps(shown, ensure_ascii=False, indent=2))}</pre></div>'
            body += self._form(
                "/verdict",
                f'<input type="hidden" name="run" value="{esc(run)}"><input type="hidden" name="reviewer" value="{esc(reviewer)}"><label>Human judgment</label><select name="verdict"><option value="unresolved_evaluation">Unresolved</option><option value="human_verified_pass">Human-verified pass</option><option value="human_confirmed_speech_failure">Human-confirmed speech failure</option><option value="ambiguous_input">Ambiguous input</option></select><label>Note</label><textarea name="note" maxlength="500"></textarea>',
                "Save judgment",
            )
            self._send(page("Compare after listening", body))
        finally:
            s.close()

    def do_POST(self):
        p = self._read_form()
        if p is None:
            return self._reject(403)
        state = self.server.state
        route = urlsplit(self.path).path
        if route == "/reveal":
            return self._reveal(p.get("run", ""), p.get("reviewer", "")[:80])
        try:
            with state.lock:
                if route == "/seed-examples":
                    from .starter import seed_public_examples

                    n = seed_public_examples(state.sentence_dir)
                    state.message = (
                        f"Added {n} unapproved public example sentences. No API requests made."
                    )
                    self.send_response(303)
                    self.send_header("Location", "/corpus")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
                elif route == "/review":
                    if p.get("attest") != "yes" or not p.get("reviewer", "").strip():
                        raise ValueError("Actual human review is required")
                    b, v = state.read_pair()
                    if approved(b) or approved(v):
                        raise ValueError(
                            "Existing review is immutable; use a new revision for corrections"
                        )
                    for s in (b, v):
                        rev = Review(
                            reviewer=p["reviewer"].strip()[:80],
                            approved_at=utc(),
                            independent_human=True,
                            approved=True,
                            sentence_sha256=sentence_digest(s),
                        )
                        s.review = rev
                        dest = state.sentence_dir / f"{s.case_id}-{s.representation}.json"
                        tmp = dest.with_suffix(".tmp")
                        tmp.write_text(s.model_dump_json(indent=2), encoding="utf-8")
                        os.chmod(tmp, 0o600)
                        os.replace(tmp, dest)
                    state.message = "Independent human review recorded. No requests have been made."
                elif route in ("/lab/review", "/lab/run"):
                    from urllib.parse import urlencode

                    case, rep = p.get("case", ""), p.get("representation", "")
                    b, v = read_pair(state.sentence_dir, case, rep)
                    digests = (p.get("bdigest", ""), p.get("vdigest", ""))
                    if digests != (sentence_digest(b), sentence_digest(v)):
                        raise ValueError("Displayed pair changed")
                    if route == "/lab/review":
                        if p.get("attest") != "yes":
                            raise ValueError("Actual independent review required")
                        n = record_pair_review(
                            state.sentence_dir, b, v, p.get("reviewer", ""), digests
                        )
                        state.message = f"Recorded {n} exact sentence reviews; no requests made."
                    else:
                        if (
                            not state.allow_live
                            or state.busy
                            or not state.has_key()
                            or p.get("free_only") != "yes"
                        ):
                            raise ValueError("Session or free-credit authorization missing")
                        try:
                            credit = Decimal(p.get("credits", "0"))
                        except InvalidOperation:
                            raise ValueError("Invalid reported balance") from None
                        if not credit.is_finite() or credit <= 0:
                            raise ValueError("Positive free credit balance required")
                        settings = RunSettings(
                            model=state.config.get("SARVAM_TTS_MODEL", ""),
                            speaker=state.config.get("SARVAM_TTS_VOICE", ""),
                        )
                        store = Store(state.store_dir)
                        try:
                            plan = plan_pair(
                                store, b, v, settings, p.get("phase", ""), state.config
                            )
                        finally:
                            store.close()
                        key = state.key
                        state.busy = True
                        state.message = "Reviewed pair in progress. No automatic retries."
                        threading.Thread(
                            target=self._run_planned_pair,
                            args=(key, b, v, settings, str(credit), plan),
                            daemon=True,
                        ).start()
                    self.send_response(303)
                    self.send_header("Location", "/lab?" + urlencode({"pair": f"{case}/{rep}"}))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
                elif route == "/key":
                    if not state.allow_live or state.busy:
                        raise ValueError("Live mode not enabled or busy")
                    k = p.get("api_key", "").strip()
                    if not 12 <= len(k) <= 512 or any(ch.isspace() for ch in k):
                        raise ValueError(
                            "Provide only a valid-looking API key, not an environment file"
                        )
                    state.key = k
                    state.key_deadline = time.monotonic() + 1800
                    state.message = "Key configured in memory. No API requests have been made."
                elif route == "/clear-key":
                    state.key = None
                    state.key_deadline = 0
                    state.message = "Session key cleared."
                elif route == "/run":
                    if not state.allow_live or state.busy or not state.has_key():
                        raise ValueError("Live session not ready")
                    if p.get("free_only") != "yes":
                        raise ValueError("Free-credit confirmation required")
                    try:
                        credit = Decimal(p.get("credits", "0"))
                    except InvalidOperation:
                        raise ValueError("Invalid credit balance") from None
                    if not credit.is_finite() or credit <= 0:
                        raise ValueError("Positive free credit balance required")
                    b, v = state.read_pair()
                    if not approved(b) or not approved(v) or b.assertions != v.assertions:
                        raise ValueError("Exact independent pair review required")
                    settings = RunSettings(
                        model=state.config.get("SARVAM_TTS_MODEL", ""),
                        speaker=state.config.get("SARVAM_TTS_VOICE", ""),
                    )
                    # Console first-run is always two calls per API, irrespective of other caps.
                    s = Store(state.store_dir)
                    try:
                        if any(
                            r["case_id"] == "P01" and r["phase"] == "screening" for r in s.rows()
                        ):
                            raise ValueError("First pair already attempted")
                        for stage in ("tts", "asr"):
                            if (
                                s.db.execute(
                                    "SELECT count(*) FROM reservations WHERE stage=?", (stage,)
                                ).fetchone()[0]
                                > 0
                            ):
                                raise ValueError(
                                    "Existing call reservations; use explicit CLI review"
                                )
                    finally:
                        s.close()
                    key = state.key
                    state.busy = True
                    state.message = "First pair in progress. No automatic retries."
                    threading.Thread(
                        target=self._live_pair, args=(key, b, v, settings, str(credit)), daemon=True
                    ).start()
                elif route in ("/listen", "/verdict"):
                    s = Store(state.store_dir)
                    try:
                        if route == "/listen":
                            s.blind_listen(
                                p.get("run", ""),
                                p.get("reviewer", "")[:80],
                                p.get("heard", "")[:2000],
                            )
                            state.message = "Blind listening recorded; reveal the reference now."
                        else:
                            s.verdict(
                                p.get("run", ""),
                                p.get("reviewer", "")[:80],
                                p.get("verdict", ""),
                                p.get("note", "")[:500],
                            )
                            state.message = "Human judgment recorded."
                    finally:
                        s.close()
                else:
                    return self._reject(404)
            if route in ("/listen", "/verdict"):
                self.send_response(303)
                self.send_header("Location", "/blind")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
            else:
                self._redirect()
        except (ValueError, OSError):
            # Do not echo arbitrary form data, malformed key values or Pydantic details.
            state.message = (
                "Request not completed; verify required fields, review and session status."
            )
            self._redirect()

    def _run_planned_pair(self, key, b, v, settings, credit, plan):
        state = self.server.state
        store = None
        api = None
        message = "Pair stopped; inspect local evidence. No retry performed."
        try:
            store = Store(state.store_dir)
            api = Sarvam(key)
            for sentence in (v, b) if plan["reverse"] else (b, v):
                rid = run_one(
                    store,
                    api,
                    sentence,
                    settings,
                    plan["phase"],
                    plan["pair_id"],
                    plan["tts_cap"],
                    plan["asr_cap"],
                )
                store.event(
                    rid,
                    "free_credit_attestation",
                    {
                        "operator_reported_before_run": credit,
                        "cap_tts": plan["tts_cap"],
                        "cap_asr": plan["asr_cap"],
                        "paid_calls_authorized": False,
                    },
                )
            message = "Reviewed pair completed. Ask a separate listener to record what they heard."
        except ProviderError as e:
            message = f"Pair stopped: {e.stage} {e.kind} (HTTP {e.status}). No retry performed."
        except (ValueError, OSError):
            pass
        finally:
            if api:
                api.close()
            if store:
                store.close()
            with state.lock:
                state.busy = False
                state.message = message
                state.key = None
                state.key_deadline = 0

    def _live_pair(self, key: str, b: Sentence, v: Sentence, settings: RunSettings, credit: str):
        state = self.server.state
        store = Store(state.store_dir)
        api = None
        try:
            api = Sarvam(key)
            pair = uuid.uuid4().hex
            for sentence in (b, v):
                rid = run_one(store, api, sentence, settings, "screening", pair, 2, 2)
                store.event(
                    rid,
                    "free_credit_attestation",
                    {
                        "operator_reported_before_run": credit,
                        "cap_tts": 2,
                        "cap_asr": 2,
                        "paid_calls_authorized": False,
                    },
                )
            message = (
                "First pair completed. Record blind listening before revealing either reference."
            )
        except ProviderError as e:
            message = (
                f"First pair stopped: {e.stage} {e.kind} (HTTP {e.status}). No retry performed."
            )
        except (ValueError, OSError):
            message = (
                "First pair stopped due to local validation or storage issue. No retry performed."
            )
        finally:
            if api:
                api.close()
            store.close()
            with state.lock:
                state.busy = False
                state.message = message
                state.key = None
                state.key_deadline = 0


def serve(port: int, store_dir: Path, sentence_dir: Path, config: Path, allow_live: bool = False):
    state = ConsoleState(store_dir, sentence_dir, private_config(config), allow_live)
    server = Console(port, state)
    print(
        f"Shruti private console: http://127.0.0.1:{server.server_port} (loopback only; Ctrl+C to stop)",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        state.key = None
        server.server_close()
