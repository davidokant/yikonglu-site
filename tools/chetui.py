"""12-14 主人：空杯重建第一步，撤题名、小游戏、年历栏目、人物、难字、专题（只留札记）。
建站写完全部页面后跑：
1. 这些栏目下的页一律换成跳转页（noindex，meta＋脚本跳），人物、难字、专题各页跳页内列的第一章，栏目首页跳本书目录，题名、小游戏跳首页，年历带 ?nl= 跳当天那一章。
2. 别的页里指向它们的链接：菜单、页脚、按钮整条去掉；正文里的人名、字、题目去掉链接留字；年历那一栏整栏去掉。
源码各处生成函数不动（改回只要不调本步）。"""
import os, re, sys, json, html

DOMAIN = "https://yikonglu.com"
LANGP = ["zh-hant", "en", "ja", "ko", "fr", "es", "de", "vi", "id", "ru"]
SECS = ["shuyuan", "gushi", "xiaoyouxi", "youxi", "jinyue", "nianli", "renwu", "zi", "zhuanti",
        "wenyi", "changhe", "dufa", "gongju"]  # 12-14 第二批（主人点卡“照办，但星图留着”）：问易、场合用句下线，怎么读并进关于，工具并进检索
FILES = ["shuyuan.html", "yingxiangli.html"]
FIXED = {"wenyi": "zhouyi/", "dufa": "about.html#dufa", "gongju": "search.html", "yingxiangli.html": "about.html"}
LP = "(?:/(?:" + "|".join(LANGP) + "))?"
SEC_RE = "(?:" + "|".join(SECS) + ")(?:/(?:[^\"#?]*/)?(?:[^\"#?./]+\\.html)?)?|shuyuan\\.html"  # 只认页面；年历 PDF、日历文件照留
A_RE = re.compile(r'<a\b[^>]*?\bhref="(' + LP + r'/(?:' + SEC_RE + r')(?:[?#][^"]*)?)"[^>]*>(.*?)</a>', re.S)
CH_RE = re.compile(r'href="(' + LP + r'/(?:lunyu|mengzi|daodejing|sanzijing|daxue|zhongyong|zhouyi|sunzi|xinjing|tongjian|shijing|tangshi300|qianjiashi|guwenguanzhi|baijiaxing|qianziwen)/[^"#?]+/\d+\.html)')
MENU_CLS = re.compile(r'class="[^"]*\b(sylink|btn|ztcard|ztc|zcard|sycard|dbcover|yxban|ykban)\b')


def lang_of(rel):
    p = rel.split("/", 1)[0]
    return ("/" + p) if p in LANGP else ""


def is_che(rel):
    lp = lang_of(rel)
    r = rel[len(lp):].lstrip("/") if lp else rel
    return r in FILES or r.split("/", 1)[0] in SECS and "/" in r


def stub(target, title, nl=False):
    t = html.escape(title)
    js = (f'<script>(function(){{var T="{target}",m=location.search.match(/[?&]nl=(\\d+)/);'
          f'if(!m){{location.replace(T);return}}fetch("/data/nianli-{"zh-Hant" if "/zh-hant/" in target else "zh-Hans"}.json").then(function(r){{return r.json()}}).then(function(J){{for(var k in J)if(String(J[k][0])===m[1]&&J[k][2]){{location.replace("{target.rstrip("/")}"+J[k][2]);return}}location.replace(T)}}).catch(function(){{location.replace(T)}})}})()</script>') if nl else \
        f'<script>location.replace("{target}"+location.hash)</script>'
    meta = "" if nl else f'<meta http-equiv="refresh" content="0; url={target}">'
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>{t}</title><link rel="canonical" href="{DOMAIN}{target}">'
            f'<meta name="robots" content="noindex">{meta}{js}</head><body><main><p>本栏已撤下，转到 <a href="{target}">{target}</a></p></main></body></html>')


def target_for(rel, h):
    lp = lang_of(rel)
    r = rel[len(lp):].lstrip("/") if lp else rel
    sec = r.split("/", 1)[0]
    home = (lp or "") + "/"
    if sec in FIXED or r in FIXED:
        return (lp or "") + "/" + FIXED.get(sec) if sec in FIXED else (lp or "") + "/" + FIXED[r]
    if sec in ("renwu", "zi", "zhuanti", "changhe"):
        if r in (f"{sec}/", f"{sec}/index.html"):
            return (lp or "") + "/lunyu/"
        body = h.split("<main", 1)[-1]
        m = CH_RE.search(body)
        return m.group(1) if m else (lp or "") + "/lunyu/"
    return home


BAN = []


def strip_links(h):
    n0 = len(h)
    # 年历一栏（章页侧栏 <dt>年历</dt><dd>…</dd>）
    h = re.sub(r'<dt>[^<]{1,12}</dt><dd>(?:(?!</dd>).)*?href="' + LP + r'/nianli/[^"]*"(?:(?!</dd>).)*</dd>', "", h, flags=re.S)
    # 列表项：除了这条链接没别的字，整项去掉
    def li(m):
        inner = m.group(1)
        if not A_RE.search(inner): return m.group(0)
        rest = re.sub(r"<[^>]+>", "", A_RE.sub("", inner)).strip(" ·|\n\t")
        return "" if len(rest) <= 24 else m.group(0)
    h = re.sub(r"<li\b[^>]*>((?:(?!</?li\b).)*)</li>", li, h, flags=re.S)
    # 余下链接：菜单、按钮、卡片整条去掉；正文里的人名、字、题目只去链接留字
    def a(m):
        tag = m.group(0)[:m.group(0).find(">") + 1]
        txt = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        if MENU_CLS.search(tag) or _menu_word(txt): return ""
        if not re.search(r"/(renwu|zi|zhuanti)/[^?#]", m.group(1)): return ""  # 题名、游戏、年历的链接整条去掉，人名、字、专题题目留字
        return m.group(2)
    # 12-26 断句闸：整条去掉的链接若夹在一句话中间（前面的字紧挨着，不是分隔号），记下来，免得留半句话
    for m in A_RE.finditer(h):
        if a(m) == "":
            q = re.split(r"</?(?:p|li|div|dd|dt|ul|section|small|td|h\d|summary|details|nav|main)\b[^>]*>", h[max(0, m.start() - 600):m.start()])[-1]
            if q.rstrip().endswith(">"): continue  # 前面紧挨着的是标签（菜单里一个个并列的链接），不是句子
            q = re.sub(r"<[^>]+>", "", q).rstrip()
            if q and q[-1] not in "·|｜。，；！？.;!?›»": BAN.append((q[-40:], re.sub(r"<[^>]+>", "", m.group(2)), re.sub(r"<[^>]+>", "", h[m.end():m.end() + 80])[:20]))
    h = A_RE.sub(a, h)
    h = h.replace("读本与年历", "读本").replace("讀本與年曆", "讀本")
    h = re.sub(r"\s*·\s*(</p>|</div>|</small>)", r"\1", h)
    h = re.sub(r"(<p[^>]*>|<div[^>]*>)\s*·\s*", r"\1", h)
    h = re.sub(r"·\s*·", "·", h)
    return h, len(h) != n0


MENU_WORDS = {"专题", "專題", "题名", "題名", "小游戏", "小遊戲", "年历", "年曆", "人物", "难字", "難字", "Topics", "テーマ", "Themen", "주제", "Temas", "Темы",
              "Chủ đề", "Thèmes", "Topik", "Name a Day", "游戏", "遊戲", "书院", "書院", "近悦远来", "近悅遠來", "问易", "問易", "怎么读", "怎麼讀", "工具", "场合用句", "場合用句", "影响力", "影響力", "一孔影响力", "一孔影響力"}


def _menu_word(t):
    return t in MENU_WORDS or t.startswith(("看《论语》年历", "看全年课表", "看全年課表", "在年历上题", "Next level", "Nächste", "Siguiente", "Следующий", "Cửa tiếp", "Niveau suivant", "Level berikut"))


def dufa_into_about(outdir):
    """怎么读（朱子读书法八句）整段并进关于页末尾，锚点 #dufa。"""
    for lp in ("", "zh-hant/"):
        df, ab = os.path.join(outdir, lp + "dufa", "index.html"), os.path.join(outdir, lp + "about.html")
        if not (os.path.exists(df) and os.path.exists(ab)): continue
        d = open(df, encoding="utf-8").read()
        if "本栏已撤下" in d: continue
        m = re.search(r"<main[^>]*>(.*?)</main>", d, re.S)
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", d, re.S)
        a = open(ab, encoding="utf-8").read()
        if not m or 'id="dufa"' in a: continue
        hd = re.sub(r"<[^>]+>", "", re.sub(r"<span.*?</span>", "", h1.group(1), flags=re.S)) if h1 else ("怎麼讀" if lp else "怎么读")
        sec = f'<section id="dufa" class="dufa"><h2>{hd}</h2>{m.group(1)}</section>'
        i = a.rfind("</main>")
        open(ab, "w", encoding="utf-8").write(a[:i] + sec + a[i:])


def run(outdir):
    dufa_into_about(outdir)
    n_stub = n_fix = 0
    for root, ds, fs in os.walk(outdir):
        for f in fs:
            if not f.endswith(".html"): continue
            p = os.path.join(root, f); rel = os.path.relpath(p, outdir).replace(os.sep, "/")
            if rel.startswith(("fanyue/", "data/", "assets/")): continue
            h = open(p, encoding="utf-8").read()
            if is_che(rel):
                tg = target_for(rel, h)
                ti = (re.search(r"<title>(.*?)</title>", h, re.S) or [None, "一孔录"])[1]
                nl = rel.endswith("nianli/index.html")
                open(p, "w", encoding="utf-8").write(stub(tg, html.unescape(re.sub(r"<[^>]+>", "", ti)), nl))
                n_stub += 1
                continue
            h2, ch = strip_links(h)
            if ch:
                open(p, "w", encoding="utf-8").write(h2); n_fix += 1
    from collections import Counter
    for k, n in Counter(BAN).most_common(40): print(f"  撤栏目后可能留半句 {n} 处：{k[0]!r}＋去掉 {k[1]!r}＋{k[2]!r}")
    print(f"  撤栏目：跳转页 {n_stub} 个，去链接 {n_fix} 页")


if __name__ == "__main__":
    run(sys.argv[1])
