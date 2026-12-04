#!/usr/bin/env bash
echo "DINONAKTIFKAN: risiko overwrite data; baca AUDIT-P0.md" >&2
exit 1
# sync-vps.sh — Sinkronisasi VPS 20GB (discovery) -> VPS 50GB (dossier factory)
# Jalankan di VPS 50GB. Ganti IP_VPS20 dan USER.
# Hanya sync file ringan. JANGAN sync hunter.db mentah antar VPS (SQLite divergen).
# Yang disync: seeds.txt, enriched.jsonl (append), clusters.json, submission-queue.json, tracking.csv
set -euo pipefail

VPS20_USER="${VPS20_USER:-ubuntu}"
VPS20_IP="${VPS20_IP:-IP_VPS_20GB}"
VPS20_PATH="${VPS20_PATH:-/home/ubuntu/judol-hunter}"
LOCAL_PATH="$(cd "$(dirname "$0")/../.." && pwd)"
# Bila dijalankan dari repo judol-hunter, LOCAL_PATH = repo root. Sesuaikan:
# LOCAL_PATH="/home/ubuntu/judol-hunter"

echo "[sync] VPS20 ${VPS20_USER}@${VPS20_IP}:${VPS20_PATH} -> ${LOCAL_PATH}"

# 1. seeds.txt (overwrite, kecil)
rsync -avz --progress \
  "${VPS20_USER}@${VPS20_IP}:${VPS20_PATH}/arena303/data/seeds.txt" \
  "${LOCAL_PATH}/arena303/data/seeds.txt" || echo "[sync] seeds.txt belum ada, skip"

# 2. enriched.jsonl (append-only, jangan overwrite)
rsync -avz --progress \
  "${VPS20_USER}@${VPS20_IP}:${VPS20_PATH}/arena303/data/enriched.jsonl" \
  "${LOCAL_PATH}/arena303/data/enriched.jsonl" || echo "[sync] enriched.jsonl belum ada, skip"

# 3. clusters.json (overwrite)
rsync -avz --progress \
  "${VPS20_USER}@${VPS20_IP}:${VPS20_PATH}/arena303/data/clusters.json" \
  "${LOCAL_PATH}/arena303/data/clusters.json" || echo "[sync] clusters.json belum ada, skip"

# 4. hunter.db ringkasan (bukan DB mentah): export stats ke JSON
ssh "${VPS20_USER}@${VPS20_IP}" "cd ${VPS20_PATH} && python3 cli.py stats > /tmp/hunter-stats.json 2>/dev/null || echo '{}' > /tmp/hunter-stats.json"
scp "${VPS20_USER}@${VPS20_IP}:/tmp/hunter-stats.json" "${LOCAL_PATH}/arena303/data/hunter-stats.json" || true

echo "[sync] selesai. Lanjut: python -m arena303.cli cluster --min 10 && python -m arena303.cli dossier --top 60"
