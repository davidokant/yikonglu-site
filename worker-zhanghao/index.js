// 一孔录账号与批注（第一期，12-13）：邮箱验证码登录；批注只给自己看；只追加不覆盖；可导出、导入、注销。
// 只接 yikonglu.com/api/zh/*（其余路径不经此 Worker）。数据在 D1（绑定 DB），发信用 Email Service（绑定 EMAIL）。
// 只存：账号随机编号、邮箱、注册日期；会话只存令牌哈希；验证码只存哈希。不存姓名、手机号、IP（限速用 IP 哈希，按天丢弃）。
const P = "/api/zh";
const FROM = { email: "noreply@yikonglu.com", name: "一孔录" };
const ORIGINS = ["https://yikonglu.com", "https://www.yikonglu.com"];
const CODE_TTL = 10 * 60e3, SESS_TTL = 180 * 86400e3, MAX_TRY = 5;
const PER_EMAIL_HOUR = 5, PER_IP_DAY = 20, GLOBAL_DAY = 300, NOTE_MAX = 5000, NOTES_PER_DAY = 500;
const enc = new TextEncoder();
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
const sha = async s => hex(await crypto.subtle.digest("SHA-256", enc.encode(s)));
const rnd = n => hex(crypto.getRandomValues(new Uint8Array(n)));
const now = () => Date.now();
const iso = t => new Date(t).toISOString();
const day = () => new Date(now() + 9 * 3600e3).toISOString().slice(0, 10);
const J = (o, st = 200, h = {}) => new Response(JSON.stringify(o), { status: st, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex", ...h } });
const E = (msg, st = 400) => J({ ok: false, err: msg }, st);
const okEmail = e => /^[^\s@<>"',;]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}$/.test(e) && e.length <= 254;

const TESTPAGE = `<!doctype html><meta charset="utf-8"><title>zh test</title><p>test</p>`;
let READY = false;
async function init(db) {
  if (READY) return;
  await db.batch([
    db.prepare("CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, created TEXT NOT NULL)"),
    db.prepare("CREATE TABLE IF NOT EXISTS codes(email TEXT PRIMARY KEY, h TEXT NOT NULL, exp INTEGER NOT NULL, tries INTEGER NOT NULL DEFAULT 0, sent INTEGER NOT NULL, hour0 INTEGER NOT NULL, nhour INTEGER NOT NULL)"),
    db.prepare("CREATE TABLE IF NOT EXISTS sessions(h TEXT PRIMARY KEY, uid TEXT NOT NULL, exp INTEGER NOT NULL)"),
    db.prepare("CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT NOT NULL, nid TEXT NOT NULL, k TEXT NOT NULL, t TEXT NOT NULL DEFAULT '', body TEXT NOT NULL, at TEXT NOT NULL)"),
    db.prepare("CREATE INDEX IF NOT EXISTS notes_uk ON notes(uid, k)"),
    db.prepare("CREATE TABLE IF NOT EXISTS lim(k TEXT PRIMARY KEY, n INTEGER NOT NULL)"),
  ]);
  READY = true;
}
async function bump(db, k, max) { // 计数加一，超过 max 返回 false
  const r = await db.prepare("INSERT INTO lim(k,n) VALUES(?,1) ON CONFLICT(k) DO UPDATE SET n=n+1 RETURNING n").bind(k).first();
  return r.n <= max;
}
async function body(req) { try { const t = await req.text(); return t.length > 2e6 ? null : JSON.parse(t); } catch (e) { return null; } }
function cookie(req) { const m = (req.headers.get("cookie") || "").match(/(?:^|;\s*)yk_s=([0-9a-f]{64})/); return m ? m[1] : ""; }
const setC = (v, age) => `yk_s=${v}; Path=${P}; Max-Age=${age}; HttpOnly; Secure; SameSite=Lax`;
async function user(req, env) {
  const c = cookie(req); if (!c) return null;
  const s = await env.DB.prepare("SELECT s.uid, u.email, u.created FROM sessions s JOIN users u ON u.id=s.uid WHERE s.h=? AND s.exp>?").bind(await sha(c), now()).first();
  return s || null;
}
const normK = k => String(k || "").replace(/^https?:\/\/[^/]+/, "").replace(/^\/(zh-hant|en|ja)(?=\/)/, "").replace(/(\/index)?\.html$/, "").replace(/[?#].*$/, "").slice(0, 200);

async function sendCode(env, email, code) {
  const text = `您的一孔录登录验证码是：${code}\n\n10 分钟内有效。如果不是您本人操作，不用理会这封信。\n\n一孔录 yikonglu.com`;
  const html = `<div style="font:16px/1.8 serif;color:#141414"><p>您的一孔录登录验证码是：</p><p style="font-size:28px;letter-spacing:6px;margin:8px 0">${code}</p><p>10 分钟内有效。如果不是您本人操作，不用理会这封信。</p><p style="color:#65655f">一孔录 yikonglu.com</p></div>`;
  return env.EMAIL.send({ from: FROM, to: email, subject: `一孔录登录验证码：${code}`, text, html });
}

function md(rows, email) {
  const g = new Map(); for (const r of rows) { if (!g.has(r.k)) g.set(r.k, { t: r.t, ns: new Map() }); const e = g.get(r.k); if (r.t) e.t = r.t; if (!e.ns.has(r.nid)) e.ns.set(r.nid, []); e.ns.get(r.nid).push(r); }
  let o = `# 我的一孔录批注\n\n账号：${email}\n导出时间：${iso(now())}\n\n`;
  for (const [k, e] of g) {
    o += `## ${e.t || k}\n\nhttps://yikonglu.com${k}.html\n\n`;
    for (const [, vs] of e.ns) {
      const last = vs[vs.length - 1];
      o += `${last.body}\n\n（${last.at.slice(0, 10)}）\n\n`;
      if (vs.length > 1) o += vs.slice(0, -1).reverse().map(v => `> 早先（${v.at.slice(0, 10)}）：${v.body.replace(/\n/g, "\n> ")}`).join("\n>\n") + "\n\n";
    }
  }
  return o;
}

export default {
  async fetch(req, env) {
    const u = new URL(req.url), p = u.pathname;
    if (!p.startsWith(P + "/")) return env.EXTRA_ORIGIN && p === "/" ? new Response(TESTPAGE, { headers: { "Content-Type": "text/html; charset=utf-8" } }) : fetch(req);
    await init(env.DB);
    const m = req.method;
    if (m !== "GET") { const o = req.headers.get("origin"); if (!o || !(ORIGINS.includes(o) || (env.EXTRA_ORIGIN && o === env.EXTRA_ORIGIN))) return E("来源不对", 403); }
    const r = p.slice(P.length);

    if (r === "/code" && m === "POST") {
      const b = await body(req); const email = String(b && b.email || "").trim().toLowerCase();
      if (!okEmail(email)) return E("邮箱格式不对");
      const ip = (await sha("zh|" + (req.headers.get("cf-connecting-ip") || "0") + "|" + day())).slice(0, 24);
      if (!(await bump(env.DB, "ip|" + day() + "|" + ip, PER_IP_DAY))) return E("今天这个网络发码太多了，明天再试。", 429);
      if (!(await bump(env.DB, "all|" + day(), GLOBAL_DAY))) return E("今天发码已到上限，明天再试。", 429);
      const c0 = await env.DB.prepare("SELECT * FROM codes WHERE email=?").bind(email).first();
      const t = now();
      if (c0 && t - c0.sent < 60e3) return E("刚发过，请一分钟后再试。", 429);
      let hour0 = c0 ? c0.hour0 : t, nhour = c0 ? c0.nhour : 0;
      if (t - hour0 > 3600e3) { hour0 = t; nhour = 0; }
      if (nhour >= PER_EMAIL_HOUR) return E("这个邮箱一小时内发码太多了，稍后再试。", 429);
      const code = String(100000 + (crypto.getRandomValues(new Uint32Array(1))[0] % 900000));
      try { await sendCode(env, email, code); } catch (e) { return E("验证码没发出去，请稍后再试。", 502); }
      await env.DB.prepare("INSERT INTO codes(email,h,exp,tries,sent,hour0,nhour) VALUES(?,?,?,0,?,?,?) ON CONFLICT(email) DO UPDATE SET h=excluded.h,exp=excluded.exp,tries=0,sent=excluded.sent,hour0=excluded.hour0,nhour=excluded.nhour")
        .bind(email, await sha(env.PEPPER + "|" + email + "|" + code), t + CODE_TTL, t, hour0, nhour + 1).run();
      return J({ ok: true });
    }

    if (r === "/login" && m === "POST") {
      const b = await body(req); const email = String(b && b.email || "").trim().toLowerCase(), code = String(b && b.code || "").trim();
      const c0 = okEmail(email) && await env.DB.prepare("SELECT * FROM codes WHERE email=?").bind(email).first();
      if (!c0 || c0.exp < now()) return E("验证码过期了，请重新获取。");
      if (c0.tries >= MAX_TRY) return E("输错次数太多，请重新获取验证码。", 429);
      if (!/^\d{6}$/.test(code) || (await sha(env.PEPPER + "|" + email + "|" + code)) !== c0.h) {
        await env.DB.prepare("UPDATE codes SET tries=tries+1 WHERE email=?").bind(email).run();
        return E("验证码不对。");
      }
      await env.DB.prepare("DELETE FROM codes WHERE email=?").bind(email).run();
      let us = await env.DB.prepare("SELECT id FROM users WHERE email=?").bind(email).first();
      if (!us) { us = { id: rnd(12) }; await env.DB.prepare("INSERT INTO users(id,email,created) VALUES(?,?,?)").bind(us.id, email, iso(now()).slice(0, 10)).run(); }
      const tok = rnd(32);
      await env.DB.batch([
        env.DB.prepare("DELETE FROM sessions WHERE exp<?").bind(now()),
        env.DB.prepare("INSERT INTO sessions(h,uid,exp) VALUES(?,?,?)").bind(await sha(tok), us.id, now() + SESS_TTL),
      ]);
      return J({ ok: true, email }, 200, { "Set-Cookie": setC(tok, SESS_TTL / 1000) });
    }

    const me = await user(req, env);
    if (r === "/me") return J(me ? { ok: true, email: me.email, since: me.created } : { ok: false });
    if (!me) return E("请先登录", 401);

    if (r === "/logout" && m === "POST") {
      await env.DB.prepare("DELETE FROM sessions WHERE h=?").bind(await sha(cookie(req))).run();
      return J({ ok: true }, 200, { "Set-Cookie": setC("", 0) });
    }
    if (r === "/notes" && m === "GET") {
      const k = normK(u.searchParams.get("k"));
      const q = k ? env.DB.prepare("SELECT id,nid,k,t,body,at FROM notes WHERE uid=? AND k=? ORDER BY id").bind(me.uid, k)
        : env.DB.prepare("SELECT id,nid,k,t,body,at FROM notes WHERE uid=? ORDER BY k,id").bind(me.uid);
      return J({ ok: true, notes: (await q.all()).results });
    }
    if (r === "/notes" && m === "POST") {
      const b = await body(req); const k = normK(b && b.k), text = String(b && b.body || "").replace(/\r\n/g, "\n").trim();
      if (!k || !text) return E("内容是空的");
      if (text.length > NOTE_MAX) return E(`一条批注最多 ${NOTE_MAX} 字`);
      if (!(await bump(env.DB, "n|" + day() + "|" + me.uid, NOTES_PER_DAY))) return E("今天写得太多了，明天再写。", 429);
      let nid = String(b.nid || "");
      if (nid && !(await env.DB.prepare("SELECT 1 FROM notes WHERE uid=? AND nid=? LIMIT 1").bind(me.uid, nid).first())) nid = "";
      if (!nid) nid = rnd(8);
      const at = iso(now());
      await env.DB.prepare("INSERT INTO notes(uid,nid,k,t,body,at) VALUES(?,?,?,?,?,?)").bind(me.uid, nid, k, String(b.t || "").slice(0, 120), text, at).run();
      return J({ ok: true, nid, at });
    }
    const dm = r.match(/^\/notes\/([0-9a-f]{16})$/);
    if (dm && m === "DELETE") {
      await env.DB.prepare("DELETE FROM notes WHERE uid=? AND nid=?").bind(me.uid, dm[1]).run();
      return J({ ok: true });
    }
    if (r === "/export" && m === "GET") {
      const rows = (await env.DB.prepare("SELECT nid,k,t,body,at FROM notes WHERE uid=? ORDER BY k,id").bind(me.uid).all()).results;
      const d = day();
      if (u.searchParams.get("fmt") === "md") return new Response(md(rows, me.email), { headers: { "Content-Type": "text/markdown; charset=utf-8", "Content-Disposition": `attachment; filename="yikonglu-pizhu-${d}.md"`, "Cache-Control": "no-store" } });
      return new Response(JSON.stringify({ format: "yikonglu-pizhu-1", exported: iso(now()), email: me.email, notes: rows }, null, 1), { headers: { "Content-Type": "application/json; charset=utf-8", "Content-Disposition": `attachment; filename="yikonglu-pizhu-${d}.json"`, "Cache-Control": "no-store" } });
    }
    if (r === "/import" && m === "POST") {
      const b = await body(req);
      if (!b || b.format !== "yikonglu-pizhu-1" || !Array.isArray(b.notes)) return E("不是一孔录导出的批注文件");
      const have = new Set((await env.DB.prepare("SELECT nid||'|'||at||'|'||body AS s FROM notes WHERE uid=?").bind(me.uid).all()).results.map(x => x.s));
      const st = [];
      for (const n of b.notes.slice(0, 20000)) {
        const k = normK(n.k), text = String(n.body || "").slice(0, NOTE_MAX), nid = /^[0-9a-f]{16}$/.test(n.nid) ? n.nid : rnd(8), at = /^\d{4}-\d\d-\d\dT[\d:.]+Z$/.test(n.at) ? n.at : iso(now());
        if (!k || !text || have.has(nid + "|" + at + "|" + text)) continue;
        have.add(nid + "|" + at + "|" + text);
        st.push(env.DB.prepare("INSERT INTO notes(uid,nid,k,t,body,at) VALUES(?,?,?,?,?,?)").bind(me.uid, nid, k, String(n.t || "").slice(0, 120), text, at));
      }
      for (let i = 0; i < st.length; i += 50) await env.DB.batch(st.slice(i, i + 50));
      return J({ ok: true, added: st.length });
    }
    if (r === "/delete" && m === "POST") {
      const b = await body(req); if (!b || b.confirm !== me.email) return E("请输入本账号邮箱确认注销");
      await env.DB.batch([
        env.DB.prepare("DELETE FROM notes WHERE uid=?").bind(me.uid),
        env.DB.prepare("DELETE FROM sessions WHERE uid=?").bind(me.uid),
        env.DB.prepare("DELETE FROM codes WHERE email=?").bind(me.email),
        env.DB.prepare("DELETE FROM users WHERE id=?").bind(me.uid),
      ]);
      return J({ ok: true }, 200, { "Set-Cookie": setC("", 0) });
    }
    return E("没有这个接口", 404);
  },
  async scheduled(ev, env) { // 每天清过期验证码、会话、旧限速计数
    await init(env.DB);
    const d = new Date(now() + 9 * 3600e3 - 2 * 86400e3).toISOString().slice(0, 10);
    await env.DB.batch([
      env.DB.prepare("DELETE FROM codes WHERE exp<?").bind(now() - 86400e3),
      env.DB.prepare("DELETE FROM sessions WHERE exp<?").bind(now()),
      env.DB.prepare("DELETE FROM lim WHERE substr(k, instr(k,'|')+1, 10) < ?").bind(d),
    ]);
  },
};
