# Panduan Pengerjaan - Topik 1 (Login dengan Verifikasi Tambahan)

## A. Rencana kerja (hari ini 2 Desember 2026)
| Tanggal | Yang dikerjakan |
|---|---|
| 2-7 Des | **Minta persetujuan dosen** untuk topik & skenario (portal akademik + TOTP). Jalankan prototipe. Bagi tugas. Baca kode sampai paham. Siapkan slide untuk 8 Des. |
| **8 Des** | Presentasi kemajuan 1: masalah, teknologi (MFA/TOTP), rancangan awal (diagram alur + tabel ancaman-kontrol). |
| 9-14 Des | Lakukan **modifikasi milik kelompok** (lihat bagian E), ambil screenshot sendiri, buat repo GitHub, jalankan ulang pengujian. |
| **15 Des** | Presentasi kemajuan implementasi: demo prototipe + hasil uji sementara. |
| 16-21 Des | Rekam video demo, finalkan laporan (isi nama, NIM, link), latihan tanya-jawab per anggota. |
| **22 Des** | Presentasi final + kumpulkan di **ilmu 2**: PDF laporan, berkas implementasi (zip/GitHub + petunjuk jalan), link video. |

## B. Langkah dari awal
1. **Pahami konsepnya** (30 menit): sandi = faktor "apa yang diketahui", kode TOTP = faktor "apa yang dimiliki".
   Server dan aplikasi authenticator berbagi rahasia; keduanya menghitung `HMAC-SHA1(rahasia, waktu/30)` -> 6 digit.
2. **Jalankan prototipe**: `python app.py`, buka `/login`, masuk dengan `mahasiswa / Latihan#2026`, ambil kode dari `/authenticator`.
3. **Jalankan pengujian**: `python run_scenarios.py` dan `python -m unittest discover tests -v`.
4. **Baca kode berurutan**: `totp.py` -> `auth.py` -> `app.py` -> `run_scenarios.py`. Untuk tiap fungsi, tulis satu kalimat penjelasan dengan kata-kata sendiri.
5. **Kustomisasi** (bagian E) agar karya benar-benar milik kelompok.
6. **Buat repo GitHub**:
   ```bash
   git init && git add . && git commit -m "Final project KSI topik 1"
   git branch -M main
   git remote add origin https://github.com/<user>/<repo>.git
   git push -u origin main
   ```
   (`.gitignore` sudah mengecualikan `data/users.json` dan log.)
7. **Ambil screenshot** sendiri, simpan di `report/screenshots/` dengan nama file yang sama.
8. **Isi laporan**: edit KONFIGURASI di `report/build_report.py`, jalankan `python report/build_report.py`.
   Nama file otomatis `KSI_FinalProject_<NamaKelompok>.pdf`.
9. **Lampirkan link prompt AI** (bagikan percakapan AI Anda) dan isi baris "Perubahan oleh kelompok" di bagian 8 laporan **dengan jujur**.
10. **Rekam video demo** (skrip di bagian C), unggah, tempel link ke laporan.
11. **Kumpulkan** ke ilmu 2 sebelum/pada 22 Des.

## C. Skrip video demo (5-7 menit)
| Menit | Isi |
|---|---|
| 0:00 | Perkenalan kelompok, masalah (sandi bocor), tujuan. |
| 0:45 | Teknologi: MFA/TOTP, diagram alur di laporan. |
| 1:30 | **Kondisi A (normal)**: login -> kode dari `/authenticator` -> dashboard. Tunjukkan sandi salah -> pesan generik. |
| 2:30 | **Kondisi B (bermasalah)**: `python app.py --no-mfa`; "penyerang" masuk hanya dengan sandi. |
| 3:15 | **Kondisi C (setelah kontrol)**: MFA aktif; sandi benar tapi kode salah -> ditolak; 5x salah -> akun terkunci. |
| 4:15 | Jalankan `python run_scenarios.py` (10/10 sesuai) dan `unittest`. Tunjukkan `logs/auth.log`. |
| 5:15 | Manfaat, keterbatasan (phishing real-time, tanpa HTTPS), kebutuhan penerapan, penutup. |
Setiap anggota sebaiknya berbicara dan menjelaskan kontribusinya sendiri.

## D. Kerangka presentasi
**8 Des (6-7 slide):** judul -> masalah -> teknologi MFA/TOTP -> alasan memilih -> diagram alur -> tabel ancaman vs kontrol -> rencana pengujian & pembagian tugas.
**15 Des:** demo langsung + hasil T1-T10 sementara + kendala.
**22 Des:** masalah -> teknologi -> desain -> demo -> hasil uji (tabel 3 kondisi) -> manfaat/keterbatasan/risiko/kebutuhan penerapan -> kontribusi tiap anggota -> penggunaan AI.

## E. Ide kustomisasi (pilih 1-3, lalu catat di laporan)
- Ubah skenario/nama sistem (mis. SIAKAD kampus Anda), teks, dan tampilan.
- Ubah parameter: jumlah gagal (`max_failures`), lama kunci, `window` TOTP -> uji dampaknya.
- Tambah **kode pemulihan** sekali pakai (mengatasi risiko kehilangan ponsel).
- Tambah pembatasan per IP, atau skenario uji baru (mis. kode dengan spasi, kode panjang salah).
- Tambah perbandingan OTP 6 digit vs 8 digit pada peluang tebakan.

## F. Pertanyaan yang kemungkinan diajukan (siapkan jawaban masing-masing)
1. Bagaimana TOTP menghasilkan 6 digit? (HMAC-SHA1, counter = waktu/30, dynamic truncation, mod 10^6)
2. Mengapa pemeriksaan kode memakai jendela +/-1 langkah? Apa risikonya jika diperlebar?
3. Apa itu replay dan bagaimana `last_step` mencegahnya?
4. Mengapa pesan error dibuat generik? Apa itu user enumeration?
5. Mengapa sandi di-hash dengan PBKDF2 + salt, bukan SHA-256 biasa atau teks asli?
6. Mengapa token tahap-1 tidak boleh menjadi sesi login?
7. Apa kelemahan lockout per akun? (DoS penguncian akun sah)
8. Mengapa TOTP tetap bisa di-phish? Apa bedanya dengan passkey?
9. Apa bedanya kondisi B dan C pada pengujian Anda, dan apa buktinya?
10. Apa yang harus ditambah agar layak produksi? (HTTPS, enkripsi rahasia, pemulihan, CSRF, rate limit, NTP, pustaka teruji)

## G. Etika dan integritas
- Hanya data sintetis; jangan memasukkan sandi/akun sungguhan; server hanya di `127.0.0.1`.
- Cantumkan nama alat AI, bagian yang dibantu, cara memeriksa, dan **link prompt**.
- Kode yang tidak bisa Anda jelaskan saat verifikasi tidak menunjukkan penguasaan materi: pastikan **semua anggota** memahami semua bagian.
