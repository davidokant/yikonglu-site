#!/usr/bin/env python3
"""视频落地页（/shipin/lunyu-NN/）构建函数。

样页阶段（12-13）：只出一集，不进站点地图、noindex、站内不链。
文字一律取现成数据：章节起点.json（视频号与章起点）、已建好的章页（原文带读音、原页框、白话、一孔之见、视频播放器参数）、
data/xingtu.json（互见、同问异答、书外互见）。本脚本不写一句讲解；缺的项空着，并在 stdout 列出。

用法：python3 tools/shipin.py docs 12 [输出根，默认同 docs]
"""
import html, json, os, re, sys

QIDIAN = "/mnt/project-files/一孔学-内-自媒体/数据/网站素材/_时间/章节起点.json"
REL = {"h": "互见", "q": "同问异答", "b": "书外互见"}


def _cut(s, a, b):
    i = s.find(a)
    if i < 0: return ""
    j = s.find(b, i)
    return s[i:j + len(b)] if j >= 0 else ""


def _strip_zhai(x):
    x = re.sub(r'<(span|small) class="zhai">.*?</\1>', "", x, flags=re.S)
    return x.strip()


def _section_p(s, cls):
    sec = _cut(s, f'<section class="{cls}', "</section>")
    m = re.search(r"<p[^>]*>(.*?)</p>", sec, re.S)
    return _strip_zhai(m.group(1)) if m else ""


def _balanced_div(s, start):
    """从 start 处的 <div 起，取到与之配平的 </div>。"""
    i, depth = start, 0
    for m in re.finditer(r"<div\b|</div>", s[start:]):
        depth += 1 if m.group(0) == "<div" else -1
        if depth == 0: return s[start:start + m.end()]
    return ""


def chapter_parts(docs, url_path):
    s = open(os.path.join(docs, url_path.lstrip("/")), encoding="utf-8").read()
    bq = re.search(r"<blockquote[^>]*>(.*?)</blockquote>", s, re.S)
    ju = "".join(re.findall(r'<span class="ju"[^>]*>.*?</span>(?=<span class="yi"|</blockquote>|<span class="ju")', bq.group(1), re.S)) if bq else ""
    if not ju and bq: ju = re.sub(r'<span class="yi"[^>]*>.*?</span>', "", bq.group(1), flags=re.S)
    ju = re.sub(r'\sid="s\d+"', "", ju)
    i = s.find('<div class="yypane">')
    pane = _balanced_div(s, i) if i >= 0 else ""
    h1 = re.search(r'<h1><span class="no">(.*?)</span>(.*?)</h1>', s)
    vid = re.search(r'<button[^>]*class="vcov[^"]*"[^>]*>', s) or re.search(r'<iframe id="vplayer"[^>]*>', s)
    bl = re.search(r'data-bl="([^"]+)"', s)
    return {
        "ju": ju, "pane": pane,
        "no": h1.group(1) if h1 else "", "title": h1.group(2) if h1 else "",
        "bai": _section_p(s, "sec sec-白"), "ykan": _section_p(s, "gist ykan"),
        "bl": html.unescape(bl.group(1)) if bl else "",
        "vbtn": (re.search(r'<button type="button" class="vcov.*?</button>', s, re.S) or [""])[0] if re.search(r'<button type="button" class="vcov', s) else "",
        "tpl": s,
    }


def relations(docs, c):
    x = json.load(open(os.path.join(docs, "data", "xingtu.json"), encoding="utf-8"))
    ci = {r[0]: i for i, r in enumerate(x["ch"])}
    if c not in ci: return None
    i = ci[c]
    for t in ("q", "h", "b"):  # 同问异答、互见在前，书外互见垫底；各取一条
        for e in x["edges"]:
            if e[2] != t or i not in (e[0], e[1]): continue
            o = e[1] if e[0] == i else e[0]
            if t in ("q", "h") and o < len(x["ch"]):
                r = x["ch"][o]
                return {"rel": REL[t], "text": f"{r[0]}　{r[6]}", "href": r[8], "note": e[3]}
            return {"rel": REL[t], "text": e[3], "href": "", "note": ""}
    return None


def mmss(t):
    return f"{t // 60}:{t % 60:02d}"


def _bv(u):
    m = re.search(r"bvid=(BV\w+)", u or "")
    return m.group(1) if m else ""


def build(docs, nn, out_root=None):
    out_root = out_root or docs
    Q = json.load(open(QIDIAN, encoding="utf-8"))
    key = next((k for k in Q if k.startswith(f"论语重做-{int(nn):02d}-")), None)
    if not key: raise SystemExit(f"章节起点.json 无 论语重做-{nn}")
    ent, ep = Q[key], key.split("-", 2)[2]
    yt, starts = ent.get("youtube", ""), ent.get("starts", {})
    lun = json.load(open(os.path.join(docs, "data", "xingtu.json"), encoding="utf-8"))["ch"]
    href = {r[0]: r[8] for r in lun}
    missing, blocks, tpl, bl0, vb0 = [], [], None, "", ""
    cs = sorted(starts, key=lambda c: [int(v) for v in c.split(".")])
    for c in cs:
        p = chapter_parts(docs, href[c] if href[c].endswith(".html") else href[c] + "index.html")
        tpl = tpl or p["tpl"]
        if not bl0 and p["bl"]: bl0 = p["bl"]
        if not vb0 and p["vbtn"]: vb0 = p["vbtn"]
        t = starts[c]
        rel = relations(docs, c)
        for k, nm in (("ju", "原文"), ("pane", "原页框"), ("bai", "白话"), ("ykan", "一孔之见")):
            if not p[k]: missing.append(f"{c} 缺{nm}")
        if not rel: missing.append(f"{c} 无相关或相反的一章（互见、同问异答、书外互见都没有）")
        b = [f'<section class="spch" id="c{c}"><h2><span class="no">{p["no"]}</span>{p["title"]}</h2>',
             '<div class="dzgrid"><div>',
             f'<blockquote class="spyw" lang="zh-Hans">{p["ju"]}</blockquote>' if p["ju"] else "",
             f'<p class="spbai">{p["bai"]}</p>' if p["bai"] else "",
             '<p class="spgo">'
             + (f'<span class="sptw">这段在视频第 {mmss(t)}：</span><a class="spt" data-p="yt" href="https://www.youtube.com/watch?v={yt}&amp;t={t}s" data-t="{t}">YouTube ›</a>' if yt else "")
             + (f'<a class="spt" data-p="bl" href="https://www.bilibili.com/video/{_bv(bl0)}/?t={t}" data-t="{t}">哔哩哔哩 ›</a>' if _bv(bl0) else "")  # 12-14 全站审查第二批 G04：每段两个平台都给带时间的链接（同一定版片，秒数相同）
             + f'<a href="{href[c]}#s1">读整章 ›</a></p>',
             "</div>", p["pane"], "</div>"]
        if p["ykan"]: b.append(f'<div class="spykan"><p>{p["ykan"]}</p></div>')
        if rel:
            tx = f'<a href="{rel["href"]}">{html.escape(rel["text"])}</a>' if rel["href"] else html.escape(rel["text"])
            b.append(f'<p class="sprel"><b>{rel["rel"]}</b>{tx}</p>')
        b.append("</section>")
        blocks.append("".join(b))
    rng = f"{cs[0]}—{cs[-1]}" if len(cs) > 1 else cs[0]
    WJ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shipin_wenju.json")
    wq = (json.load(open(WJ, encoding="utf-8")) if os.path.exists(WJ) else {}).get(f"论语重做-{int(nn):02d}", "")
    if not wq: missing.append(f"集名后的“本集问的问题”：tools/shipin_wenju.json 无键 论语重做-{int(nn):02d}，暂空")
    vb = re.sub(r'\sid="vcov"', "", vb0) if vb0 else (f'<button type="button" class="vcov noimg" data-yt="https://www.youtube-nocookie.com/embed/{yt}"><span class="vplay" aria-hidden="true"></span></button>' if yt else "")
    if not vb: missing.append("视频：无 YouTube 号")
    vsec = (f'<section class="video" id="kan"><h2><i>看</i>看视频</h2><div class="vid">{vb}</div>'
            + '<p class="vlinks">' + (f'<a href="https://www.youtube.com/watch?v={yt}">YouTube</a>' if yt else "")
            + (f'<button type="button" id="vswap" class="vswap">播放不了？换哔哩哔哩</button>' if bl0 else "") + "</p></section>")
    main = (f'<main class="wrap chapter shipin"><article><header class="sphead"><p class="crumb">视频 › 论语重做</p>'
            f'<h1><span class="no">论语 {rng}</span>{html.escape(ep)}</h1><a class="spkan" href="#kan">看视频 ›</a>' + (f'<p class="spq">{html.escape(wq)}</p>' if wq else "") + '</header>'
            + "".join(blocks) + vsec
            + '<section class="spfoot"><div id="spxd"></div>'
            '<p><a href="/kanwu.html">勘误 ›</a>　<a href="/about.html#wen">来信指错 ›</a></p>'
            f'<p class="spcite"><b>引用这一页</b>一孔录. 论语重做·{html.escape(ep)}（{rng}）[EB/OL]. (2026-12-13)[<span class="spd"></span>]. https://yikonglu.com/shipin/lunyu-{int(nn):02d}/.</p></section>'
            "</article></main>")
    js = r"""<script>(function(){
var d=new Date();document.querySelector('.spd').textContent=d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2);
try{var S=JSON.parse(localStorage.getItem('yk_xd')||'{}'),b=S.b&&S.b.lunyu,L=b&&(b.cur||b.last);if(L&&L.p){var a=document.createElement('a');a.className='btn';a.href=L.p;a.textContent='接着读 '+(L.c||'')+' '+(L.ti||'')+' →';document.getElementById('spxd').appendChild(a)}}catch(e){}
var V=document.querySelector('#kan .vcov');
function useBl(){var z='';try{z=Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch(e){}var cn=/^Asia\/(Shanghai|Chongqing|Chungking|Harbin|Urumqi|Kashgar)$|^PRC$/.test(z),k='';try{k=localStorage.getItem('yk_vp')||''}catch(e){}return k?k==='bl':cn}
function src(base,bl,t){var u=base.replace(/([?&])(start|t|autoplay)=[^&]*/g,'$1').replace(/[?&]+$/,'').replace(/\?&/,'?');return u+(u.indexOf('?')<0?'?':'&')+(bl?'autoplay=1&t=':'autoplay=1&start=')+(t||0)}
function play(t,pl){var f=document.getElementById('vplayer');if(f){var bl=pl?pl==='bl'&&!!f.dataset.bl:/bilibili/.test(f.src);f.src=src(bl?f.dataset.bl:f.dataset.yt,bl,t);return}if(!V)return;var bl2=!!V.dataset.bl&&(pl?pl==='bl':useBl());f=document.createElement('iframe');f.id='vplayer';f.allowFullscreen=true;f.setAttribute('allow','autoplay; fullscreen');f.dataset.yt=V.dataset.yt||'';f.dataset.bl=V.dataset.bl||'';f.src=src(bl2?f.dataset.bl:f.dataset.yt,bl2,t);V.replaceWith(f);V=null}
if(V)V.addEventListener('click',function(){play(0)});
var W=document.getElementById('vswap');if(W){if(useBl())W.textContent='播放不了？换 YouTube';W.addEventListener('click',function(){var nb=!useBl();try{localStorage.setItem('yk_vp',nb?'bl':'yt')}catch(e){}W.textContent=nb?'播放不了？换 YouTube':'播放不了？换哔哩哔哩';var f=document.getElementById('vplayer');if(f)f.src=src(nb?f.dataset.bl:f.dataset.yt,nb,0);if(window.ykSpMk)window.ykSpMk()})}
function mk(){var b=useBl();window.ykSpMk=mk;document.querySelectorAll('a.spt').forEach(function(a){a.classList.toggle('cur',(a.dataset.p==='bl')===b)})}mk();
document.querySelectorAll('a.spt').forEach(function(a){a.addEventListener('click',function(e){if(e.ctrlKey||e.metaKey||e.shiftKey)return;e.preventDefault();try{localStorage.setItem('yk_vp',a.dataset.p)}catch(x){}mk();if(W)W.textContent=a.dataset.p==='bl'?'播放不了？换 YouTube':'播放不了？换哔哩哔哩';document.getElementById('kan').scrollIntoView({behavior:'smooth'});play(+a.dataset.t,a.dataset.p)})})
})();</script>"""
    css = ("<style>.shipin .sphead{display:flex;flex-wrap:wrap;align-items:baseline;gap:8px 16px;margin:8px 0 20px}.shipin .sphead .crumb{flex-basis:100%;margin:0}.shipin .sphead h1{margin:0;flex:1}.shipin .sphead h1 .no{display:block;font-size:.5em;color:var(--mute);font-weight:400;letter-spacing:.04em}"
           ".shipin .spch{margin:28px 0;padding-top:20px;border-top:1px solid var(--line)}.shipin .spch h2{font-size:1.2rem}.shipin .spch h2 .no{color:var(--mute);font-weight:400;margin-right:.6em;font-size:.85em}"
           ".shipin .spgo .sptw{color:var(--mute);margin-right:.3em}.shipin .spgo a.spt{margin-right:12px}.shipin .spgo a.spt.cur{font-weight:600}"
           ".shipin .spyw{font-size:1.25rem;line-height:2.1;margin:0 0 10px;border:0;padding:0}.shipin .spbai{color:var(--fg);margin:0 0 8px}.shipin .spgo a{margin-right:16px}"
           ".shipin .spykan{background:var(--stage,#f3f3ef);padding:10px 14px;margin:12px 0}.shipin .sprel b{font-weight:400;color:var(--mute);margin-right:.6em}.shipin .spcite b{display:block;font-weight:400;color:var(--mute)}"
           ".shipin .spfoot{margin-top:28px;padding-top:16px;border-top:1px solid var(--line)}"
           ".shipin .spch .dzgrid{display:block}.shipin .spch .yypane,.shipin .spch .yypane:has(.yyp ~ .yyp){position:static;max-height:none;overflow:visible;box-shadow:none;display:flex;flex-direction:row-reverse;justify-content:center;gap:10px;padding:8px;margin:12px 0}"
           ".shipin .spch .yypane .yyp,.shipin .spch .yypane .yyp:first-of-type,.shipin .spch .yypane .yyp:last-of-type{margin:0;flex:0 1 auto;min-width:0}"
           ".shipin .spch .yypane .yyp svg{display:block;height:auto;width:100%;max-height:80vh}"
           "@media (min-width:900px){.shipin .spch .dzgrid{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:24px;align-items:start}.shipin .spch .yypane .yyp svg{width:auto;height:min(80vh,900px)}.shipin .spch .yypane{margin:0}}"
           "@media (max-width:899px){.shipin .spch .yypane:has(.yyp ~ .yyp) .yyp{flex:1 1 0}}"
           ".shipin .spq{flex-basis:100%;margin:0;color:var(--mute)}.shipin .spch .yypane rect.hl{fill:rgba(168,49,28,.08);stroke:var(--zhu);stroke-width:6;opacity:1}</style>")
    page = tpl
    page = re.sub(r"<title>.*?</title>", f"<title>论语重做 · {html.escape(ep)}（{rng}）｜一孔录</title>", page, count=1, flags=re.S)
    page = re.sub(r'<meta name="robots"[^>]*>', "", page)
    page = page.replace("<head>", '<head><meta name="robots" content="noindex,follow">', 1)
    page = re.sub(r'<link rel="canonical"[^>]*>', f'<link rel="canonical" href="https://yikonglu.com/shipin/lunyu-{int(nn):02d}/">', page, count=1)
    page = re.sub(r'<link rel="alternate" hreflang[^>]*>', "", page)
    page = re.sub(r'<script type="application/ld\+json">.*?</script>', "", page, flags=re.S)
    hs = page.find('<div class="chhead'); he = page.find("<main")
    if hs >= 0 and he > hs: page = page[:hs] + page[he:]
    ms, me = page.find("<main"), page.find("</main>") + len("</main>")
    page = page[:ms] + css + main + js + page[me:]
    page = re.sub(r'<script src="/assets/xudu\.js[^"]*"[^>]*></script>', "", page)
    od = os.path.join(out_root, "shipin", f"lunyu-{int(nn):02d}")
    os.makedirs(od, exist_ok=True)
    open(os.path.join(od, "index.html"), "w", encoding="utf-8").write(page)
    return od, missing


def build_all(docs):
    """建站时调用：章节起点.json 里每个带 YouTube 号的“论语重做-NN-”键出一页；各章页视频块加一行“本集落地页 ›”（只简体）。"""
    Q = json.load(open(QIDIAN, encoding="utf-8"))
    out = []
    for key in sorted(k for k in Q if re.match(r"论语重做-\d+-", k) and Q[k].get("youtube") and Q[k].get("starts")):
        nn = int(key.split("-")[1])
        od, miss = build(docs, nn)
        out.append((nn, miss))
        href = {r[0]: r[8] for r in json.load(open(os.path.join(docs, "data", "xingtu.json"), encoding="utf-8"))["ch"]}
        for c in Q[key]["starts"]:
            fp = os.path.join(docs, href[c].lstrip("/"))
            if not os.path.exists(fp): continue
            t = open(fp, encoding="utf-8").read()
            if "class=\"vland\"" in t or '<p class="vlinks">' not in t: continue
            t = t.replace('<p class="vlinks">', f'<p class="vlinks"><a class="vland" href="/shipin/lunyu-{nn:02d}/">本集落地页 ›</a>', 1)
            open(fp, "w", encoding="utf-8").write(t)
    return out


if __name__ == "__main__":
    docs, nn = sys.argv[1], sys.argv[2]
    od, miss = build(docs, nn, sys.argv[3] if len(sys.argv) > 3 else None)
    print("出页", od)
    for m in miss: print("缺：", m)
