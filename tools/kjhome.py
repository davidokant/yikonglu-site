# -*- coding: utf-8 -*-
"""首页甲“开卷”（12-11 主人点卡选甲）：首屏一页原页＋逐字朱框。
十本书各一句，从刚建好的章页里抽（原文、逐字拼音、白话、逐字框、原页图），不抄死数据：章页勘误一改，首页跟着变。
build.py 先把各语种首页挂起，全站章页写完后再调 items() 取数、填首页。"""
import os, re, json, hashlib, html

PUNCT = set('【】○，。：；？！、“”‘’「」『』《》（）—…·〔〕[]')
# 示例句（样张 data.js 那十句；每条限一页原页之内）。n＝章页里的句号；xinjing 用 find 找段
BOOKS = [
    ("lunyu", "论语", "lunyu/xue-er/1.html", [1, 2, 3]),
    ("mengzi", "孟子", "mengzi/12.15.html", [5]),
    ("daxue", "大学", "daxue/1.html", [1]),
    ("zhongyong", "中庸", "zhongyong/1.html", [1]),
    ("zhouyi", "周易", "zhouyi/1.html", [7]),
    ("shijing", "诗经", "shijing/001/index.html", [1]),
    ("daodejing", "道德经", "daodejing/8.html", [1, 2]),
    ("sunzi", "孙子兵法", "sunzi/01-01/index.html", [1]),
    ("zizhi", "资治通鉴", "tongjian/001-01/index.html", [1]),
    ("xinjing", "心经", "xinjing/01-02/index.html", [2]),
    ("sanzijing", "三字经", "sanzijing/1.html", [1]),
    ("tangshi", "唐诗三百首", "tangshi300/234/index.html", [1]),
    ("qianjiashi", "千家诗", "qianjiashi/012/index.html", [1]),
    ("guwen", "古文观止", "guwenguanzhi/117/index.html", [1]),
    ("baijiaxing", "百家姓", "baijiaxing/001/index.html", [1, 2]),
    ("qianziwen", "千字文", "qianziwen/001/index.html", [1, 2]),
]
# 章页逐句没有“意思”的三句，白话在这里写（句文对不上就不用，构建打警告，免得首页留旧话）
YI_HAND = {  # 书：(简体句文, 白话)；繁体页只认书，白话转繁
    "mengzi": ("然后知生于忧患而死于安乐也。", "这样才知道，人是靠忧患而生存，因安乐而死亡的。"),
    "daxue": ("大学之道，在明明德，在亲民，在止于至善。", "大学的道理，在于彰明人人本有的光明德性，在于推己及人、使百姓也能革除旧染而自新（朱子据程子，读“亲”为“新”），在于做到至善的地步而不改变。"),
    "zhongyong": ("天命之谓性，率性之谓道，修道之谓教。", "上天赋予人的叫作性，顺着本性去做叫作道，把道加以修整、品节，让人有所遵循，叫作教。"),
}
IMGW, IMGQ = 880, 50  # 首屏原页图：灰度 webp，宽 880，质量 50（改法单五）


def _strip(t):
    return re.sub(r"<[^>]+>", "", t)


def _chars(t):
    return [c for c in t if c not in PUNCT and not c.isspace()]


def _page_label(key, span):
    m = re.fullmatch(r"p0*(\d+)", key)
    if m: return f"第 {m.group(1)} 页"
    m = re.fullmatch(r"0*(\d+)([LR])", key)
    if m: return f"第 {m.group(1)} 页{'左' if m.group(2) == 'L' else '右'}半叶"
    return span


def _src_head(cap):
    c = re.sub(r"^(原文与注据|原文據|原文与注據|原文與注據|原文据|书页为|書頁為)", "", _strip(cap)).strip()  # 12-24 道德经换本：图说以“书页为武英殿聚珍版…”打头
    c = re.split(r"　|。|，底本|，已与|，已與|，右边|，右邊|，图经|，圖經|；", c)[0]
    return c.rstrip("，")


def _gray(img_root, out_dir, url, tag):
    """原页图做成首页用的灰度 webp（文件名带源图指纹，源图没变不重做）。拿不到源图就用原网址。"""
    try:
        from PIL import Image
    except Exception:
        return url
    rel = url.split("?")[0].replace("https://img.yikonglu.com/", "").lstrip("/")
    src = next((p for p in (os.path.join(r, rel) for r in img_root) if os.path.exists(p)), None)  # 图片仓库里找；《论语》原页建站时还在 docs/yuanye，挪仓在后
    if not src: return url
    h = hashlib.md5(open(src, "rb").read()).hexdigest()[:8]
    fn = f"{tag}-{h}.webp"; p = os.path.join(out_dir, fn)
    if not os.path.exists(p):
        os.makedirs(out_dir, exist_ok=True)
        im = Image.open(src).convert("L")
        if im.width > IMGW: im = im.resize((IMGW, round(im.height * IMGW / im.width)), Image.LANCZOS)
        im.save(p, "WEBP", quality=IMGQ, method=6)
    return "/assets/kj/" + fn


def _extract(docs, pre, slug, f, ns, py_from=None):
    p = os.path.join(docs, pre, f)
    if not os.path.exists(p): return None, "缺章页 " + pre + f
    h = open(p, encoding="utf-8").read()
    fig = re.search(r'<figure class="yuanwen.*?</figure>', h, flags=re.S)
    if not fig: return None, "章页无原页"
    fig = fig.group(0)
    bq = re.search(r"<blockquote.*?</blockquote>", fig, flags=re.S).group(0)
    spans = re.findall(r'<span class="ju[^"]*" id="s(\d+)"[^>]*>(.*?)</span>', bq, flags=re.S)
    sents = {int(n): html.unescape(_strip(t)) for n, t in spans}
    order = [int(n) for n, _ in spans]
    imgs, labels = {}, {}
    for m in re.finditer(r'<a class="yyp"[^>]*data-p="([^"]+)"[^>]*>.*?<image href="([^"]+)" width="([\d.]+)" height="([\d.]+)".*?<span>(.*?)</span></a>', fig, flags=re.S):
        imgs[m.group(1)] = (m.group(2), float(m.group(3)), float(m.group(4))); labels[m.group(1)] = _strip(m.group(5))
    z = t = None
    for s in re.findall(r"<script[^>]*>(.*?)</script>", fig, flags=re.S):
        if s.strip().startswith('{"z"'):
            d = json.loads(s); z = d["z"]; t = d.get("t")
    zy = {}
    for m in re.finditer(r'<div class="zyju"><h3[^>]*>(.*?)</h3><p class="zypy">(.*?)</p>(.*?)</div>', h, flags=re.S):
        mean = re.search(r"<p><b>(?:意思|意思)：</b>(.*?)</p>", m.group(3), flags=re.S)
        zy[html.unescape(_strip(m.group(1)))] = (html.unescape(m.group(2)), html.unescape(_strip(mean.group(1))) if mean else None)
    yi = {int(n): html.unescape(_strip(v)) for n, v in re.findall(r'<span class="ju[^"]*" id="s(\d+)"[^>]*>.*?</span><span class="yi" hidden>(.*?)</span>', bq, flags=re.S)}
    cap = re.search(r"<figcaption>(.*?)</figcaption>", fig, flags=re.S)
    ld = re.search(r'class="ldbtn" data-src="([^"]+)"', h)
    off, offs = 0, {}
    for n in order:
        k = len(_chars(sents[n])); offs[n] = (off, off + k); off += k
    if ns is None: return None, "无句号"
    out, pages = [], set()
    for n in ns:
        if n not in sents: return None, f"无第 {n} 句"
        txt = sents[n]; a, b = offs[n]; ch = _chars(txt)
        py0, mean = zy.get(txt, (None, None))
        if txt.endswith("”") and "“" not in txt: txt = txt[:-1]  # 引语收尾的后引号，单拎一句时去掉
        if py_from is not None: py0 = py_from[len(out)]["p"]
        if isinstance(py0, str):
            py = [re.sub(r"[，。：；？！、“”‘’「」『』（）—…·]", "", x) for x in py0.split()]
            py = [x for x in py if x]
        else:
            py = py0
        if not py or len(py) != len(ch): return None, f"第 {n} 句拼音 {len(py or [])} 与字数 {len(ch)} 不合"
        o = {"x": txt, "p": py, "y": yi.get(n) or mean}
        if z and len(z) == off and all(z[a:b]):  # 周易有几处原页没刻、录文补的字，框是 null，那句照整句框画
            bx = z[a:b]; pages |= {x[0] for x in bx}
            o["z"] = [[round(x[1]), round(x[2]), round(x[3]), round(x[4])] for x in bx]
            if t and len(t) == off: o["t"] = [[round(u[0], 3), round(u[1], 3)] for u in t[a:b]]
        else:
            poly = None
            for m in re.finditer(r'<a class="yyp"[^>]*data-p="([^"]+)".*?</a>', fig, flags=re.S):
                pm = re.search(r'<polygon class="hl" data-s="%d" points="([^"]+)"' % n, m.group(0))
                if pm: poly = (m.group(1), pm.group(1)); break
            if not poly: return None, f"第 {n} 句无框"
            pages.add(poly[0]); o["q"] = poly[1]
            xs = [float(v.split(",")[0]) for v in poly[1].split()]; ys = [float(v.split(",")[1]) for v in poly[1].split()]
            o["bb"] = [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)]
        out.append(o)
    if len(pages) != 1: return None, f"跨了 {len(pages)} 页原页"
    pg = pages.pop()
    return {"ss": out, "pg": pg, "img": imgs[pg], "label": _page_label(pg, labels.get(pg, "")), "cap": _src_head(cap.group(1)) if cap else "",
            "ref": html.unescape(_strip((re.search(r'<h1[^>]*>\s*<span class="no">(.*?)</span>', h, flags=re.S) or re.search(r"<h1[^>]*>(.*?)</h1>", h, flags=re.S)).group(1))).replace("未讲", "").replace("未講", "").strip(" ·"),
            "au": ld.group(1) if ld and any("t" in o for o in out) else None, "r": None}, None




def items(docs, img_root, code, names, counts, to_hant=None, warn=print, img_out=None, upre=None):
    """code 语种；names[slug] 本语种书名；counts[slug] 书名下小字。返回十本书里取得到的那几条（默认《论语》在第一）。"""
    pre = {"zh-Hans": "", "zh-Hant": "zh-hant/", "en": "en/", "ja": "ja/"}[code]
    zhL = code.startswith("zh")
    out = []
    for slug, zh, f, ns in BOOKS:
        hant = None
        if not zhL:  # 英日：章页没有逐字框与拼音，框和拼音借繁体那页（同一页原页、同样的字），白话用本语种整章译文，限整章在一页原页内
            hp = os.path.join(docs, pre, f)
            if not os.path.exists(hp): continue
            hh = open(hp, encoding="utf-8").read()
            r = re.search(r'<script type="application/json" class="shdata">(.*?)</script>', hh, flags=re.S)
            tr = (json.loads(r.group(1)).get("r") or "") if r else ""
            allns = [int(n) for n in re.findall(r'<span class="ju[^"]*" id="s(\d+)"', re.search(r"<blockquote.*?</blockquote>", hh, flags=re.S).group(0))]
            d, err = _extract(docs, "zh-hant/", slug, f, allns)
            if err or not tr: warn(f"首页开卷：{zh}（{code}）不列：{err or '无译文'}"); continue  # 整章跨页、或没有译文：这本书在该语种不列
            d["ss"] = [dict(s, y=None) for s in d["ss"]]; d["r"] = tr
            enh = open(hp, encoding="utf-8").read()
            d["ref"] = html.unescape(_strip((re.search(r'<h1[^>]*>\s*<span class="no">(.*?)</span>', enh, flags=re.S) or re.search(r"<h1[^>]*>(.*?)</h1>", enh, flags=re.S)).group(1))).strip(" ·")
        else:
            d, err = _extract(docs, pre, slug, f, ns)
            if err and "拼音" in err and code != "zh-Hans":  # 繁体页没有逐句拼音的（通鉴），拼音借简体页
                d0, e0 = _extract(docs, "", slug, f, ns)
                if not e0:
                    d, err = _extract(docs, pre, slug, f, ns, py_from=d0["ss"])
                    for s, s0 in zip(d["ss"] if d else [], d0["ss"]):
                        if not s["y"] and s0["y"] and to_hant: s["y"] = to_hant(s0["y"])
            if err:
                warn(f"首页开卷：{zh}（{code}）{err}，跳过"); continue
            for s in d["ss"]:
                if not s["y"]:
                    hx, y = YI_HAND.get(slug, (None, None))
                    if code == "zh-Hans" and hx != s["x"]: y = None
                    if y and code == "zh-Hant" and to_hant: y = to_hant(y)
                    if not y: warn(f"首页开卷：{zh}（{code}）“{s['x']}”没有白话")
                    s["y"] = y or ""
        url_img, W, H = d["img"]
        g = _gray([img_root, docs], img_out or os.path.join(docs, "assets", "kj"), url_img, f"{'zizhi' if slug == 'zizhi' else slug}-{d['pg']}")
        lab = to_hant(d["label"]) if (code != "zh-Hans" and to_hant) else d["label"]
        src = d["cap"] + ("，底本" + lab if lab.startswith("第") else "，" + lab)
        out.append({"i": slug, "b": names.get(slug, zh), "n": counts.get(slug, ""), "r": d["ref"], "u": "/" + (pre if upre is None else upre) + (f[:-10] if f.endswith("index.html") else f),
                    "s": src, "g": g, "W": W, "H": H, "ss": d["ss"], **({"a": d["au"]} if d["au"] else {}), **({"tr": d["r"]} if d["r"] else {})})
    return out


UI = {
    "zh-Hans": {"h1": '<span class="kjb">一孔录：</span>点原页上的字，听它怎么读；朗读时一字一字走，注家原话直达原页', "cl": "别信讲解的人，包括我们。原页在这里，您自己翻。", "cl2": "每句白话标着底本页码，点开即原页；错了公开改。",
                "play": "照朗读的节奏走一遍", "walk": "逐字走一遍", "stop": "停", "go": "读这一章 →", "cite": "引用这一句", "hint": "点原页上的正文大字，看它的读音。",
                "ok": "已复制：", "no": "没复制成，请手动抄：", "fmt": "《{b}》{r}：“{t}”。底本：{s}。一孔录 {u}", "today": "今日《论语》", "latest": "最近公开讲读", "shelf": "书架 →", "nav": "十二本书", "ml": "本书目录 →", "xd": "接着读",
                "al": "《{b}》原页：{s}"},
    "en": {"h1": '<span class="kjb">一孔录 Yikonglu: </span>Tap a character on the original page to hear how it is read; follow the reading aloud character by character; every commentator’s words lead straight to their original page', "cl": "Don’t take any commentator’s word for it, ours included. The original page is right here; turn it yourself.",
           "cl2": "Every line carries its base-edition page; open it and the page is there. Mistakes are corrected in public.", "play": "Follow the reading aloud", "walk": "Walk through it", "stop": "Stop",
           "go": "Read this chapter →", "cite": "Cite this", "hint": "Tap a large main-text character on the page to see its reading.", "ok": "Copied: ", "no": "Couldn’t copy; please copy by hand: ",
           "fmt": "{b} {r}: “{t}”. Base edition: {s}. Yikonglu {u}", "today": "Today’s Analects", "latest": "Latest chapter", "shelf": "Bookshelf →", "nav": "Books", "ml": "Contents →", "xd": "Continue reading", "al": "{b}, original page: {s}"},
    "ja": {"h1": '<span class="kjb">一孔録：</span>原頁の字を押せば読みが聞こえる。朗読は一字ずつ進み、注釈者の言葉はそのまま原頁へ', "cl": "解説する人を鵜呑みにしないでください。私たちも含めて。原頁はここにあります。ご自分でめくってください。",
           "cl2": "一句ごとに底本の頁を示し、開けばその原頁。誤りは公開で直します。", "play": "朗読の拍子でたどる", "walk": "一字ずつたどる", "stop": "止める",
           "go": "この章を読む →", "cite": "この句を引用", "hint": "原頁の本文の大きな字を押すと、読みが出ます。", "ok": "コピーしました：", "no": "コピーできませんでした。手で写してください：",
           "fmt": "『{b}』{r}：「{t}」。底本：{s}。一孔録 {u}", "today": "今日の『論語』", "latest": "最新の章", "shelf": "書架 →", "nav": "書名", "ml": "目次 →", "xd": "続きを読む", "al": "『{b}』原頁：{s}"},
}


# 12-12 网站工具化：首页原页下一行工具入口（简繁）
GJ_ROW = [("查一句", "出自哪本书哪一章", "search.html"), ("查一字", "读音与原页字形", "zi/"), ("看关系", "《论语》星图", "lunyu/xingtu/"),
          ("对原页", "注家原话在哪一页", "yuanye-chuchu.html"), ("引用与下载", "开放数据与引用格式", "kaifang.html"), ("接入智器", "连接器与接口", "jieru/")]


def tool_hero(P):
    """12-12 主人：首页要有工具感、留白多、拿掉对外主张句。首屏先给一个大检索框和六件工具，原页逐字框放下面当“试一试”。只简繁（繁体整页转）。
    12-13 主人：“体验是第一位的”，首屏换回原页逐字框，这一屏挪到它下面。"""
    ex = [("举一反三", "成语"), ("1.1", "章号"), ("學而時習之", "繁体也行"), ("仁", "一个字")]
    chips = "".join(f'<a href="{P}search.html?q={q}">{q}<small>{t}</small></a>' for q, t in ex)
    tools = "".join(f'<a href="{P}{h}"><b>{t}</b><span>{x}</span></a>' for t, x, h in GJ_ROW)
    return (f'<section class="kjhero"><div class="wrap">'
            f'<h2 class="kjhh">查原文：一句话、一个字、成语或章号</h2>'
            f'<form class="kjq0" action="{P}search.html" role="search"><input name="q" placeholder="输入一句话、一个字、成语或章号" aria-label="检索" autocomplete="off"><button>查</button></form>'
            f'<p class="kjex"><span>试试</span>{chips}</p>'
            f'<nav class="kjtools" aria-label="工具">{tools}</nav><p class="kjall"><a href="{P}gongju/">全部 12 件工具 →</a></p>'
            f'</div></section>')


def river(its, P, names, thumb):
    """12-12 主人：首页要“原页之河”（学日本国立公文书馆首页）。两行原页缩图反向慢移，悬停、出屏都停（12-13 主人：去掉“原页之河”标题和“停一停”）；系统设了减少动效就不动。thumb(g)→缩图网址。"""
    def a(o):
        nm = names.get(o["i"], o["i"])
        return f'<a href="{o["u"]}" title="《{nm}》原页"><img src="{thumb(o["g"])}" alt="《{nm}》原页" loading="lazy" height="180"></a>'
    r1 = "".join(a(o) for o in its); r2 = "".join(a(o) for o in its[::-1][1:] + its[-1:])
    return (f'<section class="kjriver" id="kjriver" aria-label="十部书的底本原页，点一页去读那一章">'
            f'<div class="kjflow"><div class="kjrow">{r1 * 3}</div></div><div class="kjflow"><div class="kjrow b">{r2 * 3}</div></div></section>'
            '<script>(function(){var R=document.getElementById("kjriver");if(!R)return;'
            'if("IntersectionObserver" in window)new IntersectionObserver(function(es){es.forEach(function(e){R.classList.toggle("off",!e.isIntersecting)})}).observe(R)})()</script>')


def ui(code, to_hant=None):
    if code == "zh-Hant":
        return {k: (to_hant(v) if to_hant else v) for k, v in UI["zh-Hans"].items()}
    return UI.get(code) or UI["en"]


def _tints(ss):
    out = []
    for s in ss:
        if s.get("q"): out.append(f'<polygon class="kjq" points="{s["q"]}"/>'); continue
        run = None
        for b in s["z"]:
            if run and run[0] == b[0] and b[1] - (run[1] + run[3]) < b[3] * .6 and b[1] > run[1]: run[3] = b[1] + b[3] - run[1]
            else:
                if run: out.append(f'<rect x="{run[0]}" y="{run[1]}" width="{run[2]}" height="{run[3]}"/>')
                run = list(b)
        if run: out.append(f'<rect x="{run[0]}" y="{run[1]}" width="{run[2]}" height="{run[3]}"/>')
    return "".join(out)


def render(code, its, U, P, shelf_url, soon, book_urls, today_url, latest, kwl, json_url):  # code：取数的语种（繁体页按简体出，整页再转繁）
    """返回（书名行 HTML, 首屏 HTML）。its[0] 是默认翻开的那条（写死在页里，原页图预加载）。"""
    e = html.escape
    d = its[0]
    for o in its: o["al"] = U["al"].format(b=o["b"], s=o["s"])
    shu = "".join(f'<a href="{e(book_urls.get(o["i"], o["u"]))}" data-i="{o["i"]}"{" class=on aria-current=true" if k == 0 else ""}><b>{e(o["b"])}</b><small>{e(o["n"])}</small></a>' for k, o in enumerate(its))
    shu = f'<nav class="kjshu{" n2" if len(its) < 3 else ""}" id="kjshu" aria-label="{e(U["nav"])}"><div class="wrap">{shu}<a href="{shelf_url}" class="kjsj"><b>{e(U["shelf"])}</b><small>{e(soon)}</small></a></div></nav>'
    b0 = (d["ss"][0].get("z") or [None])[0]
    cur = f'<rect class="kjcur" x="{b0[0]}" y="{b0[1]}" width="{b0[2]}" height="{b0[3]}"/>' if b0 else '<rect class="kjcur" visibility="hidden"/>'
    svg = (f'<svg viewBox="0 0 {d["W"]:g} {d["H"]:g}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="{e(d["al"])}">'
           f'<image href="{e(d["g"])}" width="{d["W"]:g}" height="{d["H"]:g}"/><g class="kjt">{_tints(d["ss"])}</g>{cur}</svg>')
    k, tx = 0, ""
    for si, s in enumerate(d["ss"]):
        i, y = 0, ""
        for c in s["x"]:
            if c in PUNCT or c.isspace(): y += f'<span class="pu">{e(c)}</span>'; continue
            y += f'<ruby data-k="{k}">{e(c)}<rt>{e(s["p"][i])}</rt></ruby>'; i += 1; k += 1
        tx += f'<p class="kjs" data-s="{si}">{y}</p>'
    bh = f'<span data-s="a">{e(d["tr"])}</span>' if d.get("tr") else "".join(f'<span data-s="{i}">{e(s.get("y") or "")}</span>' for i, s in enumerate(d["ss"]))
    lang = "zh-Hant" if code != "zh-Hans" else "zh-Hans"
    jr = f'<p class="kjjr"><a id="kjxd" class="kjxd" href="#" hidden></a><a id="kjtd" href="{today_url}">{e(U["today"])}<b></b>→</a>' + (f'<a href="{latest[0]}">{e(U["latest"])}<b>{e(latest[1])}</b>{e(latest[2])} →</a>' if latest else "") + "</p>"
    cfg = {"d": d, "j": json_url, "u": {x: U[x] for x in ("play", "walk", "stop", "hint", "ok", "no", "xd")} | {"cite": U["fmt"]}}
    first = (f'<section class="kj wrap" id="kj"><div class="kjpg" id="kjpg">{svg}</div><div class="kjrd">'
             + (f'<h1 class="kjh1">{U["h1"]}</h1><p class="kjcl2">{e(U["cl2"])}</p><form class="kjq0 kjqm" action="{P}search.html" role="search"><input name="q" placeholder="输入一句话、一个字、成语或章号" aria-label="检索" autocomplete="off"><button>查</button></form>' if code == "zh-Hans" else f'<h1 class="kjh1">{U["h1"]}</h1><p class="kjcl">{e(U["cl"])}</p><p class="kjcl2">{e(U["cl2"])}</p>') +
             f'<p class="kjref"><b id="kjr">{e(d["r"])}</b><span id="kjs" lang="zh">{e(d["s"])}</span></p>'
             f'<div class="kjtx" id="kjtx" lang="{lang}">{tx}</div><p class="kjbh" id="kjbh"{"" if code.startswith("zh") else " lang=" + code}>{bh}</p><p class="kjzi" id="kjzi">{e(U["hint"])}</p>'
             f'<p class="kjact"><button type="button" class="kjbtn" id="kjplay"><svg viewBox="0 0 11 12" aria-hidden="true"><path d="M0 0l11 6-11 6z"/></svg><span>{e(U["play"] if d.get("a") else U["walk"])}</span></button>'
             f'<a class="kjlk" id="kjgo" href="{e(d["u"])}">{e(U["go"])}</a><button type="button" class="kjlk" id="kjcite">{e(U["cite"])}</button><a class="kjlk" id="kjml" href="{e(book_urls.get(d["i"], d["u"]))}">{e(U["ml"])}</a></p>'
             f'{jr}{kwl}</div></section>'

             '<script type="application/json" id="kjd">' + json.dumps(cfg, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>")
    return shu, first
