#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "[INFO] .venv belum ada, menjalankan setup.sh dulu..."
  bash setup.sh
fi

source .venv/bin/activate
MODE="${1:-serve}"
PORT="${PORT:-8080}"

if [ "$MODE" = "autopilot" ]; then
  echo "🚀 Menjalankan JUDOL-HUNTER Mode AUTOPILOT 24/7 di port $PORT..."
  echo "   (CertStream Live + Auto Miner + Auto Verifier + Web Command Center)"
  exec python3 cli.py autopilot --host 0.0.0.0 --port "$PORT"
else
  echo "🚀 Menjalankan JUDOL-HUNTER Web Command Center di http://localhost:$PORT"
  exec python3 cli.py serve --host 0.0.0.0 --port "$PORT"
fi
