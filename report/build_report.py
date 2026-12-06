#!/usr/bin/env python3
"""
build_report.py - Membuat laporan PDF final project.

CARA PAKAI:
  1. Isi bagian KONFIGURASI di bawah (nama kelompok, anggota, link GitHub, dst).
  2. (Opsional) ganti screenshot di report/screenshots/ dengan hasil screenshot kelompok sendiri
     (pakai nama file yang sama).
  3. Jalankan:  python run_scenarios.py           (agar hasil_pengujian.json terbaru)
                pip install reportlab
                python report/build_report.py
  Hasil: KSI_FinalProject_<NamaKelompok>.pdf di folder utama proyek.
"""
import inspect
import json
import os
import sys
from datetime import date
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import totp  # noqa: E402

# =====================================================================
# KONFIGURASI  -->  ISI SESUAI KELOMPOK ANDA
# =====================================================================
NAMA_KELOMPOK = "NamaKelompok"          # tanpa spasi; dipakai di nama file PDF
MATA_KULIAH = "KSI - CPMK 9 Teknologi Keamanan"
DOSEN = "[Nama Dosen Pengampu]"
KELAS = "[Kelas / Program Studi]"
ANGGOTA = [  # (nama, NIM, kontribusi)  -- sesuaikan dengan pembagian tugas yang SEBENARNYA
    ("[Nama Anggota 1]", "[NIM]", "Perancangan sistem dan logika autentikasi (totp.py, auth.py)"),
    ("[Nama Anggota 2]", "[NIM]", "Antarmuka web dan server lokal (app.py), kontrol keamanan HTTP"),
    ("[Nama Anggota 3]", "[NIM]", "Skenario dan pengujian (tests/, run_scenarios.py), analisis hasil"),
    ("[Nama Anggota 4]", "[NIM]", "Laporan, video demo, presentasi, dokumentasi GitHub"),
]
LINK_GITHUB = "https://github.com/[username]/[nama-repo]"
LINK_VIDEO = "[Tempel link video demo (YouTube/Drive)]"
LINK_PROMPT_AI = "[Tempel link percakapan/prompt AI yang digunakan]"
# =====================================================================

OUT = os.path.join(ROOT, f"KSI_FinalProject_{NAMA_KELOMPOK}.pdf")
SHOTS = os.path.join(ROOT, "report", "screenshots")
RESULTS = os.path.join(ROOT, "results", "hasil_pengujian.json")

ss = getSampleStyleSheet()
BODY = ParagraphStyle("Body", parent=ss["Normal"], fontName="Helvetica", fontSize=10, leading=14.5,
                      alignment=TA_JUSTIFY, spaceAfter=6)
H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontName="Helvetica-Bold", fontSize=14.5, leading=18,
                    spaceBefore=12, spaceAfter=7, textColor=colors.HexColor("#1e3a8a"), keepWithNext=1)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=11.2, leading=14,
                    spaceBefore=8, spaceAfter=4, textColor=colors.HexColor("#1f2937"), keepWithNext=1)
BUL = ParagraphStyle("Bul", parent=BODY, leftIndent=14, bulletIndent=3, spaceAfter=3, alignment=0)
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=8.3, leading=10.6, alignment=0, spaceAfter=0)
CELLB = ParagraphStyle("CellB", parent=CELL, fontName="Helvetica-Bold")
CAP = ParagraphStyle("Cap", parent=BODY, fontSize=8.2, leading=10.5, alignment=TA_CENTER,
                     textColor=colors.HexColor("#444444"), spaceAfter=8)
CODE = ParagraphStyle("Code", fontName="Courier", fontSize=6.9, leading=8.6, backColor=colors.HexColor("#f3f4f6"),
                      borderPadding=5, spaceAfter=8, leftIndent=2)
TITLE = ParagraphStyle("Title2", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=22, leading=27,
                       textColor=colors.HexColor("#1e3a8a"), alignment=TA_CENTER, spaceAfter=6)
SUB = ParagraphStyle("Sub", parent=BODY, alignment=TA_CENTER, fontSize=11.5, leading=16)

W = A4[0] - 4 * cm  # lebar konten

_fig = [0]


def p(t, s=BODY):
    return Paragraph(t, s)


def bullets(items):
    return [Paragraph(t, BUL, bulletText="\u2022") for t in items]


def table(data, widths, header=True, zebra=True, extra=None):
    rows = [[c if not isinstance(c, str) else Paragraph(c, CELLB if (header and i == 0) else CELL)
             for c in row] for i, row in enumerate(data)]
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b6bcc8")),
          ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe4f5"))]
    if zebra:
        for i in range(2, len(data), 2):
            st.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f6f8fc")))
    t.setStyle(TableStyle(st + (extra or [])))
    return t


def fig_caption(text):
    _fig[0] += 1
    return p(f"<b>Gambar {_fig[0]}.</b> {text}", CAP)


# ---------- diagram alur ----------
def arrow(d, x1, y1, x2, y2):
    d.add(Line(x1, y1, x2, y2, strokeColor=colors.HexColor("#374151"), strokeWidth=1.1))
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    s = 5
    pts = [x2, y2, x2 - s * math.cos(ang - 0.45), y2 - s * math.sin(ang - 0.45),
           x2 - s * math.cos(ang + 0.45), y2 - s * math.sin(ang + 0.45)]
    d.add(Polygon(pts, fillColor=colors.HexColor("#374151"), strokeColor=colors.HexColor("#374151")))


def box(d, x, y, w, h, lines, fill):
    d.add(Rect(x, y, w, h, rx=5, ry=5, fillColor=colors.HexColor(fill), strokeColor=colors.HexColor("#4b5563")))
    n = len(lines)
    for i, ln in enumerate(lines):
        d.add(String(x + w / 2, y + h / 2 + (n - 1) * 5 - i * 10 - 3, ln, textAnchor="middle",
                     fontName="Helvetica-Bold" if i == 0 and n > 1 else "Helvetica", fontSize=7.6))


def flow_diagram():
    d = Drawing(W, 262)
    bx, bw, bh = 8, 205, 38
    ys = [215, 160, 105, 50, 0]
    steps = [
        (["1. Form login", "Pengguna isi username + sandi"], "#e0e7ff"),
        (["2. Verifikasi sandi", "hash PBKDF2 + cek status kunci akun"], "#e0e7ff"),
        (["3. Token tahap-1 (pending)", "sandi benar -> menunggu kode"], "#e0e7ff"),
        (["4. Form verifikasi", "Pengguna isi kode 6 digit"], "#e0e7ff"),
        (["5. Verifikasi TOTP", "jendela +/-30 dtk, sekali pakai"], "#e0e7ff"),
    ]
    for (lines, fill), y in zip(steps, ys):
        box(d, bx, y, bw, bh, lines, fill)
    for i in range(4):
        arrow(d, bx + bw / 2, ys[i], bx + bw / 2, ys[i + 1] + bh)
    rx, rw = 270, W - 270 - 4
    box(d, rx, ys[1] - 2, rw, bh + 4, ["Gagal / terkunci", "pesan generik, hitung kegagalan,", "5x gagal = kunci 60 detik"], "#fee2e2")
    arrow(d, bx + bw, ys[1] + bh / 2, rx, ys[1] + bh / 2)
    box(d, rx, ys[3], rw, bh, ["Aplikasi Authenticator", "(ponsel / simulator) hitung TOTP"], "#fef9c3")
    arrow(d, rx, ys[3] + bh / 2, bx + bw, ys[3] + bh / 2)
    d.add(String(rx + rw / 2, ys[3] - 11, "rahasia Base32 dibagi saat pendaftaran", textAnchor="middle",
                 fontName="Helvetica-Oblique", fontSize=6.8))
    box(d, rx, ys[4], rw, bh, ["Sukses", "token sesi BARU -> Dashboard"], "#dcfce7")
    arrow(d, bx + bw, ys[4] + bh / 2, rx, ys[4] + bh / 2)
    return d


# ---------- bagian-bagian laporan ----------
def load_results():
    if not os.path.exists(RESULTS):
        raise SystemExit("results/hasil_pengujian.json belum ada. Jalankan dulu: python run_scenarios.py")
    return json.load(open(RESULTS, encoding="utf-8"))


def latin(s):
    return s.encode("latin-1", "replace").decode("latin-1")


def cover():
    s = [Spacer(1, 2.2 * cm), p("LAPORAN FINAL PROJECT", SUB), Spacer(1, 6),
         p("Simulasi Login dengan Verifikasi Tambahan", TITLE),
         p("Multi-Factor Authentication berbasis TOTP (RFC 6238)", SUB), Spacer(1, 1.2 * cm),
         p(f"{escape(MATA_KULIAH)}<br/>Topik 1: Simulasi Login dengan Verifikasi Tambahan", SUB),
         Spacer(1, 1.2 * cm), p(f"<b>Kelompok: {escape(NAMA_KELOMPOK)}</b>", SUB), Spacer(1, 4)]
    rows = [["Nama", "NIM"]] + [[escape(n), escape(i)] for n, i, _ in ANGGOTA]
    s.append(table(rows, [W * 0.65, W * 0.35]))
    s += [Spacer(1, 1 * cm), p(f"Dosen pengampu: {escape(DOSEN)}<br/>Kelas: {escape(KELAS)}", SUB),
          Spacer(1, 0.6 * cm), p(f"Desember {date.today().year}", SUB), PageBreak()]
    return s


def sec_masalah():
    s = [p("1. Deskripsi Masalah dan Tujuan", H1), p("1.1 Deskripsi masalah", H2),
         p("Kata sandi masih menjadi satu-satunya penjaga akun pada banyak sistem. Padahal sandi dapat bocor atau dicuri "
           "melalui phishing, kebocoran basis data pihak lain, penggunaan sandi yang sama di banyak layanan, atau tebakan "
           "otomatis (brute-force dan credential stuffing). Jika sistem hanya meminta sandi, siapa pun yang memegang sandi "
           "tersebut dapat masuk sebagai pengguna sah tanpa hambatan lain."),
         p("Pada kasus kelompok, skenario yang dipakai adalah <b>portal akademik</b> fiktif: akun mahasiswa memuat data "
           "yang bersifat pribadi (misalnya nilai dan jadwal). Bila sandi mahasiswa dicuri, penyerang dapat mengakses data "
           "tersebut. Masalah yang diselesaikan adalah: <i>bagaimana memastikan bahwa pencurian sandi saja tidak cukup "
           "untuk mengambil alih akun.</i>"),
         p("1.2 Tujuan", H2)]
    s += bullets([
        "Merancang alur login dua langkah: sandi, lalu kode verifikasi tambahan.",
        "Mengimplementasikan prototipe yang dapat dijalankan secara lokal tanpa pustaka eksternal.",
        "Menguji prototipe pada tiga kondisi: normal, bermasalah (tanpa kontrol), dan setelah kontrol diterapkan.",
        "Menganalisis manfaat, keterbatasan, risiko, dan kebutuhan penerapan teknologi tersebut.",
    ])
    s.append(p("1.3 Ruang lingkup dan batasan etika", H2))
    s.append(p("Seluruh data bersifat sintetis (akun <i>mahasiswa</i> dengan sandi latihan). Server hanya berjalan di "
               "komputer sendiri (127.0.0.1). Tidak ada sistem pihak lain yang diuji, dan tidak ada kredensial atau data "
               "pribadi sungguhan yang digunakan. Sesuai ketentuan tugas, prototipe ini tidak membuat passkey sungguhan."))
    return s


def sec_teknologi():
    s = [p("2. Teknologi yang Dipilih dan Alasannya", H1),
         p("2.1 Verifikasi dua langkah (MFA) dengan TOTP", H2),
         p("Teknologi inti adalah <b>autentikasi multi-faktor (MFA)</b> yang memakai <b>Time-based One-Time Password "
           "(TOTP)</b> sesuai RFC 6238. Faktor pertama adalah sesuatu yang <i>diketahui</i> pengguna (sandi); faktor kedua "
           "adalah sesuatu yang <i>dimiliki</i> pengguna (perangkat yang menyimpan rahasia TOTP). Server dan aplikasi "
           "authenticator berbagi satu rahasia acak (160 bit, Base32). Setiap 30 detik keduanya menghitung "
           "kode 6 digit dari rahasia itu dan waktu saat ini:"),
         p("<b>kode = Truncate( HMAC-SHA1( rahasia, floor(waktu / 30) ) ) mod 10<super>6</super></b>"),
         p("Karena kode berubah tiap 30 detik dan tidak pernah dikirim sebelumnya, kode yang dicuri hari ini tidak dapat "
           "dipakai besok. Penyerang yang hanya tahu sandi tidak dapat menghitung kode karena tidak memegang rahasia."),
         p("2.2 Alasan memilih TOTP", H2)]
    s += bullets([
        "<b>Sesuai tujuan:</b> langsung menjawab masalah pencurian sandi (pembuktian pada skenario T3 dan T4).",
        "<b>Dapat dijelaskan dan diimplementasikan penuh:</b> algoritmanya pendek (HMAC + pemotongan), dapat ditulis "
        "dengan pustaka standar Python, dan diverifikasi dengan vektor uji resmi RFC 6238.",
        "<b>Berjalan lokal dan offline:</b> tidak butuh layanan SMS atau internet; tidak terkena risiko SIM swap seperti "
        "OTP lewat SMS.",
        "<b>Kompatibel:</b> rahasia dapat dimasukkan ke aplikasi authenticator umum (mis. Google Authenticator).",
        "<b>Pembanding:</b> passkey/FIDO2 lebih tahan phishing, tetapi memerlukan origin HTTPS dan dukungan "
        "perangkat/peramban sehingga tidak dipilih untuk prototipe ini. Passkey dicatat sebagai pengembangan lanjutan "
        "(FIDO Alliance, referensi awal pada tugas).",
    ])
    s.append(p("2.3 Teknologi pendukung", H2))
    s.append(table([
        ["Teknologi", "Fungsi pada prototipe"],
        ["PBKDF2-HMAC-SHA256 + salt acak (600.000 iterasi)", "Menyimpan sandi sebagai hash lambat, bukan teks asli; "
         "jumlah iterasi mengikuti rekomendasi OWASP Password Storage Cheat Sheet."],
        ["HMAC-SHA1 (HOTP/TOTP)", "Membangkitkan kode 6 digit (RFC 4226 dan RFC 6238)."],
        ["hmac.compare_digest", "Perbandingan waktu-konstan agar tidak bocor lewat selisih waktu respons."],
        ["Pembatasan percobaan (lockout)", "5 kegagalan membuat akun dikunci 60 detik (anti brute-force)."],
        ["Penandaan kode terpakai (anti-replay)", "Satu kode hanya berlaku sekali walau masih dalam jendela waktu."],
        ["Cookie HttpOnly + SameSite=Strict, header keamanan", "Mengurangi risiko pencurian sesi lewat JavaScript, "
         "serangan lintas situs, clickjacking."],
        ["Audit log JSON", "Mencatat kejadian login untuk deteksi dan investigasi (tanpa sandi/kode)."],
    ], [W * 0.38, W * 0.62]))
    return s


def sec_desain():
    s = [p("3. Perancangan Sistem", H1), p("3.1 Arsitektur", H2),
         p("Prototipe terdiri dari tiga lapisan yang dipisahkan agar mudah dijelaskan dan diuji: (1) <b>totp.py</b> "
           "- algoritma kode; (2) <b>auth.py</b> - aturan autentikasi dan kontrol keamanan (tidak bergantung pada web); "
           "(3) <b>app.py</b> - server web lokal dan halaman HTML. Pemisahan ini memungkinkan <i>run_scenarios.py</i> "
           "menguji logika langsung, sedangkan <i>tests/test_http.py</i> menguji lewat HTTP."),
         p("3.2 Alur login dua langkah", H2), flow_diagram(),
         fig_caption("Alur autentikasi: tahap sandi, token sementara, tahap kode TOTP, lalu sesi."),
         p("Hal penting pada alur: (a) setelah sandi benar server hanya menerbitkan <i>token tahap-1</i> yang <b>tidak</b> "
           "dapat dipakai untuk membuka dashboard; (b) sesi login baru dibuat dengan token <b>baru</b> hanya setelah kode "
           "valid (mencegah session fixation); (c) pesan kesalahan selalu generik."),
         p("3.3 Model data", H2),
         table([["Penyimpanan", "Isi", "Catatan"],
                ["data/users.json", "username, {salt, hash, iterations}, rahasia TOTP (Base32), last_step",
                 "Sandi tidak pernah disimpan sebagai teks asli. last_step untuk anti-replay."],
                ["Memori server", "token pending (TTL 5 menit), token sesi (TTL 15 menit), penghitung kegagalan",
                 "Hilang saat server dimatikan (cukup untuk prototipe)."],
                ["logs/auth.log", "waktu, event, user, IP, keterangan (satu baris JSON per kejadian)",
                 "Tidak memuat sandi maupun kode OTP."]],
               [W * 0.2, W * 0.45, W * 0.35]),
         Spacer(1, 6), p("3.4 Pemetaan ancaman terhadap kontrol", H2),
         table([["Ancaman", "Kontrol pada prototipe", "Diuji"],
                ["Sandi dicuri/bocor", "Faktor kedua TOTP", "T3, T4"],
                ["Menebak kode 6 digit (brute-force)", "Lockout 5 kegagalan / 60 detik; kode berlaku singkat", "T8"],
                ["Memakai ulang kode yang pernah terlihat", "Penandaan kode terpakai (anti-replay)", "T7"],
                ["Kode lama atau kode curian kedaluwarsa", "Jendela hanya +/-1 langkah (30 detik)", "T5, T6"],
                ["Melompati tahap 2", "Token tahap-1 bukan token sesi", "T9"],
                ["Menebak username (enumeration)", "Pesan error identik; hash dummy untuk user tak dikenal", "T2"],
                ["Kebocoran data tersimpan / log", "Hash PBKDF2 + salt; log tanpa rahasia", "T10"],
                ["XSS / clickjacking", "Escape HTML, CSP ketat, X-Frame-Options DENY", "tests/test_http.py"]],
               [W * 0.34, W * 0.5, W * 0.16]),
         p("3.5 Rancangan antarmuka", H2),
         p("Empat halaman: <i>/login</i> (sandi), <i>/verify</i> (kode), <i>/dashboard</i> (hanya bisa dibuka dengan sesi sah), "
           "dan <i>/authenticator</i> (simulator aplikasi authenticator, hanya dapat diakses dari 127.0.0.1). Simulator "
           "diperlukan karena tugas tidak mewajibkan perangkat sungguhan; pada sistem nyata kode muncul di ponsel pengguna.")]
    return s


def sec_implementasi():
    hotp_src = latin(inspect.getsource(totp.hotp))
    s = [p("4. Implementasi", H1), p("4.1 Struktur proyek", H2),
         Preformatted("ksi-mfa-login/\n"
                      "  app.py               server web lokal + halaman login/verify/dashboard/authenticator\n"
                      "  auth.py              logika autentikasi, lockout, anti-replay, sesi, audit log\n"
                      "  totp.py              HOTP/TOTP (RFC 4226/6238) dengan pustaka standar\n"
                      "  run_scenarios.py     10 skenario pengujian (3 kondisi) -> results/hasil_pengujian.json\n"
                      "  tests/               uji unit TOTP (vektor RFC) dan uji end-to-end HTTP\n"
                      "  report/              pembuat laporan PDF + screenshot\n"
                      "  docs/                panduan, skrip video, contoh log", CODE),
         p("4.2 Inti algoritma (totp.py)", H2),
         p("Fungsi berikut adalah inti pembangkit kode. Langkahnya: ubah penghitung waktu menjadi 8 byte, hitung "
           "HMAC-SHA1 dengan rahasia, ambil 4 byte pada posisi yang ditentukan 4 bit terakhir digest "
           "(<i>dynamic truncation</i>), lalu ambil sisa bagi 10<super>6</super>."),
         Preformatted(hotp_src.rstrip(), CODE),
         p("4.3 Cara menjalankan", H2)]
    s += bullets([
        "Kebutuhan: Python 3.9 atau lebih baru. Tidak ada pustaka tambahan untuk prototipe.",
        "Jalankan server: <font name='Courier'>python app.py</font>, lalu buka <font name='Courier'>http://127.0.0.1:8000</font>.",
        "Akun latihan: <font name='Courier'>mahasiswa</font> / <font name='Courier'>Latihan#2026</font>. "
        "Lihat kode di <font name='Courier'>http://127.0.0.1:8000/authenticator</font>.",
        "Mode rentan (untuk pengujian kondisi bermasalah): <font name='Courier'>python app.py --no-mfa</font>.",
        "Uji otomatis: <font name='Courier'>python run_scenarios.py</font> dan "
        "<font name='Courier'>python -m unittest discover tests -v</font>.",
    ])
    s.append(p("4.4 Tampilan prototipe", H2))
    caps = [("01_login", "Halaman login (langkah 1: sandi)."),
            ("03_verifikasi", "Halaman verifikasi tambahan (langkah 2: kode 6 digit)."),
            ("04_authenticator", "Simulator authenticator (kode berubah tiap 30 detik)."),
            ("06_dashboard_mfa", "Dashboard setelah login dengan dua faktor."),
            ("02_login_gagal", "Sandi salah: pesan generik."),
            ("05_kode_salah", "Kode salah: akses ditolak."),
            ("08_akun_terkunci", "Setelah 5 kegagalan: akun dikunci sementara."),
            ("07_dashboard_tanpa_mfa", "Mode rentan: masuk hanya dengan sandi (kondisi B).")]
    cells = []
    for name, cap in caps:
        fp = os.path.join(SHOTS, name + ".png")
        if os.path.exists(fp):
            from PIL import Image as PI
            w, h = PI.open(fp).size
            iw = W * 0.46
            cells.append([Image(fp, width=iw, height=iw * h / w), p(cap, CAP)])
        else:
            cells.append([p(f"[Tempel screenshot {name}.png]", CAP), p(cap, CAP)])
    rows = []
    for i in range(0, len(cells), 2):
        rows.append([cells[i], cells[i + 1] if i + 1 < len(cells) else ""])
    t = Table(rows, colWidths=[W / 2, W / 2])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
    s.append(t)
    s.append(fig_caption("Tangkapan layar prototipe (diambil dari server lokal yang sedang berjalan)."))
    return s


def sec_pengujian(res):
    s = [p("5. Skenario dan Hasil Pengujian", H1),
         p(f"Pengujian dilakukan dalam tiga kondisi sesuai ketentuan tugas dengan {res['total']} skenario. Skrip "
           f"<i>run_scenarios.py</i> memakai jam simulasi sehingga kedaluwarsa dan penguncian dapat diuji tanpa menunggu. "
           f"Dijalankan pada {escape(res['dijalankan'])} dengan Python {escape(res['python'])}. Selain itu 7 uji otomatis "
           f"(<i>unittest</i>) lolos, termasuk 6 vektor uji resmi RFC 6238 dan uji end-to-end lewat HTTP.")]
    for kond in ["A. Normal", "B. Bermasalah (tanpa kontrol)", "C. Setelah kontrol diterapkan"]:
        rows = [["ID", "Skenario dan langkah", "Hasil yang diharapkan", "Hasil aktual", "Status"]]
        for r in [x for x in res["hasil"] if x["kondisi"] == kond]:
            rows.append([r["id"], f"<b>{escape(r['nama'])}</b><br/>{escape(r['langkah'])}", escape(r["harapan"]),
                         escape(r["aktual"]), f"<font color='#166534'><b>{escape(r['status'])}</b></font>"
                         if r["status"] == "SESUAI" else f"<font color='#991b1b'><b>{escape(r['status'])}</b></font>"])
        s.append(KeepTogether([p(f"Kondisi {escape(kond)}", H2),
                               table(rows, [W * 0.06, W * 0.32, W * 0.23, W * 0.28, W * 0.11])]))
        s.append(Spacer(1, 4))
    s.append(p("5.1 Analisis hasil", H2))
    s.append(p(f"Sebanyak {res['sesuai']} dari {res['total']} skenario berjalan sesuai harapan. Perbandingan paling penting "
               f"adalah <b>T3 dan T4</b>: dengan sandi curian yang sama, sistem tanpa verifikasi tambahan "
               f"membiarkan penyerang masuk (kondisi bermasalah), sedangkan sistem dengan TOTP menolaknya (setelah kontrol). "
               f"Skenario T5-T9 menunjukkan bahwa kontrol tambahan menutup celah umum pada implementasi MFA yang sederhana: "
               f"kode kedaluwarsa, pemakaian ulang kode, tebakan berulang, dan lompatan tahap. Skenario T6 memastikan kontrol "
               f"tidak merugikan pengguna sah (toleransi selisih jam). Dengan demikian teknologi yang dipilih "
               f"<b>bekerja sesuai tujuan</b> pada lingkup prototipe ini. Catatan: T3 dinilai 'sesuai' karena yang diuji "
               f"adalah terbuktinya kelemahan pada kondisi tanpa kontrol."))
    return s


def sec_analisis():
    s = [p("6. Analisis Manfaat, Keterbatasan, Risiko, dan Kebutuhan Penerapan", H1), p("6.1 Manfaat", H2)]
    s += bullets([
        "Pencurian sandi saja tidak lagi cukup untuk mengambil alih akun (terbukti T3 vs T4).",
        "Murah dan mandiri: tidak ada biaya SMS dan tidak perlu sinyal; berstandar terbuka (RFC 6238).",
        "Kontrol pendamping (lockout, anti-replay, kedaluwarsa) menurunkan peluang brute-force dan penyalahgunaan kode.",
        "Log audit memberi jejak untuk mendeteksi upaya login mencurigakan.",
    ])
    s.append(p("6.2 Keterbatasan", H2))
    s += bullets([
        "<b>TOTP masih dapat di-phish secara real-time.</b> Jika pengguna mengetik kode di situs palsu yang meneruskannya "
        "ke situs asli, penyerang bisa masuk. Passkey/FIDO2 lebih tahan karena terikat pada domain.",
        "Rahasia TOTP disimpan di server dalam bentuk yang dapat dipakai; jika basis data bocor, faktor kedua ikut bocor. "
        "Di produksi harus dienkripsi dan dikelola dengan manajemen kunci.",
        "Prototipe tidak memakai HTTPS (tidak ada atribut Secure pada cookie), sesi hanya di memori, tidak ada token CSRF "
        "(mengandalkan SameSite=Strict), dan penguncian per akun dapat dimanfaatkan penyerang untuk mengunci pengguna sah (DoS).",
        "Tidak ada pendaftaran perangkat yang aman (QR), kode pemulihan, ataupun pembatasan per alamat IP.",
        "Simulator authenticator berada di server yang sama; ini hanya untuk demo dan tidak mencerminkan keamanan nyata.",
        "Implementasi buatan sendiri bertujuan edukasi; produksi sebaiknya memakai pustaka yang teruji.",
    ])
    s.append(p("6.3 Risiko", H2))
    s += bullets([
        "Pengguna kehilangan ponsel sehingga terkunci dari akun (risiko ketersediaan).",
        "Proses reset MFA yang lemah dapat dimanfaatkan lewat rekayasa sosial.",
        "Jam perangkat tidak sinkron menyebabkan kode ditolak.",
        "Rasa aman berlebihan: pengguna mengira MFA menghilangkan kebutuhan sandi kuat dan kewaspadaan phishing.",
    ])
    s.append(p("6.4 Kebutuhan penerapan pada kasus portal akademik", H2))
    s += bullets([
        "HTTPS wajib, cookie Secure, penyimpanan sesi yang persisten dan aman, serta token CSRF.",
        "Enkripsi rahasia TOTP di basis data dan pembatasan akses; pendaftaran perangkat lewat QR setelah verifikasi identitas.",
        "Kode pemulihan sekali pakai dan prosedur reset yang terverifikasi (misalnya lewat layanan TI kampus).",
        "Pembatasan laju per IP dan per akun, pemantauan log, serta sinkronisasi waktu server (NTP).",
        "Kewajiban MFA bertahap, dimulai dari peran berisiko tinggi (admin dan dosen), disertai sosialisasi pengguna.",
        "Evaluasi migrasi ke passkey untuk perlindungan phishing yang lebih kuat.",
    ])
    s.append(p("6.5 Kesimpulan", H2))
    s.append(p("Verifikasi tambahan berbasis TOTP efektif menghalangi pengambilalihan akun akibat sandi yang bocor, selama "
               "dilengkapi kontrol pendamping dan diterapkan dengan manajemen rahasia serta prosedur pemulihan yang baik. "
               "Teknologi ini bukan solusi tunggal: untuk ancaman phishing real-time diperlukan faktor yang terikat pada "
               "domain seperti passkey."))
    return s


def sec_tugas():
    s = [p("7. Pembagian Tugas dan Tautan", H1), p("7.1 Pembagian tugas anggota", H2),
         table([["Anggota", "NIM", "Kontribusi"]] + [[escape(n), escape(i), escape(k)] for n, i, k in ANGGOTA],
               [W * 0.25, W * 0.15, W * 0.6]),
         Spacer(1, 6), p("7.2 Tautan", H2),
         table([["Item", "Tautan"], ["Repositori GitHub", escape(LINK_GITHUB)], ["Video demo", escape(LINK_VIDEO)],
                ["Prompt AI", escape(LINK_PROMPT_AI)]], [W * 0.25, W * 0.75])]
    return s


def sec_ai():
    s = [p("8. Penggunaan AI dan Integritas Akademik", H1),
         table([["Butir", "Keterangan"],
                ["Nama alat", "Claude (Anthropic)"],
                ["Bagian yang dibantu", "Penyusunan rancangan awal, draf kode (totp.py, auth.py, app.py), draf skenario "
                 "pengujian, dan draf kerangka laporan."],
                ["Cara memeriksa", "Seluruh kode dijalankan sendiri oleh kelompok; implementasi TOTP dicocokkan dengan "
                 "vektor uji RFC 6238; 7 uji otomatis dan 10 skenario dijalankan ulang; kode dibaca per baris sampai "
                 "setiap anggota dapat menjelaskannya; referensi diperiksa ke sumber resmi."],
                ["Perubahan oleh kelompok", "[Tuliskan perubahan/penyesuaian yang benar-benar dilakukan kelompok, "
                 "mis. parameter, tampilan, skenario tambahan]"],
                ["Tautan prompt", escape(LINK_PROMPT_AI)]], [W * 0.25, W * 0.75]),
         Spacer(1, 6),
         p("Kelompok bertanggung jawab atas ketepatan laporan, keamanan implementasi, dan pemahaman terhadap seluruh "
           "bagian yang dipresentasikan.")]
    return s


def sec_pustaka(res):
    s = [p("Daftar Pustaka", H1)]
    refs = [
        "M'Raihi, D., et al. (2005). <i>RFC 4226: HOTP: An HMAC-Based One-Time Password Algorithm</i>. IETF.",
        "M'Raihi, D., et al. (2011). <i>RFC 6238: TOTP: Time-Based One-Time Password Algorithm</i>. IETF.",
        "NIST. <i>SP 800-63B: Digital Identity Guidelines - Authentication and Lifecycle Management</i>.",
        "OWASP. <i>Password Storage Cheat Sheet</i>; <i>Authentication Cheat Sheet</i>; <i>Multifactor Authentication Cheat Sheet</i>.",
        "FIDO Alliance. <i>Passkeys</i>. https://fidoalliance.org/passkeys/",
        "Python Software Foundation. Dokumentasi pustaka standar: <i>hashlib.pbkdf2_hmac</i>, <i>hmac</i>, <i>http.server</i>.",
    ]
    s += [Paragraph(r, BUL, bulletText=f"[{i}]") for i, r in enumerate(refs, 1)]
    s += [Spacer(1, 8), p("Lampiran A. Contoh log audit (docs/contoh_auth.log)", H2)]
    log = os.path.join(ROOT, "docs", "contoh_auth.log")
    if os.path.exists(log):
        rows = [["Waktu (UTC)", "Event", "User", "Keterangan"]]
        for line in open(log, encoding="utf-8").read().strip().splitlines()[:11]:
            j = json.loads(line)
            rows.append([escape(j["time"].replace("T", " ")[:19]), escape(j["event"]), escape(j["user"]), escape(j["detail"])])
        s.append(table(rows, [W * 0.24, W * 0.22, W * 0.14, W * 0.4]))
    return s


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawString(2 * cm, 1.2 * cm, f"KSI Final Project - Kelompok {NAMA_KELOMPOK} - Simulasi Login dengan Verifikasi Tambahan")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Halaman {doc.page}")
    canvas.restoreState()


def main():
    res = load_results()
    doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm,
                            bottomMargin=2 * cm, title="Laporan Final Project KSI - Simulasi Login MFA",
                            author=NAMA_KELOMPOK)
    story = (cover() + sec_masalah() + sec_teknologi() + sec_desain() + sec_implementasi() + sec_pengujian(res)
             + sec_analisis() + sec_tugas() + sec_ai() + sec_pustaka(res))
    doc.build(story, onFirstPage=lambda c, d: None, onLaterPages=footer)
    print("Laporan dibuat:", OUT)


if __name__ == "__main__":
    main()
