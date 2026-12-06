"""
totp.py - Implementasi HOTP (RFC 4226) dan TOTP (RFC 6238) hanya dengan pustaka standar Python.

Tujuan: pembelajaran. Dengan menulis sendiri, mahasiswa dapat menjelaskan cara kerja kode
verifikasi 6 digit yang muncul di aplikasi authenticator (Google Authenticator, dsb).
"""
import base64
import hashlib
import hmac
import secrets
import struct
import time

DIGITS = 6      # panjang kode
PERIOD = 30     # masa berlaku satu kode (detik)


def generate_secret(nbytes: int = 20) -> str:
    """Buat rahasia acak (160 bit) dalam Base32 - format yang dipakai aplikasi authenticator."""
    return base64.b32encode(secrets.token_bytes(nbytes)).decode().rstrip("=")


def _b32decode(secret_b32: str) -> bytes:
    s = secret_b32.replace(" ", "").upper()
    s += "=" * (-len(s) % 8)
    return base64.b32decode(s)


def hotp(key: bytes, counter: int, digits: int = DIGITS) -> str:
    """HOTP = Truncate(HMAC-SHA1(key, counter)) mod 10^digits  (RFC 4226)."""
    msg = struct.pack(">Q", counter)                    # counter 8 byte big-endian
    digest = hmac.new(key, msg, hashlib.sha1).digest()  # 20 byte
    offset = digest[-1] & 0x0F                          # dynamic truncation
    binary = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(binary % (10 ** digits)).zfill(digits)


def totp_at(secret_b32: str, for_time=None, period: int = PERIOD, digits: int = DIGITS) -> str:
    """TOTP = HOTP dengan counter = floor(waktu / periode)  (RFC 6238)."""
    t = time.time() if for_time is None else for_time
    return hotp(_b32decode(secret_b32), int(t // period), digits)


def seconds_remaining(for_time=None, period: int = PERIOD) -> int:
    t = time.time() if for_time is None else for_time
    return period - int(t % period)


def verify(secret_b32: str, code: str, for_time=None, window: int = 1,
           last_used_step=None, period: int = PERIOD, digits: int = DIGITS):
    """
    Periksa kode. Mengembalikan nomor 'step' yang cocok, atau None jika tidak cocok.

    window         : toleransi selisih jam (+/- jumlah langkah 30 detik).
    last_used_step : step terakhir yang pernah sukses dipakai; step <= nilai ini ditolak
                     (pencegahan replay: satu kode hanya boleh dipakai sekali).
    """
    code = (code or "").strip()
    if not (code.isdigit() and len(code) == digits):
        return None
    t = time.time() if for_time is None else for_time
    current = int(t // period)
    key = _b32decode(secret_b32)
    matched = None
    for step in range(current - window, current + window + 1):
        if last_used_step is not None and step <= last_used_step:
            continue
        # compare_digest: perbandingan waktu-konstan, cegah timing attack
        if hmac.compare_digest(hotp(key, step, digits), code):
            matched = step
    return matched


def provisioning_uri(secret_b32: str, account: str, issuer: str = "KSI-Demo") -> str:
    """URI otpauth:// yang biasanya dijadikan QR code untuk didaftarkan ke aplikasi authenticator."""
    from urllib.parse import quote
    return (f"otpauth://totp/{quote(issuer)}:{quote(account)}"
            f"?secret={secret_b32}&issuer={quote(issuer)}&algorithm=SHA1&digits={DIGITS}&period={PERIOD}")
