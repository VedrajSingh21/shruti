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
"""
# Original code-native illustration, not a real or generated photograph.
MASCOT = """<svg viewBox="0 0 80 80" role="img" aria-label="Shruti the myna bird"><path d="M15 56L6 61l15-22" fill="#292923"/><ellipse cx="38" cy="49" rx="24" ry="20" fill="#986443"/><path d="M20 53q12-16 29 2q-7 13-24 11" fill="#654b3a"/><path d="M24 52l13 7 7-8" stroke="#f5f0e7" stroke-width="5" fill="none"/><circle cx="51" cy="29" r="19" fill="#292923"/><path d="M63 26l14 6-14 6z" fill="#e4b343"/><circle cx="57" cy="27" r="6" fill="#e4b343"/><circle cx="58" cy="27" r="2.6" fill="#292923"/><path d="M34 66v7m12-7v7m-17 0h10m3 0h10" stroke="#e4b343" stroke-width="3" stroke-linecap="round"/></svg>"""


def esc(v) -> str:
    return escape(str(v), quote=True)


def page(title: str, body: str) -> bytes:
    return f"""<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{esc(title)} · Shruti</title>
    <style>{STYLE}</style>
</head>
<body>
    <header>{MASCOT}<div><strong>Shruti · श्रुति</strong>
        <small>A little bird that listens carefully.</small></div></header>
    <main>{body}<p class="foot">Private research console · No claimed performance results until human evidence is recorded · No external fonts or trackers</p></main>
</body>
</html>""".encode()
