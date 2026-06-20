"""Carousel renderer — turns a JSON content spec into publish-ready, on-brand slides.

A spec-driven rendering engine: content lives in JSON, styling lives here.
- A palette system themes a whole carousel by name (cream, navy, forest, terracotta, ...).
- Reusable layouts: cover, business + bar chart, stat cards, bullet lists, dark closer.
- Variable-font handling (Playfair Display), letter-spaced mono labels, italic accents.

Usage:  python carousel.py examples/specs/example-doorlichting.json [more.json ...]
Output: <spec-slug>/slide01.png ... slideNN.png  (1080x1080 PNG)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W = H = 1080
M = 78  # marge links/rechts

# paletten: elk bepaalt licht-vlak (bg/ink/...) en donker-vlak (dark*).
PALETTES = {
    # standaard doorlichting-stijl: crème #f2efe6 + groen #1a3d2b (exacte merkkleuren)
    "doorlichting": {
        "CREAM": (242, 239, 230), "GRID": (228, 224, 212), "GREEN": (26, 61, 43),
        "BODY": (52, 70, 60), "GREY": (122, 130, 120), "CARD": (235, 232, 222),
        "CARD_BORDER": (214, 210, 196), "TRACK": (216, 212, 198),
        "DARK": (26, 61, 43), "DARK_GRID": (40, 78, 58),
        "CREAM_TXT": (242, 239, 230), "CREAM_SOFT": (214, 213, 198),
    },
    # warm terracotta op zand — uitnodigend, contrast met navy/groen
    "klei": {
        "CREAM": (244, 237, 228), "GRID": (233, 222, 209), "GREEN": (171, 78, 51),
        "BODY": (96, 70, 58), "GREY": (155, 134, 120), "CARD": (238, 228, 215),
        "CARD_BORDER": (222, 208, 191), "TRACK": (224, 210, 194),
        "DARK": (74, 38, 28), "DARK_GRID": (96, 54, 41),
        "CREAM_TXT": (245, 236, 225), "CREAM_SOFT": (223, 205, 191),
    },
    # warm mosterd/oker op crème — premium, warm
    "oker": {
        "CREAM": (243, 238, 226), "GRID": (230, 223, 205), "GREEN": (158, 116, 38),
        "BODY": (86, 74, 50), "GREY": (150, 138, 110), "CARD": (237, 230, 213),
        "CARD_BORDER": (221, 211, 187), "TRACK": (223, 213, 189),
        "DARK": (44, 38, 24), "DARK_GRID": (66, 58, 38),
        "CREAM_TXT": (244, 238, 224), "CREAM_SOFT": (220, 211, 186),
    },
    # houtskool op warm wit — minimaal, neutraal, botst met niets
    "inkt": {
        "CREAM": (240, 238, 232), "GRID": (226, 223, 215), "GREEN": (34, 33, 31),
        "BODY": (70, 68, 64), "GREY": (140, 136, 128), "CARD": (233, 230, 222),
        "CARD_BORDER": (217, 213, 204), "TRACK": (219, 215, 206),
        "DARK": (26, 25, 23), "DARK_GRID": (44, 42, 39),
        "CREAM_TXT": (242, 240, 233), "CREAM_SOFT": (200, 197, 189),
    },
    # MAANDAG Weekstart — marineblauw #0e1e35
    "weekstart": {
        "CREAM": (14, 30, 53), "GRID": (28, 46, 72), "GREEN": (232, 240, 248),
        "BODY": (150, 180, 212), "GREY": (108, 140, 176), "CARD": (22, 40, 66),
        "CARD_BORDER": (40, 62, 94), "TRACK": (34, 54, 84),
        "DARK": (26, 61, 43), "DARK_GRID": (40, 78, 58),
        "CREAM_TXT": (242, 239, 230), "CREAM_SOFT": (198, 214, 204),
        "POS": (74, 154, 106), "NEG": (170, 86, 86),
    },
    # WOENSDAG Inzicht — bosgroen #1a2e1a, gouden cursief-accent
    "inzicht": {
        "CREAM": (26, 46, 26), "GRID": (38, 62, 38), "GREEN": (232, 245, 232),
        "BODY": (124, 174, 124), "GREY": (110, 150, 110), "CARD": (34, 56, 34),
        "CARD_BORDER": (54, 82, 54), "TRACK": (48, 74, 48),
        "DARK": (26, 61, 43), "DARK_GRID": (40, 78, 58),
        "CREAM_TXT": (242, 239, 230), "CREAM_SOFT": (214, 213, 198),
        "ACCENT": (208, 188, 116), "POS": (120, 200, 120), "NEG": (210, 120, 120),
    },
    # STANDOFF (vergelijking) — crème zoals doorlichting, terracotta winnaar-accent
    "standoff": {
        "CREAM": (242, 239, 230), "GRID": (228, 224, 212), "GREEN": (26, 61, 43),
        "BODY": (52, 70, 60), "GREY": (122, 130, 120), "CARD": (235, 232, 222),
        "CARD_BORDER": (214, 210, 196), "TRACK": (216, 212, 198),
        "DARK": (26, 61, 43), "DARK_GRID": (40, 78, 58),
        "CREAM_TXT": (242, 239, 230), "CREAM_SOFT": (214, 213, 198),
        "ACCENT": (171, 78, 51),
    },
}

CREAM = GRID = GREEN = BODY = GREY = CARD = CARD_BORDER = TRACK = None
DARK = DARK_GRID = CREAM_TXT = CREAM_SOFT = POS = NEG = ACCENT = None


def apply_palette(name: str):
    g = globals()
    merged = {"POS": (74, 154, 106), "NEG": (154, 74, 74)}
    merged.update(PALETTES.get(name, PALETTES["doorlichting"]))
    merged.setdefault("ACCENT", merged["GREEN"])  # accent = hoofdkleur tenzij apart gezet
    for k, v in merged.items():
        g[k] = v


apply_palette("doorlichting")

FD = Path(__file__).parent.parent / "fonts"  # echte merkfonts (OFL, Google Fonts)


def _pf(file: str, size: int, variation: str) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FD / file), size)
    f.set_variation_by_name(variation)
    return f


SERIF = lambda s: _pf("PlayfairDisplay.ttf", s, "Black")          # Playfair Display Black
SERIF_I = lambda s: _pf("PlayfairDisplay-Italic.ttf", s, "Black Italic")
MONO = lambda s: ImageFont.truetype(str(FD / "DMMono-Medium.ttf"), s)
SANS = lambda s: ImageFont.truetype(str(FD / "Lato-Regular.ttf"), s)
SANS_B = lambda s: ImageFont.truetype(str(FD / "Lato-Bold.ttf"), s)
SANS_I = lambda s: ImageFont.truetype(str(FD / "Lato-Italic.ttf"), s)


def new_page(dark: bool = False) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), DARK if dark else CREAM)
    d = ImageDraw.Draw(img, "RGBA")
    g = DARK_GRID if dark else GRID
    for x in range(0, W + 1, 72):
        d.line([(x, 0), (x, H)], fill=g, width=1)
    for y in range(0, H + 1, 72):
        d.line([(0, y), (W, y)], fill=g, width=1)
    return img, d


def spaced(d: ImageDraw.ImageDraw, xy, text, fnt, fill, tracking=8) -> float:
    """Letterspaced tekst; geeft eindbreedte terug."""
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=fnt, fill=fill)
        x += d.textlength(ch, font=fnt) + tracking
    return x - tracking - xy[0]


def spaced_w(d, text, fnt, tracking=8) -> float:
    return sum(d.textlength(c, font=fnt) for c in text) + tracking * (len(text) - 1)


def label(d, text, dark=False, y=92):
    col = CREAM_SOFT if dark else GREEN
    d.ellipse([M, y + 10, M + 11, y + 21], fill=col)
    spaced(d, (M + 26, y), text.upper(), MONO(25), col, tracking=9)


TOTAL = 6


def footer(d, page_no, dark=False):
    col = CREAM_SOFT if dark else GREEN
    d.line([(M, 980), (W - M, 980)], fill=(DARK_GRID if dark else TRACK), width=2)
    spaced(d, (M, 1003), "@BELEGGENMETBASTIAAN", MONO(25), col, tracking=7)
    txt = f"0{page_no} / 0{TOTAL}"
    w = spaced_w(d, txt, MONO(25), 7)
    spaced(d, (W - M - w, 1003), txt, MONO(25), col, tracking=7)


def parse_rich(text):
    """'foo *bar* baz' -> [(seg, italic_bool)]"""
    out = []
    for part in re.split(r"(\*[^*]+\*)", text):
        if not part:
            continue
        if part.startswith("*") and part.endswith("*"):
            out.append((part[1:-1], True))
        else:
            out.append((part, False))
    return out


def headline(d, lines, y, size=92, dark=False, lh=1.18):
    col = CREAM_TXT if dark else GREEN
    acc = CREAM_TXT if dark else ACCENT
    for line in lines:
        x = M
        for seg, italic in parse_rich(line):
            fnt = SERIF_I(size) if italic else SERIF(size)
            d.text((x, y), seg, font=fnt, fill=acc if italic else col)
            x += d.textlength(seg, font=fnt)
        y += int(size * lh)
    return y


def rich_para(d, x, y, width, segments, size=33, lh=1.5, dark=False):
    """segments: list of (text, 'b'|'r'|'i'); woord-wrap met gemengde fonts."""
    palette = {"b": (CREAM_TXT if dark else GREEN), "r": (CREAM_SOFT if dark else BODY),
               "i": (CREAM_SOFT if dark else GREY)}
    fonts = {"b": SANS_B(size), "r": SANS(size), "i": SANS_I(size)}
    cx, cy = x, y
    line_h = int(size * lh)
    for text, style in segments:
        fnt, col = fonts[style], palette[style]
        for word in re.split(r"(\s+)", text):
            if not word:
                continue
            wlen = d.textlength(word, font=fnt)
            if cx + wlen > x + width and not word.isspace():
                cx, cy = x, cy + line_h
            if word.isspace() and cx == x:
                continue
            d.text((cx, cy), word, font=fnt, fill=col)
            cx += wlen
    return cy + line_h


def watermark(img, text):
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    fnt = SERIF_I(360)
    tw = d.textlength(text, font=fnt)
    d.text((W - tw + 60, H - 480), text, font=fnt, fill=GREEN + (20,))
    img.alpha_composite(over)


def pills(d, rows, y):
    fnt = MONO(24)
    for row in rows:
        x = M
        for txt in row:
            txt = txt.upper()
            tw = spaced_w(d, txt, fnt, 6)
            w = tw + 56
            d.rounded_rectangle([x, y, x + w, y + 52], radius=26,
                                outline=CARD_BORDER, width=2, fill=CARD)
            spaced(d, (x + 28, y + 13), txt, fnt, GREEN, tracking=6)
            x += w + 18
        y += 70
    return y


# ---------- slide-layouts ----------

def slide_cover(s):
    img, d = new_page()
    img = img.convert("RGBA")
    watermark(img, s["watermark"])
    d = ImageDraw.Draw(img, "RGBA")
    label(d, s["label"])
    y = headline(d, s["headline"], 168, size=s.get("hsize", 92))
    d.line([(M, y + 16), (M + 64, y + 16)], fill=GREEN, width=4)
    y = rich_para(d, M, y + 52, 880, [(s["body"], "r")])
    pills(d, s["pills"], 790)
    footer(d, 1)
    return img.convert("RGB")


def slide_bedrijf(s):
    img, d = new_page()
    label(d, s["label"])
    y = headline(d, s["headline"], 160, size=84)
    y += 28
    for p in s["paras"]:
        y = rich_para(d, M, y, 905, [(p, "r")]) + 14
    # staafdiagram-blok (onder-uitgelijnd zodat het nooit de footer raakt)
    bars = s["chart"]["bars"]
    by = 906 - (len(bars) - 1) * 58
    spaced(d, (M, by - 44), s["chart"]["title"].upper(), MONO(21), GREY, tracking=7)
    for name, value, frac in bars:
        d.text((M, by - 6), name, font=SANS_B(29), fill=GREEN)
        track_x, track_w = 400, 430
        d.rounded_rectangle([track_x, by + 4, track_x + track_w, by + 18], radius=7, fill=TRACK)
        d.rounded_rectangle([track_x, by + 4, track_x + int(track_w * frac), by + 18], radius=7, fill=GREEN)
        vw = d.textlength(value, font=SANS_B(27))
        d.text((W - M - vw, by - 4), value, font=SANS_B(27), fill=GREEN)
        by += 58
    footer(d, 2)
    return img


def slide_cijfers(s):
    img, d = new_page()
    label(d, s["label"])
    y = headline(d, s["headline"], 160, size=84)
    y += 28
    for p in s["paras"]:
        y = rich_para(d, M, y, 905, [(p, "r")]) + 14
    # stat-kaarten
    cw_, gap, cy = 296, 18, 776
    x = M
    for value, lab in s["cards"]:
        d.rounded_rectangle([x, cy, x + cw_, cy + 150], radius=10,
                            fill=CARD, outline=CARD_BORDER, width=2)
        d.text((x + 26, cy + 22), value, font=SERIF(62), fill=GREEN)
        spaced(d, (x + 26, cy + 106), lab.upper(), MONO(20), GREY, tracking=4)
        x += cw_ + gap
    footer(d, 3)
    return img


def slide_bullets(s, page_no):
    img, d = new_page()
    label(d, s["label"])
    y = headline(d, s["headline"], 152, size=76, lh=1.16)
    y += 20
    y = rich_para(d, M, y, 905, [(s["intro"], "r")], size=31, lh=1.4) + 8
    for lead, rest in s["bullets"]:
        d.ellipse([M + 2, y + 15, M + 12, y + 25], fill=GREEN)
        y = rich_para(d, M + 36, y, 880, [(lead + " ", "b"), (rest, "r")], size=30, lh=1.38) + 16
    footer(d, page_no)
    return img


def slide_conclusie(s, page_no=6):
    img, d = new_page(dark=True)
    label(d, s["label"], dark=True)
    y = headline(d, s["headline"], s.get("htop", 200), size=s.get("hsize", 96),
                 dark=True, lh=s.get("hlh", 1.18))
    y += s.get("hgap", 40)
    for p in s["paras"]:
        y = rich_para(d, M, y, 905, [(p, "r")], size=s.get("bsize", 33),
                      lh=s.get("blh", 1.5), dark=True) + 14
    y += 10
    d.text((M, y), s["disclaimer"], font=SANS_I(27), fill=CREAM_SOFT)
    footer(d, page_no, dark=True)
    return img


def _wrapped(d, x, y, w, text, fnt_n, fnt_a, col_n, col_a, line_h):
    """Woord-wrap met *accent*-ondersteuning; geeft eind-y terug."""
    cx, cy = x, y
    for seg, acc in parse_rich(text):
        fnt, col = (fnt_a, col_a) if acc else (fnt_n, col_n)
        for word in re.split(r"(\s+)", seg):
            if not word:
                continue
            wlen = d.textlength(word, font=fnt)
            if cx + wlen > x + w and not word.isspace():
                cx, cy = x, cy + line_h
            if word.isspace() and cx == x:
                continue
            d.text((cx, cy), word, font=fnt, fill=col)
            cx += wlen
    return cy + line_h


def slide_compare(s, page_no):
    """Twee-koloms vergelijking (bv. Nu vs. Straks). Herbruikbaar voor X vs Y."""
    img, d = new_page()
    label(d, s["label"])
    y = headline(d, s["headline"], 150, size=s.get("hsize", 58), lh=1.12)
    y += 30
    gap = 44
    colw = int((W - 2 * M - gap) / 2)
    cols = [(M, s["left"]), (M + colw + gap, s["right"])]
    d.line([(M + colw + gap // 2, y + 6), (M + colw + gap // 2, 900)], fill=CARD_BORDER, width=2)
    for cx, col in cols:
        cy = y
        spaced(d, (cx, cy), col["label"].upper(), MONO(23), ACCENT, tracking=5)
        cy += 46
        d.line([(cx, cy), (cx + colw - 12, cy)], fill=CARD_BORDER, width=2)
        cy += 22
        for item in col["items"]:
            cy = _wrapped(d, cx, cy, colw - 12, item,
                          SANS(27), SANS_B(27), GREEN, ACCENT, int(27 * 1.32)) + 12
    for cx, col in cols:
        if col.get("note"):
            _wrapped(d, cx, 905, colw - 12, col["note"],
                     SANS(17), SANS(17), GREY, GREY, int(17 * 1.3))
    footer(d, page_no)
    return img


def slide_text(s, page_no, dark=False, disclaimer=False):
    """Generiek tekstvlak: label + kop + alinea's. Voor maandag s3/s4 en woensdag s2/s3."""
    img, d = new_page(dark=dark)
    label(d, s["label"], dark=dark)
    y = headline(d, s["headline"], 158, size=78, dark=dark, lh=1.16)
    y += 26
    for p in s["paras"]:
        y = rich_para(d, M, y, 905, [(p, "r")], size=32, lh=1.5, dark=dark) + 16
    if disclaimer and s.get("disclaimer"):
        d.text((M, 900), s["disclaimer"], font=SANS_I(27), fill=(CREAM_SOFT if dark else GREY))
    footer(d, page_no, dark=dark)
    return img


def slide_ma_opener(s):
    """Maandag slide 1: kop + groot hero-getal."""
    img, d = new_page()
    img = img.convert("RGBA")
    if s.get("watermark"):
        watermark(img, s["watermark"])
    d = ImageDraw.Draw(img, "RGBA")
    label(d, s["label"])
    headline(d, s["headline"], 150, size=74, lh=1.16)
    hero = s["hero"]
    hcol = POS if not hero.strip().startswith("-") else NEG
    d.text((M, 760), hero, font=SERIF(116), fill=hcol)
    spaced(d, (M + 4, 892), s["hero_label"].upper(), MONO(25), GREY, tracking=6)
    footer(d, 1)
    return img.convert("RGB")


def slide_ma_posities(s):
    """Maandag slide 2: posities met gewichtsbalk + rendement (groen/rood)."""
    img, d = new_page()
    label(d, s["label"])
    headline(d, s["headline"], 150, size=72, lh=1.14)
    d.text((M, 322), s.get("sub", ""), font=SANS_I(26), fill=GREY)
    rows = s["rows"]
    maxw = max(r[1] for r in rows) or 1
    y = 392
    step = (910 - y) / len(rows)
    bx, bw = 300, 430
    for ticker, weight, ret in rows:
        d.text((M, y), ticker, font=SANS_B(31), fill=GREEN)
        d.rounded_rectangle([bx, y + 12, bx + bw, y + 26], radius=7, fill=TRACK)
        d.rounded_rectangle([bx, y + 12, bx + int(bw * weight / maxw), y + 26], radius=7, fill=GREEN)
        col = POS if not str(ret).strip().startswith("-") else NEG
        rt = str(ret)
        rw = d.textlength(rt, font=SANS_B(30))
        d.text((W - M - rw, y), rt, font=SANS_B(30), fill=col)
        y += step
    footer(d, 2)
    return img


def slide_iz_hook(s):
    """Woensdag slide 1: alleen een grote hook-kop."""
    img, d = new_page()
    label(d, s["label"])
    th = len(s["headline"]) * int(92 * 1.16)
    headline(d, s["headline"], max(168, (H - th) // 2 - 40), size=92, lh=1.16)
    footer(d, 1)
    return img


def render(spec_path: Path):
    global TOTAL
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    apply_palette(spec.get("palette", "doorlichting"))
    out = spec_path.parent.parent / spec["slug"]
    out.mkdir(parents=True, exist_ok=True)
    kind = spec.get("kind")
    if kind == "welcome":
        TOTAL = 5
        pages = [
            slide_cover(spec["s1"]),
            slide_bullets(spec["s2"], 2),
            slide_bullets(spec["s3"], 3),
            slide_bullets(spec["s4"], 4),
            slide_conclusie(spec["s6"], 5),
        ]
    elif kind == "weekstart":
        TOTAL = 5
        pages = [
            slide_ma_opener(spec["s1"]),
            slide_ma_posities(spec["s2"]),
            slide_text(spec["s3"], 3),
            slide_text(spec["s4"], 4),
            slide_conclusie(spec["s5"], 5),
        ]
    elif kind == "inzicht":
        TOTAL = 3
        pages = [
            slide_iz_hook(spec["s1"]),
            slide_text(spec["s2"], 2),
            slide_text(spec["s3"], 3, disclaimer=True),
        ]
    elif kind == "inzicht-compare":
        TOTAL = 3
        pages = [
            slide_iz_hook(spec["s1"]),
            slide_compare(spec["s2"], 2),
            slide_conclusie(spec["s3"], 3),
        ]
    elif kind == "standoff":
        TOTAL = 4
        pages = [
            slide_cover(spec["s1"]),
            slide_compare(spec["s2"], 2),
            slide_compare(spec["s3"], 3),
            slide_conclusie(spec["s4"], 4),
        ]
    else:
        TOTAL = 6
        pages = [
            slide_cover(spec["s1"]),
            slide_bedrijf(spec["s2"]),
            slide_cijfers(spec["s3"]),
            slide_bullets(spec["s4"], 4),
            slide_bullets(spec["s5"], 5),
            slide_conclusie(spec["s6"], 6),
        ]
    for i, page in enumerate(pages, 1):
        page.save(out / f"slide0{i}.png")
    print(f"ok -> {out}")


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        render(Path(arg))
