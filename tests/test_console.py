import threading

import httpx
import pytest

from shruti.models import Sentence
from shruti.store import Store
from shruti.web import Console, ConsoleState


def make_pair(path):
    path.mkdir()
    base = Sentence(
        case_id="P01",
        representation="baseline",
        text="आपकी किस्त सौ रुपये है।",
        assertions=[
            {
                "type": "currency",
                "target_role": "installment",
                "expected": "100",
                "unit": "INR",
                "anchors": ["आपकी किस्त"],
            }
        ],
    )
    v = base.model_copy(update={"representation": "number_format", "text": "आपकी किस्त ₹100 है।"})
    for s in (base, v):
        (path / f"P01-{s.representation}.json").write_text(s.model_dump_json(), encoding="utf-8")


@pytest.fixture
def console(tmp_path):
    files = tmp_path / "sentences"
    make_pair(files)
    state = ConsoleState(
        tmp_path / "evidence",
        files,
        {"SARVAM_TTS_MODEL": "fixture-model", "SARVAM_TTS_VOICE": "fixture-voice"},
        True,
    )
    server = Console(0, state)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{server.server_port}"
    with httpx.Client(base_url=base, follow_redirects=False, trust_env=False) as client:
        yield state, client, base
    server.shutdown()
    server.server_close()
    t.join(timeout=2)


def test_console_privacy_and_no_calls(console):
    state, c, url = console
    h = c.get("/")
    assert (
        h.status_code == 200
        and "No actual runs yet" not in h.text
        and "Actual saved audio clips" in h.text
    )
    assert h.headers["referrer-policy"] == "same-origin"
    assert "no-store" in h.headers["cache-control"]
    assert "frame-ancestors" in h.headers["content-security-policy"]
    assert "fixture-model" not in h.text
    assert c.get("/", headers={"Host": "example.invalid"}).status_code == 403
    data = {"api_key": "fixture-not-real-secret-123456", "csrf": state.csrf}
    assert c.post("/key", data=data).status_code == 403
    assert c.post("/key", data=data, headers={"Origin": "null"}).status_code == 403
    assert (
        c.post(
            "/key", data=data, headers={"Origin": url.replace("127.0.0.1", "localhost")}
        ).status_code
        == 403
    )
    assert (
        c.post(
            "/key", data=data, headers={"Origin": url, "Sec-Fetch-Site": "cross-site"}
        ).status_code
        == 403
    )
    assert (
        c.post("/key", data=data, headers={"Origin": url, "Host": "example.invalid"}).status_code
        == 403
    )
    assert (
        c.post("/key", data={**data, "csrf": "wrong"}, headers={"Origin": url}).status_code == 403
    )
    assert (
        c.post(
            "/key", data=data, headers={"Origin": url, "Sec-Fetch-Site": "same-origin"}
        ).status_code
        == 303
    )
    assert state.has_key()
    assert data["api_key"] not in c.get("/").text
    assert (
        c.post(
            "/run",
            data={"csrf": state.csrf, "credits": "1000", "free_only": "yes"},
            headers={"Origin": url},
        ).status_code
        == 303
    )
    s = Store(state.store_dir)
    assert not s.rows() and not s.db.execute("SELECT * FROM reservations").fetchall()
    s.close()
    assert (
        c.post("/clear-key", data={"csrf": state.csrf}, headers={"Origin": url}).status_code == 303
    )
    assert not state.has_key()


def test_console_human_review_and_blind_page(console):
    state, c, url = console
    assert "सौ रुपये" not in c.get("/blind").text
    assert (
        c.post(
            "/review",
            data={"csrf": state.csrf, "reviewer": "fixture-reviewer", "attest": "yes"},
            headers={"Origin": url},
        ).status_code
        == 303
    )
    from shruti.store import approved

    b, v = state.read_pair()
    assert approved(b) and approved(v)
    assert (
        c.post(
            "/reveal",
            data={"csrf": state.csrf, "run": "0" * 32, "reviewer": "intruder"},
            headers={"Origin": url},
        ).status_code
        == 403
    )
    assert "सौ रुपये" not in c.get("/blind").text


def test_navigation_and_aggregate_do_not_leak_private_data(console):
    state, c, url = console
    key = "fixture-not-real-secret-123456"
    assert (
        c.post(
            "/key", data={"csrf": state.csrf, "api_key": key}, headers={"Origin": url}
        ).status_code
        == 303
    )
    for path in ("/", "/corpus", "/method", "/results", "/results.json", "/blind"):
        r = c.get(path)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
        assert key not in r.text
        assert "fixture-model" not in r.text and "fixture-voice" not in r.text
        assert c.get(path, headers={"Host": "external.invalid"}).status_code == 403
    assert "Research library." in c.get("/corpus").text
    assert "No human-resolved screening pairs yet" in c.get("/results").text
    results = c.get("/results.json").json()
    assert results["screening"]["N"] == 0
    assert results["screening"]["regression_rate"] is None
    assert results["reserved_calls"] == {"tts": 0, "asr": 0, "llm": 0}
    blind = c.get("/blind").text
    assert 'href="/corpus"' not in blind and "सौ रुपये" not in blind


def test_corpus_summary_omits_private_text_and_held_case(console):
    state, c, _ = console
    b, _ = state.read_pair()
    withheld = b.model_copy(update={"case_id": "P06", "text": "WITHHELD-FIXTURE"})
    (state.sentence_dir / "P06-baseline.json").write_text(
        withheld.model_dump_json(), encoding="utf-8"
    )
    (state.sentence_dir / "invalid.json").write_text("not-json", encoding="utf-8")
    html = c.get("/corpus").text
    assert "P01" in html and "Pending review" in html
    assert "P06" not in html and "WITHHELD-FIXTURE" not in html and "सौ रुपये" not in html


def test_lab_review_and_live_gate(console):
    from shruti.store import approved, sentence_digest

    state, c, url = console
    b, v = state.read_pair()
    fields = {
        "csrf": state.csrf,
        "case": "P01",
        "representation": "number_format",
        "bdigest": sentence_digest(b),
        "vdigest": sentence_digest(v),
    }
    assert "Controlled experiment lab" in c.get("/lab").text
    assert c.get("/lab?pair=unknown").status_code == 400
    assert (
        c.post(
            "/lab/review",
            data={**fields, "reviewer": "fixture", "attest": "yes"},
            headers={"Origin": "https://example.invalid"},
        ).status_code
        == 403
    )
    c.post(
        "/lab/review",
        data={**fields, "bdigest": "wrong", "reviewer": "fixture", "attest": "yes"},
        headers={"Origin": url},
    )
    assert not approved(state.read_pair()[0])
    r = c.post(
        "/lab/review",
        data={**fields, "reviewer": "fixture", "attest": "yes"},
        headers={"Origin": url},
    )
    assert r.status_code == 303 and r.headers["location"].startswith("/lab?")
    assert all(approved(s) for s in state.read_pair())
    # No active key or free-credit authorization: no live requests or reservations.
    c.post(
        "/lab/run",
        data={**fields, "phase": "screening", "credits": "1000"},
        headers={"Origin": url},
    )
    s = Store(state.store_dir)
    try:
        assert not s.rows()
        assert not s.db.execute("SELECT * FROM reservations").fetchall()
    finally:
        s.close()


def test_lab_executes_exactly_one_mocked_pair(console, monkeypatch):
    import base64
    import time

    from test_workflow import mock_wav

    from shruti import web
    from shruti.provider import Sarvam
    from shruti.store import sentence_digest

    state, c, url = console
    calls = []
    raw = base64.b64encode(mock_wav()).decode()

    def fake(request):
        calls.append(request.url.path)
        if request.url.path == "/text-to-speech":
            return httpx.Response(200, json={"audios": [raw]})
        return httpx.Response(200, json={"transcript": "आपकी किस्त सौ रुपये है।"})

    monkeypatch.setattr(web, "Sarvam", lambda key: Sarvam(key, httpx.MockTransport(fake)))
    b, v = state.read_pair()
    fields = {
        "csrf": state.csrf,
        "case": "P01",
        "representation": "number_format",
        "bdigest": sentence_digest(b),
        "vdigest": sentence_digest(v),
    }
    assert (
        c.post(
            "/lab/review",
            data={**fields, "reviewer": "fixture", "attest": "yes"},
            headers={"Origin": url},
        ).status_code
        == 303
    )
    c.post(
        "/key",
        data={"csrf": state.csrf, "api_key": "fixture-not-real-key-123"},
        headers={"Origin": url},
    )
    assert (
        c.post(
            "/lab/run",
            data={**fields, "phase": "screening", "credits": "1000", "free_only": "yes"},
            headers={"Origin": url},
        ).status_code
        == 303
    )
    deadline = time.monotonic() + 4
    while state.busy and time.monotonic() < deadline:
        time.sleep(0.025)
    assert not state.busy and not state.has_key()
    assert calls == ["/text-to-speech", "/speech-to-text"] * 2
    results = c.get("/results.json").json()
    assert results["completed_tts"] == 2 and results["completed_asr"] == 2
    assert results["screening"]["N"] == 0  # no invented human judgments
    assert results["reserved_calls"]["tts"] == 2
