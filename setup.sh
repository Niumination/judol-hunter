#!/usr/bin/env bash
set -euo pipefail

echo "=================================================="
echo "  JUDOL-HUNTER · Installer Otomatis (VPS & macOS)"
echo "=================================================="

cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERROR] python3 tidak ditemukan! Install Python 3.10+ terlebih dahulu."
  exit 1
fi

echo "[1/4] Membuat virtual environment (.venv)..."
python3 -m venv .venv
source .venv/bin/activate

echo "[2/4] Menginstall library ringan (~120 MB, aman untuk VPS 20GB)..."
pip install --upgrade pip --quiet
pip install -r requirements.txt --quiet

if [ ! -f .env ]; then
  echo "[3/4] Membuat file .env dari .env.example..."
  cp .env.example .env
else
  echo "[3/4] File .env sudah ada, dilewati."
fi

mkdir -p data

echo "[4/4] Menjalankan self-test normalizer & pipeline..."
pytest -q

echo ""
echo "✅ INSTALASI BERHASIL 100%!"
echo ""
echo "Cara menjalankan:"
echo "  • Di Laptop/Mac (Dashboard biasa) : bash run.sh"
echo "  • Di VPS 24/7 (Mode Autopilot)    : bash run.sh autopilot"
echo ""
echo "Lalu buka browser ke: http://localhost:8080"
