"""Uji end-to-end lewat HTTP (server lokal sementara di port acak)."""
import http.client, os, sys, tempfile, threading, unittest
from pathlib import Path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import app, totp
from auth import AuthService


def cookies_from(resp):
    out = {}
    for k, v in resp.getheaders():
        if k.lower() == "set-cookie":
            name, val = v.split(";")[0].split("=", 1)
            out[name] = val
    return out


class TestHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp())
        cls.svc = AuthService(tmp / "data", tmp / "auth.log", iterations=1000)
        cls.secret = cls.svc.create_user("mahasiswa", "Latihan#2026")
        cls.srv = app.make_server(cls.svc, 0)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def req(self, method, path, body="", cookie=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        h = {"Content-Type": "application/x-www-form-urlencoded"}
        if cookie:
            h["Cookie"] = cookie
        c.request(method, path, body, h)
        r = c.getresponse()
        return r, r.read().decode()

    def test_full_flow(self):
        r, _ = self.req("GET", "/dashboard")
        self.assertEqual((r.status, r.getheader("Location")), (303, "/login"))   # belum login -> ditolak
        r, _ = self.req("POST", "/login", "username=mahasiswa&password=Latihan%232026")
        self.assertEqual(r.getheader("Location"), "/verify")
        pend = cookies_from(r)["pending"]
        self.assertIn("HttpOnly", r.getheader("Set-Cookie"))
        r, _ = self.req("GET", "/dashboard", cookie=f"pending={pend}")            # token tahap-1 bukan sesi
        self.assertEqual(r.getheader("Location"), "/login")
        r, _ = self.req("POST", "/verify", "code=000000", cookie=f"pending={pend}")
        self.assertEqual(r.status, 401)
        code = totp.totp_at(self.secret)
        r, _ = self.req("POST", "/verify", f"code={code}", cookie=f"pending={pend}")
        self.assertEqual(r.getheader("Location"), "/dashboard")
        sess = [v for k, v in r.getheaders() if k.lower() == "set-cookie" and v.startswith("session=")][0]
        sess = sess.split(";")[0]
        r, body = self.req("GET", "/dashboard", cookie=sess)
        self.assertEqual(r.status, 200)
        self.assertIn("Login berhasil", body)

    def test_wrong_password_and_headers(self):
        r, body = self.req("POST", "/login", "username=mahasiswa&password=salah")
        self.assertEqual(r.status, 401)
        self.assertIn("Username atau kata sandi salah", body)
        self.assertEqual(r.getheader("X-Frame-Options"), "DENY")
        self.assertIn("default-src 'none'", r.getheader("Content-Security-Policy"))

    def test_xss_escaped(self):
        _, body = self.req("POST", "/login", "username=%3Cscript%3Ealert(1)%3C%2Fscript%3E&password=x")
        self.assertNotIn("<script>alert(1)", body)


if __name__ == "__main__":
    unittest.main()
