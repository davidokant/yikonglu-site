/* 我的批注（第一期）：章页底部“我的批注”框，与 /zhanghao/ 账号页。只在简繁中文页加载。
   接口在 /api/zh/*（账号 Worker），登录凭 HttpOnly cookie；批注只给自己看，每改一次另存一条。 */
(function () {
  var A = "/api/zh", HZ = /hant/i.test(document.documentElement.lang), PX = HZ ? "/zh-hant" : "";
  var T = HZ ? { h: "我的批註", out: "登入後可以在這一章寫批註，只有你自己看得到。", login: "登入 ›", ph: "寫下你這一次的理解……", save: "存下", saving: "存著……", edit: "改寫", del: "刪除", delq: "再點一次刪除", his: "歷次", acct: "我的帳號 ›", err: "沒存上，請稍後再試。", none: "這一章還沒寫過。", cancel: "不改了", newer: "改寫後舊的會留著，在“歷次”裡看得到。" }
    : { h: "我的批注", out: "登录后可以在这一章写批注，只有你自己看得到。", login: "登录 ›", ph: "写下你这一次的理解……", save: "存下", saving: "存着……", edit: "改写", del: "删除", delq: "再点一次删除", his: "历次", acct: "我的账号 ›", err: "没存上，请稍后再试。", none: "这一章还没写过。", cancel: "不改了", newer: "改写后旧的会留着，在“历次”里看得到。" };
  function el(t, c, x) { var e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; }
  function api(p, o) { o = o || {}; if (o.body) { o.method = o.method || "POST"; o.headers = { "Content-Type": "application/json" }; o.body = JSON.stringify(o.body); } o.credentials = "same-origin"; return fetch(A + p, o).then(function (r) { return r.json().catch(function () { return { ok: false }; }).then(function (j) { j._st = r.status; return j; }); }); }
  function d10(s) { return String(s || "").slice(0, 10); }
  function group(ns) { var g = {}, o = []; ns.forEach(function (n) { if (!g[n.nid]) { g[n.nid] = []; o.push(n.nid); } g[n.nid].push(n); }); return o.map(function (k) { return g[k]; }); }
  function noteView(vs, onEdit, onDel) {
    var last = vs[vs.length - 1], li = el("li", "pzn");
    li.appendChild(el("p", "pzb", last.body));
    var m = el("p", "pzm"); m.appendChild(el("span", "pzd", d10(last.at)));
    var be = el("button", "pzx", T.edit); be.type = "button"; be.onclick = function () { onEdit(last); }; m.appendChild(be);
    var bd = el("button", "pzx", T.del); bd.type = "button"; bd.onclick = function () { if (bd.dataset.q) onDel(last.nid); else { bd.dataset.q = 1; bd.textContent = T.delq; setTimeout(function () { delete bd.dataset.q; bd.textContent = T.del; }, 4000); } }; m.appendChild(bd);
    li.appendChild(m);
    if (vs.length > 1) { var dt = el("details", "pzh"), sm = el("summary", null, T.his + " " + vs.length); dt.appendChild(sm); vs.slice(0, -1).reverse().forEach(function (v) { var p = el("p", "pzo"); p.appendChild(el("span", "pzd", d10(v.at))); p.appendChild(document.createTextNode(" " + v.body)); dt.appendChild(p); }); li.appendChild(dt); }
    return li;
  }
  // —— 章页 ——
  var F = document.querySelector("figure.yuanwen"), PN = document.querySelector("nav.pn");
  if (F && PN) {
    var box = el("section", "pizhu"); box.id = "pizhu"; box.appendChild(el("h2", null, T.h));
    var body = el("div", "pzbody"); box.appendChild(body);
    var anchor = document.querySelector(".chacts") || PN; anchor.parentNode.insertBefore(box, anchor.nextSibling === PN ? PN : anchor.nextSibling);
    var K = location.pathname, h1 = document.querySelector("h1"), TI = h1 ? Array.prototype.map.call(h1.childNodes, function (n) { return n.textContent.trim(); }).filter(Boolean).join(" ").replace(/\s+/g, " ").slice(0, 120) : "";
    var curNid = "";
    function render(ns) {
      body.innerHTML = "";
      var ul = el("ul", "pzl"), gs = group(ns);
      if (!gs.length) body.appendChild(el("p", "pznone", T.none));
      gs.forEach(function (vs) { ul.appendChild(noteView(vs, function (n) { curNid = n.nid; ta.value = n.body; hint.hidden = false; cx.style.display = ""; ta.focus(); }, function (nid) { api("/notes/" + nid, { method: "DELETE" }).then(load); })); });
      body.appendChild(ul);
      var ta = el("textarea", "pzt"); ta.rows = 3; ta.maxLength = 5000; ta.placeholder = T.ph; body.appendChild(ta);
      var hint = el("p", "pzhint", T.newer); hint.hidden = true; body.appendChild(hint);
      var bar = el("p", "pzbar"), bs = el("button", "btn", T.save); bs.type = "button"; bar.appendChild(bs);
      var cx = el("button", "btn ghost", T.cancel); cx.type = "button"; cx.style.display = "none"; cx.onclick = function () { curNid = ""; ta.value = ""; hint.hidden = true; cx.style.display = "none"; }; bar.appendChild(cx);
      var ac = el("a", "pzacct", T.acct); ac.href = PX + "/zhanghao/"; bar.appendChild(ac); body.appendChild(bar);
      var msg = el("p", "pzmsg"); body.appendChild(msg);
      bs.onclick = function () { var v = ta.value.trim(); if (!v) return; bs.disabled = true; bs.textContent = T.saving; api("/notes", { body: { k: K, t: TI, body: v, nid: curNid } }).then(function (j) { bs.disabled = false; bs.textContent = T.save; if (j.ok) { curNid = ""; load(); } else msg.textContent = j.err || T.err; }, function () { bs.disabled = false; bs.textContent = T.save; msg.textContent = T.err; }); };
    }
    function load() { api("/notes?k=" + encodeURIComponent(K)).then(function (j) { if (j.ok) render(j.notes || []); }); }
    function start() { api("/me").then(function (j) {
      if (j.ok) return load();
      body.innerHTML = ""; var p = el("p", "pzout", T.out + " "); var a = el("a", null, T.login); a.href = PX + "/zhanghao/?r=" + encodeURIComponent(location.pathname); p.appendChild(a); body.appendChild(p);
    }, function () { box.hidden = true; }); }
    // 滚到附近才问账号接口，不看到底的人不多打一次请求
    if (location.hash === "#pizhu" || !("IntersectionObserver" in window)) start();
    else { var io = new IntersectionObserver(function (es) { if (es.some(function (e) { return e.isIntersecting; })) { io.disconnect(); start(); } }, { rootMargin: "600px 0px" }); io.observe(box); }
  }
  // —— 账号页 ——
  var Z = document.getElementById("zhanghao");
  if (Z) {
    var R = new URLSearchParams(location.search).get("r") || "";
    if (!/^\/[\w\-\/.]*$/.test(R)) R = "";
    var L = HZ ? { em: "郵箱", get: "發驗證碼", sent: "驗證碼已發到 {e}，10 分鐘內有效。沒收到請看看垃圾郵件。", code: "6 位驗證碼", go: "登入", hi: "已登入：{e}（{d} 起）", back: "回到剛才那一章 ›", ex: "匯出全部批註", md: "Markdown", js: "JSON", im: "匯入 JSON", imok: "匯入 {n} 條。", out: "退出登入", del: "註銷帳號", delp: "註銷會立刻刪掉帳號和全部批註，不能恢復。請先匯出。確認請輸入本帳號郵箱：", delb: "確認註銷", deld: "帳號已註銷。", all: "我寫過的批註", nn: "還沒寫過批註。到任一章頁底下就能寫。", w: "共 {c} 章、{n} 條" }
      : { em: "邮箱", get: "发验证码", sent: "验证码已发到 {e}，10 分钟内有效。没收到请看看垃圾邮件。", code: "6 位验证码", go: "登录", hi: "已登录：{e}（{d} 起）", back: "回到刚才那一章 ›", ex: "导出全部批注", md: "Markdown", js: "JSON", im: "导入 JSON", imok: "导入 {n} 条。", out: "退出登录", del: "注销账号", delp: "注销会立刻删掉账号和全部批注，不能恢复。请先导出。确认请输入本账号邮箱：", delb: "确认注销", deld: "账号已注销。", all: "我写过的批注", nn: "还没写过批注。到任一章页底下就能写。", w: "共 {c} 章、{n} 条" };
    function form() {
      Z.innerHTML = "";
      var f1 = el("form", "zhf"), i1 = el("input"); i1.type = "email"; i1.required = true; i1.autocomplete = "email"; i1.placeholder = L.em; i1.setAttribute("aria-label", L.em);
      var b1 = el("button", "btn", L.get); f1.appendChild(i1); f1.appendChild(b1); Z.appendChild(f1);
      var f2 = el("form", "zhf"), i2 = el("input"); i2.inputMode = "numeric"; i2.autocomplete = "one-time-code"; i2.maxLength = 6; i2.placeholder = L.code; i2.setAttribute("aria-label", L.code);
      var b2 = el("button", "btn", L.go); f2.appendChild(i2); f2.appendChild(b2); f2.hidden = true; Z.appendChild(f2);
      var msg = el("p", "zhmsg"); Z.appendChild(msg);
      f1.onsubmit = function (e) { e.preventDefault(); b1.disabled = true; api("/code", { body: { email: i1.value } }).then(function (j) { b1.disabled = false; if (j.ok) { msg.textContent = L.sent.replace("{e}", i1.value.trim()); f2.hidden = false; i2.focus(); } else msg.textContent = j.err || "…"; }); };
      f2.onsubmit = function (e) { e.preventDefault(); b2.disabled = true; api("/login", { body: { email: i1.value, code: i2.value } }).then(function (j) { b2.disabled = false; if (j.ok) { if (R) location.href = R + "#pizhu"; else show(); } else msg.textContent = j.err || "…"; }); };
    }
    function show() {
      api("/me").then(function (me) {
        if (!me.ok) return form();
        Z.innerHTML = "";
        Z.appendChild(el("p", "zhhi", L.hi.replace("{e}", me.email).replace("{d}", me.since)));
        if (R) { var bk = el("p"), ba = el("a", null, L.back); ba.href = R + "#pizhu"; bk.appendChild(ba); Z.appendChild(bk); }
        var ex = el("p", "zhex"); ex.appendChild(el("b", null, L.ex + "："));
        [["md", L.md], ["json", L.js]].forEach(function (x) { var a = el("a", "btn ghost", x[1]); a.href = A + "/export" + (x[0] === "md" ? "?fmt=md" : ""); ex.appendChild(a); });
        var lb = el("label", "btn ghost", L.im), fi = el("input"); fi.type = "file"; fi.accept = ".json,application/json"; fi.hidden = true; lb.appendChild(fi); ex.appendChild(lb); Z.appendChild(ex);
        var msg = el("p", "zhmsg"); Z.appendChild(msg);
        fi.onchange = function () { var f = fi.files[0]; if (!f) return; f.text().then(function (t) { var o; try { o = JSON.parse(t); } catch (e) { msg.textContent = "…"; return; } api("/import", { body: o }).then(function (j) { msg.textContent = j.ok ? L.imok.replace("{n}", j.added) : (j.err || "…"); if (j.ok) list(); }); }); };
        var ls = el("section", "zhall"); Z.appendChild(ls);
        function list() {
          api("/notes").then(function (j) {
            ls.innerHTML = ""; ls.appendChild(el("h2", null, L.all));
            var ns = (j && j.notes) || []; if (!ns.length) { ls.appendChild(el("p", null, L.nn)); return; }
            var byK = {}, ks = []; ns.forEach(function (n) { if (!byK[n.k]) { byK[n.k] = []; ks.push(n.k); } byK[n.k].push(n); });
            ls.appendChild(el("p", "note", L.w.replace("{c}", ks.length).replace("{n}", group(ns).length)));
            ks.forEach(function (k) { var vs = byK[k], h = el("h3"), a = el("a", null, (vs[vs.length - 1].t || k)); a.href = PX + k + ".html#pizhu"; h.appendChild(a); ls.appendChild(h); var ul = el("ul", "pzl"); group(vs).forEach(function (g) { ul.appendChild(noteView(g, function () { location.href = PX + k + ".html#pizhu"; }, function (nid) { api("/notes/" + nid, { method: "DELETE" }).then(list); })); }); ls.appendChild(ul); });
          });
        }
        list();
        var ft = el("div", "zhft"), bo = el("button", "btn ghost", L.out); bo.type = "button"; bo.onclick = function () { api("/logout", { method: "POST", body: {} }).then(form); }; ft.appendChild(bo);
        var dd = el("details", "zhdel"), ds = el("summary", null, L.del); dd.appendChild(ds); dd.appendChild(el("p", null, L.delp));
        var di = el("input"); di.type = "email"; di.setAttribute("aria-label", L.em); var db = el("button", "btn", L.delb); db.type = "button";
        db.onclick = function () { api("/delete", { body: { confirm: di.value.trim().toLowerCase() } }).then(function (j) { if (j.ok) { form(); Z.insertBefore(el("p", "zhmsg", L.deld), Z.firstChild); } else msg.textContent = j.err || "…"; }); };
        dd.appendChild(di); dd.appendChild(db); ft.appendChild(dd); Z.appendChild(ft);
      });
    }
    show();
  }
})();
