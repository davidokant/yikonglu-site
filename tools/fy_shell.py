"""一孔录静态外壳。只拼接原字符串切片，不序列化原 DOM。"""
import hashlib
import json
import re
import sys
from collections import Counter
from functools import lru_cache
from html import escape, unescape
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / "docs" if (HERE.parent / "docs").is_dir() else HERE.parent
BOOKS = frozenset("lunyu mengzi daodejing sanzijing daxue zhongyong sunzi xinjing tongjian shijing tangshi300 qianjiashi guwenguanzhi baijiaxing qianziwen zhouyi".split())
SKIP = frozenset("zh-hant en ja ko fr es de vi id ru fanyue data assets oauth fonts".split())
START = "/lunyu/xue-er/1.html"
TOP = '<header class="top"><div class="wrap">'
ASSETS = ("fanyue.css", "desk.css", "fanyue.js")
ASSET_DIR = HERE if (HERE / "fanyue.js").is_file() else HERE / "root" / "fanyue"
VERSION = hashlib.md5(b"".join((ASSET_DIR / x).read_bytes() for x in ASSETS + ("fxt.js",))).hexdigest()[:8]
ICONS = {
    "books": "M3 3h5v18H3z M8 6h5v15H8z M14 5l4-1 4 16-4 1z",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6",
    "keep": "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5Q17 3 12 6v14",
    "mine": "M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M4 21a8 7 0 0 1 16 0",
    "prev": "M15 4l-8 8 8 8", "next": "M9 4l8 8-8 8", "arrow": "M2 12h19m-7-7 7 7-7 7",
    "play": "M7 4l12 8-12 8Z", "list": "M3 5h.5M3 12h.5M3 19h.5M7 5h14M7 12h14M7 19h14",
    "speaker": "M2 9h4l5-5v16l-5-5H2zM15 8q4 4 0 8M18 5q7 7 0 14",
    "mark": "M5 3h14v19l-7-5-7 5z", "note": "M3 3h18v18H3zM7 8h10M7 12h10M7 16h6",
    "video": "M3 5h18v14H3z M10 9l5 3-5 3z",
    "expand": "M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6",
    "moon": "M20.5 14.3A8.5 8.5 0 0 1 9.7 3.5a8.5 8.5 0 1 0 10.8 10.8z",
    "sun": ("M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2"
            "M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4")
}
# 右上角的日夜键。日间画月亮、夜间画太阳（画的是“点了会去哪”），两个图标都写进去，由样式按 html 的 data-theme 取一个。
# 手选存 localStorage 的 yk_theme；首帧前设 data-theme 的小脚本在 build.py 的公共页头里。旧缓存页由 fanyue.js 补建这个键。
THEME = ('<button type="button" class="fy-theme" aria-label="切换到夜间模式">'
         + "".join(f'<svg viewBox="0 0 24 24" class="fy-icon fy-{k}" aria-hidden="true"><path d="{ICONS[k]}"/></svg>'
                   for k in ("moon", "sun")) + '</button>')
# 浏览器顶色（theme-color）：公共页头写的是旧底色，套了外壳的页换成外壳的日夜两个底色。
TINT = (('content="#fdfdfb" media="(prefers-color-scheme: light)"', 'content="#f2f1ea" media="(prefers-color-scheme: light)"'),
        ('content="#121212" media="(prefers-color-scheme: dark)"', 'content="#141412" media="(prefers-color-scheme: dark)"'))
# 只识别旧发布器的片段。不能吞掉相邻内联脚本或样式。
WAIT = re.compile(r'<style>html\.fy-wait body\{opacity:0\}</style>\s*<script>[^<]*?fy-wait[^<]*?</script>\s*')
STYLE = re.compile(r'<link rel="stylesheet" href="/fanyue/(?:fanyue|desk)\.css(?:\?[^"]*)?">')
SCRIPT = re.compile(r'<script defer src="/fanyue/fanyue\.js(?:\?[^"]*)?"></script>')
# 不给普通页注入引导。锚点、检索和非首叶记录先显示章名，避免错图。
BOOT = """<script data-fy-boot>(function(h){if(self!==top)return h.add('fy-embedded');if(self.CSS&&!CSS.supports('width','1cqh'))return;h.add('fy-js');if(location.hash||/[?&]k=/.test(location.search))return h.add('fy-jump');try{var p=location.pathname,s=JSON.parse(localStorage.getItem('yk_fy')||'{}');if(s.pages&&s.pages[p]||s.keys&&s.keys[p])h.add('fy-jump')}catch(e){}})(document.documentElement.classList)</script>"""
# 即使 defer 下载挂起或根本没有执行，也不能把读者困在第一叶。
FUSE = """<script data-fy-fuse>setTimeout(function(){if(!document.body.hasAttribute('data-fy-ready'))document.documentElement.classList.remove('fy-js','fy-jump')},12000)</script>"""


KAN = '<button type="button" class="fy-go fy-kan">看这一章的讲读</button>'
HAN = re.compile("[\u2e80-\u2fdf\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]")


@lru_cache(None)
def data(root, name):
    try:
        return json.loads((root / "data" / name).read_bytes())
    except (OSError, ValueError):
        return None


def icon(name):
    return f'<svg viewBox="0 0 24 24" class="fy-icon" aria-hidden="true"><path d="{ICONS[name]}"/></svg>'


def plain(s):
    return unescape(re.sub(r"<[^>]+>", "", s)).strip()


def take(s, pattern):
    m = re.search(pattern, s, re.S)
    if not m:
        raise ValueError(pattern)
    return s[:m.start()] + s[m.end():], m[0]


def reason(t, rel):
    root = rel.split("/")[0]
    if not rel.endswith(".html"):
        return "非 HTML"
    if root in SKIP or re.match(r"^[a-z]{2}(?:-[a-z]+)?/", rel, re.I):
        return "外语或资源目录"
    if rel in ("404.html", "offline.html") or rel.startswith("404/"):
        return root
    if rel.split("/")[-1].startswith("baidu_verify"):
        return "百度验证"
    if rel.split("/")[-1] == "embed.html":
        return "独立嵌入"
    if re.search(r'<meta\b[^>]*http-equiv\s*=\s*["\x27]?refresh\b', t, re.I):
        return "跳转"
    if "本栏已撤下" in t:
        return "撤下"
    if re.search(r"<title>(这一页不在了|现在没有网络)｜", t):
        return "错误页"
    lang = re.search(r'<html\b[^>]*\blang=["\x27]?([\w-]+)', t, re.I)
    if lang and not re.fullmatch("zh(?:-Hans|-CN)?", lang[1], re.I):
        return "外语"
    if 'data-fy-shell="' in t:
        return "已转换"
    if TOP not in t or "<head" not in t or "</html>" not in t or "</header>" not in t:
        return "未知"


MORE = (("读本", "/duben.html"), ("一孔札记", "/zhaji/"), ("数据与接口", "/kaifang.html"), ("接入智器", "/jieru/"),
        ("核验方法", "/fangfa.html"), ("勘误", "/kanwu.html"), ("支持一孔录", "/zhichi.html"), ("关于", "/about.html"))


def menu(path, home, notes):
    login = "/zhanghao/" if home else "/zhanghao/?r=" + quote(path, safe="")
    account = f'<a class="fy-login" href="{login}">我的</a>'
    # “我的”：手机上是一整屏，电脑上是对话框。书签、语言、日夜由脚本填进来。
    me = ('<dialog class="fy-me" aria-label="我的"><button type="button">关闭</button>'
          f'<h2>我的</h2><a class="fy-status" href="{login}">登录，写批注</a><a class="fy-goon" href="{START}">接着读</a>'
          '<a href="/zhanghao/#zhanghao">全部批注</a>'
          + ('<a href="#pizhu">本章批注</a>' if notes else '') +
          '<h3>本机书签</h3><div class="fy-marks"></div><div class="fy-more">'
          + "".join(f'<a href="{u}">{t}</a>' for t, u in MORE) + '</div></dialog>')
    nav = '<nav class="fy-nav" aria-label="主菜单">'
    for key, title, href, current in (
        ("books", "书架", "/shumu/", home or path == "/shumu/"),
        ("video", "视频", "/shipin/", path == "/shipin/"),
        ("keep", "接着读", START, False),
        ("mine", "我的", "/zhanghao/", path.startswith("/zhanghao/"))
    ):
        active = ' aria-current="page"' if current else ''
        nav += f'<a href="{href}"{active}>{icon(key)}{title}</a>'
    return account, me + nav + '</nav>'


@lru_cache(None)
def library(root):
    return {row["i"]: row for row in data(root, "kj-zh-Hans.json") or []}


def scan(row, view, boxes=True, alt=""):
    """原页一块：同一张原页图，用 viewBox 裁。"""
    b = "".join(f'<rect x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}"/>' for x0, y0, x1, y1 in row["r"]) if boxes else ""
    a = f'role="img" aria-label="{escape(alt)}"' if alt else 'aria-hidden="true"'
    return (f'<svg viewBox="{" ".join(map(str, view))}" {a} preserveAspectRatio="xMidYMid slice">'
            f'<image href="{escape(row["g"])}" width="{row["w"]}" height="{row["h"]}"/>{b}</svg>')


def lobby(s):
    """首页（2027-01-02 主人点卡“照样张全做”）：今日一课与同章讲读并排、新讲读、书目、小程序与页脚。只取旧首页里的书目、小程序码和语种菜单。"""
    import datetime
    import shipinye
    s, nav = take(s, r'<nav>.*?</nav>')
    lang = re.search(r'<details class="lang">.*?</details>', nav, re.S)[0]
    books = re.findall(r'<a href="(/[\w-]+/)" data-i="([\w-]+)"[^>]*><b>([^<]+)</b><small>([^<]+)</small></a>', s)
    eps = data(ROOT, "shipin.json")
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8)))
    day = (data(ROOT, f"jinri-{now.month}.json") or {})[str(now.day)]
    if not books or not eps:
        raise ValueError("首页")
    xcx = re.search(r'<section class="xcx".*?<img src="([^"]+)" alt="([^"]+)"', s, re.S)
    copy = re.search(r'<p class="fcopy">(.*?)</p>', s, re.S)[1].split("·")[0].strip()
    nav = ('<form class="fy-q" action="/search.html" role="search"><input name="q" placeholder="输入一句话、一个字、成语或章号" aria-label="检索" autocomplete="off"><button>查</button></form>'
           '<nav class="fy-hnav" aria-label="栏目"><a href="/shumu/">书目</a><a href="/shipin/">视频</a></nav>'
           f'<a href="/search.html" class="nvss" aria-label="检索">{icon("search")}</a>')
    s = s.replace('</div></header>', nav + '</div></header>', 1)
    v, new = day.get("s"), shipinye.pick(eps)
    def side(t, view, u, x, tag):
        return (f'<div class="fy-row"><h2>{t}</h2></div><a class="fy-big" href="{u}#kan"><span class="fy-cov">{view}<i>{tag}</i></span>'
                f'<b{shipinye.qt(x["t"])}>{escape(x["t"])}</b><small>{x["k"]}</small></a>')
    x = new[0]
    newest = side("最新一集", f'<img src="/assets/shipin/{x["k"]}.webp" alt="" width="560" height="315">', x["u"], dict(t=x["t"], k=shipinye.label(x)), f'{x["m"]} 分钟' if x["m"] else "看讲读")
    right = side("这一课的讲读", scan(day, day["v"]), day["u"], v, v["a"]) if v else newest
    head = (f'<main class="fy-lobby"><section class="fy-today{"" if v else " fy-nolesson"}" data-d="{now.month}-{now.day}">'
            f'<a class="fy-hero" href="{day["u"]}">{scan(day, day["a"], alt="今日一课的原页，框出的是这一句")}</a>'
            f'<div class="fy-tl"><div class="fy-row"><h2>今日一课</h2><time>{now.month} 月 {now.day} 日</time></div><div class="fy-tp">'
            f'<a class="fy-leafpic" href="{day["u"]}" tabindex="-1">{scan(day, [0, 0, day["w"], day["h"]])}</a>'
            f'<div><p class="fy-where"><span>今日一课 · <time>{now.month} 月 {now.day} 日</time> · </span><b>{day["t"]}</b></p><p class="fy-yan">{day["y"]}</p>'
            f'<div class="fy-two"><a class="fy-btn" href="{day["u"]}">读原页</a><a class="fy-go" href="{day["u"]}#kan"{"" if v else " hidden"}>看讲读</a></div>'
            '<p class="fy-hint">点古书原页上的句子，看原文、读音、白话和出处。</p></div></div></div>'
            f'<div class="fy-tr">{right}</div><template>{newest}</template></section>'
            f'<section class="fy-new"><div class="fy-row"><h2><span class="fy-d">讲读视频</span><span class="fy-m">新讲读</span></h2><span class="fy-d">{len(eps)} 集，对着原页讲</span>'
            f'<a href="/shipin/"><span class="fy-d">全部视频 →</span><span class="fy-m">全部 {len(eps)} 集 →</span></a></div><div class="fy-jilist">'
            + "".join(shipinye.card(x) for x in new) + '</div></section>'
            f'<section class="fy-shelf"><div class="fy-row"><h2><span class="fy-d">书目</span><span class="fy-m">书架</span></h2><span class="fy-d">{len(books)} 部，都能翻到原页</span>'
            '<a href="/shumu/"><span class="fy-d">全部书目 →</span><span class="fy-m">全部 →</span></a></div><div class="fy-books4">')
    for href, key, name, count in books:
        n = sum(x["b"] == name for x in eps)
        head += f'<a href="{href}" data-i="{key}"><b>{name}</b><small{" class=fy-d" if n else ""}>{count}</small>' + (f'<em>{n} 集视频</em>' if n else '') + '</a>'
    links = "".join(f'<a href="{u}">{t}</a>' for t, u in (("勘误", "/kanwu.html"), *[x for x in MORE if x[0] != "勘误"], ("隐私", "/yinsi.html"), ("订阅更新", "/feed.xml")))
    pic = f'<img src="{xcx[1]}" alt="{xcx[2]}" width="160" height="160">' if xcx else ""
    head += ('</div></section><section class="fy-foot" id="xcx">' + pic +
             '<div><p><b>不用报班，今晚您自己就能给孩子讲一段。</b></p>'
             '<p class="fy-sub"><span class="fy-d">微信扫码，或搜“一孔录国学亲子共读”。</span><span class="fy-m">微信小程序“一孔录国学亲子共读”</span></p></div>'
             f'<nav class="fy-links fy-d" aria-label="站点信息">{links}</nav></section>'
             '<nav class="fy-links fy-m" aria-label="站点信息"><a href="/kanwu.html">勘误</a><a href="/fangfa.html">核验方法</a><a href="/about.html">关于</a><a href="/zhanghao/" class="fy-openme">更多</a></nav>'
             f'<footer class="fy-legal">{lang}<p>{copy} · 原文与古注为公版；一孔录写的文字按 <a href="https://creativecommons.org/licenses/by/4.0/deed.zh-hans" rel="license noopener" target="_blank">CC BY 4.0</a> 许可，署名并附原链接即可转载 · <a href="/about.html#zhuanzai">转载说明</a></p></footer></main>')
    i = s.index('</header>') + len('</header>')
    k = s.index('</footer>', i) + len('</footer>')
    rest = re.sub(r'<script src="/assets/kj\.js[^>]*></script>', "", s[k:])
    jump = re.search(r'<script>if\(location\.hash=="#xt"\).*?</script>', s[i:k])
    return s[:i] + (jump[0] if jump else "") + head + rest


def transcript(s, title):
    out = f'<h2>{title}</h2><small>本章暂无原页</small>'
    lines = re.findall(r'<span class="ju wxno"[^>]*>(.*?)</span>', s, re.S)
    if lines:
        info = json.loads(re.search(r'class="zjdata">(.+?)</script>', s, re.S)[1])
        for i, line in enumerate(lines):
            out += (f'<button type="button" class="fy-text-line" data-s="{i+1}">{escape(plain(line))}</button>'
                    f'<p>{escape(info[i]["bh"])}</p>')
    else:
        gist = re.search(r'<section class="gist ykan">(.*?)</section>', s, re.S)[1]
        for p in [re.search(r'<article>\s*(<p class="note">.*?</p>)', s, re.S)[1], *re.findall(r'<p\b[^>]*>(.*?)</p>', gist)]:
            out += '<p>' + escape(plain(p)) + '</p>'
    return out


def sentence_chars(s):
    """周易逐字框按句分开：{(页号, 句号): [(x, y, w, h)…]}。对不上数就不给。"""
    m = re.search(r'class="zjkj">(.*?)</script>', s, re.S)
    z, out, i = json.loads(m[1]).get("z", []) if m else [], {}, 0
    for n, t in re.findall(r'<span class="ju" id="s\d+" data-n="(\d+)"[^>]*>(.*?)</span>', s, re.S):
        k = len(HAN.findall(plain(t)))
        for q in z[i:i + k]:
            if q:
                out.setdefault((q[0], n), []).append(q[1:])
        i += k
    return out if i == len(z) else {}


def columns(a, pid, chars):
    """周易的句框是跨栏多边形，连句下小注一起框；书页只认一栏一框，也只框经文：按竖边切成栏，每栏收到本句的字。"""
    def rects(m):
        n, pts = m[1], [tuple(map(float, q.split(","))) for q in m[2].split()]
        cuts = []
        for x in sorted(x for x, _ in pts):
            if cuts and x - cuts[-1][-1] < 40: cuts[-1].append(x)
            else: cuts.append([x])
        cuts = [sum(c) / len(c) for c in cuts]
        out = []
        for l, r in zip(cuts, cuts[1:]):
            mid = (l + r) / 2
            ys = sorted(y0 + (y1 - y0) * (mid - x0) / (x1 - x0) for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]) if (x0 <= mid) != (x1 <= mid))
            out += [(l, t, r - l, b - t) for t, b in zip(ys[::2], ys[1::2])]
        mine = chars.get((pid, n), [])
        if mine:
            tight = []
            for l, t, w, h in out:
                c = [q for q in mine if l <= q[0] + q[2] / 2 < l + w and t - 20 <= q[1] + q[3] / 2 <= t + h + 20]
                cols = []
                for q in sorted(c, key=lambda q: q[0] + q[2] / 2):  # 几栏同高会并成一大块，按字再分栏
                    if cols and q[0] + q[2] / 2 - cols[-1][-1][0] - cols[-1][-1][2] / 2 < 60: cols[-1].append(q)
                    else: cols.append([q])
                for c in cols:
                    top, bot = min(q[1] for q in c) - 6, max(q[1] + q[3] for q in c) + 6
                    x0, x1 = (l, l + w) if w < 190 else (max(l, min(q[0] for q in c) - 8), min(l + w, max(q[0] + q[2] for q in c) + 8))
                    tight.append((x0, top, x1 - x0, bot - top))
            out = tight or out
        return "".join(f'<rect class="hl" data-s="{n}" x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h:.0f}"/>' for x, y, w, h in reversed(out))
    return re.sub(r'<polygon class="hl" data-s="(\w+)" points="([^"]+)"/>', rects, a)


def chapter_title(s, name, book):
    if book == "zhouyi":  # 周易 屯卦；周易 系辞上传第二章；周易 序卦传
        return re.sub(r"（.*|全篇", "", plain(re.search(r"<title>(.*?)[｜|]", s)[1]))
    no = plain(re.search(r'<span class="no">(.*?)</span>', s)[1])
    num = re.search(r'\d+(?:\.\d+)?', no)[0]
    if book in ("tangshi300", "qianjiashi", "guwenguanzhi"):  # 作者加诗题：李白 夜思
        return no.split("·")[-1].strip() + " " + plain(re.search(r'<h1>.*?</span>(.*?)</h1>', s, re.S)[1])
    if book == "shijing":  # 组名加篇名：周南 关雎
        return no.split("·")[1].split("第")[0].strip() + " " + plain(re.search(r'<h1>.*?</span>(.*?)</h1>', s, re.S)[1])
    if book == "lunyu":
        return no.split("·")[1].strip() + " " + num
    if book in ("sunzi", "xinjing", "tongjian"):
        num = ".".join(str(int(n)) for n in num.split("."))
    if "." in num:
        return name + " " + num
    if book == "daxue":
        return name + " " + plain(re.search(r'<span class="prog">(.*?)</span>', s)[1]).split(" · ")[0]
    return name + " 第 " + num + (" 讲" if book == "sanzijing" else " 章")


def leaf_name(pid):
    """图号不给人看，和 fanyue.js 的 sheetLabel 同一套写法。"""
    m = re.fullmatch(r"(?:p|[a-z]+\d*_|\d+-)?(\d+)([RLab]?)", pid)
    return f"第 {int(m[1])}" + {"R": " 页右半叶", "L": " 页左半叶", "a": " 叶前半", "b": " 叶后半"}.get(m[2], " 页") if m else pid


def watchable(s):
    """这一章现在就有放得出来的视频。"""
    m = re.search(r'<section class="video"([^>]*)>.*?</section>', s, re.S)
    return bool(m and "hidden" not in m[1] and 'class="vcov' in m[0])


def button(cls, glyph, label, text=""):
    return f'<button type="button" class="{cls}" aria-label="{label}">{icon(glyph)}{text}</button>'


def workbench(s, path, title, src, w, h, pid):
    # 宽屏首画。原文仍在 article 内，右栏使用同一个原页区。
    books = ""
    rest = ""  # 12-18 访客走查：前 6 部平铺，其余收进“全部 ▾”
    for i, (key, row) in enumerate(library(ROOT).items()):
        dest = "/" + row["u"].split("/")[1] + "/"
        active = ' aria-current="true"' if path.startswith(dest) else ''
        a = f'<a href="{escape(dest)}"{active}><b>{escape(row["b"])}</b><span>{escape(row["n"])}</span></a>'
        if i < 6: books += a
        else: rest += a
    if rest: books += f'<details class="fy-allbooks"><summary><b>全部</b><span>书目 ▾</span></summary><div>{rest}</div></details>'
    extra = ('<span class="fy-wide fy-badge">查证台</span>'
             '<form class="fy-wide fy-search" action="/search.html" role="search">'
             '<input name="q" aria-label="检索" placeholder="经文 / 字词 / 章号"><button type="submit">检索</button></form>'
             f'<div class="fy-wide fy-books">{books}</div>')
    pos = s.index('</a>', s.index(TOP)) + 4
    s = s[:pos] + extra + s[pos:]
    url = re.search(r'<link rel="canonical" href="([^"]+)"', s)[1]
    # 标题、录文、读音、白话和首句注解直接占据查证台原有的栅格。
    code = re.search(r'<p class="yyf">.*?<code>(.*?)</code>', s, re.S)
    citation = plain(code[1]) if code else ""
    where = re.search(r"卷(?:[〇一二三四五六七八九十]+[上下]?|[上下])第[^[]+(?=\[)", citation) or re.search(r"卷[^[]+(?=\[)", citation)  # 诗经有篇名叫“卷耳”
    _h1 = re.search(r'<h1>(?:<span class="no">.*?</span>)?(.*?)</h1>', s, re.S)
    chname = ('　' + escape(plain(_h1[1]))) if _h1 and plain(_h1[1]) and re.sub(r'^[\u4dc0-\u4dff] ', '', plain(_h1[1])) not in title else ''  # 12-18 访客走查：顶部写章句名
    heading = (f'<div class="fy-wide fy-addresses"><a href="{url}">URL: {url}</a><a href="{src}">IMG: {src}</a></div>'
               f'<div class="fy-wide fy-work-title"><b>引文核对 · {title}{chname}</b><span>{escape(where[0]) if where else ""}</span>{KAN if watchable(s) else ""}</div>'
               f'<div class="fy-wide fy-chapter-title"><strong>{title}</strong></div>')
    s = s.replace("<article>", "<article>" + heading, 1)
    figure = re.search(r'<figure class="yuanwen[^>]+>.*?</figure>', s, re.S)
    white = re.search(r'<section class="sec sec-白"[^>]*>.*?</section>', s, re.S)
    readings = re.search(r'data-reads="([^"]*)"', figure[0])
    sounds = "、".join(f"{r[0]} {r[2]}" for r in json.loads(unescape(readings[1]) or "[]")) if readings else ""
    play = "动读" if 'class="ldbtn"' in figure[0] else "本章暂无朗读"
    head = ('<section class="fy-preview fy-panel fy-original-text">'
            '<h2 class="fy-label"><span>全文录文</span><small>text</small>'
            f'<button type="button" class="fy-play">{icon("speaker")}{play}</button></h2>')
    after = ('</section><div class="fy-preview fy-sounds"><h2 class="fy-label">读音<small>readings</small></h2>'
             f'<div>{escape(sounds)}<a href="#zhuyin" class="fy-source">逐句拼音</a></div></div>')
    commentary = re.search(r'class="zjdata">(.*?)</script>', figure[0], re.S)
    info = (json.loads(commentary[1]) or [{}])[0] if commentary else {}
    lines = [*info.get("zhu", []), *info.get("jj", [])]
    notes = "".join('<p>' + escape(row[0]) + "".join(f'<small>{escape(x)}</small>' for x in row[1:] if x) + '</p>'
                    for row in lines)
    s = (s[:figure.start()] + head + figure[0] + after + s[figure.end():white.start()] +
         '<section class="fy-preview fy-panel fy-white"><h2 class="fy-label">白话<small>vernacular</small></h2>' +
         white[0] + '</section><section class="fy-preview fy-panel fy-notes">'
         '<h2 class="fy-label">注家<small>commentary</small></h2>'
         f'<div class="fy-quotes">{notes or "<p>本句未收注家原话，可查看全章。</p>"}</div></section>' + s[white.end():])
    panel = (f'<div class="fy-wide fy-pages"><span>原页大图 · {src.split("/")[-1].split("?")[0]}（{w:g} × {h:g} px）</span>'
             f'<a href="{src}">原图直链</a>{button("fy-prev","prev","上一页")}'
             f'<button class="fy-detail" type="button">{pid}</button>{button("fy-next","next","下一页")}</div>')
    return s.replace('</article>', '</article>' + panel, 1)


def chapter(s, path, book):
    index = data(ROOT, "fy/" + book + ".json") or {}
    name = escape(index.get("name") or re.search(r'class="mcv"[^>]*aria-label="([^"]+)"', s)[1])
    title = escape(chapter_title(s, name, book))
    match = re.search(r'<div class="yypane">((?:<a class="yyp".*?</a>\s*)+)</div>', s, re.S)
    sheets = ""
    # 周易一叶可在几卦里各出现一次，索引里的键带“@卦号”，照本章索引取
    keys = {k.split("@")[0]: k for p in index.get("pians", []) for c in p["chapters"] if c["url"] == path for k in c["pages"]} if book == "zhouyi" else {}
    chars = sentence_chars(s) if book == "zhouyi" else {}
    if match:
        offset = 0
        for entry in re.finditer(
            r'(<a class="yyp" href="(https://img\.yikonglu\.com/[\w./?=-]+)"[^>]*data-p="([\w-]+)"><svg viewBox="([^"]+)".*?</a>)',
            match[1], re.S
        ):
            a, src, pid, view = entry.groups()
            a = columns(a, pid, chars) if book == "zhouyi" else a
            sheets += match[1][offset:entry.start()]
            offset = entry.end()
            key = src.split("com/")[1].rsplit(".", 1)[0]
            key = keys.get(key, key)
            scan = index.get("scans", {}).get(key, {})
            _, _, w, h = map(float, view.split())
            w, h = scan.get("w", w), scan.get("h", h)
            if entry.start() == 0:
                label = scan.get("lb") or leaf_name(pid)
                lead = (src, w, h, label)
            sheets += (f'<div class="fy-sheet" data-page="{key}" style="--ratio:{w/h}" aria-label="原页 {scan.get("lb") or leaf_name(pid)}">'
                       f'<div class="fy-paper">{a}</div></div>')
        if not offset:
            raise ValueError("原页缺失")
        sheets += match[1][offset:]
        if sheets.count('class="fy-sheet"') != match[1].count('<a class="yyp"'):
            raise ValueError("原页结构")
        label = lead[3]
    elif book == "sanzijing" and path in {f"/sanzijing/{n}.html" for n in (18, 26, 27, 28)}:
        label = "录文页"
        sheets = (f'<div class="fy-sheet" data-page="text/{path.split("/")[-1][:-5]}" aria-label="录文页">'
                  '<div class="fy-paper fy-transcript">' + transcript(s, title) + '</div></div>')
    else:
        raise ValueError("无原页")
    audio = 'class="ldbtn"' in s
    speech = ("动读" if audio else "本章暂无朗读")
    voice = button("fy-voice", "speaker", speech, "动读" if audio else "暂无朗读")
    if not audio:
        voice = voice.replace('<button ', '<button disabled ')
    # 上一章、看讲读、下一章。没视频的章不出中间那个键
    line = [c["url"] for p in index.get("pians", []) for c in p["chapters"]]
    at = line.index(path) if path in line else -1
    near = lambda i, cls, t: f'<a class="{cls}" href="{line[i]}">{t}</a>' if 0 <= i < len(line) and at >= 0 else f'<a class="{cls}" hidden>{t}</a>'
    bar = ('<div class="fy-chbar">' + near(at - 1, "fy-chprev", "上一章")
           + f'<button type="button" class="fy-go fy-kan"{"" if watchable(s) else " hidden"}>看讲读</button>' + near(at + 1, "fy-chnext", "下一章") + '</div>')
    where = title[len(name) + 1:] if title.startswith(name + " ") else title  # 书名已在左边，章名里不再重复
    root = ('<div class="fy-stage fy-stream"><div class="fy-volume">'
            # 顶栏中间是章名（点它开目录），页号是次要信息、放左下角小标签；两个节点沿用旧类名，脚本和旧缓存页才对得上
            f'<div class="fy-stream-top"><a href="/" aria-label="返回书架">{icon("prev")}</a><strong>{name}</strong>'
            f'{button("fy-prev","prev","上一页")}<button type="button" class="fy-sheet-index" aria-label="{title}，打开目录">{where}</button>'
            f'{button("fy-next","next","下一页")}{button("fy-mark","mark","本章书签")}{THEME}</div>'
            f'<div class="fy-strip" role="region" aria-label="{name}原页">{sheets}</div>'
            f'<span class="fy-chapter-number" aria-live="polite" data-ch="{title}">{label}</span>'
            + bar + '<nav class="fy-stream-nav" aria-label="阅读工具">'
            f'{button("fy-list","list","目录","目录")}{voice}{button("fy-text","note","释读","释读")}'
            f'{button("fy-full","expand","全屏","全屏")}</nav></div></div>')
    if not match:
        return s.replace("<article>", '<article>' + root, 1)
    a, b = match.span(1)
    s = s[:a] + root + s[b:]
    return workbench(s, path, title, *lead)


def transform(html, rel):
    """未识别的模板或不完整输入原封返回，不给下一次构建留下半套外壳。"""
    try:
        rel = str(rel).replace("\\", "/").lstrip("/")
        if reason(html, rel):
            return html
        path = "/" + re.sub(r"(^|/)index\.html$", r"\1", rel)
        head, body = html.split("</head>", 1)
        body, end = body.rsplit("</body>", 1)
        head = STYLE.sub("", WAIT.sub("", head))
        body = SCRIPT.sub("", body)
        if "fy-wait" in head or "/fanyue/fanyue.js" in body:
            return html
        tag = re.search(r'<body(?: class="([^"]*)")?>', body)
        if not tag or TOP not in body or "</div></header>" not in body:
            return html
        classes = (tag[1] or "").split()
        home = "pg-home" in classes and "kjsy" in classes
        body = body.replace('class="nvbk">书目</a>', 'class="nvbk">书目</a><a href="/shipin/" class="nvsp">视频</a>', 1)
        body = body.replace('class="nvss">检索</a>', f'class="nvss" aria-label="检索">{icon("search")}<span>检索</span></a>', 1)
        if home:
            body = lobby(body)
            head = re.sub(r'<link rel="preload" as="image" href="/assets/kj/[^>]*>|<link rel="stylesheet" href="/assets/kj\.css[^>]*>', "", head)
        elif not re.search(r"<main\b", body) or "</main>" not in body:
            return html
        book = rel.split("/")[0]
        bound = book in BOOKS and "pg-chapter" in classes
        if bound:
            if not re.search(r'<main class="wrap chapter">\s*<article>', body):
                return html
            joined = chapter(head + "</head>" + body, path, book)
            head, body = joined.split("</head>", 1)
            pre = f'<link rel="preload" href="/data/fy/{book}.json" as="fetch" crossorigin>'
            if pre not in head:
                head += pre
            head += BOOT
            body += FUSE
            classes.append("fy-bound")
            if 'class="yypane"' in body:
                classes.append("fy-scan")
        classes.extend(("fy", "fy-home" if home else "fy-shell"))
        if rel in ("shumu/index.html", "search.html", "shipin/index.html"): classes.append("fy-clean")  # 12-18 访客走查：书架、检索去旧顶栏（手机）与今日条
        body = body.replace(tag[0], f'<body class="{" ".join(classes)}" data-fy-shell="1">', 1)
        notes = 'id="pizhu"' in body or ('class="yuanwen' in body and '<nav class="pn"' in body)
        account, nav = menu(path, home, notes)
        body = body.replace("</div></header>", account + THEME + "</div></header>", 1)
        for old, new in TINT:
            head = head.replace(old, new, 1)
        head += "".join(f'<link rel="stylesheet" href="/fanyue/{x}?v={VERSION}">' for x in ASSETS[:2])
        script = f'<script defer src="/fanyue/fanyue.js?v={VERSION}"></script>'
        return head + "</head>" + body + nav + script + "</body>" + end
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, ArithmeticError, RecursionError):
        return html


def convert(root, rel):
    return transform((root / rel).read_bytes().decode("utf-8"), rel)


def check():
    """只读审计。原文、链接和表单按出现次数比较，允许增加导航与读音等内容。"""
    from html.parser import HTMLParser

    class Inventory(HTMLParser):
        def __init__(self, source):
            super().__init__(convert_charrefs=False)
            self.items = Counter()
            self.ids = Counter()
            self.opaque = None
            self.anchor = None
            self.feed(source)
            self.close()

        def handle_starttag(self, tag, attrs):
            attr = dict(attrs)
            if tag in ("script", "style"):
                self.opaque = tag
            if "id" in attr:
                self.ids[attr["id"]] += 1
            if tag == "a" and "href" in attr:
                self.anchor = [attr["href"], ""]
            if tag in ("input", "textarea", "select", "image") or tag == "link" and attr.get("rel") == "canonical":
                self.items[tag, self.get_starttag_text()] += 1

        def handle_endtag(self, tag):
            if tag == self.opaque:
                self.opaque = None
            if tag == "a" and self.anchor is not None:
                self.items["链接", tuple(self.anchor)] += 1
                self.anchor = None

        def handle_data(self, value):
            if not self.opaque and value.strip():
                self.items["文本", value.strip()] += 1
                if self.anchor is not None:
                    self.anchor[1] += value

        def handle_charref(self, name):
            self.handle_data("&#" + name + ";")

        def handle_entityref(self, name):
            self.handle_data("&" + name + ";")

    counts, totals = Counter(), Counter()
    for file in ROOT.rglob("*.html"):
        rel = file.relative_to(ROOT).as_posix()
        old = file.read_bytes().decode("utf-8")
        new = transform(old, rel)
        assert transform(new, rel) == new, rel
        skip = reason(old, rel)
        if skip:
            assert new == old, rel
            counts[skip] += 1
            continue
        assert new != old and "fy-wait" not in new, rel
        counts["翻读" if "fy-bound" in new else "外壳"] += 1
        assert all(new.count("/fanyue/" + asset + "?v=") == 1 for asset in ASSETS), rel
        assert new.count('class="fy-nav"') == 1 and 'class="fy-login"' in new, rel
        if "fy-bound" in new:
            assert new.count('href="/data/fy/') == 1 and 'class="fy-volume"' in new, rel
        a, b = Inventory(old), Inventory(new)
        assert not a.items - b.items, (rel, (a.items - b.items).most_common(1))
        assert all(n <= max(a.ids[k], 1) for k, n in b.ids.items()), rel
        for (kind, value), n in a.items.items():
            totals[kind] += n
        for kind, pattern in (("form", r"<form\b.*?</form>"),
                              ("ld+json", r'<script type="application/ld\+json">.*?</script>')):
            originals = Counter(re.findall(pattern, old, re.S))
            after = Counter(re.findall(pattern, new, re.S))
            assert not originals - after, (rel, kind)
            if kind == "ld+json":
                assert originals == after, rel
            totals[kind] += sum(originals.values())
    print(dict(counts), dict(totals))


def main():
    global ROOT
    if sys.argv[1:] == ["--check"]:
        check()
        return
    if sys.argv[1:2] == ["--node"]:
        import subprocess
        args = ["node", str(HERE / "样页" / "核对.cjs"), *sys.argv[2:]]
        paths = json.loads(subprocess.check_output([*args, "--paths"]))
        content = json.dumps([convert(ROOT, rel) for rel in paths], ensure_ascii=False).encode()
        raise SystemExit(subprocess.run([*args, "--stdin"], input=content).returncode)
    if len(sys.argv) != 3:
        raise SystemExit("python fy_shell.py 源目录 目标目录")
    ROOT, dest = [Path(x).resolve() for x in sys.argv[1:]]
    if not ROOT.is_dir() or ROOT == dest or ROOT in dest.parents:
        raise SystemExit("请指定源目录和独立的输出目录")
    counts = Counter()
    for file in ROOT.rglob("*.html"):
        rel = file.relative_to(ROOT).as_posix()
        old = file.read_bytes().decode("utf-8")
        new = transform(old, rel)
        counts["转换" if new != old else reason(old, rel) or "未知"] += 1
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(new.encode("utf-8"))
    print(dict(counts))


if __name__ == "__main__":
    main()
