"""Smoke the real installed CLI entry point with no provider configuration."""

import os
import queue
import subprocess
import sys
import threading

import httpx


def test_workspace_cli_starts_without_provider_config(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SARVAM_")}
    p = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "shruti.cli",
            "workspace",
            "--port",
            "0",
            "--database",
            str(tmp_path / "studio.sqlite3"),
        ],
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
    )
    lines = queue.Queue()

    def read():
        for line in p.stdout:
            lines.put(line)

    thread = threading.Thread(target=read, daemon=True)
    thread.start()
    try:
        line = lines.get(timeout=20)
        assert line.startswith("Shruti Studio: http://127.0.0.1:")
        url = line.split()[2]
        with httpx.Client(trust_env=False) as c:
            assert c.get(url + "health").json() == {"status": "ready", "mode": "offline"}
            assert "Create a project" in c.get(url).text
        assert (tmp_path / "studio.sqlite3").is_file()
    finally:
        p.terminate()
        p.wait(timeout=10)
        thread.join(timeout=2)
        p.stdout.close()
