"""Smoke the actual compiled frontend through the local HTTP server."""

import re
import threading
from pathlib import Path

import httpx
import pytest

from shruti.workspace.server import WorkspaceServer


def test_compiled_studio_assets_and_api(tmp_path):
    dist = Path("web/dist")
    if not (dist / "index.html").is_file():
        pytest.skip("Build web/ first; CI always builds the React bundle.")
    server = WorkspaceServer(
        0, tmp_path / "workspace.sqlite3", suite=Path("datasets/pilot.json"), frontend=dist
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        with httpx.Client(base_url=url, trust_env=False) as client:
            root = client.get("/")
            assert root.status_code == 200 and '<div id="root">' in root.text
            assets = re.findall(r'/(assets/[^"]+\.(?:js|css))', root.text)
            assert len(assets) >= 2
            for path in assets:
                asset = client.get("/" + path)
                assert asset.status_code == 200
                assert any(t in asset.headers["content-type"] for t in ("javascript", "text/css"))
            status = client.get("/api/studio").json()
            assert status["pilot_ready"] and len(status["cases"]) == 10
            held = next(c for c in status["cases"] if c["id"] == "P06")
            assert not {"expected", "baseline", "variants"} & held.keys()
            assert client.get("/api/runs").json()["runs"] == []
            assert client.get("/library").status_code == 200
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
