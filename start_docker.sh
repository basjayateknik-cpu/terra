#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
command -v docker >/dev/null || { echo "Docker belum tersedia. Instal Docker terlebih dahulu."; exit 1; }
python3 setup_tera.py
docker compose up --build -d
echo "TERA berjalan di http://localhost:3000  (log: docker compose logs -f, berhenti: docker compose down)"
