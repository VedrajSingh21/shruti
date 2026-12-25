"""First-run journey integration through the authenticated local HTTP API."""

from __future__ import annotations

import threading
from pathlib import Path

import httpx

from shruti.workspace.server import WorkspaceServer


def test_first_run_demo_and_react_projects(tmp_path):
    s = WorkspaceServer(0, tmp_path / "workspace.sqlite3", suite=Path("datasets/pilot.json"))
    thread = threading.Thread(target=s.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{s.server_port}"
    try:
        with httpx.Client(base_url=url, trust_env=False) as c:
            csrf = c.get("/api/studio").json()["csrf"]
            headers = {"Origin": url, "X-Shruti-CSRF": csrf}

            def post(path, data):
                return c.post(path, json=data, headers=headers)

            assert c.get("/api/hub").json()["samples"] == []
            assert post("/api/hub/demo", {"confirm": False}).status_code == 400
            assert c.post("/api/hub/demo", json={"confirm": True}).status_code == 403
            demo = post("/api/hub/demo", {"confirm": True}).json()
            assert demo == post("/api/hub/demo", {"confirm": True}).json()
            assert len(demo["sample_ids"]) == 2
            sample = c.get("/api/hub/sample/" + demo["sample_ids"][0]).json()
            assert sample["source"] == "unknown" and sample["annotations"] == []
            assert c.get("/api/runs").json()["report"]["run_records"] == 0
            assert c.get("/api/projects").json()["projects"] == []
            assert post("/api/projects", {"name": 42}).status_code == 400
            created = post("/api/projects", {"name": "Fictional QA", "description": "Draft cases"})
            assert created.status_code == 200
            pid = created.json()["id"]
            pair = post(
                "/api/projects/" + pid + "/cases",
                {
                    "name": "Installment",
                    "baseline": "आपकी किस्त सौ रुपये है।",
                    "variant": "आपकी किस्त ₹100 है।",
                    "representation": "number_format",
                    "kind": "currency",
                    "role": "installment",
                    "expected": "100",
                    "anchors": "आपकी किस्त",
                    "unit": "",
                    "fictional": "yes",
                },
            )
            assert pair.status_code == 200, pair.text
            cid = pair.json()["id"]
            result = post("/api/cases/" + cid + "/checks", {"source": "script"})
            assert result.status_code == 200
            project = c.get("/api/projects/" + pid).json()
            assert project["speech_evidence"] is False
            case = project["cases"][0]
            assert case["checks"][0]["baseline_result"]["status"] == "automated_pass"
            assert case["checks"][0]["variant_result"]["status"] == "automated_pass"
            assert c.get("/api/projects").json()["projects"][0]["checks"] == 1
            assert post("/api/projects/example", {}).status_code == 200
    finally:
        s.shutdown()
        s.server_close()
        thread.join(timeout=2)
