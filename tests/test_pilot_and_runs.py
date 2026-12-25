from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from shruti.cli import app
from shruti.models import Assertion, RunSettings, Sentence
from shruti.pilot import validate_suite
from shruti.store import Store
from shruti.web import Console, ConsoleState


def test_validate_pilot_suite():
    suite = Path("datasets/pilot.json")
    assert suite.is_file()
    info = validate_suite(suite)
    assert info["valid"] is True
    assert info["total_cases"] == 10
    assert info["eligible_cases"] == 9
    assert info["eligible_sentences"] == 62
    assert info["held_cases"] == ["P06"]
    assert len(info["dataset_sha256"]) == 64
    data = json.loads(suite.read_text(encoding="utf-8"))
    held = next(c for c in data["cases"] if c["id"] == "P06")
    assert not {"expected", "baseline", "variants"} & held.keys()


def test_cli_validate_command():
    runner = CliRunner()
    res = runner.invoke(app, ["validate", "--suite", "datasets/pilot.json"])
    assert res.exit_code == 0
    assert '"valid": true' in res.output
    assert '"P06"' in res.output


def test_console_runs_and_markdown_report(tmp_path: Path):
    import httpx

    store_dir = tmp_path / "evidence"
    sentence_dir = tmp_path / "sentences"
    sentence_dir.mkdir()
    store = Store(store_dir)
    s = Sentence(
        case_id="P01",
        representation="baseline",
        text="आपकी किस्त ₹100 है।",
        assertions=[
            Assertion(
                type="currency",
                target_role="current_installment",
                expected="100",
                unit="INR",
                anchors=["आपकी किस्त"],
            )
        ],
    )
    settings = RunSettings(model="test-model", speaker="test-voice").model_dump(mode="json")
    run_id = store.start(s, settings, "screening", "pair-1")
    store.event(
        run_id,
        "asr",
        {"transcript": "आपकी किस्त 100 रुपये है", "model": "saaras:v4", "mode": "verbatim"},
    )
    store.event(run_id, "screen", {"status": "automated_pass", "results": []})
    store.close()

    state = ConsoleState(store_dir=store_dir, sentence_dir=sentence_dir, config={})
    server = Console(0, state)
    import threading

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        with httpx.Client(base_url=url, timeout=5, trust_env=False) as c:
            runs_html = c.get("/runs").text
            assert run_id[:10] in runs_html
            assert "automated_pass" in runs_html

            detail_html = c.get(f"/runs/{run_id}").text
            assert "आपकी किस्त 100 रुपये है" in detail_html
            assert "saaras:v4" in detail_html

            md = c.get("/report.md")
            assert md.status_code == 200
            assert "Regression rate (B / N)" in md.text
            assert "Improvement rate (C / N)" in md.text

            results_html = c.get("/results").text
            assert "Reliability matrix" in results_html
            assert "Download Markdown report" in results_html
    finally:
        server.shutdown()
        server.server_close()
