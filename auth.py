"""
auth.py - Logika autentikasi dua langkah (sandi + kode TOTP).

Kontrol keamanan yang diterapkan:
  1. Sandi disimpan sebagai hash PBKDF2-HMAC-SHA256 + salt acak (bukan teks asli).
  2. Verifikasi tambahan TOTP setelah sandi benar (faktor "apa yang dimiliki").
  3. Pesan error generik (tidak membocorkan apakah username ada).
  4. Pembatasan percobaan: 5 kegagalan -> akun dikunci sementara (anti brute-force).
  5. Kode TOTP sekali pakai (anti replay) dan kedaluwarsa (jendela +/-30 detik).
  6. Token tahap-1 ("pending") TIDAK bisa dipakai sebagai sesi login.
  7. Audit log kejadian autentikasi - tanpa mencatat sandi maupun kode OTP.

Semua data adalah data latihan (sintetis).
"""
import hashlib
import hmac
import json
import math
import secrets
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import totp

PBKDF2_ITER = 600_000          # rekomendasi OWASP untuk PBKDF2-HMAC-SHA256
DEMO_USER = "mahasiswa"
DEMO_PASSWORD = "Latihan#2026"  # sandi buatan untuk latihan, BUKAN sandi sungguhan


@dataclass
class Result:
    ok: bool
    code: str                    # OK, NEED_MFA, BAD_CREDENTIALS, BAD_OTP, REPLAY, EXPIRED, LOCKED
    message: str
    token: Optional[str] = None


def hash_password(password: str, salt: bytes = None, iterations: int = PBKDF2_ITER) -> dict:
    salt = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return {"salt": salt.hex(), "hash": dk.hex(), "iterations": iterations}


def check_password(password: str, rec: dict) -> bool:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(rec["salt"]), rec["iterations"])
    return hmac.compare_digest(dk, bytes.fromhex(rec["hash"]))


class AuthService:
    def __init__(self, data_dir="data", log_path="logs/auth.log", mfa_enabled=True,
                 clock=time.time, iterations=PBKDF2_ITER, max_failures=5,
                 lock_seconds=60, pending_ttl=300, session_ttl=900):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.users_file = self.data_dir / "users.json"
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.mfa_enabled = mfa_enabled
        self.clock = clock
        self.iterations = iterations
        self.max_failures = max_failures
        self.lock_seconds = lock_seconds
        self.pending_ttl = pending_ttl
        self.session_ttl = session_ttl
        self._lock = threading.Lock()
        self.users = json.loads(self.users_file.read_text()) if self.users_file.exists() else {}
        self.failures = {}   # username -> {"count": int, "locked_until": float}
        self.pending = {}    # token tahap-1 -> {"username", "expires"}
        self.sessions = {}   # token sesi    -> {"username", "expires"}
        self._dummy = hash_password("dummy", iterations=iterations)

    # ---------- pengelolaan pengguna ----------
    def create_user(self, username: str, password: str, secret: str = None) -> str:
        secret = secret or totp.generate_secret()
        self.users[username.lower()] = {
            "password": hash_password(password, iterations=self.iterations),
            "totp_secret": secret,
            "last_step": None,
        }
        self._save()
        return secret

    def ensure_demo_user(self):
        if DEMO_USER not in self.users:
            self.create_user(DEMO_USER, DEMO_PASSWORD)

    def _save(self):
        self.users_file.write_text(json.dumps(self.users, indent=2))

    # ---------- util ----------
    def _log(self, event: str, username: str = "-", ip: str = "-", detail: str = ""):
        ts = datetime.fromtimestamp(self.clock(), timezone.utc).isoformat(timespec="seconds")
        line = json.dumps({"time": ts, "event": event, "user": username, "ip": ip, "detail": detail})
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def _locked_remaining(self, uname: str) -> int:
        rec = self.failures.get(uname)
        if not rec:
            return 0
        left = rec["locked_until"] - self.clock()
        return math.ceil(left) if left > 0 else 0

    def _register_failure(self, uname: str, ip: str, why: str):
        rec = self.failures.setdefault(uname, {"count": 0, "locked_until": 0})
        rec["count"] += 1
        self._log(why, uname, ip, f"gagal ke-{rec['count']}")
        if rec["count"] >= self.max_failures:
            rec["count"] = 0
            rec["locked_until"] = self.clock() + self.lock_seconds
            # batalkan semua sesi tahap-1 milik akun ini -> penyerang harus mulai dari awal
            for t in [t for t, p in self.pending.items() if p["username"] == uname]:
                del self.pending[t]
            self._log("ACCOUNT_LOCKED", uname, ip, f"dikunci {self.lock_seconds} detik")

    def _new_session(self, uname: str) -> str:
        token = secrets.token_urlsafe(32)   # token BARU setelah login (mencegah session fixation)
        self.sessions[token] = {"username": uname, "expires": self.clock() + self.session_ttl}
        return token

    # ---------- langkah 1: sandi ----------
    def login_password(self, username: str, password: str, ip: str = "-") -> Result:
        with self._lock:
            uname = (username or "").strip().lower()[:64]
            left = self._locked_remaining(uname)
            if left:
                self._log("LOGIN_BLOCKED", uname, ip, "akun terkunci")
                return Result(False, "LOCKED", f"Akun dikunci sementara. Coba lagi dalam {left} detik.")
            rec = self.users.get(uname)
            # tetap menghitung hash walau user tidak ada -> waktu respons mirip (anti user-enumeration)
            valid = check_password(password or "", rec["password"] if rec else self._dummy) and rec is not None
            if not valid:
                self._register_failure(uname, ip, "LOGIN_FAIL")
                left = self._locked_remaining(uname)
                if left:
                    return Result(False, "LOCKED", f"Terlalu banyak percobaan. Akun dikunci {left} detik.")
                return Result(False, "BAD_CREDENTIALS", "Username atau kata sandi salah.")
            if not self.mfa_enabled:
                self._log("LOGIN_SUCCESS", uname, ip, "tanpa verifikasi tambahan (MFA nonaktif)")
                return Result(True, "OK", "Login berhasil.", self._new_session(uname))
            token = secrets.token_urlsafe(32)
            self.pending[token] = {"username": uname, "expires": self.clock() + self.pending_ttl}
            self._log("PASSWORD_OK", uname, ip, "menunggu kode verifikasi")
            return Result(True, "NEED_MFA", "Sandi benar. Masukkan kode verifikasi.", token)

    # ---------- langkah 2: kode TOTP ----------
    def verify_otp(self, pending_token: str, code: str, ip: str = "-") -> Result:
        with self._lock:
            now = self.clock()
            p = self.pending.get(pending_token or "")
            if not p or p["expires"] < now:
                self.pending.pop(pending_token or "", None)
                self._log("OTP_SESSION_INVALID", "-", ip, "token tahap-1 tidak valid/kedaluwarsa")
                return Result(False, "EXPIRED", "Sesi verifikasi tidak valid atau kedaluwarsa. Silakan login ulang.")
            uname = p["username"]
            left = self._locked_remaining(uname)
            if left:
                return Result(False, "LOCKED", f"Akun dikunci sementara. Coba lagi dalam {left} detik.")
            rec = self.users[uname]
            step = totp.verify(rec["totp_secret"], code, now, last_used_step=rec.get("last_step"))
            if step is None:
                replay = totp.verify(rec["totp_secret"], code, now) is not None
                self._register_failure(uname, ip, "OTP_REPLAY" if replay else "OTP_FAIL")
                left = self._locked_remaining(uname)
                if left:
                    return Result(False, "LOCKED", f"Terlalu banyak percobaan. Akun dikunci {left} detik.")
                if replay:
                    return Result(False, "REPLAY", "Kode ini sudah pernah dipakai. Tunggu kode berikutnya.")
                return Result(False, "BAD_OTP", "Kode verifikasi salah atau kedaluwarsa.")
            rec["last_step"] = step              # tandai kode terpakai (anti replay)
            self._save()
            del self.pending[pending_token]
            self.failures.pop(uname, None)
            self._log("LOGIN_SUCCESS", uname, ip, "sandi + kode verifikasi valid")
            return Result(True, "OK", "Login berhasil.", self._new_session(uname))

    # ---------- sesi ----------
    def get_session(self, token) -> Optional[str]:
        s = self.sessions.get(token or "")
        if not s:
            return None
        if s["expires"] < self.clock():
            del self.sessions[token]
            return None
        return s["username"]

    def logout(self, token, ip: str = "-"):
        s = self.sessions.pop(token or "", None)
        if s:
            self._log("LOGOUT", s["username"], ip)

    # ---------- khusus simulasi authenticator (demo) ----------
    def authenticator_view(self, username: str):
        rec = self.users.get(username)
        if not rec:
            return None
        now = self.clock()
        return {
            "code": totp.totp_at(rec["totp_secret"], now),
            "remaining": totp.seconds_remaining(now),
            "secret": rec["totp_secret"],
            "uri": totp.provisioning_uri(rec["totp_secret"], username),
        }
