# Paket kirim terakhir v2 — `above.idealhoki88core.site` (maksimal, terverifikasi per halaman)

> **Status: SUDAH DISUBMIT operator** ke imphnen.dev (jatah kirim terpakai).
> Capture hasil: `docs/hackathon303/RESULT-FINAL-SUBMISSION-2026-12-06.md`.
> Submission ke-3: 0/13 terhitung, 12 item Ditahan, `LEGAL_CLAIM` Tidak
> dihitung, konfirmasi 0,1. Skor sementara tim 9,1 · rank #273.

Siap upload manual ke dashboard `imphnen.dev` sebagai **1 kali kirim terakhir**
(Min 6 Des 2026 **23.59 WIB**). VPS tidak auto-submit. Tidak ada API key.

## Berkas

- `dossier.pdf` — PDF baru, **11 halaman**, screenshot besar pada setiap halaman
  bukti, tidak sama dengan PDF `CL-00002`, `CL-01037`, dossier generator lama,
  atau `REPORT-KUALITAS-NIUMINATION.pdf`.
- `claims.json` — baru, **`found_at` segar**, **13 item, nominal 26 poin**,
  `cluster_claim` = **28 host** (seluruh klaster, bukan 15 pertama), tanpa
  `DEEP_*` (ditolak situs), tanpa `ACT_*` (belum ada `ref_id` nyata), tanpa
  secret.
- `SHA256SUMS` — checksum `dossier.pdf` + `claims.json` (otoritatif).
- `assets/shot-{seed,axes,acc}.jpg` — screenshot sumber yang tertanam di PDF.
- `takedown/TAKEDOWN-READY.md` — draft takedown per root (20 root) untuk kirim
  manual operator; **bukan** klaim pada `claims.json`.

## Peta bukti (evidence_page = halaman fisik PDF)

| Item | Poin nominal | Hal. | Isi bukti |
|---|---:|---:|---|
| `EVID_BASIC` | 1 | 1 | Sampul: ringkasan + screenshot besar seed |
| `EVID_ACTIVE` | 1 | 4 | Header HTTP segar, IP edge, cf-ray, permalink arsip axes88.org, tabel status |
| `EVID_KEYWORD` | 1 | 5 | Kata kunci judol per host |
| `EVID_FINGERPRINT` | 1 | 5 | Server Cloudflare, script, favicon mmh3 |
| `KLASTER_SIG1` | 1 | 6 | Tabel klaster 24 host ditabelkan (28 terdaftar) |
| `KLASTER_SIG2` | 2 | 6 | ≥2 kelas independen: favicon, tracker, mirror |
| `KLASTER_3` | 3 | 6 | ≥3 domain (28 host) |
| `KLASTER_10` | 3 | 6 | ≥10 domain (28 host, buffer 18) |
| `LINK_ALT` | 2 | 7 | Tabel mirror ≥2 per host + screenshot axes88 |
| `ADS_NETWORK` | 3 | 8 | Pelacak teridentifikasi: GA4/GTM/FB Pixel dengan ID |
| `ADS_AUDIT` | 3 | 8 | ≥4 famili tracker (ga4, gtm, fb_pixel, ua, tiktok) |
| `LEGAL_CLAIM` | 2 | 9 | Token PAGCOR/lisensi/license tertulis pada host klaster |
| `KLASTER_DOSSIER` | 3 | 10 | Peta jaringan 20 root + timeline + arsip |

Lapisan terhitung yang diharapkan (aturan panitia): informasi
`EVID_ACTIVE+KEYWORD+FINGERPRINT+LINK_ALT+ADS_NETWORK` = **8** (cap informasi);
`EVID_BASIC`, `LEGAL_CLAIM`, `ADS_AUDIT` = upside per-item; `KLASTER_*` =
**9 bila first reporter**, bila tidak maka kredit konfirmasi ≤5 (pola CL-00002);
`KLASTER_DOSSIER` = upside SEMI. `PAY_*` tidak diklaim (tidak ada baris
pembayaran terverifikasi); `ACT_*` tidak diklaim (tidak ada `ref_id` nyata).

## Gate yang sudah dijalankan

```bash
.venv/bin/python arena303/validate_submission.py docs/hackathon303/final-submission
# + probe teks per halaman disitir: semua OK; gambar >=1 pada 11/11 halaman
```

Hasil: `Ringkasan: Semua PASS.`

## Checklist operator sebelum kirim

1. Verifikasi **Sisa kirim: 1** di dashboard; ini satu-satunya kirim tersisa tim.
2. `sha256sum -c SHA256SUMS` di folder ini; pastikan berubah dari paket v1
   (`97fd9753…`/`6a176d75…`) — file lama dilarang panitia.
3. Upload **`dossier.pdf`** + **`claims.json`** folder ini; tidak ada API key.
4. Setelah terkirim, kirim draft di `takedown/` manual bila dikehendaki; catat
   `ref_id` nyata sendiri (jangan dikarang).
5. Simpan screenshot dashboard + receipt sebagai bukti audit.

## Sumber lama untuk audit defense, bukan untuk kirim ulang

- Frozen `arena303/data/frozen/2026-12-06-submit/SHA256SUMS`
- Submitted `CL-00002`: PDF `9a784a63…`, claims `d3085a1b…` (dipegang Mac)
- Quality report: `docs/hackathon303/REPORT-KUALITAS-NIUMINATION.pdf`
