"""Presentation assets for the private loopback console."""

from html import escape

STYLE = """
:root {
    --paper:#f5f0e7;
    --white:#fffcf5;
    --ink:#292923;
    --muted:#6b6458;
    --brown:#986443;
    --gold:#e4b343;
    --line:#ded2bc
}
* {
    box-sizing:border-box
}
body {
    margin:0;
    background:var(--paper);
    color:var(--ink);
    font:16px/1.55 system-ui,-apple-system,sans-serif
}
header {
    border-bottom:1px solid var(--line);
    padding:20px max(20px,calc((100vw - 1120px)/2));
    display:flex;
    gap:15px;
    align-items:center
}
header svg {
    width:56px;
    height:56px;
    flex:none
}
header strong {
    font:700 23px Georgia,serif
}
header small {
    display:block;
    color:var(--muted)
}
main {
    max-width:1120px;
    margin:auto;
    padding:35px 20px 70px
}
h1 {
    font:500 clamp(32px,5vw,56px)/1.02 Georgia,serif;
    letter-spacing:-.02em;
    margin:7px 0 12px
}
h2 {
    font:500 25px Georgia,serif;
    margin:0 0 12px
}
h3 {
    font-size:16px;
    margin:8px 0
}
p {
    margin:8px 0 14px
}
.eyebrow {
    font-size:12px;
    letter-spacing:.14em;
    font-weight:700;
    text-transform:uppercase;
    color:var(--brown)
}
.lede {
    color:var(--muted);
    max-width:670px
}
.grid {
    display:grid;
    grid-template-columns:repeat(3,1fr);
    gap:12px;
    margin:23px 0
}
.metric,.card {
    background:var(--white);
    border:1px solid var(--line);
    border-radius:16px;
    padding:20px
}
.metric b {
    font:500 36px Georgia,serif;
    display:block
}
.metric span,.muted {
    color:var(--muted);
    font-size:14px
}
.card {
    margin-top:18px
}
.row {
    display:grid;
    grid-template-columns:1fr 1fr;
    gap:12px
}
.script {
    padding:14px;
    border-radius:9px;
    background:var(--paper);
    border:1px solid var(--line);
    font-size:20px;
    min-height:75px
}
.pill {
    display:inline-block;
    background:#f4e8c5;
    color:#563b14;
    font-size:12px;
    padding:4px 10px;
    border-radius:20px
}
.ok {
    background:#e4eddb;
    color:#38512c
}
.error {
    background:#f8e4d9;
    border:1px solid #b95c44;
    padding:10px;
    border-radius:9px
}
.notice {
    background:#eee6d9;
    padding:12px;
    border-left:3px solid var(--brown)
}
label {
    display:block;
    margin:12px 0 5px;
    font-weight:600;
    font-size:14px
}
input[type=text],input[type=password],textarea,select {
    width:100%;
    font:inherit;
    color:var(--ink);
    background:white;
    border:1px solid var(--line);
    padding:10px;
    border-radius:8px
}
textarea {
    min-height:85px
}
button,a.button {
    display:inline-block;
    background:var(--ink);
    color:white;
    border:0;
    border-radius:8px;
    padding:10px 15px;
    text-decoration:none;
    cursor:pointer;
    font:600 14px system-ui;
    margin:9px 0
}
button.secondary {
    background:var(--brown)
}
button:disabled {
    opacity:.45;
    cursor:not-allowed
}
a {
    color:var(--brown)
}
audio {
    width:100%;
    max-width:400px
}
table {
    width:100%;
    border-collapse:collapse;
    font-size:14px
}
td,th {
    text-align:left;
    padding:7px 4px;
    border-bottom:1px solid var(--line)
}
pre {
    white-space:pre-wrap;
    overflow-wrap:anywhere;
    font-size:12px
}
.foot {
    margin-top:30px;
    color:var(--muted);
    font-size:13px
}
.checks label {
    font-weight:400;
    display:flex;
    align-items:flex-start;
    gap:8px
}
.checks input {
    margin-top:6px
}
@media(max-width:680px) {
    .row,.grid {
        grid-template-columns:1fr
    }
    .card {
        padding:15px
    }
    main {
        padding:25px 12px
    }
    header {
        padding:15px
    }
    .script {
        font-size:18px
    }
    table {
        font-size:12px
    }
}

header {justify-content:space-between; flex-wrap:wrap; background:var(--white); position:sticky; top:0; z-index:5}
.brand {display:flex; align-items:center; gap:12px; min-width:200px; text-decoration:none; color:var(--ink)}
nav {display:flex; align-items:center; gap:4px; flex-wrap:wrap}
nav a {text-decoration:none; color:var(--muted); font-size:14px; font-weight:600; padding:8px 10px; border-radius:8px}
nav a[aria-current="page"] {background:var(--ink); color:var(--white)}
nav a:hover {text-decoration:underline}
.badge-private {font-size:12px; font-weight:700; color:#38512c; background:#e4eddb; border-radius:20px; padding:5px 10px}
.hero-panel {background:var(--white); border:1px solid var(--line); padding:30px; border-radius:18px; margin-bottom:20px}
.workflow {display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px}
.workflow .card {margin-top:0}
.workflow .pill {margin-bottom:10px}
.grid.four {grid-template-columns:repeat(4,minmax(0,1fr))}
.table-wrap {overflow:auto}
.mascot-bar {display:flex; align-items:center; gap:14px; background:var(--white); border:1px solid var(--line); border-radius:14px; padding:12px 16px; margin-bottom:18px}
.mascot-bar svg {width:48px; height:48px; flex:none; transition:transform .3s ease}
.mascot-bar[data-state="generating"] svg, .mascot-bar[data-state="analyzing"] svg {animation:shruti-listen 2.2s ease-in-out infinite}
.mascot-bar[data-state="mismatch"] svg {transform:rotate(-6deg)}
.mascot-bar[data-state="review_needed"] svg {transform:rotate(6deg)}
@keyframes shruti-listen {0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}
@media (prefers-reduced-motion: reduce) {
    .mascot-bar svg, .mascot-bar[data-state="generating"] svg, .mascot-bar[data-state="analyzing"] svg {animation:none; transition:none}
}
:focus-visible {outline:3px solid var(--brown); outline-offset:4px}
@media(max-width:900px) {header {position:static} .grid.four {grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:680px) {nav {width:100%; gap:2px} nav a {font-size:13px; padding:8px 6px} .hero-panel {padding:18px} .workflow,.grid.four {grid-template-columns:1fr} .badge-private {font-size:11px}}
"""
# Original code-native illustration, not a real or generated photograph.
MASCOT = """<svg viewBox="0 0 80 80" role="img" aria-label="Shruti the myna bird"><path d="M15 56L6 61l15-22" fill="#292923"/><ellipse cx="38" cy="49" rx="24" ry="20" fill="#986443"/><path d="M20 53q12-16 29 2q-7 13-24 11" fill="#654b3a"/><path d="M24 52l13 7 7-8" stroke="#f5f0e7" stroke-width="5" fill="none"/><circle cx="51" cy="29" r="19" fill="#292923"/><path d="M63 26l14 6-14 6z" fill="#e4b343"/><circle cx="57" cy="27" r="6" fill="#e4b343"/><circle cx="58" cy="27" r="2.6" fill="#292923"/><path d="M34 66v7m12-7v7m-17 0h10m3 0h10" stroke="#e4b343" stroke-width="3" stroke-linecap="round"/></svg>"""

_MASCOT_STATES = {
    "idle": ("Idle", "Calm and attentive — ready for controlled testing."),
    "generating": ("Generating speech", "Waiting for synthesis output."),
    "analyzing": ("Analyzing", "Screening verbatim transcript against typed assertions."),
    "pass": (
        "Automated pass",
        "Transcript matched typed assertions; human listening still required.",
    ),
    "mismatch": (
        "Suspected mismatch",
        "Curious — transcript differed; inspect audio before concluding.",
    ),
    "review_needed": (
        "Human review needed",
        "Attention on audio controls — blind listening pending.",
    ),
    "completed": ("Experiment completed", "Human verdicts recorded for current runs."),
}


def mascot_widget(state: str = "idle", detail: str | None = None) -> str:
    label, default_detail = _MASCOT_STATES.get(state, _MASCOT_STATES["idle"])
    return (
        f'<div class="mascot-bar" data-state="{esc(state)}">'
        f'{MASCOT}<div><span class="pill">{esc(label)}</span>'
        f'<p class="muted" style="margin:4px 0 0">{esc(detail or default_detail)}</p></div></div>'
    )


def esc(v) -> str:
    return escape(str(v), quote=True)


NAVIGATION = (
    ("Research console", "/", "Overview"),
    ("Research library", "/corpus", "Corpus"),
    ("Experiment lab", "/lab", "Lab"),
    ("Experiment runs", "/runs", "Runs"),
    ("Evidence report", "/results", "Results"),
    ("Research method", "/method", "Protocol"),
    ("Blind listening", "/blind", "Blind listening"),
)


def page(title: str, body: str) -> bytes:
    # Keep blind/reveal pages visually distinct and avoid linking to the scripts.
    blind = title in ("Blind listening", "Compare after listening")
    if blind:
        nav = '<span class="badge-private">Blind listener mode</span>'
        brand = f'<div class="brand">{MASCOT}<div><strong>Shruti · श्रुति</strong><small>Independent listening</small></div></div>'
    else:
        links = []
        for name, path, label in NAVIGATION:
            active = ' aria-current="page"' if name == title else ""
            links.append(f'<a href="{path}"{active}>{label}</a>')
        nav = f'<nav aria-label="Research workspace">{"".join(links)}</nav><span class="badge-private">Local &amp; private</span>'
        brand = f'<a class="brand" href="/">{MASCOT}<div><strong>Shruti · श्रुति</strong><small>Speech correctness research</small></div></a>'
    return f"""<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{esc(title)} · Shruti</title>
    <style>{STYLE}</style>
</head>
<body>
    <header>{brand}{nav}</header>
    <main>{body}<p class="foot">Private research console · No claimed performance results until human evidence is recorded · No external fonts or trackers</p></main>
</body>
</html>""".encode()
