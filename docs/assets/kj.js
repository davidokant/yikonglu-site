/* 首页“开卷”（12-11 主人点卡选甲）：左边原页逐字朱框，右边录文拼音同步；点书名换书不跳页。
   由样张 yk.js 的 PageView、Reader 改来，纯 2D。首屏的原页、录文、白话都已写在 HTML 里，这里只接管动作。 */
(function () {
  var D = document, $ = function (i) { return D.getElementById(i); };
  var cfg = $('kjd'); if (!cfg) return;
  cfg = JSON.parse(cfg.textContent);
  var U = cfg.u, NS = 'http://www.w3.org/2000/svg';
  var PU = /[，。：；？！、“”‘’「」『』《》（）—…·〔〕\[\]\s]/;
  var RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
  var host = $('kjpg'), svg = host.querySelector('svg'), img = svg.querySelector('image'), gt = svg.querySelector('.kjt'), cur = svg.querySelector('.kjcur');
  var gh = D.createElementNS(NS, 'g'); svg.appendChild(gh);
  // 12-13 主人：放大不是局部放大镜，是整张原页推近、把当前字移到画面中心（镜头推拉）。只换 viewBox，图是同一张
  var ZM = 2.6;
  var tv = null;
  var tx = $('kjtx'), bh = $('kjbh'), zi = $('kjzi'), play = $('kjplay'), bar = $('kjshu');
  var it = null, ch = [], vb = null, raf = 0, af = 0, tmr = 0, k = -1, playing = false, au = null, mob = false, data = null;
  function el(n, a, p) { var e = D.createElementNS(NS, n); for (var x in a) e.setAttribute(x, a[x]); if (p) p.appendChild(e); return e; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function flat(o) {
    var r = [];
    o.ss.forEach(function (s, si) { var i = 0; Array.from(s.x).forEach(function (c) { if (PU.test(c)) return; r.push({ s: si, c: c, p: s.p[i], b: s.z ? s.z[i] : null, t: s.t ? s.t[i] : null }); i++; }); });
    return r;
  }
  // 取景：电脑整页；手机近景窗，跟着朱框走
  function win(j) {
    var r = host.getBoundingClientRect(), ar = (r.width || 3) / (r.height || 4), c = ch[j] || ch[0], b = c && c.b, w, h, x, y;
    if (!mob) return [0, 0, it.W, it.H];
    if (!b) { var q = it.ss[0].bb; w = Math.min(it.W, q[2] + 60); h = w / ar; return [Math.max(0, q[0] + q[2] / 2 - w / 2), Math.max(0, q[1] - 10), w, h]; }
    w = Math.min(it.W, b[2] * 4.2); h = w / ar;
    x = Math.max(0, Math.min(it.W - w, b[0] + b[2] / 2 - w / 2));
    y = Math.max(0, Math.min(Math.max(0, it.H - h), b[1] + b[3] / 2 - h / 2));
    return [x, y, w, h];
  }
  function to(v, jump) {
    cancelAnimationFrame(raf); var f = vb; tv = v;
    if (jump || RM || !f) { vb = v; svg.setAttribute('viewBox', v.join(' ')); return; }
    var t0 = performance.now();
    (function st(n) { var p = Math.min(1, (n - t0) / 420), e = p < .5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2; vb = f.map(function (a, i) { return a + (v[i] - a) * e; }); svg.setAttribute('viewBox', vb.join(' ')); if (p < 1) raf = requestAnimationFrame(st); })(t0);
  }
  function box(j) {
    var c = ch[j];
    if (!c || !c.b) { cur.setAttribute('visibility', 'hidden'); if (vb && it) to(win(0)); return; }
    cur.setAttribute('x', c.b[0]); cur.setAttribute('y', c.b[1]); cur.setAttribute('width', c.b[2]); cur.setAttribute('height', c.b[3]); cur.setAttribute('visibility', 'visible');
    if (mob && vb) { var b = c.b; if (b[1] < vb[1] || b[1] + b[3] > vb[1] + vb[3] * .86 || b[0] < vb[0] || b[0] + b[2] > vb[0] + vb[2]) to(win(j)); }
    else if (!mob) to(cam(c.b));
  }
  // 电脑：整页推近 ZM 倍，字心对准画面中心（贴边的字也居中，四周露纸色）
  function cam(b) {
    var r = host.getBoundingClientRect(), ar = (r.width || 3) / (r.height || 4), w = Math.min(it.W, it.H * ar) / ZM, h = w / ar;
    return [b[0] + b[2] / 2 - w / 2, b[1] + b[3] / 2 - h / 2, w, h];
  }
  function mark(j) {
    var c = ch[j], si = c ? c.s : -1;
    Array.prototype.forEach.call(tx.querySelectorAll('ruby'), function (r, i) { r.classList.toggle('on', i === j); });
    Array.prototype.forEach.call(tx.querySelectorAll('.kjs'), function (s) { s.classList.toggle('act', +s.dataset.s === si); });
    Array.prototype.forEach.call(bh.children, function (s) { s.classList.toggle('act', si < 0 || s.dataset.s === 'a' || +s.dataset.s === si); });
  }
  function show(j, info) {
    k = j; box(j); mark(j);
    if (info && ch[j]) zi.innerHTML = '<b>' + esc(ch[j].c) + '</b><i>' + esc(ch[j].p) + '</i>' + esc(it.s);
  }
  function lab() { if (!it) return; play.lastChild.textContent = playing ? U.stop : (it.a ? U.play : U.walk); }
  function stop() { clearTimeout(tmr); cancelAnimationFrame(af); if (au) au.pause(); playing = false; lab(); }
  function end() { playing = false; box(-1); mark(-1); k = -1; lab(); }
  // 无声走一遍：每字一拍
  function run() {
    stop(); if (RM) return; playing = true; lab(); var j = 0;
    (function nx() { if (j >= ch.length) { end(); return; } show(j++, false); tmr = setTimeout(nx, 260); })();
  }
  // 有逐字朗读时间的：点了才取音频，照朗读的节奏走
  function audio() {
    if (playing) { stop(); return; }
    if (!it.a || !ch[0].t) { run(); return; }
    stop(); if (!au || au.dataset.u !== it.a) { au = new Audio(it.a); au.dataset.u = it.a; au.preload = 'auto'; }
    au.currentTime = 0; playing = true; lab();
    au.onended = end;
    au.play().then(function () {
      (function tick() { if (!playing) return; var t = au.currentTime, j = -1; for (var i = 0; i < ch.length; i++) if (t >= ch[i].t[0]) j = i; if (j !== k && j >= 0) show(j, false); af = requestAnimationFrame(tick); })();
    }, function () { run(); });
  }
  function setItem(o, draw) {
    stop(); it = o; ch = flat(o); k = -1;
    if (draw) {
      img.setAttribute('href', o.g); img.setAttribute('width', o.W); img.setAttribute('height', o.H);
      svg.setAttribute('aria-label', o.al || '');
      gt.textContent = '';
      o.ss.forEach(function (s) {
        if (s.q) { el('polygon', { 'class': 'kjq', points: s.q }, gt); return; }
        var run = null;
        s.z.forEach(function (b) { if (run && run[0] === b[0] && b[1] - (run[1] + run[3]) < b[3] * .6 && b[1] > run[1]) run[3] = b[1] + b[3] - run[1]; else { if (run) el('rect', { x: run[0], y: run[1], width: run[2], height: run[3] }, gt); run = b.slice(); } });
        if (run) el('rect', { x: run[0], y: run[1], width: run[2], height: run[3] }, gt);
      });
      var j = 0, h = '';
      o.ss.forEach(function (s, si) {
        var i = 0, y = '';
        Array.from(s.x).forEach(function (c) { if (PU.test(c)) { y += '<span class="pu">' + esc(c) + '</span>'; return; } y += '<ruby data-k="' + (j++) + '">' + esc(c) + '<rt>' + esc(s.p[i++]) + '</rt></ruby>'; });
        h += '<p class="kjs" data-s="' + si + '">' + y + '</p>';
      });
      tx.innerHTML = h;
      bh.innerHTML = o.tr ? '<span data-s="a">' + esc(o.tr) + '</span>' : o.ss.map(function (s, i) { return '<span data-s="' + i + '">' + esc(s.y || '') + '</span>'; }).join('');
      $('kjr').textContent = o.r; $('kjs').textContent = o.s; $('kjgo').href = o.u;
      zi.textContent = U.hint;
    }
    gh.textContent = '';
    ch.forEach(function (c, j) { if (!c.b) return; var r = el('rect', { 'class': 'kjhit', x: c.b[0], y: c.b[1], width: c.b[2], height: c.b[3] }, gh); r.addEventListener('click', function () { stop(); show(j, true); }); });
    vb = null; to(win(0), true); box(-1); mark(-1); lab();
  }
  function pick(id, a) {
    var go = function () {
      var o = data.filter(function (x) { return x.i === id; })[0]; if (!o) { location.href = a.href; return; }
      Array.prototype.forEach.call(bar.querySelectorAll('a[data-i]'), function (b) { var on = b.dataset.i === id; b.classList.toggle('on', on); if (on) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current'); });
      $('kjml').href = a.href;
      setItem(o, true); if (!RM) tmr = setTimeout(run, 350);
    };
    if (data) go(); else fetch(cfg.j).then(function (r) { return r.json(); }).then(function (d) { data = d; go(); }, function () { location.href = a.href; });
  }
  // 起手
  D.documentElement.classList.add('kjjs');
  mob = matchMedia('(max-width:760px)').matches;
  setItem(cfg.d, false);
  tx.addEventListener('click', function (e) { var r = e.target.closest('ruby'); if (!r) return; stop(); show(+r.dataset.k, true); });
  play.addEventListener('click', function () { audio(); });
  // 12-14 全站审查第三批 D04：点到注文字或空白，清掉上一个字的读音，不留旧字（手机也清，只是不动镜头）
  svg.addEventListener('click', function (e) { if (e.target.classList.contains('kjhit')) return; stop(); k = -1; if (mob) cur.setAttribute('visibility', 'hidden'); else box(-1); mark(-1); zi.textContent = U.hint; });
  $('kjcite').addEventListener('click', function () {
    var t = it.ss.map(function (s) { return s.x; }).join('').replace(/[。，；：]$/, '');
    var q = U.cite.replace('{b}', it.b).replace('{r}', it.r.replace(it.b, '').replace(/^[\s·]+/, '')).replace('{t}', t).replace('{s}', it.s).replace('{u}', 'https://yikonglu.com' + it.u);
    var ok = function () { zi.textContent = U.ok + q; }, no = function () { zi.textContent = U.no + q; };
    try { navigator.clipboard.writeText(q).then(ok, no); } catch (e) { no(); }
  });
  if (bar) bar.addEventListener('click', function (e) {
    var a = e.target.closest('a[data-i]'); if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault(); pick(a.dataset.i, a);
  });
  // 今日《论语》：首屏下面年历模块取好课后，把章号带上来
  D.addEventListener('ykmeiri', function () { var M = $('meiri'), a = $('kjtd'); if (!M || !a) return; var c = M.getAttribute('data-c'), h = M.querySelector('.mc'); if (c && h) { a.href = h.href; a.querySelector('b').textContent = c; } });
  // 今日《论语》直链今天那一章（按年历表取；章页按来路自动进日课模式）
  (function () { var a = $('kjtd'); if (!a || !window.fetch) return; var HT = location.pathname.indexOf('/zh-hant/') === 0, PF = ((location.pathname.match(/^\/[a-z-]+\//) || [''])[0]).replace(/\/$/, '');
    fetch('/data/nianli-' + (HT ? 'zh-Hant' : 'zh-Hans') + '.json').then(function (r) { return r.json(); }).then(function (J) { var t = new Date(Date.now() + 288e5), e = J[(t.getUTCMonth() + 1) + '-' + t.getUTCDate()]; if (!e || !e[2]) return; a.href = PF + e[2]; var b = a.querySelector('b'), cs = (e[6] || e[1]).split(' '); if (b) b.textContent = cs[0] + (cs.length > 1 ? '—' + cs[cs.length - 1] : ''); }).catch(function () {}); })();
  // 接着读：本机阅读记录（xudu.js 记在 yk_xd），有就在首屏给一条
  try { var X = JSON.parse(localStorage.getItem('yk_xd') || 'null'), L = null; var RC = null; for (var b in (X && X.b) || {}) { var l = X.b[b].cur || X.b[b].last; if (l && l.p && (!L || l.ts > L.ts)) { L = l; RC = (X.b[b].recent || [])[0] || null; } }
    if (L) { var xa = $('kjxd'); xa.href = L.p; xa.innerHTML = esc(U.xd) + '<b>' + esc(L.no || '') + '</b>' + esc(L.ti || '') + ' →'; xa.hidden = false; var sm = null; if (RC && RC.p !== L.p) { var rc = document.createElement('a'); rc.className = 'kjrc'; rc.href = RC.p; rc.textContent = (/hant/i.test(document.documentElement.lang) ? '最近看過：' : /^zh/.test(document.documentElement.lang) ? '最近看过：' : 'Recently viewed: ') + (RC.c || '') + ' ' + (RC.ti || '') + ' ›'; var sm = document.createElement('small'); sm.className = 'kjrcw'; sm.appendChild(rc); } var ka = document.querySelector('.kjact'); if (ka) { ka.parentNode.insertBefore(xa, ka.nextSibling); xa.className = 'kjxd kjxdtop'; } if (sm) xa.parentNode.insertBefore(sm, xa.nextSibling); } } catch (e) { }
  // 进页自动走第一句一遍，然后停；读者一碰就停
  var tch = function () { if (playing && !au) { stop(); k = -1; box(-1); mark(-1); } };
  ['pointerdown', 'keydown', 'wheel', 'touchstart'].forEach(function (ev) { addEventListener(ev, tch, { once: true, passive: true }); });
  if (!RM) tmr = setTimeout(function () { var n = ch.filter(function (c) { return c.s === 0; }).length, j = 0; playing = true;  /* 自动演示不改按钮字，免得版面跳 */ (function nx() { if (!playing) return; if (j >= n) { end(); return; } show(j++, false); tmr = setTimeout(nx, 260); })(); }, 900);
})();
