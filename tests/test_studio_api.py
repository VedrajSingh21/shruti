"""Exercise the local React-facing HTTP boundary without any provider calls."""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

import httpx
from test_workflow import mock_wav

from shruti.models import Assertion, Sentence
from shruti.store import Store
from shruti.workspace.database import WorkspaceDB
from shruti.workspace.server import WorkspaceServer


def test_studio_api_uses_typed_checker_and_persists(tmp_path):
    path = tmp_path / "workspace.sqlite3"
    # Simulate a previously initialized v1 workspace with a real saved project.
    db = WorkspaceDB(path)
    pid = db.create_project("Preserved project", "existing")
    with sqlite3.connect(path) as connection:
        connection.execute("DROP TABLE pilot_checks")
        connection.execute("PRAGMA user_version=1")
    s = WorkspaceServer(0, path, suite=Path("datasets/pilot.json"))
    thread = threading.Thread(target=s.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{s.server_port}"
    try:
        with httpx.Client(base_url=url, trust_env=False) as c:
            state = c.get("/api/studio").json()
            assert state["pilot_ready"] and state["saved"]["count"] == 0
            assert "Preserved project" in c.get("/library").text
            assert c.get("/projects/" + pid).status_code == 200
            base = {
                "csrf": state["csrf"],
                "dataset_sha256": state["dataset_sha256"],
                "case": "P01",
                "representation": "number_format",
                "fictional": "yes",
            }

            def post(text, **extra):
                return c.post(
                    "/api/check",
                    data={**base, "transcript": text, **extra},
                    headers={"Origin": url},
                )

            assert c.post("/api/check", data=base).status_code == 403
            assert (
                c.post(
                    "/api/check", data=base, headers={"Origin": "https://outside.invalid"}
                ).status_code
                == 403
            )
            assert post("fictional", case="P06").status_code == 400
            assert post("fictional", representation="unknown").status_code == 400
            assert post("fictional", fictional="").status_code == 400
            assert post("fictional", dataset_sha256="stale").status_code == 400
            r = post("इस बार आपकी किस्त एक लाख पाँच हज़ार रुपये है।")
            assert r.status_code == 200 and r.json()["result"]["status"] == "automated_pass"
            assert r.json()["speech_evidence"] is False
            assert post("आपकी किस्त ₹1050000 है।").json()["result"]["status"] == "suspected_mismatch"
            assert (
                post("रेफरेंस नंबर 101234 है।", case="P04").json()["result"]["status"]
                == "suspected_mismatch"
            )
            assert (
                post("ई एम आई ₹2500 है।", case="P10").json()["result"]["status"] == "automated_pass"
            )
            assert post("₹2500 है।", case="P10").json()["result"]["status"] != "automated_pass"
            assert c.get("/api/studio").json()["saved"]["count"] == 5
            assert c.get("/results.json").json()["run_records"] == 0
            assert c.get("/api/runs").json()["runs"] == []
            assert c.get("/report.md").status_code == 200
    finally:
        s.shutdown()
        s.server_close()
        thread.join(timeout=2)
    assert WorkspaceDB(path).pilot_check_summary()["count"] == 5
    assert WorkspaceDB(path).project(pid)["name"] == "Preserved project"


def test_studio_assets_run_list_and_audio(tmp_path):
    frontend = tmp_path / "web"
    frontend.mkdir()
    (frontend / "index.html").write_text(
        '<script type="module" src="/assets/test.js"></script>', encoding="utf-8"
    )
    (frontend / "assets").mkdir()
    (frontend / "assets/test.js").write_text("console.log('fixture')", encoding="utf-8")
    (frontend / "private.txt").write_text("not an asset", encoding="utf-8")
    evidence = Store(tmp_path / "evidence")
    sentence = Sentence(
        case_id="TEST",
        representation="baseline",
        text="आपकी किस्त ₹100 है।",
        assertions=[
            Assertion(
                type="currency",
                target_role="installment",
                expected="100",
                unit="INR",
                anchors=["आपकी किस्त"],
            )
        ],
    )
    rid = evidence.start(
        sentence,
        {"model": "PRIVATE-FIXTURE", "speaker": "PRIVATE-FIXTURE"},
        "screening",
        "fixture-pair",
    )
    raw = mock_wav()
    evidence.event(rid, "tts", {**evidence.write_audio(rid, raw), "duration_seconds": 0.1})
    evidence.close()
    s = WorkspaceServer(
        0, tmp_path / "workspace.sqlite3", frontend=frontend, evidence_dir=tmp_path / "evidence"
    )
    thread = threading.Thread(target=s.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{s.server_port}"
    try:
        with httpx.Client(base_url=url, trust_env=False) as c:
            root = c.get("/")
            assert "/assets/test.js" in root.text
            assert "script-src 'self'" in root.headers["content-security-policy"]
            assert c.get("/assets/test.js").status_code == 200
            assert c.get("/private.txt").status_code == 404
            assert c.get("/assets/test.js", headers={"Host": "outside.invalid"}).status_code == 403
            runs = c.get("/api/runs").json()
            assert "PRIVATE-FIXTURE" not in str(runs)
            assert runs["report"]["completed_tts"] == 1
            assert runs["runs"][0]["audio_url"] == "/audio/" + rid
            audio = c.get("/audio/" + rid)
            assert audio.content == raw and audio.headers["content-type"] == "audio/wav"
            assert c.get("/audio/" + "0" * 32).status_code == 404
    finally:
        s.shutdown()
        s.server_close()
        thread.join(timeout=2)
