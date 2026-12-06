# AGENTS.md — Judol-Hunter (Hackathon 303)

Pipeline OSINT pasif + dashboard FastAPI + toolkit dossier `arena303` untuk
lomba IMPHNEN "Berantas Web Ilegal" (5–6 Des 2026). Semua akses ke situs target
**read-only**: tanpa login, transaksi, eksploitasi, atau modifikasi target.
Submission dijalankan OpenCode Mac di bawah gate koordinator
(`docs/COORDINATION-3NODE.md`); tidak ada submit liar dan tidak ada auto-takedown.

## Aturan keras

- Jangan pernah mencetak atau meng-commit isi `.env`, API key, token, DB, atau
  data hasil scraping. `.gitignore` sudah mengecualikan `.env`, `data/`,
  `arena303/data/`, `*.db`, log.
- Klaim dossier harus berasal dari bukti yang benar-benar ada di halaman PDF.
  Jangan mengarang tiket/ref_id atau memakai `DEEP_*` (imphnen.dev tidak
  menerimanya; `arena303/dossier.py` masih punya item itu).
- Submit manual di dashboard panitia: jeda 5 menit antar-submit, maksimal 5
  update per seed, `found_at` maksimal 24 jam sebelum submit.
- Branch lokal `master`, remote HEAD `main`. Push dengan
  `git push origin master:main`. Jika path/branch/status berubah, update juga
  `../docs/registry/project-catalog.md` dan `../ecosystem-vps.json`.

## Setup & menjalankan

```bash
bash setup.sh                 # buat .venv, install requirements, salin .env, pytest
bash run.sh                   # dashboard di 0.0.0.0:8080 (tanpa autopilot)
bash run.sh autopilot         # 24/7: CertStream + miner + verifier + AI judge
sudo bash install-vps-service.sh   # systemd, bind 127.0.0.1:8080
```

CLI utama (`cli.py`):

```bash
.venv/bin/python cli.py stats
.venv/bin/python cli.py discover --engine all   # all|urlscan|crtsh|feeds
.venv/bin/python cli.py verify --limit 300      # tambah --reverify untuk re-cek H-4
.venv/bin/python cli.py ai --limit 100
.venv/bin/python cli.py writeup -o WRITEUP-IMPHNEN-2026.md
```

Dashboard tidak punya autentikasi. `run.sh` membuka `0.0.0.0:8080`; akses aman
lewat SSH tunnel `ssh -L 8080:127.0.0.1:8080 user@vps`.

## Koordinasi 3 mesin (run submit)

- `docs/COORDINATION-3NODE.md` adalah protokol otoritatif: VPS = koordinator,
  evidence, queue, validator; OpenCode Mac = browser submitter; Hermes
  `zb-vela` = audit/dokumentasi (read-only).
- Bangun queue dari dossier tervalidasi:
  `.venv/bin/python arena303/coord_build.py --top 60 --team Niumination`.
  Output gitignored di `arena303/data/coord/` (`queue.jsonl`, `backup.jsonl`,
  `manifest.json`, `outbox/`).
- Hanya Mac yang menulis receipt; VPS hanya menulis queue/manifest. Jangan
  mengedit `queue.jsonl` dari Mac.
- Mac wajib baseline dashboard sebelum submit pertama; jangan menebak mode form.
- Live preview takedown: `.venv/bin/python arena303/takedown_live.py`
  (route `/takedown`, JSON `/api/takedown`). Watcher PR/branch:
  `.venv/bin/python arena303/agent_watch.py --notify`; systemd
  `judol-agent-watch.timer` tiap 2 menit. Watcher hanya mengirim Telegram,
  tidak merge PR.
- Guard hasil takedown: `.venv/bin/python arena303/takedown_guard.py --notify`;
  timer `judol-takedown-guard.timer` tiap 2 jam. Guard hanya menghitung
  `ref_id`/ack/effect nyata, terpisah dari watcher PR, dan tidak auto-takedown.
- Auto-review/merge PR: `.venv/bin/python arena303/pr_review.py --merge --notify`;
  timer `judol-pr-review.timer` tiap 5 menit. Gate: owner/branch, tanpa path
  terlarang, secret scan, report valid, merge-tree test pass; merge squash,
  tanpa force-push.
- Penerima laporan Taildrop: `.venv/bin/python arena303/taildrop_checker.py --notify`;
  timer `judol-taildrop-checker.timer` tiap 2 menit. Validasi lewat
  `arena303/report_validate.py`; accepted/rejected di `arena303/data/reports/`.
- Jangan pakai `VPS-DEPLOY-KIT/ops/submission_queue.py` sebagai timer: gate-nya
  sengaja dinonaktifkan. Jam submit otoritatif ada di state Mac.

> **Status 2026-12-06:** seluruh timer `judol-*` (agent-watch,
> takedown-guard, pr-review, taildrop-checker, dan semua reminder) sudah
> `disabled` dan `inactive`. Kredensial `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID`
> dihapus dari `.env`; service `judol-hunter` di-restart tanpa env Telegram;
> notifikasi rutin otomatis mati. Jangan aktifkan timer kembali tanpa mengisi
> kredensial baru secara sadar.
>
> **Kirim terakhir panitia:** dashboard `imphnen.dev` meminta satu kirim
> terakhir dengan `claims.json` + PDF baru, tidak sama dengan yang pernah
> dikirim, tidak ada API key, batas Min 6 Des 23.59 WIB, `Sisa kirim: 1`.
> Tetap **manual only**; tidak ada auto-submit. Paket final baru
> `docs/hackathon303/final-submission/`; update notice
> `docs/hackathon303/COMMITTEE-FINAL-NOTICE-2026-12-06.md`.
>
> **Hasil submit final (capture dashboard):** operator sudah mengirim paket
> final v2; jatah kirim terpakai. Submission ke-3: **0/13 terhitung**,
> konfirmasi 0,1; 12 item **Ditahan** (audit), `LEGAL_CLAIM` **Tidak dihitung**
> (lisensi/ToS/badge bukan bukti untuk situs judol ilegal). Skor sementara
> tim **9,1**, rank **#273**, pengumuman ±14 Des. Kunci Netra dicabut.
> Lihat `docs/hackathon303/RESULT-FINAL-SUBMISSION-2026-12-06.md`.

## Tes & verifikasi

```bash
.venv/bin/python -m pytest -q                         # 57 tes
.venv/bin/python -m pytest tests/test_normalizer.py -q
.venv/bin/python -m pytest tests/test_pipeline_e2e.py::test_full_api_and_blitz_batch_flow -q
```

Tes memakai `tmp_path` + `TestClient`; tidak butuh jaringan atau DB produksi.

## Pipeline dossier `arena303` (urutan wajib)

```bash
.venv/bin/python -m arena303.cli extract --limit 3000 --min-score 90
.venv/bin/python -m arena303.cli enrich
.venv/bin/python -m arena303.cli cluster --min 3
.venv/bin/python -m arena303.cli rank --top 60
.venv/bin/python -m arena303.cli dossier --top 60 --team Niumination \
  --found-at "$(TZ=Asia/Jakarta date -Iseconds)"
```

`cluster --min 3` adalah nilai yang benar sejak kelas sinyal `mirror` dipakai
(PR #2). `--min 10` menyisakan **10 klaster**; `--min 3` menghasilkan **179**,
159 di antaranya punya >=2 kelas independen. `rank` mencetak poin per klaster
tanpa merender PDF dan memakai jalur skor yang sama dengan `dossier --top N`,
jadi jalankan `rank` dulu untuk memastikan urutannya sebelum render.
`coord_build.py` dibangun dari dossier yang sudah lolos validator, bukan dari
`clusters.json` mentah.

`extract` membaca `data/hunter.db` mode read-only dan menulis
`arena303/data/seeds.txt`; `enrich` memakai `enriched.jsonl` (resume otomatis);
`cluster` membaca enrichment; `dossier` membaca `clusters.json` dan menulis
`arena303/data/dossiers/<nnn>-<seed>/`. Folder `arena303/data/` tidak masuk git,
jadi dossier harus diregenerasi di mesin ini.

## Gate sebelum submit

```bash
.venv/bin/python arena303/validate_submission.py
# atau satu folder:
.venv/bin/python arena303/validate_submission.py arena303/data/dossiers/001-...
```

Exit 1 hanya jika ada `FAIL`; `WARN` tetap exit 0. Validator mengecek ukuran
`claims.json` <=64 KB, tidak ada pola secret, `seed_domain`, `ai_used` menyebut
`deepseek`, 1–40 item, `ref_id` untuk `ACT_*`, `found_at`, PDF <=25 MB, dan text
layer di setiap `evidence_page`. **`found_at` >24 jam hanya WARN**, jadi jangan
anggap "Semua PASS/WARN" berarti siap submit: cek umurnya dan regenerasi dengan
`--found-at` hasil re-discovery.

Uji koneksi Netra tanpa mencetak key:

```bash
bash arena303/test-netra.sh
```

Model `deepseek/deepseek-v4.1-flash:uncensored`, rate limit 30 request/menit
(429 saat lewat). Endpoint yang dipakai `.env` dan `test-netra.sh` adalah
`https://api.netraruntime.com/v1`; beberapa dokumen lama menyebut
`https://api.netra.sh/v1`. `ai_used` pada claims harus menyebut model/kanal
Netra.

## Arsitektur singkat

- `cli.py` + `src/` — aplikasi utama: discovery (`src/discovery/`), verifier
  3 lapis (`src/verifier/http_verifier.py`, `src/verifier/ai_classifier.py`),
  rules Indonesia (`src/rules_id.py`), normalizer resmi
  (`src/normalizer.py`), SQLite (`src/database.py`), web/API
  (`src/web/app.py`, template `src/web/templates/index.html`).
- `arena303/` — toolkit terpisah untuk klaster, enrichment, dossier PDF,
  validator, dan `safe-sim.sh` (simulasi read-only + ranking untuk review
  manusia; tidak mengirim apa pun).
- Data runtime: `data/hunter.db` (saat ini 44.968 URL) dan
  `arena303/data/enriched.jsonl` (3.608 baris). Keduanya tidak di-track git.

## Gotcha yang mudah terlewat

- `arena303/dossier.py` mengimpor `reportlab`, tetapi `requirements.txt` belum
  mencantumkannya. Di venv ini sudah terpasang; pada host bersih jalankan
  `.venv/bin/pip install reportlab` sebelum generate dossier.
- `arena303.cli dossier` punya default `--found-at 2026-12-05T00:30:00+07:00`.
  Selalu lewatkan `--found-at` baru; default itu akan basi.
- `safe-sim.sh` hanya menjalankan cluster + dossier + ranking; aman dijalankan
  kapan saja, tetapi tetap bukan submission.
- Jangan `git add -f` folder `data/` atau `arena303/data/`; itu data runtime,
  bukan source.
