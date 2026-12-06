#!/usr/bin/env python3
"""生僻字网页字体（12-06 主人点卡“补生僻字字体”）。
扫站点里实际出现的 CJK 扩展区字（扩展 A：U+3400—4DBF；扩展 B 及以后：U+20000—3FFFF），
从开源字体 Jigmo（字雲，上地宏一，CC0）里按需子集，出两份小字体：
  tools/root/fonts/ykrare-a.woff2（扩展 A）、ykrare-b.woff2（扩展 B 及以后），字表 ykrare.json；
再把 tools/style.css 里“ykrare 起/止”两行注释之间的 @font-face 换成新的（unicode-range 只列这些字）。
样式表里各处正文字体栈都在 serif 前加了 "YKRare"：系统字体有这个字就用系统的，没有才用它。
用法：python3 tools/yk_rare.py docs   （check.py 发现页面有字表外的扩展区字会拦，跑这个再重建）
字体源：npm 包 fontpkg-jigmo 2025.9.12（三个 TTF 与官方 Jigmo-20250912.zip 逐字节相同），下载后核 sha256。
"""
import os, re, sys, json, glob, hashlib, tarfile, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "docs")
FD = os.path.join(HERE, "root", "fonts")
CSS = os.path.join(HERE, "style.css")
TGZ = "https://registry.npmjs.org/fontpkg-jigmo/-/fontpkg-jigmo-2025.9.12.tgz"
SHA = "8d6d08934a5adbe207183aa1b89b7f505ccb6aee9344bb100ab8639314217e44"
CACHE = "/tmp/ykrare-jigmo"
RARE = re.compile("[㐀-䶿\U00020000-\U0003ffff]")

def scan(out):
    s = set()
    for f in glob.glob(os.path.join(out, "**", "*.*"), recursive=True):
        if f.endswith((".html", ".json", ".txt")) and "/fonts/" not in f:
            s |= set(RARE.findall(open(f, encoding="utf-8", errors="ignore").read()))
    return s

def fonts():
    d = os.path.join(CACHE, "package")
    if not os.path.exists(os.path.join(d, "Jigmo2.ttf")):
        os.makedirs(CACHE, exist_ok=True); p = os.path.join(CACHE, "j.tgz")
        urllib.request.urlretrieve(TGZ, p)
        h = hashlib.sha256(open(p, "rb").read()).hexdigest()
        if h != SHA: sys.exit(f"字体包 sha256 不符：{h}")
        with tarfile.open(p) as t:
            t.extractall(CACHE, members=[m for m in t.getmembers() if m.name.endswith((".ttf", "LICENSE"))], filter="data")
    return [os.path.join(d, n) for n in ("Jigmo.ttf", "Jigmo2.ttf", "Jigmo3.ttf")]

def build(chars):
    from fontTools import subset
    from fontTools.ttLib import TTFont
    os.makedirs(FD, exist_ok=True)
    srcs = [(f, TTFont(f, lazy=True).getBestCmap()) for f in fonts()]
    faces, got, miss = [], [], []
    for tag, part in (("a", sorted(c for c in chars if ord(c) <= 0xFFFF)), ("b", sorted(c for c in chars if ord(c) > 0xFFFF))):
        if not part: continue
        by = {}
        for c in part:
            f = next((f for f, cm in srcs if ord(c) in cm), None)
            (by.setdefault(f, []) if f else miss).append(c)
        for i, (f, cs) in enumerate(sorted(by.items())):
            name = f"ykrare-{tag}{i or ''}.woff2"
            o = subset.Options(); o.flavor = "woff2"; o.layout_features = []; o.name_IDs = [0, 1, 2, 3, 4, 5, 6]; o.notdef_outline = False
            ft = TTFont(f); sb = subset.Subsetter(o); sb.populate(unicodes=[ord(c) for c in cs]); sb.subset(ft)
            ft.flavor = "woff2"; ft.save(os.path.join(FD, name))
            rng = ",".join(f"U+{ord(c):X}" for c in cs)
            faces.append(f'@font-face{{font-family:"YKRare";src:url(/fonts/{name}) format("woff2");unicode-range:{rng};font-display:swap}}')
            got += cs
    for f in glob.glob(os.path.join(FD, "ykrare-*.woff2")):
        if os.path.basename(f) not in "".join(faces): os.remove(f)
    json.dump({"字体": "Jigmo 2025-09-12（CC0）", "字": "".join(sorted(got)), "缺": "".join(miss)}, open(os.path.join(FD, "ykrare.json"), "w", encoding="utf-8"), ensure_ascii=False)
    css = open(CSS, encoding="utf-8").read()
    blk = "/* ykrare 起：tools/yk_rare.py 生成，别手改 */\n" + "\n".join(faces) + "\n/* ykrare 止 */"
    css = re.sub(r"/\* ykrare 起.*?/\* ykrare 止 \*/", lambda m: blk, css, flags=re.S) if "ykrare 起" in css else blk + "\n" + css
    open(CSS, "w", encoding="utf-8").write(css)
    return got, miss

if __name__ == "__main__":
    ch = scan(OUT)
    got, miss = build(ch)
    print(f"扩展区字 {len(ch)} 个，入字体 {len(got)} 个" + (f"；Jigmo 也没有：{''.join(miss)}" if miss else "") + "。改了 style.css，须重建。")
