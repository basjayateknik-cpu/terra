#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
command -v docker >/dev/null || { echo "Docker belum tersedia. Instal Docker terlebih dahulu."; exit 1; }
python3 setup_tera.py
docker compose up --build -d
PORT=$(grep -E "^TERA_PORT=" .env | cut -d= -f2 || true); echo "TERA berjalan di http://localhost:${PORT:-3001}  (log: docker compose logs -f, berhenti: docker compose down)"
