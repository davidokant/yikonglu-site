"""12-14 翻读铺全站：给每部有原页的书写一份翻读索引 /data/fy/<书>.json，前端据此连续翻页。
结构：{book, name, pians:[{key, url, chapters:[{id, url, title, pages:[原页键…], z, t}]}], scans:{原页键:{src,w,h,pid}}, seq:[全书原页键按翻页次序]}
原页键＝图址去域名去扩展名（各册不撞号）；pid 是章页逐字框 z 里用的页号。pages 取章页原页面板实有的页（不靠 z），
seq 按章序首次出现排，两张 pNNN 之间缺的号若图仓里有图（整页注文）就补进去，标 gap。建站末尾跑（chetui 之后）。"""
import os, re, json, sys

BOOKS = {"lunyu": "论语", "mengzi": "孟子", "daodejing": "道德经", "sanzijing": "三字经", "daxue": "大学", "zhongyong": "中庸",
         "sunzi": "孙子兵法", "xinjing": "心经", "tongjian": "资治通鉴", "shijing": "诗经", "tangshi300": "唐诗三百首", "qianjiashi": "千家诗", "guwenguanzhi": "古文观止", "baijiaxing": "百家姓", "qianziwen": "千字文", "zhouyi": "周易"}
IMGROOT = os.environ.get("YK_IMG_DIR", "/home/user/yikonglu-img")
YYP = re.compile(r'<a class="yyp"[^>]*?data-p="([^"]+)"[^>]*><svg viewBox="0 0 ([\d.]+) ([\d.]+)"[^>]*><image href="https://img\.yikonglu\.com/([^"?]+)(\?[^"]*)?"')


def S(t):
    global _CC
    if _CC is None: _CC = __import__("opencc").OpenCC("t2s")
    return _CC.convert(t)


_CC = None


def key_of(path): return os.path.splitext(path)[0]


def chapter(path):
    h = open(path, encoding="utf-8").read()
    m = re.search(r'class="zjkj"[^>]*>(.*?)</script>', h, re.S)
    d = json.loads(m.group(1)) if m else {}
    pages, scans = [], {}
    for pid, w, hh, p, q in YYP.findall(h):
        k = key_of(p)
        if k not in pages: pages.append(k)
        scans[k] = {"src": "https://img.yikonglu.com/" + p + (q or "").replace("&amp;", "&"), "w": float(w), "h": float(hh), "pid": pid}
        if not re.fullmatch(r"p\d+", pid):  # 宋本《周易》页号是“9R”“t133L”，读者看不懂：带上“上经第七叶前半”这样的叶名
            m2 = re.search(re.escape(f'data-p="{pid}"') + r'><svg[^>]*? aria-label="([^"《]+叶[^"《]*|[^"《]+葉[^"《]*)"', h)
            if m2 and "/zhouyi/" in "/" + p: scans[k]["lb"] = S(m2.group(1))
    ti = re.search(r"<title>(.*?)[｜|]", h)
    return {"pages": pages, "z": bool(d.get("z")), "t": "t" in d, "title": ti.group(1) if ti else ""}, scans


def listing(b, bd):
    """返回 [(篇键, 篇网址, [(章id, 文件, 网址)])]，按书序。"""
    idx = open(os.path.join(bd, "index.html"), encoding="utf-8").read()
    sub = []
    for s in re.findall(rf'href="/{b}/([a-z][a-z0-9-]*)/"', idx):
        if s not in sub and os.path.exists(os.path.join(bd, s, "1.html")): sub.append(s)
    if b == "zhouyi":  # 2027-01-02 周易：64 卦在根目录（/zhouyi/N.html），按上经、下经分；系辞以下一传一个子目录
        gua = {"shang-jing": range(1, 31), "xia-jing": range(31, 65)}
        return [(s, f"/{b}/{s}/", [(str(n), os.path.join(bd, f"{n}.html"), f"/{b}/{n}.html") for n in r]) for s, r in gua.items()] + [
            (s, f"/{b}/{s}/", [(f"{s}/{k}", os.path.join(bd, s, f"{k}.html"), f"/{b}/{s}/{k}.html")
                               for k in sorted(int(f[:-5]) for f in os.listdir(os.path.join(bd, s)) if re.fullmatch(r"\d+\.html", f))]) for s in sub]
    if sub:  # 论语式：/书/篇/N.html
        return [(s, f"/{b}/{s}/", [(f"{s}/{k}", os.path.join(bd, s, f"{k}.html"), f"/{b}/{s}/{k}.html")
                                   for k in sorted(int(f[:-5]) for f in os.listdir(os.path.join(bd, s)) if re.fullmatch(r"\d+\.html", f))]) for s in sub]
    fl = [f for f in os.listdir(bd) if re.fullmatch(r"\d+\.\d+\.html", f)]
    if fl:  # 孟子式：/书/卷.章.html
        g = {}
        for f in sorted(fl, key=lambda f: tuple(int(x) for x in f[:-5].split("."))):
            g.setdefault(f.split(".")[0], []).append((f[:-5], os.path.join(bd, f), f"/{b}/{f}"))
        return [(k, f"/{b}/", v) for k, v in g.items()]
    dl = [f for f in os.listdir(bd) if re.fullmatch(r"\d+-\d+", f) and os.path.exists(os.path.join(bd, f, "index.html"))]
    if dl:  # 孙子、通鉴式：/书/卷-段/
        g = {}
        for f in sorted(dl, key=lambda f: tuple(int(x) for x in f.split("-"))):
            g.setdefault(f.split("-")[0], []).append((f, os.path.join(bd, f, "index.html"), f"/{b}/{f}/"))
        return [(k, f"/{b}/{k}/" if os.path.exists(os.path.join(bd, k, "index.html")) else f"/{b}/", v) for k, v in g.items()]
    tl = sorted(f for f in os.listdir(bd) if re.fullmatch(r"\d{3}", f) and os.path.exists(os.path.join(bd, f, "index.html")))
    if tl:  # 诗经式：/书/三位篇序/，按面包屑里的组（周南、召南）分
        g = {}
        for f in tl:
            p = os.path.join(bd, f, "index.html"); m = re.search(rf'<p class="crumb">.*?href="/{b}/([a-z][a-z0-9-]*)/"', open(p, encoding="utf-8").read(), re.S)
            g.setdefault(m.group(1), []).append((f, p, f"/{b}/{f}/"))
        return [(k, f"/{b}/{k}/", v) for k, v in g.items()]
    fl = sorted((f for f in os.listdir(bd) if re.fullmatch(r"\d+\.html", f)), key=lambda f: int(f[:-5]))
    return [("", f"/{b}/", [(f[:-5], os.path.join(bd, f), f"/{b}/{f}") for f in fl])]


def fill_gaps(seq, scans):
    out = []
    for k in seq:
        m = re.fullmatch(r"(.*/p)(\d+)", k)
        if out and m:
            pm = re.fullmatch(re.escape(m.group(1)) + r"(\d+)", out[-1])
            if pm:
                a, b2, wd = int(pm.group(1)), int(m.group(2)), len(m.group(2))
                if 0 < b2 - a <= 6:
                    for n in range(a + 1, b2):
                        g = f"{m.group(1)}{n:0{wd}d}"
                        if g in scans: continue
                        for ext in (".jpg", ".webp", ".png"):
                            if os.path.exists(os.path.join(IMGROOT, g + ext)):
                                ref = scans[k]
                                scans[g] = {"src": "https://img.yikonglu.com/" + g + ext, "w": ref["w"], "h": ref["h"], "pid": "p" + f"{n:0{wd}d}", "gap": True}
                                out.append(g); break
        if k not in out: out.append(k)
    return out


def run(outdir):
    od = os.path.join(outdir, "data", "fy"); os.makedirs(od, exist_ok=True); rep = []
    for b, nm in BOOKS.items():
        bd = os.path.join(outdir, b)
        if not os.path.isdir(bd) or not os.path.exists(os.path.join(bd, "index.html")): continue
        out = {"book": b, "name": nm, "pians": [], "scans": {}, "seq": []}
        nz = nch = 0
        for pk, purl, chs in listing(b, bd):
            cl = []
            for cid, f, url in chs:
                info, scans = chapter(f)
                if b == "zhouyi" and "/" not in cid:  # 宋本经、传分开印，一卦的页在几处之间来回：每卦各排各的页，键加“@卦号”，同一叶可在两卦各出现一次
                    to = {k: f"{k}@{cid}" for k in info["pages"]}
                    if cl and info["pages"] and cl[-1]["pages"][-1].split("@")[0] == info["pages"][0]: to[info["pages"][0]] = cl[-1]["pages"][-1]  # 上一卦末叶就是这一卦首叶，共用一张，不连翻两遍
                    info["pages"] = list(to.values()); scans = {to[k]: v for k, v in scans.items()}
                out["scans"].update(scans); nch += 1; nz += info["z"]
                for k in info["pages"]:
                    if k not in out["seq"]: out["seq"].append(k)
                cl.append({"id": cid, "url": url, **info})
            _h = re.search(r"<aside><h3>(.*?)</h3>", open(chs[0][1], encoding="utf-8").read()) if chs else None
            out["pians"].append({"key": pk, "url": purl, "name": re.sub(r"<[^>]+>", "", _h.group(1)) if _h else pk, "chapters": cl})
        n0 = len(out["seq"]); out["seq"] = fill_gaps(out["seq"], out["scans"])
        if len(out["pians"]) > 1:  # 12-18 访客走查：章页目录（手机“目录”面板就是这一栏）加换篇，各篇首章直达
            for pi in out["pians"]:
                links = "".join(f'<a href="{q["chapters"][0]["url"] if q["chapters"] else q["url"]}"{' aria-current="true"' if q is pi else ""}>{q["name"]}</a>' for q in out["pians"])
                box = f'<details class="pianx"><summary>{"换一组" if b in ("shijing", "tangshi300", "qianjiashi") else "换一卷" if b == "guwenguanzhi" else "换一篇"}（共 {len(out["pians"])} {"组" if b in ("shijing", "tangshi300", "qianjiashi") else "卷" if b == "guwenguanzhi" else "篇"}）</summary><nav>{links}</nav></details>'
                for c in pi["chapters"]:
                    f = os.path.join(outdir, c["url"].lstrip("/") + ("index.html" if c["url"].endswith("/") else ""))
                    if not os.path.exists(f): continue
                    h = open(f, encoding="utf-8").read()
                    # 12-25 换篇提到目录顶上（篇名下面、章列表上面）：原先垫在二三十章的列表后面，手机上要划到底才看得见
                    if 'class="pianx"' in h or "<aside>" not in h: continue
                    a, rest = h.split("<aside>", 1)
                    if "</h3><ol>" not in rest.split("</aside>", 1)[0]: continue
                    open(f, "w", encoding="utf-8").write(a + "<aside>" + rest.replace("</h3><ol>", "</h3>" + box + "<ol>", 1))
        json.dump(out, open(os.path.join(od, b + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        rep.append(f"{nm} {nch} 章（有逐字框 {nz}）原页 {len(out['seq'])}（补整页注文 {len(out['seq']) - n0}）")
    print("  翻读索引：" + "；".join(rep))


if __name__ == "__main__":
    run(sys.argv[1])
