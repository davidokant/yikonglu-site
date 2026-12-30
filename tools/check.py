#!/usr/bin/env python3
"""发版前检查：python3 tools/check.py docs。有问题打印出来并以非零退出，别推。"""
import os, re, sys, glob, json, subprocess
out = sys.argv[1] if len(sys.argv) > 1 else "docs"
bad = []
css = open(os.path.join(out, "style.css"), encoding="utf-8").read()
css_nc = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
if css_nc.count("{") != css_nc.count("}"): bad.append(f"style.css 花括号不配对：{{ {css_nc.count('{')} 对 }} {css_nc.count('}')}")
WORDS = ["一孔按", "Codex", "标题问", "封面问", "片头问", "短片问", "标题候选", "本集只上", "外参", "工坊", "定版稿", "插科", "特别期", "发布线程", "主人选定", "待主人", "主人選定", "主人定", "主人看片", "主人在", "一孔之见：一孔之见", "一孔之見：一孔之見", "片里照", "片裡照", "无明显误读", "無明顯誤讀", "带读包", "帶讀包", "", "", ""]
# 11-27 内部说法全项目一份：规范/闸/内部词.txt（词、re: 正则、不算: 放行；换: 行是建站替换，不在这里查）。只查页面正文 <main>。
NB = "/mnt/project-files/一孔学-内-自媒体/规范/闸/内部词.txt"
NB_W, NB_R, NB_OK = [], [], []
if os.path.exists(NB):
    for ln in open(NB, encoding="utf-8"):
        w = ln.rstrip("\n").split("  #")[0].strip()
        if not w or w.startswith(("#", "换:", "換:")): continue
        if w.startswith("re:"): NB_R.append(re.compile(w[3:]))
        elif w.startswith("不算:"): NB_OK.append(re.compile(w[3:]))
        else: NB_W.append(w)
n = 0
for f in glob.glob(os.path.join(out, "**", "*.*"), recursive=True):
    if not f.endswith((".html", ".json", ".xml", ".js", ".css", ".txt")): continue
    n += f.endswith(".html")
    t = open(f, encoding="utf-8").read()
    t = re.sub(r"塞外[参參]狼", "", t)  # 12-26 通鉴 049“廣漢塞外參狼羌”，参狼是羌人部名
    t = re.sub(r"[木铁石陶织绣]工坊", "", t)  # 讲稿今例里的“木工坊”等是普通词，不是内部说法
    jr = "/jieru/" in f.replace(os.sep, "/")  # 12-18 接入页列客户端名（OpenAI Codex 命令行），只这页放行 Codex
    for w in WORDS:
        if jr and w == "Codex": continue
        if w in t: bad.append(f"{f} 含内部字样或占位符 {w!r}")
    if re.search(r"(?<!开始 · )(?<!开始，)(?<!開始 · )(?<!開始，)逐字[读讀]經?经?典原文", t): bad.append(f"{f} 有旧标语“逐字读经典原文”，没带“从《论语》开始”")  # 11-16 标语统一
    if re.search(r"主人\s*\d{1,2}-\d{1,2}", t): bad.append(f"{f} 含内部定稿记录（主人+日期）")
    if f.endswith(".html") and (m := re.search(r">([a-z]{2,6}_[a-z0-9_]+)<", t)): bad.append(f"{f} 有没翻出的界面字键 {m.group(1)!r}")
    if f.endswith(".html") and t.count("<main") != t.count("</main>"): bad.append(f"{f} <main> 不配对")
    if f.endswith(".html") and NB_W and (mm := re.search(r"<main.*?</main>", t, re.S)):
        mt = re.sub(r"<[^>]+>", "", re.sub(r"<(script|style)\b.*?</\1>", "", mm.group(0), flags=re.S))
        for o in NB_OK: mt = o.sub("", mt)
        for w in NB_W:
            if jr and w == "Codex": continue
            if w in mt: bad.append(f"{f} 正文含内部说法 {w!r}（规范/闸/内部词.txt）")
        for r in NB_R:
            if (m2 := r.search(mt)): bad.append(f"{f} 正文含内部说法 {m2.group()!r}")
# 12-06 生僻字字体闸：页面里的扩展区字（扩展 A、扩展 B 及以后）都要在 /fonts/ykrare.json 字表里，否则手机上可能显示方框
try:
    _have = set(json.load(open(os.path.join(out, "fonts", "ykrare.json"), encoding="utf-8"))["字"])
    _rare = re.compile("[\u3400-\u4dbf\U00020000-\U0003ffff]"); _new = set()
    for f in glob.glob(os.path.join(out, "**", "*.*"), recursive=True):
        if f.endswith((".html", ".json", ".txt")) and "/fonts/" not in f: _new |= set(_rare.findall(open(f, encoding="utf-8", errors="ignore").read())) - _have
    if _new: bad.append(f"生僻字字体缺 {''.join(sorted(_new))}：跑 python3 tools/yk_rare.py docs 再重建")
except FileNotFoundError:
    bad.append("缺 fonts/ykrare.json：跑 python3 tools/yk_rare.py docs 再重建")
try:
    def _sm_old():  # 11-18 起站点地图分卷：总目录 sitemap.xml＋sitemap-*.xml；旧版是单个 sitemap.xml
        ls = subprocess.run(["git", "ls-tree", "--name-only", "HEAD", out + "/"], capture_output=True, text=True).stdout.split()
        fs = [x for x in ls if re.fullmatch(r".*/sitemap(-[a-z-]+)?\.xml", x) and not x.endswith("sitemap-images.xml")]
        return sum(subprocess.run(["git", "show", "HEAD:" + x], capture_output=True, text=True).stdout.count("<url>") for x in fs)
    old = _sm_old()
    new = sum(open(f, encoding="utf-8").read().count("<url>") for f in glob.glob(os.path.join(out, "sitemap*.xml")) if not f.endswith("sitemap-images.xml"))
    if old and new < old * 0.97 and not os.environ.get("YK_SM_SHRINK"): bad.append(f"sitemap 页数从 {old} 掉到 {new}（构建依赖缺了？）")
except Exception as e:
    pass
# 12-26 逐句闸：章单出的书（孙子、心经、通鉴）每段的每一句都要有逐句拼音和逐句白话；卷四十四上站时漏跑 zhangdan.py zhuyin，67 段都没有
_zy = {}
for f in glob.glob(os.path.join(out, "**", "*-*", "index.html"), recursive=True) + [x for b in ("shijing", "tangshi300", "qianjiashi", "guwenguanzhi", "baijiaxing", "qianziwen") for x in glob.glob(os.path.join(out, "**", b, "[0-9]*", "index.html"), recursive=True)]:
    m = re.search(r"/(tongjian|sunzi|xinjing)/(\d+)-\d+/index\.html$", f.replace(os.sep, "/")) or re.search(r"/(shijing|tangshi300|qianjiashi|guwenguanzhi|baijiaxing|qianziwen)/(\d{3})/index\.html$", f.replace(os.sep, "/"))
    if not m: continue
    t = open(f, encoding="utf-8").read()
    k = len(re.findall(r'<span [^>]*\bid="s\d+" data-n', t))
    if not (k and k == t.count('class="zyju"') == len(re.findall(r'<p class="zypy">[^<]*\w', t)) == t.count("<b>意思：</b>")): _zy.setdefault(f"{m[1]} 第 {m[2]} 卷（篇）", []).append(f)
for k, v in sorted(_zy.items()): bad.append(f"{k} 有 {len(v)} 段缺逐句拼音或逐句白话，如 {v[0]}：先跑 python3 tools/zhangdan.py zhuyin <书名> 再重建")
for b in bad[:50]: print("✗", b)
print(f"检查 {n} 个页面：" + ("通过" if not bad else f"{len(bad)} 处问题"))
sys.exit(1 if bad else 0)
