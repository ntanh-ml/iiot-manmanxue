// i11: chụp 2 bố cục ThingsBoard bằng Chrome / chrome-headless-shell (biến môi trường CHROME_PATH) (hồ sơ trống, chỉ 127.0.0.1) qua CDP, đo vị trí trong khung 1920×1080.
// node chup.mjs <spec.json>   spec: {jwt, refresh, tb, out, A, B, id_A04, id_B03}. In 1 dòng JSON kết quả ở cuối stdout.
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const spec = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const EXE = process.env.CHROME_PATH || "chrome";  // đường dẫn Chrome / chrome-headless-shell trên máy bạn
const PORT = 9339, W = 1920, H = 1080;
const prof = path.join(os.tmpdir(), "i11_chrome_" + Date.now());
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const chrome = spawn(EXE, [`--remote-debugging-port=${PORT}`, `--user-data-dir=${prof}`, `--window-size=${W},${H}`, "--hide-scrollbars", "--lang=zh-TW", "--no-first-run", "about:blank"], { stdio: "ignore" });

async function jget(u, method = "GET") { for (let i = 0; i < 60; i++) { try { const r = await fetch(u, { method }); if (r.ok) return r.json(); } catch {} await sleep(250); } throw new Error("không nối được " + u); }

let ws, seq = 0; const cho = new Map();
function send(method, params = {}) { const id = ++seq; ws.send(JSON.stringify({ id, method, params })); return new Promise((res, rej) => cho.set(id, { res, rej })); }
async function ev(expr) { const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 300)); return r.result.value; }
async function di(url, ms) { await send("Page.navigate", { url }); await sleep(ms); }
async function chup(ten) { const r = await send("Page.captureScreenshot", { format: "png" }); fs.writeFileSync(path.join(spec.out, ten), Buffer.from(r.data, "base64")); return ten; }
async function cho_dk(expr, ms) { const t = Date.now(); while (Date.now() - t < ms) { if (await ev(expr)) return Date.now() - t; await sleep(100); } return null; }

// tìm phần tử nhỏ nhất có chữ đúng bằng / chứa chuỗi -> khung
const TIM = `(s, du) => { let best = null; for (const e of document.querySelectorAll('body *')) { const t = ((e.innerText ?? e.textContent) || '').trim(); if (!(du ? t === s : t.includes(s))) continue; const r = e.getBoundingClientRect(); if (r.width === 0) continue; if (!best || r.width * r.height < best.w * best.h) best = { x: r.x, y: r.y, w: r.width, h: r.height, el: e }; } return best; }`;
const KHUNG = (s, du) => `(() => { const b = (${TIM})(${JSON.stringify(s)}, ${du}); if (!b) return null; return { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.w), h: Math.round(b.h), trong_khung: b.y >= 0 && b.y + b.h <= ${H} }; })()`;
const STATE = `(() => { try { const s = new URL(location.href).searchParams.get('state'); return atob(decodeURIComponent(s)); } catch (e) { return ''; } })()`;
const NGUONG = `(() => { for (const e of document.querySelectorAll('body *')) { const t = ((e.innerText ?? e.textContent) || '').trim(); if (/^85(\\.0)?\\s*°C$/.test(t)) { const r = e.getBoundingClientRect(); if (r.width) return { text: t, x: Math.round(r.x), y: Math.round(r.y) }; } } return null; })()`;
const DONG = (s) => `(() => { const b = (${TIM})(${JSON.stringify(s)}, true); if (!b) return null; const row = b.el.closest('mat-row, tr, .mat-mdc-row'); if (!row) return null; const r = row.getBoundingClientRect(); return { text: row.innerText.replace(/\\s+/g, ' ').trim(), nen: getComputedStyle(row).backgroundColor, x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2), trong_khung: r.y >= 0 && r.bottom <= ${H} }; })()`;
const CANVAS = `(() => { const c = [...document.querySelectorAll('canvas, svg')].map(e => e.getBoundingClientRect()).filter(r => r.width > 50 && r.height > 50); return { tong: c.length, tron_trong_khung: c.filter(r => r.y >= 0 && r.bottom <= ${H}).length }; })()`;

async function bam(x, y) { for (const type of ["mouseMoved", "mousePressed", "mouseReleased"]) await send("Input.dispatchMouseEvent", { type, x, y, button: "left", clickCount: 1 }); }

const kq = {};
try {
  await jget(`http://127.0.0.1:${PORT}/json/version`);
  const tab = await jget(`http://127.0.0.1:${PORT}/json/new?about:blank`, "PUT");
  ws = new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && cho.has(d.id)) { const c = cho.get(d.id); cho.delete(d.id); d.error ? c.rej(new Error(JSON.stringify(d.error))) : c.res(d.result); } };
  await send("Page.enable"); await send("Runtime.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await di(`${spec.tb}/login`, 4000);
  const exp = (t) => JSON.parse(Buffer.from(t.split(".")[1], "base64url").toString()).exp * 1000;
  await ev(`localStorage.setItem('jwt_token', ${JSON.stringify(spec.jwt)}); localStorage.setItem('jwt_token_expiration', '${exp(spec.jwt)}'); localStorage.setItem('refresh_token', ${JSON.stringify(spec.refresh)}); localStorage.setItem('refresh_token_expiration', '${exp(spec.refresh)}'); true`);

  // Bố cục B tổng quan
  await di(`${spec.tb}/dashboard/${spec.B}`, 12000);
  const a04 = await ev(DONG("Sim_i11_A04")), b03 = await ev(DONG("Sim_i11_B03")), a01 = await ev(DONG("Sim_i11_A01"));
  kq.B_tong_quan = { url: await ev("location.href"), dong_A04: a04, dong_B03: b03, dong_A01: a01, anh: await chup("i11_B_tong_quan.png") };

  // Bấm dòng A04 -> chi tiết
  if (a04) {
    await bam(a04.x, a04.y);
    const ms = await cho_dk(`location.href.includes('state=') && !!(${KHUNG("Sim_i11_A04 溫度", false)}) && document.querySelectorAll('canvas, svg').length > 3`, 15000);
    await sleep(5000);
    kq.B_chi_tiet_A04 = { ms_tu_bam_toi_bieu_do: ms, url: await ev("location.href"), co_id_A04_trong_url: (await ev(STATE)).includes(spec.id_A04),
      tieu_de: await ev(KHUNG("Sim_i11_A04 溫度", false)), nguong_85: await ev(NGUONG), canh_bao: await ev(KHUNG("高溫", false)), bieu_do: await ev(CANVAS), anh: await chup("i11_B_chi_tiet_A04.png") };
    // quay lại tổng quan bằng nút Back của trình duyệt, kiểm có về trang tổng quan
    await ev("history.back(); true"); await sleep(6000);
    kq.B_quay_lai = { url: await ev("location.href"), thay_bang: !!(await ev(DONG("Sim_i11_B03"))) };
    const b = await ev(DONG("Sim_i11_B03"));
    if (b) {
      await bam(b.x, b.y);
      const ms2 = await cho_dk(`location.href.includes('state=') && !!(${KHUNG("Sim_i11_B03 溫度", false)})`, 15000);
      await sleep(5000);
      kq.B_chi_tiet_B03 = { ms_tu_bam_toi_bieu_do: ms2, co_id_B03_trong_url: (await ev(STATE)).includes(spec.id_B03), cap_nhat_cuoi_B03: await ev(KHUNG("Sim_i11_B03 溫度", false)), anh: await chup("i11_B_chi_tiet_B03.png") };
    }
  }
  // Bố cục A (chụp sau B: lần mở đầu tiên ngay sau khi gắn phiên đăng nhập ở lần chạy 1 không hiện widget)
  await di(`${spec.tb}/dashboard/${spec.A}`, 15000);
  kq.A = { url: await ev("location.href"), bieu_do: await ev(CANVAS), A04: await ev(KHUNG("Sim_i11_A04", true)), B03: await ev(KHUNG("Sim_i11_B03", true)), anh: await chup("i11_A_mot_trang.png") };

} catch (e) { kq.loi = String(e.stack || e).slice(0, 800); }
try { ws && ws.close(); } catch {}
chrome.kill();
console.log(JSON.stringify(kq));
