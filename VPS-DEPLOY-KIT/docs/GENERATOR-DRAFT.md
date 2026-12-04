# Generator dossier draft — untuk review, bukan submission

Generator lama tetap dinonaktifkan. `ops/draft_dossier.py` adalah alternatif terbatas yang menghasilkan PDF berlabel **DRAFT — JANGAN SUBMIT** pada setiap halaman dan dua JSON untuk pemeriksaan internal. Ini **bukan** dossier Lampiran D lengkap atau klaim siap unggah; tidak menghitung poin, membuktikan klaim, mengumpulkan data, menjalankan AI atau mengirim apa pun.

## Mulai dengan contoh simulasi

Lihat `example-draft/input-simulasi.json` dan `bukti-simulasi.txt`: seluruhnya fiktif. Output contoh sudah ada; generator menolak menimpa output. Untuk percobaan baru, buat direktori lain dan salin kedua input tersebut, bukan output `DRAFT-*`.

1. Siapkan input JSON secara manual mengikuti struktur contoh dan artefak lokal di dalam direktori yang sama atau subdirektorinya. `source`, waktu pengambilan dengan offset timezone, catatan, kutipan, kode item dan hash harus berasal dari dokumentasi operator yang sebenarnya, bukan tebakan. Hitung hash menggunakan `sha256sum`.
2. Generator memakai ReportLab (`pip install reportlab`) dan saat ini hanya menerima teks ASCII cetak satu baris. `page_excerpt` maksimal 90 karakter; teks lain juga dibatasi. PDF tidak menyertakan file bukti atau screenshot; hanya rujukan dan ringkasan. Simpan bukti secara aman.
3. `python VPS-DEPLOY-KIT/ops/draft_dossier.py /path/ke/input.json` menghasilkan `DRAFT-REVIEW.pdf`, `DRAFT-claims.json`, dan `DRAFT-manifest.json` di direktori input. Tidak akan menimpa output yang sudah ada. Jangan berikan nama file output atau direktori yang mengandung data yang tak ingin dibuka oleh operator.
4. Dengan `pip install pymupdf`, jalankan `python VPS-DEPLOY-KIT/ops/audit_dossier.py /path/ke/DRAFT-REVIEW.pdf /path/ke/DRAFT-claims.json /path/ke/DRAFT-manifest.json`. Ikuti batasan pemeriksaan pada `AUDIT-DOSSIER-LOKAL.md`.
5. Operator meninjau bukti asli, aturan, isi, halaman, atribusi alat dan log AI, privasi, dan kelengkapan. Draft ini tidak boleh diunggah sebagai submission; perlu dibuat dan diperiksa dokumen final sesuai instruksi panitia.

Kutipan dibubuhkan berdasarkan input operator, bukan diambil otomatis dari file bukti: hash cocok dan pemeriksaan kutipan PDF tidak menjamin isi atau asal bukti. Nama log yang terisi juga tidak membuktikan log ada atau valid. Kode item tidak diperiksa terhadap daftar resmi; prasyarat dan batas skor tidak dihitung.
