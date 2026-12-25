#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install -e .
.venv/bin/python -m shruti.cli setup-local --configure
exec .venv/bin/python -m shruti.cli console --allow-live
