#!/usr/bin/env bash
# One-time setup. Needs Python 3.10-3.12 and Node 18+.
set -euo pipefail
cd "$(dirname "$0")"
PY=$(command -v python3.12 || command -v python3.11 || command -v python3.10 || true)
[ -n "$PY" ] || { echo "Install Python 3.10-3.12 (3.13+ lacks torch/spacy wheels)"; exit 1; }
"$PY" -m venv backend/.venv
backend/.venv/bin/pip install -q -r backend/requirements.txt
backend/.venv/bin/python -m spacy download en_core_web_sm
(cd frontend && npm install)
echo "Done. Run ./run.sh"
