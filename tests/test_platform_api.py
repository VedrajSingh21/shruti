"""End-to-end private platform HTTP test, using only artificial acoustic fixtures."""

from __future__ import annotations

import base64
import io
import math
import threading
import wave
from pathlib import Path

import httpx

from shruti.workspace.server import WorkspaceServer


def tone(frequency=220):
    stream = io.BytesIO()
    import struct

    with wave.open(stream, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(
            b"".join(
                struct.pack("<h", round(9000 * math.sin(2 * math.pi * frequency * i / 16000)))
                for i in range(16000)
            )
        )
    return stream.getvalue()


def test_private_platform_end_to_end(tmp_path):
    path = tmp_path / "workspace.sqlite3"
    s = WorkspaceServer(
        0, path, suite=Path("datasets/pilot.json"), workspace_passphrase="fixture-only-auth"
    )
    thread = threading.Thread(target=s.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{s.server_port}"
    try:
        with httpx.Client(base_url=url, trust_env=False) as c:
            assert c.get("/api/hub").status_code == 401
            assert c.get("/", headers={"Host": "external.invalid"}).status_code == 403
            c.auth = ("shruti", "fixture-only-auth")
            info = c.get("/api/studio").json()
            assert info["workspace_lock"] is True
            assert "fixture-only-auth" not in str(info)
            headers = {"Origin": url, "X-Shruti-CSRF": info["csrf"]}

            def post(route, body):
                return c.post("/api/hub/" + route, json=body, headers=headers)

            assert c.post("/api/hub/datasets", json={"name": "blocked"}).status_code == 403
            assert (
                post(
                    "datasets", {"name": "Artificial signal fixtures", "language": "und"}
                ).status_code
                == 200
            )
            did = c.get("/api/hub").json()["datasets"][0]["id"]
            one, two = tone(170), tone(220)
            fixture = {
                "dataset_id": did,
                "name": "test signal",
                "source": "unknown",
                "wav_base64": base64.b64encode(one).decode(),
                "rights_confirmed": True,
            }
            assert post("upload", {**fixture, "rights_confirmed": False}).status_code == 400
            assert post("upload", {**fixture, "wav_base64": "not-a-wav"}).status_code == 400
            first = post("upload", fixture)
            assert first.status_code == 200, first.text
            a = first.json()
            second = post(
                "upload",
                {**fixture, "name": "test signal 2", "wav_base64": base64.b64encode(two).decode()},
            )
            assert second.status_code == 200, second.text
            b = second.json()
            assert 160 < a["analysis"]["metrics"]["median_pitch_hz"] < 180
            assert 210 < b["analysis"]["metrics"]["median_pitch_hz"] < 230
            assert c.get("/api/hub/audio/" + a["id"]).content == one
            assert c.get("/api/hub/audio/" + "0" * 32).status_code == 404
            assert c.get("/api/hub/dataset/" + did + "/validate").json()["valid"] is True
            assert c.get("/api/hub/sample/" + a["id"] + "/report.csv").status_code == 200
            metadata = c.get("/api/hub/model").json()
            assert metadata["training"]["synthetic_only"] is True
            assert c.post("/api/hub/model-inspect", json={"sample_id": a["id"]}).status_code == 403
            assert post("model-inspect", {"sample_id": "../bad"}).status_code == 400
            assert post("model-inspect", {"sample_id": "0" * 32}).status_code == 404
            prediction = post("model-inspect", {"sample_id": a["id"]})
            assert prediction.status_code == 200, prediction.text
            assert prediction.json()["model_sha256"] == metadata["sha256"]
            assert prediction.json()["audio_sha256"] == a["sha256"]
            assert prediction.json()["counts"]["periodic_signal"] >= 8
            assert c.get("/api/hub/sample/" + a["id"]).json()["annotations"] == []
            # Unverified test signal, not a human breath claim.
            ann = {
                "sample_id": a["id"],
                "start_seconds": 0.1,
                "end_seconds": 0.2,
                "label": "unresolved",
                "reviewer": "fixture",
                "notes": "Artificial signal fixture",
            }
            assert post("annotations", ann).status_code == 400
            assert post("annotations", {**ann, "attested": True}).status_code == 200
            profile = post("profiles", {"name": "Signal reference", "sample_ids": [a["id"]]}).json()
            assert profile["kind"] == "acoustic_reference"
            comparison = post(
                "compare",
                {
                    "name": "Signal comparison",
                    "left_type": "profile",
                    "left_id": profile["id"],
                    "right_type": "sample",
                    "right_id": b["id"],
                },
            )
            assert comparison.status_code == 200, comparison.text
            cid = comparison.json()["id"]
            report = c.get("/api/hub/comparison/" + cid).json()["report"]
            pitch = next(m for m in report["metrics"] if m["key"] == "median_pitch_hz")
            assert 40 < pitch["delta"] < 60
            assert c.get("/api/hub/comparison/" + cid + "/report.csv").status_code == 200
            series = post("stress", {"name": "Fixture series", "sample_ids": [a["id"], b["id"]]})
            assert series.status_code == 200, series.text
            assert series.json()["report"]["recording_count"] == 2
            assert series.json()["report"]["groups"]["unknown"]["recording_count"] == 2
            assert "candidate" in series.json()["csv"]
            assert (
                post(
                    "stress", {"name": "Duplicate selection", "sample_ids": [a["id"], a["id"]]}
                ).status_code
                == 400
            )

            assert post("delete-sample", {"id": b["id"], "confirm": True}).status_code == 400
            assert post("delete-comparison", {"id": cid, "confirm": False}).status_code == 400
            assert c.get("/api/hub").json()["comparisons"][0]["id"] == cid
            assert c.get("/api/runs").json()["report"]["run_records"] == 0
    finally:
        s.shutdown()
        s.server_close()
        thread.join(timeout=2)
    # Restart and verify persisted data (private audio is never included in Git).
    restarted = WorkspaceServer(0, path)
    try:
        assert len(restarted.state.platform.hub.samples()) == 2
        assert len(restarted.state.platform.hub.profiles()) == 1
        assert len(restarted.state.platform.hub.comparisons()) == 1
    finally:
        restarted.server_close()
