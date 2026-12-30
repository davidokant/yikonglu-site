# 12-30 小程序入口（主人 12-30 原话“小程序的入口也都规划落实一下”）：只放《三字经》书页和首页一行，只在简繁中文页。
# 码图放 tools/root/duben/xcx-sanzijing.png；没有这张图，书页只出文字（主人 12-30 试过微信搜得到这个名字）。文字一字不改，见 评审/2026-12-30-小程序入口/小程序入口-落实单-v1.md
import os
HERE = os.path.dirname(os.path.abspath(__file__))
IMG = "duben/xcx-sanzijing.png"
NAME = "一孔录国学亲子共读"  # 微信里要照这个名字搜，繁体页也不转
SCHEME = False  # 小程序后台声明了明文 Scheme、手机试过，才改成 True，出“用微信打开”按钮
URL = "weixin://dl/business/?appid=wx75e7b255f5324ba2&amp;path=pages/tonight/index"
SAY = "不用报班，今晚您自己就能给孩子讲一段。"


def has_img():
    return os.path.exists(os.path.join(HERE, "root", IMG))


def line(P):
    return f'<p class="kwline xcxl"><a href="{P}sanzijing/#xcx">{SAY}《三字经》，照着念就行 →</a></p>'


def block(img=None, scheme=None):
    img = img or ("/" + IMG if has_img() else "")
    pic = f'<img src="{img}" alt="微信小程序“{NAME}”的小程序码" width="160" height="160">' if img else ""
    btn = f'<a class="btn xb" href="{URL}" hidden>用微信打开</a>' if (SCHEME if scheme is None else scheme) else ""
    return ('<style>.xcx{display:flex;gap:18px;align-items:center;margin:22px 0;padding:16px 18px;border:1px solid var(--line);border-radius:10px;scroll-margin-top:80px}'
            '.xcx img{flex:none;width:160px;height:160px;box-sizing:border-box;padding:4px;background:#fff;border-radius:8px}.xcx p{margin:0}.xcx .xs{font-size:1.06em;font-weight:600}'
            '.xcx .xn{margin-top:6px;color:var(--mute);font-size:14px;line-height:1.7}.xcx .xb{margin-top:10px;display:inline-block}.xcx .xb[hidden]{display:none}'
            '@media (max-width:480px){.xcx{gap:14px;padding:14px}.xcx img{width:132px;height:132px;padding:2px}}</style>'
            f'<section class="xcx" id="xcx" aria-label="微信小程序">{pic}'
            f'<div><p class="xs">{SAY}</p><p class="xn">《三字经》，照着念就行。' + ('<span class="xh">微信扫码，或在</span>' if img else "") + f'微信搜“{NAME}”。</p>{btn}</div></section>'
            + ('<script>(function(){var u=navigator.userAgent,h=document.querySelector(".xcx .xh"),b=document.querySelector(".xcx .xb");'
            'if(!/Android|iPhone|iPad|iPod|Mobile/i.test(u))return;'
            'if(/MicroMessenger/i.test(u))h.textContent="长按左边的码识别，或在";else{h.textContent="";if(b)b.hidden=false}})()</script>' if img else ""))
