"""Story-templates voor @beleggenmetbastiaan (1080x1920).

Brug tussen carrousels en reels: donkergroene grond + grid + Playfair (carrousel-DNA)
met mint-accent (reel-DNA). Laat een 'sticker-zone' open voor de native IG-sticker
(poll/quiz/vragen). Tekst blijft binnen de IG-veilige zone (boven ~230, onder ~1700 vrij).

Gebruik: python stories.py specs\stories-wk6.json
Output:  stories/<slug>.png
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw

import carousel as c  # hergebruik de merkfonts

W, H = 1080, 1920
M = 96

BG = (26, 61, 43)          # #1a3d2b donkergroen (carrousel-conclusiekleur)
BG_DARK = (18, 20, 18)     # bijna-zwart voor 'breaking/observatie'
GRID = (40, 78, 58)
GRID_DARK = (40, 42, 40)
TEXT = (242, 239, 230)     # crème
ACCENT = (110, 231, 183)   # mint (reel-accent)
GREY = (150, 182, 165)
CARD = (34, 72, 54)
CARDB = (64, 104, 80)

SERIF, SERIF_I = c.SERIF, c.SERIF_I
MONO, SANS, SANS_I = c.MONO, c.SANS, c.SANS_I


def new_page(dark=False):
    img = Image.new("RGB", (W, H), BG_DARK if dark else BG)
    d = ImageDraw.Draw(img, "RGBA")
    g = GRID_DARK if dark else GRID
    for x in range(0, W + 1, 72):
        d.line([(x, 0), (x, H)], fill=g, width=1)
    for y in range(0, H + 1, 72):
        d.line([(0, y), (W, y)], fill=g, width=1)
    return img, d


def spaced(d, xy, text, fnt, fill, tr=9):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=fnt, fill=fill)
        x += d.textlength(ch, font=fnt) + tr
    return x


def wrap(d, text, fnt, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=fnt) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def parse_rich(text):
    out = []
    for part in re.split(r"(\*[^*]+\*)", text):
        if not part:
            continue
        out.append((part[1:-1], True) if part.startswith("*") else (part, False))
    return out


def hook(d, text, y, size=104, maxw=900):
    """Playfair-kop met mint-cursief accenten; accent-bewuste woord-wrap."""
    fR, fI = SERIF(size), SERIF_I(size)
    words = []
    for seg, ital in parse_rich(text):
        for w in re.split(r"(\s+)", seg):
            if w:
                words.append((w, ital))
    lines, cur, curw = [], [], 0
    for w, ital in words:
        f = fI if ital else fR
        ww = d.textlength(w, font=f)
        if w.isspace():
            if cur:
                cur.append((w, ital))
                curw += ww
            continue
        if curw + ww > maxw and cur:
            lines.append(cur)
            cur, curw = [], 0
        cur.append((w, ital))
        curw += ww
    if cur:
        lines.append(cur)
    lh = int(size * 1.16)
    for line in lines:
        x = M
        for w, ital in line:
            f = fI if ital else fR
            d.text((x, y), w, font=f, fill=ACCENT if ital else TEXT)
            x += d.textlength(w, font=f)
        y += lh
    return y


def label(d, text, color=ACCENT):
    d.ellipse([M, 250, M + 13, 263], fill=color)
    spaced(d, (M + 30, 246), text.upper(), MONO(28), color, tr=10)


def footer(d):
    d.line([(M, 1648), (W - M, 1648)], fill=CARDB, width=2)
    spaced(d, (M, 1672), "@BELEGGENMETBASTIAAN", MONO(27), TEXT, tr=7)
    d.text((M, 1716), "Mijn kijk. Geen advies.", font=SANS_I(30), fill=GREY)


def sticker_zone(d, hint, top=980, h=300):
    """Subtiele kaart waar de native IG-sticker overheen komt."""
    d.rounded_rectangle([M, top, W - M, top + h], radius=28,
                        fill=CARD + (90,), outline=CARDB, width=3)
    f = MONO(27)
    tr = 5
    tw = sum(d.textlength(ch, font=f) for ch in hint) + tr * (len(hint) - 1)
    spaced(d, ((W - tw) / 2, top + h / 2 - 16), hint, f, GREY, tr=tr)


def render_story(s):
    dark = s.get("type") == "observatie"
    img, d = new_page(dark=dark)
    label(d, s["label"], color=(ACCENT if not dark else (210, 120, 120)))
    y = hook(d, s["hook"], 360, size=s.get("size", 100))
    if dark:
        # observatie/breaking: statement + slot, geen sticker
        d.text((M, 1560), "Mijn kijk. Geen advies.", font=SANS_I(34), fill=GREY)
        spaced(d, (M, 1672), "@BELEGGENMETBASTIAAN", MONO(27), TEXT, tr=7)
    else:
        sticker_zone(d, s["hint"], top=max(y + 80, 980))
        footer(d)
    return img


def main():
    for arg in sys.argv[1:]:
        spec = json.loads(Path(arg).read_text(encoding="utf-8"))
        out = Path(__file__).parent / "stories"
        out.mkdir(exist_ok=True)
        for item in spec["stories"]:
            render_story(item).save(out / f"{item['slug']}.png")
            print("ok", item["slug"])


if __name__ == "__main__":
    main()
