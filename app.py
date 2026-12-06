#!/usr/bin/env python3
"""
app.py - Server web LOKAL untuk simulasi login dengan verifikasi tambahan (TOTP).

Jalankan:   python app.py            (MFA aktif)
            python app.py --no-mfa   (mode rentan, hanya untuk pengujian "kondisi bermasalah")
Buka:       http://127.0.0.1:8000

Hanya memakai pustaka standar Python. Server hanya mengikat 127.0.0.1 (tidak bisa diakses dari luar).
"""
import argparse
import html
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import totp
from auth import AuthService, DEMO_USER, DEMO_PASSWORD

CSS = """
body{font-family:Arial,Helvetica,sans-serif;background:#eef2f7;margin:0;padding:30px 12px;color:#1f2937}
.card{max-width:400px;margin:0 auto;background:#fff;border:1px solid #d5dbe5;border-radius:10px;padding:26px}
h1{font-size:21px;margin:0 0 4px 0}
p.sub{color:#556;font-size:14px;margin:0 0 16px 0}
label{display:block;font-size:14px;margin:12px 0 4px 0;font-weight:bold}
input[type=text],input[type=password]{width:100%;box-sizing:border-box;padding:10px;border:1px solid #b8c0cc;border-radius:6px;font-size:16px}
input.otp{letter-spacing:8px;text-align:center;font-size:24px}
button{margin-top:18px;width:100%;padding:11px;background:#1d4ed8;color:#fff;border:0;border-radius:6px;font-size:16px;cursor:pointer}
button.sec{background:#6b7280}
.badge{display:block;text-align:center;font-size:12px;padding:5px;border-radius:5px;margin-bottom:14px;font-weight:bold}
.on{background:#dcfce7;color:#166534}.off{background:#fee2e2;color:#991b1b}
.err{background:#fee2e2;color:#991b1b;padding:9px;border-radius:6px;font-size:14px;margin-top:12px}
.ok{background:#dcfce7;color:#166534;padding:9px;border-radius:6px;font-size:14px;margin-top:12px}
.code{font-size:40px;letter-spacing:6px;text-align:center;font-family:Courier New,monospace;background:#f1f5f9;padding:14px;border-radius:8px;margin:10px 0}
.mono{font-family:Courier New,monospace;font-size:12px;word-break:break-all;background:#f1f5f9;padding:8px;border-radius:6px}
.small{font-size:12px;color:#667;margin-top:14px}
footer{text-align:center;font-size:12px;color:#778;margin-top:16px}
"""


def page(title, body, mfa):
    badge = ('<span class="badge on">MODE: VERIFIKASI TAMBAHAN (MFA) AKTIF</span>' if mfa
             else '<span class="badge off">MODE RENTAN: MFA NONAKTIF (hanya untuk pengujian)</span>')
    return (f'<!doctype html><html lang="id"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>'
            f'<style>{CSS}</style></head><body><div class="card">{badge}{body}</div>'
            f'<footer>Prototipe pembelajaran KSI - data sintetis, bukan untuk produksi.</footer></body></html>')


def login_form(error="", username=""):
    err = f'<div class="err">{html.escape(error)}</div>' if error else ""
    return f"""<h1>Masuk Portal Akademik</h1><p class="sub">Langkah 1 dari 2: kata sandi</p>
<form method="post" action="/login" autocomplete="off">
<label for="u">Username</label><input type="text" id="u" name="username" value="{html.escape(username)}" maxlength="64">
<label for="p">Kata sandi</label><input type="password" id="p" name="password" maxlength="128">
<button type="submit">Lanjut</button></form>{err}
<p class="small">Akun latihan: <b>{DEMO_USER}</b> / <b>{html.escape(DEMO_PASSWORD)}</b></p>"""


def verify_form(error=""):
    err = f'<div class="err">{html.escape(error)}</div>' if error else ""
    return f"""<h1>Verifikasi Tambahan</h1><p class="sub">Langkah 2 dari 2: masukkan kode 6 digit dari aplikasi authenticator.</p>
<form method="post" action="/verify" autocomplete="off">
<label for="c">Kode verifikasi</label>
<input type="text" id="c" name="code" class="otp" inputmode="numeric" maxlength="6" autocomplete="one-time-code">
<button type="submit">Verifikasi</button></form>{err}
<form method="get" action="/login"><button class="sec" type="submit">Batal</button></form>
<p class="small">Buka <b>/authenticator</b> (khusus demo) untuk melihat kode.</p>"""


def dashboard(user, mfa):
    note = ("Anda masuk dengan <b>dua faktor</b>: sandi + kode verifikasi." if mfa
            else "Anda masuk hanya dengan <b>sandi</b> (MFA nonaktif).")
    return f"""<h1>Selamat datang, {html.escape(user)}</h1><p class="sub">Dashboard (simulasi)</p>
<div class="ok">Login berhasil. {note}</div>
<form method="post" action="/logout"><button type="submit">Keluar</button></form>"""


class Handler(BaseHTTPRequestHandler):
    server_version = "KSIDemo/1.0"
    svc: AuthService = None

    # --- util ---
    def _cookie(self, name):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        return c[name].value if name in c else None

    def _ip(self):
        return self.client_address[0]

    def _headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")

    def _html(self, status, body, set_cookies=()):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        for ck in set_cookies:
            self.send_header("Set-Cookie", ck)
        self._headers()
        self.end_headers()
        self.wfile.write(data)

    def _redirect(self, location, set_cookies=()):
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        for ck in set_cookies:
            self.send_header("Set-Cookie", ck)
        self._headers()
        self.end_headers()

    @staticmethod
    def _set(name, value, max_age):
        # HttpOnly: tidak terbaca JavaScript. SameSite=Strict: tidak ikut terkirim dari situs lain.
        # (Di produksi wajib ditambah "Secure" dan HTTPS.)
        return f"{name}={value}; HttpOnly; SameSite=Strict; Path=/; Max-Age={max_age}"

    def _form(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if n > 4096:
            return None
        raw = self.rfile.read(n).decode("utf-8", "replace")
        return {k: v[0] for k, v in parse_qs(raw, keep_blank_values=True).items()}

    def log_message(self, fmt, *args):
        print(f"[HTTP] {self.client_address[0]} {fmt % args}")

    # --- routes ---
    def do_GET(self):
        svc, mfa = self.svc, self.svc.mfa_enabled
        url = urlparse(self.path)
        if url.path == "/":
            return self._redirect("/dashboard" if svc.get_session(self._cookie("session")) else "/login")
        if url.path == "/login":
            return self._html(200, page("Login", login_form(), mfa))
        if url.path == "/verify":
            if not mfa or not svc.pending.get(self._cookie("pending") or ""):
                return self._redirect("/login")
            return self._html(200, page("Verifikasi", verify_form(), mfa))
        if url.path == "/dashboard":
            user = svc.get_session(self._cookie("session"))
            if not user:
                return self._redirect("/login")
            return self._html(200, page("Dashboard", dashboard(user, mfa), mfa))
        if url.path == "/authenticator":
            if self.client_address[0] not in ("127.0.0.1", "::1"):
                return self._html(403, page("Ditolak", "<h1>Ditolak</h1>", mfa))
            v = svc.authenticator_view(DEMO_USER)
            body = (f'<h1>Simulator Authenticator</h1><p class="sub">Khusus demo: pada sistem nyata kode ini muncul di '
                    f'<b>ponsel</b> pengguna, bukan di server.</p>'
                    f'<div class="code">{v["code"][:3]} {v["code"][3:]}</div>'
                    f'<p class="sub">Berganti dalam <b>{v["remaining"]}</b> detik (halaman menyegarkan otomatis).</p>'
                    f'<label>Rahasia Base32 (untuk Google Authenticator, "masukkan kunci setelan")</label>'
                    f'<div class="mono">{html.escape(v["secret"])}</div>'
                    f'<label>URI otpauth</label><div class="mono">{html.escape(v["uri"])}</div>')
            doc = page("Authenticator", body, mfa).replace(
                "<head>", f'<head><meta http-equiv="refresh" content="{v["remaining"] + 1}">')
            return self._html(200, doc)
        return self._html(404, page("404", "<h1>Tidak ditemukan</h1>", mfa))

    def do_POST(self):
        svc, mfa = self.svc, self.svc.mfa_enabled
        path = urlparse(self.path).path
        form = self._form()
        if form is None:
            return self._html(413, page("Terlalu besar", "<h1>Permintaan terlalu besar</h1>", mfa))
        if path == "/login":
            r = svc.login_password(form.get("username", ""), form.get("password", ""), self._ip())
            if r.code == "NEED_MFA":
                return self._redirect("/verify", [self._set("pending", r.token, svc.pending_ttl)])
            if r.code == "OK":
                return self._redirect("/dashboard", [self._set("session", r.token, svc.session_ttl)])
            status = 429 if r.code == "LOCKED" else 401
            return self._html(status, page("Login", login_form(r.message, form.get("username", "")), mfa))
        if path == "/verify":
            r = svc.verify_otp(self._cookie("pending"), form.get("code", ""), self._ip())
            if r.code == "OK":
                return self._redirect("/dashboard", [self._set("session", r.token, svc.session_ttl),
                                                     self._set("pending", "", 0)])
            if r.code in ("EXPIRED", "LOCKED"):
                return self._html(429 if r.code == "LOCKED" else 401,
                                  page("Login", login_form(r.message), mfa), [self._set("pending", "", 0)])
            return self._html(401, page("Verifikasi", verify_form(r.message), mfa))
        if path == "/logout":
            svc.logout(self._cookie("session"), self._ip())
            return self._redirect("/login", [self._set("session", "", 0)])
        return self._html(404, page("404", "<h1>Tidak ditemukan</h1>", mfa))


def make_server(svc: AuthService, port: int = 8000) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"svc": svc})
    return ThreadingHTTPServer(("127.0.0.1", port), handler)


def main():
    ap = argparse.ArgumentParser(description="Simulasi login dengan verifikasi tambahan (TOTP)")
    ap.add_argument("--no-mfa", action="store_true", help="matikan verifikasi tambahan (mode rentan, untuk pengujian)")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    svc = AuthService("data", "logs/auth.log", mfa_enabled=not args.no_mfa)
    svc.ensure_demo_user()
    srv = make_server(svc, args.port)
    print("=" * 60)
    print(f" Server berjalan: http://127.0.0.1:{args.port}   (Ctrl+C untuk berhenti)")
    print(f" Mode MFA       : {'AKTIF' if svc.mfa_enabled else 'NONAKTIF (rentan)'}")
    print(f" Akun latihan   : {DEMO_USER} / {DEMO_PASSWORD}")
    print(f" Simulator kode : http://127.0.0.1:{args.port}/authenticator")
    print(" Log audit      : logs/auth.log")
    print("=" * 60)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")


if __name__ == "__main__":
    main()
