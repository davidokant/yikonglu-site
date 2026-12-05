# 12-05 《近悦远来》试玩页：共享盘成品 tar（按 youxi.json 记的 sha256 核对）解到 tools/root/jinyue/，换标题、补描述与分享卡片。
# 用法：python3 tools/jinyue_page.py（游戏改版后改 youxi.json 的“近悦远来”包与 sha，重跑一次再建站）
import hashlib, html, json, os, re, shutil, sys, tarfile
HERE = os.path.dirname(os.path.abspath(__file__))
C = json.load(open(os.path.join(HERE, "youxi.json"), encoding="utf-8"))["近悦远来"]
if hashlib.sha256(open(C["包"], "rb").read()).hexdigest() != C["sha"]: sys.exit("sha 对不上：" + C["包"])
O = os.path.join(HERE, "root", "jinyue")
if os.path.isdir(O): shutil.rmtree(O)
os.makedirs(os.path.join(O, "assets"))
with tarfile.open(C["包"]) as t:
    for m in t.getmembers():
        if not m.isfile(): continue
        if m.name == "jinyue/index.html": s = t.extractfile(m).read().decode("utf-8"); continue
        n = re.fullmatch(r"jinyue/assets/([\w-]+\.webp)", m.name)
        if not n: sys.exit("包里有不该有的文件：" + m.name)
        open(os.path.join(O, "assets", n.group(1)), "wb").write(t.extractfile(m).read())
e = lambda x: html.escape(x, quote=True)
meta = (f'<title>{e(C["标题"])}</title><meta name="description" content="{e(C["摘要"])}">'
        '<meta name="robots" content="noindex"><link rel="canonical" href="https://yikonglu.com/jinyue/"><link rel="icon" href="/assets/seal-180.png">'
        f'<meta property="og:type" content="website"><meta property="og:site_name" content="一孔录"><meta property="og:title" content="{e(C["标题"])}">'
        f'<meta property="og:description" content="{e(C["摘要"])}"><meta property="og:url" content="https://yikonglu.com/jinyue/">'
        '<meta property="og:image" content="https://yikonglu.com/assets/og.jpg"><meta name="twitter:card" content="summary_large_image">')
s, k = re.subn(r"<title>.*?</title>", lambda _: meta, s, count=1)
if k != 1: sys.exit("页面里没有 <title>")
open(os.path.join(O, "index.html"), "w", encoding="utf-8").write(s)
print("jinyue", len(os.listdir(os.path.join(O, "assets"))))
