import crypto from "node:crypto";

export const DIGITS = 6;
export const PERIOD = 30;

export function generateBase32Secret(nbytes = 20) {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bytes = crypto.randomBytes(nbytes);
  let bits = "";
  for (const byte of bytes) bits += byte.toString(2).padStart(8, "0");

  let encoded = "";
  for (let i = 0; i < bits.length; i += 5) {
    encoded += alphabet[parseInt(bits.slice(i, i + 5).padEnd(5, "0"), 2)];
  }
  return encoded;
}

function base32Decode(secret) {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const input = String(secret).replace(/[\s=-]/g, "").toUpperCase();
  let bits = "";

  for (const char of input) {
    const value = alphabet.indexOf(char);
    if (value < 0) throw new Error("Invalid Base32 secret");
    bits += value.toString(2).padStart(5, "0");
  }

  const bytes = [];
  for (let i = 0; i + 8 <= bits.length; i += 8) {
    bytes.push(parseInt(bits.slice(i, i + 8), 2));
  }
  return Buffer.from(bytes);
}

export function hotp(key, counter, digits = DIGITS) {
  const message = Buffer.alloc(8);
  message.writeUInt32BE(Math.floor(counter / 0x100000000), 0);
  message.writeUInt32BE(counter >>> 0, 4);

  const digest = crypto.createHmac("sha1", key).update(message).digest();
  const offset = digest[digest.length - 1] & 0x0f;
  const binary = digest.readUInt32BE(offset) & 0x7fffffff;
  return String(binary % (10 ** digits)).padStart(digits, "0");
}

export function totpAt(secret, forTime = Date.now() / 1000, period = PERIOD, digits = DIGITS) {
  return hotp(base32Decode(secret), Math.floor(forTime / period), digits);
}

export function secondsRemaining(forTime = Date.now() / 1000, period = PERIOD) {
  return period - Math.floor(forTime % period);
}

export function verify(secret, code, forTime = Date.now() / 1000, options = {}) {
  const window = options.window ?? 1;
  const lastUsedStep = options.lastUsedStep ?? null;
  const period = options.period ?? PERIOD;
  const digits = options.digits ?? DIGITS;
  const value = String(code ?? "").trim();

  if (!/^\d+$/.test(value) || value.length !== digits) return null;

  const key = base32Decode(secret);
  const current = Math.floor(forTime / period);
  let matched = null;

  for (let step = current - window; step <= current + window; step += 1) {
    if (lastUsedStep !== null && step <= lastUsedStep) continue;
    if (crypto.timingSafeEqual(Buffer.from(hotp(key, step, digits)), Buffer.from(value))) {
      matched = step;
    }
  }
  return matched;
}

export function provisioningUri(secret, account, issuer = "KSI-Demo") {
  const encodedIssuer = encodeURIComponent(issuer);
  const encodedAccount = encodeURIComponent(account);
  return `otpauth://totp/${encodedIssuer}:${encodedAccount}?secret=${secret}&issuer=${encodedIssuer}&algorithm=SHA1&digits=${DIGITS}&period=${PERIOD}`;
}
