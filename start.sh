#!/usr/bin/env bash
# Starts QDAT on macOS or Linux: the backend and the frontend run together in
# this terminal and the browser opens when the frontend is ready.
# Run ./start.sh from the QDAT folder; press Ctrl+C to stop both.
set -e
cd "$(dirname "$0")"

if [ -x .venv/bin/python ]; then VENV=.venv
elif [ -x code/backend/.venv/bin/python ]; then VENV=code/backend/.venv
else
  echo "Creating a Python virtual environment in .venv ..."
  python3 -m venv .venv
  VENV=.venv
fi
PY="$PWD/$VENV/bin/python"

if ! "$PY" -c "import fastapi, uvicorn, multipart, sentence_transformers, pysbd, pypdf, docx, numpy, sklearn" 2>/dev/null; then
  echo "Installing backend packages. The first time this takes a few minutes ..."
  "$PY" -m pip install -r code/backend/requirements.txt
fi

command -v npm >/dev/null || { echo "npm was not found. Install Node.js 18 or newer."; exit 1; }
if [ ! -d code/frontend/node_modules ]; then
  echo "Installing frontend packages ..."
  (cd code/frontend && npm install)
fi

(cd code/backend && "$PY" -m uvicorn app.main:app --reload) &
BACKEND=$!
trap 'kill $BACKEND 2>/dev/null' EXIT INT TERM
cd code/frontend && npm run dev -- --port 5173 --strictPort --open
