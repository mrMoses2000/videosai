// Снимает 3D-кадры. node studio/ray/shoot.mjs <ролик> <куда> --t 0,1.5 | --from 0 --to 4 [--fps 30] [--w 1080 --h 1920] [--passes 12 --spp 4]
// Сцена: films/<ролик>/src/room.js, даёт init(ray, load) и sceneAt(t); по желанию quality(t).
import http from "node:http"; import path from "node:path"; import { createReadStream, existsSync, mkdirSync, writeFileSync, renameSync, readFileSync, linkSync, rmSync } from "node:fs"; import { createRequire } from "node:module"; import { fileURLToPath } from "node:url";
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../.."), [film, out, ...rest] = process.argv.slice(2), A = {};
for (let i = 0; i < rest.length; i++) if (rest[i].startsWith("--")) A[rest[i].slice(2)] = rest[i + 1]?.startsWith("--") || rest[i + 1] === undefined ? true : rest[++i];
if (!film || !out) { console.log("node studio/ray/shoot.mjs <ролик> <папка> --t 0,1.5 | --from 0 --to 4"); process.exit(1); }
const W = +(A.w || 1080), H = +(A.h || 1920), fps = +(A.fps || 30), mod = A.scene || "room.js", dir = path.resolve(out); mkdirSync(dir, { recursive: true });
const times = A.t ? String(A.t).split(",").map((t) => [+t, `k${t}`]) : Array.from({ length: Math.round((+A.to - +A.from) * fps) }, (_, i) => { const n = Math.round(+A.from * fps) + i; return [n / fps, String(n).padStart(5, "0")]; });
const todo = times.filter(([, n]) => A.t || A.again || !existsSync(path.join(dir, n + ".jpg"))); if (!todo.length) { console.log("всё уже снято"); process.exit(0); }
const MIME = { ".js": "text/javascript", ".html": "text/html", ".png": "image/png", ".jpg": "image/jpeg", ".ttf": "font/ttf" };
const srv = http.createServer((q, s) => { const u = decodeURIComponent(q.url.split("?")[0]); if (u === "/") { s.setHeader("content-type", "text/html"); return s.end("<!doctype html><meta charset=utf-8><style>body{margin:0}</style><canvas></canvas>"); }
  const f = path.join(ROOT, u); if (!f.startsWith(ROOT + path.sep) || !/^\/(studio|films)\//.test(u) || !existsSync(f)) { s.statusCode = 404; return s.end(); } s.setHeader("content-type", MIME[path.extname(f)] || "application/octet-stream"); createReadStream(f).pipe(s); });
await new Promise((r) => srv.listen(0, "127.0.0.1", r));
const pp = createRequire(path.join(ROOT, "package.json"))("puppeteer-core");
const b = await pp.launch({ headless: true, executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", protocolTimeout: 600000, args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist", "--disable-gpu-watchdog", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"] });
let bad = 0;
try {
  const p = await b.newPage(); p.on("console", (m) => console.log("  ", m.text())); p.on("pageerror", (e) => { bad = 1; console.log("!!", e.message); }); await p.goto(`http://127.0.0.1:${srv.address().port}/`);
  const gpu = await p.evaluate(async (film, mod, W, H) => { const { Ray } = await import("/studio/ray/ray.js"); const M = await import(`/films/${film}/src/${mod}`); const c = document.querySelector("canvas"); const R = new Ray(c, W, H);
    const load = (f) => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error("нет " + f)); i.src = `/films/${film}/${f}`; }); await M.init?.(R, load, { W, H }); window.S = { R, M, c }; const g = R.gl, e = g.getExtension("WEBGL_debug_renderer_info"); return e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : ""; }, film, mod, W, H);
  console.log(gpu); const t0 = Date.now(); let k = 0;
  // одинаковые моменты снимаем один раз: сцена сама говорит, чем они отличаются (поле key)
  const kf = path.join(dir, "keys.json"), seen = existsSync(kf) && !A.again ? JSON.parse(readFileSync(kf, "utf8")) : {}, keys = A.t ? [] : await p.evaluate((ts, fps) => ts.map((t) => { const M = window.S.M, q = (M.quality?.(t)?.shutter || 0) / 2, a = M.sceneAt(t - q).key, b = M.sceneAt(t + q).key; return a === undefined ? "" : a === b ? a : a + "|" + b; }), todo.map((x) => x[0]), fps);
  if (keys.length) console.log(`кадров ${todo.length}, разных ${new Set(keys.map((k, i) => k || i)).size}`);
  let i = -1; for (const [t, name] of todo) { const key = keys[++i], same = key && seen[key]; if (same && existsSync(path.join(dir, same + ".jpg"))) { if (same !== name) { rmSync(path.join(dir, name + ".jpg"), { force: true }); linkSync(path.join(dir, same + ".jpg"), path.join(dir, name + ".jpg")); } continue; }
    const b64 = await p.evaluate(async (t, n, A) => { const { R, M, c } = window.S, q = { passes: +(A.passes || 12), spp: +(A.spp || 4), n, ...(M.quality?.(t) || {}), ...(A.passes ? { passes: +A.passes } : {}), ...(A.spp ? { spp: +A.spp } : {}) }; await R.frame(M.sceneAt, t, q); const bl = await new Promise((r) => c.toBlob(r, "image/jpeg", .96)); const u = new Uint8Array(await bl.arrayBuffer()); let s = ""; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s); }, t, Math.round(t * fps), A);
    const f = path.join(dir, name + ".jpg"); writeFileSync(f + ".tmp", Buffer.from(b64, "base64")); renameSync(f + ".tmp", f); k++; if (key) { seen[key] = name; writeFileSync(kf, JSON.stringify(seen)); } if (k % 20 === 0 || i === todo.length - 1) console.log(`${k}/${todo.length}  ${((Date.now() - t0) / k / 1000).toFixed(2)} с на кадр`);
  }
} catch (e) { bad = 1; console.log("!!", String(e.message || e).slice(0, 1500)); } finally { await b.close(); srv.close(); }
process.exit(bad);
