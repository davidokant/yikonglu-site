"""读音标朱注来源（12-18 访客走查可选 4，主人点卡“接着做，单出一批”）。
只给章页读音表里、本章朱注原话有音注（音某、某某反、某声、与某同、读为某）且与本站读音相合的字，标“朱注读某”并链原页；
按今音定的、朱注音注与本站读音对不上的、一字多条音注分不清管哪处的，一律不标，列进 BUDUI（对不上清单另出给人核）。
数据只读 zidian.json 的 per（朱注原话与页码照稿“引文取处”核过）。"""
import re, unicodedata

YIN = re.compile(r"音[^义]|[一-鿿]{2}反(?:，|$)|[平上去入]声|读[为作如]|与.同|^.、.同|音$")
# 声调对不上或反切推出的音与本站读音不合（12-18 网站线程逐条看过），不标，交人核
BUDUI = {
    ("行", "xíng", "去声"), ("养", "yǎng", "去声"), ("从", "cóng", "去声"), ("首", "shǒu", "去声"), ("三", "sān", "去声"),
    ("道", "dǎo", "去声"), ("胜", "shèng", "平声"), ("使", "shǐ", "去声"), ("誉", "yù", "平声"), ("远", "yuǎn", "去声"),
    ("文", "wén", "去声"), ("出", "chū", "去声"),
    ("拖", "tuō", "徒我反"), ("夫", "fū", "音扶"), ("被", "pī", "皮寄反"), ("缭", "liáo", "音了"), ("选", "xuǎn", "息恋反"),
    ("侃", "kǎn", "苦旦反"), ("襁", "qiǎng", "居丈反"), ("荡", "dàng", "土浪反"), ("纠", "jiū", "居黝反"), ("沮", "jū", "七余反"),
    ("雎", "jū", "七余反"), ("探", "tàn", "吐南反"), ("洒", "sǎ", "色卖反"), ("扫", "sǎo", "素报反"), ("比", "bǐ", "必二反"),
    ("叩", "kòu", "音口"), ("韫", "yùn", "纡粉反"), ("缊", "yùn", "纡粉反"), ("饪", "rèn", "而甚反"), ("辟", "pì", "婢亦反"),
    ("见", "jiàn", "贤遍反"), ("衽", "rèn", "而审反"), ("乐", "lè", "五教反"), ("多", "duō", "与只同"), ("霸", "bà", "与伯同"),
}
SEM = ("同类", "反语辞", "复也", "反也", "音义见前篇")  # 训义、不是音注，或音注在别章


def _clauses(gg, zi):
    out = []
    for s in [t for t in gg.split("。") if t]:
        if zi not in s or any(w in s for w in SEM): continue
        if YIN.search(s): out.append(s)
    return out


def lab(zi, du, gg):
    """返回 (状态, 子句)：ok 可标；其余为不标的原因。"""
    du = re.sub(r"（.*?）", "", du).strip().split()[0] if du else ""
    cl = _clauses(gg or "", zi)
    if not cl: return ("none", "")
    if len(cl) > 1 and all("读如" in t for t in cl[1:]): cl = cl[:1]  # 15.5 参：反切后再引“读如”，同一音
    if len(cl) > 1: return ("duo", "；".join(cl))
    s = cl[0]
    if "上二字" in s or "上如字" in s or "下一字" in s: return ("duo", s)
    for z, p, w in BUDUI:
        if z == zi and p == du and w in s: return ("budui", s)
    return ("ok", s)


def row_lab(per_c, zi, du):
    """章页读音表一行：本章 zidian per 里同字同音各处的朱注，合起来判。返回 (状态, 子句, 页码)。"""
    du0 = re.sub(r"（.*?）", "", du or "").strip().split()[0] if du else ""
    got = {}
    for t in per_c or []:
        if t[2] != f"{zi}|{du0}" or not t[3]: continue
        st, s = lab(zi, du0, t[3])
        if st == "none": continue
        m = re.search(r"第\s*(\d+)", t[4] or "")
        got[(st, s)] = m.group(1) if m else ""
    if not got: return ("none", "", "")
    bad = [k for k in got if k[0] != "ok"]
    if bad: return (bad[0][0], bad[0][1], got[bad[0]])
    if len(got) > 1: return ("duo", "；".join(k[1] for k in got), "")
    (st, s), p = next(iter(got.items()))
    return (st, s, p)
