"""视频总页 /shipin/、首页当日一课数据、原页封面（2027-01-02 主人点卡“照样张全做”，改法单在 评审/2027-01-02-首页视频入口/）。
建站时在翻读索引之后、外壳之前跑 run(outdir)：集从建好的章页里认（章页挂了哪一集就列哪一集），名字和分钟在 shipin_ji.json。
每批建站前先跑  python3 tools/shipinye.py cha  ：逐集问 YouTube 放不放得出来，把打不开的记进“打不开”，顺带给新集取名。
打不开又没有哔哩哔哩号的，不列，章页的视频块也拿掉；有哔哩哔哩号的只放哔哩哔哩。"""
import datetime
import html
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
JI = os.path.join(HERE, "shipin_ji.json")
BOOKS = (("lunyu", "论语"), ("daodejing", "道德经"))
HAN = re.compile("[\u2e80-\u2fdf\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]")
e = html.escape
VIDEO = re.compile(r'<section class="video"[^>]*>.*?</section>', re.S)


def qt(t):
    return ' class="fy-qt"' if t.startswith("“") else ""


def mmss(t):
    return f"{t // 60}:{t % 60:02d}"


def locate(s, phrase):
    """在章页逐字框里找一句话，回 (页号, 图址, 宽, 高, [每栏的框 x0,y0,x1,y1], 字高, 找准没有)。找不着就用开头六个字。"""
    m, h = re.search(r'class="zjkj">(.*?)</script>', s, re.S), re.search(r'class="shdata">(.*?)</script>', s, re.S)
    if not m or not h: return None
    z, txt = json.loads(m[1]).get("z"), "".join(HAN.findall(json.loads(h[1])["y"])).replace("脩", "修")
    if not z: return None
    p = "".join(HAN.findall(phrase)).replace("脩", "修")
    at, hit = -1, False
    for k in (len(p), 12, 6):
        if p and len(txt) == len(z):
            at = txt.find(p[:k])
            if at >= 0: p, hit = p[:k], True; break
    run = [b for b in (z[at:at + len(p)] if hit else z[:6]) if b and b[3]]
    if not run: return None
    run = [b for b in run if b[0] == run[0][0]]
    a = re.search(r'<a class="yyp" href="(https://img\.yikonglu\.com/[^"]+)"[^>]*data-p="' + re.escape(run[0][0]) + r'"><svg viewBox="([^"]+)"', s)
    if not a: return None
    x0, y0, w, hh = map(float, a[2].split())
    if x0 or y0: return None
    cols = []
    for b in run:
        if cols and abs(b[1] - cols[-1][-1][1]) < b[3] * .6: cols[-1].append(b)
        else: cols.append([b])
    rects = [[round(min(b[1] for b in c) - 7), round(min(b[2] for b in c) - 7), round(max(b[1] + b[3] for b in c) + 7), round(max(b[2] + b[4] for b in c) + 7)] for c in cols]
    return run[0][0], a[1], round(w), round(hh), rects, sorted(b[4] for b in run)[len(run) // 2], hit


def lead(rects, size):
    """头一栏只剩一两个字（落在栏底）时，改看后面字最多的那一栏。"""
    tall = [r[3] - r[1] for r in rects]
    return 0 if tall[0] > size * 2.6 else tall.index(max(tall))


def crop(w, h, rects, size, ratio, rows):
    """裁一块 ratio 宽高比、约 rows 个字高的图，头一栏的框放在偏右的上方。"""
    rects = rects[lead(rects, size):]
    ch = size * rows
    cw = ch * ratio
    if cw > w: cw, ch = w, w / ratio
    r = rects[0]
    cx = (r[0] + r[2]) / 2
    last = rects[-1][0]
    x = cx - cw * .55 if len(rects) == 1 else (min(r[0] for r in rects) + r[2]) / 2 - cw / 2 if r[2] - last < cw * .95 else r[2] + size * .6 - cw
    return [round(max(0, min(w - cw, x))), round(max(0, min(h - ch, r[1] - size * .4))), round(cw), round(ch)]


def chapters(out):
    idx = {}
    for b, _ in BOOKS:
        for pi, p in enumerate(json.load(open(os.path.join(out, "data", "fy", b + ".json"), encoding="utf-8"))["pians"], 1):
            for n, c in enumerate(p["chapters"], 1):
                no = re.search(r"/(\d+)\.html$", c["url"])[1]
                idx[c["url"]] = (b, f"{pi}.{n}" if b == "lunyu" else no, p["name"] if b == "lunyu" else "道经" if n < 38 else "德经")
    return idx


def strip_dead(out, dead, ji):
    """各语种章页：放不出来的集，没有哔哩哔哩号就拿掉整个视频块，有就只留哔哩哔哩。
    章页没写哔哩哔哩号的，简体页从 shipin_ji.json 补（外文、繁体读者多在海外，嵌进去也放不出来，照旧拿掉）。"""
    n = k = 0
    for root in os.listdir(out):
        for b, _ in BOOKS:
            base = os.path.join(out, b if root == b else os.path.join(root, b))
            if root != b and not (re.fullmatch(r"[a-z]{2}(-[a-z]+)?", root) and os.path.isdir(base)): continue
            for d, _, fs in os.walk(base):
                for f in fs:
                    if not f.endswith(".html"): continue
                    fp = os.path.join(d, f)
                    t = open(fp, encoding="utf-8").read()
                    if "/embed/" not in t: continue
                    def one(m):
                        nonlocal n, k
                        y = re.search(r"/embed/([\w-]{11})", m[0])
                        if not y or y[1] not in dead: return m[0]
                        bl = re.search(r'data-bl="([^"]+)"', m[0])
                        bv = (ji.get(y[1]) or {}).get("bv")
                        if not bl and bv and root == b:
                            m = re.search(r".*", re.sub(r'(<p class="vlinks">.*?)</p>', rf'\1<a href="https://www.bilibili.com/video/{bv}">哔哩哔哩</a></p>', m[0].replace('data-bl=""', f'data-bl="https://player.bilibili.com/player.html?bvid={bv}&amp;page=1&amp;high_quality=1&amp;danmaku=0&amp;autoplay=0"'), count=1, flags=re.S), re.S)
                            bl = re.search(r'data-bl="([^"]+)"', m[0])
                        if not bl or not bl[1]: n += 1; return ""
                        k += 1
                        v = re.sub(r'data-yt="[^"]*"', f'data-yt="{bl[1]}" data-only="bl"', m[0], count=1)
                        v = re.sub(r'<a href="https://www\.youtube\.com/watch[^>]*>YouTube</a>', "", v)
                        return re.sub(r'<button type="button" id="vswap".*?</button>', "", v, flags=re.S)
                    t2 = VIDEO.sub(one, t)
                    if t2 != t: open(fp, "w", encoding="utf-8").write(t2)
    return n, k


def episodes(out, idx, J, warn):
    """从简体章页认集：{YouTube 号: 集}。定时还没到的不算。"""
    now, eps, seen = datetime.datetime.now(datetime.timezone.utc), {}, {}
    for u, (b, no, pian) in idx.items():
        s = open(os.path.join(out, u[1:]), encoding="utf-8").read()
        m = VIDEO.search(s)
        v = m and re.search(r"/(?:embed/([\w-]{11})|player\.html\?bvid=(BV\w+))[^\"]*", m[0])
        if not v: continue
        pub = re.search(r'data-pub="([^"]+)"', m[0])
        if pub and datetime.datetime.fromisoformat(pub[1]) > now: continue
        st = re.search(r"[?&;](?:start|t)=(\d+)", v[0])
        bv = re.search(r"bvid=(BV\w+)|bilibili\.com/video/(BV\w+)", m[0])
        y = v[1] or next((k for k, j in J["集"].items() if j.get("bv") == v[2]), v[2])
        name = J["集"].get(y)
        if not name:
            warn(f"  视频总页：{u} 挂的 {y} 在 shipin_ji.json 里没有名字，先跑 shipinye.py cha")
            continue
        q = eps.setdefault(y, dict(name, y=y if v[1] else "", bv=next((x for x in (bv.groups() if bv else ()) if x), ""), g=pian, c=[], u=u))
        q["c"].append(no)
        t2 = s.replace(m[0], re.sub(r'(<button type="button" class="vcov[^>]*?) data-ti="', lambda q: f'{q[1]} data-t="{e(q_t)}" data-ti="', m[0], count=1), 1) if (q_t := name["t"]) and ' data-t="' not in m[0] else s
        if t2 != s: open(os.path.join(out, u[1:]), "w", encoding="utf-8").write(t2)
        seen[u] = (y, int(st[1]) if st else 0)
    return eps, seen


def label(x):
    if x["b"] == "论语":
        return f"论语·{x['g'].split('第')[0]} " + (x["c"][0] + ("—" + x["c"][-1] if len(x["c"]) > 1 else ""))
    return "道德经 第 " + "、".join(x["c"]) + " 章"


def covers(out, img, eps):
    """封面从原页裁出这一集讲的那一行，加朱框。"""
    from PIL import Image, ImageDraw
    od = os.path.join(out, "assets", "shipin")
    os.makedirs(od, exist_ok=True)
    def one(x):
        ph = x.get("p") or (re.findall(r"“(.+?)”", x["t"]) or [x["t"].split("，")[0]])[0]
        best = None
        for c in x["u_"]:
            r = locate(open(os.path.join(out, c[1:]), encoding="utf-8").read(), ph)
            if r and (best is None or r[6] and not best[6]): best = r
            if best and best[6]: break
        if not best: return x, "没有逐字框"
        pid, src, w, h, rects, size, hit = best
        im = Image.open(os.path.join(img, src.split("com/")[1].split("?")[0])).convert("RGB")
        k = im.size[0] / w
        r = rects[lead(rects, size)]
        X, Y, cw, ch = crop(w, h, [r], size, 16 / 9, 6.6)
        im = im.crop([round(v * k) for v in (X, Y, X + cw, Y + ch)]).resize((560, 315), Image.LANCZOS)
        f = 560 / cw
        ImageDraw.Draw(im).rectangle([(r[0] - X) * f, (r[1] - Y) * f, (r[2] - X) * f, (r[3] - Y) * f], outline="#a8311c", width=2)
        x["k"] = f"{'ly' if x['b'] == '论语' else 'dd'}{x['n']:03d}"
        im.save(os.path.join(od, x["k"] + ".webp"), quality=72)
        mid = ((r[0] + r[2]) / 2 - X) / cw * 178
        x["o"] = round(max(0, min(1, (mid - 39) / 100)) * 100)
        return x, None if hit else "没对上那句，框了开头"
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(one, eps))
    keep = {x["k"] + ".webp" for x in eps if "k" in x}
    for f in os.listdir(od):
        if f not in keep: os.remove(os.path.join(od, f))
    return [(x["b"], x["n"], w) for x, w in res if w]


def daily(out, seen, eps):
    """首页当日一课：/data/jinri-<月>.json，{日: {…}}。句子取《论语》年历，原页图、框、视频从章页取。"""
    rows, months, miss = json.load(open(os.path.join(out, "data", "nianli-zh-Hans.json"), encoding="utf-8")), {}, []
    pian = {p["chapters"][0]["url"].rsplit("/", 1)[0]: p["name"].split("第")[0] for p in json.load(open(os.path.join(out, "data", "fy", "lunyu.json"), encoding="utf-8"))["pians"]}
    for key, r in rows.items():
        m, d = key.split("-")
        u, verse, cs = r[2], r[3], r[6].split()
        loc = locate(open(os.path.join(out, u[1:]), encoding="utf-8").read(), verse)
        if not loc: miss.append(key); continue
        pid, src, w, h, rects, size, hit = loc
        if not hit: miss.append(key + "（没对上，框开头）")
        row = dict(u=u, t=f"论语·{pian[u.rsplit('/', 1)[0]]} " + cs[0] + ("—" + cs[-1] if len(cs) > 1 else ""), y=verse + ("" if verse[-1] in "。？！”" else "。"),
                   g=src, w=w, h=h, r=rects, a=crop(w, h, rects, size, 1.29, 7.2), v=crop(w, h, rects, size, 16 / 9, 7.2))
        if u in seen:
            y, st = seen[u]
            x = eps[y]
            row["s"] = dict(t=x["t"], k=label(x), a=(f"从 {mmss(st)} 讲到 {cs[0]}" if st else "看讲读"), m=x["m"])
        months.setdefault(m, {})[d] = row
    for m, v in months.items():
        json.dump(v, open(os.path.join(out, "data", f"jinri-{m}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return miss


def card(x, lazy=True):
    """一集一条：电脑是横图卡，手机是竖条原页加字，同一份标记。"""
    return (f'<a class="fy-ji" href="{x["u"]}#kan"><span class="fy-cov"><img src="/assets/shipin/{x["k"]}.webp" alt="" width="560" height="315"{" loading=lazy" if lazy else ""} style="--o:{x["o"]}%">'
            f'<i>{str(x["m"]) + " 分钟" if x["m"] else "看讲读"}</i></span><span><b{qt(x["t"])}>{e(x["t"])}</b>'
            f'<small>{label(x)}<em>{" · " + str(x["m"]) + " 分钟" if x["m"] else ""}</em></small></span></a>')


def page(out, eps):
    """总页借“我的”那一页的壳：它也只有中文，语种菜单已经指向各语首页。"""
    t = open(os.path.join(out, "zhanghao", "index.html"), encoding="utf-8").read()
    n = len(eps)
    title = "讲读视频：对着原页讲《论语》《道德经》｜一孔录"
    desc = f"一孔录讲读视频 {n} 集，《论语》《道德经》按篇排好，每集都对着古书原页讲，点开就在那一章的原页旁边看。"
    url = "https://yikonglu.com/shipin/"
    t = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", t, count=1, flags=re.S)
    t = re.sub(r'<meta name="robots"[^>]*>', "", t)
    t = re.sub(r'(<meta (?:name|property)="(?:og:)?description" content=")[^"]*', lambda m: m[1] + desc, t)
    t = re.sub(r'(<meta property="og:title" content=")[^"]*', lambda m: m[1] + title, t)
    t = re.sub(r'<link rel="alternate" hreflang[^>]*>', "", t)
    t = re.sub(r'<script type="application/ld\+json">.*?</script>', "", t, flags=re.S)
    t = re.sub(r'<script defer src="/assets/pizhu\.js[^"]*"></script>', "", t)
    t = t.replace('href="https://yikonglu.com/zh-hant/zhanghao/" data-lang="zh-Hant"', 'href="https://yikonglu.com/zh-hant/" data-lang="zh-Hant" data-nz=1')
    t = t.replace("https://yikonglu.com/zhanghao/", url)
    seg = navs = lists = ""
    for i, (b, name) in enumerate(BOOKS):
        mine = [x for x in eps if x["b"] == name]
        gs = list(dict.fromkeys(x["g"] for x in mine))
        seg += f'<button type="button" data-b="{b}" aria-pressed="{"false" if i else "true"}">{name} {len(mine)} 集</button>'
        navs += f'<nav class="fy-pian" data-b="{b}" aria-label="{name}篇目"{" hidden" if i else ""}>' + "".join(f'<a href="#{b}-{j}">{g.split("第")[0]}</a>' for j, g in enumerate(gs, 1)) + "</nav>"
        lists += f'<div class="fy-jis" data-b="{b}">' + "".join(
            f'<section id="{b}-{j}"><h2>{name + "·" if b == "daodejing" else ""}{g}</h2><div class="fy-jilist">' + "".join(card(x) for x in mine if x["g"] == g) + "</div></section>" for j, g in enumerate(gs, 1)) + "</div>"
    js = ("<script>(function(){var q=function(s){return [].slice.call(document.querySelectorAll(s))},B=q('.fy-seg button');"
          "function pick(b,keep){B.forEach(function(x){x.setAttribute('aria-pressed',x.dataset.b===b)});q('.fy-pian,.fy-jis').forEach(function(x){x.hidden=x.dataset.b!==b});"
          "if(!keep){try{history.replaceState(history.state,'','#'+b)}catch(e){}scrollTo(0,0)}}"
          "function byhash(){var h=location.hash.slice(1),b=h.split('-')[0];if(!/^(lunyu|daodejing)$/.test(b))b='lunyu';pick(b,true);var t=h.indexOf('-')>0&&document.getElementById(h);if(t)t.scrollIntoView()}"
          "B.forEach(function(x){x.onclick=function(){pick(x.dataset.b)}});addEventListener('hashchange',byhash);byhash();"
          "if('IntersectionObserver' in window){var o=new IntersectionObserver(function(r){r.forEach(function(x){if(!x.isIntersecting)return;q('.fy-pian a').forEach(function(a){var on=a.hash==='#'+x.target.id;"
          "a.toggleAttribute('aria-current',on);if(on){var n=a.parentNode;n.scrollLeft=a.offsetLeft-n.offsetLeft-20}})})},{rootMargin:'-130px 0px -70% 0px'});q('.fy-jis section').forEach(function(x){o.observe(x)})}})()</script>")
    main = (f'<main class="fy-shipin"><div class="fy-sphead"><h1>讲读视频</h1><p>{n} 集，每集都对着原页讲，点开就在那一章的原页旁边看。</p></div>'
            f'<div class="fy-stick"><div class="fy-seg">{seg}</div>{navs}</div>{lists}{js}</main>')
    a, b = t.find('<div class="chhead'), t.find("</main>") + 7
    if a < 0 or b < 7: raise SystemExit("视频总页：借不到壳")
    t = t[:a] + main + t[b:]
    os.makedirs(os.path.join(out, "shipin"), exist_ok=True)
    open(os.path.join(out, "shipin", "index.html"), "w", encoding="utf-8").write(t)


def pick(eps, n=5):
    """首页的新讲读：两部书各按公开先后倒着取，轮着排；只有哔哩哔哩的不上首页（海外嵌不出来）。"""
    a = {b: sorted((x for x in eps if x["b"] == b and x["y"]), key=lambda x: (x.get("d", ""), x["n"]), reverse=True) for b in ("道德经", "论语")}
    return [x for p in zip(a["道德经"], a["论语"]) for x in p][:n]


def run(out, img, warn=print):
    J = json.load(open(JI, encoding="utf-8"))
    n, k = strip_dead(out, set(J["打不开"]), J["集"])
    idx = chapters(out)
    for y, j in J["集"].items(): j.setdefault("bv", "")
    eps, seen = episodes(out, idx, J, warn)
    for x in eps.values(): x["u_"] = []
    for u, (y, _) in seen.items(): eps[y]["u_"].append(u)
    lst = sorted(eps.values(), key=lambda x: (x["b"] == "道德经", x["n"]))
    bad = covers(out, img, lst)
    miss = daily(out, seen, eps)
    lst = [x for x in lst if "k" in x]
    page(out, lst)
    json.dump([{k: v for k, v in x.items() if k not in ("u_", "p")} for x in lst], open(os.path.join(out, "data", "shipin.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    warn(f"  视频总页 {len(lst)} 集（" + "，".join(f"{b} {sum(x['b'] == b for x in lst)}" for _, b in BOOKS) + f"）；放不出来：拿掉视频块 {n} 页，只留哔哩哔哩 {k} 页"
         + (f"；封面：{bad}" if bad else "") + (f"；当日一课：{miss}" if miss else ""))
    return lst


def cha():
    """问 YouTube 每一集放不放得出来，更新“打不开”；章节起点里新添的集取平台标题（转简体、换弯引号、去掉竖线后的章名）。"""
    import urllib.error
    import urllib.request
    from opencc import OpenCC
    cc = OpenCC("t2s")
    src = sys.argv[2] if len(sys.argv) > 2 else "/mnt/project-files/一孔学-内-自媒体/数据/网站素材/_时间/章节起点.json"
    J = json.load(open(JI, encoding="utf-8"))
    Q = json.load(open(src, encoding="utf-8"))
    redo = {k.split("-")[1] for k in Q if k.startswith("论语重做-")}  # 重做过的，旧片章页已不挂
    live = {v["youtube"]: k for k, v in Q.items() if isinstance(v, dict) and v.get("youtube") and not (k.startswith("论语-") and k.split("-")[1] in redo)}
    def ask(y):
        try: return y, json.load(urllib.request.urlopen(f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={y}&format=json", timeout=20))["title"]
        except urllib.error.HTTPError as x: return y, x.code
        except Exception as x: return y, None
    with ThreadPoolExecutor(8) as ex: got = dict(ex.map(ask, live))
    none = [live[y] for y, v in got.items() if v is None]
    dead = [y for y, v in got.items() if isinstance(v, int) and v in (401, 403, 404)]
    if none: sys.exit(f"有 {len(none)} 集没问到，没改文件：{none[:5]}")
    for y, v in got.items():
        if y in J["集"] or not isinstance(v, str): continue
        m = re.match(r"(论语|道德经)\D*-(\d+)", live[y])
        if not m: continue
        t = re.sub("〔.*?〕", "", cc.convert(v)).split("｜")[0].translate(str.maketrans("「」", "“”")).replace("藏著", "藏着").strip()
        J["集"][y] = dict(b=m[1], n=int(m[2]), t=t, m=0)
        print("新集，标题要过一眼：", live[y], t)
    for y in J["集"]:
        if y in live and Q[live[y]].get("public_at"): J["集"][y]["d"] = Q[live[y]]["public_at"][:16]
    print(f"问了 {len(got)} 集，打不开 {len(dead)} 集：", "、".join(sorted(live[y] for y in dead)))
    J["打不开"] = dead
    json.dump(J, open(JI, "w", encoding="utf-8"), ensure_ascii=False, indent=0)


if __name__ == "__main__":
    if sys.argv[1:2] == ["cha"]: cha()
    else: run(sys.argv[1], sys.argv[2])
