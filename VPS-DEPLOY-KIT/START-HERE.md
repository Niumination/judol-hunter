# BACA HANDOFF-STATUS.md TERLEBIH DAHULU

Status paket: persiapan dan prototipe, bukan sistem yang telah tervalidasi di VPS atau siap submission otomatis. Beberapa fungsi sengaja dinonaktifkan. Instruksi lama pada halaman ini tidak boleh dieksekusi tanpa review.

# PERINGATAN P0 — BELUM SIAP SUBMIT OTOMATIS

**Jangan gunakan ZIP lama atau output contoh untuk submission.** Generator dossier belum membuktikan klaim, `ai_used`/`tools_used` terisi otomatis, dan halaman bukti dapat bergeser antara render. Validasi manual wajib; antrean bukan pengaman kepatuhan menyeluruh. Data contoh bersifat simulasi, bukan temuan atau tiket nyata. Lihat `AUDIT-P0.md`, `docs/GENERATOR-DRAFT.md`, dan `docs/EXECUTION-SAFETY.md`, dan `docs/STAGING-DAN-EVIDENCE.md`. Jangan jalankan langkah runbook lama di bawah. Jangan timpa repo/DB VPS yang sudah berjalan; backup dan tinjau perubahan terlebih dahulu.

# START HERE — VPS Deploy Kit (copy folder ini + repo judol-hunter ke VPS 1 + 2)

**Waktu:** 5 Des 00:03 WIB — kompetisi sudah mulai. Jendela AI 5 Des 00:01 – 6 Des 00:00 WIB.
**Isi kit ini:** prototipe yang memerlukan audit dan pengujian sebelum digunakan.

## Yang ada di kit
- `prompts/hermes-orchestrator.md` — onboarding Hermes (VPS 50GB) dari nol
- `prompts/opencode-workers.md` — 7 worker OpenCode (Recon → QA)
- `ops/submission_queue.py` — timer 5 menit + cap 60/4 + found_at ≤24 jam
- `ops/sync-vps.sh` — sync VPS20 → VPS50 (seeds/enriched/clusters, bukan DB mentah)
- `docs/VPS1-VPS2-RUNBOOK.md` — setup + storage guard (VPS20 sisa 2GB!)
- `docs/AI-24H-PLAN.md` — antrean prioritas AI 30 RPM, satu pemanggil (VPS 50GB)
- `docs/TAKEDOWN-PLAYBOOK.md` — 4 rel + ladder ACT_* + tracking
- `docs/PAYMENT-PLAYBOOK.md` — PAY_* poin 4 + PAY_MAP/PAY_DOSSIER
- `vercel-dashboard/index.html` — dashboard Submission Ops statis (deploy ke Vercel, tanpa API key)
- `templates/` — template claims + tracking (lihat file di dalamnya)

## Yang sudah di-patch di repo judol-hunter (workspace ini)
- `src/config.py` + `.env.example`: `api.netra.sh/v1` + `deepseek/deepseek-v4.1-flash:uncensored` (sesuai Handbook §4.1)
- `arena303/cli.py`: DB portable via `DB_PATH` (tidak hardcode `/home/ubuntu/...`)
- `arena303/dossier.py`: `select_claims()` dengan guard Handbook §6.1 (AUTO prasyarat JURI, 1–4 prasyarat poin-5, ACT tertinggi saja)
- Baru: `arena303/pg_map.py`, `arena303/screenshot.py`, `arena303/pay_dossier.py`

## Urutan eksekusi di VPS (15 menit)
1. VPS 20GB: `git pull` repo ini → `bash setup.sh` → `sudo bash install-vps-service.sh` → cek `df -h` (>1GB free)
2. VPS 50GB: `git pull` repo ini → isi `.env` (AI key HANYA di sini) → `bash setup.sh` → `pip install reportlab playwright && playwright install chromium` → `pytest -q` (39 passed)
3. VPS 50GB: `extract → enrich → cluster → dossier` (lihat Runbook)
4. Sync VPS20 → VPS50 tiap 1–3 jam: `VPS20_IP=<IP> bash VPS-DEPLOY-KIT/ops/sync-vps.sh`
5. Deploy `vercel-dashboard/` ke Vercel (static, tanpa env secret)
6. Submit manual dari antrean: `submission_queue.py enqueue → ready → submit` dengan jeda 5 menit

## Aturan keras (jangan dilanggar)
- 100% pasif read-only. Dilarang eksploitasi/scan/brute-force/defacement/DDoS/auto-submit/login/transaksi.
- Jangan bagikan API key ke luar tim / repo publik. Jangan palsukan nomor tiket.
- Jangan klaim tanpa halaman bukti. Screenshot tidak diedit. PDF ≤25 MB text layer.
- Respon audit ≤2×24 jam. Simpan raw evidence untuk bila diminta.

## Bila bingung, baca berurutan
1. `JUDOL-HUNTER-WINNING-BLUEPRINT.md` (strategi juara)
2. `VPS-DEPLOY-KIT/docs/VPS1-VPS2-RUNBOOK.md` (setup)
3. `VPS-DEPLOY-KIT/docs/AI-24H-PLAN.md` (AI 24 jam)
4. Handbook Bagian 5, 6, 9, Lampiran A–D
