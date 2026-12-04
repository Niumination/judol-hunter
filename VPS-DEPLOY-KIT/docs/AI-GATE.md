# Pemanggil AI tunggal — penggunaan dengan review operator

`ops/ai_review.py` adalah klien sederhana untuk satu permintaan, **bukan** agent, classifier otomatis, atau keputusan skor. Hanya bahan non-sensitif yang sudah dipilih operator; output adalah saran yang harus diverifikasi. Contoh ini tidak mengeksekusi panggilan API di lingkungan persiapan. Endpoint dan model mengikuti Handbook §4.1, tetapi akses aktual belum diuji.

`ops/ai_rate_gate.py` menggunakan SQLite pada **satu VPS** untuk mengalokasikan paling banyak 25 slot dalam setiap jendela 60 detik di antara proses yang menggunakan file gate sama. Diuji dengan 40 proses kompetisi slot sintetis. Ini bukan pembatas untuk alat yang melewatinya. Matikan/konfigurasi semua pemanggil lain (termasuk classifier lama, Hermes/OpenCode serta VPS lain), gunakan satu proses pemanggil secara operasional, dan jangan membagikan DB melalui network filesystem. Concurrency bukan RPM. Slot dihitung meskipun permintaan gagal; jangan hapus atau reset DB selama periode pemakaian. Pastikan jam benar. Gate tidak memperhitungkan penggunaan key sebelum gate diaktifkan, pemanggil lain, penundaan OS/network, atau kebijakan limiter penyedia. Perlakukan sebagai guard tambahan, bukan jaminan 30 RPM.

Siapkan direktori privat `chmod 700` dan input yang tidak berisi NIK, nomor HP korban, kredensial, API key, atau data yang tidak boleh dikirim ke pihak ketiga. Masukkan kunci ke environment secara privat; hindari menaruhnya dalam argumen, file publik atau riwayat shell. Pastikan permintaan ini memang diperbolehkan dan waktu telah dikonfirmasi panitia. Perhatikan Handbook menyatakan periode 5–12 Des, sedangkan pengguna melaporkan technical meeting membatasi 5 Des 00:01–6 Des 00:00 WIB. Kode tidak mengasumsikan tanggal: operator **wajib** memasukkan awal/akhir berzona yang sudah dikonfirmasi; akhir bersifat eksklusif.

```bash
# Gunakan environment yang telah menyiapkan AI_API_KEY secara aman.
python VPS-DEPLOY-KIT/ops/ai_review.py \
  --input /direktori-privat/input-bersih.txt \
  --gate-db /direktori-privat/gate.sqlite \
  --output /direktori-privat/respons-001.json \
  --start '2026-12-05T00:01:00+07:00' \
  --end '2026-12-06T00:00:00+07:00'
```

Contoh waktu di atas mencerminkan laporan pengguna, bukan konfirmasi independen; ganti hanya berdasarkan pengumuman resmi terbaru. Tidak ada retry otomatis; jika 429/timeout terjadi, slot tetap terpakai dan operator memeriksa penyebab sebelum melanjutkan. `AI_API_KEY` hanya dibaca environment dan tidak dicatat dalam output. Output berisi respons dan hash input; tetap bisa sensitif, simpan privat. API dapat menerima data itu meski penyedia menyatakan zero retention; kebijakan penyedia tidak menggantikan minimisasi data.

Jika proses gagal, pesan CLI sengaja tidak memuat isi respons server atau key. Uji lokal memakai `httpx.MockTransport`: tidak ada call API sebenarnya. Jangan menyatakan pemakaian AI jika tidak ada pemakaian nyata; cocokkan output dan dashboard panitia. Jangan gunakan classifier lama `src/verifier/ai_classifier.py` secara paralel: ia tidak menggunakan gate ini dan dapat mengubah status berdasarkan AI.
