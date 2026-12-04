# Staging transfer dan manifest bukti — offline, non-destructive

Komponen ini **tidak menghubungi jaringan, tidak meng-copy antar-VPS, tidak menggabungkan data dan tidak memverifikasi keaslian bukti**. Gunakan hanya pada direktori pribadi yang dipercaya, bukan direktori bersama dengan proses yang dapat mengganti file secara bersamaan. Uji nyata di VPS belum dilakukan. Semua contoh di `example-transfer/` dan `example-draft/` bersifat sintetis.

## A. Staging berkas ekspor

`ops/sync-vps.sh` lama tetap dinonaktifkan. `ops/stage_transfer.py` menerima direktori **ekspor stabil** dan membuat subdirektori staging baru beserta SHA-256 dan ukuran. Hanya `seeds.txt`, `enriched.jsonl`, `clusters.json` yang diperbolehkan. Pilih file secara eksplisit. File yang hilang, nama lain dan symlink ditolak. Jika file berubah saat disalin, operasi gagal; ini bukan jaminan snapshot konsisten antar-file. Jangan arahkan ke database aktif atau file yang sedang ditulis.

Contoh menggunakan direktori yang sudah ada, bukan path produksi:

```bash
python3 VPS-DEPLOY-KIT/ops/stage_transfer.py /path/ekspor-stabil /path/staging seeds.txt enriched.jsonl
# Gunakan path direktori transfer-... yang tercetak:
python3 VPS-DEPLOY-KIT/ops/verify_transfer.py /path/staging/transfer-NAMA
```

Staging tidak mengubah file operasional. Salin staging ke VPS tujuan hanya setelah operator menyiapkan kanal SSH dan memverifikasi identitas host; alat ini **tidak** melakukannya. Verifikasi ulang staging di tujuan dan bandingkan manifest/hash dengan nilai yang dikirim melalui kanal independen tepercaya. Manifest yang ikut dipindahkan bisa diubah bersama file dan bukan tanda tangan digital. Operator harus memeriksa format dan isi, deduplikasi, konflik dan sensitivitas sebelum memutuskan cara menggabungkan secara manual. Jangan copy `.env`, kunci, database mentah, antrean atau data pribadi ke sistem yang tidak berwenang.

## B. Manifest bukti

Buat JSON metadata dengan format contoh berikut, ganti dengan data yang benar dan telah direview; waktu harus memiliki offset zona waktu:

```json
{"evidence":[{"id":"ev-01","file":"raw/snapshot.html","source":"sumber yang benar","captured_at":"2026-12-05T01:23:00+07:00","method":"metode yang benar","review_status":"unreviewed"}]}
```

File harus berada di bawah direktori bukti; path absolut, `..` dan symlink ditolak. Pilih tempat privat untuk metadata/manifest. Membuat manifest tidak menyalin artefak, tidak meredaksi data sensitif, dan tidak menjamin konsistensi bila file diubah proses lain.

```bash
python3 VPS-DEPLOY-KIT/ops/evidence_manifest.py create /path/bukti /path/metadata.json /path/manifest-baru.json
python3 VPS-DEPLOY-KIT/ops/evidence_manifest.py verify /path/bukti /path/manifest-baru.json
```

Manifest baru tidak akan menimpa file yang sudah ada. Hash dan ukuran memeriksa kesesuaian file dengan manifest, **bukan** asal, waktu, hak akses, kebenaran isi atau kepatuhan kompetisi. Metadata berasal dari input operator; `review_status` bukan bukti review. Manifest ini tidak otomatis kompatibel dengan manifest internal `audit_dossier.py`; itu dua format dengan tujuan berbeda. Keduanya tidak menghasilkan dossier final.

## C. Belum tersedia

Tidak ada transfer jaringan, penggabungan otomatis, tanda tangan kriptografis, versioning, backup SQLite, audit log append-only, bukti per-hop jaringan, pembatas 30 RPM atau pengujian di dua VPS. Jangan gunakan alat ini sebagai pengganti semua itu. Sebelum penggunaan produksi, uji dengan salinan data tidak sensitif dan review hak akses/disk di masing-masing mesin.
