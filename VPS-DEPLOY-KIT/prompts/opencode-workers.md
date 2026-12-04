> **PERINGATAN AUDIT:** Dokumen lama ini belum diverifikasi dan dapat memuat instruksi yang salah/berisiko. `AUDIT-P0.md` dan `docs/EXECUTION-SAFETY.md` mengesampingkannya. Jangan jalankan perintah atau gunakan klaimnya tanpa review. Generator dossier dan sync lama dinonaktifkan.

# OpenCode — 7 Worker Agent (VPS 20GB + VPS 50GB)

> Instruksi untuk OpenCode. Setiap worker punya tugas sempit, input/output jelas,
> tidak boleh mengarang bukti. Semua read-only GET/HEAD.

## Worker 1 — Recon (VPS 20GB)
Input: `data/hunter.db` (status `verified_ready`)
Output: `arena303/data/seeds.txt` via `python -m arena303.cli extract --limit 3000 --min-score 90`
Larangan: jangan scan/port/brute-force. Jangan panggil AI.

## Worker 2 — Enrich-Deep (VPS 20GB ringan / VPS 50GB berat)
Input: `seeds.txt`
Output: `arena303/data/enriched.jsonl` via `python -m arena303.cli enrich --concurrency 12` (VPS20) atau `--concurrency 24` (VPS50)
Tugas: GET homepage + favicon + deposit + probe `/.git/config`, `/.env`, `/storage/logs/laravel.log`, `/sitemap.xml` (1 request per path per host, validasi bentuk body anti SPA soft-200).
Larangan: jangan tulis/ubah target. Jangan login. Jangan panggil AI.

## Worker 3 — Cluster (VPS 50GB)
Input: `enriched.jsonl`
Output: `clusters.json` via `python -m arena303.cli cluster --min 10`
Aturan: ≥2 kelas independen + ≥1 kelas kuat (favicon/tracker/cert/APK). NS/IP tunggal tidak boleh jadi klaster.
Larangan: jangan gabung dari sinyal lemah saja.

## Worker 4 — Payment Hunter (VPS 50GB, BOLEH panggil AI — satu-satunya)
Input: halaman deposit + screenshot
Output: tabel `PAY_MAP` via `arena303/pg_map.py` + `pay-dossier.md` via `arena303/pay_dossier.py`
Tugas AI: ekstrak field pembayaran dari halaman kotor, ringkas PAY_MAP. Catat di `ai_used`.
Larangan: jangan tebak nomor/nama/PG. Kutip verbatim. Tandai PG sebagai SEMI.

## Worker 5 — Takedown (VPS 50GB)
Input: klaster + WHOIS/DNS (`arena303/takedown.py`)
Output: 4 draft (registrar/hosting/Cloudflare/Komdigi) + `tracking.csv`
Larangan: jangan kirim otomatis. Jangan palsukan `ref_id`. Operator kirim manual.

## Worker 6 — Dossier (VPS 50GB)
Input: klaster + screenshot (`arena303/screenshot.py`) + `ref_id`
Output: `dossier.pdf` + `claims.json` via `python -m arena303.cli dossier --top 60`
Aturan: cap 20, guard AUTO/JURI/poin-5 (sudah di-patch), two-pass `evidence_page`, PDF ≤25 MB text layer.
Larangan: jangan klaim tanpa halaman bukti. Screenshot tidak diedit.

## Worker 7 — QA/Audit (VPS 50GB, BOLEH panggil AI untuk cek silang)
Input: PDF + claims
Output: checklist Lampiran C (12 item) + skor simulasi per klaster
Tugas AI: cek konsistensi klaim vs halaman bukti, cek sinyal klaster independen.
Larangan: jangan loloskan yang tidak reproducible. Jangan tentukan skor final (itu panitia).

## Budget AI bersama (30 RPM per key, 5 Des 00:01 – 6 Des 00:00 WIB)
- Hanya Worker 4 + 7 yang boleh panggil DeepSeek. Worker lain deterministik.
- `AI_CONCURRENCY=4`, triage `limit=60` tiap 300 detik (sudah di `cli.py`).
- Simpan semua output AI lokal. Setelah 6 Des 00:00 tidak ada AI lagi.
