"""Fail if ignored private evidence or credentials are tracked."""

import pathlib
import subprocess
import sys

files = subprocess.check_output(["git", "ls-files", "-z"]).decode("utf-8").split("\0")
for p in filter(None, files):
    path = pathlib.PurePosixPath(p)
    if (
        path.parts[0] in {"private", "artifacts", ".venv"}
        or (path.name.startswith(".env") and path.name != ".env.example")
        or path.suffix in {".wav", ".mp3", ".flac", ".sqlite", ".sqlite3"}
    ):
        print("Forbidden tracked private path:", p)
        sys.exit(1)
print("Public tree boundary OK")
