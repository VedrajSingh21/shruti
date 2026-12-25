"""Fail if ignored private evidence or credentials are tracked."""

import json
import pathlib
import re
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
    if (
        path.parts[0] in {"web", "docs", "datasets"}
        and path.suffix in {".jsx", ".js", ".json", ".html", ".md"}
        and path.name != "package-lock.json"
    ):
        content = pathlib.Path(p).read_text(encoding="utf-8")
        if re.search(r"\b[a-z]+[\s:_-]+v\d+[\s:._-]+(?:pro|preview|beta)\b", content, re.I):
            print("Forbidden versioned preview label in public path:", p)
            sys.exit(1)
suite = pathlib.Path("datasets/pilot.json")
if suite.is_file():
    data = json.loads(suite.read_text(encoding="utf-8"))
    for case in data["cases"]:
        if case["id"] == "P06" or case.get("review_status", "").startswith("HOLD"):
            if any(key in case for key in ("expected", "baseline", "variants")):
                print("Held cases must not publish scripts or identifiers")
                sys.exit(1)
print("Public tree boundary OK")
