# 11-30 游戏试玩页：把共享盘的成品（发布用片段，没有外层骨架）套上整页骨架，写到 tools/root/youxi/index.html，建站时原样拷到 /youxi/。
# 用法：python3 tools/youxi_page.py（游戏改版后重跑一次再建站）
import hashlib, html, json, os, re, shutil, tarfile
HERE = os.path.dirname(os.path.abspath(__file__))
C = json.load(open(os.path.join(HERE, "youxi.json"), encoding="utf-8"))
import sys
SRC = sys.argv[1] if len(sys.argv) > 1 else C["源"]  # 可临时指定成品路径
# 12-04 共享盘裸放的文件会被改动：页面和图包都先按 sha256.txt 核对，对不上就停
SHA = {l.split()[1]: l.split()[0] for l in open(C["sha"], encoding="utf-8") if len(l.split()) == 2} if C.get("sha") else {}
def chk(f):
    if os.path.basename(f) in SHA and hashlib.sha256(open(f, "rb").read()).hexdigest() != SHA[os.path.basename(f)]: sys.exit("sha 对不上：" + f)
chk(SRC)
s = open(SRC, encoding="utf-8").read()
s = re.sub(r'<meta name="claude:[^>]*>\n?', "", s)
s = re.sub(r"（主人[^）]*）", "", s)  # 去掉源码注释里的内部记录（建站检查不许“主人+日期”）
s = re.sub(r"<title>.*?</title>\n?", "", s, count=1)
e = lambda x: html.escape(x, quote=True)
head = ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
        f'<title>{e(C["标题"])}</title><meta name="description" content="{e(C["摘要"])}">'
        '<meta name="robots" content="noindex"><link rel="canonical" href="https://yikonglu.com/youxi/">'
        '<link rel="icon" href="/assets/seal-180.png">'
        f'<meta property="og:type" content="website"><meta property="og:site_name" content="一孔录"><meta property="og:title" content="{e(C["标题"])}">'
        f'<meta property="og:description" content="{e(C["摘要"])}"><meta property="og:url" content="https://yikonglu.com/youxi/">'
        '<meta property="og:image" content="https://yikonglu.com/assets/og.jpg"><meta name="twitter:card" content="summary_large_image">'  # 11-30 分享卡片（先用全站默认图）
        '<style>:root{color-scheme:light;padding:env(safe-area-inset-top,0px) 0 env(safe-area-inset-bottom,0px)}body{margin:0;font:14px system-ui,sans-serif}img{max-width:100%}[hidden]{display:none!important}</style>'
        '</head><body>')
os.makedirs(os.path.join(HERE, "root", "youxi"), exist_ok=True)
if C.get("图包"):  # 图只认 assets/ 下的 webp 和 art.json
    chk(C["图包"]); A = os.path.join(HERE, "root", "youxi", "assets")
    if os.path.isdir(A): shutil.rmtree(A)
    os.makedirs(A)
    with tarfile.open(C["图包"]) as t:
        for m in t.getmembers():
            n = os.path.basename(m.name)
            if not m.isfile(): continue
            if os.path.dirname(m.name).strip("./") != "assets" or not re.fullmatch(r"[\w-]+\.(webp|json)", n): sys.exit("图包里有不该有的文件：" + m.name)
            open(os.path.join(A, n), "wb").write(t.extractfile(m).read())
    print("assets", len(os.listdir(A)))
open(os.path.join(HERE, "root", "youxi", "index.html"), "w", encoding="utf-8").write(head + s + "</body></html>\n")
print("ok", len(s))
