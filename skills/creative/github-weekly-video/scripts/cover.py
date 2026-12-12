# -*- coding: utf-8 -*-
"""生成双版封面：视频号版（带账号行）与通用版（不带账号行），各出 3:4 和 9:16。

用法：
  python cover.py <项目目录> [--account AI爱研究666] [--avatar <头像路径>]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

SKILL = Path(__file__).resolve().parent.parent

INK = (13, 15, 12)
PAPER = (244, 243, 238)
GREEN = (184, 242, 106)
AMBER = (246, 199, 104)

BOLD = "C:/Windows/Fonts/msyhbd.ttc"
REG = "C:/Windows/Fonts/msyh.ttc"
MONO_B = "C:/Windows/Fonts/consolab.ttf"


def f(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def blob(size, cx, cy, r, color, alpha):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (alpha,))
    return layer.filter(ImageFilter.GaussianBlur(r // 4))


def money(n: int) -> str:
    return f"{n:,}"


def circle_avatar(path: Path, size: int) -> Image.Image:
    src = Image.open(path).convert("RGBA")
    src = ImageOps.fit(src, (size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(src, (0, 0), mask)
    return out


def make(W: int, H: int, path: Path, props: dict, account: str, avatar: Path | None,
         with_account: bool) -> Path:
    img = Image.new("RGB", (W, H), PAPER)
    img = Image.alpha_composite(img.convert("RGBA"), blob((W, H), int(W * 0.12), int(H * 0.10), int(W * 0.52), GREEN, 120))
    img = Image.alpha_composite(img, blob((W, H), int(W * 0.96), int(H * 0.46), int(W * 0.42), AMBER, 78))
    img = Image.alpha_composite(img, blob((W, H), int(W * 0.22), int(H * 1.02), int(W * 0.40), (143, 211, 255), 60))
    img = img.convert("RGB")
    d = ImageDraw.Draw(img)

    pad = int(W * 0.066)
    # 顶栏
    tag = "GitHub 周榜"
    ft = f(BOLD, int(W * 0.030))
    tw = d.textlength(tag, font=ft)
    ph = int(W * 0.070)
    d.rounded_rectangle([pad, int(H * 0.052), pad + tw + int(W * 0.085), int(H * 0.052) + ph],
                        radius=ph // 2, fill=INK)
    d.ellipse([pad + int(W * 0.022), int(H * 0.052) + ph // 2 - int(W * 0.007),
               pad + int(W * 0.022) + int(W * 0.014), int(H * 0.052) + ph // 2 + int(W * 0.007)], fill=GREEN)
    d.text((pad + int(W * 0.046), int(H * 0.052) + ph // 2), tag, font=ft, fill=PAPER, anchor="lm")

    wk = props["week"]
    fw = f(MONO_B, int(W * 0.026))
    ww = d.textlength(wk, font=fw)
    x0 = pad + tw + int(W * 0.105)
    d.rounded_rectangle([x0, int(H * 0.0535), x0 + ww + int(W * 0.042), int(H * 0.0535) + int(ph * 0.86)],
                        radius=ph // 2, fill=(232, 231, 224))
    d.text((x0 + int(W * 0.021), int(H * 0.0535) + int(ph * 0.43)), wk, font=fw, fill=(90, 92, 86), anchor="lm")

    # 账号行（仅视频号版）
    if with_account:
        ay = int(H * 0.130)
        ar = int(W * 0.036)
        acx = pad + ar
        if avatar and avatar.exists():
            ad = ar * 2
            av = circle_avatar(avatar, ad)
            img.paste(av, (acx - ar, ay), av)
            d.ellipse([acx - ar, ay, acx + ar, ay + ad], outline=INK, width=max(3, int(W * 0.0035)))
        else:
            d.ellipse([acx - ar, ay, acx + ar, ay + ar * 2], fill=INK)
            d.text((acx, ay + ar), "AI", font=f(MONO_B, int(W * 0.030)), fill=GREEN, anchor="mm")
        d.text((acx + ar + int(W * 0.020), ay + ar), account, font=f(BOLD, int(W * 0.040)),
               fill=INK, anchor="lm")
        vw = d.textlength(account, font=f(BOLD, int(W * 0.040)))
        d.text((acx + ar + int(W * 0.020) + int(vw) + int(W * 0.018), ay + ar),
               "视频号", font=f(REG, int(W * 0.024)), fill=(140, 142, 134), anchor="lm")

    # 主标题
    y = int(H * 0.225)
    d.text((pad, y), "WEEKLY", font=f(MONO_B, int(W * 0.036)), fill=(150, 152, 144))
    y += int(W * 0.062)
    fs = int(W * 0.132)
    ttl = "一周 GitHub · 掘金"
    while d.textlength(ttl, font=f(BOLD, fs)) > W - 2 * pad and fs > 40:
        fs -= 2
    d.text((pad, y), ttl, font=f(BOLD, fs), fill=INK)
    y += int(fs * 1.28)
    sub = "最火开源项目盘点"
    fs2 = int(W * 0.062)
    tw2 = d.textlength(sub, font=f(BOLD, fs2))
    d.rounded_rectangle([pad, y, pad + tw2 + int(W * 0.062), y + int(fs2 * 1.62)], radius=int(W * 0.014), fill=GREEN)
    d.text((pad + int(W * 0.031), y + int(fs2 * 0.81)), sub, font=f(BOLD, fs2), fill=INK, anchor="lm")
    y += int(fs2 * 2.1)

    # 三个项目
    for c in props["cards"]:
        row_h = int(H * 0.098)
        d.rounded_rectangle([pad, y, W - pad, y + row_h], radius=int(W * 0.018), fill=(255, 255, 255))
        d.text((pad + int(W * 0.028), y + row_h // 2), f"{c['rank']:02d}",
               font=f(MONO_B, int(W * 0.032)), fill=(176, 178, 170), anchor="lm")
        name = c["name"]
        nf = int(W * 0.050) if len(name) <= 12 else int(W * 0.038)
        d.text((pad + int(W * 0.098), y + row_h // 2), name, font=f(MONO_B, nf), fill=INK, anchor="lm")
        star = f"+{money(c['weekly'])}"
        d.text((W - pad - int(W * 0.028), y + row_h // 2), star,
               font=f(MONO_B, int(W * 0.030)), fill=(70, 120, 20), anchor="rm")
        y += row_h + int(H * 0.014)

    # 竖版补一个关注引导块，避免下半部留白
    if H > W * 1.5:
        cy = y + int(H * 0.030)
        ch = int(H * 0.108)
        d.rounded_rectangle([pad, cy, W - pad, cy + ch], radius=int(W * 0.020), fill=INK)
        d.text((W // 2, cy + ch // 2), "关注 · 每周一更",
               font=f(BOLD, int(W * 0.056)), fill=PAPER, anchor="mm")

    # 底部
    if H > W * 1.5:
        foot, right = "AI · 开源 · Agent", "github.com/trending"
    else:
        foot, right = "每周一更", "AI · 开源"
    d.text((pad, H - int(H * 0.062)), foot, font=f(REG, int(W * 0.030)), fill=(120, 122, 114))
    d.text((W - pad, H - int(H * 0.062)), right, font=f(MONO_B, int(W * 0.028)),
           fill=(120, 122, 114), anchor="ra")

    img.save(path, quality=95)
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("proj")
    ap.add_argument("--account", default="AI爱研究666")
    ap.add_argument("--avatar", default="")
    ap.add_argument("--sheet-only", action="store_true", help="只重拼对比图，不重画封面")
    args = ap.parse_args()

    proj = Path(args.proj).resolve()
    props = json.loads((proj / "bespoke" / "props.json").read_text(encoding="utf-8"))
    out = proj / "covers"
    out.mkdir(exist_ok=True)

    if args.avatar:
        avatar = Path(args.avatar)
    elif (out / "avatar_src.png").exists():
        avatar = out / "avatar_src.png"
    else:
        avatar = SKILL / "assets" / "avatar.png"

    jobs = [
        (1080, 1440, out / "cover_3x4.jpg", True),
        (1080, 1440, out / "cover_3x4_generic.jpg", False),
        (1080, 1920, out / "cover_9x16.jpg", True),
        (1080, 1920, out / "cover_9x16_generic.jpg", False),
    ]
    tiles, labels = [], []
    for W, H, path, wa in jobs:
        if not args.sheet_only:
            make(W, H, path, props, args.account, avatar, wa)
            print(path.name, path.stat().st_size // 1024, "KB")
        tiles.append(path)
        labels.append(f"{'3:4' if H < W * 1.5 else '9:16'} {'视频号' if wa else '通用'}")
        print(path.name, path.stat().st_size // 1024, "KB")

    # 四联对比图
    TH = 700
    ims = [Image.open(t) for t in tiles]
    widths = [int(im.width * TH / im.height) for im in ims]
    sheet = Image.new("RGB", (sum(widths) + 50, TH + 34), (18, 18, 20))
    d = ImageDraw.Draw(sheet)
    lf = f(REG, 18)
    x = 10
    for im, w, lb in zip(ims, widths, labels):
        sheet.paste(im.resize((w, TH), Image.LANCZOS), (x, 8))
        d.text((x + 6, TH + 10), lb, fill=(210, 220, 210), font=lf)
        x += w + 10
    sheet.save(out / "cover_sheet.jpg", quality=90)
    print("sheet", sheet.size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
