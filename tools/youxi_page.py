# 11-30 游戏试玩页：把共享盘的成品（发布用片段，没有外层骨架）套上整页骨架，写到 tools/root/youxi/index.html，建站时原样拷到 /youxi/。
# 用法：python3 tools/youxi_page.py（游戏改版后重跑一次再建站）
import html, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
C = json.load(open(os.path.join(HERE, "youxi.json"), encoding="utf-8"))
import sys
s = open(sys.argv[1] if len(sys.argv) > 1 else C["源"], encoding="utf-8").read()  # 可临时指定成品路径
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
open(os.path.join(HERE, "root", "youxi", "index.html"), "w", encoding="utf-8").write(head + s + "</body></html>\n")
print("ok", len(s))
