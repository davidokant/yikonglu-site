#!/usr/bin/env python3
"""通用章单生成器（2026-11-27 起，《孙子兵法》第一本）。

规矩见 规范/网站做书规范-一页.md：新书不写 build_X，数据不进代码。一本书只要在共享盘有
  数据/网站素材/_<书>/书单.json   书名、网址前缀、底本、篇章表、繁简护字表
  数据/网站素材/_<书>/章/<篇号>.json  篇、题、句（id yw bd bh 注 出处）、段（id 句区间 网址 yk）
  数据/网站素材/_<书>/读音.tsv     读音库（网站与配音共用）
  数据/网站素材/_<书>/争议.json    争议读法（可无）
再在 tools/zhangdan.json 登记一行，就出书页、篇页、段页（简繁，繁体 noindex）。

两个入口：
  build.py 的 build_lang 里一行：urls += ZD.build_all(sys.modules[__name__], L, write, P, search_idx)
  命令行：
    python3 tools/zhangdan.py zhuyin 孙子兵法          由读音库＋pypinyin 出 _<书>/_注音/<篇号-段号>.json 和 多音字核对表
    python3 tools/zhangdan.py yangzhang 孙子兵法 01 <出目录>   只出一篇的样张（不跑全站）
"""
import json, os, re, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fanjian as FJ

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(HERE, "zhangdan.json")  # {"孙子兵法": {"dir": "_孙子", "slug": "sunzi", "open": false, "img": ""}}
SRC = os.environ.get("YK_SUCAI") or "/mnt/project-files/一孔学-内-自媒体/数据/网站素材"  # YK_SUCAI：样张用本地素材根目录
HAN = re.compile(r"[㐀-鿿\U00020000-\U0003134f]")
HANS_FIX = [("𬮱", "闉"), ("筭", "算"), ("彊", "强"), ("矦", "侯"), ("犲", "豺"), ("灋", "法"), ("𫄨", "絺"), ("𦈡", "繻")]  # 12-04 通鉴：絺疵、繻公 t2s 出扩展区类推字，字库没有、飞字也数不上，简体栏保原字  # 𬮱：t2s 转出的罕用类推简化字，字库多半没有，简体栏保原字；筭、彊：书单“繁简护字表”定简体栏作算、强，繁体栏保原字
YITI = os.path.join(os.path.dirname(SRC), "..", "规范", "闸", "异体字.txt")  # 全项目一份：刻本异体 → 正字（Z3）
_yt = None
def zheng(s):
    """页面显示用：刻本异体换正字（录文与原页照旧）。"""
    global _yt
    if _yt is None:
        p = os.path.normpath(YITI); _yt = {}
        if os.path.exists(p):
            for ln in open(p, encoding="utf-8"):
                f = ln.rstrip("\n").split("\t")
                if len(f) == 2 and not ln.startswith("#"): _yt[f[0]] = f[1]
    return "".join(_yt.get(ch, ch) for ch in s)
HANT_MARK = '<i id="zdhant" hidden></i>'


def _j(p): return json.load(open(p, encoding="utf-8"))


def cfg():
    return _j(CFG) if os.path.exists(CFG) else {}


_cc = {}
def cc(k):
    if k not in _cc:
        import opencc
        _cc[k] = opencc.OpenCC(k).convert
    return _cc[k]


TJ_MING = [("徵侧", "征侧"), ("徵贰", "征贰"), ("於除鞬", "于除鞬"), ("钜鹿", "巨鹿"), ("钜野", "巨野"), ("刘彊", "刘强"), ("辟彊", "辟强"), ("无彊", "无强"), ("丙彊", "丙强")]


def tj_ming(s):
    """12-27 补挑错：通鉴简体页，原文转简体是“徐干、征侧、巨鹿”，白话却留着“徐幹、徵侧、钜鹿”。只在出简体页时统一，数据不动，繁体页照原字。"""
    for a, b in TJ_MING: s = s.replace(a, b)
    return re.sub(r"徐幹(?!謂)", "徐干", s)  # 046.32 异文引的是繁体原文“徐幹謂超曰”，不动


JIAN = {}  # 12-27 千家诗：刻本异体在简体栏的正字，按书配（zhangdan.json 的“简补”），load 时换；繁体栏照底本字形


def t2s(s):
    s0 = zheng(s); s = FJ.t2s(s0)  # 12-04 补挑错：走 fanjian（閒默认作间、乾方等护字），不再直接 OpenCC
    for a, b in HANS_FIX: s = s.replace(a, b)
    if JIAN: s = "".join(JIAN.get(x, x) for x in s)
    if len(s) == len(s0):  # 12-05 通鉴卷二：简化成扩展区字（如 緤→𫄬）字库多半没有、逐字框也对不上字数，一律留原字
        s = "".join(b if ord(a) > 0xFFFF and ord(b) <= 0xFFFF else a for a, b in zip(s, s0))
    return s


def load(name, c=None):
    """读一本书：返回 {meta, pian: [篇json], sent: {句id: 句}, duan: [(篇, 段)], zy: {句id: [...]}}。没有书单就 None。"""
    c = c or cfg()[name]; d = os.path.join(SRC, c["dir"]); JIAN.clear(); JIAN.update(c.get("简补", {}))
    if not os.path.exists(os.path.join(d, "书单.json")): return None
    meta = _j(os.path.join(d, "书单.json"))
    for p in meta["篇章表"]:  # 12-04 通鉴：章单按“卷”（卷号、纪），统一成篇号、篇
        if "篇号" not in p and "卷号" in p: p["篇号"], p["篇"] = p["卷号"], p.get("纪") or p["卷"]
    if c.get("至"): meta["篇章表"] = [p for p in meta["篇章表"] if str(p["篇号"]) <= str(c["至"])]  # 12-09：只建到 zhangdan.json“至”这一卷；后面卷的数据先进共享盘、争议待点时“定”是占位，网站线程准推前才把“至”往后挪（日采自动重建也就不会带上未准推的卷）
    if c.get("到"): meta["篇章表"] = meta["篇章表"][:[p["篇号"] for p in meta["篇章表"]].index(c["到"]) + 1]  # 12-26 诗经：篇号是拼音，按篇章表次序建到这一组
    pians = [_j(os.path.join(d, p["章单"])) for p in meta["篇章表"] if os.path.exists(os.path.join(d, p["章单"]))]
    for p in pians:
        if "篇号" not in p and "卷号" in p: p["篇号"], p["篇"] = p["卷号"], p.get("纪") or p["卷"]
    sent = {s["id"]: s for p in pians for s in p["句"]}
    zy = _j(os.path.join(d, "争议.json")) if os.path.exists(os.path.join(d, "争议.json")) else {}
    for p in pians:  # 机检：bd 去标点必须与 yw 逐字相同（标点只加不改字）
        for s in p["句"]:
            if "".join(HAN.findall(s.get("bd", ""))) != "".join(HAN.findall(s["yw"])): raise SystemExit(f"{name} {s['id']} bd 与 yw 字不同")
    for sid, a, b in (meta.get("显示换字") or {}).get("条", []):  # 刻本“巳”义为已／己等：只换页面与注音用的 bd，录文不动
        if sid in sent and a in sent[sid]["bd"]: sent[sid] = dict(sent[sid], bd=sent[sid]["bd"].replace(a, b))
        else: print(f"  显示换字对不上：{sid} {a}→{b}")
    for p in pians: p["句"] = [sent[x["id"]] for x in p["句"]]
    return dict(name=name, c=c, dir=d, meta=meta, pian=pians, sent=sent, zy=zy)


def duan_sents(B, dn):
    a, b = dn["句"][0], dn["句"][-1]
    ids = sorted(k for k in B["sent"] if a <= k <= b)
    return [B["sent"][k] for k in ids]


def dkey(dn): return dn["id"].replace(".", "-")  # 01.03 → 01-03（网址与注音文件名）


# ———————————————— 读音：读音库＋pypinyin → _注音/<段>.json ————————————————
SID = re.compile(r"^\d{2}\.\d{3}")


def duyin_rows(d):
    rows = []
    for ln in open(os.path.join(d, "读音.tsv"), encoding="utf-8").read().splitlines()[1:]:
        f = ln.split("\t")
        if len(f) >= 3 and f[0]: rows.append(f)
    return rows


_SY = None
def _syl(py):
    """把 jiāngjūn、wěi jī 这类读音切成音节（按 pypinyin 的音节表，回溯切分）。"""
    global _SY
    import unicodedata
    if _SY is None:
        from pypinyin.constants import PINYIN_DICT
        from pypinyin.style.tone import ToneConverter  # noqa: F401
        _SY = set()
        for v in PINYIN_DICT.values():
            for x in v.split(","):
                _SY.add("".join(ch for ch in unicodedata.normalize("NFD", x) if not unicodedata.combining(ch)).replace("ü", "v"))
    out = []
    for r in py.split():
        plain = "".join(ch for ch in unicodedata.normalize("NFD", r) if not unicodedata.combining(ch)).replace("ü", "v")
        if len(plain) != len(r): return None
        def go(i):
            if i == len(plain): return []
            for L in range(min(6, len(plain) - i), 0, -1):
                if plain[i:i + L] in _SY:
                    t = go(i + L)
                    if t is not None: return [r[i:i + L]] + t
            return None
        t = go(0)
        if t is None: return None
        out += t
    return out


HU = str.maketrans("於穀拚麴", "于谷拼曲")  # 12-27 简体页护住不转的字：读音库的行单字转简后是“于”，两边都归成同一个字再对，不然库里的读音落空


def duyin_rules(d):
    """读音库 → [(字串, 读音音节列表, 适用句id集合或None, 上下文短语列表, 依据)]。读不懂的行打印出来交人改库，不猜。"""
    rules, bad = [], []
    for f in duyin_rows(d):
        zi, ctx, du = f[0], f[1], f[2]; yj = f[3] if len(f) > 3 else ""
        ctxs = [x.strip() for x in re.split(r"[；;]", ctx) if x.strip()]
        if (m3 := re.fullmatch(r"(\d{3}\.\d{3})｜(.+)", ctx.strip())):  # 12-07 通鉴读音库写“句id｜上下文”：限本句，上下文用来定位；上下文对不上（异体、跨句）就整句生效
            ctxs = [] if m3.group(2).strip() == "整句" else [m3.group(2)]; sids = {m3.group(1)}  # “句id｜整句”：本句里该字全读这个音
        else: sids = {re.match(r"\d{2}\.\d{3}", x).group(0) for x in ctxs if SID.match(x)}
        phr = [x for x in ctxs if not SID.match(x)]
        parts = [x.strip() for x in re.split(r"[；;]", du) if x.strip()]
        for part in parts:
            m = re.match(r"^(?:(\d{2}\.\d{3})\s+|其余\s*|([㐀-鿿]+)(?:（[^）]*）)?\s*)?([a-zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜü ]+)$", part)
            if not m: bad.append("\t".join(f[:3])); continue
            sid1, word, py = m.group(1), m.group(2), m.group(3).strip()
            syl = _syl(py)
            w = word or zi
            if syl is None: bad.append("\t".join(f[:3])); continue
            if word and len(word) != len(syl):  # 如“陳兵 chén”：只给词里的本字定音，词作上下文
                zc = [ch for ch in re.split(r"[/／]", zi) if ch in t2s(word) or ch in word]
                if len(syl) == 1 and zc: phr = [word]; w = zc[0]
                else: bad.append("\t".join(f[:3])); continue
            if not word and len(syl) != len(zi):  # 如 将 jiāngjūn：读音带了后字，只取本字那一节
                if len(zi) == 1 and len(syl) > 1: syl = syl[:1]
                else: bad.append("\t".join(f[:3])); continue
            only = {sid1} if sid1 else (sids or None)
            if part.startswith("其余"): only = sids or None
            whole = ctx.strip() == "全书"
            if whole: phr = []
            rules.append((t2s(w).translate(HU), syl, only, ["".join(HAN.findall(t2s(x))).translate(HU) for x in phr], yj, bool(sid1), part.startswith("其余") or whole))
            phr = [x for x in ctxs if not SID.match(x)]
    return rules, bad


def zhuyin_text(text_s, sid, rules):
    """一句（简体，带标点）→ [[字, 拼音, 注音符号, 多音字1, 依据]]。"""
    from pypinyin import pinyin, Style
    from pypinyin.style.bopomofo import BopomofoConverter
    to_bopomofo = BopomofoConverter().to_bopomofo
    hz = HAN.findall(text_s); plain = "".join(hz)
    py = [x[0] for x in pinyin(plain, style=Style.TONE, errors=lambda s_: ["?"] * len(s_))]
    hetero = [len(set(x)) > 1 for x in pinyin(plain, style=Style.TONE, heteronym=True, errors=lambda s_: [["?"]] * len(s_))]
    src = [""] * len(hz)
    plain = plain.translate(HU)
    # 先排“其余”，再排一般，最后排指名句 id 的：后写的盖前面
    order = sorted(rules, key=lambda r: (0 if r[6] else 1 if not r[5] else 2))
    for w, syl, only, phr, yj, exact, rest in order:
        if only is not None and sid not in only: continue
        i = plain.find(w)
        hit = []
        loose = only is not None and phr and not any(p in plain for p in phr) and plain.count(w) == 1  # 限本句而上下文对不上（异体、跨句）：本句只有这一个字才生效，多个就不猜
        while i >= 0:
            ok = (only is not None and not phr) or (rest and not phr) or loose
            if not ok and phr:  # 上下文短语里含本字：只在短语覆盖处生效
                for p in phr:
                    k = plain.find(p)
                    while k >= 0:
                        if k <= i < k + len(p): ok = True; break
                        k = plain.find(p, k + 1)
                    if ok: break
            if ok: hit.append(i)
            i = plain.find(w, i + 1)
        for i in hit:
            for k, s_ in enumerate(syl): py[i + k] = s_; src[i + k] = "读音库：" + (yj or "照库")
    out = []
    for k, ch in enumerate(hz):
        try: bp = to_bopomofo(py[k])
        except Exception: bp = "?"
        out.append([ch, py[k], bp, 1 if (hetero[k] or src[k]) else 0, src[k]])
    return out


YI_CUO = {"似shì", "都dōu", "勒lēi", "子zi", "阙quē"}
def zhuyin(name):
    c = cfg()[name]; B = load(name, c); d = B["dir"]
    rules, bad = duyin_rules(d)
    gen, bys = [], {}  # 限句的行按句号分好，每句只看全书行和自己的行，次序照库（通鉴三万多行，逐句全扫太慢）
    for i, r in enumerate(rules):
        if r[2] is None: gen.append((i, r))
        else:
            for x in r[2]: bys.setdefault(x, []).append((i, r))
    of = lambda sid: [r for _, r in sorted(gen + bys.get(sid, []), key=lambda x: x[0])]
    od = os.path.join(d, "_注音"); os.makedirs(od, exist_ok=True)
    rep = ["段\t句id\t字\t读音\t来源"]
    for p in B["pian"]:
        for dn in p["段"]:
            zi = []
            for s in duan_sents(B, dn):
                rows = zhuyin_text(t2s(s["bd"]), s["id"], of(s["id"]))
                zi += rows
                rep += [f"{dn['id']}\t{s['id']}\t{r[0]}\t{r[1]}\t{r[4] or '默认（pypinyin）'}" for r in rows if r[3]]
            json.dump({"x": "".join(t2s(s["bd"]) for s in duan_sents(B, dn)), "段": dn["id"], "zi": zi}, open(os.path.join(od, dkey(dn) + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(od, "多音字核对表.tsv"), "w", encoding="utf-8").write("\n".join(rep) + "\n")
    xy = [r for r in rep[1:] if r.split("\t")[4].startswith("默认") and r.split("\t")[2] + r.split("\t")[3] in YI_CUO]  # 12-31 默认音常错的字，没进读音库就提醒
    if xy: print(f"  默认音可疑 {len(xy)} 处，逐处看过、补进读音库：", " ".join(sorted({x.split("\t")[1] + x.split("\t")[2] + x.split("\t")[3] for x in xy})[:60]))
    print(f"{name} 注音：{sum(len(p['段']) for p in B['pian'])} 段；多音字处 {len(rep) - 1}；读音库读不懂 {len(bad)} 行")
    for b in bad: print("  读不懂：", b)


# ———————————————— 页面 ————————————————
ZHUJIA = ["曹操", "孟氏", "李筌", "杜牧", "陳皥", "賈林", "杜佑", "梅堯臣", "王晳", "何氏", "張預"]


def chuchu(o, short=False, main=None):
    if not o: return ""
    a, b = o["起"], o["止"]
    if "叶" in a:  # 12-26 诗经：真叶号加扫描页，如“卷一第二叶上第 5 行，扫描第 1 册第 6 页”
        yp = lambda x: f'{x.get("卷名") or "卷" + cn_num(x["卷"])}第{cn_num(x["叶"])}叶{x["面"]}'
        if "善成堂" in (b.get("卷名") or "") and "善成堂" not in (a.get("卷名") or ""):
            return f'{yp(a)}第 {a["行"]} 行起，扫描第 {a["册"]} 册第 {a["图"]} 页起；末段用{yp(b)}补，到第 {b["行"]} 行，扫描第 {b["册"]} 册第 {b["图"]} 页'
        t = ("第" if a.get("卷名") in ("卷上", "卷下", "百家姓考略", "千字文註") else f'第 {a["册"]} 册第') + f' {a["图"]}' + (f'—{b["图"]}' if a["图"] != b["图"] and a["册"] == b["册"] else "") + " 页" + (f'至第 {b["册"]} 册第 {b["图"]} 页' if a["册"] != b["册"] else "")
        if yp(a) == yp(b): h = yp(a) + f'第 {a["行"]}' + (f'—{b["行"]}' if a["行"] != b["行"] else "") + " 行"
        else: h = yp(a) + f'第 {a["行"]} 行至' + (yp(b) if a["卷"] != b["卷"] else "第" + yp(b).split("第", 1)[1]) + f'第 {b["行"]} 行'
        if not (a["图"] and b["图"]):  # 12-26 诗经：扫描本缺的半叶（卷五第十四叶下、第十五叶上）图号记 0，“补”写拿什么补的
            e, q = (a, b) if a["图"] else (b, a)
            return h + "，" + (f'扫描第 {e["册"]} 册第 {e["图"]} 页，所缺半叶用' if e["图"] else "") + q["补"] + ("" if e["图"] else "（所用扫描本缺这半叶）")
        return h + "，扫描" + t
    if "影宋本PDF页" in a:  # 12-03 主人定上屏用影宋本（一个 PDF，不分册）；国图字段只对字
        f = lambda x: f'第 {x["影宋本PDF页"]} 页{"右" if x["半叶"] == "R" else "左"}半叶第 {x["行"]} 行'
        return f(a) + ("" if f(a) == f(b) else "至" + f(b))
    f = lambda x: f'第 {x["PDF页"]} 页{"右" if x["半叶"] == "R" else "左"}半叶' + (f'第 {x["行"]} 行' if "行" in x else "")
    if "册" not in a:  # 12-04 心经：单册底本；注引别的本子（如法藏《略疏》）时前面署本名
        return (o["本"] if main and o.get("本") and o["本"] != main else "") + f(a) + ("" if f(a) == f(b) else "至" + f(b))
    s = f'第 {a["册"]} 册' + f(a) + ("" if a == b else "至" + (f'第 {b["册"]} 册' if b["册"] != a["册"] else "") + f(b))
    return s


def hy_key(x):
    if "叶" in x: return f'{str(x["卷"]) + {"上": "1", "下": "2"}[x["卷名"][-1]] if x.get("卷名", "")[-1:] in ("上", "下") else x["卷"]}-{x["叶"]:02d}{"a" if x["面"] == "上" else "b"}'  # 12-26 诗经：卷-叶、a 上半叶 b 下半叶
    return _hy_key(x)
def _hy_key(x):  # 12-04 心经半叶图名不补零（21R）；12-05 通鉴卷四起第 2 册，键加前缀 cw2_（免和第 1 册撞名）
    if "影宋本PDF页" in x: return f'{x["影宋本PDF页"]:03d}{x["半叶"]}'
    return (f'cw{x["册"]}_' if int(x.get("册", 1)) > 1 else "") + f'{x["PDF页"]}{x["半叶"]}'
def hy_parse(k):  # 半叶键 → (册, 页, 右左)
    if (m := re.match(r"(\d+)-(\d+)([ab])$", k)): return int(m.group(1)), int(m.group(2)), "R" if m.group(3) == "a" else "L"
    m = re.match(r"(?:cw(\d+)_)?(\d+)([LR])$", k); return int(m.group(1) or 1), int(m.group(2)), m.group(3)
def hy_ord(k): c, n, s = hy_parse(k); return (c, n, 0 if s == "R" else 1)  # 一叶先右半叶后左半叶
CN_NUM = "〇一二三四五六七八九十"
def cn_num(n):  # 12-10 第十一册起超过十
    if n >= 100: return CN_NUM[n // 100] + "百" + ("" if n % 100 == 0 else ("零" if n % 100 < 10 else "一" if n % 100 < 20 else "") + cn_num(n % 100))
    return CN_NUM[n] if n <= 10 else ("" if n < 20 else CN_NUM[n // 10]) + "十" + (CN_NUM[n % 10] if n % 10 else "")


_YB2 = os.path.join(HERE, "yuanye_yb2.txt")  # 12-27 转正后重出的半叶：一行一个键，图在同书 yb2/ 下（旧图留在 yb/，外面缓存着的旧页不受影响）
YB2 = set(open(_YB2, encoding="utf-8").read().split()) if os.path.exists(_YB2) else set()
def yb_url(img, k): return (img[:-3] + "yb2/" if k in YB2 and img.endswith("/tongjian/yb/") else img) + k + ".webp"


def yuanye_pane(ss, K, img, esc, ZK=None):
    """12-03 段页原页框：本段经文与注所跨的影宋本半叶图，每句经文所在列框成 rect.hl（点句即亮，ZJ_JS 管）。
    K＝原页框.json：{半叶键: {W, H, 框: [左, 上, 右, 下], 列宽}}，列从版框右边起数。"""
    if not img or not K: return ""
    keys = sorted(K, key=hy_ord)
    def span(o):
        if 0 in (o["起"].get("图"), o["止"].get("图")):  # 12-26 诗经：扫描缺半叶，按叶次取框表里有的那几面
            lo, hi = hy_ord(hy_key(o["起"])), hy_ord(hy_key(o["止"])); return [k for k in keys if lo <= hy_ord(k) <= hi]
        try: i, j = keys.index(hy_key(o["起"])), keys.index(hy_key(o["止"]))
        except (KeyError, ValueError): return None
        return keys[i:j + 1]
    used = []
    for s in ss:
        for o in [s.get("出处")] + [z.get("出处") for z in s.get("注", []) if (z.get("出处") or {}).get("本", s["出处"].get("本")) == s["出处"].get("本")]:  # 12-04 注引别的本子不上原页栏
            sp = span(o) if o else None
            if sp is None: return ""  # 有一处对不上就不出框，免得框错
            used += sp
    used = sorted(set(used), key=hy_ord)
    if not used: return ""
    hl = {k: [] for k in used}
    for j, s in enumerate(ss, 1):
        a, b = s["出处"]["起"], s["出处"]["止"]; sp = span(s["出处"])
        bx = [x for x in (ZK or {}).get(s["id"], []) if x and x[0] in hl]
        if bx:  # 12-04 有逐字框就按字框画：同一半叶里相邻的字（x 相近、上下相接）并成一个框，只框这句的大字，不带邻列和小注
            grp = []
            for x in bx:
                g = grp[-1] if grp else None
                if g and g[0] == x[0] and abs((g[1] + g[3]) / 2 - (x[1] + x[3] / 2)) < x[3] * .6 and x[2] - g[4] < x[4] * 1.5:
                    g[1], g[2], g[3], g[4] = min(g[1], x[1]), min(g[2], x[2]), max(g[3], x[1] + x[3]), max(g[4], x[2] + x[4])
                else: grp.append([x[0], x[1], x[2], x[1] + x[3], x[2] + x[4]])
            for k, l, t, r, bt in grp:
                hl[k].append(f'<rect class="hl" data-s="{j}" x="{l - 3:.0f}" y="{t - 3:.0f}" width="{r - l + 6:.0f}" height="{bt - t + 6:.0f}"/>')
            continue
        for k in (sp if sp and "框" in K[sp[0]] else []):  # 没有列框数据的书（心经）只按逐字框画
            c0 = a["行"] if k == sp[0] else 1; c1 = b["行"] if k == sp[-1] else 8
            l, t, r, bt = K[k]["框"]; w = K[k]["列宽"]
            hl[k].append(f'<rect class="hl" data-s="{j}" x="{r - c1 * w:.0f}" y="{t:.0f}" width="{(c1 - c0 + 1) * w:.0f}" height="{bt - t:.0f}"/>')
    out = ""
    for k in used:
        c_, n_, s_ = hy_parse(k); nm = f'原页 {"第" + cn_num(c_) + "册" if c_ > 1 else ""}第 {n_} 页{"右" if s_ == "R" else "左"}半叶'
        if K[k].get("名"): nm = "原页 " + K[k]["名"]  # 12-26 诗经：框表自带叶名
        out += (f'<a class="yyp" href="{yb_url(img, k)}" target="_blank" data-p="{k}"><svg viewBox="0 0 {K[k]["W"]} {K[k]["H"]}" role="img" aria-label="{esc(nm)}">'
                f'<image href="{yb_url(img, k)}" width="{K[k]["W"]}" height="{K[k]["H"]}"/>{"".join(hl[k])}</svg><span>{esc(nm)}</span></a>')
    return out


def xt_gx(gx):
    """12-04 主人问“孙子兵法融入星图了吗”：登记书（open 为 true）的书单“互见表”（形状同孟子、周易：条＝zhang 段号、ju、c 论语章号、kind、q、src）
    作“书外互见 · 书名”进中文星图；同一（段, 论语章）只留一条，出处＞注家引＞相通。口径同 11-23 主人点卡：星图含一孔录对读。只进星图，论语章页不动。"""
    if not gx or "raw" not in gx: return gx
    rank = {"出处": 0, "明引": 0, "注家引": 1, "相通": 2}; add = []  # 12-04 通鉴互见用“明引”
    for name, c in cfg().items():
        if not c.get("open"): continue
        d = os.path.join(SRC, c["dir"]); bp = os.path.join(d, "书单.json")
        if not os.path.exists(bp): continue
        meta = _j(bp); hp = os.path.join(d, (meta.get("互见表") or "").split("（")[0].split("/")[-1])
        if not meta.get("互见表") or not os.path.exists(hp): continue
        bk = t2s(meta["书名"]); pn = {p.get("篇号", p.get("卷号")): t2s(p.get("篇") or p.get("纪") or p.get("卷", "")) for p in meta["篇章表"]}; best = {}
        for r in _j(hp).get("条") or []:
            if r.get("kind") not in rank: continue
            k = (str(r["zhang"]), str(r["c"]))
            if k not in best or rank[r["kind"]] < rank[best[k]["kind"]]: best[k] = r
        for (z, cz), r in sorted(best.items()):
            add.append({"a": f"lunyu:{cz}", "b": f'{c["slug"]}:{z}', "type": "书外互见", "kind": r["kind"], "book": bk, "quote": r.get("q", ""),
                        "txt": f"《{bk}》{pn.get(z.split('.')[0], '')} {z}｜《论语》“{r.get('q', '')}”", "src": r.get("src", ""), "from": "zd_lyhj"})
    if not add: return gx
    raw = gx["raw"]; st = dict(raw.get("stats", {})); st["书外互见"] = st.get("书外互见", 0) + len(add)
    return dict(gx, raw=dict(raw, rels=list(raw["rels"]) + add, stats=st))


def kw_zhuju(dr, BM):
    """12-11 勘误逐句：<书目录>/勘误逐句.tsv（日期、句id、类、原来、改为、勘误行范围）。返回 ({句或段id: [行]}, {(日期, 范围): 勘误页锚点})。"""
    import csv
    p = os.path.join(SRC, dr, "勘误逐句.tsv"); K = {}
    if os.path.exists(p):
        for r in csv.reader(open(p, encoding="utf-8"), delimiter="\t"):
            if len(r) >= 6 and r[0] != "日期": K.setdefault(r[1], []).append(r)
    A = {(r[0], r[2]): f"kw-{i}" for i, r in enumerate(BM.parse_kanwu(BM.KANWU_DEFAULT), 1)}
    return K, A


def kw_tag(kwl, P):
    return (f'<p class="kwtag kwz"><span class="kwn">本段改过 {len(kwl)} 处</span>最近一次 {kwl[0][0]} · <a href="#kw">看改了什么</a> · '
            f'<a href="{P}kanwu.html">全部勘误</a></p>')


def _dmark(a, b, esc):
    """两段文字标出不同处：前后相同的部分原样，中间不同的部分加 <mark>。"""
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]: i += 1
    j = 0
    while j < min(len(a), len(b)) - i and a[-1 - j] == b[-1 - j]: j += 1
    f = lambda s: esc(s[:i]) + (f"<mark>{esc(s[i:len(s) - j])}</mark>" if s[i:len(s) - j] else "") + esc(s[len(s) - j:])
    return f(a), f(b)


def kw_sec(kwl, KWA, sent_txt, P, esc):
    li = []
    for r in kwl:
        where = (f'“{esc(sent_txt[r[1]][:18])}{"…" if len(sent_txt[r[1]]) > 18 else ""}”' if r[1] in sent_txt else "本段题目" if r[2] == "段题" else "本段")
        if r[2] == "读音":  # 原来栏写成“上下文【字】　字 旧读”：上下文挪到位置栏，原来只留旧读
            ctx, _, old = r[3].partition("　")
            where = esc(ctx).replace("【", "<mark>").replace("】", "</mark>"); a, b = esc(old or r[3]), esc(r[4])
        else: a, b = _dmark(r[3], r[4], esc)
        anc = KWA.get((r[0], r[5]))
        li.append(f'<li class="kwc"><p class="kwm"><span class="kwd">{r[0]}</span><span class="kwt">{esc(r[2])}</span><span class="kww">{where}</span></p>'
                  f'<div class="kwx"><p class="kwo"><small>原来</small><span>{a}</span></p><p class="kwn"><small>改为</small><span>{b}</span></p></div>'
                  + (f'<p class="kwy"><a href="{P}kanwu.html#{anc}">这一批勘误的依据 →</a></p>' if anc else "") + "</li>")
    return (f'<section class="sec kw kwz" id="kw"><h2><i>勘</i>这一段改过什么</h2><p class="note">错了公开改：原来怎么写、改成什么都留着。'
            f'原文旁标“改”的句子，点开也能看。</p><ol class="kwcards" lang="zh-Hans">{"".join(li[:8])}</ol>'
            + (f'<details class="kwmore"><summary>还有 {len(li) - 8} 处，展开看</summary><ol class="kwcards" lang="zh-Hans" start="9">{"".join(li[8:])}</ol></details>' if len(li) > 8 else "")
            + '</section>')


def build_all(BM, L, write, P, S_IDX=None):
    urls = []
    for name, c in cfg().items():
        if not L.code.startswith("zh"): continue
        B = load(name, c)
        if B: urls += build_book(BM, B, L, write, P, S_IDX)
    return urls


def build_book(BM, B, L, write, P, S_IDX=None):
    esc, page, fold, quotes = BM.esc, BM.page, BM.fold, BM.quotes
    c = B["c"]; meta = B["meta"]; slug = c["slug"]; bk = meta["书名"]
    hant = L.code == "zh-Hant"
    is_open = bool(c.get("open")); img = c.get("img", "")
    _kp = os.path.join(SRC, c["dir"], "原页框.json"); KU = _j(_kp) if os.path.exists(_kp) else {}
    _zp = os.path.join(SRC, c["dir"], "原页逐字框.json"); ZK = _j(_zp).get("句", {}) if os.path.exists(_zp) else {}  # 12-04 逐字原页框（开卷飞字用）：{句id: [[半叶, x, y, w, h], …]}
    _yp = os.path.join(SRC, c["dir"], "异文.json"); YW = _j(_yp).get("句", {}) if os.path.exists(_yp) else {}
    KWZ, KWA = kw_zhuju(c["dir"], BM)  # 12-11 主人点卡勘误改版（乙）：勘误落到句，章页标“本段改过 N 处”、句旁“改”
    NOIDX = "" if is_open else '<meta name="robots" content="noindex,follow">'
    CODES = ["zh-Hans", "zh-Hant"]
    Y = (lambda s: "\ue010" + zheng(s) + "\ue011") if hant else t2s  # 繁体页底本字形（异体换正字）原样，整页转繁时不再碰
    if hant:
        _w = write
        def write(rel, text): _w(rel, text.replace("</main>", HANT_MARK + "</main>", 1))
    elif bk == "资治通鉴":
        _w = write
        def write(rel, text): _w(rel, tj_ming(text))  # 12-27 补挑错：简体页白话里的人名地名，统一成原文的简体写法
    urls = []
    src = c.get("src") or meta["底本"]["名"].split("，")[0]
    pians = B["pian"]; allduan = [(p, dn) for p in pians for dn in p["段"]]
    W = c.get("词", {}); ZM = W.get("注名", "注"); MAIN = pians[0]["句"][0]["出处"].get("本") if pians and pians[0]["句"] else None  # 12-04 书不同的说法放 zhangdan.json 的“词”，不写进代码
    if hant and W.get("姓护字"):  # 百家姓：繁体页白话里做姓、做名的字照本句原文，不按今字转（范姓不能成“範姓”）；只在这次出页的副本上改
        HU_ = set(W["姓护字"]); FAN = re.compile("后(?=[来代])|(?<=这)里")
        def bhh(s):
            if not s.get("bh"): return s
            for a_, b_ in W.get("姓护词", {}).items(): s = {**s, "bh": s["bh"].replace(a_, "\ue010" + b_ + "\ue011")}
            m = {}
            for ch in zheng(s["bd"]): m.setdefault(t2s(ch), set()).add(ch)
            no = {q.start() for q in FAN.finditer(s["bh"])} | {i for q in re.finditer("\ue010.*?\ue011", s["bh"]) for i in range(*q.span())}
            return {**s, "bh": "".join("\ue010" + next(iter(m[ch])) + "\ue011" if ch in HU_ and i not in no and len(m.get(ch, ())) == 1 else ch for i, ch in enumerate(s["bh"]))}
        B = {**B, "sent": {k: bhh(s) for k, s in B["sent"].items()}}
    UD, UP = W.get("段名", "段"), W.get("篇名", "篇")  # 12-26 诗经：一段就是一篇（關雎），上一层是“周南”这样的组
    shi = bool(W.get("诗"))  # 诗：一句一行、分章空行，篇号三位通排（组内次序另数）
    dno = lambda p, dn: dn.get("次") or p["段"].index(dn) + 1 if shi else int(dn["id"].split(".")[-1])
    did = lambda dn: dn["id"].split(".")[-1]
    ftm = lambda t: t.format(bk=bk, np=len(pians), nd=len(allduan))
    cz = lambda o: chuchu(o, main=MAIN)
    pnm = lambda p: t2s(p["篇"]) if not hant else p["篇"]
    rel_d = lambda dn: f"{slug}/{dkey(dn)}/"
    rel_p = lambda p: f"{slug}/{p['篇号']}/"
    def ttl(dn):
        if hant and W.get("分段") and dn.get("题"): return Y(dn["题"])  # 百家姓：姓不能按今字转（范、余、于、干）
        if dn.get("题"): return t2s(dn["题"])  # 12-04 通鉴：段有题（如“三家分晋：初命晋大夫为诸侯”）就用题
        return cut16(dn)
    def cut16(dn):
        t = "".join(zheng(s["bd"]) if hant and W.get("姓护字") else t2s(s["bd"]) for s in duan_sents(B, dn))
        h = BM.seo_head(t, 99)  # 12-04 补挑错：标题截到句读处，不截在词中间
        if len(h) > 16:
            cut = max((i for i, ch in enumerate(h[:16]) if ch in "，、；：。？！" and i >= 5), default=None)
            if cut is None: cut = next((i for i, ch in enumerate(h) if ch in "，、；：。？！" and 16 <= i <= 26), None)  # 12-07 修改单：前 16 字没有句读，就延到 26 字内第一个句读，不截半个词
            h = (h[:cut] if cut else h[:15]) + "…"
        return Y(h.rstrip("，、；：")) if hant and W.get("姓护字") else h.rstrip("，、；：")
    cover = BM.mcv(P, "", True, slug, bk); cover_s = BM.mcv(P, "", False, slug, bk)
    jnote = lambda: '<p class="note">原文据' + esc(src) + "；简体栏转简体，繁体栏照底本字形。标点为一孔录所加。</p>"

    # 篇页：段目录＋全篇白话（逐句白话连成）
    def pian_body(p):
        hj = "".join(f'<p class="note hujian">{esc(x["文"])}：<a href="{P}{slug}/{x["篇号"]}/">{esc(x["名"])}</a>。</p>' for x in p.get("互见", []))  # 12-26 诗经：卫风、魏风同音，组页互相标明
        toc = hj + '<ol class="toc">' + "".join(
            f'<li><a href="{P}{rel_d(dn)}"><em>{dn["id"]}</em><b>{esc(ttl(dn))}</b><span><span lang="zh-Hans">{esc(Y("".join(s["bd"] for s in duan_sents(B, dn)))[:0])}{esc(t2s("".join(s["bd"] for s in duan_sents(B, dn)))[:40])}…</span></span></a></li>'
            for dn in p["段"]) + "</ol>"
        bh = "".join(f'<p><a class="pgref" href="{P}{rel_d(dn)}">{dn["id"]}</a> {esc("".join(s.get("bh", "") for s in duan_sents(B, dn)))}</p>' for dn in p["段"])
        tz = p.get("题") or {}
        note = ""
        if tz.get("注"):
            note = f'<details class="sec fold"><summary><h2>{esc(W.get("题注名", "篇题下诸家注"))}</h2></summary>' + "".join(
                f'<p><span lang="zh-Hant">{esc(Y(z.get("bd") or z["原话"]))}</span></p>' for z in tz["注"]) + f'<p class="note">见底本{chuchu(tz.get("出处"))}。</p></details>'
        return toc + f'<section class="sec sec-白"><h2><i>白</i>全篇白话</h2>{bh}<p class="note">由各{UD}逐句白话连成，{esc(meta["白话依据"]["值"])}。</p></section>' + note
    items = [(p["篇号"], pnm(p), f'{len(p["段"])} {UD} · {len(p["句"])} 句', pian_body(p), "") for p in pians]
    def bk_page(sl, nm, body):
        write(f"{slug}/{sl}/index.html", page(L, f"《{t2s(bk)}·{nm}》原文、白话与{ZM}｜一孔录", f"《{bk}·{nm}》分{UD}原文、白话{'' if W.get('无见') else '、一孔之见'}与{ftm(W.get('注说', ZM))}。", f"{slug}/{sl}/", body, None, "pg-book", head_extra=NOIDX, codes=CODES))
        if is_open: urls.append(f"{BM.DOMAIN}/{L.prefix}{slug}/{sl}/")
    groups = BM.pian_layer(L, P, write, urls, slug, bk, items, f"{P}{rel_d(allduan[0][1])}", bk_page, cover)
    if c.get("词", {}).get("诗"): groups = groups.replace("从第一章读起", f"从第一{UD}读起", 1)
    nsent = sum(len(p["句"]) for p in pians)
    lead = (ftm(W.get("导语", "《{bk}》一段一页：原文带拼音，逐句白话，一孔之见。"))
            + W.get("来源", "原文、注文照{src}录出").format(src=esc(src)) + f"，白话{esc(meta['白话依据']['值'])}。")
    xs = [(a, dn, sid) for p in pians for dn in p["段"] for a, sid in dn.get("姓", [])]  # 百家姓：按姓查，直接跳到那一页里这个姓的头一句
    xing = ('<section class="sec"><h2>按姓查</h2><p class="xingb">' + " ".join(f'<a href="{P}{rel_d(dn)}#s{int(sid.split(".")[-1])}">{esc(Y(a) if hant else t2s(a))}</a>' for a, dn, sid in xs) + "</p></section>") if xs else ""
    body = f"""<div class="chhead bk"><div class="wrap">{cover}<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a></p>
<h1><span class="no">《{bk}》 · {len(pians)} {UP} {len(allduan)} {UD} {nsent} 句</span>{bk}</h1></div></div>
<main class="wrap narrow"><p class="lead">{lead}</p>{xing}{groups}</main>"""
    write(f"{slug}/index.html", page(L, f"《{bk}》原文、白话与{ZM}｜一孔录", ftm(W.get("书描述", "《{bk}》分段原文、白话、一孔之见与原页。")), f"{slug}/", body, None, "pg-book", head_extra=NOIDX, codes=CODES))
    if is_open: urls.append(f"{BM.DOMAIN}/{L.prefix}{slug}/")

    _myp = os.path.join(SRC, c["dir"], "明引连线-v1.json"); MY = {}
    for x in (_j(_myp)["条"] if os.path.exists(_myp) else []): MY.setdefault(x["zhang"], []).append(x)
    MYM = _j(os.path.join(HERE, "mingyin_ming.json")) if MY else {}
    _hjp = os.path.join(SRC, c["dir"], "互见连线-v1.json"); HJ = {x["章"]: x for x in (_j(_hjp)["条"] if os.path.exists(_hjp) else [])}  # 12-27 千家诗、唐诗同收的诗互相指路（hujian.py 出）
    # 段页
    W0, src0 = W, src
    for k, (p, dn) in enumerate(allduan):
        W = {**W0, **(c.get("词篇") or {}).get(p["篇号"], {})}; src = W.get("src", src0); ZM = W.get("注名", "注")  # 12-27 千家诗：七言、五言两个底本，按组换说法
        ss = duan_sents(B, dn); key = f"{c.get('键', 'sz')}.{dn['id']}"; rel = rel_d(dn); url = f"{BM.DOMAIN}/{L.prefix}{rel}"
        sents = [t2s(s["bd"]) for s in ss]
        zy_ = BM.ZJ.zhuyin_book(c["dir"][1:], dkey(dn), sents)
        rows = [{"zhu": [[Y(z.get("bd") or z["原话"]), cz(z.get("出处"))] for z in s.get("注", [])] + ([[r["读法"], r["类"]] for r in YW.get(s["id"]) or []] if W.get("校记入栏") else []), "hj": [],
                 "kw": [[f'{r[2]}：原来“{r[3]}”', f'{r[0]} 改为“{r[4]}”'] for r in sorted(KWZ.get(s["id"], []), key=lambda r: r[0], reverse=True)]} for s in ss]
        reads = []
        if shi:  # 诗：朱传一章只注在章末句下，点本章别的句子也带出来；读音栏列本篇难字
            for j, s in enumerate(ss):
                end = max(i for i, x in enumerate(ss) if x.get("章") == s.get("章"))
                if j != end: rows[j]["zhu"] += [[Y(z["bd"]), "整章的注，" + cz(z["出处"])] for z in ss[end]["注"] if z["类"] == "传"]
            seen = set(); ids = {s["id"]: t for s, t in zip(ss, sents)}
            for f in duyin_rows(os.path.join(SRC, c["dir"])):
                sid, _, ph = f[1].partition("｜")
                key_ = (f[0], f[2])
                if sid in ids and key_ not in seen: seen.add(key_); reads.append([t2s(f[0]) if len(f[0]) == len(ph) else t2s(ph)[:len(f[0])], "", f[2]])
        text_s = "".join(sents)
        bq = f'<blockquote lang="{"zh-Hant" if hant else "zh-Hans"}" data-src="{esc(bk + " " + dn["id"] + " · 一孔录")}" data-url="{url}" data-short="" data-sep="，" data-reads="{esc(json.dumps(reads, ensure_ascii=False)) if reads else "[]"}" data-rl="" data-hj="{{}}">'
        kwl = sorted([r for s in ss for r in KWZ.get(s["id"], [])] + KWZ.get(dn["id"], []), key=lambda r: r[0], reverse=True)
        zf = lambda j, s: (("" if j == 1 else '<span class="zhj" aria-hidden="true"></span>') if shi and (j == 1 or s.get("章") != ss[j - 2].get("章")) else "")  # 诗分章处空一行
        ju = "".join(zf(j, s) + f'<span class="ju{" kwj" if s["id"] in KWZ else ""}{" da" if s.get("大") else ""}" id="s{j}" data-n="{j}" data-id="{s["id"]}" tabindex="0"{' style="font-size:1.3em;line-height:1.9"' if s.get("大") else ""}>{esc(Y(s["bd"]) if hant else sents[j - 1])}</span>' for j, s in enumerate(ss, 1))
        cc_ = {"起": ss[0]["出处"]["起"], "止": ss[-1]["出处"]["止"]}
        pane = yuanye_pane(ss, KU, img, esc, ZK)  # 12-03 影宋本半叶图（img 空或框表没有就不出）
        cap = f"原文据{src}，底本{chuchu(cc_)}。点一句，" + ("右边原页框出这一句，" if pane else "") + f"下面看这一句的{W.get('点句看', ZM)}。"
        kj = ""  # 12-04 开卷飞字：有逐字框且字数与页面原文汉字一一对上的句子才飞；对不上的句子填空（kaijuan.js 跳过空框），整段没有一句对上就不给
        if pane and ss:
            _shown = [Y(s["bd"]) if hant else sents[j] for j, s in enumerate(ss)]
            _n = [len(re.findall(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0002ffff]", t)) for t in _shown]
            _ok = [s["id"] in ZK and len(ZK[s["id"]]) == n for s, n in zip(ss, _n)]
            if any(_ok):
                kj = '<script type="application/json" class="zjkj">' + json.dumps({"z": [b for s, n, o in zip(ss, _n, _ok) for b in (ZK[s["id"]] if o else [None] * n)]}, ensure_ascii=False, separators=(",", ":")) + "</script>"
        fig = (f'<figure class="yuanwen dz zdan{"" if pane else " nopane"}{" shi" if shi and not W.get("文") else ""}{" duan" if W.get("分段") else ""}"><div class="dztools"><span class="prog">{esc(pnm(p))} · 第 {dno(p, dn)} {UD}</span></div>'
               f'<div class="dzgrid"><div>{bq}{ju}</blockquote><figcaption>{esc(cap)}</figcaption></div>' + (f'<div class="yypane">{pane}</div>' if pane else "") + '</div>'
               f'<script type="application/json" class="zjdata">{json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")}</script>{kj}{BM.zy_tag(zy_)}</figure>')
        bh = "".join(s.get("bh", "") for s in ss)
        bhp = f'<p lang="zh-Hans">{esc(bh)}</p>'
        if shi: bhp = "".join(f'<p lang="zh-Hans">{esc("".join(s.get("bh", "") for s in ss if s.get("章") == z))}</p>' for z in dict.fromkeys(s.get("章") for s in ss))
        bh_html = f'<section class="sec sec-白"><h2><i>白</i>{L.t("baihua")}：“{esc(re.sub(r"[“”‘’…]", "", cut16(dn)).rstrip("，、；：。"))}”是什么意思</h2>{bhp}<p class="note">逐句直译，{esc(meta["白话依据"]["值"])}。</p></section>' if bh else ""
        yk = dn.get("yk", "")
        yk_ps = "</p><p>".join(quotes(x.strip()) for x in re.split(r"\n\s*\n", yk.strip()))  # 稿里空一行＝另起一段（“原页可以对”那一段）
        yk_html = f'<section class="gist ykan" id="ykan"><h2>这一{UD}讲什么</h2><p><b class="anlab">一孔之见：</b>{yk_ps}</p></section>' if yk else ""
        zp = dn.get("总评"); zp_html = ""  # 古文观止：篇末选家总评，单独一节
        if zp: zp_html = f'<section class="sec sec-评"><h2><i>评</i>{esc(W.get("总评题", "吴楚材、吴调侯怎么评这一篇"))}</h2><p><span lang="{"zh-Hant" if hant else "zh-Hans"}">{esc(Y(zp["bd"]))}</span> <small class="pgref">（{cz(zp["出处"])}）</small></p></section>'
        # 争议读法：本段句子上的
        zyl = [z for z in (B["zy"].get(p["篇号"]) or []) if z.get("句") in {s["id"] for s in ss}]
        zy_html = ""
        if zyl:
            zy_html = '<section class="sec sec-议"><h2><i>议</i>这一' + UD + '的争议读法</h2>' + "".join(
                f'<div class="zyi"><h3>{esc(z["t"])}</h3>' + "".join(f'<p><b>{esc(r["k"])}</b>（{esc(r["who"])}）：{esc(r["t"])}</p>' for r in z["r"])
                + (f'<p class="note">本站取{esc(z["定"].split("（")[0])}。</p>' if z.get("定") else "") + "</div>" for z in zyl) + "</section>"
        yw_html = ""  # 12-07 “用字”异文两边都显示原字形（转简会变成同一个字）。12-04 通鉴：对校本异文（_<书>/异文.json：{"句": {句id: [{宋本, 类, 出处}]}}），正文照底本不改字
        # 12-26 诗经：校记是一孔写的简体话，繁体页整句转繁，只护住引号里的原字；其余书照旧整条走 Y
        JZ = (lambda t: re.sub("“([^”]*)”", lambda m: "“" + Y(m.group(1).replace("艺", "藝").replace("荠", "薺").replace("木虫", "木蟲")) + "”", t)) if hant and W.get("诗") else Y
        if W.get("校记入栏"): JZ = lambda t: t  # 12-27 千家诗：校记引号里也写简体，繁体页整条转繁；简体页也照录校记原话，免得“打毬”变“打球”
        ywl = [(s, r) for s in ss for r in (YW.get(s["id"]) or [])]
        if ywl:
            yw_html = (f'<section class="sec sec-异"><h2><i>异</i>{esc(W.get("异文题", "这一段的异文"))}</h2><ul class="ywl">' + "".join(
                f'<li><p>{esc((lambda t: t if r.get("类") == "用字" and not hant else Y(t))(s["bd"]))}</p><p><b>{esc(W.get("对校名", "对校本"))}</b>：{esc((lambda t: t if r.get("类") == "用字" and not hant else JZ(t))(r.get("宋本") or r.get("读法", "")))}<small>（{esc(r.get("类", ""))}；{esc(JZ(r.get("出处", "")))}）</small></p></li>' for s, r in ywl)
                + f'</ul><p class="note">{esc(W.get("异文说明", "原文照底本，不据对校本改字。"))}</p></section>')
        # 12-27 明引连线：本段原文或注家引了站上别的书，列出对方原话和链接（数据 _<书>/明引连线-v1.json）；给建站看的附注不上页
        myl = MY.get(dn["id"], [])
        if myl:
            def my_li(x):
                nt = "；".join(t for t in re.split("[；]", x.get("note", "")) if t and not re.search("互见-|录文|q 是|本条", t))
                nt = re.sub("，$", "", nt)
                wz = "/" + (P.strip("/") + "/" if P.strip("/") else "") + x["对方网址"].split(".com/")[1]
                yj = Y("".join(z["bd"] for z in ss[x["ju"] - 1:x.get("至ju", x["ju"])])) if not x.get("注家") else Y(x["q"])
                nm = MYM.get(x["对书"] + " " + x["c"], x["c"])
                return (f'<li><p>{(esc(Y(x["注家"])) + "注引：") if x.get("注家") else ""}{esc(yj)}</p><p><b>《{x["对书"]}》{esc(nm)}</b>：{esc(Y("".join(x["对方原话"])))}<small>（{x["引法"]}{esc("；" + nt) if nt else ""}）</small> <a href="{wz}">对着原页看 ›</a></p></li>')
            yw_html += f'<section class="sec sec-引"><h2><i>引</i>{esc(W.get("引题") or f"这一{UD}引了哪本书")}</h2><ul class="ywl">{"".join(my_li(x) for x in myl)}</ul></section>'
        hj = HJ.get(dn["id"])
        if hj and any(t2s(s["bd"]) != t2s(y["本"]) for y in hj["异"] for s in ss if s["id"] == y["句"]): print("互见连线过期，这一首先不出，要重跑 hujian.py：", bk, dn["id"]); hj = None
        if hj:
            yj = "两本正文一样" + ("，只有个别字写法不同。" if hj["字形不同"] else "。") if not hj["异"] else f"两本各照各的底本，有 {len(hj['异'])} 句不同："
            yw_html += (f'<section class="sec sec-互"><h2><i>互</i>《{hj["对书"]}》也收了这{UD}</h2><p>' + ("" if hj["题同"] else f"那本题作《{esc(Y(hj['对题']))}》。") + esc(yj) + "</p>"
                + (('<ul class="ywl">' + "".join(f'<li><p><b>《{esc(bk)}》</b>：{esc(Y(y["本"]))}</p><p><b>《{hj["对书"]}》</b>：{esc(Y(y["对"]))}' + (f'<small>（{esc(y["附"])}）</small>' if y.get("附") else "") + "</p></li>" for y in hj["异"]) + "</ul>") if hj["异"] else "")
                + f'<p><a href="/{P.strip("/") + "/" if P.strip("/") else ""}{hj["对网址"].strip("/")}/" target="_top">去《{hj["对书"]}》看这{UD} ›</a></p></section>')
        deep = BM.ZJ.zy_section(dkey(dn), [Y(s["bd"]) for s in ss] if hant and W.get("姓护字") else sents, zy_, [{"bh": s.get("bh", "")} for s in ss], esc, "读音照今音为准，注家音注与今字典不合的按今音。") if zy_ else ""
        zhu_all = ""
        for s, t in zip(ss, sents):
            if not s.get("注"): continue
            zhu_all += f'<div class="zj1"><h3 lang="zh-Hans">{esc(Y(s["bd"]) if hant else t)}</h3>' + "".join(
                f'<p><span lang="zh-Hant">{esc(Y(z.get("bd") or z["原话"]))}</span> <small class="pgref">（{cz(z.get("出处"))}）</small></p>' for z in s["注"]) + "</div>"
        if zhu_all: deep += f'<section class="sec sec-注"><h2><i>注</i>{esc(W.get("注全", ZM))}</h2>{zhu_all}<p class="note">{esc(W.get("注说明", "注文照底本录出，标点为一孔录所加，有疑处请对照原页。"))}{esc(W.get("读音说明", ""))}</p></section>'
        deep += f'<section class="sec sec-出"><h2><i>出</i>出处</h2>' + "".join(f'<p>{s["id"]}　底本{chuchu(s["出处"])}</p>' for s in ss) + jnote() + "</section>"
        prv = allduan[k - 1][1] if k else None; nxt = allduan[k + 1][1] if k + 1 < len(allduan) else None
        pn = "".join(f'<a class="pncard {cl}" href="{P}{rel_d(x)}"><small>{L.t(lb)}</small><b>{x["id"]}　{esc(ttl(x))}</b></a>' if x else "<span></span>" for x, lb, cl in ((prv, "prev", "prev"), (nxt, "next", "next")))
        side = "".join(f'<li class="{"cur" if x is dn else ""}"><a href="{P}{rel_d(x)}"><em>{x["id"].split(".")[-1]}</em>{esc(ttl(x))}</a></li>' for x in p["段"])
        body = f"""<div class="chhead bk"><div class="wrap">{cover_s}
<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}{slug}/">{bk}</a> › <a href="{P}{rel_p(p)}">{esc(pnm(p))}</a></p>
<h1><span class="no">{bk} {dn["id"]} · {esc(pnm(p))}第 {dno(p, dn)} {UD}{esc(" · " + Y(dn.get("作者") or dn["章句"][len(dn["题"]):]) if shi and (dn.get("作者") or (dn.get("章句") or dn["题"]) != dn["题"]) else "")}</span>{esc(ttl(dn))}</h1>
{kw_tag(kwl, P) if kwl else ""}</div></div>
<main class="wrap chapter">
<article>
{fig}
{yk_html}
{bh_html}
{zp_html}{zy_html}{yw_html}{kw_sec(kwl, KWA, sent_txt={s["id"]: (Y(s["bd"]) if hant else t2s(s["bd"])) for s in ss}, P=P, esc=esc) if kwl else ""}
<div class="chacts">{BM.done_html(L, key)}</div>
{"" if not nxt else f'<a class="nextread" href="{P}{rel_d(nxt)}">接着读下一{UD}：{nxt["id"]}　{esc(ttl(nxt))} ›</a>'}
<div class="deep"><div class="deephead"><h2>{L.t("ch_deep")}</h2><button type="button" class="foldall" data-o="{L.t("ch_open_all")}" data-c="{L.t("ch_close_all")}">{L.t("ch_open_all")}</button></div><p class="note">{L.t("ch_deep_note")}</p>{fold(deep)}</div>
<section class="citeit"><p class="mailp">{L.t("report")} {BM.MAIL}</p></section>
<nav class="pn">{pn}</nav>
</article>
<aside><h3>{esc(pnm(p))}</h3><ol>{side}</ol></aside>
</main><i id="rc" data-c="{key}" hidden></i>"""
        js = BM.FOLD_JS + BM.ZJ.ZJ_JS.replace('<button data-a="img">@IMG@</button>', "").replace("@TABS@", json.dumps([["zhu", ZM]] + ([["kw", "改过"]] if kwl else []), ensure_ascii=False)).replace("@NONE@", W.get("无注", "这一句下面没有注。")).replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + (BM.ZJ.KJ_JS if (zy_ or kj) else "")
        hd = ttl(dn)
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": f"{bk} {dn['id']} {hd}", "inLanguage": L.hreflang, "url": url,
              "author": {"@type": "Organization", "name": "一孔录", "url": BM.DOMAIN}, "about": {"@type": "Book", "name": bk}, "isBasedOn": {"@type": "Book", "name": W.get("依据", bk)}}
        write(rel + "index.html", page(L, f"{hd}｜《{bk}·{pnm(p)}》原文与白话｜一孔录", f"{text_s[:60]}……《{bk}·{t2s(p['篇'])}》第 {dno(p, dn)} {UD}原文、白话{'' if W.get('无见') or (W.get('文') and not yk) else '、一孔之见'}与{ftm(W.get('注说', ZM))}。", rel, body + js, ld, "pg-chapter pg-wj", head_extra=NOIDX, codes=CODES))
        if is_open: urls.append(url)
        if is_open and S_IDX is not None: S_IDX.append({"c": f"{bk} {dn['id']}", "t": tj_ming(hd) if bk == "资治通鉴" else hd, "u": P + rel, "y": text_s, "x": tj_ming(bh) if bk == "资治通鉴" else bh})
    return urls


# ———————————————— 样张：只出一篇，不跑全站 ————————————————
def yangzhang(name, pno, out):
    sys.path.insert(0, HERE)
    import build as BM
    import shutil
    c = dict(cfg()[name]); B = load(name, c)
    yimg = os.environ.get("YZ_IMG")  # 样张：本地半叶图目录，拷进 出目录/_yy/
    if yimg:
        shutil.copytree(yimg, os.path.join(out, "_yy"), dirs_exist_ok=True); c["img"] = "/_yy/"; B["c"] = c
    B["pian"] = [p for p in B["pian"] if p["篇号"] == pno]
    n = 0
    for code, prefix in (("zh-Hans", ""), ("zh-Hant", "zh-hant")):
        L = BM.Lang(code, BM.ZH_UI)
        def write(rel, text, prefix=prefix):
            nonlocal n
            if prefix:  # 样张的繁体：整页 s2twp，底本字形段原样（全站构建由 build.py 的 to_hant 做）
                keep = []
                text = re.sub("(.*?)", lambda m: keep.append(m.group(1)) or f"{len(keep) - 1}", text, flags=re.S)
                text = cc("s2twp")(text)
                text = re.sub("(\\d+)", lambda m: keep[int(m.group(1))], text).replace(HANT_MARK, "")
                text = re.sub(r'(href|src)="/(?!zh-hant/|assets/|_yy/|style\.css)([^"]*)"', r'\1="/zh-hant/\2"', text)
            pth = os.path.join(out, prefix, rel)
            os.makedirs(os.path.dirname(pth), exist_ok=True)
            open(pth, "w", encoding="utf-8").write(text.replace(BM.DATE_TOK, "2026-11-27")); n += 1
        build_book(BM, B, L, write, "/" + L.prefix)
    shutil.copy(os.path.join(HERE, "style.css"), os.path.join(out, "style.css"))
    print(f"样张 {name} 篇 {pno}：{n} 页 → {out}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["zhuyin"]: zhuyin(a[1])
    elif a[:1] == ["yangzhang"]: yangzhang(a[1], a[2], a[3])
    else: print(__doc__)
