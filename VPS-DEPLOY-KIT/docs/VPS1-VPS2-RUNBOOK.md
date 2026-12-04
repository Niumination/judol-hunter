# PERINGATAN: RUNBOOK LAMA — JANGAN EKSEKUSI PERINTAH DI BAWAH

Perintah `git pull`, `cp .env.example .env`, pemasangan service, `enrich`, sync, VACUUM, penghapusan dan dossier belum aman/terverifikasi pada VPS pengguna. Bisa menimpa konfigurasi/data atau menghubungi target di luar cakupan. `sync-vps.sh` dan generator lama kini dinonaktifkan. Jangan mengandalkan angka tanggal atau waktu pada dokumen ini. Baca `AUDIT-P0.md` dan `docs/EXECUTION-SAFETY.md`. Backup dan audit individual sebelum ada tindakan.

# VPS 1 + VPS 2 Runbook — Judol-Hunter Hackathon 303

**Status:** Kompetisi sudah mulai 5 Des 00:03 WIB. Jendela AI: 5 Des 00:01 – 6 Des 00:00 WIB (technical meeting).
**Mesin:** VPS 20GB sisa ~2GB (OpenCode) + VPS 50GB sisa ~15GB (Hermes). ThinkPad/ASUS tidak dipakai lagi.

## Peran final (jangan dibalik)
| Mesin | Peran | Yang jalan | Yang TIDAK boleh |
|---|---|---|---|
| **VPS 20GB** | Discovery worker | `autopilot` (CertStream + discovery 3 jam + verifier), hasilkan `hunter.db` + `seeds.txt` | Simpan dossier final, Playwright, panggil AI |
| **VPS 50GB** | Dossier factory + orkestrator | Hermes + `enrich → cluster → dossier → takedown`, screenshot, PDF, `tracking.csv`, satu-satunya pemanggil AI | Jalankan autopilot DB kedua (divergen) |

## Setup VPS 20GB (5 menit)
```bash
cd /home/ubuntu/judol-hunter
git pull
cp .env.example .env   # isi AI_API_KEY KOSONG di sini (AI hanya dari VPS 50GB)
chmod 600 .env
bash setup.sh
sudo bash install-vps-service.sh
systemctl status judol-hunter
# Cek disk: harus ada >1GB free. Bila mepet:
df -h; du -sh data/ arena303/data/; journalctl --vacuum-size=200M
```

## Setup VPS 50GB (10 menit)
```bash
cd /home/ubuntu/judol-hunter
git pull
cp .env.example .env
chmod 600 .env
# Isi AI_API_KEY dari dashboard imphnen (HANYA di VPS ini)
# AI_API_BASE=https://api.netra.sh/v1
# AI_MODEL=deepseek/deepseek-v4.1-flash:uncensored
# AI_CONCURRENCY=4
bash setup.sh
pip install reportlab playwright && playwright install chromium
# Tes pipeline:
python3 -m pytest -q   # harus 39 passed
python -m arena303.cli extract --limit 3000 --min-score 90
python -m arena303.cli enrich --concurrency 24
python -m arena303.cli cluster --min 10
python -m arena303.cli dossier --top 60 --team Niumination
```

## Sync VPS20 → VPS50 (tiap 1–3 jam saat Day-0)
```bash
# Di VPS 50GB:
VPS20_IP=<IP_VPS_20GB> bash VPS-DEPLOY-KIT/ops/sync-vps.sh
```

## Timer submit (VPS 50GB)
```bash
python VPS-DEPLOY-KIT/ops/submission_queue.py status
python VPS-DEPLOY-KIT/ops/submission_queue.py enqueue <seed> <cluster_id> <pdf> <claims> <found_at>
python VPS-DEPLOY-KIT/ops/submission_queue.py ready <seed>
# Submit manual di imphnen.dev, lalu:
python VPS-DEPLOY-KIT/ops/submission_queue.py submit <seed>
```

## Storage guard (VPS 20GB sisa 2GB)
- `journalctl --vacuum-size=200M` tiap hari
- `sqlite3 data/hunter.db "VACUUM;"` tiap malam (berhenti service dulu)
- Hapus `arena303/data/enriched.jsonl` lama setelah cluster jadi (backup ke VPS 50GB dulu)
- Jangan install Playwright/Chromium di VPS 20GB

## Bila disk penuh / service mati
```bash
systemctl restart judol-hunter
journalctl -u judol-hunter -n 100
df -h; du -sh data arena303/data
```
