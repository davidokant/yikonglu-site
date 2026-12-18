# -*- coding: utf-8 -*-
"""名句核查卡 /heshi/（12-18 主人在核查卡线程点“交网站线程排上线”）。
数据 tools/heshi_cards.py；原页用该章章页现成的原页框（.yypane），不用手量框图。
只上已核内容：标“未核”“待核”“原页待取”“转引”的分歧与历代使用不出；“待补”不出。只简繁。"""
import os, re, html, json
import heshi_cards

E = html.escape
DOMAIN = "https://yikonglu.com"
BAD = re.compile(r"未核|待核|待取|转引|未上原页")
INFO = "名句核查卡：常见名句，逐条对到底本原页，说清是不是原话、谁说的、怎么读、该怎么引。"


def _ok_fq(it):
    st = it[2] if len(it) > 2 else ""
    return not BAD.search(st) or st.startswith(("原页已核", "朱注原页已核"))


def clean(c):
    c = dict(c)
    c["fenqi"] = [(a, b, re.sub(r"；[^；]*未逐家核$", "", st)) for a, b, st in c["fenqi"] if _ok_fq((a, b, st))]
    c["lidai"] = [x for x in c["lidai"] if x[0] != "待补" and not BAD.search(x[1])]
    c["rel"] = c["url"].replace(DOMAIN + "/", "")
    c["c"] = re.search(r"(\d+\.\d+)", c["zhangdi"]).group(1)
    return c


CARDS = [clean(c) for c in heshi_cards.CARDS]
BY_REL = {}
for _c in CARDS: BY_REL.setdefault(_c["rel"], []).append(_c)


def pane(outdir, prefix, rel):
    p = os.path.join(outdir, prefix + rel)
    if not os.path.exists(p): p = os.path.join(outdir, rel)
    if not os.path.exists(p): return ""
    m = re.search(r'<div class="yypane">(.*?)</div>', open(p, encoding="utf-8").read(), re.S)
    return m.group(1) if m else ""


def card_body(c, P, outdir, prefix):
    py = "".join(f'<span><b>{E(a)}</b> {E(b)}</span>' for a, b in c["pinyin"])
    zhu = "".join(f'<li><b>{E(a)}</b>：“{E(b)}”<small>（{E(p)}）</small></li>' for a, b, p in c["zhu"])
    fq = "".join(f'<li><b>{E(a)}</b>　{E(b)}' + (f'<small class="hsst">{E(st)}</small>' if st else "") + "</li>" for a, b, st in c["fenqi"])
    ld = "".join(f'<li><b>{E(a)}</b>：{E(b)}</li>' for a, b in c["lidai"])
    pn = f'<p class="note">{E(c["pinyin_note"])}</p>' if c.get("pinyin_note") else ""
    pg = pane(outdir, prefix, c["rel"])
    url = f'{DOMAIN}/{prefix}heshi/{c["slug"]}.html'
    cite = f'一孔录《名句核查卡 {c["id"]}：“{c["shuofa"]}”》，{url}'
    return (f'<main class="wrap narrow heshi"><p class="crumb"><a href="{P}heshi/">名句核查卡</a> › {E(c["id"])}</p>'
            f'<h1>“{E(c["shuofa"])}”</h1><p class="hsyj">常见说法：{E(c["yiju"])}</p>'
            f'<p class="hsgx"><span class="hstag">{E(c["guanxi"])}</span>{E(c["guanxi_note"])}</p>'
            f'<p class="hsjl">{E(c["jielun"])}</p>'
            f'<h2>原文</h2><p class="hsyw">{E(c["yuanwen"])}</p><p class="hspy">读音：{py}</p>{pn}'
            f'<p class="note">{E(c["zhangdi"])} · <a href="{P}{c["rel"]}">看这一章 ›</a></p>'
            + (f'<h2>原页</h2><div class="yypane hspane">{pg}</div>' if pg else "")
            + f'<p class="note">底本：{E(c["diben"])}</p>'
            f'<h2>注家怎么说</h2><ul class="hsl">{zhu}</ul>'
            + (f'<h2>解释分歧</h2><ul class="hsl">{fq}</ul>' if fq else "")
            + f'<p><b>一孔录的判断：</b>{E(c["yikong"])}</p><p><b>什么新证据会改判：</b>{E(c["gaipan"])}</p>'
            + (f'<h2>历代使用</h2><ul class="hsl">{ld}</ul>' if ld else "")
            + f'<h2>引用建议</h2><p>{E(c["jianyi"])}</p>'
            f'<h2>引用本页</h2><div class="jrcode"><pre><code>{E(cite)}</code></pre><button type="button" class="jrcp">复制</button></div>'
            f'<p class="note">改动记录：2026-12-18 首次公开。发现错处请来信，勘误公开。本页文字按 CC BY 4.0 许可，引用请署名并附本页网址。</p></main>'
            '<script>document.querySelectorAll(".jrcp").forEach(function(b){b.onclick=function(){navigator.clipboard&&navigator.clipboard.writeText(b.previousElementSibling.textContent).then(function(){b.textContent="已复制"})}})</script>')


def build(L, write, page, P, outdir):
    if not L.code.startswith("zh"): return []
    urls = []
    for c in CARDS:
        body = card_body(c, P, outdir, L.prefix)
        jl = {"@context": "https://schema.org", "@type": "Article", "headline": f'名句核查：“{c["shuofa"]}”', "inLanguage": L.code,
              "url": f'{DOMAIN}/{L.prefix}heshi/{c["slug"]}.html', "about": {"@type": "Book", "name": "论语"},
              "isBasedOn": {"@type": "Book", "name": "论语集注", "author": {"@type": "Person", "name": "朱熹"}, "bookEdition": "《四部备要》本"},
              "author": {"@type": "Organization", "name": "一孔录", "url": DOMAIN}, "license": "https://creativecommons.org/licenses/by/4.0/"}
        write(f'heshi/{c["slug"]}.html', page(L, f'“{c["shuofa"]}”是谁说的、什么意思｜名句核查｜一孔录',
                                              f'{c["shuofa"]}：{c["jielun"]}'[:150], f'heshi/{c["slug"]}.html', body, jsonld=jl, codes=["zh-Hans", "zh-Hant"]))
        urls.append(f'{DOMAIN}/{L.prefix}heshi/{c["slug"]}.html')
    li = "".join(f'<li><a href="{P}heshi/{c["slug"]}.html"><b>“{E(c["shuofa"])}”</b></a><span class="hstag">{E(c["guanxi"])}</span><small>{E(c["guanxi_note"])}</small></li>' for c in CARDS)
    body = (f'<main class="wrap narrow heshi"><h1>名句核查卡</h1><p class="lead">{INFO}每条写明原文、底本卷叶、注家原话、解释分歧、一孔录的判断和引用建议；只收原页上核过的内容。</p>'
            f'<p class="note">分类：一 原话；二 他人之言（不是孔子说的）；其余见各条。共 {len(CARDS)} 条。</p><ul class="hsidx">{li}</ul></main>')
    write("heshi/index.html", page(L, f"名句核查卡：{len(CARDS)} 条常见《论语》名句对原页｜一孔录", INFO, "heshi/", body, codes=["zh-Hans", "zh-Hant"]))
    urls.append(f"{DOMAIN}/{L.prefix}heshi/")
    return urls


_CC = []
def _cc():
    if not _CC: _CC.append(__import__("opencc").OpenCC("s2twp"))
    return _CC[0]


def backlinks(outdir):
    """章页反链：在“这一章连着”之前加一行，简繁两套。"""
    n = 0
    for pre in ("", "zh-hant/"):
        for rel, cs in BY_REL.items():
            p = os.path.join(outdir, pre + rel)
            if not os.path.exists(p): continue
            h = open(p, encoding="utf-8").read()
            if 'class="hsback"' in h: continue
            T = (lambda t: _cc().convert(t)) if pre else (lambda t: t)
            a = "".join(f'<a href="/{pre}heshi/{c["slug"]}.html">{T("名句核查")}：“{E(T(c["shuofa"]))}” ›</a>' for c in cs)
            line = f'<p class="hsback">{a}</p>'
            if '<section class="gx" id="lian">' in h: h = h.replace('<section class="gx" id="lian">', line + '<section class="gx" id="lian">', 1)
            elif "</article>" in h: h = h.replace("</article>", line + "</article>", 1)
            else: continue
            open(p, "w", encoding="utf-8").write(h); n += 1
    return n
