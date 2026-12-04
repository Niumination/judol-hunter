> **PERINGATAN AUDIT:** Dokumen lama ini belum diverifikasi dan dapat memuat instruksi yang salah/berisiko. `AUDIT-P0.md` dan `docs/EXECUTION-SAFETY.md` mengesampingkannya. Jangan jalankan perintah atau gunakan klaimnya tanpa review. Generator dossier dan sync lama dinonaktifkan.

# Takedown Playbook — 4 Rel + Milestone ACT_*

**Prinsip:** Draft oleh mesin (`arena303/takedown.py`), kirim oleh operator, `ref_id` ditempel balik.
Laporan nyata + nomor tiket = 3–5 poin. Memalsukan nomor = DQ (Handbook §9 butir 5).

## Urutan kirim per klaster (target <2 jam setelah submit dossier)
1. **Registrar** — WHOIS/RDAP → `abuse@` registrar. Minta suspend seed + klaster. Simpan `ref_id` (contoh `NC-77120`).
2. **Hosting/CDN origin** — IP/ASN + origin leak. Minta takedown konten + suspend site. Simpan `ref_id` (contoh `HS-2291-XYZ`).
3. **Cloudflare** — bila `server: cloudflare` / NS `*.ns.cloudflare.com`. Minta evaluasi suspend zona + leak origin. Simpan `CF-3390`.
4. **Komdigi/TrustPositif** — `komdigi.go.id/aduan`, `trustpositif.komdigi.go.id`. Simpan nomor aduan.

Tambahan bila ada: AdSense/Meta (`ADS_NETWORK`), Play Store/APK (`ADS_STORE`), PG/bank (`PAY_DOSSIER`).

## Ladder ACT_* (ambil tertinggi, bukan jumlah)
```
ACT_TICKET 3 (tiket abuse) → ACT_ADUAN 3 → ACT_ACK 4 (balasan resmi)
→ ACT_AD 5 / ACT_NXDOMAIN 5 / ACT_BLOCK 5 / ACT_MULTIRAIL 5 (≥2 jalur aktif)
→ ACT_FULL 5 (≥10 + payment rail + ≥2 takedown + dossier reproducible, JURI)
```
Poin 5 wajib ada item 1–4 valid di submission yang sama. JURI wajib ada AUTO valid.

## Tracking
`arena303/data/tracking.csv` kolom: `submission_id, cluster_id, seed, rail, target, sent_at, ref_id, acked, effect, notes`
Operator isi `sent_at` + `ref_id` setelah kirim. Hermes update dossier ≤5x dengan screenshot konfirmasi tiket.

## Baseline efek (catat saat submit, untuk audit)
- Google index: `site:<seed>` jumlah hasil
- DNS: A record aktif / belum NXDOMAIN
- Safe Browsing: belum ditandai / sudah ditandai
- Play Store: app aktif / sudah di-remove
Di audit, panitia bandingkan sebelum–sesudah. Tanpa baseline, kenaikan poin 5 tidak bisa dibuktikan.

## Template draft (sudah di `takedown.py`, tinggal isi kontak resmi pengirim)
- Registrar: Subject + domain klaster (maks 15) + instrumen pembayaran + akses terbuka + permintaan suspend + mohon nomor tiket.
- Hosting: server + IP + permintaan takedown konten + blokir origin bila terbukti.
- Cloudflare: proxy + permintaan evaluasi suspend zona + leak origin.
- Komdigi: situs + kategori + domain klaster + bukti + simpan nomor aduan.
