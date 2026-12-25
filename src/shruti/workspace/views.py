"""Responsive, server-rendered product screens. All submitted content is escaped."""

from __future__ import annotations

from ..console_view import MASCOT, esc
from .service import REPRESENTATIONS

STYLE = """
:root{--paper:#f5f0e7;--card:#fffcf5;--ink:#292923;--muted:#6b6458;--line:#ded2bc;
--green:#986443;--soft:#f4e8c5;--gold:#e4b343;--rust:#986443}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);
font:15px/1.6 system-ui,-apple-system,sans-serif}a{color:var(--green)}
.shell{min-height:100vh;display:grid;grid-template-columns:242px minmax(0,1fr)}
aside{background:#f0f1e9;border-right:1px solid var(--line);padding:28px 20px;
display:flex;flex-direction:column;gap:26px}aside .brand{display:flex;gap:10px;align-items:center;
color:var(--ink);text-decoration:none}aside svg{width:48px;height:48px;flex:none}
.brand strong{font:600 24px Georgia,serif;display:block}.brand small{color:var(--muted)}
.nav-label,.eyebrow{font-size:11px;font-weight:750;text-transform:uppercase;letter-spacing:.14em;color:var(--muted)}
nav{display:grid;gap:4px}nav a{padding:9px 11px;border-radius:7px;text-decoration:none;font-weight:600}
nav a[aria-current=page]{background:var(--green);color:white}nav a:hover{text-decoration:underline}
.aside-card{margin-top:auto;border:1px solid #d9ddd2;padding:14px;border-radius:12px;font-size:13px}
main{width:100%;max-width:1120px;padding:36px clamp(20px,4vw,64px) 60px;margin:0 auto}
.top{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;
border-bottom:1px solid var(--line);padding-bottom:14px;margin-bottom:32px}
.mode{display:inline-flex;align-items:center;gap:8px;background:var(--soft);color:var(--green);
padding:5px 12px;border-radius:16px;font-size:12px;font-weight:700}
.mode:before{content:"";height:8px;width:8px;background:#477956;border-radius:50%}
h1,h2,h3,p{margin:0}h1{font:500 clamp(34px,4.5vw,60px)/1.1 Georgia,serif;letter-spacing:-.03em;margin:8px 0 14px}
h2{font:500 25px/1.25 Georgia,serif;margin-bottom:10px}h3{font-size:16px;margin-bottom:4px}
p{margin:8px 0 14px}.muted,.lede{color:var(--muted)}.lede{max-width:660px;font-size:17px}
.hero{position:relative;border:1px solid #dce1d2;background:linear-gradient(135deg,#eef0df,#f9f7e9);border-radius:18px;
padding:30px;overflow:hidden}.hero svg{width:112px;height:112px;position:absolute;right:28px;bottom:27px;opacity:.9}
.hero .lede{padding-right:125px}.hero h1{max-width:720px;padding-right:110px}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:24px 0}
.metric,.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;min-width:0}
.metric b{display:block;font:500 38px Georgia,serif}.metric span{font-size:13px;color:var(--muted)}
.card{margin:16px 0}.row{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.row .card{margin:0}.section-title{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-top:30px}
.section-title h2{margin:0}.list{display:grid;gap:9px;margin:12px 0 22px}.item{display:flex;gap:12px;
align-items:center;justify-content:space-between;min-width:0;background:var(--card);border:1px solid var(--line);
padding:16px;border-radius:12px;color:var(--ink);text-decoration:none;overflow-wrap:anywhere}
.item:hover{border-color:var(--green)}.item strong{display:block}.item small{color:var(--muted)}.arrow{color:var(--green);font-size:24px}
.badge{font-weight:700;font-size:12px;display:inline-block;background:#ecece6;color:#4d554a;
border-radius:30px;padding:4px 9px;overflow-wrap:anywhere}.badge.pass{background:var(--soft);color:var(--green)}
.badge.warn{background:#fae5dc;color:#813a24}.badge.pending{background:#f8edcd;color:#70551a}
.notice{border-left:4px solid var(--gold);background:#faf1d8;padding:12px 16px;border-radius:6px;overflow-wrap:anywhere}
.script{font-size:20px;line-height:1.65;background:#f4f3ed;border:1px solid var(--line);padding:14px;border-radius:10px;
overflow-wrap:anywhere;white-space:pre-wrap}.fact{font-size:13px;overflow-wrap:anywhere}
label{display:block;font-size:13px;font-weight:650;margin:12px 0 5px}.help{font-size:12px;color:var(--muted);margin:4px 0}
input:not([type=checkbox]),textarea,select{width:100%;max-width:100%;background:#fff;color:var(--ink);font:inherit;
border:1px solid #d3d6ca;padding:10px;border-radius:8px}textarea{min-height:92px;resize:vertical}
.checkbox{display:flex;align-items:flex-start;gap:10px;font-weight:500}.checkbox input{margin-top:5px;flex:none}
button,.button{background:var(--green);color:white;border:1px solid var(--green);border-radius:9px;padding:10px 16px;
font:650 14px system-ui;cursor:pointer;text-decoration:none;display:inline-block;margin:10px 0}
.button.secondary,button.secondary{color:var(--green);background:transparent}
.inline{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.button:hover,button:hover{filter:brightness(1.12)}:focus-visible{outline:3px solid #c18638;outline-offset:3px}
details{border:1px solid var(--line);background:var(--card);border-radius:12px;padding:14px;margin:10px 0}
summary{cursor:pointer;font-weight:650;overflow-wrap:anywhere}dl{margin:5px 0}dt{font-size:12px;color:var(--muted)}dd{margin:0;overflow-wrap:anywhere}
.foot{font-size:12px;color:var(--muted);margin-top:38px;border-top:1px solid var(--line);padding-top:12px}
@media(max-width:800px){.shell{grid-template-columns:1fr}aside{padding:12px 18px;gap:10px;border-right:0;border-bottom:1px solid var(--line)}
aside nav{display:flex;flex-wrap:wrap}.nav-label,.aside-card{display:none}main{padding:20px 18px 40px}
.top{margin-bottom:20px}}
@media(max-width:530px){.hero{padding:20px}.hero svg{position:static;width:65px;height:65px;float:right}
.hero h1,.hero .lede{padding:0}.row,.grid{grid-template-columns:1fr}.metric{padding:12px 16px}
.metric b{font-size:29px}.card{padding:16px}.item{padding:12px}.script{font-size:18px}}
"""


def page(title, body, *, active="projects"):
    links = [
        ("projects", "/library", "Projects"),
        ("guide", "/guide", "How it works"),
    ]
    nav = "".join(
        f'<a href="{path}"{(" aria-current=page" if key == active else "")}>{label}</a>'
        for key, path, label in links
    )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · Shruti Studio</title><style>{STYLE}</style></head>
<body><div class="shell"><aside><a class="brand" href="/library">{MASCOT}<div><strong>Shruti · श्रुति</strong>
<small>Speech QA studio</small></div></a><div><p class="nav-label">Workspace</p><nav aria-label="Workspace">{nav}</nav></div>
<div class="aside-card"><strong>Offline foundation</strong><p>Design test cases and compare text locally. Live synthesis and listening evidence are separate.</p></div></aside>
<main><div class="top"><span class="eyebrow">Shruti Studio / {esc(title)}</span><span class="mode">Offline · No API needed</span></div>
{body}<p class="foot">Local SQLite workspace · Fictional test data only · No provider calls or claimed speech accuracy</p>
</main></div></body></html>""".encode()


def form(csrf, action, content, label, *, secondary=False):
    return (
        f'<form method="post" action="{esc(action)}"><input type="hidden" name="csrf" value="{esc(csrf)}">'
        f"{content}<button{' class=secondary' if secondary else ''}>{esc(label)}</button></form>"
    )


def home(projects, csrf):
    count = sum(p["cases"] for p in projects)
    checks = sum(p["checks"] for p in projects)
    body = f"""<div class="hero">{MASCOT}<div class="eyebrow">Indian-language speech reliability</div>
<h1>Make every critical word count.</h1><p class="lede">Build a test library for Hindi voice experiences.
Compare two ways of saying the same thing and inspect which critical values survive.</p></div>
<div class="grid"><div class="metric"><b>{len(projects)}</b><span>Projects</span></div>
<div class="metric"><b>{count}</b><span>Draft test pairs</span></div>
<div class="metric"><b>{checks}</b><span>Offline text checks</span></div></div>
<div class="section-title"><h2>Your projects</h2><a class="button secondary" href="#create">+ New project</a></div><div class="list">"""
    for p in projects:
        body += f'<a class="item" href="/projects/{p["id"]}"><div><strong>{esc(p["name"])}</strong><small>{esc(p["description"] or "No description")} · {p["cases"]} cases · {p["checks"]} checks</small></div><span class="arrow" aria-hidden="true">↗</span></a>'
    if not projects:
        body += '<div class="card"><p class="muted">No projects yet. Create your first test library or open a fictional example.</p></div>'
    body += '</div><div class="row"><section class="card" id="create"><h2>Create a project</h2>'
    body += form(
        csrf,
        "/projects",
        '<label for="name">Project name</label><input id="name" name="name" maxlength="80" required placeholder="Delivery bot QA"><label for="description">Description (optional)</label><textarea id="description" name="description" maxlength="400" placeholder="What should this voice experience preserve?"></textarea>',
        "Create project",
    )
    body += '</section><section class="card"><span class="badge">Illustrative</span><h2>Try a sample</h2><p>Explore a fictional ₹100 installment. Run an offline text comparison or paste a manually supplied transcript. No actual speech is generated.</p>'
    body += (
        form(csrf, "/example", "", "Open fictional example", secondary=True) + "</section></div>"
    )
    return page("Projects", body)


def project_view(p, csrf, *, message=""):
    pid = p["id"]
    body = f'<a href="/library">← All projects</a><h1>{esc(p["name"])}</h1><p class="lede">{esc(p["description"])}</p>'
    if message:
        body += f'<p class="notice" role="alert">{esc(message)}</p>'
    body += f'<div class="section-title"><h2>Test cases · {len(p["cases"])}</h2><div class="inline"><a class="button secondary" href="/projects/{pid}/report">Project report</a><a class="button secondary" href="/projects/{pid}/export" download>Export private JSON</a></div></div><div class="list">'
    for c in p["cases"]:
        a = c["baseline"].assertions[0]
        body += f'<a class="item" href="/cases/{c["id"]}"><div><strong>{esc(c["name"])}</strong><small>{esc(a.target_role)} · {esc(a.expected)} {esc(a.unit or "")} · {esc(c["variant"].representation.replace("_", " "))}</small></div><span class="badge pending">Draft</span></a>'
    if not p["cases"]:
        body += '<p class="muted">No cases yet. Start with one critical field and two equivalent scripts.</p>'
    options = "".join(
        f'<option value="{key}">{esc(label)}</option>' for key, label in REPRESENTATIONS.items()
    )
    fields = f"""<label for="case-name">Case name</label><input id="case-name" name="name" maxlength="80" required placeholder="Payment deadline">
<div class="row"><div><label for="baseline">Baseline script</label><textarea id="baseline" name="baseline" required maxlength="500" lang="hi" placeholder="आपकी किस्त ₹100 है।"></textarea></div>
<div><label for="variant">Variation script</label><textarea id="variant" name="variant" maxlength="500" lang="hi" placeholder="आपकी किस्त सौ रुपये है।"></textarea></div></div>
<label for="representation">Variation type</label><select id="representation" name="representation">{options}</select>
<p class="help">Write a variation yourself, or choose a digit conversion to derive one locally from the baseline. A generated draft still needs review.</p>
<h3>Critical field</h3><div class="row"><div><label for="kind">Type</label><select id="kind" name="kind">
<option value="currency">Currency (INR)</option><option value="date">Date (YYYY-MM-DD)</option>
<option value="time">Time (HH:MM)</option><option value="identifier">Fictional identifier (digits)</option>
<option value="measurement">Sample measurement</option><option value="acronym">Acronym (EMI)</option></select></div>
<div><label for="role">Field name</label><input id="role" name="role" maxlength="80" required placeholder="installment"></div></div>
<div class="row"><div><label for="expected">Exact expected value</label><input id="expected" name="expected" maxlength="50" required placeholder="100"></div>
<div><label for="unit">Measurement unit (only for measurements)</label><select id="unit" name="unit"><option value="">Not applicable</option><option value="kg">kg</option><option value="mg">mg</option></select></div></div>
<label for="anchors">Role anchors, one per line</label><textarea id="anchors" name="anchors" maxlength="606" required placeholder="आपकी किस्त"></textarea>
<p class="help">Anchor phrases locate the value in text. Add equivalent Hindi / English phrases when necessary. Unknown values remain unresolved.</p>
<label class="checkbox"><input type="checkbox" name="fictional" value="yes" required>These are fictional scripts, with no real personal information, credentials, account numbers or medical instructions.</label>"""
    body += '</div><section class="card"><h2>Design a test case</h2><p class="muted">Save an immutable draft. To change the script later, make a new case.</p>'
    body += form(csrf, f"/projects/{pid}/cases", fields, "Save draft case") + "</section>"
    return page("Test library", body)


STATUS = {
    "automated_pass": ("Text matches", "pass"),
    "suspected_mismatch": ("Potential mismatch", "warn"),
    "unresolved_evaluation": ("Unresolved", "pending"),
    "ambiguous_input": ("Ambiguous input", "pending"),
}


def report_view(report):
    project = report["project"]
    pid = project["id"]
    cases = report["cases"]
    rows = [k for c in cases for k in c["checks"]]
    scripts = sum(k["source"] == "script" for k in rows)
    manual = sum(k["source"] == "manual_transcript" for k in rows)
    body = f'<a href="/projects/{pid}">← Test library</a><h1>{esc(project["name"])} report</h1>'
    body += f'<div class="grid"><div class="metric"><b>{len(cases)}</b><span>Draft cases</span></div><div class="metric"><b>{scripts}</b><span>Written-script comparisons</span></div><div class="metric"><b>{manual}</b><span>Supplied-transcript comparisons</span></div></div>'
    body += '<p class="notice">Offline workflow report, not an accuracy benchmark. Repeated checks are separate comparisons and no audio was generated.</p>'
    body += '<h2>Latest saved comparison per case</h2><div class="list">'
    for c in cases:
        latest = c["checks"][0] if c["checks"] else None
        if latest:
            a, b = (
                STATUS.get(latest[key]["status"], ("Unresolved", "pending"))
                for key in ("baseline_result", "variant_result")
            )
            result = f'<span class="badge {a[1]}">Baseline: {a[0]}</span> <span class="badge {b[1]}">Variant: {b[0]}</span>'
            source = "Written scripts" if latest["source"] == "script" else "Supplied transcripts"
        else:
            result = '<span class="badge pending">Not checked</span>'
            source = "No comparison"
        body += f'<a class="item" href="/cases/{c["id"]}"><div><strong>{esc(c["name"])}</strong><small>{source} · {len(c["checks"])} saved comparisons</small><div>{result}</div></div><span class="arrow" aria-hidden="true">↗</span></a>'
    if not cases:
        body += '<p class="muted">Add your first test case to populate the report.</p>'
    body += f'</div><a class="button secondary" href="/projects/{pid}/export" download>Export private JSON</a>'
    return page("Project report", body)


def result_card(label, text, result):
    title, style = STATUS.get(result["status"], ("Unresolved", "pending"))
    body = f'<div class="card"><span class="badge {style}">{title}</span><h3>{label}</h3><p class="script">{esc(text)}</p>'
    for r in result["results"]:
        a = r["assertion"]
        body += f'<dl><dt>Expected · {esc(a["target_role"])}</dt><dd>{esc(a["expected"])} {esc(a.get("unit") or "")}</dd><dt>Observed</dt><dd>{esc(r["observed"] if r["observed"] is not None else "Not unambiguously extracted")}</dd></dl><p class="help">{esc(r["detail"])}</p>'
    return body + "</div>"


def case_view(c, checks, csrf, *, message=""):
    cid = c["id"]
    body = f'<a href="/projects/{c["project_id"]}">← Test library</a><h1>{esc(c["name"])}</h1><p><span class="badge pending">Unreviewed draft</span> <span class="badge">{esc(c["variant"].representation.replace("_", " "))}</span></p>'
    if message:
        body += f'<p class="notice" role="alert">{esc(message)}</p>'
    body += '<div class="row">'
    for label, s in (("Baseline", c["baseline"]), ("Variant", c["variant"])):
        body += (
            f'<section class="card"><h2>{label}</h2><p class="script" lang="hi">{esc(s.text)}</p>'
        )
        for a in s.assertions:
            body += f'<p class="fact"><strong>{esc(a.target_role)}</strong> · expected {esc(a.expected)} {esc(a.unit or "")}<br>Anchors: {esc(", ".join(a.anchors))}</p>'
        body += "</section>"
    body += '</div><div class="section-title"><h2>Evaluate the pair</h2></div><div class="row"><section class="card"><h3>1 · Check script formatting</h3><p>Run the deterministic critical-field checker against your two written scripts. This does not test speech.</p>'
    body += form(
        csrf,
        f"/cases/{cid}/checks",
        '<input type="hidden" name="source" value="script">',
        "Run offline script check",
    )
    body += '</section><section class="card"><h3>2 · Compare supplied transcripts</h3><p>Paste text from a fictional test, for example manually transcribed speech. These are inputs, not verified listening evidence.</p>'
    fields = '<input type="hidden" name="source" value="manual_transcript"><label for="bt">Baseline transcript</label><textarea id="bt" name="baseline_input" maxlength="2000" required></textarea><label for="vt">Variant transcript</label><textarea id="vt" name="variant_input" maxlength="2000" required></textarea><label class="checkbox"><input type="checkbox" name="fictional" value="yes" required>Fictional and non-sensitive material only.</label>'
    body += form(csrf, f"/cases/{cid}/checks", fields, "Compare transcripts") + "</section></div>"
    body += f'<div class="section-title"><h2>Saved comparisons · {len(checks)}</h2></div><p class="notice">No speech performance claims: offline checks are not TTS findings. The live research ledger remains separate.</p>'
    if not checks:
        body += '<p class="muted">No comparisons yet. Run either check above.</p>'
    for idx, k in enumerate(checks):
        label = (
            "Written script check"
            if k["source"] == "script"
            else "Manually supplied transcript check"
        )
        body += f'<details{" open" if idx == 0 else ""}><summary>{label} · {esc(k["created_at"])}</summary><div class="row">'
        body += result_card("Baseline", k["baseline_input"], k["baseline_result"])
        body += result_card("Variant", k["variant_input"], k["variant_result"])
        body += "</div></details>"
    return page("Case comparison", body)


GUIDE = """
<h1>From script to evidence.</h1><p class="lede">The foundation works without credentials or paid services.</p>
<div class="card"><h2>01 · Design</h2><p>Create a project and draft paired Hindi scripts. Choose a critical field
such as a currency amount, date, time or leading-zero fictional ID. A variant is a different representation, not a new fact.</p></div>
<div class="card"><h2>02 · Screen offline</h2><p>Compare the written scripts or manually supplied transcript text.
Shruti extracts the typed field using role anchors, records matches, suspected mismatches and unresolved fields.
These comparisons are not model performance or human listening results.</p></div>
<div class="card"><h2>03 · Save and inspect</h2><p>Projects, immutable drafts and comparisons persist in
a local SQLite database. Reopen the same project after restarting. Export a private JSON record when needed.</p></div>
<div class="card"><h2>04 · Research integration (next stage)</h2><p>The existing Sarvam experiment engine,
strict credit controls and independent listening workflow remain separate. Connecting them to this product
will require explicit configuration and actual evidence, not invented output.</p></div>
<a class="button" href="/library">Open projects</a>
"""
