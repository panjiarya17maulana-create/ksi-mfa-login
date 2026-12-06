#!/usr/bin/env python3
"""
run_scenarios.py - Skenario pengujian sistem (3 kondisi: normal, bermasalah, setelah kontrol).
Menggunakan jam palsu (fake clock) agar kedaluwarsa/penguncian dapat diuji tanpa menunggu.
Hasil dicetak ke layar dan disimpan ke results/hasil_pengujian.json (dipakai oleh laporan PDF).

Jalankan:  python run_scenarios.py
"""
import json
import platform
import tempfile
import time
from pathlib import Path

import totp
from auth import AuthService

T0 = 1_700_000_000.0
USER, PWD = "mahasiswa", "Latihan#2026"
ATTACKER_IP, USER_IP = "10.0.0.66", "127.0.0.1"


class Clock:
    def __init__(self, t=T0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, s):
        self.t += s


def fresh(mfa=True):
    tmp = Path(tempfile.mkdtemp(prefix="ksi_"))
    clk = Clock()
    svc = AuthService(tmp / "data", tmp / "logs" / "auth.log", mfa_enabled=mfa, clock=clk, iterations=1000)
    secret = svc.create_user(USER, PWD)
    return svc, clk, secret, tmp


def wrong_code(secret, now):
    valid = {totp.totp_at(secret, now + d * 30) for d in range(-3, 4)}
    return next(c for c in ("123456", "654321", "111111", "222222") if c not in valid)


SCENARIOS = []


def scenario(sid, kondisi, nama, langkah, harapan):
    def deco(fn):
        SCENARIOS.append(dict(id=sid, kondisi=kondisi, nama=nama, langkah=langkah, harapan=harapan, fn=fn))
        return fn
    return deco


A, B, C = "A. Normal", "B. Bermasalah (tanpa kontrol)", "C. Setelah kontrol diterapkan"


@scenario("T1", A, "Login sah dengan sandi + kode benar",
          "Masukkan sandi benar, lalu kode TOTP yang sedang berlaku.",
          "Tahap 1 meminta kode; tahap 2 berhasil dan sesi terbentuk.")
def t1():
    svc, clk, sec, _ = fresh()
    r1 = svc.login_password(USER, PWD, USER_IP)
    r2 = svc.verify_otp(r1.token, totp.totp_at(sec, clk()), USER_IP)
    sess = svc.get_session(r2.token)
    return (r1.code == "NEED_MFA" and r2.code == "OK" and sess == USER,
            f"Tahap 1 = {r1.code}; tahap 2 = {r2.code}; sesi milik '{sess}'.")


@scenario("T2", A, "Sandi salah & user tidak dikenal",
          "Login dengan sandi salah, lalu dengan username yang tidak ada.",
          "Ditolak; pesan error identik sehingga username tidak bisa ditebak (anti enumeration).")
def t2():
    svc, *_ = fresh()
    a = svc.login_password(USER, "salah-sandi", USER_IP)
    b = svc.login_password("tidak_ada", "apa-saja", USER_IP)
    return (a.code == b.code == "BAD_CREDENTIALS" and a.message == b.message and a.token is None,
            f"Keduanya {a.code}, pesan sama: \"{a.message}\"")


@scenario("T3", B, "Sandi dicuri, sistem TANPA verifikasi tambahan",
          "Jalankan sistem tanpa MFA. Penyerang memakai sandi curian dari IP lain.",
          "Penyerang langsung masuk -> membuktikan sandi saja tidak cukup (masalah).")
def t3():
    svc, *_ = fresh(mfa=False)
    r = svc.login_password(USER, PWD, ATTACKER_IP)
    sess = svc.get_session(r.token)
    return (r.code == "OK" and sess == USER,
            f"Hasil = {r.code}; penyerang mendapat sesi milik '{sess}' hanya dengan sandi. Kelemahan terbukti.")


@scenario("T4", C, "Sandi dicuri, MFA aktif, kode salah",
          "Penyerang tahu sandi tetapi menebak kode 6 digit.",
          "Ditolak (BAD_OTP), tidak ada sesi.")
def t4():
    svc, clk, sec, _ = fresh()
    r1 = svc.login_password(USER, PWD, ATTACKER_IP)
    r2 = svc.verify_otp(r1.token, wrong_code(sec, clk()), ATTACKER_IP)
    return (r2.code == "BAD_OTP" and svc.get_session(r2.token) is None,
            f"Tahap 1 = {r1.code}; tahap 2 = {r2.code}; sesi = tidak ada.")


@scenario("T5", C, "Kode kedaluwarsa",
          "Ambil kode, tunggu 120 detik (jam simulasi), lalu kirim kode lama.",
          "Ditolak karena di luar jendela toleransi.")
def t5():
    svc, clk, sec, _ = fresh()
    old = totp.totp_at(sec, clk())
    clk.advance(120)
    r1 = svc.login_password(USER, PWD, USER_IP)
    r2 = svc.verify_otp(r1.token, old, USER_IP)
    return (r2.code == "BAD_OTP", f"Kode berumur 120 detik -> {r2.code}.")


@scenario("T6", C, "Toleransi selisih jam (+/-30 detik)",
          "Kirim kode dari satu periode (30 detik) sebelumnya.",
          "Diterima, agar pengguna sah tidak gagal karena jam ponsel sedikit berbeda.")
def t6():
    svc, clk, sec, _ = fresh()
    prev = totp.totp_at(sec, clk() - 30)
    r1 = svc.login_password(USER, PWD, USER_IP)
    r2 = svc.verify_otp(r1.token, prev, USER_IP)
    return (r2.code == "OK", f"Kode periode sebelumnya -> {r2.code}.")


@scenario("T7", C, "Replay: kode yang sama dipakai dua kali",
          "Login sukses dengan kode X, logout, lalu penyerang memakai kode X lagi.",
          "Pemakaian kedua ditolak (REPLAY).")
def t7():
    svc, clk, sec, _ = fresh()
    code = totp.totp_at(sec, clk())
    r1 = svc.login_password(USER, PWD, USER_IP)
    r2 = svc.verify_otp(r1.token, code, USER_IP)
    svc.logout(r2.token, USER_IP)
    r3 = svc.login_password(USER, PWD, ATTACKER_IP)
    r4 = svc.verify_otp(r3.token, code, ATTACKER_IP)
    return (r2.code == "OK" and r4.code == "REPLAY",
            f"Pemakaian pertama = {r2.code}; pemakaian kedua kode yang sama = {r4.code}.")


@scenario("T8", C, "Brute-force kode -> akun dikunci",
          "Kirim 5 kode salah beruntun, lalu coba login dengan sandi benar, lalu tunggu 61 detik.",
          "Akun terkunci setelah kegagalan ke-5; tetap terkunci walau sandi benar; pulih setelah masa kunci.")
def t8():
    svc, clk, sec, _ = fresh()
    r1 = svc.login_password(USER, PWD, ATTACKER_IP)
    last = None
    for _ in range(5):
        last = svc.verify_otp(r1.token, wrong_code(sec, clk()), ATTACKER_IP)
    during = svc.login_password(USER, PWD, ATTACKER_IP)
    clk.advance(61)
    r2 = svc.login_password(USER, PWD, USER_IP)
    r3 = svc.verify_otp(r2.token, totp.totp_at(sec, clk()), USER_IP)
    ok = last.code == "LOCKED" and during.code == "LOCKED" and r3.code == "OK"
    return (ok, f"Percobaan ke-5 = {last.code}; login saat dikunci = {during.code}; "
                f"setelah 61 detik login sah = {r3.code}.")


@scenario("T9", C, "Melewati tahap 2 (bypass)",
          "Gunakan token tahap-1 (setelah sandi benar) sebagai token sesi untuk membuka dashboard.",
          "Ditolak: token tahap-1 tidak dikenali sebagai sesi.")
def t9():
    svc, clk, sec, _ = fresh()
    r1 = svc.login_password(USER, PWD, ATTACKER_IP)
    s = svc.get_session(r1.token)
    return (r1.code == "NEED_MFA" and s is None,
            f"Token tahap-1 dipakai sebagai sesi -> {'ditolak (None)' if s is None else 'DITERIMA'}.")


@scenario("T10", C, "Penyimpanan data & log aman",
          "Periksa isi users.json dan auth.log setelah satu login sukses.",
          "Sandi tidak tersimpan sebagai teks asli (hanya hash+salt); log tidak berisi sandi/kode OTP.")
def t10():
    svc, clk, sec, tmp = fresh()
    code = totp.totp_at(sec, clk())
    r1 = svc.login_password(USER, PWD, USER_IP)
    svc.verify_otp(r1.token, code, USER_IP)
    users_txt = (tmp / "data" / "users.json").read_text()
    log_txt = (tmp / "logs" / "auth.log").read_text()
    ok = PWD not in users_txt and '"hash"' in users_txt and PWD not in log_txt and code not in log_txt
    return (ok, "users.json hanya berisi salt+hash PBKDF2; auth.log tidak memuat sandi maupun kode OTP.")


def main():
    results, passed = [], 0
    print(f"{'ID':<4} {'Kondisi':<32} {'Skenario':<46} Status")
    print("-" * 96)
    for s in SCENARIOS:
        ok, actual = s["fn"]()
        passed += ok
        results.append({k: s[k] for k in ("id", "kondisi", "nama", "langkah", "harapan")}
                       | {"aktual": actual, "status": "SESUAI" if ok else "TIDAK SESUAI"})
        print(f"{s['id']:<4} {s['kondisi']:<32} {s['nama']:<46} {'SESUAI' if ok else 'TIDAK SESUAI'}")
        print(f"     -> {actual}")
    print("-" * 96)
    print(f"Ringkasan: {passed}/{len(SCENARIOS)} skenario sesuai harapan.")
    out = {"dijalankan": time.strftime("%Y-%m-%d %H:%M:%S"), "python": platform.python_version(),
           "total": len(SCENARIOS), "sesuai": passed, "hasil": results}
    Path("results").mkdir(exist_ok=True)
    Path("results/hasil_pengujian.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Disimpan: results/hasil_pengujian.json")
    return 0 if passed == len(SCENARIOS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
