#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
if [ ! -f frontend/dist/index.html ]; then
  (cd frontend && npm install --ignore-scripts --no-audit --no-fund && npm run build)
fi
echo "Run .venv/bin/python run.py"
