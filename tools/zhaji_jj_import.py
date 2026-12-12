# 儒家经济学札记（公众号已发）收进网站：读札记线程的“已发清单”tsv，照定稿誊入 tools/zhaji_jj.json，原页框选图转 webp 放 tools/zhaji/jj/。
# 用法：python3 tools/zhaji_jj_import.py <已发清单.tsv>。正文一字不改；“给发布接班的说明”不入；图注取说明里的“图注：“…””。
import csv, json, os, re, sys
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
H = ["原文", "朱熹怎么注", "一孔之见", "放到今天", "这条读法的边界", "首发与查重"]
out = []
for r in csv.DictReader(open(sys.argv[1], encoding="utf-8"), delimiter="\t"):
    no = r["编号"].strip(); t = open(r["定稿完整路径"], encoding="utf-8").read().split("\n")
    head = {k: v for k, v in (l.split("：", 1) for l in t[:12] if l[:2] in ("标题", "摘要") and "：" in l)}
    s = t.index("正文："); e = next(i for i, l in enumerate(t) if l.startswith("给发布接班"))
    note = "\n".join(t[e:])
    caps = {}
    for m in re.finditer(r"原页-第(\d+)页[^\n]*?图注：“(.+?)”", note): caps[m.group(1)] = m.group(2)
    secs = []
    for l in t[s + 1:e]:
        l = l.rstrip()
        if not l: continue
        if l in H: secs.append({"h": l, "p": []}); continue
        if not secs: raise SystemExit(f"{no} 正文前有散行：{l}")
        secs[-1]["p"].append(l)
    imgs = []
    for p in [x.strip() for x in r["原页框选图完整路径"].split(";") if x.strip()]:
        pg = re.search(r"原页-第(\d+)页", p).group(1)
        nm = f"{no}-p{int(pg):03d}"
        im = Image.open(p).convert("RGB")
        im.save(os.path.join(HERE, "zhaji", "jj", nm + ".webp"), quality=82)
        w = 900; im.resize((w, round(im.height * w / im.width))).save(os.path.join(HERE, "zhaji", "jj", nm + "-s.webp"), quality=80)
        if pg not in caps: raise SystemExit(f"{no} 第{pg}页没找到图注")
        imgs.append({"img": nm, "w": w, "h": round(im.height * w / im.width), "cap": caps[pg]})
    out.append({"no": no, "date": r["北京发出日期"].strip(), "title": head.get("标题", r["标题"]).strip(), "zhaiyao": head.get("摘要", "").strip(),
                "chapters": [c.strip() for c in r["章号"].split(";") if c.strip()], "imgs": imgs, "secs": secs})
    assert out[-1]["title"] == r["标题"].strip(), (no, out[-1]["title"], r["标题"])
json.dump({"说明": "儒家经济学札记：公众号已发各篇照定稿誊入（tools/zhaji_jj_import.py 生成，别手改；改稿请改定稿后重跑）。", "篇": out},
          open(os.path.join(HERE, "zhaji_jj.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(out), "篇")
