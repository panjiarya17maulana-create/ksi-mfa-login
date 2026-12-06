import http from "node:http";
import { AuthService, DEMO_USER, DEMO_PASSWORD } from "./auth.js";

const CSS = `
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
footer{text-align:center;font-size:12px;color:#778;margin-top:16px}`;

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function page(title, body, mfa) {
  const badge = mfa
    ? '<span class="badge on">MODE: VERIFIKASI TAMBAHAN (MFA) AKTIF</span>'
    : '<span class="badge off">MODE RENTAN: MFA NONAKTIF (hanya untuk pengujian)</span>';
  return `<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>${escapeHtml(title)}</title>
<style>${CSS}</style></head><body><div class="card">${badge}${body}</div>
<footer>Prototipe pembelajaran KSI - data sintetis, bukan untuk produksi.</footer></body></html>`;
}

function loginForm(error = "", username = "") {
  const err = error ? `<div class="err">${escapeHtml(error)}</div>` : "";
  return `<h1>Masuk Portal Akademik</h1><p class="sub">Langkah 1 dari 2: kata sandi</p>
<form method="post" action="/login" autocomplete="off">
<label for="u">Username</label><input type="text" id="u" name="username" value="${escapeHtml(username)}" maxlength="64">
<label for="p">Kata sandi</label><input type="password" id="p" name="password" maxlength="128">
<button type="submit">Lanjut</button></form>${err}
<p class="small">Akun latihan: <b>${DEMO_USER}</b> / <b>${escapeHtml(DEMO_PASSWORD)}</b></p>`;
}

function verifyForm(error = "") {
  const err = error ? `<div class="err">${escapeHtml(error)}</div>` : "";
  return `<h1>Verifikasi Tambahan</h1><p class="sub">Langkah 2 dari 2: masukkan kode 6 digit dari aplikasi authenticator.</p>
<form method="post" action="/verify" autocomplete="off">
<label for="c">Kode verifikasi</label>
<input type="text" id="c" name="code" class="otp" inputmode="numeric" maxlength="6" autocomplete="one-time-code">
<button type="submit">Verifikasi</button></form>${err}
<form method="get" action="/login"><button class="sec" type="submit">Batal</button></form>
<p class="small">Buka <b>/authenticator</b> (khusus demo) untuk melihat kode.</p>`;
}

function dashboard(user, mfa) {
  const note = mfa
    ? "Anda masuk dengan <b>dua faktor</b>: sandi + kode verifikasi."
    : "Anda masuk hanya dengan <b>sandi</b> (MFA nonaktif).";
  return `<h1>Selamat datang, ${escapeHtml(user)}</h1><p class="sub">Dashboard (simulasi)</p>
<div class="ok">Login berhasil. ${note}</div>
<form method="post" action="/logout"><button type="submit">Keluar</button></form>`;
}

function getCookies(req) {
  const result = {};
  for (const item of (req.headers.cookie ?? "").split(";")) {
    const index = item.indexOf("=");
    if (index >= 0) result[item.slice(0, index).trim()] = decodeURIComponent(item.slice(index + 1).trim());
  }
  return result;
}

function setCookie(name, value, maxAge) {
  return `${name}=${value}; HttpOnly; SameSite=Strict; Path=/; Max-Age=${maxAge}`;
}

function securityHeaders(res) {
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("X-Frame-Options", "DENY");
  res.setHeader("Referrer-Policy", "no-referrer");
  res.setHeader("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'");
}

function sendHtml(res, status, body, cookies = []) {
  const data = Buffer.from(body);
  res.statusCode = status;
  res.setHeader("Content-Type", "text/html; charset=utf-8");
  res.setHeader("Content-Length", data.length);
  if (cookies.length) res.setHeader("Set-Cookie", cookies);
  securityHeaders(res);
  res.end(data);
}

function redirect(res, location, cookies = []) {
  res.statusCode = 303;
  res.setHeader("Location", location);
  res.setHeader("Content-Length", "0");
  if (cookies.length) res.setHeader("Set-Cookie", cookies);
  securityHeaders(res);
  res.end();
}

export function makeServer(svc, port = 8000) {
  const server = http.createServer(async (req, res) => {
    const url = new URL(req.url, "http://127.0.0.1");
    const path = url.pathname;
    const cookies = getCookies(req);
    const mfa = svc.mfaEnabled;

    if (req.method === "GET") {
      if (path === "/") {
        return redirect(res, svc.getSession(cookies.session) ? "/dashboard" : "/login");
      }
      if (path === "/login") return sendHtml(res, 200, page("Login", loginForm(), mfa));
      if (path === "/verify") {
        if (!mfa || !svc.pending.has(cookies.pending ?? "")) return redirect(res, "/login");
        return sendHtml(res, 200, page("Verifikasi", verifyForm(), mfa));
      }
      if (path === "/dashboard") {
        const user = svc.getSession(cookies.session);
        if (!user) return redirect(res, "/login");
        return sendHtml(res, 200, page("Dashboard", dashboard(user, mfa), mfa));
      }
      if (path === "/authenticator") {
        const ip = req.socket.remoteAddress;
        if (!["127.0.0.1", "::1", "::ffff:127.0.0.1"].includes(ip)) {
          return sendHtml(res, 403, page("Ditolak", "<h1>Ditolak</h1>", mfa));
        }
        const view = svc.authenticatorView(DEMO_USER);
        let body = `<h1>Simulator Authenticator</h1><p class="sub">Khusus demo: pada sistem nyata kode ini muncul di
<b>ponsel</b> pengguna, bukan di server.</p>
<div class="code">${view.code.slice(0, 3)} ${view.code.slice(3)}</div>
<p class="sub">Berganti dalam <b>${view.remaining}</b> detik (halaman menyegarkan otomatis).</p>
<label>Rahasia Base32</label><div class="mono">${escapeHtml(view.secret)}</div>
<label>URI otpauth</label><div class="mono">${escapeHtml(view.uri)}</div>`;
        const doc = page("Authenticator", body, mfa).replace("<head>", `<head><meta http-equiv="refresh" content="${view.remaining + 1}">`);
        return sendHtml(res, 200, doc);
      }
      return sendHtml(res, 404, page("404", "<h1>Tidak ditemukan</h1>", mfa));
    }

    if (req.method === "POST") {
      let raw = "";
      req.on("data", chunk => {
        raw += chunk;
        if (raw.length > 4096) req.destroy();
      });
      await new Promise(resolve => req.on("end", resolve));
      const form = Object.fromEntries(new URLSearchParams(raw));
      const ip = req.socket.remoteAddress ?? "-";

      if (path === "/login") {
        const result = svc.loginPassword(form.username, form.password, ip);
        if (result.code === "NEED_MFA") return redirect(res, "/verify", [setCookie("pending", result.token, svc.pendingTtl)]);
        if (result.code === "OK") return redirect(res, "/dashboard", [setCookie("session", result.token, svc.sessionTtl)]);
        const status = result.code === "LOCKED" ? 429 : 401;
        return sendHtml(res, status, page("Login", loginForm(result.message, form.username), mfa));
      }
      if (path === "/verify") {
        const result = svc.verifyOtp(cookies.pending, form.code, ip);
        if (result.code === "OK") {
          return redirect(res, "/dashboard", [
            setCookie("session", result.token, svc.sessionTtl),
            setCookie("pending", "", 0),
          ]);
        }
        if (result.code === "EXPIRED" || result.code === "LOCKED") {
          const status = result.code === "LOCKED" ? 429 : 401;
          return sendHtml(res, status, page("Login", loginForm(result.message), mfa), [setCookie("pending", "", 0)]);
        }
        return sendHtml(res, 401, page("Verifikasi", verifyForm(result.message), mfa));
      }
      if (path === "/logout") {
        svc.logout(cookies.session, ip);
        return redirect(res, "/login", [setCookie("session", "", 0)]);
      }
      return sendHtml(res, 404, page("404", "<h1>Tidak ditemukan</h1>", mfa));
    }

    res.statusCode = 405;
    securityHeaders(res);
    res.end();
  });
  return server.listen(port);
}

function main() {
  const args = process.argv.slice(2);
  const mfaEnabled = !args.includes("--no-mfa");
  const portIndex = args.indexOf("--port");
  const port = portIndex >= 0 ? Number(args[portIndex + 1]) : 8000;
  const svc = new AuthService("data", "logs/auth.log", { mfaEnabled });
  svc.ensureDemoUser();
  const server = makeServer(svc, port);
  server.on("listening", () => {
    const address = server.address();
    console.log("=".repeat(60));
    console.log(` Server berjalan: http://127.0.0.1:${address.port} (Ctrl+C untuk berhenti)`);
    console.log(` Mode MFA       : ${mfaEnabled ? "AKTIF" : "NONAKTIF (rentan)"}`);
    console.log(` Akun latihan   : ${DEMO_USER} / ${DEMO_PASSWORD}`);
    console.log(` Simulator kode : http://127.0.0.1:${address.port}/authenticator`);
    console.log(" Log audit      : logs/auth.log");
    console.log("=".repeat(60));
  });
}

if (process.argv[1]?.endsWith("app.js")) main();
