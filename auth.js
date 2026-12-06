import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import * as totp from "./totp.js";

export const DEMO_USER = "mahasiswa";
export const DEMO_PASSWORD = "Latihan#2026";
export const PBKDF2_ITER = 600000;

export function hashPassword(password, salt = crypto.randomBytes(16), iterations = PBKDF2_ITER) {
  const saltBuffer = Buffer.isBuffer(salt) ? salt : Buffer.from(salt, "hex");
  const derived = crypto.pbkdf2Sync(password, saltBuffer, iterations, 32, "sha256");
  return { salt: saltBuffer.toString("hex"), hash: derived.toString("hex"), iterations };
}

export function checkPassword(password, record) {
  const salt = Buffer.from(record.salt, "hex");
  const derived = crypto.pbkdf2Sync(password, salt, record.iterations, 32, "sha256");
  const actual = Buffer.from(record.hash, "hex");
  return actual.length === derived.length && crypto.timingSafeEqual(actual, derived);
}

export class AuthService {
  constructor(dataDir = "data", logPath = "logs/auth.log", options = {}) {
    this.dataDir = dataDir;
    this.usersFile = path.join(dataDir, "users.json");
    this.logPath = logPath;
    this.mfaEnabled = options.mfaEnabled ?? true;
    this.clock = options.clock ?? (() => Date.now() / 1000);
    this.iterations = options.iterations ?? PBKDF2_ITER;
    this.maxFailures = options.maxFailures ?? 5;
    this.lockSeconds = options.lockSeconds ?? 60;
    this.pendingTtl = options.pendingTtl ?? 300;
    this.sessionTtl = options.sessionTtl ?? 900;

    fs.mkdirSync(this.dataDir, { recursive: true });
    fs.mkdirSync(path.dirname(this.logPath), { recursive: true });
    this.users = fs.existsSync(this.usersFile)
      ? JSON.parse(fs.readFileSync(this.usersFile, "utf8"))
      : {};
    this.failures = new Map();
    this.pending = new Map();
    this.sessions = new Map();
    this.dummy = hashPassword("dummy", undefined, this.iterations);
  }

  createUser(username, password, secret = totp.generateBase32Secret()) {
    const key = username.toLowerCase();
    this.users[key] = {
      password: hashPassword(password, undefined, this.iterations),
      totp_secret: secret,
      last_step: null,
    };
    this.save();
    return secret;
  }

  ensureDemoUser() {
    if (!Object.hasOwn(this.users, DEMO_USER)) this.createUser(DEMO_USER, DEMO_PASSWORD);
  }

  save() {
    fs.writeFileSync(this.usersFile, JSON.stringify(this.users, null, 2), "utf8");
  }

  log(event, username = "-", ip = "-", detail = "") {
    const ts = new Date(this.clock() * 1000).toISOString();
    fs.appendFileSync(this.logPath, `${JSON.stringify({ time: ts, event, user: username, ip, detail })}\n`);
  }

  lockedRemaining(username) {
    const record = this.failures.get(username);
    if (!record) return 0;
    const left = record.lockedUntil - this.clock();
    return left > 0 ? Math.ceil(left) : 0;
  }

  registerFailure(username, ip, reason) {
    const record = this.failures.get(username) ?? { count: 0, lockedUntil: 0 };
    record.count += 1;
    this.log(reason, username, ip, `gagal ke-${record.count}`);
    if (record.count >= this.maxFailures) {
      record.count = 0;
      record.lockedUntil = this.clock() + this.lockSeconds;
      for (const [token, pending] of this.pending) {
        if (pending.username === username) this.pending.delete(token);
      }
      this.log("ACCOUNT_LOCKED", username, ip, `dikunci ${this.lockSeconds} detik`);
    }
    this.failures.set(username, record);
  }

  newSession(username) {
    const token = crypto.randomBytes(32).toString("base64url");
    this.sessions.set(token, { username, expires: this.clock() + this.sessionTtl });
    return token;
  }

  loginPassword(username, password, ip = "-") {
    const uname = String(username ?? "").trim().toLowerCase().slice(0, 64);
    const left = this.lockedRemaining(uname);
    if (left) {
      this.log("LOGIN_BLOCKED", uname, ip, "akun terkunci");
      return { ok: false, code: "LOCKED", message: `Akun dikunci sementara. Coba lagi dalam ${left} detik.` };
    }

    const record = this.users[uname];
    const passwordRecord = record?.password ?? this.dummy;
    const valid = record && checkPassword(String(password ?? ""), passwordRecord);

    if (!valid) {
      this.registerFailure(uname, ip, "LOGIN_FAIL");
      const locked = this.lockedRemaining(uname);
      if (locked) return { ok: false, code: "LOCKED", message: `Terlalu banyak percobaan. Akun dikunci ${locked} detik.` };
      return { ok: false, code: "BAD_CREDENTIALS", message: "Username atau kata sandi salah." };
    }

    if (!this.mfaEnabled) {
      this.log("LOGIN_SUCCESS", uname, ip, "tanpa verifikasi tambahan (MFA nonaktif)");
      return { ok: true, code: "OK", message: "Login berhasil.", token: this.newSession(uname) };
    }

    const token = crypto.randomBytes(32).toString("base64url");
    this.pending.set(token, { username: uname, expires: this.clock() + this.pendingTtl });
    this.log("PASSWORD_OK", uname, ip, "menunggu kode verifikasi");
    return { ok: true, code: "NEED_MFA", message: "Sandi benar. Masukkan kode verifikasi.", token };
  }

  verifyOtp(pendingToken, code, ip = "-") {
    const now = this.clock();
    const pending = this.pending.get(pendingToken ?? "");
    if (!pending || pending.expires < now) {
      this.pending.delete(pendingToken ?? "");
      this.log("OTP_SESSION_INVALID", "-", ip, "token tahap-1 tidak valid/kedaluwarsa");
      return { ok: false, code: "EXPIRED", message: "Sesi verifikasi tidak valid atau kedaluwarsa. Silakan login ulang." };
    }

    const uname = pending.username;
    const left = this.lockedRemaining(uname);
    if (left) return { ok: false, code: "LOCKED", message: `Akun dikunci sementara. Coba lagi dalam ${left} detik.` };

    const record = this.users[uname];
    let step = totp.verify(record.totp_secret, code, now, { lastUsedStep: record.last_step });
    if (step === null) {
      const replay = totp.verify(record.totp_secret, code, now) !== null;
      this.registerFailure(uname, ip, replay ? "OTP_REPLAY" : "OTP_FAIL");
      const locked = this.lockedRemaining(uname);
      if (locked) return { ok: false, code: "LOCKED", message: `Terlalu banyak percobaan. Akun dikunci ${locked} detik.` };
      if (replay) return { ok: false, code: "REPLAY", message: "Kode ini sudah pernah dipakai. Tunggu kode berikutnya." };
      return { ok: false, code: "BAD_OTP", message: "Kode verifikasi salah atau kedaluwarsa." };
    }

    record.last_step = step;
    this.save();
    this.pending.delete(pendingToken);
    this.failures.delete(uname);
    this.log("LOGIN_SUCCESS", uname, ip, "sandi + kode verifikasi valid");
    return { ok: true, code: "OK", message: "Login berhasil.", token: this.newSession(uname) };
  }

  getSession(token) {
    const session = this.sessions.get(token ?? "");
    if (!session) return null;
    if (session.expires < this.clock()) {
      this.sessions.delete(token);
      return null;
    }
    return session.username;
  }

  logout(token, ip = "-") {
    const session = this.sessions.get(token ?? "");
    if (session) {
      this.sessions.delete(token);
      this.log("LOGOUT", session.username, ip);
    }
  }

  authenticatorView(username) {
    const record = this.users[username];
    if (!record) return null;
    const now = this.clock();
    return {
      code: totp.totpAt(record.totp_secret, now),
      remaining: totp.secondsRemaining(now),
      secret: record.totp_secret,
      uri: totp.provisioningUri(record.totp_secret, username),
    };
  }
}
