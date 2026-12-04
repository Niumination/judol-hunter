# Pemeriksaan mekanis dossier — bukan persetujuan submission

Generator `arena303.dossier.build()` dinonaktifkan karena klaim, atribusi, dan halaman bukti hasil otomatis belum aman. Perintah CLI `dossier` karena itu juga akan gagal dengan pesan yang disengaja. Jangan melewati guard ini untuk membuat submission. Buat dossier melalui proses terverifikasi manusia sambil perbaikan generator disiapkan.

Audit lokal berjalan tanpa jaringan. Instal PyMuPDF di lingkungan Python tepercaya: `python -m pip install pymupdf`. Simpan manifest dan artefak di direktori aman yang sama; path `file` pada manifest relatif terhadap direktori manifest, tidak boleh mengarah keluar. Catat SHA-256 file dengan `sha256sum nama-file`.

Contoh struktur manifest (nilai di bawah ilustrasi saja, harus diganti; bukan bukti):

```json
{
  "evidence": [
    {"item_code": "EVID_BASIC", "file": "raw/halaman.html", "sha256": "GANTI_DENGAN_SHA256_ASLI", "page_excerpt": "Kutipan tepat pada halaman bukti PDF"}
  ],
  "tools_used": [],
  "ai_used": [],
  "tools_used_log": "",
  "ai_used_log": ""
}
```

Jalankan: `python VPS-DEPLOY-KIT/ops/audit_dossier.py dossier.pdf claims.json manifest.json`. Status gagal dan exit code 1 berarti setidaknya satu pemeriksaan tidak lolos. `CHECKS_PASSED_NOT_PROOF` **bukan** bukti kesesuaian aturan maupun kebenaran isi.

Diperiksa: PDF dapat dibuka dan punya sedikitnya satu halaman berteks; nomor halaman setiap klaim ada; setiap klaim punya artefak dengan hash cocok dan kutipan yang muncul di halaman yang dirujuk; daftar alat/AI sama antara manifest dan claims; referensi log tidak kosong jika daftar terisi.

**Tidak diperiksa:** apakah bukti autentik, kutipan relevan dan cukup untuk item, timestamp valid, klaim menurut handbook benar, log AI/tools benar-benar ada, teks PDF sama dengan konten artefak, bukti bersifat publik, apakah klaster atau skor valid, atau apakah dokumen aman untuk dibagikan. Kutipan bisa dimanipulasi dan keberadaan nama log bukan bukti pemakaian. Operator harus memeriksa semua ini, termasuk aturan privasi dan pihak penerima, secara mandiri.

`enrich.py` mengakses daftar path secara aktif dan mengikuti tautan: jangan jalankan sebelum panitia mengonfirmasi setiap operasi dan target diperbolehkan; GET tidak otomatis berarti sesuai aturan. Jangan mengakses konten sensitif atau melakukan transaksi.
