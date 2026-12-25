#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install -e .
if [ "${1:-}" = "--research" ]; then
    .venv/bin/python -m shruti.cli setup-local --configure
    exec .venv/bin/python -m shruti.cli console --allow-live
fi
if [ "${1:-}" != "--html" ] && command -v npm >/dev/null 2>&1; then
    if [ ! -f web/node_modules/vite/bin/vite.js ]; then
        npm --prefix web ci --ignore-scripts --no-audit --no-fund
    fi
    npm --prefix web run build
    exec .venv/bin/python -m shruti.cli workspace --frontend web/dist
fi
echo "Starting Python workspace mode (no frontend build)."
exec .venv/bin/python -m shruti.cli workspace
