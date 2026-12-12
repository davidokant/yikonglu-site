// 一孔录古本整册下载页（12-13）：yikonglu.com/guben/xiazai/ ，凭口令进，文件从 R2 私有桶 yikonglu-guben 流式给出。
// 口令只存哈希：桶内 _kouling.json {month, hash: sha256(口令), key: cookie 签名密钥}；每月换口令即换 key，旧 cookie 全部作废。
// 只给 index.json 里列着的文件；_ 开头的对象一律不给。限速：每个 IP 每天错口令 20 次、下载 3 GB（计数存桶内 _xianliu/，按东京日期）。
const P = "/guben/xiazai";
const DAY_BYTES = 3 * 1024 ** 3, DAY_BAD = 20;
let CFG = null, CFG_T = 0;
const enc = new TextEncoder();
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
const sha = async s => hex(await crypto.subtle.digest("SHA-256", enc.encode(s)));
async function hmac(key, s) { const k = await crypto.subtle.importKey("raw", enc.encode(key), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]); return hex(await crypto.subtle.sign("HMAC", k, enc.encode(s))); }
async function cfg(env) {
  if (CFG && Date.now() - CFG_T < 60e3) return CFG;
  const o = await env.GB.get("_kouling.json"); CFG = o ? await o.json() : null; CFG_T = Date.now(); return CFG;
}
const day = () => new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
const ipk = async req => (await sha("gb|" + (req.headers.get("cf-connecting-ip") || "0"))).slice(0, 20);
async function cnt(env, kind, ip) { const o = await env.GB.get(`_xianliu/${kind}/${day()}/${ip}`); return o ? Number(await o.text()) || 0 : 0; }
const put = (env, kind, ip, n) => env.GB.put(`_xianliu/${kind}/${day()}/${ip}`, String(n));
async function okCookie(req, c) {
  const m = (req.headers.get("cookie") || "").match(/(?:^|;\s*)gb=(\d+)\.([0-9a-f]+)/);
  if (!m || !c || Number(m[1]) < Date.now()) return false;
  return (await hmac(c.key, c.month + "|" + m[1])) === m[2];
}
const esc = s => String(s).replace(/[&<>"]/g, x => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[x]));
const H = { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer" };
function page(body) {
  return `<!doctype html><html lang="zh-Hans"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>古本整册下载 · 一孔录</title>
<style>body{margin:0;background:#f6f1e7;color:#2b2622;font:16px/1.75 "Songti SC","Noto Serif SC","Source Han Serif SC",serif}main{max-width:760px;margin:0 auto;padding:28px 20px 60px}a{color:#8a2b1f}
h1{font-size:26px;margin:.2em 0 .3em;letter-spacing:.04em}.src{color:#6b6158;font-size:14px;border-left:3px solid #b03a2e;padding-left:10px;margin:0 0 26px}h2{font-size:19px;margin:28px 0 8px;border-bottom:1px solid #d9cfbf;padding-bottom:4px}
ul{list-style:none;padding:0;margin:0}li{display:flex;gap:12px;align-items:baseline;justify-content:space-between;padding:9px 0;border-bottom:1px dashed #e0d6c6}li b{font-weight:600}.vol{display:block;color:#6b6158;font-size:13px}.meta{white-space:nowrap;color:#6b6158;font-size:13px;text-align:right}
.btn,button{display:inline-block;background:#8a2b1f;color:#fff;border:0;border-radius:4px;padding:6px 14px;font:inherit;font-size:14px;text-decoration:none;cursor:pointer}form{margin:24px 0}input{font:inherit;padding:7px 10px;border:1px solid #c9bda9;border-radius:4px;width:12em;background:#fffdf8}
.err{color:#b03a2e}.top{font-size:14px;color:#6b6158}.top a{color:#6b6158}.note{color:#6b6158;font-size:13px;margin-top:30px}</style></head><body><main><p class="top"><a href="/">一孔录</a></p>${body}</main></body></html>`;
}
const SRC = `<p class="src">原书影像：国立公文書館所蔵；一孔录整理（对开拆单页、切边校平、按卷加书签）</p>`;
function login(msg) {
  return new Response(page(`<h1>古本整册下载</h1>${SRC}<p>请输入本月口令。口令在知识星球“一孔录原页书房”里，每月更换。</p>
<form method="post" action="${P}/"><input name="k" autocomplete="off" autofocus aria-label="口令"> <button>进入</button></form>${msg ? `<p class="err">${msg}</p>` : ""}`), { status: msg ? 403 : 200, headers: H });
}
const mb = n => (n / 1048576).toFixed(n < 10485760 ? 1 : 0) + " MB";
async function list(env) {
  const o = await env.GB.get("index.json"); const ix = o ? await o.json() : { items: [] };
  const g = new Map(); for (const it of ix.items || []) { if (!g.has(it.book_zh)) g.set(it.book_zh, []); g.get(it.book_zh).push(it); }
  let b = `<h1>古本整册下载</h1>${SRC}`;
  for (const [bk, its] of g) b += `<h2>《${esc(bk)}》</h2><ul>` + its.map(it => `<li><span><b>${esc(it.title)}</b><span class="vol">${esc(it.vol || "")}</span></span><span class="meta">${it.pages ? it.pages + " 页 · " : ""}${mb(it.bytes || 0)}<br><a class="btn" href="${P}/f/${it.key.split("/").map(encodeURIComponent).join("/")}">下载</a></span></li>`).join("") + `</ul>`;
  if (!g.size) b += `<p>整册正在上传，稍后再来。</p>`;
  b += `<p class="note">仅供个人学习。大文件支持断点续传；同一网络每天可下载约 3 GB。</p>`;
  return new Response(page(b), { headers: H });
}
export default {
  async fetch(req, env, ctx) {
    const u = new URL(req.url); let p = u.pathname;
    if (p === P) return Response.redirect(u.origin + P + "/", 301);
    if (!p.startsWith(P + "/")) return fetch(req);
    const c = await cfg(env);
    if (!c) return new Response(page(`<h1>古本整册下载</h1><p>下载页正在准备，稍后再来。</p>`), { status: 503, headers: H });
    const ip = await ipk(req);
    if (p === P + "/" && req.method === "POST") {
      const bad = await cnt(env, "bad", ip);
      if (bad >= DAY_BAD) return login("今天输错次数太多，明天再试。");
      let k = ""; try { const t = await req.text(); k = (new URLSearchParams(t.slice(0, 300)).get("k") || "").trim().toLowerCase(); } catch (e) {}
      if (!k || (await sha(k)) !== c.hash) { ctx.waitUntil(put(env, "bad", ip, bad + 1)); return login("口令不对。请到星球里看本月口令。"); }
      const exp = Date.now() + 40 * 86400e3, sig = await hmac(c.key, c.month + "|" + exp);
      return new Response(null, { status: 303, headers: { Location: P + "/", "Set-Cookie": `gb=${exp}.${sig}; Path=${P}; Max-Age=${40 * 86400}; HttpOnly; Secure; SameSite=Lax`, "Cache-Control": "no-store" } });
    }
    const ok = await okCookie(req, c);
    if (p === P + "/") return ok ? list(env) : login("");
    if (!p.startsWith(P + "/f/") || !["GET", "HEAD"].includes(req.method)) return new Response("Not found", { status: 404, headers: H });
    if (!ok) return Response.redirect(u.origin + P + "/", 302);
    let key; try { key = decodeURIComponent(p.slice(P.length + 3)); } catch (e) { return new Response("Not found", { status: 404, headers: H }); }
    const io = await env.GB.get("index.json"); const it = io ? ((await io.json()).items || []).find(x => x.key === key) : null;
    if (!it || key.startsWith("_")) return new Response("Not found", { status: 404, headers: H });
    const used = await cnt(env, "dl", ip);
    if (used >= DAY_BYTES) return new Response(page(`<h1>今天的下载量用完了</h1><p>同一网络每天可下载约 3 GB，明天再来。</p><p><a href="${P}/">回下载页</a></p>`), { status: 429, headers: H });
    const o = req.method === "HEAD" ? await env.GB.head(key) : await env.GB.get(key, { range: req.headers, onlyIf: req.headers });
    if (!o) return new Response("Not found", { status: 404, headers: H });
    const h = new Headers();
    o.writeHttpMetadata(h);
    h.set("Content-Type", "application/pdf"); h.set("ETag", o.httpEtag); h.set("Accept-Ranges", "bytes");
    h.set("Cache-Control", "private, no-store"); h.set("X-Robots-Tag", "noindex, nofollow");
    const fn = it.filename || key.split("/").pop();
    h.set("Content-Disposition", `attachment; filename="${key.split("/").pop().replace(/[^\w.-]/g, "_")}"; filename*=UTF-8''${encodeURIComponent(fn)}`);
    if (req.method === "HEAD") { h.set("Content-Length", String(o.size)); return new Response(null, { headers: h }); }
    if (!("body" in o)) return new Response(null, { status: 304, headers: h });
    let st = 200, len = o.size;
    if (o.range && req.headers.has("range")) {
      const off = o.range.offset ?? (o.range.suffix != null ? o.size - o.range.suffix : 0);
      len = o.range.length ?? (o.range.suffix != null ? o.range.suffix : o.size - off);
      h.set("Content-Range", `bytes ${off}-${off + len - 1}/${o.size}`); st = 206;
    }
    h.set("Content-Length", String(len));
    ctx.waitUntil(put(env, "dl", ip, used + len));
    return new Response(o.body, { status: st, headers: h });
  }
};
