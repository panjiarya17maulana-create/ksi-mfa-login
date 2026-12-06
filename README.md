# Simulasi Login dengan Verifikasi Tambahan (MFA/TOTP)

Final Project KSI - CPMK 9 Teknologi Keamanan - **Topik 1**.

Prototipe login dua langkah: **kata sandi** lalu **kode verifikasi 6 digit (TOTP, RFC 6238)**.
Semua data sintetis; server hanya berjalan di komputer sendiri (127.0.0.1). Tidak butuh pustaka eksternal.

## Kebutuhan
- Node.js 18+
- (Opsional, hanya untuk membuat ulang laporan PDF) `pip install reportlab`

## Menjalankan prototipe
```bash
npm start                  # MFA aktif   -> buka http://127.0.0.1:8000
npm run start:insecure     # mode rentan (hanya untuk pengujian "kondisi bermasalah")
```
- Akun latihan: `mahasiswa` / `Latihan#2026`
- Kode verifikasi dilihat di **http://127.0.0.1:8000/authenticator** (simulator aplikasi authenticator, khusus demo).
  Rahasia Base32 di halaman itu juga bisa dimasukkan ke Google Authenticator secara manual.
- Log audit: `logs/auth.log`

## Menjalankan pengujian
```bash
npm run scenarios                         # 10 skenario, 3 kondisi
npm test                                  # uji TOTP + uji end-to-end HTTP
```

## Struktur
| File | Fungsi |
|---|---|
| `totp.js` | HOTP/TOTP (RFC 4226/6238) dengan pustaka bawaan Node.js |
| `auth.js` | Logika login: PBKDF2, lockout, anti-replay, sesi, audit log |
| `app.js` | Server web lokal dan halaman HTML |
| `run-scenarios.js` | Skenario pengujian sistem (normal / bermasalah / setelah kontrol) |
| `tests/` | Uji unit dan end-to-end Node.js |
| `report/screenshots/` | Screenshot demo aplikasi |
| `docs/` | Panduan pengerjaan, skrip video, contoh log |

## Kontrol keamanan yang diterapkan
Hash sandi PBKDF2-SHA256 + salt - TOTP dengan jendela +/-30 dtk - kode sekali pakai (anti-replay) - lockout 5x gagal/60 dtk -
pesan error generik - token tahap-1 bukan sesi - cookie HttpOnly+SameSite=Strict - CSP/X-Frame-Options - audit log tanpa rahasia.

## Peringatan
Hanya untuk **pembelajaran**. Belum layak produksi (tanpa HTTPS, sesi di memori, tanpa CSRF token, tanpa kode pemulihan).
Jangan memakai sandi atau data pribadi sungguhan.
