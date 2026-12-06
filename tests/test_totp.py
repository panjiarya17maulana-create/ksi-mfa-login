"""Uji unit TOTP. Jalankan: python -m unittest discover tests -v"""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import totp

RFC_KEY = b"12345678901234567890"   # kunci uji pada RFC 6238 (SHA-1)


class TestTOTP(unittest.TestCase):
    def test_rfc6238_vectors(self):
        vectors = {59: "94287082", 1111111109: "07081804", 1111111111: "14050471",
                   1234567890: "89005924", 2000000000: "69279037", 20000000000: "65353130"}
        for t, expected in vectors.items():
            self.assertEqual(totp.hotp(RFC_KEY, t // 30, 8), expected)

    def test_secret_format(self):
        s = totp.generate_secret()
        self.assertEqual(len(s), 32)          # 160 bit -> 32 karakter Base32
        self.assertNotEqual(s, totp.generate_secret())

    def test_verify_window_and_replay(self):
        s, now = totp.generate_secret(), 1_700_000_000
        code = totp.totp_at(s, now)
        step = totp.verify(s, code, now)
        self.assertEqual(step, now // 30)
        self.assertIsNone(totp.verify(s, code, now, last_used_step=step))      # replay ditolak
        self.assertIsNotNone(totp.verify(s, code, now + 30))                   # toleransi +1 langkah
        self.assertIsNone(totp.verify(s, code, now + 120))                     # kedaluwarsa

    def test_rejects_bad_format(self):
        s = totp.generate_secret()
        for bad in ["", "abc123", "12345", "1234567", None]:
            self.assertIsNone(totp.verify(s, bad, 1_700_000_000))


if __name__ == "__main__":
    unittest.main()
