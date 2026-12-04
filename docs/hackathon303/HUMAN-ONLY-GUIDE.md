# Hackathon 303 — Panduan Khusus Operator (bagian yang HARUS di kerjakan MANUSIA)

> Disusun khusus untuk **kamu**. Ini bukan "cara pakai bot"; ini **apa yang tidak
> bisa dan tidak boleh** dikerjakan otomatis oleh `judol-hunter` / `arena303`.
> Setiap bagian punya langkah + verifikasi + **dokumentasi visual** (SVG di folder ini).
>
> **Hard line kami:** **tidak ada auto-submit**; **tidak kirim aduan atas namamu**;
> **tidak push secret**; **tidak mengarang tiket/aduan/status/PG/bukti**;
> **tidak menebak panitia**; **tidak klaim menang**.

---

## 0. TL;DR — checklist manusia (urut, hari-H)

Lihat `01-alur-kerja.svg`. 

1. **Konfirmasi jadwal + aturan** ke panitia + grup WA + dashboard `imphnen.dev`; `date` + `TZ=Asia/Jakarta date`. (`05-jadwal-konflik.svg`)
2. **Jangan submit sebelum pembukaan resmi**; batas = penutupan resmi; `found_at` ≤24 jam; jeda **5 menit**; kuota **60**; update ≤5.
3. **Ambil API key Netra** dashboard; simpan `.env` **600**, **tidak tracked**, **tidak print**, **tidak kirim target**, **tidak dibagi di luar tim**; satu pemanggil; `https://api.netra.sh/v1`; `deepseek/deepseek-v4.1-flash:uncensored`; 30 RPM; `ai_used`.
4. **Backup DB**; `PRAGMA integrity_check`; no overwrite; no VACUUM sumber tanpa backup.
5. **Verifikasi klaster manual** (`03-klaster-verifikasi.svg`): ≥2 kelas independen + ≥1 kuat; buang platform-default; sinyal lemah tidak tunggal; masih hidup + masih ilegal; no mega noise; subdomain kredit konfirmasi.
6. **Screenshot asli ber-URL + waktu** (`02-screenshot-contoh.svg`): tidak edit; tidak overlay; tidak pencarian; simpan PNG + meta + `sha256`; `EVID_BASIC` hanya kalau ada.
7. **Dossier DRAFT → manual QA per halaman**; PDF text layer ≤25MB; `claims.json`; `evidence_page`; `EVID`/`KLASTER`/`PAY`/`DEEP`/`ADS`/`ACT`; JURI↔AUTO; poin5↔1-4; cap20; no fake; no data pribadi sensitif (konflik handbook tanya panitia).
8. **Submit MANUAL** portal resmi; simpan konfirmasi; jangan auto; screenshot; backup.
9. **Takedown MANUSIA kirim** (`04-takedown-loop.svg`): draft dari `arena303` tidak terkirim; verifikasi penerima; kirim; simpan **nomor tiket/aduan NYATA**; baseline before/after; verifikasi efek; update dossier; no fake; no auto; `ACT_*`.
10. **Pembayaran verify** (`PAY_*`): halaman deposit publik; **tidak menebak PG**; `PAY_VA` bukan bukti PG; `PAY_DOSSIER` JURI; no NIK/HP korban/kredensial; konflik data pribadi tanya panitia; kirim ke PG/bank manual kalau jalur takedown.
11. **Disiplin audit**: respons panitia **≤2×24 jam**; kanal resmi; sanggahan; no lobi; banding 2×24h; **Top 20** 3×24h: daftar tools + AI, **write-up 500–1500**, feedback; hadiah kondisi. 
12. **Kolaborasi mesin kedua** (`zb-vela` + Hermes): staging + backup + no secret + no active DB copy + no `git pull` buta + satu pemanggil AI + no auto-submit + kamu kunci peran. (kit `VPS1-VPS2-RUNBOOK`, `EXECUTION-SAFETY`, `STAGING-DAN-EVIDENCE`, `AUDIT-P0`)

---

## 1. Status jujur (saat panduan ini dibuat)

- **Mesin utama:** `judol-hunter.service` `active`, `enabled`, `127.0.0.1:8080`, **39 passed**, `hunter.db` `PRAGMA integrity_check=ok`, **verified_ready ~13.4k+**, **`submitted_at`=0**, **7 timer**, **0 failed unit**, no failed. 
- **`judol-hunter` package tidak diubah.** P0-1/P0-2/P0-3 + honesty ditambah. `arena303` pipeline. `VPS-DEPLOY-KIT` + `hackathon303` disertakan referensi (kit **prototype, not production**). 
- **Repo publik `Niumination/judol-hunter` + registrasi ekosistem.** **tidak ada secret pushed**; `.env` 600 tak tracked; token bot hanya lokal; tidak pernah push. 
- **Disk** ~1,6 GB bebas; mem ~2,7 GB; swap ~1,8 GB; journal cap; backup ada. 
- **Kita tidak mengklaim** kompetisi pasti jam, API key Netra ada, screenshot ada, klaster sudah final, ACT_* sudah, PAY_* sudah, `ai_used` sudah, `zb-vela` sudah, menang. 

**Jadwal nyata yang harus kamu selesaikan (konflik):** koreksi kamu **besok + 24 jam**; tapi sistem menunjukkan varian `WIB/UTC`, `day0-start`/`day0-end` timer; **handbook v1.0 5→6 Des WIB**; **deck revisi tidak konsisten**; kit arsip verifikasi. **Kamu konfirmasi panitia + WA + dashboard + `date`.** Lihat `05-jadwal-konflik.svg`.

---

## 2. Apa yang SUDAH otomatis (tidak perlu kamu kerjakan)

- Discovery pasif read-only; verifier; `hunter.db`; normalisasi; extractor mirror; AI feeder (no-op tanpa key); H-4 re-verify `--limit 30000`; reminder Telegram; backup. 
- `arena303` `extract → enrich → cluster → dossier`; read-only; anti soft-200; pairwise klaster; PDF DRAFT + `claims.json`; honest `tools_used`/`ai_used`; cap20 + JURI/AUTO + poin5 + ACT tertinggi; no auto `ACT_*`/`PAY_*`/`EVID_BASIC`. 
- `arena303.takedown` WHOIS/dig + drafts + `tracking.csv` **tidak kirim**. 
- `VPS-DEPLOY-KIT` preflight + staging + manifest `sha256` + safety + kit disabled. 
- `submitted` tidak diset; `imphnen.dev` tidak dipanggil; no auto. 

---

## 3. Bagian yang HARUS di kerjakan MANUSIA (detail + visual)

### 3.1 Konfirmasi jadwal & aturan
**Manusia karena:** tidak ada kami untuk menanyakan panitia/WA/dashboard; jam sistem bisa beda; konflik sumber. 
**Langkah:** `date -u`; `TZ=Asia/Jakarta date`; `systemctl list-timers 'judol-hunter*'`; `systemctl list-units --failed`; `journalctl -u judol-hunter -n 50`; `PRAGMA integrity_check`; `df`. Tanya panitia: pembukaan/penutupan, `found_at`, jendela AI, **handbook §9 vs §12 data pribadi**, scope (read-only, `.git/.env` allowed?), duplicate klaster, PAY_VA/PG, ACT_* efek, deadline. **Jangan auto.** Visual: `05-jadwal-konflik.svg`. 
**Verifikasi:** konfirmasi tertulis panitia/WA; catat waktu WIB+UTC.

### 3.2 API key Netra (AI wajib) — rahasia kamu
**Manusia karena:** hanya kamu punya dashboard + hak share dalam tim; tidak ada key. 
**Langkah:** ambil key saat pembukaan; `.env` `AI_API_KEY`, `AI_API_BASE=`https://api.netra.sh/v1`, `AI_MODEL=deepseek/deepseek-v4.1-flash:uncensored`, `AI_CONCURRENCY=4`; `chmod 600 .env`; **tidak tracked**; **tidak print**; **tidak kirim target**; **tidak keluar tim**; **tidak ke `zb-vela` tanpa kamu**; satu pemanggil factory; 30 RPM; concurrency bukan rate limit; test satu request; simpan log pemakaian; `ai_used`. Kami **tidak** membaca/cetak key. 
**Verifikasi:** `AI_API_KEY` `set`/`EMPTY` (tanpa nilai); `git ls-files` no `.env`; `PRAGMA`; satu request ok. 
**Token bot Telegram** terpisah; hanya `.env` 600; **tidak push**; rotasi @BotFather kalau pernah bocor. 

### 3.3 Backup & aman
**Manusia karena:** keputusan risiko + konfirmasi. 
**Langkah:** backup `hunter.db` non-destruktif (`sqlite3 backup` / `VACUUM INTO`, atau stop service kalau kamu pilih + `VACUUM` + backup; kami tidak stop); `PRAGMA integrity_check`; no overwrite; no delete; no VACUUM sumber tanpa backup + hitungan disk; no `git pull` buta; no `git apply` tanpa test; no migrasi `/home/ubuntu/judol-hunter`→workspace sekarang. 
**Verifikasi:** backup integrity ok + counts sama + sumber sha256 sebelum=sesudah.

### 3.4 Verifikasi klaster manual
**Manusia karena:** scoring independensi; panitia mengecek ulang; anti noise; no auto score. 
**Langkah:** buka kandidat; seed bare lowercase no www no path no port; kategori valid; masih hidup + masih ilegal; ≥2 kelas independen + ≥1 kuat (favicon/tracker/SAN/APK/infra/pattern); buang `pages.dev` shell/platform-default/CDN shared injector; sinyal lemah (NS/IP/ASN) tidak tunggal; `LINK_ALT` ≥2 mirror; subdomain kredit konfirmasi; no farming; `cluster_claim`; no mega noise. **Screenshot.** Visual `03-klaster-verifikasi.svg`. 
**Verifikasi:** sampel + reproducible; no klaim tanpa bukti. 

### 3.5 Screenshot asli ber-URL + waktu
**Manusia karena:** bukti visual reproducible + tidak diedit + kit menonaktifkan auto; no headless di mesin. 
**Langkah:** halaman publik read-only; **tidak login**; tidak klik mengubah; **URL bar terlihat**; **jam sistem terlihat**; tidak edit DOM; tidak overlay; tidak screenshot pencarian; tidak screenshot sama domain berbeda; full-page/viewport 1440x900; simpan PNG; simpan meta JSON `{url, final_url, taken_at WIB ISO8601, viewport, full_page, status, file, sha256}`; simpan raw HTTP/header + permalink urlscan + DNS/WHOIS/cert; `sha256`. 
**Visual contoh:** `02-screenshot-contoh.svg`. 
**Verifikasi:** screenshot + raw + meta + hash; `EVID_BASIC` hanya kalau ada. 

### 3.6 Manual QA dossier + `claims.json`
**Manusia karena:** klaim reproducible; panitia verifikasi; no auto score. 
**Langkah:** PDF text layer ≤25MB 1 file; template Lampiran D; `evidence_page` menunjuk halaman nyata; verifikasi setiap klaim; `seed_domain`; `category_claim`; `found_at`; `cluster_claim`; `tools_used` nyata; `ai_used` bukti; `submission_id`; `contact`; no unknown; no fake; **JURI butuh AUTO**; **poin5 butuh 1-4**; **ACT tertinggi**; **cap20**; `EVID_BASIC` no tanpa screenshot; `PAY_DOSSIER` JURI; `DEEP_WRITE` (kalau kamu pilih) **kembalikan + before-after**; **no NIK/HP korban/kredensial**; `sha256`; `DRAFT` sampai kamu. 
**Verifikasi:** `audit_dossier` + manual; `evidence-manifest`; `claims.json` vs PDF; sampel `EVID_KEYWORD`. 

### 3.7 Submit MANUAL ke portal resmi
**Manusia karena:** hanya kamu + operator; no auto; panitia. 
**Langkah:** setelah konfirmasi; **jangan sebelum pembukaan**; submit manual; 1 seed + claims + 1 PDF; `found_at`; **jeda 5 menit**; kuota 60; **update bukti ≤5**; idempoten; **submit ulang tidak potong jeda/ganda**; duplikat klaster (0,1x max5; poin klaster pelapor pertama; poin dossier/ACT paket terbaik); simpan konfirmasi + `submission_id`; backup. 
**Verifikasi:** konfirmasi asli; `submission_id`; tidak auto; screenshot. 

### 3.8 Takedown MANUSIA + simpan nomor
**Manusia karena:** hanya kamu kirim; penerima + nomor nyata; no auto; no fake; baseline; verifikasi. 
**Langkah:** verifikasi registrar/hosting/CDN/ad network/Play Store/PG/bank + abuse email + URL + kontak; **pages.dev/shared hosting → Cloudflare/abuse route**, registrar takedown tidak selalu; baseline sebelum (indeks/blokir/ad/app/PG); kirim draft dari `arena303` (kami tidak kirim); **Komdigi/TrustPositif** verifikasi form; kirim PG/bank jalur kalau cocok; simpan **nomor tiket/aduan/referensi NYATA**; screenshot konfirmasi; timestamp; no fake; update dossier ≤5. 
**Visual `04-takedown-loop.svg`.** 
**Verifikasi efek di audit:** `ACT_TICKET`/`ACT_ADUAN`/`ACT_ACK`/`ACT_AD`/`ACT_NXDOMAIN`/`ACT_BLOCK`/`ACT_MULTIRAIL`/`ACT_FULL`; before/after; panitia re-pull; no klaim hasil akhir. **No `ref_id` rekayasa.** 

### 3.9 Pembayaran `PAY_*` (manual)
**Manusia karena:** bukti; konflik data; no PG guess; PAY_DOSSIER JURI. 
**Langkah:** halaman deposit publik; nomor + nama pemilik boleh kalau terpampang publik; **tidak menebak PG**; `PAY_VA` prefix bukan bukti PG; `PAY_MAP`; `PAY_DOSSIER` kirim ke PG/bank manual kalau jalur; `PAY_BANK/EWALLET/QRIS/VA` butuh bukti; **no NIK/HP korban/kredensial**; **handbook §9 vs §12 bertentangan data pribadi → tanya panitia**. 
**Verifikasi:** reproducible + koreksi. 

### 3.10 Disiplin audit + Top 20
**Manusia karena:** komunikasi + kewajiban. 
**Langkah:** respons panitia **≤2×24 jam**; kanal resmi email+WA; jangan lobi; jangan kontak juri pribadi; banding 2×24h nomor+alasan; keputusan final; **Top 20 3×24 jam**: daftar tools (termasuk model AI, versi, kegunaan), `ai_used`, **write-up 500–1500 kata**, feedback; **Juara1/2/3** kondisi + write-up dipublikasikan + data rekening + tidak ada banding; sertifikat. 
**Verifikasi:** checklist. 

### 3.11 Kolaborasi `zb-vela` + Hermes-agent
**Manusia karena:** akses mesin kedua + kunci peran + secret + konfirmasi. 
**Langkah:** staging `arena303/vela-staging`; pull main; backup; preflight; **no secret**; **no `.env` transfer**; **no bot token**; **no API key Netra dibagi di luar tim + hanya factory**; **no active DB copy**; no `arena303/data`; no logs; no backup transfer; no `git pull` buta; no `git apply` tanpa test; **no `sync-vps.sh`**; no VACUUM; no overwrite; **no auto-submit**; operator manual; satu pemanggil AI; kamu + Hermes kunci peran; no claim tested. 
**Verifikasi:** no-overwrite; sha256; no secret scan; sintetis test; honest. 

---

## 4. Mitigasi (dimensi + risiko + mitigasi + verifikasi)

| Dimensi | Risiko | Mitigasi | Verifikasi |
|-|-|-|-|
| **Jadwal** | konflik sumber, `found_at`, deadline, WIB/UTC | konfirmasi; `date`; handbook menang; `found_at`; jeda; kuota; no auto | konfirmasi + `date` + timer |
| **AI** | key leak, no Netra, no proof, 429, window, satu pemanggil | key `.env`600 no tracked no print no target no share; `api.netra.sh`; `:uncensored`; 30RPM; gate; `ai_used`; no auto score; no key kita pakai | set/EMPTY; 1 req; log |
| **Secret** | token bot, key, push publik | `.env`; no tracked; no print; no transfer; no push; rotasi; kit no secret | scan; `git ls-files`; no print |
| **Bukti** | klaim tanpa halaman, screenshot edit/pencarian/sama, no sha256 | screenshot asli; raw; permalink; `evidence_page`; manual; `sha256`; no DOM; no overlay | per-page; raw; hash; reproducible |
| **Klaster** | mega noise, sinyal lemah, platform-default, farming, `pages.dev` | pairwise; ≥2 kelas; kuat; buang default; no farming; kredit konfirmasi; seed non-shared | sample; independent |
| **Scoring** | cap, JURI/AUTO, poin5, ACT, klaster vs dossier, duplikat, kuota | cap20; max4; JURI↔AUTO; poin5↔1-4; ACT tertinggi; no auto; `DRAFT`; no unknown | checklist; `claims.json` |
| **Pembayaran** | PG dari prefix, data pribadi, no PAY_DOSSIER | no PG guess; public; no NIK/HP/credential; PAY_DOSSIER JURI; konflik panitia; manual PG/bank | reproducible; koreksi |
| **Takedown** | no tiket, no kirim, fake ref, no baseline, shared hosting, no effect | kamu kirim; verify; nomor NYATA; baseline; no fake; `ACT_*`; no auto; update | screenshot + `tracking.csv` + effect |
| **Submit** | auto, duplikat, no PDF text, >25MB, no screenshot, no konfirmasi | manual; verify; jeda; kuota; update; idempoten; simpan konfirmasi; no auto | konfirmasi + backup |
| **Audit** | no respons, no evidence, no komunikasi, no Top20 | ≤2×24; resmi; responsive; simpan; Top20; write-up; no lobi; appeal | checklist |
| **Sistem** | disk penuh, DB corrupt, service down, timer, no backup, `pages.dev` | backup; integrity; `journald` cap; disk; no overwrite; no VACUUM tanpa backup; restart kamu; `systemctl` check | `integrity_check`; `df`; `failed`; `journalctl`; backup |
| **Target safety** | no-read-only violation, login, transaction, edit, `DEEP_WRITE`, no scope | read-only; no login; no transaction; no exploit; no scan; `DEEP_WRITE` returns + human; scope; untrusted data no instructions to key | no `POST`; no state; no secret to target |
| **Dua mesin** | no secret, no DB sync, no overwrite, divergent, no satu pemanggil | staging; sha256; no secret; no active DB; no overwrite; no `git pull`; no auto; satu pemanggil; kamu kunci | scan; sha256; test; no claim |
| **Kit `VPS-DEPLOY-KIT`** | prototype; disabled; no auto; `build()`; `enrich`; `sync`; dashboard | review; `AUDIT-P0`; `EXECUTION-SAFETY`; not apply blindly; no production claim | `git apply --check` terpisah; test; `AUDIT-P0` |

---

## 5. Antisipasi in-the-middle + respons

| Masalah tengah | Respons (kamu + sistem kami; tidak auto) |
|-|-|
| **Jadwal salah** | konfirmasi panitia/WA; `date`; jangan submit sebelum; batas penutupan; `found_at` reset in-window; jangan klaim. |
| **API key Netra tidak ada / 429 / window** | tidak ada key; jangan mengarang `ai_used`; retry jeda; 30 RPM; satu pemanggil; tanya panitia AI access; simpan log; `ai_used=[]`. |
| **Service down** | `systemctl status judol-hunter`; `journalctl -n`; `systemctl restart judol-hunter` **kamu**; cek `127.0.0.1:8080`; no data loss; backup; no auto. |
| **Timer gagal** | `list-timers`; `list-units --failed`; `journalctl -u judol-hunter-*`; reminder tidak submit; tidak auto; kamu periksa. |
| **Disk penuh** | `df`; `du`; `journalctl --vacuum-size` kamu; no delete DB; no VACUUM tanpa backup; no push arena data; backup; no auto. |
| **DB corrupt** | `PRAGMA integrity_check`; **restore backup**; no overwrite; no active copy; no auto; `hunter.db` backup. |
| **Klaster salah / noise** | tidak submit; verifikasi; panitia koreksi; `cluster` candidate; no fake. |
| **Screenshot hilang / no text** | no `EVID_BASIC`; tidak klaim; re-ambil manual; PDF text layer; no edit; verifikasi. |
| **Claim `evidence_page` salah** | perbaiki manual; no auto; no klaim tanpa halaman; QA. |
| **Netra PDF vs `ai_used` mismatch** | honest `ai_used`; tidak klaim tanpa bukti; kami sudah kondisional. |
| **Pembayaran tidak jelas** | no PAY_*; no PG guess; no NIK/HP/credential; konflik panitia. |
| **Takedown no respons / no ticket** | simpan hanya nomor nyata; no fake; verifikasi efek; `ACT_*` no; no auto. |
| **Komdigi/TrustPositif form URL** | verifikasi hari-H; no auto; no fake. |
| **`pages.dev` shared hosting** | registrar takedown bukan target; Cloudflare/abuse route verify; seed non-shared lebih kuat; no klaim. |
| **`git pull`/`apply`/push** | no `git pull` buta; backup; `git status`; test; no secret push; no auto; no `sync`. |
| **No-overwrite** | no copy `.env`/DB/log/submission/repo; no `sync-vps.sh`; no `VACUUM`; no `git apply` blindly. |
| **zb-vela no access** | staging saja; kamu verifikasi target; no claim tested; no secret; no DB. |
| **Konflik handbook vs deck** | handbook menang; panitia; no auto; no klaim. |
| **Data pribadi konflik** | tanya panitia; no NIK/HP/kredensial; no sensitive; handbook §9/§12. |
| **Audit panggilan** | respons ≤2×24; resmi; simpan; no lobi; appeal; `reason_code`. |
| **Top 20** | siapkan 3×24; tools+AI; write-up; feedback. |
| **Submit >60** | tidak penuh; jangan paksa; kualitas. |
| **Judol non-judol / domain mati** | no klaim massal; verifikasi; `KOREKSI/DQ`. |
| **`found_at` >24h** | re-discovery in-window; `found_at` baru jujur. |
| **PDF >25MB** | kompres; no screenshot berlebihan; text layer; no secret. |
| **No auto-submit** | selalu manual. |

---

## 6. Dokumentasi visual (file di folder ini)

| File | Isi |
|-|-|
| `01-alur-kerja.svg` | OTOMATIS vs MANUSIA + rantai bukti |
| `02-screenshot-contoh.svg` | Struktur screenshot ber-URL + jam; bukan situs nyata; no data pribadi/tiket |
| `03-klaster-verifikasi.svg` | Verifikasi klaster independen; sinyal lemah; pages.dev/shared hosting |
| `04-takedown-loop.svg` | Baseline → kirim → simpan nomor → verifikasi efek → update; ACT_*; DQ |
| `05-jadwal-konflik.svg` | Konflik jadwal sumber + aman + `date` + verifikasi |

Semua SVG teks (text-layer), bukan bukti situs, tidak ada data pribadi/tiket/PAY_* nyata, tidak diedit.

---

## 7. Jangan disentuh otomatis (no auto)

No auto-submit, no kirim abuse/Komdigi/PG/bank, no fake `EVID/KLASTER/PAY/DEEP/ADS/ACT`, no `PAY_VA→PG`, no `PAY_DOSSIER` auto, no `DEEP_WRITE` tanpa kembali + kamu, no hapus `JANGAN SUBMIT`, no `found_at` backdate palsu, no `submission_queue` ready/timer/submit, no `build()`/`enrich` kit, no `sync`, no `git apply` blindly, no `git pull`, no `VACUUM`, no overwrite, no secret push/transfer/print, no API key kami ambil, no token print, no claim schedule/AI/screenshot/klaster/ACT/PAY/scoring/zb-vela/menang.
