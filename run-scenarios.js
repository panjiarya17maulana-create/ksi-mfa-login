import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { AuthService, DEMO_PASSWORD, DEMO_USER } from "./auth.js";
import * as totp from "./totp.js";

const T0 = 1700000000;
const IP_USER = "127.0.0.1";
const IP_ATTACKER = "10.0.0.66";

function fresh(mfa = true) {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), "ksi-"));
  let now = T0;
  const svc = new AuthService(path.join(temp, "data"), path.join(temp, "logs", "auth.log"), {
    mfaEnabled: mfa,
    clock: () => now,
    iterations: 1000,
  });
  const secret = svc.createUser(DEMO_USER, DEMO_PASSWORD);
  return { svc, temp, secret, now: () => now, advance: seconds => { now += seconds; } };
}

function wrongCode(secret, now) {
  const valid = new Set(Array.from({ length: 7 }, (_, i) => totp.totpAt(secret, now + (i - 3) * 30)));
  return ["123456", "654321", "111111", "222222"].find(code => !valid.has(code));
}

const scenarios = [
  ["T1", "Login sah dengan sandi + kode benar", () => {
    const f = fresh();
    const first = f.svc.loginPassword(DEMO_USER, DEMO_PASSWORD, IP_USER);
    const second = f.svc.verifyOtp(first.token, totp.totpAt(f.secret, f.now()), IP_USER);
    return { ok: first.code === "NEED_MFA" && second.code === "OK", actual: `Tahap 1=${first.code}; tahap 2=${second.code}` };
  }],
  ["T2", "Sandi salah dan username tidak dikenal", () => {
    const f = fresh();
    const a = f.svc.loginPassword(DEMO_USER, "salah-sandi", IP_USER);
    const b = f.svc.loginPassword("tidak_ada", "apa-saja", IP_USER);
    return { ok: a.code === b.code && a.message === b.message && b.code === "BAD_CREDENTIALS", actual: `Keduanya ${a.code}; pesan identik` };
  }],
  ["T3", "MFA nonaktif", () => {
    const f = fresh(false);
    const result = f.svc.loginPassword(DEMO_USER, DEMO_PASSWORD, IP_ATTACKER);
    return { ok: result.code === "OK" && f.svc.getSession(result.token) === DEMO_USER, actual: `Penyerang mendapat sesi=${result.code}` };
  }],
  ["T4", "Sandi curian dengan kode salah", () => {
    const f = fresh();
    const first = f.svc.loginPassword(DEMO_USER, DEMO_PASSWORD, IP_ATTACKER);
    const second = f.svc.verifyOtp(first.token, wrongCode(f.secret, f.now()), IP_ATTACKER);
    return { ok: second.code === "BAD_OTP", actual: `Tahap 2=${second.code}; tanpa sesi` };
  }],
  ["T5", "Kode kedaluwarsa", () => {
    const f = fresh();
    const old = totp.totpAt(f.secret, f.now());
    f.advance(120);
    const first = f.svc.loginPassword(DEMO_USER, DEMO_PASSWORD, IP_USER);
    const second = f.svc.verifyOtp(first.token, old, IP_USER);
    return { ok: second.code === "BAD_OTP", actual: `Kode berumur 120 detik -> ${second.code}` };
  }],
  ["T6", "Toleransi selisih 30 detik", () => {
    const f = fresh();
    const previous = totp.totpAt(f.secret, f.now() - 30);
    const first = f.svc.loginPassword(DEMO_USER, DEMO_PASSWORD, IP_USER);
    const second = f.svc.verifyOtp(first.token, previous, IP_USER);
    return { ok: second.code === "OK", actual: `Kode periode sebelumnya -> ${second.code}` };
  }],
  ["T7", "Replay kode", () => {
    const f = fresh();
    const code = totp.totpAt(f.secret, f.now());
    const first = f.svc.loginPassword(DEMO_USER, DEMO_PASSWORD, IP_USER);
    const second = f.svc.verifyOtp(first.token, code, IP_USER);
    f.svc.logout(second.token, IP_USER);
    const third = f.svc.loginPassword(DEMO_USER, DEMO_PASSWORD, IP_ATTACKER);
    const fourth = f.svc.verifyOtp(third.token, code, IP_ATTACKER);
    return { ok: second.code === "OK" && fourth.code === "REPLAY", actual: `Pemakaian pertama=${second.code}; kedua=${fourth.code}` };
  }],
  ["T8", "Brute-force dan lockout", () => {
    const f = fresh();
    const first = f.svc.loginPassword(DEMO_USER, DEMO_PASSWORD, IP_ATTACKER);
    let last;
    for (let i = 0; i < 5; i++) last = f.svc.verifyOtp(first.token, wrongCode(f.secret, f.now()), IP_ATTACKER);
    const during = f.svc.loginPassword(DEMO_USER, DEMO_PASSWORD, IP_ATTACKER);
    f.advance(61);
    const recovered = f.svc.loginPassword(DEMO_USER, DEMO_PASSWORD, IP_USER);
    const verified = f.svc.verifyOtp(recovered.token, totp.totpAt(f.secret, f.now()), IP_USER);
    return { ok: last.code === "LOCKED" && during.code === "LOCKED" && verified.code === "OK", actual: `ke-5=${last.code}; saat dikunci=${during.code}; pulih=${verified.code}` };
  }],
  ["T9", "Bypass tahap 2", () => {
    const f = fresh();
    const first = f.svc.loginPassword(DEMO_USER, DEMO_PASSWORD, IP_ATTACKER);
    return { ok: first.code === "NEED_MFA" && f.svc.getSession(first.token) === null, actual: "Token tahap-1 ditolak sebagai sesi" };
  }],
  ["T10", "Penyimpanan data aman", () => {
    const f = fresh();
    const code = totp.totpAt(f.secret, f.now());
    const first = f.svc.loginPassword(DEMO_USER, DEMO_PASSWORD, IP_USER);
    f.svc.verifyOtp(first.token, code, IP_USER);
    const users = fs.readFileSync(path.join(f.temp, "data", "users.json"), "utf8");
    const log = fs.readFileSync(path.join(f.temp, "logs", "auth.log"), "utf8");
    return { ok: !users.includes(DEMO_PASSWORD) && users.includes('"hash"') && !log.includes(DEMO_PASSWORD) && !log.includes(code), actual: "Hash+salt aman; log tidak memuat sandi/kode" };
  }],
];

let passed = 0;
for (const [id, name, run] of scenarios) {
  const result = run();
  passed += result.ok ? 1 : 0;
  console.log(`${id} ${name}: ${result.ok ? "SESUAI" : "TIDAK SESUAI"} -> ${result.actual}`);
}
fs.mkdirSync("results", { recursive: true });
const output = { dijalankan: new Date().toISOString(), runtime: "Node.js", total: scenarios.length, sesuai: passed };
fs.writeFileSync("results/hasil_pengujian.json", JSON.stringify(output, null, 2));
console.log(`Ringkasan: ${passed}/${scenarios.length} skenario sesuai harapan.`);
if (passed !== scenarios.length) process.exitCode = 1;
