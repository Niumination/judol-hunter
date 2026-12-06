# Koordinasi 3 Mesin — Operasi Submit 6 Des 2026

**Status:** dokumen operasional untuk run hari ini. Menggantikan asumsi
"tidak ada auto-submit" pada `VPS1-VPS2-COLLAB.md` dan playbook lama:
operator sudah menyetujui **browser automation oleh OpenCode Mac**, tetapi
hanya lewat gate koordinator di dokumen ini. Tidak ada submit liar.

**Batas akhir:** 23:59 WIB hari ini. Target: seluruh unit yang lolos gate
terkirim, terverifikasi, dan terekam sebelum committee close 23.59 WIB; final audit 23.55 + kirim terakhir manual selesai 23.59.

**Prinsip:** akurasi > volume. Satu kesalahan submit lebih mahal daripada satu
seed yang tidak jadi dikirim. Jika ragu, **berhenti dan tanya operator**.

---

## 1. Topologi dan pembagian tugas

Host Tailscale terverifikasi dari VPS ini:

| Host | Peran | Pemilik tugas | Tidak boleh |
|---|---|---|---|
| `arch-kali-baik2641-client-cloudbaik-id.tailec8707.ts.net` (VPSbaik, Linux) | **Koordinator utama**: evidence, dossier, validator, queue, hash, AI batch, rekonsiliasi, RUNLOG | Memilih seed, generate dossier, validasi, publish manifest, ingest receipt, push repo | Submit lewat browser (kecuali fallback darurat yang diperintahkan operator) |
| `zhalls-macbook-pro.tailec8707.ts.net` (macOS) | **Submitter**: browser automation dengan akun operator, baseline dashboard, submit berjadwal, screenshot, receipt | Jam submit, state lokal, receipt, screenshot, fallback dokumentasi jika Hermes down | Edit dossier/claims, generate queue, push source, menjalankan AI batch, submit tanpa gate |
| `zb-vela.tailec8707.ts.net` (Linux, Hermes) | **Auditor/dokumentator**: verifikasi hash manifest, audit independen, dokumentasi, transfer ke Mac saat tersedia | Audit read-only, `AUDIT-*.md`, verifikasi transfer | Submit, mengubah queue, menjalankan autopilot/DB kedua, menimpa dossier |
| `lightvela` (100.65.20.34, Hermes LightVela / Mac-cloud) | **Auditor cadangan + verifikasi repo**: test suite (`pytest`), compile check, review commit, koreksi ke repo `main` langsung (perbaikan kecil non-klaim); memantau repo GitHub | Edit test/bugfix kecil, docs; verifikasi klaim via test | Submit, mengubah queue/dossier/claims, menjalankan autopilot, menimpa keputusan koordinator (VPSbaik) |
| Operator | Otoritas akhir untuk ambiguitas form, CAPTCHA, login, dan perubahan aturan | Keputusan | — |

**Hermes sedang maintenance.** Itu bukan blocker. Jalur normal menjadi:
VPS publish bundle → Mac pull via Tailscale/Taildrop → Mac submit. Saat Hermes
kembali, Hermes hanya audit read-only dan menulis laporan; tidak ada submit
ulang. Jika Hermes belum siap sampai akhir, VPS menulis RUNLOG dan Mac menyimpan
receipt; dokumentasi tetap lengkap.

**Aturan repo:** hanya VPS yang push. Mac dan Hermes hanya
`git pull --ff-only`; dossier dan receipt tidak lewat git (gitignored), tetapi
lewat bundle Tailscale.

---

## 2. Unit submit dan sumber kebenaran

Satu unit = satu `seed_domain` + satu `claims.json` + satu `dossier.pdf`.
Default aman: **satu dossier per submission**. Jangan memakai mode batch-20
kecuali baseline Mac membuktikan form memang meminta 20 link sekaligus dan
operator menyetujuinya.

### Artefak VPS (single writer: VPS)

```
arena303/data/coord/
  manifest.json                  # run_id, generated_at, count, sha256 tiap unit
  queue.jsonl                    # unit siap submit, urut rank
  outbox/<unit_id>/unit.json     # seed, cluster_id, found_at, points, hashes
  outbox/<unit_id>/dossier.pdf
  outbox/<unit_id>/claims.json
  inbox/                         # receipt dari Mac
  RUNLOG.md                      # keputusan, perubahan queue, insiden
```

`queue.jsonl` minimal berisi:

```json
{"unit_id":"sha256-...","rank":1,"seed":"contoh-slot123.xyz","cluster_id":"...","points":20,"found_at":"2026-12-06T01:00:00+07:00","pdf_sha256":"...","claims_sha256":"...","status":"queued"}
```

### Artefak Mac (single writer: Mac)

```
~/judol-hunter-run/
  inbox/                         # bundle dari VPS/Hermes
  units/<unit_id>/               # salinan terverifikasi
  state.json                     # baseline, last_submit_at, submitted, skipped
  receipts/receipts.jsonl        # append-only, satu baris per aksi
  screenshots/<unit_id>-before.png
  screenshots/<unit_id>-after.png
  logs/
```

Receipt minimal:

```json
{"unit_id":"...","seed":"...","submitted_at_wib":"2026-12-06T01:06:12+07:00","submitted_at_utc":"2026-12-05T18:06:12Z","submission_id":"...","status":"confirmed","points_seen":20,"screenshot_sha256":"...","notes":""}
```

**Single-writer:** VPS menulis queue/manifest; Mac menulis state/receipt;
Hermes hanya menulis laporan audit. Tidak ada file mutable yang ditulis dua
mesin. Jangan mengedit `queue.jsonl` dari Mac.

---

## 3. Gate wajib sebelum satu unit boleh disubmit

Mac tidak boleh submit hanya karena unit ada di queue. Semua gate harus lulus:

1. **Baseline selesai** dan operator sudah mengonfirmasi mode form.
2. Seed **root unik**, belum ada di dashboard, bukan subdomain dari root yang
   sudah disubmit (subdomain hanya kredit konfirmasi).
3. Seed **benar-benar judol**, bukan situs legal/pinjol/berita. Contoh yang
   sudah ditemukan: `uangme.id` (pinjol OJK) jangan dipakai sebagai seed judol.
4. Seed **masih hidup** saat dicek dan bukan halaman blokir Komdigi/parked.
5. `claims.json` + `dossier.pdf` hash-nya cocok dengan manifest.
6. `validate_submission.py` tidak menghasilkan FAIL, dan `found_at` <24 jam
   saat submit.
7. Setiap `evidence_page` menunjuk halaman PDF yang benar dan punya text layer.
8. Tidak ada `DEEP_*`; setiap `ACT_*` punya `ref_id` nyata; tidak ada klaim
   yang tidak ada di PDF.
9. Tidak ada seed/root duplikat di `state.submitted`.
10. Jeda sejak `last_submit_at` minimal **5 menit**; Mac memakai buffer
    **5 menit 30 detik** untuk menghindari selisih jam.

Jika satu gate gagal: tandai `skipped` di state, kirim receipt, lanjut ke unit
berikutnya. Jangan memperbaiki PDF/claims di Mac.

---

## 4. Alur submit per unit

State di Mac:

```
baseline -> idle -> submitting -> confirmed | rejected | duplicate
```

Langkah Mac:

1. Pilih unit rank teratas yang belum ada di receipt/state.
2. Verifikasi hash dan `found_at`.
3. Cek dashboard: seed belum pernah disubmit; catat `last_submit_at` aktual.
4. Screenshot **before** (URL, waktu, form kosong/seed).
5. Isi form: seed, upload `claims.json`, upload `dossier.pdf`.
6. Submit satu kali. Jangan double-click. Tangkap response/error.
7. Screenshot **after** (submission ID, timestamp, status).
8. Tulis receipt atomik: `receipts.jsonl.tmp` → fsync → rename. Simpan
   screenshot + SHA-256.
9. Kirim receipt ke VPS via Taildrop/rsync. Baru boleh lanjut unit berikutnya.

Jika submit gagal karena validasi form: **jangan retry buta**. Simpan pesan
error, tandai `rejected`, lanjut. VPS yang memperbaiki dan mengembalikan unit
ke queue belakang.

Jika submit tampak sukses tetapi tidak ada submission ID: cek riwayat
dashboard dulu. Jika seed sudah muncul, catat `confirmed` dengan bukti
screenshot. Jika tidak muncul, baru boleh retry satu kali.

---

## 5. Strategi urutan dan skor

Aturan panitia yang mengikat (lihat `CONTEXT.md`):

- 1 submission baru per 5 menit per tim; submit ulang seed yang sama tidak
  menambah poin.
- Maksimal **5 update bukti** per submission; update tidak memotong jeda.
- **60 submission pertama** dinilai penuh; ke-61+ ×0,5.
- **4 klaster pertama** dinilai penuh; klaster ke-5+ ×0,5 untuk poin klaster.
- `found_at` maksimal 24 jam sebelum submit; PDF <=25 MB, ada text layer;
  `claims.json` <=64 KB; 1–40 item.
- `DEEP_*` tidak diterima di imphnen.dev.

Urutan queue:

1. Empat klaster terkuat (size, kelas sinyal independen, payment, deep, iklan)
   masuk rank 1–4 untuk menangkap multiplier klaster penuh.
2. Rank berikutnya: satu seed per klaster unik, poin dossier tertinggi, bukti
   paling kuat, seed masih hidup.
3. Jangan submit dua seed dari root yang sama. Siblings masuk `cluster_claim`.
4. Setelah 60 submission penuh, **stop submit baru**; gunakan sisa waktu untuk
   update bukti yang benar-benar material (tiket/abuse/status), maksimal 5 per
   seed.

Cluster yang tersedia saat ini: `min=10` → 3 cluster; `min=5` → 30;
`min=3` → 91. Target 60 unit + 15 backup diambil dari `min=3`, tetapi hanya
yang lolos gate dan minimal 10 poin.

---

## 6. Jadwal WIB

| Waktu | VPS | Mac | Hermes |
|---|---|---|---|
| 00:35–00:50 | Bekukan kandidat; generate 60+15 dossier; validator; hash; publish manifest | Baseline dashboard: jumlah submission, seed yang sudah ada, `last_submit_at`, mode form, screenshot | Jika online: verifikasi hash manifest |
| 00:50–01:00 | Ack baseline; kunci queue rank 1–60; kirim bundle | Terima bundle; verifikasi hash; siapkan browser | Audit read-only |
| 01:00 | Monitor | Submit unit rank 1 (satu-satunya "dry run" yang tetap dinilai) | — |
| 01:06–07:00 | Ingest receipt tiap unit; rekonsiliasi | Submit berkala 5m30s; screenshot + receipt | Audit sampel |
| 07:00–23:30 | Re-verify seed queue; ganti yang mati dengan backup; update bila perlu | Hanya submit backup/update; tetap cek jeda | Dokumentasi |
| 23:30–23:45 | Final queue; pastikan paket kirim terakhir penuh atau alasan berhenti | Rekonsiliasi; kirim terakhir manual sebelum 23:59 | Audit akhir |
| 23:45 | rekonsiliasi internal | no auto-submit; kirim terakhir manual harus siap | — |
| 23:50 | Terima receipt terakhir | Update terakhir (jika ada) | — |
| 23:55 | RUNLOG final + statistik | Screenshot final dashboard | Laporan audit |
| 23:59 | Committee close | Kirim terakhir harus selesai; jangan kirim lagi | — |

Internal safety + update panitia: no auto-submit; satu kirim terakhir
manual hanya sampai 23:59 WIB; setelah close jangan kirim lagi.

---

## 7. Fallback dan insiden

| Insiden | Tindakan | Pemilik |
|---|---|---|
| Hermes maintenance | VPS publish langsung ke Mac; Hermes audit setelah pulih | VPS |
| Taildrop gagal | `rsync`/`scp` lewat MagicDNS Tailscale; jika SSH mati, operator pindahkan manual | Mac/VPS |
| Mac crash saat submit | Saat bangun, baca dashboard dulu; hanya retry jika seed belum muncul | Mac |
| Dashboard logout/CAPTCHA/2FA | Stop, screenshot, minta operator; jangan retry-loop | Mac |
| Form berubah/ambigu | Stop; operator memutuskan mode; VPS sesuaikan queue | Operator |
| Seed mati saat mau submit | Skip, receipt `rejected`, ambil backup | Mac/VPS |
| Dossier >24 jam | Jangan submit; VPS regenerate `found_at` + hash baru | VPS |
| Duplikat seed | Jangan submit; catat `duplicate`; gunakan update bila perlu | Mac |
| 429 Netra | Hanya VPS yang backoff 60s; Mac tidak terpengaruh | VPS |
| Disk VPS menipis | Hapus cache aman, bukan DB/dossier; screenshot disimpan di Mac | VPS |
| Mac offline >15 menit | Operator fallback submit manual dari unit berikutnya; VPS validasi | Operator |

**Shared API key:** semua mesin memakai key Netra yang sama, 30 RPM. VPS adalah
satu-satunya pemanggil AI batch (`ai`, `enrich`). Mac dan Hermes tidak menjalankan
AI batch selama run; panggilan model interaktif mereka tetap dihitung, jadi
jangan paralelkan batch besar. Key tidak pernah dicetak atau dikirim ke target.

---

## 8. Handoff Tailscale

Cek koneksi dulu:

```bash
tailscale status
tailscale ping zhalls-macbook-pro
```

VPS → Mac (Taildrop):

```bash
RUN_ID="judol-$(TZ=Asia/Jakarta date +%Y%m%d-%H%M)"
tar -C arena303/data/coord -czf "/tmp/$RUN_ID.tgz" manifest.json queue.jsonl outbox
sha256sum "/tmp/$RUN_ID.tgz" > "/tmp/$RUN_ID.tgz.sha256"
tailscale file cp "/tmp/$RUN_ID.tgz" "/tmp/$RUN_ID.tgz.sha256" zhalls-macbook-pro:
```

Mac menerima dan memverifikasi:

```bash
mkdir -p ~/judol-hunter-run/inbox
tailscale file get ~/judol-hunter-run/inbox
cd ~/judol-hunter-run/inbox
sha256sum -c judol-*.tgz.sha256
tar -xzf judol-*.tgz
```

Mac → VPS (receipt):

```bash
tailscale file cp ~/judol-hunter-run/receipts/receipts.jsonl \
  arch-kali-baik2641-client-cloudbaik-id:
```

Fallback rsync (jika Taildrop tidak tersedia):

```bash
# dari VPS
rsync -avz --partial arena303/data/coord/outbox/ \
  zhalls-macbook-pro:~/judol-hunter-run/inbox/outbox/

# dari Mac
rsync -avz --partial ~/judol-hunter-run/receipts/ \
  arch-kali-baik2641-client-cloudbaik-id:~/Niumination-VpsBaik/Judol-Hunter/arena303/data/coord/inbox/
```

Jangan pernah mengirim `.env`, DB, log, atau screenshot penuh ke repo. Bundle
hanya berisi PDF, claims, manifest, queue, dan hash.

---

## 9. Baseline Mac (wajib sebelum submit pertama)

Mac harus mengirim `baseline.json` + screenshot ke VPS:

```json
{
  "checked_at_wib": "2026-12-06T00:45:00+07:00",
  "dashboard_url": "https://imphnen.dev/hackaton-anti-judol",
  "logged_in": true,
  "total_submissions_visible": 0,
  "last_submit_at_wib": null,
  "submitted_seeds": [],
  "form_mode": "one_seed_with_claims_and_pdf",
  "form_fields": ["seed_domain", "claims.json", "dossier.pdf"],
  "notes": ""
}
```

Jangan menebak `form_mode`. Jika form ternyata meminta 20 link, berhenti dan
minta keputusan operator sebelum submit pertama.

---

## 10. Live preview takedown dan watcher PR

- `/takedown` (HTML, auto-refresh 30s) dan `/api/takedown` (JSON) dibangun dari
  `arena303/data/takedown-prep/` + `arena303/data/coord/`. Sifatnya **draft
  only**; tidak mengirim takedown.
- `arena303/agent_watch.py --notify` memeriksa PR/branch baru di
  `Niumination/judol-hunter`, meringkas poin perubahan (file, commit,
  tambahan/hapusan, dampak), dan mengirim Telegram.
- `arena303/takedown_guard.py --notify` berjalan tiap 2 jam dan hanya
  menghitung hasil nyata (`ref_id`/ack/effect). Jika belum ada hasil, guard
  mengirim pengingat tiap 2 jam; jika hasil masuk, guard mengirim sekali.
- `arena303/pr_review.py --merge --notify` berjalan tiap 5 menit: gate
  owner/branch, path terlarang, secret scan, report valid, dan merge-tree test.
  Merge squash; tidak force-push; restart dashboard hanya jika kode berubah.
- `arena303/taildrop_checker.py --notify` berjalan tiap 2 menit: menerima
  Taildrop, validasi `report_validate.py`, menaruh accepted/rejected di
  `arena303/data/reports/`, dan menyalin receipt ke `coord/inbox/`.
- Pembagian agar tidak bentrok: watcher PR tiap 2 menit dengan heartbeat
  takedown dimatikan; guard hasil tiap 2 jam; state/lock terpisah; tidak ada
  auto-takedown dan tidak ada auto-merge.
- Timer `judol-agent-watch.timer` berjalan tiap 2 menit. Watcher hanya
  memberi notifikasi; **tidak merge PR** dan tidak mengubah queue.
- Pasang ulang di VPS: `sudo bash install-agent-watch.sh`.
- URL preview hanya dari tailnet:
  `https://arch-kali-baik2641-client-cloudbaik-id.tailec8707.ts.net/takedown`.

## 11. Definisi selesai

Operasi dianggap selesai hanya jika:

- Semua unit yang disubmit punya receipt dengan `submission_id`, timestamp,
  screenshot before/after, dan hash.
- Dashboard menunjukkan jumlah submission yang sama dengan receipt `confirmed`
  (atau selisih dijelaskan di RUNLOG).
- Tidak ada seed duplikat, tidak ada submission setelah panitia close 23.59 WIB; satu kirim terakhir
  baru tetap harus manual dan lolos validator; tidak ada update melebihi 5 per seed.
- RUNLOG berisi: queue awal, unit yang di-skip beserta alasan, insiden,
  keputusan operator, dan statistik akhir.
- `validate_submission.py` PASS untuk semua dossier yang dikirim.

## 11b. Update panitia terbaru 2026-12-06 — kirim terakhir

Dashboard `imphnen.dev` meminta **Kirim submisi terbaikmu**:
**ini submit terakhir**, hanya **1 kali kirim**, boleh gabungkan beberapa
temuan, **`claims.json` + PDF harus baru** tidak sama dengan yang pernah
dikirim, **tidak ada API key**, batas **Min 6 Des 23.59 WIB**, `Sisa kirim: 1`.
Koordinasi 3 mesin **tidak auto-submit**; hanya operator Mac/submitter yang
mengirim manual. Paket final baru:
`docs/hackathon303/final-submission/dossier.pdf` +
`docs/hackathon303/final-submission/claims.json` (13 item, nominal 26 poin,
11 halaman), `validate_submission.py` + probe per halaman PASS, checksum
`SHA256SUMS`. Laporan kualitas terpisah:
`docs/hackathon303/REPORT-KUALITAS-NIUMINATION.pdf`.
Notice: `docs/hackathon303/COMMITTEE-FINAL-NOTICE-2026-12-06.md`.

**Hasil (capture operator sesudah submit):** jatah kirim terpakai; submission
tim **3**, skor sementara **9,1**, peringkat **#273**. Submission ke-3 (paket
final v2): **0/13 item terhitung**, kredit konfirmasi **0,1**; 12 item
**Ditahan** menunggu audit; `LEGAL_CLAIM` **Tidak dihitung** — panitia:
lisensi/ToS/badge 18+ bukan bukti untuk situs judol ilegal. Kunci Netra
dicabut. Rincian: `docs/hackathon303/RESULT-FINAL-SUBMISSION-2026-12-06.md`;
capture mentah: `docs/hackathon303/assets/dashboard-capture-2026-12-06.md`.

## 12. Penutupan 2026-12-06

### Snapshot sebelum update terakhir

Snapshot sebelum update terakhir: pada **Min 6 Des 13.30 WIB**, dashboard tim berhenti di
**2 submission, skor sementara 9,1, rank #269**:

- `CL-00002` — `7sistersfoundation.pages.dev`: 4 poin item + 5 kredit
  konfirmasi = 9; `0/5` update.
- `CL-01037` — `abong-d365lifewithoutcode-microsoft-teams-with-business-vo.pages.dev`:
  0 poin; semua item ditolak karena halaman bukti tidak memuat gambar; `0/5`
  update.

Update panitia terbaru menggantikan status “tidak ada submit baru” dengan
**satu kirim terakhir** sampai Min 6 Des 23.59 WIB; tetap tidak ada auto-submit. Rincian ada di
`docs/FINAL-2026-12-06.md`.

Laporan kualitas final tersedia di
`docs/hackathon303/REPORT-KUALITAS-NIUMINATION.pdf` (SHA-256
`409f49cf…ccde`) beserta Markdown-nya; bagian publik ada di
`https://judol.niumination.id`. Seluruh timer Telegram `judol-*` sudah
dinonaktifkan, kredensial Telegram dihapus dari `.env`, dan service di-restart
tanpa env Telegram. **Status tugas: DONE — final submission terkirim; menunggu audit panitia.**
