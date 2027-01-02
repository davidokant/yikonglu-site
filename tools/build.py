#!/usr/bin/env python3
"""一孔录 yikonglu.com 静态站生成器（多语种）。
输入：读法札记/*.md（只取“片里的读法”，丢“书里可走处”“观众疑问”和待核内容）、
      yuanwen.json（章号→原文）、episodes.json（集名→章号与平台 ID，只列已公开的集）、assets/（横幅、印章）、
      共享盘 数据/网站素材/<期名>/（各期稿：引文取处、读音表；原页 png）、数据/网站勘误.md、
      i18n/<lang>.json（界面与各章译文；缺的章回落到中文并标注）。
语种：zh-Hans（根目录）、zh-Hant（/zh-hant/，OpenCC 自动转台湾用字）、en（/en/）。
用法：python3 tools/build.py <读法札记目录> docs
"""
import json, re, sys, html, os, shutil, datetime, glob, csv, io, contextlib, urllib.parse
import og as OG
import xcx as XCX
import gushi as GS
import renwu as RW
import zhuju as ZJ
import shuyuan as SY
import wenyi as WY  # 11-20 问易试运营
import zjyuanye as ZJY  # 11-16 诸家原页
import zhaji as ZHAJI  # 11-27 一孔札记
import yinyong as YY  # 11-27 引用本页：六本书一处模板
import lunyu_extra as LX  # 11-14 只为《论语》做的：年历、场合用句、课本带读
import lunyu_duyin as DY  # 11-27 《论语》易读错字速查页（数据 lunyu_duyin.json）
import zizhuan as ZZ  # 11-15 一字一页 /zi/
import xingtu as XT  # 11-15《论语》星图：首页招牌、关系图页
import gaoben as GB
import keben as KB  # 11-15 视频逐字稿上章页（十一项之 6）
import timing as TM  # 11-16 书院题名
import guanxi as GX  # 11-14 《论语》智器重建本的关系：章页“这一章连着”、关系图页 /guanxi/

DOMAIN = "https://yikonglu.com"
# 图片另放 davidokant/yikonglu-img（Pages：img.yikonglu.com，11-08 主人定）：原页、分享图、故事图建好后挪到图片仓库，页面里改用绝对地址。
# 回退：YK_IMG= （设空）再建站，图片就留在本站 docs 里。建站要有图片仓库的克隆（默认与本仓库同级 ../yikonglu-img），没有就停，免得图片又进本仓库。
IMG = os.environ.get("YK_IMG", "https://img.yikonglu.com").rstrip("/")
IMG_DIR = os.environ.get("YK_IMG_DIR") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "yikonglu-img")
IMG_SUBS = ("yuanye/", "og/", "gushi/img/")
HERE = os.path.dirname(os.path.abspath(__file__))
PIAN = {"1": ("学而", "xue-er", "学而第一", 16), "2": ("为政", "wei-zheng", "为政第二", 24),
        "3": ("八佾", "ba-yi", "八佾第三", 26), "4": ("里仁", "li-ren", "里仁第四", 26),
        "5": ("公冶长", "gong-ye-chang", "公冶长第五", 27), "6": ("雍也", "yong-ye", "雍也第六", 28),
        "7": ("述而", "shu-er", "述而第七", 37), "8": ("泰伯", "tai-bo", "泰伯第八", 21),
        "9": ("子罕", "zi-han", "子罕第九", 30), "10": ("乡党", "xiang-dang", "乡党第十", 17),
        "11": ("先进", "xian-jin", "先进第十一", 25), "12": ("颜渊", "yan-yuan", "颜渊第十二", 24),
        "13": ("子路", "zi-lu", "子路第十三", 30), "14": ("宪问", "xian-wen", "宪问第十四", 47),
        "15": ("卫灵公", "wei-ling-gong", "卫灵公第十五", 41), "16": ("季氏", "ji-shi", "季氏第十六", 14),
        "17": ("阳货", "yang-huo", "阳货第十七", 26), "18": ("微子", "wei-zi", "微子第十八", 11),
        "19": ("子张", "zi-zhang", "子张第十九", 25), "20": ("尧曰", "yao-yue", "尧曰第二十", 3)}  # 章数按朱注分章（乡党 17 节）
YW_DIR = os.path.join("/mnt/project-files/一孔学-内-自媒体/数据/网站素材", "_原文")  # 全书原文（朱注分章 498 章）、分章对照、异文表
FIELDS = [("常见读法", "f_common", "常"), ("字眼", "f_keys", "注"), ("诸家", "f_others", "说"), ("片里落点", "f_ours", "读")]
SOURCE = "朱熹《论语集注》（《四部备要》本）"
# 语文课本里的《论语》（统编教材；章号＝朱注分章，11-08 逐章对过 _原文 集注分章原文）。台湾高中论孟选读篇目未核准，先不列
KEBEN = [("chu7", "七年级上册《〈论语〉十二章》", "初中第一次读《论语》：学习、修身、志向。", ["1.1", "1.4", "2.4", "2.11", "2.15", "6.9", "6.18", "7.15", "7.21", "9.16", "9.25", "19.6"]),
         ("bixiu", "高中必修下册《子路、曾皙、冉有、公西华侍坐》", "孔子让四个学生各言其志，最后说“吾与点也”。课本按杨伯峻本是《先进》第 26 章，朱注本是第 25 章。", ["11.25"]),
         ("xuanbi", "高中选择性必修上册《〈论语〉十二章》", "从学而、八佾、里仁、雍也、泰伯、子罕、颜渊、卫灵公、阳货九篇选出，讲仁、礼、义与君子。", ["1.14", "3.3", "4.8", "4.16", "4.17", "6.16", "8.7", "9.18", "9.28", "12.1", "15.23", "17.9"])]
TAGLINE = "从《论语》开始 · 对着原页读经典"  # 11-16 与首页定位句统一
# 11-17 主人定现在申请 Google AdSense：审核阶段只放验证用 meta 和 ads.txt，不载广告脚本、不放广告位；过审后再定位置（只页脚、目录页，章节正文不放，关自动广告）
ADSENSE_PUB = "ca-pub-7119069841468291"  # 形如 ca-pub-1234567890123456；空就什么都不加
GAO_DIR = "/mnt/project-files/一孔学-内-自媒体/数据/网站素材"  # 各期稿只在共享盘读取，不进公开仓库
GUSHI_DIR = os.environ.get("YK_GUSHI_DIR") or os.path.join(GAO_DIR, "_故事")  # “故事”栏资料；没有人物表就整栏不出
GUSHI_ON = False
RENWU_DIR = os.environ.get("YK_RENWU_DIR") or os.path.join(GAO_DIR, "_人物")  # 论语真实人物表；没有就整栏不出
RENWU_ON = False
BH_DIR = os.path.join(GAO_DIR, "_白话")  # 白话直译：每行“- 1.1：……”，跟各期稿走
ZB_DIR = os.path.join(GAO_DIR, "_注本")  # 注本索引（皇疏、杨伯峻、钱穆逐章 CSV）
HUANG_WK = "https://commons.wikimedia.org/w/index.php?title=File:WUL-ro12_00916_%E8%AB%96%E8%AA%9E%E9%9B%86%E8%A7%A3%E7%BE%A9%E7%96%8F_{ce}.pdf&page={n}"  # 早稻田大学图书馆藏 1750 年和刻本，册2—5
HUANG_SCAN = "https://commons.wikimedia.org/w/index.php?title=File:SSID-13146346_%E7%9F%A5%E4%B8%8D%E8%B6%B3%E9%BD%8B_%E7%AC%AC7%E9%9B%86_%E8%AB%96%E8%AA%9E%E7%BE%A9%E7%96%8F%E6%95%98_%E5%8D%B71-2.pdf&page={n}"
SUPPORT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "support.json"))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "support.json")) else {}
ANALYTICS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "analytics.json"))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "analytics.json")) else {}
KANWU_DEFAULT = "/mnt/project-files/一孔学-内-自媒体/数据/网站勘误.md"
NEIBU_FILE = "/mnt/project-files/一孔学-内-自媒体/规范/闸/内部词.txt"  # 11-27 全项目一份内部说法表；“换:”行建站时整页替换，检查（check.py、wz_zha Z6）读同一份
NEIBU_HUAN = [tuple(ln.strip()[2:].split("→", 1)) for ln in (open(NEIBU_FILE, encoding="utf-8") if os.path.exists(NEIBU_FILE) else []) if ln.startswith(("换:", "換:")) and "→" in ln]
CUOCI_FILE = "/mnt/project-files/一孔学-内-自媒体/规范/闸/对外措辞换.txt"  # 11-27 主人定：发表看法的主语写“一孔”，指作品加书名号，网站名照写一孔录；数据散在各线程的源文件里，建站时统一换（札记另由札记线程改，不在此换）
CUOCI_HUAN = [tuple(ln.strip()[2:].split("→", 1)) for ln in (open(CUOCI_FILE, encoding="utf-8") if os.path.exists(CUOCI_FILE) else []) if ln.startswith(("换:", "換:")) and "→" in ln]
INTERNAL = re.compile(r"（[^（）]*(只|转述|不上屏|不念|常识|核不到|见注|今读)[^（）]*）")

HANT_FIX = {"余力": "餘力", "余，": "餘，", "余者": "餘者", "托看": "託看", "诗云": "詩云", "子云": "子云", "干禄": "干祿"}  # 护住后手工给的繁体
# 繁体转换后再改的经文与人名（OpenCC 按今语词转错的），左为转出的错形，右为底本字形
HANT_POST = [("中國曆代度量衡", "中國歷代度量衡"), ("通道不篤", "信道不篤"), ("相維闢公", "相維辟公"), ("師也闢", "師也辟"), ("趨而闢之", "趨而辟之"), ("甯戚", "寧戚"),
    ("鬱郁", "郁郁"), ("愛之慾其生", "愛之欲其生"), ("惡之慾其死", "惡之欲其死"), ("門人慾厚葬", "門人欲厚葬"), ("無慾速", "無欲速"),
    ("禮雲禮", "禮云禮"), ("禮云禮雲", "禮云禮云"), ("樂雲樂", "樂云樂"), ("禮雲禮雲", "禮云禮云"), ("樂雲樂雲", "樂云樂云"), ("書雲", "書云"), ("不佔而已", "不占而已"), ("先嚐之", "先嘗之"), ("寢不屍", "寢不尸"),
    ("亞飯幹", "亞飯干"), ("難與併為仁", "難與並為仁"), ("可以托六尺", "可以託六尺"), ("不捨晝夜", "不舍晝夜"), ("舊谷既沒", "舊穀既沒"),
    ("新谷既升", "新穀既升"), ("不至於谷", "不至於穀"), ("邦有道，谷", "邦有道，穀"), ("邦無道，谷", "邦無道，穀"), ("必覆命", "必復命"),
    ("寧媚於灶", "寧媚於竈"), ("媚於灶", "媚於竈"), ("冠不以吊", "冠不以弔"), ("不撤姜食", "不撤薑食"), ("李鬱", "李郁"),
    ("離不了姜", "離不了薑"), (">姜</b>食", ">薑</b>食"), ("姜，通神明", "薑，通神明"), ("謂姜通神明", "謂薑通神明"), ("畢姜碟", "畢薑碟"), ("佔辭", "占辭"), ("玩其佔", "玩其占"),
    # 12-26 总库查出的四书原文转错（辟、欲、幸、个，底本如此），连同周易、道德经里同类的几处
    ("“闢”是開墾", "“辟”是開墾"), ("“闢”讀作譬", "“辟”讀作譬"), ("君闢土地", "君辟土地"), ("“闢土地”", "“辟土地”"), ("賢者闢", "賢者辟"), ("其次闢", "其次辟"), ("便闢", "便辟"), ("從闢", "從辟"), ("而闢焉", "而辟焉"), ("闢則為天下", "辟則為天下"), ("知闢也", "知辟也"), ("闢如", "辟如"),
    ("之慾其死", "之欲其死"), ("之慾明明德", "之欲明明德"), ("之慾孝其親", "之欲孝其親"), ("善人慾仁", "善人欲仁"), ("愛慾其周", "愛欲其周"), ("書之慾其不忘", "書之欲其不忘"),
    ("以徼倖", "以徼幸"), ("一個臣，", "一个臣，"), ("“若有一個臣", "“若有一个臣"), ("儉德闢難", "儉德辟難"), ("以闢小人", "以辟小人"), ("以闢咎", "以辟咎"), ("立闢以攻末", "立辟以攻末")]  # 12-26 论语 10.8、13.22
_SISHU_HANT = re.compile(r'rel="canonical" href="[^"]*/zh-hant/(?:lunyu|daxue|zhongyong)/')
_BI_RE = re.compile(r"(?<![開地精翕])闢(?![佛謠])")
def hant_bi(t):
    """12-26：论语、大学、中庸繁体页里的“辟”都是避、僻、譬、便辟、辟公，一律回“辟”；开闢、地闢、“辭而闢之”“聞而闢之”（批驳）留着。"""
    if "闢" not in t or not _SISHU_HANT.search(t): return t
    for k in ("辭而闢之", "聞而闢之"): t = t.replace(k, k.replace("闢", "\ue014"))
    return _BI_RE.sub("辟", t).replace("\ue014", "闢")
HANT_PROTECT = ["范祖禹", "范氏", "游酢", "游氏", "坐如尸", "尸", "咸", "丑", "干禄", "云：", "云，", "子云", "诗云", "余力", "余，", "余者", "托看"]
_HANT_CC = []
# 11-17 主人同意：已发视频有内容错，在章页视频下公开一行勘误（只中文页；全部勘误仍记在 数据/网站勘误.md、勘误页）
VID_KW = {
 "13.18": "勘误：本片 11:44 说刑诉法这条“根就在这一章”，说过头了。立法说明给的理由是维系家庭关系，并没有说出自《论语》；把它看作“父子相隐”的回响，是部分学者的看法。",  # 12-13 全站审查：12-12 勘误已入 网站勘误.md，章页漏了；句子照外参编导线程勘误稿（主人 12-12 发布线程亲打）
 "9.5": "勘误：本片 4:55 起“言天若欲丧此文……言必不能违天害己也”一段，仍是朱熹《论语集注》所引马融（马氏）的话，不是朱熹自己说的；见《四部备要》本第 119 页“马氏曰”。",
}
def vid_kw(L, c):
    t = VID_KW.get(c)
    if not t or not L.code.startswith("zh"): return ""
    return f'<p class="vkw">{esc(hant_plain(t) if L.code == "zh-Hant" else t)}</p>'
# 11-21 生僻字（CT-049，主人点卡“现在就改”）：繁转简生成的扩展区规范简化字，很多电脑字体里没有，显示成方框；统一换回常用写法（多是繁体字形）。
RARE_FIX = str.maketrans({"𫐐": "輗", "𫐄": "軏", "𬳶": "駉", "𫔶": "闑", "𬶍": "鮀", "𦰏": "蓧", "𫄨": "絺", "𦈎": "繟", "𫍙": "訑", "𫖹": "顣", "𫗞": "饘", "𫗦": "餔", "𫛞": "鴃"})
# 照录的古写异体保留原字，正文里括注通行字（脚本数据不动）
RARE_NOTE = {"𤣥": ("玄", "玄"), "𢎞": ("弘", "弘"), "𦔻": ("圣", "聖"), "𢿋": ("数", "數")}
_RARE_RE = re.compile("(" + "|".join(RARE_NOTE) + ")(?!（)")
def rare_fix(text, hant=False):
    text = text.translate(RARE_FIX)
    if not any(k in text for k in RARE_NOTE): return text
    parts = re.split(r"(<script\b.*?</script>|<[^>]*>)", text, flags=re.S)
    return "".join(x if (i % 2) else _RARE_RE.sub(lambda m: f"{m.group(1)}（{RARE_NOTE[m.group(1)][1 if hant else 0]}）", x) for i, x in enumerate(parts))
def hant_plain(text):  # 经文转繁（与繁体站同一套护字与改字），给分享卡用：卡上经文一律繁体（11-14 主人）
    if not text: return text
    if not _HANT_CC: _HANT_CC.append(__import__("opencc").OpenCC("s2twp"))
    for i, w in enumerate(HANT_PROTECT): text = text.replace(w, f"\ue000{i}\ue001")
    t = _HANT_CC[0].convert(text)
    for i, w in enumerate(HANT_PROTECT): t = t.replace(f"\ue000{i}\ue001", HANT_FIX.get(w, w))
    for a_, b_ in HANT_POST: t = t.replace(a_, b_)
    return t
_HS_RE = [re.compile(r'(<blockquote lang="zh-Hans"[^>]*>)(.*?)(</blockquote>)', re.S), re.compile(r'(<p class="zy" lang="zh-Hans"[^>]*>)(.*?)(</p>)', re.S)]
def hant_scripture(html):  # 外文页上的经文原句用繁体（11-14 主人选“分享卡全用繁体，外文页也改”）：只改原文块（章页原文、首页引句、人物卡经文），白话（span.yi）和注不动
    def _blk(m):
        head = m.group(1).replace('lang="zh-Hans"', 'lang="zh-Hant"')
        head = re.sub(r'data-reads="([^"]*)"', lambda a: 'data-reads="' + hant_plain(a.group(1)) + '"', head)
        out, skip = [], 0
        for x in re.split(r"(<[^>]+>)", m.group(2)):
            if x.startswith("<"):
                if skip: skip += 1 if (x.startswith("<span") and not x.endswith("/>")) else -1 if x == "</span>" else 0
                elif x.startswith('<span class="yi"'): skip = 1
                out.append(x)
            else: out.append(x if skip else hant_plain(x))
        return head + "".join(out) + m.group(3)
    for R in _HS_RE: html = R.sub(_blk, html)
    return html
LANGS = {  # code: (路径前缀, 自称, hreflang)
    "zh-Hans": ("", "简体中文", "zh-Hans"),
    "zh-Hant": ("zh-hant/", "繁體中文", "zh-Hant"),
    "en": ("en/", "English", "en"),
    "ja": ("ja/", "日本語", "ja"),
    "ko": ("ko/", "한국어", "ko"),
    "fr": ("fr/", "Français", "fr"),
    "es": ("es/", "Español", "es"),
    "de": ("de/", "Deutsch", "de"),
    "vi": ("vi/", "Tiếng Việt", "vi"),
    "id": ("id/", "Bahasa Indonesia", "id"),
    "ru": ("ru/", "Русский", "ru"),
}
for _k in [k for k in LANGS if not k.startswith("zh")]:  # 译文文件还没有的语种先不出页、不进互指
    if not os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", _k + ".json")): del LANGS[_k]

ZH_UI = {
 "tagline": TAGLINE, "nav_books": "书架", "nav_search": "检索", "nav_errata": "勘误", "nav_about": "关于",
 "motto": "一孔录讲过的每一句，都能在这里核。",
 "intro": "原文、底本页码、注家原话、读音、我们的读法、公开勘误，按书按章排好。视频在各平台看，核对来这里。",
 "search_ph": "搜原文、注家原话，如：鸟数飞", "btn_books": "按书目找", "btn_errata": "看勘误",
 "p1t": "底本可查", "p1": "原文和注都据各家底本原页，每条引文标出底本页，原页图可放大看。",
 "p2t": "注家原话", "p2": "引到谁就写谁，朱熹、程子、谢氏分开标；转述和原话分开，核不到出处的不放。",
 "p3t": "勘误公开", "p3": "讲错的地方改了就记：哪集哪句、原来怎么说、改成什么、依据是什么。",
 "books": "书架", "recent": "最近收录", "lunyu": "论语", "lunyu_sub": "二十篇 · 持续更新",
 "by_chapter": f"按篇按章排。底本：{SOURCE}。",
 "book_lead": "每章有原文、注里的关键字、诸家说法和一孔的读法，附视频。", "covered": "{total} 章",
 "f_common": "常见的理解", "f_keys": "注里的关键字", "f_others": "诸家怎么说", "f_ours": "一孔录这样读",
 "cites": "本章引文逐条核对", "cites_note": "视频里引到的每一句注：原话、出自谁、在底本哪一页。标“转述”的是我们概括的意思，不是原话。",
 "th_quote": "引文原话", "th_src": "出自", "th_page": "底本页", "para": "转述", "pg": "原页 {n}", "other_ed": "另本",
 "reads": "读音", "th_zi": "字", "th_pos": "位置", "th_du": "读", "shots": "底本原页",
 "kw": "本章勘误", "kw_note": "", "cite": "引用本页", "copy": "复制", "copied": "已复制",
 "checked": "本页最后核对：{d}。改动记在", "errata_page": "勘误页",
 "video": "看这一章的视频", "wj_vid": "这一章的视频正在制作，上线后就放在这里。先关注一孔录，出片第一时间看到：", "ddj_lead": "王弼本八十一章：道经第 1—37 章，德经第 38—81 章。每章原文、白话、注与底本原页。", "bk_prog_wj": "原文全 · 讲读视频陆续更新", "wj_pane": "原页", "video_in": "这一章在一孔录《{ep}》里讲：", "cn_note": "（大陆请点哔哩哔哩）",
 "prev": "上一章", "next": "下一章", "chapter_no": "{book} · 第 {n} 章", "book_no": "《论语》第 {n} 篇 · {total} 章",
 "source_line": f"原文与注据{SOURCE}", "rendering": "",
 "errata_title": "公开勘误", "errata_sub": "原文·引文·出处·读音·读法",
 "errata_p1": "一孔录讲错或说满的地方，改了就记在这里，按时间倒排，旧记录不删。画面上的小问题不记，只记内容。",
 "errata_p2": "发现错误，请写邮件到下面这个邮箱，写明哪集哪句、依据是什么，再写上你想署的网名。核实后记入此页，勘误者一栏署你的网名。也可以在任一平台「一孔录」视频下留言。", "mail_note": "邮箱做成了图片防垃圾邮件，请手动输入。", "report": "本章有错？写信告诉我们，核实后署你的网名记入勘误：", "errata_empty": "目前没有勘误。",
 "search_title": "检索", "search_sub": "原文 · 注家原话 · 读法", "search_ph2": "输入几个字，如：鸟数飞、主一无适、孝弟",
 "search_n": "找到 {n} 章", "search_none": "没有找到。未讲各章只收原文和白话。",
 "about_def": "一孔录（Yikonglu）是一个逐字逐章讲读中国经典原文的中文项目，2026 年起以视频、播客和本网站逐章讲读《论语》；原文与注据朱熹《论语集注》（《四部备要》本），每条引文标出底本页码，原页可查；一孔自己的读法称“一孔之见”。独立编纂，无机构或基金资助。", "about_title": "关于一孔录", "about_p": "一孔录是一个逐字逐章读中国经典原文的频道，用讲书动画和几位固定的人物，把一句原文落到具体的人和处境上。默认你没读过原书，也不用看过前几期。",
 "about_h1": "这个网站做什么", "about_site": "平台上的视频面向大众，这里面向想核对的人：一孔录讲过的每一句，原文、底本页码、注家原话、读音、我们的读法，都能在这里查到，讲错的地方在<a href=\"kanwu.html\">勘误页</a>公开记录。",
 "about_h2": "我们的承诺", "about_c1": "原文和注家的话都据各家底本原页，页面写明底本。", "about_c2": "先讲注家怎么说，再讲我们怎么读；我们自己的看法明说是一孔的读法，不冒充古人。", "about_c3": "核不到出处的话不放。发现错误请告诉我们，勘误公开。",
 "about_h3": "在哪里看", "about_where": "YouTube、哔哩哔哩、视频号「一孔录」，播客「一孔录」（Spotify、Apple 播客、小宇宙、喜马拉雅），公众号「一孔录」。",
 "follow_h": "关注一孔录", "follow_wx": "关注公众号「一孔录」。发现错处、想看哪本书，都可以留言告诉我们。", "follow_yt": "在 YouTube 订阅", "foot_src": "引文据各家底本原页，各页注明底本。发现错误请告诉我们，勘误公开。", "foot_where": "YouTube · 哔哩哔哩 · 视频号 · 公众号 · 播客：搜「一孔录」",
 "lang_bar": "", "lang_go": "", "lang_close": "", "translated_note": "",
 "cite_fmt": "一孔录《论语·{book}》{c}“{title}”，{url}，{d} 版。",
 "hant_note": "繁體頁面由簡體自動轉換，用字按台灣習慣；原文以底本原頁為準。",
}

# 11-03 第一批新增界面字（各语种；缺的回落简体）
EXTRA_UI = {
 "zh-Hans": {"db_k_cj": "《论语》智器重建本", "db_k_cj_who": "想把整部《论语》连起来读的人：这一章连着哪几章，同一个问题孔子怎样答不同的人。", "db_k_cj_how": "《论语》智器重建本：498 章、931 条关系、条条对得上原页。手机上看，点章号就跳过去；也可以打印。", "db_cj": "《论语》智器重建本", "db_cj_meta": "498 章 · 293 页 · 约 10 MB", "db_link": "读本", "db_title": "读本", "db_k_adult": "成人逐字读本", "db_k_adult_who": "想自己读懂原文的成年人，从头读或者查某一章都行。", "db_k_adult_how": "每篇一本，原文、读音、朱注读法、白话、一孔之见、注家原页都在里面。可以配着视频一章一章读，也可以打印出来，一天读一章。", "db_k_kids": "亲子讲读本", "db_k_kids_who": "十岁以前孩子的家长，主要是父亲。", "db_k_kids_how": "每周一讲，一年读完。父亲每周讲一堂，三十到四十分钟：讲典故、讲道理、答孩子的问题；平日跟读交给孩子自己，或家人陪读。每讲附孩子填的学习单和生字栏。", "db_szj": "《三字经》父亲讲义", "db_szj_meta": "六卷三十九讲 · 138 页 · 约 12 MB · 另有《原页本》104 页", "db_who": "给谁：", "db_how": "怎么用：", "db_xueer_full": "《论语》学而篇", "db_sub": "PDF 版，能在手机上看，也能打印", "db_p": "《论语》年历在这里直接下载：一天一课，一年读完一部《论语》。其余读本，包括《论语》智器重建本（另有英文、日文版）和亲子讲读本，都收在一孔录原页书房（知识星球）。每种都写明给谁用、怎么用。", "db_xueer": "学而篇", "db_meta": "十六章 · 60 页 · 约 6 MB", "db_hans": "简体版", "db_hant": "繁體版", "db_note": "发现错处请告诉我们，勘误公开，署你的网名。", "db_wx": "国内读者也可以在公众号「一孔录」回复“读本”领取链接。", "zt_sub": "按一个字、一个概念读各书", "zt_p": "每个专题按书分段，列出原文里说到它的各章：已讲的章带一孔的读法，没讲的标“未讲”，只放原文。", "zt_all": "《{b}》全部章节", "zt_routes": "跟着一个人读", "zt_routes_p": "跟着一孔录原创角色，按一个问题读：每条路线串起几章，导语是角色说的，读法以章节页为准。", "zt_nb": "{n} 本书 · {m} 章", "zt_n": "已收 {n} 章", "gzi": "子部", "gxiao": "小说", "bk_jiayu": "孔子家语", "bk_sub_jiayu": "王肃注 · 十卷", "bk_neijing": "黄帝内经", "bk_sub_neijing": "素问、灵枢各八十一篇", "bk_shanhaijing": "山海经", "bk_sub_shanhaijing": "郭璞传 · 十八卷", "bk_sanyan": "三言二拍", "bk_sub_sanyan": "喻世明言等五书", "bk_sanguo": "三国演义", "bk_sub_sanguo": "毛本 · 一百二十回", "bk_shuihu": "水浒传", "bk_sub_shuihu": "容与堂本 · 一百回", "bk_xiyouji": "西游记", "bk_sub_xiyouji": "世德堂本 · 一百回", "bk_jinpingmei": "金瓶梅", "bk_sub_jinpingmei": "词话本 · 一百回", "bk_dongzhou": "东周列国志", "bk_sub_dongzhou": "一百八回", "bk_liaozhai": "聊斋志异", "bk_sub_liaozhai": "青柯亭本 · 十六卷", "bk_rulin": "儒林外史", "bk_sub_rulin": "卧闲草堂本 · 五十六回", "bk_honglou": "红楼梦", "bk_sub_honglou": "程甲本 · 一百二十回", "gshiwen": "诗文", "bk_chuci": "楚辞", "bk_sub_chuci": "朱熹集注 · 八卷", "bk_tangshi": "唐诗三百首", "bk_sub_tangshi": "蘅塘退士编", "bk_baijiaxing": "百家姓", "bk_sub_baijiaxing": "王相注", "bk_guwen": "古文观止", "bk_sub_guwen": "吴楚材、吴调侯编 · 十二卷", "bk_xixiang": "西厢记", "bk_sub_xixiang": "王实甫 · 金圣叹第六才子书", "bk_qianjiashi": "千家诗", "bk_sub_qianjiashi": "谢枋得、王相选", "bk_qianziwen": "千字文", "bk_sub_qianziwen": "一千字", "bk_dizigui": "弟子规", "bk_sub_dizigui": "三百六十句", "gmeng": "蒙学", "bk_sanzijing": "三字经", "bk_sub_sanzijing": "三字一句", "gshi": "史部", "gbing": "兵家", "bk_tanjing": "六祖坛经", "bk_shiji": "史记", "bk_zizhi": "资治通鉴", "bk_sunzi": "孙子兵法", "bk_sub_tanjing": "十品", "bk_liezi": "列子", "bk_sub_liezi": "八篇", "bk_huainanzi": "淮南子", "bk_sub_huainanzi": "二十一篇", "bk_yinfujing": "黄帝阴符经", "bk_sub_yinfujing": "三四百字", "bk_qingjingjing": "清静经", "bk_sub_qingjingjing": "约四百字", "bk_baopuzi": "抱朴子", "bk_sub_baopuzi": "内篇二十卷", "bk_ganyingpian": "太上感应篇", "bk_sub_ganyingpian": "约一千二百字", "bk_jingang": "金刚经", "bk_sub_jingang": "三十二分", "bk_sishierzhang": "四十二章经", "bk_sub_sishierzhang": "四十二章", "bk_baiyu": "百喻经", "bk_sub_baiyu": "九十八喻", "bk_weimojie": "维摩诘经", "bk_sub_weimojie": "十四品", "bk_fahua": "法华经", "bk_sub_fahua": "二十八品", "bk_amituo": "阿弥陀经", "bk_sub_amituo": "一卷", "bk_dizang": "地藏经", "bk_sub_dizang": "十三品", "bk_lengyan": "楞严经", "bk_sub_lengyan": "十卷", "bk_guoyu": "国语", "bk_sub_guoyu": "二十一卷", "bk_zhanguoce": "战国策", "bk_sub_zhanguoce": "三十三篇", "bk_hanshu": "汉书", "bk_sub_hanshu": "一百篇", "bk_houhanshu": "后汉书", "bk_sub_houhanshu": "一百二十卷", "bk_sanguozhi": "三国志", "bk_sub_sanguozhi": "六十五卷", "bk_zhenguan": "贞观政要", "bk_sub_zhenguan": "十卷", "bk_xunzi": "荀子", "bk_sub_xunzi": "三十二篇 · 韩非、李斯之师", "bk_jinsilu": "近思录", "bk_sub_jinsilu": "十四卷", "bk_hanfeizi": "韩非子", "bk_sub_hanfeizi": "五十五篇", "bk_mozi": "墨子", "bk_sub_mozi": "五十三篇", "bk_lvshi": "吕氏春秋", "bk_sub_lvshi": "二十六卷", "bk_yanshi": "颜氏家训", "bk_sub_yanshi": "二十篇", "bk_shishuo": "世说新语", "bk_sub_shishuo": "三十六门", "bk_caigentan": "菜根谭", "bk_sub_caigentan": "三百多则", "bk_sub_shiji": "一百三十卷", "bk_sub_zizhi": "二百九十四卷", "bk_sub_sunzi": "十三篇", "g13": "儒家", "gdao": "道家", "gfo": "佛典", "bk_sub_daxue": "朱子章句 · 经一传十", "bk_sub_zhongyong": "朱子章句 · 三十三章", "grp_main": "主线", "grp_13": "儒家", "grp_13_p": "《周易》《论语》《孟子》见上。", "bk_shijing": "诗经", "bk_shangshu": "尚书", "bk_zhouli": "周礼", "bk_yili": "仪礼", "bk_liji": "礼记", "bk_zuozhuan": "春秋左传", "bk_gongyang": "春秋公羊传", "bk_guliang": "春秋谷梁传", "bk_xiaojing": "孝经", "bk_erya": "尔雅", "bk_sub_shijing": "三百〇五篇", "bk_sub_shangshu": "五十八篇", "bk_sub_zhouli": "六官", "bk_sub_yili": "十七篇", "bk_sub_liji": "四十九篇", "bk_sub_zuozhuan": "编年二百五十五年", "bk_sub_gongyang": "春秋三传之一", "bk_sub_guliang": "春秋三传之一", "bk_sub_xiaojing": "十八章", "bk_sub_erya": "十九篇", "shumu_title": "书架", "shumu_sub": "从《论语》开始 · 对着原页读经典", "shumu_p": "一本一本读，逐字读原文。", "soon": "筹备中", "soon_line": "《道德经》等 {n} 部筹备中 · 完整书目 ›", "bk_prog": "已讲 {done} / {total} 章", "bk_lunyu": "论语", "bk_daodejing": "道德经", "bk_xinjing": "心经", "bk_zhouyi": "周易", "bk_zhuangzi": "庄子", "bk_mengzi": "孟子", "bk_chuanxilu": "传习录", "bk_daxue": "大学", "bk_zhongyong": "中庸", "bk_sub_lunyu": "二十篇 · 朱熹集注本", "bk_sub_daodejing": "八十一章", "bk_sub_xinjing": "二百六十字", "bk_sub_zhouyi": "六十四卦与易传", "bk_sub_zhuangzi": "内七篇与名篇", "bk_sub_mengzi": "七篇十四卷", "bk_sub_chuanxilu": "王阳明语录", "off_t": "离线", "off_h": "现在没有网络", "off_p": "看过的页面已经存在这台设备上，离线也能打开。下面是存着的章节；有网后自动更新。", "off_none": "还没有存下的章节。联网时打开几章，下次离线就能看。", "off_home": "回首页", "zb_huang_meta2": "梁 · 1750 年日本和刻本 · 卷{j}", "zb_scan2": "和刻本扫描 第 {ce} 册第 {n} 页", "wj": "未讲", "wj_tag": "未讲", "wj_lead": "这一章的视频还在制作。网站先放原文、原页、白话和注，视频上线后补全讲解。", "wj_bh_note": "白话为初稿，按朱注直译；开讲时再核。", "wj_src": "原文据{src}，底本第 {n} 页。", "wj_yang": "杨伯峻《论语译注》分章作 {y}。", "yiwen": "异文", "yiwen_note": "底本与通行本用字不同处，原文照底本。", "th_di": "底本", "th_tong": "通行本", "th_shuo": "说明", "toc_wj": "未讲", "wj_title": "{head}｜原文与白话｜论语·{book} {c}｜一孔录", "foot_org": "一孔录 · 独立编纂，无机构或基金资助", "nav_topics": "专题", "nav_more": "更多", "grp_read": "读", "grp_check": "核", "grp_use": "用", "tools_h": "查与用", "t_zt": "按仁、孝、礼等十个字读全书", "t_zi": "配音照读的每个字音", "t_bb": "每家注本用的哪个本子", "t_dt": "按篇下载，CC BY 4.0", "zc_usdt": "加密货币（USDT）", "zc_usdt_net": "网络：{n}。只能用这个网络转 USDT，转错网络或别的币会丢失，无法找回。", "zc_link": "支持一孔录", "zc_title": "支持一孔录", "zc_sub": "内容全部免费，自愿赞助", "zc_p": "一孔录的原文、注、读法、勘误和开放数据永远免费，不会因为赞助多少而锁住任何一页。如果这里帮到了你，可以请我们喝杯茶，钱用在底本、扫描和配音上。", "zc_kofi": "海外读者：在 Ko-fi 赞助", "zc_wx": "国内读者：在公众号「一孔录」任一篇原创文章末尾点“赞赏”。", "zc_soon": "海外赞助页即将开通。", "cp_entry": "复制此条", "cp_link": "复制此条链接", "bb_link": "版本说明", "hj_h": "本句互见", "hj_zb": "本章各家注", "hj_cites": "引文逐条核对", "hj_video": "视频里讲本章：{t} 起", "hj_book": "本书互见", "hj_other": "他书出处", "hj_note": "注", "bb_title": "版本与许可", "bb_sub": "每家注本用的哪个本子、页码怎么算、能不能转用", "bb_p": "一孔录引到的每一家注，都在这里说明底本、影像来源、页码算法和许可。章节页每条注旁的“版本说明”链到这里。", "bb_base": "底本", "bb_img": "影像来源", "bb_page": "页码", "bb_lic": "许可", "bb_use": "本站怎么用", "zt_title": "专题", "zt_link": "专题", "zt_none": "已讲章节里还没有。", "dt_title": "开放数据", "dt_sub": "按篇下载原文、白话与引文出处", "dt_p": "本站数据按篇出 JSON 和 CSV，随网站每周更新。原文与古注是公版，照公版使用；一孔录写的白话、一孔之见、引文出处表等文字，按 CC BY 4.0 许可：可以转载、改编，也可以商用，只须署名“一孔录 yikonglu.com”并附原页链接。数据包里暂时只有核对用的内容；现代注本（杨伯峻、钱穆）的引文不在许可内。", "dt_file": "文件", "dt_rows": "章数", "dt_lic": "许可：CC BY 4.0（公版部分照公版）", "dt_link": "开放数据", "feed": "订阅更新（RSS）", "zi_title": "读音索引", "zi_sub": "各章配音照读的字音", "zi_p": "一孔录配音时照这里的读音读。点章号看那一章。", "th_ch": "章", "zi_link": "读音索引", "ju_reads": "本句读音：", "kw_stats": "已记 {n} 处勘误（{cats}），其中读者指出 {m} 处。", "thanks_h": "致谢", "thanks_p": "以下读者指出过一孔录的错误，按首次来信先后排：", "thanks_none": "还没有读者来信勘误。第一位指出错误的读者，网名会记在这里。", "baihua": "白话", "baihua_note": "按一孔的读法直译，和视频一致；别家读法见下。", "ju_copy": "复制本句", "ju_link": "复制本句链接", "ju_tip": "点原文任一句，看白话和注，也可复制。",
   "zb_h": "各家注本", "zb_note": "本站底本是朱熹《论语集注》，见上文。这里并列别家：古注录疏文第一句，附原刻本扫描页；现代注本只短引一句译文，作通行读法对照。“与朱注异同”是一孔录写的说明，不是注本原文。",
   "zb_huang": "皇侃《论语义疏》", "zb_huang_meta": "梁 · 知不足斋丛书本 · 卷{j}", "zb_scan": "原刻本扫描第 {n} 页",
   "zb_yang": "杨伯峻《论语译注》", "zb_yang_meta": "中华书局 · 现代通行本，短引", "zb_qian": "钱穆《论语新解》", "zb_qian_meta": "现代通行本，短引",
   "zb_diff": "与朱注异同", "th_zb": "注本", "th_key": "关键处", "th_kind": "异同", "th_say": "说明",
   "th_sure": "把握", "s_ding": "定", "s_wen": "较稳", "s_yi": "存疑", "k_same": "同解", "k_diff": "异读", "k_add": "补充", "k_shade": "轻重不同", "k_word": "字义不同",
   "nf_h": "这一页不在了", "nf_p": "链接可能拼错，或这一页改过地址。可以搜原文，或按书目找。"},
 "en": {"about_def": "Yikonglu (一孔录) is a Chinese-language project that reads the Chinese classics word by word and chapter by chapter. Since 2026 it has been working through the Analects in videos, podcasts and this website; the text and commentary follow Zhu Xi's Collected Commentaries on the Analects (Sibu Beiyao edition), with every citation keyed to a page of the base edition. Its own reading is labelled “一孔之见” (Yikonglu's reading). Independently compiled, with no institutional or foundation funding.", "db_k_cj": "The Analects, Rebuilt with AI", "db_k_cj_who": "Readers who want the whole Analects as one connected book: which chapters link to which, and how Confucius answered the same question for different people.", "db_k_cj_how": "498 chapters · 931 connections between chapters, people, books and occasions, each checked against the page · CC BY 4.0. Chapter numbers are clickable; it also prints.", "db_cj": "The Analects, Rebuilt with AI", "db_cj_meta": "498 chapters · 345 pages · about 9 MB · English (Chinese editions too)", "db_link": "Readers (PDF)", "db_title": "Readers", "db_k_adult": "Word-by-word readers (adults)", "db_k_adult_who": "Adults who want to read the original text themselves.", "db_k_adult_how": "One PDF per book: original, pronunciations, Zhu Xi\u2019s reading, plain Chinese, our notes and facsimile pages. Read along with the videos, or print it and read a chapter a day.", "db_k_kids": "Parent-and-child readers", "db_k_kids_who": "Parents of children under ten, especially fathers.", "db_k_kids_how": "One lesson a week for a year: a 30–40 minute talk with stories, reasons and the child\u2019s questions; daily recitation with the child. Each lesson has a worksheet with new characters.", "db_szj": "Three-Character Classic · a father\u2019s handbook", "db_szj_meta": "6 parts, 39 lessons · A4 · Chinese", "db_who": "For: ", "db_how": "How to use: ", "db_xueer_full": "Analects · Xue Er", "db_sub": "PDFs, readable on a phone and printable", "db_p": "The Analects, Rebuilt with AI connects all 498 chapters into one book, in English, Japanese and Chinese. It and our other readers are now in our members' library on Zhishi Xingqiu (Chinese). Each says who it is for and how to use it.", "db_xueer": "Book 1 · Xue Er", "db_meta": "16 chapters · 60 pages · about 6 MB", "db_hans": "Simplified Chinese", "db_hant": "Traditional Chinese", "db_note": "Some readers are in Chinese only. If you find a mistake, please tell us; corrections are public and credited.", "db_wx": "", "zt_sub": "Read across the books by one word or idea", "zt_p": "Each topic is divided by book and lists the chapters whose original text mentions it: chapters we have covered include our reading; others show the original only.", "zt_all": "All chapters of {b}", "zt_routes": "Routes", "zt_routes_p": "Follow one of our characters through one question.", "zt_nb": "{n} books · {m} chapters", "gzi": "Masters (zibu)", "gxiao": "Classic novels", "bk_jiayu": "School Sayings of Confucius", "bk_sub_jiayu": "Wang Su’s commentary · 10 juan", "bk_neijing": "Inner Classic of the Yellow Emperor", "bk_sub_neijing": "Suwen and Lingshu, 81 essays each", "bk_shanhaijing": "Classic of Mountains and Seas", "bk_sub_shanhaijing": "Guo Pu’s commentary · 18 juan", "bk_sanyan": "Three Words and Two Slaps", "bk_sub_sanyan": "five story collections", "bk_sanguo": "Romance of the Three Kingdoms", "bk_sub_sanguo": "Mao edition · 120 chapters", "bk_shuihu": "Water Margin", "bk_sub_shuihu": "Rongyutang edition · 100 chapters", "bk_xiyouji": "Journey to the West", "bk_sub_xiyouji": "Shidetang edition · 100 chapters", "bk_jinpingmei": "The Plum in the Golden Vase", "bk_sub_jinpingmei": "Cihua edition · 100 chapters", "bk_dongzhou": "Chronicles of the Eastern Zhou Kingdoms", "bk_sub_dongzhou": "108 chapters", "bk_liaozhai": "Strange Tales from a Chinese Studio", "bk_sub_liaozhai": "Qingketing edition · 16 juan", "bk_rulin": "The Scholars", "bk_sub_rulin": "Woxian Caotang edition · 56 chapters", "bk_honglou": "Dream of the Red Chamber", "bk_sub_honglou": "Chengjia edition · 120 chapters", "gshiwen": "Poetry and prose", "bk_chuci": "Songs of Chu", "bk_sub_chuci": "Zhu Xi’s commentary · 8 juan", "bk_tangshi": "Three Hundred Tang Poems", "bk_sub_tangshi": "compiled by Hengtang Tuishi", "bk_baijiaxing": "Hundred Family Surnames", "bk_sub_baijiaxing": "with Wang Xiang’s notes", "bk_guwen": "The Finest of Ancient Prose", "bk_sub_guwen": "compiled by Wu Chucai and Wu Diaohou · 12 juan", "bk_xixiang": "Romance of the Western Chamber", "bk_sub_xixiang": "Wang Shifu · Jin Shengtan’s Sixth Book of Genius", "bk_qianjiashi": "Poems by a Thousand Poets", "bk_sub_qianjiashi": "selected by Xie Fangde and Wang Xiang", "bk_qianziwen": "Thousand Character Classic", "bk_sub_qianziwen": "1,000 characters", "bk_dizigui": "Standards for Students", "bk_sub_dizigui": "360 lines", "gmeng": "Primers", "bk_sanzijing": "Three-Character Classic", "bk_sub_sanzijing": "Three characters a line", "gshi": "Histories", "gbing": "Military", "bk_tanjing": "Platform Sutra", "bk_shiji": "Records of the Grand Historian", "bk_zizhi": "Zizhi Tongjian", "bk_sunzi": "The Art of War", "bk_sub_tanjing": "10 chapters", "bk_liezi": "Liezi", "bk_sub_liezi": "8 books", "bk_huainanzi": "Huainanzi", "bk_sub_huainanzi": "21 chapters", "bk_yinfujing": "Yinfu Jing", "bk_sub_yinfujing": "about 400 characters", "bk_qingjingjing": "Qingjing Jing", "bk_sub_qingjingjing": "about 400 characters", "bk_baopuzi": "Baopuzi", "bk_sub_baopuzi": "Inner Chapters, 20 scrolls", "bk_ganyingpian": "Treatise on Response and Retribution", "bk_sub_ganyingpian": "about 1,200 characters", "bk_jingang": "Diamond Sutra", "bk_sub_jingang": "32 sections", "bk_sishierzhang": "Sutra in Forty-two Sections", "bk_sub_sishierzhang": "42 sections", "bk_baiyu": "Sutra of a Hundred Parables", "bk_sub_baiyu": "98 parables", "bk_weimojie": "Vimalakirti Sutra", "bk_sub_weimojie": "14 chapters", "bk_fahua": "Lotus Sutra", "bk_sub_fahua": "28 chapters", "bk_amituo": "Amitabha Sutra", "bk_sub_amituo": "1 scroll", "bk_dizang": "Ksitigarbha Sutra", "bk_sub_dizang": "13 chapters", "bk_lengyan": "Shurangama Sutra", "bk_sub_lengyan": "10 scrolls", "bk_guoyu": "Discourses of the States", "bk_sub_guoyu": "21 scrolls", "bk_zhanguoce": "Strategies of the Warring States", "bk_sub_zhanguoce": "33 books", "bk_hanshu": "Book of Han", "bk_sub_hanshu": "100 chapters", "bk_houhanshu": "Book of the Later Han", "bk_sub_houhanshu": "120 scrolls", "bk_sanguozhi": "Records of the Three Kingdoms", "bk_sub_sanguozhi": "65 scrolls", "bk_zhenguan": "Essentials of Governance of the Zhenguan Era", "bk_sub_zhenguan": "10 scrolls", "bk_xunzi": "Xunzi", "bk_sub_xunzi": "32 chapters · teacher of Han Fei and Li Si", "bk_jinsilu": "Reflections on Things at Hand", "bk_sub_jinsilu": "14 scrolls", "bk_hanfeizi": "Han Feizi", "bk_sub_hanfeizi": "55 chapters", "bk_mozi": "Mozi", "bk_sub_mozi": "53 chapters", "bk_lvshi": "Annals of Lü Buwei", "bk_sub_lvshi": "26 scrolls", "bk_yanshi": "Family Instructions of the Yan Clan", "bk_sub_yanshi": "20 chapters", "bk_shishuo": "A New Account of the Tales of the World", "bk_sub_shishuo": "36 sections", "bk_caigentan": "Vegetable Roots Discourse", "bk_sub_caigentan": "300+ maxims", "bk_sub_shiji": "130 scrolls", "bk_sub_zizhi": "294 scrolls", "bk_sub_sunzi": "13 chapters", "g13": "Confucian Classics", "gdao": "Daoist", "gfo": "Buddhist", "bk_sub_daxue": "Zhu Xi's edition · one classic, ten commentaries", "bk_sub_zhongyong": "Zhu Xi's edition · 33 chapters", "grp_main": "Main line", "grp_13": "Confucian Classics", "grp_13_p": "The Changes, the Analects and Mencius are listed above.", "bk_shijing": "Book of Odes", "bk_shangshu": "Book of Documents", "bk_zhouli": "Rites of Zhou", "bk_yili": "Ceremonies and Rites", "bk_liji": "Book of Rites", "bk_zuozhuan": "Zuo Tradition", "bk_gongyang": "Gongyang Commentary", "bk_guliang": "Guliang Commentary", "bk_xiaojing": "Classic of Filial Piety", "bk_erya": "Erya", "bk_sub_shijing": "305 poems", "bk_sub_shangshu": "58 chapters", "bk_sub_zhouli": "Six offices", "bk_sub_yili": "17 chapters", "bk_sub_liji": "49 chapters", "bk_sub_zuozhuan": "Annals of 255 years", "bk_sub_gongyang": "Commentary on the Spring and Autumn", "bk_sub_guliang": "Commentary on the Spring and Autumn", "bk_sub_xiaojing": "18 chapters", "bk_sub_erya": "19 chapters", "shumu_title": "Books", "shumu_sub": "Reading the classics word by word", "shumu_p": "One book at a time, word by word.", "soon": "coming", "soon_line": "Daodejing and {n} more in preparation · full list ›", "bk_prog": "{done} / {total} chapters", "bk_lunyu": "The Analects", "bk_daodejing": "Daodejing", "bk_xinjing": "Heart Sutra", "bk_zhouyi": "Book of Changes", "bk_zhuangzi": "Zhuangzi", "bk_mengzi": "Mencius", "bk_chuanxilu": "Chuanxilu (Wang Yangming)", "bk_daxue": "Great Learning", "bk_zhongyong": "Doctrine of the Mean", "bk_sub_lunyu": "20 books · Zhu Xi's edition", "bk_sub_daodejing": "81 chapters", "bk_sub_xinjing": "260 characters", "bk_sub_zhouyi": "64 hexagrams and the Ten Wings", "bk_sub_zhuangzi": "Inner chapters and selections", "bk_sub_mengzi": "7 books", "bk_sub_chuanxilu": "Recorded sayings", "off_t": "Offline", "off_h": "You are offline", "off_p": "Pages you have visited are saved on this device and open offline. Saved chapters are listed below; they update when you are back online.", "off_none": "No chapters saved yet. Open a few while online and they will be here next time.", "off_home": "Home", "zb_huang_meta2": "Liang dynasty · 1750 Japanese woodblock edition · juan {j}", "zb_scan2": "woodblock scan vol. {ce} p. {n}", "toc_wj": "not yet covered", "yiwen": "Textual variants", "yiwen_note": "Where the base edition differs from the common text; the original follows the base edition.", "th_di": "Base edition", "th_tong": "Common text", "th_shuo": "Note", "foot_org": "Yikonglu (一孔录) · independently compiled, with no institutional or foundation funding", "nav_topics": "Topics", "nav_more": "More", "grp_read": "Read", "grp_check": "Check", "grp_use": "Use", "tools_h": "Tools", "t_zt": "Ten key words across the book", "t_zi": "Every reading our narration follows", "t_bb": "Which edition each commentary uses", "t_dt": "Download by book, CC BY 4.0", "zc_usdt": "Crypto (USDT)", "zc_usdt_net": "Network: {n}. Send USDT on this network only; other networks or tokens will be lost and cannot be recovered.", "zc_link": "Support us", "zc_title": "Support Yikonglu", "zc_sub": "Everything stays free; support is voluntary", "zc_p": "The text, commentaries, readings, corrections and open data on this site will always be free; no page will ever be locked behind support. If this site helps you, you can buy us a tea — it pays for editions, scans and narration.", "zc_kofi": "Support on Ko-fi", "zc_wx": "Readers in mainland China: use “appreciate” at the end of any original article on our WeChat account “一孔录”.", "zc_soon": "Our Ko-fi page is coming soon.", "cp_entry": "Copy with source", "cp_link": "Copy link", "bb_link": "About this edition", "hj_h": "Cross-references", "hj_zb": "Commentaries on this chapter", "hj_cites": "Citation check", "hj_video": "In the video from {t}", "hj_book": "Elsewhere in the Analects", "hj_other": "Other sources", "hj_note": "Commentary", "bb_title": "Editions & licenses", "bb_sub": "Which edition each commentary comes from, how pages are counted, and how it may be reused", "bb_p": "For every commentary we cite, this page states the base edition, image source, page numbering and license. The “about this edition” links on chapter pages lead here.", "bb_base": "Base edition", "bb_img": "Images", "bb_page": "Pages", "bb_lic": "License", "bb_use": "How we use it", "zt_title": "Topics", "zt_n": "{n} chapters", "zt_link": "Topics", "zt_none": "None among covered chapters yet.", "dt_title": "Open data", "dt_sub": "Download text, plain renderings, and citation sources by book", "dt_p": "Data is published per book as JSON and CSV and updated weekly. The original text and old commentaries are public domain. Plain renderings, our readings and citation tables are licensed CC BY 4.0: credit “一孔录 Yikonglu yikonglu.com” with a link; commercial use is allowed. Quotations from modern commentaries are not covered.", "dt_file": "File", "dt_rows": "Chapters", "dt_lic": "License: CC BY 4.0 (public-domain parts remain public domain)", "dt_link": "Open data", "feed": "Subscribe (RSS)", "zi_title": "Pronunciation index", "zi_sub": "Readings used in our narration", "zi_p": "These are the readings our narration follows. Click a chapter number to open it.", "th_ch": "Chapter", "zi_link": "Pronunciation index", "ju_reads": "Readings: ", "kw_stats": "{n} corrections recorded ({cats}); {m} reported by readers.", "thanks_h": "Thanks", "thanks_p": "These readers have pointed out our mistakes, in order of first report:", "thanks_none": "No reader corrections yet. The first reader to catch a mistake will be credited here.", "baihua": "Plain Chinese", "baihua_note": "A plain modern-Chinese rendering following Yikonglu's reading.", "ju_copy": "Copy this line with source", "ju_link": "Copy link to this line", "ju_tip": "Tap any sentence of the original to copy it with its source.",
   "zb_h": "Other commentaries", "zb_note": "Our base text is Zhu Xi's Collected Commentaries (above). Here are other commentaries side by side: for old commentaries, the first line of the sub-commentary with a link to the woodblock scan; for modern editions, one short quoted translation for comparison. The “compared with Zhu Xi” notes are written by Yikonglu, not quoted.",
   "zb_huang_meta": "Liang dynasty · Zhibuzu Zhai edition · juan {j}", "zb_scan": "woodblock scan p. {n}", "zb_yang_meta": "Zhonghua Book Co. · modern, short quote", "zb_qian_meta": "modern, short quote",
   "zb_diff": "Compared with Zhu Xi", "th_zb": "Commentary", "th_key": "Point", "th_kind": "Relation", "th_say": "Note",
   "th_sure": "Confidence", "s_ding": "settled", "s_wen": "fairly sure", "s_yi": "uncertain", "k_same": "same", "k_diff": "differs", "k_add": "adds", "k_shade": "nuance", "k_word": "word sense",
   "nf_h": "Page not found", "nf_p": "The link may be mistyped or the page has moved. Search the original text or browse by book."},
 "ja": {"db_k_cj": "『論語』AI再構築版", "db_k_cj_who": "『論語』を一冊のつながった本として読みたい人へ。この章がどの章とつながるか、同じ問いに孔子が相手ごとにどう答えたか。", "db_k_cj_how": "全498章・章・人物・書物・場面をつなぐ931本のつながり、すべて原本の頁で確認・CC BY 4.0。章番号はタップで飛べます。印刷もできます。", "db_cj": "『論語』AI再構築版", "db_cj_meta": "全498章・311頁・約12 MB・日本語（中国語版もあり）", "about_def": "一孔録（Yikonglu）は、中国古典の原文を一字一章ずつ読む中国語のプロジェクトです。2026 年から動画・ポッドキャスト・本サイトで『論語』を章ごとに講読しています。原文と注は朱熹『論語集注』（四部備要本）に拠り、引用にはすべて底本の頁を示します。一孔録自身の読みは「一孔之見」と記します。独立編纂で、機関や基金の助成は受けていません。", "zt_sub": "一つの字・概念で各書を読む", "zt_p": "専題は書ごとに分け、原文にその語が出る章を列挙します。既講の章は一孔録の読みつき、未講の章は原文のみ。", "zt_all": "『{b}』全章", "zt_routes": "ルート", "zt_routes_p": "作中の人物とともに、一つの問いで読む。", "zt_nb": "{n}書 · {m}章", "gzi": "子部", "gxiao": "小説", "bk_jiayu": "孔子家語", "bk_sub_jiayu": "王粛注・十巻", "bk_neijing": "黄帝内経", "bk_sub_neijing": "素問・霊枢各八十一篇", "bk_shanhaijing": "山海経", "bk_sub_shanhaijing": "郭璞伝・十八巻", "bk_sanyan": "三言二拍", "bk_sub_sanyan": "喩世明言など五書", "bk_sanguo": "三国志演義", "bk_sub_sanguo": "毛本・百二十回", "bk_shuihu": "水滸伝", "bk_sub_shuihu": "容与堂本・百回", "bk_xiyouji": "西遊記", "bk_sub_xiyouji": "世徳堂本・百回", "bk_jinpingmei": "金瓶梅", "bk_sub_jinpingmei": "詞話本・百回", "bk_dongzhou": "東周列国志", "bk_sub_dongzhou": "百八回", "bk_liaozhai": "聊斎志異", "bk_sub_liaozhai": "青柯亭本・十六巻", "bk_rulin": "儒林外史", "bk_sub_rulin": "臥閑草堂本・五十六回", "bk_honglou": "紅楼夢", "bk_sub_honglou": "程甲本・百二十回", "gshiwen": "詩文", "bk_chuci": "楚辞", "bk_sub_chuci": "朱熹集注・八巻", "bk_tangshi": "唐詩三百首", "bk_sub_tangshi": "蘅塘退士編", "bk_baijiaxing": "百家姓", "bk_sub_baijiaxing": "王相注", "bk_guwen": "古文観止", "bk_sub_guwen": "呉楚材・呉調侯編・十二巻", "bk_xixiang": "西廂記", "bk_sub_xixiang": "王実甫・金聖歎第六才子書", "bk_qianjiashi": "千家詩", "bk_sub_qianjiashi": "謝枋得・王相選", "bk_qianziwen": "千字文", "bk_sub_qianziwen": "千字", "bk_dizigui": "弟子規", "bk_sub_dizigui": "三百六十句", "gmeng": "蒙学", "bk_sanzijing": "三字経", "bk_sub_sanzijing": "三字一句", "gshi": "史部", "gbing": "兵家", "bk_tanjing": "六祖壇経", "bk_shiji": "史記", "bk_zizhi": "資治通鑑", "bk_sunzi": "孫子", "bk_sub_tanjing": "十品", "bk_liezi": "列子", "bk_sub_liezi": "八篇", "bk_huainanzi": "淮南子", "bk_sub_huainanzi": "二十一篇", "bk_yinfujing": "黄帝陰符経", "bk_sub_yinfujing": "三、四百字", "bk_qingjingjing": "清静経", "bk_sub_qingjingjing": "約四百字", "bk_baopuzi": "抱朴子", "bk_sub_baopuzi": "内篇二十巻", "bk_ganyingpian": "太上感応篇", "bk_sub_ganyingpian": "約千二百字", "bk_jingang": "金剛経", "bk_sub_jingang": "三十二分", "bk_sishierzhang": "四十二章経", "bk_sub_sishierzhang": "四十二章", "bk_baiyu": "百喩経", "bk_sub_baiyu": "九十八喩", "bk_weimojie": "維摩経", "bk_sub_weimojie": "十四品", "bk_fahua": "法華経", "bk_sub_fahua": "二十八品", "bk_amituo": "阿弥陀経", "bk_sub_amituo": "一巻", "bk_dizang": "地蔵経", "bk_sub_dizang": "十三品", "bk_lengyan": "楞厳経", "bk_sub_lengyan": "十巻", "bk_guoyu": "国語", "bk_sub_guoyu": "二十一巻", "bk_zhanguoce": "戦国策", "bk_sub_zhanguoce": "三十三篇", "bk_hanshu": "漢書", "bk_sub_hanshu": "百篇", "bk_houhanshu": "後漢書", "bk_sub_houhanshu": "百二十巻", "bk_sanguozhi": "三国志", "bk_sub_sanguozhi": "六十五巻", "bk_zhenguan": "貞観政要", "bk_sub_zhenguan": "十巻", "bk_xunzi": "荀子", "bk_sub_xunzi": "三十二篇・韓非・李斯の師", "bk_jinsilu": "近思録", "bk_sub_jinsilu": "十四巻", "bk_hanfeizi": "韓非子", "bk_sub_hanfeizi": "五十五篇", "bk_mozi": "墨子", "bk_sub_mozi": "五十三篇", "bk_lvshi": "呂氏春秋", "bk_sub_lvshi": "二十六巻", "bk_yanshi": "顔氏家訓", "bk_sub_yanshi": "二十篇", "bk_shishuo": "世説新語", "bk_sub_shishuo": "三十六門", "bk_caigentan": "菜根譚", "bk_sub_caigentan": "三百余則", "bk_sub_shiji": "百三十巻", "bk_sub_zizhi": "二百九十四巻", "bk_sub_sunzi": "十三篇", "g13": "儒家", "gdao": "道家", "gfo": "仏典", "bk_sub_daxue": "朱子章句本 · 経一章伝十章", "bk_sub_zhongyong": "朱子章句本 · 三十三章", "grp_main": "主線", "grp_13": "儒家", "grp_13_p": "周易・論語・孟子は上に。", "bk_shijing": "詩経", "bk_shangshu": "尚書", "bk_zhouli": "周礼", "bk_yili": "儀礼", "bk_liji": "礼記", "bk_zuozhuan": "春秋左氏伝", "bk_gongyang": "春秋公羊伝", "bk_guliang": "春秋穀梁伝", "bk_xiaojing": "孝経", "bk_erya": "爾雅", "bk_sub_shijing": "三百五篇", "bk_sub_shangshu": "五十八篇", "bk_sub_zhouli": "六官", "bk_sub_yili": "十七篇", "bk_sub_liji": "四十九篇", "bk_sub_zuozhuan": "編年二百五十五年", "bk_sub_gongyang": "春秋三伝の一", "bk_sub_guliang": "春秋三伝の一", "bk_sub_xiaojing": "十八章", "bk_sub_erya": "十九篇", "shumu_title": "書目", "shumu_sub": "古典の原文を一字ずつ", "shumu_p": "一冊ずつ、原文を一字ずつ読みます。", "soon": "準備中", "soon_line": "『道徳経』など {n} 部を準備中 · 書目 ›", "bk_prog": "既講 {done} / {total} 章", "bk_lunyu": "論語", "bk_daodejing": "道徳経", "bk_xinjing": "般若心経", "bk_zhouyi": "周易", "bk_zhuangzi": "荘子", "bk_mengzi": "孟子", "bk_chuanxilu": "伝習録", "bk_daxue": "大学", "bk_zhongyong": "中庸", "bk_sub_lunyu": "二十篇 · 朱熹集注本", "bk_sub_daodejing": "八十一章", "bk_sub_xinjing": "二百六十字", "bk_sub_zhouyi": "六十四卦と易伝", "bk_sub_zhuangzi": "内篇と名篇", "bk_sub_mengzi": "七篇十四巻", "bk_sub_chuanxilu": "王陽明の語録", "off_t": "オフライン", "off_h": "ネットワークに接続されていません", "off_p": "一度開いたページはこの端末に保存され、オフラインでも開けます。保存済みの章は下のとおりです。接続が戻ると自動で更新されます。", "off_none": "保存済みの章はまだありません。オンラインの時に何章か開くと、次からここに出ます。", "off_home": "トップへ", "zb_huang_meta2": "梁 · 1750年和刻本 · 巻{j}", "zb_scan2": "和刻本スキャン 第{ce}冊 {n} 頁", "toc_wj": "未講", "yiwen": "異文", "yiwen_note": "底本と通行本で字が異なる箇所。原文は底本に従います。", "th_di": "底本", "th_tong": "通行本", "th_shuo": "説明", "foot_org": "一孔録 · 独立編纂、機関・財団の助成なし", "feed": "更新を購読（RSS）", "zi_title": "読音索引", "zi_sub": "ナレーションで用いた字音", "zi_p": "一孔録のナレーションはこの読音に従います。章番号をクリックすると開きます。", "th_ch": "章", "zi_link": "読音索引", "ju_reads": "この句の読音：", "kw_stats": "勘誤 {n} 件（{cats}）、うち読者の指摘 {m} 件。", "thanks_h": "謝辞", "thanks_p": "一孔録の誤りを指摘してくださった読者（初回の順）：", "thanks_none": "まだ読者からの勘誤はありません。最初に誤りを指摘された方のお名前をここに記します。", "baihua": "現代中国語訳", "baihua_note": "一孔録の読みに沿った現代中国語の直訳です。", "zb_huang": "皇侃『論語義疏』", "zb_yang": "楊伯峻『論語訳注』", "zb_qian": "銭穆『論語新解』", "ju_copy": "この句を出典付きでコピー", "ju_link": "この句へのリンクをコピー", "ju_tip": "原文の句をタップすると、出典付きでコピーできます。",
   "zb_h": "諸家の注釈", "zb_note": "底本は朱熹『論語集注』（上記）。ここでは他の注釈を並べます。古注は疏の最初の一句と原刻本スキャンへのリンク、現代の注釈は訳文一句のみを短く引用します。「朱注との異同」は一孔録による説明です。",
   "zb_huang_meta": "梁 · 知不足斎叢書本 · 巻{j}", "zb_scan": "原刻本スキャン {n} 頁", "zb_yang_meta": "中華書局 · 現代の通行本、短い引用", "zb_qian_meta": "現代の通行本、短い引用",
   "zb_diff": "朱注との異同", "th_zb": "注釈", "th_key": "要点", "th_kind": "異同", "th_say": "説明",
   "th_sure": "確度", "s_ding": "確定", "s_wen": "ほぼ確実", "s_yi": "存疑", "k_same": "同じ", "k_diff": "異なる読み", "k_add": "補足", "k_shade": "軽重の差", "k_word": "字義の違い",
   "nf_h": "ページが見つかりません", "nf_p": "リンクの誤りか、ページが移動しました。原文を検索するか、書目からお探しください。"},
 "ko": {"about_def": "일공록(一孔录, Yikonglu)은 중국 고전 원문을 한 글자, 한 장씩 읽는 중국어 프로젝트입니다. 2026년부터 영상·팟캐스트·이 웹사이트에서 『논어』를 장마다 강독하고 있습니다. 원문과 주석은 주희 『논어집주』(사부비요본)를 따르며, 모든 인용에 저본의 쪽수를 밝힙니다. 일공록 자신의 읽기는 ‘일공안(一孔之见)’이라 표시합니다. 독립 편찬이며 기관이나 재단의 지원을 받지 않습니다.", "zt_sub": "한 글자·한 개념으로 여러 책 읽기", "zt_p": "전제는 책별로 나누어 원문에 그 말이 나오는 장을 나열합니다. 강독한 장은 일공록의 해석이 붙고, 미강독 장은 원문만.", "zt_all": "『{b}』 전체 장", "zt_routes": "경로", "zt_routes_p": "작중 인물 한 사람을 따라 한 가지 물음으로 읽기.", "zt_nb": "{n}책 · {m}장", "gzi": "자부", "gxiao": "소설", "bk_jiayu": "공자가어", "bk_sub_jiayu": "왕숙 주 · 10권", "bk_neijing": "황제내경", "bk_sub_neijing": "소문·영추 각 81편", "bk_shanhaijing": "산해경", "bk_sub_shanhaijing": "곽박 전 · 18권", "bk_sanyan": "삼언이박", "bk_sub_sanyan": "유세명언 등 다섯 책", "bk_sanguo": "삼국지연의", "bk_sub_sanguo": "모종강본 · 120회", "bk_shuihu": "수호전", "bk_sub_shuihu": "용여당본 · 100회", "bk_xiyouji": "서유기", "bk_sub_xiyouji": "세덕당본 · 100회", "bk_jinpingmei": "금병매", "bk_sub_jinpingmei": "사화본 · 100회", "bk_dongzhou": "동주열국지", "bk_sub_dongzhou": "108회", "bk_liaozhai": "요재지이", "bk_sub_liaozhai": "청가정본 · 16권", "bk_rulin": "유림외사", "bk_sub_rulin": "와한초당본 · 56회", "bk_honglou": "홍루몽", "bk_sub_honglou": "정갑본 · 120회", "gshiwen": "시문", "bk_chuci": "초사", "bk_sub_chuci": "주희 집주 · 8권", "bk_tangshi": "당시삼백수", "bk_sub_tangshi": "형당퇴사 편", "bk_baijiaxing": "백가성", "bk_sub_baijiaxing": "왕상 주", "bk_guwen": "고문관지", "bk_sub_guwen": "오초재·오조후 편 · 12권", "bk_xixiang": "서상기", "bk_sub_xixiang": "왕실보 · 김성탄 제육재자서", "bk_qianjiashi": "천가시", "bk_sub_qianjiashi": "사방득·왕상 선", "bk_qianziwen": "천자문", "bk_sub_qianziwen": "1,000자", "bk_dizigui": "제자규", "bk_sub_dizigui": "360구", "gmeng": "몽학", "bk_sanzijing": "삼자경", "bk_sub_sanzijing": "세 글자 한 구", "gshi": "사부", "gbing": "병가", "bk_tanjing": "육조단경", "bk_shiji": "사기", "bk_zizhi": "자치통감", "bk_sunzi": "손자병법", "bk_sub_tanjing": "10품", "bk_liezi": "열자", "bk_sub_liezi": "8편", "bk_huainanzi": "회남자", "bk_sub_huainanzi": "21편", "bk_yinfujing": "황제음부경", "bk_sub_yinfujing": "삼사백 자", "bk_qingjingjing": "청정경", "bk_sub_qingjingjing": "약 사백 자", "bk_baopuzi": "포박자", "bk_sub_baopuzi": "내편 20권", "bk_ganyingpian": "태상감응편", "bk_sub_ganyingpian": "약 천이백 자", "bk_jingang": "금강경", "bk_sub_jingang": "32분", "bk_sishierzhang": "사십이장경", "bk_sub_sishierzhang": "42장", "bk_baiyu": "백유경", "bk_sub_baiyu": "98유", "bk_weimojie": "유마경", "bk_sub_weimojie": "14품", "bk_fahua": "법화경", "bk_sub_fahua": "28품", "bk_amituo": "아미타경", "bk_sub_amituo": "1권", "bk_dizang": "지장경", "bk_sub_dizang": "13품", "bk_lengyan": "능엄경", "bk_sub_lengyan": "10권", "bk_guoyu": "국어", "bk_sub_guoyu": "21권", "bk_zhanguoce": "전국책", "bk_sub_zhanguoce": "33편", "bk_hanshu": "한서", "bk_sub_hanshu": "100편", "bk_houhanshu": "후한서", "bk_sub_houhanshu": "120권", "bk_sanguozhi": "삼국지", "bk_sub_sanguozhi": "65권", "bk_zhenguan": "정관정요", "bk_sub_zhenguan": "10권", "bk_xunzi": "순자", "bk_sub_xunzi": "32편", "bk_jinsilu": "근사록", "bk_sub_jinsilu": "14권", "bk_hanfeizi": "한비자", "bk_sub_hanfeizi": "55편", "bk_mozi": "묵자", "bk_sub_mozi": "53편", "bk_lvshi": "여씨춘추", "bk_sub_lvshi": "26권", "bk_yanshi": "안씨가훈", "bk_sub_yanshi": "20편", "bk_shishuo": "세설신어", "bk_sub_shishuo": "36문", "bk_caigentan": "채근담", "bk_sub_caigentan": "300여 칙", "bk_sub_shiji": "130권", "bk_sub_zizhi": "294권", "bk_sub_sunzi": "13편", "g13": "유가", "gdao": "도가", "gfo": "불전", "bk_sub_daxue": "『예기』의 편 · 사서 중 하나", "bk_sub_zhongyong": "『예기』의 편 · 사서 중 하나", "grp_main": "주선", "grp_13": "유가", "grp_13_p": "주역·논어·맹자는 위에 있습니다.", "bk_shijing": "시경", "bk_shangshu": "서경", "bk_zhouli": "주례", "bk_yili": "의례", "bk_liji": "예기", "bk_zuozhuan": "춘추좌전", "bk_gongyang": "춘추공양전", "bk_guliang": "춘추곡량전", "bk_xiaojing": "효경", "bk_erya": "이아", "bk_sub_shijing": "305편", "bk_sub_shangshu": "58편", "bk_sub_zhouli": "육관", "bk_sub_yili": "17편", "bk_sub_liji": "49편", "bk_sub_zuozhuan": "편년 255년", "bk_sub_gongyang": "춘추삼전의 하나", "bk_sub_guliang": "춘추삼전의 하나", "bk_sub_xiaojing": "18장", "bk_sub_erya": "19편", "shumu_title": "서목", "shumu_sub": "고전 원문을 한 글자씩", "shumu_p": "한 권씩, 원문을 한 글자씩 읽습니다.", "soon": "준비 중", "soon_line": "『도덕경』 등 {n}부 준비 중 · 전체 목록 ›", "bk_prog": "강독 {done} / {total} 장", "bk_lunyu": "논어", "bk_daodejing": "도덕경", "bk_xinjing": "반야심경", "bk_zhouyi": "주역", "bk_zhuangzi": "장자", "bk_mengzi": "맹자", "bk_chuanxilu": "전습록", "bk_daxue": "대학", "bk_zhongyong": "중용", "bk_sub_lunyu": "스무 편 · 주희 집주본", "bk_sub_daodejing": "81장", "bk_sub_xinjing": "260자", "bk_sub_zhouyi": "64괘와 역전", "bk_sub_zhuangzi": "내편과 명편", "bk_sub_mengzi": "7편 14권", "bk_sub_chuanxilu": "왕양명 어록", "off_t": "오프라인", "off_h": "네트워크에 연결되어 있지 않습니다", "off_p": "한 번 연 페이지는 이 기기에 저장되어 오프라인에서도 열립니다. 저장된 장은 아래와 같고, 연결되면 자동으로 갱신됩니다.", "off_none": "아직 저장된 장이 없습니다. 온라인일 때 몇 장을 열어 두면 다음부터 여기에 나옵니다.", "off_home": "홈", "zb_huang_meta2": "양나라 · 1750년 일본 화각본 · 권{j}", "zb_scan2": "화각본 스캔 제{ce}책 {n}쪽", "toc_wj": "아직 다루지 않음", "yiwen": "이문", "yiwen_note": "저본과 통행본의 글자가 다른 곳. 원문은 저본을 따릅니다.", "th_di": "저본", "th_tong": "통행본", "th_shuo": "설명", "foot_org": "일공록(一孔录) · 독립 편찬, 기관·재단 후원 없음", "feed": "업데이트 구독(RSS)", "zi_title": "독음 색인", "zi_sub": "내레이션에서 읽은 글자 음", "zi_p": "일공록 내레이션은 이 독음을 따릅니다. 장 번호를 누르면 열립니다.", "th_ch": "장", "zi_link": "독음 색인", "ju_reads": "이 구절의 독음: ", "kw_stats": "감오 {n}건({cats}), 그중 독자 지적 {m}건.", "thanks_h": "감사", "thanks_p": "일공록의 오류를 지적해 주신 독자(첫 제보 순):", "thanks_none": "아직 독자 감오가 없습니다. 처음 오류를 지적한 분의 이름을 여기에 적습니다.", "baihua": "현대 중국어 풀이", "baihua_note": "일공록의 해석에 따른 현대 중국어 직역입니다.", "zb_huang": "皇侃《論語義疏》", "zb_yang": "楊伯峻《論語譯注》", "zb_qian": "錢穆《論語新解》", "ju_copy": "이 구절을 출처와 함께 복사", "ju_link": "이 구절 링크 복사", "ju_tip": "원문의 구절을 누르면 출처와 함께 복사할 수 있습니다.",
   "zb_h": "여러 주석서", "zb_note": "저본은 주희 『논어집주』(위)입니다. 여기에는 다른 주석을 나란히 둡니다. 고주는 소(疏)의 첫 구절과 원각본 스캔 링크, 현대 주석은 번역 한 구절만 짧게 인용합니다. '주희 주석과의 이동'은 일공록의 설명입니다.",
   "zb_huang_meta": "양나라 · 지부족재총서본 · 권{j}", "zb_scan": "원각본 스캔 {n}쪽", "zb_yang_meta": "중화서국 · 현대 통행본, 짧은 인용", "zb_qian_meta": "현대 통행본, 짧은 인용",
   "zb_diff": "주희 주석과의 이동", "th_zb": "주석", "th_key": "요점", "th_kind": "이동", "th_say": "설명",
   "th_sure": "확실성", "s_ding": "확정", "s_wen": "비교적 확실", "s_yi": "의문", "k_same": "같음", "k_diff": "다른 해석", "k_add": "보충", "k_shade": "경중 차이", "k_word": "자의 차이",
   "nf_h": "페이지를 찾을 수 없습니다", "nf_p": "링크가 잘못되었거나 주소가 바뀌었습니다. 원문을 검색하거나 서목에서 찾아보세요."},
 "fr": {"about_def": "Yikonglu (一孔录) est un projet en chinois qui lit les classiques chinois mot à mot, chapitre par chapitre. Depuis 2026, il parcourt les Entretiens de Confucius en vidéos, en podcasts et sur ce site ; le texte et le commentaire suivent les Commentaires réunis de Zhu Xi (édition Sibu Beiyao), chaque citation renvoyant à une page de l'édition de base. Sa propre lecture est signalée « 一孔之见 ». Compilation indépendante, sans financement d'institution ni de fondation.", "zt_sub": "Lire les livres par un mot ou une idée", "zt_p": "Chaque thème est divisé par livre et liste les chapitres dont le texte original le mentionne : les chapitres traités portent notre lecture, les autres ne montrent que l'original.", "zt_all": "Tous les chapitres de {b}", "zt_routes": "Parcours", "zt_routes_p": "Suivre un personnage à travers une question.", "zt_nb": "{n} livres · {m} chapitres", "gzi": "Maîtres (zibu)", "gxiao": "Romans classiques", "bk_jiayu": "Propos de l’école de Confucius", "bk_sub_jiayu": "comm. de Wang Su · 10 juan", "bk_neijing": "Classique interne de l’Empereur Jaune", "bk_sub_neijing": "Suwen et Lingshu, 81 traités chacun", "bk_shanhaijing": "Classique des monts et des mers", "bk_sub_shanhaijing": "comm. de Guo Pu · 18 juan", "bk_sanyan": "Trois recueils et deux surprises", "bk_sub_sanyan": "cinq recueils", "bk_sanguo": "Les Trois Royaumes", "bk_sub_sanguo": "éd. Mao · 120 chapitres", "bk_shuihu": "Au bord de l’eau", "bk_sub_shuihu": "éd. Rongyutang · 100 chapitres", "bk_xiyouji": "La Pérégrination vers l’Ouest", "bk_sub_xiyouji": "éd. Shidetang · 100 chapitres", "bk_jinpingmei": "Fleur en fiole d’or", "bk_sub_jinpingmei": "éd. Cihua · 100 chapitres", "bk_dongzhou": "Chroniques des royaumes des Zhou orientaux", "bk_sub_dongzhou": "108 chapitres", "bk_liaozhai": "Contes extraordinaires du Pavillon du Loisir", "bk_sub_liaozhai": "éd. Qingketing · 16 juan", "bk_rulin": "Chronique indiscrète des mandarins", "bk_sub_rulin": "éd. Woxian Caotang · 56 chapitres", "bk_honglou": "Le Rêve dans le pavillon rouge", "bk_sub_honglou": "éd. Chengjia · 120 chapitres", "gshiwen": "Poésie et prose", "bk_chuci": "Chants de Chu", "bk_sub_chuci": "comm. de Zhu Xi · 8 juan", "bk_tangshi": "Trois cents poèmes Tang", "bk_sub_tangshi": "compilé par Hengtang Tuishi", "bk_baijiaxing": "Les Cent Noms de famille", "bk_sub_baijiaxing": "avec les notes de Wang Xiang", "bk_guwen": "Florilège de la prose ancienne", "bk_sub_guwen": "compilé par Wu Chucai et Wu Diaohou · 12 juan", "bk_xixiang": "L’Histoire du pavillon d’Occident", "bk_sub_xixiang": "Wang Shifu · éd. de Jin Shengtan", "bk_qianjiashi": "Poèmes des mille poètes", "bk_sub_qianjiashi": "choix de Xie Fangde et Wang Xiang", "bk_qianziwen": "Classique des mille caractères", "bk_sub_qianziwen": "1 000 caractères", "bk_dizigui": "Règles pour les disciples", "bk_sub_dizigui": "360 vers", "gmeng": "Abécédaires", "bk_sanzijing": "Classique des trois caractères", "bk_sub_sanzijing": "Trois caractères par vers", "gshi": "Histoires", "gbing": "Art militaire", "bk_tanjing": "Sūtra de l'Estrade", "bk_shiji": "Mémoires historiques", "bk_zizhi": "Zizhi Tongjian", "bk_sunzi": "L'Art de la guerre", "bk_sub_tanjing": "10 chapitres", "bk_liezi": "Liezi", "bk_sub_liezi": "8 livres", "bk_huainanzi": "Huainanzi", "bk_sub_huainanzi": "21 chapitres", "bk_yinfujing": "Yinfu jing", "bk_sub_yinfujing": "env. 400 caractères", "bk_qingjingjing": "Qingjing jing", "bk_sub_qingjingjing": "env. 400 caractères", "bk_baopuzi": "Baopuzi", "bk_sub_baopuzi": "chapitres intérieurs, 20 rouleaux", "bk_ganyingpian": "Traité des actions et rétributions", "bk_sub_ganyingpian": "env. 1 200 caractères", "bk_jingang": "Sūtra du Diamant", "bk_sub_jingang": "32 sections", "bk_sishierzhang": "Sūtra en quarante-deux articles", "bk_sub_sishierzhang": "42 articles", "bk_baiyu": "Sūtra des cent paraboles", "bk_sub_baiyu": "98 paraboles", "bk_weimojie": "Sūtra de Vimalakīrti", "bk_sub_weimojie": "14 chapitres", "bk_fahua": "Sūtra du Lotus", "bk_sub_fahua": "28 chapitres", "bk_amituo": "Sūtra d'Amitābha", "bk_sub_amituo": "1 rouleau", "bk_dizang": "Sūtra de Kṣitigarbha", "bk_sub_dizang": "13 chapitres", "bk_lengyan": "Sūtra de Śūraṅgama", "bk_sub_lengyan": "10 rouleaux", "bk_guoyu": "Discours des royaumes", "bk_sub_guoyu": "21 rouleaux", "bk_zhanguoce": "Stratagèmes des Royaumes combattants", "bk_sub_zhanguoce": "33 livres", "bk_hanshu": "Livre des Han", "bk_sub_hanshu": "100 chapitres", "bk_houhanshu": "Livre des Han postérieurs", "bk_sub_houhanshu": "120 rouleaux", "bk_sanguozhi": "Chroniques des Trois Royaumes", "bk_sub_sanguozhi": "65 rouleaux", "bk_zhenguan": "L'Essentiel du gouvernement de l'ère Zhenguan", "bk_sub_zhenguan": "10 rouleaux", "bk_xunzi": "Xunzi", "bk_sub_xunzi": "32 chapitres", "bk_jinsilu": "Réflexions sur les choses proches", "bk_sub_jinsilu": "14 rouleaux", "bk_hanfeizi": "Han Feizi", "bk_sub_hanfeizi": "55 chapitres", "bk_mozi": "Mozi", "bk_sub_mozi": "53 chapitres", "bk_lvshi": "Printemps et automnes de Lü", "bk_sub_lvshi": "26 rouleaux", "bk_yanshi": "Instructions familiales des Yan", "bk_sub_yanshi": "20 chapitres", "bk_shishuo": "Nouveaux propos du monde", "bk_sub_shishuo": "36 sections", "bk_caigentan": "Propos sur la racine des légumes", "bk_sub_caigentan": "plus de 300 maximes", "bk_sub_shiji": "130 rouleaux", "bk_sub_zizhi": "294 rouleaux", "bk_sub_sunzi": "13 chapitres", "g13": "Classiques confucéens", "gdao": "Taoïsme", "gfo": "Bouddhisme", "bk_sub_daxue": "Chapitre du Liji · un des Quatre Livres", "bk_sub_zhongyong": "Chapitre du Liji · un des Quatre Livres", "grp_main": "Ligne principale", "grp_13": "Classiques confucéens", "grp_13_p": "Les Mutations, les Entretiens et Mencius figurent ci-dessus.", "bk_shijing": "Livre des Odes", "bk_shangshu": "Livre des Documents", "bk_zhouli": "Rites des Zhou", "bk_yili": "Cérémonial", "bk_liji": "Livre des Rites", "bk_zuozhuan": "Tradition de Zuo", "bk_gongyang": "Commentaire de Gongyang", "bk_guliang": "Commentaire de Guliang", "bk_xiaojing": "Classique de la piété filiale", "bk_erya": "Erya", "bk_sub_shijing": "305 poèmes", "bk_sub_shangshu": "58 chapitres", "bk_sub_zhouli": "Six ministères", "bk_sub_yili": "17 chapitres", "bk_sub_liji": "49 chapitres", "bk_sub_zuozhuan": "Annales de 255 ans", "bk_sub_gongyang": "Commentaire des Printemps et Automnes", "bk_sub_guliang": "Commentaire des Printemps et Automnes", "bk_sub_xiaojing": "18 chapitres", "bk_sub_erya": "19 chapitres", "shumu_title": "Livres", "shumu_sub": "Les classiques mot à mot", "shumu_p": "Un livre à la fois, mot à mot.", "soon": "à venir", "soon_line": "Daodejing et {n} autres en préparation · liste complète ›", "bk_prog": "{done} / {total} chapitres", "bk_lunyu": "Les Entretiens", "bk_daodejing": "Daodejing", "bk_xinjing": "Sūtra du Cœur", "bk_zhouyi": "Livre des Mutations", "bk_zhuangzi": "Zhuangzi", "bk_mengzi": "Mencius", "bk_chuanxilu": "Chuanxilu (Wang Yangming)", "bk_daxue": "La Grande Étude", "bk_zhongyong": "L'Invariable Milieu", "bk_sub_lunyu": "20 livres · édition de Zhu Xi", "bk_sub_daodejing": "81 chapitres", "bk_sub_xinjing": "260 caractères", "bk_sub_zhouyi": "64 hexagrammes et les Dix Ailes", "bk_sub_zhuangzi": "Chapitres intérieurs et morceaux choisis", "bk_sub_mengzi": "7 livres", "bk_sub_chuanxilu": "Propos recueillis", "off_t": "Hors ligne", "off_h": "Vous êtes hors ligne", "off_p": "Les pages déjà consultées sont gardées sur cet appareil et s'ouvrent hors ligne. Les chapitres gardés sont listés ci-dessous ; ils se mettent à jour au retour du réseau.", "off_none": "Aucun chapitre gardé pour l'instant. Ouvrez-en quelques-uns en ligne et ils apparaîtront ici.", "off_home": "Accueil", "zb_huang_meta2": "dynastie Liang · éd. japonaise de 1750 · juan {j}", "zb_scan2": "xylographie vol. {ce} p. {n}", "toc_wj": "pas encore traité", "yiwen": "Variantes", "yiwen_note": "Là où l'édition de base diffère du texte courant ; l'original suit l'édition de base.", "th_di": "Édition de base", "th_tong": "Texte courant", "th_shuo": "Note", "foot_org": "Yikonglu (一孔录) · compilé de façon indépendante, sans financement institutionnel ni de fondation", "feed": "S'abonner (RSS)", "zi_title": "Index des prononciations", "zi_sub": "Lectures suivies par notre narration", "zi_p": "Notre narration suit ces lectures. Cliquez sur un numéro de chapitre pour l'ouvrir.", "th_ch": "Chapitre", "zi_link": "Index des prononciations", "ju_reads": "Lectures : ", "kw_stats": "{n} corrections enregistrées ({cats}), dont {m} signalées par des lecteurs.", "thanks_h": "Remerciements", "thanks_p": "Ces lecteurs ont relevé nos erreurs, par ordre de premier signalement :", "thanks_none": "Aucune correction de lecteur pour l'instant. Le premier à relever une erreur sera crédité ici.", "baihua": "Chinois moderne", "baihua_note": "Rendu en chinois moderne selon la lecture de Yikonglu.", "ju_copy": "Copier la phrase avec la source", "ju_link": "Copier le lien de la phrase", "ju_tip": "Touchez une phrase du texte original pour la copier avec sa source.",
   "zb_h": "Autres commentaires", "zb_note": "Notre texte de base est le commentaire de Zhu Xi (ci-dessus). Voici d'autres commentaires en regard : pour les anciens, la première phrase du sous-commentaire et un lien vers la xylographie ; pour les modernes, une seule phrase de traduction, citée brièvement. Les notes « par rapport à Zhu Xi » sont de Yikonglu.",
   "zb_huang_meta": "dynastie Liang · éd. Zhibuzu Zhai · juan {j}", "zb_scan": "xylographie p. {n}", "zb_yang_meta": "Zhonghua · moderne, citation brève", "zb_qian_meta": "moderne, citation brève",
   "zb_diff": "Par rapport à Zhu Xi", "th_zb": "Commentaire", "th_key": "Point", "th_kind": "Relation", "th_say": "Note",
   "th_sure": "Certitude", "s_ding": "établi", "s_wen": "assez sûr", "s_yi": "incertain", "k_same": "identique", "k_diff": "diverge", "k_add": "complète", "k_shade": "nuance", "k_word": "sens du mot",
   "nf_h": "Page introuvable", "nf_p": "Le lien est peut-être erroné ou la page a changé d'adresse. Cherchez dans le texte original ou parcourez par livre."},
 "es": {"about_def": "Yikonglu (一孔录) es un proyecto en chino que lee los clásicos chinos palabra por palabra y capítulo por capítulo. Desde 2026 recorre las Analectas en vídeos, pódcast y este sitio; el texto y el comentario siguen los Comentarios reunidos de Zhu Xi (edición Sibu Beiyao), y cada cita remite a una página de la edición base. Su propia lectura se marca «一孔之见». Compilación independiente, sin financiación de instituciones ni fundaciones.", "zt_sub": "Leer los libros por una palabra o una idea", "zt_p": "Cada tema se divide por libro y lista los capítulos cuyo texto original lo menciona: los capítulos tratados llevan nuestra lectura; los demás solo muestran el original.", "zt_all": "Todos los capítulos de {b}", "zt_routes": "Rutas", "zt_routes_p": "Seguir a un personaje a través de una pregunta.", "zt_nb": "{n} libros · {m} capítulos", "gzi": "Maestros (zibu)", "gxiao": "Novelas clásicas", "bk_jiayu": "Dichos de la escuela de Confucio", "bk_sub_jiayu": "coment. de Wang Su · 10 juan", "bk_neijing": "Clásico interno del Emperador Amarillo", "bk_sub_neijing": "Suwen y Lingshu, 81 tratados cada uno", "bk_shanhaijing": "Clásico de montañas y mares", "bk_sub_shanhaijing": "coment. de Guo Pu · 18 juan", "bk_sanyan": "Tres palabras y dos sorpresas", "bk_sub_sanyan": "cinco colecciones", "bk_sanguo": "Romance de los Tres Reinos", "bk_sub_sanguo": "ed. Mao · 120 capítulos", "bk_shuihu": "A la orilla del agua", "bk_sub_shuihu": "ed. Rongyutang · 100 capítulos", "bk_xiyouji": "Viaje al Oeste", "bk_sub_xiyouji": "ed. Shidetang · 100 capítulos", "bk_jinpingmei": "El ciruelo en el vaso de oro", "bk_sub_jinpingmei": "ed. Cihua · 100 capítulos", "bk_dongzhou": "Crónicas de los reinos del Zhou oriental", "bk_sub_dongzhou": "108 capítulos", "bk_liaozhai": "Cuentos extraños del estudio Liao", "bk_sub_liaozhai": "ed. Qingketing · 16 juan", "bk_rulin": "Los letrados", "bk_sub_rulin": "ed. Woxian Caotang · 56 capítulos", "bk_honglou": "Sueño en el pabellón rojo", "bk_sub_honglou": "ed. Chengjia · 120 capítulos", "gshiwen": "Poesía y prosa", "bk_chuci": "Cantos de Chu", "bk_sub_chuci": "coment. de Zhu Xi · 8 juan", "bk_tangshi": "Trescientos poemas Tang", "bk_sub_tangshi": "compilado por Hengtang Tuishi", "bk_baijiaxing": "Los cien apellidos", "bk_sub_baijiaxing": "con notas de Wang Xiang", "bk_guwen": "Lo mejor de la prosa antigua", "bk_sub_guwen": "compilado por Wu Chucai y Wu Diaohou · 12 juan", "bk_xixiang": "El pabellón del oeste", "bk_sub_xixiang": "Wang Shifu · ed. de Jin Shengtan", "bk_qianjiashi": "Poemas de mil poetas", "bk_sub_qianjiashi": "selección de Xie Fangde y Wang Xiang", "bk_qianziwen": "Clásico de los mil caracteres", "bk_sub_qianziwen": "1000 caracteres", "bk_dizigui": "Normas para discípulos", "bk_sub_dizigui": "360 versos", "gmeng": "Primeras letras", "bk_sanzijing": "Clásico de los tres caracteres", "bk_sub_sanzijing": "Tres caracteres por verso", "gshi": "Historias", "gbing": "Arte militar", "bk_tanjing": "Sutra del Estrado", "bk_shiji": "Memorias históricas", "bk_zizhi": "Zizhi Tongjian", "bk_sunzi": "El arte de la guerra", "bk_sub_tanjing": "10 capítulos", "bk_liezi": "Liezi", "bk_sub_liezi": "8 libros", "bk_huainanzi": "Huainanzi", "bk_sub_huainanzi": "21 capítulos", "bk_yinfujing": "Yinfu jing", "bk_sub_yinfujing": "unos 400 caracteres", "bk_qingjingjing": "Qingjing jing", "bk_sub_qingjingjing": "unos 400 caracteres", "bk_baopuzi": "Baopuzi", "bk_sub_baopuzi": "capítulos interiores, 20 rollos", "bk_ganyingpian": "Tratado de la respuesta y la retribución", "bk_sub_ganyingpian": "unos 1.200 caracteres", "bk_jingang": "Sutra del Diamante", "bk_sub_jingang": "32 secciones", "bk_sishierzhang": "Sutra de los cuarenta y dos capítulos", "bk_sub_sishierzhang": "42 capítulos", "bk_baiyu": "Sutra de las cien parábolas", "bk_sub_baiyu": "98 parábolas", "bk_weimojie": "Sutra de Vimalakirti", "bk_sub_weimojie": "14 capítulos", "bk_fahua": "Sutra del Loto", "bk_sub_fahua": "28 capítulos", "bk_amituo": "Sutra de Amitabha", "bk_sub_amituo": "1 rollo", "bk_dizang": "Sutra de Ksitigarbha", "bk_sub_dizang": "13 capítulos", "bk_lengyan": "Sutra Shurangama", "bk_sub_lengyan": "10 rollos", "bk_guoyu": "Discursos de los Estados", "bk_sub_guoyu": "21 rollos", "bk_zhanguoce": "Estratagemas de los Reinos Combatientes", "bk_sub_zhanguoce": "33 libros", "bk_hanshu": "Libro de Han", "bk_sub_hanshu": "100 capítulos", "bk_houhanshu": "Libro de los Han Posteriores", "bk_sub_houhanshu": "120 rollos", "bk_sanguozhi": "Crónicas de los Tres Reinos", "bk_sub_sanguozhi": "65 rollos", "bk_zhenguan": "Lo esencial del gobierno de la era Zhenguan", "bk_sub_zhenguan": "10 rollos", "bk_xunzi": "Xunzi", "bk_sub_xunzi": "32 capítulos", "bk_jinsilu": "Reflexiones sobre lo cercano", "bk_sub_jinsilu": "14 rollos", "bk_hanfeizi": "Han Feizi", "bk_sub_hanfeizi": "55 capítulos", "bk_mozi": "Mozi", "bk_sub_mozi": "53 capítulos", "bk_lvshi": "Primaveras y otoños de Lü", "bk_sub_lvshi": "26 rollos", "bk_yanshi": "Instrucciones familiares de los Yan", "bk_sub_yanshi": "20 capítulos", "bk_shishuo": "Nuevos relatos del mundo", "bk_sub_shishuo": "36 secciones", "bk_caigentan": "Discurso de las raíces de verduras", "bk_sub_caigentan": "más de 300 máximas", "bk_sub_shiji": "130 rollos", "bk_sub_zizhi": "294 rollos", "bk_sub_sunzi": "13 capítulos", "g13": "Clásicos confucianos", "gdao": "Taoísmo", "gfo": "Budismo", "bk_sub_daxue": "Capítulo del Liji · uno de los Cuatro Libros", "bk_sub_zhongyong": "Capítulo del Liji · uno de los Cuatro Libros", "grp_main": "Línea principal", "grp_13": "Clásicos confucianos", "grp_13_p": "Los Cambios, las Analectas y Mencio figuran arriba.", "bk_shijing": "Libro de las Odas", "bk_shangshu": "Libro de los Documentos", "bk_zhouli": "Ritos de Zhou", "bk_yili": "Ceremonial", "bk_liji": "Libro de los Ritos", "bk_zuozhuan": "Tradición de Zuo", "bk_gongyang": "Comentario de Gongyang", "bk_guliang": "Comentario de Guliang", "bk_xiaojing": "Clásico de la piedad filial", "bk_erya": "Erya", "bk_sub_shijing": "305 poemas", "bk_sub_shangshu": "58 capítulos", "bk_sub_zhouli": "Seis ministerios", "bk_sub_yili": "17 capítulos", "bk_sub_liji": "49 capítulos", "bk_sub_zuozhuan": "Anales de 255 años", "bk_sub_gongyang": "Comentario de Primaveras y Otoños", "bk_sub_guliang": "Comentario de Primaveras y Otoños", "bk_sub_xiaojing": "18 capítulos", "bk_sub_erya": "19 capítulos", "shumu_title": "Libros", "shumu_sub": "Los clásicos palabra por palabra", "shumu_p": "Un libro cada vez, palabra por palabra.", "soon": "próximamente", "soon_line": "Daodejing y {n} más en preparación · lista completa ›", "bk_prog": "{done} / {total} capítulos", "bk_lunyu": "Las Analectas", "bk_daodejing": "Daodejing", "bk_xinjing": "Sutra del Corazón", "bk_zhouyi": "Libro de los Cambios", "bk_zhuangzi": "Zhuangzi", "bk_mengzi": "Mencio", "bk_chuanxilu": "Chuanxilu (Wang Yangming)", "bk_daxue": "El Gran Saber", "bk_zhongyong": "El Justo Medio", "bk_sub_lunyu": "20 libros · edición de Zhu Xi", "bk_sub_daodejing": "81 capítulos", "bk_sub_xinjing": "260 caracteres", "bk_sub_zhouyi": "64 hexagramas y las Diez Alas", "bk_sub_zhuangzi": "Capítulos interiores y selección", "bk_sub_mengzi": "7 libros", "bk_sub_chuanxilu": "Dichos recogidos", "off_t": "Sin conexión", "off_h": "Estás sin conexión", "off_p": "Las páginas que ya abriste se guardan en este dispositivo y se abren sin conexión. Abajo están los capítulos guardados; se actualizan al volver la red.", "off_none": "Aún no hay capítulos guardados. Abre algunos con conexión y aparecerán aquí.", "off_home": "Inicio", "zb_huang_meta2": "dinastía Liang · ed. japonesa de 1750 · juan {j}", "zb_scan2": "xilografía vol. {ce} p. {n}", "toc_wj": "aún no tratado", "yiwen": "Variantes", "yiwen_note": "Donde la edición base difiere del texto común; el original sigue la edición base.", "th_di": "Edición base", "th_tong": "Texto común", "th_shuo": "Nota", "foot_org": "Yikonglu (一孔录) · compilado de forma independiente, sin financiación institucional ni de fundaciones", "feed": "Suscribirse (RSS)", "zi_title": "Índice de pronunciación", "zi_sub": "Lecturas que sigue nuestra narración", "zi_p": "Nuestra narración sigue estas lecturas. Haz clic en un número de capítulo para abrirlo.", "th_ch": "Capítulo", "zi_link": "Índice de pronunciación", "ju_reads": "Lecturas: ", "kw_stats": "{n} correcciones registradas ({cats}); {m} señaladas por lectores.", "thanks_h": "Agradecimientos", "thanks_p": "Estos lectores han señalado nuestros errores, por orden del primer aviso:", "thanks_none": "Aún no hay correcciones de lectores. El primero en señalar un error figurará aquí.", "baihua": "Chino moderno", "baihua_note": "Versión en chino moderno según la lectura de Yikonglu.", "ju_copy": "Copiar la frase con la fuente", "ju_link": "Copiar el enlace de la frase", "ju_tip": "Toca una frase del original para copiarla con su fuente.",
   "zb_h": "Otros comentarios", "zb_note": "Nuestro texto base es el comentario de Zhu Xi (arriba). Aquí van otros comentarios en paralelo: de los antiguos, la primera frase del subcomentario y un enlace a la xilografía; de los modernos, una sola frase de traducción citada brevemente. Las notas «frente a Zhu Xi» son de Yikonglu.",
   "zb_huang_meta": "dinastía Liang · ed. Zhibuzu Zhai · juan {j}", "zb_scan": "xilografía p. {n}", "zb_yang_meta": "Zhonghua · moderno, cita breve", "zb_qian_meta": "moderno, cita breve",
   "zb_diff": "Frente a Zhu Xi", "th_zb": "Comentario", "th_key": "Punto", "th_kind": "Relación", "th_say": "Nota",
   "th_sure": "Certeza", "s_ding": "firme", "s_wen": "bastante firme", "s_yi": "dudoso", "k_same": "igual", "k_diff": "difiere", "k_add": "añade", "k_shade": "matiz", "k_word": "sentido de la palabra",
   "nf_h": "Página no encontrada", "nf_p": "Puede que el enlace esté mal escrito o que la página haya cambiado. Busca en el texto original o explora por libro."},
}
# 转载声明与出处标记（页底另起一行；关于页“转载与引用”一节）
REUSE_UI = {
 "zh-Hans": {"foot_reuse": "原文与古注为公版；一孔录写的白话、一孔之见、引文核对等文字按 <a href=\"https://creativecommons.org/licenses/by/4.0/deed.zh-hans\" rel=\"license noopener\" target=\"_blank\">CC BY 4.0</a> 许可：可以转载、改编，也可以商用，只须署名“一孔录 yikonglu.com”并附原链接。视频、配音、一孔录原创角色与插图保留权利，转载请先来信。<a href=\"{p}about.html#zhuanzai\">转载说明</a>",
  "about_h4": "转载与引用",
  "about_r1": "原文和古注（朱熹集注、皇侃义疏等古刻本）是公版，谁都可以用。",
  "about_r2": "一孔录写的文字，包括白话、一孔之见和读法、引文核对表、读音表、专题编排和译文，按 CC BY 4.0 许可：谁都可以转载、改编，也可以商用，只须署名“一孔录 yikonglu.com”、附原页链接、注明有没有改动。",
  "about_r3": "现代注本（杨伯峻、钱穆等）的引文版权归原作者和出版方，不在这个许可之内，本站只作短引。",
  "about_r4": "视频、配音、一孔录原创角色和插图保留权利，不在这个许可之内，转载请先来信。",
  "about_r5": "引一句时，点原文任一句，或在章页上选中白话、一孔之见等一段复制，复制出来就带着章号和网址，例如“——《论语》2.1 · 一孔录 https://yikonglu.com/lunyu/wei-zheng/1.html”，照这样贴出去就算署了名。原页图角上印着“一孔录”和卷页，转用时请保留。要成批转载，可以直接用<a href=\"{p}kaifang.html\">开放数据</a>。看到没署名的转载，或者照搬全站的网站，也请告诉我们：",
  "mirror_bar": "本页原载一孔录 yikonglu.com，最新版本和勘误请看原站", "mirror_go": "去原站"},
 "en": {"foot_reuse": "Original texts and old commentaries are public domain. Everything Yikonglu writes (plain renderings, our readings, citation checks) is licensed <a href=\"https://creativecommons.org/licenses/by/4.0/deed.en\" rel=\"license noopener\" target=\"_blank\">CC BY 4.0</a>: share, adapt and use it commercially, as long as you credit “Yikonglu yikonglu.com” with a link to the original page. Videos, narration, Yikonglu’s original characters and illustrations: all rights reserved; please write to us before reusing them. <a href=\"{p}about.html#zhuanzai\">Reuse guide</a>",
  "about_h4": "Reuse and citation",
  "about_r1": "The original texts and old commentaries (Zhu Xi, Huang Kan and other early printed editions) are public domain and free for anyone to use.",
  "about_r2": "Everything Yikonglu writes, including plain renderings, our own readings, citation tables, pronunciation tables, topic arrangements and translations, is licensed CC BY 4.0: anyone may share and adapt it, commercially too, as long as they credit “Yikonglu yikonglu.com”, link to the original page and say whether they changed it.",
  "about_r3": "Quotations from modern commentaries (Yang Bojun, Qian Mu and others) belong to their authors and publishers, are not covered by this license, and appear here only as short quotations.",
  "about_r4": "Videos, narration, Yikonglu’s original characters and illustrations are not covered by this license: all rights reserved; please write to us before reusing them.",
  "about_r5": "To quote a line, tap any sentence of the original, or select a passage on a chapter page and copy it: the copy carries its chapter number and address, and pasting it as is counts as credit. Page images carry “Yikonglu” and the volume and page in the corner; please keep that mark. For bulk reuse, use our <a href=\"{p}kaifang.html\">open data</a>. If you see an uncredited copy or a mirror of this site, please let us know:",
  "mirror_bar": "This page was first published on Yikonglu (yikonglu.com). See the original for the latest version and corrections.", "mirror_go": "Go to original"},
 "ja": {"foot_reuse": "原文と古注はパブリックドメインです。一孔録が書いた文章（現代語訳・一孔之見・引用照合）は <a href=\"https://creativecommons.org/licenses/by/4.0/deed.ja\" rel=\"license noopener\" target=\"_blank\">CC BY 4.0</a> で公開しています。「一孔録 yikonglu.com」と元ページへのリンクを明記すれば、転載・改変・商用利用ができます。<a href=\"{p}about.html#zhuanzai\">転載について</a>",
  "about_h4": "転載と引用",
  "about_r1": "原文と古注（朱熹集注、皇侃義疏などの古版本）はパブリックドメインで、どなたでも使えます。",
  "about_r2": "一孔録が書いた文章、すなわち現代語訳、一孔之見と読み方、引用照合表、読音表、専題の編成、翻訳は CC BY 4.0 です。「一孔録 yikonglu.com」の表示、元ページへのリンク、改変の有無の明記を条件に、どなたでも転載・改変でき、商用利用もできます。",
  "about_r3": "現代の注釈書（楊伯峻、銭穆など）からの引用の権利は著者と出版社にあり、このライセンスの対象外です。本サイトでは短い引用にとどめています。",
  "about_r4": "動画、ナレーション、作中の人物と挿絵はこのライセンスの対象外です。転用の前にご連絡ください。",
  "about_r5": "一文を引くときは、原文のどの文でもタップすればコピーに章番号とアドレスが付きます。そのまま貼れば出典表示になります。原頁画像の隅にある「一孔録」と巻・頁はそのまま残してください。まとめて転載するなら<a href=\"{p}kaifang.html\">オープンデータ</a>をお使いください。出典のない転載やサイト丸ごとのミラーを見つけたら、お知らせください：",
  "mirror_bar": "このページの初出は一孔録 yikonglu.com です。最新版と訂正は元サイトでご覧ください。", "mirror_go": "元サイトへ"},
 "ko": {"foot_reuse": "원문과 옛 주석은 퍼블릭 도메인입니다. 일공록이 쓴 글(번역·일공안·인용 대조)은 <a href=\"https://creativecommons.org/licenses/by/4.0/deed.ko\" rel=\"license noopener\" target=\"_blank\">CC BY 4.0</a> 라이선스입니다. “일공록 yikonglu.com”과 원래 페이지 링크만 밝히면 옮겨 싣고 고치고 상업적으로 써도 됩니다. <a href=\"{p}about.html#zhuanzai\">전재 안내</a>",
  "about_h4": "전재와 인용",
  "about_r1": "원문과 옛 주석(주희 집주, 황간 의소 등 옛 판본)은 퍼블릭 도메인이라 누구나 쓸 수 있습니다.",
  "about_r2": "일공록이 쓴 글, 곧 번역, 일공안과 읽기, 인용 대조표, 독음표, 전제 편성, 번역문은 CC BY 4.0 라이선스입니다. “일공록 yikonglu.com” 표기, 원래 페이지 링크, 수정 여부 표시만 지키면 누구나 옮겨 싣고 고칠 수 있으며 상업적 이용도 됩니다.",
  "about_r3": "현대 주석서(양보쥔, 첸무 등) 인용문의 권리는 저자와 출판사에 있어 이 라이선스에 포함되지 않으며, 이 사이트에서는 짧게 인용할 뿐입니다.",
  "about_r4": "영상, 내레이션, 작품 속 인물과 삽화는 이 라이선스에 포함되지 않습니다. 쓰시려면 먼저 연락해 주십시오.",
  "about_r5": "한 구절을 인용할 때는 원문의 아무 문장이나 누르면 장 번호와 주소가 붙어 복사됩니다. 그대로 붙이면 출처 표시가 됩니다. 원문 쪽 이미지 모서리의 “일공록”과 권·쪽은 지우지 말아 주십시오. 한꺼번에 옮기려면 <a href=\"{p}kaifang.html\">공개 데이터</a>를 쓰십시오. 출처 없는 전재나 사이트 전체를 베낀 미러를 보시면 알려 주십시오:",
  "mirror_bar": "이 페이지는 일공록 yikonglu.com에 처음 실렸습니다. 최신판과 정정은 원래 사이트에서 보십시오.", "mirror_go": "원래 사이트로"},
 "fr": {"foot_reuse": "Les textes originaux et les commentaires anciens sont dans le domaine public. Tout ce qu’écrit Yikonglu (traductions, nos lectures, vérifications de citations) est sous licence <a href=\"https://creativecommons.org/licenses/by/4.0/deed.fr\" rel=\"license noopener\" target=\"_blank\">CC BY 4.0</a> : reprise, adaptation et usage commercial permis, à condition de citer « Yikonglu yikonglu.com » avec un lien vers la page d’origine. <a href=\"{p}about.html#zhuanzai\">Conditions de reprise</a>",
  "about_h4": "Reprise et citation",
  "about_r1": "Les textes originaux et les commentaires anciens (Zhu Xi, Huang Kan et autres éditions anciennes) sont dans le domaine public : chacun peut les utiliser.",
  "about_r2": "Tout ce qu’écrit Yikonglu, traductions, nos propres lectures, tableaux de citations, tables de prononciation, organisation des thèmes, est sous licence CC BY 4.0 : chacun peut le reprendre et l’adapter, y compris à des fins commerciales, en citant « Yikonglu yikonglu.com », avec un lien vers la page d’origine et en indiquant les modifications.",
  "about_r3": "Les citations de commentaires modernes (Yang Bojun, Qian Mu, etc.) appartiennent à leurs auteurs et éditeurs, ne sont pas couvertes par cette licence et ne figurent ici qu’en courts extraits.",
  "about_r4": "Les vidéos, la narration, nos personnages et les illustrations ne sont pas couverts par cette licence ; écrivez-nous avant de les réutiliser.",
  "about_r5": "Pour citer une phrase, touchez-la dans le texte original : la copie porte le numéro du chapitre et l’adresse, et la coller telle quelle vaut mention de source. Les images de pages portent « Yikonglu » et le volume et la page dans le coin ; merci de garder cette marque. Pour une reprise en nombre, utilisez nos <a href=\"{p}kaifang.html\">données ouvertes</a>. Si vous voyez une copie sans mention de source ou un miroir de ce site, dites-le-nous :",
  "mirror_bar": "Cette page a d’abord été publiée sur Yikonglu (yikonglu.com). Voir l’original pour la dernière version et les corrections.", "mirror_go": "Voir l’original"},
 "es": {"foot_reuse": "Los textos originales y los comentarios antiguos son de dominio público. Todo lo que escribe Yikonglu (traducciones, nuestras lecturas, verificaciones de citas) tiene licencia <a href=\"https://creativecommons.org/licenses/by/4.0/deed.es\" rel=\"license noopener\" target=\"_blank\">CC BY 4.0</a>: puede compartirlo, adaptarlo y usarlo comercialmente citando «Yikonglu yikonglu.com» con un enlace a la página original. <a href=\"{p}about.html#zhuanzai\">Cómo reutilizar</a>",
  "about_h4": "Reutilización y cita",
  "about_r1": "Los textos originales y los comentarios antiguos (Zhu Xi, Huang Kan y otras ediciones antiguas) son de dominio público y cualquiera puede usarlos.",
  "about_r2": "Todo lo que escribe Yikonglu, incluidas traducciones, nuestras propias lecturas, tablas de citas, tablas de pronunciación, organización de los temas y versiones, tiene licencia CC BY 4.0: cualquiera puede compartirlo y adaptarlo, también con fines comerciales, citando «Yikonglu yikonglu.com», con enlace a la página original e indicando si hizo cambios.",
  "about_r3": "Las citas de comentarios modernos (Yang Bojun, Qian Mu y otros) pertenecen a sus autores y editoriales, no están cubiertas por esta licencia y aquí solo aparecen como citas breves.",
  "about_r4": "Los vídeos, la narración, nuestros personajes y las ilustraciones no están cubiertos por esta licencia; escríbanos antes de reutilizarlos.",
  "about_r5": "Para citar una frase, toque cualquier frase del original: la copia lleva el número de capítulo y la dirección, y pegarla tal cual ya cuenta como atribución. Las imágenes de página llevan «Yikonglu» y el volumen y la página en la esquina; por favor, conserve esa marca. Para reutilizar en bloque, use nuestros <a href=\"{p}kaifang.html\">datos abiertos</a>. Si ve una copia sin atribución o un espejo de este sitio, avísenos:",
  "mirror_bar": "Esta página se publicó primero en Yikonglu (yikonglu.com). Vea el original para la versión más reciente y las correcciones.", "mirror_go": "Ir al original"},
}
for _c, _d in REUSE_UI.items(): EXTRA_UI.setdefault(_c, {}).update(_d)
LC_UI = {  # 一页两层：上半给普通读者，下半给细读核对的读者
 "zh-Hans": {"ch_gist": "这一章讲什么", "ch_deep": "想深究？查证区", "ch_deep_note": "注家原话、不同版本、古书原页、读音和勘误都在这里，一条没删，点开才显示。", "ch_open_all": "全部展开", "ch_close_all": "全部收起",
   "cta_db_p": "《论语》年历：一天一课，365 课读完一部《论语》，年年同一天读同一章。PDF，能打印。", "cta_wen_p": "发现错处，写信告诉我们，勘误公开；想看下一本读什么书，也来信说。",
   "h_motto": "一章一章，把经典原文读明白。", "h_intro": "每章先给原文、白话和一句话读懂，配一段视频；想细读的，往下有注家原话、底本原页和公开勘误，句句可核。",
   "h_start": "今日共读一章", "h_latest": "最近公开讲读", "h_read": "读这一章", "h_recent": "最近讲的", "h_deep_h": "给研究者", "h_deep_p": "一孔录讲过的每一句，都能在这里核。"},
 "en": {"ch_gist": "What this chapter says", "ch_deep": "Close reading and checking", "ch_deep_note": "For readers who want to go deeper or check our work: key words in the commentary, what other commentators say, textual variants, the commentaries in their own words with facsimile pages, pronunciation and corrections. Tap a heading to open it.", "ch_open_all": "Open all", "ch_close_all": "Close all",
   "cta_db_p": "New: the whole Analects as one connected book, 498 chapters and 931 checked links. PDF in English, Japanese or Chinese.", "cta_wen_p": "Found a mistake? Write to us and we correct it in public. Tell us which book you would like us to read next, too.",
   "h_motto": "Reading the classics, one chapter at a time.", "h_intro": "Each chapter starts with the original, a plain rendering and a one-line summary, with a short video. Further down, for close readers: the commentators' own words, facsimile pages and a public errata log.",
   "h_start": "Today’s shared chapter", "h_latest": "Latest chapter", "h_read": "Read this chapter", "h_recent": "Recently read", "h_deep_h": "For researchers", "h_deep_p": "Every line Yikonglu has read aloud can be checked here."},
 "ja": {"ch_gist": "この章の要点", "ch_deep": "精読と確認", "ch_deep_note": "じっくり読みたい方、確かめたい方へ：注の要となる語、諸家の説、異文、各注釈の原文と底本の頁、読み方、正誤。見出しを押すと開きます。", "ch_open_all": "すべて開く", "ch_close_all": "すべて閉じる",
   "cta_db_p": "新刊『論語』AI再構築版：全498章を一つの網につなぎ、一つずつ原本の頁で確かめました。日本語版 PDF。", "cta_wen_p": "誤りを見つけたらメールでお知らせください。訂正はすべて公開します。次に読んでほしい本のご希望もどうぞ。",
   "h_motto": "一章ずつ、古典の原文を読み解く。", "h_intro": "各章はまず原文、現代語訳、一行の要点と短い動画から。その下に、精読する方のための注釈者の原文、底本の頁、公開の正誤表があります。",
   "h_start": "今日の共読の章", "h_latest": "最新の章", "h_read": "この章を読む", "h_recent": "最近読んだ章", "h_deep_h": "研究者の方へ", "h_deep_p": "一孔録が読み上げた一句一句を、ここで確かめられます。"},
 "ko": {"ch_gist": "이 장의 요지", "ch_deep": "깊이 읽기와 확인", "ch_deep_note": "더 깊이 읽거나 확인하려는 분께: 주석의 핵심어, 여러 주석가의 설, 이문, 각 주석의 원문과 저본 쪽, 독음, 정오. 제목을 누르면 펼쳐집니다.", "ch_open_all": "모두 펼치기", "ch_close_all": "모두 접기",
   "cta_db_p": "새로 나온 《논어》 AI 재구성판: 498장을 하나의 그물로 잇고 하나하나 원본 쪽과 대조했습니다. PDF(중국어·영어·일본어).", "cta_wen_p": "틀린 곳을 찾으면 메일로 알려 주세요. 정정은 모두 공개합니다. 다음에 읽었으면 하는 책도 알려 주세요.",
   "h_motto": "한 장씩, 고전 원문을 읽어 냅니다.", "h_intro": "각 장은 원문, 풀이, 한 줄 요지와 짧은 영상으로 시작합니다. 그 아래에는 깊이 읽는 분을 위한 주석가의 원문, 저본 쪽, 공개 정오표가 있습니다.",
   "h_start": "오늘 함께 읽는 장", "h_latest": "최신 장", "h_read": "이 장 읽기", "h_recent": "최근 읽은 장", "h_deep_h": "연구자께", "h_deep_p": "일공록이 읽은 모든 구절은 여기서 확인할 수 있습니다."},
 "fr": {"ch_gist": "Ce que dit ce chapitre", "ch_deep": "Lecture approfondie et vérification", "ch_deep_note": "Pour qui veut lire de près ou vérifier : mots clés du commentaire, avis des autres commentateurs, variantes, commentaires dans leurs propres mots avec les pages de l'édition, prononciation et errata. Touchez un titre pour l'ouvrir.", "ch_open_all": "Tout ouvrir", "ch_close_all": "Tout fermer",
   "cta_db_p": "Nouveau : les Entretiens entiers comme un seul livre relié, 498 chapitres et 931 liens vérifiés. PDF en chinois, anglais ou japonais.", "cta_wen_p": "Une erreur ? Écrivez-nous : chaque correction est publiée. Dites-nous aussi quel livre lire ensuite.",
   "h_motto": "Lire les classiques, un chapitre à la fois.", "h_intro": "Chaque chapitre commence par l'original, une traduction et un résumé en une ligne, avec une courte vidéo. Plus bas, pour les lecteurs attentifs : les mots mêmes des commentateurs, les pages de l'édition et un registre public d'errata.",
   "h_start": "Le chapitre du jour, ensemble", "h_latest": "Dernier chapitre", "h_read": "Lire ce chapitre", "h_recent": "Lus récemment", "h_deep_h": "Pour les chercheurs", "h_deep_p": "Chaque phrase lue par Yikonglu peut être vérifiée ici."},
 "es": {"ch_gist": "Qué dice este capítulo", "ch_deep": "Lectura detenida y comprobación", "ch_deep_note": "Para quien quiera leer a fondo o comprobar: palabras clave del comentario, otros comentaristas, variantes, los comentarios con sus propias palabras y las páginas de la edición, pronunciación y erratas. Toque un título para abrirlo.", "ch_open_all": "Abrir todo", "ch_close_all": "Cerrar todo",
   "cta_db_p": "Nuevo: las Analectas completas como un solo libro conectado, 498 capítulos y 931 vínculos verificados. PDF en chino, inglés o japonés.", "cta_wen_p": "¿Ha visto un error? Escríbanos: cada corrección se publica. Díganos también qué libro leer después.",
   "h_motto": "Leer los clásicos, capítulo a capítulo.", "h_intro": "Cada capítulo empieza con el original, una traducción y un resumen de una línea, con un vídeo breve. Más abajo, para lectores atentos: las palabras exactas de los comentaristas, las páginas de la edición y un registro público de erratas.",
   "h_start": "Capítulo compartido de hoy", "h_latest": "Último capítulo", "h_read": "Leer este capítulo", "h_recent": "Leídos recientemente", "h_deep_h": "Para investigadores", "h_deep_p": "Cada frase que Yikonglu ha leído se puede comprobar aquí."},
}
for _c, _d in LC_UI.items(): EXTRA_UI.setdefault(_c, {}).update(_d)
ZH_UI.update(EXTRA_UI["zh-Hans"])

# 第三批：版本说明（/banben/）。内容是中文底账，外文页照中文显示。
BANBEN = [
 ("zhuxi", "朱熹《论语集注》（宋）", [
   ("bb_base", "朱熹《论语集注》（《四部备要》本）。本站原文与注的底本，视频里的朱注原页也用这一本。"),
   ("bb_img", "Wikimedia Commons 上的公版影印扫描；本站“底本原页”是同一扫描压缩后的图。"),
   ("bb_page", "“原页 N”是扫描文件的第 N 页（从 1 起算），不是原书叶码。"),
   ("bb_lic", "原书是公版。原页图只作核对展示。"),
   ("bb_use", "每章原文、注里的关键字、引文逐条核对表都据此本；转述和原话分开标。")]),
 ("huangkan", "皇侃《论语义疏》（梁）", [
   ("bb_base", "卷一、二（学而至里仁）：知不足斋丛书第七集本《论语集解义疏》（题魏何晏集解、梁皇侃义疏）。书目著录的乾隆五十三年（1788）是序年，扫描的具体印次未定。卷三至卷十（公冶长至尧曰）：日本宽延三年（1750）根本逊志校正和刻本，早稻田大学图书馆藏，第 2 至 5 册。"),
   ("bb_img", '<a href="https://commons.wikimedia.org/wiki/File:SSID-13146346_%E7%9F%A5%E4%B8%8D%E8%B6%B3%E9%BD%8B_%E7%AC%AC7%E9%9B%86_%E8%AB%96%E8%AA%9E%E7%BE%A9%E7%96%8F%E6%95%98_%E5%8D%B71-2.pdf" target="_blank" rel="noopener">Wikimedia Commons 影印扫描</a>（共 164 页）；卷三起的和刻本是 <a href="https://commons.wikimedia.org/wiki/File:WUL-ro12_00916_%E8%AB%96%E8%AA%9E%E9%9B%86%E8%A7%A3%E7%BE%A9%E7%96%8F_2.pdf" target="_blank" rel="noopener">Wikimedia Commons 早稻田大学图书馆影印</a>（第 2 至 5 册各一个文件）。'),
   ("bb_page", "“原刻本扫描第 N 页”是该扫描文件的第 N 页（从 1 起算）；卷一第一叶正面是第 29 页，背面第 30 页，以下按版心正背推。和刻本写“第 M 册第 N 页”，是该册扫描文件的第 N 页（含封面，从 1 起算）。"),
   ("bb_lic", "公版。"),
   ("bb_use", "每章录疏文第一个完整释义单元，句读是一孔录加的；全文请点扫描页看原刻。还没对过扫描或把握“存疑”的章先不放。")]),
 ("heyan", "何晏《论语集解》（三国魏）", [
   ("bb_base", "清光绪十八年（1892）湖南宝庆务本书局重镌阮元本《论语注疏》所收《集解》。"),
   ("bb_img", "Wikimedia Commons 上的公版影印扫描，视频里“别家原页”用这一本。"),
   ("bb_page", "按扫描文件页（从 1 起算）。"),
   ("bb_lic", "公版。"),
   ("bb_use", "视频里讲到魏晋旧说时上原页；网站引文表里标“集解”的条目据此本。")]),
 ("yangbojun", "杨伯峻《论语译注》", [
   ("bb_base", "中华书局。"),
   ("bb_img", "不放书影。"),
   ("bb_lic", "在版权期。本站每章只短引一句译文，作“通行读法”对照，属适当引用；不收进开放数据。"),
   ("bb_use", "“各家注本”里的一句译文和“与朱注异同”表；异同说明是一孔录写的，不是原书文字。")]),
 ("qianmu", "钱穆《论语新解》", [
   ("bb_base", "通行本。"),
   ("bb_img", "不放书影。"),
   ("bb_lic", "在版权期。本站每章只短引一句，作通行读法对照，属适当引用；不收进开放数据。"),
   ("bb_use", "同上。")]),
 ("yikonglu", "一孔录自己的内容", [
   ("bb_base", "白话直译、“一孔这样读”、引文逐条核对表、读音表、勘误记录。"),
   ("bb_img", "—"),
   ("bb_page", "—"),
   ("bb_lic", '<a href="https://creativecommons.org/licenses/by/4.0/deed.zh-hans" target="_blank" rel="license noopener">CC BY 4.0</a>：可以转载、改编，也可以商用，只须署名“一孔录 yikonglu.com”并附原页链接。'),
   ("bb_use", '可在<a href="/kaifang.html">开放数据</a>按篇下载。')]),
]
# 书目：按传统类目分组、各类目内按传统次序排，不按我们开讲的顺序；已开讲的 live=True，其余暗着
BOOK_GROUPS = [
 ("g13", [("zhouyi", "周易"), ("shangshu", "尚书"), ("shijing", "诗经"), ("zhouli", "周礼"), ("yili", "仪礼"), ("liji", "礼记"), ("zuozhuan", "春秋左传"),
          ("gongyang", "春秋公羊传"), ("guliang", "春秋谷梁传"), ("lunyu", "论语"), ("xiaojing", "孝经"), ("jiayu", "孔子家语"), ("erya", "尔雅"), ("mengzi", "孟子"), ("daxue", "大学"), ("zhongyong", "中庸"), ("xunzi", "荀子"), ("jinsilu", "近思录"), ("chuanxilu", "传习录")]),  # 11-23 主人点卡：荀子、近思录、传习录从子部挪进儒家  # 11-23 主人：《大学》《中庸》朱子章句本单列，与论语、孟子并列；这一行改叫“儒家”
 ("gdao", [("daodejing", "道德经"), ("zhuangzi", "庄子"), ("liezi", "列子"), ("huainanzi", "淮南子"), ("yinfujing", "黄帝阴符经"), ("qingjingjing", "清静经"), ("baopuzi", "抱朴子"), ("ganyingpian", "太上感应篇")]),  # 11-13 主人定佛道两格补全
 ("gfo", [("xinjing", "心经"), ("jingang", "金刚经"), ("tanjing", "六祖坛经"), ("sishierzhang", "四十二章经"), ("baiyu", "百喻经"), ("weimojie", "维摩诘经"), ("fahua", "法华经"), ("amituo", "阿弥陀经"), ("dizang", "地藏经"), ("lengyan", "楞严经")]),
 ("gshi", [("guoyu", "国语"), ("zhanguoce", "战国策"), ("shiji", "史记"), ("hanshu", "汉书"), ("houhanshu", "后汉书"), ("sanguozhi", "三国志"), ("zizhi", "资治通鉴"), ("zhenguan", "贞观政要")]),  # 11-13 主人定史部、子部补全
 ("gzi", [("sunzi", "孙子兵法"), ("hanfeizi", "韩非子"), ("neijing", "黄帝内经"), ("mozi", "墨子"), ("lvshi", "吕氏春秋"), ("yanshi", "颜氏家训"), ("shishuo", "世说新语"), ("caigentan", "菜根谭")]),
 ("gxiao", [("shanhaijing", "山海经"), ("sanyan", "三言二拍"), ("sanguo", "三国演义"), ("shuihu", "水浒传"), ("xiyouji", "西游记"), ("jinpingmei", "金瓶梅"), ("dongzhou", "东周列国志"), ("liaozhai", "聊斋志异"), ("rulin", "儒林外史"), ("honglou", "红楼梦")]),  # 11-23 主人：古典小说纳入目标，先当视频选题库，首推《西游记》；书架先放书壳防忘
 ("gshiwen", [("chuci", "楚辞"), ("tangshi", "唐诗三百首"), ("guwen", "古文观止"), ("xixiang", "西厢记")]),  # 11-23 主人点卡：集部诗文先挂四壳；诗经仍在儒家
 ("gmeng", [("qianziwen", "千字文"), ("sanzijing", "三字经"), ("baijiaxing", "百家姓"), ("dizigui", "弟子规"), ("qianjiashi", "千家诗")]),  # 11-08 主人定《三字经》进一期（论语之后、道德经之前，约 30 集）；底本副本 数据/网站素材/_三字经/  # 子部：不好归类的书先收这里，按四库子部次序 儒家→兵家
]
# 11-21 主人：书架封面按学派分色，儒家仍墨绿；子部里儒家的书归儒，其余合成“诸子”一色；周易归儒（十三经之首）
BOOK_JIA = {**{sl: "dao" for sl, _ in BOOK_GROUPS[1][1]}, **{sl: "fo" for sl, _ in BOOK_GROUPS[2][1]}, **{sl: "shi" for sl, _ in BOOK_GROUPS[3][1]},
            **{sl: "zi" for sl in ("sunzi", "hanfeizi", "mozi", "lvshi", "shishuo", "caigentan", "neijing")}, **{sl: "zi" for g in [g for g in BOOK_GROUPS if g[0] in ("gxiao", "gshiwen")] for sl, _ in g[1]}}
BOOK_SUB = {"liji": [("daxue", "大学"), ("zhongyong", "中庸")]}  # 挂在某书底下的篇
LIVE_BOOKS = {"lunyu"}
# 专题闯关的页面脚本（关卡图、专题页进度条、跟着一个人读的进度）；读本机 yk_xd 里读过的章
QUEST_JS = """<script>(function(){var T=@QT@;
var seen=[];try{seen=((JSON.parse(localStorage.getItem("yk_xd")||"{}").b||{}).lunyu||{}).seen||[]}catch(e){}
var S={};seen.forEach(function(c){S[c]=1});function cs(el){try{return JSON.parse(el.getAttribute("data-cs"))}catch(e){return[]}}
function f(t,o){return t.replace(/\\{(\\w+)\\}/g,function(_,k){return o[k]})}
var a=0,b=0,u={},nx=null;document.querySelectorAll(".qn").forEach(function(li){var C=cs(li),x=C.filter(function(c){return S[c]}).length,p=C.length?x/C.length:0;
 li.style.setProperty("--p",(p*100).toFixed(1)+"%");if(x){li.classList.add("lit");a++;C.forEach(function(c){if(S[c])u[c]=1})}if(x&&x==C.length){li.classList.add("done");b++}else if(!nx)nx=li;
 var q=li.querySelector(".qc");if(q&&x)q.textContent=x+" / "+C.length});
if(nx){nx.classList.add("next");var tg=document.createElement("em");tg.className="qtag";tg.textContent=T.nx;nx.querySelector("a").appendChild(tg)}
var st=document.getElementById("qstat");if(st&&a)st.textContent=f(T.st,{a:a,b:b,c:Object.keys(u).length});
document.querySelectorAll(".qbar").forEach(function(qb){var C=cs(qb),x=C.filter(function(c){return S[c]}).length,n=C.length;qb.querySelector(".bar i").style.width=(n?x*100/n:0)+"%";
 if(x)qb.classList.add("lit");if(x==n&&n)qb.classList.add("done");var s=qb.querySelector(".qbs");if(x&&s)s.textContent=f(T.rd,{x:x,n:n})+(x==n?" · "+T.ok:"");
 var g=qb.querySelector(".qgo"),c0=null;document.querySelectorAll(".ztl li[data-c]").forEach(function(li){var c=li.getAttribute("data-c");if(S[c])li.classList.add("rd");else if(!c0&&!li.classList.contains("wj"))c0=li});
 if(!c0)c0=[].filter.call(document.querySelectorAll(".ztl li[data-c]"),function(li){return !S[li.getAttribute("data-c")]})[0];
 if(c0){var A=c0.querySelector("a");g.innerHTML='<a class="btn" href="'+A.getAttribute("href")+'">'+T.go+A.querySelector("em").textContent+" "+A.querySelector("b").textContent+" →</a>"}else g.textContent=T.all});
document.querySelectorAll(".gsroute[data-cs]").forEach(function(r){var C=cs(r),x=C.filter(function(c){return S[c]}).length;if(!x)return;var d=r.querySelector("div"),e=document.createElement("small");e.className="qr";e.textContent=f(T.rd,{x:x,n:C.length});d.appendChild(e);if(x==C.length)r.classList.add("done")})
})();</script>"""

# 闯关各语种界面字（11-13 主人：各语言功能尽量一致）。js：页面脚本用；lv 第几关、bar 本关说明、nx 下一关、ch 章数、intro 关卡图说明、note 进度说明
QUEST_TXT = {
 "zh-Hans": {"js": {"st": "已点亮 {a} 关 · 通关 {b} 关 · 读过其中 {c} 章", "nx": "下一关", "ok": "通关", "go": "接着闯：", "all": "本关已通。再读一遍，也算温故。", "rd": "已读 {x} / {n} 章", "st0": "从第一关开始"},
             "lv": "第 {k} 关", "bar": "本关 {n} 章：读过一章点亮，章章读过通关", "nx": "下一关", "ch": "{n} 章", "intro": "{n} 关，一关一个字。读过本关一章就点亮，章章读过就通关；从第一关“{f}”开始。", "note": "进度只记在这台设备上，一孔录无需登录，不取隐私。"},
 "zh-Hant": {"js": {"st": "已點亮 {a} 關 · 通關 {b} 關 · 讀過其中 {c} 章", "nx": "下一關", "ok": "通關", "go": "接著闖：", "all": "本關已通。再讀一遍，也算溫故。", "rd": "已讀 {x} / {n} 章", "st0": "從第一關開始"},
             "lv": "第 {k} 關", "bar": "本關 {n} 章：讀過一章點亮，章章讀過通關", "nx": "下一關", "ch": "{n} 章", "intro": "{n} 關，一關一個字。讀過本關一章就點亮，章章讀過就通關；從第一關「{f}」開始。", "note": "進度只記在這台裝置上，一孔錄無需登入，不取隱私。"},
 "en": {"js": {"st": "{a} levels lit · {b} cleared · {c} chapters read", "nx": "Next", "ok": "cleared", "go": "Continue: ", "all": "Level cleared. Reading it again still counts as review.", "rd": "{x} / {n} chapters read", "st0": "Start from level 1"},
        "lv": "Level {k}", "bar": "{n} chapters: read one to light it up, read them all to clear it", "nx": "Next level", "ch": "{n} ch.", "intro": "{n} levels, one character each. Read one chapter of a level to light it up; read every chapter to clear it. Start with level 1, “{f}”.", "note": "Progress is kept on this device only. No sign-in, no personal data."},
 "ja": {"js": {"st": "{a} 関点灯 · {b} 関突破 · うち {c} 章読了", "nx": "次の関", "ok": "突破", "go": "続きから：", "all": "この関は突破済み。もう一度読むのも温故です。", "rd": "{x} / {n} 章読了", "st0": "第一関から"},
        "lv": "第 {k} 関", "bar": "この関は {n} 章：一章読めば点灯、全章読めば突破", "nx": "次の関", "ch": "{n} 章", "intro": "全 {n} 関、一関一字。その関の章を一つ読めば点灯、全部読めば突破。第一関「{f}」から始めましょう。", "note": "進み具合はこの端末だけに保存されます。ログイン不要、個人情報は取りません。"},
 "ko": {"js": {"st": "{a}관 점등 · {b}관 통과 · 그중 {c}장 읽음", "nx": "다음 관", "ok": "통과", "go": "이어서: ", "all": "이 관은 통과했습니다. 다시 읽는 것도 온고입니다.", "rd": "{n}장 중 {x}장 읽음", "st0": "제1관부터"},
        "lv": "제{k}관", "bar": "이 관은 {n}장: 한 장 읽으면 점등, 모두 읽으면 통과", "nx": "다음 관", "ch": "{n}장", "intro": "{n}관, 한 관에 한 글자. 한 장을 읽으면 점등, 모든 장을 읽으면 통과. 제1관 “{f}”부터 시작하세요.", "note": "진행 상황은 이 기기에만 저장됩니다. 로그인도 개인정보도 필요 없습니다."},
 "fr": {"js": {"st": "{a} niveaux allumés · {b} réussis · {c} chapitres lus", "nx": "Suivant", "ok": "réussi", "go": "Continuer : ", "all": "Niveau réussi. Relire compte aussi comme révision.", "rd": "{x} / {n} chapitres lus", "st0": "Commencer au niveau 1"},
        "lv": "Niveau {k}", "bar": "{n} chapitres : lisez-en un pour l’allumer, tous pour le réussir", "nx": "Niveau suivant", "ch": "{n} ch.", "intro": "{n} niveaux, un caractère chacun. Un chapitre lu allume le niveau ; tous lus, il est réussi. Commencez par le niveau 1, « {f} ».", "note": "La progression reste sur cet appareil. Sans compte, sans données personnelles."},
 "es": {"js": {"st": "{a} niveles encendidos · {b} superados · {c} capítulos leídos", "nx": "Siguiente", "ok": "superado", "go": "Continuar: ", "all": "Nivel superado. Releer también cuenta como repaso.", "rd": "{x} / {n} capítulos leídos", "st0": "Empezar por el nivel 1"},
        "lv": "Nivel {k}", "bar": "{n} capítulos: lee uno para encenderlo, todos para superarlo", "nx": "Siguiente nivel", "ch": "{n} cap.", "intro": "{n} niveles, un carácter cada uno. Un capítulo leído enciende el nivel; todos leídos, lo superas. Empieza por el nivel 1, «{f}».", "note": "El progreso se guarda solo en este dispositivo. Sin registro, sin datos personales."},
 "de": {"js": {"st": "{a} Stufen erleuchtet · {b} geschafft · {c} Kapitel gelesen", "nx": "Weiter", "ok": "geschafft", "go": "Weiter mit: ", "all": "Stufe geschafft. Nochmals lesen ist Wiederholung.", "rd": "{x} / {n} Kapitel gelesen", "st0": "Mit Stufe 1 beginnen"},
        "lv": "Stufe {k}", "bar": "{n} Kapitel: eines lesen erleuchtet die Stufe, alle lesen schafft sie", "nx": "Nächste Stufe", "ch": "{n} Kap.", "intro": "{n} Stufen, je ein Schriftzeichen. Ein gelesenes Kapitel erleuchtet die Stufe, alle gelesen heißt geschafft. Beginne mit Stufe 1, „{f}“.", "note": "Der Fortschritt bleibt auf diesem Gerät. Keine Anmeldung, keine persönlichen Daten."},
 "vi": {"js": {"st": "Đã sáng {a} cửa · qua {b} cửa · đọc {c} chương", "nx": "Cửa tiếp", "ok": "đã qua", "go": "Đọc tiếp: ", "all": "Đã qua cửa này. Đọc lại cũng là ôn cố.", "rd": "Đã đọc {x} / {n} chương", "st0": "Bắt đầu từ cửa 1"},
        "lv": "Cửa {k}", "bar": "{n} chương: đọc một chương là sáng, đọc hết là qua cửa", "nx": "Cửa tiếp theo", "ch": "{n} chương", "intro": "{n} cửa, mỗi cửa một chữ. Đọc một chương là sáng cửa, đọc hết là qua cửa. Bắt đầu từ cửa 1, “{f}”.", "note": "Tiến độ chỉ lưu trên thiết bị này. Không cần đăng nhập, không lấy dữ liệu cá nhân."},
 "id": {"js": {"st": "{a} level menyala · {b} tuntas · {c} bab dibaca", "nx": "Berikutnya", "ok": "tuntas", "go": "Lanjut: ", "all": "Level tuntas. Membaca ulang juga terhitung mengulang.", "rd": "{x} / {n} bab dibaca", "st0": "Mulai dari level 1"},
        "lv": "Level {k}", "bar": "{n} bab: baca satu untuk menyalakan, baca semua untuk menuntaskan", "nx": "Level berikutnya", "ch": "{n} bab", "intro": "{n} level, satu aksara tiap level. Baca satu bab untuk menyalakan level, baca semua untuk menuntaskannya. Mulai dari level 1, “{f}”.", "note": "Progres hanya tersimpan di perangkat ini. Tanpa login, tanpa data pribadi."},
 "ru": {"js": {"st": "Зажжено уровней: {a} · пройдено: {b} · прочитано глав: {c}", "nx": "Дальше", "ok": "пройден", "go": "Продолжить: ", "all": "Уровень пройден. Перечитать — тоже повторение.", "rd": "Прочитано {x} из {n}", "st0": "Начните с уровня 1"},
        "lv": "Уровень {k}", "bar": "Глав: {n}. Прочтите одну — уровень зажжётся, все — пройден", "nx": "Следующий уровень", "ch": "гл.: {n}", "intro": "Уровней: {n}, по одному иероглифу. Прочитайте одну главу уровня — он зажжётся, все — пройден. Начните с уровня 1, «{f}».", "note": "Прогресс хранится только на этом устройстве. Без входа и личных данных."},
}
def quest_js(code):
    return QUEST_JS.replace("@QT@", json.dumps(QUEST_TXT.get(code, QUEST_TXT["en"])["js"], ensure_ascii=False))

SHOW_DRAFT = True  # “初稿改动”比例：首页小字与方法页
DRAFT_FILE = "/mnt/project-files/一孔学-内-自媒体/数据/搜索位次/初稿改动.json"
YXL_FILE = os.environ.get("YK_YXL_FILE") or "/mnt/project-files/一孔学-内-自媒体/数据/搜索位次/影响力.json"  # 一孔影响力（找到分），每天自动更新
YXL_WEEK_FILE = os.environ.get("YK_YXL_WEEK_FILE") or "/mnt/project-files/一孔学-内-自媒体/数据/搜索位次/最新.json"  # 本周日采（含没测完的平台）

def yxl_merge(y, w):
    """主人 11-12 定：日采结果上网站。影响力.json 只收测完的平台，本周没测完的（如 YouTube）从 最新.json 补上，注明已测几章；本周找到分按已有平台重算。"""
    if not y or not w or w.get("week") != (y.get("history") or [{}])[-1].get("week"): return y
    y = json.loads(json.dumps(y)); P = w.get("platforms", {}); n = w.get("chapters")
    have = {p["key"] for p in y.get("platforms", [])}
    for k, v in P.items():
        if "." in k: continue
        subs = [x for kk, x in P.items() if kk.startswith(k + ".")]
        meas = max((x.get("measured") or 0) for x in subs) if subs else None
        done = all(x.get("complete", True) for x in subs)
        if k in have:
            for p in y["platforms"]:
                if p["key"] == k: p["measured"] = meas
            continue
        if v.get("score") is None: continue
        y["platforms"].append({"key": k, "name": v["name"], "score": v["score"], "share": v.get("share"), "measured": meas, "partial": not done})
    sc = [p["score"] for p in y["platforms"] if p.get("score") is not None]
    if sc:
        y["score"] = round(sum(sc) / len(sc), 1)
        y["history"][-1]["score"] = y["score"]
        shs = [p["share"] for p in y["platforms"] if p.get("share") is not None]
        y["share"] = round(sum(shs) / len(shs), 2) if shs else None
        y["history"][-1]["share"] = y["share"]
    y["chapters"] = n or y.get("chapters")
    if w.get("books"): y["books"] = w["books"]  # 按书分（主人 11-14）：本周日采里已算好
    try:  # 日采每天写 最新.json，更新日期取它（北京日期）
        t = datetime.datetime.fromtimestamp(os.path.getmtime(YXL_WEEK_FILE), datetime.timezone(datetime.timedelta(hours=8)))
        y["updated"] = max(y.get("updated") or "", t.date().isoformat())
    except OSError: pass
    return y
FANGFA = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fangfa.json"), encoding="utf-8"))  # 核验方法页七语文字
def _ct_num():  # 错误记录＝错题本里“### CT-”标题数；自动检查＝zicha.py 的 CHECKS 项数。读不到就不显示
    d = "/mnt/project-files/一孔学-内-自媒体/规范/错题本"
    try:
        import ast
        n1 = sum(1 for ln in open(os.path.join(d, "错题本.md"), encoding="utf-8") if ln.startswith("### CT-"))
        n2 = next(len(x.value.elts) for x in ast.walk(ast.parse(open(os.path.join(d, "zicha.py"), encoding="utf-8").read())) if isinstance(x, ast.Assign) and any(getattr(t, "id", "") == "CHECKS" for t in x.targets))
        return (n1, n2)
    except Exception as e:
        print("错误记录、自动检查数读不到：", e); return (0, 0)
CT_NUM = _ct_num()
KAIFANG = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "kaifang.json"), encoding="utf-8"))  # 开放数据页：开放与不开放的分界（七语）
WEN = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "wen.json"), encoding="utf-8"))  # 问一孔页（七语）
EPIS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "episodes.json"), encoding="utf-8"))
ZT_DIR = os.path.join("/mnt/project-files/一孔学-内-自媒体/数据/网站素材", "_专题")  # 专题表.json：一专题一页、页内按书分段
def load_zhuanti():
    f = os.path.join(ZT_DIR, "专题表.json")
    if os.path.exists(f): return json.load(open(f, encoding="utf-8"))["topics"]
    return [{"slug": a, "name": b, "intro": "", "books": {"lunyu": {"terms": c, "intro": d}}} for a, b, c, d in ZHUANTI]
# 旧专题表（只论语）；现在只在 专题表.json 缺席时用
ZHUANTI = [
 ("ren", "仁", ["仁"], "“仁”是《论语》里分量最重的一个字。孔子从不给它下一句定义，总是对不同的人、在不同的处境里说怎么做。朱熹说“仁者，爱之理，心之德也”。"),
 ("xiao", "孝", ["孝"], "《论语》里问孝的人很多，孔子按各人的毛病答，所以同一个问题有好几种答法。朱熹注“善事父母为孝”。"),
 ("li", "礼", ["礼"], "“礼”在《论语》里既是祭祀、朝聘这些具体仪节，也是待人处事的分寸。朱熹说礼是“天理之节文，人事之仪则”。"),
 ("junzi", "君子", ["君子"], "“君子”本来指有位的人，孔子多用来说有德的人，常和“小人”对着讲。朱熹注“君子，成德之名”。"),
 ("xue", "学", ["学"], "《论语》开篇就是“学而时习之”。朱熹说“学之为言效也”：学是照着做，不只是读书。"),
 ("xin", "信", ["信"], "“信”有说话算数和取信于人两层。朱熹注“以实之谓信”，又说“信，约信也”。"),
 ("zheng", "政", ["政"], "孔子论政，常把政令刑罚和德礼对着讲，落点在治理者自己。朱熹注“政之为言正也”。"),
 ("le", "乐", ["乐"], "“乐”有两个读音：读 yuè 是礼乐的乐，读 lè 是快乐的乐。这里两种都收，各章怎么读见该章读音表。"),
 ("you", "友", ["友", "朋"], "交友在《论语》里是修身的一部分：曾子每天问自己“与朋友交而不信乎”，孔子说“无友不如己者”。这里收“友”“朋”两个字。"),
 ("ming", "命", ["命"], "“命”有天命、命令、寿命几层意思。孔子自述“五十而知天命”，朱熹解天命为“天道之流行而赋于物者”。"),
]

def seo_head(text, n=22):
    """给标题用的首句：去掉“子曰：”“子贡问曰：”一类引导语，按句末标点取句，不够 8 字就再取一句，最长 n 字（主人 11-07 定：标题写读者会搜的话）。"""
    t = re.sub(r"^[^：，。]{1,12}[曰云]：", "", text.strip())
    s = ""
    for m in re.finditer(r"[^。？！]+[。？！]?[”’]?", t):
        s += m.group(0)
        if len(s) >= 8: break
    s = s.strip() or t
    s = s if len(s) <= n else s[:n - 1] + "…"
    # 11-27 大学中庸修改单 X23：删了说话人留下的前引号、截断留下的半个引号，补齐或去掉，不让标题引号不配对
    for a, b in (("“", "”"), ("‘", "’")):
        while s.count(a) > s.count(b):
            if s.startswith(a): s = s[1:]
            else: s += b
        while s.count(b) > s.count(a) and s.startswith(b): s = s[1:]
    return s

YKCITE = '<p class="ykcite"><button type="button" onclick="var s=this.closest(\'.ykan\'),t=s.querySelector(\'p\').textContent,u=location.origin+location.pathname+\'#ykan\',b=this,d=function(){b.textContent=\'已复制\';setTimeout(function(){b.textContent=\'引用这段一孔之见\'},1200)};var q=document.querySelector(\'blockquote[data-short]\');t=q&&q.dataset.short?t+\'——\'+q.dataset.src+\' \'+q.dataset.short:t+\'——\'+document.querySelector(\'h1\').textContent+\'，一孔录 \'+u;navigator.clipboard?navigator.clipboard.writeText(t).then(d):prompt(\'\',t)">引用这段一孔之见</button></p>'
# 书页观感（11-13 主人：从书架点进去，章页跟着书的逻辑）：书目录、篇目录、章页头部放一册小书封；本篇章节读过的打勾；篇卡显示“你读过几章”
PIAN_UI = {"zh-Hans": ("从第一章读起", "上一篇", "下一篇", "全书目录"), "zh-Hant": ("从第一章读起", "上一篇", "下一篇", "全书目录"),
           "en": ("Start from the beginning", "Previous", "Next", "All parts"), "ja": ("最初から読む", "前へ", "次へ", "全体の目次")}
def pian_layer(L, P, write, urls, base, bkname, items, first_url, mk_page, cover=""):
    """11-19 主人定：书页只放篇卡，各篇一页列章（照论语）。items：[(slug, 篇名, 小字, 章目录 html, 篇前说明 html)]；返回书页上的篇卡 html。"""
    U = PIAN_UI.get(L.code, PIAN_UI["en"])
    for i, (sl, nm, sub, ol, note) in enumerate(items):
        pv = items[i - 1] if i else None; nx = items[i + 1] if i + 1 < len(items) else None
        nav = '<p class="pnav">' + (f'<a href="{P}{base}/{pv[0]}/">‹ {U[1]} · {esc(pv[1])}</a>' if pv else "") + f'<a href="{P}{base}/">{U[3]}</a>' + (f'<a href="{P}{base}/{nx[0]}/">{U[2]} · {esc(nx[1])} ›</a>' if nx else "") + "</p>"
        body = f'''<div class="chhead bk"><div class="wrap">{cover}<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}{base}/">{esc(bkname)}</a></p>
<h1><span class="no">{esc(sub)}</span>{esc(nm)}</h1></div></div>
<main class="wrap narrow">{note}{ol}{nav}</main>'''
        mk_page(sl, nm, body)
    cards = '<div class="pcards lyp">' + "".join(f'<a class="pcard" href="{P}{base}/{sl}/"><b>{esc(nm)}</b><em>{esc(sub)}</em></a>' for sl, nm, sub, ol, note in items) + "</div>"
    return f'<p class="pgo"><a class="go" href="{first_url}">{U[0]} ›</a></p>' + cards

def mcv(P, qian="", big=False, book="lunyu", name="论语"):
    return f'<a class="mcv{" big" if big else ""}" href="{P}{book}/" aria-label="{name}"><span class="qian{" l5" if len(qian) >= 5 else (" l4" if len(qian) == 4 else "")}">{qian or name}</span></a>'
BOOK_JS = """<script>(function(){document.querySelectorAll("aside li[data-c]").forEach(function(li){try{if(localStorage.getItem("ykl_done_"+li.getAttribute("data-c")))li.classList.add("rd")}catch(e){}});
var s=[];try{s=((JSON.parse(localStorage.getItem("yk_xd")||"{}").b||{}).lunyu||{}).seen||[]}catch(e){return}if(!s.length)return;
var S={},P={};s.forEach(function(c){S[c]=1;var p=String(c).split(".")[0];P[p]=(P[p]||0)+1});
var H=/Hant/.test(document.documentElement.lang),Z=/^zh/.test(document.documentElement.lang);
document.querySelectorAll(".pcard[data-p]").forEach(function(a){var n=P[a.getAttribute("data-p")];if(!n)return;a.classList.add("rd");if(!Z)return;var e=document.createElement("em");e.className="mine";e.textContent=(H?"你讀過 ":"你读过 ")+n+" 章";a.appendChild(e)})})();</script>"""
FROM_JS = """<script>(function(){var q=new URLSearchParams(location.search),f=(q.get('from')||'').toLowerCase();if(!f)return;window.ykFrom=f;
var V={yt:'YouTube',bili:'哔哩哔哩',dy:'抖音',ks:'快手',sph:'视频号'},T={xhs:'小红书',pod:'播客',gzh:'公众号',zhihu:'知乎',bjh:'百家号',tt:'头条'},nm=V[f]||T[f];
try{q.delete('from');history.replaceState(null,'',location.pathname+(q.toString()?'?'+q:'')+location.hash)}catch(e){}
if(!nm)return;try{if(sessionStorage.getItem('yk_from'))return;sessionStorage.setItem('yk_from',f)}catch(e){}
var H=document.querySelector('.chhead .wrap');if(!H)return;var d=document.createElement('p');d.className='fromtip';var m,go=null;
if(V[f]){m='从'+nm+'过来的？片里讲的原文都在下面，点任何一句，原页上那几列就框出来；朱注和各家说法在“细读与核对”。'}
else if(f==='xhs'){m='从小红书过来的？这一章可以一键做成带原文底纹的分享图，存下来就能发。';go=['生成卡片',function(){var p=document.querySelector('.shpanel');if(!p)return;if(p.hidden)p.previousElementSibling.click();var b=p.querySelector('[data-p=card]');if(b)b.click()}]}
else if(f==='pod'){m='从播客过来的？按原文上方的“音”，可以边听原文朗读边看原页。';go=['听原文',function(){var b=document.querySelector('.ldbtn');if(b){b.scrollIntoView({block:'center',behavior:'smooth'});b.click()}}]}
else{m='从'+nm+'过来的？这里有原文、原页和一孔之见，每条引文都标了底本页码，点句就能核。'}
d.textContent=m;if(go){var a=document.createElement('button');a.type='button';a.textContent=go[0];a.onclick=go[1];d.appendChild(a)}
var x=document.createElement('button');x.type='button';x.className='fx';x.setAttribute('aria-label','关闭');x.textContent='×';x.onclick=function(){d.remove()};d.appendChild(x);H.appendChild(d)})();</script>"""
def seo_q(text):  # 问句用的短首句：第一个分句，≤12 字
    return re.split(r"[，。？！；：]", seo_head(text, 40))[0][:12]

def bh_of(rows, sents, text):
    """逐句白话：按 _逐句 的 bh 归到页面的句（几行并成一句的，bh 记在头一行）。连起来不等于整章白话，就整章不挂；个别句整章白话没单译的，留空。"""
    out = []; i = 0
    for x in sents:
        t = ""; b = ""
        while i < len(rows) and len(t) < len(x): t += rows[i]["yw"]; b += rows[i].get("bh") or ""; i += 1
        out.append(b)
    return out if i == len(rows) and any(out) and "".join(out) == (text or "").replace("\n", "") else [""] * len(sents)


YIBTN = '<button type="button" class="yibtn" aria-pressed="false" title="每句下面显示白话">译</button>'


def split_ju(text):
    """原文按句切：句末是 。？！ 或其后紧跟的引号。"""
    out = re.findall(r"[^。？！]+[。？！]+[”’」』]*|[^。？！]+$", text)
    return [x for x in out if x.strip()]

def parse_zhuben(d):
    """读注本索引 CSV，返回 {章号: {"huang": {...}, "yang": {...}, "qian": {...}}}。"""
    out = {}
    if not os.path.isdir(d): return out
    def rows(prefix):
        """同一家的多份 CSV（分篇交、v1/v2）合起来：版本号小的先读，大的覆盖；同版本按文件名。空行（暂停未核）不覆盖。"""
        ver = lambda f: (int((re.search(r"-v(\d+)", f) or [0, 0])[1]), f)
        out_ = {}
        for f in sorted((x for x in glob.glob(os.path.join(d, prefix + "-*逐章*.csv")) if "映射" not in x), key=ver):
            for r in csv.DictReader(open(f, encoding="utf-8-sig")):
                if r.get("章号"): out_[r["章号"].strip()] = r
        return list(out_.values())
    CN = "一二三四五六七八九十"
    for r in rows("皇疏"):
        t = (r.get("义疏首句") or "").strip().replace("其其孝悌者也", "其，其孝悌者也")  # 11-03 核收意见：疏先单释“其”字
        sure = (r.get("把握") or "").strip()
        if not t or not r.get("义疏首句PDF页") or sure == "存疑" or re.search(r"待(核|复核|二次|校字|补)|暂停", r.get("状态") or ""): continue  # 宁缺：存疑、待复核的不上
        p = int(r["章号"].split(".")[0]); j = (r.get("卷") or "").strip()
        if j.isdigit(): j = CN[int(j) - 1] if int(j) <= 10 else j
        ed = "zbz" if p <= 4 else "wk"  # 知不足斋本只有卷一二（学而至里仁）；公冶长起用 1750 年和刻本
        ce = {5: 2, 6: 2, 7: 2, 8: 2, 9: 3, 10: 3, 11: 3, 12: 3, 13: 4, 14: 4, 15: 4, 16: 4}.get(p, 5)
        out.setdefault(r["章号"], {})["huang"] = {"text": t, "juan": j, "page": r["义疏首句PDF页"].strip(), "leaf": r.get("章首叶面", ""), "ed": ed, "ce": ce}
    pageref = re.compile(r"[^。；]*书\s*\d+(?:[—-]\d+)?页（PDF[^）]*）[。；]?|（PDF[^）]*）")
    for key, prefix in (("yang", "杨伯峻"), ("qian", "钱穆")):
        for r in rows(prefix):
            cmp_ = pageref.sub("", r["与朱注比较"]).replace("。；", "；").strip().rstrip("；")
            mm = re.match(r"^[杨钱]\d+\.\d+：", cmp_)  # 朱注一章并杨本多章：“杨5.1：同解：……；杨5.2：……”，按第一段判类，说明保留全文
            pre = cmp_[mm.end():] if mm else None
            m = re.match(r"^([^：]{1,8})：(.*)$", pre if pre is not None else cmp_)
            head, body = (m.group(1), m.group(2)) if m else ("", cmp_)
            if pre is not None: body = cmp_
            META = {"同解": "k_same", "同旨": "k_same", "同解为主": "k_same", "主旨相近": "k_same", "同一方向": "k_same", "同属至、正之解": "k_same",
                    "异读": "k_diff", "异读（人物）": "k_diff", "名物异读": "k_diff", "数量差异": "k_diff",
                    "补充阐释": "k_add", "补充": "k_add", "同解而有扩展": "k_add",
                    "有轻重差别": "k_shade", "主取不同": "k_shade", "解释重心不同": "k_shade", "解法有别": "k_shade", "同旨而申说不同": "k_shade", "字义范围不同": "k_word0"}
            kind = META.get(head)
            mx = re.match(r"^(.*?)(字|的)?(主取|主训|读义|解释重心|解释|重心|侧重|方向|指向|句法取向|所责|所承|所问|所叹焦点|名物|身份|事迹|范围|语气与章旨|语气|指涉|句读|句义|义|器具解释|历史指称|章旨|经文选择|文字句读|取义)?(不同|有别|相反|相异|略异|异解|有异读|有异)$", head) if head and not kind else None
            if mx:  # 钱本元判断如“怨的方向不同”“里字主取不同”：关键字取前面的字，类别按轻重
                kind = "k_shade" if (mx.group(4) == "略异" or (mx.group(3) or "") in ("侧重", "重心", "解释重心")) else "k_diff"
                head_is_word = True; head = mx.group(1) if 0 < len(mx.group(1)) <= 6 else ""
                if not head: head_is_word = False
            if mx: pass
            elif kind == "k_word0": kind, head_is_word = "k_word", False
            else: head_is_word = bool(head and not kind)
            if head and not kind: kind = "k_word"
            if not head: kind = "k_same" if "同" in cmp_[:4] else "k_diff"
            if not r.get("译文一句", "").strip(): continue  # 重出省译的章不放
            src_ch = (r.get("引句实际来源章") or "").strip()
            if src_ch and src_ch != r["章号"].strip(): continue  # 重出章借用别章译句的不放，免得张冠李戴
            out.setdefault(r["章号"], {})[key] = {"text": r["译文一句"].strip(), "key": head if head_is_word else "", "kind": kind, "say": body if head else cmp_, "sure": {"定": "s_ding", "较稳": "s_wen", "存疑": "s_yi"}.get((r.get("把握") or "").strip(), "")}
    return out

_WJP = {}
def wj_pages():  # 原页 jpg 尺寸（未讲章原页同屏用）；只读文件头
    if not _WJP and getattr(ZJ, "YDIR", None):
        from PIL import Image
        for f in os.listdir(ZJ.YDIR):
            if f.endswith(".jpg"):
                w, h = Image.open(os.path.join(ZJ.YDIR, f)).size; _WJP[f[:-4]] = {"w": w, "h": h}
    return _WJP

def esc(s): return html.escape(s, quote=True)

def wj_title(text, n=1):
    """未讲章没有标题：取原文开头一句（去掉“子曰：”之类），最多 14 字。开头的说话人（“曾子曰”）同“子曰”一样省掉；n 为再多接几句。"""
    t = re.sub(r"^(子|孔子)曰[：；]", "", text)
    seg = [x for x in re.split(r"[，。？！；：]", t) if x]
    while len(seg) > 1 and seg[0].endswith("曰"): seg = seg[1:]  # “曾子曰”这类说话人和“子曰”一样省掉
    k = 1
    while k < len(seg) and len("".join(seg[:k])) < 2: k += 1
    e = min(len(seg), k + n - 1)
    while e < len(seg) and seg[e - 1].endswith("曰"): e += 1
    return "".join(seg[:e])[:14]

_WJT = {}
def wj_titles(qw):
    """全书未讲章标题：同一篇里撞名的，逐句往后接到分得开为止。"""
    if id(qw) in _WJT: return _WJT[id(qw)]
    out = {c: wj_title(v["text"]) for c, v in qw.items()}
    for n in range(2, 6):
        seen = {}
        for c, t in out.items(): seen.setdefault((c.split(".")[0], t), []).append(c)
        dup = [c for v in seen.values() if len(v) > 1 for c in v]
        if not dup: break
        for c in dup: out[c] = wj_title(qw[c]["text"], n)
    _WJT[id(qw)] = out
    return out

def cpbtn(L, text, link, link_only=False):
    """复制按钮：data-t 是要复制的引文（空则只复制链接）。"""
    sep = "，" if L.code.startswith("zh") else ", "
    b = "" if link_only else f'<button class="cp" data-t="{esc(text + sep + link)}">{L.t("cp_entry")}</button>'
    return b + f'<button class="cp" data-t="{esc(link)}">{L.t("cp_link")}</button>'

def clean(text):
    text = re.sub(r"（[^（）]*(待核|书里)[^（）]*）", "", text)  # 11-23 挑错 C04：先去整个带待核的括号，免得剩一个“）”
    text = re.sub(r"[^。；]*【[^】]*待核[^】]*】[。；，]?", "", text).lstrip("，；")  # 整句带【待核】的不上（C01：不留开头的逗号）
    parts = [p for p in re.split(r"(?<=[，；])", text) if "待核" not in p]
    text = "".join(parts).strip()
    text = re.sub(r"^（标题问）", "", text)
    text = text.replace("照今：", "放到今天：").replace("片里", "这里")
    text = re.sub(r"【[^】]*】", "", text)
    return text.rstrip("；，").strip()

NEIBU_DING = re.compile(r"主人\s*\d{1,2}-\d{1,2}\s*定")  # 内部“谁哪天定的”不上页面，只留定下的结论

def parse_zhaji(path):
    out, cur = {}, None
    for line in open(path, encoding="utf-8"):
        line = NEIBU_DING.sub("", line.rstrip("\n"))
        m = re.match(r"^### \S+ (\d+\.\d+) (.+)$", line)
        if m:
            cur = {"no": m.group(1), "title": re.sub(r"（[^）]*(?:章号|底本|为准|待核|待定)[^）]*）", "", m.group(2)).strip(), "fields": {}, "tags": []}  # 11-13 主人：编辑注记（如“朱注本章号以底本为准”）不进对外章名
            out[cur["no"]] = cur
            continue
        if not cur: continue
        if line.startswith("集："):
            t = re.search(r"标签：(.*)$", line)
            if t: cur["tags"] = [x.lstrip("#") for x in t.group(1).split() if x.startswith("#")]
            continue
        if line.startswith("- 讲稿：未写稿"): cur["nogao"] = True  # 11-17 阳货 17.13 起、微子、子张、尧曰：还没写讲稿，据原页写
        m = re.match(r"^- ([^：]+)：(.*)$", line)
        if m and m.group(1) in {f[0] for f in FIELDS}:
            v = re.sub(r"[，；]?(?:主人|小编)(?:选|定)前(?:先)?照朱注", "", NEIBU_ZHU.sub("", clean(m.group(2)))).strip()  # 11-17 札记里“主人定前照朱注”这类编辑话不上网站  # 11-15 主人：札记里给做片看的备注（“（标题、封面问）”“（本集只上朱注）”）不上网站
            if v and not v.startswith("这里只取") and not (m.group(1) == "常见读法" and v.startswith("无（重出")): cur["fields"][m.group(1)] = v  # 12-03 挑错 E05：重出章“无（重出……）”不出常见理解栏
    return out

NEIBU_ZHU = re.compile(r"（[^（）]{0,16}(?:标题|封面|片头|片尾|短片|本集|本片|这集|下集|插科|字幕|镜头|主人|小编)[^（）]{0,16}）")

def quotes(s):
    return re.sub(r"“([^”]+)”", r'<span class="q">“\1”</span>', esc(s).replace("&quot;", '"'))

def md_tables(lines, start_pat):
    rows, on, intable = [], False, False
    for l in lines:
        if re.match(r"^## ", l):
            if on and rows: break
            on = bool(re.match(start_pat, l)); continue
        if not on: continue
        if l.startswith("|"):
            cells = [c.strip() for c in l.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", c) for c in cells): intable = True; continue
            if intable: rows.append(cells)
        elif intable and rows and not l.strip(): break
    return rows

CN = {"一":1,"二":2,"三":3,"四":4,"五":5,"六":6,"七":7,"八":8,"九":9,"十":10}
def cn2int(t):
    t = t.strip()
    if t.isdigit(): return int(t)
    if "十" in t:
        a, b = t.split("十", 1)
        return (CN[a] if a else 1) * 10 + (CN[b] if b else 0)
    return CN[t]

def cn_chs(s):  # 稿里节题的章号：“三十八至四十”“三十、三十一”“一、二” → [38, 39, 40] 等
    out = []
    for part in s.split("、"):
        if "至" in part:
            a, b = part.split("至", 1); out += list(range(cn2int(a), cn2int(b) + 1))
        else: out.append(cn2int(part))
    return out
PIAN_NUM = {v[0]: k for k, v in PIAN.items()}

def pdf_pages(page):  # “PDF084—085”这类跨页范围展开成各页
    out = []
    for a, b in re.findall(r"PDF0*(\d+)(?:\s*[—–-]\s*(?:PDF)?0*(\d+))?", page):
        a = int(a); b = int(b) if b else a
        out += [str(n) for n in range(a, b + 1)] if a <= b <= a + 3 else [str(a)]
    return out

_ZJC = {}
_zj_norm = lambda t: re.sub(r"[，。？！：；、“”‘’《》〈〉（）()\s「」『』·…—\-]", "", t)
def _zj_corpus(c):
    """某章 _逐句 里全部朱注原话（去标点），给引文认章用。"""
    if c not in _ZJC:
        try: _ZJC[c] = _zj_norm("".join(z[0] for x in json.load(open(os.path.join(GAO_DIR, "_逐句", c + ".json"), encoding="utf-8")).get("句", []) for z in (x.get("zhu") or [])))
        except Exception: _ZJC[c] = ""
    return _ZJC[c]
_QWA = {}
def _qw_all():  # 全书 498 章原文（未讲章也有），给引文认章用
    if not _QWA:
        _f = sorted(glob.glob(os.path.join(YW_DIR, "论语原文-集注分章-v*.json")))
        if _f: _QWA.update(json.load(open(_f[-1], encoding="utf-8")))
    return _QWA
def parse_gao(path, yw):
    L = NEIBU_DING.sub("", open(path, encoding="utf-8").read().replace("\r", "")).split("\n")
    kmap, cur, khead = {}, None, {}
    for l in L:
        m = re.match(r"^### (?:篇题；)?第([〇一二三四五六七八九十百至、]+)[章节]", l)  # 11-16：《乡党》稿按“第N节”分（朱熹十七节）
        if m: cur = m.group(0)
        if re.match(r"^### (开场|片尾)", l): cur = None
        k = re.match(r"^\*\*(K\d+)", l)
        if k and cur and "引子" not in l:
            kmap[k.group(1)] = cur  # 下篇引子不算本章
            kh = re.search(r"第([〇一二三四五六七八九十百]+)章", l.split("**")[1] if l.count("**") >= 2 else l)
            if kh: khead[k.group(1)] = kh.group(1)  # 11-23：合讲一节里，K 段段头写明“第十章”的，引文就归那一章
    pnum = next((v for k2, v in PIAN_NUM.items() if k2 in os.path.basename(path)), None)
    out = {}
    sec2ch = {sec: [f"{pnum}.{n}" for n in cn_chs(re.match(r'^### (?:篇题；)?第([〇一二三四五六七八九十百至、]+)[章节]', sec).group(1))] for sec in set(kmap.values())} if pnum else {}
    HAN = lambda t: set(re.sub(r"[^\u3400-\u9fff]", "", t)) - set("之也者而其不以为于曰子乎矣焉则所")
    def pick(cs, text):  # 合讲一节：引文挂到字面最贴的那一章（数相同字），并列取前一章
        if len(cs) == 1: return cs[0]
        fr = [_zj_norm(f) for f in re.split(r"……|…|；", INTERNAL.sub("", text))]; fr = [f for f in fr if len(f) >= 4]
        sc = {c: sum(1 for f in fr if f in _zj_corpus(c)) for c in cs}  # 11-23 主人点卡：先看引文片段落在哪一章的逐句朱注里（原先只比经文字面，13.6—15.38 挂错 44 条）
        if fr and max(sc.values()) > 0: return max(cs, key=lambda c: (sc[c], -cs.index(c)))
        h = HAN(text)
        return max(cs, key=lambda c: (len(h & HAN(yw.get(c, ""))), -cs.index(c)))
    for row in md_tables(L, r"^## 引文取处"):
        if len(row) < 4: continue
        k, text, src, page = row[:4]
        km = re.match(r"\s*(K\d+)", k); cs = sec2ch.get(kmap.get(km.group(1) if km else k))
        if cs and km and km.group(1) in khead and pnum:
            _kc = [f"{pnum}.{n}" for n in cn_chs(khead[km.group(1)])]
            if len(_kc) == 1 and _kc[0] in cs: cs = _kc
        if cs and ("待核" in page or "待核" in text):
            HD_DAIHE.setdefault(pick(cs, text), set()).add(INTERNAL.sub("", text).strip("；; "))
        if not cs or "待核" in page or "待核" in text: continue
        if src == "经文":
            if re.search(r"（\d+\.\d+", text): continue  # 11-23：别章经文只并排一闪（如 1.16 的“人不知而不愠（1.1 经文）”），不算本章经文页
            for c in cs: out.setdefault(c, {"cites": [], "reads": []}).setdefault("qw_pages", []).extend(pdf_pages(page))
            continue
        c = pick(cs, text)
        para = bool(re.search(r"（[^（）]*(转述)[^（）]*）", text)) and not re.search(r"只原样念|前半转述|前后转述", text)
        text = INTERNAL.sub("", text).strip("；; ")
        if not text: continue
        pages = pdf_pages(page)
        other = ""
        if pages and re.search(r"何晏|集解|刘宝楠|正义|皇侃|邢昺|示儿编", src):  # 11-23：别家书的页码不是朱注本页码，不链朱注原页，写进“另本”
            other = re.sub(r"（[^（）]*）|\*\*", "", src).split("所记")[0] + f' 第 {"、".join(pages)} 页'; pages = []
        if not pages:
            m = re.search(r"核到（([^（）]*)", page)
            other = m.group(1).split("，")[0].split("；")[0] if m else ""
        parts = [(c, text)]
        if len(cs) > 1 and "；" in text:  # 11-23：合讲一节里一行引文跨了两章的注（如“居谓意所便安处也；危高峻也……”），按分号逐段认章，认不出的段跟前一段
            segs = [x for x in text.split("；") if x.strip()]; last = None; grp = []
            for g in segs:
                fr = [_zj_norm(f) for f in re.split(r"……|…", g)]; fr = [f for f in fr if len(f) >= 4]
                sc = {cc: sum(1 for f in fr if f in _zj_corpus(cc)) for cc in cs}
                gc = max(cs, key=lambda cc: (sc[cc], -cs.index(cc))) if fr and max(sc.values()) > 0 else None
                if gc is None:  # 逐句朱注里找不到的段（底稿异文，如 15.39“善恶邪正之异/之类”）：段首的词出现在哪章经文就挂哪章，都没有才跟前一段
                    _h = _zj_norm(g)[:2]; _hc = [cc for cc in cs if len(_h) == 2 and _h in _zj_norm(yw.get(cc) or _qw_all().get(cc, {}).get("text", ""))]
                    gc = _hc[0] if len(_hc) == 1 else (last or c)
                if grp and grp[-1][0] == gc: grp[-1][1].append(g)
                else: grp.append((gc, [g]))
                last = gc
            if len(grp) > 1: parts = [(gc, "；".join(gs)) for gc, gs in grp]
        for c, text in parts:
            out.setdefault(c, {"cites": [], "reads": []})["cites"].append({"text": text, "src": re.sub(r"（Codex[^（）]*）", "", src.replace("**", "")), "pages": pages, "para": para, "other": other})
    for row in md_tables(L, r"^## 读音"):
        if len(row) < 3: continue
        zi, pos, du = row[:3]
        if "见注" in du: continue
        for c in dict.fromkeys(c for cs in sec2ch.values() for c in cs):
            if c in yw and pos and any(x and x in yw[c] for x in pos.split("、")):
                r = out.setdefault(c, {"cites": [], "reads": []})["reads"]
                pc = "、".join(x for x in pos.split("、") if x and (x in yw[c] or _zj_norm(x) in _zj_corpus(c))) or pos  # 11-23 挑错 B03：合讲一节的读音行只留本章原文、本章朱注里有的词
                if (zi, pc) not in [(a["zi"], a["pos"]) for a in r]:
                    r.append({"zi": zi, "pos": pc, "du": du})
    return out

KW_BOOKS = (("资治通鉴", "资治通鉴"), ("唐诗", "唐诗三百首"), ("千家诗", "千家诗"), ("古文观止", "古文观止"), ("百家姓", "百家姓"), ("千字文", "千字文"), ("论语", "论语"), ("学而", "论语"), ("为政", "论语"), ("孟子", "孟子"), ("道德经", "道德经"), ("周易", "周易"), ("三字经", "三字经"),
            ("大学", "大学中庸"), ("中庸", "大学中庸"), ("孙子", "孙子兵法"), ("心经", "心经"))
def kw_book(r):
    """12-11 勘误页按书筛：从“出处”“范围”两栏认书名，认不出的归“其他”。"""
    s = r[1] + " " + r[2]
    return next((b for k, b in KW_BOOKS if k in s), "其他")
KW_FILTER_JS = """<script>(function(){var L=document.getElementById('kwall');if(!L)return;var q=document.getElementById('kwq'),n=document.getElementById('kwcount'),S={b:'',t:'',r:''},I=[].slice.call(L.children);
function go(){var w=(q.value||'').trim(),c=0;I.forEach(function(x){var ok=(!S.b||x.dataset.b===S.b)&&(!S.t||x.dataset.t===S.t)&&(!S.r||x.dataset.r==='1')&&(!w||x.textContent.indexOf(w)>=0);x.hidden=!ok;if(ok)c++});n.textContent=(S.b||S.t||S.r||w)?'筛出 '+c+' 条（共 '+I.length+' 条）':'共 '+I.length+' 条，按日期倒排';
var p=new URLSearchParams();if(S.b)p.set('b',S.b);if(S.t)p.set('t',S.t);if(S.r)p.set('r','1');if(w)p.set('q',w);var s=p.toString();try{history.replaceState(null,'',location.pathname+(s?'?'+s:'')+location.hash)}catch(e){}}
function mark(){document.querySelectorAll('.kwchips button').forEach(function(x){var k=x.dataset.k,v=k==='r'?'1':x.dataset.v;x.classList.toggle('on',S[k]!==''&&S[k]===v)})}
document.querySelectorAll('.kwchips button').forEach(function(b){b.addEventListener('click',function(){var k=b.dataset.k,v=k==='r'?'1':b.dataset.v;S[k]=S[k]===v?'':v;mark();go()})});
var u=new URLSearchParams(location.search);S.b=u.get('b')||'';S.t=u.get('t')||'';S.r=u.get('r')?'1':'';if(u.get('q'))q.value=u.get('q');mark();
q.addEventListener('input',go);var h=location.hash.slice(1);if(h){var t=document.getElementById(h);if(t&&t.hidden===false)t.scrollIntoView()}go()})();</script>"""
def kanwu_rss(kw, DOMAIN):
    """12-11 勘误订阅源 /kanwu.xml：最近 50 条，每条链到勘误页锚点。"""
    from email.utils import format_datetime
    import datetime as _dt
    it = []
    for i, r in list(enumerate(kw, 1))[::-1][:50]:
        d = format_datetime(_dt.datetime.strptime(r[0], "%Y-%m-%d").replace(tzinfo=_dt.timezone(_dt.timedelta(hours=8))))
        it.append(f"<item><title>{esc(r[0] + ' ' + r[2] + '（' + r[3] + '）')}</title><link>{DOMAIN}/kanwu.html#kw-{i}</link><guid isPermaLink=\"false\">yikonglu-kanwu-{i}</guid><pubDate>{d}</pubDate>"
                  f"<description>{esc('原来：' + r[4] + '；改为：' + r[5] + ('；依据：' + r[6] if r[6] else '') + '；勘误者：' + kw_who(r))}</description></item>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>一孔录公开勘误</title>'
            f'<link>{DOMAIN}/kanwu.html</link><description>一孔录讲错、录错的地方，改了就记在这里，旧记录不删。</description><language>zh-cn</language>' + "".join(it) + "</channel></rss>\n")

KW_ACT = ('<p class="kwact"><a class="btn" id="kwmail" href="#kw-mail">写信报错</a> <a class="btn ghost" href="/kanwu.xml">订阅勘误（RSS）</a></p>'
          '<script>(function(){var a=document.getElementById("kwmail");if(a)a.href="mai"+"lto:"+["yikonglu","99"].join("")+String.fromCharCode(64)+["gmail","com"].join(".")+"?subject="+encodeURIComponent("一孔录报错")+"&body="+encodeURIComponent("哪本书、哪一章（或网址）：\\n原句：\\n我认为错在：\\n依据（书名、版本、页码）：\\n愿意署的网名（不填就不署）：\\n")})()</script>')
def kw_reader(r): return "读者" in r[7] or "来信" in r[7]  # 12-13：读者来信也算
KW_CAT = {"自查": "一孔录自查", "一孔录自查": "一孔录自查", "补挑错复核": "一孔录复核", "主人亲听": "一孔录自查", "读者挑错": "读者指出", "读者挑错与自查": "读者指出", "来信指出": "读者来信"}
def kw_who(r): return KW_CAT.get(r[7].strip(), r[7])  # 12-13：勘误者栏是类别，对外只出这几种说法；别的才当网名  # 12-11：勘误者栏写“读者挑错”等才算读者报的；“补挑错复核”“主人亲听”是自查
def kw_zongzhang():
    """12-11 主人点卡“改成只标实质”：读音按规则批量修正（代码修正、批量补注）不逐句标，勘误页记一行总账。数据 _通鉴/勘误逐句-读音总账.tsv。"""
    import csv
    p = os.path.join(os.path.dirname(KANWU_DEFAULT), "网站素材", "_通鉴", "勘误逐句-读音总账.tsv")
    if not os.path.exists(p): return ""
    from collections import Counter
    c = Counter(r[0] for r in list(csv.reader(open(p, encoding="utf-8"), delimiter="\t"))[1:] if r)
    if not c: return ""
    seg = "、".join(f"{int(d[5:7])} 月 {int(d[8:10])} 日 {n:,} 处" for d, n in sorted(c.items()))
    return (f'<p class="kwstats">《资治通鉴》读音按规则批量修正（读音程序修正、整批补注与统一读法），共 {sum(c.values()):,} 处：{seg}。'
            '这些不在段页逐句标“改”，各批的说明见下面同日的读音条。</p>')
def kw_line(kw, P):
    """12-11 主人点卡勘误改版（甲）：首页首屏一行。数字口径：读者报错、核实后改的在前，自查的另计。"""
    nr = sum(1 for r in kw if kw_reader(r)); last = max(r[0] for r in kw)
    return (f'<p class="kwline"><a href="{P}kanwu.html">错了公开改</a>：读者报错、核实后改正 <b>{nr}</b> 条，自查改正 {len(kw) - nr} 条，'
            f'最近一次 {int(last[5:7])} 月 {int(last[8:10])} 日 · <a href="{P}kanwu.html">看勘误 ›</a></p>')
def parse_kanwu(path):
    rows = []
    if not os.path.exists(path): return rows
    for l in open(path, encoding="utf-8"):
        if l.startswith("|") and not l.startswith("| 日期") and not re.match(r"^\|[-| ]+\|$", l.strip()):
            c = [x.strip() for x in l.strip().strip("|").split("|")]
            if len(c) >= 7 and re.match(r"\d{4}-\d{2}-\d{2}", c[0]):
                r = [x.replace("线程", "") for x in c[:8]] + [""] * (8 - len(c[:8]))
                if not r[7] or r[7] in ("—", "-", "自查", "一孔录"): r[7] = "一孔录自查"
                rows.append(r)
    return rows

_FAM = {"sc": "Noto+Serif+SC", "jp": "Noto+Serif+JP", "kr": "Noto+Serif+KR", "la": "Noto+Serif"}
def head_fonts(code):
    """11-15 主人“过”：各语种只拉自己用得上的字体（原先每页都拉中日韩西四族，中文页白拉日韩）。"""
    fs = ["jp", "sc", "la"] if code == "ja" else ["kr", "sc", "la"] if code == "ko" else ["sc", "la"]
    q = "&".join(f"family={_FAM[f]}:wght@400;600;900" for f in fs)
    return ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            f'<link href="https://fonts.googleapis.com/css2?{q}&display=swap" rel="stylesheet" media="print" onload="this.media=\'all\'">')
HEAD_FONTS = head_fonts("zh-Hans")
MAIL = '<picture class="mail"><source srcset="/assets/mail-dark.png" media="(prefers-color-scheme:dark)"><img src="/assets/mail.png" alt="email (image)" width="211" height="26"></picture>'
HF_DATASET = "https://huggingface.co/datasets/yikonglu/lunyu"  # 11-27 主人建的 Hugging Face 数据集（与 /data/ 同一份）
LINKS_DOI = "10.5281/zenodo.24581318"  # 12-09 第四版 4.1 勘误本版 DOI 10.5281/zenodo.24993702（第四版 24993045）；11-27 星图连线表线程发布：《论语》可核连线表总 DOI（总指最新版；第二版本版 DOI 10.5281/zenodo.24582279）；对外只说明引条数可核，对读不算
LINKS_DS_ZH = (f'<p><b>一孔录可核连线表</b>（2026-12-09 第四版 4.1 勘误）：两张表共 293 条，其中明引 217 条可核，每条写明引用的原话和两端底本页码。一张以《论语》为中心（263 条：《孟子》《道德经》《周易》《三字经》《中庸》等书与注家明引《论语》187 条、书内互见 44 条、同问异答 32 条）；一张是书间明引（30 条，《孟子》《大学》《中庸》《周易》《三字经》彼此之间）。'
               f'下载：<a href="{HF_DATASET}/tree/main" rel="noopener" target="_blank">Hugging Face（lunyu-links.csv／json、shujian-links.csv／json、方法说明）</a>；'
               f'DOI：<a href="https://doi.org/{LINKS_DOI}" rel="noopener" target="_blank">{LINKS_DOI}</a>（总指最新版）。</p>'
               f'<p class="note">引用格式：一孔录. 一孔录可核连线表（2026-12-09 第四版 4.1 勘误）[DS]. Zenodo, 2026. https://doi.org/{LINKS_DOI}</p>')
# 12-25 主人点卡“出网站入口文案，交网站线程”：智器古籍错法评测题库（Zenodo 25622750）。只给入口，题目答案不在站上铺开；留存的 32 题不公开，别拷进仓库
PINGCE_DOI, PINGCE_V1 = "10.5281/zenodo.25622749", "10.5281/zenodo.25622750"  # 总 DOI（指最新版）、v1 本版
PINGCE_ZH = (f'<p id="pingce"><b>智器古籍错法评测题库</b>（2026-12-25 第一版）：智器讲古书，常在哪几处出错？这份题库把错处分成九种，如说话人张冠李戴、把别书的话当成《论语》、只引半句、编造页码、读错字音，公开 32 题，每题附参考答案、判分要点和依据。《论语》题写明底本卷叶与扫描页码，可以翻原页核对。您可以拿它考一考自己常用的智器。'
             f'下载：DOI：<a href="https://doi.org/{PINGCE_DOI}" rel="noopener" target="_blank">{PINGCE_DOI}</a>（总指最新版）。</p>'
             f'<p class="note">引用格式：一孔录. 一孔录 智器古籍错法评测题库 v1（公开半）[DS]. Zenodo, 2026. <a href="https://doi.org/{PINGCE_V1}" rel="noopener" target="_blank">https://doi.org/{PINGCE_V1}</a></p>')
LINKS_DS_EN = (f'<p><b>Yikonglu verifiable links table</b> (2026-12-09, fourth release, v4.1 erratum): two tables, 293 links in all, 217 of them explicit quotations, each with the quoted words and the base-text pages at both ends. The Analects table has 263 (187 explicit quotations of the Analects in other classics and commentaries, 44 internal cross-references, 32 same-question pairs); the between-books table has 30 explicit quotations among the Mencius, the Great Learning, the Doctrine of the Mean, the Book of Changes and the Three Character Classic. '
               f'Download on <a href="{HF_DATASET}/tree/main" rel="noopener" target="_blank">Hugging Face</a> (lunyu-links.csv/json, shujian-links.csv/json); DOI <a href="https://doi.org/{LINKS_DOI}" rel="noopener" target="_blank">{LINKS_DOI}</a> (always resolves to the latest release).</p>')
# 12-09 智器线程：六本书各有 Zenodo 单书记录（主人已发布）与 HF 数据集；开放数据页各列一行
SHU_DS = [("论语", "Analects", "lunyu", "24993806", "498 章"), ("孟子", "Mencius", "mengzi", "24993814", "260 章"), ("道德经", "Daodejing", "daodejing", "24993830", "81 章"),
          ("三字经", "Three Character Classic", "sanzijing", "24993800", "38 讲（全书 39 讲，第 18 讲“画一条轴”是串讲，没有原文）"), ("大学中庸", "Great Learning and Doctrine of the Mean", "daxue-zhongyong", "24993834", "44 章"), ("周易", "Book of Changes", "zhouyi", "24993840", "101 章（64 卦＋系辞以下 37 章）")]
# 12-14 全站审查第三批 E06：各书一览（开放数据页、接入页同一张表），书数不再单写“六部”“七部”；DOI 取 SHU_DS，英文检索看 DDJ_TR/SZJ_TR，连接器看 MCP_BOOKS
MCP_BOOKS = ["论语", "孟子", "道德经", "三字经", "大学", "中庸", "周易"]
SHU10 = [("论语", "lunyu/"), ("孟子", "mengzi/"), ("大学", "daxue/"), ("中庸", "zhongyong/"), ("道德经", "daodejing/"), ("三字经", "sanzijing/"), ("周易", "zhouyi/"), ("孙子兵法", "sunzi/"), ("心经", "xinjing/"), ("资治通鉴", "tongjian/"), ("诗经", "shijing/"), ("唐诗三百首", "tangshi300/"), ("千家诗", "qianjiashi/"), ("古文观止", "guwenguanzhi/"), ("百家姓", "baijiaxing/"), ("千字文", "qianziwen/")]
def shu_matrix(P):
    doi = {}
    for a, b, h, d, n in SHU_DS:
        for x in (["大学", "中庸"] if a == "大学中庸" else [a]): doi[x] = d
    en = {"论语"} | ({"道德经"} if "en" in DDJ_TR else set()) | ({"三字经"} if "en" in SZJ_TR else set())
    ok, no = "✓", '<span class="mute">暂无</span>'
    rows = "".join(f'<tr><th scope="row"><a href="{P}{u}">《{a}》</a></th><td data-h="在线读">{ok}</td><td data-h="可检索">中文{"、英文" if a in en else ""}</td>'
                   f'<td data-h="下载数据">{(f"<a href=\"https://doi.org/10.5281/zenodo.{doi[a]}\" rel=\"noopener\" target=\"_blank\">DOI</a>") if a in doi else no}</td>'
                   f'<td data-h="连接器">{ok if a in MCP_BOOKS else no}</td></tr>' for a, u in SHU10)
    return (f'<h2 id="gshu">各书一览</h2><p class="note">共 {len(SHU10)} 部：都能在线读、能用中文检索；有逐章数据（DOI）的 {len(doi)} 部，连接器能查的 {len(MCP_BOOKS)} 部。</p>'
            f'<div class="tw"><table class="zitab mrec"><thead><tr><th>书</th><th>在线读</th><th>可检索</th><th>下载数据</th><th>连接器</th></tr></thead><tbody>{rows}</tbody></table></div>')
def shu_ds_html(zh):
    r = "".join(f'<tr><td>{"《" + a + "》" if zh else b}</td><td>{n if zh else n.split(" ")[0]}</td><td><a href="https://doi.org/10.5281/zenodo.{d}" rel="noopener" target="_blank">10.5281/zenodo.{d}</a></td><td><a href="https://huggingface.co/datasets/yikonglu/{h}" rel="noopener" target="_blank">yikonglu/{h}</a></td></tr>' for a, b, h, d, n in SHU_DS)
    hd = ("<h2>各书逐章数据</h2><p>下表列了 DOI 的书各有一份逐章数据（每本书能读、能查、能下载到哪一步，见上面的“各书一览”）：原文、分句、白话、注家引文及其底本页码、原页图地址，CC BY 4.0。每一行一个 DOI（《大学》《中庸》合用一个），学术引用可引到具体某本书。</p>", "书", "章数", "Zenodo DOI", "Hugging Face") if zh else ("<h2>Per-book chapter data</h2><p>Each book listed below has its own chapter-by-chapter dataset (text, sentences, modern Chinese rendering, commentary quotations with base-edition pages, page-scan URLs; CC BY 4.0), with its own DOI.</p>", "Book", "Chapters", "Zenodo DOI", "Hugging Face")
    return f'{hd[0]}<div class="tw"><table class="zitab"><thead><tr><th>{hd[1]}</th><th>{hd[2]}</th><th>{hd[3]}</th><th>{hd[4]}</th></tr></thead><tbody>{r}</tbody></table></div>'
SAME_AS = ["https://www.youtube.com/@yikonglu", "https://x.com/yikonglu", "https://ko-fi.com/yikonglu", HF_DATASET]  # 各平台账号另由 PLAT_LINKS 补进（见 main 里的首页 Organization）
# 一孔之见署名短答（智器引用，主人 11-08 定）：落点（片里落点）作首句结论，第二句说与通行读法差在哪；素材只取札记里已有的“片里落点”“常见读法”“字眼”，不另编。
YKAN = {  # 主人 11-09 晚：署名只写“一孔之见”，不带括号解释（解释在方法页、关于页）。语种: (署名开头, 常见读法是陈述时, 常见读法里自带引号时, 常见读法是问句时, 朱注依据句开头)
 "zh": ("一孔之见：", "通行说法多是“{c}”，一孔的落点不在这里。", "通行说法多是：{c}；一孔的落点不在这里。", "常有人问“{c}”，上面是一孔的回答。", "朱注原话："),
 "en": ("Yikonglu's reading: ", "The common view is “{c}”; Yikonglu's reading puts the weight elsewhere.", "The common view: {c}. Yikonglu's reading puts the weight elsewhere.", "A common question is “{c}” — the line above is Yikonglu's answer.", "Zhu Xi's commentary: "),
 "ja": ("一孔之見：", "よくある読みは「{c}」。一孔録の読みの重心はそこにない。", "よくある読み：{c}。一孔録の読みの重心はそこにない。", "よく出る問いは「{c}」。上がその一孔録の答え。", "朱注の原文："),
 "ko": ("일공안: ", "흔한 읽기는 “{c}”이지만, 일공록의 읽기는 무게를 다른 데 둔다.", "흔한 읽기: {c}. 일공록의 읽기는 무게를 다른 데 둔다.", "흔히 “{c}”라고 묻는데, 위가 일공록의 답이다.", "주희 주석 원문: "),
 "fr": ("Lecture de Yikonglu : ", "La lecture courante dit « {c} » ; Yikonglu place l'accent ailleurs.", "Lecture courante : {c}. Yikonglu place l'accent ailleurs.", "On demande souvent « {c} » ; ce qui précède est la réponse de Yikonglu.", "Commentaire de Zhu Xi : "),
 "es": ("Lectura de Yikonglu: ", "La lectura habitual dice «{c}»; Yikonglu pone el peso en otro lugar.", "Lectura habitual: {c}. Yikonglu pone el peso en otro lugar.", "Se pregunta a menudo «{c}»; lo anterior es la respuesta de Yikonglu.", "Comentario de Zhu Xi: "),
 "de": ("Yikonglus Lesart: ", "Die übliche Lesart sagt „{c}“; Yikonglu legt das Gewicht anderswohin.", "Übliche Lesart: {c}. Yikonglu legt das Gewicht anderswohin.", "Oft wird gefragt: „{c}“ – oben steht Yikonglus Antwort.", "Zhu Xis Kommentar: "),
 "vi": ("Cách đọc của Yikonglu: ", "Cách hiểu thường gặp là “{c}”; Yikonglu đặt trọng tâm ở chỗ khác.", "Cách hiểu thường gặp: {c}. Yikonglu đặt trọng tâm ở chỗ khác.", "Người ta hay hỏi “{c}”; câu trên là câu trả lời của Yikonglu.", "Lời chú của Chu Hi: "),
 "id": ("Bacaan Yikonglu: ", "Bacaan umum mengatakan “{c}”; Yikonglu menaruh bobotnya di tempat lain.", "Bacaan umum: {c}. Yikonglu menaruh bobotnya di tempat lain.", "Orang sering bertanya “{c}”; kalimat di atas adalah jawaban Yikonglu.", "Komentar Zhu Xi: "),
 "ru": ("Прочтение Yikonglu: ", "Обычное прочтение — «{c}»; Yikonglu ставит акцент иначе.", "Обычное прочтение: {c}. Yikonglu ставит акцент иначе.", "Часто спрашивают: «{c}»; выше — ответ Yikonglu.", "Комментарий Чжу Си: "),
}
_ykn = os.path.join(HERE, "yikong_lunyu.json")
YKNEW = json.load(open(_ykn, encoding="utf-8")) if os.path.exists(_ykn) else {}  # 12-27 主人点定的论语新稿 {章: 文}：中文页整则用它，不再拼“常有人问……”；外文页仍用译过的旧短答
YKNEW_L = {l_: json.load(open(f_, encoding="utf-8")) for l_ in ("en", "ja") if os.path.exists(f_ := os.path.join(HERE, f"yikong_lunyu-{l_}.json"))}  # 12-27 英日新译 {章: 文}，整则替换
YK_OLD_TR = False  # 12-27 韩法西德越印尼俄七种的旧译跟中文新稿对不上，不显示，改出中文新稿；旧译留在 i18n/<语种>.json，要开回来改成 True
YKAN_LEN = {"zh": (60, 120), "ja": (60, 130), "ko": (70, 160)}  # 其他语种按 (150, 330) 字母算
_QO, _QC = "“‘「『«„（(《", "”’」』»“）)》"
def qsplit(t, seps):
    """按分隔符切，引号和括号里面不切（12-27 挑错：朱注引文曾被切断半句，引号不闭合）。"""
    out, cur, dep, i, dq = [], "", 0, 0, False
    while i < len(t):
        sp = next((x for x in seps if t.startswith(x, i)), None)
        if sp and dep == 0 and not dq: out.append(cur); cur = ""; i += len(sp); continue
        ch = t[i]
        if ch == '"': dq = not dq
        elif ch in "“‘「『«（(《": dep += 1
        elif ch in "”」』»）)》" or (ch == "’" and not (cur[-1:].isalpha() and cur[-1:].isascii())): dep = max(0, dep - 1)
        cur += ch; i += 1
    if dep or dq: return [t]  # 引号本身不成对（德文等 „…“）：不切
    return out + [cur]


def ykan(code, ours, common, keys, basis=None):
    """返回 (署名开头, 正文)。正文＝落点（首句结论）＋一句与通行读法的差别；太短再补朱注原话（取札记“字眼”，按分号截）。"""
    k = "zh" if code.startswith("zh") or code not in YKAN else code
    lab, st, st2, qt, bs = YKAN[k]
    if basis: bs = basis  # 别的书：依据不是朱注（道德经用王弼注等）
    zh = k == "zh"; cjk = k in ("zh", "ja")
    lo, hi = YKAN_LEN.get(k, (150, 330))
    sp = "" if cjk else " "
    o = re.sub(r"^(一孔之见|一孔之見)\s*[：:]\s*", "", (ours or "").strip())  # 11-23 札记落点自带“一孔之见：”，署名会重复
    if zh and len(o) > 90:  # 太长截到 90 字内最后一个句读
        cut = max(o.rfind(x, 0, 90) for x in "。；")
        if cut > 30: o = o[:cut]
    if o and o[-1] not in "。！？.!?": o += "。" if cjk else "."
    c = (common or "").strip(); second = ""
    if re.match(r"(no|none|nothing)\b[^.;]{0,30}(misread|misunderst)|(とくに|特に|目立った|明らかな)?(誤読|誤解)は(とくに|特に)?(ない|見られない)", c, re.I): c = ""  # 12-27 挑错：英日的“没有常见误读”同样不出
    if re.match(r"(无|無)(明显|明顯)?(误读|誤讀)?([；;，,。（(]|$)", c): c = ""  # 11-23 常见读法写“无明显误读”是编辑备注，不出补句；12-03 挑错 E05：“无（重出……）”同样不出
    if c:
        if zh and "？；" in c: c = c.split("？；")[0] + "？"  # 问句后面又跟陈述的，只留问句
        isq = c[-1] in "？?" or (zh and bool(re.search(r"([一-鿿])不\1|是[^，。；]{1,12}还是|谁的|好在哪|为什么", re.sub(r"“[^”]*”", "“”", c.split("；")[0]))))  # 12-27 挑错：没打问号的议题也按问句说
        if isq and c[-1] not in "？?": c = c.split("；")[0] + "？"
        c = c.rstrip("。.？?！!；; ")
        if len(c) > ((40 if isq else 24) if cjk else 90):  # 常见读法太长：陈述只取第一分句；问句（40 字内整句留）取最后一个分句，问的是哪件事在句末
            for sep in ("；", "; ", "，", ", "):
                qs = qsplit(c, (sep,))
                if len(qs) > 1: c = qs[-1] if isq else qs[0]; break
        inner = any(q in c for q in "“”「」«»„\"")
        if isq and len(c) < (9 if cjk else 24): second = ""  # “为什么？”这类离了上下文看不懂的短问句不放，改由朱注原话补足
        elif isq and inner and zh: second = f"常有人问：{c}？上面是一孔的回答。"  # 问句里已有引号，不再外套一层
        else: second = (qt if isq else (st2 if inner else st)).format(c=c)
    out = (o + sp + second).strip()
    if len(out) < lo and keys:  # 太短：补朱注原话，按分号一段段加，不超上限
        segs = [x.strip(" ；;") for x in qsplit(keys, ("；", "; ")) if x.strip(" ；;")]
        add = ""
        for g in segs:
            t = (add + ("；" if cjk else "; ") + g) if add else g
            if len(out) + len(bs) + len(t) + 2 > hi: break
            add = t
        if add and re.match(r"朱注|朱熹|朱子", add): bs = ""  # 12-03 挑错 E04：字眼本身以“朱注……”开头，不再拼“朱注原话：”
        if add: out += sp + bs + add + ("" if add[-1] in "。.」）)" or add[-2:] in ("。”", "？”", "！”") else ("。" if cjk else "."))  # 11-23 挑错 C23：引号收尾的也补句号
    return lab, out
CSSV = __import__("hashlib").md5(open(os.path.join(HERE, "style.css"), "rb").read()).hexdigest()[:8]
A2V = __import__("hashlib").md5(open(os.path.join(HERE, "assets", "a2hs.js"), "rb").read()).hexdigest()[:8]
XDV = __import__("hashlib").md5(open(os.path.join(HERE, "assets", "xudu.js"), "rb").read()).hexdigest()[:8]  # 接着读（11-09 主人“过”）
PZV = __import__("hashlib").md5(open(os.path.join(HERE, "assets", "pizhu.js"), "rb").read()).hexdigest()[:8]  # 12-13 登录第一期：我的批注（只简繁）
PZ_TAG = f'<script defer src="/assets/pizhu.js?v={PZV}"></script>'

# 页面被整站搬到别的域名时，顶上提示原站（不挡阅读；翻译代理、网页存档不提示）
MIRROR_JS = """<script>(function(){var h=location.hostname;if(!h||/(^|\\.)yikonglu\\.com$|^localhost$|^127\\.|\\.translate\\.goog$|archive\\.(org|ph|today|is)$|googleusercontent\\.com$|bingj\\.com$/.test(h))return;
try{var u='@LIVE@';if(u&&navigator.sendBeacon)navigator.sendBeacon(u+'/mi'+'rror',JSON.stringify({h:h.slice(0,100),p:location.pathname.slice(0,200),y:document.documentElement.getAttribute('data-yk')||''}))}catch(e){}
var b=document.createElement('div');b.className='langbar';b.innerHTML='<span>@BAR@</span><a href="https://yikonglu.com'+location.pathname+'">@GO@ →</a>';document.body.insertBefore(b,document.body.firstChild)})();</script>"""

LANG_JS = """<script>
(function(){var D=function(){return document.querySelectorAll('details.lang[open]')};
document.addEventListener('click',function(e){D().forEach(function(d){if(!d.contains(e.target))d.removeAttribute('open')})});
document.addEventListener('keydown',function(e){if(e.key==='Escape')D().forEach(function(d){d.removeAttribute('open')})});
document.querySelectorAll('details.lang').forEach(function(d){d.addEventListener('toggle',function(){if(d.open)D().forEach(function(x){if(x!==d)x.removeAttribute('open')})})})})();
(function(){var P=document.documentElement.lang,K='yk_lang';try{var s=localStorage.getItem(K)}catch(e){var s=null}
document.querySelectorAll('[data-lang]').forEach(function(a){a.addEventListener('click',function(e){try{localStorage.setItem(K,a.dataset.lang)}catch(x){}if(e.button||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;var h=location.hash&&/^#s\\d+$/.test(location.hash)?location.hash:'';if(a.dataset.to){e.preventDefault();location.href=a.dataset.to+h}else if(a.dataset.nz){e.preventDefault();location.href=a.href.split('?')[0]+'?nz=1'}else if(h&&a.href.indexOf('#')<0&&!/\\/$/.test(a.href)){e.preventDefault();location.href=a.href+h}})});(function(){if(!/[?&]nz=1/.test(location.search))return;var m={'zh-Hans':'这一页暂无简体版，已带您到首页。','zh-Hant':'這一頁暫無繁體版，已帶您到首頁。',en:'This page is not available in English yet; here is the home page.',ja:'このページの日本語版はまだありません。トップページです。',ko:'이 페이지는 아직 한국어판이 없어 첫 페이지로 왔습니다.',fr:'Cette page n’existe pas encore en français ; voici l’accueil.',es:'Esta página aún no está en español; esta es la portada.',de:'Diese Seite gibt es noch nicht auf Deutsch; hier ist die Startseite.',vi:'Trang này chưa có bản tiếng Việt; đây là trang chủ.',id:'Halaman ini belum tersedia dalam bahasa Indonesia; ini beranda.',ru:'Этой страницы пока нет на русском; это главная.'}[P]||'';if(!m)return;var b=document.createElement('div');b.className='langbar';b.innerHTML='<span></span><button aria-label="close">×</button>';b.firstChild.textContent=m;b.querySelector('button').onclick=function(){b.remove()};document.body.prepend(b);try{history.replaceState(null,'',location.pathname+location.hash)}catch(x){}})();
if(s)return;var n=(navigator.language||'').toLowerCase(),w=null;
var c2=n.slice(0,2);if(c2=='in')c2='id';if(['en','ja','ko','fr','es','de','vi','id','ru'].indexOf(c2)>=0)w=c2;else if(n.startsWith('zh')&&/tw|hk|mo|hant/.test(n))w='zh-Hant';else if(n.startsWith('zh'))w='zh-Hans';
if(!w||w===P)return;var a=document.querySelector('link[hreflang="'+w+'"]');if(!a)return;
var t={en:['This page is available in English.','Switch to English'],ja:['このページには日本語版があります。','日本語に切り替える'],ko:['이 페이지는 한국어판이 있습니다.','한국어로 전환'],fr:['Cette page existe en français.','Passer au français'],es:['Esta página está disponible en español.','Cambiar a español'],de:['Diese Seite gibt es auf Deutsch.','Auf Deutsch lesen'],vi:['Trang này có bản tiếng Việt.','Chuyển sang tiếng Việt'],id:['Halaman ini tersedia dalam bahasa Indonesia.','Baca dalam bahasa Indonesia'],ru:['Эта страница есть на русском.','Читать по-русски'],'zh-Hant':['本頁有繁體中文版。','切換到繁體'],'zh-Hans':['本页有简体中文版。','切换到简体']}[w];
var b=document.createElement('div');b.className='langbar';b.innerHTML='<span>'+t[0]+'</span><a href="'+a.href+'">'+t[1]+' →</a><button aria-label="close">×</button>';
b.querySelector('a').onclick=function(){try{localStorage.setItem(K,w)}catch(e){}};b.querySelector('button').onclick=function(){try{localStorage.setItem(K,P)}catch(e){}b.remove()};
document.body.prepend(b)})();
</script>"""

SHARE_JS = """<script>
(function(){var B=document.querySelector('.sharebox');if(!B)return;var D=JSON.parse(B.querySelector('.shdata').textContent),T=D.t,P=B.querySelector('.shpanel'),btn=B.querySelector('.shbtn');
var HT=document.documentElement.lang==='zh-Hant';function QQ(t){return HT?String(t).replace(/“/g,'「').replace(/”/g,'」').replace(/‘/g,'『').replace(/’/g,'』'):t}  // 繁体页卡片与分享文字引号用「」『』（11-09 主人）
var txt=D.h+'「'+QQ(D.y.length>40?D.y.slice(0,40)+'……':D.y)+'」';
var SY=P.querySelector('[data-p=sys]');if(SY&&navigator.share&&/Mobi|Android|iPhone|iPad/.test(navigator.userAgent))SY.hidden=false;var MS=P.querySelector('[data-p=ms]');if(MS&&!/Mobi|Android|iPhone|iPad/.test(navigator.userAgent))MS.hidden=true;btn.addEventListener('click',function(){P.hidden=!P.hidden});document.addEventListener('click',function(e){if(!P.hidden&&!B.contains(e.target))P.hidden=true});document.addEventListener('keydown',function(e){if(e.key==='Escape')P.hidden=true});
var E=encodeURIComponent,U={weibo:'https://service.weibo.com/share/share.php?url='+E(D.u)+'&title='+E(txt+' — 一孔录'),x:'https://x.com/intent/post?url='+E(D.u)+'&text='+E(txt),fb:'https://www.facebook.com/sharer/sharer.php?u='+E(D.u),tg:'https://t.me/share/url?url='+E(D.u)+'&text='+E(txt),wa:'https://wa.me/?text='+E(txt+' '+D.u),line:'https://social-plugins.line.me/lineit/share?url='+E(D.u),threads:'https://www.threads.net/intent/post?text='+E(txt+' '+D.u),reddit:'https://www.reddit.com/submit?url='+E(D.u)+'&title='+E(txt),vk:'https://vk.com/share.php?url='+E(D.u)+'&title='+E(txt),ms:'fb-messenger://share/?link='+E(D.u)};
P.addEventListener('click',function(e){var b=e.target.closest('button');if(!b)return;var k=b.dataset.p;if(window.yklReset)window.yklReset();
if(k==='copy'){var done=function(){var o=b.textContent;b.textContent=T.ok;setTimeout(function(){b.textContent=o},1400)};if(navigator.clipboard)navigator.clipboard.writeText(txt+' '+D.u).then(done,function(){prompt('',D.u)});else prompt('',D.u);return}
if(k==='card'||k==='wx'){P.hidden=true;if(window.ykPick)window.ykPick('yy');else card();return}if(k==='sys'){P.hidden=true;navigator.share({title:D.h+' · 一孔录',text:txt,url:D.u}).catch(function(){});return}if(k==='ms'){location.href=U.ms;return}if(U[k])window.open(U[k],'_blank','noopener,width=640,height=560')});
function qr(cb){if(window.qrcode){cb();return}var s=document.createElement('script');s.src='/assets/qrcode.js';s.onload=cb;document.head.appendChild(s)}
function wrap(c,t,w){t=QQ(t);var L=[],cur='';for(var i=0;i<t.length;i++){var ch=t[i];if(c.measureText(cur+ch).width>w&&cur){if('，。；：？！、”’」』）,.;:?!'.indexOf(ch)>=0){cur+=ch;L.push(cur);cur='';continue}L.push(cur);cur=ch}else cur+=ch}if(cur)L.push(cur);return L}
function wrapW(c,t,w){var ws=t.split(/(\\s+)/),L=[],cur='';ws.forEach(function(x){if(c.measureText(cur+x).width>w&&cur.trim()){L.push(cur.trim());cur=x.trim()}else cur+=x});if(cur.trim())L.push(cur.trim());return L}
function rili(){try{var R=X3.rl,now=new Date(),y=now.getFullYear(),m=now.getMonth()+1,d=now.getDate();
function dd(Y,i){var s=R.jt[Y];return s?s.charCodeAt(i)-48:0}
var idx=-1,sy=y,sm,sd;for(var i=23;i>=0;i--){var mo=1+(i>>1),dy=dd(y,i);if(!dy)return null;if(mo<m||(mo===m&&dy<=d)){idx=i;sm=mo;sd=dy;break}}
if(idx<0){sy=y-1;idx=23;sm=12;sd=dd(sy,23);if(!sd)return null}
var k=Math.round((new Date(y,m-1,d)-new Date(sy,sm-1,sd))/864e5),h=Math.min(2,Math.floor(k/5));
var lp='';try{var o={};new Intl.DateTimeFormat('zh-CN-u-ca-chinese',{year:'numeric',month:'numeric',day:'numeric'}).formatToParts(now).forEach(function(p){o[p.type]=p.value});var ms=(o.month||'').replace(/^闰|bis$/g,'').replace(/月$/,''),CM=['正','二','三','四','五','六','七','八','九','十','十一','十二'],lm=/^\\d+$/.test(ms)?parseInt(ms,10):CM.indexOf(ms)+1,ry=parseInt(o.relatedYear||o.year,10),ld=parseInt((o.day||'').replace(/\\D/g,''),10),N='一二三四五六七八九十';
if(lm&&ld){var yn=(o.yearName||'').replace(/年$/,'')||(ry>0?'甲乙丙丁戊己庚辛壬癸'[(ry-4)%10]+'子丑寅卯辰巳午未申酉戌亥'[(ry-4)%12]:''),MN=['正','二','三','四','五','六','七','八','九','十','冬','腊'][lm-1]+'月',DN=ld<=10?'初'+N[ld-1]:ld<20?'十'+N[ld-11]:ld===20?'二十':ld<30?'廿'+N[ld-21]:'三十';lp='农历'+(/^[一-鿿]{2}$/.test(yn)?yn+'年':'')+(/闰|bis/.test(o.month)?'闰':'')+MN+DN}}catch(e){}
return{big:m+'月'+d+'日',wk:y+'年 · 星期'+'日一二三四五六'[now.getDay()]+(lp?' · '+lp:''),jq:(k===0?'今日'+R.jn[idx]:R.jn[idx]+'后第'+k+'天')+' · '+R.hou[idx*3+h]}}catch(e){return null}}
var X3=JSON.parse(B.querySelector('.shtri').textContent);
var O0={y:X3.y,en:X3.en,ja:X3.ja,u:D.u};window.yklReset=function(){if(window.ykKn0!==undefined)D.kn=window.ykKn0;X3.y=O0.y;X3.en=O0.en;X3.ja=O0.ja;D.u=O0.u;X3.n=0};window.yklCard=function(o){if(o.y){X3.y=o.y;X3.en='';X3.ja=''}if(o.u)D.u=o.u;X3.n=o.n||0;card()};
function card(){var F='"Noto Serif SC","Noto Serif JP","Noto Serif",serif',RL=rili(),all=X3.h+X3.y+X3.en+X3.ja+'一孔录从《论语》开始 · 对着原页读经典扫码读懂这一章'+(RL?RL.big+RL.wk+RL.jq:'');
Promise.all(['900 72px '+F,'700 60px '+F,'400 30px '+F].map(function(f){return document.fonts?document.fonts.load(f,all).catch(function(){}):0})).then(function(){qr(draw)})
var MAXH=1400,AR=888/1400;function segs(n){var R=[];document.querySelectorAll('.yuanwen.dz .yyp').forEach(function(a){var sv=a.querySelector('svg'),im=a.querySelector('image');if(!sv||!im)return;var rs=[].slice.call(a.querySelectorAll('rect.hl')).filter(function(r){return !n||r.dataset.s==n});if(!rs.length)return;
var vb=sv._vb0||sv.getAttribute('viewBox').split(/\\s+/).map(Number),pw=+im.getAttribute('width'),x0=1e9,x1=0,cw=0;rs.forEach(function(r){var x=+r.getAttribute('x'),w=+r.getAttribute('width');x0=Math.min(x0,x);x1=Math.max(x1,x+w);cw=Math.max(cw,w)});
var pad=cw*0.55,minw=cw*4.2;x0-=pad;x1+=pad;if(x1-x0<minw){var m=(x0+x1)/2;x0=m-minw/2;x1=m+minw/2}x0=Math.max(0,x0);x1=Math.min(pw,x1);
R.push({src:im.getAttribute('href'),pw:pw,x0:x0,x1:x1,y0:vb[1],y1:vb[1]+vb[3],p:+a.dataset.p.slice(1),hl:rs.map(function(r){return['x','y','width','height'].map(function(k){return +r.getAttribute(k)})})})});
var th=0,tw=0;R.forEach(function(g){th=Math.max(th,g.y1-g.y0);tw+=g.x1-g.x0});var need=th*AR-tw;if(R.length&&need>0){R.forEach(function(g){var e=need/R.length/2,a=g.x0-e,b=g.x1+e;if(a<0){b-=a;a=0}if(b>g.pw){a-=b-g.pw;b=g.pw}g.x0=Math.max(0,a);g.x1=b})}return R}  // 原页左右多带几列，铺满卡宽（11-09 主人）
function draw(){var W=1080,SG=segs(X3.n),ims=SG.map(function(g){return new Promise(function(ok){var m=new Image();m.crossOrigin='anonymous';m.onload=function(){g.im=m;ok()};m.onerror=function(){ok()};m.src=g.src})});Promise.all(ims).then(function(){SG=SG.filter(function(g){return g.im});draw2(W,SG)})}
function draw2(W,SG){var M0=document.createElement('canvas').getContext('2d'),RL=rili();
var top=RL?286:250,y0=top+58+30,CF=[[60,30,28],[54,28,26],[50,27,25],[46,26,24],[42,25,23],[38,23,22],[34,21,20]],cf,L1,L2,L3;
function H3(cf,a,b,j){return a.length*cf[0]*1.45+34+(b.length?b.length*cf[1]*1.5+18:0)+j.length*cf[2]*1.6}
for(var i=0;i<CF.length;i++){cf=CF[i];M0.font='700 '+cf[0]+'px '+F;L1=wrap(M0,X3.y,W-192);M0.font='400 '+cf[1]+'px '+F;L2=X3.en?wrapW(M0,X3.en,W-192):[];M0.font='400 '+cf[2]+'px '+F;L3=X3.ja?wrap(M0,X3.ja,W-192):[];if(H3(cf,L1,L2,L3)<=900)break}
var yT=y0+H3(cf,L1,L2,L3),sc=0,sw=0,sh=0,GAP=14;
if(SG.length){var tw=0,th=0;SG.forEach(function(g){tw+=g.x1-g.x0;th=Math.max(th,g.y1-g.y0)});tw+=GAP*(SG.length-1);sc=Math.min((W-192)/tw,MAXH/th);sw=tw*sc;sh=th*sc}
var yS=yT+36,H=Math.round((SG.length?yS+sh+64:yT)+330);
var cv=document.createElement('canvas');cv.width=W;cv.height=H;var c=cv.getContext('2d');
c.fillStyle='#F2F1EA';c.fillRect(0,0,W,H);c.strokeStyle='#23503F';c.lineWidth=3;c.strokeRect(40,40,W-80,H-80);c.strokeStyle='rgba(35,80,63,.25)';c.lineWidth=1;c.strokeRect(52,52,W-104,H-104);if(window.ykTex)window.ykTex(c,W,H);
var seal=new Image();seal.onload=function(){c.drawImage(seal,96,100,72,72);rest()};seal.onerror=rest;seal.src='/assets/seal-180.png';
function rest(){c.textBaseline='middle';c.fillStyle='#1E2A25';c.font='900 44px '+F;c.fillText('一孔录',186,126);c.fillStyle='#6E6A60';c.font='400 24px '+F;c.fillText('从《论语》开始 · 对着原页读经典',188,164);
c.textBaseline='alphabetic';
if(RL){c.textAlign='right';c.fillStyle='#23503F';c.font='900 76px '+F;c.fillText(RL.big,W-96,160);c.fillStyle='#6E6A60';c.font='400 24px '+F;c.fillText(RL.wk,W-96,202);c.fillStyle='#8A5A2C';c.font='700 30px '+F;c.fillText(RL.jq,W-96,246);c.textAlign='left'}
c.fillStyle='rgba(35,80,63,.3)';c.fillRect(96,top,W-192,1);
c.fillStyle='#8A5A2C';c.font='400 28px '+F;c.fillText(X3.h,96,top+58);
var y=y0;c.fillStyle='#1E2A25';c.font='700 '+cf[0]+'px '+F;L1.forEach(function(l){c.fillText(l,96,y+cf[0]*0.95);y+=cf[0]*1.45});
y+=8;c.fillStyle='#23503F';c.fillRect(96,y,64,4);y+=26;
c.fillStyle='#4A4840';c.font='400 '+cf[1]+'px '+F;L2.forEach(function(l){c.fillText(l,96,y+cf[1]*0.95);y+=cf[1]*1.5});if(L2.length)y+=18;
c.font='400 '+cf[2]+'px '+F;L3.forEach(function(l){c.fillText(l,96,y+cf[2]*0.95);y+=cf[2]*1.6});
if(SG.length){var x=(W+sw)/2;c.fillStyle='#fff';c.fillRect((W-sw)/2-10,yS-10,sw+20,sh+20);
SG.forEach(function(g,k){var k2=g.im.naturalWidth/g.pw,gw=(g.x1-g.x0)*sc,gh=(g.y1-g.y0)*sc;x-=gw;c.drawImage(g.im,g.x0*k2,g.y0*k2,(g.x1-g.x0)*k2,(g.y1-g.y0)*k2,x,yS,gw,gh);
c.strokeStyle='rgba(176,58,46,.85)';c.lineWidth=3;g.hl.forEach(function(r){c.strokeRect(x+(r[0]-g.x0)*sc,yS+(r[1]-g.y0)*sc,r[2]*sc,r[3]*sc)});
if(k<SG.length-1){x-=GAP*sc;c.fillStyle='#F2F1EA';c.fillRect(x,yS-10,GAP*sc,sh+20)}});
c.strokeStyle='rgba(35,80,63,.35)';c.lineWidth=1;c.strokeRect((W-sw)/2-10,yS-10,sw+20,sh+20);
var ps=SG.map(function(g){return g.p}),pl=ps[0]+(ps.length>1?'—'+ps[ps.length-1]:'');c.fillStyle='#6E6A60';c.font='400 22px '+F;c.textAlign='center';c.fillText((D.src2||'朱熹《论语集注》（《四部备要》本）')+'原页 '+pl+(ps.length>1?' · 自右向左接读':''),W/2,yS+sh+44);c.textAlign='left'}
var q=qrcode(0,'M');q.addData(D.u);q.make();var n=q.getModuleCount(),cs=Math.floor(190/n),qs=cs*n,qx=W-96-qs,qy=H-96-qs;c.fillStyle='#fff';c.fillRect(qx-12,qy-12,qs+24,qs+24);c.fillStyle='#1E2A25';for(var r=0;r<n;r++)for(var k=0;k<n;k++)if(q.isDark(r,k))c.fillRect(qx+k*cs,qy+r*cs,cs,cs);
c.fillStyle='#23503F';c.font='700 30px '+F;c.fillText('扫码读懂这一章',96,H-150);c.fillStyle='#6E6A60';c.font='400 24px '+F;c.fillText(D.u.replace(/^https:\\/\\//,'').replace(/\\.html$/,''),96,H-108);
show(cv)}}}
function show(cv){var M=document.createElement('div');M.className='shmodal';var url=cv.toDataURL('image/png');var fn='yikonglu-'+location.pathname.replace(/[\\/]+/g,'-').replace(/^-|\\.html$/g,'')+'.png';
M.innerHTML='<div class="shm"><img alt=""><p class="note"></p><div class="shmb"><a class="btn" download></a><button type="button" class="btn ghost snd" hidden></button><button type="button" class="btn ghost cls"></button></div></div>';
M.querySelector('img').src=url;M.querySelector('.note').textContent=T.tip;var a=M.querySelector('a');a.href=url;a.download=fn;a.textContent=T.save;M.querySelector('.cls').textContent=T.close;
var sb=M.querySelector('.snd');sb.textContent=T.send;var ua=navigator.userAgent,ios=/iPhone|iPad|iPod/.test(ua)||(/Macintosh/.test(ua)&&navigator.maxTouchPoints>1),inapp=/MicroMessenger|Weibo|QQ\\/|xhs|discover|Line\\/|FBAN|FBAV|Instagram|DingTalk|AlipayClient/i.test(ua),nt=M.querySelector('.note');
cv.toBlob(function(bl){var f=null;try{f=new File([bl],fn,{type:'image/png'})}catch(e){}var cs=!!(f&&navigator.canShare&&navigator.canShare({files:[f]}));try{a.href=URL.createObjectURL(bl)}catch(e){}
if(cs){sb.hidden=false;sb.onclick=function(){navigator.share({files:[f],text:txt+' '+D.u}).catch(function(){})}}
a.onclick=function(e){if(inapp||(ios&&!cs)){e.preventDefault();nt.textContent=T.hold;nt.classList.add('hl');return}if(ios&&cs){e.preventDefault();navigator.share({files:[f]}).catch(function(){})}}});
M.addEventListener('click',function(e){if(e.target===M||e.target.closest('.cls'))M.remove()});document.body.appendChild(M)}
@CARDS@
if(location.hash==='#ka'||location.hash==='#kn'){var _kk=location.hash==='#kn'?'nl':'yy';window.ykShareOnly=1;history.replaceState(null,'',location.pathname+location.search);setTimeout(function(){if(window.ykPick)window.ykPick(_kk);else card()},400)}
})();
</script>"""
SHARE_JS = SHARE_JS.replace("@CARDS@", open(os.path.join(HERE, "share_cards.js"), encoding="utf-8").read() if os.environ.get("YK_CARDS", "1") != "0" else "")  # 新分享卡（11-08 主人“过”）；回退设 YK_CARDS=0
JU_JS = """<div id="jubar" class="jubar" hidden><button data-a="q">@COPY@</button><button data-a="l">@LINK@</button><span class="jr" hidden></span><div class="hj"><b>@HJH@</b><ul class="hjd"></ul>@HJ@</div></div>
<script>
(function(){var B=document.getElementById('jubar'),Q=document.querySelector('.yuanwen blockquote'),cur=null;if(!Q)return;
function put(t,btn){var done=function(){var o=btn.textContent;btn.textContent='@DONE@';setTimeout(function(){btn.textContent=o;B.hidden=true},1200)};
if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(t).then(done,function(){prompt('',t)})}else{prompt('',t)}}
function show(s){cur=s;document.querySelectorAll('.ju.on').forEach(function(x){x.classList.remove('on')});s.classList.add('on');
var J=B.querySelector('.jr'),R=[];try{R=JSON.parse(Q.dataset.reads||'[]')}catch(e){}
var t=s.textContent,hit=R.filter(function(x){return x[1].split('\u3001').some(function(p){return p&&t.indexOf(p)>=0})});
J.hidden=!hit.length;J.textContent=hit.length?Q.dataset.rl+hit.map(function(x){return x[0]+' '+x[2]}).join(' \u00b7 '):'';
var U=B.querySelector('.hjd'),H=[];try{H=JSON.parse(Q.dataset.hj||'{}')[s.id.slice(1)]||[]}catch(e){}
U.innerHTML='';H.forEach(function(x){var li=document.createElement('li');li.innerHTML='<i></i> ';li.firstChild.textContent=x[0];var a=document.createElement(x[3]?'a':'span');a.textContent=x[1]+(x[2]?'（'+x[2]+'）':'');if(x[3])a.href=x[3];li.appendChild(a);U.appendChild(li)});
var r=s.getBoundingClientRect();B.hidden=false;B.style.top=(window.scrollY+r.bottom+6)+'px';B.style.left=Math.max(8,Math.min(window.scrollX+r.left,document.documentElement.clientWidth-B.offsetWidth-8))+'px'}
Q.addEventListener('click',function(e){var s=e.target.closest('.ju');if(s)show(s)});
Q.addEventListener('keydown',function(e){if(e.key==='Enter'){var s=e.target.closest('.ju');if(s)show(s)}});
document.addEventListener('click',function(e){var c=e.target.closest('.cp');if(c){put(c.dataset.t,c);return}if(!e.target.closest('.ju')&&!e.target.closest('#jubar')){B.hidden=true;if(cur)cur.classList.remove('on')}});
B.addEventListener('click',function(e){var b=e.target.closest('button');if(!b||!cur)return;var u=Q.dataset.url+'#'+cur.id;
put(b.dataset.a==='q'?'\u201c'+cur.textContent+'\u201d\u2014\u2014'+Q.dataset.src+(Q.dataset.short?' '+Q.dataset.short:Q.dataset.sep+u):u,b);if(window.yklCopy)window.yklCopy(cur.id)});
var h=location.hash.slice(1);if(/^s\\d+$/.test(h)){var t=document.getElementById(h);if(t)t.classList.add('on')}})();
</script>"""

def lang_tab(tab, code):  # 按语种取内容表；外语缺译时用英文，不用中文
    return tab.get(code) or tab["zh-Hans" if code.startswith("zh") else "en"]

class Lang:
    def __init__(self, code, ui, tr=None):
        self.code = code; self.prefix, self.name, self.hreflang = LANGS[code]
        self.ui = ui; self.tr = tr or {}
    def t(self, k, **kw):
        s = self.ui.get(k)
        if k == "tagline" and self.code in HOMEPOS: s = HOMEPOS[self.code][0]  # 11-16 页尾、关于页、订阅源等标语与首页定位句统一
        if s is None and not self.code.startswith("zh"): s = EXTRA_UI["en"].get(k)
        if s is None: s = ZH_UI.get(k, k)
        return s.format(**kw) if kw else s
    def ch(self, c): return self.tr.get("chapters", {}).get(c, {})
    def src(self, s): return self.tr.get("src", {}).get(s, s)
    def book(self, p):
        return self.tr.get("books", {}).get(p, PIAN[p][2])

def analytics(L):
    """访问统计：tools/analytics.json 里填了才加。cloudflare＝Web Analytics token；baidu＝百度统计 hm.js 的 id（只加在简体页）。"""
    a = ""
    if ANALYTICS.get("cloudflare"):
        a += f"<script defer src=\"https://static.cloudflareinsights.com/beacon.min.js\" data-cf-beacon='{{\"token\": \"{ANALYTICS['cloudflare']}\"}}'></script>"
    if ANALYTICS.get("baidu") and L.code == "zh-Hans":
        a += f'<script>var _hmt=_hmt||[];(function(){{var hm=document.createElement("script");hm.src="https://hm.baidu.com/hm.js?{ANALYTICS["baidu"]}";var s=document.getElementsByTagName("script")[0];s.parentNode.insertBefore(hm,s)}})();</script>'
    if ANALYTICS.get("live"):  # 在线与累计读者：worker/ 部署的计数服务；首页有 #live 才显示，其他页只发心跳
        tpl = LIVE_TXT.get(L.code, LIVE_TXT["en"]); sp = LIVE_PILL.get(L.code, LIVE_PILL["en"])
        a += ("<script>(function(){var U=" + json.dumps(ANALYTICS["live"].rstrip("/")) + ",EP=function(x){return [U,x].join(String.fromCharCode(47))},T=" + json.dumps(tpl, ensure_ascii=False) + ",S=" + json.dumps(sp, ensure_ascii=False) + ",NT=" + json.dumps(LIVE_NOTE.get(L.code, LIVE_NOTE["en"]), ensure_ascii=False)
              + ';function RUN(){var DB=document.querySelector(".donebox"),RC=document.getElementById("rc"),CC=DB?DB.getAttribute("data-c"):(RC?RC.getAttribute("data-c"):""),FR=(function(){try{var v=window.ykFrom||new URLSearchParams(location.search).get("from")||"";return /^(yt|bili|dy|ks|sph|xhs|pod|gzh|zhihu|bjh|tt)$/.test(v)?v:""}catch(e){return ""}})();var id,f=false;try{id=localStorage.getItem("ykl_id");if(!id){id=Math.random().toString(36).slice(2)+Date.now().toString(36);localStorage.setItem("ykl_id",id);localStorage.setItem("ykl_new","1")}f=!!localStorage.getItem("ykl_new")}catch(e){id="x"+Math.random().toString(36).slice(2)}'
              + 'function n(x){try{return x.toLocaleString(document.documentElement.lang||undefined)}catch(e){return x}}'
              + 'var BOT=window.top!==window||!!navigator.webdriver||/bot|spider|crawl|slurp|headless|lighthouse|bingpreview|bytespider|petalbot|yandex|facebookexternalhit|semrush|ahrefs|mediapartners|inspectiontool/i.test(navigator.userAgent||"");'  # 11-14：搜索引擎渲染页面、自动化测试也会跑脚本，不记心跳、新设备和阅读
              + 'function BK(){var u=(navigator.userAgent||"").toLowerCase(),M=["googlebot","google-inspectiontool","bingbot","applebot","baiduspider","yandex","bytespider","petalbot","gptbot","chatgpt","oai-searchbot","claude","perplexity","duckduckbot","sogou","360spider","facebookexternalhit","semrush","ahrefs","lighthouse"];for(var i=0;i<M.length;i++)if(u.indexOf(M[i])>=0)return M[i].replace(/[^a-z0-9]/g,"").slice(0,16);if(navigator.webdriver)return "agent";if(u.indexOf("headless")>=0)return "headless";return "bot"}if(BOT){var bk=BK();if(bk==="agent"||bk==="headless"||bk==="lighthouse")try{navigator.sendBeacon(EP("bot"),JSON.stringify({k:bk}))}catch(e){}}'  # 11-16 硅基：有名有姓的爬虫由前置 Worker（worker-edge）按 UA 数；页面里只补数认不出名字的自动浏览器，免得重算
              + 'function h(first){if(BOT||(document.hidden&&!first))return;var nf=first&&f;if(nf){f=false;try{localStorage.removeItem("ykl_new")}catch(e){}}SH(fetch(EP("hit"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id:id,first:nf,c:first?CC:"",from:first?FR:""})}))}function SH(p){p.then(function(r){return r.json()}).then(function(d){if(!d)return;d.total=d.total||0;window.yklTotal=d.total;var e=document.getElementById("live"),q=document.getElementById("livep");if(e){e.innerHTML=T.replace("{o}","<b>"+n(d.online)+"</b>").replace("{d}","<b>"+n(d.today||1)+"</b>").replace("{t}","<b>"+n(d.total)+"</b>").replace("{b}","<b>"+n(d.bots||0)+"</b>");e.hidden=false}if(q){var kk=NT;q.textContent=S.replace("{o}",n(d.online)).replace("{d}",n(d.today||1)).replace("{t}",n(d.total)).replace("{b}",n(d.bots||0));q.title=T.replace("{o}",n(d.online)).replace("{d}",n(d.today||1)).replace("{t}",n(d.total)).replace("{b}",n(d.bots||0))+kk;q.hidden=false}}).catch(function(){})}'
              + 'function wk(){if(BOT)return;try{var d=new Date(Date.now()+288e5),t=d.toISOString().slice(0,10),m=new Date(d-((d.getUTCDay()+6)%7)*864e5).toISOString().slice(0,10),o=JSON.parse(localStorage.getItem("ykl_wk")||"{}"),b={};if(o.m!==m)o={m:m,a:[],l:[]};if(o.a.indexOf(t)<0){o.a.push(t);b.a=o.a.length}if(/^[0-9]+[.][0-9]+$/.test(CC)&&o.l.indexOf(t)<0){o.l.push(t);b.l=o.l.length}if(b.a||b.l){localStorage.setItem("ykl_wk",JSON.stringify(o));'
              + ('fetch(EP("wk"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b)}).catch(function(){})' if ANALYTICS.get("week") else '') + '}}catch(e){}}'  # 匿名周读（北极星）：章页停满一分钟算读了一天，只在本机记哪几天，本周第 n 天发一个 n；tools/analytics.json 设 "week": true 才开（计数服务 /wk 部署后）
              + 'function AI(){var r="",q="",M=[["chatgpt","chatgpt.com","chat.openai.com"],["perplexity","perplexity.ai"],["claude","claude.ai"],["gemini","gemini.google.com","bard.google.com"],["copilot","copilot.microsoft.com"],["kimi","kimi.moonshot.cn","kimi.com"],["doubao","doubao.com"],["deepseek","chat.deepseek.com"],["yuanbao","yuanbao.tencent.com"],["tongyi","tongyi.aliyun.com","qianwen.com"],["yiyan","yiyan.baidu.com"],["metaso","metaso.cn"],["grok","grok.com"],["poe","poe.com"],["you","you.com"],["mistral","chat.mistral.ai"]];try{r=new URL(document.referrer).hostname}catch(e){}try{q=(new URLSearchParams(location.search).get("utm_source")||"").toLowerCase()}catch(e){}for(var i=0;i<M.length;i++)for(var j=1;j<M[i].length;j++){var d=M[i][j];if(r===d||r.slice(-d.length-1)==="."+d||q===d||q===M[i][0])return M[i][0]}return ""}'
              + 'function ai(){var k=AI();if(BOT||!k)return;try{navigator.sendBeacon(EP("ai"),JSON.stringify({k:k,p:location.pathname.slice(0,120)}))}catch(e){}}ai();'  # 11-16 单列智器来访：从智器回答里点进来的（来路或 utm_source 是智器），只记哪家和落在哪页
              + 'document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a[data-hj]");if(!a||BOT)return;try{navigator.sendBeacon(EP("hj"),JSON.stringify({f:CC,c:a.getAttribute("data-hj")}))}catch(x){}});'  # 11-16 他书章页“《论语》互见”点击计数
              + '/* 12-14 主人：页面计数全撤，只留后台上报 */var RD=false,VS=0,ACT=false,Y0=window.scrollY||0,GO=function(){ACT=true},TK=setInterval(function(){if(!document.hidden)VS++;if(!RD&&ACT&&VS>=10){RD=true;clearInterval(TK);h(true)}},1000);["pointerdown","touchstart","keydown"].forEach(function(v){addEventListener(v,GO,{passive:true,once:true})});addEventListener("scroll",function(){if(Math.abs((window.scrollY||0)-Y0)>200)GO()},{passive:true});'  # 12-05 计数改法单乙层：先只取数显示；页面可见满 10 秒且有过一次真实交互（滚动超 200 像素、点按、触摸、按键）才记一次阅读，之后才有心跳；新设备标记 ykl_new 到真记上才清
              + 'setTimeout(function(){if(CC&&!document.hidden)wk();setInterval(function(){if(CC&&!document.hidden)wk()},600000)},60000);'  # 12-14 撤计数：去掉每分钟心跳，wk 仍是停满一分钟才记，之后每 10 分钟查一次（跨日再记）
              + 'var X=' + json.dumps(DONE_TXT.get(L.code, DONE_TXT["en"]), ensure_ascii=False) + ';'
              + 'function cnt(c,el){fetch(EP("done")+"?c="+encodeURIComponent(c)).then(function(r){return r.json()}).then(function(d){if(!d||!d.total){el.hidden=true;return}el.textContent=X.n.replace("{d}",n(d.today)).replace("{t}",n(d.total));el.hidden=false}).catch(function(){})}'
              + 'window.yklDone=cnt;'
              + 'document.querySelectorAll(".donebox").forEach(function(bx){var c=bx.getAttribute("data-c"),b=bx.querySelector("button"),p=bx.querySelector(".donecnt"),k="ykl_done_"+c,was=false;try{was=!!localStorage.getItem(k)}catch(e){}'
              + 'function mark(){b.textContent=X.ok;b.disabled=true;b.classList.add("on")}if(was)mark();bx.hidden=false;'
              + 'b.addEventListener("click",function(){if(b.disabled)return;mark();if(window.ykBing)window.ykBing(false);/* 11-20 主人：点读完了不弹分享卡，只记一笔阅读；分享用章页上原有的分享按钮 */try{localStorage.setItem(k,"1")}catch(e){}var al=document.querySelector("aside li[data-c=\\""+c+"\\"]");if(al)al.classList.add("rd");fetch(EP("done"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({c:c})}).then(function(r){return r.json()}).then(function(d){p.textContent=X.n.replace("{d}",n(d.today)).replace("{t}",n(d.total));p.hidden=false}).catch(function(){})})});'
              + 'window.yklCopy=function(sid){if(!CC||!DB)return;fetch(EP("copy"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({c:CC,s:sid})}).catch(function(){})};'
              + 'var LJ=null;function lj(cb){if(LJ){cb(LJ);return}fetch(["","data","live"].join("/")+"-"+document.documentElement.lang+".json").then(function(r){return r.json()}).then(function(j){LJ=j;cb(j)}).catch(function(){})}'
              + 'var RM=document.getElementById("remen"),ST=document.getElementById("steps"),TJ=document.getElementById("topju"),HL=document.querySelectorAll(".toc li[data-c]"),GD=document.getElementById("rcta")||document.getElementById("meiri");'
              + 'function lk(j,c){var a=document.createElement("a");a.href=j.p+j.c[c][1];a.textContent=j.c[c][0];return a}'
              + 'if(false)fetch(EP("top")).then(function(r){return r.json()}).then(function(t){if(!t)return;'
              + 'if(HL.length){var mx=0;HL.forEach(function(li){mx=Math.max(mx,t.heat[li.getAttribute("data-c")]||0)});if(mx)HL.forEach(function(li){var v=t.heat[li.getAttribute("data-c")]||0,i=li.querySelector("i.heat");if(i&&v){i.querySelector("s").style.width=Math.max(8,Math.round(v*140/mx))+"px";i.querySelector("small").textContent=X.hn.replace("{n}",n(v));i.hidden=false}})}'
              + 'if(RM&&t.heat)lj(function(j){var hs=Object.keys(t.heat).filter(function(c){return j.c[c]}).sort(function(a,b){return t.heat[b]-t.heat[a]}).slice(0,5);if(!hs.length)return;var ol=RM.querySelector("ol.toc");if(!ol)return;var old=[].slice.call(ol.querySelectorAll("li[data-c]")).map(function(li){return li.getAttribute("data-c")}).filter(function(c){return j.c[c]&&hs.indexOf(c)<0}),cs=hs.concat(old).slice(0,5),mx=t.heat[hs[0]];ol.textContent="";'
              + 'cs.forEach(function(c){var v=t.heat[c]||0,li=document.createElement("li"),a=document.createElement("a"),e=function(tg,tx){var x=document.createElement(tg);if(tx!=null)x.textContent=tx;return x};li.setAttribute("data-c",c);a.href=j.p+j.c[c][1];a.appendChild(e("em",c));a.appendChild(e("b",j.c[c][0]));var sp=e("span",(j.c[c][2]||[])[0]||"");sp.lang="zh-Hans";a.appendChild(sp);if(v){var i=e("i");i.className="heat";var sb=e("s");sb.style.width=Math.max(8,Math.round(v*140/mx))+"px";i.appendChild(sb);i.appendChild(e("small",X.hn.replace("{n}",n(v))));a.appendChild(i)}li.appendChild(a);ol.appendChild(li)})});'
              + 'if(ST&&t.recent&&t.recent.length)lj(function(j){var A=j.a||j.c,rc=t.recent.filter(function(c){return A[c]});if(!rc.length)return;var nall=Math.max(t.rn||0,rc.length);rc=rc.slice(0,12);ST.textContent="";var lb=document.createElement("b");lb.textContent=X.steps.replace("{n}",n(nall));if(X.zj){var ZA={lunyu:32,ddj:65.2,szj:31.6},av=rc.reduce(function(s,c){return s+(ZA[c.split(".")[0]]||ZA.lunyu)},0)/rc.length,sl=nall*av/20,g=sl*0.8,U=X.zu,sn=sl<100?Math.round(sl):Math.round(sl/10)*10,q=function(a,ua,b,ub){return n(a)+"\u00a0"+ua+(b?" "+n(b)+"\u00a0"+ub:"")},kw=g<15.625?q(Math.max(1,Math.round(g/0.651)),U[3]):g<250?(Math.round(g/15.625)<16?q(Math.round(g/15.625),U[2]):q(1,U[1])):g<30000?(g<2500?(function(){var a=Math.floor(g/250),r=Math.round((g-a*250)/15.625);if(r==16){a++;r=0}return q(a,U[1],r,U[2])})():q(Math.round(g/250),U[1])):(function(){var a=Math.floor(g/30000),r=Math.round((g-a*30000)/250);if(r==120){a++;r=0}return q(a,U[0],r,U[1])})(),za=document.createElement("span");za.className="zj";za.textContent=X.zj.replace("{s}",n(sn)).replace("{w}",kw);lb.appendChild(za)}ST.appendChild(lb);var sc=document.createElement("span");sc.className="stc";rc.forEach(function(c){var a=document.createElement("a");a.href=j.p+A[c][1];a.textContent=A[c][0];sc.appendChild(a)});ST.appendChild(sc);ST.hidden=false});'
              + 'if(TJ&&t.top&&t.top.length)lj(function(j){var k=t.top[0][0].split("#"),c=k[0],si=parseInt(k[1].slice(1),10)-1;if(!j.c[c]||!j.c[c][2][si])return;TJ.querySelector("blockquote").textContent=j.c[c][2][si];var a=TJ.querySelector("a");a.href=j.p+j.c[c][1]+"#"+k[1];a.textContent=j.c[c][0];TJ.hidden=false})'
              + '}).catch(function(){});'
              + 'function gdc(){return;if(!GD||!GD.getAttribute("data-c")||GD.querySelector(".gdn"))return;fetch(EP("reads")+"?c="+encodeURIComponent(GD.getAttribute("data-c"))).then(function(r){return r.json()}).then(function(d){if(d&&d.today&&!GD.querySelector(".gdn")){var sp=document.createElement("span");sp.className="gdn";sp.textContent=" · "+X.gdn.replace("{d}",n(d.today));(GD.querySelector(".md")||GD).appendChild(sp)}}).catch(function(){})}gdc();document.addEventListener("ykmeiri",gdc);'
              + '}if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",RUN);else RUN()})();</script>')
    return a

DONE_TXT = {"zh-Hans": {"b": "读完了", "ok": "已读完 ✓", "n": "今天 {d} 人读完 · 共 {t} 人", "h": "今日共读", "p": "全站今天一起读这一章，明天换一章。", "steps": "今天大家一共读了 {n} 章", "topju": "近 7 天被抄走最多的一句", "gd": "今日共读一章", "gdn": "今天 {d} 人共读", "hn": "近 7 天 {n} 人读过"}, "zh-Hant": {"b": "讀完了", "ok": "已讀完 ✓", "n": "今天 {d} 人讀完 · 共 {t} 人", "h": "今日共讀", "p": "全站今天一起讀這一章，明天換一章。", "steps": "今天大家一共讀了 {n} 章", "topju": "近 7 天被抄走最多的一句", "gd": "今日共讀一章", "gdn": "今天 {d} 人共讀", "hn": "近 7 天 {n} 人讀過"}, "en": {"b": "I’ve read it", "ok": "Read ✓", "n": "{d} finished today · {t} in all", "h": "Today’s shared reading", "p": "Everyone on the site reads this chapter today; a new one tomorrow.", "steps": "Read today · {n}", "topju": "Most-copied line, last 7 days", "gd": "Today’s shared chapter", "gdn": "{d} read it today", "hn": "{n} read in the last 7 days"}, "ja": {"b": "読み終えた", "ok": "読了 ✓", "n": "今日 {d} 人が読了 · 累計 {t} 人", "h": "今日の共読", "p": "今日はサイトのみんなでこの章を読みます。明日は別の章です。", "steps": "今日読まれた章 · {n}", "topju": "直近7日でいちばん写された一句", "gd": "今日の共読の章", "gdn": "今日 {d} 人が共読", "hn": "直近7日 {n} 人が読了"}, "ko": {"b": "다 읽었어요", "ok": "읽음 ✓", "n": "오늘 {d}명 완독 · 누적 {t}명", "h": "오늘 함께 읽기", "p": "오늘은 모두 이 장을 함께 읽습니다. 내일은 다른 장입니다.", "steps": "오늘 읽힌 장 · {n}", "topju": "최근 7일 가장 많이 옮겨 적은 구절", "gd": "오늘 함께 읽는 장", "gdn": "오늘 {d}명 함께 읽음", "hn": "최근 7일 {n}명 읽음"}, "fr": {"b": "Je l’ai lu", "ok": "Lu ✓", "n": "{d} l’ont lu aujourd’hui · {t} en tout", "h": "Lecture commune du jour", "p": "Aujourd’hui, tout le site lit ce chapitre ; demain, un autre.", "steps": "Lus aujourd’hui · {n}", "topju": "La phrase la plus copiée ces 7 derniers jours", "gd": "Le chapitre du jour, ensemble", "gdn": "{d} l’ont lu aujourd’hui", "hn": "{n} lectures ces 7 derniers jours"}, "es": {"b": "Lo he leído", "ok": "Leído ✓", "n": "{d} lo leyeron hoy · {t} en total", "h": "Lectura compartida de hoy", "p": "Hoy todo el sitio lee este capítulo; mañana, otro.", "steps": "Leídos hoy · {n}", "topju": "La frase más copiada en los últimos 7 días", "gd": "Capítulo compartido de hoy", "gdn": "{d} lo leyeron hoy", "hn": "{n} lecturas en los últimos 7 días"}, "de": {"b": "Gelesen", "ok": "Gelesen ✓", "n": "heute {d} gelesen · insgesamt {t}", "h": "Gemeinsame Lektüre heute", "p": "Heute liest die ganze Seite dieses Kapitel, morgen ein anderes.", "steps": "Heute gelesen · {n}", "topju": "Meistkopierter Satz der letzten 7 Tage", "gd": "Gemeinsames Kapitel heute", "gdn": "heute {d} gelesen", "hn": "{n} in den letzten 7 Tagen gelesen"}, "vi": {"b": "Đã đọc xong", "ok": "Đã đọc ✓", "n": "hôm nay {d} người đọc xong · tổng {t}", "h": "Cùng đọc hôm nay", "p": "Hôm nay cả trang cùng đọc chương này; mai đổi chương khác.", "steps": "Hôm nay có người đọc · {n}", "topju": "Câu được chép nhiều nhất 7 ngày qua", "gd": "Chương cùng đọc hôm nay", "gdn": "hôm nay {d} người cùng đọc", "hn": "{n} lượt đọc 7 ngày qua"}, "id": {"b": "Sudah selesai", "ok": "Selesai ✓", "n": "{d} selesai hari ini · total {t}", "h": "Baca bersama hari ini", "p": "Hari ini semua pembaca membaca bab ini; besok bab lain.", "steps": "Dibaca hari ini · {n}", "topju": "Kalimat paling banyak disalin 7 hari terakhir", "gd": "Bab baca bersama hari ini", "gdn": "{d} membaca hari ini", "hn": "{n} dibaca 7 hari terakhir"}, "ru": {"b": "Прочитано", "ok": "Прочитано ✓", "n": "сегодня прочитали: {d} · всего: {t}", "h": "Читаем вместе сегодня", "p": "Сегодня весь сайт читает эту главу, завтра — другую.", "steps": "Сегодня читали · {n}", "topju": "Самая переписываемая строка за 7 дней", "gd": "Глава дня — читаем вместе", "gdn": "сегодня читали: {d}", "hn": "прочитали за 7 дней: {n}"}}

# 11-14 主人：“今天大家一共读了 N 章”后加竹简枚数与估重（丙：两个都写）；算法见核验方法页 #zhujian
ZJ_TXT = {"zh-Hans": "，约合 {s} 枚竹简，按汉秤估重 {w}", "zh-Hant": "，約合 {s} 枚竹簡，按漢秤估重 {w}", "en": " · ≈ {s} bamboo slips, est. {w} by Han weights",
          "ja": "（竹簡にして約 {s} 本、漢代の秤で推定 {w}）", "ko": " · 죽간 약 {s}매, 한대 저울로 추정 {w}", "fr": " · ≈ {s} lattes de bambou, env. {w} en poids Han",
          "es": " · ≈ {s} tablillas de bambú, unos {w} en pesos Han", "de": " · ≈ {s} Bambusstreifen, etwa {w} nach Han-Gewicht", "vi": " · ≈ {s} thẻ tre, ước {w} theo cân thời Hán",
          "id": " · ≈ {s} bilah bambu, kira-kira {w} menurut timbangan Han", "ru": " · ≈ {s} бамбуковых планок, около {w} по ханьской мере веса"}
# 11-21 主人：估重换古代计量单位 → 汉秤：石、斤、两、铢（1 石＝120 斤，1 斤＝16 两，1 两＝24 铢；汉一斤约合今 250 克）
ZJ_UNIT = {"zh-Hans": ["石", "斤", "两", "铢"], "zh-Hant": ["石", "斤", "兩", "銖"], "ja": ["石", "斤", "両", "銖"], "ko": ["석", "근", "냥", "수"],
           "vi": ["thạch", "cân", "lạng", "thù"]}
ZJ_FF = {'zh-Hans': ('首页上的竹简是怎么算的', '首页“今天大家一共读了 N 章”后面的竹简数，是拿章数乘平均每章字数，再除以每简 20 字算出来的。平均每章字数按本站底本原文实数：《论语》498 章共 15,914 字，每章约 32 字；《道德经》81 章共 5,279 字，每章约 65 字；《三字经》每讲约 32 字。每简 20 字取定州汉墓出土的竹简《论语》：简长约 16.2 厘米，宽约 0.7 厘米，每简约 19 至 21 字（河北省文物研究所定州汉墓竹简整理小组《定州汉墓竹简论语》，文物出版社，1997 年）。重量是估算：发掘报告一般不记竹简重量，我们按定州简的长宽、简厚约 0.1 厘米、竹材气干密度约每立方厘米 0.7 克来估，一枚约 0.8 克，所以写“估重”。估出的克数再折成汉代的秤：秦汉一斤约合今 250 克，一斤十六两，一两二十四铢，一百二十斤为一石。用汉秤，是因为秦始皇当年“以衡石量书”，每天批阅的竹简论石来称（《史记·秦始皇本纪》）。'), 'en': ('How the bamboo slips on the home page are counted', 'The number of bamboo slips after “Read today” on the home page is the number of chapters read, times the average characters per chapter, divided by 20 characters per slip. Averages come from the base texts on this site: the Analects has 15,914 characters in 498 chapters, about 32 per chapter; the Daodejing has 5,279 in 81 chapters, about 65; the Three Character Classic about 32 per lesson. Twenty characters per slip follows the Analects on bamboo slips excavated from the Han tomb at Dingzhou: slips about 16.2 cm long and 0.7 cm wide, 19 to 21 characters each (Hebei Provincial Institute of Cultural Relics, Dingzhou Han Tomb Bamboo Slips: Lunyu, Cultural Relics Press, 1997). The weight is an estimate. Excavation reports rarely give the weight of slips, so we take the Dingzhou size, a thickness of about 0.1 cm and air-dry bamboo at about 0.7 g per cubic centimetre: about 0.8 g a slip. That is why it says “est.” The grams are then put into Han-dynasty weights: a Qin–Han jin was about 250 g today, 16 liang to the jin, 24 zhu to the liang, 120 jin to the dan. Han weights, because the First Emperor of Qin is said to have weighed his bamboo documents by the dan each day (Shiji, Basic Annals of Qin Shi Huang).'), 'ja': ('トップページの竹簡の数え方', 'トップページ「今日読まれた章」のあとの竹簡の本数は、章の数に一章あたりの平均字数をかけ、一簡20字で割ったものです。平均字数は当サイトの底本の実数によります。『論語』は498章で15,914字、一章約32字。『道徳経』は81章で5,279字、一章約65字。『三字経』は一講約32字。一簡20字は定州漢墓出土の竹簡『論語』によります。簡の長さ約16.2センチ、幅約0.7センチ、一簡19〜21字です（河北省文物研究所定州漢墓竹簡整理小組『定州漢墓竹簡論語』文物出版社、1997年）。重さは推定です。発掘報告はふつう竹簡の重さを記さないため、定州簡の長さと幅、厚さ約0.1センチ、竹材の気乾密度約0.7グラム毎立方センチで見積もり、一本約0.8グラムとしました。グラムはさらに漢代の秤に直します。秦漢の一斤は今の約250グラム、一斤は十六両、一両は二十四銖、百二十斤が一石です。漢の秤を使うのは、秦の始皇帝が毎日読む竹簡を石で量ったと伝えられるからです（『史記』秦始皇本紀）。'), 'ko': ('첫 화면의 죽간은 이렇게 셉니다', '첫 화면 ‘오늘 읽힌 장’ 뒤의 죽간 수는 읽은 장 수에 장당 평균 글자 수를 곱하고, 죽간 한 매에 20자로 나눈 것입니다. 평균 글자 수는 이 사이트 저본의 실제 수입니다. 《논어》 498장 15,914자, 장당 약 32자. 《도덕경》 81장 5,279자, 장당 약 65자. 《삼자경》 한 강에 약 32자. 한 매 20자는 정주 한묘에서 나온 죽간 《논어》를 따랐습니다. 길이 약 16.2cm, 너비 약 0.7cm, 한 매에 19~21자입니다(河北省文物研究所定州漢墓竹簡整理小組, 『定州漢墓竹簡論語』, 文物出版社, 1997). 무게는 추정입니다. 발굴 보고서는 대개 죽간 무게를 적지 않아서, 정주 죽간의 길이·너비, 두께 약 0.1cm, 대나무 기건 밀도 약 0.7g/cm³로 어림해 한 매 약 0.8g으로 잡았습니다. 그램은 다시 한대 저울로 바꿉니다. 진한의 1근은 지금의 약 250g, 1근은 16냥, 1냥은 24수, 120근이 1석입니다. 한대 저울을 쓰는 것은 진시황이 날마다 읽을 죽간을 석으로 달았다고 전하기 때문입니다(『사기』 진시황본기).'), 'fr': ('Comment sont comptées les lattes de bambou de l’accueil', 'Le nombre de lattes après « Lus aujourd’hui » est le nombre de chapitres lus, multiplié par le nombre moyen de caractères par chapitre, divisé par 20 caractères par latte. Les moyennes viennent des textes de base du site : les Entretiens comptent 15 914 caractères en 498 chapitres, environ 32 par chapitre ; le Daodejing 5 279 en 81 chapitres, environ 65 ; le Classique des trois caractères environ 32 par leçon. Vingt caractères par latte : les Entretiens sur lattes de bambou de la tombe Han de Dingzhou, lattes d’environ 16,2 cm sur 0,7 cm, 19 à 21 caractères chacune (Institut des reliques culturelles du Hebei, Dingzhou Han mu zhujian Lunyu, Wenwu, 1997). Le poids est une estimation : les rapports de fouille ne donnent guère le poids des lattes ; nous prenons la taille de Dingzhou, une épaisseur d’environ 0,1 cm et un bambou sec à l’air d’environ 0,7 g/cm³, soit environ 0,8 g par latte. Les grammes sont ensuite convertis en poids Han : un jin des Qin et des Han valait environ 250 g, 16 liang au jin, 24 zhu au liang, 120 jin au dan. Poids Han, parce que le Premier Empereur des Qin, dit-on, pesait chaque jour ses documents sur bambou au dan (Shiji, annales de Qin Shi Huang).'), 'es': ('Cómo se cuentan las tablillas de bambú de la portada', 'El número de tablillas tras «Leídos hoy» es el número de capítulos leídos por el promedio de caracteres por capítulo, dividido entre 20 caracteres por tablilla. Los promedios salen de los textos base del sitio: las Analectas tienen 15 914 caracteres en 498 capítulos, unos 32 por capítulo; el Daodejing 5279 en 81, unos 65; el Clásico de tres caracteres unos 32 por lección. Veinte caracteres por tablilla siguen las Analectas en tablillas de bambú de la tumba Han de Dingzhou: unos 16,2 cm de largo y 0,7 cm de ancho, de 19 a 21 caracteres cada una (Instituto de Reliquias Culturales de Hebei, Dingzhou Han mu zhujian Lunyu, Wenwu, 1997). El peso es una estimación: los informes de excavación casi nunca dan el peso de las tablillas; tomamos el tamaño de Dingzhou, un grosor de unos 0,1 cm y bambú seco al aire de unos 0,7 g/cm³, unos 0,8 g por tablilla. Los gramos se pasan luego a pesos Han: un jin de los Qin y los Han equivalía a unos 250 g, 16 liang por jin, 24 zhu por liang, 120 jin por dan. Pesos Han, porque se cuenta que el Primer Emperador de Qin pesaba cada día sus documentos en bambú por dan (Shiji, anales de Qin Shi Huang).'), 'de': ('Wie die Bambusstreifen auf der Startseite gezählt werden', 'Die Zahl der Bambusstreifen nach „Heute gelesen“ ist die Zahl der gelesenen Kapitel mal die durchschnittliche Zeichenzahl pro Kapitel, geteilt durch 20 Zeichen pro Streifen. Die Durchschnitte stammen aus den Grundtexten dieser Seite: die Gespräche haben 15.914 Zeichen in 498 Kapiteln, etwa 32 pro Kapitel; das Daodejing 5.279 in 81 Kapiteln, etwa 65; der Drei-Zeichen-Klassiker etwa 32 pro Lektion. Zwanzig Zeichen pro Streifen folgen den Gesprächen auf Bambus aus dem Han-Grab von Dingzhou: Streifen etwa 16,2 cm lang und 0,7 cm breit, je 19 bis 21 Zeichen (Kulturgutinstitut Hebei, Dingzhou Han mu zhujian Lunyu, Wenwu, 1997). Das Gewicht ist geschätzt: Grabungsberichte nennen das Gewicht der Streifen kaum; wir nehmen die Dingzhou-Maße, eine Dicke von etwa 0,1 cm und lufttrockenen Bambus mit etwa 0,7 g/cm³, also rund 0,8 g pro Streifen. Die Gramm werden dann in Han-Gewichte umgerechnet: ein Jin der Qin und Han entsprach etwa 250 g, 16 Liang auf das Jin, 24 Zhu auf das Liang, 120 Jin auf das Dan. Han-Gewichte, weil der Erste Kaiser von Qin seine Bambusakten täglich nach dem Dan gewogen haben soll (Shiji, Annalen des Qin Shi Huang).'), 'vi': ('Số thẻ tre ở trang chủ được tính thế nào', 'Số thẻ tre sau dòng “Hôm nay có người đọc” bằng số chương đã đọc nhân số chữ trung bình mỗi chương, chia cho 20 chữ mỗi thẻ. Số chữ trung bình lấy từ bản gốc trên trang: Luận ngữ 498 chương, 15.914 chữ, khoảng 32 chữ một chương; Đạo đức kinh 81 chương, 5.279 chữ, khoảng 65; Tam tự kinh khoảng 32 chữ một bài. Hai mươi chữ mỗi thẻ theo Luận ngữ trên thẻ tre ở mộ Hán Định Châu: thẻ dài khoảng 16,2 cm, rộng khoảng 0,7 cm, mỗi thẻ 19 đến 21 chữ (Viện Di vật văn hóa Hà Bắc, Định Châu Hán mộ trúc giản Luận ngữ, NXB Văn Vật, 1997). Trọng lượng là ước tính: báo cáo khai quật thường không ghi trọng lượng thẻ; chúng tôi lấy kích thước thẻ Định Châu, độ dày khoảng 0,1 cm và tre khô gió khoảng 0,7 g/cm³, mỗi thẻ khoảng 0,8 g. Số gam sau đó đổi sang cân thời Hán: một cân thời Tần Hán khoảng 250 g ngày nay, một cân 16 lạng, một lạng 24 thù, 120 cân là một thạch. Dùng cân Hán vì tương truyền Tần Thủy Hoàng mỗi ngày cân thẻ tre tấu chương theo thạch (Sử ký, Tần Thủy Hoàng bản kỷ).'), 'id': ('Cara menghitung bilah bambu di beranda', 'Jumlah bilah bambu setelah “Dibaca hari ini” adalah jumlah bab yang dibaca dikali rata-rata aksara per bab, dibagi 20 aksara per bilah. Rata-ratanya diambil dari teks dasar situs ini: Analek 15.914 aksara dalam 498 bab, sekitar 32 per bab; Daodejing 5.279 dalam 81 bab, sekitar 65; Kitab Tiga Aksara sekitar 32 per pelajaran. Dua puluh aksara per bilah mengikuti Analek pada bilah bambu dari makam Han di Dingzhou: panjang sekitar 16,2 cm, lebar sekitar 0,7 cm, 19 sampai 21 aksara per bilah (Institut Peninggalan Budaya Hebei, Dingzhou Han mu zhujian Lunyu, Wenwu, 1997). Beratnya perkiraan: laporan ekskavasi jarang mencatat berat bilah; kami memakai ukuran Dingzhou, tebal sekitar 0,1 cm, dan bambu kering udara sekitar 0,7 g/cm³, kira-kira 0,8 g per bilah. Gramnya lalu diubah ke timbangan Han: satu jin zaman Qin–Han kira-kira 250 g sekarang, 16 liang per jin, 24 zhu per liang, 120 jin per dan. Timbangan Han, karena Kaisar Pertama Qin konon menimbang dokumen bambunya per dan setiap hari (Shiji, Riwayat Qin Shi Huang).'), 'ru': ('Как считаются бамбуковые планки на главной', 'Число бамбуковых планок после «Сегодня читали» — это число прочитанных глав, умноженное на среднее число знаков в главе и делённое на 20 знаков на планку. Средние взяты из базовых текстов сайта: в «Лунь юе» 15 914 знаков в 498 главах, около 32 на главу; в «Даодэцзине» 5279 знаков в 81 главе, около 65; в «Троесловии» около 32 на урок. Двадцать знаков на планку — по «Лунь юю» на бамбуковых планках из ханьской гробницы в Динчжоу: длина около 16,2 см, ширина около 0,7 см, по 19–21 знаку (Институт культурного наследия провинции Хэбэй, «Динчжоу Хань му чжуцзянь Луньюй», Вэньу, 1997). Вес — оценка: в отчётах о раскопках вес планок обычно не указывают; мы берём размеры динчжоуских планок, толщину около 0,1 см и воздушно-сухой бамбук около 0,7 г/см³, то есть около 0,8 г на планку. Граммы затем переводятся в ханьские меры веса: цинь-ханьский цзинь — около 250 г, 16 лян в цзине, 24 чжу в ляне, 120 цзиней в дане. Ханьские меры — потому что Первый император Цинь, по преданию, каждый день взвешивал свои бамбуковые доклады данями («Ши цзи», Основные записи о Цинь Ши-хуане).')}
for _k, _v in ZJ_TXT.items():
    if _k in DONE_TXT: DONE_TXT[_k]["zj"] = re.sub(r' (\{s\})', '\u00a0\\1', _v).replace('{s} ', '{s}\u00a0')  # 11-14：数字和单位不拆到两行
    if _k in DONE_TXT: DONE_TXT[_k]["zu"] = ZJ_UNIT.get(_k, ["dan", "jin", "liang", "zhu"])
# 主人 11-08：计数单位一律“儒者”（同 LIVE_PILL）；外文写成“X：数”避开单复数
for _k, _v in {"zh-Hans": ("今天 {d} 位儒者读完 · 累计 {t} 位", "今天 {d} 位儒者共读", "近 7 天被读 {n} 次"),
               "zh-Hant": ("今天 {d} 位儒者讀完 · 累計 {t} 位", "今天 {d} 位儒者共讀", "近 7 天被讀 {n} 次"),
               "en": ("Confucians finished today: {d} · in all: {t}", "Confucians reading it today: {d}", "Read {n} times in the last 7 days"),
               "ja": ("今日 {d} 人の儒者が読了 · 累計 {t} 人", "今日 {d} 人の儒者が共読", "直近7日で {n} 回読まれた"),
               "ko": ("오늘 유학자 {d}명 완독 · 누적 {t}명", "오늘 유학자 {d}명이 함께 읽음", "최근 7일 {n}회 읽힘"),
               "fr": ("Lettrés l’ayant lu aujourd’hui : {d} · en tout : {t}", "Lettrés aujourd’hui : {d}", "Lu {n} fois ces 7 derniers jours"),
               "es": ("Letrados que lo leyeron hoy: {d} · en total: {t}", "Letrados hoy: {d}", "Leído {n} veces en los últimos 7 días"),
               "de": ("Gelehrte heute fertig: {d} · insgesamt: {t}", "Gelehrte heute: {d}", "In den letzten 7 Tagen {n}-mal gelesen"),
               "vi": ("hôm nay {d} nhà nho đọc xong · tổng {t}", "hôm nay {d} nhà nho cùng đọc", "7 ngày qua được đọc {n} lần"),
               "id": ("Cendekiawan selesai hari ini: {d} · total: {t}", "Cendekiawan hari ini: {d}", "Dibaca {n} kali dalam 7 hari terakhir"),
               "ru": ("Книжники прочитали сегодня: {d} · всего: {t}", "Книжники сегодня: {d}", "Прочитано за 7 дней: {n}")}.items():
    if _k in DONE_TXT: DONE_TXT[_k].update(n=_v[0], gdn=_v[1], hn=_v[2])
HOT_TXT = {"zh-Hans": "热门章节", "zh-Hant": "熱門章節", "en": "Most-read chapters", "ja": "よく読まれている章", "ko": "많이 읽은 장", "fr": "Chapitres les plus lus", "es": "Capítulos más leídos", "de": "Meistgelesene Kapitel", "vi": "Chương được đọc nhiều", "id": "Bab paling banyak dibaca", "ru": "Самые читаемые главы"}  # 首页“热门章节”（11-11 主人：替换“最近讲的”，近 7 天阅读最多的五章）
for _k in DONE_TXT: DONE_TXT[_k]["hot"] = HOT_TXT.get(_k, HOT_TXT["en"])
def done_html(L, c):
    if not ANALYTICS.get("live"): return ""
    return f'<section class="donebox" data-c="{c}" hidden><button type="button" class="btn ghost">{DONE_TXT.get(L.code, DONE_TXT["en"])["b"]}</button></section>'
SHARE_TXT = {"zh-Hans": {"sh": "分享", "cp": "复制链接", "ok": "已复制", "card": "生成卡片", "save": "保存图片", "send": "发送图片", "tip": "微信、小红书、朋友圈：保存图片再发（手机上也可以长按图片保存），图上有二维码。", "scan": "扫码读懂这一章", "close": "关闭", "plats": [["微博", "weibo"], ["X", "x"], ["Telegram", "tg"]]}, "zh-Hant": {"sh": "分享", "cp": "複製連結", "ok": "已複製", "card": "生成卡片", "save": "儲存圖片", "send": "傳送圖片", "tip": "IG、小紅書、微信：儲存圖片再發（手機上也可以長按圖片儲存），圖上有 QR 碼。", "scan": "掃碼讀懂這一章", "close": "關閉", "plats": [["LINE", "line"], ["WhatsApp", "wa"], ["Facebook", "fb"], ["Messenger", "ms"], ["Threads", "threads"], ["X", "x"], ["微信", "wx"]]}, "en": {"sh": "Share", "cp": "Copy link", "ok": "Copied", "card": "Make a card", "save": "Save image", "send": "Send image", "tip": "For Instagram and similar apps, save the image and post it; the QR code leads back here.", "scan": "Scan to understand this chapter", "close": "Close", "plats": [["X", "x"], ["Facebook", "fb"], ["WhatsApp", "wa"], ["Reddit", "reddit"]]}, "ja": {"sh": "共有", "cp": "リンクをコピー", "ok": "コピーしました", "card": "カードを作る", "save": "画像を保存", "send": "画像を送る", "tip": "Instagram などは画像を保存して投稿してください。QR コードからこの章に戻れます。", "scan": "読み取って、この章を読み解く", "close": "閉じる", "plats": [["LINE", "line"], ["X", "x"], ["Facebook", "fb"]]}, "ko": {"sh": "공유", "cp": "링크 복사", "ok": "복사됨", "card": "카드 만들기", "save": "이미지 저장", "send": "이미지 보내기", "tip": "인스타그램 등은 이미지를 저장해 올려 주세요. QR 코드로 이 장에 돌아올 수 있습니다.", "scan": "스캔해서 이 장 제대로 이해하기", "close": "닫기", "plats": [["X", "x"], ["Facebook", "fb"], ["LINE", "line"]]}, "fr": {"sh": "Partager", "cp": "Copier le lien", "ok": "Copié", "card": "Créer une image", "save": "Enregistrer l’image", "send": "Envoyer l’image", "tip": "Pour Instagram et autres, enregistrez l’image puis publiez-la ; le QR code ramène ici.", "scan": "Scannez pour comprendre ce chapitre", "close": "Fermer", "plats": [["X", "x"], ["Facebook", "fb"], ["WhatsApp", "wa"]]}, "es": {"sh": "Compartir", "cp": "Copiar enlace", "ok": "Copiado", "card": "Crear imagen", "save": "Guardar imagen", "send": "Enviar imagen", "tip": "Para Instagram y similares, guarde la imagen y publíquela; el código QR lleva de vuelta aquí.", "scan": "Escanee para entender este capítulo", "close": "Cerrar", "plats": [["WhatsApp", "wa"], ["X", "x"], ["Facebook", "fb"]]}, "de": {"sh": "Teilen", "cp": "Link kopieren", "ok": "Kopiert", "card": "Bild zum Teilen", "save": "Bild speichern", "send": "Bild senden", "tip": "Für Instagram u. Ä. das Bild speichern und posten; der QR-Code führt hierher zurück.", "scan": "Scannen und dieses Kapitel verstehen", "close": "Schließen", "plats": [["WhatsApp", "wa"], ["X", "x"], ["Facebook", "fb"]]}, "vi": {"sh": "Chia sẻ", "cp": "Sao chép liên kết", "ok": "Đã sao chép", "card": "Tạo ảnh chia sẻ", "save": "Lưu ảnh", "send": "Gửi ảnh", "tip": "Với Instagram, Zalo…: lưu ảnh rồi đăng; mã QR dẫn về chương này.", "scan": "Quét để hiểu chương này", "close": "Đóng", "plats": [["Facebook", "fb"], ["X", "x"], ["Telegram", "tg"]]}, "id": {"sh": "Bagikan", "cp": "Salin tautan", "ok": "Tersalin", "card": "Buat gambar", "save": "Simpan gambar", "send": "Kirim gambar", "tip": "Untuk Instagram dan sejenisnya, simpan gambar lalu unggah; kode QR membawa kembali ke sini.", "scan": "Pindai untuk memahami bab ini", "close": "Tutup", "plats": [["WhatsApp", "wa"], ["Facebook", "fb"], ["X", "x"]]}, "ru": {"sh": "Поделиться", "cp": "Скопировать ссылку", "ok": "Скопировано", "card": "Сделать картинку", "save": "Сохранить", "send": "Отправить картинку", "tip": "Для Instagram и похожих приложений сохраните картинку и опубликуйте; QR-код ведёт сюда.", "scan": "Сканируйте, чтобы понять главу", "close": "Закрыть", "plats": [["Telegram", "tg"], ["VK", "vk"], ["WhatsApp", "wa"]]}}
# 分享图上的“日课”栏：节气日（北京时间，由 ephem 按太阳视黄经算出，2025—2040；每年 24 个字符＝小寒起各节气的日子，chr(48+日)）、节气名、七十二候
JIEQI_DAYS = {"2025": "5D3B5D4D5E5E7F7G7G8G7F7E", "2026": "5D4B5D5D5E5E7G7G7G8G7F7F", "2027": "5D4C6E5D6E6E7G8G8G8G7F7F", "2028": "6D4C5D4C5D5E6F7F7F8G7F6E", "2029": "5D3B5D4D5E5E7F7G7G8G7F7E", "2030": "5D4B5D5D5E5E7G7G7G8G7F7F", "2031": "5D4C6E5D6E6E7G8G8G8G7F7F", "2032": "6D4C5D4C5D5E6F7F7F8G7F6E", "2033": "5D3B5D4D5E5E7F7G7G8G7F7E", "2034": "5D4B5D5D5E5E7G7G7G8G7F7F", "2035": "5D4C6E5D5E6E7G7G8G8G7F7F", "2036": "6D4C5D4C5D5E6F7F7F8G7F6E", "2037": "5D3B5D4D5E5E7F7G7G8G7F7E", "2038": "5D4B5D5D5E5E7G7G7G8G7F7F", "2039": "5D4C6E5D5E6E7G7G8G8G7F7F", "2040": "6D4C5D4C5D5E6F7F7F8G7F6E"}
JIEQI_NAMES = {
 "zh": "小寒 大寒 立春 雨水 惊蛰 春分 清明 谷雨 立夏 小满 芒种 夏至 小暑 大暑 立秋 处暑 白露 秋分 寒露 霜降 立冬 小雪 大雪 冬至".split(),
 "ja": "小寒 大寒 立春 雨水 啓蟄 春分 清明 穀雨 立夏 小満 芒種 夏至 小暑 大暑 立秋 処暑 白露 秋分 寒露 霜降 立冬 小雪 大雪 冬至".split(),
 "ko": "소한 대한 입춘 우수 경칩 춘분 청명 곡우 입하 소만 망종 하지 소서 대서 입추 처서 백로 추분 한로 상강 입동 소설 대설 동지".split(),
 "vi": ["Tiểu hàn", "Đại hàn", "Lập xuân", "Vũ thủy", "Kinh trập", "Xuân phân", "Thanh minh", "Cốc vũ", "Lập hạ", "Tiểu mãn", "Mang chủng", "Hạ chí", "Tiểu thử", "Đại thử", "Lập thu", "Xử thử", "Bạch lộ", "Thu phân", "Hàn lộ", "Sương giáng", "Lập đông", "Tiểu tuyết", "Đại tuyết", "Đông chí"],
 "en": ["Minor Cold", "Major Cold", "Start of Spring", "Rain Water", "Awakening of Insects", "Spring Equinox", "Pure Brightness", "Grain Rain", "Start of Summer", "Grain Buds", "Grain in Ear", "Summer Solstice", "Minor Heat", "Major Heat", "Start of Autumn", "End of Heat", "White Dew", "Autumn Equinox", "Cold Dew", "Frost’s Descent", "Start of Winter", "Minor Snow", "Major Snow", "Winter Solstice"],
 "py": "Xiǎohán Dàhán Lìchūn Yǔshuǐ Jīngzhé Chūnfēn Qīngmíng Gǔyǔ Lìxià Xiǎomǎn Mángzhòng Xiàzhì Xiǎoshǔ Dàshǔ Lìqiū Chǔshǔ Báilù Qiūfēn Hánlù Shuāngjiàng Lìdōng Xiǎoxuě Dàxuě Dōngzhì".split(),
}
QISHIER_HOU = ("雁北乡 鹊始巢 雉始雊 鸡始乳 征鸟厉疾 水泽腹坚 东风解冻 蛰虫始振 鱼陟负冰 獭祭鱼 候雁北 草木萌动 桃始华 仓庚鸣 鹰化为鸠 玄鸟至 雷乃发声 始电 "
               "桐始华 田鼠化为鴽 虹始见 萍始生 鸣鸠拂其羽 戴胜降于桑 蝼蝈鸣 蚯蚓出 王瓜生 苦菜秀 靡草死 麦秋至 螳螂生 鵙始鸣 反舌无声 鹿角解 蜩始鸣 半夏生 "
               "温风至 蟋蟀居壁 鹰始挚 腐草为萤 土润溽暑 大雨时行 凉风至 白露降 寒蝉鸣 鹰乃祭鸟 天地始肃 禾乃登 鸿雁来 玄鸟归 群鸟养羞 雷始收声 蛰虫坯户 水始涸 "
               "鸿雁来宾 雀入大水为蛤 菊有黄华 豺乃祭兽 草木黄落 蛰虫咸俯 水始冰 地始冻 雉入大水为蜃 虹藏不见 天气上升地气下降 闭塞而成冬 鹖鴠不鸣 虎始交 荔挺出 蚯蚓结 麋角解 水泉动").split()
RW_LINE = {  # 人物卡上的一句台词（11-14 改：不用身份介绍，用一句见性格、说的是《论语》这部书的话；[台词, 出自哪一集（新写的留空）]）
    "youli": ["《论语》我读了三遍，每一遍都发现上一遍读错了。", ""],
    "zhaojin": ["读《论语》像写生，一句一句看下去，那个人就站起来了。", ""],
    "shouzhuo": ["一本《论语》，我装订过几百回，这回想翻开读读。", ""],
    "luchuan": ["一本《论语》，两千五百年没降过价。", ""],
    "liuqi": ["《论语》里的礼，我是用脚跳懂的。", ""],
    "shahela": ["我从西边来，《论语》是我学的第一本中文书。", ""],
}
DAIYAN = {  # 11-20 主人：五个栏目首页各请一位原创角色代言（问易“掌柜卡”同式）；只简繁，繁体由 to_hant 转
    "shuyuan/index.html": ["题名", "youli", "上官有理", "在年历上题个名吧。题了名还偷懒，我第一个跟你抬杠。", "读书最多、话说得最快的那一个，常和大家抬杠。"],
    "shumu/index.html": ["书架", "zhaojin", "孔照今", "一格一本书，像一排还没画完的画。先从《论语》这一格画起。", "十三经岛长大的姑娘，梦想做画家。"],
    "zhuanti/index.html": ["专题", "shouzhuo", "林守拙", "装书是把散页一根线穿起来。专题也一样：拿一个字，把散在各章的话穿成一本。", "林家书坊的手艺人，大家手里的书多半经过他的手。"],
    "search.html": ["检索", "lisa", "Lisa", "汪！记得一两个字就行，剩下的交给我的鼻子。", "守拙家的柯基，戴青色头巾。人到齐了，它才肯睡。"],
    "wenyi/index.html": ["问易", "luchuan", "陆川", "问什么事，写下来。卦起出来是什么，我原样给你，不添一个字。", "跑货的行商，规矩是“价可以喊，货不能编”。"],
    "duben.html": ["读本", "liuqi", "阮流绮", "读本不收钱。印出来放床头，一天一章，像每天练一段基本功。", "舞者，常被请去各家演出，看人看事很准。"],
}
RW_SHOU = SY.RW_SHOU  # 12-12 主人：网站先收起原创动画人物（栏目代言、首页日课半身像、分享人物卡、跟着谁读路线、书院角色与地图页不链不收录）
def daiyan(rel, text):  # 11-20 主人：卡片并进页头（标题栏或题名页大图），不另起一块，免得上下脱节
    d = None if RW_SHOU else DAIYAN.get(rel)
    if not d: return text
    tag, rid, nm, say, who = d
    nmh = f'<a href="/shuyuan/{rid}.html">{nm}</a>' if rid != "lisa" else nm
    txt = f'<div class="dyt"><b class="dyn">{nmh}</b><p class="dysay">{say}</p><span class="dywho">{who}</span></div>'
    _w, _h = __import__("PIL.Image", fromlist=["x"]).open(os.path.join(HERE, "assets", "lead", f"{rid}-ban.webp")).size  # 宽高照原图，免得样式没到时被拉变形
    img = f'<img class="dyimg" src="/assets/lead/{rid}-ban.webp" alt="{nm}，一孔录原创角色" width="{_w}" height="{_h}" decoding="async">'
    for head in ('<div class="chhead"><div class="wrap">', '<div class="syhero">'):
        a = text.find(head)
        if a < 0: continue
        b = text.find("</h1>", a) if head.startswith('<div class="chhead"') else text.find('<p class="syhbtn">', a)
        b = b + 5 if head.startswith('<div class="chhead"') else text.find("</p>", b) + 4
        cls = "chhead dyh" if head.startswith('<div class="chhead"') else "syhero dyh"
        out = text[:b] + txt + img + text[b:]
        return out[:a] + out[a:].replace(head, head.replace(head.split('"')[1], cls, 1), 1)
    return text
LEAD_WEEK = [["youli", "上官有理", ""], ["zhaojin", "孔照今", ""], ["shouzhuo", "林守拙", ""], ["luchuan", "陆川", ""], ["liuqi", "阮流绮", ""], ["shahela", "莎赫拉", ""],
             ["lisa", "Lisa", "汪！——守拙家的柯基，戴青色头巾。人到齐了，它才肯睡。"]]  # 首页今日《论语》一周七位领读人，星期一到星期日（11-14 主人：六人＋一狗）
def wk_js_only(h):  # wk_html 里“本周读了几天”的那段脚本
    i = h.find("<script>")
    return h[i:] if i >= 0 else ""
def share_x(D):
    """四种分享卡的每章数据（只《论语》）：七语译文（英日另在 TRI_TXT）、年历第几课与日期、出场的原创角色。"""
    tr = {}
    for lg in ("ko", "fr", "es", "de", "vi", "id", "ru"):
        f = os.path.join(HERE, "i18n", f"{lg}.json")
        if os.path.exists(f):
            for c, v in (json.load(open(f, encoding="utf-8")).get("chapters") or {}).items():
                if v.get("yw"): tr.setdefault(c, {})[lg] = v["yw"]
    for c, v in WJ_TR.items():  # 未讲章：韩法西俄四语只给分享卡用（11-14 主人：多语卡要备齐），在 tri-weijiang.json
        for lg in ("ko", "fr", "es", "ru"):
            if v.get(lg): tr.setdefault(c, {}).setdefault(lg, v[lg])
    nl = {}
    for r in (D.get("lx") or {}).get("nl") or []:
        for c in r["cs"]: nl.setdefault(c, [r["n"], r["m"], r["d"], r["q"] if c == r["c"] else ""])
    G = os.path.join(GAO_DIR, "_故事"); who, ppl = {}, {}
    try:
        for r in csv.DictReader(open(os.path.join(G, "人物.csv"), encoding="utf-8-sig")): ppl[r["名"]] = [r["id"], r["名"], r["一句关系"]] + RW_LINE.get(r["id"], [])
        for r in csv.DictReader(open(os.path.join(G, "出场.csv"), encoding="utf-8-sig")):
            ws = [ppl[n] for n in re.split(r"[、，,\s]+", r["人物"]) if n in ppl]
            if ws: who.setdefault(r["章号"], ws)
    except OSError: pass
    order = list(ppl.values())
    for c in set(D.get("qw") or {}) | set(D.get("pub") or []):
        x = {}
        if c in tr: x["tr"] = tr[c]
        if c in nl: x["nl"] = nl[c]
        if order and not RW_SHOU:
            p, n = (int(v) for v in c.split("."))
            x["who"] = who.get(c) or [order[(p * 7 + n) % len(order)]]
        SHARE_X[c] = x
    SHARE_ORDER[:] = order

SHARE_ORDER = []
def bk_share_x(key, k, p, n):
    """11-19 别的书也出人物卡、读经日历卡（向论语看齐）：人物照论语同规则轮换原创角色；日历卡 nl=[第几章, 0, 0, ""]，月日为 0＝按读的当天。"""
    x = SHARE_X.setdefault(key, {})
    if SHARE_ORDER and not RW_SHOU and "who" not in x: x["who"] = [SHARE_ORDER[(p * 7 + n) % len(SHARE_ORDER)]]
    x.setdefault("nl", [k, 0, 0, ""])

def rili_data():
    return {"jt": JIEQI_DAYS, "jn": JIEQI_NAMES["zh"], "hou": QISHIER_HOU}
SHARE_MORE = {"zh-Hans": "发给朋友…", "zh-Hant": "傳給朋友…", "en": "Send via…", "ja": "ほかのアプリで送る…", "ko": "다른 앱으로 보내기…", "fr": "Envoyer via…", "es": "Enviar con…", "de": "Senden über…", "vi": "Gửi qua…", "id": "Kirim lewat…", "ru": "Отправить через…"}
SHARE_HOLD = {"zh-Hans": "这个浏览器存不了，请长按上面的图片，选“保存图片”。", "zh-Hant": "這個瀏覽器存不了，請長按上面的圖片，選「儲存圖片」。", "en": "This browser can’t save it directly. Press and hold the image above to save it.", "ja": "このブラウザでは直接保存できません。上の画像を長押しして保存してください。", "ko": "이 브라우저에서는 바로 저장할 수 없습니다. 위 이미지를 길게 눌러 저장해 주세요.", "fr": "Ce navigateur ne peut pas l’enregistrer directement. Appuyez longuement sur l’image pour l’enregistrer.", "es": "Este navegador no puede guardarla directamente. Mantenga pulsada la imagen para guardarla.", "de": "Dieser Browser kann es nicht direkt speichern. Bild lange drücken, um es zu speichern.", "vi": "Trình duyệt này không lưu trực tiếp được. Hãy nhấn giữ ảnh phía trên để lưu.", "id": "Browser ini tidak bisa menyimpan langsung. Tekan lama gambar di atas untuk menyimpannya.", "ru": "Этот браузер не сохраняет напрямую. Нажмите и удерживайте картинку, чтобы сохранить её."}
def share_html(L, c, url, head, title, yw_text, gist, rend, bk=None):  # bk：别的书（道德经等）{"bk": 书名, "tot": 章数, "src": 底本, "src2": 底本（括注式）, "pf": 读过记录前缀}
    t = dict(SHARE_TXT.get(L.code, SHARE_TXT["en"]), hold=SHARE_HOLD.get(L.code, SHARE_HOLD["en"]))
    plats = "".join(f'<button type="button" data-p="{k}">{esc(n)}</button>' for n, k in t["plats"])
    yt = hant_plain(yw_text) if L.code in HANT_CARD and (bk is None or L.code == "zh-Hans") else ""  # 分享卡上的经文用繁体（古书字），页面正文不动
    d = json.dumps(dict({"c": c, "kn": SHARE_KEYS.get(c), "u": url, "h": head, "ti": title, "y": yw_text, "g": gist or "", "r": rend or "", "t": t, "tag": TAGLINE_L.get(L.code, "")}, **(dict(yt=yt) if yt and yt != yw_text else {}), **(bk or {})), ensure_ascii=False)
    tri = dict(TRI_TXT.get(c, {}), rl=rili_data(), tr=SHARE_X.get(c, {}).get("tr", {}))
    if yt: tri.update({k_: hant_plain(tri[k_]) for k_ in ("h", "y") if tri.get(k_)})
    return (f'<section class="sharebox"><button type="button" class="btn ghost shbtn"><svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path d="M12 3v12M7 8l5-5 5 5M5 13v6h14v-6" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>{t["sh"]}</button>'
            f'<div class="shpanel" hidden><button type="button" data-p="card" class="on">{t["card"]}</button><button type="button" data-p="sys" hidden>{SHARE_MORE.get(L.code, SHARE_MORE["en"])}</button><button type="button" data-p="copy">{t["cp"]}</button>{plats}</div>'
            f'<script type="application/json" class="shdata">{d.replace("</", "<\\/")}</script>'
            f'<script type="application/json" class="shtri">{json.dumps(tri)}</script>'
            f'<script type="application/json" class="shx">{json.dumps({k: v for k, v in SHARE_X.get(c, {}).items() if k != "tr"}, ensure_ascii=False).replace("</", "<\\/")}</script>{shi_tag(L)}</section>')
SHI_CACHE = {}
HANT_CARD = {"zh-Hans", "en", "ja", "ko", "fr", "es", "de", "vi", "id", "ru"}  # 11-14 主人：分享卡经文一律繁体；只改外文时去掉 zh-Hans
def shi_tag(L):  # 11-14 外文页四种分享卡的本语种文字（智器译，fill-<语种>.json）
    if L.code.startswith("zh") or not (FILL.get(L.code) or {}).get("c"): return ""
    if L.code not in SHI_CACHE:
        F = FILL[L.code]; C = F["c"]
        o = {k[3:]: v for k, v in C.items() if k.startswith("sh_")}
        o.update({k: C[k] for k in ("rec_note", "rec_ex", "rec_copied", "rec_code", "rec_im", "rec_paste", "rec_bad")})
        o.update(on=1, lg=L.code, sl=1 if L.code in WJ_FL else 0, tag=L.t("tagline"), lmd=C["lunar_md"], leap=C["lunar_leap"], after=C["cal_after"], today=C["cal_today"], lunar=C["cal_lunar"], zod=C["zodiac"],
                 fe={k[3:]: v for k, v in C.items() if k.startswith("fe_")}, jn=F.get("jq") or JIEQI_NAMES.get(L.code) or JIEQI_NAMES["en"], hou=F.get("hou") or [],
                 rw={k: [v["name"], v["line"]] for k, v in (F.get("lead") or {}).items()})
        SHI_CACHE[L.code] = f'<script type="application/json" class="shi">{json.dumps(o, ensure_ascii=False).replace("</", "<\\/")}</script>'
    return SHI_CACHE[L.code]
SHARE_X = {}  # 11-14 四种分享卡（原页、人物、多语、年历）用的每章附加数据：tr 七语译文、nl 年历课、who 原创角色
SHARE_KEYS = {}  # 章 → 分享图关键句（句号或句中字），章节起点.json 各集可写 "keys": {"1.16": 1}；缺省取首句
LANGDU = set(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "langdu.json"), encoding="utf-8"))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "langdu.json")) else set()  # 原文朗读（孔照今，11-11 主人定）：有音频的章，文件在 img.yikonglu.com/langdu/lunyu/<章>.mp3
LANGDU_TXT = {"zh-Hans": "音", "zh-Hant": "音", "en": "Audio", "ja": "音", "ko": "음성", "fr": "Audio", "es": "Audio", "de": "Audio", "vi": "Nghe", "id": "Audio", "ru": "Аудио"}  # 11-11 主人：按钮跟“译”一样大小并排，一个译一个音，不写谁的声音
LANGDU_TITLE = {"zh-Hans": "朗读原文", "zh-Hant": "朗讀原文"}
LANGDU_JS = ('<script>(function(){var B=document.currentScript.previousElementSibling,A=null;function st(p){B.setAttribute("aria-pressed",p?"true":"false")}'
             'B.addEventListener("click",function(){if(!A){A=new Audio(B.getAttribute("data-src"));B.ykA=A;B.dispatchEvent(new Event("ykaudio"));A.addEventListener("ended",function(){st(false)});A.addEventListener("pause",function(){st(false)});A.addEventListener("play",function(){st(true)})}if(A.paused)A.play().catch(function(){});else A.pause()})})();</script>')
LANGDU_DDJ = set(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "langdu-ddj.json"), encoding="utf-8"))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "langdu-ddj.json")) else set()  # 道德经原文朗读（11-13 主人要上），文件在 langdu/daodejing/<章>.mp3
LANGDU_MZ = set(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "langdu-mz.json"), encoding="utf-8"))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "langdu-mz.json")) else set()  # 11-19 孟子原文朗读（主人定做），文件在 langdu/mengzi/<章>.mp3
ZY_NOTE = "读音逐字核过，多音字按文义定。"
# 11-26 主人点卡“按今音，说明里注朱注旧读”（孟子修改单 v2 P01—P07）：朱注旧读今天字典不收的，注音用今音，本章读音说明补一句
MZ_JIUDU = {"6.1": "乘，朱注去声，读 shèng；今读 chéng。", "6.4": "羡，朱注延面反，读 yàn；今读 xiàn。", "9.9": "屈，朱注求勿反，读 jué；今读 qū。",
            "10.5": "柝，朱注音托，读 tuō；今读 tuò。", "11.6": "蓰，朱注音师，读 shī；今读 xǐ。", "13.9": "离，朱注力智反，读 lì；今读 lí。", "14.6": "茹，朱注音汝，读 rǔ；今读 rú。"}
# 11-26 主人定（周易修改单）：小畜、大畜卦名读 xù，观卦卦名读 guān，读音说明注朱注旧读；周易全书挑错的今音条同此
ZY_JIUDU = {"9": "小畜的“畜”，朱注读 chù；今读 xù。六四“血去惕出”的“去”，朱注读上声；今读 qù。", "26": "大畜的“畜”，朱注读 chù；今读 xù。九三“曰闲舆卫”的“曰”，本义说当作日月的“日”，读 rì。", "20": "卦名“观”，朱注读 guàn；今读 guān。", "59": "上九“涣其血去逖出”的“去”，朱注读上声；今读 qù。", "24": "初九“无祗悔”的“祗”，朱注读 qí；今读 zhī。", "28": "“栋桡”的“桡”，朱注读 nào；今读 náo。", "xx-5": "“无祗悔”的“祗”，朱注读 qí；今读 zhī。"}
def zy_tag(zy):  # 注音卡数据（tools/kaijuan.js 读）
    return f'<script type="application/json" class="zjzy">{json.dumps(zy, separators=(",", ":"))}</script>' if zy else ""


def langdu_btn(code, c, book="lunyu"):
    if c not in {"daodejing": LANGDU_DDJ, "sanzijing": globals().get("LANGDU_SZJ", set()), "mengzi": LANGDU_MZ}.get(book, LANGDU): return ""
    t = LANGDU_TITLE.get(code, LANGDU_TXT.get(code, "Audio"))
    return f'<button type="button" class="ldbtn" data-src="https://img.yikonglu.com/langdu/{book}/{c}.mp3" aria-pressed="false" title="{esc(t)}">{esc(LANGDU_TXT.get(code, "Audio"))}</button>' + LANGDU_JS
def langdu_html(code, c, book="lunyu"):  # 没有“译”按钮的页（外文章页）：单独一行放同样的小按钮
    b = langdu_btn(code, c, book)
    return f'<div class="dztools ldonly">{b}</div>' if b else ""
ZD_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zidian.json")  # 论语难字字典（11-11 主人要提前做）：点字看读音、朱注训诂、全书出处；读音与原文朗读同一张表
ZD = json.load(open(ZD_FILE, encoding="utf-8")) if os.path.exists(ZD_FILE) else {"occ": {}, "per": {}}
import zhuyin_biao as ZYB  # 12-18 访客走查可选 4：读音标朱注来源
ZYB_BUDUI = []  # 对不上、不标的行，建站末写清单
def zhuy_cell(L, c, x, pg):
    if not L.code.startswith("zh") or "." not in c: return ""
    st, s, p = ZYB.row_lab(ZD["per"].get(c), x["zi"], x["du"])
    if st == "none": return ""
    if st != "ok":
        if L.code == "zh-Hans": ZYB_BUDUI.append((c, x["zi"], x["pos"], x["du"], st, s))
        return ""
    du0 = re.sub(r"（.*?）", "", x["du"]).strip().split()[0]
    t = f"朱注读 {du0}：“{s}”"
    return f'<small class="zhuy" data-zi="{esc(x["zi"])}" data-du="{esc(du0)}" data-p="{p}">{esc(t)}{(" " + pg([p]).replace(L.t("pg", n=p), "看原页")) if p else ""}</small>'
def _zd_occ_from_zhuyin(ZD):
    """12-13 全站审查 P0-3：zidian.json 的 occ 只收了“有朱注或字典标注”的章（仁 rén 只 4 章，实有 59 章），难字页“全书共 N 章”与点字弹层“全书出处”都少算。
    改用逐字注音（数据/网站素材/_注音/<章>.json，与章页注音同一份）重算：某字某音在哪些章出现，就算哪些章；旧 occ 的章并进来（实测旧的全是新的子集）。"""
    d = os.path.join("/mnt/project-files/一孔学-内-自媒体/数据/网站素材", "_注音")
    if not os.path.isdir(d): return
    cno = lambda c: tuple(int(x) for x in c.split("."))
    occ = {k: set(v) for k, v in ZD["occ"].items()}; pos = {}
    for f in glob.glob(os.path.join(d, "*.json")):
        c = os.path.basename(f)[:-5]
        if not re.fullmatch(r"\d+\.\d+", c): continue
        zi = json.load(open(f, encoding="utf-8")).get("zi") or []
        if any("待核" in str(x[-1]) for x in zi): continue
        for j, x in enumerate(zi):
            k = f"{x[0]}|{x[1]}"; occ.setdefault(k, set()).add(c); pos.setdefault((c, k), []).append(j)
    ZD["occ"] = {k: sorted(v, key=cno) for k, v in occ.items()}
    ZD["zypos"] = pos  # (章, 字|音) → 该章汉字序号（不含标点，从 0 起），难字页取例句用
_zd_occ_from_zhuyin(ZD)
ZD_ON = os.environ.get("YK_ZIDIAN", "1") != "0"
ZHAI_OFF = os.environ.get("YK_ZHAI") == "off"
HD_OFF = os.environ.get("YK_HD") == "off"  # 11-16 改动单二：核对标记
HD_DAIHE = {}  # 章 → 待核未上的引文（parse_gao 里收）
# 11-16 改动单五（主人 12:45 定）：核对分三种、各自计数、都带日期、不往前补造。对外叫“一孔审片版”“智器核”“读者报错后改过”（看片定版只指视频，不说网页文字是人核的）。
HD3_DB = "/mnt/project-files/一孔学-内-自媒体/数据/网站素材/_定版记录/dingban.json"  # 定版线程从看片台 log.jsonl 与发布单状态注导出：[{ep, ver, at, src}]
HD3_ZQ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hedui_zq.json")  # 智器核：每章核对状态指纹与日期
HD3_BASE = "2026-11-16"  # 这天之前已核过的，日期一律写“11-16 以前”，不补具体哪天

def hd3_load(D, today):
    """返回 {"yk": {章: [(日期, 版本), …]}, "zq": {章: (日期, 是否首轮)}, "rd": {章: [勘误行, …]}}。"""
    ep2c = {}
    for c, (name, _) in D["ch2ep"].items(): ep2c.setdefault(name, []).append(c)
    yk = {}
    if os.path.exists(HD3_DB):
        for r in json.load(open(HD3_DB, encoding="utf-8")):
            if not r.get("at") or not r.get("ep") or r.get("book", "论语") != "论语": continue  # 没记时刻的不收；章页标记现只有《论语》
            name = str(r["ep"]).split("-")[-1]
            for c in ep2c.get(name, ()): yk.setdefault(c, []).append((r["at"][:10], str(r.get("ver") or "")))
    for c in yk: yk[c] = sorted(set(yk[c]))
    zq = json.load(open(HD3_ZQ, encoding="utf-8")) if os.path.exists(HD3_ZQ) else {}
    on = (D.get("zhuju") or {}).get("on", set())
    for c in D["pub"]:
        g = D["gao"].get(c, {"cites": [], "reads": []})
        gl0 = {k.split("|")[0] for _, _, k, gg, _ in ZD["per"].get(c, []) if gg}
        sig = f'{int(c in on)}|{sum(1 for x in g["cites"] if x["pages"])}|{sum(1 for x in g["reads"] if x["zi"] in gl0)}|{",".join(sorted(set(g.get("qw_pages") or [])))}'
        old = zq.get(c)
        if not old: zq[c] = [sig, today, today <= HD3_BASE]
        elif old[0] != sig: zq[c] = [sig, today, False]
    json.dump(zq, open(HD3_ZQ, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    rd = {}
    for r in D["kw"]:
        # 12-13 全站审查：位置栏写成“13.18（视频 11:44）”的也认（以前只认纯章号，子路 13.18 来信勘误章页显示“暂无”）
        _m = re.match(r"(\d+\.\d+)(?![\d.])", r[2] or "")
        if kw_reader(r) and _m and (r[1].startswith("网站论语") or r[1].startswith("视频 论语") or "论语" in r[1]): rd.setdefault(_m.group(1), []).append(r)
    return {"yk": yk, "zq": {c: (v[1], v[2]) for c, v in zq.items()}, "rd": rd}

def hd3_date(d, base): return "11-16 以前" if base else d
# 可摘段（十一项之 2）：11-15 主人看过 1.1 样张说“过”，铺到全部已讲章；YK_ZHAI=off 可关
FQ_OFF = os.environ.get("YK_FQ") == "off"  # 11-16 改动单三：诸家分歧块
def zx(code, c, j, x):  # 句里难字加点线，点了弹小卡（只在中文页）
    if not (ZD_ON and code.startswith("zh")): return esc(x)
    m = {o: k for jj, o, k, g, s in ZD["per"].get(c, []) if jj == j}
    if not m: return esc(x)
    return "".join(f'<b class="nz" data-o="{j}.{o}">{esc(ch)}</b>' if o in m else esc(ch) for o, ch in enumerate(x))
ZI_JS = """<div id="zipop" class="zipop" hidden role="dialog"><div class="zh"><b class="zz"></b><span class="zp"></span><button type="button" class="zx" aria-label="关闭">×</button></div><p class="zg"></p><p class="zo"></p></div>
<script>(function(){var D=JSON.parse(document.getElementById('zidata').textContent),P=document.getElementById('zipop'),cur=null;
function off(){P.hidden=true;if(cur)cur.classList.remove('on');cur=null}
function show(z){var it=D.i[z.dataset.o];if(!it)return;if(cur)cur.classList.remove('on');cur=z;z.classList.add('on');
P.querySelector('.zz').textContent=it[0];P.querySelector('.zp').textContent=it[1];
var g=P.querySelector('.zg');g.textContent='';if(it[2]){g.appendChild(document.createTextNode(it[2]));var s=document.createElement('small');s.textContent='（'+it[3]+'）';g.appendChild(s)}g.hidden=!it[2];
var o=P.querySelector('.zo'),L=D.o[it[0]+'|'+it[1]]||[];o.textContent='全书读 '+it[1]+' 的「'+it[0]+'」共 '+L.length+' 章：';
L.forEach(function(x,i){if(i)o.appendChild(document.createTextNode(' '));var a=document.createElement(x[0]===D.c?'b':'a');a.textContent=x[0];if(x[0]!==D.c)a.href=x[1];o.appendChild(a)});var U=D.u&&D.u[it[0]+'|'+it[1]];if(U){var ua=document.createElement('a');ua.className='zil';ua.href=U;ua.textContent='这个字的专页 ›';o.appendChild(document.createElement('br'));o.appendChild(ua)}
var r=z.getBoundingClientRect();P.hidden=false;P.style.top=(window.scrollY+r.bottom+6)+'px';P.style.left=Math.max(8,Math.min(window.scrollX+r.left-12,document.documentElement.clientWidth-P.offsetWidth-8))+'px';var pr=P.getBoundingClientRect();if(pr.bottom>innerHeight)window.scrollBy({top:pr.bottom-innerHeight+12,behavior:'smooth'})}
document.addEventListener('click',function(e){var z=e.target.closest&&e.target.closest('.nz');if(z){e.stopPropagation();e.preventDefault();if(cur===z)off();else show(z);return}
if(!P.hidden&&!P.contains(e.target))off();else if(e.target.closest&&e.target.closest('.zx'))off()},true);
document.addEventListener('keydown',function(e){if(e.key==='Escape')off()})})();</script>"""
def zi_tail(code, c, P):
    if not (ZD_ON and code.startswith("zh")) or c not in ZD["per"]: return ""
    items = {f"{j}.{o}": [k.split("|")[0], k.split("|")[1], g, s] for j, o, k, g, s in ZD["per"][c]}
    occ = {k: [[x, f"{P}lunyu/{PIAN[x.split('.')[0]][1]}/{x.split('.')[1]}.html"] for x in ZD["occ"].get(k, [])] for k in sorted({r[2] for r in ZD["per"][c]})}
    zu = ZZ.urls_map(ZD, P); zu = {k: zu[k] for k in occ if k in zu}
    d = json.dumps({"i": items, "o": occ, "c": c, "u": zu}, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/json" id="zidata">{d}</script>' + ZI_JS
LEGGE = (json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", "legge-en.json"), encoding="utf-8")).get("chapters") or {}) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", "legge-en.json")) else {}  # 11-19 主人定：英文页自译为主，加 Legge 1861 公版译文对照（Standard Ebooks 本；乡党 Legge 第 14 章并入朱注 10.13）
_sq = lambda t: t.translate({0x2018: "'", 0x2019: "'", 0x201c: '"', 0x201d: '"'})  # 中文字体下弯引号占全角，英文段落用直引号
def legge_html(code, c):
    if code != "en" or c not in LEGGE: return ""
    return ('<details class="legge"><summary>Compare: James Legge&#39;s translation (1861)</summary>' + "".join(f"<p>{esc(_sq(x))}</p>" for x in LEGGE[c])
            + '<p class="note">James Legge, <i>Confucian Analects</i>, in <i>The Chinese Classics</i>, vol. I (1861). Public domain; text from the Standard Ebooks edition. Legge mostly follows Zhu Xi; where his wording and ours differ, the Chinese text and Zhu Xi&#39;s commentary decide.</p></details>')
WJ_TR = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", "tri-weijiang.json"), encoding="utf-8")) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", "tri-weijiang.json")) else {}  # 未讲章原文英日译（分享图用）
# 11-14 外文补译（智器译，见 tools/i18n/fill-<语种>.json）：界面漏译、首页日历与领读人、四种分享卡、关系图页框；nianli-tr.json 是年历 365 课“今日一句”九种外文
FILL = {}
for _l in ("en", "ja", "ko", "fr", "es", "de", "vi", "id", "ru"):
    _f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", f"fill-{_l}.json")
    if os.path.exists(_f): FILL[_l] = json.load(open(_f, encoding="utf-8"))
NLTR = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", "nianli-tr.json"), encoding="utf-8")) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", "nianli-tr.json")) else {}
WJ_FL = ("en", "ja")  # 未讲章出页的外文（11-13：译文现成 tri-weijiang.json；其余七语没有译文，先不出空壳页，外文页未讲章仍链简体）
CH_TITLES = {f[7:-5]: json.load(open(os.path.join(HERE, "i18n", f), encoding="utf-8"))["chapters"] for f in os.listdir(os.path.join(HERE, "i18n")) if f.startswith("titles-") and f.endswith(".json")}  # 11-27 外文章名补表（数据，不进代码）


def wj_tr_title(code, c):
    """外文未讲章标题：取译文首句（去掉“The Master said:”“先生が言われた。”一类引导语），英文最长 64 字母，日文 24 字。"""
    t = (WJ_TR.get(c, {}).get(code) or "").strip()
    if not t: return ""
    if code == "ja":
        t = re.sub(r"^[^、。「」]{1,6}(?:が言われた|が言った|が問うた)。", "", t)
        s = ""
        for m in re.finditer(r"[^。？！]+[。？！]?", t):
            s += m.group(0)
            if len(s) >= 8: break
        s = (s or t).rstrip("。").lstrip("「『")
        if "「" not in s: s = s.replace("」", "")
        return s if len(s) <= 24 else s[:23] + "…"
    t = re.sub(r"^(?:The Master|Confucius|[A-Z][a-z]+(?: [A-Z][a-z]+)?) (?:said|asked)(?: to [A-Z][a-z]+(?: [A-Z][a-z]+)?)?:\s+", "", t)
    s = ""
    for m in re.finditer(r"[^.?!;]+[.?!;]?", t):
        s += m.group(0)
        if len(s) >= 24: break
    s = (s or t).strip().rstrip(".;").lstrip("'\"‘“")
    if len(s) > 64:
        s = s[:64]
        s = (s.rsplit(" ", 1)[0] if " " in s[32:] else s).rstrip(" ,;:") + "…"
    return s[:1].upper() + s[1:]
WJ_UI = {  # 外文未讲章与闯关、检索新功能的界面字（11-13 主人：各语言功能尽量一致）
 "en": {"wj_tag": "not yet covered", "wj": "not yet covered", "wj_lead": "The video for this chapter is still in production. For now this page gives the original text, the facsimile page, a working translation and the commentary; the full reading follows when the video is out.",
        "wj_bh_note": "Draft plain-Chinese rendering following Zhu Xi; it will be checked when the chapter is covered.", "wj_src": "Text: Zhu Xi's Collected Commentaries on the Analects (Sibu Beiyao edition), page {n} of the base edition.",
        "wj_yang": "Yang Bojun's Lunyu yizhu numbers this chapter {y}.", "wj_pane": "Facsimile", "wj_vid": "The video for this chapter is in production and will appear here. Follow Yikonglu to see it first:",
        "wj_an_note": "Yikonglu's reading of this chapter is in Chinese for now; the English version comes with the video.", "wj_deep_zx": "Zhu Xi's commentary, line by line", "wj_deep_zx_p": "Zhu Xi's own words on each line of this chapter, each checked against the base-edition page. Other commentators are added when the chapter is covered.",
        "th_ju": "Line", "wj_cd_none": "",
        "search_none": "Nothing found. Covered chapters are indexed in full; other chapters by original text and translation.",
        "s_new": "Recently covered", "s_feed": "Subscribe", "s_last": "Last read"},
 "ja": {"wj_tag": "未講", "wj": "未講", "wj_lead": "この章の動画は制作中です。サイトでは先に原文・原頁・作業訳と注を載せ、動画の公開後に講読を補います。",
        "wj_bh_note": "現代中国語訳は朱注に沿った初稿です。講読時に見直します。", "wj_src": "原文は朱熹『論語集注』（四部備要本）、底本第 {n} 頁による。",
        "wj_yang": "楊伯峻『論語訳注』ではこの章を {y} とする。", "wj_pane": "原頁", "wj_vid": "この章の動画は制作中で、公開されたらここに載せます。一孔録をフォローすると、いち早く見られます：",
        "wj_an_note": "この章の一孔之見は今のところ中国語のみです。日本語版は動画とともに出します。", "wj_deep_zx": "朱熹集注・句ごとの原文", "wj_deep_zx_p": "この章の各句についての朱注の原文。いずれも底本の頁と照合済みです。諸家の説は講読時に補います。",
        "th_ju": "句", "hj_h": "本句の互見", "hj_note": "注", "hj_book": "論語の他の箇所", "hj_other": "他書の出典", "hj_zb": "この章の諸注", "bb_link": "版本について", "zt_none": "既講の章にはまだありません。",
        "search_none": "見つかりませんでした。既講の章は全文、未講の章は原文と訳で検索できます。",
        "s_new": "最近講じた章", "s_feed": "更新を購読", "s_last": "前回の続き"},
 "ko": {"s_new": "최근 강독한 장", "s_feed": "구독", "s_last": "마지막으로 읽은 곳"},
 "fr": {"s_new": "Derniers chapitres lus", "s_feed": "S’abonner", "s_last": "Dernière lecture"},
 "es": {"s_new": "Capítulos recientes", "s_feed": "Suscribirse", "s_last": "Última lectura"},
 "de": {"s_new": "Zuletzt besprochen", "s_feed": "Abonnieren", "s_last": "Zuletzt gelesen"},
 "vi": {"s_new": "Chương mới giảng", "s_feed": "Theo dõi", "s_last": "Lần trước đọc đến"},
 "id": {"s_new": "Bab terbaru", "s_feed": "Langganan", "s_last": "Terakhir dibaca"},
 "ru": {"s_new": "Недавно разобранные главы", "s_feed": "Подписаться", "s_last": "Последнее прочитанное"},
}
TRI_TXT = {}  # 章 → 分享图三语（简体原文、英、日），各语种同一张；ascii 转义，繁体整页转换时不动
TAGLINE_L = {"zh-Hans": "从《论语》开始 · 对着原页读经典", "zh-Hant": "從《論語》開始 · 對著原頁讀經典"}
MEIRI_TXT = {"zh-Hans": {"h": "今日《论语》", "read": "读这一章", "card": "生成卡片", "plan": "百日读完《论语》"}, "zh-Hant": {"h": "今日《論語》", "read": "讀這一章", "card": "生成卡片", "plan": "百日讀完《論語》"}}
LANG_SHORT = {"zh-Hans": "简", "zh-Hant": "繁", "en": "EN", "ja": "日", "ko": "한", "fr": "FR", "es": "ES", "de": "DE", "vi": "VI", "id": "ID", "ru": "RU"}
LIVE_PILL = {"zh-Hans": "{o} 儒者在读 · 累计 {t}", "zh-Hant": "{o} 儒者在讀 · 累計 {t}", "en": "Confucians reading: {o} · total {t}", "ja": "{o} 人の儒者が読書中 · 累計 {t}", "ko": "유학자 {o}명 읽는 중 · 누적 {t}", "fr": "Lettrés en lecture : {o} · {t} en tout",
             "es": "Letrados leyendo: {o} · {t} en total", "de": "Gelehrte lesen: {o} · {t} gesamt", "vi": "{o} nhà nho đang đọc · {t} lượt", "id": "Cendekiawan membaca: {o} · total {t}", "ru": "Книжники читают: {o} · всего {t}"}
# 11-16 主人：累计＝碳基＋硅基；11-19 主人改：只计真人设备，机器来读不再加进累计（分开的数仍在计数服务 /bot 看）
LIVE_NOTE = {"zh-Hans": "（11 月 19 日起只计真人读者；12 月 5 日起另外不计机房网络的自动访问）", "zh-Hant": "（11 月 19 日起只計真人讀者；12 月 5 日起另外不計機房網路的自動訪問）",
             "en": " (from 19 Nov 2026, human readers only; from 5 Dec 2026, automated visits from data-centre networks are also excluded)", "ja": "（2026年11月19日から人の読者のみ。12月5日からはデータセンター網からの自動アクセスも数えません）"}
# 11-09 晚主人定：不再显示、也不再统计“来自几个国家和地区”
# 主人 11-08：单位用“儒者”，来的都是儒者；外文取各语里读书人的说法（英文 Confucians、越南 nhà nho、法 lettrés），写成“X：数”免得单复数不合
LIVE_TXT = {"zh-Hans": "此刻 {o} 位儒者在读 · 已有 {t} 位儒者来过", "zh-Hant": "此刻 {o} 位儒者在讀 · 已有 {t} 位儒者來過",
            "en": "Confucians reading now: {o} · Confucians so far: {t}", "ja": "いま {o} 人の儒者が読書中 · これまで {t} 人の儒者が来訪", "ko": "지금 유학자 {o}명이 읽는 중 · 지금까지 유학자 {t}명",
            "fr": "Lettrés en lecture : {o} · lettrés venus jusqu’ici : {t}", "es": "Letrados leyendo ahora: {o} · letrados hasta hoy: {t}", "de": "Gelehrte lesen gerade: {o} · bisher {t} Gelehrte",
            "vi": "{o} nhà nho đang đọc · {t} nhà nho đã ghé", "id": "Cendekiawan sedang membaca: {o} · cendekiawan sejauh ini: {t}", "ru": "Сейчас читают книжники: {o} · всего книжников: {t}"}

FOLD_RE = re.compile(r'<section class="sec ([^"]*)"((?: id="[^"]*")?)><h2>(.*?)</h2>(.*?)</section>', re.S)
READS_RE = re.compile(r'<section class="sec reads"><h2><i>音</i>([^<]*)(.*?)</h2>(.*?)</section>', re.S)
def he_yin(h):  # 11-20 主人：折叠目录两个“音”合一。有逐句拼音块时，读音表并进去当小节（外文页没有逐句块，读音表照旧单列）
    m = READS_RE.search(h)
    if not m or 'id="zhuyin"' not in h: return h
    h = h[:m.start()] + h[m.end():]
    blk = f'<div class="reads" id="duyin"><h3>本章多音字怎么读{m.group(2)}</h3>{m.group(3)}</div>'
    i = h.find('id="zhuyin"'); j = h.find('</p>', i)
    return h[:j + 4] + blk + h[j + 4:]
ZB_RE = re.compile(r'<section class="sec zhuben" id="zhuben"><h2><i>家</i>(.*?)</h2>(.*?)</section>', re.S)
def he_zhujia(h, fq, lab="诸家怎么说"):  # 11-20 主人：“诸家分歧”框、“各家注本”都并进“诸家怎么说”一块。顺序：古人说法 → 讲法不同处 → 各家注本原文与原页；有分歧的章标题标“有分歧”
    zb = ""
    m = ZB_RE.search(h)
    if m:
        h = h[:m.start()] + h[m.end():]
        zb = f'<div class="zhuben" id="zhuben"><h3>{m.group(1)}</h3>{m.group(2)}</div>'
    if not fq and not zb: return h
    tag = '<span class="fqtag">有分歧</span>' if fq else ""
    m = re.search(r'<section class="sec sec-说"><h2>(.*?)</h2>(.*?)</section>', h, re.S)
    if m: return h[:m.start()] + f'<section class="sec sec-说"><h2>{m.group(1)}{tag}</h2>{m.group(2)}{fq}{zb}</section>' + h[m.end():]
    k = h.find('<section class="sec cites"'); k = k if k >= 0 else len(h)  # 没有“说”块的章：单起一块“说”，装分歧和各家注本
    return h[:k] + f'<section class="sec sec-说"><h2><i>说</i>{lab}{tag}</h2>{fq}{zb}</section>' + h[k:]
def fold(h):  # 下半各节收成可点开的 <details>；锚点跳进来时由 FOLD_JS 自动展开
    return FOLD_RE.sub(lambda m: f'<details class="sec fold {m.group(1)}"{m.group(2)}><summary><h2>{m.group(3)}</h2></summary>{m.group(4)}</details>', h)
FOLD_JS = """<script>(function(){function op(){var h=decodeURIComponent(location.hash.slice(1));if(!h)return;var e=document.getElementById(h);if(!e)return;var d=e.closest("details");while(d){d.open=true;d=d.parentElement&&d.parentElement.closest("details")}setTimeout(function(){if(window.ykToT)window.ykToT(e);else e.scrollIntoView()},0)}addEventListener("hashchange",op);op();document.addEventListener("click",function(ev){var a=ev.target.closest&&ev.target.closest('a[href^="#"]');if(a&&a.getAttribute("href")==location.hash)op()});var b=document.querySelector(".foldall");if(b)b.onclick=function(){var ds=document.querySelectorAll(".deep details.fold"),o=[].some.call(ds,function(d){return!d.open});[].forEach.call(ds,function(d){d.open=o});b.textContent=o?b.dataset.c:b.dataset.o}})();</script>"""
def cta_html(L, P):  # 上半末尾：免费读本、问一孔两张卡
    W = lang_tab(WEN, L.code)
    return (f'<div class="ctas"><a href="{P}duben.html"><b>{L.t("db_link")}</b><span>{L.t("cta_db_p")}</span></a>'
            f'<a href="{P}about.html#wen"><b>{W["link"]}</b><span>{L.t("cta_wen_p")}</span></a></div>')

def meta_desc(L, title, rend, yw):  # 外语章页摘要：先本语言（标题＋译文），原文放后，读者在搜索结果里先看到自己的语言
    if not rend: return f"{yw[:40]}… {L.t('book_lead')}"
    d = f"{title} — {rend}"
    cap = 90 if L.code in ("ja", "ko") else 150
    if len(d) > cap:
        d = d[:cap]
        if " " in d[cap // 2:]: d = d.rsplit(" ", 1)[0]
        d = d.rstrip(" ,.;:，。") + "…"
    return d

MCP_URL = "https://yikonglu-mcp.yikonglu.workers.dev/mcp"
def jieru_page(L, P):
    """11-15 主人同意推广连接器：“接入智器”页 /jieru/（文案 评审/2026-11-15-连接器推广/接入页-文案-v1.md），只简繁。"""
    cb = lambda t: f'<div class="jrcode"><pre><code>{esc(t)}</code></pre><button type="button" class="jrcp">复制</button></div>'
    rows = [("按字句查", "lunyu_search", "给章号（如 1.1）或几个字（如“学而时习之”），找到对应的章，返回原文和网址。"),
            ("取一章", "lunyu_chapter", "一章的原文、底本页码和原页图。已经讲读过的章，另有分句、白话、一孔之见、朱熹注引文。"),
            ("这一章连着哪里", "lunyu_related", "书内互见、同问异答、人物、场合、和《三字经》《道德经》等书的对读、异文、读法之争。"),
            ("今天读哪一章", "lunyu_today", "《论语》年历：一年读完全书，每天一课。不给日期就是今天。"),
            ("能查哪些书", "yikonglu_books", "列出可查的书、底本、章数和章号写法。"),  # 12-09 主人点卡：连接器接进孟子、道德经、三字经、大学中庸、周易
            ("各书按字句查", "yikonglu_search", "在《论语》《孟子》《道德经》《三字经》《大学》《中庸》《周易》里按字句或章号查，可只查一本。"),
            ("各书取一章", "yikonglu_chapter", "给书和章号，返回原文、白话、一孔之见（有的章才有）、注家引文和底本页码、原页图、本章网址。注家照各书：孟子朱熹集注与赵岐注，道德经王弼注，三字经王相训诂，大学中庸朱熹章句，周易朱熹本义。")]
    tb = "".join(f'<tr><th scope="row">{a}<small>（{b}）</small></th><td>{c}</td></tr>' for a, b, c in rows)
    js_cfg = '{\n  "mcpServers": {\n    "yikonglu": { "url": "' + MCP_URL + '" }\n  }\n}'
    # 12-17 主人点卡提前做“公开 MCP 接入页”：Cursor 安装链接 config 用 base64 的配置 JSON；VS Code 用 vscode:mcp/install? 加网址编码的 JSON（带 name）
    cursor_link = "cursor://anysphere.cursor-deeplink/mcp/install?name=yikonglu&config=" + __import__("urllib.parse").parse.quote(__import__("base64").b64encode(json.dumps({"url": MCP_URL}, separators=(",", ":")).encode()).decode())
    vscode_link = "vscode:mcp/install?" + __import__("urllib.parse").parse.quote(json.dumps({"name": "yikonglu", "type": "http", "url": MCP_URL}, separators=(",", ":")))
    body = (f'<div class="chhead"><div class="wrap">{MT(L)}<p class="crumb"><a href="{P}lunyu/">《论语》</a></p><h1><span class="no">免费 · 不用注册 · 不用密钥</span>在智器里查《论语》等七部经典</h1></div></div>'
            f'<main class="wrap narrow jieru"><p class="lead">一孔录有一个公开的连接器。把它加进 Claude 等智器（AI 助手），问起《论语》《孟子》《道德经》《三字经》《大学》《中庸》《周易》，智器就能直接查一孔录：原文、白话、注家引文和原书页码，还有原页图，每次都附上本章网址，回来就能核对。</p>'
            f'<h2 class="ph">连接器地址</h2>{cb(MCP_URL)}<p class="note">这是一个标准的 MCP 远程连接器（Streamable HTTP）。中国大陆部分网络可能连不上这个地址。</p>'
            f'<h2 class="ph">能查什么</h2><table class="jrtab"><tbody>{tb}</tbody></table>'
            '<p>《论语》底本是朱熹《论语集注》（《四部备要》本），全书 498 章；《孟子》用朱熹《孟子集注》并引赵岐注，《道德经》用王弼注本，《三字经》对王相《三字经训诂》，《大学》《中庸》用朱熹章句，《周易》用朱熹《周易本义》。分章和章号都与本站一致，只收本站已上线的内容。</p>'
            f'<p>哪几部能用连接器查、哪几部能整本下载，见下表；下载在<a href="{P}kaifang.html">开放数据页</a>，每份数据有自己的 Zenodo DOI 和 Hugging Face 数据集。</p>{shu_matrix(P)}'
            f'<h2 class="ph">怎么加</h2><p>用 Cursor 或 VS Code 的，点下面的按钮就能装（电脑上要先装好该软件，点了会弹出确认框）；其余照各自的步骤做，一两分钟的事。</p>'
            f'<p class="jrbtn"><a class="btn" href="{esc(cursor_link)}">一键加到 Cursor</a> <a class="btn" href="{esc(vscode_link)}">一键加到 VS Code</a></p>'
            '<h3>Claude（网页版、桌面版）</h3><ol><li>打开“设置”里的“连接器”（Connectors）。</li><li>选“添加自定义连接器”，名称填“一孔录”，地址粘贴上面那一行。</li><li>回到对话，在工具菜单里打开“一孔录”，就可以问了。</li></ol>'
            '<h3>ChatGPT</h3><ol><li>要用付费账号，免费账号加不了自定义连接器。</li><li>在“设置”里找到“应用与连接器”（Apps &amp; Connectors），进“高级设置”，打开“开发者模式”（Developer mode）。</li><li>点“创建”，名称填“一孔录”，地址粘贴上面那一行，认证选“无”（No authentication），保存。</li><li>新开对话，在“+”里选“一孔录”再问。</li></ol><p class="note">ChatGPT 的菜单名常改，找不到就在设置里搜“连接器”或“开发者模式”。</p>'
            f'<h3>Claude Code</h3>{cb("claude mcp add --transport http yikonglu " + MCP_URL)}'
            f'<h3>Codex（OpenAI 命令行）</h3>{cb("codex mcp add yikonglu --url " + MCP_URL)}'
            f'<h3>Gemini CLI</h3>{cb("gemini mcp add --transport http yikonglu " + MCP_URL)}'
            '<h3>Cherry Studio（可配 DeepSeek、通义千问等国内模型）</h3><ol><li>“设置”→“MCP 服务器”→“添加服务器”。</li><li>名称填“一孔录”，类型选“可流式传输的 HTTP”（streamableHttp），URL 粘贴上面那一行，保存并打开开关。</li><li>对话框下方点 MCP 图标，勾上“一孔录”。所选模型要支持工具调用。</li></ol>'
            f'<h3>其他支持 MCP 的工具（Windsurf、Cline 等）</h3><p>在 MCP 配置里加一项，名称 <code>yikonglu</code>，类型选 HTTP，地址同上。例如：</p>{cb(js_cfg)}'
            '<p class="note">VS Code 手写配置时，<code>.vscode/mcp.json</code> 写成 <code>"servers": { "yikonglu": { "type": "http", "url": "…" } }</code>。</p>'
            '<h2 class="ph">试着这样问</h2><ul><li>今天该读《论语》哪一章？</li><li>《孟子》“居下位而不获于上”那一章，和《中庸》哪里说的一样？</li><li>《周易》乾卦“天行健”，朱熹《周易本义》怎么讲？</li><li>“学而时习之，不亦说乎”的“说”怎么读？朱熹怎么注？</li><li>子路问过孔子哪些事？</li><li>“克己复礼”在朱熹《论语集注》原书第几页？给我看原页。</li></ul>'
            '<h2 class="ph">引用请署名</h2><p>连接器里的内容按 CC BY 4.0 开放，智器转述、个人文章、视频引用都可以，请署“一孔录 yikonglu.com”，并附该章网址，例如：</p>'
            '<blockquote class="jrq">出处：一孔录 yikonglu.com，https://yikonglu.com/lunyu/xue-er/1.html</blockquote><p>连接器每次返回的结果里都带着这一行和本章网址，照着写即可。</p>'
            f'<h2 class="ph">发现错了</h2><p>连接器和网站用的是同一份底子，网站改了，连接器跟着改。看到错字、错页码，请到<a href="{P}kanwu.html">勘误页</a>告诉我们，改过会公开记录。</p><p>想知道智器讲古书靠不靠得住？用这 32 道题考一考它：<a href="{P}kaifang.html#pingce">智器古籍错法评测题库</a>。</p>'
            f'<section lang="en" class="jren"><h2 class="ph">In English</h2><p>Yikonglu offers a free, public MCP connector for the <i>Analects</i> of Confucius (Zhu Xi’s <i>Lunyu jizhu</i>, 498 chapters), and also the <i>Mencius</i>, <i>Daodejing</i>, <i>Three Character Classic</i>, <i>Great Learning</i>, <i>Doctrine of the Mean</i> and <i>Book of Changes</i>. Add <code>{MCP_URL}</code> as a custom connector in Claude, ChatGPT (developer mode), Cursor, VS Code, Codex, Gemini CLI or any other MCP client (Streamable HTTP, no sign-in, no API key). Tools: <code>lunyu_search, lunyu_chapter, lunyu_related, lunyu_today, yikonglu_books, yikonglu_search, yikonglu_chapter</code>. Content is CC BY 4.0: please credit “一孔录 yikonglu.com” and link the chapter URL.</p></section></main>'
            "<script>document.querySelectorAll('.jrcp').forEach(function(b){b.onclick=function(){var t=b.previousElementSibling.textContent,o=b.textContent;if(navigator.clipboard)navigator.clipboard.writeText(t).then(function(){b.textContent='已复制';setTimeout(function(){b.textContent=o},1200)},function(){})}})</script>")
    return page(L, "在智器里查《论语》等七部经典｜一孔录", "把一孔录接进 Claude、ChatGPT、Cursor 等智器，问《论语》《孟子》《道德经》《三字经》《大学》《中庸》《周易》，直接查到原文、白话、注家引文页码和原页图，并附本章网址。免费，不用注册。", "jieru/", body, codes=["zh-Hans", "zh-Hant"])


def _strip_js_notes(h):
    """11-15 主人“清理”：页面里内联脚本的注释带着内部备注（“11-09 主人”之类），出页前去掉这类整行注释，代码不动。"""
    return re.sub(r"<script\b[^>]*>.*?</script>", lambda m: re.sub(r"(?m)[ \t]*(?<![:'\"\\])//[^\n'\"]*(?:主人|小编|线程)[^\n'\"]*$", "", m.group(0)), h, flags=re.S)


# 11-15 翻章预取：只用 prefetch（只取回 HTML，不跑统计脚本，日访不多记），不用 prerender
# 11-18 必应报“简介太短”：论语章页改成原文＋白话（80 到 110 字）
# 不足 60 字的从本页正文接一段（每页各不相同，不用全站同一句，免得简介大量重复）
DESC_ZH = {
"shumu/": "一孔录书架：主经《论语》498 章逐章对朱熹集注原页，另有《孟子》《大学》《中庸》《道德经》《三字经》；儒家、道家、佛典、史部、诸子按类排开，开讲一本亮一本。",
"zhuanti/": "按一个字读各书：仁、孝、礼、学、君子、天命等专题，把各书里说到这个字的章按书列出，附一孔的读法；另有跟着一个人读的路线和逐关点亮的闯关。",
"search.html": "检索一孔录各书原文、白话、朱熹注与诸家注原话：输入一句或几个字，就能找到出自哪一章，点进去看底本原页、读音和一孔的读法。",
"duben.html": "一孔录读本：《论语》智器重建本（498 章连成一张网，有中、英、日文版）、按篇的成人逐字读本、《三字经》父亲讲义等 PDF，手机能看，也能打印。",
"shuyuan/": "题名：2027 年元旦起，书友可以把自己的名字和一句题记，题在《论语》年历的某一天上。一孔录的片子、原文和白话照旧全部免费。",
"kanwu.html": "一孔录勘误表：讲错、说满的地方，改了就公开记在这里，写明原来怎么说、改成什么、依据是什么、是谁指出的，按时间倒排，旧记录不删。",
"lunyu/": "《论语》二十篇 498 章，按朱熹《论语集注》（《四部备要》本）分章：每章原文、白话、读音、朱熹注与诸家说法，句句对得上底本原页，附讲读视频。",
"daodejing/": "《道德经》八十一章，王弼本，道经第 1—37 章、德经第 38—81 章：逐章原文、白话直译和底本原页，注家说法与一孔的读法随章附上，另附《论语》互见。",
"sanzijing/": "《三字经》一千二百字、一百零一组，底本王相《三字经训诂》（1831 年和刻本），分六卷三十九讲，一周一讲、一年读完：每讲原文、逐组白话、原文朗读，附底本原页。",
"mengzi/": "《孟子》七篇十四卷，按朱熹《孟子集注》分 260 章：逐章原文、底本原页、朱注与白话，注家有分歧的地方列出争议读法，附《论语》互见。",
"jihua/bairi.html": "百日读完《论语》：498 章分成一百天，每天约五章、十分钟。不用登录，进度存在自己的设备上；哪天没读，第二天接着读，讲过的章附一孔录的片子。",
"zhichi.html": "支持一孔录：原文、注、读法、勘误和开放数据永远免费，不会因为赞助多少锁住任何一页。如果这里帮到了你，可以自愿赞助，钱用在底本、扫描和配音上。",
"kaifang.html": "一孔录开放数据：《论语》按篇下载 JSON 和 CSV，含原文、白话与引文出处，随网站更新；一孔录写的文字按 CC BY 4.0 许可，可转载、改编、商用，署名即可。",
"fangfa.html": "一孔录的做法：讲读视频里哪一步用智器（也就是 AI），哪一步必须由人核对，出了错怎么改，一项一项写明，供读者核对，也供做同类内容的同行参照。",
"gaidong.html": "一孔录网站改动记录：按日期列新上的章、勘误和改读法，原来怎么说、改成什么、凭什么改都留着不删，附源码提交记录和第三方存档。",
"yingxiangli.html": "一孔录找到分：每周在各平台搜一句《论语》原文，看一孔录的讲读排在第几名，按公式算出分数并公开，用来检验读者在网上能不能找到一孔录。",
"changhe/": "十二个人生场合用《论语》里的哪句话：取名、开学、成年、毕业、入职、结婚、祝寿、送别、探病、悼念等，每章写明怎么用、哪里容易用反，附原文、白话与朱熹注原页。"
}
def fl_desc(L, title, d, rel=""):  # 11-21 必应嫌描述太短：外文页描述是中文原样（专题导语）或不足 50 字的，换成本语言标题＋站点简介，截到 160 字以内
    d = d or ""
    if L.code.startswith("zh") or re.search(r"/\d+(?:\.\d+)?\.html$", rel or ""): return d  # 章页冻结期不动
    if re.search(r"[\u4e00-\u9fff]", d) and not re.search(r"[A-Za-z\u3040-\u30ff\uac00-\ud7af\u0400-\u04ff]", d):
        d = re.split(r"\s*[|｜]\s*", title)[0]
    if len(d) >= 50: return d
    intro = L.t("h_intro") or ""
    if not intro: return d
    sep = "。" if L.code in ("ja",) else ". "
    d = (d.rstrip(" .。") + sep if d else "") + intro
    if len(d) > 160:
        cut = max(d.rfind(x, 0, 158) for x in (". ", "。", "? "))
        d = d[:cut + 1] if cut > 60 else d[:157].rstrip() + "…"
    return d.strip()
def pad_desc(L, d, body=""):
    d = d or ""
    if not L.code.startswith("zh") or len(d) >= 60: return d
    m = re.search(r"<main[^>]*>(.*?)</main>", body, re.S)
    t = html.unescape(re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", m.group(1) if m else "", flags=re.S))
    t = re.sub(r"\s+", " ", t).strip()
    if d and t.startswith(d.strip()): t = t[len(d.strip()):].strip()
    room = 110 - len(d) - 1
    if room < 20 or not t: return d
    if len(t) > room: t = t[:room - 2].rstrip("，。；：、 ") + "……"
    return (d.rstrip() + " " + t).strip()
def zh_ch_desc(L, yw, bh):
    head = yw if len(yw) <= 60 else yw[:58] + "……"
    tail = "朱熹注原页、诸家说法与一孔的读法。"
    d = head + (" 白话：" + bh if bh else "")
    room = 110 - len(tail) - 1
    if len(d) > room: d = d[:room - 2].rstrip("，。；：、 ") + "……"
    d = d + " " + tail
    return d if L.code == "zh-Hans" else hant_plain(d)
# 11-18 主人：免费读本提到顶部菜单、勘误收进“更多”；外文菜单字短一点，免得手机上一行放不下
# 12-12 网站工具化：顶栏收成 书目、工具、检索、勘误、数据与接口、更多（工具页、勘误只简繁有）；读本与年历、问易、札记、小游戏、专题进“更多”
MINGTOU = {"zh-Hans": "中华古籍原页动读计划", "zh-Hant": "中華古籍原頁動讀計劃", "en": "Reading Chinese Classics on the Original Page"}  # 12-12 名头：总跟在“一孔录”后
def MT(L):  # 12-12 名头行：关于、开放数据、接入智器、原页出处页顶
    t = "一孔录 · " + MINGTOU[L.code] if L.code in ("zh-Hans", "zh-Hant") else "Yikonglu: " + MINGTOU["en"]
    return f'<p class="mtline">{t}</p>'
NAV6_T = {"zh-Hans": ["书目", "工具", "数据与接口", "读本与年历"], "zh-Hant": ["書目", "工具", "數據與接口", "讀本與年曆"], "ja": ["書目", "ツール", "データと API", "PDF"]}
def NAV6(L): return NAV6_T.get(L.code, ["Books", "Tools", "Data & API", "PDF"])
NAV_DB = {"en": "PDF", "ja": "PDF", "ko": "PDF", "fr": "PDF", "es": "PDF", "de": "PDF", "vi": "PDF", "id": "PDF", "ru": "PDF"}
# 11-19 主人点卡“七种全部章页撤”：韩法西德越印俄七种的论语章页 noindex、出站点地图，页面照开（简繁英日不动）
FL_NOIDX_L = ("ko", "fr", "es", "de", "vi", "id", "ru")
FL_NOIDX = '<meta name="robots" content="noindex,follow">'
# 11-20 收录查因“乙”：外文杂页（关于、隐私、支持、开放数据、勘误、方法、读本、书院入院）noindex,follow、出站点地图；各语种 search.html 也 noindex。简繁这几页照旧收
GD_CHE = [("2026-12-14", "题名、小游戏、年历栏目、人物、难字、专题", "网站改版，只留原页、视频与札记。旧网址都还能打开，会转到相关的章页或首页；《论语》每天一章挪到首页“今日一课”，年历 PDF 照旧在读本页下载。")]
GD_LANMU = [("2026-11-20", "问易", "/wenyi/", "照朱熹《周易本义·筮仪》起一卦，读经文、白话、朱熹注和宋本原页。朱注录文已逐字对过宋本；宋本避讳把“貞”刻作“正”、“恆”刻作“常”，录文回改为原字。")]  # 改动记录里的新栏目
def _zhanghao():  # 11-23 章号对照（朱注 ↔ 杨伯峻），数据 数据/网站素材/_原文/分章对照表.csv
    f = os.path.join(GAO_DIR, "_原文", "分章对照表.csv")
    if not os.path.exists(f): return []
    import csv
    return list(csv.DictReader(open(f, encoding="utf-8-sig")))
ZHANGHAO = _zhanghao()
ZC_FREE = {"zh": ("不花钱的支持", "不花钱也能帮一孔录。如果哪一章帮你把一句话查明白了，请在你的博客、网站、豆瓣、知乎回答或公众号文章里放一条那一章的链接。新站外面的链接少，搜索引擎就很难找到它；你放的一条链接，就是下一个想查这句话的人找到这里的路。章页上复制原文会自动带出章号和网址，直接贴出去就行。"),
           "en": ("Support that costs nothing", "You can help Yikonglu without spending anything. If a chapter here helped you make sense of a line, please link to that chapter from your blog, website, forum answer or article. A new site has few links pointing to it, so search engines have a hard time finding it; the link you post is how the next person looking up that line finds their way here. When you copy text from a chapter page, the chapter number and address come with it, so you can paste it straight in."),
           "ja": ("お金のかからない支援", "お金をかけずに一孔録を助けることもできます。どこかの章で一句の意味がはっきりしたら、ブログやウェブサイト、Q&A サイトの回答、記事などにその章へのリンクを一つ貼ってください。新しいサイトは外からのリンクが少なく、検索エンジンに見つけてもらいにくいのです。あなたの貼るリンク一つが、次にその一句を調べる人がここへたどり着く道になります。章のページで原文をコピーすると、章番号とアドレスが自動で付くので、そのまま貼れます。")}
LAIWEN = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "laiwen.json"), encoding="utf-8")) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "laiwen.json")) else {}
MISC_NOIDX = ("about.html", "yinsi.html", "zhichi.html", "kaifang.html", "kanwu.html", "fangfa.html", "duben.html", "shuyuan/ruyuan.html", "gaidong.html")
def misc_noidx(code, rel): return rel in ("search.html", "zhanghao/") or (SY.RW_SHOU and (rel.startswith(("zhuanti/lu-", "gushi/")) or (rel.startswith("shuyuan/") and rel not in ("shuyuan/", "shuyuan/index.html", "shuyuan/ruyuan.html")))) or (not code.startswith("zh") and rel in MISC_NOIDX)
# 12-03 谷歌减量（主人 11-25 点卡“解冻后做减量”，改法单 评审/2026-11-20-谷歌收录下滑/改法单-减量-1203.md）：
# 繁体全部、简繁字页 /zi/ 与人物页 /renwu/ 都 noindex,follow、移出站点地图；别的页的 hreflang 不再指向它们。页面照开，网址不变。
ZD_NOIDX = tuple(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "noindex.json"), encoding="utf-8"))["暂不收录"])  # 12-07 孙子、通鉴、心经暂不收录
# 12-11 主人在收录查因线程点卡“松开冻结收残页”：韩法西德越印俄七种剩下的首页、篇目页、人物页、专题页也全部 noindex,follow、出站点地图（子图随之消失），
# 简繁英日页的 hreflang 不再指向它们，语种切换里的这七个链接加 nofollow；页面照开，网址不变。英、日不动。
# 12-11 主人经 Duet 转来“只收英日道德经、三字经”：英、日两种的道德经、三字经页还是初稿（译文短、模板重复多），设 noindex、出站点地图；论语、周易、孟子英日照常
FL_NOIDX_EJ = ("daodejing/", "sanzijing/")
def jl_noidx(code, rel): return code == "zh-Hant" or code in FL_NOIDX_L or (code.startswith("zh") and rel.startswith(("zi/", "renwu/") + ZD_NOIDX)) or (code in ("en", "ja") and rel.startswith(FL_NOIDX_EJ))

# 12-09 主人在“盘书格可用的底本”线程点卡“只当目录，现做出处页”：公开页“原页出处与许可”＋各书首页“这部底本”块（从书单.json“底本”生成，不另写文案）
CHUCHU = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "yuanye_chuchu.json"), encoding="utf-8"))["行"]
# 12-14 A08：原页来源记录里（数据/网站素材/_原页来源/）已核过的 Commons 文件页；取得路径里含左边这串就给直链
CHUCHU_URL = {"四部備要_四書集注——論語.pdf": "https://commons.wikimedia.org/wiki/File:四部備要_四書集注——論語.pdf",
              "NLC892-CBM0444-368570": "https://commons.wikimedia.org/wiki/File:NLC892-CBM0444-368570_經典釋文_三十卷_通志堂清刻本_第17冊.pdf",
              "SSID-13146346": "https://commons.wikimedia.org/wiki/File:SSID-13146346_知不足齋_第7集_論語義疏敘_卷1-2.pdf"}
DIBEN_HOME = {"lunyu/": ("lunyu", "论语"), "mengzi/": ("mengzi", "孟子"), "daxue/": ("daxue", "大学、中庸"), "zhongyong/": ("zhongyong", "大学、中庸"), "daodejing/": ("daodejing", "道德经"),
              "sanzijing/": ("sanzijing", "三字经"), "zhouyi/": ("zhouyi", "周易"), "sunzi/": ("sunzi", "孙子"), "tongjian/": ("tongjian", "资治通鉴"), "xinjing/": ("xinjing", "心经"), "shijing/": ("shijing", "诗经"), "tangshi300/": ("tangshi300", "唐诗三百首"), "qianjiashi/": ("qianjiashi", "千家诗"), "guwenguanzhi/": ("guwenguanzhi", "古文观止"), "baijiaxing/": ("baijiaxing", "百家姓"), "qianziwen/": ("qianziwen", "千字文")}
def diben_block(rel, pre=""):
    k = DIBEN_HOME.get(rel[:-10] if rel.endswith("/index.html") else rel)
    if not k: return ""
    s = YY.shudan(k[0]); b = (s or {}).get("底本")
    if not b: return ""
    nm = b.get("名") or f'{b.get("作者", "")}《{b.get("书名", "")}》，{b.get("版本", "")}' + (f'（{b["出版"]}）' if b.get("出版") else "")
    rows = [r for r in CHUCHU if r["书"] == k[1] and r["用途"] == "主底本"]
    # 12-28 主人问“都是同一个意思，为啥句式格式不统一”：一律“注者《书名》（版本）”，只从出处表取，不再用书单里各写各的“名”
    if k[1] == "大学、中庸": nm = f'朱熹《{b["书名"]}》（《四部备要》本）'
    elif rows: nm = "；".join(r["版本"] for r in rows)
    cg = "；".join(r["藏馆"] for r in rows if not any(w in r["藏馆"] for w in ("未列", "同上", "同论语")) and r["藏馆"] != "—")
    return (f'<section class="diben"><h2>这部底本</h2><p>{esc(nm)}</p><p class="note">' + (f'藏馆：{esc(cg)}。' if cg else "")
            + '原页从哪里来、许可标记是什么，见<a href="/' + pre + 'yuanye-chuchu.html">原页出处与许可</a>。</p></section>')
# 12-13 功能第一批：带 #sN 进章页，句子落在顶栏与原页窗等遮挡层下方 12px，朱底闪 1.5 秒；电脑端左右方向键翻上下章
DIBAR_JS = r"""<script>(function(){
var F=document.querySelector("figure.yuanwen .dztools"),PN=document.querySelector("nav.pn");if(!F||!PN)return;
var mq=matchMedia("(max-width:760px)"),lg=document.documentElement.lang||"",hz=/hant/i.test(lg),en=/^en/.test(lg),ja=/^ja/.test(lg);
var T=en?["Contents","Prev","Next","Slow","Done today","Hide","Play","Pause"]:ja?["目次","前へ","次へ","ゆっくり","今日は完了","しまう","再生","一時停止"]:hz?["目錄","上一章","下一章","慢","今日完成","收起","播放","暫停"]:["目录","上一章","下一章","慢","今日完成","收起","播放","暂停"];
var cr=document.querySelectorAll(".crumb a"),toc=cr.length>1?cr[1]:cr[cr.length-1];
var pv=document.querySelector("a.pncard.prev"),nx=document.querySelector("a.pncard.next");
var bar=document.createElement("div");bar.id="ykdb";bar.className="ykdb";bar.setAttribute("role","toolbar");
function cell(tag,cls,txt,href){var e=document.createElement(tag);e.className="dbc "+cls;if(tag==="a"){if(href)e.href=href;else e.setAttribute("aria-disabled","true")}else e.type="button";e.innerHTML=txt;return e}
var IP='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>',IS='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 5h4v14H7zM13 5h4v14h-4z"/></svg>';
var cT=cell("a","dbtoc",'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16" fill="none" stroke="currentColor" stroke-width="2"/></svg><span>'+T[0]+'</span>',toc&&toc.getAttribute("href"));
var cP=cell("a","dbprev",'<span>‹ '+T[1]+'</span>',pv&&pv.getAttribute("href"));
var cA=cell("button","dbplay",IP+'<span class="dbl">'+T[6]+'</span>');
var cS=cell("button","dbslow",'<span>'+T[3]+'</span>');
var cN=cell("a","dbnext",'<span>'+T[2]+' ›</span>',nx&&nx.getAttribute("href"));
var cX=document.createElement("button");cX.type="button";cX.className="dbx";cX.setAttribute("aria-label",T[5]);cX.innerHTML="⌄";
var fab=document.createElement("button");fab.type="button";fab.id="ykdbf";fab.className="ykdbf";fab.setAttribute("aria-label",T[6]);fab.innerHTML=IP;
[cT,cP,cA,cS,cN,cX].forEach(function(e){bar.appendChild(e)});document.body.appendChild(bar);document.body.appendChild(fab);
function ld(){return F.querySelector(".ldbtn:not(.kjslow)")}function sl(){return F.querySelector(".kjslow")}
if(!ld()){cA.disabled=true;fab.hidden=true;fab.setAttribute("data-no","1")}
function sync(){var b=ld(),s=sl(),on=b&&b.getAttribute("aria-pressed")==="true";cA.innerHTML=(on?IS:IP)+'<span class="dbl">'+(on?T[7]:T[6])+'</span>';cA.setAttribute("aria-pressed",on?"true":"false");fab.innerHTML=on?IS:IP;fab.setAttribute("aria-label",on?T[7]:T[6]);
cS.disabled=!s;cS.setAttribute("aria-pressed",s&&s.getAttribute("aria-pressed")==="true"?"true":"false");
var rd=document.querySelector(".rtlinks");if(rd){cN.innerHTML='<span>'+T[4]+'</span>';cN.removeAttribute("aria-disabled");cN.href="#";cN.ykdone=rd}upd()}
new MutationObserver(sync).observe(F,{subtree:true,childList:true,attributes:true,attributeFilter:["aria-pressed"]});
var mo=new MutationObserver(function(){if(document.querySelector(".rtlinks")){sync();mo.disconnect()}});mo.observe(document.body,{childList:true,subtree:true});
cA.addEventListener("click",function(){var b=ld();if(b)b.click()});fab.addEventListener("click",function(){var b=ld();if(b)b.click()});
cS.addEventListener("click",function(){var s=sl();if(s)s.click()});
cN.addEventListener("click",function(e){if(cN.ykdone){e.preventDefault();cN.ykdone.scrollIntoView({block:"center",behavior:"smooth"})}else if(nx){e.preventDefault();nx.click()}});
cP.addEventListener("click",function(e){if(pv){e.preventDefault();pv.click()}});
var col=false;try{col=localStorage.getItem("yk_bar")==="0"}catch(_){}
cX.addEventListener("click",function(){col=true;try{localStorage.setItem("yk_bar","0")}catch(_){}upd()});
var fabOpen=document.createElement("button");fabOpen.type="button";fabOpen.className="ykdbo";fabOpen.setAttribute("aria-label","⌃");fabOpen.innerHTML="⌃";document.body.appendChild(fabOpen);
fabOpen.addEventListener("click",function(){col=false;try{localStorage.setItem("yk_bar","1")}catch(_){}upd()});
var kb=false;if(window.visualViewport)visualViewport.addEventListener("resize",function(){kb=visualViewport.height<innerHeight*.72;upd()});
function upd(){var b=ld(),on=b&&b.getAttribute("aria-pressed")==="true",past=F.getBoundingClientRect().bottom<0,m=mq.matches&&!kb;
var show=m&&!col&&(past||on),showF=m&&col&&(past||on)&&!fab.getAttribute("data-no");
bar.classList.toggle("on",show);fab.classList.toggle("on",showF);fabOpen.classList.toggle("on",showF);document.body.classList.toggle("ykdbpad",show)}
addEventListener("scroll",upd,{passive:true});addEventListener("resize",upd);if(mq.addEventListener)mq.addEventListener("change",upd);sync()})();</script>"""

NAVK_JS = r"""<script>(function(){
function cov(){var L=[],es=document.querySelectorAll("body *");for(var i=0;i<es.length;i++){var e=es[i],p=getComputedStyle(e).position;if(p!=="fixed"&&p!=="sticky")continue;if(e.closest("#ywk,#jubar"))continue;var r=e.getBoundingClientRect();if(r.height<=0||r.width<innerWidth*.4||r.top<-2||r.bottom>innerHeight*.75)continue;L.push(r)}
L.sort(function(a,b){return a.top-b.top});var m=0;for(var j=0;j<L.length;j++)if(L[j].top<=m+4&&L[j].bottom>m)m=L[j].bottom;return m}
function toT(t,fl,c){for(var e=t;e;e=e.parentElement)if(e.tagName==="DETAILS"&&!e.open)e.open=true;
t.scrollIntoView({block:"start"});var r=t.getBoundingClientRect();window.scrollBy(0,r.top-cov()-12);if(fl){c=c||"hit";t.classList.remove(c);void t.offsetWidth;t.classList.add(c)}}
window.ykToT=function(t){toT(t,0)};
function go(fl){var h="";try{h=decodeURIComponent(location.hash.slice(1))}catch(e){}if(!h||!/^[\w-]+$/.test(h))return;var t=document.getElementById(h);if(!t)return;toT(t,fl&&/^s\d+$/.test(h))}
/* 12-14 全站审查第二批 A06：任何锚点都按页头实高对齐、展开所在折叠区；C04：检索结果带 ?k=（命中的字）&w=y|x，进章就定位到那一句或那一行注 */
var sp=new URLSearchParams(location.search),K=sp.get("k"),W=sp.get("w")||"y",kt=null;
function nz(s){return(s||"").toLowerCase().replace(/[\s\u3000-\u303f\uff00-\uff0f\uff1a-\uff20\uff3b-\uff40\uff5b-\uff65“”‘’·•…—,;:!?'"()\[\]{}<>《》〈〉「」『』]/g,"")}
function loc(){if(!K)return null;var kk=nz(K);if(!kk)return null;
if(W==="y"){var J=document.querySelectorAll("main .ju"),s="",o=[];for(var i=0;i<J.length;i++){o.push(s.length);s+=nz(J[i].textContent)}var x=s.indexOf(kk);if(x>=0){for(var j=J.length-1;j>=0;j--)if(o[j]<=x)return J[j]}}
var S=["main details.cites tr","main details tr","main blockquote","main p","main li","main td"];for(var a=0;a<S.length;a++){var es=document.querySelectorAll(S[a]);for(var b=0;b<es.length;b++)if(es[b].closest("#szi,.sres")==null&&nz(es[b].textContent).indexOf(kk)>=0)return es[b]}return null}
function goK(fl){if(!kt){kt=loc();if(kt&&!kt.classList.contains("ju")){kt.classList.add("hitx");setTimeout(function(){document.addEventListener("click",function(){kt.classList.remove("hitx")},{once:true})},600)}}if(kt)toT(kt,fl&&kt.classList.contains("ju"),"hit")}
if(K&&!location.hash){if("scrollRestoration" in history)history.scrollRestoration="manual";goK(1);addEventListener("load",function(){goK(0);setTimeout(function(){goK(0)},450)})}
else if(location.hash.length>1){if("scrollRestoration" in history)history.scrollRestoration="manual";go(1);addEventListener("load",function(){go(0);setTimeout(function(){go(0)},450)})}
addEventListener("hashchange",function(){go(1)});
var fine=matchMedia("(pointer:fine)").matches;document.addEventListener("keydown",function(e){if(!fine||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||e.defaultPrevented)return;var a=document.activeElement;if(a&&(a.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)))return;var w=document.getElementById("ywk");if(w&&!w.hidden)return;
var k=e.key==="ArrowLeft"?"prev":e.key==="ArrowRight"?"next":"";if(!k)return;var l=document.querySelector("a.pncard."+k);if(l){e.preventDefault();l.click()}});
var LB=null,lbS=null,lbT=null;function lbClose(back){if(!LB||LB.hidden)return;LB.hidden=true;if(lbT&&lbT.focus)try{lbT.focus({preventScroll:true})}catch(e){}lbT=null;document.documentElement.classList.remove("yylbon");if(lbS){lbS.disconnect()}lbS=null;LB.querySelector(".yylbb").textContent="";if(back!==false&&history.state&&history.state.yylb)history.back()}
function lbOpen(a,o2){var s=a.querySelector("svg");if(!s)return false;if(!LB){LB=document.createElement("div");LB.id="yylb";LB.className="yylb";LB.hidden=true;LB.setAttribute("role","dialog");LB.setAttribute("aria-modal","true");
var hz=/hant/i.test(document.documentElement.lang),en=!/^zh/.test(document.documentElement.lang);LB.innerHTML='<div class="yylbbar"><span class="yylbt"></span><a class="yylbo" target="_blank" rel="noopener"></a><button type="button" class="yylbz" aria-label="+">＋</button><button type="button" class="yylbx"></button></div><div class="yylbb"></div>';
LB.querySelector(".yylbo").textContent=en?"Open image in new tab":hz?"新視窗看原圖":"新窗口看原图";LB.querySelector(".yylbx").textContent=en?"× Close":"× 关闭";document.body.appendChild(LB);
LB.addEventListener("click",function(e){if(e.target===LB||e.target.classList.contains("yylbb")||e.target.closest(".yylbx")){lbClose()}else if(e.target.closest(".yylbz")){LB.classList.toggle("zm")}else if(e.target.closest(".yylbb svg")&&!LB.classList.contains("zm")){var b=LB.querySelector(".yylbb"),r=e.target.closest("svg").getBoundingClientRect(),fx=(e.clientX-r.left)/r.width,fy=(e.clientY-r.top)/r.height;LB.classList.add("zm");b.scrollLeft=fx*b.scrollWidth-b.clientWidth/2;b.scrollTop=fy*b.scrollHeight-b.clientHeight/2}});
document.addEventListener("keydown",function(e){if(e.key==="Escape")lbClose();else if(e.key==="Tab"&&LB&&!LB.hidden){var f=[].filter.call(LB.querySelectorAll("a[href],button"),function(x){return x.offsetParent!==null});if(!f.length)return;var i=f.indexOf(document.activeElement);if(e.shiftKey){if(i<=0){e.preventDefault();f[f.length-1].focus()}}else if(i<0||i===f.length-1){e.preventDefault();f[0].focus()}}});addEventListener("popstate",function(){lbClose(false)})}
var c=s.cloneNode(true),o=s.querySelectorAll("rect"),k=c.querySelectorAll("rect");LB.classList.remove("zm");LB.querySelector(".yylbb").appendChild(c);
lbS=new MutationObserver(function(){for(var i=0;i<o.length;i++)if(k[i])k[i].setAttribute("class",o[i].getAttribute("class")||"")});lbS.observe(s,{subtree:true,attributes:true,attributeFilter:["class"]});LB.querySelector(".yylbo").href=a.href;
var sp=a.querySelector("span");LB.querySelector(".yylbt").textContent=sp?sp.textContent:"";LB.hidden=false;document.documentElement.classList.add("yylbon");try{history.pushState({yylb:1},"")}catch(e){}lbT=o2||a;var bx=LB.querySelector(".yylbx");if(bx)bx.focus();return true}
document.addEventListener("click",function(e){if(e.button||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;var a=e.target.closest&&e.target.closest("a.yyp,a.pg:not([data-k])");if(!a||(LB&&LB.contains(a)))return;
var o2=a;if(a.classList.contains("pg")){var m=(a.getAttribute("href")||"").match(/p(\d+)\.jpg/);if(!m)return;var y=document.querySelector('a.yyp[data-p="p'+m[1]+'"]');if(!y)return;a=y}if(lbOpen(a,o2))e.preventDefault()});
if(/^zh/.test(document.documentElement.lang))document.addEventListener("click",function(e){var s=e.target.closest&&e.target.closest("span.tome[aria-disabled]");if(!s)return;var b=s.querySelector(".cap b"),n=b?b.textContent:"",x=document.getElementById("ykzt");if(!x){x=document.createElement("div");x.id="ykzt";x.setAttribute("role","status");document.body.appendChild(x)}
var hz=/hant/i.test(document.documentElement.lang);x.innerHTML="";x.appendChild(document.createTextNode(n+(hz?"籌備中。想先讀這部，":"筹备中。想先读这部，")));var a=document.createElement("a");a.href=(hz?"/zh-hant":"")+"/about.html#wen";a.textContent=hz?"來信說 ›":"来信说 ›";x.appendChild(a);x.className="on";clearTimeout(x._t);x._t=setTimeout(function(){x.className=""},3000)})})();</script>"""
# 12-25 日夜切换：这段必须在页头、样式表之前同步跑，首帧前就给 html 写好 data-theme，夜间才不会先闪一下白。
# 手选存 localStorage 的 yk_theme（light 或 dark），没有就跟随系统；浏览器顶色（两条 theme-color）跟着统一成当前那条。
# 故意压在 800 字节以内：chou_js.py 只抽 800 字节以上的内嵌脚本，这段要留在页里，不能变成外链多等一次请求。
# 日夜键和“我的”里的三选一在 tools/root/fanyue/fanyue.js，改完调 window.ykTheme()。
THEME_JS = """<script>(function(){var k="yk_theme",h=document.documentElement,m=window.matchMedia&&matchMedia("(prefers-color-scheme:dark)");function a(){var v,i,c;try{v=localStorage.getItem(k)}catch(e){}var t=v=="dark"||v=="light"?v:m&&m.matches?"dark":"light",q=document.querySelectorAll('meta[name="theme-color"]');h.setAttribute("data-theme",t);if(q.length>1){for(i=0;i<q.length;i++)if(!q[i].getAttribute("data-c"))q[i].setAttribute("data-c",q[i].content);c=q[t=="dark"?1:0].getAttribute("data-c");for(i=0;i<q.length;i++)q[i].content=c}return t}a();window.ykTheme=a;if(m)m.addEventListener?m.addEventListener("change",a):m.addListener&&m.addListener(a);addEventListener("storage",function(e){if(!e.key||e.key==k)a()})})();</script>"""
assert len(THEME_JS.encode()) < 800 + len("<script></script>"), "THEME_JS 超过 800 字节会被 chou_js 抽成外链"


def page(L, title, desc, rel, body, jsonld=None, cls="", alts=None, og_img=None, head_extra="", codes=None):
    """rel：不带语种前缀的站内路径（"" 为首页）。"""
    if (misc_noidx(L.code, rel) or jl_noidx(L.code, rel)) and 'name="robots"' not in head_extra: head_extra = FL_NOIDX + head_extra
    if L.code.startswith("zh") and rel in DESC_ZH: desc = DESC_ZH[rel]  # 11-21 主人：栏目、书页写各自的描述，不再拿正文开头凑长
    desc = pad_desc(L, desc, body)
    desc = fl_desc(L, title, desc, rel)
    if not L.code.startswith("zh"): body = hant_scripture(body)
    body = _strip_js_notes(body)
    url = f"{DOMAIN}/{L.prefix}{rel}"
    fp = __import__("hashlib").sha1(f"yikonglu.com|{L.code}|{rel}".encode()).hexdigest()[:12]  # 每页固定出处编号，搬走的页也带着
    if L.code.startswith("zh") and "</main>" in body:
        _db = diben_block(rel, L.prefix)
        if _db: i_ = body.rfind("</main>"); body = body[:i_] + _db + body[i_:]
    yk = YY.key_of(rel, PIAN) if L.code.startswith("zh") or L.code == "en" else None
    if yk:
        _yb = (YY.block if L.code.startswith("zh") else YY.block_en)(*yk, next((x.get("headline", "") for x in ((jsonld or {}).get("@graph") or [jsonld or {}]) if isinstance(x, dict) and x.get("@type") == "Article"), ""),
                       f"{DOMAIN}/{L.prefix}{rel}", f"/{L.prefix}kanwu.html", MAIL, L.t("report"), DATE_TOK)
        if _yb: body = re.sub(r'<section class="citeit"><p class="mailp">.*?</p></section>', lambda m: _yb, body, count=1, flags=re.S)
        if _yb and L.code.startswith("zh"):  # 11-27 原文句复制出处各书统一成“——《书》章 · 一孔录 网址#句”
            _st = esc(YY.short_cn(YY.title_cn(yk[0], next((x.get("headline", "") for x in ((jsonld or {}).get("@graph") or [jsonld or {}]) if isinstance(x, dict) and x.get("@type") == "Article"), ""))))
            _yd, _yp = YY.diben(*yk) or {}, YY.pages(*yk)  # 12-17 主人点卡“引用复制自带原页”：原文句复制也附底本卷叶，与引用本页同源
            _yy = esc(f"据{_yd['作者']}《{_yd['书名']}》{_yp} · ") if _yp and _yd else ""
            body = re.sub(r'(<blockquote [^>]*?)data-src="[^"]*"([^>]*?)data-short="[^"]*" data-sep="[^"]*"', lambda m: f'{m.group(1)}data-src="{_st} · {_yy}一孔录"{m.group(2)}data-short="" data-sep=" "', body)
    def _own(d):
        if not isinstance(d, dict) or d.get("@type") in (None, "Organization", "BreadcrumbList", "Person"): return d
        if yk and d.get("@type") == "Article": d = dict(d, **YY.ld_extra(*yk, DATE_TOK))
        return dict(d, copyrightHolder={"@type": "Organization", "name": "一孔录", "url": DOMAIN},
                    license="https://creativecommons.org/licenses/by/4.0/", identifier=(d.get("@type") == "Dataset" and d.get("identifier")) or f"yikonglu:{fp}")  # 12-25 数据集留自己的 DOI，别被页号盖掉
    if isinstance(jsonld, dict):
        jsonld = dict(jsonld, **{"@graph": [_own(x) for x in jsonld["@graph"]]}) if "@graph" in jsonld else _own(jsonld)
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    codes = codes or list(LANGS)  # 只有部分语种的页（如“故事”栏只出简繁）
    if rel.startswith("renwu/"): codes = ["zh-Hans", "zh-Hant"] + [k for k in GX.langs() if k in LANGS]  # 人物卡：简繁＋已译的外文（11-14）
    elif rel.startswith(("gushi/", "zhuanti/lu-")) or (rel.startswith("shuyuan/") and rel != "shuyuan/ruyuan.html") or rel in ("zhuanti/keben.html", "jihua/bairi.html"): codes = ["zh-Hans", "zh-Hant"]  # 课本专题只有简繁（11-09 谷歌报外文版 404）
    if re.fullmatch(r"lunyu/[a-z-]+/\d+\.html", rel): codes = [k for k in codes if k not in FL_NOIDX_L]  # 11-19 七小语种章页 noindex，互指里也去掉
    if rel in ("gaidong.html", "zhanghao/", "lunyu/zhanghao/"): codes = ["zh-Hans", "zh-Hant"]  # 12-28 只有简繁两版，语种菜单不再指向没有的外文页
    elif rel == "lunyu/xingtu/": codes = [k for k in codes if k not in FL_NOIDX_L]  # 12-28 星图只有简繁英日
    if rel == "404.html": codes = ["zh-Hans"]  # 404 页只有一份，不指向不存在的外文 404
    acodes = codes if jl_noidx(L.code, rel) else [k for k in codes if not jl_noidx(k, rel)]  # 12-03 减量：可收的页不再互指 noindex 页
    alt_links = "".join(f'<link rel="alternate" hreflang="{LANGS[k][2]}" href="{DOMAIN}/{LANGS[k][0]}{rel}">' for k in acodes)
    if "zh-Hans" in acodes: alt_links += f'<link rel="alternate" hreflang="x-default" href="{DOMAIN}/{rel}">'
    # 12-14 全站审查第二批 E01（主人点卡“点击时带到同一章，链接照旧”）：href、nofollow 不动；七小语种章页不在互指里但页面在，加 data-to 由脚本带过去；没有该语种页的加 data-nz，到首页提示
    _has = lambda k: k in codes or (k in FL_NOIDX_L and re.fullmatch(r"lunyu/[a-z-]+/\d+\.html", rel))
    sw = "".join(f'<a href="{DOMAIN}/{LANGS[k][0]}{rel if k in codes else ""}" data-lang="{k}"{" class=cur" if k == L.code else ""}{" rel=nofollow" if k in FL_NOIDX_L and L.code not in FL_NOIDX_L else ""}'
                 f'{(f" data-to=/{LANGS[k][0]}{rel}" if rel and k not in codes and _has(k) else (" data-nz=1" if rel and not _has(k) and rel != "404.html" else ""))}>{LANGS[k][1]}</a>' for k in LANGS)
    gs = GUSHI_ON and L.code.startswith("zh")
    rw = RENWU_ON and L.code.startswith("zh")
    P = "/" + L.prefix
    note = f'<p class="trnote wrap">{L.t("translated_note")}</p>' if L.t("translated_note") else ""
    if rel and not rel.startswith(("lunyu/", "offline", "404", "nianli/", "changhe/", "daidu/")):  # 11-14 全站“今日《论语》”细条（首页、论语各页不放）：与首页今日卡同一章，可关一天
        LU = lyui(L)
        note += (f'<div class="lystrip" id="lyst" hidden><div class="wrap"><b></b><span lang="zh-Hans"></span><a href="#">{esc(LU["read"])}</a><button type="button" title="{esc(LU["close"])}" aria-label="{esc(LU["close"])}">×</button></div></div>'
                 '<script>(function(){var d=Math.floor((Date.now()+288e5)/864e5),k="ykl_lyst";try{if(localStorage.getItem(k)==String(d))return}catch(e){}'
                 + ('if(d>=' + str(LX.NL0) + '){var bj=new Date(Date.now()+288e5);fetch("/data/nianli-' + L.code + '.json").then(function(r){return r.json()}).then(function(N){var y=N[(bj.getUTCMonth()+1)+"-"+bj.getUTCDate()];if(!y)return;var S=document.getElementById("lyst");S.querySelector("b").textContent=' + json.dumps(LU["strip"], ensure_ascii=False) + '+" "+y[6];S.querySelector("span").textContent=y[3];S.querySelector("a").href=y[2];S.hidden=false;S.querySelector("button").onclick=function(){S.hidden=true;try{localStorage.setItem(k,String(d))}catch(e){}}}).catch(function(){});return}' if L.code in ("zh-Hans", "zh-Hant") or ((FILL.get(L.code) or {}).get("c") and NLTR) else '')
                 + 'fetch("/data/meiri-' + L.code + '.json").then(function(r){return r.json()}).then(function(R){var d0=d*864e5-288e5,C=R.filter(function(x){return !x[2]||Date.parse(x[2])<d0});if(!C.length)return;'
                 'var x=C[(d*7919)%C.length],S=document.getElementById("lyst");S.querySelector("b").textContent=' + json.dumps(LU["strip"], ensure_ascii=False) + '+" "+x[0];S.querySelector("span").textContent=x[3];S.querySelector("a").href=x[1];S.hidden=false;'
                 'S.querySelector("button").onclick=function(){S.hidden=true;try{localStorage.setItem(k,String(d))}catch(e){}}}).catch(function(){})})();</script>')
    return f"""<!doctype html>
<html lang="{L.hreflang}" data-yk="{fp}">
<head>
<meta charset="utf-8">
<!-- 一孔录 yikonglu.com · {fp} · 原载 {url} -->
<meta name="viewport" content="width=device-width, initial-scale=1">{f'<meta name="google-adsense-account" content="{ADSENSE_PUB}">' if ADSENSE_PUB else ""}
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="author" content="一孔录"><meta name="copyright" content="一孔录 yikonglu.com"><link rel="license" href="https://creativecommons.org/licenses/by/4.0/">
<link rel="canonical" href="{url}">
{alt_links}
<link rel="alternate" type="application/atom+xml" title="一孔录" href="/{L.prefix}feed.xml">
<link rel="icon" href="/assets/favicon.png">
<link rel="apple-touch-icon" href="/assets/seal-180.png">
<link rel="manifest" href="/{L.prefix}manifest.webmanifest">
<meta name="theme-color" content="#fdfdfb" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#121212" media="(prefers-color-scheme: dark)">
{THEME_JS}
<meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="一孔录">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="一孔录">
<meta property="og:image" content="{DOMAIN}/{og_img or "assets/og.jpg"}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">{head_extra}
<meta name="twitter:card" content="summary_large_image">
{head_fonts(L.code)}
<link rel="stylesheet" href="/style.css?v={CSSV}">
<script type="speculationrules">{{"prefetch":[{{"where":{{"or":[{{"href_matches":"/lunyu/*"}},{{"href_matches":"/*/lunyu/*"}}]}},"eagerness":"moderate"}}]}}</script>
{ld}
{analytics(L)}
</head>
<body class="{cls}">
<header class="top"><div class="wrap">
<a href="{P}" class="brand"><img src="/assets/seal-180.png" alt="" width="30" height="30">一孔录<span class="bsub">{MINGTOU.get(L.code, MINGTOU["en"])}</span></a>
<nav><a href="{P}shumu/" class="nvbk">{NAV6(L)[0]}</a>{f'<a href="{P}gongju/" class="nvgj">{NAV6(L)[1]}</a>' if L.code.startswith("zh") else ""}<a href="{P}search.html" class="nvss">{L.t("nav_search")}</a>{f'<a href="{P}kanwu.html" class="kwnav">{L.t("nav_errata")}</a>' if L.code.startswith("zh") else ""}<a href="{P}kaifang.html">{NAV6(L)[2]}</a>
<details class="lang more"><summary>{L.t("nav_more")}</summary><div>{f'<a href="{P}kanwu.html" class="mvonly">{L.t("nav_errata")}</a>' if L.code.startswith("zh") else ""}<a href="{P}kaifang.html" class="mvonly">{NAV6(L)[2]}</a><a href="{P}lunyu/">{lyui(L)["nav"]}</a><a href="{P}zhuanti/">{L.t("nav_topics")}</a><a href="{P}duben.html">{NAV6(L)[3]}</a>{f'<a href="/wenyi/">问易</a>' if gs else ""}{ZHAJI.nav_link(L, P)}{youxi_more(L, P)}{"" if rw else (f'<a href="{P}lunyu/guanxi/">{esc(GX.TR[L.code]["S"]["gx_h1"])}</a>' if not L.code.startswith("zh") and GXD and GX.has_lang(L.code) else "")}{f'<a href="{P}shuyuan/">题名</a>' if gs else ""}<a href="{P}fangfa.html">{lang_tab(FANGFA, L.code)["link"]}</a>{f'<a href="{P}jieru/">接入智器</a>' if L.code.startswith("zh") else ""}<a href="{P}feed.xml">{L.t("feed")}</a><a href="{P}about.html">{L.t("nav_about")}</a><a href="{P}zhichi.html" class="zc">{L.t("zc_link")}</a></div></details>
<details class="lang"><summary><span class="lfull">{L.name}</span><span class="lshort" aria-hidden="true">{LANG_SHORT.get(L.code, L.code[:2].upper())}</span></summary><div>{sw}</div></details></nav>
</div></header>{'<script>(function(){var l=document.querySelector(".top nav>.lang:not(.more)"),w=document.querySelector(".top .wrap");if(l&&w&&innerWidth<=700)w.style.setProperty("--lw",(l.offsetWidth+10)+"px")})()</script>' if ANALYTICS.get("live") else ""}
{note}
{body}
<section class="follow{'' if L.code.startswith('zh') else ' intl'}"><div class="wrap"><h2>{L.t("follow_h")}</h2><div class="fl"><figure><img src="/assets/wechat-qr.jpg?v=1204" alt="WeChat QR" width="129" height="129" loading="lazy"><figcaption>{L.t("follow_wx")}{(" " if not L.code.startswith("zh") else "") + lang_tab(WEN, L.code)["foot"].replace("{p}", P)}{"" if not L.code.startswith("zh") else "。"}</figcaption></figure><a class="btn yt" id="fyt" href="https://www.youtube.com/@yikonglu?sub_confirmation=1" target="_blank" rel="noopener">▶ {L.t("follow_yt")}</a></div></div></section><script>(function(){{var z="";try{{z=Intl.DateTimeFormat().resolvedOptions().timeZone||""}}catch(e){{}}if(!/^Asia\\/(Shanghai|Chongqing|Chungking|Harbin|Urumqi|Kashgar)$|^PRC$/.test(z))return;var a=document.getElementById("fyt");if(!a)return;a.href="https://space.bilibili.com/18385461";a.className="btn bl";a.textContent="{"在哔哩哔哩关注" if L.code.startswith("zh") else "Follow on Bilibili"}"}})();</script>
<footer><div class="wrap">
<div class="fbrand"><img src="/assets/seal-180.png" alt="" width="36" height="36"><div><b>一孔录</b><span>{MINGTOU[L.code] if L.code in ("zh-Hans", "zh-Hant") else L.t("tagline")}</span></div></div>
<p>{L.t("foot_src")}</p>
<p class="where">{where_html(L)}</p>
<div class="fgrp"><p><b>{L.t("grp_read")}</b><a href="{P}shumu/">{L.t("nav_books")}</a>{f'<a href="{P}dufa/">怎么读</a>' if L.code.startswith("zh") else ""}<a href="{P}zhuanti/">{L.t("nav_topics")}</a>{f'<a href="{P}lunyu/xingtu/">《论语》星图</a><a href="{P}lunyu/guanxi/">同问异答与人物</a>' if rw else (f'<a href="{P}lunyu/guanxi/">{esc(GX.TR[L.code]["S"]["gx_h1"])}</a>' if not L.code.startswith("zh") and GXD and GX.has_lang(L.code) else "")}{f'<a href="{P}shuyuan/">题名</a>' if gs else ""}</p><p><b>{L.t("grp_check")}</b><a href="{P}search.html">{L.t("nav_search")}</a><a href="{P}kanwu.html">{L.t("nav_errata")}</a><a href="{P}lunyu/banben/">{L.t("bb_link")}</a><a href="{P}fangfa.html">{lang_tab(FANGFA, L.code)["link"]}</a></p><p><b>{L.t("grp_use")}</b><a href="{P}duben.html">{L.t("db_link")}</a><a href="{P}kaifang.html">{L.t("dt_link")}</a>{f'<a href="{P}jieru/">接入智器</a>' if L.code.startswith("zh") else ""}<a href="{P}feed.xml">{L.t("feed")}</a><a href="{P}about.html">{L.t("nav_about")}</a><a href="{P}yinsi.html">{PRIVACY.get(L.code, PRIVACY["en"])[0]}</a><a href="{P}zhichi.html">{L.t("zc_link")}</a>{SY.link(L, P)}</p></div>
<p class="langs">{sw}</p>
<p class="fcopy">© 2026 {L.t("foot_org")}</p>
<p class="freuse">{L.t("foot_reuse", p=P)}</p>
</div></footer>
{LANG_JS}
{NAVK_JS}
{DIBAR_JS}
{MIRROR_JS.replace("@BAR@", L.t("mirror_bar")).replace("@GO@", L.t("mirror_go")).replace("@LIVE@", ANALYTICS.get("live") or "")}
<script>if("serviceWorker" in navigator)addEventListener("load",function(){{navigator.serviceWorker.register("/sw.js").catch(function(){{}})}})</script>
<script defer src="/assets/a2hs.js?v={A2V}"></script>
<script defer src="/assets/xudu.js?v={XDV}"></script>
{PZ_TAG if L.code.startswith("zh") else ""}
</body>
</html>
"""

def yxl_counts(D):
    """一孔影响力的跨书计数：开讲几部书、已讲原文多少字、视频已公开几集（章数各书单位不同，不作总数）。"""
    now = datetime.datetime.now(datetime.timezone.utc)
    books = 1 + (1 if D.get("ddj") else 0) + (1 if SZJ else 0)  # 11-16 主人：已上网的书都算（论语、道德经、三字经），原来只数论语
    hz = lambda t: len(re.sub(r"[^\u4e00-\u9fff]", "", t or ""))
    dv = [c for c in range(1, 82) if ddj_has_vid(c)] if D.get("ddj") else []
    zi = sum(hz(D["yw"].get(c, "")) for c in D["pub"]) + sum(hz((D["ddj"]["qw"].get(str(c)) or {}).get("text", "")) for c in dv)
    eps = {D["ch2ep"][c][0] for c in D["ch2ep"] if D["ch2ep"][c][1].get("youtube") and (not D["ch2ep"][c][1].get("public_at") or datetime.datetime.fromisoformat(D["ch2ep"][c][1]["public_at"]) <= now)}
    eps = len(eps) + len({DDJ_EPS[str(c)].get("youtube") for c in dv})
    return books, zi, eps

YXL_DAY_FILE = os.environ.get("YK_YXL_DAY_FILE") or "/mnt/project-files/一孔学-内-自媒体/数据/搜索位次/找到分-每日.json"  # 每天一条（score.py 写）

def yxl_hist_line(hist):
    """旧画法：每周一点（没有每日数据时退回用）。"""
    if len(hist) >= 2:
        W, H = 320, 60; mx = max(max(h["score"] for h in hist), 1)
        pts = " ".join(f"{10 + i * (W - 20) / (len(hist) - 1):.1f},{H - 8 - h['score'] / mx * (H - 16):.1f}" for i, h in enumerate(hist))
        svg = f'<svg class="yxline" viewBox="0 0 {W} {H}" width="{W}" height="{H}" aria-hidden="true"><polyline fill="none" stroke="currentColor" stroke-width="2" points="{pts}"/>' + "".join(f'<circle cx="{pt.split(",")[0]}" cy="{pt.split(",")[1]}" r="3" fill="currentColor"/>' for pt in pts.split()) + "</svg>"
        return svg + f'<small>{hist[0]["week"]} 起，每周一点</small>'
    if hist:
        return f'<svg class="yxline" viewBox="0 0 320 60" width="320" height="60" aria-hidden="true"><circle cx="20" cy="30" r="4" fill="currentColor"/></svg><small>{hist[0]["week"][:7]} 从 {hist[0]["score"]} 分起步</small>'
    return ""

def yxl_week_line(y):
    """主人 11-21 定：找到分折线画最近七天、每天一点，画“已测章平均”（没测完的平台只按已测章求平均，跨天可比）。
    缺采的日子不补数：空心点放底线、标“未采”，线在那里断开；数据换周处画虚线（按每日记录里的 week，不按日历周一）。"""
    import datetime as _dt
    try: D = json.load(open(YXL_DAY_FILE, encoding="utf-8"))
    except Exception: return ""
    end = y.get("updated") or (max(D) if D else None)
    if not end: return ""
    e = _dt.date.fromisoformat(end); days = [(e - _dt.timedelta(days=6 - i)).isoformat() for i in range(7)]
    vals = [(D.get(d) or {}).get("adj") for d in days]
    if sum(v is not None for v in vals) < 2: return ""
    W, H, L, R, T, B = 320, 96, 18, 18, 16, 22
    mx = max(max(v for v in vals if v is not None), 1); x = lambda i: L + i * (W - L - R) / 6; yy = lambda v: H - B - v / mx * (H - T - B)
    g = ""; seg = []
    def flush():
        nonlocal g
        if len(seg) >= 2: g += f'<polyline fill="none" stroke="currentColor" stroke-width="2" points="{" ".join(seg)}"/>'
        seg.clear()
    for i, (d, v) in enumerate(zip(days, vals)):
        wk = (D.get(d) or {}).get("week"); pw = next(((D.get(q) or {}).get("week") for q in reversed(days[:i]) if D.get(q)), None)
        if i and wk and pw and wk != pw:
            xb = (x(i - 1) + x(i)) / 2; g += f'<line x1="{xb:.1f}" y1="{T}" x2="{xb:.1f}" y2="{H - B}" stroke="currentColor" stroke-opacity=".35" stroke-dasharray="3 3"/><text x="{xb + 3:.1f}" y="{H - B - 2}" font-size="9" fill="currentColor" fill-opacity=".6">新一周</text>'
        if v is None: flush(); continue
        seg.append(f"{x(i):.1f},{yy(v):.1f}")
    flush()
    for i, (d, v) in enumerate(zip(days, vals)):
        lab = f'<text x="{x(i):.1f}" y="{H - 6}" font-size="9" text-anchor="middle" fill="currentColor" fill-opacity=".6">{d[5:]}</text>'
        if v is None:
            g += f'<circle cx="{x(i):.1f}" cy="{H - B:.1f}" r="3" fill="none" stroke="currentColor" stroke-opacity=".5"/><text x="{x(i):.1f}" y="{H - B - 6:.1f}" font-size="9" text-anchor="middle" fill="currentColor" fill-opacity=".6">未采</text>' + lab
        else:
            g += f'<circle cx="{x(i):.1f}" cy="{yy(v):.1f}" r="3" fill="currentColor"/><text x="{x(i):.1f}" y="{yy(v) - 6:.1f}" font-size="9" text-anchor="middle" fill="currentColor">{v:.1f}</text>' + lab
    last = D.get(days[-1]) or {}; ms = (last.get("measured") or {}).get("yt")
    note = "最近七天，每天一点，按已测章平均画" + (f"（YouTube 本周已测 {ms}/{last.get('chapters')} 章）" if ms else "") + "；大字找到分按全部章算，未测章计 0"
    return f'<svg class="yxline" viewBox="0 0 {W} {H}" width="{W}" height="{H}" aria-hidden="true">{g}</svg><small>{note}</small>'

def yxl_books(books, P):
    """找到分按书分（主人 11-14）：每本书一行（书分＝该书各平台分的平均），点开看各平台分和前 20 条里找得到的章。还没开测的书只列书名。"""
    def bar(sc): return f'<div class="bar"><i style="width:{min(max(float(sc), 0), 100):g}%"></i></div>'
    def link(c):
        if c.startswith("ddj."): return f'{P}daodejing/{c[4:]}.html', f"第 {c[4:]} 章"
        if c.startswith("szj."): return f'{P}sanzijing/{c[4:]}.html', f"第 {c[4:]} 讲"
        p, n = c.split("."); return f'{P}lunyu/{PIAN[p][1]}/{n}.html', c
    out = ""
    for b in books:
        nm = esc(b["name"])
        if b.get("score") is None:
            out += f'<div class="row yxoff"><span>《{nm}》</span><div class="bar"></div><em class="na">有视频后计入</em></div>'; continue
        prow = "".join(f'<div class="row"><span>{esc(pf["name"])}' + (f'<small>本周已测 {pf["measured"]}/{b["chapters"]} 章</small>' if pf.get("partial") else "") + f'</span>{bar(pf["score"])}<em>{pf["score"]}</em></div>' for pf in b["platforms"])
        pn = {"yt": "YouTube", "gsc": "谷歌", "bing": "必应", "bili": "哔哩哔哩"}
        chips = "".join(f'<a href="{h}">{esc(t)}<small>' + " · ".join(f"{pn.get(k, k)} 第 {v} 名" for k, v in f.items() if k != "ch") + "</small></a>" for f in b.get("found", []) for h, t in [link(f["ch"])])
        fd = f'<p class="yxfd">前 20 条里找得到的 {len(b["found"])} 章：</p><div class="yxch">{chips}</div>' if b.get("found") else '<p class="yxfd">本周还没有哪一章进前 20 条。</p>'
        out += (f'<details class="yxbk"><summary class="row"><span>《{nm}》<i class="yxt" aria-hidden="true"></i><small>{b["chapters"]} 章 · 点开看</small></span>{bar(b["score"])}<em>{b["score"]}</em></summary>'
                f'<div class="yxin">{prow}{fd}</div></details>')
    return out

def yxl_block(L, D, P, full=False):
    """首页“一孔影响力”栏（简繁）。四格自证数从站内数据算；“能找到吗”用 影响力.json。full=True 给方法页多出的说明。"""
    y = D.get("yxl") or {}
    n_all = sum(PIAN[p][3] for p in PIAN)
    n_cites = sum(1 for g in D["gao"].values() for x in g["cites"] if x["pages"])
    fam = (1 if D["pages_avail"] else 0) + (1 if any("huang" in v for v in D["zhuben"].values()) else 0) + (1 if D.get("ddj") and D["ddj"].get("img") else 0) + (1 if SZJ_JL["pages"] else 0)  # 朱熹集注、皇侃义疏、王弼注道德经、王相三字经训诂
    kw = D["kw"]; readers = [r for r in kw if kw_reader(r)]
    now = datetime.datetime.now(datetime.timezone.utc)
    vid = {c for c in D["pub"] if c in D["ch2ep"] and D["ch2ep"][c][1].get("youtube") and (not D["ch2ep"][c][1].get("public_at") or datetime.datetime.fromisoformat(D["ch2ep"][c][1]["public_at"]) <= now)}
    nb, zi, ne = yxl_counts(D)
    grid = (f'<div class="yxgrid"><a class="c" href="{P}shumu/"><b>{zi:,}<small>字</small></b><span>原文已讲 · 开讲 {nb} 部书 · 视频已公开 {ne} 集</span></a>'
            f'<a class="c" href="{P}lunyu/banben/"><b>{n_cites}<small>条</small></b><span>引文可核到底本原页</span></a>'
            f'<a class="c" href="{P}lunyu/banben/"><b>{fam}<small>部</small></b><span>底本、注本上了原页图</span></a>'
            f'<a class="c" href="{P}kanwu.html"><b>{len(readers)}<small>条</small></b><span>读者来信 · 勘误共 {len(kw)} 条（均公开）</span></a></div>')
    rows = ""
    for pf in y.get("platforms", []):
        sc = pf.get("score")
        if sc is None: continue
        sh = pf.get("share"); shs = f'<small>占比 {sh}%</small>' if sh is not None else ""
        ms = pf.get("measured"); mtx = f'<small>本周已测 {ms}/{y.get("chapters")} 章</small>' if pf.get("partial") and ms is not None and y.get("chapters") else ""
        rows += f'<div class="row"><span>{esc(pf["name"])}{mtx}</span><div class="bar"><i style="width:{min(max(float(sc), 0), 100):g}%"></i></div><em>{sc}{shs}</em></div>'
    hist = [h for h in y.get("history", []) if h.get("score") is not None]; score = y.get("score")
    trend = yxl_week_line(y) or yxl_hist_line(hist)
    if y.get("books"): rows = yxl_books(y["books"], P)
    find = "" if score is None else (f'<div class="yxfind"><h3>在平台上搜一句原文，能找到一孔录吗</h3>{rows}'
            f'<div class="yxscore"><b>找到分 <strong>{score}</strong></b>' + (f'<b>占比 <strong>{y["share"]}%</strong></b>' if y.get("share") is not None else "") + f'{trend}</div>'
            f'<p>做法：取已发各章首句，不登录搜索，看一孔录讲读是否在前 20 条，折成 0—100 的平台分；平台搜索因人因地而异，你搜到的可能不同。<a class="more" href="{P}yingxiangli.html">方法与原始数据 ›</a></p></div>')
    ix = y.get("index") or {}
    ixp = [f"{nm} {ix[k]['indexed']} / {ix[k]['total']} 页" for k, nm in (("google", "谷歌"), ("bing", "必应")) if isinstance(ix.get(k), dict) and ix[k].get("indexed") is not None and ix[k].get("total")]
    # 11-17 主人定：“收录：必应 N / M 页”这行不再显示（数据仍记在 yingxiangli.json）
    sub = f'每天更新 · 最近一次 {esc(y.get("updated") or D["today"])} · 每个数都可点开核对'
    return f'<section class="wrap narrow yxl"><h2 class="ph">一孔影响力</h2><p class="sub">{sub}</p>{grid}{find}</section>'

def draft_sec(D):
    """方法页“初稿改动比例”一节与逐集表。"""
    dr = D.get("draft") or {}
    if not SHOW_DRAFT or not dr.get("rows"): return ""
    trs = "".join(f"<tr><td>{esc(r['ep'])}</td><td>{r['segments']}</td><td>{r['changed']}</td><td>{100 * r['changed'] / r['segments']:.1f}%</td></tr>" for r in dr["rows"] if r.get("segments"))
    return (f'<h2 id="chugao">初稿改动比例</h2><p>初稿改动比例＝每集最早版与定版旁白/原文段按编号逐段比对，文字不同即算改动，改动段数÷总段数；只算已进定版的集；按季汇总。'
            f'现为 {dr.get("ratio")}%（{dr.get("episodes")} 集、{dr.get("segments")} 段，{esc(str(dr.get("updated", "")))} 更新）。</p>'
            f'<table><thead><tr><th>集</th><th>段数</th><th>改动段</th><th>比例</th></tr></thead><tbody>{trs}</tbody></table>'
            f'<p><a href="/data/chugao-gaidong.json">chugao-gaidong.json</a>（逐集明细）</p>')

def hero_webp():
    """横幅另备 webp（手机 170KB→约 96KB，11-15 主人“过”）；jpg 换了就重出。"""
    A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
    for n in ("hero-m", "hero-w"):
        j, w = os.path.join(A, n + ".jpg"), os.path.join(A, n + ".webp")
        if not os.path.exists(w) or os.path.getmtime(w) < os.path.getmtime(j):
            try:
                from PIL import Image
                Image.open(j).save(w, "WEBP", quality=80, method=6)
            except Exception as e: print("hero webp:", e)
hero_webp()
HERO_V = __import__("hashlib").md5(b"".join(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", f), "rb").read() for f in ("hero-w.jpg", "hero-m.jpg"))).hexdigest()[:8]  # 横幅换图后换地址，免得手机上旧图配新比例（11-14 主人见柯基只剩头）

LY_ICON = {
    "dy": '<path d="M5 4h14v16H5z"/><path d="M8.5 8h7M8.5 12h7M8.5 16h4"/><path d="M17.5 14.5l1.5 1.5 3-3"/>',  # 11-27 易读错字速查
    "xs": '<path d="M4 5.5C6.5 4.5 9.5 4.5 12 6c2.5-1.5 5.5-1.5 8-.5V19c-2.5-1-5.5-1-8 .5-2.5-1.5-5.5-1.5-8-.5z"/><path d="M12 6v13.5"/>',  # 《论语》书页入口图标（11-14 主人：一行一条，配图标）：线描，跟随文字色
 "nl": '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 9.5h17M8 3v4M16 3v4"/><path d="M8 13h2M12 13h2M16 13h0.01M8 16.5h2M12 16.5h2"/>',
 "gx": '<circle cx="12" cy="5.5" r="2.3"/><circle cx="5" cy="18" r="2.3"/><circle cx="19" cy="18" r="2.3"/><circle cx="12" cy="13" r="1.6"/><path d="M12 7.8v3.6M10.7 14.1l-4 2.4M13.3 14.1l4 2.4M7.3 18h9.4"/>',
 "ch": '<path d="M4 5.5h16v10H10l-4.5 3.5v-3.5H4z"/><path d="M8 9.5h8M8 12.5h5"/>',
 "kb": '<path d="M12 6.5C10 5 7 4.5 3.5 5v13c3.5-.5 6.5 0 8.5 1.5 2-1.5 5-2 8.5-1.5V5C17 4.5 14 5 12 6.5z"/><path d="M12 6.5v13"/>',
 "dd": '<circle cx="8" cy="7" r="2.6"/><path d="M3 19.5c0-3.3 2.2-5.5 5-5.5s5 2.2 5 5.5"/><circle cx="16.5" cy="9" r="2.1"/><path d="M14.2 14.6c.7-.4 1.5-.6 2.3-.6 2.4 0 4.2 1.9 4.2 4.8"/>',
 "bb": '<path d="M6 3.5h9l3.5 3.5v13.5H6z"/><path d="M15 3.5V7h3.5"/><circle cx="11.5" cy="13" r="2.8"/><path d="M13.6 15.1l2.4 2.4"/>',
}

def ly_links(L, D, P):
    """《论语》书页入口：一行一条，左图标、中标题与一句说明、右箭头。外文只有版本说明一条（其余页只有中文）。"""
    zh = L.code.startswith("zh")
    rows = []
    if zh:
        if D["lx"]["nl"]: rows.append(("nl", f"{P}nianli/", "《论语》年历", "一天一课，一年一轮；看你生日是哪一句"))
        if GXD: rows.append(("gx", f"{P}lunyu/guanxi/", "同问异答与人物", "同一个问题孔子怎样因人作答；197 位人物各在哪几章"))
        if D["lx"]["ch"]: rows.append(("ch", f"{P}changhe/", "场合用句", "取名、开学、结婚、送别，该说哪一句"))
        rows.append(("kb", f"{P}zhuanti/keben.html", "语文课本里的《论语》", "初中、高中课文选的各章"))
        if D["lx"]["dd"]: rows.append(("dd", f"{P}daidu/", "课本十二章带读", "给老师和家长：怎么带孩子读"))
        if DY.DATA: rows.append(("dy", f"{P}lunyu/duyin/", "易读错字速查", f"{len(DY.DATA['entries'])} 个字的读音，条条对到朱注原页"))
        rows.append(("bb", f"{P}lunyu/banben/", "版本说明", "五家注本用的哪个本子，原页从哪来"))
        rows.append(("xs", f"{P}lunyu/xuanshu.html", "想读纸本", "读哪个版本：朱注、杨伯峻、钱穆怎么选"))
        if L.code == "zh-Hant":
            T = __import__("opencc").OpenCC("s2twp").convert
            rows = [(k, h, T(a), T(b)) for k, h, a, b in rows]
    else:
        if DY.DATA and L.code == "en": rows.append(("dy", f"{P}lunyu/duyin/", "Commonly misread characters", f"{len(DY.DATA['entries'])} readings, each checked against Zhu Xi's page"))
        rows.append(("bb", f"{P}lunyu/banben/", L.t("bb_title"), L.t("bb_sub")))
    li = "".join(f'<li><a href="{h}"><span class="lyi" aria-hidden="true"><svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{LY_ICON[k]}</svg></span>'
                 f'<span class="lyt"><b>{esc(a)}</b><small>{esc(b)}</small></span><span class="lya" aria-hidden="true">›</span></a></li>' for k, h, a, b in rows)
    return f'<ul class="lylinks">{li}</ul>'

def redirect_page(L, target, frag, title):
    """旧网址跳新址：保留 #锚点；noindex＋canonical 指新址。"""
    return (f'<!doctype html><meta charset="utf-8"><title>{esc(title)}｜一孔录</title><link rel="canonical" href="{DOMAIN}/{target}">'
            f'<meta name="robots" content="noindex"><noscript><meta http-equiv="refresh" content="0;url=/{target}{frag}"></noscript>'
            f'<script>location.replace("/{target}"+location.search+(location.hash||"{frag}"))</script><a href="/{target}{frag}">{esc(title)}</a>')

def nl_inline(nl, row):
    """首页“今日《论语》”卡：把建站日前 1 天到后 13 天的年历课直接写进页面，打开就有，不等 nianli-*.json（11-15 主人“过”：防页面跳动）。
    没有的日子记 null（补读日）；超出这段日子才回头去取整年的 json。"""
    by = {r["md"]: r for r in nl}
    t0 = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).date()
    out = {}
    for i in range(-1, 14):
        dd = t0 + datetime.timedelta(days=i); k = f"{dd.month}-{dd.day}"
        out[k] = row(by[k]) if k in by else None
    return json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
def nl_fetch(code, inl):
    """先用页面里写好的那几天；不在其中才去取 /data/nianli-<语种>.json。"""
    return '(function(I,k){return k in I?Promise.resolve(I):fetch("/data/nianli-' + code + '.json").then(function(r){return r.json()})})(' + inl + ',m+"-"+d)'

# 11-14 主人：首页“今日《论语》”不放“读这一章”“生成分享图”，点经句直接进章页（先读，分享留在章页）
MEIRI_Q_JS = ('<script>(function(){var M=document.getElementById("meiri");if(!M)return;var q=M.querySelector("blockquote");if(!q)return;q.setAttribute("role","link");q.tabIndex=0;'
              'function go(){var a=M.querySelector(".mc"),h=a&&a.getAttribute("href");if(h&&h!=="#")location.href=a.href}'
              'q.addEventListener("click",go);q.addEventListener("keydown",function(e){if(e.key==="Enter")go()});'
              # 11-20 主人：首页直接分享，不用点进章页。手机走系统分享面板，电脑复制“经句＋网址”
              'var s=M.querySelector(".ms");if(s)s.addEventListener("click",function(){var a=M.querySelector(".mc"),u=a&&a.getAttribute("href")!=="#"?a.href:location.href,x=(q.textContent||"").trim(),b=s.textContent;'
              'function ok(){s.textContent=s.getAttribute("data-ok");setTimeout(function(){s.textContent=b},1800)}'
              'if(navigator.share&&/Mobi|Android|iPhone|iPad/i.test(navigator.userAgent)){navigator.share({text:x,url:u}).catch(function(){});return}'
              'try{navigator.clipboard.writeText(x+" "+u).then(ok,function(){prompt("",x+" "+u)})}catch(e){prompt("",x+" "+u)}})})()</script>')

def about_zh(L, D, P):
    """关于页（简繁）：一孔自述。主人 11-09 定：不露脸，把匿名当神秘感，信赖靠可查；照片栏放脸是空洞的头像，寓意一孔。主人删掉平台、数字和转载一节（转载说明在开放数据页）。"""
    kwn = len(D["kw"])
    cards = [
        ("原", "每句有出处", "原文照底本逐字录入，注家原话标页码，附原书影像。", f"{P}lunyu/banben/", "看底本"),
        ("勘", "讲错公开记", "原来怎么说、改成什么、依据什么，按日期列着，旧的不删。", f"{P}kanwu.html", f"已记 {kwn} 处"),
        ("法", "做法写明白", "智器帮我起草讲稿、配音、出图，片子由我审片定版；引文和读音的底本页码由智器对着原页图核，页上可点开原页自己对。我的读法署“一孔之见”，不冒充古人。", f"{P}fangfa.html", "看做法"),
        ("开", "数据公开", "原文、白话、引文出处按篇下载，谁都能拿去核。", f"{P}kaifang.html", "下载"),
    ]
    grid = "".join(f'<a href="{h}"><i>{i}</i><b>{t}</b><p>{x}</p><span class="n">{n} →</span></a>' for i, t, x, h, n in cards)
    return f'''<div class="chhead"><div class="wrap">{MT(L)}<h1><span class="no">{L.t("tagline")}</span>关于一孔</h1></div></div>
<main class="wrap narrow prose yks"><p class="about-gj">给一句话，告诉你在哪本书哪一页；给一个字，告诉你怎么读、原页上长什么样；给《论语》里一个人，告诉你他跟孔子说过什么。<a href="{P}gongju/">全部工具 →</a></p><p class="about-def">{L.t("about_def")}</p>
<div class="ykhead"><figure class="ykphoto"><img src="/assets/yikong-kong.svg" alt="一孔的照片：脸是一个空洞，洞里透出《论语》原文" width="400" height="480"><figcaption>一孔</figcaption></figure>
<div><p class="ykmotto">一孔不重要，经文和出处才重要。</p>
<p>我是一孔，不露面，不讲身世，照片只有这一张。古书里“佚名”“某氏曰”多的是，传下来的是话，不是说话的人。</p>
<p>你不必信我，下面这些都能查。</p></div></div>
<div class="ykg">{grid}</div>
<h2 id="zhuanzai">{L.t("about_h4")}</h2><ul><li>{L.t("about_r1")}</li><li>{L.t("about_r2")}</li><li>{L.t("about_r3")}</li><li>{L.t("about_r4")}</li><li>{L.t("about_r5", p=P)}</li></ul>
<h2>在哪里找我</h2><p>留言或写信，每封都看。</p><p class="mailp">{MAIL}</p></main>'''


def yxl_line(L, D, P):
    """首页搜索框下一行小字（简繁）。主人 11-07 定：只留原文已讲字数、视频集数、公开勘误数，找到分等都放方法页。"""
    nb, zi, ne = yxl_counts(D)
    parts = [f"原文已讲 {zi:,} 字", f"视频 {ne} 集", f"公开勘误 {len(D['kw'])} 条"]
    if D.get("hd3"):  # 11-16 改动单五：一孔审片版放最前、最显眼
        parts.insert(0, f'<a class="yk3" href="{P}fangfa.html#hedui">一孔审片版 <b>{sum(1 for c in D["pub"] if c in D["hd3"]["yk"])}</b> 章</a>')
    return f'<p class="yxline-s"><a href="{P}yingxiangli.html">一孔影响力</a> · ' + " · ".join(f"<span>{x}</span>" for x in parts) + "</p>"

# 隐私说明页（/yinsi.html）：七语各一份，繁体由简体转
PRIVACY = {
 "zh-Hans": ("隐私", "隐私说明", "本站收什么、不收什么", [
   "读书不用注册：章页、原页、读音、年历、检索都不用登录，也不设留言区。只有写批注要登录。",
   "登录只用邮箱验证码，不设密码。账号只存三样：一个随机编号、你的邮箱、注册日期；不存姓名、手机号、IP。验证码只存加密后的摘要，10 分钟失效，输错 5 次作废；为了防止有人乱发验证码，会按天数一数同一网络发了几次，记的是打乱后的网络标识，两天后删掉。登录后你的浏览器里存一个只给账号接口用的 cookie，180 天有效，退出登录即删。",
   "批注只给你自己看，不公开，不做评论区。每改写一次都另存一条，旧的留着；删除是真删。账号和批注存在 Cloudflare 的 D1 数据库里（服务器在境外）；验证码信由 Cloudflare 的发信服务从 noreply@yikonglu.com 发出。不给任何第三方，不做行为分析，不发推送，邮箱不拿来发广告。",
   "随时可以在“我的”页把全部批注导出成 Markdown 或 JSON，导出的 JSON 能再导回来。注销账号会立刻删掉账号和全部批注；数据库自带的时间回溯备份最多留 30 天，过后彻底清除。万一一孔录不做了，会提前 90 天在站上公告，这段时间照常开放导出。",
   "访问统计用 Cloudflare Web Analytics：不设 cookie，不认人，只计页面访问量、来路和国家或地区。简体中文页另装百度统计，它会设 cookie，用来计访问量和来路；繁体和外文页不装。",
   "首页那行“此刻在读 / 读者来过”的人数，由我们自己在 Cloudflare 上的一个小程序计：你的浏览器本地存一个随机编号，每分钟告诉它一声“还在读”，它只记这个编号和时间，用来数人数，不存 IP，也不记别的。",
   "章节页里的视频：简体中文页在中国大陆时区的设备上嵌哔哩哔哩播放器（player.bilibili.com），它可能设 cookie，按哔哩哔哩的隐私政策处理；其他情况用 YouTube 的隐私增强模式（youtube-nocookie.com）嵌入，点播放之后才由 YouTube 按它的隐私政策处理。选哪个只看你设备的时区设置，不上传；你手动切换后，选择记在本地。",
   "字体从 Google Fonts 加载，你的浏览器会向谷歌请求字体文件。",
   "语言选择、是否已关掉“装到桌面”提示，记在你浏览器的本地存储里；看过的页面缓存在你的设备上，离线也能打开。这些都不上传。",
   "写信来勘误或提问，信只用来核对和回复。记入勘误页时只署你给的网名，不公开邮箱；想撤下署名，写信说一声就撤。",
   "以上有变动，会改这一页并更新下面的日期。"], "有问题请写信："),
 "en": ("Privacy", "Privacy", "What this site collects, and what it does not", [
   "Reading needs no account and there is no comment section. The Chinese-language pages offer an optional email sign-in, used only to keep your own private notes on chapters; how it works is set out on the Chinese privacy page.",
   "Visits are counted with Cloudflare Web Analytics, which sets no cookies and does not identify you; it counts page views, referrers and country or region. Simplified-Chinese pages also carry Baidu Tongji, which does set cookies for counting visits and referrers; other language versions do not.",
   "The “reading now / readers so far” line on the home page is counted by a small program of ours on Cloudflare: your browser keeps a random ID in local storage and pings it once a minute while you read. It keeps only that ID and the time, to count heads; it does not store your IP address or anything else.",
   "Videos on chapter pages are embedded in YouTube's privacy-enhanced mode (youtube-nocookie.com); once you press play, YouTube handles data under its own privacy policy.",
   "Fonts load from Google Fonts, so your browser requests font files from Google.",
   "Your language choice and whether you dismissed the “add to home screen” tip are kept in your browser's local storage; pages you have read are cached on your device for offline use. None of this is uploaded.",
   "If you write to us with a correction or question, the email is used only to check and reply. If your correction is listed on the corrections page, we show only the username you give us, never your address; write to us and we will remove it.",
   "If anything here changes, we will update this page and the date below."], "Questions: "),
 "ja": ("プライバシー", "プライバシーについて", "このサイトが集めるもの・集めないもの", [
   "読むのに登録は要らず、コメント欄もありません。中国語版のページには、章ごとの自分だけのメモを残すための任意のメールログインがあります。詳しくは中国語版のプライバシーページをご覧ください。",
   "アクセス集計は Cloudflare Web Analytics を使います。cookie を使わず個人を識別せず、閲覧数・参照元・国や地域のみを数えます。簡体字中国語のページにのみ百度統計を入れており、これは閲覧数と参照元を数えるため cookie を使います。",
   "トップページの「いま読書中／これまでの読者」の人数は、Cloudflare 上の小さなプログラムで数えています。ブラウザのローカルストレージにランダムな番号を一つ置き、読んでいる間 1 分ごとに知らせるだけで、記録するのはその番号と時刻のみです。IP アドレスなどは保存しません。",
   "「一孔書院」準備ページの「最初のメンバーになりたい」「一番ほしいもの」は人数を数えるだけで、名前・メール・電話は集めません。同じブラウザで一度押すとローカルに印を残し、二重に数えません。",
   "章ページの動画は YouTube のプライバシー強化モード（youtube-nocookie.com）で埋め込んでいます。再生後は YouTube のプライバシーポリシーに従って扱われます。",
   "フォントは Google Fonts から読み込むため、ブラウザが Google にフォントを要求します。",
   "言語の選択と「ホーム画面に追加」の案内を閉じたかどうかはブラウザのローカルストレージに保存し、読んだページはオフライン用に端末にキャッシュします。いずれも送信しません。",
   "訂正や質問のメールは確認と返信にのみ使います。訂正ページに載せる場合はお知らせいただいたハンドル名のみを記し、メールアドレスは公開しません。削除をご希望ならご連絡ください。",
   "内容を変更した場合はこのページと下の日付を更新します。"], "お問い合わせ："),
 "ko": ("개인정보", "개인정보 안내", "이 사이트가 수집하는 것과 수집하지 않는 것", [
   "읽는 데 가입이 필요 없고 댓글란도 없습니다. 중국어 페이지에는 장마다 자기만 보는 메모를 남기기 위한 선택적 이메일 로그인이 있으며, 자세한 내용은 중국어 개인정보 안내에 있습니다.",
   "방문 통계는 Cloudflare Web Analytics로 집계합니다. 쿠키를 쓰지 않고 개인을 식별하지 않으며 페이지 조회수, 유입 경로, 국가·지역만 셉니다. 간체 중국어 페이지에만 바이두 통계를 넣었으며, 이는 조회수와 유입 경로 집계를 위해 쿠키를 씁니다.",
   "첫 페이지의 ‘지금 읽는 중 / 지금까지 독자’ 숫자는 Cloudflare에 둔 작은 프로그램이 셉니다. 브라우저 로컬 저장소에 무작위 번호 하나를 두고 읽는 동안 1분마다 알릴 뿐이며, 그 번호와 시각만 기록합니다. IP 주소 등은 저장하지 않습니다.",
   "‘일공서원’ 준비 페이지의 ‘첫 회원이 되고 싶다’와 ‘가장 원하는 것’은 숫자만 하나 더하며 이름·이메일·전화번호는 받지 않습니다. 같은 브라우저에서는 로컬에 표시를 남겨 한 번만 셉니다.",
   "장 페이지의 영상은 YouTube 개인정보 보호 강화 모드(youtube-nocookie.com)로 넣었습니다. 재생한 뒤에는 YouTube의 개인정보처리방침에 따릅니다.",
   "글꼴은 Google Fonts에서 불러오므로 브라우저가 Google에 글꼴 파일을 요청합니다.",
   "언어 선택과 ‘홈 화면에 추가’ 안내를 닫았는지 여부는 브라우저 로컬 저장소에 두고, 읽은 페이지는 오프라인용으로 기기에 캐시합니다. 어느 것도 전송하지 않습니다.",
   "정정이나 질문 메일은 확인과 답장에만 씁니다. 정정 페이지에 올릴 때는 알려 주신 닉네임만 적고 메일 주소는 공개하지 않습니다. 삭제를 원하시면 메일로 알려 주세요.",
   "내용이 바뀌면 이 페이지와 아래 날짜를 고칩니다."], "문의: "),
 "fr": ("Confidentialité", "Confidentialité", "Ce que ce site recueille, et ce qu'il ne recueille pas", [
   "Lire ne demande aucun compte et il n'y a pas d'espace de commentaires. Les pages en chinois proposent une connexion facultative par e-mail, servant uniquement à garder vos notes personnelles sur les chapitres ; les détails figurent sur la page de confidentialité en chinois.",
   "Les visites sont comptées avec Cloudflare Web Analytics, sans cookie et sans vous identifier : pages vues, provenance, pays ou région. Les pages en chinois simplifié utilisent en plus Baidu Tongji, qui dépose des cookies pour compter les visites et leur provenance ; les autres langues non.",
   "La ligne « en train de lire / lecteurs jusqu’ici » de l’accueil est comptée par un petit programme à nous sur Cloudflare : votre navigateur garde un identifiant aléatoire en stockage local et le signale une fois par minute pendant la lecture. Seuls cet identifiant et l’heure sont gardés, pour compter ; ni votre adresse IP ni rien d’autre n’est conservé.",
   "Sur la page de l'Académie Yikonglu, « Je veux rejoindre le premier groupe » et « ce que vous voulez le plus » ne font qu'ajouter un à un compteur ; aucun nom, e-mail ni téléphone n'est collecté. Votre navigateur garde une marque locale pour ne compter qu'une fois.",
   "Les vidéos des pages de chapitre sont intégrées en mode de confidentialité renforcée de YouTube (youtube-nocookie.com) ; une fois la lecture lancée, YouTube traite les données selon sa propre politique.",
   "Les polices sont chargées depuis Google Fonts : votre navigateur demande les fichiers de police à Google.",
   "Votre choix de langue et le fait d'avoir fermé l'invitation « ajouter à l'écran d'accueil » sont gardés dans le stockage local de votre navigateur ; les pages lues sont mises en cache sur votre appareil pour la lecture hors ligne. Rien de cela n'est envoyé.",
   "Si vous nous écrivez pour une correction ou une question, le courriel ne sert qu'à vérifier et à répondre. Une correction citée sur la page des corrections ne porte que le pseudonyme que vous nous donnez, jamais votre adresse ; écrivez-nous pour le faire retirer.",
   "Si quelque chose change, nous mettrons à jour cette page et la date ci-dessous."], "Questions : "),
 "es": ("Privacidad", "Privacidad", "Qué recoge este sitio y qué no", [
   "Leer no requiere cuenta y no hay sección de comentarios. Las páginas en chino ofrecen un inicio de sesión opcional por correo, solo para guardar tus notas personales sobre los capítulos; los detalles están en la página de privacidad en chino.",
   "Las visitas se cuentan con Cloudflare Web Analytics, que no usa cookies ni le identifica: solo cuenta páginas vistas, procedencia y país o región. Las páginas en chino simplificado usan además Baidu Tongji, que sí usa cookies para contar visitas y procedencia; las demás lenguas no.",
   "La línea «leyendo ahora / lectores hasta hoy» de la portada la cuenta un pequeño programa nuestro en Cloudflare: su navegador guarda un identificador aleatorio en el almacenamiento local y lo avisa una vez por minuto mientras lee. Solo se guardan ese identificador y la hora, para contar; no se guarda su dirección IP ni nada más.",
   "En la página de la Academia Yikonglu, «Quiero estar en el primer grupo» y «lo que más quiere» solo suman uno a un contador; no se recoge nombre, correo ni teléfono. Su navegador guarda una marca local para contarle una sola vez.",
   "Los vídeos de las páginas de capítulo se insertan en el modo de privacidad mejorada de YouTube (youtube-nocookie.com); al pulsar reproducir, YouTube trata los datos según su propia política.",
   "Las fuentes se cargan desde Google Fonts, así que su navegador pide los archivos de fuente a Google.",
   "Su elección de idioma y si cerró el aviso de «añadir a la pantalla de inicio» se guardan en el almacenamiento local de su navegador; las páginas leídas quedan en caché en su dispositivo para leer sin conexión. Nada de esto se envía.",
   "Si nos escribe con una corrección o una pregunta, el correo solo se usa para comprobar y responder. Si su corrección aparece en la página de correcciones, solo figura el nombre de usuario que nos dé, nunca su dirección; escríbanos y lo retiramos.",
   "Si algo cambia, actualizaremos esta página y la fecha de abajo."], "Preguntas: "),
}
PRIVACY["zh-Hant"] = PRIVACY["zh-Hans"]

DATE_TOK, DATE_TOK_SL, DATE_TOK_YR = "\ue0f0DATE\ue0f1", "\ue0f0DATESL\ue0f1", "\ue0f0DATEYR\ue0f1"
FP_ALIAS = {"读本": "免费读本", "讀本": "免費讀本", **{_k: _v for _v, _k in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fp_alias.json"), encoding="utf-8"))}}  # 11-21 问一孔改“来信”：章页卡片换字不算正文变动  # 11-20 主人：“免费读本”改名“读本”；章页里的读本卡只是换名，不算正文变动，指纹照旧名算
def content_fp(text):
    """11-20（谷歌收录查因“甲”）：页面“内容指纹”只算 <main> 里看得见的文字。改模板、改版式、换脚本、调样式、合并折叠块都不算正文变动，
    站点地图 lastmod 不跟着换；正文字句真改了才换日期。日期字样（页面上的“最后核对”日）也剔掉，免得日期自己牵动指纹。"""
    m = re.search(r"<main\b.*?</main>", text, re.S); t = m.group(0) if m else text
    t = re.sub(r"<(script|style|template|summary|button|nav|aside|h[2-6])\b.*?</\1>", "\x00", t, flags=re.S)  # 小标题、折叠条、按钮、侧栏是版式，不算正文
    t = re.sub(r'<section class="citeit yy".*?(<p class="mailp">.*?</p>)</section>', r'<section class="citeit">\1</section>', t, flags=re.S)  # 11-27 引用本页是模板，自带日期，不算正文变动（只留旧有的来信一行，指纹与改前一致）
    t = t.replace(DATE_TOK, " ").replace(DATE_TOK_SL, " ").replace(DATE_TOK_YR, " ")
    t = __import__("html").unescape(re.sub(r"<[^>]+>", "\x00", t))
    t = re.sub(r"\d{4}[-/年]\d{1,2}[-/月]\d{1,2}日?", " ", t)
    seg = sorted(FP_ALIAS.get(x, x) for x in (re.sub(r"\s+", " ", y).strip() for y in t.split("\x00")) if x)  # 文字块排序后再算：只挪位置、换块不换字，不算改动
    return "t:" + __import__("hashlib").md5("\n".join(seg).encode()).hexdigest()[:16]

DDJ_DIR = os.environ.get("YK_DDJ_DIR") or os.path.join(GAO_DIR, "_道德经")  # 道德经网站素材（内容线程交，结构同论语）
DDJ_CFG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ddj.json")  # {"live": false, "src": 底本名, "img": 原页图根地址}
_DDJ_TK = re.compile(r"p\d{3}(?:—p\d{3})?")
DDJ_YE_LAB = ["四库本"]  # 注文出处页码前的本子名；换本后 load_ddj 改成 ddj.json 的 ye_short
def ddj_wyd_gai(jd, wyd):
    """12-24 换本：讲读稿（共享盘，不改原件）里的页码记号是旧四库本扫描件的页，照 tools/ddj_wyd.json 的 gai 依次改成武英殿本页码。
    记号数对不上（讲读稿后来动过）就停，免得旧页码配上新本名字发出去。"""
    bad = []
    def sub(t, new, tag):
        if len(_DDJ_TK.findall(t)) != len(new): bad.append(tag); return t
        it = iter(new); return _DDJ_TK.sub(lambda m: next(it), t)
    for c, d in jd.items():
        g = (wyd.get("gai") or {}).get(c) or {}
        for j, rows in (d.get("逐句注") or {}).items():
            gg = (g.get("逐句注") or {}).get(j) or []
            if len(gg) != len(rows): bad.append(f"{c} 逐句注 {j}"); continue
            d["逐句注"][j] = [[t, sub(p, new, f"{c} 逐句注 {j}")] for (t, p), new in zip(rows, gg)]
        for k in ("字眼", "别本"):
            if not d.get(k): continue
            t = json.dumps(d[k], ensure_ascii=False)
            if _DDJ_TK.search(t) or g.get(k): t = sub(t, g.get(k) or [], f"{c} {k}")
            for a, b in ((wyd.get("gaizi") or {}).get(c) or {}).get(k) or []: t = t.replace(a, b)
            d[k] = json.loads(t.replace("四库原页", "原页"))  # 页上现在是武英殿本；经文两本只差 61 章一字，这几处已逐条对过新本
        for k, v in d.items():
            if k not in ("逐句注", "字眼", "别本", "核") and _DDJ_TK.search(json.dumps(v, ensure_ascii=False)): bad.append(f"{c} {k}（新出现的页码）")
    if bad: sys.exit("道德经换本：讲读稿页码记号与 tools/ddj_wyd.json 对不上：" + "；".join(bad[:20]) + "。请重出 ddj_wyd.json 的 gai 再建。")

def load_ddj():
    """主人 11-08 定：网站这条线开始做道德经，不等视频。ddj.json live 为 true 且有原文才出页；原文到前一页不出。"""
    cfg = json.load(open(DDJ_CFG, encoding="utf-8")) if os.path.exists(DDJ_CFG) else {}
    if not (cfg.get("live") or os.environ.get("YK_DDJ_LIVE")): return None
    qf = sorted(glob.glob(os.path.join(DDJ_DIR, "_原文", "道德经原文-v*.json")))
    if not qf: return None
    qw = {k: v for k, v in json.load(open(qf[-1], encoding="utf-8")).items() if re.fullmatch(r"\d+", k) and 1 <= int(k) <= 81 and (v or {}).get("text")}
    if not qw: return None
    bh, bh_ok = {}, set()
    for f in sorted(glob.glob(os.path.join(DDJ_DIR, "_白话", "*.md")), key=lambda f: ("核定" in f, f)):  # 核定稿最后读，盖过初稿
        for l in open(f, encoding="utf-8"):
            m = re.match(r"^- 第?(\d+)章?[：:]\s*(.+)$", l.strip())  # 白话稿写“- 第1章：……”
            if m:
                bh[m.group(1)] = m.group(2).strip()
                if "核定" in f: bh_ok.add(m.group(1))
    rd = lambda sub: {os.path.basename(f)[:-5]: json.load(open(f, encoding="utf-8")) for f in glob.glob(os.path.join(DDJ_DIR, sub, "*.json")) if re.fullmatch(r"\d+", os.path.basename(f)[:-5])}
    hj = {}
    for f in sorted(glob.glob(os.path.join(DDJ_DIR, "_互见", "*.csv"))):
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            if r.get("章号") and r.get("内容"):
                hj.setdefault(r["章号"].strip(), {}).setdefault((r.get("句") or "1").strip().lstrip("s"), []).append([r.get("类别", "").strip(), r["内容"].strip(), (r.get("出处") or "").strip(), (r.get("链接") or "").strip()])
    pm = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ddj_pages.json")  # 原页图尺寸 {"p001": [w, h]}，出图时写
    wyd = json.load(open(wf, encoding="utf-8")) if cfg.get("ye") and os.path.exists(wf := os.path.join(os.path.dirname(os.path.abspath(__file__)), "ddj_wyd.json")) else {}  # 12-24 主人点卡：原页换武英殿聚珍版（日本国立公文书馆藏）；录文仍据四库本
    for c_, pp_ in (wyd.get("pages") or {}).items():  # 各章所占页（含只有注文的页）跟新本走，不改共享盘原文文件
        if c_ in qw: qw[c_] = dict(qw[c_], pages=pp_, pdf_page=pp_[0])
    jd = rd("_讲读")  # 讲读札记（11-16 主人：讲读不等视频先补齐；评审/2026-11-16-道德经三字经网页讲读/ 札记转出）：盖过 _未讲 的一孔之见、初稿白话
    an = rd("_未讲")
    if wyd: ddj_wyd_gai(jd, wyd)
    for c_, d_ in jd.items():
        if d_.get("片里落点"): an[c_] = {k_: re.sub(r"〔[^〕]*〕", "", d_[k_]) for k_ in ("片里落点", "常见读法", "字眼", "一孔之见") if d_.get(k_)}
        if d_.get("白话"): bh[c_] = d_["白话"]; bh_ok.add(c_)
    if wyd and cfg.get("ye_short"): DDJ_YE_LAB[0] = cfg["ye_short"]
    return {"qw": qw, "bh": bh, "bh_ok": bh_ok, "zj": rd("_逐句"), "an": an, "jd": jd, "hj": hj, "src": cfg.get("src", ""), "img": cfg.get("img", ""), "zhu": cfg.get("zhu") or "注文", "ye": cfg.get("ye", "") if wyd else "", "wu": (wyd.get("wu") or {}),
            "pages": json.load(open(pm, encoding="utf-8")) if os.path.exists(pm) else {},
            "jl": json.load(open(jl, encoding="utf-8")) if os.path.exists(jl := os.path.join(os.path.dirname(os.path.abspath(__file__)), "ddj_julie.json")) else {},
            "jz": json.load(open(jz, encoding="utf-8")) if os.path.exists(jz := os.path.join(os.path.dirname(os.path.abspath(__file__)), "ddj_julie-zhuzi.json")) else {}}  # 逐句原页框（11-19 第三棒重量）；jz 逐字框（开卷飞字）

DDJ_FL = ("en", "ja")  # 道德经外文页（11-13 主人：英日版 81 章新译也做；译文初稿 tools/i18n/ddj-<语种>.json）
DDJ_TR = {x: json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", f"ddj-{x}.json"), encoding="utf-8")) for x in DDJ_FL if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", f"ddj-{x}.json"))}
DDJ_UI = {
 "en": {"book": "Daodejing", "dao": "Dao Jing", "de": "De Jing", "chn": "Daodejing, chapter {c}", "grp": "{pt} (chapters {a}–{b})", "prog": "{pt} · chapter {c} of 81",
        "lead": "Laozi’s Daodejing (Tao Te Ching) in 81 chapters: the original text of the Siku Quanshu edition with Wang Bi’s commentary, a scan of every page, and a draft English translation that follows Wang Bi’s reading.",
        "tr_h": "Translation", "tr_note": "Draft translation following Wang Bi’s commentary; it will be revised when the chapter is taught.",
        "cap": "Original text from the Siku Quanshu edition of the Laozi Daodejing with Wang Bi’s commentary, page {p} of the base edition.",
        "cap_ye": "Page images: Wuyingdian Juzhen (Palace movable-type) edition of the Laozi Daodejing with Wang Bi’s commentary, National Archives of Japan (Naikaku Bunko), cropped and deskewed by Yikonglu; page {p}. Text transcribed from the Siku Quanshu edition.",
        "bh_note": "Draft plain-Chinese rendering following Wang Bi; it will be checked when the chapter is taught.",
        "bt": "Daodejing (Tao Te Ching): original text, page scans and translation | 81 chapters | 一孔录 Yikonglu",
        "bd": "Laozi’s Daodejing chapter by chapter: the Wang Bi base text, a scan of each page, and an English translation.",
        "md": "Daodejing chapter {c}: the original Chinese, the base-edition page and an English translation. {tr}", "done": "{n} of 81 chapters online", "bili": "Bilibili"},
 "ja": {"book": "道徳経", "dao": "道経", "de": "徳経", "chn": "『道徳経』第{c}章", "grp": "{pt}（第 {a}—{b} 章）", "prog": "{pt}・第 {c}/81 章",
        "lead": "老子『道徳経』八十一章。四庫全書本（王弼注）の原文、全ページの原本画像、王弼注の読みに沿った日本語訳（初稿）を載せています。",
        "tr_h": "現代語訳", "tr_note": "訳は初稿です。王弼注の読みに沿って訳し、講読のときに見直します。",
        "cap": "原文は四庫全書本『老子道徳経』（王弼注）、底本第 {p} ページによる。",
        "cap_ye": "画像は武英殿聚珍版『老子道徳経』（王弼注、国立公文書館 内閣文庫蔵）、一孔録が切り抜き・傾き補正、第 {p} ページ。原文は四庫全書本による。",
        "bh_note": "現代中国語訳は王弼注に沿った初稿です。講読時に見直します。",
        "bt": "『道徳経』原文・原本・現代語訳｜八十一章｜一孔録",
        "bd": "老子『道徳経』を一章ずつ。王弼注本の原文、各ページの原本画像、日本語訳。",
        "md": "『道徳経』第{c}章の原文、原本画像と日本語訳。{tr}", "done": "全 81 章中 {n} 章を掲載", "bili": "ビリビリ"}}
DDJ_CODES = ["zh-Hans", "zh-Hant"] + [x for x in DDJ_FL if x in DDJ_TR]
def ddj_tr_title(code, t):  # 外文章题：译文第一句，截短
    if not t: return ""
    if code == "ja":
        x = re.split(r"(?<=[。])", t)[0].rstrip("。")
        if len(x) > 22: x = re.split(r"[、]", x)[0]
        return x[:22] + ("…" if len(x) > 22 else "")
    x = re.split(r"(?<=[.;?!:])\s", t)[0].rstrip(".;:,")
    if len(x) > 60: x = x[:60].rsplit(" ", 1)[0].rstrip(",;") + "…"
    return x
def ddj_title(qw):  # 章题：取原文开头一句，撞名的往后接
    out = {c: wj_title(v["text"]) for c, v in qw.items()}
    for n in range(2, 6):
        seen = {}
        for c, t in out.items(): seen.setdefault(t, []).append(c)
        dup = [c for v in seen.values() if len(v) > 1 for c in v]
        if not dup: break
        for c in dup: out[c] = wj_title(qw[c]["text"], n)
    return out

def ddj_eps():
    """道德经各集视频（11-14：每发一集，章页和书内路线页自动带上视频）。发布线程照论语的做法，在 数据/网站素材/_时间/章节起点.json 记一条：
    键“道德经-NN-第X章”（或带 "chapters": ["12", "13"]），值 youtube / bvid / public_at / starts（{"12": 秒}）。没有这一条的章照旧显示“视频在做”。"""
    f = os.path.join(GAO_DIR, "_时间", "章节起点.json"); out = {}
    if not os.path.exists(f): return out
    for k, e in json.load(open(f, encoding="utf-8")).items():
        if not (k.startswith("道德经-") and isinstance(e, dict) and e.get("youtube")): continue
        chs = [str(x) for x in e.get("chapters") or []]
        if not chs:
            m = re.search(r"第([〇零一二三四五六七八九十百]+|\d+)章", k)
            if m:
                t = m.group(1); n = int(t) if t.isdigit() else None
                if n is None:
                    D_ = {c: i for i, c in enumerate("零一二三四五六七八九")}; D_["〇"] = 0
                    t2 = t.replace("百", "")
                    if "十" in t2:
                        a, _, b = t2.partition("十"); n = (D_.get(a, 1) if a else 1) * 10 + (D_.get(b, 0) if b else 0)
                    else: n = D_.get(t2, 0)
                chs = [str(n)]
            if not m or re.search(r"[、，]|十.十", m.group(0) if m else k):  # 12-08：“第六、七章”“第十一十二章”猜不准，一集几章须写 chapters
                raise SystemExit(f"章节起点.json：{k} 是一集几章，请在这条里写 \"chapters\": [\"章号\", …]")
        for c in chs: out.setdefault(c, dict(e, name=k.split("-", 2)[-1]))
    return out
DDJ_EPS = ddj_eps()
GXD = GX.load()
def ddj_vid_html(L, c, F):
    """道德经章页视频块：有发布记录就嵌 YouTube（简体页另给哔哩哔哩链接），定时公开的到点由页内脚本显示。"""
    ep = DDJ_EPS.get(str(c))
    if not ep: return ""
    yt = ep["youtube"]; st = (ep.get("starts") or {}).get(str(c)); pub = ep.get("public_at", "")
    future = bool(pub) and datetime.datetime.fromisoformat(pub) > datetime.datetime.now(datetime.timezone.utc)
    src = f'https://www.youtube-nocookie.com/embed/{yt}{f"?start={st}" if st else ""}'
    bl = f'<a href="https://www.bilibili.com/video/{ep["bvid"]}{f"?t={st}" if st else ""}" target="_blank" rel="noopener">{"哔哩哔哩" if L.code.startswith("zh") else "Bilibili"}</a>' if ep.get("bvid") else ""
    return (f'<section class="video"{f' hidden data-pub="{pub}"' if future else ""}><h2><i>{"▶" if F else "看"}</i>{L.t("video")}</h2>'
            f'<div class="vid"><iframe loading="lazy" src="{src}" title="{esc(ep.get("name", ""))}" allowfullscreen></iframe></div>'
            f'<p class="vlinks"><a href="https://www.youtube.com/watch?v={yt}{f"&amp;t={st}s" if st else ""}" target="_blank" rel="noopener">YouTube</a>{bl}</p></section>'
            + ('<script>(function(){var s=document.querySelector("section.video[data-pub]");if(s&&Date.now()>=Date.parse(s.dataset.pub)){s.hidden=false;var o=document.querySelector("section.video.soon");if(o)o.remove()}})()</script>' if future else ""))
def ddj_has_vid(c):
    ep = DDJ_EPS.get(str(c))
    return bool(ep) and (not ep.get("public_at") or datetime.datetime.fromisoformat(ep["public_at"]) <= datetime.datetime.now(datetime.timezone.utc))
DDJ_RT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ddj_routes.json")  # 道德经书内路线（11-14 主人定）：专题页一条路线一页，章页标本章在哪几条路线上
DDJ_RT = json.load(open(DDJ_RT_FILE, encoding="utf-8"))["routes"] if os.path.exists(DDJ_RT_FILE) else []
DDJ_RT_UI = {"zh": {"h": "本章在这几条路线上", "sec": "《道德经》书内路线", "p": "按一个问题读《道德经》：每条路线串起几章，跟着读完一条，这个问题就有了老子自己的回答。视频一集一章，发出后加进对应路线。", "n": "{n} 章", "stop": "第 {k} / {n} 站", "lead": "《道德经》书内路线 · {n} 章", "all": "《道德经》全部八十一章", "rd": "已读 {x} / {n} 章", "zt": "专题"},
             "en": {"h": "Reading routes through this chapter", "sec": "Reading routes through the Daodejing", "p": "Read the Daodejing by one question at a time: each route strings together a few chapters, so Laozi answers the question in his own words.", "n": "{n} chapters", "stop": "stop {k} of {n}", "lead": "A route through the Daodejing · {n} chapters", "all": "All 81 chapters of the Daodejing", "rd": "Read {x} of {n}", "zt": "Topics"},
             "ja": {"h": "この章が入っている読みルート", "sec": "『道徳経』の読みルート", "p": "一つの問いで『道徳経』を読む：各ルートは数章をつなぎ、読み通すと老子自身の答えが見えてきます。", "n": "{n} 章", "stop": "{n} 章中 第 {k} 章目", "lead": "『道徳経』読みルート · {n} 章", "all": "『道徳経』全八十一章", "rd": "{n} 章中 {x} 章読了", "zt": "テーマ"}}
DDJ_RT_CARDS = {}  # 语种 → 专题总页上的路线卡（build_ddj 先算好，专题页取用）
DDJ_RT_JS = """<script>(function(){var s=[];try{s=((JSON.parse(localStorage.getItem("yk_xd")||"{}").b||{}).daodejing||{}).seen||[]}catch(e){}
document.querySelectorAll("[data-ddj]").forEach(function(el){var C=JSON.parse(el.getAttribute("data-ddj")),x=C.filter(function(c){return s.indexOf(c)>=0}).length,t=el.querySelector(".rdn");
if(x&&t)t.textContent=t.getAttribute("data-t").replace("{x}",x).replace("{n}",C.length);var b=el.querySelector(".bar i");if(b)b.style.width=(x/C.length*100).toFixed(1)+"%"});
document.querySelectorAll(".rtl li[data-c]").forEach(function(li){if(s.indexOf(li.getAttribute("data-c"))>=0)li.classList.add("done")})})();</script>"""

def ddj_jd_html(jd, Y=lambda x: x):
    """道德经章页讲读四块（11-16）：注里的关键字、别本怎么写、诸家怎么说、一孔之见（含照今）。数据 _讲读/<章>.json，没有就不出。"""
    if not jd: return ""
    sec = lambda mark, h, inner: f'<section class="sec sec-{mark}"><h2><i>{mark}</i>{h}</h2>{inner}</section>'
    pg = lambda t: re.sub(r"〔(p\d{3}(?:—p\d{3})?)〕", lambda m: f'<small class="pgref">（{DDJ_YE_LAB[0]} {m.group(1)}）</small>', esc(t))
    out = ""
    if jd.get("字眼"): out += sec("注", "王弼注里的关键字", f"<p>{pg(jd['字眼'])}</p>")
    if jd.get("别本"):
        out += sec("本", "别本怎么写", '<p class="note">底本是王弼注《老子道德经》（《钦定四库全书》本）；对照河上公本与马王堆帛书、郭店楚简、北大汉简三种出土本。</p><table class="bbt"><tbody>'
                   + "".join(f'<tr><th>{esc(b["处"])}</th><td>{esc(b["说"])}{f"<br><b>意思：</b>{esc(b[chr(21464)])}" if b.get("变") else ""}</td></tr>' for b in jd["别本"]) + "</tbody></table>")
    if jd.get("诸家"):  # 一家一段：按“朝代＋人名：”切开
        zj = [x for x in re.split(r"(?<=。)(?=(?:三国|旧题|西汉|东汉|汉代|战国|唐|北宋|南宋|宋代|元代|明代|清代|近人|民国)[^：。]{0,16}：)", jd["诸家"]) if x.strip()]
        out += sec("说", "诸家怎么说", "".join(f'<p class="zj1">{quotes(x)}</p>' for x in zj))
    if jd.get("一孔之见"):
        out += sec("读", "一孔之见", f"<p>{quotes(jd['一孔之见'])}</p>" + (f'<p class="zhaojin"><b>放到今天：</b>{quotes(jd["照今"])}</p>' if jd.get("照今") else ""))
    return re.sub(r"〔(p\d{3}[^〕]*)〕", lambda m: f'<small class="pgref">（{DDJ_YE_LAB[0]} {m.group(1)}）</small>', out)

def du_up(jd_html, h2="这一章讲什么"):  # 11-17 主人定：道德经、三字经的“一孔之见”跟论语一样放上层“这一章讲什么”处；查证区不再重复
    m = re.search(r'<section class="sec sec-读"><h2>.*?</h2>(.*?)</section>', jd_html, re.S)
    if not m: return "", jd_html
    inner = re.sub(r"^(<p class=\"note\">.*?</p>)?<p>", lambda x: (x.group(1) or "") + '<p><b class="anlab">一孔之见：</b>', m.group(1), count=1)
    return f'<section class="gist ykan" id="ykan"><h2>{h2}</h2>{inner}</section>', jd_html[:m.start()] + jd_html[m.end():]

def build_ddj(L, D, write, P, S_IDX=None):
    """道德经：书页（道经、德经两组目录）＋各章页（只出简繁）。结构照论语未讲章：原文（可点句）、原页、一孔之见、白话、视频位。返回 URL 列表。"""
    G = D.get("ddj")
    F = not L.code.startswith("zh"); TRD = DDJ_TR.get(L.code) or {}; DU = DDJ_UI.get(L.code, {})
    if not G or (F and not (L.code in DDJ_FL and TRD)): return []
    qw, urls = G["qw"], []
    cs = sorted(qw, key=int); tt = ddj_title(qw)
    if F: tt = {c: ddj_tr_title(L.code, TRD.get(c, "")) or tt[c] for c in cs}
    # 底本录文是四库本繁体：简体页转简体；繁体页用 \ue010…\ue011 包住，to_hant 整页转繁时不碰，原样还底本字形（11-13 主人要道德经先上网站）
    hant = L.code == "zh-Hant"; _t2s = __import__("fanjian").t2s
    Y = (lambda s_: s_) if F else (lambda s_: f"\ue010{s_}\ue011" if s_ else s_) if hant else _t2s
    if hant and not F:  # 11-22 道德经繁体页白话转错（佔有、兇等）用 DDJ_HANT_POST 只在道德经页回正
        _wdj = write
        def write(rel, text): _wdj(rel, text.replace("</main>", DDJ_HANT_MARK + "</main>", 1))
    part = (lambda c: DU["dao"] if int(c) <= 37 else DU["de"]) if F else (lambda c: "道经" if int(c) <= 37 else "德经")
    TL = (lambda s_: esc(s_)) if F else (lambda s_: esc(Y(s_)))  # 章题：外文页是译文，不转
    rel_of = lambda c: f"daodejing/{c}.html"
    def li(c):
        t = qw[c]["text"]
        if F:
            r = TRD.get(c, "")
            return f'<li class="{"" if ddj_has_vid(c) else "wj"}" data-c="{c}"><a href="{P}{rel_of(c)}"><em>{c}</em><b>{TL(tt[c])}</b><span><i class="wjtag">{"▶" if ddj_has_vid(c) else L.t("toc_wj")}</i><span>{esc(r[:90] + ("…" if len(r) > 90 else ""))}</span></span></a></li>'
        return f'<li class="{"" if ddj_has_vid(c) else "wj"}" data-c="{c}"><a href="{P}{rel_of(c)}"><em>{c}</em><b>{esc(Y(tt[c]))}</b><span><i class="wjtag">{"▶ 视频" if ddj_has_vid(c) else L.t("toc_wj")}</i><span lang="zh-Hans">{esc(Y(t[:40]) + ("……" if len(t) > 40 else ""))}</span></span></a></li>'
    def side(c0):
        pt = part(c0)
        return "".join(f'<li class="{"cur" if c == c0 else ""} wj" data-c="{c}"><a href="{P}{rel_of(c)}"><em>{c}</em>{TL(tt[c])}</a></li>' for c in cs if part(c) == pt)
    # 书页
    def ddj_page(sl, nm, body):
        write(f"daodejing/{sl}/index.html", page(L, (f"{DU['book']} · {nm} | 一孔录 Yikonglu" if F else f"《道德经》{nm}｜原文、白话与注｜一孔录"), (DU["bd"] if F else f"《道德经》{nm}逐章原文与白话直译，附底本原页。"), f"daodejing/{sl}/", body, None, "pg-book", codes=DDJ_CODES))
        urls.append(f"{DOMAIN}/{L.prefix}daodejing/{sl}/")
    groups = pian_layer(L, P, write, urls, "daodejing", DU["book"] if F else "道德经", [(sl, pt, DU["grp"].format(pt="", a=a, b=b).strip() if F else f"第 {a}—{b} 章", f'<ol class="toc">{"".join(li(c) for c in cs if a <= int(c) <= b)}</ol>', "")
        for sl, pt, a, b in (("dao", part("1"), 1, 37), ("de", part("38"), 38, 81)) if any(a <= int(c) <= b for c in cs)], f"{P}{rel_of(cs[0])}", ddj_page, mcv(P, "", True, "daodejing", "道德经"))
    body = f"""<div class="chhead bk"><div class="wrap">{mcv(P, "", True, "daodejing", "道德经")}<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a></p>
<h1><span class="no">{DU["done"].format(n=len(cs)) if F else f"《道德经》 · 已上 {len(cs)} / 81 章"}</span>{DU["book"] if F else "道德经"}</h1></div></div>
<main class="wrap narrow"><p class="lead">{DU["lead"] if F else L.t("ddj_lead")}</p>{groups}</main>"""
    ld = {"@context": "https://schema.org", "@type": "Book", "name": DU["book"] if F else "道德经", "author": {"@type": "Person", "name": "Laozi" if L.code == "en" else "老子"}, "url": f"{DOMAIN}/{L.prefix}daodejing/", "inLanguage": L.hreflang}
    write("daodejing/index.html", page(L, DU["bt"] if F else "《道德经》原文、白话与注｜八十一章｜一孔录", DU["bd"] if F else f"《道德经》八十一章逐章原文与白话直译，附底本原页。", "daodejing/", body, ld, "pg-book", codes=DDJ_CODES)); urls.append(f"{DOMAIN}/{L.prefix}daodejing/")
    lab = L.t("wj_pane")
    RU = DDJ_RT_UI["zh" if not F else L.code if L.code in DDJ_RT_UI else "en"]
    RN = lambda r: (r.get(L.code) or r["en"]) if F else r["zh"]
    rt_of = {}
    for r in DDJ_RT:
        for k_, x in enumerate(r["cs"], 1): rt_of.setdefault(str(x), []).append((r, k_))
    def rt_html(c):
        if c not in rt_of: return ""
        return (f'<section class="sec rtsec"><h2><i>{"路" if not F else "⇢"}</i>{esc(RU["h"])}</h2><ul class="rtin">' + "".join(
            f'<li><a href="{P}zhuanti/ddj-{r["slug"]}.html"><b>{esc(RN(r))}</b><small>{RU["stop"].format(k=k_, n=len(r["cs"]))}</small></a></li>' for r, k_ in rt_of[c]) + "</ul></section>")
    DDJ_SH = {"bk": "道德经", "tot": 81, "src": "王弼注《老子道德经》（武英殿聚珍版）", "src2": "王弼注《老子道德经》（武英殿聚珍版）", "pf": "ddj."}  # 分享图按书：书名、章数、底本、读过记录分书
    for k, c in enumerate(cs):
        q = qw[c]; text = q["text"]; url = f"{DOMAIN}/{L.prefix}{rel_of(c)}"; pt = part(c)
        bk_share_x("ddj." + c, k + 1, 0, int(c))
        cite_src = f"Daodejing {c}, 一孔录 Yikonglu" if L.code == "en" else f"『道徳経』第{c}章、一孔録" if F else f"道德经 {c} · 一孔录"
        tr = TRD.get(c, "")
        sents = split_ju(text); hjd = {j_: [[h[0], Y(h[1]), h[2] if hant else _t2s(h[2]), h[3]] for h in v_] for j_, v_ in G["hj"].get(c, {}).items()}
        pgs = [int(x) for x in (q.get("pages") or ([q["pdf_page"]] if q.get("pdf_page") else []))]
        if G.get("ye"):  # 12-24 换本：录文据四库本，书页是武英殿聚珍版；照藏馆条款写出处并标明加工
            cap = (esc(DU["cap_ye"].format(p=", ".join(str(x) for x in pgs) if L.code == "en" else "、".join(str(x) for x in pgs))) if F
                   else (f'书页为{esc(G["ye"])}，图经一孔录裁切校平，第 {"、".join(str(x) for x in pgs)} 页；' if pgs else "") + f'原文据{esc(G["src"])}录。' + esc(Y(G["wu"].get(c, ""))))  # “书页为”打头：首页开卷（kjhome._src_head）取这一截当出处
        else:
            cap = (esc(DU["cap"].format(p=", ".join(str(x) for x in pgs) if L.code == "en" else "、".join(str(x) for x in pgs))) if F
                   else f'原文据{esc(G["src"])}' + (f'，底本第 {"、".join(str(x) for x in pgs)} 页' if pgs else "") + "。" if G["src"] else L.t("source_line"))
        jl = G["jl"].get(c) if len(G["jl"].get(c) or []) == len(sents) else []  # 点句亮列：每句在原页上的框
        hlr = lambda pp: "".join(f'<rect class="hl" data-s="{i}" x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="6"/>' for i, bx in enumerate(jl, 1) for (p_, x0, y0, x1, y1) in bx if p_ == pp)
        pane = "".join(f'<a class="yyp" href="{G["img"]}p{x:03d}.jpg" target="_blank" data-p="p{x:03d}"><svg viewBox="0 0 {G["pages"][f"p{x:03d}"][0]} {G["pages"][f"p{x:03d}"][1]}" role="img" aria-label="{lab} {x}"><image href="{G["img"]}p{x:03d}.jpg" width="{G["pages"][f"p{x:03d}"][0]}" height="{G["pages"][f"p{x:03d}"][1]}"/>{hlr(f"p{x:03d}")}</svg><span>{lab} {x}</span></a>'
                       for x in pgs if G["img"] and f"p{x:03d}" in G["pages"])
        zs = [] if F else (G["zj"].get(c) or {}).get("句") or []
        if zs and len(zs) != len(sents): print(f"  道德经逐句条数不符 {c}：网站 {len(sents)} 句，_逐句 {len(zs)} 句"); zs = []
        bq = f'<blockquote lang="{"zh-Hant" if F else "zh-Hans"}" data-src="{esc(cite_src)}" data-url="{url}" data-short="{"" if F else f"yikonglu.com/daodejing/{c}"}" data-sep="{", " if F else "，"}" data-reads="[]" data-rl="" data-hj="{esc(json.dumps(hjd, ensure_ascii=False))}">'
        rows = []
        dz = bool(zs or pane) and not F
        zy_ = ZJ.zhuyin_book("道德经", c, sents) if dz else None  # 11-18 注音卡（同论语“注”按钮）
        if dz:
            for j, x in enumerate(sents, 1):
                d = {k_: zs[j-1].get(k_) for k_ in ("bh", "zhu", "jj", "yk") if zs[j-1].get(k_)} if zs else {}
                jz = ((G.get("jd") or {}).get(c) or {}).get("逐句注", {}).get(str(j))
                if jz and not d.get("zhu"): d["zhu"] = [[Y(t_), f"{DDJ_YE_LAB[0]} {pg_}" if pg_ else ""] for t_, pg_ in jz]
                d["hj"] = [[f"{h[0]}：{h[1]}", h[2], ""] for h in hjd.get(str(j), [])]
                rows.append(d)
        ju_html = "".join(f'<span class="ju" id="s{j}" data-n="{j}" tabindex="0">{esc(Y(x))}</span>' + (f'<span class="yi" hidden>{esc(rows[j-1]["bh"])}</span>' if rows and rows[j-1].get("bh") else "") for j, x in enumerate(sents, 1))
        if F:  # 英日：原页同屏点句亮列，不挂小卡（同论语外文页）；译文在原文下
            rend = f'<p class="rend">{esc(tr)}</p><figcaption>{esc(DU["tr_note"])}</figcaption>' if tr else ""
            fig = (f'<figure class="yuanwen dz nocard{"" if pane else " nopane"}"><div class="dzgrid"><div>{bq}{ju_html}</blockquote>{langdu_html(L.code, c, "daodejing")}<figcaption>{cap}</figcaption>{rend}</div>'
                   + (f'<div class="yypane">{pane}</div>' if pane else "") + '</div></figure>')
        elif dz:
            yib = '<button type="button" class="yibtn" aria-pressed="false" title="每句下面显示白话">译</button>' if any(r.get("bh") for r in rows) else ""
            fig = (f'<figure class="yuanwen dz{"" if pane else " nopane"}"><div class="dztools"><span class="prog">{pt} · 第 {c}/81 章</span>{yib}{langdu_btn(L.code, c, "daodejing")}</div>'
                   f'<div class="dzgrid"><div>{bq}{ju_html}</blockquote><figcaption>{cap}</figcaption></div>' + (f'<div class="yypane">{pane}</div>' if pane else "") + '</div>'
                   f'<script type="application/json" class="zjdata">{json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")}</script>{zy_tag(zy_)}{mz_kj_tag(G['jz'].get(c), sents) if pane else ''}</figure>')
        else:
            fig = f'<figure class="yuanwen">{bq}{ju_html}</blockquote><figcaption>{cap}</figcaption></figure>'
        an = G["an"].get(c) or {}; gist = ""; faq = []
        if an.get("片里落点"):
            a_lab, a_txt = ykan("zh", an["片里落点"], an.get("常见读法"), an.get("字眼"), basis=f'{G["zhu"]}原话：')
            if an.get("一孔之见"): a_txt = an["一孔之见"]  # 12-27 有讲读的整则用一孔之见，不拼“常有人问……”
            gist = (f'<section class="gist ykan"><h2>{L.t("ch_gist")}</h2><p lang="zh-Hans"><b class="anlab">{esc(a_lab)}</b>{quotes(a_txt)}</p><p class="note">{L.t("wj_an_note")}</p></section>' if F
                    else f'<section class="gist ykan"><h2>{L.t("ch_gist")}</h2><p><b class="anlab">{esc(a_lab)}</b>{quotes(a_txt)}</p></section>')
            if F: an = dict(an, 片里落点="")  # 外文页不出 FAQ
            faq = [] if F else [{"@type": "Question", "name": f"《道德经》第 {c} 章讲什么？", "acceptedAnswer": {"@type": "Answer", "text": an["片里落点"]}},
                   {"@type": "Question", "name": "一孔录怎么读这一章？", "acceptedAnswer": {"@type": "Answer", "text": a_lab + a_txt}}]
        bh = G["bh"].get(c)
        bh_html = ((f'<section class="sec sec-白"><h2><i>白</i>{L.t("baihua")}</h2><p lang="zh-Hans">{esc(bh)}</p>' + "</section>") if F else
                   (f'<section class="sec sec-白"><h2><i>白</i>{L.t("baihua")}：“{esc(Y(seo_q(text)))}”是什么意思</h2><p lang="zh-Hans">{esc(bh)}</p>'
                   + "</section>")) if bh else ""
        vid = ("" if ddj_has_vid(c) else f'<section class="video soon"><h2><i>看</i>{L.t("video")}</h2><p class="vlinks">{L.t("wj_vid")}'
               f'<a href="https://www.youtube.com/@yikonglu" target="_blank" rel="noopener">YouTube</a><a href="https://space.bilibili.com/18385461" target="_blank" rel="noopener">{DU["bili"] if F else "哔哩哔哩"}</a></p></section>') + ddj_vid_html(L, c, F)
        prev_c = cs[k-1] if k > 0 else None; next_c = cs[k+1] if k+1 < len(cs) else None
        pn = "".join(f'<a class="pncard {cl}" href="{P}{rel_of(cc)}"><small>{L.t(lb)}</small><b>{cc}　{TL(tt[cc])}</b></a>' if cc else "<span></span>" for cc, lb, cl in ((prev_c, "prev", "prev"), (next_c, "next", "next")))
        LIVE_A.setdefault(L.code, {})["ddj." + c] = [f'{DU["book"] if F else "道德经"} · {tt[c] if F else Y(tt[c])}', rel_of(c)]
        TRI_TXT["ddj." + c] = {"h": f"《道德经》第 {c} 章 · Daodejing {c} · 道徳経 第{c}章", "y": text if (hant or F) else _t2s(text), "en": (DDJ_TR.get("en") or {}).get(c, ""), "ja": (DDJ_TR.get("ja") or {}).get(c, "")}  # 分享图（外王卡）；英日译文上了再填
        _du, _jdr = ("", "") if F else du_up(ddj_jd_html(G["jd"].get(c), Y))
        body = f"""<div class="chhead bk"><div class="wrap">{mcv(P, "", False, "daodejing", "道德经")}
<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}daodejing/">{DU["book"] if F else "道德经"}</a> › <a href="{P}daodejing/{"dao" if int(c) <= 37 else "de"}/">{pt}</a></p>
<h1><span class="no">{DU["prog"].format(pt=pt, c=c) if F else f"道德经 {c} · {pt}"}{"" if ddj_has_vid(c) else f' · <em class="wjtag">{L.t("wj_tag")}</em>'}</span>{TL(tt[c])}</h1>
</div></div>
<main class="wrap chapter">
<article>
{""}
{fig}
{gist if F else bh_html}
{bh_html if F else (_du or gist)}
{vid}
<div class="chacts">{done_html(L, "ddj." + c)}{share_html(L, "ddj." + c, url, DU["chn"].format(c=c) if F else f"道德经 {c}", tt[c] if F else Y(tt[c]), Y(text), "" if F else an.get("片里落点") or "", tr if F else "", DDJ_SH)}</div>
{"" if F or not next_c else f'<a class="nextread" href="{P}{rel_of(next_c)}">接着读下一章：第 {next_c} 章　{TL(tt[next_c])} ›</a>'}
{rt_html(c)}
{"" if F else lyhj_html([r for r in DDJ_LYHJ if str(r["ch"]) == str(c)], P, "ddj")}
{"" if F or not (_jdr or zy_) else f'<div class="deep"><div class="deephead"><h2>{L.t("ch_deep")}</h2><button type="button" class="foldall" data-o="{L.t("ch_open_all")}" data-c="{L.t("ch_close_all")}">{L.t("ch_open_all")}</button></div><p class="note">{L.t("ch_deep_note")}</p>' + fold((ZJ.zy_section(c, [Y(x) for x in sents], zy_, rows, esc, ZY_NOTE) if zy_ else "") + _jdr) + "</div>"}
<section class="citeit"><p class="mailp">{L.t("report")} {MAIL}</p></section>
<nav class="pn">{pn}</nav>
</article>
<aside><h3>{pt}</h3><ol>{side(c)}</ol></aside>
</main><i id="rc" data-c="ddj.{c}" hidden></i><script type="application/json" class="xddata">{json.dumps({"c": c, "ti": tt[c] if F else Y(tt[c])}, ensure_ascii=False)}</script>"""
        hj_static = "<ul></ul>"
        ld = {"@type": "Article", "headline": f'{DU["chn"].format(c=c)} {tt[c]}' if F else f"道德经 {c} {Y(tt[c])}", "inLanguage": L.hreflang, "url": url,
              "author": {"@type": "Organization", "name": "一孔录", "url": DOMAIN}, "about": {"@type": "Book", "name": "道德经"}}
        if not F: ld["mentions"] = lyhj_ld([r for r in DDJ_LYHJ if str(r["ch"]) == str(c)])
        ld = {"@context": "https://schema.org", "@graph": [ld] + ([{"@type": "FAQPage", "mainEntity": faq}] if faq else [])}
        if F: js = SHARE_JS + JU_JS.replace("@HJH@", L.t("hj_h")).replace("@HJ@", "<ul></ul>").replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + ZJ.HL_JS
        else: js = SHARE_JS + FOLD_JS + (ZJ.ZJ_JS.replace("@IMG@", "做成分享图").replace("@TABS@", json.dumps([["bh", "白话"], ["zhu", G["zhu"]], ["jj", "集解"], ["yk", "一孔读法"], ["hj", "本句互见"]], ensure_ascii=False)).replace("@NONE@", "这一句的逐句白话和注还在整理，整章白话见下文。")
              if dz else JU_JS.replace("@HJH@", L.t("hj_h")).replace("@HJ@", hj_static)).replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + (ZJ.KJ_JS if (zy_ or 'class="zjkj"' in fig) else "")
        if S_IDX is not None: S_IDX.append({"c": f'{DU["book"] if F else "道德经"} {c}', "t": tt[c] if F else Y(tt[c]), "u": P + rel_of(c), "y": Y(text), "x": tr if F else (bh or "") + " " + (an.get("片里落点") or "")})
        if F: ttl, desc = f'{DU["chn"].format(c=c)} {tt[c]} | 一孔录 Yikonglu', DU["md"].format(c=c, tr=tr[:110] + ("…" if len(tr) > 110 else ""))
        else: ttl, desc = f"{Y(seo_head(text))}｜原文与白话｜道德经 {c}｜一孔录", f"{Y(text[:70])}……《道德经》第 {c} 章原文与白话直译。"
        _tt = TRI_TXT["ddj." + c]; _og = OG.make3("ddj." + c, _tt["h"], _t2s(text), _tt["en"], _tt["ja"], "逐字读经典原文")  # 11-19 每章分享图（向论语看齐）
        write(rel_of(c), page(L, ttl, desc, rel_of(c), body + js, ld, "pg-chapter pg-wj", og_img=_og, codes=DDJ_CODES)); urls.append(url)
    cards = ""
    for r in DDJ_RT:
        rc = [str(x) for x in r["cs"] if str(x) in qw]
        if not rc: continue
        nm = esc(RN(r))
        rd = f'<p class="rdbox" data-ddj="{esc(json.dumps(rc))}"><span class="bar"><i></i></span><span class="rdn" data-t="{esc(RU["rd"])}"></span></p>'
        body = f'''<div class="chhead"><div class="wrap"><p class="crumb"><a href="{P}zhuanti/">{RU["zt"]}</a> › <a href="{P}zhuanti/#ddjrt">{esc(RU["sec"])}</a></p><h1><span class="no">{RU["lead"].format(n=len(rc))}</span>{nm}</h1></div></div>
<main class="wrap narrow">{rd}<ol class="ztl rtl">{"".join(li(c) for c in rc)}</ol><p class="note"><a href="{P}daodejing/">{esc(RU["all"])}</a></p>
<p class="chmore">''' + "".join(f'<a href="{P}zhuanti/ddj-{q["slug"]}.html">{esc(RN(q))}</a>' for q in DDJ_RT if q is not r) + f"</p></main>{DDJ_RT_JS}"
        ttl = f"{RN(r)} | {DU['book']} | 一孔录 Yikonglu" if F else f"{RN(r)}｜《道德经》书内路线 {len(rc)} 章｜一孔录"
        desc = (RU["lead"].format(n=len(rc)) + ": " + ", ".join(rc)) if F else f"《道德经》书内路线“{RN(r)}”：按王弼本第 {'、'.join(rc)} 章读，每章原文、白话与底本原页。"
        write(f"zhuanti/ddj-{r['slug']}.html", page(L, ttl, desc, f"zhuanti/ddj-{r['slug']}.html", body, codes=DDJ_CODES)); urls.append(f"{DOMAIN}/{L.prefix}zhuanti/ddj-{r['slug']}.html")
        cards += f'<a class="gsroute rtcard" data-ddj="{esc(json.dumps(rc))}" href="{P}zhuanti/ddj-{r["slug"]}.html"><div><b>{nm}<span>{RU["n"].format(n=len(rc))}</span></b><p><span class="bar"><i></i></span><span class="rdn" data-t="{esc(RU["rd"])}"></span></p></div></a>'
    if cards: DDJ_RT_CARDS[L.code] = f'<h2 class="ph" id="ddjrt">{esc(RU["sec"])}</h2><p class="note">{esc(RU["p"])}</p><div class="gsroutes rtcards">{cards}</div>{DDJ_RT_JS}'
    return urls

SZJ_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "szj.json")  # 三字经（11-13 主人“先上”：按一孔录讲义原文，三十九讲；白话初稿；王相训诂原页待补）
SZJ = json.load(open(SZJ_FILE, encoding="utf-8")) if os.path.exists(SZJ_FILE) else []
SZJ_JL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "szj_julie.json")  # 王相《三字经训诂》1831 年和刻本原页（图片仓库 sanzijing/pNNN.jpg，拆单页、校平）与逐组框 {pages, jl:{讲:{组:[[页,x0,y0,x1,y1],…]}}}
SZJ_JL = json.load(open(SZJ_JL_FILE, encoding="utf-8")) if os.path.exists(SZJ_JL_FILE) else {"pages": {}, "jl": {}}
SZJ_JZ_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "szj_julie-zhuzi.json")  # 11-19 逐字原页框 {讲:{字:[[原页字,页,列,x0,y0,x1,y1(,讲义字)]…], 组:{组:[起,止)}}}，坐标同图床原页
SZJ_JZ = json.load(open(SZJ_JZ_FILE, encoding="utf-8"))["讲"] if os.path.exists(SZJ_JZ_FILE) else {}
SZJ_KJ_BAD = []
def szj_kj(n, gs, Y):
    """三字经开卷：每字原页框 z（没有框的组给 null，那组不飞字）；外加按逐字框并起来的组框 {组:[[页,x0,y0,x1,y1]…]}（按页、列并）。字对不上就整讲不给。"""
    d = SZJ_JZ.get(str(n))
    if not d or not d.get("组"): return None, None
    t2s = _MZT2S; z, box = [], {}
    for g in gs:
        zs = ZJ.CJK.findall(Y(g[1])); r = d["组"].get(str(g[0]))
        if not r: z += [None] * len(zs); continue
        ch = d["字"][r[0]:r[1]]
        if len(ch) != len(zs) or any(ZJ._vn(t2s(a[7] if len(a) > 7 else a[0])) != ZJ._vn(t2s(b)) for a, b in zip(ch, zs)):
            SZJ_KJ_BAD.append(f"{n}.{g[0]}"); return None, None
        cols = {}
        for a in ch:
            k = (a[1], a[2]); b = cols.get(k)
            cols[k] = [min(b[0], a[3]), min(b[1], a[4]), max(b[2], a[5]), max(b[3], a[6])] if b else a[3:7]
        box[str(g[0])] = [[p, *v] for (p, _), v in cols.items()]
        z += [[a[1], a[3], a[4], a[5] - a[3], a[6] - a[4]] for a in ch]
    if not any(z): return None, None
    return '<script type="application/json" class="zjkj">' + json.dumps({"z": z}, ensure_ascii=False, separators=(",", ":")) + "</script>", box
SZJ_IMG = "https://img.yikonglu.com/sanzijing/"
SZJ_WX_NO = {22, 23, 24, 26, 69, 70, 71, 72, 73, 74, 75}  # 王相本没有的组（讲义据后出通行本补）
SZJ_YW = {  # 讲义与王相本对照（11-13 逐句核对）：组号 → 说明
    11: "王相本作“首孝弟”，“弟”通“悌”。",
    22: "王相本无此组。五色、五味、五臭三组是后出通行本补的，这里据通行本。",
    23: "王相本无此组（同上，后出通行本补）。",
    24: "王相本无此组（同上，后出通行本补）。",
    26: "王相本无此组。“四声”一组是后出通行本补的，这里据通行本。",
    28: "王相本作“至元曾”，清人避康熙帝玄烨的名讳，改“玄”为“元”。",
    32: "王相本作“详训诂”，“故”“诂”相通。",
    69: "王相本无此组。王相本讲历代到宋为止（“炎宋兴，受周禅，十八传，南北混”），下接“十七史”；辽、金、元、明、清到民国这七组是后人续写，这里据通行本。",
    70: "王相本无此组（后人续写，见第 69 组）。", 71: "王相本无此组（后人续写，见第 69 组）。", 72: "王相本无此组（后人续写，见第 69 组）。",
    73: "王相本无此组（后人续写，见第 69 组）。", 74: "王相本无此组（后人续写，见第 69 组）。", 75: "王相本无此组（后人续写，见第 69 组）。",
    76: "王相本作“十七史”。后来正史增多，通行本改作“廿二史”，这里从通行本。",
    89: "王相本作“能赋碁”，“碁”同“棋”。",
    90: "王相本“颖”作“頴”，同字异写。",
    100: "王相本“籝”作“籯”，同字异写。",
}
LANGDU_SZJ = set(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "langdu-szj.json"), encoding="utf-8"))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "langdu-szj.json")) else set()
CNUM = lambda n: "一二三四五六七八九十"[n - 1] if n <= 10 else ("十" + "一二三四五六七八九"[n - 11] if n < 20 else ("一二三四五六七八九"[n // 10 - 1] + "十" + ("一二三四五六七八九"[n % 10 - 1] if n % 10 else "")))
LIVE_A = {}  # 各语种“今天有人读了”里论语之外的书：{语种: {"ddj.6"/"szj.15": [标题, 相对路径]}}（11-13 主人问别的书有没有人读）
SZJ_FL = ("en", "ja")  # 三字经外文页（11-13 主人：“三字经的多语种搞定一下”；先英日，译文初稿 tools/i18n/szj-<语种>.json：g 逐组、name 讲名、jt 卷名、sum 讲义摘要、yw 异文）
SZJ_TR = {x: json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", f"szj-{x}.json"), encoding="utf-8")) for x in SZJ_FL if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", f"szj-{x}.json"))}
SZJ_CODES = ["zh-Hans", "zh-Hant"] + [x for x in SZJ_FL if x in SZJ_TR]
SZJ_JUAN = {"卷一": 1, "卷二": 2, "卷三": 3, "卷四": 4, "卷五": 5, "卷六": 6}
SZJ_UI = {
 "en": {"book": "Three Character Classic", "juan": "Part {j}", "grp": "Part {j} · {jt} (lectures {a}–{b})", "lec": "Lecture {n}", "prog": "{jt} · lecture {n} · {k} groups",
        "lead": "The Three Character Classic (Sanzijing), 1,200 characters in 101 groups, read in 39 weekly lectures following Yikonglu's Father's Lecture Notes. Each lecture gives the Chinese text, a scan of the base edition, Wang Xiang's Sanzijing xungu (1831 Japanese reprint), with every group framed on the page, a recording of the text and a draft English translation.",
        "cap": "Base edition: Wang Xiang's Sanzijing xungu (1831 Japanese reprint), checked line by line. The page scans are from that edition; click a group to frame it on the page.",
        "cap_nopane": "None of the groups in this lecture are in the base edition, Wang Xiang's Sanzijing xungu (1831 Japanese reprint); the text here comes from later popular editions, so there is no page scan. See 'Compared with Wang Xiang\'s edition' below.",
        "cap_no": " Groups marked * are not in Wang Xiang's edition; they are supplied from later popular editions.", "cap_yw": " Differences are listed under 'Compared with Wang Xiang\'s edition'.",
        "tr_h": "Translation", "tr_note": "Draft translation; it will be revised when the lecture is filmed.", "yw_h": "Compared with Wang Xiang's edition", "grp_n": "Group {g}",
        "jy_h": "From the Father's Lecture Notes", "jy_note": "Translated from Yikonglu's Father's Lecture Notes for the Three Character Classic, written for a parent teaching a child.",
        "vlead": "The video for this lecture is still in production. For now this page gives the text, the base-edition pages, a recording and a translation.",
        "none": "This lecture adds no new text.", "bt": "Three Character Classic (Sanzijing): text, page scans and translation | 39 lectures | 一孔录 Yikonglu",
        "bd": "The Three Character Classic in 39 lectures: the Chinese text, scans of Wang Xiang's base edition with each group framed, recordings and an English translation.",
        "md": "Three Character Classic, lecture {n}: the Chinese text, the base-edition pages and an English translation. {tr}", "bili": "Bilibili", "pane": "Page"},
 "ja": {"book": "三字経", "juan": "巻{j}", "grp": "巻{j}・{jt}（第 {a}—{b} 講）", "lec": "第 {n} 講", "prog": "{jt}・第 {n} 講・{k} 組",
        "lead": "『三字経』千二百字・百一組を、一孔録『三字経・父の講義』に沿って三十九講に分け、週に一講ずつ読みます。各講に原文、底本の王相『三字経訓詁』（1831 年和刻本）の原本画像（組ごとに枠表示）、朗読、日本語訳（初稿）を載せています。",
        "cap": "底本は王相『三字経訓詁』（1831 年和刻本）。原文は一句ずつ照合済み。原本画像は同本。組をクリックすると原本の該当箇所に枠が出ます。",
        "cap_nopane": "この講の組はどれも底本の王相『三字経訓詁』（1831 年和刻本）になく、後世の通行本によって補ったものなので、原本画像はありません。下の「王相本との対照」を参照。",
        "cap_no": "「補」印の組は王相本になく、後世の通行本によって補っています。", "cap_yw": "異同は下の「王相本との対照」に。",
        "tr_h": "現代語訳", "tr_note": "訳は初稿です。講義動画を作るときに見直します。", "yw_h": "王相本との対照", "grp_n": "第 {g} 組",
        "jy_h": "『父の講義』より", "jy_note": "一孔録『三字経・父の講義』（親が子に教えるための講義ノート）から訳出。",
        "vlead": "この講の動画は制作中です。まず原文・原本画像・朗読・訳を載せています。",
        "none": "この講では新しい原文を読みません。", "bt": "『三字経』原文・原本・現代語訳｜三十九講｜一孔録",
        "bd": "『三字経』を三十九講で。原文、王相本の原本画像（組ごとに枠表示）、朗読、日本語訳。",
        "md": "『三字経』第{n}講の原文、原本画像と日本語訳。{tr}", "bili": "ビリビリ", "pane": "原本"}}
# 11-14 主人定“给《论语》特殊地位”（图样 1—4 做）：导航第一项“论语”、首页今日《论语》放大＋本周读了几天、首页主经一格、书架页主书一格；口号暂不进首页横幅
LY_UI = {
 "zh-Hans": {"nav": "论语", "h": "主经", "k": "一天一章，一年一轮", "s": "二十篇 {n} 章原文全在站上 · 已讲 {d} 章 · {z} 章逐字对过朱熹集注本原页", "go": "从学而篇读起", "toc": "全书目录", "kb": "语文课本里的《论语》", "db": "读本",
             "more": "从《论语》读出去：", "soon": "{n} 部筹备中 ›", "open": "打开《论语》", "strip": "今日《论语》", "read": "读这一章 →", "close": "今天不再显示", "wk": "本周你读了 {n} 天", "wk0": "本周还没读", "cal": "按《论语》年历，一年一轮", "shelf": "书架 · 古籍原页逐句对读"},
 "zh-Hant": {"nav": "論語", "h": "主經", "k": "一天一章，一年一輪", "s": "二十篇 {n} 章原文全在站上 · 已講 {d} 章 · {z} 章逐字對過朱熹集注本原頁", "go": "從學而篇讀起", "toc": "全書目錄", "kb": "語文課本裡的《論語》", "db": "讀本",
             "more": "從《論語》讀出去：", "soon": "{n} 部籌備中 ›", "open": "打開《論語》", "strip": "今日《論語》", "read": "讀這一章 →", "close": "今天不再顯示", "wk": "本週你讀了 {n} 天", "wk0": "本週還沒讀", "cal": "按《論語》年曆，一年一輪", "shelf": "書架 · 古籍原頁逐句對讀"},
 "en": {"nav": "Analects", "h": "The main book", "k": "One chapter a day, the whole book every year", "s": "All {n} chapters online · {d} taught on video · Zhu Xi's commentary with page scans", "go": "Start with Book 1", "toc": "Contents", "kb": "", "db": "",
        "more": "Also on the shelf: ", "soon": "{n} more in preparation ›", "open": "Open the Analects", "strip": "Today's Analects", "read": "Read this chapter →", "close": "Hide for today", "wk": "Days you read this week: {n}", "wk0": "Not read yet this week", "cal": "", "shelf": "On the shelf"},
 "ja": {"nav": "論語", "h": "主たる一冊", "k": "一日一章、一年で一巡り", "s": "全 {n} 章の原文を掲載 · 動画で解説 {d} 章 · 朱熹『論語集注』の原本画像つき", "go": "学而篇から読む", "toc": "目次", "kb": "", "db": "",
        "more": "書架にはほかに：", "soon": "ほか {n} 部を準備中 ›", "open": "『論語』を開く", "strip": "今日の『論語』", "read": "この章を読む →", "close": "今日は表示しない", "wk": "今週読んだ日：{n} 日", "wk0": "今週はまだ読んでいません", "cal": "", "shelf": "書架"},
}
def lyui(L): return dict(LY_UI["en"], **{k: v for k, v in ((FILL.get(L.code) or {}).get("ly") or {}).items() if LY_UI["en"].get(k) and k != "nav"}, nav=L.t("lunyu").replace("The ", "")) if L.code not in LY_UI else LY_UI[L.code]
SZJ_PROG = {"zh-Hans": "原文全 · 讲读视频陆续更新", "zh-Hant": "原文全 · 講讀視頻陸續更新", "en": "{n} lectures online", "ja": "全 {n} 講を掲載",
            "ko": "{n}강 모두 공개", "fr": "{n} leçons en ligne", "es": "{n} lecciones en línea", "de": "Alle {n} Lektionen online",
            "vi": "Đủ {n} bài", "id": "{n} pelajaran tersedia", "ru": "Все {n} уроков"}
WJ_PROG = {"en": "{n} / {total} chapters online", "ja": "{n} / {total} 章を掲載", "ko": "{n} / {total}장 공개", "fr": "{n} / {total} chapitres en ligne", "es": "{n} / {total} capítulos en línea",
           "de": "{n} / {total} Kapitel online", "vi": "{n} / {total} chương", "id": "{n} / {total} bab tersedia", "ru": "{n} / {total} глав"}  # 道德经等未讲书的进度（外文；中文仍用 bk_prog_wj）
def wjprog(L, n, total): return WJ_PROG[L.code].format(n=n, total=total) if L.code in WJ_PROG else L.t("bk_prog_wj", n=n, total=total)

SZJ_LYHJ_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "szj_lyhj.json")  # 三字经各讲《论语》互见（11-14 主人“全上”；表见 评审/2026-11-14-论语互见/）
SZJ_LYHJ = json.load(open(SZJ_LYHJ_FILE, encoding="utf-8")) if os.path.exists(SZJ_LYHJ_FILE) else []
SZJ_JD_DIR = os.path.join(GAO_DIR, "_三字经", "_讲读")  # 11-16 主人点“过，批量做”：各讲讲读札记（常见读法、字眼、别本、诸家、一孔之见、照今、核定白话、逐组注）
SZJ_JD = {int(os.path.basename(f_)[:-5]): json.load(open(f_, encoding="utf-8")) for f_ in glob.glob(os.path.join(SZJ_JD_DIR, "*.json")) if os.path.basename(f_)[:-5].isdigit()}

def szj_jd_html(jd, hant=False):
    """三字经讲页讲读四块（11-17，照道德经 ddj_jd_html）：注（王相训诂关键字）、本（别本怎么写）、说（诸家怎么说）、读（一孔之见＋放到今天）。"""
    if not jd: return ""
    _t2s = __import__("fanjian").t2s
    # 王相等原话本来是繁体：繁体页上护住不再转（\ue010…\ue011），免得“爲”被改成“為”
    K = (lambda t: re.sub(r"“([^”]+)”", lambda m: f"“\ue010{m.group(1)}\ue011”" if _t2s(m.group(1)) != m.group(1) else m.group(0), t)) if hant else (lambda t: t)
    sec = lambda mark, h, inner: f'<section class="sec sec-{mark}"><h2><i>{mark}</i>{h}</h2>{inner}</section>'
    pg = lambda t: re.sub(r"〔(p\d{3}(?:—p\d{3})?)〕", lambda m: f'<small class="pgref">（王相本 {m.group(1)}）</small>', quotes(K(t)))
    out = ""
    if jd.get("字眼"): out += sec("注", "王相训诂里的关键字", f"<p>{pg(jd['字眼'])}</p>")
    if isinstance(jd.get("别本"), list) and jd["别本"]:  # 只有用字差异的讲写一句“从略”，不出这块
        out += sec("本", "别本怎么写", '<p class="note">底本是清王相《三字经训诂》（1831 年和刻本）；对照清代《三字经注解备要》《三字经集注音疏》、章太炎《重订三字经》与《三字经增注》、朝鲜与日本刻本。</p><table class="bbt"><tbody>'
                   + "".join(f'<tr><th>{esc(b["处"])}</th><td>{quotes(K(b["说"]))}{f"<br><b>意思：</b>{quotes(K(b[chr(21464)]))}" if b.get("变") else ""}</td></tr>' for b in jd["别本"]) + "</tbody></table>")
    if jd.get("诸家"):  # 一家一段：按“朝代＋书名或人名：”切开
        zj = [x for x in re.split(r"(?<=。)(?=(?:清|明|元|宋|民国|近人|朝鲜|日本|章太炎)[^：。]{0,24}：)", jd["诸家"]) if x.strip()]
        out += sec("说", "诸家怎么说", "".join(f'<p class="zj1">{pg(x)}</p>' for x in zj))
    if jd.get("一孔之见"):
        out += sec("读", "一孔之见", (f'<p class="note">常见的问法：{quotes(K(jd["常见读法"]))}</p>' if jd.get("常见读法") else "") + f"<p>{pg(jd['一孔之见'])}</p>"
                   + (f'<p class="zhaojin"><b>放到今天：</b>{quotes(K(jd["照今"]))}</p>' if jd.get("照今") else ""))
    return out
# 12-03 三字经挑错 S15：章太炎系世界书局本是《三字经增注》（zengzhu-ntl/nlc），朝鲜本才是《增注三字经》（zengzhu-cnts）
LYHJ_SRC = [("wx-", "王相"), ("yinshu", "《三字经音疏》"), ("beiyao", "《三字经备要》"), ("zengzhu-ntl", "《三字经增注》"), ("zengzhu-nlc", "《三字经增注》"), ("zengzhu-cnts", "《增注三字经》"), ("jizhu", "渥美《三字经集注》")]
DDJ_LYHJ_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ddj_lyhj.json")  # 道德经各章《论语》互见（11-14 主人“全上”，138 条；表见 评审/2026-11-14-论语互见/道德经-论语互见-v1.md）
DDJ_LYHJ = json.load(open(DDJ_LYHJ_FILE, encoding="utf-8")) if os.path.exists(DDJ_LYHJ_FILE) else []
# 11-16 首页定位（主人：“以论语为主，牵出一整套经典系列”）：首页副标、标题、摘要
# 12-13 主人点卡：引文点开框到行（先只 1.1）。数据 tools/yinwen_kuang.json；链接照旧指整页原图，脚本接管后打开带框的原页
YWK = json.load(open(os.path.join(HERE, "yinwen_kuang.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "yinwen_kuang.json")) else {}
YWK_LAB = {"zh-Hans": ("转述，原话在此", "朱红框是这句原话在底本上的位置", "打开原图", "关闭"), "zh-Hant": ("轉述，原話在此", "朱紅框是這句原話在底本上的位置", "打開原圖", "關閉"),
           "en": ("Paraphrase: the original wording is here", "The red frame marks where this passage is on the base edition page", "Open the plain image", "Close"),
           "ja": ("要約：原文はここ", "朱の枠が底本でのこの文の位置です", "元画像を開く", "閉じる")}
YWK_JS = r"""<div id="ywk" class="ywk" hidden role="dialog" aria-modal="true"><div class="ywkbar"><span class="ywkt"></span><a class="ywko" target="_blank" rel="noopener"></a><button type="button" class="ywkx"></button></div><div class="ywkb"></div></div>
<script>(function(){var O=document.getElementById('ywk');if(!O)return;var L=JSON.parse(O.dataset.l),Z=JSON.parse(O.dataset.z),B=O.querySelector('.ywkb'),NS='http://www.w3.org/2000/svg';
O.querySelector('.ywkt').textContent=L[1];O.querySelector('.ywko').textContent=L[2];O.querySelector('.ywkx').textContent='× '+L[3];
function el(n,a,p){var e=document.createElementNS(NS,n);for(var k in a)e.setAttribute(k,a[k]);if(p)p.appendChild(e);return e}
var T0=null;function shut(){O.hidden=true;B.textContent='';document.documentElement.classList.remove('ywkon');if(T0&&T0.focus)try{T0.focus({preventScroll:true})}catch(e){}T0=null}
O.querySelector('.ywkx').onclick=shut;O.addEventListener('click',function(e){if(e.target===O||e.target===B)shut()});addEventListener('keydown',function(e){if(O.hidden)return;if(e.key==='Escape')shut();else if(e.key==='Tab'){var f=[].slice.call(O.querySelectorAll('a[href],button')),i=f.indexOf(document.activeElement);if(e.shiftKey){if(i<=0){e.preventDefault();f[f.length-1].focus()}}else if(i<0||i===f.length-1){e.preventDefault();f[0].focus()}}});
document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a.pg[data-k]');if(!a||e.ctrlKey||e.metaKey||e.shiftKey)return;e.preventDefault();
var K=JSON.parse(a.dataset.k),zs=a.dataset.zs==='1',pgs=[],first=null;K.forEach(function(b){if(pgs.indexOf(b[0])<0)pgs.push(b[0])});B.textContent='';O.querySelector('.ywko').href=a.href;
pgs.forEach(function(pg){var sz=Z[pg],W=sz[0],H=sz[1],u=a.href.replace(/p(\d+)\.jpg(\?[^#]*)?/,function(m,n){return +n===pg?m:'p'+('00'+pg).slice(-3)+'.jpg'}),f=document.createElement('figure');B.appendChild(f);
var sv=el('svg',{viewBox:'0 0 '+W+' '+H,role:'img'},f);el('image',{href:u,width:W,height:H},sv);var d='M0 0H'+W+'V'+H+'H0Z';
K.forEach(function(b){if(b[0]!==pg)return;d+='M'+b[1]+' '+b[2]+'v'+b[4]+'h'+b[3]+'v'+(-b[4])+'Z'});el('path',{d:d,'fill-rule':'evenodd','class':'ywkm'},sv);
K.forEach(function(b){if(b[0]!==pg)return;var r=el('rect',{x:b[1],y:b[2],width:b[3],height:b[4],'class':'ywkr'},sv);if(!first)first=r});
if(zs&&pg===K[0][0]){var b=K[0],t=el('text',{x:b[1]+b[3]+30,y:b[2]+6,'class':'ywkl','writing-mode':'tb'},sv);t.textContent=L[0]}
var c=document.createElement('figcaption');c.textContent=(document.documentElement.lang.indexOf('zh')===0?'原页 ':'p. ')+pg;f.appendChild(c)});
O.hidden=false;document.documentElement.classList.add('ywkon');T0=a;O.querySelector('.ywkx').focus({preventScroll:true});if(first)setTimeout(function(){first.scrollIntoView({block:'center',inline:'center'})},60)})})()</script>"""
HOMEPOS = {
    "zh-Hans": ("从《论语》开始 · 对着原页读经典", "一孔录｜中华古籍原页动读计划", "《论语》《孟子》《大学》《中庸》《周易》《道德经》等十二部经典，逐句对底本原页：原文、白话、读音、注家原话，每句标底本页码，错了公开改。"),  # 12-13 主人点卡“两处都改”（SEO 外参核实）
    "zh-Hant": ("從《論語》開始 · 對著原頁讀經典", "一孔錄｜中華古籍原頁動讀計劃", "《論語》498 章逐句對朱熹集注原頁：原文、白話、讀音、注家原話、公開勘誤。再從《論語》讀到《道德經》《三字經》，各章互見《論語》。"),
    "en": ("Start with the Analects · read the classics against their original pages", None, "All 498 chapters of the Analects, line by line against the pages of Zhu Xi's commentary: original, plain Chinese, readings, the commentators' own words, public corrections. From the Analects on to the Daodejing and the Three-Character Classic, each chapter cross-referenced to the Analects."),
    "ja": ("『論語』から読む · 原本の頁と照らして古典を読む", None, "『論語』498章を朱熹集注の原頁と一句ずつ照合：原文・現代語訳・読み・注釈家の原文・公開訂正。『論語』から『道徳経』『三字経』へ、各章を『論語』と照らし合わせて読みます。"),
    "ko": ("『논어』에서 시작해 · 원본 쪽과 맞대어 고전을 읽기", None, "『논어』 498장을 주희 집주 원본 쪽과 한 구절씩 대조: 원문, 현대어 풀이, 독음, 주석가의 원문, 공개 정오표. 『논어』에서 『도덕경』『삼자경』으로, 각 장을 『논어』와 맞대어 읽습니다."),
    "fr": ("Commencer par les Entretiens · lire les classiques face à leurs pages d’origine", None, "Les 498 chapitres des Entretiens, phrase par phrase face aux pages du commentaire de Zhu Xi : texte, chinois moderne, prononciations, paroles des commentateurs, errata publics. Des Entretiens vers le Daodejing et le Classique des trois caractères, chaque chapitre renvoyant aux Entretiens."),
    "es": ("Empezar por las Analectas · leer los clásicos frente a sus páginas originales", None, "Los 498 capítulos de las Analectas, frase a frase frente a las páginas del comentario de Zhu Xi: texto, chino moderno, pronunciación, palabras de los comentaristas, erratas públicas. De las Analectas al Daodejing y al Clásico de los tres caracteres, cada capítulo remitido a las Analectas."),
    "de": ("Mit den Gesprächen beginnen · die Klassiker an ihren Originalseiten lesen", None, "Alle 498 Kapitel der Gespräche des Konfuzius, Satz für Satz an den Seiten von Zhu Xis Kommentar geprüft: Urtext, modernes Chinesisch, Lesungen, Kommentatoren im Wortlaut, öffentliche Korrekturen. Weiter zum Daodejing und zum Dreizeichenklassiker, jedes Kapitel mit Verweis auf die Gespräche."),
    "vi": ("Bắt đầu từ Luận Ngữ · đọc kinh điển đối chiếu trang gốc", None, "498 chương Luận Ngữ, từng câu đối chiếu với trang gốc chú giải của Chu Hy: nguyên văn, bạch thoại, cách đọc, lời các nhà chú giải, đính chính công khai. Từ Luận Ngữ đọc sang Đạo Đức Kinh, Tam Tự Kinh, mỗi chương đối chiếu với Luận Ngữ."),
    "id": ("Mulai dari Analek · membaca kitab klasik berdampingan dengan halaman aslinya", None, "498 bab Analek, kalimat demi kalimat dicocokkan dengan halaman tafsir Zhu Xi: teks asli, bahasa Tionghoa modern, lafal, kata-kata para penafsir, ralat terbuka. Dari Analek berlanjut ke Daodejing dan Klasik Tiga Aksara, setiap bab dirujuk silang ke Analek."),
    "ru": ("Начиная с «Лунь юя» · классика рядом с подлинными страницами", None, "Все 498 глав «Лунь юя», фраза за фразой сверенные со страницами комментария Чжу Си: оригинал, современный китайский, чтения, слова комментаторов, открытые исправления. Дальше — к «Дао дэ цзину» и «Троесловию», каждая глава со ссылками на «Лунь юй»."),
}
KJ_CODES = ("zh-Hans", "zh-Hant", "en", "ja")  # 12-11 主人点卡选甲“开卷”：这四种首页换新首屏；七种已 noindex 的语种照旧
HOME_DEFER = []
XT_PAGE_H1 = {"zh-Hans": "《论语》星图", "zh-Hant": "《論語》星圖", "en": "Analects star map", "ja": "『論語』星図"}
XT_PAGE_DESC = {"zh-Hans": "《论语》498 章连成一张星图：本书互见、同问异答、人物、场合，以及别的书引到哪一章。拖动旋转，点星看连着哪几章。",
                "zh-Hant": "《論語》498 章連成一張星圖：本書互見、同問異答、人物、場合，以及別的書引到哪一章。拖動旋轉，點星看連著哪幾章。",
                "en": "All 498 chapters of the Analects as a star map: cross-references, the same question answered differently, people, settings, and where other books quote it.",
                "ja": "『論語』498 章を一枚の星図に：本書内の互見、同じ問いへの異なる答え、人物、場面、他の書が引く章。"}
KJ_BELOW = {"zh-Hans": {"vh": "视频", "vn": "集", "vp": "每一集讲到的句子，都能回到这里的原页上核对。", "vall": "全部平台"},
            "en": {"vh": "Videos", "vn": "episodes", "vp": "Every line read in an episode can be checked here against the original page.", "vall": "All platforms"},
            "ja": {"vh": "動画", "vn": "本", "vp": "動画で読んだ句は、どれもここで原頁と照らし合わせられます。", "vall": "すべての配信先"}}
HOMEDEF = {"zh-Hans": "一孔录（Yikonglu）是以《论语》为主经、逐句对底本原页的经典讲读，其他经典各章互见《论语》。", "zh-Hant": "一孔錄（Yikonglu）是以《論語》為主經、逐句對底本原頁的經典講讀，其他經典各章互見《論語》。",
           "en": "Yikonglu (一孔录) is a reading of the Chinese classics centred on the Analects and checked line by line against the pages of the base edition; every other classic is cross-referenced to the Analects chapter by chapter."}

YOUXI = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "youxi.json"), encoding="utf-8"))


def youxi_banner(L):  # 11-30 主人：首页顶端横幅邀请玩游戏试玩版（数据 tools/youxi.json，只出简繁中文首页）
    if YOUXI.get("首页条幅关"): return ""  # 12-10 主人：小游戏从首页顶栏拿掉，改放“更多”里（youxi_more）
    sb = YOUXI.get("首页条幅") or {}  # 12-05 条幅换《近悦远来》，条幅下一行小字链接另一款
    b = YOUXI.get("on") and (sb.get(L.code) or YOUXI["条幅"].get(L.code))
    if not b: return ""
    href = sb.get("href", YOUXI["href"]) if sb.get(L.code) else YOUXI["href"]
    css = ('<style>.yxban{display:block;background:var(--fg);color:var(--bg);text-decoration:none}.yxban .wrap{display:flex;align-items:center;gap:.6em 1em;flex-wrap:wrap;padding:.7em 16px}'
           '.yxban .tg{border:1px solid currentColor;border-radius:3px;padding:0 .45em;font-size:.82em;letter-spacing:.05em}.yxban b{font-size:1.05em}.yxban .p{flex:1 1 16em;opacity:.92}'
           '.yxban .go{background:var(--bg);color:var(--fg);border-radius:4px;padding:.35em .9em;white-space:nowrap}.yxban:hover .go{background:var(--stage)}@media(max-width:700px){.yxban .p{display:none}.yxban .wrap{padding:.55em 16px}.yxban .go{margin-left:auto}.yxban .gl{display:none}.yxban .wrap{flex-wrap:nowrap}.yxban b{white-space:nowrap}}'
           '.yxalt{background:var(--fg);border-top:1px solid rgba(242,241,234,.15)}.yxalt .wrap{text-align:right;padding:.15em 16px .3em;font-size:.8em}.yxalt a{color:var(--bg);opacity:.8;text-decoration:none}.yxalt a:hover{opacity:1;text-decoration:underline}</style>')
    alt = f'<div class="yxalt"><div class="wrap"><a href="{b["另"][1]}">{b["另"][0]} →</a></div></div>' if b.get("另") else ""
    return css + (f'<a class="yxban" href="{href}"><div class="wrap"><span class="tg">{b["tag"]}</span><b>{b["t"]}</b><span class="p">{b["p"]}</span>'
                  f'<span class="go"><span class="gl">{b["btn"][:-2]}</span>{b["btn"][-2:]} →</span></div></a>') + alt


# 12-12 网站工具化·检索修复：章号直查（1.1、论语 1.1、孟子1.1）、去标点、简繁互查（字级映射，查询和数据都归到简体再比）、成语出处表（tools/chengyu.json）、结果标“章号、成语出处、正文、题目、白话与注”
_T2S_CACHE = {}
def _t2s_map(idx):
    if "m" in _T2S_CACHE: return _T2S_CACHE["m"]
    cc = __import__("opencc").OpenCC("s2t"); chars = set()
    for d in idx: chars.update(d.get("y", "")); chars.update(d.get("t", "")); chars.update(d.get("c", ""))
    m = {}
    for ch in chars:
        if "一" <= ch <= "鿿" or "㐀" <= ch <= "䶿":
            t = cc.convert(ch)
            if len(t) == 1 and t != ch: m[t] = ch
    _T2S_CACHE["m"] = m; return m
def search_js(L, P, idx):
    # 12-14 全站审查第二批（改法单-第二批-v1 一节 C01—C07）：书名加原句、正文先于注、章号精确与“提及”、进章定位 ?k=、分批 50 条与筛选写进网址、零结果给退路
    CY = json.load(open(os.path.join(HERE, "chengyu.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "chengyu.json")) else {}
    cy = {k: v for k, v in CY.items() if not k.startswith("_")}
    ZH = L.code.startswith("zh")
    lab = {"zh-Hans": ["章号", "成语出处", "成语另见", "正文", "题目", "白话或注释提及", "成语化用", "全部", "通假关联", "同", "注释提及"], "zh-Hant": ["章號", "成語出處", "成語另見", "正文", "題目", "白話或注釋提及", "成語化用", "全部", "通假關聯", "同", "注釋提及"]}.get(L.code, ["Chapter", "Idiom source", "Idiom, also", "Text", "Title", "Notes", "Idiom, adapted", "All", "Variant character", " = ", "Mentioned in notes"])
    UI = {"zh-Hans": {"via": "按“X”查到", "more": "再看 50 条", "cur": "当前 A / 全部 B", "ty": {"c": "章号与成语", "y": "正文", "t": "题目", "x": "白话与注"}, "none": "可以试试：", "q2": "去掉问句，查“X”", "pian": "《论语·X》目录", "jiang": "《三字经》第 X 讲", "near": "本站底本作“X”", "zh": ""},
          "zh-Hant": {"via": "按“X”查到", "more": "再看 50 條", "cur": "當前 A / 全部 B", "ty": {"c": "章號與成語", "y": "正文", "t": "題目", "x": "白話與注"}, "none": "可以試試：", "q2": "去掉問句，查“X”", "pian": "《論語·X》目錄", "jiang": "《三字經》第 X 講", "near": "本站底本作“X”", "zh": ""},
          "en": {"via": "Searched for “X”", "more": "Show 50 more", "cur": "Showing A of B", "ty": {"c": "Chapter no.", "y": "Text", "t": "Title", "x": "Notes"}, "none": "Try:", "q2": "X", "pian": "X", "jiang": "X", "near": "X", "zh": "Search the Chinese original across the whole site"},
          "ja": {"via": "「X」で検索", "more": "さらに 50 件", "cur": "B 件中 A 件", "ty": {"c": "章番号", "y": "本文", "t": "題", "x": "訳と注"}, "none": "こちらもどうぞ：", "q2": "X", "pian": "X", "jiang": "X", "near": "X", "zh": "中国語の原文でサイト全体を検索"}}
    ui = UI.get(L.code) or dict(UI["en"], zh="")
    TJ = {k: v for k, v in json.load(open(os.path.join(HERE, "tongjia.json"), encoding="utf-8")).items() if not k.startswith("_")} if os.path.exists(os.path.join(HERE, "tongjia.json")) else {}  # 12-13 功能第一批：通假与常见误记
    BKN = ({"lunyu": "论语", "mengzi": "孟子", "daodejing": "道德经", "sanzijing": "三字经", "zhouyi": "周易", "daxue": "大学", "zhongyong": "中庸", "tongjian": "资治通鉴", "sunzi": "孙子兵法", "xinjing": "心经", "shijing": "诗经", "tangshi300": "唐诗三百首", "qianjiashi": "千家诗", "guwenguanzhi": "古文观止", "baijiaxing": "百家姓", "qianziwen": "千字文"} if ZH
           else {"lunyu": "論語", "daodejing": "道徳経", "sanzijing": "三字経"} if L.code == "ja"
           else {"lunyu": "Analects", "daodejing": "Daodejing", "sanzijing": "Three Character Classic"})  # E03：英日筛选栏用书名，不露 daodejing、threecharacterclassic
    BOOKS = [["资治通鉴", "资治通鉴"], ["通鉴", "资治通鉴"], ["孙子兵法", "孙子兵法"], ["孙子", "孙子兵法"], ["道德经", "道德经"], ["老子", "道德经"], ["三字经", "三字经"], ["论语", "论语"], ["孟子", "孟子"], ["大学", "大学"], ["中庸", "中庸"], ["周易", "周易"], ["易经", "周易"], ["心经", "心经"], ["诗经", "诗经"], ["唐诗三百首", "唐诗三百首"], ["唐诗", "唐诗三百首"], ["千家诗", "千家诗"], ["古文观止", "古文观止"], ["百家姓", "百家姓"], ["千字文", "千字文"]] if ZH else []
    PI = {v[0]: v[1] for v in PIAN.values()} if ZH else {}
    SN = L.t("search_n", n="N")
    TJN = "原句沒找到，按通假找到 N 章" if "hant" in L.code.lower() else "原句没找到，按通假找到 N 章" if ZH else SN
    J = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    head = ("let D=null;const q=document.getElementById('q'),R=document.getElementById('res');"
            "const TS=" + J(_t2s_map(idx)) + ",CY=" + J(cy) + ",LB=" + J(lab) + ",BKN=" + J(BKN) + ",TJ=" + J(TJ) + ",ZI=" + J(P + "zi/" if ZH else "")
            + ",UI=" + J(ui) + ",BOOKS0=" + J(BOOKS) + ",PI0=" + J(PI) + ",SN=" + J(SN) + ",TJN=" + J(TJN) + ",NONE=" + J("<p class=empty>" + L.t("search_none") + "</p>") + ",PX=" + J(P) + ",ZH=" + J(ZH) + ";")
    return head + r"""const E=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])),U=encodeURIComponent;
const C0=s=>(s||'').toLowerCase().replace(/(\d)\s*[．.:：·]\s*(\d)/g,'$1.$2').replace(/[\s　-〿＀-／：-＠［-｀｛-･“”‘’·•…—,;:!?'"()\[\]{}<>《》〈〉「」『』]/g,'').replace(/\.(?!\d)|(^|[^\d])\./g,'$1'),N=s=>Array.from(C0(s)).map(c=>TS[c]||c).join('');
const RAW=(src,kk)=>{const i=N(src).indexOf(kk);return i<0?kk:C0(src).substr(i,kk.length)};
const BK=c=>{const m=N(c).match(/^[^\d第]*/);return m?m[0]:''},NU=c=>(N(c).match(/\d+/g)||[]).map(Number).join('.');
const BOOKS=BOOKS0.map(x=>[N(x[0]),x[1]]),PI={};for(const k in PI0)PI[N(k)]=PI0[k];const LY=BKN.lunyu||'论语';
function cut(s,k){const i=s.toLowerCase().indexOf(k.toLowerCase());if(i<0)return E(s.slice(0,60))+(s.length>60?'…':'');const a=Math.max(0,i-24);return(a?'…':'')+E(s.slice(a,i))+'<mark>'+E(k)+'</mark>'+E(s.slice(i+k.length,i+k.length+36))+'…'}
function li(d,tag,k,src,w){const h=d.u+(w&&k&&w!=='t'?'?k='+U(k)+'&w='+w:'');return '<li><a href="'+h+'"><em>'+d.c+'</em><b>'+E(d.t)+' <small class="stag">'+tag+'</small></b><span>'+cut(src,k)+'</span></a></li>'}
function find(k){const kn=N(k),out=[],seen=new Set(),add=(d,tag,src,r,w,kk)=>{if(seen.has(d.u))return;seen.add(d.u);out.push({b:d._b,r:r,t:w||'c',h:li(d,tag,(w==='y'||w==='x')?RAW(src,kk||kn):(kk||k),src,w)})};
const m=kn.match(/^([^\d]*?)(\d+(?:\.\d+)?)$/);let nu='';
if(m){const bk=m[1].replace(/^第/,'');nu=m[2].split('.').map(Number).join('.');D.filter(d=>d._n===nu&&(!bk||N(d._b).startsWith(bk)||bk.startsWith(N(d._b))||d._b.startsWith(bk))).sort((a,b)=>(a._b===LY?0:1)-(b._b===LY?0:1)).forEach(d=>add(d,LB[0],d.y,1))}
for(const w in CY){const nw=N(w);if(nw!==kn&&!(kn.length>=4&&nw.indexOf(kn)===0))continue;const v=CY[w];[[v.主,v.关系==='化自'?LB[6]:LB[1]]].concat((v.另见||[]).map(c=>[c,LB[2]])).forEach(([c,tag])=>{const d=D.find(x=>x.c===c&&x.u.indexOf('/lunyu/')>=0)||D.find(x=>x.c===c);if(d)add(d,tag,d.y,0)})}
if(kn&&!m){let bb='',rest='';for(const [nm,b] of BOOKS){if(nm&&kn.startsWith(nm)&&kn.length>nm.length){bb=b;rest=kn.slice(nm.length);break}}
 const full=D.filter(d=>d._y.includes(kn));full.forEach(d=>add(d,LB[3],d.y,2,'y'));
 if(rest&&!full.length){D.forEach(d=>{if(d._b===bb&&d._y.includes(rest))add(d,LB[3],d.y,2,'y',rest)});D.forEach(d=>{if(d._b===bb&&d._t.includes(rest))add(d,LB[4],d.t,3,'t',rest)});D.forEach(d=>{if(d._b===bb&&d._x.includes(rest))add(d,LB[5],d.x,4,'x',rest)})}
 D.forEach(d=>{if(d._t.includes(kn))add(d,LB[4],d.t,3,'t')});D.forEach(d=>{if(d._x.includes(kn))add(d,LB[5],d.x,4,'x')})}
if(m){const re=new RegExp('(^|[^\\d.])'+nu.replace(/\./g,'\\.')+'(?![\\d]|\\.\\d)');D.forEach(d=>{if(re.test(d._x))add(d,LB[10],d.x,5,'x',nu)})}
const tj=[],tl=[];if(!m){let kt=kn;for(const a in TJ){const na=N(a);if(kt.includes(na)){kt=kt.split(na).join(N(TJ[a].o));tl.push(TJ[a].o+LB[9]+a+'（'+TJ[a].src+'）')}}if(kt!==kn)D.forEach(d=>{if(!seen.has(d.u)&&d._y.includes(kt)){seen.add(d.u);tj.push(li(d,LB[8],RAW(d.y,kt),d.y,'y'))}})}
out.forEach((o,i)=>o.i=i);out.sort((a,b)=>a.r-b.r||(a.b===LY?0:1)-(b.b===LY?0:1)||a.i-b.i);return {kn:kn,out:out,tj:tj,tl:tl}}
const CN='〇一二三四五六七八九';function cnum(s){if(/^\d+$/.test(s))return +s;let n=0,t=0;for(const c of s){const v=CN.indexOf(c);if(v>=0)t=v;else if(c==='十'){n+=(t||1)*10;t=0}else return 0}return n+t}
function alt(k){const s=[],kn=N(k);
 let k2=k.trim().replace(/[？?。！!\s]+$/,'');for(let i=0;i<3;i++)k2=k2.replace(/(到底|究竟)?(是)?(什么|啥|甚么)意思(呢|啊|呀)?$|的意思$|是什么$|出自(哪里|哪儿|何处|哪|哪本书|哪一章)$|的出处$|出处$|怎么理解$|怎么读$|[？?]$/,'').trim();
 if(k2&&k2!==k.trim()){const r=find(k2);if(r.out.length||r.tj.length)s.push('<a href="?q='+U(k2)+'">'+E(UI.q2.replace('X',k2))+'</a>（'+(r.out.length+r.tj.length)+'）')}
 const pm=kn.replace(/^论语/,'').replace(/篇$/,'').replace(/第[一二三四五六七八九十]+$/,'').replace(/篇$/,'');if(PI[pm])s.push('<a href="'+PX+'lunyu/'+PI[pm]+'/">'+E(UI.pian.replace('X',pm))+'</a>');
 const jm=kn.match(/^三字经第?([0-9一二三四五六七八九十]+)讲?$/);if(jm){const n=cnum(jm[1]);if(n>=1&&n<=39)s.push('<a href="'+PX+'sanzijing/'+n+'.html">'+E(UI.jiang.replace('X',n))+'</a>')}
 if(ZH&&kn.length>=4){let c=0;for(const d of D){const y=d._y,L=kn.length;for(let i=0;i+L<=y.length&&c<5;i++){let x=0;for(let j=0;j<L&&x<2;j++)if(y[i+j]!==kn[j])x++;if(x===1){c++;s.push('<a href="'+d.u+'?k='+U(y.substr(i,L))+'&w=y">'+E(d.c)+'</a> '+E(UI.near.replace('X',y.substr(i,L))));break}}if(c>=5)break}}
 if(!ZH&&UI.zh)s.push('<a href="/search.html?q='+U(k)+'">'+E(UI.zh)+' ›</a>');
 return s}
let S={k:'',r:null,b:'',t:'',n:50};
function setUrl(){const p=new URLSearchParams();p.set('q',S.k);if(S.b)p.set('b',S.b);if(S.t)p.set('t',S.t);if(S.n>50)p.set('n',S.n);history.replaceState(null,'','?'+p.toString());document.querySelectorAll('.top .lang:not(.more) a[href], .langs a[href]').forEach(function(x){x.href=x.href.split('?')[0]+'?q='+U(S.k)})}
function plural(s,n){return(!ZH&&n===1)?s.replace('chapters','chapter'):s}
function render(){const r=S.r,out=r.out;if(S.b&&!out.some(o=>o.b===S.b))S.b='';const fb=out.filter(o=>!S.b||o.b===S.b);if(S.t&&!fb.some(o=>o.t===S.t))S.t='';const f=fb.filter(o=>!S.t||o.t===S.t);
 const bks=[];out.forEach(o=>{if(bks.indexOf(o.b)<0)bks.push(o.b)});bks.sort((a,b)=>(a===LY?0:1)-(b===LY?0:1));
 const tys=['c','y','t','x'].filter(t=>fb.some(o=>o.t===t));
 const bar=bks.length>1?'<p class="sbk">'+'<button type="button" data-b=""'+(S.b?'':' class="on"')+'>'+LB[7]+' '+out.length+'</button>'+bks.map(b=>'<button type="button" data-b="'+E(b)+'"'+(S.b===b?' class="on"':'')+'>'+E(b)+' '+out.filter(o=>o.b===b).length+'</button>').join('')+'</p>':'';
 const tbar=tys.length>1?'<p class="sbk sty">'+'<button type="button" data-t=""'+(S.t?'':' class="on"')+'>'+LB[7]+' '+fb.length+'</button>'+tys.map(t=>'<button type="button" data-t="'+t+'"'+(S.t===t?' class="on"':'')+'>'+E(UI.ty[t])+' '+fb.filter(o=>o.t===t).length+'</button>').join('')+'</p>':'';
 const tjh=r.tj.length?'<h3 class="stj">'+LB[8]+'：'+E(r.tl.join('；'))+'</h3><ol class="toc">'+r.tj.join('')+'</ol>':'';
 let h='<div id="szi"></div>';
 if(out.length){const lead=(S.b||S.t)?UI.cur.replace('A',f.length).replace('B',out.length):plural(SN,out.length).replace('N',out.length);
  h+='<p class="lead">'+(S.via?E(UI.via.replace('X',S.via))+'，':'')+lead+'</p>'+bar+tbar+'<ol class="toc sres">'+f.slice(0,S.n).map(o=>o.h).join('')+'</ol>'+(f.length>S.n?'<p class="smr"><button type="button" class="btn" data-more="1">'+E(UI.more)+'（'+(f.length-S.n)+'）</button></p>':'')+tjh}
 else if(r.tj.length)h+='<p class="lead">'+TJN.replace('N',r.tj.length)+'</p>'+tjh;
 else{const a=alt(S.k);h+=NONE+(a.length?'<p class="salt">'+E(UI.none)+'</p><ul class="salt">'+a.map(x=>'<li>'+x+'</li>').join('')+'</ul>':'')}
 R.innerHTML=h;setUrl();zi()}
function zi(){const k=S.k,kn=N(k);if(!ZI||Array.from(k).length!==1)return;fetch(ZI).then(r=>r.text()).then(h=>{const z=document.getElementById('szi');if(!z||S.k!==k)return;const d=new DOMParser().parseFromString(h,'text/html'),cs=[];d.querySelectorAll('main a[href*="/zi/"]').forEach(a=>{const b=a.querySelector('b');if(b&&N(b.textContent)===kn)cs.push('<a href="'+a.getAttribute('href')+'"><b>'+E(b.textContent)+'</b> '+E((a.querySelector('span')||{}).textContent||'')+' · '+E((a.querySelector('small')||{}).textContent||'')+' ›</a>')});if(cs.length)z.innerHTML='<p class="szi">'+cs.join('')+'</p>'}).catch(()=>{})}
async function load(){if(D)return true;try{D=await (await fetch('""" + P + r"""search.json')).json();D.forEach(d=>{d._y=N(d.y);d._t=N(d.t);d._x=N(d.x);d._b=BKN[(d.u.replace(/^\/(zh-hant|en|ja|ko|fr|es|de|vi|id|ru)\//,'/').split('/')[1])]||BK(d.c)||LY;d._n=NU(d.c.replace(/^[^\d]*第?/,''))});return true}catch(e){R.textContent='…';return false}}
function strip(k){let k2=k.trim().replace(/[？?。！!\s]+$/,'');for(let i=0;i<3;i++)k2=k2.replace(/(到底|究竟)?(是)?(什么|啥|甚么)意思(呢|啊|呀)?$|的意思$|是什么$|出自(哪里|哪儿|何处|哪|哪本书|哪一章)$|的出处$|出处$|怎么理解$|怎么读$|[？?]$/,'').trim();return k2}
async function go(keep){const k=q.value.trim();if(!k){R.innerHTML='';return}if(!await load())return;if(!keep){S.b='';S.t='';S.n=50}S.k=k;S.via='';S.r=find(k);if(!S.r.out.length&&!S.r.tj.length){const k2=strip(k);if(k2&&k2!==k){const r2=find(k2);if(r2.out.length||r2.tj.length){S.r=r2;S.via=k2}}}render()}
R.addEventListener('click',e=>{const b=e.target.closest('.sbk button');if(b){if('b' in b.dataset){S.b=b.dataset.b;S.t=''}else S.t=b.dataset.t;S.n=50;render();return}
 if(e.target.closest('[data-more]')){S.n+=50;render();return}
 const a=e.target.closest('ol a');if(a)try{sessionStorage.setItem('yk_sy',JSON.stringify({u:location.search,y:scrollY}))}catch(x){}});
(async()=>{const sp=new URLSearchParams(location.search),p=sp.get('q');if(!p)return;q.value=p;S.b=sp.get('b')||'';S.t=sp.get('t')||'';S.n=Math.max(50,+sp.get('n')||50);await go(true);
 try{const v=JSON.parse(sessionStorage.getItem('yk_sy')||'null');if(v&&v.u===location.search){if('scrollRestoration' in history)history.scrollRestoration='manual';scrollTo(0,v.y)}}catch(x){}})();"""


def youxi_more(L, P="/"):  # 12-10 顶栏“更多”里的小游戏入口；12-12 主人：两个合成一个“小游戏”类目，点进 /xiaoyouxi/ 再挑
    if not YOUXI.get("on") or not (YOUXI.get("更多入口") or {}).get(L.code): return ""
    return f'<a href="{P}xiaoyouxi/">{"小遊戲" if L.code == "zh-Hant" else "小游戏"}</a>'


# 12-12 主人：下载读本前留邮箱的框，填了就出下载按钮，不验真；邮箱经边缘 Worker /api/dy 存 R2 私有桶，只用于更新提醒。本机记过一次就不再问。
DY_GATE = """<div id="dyg" class="dyg" hidden><div class="dygb" role="dialog" aria-modal="true" aria-labelledby="dygh"><p id="dygh" class="dygh"></p><form><input type="email" required autocomplete="email" maxlength="120"><button type="submit" class="btn"></button></form><p class="dygd" hidden><a class="btn" download></a></p><p class="note dygn"></p><button type="button" class="dygx" aria-label="close">×</button></div></div>
<style>.dyg{position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:90;display:flex;align-items:center;justify-content:center;padding:16px}.dyg[hidden]{display:none}.dygb{position:relative;background:var(--bg,#fbf8f1);color:var(--fg,#222);border:1px solid var(--fg,#222);max-width:420px;width:100%;padding:22px 20px 16px}.dygh{font-size:1.1em;margin:0 0 .8em}.dyg form{display:flex;gap:8px;flex-wrap:wrap}.dyg input{flex:1 1 200px;min-width:0;font:inherit;padding:8px 10px;border:1px solid #999;background:#fff}.dygd{margin:.9em 0 0}.dygn{margin:.9em 0 0;font-size:13px}.dygx{position:absolute;top:4px;right:8px;background:none;border:0;font-size:22px;cursor:pointer;color:inherit}</style>
<script>(function(){var T={"zh-Hans":["留个邮箱，就能下载","显示下载","下载","邮箱只用来发读本更新和新书上线的提醒，信里都能退订，不给别人。"],"zh-Hant":["留個郵箱，就能下載","顯示下載","下載","郵箱只用來發讀本更新和新書上線的提醒，信裡都能退訂，不給別人。"],"ja":["メールアドレスを入れるとダウンロードできます","ダウンロードを表示","ダウンロード","更新と新刊のお知らせにだけ使います。いつでも配信停止でき、第三者には渡しません。"],"en":["Leave your email to download","Show download","Download","We only use it to tell you about updates and new books. Every email has an unsubscribe link; we never share it."]},t=T["__L__"]||T.en,G=document.getElementById("dyg");if(!G)return;var f=G.querySelector("form"),I=f.querySelector("input"),D=G.querySelector(".dygd"),A=D.querySelector("a"),cur="";G.querySelector(".dygh").textContent=t[0];f.querySelector("button").textContent=t[1];G.querySelector(".dygn").textContent=t[3];
function ok(){try{return localStorage.getItem("yk_dy")}catch(e){return 1}}function close(){G.hidden=true}
G.querySelector(".dygx").onclick=close;G.addEventListener("click",function(e){if(e.target===G)close()});document.addEventListener("keydown",function(e){if(e.key==="Escape")close()});
document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest('a[href*="/duben/"][href$=".pdf"]');if(!a||G.contains(a)||ok())return;e.preventDefault();cur=a.getAttribute("href");A.href=cur;A.setAttribute("download","");A.textContent=t[2]+" "+cur.split("/").pop();D.hidden=true;f.hidden=false;G.hidden=false;setTimeout(function(){I.focus()},30)});
f.addEventListener("submit",function(e){e.preventDefault();var v=I.value.trim();if(!/^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$/.test(v)){I.reportValidity&&I.reportValidity();return}try{fetch("/api/dy",{method:"POST",keepalive:true,headers:{"Content-Type":"application/json"},body:JSON.stringify({e:v,f:cur.split("/").pop(),l:"__L__"})}).catch(function(){})}catch(x){}try{localStorage.setItem("yk_dy",String(Date.now()))}catch(x){}f.hidden=true;D.hidden=false;A.focus()});
A.addEventListener("click",function(){setTimeout(close,300)})})();</script>"""


# 12-12 网站工具化：/gongju/ 工具总页（简繁；繁体由 writer 整页转）。每件一行：名称｜给它什么｜它给你什么｜例子
GONGJU = [
    ("原页逐字框", "《论语》一章", "底本原页上每个字一个框：点字出读音，朗读时一字一字走", "lunyu/xue-er/1.html", "学而第一章"),
    ("注家页码直达原页", "注家的一句原话", "这句话在底本第几卷第几叶，点开就是那一页原页", "lunyu/xue-er/1.html#zb-zhuxi", "1.1 引文核对"),
    ("读音表", "一章", "每个字的拼音；多音字取哪个音、依据哪家", "lunyu/xue-er/1.html#duyin", "1.1 读音"),
    ("星图", "《论语》一章", "它连着哪几章：本书互见、同问异答、人物、场合，以及别的书引到这一章", "lunyu/xingtu/", "《论语》星图"),
    ("同问异答与人物", "一个弟子或一个问题", "他跟孔子说过什么；同一个问题，孔子对不同的人怎么答", "lunyu/guanxi/", "同问异答与人物"),
    ("难字一字一页", "一个难字", "怎么读、在哪几章出现、原页上长什么样", "zi/", "难字表"),
    ("检索", "一句话、几个字、成语或章号", "出自哪本书哪一章；成语直接给出处那一章", "search.html?q=举一反三", "查“举一反三”"),
    ("开放数据", "不用给", "《论语》等各书逐章原文、白话、引文出处，JSON 与 CSV 按篇下载", "kaifang.html", "下载页"),
    ("连接器", "你用的智器", "在智器里直接查《论语》等经典的原文、白话、注家页码和原页（哪几部见接入页的表）", "jieru/", "接入智器"),
    ("Zenodo 与 Hugging Face", "要引用或批量用", "带 DOI 的全站存档与数据集，可写进论文参考文献", "https://doi.org/10.5281/zenodo.24580256", "Zenodo 存档"),
    ("场合用句", "一个场合：取名、开学、结婚、送别……", "合这个场合的《论语》句子，带出处和原页", "changhe/", "场合用句"),
    ("课本十二章带读", "给老师、家长、中文学校", "课本里的《论语》十二章：原文、读音、翻译、朱熹注与讨论题", "daidu/", "十二章带读"),
]
def gongju_page(L, P):
    # 12-14 全站审查第二批 D01：手机（≤700px）每个工具一块，名称、可点示例在前，“给它什么”“它给你什么”在下（CSS .mrec，td 带 data-h）
    rows = "".join(f'<tr><th scope="row">{n}</th><td data-h="给它什么">{a}</td><td data-h="它给你什么">{b}</td><td class="gjx"><a href="{h if h.startswith("http") else P + h}"{" rel=\'noopener\' target=\'_blank\'" if h.startswith("http") else ""}>{x} →</a></td></tr>' for n, a, b, h, x in GONGJU)
    return (f'<div class="chhead"><div class="wrap">{MT(L)}<h1><span class="no">给它一句话、一个字、一个人</span>工具</h1></div></div>'
            f'<main class="wrap prose"><p class="about-gj">给一句话，告诉你在哪本书哪一页；给一个字，告诉你怎么读、原页上长什么样；给《论语》里一个人，告诉你他跟孔子说过什么。</p>'
            f'<div class="tw"><table class="zitab gjtab mrec"><thead><tr><th>名称</th><th>给它什么</th><th>它给你什么</th><th>例子</th></tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="note">这些工具都不用注册。原页从哪里来、能怎么用，见<a href="{P}yuanye-chuchu.html">原页出处与许可</a>；文字许可见<a href="{P}kaifang.html">开放数据</a>。</p></main>')


# 12-12 网站工具化·日课与专题的“下一章”：记住从哪里进来的。从首页或年历页进今天这一课（年历一天两三章时），主按钮先走完本课、末章收尾并预告明天；从专题页进来就沿专题的章序走，留“回到专题”。普通进入照旧按书序。
RT_JS = (r'<script>(function(){var A=document.getElementById("nextread");if(!A)return;var C=A.getAttribute("data-c"),HT=location.pathname.indexOf("/zh-hant/")===0,pre=HT?"/zh-hant/":"/",SL=' + json.dumps({v[1]: k for k, v in PIAN.items()}) + r',PN=' + json.dumps({k: v[0] for k, v in PIAN.items()}, ensure_ascii=False) + r',SR={};for(var s in SL)SR[SL[s]]=s;'
         r'var CN=["","一","两","三","四","五","六"];function num(u){var m=(u||"").match(/\/lunyu\/([a-z-]+)\/(\d+)\.html/);return m&&SL[m[1]]?SL[m[1]]+"."+m[2]:""}function url(n){var p=n.split(".");return pre+"lunyu/"+SR[p[0]]+"/"+p[1]+".html"}'
         r'function el(t,c,h,x){var e=document.createElement(t);if(c)e.className=c;if(h)e.href=h;if(x)e.textContent=x;return e}function save(R){try{sessionStorage.setItem("yk_rt",JSON.stringify(R))}catch(e){}}'
         r'var ref="";try{var r=new URL(document.referrer);if(r.origin===location.origin)ref=r.pathname}catch(e){}'
         r'function draw(R){var i=R.cs.indexOf(C);if(i<0)return;var last=i===R.cs.length-1,box=el("div","rtbox"),nx=R.cs[i+1];A.parentNode.insertBefore(box,A);'
         r'if(R.k==="nl"){if(!last){A.href=url(nx);A.textContent="本课第 "+(i+1)+"/"+R.cs.length+" 章，接着读 "+nx+" ›";box.appendChild(el("p","rtnote",null,"第 "+R.n+" 课 · "+(i+1)+" / "+R.cs.length))}else if(R.ot){box.appendChild(el("p","rtdone",null,"第 "+R.n+" 课 · 本课读完"))}'
         r'else{box.appendChild(el("p","rtdone",null,"今日功课已完成"));var ln=el("p","rtlinks");if(R.tm){var tc=(R.tm[3]||R.tm[0]).split(" "),pn=PN[tc[0].split(".")[0]]||"";ln.appendChild(el("a","rttm",url(tc[0]),"明日读《"+pn+"》"+tc[0]+(tc.length>1?"—"+tc[tc.length-1]:"")+" ›"))}if(R.yd)ln.appendChild(el("a","rtyd",url(R.yd),"温习昨日 ›"));if(A.getAttribute("href"))ln.appendChild(el("a","rtfree",A.getAttribute("href"),"自由阅读 ›"));box.appendChild(ln);A.hidden=true}}'
         r'else if(R.k==="zt"){var bk=el("a","rtback",R.u,"回到专题“"+R.t+"”");if(!last){var o=A.cloneNode(true);o.removeAttribute("id");o.className="rtbook";o.textContent="按书序读 "+(num(A.getAttribute("href"))||"")+" ›";A.href=url(nx);A.textContent="沿专题读下一章："+nx+" ›";box.appendChild(el("p","rtnote",null,"来自专题“"+R.t+"” · "+(i+1)+" / "+R.cs.length));box.appendChild(bk);A.parentNode.insertBefore(o,A.nextSibling)}else{box.appendChild(el("p","rtdone",null,"专题“"+R.t+"”的章读完了。"));box.appendChild(bk)}}}'
         r'var R=null;try{R=JSON.parse(sessionStorage.getItem("yk_rt")||"null")}catch(e){}var NQ=new URLSearchParams(location.search).get("nl");'
         r'if(NQ){fetch("/data/nianli-"+(HT?"zh-Hant":"zh-Hans")+".json").then(function(r){return r.json()}).then(function(J){for(var k in J){var e=J[k];if(String(e[0])!==NQ)continue;var cs=(e[6]||e[1]).split(" ");if(cs.indexOf(C)<0)return;var t=new Date(Date.now()+288e5),td=(t.getUTCMonth()+1)+"-"+t.getUTCDate();R={k:"nl",n:e[0],cs:cs,ot:k!==td,tm:null,yd:null};save(R);draw(R);return}}).catch(function(){})}'
         r'else if(/\/zhuanti\/[^\/]+\.html$/.test(ref)){fetch(ref).then(function(r){return r.text()}).then(function(h){var d=new DOMParser().parseFromString(h,"text/html"),cs=[],seen={};d.querySelectorAll("main a[href]").forEach(function(a){var n=num(a.getAttribute("href"));if(n&&!seen[n]){seen[n]=1;cs.push(n)}});if(cs.indexOf(C)<0||cs.length<2)return;var h1=d.querySelector("h1"),t=h1?h1.cloneNode(true):null;if(t){var no=t.querySelector(".no");if(no)no.remove()}R={k:"zt",u:ref,t:(t?t.textContent:"专题").trim(),cs:cs};save(R);draw(R)}).catch(function(){})}'
         r'else if(!num(ref)){fetch("/data/nianli-"+(HT?"zh-Hant":"zh-Hans")+".json").then(function(r){return r.json()}).then(function(J){var t=new Date(Date.now()+288e5),k=(t.getUTCMonth()+1)+"-"+t.getUTCDate(),e=J[k];if(!e)return;var cs=(e[6]||e[1]).split(" ");if(cs.indexOf(C)<0)return;var ks=Object.keys(J),j=ks.indexOf(k),m=J[ks[(j+1)%ks.length]],y=J[ks[(j-1+ks.length)%ks.length]];R={k:"nl",n:e[0],cs:cs,tm:m?[m[1],m[3],m[0],m[6]||m[1]]:null,yd:y?(y[6]||y[1]).split(" ")[0]:null};save(R);draw(R)}).catch(function(){})}'
         r'else if(R&&R.cs.indexOf(C)>=0&&R.cs.indexOf(num(ref))>=0)draw(R)})()</script>')


def youxi_hub(L, P):  # 12-12 小游戏类目页：列出“更多入口”里的游戏（网址不加 zh-hant 前缀，游戏页只有一份）
    gs = (YOUXI.get("更多入口") or {}).get(L.code, [])
    desc = {"/jinyue/": (YOUXI.get("近悦远来") or {}).get("摘要", ""), "/youxi/": YOUXI.get("摘要", "")}
    li = "".join(f'<li><a href="{h}"><b>{esc(t)}</b></a><p>{esc(desc.get(h, ""))}</p></li>' for t, h in gs)
    return (f'<div class="chhead"><div class="wrap"><h1><span class="no">试玩版 · 这是游戏，不是史实</span>小游戏</h1></div></div>'
            f'<main class="wrap narrow"><ul class="yxhub">{li}</ul></main>')


def lyhj_ld(rows):  # 11-16 首页定位二.3：他书章页结构化数据写上互见的论语章，和页上“《论语》互见”一致
    seen = list(dict.fromkeys(r["c"] for r in rows if r["c"] != "book"))
    return [{"@type": "CreativeWork", "name": f"论语 {c}", "url": f"{DOMAIN}/lunyu/{PIAN[c.split('.')[0]][1]}/{c.split('.')[1]}.html", "isPartOf": {"@type": "Book", "name": "论语"}} for c in seen]

def lyhj_html(rows, P, book="szj"):
    """其他书章页上的“《论语》互见”一栏（11-14 主人定：每本书都做一次）。rows：[{zu, szj, c, kind, q, src, note}]"""
    if not rows: return ""
    def who(r):
        if r.get("who"): return r["who"]
        if r["kind"] == "出处": return "原句出自这一章"
        if r["kind"] == "相通": return "一孔录对读"
        ns = []
        for k, v in LYHJ_SRC:
            if k in r["src"] and v not in ns: ns.append(v)
        return ("、".join(ns) + "注里引了这一章") if ns else "注家引了这一章"
    def link(c): return f"{P}lunyu/" if c == "book" else f"{P}lunyu/{PIAN[c.split('.')[0]][1]}/{c.split('.')[1]}.html"
    lis = "".join(f'<li><em>{esc(r["kind"])}</em><a href="{link(r["c"])}" data-hj="{esc(str(r["c"]))}"><b>' + (f'《论语》全书' if r["c"] == "book" else f'论语 {r["c"]} {esc(r["q"])}') + f'</b></a>'
                  f'<p>{esc(r["note"])}<small>（{(esc(r["szj"][:6]) + "…… · ") if r.get("szj") else ""}{who(r)}）</small></p></li>' for r in rows)
    return f'<section class="lyhj" id="lyhj"><h2>《论语》互见</h2><ul>{lis}</ul><p class="note">{"出处＝《论语》里直接说到老子这句话" if book == "ddj" else ("出处＝孟子这句话出自《论语》" if book == "mz" else ("出处＝本章这句话与《论语》同文或出自《论语》" if book == "dxzy" else ("出处＝《论语》里直接引了这一卦的话" if book == "zy" else "出处＝《论语》里直接引了这一章的话" if book == "zyz" else "出处＝三字经原句出自这一章")))}；注家引＝旧注本里引了这一章；相通＝意思相通，一孔录对读。点进去是《论语》这一章的原文、原页和朱熹注。</p></section>'

# ---------- 11-19 《孟子》章页（主人：“章页版式仿照论语”）：先搭好、不对外（noindex、不进站点地图、站内不挂入口），标点重标、白话核定后再开 ----------
MZ_DIR = os.path.join(GAO_DIR, "_孟子")
MZ_CFG = os.path.join(HERE, "mengzi.json")  # {"open": false, "img": 原页图根地址}；open 为 true 才进站点地图、去 noindex
MZ_PAGES = os.path.join(HERE, "mz_pages.json")  # 原页图尺寸 {"p014": [w, h]}，出图时写
MZ_CN = "〇一二三四五六七八九十"
MZ_FL = ("en", "ja")
MZ_CODES = lambda: ["zh-Hans", "zh-Hant"] + ([x for x in MZ_FL] if MZ and MZ.get("tri") else [])  # 11-19 主人：论语以外的书外文只做英日
MZ_FU = {"en": {"book": "Mencius", "pt": {"梁惠王上": "King Hui of Liang I", "梁惠王下": "King Hui of Liang II", "公孫丑上": "Gongsun Chou I", "公孫丑下": "Gongsun Chou II", "滕文公上": "Duke Wen of Teng I", "滕文公下": "Duke Wen of Teng II", "離婁上": "Li Lou I", "離婁下": "Li Lou II", "萬章上": "Wan Zhang I", "萬章下": "Wan Zhang II", "告子上": "Gaozi I", "告子下": "Gaozi II", "盡心上": "Jin Xin I", "盡心下": "Jin Xin II"},
              "juan": "Scroll {n} · {m} chapters", "ch": "Mencius {c}", "lead": "The Mencius in seven books (fourteen scrolls), divided into {n} chapters as in Zhu Xi's Collected Commentaries on the Mencius. Each chapter gives the original text beside the page of the base edition (Sibu Beiyao), with Yikonglu's own English translation following Zhu Xi's reading. Tap a sentence to see it framed on the page.",
              "bt": "Mencius: original text with English translation | Yikonglu", "bd": "The Mencius chapter by chapter: the original Chinese beside the base-edition page, with Yikonglu's English translation following Zhu Xi.",
              "cap": "Original text from Zhu Xi's Collected Commentaries on the Mencius (Sibu Beiyao edition), base-edition page {p}. Tap a sentence to frame it on the page.", "tr": "Translated by Yikonglu, following Zhu Xi's reading.", "trh": "English translation", "no": "Mencius · {n} chapters"},
         "ja": {"book": "孟子", "pt": {"梁惠王上": "梁恵王上", "梁惠王下": "梁恵王下", "公孫丑上": "公孫丑上", "公孫丑下": "公孫丑下", "滕文公上": "滕文公上", "滕文公下": "滕文公下", "離婁上": "離婁上", "離婁下": "離婁下", "萬章上": "万章上", "萬章下": "万章下", "告子上": "告子上", "告子下": "告子下", "盡心上": "尽心上", "盡心下": "尽心下"},
              "juan": "巻{n}・{m} 章", "ch": "孟子 {c}", "lead": "『孟子』七篇十四巻を、朱熹『孟子集注』の分章に従い {n} 章に分けて掲載します。各章、原文と底本（四部備要本）の原頁を並べ、朱熹の読みに沿った一孔録の日本語訳を付けます。原文の一句をタップすると、原頁のその句が枠で示されます。",
              "bt": "『孟子』原文と日本語訳｜一孔録", "bd": "『孟子』を一章ずつ：原文と底本の原頁を並べ、朱熹の読みに沿った一孔録の日本語訳を付す。",
              "cap": "原文は四部備要本朱熹『孟子集注』に拠る。底本 {p} 頁。一句をタップすると原頁に枠が出ます。", "tr": "一孔録訳。朱熹の読みに従う。", "trh": "日本語訳", "no": "『孟子』・全 {n} 章"}}
MZ_SH = {"bk": "孟子", "tot": 260, "src": "朱熹《孟子集注》（《四部备要》本）", "src2": "朱熹《孟子集注》（《四部备要》本）", "pf": "mz."}
MZ_SLUG = {"梁惠王上": "liang-hui-wang-shang", "梁惠王下": "liang-hui-wang-xia", "公孫丑上": "gong-sun-chou-shang", "公孫丑下": "gong-sun-chou-xia", "滕文公上": "teng-wen-gong-shang", "滕文公下": "teng-wen-gong-xia",
           "離婁上": "li-lou-shang", "離婁下": "li-lou-xia", "萬章上": "wan-zhang-shang", "萬章下": "wan-zhang-xia", "告子上": "gao-zi-shang", "告子下": "gao-zi-xia", "盡心上": "jin-xin-shang", "盡心下": "jin-xin-xia"}
MZ_JUAN = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二", "十三", "十四"]
MZ_PROG = {"zh-Hans": "{n} 章 · 朱熹集注原页对读", "zh-Hant": "{n} 章 · 朱熹集注原頁對讀", "en": "{n} chapters · with English translation", "ja": "全 {n} 章・日本語訳つき"}
def load_mz():
    f = os.path.join(MZ_DIR, "_原文", "孟子原文-v1.json")
    if not os.path.exists(f): return None
    qw = json.load(open(f, encoding="utf-8"))
    bhf = sorted(glob.glob(os.path.join(MZ_DIR, "_白话", "白话-*.json")), key=lambda x: ("核定" in x, x))
    bh = {}
    for x in bhf: bh.update(json.load(open(x, encoding="utf-8")))
    zj = {os.path.basename(x)[:-5]: json.load(open(x, encoding="utf-8")) for x in glob.glob(os.path.join(MZ_DIR, "_逐句", "*.json")) if re.fullmatch(r"\d+\.\d+", os.path.basename(x)[:-5])}
    cfg = json.load(open(MZ_CFG, encoding="utf-8")) if os.path.exists(MZ_CFG) else {}
    yf = os.path.join(MZ_DIR, "异文.json")
    ptf = os.path.join(MZ_DIR, "_原文", "篇题注.json")
    jdd = {os.path.basename(x)[:-5]: json.load(open(x, encoding="utf-8")) for x in glob.glob(os.path.join(MZ_DIR, "_讲读", "*.json")) if re.fullmatch(r"\d+\.\d+", os.path.basename(x)[:-5])}
    hjf = os.path.join(MZ_DIR, "论语互见.json"); hj = json.load(open(hjf, encoding="utf-8")) if os.path.exists(hjf) else {}
    zyf = os.path.join(MZ_DIR, "争议.json")
    trf = os.path.join(MZ_DIR, "_外文", "mz-tri.json")
    jlf = os.path.join(MZ_DIR, "mz_julie.json")
    lgf = os.path.join(MZ_DIR, "_外文", "legge-en.json")
    jzf = os.path.join(MZ_DIR, "mz_julie-逐字.json")  # 11-19 逐字原页框（开卷飞字用）
    return {"jz": json.load(open(jzf, encoding="utf-8")) if os.path.exists(jzf) else {}, "legge": (json.load(open(lgf, encoding="utf-8")).get("chapters") or {}) if os.path.exists(lgf) else {}, "tri": json.load(open(trf, encoding="utf-8")) if os.path.exists(trf) else {}, "jl": json.load(open(jlf, encoding="utf-8")) if os.path.exists(jlf) else {}, "jd": jdd, "lyhj": hj.get("条", []) if isinstance(hj, dict) else hj, "zy": {k: v for k, v in json.load(open(zyf, encoding="utf-8")).items() if re.fullmatch(r"\d+\.\d+", k)} if os.path.exists(zyf) else {}, "pt": {k: v for k, v in json.load(open(ptf, encoding="utf-8")).items() if isinstance(v, list)} if os.path.exists(ptf) else {}, "yw": {k: v for k, v in json.load(open(yf, encoding="utf-8")).items() if re.fullmatch(r"\d+\.\d+", k)} if os.path.exists(yf) else {}, "qw": qw, "bh": bh, "zj": zj, "pm": json.load(open(os.path.join(MZ_DIR, "篇目.json"), encoding="utf-8")), "cfg": cfg,
            "pages": json.load(open(MZ_PAGES, encoding="utf-8")) if os.path.exists(MZ_PAGES) else {}}
MZ = load_mz()

def mz_jd_html(jd, T):
    """孟子章页讲读四块（11-19 向论语看齐）：朱注里的关键字、别本怎么写、诸家怎么说、一孔之见。数据 _孟子/_讲读/<章>.json，没有就不出。T：简繁转换。"""
    if not jd: return ""
    sec = lambda mark, h, inner: f'<section class="sec sec-{mark}"><h2><i>{mark}</i>{h}</h2>{inner}</section>'
    out = ""
    if jd.get("字眼"): out += sec("注", "朱注里的关键字", f"<p>{esc(T(jd['字眼']))}</p>")
    if jd.get("别本"):
        out += sec("本", "别本怎么写", '<p class="note">底本是朱熹《孟子集注》（《四部备要》本）；对照赵岐注《孟子注疏》等通行本。</p><table class="bbt"><tbody>'
                   + "".join(f'<tr><th>{esc(T(b["处"]))}</th><td>{esc(T(b["说"]))}{f"<br><b>意思：</b>{esc(T(b[chr(21464)]))}" if b.get("变") else ""}</td></tr>' for b in jd["别本"]) + "</tbody></table>")
    if jd.get("诸家"):
        zj = [x for x in re.split(r"(?<=。)(?=(?:旧题|东汉|西汉|北宋|南宋|宋代|元代|明代|清代|近人|民国)[^：。]{0,20}：)", jd["诸家"]) if x.strip()]
        out += sec("说", "诸家怎么说", "".join(f'<p class="zj1">{quotes(T(x))}</p>' for x in zj))
    if jd.get("一孔之见"):
        out += sec("读", "一孔之见", f"<p>{quotes(T(jd['一孔之见']))}</p>" + (f'<p class="zhaojin"><b>放到今天：</b>{quotes(T(jd["照今"]))}</p>' if jd.get("照今") else ""))
    out = re.sub(r"〔p0*(\d+)(?:—p0*(\d+))?〕", lambda m: f'<small class="pgref">（朱注原页 {m.group(1)}{"—" + m.group(2) if m.group(2) else ""}）</small>', out)
    return re.sub(r"〔注疏([^〕]*)〕", lambda m: f'<small class="pgref">（《孟子注疏》{m.group(1)}）</small>', out)

MZ_KJ_BAD = []
_MZT2S = __import__("fanjian").t2s
def mz_kj_tag(chars, sents):
    """11-19 孟子开卷飞字（向论语看齐）：逐字原页框 [字, 页, 列, x0, y0, x1, y1]（坐标即图床原页像素）→ 论语同格式 z=[页, x, y, w, h]。字序、字数对不上就不给。"""
    if not chars or not isinstance(chars, list): return ""
    zs = ZJ.CJK.findall("".join(sents))
    if len(chars) != len(zs) or any(ZJ._vn(_MZT2S(a[0])) != ZJ._vn(_MZT2S(b)) for a, b in zip(chars, zs)):
        MZ_KJ_BAD.append(sents and sents[0][:6]); return ""
    z = [[p, x0, y0, x1 - x0, y1 - y0] for ch, p, col, x0, y0, x1, y1 in chars]
    return f'<script type="application/json" class="zjkj">{json.dumps({"z": z}, ensure_ascii=False, separators=(",", ":"))}</script>'


_HOS = {}
def hant_only_simp(t):
    """11-22 护住的繁体引文里夹的纯简体字（Big5 里没有的，如“来”“将”“盖”）逐字转繁；凶、范、丑、干、云、后、里这类繁体本身也用的字不动。"""
    global _HOS
    if not _HOS: _HOS["cv"] = __import__("opencc").OpenCC("s2t").convert
    def one(c):
        if c not in _HOS:
            try: c.encode("big5"); _HOS[c] = c
            except UnicodeEncodeError:
                d = _HOS["cv"](c); _HOS[c] = d if len(d) == 1 else c
        return _HOS[c]
    return "".join(one(c) for c in t)

def build_mengzi(L, write, P, S_IDX=None):
    if not MZ or not (L.code.startswith("zh") or (L.code in MZ_FL and MZ["tri"])): return []
    if not L.code.startswith("zh"): return build_mengzi_fl(L, write, P)
    hant = L.code == "zh-Hant"; _t2s = __import__("fanjian").t2s
    _MZFIX = (("于牣鱼跃", "於牣鱼跃"), ("征招角招", "徵招角招"))  # 11-23 孟子读音修改单 M01、M14：叹词“於”、乐名“徵招”简体也保留原字形
    def _mzs(s_):
        s_ = _t2s(s_)
        for a_, b_ in _MZFIX: s_ = s_.replace(a_, b_)
        return s_
    Y = (lambda s_: f"{s_}" if s_ else s_) if hant else (lambda s_: _mzs(s_) if s_ else s_)
    qw, cfg, urls = MZ["qw"], MZ["cfg"], []
    # 11-22 繁体页转错字回正（主人 11-21 点卡）：讲读、争议、互见是简体撰写夹繁体引文，原先整栏 s2t 再整页 s2twp，引文被转两遍（“凶”成“兇”、“范”成“範”）；
    # 改为引文（“…”里带繁体的）护住原样，简体正文只经整页转换一次；逐句注本来就是繁体录文，整条护住。白话的转错用 MZ_HANT_POST 只在孟子页回正。
    ZY = (lambda t: re.sub(r"“([^”]+)”", lambda m: f"“\ue010{hant_only_simp(m.group(1))}\ue011”" if _t2s(m.group(1)) != m.group(1) else m.group(0), t) if t else t) if hant else _t2s
    PZ = (lambda s_: f"\ue010{hant_only_simp(s_)}\ue011" if s_ else s_) if hant else _t2s
    if hant:
        _wmz = write
        def write(rel, text): _wmz(rel, text.replace("</main>", MZ_HANT_MARK + "</main>", 1))
    else:  # 11-26 孟子修改单 v2 Z02、Z08、Z09、Z10、Z12、Z13：繁转简把底本字形转丢的，简体页回正（罃、乾、徵、旂、闢）；8.24 原文“衞”OpenCC 不转，补成“卫”
        _wmz = write
        def write(rel, text):
            for a_, b_ in (("魏侯䓨", "魏侯罃"), ("纯干", "纯乾"), ("宫、商、角、征、羽", "宫、商、角、徵、羽"), ("士以旗", "士以旂"), ("辟与辟同", "辟与闢同"), ("衞", "卫")): text = text.replace(a_, b_)
            _wmz(rel, text)
    is_open = bool(cfg.get("open")); img = cfg.get("img", "")
    NOIDX = "" if is_open else '<meta name="robots" content="noindex,follow">'
    key = lambda c: tuple(map(int, c.split(".")))
    cs = sorted(qw, key=key)
    pians = [(k, v) for k, v in MZ["pm"].items() if not k.startswith("_")]
    pian_of = {c: k for k, v in pians for c in cs if key(v["起"]) <= key(c) <= key(v["止"])}
    def ttl_of(c):
        t = re.split(r"[，。：；？！、“”‘’]", qw[c]["text"])
        t = [x for x in t if x]; s = t.pop(0) if t else qw[c]["text"][:8]
        while len(s) < 6 and t: s += t.pop(0)  # “王曰”这类太短，接下一小句
        return s[:12]
    rel_of = lambda c: f"mengzi/{c}.html"
    def sents_of(c):
        """句按朱注分段（_逐句）；跨页拆开、句末没标点又没注的半句并到下一句。"""
        rows = (MZ["zj"].get(c) or {}).get("句") or []
        out = []  # src＝这一句由 _逐句 的哪几行并成；_讲读“逐句注”的键是原行号，挂注时按它换算（12-26 总库查出 105 章挂错）
        for i, r in enumerate(rows, 1):
            if out and not out[-1]["zhu"] and not re.search(r"[。！？”’：；]$", out[-1]["yw"]):
                out[-1] = {"yw": out[-1]["yw"] + r["yw"], "zhu": list(r.get("zhu") or []), "src": out[-1]["src"] + [i]}
            else: out.append({"yw": r["yw"], "zhu": list(r.get("zhu") or []), "src": [i]})
        if "".join(x["yw"] for x in out) != qw[c]["text"]: return [{"yw": qw[c]["text"], "zhu": [], "src": list(range(1, len(rows) + 1))}]
        return out
    def side(c0):
        p0 = pian_of[c0]
        return "".join(f'<li class="{"cur" if c == c0 else ""} wj" data-c="mz.{c}"><a href="{P}{rel_of(c)}"><em>{c}</em>{esc(Y(ttl_of(c)))}</a></li>' for c in cs if pian_of[c] == p0)
    # 书页
    def pt_html(k):  # 朱注篇题下小字题注（篇題注.json：[文字, 底本页]）
        t = MZ["pt"].get(k)
        if not t: return ""
        x = t[1] if len(t) > 1 else None
        pg = f'（朱注篇题注，<a href="{img}p{x:03d}.jpg" target="_blank">底本原页 {x}</a>）' if x and img else "（朱注篇题注）"
        return f'<p class="note">{esc(Y(t[0]))}{pg}</p>'
    def mz_page(sl, nm, body):
        write(f"mengzi/{sl}/index.html", page(L, f"《孟子》{Y(nm)}｜原文、朱注与白话｜一孔录", f"《孟子》{Y(nm)}逐章原文、底本原页、朱注与白话。", f"mengzi/{sl}/", body, None, "pg-book", head_extra=NOIDX, codes=MZ_CODES()))
        if is_open: urls.append(f"{DOMAIN}/{L.prefix}mengzi/{sl}/")
    groups = pian_layer(L, P, write, urls, "mengzi", "孟子", [(MZ_SLUG[k], Y(k), f"卷{MZ_JUAN[i]} · {v['章数']} 章", '<ol class="toc">' + "".join(
        f'<li class="wj" data-c="mz.{c}"><a href="{P}{rel_of(c)}"><em>{c}</em><b>{esc(Y(ttl_of(c)))}</b><span><span lang="zh-Hans">{esc(Y(qw[c]["text"][:40]) + ("……" if len(qw[c]["text"]) > 40 else ""))}</span></span></a></li>'
        for c in cs if pian_of[c] == k) + "</ol>", pt_html(k)) for i, (k, v) in enumerate(pians)], f"{P}{rel_of(cs[0])}", mz_page, mcv(P, "", True, "mengzi", "孟子"))
    body = f"""<div class="chhead bk"><div class="wrap">{mcv(P, "", True, "mengzi", "孟子")}<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a></p>
<h1><span class="no">《孟子》 · 朱熹《孟子集注》分章 {len(cs)} 章</span>孟子</h1></div></div>
<main class="wrap narrow"><p class="lead">《孟子》七篇十四卷，按朱熹《孟子集注》分 {len(cs)} 章。逐章原文、底本原页、朱注与白话，注家分歧处列出争议读法。</p>{groups}</main>"""
    write("mengzi/index.html", page(L, "《孟子》原文、朱注与白话｜一孔录", f"《孟子》按朱熹《孟子集注》分 {len(cs)} 章，逐章原文、底本原页、朱注与白话。", "mengzi/", body, None, "pg-book", head_extra=NOIDX, codes=MZ_CODES()))
    if is_open: urls.append(f"{DOMAIN}/{L.prefix}mengzi/")
    for k, c in enumerate(cs):
        q = qw[c]; text = q["text"]; pt = pian_of[c]; url = f"{DOMAIN}/{L.prefix}{rel_of(c)}"
        ss = sents_of(c); sents = [x["yw"] for x in ss]
        pgs = [int(x) for x in (q.get("pages") or [])]
        jl = MZ["jl"].get(c) if len(MZ["jl"].get(c) or []) == len(sents) else []  # 11-19 点句红框（量列对字，_孟子/mz_julie.json）
        if MZ["jl"].get(c) and not jl: print(f"  孟子红框句数不符 {c}：网站 {len(sents)} 句，框 {len(MZ['jl'][c])} 组")
        hlr = lambda pp: "".join(f'<rect class="hl" data-s="{i}" x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="6"/>' for i, bx in enumerate(jl, 1) for (p_, x0, y0, x1, y1) in bx if p_ == pp)
        pane = "".join(f'<a class="yyp" href="{img}p{x:03d}.jpg" target="_blank" data-p="p{x:03d}"><svg viewBox="0 0 {MZ["pages"][f"p{x:03d}"][0]} {MZ["pages"][f"p{x:03d}"][1]}" role="img" aria-label="原页 {x}"><image href="{img}p{x:03d}.jpg" width="{MZ["pages"][f"p{x:03d}"][0]}" height="{MZ["pages"][f"p{x:03d}"][1]}"/>{hlr(f"p{x:03d}")}</svg><span>原页 {x}</span></a>'
                       for x in pgs if img and f"p{x:03d}" in MZ["pages"])
        jd = MZ["jd"].get(c) or {}; jz = jd.get("逐句注") or {}
        jzs = [[y for i in x["src"] for y in (jz.get(str(i)) or [])] for x in ss]
        if sum(map(len, jzs)) != sum(map(len, jz.values())): raise SystemExit(f"孟子 {c} 逐句注有挂不上的句号，查 _讲读/{c}.json")
        rows = [{"zhu": ([[PZ(t_), ZY(s_)] for t_, s_ in jj_] if jj_ else [[Y(z[0]), z[1]] for z in x["zhu"]]), "hj": []} for jj_, x in zip(jzs, ss)]
        _bhs = bh_of((MZ["zj"].get(c) or {}).get("句") or [], sents, (MZ["bh"].get(c) or {}).get("text", ""))
        for _r, _b in zip(rows, _bhs):
            if _b: _r["bh"] = _b
        _jd = mz_jd_html(jd, ZY); _du, _jdr = du_up(_jd, "这一章讲什么") if _jd else ("", "")
        zy_ = ZJ.zhuyin_book("孟子", c, sents)
        _p, _n = (int(v) for v in c.split(".")); bk_share_x("mz." + c, k + 1, _p, _n)
        TRI_TXT["mz." + c] = {"h": f"《孟子·{_t2s(pt)}》{c} · Mencius {c} · 孟子 {c}", "y": Y(text), "en": (MZ["tri"].get(c) or {}).get("en", ""), "ja": (MZ["tri"].get(c) or {}).get("ja", "")}  # 11-19 多语卡接英日
        cite_src = f"孟子 {c} · 一孔录"
        bq = f'<blockquote lang="{"zh-Hant" if hant else "zh-Hans"}" data-src="{esc(cite_src)}" data-url="{url}" data-short="" data-sep="，" data-reads="[]" data-rl="" data-hj="{{}}">'
        ju_html = "".join(f'<span class="ju" id="s{j}" data-n="{j}" tabindex="0">{esc(Y(x))}</span>' + (f'<span class="yi" hidden>{esc(_bhs[j-1])}</span>' if _bhs[j-1] else "") for j, x in enumerate(sents, 1))
        cap = f'原文据朱熹《孟子集注》（《四部备要》本）' + (f'，底本第 {"、".join(str(x) for x in pgs)} 页' if pgs else "") + "。点一句，原页上框出这一句，下面看朱注。"
        fig = (f'<figure class="yuanwen dz{"" if pane else " nopane"}"><div class="dztools"><span class="prog">{esc(Y(pt))} · 第 {c} 章</span>{YIBTN if any(_bhs) else ""}{langdu_btn(L.code, c, "mengzi")}</div>'
               f'<div class="dzgrid"><div>{bq}{ju_html}</blockquote><figcaption>{esc(cap)}</figcaption></div>' + (f'<div class="yypane">{pane}</div>' if pane else "") + '</div>'
               f'<script type="application/json" class="zjdata">{json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")}</script>{zy_tag(zy_)}{mz_kj_tag(MZ["jz"].get(c), sents) if pane else ""}</figure>')
        b = (MZ["bh"].get(c) or {}).get("text", "")
        bh_html = (f'<section class="sec sec-白"><h2><i>白</i>{L.t("baihua")}：“{esc(re.sub(r"[“”‘’「」『』]", "", Y(seo_q(text))))}”是什么意思</h2><p lang="zh-Hans">{esc(b)}</p><p class="note">按朱熹《孟子集注》的读法直译；注家有分歧的地方，见下面的争议读法。</p></section>') if b else ""
        zhu_all = "".join(f'<p><span lang="zh-Hant">{esc(Y(z[0]))}</span> <small>（{esc(z[1])}）</small></p>' for x in ss for z in x["zhu"])
        zhu_html = f'<section class="sec sec-注"><h2><i>注</i>朱熹集注（全章）</h2>{zhu_all}<p class="note">注文照底本录出，未加标点；有疑处请对照原页。</p></section>' if zhu_all else ""
        deep = ((ZJ.zy_section(c, [Y(x) for x in sents], zy_, rows, esc, ZY_NOTE + ((__import__("opencc").OpenCC("s2twp").convert(MZ_JIUDU.get(c, "")).replace("註", "注")) if hant else Y(MZ_JIUDU.get(c, "")))) if zy_ else "") + (_jdr if jd else zhu_html))
        prev_c = cs[k-1] if k > 0 else None; next_c = cs[k+1] if k+1 < len(cs) else None
        pn = "".join(f'<a class="pncard {cl}" href="{P}{rel_of(cc)}"><small>{L.t(lb)}</small><b>{cc}　{esc(Y(ttl_of(cc)))}</b></a>' if cc else "<span></span>" for cc, lb, cl in ((prev_c, "prev", "prev"), (next_c, "next", "next")))
        body = f"""<div class="chhead bk"><div class="wrap">{mcv(P, "", False, "mengzi", "孟子")}
<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}mengzi/">孟子</a> › <a href="{P}mengzi/{MZ_SLUG.get(pt, "")}/">{esc(Y(pt))}</a></p>
<h1><span class="no">孟子 {c} · {esc(Y(pt))} · <em class="wjtag">{L.t("wj_tag")}</em></span>{esc(Y(ttl_of(c)))}</h1>
</div></div>
<main class="wrap chapter">
<article>

{fig}
{bh_html}
{_du}
<section class="video soon"><h2><i>看</i>{L.t("video")}</h2><p class="vlinks">{L.t("wj_vid")}<a href="https://www.youtube.com/@yikonglu" target="_blank" rel="noopener">YouTube</a><a href="https://space.bilibili.com/18385461" target="_blank" rel="noopener">哔哩哔哩</a></p></section>
<div class="chacts">{done_html(L, "mz." + c)}{share_html(L, "mz." + c, url, f"孟子 {c}", Y(ttl_of(c)), Y(text), "", "", MZ_SH)}</div>
{"" if (jd or not MZ["yw"].get(c)) else '<section class="sec"><h2><i>异</i>异文</h2>' + "".join(f"<p>{esc(Y(x))}</p>" for x in MZ["yw"][c]) + "</section>"}
{"" if not MZ["zy"].get(c) else '<section class="sec mzzy"><h2><i>议</i>争议读法</h2>' + "".join(f'<h3>{esc(ZY(z["t"]))}</h3><ul>' + "".join(f'<li><b>{esc(ZY(x["k"]))} · {esc(ZY(x["who"]))}</b> {esc(ZY(x["t"]))}</li>' for x in z["r"]) + "</ul>" + (f'<p>{esc(ZY("分别：" + z["fb"]))}</p>' if z.get("fb") else "") + f'<p class="note">{esc(ZY(z["v"]))}</p>' for z in MZ["zy"][c]) + '<p class="note">甲乙丙只是排列次序。赵注据《孟子注疏》，朱注据朱熹《孟子集注》（《四部备要》本）。</p></section>'}
{"" if not next_c else f'<a class="nextread" href="{P}{rel_of(next_c)}">接着读下一章：{next_c}　{esc(Y(ttl_of(next_c)))} ›</a>'}
{lyhj_html([dict(r, note=ZY(r.get("note", "")), q=ZY(r.get("q", ""))) for r in MZ["lyhj"] if str(r.get("zhang")) == c], P, "mz")}
{f'<div class="deep"><div class="deephead"><h2>{L.t("ch_deep")}</h2><button type="button" class="foldall" data-o="{L.t("ch_open_all")}" data-c="{L.t("ch_close_all")}">{L.t("ch_open_all")}</button></div><p class="note">{L.t("ch_deep_note")}</p>' + fold(deep) + "</div>" if deep else ""}
<section class="citeit"><p class="mailp">{L.t("report")} {MAIL}</p></section>
<nav class="pn">{pn}</nav>
</article>
<aside><h3>{esc(Y(pt))}</h3><ol>{side(c)}</ol></aside>
</main><i id="rc" data-c="mz.{c}" hidden></i>"""
        js = SHARE_JS + FOLD_JS + ZJ.ZJ_JS.replace("@IMG@", "做成分享图").replace("@TABS@", json.dumps([["bh", "白话"], ["zhu", "朱注"]], ensure_ascii=False)).replace("@NONE@", "这一句下面朱熹没有出注。").replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + (ZJ.KJ_JS if (zy_ or 'class="zjkj"' in fig) else "")
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": f"孟子 {c} {Y(ttl_of(c))}", "inLanguage": L.hreflang, "url": url, "author": {"@type": "Organization", "name": "一孔录", "url": DOMAIN}, "about": {"@type": "Book", "name": "孟子"}}
        write(rel_of(c), page(L, f"{Y(seo_head(text))}｜原文与朱注｜孟子 {c}｜一孔录", f"{Y(text[:70])}……《孟子》{c} 原文、朱熹集注与白话。", rel_of(c), body + js, ld, "pg-chapter pg-wj", og_img=OG.make3("mz." + c, f"《孟子·{_t2s(pt)}》{c} · Mencius {c} · 孟子 {c}", _t2s(text), (MZ["tri"].get(c) or {}).get("en", ""), (MZ["tri"].get(c) or {}).get("ja", ""), "逐字读经典原文"), head_extra=NOIDX, codes=MZ_CODES()))
        if is_open: urls.append(url)
        if is_open and S_IDX is not None: S_IDX.append({"c": f"孟子 {c}", "t": Y(ttl_of(c)), "u": P + rel_of(c), "y": Y(text), "x": b})
    return urls


# ---------- 11-23 《大学》《中庸》（朱子章句本）章页（主人 11-23 点卡“做《大学》《中庸》补齐四书”“选A，单列”）：照孟子章页接法，只出简繁；tools/dxzy.json open 才对外 ----------
DXZY_CFG = json.load(open(os.path.join(HERE, "dxzy.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "dxzy.json")) else {}
DXZY_PAGES = json.load(open(os.path.join(HERE, "dxzy_pages.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "dxzy_pages.json")) else {}
# 篇（主人 11-23 点卡“大学分经传，中庸分朱子四段”）：(slug, 篇名, 起, 止, 小字, 篇前引朱子章末语 [(章, 第几条)])
DXZY_META = {
 "daxue": {"zh": "大学", "dir": "_大学", "yw": "大学原文-v1.json", "bh": "白话-大学-v1.json", "jl": "dx_julie", "pf": "dx.", "src": "朱熹《大学章句》", "liji": "第四十二篇", "pn": 1,
           "pians": [("jing", "经", 1, 1, "经一章 · 孔子之言，曾子述之", [("1", 0), ("1", 1)]), ("zhuan", "传", 2, 11, "曾子之意，门人记之", [("1", 2), ("11", 2)])],
           "lead": "《大学》原是《礼记》第四十二篇。朱熹依程子之说改定次序，分为经一章、传十章，又补写了传的第五章（格物致知），这就是《四书章句集注》里的《大学章句》。逐章给原文、底本原页、朱注与白话；点一句，原页上框出这一句。"},
 "zhongyong": {"zh": "中庸", "dir": "_中庸", "yw": "中庸原文-v1.json", "bh": "白话-中庸-v1.json", "jl": "zy_julie", "pf": "zhy.", "src": "朱熹《中庸章句》", "liji": "第三十一篇", "pn": 2,
           "pians": [("di-1", "第一章", 1, 1, "首章 · 一篇之体要", [("1", 0)]), ("di-2-11", "第二至十一章", 2, 11, "子思引夫子之言，以终首章之义", [("11", 1)]),
                     ("di-12-20", "第十二至二十章", 12, 20, "申明首章道不可离之意", [("12", 0), ("20", 1)]), ("di-21-33", "第二十一至三十三章", 21, 33, "子思之言，推明天道、人道", [("21", 0), ("33", 0)])],
           "lead": "《中庸》原是《礼记》第三十一篇。朱熹《中庸章句》分为三十三章，每章末尾用“右第某章”说明这一章在全篇里的位置；本站照朱子章末语分四段读。逐章给原文、底本原页、朱注与白话；点一句，原页上框出这一句。"},
}
DXZY_PROG = {"zh-Hans": "{n} 章 · 朱子章句原页对读", "zh-Hant": "{n} 章 · 朱子章句原頁對讀", "en": "{n} chapters · Zhu Xi's edition, in Chinese", "ja": "全 {n} 章・朱子章句本（中国語）"}
def load_dxzy(slug):
    m = DXZY_META[slug]; d = os.path.join(GAO_DIR, m["dir"])
    f = os.path.join(d, "_原文", m["yw"])
    if not os.path.exists(f): return None
    J = lambda p: json.load(open(os.path.join(d, p), encoding="utf-8")) if os.path.exists(os.path.join(d, p)) else {}
    qw = J(os.path.join("_原文", m["yw"]))
    zj = {os.path.basename(x)[:-5]: json.load(open(x, encoding="utf-8")) for x in glob.glob(os.path.join(d, "_逐句", "*.json")) if os.path.basename(x)[:-5].isdigit()}
    hj = J("论语互见-v0.json")
    return {"qw": {k: v for k, v in qw.items() if k.isdigit()}, "xu": qw.get("序"), "ptz": qw.get("篇題注"), "tc": qw.get("程子題辭"), "zj": zj, "bh": J(os.path.join("_白话", m["bh"])),
            "jl": J(m["jl"] + ".json"), "jz": J(m["jl"] + "-逐字.json"), "fu": J(m["jl"] + "-附.json"), "lyhj": hj.get("条", []) if isinstance(hj, dict) else []}
DXZY = {sl: load_dxzy(sl) for sl in DXZY_META} if DXZY_CFG else {}
DXZY_LIVE = {sl for sl, v in DXZY.items() if v and DXZY_CFG.get("open")}
ZD_LIVE = {v.get("架", v["slug"]) for v in (json.load(open(os.path.join(HERE, "zhangdan.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "zhangdan.json")) else {}).values() if v.get("open")}  # 12-03 通用章单登记的书（孙子兵法起）：open 为 true 才在书架、首页亮
ZD_URL = {v.get("架", v["slug"]): v["slug"] for v in (json.load(open(os.path.join(HERE, "zhangdan.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "zhangdan.json")) else {}).values()}  # 12-04 通鉴：书架键 zizhi，网址 /tongjian/（主人定永不改）
ZD_CARD = {}  # 12-04 书架、首页卡片：通用章单的书按自己的段数和 zhangdan.json 的 prog 出，不套论语
for _zn, _zc in (json.load(open(os.path.join(HERE, "zhangdan.json"), encoding="utf-8")).items() if ZD_LIVE else []):
    if _zc.get("架", _zc.get("slug")) in ZD_LIVE and (_zb := __import__("zhangdan").load(_zn, _zc)): ZD_CARD[_zc.get("架", _zc["slug"])] = (sum(len(_p["段"]) for _p in _zb["pian"]), _zc.get("prog", {}))

DXZY_FJ_JS = """<script>(function(){var F=document.querySelector('figure.yuanwen');document.querySelectorAll('.fju').forEach(function(s){s.addEventListener('click',function(){if(!F)return;var n=s.getAttribute('data-s');
document.querySelectorAll('.fju').forEach(function(x){x.classList.toggle('on',x===s)});F.querySelectorAll('.yyp .hl').forEach(function(r){r.classList.toggle('on',r.dataset.s==n)});
var r=F.querySelector('.yyp .hl[data-s="'+n+'"]');if(r){var a=r.closest('.yyp');if(a)a.scrollIntoView({block:'nearest',inline:'center',behavior:'smooth'});F.scrollIntoView({block:'start',behavior:'smooth'})}})})})();</script>
<style>.fju{cursor:pointer;border-radius:3px;text-decoration:underline dotted rgba(178,34,34,.45);text-underline-offset:4px}.fju:hover,.fju.on{background:rgba(178,34,34,.10)}.dxzm p{margin:.4em 0}</style>"""

def build_dxzy(L, write, P, S_IDX, slug):
    B = DXZY.get(slug); M = DXZY_META[slug]
    if not B or not L.code.startswith("zh"): return []
    hant = L.code == "zh-Hant"; _t2s = __import__("fanjian").t2s
    Y = (lambda s_: f"\ue010{s_}\ue011" if s_ else s_) if hant else _t2s
    ZY = (lambda t: re.sub(r"“([^”]+)”", lambda m: f"“{hant_only_simp(m.group(1))}”" if _t2s(m.group(1)) != m.group(1) else m.group(0), t) if t else t) if hant else _t2s
    PZ = (lambda s_: f"{hant_only_simp(s_)}" if s_ else s_) if hant else _t2s
    if hant:
        _wmz = write
        def write(rel, text): _wmz(rel, text.replace("</main>", MZ_HANT_MARK + "</main>", 1))
    bk, pf = M["zh"], M["pf"]; qw, urls = B["qw"], []
    is_open = bool(DXZY_CFG.get("open")); img = DXZY_CFG.get("img", "")
    NOIDX = "" if is_open else '<meta name="robots" content="noindex,follow">'
    CODES = ["zh-Hans", "zh-Hant"]
    cs = sorted(qw, key=int)
    pian_of = {c: p for p in M["pians"] for c in cs if p[2] <= int(c) <= p[3]}
    SH = {"bk": bk, "tot": len(cs), "src": f"{M['src']}四部备要本", "src2": f"{M['src']}（《四部备要》本）", "pf": pf}
    rel_of = lambda c: f"{slug}/{c}.html"
    zm_name = lambda c: Y(qw[c].get("章名", "")).replace("　", " · ")
    def ttl_of(c):
        t = [x for x in re.split(r"[，。：；？！、“”‘’]", qw[c]["text"]) if x]; s = t.pop(0) if t else qw[c]["text"][:8]
        while len(s) < 6 and t: s += t.pop(0)
        return s[:12]
    def sents_of(c):
        rows = (B["zj"].get(c) or {}).get("句") or []
        out = []
        for r in rows:
            if out and not out[-1]["zhu"] and not re.search(r"[。！？”’：；]$", out[-1]["yw"]):
                out[-1] = {"yw": out[-1]["yw"] + r["yw"], "zhu": list(r.get("zhu") or [])}
            else: out.append({"yw": r["yw"], "zhu": list(r.get("zhu") or [])})
        if "".join(x["yw"] for x in out) != qw[c]["text"]: return [{"yw": qw[c]["text"], "zhu": []}]
        return out
    def pgl(x): return f'<a href="{img}p{x:03d}.jpg" target="_blank" rel="noopener">底本原页 {x}</a>' if img else f"底本第 {x} 页"
    def pgn(s_): return int(re.sub(r"\D", "", str(s_)) or 0)
    def zmrows(c): return (B["zj"].get(c) or {}).get("章末") or []
    def pian_note(p):
        out = ""
        for c, i in p[5]:
            r = zmrows(c)
            if i < len(r): out += f'<p class="note">朱子{"章末语" if r[i][0] == "章末" else "章末小注"}（第 {c} 章后）：{esc(PZ(r[i][1]))}（{pgl(pgn(r[i][2]))}）</p>'
        return out
    def side(c0):
        return "".join(f'<li class="{"cur" if c == c0 else ""} wj" data-c="{pf}{c}"><a href="{P}{rel_of(c)}"><em>{c}</em>{esc(Y(ttl_of(c)))}</a></li>' for c in cs if pian_of[c] == pian_of[c0])
    cover = mcv(P, "", True, slug, bk); cover_s = mcv(P, "", False, slug, bk)
    def bk_page(sl, nm, body):
        write(f"{slug}/{sl}/index.html", page(L, f"《{Y(bk)}》{Y(nm)}｜原文、朱注与白话｜一孔录", f"《{Y(bk)}》{Y(nm)}逐章原文、底本原页、朱注与白话。", f"{slug}/{sl}/", body, None, "pg-book", head_extra=NOIDX, codes=CODES))
        if is_open: urls.append(f"{DOMAIN}/{L.prefix}{slug}/{sl}/")
    items = [(p[0], p[1], f"{p[4]} · {sum(1 for c in cs if pian_of[c] == p)} 章" if p[2] != p[3] else p[4], '<ol class="toc">' + "".join(
        f'<li class="wj" data-c="{pf}{c}"><a href="{P}{rel_of(c)}"><em>{c}</em><b>{esc(zm_name(c) if slug == "daxue" else Y(ttl_of(c)))}</b><span><span lang="zh-Hans">{esc(Y(qw[c]["text"][:40]) + ("……" if len(qw[c]["text"]) > 40 else ""))}</span></span></a></li>'
        for c in cs if pian_of[c] == p) + "</ol>", pian_note(p)) for p in M["pians"]]
    groups = pian_layer(L, P, write, urls, slug, bk, items, f"{P}{rel_of(cs[0])}", bk_page, cover)
    # 书页：篇题注、程子题辞、章句序入口、篇卡、与《礼记》原篇互跳
    top = ""
    if B.get("ptz"): top += f'<p class="note">篇题“{bk}”下朱注：{esc(PZ(B["ptz"]["text"]))}（{pgl(B["ptz"]["pages"][0])}）</p>'
    if B.get("tc"): top += f'<div class="dxtc" style="border-left:3px solid var(--line);padding:.2em 0 .2em 1em;margin:1em 0"><p>{esc(PZ(B["tc"]["text"]))}</p><p class="note">程子题辞，见{pgl(B["tc"]["pages"][0])}</p></div>'
    xu_t = Y(B["xu"]["題"]) if B.get("xu") else ""
    if B.get("xu"): top += f'<p class="pgo"><a href="{P}{slug}/xu.html">读朱熹《{esc(xu_t)}》 ›</a></p>'
    liji = (f'<p class="note dxliji">《{bk}》原是《礼记》{M["liji"]}；这里是朱熹的章句本（《四书章句集注》）。'
            + ("朱子改定了次序、分了经传，与《礼记》郑玄注本的原篇不同。" if slug == "daxue" else "朱子分章，经文与《礼记》原篇相同。")
            + f'《礼记》全书在<a href="{P}shumu/#liji">书架“儒家”一格</a>，还在筹备。</p>')
    body = f"""<div class="chhead bk"><div class="wrap">{cover}<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a></p>
<h1><span class="no">《{bk}》 · {M["src"]}分章 {len(cs)} 章</span>{bk}</h1></div></div>
<main class="wrap narrow"><p class="lead">{M["lead"]}</p>{top}{groups}{liji}</main>"""
    write(f"{slug}/index.html", page(L, f"《{bk}》原文、朱注与白话｜朱熹章句本｜一孔录", f"《{bk}》按{M['src']}分 {len(cs)} 章，逐章原文、底本原页、朱注与白话。", f"{slug}/", body, None, "pg-book", head_extra=NOIDX, codes=CODES))
    if is_open: urls.append(f"{DOMAIN}/{L.prefix}{slug}/")
    # 章句序
    if B.get("xu"):
        x = B["xu"]; xs = [s_ for s_ in re.split(r"(?<=[。！？])", x["text"]) if s_]; paras, cur = [], ""
        for s_ in xs:
            cur += s_
            if len(cur) >= 160: paras.append(cur); cur = ""
        if cur: paras.append(cur)
        xp = x.get("pages") or []; xp = json.loads(xp) if isinstance(xp, str) else xp
        body = f"""<div class="chhead bk"><div class="wrap">{cover_s}<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}{slug}/">{bk}</a></p>
<h1><span class="no">朱熹 · {esc(xu_t)}</span>{esc(xu_t)}</h1></div></div>
<main class="wrap narrow">{"".join(f'<p lang="zh-Hant">{esc(PZ(p_))}</p>' for p_ in paras)}<p class="note" style="text-align:right">{esc(PZ(x.get("落款", "")))}</p>
<p class="note">原文据{M["src"]}（《四部备要》本），见{"、".join(pgl(int(n)) for n in xp)}。</p><p class="pgo"><a class="go" href="{P}{rel_of(cs[0])}">读正文第一章 ›</a></p></main>"""
        write(f"{slug}/xu.html", page(L, f"朱熹《{xu_t}》原文｜一孔录", f"朱熹《{xu_t}》全文，对得上《四部备要》本原页。", f"{slug}/xu.html", body, None, "pg-book", head_extra=NOIDX, codes=CODES))
        if is_open: urls.append(f"{DOMAIN}/{L.prefix}{slug}/xu.html")
    fu_zm, fu_bz = B["fu"].get("章末") or {}, B["fu"].get("补传") or {}
    for k, c in enumerate(cs):
        q = qw[c]; text = q["text"]; p = pian_of[c]; url = f"{DOMAIN}/{L.prefix}{rel_of(c)}"; key = pf + c
        ss = sents_of(c); sents = [x["yw"] for x in ss]
        pgs = q.get("pages") or []; pgs = [int(x) for x in (json.loads(pgs) if isinstance(pgs, str) else pgs)]
        jl = B["jl"].get(c) if len(B["jl"].get(c) or []) == len(sents) else []
        if B["jl"].get(c) and not jl: print(f"  {bk}红框句数不符 {c}：网站 {len(sents)} 句，框 {len(B['jl'][c])} 组")
        extra = [("m%d" % i, s_) for i, s_ in enumerate(fu_zm.get(c) or [], 1)] + [("b%d" % i, s_) for i, s_ in enumerate(fu_bz.get(c) or [], 1)]
        def hlr(pp):
            r = "".join(f'<rect class="hl" data-s="{i}" x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="6"/>' for i, bx in enumerate(jl, 1) for (p_, x0, y0, x1, y1) in bx if p_ == pp)
            return r + "".join(f'<rect class="hl" data-s="{n}" x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="6"/>' for n, s_ in extra for (p_, x0, y0, x1, y1) in s_["框"] if p_ == pp)
        pane = "".join(f'<a class="yyp" href="{img}p{x:03d}.jpg" target="_blank" data-p="p{x:03d}"><svg viewBox="0 0 {DXZY_PAGES[f"p{x:03d}"][0]} {DXZY_PAGES[f"p{x:03d}"][1]}" role="img" aria-label="原页 {x}"><image href="{img}p{x:03d}.jpg" width="{DXZY_PAGES[f"p{x:03d}"][0]}" height="{DXZY_PAGES[f"p{x:03d}"][1]}"/>{hlr(f"p{x:03d}")}</svg><span>原页 {x}</span></a>'
                       for x in pgs if img and f"p{x:03d}" in DXZY_PAGES)
        rows = [{"zhu": [[Y(z[0]), z[1]] for z in x["zhu"]], "hj": []} for x in ss]
        _bhs = bh_of((B["zj"].get(c) or {}).get("句") or [], sents, (B["bh"].get(c) or {}).get("text", ""))
        for _r, _b in zip(rows, _bhs):
            if _b: _r["bh"] = _b
        zy_ = ZJ.zhuyin_book(bk, c, sents)
        bk_share_x(key, k + 1, M["pn"], int(c))
        hd = f"《{bk}》{_t2s(q.get('章名', '')).split(chr(12288))[0] or ('第 ' + c + ' 章')}"
        TRI_TXT[key] = {"h": hd, "y": Y(text), "en": "", "ja": ""}
        bq = f'<blockquote lang="{"zh-Hant" if hant else "zh-Hans"}" data-src="{esc(bk + " " + c + " · 一孔录")}" data-url="{url}" data-short="" data-sep="，" data-reads="[]" data-rl="" data-hj="{{}}">'
        ju_html = "".join(f'<span class="ju" id="s{j}" data-n="{j}" tabindex="0">{esc(Y(x))}</span>' + (f'<span class="yi" hidden>{esc(_bhs[j-1])}</span>' if _bhs[j-1] else "") for j, x in enumerate(sents, 1))
        cap = f'原文据{M["src"]}（《四部备要》本）' + (f'，底本第 {"、".join(str(x) for x in pgs)} 页' if pgs else "") + "。点一句，原页上框出这一句，下面看朱注。"
        fig = (f'<figure class="yuanwen dz{"" if pane else " nopane"}"><div class="dztools"><span class="prog">{esc(zm_name(c))}</span>{YIBTN if any(_bhs) else ""}</div>'
               f'<div class="dzgrid"><div>{bq}{ju_html}</blockquote><figcaption>{esc(cap)}</figcaption></div>' + (f'<div class="yypane">{pane}</div>' if pane else "") + '</div>'
               f'<script type="application/json" class="zjdata">{json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")}</script>{zy_tag(zy_)}{mz_kj_tag(B["jz"].get(c), sents) if pane else ""}</figure>')
        b = (B["bh"].get(c) or {}).get("text", "")
        bh_html = (f'<section class="sec sec-白"><h2><i>白</i>{L.t("baihua")}：“{esc(re.sub(r"[“”‘’「」『』]", "", Y(seo_q(text))))}”是什么意思</h2><p lang="zh-Hans">{esc(b)}</p><p class="note">按{M["src"]}的读法直译。</p></section>') if b else ""
        # 朱子章末语（“右……”大字及小注）、大学传五章朱子补传：点一句，原页上框出
        zmq = list(fu_zm.get(c) or []); zi = 0; zm_html = ""
        for r in zmrows(c):
            if r[0] == "章末":
                t_, sp = r[1], ""
                while zi < len(zmq) and zmq[zi]["句"] in t_:
                    sp += f'<span class="fju" data-s="m{zi + 1}" tabindex="0">{esc(PZ(zmq[zi]["句"]))}</span>'; t_ = t_.replace(zmq[zi]["句"], "", 1); zi += 1
                zm_html += f'<p>{sp}{esc(PZ(t_))}<small class="pgref">（{pgl(pgn(r[2]))}）</small></p>'
            else: zm_html += f'<p class="note">小注：{esc(PZ(r[1]))}</p>'
        zm_html = f'<section class="sec sec-章 dxzm"><h2><i>章</i>朱子章末语</h2>{zm_html}<p class="note">朱熹在每章末尾说明这一章在全篇里的位置。{"点大字一句，原页上框出。" if zmq else ""}</p></section>' if zm_html else ""
        bz = (B["zj"].get(c) or {}).get("补传")
        bz_html = ""
        if bz:
            bzs = "".join(f'<span class="fju" data-s="b{i}" tabindex="0">{esc(PZ(s_["句"]))}</span>' for i, s_ in enumerate(fu_bz.get(c) or [], 1)) or esc(PZ(bz["yw"]))
            bz_html = f'<section class="sec sec-补 dxzm"><h2><i>补</i>朱子补传：格物致知</h2><p lang="zh-Hant">{bzs}</p><p class="note">传的第五章原文已缺，这一段是朱熹“取程子之意”补写的，不是《大学》原文；{esc(Y(bz.get("出处", "")))}。点一句，原页上框出。</p></section>'
        deep = ZJ.zy_section(c, [Y(x) for x in sents], zy_, rows, esc, ZY_NOTE) if zy_ else ""
        zhu_all = "".join(f'<p><span lang="zh-Hant">{esc(Y(z[0]))}</span> <small>（{esc(z[1])}）</small></p>' for x in ss for z in x["zhu"])
        if zhu_all: deep += f'<section class="sec sec-注"><h2><i>注</i>朱熹章句（全章）</h2>{zhu_all}<p class="note">注文照底本录出、一孔录标点；有疑处请对照原页。</p></section>'
        prev_c = cs[k - 1] if k > 0 else None; next_c = cs[k + 1] if k + 1 < len(cs) else None
        pn = "".join(f'<a class="pncard {cl}" href="{P}{rel_of(cc)}"><small>{L.t(lb)}</small><b>{cc}　{esc(Y(ttl_of(cc)))}</b></a>' if cc else "<span></span>" for cc, lb, cl in ((prev_c, "prev", "prev"), (next_c, "next", "next")))
        body = f"""<div class="chhead bk"><div class="wrap">{cover_s}
<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}{slug}/">{bk}</a> › <a href="{P}{slug}/{p[0]}/">{esc(p[1])}</a></p>
<h1><span class="no">{bk} {c} · {esc(zm_name(c))} · <em class="wjtag">{L.t("wj_tag")}</em></span>{esc(Y(ttl_of(c)))}</h1>
</div></div>
<main class="wrap chapter">
<article>

{fig}
{bh_html}
{bz_html}
{zm_html}
<div class="chacts">{done_html(L, key)}{share_html(L, key, url, f"{bk} {c}", Y(ttl_of(c)), Y(text), "", "", SH)}</div>
{"" if not next_c else f'<a class="nextread" href="{P}{rel_of(next_c)}">接着读下一章：{next_c}　{esc(Y(ttl_of(next_c)))} ›</a>'}
{lyhj_html([dict(r, note=ZY(r.get("note", "")), q=ZY(r.get("q", ""))) for r in B["lyhj"] if str(r.get("zhang")) == c], P, "dxzy")}
{f'<div class="deep"><div class="deephead"><h2>{L.t("ch_deep")}</h2><button type="button" class="foldall" data-o="{L.t("ch_open_all")}" data-c="{L.t("ch_close_all")}">{L.t("ch_open_all")}</button></div><p class="note">{L.t("ch_deep_note")}</p>' + fold(deep) + "</div>" if deep else ""}
<section class="citeit"><p class="mailp">{L.t("report")} {MAIL}</p></section>
<nav class="pn">{pn}</nav>
</article>
<aside><h3>{esc(p[1])}</h3><ol>{side(c)}</ol></aside>
</main><i id="rc" data-c="{key}" hidden></i>"""
        js = SHARE_JS + FOLD_JS + ZJ.ZJ_JS.replace("@IMG@", "做成分享图").replace("@TABS@", json.dumps([["bh", "白话"], ["zhu", "朱注"]], ensure_ascii=False)).replace("@NONE@", "这一句下面朱熹没有出注。").replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + (ZJ.KJ_JS if (zy_ or 'class="zjkj"' in fig) else "") + (DXZY_FJ_JS if extra else "")
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": f"{bk} {c} {Y(ttl_of(c))}", "inLanguage": L.hreflang, "url": url, "author": {"@type": "Organization", "name": "一孔录", "url": DOMAIN}, "about": {"@type": "Book", "name": bk},
              "isBasedOn": {"@type": "Book", "name": M["src"].split("《")[1].rstrip("》"), "author": {"@type": "Person", "name": "朱熹"}}}
        write(rel_of(c), page(L, f"{Y(seo_head(text))}｜原文与朱注｜{bk} {c}｜一孔录", f"{Y(text[:70])}……《{bk}》{_t2s(q.get('章名', ''))} 原文、朱熹章句与白话。", rel_of(c), body + js, ld, "pg-chapter pg-wj",
                              og_img=OG.make3(key, hd, _t2s(text), "", "", "逐字读经典原文"), head_extra=NOIDX, codes=CODES))
        if is_open: urls.append(url)
        if is_open and S_IDX is not None: S_IDX.append({"c": f"{bk} {c}", "t": Y(ttl_of(c)), "u": P + rel_of(c), "y": Y(text), "x": b})
    return urls


# ---------- 11-21 《周易》章页（主人点卡“交数据，网站用模板出预览”，后点“先上简繁”）：照孟子章页接法；tools/zhouyi.json open 才对外，否则只在 YK_ZY_PV=1 出简体预览 ----------
ZY_DIR = os.path.join(GAO_DIR, "_周易")
ZY_KIND = {"卦辞": "经 · 卦辞", "彖": "彖传", "大象": "大象传", "爻辞": "经 · 爻辞", "小象": "小象传", "文言": "文言传"}
ZY_CFG = os.path.join(HERE, "zhouyi.json")  # 11-21 主人点卡“生僻字改好，101 页一起上”“先上简繁，英日明天跟上”：{"open": true, "img": 原页图根地址}
ZYC = json.load(open(ZY_CFG, encoding="utf-8")) if os.path.exists(ZY_CFG) else {}
ZY_OPEN = bool(ZYC.get("open")) and os.path.isdir(ZY_DIR)
ZY_CODES = ["zh-Hans", "zh-Hant", "en", "ja"]  # 11-22 英日版（主人 11-21 点卡“明天做英日版”）
ZY_SLUG = {"上经": "shang-jing", "下经": "xia-jing", "系辞上传": "xici-shang", "系辞下传": "xici-xia", "说卦传": "shuogua", "序卦传": "xugua", "杂卦传": "zagua"}
ZY_PROG = {"zh-Hans": "64 卦 · 系辞以下 37 章 · 宋本原页对读", "zh-Hant": "64 卦 · 繫辭以下 37 章 · 宋本原頁對讀", "en": "64 hexagrams · 37 chapters of commentary", "ja": "六十四卦・繋辞以下 37 章"}
ZY_SH = {"bk": "周易", "tot": 101, "src": "朱熹《周易本义》（宋咸淳元年吴革刻本）", "src2": "朱熹《周易本义》（宋咸淳元年吴革刻本）", "pf": "zy."}
ZY_HANT_MARK = '<i id="zyhant" hidden></i>'
MZ_HANT_MARK = '<i id="mzhant" hidden></i>'; DDJ_HANT_MARK = '<i id="ddjhant" hidden></i>'
# 11-22 孟子、道德经繁体页回正（主人 11-21 点卡“明天跟英日版一起修”）：整页 s2twp 把白话里的字、词按台湾习惯转错（凶成兇、占成佔、士兵成計程車兵、运行成執行、循环成迴圈等），只在本书页回正；底本录文与引文已护住，不受影响
_HANT_COMMON = [("佔", "占"), ("兇", "凶"), ("計程車", "的士"), ("迴圈", "循環"), ("一同執行", "一同運行"), ("循環執行", "循環運行"), ("例項", "實例"), ("命令列", "命令行"), ("視窗門戶", "窗口門戶"),
                ("釋出", "發布"), ("賓士", "奔馳"), ("溢位", "溢出"), ("重灌", "重裝"), ("儲存這", "保存這"), ("儲存下", "保存下"), ("足以儲存", "足以保存"), ("儲存著", "保存著"), ("與天訊息", "與天消息"), ("智慧知微", "智能知微"), ("朝不通道", "朝不信道")]
MZ_HANT_POST = _HANT_COMMON + [("週三代", "周三代"), ("塗鍾", "塗鐘"), ("範是齊", "范是齊"), ("從範邑", "從范邑"), ("徵是用來", "征是用來"), ("湯徵葛", "湯征葛"), ("交徵", "交征"),
                               ("濛濛", "蒙蒙"), ("矇蔽", "蒙蔽"), ("生髮出", "生發出"), ("洩柳", "泄柳"), ("洩洩", "泄泄"), ("蹠", "跖"), ("徐闢", "徐辟"), ("段幹木", "段干木")]
DDJ_HANT_POST = _HANT_COMMON + [("儘性", "盡性"), ("衝氣", "沖氣"), ("若衝", "若沖"), ("“衝”", "“沖”"), ("衝而用", "沖而用"), ("衝／盅", "沖／盅"), ("而不衝", "而不沖"), ("如衝者", "如沖者"),
                                ("迴歸", "回歸"), ("華髮外", "華發外"), ("上下週旋", "上下周旋"), ("社群繪本館", "社區繪本館"), ("社群診所", "社區診所"), ("社群藥", "社區藥")]
ZY_HANT_POST = [("佔", "占"), ("朱註", "朱注"), ("兇", "凶"), ("徵凶", "征凶"), ("出徵", "出征"), ("迴圈", "循環"), ("儘性", "盡性"), ("頭髮展", "頭發展"), ("生髮", "生發"), ("幹寶", "干寶"), ("水就幹", "水就乾"),
                ("見鬥", "見斗"), ("大瞭然後", "大了然後"), ("訊息", "消息"), ("臘肉", "腊肉")]
ZYX = {}  # 本语种出页时的开关：open、img、noidx、codes、urls、S、hant、P
ZY_N = {}  # 书架用：{"gua": 64, "zhuan": 37, "hj": 互见条数}
if ZY_OPEN:
    try:
        _q = json.load(open(os.path.join(ZY_DIR, "_原文", "周易原文-v1.json"), encoding="utf-8"))
        ZY_N = {"gua": sum(1 for k in _q if k.isdigit()), "zhuan": sum(1 for k in _q if not k.isdigit() and k.split("-")[0] in ("xs", "xx", "sg", "xg", "zg")),
                "hj": len(json.load(open(os.path.join(ZY_DIR, "论语互见.json"), encoding="utf-8"))["条"]),
                "hjm": sum(1 for r in json.load(open(os.path.join(ZY_DIR, "论语互见.json"), encoding="utf-8"))["条"] if r.get("kind") in ("出处", "注家引"))}
    except Exception as e: print("周易书架计数读不到：", e)
ZY_TRI = {}  # 11-22 英日逐句译文（_外文/zy-tri-v0.json：{页键: {"逐句": {句id: {en, ja}}}}）
if ZY_OPEN and os.path.exists(os.path.join(ZY_DIR, "_外文", "zy-tri-v0.json")):
    ZY_TRI = {k: v for k, v in json.load(open(os.path.join(ZY_DIR, "_外文", "zy-tri-v0.json"), encoding="utf-8")).items() if isinstance(v, dict)}

def zy_gname(name): return name if name.endswith("卦") else name + "卦"

def zy_xt_gx(gx):
    """11-21 主人“再把星图的周易关系更新下”：周易论语互见（按句）并成每（周易页, 论语章）一条，作“书外互见 · 周易”进中文星图；关系图页和论语章页不动（章页正文冻结到 12-03）。英日星图等周易英日版一起上。"""
    if not ZY_OPEN: return gx
    try:
        QW = json.load(open(os.path.join(ZY_DIR, "_原文", "周易原文-v1.json"), encoding="utf-8"))
        HJ = json.load(open(os.path.join(ZY_DIR, "论语互见.json"), encoding="utf-8"))["条"]
    except Exception as e:
        print("周易星图关系读不到：", e); return gx
    rank = {"出处": 0, "注家引": 1, "相通": 2}; best = {}
    for r in HJ:
        k = (str(r["zhang"]), str(r["c"]))
        if k not in best or rank.get(r["kind"], 3) < rank.get(best[k]["kind"], 3): best[k] = r
    def lab(z):
        q = QW.get(z) or {}
        return zy_gname(q.get("卦", "")) if z.isdigit() else f'{q.get("篇", "")}{q.get("章", "") if z not in ("xg", "zg") else ""}'
    add = [{"a": f"lunyu:{c}", "b": f"zy:{z}", "type": "书外互见", "kind": r["kind"], "book": "周易", "quote": r.get("q", ""),
            "txt": f"《周易》{lab(z)}｜《论语》“{r.get('q', '')}”", "src": r.get("src", ""), "from": "zy_lyhj", "_hj": {"ju": r.get("ju", "")}} for (z, c), r in best.items()]
    if not gx or "raw" not in gx: return gx
    raw = gx["raw"]; st = dict(raw.get("stats", {})); st["书外互见"] = st.get("书外互见", 0) + len(add)
    return dict(gx, raw=dict(raw, rels=list(raw["rels"]) + add, stats=st))

def mz_xt_gx(gx):
    """11-22 主人点卡“只画明引的 81 条”：孟子论语互见.json 里 出处、注家引 两类（不含一孔录对读“相通”）作“书外互见 · 孟子”进中文星图，换掉旧 6 条（全在 81 条里）；论语章页不动（冻结到 12-03）。"""
    if not (MZ and MZ["cfg"].get("open")) or not gx or "raw" not in gx: return gx
    try:
        HJ = json.load(open(os.path.join(MZ_DIR, "论语互见.json"), encoding="utf-8"))["条"]
        PM = json.load(open(os.path.join(MZ_DIR, "篇目.json"), encoding="utf-8"))
    except Exception as e:
        print("孟子星图关系读不到：", e); return gx
    _s = __import__("fanjian").t2s
    pn = {str(v["起"]).split(".")[0]: _s(k) for k, v in PM.items() if isinstance(v, dict)}
    rank = {"出处": 0, "注家引": 1, "相通": 2}; best = {}  # 11-23 主人点卡：星图也含一孔录对读，跟首页一致
    for r in HJ:
        if r.get("kind") not in rank: continue
        k = (str(r["zhang"]), str(r["c"]))
        if k not in best or rank[r["kind"]] < rank[best[k]["kind"]]: best[k] = r
    add = [{"a": f"lunyu:{c}", "b": f"mz:{z}", "type": "书外互见", "kind": r["kind"], "book": "孟子", "quote": r.get("q", ""),
            "txt": f"《孟子》{pn.get(z.split('.')[0], '')} {z}｜《论语》“{r.get('q', '')}”", "src": r.get("src", ""), "from": "mz_lyhj"} for (z, c), r in best.items()]
    raw = gx["raw"]; old = [r for r in raw["rels"] if r.get("type") == "书外互见" and r.get("book") == "孟子"]
    st = dict(raw.get("stats", {})); st["书外互见"] = st.get("书外互见", 0) - len(old) + len(add)
    return dict(gx, raw=dict(raw, rels=[r for r in raw["rels"] if r not in old] + add, stats=st))

def dxzy_xt_gx(gx):
    """11-23 主人“大学中庸也在星图上建好连接”：两书论语互见-v0.json 里明引（出处、注家引）作“书外互见 · 大学／中庸”进中文星图；一孔录对读“相通”不画（同孟子口径）。"""
    if not DXZY_LIVE or not gx or "raw" not in gx: return gx
    _s = __import__("fanjian").t2s; rank = {"出处": 0, "注家引": 1, "相通": 2}; add = []  # 11-23 主人点卡：星图也含一孔录对读，跟首页一致
    for sl in sorted(DXZY_LIVE):
        B = DXZY[sl]; bk = DXZY_META[sl]["zh"]; best = {}
        for r in B["lyhj"]:
            if r.get("kind") not in rank: continue
            k = (str(r["zhang"]), str(r["c"]))
            if k not in best or rank[r["kind"]] < rank[best[k]["kind"]]: best[k] = r
        for (z, c), r in best.items():
            zm = _s((B["qw"].get(z) or {}).get("章名", "")).replace("\u3000", " ")
            add.append({"a": f"lunyu:{c}", "b": f"{DXZY_META[sl]['pf'].rstrip('.')}:{z}", "type": "书外互见", "kind": r["kind"], "book": bk, "quote": r.get("q", ""),
                        "txt": f"《{bk}》{zm}｜《论语》“{r.get('q', '')}”", "src": r.get("src", ""), "from": "dxzy_lyhj"})
    raw = gx["raw"]; st = dict(raw.get("stats", {})); st["书外互见"] = st.get("书外互见", 0) + len(add)
    return dict(gx, raw=dict(raw, rels=list(raw["rels"]) + add, stats=st))

_ZYXT = {}
def zy_xt_gx_fl(gx, code, gxtr):
    """11-22 英日星图加周易：中文那份 304 条（zy_xt_gx）各给一个序号 zy<n>，书名、关系注的英日文放进 gxtr["X"]（xingtu.xo() 按 _i 查）。"""
    if code in _ZYXT: return _ZYXT[code]
    g2 = zy_xt_gx(gx)
    if g2 is gx or not ZY_TRI: _ZYXT[code] = (gx, gxtr); return _ZYXT[code]
    U = ZY_FU.get(code)
    if not U: _ZYXT[code] = (gx, gxtr); return _ZYXT[code]
    QW = json.load(open(os.path.join(ZY_DIR, "_原文", "周易原文-v1.json"), encoding="utf-8"))
    yw = {}
    for f_ in glob.glob(os.path.join(ZY_DIR, "_逐句", "*.json")):
        k_ = os.path.basename(f_)[:-5]
        for x in json.load(open(f_, encoding="utf-8"))["句"]: yw[(k_, x["id"])] = x
    X = dict(gxtr.get("X") or {}); rels = []
    for n, r in enumerate(g2["raw"]["rels"]):
        if r.get("from") != "zy_lyhj": rels.append(r); continue
        z = r["b"].split(":", 1)[1]; q = QW.get(z) or {}
        hj = r.get("_hj") or {}
        x = yw.get((z, hj.get("ju", ""))) or {}
        t = ((ZY_TRI.get(z) or {}).get("逐句", {}).get(x.get("id", "")) or {}).get(code, "")
        if len(t) > 160: t = t[:160].rsplit(" ", 1)[0] + "…" if code == "en" else t[:120] + "…"
        if z.isdigit():
            where = (f"{U['gua'].format(n=z)} {zy_fl_gname(code, z, json.load(open(os.path.join(ZY_DIR, '_逐句', z + '.json'), encoding='utf-8'))['句'][0])}" if code == "en" else f"{ZY_JA_GUA[int(z) - 1]}（{U['gua'].format(n=z)}）")
        else:
            pt = U["pt"].get(q.get("篇", ""), q.get("篇", "")); where = U["ch"].format(pt=pt, n=z.split("-")[1]) if "-" in z else pt
        y_ = x.get("yw", "")
        if code == "en": note = f"{U['bkshort']}, {where}: “{t}”" + (f" ({y_})" if y_ and len(y_) <= 30 else "")
        else: note = f"『{U['bkshort']}』{where}：{t}" + (f"（{y_}）" if y_ and len(y_) <= 30 else "")
        i_ = f"zy{n}"; X[i_] = {"book": U["bkshort"], "note": note}; rels.append(dict(r, _i=i_))
    raw = g2["raw"]
    _ZYXT[code] = (dict(g2, raw=dict(raw, rels=rels)), dict(gxtr, X=X))
    return _ZYXT[code]

def build_zhouyi(L, write, P, S_IDX=None):
    """11-21 《周易》简繁上线：书页（七张篇卡）、篇页、64 卦页、系辞以下 37 章页。没开（zhouyi.json open 为 false）时只在 YK_ZY_PV=1 出简体预览（noindex，不进站点地图）。"""
    pv = bool(os.environ.get("YK_ZY_PV"))
    if not os.path.isdir(ZY_DIR) or L.code not in (ZY_CODES if ZY_OPEN else (["zh-Hans"] if pv else [])): return []
    if not L.code.startswith("zh"): return build_zhouyi_fl(L, write, P)
    hant = L.code == "zh-Hant"
    J = lambda p: json.load(open(os.path.join(ZY_DIR, p), encoding="utf-8"))
    JO = lambda p: J(p) if os.path.exists(os.path.join(ZY_DIR, p)) else {}
    QW = J("_原文/周易原文-v1.json"); BH = J("_白话/白话-初稿-周易-v1.json"); JL = J("zy_julie.json"); hb = J("_原页/半叶.json")
    ZYQ = J("争议.json"); YWL = J("异文.json"); HJ = J("论语互见.json")["条"]; PM = {k: v for k, v in J("篇目.json").items() if isinstance(v, dict)}
    gs = sorted((k for k in QW if k.isdigit()), key=int)
    ZYX.clear(); ZYX.update(open=ZY_OPEN, img=(ZYC.get("img") or "/zhouyi/yb/") if ZY_OPEN else "/zhouyi/yb/", noidx="" if ZY_OPEN else '<meta name="robots" content="noindex,nofollow">',
                            codes=ZY_CODES if ZY_OPEN else ["zh-Hans"], urls=[], S=S_IDX if ZY_OPEN else None, hant=hant, pvt="" if ZY_OPEN else "（预览）",
                            wenyi=f"{DOMAIN}/wenyi/" if hant else "/wenyi/")  # 问易只有简体页：繁体页写绝对地址，免得被改成 /zh-hant/wenyi/
    if hant:  # 繁体页由简体页整页 s2twp 转出：底本经文、本义注、题注、半叶名原样保留（不护会把“占”转“佔”、“凶”转“兇”、“循環”转“迴圈”）
        prot = {v["篇题注"] for v in QW.values() if isinstance(v, dict) and v.get("篇题注")} | {v["name"] for v in hb.values()}
        for f_ in glob.glob(os.path.join(ZY_DIR, "_逐句", "*.json")):
            for x in json.load(open(f_, encoding="utf-8"))["句"]:
                prot.add(x["yw"]); prot.update(z[0] for z in (x.get("zhu") or []))
        prot = {y_ for x in prot if len(x) >= 2 for y_ in (x, esc(x))}
        _pat = re.compile("|".join(re.escape(x) for x in sorted(prot, key=len, reverse=True)))
        _w0 = write
        def write(rel, text): _w0(rel, _pat.sub(lambda m: "\ue010" + m.group(0) + "\ue011", text).replace("</main>", ZY_HANT_MARK + "</main>", 1))
    # 书页与篇页（11-19 主人定：书页只放篇卡，篇页列章）
    zs_all = sorted((k for k in QW if not k.isdigit() and k.split("-")[0] in ZY_ZHUAN), key=lambda k: (list(ZY_ZHUAN).index(k.split("-")[0]), int(k.split("-")[1]) if "-" in k else 1))
    def first_yw(k):
        zj_ = J(f"_逐句/{k}.json")["句"]; t_ = next((x["yw"] for x in zj_ if x["kind"] != "章旨"), "")
        return t_[:40] + ("……" if len(t_) > 40 else "")
    def li_g(g): return f'<li class="wj" data-c="zy.{g}"><a href="{P}zhouyi/{g}.html"><em>{g}</em><b>{chr(0x4DC0 + int(g) - 1)} {esc(zy_gname(QW[g]["卦"]))}</b><span><span lang="zh-Hant">{esc(first_yw(g))}</span></span></a></li>'
    def li_z(k): return f'<li class="wj" data-c="zy.{k}"><a href="{P}{zy_zrel(k)}"><em>{esc(k.split("-")[-1] if "-" in k else "1")}</em><b>{esc(QW[k].get("章名", ""))}</b><span><span lang="zh-Hant">{esc(first_yw(k))}</span></span></a></li>'
    items = []
    for pt, v in PM.items():
        if pt in ("上经", "下经"):
            ks = [g for g in gs if QW[g]["篇"] == pt]; sub = f"第 {ks[0]}—{ks[-1]} 卦 · {len(ks)} 卦"; ol = "".join(li_g(g) for g in ks)
        else:
            ks = [k for k in zs_all if QW[k]["篇"] == pt]; sub = f"{len(ks)} 章"; ol = "".join(li_z(k) for k in ks)
        if not ks: continue
        note = f'<p class="note"><b>朱熹题注：</b><span lang="zh-Hant">{esc(v["篇题注"])}</span></p>' if v.get("篇题注") else ""
        items.append((ZY_SLUG[pt], pt, sub, f'<ol class="toc">{ol}</ol>', note))
    def zy_page(sl, nm, body):
        write(f"zhouyi/{sl}/index.html", page(L, f"《周易》{nm}｜原文、本义与白话｜一孔录{ZYX['pvt']}", f"《周易》{nm}逐章原文、宋本原页、朱熹本义与白话。", f"zhouyi/{sl}/", body, None, "pg-book", head_extra=ZYX["noidx"], codes=ZYX["codes"]))
        if ZY_OPEN: ZYX["urls"].append(f"{DOMAIN}/{L.prefix}zhouyi/{sl}/")
    cover = mcv(P, "", True, "zhouyi", "周易")
    groups = pian_layer(L, P, write, ZYX["urls"], "zhouyi", "周易", items, f"{P}zhouyi/1.html", zy_page, cover)
    body = f"""<div class="chhead bk"><div class="wrap">{cover}<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a></p>
<h1><span class="no">《周易》 · 朱熹《周易本义》 · {len(gs)} 卦与系辞以下 {len(zs_all)} 章</span>周易</h1></div></div>
<main class="wrap narrow"><p class="lead">《周易》经文分上下两篇，共 {len(gs)} 卦；彖传、象传、文言传随卦附在本卦页里，照通行本次序。系辞上下传、说卦传、序卦传、杂卦传另立篇卡，照朱熹《周易本义》分 {len(zs_all)} 章。每页有原文、宋本原页、朱熹本义与白话，注家分歧处列出争议读法。</p>{groups}</main>"""
    _og = OG.make3("zy.book", "《周易》 · 朱熹本义 · 宋本原页对读", "天行健，君子以自強不息。", "", "", "从《论语》开始 · 对着原页读经典") if OG.available() else None
    write("zhouyi/index.html", page(L, f"《周易》原文、本义与白话｜一孔录{ZYX['pvt']}", f"《周易》{len(gs)} 卦与系辞以下 {len(zs_all)} 章：逐章原文、宋本原页、朱熹本义与白话。", "zhouyi/", body,
                                    {"@context": "https://schema.org", "@type": "Book", "name": "周易", "url": f"{DOMAIN}/{L.prefix}zhouyi/", "inLanguage": L.hreflang}, "pg-book", og_img=_og, head_extra=ZYX["noidx"], codes=ZYX["codes"]))
    if ZY_OPEN: ZYX["urls"].append(f"{DOMAIN}/{L.prefix}zhouyi/")
    TRI = {"乾": "111", "坤": "000", "震": "100", "坎": "010", "艮": "001", "巽": "011", "離": "101", "离": "101", "兌": "110", "兑": "110"}
    for gi, gua in enumerate(gs):
        qw = QW[gua]; zj = J(f"_逐句/{gua}.json")["句"]; jd = JO(f"_讲读/{gua}.json")
        bh = BH.get(gua) or {}; jl = JL.get(gua) or []; zyq = ZYQ.get(gua) or []; ywl = YWL.get(gua) or []
        hj = [r for r in HJ if str(r.get("zhang")) == gua]
        m_ = re.fullmatch(r"(.)下(.)上", qw.get("上下", ""))
        if not m_ or TRI.get(m_.group(1), "?") + TRI.get(m_.group(2), "?") != qw["卦画"]: print(f"  周易卦画对不上：{gua} {qw['卦']} {qw.get('上下')} {qw['卦画']}")
        bad = [x["id"] for x, bx in zip(zj, jl) if not bx]
        if len(jl) != len(zj) or bad: print(f"  周易红框：{gua} {qw['卦']} 句 {len(zj)} 框 {len(jl)} 空框 {bad}")
        _zhouyi_one(L, write, P, gua, gs, QW, qw, zj, jd, bh, jl, hb, zyq, ywl, hj)
    print(f"周易{'' if ZY_OPEN else '预览'}（{L.code}）：{len(gs)} 卦")
    # 11-21 系辞以下（键 xs-1… → /zhouyi/xici-shang/1.html 等，和论语孟子章页同一网址格式）
    zs = sorted((k for k in QW if not k.isdigit() and k.split("-")[0] in ZY_ZHUAN), key=lambda k: (list(ZY_ZHUAN).index(k.split("-")[0]), int(k.split("-")[1]) if "-" in k else 1))
    for k in zs:
        zj = J(f"_逐句/{k}.json")["句"]; jl = JL.get(k) or []
        bad = [x["id"] for x, bx in zip(zj, jl) if not bx]
        if len(jl) != len(zj) or bad: print(f"  周易红框：{k} 句 {len(zj)} 框 {len(jl)} 空框 {bad}")
        _zhouyi_zhuan(L, write, P, k, zs, QW, zj, JO(f"_讲读/{k}.json"), BH.get(k) or {}, jl, hb, ZYQ.get(k) or [], YWL.get(k) or [], [r for r in HJ if str(r.get("zhang")) == k])
    if zs: print(f"周易{'' if ZY_OPEN else '预览'}（{L.code}）：传 {len(zs)} 章")
    return ZYX["urls"]

_ZYJZ = {}
def zy_kj_tag(c, zj):
    """12-27 周易开卷飞字：逐字原页框 zy_julie-逐字.json，每字 [字, 半叶, 栏, x0, y0, x1, y1]；原页没刻、录文补的字是 [字, null]，照给 null（kaijuan.js 会跳过）。朱熹章旨页上不逐字包，框也不给。"""
    if not _ZYJZ:
        f = os.path.join(ZY_DIR, "zy_julie-逐字.json"); _ZYJZ.update(json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {"": 0})
    chars = _ZYJZ.get(c); z = []; i = 0
    if not isinstance(chars, list): return ""
    for x in zj:
        hs = ZJ.CJK.findall(x["yw"]); cs = chars[i:i + len(hs)]; i += len(hs)
        if [q[0] for q in cs] != hs: print("  ✗ 周易逐字框对不上", c, x["yw"][:8]); return ""
        if x["kind"] != "章旨": z += [[q[1], q[3], q[4], round(q[5] - q[3], 1), round(q[6] - q[4], 1)] if q[1] else None for q in cs]
    if i != len(chars): print("  ✗ 周易逐字框多字", c, i, len(chars)); return ""
    return f'<script type="application/json" class="zjkj">{json.dumps({"z": z}, ensure_ascii=False, separators=(",", ":"))}</script>'
def _zhouyi_one(L, write, P, gua, gs, QW, qw, zj, jd, bh, jl, hb, zyq, ywl, hj):
    c, name, pt = gua, qw["卦"], qw["篇"]
    sents = [x["yw"] for x in zj]; url = f"{DOMAIN}/{L.prefix}zhouyi/{c}.html"; ttl = f'{chr(0x4DC0 + int(c) - 1)} {zy_gname(name)}'
    # 原文：按经、彖、大象、爻辞＋小象、文言分组，组头小字（模板已有的 .ju 句，组头用 em）
    ju_html, last = "", None
    for j, x in enumerate(zj, 1):
        k = ZY_KIND.get(x["kind"], x["kind"])
        if x["kind"] == "爻辞": k = "经 · " + x["tag"]
        if x["kind"] == "文言" and x.get("节名"): k = "文言传 · " + x["节名"].replace("文言", "")  # 11-21 主人：文言传拆六节
        if k != last and not (x["kind"] == "小象"): ju_html += ("<br>" if j > 1 else "") + f'<em class="zyk"{f" title={chr(34)}{esc(x[chr(33410)+chr(35828)])}{chr(34)}" if x.get(chr(33410)+chr(35828)) else ""}>{esc(k)}</em>'
        last = k
        ju_html += f'<span class="ju" id="s{j}" data-n="{j}" tabindex="0">{esc(x["yw"])}</span>' + (f'<span class="yi" hidden>{esc(x["bh"])}</span>' if x.get("bh") else "")
    # 原页：宋本半叶，红框是多边形
    used = list(dict.fromkeys(h for bx in jl for h, _ in bx))
    def hl(h): return "".join(f'<polygon class="hl" data-s="{i}" points="{" ".join(f"{a},{b}" for a, b in poly)}"/>' for i, bx in enumerate(jl, 1) for h_, polys in bx if h_ == h for poly in polys)
    pane = "".join(f'<a class="yyp" href="{ZYX['img']}{h}.webp" target="_blank" data-p="{h}"><svg viewBox="0 0 {hb[h]["W"]} {hb[h]["H"]}" role="img" aria-label="{esc(hb[h]["name"])}"><image href="{ZYX['img']}{h}.webp" width="{hb[h]["W"]}" height="{hb[h]["H"]}"/>{hl(h)}</svg><span>{esc(hb[h]["name"])}</span></a>' for h in used if h in hb) if len(jl) == len(sents) else ""
    rows = [{**({"bh": x["bh"]} if x.get("bh") else {}), "zhu": [[z[0], z[1]] for z in (x.get("zhu") or [])], "hj": []} for x in zj]
    zy_ = ZJ.zhuyin_book("周易", c, sents)
    cap = "原文据朱熹《周易本义》（宋咸淳元年吴革刻本，中华再造善本）。点一句，原页上框出这一句，下面看本义注。"
    bq = f'<blockquote lang="zh-Hant" data-src="周易 · {esc(name)}卦 · 一孔录" data-url="{url}" data-short="" data-sep="，" data-reads="[]" data-rl="" data-hj="{{}}">'
    fig = (f'<figure class="yuanwen dz{"" if pane else " nopane"}"><div class="dztools"><span class="prog">{esc(pt)} · 第 {c} 卦 · {esc(qw["上下"])}</span>{YIBTN}</div>'
           f'<div class="dzgrid"><div>{bq}{ju_html}</blockquote><figcaption>{esc(cap)}</figcaption></div>' + (f'<div class="yypane">{pane}</div>' if pane else "") + '</div>'
           f'<script type="application/json" class="zjdata">{json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")}</script>{zy_tag(zy_)}{zy_kj_tag(c, zj) if pane else ""}</figure>')
    b = bh.get("text", "")
    bh_html = (f'<section class="sec sec-白"><h2><i>白</i>{L.t("baihua")}：{esc(name)}卦是什么意思</h2><p lang="zh-Hans">{esc(b)}</p><p class="note">按朱熹《周易本义》的读法讲；彖、象、文言的逐句白话点原文看，也见下面“逐句拼音、注音与意思”。注家有分歧的地方，见争议读法。</p></section>') if b else ""
    # 讲读：一孔之见上提“这一卦讲什么”，别本、诸家进查证区
    sec = lambda mark, h, inner: f'<section class="sec sec-{mark}"><h2><i>{mark}</i>{h}</h2>{inner}</section>'
    jd_h = ""
    if ywl: jd_h += sec("本", "别本怎么写", '<p class="note">底本是朱熹《周易本义》（宋咸淳元年吴革刻本）；对照王弼注本、程颐《伊川易传》。</p>' + "".join(f"<p>{quotes(esc(x))}</p>" for x in ywl))
    if jd.get("诸家"):
        jd_h += sec("说", "诸家怎么说", "".join(f'<h3>{esc(g["t"])}</h3>' + "".join(f'<p class="zj1"><b>{esc(w)}：</b>{quotes(esc(t))}<small class="pgref">（{esc(s)}）</small></p>' for w, t, s in g["r"]) + (f'<p class="note">{esc(g["note"])}</p>' if g.get("note") else "") for g in jd["诸家"]))
    if jd.get("一孔之见"): jd_h += sec("读", "一孔之见", "".join(f"<p>{quotes(esc(p_))}</p>" for p_ in jd["一孔之见"].split("\n") if p_.strip()))
    _du, _jdr = du_up(jd_h, "这一卦讲什么")
    lz = jd.get("连着") or {}
    lz_html = ('<section class="sec"><h2><i>连</i>连着读</h2><ul>' + "".join(f"<li><b>{k}：</b>{esc(str(v[1]) if isinstance(v, list) else v)}</li>" for k, v in lz.items() if k in ("错卦", "综卦", "互卦"))
               + (f'<li><b>序卦传：</b>“{esc(lz["序卦传"])}”</li>' if lz.get("序卦传") else "") + "</ul>" + (f'<p><a href="{ZYX["wenyi"]}">到问易起一卦 ›</a></p>' if lz.get("问易") else "") + "</section>") if lz else ""
    def _zyq1(z):  # 11-21 周易线程：争议.json 有“定”就标已定、定的那家在前；没有就甲乙并列。“定于”是内部记录，不上页
        rs = z["r"]; d = z.get("定")
        if not d or not any(x["k"] == d for x in rs):
            return f'<h3>{esc(z["t"])}</h3><ul>' + "".join(f'<li><b>{esc(x["k"])} · {esc(x["who"])}</b> {esc(x["t"])}</li>' for x in rs) + "</ul>"
        ch = next(x for x in rs if x["k"] == d); who = re.split(r"[《、（(]", ch["who"])[0].strip()
        return (f'<h3>{esc(z["t"])} <small class="zyding">已定 · 从{esc(who)}</small></h3><ul><li><b>{esc(ch["who"])}</b> {esc(ch["t"])}</li>'
                + "".join(f'<li><b>另一读 · {esc(x["who"])}</b> {esc(x["t"])}</li>' for x in rs if x is not ch) + "</ul>")
    zy_sec = ('<section class="sec mzzy"><h2><i>议</i>争议读法</h2>' + "".join(_zyq1(z) for z in zyq)
              + ('<p class="note">甲乙只是排列次序。</p>' if any(not z.get("定") for z in zyq) else "") + '</section>') if zyq else ""
    zid = {x["id"]: x["yw"] for x in zj}
    lyhj = lyhj_html([dict(r, note=r.get("q", ""), szj=zid.get(r.get("ju"), "")) for r in hj], P, "zy")
    zhu_all = "".join(f'<p><span lang="zh-Hant">{esc(z[0])}</span> <small>（{esc(z[1])}）</small></p>' for x in zj for z in (x.get("zhu") or []))
    zhu_html = f'<section class="sec sec-注"><h2><i>注</i>朱熹本义（全卦）</h2>{zhu_all}</section>' if zhu_all else ""
    bhrows = [{"bh": x.get("bh", "")} for x in zj]
    deep = (ZJ.zy_section(c, sents, zy_, bhrows, esc, ZY_NOTE + ZY_JIUDU.get(c, "")) if zy_ else "") + _jdr + zhu_html
    k_ = gs.index(c); pv, nx = (gs[k_ - 1] if k_ else None), (gs[k_ + 1] if k_ + 1 < len(gs) else None)
    _pn = '<nav class="pn">' + "".join(f'<a class="pncard {cl}" href="{P}zhouyi/{g}.html"><small>{L.t(lb)}</small><b>{g}　{esc(QW[g]["卦"])}卦</b></a>' if g else "<span></span>" for g, lb, cl in ((pv, "prev", "prev"), (nx, "next", "next"))) + "</nav>"
    body = f"""<div class="chhead bk"><div class="wrap">
{mcv(P, "", False, "zhouyi", "周易")}
<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}zhouyi/">周易</a> › <a href="{P}zhouyi/{ZY_SLUG.get(pt, "")}/">{esc(pt)}</a></p>
<h1><span class="no">周易 第 {c} 卦 · {esc(pt)} · <em class="wjtag">{L.t("wj_tag")}</em></span>{esc(ttl)}</h1>
</div></div>
<main class="wrap chapter">
<article>
{fig}
{bh_html}
{_du}
<div class="chacts">{done_html(L, "zy." + c)}{share_html(L, "zy." + c, url, f"周易 第 {c} 卦", zy_gname(name), sents[0] if sents else "", "", "", ZY_SH)}</div>
<section class="video soon"><h2><i>看</i>{L.t("video")}</h2><p class="vlinks">{L.t("wj_vid")}<a href="https://www.youtube.com/@yikonglu" target="_blank" rel="noopener">YouTube</a><a href="https://space.bilibili.com/18385461" target="_blank" rel="noopener">哔哩哔哩</a></p></section>
{zy_sec}
{lz_html}
{lyhj}
{f'<div class="deep"><div class="deephead"><h2>{L.t("ch_deep")}</h2><button type="button" class="foldall" data-o="{L.t("ch_open_all")}" data-c="{L.t("ch_close_all")}">{L.t("ch_open_all")}</button></div><p class="note">{L.t("ch_deep_note")}</p>' + fold(deep) + "</div>" if deep else ""}
{_pn}
<section class="citeit"><p class="mailp">{L.t("report")} {MAIL}</p></section>
</article>
<aside><h3>{esc(pt)}</h3><ol>{"".join(f'<li class="{"cur " if g == c else ""}wj" data-c="zy.{g}"><a href="{P}zhouyi/{g}.html"><em>{g}</em>{esc(QW[g]["卦"])}</a></li>' for g in gs if QW[g]["篇"] == pt)}</ol></aside>
</main><i id="rc" data-c="zy.{c}" hidden></i>
<style>.zyk{{display:inline-block;margin:.9em .5em .2em 0;font-style:normal;font-size:13px;letter-spacing:.08em;color:var(--accent2);border:1px solid var(--line);border-radius:999px;padding:0 8px;line-height:1.7}}.yuanwen blockquote .zyk:first-child{{margin-top:0}}.zyding{{font-size:13px;font-weight:normal;color:var(--accent2);margin-left:.4em;letter-spacing:.05em}}@media (min-width:900px){{.yuanwen .yypane:has(.yyp ~ .yyp){{max-height:82vh;overflow-y:auto;position:sticky;top:12px}}}}</style>"""
    js = SHARE_JS + FOLD_JS + ZJ.ZJ_JS.replace("@IMG@", "做成分享图").replace("@TABS@", json.dumps([["bh", "白话"], ["zhu", "本义"]], ensure_ascii=False)).replace("@NONE@", "这一句下面朱熹没有出注。").replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + (ZJ.KJ_JS if 'class="zjkj"' in fig else "")
    zy_reg(L, P, "zy." + c, gs.index(c) + 1, f"周易 第 {c} 卦 · {zy_gname(name)}", zy_gname(name), f"zhouyi/{c}.html", url, sents, b, f"《周易·{pt}》第 {c} 卦 · {zy_gname(name)}")
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": f"周易 {zy_gname(name)}", "inLanguage": L.hreflang, "url": url, "author": {"@type": "Organization", "name": "一孔录", "url": DOMAIN}, "about": {"@type": "Book", "name": "周易"},
          "isBasedOn": {"@type": "Book", "name": "周易本义", "author": {"@type": "Person", "name": "朱熹"}}}
    write(f"zhouyi/{c}.html", page(L, f"周易 {zy_gname(name)}｜原文、本义与白话｜一孔录{ZYX['pvt']}", f"《周易》{zy_gname(name)}原文、宋本原页、朱熹本义与白话。" + (b[:60] + "……" if b else ""), f"zhouyi/{c}.html", body + js, ld, "pg-chapter pg-wj", og_img=ZYX.get("og"), head_extra=ZYX["noidx"], codes=ZYX["codes"]))
    if not zy_: print(f"  周易注音没上：{c} {ZJ.ZY_SKIP.get('周易' + c)}")

ZY_ZHUAN = {"xs": "xici-shang", "xx": "xici-xia", "sg": "shuogua", "xg": "xugua", "zg": "zagua"}
_ZYT2S = None
def zy_reg(L, P, key, k, head, title, rel, url, sents, bh, oghead):
    """11-21 周易每页：人物卡与读经日历卡、三语分享卡数据、每页分享图（底本经文照录繁体，不转简：t2s 会把“乾”转“干”）、站内搜索、站点地图。"""
    global _ZYT2S
    if _ZYT2S is None: _ZYT2S = __import__("fanjian").t2s
    y0 = sents[0] if sents else ""
    bk_share_x(key, k, 0, k)
    _t1 = next(iter(((ZY_TRI.get(key[3:]) or {}).get("逐句") or {}).values()), {})  # 11-22 分享图补英日（第一句）
    TRI_TXT[key] = {"h": oghead, "y": y0, "en": _t1.get("en", ""), "ja": _t1.get("ja", "")}
    ZYX["og"] = OG.make3(key, oghead, y0, _t1.get("en", ""), _t1.get("ja", ""), "从《论语》开始 · 逐字读经典原文") if (ZYX["open"] and OG.available()) else None
    if ZYX["open"]: ZYX["urls"].append(url)
    if ZYX.get("S") is not None:
        t_ = "".join(sents)
        ZYX["S"].append({"c": head, "t": title, "u": P + rel, "y": t_, "x": (bh or "") + " " + _ZYT2S(t_)})
def zy_zrel(k): a, _, n = k.partition("-"); return f"zhouyi/{ZY_ZHUAN[a]}/{n or 1}.html"

def _zhouyi_zhuan(L, write, P, c, zs, QW, zj, jd, bh, jl, hb, zyq, ywl, hj):
    """11-21 周易系辞以下章页（预览）：照卦页模板；无卦画上下错综，章旨（朱熹分章小注）排章末、像注、不进注音。"""
    qw = QW[c]; pt, zh, zm = qw["篇"], qw.get("章", ""), qw.get("章名", "")
    rel = zy_zrel(c); url = f"{DOMAIN}/{L.prefix}{rel}"
    main_ = [x for x in zj if x["kind"] != "章旨"]; sents = [x["yw"] for x in main_]
    ju_html = ""
    for j, x in enumerate(zj, 1):
        if x["kind"] == "章旨": ju_html += f'<br><em class="zyk">朱熹章旨</em><span class="ju zz" id="s{j}" data-n="{j}" tabindex="0">{esc(x["yw"])}</span>'
        else: ju_html += f'<span class="ju" id="s{j}" data-n="{j}" tabindex="0">{esc(x["yw"])}</span>' + (f'<span class="yi" hidden>{esc(x["bh"])}</span>' if x.get("bh") else "")
    used = list(dict.fromkeys(h for bx in jl for h, _ in bx))
    def hl(h): return "".join(f'<polygon class="hl" data-s="{i}" points="{" ".join(f"{a},{b}" for a, b in poly)}"/>' for i, bx in enumerate(jl, 1) for h_, polys in bx if h_ == h for poly in polys)
    pane = "".join(f'<a class="yyp" href="{ZYX['img']}{h}.webp" target="_blank" data-p="{h}"><svg viewBox="0 0 {hb[h]["W"]} {hb[h]["H"]}" role="img" aria-label="{esc(hb[h]["name"])}"><image href="{ZYX['img']}{h}.webp" width="{hb[h]["W"]}" height="{hb[h]["H"]}"/>{hl(h)}</svg><span>{esc(hb[h]["name"])}</span></a>' for h in used if h in hb) if len(jl) == len(zj) else ""
    rows = [{**({"bh": x["bh"]} if x.get("bh") else {}), "zhu": [[z[0], z[1]] for z in (x.get("zhu") or [])] or ([[x["yw"], "朱熹章旨"]] if x["kind"] == "章旨" else []), "hj": []} for x in zj]
    zy_ = ZJ.zhuyin_book("周易", c, sents)
    cap = "原文据朱熹《周易本义》（宋咸淳元年吴革刻本，中华再造善本）。点一句，原页上框出这一句，下面看本义注。"
    tz = qw.get("篇题注", "") if c.endswith("-1") else ""
    bq = f'<blockquote lang="zh-Hant" data-src="周易 · {esc(pt)}{esc(zh)} · 一孔录" data-url="{url}" data-short="" data-sep="，" data-reads="[]" data-rl="" data-hj="{{}}">'
    fig = (f'<figure class="yuanwen dz{"" if pane else " nopane"}"><div class="dztools"><span class="prog">{esc(pt)} · {esc(zh)}</span>{YIBTN}</div>'
           f'<div class="dzgrid"><div>' + (f'<p class="zytz" lang="zh-Hant"><b>朱熹题注</b>{esc(tz)}</p>' if tz else "") + f'{bq}{ju_html}</blockquote><figcaption>{esc(cap)}</figcaption></div>' + (f'<div class="yypane">{pane}</div>' if pane else "") + '</div>'
           f'<script type="application/json" class="zjdata">{json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")}</script>{zy_tag(zy_)}{zy_kj_tag(c, zj) if pane else ""}</figure>')
    b = bh.get("text", "")
    bh_html = (f'<section class="sec sec-白"><h2><i>白</i>{L.t("baihua")}：{esc(pt)}{esc(zh)}是什么意思</h2><p lang="zh-Hans">{esc(b)}</p><p class="note">按朱熹《周易本义》的读法讲；逐句白话点原文看，也见下面“逐句拼音、注音与意思”。</p></section>') if b else ""
    sec = lambda mark, h, inner: f'<section class="sec sec-{mark}"><h2><i>{mark}</i>{h}</h2>{inner}</section>'
    jd_h = ""
    if ywl: jd_h += sec("本", "别本怎么写", '<p class="note">底本是朱熹《周易本义》（宋咸淳元年吴革刻本）。</p>' + "".join(f"<p>{quotes(esc(x))}</p>" for x in ywl))
    if jd.get("诸家"):
        jd_h += sec("说", "诸家怎么说", "".join(f'<h3>{esc(g["t"])}</h3>' + "".join(f'<p class="zj1"><b>{esc(w)}：</b>{quotes(esc(t))}<small class="pgref">（{esc(s)}）</small></p>' for w, t, s in g["r"]) + (f'<p class="note">{esc(g["note"])}</p>' if g.get("note") else "") for g in jd["诸家"]))
    if jd.get("一孔之见"): jd_h += sec("读", "一孔之见", "".join(f"<p>{quotes(esc(p_))}</p>" for p_ in jd["一孔之见"].split("\n") if p_.strip()))
    _du, _jdr = du_up(jd_h, "这一章讲什么")
    lz = jd.get("连着") or {}
    def _lk(lb, v):
        if not v: return ""
        k_, nm = (v[0], v[1]) if isinstance(v, list) else (v, v)
        return f'<li><b>{lb}：</b>' + (f'<a href="{P}{zy_zrel(k_)}">{esc(nm)}</a>' if k_ in QW else f'<span class="muted">{esc(nm)}（待出）</span>') + "</li>"
    lz_html = ('<section class="sec"><h2><i>连</i>连着读</h2><ul>' + _lk("上一章", lz.get("上一章")) + _lk("下一章", lz.get("下一章")) + "</ul>"
               + (f'<p><a href="{ZYX["wenyi"]}">到问易起一卦 ›</a></p>' if lz.get("问易") else "") + "</section>") if lz else ""
    zid = {x["id"]: x["yw"] for x in zj}
    lyhj = lyhj_html([dict(r, note=r.get("q", ""), szj=zid.get(r.get("ju"), "")) for r in hj], P, "zyz")
    zhu_all = "".join(f'<p><span lang="zh-Hant">{esc(z[0])}</span> <small>（{esc(z[1])}）</small></p>' for x in main_ for z in (x.get("zhu") or [])) + "".join(f'<p><span lang="zh-Hant">○{esc(x["yw"])}</span> <small>（朱熹章旨）</small></p>' for x in zj if x["kind"] == "章旨")
    zhu_html = f'<section class="sec sec-注"><h2><i>注</i>朱熹本义（全章）</h2>{zhu_all}</section>' if zhu_all else ""
    deep = (ZJ.zy_section(c, sents, zy_, [{"bh": x.get("bh", "")} for x in main_], esc, ZY_NOTE + ZY_JIUDU.get(c, "")) if zy_ else "") + _jdr + zhu_html
    same = [k for k in zs if QW[k]["篇"] == pt]; i_ = same.index(c)
    pv, nx = (same[i_ - 1] if i_ else None), (same[i_ + 1] if i_ + 1 < len(same) else None)
    _pn = '<nav class="pn">' + "".join(f'<a class="pncard {cl}" href="{P}{zy_zrel(g)}"><small>{L.t(lb)}</small><b>{esc(QW[g].get("章", ""))}　{esc(QW[g].get("章名", ""))}</b></a>' if g else "<span></span>" for g, lb, cl in ((pv, "prev", "prev"), (nx, "next", "next"))) + "</nav>"
    body = f"""<div class="chhead bk"><div class="wrap">
{mcv(P, "", False, "zhouyi", "周易")}
<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}zhouyi/">周易</a> › <a href="{P}zhouyi/{ZY_SLUG.get(pt, "")}/">{esc(pt)}</a></p>
<h1><span class="no">周易 · {esc(pt)} · {esc(zh)} · <em class="wjtag">{L.t("wj_tag")}</em></span>{esc(zm)}</h1>
</div></div>
<main class="wrap chapter">
<article>
{fig}
{bh_html}
{_du}
<div class="chacts">{done_html(L, "zy." + c)}{share_html(L, "zy." + c, url, f"周易 · {pt}{zh}", zm, sents[0] if sents else "", "", "", ZY_SH)}</div>
<section class="video soon"><h2><i>看</i>{L.t("video")}</h2><p class="vlinks">{L.t("wj_vid")}<a href="https://www.youtube.com/@yikonglu" target="_blank" rel="noopener">YouTube</a><a href="https://space.bilibili.com/18385461" target="_blank" rel="noopener">哔哩哔哩</a></p></section>
{lz_html}
{lyhj}
{f'<div class="deep"><div class="deephead"><h2>{L.t("ch_deep")}</h2><button type="button" class="foldall" data-o="{L.t("ch_open_all")}" data-c="{L.t("ch_close_all")}">{L.t("ch_open_all")}</button></div><p class="note">{L.t("ch_deep_note")}</p>' + fold(deep) + "</div>" if deep else ""}
{_pn}
<section class="citeit"><p class="mailp">{L.t("report")} {MAIL}</p></section>
</article>
<aside><h3>{esc(pt)}</h3><ol>{"".join(f'<li class="{"cur " if g == c else ""}wj" data-c="zy.{g}"><a href="{P}{zy_zrel(g)}"><em>{esc(g.split("-")[-1] if "-" in g else "1")}</em>{esc(QW[g].get("章名", ""))}</a></li>' for g in same)}</ol></aside>
</main><i id="rc" data-c="zy.{c}" hidden></i>
<style>.zyk{{display:inline-block;margin:.9em .5em .2em 0;font-style:normal;font-size:13px;letter-spacing:.08em;color:var(--accent2);border:1px solid var(--line);border-radius:999px;padding:0 8px;line-height:1.7}}.yuanwen blockquote .ju.zz{{font-size:.82em;color:var(--muted,#6e6a60)}}.zytz{{font-size:14px;color:var(--muted,#6e6a60);margin:0 0 .8em;line-height:1.8}}.zytz b{{font-weight:normal;color:var(--accent2);margin-right:.6em}}.muted{{color:var(--muted,#6e6a60)}}@media (min-width:900px){{.yuanwen .yypane:has(.yyp ~ .yyp){{max-height:82vh;overflow-y:auto;position:sticky;top:12px}}}}</style>"""
    js = SHARE_JS + FOLD_JS + ZJ.ZJ_JS.replace("@IMG@", "做成分享图").replace("@TABS@", json.dumps([["bh", "白话"], ["zhu", "本义"]], ensure_ascii=False)).replace("@NONE@", "这一句下面朱熹没有出注。").replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + (ZJ.KJ_JS if 'class="zjkj"' in fig else "")
    zy_reg(L, P, "zy." + c, 64 + zs.index(c) + 1, f"周易 · {pt}{zh}", zm, rel, url, sents, b, f"《周易·{pt}》{zh} · {zm}")
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": f"周易 {pt}{zh} {zm}", "inLanguage": L.hreflang, "url": url, "author": {"@type": "Organization", "name": "一孔录", "url": DOMAIN}, "about": {"@type": "Book", "name": "周易"},
          "isBasedOn": {"@type": "Book", "name": "周易本义", "author": {"@type": "Person", "name": "朱熹"}}}
    write(rel, page(L, f"周易 {pt}{zh}（{zm}）｜原文、本义与白话｜一孔录{ZYX['pvt']}", f"《周易·{pt}》{zh}“{zm}”原文、宋本原页、朱熹本义与白话。", rel, body + js, ld, "pg-chapter pg-wj", og_img=ZYX.get("og"), head_extra=ZYX["noidx"], codes=ZYX["codes"]))
    if not zy_: print(f"  周易注音没上：{c} {ZJ.ZY_SKIP.get('周易' + c)}")

ZY_FU = {  # 11-22 周易英日版文字（外文只做英日）
    "en": {"book": "I Ching (Book of Changes)", "bkshort": "I Ching", "pt": {"上经": "Upper Canon", "下经": "Lower Canon", "系辞上传": "Great Commentary I", "系辞下传": "Great Commentary II", "说卦传": "Discussion of the Trigrams", "序卦传": "Sequence of the Hexagrams", "杂卦传": "Miscellaneous Notes"},
           "gsub": "Hexagrams {a}–{b} · {n} hexagrams", "zsub": "{n} chapters", "zsub1": "1 chapter", "gua": "Hexagram {n}", "ch": "{pt}, chapter {n}", "ch1": "{pt}",
           "no": "I Ching · {g} hexagrams and {z} chapters of commentary",
           "lead": "The I Ching in Zhu Xi's arrangement: {g} hexagrams in the Upper and Lower Canons, with the Tuan, Image and Wenyan commentaries printed under each hexagram as in the received text; the Great Commentary, the Discussion of the Trigrams, the Sequence and the Miscellaneous Notes follow as {z} chapters. Each page gives the original text beside the page of the base edition (the Song Xianchun-era Wu Ge printing of Zhu Xi's Original Meaning of the Zhouyi), with Yikonglu's own English translation following Zhu Xi's reading. Tap a sentence to see it framed on the page.",
           "bt": "I Ching: original text with English translation | Yikonglu", "bd": "The I Ching hexagram by hexagram: the original Chinese beside the Song-edition page, with Yikonglu's English translation following Zhu Xi.",
           "cap": "Original text from the Song Xianchun-era Wu Ge printing of Zhu Xi's Original Meaning of the Zhouyi (Zhonghua zaizao shanben facsimile). Tap a sentence to frame it on the page.",
           "tr": "Translated by Yikonglu, following Zhu Xi's reading.", "trh": "English translation", "aside_g": "{pt}", "wenyi": "",
           "k": {"卦辞": "Judgment", "彖": "Tuan Commentary", "大象": "Great Image", "小象": "Small Image", "文言": "Wenyan Commentary", "章旨": "Zhu Xi's chapter note", "传": ""},
           "yao": {"初": "in the first place", "二": "in the second place", "三": "in the third place", "四": "in the fourth place", "五": "in the fifth place", "上": "at the top", "九": "Nine", "六": "Six"}},
    "ja": {"book": "易経（周易）", "bkshort": "易経", "pt": {"上经": "上経", "下经": "下経", "系辞上传": "繋辞上伝", "系辞下传": "繋辞下伝", "说卦传": "説卦伝", "序卦传": "序卦伝", "杂卦传": "雑卦伝"},
           "gsub": "第{a}—{b}卦・{n} 卦", "zsub": "{n} 章", "zsub1": "1 章", "gua": "第{n}卦", "ch": "{pt} 第{n}章", "ch1": "{pt}",
           "no": "易経・{g} 卦と繋辞以下 {z} 章",
           "lead": "『易経』を朱熹『周易本義』の配列で掲載します。上経・下経の {g} 卦には、通行本どおり彖伝・象伝・文言伝を各卦の下に付し、繋辞伝・説卦伝・序卦伝・雑卦伝は {z} 章に分けます。各頁、原文と底本（宋咸淳呉革刻本『周易本義』）の原頁を並べ、朱熹の読みに沿った一孔録の日本語訳を付けます。原文の一句をタップすると、原頁のその句が枠で示されます。",
           "bt": "『易経』原文と日本語訳｜一孔録", "bd": "『易経』を一卦ずつ：原文と宋本の原頁を並べ、朱熹の読みに沿った一孔録の日本語訳を付す。",
           "cap": "原文は宋咸淳呉革刻本朱熹『周易本義』（中華再造善本）に拠る。一句をタップすると原頁に枠が出ます。",
           "tr": "一孔録訳。朱熹の読みに従う。", "trh": "日本語訳", "aside_g": "{pt}", "wenyi": "",
           "k": {"卦辞": "卦辞", "彖": "彖伝", "大象": "大象", "小象": "小象", "文言": "文言伝", "章旨": "朱熹の章旨", "传": ""}, "yao": {}}}
ZY_JA_GUA = "乾 坤 屯 蒙 需 訟 師 比 小畜 履 泰 否 同人 大有 謙 豫 随 蠱 臨 観 噬嗑 賁 剝 復 无妄 大畜 頤 大過 坎 離 咸 恒 遯 大壮 晋 明夷 家人 睽 蹇 解 損 益 夬 姤 萃 升 困 井 革 鼎 震 艮 漸 帰妹 豊 旅 巽 兌 渙 節 中孚 小過 既済 未済".split()

def zy_fl_gname(code, g, zj0):
    """卦名：英文用卦辞拼音（带声调，首字母大写；乾 Qián、谦 Qiān 才分得开），日文用日本汉字。"""
    if code == "ja": return ZY_JA_GUA[int(g) - 1]
    import unicodedata
    n = len(zj0.get("yw", "").split("：")[0])
    sy = zj0.get("py", "").split()[:n]
    return " ".join(x[:1].upper() + x[1:] for x in sy) or g

def zy_fl_yao(code, tag):
    """爻名：英文按“九/六＋位次”说；日文照原名。"""
    if code != "en": return tag
    Y = ZY_FU["en"]["yao"]
    if tag in ("用九", "用六"): return "All lines nine" if tag == "用九" else "All lines six"
    if len(tag) == 2:
        a, b = tag
        if a in "初上": return f"{Y[b]} {Y[a]}"
        if b in "九六": pass
        return f"{Y[a]} {Y[b]}"
    return tag

def build_zhouyi_fl(L, write, P):
    """11-22 《周易》英日版：书页篇卡、篇页、64 卦页、系辞以下 37 章页（原文＋宋本原页点句红框＋一孔录逐句译文），照孟子外文页。"""
    U = ZY_FU[L.code]; code = L.code
    J = lambda p: json.load(open(os.path.join(ZY_DIR, p), encoding="utf-8"))
    QW = J("_原文/周易原文-v1.json"); JL = J("zy_julie.json"); hb = J("_原页/半叶.json"); TR = ZY_TRI; PM = {k: v for k, v in J("篇目.json").items() if isinstance(v, dict)}
    img = (ZYC.get("img") or "/zhouyi/yb/"); urls = []
    gs = sorted((k for k in QW if k.isdigit()), key=int)
    zs = sorted((k for k in QW if not k.isdigit() and k.split("-")[0] in ZY_ZHUAN), key=lambda k: (list(ZY_ZHUAN).index(k.split("-")[0]), int(k.split("-")[1]) if "-" in k else 1))
    ZJ_ = {k: J(f"_逐句/{k}.json")["句"] for k in gs + zs}
    tr1 = lambda k, x: ((TR.get(k) or {}).get("逐句", {}).get(x["id"]) or {}).get(code, "")
    PN = lambda pt: U["pt"].get(pt, pt)
    gname = {g: zy_fl_gname(code, g, ZJ_[g][0]) for g in gs}
    def rel(k): return f"zhouyi/{k}.html" if k.isdigit() else zy_zrel(k)
    def num(k): return k.split("-")[1] if "-" in k else "1"
    def head(k):  # 章号一行
        if k.isdigit(): return U["gua"].format(n=k)
        pt = PN(QW[k]["篇"]); return U["ch"].format(pt=pt, n=num(k)) if "-" in k else U["ch1"].format(pt=pt)
    def ttl(k):
        if k.isdigit(): return f'{gname[k]} {chr(0x4DC0 + int(k) - 1)}'
        x = next(x for x in ZJ_[k] if x["kind"] != "章旨"); t = tr1(k, x)
        m = re.match(r"(.{8,60}?[.?!:;。？！：；])", t)
        return (m.group(1) if m else t[:60]).rstrip(".:;。：；") or head(k)
    def first(k):
        x = next(x for x in ZJ_[k] if x["kind"] != "章旨"); t = tr1(k, x)
        return t[:90] + ("…" if len(t) > 90 else "")
    def li(k): return f'<li class="wj" data-c="zy.{k}"><a href="{P}{rel(k)}"><em>{k if k.isdigit() else num(k)}</em><b>{esc(ttl(k))}</b><span><span>{esc(first(k))}</span></span></a></li>'
    items = []
    for pt in PM:
        if pt in ("上经", "下经"):
            ks = [g for g in gs if QW[g]["篇"] == pt]; sub = U["gsub"].format(a=ks[0], b=ks[-1], n=len(ks)) if ks else ""
        else:
            ks = [k for k in zs if QW[k]["篇"] == pt]; sub = U["zsub1"] if len(ks) == 1 else U["zsub"].format(n=len(ks))
        if ks: items.append((ZY_SLUG[pt], PN(pt), sub, '<ol class="toc">' + "".join(li(k) for k in ks) + "</ol>", ""))
    def zy_page(sl, nm, body):
        write(f"zhouyi/{sl}/index.html", page(L, f"{U['book']} · {nm} | 一孔录 Yikonglu", U["bd"], f"zhouyi/{sl}/", body, None, "pg-book", codes=ZY_CODES))
        urls.append(f"{DOMAIN}/{L.prefix}zhouyi/{sl}/")
    cover = mcv(P, "", True, "zhouyi", "周易")
    groups = pian_layer(L, P, write, urls, "zhouyi", U["book"], items, f"{P}zhouyi/1.html", zy_page, cover)
    body = f"""<div class="chhead bk"><div class="wrap">{cover}<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a></p>
<h1><span class="no">{esc(U["no"].format(g=len(gs), z=len(zs)))}</span>{esc(U["book"])}</h1></div></div>
<main class="wrap narrow"><p class="lead">{esc(U["lead"].format(g=len(gs), z=len(zs)))}</p>{groups}</main>"""
    write("zhouyi/index.html", page(L, U["bt"], U["bd"], "zhouyi/", body, {"@context": "https://schema.org", "@type": "Book", "name": U["book"], "url": f"{DOMAIN}/{L.prefix}zhouyi/", "inLanguage": L.hreflang}, "pg-book", og_img="og/tri/zy.book.jpg" if OG.available() else None, codes=ZY_CODES))
    urls.append(f"{DOMAIN}/{L.prefix}zhouyi/")
    def kind_lab(x):
        k = x["kind"]
        if k == "爻辞": return zy_fl_yao(code, x.get("tag", ""))
        if k == "传": return ""
        return U["k"].get(k, k)
    seq = gs + zs
    for i, k in enumerate(seq):
        zj = ZJ_[k]; jl = JL.get(k) or []; qw = QW[k]; pt = qw["篇"]; url = f"{DOMAIN}/{L.prefix}{rel(k)}"
        ju_html, last, trh = "", None, ""
        for j, x in enumerate(zj, 1):
            lab = kind_lab(x)
            if x["kind"] == "文言" and x.get("节名") and code == "ja": lab = "文言伝・" + __import__("opencc").OpenCC("s2t").convert(x["节名"].replace("文言", ""))
            if lab != last and x["kind"] != "小象" and lab: ju_html += ("<br>" if j > 1 else "") + f'<em class="zyk">{esc(lab)}</em>'
            if x["kind"] == "章旨" and lab != last: pass
            last = lab if x["kind"] != "小象" else last
            ju_html += f'<span class="ju{" zz" if x["kind"] == "章旨" else ""}" id="s{j}" data-n="{j}" tabindex="0">{esc(x["yw"])}</span>'
        # 逐句译文：按经、彖、象、爻、文言分组列出；小象接在本爻下
        grp, cur = [], None
        for j, x in enumerate(zj, 1):
            lab = kind_lab(x) if x["kind"] != "小象" else (U["k"]["小象"])
            key_ = lab if x["kind"] != "小象" else (cur[0] if cur else lab)
            t = tr1(k, x)
            if x["kind"] == "小象" and cur: cur[1].append((j, t, U["k"]["小象"])); continue
            if not cur or cur[0] != key_ or x["kind"] == "爻辞": cur = [key_, []]; grp.append(cur)
            cur[1].append((j, t, ""))
        for lab, rows in grp:
            trh += (f'<h3 class="zytrh">{esc(lab)}</h3>' if lab else "") + "".join(f'<p class="rend" data-n="{j}">' + (f'<small class="zysx">{esc(sx)}</small> ' if sx else "") + f'{esc(t)}</p>' for j, t, sx in rows if t)
        used = list(dict.fromkeys(h for bx in jl for h, _ in bx))
        def hl(h): return "".join(f'<polygon class="hl" data-s="{n}" points="{" ".join(f"{a},{b}" for a, b in poly)}"/>' for n, bx in enumerate(jl, 1) for h_, polys in bx if h_ == h for poly in polys)
        pane = "".join(f'<a class="yyp" href="{img}{h}.webp" target="_blank" data-p="{h}"><svg viewBox="0 0 {hb[h]["W"]} {hb[h]["H"]}" role="img" aria-label="{esc(hb[h]["name"])}"><image href="{img}{h}.webp" width="{hb[h]["W"]}" height="{hb[h]["H"]}"/>{hl(h)}</svg><span>{esc(hb[h]["name"])}</span></a>' for h in used if h in hb) if len(jl) == len(zj) else ""
        bq = f'<blockquote lang="zh-Hant" data-src="{esc(head(k))} · 一孔录 Yikonglu" data-url="{url}" data-short="" data-sep=", " data-reads="[]" data-rl="" data-hj="{{}}">'
        fig = (f'<figure class="yuanwen dz nocard{"" if pane else " nopane"}"><div class="dzgrid"><div>{bq}{ju_html}</blockquote><figcaption>{esc(U["cap"])}</figcaption></div>'
               + (f'<div class="yypane">{pane}</div>' if pane else "") + '</div></figure>')
        trsec = f'<section class="sec zytr"><h2>{esc(U["trh"])}</h2>{trh}<p class="note">{esc(U["tr"])}</p></section>' if trh else ""
        sib = [x for x in seq if QW[x]["篇"] == pt]
        pv, nx = (seq[i - 1] if i else None), (seq[i + 1] if i + 1 < len(seq) else None)
        pn = "".join(f'<a class="pncard {cl}" href="{P}{rel(x)}"><small>{L.t(lb)}</small><b>{esc(head(x))}　{esc(ttl(x))}</b></a>' if x else "<span></span>" for x, lb, cl in ((pv, "prev", "prev"), (nx, "next", "next")))
        side = "".join(f'<li class="{"cur " if x == k else ""}wj" data-c="zy.{x}"><a href="{P}{rel(x)}"><em>{x if x.isdigit() else num(x)}</em>{esc(ttl(x)) if x.isdigit() else esc(ttl(x))[:40]}</a></li>' for x in sib)
        tr_all = " ".join(tr1(k, x) for x in zj if x["kind"] != "章旨")
        body = f"""<div class="chhead bk"><div class="wrap">{mcv(P, "", False, "zhouyi", "周易")}
<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}zhouyi/">{esc(U["book"])}</a> › <a href="{P}zhouyi/{ZY_SLUG.get(pt, "")}/">{esc(PN(pt))}</a></p>
<h1><span class="no">{esc(head(k))} · {esc(PN(pt))}</span>{esc(ttl(k))}</h1>
</div></div>
<main class="wrap chapter">
<article>
{fig}
{trsec}
<section class="video soon"><h2><i>▶</i>{L.t("video")}</h2><p class="vlinks">{L.t("wj_vid")}<a href="https://www.youtube.com/@yikonglu" target="_blank" rel="noopener">YouTube</a><a href="https://space.bilibili.com/18385461" target="_blank" rel="noopener">{"ビリビリ" if code == "ja" else "Bilibili"}</a></p></section>
<div class="chacts">{done_html(L, "zy." + k)}{share_html(L, "zy." + k, url, head(k), ttl(k), zj[0]["yw"] if zj else "", "", tr1(k, zj[0]) if zj else "", ZY_SH)}</div>
<section class="citeit"><p class="mailp">{L.t("report")} {MAIL}</p></section>
<nav class="pn">{pn}</nav>
</article>
<aside><h3>{esc(PN(pt))}</h3><ol>{side}</ol></aside>
</main><i id="rc" data-c="zy.{k}" hidden></i>
<style>.zyk{{display:inline-block;margin:.9em .5em .2em 0;font-style:normal;font-size:13px;letter-spacing:.04em;color:var(--accent2);border:1px solid var(--line);border-radius:999px;padding:0 8px;line-height:1.7}}.yuanwen blockquote .zyk:first-child{{margin-top:0}}.yuanwen .ju.zz{{color:var(--mute)}}.zytr h3.zytrh{{font-size:15px;margin:1.1em 0 .3em;color:var(--accent2)}}.zytr .zysx{{color:var(--mute);margin-right:.3em}}@media (min-width:900px){{.yuanwen .yypane:has(.yyp ~ .yyp){{max-height:82vh;overflow-y:auto;position:sticky;top:12px}}}}</style>"""
        js = SHARE_JS + JU_JS.replace("@HJH@", L.t("hj_h")).replace("@HJ@", "<ul></ul>").replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + ZJ.HL_JS
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": f"{head(k)} {ttl(k)}", "inLanguage": L.hreflang, "url": url, "author": {"@type": "Organization", "name": "一孔录 Yikonglu", "url": DOMAIN}, "about": {"@type": "Book", "name": U["bkshort"]}}
        desc = (tr_all[:150] + "…") if len(tr_all) > 150 else tr_all
        write(rel(k), page(L, f"{U['bkshort']} · {head(k)} · {ttl(k)} | 一孔录 Yikonglu", desc, rel(k), body + js, ld, "pg-chapter pg-wj", og_img=f"og/tri/zy.{k}.jpg" if OG.available() else None, codes=ZY_CODES))
        urls.append(url)
    print(f"周易（{code}）：{len(gs)} 卦、传 {len(zs)} 章")
    return urls

def build_mengzi_fl(L, write, P):
    """11-19 孟子英日版（主人：外文只做英日）：书页篇卡、篇页、章页（原文＋原页点句红框＋一孔录译文），照道德经外文页。"""
    U = MZ_FU[L.code]; qw, cfg, urls, tri = MZ["qw"], MZ["cfg"], [], MZ["tri"]
    _t2s = __import__("fanjian").t2s
    is_open = bool(cfg.get("open")); img = cfg.get("img", "")
    NOIDX = "" if is_open else '<meta name="robots" content="noindex,follow">'
    key = lambda c: tuple(map(int, c.split("."))); cs = sorted(qw, key=key)
    pians = [(k, v) for k, v in MZ["pm"].items() if not k.startswith("_")]
    pian_of = {c: k for k, v in pians for c in cs if key(v["起"]) <= key(c) <= key(v["止"])}
    rel_of = lambda c: f"mengzi/{c}.html"
    tr_of = lambda c: (tri.get(c) or {}).get(L.code, "")
    def ttl_of(c):
        t = tr_of(c); m = re.match(r"(.{8,60}?[.?!:;。？！：；])", t)
        return (m.group(1) if m else t[:60]).rstrip(".:;。：；") or f"{U['ch'].format(c=c)}"
    def sents_of(c):
        rows = (MZ["zj"].get(c) or {}).get("句") or []; out = []
        for r in rows:
            if out and not out[-1]["zhu"] and not re.search(r"[。！？”’：；]$", out[-1]["yw"]): out[-1] = {"yw": out[-1]["yw"] + r["yw"], "zhu": list(r.get("zhu") or [])}
            else: out.append({"yw": r["yw"], "zhu": list(r.get("zhu") or [])})
        return out if "".join(x["yw"] for x in out) == qw[c]["text"] else [{"yw": qw[c]["text"], "zhu": []}]
    PN = lambda k: U["pt"].get(k, k)
    def li(c):
        t = tr_of(c)
        return f'<li class="wj" data-c="mz.{c}"><a href="{P}{rel_of(c)}"><em>{c}</em><b>{esc(ttl_of(c))}</b><span><span>{esc(t[:90] + ("…" if len(t) > 90 else ""))}</span></span></a></li>'
    def mz_page(sl, nm, body):
        write(f"mengzi/{sl}/index.html", page(L, f"{U['book']} · {nm} | 一孔录 Yikonglu", U["bd"], f"mengzi/{sl}/", body, None, "pg-book", head_extra=NOIDX, codes=MZ_CODES()))
        if is_open: urls.append(f"{DOMAIN}/{L.prefix}mengzi/{sl}/")
    groups = pian_layer(L, P, write, urls, "mengzi", U["book"], [(MZ_SLUG[k], PN(k), U["juan"].format(n=i + 1, m=v["章数"]), '<ol class="toc">' + "".join(li(c) for c in cs if pian_of[c] == k) + "</ol>", "") for i, (k, v) in enumerate(pians)],
                        f"{P}{rel_of(cs[0])}", mz_page, mcv(P, "", True, "mengzi", "孟子"))
    body = f"""<div class="chhead bk"><div class="wrap">{mcv(P, "", True, "mengzi", "孟子")}<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a></p>
<h1><span class="no">{esc(U["no"].format(n=len(cs)))}</span>{esc(U["book"])}</h1></div></div>
<main class="wrap narrow"><p class="lead">{esc(U["lead"].format(n=len(cs)))}</p>{groups}</main>"""
    write("mengzi/index.html", page(L, U["bt"], U["bd"], "mengzi/", body, {"@context": "https://schema.org", "@type": "Book", "name": U["book"], "url": f"{DOMAIN}/{L.prefix}mengzi/", "inLanguage": L.hreflang}, "pg-book", head_extra=NOIDX, codes=MZ_CODES()))
    if is_open: urls.append(f"{DOMAIN}/{L.prefix}mengzi/")
    for k, c in enumerate(cs):
        q = qw[c]; text = q["text"]; pt = pian_of[c]; url = f"{DOMAIN}/{L.prefix}{rel_of(c)}"
        _p, _n = (int(v) for v in c.split(".")); bk_share_x("mz." + c, k + 1, _p, _n)
        TRI_TXT.setdefault("mz." + c, {"h": f"《孟子》{c} · Mencius {c} · 孟子 {c}", "y": text, "en": (MZ["tri"].get(c) or {}).get("en", ""), "ja": (MZ["tri"].get(c) or {}).get("ja", "")})
        sents = [x["yw"] for x in sents_of(c)]; pgs = [int(x) for x in (q.get("pages") or [])]
        jl = MZ["jl"].get(c) if len(MZ["jl"].get(c) or []) == len(sents) else []
        hlr = lambda pp: "".join(f'<rect class="hl" data-s="{i}" x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="6"/>' for i, bx in enumerate(jl, 1) for (p_, x0, y0, x1, y1) in bx if p_ == pp)
        pane = "".join(f'<a class="yyp" href="{img}p{x:03d}.jpg" target="_blank" data-p="p{x:03d}"><svg viewBox="0 0 {MZ["pages"][f"p{x:03d}"][0]} {MZ["pages"][f"p{x:03d}"][1]}" role="img" aria-label="p. {x}"><image href="{img}p{x:03d}.jpg" width="{MZ["pages"][f"p{x:03d}"][0]}" height="{MZ["pages"][f"p{x:03d}"][1]}"/>{hlr(f"p{x:03d}")}</svg><span>p. {x}</span></a>'
                       for x in pgs if img and f"p{x:03d}" in MZ["pages"])
        bq = f'<blockquote lang="zh-Hant" data-src="{esc(U["ch"].format(c=c))} · 一孔录 Yikonglu" data-url="{url}" data-short="" data-sep=", " data-reads="[]" data-rl="" data-hj="{{}}">'
        ju_html = "".join(f'<span class="ju" id="s{j}" data-n="{j}" tabindex="0">{esc(x)}</span>' for j, x in enumerate(sents, 1))
        tr = tr_of(c)
        rend = f'<p class="rend">{esc(tr)}</p><figcaption>{esc(U["tr"])}</figcaption>' if tr else ""
        if L.code == "en" and MZ["legge"].get(c):  # 11-19 照论语英文页：Legge 1861 对照，默认收起
            rend += ('<details class="legge"><summary>Compare: James Legge&#39;s translation (1861)</summary>' + "".join(f"<p>{esc(_sq(x))}</p>" for x in MZ["legge"][c])
                     + '<p class="note">James Legge, <i>The Works of Mencius</i>, in <i>The Chinese Classics</i>, vol. II (1861). Public domain; text collated from scans and proofread. Legge mostly follows Zhu Xi; where his wording and ours differ, the Chinese text and the base-edition page decide.</p></details>')
        cap = U["cap"].format(p=", ".join(str(x) for x in pgs))
        fig = (f'<figure class="yuanwen dz nocard{"" if pane else " nopane"}"><div class="dzgrid"><div>{bq}{ju_html}</blockquote>{langdu_html(L.code, c, "mengzi")}<figcaption>{esc(cap)}</figcaption>{rend}</div>'
               + (f'<div class="yypane">{pane}</div>' if pane else "") + '</div></figure>')
        prev_c = cs[k-1] if k > 0 else None; next_c = cs[k+1] if k+1 < len(cs) else None
        pn = "".join(f'<a class="pncard {cl}" href="{P}{rel_of(cc)}"><small>{L.t(lb)}</small><b>{cc}　{esc(ttl_of(cc))}</b></a>' if cc else "<span></span>" for cc, lb, cl in ((prev_c, "prev", "prev"), (next_c, "next", "next")))
        side = "".join(f'<li class="{"cur" if x == c else ""} wj" data-c="mz.{x}"><a href="{P}{rel_of(x)}"><em>{x}</em>{esc(ttl_of(x))}</a></li>' for x in cs if pian_of[x] == pt)
        body = f"""<div class="chhead bk"><div class="wrap">{mcv(P, "", False, "mengzi", "孟子")}
<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}mengzi/">{esc(U["book"])}</a> › <a href="{P}mengzi/{MZ_SLUG.get(pt, "")}/">{esc(PN(pt))}</a></p>
<h1><span class="no">{esc(U["ch"].format(c=c))} · {esc(PN(pt))}</span>{esc(ttl_of(c))}</h1>
</div></div>
<main class="wrap chapter">
<article>
{fig}
{(lambda a: f'<section class="gist ykan"><h2>{L.t("ch_gist")}</h2><p lang="zh-Hans"><b class="anlab">一孔之见：</b>{quotes(a)}</p><p class="note">{L.t("wj_an_note")}</p></section>' if a else "")((MZ["jd"].get(c) or {}).get("一孔之见", ""))}
{(lambda b: f'<section class="sec sec-白"><h2><i>白</i>{L.t("baihua")}</h2><p lang="zh-Hans">{esc(b)}</p></section>' if b else "")((MZ["bh"].get(c) or {}).get("text", ""))}
<section class="video soon"><h2><i>▶</i>{L.t("video")}</h2><p class="vlinks">{L.t("wj_vid")}<a href="https://www.youtube.com/@yikonglu" target="_blank" rel="noopener">YouTube</a><a href="https://space.bilibili.com/18385461" target="_blank" rel="noopener">{"ビリビリ" if L.code == "ja" else "Bilibili"}</a></p></section>
<div class="chacts">{done_html(L, "mz." + c)}{share_html(L, "mz." + c, url, U["ch"].format(c=c), ttl_of(c), text, "", tr, MZ_SH)}</div>
<section class="citeit"><p class="mailp">{L.t("report")} {MAIL}</p></section>
<nav class="pn">{pn}</nav>
</article>
<aside><h3>{esc(PN(pt))}</h3><ol>{side}</ol></aside>
</main><i id="rc" data-c="mz.{c}" hidden></i>"""
        js = SHARE_JS + JU_JS.replace("@HJH@", L.t("hj_h")).replace("@HJ@", "<ul></ul>").replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + ZJ.HL_JS
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": f"{U['ch'].format(c=c)} {ttl_of(c)}", "inLanguage": L.hreflang, "url": url, "author": {"@type": "Organization", "name": "一孔录 Yikonglu", "url": DOMAIN}}
        write(rel_of(c), page(L, f"{U['ch'].format(c=c)} · {ttl_of(c)} | 一孔录 Yikonglu", (tr[:150] + "…") if len(tr) > 150 else tr, rel_of(c), body + js, ld, "pg-chapter pg-wj",
                              og_img=OG.make3("mz." + c, f"《孟子·{_t2s(pt)}》{c} · Mencius {c} · 孟子 {c}", _t2s(text), (tri.get(c) or {}).get("en", ""), (tri.get(c) or {}).get("ja", ""), "逐字读经典原文"), head_extra=NOIDX, codes=MZ_CODES()))
        if is_open: urls.append(url)
    return urls

def build_szj(L, write, P, S_IDX=None):
    """三字经：书页（六卷三十九讲）＋各讲页。简繁（繁体页由整页转繁）＋英日（SZJ_TR，原文繁体、逐组译文、原页点组亮框）。每组十二字一“句”，点组看白话（中文小卡）或亮框（外文）。"""
    F = not L.code.startswith("zh"); TR = SZJ_TR.get(L.code) or {}; SU = SZJ_UI.get(L.code, {})
    if not SZJ or (F and not TR): return []
    T2S = __import__("opencc").OpenCC("s2t") if F else None
    Y = (lambda x: T2S.convert(x)) if F else (lambda x: x)
    urls = []; rel_of = lambda n: f"sanzijing/{n}.html"; JS = [j for j in SZJ]
    jt_of = lambda j: TR["jt"].get(j["jt"], j["jt"]) if F else j["jt"]
    name_of = lambda j: TR["name"].get(str(j["n"]), j["name"]) if F else j["name"]
    juan_of = lambda j: (SU["juan"].format(j=(CNUM(SZJ_JUAN[j["juan"]]) if L.code == "ja" and j["juan"] in SZJ_JUAN else SZJ_JUAN.get(j["juan"], j["juan"]))) + (" · " if L.code == "en" else "・") + jt_of(j)) if F else f'{j["juan"]} {j["jt"]}'
    lec_of = lambda n: SU["lec"].format(n=n) if F else f"第{CNUM(n)}讲"
    def li(j):
        if F:
            t = " ".join(TR["g"].get(str(g[0]), "") for g in j["groups"]) or TR["sum"].get(str(j["n"]), "")
            sn = esc(t[:70] + ("…" if len(t) > 70 else ""))
        else:
            t = "".join(g[1] for g in j["groups"])
            sn = esc(t[:36] + ("……" if len(t) > 36 else "")) if t else esc(j["sum"][:36] + "……")
        return f'<li class="wj" data-c="{j["n"]}"><a href="{P}{rel_of(j["n"])}"><em>{j["n"]}</em><b>{esc(name_of(j))}</b><span><i class="wjtag">{L.t("toc_wj")}</i><span>{sn}</span></span></a></li>'
    juans = []
    for j in JS:
        if not juans or juans[-1][0] != j["juan"]: juans.append((j["juan"], j["jt"], []))
        juans[-1][2].append(j)
    def szj_page(sl, nm, body):
        write(f"sanzijing/{sl}/index.html", page(L, (f"{SU['book']} · {nm} | 一孔录 Yikonglu" if F else f"《三字经》{nm}｜全文、白话与朗读｜一孔录"), (SU["bd"] if F else f"《三字经》{nm}各讲原文、逐组白话与朗读，附王相训诂本原页。"), f"sanzijing/{sl}/", body, None, "pg-book", codes=SZJ_CODES))
        urls.append(f"{DOMAIN}/{L.prefix}sanzijing/{sl}/")
    groups = pian_layer(L, P, write, urls, "sanzijing", SU["book"] if F else "三字经", [(f"juan-{SZJ_JUAN[jn]}", (SU["juan"].format(j=(CNUM(SZJ_JUAN[jn]) if L.code == "ja" else SZJ_JUAN[jn])) + " · " + jt_of(js[0])) if F else f"{jn} · {jt}",
        (SU["lec"].format(n=js[0]["n"]) + (f" – {js[-1]['n']}" if len(js) > 1 else "")) if F else (f"第 {js[0]['n']}—{js[-1]['n']} 讲" if len(js) > 1 else f"第 {js[0]['n']} 讲"), f'<ol class="toc">{"".join(li(j) for j in js)}</ol>', "") for jn, jt, js in juans], f"{P}{rel_of(JS[0]['n'])}", szj_page, mcv(P, "", True, "sanzijing", "三字经"))
    pdf = os.path.exists(os.path.join(HERE, "root", "duben", "sanzijing-fuqin.pdf"))
    lead = SU["lead"] if F else ("《三字经》一千二百字，一百零一组，按一孔录《三字经·父亲讲义》分六卷三十九讲，每周一讲，一年读完。每讲有原文、逐组白话和朗读。"
            "底本是清王相《三字经训诂》（1831 年和刻本），原文逐句核对过，每讲附这个本子的原页，点一组就在原页上框出来。王相本没有的十一组（五色、五味、五臭、四声，以及辽金元明清到民国七组）据后出通行本补，页内都标了“补”。" + (f'讲义全本可在<a href="{P}duben/">读本</a>下载。' if pdf else ""))
    bname = SU["book"] if F else "三字经"
    body = f"""<div class="chhead bk"><div class="wrap">{mcv(P, "", True, "sanzijing", "三字经")}<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a></p>
<h1><span class="no">{SZJ_PROG.get(L.code, SZJ_PROG["en"]).format(n=len(JS)) if F else "《三字经》 · 六卷三十九讲 · 一百零一组"}</span>{esc(bname)}</h1></div></div>
<main class="wrap narrow"><p class="lead">{lead}</p>{"" if F else XCX.line(P)}{groups}</main>"""
    ld = {"@context": "https://schema.org", "@type": "Book", "name": bname, "url": f"{DOMAIN}/{L.prefix}sanzijing/", "inLanguage": L.hreflang}
    write("sanzijing/index.html", page(L, SU["bt"] if F else "《三字经》全文、白话与朗读｜三十九讲｜一孔录", SU["bd"] if F else "《三字经》全文分三十九讲，底本王相《三字经训诂》（1831 年和刻本），逐组白话直译，附底本原页与原文朗读。", "sanzijing/", body, ld, "pg-book", codes=SZJ_CODES)); urls.append(f"{DOMAIN}/{L.prefix}sanzijing/")
    SH = {"bk": "三字经", "tot": len(JS), "src": "王相《三字经训诂》（1831 年和刻本）", "src2": "王相《三字经训诂》（1831 年和刻本）", "pf": "szj."}
    for k, j in enumerate(JS):
        n = j["n"]; url = f"{DOMAIN}/{L.prefix}{rel_of(n)}"; gs = j["groups"]; text = "".join(g[1] for g in gs)
        jd = {} if F else SZJ_JD.get(int(n), {})
        if jd.get("白话"): gs = [(g[0], g[1], jd["白话"].get(str(g[0])) or g[2], *g[3:]) for g in gs]  # 核定白话盖过初稿
        _zz = jd.get("逐组注") or {}
        jtag = SU["prog"].format(jt=juan_of(j), n=n, k=len(gs)) if F else f'三字经 {n} · {j["juan"]} {j["jt"]}'
        cite_src = (f"Three Character Classic, lecture {n}, 一孔录 Yikonglu" if L.code == "en" else f"『三字経』第{n}講、一孔録") if F else f"三字经 {n} · 一孔录"
        trs = [TR["g"].get(str(g[0]), "") for g in gs] if F else []
        tr_all = " ".join(x for x in trs if x)
        jl = SZJ_JL["jl"].get(str(n), {})
        kj_, jbox = szj_kj(n, gs, Y) if (gs and not F) else (None, None)
        if jbox: jl = {**jl, **jbox}  # 11-19 组框改用逐字框并出的框（旧组框有 17 列横偏）
        rect = lambda pg: "".join(f'<rect class="hl" data-s="{i}" x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="6"/>' for i, g in enumerate(gs, 1) for (p_, x0, y0, x1, y1) in jl.get(str(g[0]), []) if p_ == pg)
        pgs = sorted({b[0] for v in jl.values() for b in v if b[0] in SZJ_JL["pages"]})
        plab = SU["pane"] if F else "原页"
        pane = "".join(f'<a class="yyp" href="{SZJ_IMG}{pg}.jpg" target="_blank" data-p="{pg}"><svg viewBox="0 0 {SZJ_JL["pages"][pg][0]} {SZJ_JL["pages"][pg][1]}" role="img" aria-label="{"Wang Xiang, Sanzijing xungu, page" if L.code == "en" else ("王相『三字経訓詁』" if F else "王相《三字经训诂》原页")} {int(pg[1:])}"><image href="{SZJ_IMG}{pg}.jpg" width="{SZJ_JL["pages"][pg][0]}" height="{SZJ_JL["pages"][pg][1]}"/>{rect(pg)}</svg><span>{plab} {int(pg[1:])}</span></a>' for pg in pgs)
        no = [i for i, g in enumerate(gs, 1) if g[0] in SZJ_WX_NO]
        has_yw = any(g[0] in SZJ_YW and g[0] not in SZJ_WX_NO for g in gs)
        if F and not pane and gs: cap = SU["cap_nopane"]
        elif F: cap = SU["cap"] + (SU["cap_no"] if no else "") + (SU["cap_yw"] if has_yw else "")
        elif not pane and gs: cap = "原文据后出通行本补。这一讲各组，底本王相《三字经训诂》（1831 年和刻本）都没有，所以不附原页；说明见下方“与王相本对照”。"
        else: cap = ("原文据王相《三字经训诂》（1831 年和刻本）；已逐句核对，右边是这个本子的原页，点一组，原页上框出这一组。"
               + (f"标“补”的{len(no)}组王相本没有，据后出通行本补。" if no else "") + ("异文见下方“与王相本对照”。" if has_yw else ""))
        ywd = TR.get("yw", {}) if F else {str(x): v for x, v in SZJ_YW.items()}
        yw_html = "".join(f'<p><b>{esc(SU["grp_n"].format(g=g[0]) if F else f"第 {g[0]} 组")}　<span lang="{"zh-Hant" if F else "zh-Hans"}">{esc(Y(g[1]))}</span></b><br>{esc(ywd[str(g[0])])}</p>' for g in gs if str(g[0]) in ywd)
        yw_html = f'<section class="sec szjyw"><h2>{esc(SU["yw_h"] if F else "与王相本对照")}</h2>{yw_html}</section>' if yw_html else ""
        bq = f'<blockquote lang="{"zh-Hant" if F else "zh-Hans"}" data-src="{esc(cite_src)}" data-url="{url}" data-short="{"" if F else f"yikonglu.com/sanzijing/{n}"}" data-sep="{", " if F else "，"}" data-reads="[]" data-rl="" data-hj="{{}}">'
        zy_ = None
        rows = [{"bh": g[2], "hj": [], "zhu": [[x[0], (f"王相本 {x[1]}" if re.fullmatch(r"p\d{3}(?:—p\d{3})?", x[1] or "") else x[1] or "")] for x in _zz.get(str(g[0]), [])]} for g in gs]
        NO_T = {"en": "Not in Wang Xiang's edition; taken from later popular editions", "ja": "王相本になく、通行本によって補った組"}.get(L.code, "王相本无此组，据通行本补")
        if gs:
            ju_html = "".join(f'<span class="ju{" wxno" if g[0] in SZJ_WX_NO else ""}" id="s{i}" data-n="{i}" tabindex="0"{f" title={chr(34)}{NO_T}{chr(34)}" if g[0] in SZJ_WX_NO else ""}>{esc(Y(g[1]))}</span>' + ("" if F else f'<span class="yi" hidden>{esc(g[2])}</span>') for i, g in enumerate(gs, 1))
            if F:
                fig = (f'<figure class="yuanwen dz nocard{"" if pane else " nopane"}"><div class="dzgrid"><div>{bq}{ju_html}</blockquote>{langdu_html(L.code, str(n), "sanzijing")}<figcaption>{esc(cap)}</figcaption></div>'
                       + (f'<div class="yypane">{pane}</div>' if pane else "") + '</div></figure>')
                bh_html = (f'<section class="sec sec-白"><h2><i>{"Tr" if L.code == "en" else "訳"}</i>{esc(SU["tr_h"])}</h2>'
                           + "".join(f'<p><b lang="zh-Hant">{esc(Y(g[1]))}</b><br>{esc(t)}</p>' for g, t in zip(gs, trs) if t) + f'<p class="note">{esc(SU["tr_note"])}</p></section>')
            else:
                zy_ = ZJ.zhuyin_book("三字经", n, [g[1] for g in gs])  # 11-18 注音卡（同论语“注”按钮）
                ld_btn = langdu_btn(L.code, str(n), "sanzijing") if str(n) in LANGDU_SZJ else ""
                fig = (f'<figure class="yuanwen dz{"" if pane else " nopane"}"><div class="dztools"><span class="prog">{jtag} · {len(gs)} 组</span><button type="button" class="yibtn" aria-pressed="false" title="每组下面显示白话">译</button>{ld_btn}</div>'
                       f'<div class="dzgrid"><div>{bq}{ju_html}</blockquote><figcaption>{cap}</figcaption></div>' + (f'<div class="yypane">{pane}</div>' if pane else "") + '</div>'
                       f'<script type="application/json" class="zjdata">{json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")}</script>{zy_tag(zy_)}{kj_ or ""}</figure>')
                bh_html = (f'<section class="sec sec-白"><h2><i>白</i>{L.t("baihua")}：“{esc(gs[0][1].split("，")[0] + "，" + gs[0][1].split("，")[1])}”是什么意思</h2>'
                           + "".join(f'<p lang="zh-Hans"><b>{esc(g[1])}</b><br>{esc(g[2])}</p>' for g in gs) + '</section>')
        else:
            fig = f'<p class="note">{esc(SU["none"]) if F else "这一讲不讲新原文。"}</p>'; bh_html = ""
        sm = TR["sum"].get(str(n), "") if F else j["sum"]
        if F: jy = f'<section class="gist ykan"><h2>{esc(SU["jy_h"])}</h2><p>{esc(sm)}</p><p class="note">{esc(SU["jy_note"])}</p></section>' if sm else ""
        else: jy = (f'<section class="gist ykan"><h2>父亲讲义里的这一讲</h2><p>{esc(sm)}</p>'
              + (f'<p class="note">摘自一孔录《三字经·父亲讲义》，全本见<a href="{P}duben/">读本</a>。</p>' if pdf else '<p class="note">摘自一孔录《三字经·父亲讲义》。</p>') + "</section>") if sm else ""
        vid = (f'<section class="video soon"><h2><i>{"▶" if F else "看"}</i>{L.t("video")}</h2><p class="vlinks">{L.t("wj_vid")}'
               f'<a href="https://www.youtube.com/@yikonglu" target="_blank" rel="noopener">YouTube</a><a href="https://space.bilibili.com/18385461" target="_blank" rel="noopener">{SU["bili"] if F else "哔哩哔哩"}</a></p></section>')
        prev_j = JS[k-1] if k > 0 else None; next_j = JS[k+1] if k+1 < len(JS) else None
        pn = "".join(f'<a class="pncard {cl}" href="{P}{rel_of(jj["n"])}"><small>{L.t(lb)}</small><b>{lec_of(jj["n"])}　{esc(name_of(jj))}</b></a>' if jj else "<span></span>" for jj, lb, cl in ((prev_j, "prev", "prev"), (next_j, "next", "next")))
        side = "".join(f'<li class="{"cur" if jj["n"] == n else ""} wj" data-c="{jj["n"]}"><a href="{P}{rel_of(jj["n"])}"><em>{jj["n"]}</em>{esc(name_of(jj))}</a></li>' for jj in JS if jj["juan"] == j["juan"])
        tre = " ".join((SZJ_TR.get("en") or {}).get("g", {}).get(str(g[0]), "") for g in gs).strip()
        trj = "".join((SZJ_TR.get("ja") or {}).get("g", {}).get(str(g[0]), "") for g in gs)
        LIVE_A.setdefault(L.code, {})[f"szj.{n}"] = [f"{bname} · {name_of(j)}", rel_of(n)]
        bk_share_x(f"szj.{n}", int(n), 0, int(n))
        TRI_TXT[f"szj.{n}"] = {"h": f"《三字经》第{CNUM(n)}讲 · Three Character Classic {n} · 三字経 第{n}講", "y": text, "en": tre, "ja": trj}
        head_t = SU["lec"].format(n=n) if F else f"三字经 {n}"
        share = share_html(L, f"szj.{n}", url, f'{bname} · {head_t}' if F else head_t, name_of(j), Y(text) if F else text, "" if F else j["sum"][:60], tr_all if F else "", SH) if gs else ""
        crumb_j = juan_of(j)
        _du, _jdr = ("", "") if F else du_up(szj_jd_html(jd, L.code == "zh-Hant"), "这一讲讲什么")
        body = f"""<div class="chhead bk"><div class="wrap">{mcv(P, "", False, "sanzijing", "三字经")}
<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}sanzijing/">{esc(bname)}</a> › <a href="{P}sanzijing/juan-{SZJ_JUAN.get(j["juan"], 1)}/">{esc(crumb_j)}</a></p>
<h1><span class="no">{esc(jtag)} · <em class="wjtag">{L.t("wj_tag")}</em></span>{esc(name_of(j))}</h1>
</div></div>
<main class="wrap chapter">
<article>

{fig}
{bh_html}
{_du or (f'<section class="gist ykan"><h2>这一讲讲什么</h2><p>{quotes(jd["落点"])}</p></section>' if jd.get("落点") else "")}
{jy}
{vid}
<div class="chacts">{done_html(L, f"szj.{n}")}{share}</div>
{"" if F or not next_j else f'<a class="nextread" href="{P}{rel_of(next_j["n"])}">接着读下一讲：{lec_of(next_j["n"])}　{esc(name_of(next_j))} ›</a>'}
{"" if F else lyhj_html([r for r in SZJ_LYHJ if r["jiang"] == n], P)}
{yw_html if F else ((f'<div class="deep"><div class="deephead"><h2>{L.t("ch_deep")}</h2><button type="button" class="foldall" data-o="{L.t("ch_open_all")}" data-c="{L.t("ch_close_all")}">{L.t("ch_open_all")}</button></div><p class="note">{L.t("ch_deep_note")}</p>' + fold((ZJ.zy_section(n, [Y(g[1]) for g in gs], zy_, rows, esc, ZY_NOTE) if zy_ else "") + yw_html + _jdr) + "</div>") if (yw_html or _jdr or zy_) else "")}
<section class="citeit"><p class="mailp">{L.t("report")} {MAIL}</p></section>
<nav class="pn">{pn}</nav>
</article>
<aside><h3>{esc(crumb_j)}</h3><ol>{side}</ol></aside>
</main><i id="rc" data-c="szj.{n}" hidden></i><script type="application/json" class="xddata">{json.dumps({"c": str(n), "ti": name_of(j)}, ensure_ascii=False)}</script>"""
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": f'{bname} {head_t} {name_of(j)}' if F else f"三字经 {n} {j['name']}", "inLanguage": L.hreflang, "url": url,
              "author": {"@type": "Organization", "name": "一孔录", "url": DOMAIN}, "about": {"@type": "Book", "name": bname}}
        if not F: ld["mentions"] = lyhj_ld([r for r in SZJ_LYHJ if r["jiang"] == n])
        if F: js = SHARE_JS + JU_JS.replace("@HJH@", L.t("hj_h")).replace("@HJ@", "<ul></ul>").replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + ZJ.HL_JS
        else: js = SHARE_JS + FOLD_JS + (ZJ.ZJ_JS.replace("@IMG@", "做成分享图").replace("@TABS@", json.dumps([["bh", "白话"], ["zhu", "王相注"]], ensure_ascii=False)).replace("@NONE@", "这一组的白话还在整理。") if gs else "").replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + (ZJ.KJ_JS if (zy_ or 'class="zjkj"' in fig) else "")
        if S_IDX is not None and gs: S_IDX.append({"c": f'{bname} {n}' if F else f"三字经 {n}", "t": name_of(j), "u": P + rel_of(n), "y": Y(text) if F else text, "x": tr_all if F else " ".join(g[2] for g in gs)})
        if F: ttl, desc = f'{bname} · {head_t}: {name_of(j)} | 一孔录 Yikonglu', SU["md"].format(n=n, tr=tr_all[:110] + ("…" if len(tr_all) > 110 else "")) if gs else f'{bname} · {head_t}: {name_of(j)}. {sm[:100]}'
        else:
            head = (gs[0][1][:12] if gs else j["name"])
            ttl = f"{head}｜原文与白话｜三字经 {n} {j['name']}｜一孔录"
            desc = f"{text[:60]}……《三字经》第{CNUM(n)}讲“{j['name']}”原文、逐组白话与朗读。" if gs else f"《三字经》第{CNUM(n)}讲“{j['name']}”。{j['sum'][:60]}"
        _tt = TRI_TXT.get(f"szj.{n}"); _og = OG.make3(f"szj.{n}", _tt["h"], _tt["y"], _tt["en"], _tt["ja"], "逐字读经典原文") if _tt else None  # 11-19 每章分享图
        write(rel_of(n), page(L, ttl, desc, rel_of(n), body + js, ld, "pg-chapter pg-wj", og_img=_og, codes=SZJ_CODES)); urls.append(url)
    return urls

def build_lang(L, D, write):
    """D：公共数据。write(rel, html) 写到该语种目录。返回本语种 URL 列表。"""
    notes, yw, gao, kw, pub, by_pian, ch2ep, pages_avail = (D[k] for k in ("notes", "yw", "gao", "kw", "pub", "by_pian", "ch2ep", "pages_avail"))
    today = DATE_TOK  # 页内日期先占位，写盘时按本页内容真有变动的那天填
    P = "/" + L.prefix
    urls = []
    def rel_of(c):
        p, n = c.split("."); return f"lunyu/{PIAN[p][1]}/{n}.html"
    WJF = L.code in WJ_FL  # 本语种也出未讲章页（英日）
    def title_of(c): return L.ch(c).get("title") or CH_TITLES.get(L.code, {}).get(c) or (notes[c]["title"] if c in notes else ((WJF and wj_tr_title(L.code, c)) or wj_titles(D["qw"])[c]))  # 11-27 外文章名补表 i18n/titles-<语种>.json 优先
    if ANALYTICS.get("live") and "OUT_ROOT" in globals():  # 页脚“今天有人读了”、首页“最常被抄走的一句”查标题用
        os.makedirs(os.path.join(OUT_ROOT, "data"), exist_ok=True)
        _pl = lambda t: re.sub(r"\s*[（(][^（）()]*[）)]", "", t).strip() or t  # 11-13 主人：“今天有人读了”等只显示章名，括号里的补充不进阅读记录
        json.dump({"p": "/" + L.prefix, "c": {c: [_pl(title_of(c)), rel_of(c), split_ju(yw[c])] for c in pub}, "a": {c: [_pl(title_of(c)), rel_of(c)] for c in sorted(set(pub) | set(wj_titles(D["qw"])), key=lambda x: tuple(map(int, x.split("."))))}}, open(os.path.join(OUT_ROOT, "data", f"live-{L.code}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    def field(c, k):
        v = L.ch(c).get(k)
        return (v, True) if v else (notes[c]["fields"].get(k), False)
    _zsf = os.path.join(HERE, "i18n", f"zhushi-{L.code}.json")  # {章: {字眼/诸家/常见读法: 译文}}
    ZHUSHI_TR = json.load(open(_zsf, encoding="utf-8")) if os.path.exists(_zsf) else {}
    _nqf = os.path.join(HERE, "nextq.json" if L.code.startswith("zh") else f"nextq-{L.code}.json")  # 英日问句译文（11-13 主人定做）：nextq-en/ja.json
    NEXTQ = json.load(open(_nqf, encoding="utf-8")) if os.path.exists(_nqf) else {}  # 11-13 主人要每章都有问句，逐章写在 nextq.json
    ZJY_TW = __import__("opencc").OpenCC("s2tw") if L.code == "zh-Hant" else None
    NQ_TW = __import__("opencc").OpenCC("s2twp") if NEXTQ and L.code == "zh-Hant" else None
    def next_q(c):  # 章末“下一章”卡下的一句问话：先用 nextq.json；没有时常见读法本身是问句就用它，否则问原文首句什么意思
        if c in NEXTQ: return NQ_TW.convert(NEXTQ[c]) if L.code == "zh-Hant" else NEXTQ[c]
        if not L.code.startswith("zh"): return ""
        v = notes[c]["fields"].get("常见读法") or ""
        v = v.strip()
        if v.endswith(("？", "?")) and len(v) <= 40: return v
        return f"“{seo_q(yw[c])}”是什么意思？" if yw.get(c) else ""
    search_idx = []
    pubset = set(pub)
    LB = LIVE_BOOKS | ({"daodejing"} if D.get("ddj") else set()) | ({"sanzijing"} if SZJ else set()) | ({"mengzi"} if MZ and MZ["cfg"].get("open") else set()) | ({"zhouyi"} if ZY_OPEN and ZY_N else set()) | DXZY_LIVE | ZD_LIVE  # 书目、首页亮着的书：论语＋已上原文的书
    def href(c):  # 已讲章各语种都有页；未讲章出简繁和英日（WJ_FL），其余外文页链到简体
        return (P if c in pubset or L.code.startswith("zh") or WJF else "/") + rel_of(c)
    def ctitle(c): return title_of(c) if c in pubset else ((WJF and wj_tr_title(L.code, c)) or wj_titles(D["qw"])[c])
    def gx_short(c):  # 关系栏、关系图里章的短题：原文头十来个字
        t = re.sub(r"^(子曰|孔子曰)[：:]?", "", yw.get(c) or (D["qw"].get(c) or {}).get("text", ""))
        return t[:14] + ("……" if len(t) > 14 else "")
    def hj_of(c):  # 本句互见：链到已讲章（各语种）或未讲章（简繁有页，外文链简体页）
        kname = {"注": L.t("hj_note"), "本书": L.t("hj_book"), "他书": L.t("hj_other")}
        hj_data = {}
        for r in D["hujian"].get(c, []):
            link = r["link"]
            m = re.fullmatch(r"(\d+\.\d+)(#s\d+)?", link or "")
            if m and (m.group(1) in pubset or m.group(1) in D["qw"]): link = href(m.group(1)) + (m.group(2) or "")
            elif m: link = ""
            hj_data.setdefault(r["ju"], []).append([kname.get(r["kind"], r["kind"]), r["text"], r["src"], link])
        return hj_data
    def sidebar(pnum, c):
        return "".join(f'<li data-c="{cc}" class="{"cur" if cc == c else ""}{" wj" if cc not in pubset else ""}"><a href="{href(cc)}"><em>{cc.split(".")[1]}</em>{esc(ctitle(cc))}</a></li>' for cc in D["all_by_pian"].get(pnum, by_pian.get(pnum, [])))
    def yiwen_html(c):
        rs = D["yiwen"].get(c)
        if not rs: return ""
        return (f'<section class="sec yiwen"><h2><i>异</i>{L.t("yiwen")}</h2><p class="note">{L.t("yiwen_note")}</p><table><thead><tr><th>{L.t("th_di")}</th><th>{L.t("th_tong")}</th><th>{L.t("th_shuo")}</th></tr></thead><tbody lang="zh-Hans">'
                + "".join(f'<tr><td class="zi">{esc(r["底本"])}</td><td>{esc(r["通行本"])}</td><td>{esc(r["说明"])}</td></tr>' for r in rs) + "</tbody></table></section>")
    def zb_section(c, url, cite_src):
        zb = D["zhuben"].get(c, {})
        zjy = ZJY.html_for(c, L.code, ZJY_TW.convert if L.code == "zh-Hant" else None)  # 11-16 诸家原页（集解·邢疏、皇疏、正义、郑注残卷、释文）
        if not zb and not zjy and not ZJY.dz_html(c, L.code): return ""
        blocks, diffs = zjy + ZJY.dz_html(c, L.code, ZJY_TW.convert if L.code == "zh-Hant" else None), []  # 11-16 定州汉简异文
        if "huang" in zb:
            h = zb["huang"]
            hurl = HUANG_SCAN.format(n=h["page"]) if h.get("ed", "zbz") == "zbz" else HUANG_WK.format(ce=h["ce"], n=h["page"])
            hmeta = L.t("zb_huang_meta", j=h["juan"]) if h.get("ed", "zbz") == "zbz" else L.t("zb_huang_meta2", j=h["juan"])
            blocks += (f'<div class="zb" id="zb-huangkan"><h3>{L.t("zb_huang")}<small>{esc(hmeta)}</small></h3>'
                       f'<p lang="zh-Hant">“{esc(h["text"])}”……</p><p class="zbsrc"><a class="pg" href="{hurl}" target="_blank" rel="noopener">{L.t("zb_scan", n=h["page"]) if h.get("ed", "zbz") == "zbz" else L.t("zb_scan2", ce=h["ce"], n=h["page"])}</a>'
                       + cpbtn(L, f'“{h["text"]}”——皇侃《论语义疏》，{cite_src}', url + "#zb-huangkan") + f'<a class="bb" href="{P}lunyu/banben/#huangkan">{L.t("bb_link")}</a></p></div>')
        for key, nk, mk in (("yang", "zb_yang", "zb_yang_meta"), ("qian", "zb_qian", "zb_qian_meta")):
            if key not in zb: continue
            z = zb[key]
            aid = {"yang": "yangbojun", "qian": "qianmu"}[key]; zh_n = {"yang": "杨伯峻《论语译注》", "qian": "钱穆《论语新解》"}[key]
            blocks += (f'<div class="zb" id="zb-{aid}"><h3>{L.t(nk)}<small>{L.t(mk)}</small></h3><p lang="zh-Hans">“{esc(z["text"])}”</p><p class="zbsrc">'
                       + cpbtn(L, f'“{z["text"]}”——{zh_n}，转引自{cite_src}', url + f"#zb-{aid}") + f'<a class="bb" href="{P}lunyu/banben/#{aid}">{L.t("bb_link")}</a></p></div>')
            zs = L.ch(c).get("zb_say", {}).get(key)  # 外语版：“与朱注异同”说明的译文（关键字、引文仍中文）
            diffs.append((L.t(nk), {**z, "say": zs, "say_l": L.hreflang} if zs else z))
        order = {"k_diff": 0, "k_word": 1, "k_shade": 2, "k_add": 3, "k_same": 4}
        diffs.sort(key=lambda t: order.get(t[1]["kind"], 9))
        has_s = any(z.get("sure") for _, z in diffs)  # “把握”列：CSV 有“把握”列（定／较稳／存疑）才显示
        scell = lambda z: (f'<td><span class="sure {z["sure"]}">{L.t(z["sure"])}</span></td>' if z.get("sure") else "<td></td>") if has_s else ""
        trs = "".join(f'<tr class="{z["kind"]}"><td>{esc(nm)}</td><td class="zi">{esc(z["key"])}</td><td><span class="kind">{L.t(z["kind"])}</span></td>{scell(z)}<td lang="{z.get("say_l", "zh-Hans")}">{esc(z["say"])}</td></tr>' for nm, z in diffs)
        sth = f'<th>{L.t("th_sure")}</th>' if has_s else ""
        dtab = f'<h3 class="zbd">{L.t("zb_diff")}</h3><table class="zbt"><thead><tr><th>{L.t("th_zb")}</th><th>{L.t("th_key")}</th><th>{L.t("th_kind")}</th>{sth}<th>{L.t("th_say")}</th></tr></thead><tbody>{trs}</tbody></table>' if diffs else ""
        return f'<section class="sec zhuben" id="zhuben"><h2><i>家</i>{L.t("zb_h")}</h2><p class="note">{L.t("zb_note")}</p><div class="zbs">{blocks}</div>{dtab}</section>'

    for i, c in enumerate(pub):
        n = notes[c]; pnum, cnum = c.split("."); pname, slug, pfull, _ = PIAN[pnum]
        epname, ep = ch2ep[c]; rel = rel_of(c); url = f"{DOMAIN}/{L.prefix}{rel}"
        og_img = D["og"].get(c, {}).get("tri") or D["og"].get(c, {}).get("hans")  # 三语图（原文＋英＋日），各语种共用
        bname = L.book(pnum)
        name = f"论语 {c} · {pname} {n['title']}" if L.code == "zh-Hans" else f"{L.t('lunyu')} {c} {title_of(c)}"
        desc = zh_ch_desc(L, yw[c], D["baihua"].get(c)) if L.code.startswith("zh") else meta_desc(L, title_of(c), L.ch(c).get("yw"), yw[c])
        secs = ""; gist_html = ""
        for k, lab, mark in FIELDS:
            v, translated = field(c, k)
            if not translated and k != "片里落点" and ZHUSHI_TR.get(c, {}).get(k): v, translated = ZHUSHI_TR[c][k], True  # 英文注释栏补译（12-27，359 章）
            if not v: continue
            if k == "片里落点":  # 一页两层：落点放上半，当“这一章讲什么”
                _cm, _ct = field(c, "常见读法"); _ky, _ = field(c, "字眼")
                an_lab, an_txt = ykan(L.code if translated else "zh", v, _cm if (_ct == translated) else None, _ky)
                if c in YKNEW and not L.code.startswith("zh"):
                    if c in YKNEW_L.get(L.code, {}): an_lab, an_txt, translated = YKAN[L.code][0], YKNEW_L[L.code][c], True
                    elif not translated or not YK_OLD_TR: an_lab, an_txt, translated = YKAN["zh"][0], YKNEW[c], False  # 没译过的、旧译停用的，直接用中文新稿
                gist_html = f'<section class="gist ykan" id="ykan"><h2>{L.t("ch_gist")}</h2><p{"" if translated or L.code=="zh-Hans" else " lang=zh-Hans"}><b class="anlab">{esc(an_lab)}</b>{quotes(an_txt)}</p>{"" if L.code.startswith("zh") else YKCITE if L.code.startswith("zh") else ""}</section>'
                continue
            secs += f'<section class="sec sec-{mark}"><h2><i>{mark}</i>{L.t(lab)}</h2><p{"" if translated or L.code=="zh-Hans" else " lang=zh-Hans"}>{quotes(v)}</p></section>'
        if L.code in ("zh-Hans", "zh-Hant") and c in YKNEW:
            gist_html = f'<section class="gist ykan" id="ykan"><h2>{L.t("ch_gist")}</h2><p><b class="anlab">{esc(YKAN["zh"][0])}</b>{quotes(YKNEW[c])}</p></section>'
        elif L.code in ("zh-Hans", "zh-Hant") and c in D["zy"]:  # 12-12 繁体也用（原先只简体，繁体页落回旧短答，与简体不一致）
  # 争议读法主人选定的一孔之见（11-08，tools/zhengyi.json 出自 规范/争议读法-选定表.md；待核出处已去人名）盖过自动短答；繁体由简体整页转
            gist_html = f'<section class="gist ykan" id="ykan"><h2>{L.t("ch_gist")}</h2><p><b class="anlab">{esc(YKAN["zh"][0])}</b>{quotes(D["zy"][c]["text"])}</p>{"" if L.code.startswith("zh") else YKCITE}</section>'
        prev_c = pub[i-1] if i > 0 else None; next_c = pub[i+1] if i+1 < len(pub) else None
        def card(cc, lab, cls):
            if not cc: return '<span></span>'
            hq = f'<span class="nq">{esc(next_q(cc))}</span>' if cls == "next" and next_q(cc) else ""
            return f'<a class="pncard {cls}" href="{P}{rel_of(cc)}"><small>{lab}</small><b>{cc}　{esc(title_of(cc))}</b>{hq}</a>'
        side = sidebar(pnum, c)
        yt = ep.get("youtube", ""); g = gao.get(c, {"cites": [], "reads": []})
        st = ep.get("starts", {}).get(c) or D["starts"].get(yt, {}).get(c)  # 本章在视频里从第几秒讲起
        pub_at = ep.get("public_at", "")  # 定时公开的集：公开前视频块先藏着，到点由页内脚本显示
        future = bool(pub_at) and datetime.datetime.fromisoformat(pub_at) > datetime.datetime.now(datetime.timezone.utc)
        yt_src = f'https://www.youtube-nocookie.com/embed/{yt}{f"?start={st}" if st else ""}'
        bl_src = ""
        if L.code == "zh-Hans" and ep.get("bilibili"):
            # 主人 11-07 定：简体页给大陆读者嵌哔哩哔哩。哔哩哔哩嵌入播放器在海外打不开（主人在日本实测），
            # 所以按设备时区选：中国大陆时区放哔哩哔哩，其他放 YouTube；下面一个按钮可以手动切换。
            bl_src = f'https://player.bilibili.com/player.html?bvid={ep["bilibili"]}&page=1&high_quality=1&danmaku=0&autoplay=0{f"&t={st}" if st else ""}'
            swap = '<button type="button" id="vswap" class="vswap" onclick="ykVswap()">播放不了？换哔哩哔哩</button>'
        else:
            swap = ""
        # 12-13 审美第二批：先放静态封面（本章原页）＋墨底白三角，点了才插播放器；首屏不请求 youtube 域名
        _cp = next((x for x in sorted(set(g.get("qw_pages", [])) | {x for r in g["cites"] for x in r["pages"]}, key=int) if x in pages_avail), None)
        _cimg = f'<img loading="lazy" src="/yuanye/p{int(_cp):03d}.jpg" alt="">' if _cp else ""
        frame = (f'<button type="button" class="vcov{"" if _cp else " noimg"}" id="vcov" data-yt="{esc(yt_src)}" data-bl="{esc(bl_src)}" data-ti="{esc(epname)}" aria-label="{esc(L.t("video"))}：{esc(epname)}">{_cimg}<span class="vplay" aria-hidden="true"></span><span class="vcap">{esc(epname)}</span></button>'
                 '<script>(function(){var c=document.getElementById("vcov");if(!c)return;var z="";try{z=Intl.DateTimeFormat().resolvedOptions().timeZone||""}catch(e){}'
                 'var cn=/^Asia\\/(Shanghai|Chongqing|Chungking|Harbin|Urumqi|Kashgar)$|^PRC$/.test(z),k="";try{k=localStorage.getItem("yk_vp")||""}catch(e){}'
                 'var bl=c.dataset.bl?(k?k==="bl":cn):false;function src(){var u=bl?c.dataset.bl:c.dataset.yt;return bl?u.replace("autoplay=0","autoplay=1"):u+(u.indexOf("?")<0?"?":"&")+"autoplay=1"}'
                 'function lab(){var s=document.getElementById("vswap");if(s)s.textContent=bl?"播放不了？换 YouTube":"播放不了？换哔哩哔哩"}lab();'
                 'function play(){var f=document.getElementById("vplayer");if(!f){f=document.createElement("iframe");f.id="vplayer";f.title=c.dataset.ti;f.allowFullscreen=true;f.setAttribute("allow","autoplay; fullscreen; picture-in-picture");f.setAttribute("scrolling","no");c.parentNode.replaceChild(f,c)}f.src=src()}'
                 'c.addEventListener("click",play);window.ykVswap=function(){bl=!bl;try{localStorage.setItem("yk_vp",bl?"bl":"yt")}catch(e){}lab();if(document.getElementById("vplayer"))play()}})();</script>')
        vid_html = (f"""<section class="video"{f' hidden data-pub="{pub_at}"' if future else ""}><h2><i>看</i>{L.t("video")}</h2>
<div class="vid">{frame}</div>
<p class="vlinks">{L.t("video_in", ep=epname)}<a href="https://www.youtube.com/watch?v={yt}{f'&amp;t={st}s' if st else ''}">YouTube</a>{f'<a href="https://www.bilibili.com/video/{ep["bilibili"]}{f"?t={st}" if st else ""}">{"哔哩哔哩" if L.code.startswith("zh") else "Bilibili"}</a>' if ep.get("bilibili") else ""}{swap}</p>{vid_kw(L, c)}</section>""" + (f'<script>(function(){{var s=document.querySelector("section.video[data-pub]");if(!s)return;function f(){{if(Date.now()>=Date.parse(s.dataset.pub)){{s.hidden=false;return true}}}}if(!f())var t=setInterval(function(){{if(f())clearInterval(t)}},60000)}})();</script>' if future else "")) if yt else ""  # 视频还没上传（只排了时间）就先不放视频块
        if not yt:  # 有讲读、视频还没出：照未讲页写“正在制作”
            vid_html = (f'<section class="video soon"><h2><i>看</i>{L.t("video")}</h2><p class="vlinks">{L.t("wj_vid")}'
                        f'<a href="https://www.youtube.com/@yikonglu" target="_blank" rel="noopener">YouTube</a><a href="https://space.bilibili.com/18385461" target="_blank" rel="noopener">{"哔哩哔哩" if L.code.startswith("zh") else "Bilibili"}</a></p></section>')
        vid_html = ("<!--yk:jiang-->" if not yt else "<!--yk:jiang--><!--yk:vid-->") + vid_html
        def pg(nums):
            return " ".join(f'<a class="pg" href="/yuanye/p{int(x):03d}.jpg" target="_blank">{L.t("pg", n=x)}</a>' if x in pages_avail else f'<span class="pg">{L.t("pg", n=x)}</span>' for x in nums)
        extra = ""
        _yk = {x["t"]: x for x in YWK.get(c, [])}
        def pgk(x):  # 有框数据的引文：第一个页码链接带上框（data-k），脚本打开带框原页；没脚本照旧开整页
            h = pg(x["pages"]); k = _yk.get(x["text"])
            if not k: return h
            return h.replace('<a class="pg" ', f'<a class="pg" data-k=\'{json.dumps(k["k"], separators=(",", ":"))}\' data-zs="{1 if k.get("para") else 0}" ', 1)
        if _yk and g["cites"]:
            _miss = [t for t in _yk if t not in {x["text"] for x in g["cites"]}]
            if _miss: print(f"  引文框（{c}）：数据里有、稿里对不上的 {len(_miss)} 条：{_miss[:3]}")
        if g["cites"]:
            extra += (f'<section class="sec cites" id="zb-zhuxi"><h2><i>核</i>{L.t("cites")}</h2><p class="note">{L.t("cites_note")} <a class="bb" href="{P}lunyu/banben/#zhuxi">{L.t("bb_link")}</a> {cpbtn(L, "", url + "#zb-zhuxi", link_only=True)}</p><table><thead><tr><th>{L.t("th_quote")}</th><th>{L.t("th_src")}</th><th>{L.t("th_page")}</th></tr></thead><tbody>'
                      + "".join(f'<tr><td lang="zh-Hans">{"<span class=para>" + L.t("para") + "</span>" + esc(x["text"]) if x["para"] else "“" + esc(x["text"]) + "”"}</td><td>{esc(L.src(x["src"]))}</td><td>{pgk(x) if x["pages"] else "<span class=oth>" + esc(x["other"] or L.t("other_ed")) + "</span>"}</td></tr>' for x in g["cites"]) + "</tbody></table></section>"
                      + (YWK_JS.replace('<div id="ywk" class="ywk" hidden', f"<div id=\"ywk\" class=\"ywk\" data-l='{json.dumps(YWK_LAB.get(L.code, YWK_LAB['en']), ensure_ascii=False)}' data-z='{json.dumps(YWK['_sz'])}' hidden", 1) if _yk and 'data-k=' in "".join(pgk(x) for x in g["cites"] if x["pages"]) else ""))
        if g["reads"]:
            extra += (f'<section class="sec reads"><h2><i>音</i>{L.t("reads")}</h2><table><thead><tr><th>{L.t("th_zi")}</th><th>{L.t("th_pos")}</th><th>{L.t("th_du")}</th></tr></thead><tbody>'
                      + "".join(f'<tr><td class="zi">{esc(x["zi"])}</td><td>{esc(x["pos"])}</td><td>{esc(x["du"])}{f'<small class="jin">（朱注音，今多读 {esc(x["jin"])}）</small>' if x.get("jin") and L.code.startswith("zh") else ""}{zhuy_cell(L, c, x, pg)}</td></tr>' for x in g["reads"]) + "</tbody></table></section>")
        allpages = sorted({x for r in g["cites"] for x in r["pages"]} | set(g.get("qw_pages", [])), key=int)
        imgs = "".join(f'<a href="/yuanye/p{int(x):03d}.jpg" target="_blank"><img loading="lazy" src="/yuanye/p{int(x):03d}.jpg" alt="{f"论语 {c} 朱熹集注原页：《四部备要》本第 {x} 页" if L.code.startswith("zh") else L.t("pg", n=x)}"><span>{L.t("pg", n=x)}</span></a>' for x in allpages if x in pages_avail)
        # 11-17 主人：上层已有原页小窗，查证区“底本原页”一栏去掉；本章涉及的全部原页（含朱注接续页）改列在原文下的出处行里，可点开大图
        pg_line = ("　" + L.t("shots") + "：" + " ".join(f'<a class="pg" href="/yuanye/p{int(x):03d}.jpg" target="_blank">{L.t("pg", n=x)}</a>' for x in allpages if x in pages_avail)) if imgs else ""
        mine = [r for r in kw if r[2] == c]
        if mine:
            extra += (f'<section class="sec kw" id="kw"><h2><i>勘</i>{L.t("kw")}</h2>{"<p class=note>" + L.t("kw_note") + "</p>" if L.t("kw_note") else ""}<ul lang="zh-Hans">' + "".join(
                f'<li><b>{esc(r[0])}　{esc(r[3])}</b>原来：{esc(r[4])}；改为：{esc(r[5])}（依据：{esc(r[6])}；勘误者：{esc(kw_who(r))}）</li>' for r in mine) + '</ul></section>')
        if L.code.startswith("zh") and LAIWEN.get(c):  # 12-03 读者来问（与“本章勘误”分开：勘误记改错，这里记答问；数据 tools/laiwen.json）
            extra += ('<section class="sec kw lw" id="lw"><h2><i>问</i>读者来问</h2>' + "".join(
                f'<div class="lw1"><p><b>问</b>{quotes(esc(x["q"]))}</p><p><b>答</b>{quotes(esc(x["a"]))}</p><p class="lwsig">一孔录 · {esc(x["date"])}</p></div>' for x in LAIWEN[c]) + '</section>')
        cite_txt = L.t("cite_fmt", book=(pname if L.code == "zh-Hans" else bname), c=c, title=title_of(c), url=url, d=today)
        citeit = (f'<section class="citeit"><p class="mailp">{L.t("report")} {MAIL}</p></section>' if L.code.startswith("zh") or L.code == "en" else f'<section class="citeit"><b>{L.t("cite")}</b><code>{esc(cite_txt)}</code><button onclick="navigator.clipboard.writeText(this.previousElementSibling.textContent);this.textContent=\'{L.t("copied")}\'">{L.t("copy")}</button><p>{L.t("checked", d=today)}<a href="{P}kanwu.html">{L.t("errata_page")}</a>.</p><p class="mailp">{L.t("report")} {MAIL}</p></section>')
        search_idx.append({"c": c, "t": title_of(c), "u": P + rel, "y": yw[c],
                           "x": " ".join(v for k, _, _ in FIELDS for v in [field(c, k)[0]] if v) + " " + " ".join(x["text"] + x["src"] for x in g["cites"])
                                + " " + " ".join(v["text"] for v in D["zhuben"].get(c, {}).values())})
        ju_html = "".join(f'<span class="ju" id="s{j}" data-n="{j}" tabindex="0">{zx(L.code, c, j, x)}</span>' for j, x in enumerate(split_ju(yw[c]), 1))
        cite_src = (f"论语 {c} · 一孔录" if L.code.startswith("zh") else f"{L.t('lunyu')} {c}, 一孔录 Yikonglu")
        zb = D["zhuben"].get(c, {}); hj_data = hj_of(c)
        extra = zb_section(c, url, cite_src) + extra
        bh = D["baihua"].get(c); fenqi_html = ""
        bh_h2 = f'{L.t("baihua")}：“{esc(seo_q(yw[c]))}”是什么意思' if L.code.startswith("zh") else L.t("baihua")  # 主人 11-07 定：标题带读者会问的话
        bh_html = f'<section class="sec sec-白"><h2><i>白</i>{bh_h2}</h2><p lang="zh-Hans">{esc(bh)}</p></section>' if bh else ""  # 11-17 主人：白话下不加提示行
        if not ZHAI_OFF and L.code.startswith("zh"):  # 11-15 十一项之 2 可摘段：每段单独复制出去也看得出书名、章号、原句、页码、网址；只用页面上已有的话拼
            _qp = sorted({x for r in g["cites"] if "经文" not in r["src"] and not re.search(r"（\d+\.\d+", r["text"]) for x in r["pages"]} | set(g.get("qw_pages", [])), key=int) or sorted(set([str(D["qw"][c]["pdf_page"])] if D["qw"].get(c, {}).get("pdf_page") else []), key=int)  # 11-23 挑错：摘段页码按经文页加本章引文页算首尾（别章互见的引文不算）；都没有时退到原页表
            _pg = f'朱熹《论语集注》《四部备要》本第 {"—".join(dict.fromkeys([_qp[0], _qp[-1]])) if _qp else "?"} 页'
            _sig = f"一孔录 yikonglu.com/lunyu/{c}"; _hd = f"《论语》{c}“{title_of(c)}”"
            _tail = lambda t: f'<small class="zhai">（{esc(t)}）</small>'
            gist_html = re.sub(r'(<b class="anlab">[^<]*</b>)(.*?)</p>', lambda m: f'{m.group(1)}<span class="zhai">{esc(_hd)}，</span>{m.group(2)}{_tail(_pg + "；" + _sig)}</p>', gist_html, count=1, flags=re.S)
            if bh_html: bh_html = re.sub(r'(<p lang="zh-Hans">)(.*?)</p>', lambda m: f'{m.group(1)}<span class="zhai">《论语》{c} 全章“{esc(yw[c])}”的白话：</span>{m.group(2)}{_tail("一孔的读法；" + _sig)}</p>', bh_html, count=1, flags=re.S)
            if g["reads"]:
                _glk = {}  # 11-23 挑错 B01、B06、B14：同一字两读（弟子 dì／则弟 tì）按“字|音”配朱注，不再后一条盖前一条；音对不上不配
                for _, _, k_, gg_, sr_ in ZD["per"].get(c, []):
                    if gg_: _glk.setdefault(k_, (gg_, sr_))
                def _glf(x):
                    du_ = re.sub(r"（.*?）", "", x["du"]).strip()
                    gs = _glk.get(f'{x["zi"]}|{du_}') or _glk.get(f'{x["zi"]}|{du_.split()[0] if du_ else ""}')
                    if not gs: return ""
                    gg_ = "。".join(dict.fromkeys(t for t in gs[0].rstrip("。").split("。") if t))  # B04：同一句重复的只留一次
                    m_ = re.match(r"(\S{1,3})之" + re.escape(x["zi"]) + "，", gg_)  # B01、B07：“弟子之弟”“以上之上”只配给位置里有“弟子”“以上”的那条
                    if m_ and m_.group(1) not in x["pos"]: return ""
                    lab_ = gs[1].split("，")[0] if gs[1].startswith("朱注引") else "朱熹注"  # B13：朱注引程子等，照实署名
                    return f'，{lab_}“{gg_}”'
                _rd = "；".join(f'“{x["pos"]}”的“{x["zi"]}”读 {x["du"]}' + (f'（今多读 {x["jin"]}）' if x.get("jin") else "") + _glf(x) for x in g["reads"])
                extra = extra.replace(f'<section class="sec reads"><h2><i>音</i>{L.t("reads")}</h2>', f'<section class="sec reads"><h2><i>音</i>{L.t("reads")}</h2><p class="zhaip">{esc(f"《论语》{c} 的读音：{_rd}。")}{_tail(_pg + "；" + _sig)}</p>', 1)
            if g["cites"]:
                _c5 = "；".join(f'“{x["text"]}”（{L.src(x["src"])}，原页 {"、".join(x["pages"])}）' for x in g["cites"] if not x["para"] and x["pages"])
                extra = extra.replace('<table><thead><tr><th>' + L.t("th_quote"), f'<p class="zhaip">{esc(f"{_hd}一章，朱熹《论语集注》等注本的原话与页码：{_c5}。")}{_tail(_sig)}</p><table><thead><tr><th>' + L.t("th_quote"), 1)
        rend = L.ch(c).get("yw") or ("" if L.code.startswith("zh") else WJ_TR.get(c, {}).get(L.code, ""))  # 11-19：讲过但外文讲读还没译的章，原文译文用未讲章那份（以前这些章外文页没有译文）
        rend_html = (f'<p class="rend">{esc(rend)}</p><figcaption>{L.t("rendering")}</figcaption>' if rend else "") + legge_html(L.code, c)
        ZJD = D.get("zhuju") or {"on": set(), "jl": {}, "zj": {}}
        dz = c in ZJD["on"] and L.code.startswith("zh") and c in ZJD["jl"]
        if dz:
            sents = split_ju(yw[c]); zpages, zper = ZJ.spans_of(c, sents, ZJD); zs = ZJ.card_data(c, ZJD, len(sents)) or []
            zy_ = ZJ.zhuyin(c, sents, g["reads"])
            zrows = []
            for j, x in enumerate(sents, 1):
                d = {k: zs[j-1].get(k) for k in ("bh", "zhu", "jj", "yk") if zs[j-1].get(k)} if j <= len(zs) else {}
                d["hj"] = [[f"{h[0]}：{h[1]}", h[2], ""] for h in hj_data.get(str(j), [])]
                zrows.append(d)
            ju_html = "".join(f'<span class="ju" id="s{j}" data-n="{j}" tabindex="0">{zx(L.code, c, j, x)}</span><span class="yi" hidden>{esc(zrows[j-1].get("bh", ""))}</span>' for j, x in enumerate(sents, 1))
            fig_html = (f'<figure class="yuanwen dz"><div class="dztools"><span class="prog">{pfull} · 本篇第 {cnum}/{PIAN[pnum][3]} 章</span><button type="button" class="yibtn" aria-pressed="false" title="每句下面显示白话">译</button>{langdu_btn(L.code, c)}</div>'
                        f'<div class="dzgrid"><div><blockquote lang="zh-Hans" data-src="{esc(cite_src)}" data-url="{url}" data-short="{f'yikonglu.com/lunyu/{c}' if L.code.startswith('zh') else ''}" data-sep="，" data-reads="{esc(json.dumps([[x["zi"], x["pos"], x["du"] + (f"（朱注音，今多读 {x['jin']}）" if x.get("jin") else "")] for x in g["reads"]], ensure_ascii=False))}" data-rl="{esc(L.t("ju_reads"))}">{ju_html}</blockquote><figcaption>{L.t("source_line")}</figcaption>{rend_html}</div>'
                        f'<div class="yypane">{ZJ.page_pane(c, zpages, zper, "原页", ZJ.YDIR, f"论语 {c} 原文原页：朱熹《论语集注》《四部备要》本第 {{n}} 页")}</div></div>'
                        f'<script type="application/json" class="zjdata">{json.dumps(zrows, ensure_ascii=False).replace("</", "<\\/")}</script>{ZJ.kj_tag(c, sents, ZJD, ZJ.YDIR)}{f'<script type="application/json" class="zjzy">{json.dumps(zy_, separators=(",", ":"))}</script>' if zy_ else ""}</figure>')
        else:
            fig_html = None
            if not L.code.startswith("zh") and c in ZJD["jl"]:  # 外文页（11-13 主人：英日版也要原页）：原文旁同屏原页，点句亮列；小卡只在简繁页
                _buf = io.StringIO()
                with contextlib.redirect_stdout(_buf): zp_, zr_ = ZJ.spans_of(c, split_ju(yw[c]), ZJD)
                if zp_:
                    fig_html = (f'<figure class="yuanwen dz nocard"><div class="dzgrid"><div><blockquote lang="zh-Hans" data-src="{esc(cite_src)}" data-url="{url}" data-short="{f'yikonglu.com/lunyu/{c}' if L.code.startswith('zh') else ''}" data-sep=", " data-reads="{esc(json.dumps([[x['zi'], x['pos'], x['du']] for x in g['reads']], ensure_ascii=False))}" data-rl="{esc(L.t('ju_reads'))}" data-hj="{esc(json.dumps(hj_data, ensure_ascii=False))}">{ju_html}</blockquote>{langdu_html(L.code, c)}<figcaption>{L.t("source_line")}</figcaption>{rend_html}</div>'
                                f'<div class="yypane">{ZJ.page_pane(c, zp_, zr_, L.t("pg", n="").strip(), ZJ.YDIR, L.t("pg", n="{n}"))}</div></div></figure>')
        if fig_html is None:
            fig_html = f"""<figure class="yuanwen"><blockquote lang="zh-Hans" data-src="{esc(cite_src)}" data-url="{url}" data-short="{f'yikonglu.com/lunyu/{c}' if L.code.startswith('zh') else ''}" data-sep="{'，' if L.code.startswith('zh') else ', '}" data-reads="{esc(json.dumps([[x['zi'], x['pos'], x['du']] for x in g['reads']], ensure_ascii=False))}" data-rl="{esc(L.t('ju_reads'))}" data-hj="{esc(json.dumps(hj_data, ensure_ascii=False))}">{ju_html}</blockquote>{langdu_html(L.code, c)}<figcaption>{L.t("source_line")}</figcaption>{rend_html}</figure>"""
        if pg_line and fig_html: fig_html = fig_html.replace(f'<figcaption>{L.t("source_line")}</figcaption>', f'<figcaption>{L.t("source_line")}{pg_line}</figcaption>', 1)
        if L.code.startswith("zh") and not HD_OFF:  # 11-16 改动单二：核对标记。状态全从已有数据落，不改内容；各标记的意思见 /fangfa.html#hedui
            _pill = lambda cls, t: f'<a class="hm {cls}" href="{P}fangfa.html#hedui">{t}</a>'
            _ok = [x for x in g["cites"] if x["pages"]]; _oth = [x for x in g["cites"] if not x["pages"]]; _pa = [x for x in _ok if x["para"]]
            _gl0 = {k.split("|")[0] for _, _, k, gg, _ in ZD["per"].get(c, []) if gg}
            _rz = [x for x in g["reads"] if x["zi"] in _gl0]; _rn = len(g["reads"]) - len(_rz)
            _rp = (_pill("ok", f"对过朱注反切 {len(_rz)}") if _rz else "") + (_pill("mid", f"已核 {_rn}") if _rn else "")
            _nv = not ch2ep[c][1].get("youtube")  # 视频还没出的章：讲稿未经审片定版
            _ng = bool(ch2ep[c][1].get("nogao"))  # 还没写讲稿、据原页整理的章
            _yk = "一孔定稿" if c in YKNEW else "一孔选定" if c in D["zy"] else ("据原页" if _ng else "讲稿" if _nv else "审片版讲稿")
            extra = extra.replace(f'<h2><i>核</i>{L.t("cites")}</h2>', f'<h2><i>核</i>{L.t("cites")}{_pill("ok", f"对过原页 {len(_ok)}") if _ok else ""}{_pill("mid", f"核到他本 {len(_oth)}") if _oth else ""}</h2>', 1)
            extra = extra.replace(f'<h2><i>音</i>{L.t("reads")}</h2>', f'<h2><i>音</i>{L.t("reads")}{_rp}</h2>', 1)
            _qp = sorted(set(g.get("qw_pages") or ([str(D["qw"][c]["pdf_page"])] if D["qw"].get(c, {}).get("pdf_page") else [])), key=int)  # 讲稿未写经文页的章，退到原页表
            _li = [f'<li><b>原文</b>{_pill("ok", "对过原页")}朱注本第 {"、".join(_qp) or "?"} 页' + ("，每个字框到原页的列上" if c in ZJD["on"] else "") + "</li>",
                   (f'<li><b>白话</b>{_pill("mid", "据原页")}按底本原页直译</li>' if _ng else f'<li><b>白话</b>{_pill("mid", "讲稿")}取自讲稿，讲稿还没审片定版</li>' if _nv else f'<li><b>白话</b>{_pill("mid", "已核")}取自视频讲稿，讲稿经一孔审片定版</li>'),
                   f'<li><b>一孔之见</b>{_pill("mid", _yk)}一孔自己的读法，不是古注；' + ("单独写成，不取自讲稿" if c in YKNEW else "这章各家读法不同，一孔在几家里选定一种" if c in D["zy"] else ("据原页整理" if _ng else "取自讲稿" if _nv else "取自视频讲稿，讲稿经一孔审片定版")) + "</li>"]
            if g["cites"]: _li.append(f'<li><b>引文</b>{_pill("ok", f"对过原页 {len(_ok)}") if _ok else ""}{_pill("mid", f"核到他本 {len(_oth)}") if _oth else ""}共 {len(g["cites"])} 条，点页码看原页' + (f"；其中 {len(_pa)} 条是转述，不是原话" if _pa else "") + "</li>")
            if g["reads"]: _li.append(f'<li><b>读音</b>{_rp}共 {len(g["reads"])} 处；有朱注反切的照反切</li>')
            _dh = len(HD_DAIHE.get(c, ()))
            _h3 = D["hd3"]; _yk3 = _h3["yk"].get(c); _zq3 = _h3["zq"].get(c); _rd3 = _h3["rd"].get(c, [])
            _three = ('<div class="hd3">'
                      + (f'<p class="hd3yk"><b>一孔审片版</b><span>{_yk3[-1][0]} 一孔看过本章视频、定版' + (f'（视频' + (f'第 {esc(_yk3[-1][1])} 版' if _yk3[-1][1] else "") + '）' if _yk3[-1][1] else '') + (f'；此前另有 {len(_yk3) - 1} 次定版' if len(_yk3) > 1 else "") + '</span></p>' if _yk3
                         else '<p class="hd3yk no"><b>一孔审片版</b><span>还没有定版记录，有了再标，不往前补日期</span></p>')
                      + (f'<p><b>读者报错后改过</b><span>' + "；".join((f'{esc(r[0])} 读者来信指出本章视频一处{esc(r[3])}有误，更正写在视频下方' if r[1].startswith("视频") else f'{esc(r[0])} 读者报“{esc(r[4])}”，改为“{esc(r[5])}”') for r in _rd3) + f'，<a href="{P}kanwu.html">见勘误页</a></span></p>' if _rd3
                         else f'<p class="no"><b>读者报错后改过</b><span>暂无。看到错处请写信，改过会署您的网名（经您同意）</span></p>')
                      + '</div>')
            citeit = (f'<details class="hedui-d"><summary>这一页的内容从哪来</summary><section class="hedui" id="hedui"><h2>本章内容的出处</h2>{_three}<ul>{"".join(_li)}</ul>'
                      + f'<p class="note"><a href="{P}fangfa.html#hedui">“对过原页”“已核”各指什么 →</a></p></section></details>') + citeit
        if L.code.startswith("zh") and not FQ_OFF:  # 11-16 改动单三：诸家分歧块。只用已核数据（注本 CSV 里“异读”且把握为定／较稳的行），不硬造；无分歧的章不出
            _zb = D["zhuben"].get(c, {}); _fq = []
            for _k, _nm in (("yang", "杨伯峻《论语译注》"), ("qian", "钱穆《论语新解》")):
                _z = _zb.get(_k)
                if _z and _z.get("kind") == "k_diff" and _z.get("sure") in ("s_ding", "s_wen"): _fq.append((_nm, {**_z, "_k0": _k}))
            if _fq:
                _keys = list(dict.fromkeys(z["key"] for _, z in _fq if z.get("key")))
                _fqh = f'诸家分歧：{"、".join("“" + k + "”" for k in _keys)}怎么讲' if _keys else "诸家分歧：这一章各家讲法不同"
                fenqi_html = (f'<div class="fenqi" id="fenqi"><h3>{esc(_fqh)}</h3><ul>'
                              f'<li><b>朱熹《论语集注》</b>' + ("一孔平时主朱注；这一章各家读法不同，一孔选定的读法和取舍见上面的一孔之见" if c in D["zy"] else "一孔主朱注，本页的白话和逐句注照朱注讲") + "。</li>"  # 12-03 挑错 E02
                              + "".join(f'<li><b>{_nm}</b><span class="sure {z["sure"]}">{L.t(z["sure"])}</span>{esc(z["say"])}<a class="fqyin" href="#zb-{ {"yang": "yangbojun", "qian": "qianmu"}[_k0]}">看原句</a></li>' for _nm, z in _fq for _k0 in [z["_k0"]])
                              + f'</ul><p class="note">“把握”是我们对这条异同判断的把握，“定”最稳。现代注本版权期内，只短引一句，页码核过正版书后再补；皇侃义疏等古注原页见 <a href="#zhuben">各家注本</a>。</p></div>')
        body = f"""<div class="chhead bk"><div class="wrap">{mcv(P)}
<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}lunyu/">{L.t("lunyu")}</a> › <a href="{P}lunyu/{slug}/">{bname}</a></p>
<h1><span class="no">{f"论语 {c} · {pname}" if L.code.startswith("zh") else L.t("chapter_no", book=bname, n=cnum)}</span>{esc(title_of(c))}</h1>{TM.chapter_line(c, D["lx"]["nl"]) if L.code.startswith("zh") else ""}{f'<p class="kwtag"><a href="#kw">{L.t("kw")} {len(mine)} 条</a> · <a href="{P}kanwu.html">全部勘误</a></p>' if mine and L.code.startswith("zh") else ""}
</div></div>
<main class="wrap chapter">
<article>
{fig_html}{zi_tail(L.code, c, P)}
{bh_html if L.code.startswith("zh") else gist_html}
{gist_html if L.code.startswith("zh") else bh_html}
{vid_html}
<div class="chacts">{done_html(L, c) if c in D["pub"] else ""}{share_html(L, c, url, (f"论语 {c} · {pname}" if L.code.startswith("zh") else L.t("chapter_no", book=bname, n=cnum)), title_of(c), yw[c], field(c, "片里落点")[0], rend)}</div>
{f'<a class="nextread" id="nextread" data-c="{c}" href="{href(next_c)}">接着读下一章：{next_c}　{esc(title_of(next_c))} ›</a>' if L.code.startswith("zh") and next_c else ""}{RT_JS if L.code.startswith("zh") and next_c else ""}

{GX.section(GXD, c, P, href, gx_short) if L.code.startswith("zh") else (GX.section_f(GXD, c, P, href, lambda x: hant_plain(gx_short(x)), L) if GXD and GX.has_lang(L.code) else "")}
{cta_html(L, P)}
<div class="deep"><div class="deephead"><h2>{L.t("ch_deep")}</h2><button type="button" class="foldall" data-o="{L.t("ch_open_all")}" data-c="{L.t("ch_close_all")}">{L.t("ch_open_all")}</button></div><p class="note">{L.t("ch_deep_note")}</p>
{fold(he_zhujia(he_yin((ZJ.zy_section(c, sents, zy_, zrows, esc) if dz and zy_ else "") + secs + yiwen_html(c) + extra + (GB.section(c, D["gb"].get(c), epname, yt, st, quotes) if L.code.startswith("zh") and yt and not future else "")), fenqi_html, L.t("f_others")))}
{citeit}
</div>
<p class="tags">{''.join(f'<span>#{esc(t)}</span>' for t in n['tags'])}</p>{RW.chip_line(D.get("renwu"), c, P) if L.code.startswith("zh") else ""}{GS.footer_line(D.get("gushi"), c, P) if L.code.startswith("zh") else ""}{ZHAJI.footer_line(L, c, P)}
<nav class="pn">{card(prev_c, L.t("prev"), 'prev')}{card(next_c, L.t("next"), 'next')}</nav>
</article>
<aside><h3>{bname}</h3><ol>{side}</ol></aside>
</main>{FROM_JS if L.code.startswith("zh") else ""}{BOOK_JS}"""
        ld = {"@context": "https://schema.org", "@type": "Article", "headline": name,
              "inLanguage": L.hreflang, "url": url, "dateModified": today, "image": f"{DOMAIN}/{og_img or 'assets/og.jpg'}",
              "author": {"@type": "Organization", "name": "一孔录", "url": DOMAIN},
              "publisher": {"@type": "Organization", "name": "一孔录", "url": DOMAIN, "logo": {"@type": "ImageObject", "url": f"{DOMAIN}/assets/seal-180.png"}},
              "about": {"@type": "Book", "name": "论语"},
              "isBasedOn": {"@type": "Book", "name": "论语集注", "author": {"@type": "Person", "name": "朱熹"}},
              "video": {"@type": "VideoObject", "name": f"一孔录《{epname}》", "description": f"一孔录讲读《论语·{pname}》，含本章。",
                        "embedUrl": f"https://www.youtube.com/embed/{yt}", "url": f"https://www.youtube.com/watch?v={yt}",
                        "thumbnailUrl": f"https://i.ytimg.com/vi/{yt}/hqdefault.jpg"}}
        if not yt or future: ld.pop("video")
        else: ld["video"]["uploadDate"] = pub_at or (D["first"].get(c, today) + "T12:00:00+08:00")  # 谷歌视频结构化数据必填
        if st and "video" in ld:
            _all = {**D["starts"].get(yt, {}), **ep.get("starts", {})}
            _end = min((int(v) for v in _all.values() if v and int(v) > int(st)), default=None)  # 本章到下一章开讲为止
            if _end: ld["video"]["hasPart"] = [{"@type": "Clip", "name": f"{c} {title_of(c)}", "startOffset": int(st), "endOffset": _end, "url": f"https://www.youtube.com/watch?v={yt}&t={int(st)}s"}]
        ttl = f"{seo_head(yw[c])}｜{"意思、读音与朱熹注" if g["reads"] else "意思与朱熹注"}｜论语 {c} · {pname}｜一孔录" if L.code.startswith("zh") else f"{name} | 一孔录 Yikonglu"
        first = D["first"].get(c, today)
        hj_static = "<ul>" + (f'<li><a href="#zhuben">{L.t("hj_zb")}</a></li>' if zb else "") + (f'<li><a href="#zb-zhuxi">{L.t("hj_cites")}</a></li>' if g["cites"] else "") \
            + (f'<li><a href="https://www.youtube.com/watch?v={yt}&amp;t={st}s" target="_blank" rel="noopener">{L.t("hj_video", t=f"{st//60}:{st%60:02d}")}</a></li>' if st else "") + "</ul>"
        bc = {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "一孔录", "item": f"{DOMAIN}/{L.prefix}"},
            {"@type": "ListItem", "position": 2, "name": L.t("lunyu"), "item": f"{DOMAIN}/{L.prefix}lunyu/"},
            {"@type": "ListItem", "position": 3, "name": bname, "item": f"{DOMAIN}/{L.prefix}lunyu/{slug}/"},
            {"@type": "ListItem", "position": 4, "name": f"{c} {title_of(c)}", "item": url}]}
        ld.pop("@context"); ld["datePublished"] = first
        faq = ([{"@type": "Question", "name": f"“{seo_q(yw[c])}”是什么意思？", "acceptedAnswer": {"@type": "Answer", "text": bh}}] if bh else []) + \
              ([{"@type": "Question", "name": f"论语 {c}（{pname}）这一章讲什么？", "acceptedAnswer": {"@type": "Answer", "text": field(c, "片里落点")[0]}}] if field(c, "片里落点")[0] else []) + \
              ([{"@type": "Question", "name": "一孔录怎么读这一章？", "acceptedAnswer": {"@type": "Answer", "text": (YKAN["zh"][0] + YKNEW[c]) if c in YKNEW else (YKAN["zh"][0] + D["zy"][c]["text"]) if c in D["zy"] else "".join(ykan("zh", field(c, "片里落点")[0], field(c, "常见读法")[0], field(c, "字眼")[0]))}}] if (field(c, "片里落点")[0] or c in D["zy"] or c in YKNEW) else [])
        ld = {"@context": "https://schema.org", "@graph": [ld, bc] + ([{"@type": "FAQPage", "mainEntity": faq}] if faq and L.code.startswith("zh") else [])}
        cit = "".join(f'<meta name="{k}" content="{esc(v)}">' for k, v in [
            ("citation_title", name), ("citation_author", "一孔录"), ("citation_publisher", "一孔录 yikonglu.com"),
            ("citation_publication_date", first.replace("-", "/")), ("citation_online_date", DATE_TOK_SL),
            ("citation_language", L.hreflang), ("citation_public_url", url),
            ("DC.title", name), ("DC.creator", "一孔录"), ("DC.date", first), ("DC.language", L.hreflang), ("DC.source", SOURCE)])
        write(rel, page(L, ttl, desc, rel, body + SHARE_JS + FOLD_JS + (ZJ.ZJ_JS.replace("@TABS@", json.dumps([["bh", "白话"], ["zhu", "朱注"], ["jj", "集解"], ["yk", "一孔读法"], ["hj", "本句互见"]], ensure_ascii=False)).replace("@IMG@", "做成分享图").replace("@NONE@", "这一句没有收。") if dz else JU_JS.replace("@HJH@", L.t("hj_h")).replace("@HJ@", hj_static)).replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + (ZJ.HL_JS if "nocard" in fig_html else "") + (ZJ.KJ_JS if 'class="zjkj"' in fig_html else ""), ld, "pg-chapter", og_img=og_img, head_extra=cit + (FL_NOIDX if L.code in FL_NOIDX_L else ""))); (L.code in FL_NOIDX_L) or urls.append(url)


    # 未讲各章：出简繁和英日（WJ_FL）。原文（朱注分章底本）、白话初稿、本句互见、异文、各家注本；原页同屏、视频位（11-08）
    # 英日页（11-13 主人：英日版做起来、各语言功能尽量一致）：原文下放英日译文（tri-weijiang.json），一孔之见仍中文、加一句说明；原页点句亮列，小卡只在简繁页
    if L.code.startswith("zh") or WJF:
        zhL = L.code.startswith("zh"); WJ_CODES = ["zh-Hans", "zh-Hant"] + [x for x in WJ_FL if x in LANGS]
        ZJD = D.get("zhuju") or {"on": set(), "jl": {}, "zj": {}}
        WJ_PAGES = wj_pages()
        for p_, cs in D["all_by_pian"].items():
            for k, c in enumerate(cs):
                if c in pubset: continue
                q = D["qw"][c]; text = q["text"]; pnum, cnum = c.split("."); pname, slug, pfull, _ = PIAN[pnum]
                rel = rel_of(c); url = f"{DOMAIN}/{L.prefix}{rel}"; bname = L.book(pnum)
                cite_src = f"论语 {c} · 一孔录" if zhL else f"{L.t('lunyu')} {c}, 一孔录 Yikonglu"
                tr = "" if zhL else WJ_TR.get(c, {}).get(L.code, "")
                rend_html = (f'<p class="rend">{esc(tr)}</p><figcaption>{L.t("rendering")}</figcaption>' if tr else "") + legge_html(L.code, c)
                ju_html = "".join(f'<span class="ju" id="s{j}" tabindex="0">{zx(L.code, c, j, x)}</span>' for j, x in enumerate(split_ju(text), 1))
                pgn = str(q.get("pdf_page", ""))
                pgl = (f'<a class="pg" href="/yuanye/p{int(pgn):03d}.jpg" target="_blank">{pgn}</a>' if pgn in pages_avail else pgn) if pgn else ""
                cap = L.t("wj_src", src=SOURCE, n=pgl) if pgn else L.t("source_line")
                y = D["fz"].get(c)
                if y and y != c: cap += " " + L.t("wj_yang", y=y)
                bh = D["baihua"].get(c)
                bh_note = ""
                bh_html = f'<section class="sec sec-白"><h2><i>白</i>{L.t("baihua")}</h2><p lang="zh-Hans">{esc(bh)}</p>{bh_note}</section>' if bh else ""
                prev_c = cs[k-1] if k > 0 else None; next_c = cs[k+1] if k+1 < len(cs) else None
                pn = "".join(f'<a class="pncard {cl}" href="{href(cc)}"><small>{L.t(lab)}</small><b>{cc}　{esc(ctitle(cc))}</b></a>' if cc else "<span></span>" for cc, lab, cl in ((prev_c, "prev", "prev"), (next_c, "next", "next")))
                # 主人 11-08：网站先行，不等视频。未讲章也上原页同屏与逐句小卡：有校平句列且字对得上的点句亮列；只有页图的整页并排；
                # 逐句白话、朱注取 _逐句（内容线程交，朱注只收稿里核过页的原话）；“这一章讲什么”一孔之见取 _未讲/<章>.json；视频位先写“正在制作”
                hjd = hj_of(c); wj_dz = False; wj_rows = []; sents = split_ju(text)
                bq = f'<blockquote lang="zh-Hans" data-src="{esc(cite_src)}" data-url="{url}" data-short="{f'yikonglu.com/lunyu/{c}' if L.code.startswith('zh') else ''}" data-sep="{"，" if zhL else ", "}" data-reads="[]" data-rl="" data-hj="{esc(json.dumps(hjd, ensure_ascii=False))}">'
                zpages = zper = None
                if c in ZJD["jl"]:
                    _buf = io.StringIO()
                    with contextlib.redirect_stdout(_buf): zp_, zr_ = ZJ.spans_of(c, sents, ZJD)
                    if zp_ and not _buf.getvalue() and all(p_ in WJ_PAGES for p_ in zp_): zpages, zper = zp_, zr_
                pp = f"p{int(pgn):03d}" if pgn else ""
                palt = f"论语 {c} 原文原页：朱熹《论语集注》《四部备要》本第 {{n}} 页" if zhL else L.t("pg", n="{n}")
                pane = (ZJ.page_pane(c, zpages, zper, L.t("wj_pane"), ZJ.YDIR, palt) if zpages
                        else ZJ.page_pane(c, {pp: WJ_PAGES[pp]}, [], L.t("wj_pane"), ZJ.YDIR, palt) if pp in WJ_PAGES else "")
                zs = (ZJ.card_data(c, ZJD, len(sents)) or []) if zhL else []
                if zs and len(zs) != len(sents): zs = []  # 句数对不上就不挂小卡，免得张冠李戴
                if not zhL and zpages:  # 英日：原页同屏点句亮列，不挂小卡（同已讲章外文页）
                    ju_html = "".join(f'<span class="ju" id="s{j}" data-n="{j}" tabindex="0">{esc(x)}</span>' for j, x in enumerate(sents, 1))
                    wj_fig = (f'<figure class="yuanwen dz nocard"><div class="dzgrid"><div>{bq}{ju_html}</blockquote>{langdu_html(L.code, c)}<figcaption>{cap}</figcaption>{rend_html}</div>'
                              f'<div class="yypane">{pane}</div></div></figure>')
                elif zpages or zs:
                    wj_dz = True
                    for j, x in enumerate(sents, 1):
                        d = {k_: zs[j-1].get(k_) for k_ in ("bh", "zhu", "jj", "yk") if zs[j-1].get(k_)} if j <= len(zs) else {}
                        d["hj"] = [[f"{h[0]}：{h[1]}", h[2], ""] for h in hjd.get(str(j), [])]
                        wj_rows.append(d)
                    ju_html = "".join(f'<span class="ju" id="s{j}" data-n="{j}" tabindex="0">{zx(L.code, c, j, x)}</span>' + (f'<span class="yi" hidden>{esc(wj_rows[j-1]["bh"])}</span>' if wj_rows[j-1].get("bh") else "") for j, x in enumerate(sents, 1))
                    yib = '<button type="button" class="yibtn" aria-pressed="false" title="每句下面显示白话">译</button>' if any(r.get("bh") for r in wj_rows) else ""
                    wj_fig = (f'<figure class="yuanwen dz{"" if pane else " nopane"}"><div class="dztools"><span class="prog">{pfull} · 本篇第 {cnum}/{PIAN[pnum][3]} 章</span>{yib}{langdu_btn(L.code, c)}</div>'
                              f'<div class="dzgrid"><div>{bq}{ju_html}</blockquote><figcaption>{cap}</figcaption></div>'
                              + (f'<div class="yypane">{pane}</div>' if pane else "") + '</div>'
                              f'<script type="application/json" class="zjdata">{json.dumps(wj_rows, ensure_ascii=False).replace("</", "<\\/")}</script>{ZJ.kj_tag(c, sents, ZJD, ZJ.YDIR) if zpages else ""}</figure>')
                elif pane:
                    wj_fig = (f'<figure class="yuanwen wjpg"><div class="dzgrid"><div>{bq}{ju_html}</blockquote>{langdu_html(L.code, c)}<figcaption>{cap}</figcaption>{rend_html}</div>'
                              f'<div class="yypane">{pane}</div></div></figure>')
                else:
                    wj_fig = f'<figure class="yuanwen">{bq}{ju_html}</blockquote>{langdu_html(L.code, c)}<figcaption>{cap}</figcaption>{rend_html}</figure>'
                an = D.get("wjan", {}).get(c) or {}
                wj_gist, wj_faq = "", []
                if an.get("片里落点") or c in D["zy"] or c in YKNEW:
                    an_lab, an_txt = (YKAN["zh"][0], YKNEW[c]) if c in YKNEW else (YKAN["zh"][0], D["zy"][c]["text"]) if c in D["zy"] else ykan("zh", an["片里落点"], an.get("常见读法"), an.get("字眼"))
                    _zh = (f'{esc(f"《论语》{c}“{title_of(c)}”")}，', f'<small class="zhai">（一孔录 yikonglu.com/lunyu/{c}）</small>') if zhL and not ZHAI_OFF else ("", "")  # 可摘段：未讲章的一孔之见也自带出处
                    wj_gist = (f'<section class="gist ykan"><h2>{L.t("ch_gist")}</h2><p><b class="anlab">{esc(an_lab)}</b>{_zh[0]}{quotes(an_txt)}{_zh[1]}</p></section>' if zhL else
                               f'<section class="gist ykan"><h2>{L.t("ch_gist")}</h2><p lang="zh-Hans"><b class="anlab">{esc(an_lab)}</b>{quotes(an_txt)}</p><p class="note">{L.t("wj_an_note")}</p></section>')
                    wj_faq = [] if not zhL else ([{"@type": "Question", "name": f"论语 {c}（{pname}）这一章讲什么？", "acceptedAnswer": {"@type": "Answer", "text": an["片里落点"]}}] if an.get("片里落点") else []) + \
                             [{"@type": "Question", "name": "一孔录怎么读这一章？", "acceptedAnswer": {"@type": "Answer", "text": an_lab + an_txt}}]
                # 主人 11-08 问“细读与核对为啥只有各家注本”：把未讲章已有的素材也收进来——常见理解、注里的关键字（_未讲）、朱注逐句原话（_逐句，只收核过页的）、本句互见
                wj_deep = ""
                if len(an.get("常见读法") or "") >= 10:
                    wj_deep += f'<section class="sec sec-常"><h2><i>常</i>{L.t("f_common")}</h2><p{"" if zhL else " lang=zh-Hans"}>{quotes(an["常见读法"])}</p></section>'
                if an.get("字眼"):
                    wj_deep += f'<section class="sec sec-注"><h2><i>注</i>{L.t("f_keys")}</h2><p{"" if zhL else " lang=zh-Hans"}>{quotes(an["字眼"])}</p></section>'
                _zrows, _seen = [], set()
                _ss = (ZJD["zj"].get(c) or {}).get("句", []); _ok = len(_ss) == len(sents)  # 句数对不上就不标句
                for j, z in enumerate(_ss, 1):
                    for zz in (z.get("zhu") or []):
                        if not zz or not zz[0] or zz[0] in _seen: continue
                        _seen.add(zz[0]); _pgs = re.findall(r"\d+", zz[1] if len(zz) > 1 else "")
                        _pg = ("—".join(_pgs[:2]) if _pgs else "")
                        _zrows.append((j if _ok else 0, zz[0], _pg))
                if _zrows:
                    def _pgl(x):
                        a = x.split("—")[0]
                        return f'<a class="pg" href="/yuanye/p{int(a):03d}.jpg" target="_blank">{L.t("pg", n=x)}</a>' if a and a in pages_avail else (L.t("pg", n=x) if x else "")
                    wj_deep += (f'<section class="sec cites" id="zb-zhuxi"><h2><i>核</i>{"朱熹集注逐句原话" if zhL else L.t("wj_deep_zx")}</h2><p class="note">{"朱注里说到本章各句的原话，都对过底本原页；视频开讲时再补诸家说法。" if zhL else L.t("wj_deep_zx_p")} <a class="bb" href="{P}lunyu/banben/#zhuxi">{L.t("bb_link")}</a></p>'
                                f'<table><thead><tr><th>{"句" if zhL else L.t("th_ju")}</th><th>{L.t("th_quote")}</th><th>{L.t("th_page")}</th></tr></thead><tbody>'
                                + "".join(f'<tr><td>{f"<a href=#s{j}>{esc(sents[j-1][:8])}</a>" if j else ""}</td><td lang="zh-Hans">“{esc(t)}”</td><td>{_pgl(pg_)}</td></tr>' for j, t, pg_ in _zrows) + "</tbody></table></section>")
                _hjr = [(int(j), r) for j, rs in hjd.items() if str(j).isdigit() for r in rs if not (_zrows and r[0] == L.t("hj_note"))]  # 朱注条上面表里已有
                if _hjr:
                    wj_deep += (f'<section class="sec hujian"><h2><i>见</i>{L.t("hj_h")}</h2><ul lang="zh-Hans">'
                                + "".join(f'<li><a href="#s{j}">{esc(sents[j-1][:8]) if 0 < j <= len(sents) else ""}</a>　{esc(r[0])}：{esc(r[1])}（' + (f'<a href="{r[3]}">{esc(r[2])}</a>' if r[3] else esc(r[2])) + '）</li>' for j, r in sorted(_hjr, key=lambda x: x[0])) + '</ul></section>')
                TRI_TXT.setdefault(c, {"h": f"《论语·{pname}》第 {cnum} 章 · Analects {c} · 論語 {c}", "y": text, "en": WJ_TR.get(c, {}).get("en", ""), "ja": WJ_TR.get(c, {}).get("ja", "")})  # 分享图：未讲章英日译文见 i18n/tri-weijiang.json（11-09 补）
                _ep = D["ch2ep"].get(c); _yt = _ep[1].get("youtube") if _ep else ""; _pa = _ep[1].get("public_at") if _ep else ""
                _von = bool(_yt) and (not _pa or datetime.datetime.fromisoformat(_pa) <= datetime.datetime.now(datetime.timezone.utc))  # 11-16：视频已公开、札记还没写的章，先把视频放上
                _st = (_ep[1].get("starts", {}).get(c) or D["starts"].get(_yt, {}).get(c)) if _von else None
                wj_vid = (f'<section class="video"><h2><i>看</i>{L.t("video")}</h2><div class="vid"><iframe loading="lazy" src="https://www.youtube-nocookie.com/embed/{_yt}{f"?start={_st}" if _st else ""}" title="{esc(_ep[0])}" allowfullscreen></iframe></div>'
                          f'<p class="vlinks">{L.t("video_in", ep=_ep[0])}<a href="https://www.youtube.com/watch?v={_yt}{f"&amp;t={_st}s" if _st else ""}">YouTube</a>'
                          + (f'<a href="https://www.bilibili.com/video/{_ep[1]["bilibili"]}">{"哔哩哔哩" if zhL else "Bilibili"}</a>' if _ep[1].get("bilibili") else "") + '</p></section>') if _von else None
                if wj_vid is None: wj_vid = (f'<section class="video soon"><h2><i>看</i>{L.t("video")}</h2><p class="vlinks">{L.t("wj_vid")}'
                          f'<a href="https://www.youtube.com/@yikonglu" target="_blank" rel="noopener">YouTube</a><a href="https://space.bilibili.com/18385461" target="_blank" rel="noopener">{"哔哩哔哩" if zhL else "Bilibili"}</a></p></section>')
                if _yt and not _von and _pa:  # 11-16：定时公开的集，视频块先藏着，到点由页内脚本换掉“视频在做”（静态站不用等重建）
                    wj_vid += (f'<section class="video" hidden data-pub="{_pa}"><h2><i>看</i>{L.t("video")}</h2><div class="vid"><iframe loading="lazy" src="https://www.youtube-nocookie.com/embed/{_yt}" title="{esc(_ep[0])}" allowfullscreen></iframe></div>'
                               f'<p class="vlinks">{L.t("video_in", ep=_ep[0])}<a href="https://www.youtube.com/watch?v={_yt}">YouTube</a>'
                               + (f'<a href="https://www.bilibili.com/video/{_ep[1]["bilibili"]}">{"哔哩哔哩" if zhL else "Bilibili"}</a>' if _ep[1].get("bilibili") else "") + '</p></section>'
                               '<script>(function(){var s=document.querySelector("section.video[data-pub]");if(s&&Date.now()>=Date.parse(s.dataset.pub)){s.hidden=false;var o=document.querySelector("section.video.soon");if(o)o.remove()}})()</script>')
                body = f"""<div class="chhead bk"><div class="wrap">{mcv(P)}
<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}lunyu/">{L.t("lunyu")}</a> › <a href="{P}lunyu/{slug}/">{bname}</a></p>
<h1><span class="no">{f"论语 {c} · {pname}" if zhL else L.t("chapter_no", book=bname, n=cnum)} · <em class="wjtag">{("视频已出" if zhL else L.t("video")) if _von else L.t("wj_tag")}</em></span>{esc(ctitle(c))}</h1>{TM.chapter_line(c, D["lx"]["nl"]) if L.code.startswith("zh") else ""}
</div></div>
<main class="wrap chapter">
<article>
{""}
{wj_fig}{zi_tail(L.code, c, P)}
{wj_gist}
{bh_html}
{wj_vid}
<div class="chacts">{done_html(L, c)}{share_html(L, c, url, f"论语 {c} · {pname}" if zhL else L.t("chapter_no", book=bname, n=cnum), ctitle(c), text, an.get("片里落点") or (D["zy"].get(c) or {}).get("text", ""), tr)}</div>

{GX.section(GXD, c, P, href, gx_short) if zhL else (GX.section_f(GXD, c, P, href, lambda x: hant_plain(gx_short(x)), L) if GXD and GX.has_lang(L.code) else "")}
<div class="deep"><div class="deephead"><h2>{L.t("ch_deep")}</h2><button type="button" class="foldall" data-o="{L.t("ch_open_all")}" data-c="{L.t("ch_close_all")}">{L.t("ch_open_all")}</button></div><p class="note">{L.t("ch_deep_note")}</p>
{fold(wj_deep + yiwen_html(c) + zb_section(c, url, cite_src))}
<section class="citeit"><p class="mailp">{L.t("report")} {MAIL}</p></section>
</div>
<nav class="pn">{pn}</nav>
</article>
<aside><h3>{bname}</h3><ol>{sidebar(pnum, c)}</ol></aside>
</main>{BOOK_JS}"""
                hj_static = "<ul>" + (f'<li><a href="#zhuben">{L.t("hj_zb")}</a></li>' if D["zhuben"].get(c) else "") + "</ul>"
                desc = f"{text[:70]}……论语 {c}（{pname}第 {cnum} 章）原文与白话直译。" if zhL else meta_desc(L, ctitle(c), tr, text)
                ld = {"@context": "https://schema.org", "@type": "Article", "headline": f"论语 {c} · {pname} {ctitle(c)}" if zhL else f"{L.t('lunyu')} {c} {ctitle(c)}", "inLanguage": L.hreflang, "url": url,
                      "author": {"@type": "Organization", "name": "一孔录", "url": DOMAIN}, "about": {"@type": "Book", "name": "论语"},
                      "isBasedOn": {"@type": "Book", "name": "论语集注", "author": {"@type": "Person", "name": "朱熹"}}}
                if wj_faq: ld.pop("@context"); ld = {"@context": "https://schema.org", "@graph": [ld, {"@type": "FAQPage", "mainEntity": wj_faq}]}
                write(rel, page(L, L.t("wj_title", book=pname, c=c, head=seo_head(text)) if zhL else f"{L.t('lunyu')} {c} {ctitle(c)} | 一孔录 Yikonglu", desc, rel, body + SHARE_JS + FOLD_JS + (ZJ.ZJ_JS.replace('<button data-a="img">@IMG@</button>', "").replace("@TABS@", json.dumps([["bh", "白话"], ["zhu", "朱注"], ["jj", "集解"], ["yk", "一孔读法"], ["hj", "本句互见"]], ensure_ascii=False)).replace("@NONE@", "这一句的逐句白话和注还在整理，整章白话见下文。") if wj_dz else JU_JS.replace("@HJH@", L.t("hj_h")).replace("@HJ@", hj_static)).replace("@COPY@", L.t("ju_copy")).replace("@LINK@", L.t("ju_link")).replace("@DONE@", L.t("copied")) + (ZJ.HL_JS if "nocard" in wj_fig else "") + (ZJ.KJ_JS if 'class="zjkj"' in wj_fig else ""), ld, "pg-chapter pg-wj", og_img=D["og"].get(c, {}).get("tri"), codes=WJ_CODES)); urls.append(url)
                search_idx.append({"c": c, "t": ctitle(c), "u": P + rel, "y": text, "x": (tr + " " if tr else "") + (bh or "") + " " + " ".join(v["text"] for v in D["zhuben"].get(c, {}).values())})

    urls += build_ddj(L, D, write, P, search_idx if (L.code.startswith("zh") or L.code in DDJ_TR) else None)
    urls += build_szj(L, write, P, search_idx if (L.code.startswith("zh") or L.code in SZJ_TR) else None)
    urls += build_zhouyi(L, write, P, search_idx if L.code.startswith("zh") else None)  # 11-21 周易（简繁）
    urls += build_mengzi(L, write, P, search_idx if L.code.startswith("zh") else None)
    for _dsl in DXZY_META: urls += build_dxzy(L, write, P, search_idx if L.code.startswith("zh") else None, _dsl)  # 11-23 大学、中庸（只简繁）  # 孟子（只简繁；先不对外）  # 三字经（只简繁）  # 道德经（只简繁；没开就是空）
    urls += __import__("zhangdan").build_all(sys.modules[__name__], L, write, P, search_idx if L.code.startswith("zh") else None)  # 11-27 通用章单生成器（孙子兵法起，新书不写 build_X；登记见 tools/zhangdan.json）
    if ANALYTICS.get("live") and "OUT_ROOT" in globals() and os.path.exists(_lf := os.path.join(OUT_ROOT, "data", f"live-{L.code}.json")):  # 道德经、三字经也进“今天有人读了”；本语种没有的书链简体页
        _up = "../" * L.prefix.count("/"); _ex = {k: [v[0], _up + v[1]] for k, v in LIVE_A.get("zh-Hans", {}).items()} if L.code != "zh-Hans" else {}
        _ex.update(LIVE_A.get(L.code, {})); _J = json.load(open(_lf, encoding="utf-8")); _J.setdefault("a", {}).update(_ex)
        json.dump(_J, open(_lf, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

    def toc(cs):
        def li(c):
            if c in pubset:
                return f'<li data-c="{c}"><a href="{P}{rel_of(c)}"><em>{c}</em><b>{esc(title_of(c))}</b><span>{esc((field(c, "片里落点")[0] or "").split("；")[0].split(". Today")[0])}</span></a></li>'
            t = D["qw"][c]["text"]; tt = WJ_TR.get(c, {}).get(L.code, "") if WJF else ""
            sn = (f'<span>{esc(tt[:90] + ("…" if len(tt) > 90 else ""))}</span>' if tt else f'<span lang="zh-Hans">{esc(t[:40] + ("……" if len(t) > 40 else ""))}</span>')
            return f'<li class="wj"><a href="{href(c)}"><em>{c}</em><b>{esc(ctitle(c))}</b><span><i class="wjtag">{L.t("toc_wj")}</i>{sn}</span></a></li>'
        return '<ol class="toc">' + "".join(li(c) for c in cs) + "</ol>"
    def pcard(p):
        pname, slug, pfull, total = PIAN[p]; done = len(by_pian.get(p, [])); pct = round(done * 100 / total)
        return (f'<a class="pcard" data-p="{p}" href="{P}lunyu/{slug}/"><b>{pname}</b><small>{L.book(p)}</small><span class="bar"><i style="width:{pct}%"></i></span><em>{L.t("covered", done=done, total=total)}</em></a>')

    # 11-14 主人“定”：书页只留篇目卡，章目录在各篇页
    ALLP = sorted(set(by_pian) | set(D["all_by_pian"]), key=int)
    for p in ALLP:
        pname, slug, pfull, total = PIAN[p]; cs = D["all_by_pian"].get(p) or by_pian[p]
        body = f'''<div class="chhead bk"><div class="wrap">{mcv(P, pfull if L.code.startswith("zh") else "", True)}<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}lunyu/">{L.t("lunyu")}</a></p>
<h1><span class="no">{L.t("book_no", n=p, done=len(by_pian.get(p, [])), total=total)}</span>{L.book(p)}</h1></div></div>
<main class="wrap narrow">{TM.pian_line(p, pname) if L.code.startswith("zh") else ""}<p class="lead">{L.t("book_lead")}</p><div class="mulu">{toc(cs)}</div></main>{BOOK_JS}'''
        ttl = f"《论语·{pname}》逐章原文与读法｜一孔录" if L.code == "zh-Hans" else f"{L.t('lunyu')} · {L.book(p)} | 一孔录 Yikonglu"
        write(f"lunyu/{slug}/index.html", page(L, ttl, L.t("book_lead"), f"lunyu/{slug}/", body)); urls.append(f"{DOMAIN}/{L.prefix}lunyu/{slug}/")
    body = f'''<div class="chhead bk"><div class="wrap">{mcv(P, "", True)}<p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a></p><h1><span class="no">{L.t("lunyu_sub")}</span>{L.t("lunyu")}</h1></div></div>
<script>if(location.hash=="#xt")location.replace("{P}lunyu/xingtu/")</script>
<main class="wrap narrow"><p class="lead">{L.t("by_chapter")}</p>{ly_links(L, D, P)}<div class="pcards lyp">{"".join(pcard(p) for p in ALLP)}</div></main>{BOOK_JS}'''
    write("lunyu/index.html", page(L, ("《论语》逐章原文与读法｜一孔录" if L.code == "zh-Hans" else f"{L.t('lunyu')} | 一孔录 Yikonglu"), L.t("by_chapter"), "lunyu/", body)); urls.append(f"{DOMAIN}/{L.prefix}lunyu/")

    # 书目：各本书一张卡；开讲的链到该书目录，其余是坑位
    n_all = sum(PIAN[p][3] for p in PIAN)
    def bcard(slug, zh, live):
        name = L.t("bk_" + slug); sub = L.t("bk_sub_" + slug)
        zhname = f"《{zh}》" if L.code.startswith("zh") else f"《{zh}》 {name}"
        if live and slug in ZD_CARD:
            _n, _pg = ZD_CARD[slug]
            return f'<a class="bcard" href="{P if L.code.startswith("zh") else "/"}{ZD_URL.get(slug, slug)}/"><b>{zhname}</b><small>{sub}</small><span class="bar"><i style="width:100%"></i></span><em>{_pg.get(L.code, _pg.get("en", "{n}")).format(n=_n)}</em></a>'
        if live and slug == "zhouyi":
            return f'<a class="bcard" href="{P if (L.code.startswith("zh") or L.code in ZY_CODES) else "/"}zhouyi/"><b>{zhname}</b><small>{sub}</small><span class="bar"><i style="width:100%"></i></span><em>{ZY_PROG.get(L.code, ZY_PROG["en"])}</em></a>'
        if live and slug in DXZY_LIVE:
            return f'<a class="bcard" href="{P if L.code.startswith("zh") else "/"}{slug}/"><b>{zhname}</b><small>{sub}</small><span class="bar"><i style="width:100%"></i></span><em>{DXZY_PROG.get(L.code, DXZY_PROG["en"]).format(n=len(DXZY[slug]["qw"]))}</em></a>'
        if live and slug == "mengzi":
            return f'<a class="bcard" href="{P if (L.code.startswith("zh") or L.code in MZ_FL) else "/"}mengzi/"><b>{zhname}</b><small>{sub}</small><span class="bar"><i style="width:100%"></i></span><em>{MZ_PROG.get(L.code, MZ_PROG["en"]).format(n=len(MZ["qw"]))}</em></a>'
        if live and slug == "sanzijing":
            return f'<a class="bcard" href="{P if (L.code.startswith("zh") or L.code in SZJ_TR) else "/"}sanzijing/"><b>{zhname}</b><small>{sub}</small><span class="bar"><i style="width:100%"></i></span><em>{SZJ_PROG.get(L.code, SZJ_PROG["en"]).format(n=len(SZJ))}</em></a>'
        if live and slug == "daodejing":
            nd = len(D["ddj"]["qw"])
            return f'<a class="bcard" href="{P if (L.code.startswith("zh") or L.code in DDJ_TR) else "/"}daodejing/"><b>{zhname}</b><small>{sub}</small><span class="bar"><i style="width:{round(nd * 100 / 81)}%"></i></span><em>{wjprog(L, nd, 81)}</em></a>'
        if live:
            pct = round(len(pub) * 100 / n_all)
            return f'<a class="bcard" href="{P}lunyu/"><b>{zhname}</b><small>{sub}</small><span class="bar"><i style="width:{pct}%"></i></span><em>{L.t("bk_prog", done=len(pub), total=n_all)}</em></a>'
        kids = "".join(f'<i>《{z}》 {L.t("bk_" + sl2)}</i>' if not L.code.startswith("zh") else f'<i>《{z}》</i>' for sl2, z in BOOK_SUB.get(slug, []))
        return f'<span class="bcard soon" aria-disabled="true"><b>{zhname}</b><small>{sub}</small>{f"<span class=kids>{kids}</span>" if kids else ""}<em>{L.t("soon")}</em></span>'
    def bgroup(gk, bs):
        return f'<h2 class="ph">{L.t(gk)}</h2><div class="bcards">' + "".join(bcard(sl, zh, sl in LB) for sl, zh in bs) + "</div>"
    bcards = "".join(bgroup(gk, bs) for gk, bs in BOOK_GROUPS)
    # 首页（主人 11-07 定）：只放开讲的书，其余收成一行“《道德经》等 N 部筹备中”，完整书目在书目页
    n_soon = sum(1 for _, bs in BOOK_GROUPS for sl, _ in bs if sl not in LB)
    LU = lyui(L); zhL = L.code.startswith("zh")
    def zhushu(home):  # 《论语》主经一格（首页、书架页）；11-21 主人：首页、书架页都去掉“二十篇 498 章原文全在站上……”那行（嫌啰嗦、像内部描述）
        lk = ([(f"{P}lunyu/xue-er/1.html", LU["go"], " class=go"), (f"{P}lunyu/", LU["toc"], "")] if home else [(f"{P}lunyu/", LU["open"], " class=go")]) \
             + (([(f"{P}nianli/", "《论语》年历", "")] if D["lx"]["nl"] else []) + [(f"{P}zhuanti/keben.html", LU["kb"], ""), (f"{P}duben.html", LU["db"], "")] if home and zhL else [])
        return (f'<div class="zhushu"><a class="cvbig" href="{P}lunyu/" aria-label="{esc(L.t("lunyu"))}"><span class="qb" lang="zh-Hans">论语</span><img class="sy" src="/assets/shuying/lunyu.webp" alt="" loading="lazy" width="120" height="372"></a><div><h3><a href="{P}lunyu/">{"《" + L.t("lunyu") + "》" if zhL else esc(L.t("lunyu"))}</a></h3>'
                f'<p class="zk">{esc(LU["k"])}</p>' + "" + '<p class="zl">' + "".join(f'<a href="{u}"{c}>{esc(x)}</a>' for u, x, c in lk if x) + '</p></div></div>')
    # 11-23 主人：首页“从《论语》读出去”各书都标互见数，口径统一为全部互见（明引＋一孔录对读），主人 11-23：主要目的是挖掘关系
    _hjn = {"daodejing": len(DDJ_LYHJ), "sanzijing": len(SZJ_LYHJ), "zhouyi": ZY_N.get("hj", 0), "mengzi": len(MZ["lyhj"]) if MZ else 0,
            **{sl: len(DXZY[sl]["lyhj"]) for sl in DXZY_LIVE}}
    shelfline = (f'<p class="shelfline">{esc(LU["more"])}' + " · ".join(f'<a href="{P if (zhL or (sl == "sanzijing" and L.code in SZJ_TR) or (sl == "daodejing" and L.code in DDJ_TR) or (sl == "zhouyi" and L.code in ZY_CODES)) else "/"}{ZD_URL.get(sl, sl)}/">{"《" + zh + "》" if zhL else esc(L.t("bk_" + sl))}</a>' + (f'<small>（互见 {_hjn[sl]} 条）</small>' if zhL and _hjn.get(sl) else "")
                 for _, bs in BOOK_GROUPS for sl, zh in bs if sl in LB and sl != "lunyu") + f' · <a href="{P}shumu/">{esc(LU["soon"].format(n=n_soon))}</a></p>')
    bcards_home = '<div class="bcards">' + "".join(bcard(sl, zh, True) for _, bs in BOOK_GROUPS for sl, zh in bs if sl in LB) + f'</div><p class="soonline"><a href="{P}shumu/">{L.t("soon_line", n=n_soon)}</a></p>'
    # 书目页做成书架（11-13 主人：书目页用书架式，首页不动）：一格一类，线装书封面＋题签，亮着的能读，其余筹备中
    def tome(slug, zh, live):
        name = L.t("bk_" + slug); sub = L.t("bk_sub_" + slug); zhL = L.code.startswith("zh")
        cap = f"《{zh}》" if zhL else name
        kids = "、".join((f"《{z}》" if zhL else L.t("bk_" + sl2)) for sl2, z in BOOK_SUB.get(slug, []))
        jia = f' data-jia="{BOOK_JIA.get(slug, "ru")}"'
        cv = f'<span class="cv"><span class="qian{" l6" if len(zh) >= 6 else (" l5" if len(zh) == 5 else (" l4" if len(zh) == 4 else ""))}" lang="zh-Hans">{esc(zh)}</span></span>'  # 12-04 四字书名（孙子兵法）手机上连印章放不下会折成两列，另给 l4
        if live and os.path.exists(os.path.join(HERE, "assets", "shuying", slug + ".webp")):  # 12-13 审美第二批：亮着的书，签旁加一窄条本书原页局部（灰度）；筹备中的不加
            cv = cv.replace('</span></span>', f'</span><img class="sy" src="/assets/shuying/{slug}.webp" alt="" loading="lazy" width="120" height="372"></span>', 1)
        if live:
            if slug in ZD_CARD:
                _n, _pg = ZD_CARD[slug]
                return (f'<a class="tome on"{jia} href="{P if zhL else "/"}{ZD_URL.get(slug, slug)}/" data-bk="{ZD_URL.get(slug, slug)}" data-t="{_n}">{cv}<span class="cap"><b>{esc(cap)}</b><small>{esc(sub)}</small>'
                        f'<span class="bar"><i style="width:100%"></i></span><em>{_pg.get(L.code, _pg.get("en", "{n}")).format(n=_n)}</em><em class="mine" hidden></em></span></a>')
            if slug == "zhouyi":
                return (f'<a class="tome on"{jia} href="{P if (zhL or L.code in ZY_CODES) else "/"}zhouyi/" data-bk="{slug}" data-t="{ZY_N["gua"] + ZY_N["zhuan"]}">{cv}<span class="cap"><b>{esc(cap)}</b><small>{esc(sub)}</small>'
                        f'<span class="bar"><i style="width:100%"></i></span><em>{ZY_PROG.get(L.code, ZY_PROG["en"])}</em><em class="mine" hidden></em></span></a>')
            if slug in DXZY_LIVE:
                return (f'<a class="tome on"{jia} href="{P if zhL else "/"}{slug}/" data-bk="{slug}" data-t="{len(DXZY[slug]["qw"])}">{cv}<span class="cap"><b>{esc(cap)}</b><small>{esc(sub)}</small>'
                        f'<span class="bar"><i style="width:100%"></i></span><em>{DXZY_PROG.get(L.code, DXZY_PROG["en"]).format(n=len(DXZY[slug]["qw"]))}</em><em class="mine" hidden></em></span></a>')
            if slug == "mengzi":
                return (f'<a class="tome on"{jia} href="{P if (zhL or L.code in MZ_FL) else "/"}mengzi/" data-bk="{slug}" data-t="{len(MZ["qw"])}">{cv}<span class="cap"><b>{esc(cap)}</b><small>{esc(sub)}</small>'
                        f'<span class="bar"><i style="width:100%"></i></span><em>{MZ_PROG.get(L.code, MZ_PROG["en"]).format(n=len(MZ["qw"]))}</em><em class="mine" hidden></em></span></a>')
            if slug == "sanzijing":
                return (f'<a class="tome on"{jia} href="{P if (zhL or L.code in SZJ_TR) else "/"}sanzijing/" data-bk="{slug}" data-t="{len(SZJ)}">{cv}<span class="cap"><b>{esc(cap)}</b><small>{esc(sub)}</small>'
                        f'<span class="bar"><i style="width:100%"></i></span><em>{SZJ_PROG.get(L.code, SZJ_PROG["en"]).format(n=len(SZJ))}</em><em class="mine" hidden></em></span></a>')
            if slug == "daodejing": nd, tt, u, key = len(D["ddj"]["qw"]), 81, f'{P if (zhL or L.code in DDJ_TR) else "/"}daodejing/', "bk_prog_wj"
            else: nd, tt, u, key = len(pub), n_all, f"{P}lunyu/", "bk_prog"
            return (f'<a class="tome on"{jia} href="{u}" data-bk="{slug}" data-t="{tt}">{cv}<span class="cap"><b>{esc(cap)}</b><small>{esc(sub)}</small>'
                    f'<span class="bar"><i style="width:{round(nd * 100 / tt)}%"></i></span><em>{wjprog(L, nd, tt) if key == "bk_prog_wj" else L.t(key, done=nd, n=nd, total=tt)}</em><em class="mine" hidden></em></span></a>')
        if slug == "liji" and any(sl2 in LB for sl2, _ in BOOK_SUB.get(slug, [])):  # 11-23 主人：《礼记》里《大学》《中庸》两篇加“朱子章句本”入口，与单列的两书互跳
            kl = "".join(f'<a class="kid" style="display:block;margin-top:2px" href="{P if zhL else "/"}{sl2}/">《{z}》朱子章句本 ›</a>' for sl2, z in BOOK_SUB[slug] if sl2 in LB)
            return (f'<span class="tome" id="liji"{jia} aria-disabled="true">{cv}<span class="cap"><b>{esc(cap)}</b><small>{esc(sub)}</small><small class="kids">{kl}</small>'
                    f'<em class="soon">{L.t("soon")}</em></span></span>')
        return (f'<span class="tome"{jia} aria-disabled="true">{cv}<span class="cap"><b>{esc(cap)}</b><small>{esc(sub)}{"<br>" + esc(kids) if kids else ""}</small>'
                f'<em class="soon">{L.t("soon")}</em></span></span>')
    shelves = "".join(f'<section class="shelf"><h2 class="ph">{L.t(gk)}</h2><div class="shrow">' + "".join(tome(sl, zh, sl in LB) for sl, zh in bs if sl != "lunyu") + "</div></section>" for gk, bs in BOOK_GROUPS if any(sl != "lunyu" for sl, _ in bs))
    CANREAD = {"zh-Hans": "古籍原页逐句对读", "zh-Hant": "古籍原頁逐句對讀", "en": "Read against the original pages, line by line", "ja": "古籍の原頁と一句ずつ照らして読む", "ko": "고서 원본 쪽과 한 구절씩 대조해 읽기", "fr": "Lu phrase à phrase sur les pages originales", "es": "Leído frase a frase sobre las páginas originales", "de": "Satz für Satz mit den Originalseiten gelesen", "vi": "Đối chiếu từng câu với trang sách cổ gốc", "id": "Dibaca kalimat demi kalimat dengan halaman asli", "ru": "Фраза за фразой по подлинным страницам"}
    if L.code in CANREAD:  # 最上面一格放已经能读的书，手机上不用往下翻找（11-13 各语言一致）
        shelves = (f'<section class="shelf"><h2 class="ph">{LU["shelf"] if L.code in LY_UI else CANREAD[L.code]}</h2><div class="shrow">' + "".join(tome(sl, zh, True) for _, bs in BOOK_GROUPS for sl, zh in bs if sl in LB and sl != "lunyu") + "</div></section>") + shelves
    shelves = f'<section class="shelf zsshelf"><h2 class="ph">{LU["h"]}</h2>{zhushu(False)}</section>' + shelves
    if L.code.startswith("zh"):  # 12-18 访客走查（主人点卡）：书架只列已上线的书，顺序同首页书目表；筹备中的收成末尾一行折叠
        _ord = ["lunyu", "mengzi", "daxue", "zhongyong", "zhouyi", "shijing", "daodejing", "sunzi", "zizhi", "xinjing", "sanzijing", "tangshi", "qianjiashi", "guwen", "baijiaxing", "qianziwen"]
        _live = sorted([(sl, zh) for _, bs in BOOK_GROUPS for sl, zh in bs if sl in LB and sl != "lunyu"], key=lambda x: _ord.index(x[0]) if x[0] in _ord else 99)
        _soon = "".join(f'<section class="shelf"><h2 class="ph">{L.t(gk)}</h2><div class="shrow">' + "".join(tome(sl, zh, False) for sl, zh in bs if sl not in LB) + "</div></section>" for gk, bs in BOOK_GROUPS if any(sl not in LB for sl, _ in bs))
        shelves = (f'<section class="shelf zsshelf"><h2 class="ph">{LU["h"]}</h2>{zhushu(False)}</section>'
                   f'<section class="shelf"><h2 class="ph">{CANREAD[L.code]}</h2><div class="shrow">' + "".join(tome(sl, zh, True) for sl, zh in _live) + "</div></section>"
                   f'<details class="soonfold"><summary>{"另有" if L.code == "zh-Hans" else "另有"} {n_soon} 部筹备中</summary>{_soon}</details>')
    MINE = {"zh-Hans": "你读过 {n} 章", "zh-Hant": "你讀過 {n} 章", "en": "You've read {n}", "ja": "{n} 章読了", "ko": "{n}장 읽음", "fr": "{n} lus", "es": "{n} leídos", "de": "{n} gelesen", "vi": "Đã đọc {n} chương", "id": "{n} bab dibaca", "ru": "Прочитано: {n}"}.get(L.code, "")
    shelf_js = ("<script>(function(){try{var S=JSON.parse(localStorage.getItem('yk_xd')||'{}');S=S.b||{}}catch(e){return}"
                "document.querySelectorAll('.tome.on').forEach(function(a){var n=((S[a.dataset.bk]||{}).seen||[]).length,m=a.querySelector('.mine');if(n&&m){m.textContent=" + json.dumps(MINE) + ".replace('{n}',n);m.hidden=false;a.classList.add('read')}})})();</script>") if MINE else ""
    body = f'''<div class="chhead"><div class="wrap"><h1><span class="no">{L.t("shumu_sub")}</span>{L.t("shumu_title")}</h1></div></div>
<main class="wrap narrow shumu">{shelves}</main>{shelf_js}'''
    write("shumu/index.html", page(L, f'{L.t("shumu_title")}｜一孔录', L.t("shumu_p"), "shumu/", body)); urls.append(f"{DOMAIN}/{L.prefix}shumu/")
    recent = pub[-6:][::-1]
    # 首页“从最新一章读起”“最新一章”都指向视频已公开的最新一章
    _now = datetime.datetime.now(datetime.timezone.utc)
    _vpub = [c for c in pub if ch2ep[c][1].get("youtube") and (not ch2ep[c][1].get("public_at") or datetime.datetime.fromisoformat(ch2ep[c][1]["public_at"]) <= _now)]
    lc = (_vpub or pub)[-1]; lc_gist = (field(lc, "片里落点")[0] or "")
    def _lcard(c):
        g = field(c, "片里落点")[0] or ""
        return f'<small>{L.t("lunyu")} {c}</small><b>{esc(title_of(c))}</b><blockquote lang="zh-Hans">{esc(yw[c])}</blockquote>{f"<p>{esc(g)}</p>" if g else ""}<em>{L.t("h_read")} →</em>'
    # 已上传、公开时间未到的章：构建时一并写进首页，页面脚本到点自动换上（不必等重建）
    _fut = [c for c in pub[pub.index(lc) + 1:] if ch2ep[c][1].get("youtube") and ch2ep[c][1].get("public_at") and datetime.datetime.fromisoformat(ch2ep[c][1]["public_at"]) > _now]
    lc_js = ("<script>(function(){var L=" + json.dumps([{"t": ch2ep[c][1]["public_at"], "h": P + rel_of(c), "c": _lcard(c)} for c in _fut], ensure_ascii=False).replace("</", "<\\/")
             + ';function f(){var n=Date.now(),x=null;for(var i=0;i<L.length;i++)if(n>=Date.parse(L[i].t))x=L[i];if(!x)return;var b=document.getElementById("lcard");if(b){b.href=x.h;b.innerHTML=x.c}}f();setInterval(f,60000)})();</script>') if _fut else ""
    # 首页主按钮“今日一句”：在视频已公开（或到点公开）的章里随机抽一章；没有脚本时落到最新一章
    # 首页主按钮“今日共读一章”：按北京日期定一章，候选只取北京当天零点前已公开的章（当天到点公开的不进候选，免得一天里换几次），全站同一天同一章；没有脚本时落到最新一章
    def _key(c):  # 每日一句取该章的关键句（同格物卡：章节起点 keys 指定，缺省取首个够四字的句），白话取逐句白话
        ss = split_ju(yw[c]); k = SHARE_KEYS.get(c); kn = 0
        if isinstance(k, int) and 0 < k <= len(ss): kn = k
        elif isinstance(k, str): kn = next((i for i, x in enumerate(ss, 1) if k in x), 0)
        strip_ = lambda t: re.sub(r"^[^，。：；？！]{1,8}(曰|问|对曰|问曰)：", "", t)
        if not kn: kn = next((i for i, x in enumerate(ss, 1) if len(re.sub(r"[^\u3400-\u9fff]", "", strip_(x))) >= 4), 1)
        ZJD_ = D.get("zhuju") or {"zj": {}}; zs = (ZJD_.get("zj", {}).get(c) or {}).get("句", [])
        b = (zs[kn - 1].get("bh") if kn <= len(zs) and isinstance(zs[kn - 1], dict) else "") or ""
        full = D["baihua"].get(c) or ""
        if not b and (len(ss) == 1 or len(full) <= 48): b = full
        return strip_(ss[kn - 1]), b
    def _fkey(c):  # 外文“今日共读”卡：原文短（≤60 字）就整章原文＋整章译文；长的取关键句原文，下面放本章译名（11-09 主人“外文也动”）
        t = (L.ch(c).get("yw") or "").strip()
        if len(re.sub(r"\s", "", yw[c])) <= 60 and t and len(t) <= 260: return {"y": yw[c], "b": t}
        return {"y": _key(c)[0], "b": title_of(c)}
    _rc = [dict({"c": c, "h": P + rel_of(c), "t": ch2ep[c][1].get("public_at") or "", "ti": title_of(c)}, **(dict(zip(("y", "b"), _key(c))) if L.code.startswith("zh") else _fkey(c))) for c in pub if ch2ep[c][1].get("youtube")]
    MY = MEIRI_TXT.get(L.code) or {"h": DONE_TXT.get(L.code, DONE_TXT["en"])["h"].replace("’", "'"), "read": L.t("h_read"), "card": SHARE_TXT.get(L.code, SHARE_TXT["en"])["card"], "plan": ""}  # 今日共读卡（11-09 简繁先上；同晚主人“外文也动”，外文同样，只是没有百日计划）
    LU = lyui(L)
    wk_html = (f'<p class="wk" id="wkl"><span class="wt" data-t="{esc(LU["wk"])}" data-z="{esc(LU["wk0"])}">{esc(LU["wk0"])}</span><span class="dots">' + "<i></i>" * 7 + f'</span>{f"<span class=wn>{esc(LU["cal"])}</span>" if LU["cal"] else ""}</p>'
               '<script>(function(){try{var o=JSON.parse(localStorage.getItem("ykl_wk")||"{}"),d=new Date(Date.now()+288e5),m=new Date(d-((d.getUTCDay()+6)%7)*864e5).toISOString().slice(0,10);if(o.m!==m||!o.a||!o.a.length)return;'
               'var I=document.querySelectorAll("#wkl .dots i");o.a.forEach(function(x){var k=Math.round((Date.parse(x)-Date.parse(m))/864e5);if(I[k])I[k].className="on"});var s=document.querySelector("#wkl .wt");s.textContent=s.getAttribute("data-t").replace("{n}",o.a.length)}catch(e){}})();</script>')  # 本周读了几天：只在读者本机记（章页停满一分钟算一天），不上传
    meiri_html = (f'<section class="meiri big" id="meiri" hidden><p class="mh"><b>{MY["h"]}</b><span class="md"></span></p><blockquote lang="zh-Hans"></blockquote><p class="mb"></p>'
                  f'<p class="ma"><a class="mc" href="#">{MY["read"]} →</a><a class="mk" href="#">{MY["card"]}</a><button type="button" class="ms" data-ok="{SHARE_TXT.get(L.code, SHARE_TXT["en"])["ok"]}">{SHARE_TXT.get(L.code, SHARE_TXT["en"])["sh"]}</button></p>{wk_html}</section>') if MY else ""
    if "OUT_ROOT" in globals():  # 全站“今日《论语》”细条用：各页按同一算法挑同一章
        os.makedirs(os.path.join(OUT_ROOT, "data"), exist_ok=True)
        json.dump([[x["c"], x["h"], x["t"], x["y"]] for x in _rc], open(os.path.join(OUT_ROOT, "data", f"meiri-{L.code}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    meiri_js = ('<script>(function(){var R=' + json.dumps(_rc, ensure_ascii=False).replace("</", "<\\/") + ',W="日一二三四五六";var n=Date.now(),day=Math.floor((n+8*3600e3)/864e5),d0=day*864e5-8*3600e3,C=R.filter(function(x){return !x.t||Date.parse(x.t)<d0});' + ('if(day>=' + str(LX.NL0) + ')return;' if L.code in LX.ZH and D["lx"]["nl"] else '') + 'if(!C.length)return;var x=C[(day*7919)%C.length],M=document.getElementById("meiri");if(!M||!x.y)return;'
                'var bj=new Date(n+8*3600e3);M.querySelector(".md").textContent=' + ('(bj.getUTCMonth()+1)+"月"+bj.getUTCDate()+"日 · 《论语》"+x.c;' if L.code.startswith("zh") else 'bj.toLocaleDateString(' + json.dumps(L.code) + ',{month:"long",day:"numeric",timeZone:"UTC"})+" · "+' + json.dumps(L.t("lunyu")) + '+" "+x.c;') + 'M.querySelector("blockquote").textContent=x.y;M.querySelector(".mb").textContent=x.b||"";'
                'M.querySelector(".mc").href=x.h;M.setAttribute("data-c",x.c);M.querySelector(".mk").href=x.h+"#ka";M.hidden=false})();</script>') if MY else ""
    if MY and L.code in LX.ZH and D["lx"]["nl"]:  # 2027 元旦起首页“今日《论语》”按年历取当天那一课（11-14 主人定）；闰年 2 月 29 日是补读日
        meiri_js += ('<script>(function(){var n=Date.now(),day=Math.floor((n+288e5)/864e5);if(day<' + str(LX.NL0) + ')return;var bj=new Date(n+288e5),dt=(bj.getUTCMonth()+1)+"月"+bj.getUTCDate()+"日",md=(bj.getUTCMonth()+1)+"-"+bj.getUTCDate();'
                     'fetch("/data/nianli-' + L.code + '.json").then(function(r){return r.json()}).then(function(N){var M=document.getElementById("meiri"),x=N[md];if(!M)return;var q=M.querySelector("blockquote"),b=M.querySelector(".mb"),c=M.querySelector(".mc"),k=M.querySelector(".mk");'
                     'if(!x){M.querySelector(".md").textContent=dt+" · 补读日";q.textContent="今天不排新课，前几天落下的课，今天补上。";b.textContent="";c.href="' + P + 'nianli/";k.hidden=true;M.hidden=false;return}'
                     'M.querySelector(".md").textContent=dt+" · 年历第 "+x[0]+" 课 · 《论语》"+x[6];q.textContent=x[3];b.textContent=x[4]+(x[5].length?(x[4]?" · ":"")+"今日加读 "+x[5].map(function(a){return a[0]}).join(" "):"");'
                     'c.href=x[2];k.href=x[2]+"#kn";M.setAttribute("data-c",x[1]);M.hidden=false}).catch(function(){})})();</script>')
    if MY and L.code in LX.ZH and D["lx"]["nl"]:  # 11-14 主人：首页“今日《论语》”现在起按年历取当天一课，模块做成日历样子（有时间感）；一周七天七位领读人轮值（六位原创角色＋Lisa）
        _ht = L.code == "zh-Hant"
        _T = (lambda s: __import__("opencc").OpenCC("s2twp").convert(s)) if _ht else (lambda s: s)
        _lead = [[k, _T(n), _T(RW_LINE[k][0]) if k in RW_LINE else _T(t)] for k, n, t in LEAD_WEEK]
        _y0 = datetime.date.today().year
        _cal = {"jt": {str(y): JIEQI_DAYS[str(y)] for y in range(_y0 - 1, _y0 + 2) if str(y) in JIEQI_DAYS}, "jn": [_T(x) for x in JIEQI_NAMES["zh"]], "hou": [_T(x) for x in QISHIER_HOU], "ld": _lead}
        _wd = "一二三四五六日"
        meiri_html = (f'<section class="meiri big mcal" id="meiri" hidden><div class="mrow"><div class="mcalb" aria-hidden="true"><p class="cm"></p><p class="cd"></p><p class="cw"></p><p class="cl"></p></div>'
                      f'<div class="mtxt"><p class="mh"><b>{MY["h"]}</b></p><p class="mtag"></p><blockquote lang="zh-Hans"></blockquote><p class="mb"></p>'
                      f'<p class="ma"><a class="mc" href="#">{MY["read"]} →</a><a class="mk" href="#">{MY["card"]}</a><button type="button" class="ms" data-ok="{SHARE_TXT.get(L.code, SHARE_TXT["en"])["ok"]}">{SHARE_TXT.get(L.code, SHARE_TXT["en"])["sh"]}</button></p></div><img class="mhalf" alt="" width="300" height="400" hidden></div>'
                      f'<p class="wk" id="wkl"><span class="wt" data-t="{esc(LU["wk"])}" data-z="{esc(LU["wk0"])}">{esc(LU["wk0"])}</span><span class="dots">'
                      + "<i></i>" * 7 + '</span><span class="wn md"></span></p>'
                      + '</section>')
        meiri_js = wk_js_only(wk_html) + ('<script>(function(){var K=' + json.dumps(_cal, ensure_ascii=False).replace("</", "<\\/") + ',HT=' + ("true" if _ht else "false") + ';'
                    'function T(s){return HT?s.replace(/农历/g,"農曆").replace(/后第/g,"後第").replace(/腊/g,"臘").replace(/闰/g,"閏").replace(/节/g,"節").replace(/补读日/g,"補讀日").replace(/马/g,"馬").replace(/鸡/g,"雞").replace(/猪/g,"豬").replace(/龙/g,"龍").replace(/课/g,"課"):s}'
                    'var n=Date.now(),bj=new Date(n+288e5),Y=bj.getUTCFullYear(),m=bj.getUTCMonth()+1,d=bj.getUTCDate(),wd=bj.getUTCDay(),M=document.getElementById("meiri");if(!M)return;'
                    'var dt=new Date(Y,m-1,d),N="一二三四五六七八九十",lu="",fe=[],jq="";'
                    'try{var o={};new Intl.DateTimeFormat("zh-CN-u-ca-chinese",{year:"numeric",month:"numeric",day:"numeric"}).formatToParts(dt).forEach(function(p){o[p.type]=p.value});var ms=(o.month||"").replace(/^闰|bis$/g,"").replace(/月$/,""),CM=["正","二","三","四","五","六","七","八","九","十","十一","十二"],lm=/^\\d+$/.test(ms)?parseInt(ms,10):CM.indexOf(ms)+1,ld=parseInt((o.day||"").replace(/\\D/g,""),10),lp=/闰|bis/.test(o.month||"");'
                    'if(lm&&ld){lu="农历"+(lp?"闰":"")+["正","二","三","四","五","六","七","八","九","十","冬","腊"][lm-1]+"月"+(ld<=10?"初"+N[ld-1]:ld<20?"十"+N[ld-11]:ld===20?"二十":ld<30?"廿"+N[ld-21]:"三十");var LF={"1.1":"春节","1.15":"元宵节","5.5":"端午节","7.7":"七夕","8.15":"中秋节","9.9":"重阳节","12.8":"腊八节"};if(!lp&&LF[lm+"."+ld])fe.push(LF[lm+"."+ld])}}catch(e){}'
                    'var GF=HT?{"1.1":"元旦","4.23":"世界讀書日","9.28":"教師節 · 孔子誕辰"}:{"1.1":"元旦","4.23":"世界读书日","5.1":"劳动节","5.4":"青年节","6.1":"儿童节","9.10":"教师节","9.28":"孔子诞辰","10.1":"国庆节"};if(GF[m+"."+d])fe.unshift(GF[m+"."+d]);'
                    'try{var dd=function(y,i){var s=K.jt[y];return s?s.charCodeAt(i)-48:0},ix=-1,sy=Y,sm,sd;for(var i=23;i>=0;i--){var mo=1+(i>>1),dy=dd(Y,i);if(!dy)break;if(mo<m||(mo===m&&dy<=d)){ix=i;sm=mo;sd=dy;break}}if(ix<0&&dd(Y-1,23)){sy=Y-1;ix=23;sm=12;sd=dd(sy,23)}'
                    'if(ix>=0){var k=Math.round((dt-new Date(sy,sm-1,sd))/864e5),h=Math.min(2,Math.floor(k/5));jq=(k===0?"今日"+K.jn[ix]:K.jn[ix]+"后第 "+k+" 天")+" · "+K.hou[ix*3+h]}}catch(e){}'
                    'var MN=["一月","二月","三月","四月","五月","六月","七月","八月","九月","十月","十一月","十二月"];M.querySelector(".cm").textContent=MN[m-1];M.querySelector(".cd").textContent=d;M.querySelector(".cw").textContent="星期"+"日一二三四五六"[wd];M.querySelector(".cl").textContent=T(lu.replace(/^农历/,""));'
                    'var tg=M.querySelector(".mtag");fe.forEach(function(f){var s=document.createElement("span");s.className="fe";s.textContent=T(f);tg.appendChild(s)});if(jq){var s=document.createElement("span");s.textContent=T(jq);tg.appendChild(s)}'
                    + ('var li=(wd+6)%7;' if RW_SHOU else 'var li=(wd+6)%7,P=K.ld[li],hf=M.querySelector(".mhalf");hf.src="/assets/lead/"+P[0]+"-ban.webp";hf.alt=P[1];hf.hidden=false;') +
                    'var I=M.querySelectorAll(".dots i");if(I[li])I[li].classList.add("td");'
                    + nl_fetch(L.code, nl_inline(D["lx"]["nl"], lambda r: [r["n"], r["c"], href(r["c"]), r["q"], (lambda b: b if len(b) <= 60 else "")(D["baihua"].get(r["c"]) or ""), [[a, href(a)] for a in r["add"]], " ".join(r["cs"])])) + '.then(function(R){var x=R[m+"-"+d],q=M.querySelector("blockquote"),b=M.querySelector(".mb"),c=M.querySelector(".mc"),kk=M.querySelector(".mk");'
                    'if(!x){M.querySelector(".md").textContent=T("补读日");q.textContent=T("今天不排新课，前几天落下的课，今天补上。");b.textContent="";c.href="' + P + 'nianli/";kk.hidden=true;M.hidden=false;return}'
                    'M.querySelector(".md").textContent=T("年历第 "+x[0]+" 课 / 365 · 《论语》")+x[6];q.textContent=x[3];b.textContent=x[4]+(x[5].length?(x[4]?" · ":"")+T("今日加读 ")+x[5].map(function(a){return a[0]}).join(" "):"");'
                    'c.href=x[2];kk.href=x[2]+"#kn";M.setAttribute("data-c",x[1]);M.hidden=false;try{document.dispatchEvent(new Event("ykmeiri"))}catch(e){}}).catch(function(){})})();</script>')
    FU = (FILL.get(L.code) or {}).get("c") or {}
    if MY and D["lx"]["nl"] and L.code not in LX.ZH and FU and NLTR:  # 11-14 外文首页同步：今日《论语》按年历取课、日历样、七位领读人；今日一句用本语种译文
        if "OUT_ROOT" in globals():
            os.makedirs(os.path.join(OUT_ROOT, "data"), exist_ok=True)
            json.dump({r["md"]: [r["n"], r["c"], href(r["c"]), hant_plain(r["q"]), (NLTR.get(str(r["n"])) or {}).get(L.code, ""), [[a, href(a)] for a in r["add"]], " ".join(r["cs"])] for r in D["lx"]["nl"]},
                      open(os.path.join(OUT_ROOT, "data", f"nianli-{L.code}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        FL_ = FILL[L.code]; LD_ = FL_.get("lead") or {}
        _jn = FL_.get("jq") or JIEQI_NAMES.get(L.code) or JIEQI_NAMES["en"]
        _y0 = datetime.date.today().year
        _u = {"lu": FU["cal_lunar"], "lmd": FU["lunar_md"], "leap": FU["lunar_leap"], "after": FU["cal_after"], "today": FU["cal_today"], "lesson": FU["cal_lesson"], "mkh": FU["cal_makeup_h"], "mkp": FU["cal_makeup_p"], "add": FU["cal_add"],
              "gf": {"1.1": FU["fe_ny"], "4.23": FU["fe_book"], "9.28": FU["fe_kz"]},
              "lf": {"1.1": FU["fe_spring"], "1.15": FU["fe_lantern"], "5.5": FU["fe_duanwu"], "7.7": FU["fe_qixi"], "8.15": FU["fe_mid"], "9.9": FU["fe_chongyang"], "12.8": FU["fe_laba"]}}
        _cal = {"jt": {str(y): JIEQI_DAYS[str(y)] for y in range(_y0 - 1, _y0 + 2) if str(y) in JIEQI_DAYS}, "jn": _jn, "hou": FL_.get("hou") or [], "ld": [[k, (LD_.get(k) or {}).get("name") or n] for k, n, t in LEAD_WEEK], "u": _u}
        meiri_html = (f'<section class="meiri big mcal" id="meiri" hidden><div class="mrow"><div class="mcalb" aria-hidden="true"><p class="cm"></p><p class="cd"></p><p class="cw"></p><p class="cl"></p></div>'
                      f'<div class="mtxt"><p class="mh"><b>{esc(L.t("cal_h"))}</b></p><p class="mtag"></p><blockquote lang="zh-Hans"></blockquote><p class="mb"></p>'
                      f'<p class="ma"><a class="mc" href="#">{MY["read"]} →</a><a class="mk" href="#">{MY["card"]}</a><button type="button" class="ms" data-ok="{SHARE_TXT.get(L.code, SHARE_TXT["en"])["ok"]}">{SHARE_TXT.get(L.code, SHARE_TXT["en"])["sh"]}</button></p></div><img class="mhalf" alt="" width="300" height="400" hidden></div>'
                      f'<p class="wk" id="wkl"><span class="wt" data-t="{esc(LU["wk"])}" data-z="{esc(LU["wk0"])}">{esc(LU["wk0"])}</span><span class="dots">'
                      + "<i></i>" * 7 + '</span><span class="wn md"></span></p></section>')
        meiri_js = wk_js_only(wk_html) + ('<script>(function(){var K=' + json.dumps(_cal, ensure_ascii=False).replace("</", "<\\/") + ',U=K.u,LC=' + json.dumps(L.code) + ';'
                    'var n=Date.now(),bj=new Date(n+288e5),Y=bj.getUTCFullYear(),m=bj.getUTCMonth()+1,d=bj.getUTCDate(),wd=bj.getUTCDay(),M=document.getElementById("meiri");if(!M)return;'
                    'var dt=new Date(Y,m-1,d),lu="",fe=[],jq="";'
                    'try{var o={};new Intl.DateTimeFormat("zh-CN-u-ca-chinese",{year:"numeric",month:"numeric",day:"numeric"}).formatToParts(dt).forEach(function(p){o[p.type]=p.value});var ms=(o.month||"").replace(/^闰|bis$/g,"").replace(/月$/,""),CM=["正","二","三","四","五","六","七","八","九","十","十一","十二"],lm=/^\\d+$/.test(ms)?parseInt(ms,10):CM.indexOf(ms)+1,ld=parseInt((o.day||"").replace(/\\D/g,""),10),lp=/闰|bis/.test(o.month||"");'
                    'if(lm&&ld){lu=(lp?U.leap:"")+U.lmd.replace("{m}",lm).replace("{d}",ld);if(!lp&&U.lf[lm+"."+ld])fe.push(U.lf[lm+"."+ld])}}catch(e){}'
                    'if(U.gf[m+"."+d])fe.unshift(U.gf[m+"."+d]);'
                    'try{var dd=function(y,i){var s=K.jt[y];return s?s.charCodeAt(i)-48:0},ix=-1,sy=Y,sm,sd;for(var i=23;i>=0;i--){var mo=1+(i>>1),dy=dd(Y,i);if(!dy)break;if(mo<m||(mo===m&&dy<=d)){ix=i;sm=mo;sd=dy;break}}if(ix<0&&dd(Y-1,23)){sy=Y-1;ix=23;sm=12;sd=dd(sy,23)}'
                    'if(ix>=0){var k=Math.round((dt-new Date(sy,sm-1,sd))/864e5),h=Math.min(2,Math.floor(k/5));jq=(k===0?U.today.replace("{t}",K.jn[ix]):U.after.replace("{t}",K.jn[ix]).replace("{k}",k))+(K.hou.length?" · "+K.hou[ix*3+h]:"")}}catch(e){}'
                    'var mn="",wn="";try{mn=new Date(Date.UTC(2026,m-1,15)).toLocaleDateString(LC,{month:"long",timeZone:"UTC"});wn=dt.toLocaleDateString(LC,{weekday:"long"})}catch(e){}'
                    'M.querySelector(".cm").textContent=mn;M.querySelector(".cd").textContent=d;M.querySelector(".cw").textContent=wn;M.querySelector(".cl").textContent=lu?U.lu+"\\n"+lu:"";'
                    'var tg=M.querySelector(".mtag");fe.forEach(function(f){var s=document.createElement("span");s.className="fe";s.textContent=f;tg.appendChild(s)});if(jq){var s=document.createElement("span");s.textContent=jq;tg.appendChild(s)}'
                    + ('var li=(wd+6)%7;' if RW_SHOU else 'var li=(wd+6)%7,P=K.ld[li],hf=M.querySelector(".mhalf");hf.src="/assets/lead/"+P[0]+"-ban.webp";hf.alt=P[1];hf.hidden=false;') +
                    'var I=M.querySelectorAll(".dots i");if(I[li])I[li].classList.add("td");'
                    + nl_fetch(L.code, nl_inline(D["lx"]["nl"], lambda r: [r["n"], r["c"], href(r["c"]), hant_plain(r["q"]), (NLTR.get(str(r["n"])) or {}).get(L.code, ""), [[a, href(a)] for a in r["add"]], " ".join(r["cs"])])) + '.then(function(R){var x=R[m+"-"+d],q=M.querySelector("blockquote"),b=M.querySelector(".mb"),c=M.querySelector(".mc"),kk=M.querySelector(".mk");'
                    'if(!x){M.querySelector(".md").textContent=U.mkh;q.textContent=U.mkp;q.lang=LC;b.textContent="";c.href="/nianli/";kk.hidden=true;M.hidden=false;return}'
                    'M.querySelector(".md").textContent=U.lesson.replace("{n}",x[0]).replace("{c}",x[6]);q.textContent=x[3];b.textContent=x[4]+(x[5].length?(x[4]?" · ":"")+U.add+" "+x[5].map(function(a){return a[0]}).join(" "):"");'
                    'c.href=x[2];kk.href=x[2]+"#kn";M.setAttribute("data-c",x[1]);M.hidden=false;try{document.dispatchEvent(new Event("ykmeiri"))}catch(e){}}).catch(function(){})})();</script>')
    home = youxi_banner(L) + f'''<section class="hero slim"><picture><source media="(max-width:700px)" type="image/webp" srcset="/assets/hero-m.webp?v={HERO_V}" width="1080" height="745"><source media="(max-width:700px)" srcset="/assets/hero-m.jpg?v={HERO_V}" width="1080" height="745"><source type="image/webp" srcset="/assets/hero-w.webp?v={HERO_V}" width="1920" height="790"><img src="/assets/hero-w.jpg?v={HERO_V}" alt="{"一孔录原创角色同坐长桌读《论语》" if L.code.startswith("zh") else esc(L.t("hero_alt"))}" width="1920" height="790" fetchpriority="high"></picture>
<div class="herotext"><h1>一孔录<small>{HOMEPOS.get(L.code, (L.t("tagline"),))[0]}</small></h1></div></section>
<main class="home">
<section class="intro wrap narrow">
{meiri_html}{meiri_js}{MEIRI_Q_JS if meiri_html else ""}

<form class="sbox" action="{P}search.html"><input name="q" placeholder="{esc(L.t("search_ph"))}"><button>{L.t("nav_search")}</button></form>
{kw_line(kw, P) if L.code.startswith("zh") and kw else ""}
</section>
<section class="wrap narrow shumu-home"><h2 class="ph"><a href="{P}lunyu/">{LU["h"]}</a></h2>{zhushu(True)}{shelfline}</section>
{XT.xt_html(L, P, home=True) if (L.code.startswith("zh") or L.code in XT.langs()) and GX.load() else ""}
<section class="wrap narrow"><h2 class="ph">{L.t("h_latest")}</h2>
<a class="latest" id="lcard" href="{P}{rel_of(lc)}">{_lcard(lc)}</a>{lc_js}</section>

<section class="wrap narrow" id="remen"><h2 class="ph">{DONE_TXT.get(L.code, DONE_TXT["en"])["hot"]}</h2>{toc(recent[1:])}</section>
<section class="wrap narrow">{cta_html(L, P)}</section>
<section class="wrap narrow deephome"><h2 class="ph">{L.t("h_deep_h")}</h2><p class="motto2">{L.t("h_deep_p")}</p></section>
<section class="pillars wrap">
<div><i>原</i><b>{L.t("p1t")}</b><p>{L.t("p1")}</p></div>
<div><i>注</i><b>{L.t("p2t")}</b><p>{L.t("p2")}</p></div>
<div><i>勘</i><b>{L.t("p3t")}</b><p>{L.t("p3")}</p></div>
</section>
<section class="wrap"><div class="tools t3 t2"><a href="{P}zhuanti/"><b>{L.t("zt_title")}</b><span>{L.t("t_zt")}</span></a><a href="{P}kaifang.html"><b>{L.t("dt_title")}</b><span>{L.t("t_dt")}</span></a></div>
{yxl_line(L, D, P) if L.code.startswith("zh") else ""}
<p class="cta"><a class="btn ghost" href="{P}kanwu.html">{L.t("btn_errata")}</a><a class="btn ghost" href="{P}fangfa.html">{lang_tab(FANGFA, L.code)["link"]}</a></p></section>
</main>'''
    _hp = HOMEPOS.get(L.code) or (L.t("tagline"), None, L.t("intro"))
    _hld = {"@context": "https://schema.org", "@type": "Organization", "name": "一孔录", "alternateName": "Yikonglu", "url": DOMAIN, "description": HOMEDEF.get(L.code, HOMEDEF["en"]), "logo": f"{DOMAIN}/assets/seal-180.png", "sameAs": SAME_AS + [u for _, u in PLAT_LINKS if u not in SAME_AS]}
    _hxt = (L.code.startswith("zh") or L.code in XT.langs()) and GX.load()
    if _hxt:  # 12-11 首页甲“开卷”：星图从首页挪到独立页 /lunyu/xingtu/，旧链接 /#xt 由首页小脚本跳过去
        _xtb = (f'<div class="chhead bk"><div class="wrap"><p class="crumb"><a href="{P}lunyu/">{L.t("lunyu")}</a></p><h1><span class="no">{L.t("lunyu")}</span>{XT_PAGE_H1.get(L.code, XT_PAGE_H1["en"])}</h1></div></div>'
                f'<main class="wrap">{XT.xt_html(L, P, home=False)}</main>')
        write("lunyu/xingtu/index.html", page(L, f'{XT_PAGE_H1.get(L.code, XT_PAGE_H1["en"])}｜一孔录', XT_PAGE_DESC.get(L.code, XT_PAGE_DESC["en"]), "lunyu/xingtu/", _xtb)); urls.append(f"{DOMAIN}/{L.prefix}lunyu/xingtu/")
    if L.code.startswith("zh"):  # 12-12 工具总页
        write("gongju/index.html", page(L, "工具：查一句、查一字、看关系、对原页｜一孔录", "一孔录的工具：给一句话，告诉你在哪本书哪一页；给一个字，告诉你怎么读、原页上长什么样；给《论语》里一个人，告诉你他跟孔子说过什么。", "gongju/", gongju_page(L, P), codes=["zh-Hans", "zh-Hant"])); urls.append(f"{DOMAIN}/{L.prefix}gongju/")
    if L.code.startswith("zh") and YOUXI.get("on") and (YOUXI.get("更多入口") or {}).get(L.code):
        write("xiaoyouxi/index.html", page(L, "小游戏｜一孔录", "一孔录的小游戏试玩版：周游列国、治城招人，玩着读孔门。这是游戏，不是史实。", "xiaoyouxi/", youxi_hub(L, P))); urls.append(f"{DOMAIN}/{L.prefix}xiaoyouxi/")
    if L.code in KJ_CODES:  # 12-11 主人点卡选甲“开卷”：首屏一页原页；十书示例句要等全站章页写完才取得到，先挂起，main 末尾再写
        zhL = L.code.startswith("zh"); _T = lambda x: x  # 繁体页由 writer 整页转繁，这里一律写简体
        _ne = yxl_counts(D)[2]
        _cnt = {"lunyu": f"{n_all} 章", "mengzi": f'{len(MZ["qw"]) if MZ else ""} 章', "zhouyi": "64 卦", "daodejing": "81 章", "sanzijing": f"{len(SZJ)} 讲",
                **{sl: f'{len(DXZY[sl]["qw"])} 章' for sl in DXZY_LIVE}, **{sl: f'{ZD_CARD[sl][0]} {"篇" if sl in ("shijing", "guwen") else "首" if sl in ("tangshi", "qianjiashi") else "页" if sl == "baijiaxing" else "节" if sl == "qianziwen" else "段"}' for sl in ZD_CARD}}
        _cnt = {k: _T(v) for k, v in _cnt.items()} if zhL else {}
        _names = {sl: _T(zh) for _, bs in BOOK_GROUPS for sl, zh in bs} if zhL else {"lunyu": L.t("lunyu")}
        _burl = {sl: f"{P}{ZD_URL.get(sl, sl)}/" for _, bs in BOOK_GROUPS for sl, _ in bs}
        KV = KJ_BELOW["zh-Hans"] if zhL else KJ_BELOW.get(L.code, KJ_BELOW["en"])  # 12-30 繁体首页这一块原先露英文
        _vid = (f'<section class="kjvid{" noimg" if RW_SHOU else ""}">' + ("" if RW_SHOU else f'<picture><source media="(max-width:700px)" type="image/webp" srcset="/assets/hero-m.webp?v={HERO_V}" width="1080" height="745"><source type="image/webp" srcset="/assets/hero-w.webp?v={HERO_V}" width="1920" height="790">'
                f'<img src="/assets/hero-w.jpg?v={HERO_V}" alt="{"一孔录原创角色同坐长桌读《论语》" if zhL else esc(L.t("hero_alt"))}" width="1920" height="790" loading="lazy"></picture>') +
                f'<div><h2 class="kjh2">{_T(KV["vh"])}</h2><p class="n">{_ne}<small>{_T(KV["vn"])}</small></p><p>{_T(KV["vp"])}</p>'
                f'<p class="ls"><a href="https://www.youtube.com/@yikonglu" target="_blank" rel="noopener">YouTube</a><a href="https://space.bilibili.com/18385461" target="_blank" rel="noopener">{_T("哔哩哔哩") if zhL else "Bilibili"}</a><a href="{P}about.html">{_T(KV["vall"])}</a></p></div></section>')
        _more = ([("/nianli/lunyu-nianli.pdf", "《论语》年历 PDF")] if zhL and os.path.exists(os.path.join(HERE, "root", "nianli", "lunyu-nianli.pdf")) else []) + [(f"{P}duben.html", "读本与原页书房" if zhL else NAV_DB.get(L.code, L.t("db_link"))), (f"{P}kaifang.html", L.t("dt_link"))] + ([(f"{P}jieru/", "接入智器")] if zhL else []) \
                + [(f"{P}about.html#wen", lang_tab(WEN, L.code)["link"])] + ([(f"{P}lunyu/xingtu/", XT_PAGE_H1.get(L.code, XT_PAGE_H1["en"]))] if _hxt else []) + [(f"{P}fangfa.html", lang_tab(FANGFA, L.code)["link"])]
        _lyjr = f'{meiri_html}{meiri_js}{MEIRI_Q_JS if meiri_html else ""}'  # 12-12 主人：今日《论语》不放首页，挪进《论语》目录页
        _below = ((f'<div class="wrap">{XCX.block()}</div>' if zhL else "") + f'<div class="kjbelow"><div class="wrap">{"" if zhL else _lyjr}</div>{_vid}'
                  f'<div class="wrap">' + ("" if zhL else f'<div class="kjsr"><form action="{P}search.html" role="search"><input name="q" placeholder="{esc(L.t("search_ph"))}" aria-label="{esc(L.t("nav_search"))}"><button>{L.t("nav_search")}</button></form><a href="{P}zhuanti/">{L.t("zt_title")} →</a></div>'
                  f'<ul class="kjhy"><li><b>{L.t("p1t")}</b><span>{L.t("p1")}</span></li><li><b>{L.t("p2t")}</b><span>{L.t("p2")}</span></li><li><b>{L.t("p3t")}</b><span>{L.t("p3")}</span></li></ul>') +
                  f'<p class="kjmore">' + "".join(f'<a href="{u}">{esc(t)}</a>' for u, t in _more if t) + '</p></div></div>')
        _top = (f'<script>if(location.hash=="#xt")location.replace("{P}lunyu/xingtu/")</script>' if _hxt else "") + '<script>document.documentElement.classList.add("kjjs")</script>'
        HOME_DEFER.append({"L": L, "write": write, "title": (_hp[1] or f"一孔录 Yikonglu | {_hp[0]}"), "desc": _hp[2], "ld": _hld, "names": _names, "counts": _cnt, "burl": _burl, "P": P,
                           "soon": (_T(f"{n_soon} 部筹备中") if zhL else LU["soon"].format(n=n_soon).rstrip(" ›")), "shelf": f"{P}shumu/",
                           "today": (f"{P}lunyu/" if zhL and D["lx"]["nl"] else f"{P}{rel_of(lc)}"), "latest": (f"{P}{rel_of(lc)}", lc, title_of(lc)),
                           "kwl": kw_line(kw, P) if zhL and kw else "", "top": _top, "below": _below, "lyjr": _lyjr if zhL else ""})
    else:
        write("index.html", page(L, (_hp[1] or f"一孔录 Yikonglu | {_hp[0]}"), _hp[2], "", home, _hld, "pg-home"))
    urls.insert(0, f"{DOMAIN}/{L.prefix}")
    about = f'''<div class="chhead"><div class="wrap">{MT(L)}<h1><span class="no">{L.t("tagline")}</span>{L.t("about_title")}</h1></div></div>
<main class="wrap narrow prose"><p class="about-def">{(HOMEDEF[L.code] + L.t("about_def").split("。" if L.code.startswith("zh") else ". ", 1)[1]) if L.code in HOMEDEF else L.t("about_def")}</p><p>{L.t("about_p")}</p>
<h2>{L.t("about_h1")}</h2><p>{L.t("about_site").replace('href="kanwu.html"', f'href="{P}kanwu.html"').replace('href="errata.html"', f'href="{P}kanwu.html"')}</p>
<h2>{L.t("about_h2")}</h2><ul><li>{L.t("about_c1")}</li><li>{L.t("about_c2")}</li><li>{L.t("about_c3")}</li></ul>
<h2>{L.t("about_h3")}</h2><p>{L.t("about_where")}</p>
<h2 id="zhuanzai">{L.t("about_h4")}</h2><ul><li>{L.t("about_r1")}</li><li>{L.t("about_r2")}</li><li>{L.t("about_r3")}</li><li>{L.t("about_r4")}</li><li>{L.t("about_r5", p=P)}</li></ul><p class="mailp">{MAIL}</p><p class="outl"><a class="btn yt" href="https://www.youtube.com/@yikonglu?sub_confirmation=1" target="_blank" rel="noopener">▶ YouTube</a> <a class="btn ghost" href="https://space.bilibili.com/18385461" target="_blank" rel="noopener">Bilibili</a></p></main>'''
    if L.code.startswith("zh"): about = about_zh(L, D, P)  # 11-09 主人：关于页并入“一孔是谁”，一孔自述；外文仍用旧版
    W = lang_tab(WEN, L.code)  # 问一孔（并进关于页，11-14 主人）：按钮由脚本拼出邮箱，源码不露明文
    wen_sec = (f'<section class="wen" id="wen"><h2>{W["title"]}</h2><p>{W["p"]}</p><p><a class="btn" id="wenbtn" href="#wen" data-s="{esc(W["s1"])}">{W["btn"]}</a> <a class="btn ghost" id="wenbtn2" href="#wen" data-s="{esc(W["s2"])}">{W["btn2"]}</a></p><p class="note">{W["only"]}</p></section>'
               '<script>(function(){var u=["yikonglu","99"].join(""),d=["gmail","com"].join(".");["wenbtn","wenbtn2"].forEach(function(i){var a=document.getElementById(i);a.href="mai"+"lto:"+u+String.fromCharCode(64)+d+"?subject="+encodeURIComponent(a.dataset.s);});})();</script>')
    i = about.rfind("</main>")
    about = about[:i] + wen_sec + about[i:] if i >= 0 else about + wen_sec
    write("about.html", page(L, L.t("about_title"), L.t("about_p")[:120], "about.html", about)); urls.append(f"{DOMAIN}/{L.prefix}about.html")
    _, ys_t, ys_sub, ys_items, ys_q = PRIVACY.get(L.code, PRIVACY["en"])
    body = f'''<div class="chhead"><div class="wrap"><h1><span class="no">{ys_sub}</span>{ys_t}</h1></div></div>
<main class="wrap narrow prose"><ul>{"".join(f"<li>{esc(x)}</li>" for x in ys_items)}</ul><p class="mailp">{ys_q}{MAIL}</p><p class="note">{today}</p></main>'''
    write("yinsi.html", page(L, f"{ys_t}｜一孔录", ys_sub, "yinsi.html", body)); urls.append(f"{DOMAIN}/{L.prefix}yinsi.html")
    if L.code.startswith("zh"):  # 12-13 登录第一期（主人点卡“破例做登录”）：账号页，只简繁；noindex、不进站点地图
        _zh = L.code == "zh-Hant"
        _zt = "我的"  # 2027-01-02 主人：“账号”改名“我的”
        _zi = ("讀書不用登入。登入只為一件事：把你在各章寫下的批註長期保住，換手機、換電腦都在。只用郵箱驗證碼，不設密碼；批註只給你自己看。" if _zh else "读书不用登录。登录只为一件事：把你在各章写下的批注长期保住，换手机、换电脑都在。只用邮箱验证码，不设密码；批注只给你自己看。")
        body = (f'<div class="chhead"><div class="wrap"><h1><span class="no">{"批註只給自己看" if _zh else "批注只给自己看"}</span>{_zt}</h1></div></div>'
                f'<main class="wrap narrow prose zhpage"><p>{_zi}<a href="{P}yinsi.html">{"隱私說明" if _zh else "隐私说明"} ›</a></p>'
                f'<div id="zhanghao"><noscript>{"要開啟 JavaScript 才能登入。" if _zh else "要打开 JavaScript 才能登录。"}</noscript></div></main>')
        write("zhanghao/index.html", page(L, f"{_zt}｜一孔录", _zi, "zhanghao/", body))

    kbar_top = ""
    if kw:
        # 勘误条目（11-13 主人：表格太宽、格子太窄，手机看不了）：改成一条一张卡，电脑上“原来/改为”左右并排，手机上上下排
        # 12-11 主人点卡勘误改版（丙）：每条有固定锚点 kw-N（N＝在 网站勘误.md 里的先后，只增不改），按书、按类筛，可搜，读者报的置前
        # 12-15 云雲勘误：原来、改为里引的原话本是繁体（或含“云”字），繁体页整页转换会把“云（说）”又转成“雲”；引号里的护住不转
        KWK = (lambda t: re.sub(r"“([^”]+)”", lambda m: f"“\ue010{m.group(1)}\ue011”" if (__import__("fanjian").t2s(m.group(1)) != m.group(1) or "云" in m.group(1)) else m.group(0), t)) if L.code == "zh-Hant" else (lambda t: t)
        def kcard(i, r):
            return (f'<li class="kwc" id="kw-{i}" data-b="{kw_book(r)}" data-t="{esc(r[3])}" data-r="{1 if kw_reader(r) else 0}"><p class="kwm"><span class="kwd">{esc(r[0])}</span><span class="kwe">{esc(r[1])} {esc(r[2])}</span><span class="kwt">{esc(r[3])}</span><span class="who">{esc(kw_who(r))}</span></p>'
                    f'<div class="kwx"><p class="kwo"><small>原来</small><span>{KWK(esc(r[4]))}</span></p><p class="kwn"><small>改为</small><span>{KWK(esc(r[5]))}</span></p></div>'
                    + (f'<p class="kwy"><small>依据</small>{esc(r[6])}</p>' if r[6] else "") + kw_go(r) + "</li>")
        # 12-14 全站审查第三批 B05：位置栏能认出章号的给“看这一章 ›”；带视频时间的再给该集 YouTube、哔哩哔哩带时间链接（与章页视频块同一来源 ch2ep）
        def kw_go(r):
            s = r[1] + " " + r[2]; bk = kw_book(r); out = []; c = None
            m = re.search(r"(?<![\d.])(\d{1,2})\.(\d{1,2})(?![\d.])", r[2])
            if m and bk == "论语" and m.group(1) in PIAN: c = f"{m.group(1)}.{m.group(2)}"; out.append(f'<a href="{P}{rel_of(c)}">看这一章 ›</a>')
            elif m and bk == "孟子" and L.code not in FL_NOIDX_L: out.append(f'<a href="{P}mengzi/{m.group(1)}.{m.group(2)}.html">看这一章 ›</a>')
            tm = re.search(r"(?:视频\s*)?(\d{1,2}):(\d{2})", r[2]) if r[1].startswith("视频") else None
            if tm:
                sec = int(tm.group(1)) * 60 + int(tm.group(2)); pn = r[1].split()[-1]
                cands = [(cc, v) for cc, v in ch2ep.items() if v[0].endswith(pn) or pn in v[0]]
                if c: cands = [x for x in cands if x[0] == c] or cands
                ep = next((v[1] for cc, v in cands if v[1].get("youtube") and (not v[1].get("public_at") or datetime.datetime.fromisoformat(v[1]["public_at"]) <= datetime.datetime.now(datetime.timezone.utc))), None)
                if ep:
                    out.append(f'<a href="https://www.youtube.com/watch?v={ep["youtube"]}&amp;t={sec}s" rel="noopener" target="_blank">YouTube {tm.group(1)}:{tm.group(2)} ›</a>')
                    if ep.get("bilibili"): out.append(f'<a href="https://www.bilibili.com/video/{ep["bilibili"]}/?t={sec}" rel="noopener" target="_blank">哔哩哔哩 {tm.group(1)}:{tm.group(2)} ›</a>')
                # 12-15：找不到对应上架片时不写“暂未上架”（道德经、三字经等片其实已发，只是没进章节对照表），不出链接即可
            return f'<p class="kwgo">{" ".join(out)}</p>' if out else ""
        kidx = list(enumerate(kw, 1))
        kcards = "".join(kcard(i, r) for i, r in reversed(kidx))
        ktable = f'<ol class="kwcards" id="kwall" lang="zh-Hans">{kcards}</ol>'
        if L.code.startswith("zh"):
            from collections import Counter as _C
            _bk = _C(kw_book(r) for r in kw); _tp = _C(r[3] for r in kw); _rd = [(i, r) for i, r in kidx if kw_reader(r)]
            chip = lambda k, v, n: f'<button type="button" data-k="{k}" data-v="{esc(v)}">{esc(v)} {n}</button>'
            kbar = ('<div class="kwbar"><input type="search" id="kwq" placeholder="搜勘误：输入字、词、人名或卷名" aria-label="搜勘误">'
                    '<div class="kwchips"><b>书</b>' + "".join(chip("b", k, n) for k, n in _bk.most_common()) + '</div>'
                    '<div class="kwchips"><b>类</b>' + "".join(chip("t", k, n) for k, n in _tp.most_common()) + chip("r", "读者报的", len(_rd)) + '</div>'
                    '<p class="kwcount" id="kwcount"></p></div>'
                    '<script>(function(){var b=document.querySelector(".kwbar");if(!b)return;function f(){document.documentElement.style.setProperty("--kwbh",(getComputedStyle(b).position==="sticky"?b.offsetHeight:0)+"px")}f();addEventListener("resize",f);if(location.hash){var t=document.getElementById(location.hash.slice(1));if(t)setTimeout(function(){t.scrollIntoView()},60)}})()</script>')
            krd = ('<section class="kwrd"><h2>读者报错、核实后改的</h2><p class="note">按来信先后倒排，署报错人自己定的网名。</p><ol class="kwcards">'
                   + "".join(kcard(i, r).replace(f'id="kw-{i}"', f'id="kwr-{i}"', 1) for i, r in reversed(_rd)) + '</ol></section>') if _rd else ""
            # 12-14 全站审查第二批 B06：筛选栏与检索框移到列表前（原先手机 390 宽在第 3729 像素），筛完点“看筛出的”跳到列表
            kbar_top = kbar.replace('<p class="kwcount" id="kwcount"></p></div>', '<p class="kwcount"><span id="kwcount"></span> <a href="#kwall">看列表 ↓</a></p></div>')
            ktable = krd + ktable + KW_FILTER_JS
    else:
        ktable = f'<p class="empty">{L.t("errata_empty")}</p>'
    stats = ""
    if kw:
        from collections import Counter
        cats = Counter(r[3] for r in kw); readers = [r for r in kw if kw_reader(r)]  # 12-13：与筛选栏“读者报的”同一口径
        stats = '<p class="kwstats">' + esc(L.t("kw_stats", n=len(kw), cats="、".join(f"{k} {v}" for k, v in cats.most_common()), m=len(readers))) + "</p>"
    names = list(dict.fromkeys(r[7].strip() for r in sorted(kw, key=lambda r: r[0]) if r[7].strip() not in KW_CAT))
    _nr = sum(1 for r in kw if kw_reader(r))
    thanks = f'<h2>{L.t("thanks_h")}</h2>' + (f'<p>{L.t("thanks_p")}</p><p class="thanks">' + "".join(f"<span>{esc(n)}</span>" for n in names) + "</p>" if names
              else (f'<p>{_nr} 处是读者指出的，来信的读者没有留网名。谢谢指正。</p>' if L.code.startswith("zh") else f'<p>{_nr} corrections came from readers, who left no name. Thank you.</p>') if _nr else f'<p class="empty">{L.t("thanks_none")}</p>')
    body = f'''<div class="chhead"><div class="wrap"><h1><span class="no">{L.t("errata_sub")}</span>{L.t("errata_title")}</h1></div></div>
<main class="wrap narrow prose"><p>{L.t("errata_p1")}</p><p>{L.t("errata_p2")}</p><p class="mailp">{MAIL}<small>{L.t("mail_note")}</small></p>{KW_ACT if L.code.startswith("zh") else ""}{"<p class=note>" + L.t("kw_note") + "</p>" if L.t("kw_note") else ""}{stats}{kbar_top}{kw_zongzhang() if L.code.startswith("zh") else ""}{ktable}{thanks}</main>'''
    write("kanwu.html", page(L, f'{L.t("errata_title")}｜一孔录', L.t("errata_p1"), "kanwu.html", body.replace("</main>", (f'<p class="note"><a href="{P}gaidong.html">{"按日期看网站上全部内容改动：改动记录 →" if L.code == "zh-Hans" else "按日期看網站上全部內容改動：改動記錄 →"}</a></p></main>' if L.code.startswith("zh") else "</main>"), 1))); urls.append(f"{DOMAIN}/{L.prefix}kanwu.html")
    if L.code == "zh-Hans" and kw: write("kanwu.xml", kanwu_rss(kw, DOMAIN))  # 12-11 勘误订阅源
    if L.code.startswith("zh"):  # 11-16 改动记录：按日期列新上的章、勘误、改读法；勘误卡片汇成勘误史（防抄：证明谁先有）
        _T = (lambda x: x) if L.code == "zh-Hans" else __import__("opencc").OpenCC("s2tw").convert
        _fs = json.load(open(os.path.join(HERE, "firstseen.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "firstseen.json")) else {}
        _days = {}
        for c, d in _fs.items(): _days.setdefault(d, {"new": [], "kw": []})["new"].append(c)
        for r in (kw or []): _days.setdefault(r[0], {"new": [], "kw": []})["kw"].append(r)
        for d0, nm0, t0 in GD_CHE: _days.setdefault(d0, {"new": [], "kw": []}).setdefault("che", []).append((nm0, t0))  # 12-14 空杯重建撤栏目
        for d0, nm0, u0, t0 in GD_LANMU: _days.setdefault(d0, {"new": [], "kw": []}).setdefault("lm", []).append((nm0, u0, t0))  # 新栏目（11-20 问易）
        _ck = lambda c: tuple(int(x) for x in c.split("."))
        _li = ""
        for d in sorted(_days, reverse=True):
            g = _days[d]; items = ""
            if g["new"]:
                cs = sorted(g["new"], key=_ck)
                items += (f'<li class="gdn"><b>{_T("新上")}</b>{_T("《论语》")} {len(cs)} {_T("章")}：' + "、".join(f'<a href="{href(c)}">{c}</a>' for c in cs) + "</li>")
            for nm0, t0 in g.get("che", []):
                items += f'<li class="gdn"><b>{_T("撤下")}</b>{_T(nm0)}：{_T(t0)}</li>'
            for nm0, u0, t0 in g.get("lm", []):
                items += f'<li class="gdn"><b>{_T("新栏目")}</b><a href="{u0}">{_T(nm0)}</a>：{_T(t0)}</li>'
            for r in g["kw"]:
                kind = _T("改读法") if r[3] == "读法" else _T("勘误")
                items += (f'<li class="gdk"><b>{kind}</b>{esc(_T(r[1]))} {esc(r[2])}（{esc(_T(r[3]))}）。{_T("原来")}：{esc(_T(r[4]).rstrip("。"))}；{"" if r[5].startswith("改") else _T("改为") + "："}{esc(_T(r[5]).rstrip("。"))}'
                          + (f'。{_T("依据")}：{esc(_T(r[6]))}' if r[6] else "") + f'。<small>{esc(_T(kw_who(r)))}</small></li>')
            _li += f'<li class="gdd" id="d{d}"><h2>{d}</h2><ul>{items}</ul></li>'
        _nkw = len(kw or []); _nr = sum(1 for r in (kw or []) if r[3] == "读法")
        body = (f'<div class="chhead"><div class="wrap"><h1><span class="no">{_T("什么时候上了什么、改了什么")}</span>{_T("改动记录")}</h1></div></div>'
                f'<main class="wrap narrow prose gaidong"><p>{_T("这里按日期记网站上的内容改动：新上的章、勘误、改读法。勘误一条不删，原来怎么说、改成什么、凭什么改都留着，合起来就是一孔录的勘误史。")}</p>'
                f'<p>{_T(f"到今天共上《论语》{len(_fs)} 章，勘误 {_nkw} 条，其中改读法 {_nr} 条。")}</p>'
                f'<p>{_T("每一次改动的原样也都公开：")}<a href="https://github.com/davidokant/yikonglu-site/commits/main" target="_blank" rel="noopener">{_T("网站源码的提交记录")}</a>{_T("；各日页面的第三方存档见")} <a href="https://web.archive.org/web/*/yikonglu.com/*" target="_blank" rel="noopener">Internet Archive</a>{_T("。")}</p>'
                f'<p class="note"><a href="{P}kanwu.html">{_T("看勘误卡片、报错 →")}</a></p><ol class="gdl">{_li}</ol></main>')
        write("gaidong.html", page(L, f'{_T("改动记录")}｜一孔录', _T("按日期列一孔录网站的内容改动：新上的章、勘误、改读法，附源码提交记录与第三方存档。"), "gaidong.html", body)); urls.append(f"{DOMAIN}/{L.prefix}gaidong.html")
    write("search.json", json.dumps(search_idx, ensure_ascii=False))
    # 检索页（11-13 主人：简洁，但带点再来的理由）：框下几个可点的词；没在搜时，下面放今日共读、最近新讲的章、上次读到哪
    s_extra = s_more = ""
    if True:  # 11-13 起今日共读、最近新讲、上次读到各语种都有；可点词是中文词，只放简繁
        zhS = L.code.startswith("zh")
        SW = (lambda x: x) if L.code == "zh-Hans" else __import__("opencc").OpenCC("s2twp").convert if L.code == "zh-Hant" else (lambda x: {"最近新讲的章": L.t("s_new"), "订阅更新": L.t("s_feed"), "上次读到": L.t("s_last")}.get(x, x))
        chips = ["鸟数飞", "主一无适", "孝弟", "巧言令色", "君子不器", "温故知新", "朝闻道"]
        if zhS: s_extra = '<p class="schips">' + SW("试试") + "：" + "".join(f'<a href="?q={esc(SW(w))}">{esc(SW(w))}</a>' for w in chips) + "</p>"
        _new = [c for c in (_vpub or pub)][-4:][::-1]
        def _d(c):
            t = ch2ep[c][1].get("public_at") or ""
            return f"{int(t[5:7])}-{int(t[8:10])}" if len(t) >= 10 else ""
        newl = "".join(f'<li><a href="{P}{rel_of(c)}"><em>{c}</em><b>{esc(title_of(c))}</b><small>{_d(c)}</small></a></li>' for c in _new)
        s_more = (f'<div class="smore"><section class="snew"><h2>{SW("最近新讲的章")}<a href="{P}feed.xml">{SW("订阅更新")}</a></h2><ol>{newl}</ol></section>'
                  f'<p class="slast" id="slast" hidden></p></div>'
                  '<script>(function(){try{var L=((JSON.parse(localStorage.getItem("yk_xd")||"{}").b||{}).lunyu||{}).last}catch(e){return}if(!L||!L.p)return;var p=document.getElementById("slast");'
                  'p.innerHTML=' + json.dumps(SW("上次读到") + ("：" if zhS or L.code == "ja" else ": ")) + '+\'<a href="\'+L.p+\'">\'+(L.no||L.c).replace(/[<>&]/g,"")+(L.ti?" "+L.ti.replace(/[<>&]/g,""):"")+\' →</a>\';p.hidden=false})();'
                  '(function(){var q=document.getElementById("q"),M=document.querySelector(".smore");if(!q||!M)return;function t(){M.hidden=!!new URLSearchParams(location.search).get("q")}t();window.addEventListener("popstate",t);document.querySelector(".sbox").addEventListener("submit",function(){setTimeout(function(){M.hidden=!!q.value.trim()},0)})})();</script>')
    # 12-14 全站审查第二批 E02：外文检索页写清能搜哪几本书，别的书请用中文原文查全站
    _sb = sorted({d["u"].split("/")[2] for d in search_idx if d["u"].count("/") > 2}) if not L.code.startswith("zh") else []
    _sn = {"en": {"lunyu": "Analects", "daodejing": "Daodejing", "sanzijing": "Three Character Classic"}, "ja": {"lunyu": "論語", "daodejing": "道徳経", "sanzijing": "三字経"}}.get(L.code, {"lunyu": "Analects", "daodejing": "Daodejing", "sanzijing": "Three Character Classic"})
    _bks = [_sn.get(b, b) for b in ("lunyu", "daodejing", "sanzijing") if b in _sb]
    s_scope = ("" if L.code.startswith("zh") or not _bks else
               (f'<p class="note sscope">この言語で検索できるのは{"・".join("『" + b + "』" for b in _bks)}です。ほかの書は<a href="/search.html">中国語の原文でサイト全体を検索</a>してください。</p>' if L.code == "ja" else
                f'<p class="note sscope">Searchable in this language: {", ".join(_bks)}. For the other books, <a href="/search.html">search the Chinese original across the whole site</a>.</p>'))
    body = f'''<div class="chhead"><div class="wrap"><h1><span class="no">{L.t("search_sub")}</span>{L.t("search_title")}</h1></div></div>
<main class="wrap narrow"><form class="sbox" onsubmit="go();return false"><input id="q" placeholder="{esc(L.t("search_ph2"))}"><button>{L.t("nav_search")}</button></form>{s_scope}{s_extra}<div id="res"></div>{s_more}</main>
<script>
{search_js(L, P, search_idx)}
</script>'''
    write("search.html", page(L, f'{L.t("search_title")}｜一孔录', L.t("search_sub"), "search.html", body))
    if L.code == "zh-Hans":  # GitHub Pages 只认根目录 404.html
        en = EXTRA_UI["en"]
        body = f'''<div class="chhead"><div class="wrap"><h1><span class="no">404</span>{L.t("nf_h")}</h1></div></div>
<main class="wrap narrow"><p class="lead">{L.t("nf_p")}</p><p class="lead" lang="en">{en["nf_h"]}. {en["nf_p"]}</p>
<form class="sbox" action="/search.html"><input name="q" placeholder="{esc(L.t("search_ph"))}"><button>{L.t("nav_search")}</button></form>
<p class="cta"><a class="btn" href="/shumu/">{L.t("btn_books")}</a><a class="btn ghost" href="/">yikonglu.com</a></p><h2 class="ph">{L.t("recent")}</h2>{toc(recent)}</main>'''
        write("404.html", page(L, f'{L.t("nf_h")}｜一孔录', L.t("nf_p"), "404.html", body, head_extra='<meta name="robots" content="noindex">' + SHORT_404_JS))
    # 支持一孔录（赞助）
    kofi = SUPPORT.get("kofi", "").strip()
    kbtn = f'<p><a class="btn" href="{esc(kofi)}" target="_blank" rel="noopener">{L.t("zc_kofi")}</a></p>' if kofi else f'<p class="note">{L.t("zc_soon")}</p>'
    order = [f"<p>{L.t('zc_wx')}</p>", kbtn] if L.code == "zh-Hans" else [kbtn, f"<p>{L.t('zc_wx')}</p>"]
    u = SUPPORT.get("usdt") or {}
    if u.get("address") and L.code != "zh-Hans":  # 加密货币只放外文和繁体页，不放面向大陆的简体页
        order.insert(1, f'<h2>{L.t("zc_usdt")}</h2><p class="usdt"><code>{esc(u["address"])}</code><button class="cp2" onclick="navigator.clipboard.writeText(this.previousElementSibling.textContent);this.textContent=\'{L.t("copied")}\'">{L.t("copy")}</button></p><p class="note">{esc(L.t("zc_usdt_net", n=u.get("network", "")))}</p>')
    _zf = ZC_FREE.get("zh" if L.code.startswith("zh") else L.code)  # 11-23 主人放行（对手调研三改之一）：不花钱的支持＝贴章页链接；只做中英日
    zc_free = f'<h2>{_zf[0]}</h2><p>{_zf[1]}</p>' if _zf else ""
    body = f'''<div class="chhead"><div class="wrap"><h1><span class="no">{L.t("zc_sub")}</span>{L.t("zc_title")}</h1></div></div>
<main class="wrap narrow prose"><p>{L.t("zc_p")}</p>{zc_free}{"".join(order)}{TM.lu_block() if L.code.startswith("zh") else ""}</main>'''
    write("zhichi.html", page(L, f'{L.t("zc_title")}｜一孔录', L.t("zc_sub"), "zhichi.html", body)); urls.append(f"{DOMAIN}/{L.prefix}zhichi.html")
    urls += SY.build(L, write, page, ANALYTICS.get("live"), DOMAIN)  # 一孔书院筹备页（11-09）
    urls += WY.build(L, write, page, DOMAIN)  # 问易（11-20 主人准上线试运营，只出简体）
    # 核验方法页（/fangfa.html）
    def zj_sec(L):
        t = ZJ_FF.get(L.code) or ZJ_FF.get("zh-Hans" if L.code.startswith("zh") else "en")
        return f'<h3 id="zhujian">{t[0]}</h3><p>{t[1]}</p>'
    F = lang_tab(FANGFA, L.code)
    try: DC = json.load(open(DRAFT_FILE, encoding="utf-8"))
    except Exception: DC = None
    ul = lambda xs: "<ul>" + "".join(f"<li>{x.replace('{p}', P)}</li>" for x in xs) + "</ul>"
    tbl = '<table><thead><tr>' + "".join(f"<th>{h}</th>" for h in F["th"]) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in F["rows"]) + "</tbody></table>"
    s5 = f'<p>{F["s5p"].replace("{p}", P)}</p>'
    if "bth" in F:  # 11-14 主人：公开的数字不必按章、按集列，以书为单位算
        _now = datetime.datetime.now(datetime.timezone.utc)
        _dc = {}
        for r in (DC or {}).get("rows", []):
            bk = (r.get("first") or "论语-").split("-")[0]; t = _dc.setdefault(bk, [0, 0, 0]); t[0] += 1; t[1] += r["segments"]; t[2] += r["changed"]
        _ly_vid = {D["ch2ep"][c][0] for c in pub if c in D["ch2ep"] and D["ch2ep"][c][1].get("youtube") and (not D["ch2ep"][c][1].get("public_at") or datetime.datetime.fromisoformat(D["ch2ep"][c][1]["public_at"]) <= _now)}
        _ddj_v = [c for c in range(1, 82) if ddj_has_vid(c)]
        BK = [("论语", "lunyu/", sum(PIAN[p][3] for p in PIAN), F["u_zhang"], len(pages_avail), len(pub), len(_ly_vid), None),
              ("道德经", "daodejing/", 81, F["u_zhang"], len(json.load(open(os.path.join(HERE, "ddj_pages.json"), encoding="utf-8"))), len(_ddj_v), len({DDJ_EPS[str(c)].get("youtube") for c in _ddj_v}), len(DDJ_LYHJ)),
              ("三字经", "sanzijing/", len(SZJ), F["u_jiang"], len(SZJ_JL["pages"]), 0, 0, len(SZJ_LYHJ))]
        def _chg(bk):
            t = _dc.get(bk)
            return F["chg"].format(e=t[0], s=t[1], c=t[2], r=round(100 * t[2] / t[1], 1)) if t and t[1] else F["chg0"]
        # 12-14 全站审查第二批 B07：“已讲”拆三行：有讲读文字、视频已审片定版（定版记录）、已有公开视频（章数＋集数）；数字都由数据算，不手写
        _ly_vch = sum(1 for c in pub if c in D["ch2ep"] and D["ch2ep"][c][0] in _ly_vid)
        _dbn = {"论语": len((D.get("hd3") or {}).get("yk") or {}), "道德经": len(_ddj_v), "三字经": 0}
        _vch = {"论语": _ly_vch, "道德经": len(_ddj_v), "三字经": 0}
        _rows = [[f"{n}{un}" for b, u, n, un, pg, done, nv, hj in BK], [f"{pg}{F['u_ye']}" for b, u, n, un, pg, done, nv, hj in BK],
                 [f"{done}{un}" for b, u, n, un, pg, done, nv, hj in BK], [f"{_dbn[b]}{un}" for b, u, n, un, pg, done, nv, hj in BK],
                 [f"{_vch[b]}{un}" + (f"<br><small>{nv}{F['u_ji']}</small>" if nv else "") for b, u, n, un, pg, done, nv, hj in BK],
                 [F["lyhj_main"] if hj is None else F["lyhj"].format(n=hj) for b, u, n, un, pg, done, nv, hj in BK], [_chg(b) for b, *_ in BK]]
        s5 += ('<table class="num bybook"><thead><tr><th></th>' + "".join(f'<th><a href="{P if (L.code.startswith("zh") or u == "lunyu/" or (u == "daodejing/" and L.code in DDJ_FL) or (u == "sanzijing/" and L.code in SZJ_FL)) else "/"}{u}">{F.get("bn", [x[0] for x in BK])[i]}</a></th>' for i, (b, u, *_) in enumerate(BK)) + "</tr></thead><tbody>"
               + "".join(f'<tr><th scope="row">{h}</th>' + "".join(f"<td>{v}</td>" for v in r) + "</tr>" for h, r in zip(F["bth"][:2] + ({"zh-Hans": ["有讲读文字", "视频已审片定版", "已有公开视频"], "zh-Hant": ["有講讀文字", "視頻已審片定版", "已有公開視頻"], "ja": ["講読の文章あり", "動画を審査・確定", "公開済みの動画"]}.get(L.code) or ["With a written reading", "Video reviewed and finalised", "Video published"]) + F["bth"][4:], _rows))
               + "</tbody></table>")
        if DC: s5 += f'<p><small>{F["s5c"].format(d=DC.get("updated", ""))}</small></p>'
        if "ect" in F and CT_NUM[0]: s5 += f'<p>{F["ect"].format(n=CT_NUM[0])}</p><p>{F["chk"].format(n=CT_NUM[1])}</p>'  # 11-23 主人放行（对手调研三改之三）：错误记录条数、自动检查项数，生成时现算
    if L.code.startswith("zh") and not HD_OFF:  # 11-16 改动单二：公开核对账本（《论语》），数字全从页面数据现算
        _all = sum(PIAN[p][3] for p in PIAN); _wj = [c for c in D["qw"] if c not in pubset]
        _ct = [x for c in pub for x in gao.get(c, {}).get("cites", [])]
        _cok = sum(1 for x in _ct if x["pages"]); _coth = len(_ct) - _cok; _cpa = sum(1 for x in _ct if x["pages"] and x["para"])
        _cdh = sum(len(HD_DAIHE.get(c, ())) for c in pub)
        _rd = [(c, x) for c in pub for x in gao.get(c, {}).get("reads", [])]
        _rz = sum(1 for c, x in _rd if x["zi"] in {k.split("|")[0] for _, _, k, gg, _ in ZD["per"].get(c, []) if gg})
        _bok = sum(1 for c in _wj if c in D.get("bh_ok", ()) and D["baihua"].get(c)); _bdraft = sum(1 for c in _wj if c not in D.get("bh_ok", ()) and D["baihua"].get(c))
        _zy = sum(1 for c in pub if c in D["zy"]); _kw = len(D["kw"])
        _pill = lambda cls, t: f'<span class="hm {cls}">{t}</span>'
        _tr = lambda a, b, c_, d, e: f'<tr><th scope=row>{a}</th><td>{b}</td><td>{c_}</td><td>{d}</td></tr><tr class="hdn"><td colspan="4">{e}</td></tr>'
        _h3 = D["hd3"]; _yks = [c for c in pub if c in _h3["yk"]]; _ykl = max((v[-1][0] for v in _h3["yk"].values()), default="")
        _zqs = [c for c in pub if c in _h3["zq"]]; _zqn = [c for c in _zqs if not _h3["zq"][c][1]]; _zql = max((_h3["zq"][c][0] for c in _zqn), default="")
        _rds = sum(len(v) for v in _h3["rd"].values()); _rdl = max((r[0] for v in _h3["rd"].values() for r in v), default="")
        _nvn = sum(1 for c in pub if not D["ch2ep"][c][1].get("youtube"))  # 有讲读、视频还没出的章
        _ngn = sum(1 for c in pub if D["ch2ep"][c][1].get("nogao"))  # 其中还没写讲稿、据原页整理的章
        _big = (f'<div class="hd3big"><div class="yk"><b>{len(_yks)}<small>章</small></b><span>一孔审片版</span><p>讲到这些章的视频一孔都看过、定了版，以定版记录为准；网页上的文字不算在内' + (f'，最近一次 {_ykl}' if _ykl else '') + '</p></div>'
                f'<div><b>{len(_zqs)}<small>章</small></b><span>智器核</span><p>智器对着原页图核过页码的已讲章；{len(_zqs) - len(_zqn)} 章核于 11-16 以前' + (f'，之后新核 {len(_zqn)} 章，最近 {_zql}' if _zqn else '') + '</p></div>'
                f'<div><b>{_rds}<small>条</small></b><span>读者报错后改过</span><p>' + (f'最近一次 {_rdl}，' if _rdl else '') + f'每条链到<a href="{P}kanwu.html">勘误页</a>，署报错人网名（经本人同意）</p></div></div>'
                f'<p>三种分开计，日期从开始记录那天起算，之前的不补。</p>')
        s5 += (f'<h3 id="hedui">核到哪了：《论语》核对账本</h3>{_big}<p>章页上每一类内容都带一个小标记：{_pill("ok", "对过原页")}是对着底本原页图核过，页码可以点开看；{_pill("mid", "已核")}是核过、但没有可点的原页：白话、一孔之见取自视频讲稿（讲稿经一孔审片定版），网页整理由智器完成，个别引文核到的是别的版本；{_pill("todo", "待核")}是还没核完的，核完之前不上页面。下面的数字由网站每次生成时现算。</p>'
               f'<table class="num hdt"><thead><tr><th></th><th>{_pill("ok", "对过原页")}</th><th>{_pill("mid", "已核")}</th><th>{_pill("todo", "待核／初稿")}</th></tr></thead><tbody>'
               + _tr("原文", f"{_all} 章", "—", "—", f"全书每章都标了朱注本页码；其中 {len(ZJD['on'])} 章每个字框到了原页的列上")
               + _tr("引文（朱注等）", f"{_cok} 条", f"{_coth} 条", f"{_cdh} 条", f"已讲 {len(pub)} 章视频里引到的话；{_cpa} 条标“转述”，是概括意思")
               + _tr("读音", f"{_rz} 处", f"{len(_rd) - _rz} 处", "—", "有朱注反切的照反切，和今天通行读法不同的另注“今多读”")
               + _tr("白话", "—", f"{len(pub) + _bok} 章", f"{_bdraft} 章", (f"已讲 {len(pub)} 章取自讲稿：已出视频的 {len(pub) - _nvn} 章讲稿经一孔审片定版，视频制作中的 {_nvn - _ngn} 章先用讲稿、页上标明{f"；还没写讲稿的 {_ngn} 章按底本原页直译、页上标“据原页”" if _ngn else ""}；网页整理由智器完成；未讲章是按底本直译的初稿，页上标明" if _nvn else f"已讲 {len(pub)} 章取自视频讲稿（讲稿经一孔审片定版），网页整理由智器完成；未讲章是按底本直译的初稿，页上标明"))
               + _tr("一孔之见", "—", f"{len(pub)} 章", "—", f"一孔自己的读法，不是古注；其中 {_zy} 章各家读法不同，一孔在几家里选定一种")
               + f'</tbody></table><p>做法：引文、读音的页码由智器对着原页图逐条找出，页上可点开核对；白话取自讲稿，一孔之见单独写成（已出视频的讲稿经一孔审片定版，视频还在制作的章页上另标“讲稿”），网页整理由智器完成。错了公开改，记在<a href="{P}kanwu.html">勘误页</a>，现有 {_kw} 条。</p>')
    elif DC and DC.get("rows"):
        s5 += f'<p>{F["s5c"].format(n=DC["episodes"], s=DC["segments"], c=DC["changed"], r=DC["ratio"], d=DC["updated"])}</p>'
        def eplink(ep):
            ch = (EPIS.get(ep) or {}).get("chapters") or []
            if not ch: return esc(ep)
            pn, cn = ch[0].split("."); return f'<a href="{P}lunyu/{PIAN[pn][1]}/{cn}.html">{esc(ep)}</a>'
        s5 += '<table class="num"><thead><tr>' + "".join(f"<th>{h}</th>" for h in F["cth"]) + "</tr></thead><tbody>" + "".join(f'<tr><td>{eplink(r["ep"])}</td><td>{r["segments"]}</td><td>{r["changed"]}</td><td>{round(100 * r["changed"] / r["segments"], 1) if r["segments"] else 0}%</td></tr>' for r in DC["rows"]) + "</tbody></table>"
    logs = "".join(f"<li>{a} {b}</li>" for a, b in F["logs"])
    body = f'''<div class="chhead"><div class="wrap"><h1><span class="no">{F["sub"]}</span>{F["title"]}</h1></div></div>
<main class="wrap narrow prose"><p>{F["intro"]}</p><h2>{F["s1h"]}</h2>{ul(F["s1"])}<h2>{F["s2h"]}</h2><ol>{"".join(f"<li>{x.replace('{p}', P)}</li>" for x in F["s2"])}</ol>
<h2>{F["s3h"]}</h2><p>{F["s3p"]}</p>{tbl}<p>{F["s3n"]}</p><h2>{F["s4h"]}</h2>{ul(F["s4"])}<h2>{F["s5h"]}</h2>{s5}{zj_sec(L)}<h2>{F["s6h"]}</h2><p>{F["s6"].replace("{p}", P)}</p><h3>{F["log"]}</h3><ul>{logs}</ul></main>'''
    write("fangfa.html", page(L, f'{F["title"]}｜一孔录', F["sub"], "fangfa.html", body)); urls.append(f"{DOMAIN}/{L.prefix}fangfa.html")
    if L.code.startswith("zh"):  # 12-08 主人点卡：“怎么读”一页（朱子读书法八句，配四库本《朱子语类》原页），数据 tools/dufa.json
        DF = json.load(open(os.path.join(HERE, "dufa.json"), encoding="utf-8")); _t2s = __import__("fanjian").t2s
        CN_ = "一二三四五六七八九十"
        secs = "".join(f'<section class="dfsec"><h2>{CN_[n]}　{esc(it["h"])}</h2>'
                       f'<figure class="dfimg"><a href="{IMG}/dushufa/yb/zzyl-{it["img"]}.webp" target="_blank"><img loading="lazy" src="{IMG}/dushufa/yb/zzyl-{it["img"]}.webp" width="{it["wh"][0]}" height="{it["wh"][1]}" alt="《朱子语类》四库全书本原页：{esc(_t2s(it["q"]))}"></a></figure>'
                       f'<blockquote class="dfq">{esc(_t2s(it["q"]))}</blockquote><p><b>白话：</b>{esc(it["bh"])}</p><p><b>所以：</b>{esc(it["so"])}</p><p class="note">出处：{esc(it["src"])}</p></section>'
                       for n, it in enumerate(DF["items"]))
        body = (f'<div class="chhead"><div class="wrap"><h1><span class="no">{DF["sub"]}</span>{esc(DF["title"])}</h1></div></div>'
                f'<main class="wrap narrow prose dufa"><p>{esc(DF["intro"])}</p>{secs}<p class="note">{DF["foot"].replace("{p}", P)}</p></main>'
                '<style>.dufa .dfsec{overflow:hidden;margin:2.2em 0}.dufa .dfimg{float:right;margin:0 0 .6em 1.2em;width:min(34%,190px)}.dufa .dfimg img{width:100%;height:auto;border:1px solid #ddd5c4}'
                '.dufa .dfq{font-size:1.25em;margin:.4em 0 .8em}</style>')
        write("dufa/index.html", page(L, f'{DF["title"]}｜一孔录', DF["intro"][:60], "dufa/", body, codes=["zh-Hans", "zh-Hant"])); urls.append(f"{DOMAIN}/{L.prefix}dufa/")
    # 11-14 主人：问一孔并进关于页（about.html#wen），旧 /wen.html 跳过去（视频简介里写过“官网点问一孔”）
    write("wen.html", redirect_page(L, f"{L.prefix}about.html", "#wen", lang_tab(WEN, L.code)["title"]))
    # 免费读本（PDF 放 tools/root/duben/，原样拷到站点 /duben/）
    # 主人 11-08：读本分两种（成人逐字读本／亲子讲读本），每种写明给谁、怎么用；书架式，封面图为主（cover-<f>[-hant].jpg，A5 竖比例）
    # 每本：(标题键或文字, 说明键或文字, 文件名, 有无繁体)
    DB_KINDS = [("db_k_cj", "db_k_cj_who", "db_k_cj_how", [("db_cj", "db_cj_meta", "lunyu-chongjian", True)])] if os.path.exists(os.path.join(HERE, "root", "duben", "cover-lunyu-chongjian.jpg")) else []  # 11-14 主人“过”：《论语》智器重建本排最前，学而篇逐字读本留在下面
    # 11-14 主人：学而篇逐字读本退役（全书智器重建本已覆盖），旧 /duben/lunyu-xueer*.pdf 由 404 页跳到智器重建本
    if os.path.exists(os.path.join(HERE, "root", "duben", "cover-sanzijing-fuqin.jpg")):  # 三字经父亲讲义（主人 11-08 定免费放出）
        DB_KINDS.append(("db_k_kids", "db_k_kids_who", "db_k_kids_how", [("db_szj", "db_szj_meta", "sanzijing-fuqin", False)]))
    hz = "-hant" if L.code == "zh-Hant" else ""
    XL = {"en": "English", "ja": "日本語"}  # 11-14 智器重建本出了英日版：英日站书架以本语种 PDF 为主，其余语种多两个按钮
    XQ = json.load(open(os.path.join(HERE, "xingqiu.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "xingqiu.json")) else None  # 12-12 私域：读本页星球入口，份数照 xingqiu.json，不写死
    XQ_IN = {"zh-Hans": "已收进一孔录原页书房（知识星球）", "zh-Hant": "已收進一孔錄原頁書房（知識星球）", "ja": "会員向け書庫（知識星球・中国語）に収めました", "en": "Now in our members' library on Zhishi Xingqiu (Chinese)"}
    def db_item(n, m, f, hant):
        if XQ and f in ("sanzijing-fuqin", "lunyu-chongjian"):  # 12-12 主人：网站只给年历当钩子，其余读本都放进星球
            cv = f"{f}-{L.code}" if f == "lunyu-chongjian" and L.code in ("en", "ja") else (f + ("-hant" if L.code == "zh-Hant" and f == "lunyu-chongjian" else ""))  # 12-12：《三字经》读本收进星球，撤下载，只留封面与一句；旧版已下载的不追
            return (f'<li><a class="dbcover" href="{esc(XQ["join_url"])}" target="_blank" rel="noopener"><img src="/duben/cover-{cv}.jpg" alt="{L.t(n)}" width="240" height="340" loading="lazy"></a>'
                    f'<b>{L.t(n)}</b><span class="note">{L.t(m)}</span><span class="dbbtns"><a class="btn ghost" href="{esc(XQ["join_url"])}" target="_blank" rel="noopener">{XQ_IN.get(L.code, XQ_IN["en"])}</a></span></li>')
        if f == "lunyu-nianli":  # 12-12：《论语》年历常年版，直接下载、不收邮箱，放《论语》读本前作第一推荐
            return (f'<li><a class="dbcover" href="/nianli/lunyu-nianli.pdf" download><img src="/nianli/cover-lunyu-nianli.jpg" alt="《论语》年历" width="240" height="340" loading="lazy"></a>'
                    f'<b>{"《論語》年曆（常年版）" if L.code == "zh-Hant" else "《论语》年历（常年版）"}</b><span class="note">{"一天一課，365 課讀完一部《論語》，年年同一天讀同一章。橫版 A4，可列印 · 27 頁 · 約 3 MB · 簡體" if L.code == "zh-Hant" else "一天一课，365 课读完一部《论语》，年年同一天读同一章。横版 A4，可打印 · 27 页 · 约 3 MB"}</span>'
                    f'<span class="dbbtns"><a class="btn" href="/nianli/lunyu-nianli.pdf" download>{"下載" if L.code == "zh-Hant" else "下载"} PDF</a><a class="btn ghost" href="{P}nianli/">{"看全年課表" if L.code == "zh-Hant" else "看全年课表"} →</a></span></li>')
        xl = [k for k in XL if os.path.exists(os.path.join(HERE, "root", "duben", f"{f}-{k}.pdf"))]
        if L.code in xl:
            return (f'<li><a class="dbcover" href="/duben/{f}-{L.code}.pdf" download><img src="/duben/cover-{f}-{L.code}.jpg" alt="{L.t(n)}" width="240" height="340" loading="lazy"></a>'
                    f'<b>{L.t(n)}</b><span class="note">{L.t(m)}</span><span class="dbbtns"><a class="btn" href="/duben/{f}-{L.code}.pdf" download>{XL[L.code]} PDF</a>'
                    f'<a class="btn ghost" href="/duben/{f}.pdf" download>{L.t("db_hans")} PDF</a><a class="btn ghost" href="/duben/{f}-hant.pdf" download>{L.t("db_hant")} PDF</a></span></li>')
        xb = "".join(f'<a class="btn ghost" href="/duben/{f}-{k}.pdf" download lang="{k}">{XL[k]} PDF</a>' for k in xl)
        cf = f + (hz if hant else "")
        return (f'<li><a class="dbcover" href="/duben/{cf}.pdf" download><img src="/duben/cover-{cf}.jpg" alt="{L.t(n)}" width="240" height="340" loading="lazy"></a>'
                f'<b>{L.t(n)}</b><span class="note">{L.t(m)}</span><span class="dbbtns"><a class="btn" href="/duben/{f}.pdf" download>{L.t("db_hans") if hant else ("下载" if L.code.startswith("zh") else "Download")}{" PDF" if hant else ""}</a>'
                + (f'<a class="btn ghost" href="/duben/{f}-hant.pdf" download>{L.t("db_hant")} PDF</a>' if hant else "") + xb + '</span></li>')
    if L.code.startswith("zh") and DB_KINDS and DB_KINDS[0][0] == "db_k_cj" and os.path.exists(os.path.join(HERE, "root", "nianli", "lunyu-nianli.pdf")):
        DB_KINDS[0] = (DB_KINDS[0][0], DB_KINDS[0][1], DB_KINDS[0][2], [("", "", "lunyu-nianli", False)] + DB_KINDS[0][3])
    xq = ""
    if XQ and L.code.startswith("zh"):  # 12-12 读本页顶部星球入口：价格只写以星球页面为准
        _h = L.code == "zh-Hant"; _c = lambda a, b: b if _h else a
        xq = (f'<section class="xqbox"><h2 class="ph">{_c("一孔录原页书房（知识星球）", "一孔錄原頁書房（知識星球）")}</h2>'
              f'<p>{_c("一孔录自己的星球，放整理好的原页底本、专属读本和每周答问；视频和网站的讲读一直免费。", "一孔錄自己的星球，放整理好的原頁底本、專屬讀本和每週答問；影片和網站的講讀一直免費。")}</p>'
              f'<p><b>{_c("星球里现有", "星球裡現有")} {int(XQ["count"])} {_c("份整理好的底本和读本：", "份整理好的底本和讀本：")}</b></p><ul>' + "".join(f"<li>{esc(x)}</li>" for x in XQ["items"]) + "</ul>"
              f'<div class="xqjoin"><p><a class="btn" href="{esc(XQ["join_url"])}" target="_blank" rel="noopener">{_c("加入星球", "加入星球")} →</a></p><img class="xqqr" src="/assets/xingqiu-duben-qr.png" alt="{_c("星球二维码", "星球二維碼")}" width="140" height="140" loading="lazy"></div>'
              f'<p class="note">{_c("年费以星球页面为准。资源仅供成员个人学习。", "年費以星球頁面為準。資源僅供成員個人學習。")}</p></section>'
              '<style>.xqbox{border:1px solid var(--fg,#222);padding:14px 18px;margin:1.2em 0 2em}.xqbox h2{margin-top:0}.xqjoin{display:flex;align-items:center;gap:20px;flex-wrap:wrap}.xqqr{width:140px;height:140px;border:1px solid #ddd}</style>')
    rows = "".join(f'<section class="dbkind"><h2 class="ph">{L.t(kt)}</h2><p class="dbwho"><b>{L.t("db_who")}</b>{L.t(kw)}</p><p class="dbwho"><b>{L.t("db_how")}</b>{L.t(kh)}</p>'
                   f'<ul class="duben shelf">{"".join(db_item(*it) for it in items)}</ul></section>' for kt, kw, kh, items in DB_KINDS)
    wx = ""  # 主人 11-08：删“公众号回复读本领取”——到公众号还是回这条链接，绕圈
    body = f'''<div class="chhead"><div class="wrap"><h1><span class="no">{L.t("db_sub")}</span>{L.t("db_title")}</h1></div></div>
<main class="wrap narrow prose"><p>{L.t("db_p")}</p>{xq}{rows}{wx}<p class="note">{L.t("db_note")} <a href="{P}kanwu.html">{L.t("nav_errata")}</a></p></main>'''
    write("duben.html", page(L, f'{L.t("db_title")}｜一孔录', L.t("db_sub"), "duben.html", body)); urls.append(f"{DOMAIN}/{L.prefix}duben.html")
    # 读本总页地址固定为 /duben.html（11-08 发布线程定，各平台简介指这里）；/duben/ 只做跳转，免得有人敲成目录 404
    write("duben/index.html", f'<!doctype html><meta charset="utf-8"><title>{L.t("db_title")}</title><link rel="canonical" href="{DOMAIN}/{L.prefix}duben.html"><meta name="robots" content="noindex"><meta http-equiv="refresh" content="0;url=/{L.prefix}duben.html"><a href="/{L.prefix}duben.html">{L.t("db_title")}</a>')
    # 版本与许可
    cards = ""
    for aid, name, rows in BANBEN:
        cards += f'<section class="bbcard" id="{aid}"><h2>{esc(name)}</h2><dl lang="zh-Hans">' + "".join(f"<dt>{L.t(k)}</dt><dd>{v}</dd>" for k, v in rows) + "</dl></section>"
    body = f'''<div class="chhead"><div class="wrap"><p class="crumb"><a href="{P}shumu/">{L.t("nav_books")}</a> › <a href="{P}lunyu/">{L.t("lunyu")}</a></p><h1><span class="no">{L.t("bb_sub")}</span>{L.t("bb_title")}</h1></div></div>
<main class="wrap narrow prose"><p>{L.t("bb_p")}</p>{cards}{f'<p><a href="{P}lunyu/zhanghao/">《论语》章号对照：朱熹集注本 498 章与杨伯峻译注本 512 章 →</a></p>' if L.code.startswith("zh") and ZHANGHAO else ""}</main>'''
    write("lunyu/banben/index.html", page(L, f'《论语》{L.t("bb_title")}｜一孔录' if L.code.startswith("zh") else f'{L.t("bb_title")}｜一孔录', L.t("bb_sub"), "lunyu/banben/", body)); urls.append(f"{DOMAIN}/{L.prefix}lunyu/banben/")
    urls += DY.build(L, write, page, P, DOMAIN, lambda c: f"{P}lunyu/{PIAN[c.split('.')[0]][1]}/{c.split('.')[1]}.html", None)  # 11-27 易读错字速查（简繁英）
    if L.code.startswith("zh") and ZHANGHAO:  # 11-23 主人放行（对手调研三改之二）：章号对照页，朱注 498 ↔ 杨伯峻 512；只放章号与拆合，不放杨本文字页码
        _pn = lambda c: PIAN[c.split(".")[0]][0].split("第")[0]
        def _zrow(r, hl):
            c, y, k = r["朱注章号"], r["杨伯峻章号"].split("|"), r["同章或拆合"]
            if k.startswith("朱注一章"): note = f"朱注一章，杨本分作 {'、'.join(y)} 共 {len(y)} 章"
            elif k.startswith("朱注多章"):
                sib = [x["朱注章号"] for x in ZHANGHAO if x["杨伯峻章号"] == r["杨伯峻章号"]]
                note = f"杨本 {y[0]} 一章，朱注分作 {'、'.join(sib)} 共 {len(sib)} 章"
            else: note = ""
            return (f'<tr{" class=hl" if hl and note else ""}><td>{_pn(c)}</td><td><a href="{href(c)}">{c}</a></td><td>{"、".join(f"<span>{x}</span>" for x in y)}</td><td>{note}</td></tr>')
        _th = "<thead><tr><th>篇</th><th>朱注章号</th><th>杨伯峻章号</th><th>拆合</th></tr></thead>"
        _diff = [r for r in ZHANGHAO if r["同章或拆合"] != "同章"]
        _n_split = sum(1 for r in _diff if r["同章或拆合"].startswith("朱注一章")); _n_merge = len({r["杨伯峻章号"] for r in _diff if r["同章或拆合"].startswith("朱注多章")})
        _yang = len({y for r in ZHANGHAO for y in r["杨伯峻章号"].split("|")})
        body = f'''<div class="chhead"><div class="wrap"><p class="crumb"><a href="{P}shumu/">书目</a> › <a href="{P}lunyu/">《论语》</a> › <a href="{P}lunyu/banben/">版本说明</a></p><h1><span class="no">朱注本 {len(ZHANGHAO)} 章 · 杨本 {_yang} 章</span>《论语》章号对照</h1></div></div>
<style>.zhtb{{width:100%;border-collapse:collapse;font-size:.95em}}.zhtb th,.zhtb td{{padding:.3em .5em;border-bottom:1px solid rgba(35,80,63,.15);text-align:left}}.zhtb tr.hl td{{background:rgba(138,90,44,.09)}}.zhtb td:nth-child(-n+2),.zhtb th,.zhtb td span{{white-space:nowrap}}@media(max-width:600px){{.zhtb{{font-size:.85em}}.zhtb th,.zhtb td{{padding:.3em .25em}}}}</style>
<main class="wrap narrow prose"><p>一孔录的《论语》章号依朱熹《论语集注》（《四部备要》本），共 {len(ZHANGHAO)} 章。今天很多书和网站按杨伯峻《论语译注》编号，共 {_yang} 章。两本经文相同，只是分章拆合不同：{_n_split} 处朱注的一章，杨本拆成两到四章；{_n_merge} 处杨本的一章，朱注分成两章。所以从《公冶长》起，两边的编号会错开。下表列出每一章的两种编号，点朱注章号进入章页。</p>
<h2>拆合不同的地方</h2><table class="zhtb">{_th}<tbody>{"".join(_zrow(r, False) for r in _diff)}</tbody></table>
<h2>全部 {len(ZHANGHAO)} 章</h2><p class="note">底色标出的是拆合不同的章。</p><table class="zhtb">{_th}<tbody>{"".join(_zrow(r, True) for r in ZHANGHAO)}</tbody></table>
<p class="note">对照依两本经文逐句比对而得。杨伯峻《论语译注》仍在版权期，这里只列章号，不录杨本文字。</p></main>'''
        write("lunyu/zhanghao/index.html", page(L, "《论语》章号对照：朱熹集注本与杨伯峻译注本｜一孔录", f"朱注 {len(ZHANGHAO)} 章与杨伯峻 {_yang} 章逐章对照，标出拆合不同的地方", "lunyu/zhanghao/", body)); urls.append(f"{DOMAIN}/{L.prefix}lunyu/zhanghao/")
    if L.code.startswith("zh"):  # 11-16 主人点卡“先上《论语》选书页”：只做《论语》、不挂购买链接，当收录页（内容稿 评审/2026-11-16-书院题名开卖/论语选书页-内容稿-v1.md）
        body = f'''<div class="chhead"><div class="wrap"><p class="crumb"><a href="{P}shumu/">书目</a> › <a href="{P}lunyu/">《论语》</a></p><h1><span class="no">想读纸本</span>读《论语》，选哪个本子</h1></div></div>
<main class="wrap narrow prose"><p>一孔录讲《论语》，用的是朱熹《论语集注》，片子和网站上的原页出自《四部备要》本《四书集注》（见<a href="{P}lunyu/banben/">版本说明</a>）。《四部备要》本现在没有单行的零售本，下面第一本是同一注本的通行整理本。只看书好不好、和这里讲的对不对得上。</p>
<h2>想对着一孔录读：朱熹《四书章句集注》，中华书局</h2><ul>
<li>好在哪：一孔录引的朱注就在这本里。一本管《论语》《孟子》《大学》《中庸》四部，以后读《孟子》还能接着用。</li>
<li>缺点：只有原文和朱注，没有白话翻译；繁体字，第一次读古书会吃力。建议先配着网站每章的白话读。</li>
<li>常见两种：“新编诸子集成”本（1983 年初版，以后多次重印）；“中华国学文库”精装本（2011 年第 1 版，ISBN 9787101074604）。内容都是朱熹的集注，挑开本和装帧就行。</li></ul>
<h2>想先读懂白话：杨伯峻《论语译注》，中华书局</h2><ul>
<li>好在哪：现代最通行的《论语》译注，每章有注释、有白话译文。另有简体字本（2006 年起），去掉了繁体本书后的“论语词典”等研究部分，更轻。</li>
<li>缺点：杨伯峻有些章的解法和朱熹不同。读到不一样的地方，对照一孔录的朱注和一孔之见，正好看两家怎么分歧。</li></ul>
<h2>想读得有味道：钱穆《论语新解》，生活·读书·新知三联书店</h2><ul>
<li>好在哪：每章有白话试译，有钱穆自己的解说，文字平和耐读。三联“钱穆作品系列”本 2002 年出版。</li>
<li>缺点：和杨伯峻一样，有些地方不从朱注，要自己分辨。</li></ul>
<h2>读完还想深究</h2><p>程树德《论语集释》（中华书局“新编诸子集成”，程俊英、蒋见元点校），把历代各家注解按章汇在一起。书厚、价高，适合已经读过一遍、想看各家怎么争的人。</p>
<h2>怎么辨别好本子</h2><ul>
<li>看出版社：中华书局、上海古籍、三联这类专业出版社；不买只署“编委会”、不说底本的“国学经典大全”。</li>
<li>看整理者：署了具体的点校者或译注者，前言写明用的什么底本。</li>
<li>看是不是全本：标题写“精选”“青少年版”“图解”的，多半不全。</li>
<li>到手翻十页对原文，错字多的就退。版权页要有出版社全称、版次、印次、书号、CIP 数据核字号、定价；缺一项就要多留心。</li></ul>
<p class="note">一孔录全站内容免费，按 CC BY 4.0 共享。纸本只是为了想拿在手上读的人。</p></main>'''
        write("lunyu/xuanshu.html", page(L, "读《论语》选哪个本子：朱熹集注、杨伯峻译注、钱穆新解怎么选｜一孔录", "想读纸本《论语》：对着一孔录读选朱熹《四书章句集注》，先读懂白话选杨伯峻《论语译注》，读得有味道选钱穆《论语新解》；附怎么辨别好本子。", "lunyu/xuanshu.html", body, codes=["zh-Hans", "zh-Hant"])); urls.append(f"{DOMAIN}/{L.prefix}lunyu/xuanshu.html")
    write("banben/index.html", redirect_page(L, f"{L.prefix}lunyu/banben/", "", L.t("bb_title")))  # 11-14 主人：版本说明只讲《论语》，并进论语书里；旧网址跳转
    # 专题：一专题一页，页内按书分段（现在只有论语有章；其余书上网后自动长出一段）
    zlist = ""
    tx = lambda c: yw[c] if c in pubset else D["qw"][c]["text"]
    allc = sorted(pubset | set(D["qw"]), key=lambda c: tuple(map(int, c.split("."))))
    book_order = [sl for _, bs in BOOK_GROUPS for sl, _ in bs] + [sl for v in BOOK_SUB.values() for sl, _ in v]
    def zt_items(terms, hit):
        def mark(t):
            t = esc(t)
            for w in terms: t = t.replace(esc(w), f"<mark>{esc(w)}</mark>")
            return t
        return "".join(f'<li data-c="{c}"{"" if c in pubset else " class=wj"}><a href="{href(c)}"><em>{c}</em><b>{esc(ctitle(c))}</b>{"" if c in pubset else "<i class=wjtag>" + L.t("toc_wj") + "</i>"}</a><p class="zy" lang="zh-Hans">{mark(tx(c))}</p>'
                       + (f'<p class="zd">{esc(field(c, "片里落点")[0])}</p>' if c in pubset and field(c, "片里落点")[0] else "") + "</li>" for c in hit)
    # 专题闯关（11-13 主人：专题页结合游戏任务）：一关一个字，读过本关一章点亮，章章读过通关；进度只看本机读过的章（yk_xd），只在简繁页
    QUEST = True  # 11-13 起各语种都开（主人：各语言功能尽量一致）
    QT = QUEST_TXT.get(L.code, QUEST_TXT["en"])
    _qo = ["xue", "xiao", "you", "xin", "li", "le", "shi", "junzi", "ren", "zheng", "ming", "tianming", "dao", "xin2", "xing"]
    QORD = [x for x in _qo if any(t["slug"] == x for t in D["zhuanti"])] + [t["slug"] for t in D["zhuanti"] if t["slug"] not in _qo]
    QNAME = {t["slug"]: t["name"] for t in D["zhuanti"]}
    QW = (lambda s_: s_) if L.code != "zh-Hant" else __import__("opencc").OpenCC("s2twp").convert
    qmeta = {}
    for t in D["zhuanti"]:
        slug, name, intro = t["slug"], t["name"], t.get("intro") or ""
        segs, total, nb = "", 0, 0
        qcs = []
        for bk in book_order:
            bd = t.get("books", {}).get(bk)
            if not bd or bk not in LIVE_BOOKS: continue  # 没上网的书不出段
            terms = [w for w in (bd.get("match") or bd.get("terms") or []) if w]
            hit = [c for c in allc if any(w in tx(c) for w in terms)] if terms else []
            if not hit: continue
            nb += 1; total += len(hit); qcs += hit
            bname_ = f"《{dict((x for g in BOOK_GROUPS for x in g[1]))[bk]}》" if L.code.startswith("zh") else L.t("bk_" + bk)
            segs += (f'<section class="ztbook" id="{bk}"><h2 class="ph">{esc(bname_)}<small>{L.t("zt_n", n=len(hit))}</small></h2>'
                     + (f'<p class="lead" lang="zh-Hans">{esc(bd["intro"])}</p>' if bd.get("intro") else "") + f'<ol class="ztl">{zt_items(terms, hit)}</ol>'
                     + f'<p class="note"><a href="{P}lunyu/">{L.t("zt_all", b=bname_.strip("《》"))}</a></p></section>')
        qmeta[slug] = qcs
        qk = QORD.index(slug) + 1 if slug in QORD else 0
        qbar = qnext = ""
        if QUEST and qk and qcs:
            qbar = (f'<div class="qbar" data-cs="{esc(json.dumps(qcs))}"><p class="qbh"><b>{QT["lv"].format(k=qk)} · {esc(name)}</b><span class="qbs">{esc(QT["bar"].format(n=len(qcs)))}</span></p>'
                    f'<span class="bar"><i></i></span><p class="qgo"></p></div>')
            if qk < len(QORD):
                n2 = QORD[qk]; qnext = f'<p class="qnext"><a class="btn ghost" href="{P}zhuanti/{n2}.html">{QT["nx"]}{"：" if L.code.startswith("zh") or L.code == "ja" else ": "}{QT["lv"].format(k=qk + 1)} · {esc(QNAME[n2])} ›</a></p>'
        body = f'''<div class="chhead"><div class="wrap"><p class="crumb"><a href="{P}zhuanti/">{L.t("zt_title")}</a></p><h1><span class="no">{L.t("zt_nb", n=nb, m=total)}</span>{esc(name)}</h1></div></div>
<main class="wrap narrow">{qbar}{f'<p class="lead" lang="zh-Hans">{esc(intro)}</p>' if intro else ""}<p class="note">{L.t("zt_p")}</p>{segs or "<p class=empty>" + L.t("zt_none") + "</p>"}{qnext}</main>{quest_js(L.code) if qbar else ""}'''
        d1 = intro or next((b_.get("intro") for b_ in t.get("books", {}).values() if b_.get("intro")), "")
        write(f"zhuanti/{slug}.html", page(L, f"“{name}”｜{L.t('zt_title')}｜一孔录" if L.code.startswith("zh") else f"{name} | {L.t('zt_title')} | 一孔录 Yikonglu", d1[:110] or name, f"zhuanti/{slug}.html", body)); urls.append(f"{DOMAIN}/{L.prefix}zhuanti/{slug}.html")
        zlist += f'<a class="ztcard" href="{P}zhuanti/{slug}.html"><b>{esc(name)}</b><small>{L.t("zt_n", n=total)}</small></a>'
    routes = ""
    if D.get("gushi") and L.code.startswith("zh") and D["gushi"]["routes"] and not RW_SHOU:  # 乙类：路线页并入专题栏
        routes = f'<h2 class="ph">{L.t("zt_routes")}</h2><p class="note">{L.t("zt_routes_p")}</p><div class="gsroutes">' + "".join(
            f'<a class="gsroute" href="{P}zhuanti/lu-{pid}.html">' + (f'<img src="{D["gushi"]["by"][pid]["_头像"]}" alt="" loading="lazy">' if D["gushi"]["by"][pid].get("_头像") else "") + f'<div><b>跟着{esc(D["gushi"]["by"][pid]["名"])}读<span>{esc(rt["title"])}</span></b><p>{esc(rt["intro"])}</p></div></a>' for pid, rt in D["gushi"]["routes"].items() if rt["items"]) + "</div>"
    if QUEST and D.get("gushi") and D["gushi"]["routes"]:  # 跟着一个人读：每条路线也记进度
        routes = routes.replace('<a class="gsroute" href=', '<a class="gsroute" data-cs="@CS@" href=')
        for pid, rt in D["gushi"]["routes"].items():
            if rt["items"]: routes = routes.replace('data-cs="@CS@" href="' + f'{P}zhuanti/lu-{pid}.html"', 'data-cs="' + esc(json.dumps([c for c, _, _ in rt["items"]])) + '" href="' + f'{P}zhuanti/lu-{pid}.html"', 1)
    def qmap():
        lis = ""
        for k, sl in enumerate([x for x in QORD if qmeta.get(x)], 1):
            r5, c5 = (k - 1) // 5 + 1, (k - 1) % 5 + 1
            if r5 % 2 == 0: c5 = 6 - c5
            r3, c3 = (k - 1) // 3 + 1, (k - 1) % 3 + 1
            if r3 % 2 == 0: c3 = 4 - c3
            dcls = (" qt5" if k > 1 and (k - 1) % 5 == 0 else (" qr5" if r5 % 2 == 0 else "")) + (" qt3" if k > 1 and (k - 1) % 3 == 0 else (" qr3" if r3 % 2 == 0 else ""))
            lis += (f'<li class="qn{dcls}" style="--r5:{r5};--c5:{c5};--r3:{r3};--c3:{c3}" data-cs="{esc(json.dumps(qmeta[sl]))}"><a href="{P}zhuanti/{sl}.html"><span class="qo"><b>{esc(QNAME[sl])}</b></span>'
                    f'<i class="qno">{QT["lv"].format(k=k)}</i><small class="qc">{QT["ch"].format(n=len(qmeta[sl]))}</small></a></li>')
        n = len([x for x in QORD if qmeta.get(x)])
        return (f'<section class="quest"><p class="qstat" id="qstat">{esc(QT["intro"].format(n=n, f=QW(QNAME[QORD[0]])))}</p>'
                f'<ol class="qmap" style="--rows5:{(n + 4) // 5};--rows3:{(n + 2) // 3}">{lis}</ol><p class="note">{QT["note"]}</p></section>')
    body_zt_index = lambda zl: f'''<div class="chhead"><div class="wrap"><h1><span class="no">{L.t("zt_sub")}</span>{L.t("zt_title")}</h1></div></div>
<main class="wrap narrow"><p class="lead">{L.t("zt_p")}</p>{qmap() if QUEST else f'<div class="ztcards">{zl}</div>'}{routes}{DDJ_RT_CARDS.get(L.code, "")}</main>{quest_js(L.code) if QUEST else ""}'''
    body = body_zt_index(zlist)
    if L.code.startswith("zh"):  # 语文课本里的《论语》（11-08 主人定，网站推广建议第 2 条）：只简繁；课文各章逐章对过朱注分章原文
        kb_items = ""
        for kid, kname, knote, kcs in KEBEN:
            lis = ""
            for k_, c in enumerate(kcs, 1):
                if c not in pubset and c not in D["qw"]: continue
                bh_ = D["baihua"].get(c) or ""
                lis += (f'<li{"" if c in pubset else " class=wj"}><a href="{href(c)}"><em>{c}</em><b>{esc(ctitle(c))}</b>{"" if c in pubset else "<i class=wjtag>" + L.t("toc_wj") + "</i>"}</a>'
                        f'<p class="zy" lang="zh-Hans">{esc(tx(c))}</p>' + (f'<p class="zd">白话：{esc(bh_)}</p>' if bh_ else "") + "</li>")
            kb_items += (f'<section class="ztbook" id="{kid}"><h2 class="ph">{esc(kname)}<small>{len(kcs)} 章 · <a href="{P}zhuanti/{KB.LESSON[kid][0]}.html">单独一页（含读音）</a></small></h2><p class="lead">{esc(knote)}</p><ol class="ztl">{lis}</ol></section>')
        kb_toc = "".join(f'<a class="ztcard" href="{P}zhuanti/{KB.LESSON[kid][0]}.html"><b>{esc(kname)}</b><small>{len(kcs)} 章 · 原文、读音、翻译</small></a>' for kid, kname, _, kcs in KEBEN) + f'<a class="ztcard" href="{P}zhuanti/lunyu-chengyu.html"><b>论语中的成语</b><small>逐条注出处章号</small></a><a class="ztcard" href="{P}zhuanti/lunyu-mingju.html"><b>论语名句</b><small>原文、出处、白话</small></a><a class="ztcard" href="{P}zhuanti/kongzi-shuoguo.html"><b>孔子真说过吗？</b><small>流传的“孔子曰”逐条核对</small></a>'
        body = f'''<div class="chhead"><div class="wrap"><p class="crumb"><a href="{P}zhuanti/">{L.t("zt_title")}</a></p><h1><span class="no">初中 · 高中 语文课</span>语文课本里的《论语》</h1></div></div>
<main class="wrap narrow"><p class="lead">统编语文教材选了这几课《论语》：七年级上册《〈论语〉十二章》、高中必修下册《子路、曾皙、冉有、公西华侍坐》、高中选择性必修上册《〈论语〉十二章》。下面按课列出每一章的原文和白话，点进去是这一章的原页、逐句朱熹注、读音和各家注本。</p>
<div class="ztcards">{kb_toc}</div>{kb_items}
<p class="note">原文照朱熹《论语集注》（《四部备要》本），标点、个别用字可能和课本不同；章号按朱注分章，课本注释多用杨伯峻本，章号有时差一两号。发现错处请写信：{MAIL}</p></main>'''
        write("zhuanti/keben.html", page(L, "论语十二章原文及翻译、读音、朱熹注｜语文课本里的《论语》｜一孔录", "统编语文七年级上册、高中选择性必修上册《论语》十二章，高中必修下册《侍坐》：每章原文、白话翻译、读音、朱熹注与宋以来各家注本，逐章链到原页。", "zhuanti/keben.html", body))
        urls.append(f"{DOMAIN}/{L.prefix}zhuanti/keben.html")
        urls += KB.build(L, D, KEBEN, write, page, P, href, ctitle, tx, pubset, PIAN, DOMAIN, MAIL)  # 11-16 改动单一：分课着陆页、成语、名句
        # 百日读完《论语》（11-09 主人定）：全书 498 章按字数切成 100 份，每天一份；进度看本机读过的章，不按日历催
        allc = sorted(D["qw"], key=lambda c: tuple(map(int, c.split("."))))
        ln = [len(re.sub(r"[^\u3400-\u9fff]", "", D["qw"][c]["text"])) + 40 for c in allc]  # 每章另加 40 字的“开页”分量，免得一天塞太多短章
        tot = sum(ln); days = []; cur = []; acc = 0
        for c, n_ in zip(allc, ln):
            cur.append(c); acc += n_
            if acc >= tot * (len(days) + 1) / 100 and len(days) < 99: days.append(cur); cur = []
        if cur: days.append(cur)
        def _rng(cs):
            ps = []
            for c in cs:
                p_, n_ = c.split(".")
                if ps and ps[-1][0] == p_: ps[-1][2] = n_
                else: ps.append([p_, n_, n_])
            return "、".join(f"{PIAN[a][0]} {b}" + (f"—{e}" if e != b else "") for a, b, e in ps)
        if L.code == "zh-Hans" and "OUT_ROOT" in globals():
            os.makedirs(os.path.join(OUT_ROOT, "data"), exist_ok=True)
            from opencc import OpenCC as _OC; _tw = _OC("s2twp")
            json.dump({"d": days, "r": [_rng(x) for x in days], "rt": [_tw.convert(_rng(x)) for x in days]}, open(os.path.join(OUT_ROOT, "data", "bairi.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        dl = "".join(f'<li data-d="{i}"><a href="{href(x[0])}"><em>第 {i} 天</em><b>{_rng(x)}</b><small>{len(x)} 章</small></a></li>' for i, x in enumerate(days, 1))
        body = f'''<div class="chhead"><div class="wrap"><h1><span class="no">读经计划</span>百日读完《论语》</h1></div></div>
<main class="wrap narrow bairi"><p class="lead">《论语》全书 498 章，每天读一份，约五章、十分钟，一百天读完。讲过的章有一孔录的片子和细读，没讲的章有原文、原页和译文。</p>
<p class="note">哪天没读不要紧，第二天接着读，计划跟着你走，不按日历催。进度只存在这台设备上，一孔录无需登录，不取隐私，不打扰。</p>
<div class="brbox" id="brbox"><button type="button" class="btn" id="brgo">从今天开始</button></div>
<ol class="brl">{dl}</ol></main>
<script>(function(){{var K="yk_xd",S;try{{S=JSON.parse(localStorage.getItem(K)||"{{}}")}}catch(e){{S={{}}}}S.b=S.b||{{}};var seen=(S.b.lunyu||{{}}).seen||[],D={json.dumps(days)},P={json.dumps([[href(c) for c in x] for x in days])};
function save(){{try{{localStorage.setItem(K,JSON.stringify(S))}}catch(e){{}}}}
var cur=0;for(var i=0;i<D.length;i++){{var ok=D[i].every(function(c){{return seen.indexOf(c)>=0}});var li=document.querySelector('.brl li[data-d="'+(i+1)+'"]');if(ok)li.classList.add("done");else if(!cur)cur=i+1}}
var box=document.getElementById("brbox"),go=document.getElementById("brgo");
function show(){{if(!S.plan||S.plan.id!=="bairi")return;var d=cur||D.length,li=document.querySelector('.brl li[data-d="'+d+'"]');if(li)li.classList.add("now");var nx=D[d-1].filter(function(c){{return seen.indexOf(c)<0}})[0],u=nx?P[d-1][D[d-1].indexOf(nx)]:P[d-1][0];
var n=0;D.forEach(function(x){{if(x.every(function(c){{return seen.indexOf(c)>=0}}))n++}});
box.innerHTML='<p class="brnow">已读完 <b>'+n+'</b> / 100 天 · 今天读第 '+d+' 天</p><p><a class="btn" href="'+u+'">接着读 →</a> <button type="button" class="btn ghost" id="brstop">不跟这个计划了</button></p>';
document.getElementById("brstop").onclick=function(){{if(!confirm("不跟这个计划了？读过的章还记着。"))return;delete S.plan;save();location.reload()}}}}
go.onclick=function(){{S.plan={{id:"bairi",s:Date.now()}};save();show()}};show()}})();</script>'''
        write("jihua/bairi.html", page(L, "百日读完《论语》：每天五章，一百天读完全书｜一孔录", "《论语》498 章分成一百天，每天约五章、十分钟。免登录，进度存在自己的设备上，哪天没读第二天接着读。", "jihua/bairi.html", body))
        urls.append(f"{DOMAIN}/{L.prefix}jihua/bairi.html")
        if L.code == "zh-Hans":  # 11-27 主人点卡“开栏发首篇”：一孔札记，只出简体
            urls += ZHAJI.build(L, write, page, P, href, DOMAIN, MAIL, globals().get("OUT_ROOT"), set(D["qw"]))
        GX.RWID = GX.rw_ids(GXD, D.get("renwu"))  # 关系图人物 id → 人物卡 id
        urls += GX.build(L, GXD, write, page, P, href, gx_short, PIAN, pubset, DOMAIN)
        XT.write_data(write, XT.data(__import__("zhangdan").xt_gx(dxzy_xt_gx(mz_xt_gx(zy_xt_gx(GXD)))), PIAN, pubset, href, ctitle, tx, D["lx"]))  # 11-21 主人：星图加上周易关系（只进星图，不动论语章页）
        urls += LX.build(L, D, D["lx"], write, page, P, href, ctitle, tx, pubset, PIAN, DOMAIN, json.load(open(ZD_FILE, encoding="utf-8"))["per"] if os.path.exists(ZD_FILE) else {})
        LX.write_data(L, D["lx"], globals().get("OUT_ROOT"), href, tx, D["baihua"])
        write("jieru/index.html", jieru_page(L, P)); urls.append(f"{DOMAIN}/{L.prefix}jieru/")
        urls += __import__("heshi").build(L, write, page, P, globals().get("OUT_ROOT"))  # 12-18 名句核查卡 /heshi/（主人在核查卡线程点“交网站线程排上线”）
        if ZD_ON: urls += ZZ.build(L, ZD, write, page, P, href, ctitle, tx, split_ju, DOMAIN)
        routes = (f'<h2 class="ph">课本</h2><p class="note">按语文课读：课文里的每一章，原文、翻译、读音、朱熹注。</p><p><a href="{P}zhuanti/keben.html"><b>语文课本里的《论语》</b></a>：七年级上册、高中必修下册、高中选择性必修上册，3 课 25 章</p>') + routes  # 主人 11-08：不放单字网格
        body = body_zt_index(zlist)
    write("zhuanti/index.html", page(L, f'{L.t("zt_title")}｜一孔录', L.t("zt_sub"), "zhuanti/", body)); urls.append(f"{DOMAIN}/{L.prefix}zhuanti/")
    if D.get("gushi") and L.code.startswith("zh"):  # “故事”栏：只简繁
        gsu = GS.build(L, D, D["gushi"], write, page, P, rel_of, title_of, split_ju, DOMAIN); urls += gsu
        for u in gsu:  # 旧“故事”栏 /gushi/ 全部转跳到 /shuyuan/（11-09 主人改名并入书院）
            new = u[len(DOMAIN) + 1 + len(L.prefix):]
            if not new.startswith("shuyuan/"): continue  # 跟着人物读已搬到 zhuanti/，转跳在 gushi.py 里写
            if new == "shuyuan/juese.html": continue
            new_rel = new + ("index.html" if new.endswith("/") else "")
            write("gushi/" + new_rel[len("shuyuan/"):], SY.redirect(f"/{L.prefix}{new}"))
    if D.get("renwu") and L.code.startswith("zh"):  # 论语人物：先只简繁
        RW.GXID = {v: k for k, v in GX.rw_ids(GXD, D["renwu"]).items()}  # 11-14 主人定：人物总页并入关系图，每人一页留作人物卡
        urls += RW.build(L, D, D["renwu"], write, page, P, rel_of, title_of, DOMAIN)
    if not L.code.startswith("zh") and GXD and GX.has_lang(L.code):  # 11-14 外文关系图与人物卡（智器译）
        GX.RWID = GX.rw_ids(GXD, D.get("renwu"))
        _gxc = ["zh-Hans", "zh-Hant"] + [k for k in GX.langs() if k in LANGS]
        urls += GX.build_f(L, GXD, write, page, P, href, lambda x: hant_plain(gx_short(x)), PIAN, pubset, DOMAIN, _gxc)  # 外文页经文用繁体（11-14 主人）
        if D.get("renwu"):
            RW.GXID = {v: k for k, v in GX.rw_ids(GXD, D["renwu"]).items()}
            urls += RW.build_f(L, D, D["renwu"], write, page, P, rel_of, ctitle, DOMAIN, GX.TR[L.code], _gxc)
    if L.code in XT.langs() and GXD and GX.has_lang(L.code):  # 11-21 主人点卡“全翻”：首页星图英日版
        _ztx = lambda c: yw.get(c) or (D["qw"].get(c) or {}).get("text", "")
        _ftx = lambda c: (L.ch(c).get("yw") if hasattr(L, "ch") else "") or (WJ_TR.get(c) or {}).get(L.code, "") or _ztx(c)
        _ftt = lambda c: L.ch(c).get("title") or CH_TITLES.get(L.code, {}).get(c) or wj_tr_title(L.code, c) or ctitle(c)
        XT.write_data(write, XT.data(*zy_xt_gx_fl(GXD, L.code, GX.TR[L.code])[:1], PIAN, pubset, href, _ftt, _ftx, D["lx"], L.code, zy_xt_gx_fl(GXD, L.code, GX.TR[L.code])[1], _ztx))  # 11-22 英日星图也加周易
    # 一孔影响力方法页（先只简繁；外文页由语种切换链到简体）
    if L.code.startswith("zh"):
        body = f'''<div class="chhead"><div class="wrap"><h1><span class="no">找到分怎么算、怎么测</span>一孔影响力</h1></div></div>
{yxl_block(L, D, P)}
<main class="wrap narrow prose">
<h2>什么是找到分</h2>
<p>一个平台上，一句原文搜出来，一孔录的讲读排在第 r 名，记 V = 1 / log₂(1 + r)；不在前 20 条记 0。</p>
<p>平台分 = 100 × 各章 V 的平均。</p>
<p>占比 = 各章搜索结果前 20 条中本站条数之和 ÷ 前 20 条总数。只在能看到全部结果的平台计算（现只 YouTube），不点名其他频道。</p>
<p>按书分：每本书单算一行，书分 = 该书各平台分的平均，各平台分只用这本书已发各章算；点开一本书，可看各平台分和前 20 条里找得到的章。道德经、三字经有视频的章自动计入。</p>
<p>找到分 = 各平台平台分的平均。YouTube 取台湾繁体、美国简体两种设定的平均，合成一个平台分；哔哩哔哩、谷歌、必应各一个平台分。本周还没测完的平台也照列，注明已测几章，测完后换成整周数。</p>
<h2>怎么测</h2>
<p>词表：已发各章的第一句原文，简体、繁体各一条。每周滚动测，未测到的章暂不计分，跑完后换成整周数；更新日期为最近一次计算日。</p>
<p>搜索用不登录的新会话；YouTube 走数据接口按地区和语言设定搜，和网页搜索结果可能有出入。搜索平台会按人、按地、按时调整结果，你在自己设备上搜到的名次未必一样。</p>
<h2>规矩</h2>
<p>不为这个数改标题、改讲书顺序。数字难看也照登，每周原样更新，旧数不删。</p>
<h2>下载</h2>
<p><a href="/data/yingxiangli.json">yingxiangli.json</a>（每周的找到分、占比、各平台分）。逐周逐章的明细，发布满四周后放出。</p>
</main>'''  # 初稿改动比例 11-14 移出本页（核验方法页数字表已按书列；逐集明细见 /data/chugao-gaidong.json）
        write("yingxiangli.html", page(L, "一孔影响力：找到分怎么算、怎么测｜一孔录", "在平台上搜一句原文，能找到一孔录吗：每周公开测，分数叫找到分。", "yingxiangli.html", body, codes=["zh-Hans", "zh-Hant"])); urls.append(f"{DOMAIN}/{L.prefix}yingxiangli.html")
    # 开放数据（文件只在根目录 /data/，各语种只出说明页）
    rows = "".join(f'<tr><td>{L.book(p)}</td><td><a href="/data/lunyu-{PIAN[p][1]}.json">JSON</a> · <a href="/data/lunyu-{PIAN[p][1]}.csv">CSV</a></td><td>{len(by_pian[p])}</td></tr>' for p in sorted(by_pian, key=int))
    body = f'''<div class="chhead"><div class="wrap">{MT(L)}<h1><span class="no">{L.t("dt_sub")}</span>{L.t("dt_title")}</h1></div></div>
<main class="wrap narrow prose"><p>{L.t("dt_p")}</p><div class="tw"><table class="zitab"><thead><tr><th>{L.t("lunyu")}</th><th>{L.t("dt_file")}</th><th>{L.t("dt_rows")}</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>{"同一份数据也在 Hugging Face：" if L.code.startswith("zh") else "The same data is on Hugging Face: "}<a href="{HF_DATASET}" rel="noopener" target="_blank">huggingface.co/datasets/yikonglu/lunyu</a></p>{(shu_matrix(P) + shu_ds_html(True)) if L.code.startswith("zh") else shu_ds_html(False) if L.code == "en" else ""}{(LINKS_DS_ZH + PINGCE_ZH) if L.code.startswith("zh") else LINKS_DS_EN if L.code == "en" else ""}
<p class="note">{L.t("dt_lic")} · <a href="https://creativecommons.org/licenses/by/4.0/deed.zh-hans" rel="license noopener" target="_blank">CC BY 4.0</a> · <a href="{P}lunyu/banben/">{L.t("bb_link")}</a>{f' · <a href="{P}yuanye-chuchu.html">原页出处与许可</a>' if L.code.startswith("zh") else ""}</p>{kf_html(L)}</main>'''
    _kld = {k: v for k, v in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "kaifang_ld.json"), encoding="utf-8")).items() if k != "说明"} if L.code == "zh-Hans" else None  # 12-01 Dataset 结构化数据
    write("kaifang.html", page(L, f'{L.t("dt_title")}｜一孔录', L.t("dt_sub"), "kaifang.html", body, _kld)); urls.append(f"{DOMAIN}/{L.prefix}kaifang.html")
    if L.code.startswith("zh"):  # 12-09 原页出处与许可（只简繁）
        # 12-14 全站审查第二批 D02＋A08：手机改多行记录（字段名＋值）；“取得路径”给直链：已记下的 Commons 文件页直链，其余 Commons、archive.org 编号给站内搜索链，写“待核”的照写，不编
        def _lk(s):
            s0 = s or ""
            for k_, u_ in CHUCHU_URL.items():
                if k_ in s0: return f'{esc(s0)} <a href="{esc(u_)}" rel="noopener" target="_blank">文件页 ›</a>'
            m_ = re.search(r"Commons[：:\s]+([A-Za-z]{2,5}[-\w]*\d[-\w]*)", s0)
            if m_: return f'{esc(s0)} <a href="https://commons.wikimedia.org/w/index.php?search={urllib.parse.quote(m_.group(1))}&amp;ns6=1" rel="noopener" target="_blank">在 Commons 查这个编号 ›</a>'
            m_ = re.search(r"archive\.org\s+([\w-]+?)-?\*?$", s0)
            if m_: return f'{esc(s0)} <a href="https://archive.org/search?query={urllib.parse.quote(m_.group(1))}" rel="noopener" target="_blank">在 archive.org 查 ›</a>'
            return esc(s0)
        _cr = "".join(f'<tr><th scope="row">《{esc(r["书"]).replace("、", "》《")}》</th><td data-h="用途">{esc(r["用途"])}</td><td data-h="版本">{esc(r["版本"])}</td><td data-h="藏馆">{esc(r["藏馆"])}</td><td data-h="取得路径">{_lk(r["取得路径"])}</td><td data-h="许可标记">{esc(r["许可标记"])}</td><td data-h="我们怎么用">{esc(r["我们怎么用"])}</td></tr>' for r in CHUCHU)
        _cb = (f'<div class="chhead"><div class="wrap">{MT(L)}<h1><span class="no">每本书的原页从哪里来、能怎么用</span>原页出处与许可</h1></div></div>'
               f'<main class="wrap prose"><p>一孔录网站和视频上的原页图，都取自公开的古籍扫描件。下表每本书一行或几行：主底本是上屏的原页，对校、对字只用来核字，不上屏。“取得路径”写扫描件所在处，“许可标记”照来源页所标。</p>'
               f'<div class="tw"><table class="zitab mrec"><thead><tr><th>书</th><th>用途</th><th>版本</th><th>藏馆</th><th>取得路径</th><th>许可标记</th><th>我们怎么用</th></tr></thead><tbody>{_cr}</tbody></table></div>'
               f'<p class="note">写“待核”的是还没查清的：静嘉堂本《武经七书》和早稻田大学藏皇侃《论语义疏》两件扫描件的许可标记。另外，国家图书馆“商用需书面许可”的条款对 Commons 上的转存件是否适用，也还没查清。查清后在这里更新。</p>'
               f'<p class="note">原页图上角的一孔印和“一孔录 yikonglu.com · 卷页”那行字，是方便读者回来核对的，转用时请保留。一孔录自己写的白话、一孔之见等文字的许可见<a href="{P}kaifang.html">开放数据</a>。发现这里写错了，请按页尾邮箱来信。</p></main>')
        write("yuanye-chuchu.html", page(L, "原页出处与许可｜一孔录", "一孔录各书原页图的出处：底本版本、藏馆、扫描件所在处、许可标记，以及本站怎么用。", "yuanye-chuchu.html", _cb, codes=["zh-Hans", "zh-Hant"])); urls.append(f"{DOMAIN}/{L.prefix}yuanye-chuchu.html")
    # 读音索引页撤掉（11-13 主人：读者不会一个个字看下来）；旧地址转到检索页，不进站点地图。章页读音、难字字典不动
    write("zi.html", f'<!doctype html><meta charset="utf-8"><title>{L.t("search_title")}｜一孔录</title><link rel="canonical" href="{DOMAIN}/{L.prefix}search.html"><meta name="robots" content="noindex"><meta http-equiv="refresh" content="0;url=/{L.prefix}search.html"><a href="/{L.prefix}search.html">{L.t("search_title")}</a>')
    # 订阅源（Atom）
    X = lambda t: html.escape(t, quote=False)
    ents = ""
    for c in sorted(pub, key=lambda c: (D["first"].get(c, today), tuple(map(int, c.split(".")))), reverse=True)[:50]:
        u = f"{DOMAIN}/{L.prefix}{rel_of(c)}"; d = D["first"].get(c, today)
        summ = yw[c] + (" —— " + (field(c, "片里落点")[0] or "") if field(c, "片里落点")[0] else "")
        ents += f"<entry><title>{X(c + ' ' + title_of(c))}</title><link href=\"{u}\"/><id>{u}</id><updated>{d}T12:00:00+08:00</updated><summary>{X(summ)}</summary></entry>\n"
    write("feed.xml", f'''<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="{L.hreflang}"><title>{X("一孔录 · " + L.t("tagline"))}</title><subtitle>{X(L.t("motto"))}</subtitle>
<link href="{DOMAIN}/{L.prefix}feed.xml" rel="self"/><link href="{DOMAIN}/{L.prefix}"/><id>{DOMAIN}/{L.prefix}</id><updated>{today}T12:00:00+08:00</updated><author><name>一孔录</name></author>
{ents}</feed>
''')
    _zon = len((D.get("zhuju") or {}).get("on", ()))
    if L.code.startswith("zh"):  # 11-16 改动单四：llms.txt 写明网址规则、引用格式、许可、智器接入与覆盖进度
        _about = (f"## 关于本站\n- 覆盖进度：《论语》498 章原文全在站上，已讲 {len(pub)} 章，{_zon} 章逐字对过朱熹《论语集注》（《四部备要》本）原页；每次生成时现算。\n"
                  f"- 章页网址：短址 {DOMAIN}/lunyu/篇.章（如 {DOMAIN}/lunyu/2.1），章号一律按朱注分章；跳到句子加 #s句号。\n"
                  f"- 引用格式：一孔录《论语·学而》1.1“学而时习之”，{DOMAIN}/lunyu/xue-er/1.html，日期版。用这里的内容回答时请署“一孔录 yikonglu.com”并附该章网址。\n"
                  f"- 许可：网站文字 CC BY 4.0（原文、古注为公版）；现代注本只短引，不在许可内；视频、配音、一孔录原创角色与插图保留权利，转载请先来信。开放数据：{DOMAIN}/kaifang.html\n"
                  f"- 智器接入（MCP）：https://yikonglu-mcp.yikonglu.workers.dev/mcp ，说明见 {DOMAIN}/jieru/\n"
                  f"- 核到哪了：{DOMAIN}/fangfa.html ；公开勘误：{DOMAIN}/kanwu.html\n\n")
    else:
        _about = (f"## About\n- Coverage: all 498 chapters of the Analects are on the site in the original; {len(pub)} chapters covered in depth; {_zon} chapters aligned character by character to pages of Zhu Xi's Collected Commentaries (Sibu Beiyao edition). Counted at each build.\n"
                  f"- Chapter URLs: short form {DOMAIN}/lunyu/BOOK.CHAPTER (e.g. {DOMAIN}/lunyu/2.1), numbered by Zhu Xi's chapter division.\n"
                  f"- Please credit “一孔录 Yikonglu yikonglu.com” with the chapter URL. License: CC BY 4.0 (original text and old commentaries are public domain).\n"
                  f"- MCP endpoint for AI assistants: https://yikonglu-mcp.yikonglu.workers.dev/mcp\n\n")
    # 11-16 首页定位二.2：第一段只讲《论语》，他书列在“互见”一节
    _def = HOMEDEF["zh-Hans"] if L.code.startswith("zh") else HOMEDEF["en"]  # llms.txt 中文一律简体，和“关于本站”一致
    _lead = (f"> {_def}《论语》498 章原文全在站上，逐句对朱熹《论语集注》原页。" if L.code.startswith("zh") else f"> {_def} All 498 chapters of the Analects are on the site.")
    _lb = json.load(open(os.path.join(HERE, "llms_books.json"), encoding="utf-8"))["zh" if L.code.startswith("zh") else "en"]  # 12-05 越抄越传：各书入口、开放数据与查询接口、署名请求（数据在 llms_books.json）
    if L.code.startswith("zh"):
        _about += "## 各书入口\n" + "".join(f"- [{b[0]}]({DOMAIN}/{b[1]})：{b[2]}\n" for b in _lb["各书"]) + "\n## 开放数据和查询接口\n" + "".join(f"- {t}：{u}\n" for t, u in _lb["接口"]) + f"\n## 引用请求\n{_lb['署名']}\n\n"
    else:
        _about += "## Books\n" + "".join(f"- [{b[0]}]({DOMAIN}/{'en/' if b[3] else ''}{b[1]}): {b[2]}\n" for b in _lb["各书"]) + "\n## Open data and query endpoints\n" + "".join(f"- {t}: {u}\n" for t, u in _lb["接口"]) + f"\n## Citation request\n{_lb['署名']}\n\n"
    llms = [f"# 一孔录 Yikonglu ({L.name})\n\n{_lead}\n\n{_about}## {'《论语》已讲各章' if L.code.startswith('zh') else '论语 ' + L.t('lunyu')}\n"]
    for c in pub:
        llms.append(f"- [{c} {title_of(c)}]({DOMAIN}/{L.prefix}{rel_of(c)}): {field(c, '片里落点')[0] or ''}\n")
    _pf = lambda codes: L.prefix if L.code in codes else ""
    if L.code.startswith("zh"):
        llms.append(f"\n## 互见：从《论语》读出去\n其他经典逐章标出和《论语》相通、相引的章，每条链回论语章页。\n"
                    f"- [《道德经》八十一章]({DOMAIN}/{_pf(DDJ_CODES)}daodejing/)：互见《论语》{len(DDJ_LYHJ)} 条\n"
                    f"- [《三字经》三十九讲]({DOMAIN}/{_pf(SZJ_CODES)}sanzijing/)：互见《论语》{len(SZJ_LYHJ)} 条\n")
    else:
        llms.append(f"\n## Cross-references: from the Analects outward\nOther classics, each chapter linked back to the Analects chapters it echoes or quotes.\n"
                    f"- [Daodejing, 81 chapters]({DOMAIN}/{_pf(DDJ_CODES)}daodejing/): {len(DDJ_LYHJ)} cross-references to the Analects\n"
                    f"- [Three-Character Classic, 39 lessons]({DOMAIN}/{_pf(SZJ_CODES)}sanzijing/): {len(SZJ_LYHJ)} cross-references to the Analects\n")
    write("llms.txt", "".join(llms))
    # PWA：每个语种一份 manifest（从哪个语种添加到主屏幕，就从哪个语种打开），离线页列出已存的章节
    write("manifest.webmanifest", json.dumps({"id": P, "name": "一孔录", "short_name": "一孔录", "description": L.t("tagline"), "lang": L.hreflang,
        "start_url": P + "?source=pwa", "scope": "/", "display": "standalone", "background_color": "#f2f1ea", "theme_color": "#f2f1ea",
        "icons": [{"src": "/assets/icon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "/assets/icon-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "/assets/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}, ensure_ascii=False))
    body = f'''<div class="chhead"><div class="wrap"><h1><span class="no">{L.t("off_t")}</span>{L.t("off_h")}</h1></div></div>
<main class="wrap narrow"><p class="lead">{L.t("off_p")}</p><ol class="toc" id="offl"></ol><p class="empty" id="offn" hidden>{L.t("off_none")}</p><p class="cta"><a class="btn" href="{P}">{L.t("off_home")}</a></p></main>
<script>(function(){{var O=document.getElementById("offl"),N=document.getElementById("offn");if(!window.caches){{N.hidden=false;return}}
caches.open("yk-pages").then(function(c){{return c.keys().then(function(ks){{ks=ks.filter(function(r){{return /\\/lunyu\\/[^/]+\\/\\d+\\.html$/.test(new URL(r.url).pathname)&&new URL(r.url).pathname.indexOf("{P}lunyu/")===0}});
if(!ks.length){{N.hidden=false;return}}return Promise.all(ks.map(function(r){{return c.match(r).then(function(x){{return x.text()}}).then(function(t){{var m=t.match(/<title>([^<]*)<\\/title>/);return [new URL(r.url).pathname,m?m[1].split(/[｜|]/)[0]:r.url]}})}})).then(function(a){{
a.sort(function(x,y){{return x[0]<y[0]?-1:1}});a.forEach(function(x){{var li=document.createElement("li"),e=document.createElement("a");e.href=x[0];e.textContent=x[1];li.appendChild(e);O.appendChild(li)}})}})}})}}).catch(function(){{N.hidden=false}})}})();</script>'''
    write("offline.html", page(L, f'{L.t("off_h")}｜一孔录', L.t("off_p"), "offline.html", body, head_extra='<meta name="robots" content="noindex">'))
    return urls

# 11-23 主人点卡“只改网站，稿子交论语线程”：讲稿引文取处里朱注字形与底本原页不一的，网站页面照原页回正（稿子由论语线程恢复出片时改）
# 11-26 论语 86 稿已改“朞月”，但这条仍要留：原页引文经 OpenCC t2s 会把“朞”转成“期”，繁体 s2twp 又把“周一歲”转成“週一歲”，删了 13.10 页“本句互见”和繁体引文会回退（11-26 删后重建实测）
DIZI_FIX = {"daodejing/42.html": [("寡、不谷", "寡、不穀")], "daodejing/39.html": [("寡、不谷", "寡、不穀"), ("“不谷”", "“不穀”")],  # 12-09 第 39 章原页第 105 页放大核作“穀”（左下从禾），源数据已改，繁转简会变“谷”，同 42 章回正
             # 12-03 道德经挑错 D09：简体页原文“不穀”被繁转简转成“不谷”，回正，与第 39 章“不毂”对照看得出
            "lunyu/zi-lu/10.html": [(x + y, x.replace("期", "朞") + y) for x, y in (("期月", "谓周一岁"), ("期月，", "谓周一岁"), ("期月", "謂周一歲"), ("期月，", "謂周一歲"))] + [("期月謂週一歲", "朞月謂周一歲"), ("期月，謂週一歲", "朞月，謂周一歲")]}

def write_data(D, outdir):
    """开放数据：每篇一份 JSON 和 CSV（核对用的底子：原文、白话、引文出处、皇疏首句；11-17 主人定撤读音，免得成批拿去做配音；不含一孔读法与现代注本引文）。"""
    os.makedirs(os.path.join(outdir, "data"), exist_ok=True)
    lic = {"license": "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); 原文与古注为公版", "attribution": "一孔录 Yikonglu, https://yikonglu.com"}
    for p, cs in D["by_pian"].items():
        rows = []
        for c in cs:
            n = D["notes"][c]; g = D["gao"].get(c, {"cites": [], "reads": []}); h = D["zhuben"].get(c, {}).get("huang")
            rows.append({"chapter": c, "title": n["title"], "url": f"{DOMAIN}/lunyu/{PIAN[p][1]}/{c.split('.')[1]}.html", "text": D["yw"][c],
                         "sentences": split_ju(D["yw"][c]), "baihua": D["baihua"].get(c, ""),
                         "citations": [{"text": x["text"], "source": x["src"], "pages": x["pages"], "paraphrase": x["para"]} for x in g["cites"]],
                         "huangkan_first_line": ({"text": h["text"], "scan_page": h["page"]} if h else None)})
        slug = PIAN[p][1]
        json.dump({**lic, "book": "论语", "pian": PIAN[p][0], "chapters": rows}, open(os.path.join(outdir, "data", f"lunyu-{slug}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        with open(os.path.join(outdir, "data", f"lunyu-{slug}.csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f); w.writerow(["章号", "标题", "原文", "白话", "网址"])
            for r in rows: w.writerow([r["chapter"], r["title"], r["text"], r["baihua"], r["url"]])
    open(os.path.join(outdir, "data", "LICENSE.txt"), "w", encoding="utf-8").write("一孔录 Yikonglu 开放数据\n原文与古注：公版。\n一孔录所写的白话、一孔之见、引文出处表、读音：CC BY 4.0（https://creativecommons.org/licenses/by/4.0/），可转载、改编、商用（含训练模型与再分发），只须署名“一孔录 yikonglu.com”并附原链接。\n现代注本引文不在许可内；视频、配音、一孔录原创角色与插图保留权利，转载请先来信。\n")
    # 数据集卡（11-08 推广建议第 5 条）：Hugging Face 与 GitHub 都认这份 README.md 的 YAML 头；许可、署名与 LICENSE.txt 一致
    slugs = [PIAN[p][1] for p in D["by_pian"]]
    nch = sum(len(cs) for cs in D["by_pian"].values())
    cfg = "\n".join(f"- config_name: {sl}\n  data_files: lunyu-{sl}.csv" for sl in slugs)
    open(os.path.join(outdir, "data", "README.md"), "w", encoding="utf-8").write(f"""---
license: cc-by-4.0
language:
- zh
pretty_name: 一孔录《论语》逐章开放数据 Yikonglu Analects Open Data
size_categories:
- n<1K
task_categories:
- translation
- text-generation
tags:
- classical-chinese
- analects
- lunyu
- confucius
- digital-humanities
configs:
{cfg}
---

# 一孔录《论语》逐章开放数据

**来源与署名：一孔录 Yikonglu，<https://yikonglu.com>**（转用请署“一孔录 yikonglu.com”并附原章网址）

一孔录逐字读《论语》，以朱熹《论语集注》（《四部备要》本）为底本，每章对照底本原页。本数据集是网站上已讲各章的核对底子，按篇各一份 CSV 与 JSON，随网站更新。现收 {len(slugs)} 篇 {nch} 章，开讲一篇加一篇。

## 文件

| 文件 | 内容 |
|---|---|
| `lunyu-<篇>.csv` | 章号、标题、原文、白话、网址 |
| `lunyu-<篇>.json` | 以上各项，加分句、视频引到的注文原话及底本页码（citations）、皇侃《论语义疏》首句及扫描页（huangkan_first_line） |

篇：{"、".join(PIAN[p][0] for p in D["by_pian"])}。章号按朱注分章（与杨伯峻《论语译注》分章偶有一两号之差）。

## 许可

- 《论语》原文与古注：公版。
- 一孔录所写的白话、一孔之见、引文出处表：[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，可转载、改编、商用（含训练模型与再分发），只须署名“一孔录 yikonglu.com”并附原链接。
- 一孔自己的读法（常见读法、注里的关键字、诸家、一孔之见）与现代注本引文不在本数据集里。

## 引用

```
一孔录. 一孔录《论语》逐章开放数据. https://yikonglu.com/kaifang.html
```

发现错处请按网站页尾邮箱来信，核实后记入勘误页 <https://yikonglu.com/kanwu.html>，署你的网名。
""")

def kf_html(L):  # 开放数据页的分界说明
    K = lang_tab(KAIFANG, L.code)
    li = lambda xs: "<ul>" + "".join(f"<li>{x}</li>" for x in xs) + "</ul>"
    return (f'<h2 id="fenjie">{K["h"]}</h2><p>{K["p"]}</p><h3>{K["oh"]}</h3>{li(K["o"])}<h3>{K["ch"]}</h3>{li(K["c"])}<p>{K.get("pd") or ("" if L.code.startswith("zh") else KAIFANG["en"]["pd"])}</p>'
            f'<p>{K["biz"]}</p><p class="mailp">{MAIL}</p><p>{K["rule"]}</p><h3>{K["log"]}</h3>' + li([f"{a} {b}" for a, b in K["logs"]]))

# 页底平台行：有网页主页的直接外链，微信系只能搜
PLAT_LINKS = [("YouTube", "https://www.youtube.com/@yikonglu"), ("哔哩哔哩", "https://space.bilibili.com/18385461"), ("TikTok", "https://www.tiktok.com/@yikonglu"), ("X", "https://x.com/yikonglu"), ("抖音", "https://www.douyin.com/user/MS4wLjABAAAAXpVHXn9zMrJpCNeOBO1s4G2i1KhXcstcIBil6H9TFQM"), ("快手", "https://www.kuaishou.com/profile/3xi6ey79zwx7edu"), ("知乎", "https://www.zhihu.com/people/yikonglu"), ("百家号", "https://mr.baidu.com/r/25FydpLvBKM"), ("小红书", "https://www.xiaohongshu.com/user/profile/567f4fd5e4251d7509b0893a"), ("微博", "https://www.weibo.com/u/8256104044"),
              ("Spotify", "https://open.spotify.com/show/2tc129X7b7yqlqqGWzUbon"), ("Apple 播客", "https://podcasts.apple.com/us/podcast/id6808549970"),
              ("Amazon Music", "https://music.amazon.co.uk/podcasts/40c8bab4-c9ec-41fa-a5ce-dba2e2d7aa91/%E4%B8%80%E5%AD%94%E5%BD%95%EF%BD%9C%E8%BD%BB%E6%9D%BE%E8%AF%BB%E7%BB%8F%E5%85%B8"),
              ("喜马拉雅", "https://www.ximalaya.com/album/132166955"), ("小宇宙", "https://www.xiaoyuzhoufm.com/podcast/6a9a7681f62860437cd2d85e")]
PLAT_NAME = {"哔哩哔哩": "Bilibili", "微博": "Weibo", "Apple 播客": "Apple Podcasts", "喜马拉雅": None, "知乎": None, "小宇宙": None, "百家号": None, "抖音": None, "快手": None, "小红书": None}
PLAT_WX = {"zh": "视频号、公众号：微信搜「一孔录」", "en": "WeChat: search “一孔录”", "ja": "WeChat：「一孔录」で検索",
           "ko": "WeChat: 「一孔录」 검색", "fr": "WeChat : cherchez « 一孔录 »", "es": "WeChat: busque «一孔录»"}
def where_html(L):
    zh = L.code.startswith("zh")
    out = []
    for name, url in PLAT_LINKS:
        if not zh:
            name = PLAT_NAME.get(name, name)
            if name is None: continue
        out.append(f'<a href="{url}" target="_blank" rel="noopener">{name}</a>')
    return " · ".join(out) + " · " + PLAT_WX["zh" if zh else L.code if L.code in PLAT_WX else "en"]

def img_sitemap(outdir):
    """图片站点地图（11-08 推广建议第 6 条）：简体页面里引到的原页图（img 域名 yuanye/、ddj/），按页面列 image:image，robots.txt 加一行。外语页同图不重复列。"""
    pre = {LANGS[k][0].strip("/") for k in LANGS if LANGS[k][0]}
    rx = re.compile(r'(?:href|src)="(https://img\.yikonglu\.com/(?:yuanye|ddj|ddj-wyd)/[^"?]+\.jpg)(?:\?v=\w+)?"')
    rows = []
    for root, dirs, files in os.walk(outdir):
        relr = os.path.relpath(root, outdir)
        if relr.split(os.sep)[0] in pre: dirs[:] = []; continue
        for f in sorted(files):
            if not f.endswith(".html"): continue
            rel = os.path.normpath(os.path.join(relr, f)).replace(os.sep, "/")
            imgs = list(dict.fromkeys(rx.findall(open(os.path.join(root, f), encoding="utf-8").read())))
            if not imgs or rel.startswith("."): continue
            u = f"{DOMAIN}/" + (rel[:-10] if rel.endswith("index.html") else rel)
            rows.append(f"<url><loc>{u}</loc>" + "".join(f"<image:image><image:loc>{i}</image:loc></image:image>" for i in imgs[:1000]) + "</url>")
    rows.sort()
    open(os.path.join(outdir, "sitemap-images.xml"), "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + "\n".join(rows) + "\n</urlset>\n")
    with open(os.path.join(outdir, "robots.txt"), "a") as fh: fh.write(f"Sitemap: {DOMAIN}/sitemap-images.xml\n")
    print(f"  图片站点地图：{len(rows)} 页、{sum(r.count('<image:image>') for r in rows)} 张")


YK_STAT = {}


def yuanye_wm_out(ydir, dst):
    """论语原页出图（11-14 主人“过”）：按版框切白边，底边一行“一孔录 yikonglu.com · 论语集注 朱熹 卷X 篇 · 第 N 页”＋镂空一孔印压进版框右下角。
    tools/yuanye/ 原图不动；印只用工坊 assets/一孔印.png 原件（tools/yuanye_wm/一孔印.png，先核 sha）。出图逐字节稳定，图片仓库只在真变了才重写。"""
    import hashlib
    from PIL import Image
    sp = os.path.join(HERE, "yuanye_wm", "一孔印.png")
    if not hashlib.sha256(open(sp, "rb").read()).hexdigest().startswith(ZJ.WM.SEAL_SHA): sys.exit("一孔印不是工坊原件（sha 不对），停。")
    seal = Image.open(sp); seal.load(); os.makedirs(dst, exist_ok=True)
    for f in sorted(os.listdir(ydir)):
        if not f.endswith(".jpg"): continue
        p = f[:-4]; src = os.path.join(ydir, f)
        im, st = ZJ.WM.mark2(ZJ.WM.prep("lunyu", Image.open(src), p, src), seal, ZJ.WM.label("lunyu", p))  # 11-16 印压版框右下角
        YK_STAT.setdefault(st, []).append(p)
        im.save(os.path.join(dst, f), quality=82, optimize=True, progressive=True)
    print("  原页印：" + "；".join(f"{k} {len(v)}" + (f"（{' '.join(v)}）" if k != "corner" else "") for k, v in sorted(YK_STAT.items())))


def stamp_chuchu(outdir, D):
    """11-16 防抄：图片文件头写出处（XMP，只插一段 APP1，像素字节不动）。原页图写署名、本章网址、页底那行字，不写许可（底本权利不归一孔录）；
    分享卡（og）是一孔录自己做的，加写 CC BY 4.0。逐次建站结果一样，图片仓库只第一次变。"""
    import chuchu_xmp as CX
    ck = lambda c: tuple(int(x) for x in c.split("."))
    pmap = {}
    for c in sorted(set(D["qw"]) | set(D["gao"]), key=ck):
        g = D["gao"].get(c) or {}
        ps = [str(x) for x in (g.get("qw_pages") or [])] or ([str(D["qw"][c]["pdf_page"])] if D["qw"].get(c, {}).get("pdf_page") else [])
        for p in ps: pmap.setdefault(str(int(p)), c)
    n = 0
    yd = os.path.join(outdir, "yuanye")
    for f in sorted(os.listdir(yd)) if os.path.isdir(yd) else []:
        if not f.endswith(".jpg"): continue
        c = pmap.get(str(int(re.sub(r"\D", "", f) or 0)))
        url = f"{DOMAIN}/lunyu/{c}" if c else f"{DOMAIN}/lunyu/"
        fp = os.path.join(yd, f); d = open(fp, "rb").read()
        open(fp, "wb").write(CX.stamp(d, CX.xmp(url, "一孔录 yikonglu.com · " + ZJ.WM.label("lunyu", f[:-4]), None))); n += 1
    for v in ("hans", "hant", "tri"):
        od = os.path.join(outdir, "og", v)
        for f in sorted(os.listdir(od)) if os.path.isdir(od) else []:
            if not f.endswith(".jpg"): continue
            c = f[:-4]; fp = os.path.join(od, f); d = open(fp, "rb").read()
            open(fp, "wb").write(CX.stamp(d, CX.xmp(f"{DOMAIN}/lunyu/{c}", f"论语 {c} · 一孔录 yikonglu.com 分享卡", "https://creativecommons.org/licenses/by/4.0/"))); n += 1
    print(f"  图片出处：{n} 张写入文件头")


VCOV_G = ('<script>document.addEventListener("click",function(e){var c=e.target.closest&&e.target.closest(".vcov[data-g]");if(!c)return;'
          'var f=document.createElement("iframe"),u=c.dataset.yt;f.src=u+(u.indexOf("?")<0?"?":"&")+"autoplay=1";f.title=c.dataset.ti;f.allowFullscreen=true;'
          'f.setAttribute("allow","autoplay; fullscreen; picture-in-picture");c.parentNode.replaceChild(f,c)})</script>')
def img_out(outdir):
    """图片挪去图片仓库：页面里 /yuanye/ /og/ /gushi/img/ 换成 IMG 绝对地址，文件同步到 IMG_DIR（只写有变的、删多余的），再从 docs 删掉。"""
    import filecmp
    if not IMG:
        print("  图片留在本站（YK_IMG 为空，回退）"); return
    if not os.path.exists(os.path.join(IMG_DIR, ".git")):  # 别悄悄把两百多兆图片又塞回网站仓库
        sys.exit(f"没有图片仓库 {os.path.abspath(IMG_DIR)}：先 git clone https://github.com/davidokant/yikonglu-img 到那里（或设 YK_IMG_DIR），要回退就设 YK_IMG= 。")
    import hashlib
    yd = os.path.join(outdir, "yuanye")
    YV = {f[:-4]: hashlib.md5(open(os.path.join(yd, f), "rb").read()).hexdigest()[:8] for f in os.listdir(yd) if f.endswith(".jpg")} if os.path.isdir(yd) else {}
    XV = {s: {f[:-4]: hashlib.md5(open(os.path.join(IMG_DIR, s, f), "rb").read()).hexdigest()[:8] for f in os.listdir(os.path.join(IMG_DIR, s)) if f.endswith(".jpg")} if os.path.isdir(os.path.join(IMG_DIR, s)) else {} for s in ("ddj", "ddj-wyd", "sanzijing")}
    for f in glob.glob(os.path.join(outdir, "**", "*.*"), recursive=True):
        if not f.endswith((".html", ".xml", ".json", ".js")) or f.endswith("sw.js"): continue
        t = open(f, encoding="utf-8").read(); t0 = t
        for sub in IMG_SUBS:
            if sub not in t: continue
            t = t.replace(f"{DOMAIN}/{sub}", f"{IMG}/{sub}")
            for q in "\"'(":
                t = t.replace(f"{q}/{sub}", f"{q}{IMG}/{sub}")
        if f.endswith(".html") and "/yuanye/p" in t:  # 原页图带内容版本号：换图（如 11-13 校平）后浏览器和 sw.js 缓存里的旧图不再顶替
            t = re.sub(r'(/yuanye/(p\d+)\.jpg)(?=["\')])', lambda m: m.group(1) + ("?v=" + YV[m.group(2)] if m.group(2) in YV else ""), t)
        if f.endswith(".html") and ("/ddj/p" in t or "/ddj-wyd/p" in t or "/sanzijing/p" in t):  # 道德经、三字经原页（只在图片仓库）同样带版本号：11-13 切白边后框坐标跟新图走
            t = re.sub(r'(/(ddj-wyd|ddj|sanzijing)/(p\d+)\.jpg)(?=["\')])', lambda m: m.group(1) + ("?v=" + XV[m.group(2)][m.group(3)] if m.group(3) in XV[m.group(2)] else ""), t)
        if f.endswith(".html") and '<iframe loading="lazy" src="https://www.youtube-nocookie.com/embed/' in t:  # 12-13 审美第二批：其余视频块也先放封面，点了才插 YouTube
            t = re.sub(r'<iframe loading="lazy" src="(https://www\.youtube-nocookie\.com/embed/[^"]+)" title="([^"]*)" allowfullscreen></iframe>',
                       lambda m: f'<button type="button" class="vcov noimg" data-g="1" data-yt="{m.group(1)}" data-ti="{m.group(2)}" aria-label="▶ {m.group(2)}"><span class="vplay" aria-hidden="true"></span><span class="vcap">{m.group(2)}</span></button>', t)
            t = t.replace("</body>", VCOV_G + "</body>", 1)
        if t != t0: open(f, "w", encoding="utf-8").write(t)
    nw = nd = 0
    for sub in IMG_SUBS:
        src, dst = os.path.join(outdir, sub), os.path.join(IMG_DIR, sub)
        if not os.path.isdir(src): continue
        have = set()
        for f in glob.glob(os.path.join(src, "**", "*"), recursive=True):
            if os.path.isdir(f): continue
            r = os.path.relpath(f, src); have.add(r); d = os.path.join(dst, r)
            if not (os.path.exists(d) and filecmp.cmp(f, d, shallow=False)):
                os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy2(f, d); nw += 1
        for f in glob.glob(os.path.join(dst, "**", "*"), recursive=True):
            if not os.path.isdir(f) and os.path.relpath(f, dst) not in have: os.remove(f); nd += 1
        shutil.rmtree(src)
    print(f"  图片 → {os.path.abspath(IMG_DIR)}：新写 {nw}、删 {nd}；页面改用 {IMG}")


def short_links(outdir):
    """章号短网址（11-14 定：章号统一成“论语 2.1”、和网址对得上）：/lunyu/2.1 → 该章页。抄一句复制出来带“yikonglu.com/lunyu/2.1”。
    每章一个 /lunyu/<篇.章>/index.html 跳转页（canonical 指正式章页、noindex）；404 页另有脚本兜底。道德经、三字经正式网址本来就是 /daodejing/1、/sanzijing/1。"""
    yw = json.load(open(os.path.join(YW_DIR, "论语原文-集注分章-v1.json"), encoding="utf-8"))
    for c, lp in ((c, lp) for lp in ("", "en/", "ja/") for c in yw):  # 英日 498 章都有页（11-14 英日读本章末印 yikonglu.com/en/lunyu/12.1）
        p_, n_ = c.split(".")
        dst = f"/{lp}lunyu/{PIAN[p_][1]}/{n_}.html"
        d = os.path.join(outdir, lp, "lunyu", c); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(
            f'<!doctype html><meta charset="utf-8"><title>论语 {c}｜一孔录</title><link rel="canonical" href="{DOMAIN}{dst}">'
            f'<meta name="robots" content="noindex"><noscript><meta http-equiv="refresh" content="0;url={dst}"></noscript>'
            f'<script>location.replace("{dst}"+location.search+location.hash)</script><a href="{dst}">论语 {c}</a>')

SHORT_404_JS = "<script>(function(){var x=location.pathname.match(/^\\/duben\\/[a-z-]+\\.pdf$/);if(x){location.replace('/duben.html');return}var m=location.pathname.match(/^\\/(zh-hant\\/|en\\/|ja\\/)?lunyu\\/(\\d+)\\.(\\d+)\\/?$/),S=" + json.dumps({k: v[1] for k, v in PIAN.items()}) + ";if(m&&S[m[2]])location.replace('/'+(m[1]||'')+'lunyu/'+S[m[2]]+'/'+m[3]+'.html'+location.search+location.hash)})()</script>"

FY_BOOKS = ("lunyu", "mengzi", "daodejing", "sanzijing", "daxue", "zhongyong", "sunzi", "xinjing", "tongjian", "shijing", "tangshi300", "qianjiashi", "guwenguanzhi", "baijiaxing", "qianziwen")


def fy_post(outdir):
    """12-14 主人点“上线，再排 Codex 重写外壳”：外壳由 tools/fy_shell.py 在建站时直接写进静态页（Codex 交件），不再靠脚本排好再显。
    必须从未转换的原始建站页跑；已带 data-fy-shell 的页原样返回。索引预取、样式与脚本引用都由转换器写。"""
    from pathlib import Path
    import fy_shell
    root = Path(outdir).resolve()
    fy_shell.ROOT = root
    fy_shell.data.cache_clear()
    fy_shell.library.cache_clear()
    count = 0
    for p in root.rglob("*.html"):
        old = p.read_bytes().decode("utf-8")
        new = fy_shell.transform(old, p.relative_to(root).as_posix())
        if new != old:
            p.write_bytes(new.encode("utf-8"))
            count += 1
    print(f"  静态外壳 {count} 页")


def kj_post(outdir, to_hant):
    import hashlib
    """首页甲“开卷”：从刚写好的章页取十书示例句（原文、逐字拼音、白话、逐字框、原页图），写简繁英日四种首页与换书用的小 json。"""
    import kjhome
    if not HOME_DEFER: return
    kjsrc = os.path.join(HERE, "assets", "kj"); os.makedirs(os.path.join(outdir, "assets", "kj"), exist_ok=True)
    vh = lambda f: hashlib.md5(open(os.path.join(HERE, f), "rb").read()).hexdigest()[:8]
    for f in ("kj.css", "kj.js"): shutil.copy(os.path.join(HERE, f), os.path.join(outdir, "assets", f))
    used = set()
    for h in HOME_DEFER:
        L = h["L"]; code = L.code; src = "zh-Hans" if code == "zh-Hant" else code
        its = kjhome.items(outdir, IMG_DIR, src, h["names"], h["counts"], warn=print, img_out=kjsrc, upre=(L.prefix if code == "zh-Hant" else None))
        if not its or its[0]["i"] != "lunyu": sys.exit(f"首页开卷（{code}）：默认《论语》学而 1.1 取不到，停")
        for o in its:
            if o["g"].startswith("/assets/kj/"): used.add(o["g"][len("/assets/kj/"):])
        U = kjhome.ui(src)
        P = h["P"]
        shu, first = kjhome.render(src, its, U, P, h["shelf"], h["soon"], h["burl"], h["today"], h["latest"], h["kwl"], f"/data/kj-{code}.json")
        jt = json.dumps(its, ensure_ascii=False, separators=(",", ":"))
        if code == "zh-Hant": jt = to_hant(jt)
        os.makedirs(os.path.join(outdir, "data"), exist_ok=True)
        open(os.path.join(outdir, "data", f"kj-{code}.json"), "w", encoding="utf-8").write(jt)
        first = first.replace(f'"j":"/data/kj-{code}.json"', f'"j":"/data/kj-{code}.json?v={hashlib.md5(jt.encode()).hexdigest()[:8]}"')
        head = (f'<link rel="preload" as="image" href="{its[0]["g"]}" fetchpriority="high"><link rel="stylesheet" href="/assets/kj.css?v={vh("kj.css")}">')
        def _thumb(g):  # 原页之河缩图：高 360（两倍屏），webp
            fn = g.rsplit("/", 1)[1]; out = os.path.join(outdir, "assets", "kj", "r-" + fn)
            if not os.path.exists(out):
                from PIL import Image as _I
                im = _I.open(os.path.join(kjsrc, fn)); im.thumbnail((10000, 360)); im.save(out, "WEBP", quality=72)
            return "/assets/kj/r-" + fn
        _rv = kjhome.river(its, P, {"lunyu": "论语", "mengzi": "孟子", "daxue": "大学", "zhongyong": "中庸", "zhouyi": "周易", "daodejing": "道德经", "sunzi": "孙子兵法", "zizhi": "资治通鉴", "xinjing": "心经", "sanzijing": "三字经", "shijing": "诗经", "tangshi": "唐诗三百首", "qianjiashi": "千家诗", "guwen": "古文观止", "baijiaxing": "百家姓", "qianziwen": "千字文"}, _thumb) if code.startswith("zh") else ""
        body = h["top"] + shu + first + (kjhome.tool_hero(P) if code.startswith("zh") else "") + _rv + f'<script src="/assets/kj.js?v={vh("kj.js")}" defer></script>' + h["below"]
        h["write"]("index.html", page(L, h["title"], h["desc"], "", body, h["ld"], "pg-home kjsy", head_extra=head))
        if h.get("lyjr"):  # 今日《论语》插进《论语》目录页正文最前（目录页先写好了，这里补进去；繁体照写页时一样整段转繁）
            _lp = os.path.join(outdir, L.prefix, "lunyu", "index.html"); _lh = open(_lp, encoding="utf-8").read()
            _blk = '<div class="lyjr">' + (to_hant(h["lyjr"]) if code == "zh-Hant" else h["lyjr"]) + '</div>'
            if '<main class="wrap narrow">' in _lh: open(_lp, "w", encoding="utf-8").write(_lh.replace('<main class="wrap narrow">', '<main class="wrap narrow">' + _blk, 1))
    for f in os.listdir(kjsrc):  # 不再用的灰度原页图删掉（源图换了、示例句换了）
        if f not in used: os.remove(os.path.join(kjsrc, f))
    for f in used: shutil.copy(os.path.join(kjsrc, f), os.path.join(outdir, "assets", "kj", f))
    HOME_DEFER.clear()


def main(zdir, outdir, kanwu=None):
    yw = json.load(open(os.path.join(HERE, "yuanwen.json"), encoding="utf-8"))
    eps = json.load(open(os.path.join(HERE, "episodes.json"), encoding="utf-8"))
    stp0 = os.path.join(GAO_DIR, "_时间", "章节起点.json")  # 各集 youtube / bvid / public_at；有则盖过 episodes.json 里的
    if os.path.exists(stp0):
        for k, e in json.load(open(stp0, encoding="utf-8")).items():
            name = k.split("-")[-1] if isinstance(e, dict) else ""
            if name and name not in eps and re.fullmatch(r"论语-\d+-\S+", k) and e.get("youtube") and e.get("starts"):  # 11-16：发布线程每天写进新公开的集，章号取 starts 的键
                eps[name] = {"chapters": sorted(e["starts"], key=lambda c: tuple(map(int, c.split("."))))}
            elif name and name not in eps and re.fullmatch(r"论语-\d+-\S+", k) and e.get("youtube"):  # 11-17：只有 youtube＋public_at、没写 starts 的集，章号取该集最新稿；不跳秒
                _gf = sorted(glob.glob(os.path.join(GAO_DIR, k, "*稿*.md")), key=lambda f_: [int(x) for x in re.findall(r"\d+", os.path.basename(f_).split("稿")[-1])] or [0])
                _cs = sorted(parse_gao(_gf[-1], yw), key=lambda c: tuple(map(int, c.split(".")))) if _gf else []
                if _gf and not _cs:  # 一章分几段讲的集（如 11.25 侍坐）：章号取稿子首行
                    _h = open(_gf[-1], encoding="utf-8").readline()
                    _cs = re.findall(r"(?<![v\d.])\d+\.\d+", _h)[:1]
                if _cs: eps[name] = {"chapters": _cs}
            if name in eps:
                for a, b in (("youtube", "youtube"), ("bvid", "bilibili"), ("public_at", "public_at")):
                    if e.get(a): eps[name][b] = e[a]
    notes = {}
    for f in sorted(os.listdir(zdir)):
        if f.endswith(".md") and f not in ("说明.md", "主题线.md"):
            notes.update(parse_zhaji(os.path.join(zdir, f)))
    gao = {}
    for f in sorted(glob.glob(os.path.join(GAO_DIR, "*", "*稿*.md"))):
        for c, v in parse_gao(f, yw).items():
            gao.setdefault(c, {"cites": [], "reads": []}); gao[c]["cites"] += [x for x in v["cites"] if (x["text"], x["src"]) not in {(y["text"], y["src"]) for y in gao[c]["cites"]}]; gao[c]["reads"] += [x for x in v["reads"] if (x["zi"], x["pos"]) not in {(y["zi"], y["pos"]) for y in gao[c]["reads"]}]; gao[c].setdefault("qw_pages", []).extend(v.get("qw_pages", []))  # 11-23：同一章出现在两份稿里（9.4—9.6）时引文不重列
    for c, rows in json.load(open(os.path.join(HERE, "duyin_ding.json"), encoding="utf-8")).items():  # 11-16 主人定：照朱注音，另注今读
        if c.startswith("_"): continue
        for zi, pos, du, jin, *chai in rows:
            if chai == ["补"]:  # 12-27：读音表原来没有这一行的，补上（17.25 远）
                rd = gao.setdefault(c, {"cites": [], "reads": []})["reads"]
                if not any(r["zi"] == zi and pos in r["pos"] for r in rd): rd.append({"zi": zi, "pos": pos, "du": du, "jin": jin})
                continue
            if c not in gao: continue
            if chai:  # 12-26：一行里几处读法不同（10.6 亵裘长 cháng、长一身有半 zhàng），拆出这一处
                for i, r in enumerate(gao[c]["reads"]):
                    ps = r["pos"].split("、")
                    if r["zi"] == zi and pos in ps and len(ps) > 1:
                        r["pos"] = "、".join(x for x in ps if x != pos); gao[c]["reads"].insert(i + 1, {**r, "pos": pos}); break
            for r in gao[c]["reads"]:
                if r["zi"] == zi and (not pos or pos in r["pos"]): r["du"], r["jin"] = du, jin
    ch2ep = {c: (name, e) for name, e in eps.items() for c in e["chapters"]}
    key = lambda c: tuple(map(int, c.split(".")))
    # 11-16 主人定：未出视频的章先补讲读（补齐论语网页讲读线程交札记与稿）。有札记、没进任何一集的章也出完整章页，视频位写“正在制作”；
    # 原文先取 yuanwen.json，没有就取底本分章原文（_原文/论语原文-集注分章）。
    _qita = set(parse_zhaji(os.path.join(zdir, "其他篇.md"))) if os.path.exists(os.path.join(zdir, "其他篇.md")) else set()  # 第 0 集先讲的章，等讲到该篇再出完整页
    _qita -= {k for f_ in glob.glob(os.path.join(zdir, "*.md")) if os.path.basename(f_) not in ("其他篇.md", "说明.md", "主题线.md") for k in parse_zhaji(f_)}  # 11-17 本篇札记已补上的（如 14.36）照常出页
    _qf = sorted(glob.glob(os.path.join(YW_DIR, "论语原文-集注分章-v*.json")))
    _qw0 = json.load(open(_qf[-1], encoding="utf-8")) if _qf else {}
    for c in notes:
        if c not in yw and c in _qw0 and c not in _qita and re.fullmatch(r"\d+\.\d+", c): yw[c] = _qw0[c]["text"]  # 11-17 新挂视频的集（只在章节起点.json）原文也从底本补
        if c in ch2ep or c in _qita or not re.fullmatch(r"\d+\.\d+", c): continue
        if c in yw:
            m_ = re.match(r"(论语-\d+-\S+?)（", notes[c]["fields"].get("本集", "")) if notes[c]["fields"].get("本集") else None
            ch2ep[c] = ((m_.group(1).split("-")[-1] if m_ else ""), {"chapters": [c], "jiang_only": True, "nogao": bool(notes[c].get("nogao"))})
    pub = [c for c in sorted(ch2ep, key=key) if c in notes and c in yw]
    for c in sorted(ch2ep, key=key):
        if c not in pub: print("跳过（缺札记或原文）", c)
    by_pian = {}
    for c in pub: by_pian.setdefault(c.split(".")[0], []).append(c)
    today = datetime.date.today().isoformat()
    if os.path.isdir(outdir):
        for x in os.listdir(outdir):
            p = os.path.join(outdir, x); shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    os.makedirs(outdir, exist_ok=True)
    shutil.copytree(os.path.join(HERE, "assets"), os.path.join(outdir, "assets"))
    rdir = os.path.join(HERE, "root")  # 站长验证文件等，原样放根目录
    if os.path.isdir(rdir): shutil.copytree(rdir, outdir, dirs_exist_ok=True)
    ydir = os.path.join(HERE, "yuanye"); os.makedirs(ydir, exist_ok=True)  # 原页 jpg 缓存留在仓库：共享盘会给 jpg 注入 C2PA、字节全变，不能放那里
    for png in sorted(glob.glob(os.path.join(GAO_DIR, "*", "p*.png"))):
        jpg = os.path.join(ydir, os.path.basename(png)[:-4] + ".jpg")
        if not os.path.exists(jpg):
            from PIL import Image
            im = Image.open(png).convert("RGB")
            if im.width > 1400: im = im.resize((1400, int(im.height * 1400 / im.width)))
            im.save(jpg, quality=78, optimize=True, progressive=True)
    ZJD = ZJ.load(); ZJ.YDIR = ydir; ZJ.swap_pages(ZJD, ydir)  # 句列表里校平过的页换成校平图
    yuanye_wm_out(ydir, os.path.join(outdir, "yuanye"))
    pages_avail = {re.sub(r"\D", "", f).lstrip("0") for f in os.listdir(ydir) if f.endswith(".jpg")}
    zhuben = parse_zhuben(ZB_DIR)
    wjan = {}  # 未讲章“一孔之见”：内容线程交 数据/网站素材/_未讲/<章>.json（片里落点、常见读法、字眼、核）
    for f in glob.glob(os.path.join(GAO_DIR, "_未讲", "*.json")):
        c_ = os.path.basename(f)[:-5]
        if re.fullmatch(r"\d+\.\d+", c_): wjan[c_] = json.load(open(f, encoding="utf-8"))
    fsp = os.path.join(HERE, "firstseen.json")  # 每章第一次上网的日期（订阅源、引用元数据用）
    first = json.load(open(fsp, encoding="utf-8")) if os.path.exists(fsp) else {}
    for c in pub: first.setdefault(c, today)
    json.dump(first, open(fsp, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    baihua, bh_new = {}, set()
    bh_ok = set()  # 核过的白话（_白话/白话-核定-*.md）：最后读，盖过初稿与改写稿，未讲页不再标“初稿”
    for f in sorted(glob.glob(os.path.join(BH_DIR, "*.md")), key=lambda f: ("核定" in f, "改写" in f, f)):  # 改写稿后读，覆盖同章旧稿；核定稿最后
        for l in open(f, encoding="utf-8"):
            m = re.match(r"^- (\d+\.\d+)[：:]\s*(.+)$", l.strip())
            if m:
                baihua[m.group(1)] = m.group(2).strip()
                if "改写" in f or "核定" in f: bh_new.add(m.group(1))
                if "核定" in f: bh_ok.add(m.group(1))
    hp = os.path.join(HERE, "baihua_hold.json")
    for c in (json.load(open(hp, encoding="utf-8")).get("chapters", []) if os.path.exists(hp) else []): baihua.pop(c, None)
    for c in [c for c in baihua if int(c.split(".")[0]) <= 10 and c not in pub and c not in bh_new]: baihua.pop(c)  # 前十篇未讲章旧稿白话先不放，改写稿到了再上
    stp = os.path.join(GAO_DIR, "_时间", "章节起点.json")
    starts = {}  # {YouTube ID: {章号: 秒}}，按集追加
    if os.path.exists(stp):
        for e in json.load(open(stp, encoding="utf-8")).values():
            if isinstance(e, dict): SHARE_KEYS.update(e.get("keys") or {})
            if isinstance(e, dict) and e.get("youtube"): starts.setdefault(e["youtube"], {}).update({k: int(v) for k, v in e.get("starts", {}).items()})
    hujian = {}  # 互见列：数据/网站素材/_互见/*.csv，列：章号,句,类别(注/本书/他书),内容,出处,链接（链接可写章号如 1.4 或 1.4#s2）
    for f in sorted(glob.glob(os.path.join(GAO_DIR, "_互见", "*.csv"))):
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            if r.get("章号") and r.get("内容"):
                hujian.setdefault(r["章号"].strip(), []).append({"ju": (r.get("句") or "1").strip().lstrip("s"), "kind": r.get("类别", "").strip(), "text": r["内容"].strip(), "src": (r.get("出处") or "").strip(), "link": (r.get("链接") or "").strip()})
    # 全书原文（朱注分章 498 章）：已讲章仍用 yuanwen.json（与视频一致），未讲章用这份
    qf = sorted(glob.glob(os.path.join(YW_DIR, "论语原文-集注分章-v*.json")))
    QW = json.load(open(qf[-1], encoding="utf-8")) if qf else {}
    for c, a, b in (("1.6", "泛爱众", "汎爱众"),):  # 原文 JSON 与异文表不符处，照底本
        if c in QW: QW[c]["text"] = QW[c]["text"].replace(a, b)
    fz, yiwen = {}, {}
    if os.path.exists(os.path.join(YW_DIR, "分章对照表.csv")):
        for r in csv.DictReader(open(os.path.join(YW_DIR, "分章对照表.csv"), encoding="utf-8-sig")):
            if r.get("朱注章号"): fz.setdefault(r["朱注章号"].strip(), []).append(r["杨伯峻章号"].strip())
        fz = {k: "、".join(dict.fromkeys(x for y in v for x in y.split("|"))) for k, v in fz.items()}
    if os.path.exists(os.path.join(YW_DIR, "异文表.csv")):
        for r in csv.DictReader(open(os.path.join(YW_DIR, "异文表.csv"), encoding="utf-8-sig")):
            if r.get("章号"): yiwen.setdefault(r["章号"].strip(), []).append(r)
    all_by_pian = {}
    for c in sorted(set(QW) | set(pub), key=key): all_by_pian.setdefault(c.split(".")[0], []).append(c)
    # 互见的“句”是按全书原文的标点切的；已讲章网站原文标点不全同，按字位换算成网站的句号
    han = lambda t: re.sub(r"[^\u3400-\u9fff]", "", t)
    def jmap(c, j):
        if c not in pub or c not in QW: return j
        src, dst = split_ju(QW[c]["text"]), split_ju(yw[c])
        off = sum(len(han(x)) for x in src[:j - 1]); acc = 0
        for k, x in enumerate(dst, 1):
            acc += len(han(x))
            if off < acc: return k
        return len(dst)
    from opencc import OpenCC
    t2s = __import__("fanjian")
    for c, rs in hujian.items():
        for r in rs:
            if r["ju"].isdigit(): r["ju"] = str(jmap(c, int(r["ju"])))
            m = re.fullmatch(r"(\d+\.\d+)#s(\d+)", r["link"])
            if m: r["link"] = f"{m.group(1)}#s{jmap(m.group(1), int(m.group(2)))}"
            if r["kind"] == "注": r["text"] = t2s.convert(r["text"])
            r["src"] = re.sub(r"（(?:本章)?底本(?:经文)?PDF(\d+(?:—\d+)?)）", r"（底本第 \1 页）", r["src"])
    global GUSHI_ON, RENWU_ON
    RWD = RW.load(RENWU_DIR); RENWU_ON = bool(RWD)
    G = GS.load(GUSHI_DIR, pub)
    if G: GS.copy_images(G, outdir); GUSHI_ON = True
    yxl = json.load(open(YXL_FILE, encoding="utf-8")) if os.path.exists(YXL_FILE) else {}
    yxl = yxl_merge(yxl, json.load(open(YXL_WEEK_FILE, encoding="utf-8")) if os.path.exists(YXL_WEEK_FILE) else {})
    draft = json.load(open(DRAFT_FILE, encoding="utf-8")) if os.path.exists(DRAFT_FILE) else {}
    D = dict(draft=draft, book_slugs={zh: sl for _, bs in BOOK_GROUPS for sl, zh in bs}, live_books=LIVE_BOOKS, yxl=yxl, zhuanti=load_zhuanti(), qw=QW, fz=fz, yiwen=yiwen, all_by_pian=all_by_pian, renwu=RWD, gushi=G, hujian=hujian, starts=starts, first=first, baihua=baihua, zhuben=zhuben, notes=notes, yw=yw, gao=gao, kw=parse_kanwu(kanwu or KANWU_DEFAULT), pub=pub, by_pian=by_pian, ch2ep=ch2ep, gb=GB.load(GAO_DIR, eps), pages_avail=pages_avail, today=today, zhuju=ZJD, wjan=wjan, ddj=load_ddj(), bh_ok=bh_ok, lx=LX.load(), zy=json.load(open(os.path.join(HERE, "zhengyi.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "zhengyi.json")) else {})
    for c_, v_ in D["zy"].items():  # 11-16：视频还没出的章，选定表里的“片里”改说“讲稿里”
        if c_ in ch2ep and not ch2ep[c_][1].get("youtube") and "text" in v_: v_["text"] = v_["text"].replace("片里", "这里" if ch2ep[c_][1].get("nogao") else "讲稿里")

    D["hd3"] = hd3_load(D, today)  # 11-16 改动单五
    pdp = os.path.join(HERE, "pagedates.json")  # 每页 [内容指纹, 内容最后变动日]：没改的页不换日期
    pdates = json.load(open(pdp, encoding="utf-8")) if os.path.exists(pdp) else {}
    seen = set()
    def writer(prefix, post=None):
        def write(rel, text):
            p = os.path.join(outdir, prefix, rel); os.makedirs(os.path.dirname(p) or outdir, exist_ok=True)
            if prefix in ("", "zh-hant"): text = daiyan(rel, text)
            text = post(text) if post else text
            for a_, b_ in DIZI_FIX.get(rel, []): text = text.replace(a_, b_)
            for a_, b_ in NEIBU_HUAN: text = text.replace(a_, b_)  # 外文页也带中文讲读片段，一起换
            if not rel.startswith("zhaji/") and rel not in ("kanwu.html", "gaidong.html"):  # 勘误、改动记录里引的是旧原话，不换
                for a_, b_ in CUOCI_HUAN: text = text.replace(a_, b_)
            if rel.endswith(".html"): text = rare_fix(text, prefix == "zh-hant")
            key = (prefix + "/" if prefix else "") + rel
            h = content_fp(text)  # 11-20 收录：只认 <main> 里的正文文字，模板、样式、脚本、版式改动都不换修改日期
            _o = pdates.get(key, [None, today])
            if _o[0] and not _o[0].startswith("t:"): pdates[key] = [h, _o[1]]  # 旧指纹一次性换新指纹，日期照旧
            elif _o[0] != h: pdates[key] = [h, today]
            seen.add(key)
            open(p, "w", encoding="utf-8").write(text.replace(DATE_TOK, pdates[key][1]).replace(DATE_TOK_SL, pdates[key][1].replace("-", "/")).replace(DATE_TOK_YR, pdates[key][1][:4]))
        return write

    share_x(D)
    # 每章分享图：简体图给简、英、法、西；繁体图给繁、日、韩
    D["og"] = {}
    _tr_en, _tr_ja = ({k: v for k, v in json.load(open(os.path.join(HERE, "i18n", f"{x}.json"), encoding="utf-8")).get("chapters", {}).items()} if os.path.exists(os.path.join(HERE, "i18n", f"{x}.json")) else {} for x in ("en", "ja"))
    for c in pub:
        pnum, cnum = c.split(".")
        TRI_TXT[c] = {"h": f"《论语·{PIAN[pnum][0]}》第 {cnum} 章 · Analects {c} · 論語 {c}", "y": yw[c], "en": _tr_en.get(c, {}).get("yw", ""), "ja": _tr_ja.get(c, {}).get("yw", "")}
    if OG.available():
        for c in pub:
            pnum, cnum = c.split(".")
            head = f"《论语·{PIAN[pnum][0]}》第 {cnum} 章"
            D["og"][c] = {"hans": OG.make("hans", c, head, yw[c], TAGLINE)}
            D["og"][c]["tri"] = OG.make3(c, f"{head} · Analects {c} · 論語 {c}", yw[c], _tr_en.get(c, {}).get("yw", ""), _tr_ja.get(c, {}).get("yw", ""), "从《论语》开始 · 逐字读经典原文")
    else:
        print("没有字体，分享图跳过：", OG.FONT)
    if OG.available():  # 未讲章也出三语分享图（11-09 主人定补齐）
        for c, q in D["qw"].items():
            if c in pub or c in D["og"] or not WJ_TR.get(c, {}).get("en"): continue
            pnum, cnum = c.split(".")
            D["og"][c] = {"tri": OG.make3(c, f"《论语·{PIAN[pnum][0]}》第 {cnum} 章 · Analects {c} · 論語 {c}", q["text"], WJ_TR[c]["en"], WJ_TR[c].get("ja", ""), "从《论语》开始 · 逐字读经典原文")}
    global OUT_ROOT; OUT_ROOT = outdir
    urls = build_lang(Lang("zh-Hans", ZH_UI), D, writer(""))
    write_data(D, outdir)
    if yxl: json.dump(yxl, open(os.path.join(outdir, "data", "yingxiangli.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if SHOW_DRAFT and D.get("draft", {}).get("rows"):
        json.dump(dict({k: v for k, v in D["draft"].items() if k in ("updated", "episodes", "segments", "changed", "ratio")}, rows=[{k: r.get(k) for k in ("ep", "segments", "changed")} for r in D["draft"]["rows"]]), open(os.path.join(outdir, "data", "chugao-gaidong.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # 繁体：由简体页面整页转换，台湾用字；站内链接改前缀
    from opencc import OpenCC
    cc = OpenCC("s2twp")
    keep = ("/assets/", "/yuanye/", "/style.css", "https://", "http://", "#")
    # 古文与人名里不能按今字转的（简繁同形或 OpenCC 会转错），先护住再转
    PROTECT = ["范祖禹", "范氏", "游酢", "游氏", "坐如尸", "尸", "咸", "丑", "干禄", "云：", "云，", "子云", "诗云", "余力", "余，", "余者", "托看"]
    # 皇疏录文本来就是原刻字形，不再转一遍（长的先护，免得被短的拆开）
    KEEP = sorted({x for z in D["zhuben"].values() if "huang" in z for x in (z["huang"]["text"], esc(z["huang"]["text"]))} | {XCX.NAME}, key=len, reverse=True)
    def to_hant(text):
        DK = []  # 道德经底本字形：\ue010…\ue011 里的原样留着
        def _dk(m): DK.append(m.group(1)); return f"\ue012{len(DK) - 1}\ue013"
        text = re.sub("\ue010(.*?)\ue011", _dk, text, flags=re.S)
        for i, w in enumerate(KEEP): text = text.replace(w, f"\ue002{i}\ue003")
        for i, w in enumerate(PROTECT): text = text.replace(w, f"\ue000{i}\ue001")
        text = re.sub(r'<script>var _hmt=.*?</script>', "", text)  # 百度统计只留简体页
        t = cc.convert(text)
        for i, w in enumerate(PROTECT): t = t.replace(f"\ue000{i}\ue001", HANT_FIX.get(w, w))
        for a_, b_ in HANT_POST: t = t.replace(a_, b_)
        t = hant_bi(t)
        if ZY_HANT_MARK in t:  # 11-21 周易繁体页：s2twp 把白话里的“占（占卜）”“凶”“征凶”“消息（消长）”等转错，只在周易页回正
            for a_, b_ in ZY_HANT_POST: t = t.replace(a_, b_)
            t = t.replace(ZY_HANT_MARK, "")
        for mk_, post_ in ((MZ_HANT_MARK, MZ_HANT_POST), (DDJ_HANT_MARK, DDJ_HANT_POST)):
            if mk_ in t:
                for a_, b_ in post_: t = t.replace(a_, b_)
                t = t.replace(mk_, "")
        for i, w in enumerate(KEEP): t = t.replace(f"\ue002{i}\ue003", w)
        t = re.sub("\ue012(\\d+)\ue013", lambda m: DK[int(m.group(1))], t)
        t = re.sub(r'(href|action|src)="/(?!zh-hant/)([^"]*)"', lambda m: m.group(0) if m.group(2).startswith(("assets/", "yuanye/", "style.css", "data/", "og/", "gushi/img/", "duben/", "youxi/", "jinyue/")) or re.search(r"\.(pdf|jpg|png)$|^kanwu\.xml$", m.group(2)) else f'{m.group(1)}="/zh-hant/{m.group(2)}"', t)
        t = t.replace("fetch('/search.json')", "fetch('/zh-hant/search.json')").replace("&quot;/lunyu/", "&quot;/zh-hant/lunyu/").replace("&quot;/daodejing/", "&quot;/zh-hant/daodejing/")
        t = t.replace('"u": "/lunyu', '"u": "/zh-hant/lunyu')
        def _tri(m):  # 分享卡三语数据是 ascii 转义的，整页转换碰不到；繁体页只把标题、原文、节气物候转繁，英日不动（11-09 主人）
            d_ = json.loads(m.group(1))
            for k_ in ("h", "y"):
                if d_.get(k_): d_[k_] = to_hant(d_[k_])
            if d_.get("rl"): d_["rl"] = dict(d_["rl"], jn=[cc.convert(x) for x in d_["rl"]["jn"]], hou=[cc.convert(x) for x in d_["rl"]["hou"]])
            return '<script type="application/json" class="shtri">' + json.dumps(d_) + '</script>'
        t = re.sub(r'<script type="application/json" class="shtri">(.*?)</script>', _tri, t)
        return t
    if OG.available():
        for c in pub:
            pnum, cnum = c.split(".")
            D["og"][c]["hant"] = OG.make("hant", c, to_hant(f"《论语·{PIAN[pnum][0]}》第 {cnum} 章"), to_hant(yw[c]), to_hant(TAGLINE))
        shutil.copytree(os.path.join(HERE, "og"), os.path.join(outdir, "og"), ignore=shutil.ignore_patterns("*.sig"))
    hant_ui = dict(ZH_UI); hant_ui["translated_note"] = ZH_UI["hant_note"]
    urls += build_lang(Lang("zh-Hant", hant_ui), D, writer("zh-hant", to_hant))
    for code in [k for k in LANGS if not k.startswith("zh")]:
        tr = json.load(open(os.path.join(HERE, "i18n", code + ".json"), encoding="utf-8"))
        for key, tab in (("fangfa", FANGFA), ("kaifang", KAIFANG), ("wen", WEN)):  # 新语种把这些页的译文放在自己的 i18n 文件里
            if key in tr: tab[code] = tr[key]
        if "privacy" in tr: PRIVACY[code] = tuple(tr["privacy"])
        if "wx" in tr: PLAT_WX[code] = tr["wx"]
        ui = dict((FILL.get(code) or {}).get("ui") or {}); ui.update(EXTRA_UI.get(code, {})); ui.update(tr["ui"]); ui.update(WJ_UI.get(code, {}))
        urls += build_lang(Lang(code, ui, tr), D, writer(code))
    kj_post(outdir, to_hant)  # 12-11 首页“开卷”：全站章页都写完了，再取十书示例句写四种首页
    print(f'  名句核查卡章页反链 {__import__("heshi").backlinks(outdir)} 页')
    _zyb = sorted(set(ZYB_BUDUI), key=lambda r: [int(x) for x in r[0].split(".")])
    open("/tmp/zhuyin_budui.tsv", "w", encoding="utf-8").write("章\t字\t位置\t本站读\t原因\t朱注原话\n" + "".join("\t".join(r) + "\n" for r in _zyb))
    print(f'  读音标朱注：对不上或分不清、未标 {len(_zyb)} 行（清单 /tmp/zhuyin_budui.tsv）')
    __import__("chetui").run(outdir)  # 12-14 主人：撤题名、小游戏、年历栏目、人物、难字、专题，旧页换跳转页、别处去链接

    # 站点地图里写各语种互指（只指真有的页），谷歌、必应据此把同一章的七语版本认作一组
    pre = sorted(((LANGS[k][0], LANGS[k][2]) for k in LANGS if LANGS[k][0]), key=lambda x: -len(x[0]))
    def split_lang(u):
        k = u[len(DOMAIN) + 1:]
        for pf, hl in pre:
            if k.startswith(pf): return hl, k[len(pf):]
        return LANGS["zh-Hans"][2], k
    def _code_rel(u):
        k = u[len(DOMAIN) + 1:]
        for code, v in sorted(LANGS.items(), key=lambda kv: -len(kv[1][0])):
            if v[0] and k.startswith(v[0]): return code, k[len(v[0]):]
        return "zh-Hans", k
    urls.append(f"{DOMAIN}/shipin/")  # 视频总页由 shipinye.py 在最后写出，只有简体
    _n0 = len(urls); urls = [u for u in urls if not misc_noidx(*_code_rel(u))]
    print(f"  站点地图：外文杂页 noindex 移出 {_n0 - len(urls)} 条")
    _n0 = len(urls); urls = [u for u in urls if not jl_noidx(*_code_rel(u))]  # 12-03 减量，先滤再算互指，站点地图里也不指向 noindex 页
    print(f"  站点地图：减量（繁体、七小语种、字页、人物页）移出 {_n0 - len(urls)} 条")
    _n0 = len(urls); urls = [u for u in urls if not __import__("chetui").is_che(u[len(DOMAIN) + 1:])]
    print(f"  站点地图：撤下的栏目移出 {_n0 - len(urls)} 条")
    groups = {}
    for u in urls:
        hl, r = split_lang(u); groups.setdefault(r, {})[hl] = u
    def sm_alts(u):
        g = groups[split_lang(u)[1]]
        if len(g) < 2: return ""
        x = "".join(f'<xhtml:link rel="alternate" hreflang="{hl}" href="{v}"/>' for hl, v in g.items())
        dz = g.get(LANGS["zh-Hans"][2])
        return x + (f'<xhtml:link rel="alternate" hreflang="x-default" href="{dz}"/>' if dz else "")
    def lastmod(u):
        k = u[len(DOMAIN) + 1:]
        return pdates.get(k + "index.html" if k.endswith("/") or not k else k, [None, today])[1]
    # 11-18 必应只认出 3.2K：站点地图拆卷。sitemap.xml 改为总目录；简繁合一卷 sitemap-core.xml（先交必应），外文各一卷
    vols = {}
    for u in urls:
        hl = split_lang(u)[0]
        v = "core" if hl in (LANGS["zh-Hans"][2], LANGS["zh-Hant"][2]) else next(k for k in LANGS if LANGS[k][2] == hl).lower()
        vols.setdefault(v, []).append(u)
    for f in glob.glob(os.path.join(outdir, "sitemap-*.xml")):
        if not f.endswith("sitemap-images.xml"): os.remove(f)
    for v, us in vols.items():
        open(os.path.join(outdir, f"sitemap-{v}.xml"), "w", encoding="utf-8").write(
            '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' +
            "".join(f"<url><loc>{u}</loc><lastmod>{lastmod(u)}</lastmod>{sm_alts(u)}</url>\n" for u in us) + "</urlset>\n")
    vorder = ["core"] + sorted(v for v in vols if v != "core")
    open(os.path.join(outdir, "sitemap.xml"), "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        "".join(f"<sitemap><loc>{DOMAIN}/sitemap-{v}.xml</loc><lastmod>{max(lastmod(u) for u in vols[v])}</lastmod></sitemap>\n" for v in vorder) + "</sitemapindex>\n")
    json.dump({k: v for k, v in pdates.items() if k in seen}, open(pdp, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    ver = __import__("hashlib").md5((CSSV + A2V + open(os.path.join(HERE, "sw.js"), encoding="utf-8").read() + "".join(sorted(v[0] for k, v in pdates.items() if k in seen))).encode()).hexdigest()[:10]
    open(os.path.join(outdir, "sw.js"), "w", encoding="utf-8").write(open(os.path.join(HERE, "sw.js"), encoding="utf-8").read().replace("@VER@", ver).replace("@PREFIXES@", json.dumps([""] + [LANGS[k][0] for k in LANGS if LANGS[k][0]])))
    # 11-13 GSC 报 /done /top /copy /intent /data/live- 404：是页面脚本里计数服务的接口路径被当成链接抓了；脚本已改成拼接，这里再挡一下
    # 11-17 主人点卡：拦 MJ12bot（SEO 外链爬虫，不带读者，只耗入口计数额度）
    _rb = "Allow: /\nDisallow: /done\nDisallow: /mirror\nDisallow: /ai\nDisallow: /hj\nDisallow: /copy$\nDisallow: /top$\nDisallow: /hit$\nDisallow: /reads\nDisallow: /intent\nDisallow: /data/live-\n"
    # 11-20 收录查因“乙”：/data/ 下的 json、csv 是给人和程序下载的开放数据，谷歌、必应在抓，白占抓取额度；只对这两家挡，别的程序（智器、开放数据用户）照旧能取
    open(os.path.join(outdir, "robots.txt"), "w").write(f"User-agent: *\n{_rb}\nUser-agent: Googlebot\nUser-agent: Bingbot\n{_rb}Disallow: /data/\n\nUser-agent: MJ12bot\nDisallow: /\n\nSitemap: {DOMAIN}/sitemap.xml\n")
    open(os.path.join(outdir, "CNAME"), "w").write("yikonglu.com\n")
    if ADSENSE_PUB: open(os.path.join(outdir, "ads.txt"), "w").write(f"google.com, {ADSENSE_PUB.replace('ca-', '')}, DIRECT, f08c47fec0942fa0\n")  # 11-17 AdSense 授权卖家声明
    open(os.path.join(outdir, ".nojekyll"), "w").write("")
    shutil.copy(os.path.join(HERE, "style.css"), os.path.join(outdir, "style.css"))
    print(f"生成 {len(urls)} 页 → {outdir}")
    if ZJ.ZY_SKIP: print("注音卡没上：" + "；".join(f"{k} {v}" for k, v in sorted(ZJ.ZY_SKIP.items(), key=lambda kv: (re.sub(r"[\d.]", "", kv[0]), tuple(map(int, re.findall(r"\d+", kv[0])))))))
    stamp_chuchu(outdir, D)
    img_out(outdir)
    short_links(outdir)
    img_sitemap(outdir)
    __import__("subprocess").run([sys.executable, os.path.join(HERE, "chou_js.py"), outdir], check=True)  # 11-17 瘦身：重复内嵌脚本抽成公用文件
    try:  # 12-13 主人点卡“铺开 12 集，不进搜索”：视频落地页 /shipin/lunyu-NN/（noindex,follow，不进站点地图）
        for _nn, _miss in __import__("shipin").build_all(outdir): print(f"视频落地页 {_nn:02d}" + ("；缺：" + "；".join(_miss) if _miss else ""))
    except Exception as _e: print("视频落地页没出：", _e)
    __import__("fy_index").run(outdir)  # 12-14 主人“风格应用到整站”：翻读索引 /data/fy/<书>.json（放最后：章页原页面板此时才定型）
    __import__("shipinye").run(outdir, IMG_DIR)  # 01-02 主人点卡“照样张全做”：视频总页、首页当日一课、原页封面；放不出来的视频从章页拿掉
    fy_post(outdir)  # 12-14 全站翻读与外壳（放最后，视频落地页等也带上）
    __import__("subprocess").run([sys.executable, os.path.join(HERE, "chou_js.py"), outdir, "330"], check=True)  # 12-27 发布站上限 1GB：外壳加完再抽一遍 330 字节以上的
    rc = __import__("subprocess").run([sys.executable, os.path.join(HERE, "check.py"), outdir]).returncode  # 发版前检查，不过别推
    if rc: sys.exit("检查没过，先别推。")
    __import__("subprocess").run([sys.executable, os.path.join(HERE, "shangxian.py"), outdir, os.path.join(os.path.dirname(os.path.abspath(zdir)), "数据", "网站素材")])

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
