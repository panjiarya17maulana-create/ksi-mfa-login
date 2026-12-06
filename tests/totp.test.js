import test from "node:test";
import assert from "node:assert/strict";
import { generateBase32Secret, hotp, totpAt, verify } from "../totp.js";

test("HOTP RFC 4226/RFC 6238 vectors", () => {
  const key = Buffer.from("12345678901234567890");
  assert.equal(hotp(key, Math.floor(59 / 30), 8), "94287082");
  assert.equal(hotp(key, Math.floor(1111111109 / 30), 8), "07081804");
});

test("secret format and replay protection", () => {
  const secret = generateBase32Secret();
  assert.match(secret, /^[A-Z2-7]+$/);
  assert.equal(secret.length, 32);
  const now = 1700000000;
  const code = totpAt(secret, now);
  const step = verify(secret, code, now);
  assert.equal(step, Math.floor(now / 30));
  assert.equal(verify(secret, code, now, { lastUsedStep: step }), null);
  assert.notEqual(verify(secret, code, now - 30), null);
});

test("reject bad format", () => {
  const secret = generateBase32Secret();
  for (const bad of ["", "abc123", "12345", "1234567", null]) {
    assert.equal(verify(secret, bad, 1700000000), null);
  }
});
