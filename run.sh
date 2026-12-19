#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
  echo "Virtual muhit yaratilmoqda..."
  python3 -m venv .venv
  ".venv/bin/python" -m pip install --upgrade pip
  ".venv/bin/pip" install -r requirements.txt
fi

echo
echo "Joylinks Edu: http://127.0.0.1:8000"
echo "To'xtatish: Ctrl+C"
echo
".venv/bin/python" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
