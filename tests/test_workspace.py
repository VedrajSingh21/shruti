"""Offline product workflow through the real HTTP server and persisted database."""

from __future__ import annotations

import threading

import httpx
import pytest

from shruti.workspace.server import WorkspaceServer


@pytest.fixture
def launch(tmp_path):
    active = []

    def start():
        server = WorkspaceServer(0, tmp_path / "workspace.sqlite3")
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}"
        c = httpx.Client(base_url=url, trust_env=False, follow_redirects=False)
        active.append((server, thread, c))
        return server, c, url

    yield start
    for server, t, c in active:
        c.close()
        server.shutdown()
        server.server_close()
        t.join(timeout=2)


def submit(server, client, url, route, **data):
    return client.post(route, data={"csrf": server.state.csrf, **data}, headers={"Origin": url})


def fixture_case(**overrides):
    return {
        "name": "Fictional charge",
        "baseline": "काल्पनिक शुल्क ₹12.07 है।",
        "variant": "काल्पनिक शुल्क बारह रुपये सात पैसे है।",
        "representation": "number_format",
        "kind": "currency",
        "role": "charge",
        "expected": "12.07",
        "anchors": "काल्पनिक शुल्क",
        "fictional": "yes",
        **overrides,
    }


def test_product_workflow_persists_and_never_calls_provider(launch, monkeypatch):
    from shruti import provider

    def forbidden(*_args, **_kwargs):
        pytest.fail("Offline workspace called a provider")

    monkeypatch.setattr(provider, "Sarvam", forbidden)
    s, c, url = launch()
    h = c.get("/")
    assert h.status_code == 200 and "No API needed" in h.text
    assert "No projects yet" in h.text and "api_key" not in h.text
    r = submit(s, c, url, "/projects", name="Fictional QA", description="Test a charge")
    p = r.headers["location"]
    assert r.status_code == 303 and "Fictional QA" in c.get(p).text
    r = submit(s, c, url, p + "/cases", **fixture_case())
    case = r.headers["location"]
    assert r.status_code == 303 and "Unreviewed draft" in c.get(case).text
    r = submit(s, c, url, case + "/checks", source="script")
    assert r.status_code == 303 and "Text matches" in c.get(case).text
    r = submit(
        s,
        c,
        url,
        case + "/checks",
        source="manual_transcript",
        baseline_input="काल्पनिक शुल्क ₹12.07 है।",
        variant_input="काल्पनिक शुल्क ₹12.70 है।",
        fictional="yes",
    )
    assert r.status_code == 303 and "Potential mismatch" in c.get(case).text
    s2, c2, _ = launch()
    assert s2.state.database.path == s.state.database.path
    exported = c2.get(p + "/export").json()
    report = c2.get(p + "/report")
    assert report.status_code == 200 and "Latest saved comparison per case" in report.text
    assert "Supplied-transcript comparisons" in report.text
    assert exported["speech_evidence"] is False
    saved = exported["cases"][0]
    assert saved["baseline"]["review"] is None and saved["variant"]["review"] is None
    assert len(saved["checks"]) == 2
    manual = next(k for k in saved["checks"] if k["source"] == "manual_transcript")
    assert manual["baseline_result"]["status"] == "automated_pass"
    assert manual["variant_result"]["status"] == "suspected_mismatch"
    assert "Fictional QA" in c2.get("/").text


def test_demo_and_digit_variant(launch):
    s, c, url = launch()
    r = submit(s, c, url, "/example")
    p = r.headers["location"]
    assert "Preserve ₹100" in c.get(p).text
    r = submit(
        s, c, url, p + "/cases", **fixture_case(representation="devanagari_digits", variant="")
    )
    case = r.headers["location"]
    assert "₹१२.०७" in c.get(case).text
    data = c.get(p + "/export").json()
    assert len(data["cases"]) == 2
    assert any("₹१२.०७" in v["variant"]["text"] for v in data["cases"])


def test_validation_and_local_request_boundary(launch):
    s, c, url = launch()
    assert c.get("/", headers={"Host": "outside.invalid"}).status_code == 403
    assert c.post("/projects", data={"csrf": s.state.csrf, "name": "bad"}).status_code == 403
    assert (
        c.post(
            "/projects",
            data={"csrf": s.state.csrf, "name": "bad"},
            headers={"Origin": "https://outside.invalid"},
        ).status_code
        == 403
    )
    assert (
        c.post(
            "/projects", data={"csrf": "bad", "name": "bad"}, headers={"Origin": url}
        ).status_code
        == 403
    )
    assert c.get("/guide").status_code == 200
    assert c.get("/health").json() == {"status": "ready", "mode": "offline"}
    assert c.get("/projects/" + "0" * 32).status_code == 404
    r = submit(s, c, url, "/projects", name="<script>alert(1)</script>", description="demo")
    p = r.headers["location"]
    html = c.get(p)
    assert "<script>alert(1)</script>" not in html.text
    assert "&lt;script&gt;" in html.text and "no-store" in html.headers["cache-control"]
    for overrides in (
        {"fictional": ""},
        {"expected": "12.001"},
        {"kind": "identifier", "expected": "1234567890"},
        {"variant": fixture_case()["baseline"]},
        {"kind": "time", "expected": "25:00"},
    ):
        assert submit(s, c, url, p + "/cases", **fixture_case(**overrides)).status_code == 400
    assert c.get(p + "/export").json()["cases"] == []
    assert c.get("/key").status_code == 404
    assert submit(s, c, url, "/key", api_key="fixture-only").status_code == 404
