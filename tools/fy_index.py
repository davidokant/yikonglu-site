"""12-14 翻读铺全站：给每部有逐字框的书写一份翻读索引 /data/fy/<书>.json（篇序、各章网址与所在原页、原页图地址与尺寸），
前端据此连续翻页，不再把学而 16 章写死。建站末尾跑（chetui 之后）。"""
import os, re, json, sys

BOOKS = {"lunyu": "论语", "daodejing": "道德经", "sanzijing": "三字经", "daxue": "大学", "zhongyong": "中庸"}
IMG = re.compile(r'<a class="yyp"[^>]*><svg viewBox="0 0 ([\d.]+) ([\d.]+)"[^>]*><image href="([^"]+/(p\d+)\.jpg[^"]*)"')


def chapter(path):
    h = open(path, encoding="utf-8").read()
    m = re.search(r'class="zjkj"[^>]*>(.*?)</script>', h, re.S)
    if not m: return None, {}
    d = json.loads(m.group(1)); pages = []
    for c in d.get("z", []):
        if c and c[0] not in pages: pages.append(c[0])
    scans = {pid: {"src": src.replace("&amp;", "&"), "w": float(w), "h": float(hh)} for w, hh, src, pid in IMG.findall(h) if pid in pages}
    ti = re.search(r"<title>(.*?)[｜|]", h)
    return {"pages": pages, "t": "t" in d, "title": ti.group(1) if ti else ""}, scans


def run(outdir):
    od = os.path.join(outdir, "data", "fy"); os.makedirs(od, exist_ok=True); n = 0
    for b, nm in BOOKS.items():
        bd = os.path.join(outdir, b)
        if not os.path.isdir(bd): continue
        idx = open(os.path.join(bd, "index.html"), encoding="utf-8").read()
        sub = []
        for s in re.findall(rf'href="/{b}/([a-z-]+)/"', idx):
            if s not in sub and os.path.exists(os.path.join(bd, s, "1.html")): sub.append(s)
        groups = [(s, f"/{b}/{s}/") for s in sub] or [("", f"/{b}/")]
        out = {"book": b, "name": nm, "pians": [], "scans": {}}
        for s, url in groups:
            d = os.path.join(bd, s) if s else bd
            nums = sorted(int(f[:-5]) for f in os.listdir(d) if re.fullmatch(r"\d+\.html", f))
            chs = []
            for k in nums:
                info, scans = chapter(os.path.join(d, f"{k}.html"))
                out["scans"].update(scans)
                chs.append({"n": k, "url": f"{url}{k}.html", **(info or {"pages": [], "t": False, "title": ""})})
            out["pians"].append({"slug": s, "url": url, "chapters": chs})
        json.dump(out, open(os.path.join(od, b + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); n += 1
    print(f"  翻读索引：{n} 部书")


if __name__ == "__main__":
    run(sys.argv[1])
