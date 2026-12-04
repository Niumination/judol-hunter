# JUDOL-HUNTER · Command Center Hackathon Berantas Web Ilegal (IMPHNEN 2026)

Pipeline OSINT **100% pasif, read-only, ringan untuk VPS 20GB**, dan dikendalikan penuh lewat **Web Dashboard** — dirancang khusus supaya peserta **Solo maupun Tim** bisa mengumpulkan, memverifikasi, dan menembak ribuan URL ilegal Indonesia berpresisi >95% pada **Sabtu 5 Des 2026 00:00 WIB**.

---

## Fitur Unggulan

1. **Exact 1:1 IMPHNEN Normalizer & Deduplicator** (`src/normalizer.py`)
   - Persis mengikuti aturan `imphnen.dev/hackaton-anti-judol/info`: membuang `http(s)://`, `www.`, kapital domain, `?query`, `#fragment`, trailing `/`; mempertahankan subdomain selain `www.` dan path *case-sensitive*; menolak IP, port, userinfo, `localhost`, dan URL >300 karakter.
2. **Multi-Engine Passive OSINT (Berjalan 24/7 di VPS!)**
   - **CertStream Live + SAN Sibling Pivot:** Memantau sertifikat SSL baru setiap detik + otomatis memanen domain saudara (*mirror*) di sertifikat yang sama.
   - **crt.sh + Brand-Stem Mirror Pivot:** Mencari sertifikat baru 21 hari terakhir + memutar balik nama brand terkonfirmasi untuk menemukan domain mirror lain milik sindikat yang sama.
   - **URLScan.io Passive Miner:** Menangkap situs aktif bertitel Judol, Phishing Bank (BRImo, myBCA, Livin, Wondr, DANA Kaget, Bansos, Gebyar Undian), Pinjol Ilegal, dan Scam Indonesia.
   - **Public Threat Feeds (Filter ID):** URLhaus, OpenPhish, Phishing.Database disaring khusus target Indonesia.
   - **Recursive Link Alternatif & Bio-Aggregator Harvester:** Saat Verifier membuka situs ilegal atau halaman `heylink.me` / `linktr.ee` / `lynk.id`, mesin otomatis mengekstrak `<link rel="amphtml">`, redirect, dan tombol "Link Alternatif" lalu memasukkannya kembali ke antrean!
3. **Verifikasi 3-Lapis Anti-Sampah**
   - **Lapis 1:** Async HTTP Read-Only (cap 350 KB, header `Accept-Language: id-ID`), otomatis menyaring domain mati, parked, dan **halaman blokir Komdigi / TrustPositif / Internet Positif**.
   - **Lapis 2:** Mesin Skor Heuristik Indonesia + **Safe Domain Shield** (anti salah lapor berita Detik/Kompas, bank resmi, situs pemerintah).
   - **Lapis 3:** **AI Judge (DeepSeek Uncensored via Netra Runtime / OpenAI-compatible)** — cukup tempel API Key di menu *Pengaturan* browser!
4. **⚡ Day-0 Blitz Submitter (Batch 20 Link + Timer 3 Detik)**
   - 1 klik tombol hijau → mengambil 20 link prioritas **Tier 1** secara atomik (tidak pernah dobel!) → otomatis menyalin ke clipboard → hitung mundur jeda **3.0 detik** sesuai aturan `imphnen.dev` → tinggal paste & kirim manual!
5. **Generator Write-Up Wajib Top 3 Otomatis**
   - 1 klik menghasilkan laporan Markdown lengkap berisi statistik nyata databasemu.

---

## Cara Install & Jalankan (Super Mudah, 3 Langkah!)

### A. Di VPS Linux 20GB (Rekomendasi Utama — Jalan 24/7!)

Login ke VPS via SSH dari Terminal ThinkPad Hackintosh kamu, lalu jalankan:

```bash
# 1. Masuk ke folder project (atau git clone repo kamu)
cd judol-hunter

# 2. Install otomatis (cuma ~120 MB, sangat aman untuk VPS 20GB!)
bash setup.sh

# 3. Pasang service agar jalan 24/7 walau SSH ditutup:
sudo bash install-vps-service.sh
```

> Tidak mau pakai `systemd`? Kamu bisa langsung jalankan di dalam `tmux` / `screen`:
> ```bash
> bash run.sh autopilot
> ```

**Cara membuka Dashboard VPS dengan AMAN dari ThinkPad Hackintosh kamu:**
Buka Terminal di macOS, jalankan perintah SSH tunnel ini (ganti `user` dan `IP_VPS`):

```bash
ssh -L 8080:127.0.0.1:8080 user@IP_VPS
```

Biarkan terminal itu terbuka, lalu buka browser (Chrome/Safari) ke:
👉 **`http://localhost:8080`**

*(Karena dibuka lewat `localhost`, Dashboard aman tidak terbuka ke publik DAN tombol **Salin 20 Link** bekerja 100% otomatis!)*

---

### B. Di ThinkPad Hackintosh (macOS) Langsung

```bash
cd judol-hunter
bash setup.sh
bash run.sh
```

Lalu buka **`http://localhost:8080`** di browser!

---

## Playbook Harian Menuju Juara 1 (27 Nov – 6 Des 2026)

1. **27 Nov – 3 Des (Fase Panen 24/7):**
   - Biarkan **Mode Autopilot** aktif 24/7 di VPS.
   - Setiap hari luangkan 15–30 menit:
     - Buka tab **Import & Dork OSINT** → klik beberapa dork (terutama **Heylink/Linktree Judol** & **Phishing BRImo/Bansos/DANA Kaget**) → copy URL hasilnya → paste ke kotak Bulk Import.
     - Buka tab **Review Kilat** → tekan keyboard **`A`** (Approve), **`1`** (Approve Tier 1), **`X`** (Tolak) untuk membersihkan antrean `needs_review`.
   - Begitu panitia membagikan **API Key gratis DeepSeek Uncensored (Netra Runtime)**, buka tab **Pengaturan** → tempel API Base URL, API Key, dan Model → klik **Simpan** → Autopilot otomatis menjalankan AI Judge!
2. **4 Des Pukul 20.00 – 23.30 WIB (Fase Re-Verifikasi H-4 Jam):**
   - Klik tombol **🔄 Re-Cek URL Siap (H-4 Jam)** di tab Ringkasan agar link yang mendadak mati atau baru diblokir Komdigi otomatis dibuang sebelum submit dibuka!
3. **Sabtu 5 Des Pukul 00.00 WIB (DAY-0 BLITZ!):**
   - Buka 2 jendela browser berdampingan di ThinkPad:
     - **Kiri:** `http://localhost:8080` → tab **⚡ Day-0 Blitz (Batch 20)**
     - **Kanan:** Form Bulk Submit `imphnen.dev/hackaton-anti-judol`
   - Pilih **Tier 1 Dulu** → klik **⚡ AMBIL & SALIN 20 LINK BERIKUTNYA** → `Cmd+V` di kanan → kirim → klik **✅ Tandai Sudah Disubmit** → tunggu bar 3 detik hijau → ulangi!
   - Setelah Tier 1 habis, lanjutkan ke **Tier 2** (mirror pivot & long-tail), lalu panen terus hasil baru sepanjang 24 jam hingga **Min 6 Des 00:00 WIB**!
4. **Setelah Pengumuman (14 Des 2026):**
   - Jika masuk Top 3, buka tab **Pengaturan & Write-Up** → klik **✨ Generate Write-Up** → download `.md` dan kirim ke panitia!

---

## Kepatuhan Hukum & Keamanan

Seluruh sistem ini bersifat **100% pasif & read-only**:
- Tidak melakukan eksploitasi, *port scanning*, *brute-force*, *defacement*, DDoS, ataupun serangan terhadap layanan mana pun.
- Tidak mengisi formulir, login, mendaftar akun, atau bertransaksi di situs target.
- Tidak menggunakan bot auto-submit ke `imphnen.dev` — seluruh pengiriman dilakukan manual via formulir resmi panitia sesuai batas 20 link dan jeda 3 detik.
