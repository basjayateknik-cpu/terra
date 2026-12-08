#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
python3 setup_tera.py
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install -r backend/requirements.lock.txt
(cd frontend && npm ci)
python3 start_local.py
