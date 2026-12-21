"""Say This Instead, brand spec v1 (Jacob, Dec 12, 2026). Carousels (8 slides, 1080x1350), the REPLY ALL
alternate, TikTok 1080x1920 versions, reels (1080x1920, 12 to 20 s) and the section 14 quality gate.

Fonts: Anton, DM Serif Display, Inter only, loaded by path from fonts/. A missing font fails the render.
Colors: only the palette below.
Signature on every carousel and reel: the red-pen strike through the bad line and the yellow highlighter swipe
behind the better line.
"""
import json, os, re, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONTS = os.path.join(ROOT, "fonts")

INK, INK_2 = (0x12, 0x14, 0x17), (0x1C, 0x1F, 0x24)
PAPER, TEXT, TEXT_2 = (0xF5, 0xF0, 0xE6), (0x16, 0x18, 0x1C), (0x5E, 0x5A, 0x53)
HIGHLIGHT, REDPEN, STRIKE_GRAY = (0xFF, 0xC8, 0x3D), (0xE0, 0x45, 0x3A), (0x8E, 0x8A, 0x82)
CREAM, WHITE = (0xF5, 0xF0, 0xE6), (0xFF, 0xFF, 0xFF)
PALETTE = {INK, INK_2, PAPER, TEXT, TEXT_2, HIGHLIGHT, REDPEN, STRIKE_GRAY, CREAM, WHITE}

FONT_FILES = {"anton": "Anton-Regular.ttf", "serif": "DMSerifDisplay-Regular.ttf",
              "serif_i": "DMSerifDisplay-Italic.ttf", "inter": "Inter-Regular.ttf", "inter_m": "Inter-Medium.ttf",
              "inter_sb": "Inter-SemiBold.ttf", "inter_b": "Inter-Bold.ttf"}
for _k, _f in FONT_FILES.items():
    if not os.path.exists(os.path.join(FONTS, _f)):
        raise SystemExit(f"Brand font missing: fonts/{_f}. Not rendering with a fallback font.")
_cache = {}


def F(name, size):
    k = (name, size)
    if k not in _cache:
        _cache[k] = ImageFont.truetype(os.path.join(FONTS, FONT_FILES[name]), size)
    return _cache[k]


W = 1080
X0, X1 = 90, 990
TAGLINE = "Save it. Send it. Say it."
HANDLE = "@saythis.instead"
LABELS = {"moment": "THE MOMENT", "dont": "DON'T SAY", "say": "SAY THIS INSTEAD", "push": "IF THEY PUSH BACK",
          "why": "WHY IT WORKS", "full": "THE FULL SCRIPT"}


class Canvas:
    """An image plus a record of every text box drawn, so the quality gate can check safe zones and word counts."""

    def __init__(self, img, zone):
        self.img, self.d, self.zone, self.boxes, self.words = img, ImageDraw.Draw(img), zone, [], 0

    def text(self, xy, s, font, fill, tracking=0.0, count=True, anchor="la"):
        s = smart(s)
        if "saythis.instead" in s.lower() or "@saythis" in s.lower():
            raise SystemExit("Brand rule: no SAYTHIS.INSTEAD mark or handle on any slide (Jacob, Dec 12)")
        x, y = xy
        if tracking:
            width = self.tracked_len(s, font, tracking)
            if anchor[0] == "m":
                x -= width / 2
            elif anchor[0] == "r":
                x -= width
            cx = x
            for ch in s:
                self.d.text((cx, y), ch, font=font, fill=fill, anchor="l" + anchor[1])
                cx += font.getlength(ch) + tracking * font.size
            box = (x, y - (font.size if anchor[1] in "sm" else 0), x + width, y + font.size)
        else:
            self.d.text((x, y), s, font=font, fill=fill, anchor=anchor)
            box = self.d.textbbox((x, y), s, font=font, anchor=anchor)
        self.boxes.append(box)
        if count:
            self.words += len(s.split())
        return box

    @staticmethod
    def tracked_len(s, font, tracking):
        return sum(font.getlength(ch) for ch in s) + tracking * font.size * max(0, len(s) - 1)


def smart(t):
    """Typographer's quotes for anything shown on a slide."""
    t = re.sub(r"(^|[\s(\[])'", "\\1\u2018", t)
    t = t.replace("'", "\u2019")
    t = re.sub(r'(^|[\s(\[])"', "\\1\u201c", t)
    return t.replace('"', "\u201d")


def wrap(text, font, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if font.getlength(t) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit(text, name, hi, lo, width, max_lines):
    for size in range(hi, lo - 1, -2):
        ls = wrap(text, F(name, size), width)
        if len(ls) <= max_lines and all(F(name, size).getlength(l) <= width for l in ls):
            return F(name, size), ls
    return F(name, lo), wrap(text, F(name, lo), width)


# No logo mark, handle, labels or slide counter anywhere on posts (Jacob, Dec 12: "it screams AI").


def grade(img):
    """Same dark, warm grade on every cover."""
    img = ImageEnhance.Brightness(img).enhance(0.82)
    img = ImageEnhance.Color(img).enhance(0.85)
    r, g, b = img.split()
    r = r.point(lambda v: min(255, int(v * 1.04)))
    b = b.point(lambda v: int(v * 0.90))
    return Image.merge("RGB", (r, g, b))


def cover_check(path):
    """Quality gate on the raw cover image: dark and warm. Returns a list of problems (empty = fine)."""
    im = Image.open(path).convert("RGB").resize((96, 120))
    px = list(im.getdata())
    lum = sum(0.299 * r + 0.587 * g + 0.114 * b for r, g, b in px) / len(px)
    warm = sum(r - b for r, g, b in px) / len(px)
    sat = sum(max(p) - min(p) for p in px) / len(px)
    errs = []
    if lum > 105:
        errs.append(f"cover too bright (mean {lum:.0f})")
    if warm < 6:
        errs.append(f"cover not warm (R-B {warm:.0f})")
    if sat > 95:
        errs.append(f"cover too saturated, may be cartoonish ({sat:.0f})")
    return errs


def _rng(s):
    import random
    return random.Random(sum(ord(ch) * (i + 1) for i, ch in enumerate(s)))


def grain(img, amount=5):
    """Fine monochrome paper grain, so flat colour reads like print."""
    import numpy as np
    a = np.asarray(img).astype(np.int16)
    n = np.random.default_rng(7).normal(0, amount, a.shape[:2]).astype(np.int16)[..., None]
    return Image.fromarray(np.clip(a + n, 0, 255).astype(np.uint8))


def pen_strike(d, x0, x1, y, seed, color=REDPEN, width=6):
    """A hand-drawn red pen stroke: slight slope, small wobble, rounded ends."""
    r = _rng(seed)
    slope = r.uniform(-4, 4)
    pts, x = [], x0
    while x < x1:
        t = (x - x0) / max(1, x1 - x0)
        pts.append((x, y + slope * (t - 0.5) + r.uniform(-1.4, 1.4)))
        x += 28
    pts.append((x1, y + slope * 0.5 + r.uniform(-1, 1)))
    d.line(pts, fill=color, width=width, joint="curve")
    d.line([(px, py + 1.5) for px, py in pts[1:-1]], fill=color, width=max(2, width // 2), joint="curve")
    e = width / 2
    for px, py in (pts[0], pts[-1]):
        d.ellipse([px - e, py - e, px + e, py + e], fill=color)


def strike_lines(c, x, y, lines, font, lh, color=STRIKE_GRAY):
    """Bad line: gray text with a hand-drawn red pen strike through the middle of every line."""
    xh = font.getbbox("x", anchor="ls")
    mid = (xh[1] + xh[3]) / 2
    for i, ln in enumerate(lines):
        yy = y + i * lh
        c.text((x, yy), ln, font, color, anchor="ls")
        w = font.getlength(smart(ln))
        pen_strike(c.d, x - 10, x + w + 10, yy + mid, ln, width=max(3, round(font.size / 11)))
    return y + len(lines) * lh


def swipe_lines(c, x, y, lines, font, lh, ink=TEXT, progress=1.0):
    """Better line: a real-looking highlighter pass behind each line (uneven ends, slight tilt), text on top."""
    from PIL import ImageChops
    layer = Image.new("RGB", c.img.size, (255, 255, 255))
    ld = ImageDraw.Draw(layer)
    s = font.size
    for i, ln in enumerate(lines):
        yy = y + i * lh
        w = font.getlength(smart(ln))
        r = _rng(ln)
        x0, x1 = x - 12 + r.uniform(-4, 3), x + w + 12 + r.uniform(0, 10)
        x1 = x0 + (x1 - x0) * progress
        if progress <= 0:
            continue
        top, bot = yy - 0.70 * s, yy + 0.20 * s
        tilt = r.uniform(-3, 3)
        poly = [(x0 + r.uniform(0, 5), top + tilt), (x1, top - tilt), (x1 + r.uniform(-4, 2), (top + bot) / 2),
                (x1 - r.uniform(0, 5), bot - tilt), (x0, bot + tilt), (x0 - r.uniform(0, 4), (top + bot) / 2)]
        ld.polygon(poly, fill=HIGHLIGHT)
    if c.img.mode == "RGB":
        c.img.paste(ImageChops.multiply(c.img, layer))
    else:  # transparent reel layers: paint the marker directly
        m = ImageChops.invert(layer.convert("L")).point(lambda v: 255 if v > 8 else 0)
        c.img.paste(Image.new("RGBA", c.img.size, HIGHLIGHT + (255,)), (0, 0), m)
    for i, ln in enumerate(lines):
        c.text((x, y + i * lh), ln, font, ink, anchor="ls")
    return y + len(lines) * lh


PROPER = {d.lower(): d for d in ("Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March "
                                  "April May June July August September October November December Christmas "
                                  "Thanksgiving Sam I I\u2019m I\u2019d I\u2019ll I\u2019ve").split()}


def sentence_case(t):
    """Sentence case for titles, keeping days, months, holidays, names and 'I' capitalised, and capitalising the
    first word of a sentence or of a quote."""
    t = smart(t).lower()
    out, cap = [], True
    for w in t.split(" "):
        m = re.match(r"^([\u2018\u201c(]*)(.*?)([.,?!:;\u2019\u201d)]*)$", w)
        pre, core, post = m.groups() if m else ("", w, "")
        base = core
        if base in PROPER:
            core = PROPER[base]
        elif re.search(r"\d", core):
            core = core.upper()
        if (cap or pre) and core:
            core = core[0].upper() + core[1:]
        cap = bool(re.search(r"[.?!]", post))
        out.append(pre + core + post)
    return " ".join(out)


# ---------------------------------------------------------------- cover

def cover(p, H, picture):
    """Gift-budget cover style (Jacob, Dec 13, restored): series label, big Anton ALL CAPS keyword in HIGHLIGHT
    (112 to 128 px), DM Serif subtitle, all centred and anchored to the bottom. No mark, no corner titles."""
    src = Image.open(picture).convert("RGB")
    s = max(W / src.width, H / src.height)
    src = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    left, top = (src.width - W) // 2, (src.height - H) // 2
    img = grade(src.crop((left, top, left + W, top + H)))
    g0 = 520 if H == 1350 else 860               # INK gradient: 0% at g0 to 88% at the bottom
    a = Image.new("L", (1, H), 0)
    for y in range(H):
        a.putpixel((0, y), 0 if y < g0 else int(255 * 0.88 * (y - g0) / (H - g0)))
    img = grain(Image.composite(Image.new("RGB", (W, H), INK), img, a.resize((W, H))), 3)
    c = Canvas(img, (X0, X1, 0, H) if H == 1350 else (X0, X1, 260, 1480))
    base = 1240 if H == 1350 else 1400           # baseline of the last title line
    if p.get("style") == "B":
        title = smart(p["story_title"])
        f, ls = fit(title, "anton", 84, 72, X1 - X0, 6)
        toks = title.split()
        flags = [False] * len(toks)
        for ph in p.get("highlight", []):
            pt = smart(ph).split()
            for i in range(len(toks) - len(pt) + 1):
                if toks[i:i + len(pt)] == pt:
                    for j in range(i, i + len(pt)):
                        flags[j] = True
        lh = int(f.size * 1.05)
        k = 0
        y = base - lh * (len(ls) - 1)
        title_top = y - f.size
        for i, ln in enumerate(ls):
            x = W / 2 - f.getlength(ln) / 2
            for w in ln.split():
                c.text((x, y + i * lh), w, f, HIGHLIGHT if flags[k] else WHITE, anchor="ls")
                k += 1
                x += f.getlength(w + " ")
    else:
        fs, ss = fit(p["subtitle"], "serif", 72, 60, X1 - X0, 2)
        sl = int(fs.size * 1.12)
        y = base - sl * (len(ss) - 1)
        for i, ln in enumerate(ss):
            c.text((W / 2, y + i * sl), ln, fs, WHITE, anchor="ms")
        fk, ks = fit(p["keyword"].upper(), "anton", 128, 112, X1 - X0, 3)
        kw = p["keyword"].upper()
        if kw.startswith("STOP SAYING ") and len(ks) > 1:   # Dec 21: keep the quoted phrase together on its own line
            rest = kw[len("STOP SAYING "):]
            for size in range(128, 99, -4):
                f2 = F("anton", size)
                if f2.getlength(rest) <= X1 - X0:
                    fk, ks = f2, ["STOP SAYING", rest]
                    break
        kl = int(fk.size * 1.0)
        ky = y - fs.size * 0.95 - 18 - kl * (len(ks) - 1)
        for i, ln in enumerate(ks):
            c.text((W / 2, ky + i * kl), ln, fk, HIGHLIGHT, anchor="ms")
        title_top = ky - fk.size
    c.text((W / 2, title_top - 34), p["series"], F("inter_sb", 24), CREAM, tracking=0.14, count=False, anchor="ms")
    return c


# ---------------------------------------------------------------- inner slides (printed card, no chrome)

def paper(H, *_):
    c = Canvas(grain(Image.new("RGB", (W, H), PAPER), 5), (X0, X1, 0, H))
    c.body = (190, H - 190) if H == 1350 else (360, 1460)
    return c


def stack(c, items):
    """Lays out (kind, text) items, centred vertically, left aligned, baseline to baseline."""
    width = X1 - X0
    plan = []
    for kind, txt in items:
        if kind == "quote":
            f, ls = fit(f"“{txt}”", "serif", 80, 62, width, 5); plan.append((kind, ls, f, int(f.size * 1.12), 46))
        elif kind == "speaker":
            f = F("inter_m", 28); plan.append((kind, [txt], f, 40, 34))
        elif kind == "context":
            f, ls = fit(txt, "serif_i", 44, 38, width, 3); plan.append((kind, ls, f, int(f.size * 1.25), 0))
        elif kind == "bad":      # Jacob, Dec 13: Inter 64 to 72
            f, ls = fit(f"“{txt}”", "inter_m", 72, 64, width - 30, 7); plan.append((kind, ls, f, int(f.size * 1.24), 0))
        elif kind == "bad_small":  # slide 4: the struck line, small, above the better line
            f, ls = fit(f"“{txt}”", "inter_m", 36, 32, width - 30, 4); plan.append((kind, ls, f, int(f.size * 1.4), 56))
        elif kind == "good":
            f, ls = fit(txt, "inter_sb", 72, 64, width - 40, 8); plan.append((kind, ls, f, int(f.size * 1.36), 0))
        elif kind == "them":
            f, ls = fit(f"“{txt}”", "serif_i", 54, 44, width, 4); plan.append((kind, ls, f, int(f.size * 1.2), 70))
        elif kind == "why":
            f, ls = fit(txt, "serif", 66, 52, width, 6); plan.append((kind, ls, f, int(f.size * 1.18), 0))
        elif kind == "script_name":
            f = F("serif_i", 36); plan.append((kind, [txt], f, 48, 8))
        elif kind == "script_them":
            f, ls = fit(f"“{txt}”", "serif", 52, 42, width, 3); plan.append((kind, ls, f, int(f.size * 1.22), 50))
        elif kind == "script_you":
            f, ls = fit(txt, "inter_sb", 54, 42, width - 30, 5); plan.append((kind, ls, f, int(f.size * 1.36), 50))
    total = sum(len(ls) * lh + gap for _, ls, _, lh, gap in plan)
    top, bot = c.body
    # optical centre: a touch above the middle so the block sits balanced, not dropped
    y = top + max(0, int((bot - top - total) * 0.44))
    for kind, ls, f, lh, gap in plan:
        yb = y + int(f.size * 0.82)          # first baseline
        if kind in ("bad", "bad_small"):
            strike_lines(c, X0 + 8, yb, ls, f, lh)
        elif kind in ("good", "script_you"):
            swipe_lines(c, X0 + 14, yb, ls, f, lh)
        elif kind == "speaker":
            c.d.line([(X0, yb - 9), (X0 + 34, yb - 9)], fill=TEXT_2, width=2)
            c.text((X0 + 50, yb), txt_case(ls[0]), f, TEXT_2, anchor="ls", count=False)
        else:
            col = {"quote": TEXT, "context": TEXT_2, "them": TEXT_2, "why": TEXT, "script_name": TEXT_2,
                   "script_them": TEXT_2}[kind]
            for i, ln in enumerate(ls):
                c.text((X0, yb + i * lh), ln, f, col, anchor="ls", count=kind != "script_name")
        y += len(ls) * lh + gap
    return c


def txt_case(s):
    return s[:1].upper() + s[1:].lower()


# ---------------------------------------------------------------- REPLY ALL cards (generic, no real app UI)

def card(c, p, rows):
    """A plain white message card on paper. rows: (who, text, style) with style in/bad/good."""
    width = X1 - X0
    pad = 50
    inner = width - pad * 2
    head = []
    if p.get("card") == "email":
        head = ["To  " + p.get("card_to", ""), "Re  " + p.get("card_subject", "")]
    else:
        head = [p.get("card_from", "")]
    top, bot = c.body
    for big in range(72, 46, -2):     # Jacob, Dec 13: bad and better lines Inter 64 to 72 where they fit
        f_in, f_bad, f_good, f_small = F("serif", min(46, big - 18)), F("inter_m", big), F("inter_sb", big), F("inter_m", 36)
        laid = []
        for who, txt, style in rows:
            f = {"in": f_in, "bad": f_bad, "good": f_good, "bad_small": f_small}[style]
            ls = wrap(smart(txt), f, inner - 40)
            laid.append((who, ls, f, style, int(f.size * (1.4 if style == "bad_small" else 1.34))))
        h = pad + len(head) * 42 + 36 + sum((0 if who is None else 40) + len(ls) * lh + 40 for who, ls, _, _, lh in laid) + pad - 40
        if h <= bot - top:
            break
    y0 = top + max(0, int((bot - top - h) * 0.44))
    # soft shadow, then the card
    sh = Image.new("L", c.img.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([X0 + 4, y0 + 14, X1 + 4, y0 + h + 14], radius=30, fill=60)
    c.img.paste(Image.new("RGB", c.img.size, (205, 198, 184)), (0, 0), sh.filter(ImageFilter.GaussianBlur(18)))
    c.d.rounded_rectangle([X0, y0, X1, y0 + h], radius=30, fill=WHITE)
    y = y0 + pad
    for t in head:
        c.text((X0 + pad, y), t, F("inter", 26), TEXT_2, count=False)
        y += 42
    c.d.line([(X0 + pad, y + 10), (X1 - pad, y + 10)], fill=PAPER, width=2)
    y += 36
    for who, ls, f, style, lh in laid:
        if who is not None:
            c.text((X0 + pad, y), who, F("inter_m", 24), TEXT_2, count=False)
            y += 40
        yb = y + int(f.size * 0.82)
        if style in ("bad", "bad_small"):
            strike_lines(c, X0 + pad + 8, yb, ls, f, lh)
        elif style == "good":
            swipe_lines(c, X0 + pad + 14, yb, ls, f, lh)
        else:
            for i, ln in enumerate(ls):
                c.text((X0 + pad, yb + i * lh), ln, f, TEXT, anchor="ls")
        y += len(ls) * lh + 40
    return c


# ---------------------------------------------------------------- slides

def cta(H, p):
    """Anton 96 px HIGHLIGHT "SAVE THIS" / "SEND IT" with DM Serif lines underneath (Jacob, Dec 13, restored)."""
    c = Canvas(grain(Image.new("RGB", (W, H), INK), 4), (X0, X1, 0, H))
    big, small = F("anton", 96), F("serif", 54)
    s1 = wrap(f"for your next {p['save_moment']}.", small, X1 - X0)
    s2 = wrap(f"to {p['send_to']}.", small, X1 - X0)
    total = 96 + 18 + len(s1) * 64 + 70 + 96 + 18 + len(s2) * 64 + 80 + 50
    y = (H - total) // 2 + 70
    c.text((W / 2, y), "SAVE THIS", big, HIGHLIGHT, anchor="ms"); y += 18 + 54
    for ln in s1:
        c.text((W / 2, y), ln, small, CREAM, anchor="ms"); y += 64
    y += 70 + 96 - 54
    c.text((W / 2, y), "SEND IT", big, HIGHLIGHT, anchor="ms"); y += 18 + 54
    for ln in s2:
        c.text((W / 2, y), ln, small, CREAM, anchor="ms"); y += 64
    c.text((W / 2, y + 50), TAGLINE, F("serif_i", 40), CREAM, anchor="ms", count=False)
    return c


def slides(p, H, picture):
    out = [cover(p, H, picture)]
    who = txt_case(p["speaker"])
    if p.get("template") == "replyall":
        them = p.get("card_them") or (p.get("card_from") if p.get("card") == "chat" else who.replace("Your ", "").title())
        first = [(them, p["incoming"], "in")] if p.get("incoming") else []
        out.append(stack(paper(H), [("quote", p["quote"]), ("speaker", p["speaker"]), ("context", p["context"])]))
        out.append(card(paper(H), p, first + [("You, about to send", p["dont"], "bad")]))
        out.append(card(paper(H), p, first + [("Not this", f"“{p['dont']}”", "bad_small"), ("You", p["say"], "good")]))
        out.append(card(paper(H), p, [(them, p["push_them"], "in"), ("You", p["push_you"], "good")]))
        out.append(stack(paper(H), [("why", p["why"])]))
        out.append(card(paper(H), p, [("You", p["say"], "good"), (them, p["push_them"], "in"), ("You", p["push_you"], "good")]))
    else:
        out.append(stack(paper(H), [("quote", p["quote"]), ("speaker", p["speaker"]), ("context", p["context"])]))
        out.append(stack(paper(H), [("bad", p["dont"])]))
        out.append(stack(paper(H), [("bad_small", p["dont"]), ("good", p["say"])]))
        out.append(stack(paper(H), [("them", p["push_them"]), ("good", p["push_you"])]))
        out.append(stack(paper(H), [("why", p["why"])]))
        out.append(stack(paper(H), [("script_name", "You"), ("script_you", p["say"]), ("script_name", "Them"),
                                     ("script_them", p["push_them"]), ("script_name", "You"), ("script_you", p["push_you"])]))
    out.append(cta(H, p))
    return out


# ---------------------------------------------------------------- captions

def caption(p, platform="instagram"):
    lines = [p["lead"], ""] + p["story"] + ["", f"Don't say: \"{p['dont']}\"", f"Say: \"{p['say']}\"", "",
             f"SAVE this for your next {p['save_moment']}.", f"SEND this to {p['send_to']}.", "",
             f"\U0001F538 {TAGLINE} {HANDLE}", "", " ".join(p["tags"][:5])]
    return "\n".join(lines)


def yt_title(p):
    t = p["story_title"] if p.get("style") == "B" else f"{p['keyword']} {p['subtitle']}"
    t = t.replace("'", "’") if False else t
    return (t[:97] + "...") if len(t) > 100 else t


def yt_description(p):
    tags = [t for t in p["tags"] if t != "#shorts"][:2] + ["#shorts"]
    return "\n".join([p["lead"], "", f"Don't say: \"{p['dont']}\"", f"Say: \"{p['say']}\"", "", TAGLINE, "", " ".join(tags)])


# ---------------------------------------------------------------- quality gate (spec section 14)

BANNED = ["comment ", "link in bio", "dm me", "SCRIPT", "RAISE", "PLAYBOOK", "—"]


def gate(p, canvases=None, picture=None):
    errs = []
    if picture:
        errs += cover_check(picture)
    title = p.get("story_title") or f"{p.get('keyword', '')} {p.get('subtitle', '')}"
    if len(title.split()) > 22:
        errs.append("cover title over 22 words")
    low = title.lower()
    for s in (p["say"], p["push_you"]):
        w = re.findall(r"[a-z']+", s.lower())
        for i in range(len(w) - 3):
            if " ".join(w[i:i + 4]) in low:
                errs.append("cover reveals the better line")
                break
    cap = caption(p)
    if "SAVE this" not in cap or "SEND this" not in cap:
        errs.append("caption missing SAVE or SEND")
    for b in BANNED:
        hay = cap if b.isupper() or b == "—" else cap.lower()
        body = hay.replace(p["series"], "")
        if b in ("SCRIPT", "RAISE"):
            if re.search(rf"\b{b}\b", body.replace("THE RAISE ROOM", "")):
                errs.append(f"caption has keyword {b}")
        elif b in body:
            errs.append(f"caption has '{b.strip()}'")
    if len([t for t in cap.split() if t.startswith("#")]) > 5:
        errs.append("more than 5 hashtags")
    if len(p["lead"]) > 125:
        errs.append("caption line 1 over 125 characters")
    if "—" in json.dumps(p, ensure_ascii=False):
        errs.append("em dash in post")
    for i, c in enumerate(canvases or [], 1):
        x0, x1, y0, y1 = c.zone
        for b in c.boxes:
            if b[0] < x0 - 10 or b[2] > x1 + 10 or b[1] < y0 - 1 or b[3] > y1 + 1:
                errs.append(f"slide {i}: text outside the safe zone {tuple(int(v) for v in b)}")
                break
        if 1 < i < len(canvases) and c.words > 40:
            errs.append(f"slide {i}: {c.words} words (max 40)")
        colors = set(c.img.getcolors(1 << 24) or []) if False else None
    return errs


# ---------------------------------------------------------------- render a carousel

def render_cover_video(p, picture, out_mp4, music, seconds=6.0, H=1350):
    """Slide 1 as a 6 s video: the cover with a slow push-in and our premium track (Jacob, Dec 15), so the
    carousel opens with music on Instagram and Facebook. 1080x1350, H.264 + AAC."""
    still = out_mp4[:-4] + ".jpg"
    cover(p, H, picture).img.convert("RGB").save(still, quality=95)
    fps, n = 30, int(seconds * 30)
    cmd = ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", still]
    if music:
        cmd += ["-i", music]
    fl = f"[0:v]scale={int(W * 1.1)}:{int(H * 1.1)},zoompan=z='1+0.04*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={fps}[v]"
    if music:
        fl += f";[1:a]volume=0.85,afade=t=in:d=0.2,afade=t=out:st={seconds - 1:.1f}:d=1,atrim=0:{seconds}[a]"
    cmd += ["-filter_complex", fl, "-map", "[v]"] + (["-map", "[a]", "-c:a", "aac", "-b:a", "160k"] if music else []) + \
           ["-t", f"{seconds}", "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", out_mp4]
    subprocess.run(cmd, check=True)
    return out_mp4


def render_carousel(p, outdir, picture, music=None):
    os.makedirs(outdir, exist_ok=True)
    ig, tt, errs = [], [], []
    for H, key, store in ((1350, "ig", ig), (1920, "tt", tt)):
        cs = slides(p, H, picture)
        if H == 1350:
            errs = gate(p, cs, picture)
        for i, c in enumerate(cs, 1):
            f = os.path.join(outdir, f"{key}_{i:02d}.jpg")
            c.img.save(f, quality=93)
            store.append(f)
    out = {"ig": ig, "tt": tt, "errors": errs}
    if music:
        out["cover_video"] = render_cover_video(p, picture, os.path.join(outdir, "ig_01_video.mp4"), music)
    return out


# ---------------------------------------------------------------- reel

def _layer(draw_fn):
    img = Image.new("RGBA", (W, 1920), (0, 0, 0, 0))
    c = Canvas(img, (X0, X1, 260, 1480))
    draw_fn(c)
    return c


def reel_script(p):
    """What the brand voice says, in order, with the beat each part belongs to."""
    return [("moment", p["quote"]), ("dont", f"Don't say: {p['dont']}"),
            ("say", f"Say this instead: {p['say']}"), ("end", TAGLINE)]


def render_reel(p, out_mp4, picture, voice_fn=None, music=None, workdir=None):
    """Hook title 0 to 1.5 s, then the moment, the bad line with the red strike drawn left to right over 0.4 s,
    the better line with the highlighter wiping on over 0.4 s, and the end card. Background: the cover still
    with a slow 1.00 to 1.08 push-in and the dark grade. One brand voice, music low under it."""
    wd = workdir or tempfile.mkdtemp()
    os.makedirs(wd, exist_ok=True)
    parts = reel_script(p)
    # voice: one mp3 per beat so the beats follow the voice exactly
    durs, mp3s = [], []
    for i, (beat, txt) in enumerate(parts):
        mp3 = os.path.join(wd, f"v{i}.mp3")
        ok = voice_fn(txt, mp3) if voice_fn else None
        if ok:
            d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3],
                                     capture_output=True, text=True).stdout.strip())
            mp3s.append(mp3)
        else:
            d = max(1.4, len(txt.split()) * 0.34)
            mp3s.append(None)
        durs.append(d + 0.35 if beat != "end" else d + 0.2)
    hook_d = 1.6
    over = hook_d + sum(durs) + 0.4 - 19.8
    if over > 0 and any(mp3s):
        # keep the reel at 20 s or less: speed the voice up a little (never more than 12%)
        vsum = sum(d - 0.35 for d, m in zip(durs, mp3s) if m)
        ratio = min(1.12, vsum / max(1.0, vsum - over))
        for i, m in enumerate(mp3s):
            if m:
                fast = m.replace(".mp3", "_f.mp3")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", m, "-filter:a", f"atempo={ratio:.3f}", fast], check=True)
                mp3s[i] = fast
                durs[i] = (durs[i] - 0.35) / ratio + 0.35
    starts, t = [], hook_d
    for d in durs:
        starts.append(t)
        t += d
    total = t + 0.4
    if total > 20.0:
        print(f"reel runs {total:.1f}s (over 20 s)")
    # background
    H = 1920
    src = Image.open(picture).convert("RGB")
    s = max(W / src.width, H / src.height)
    src = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    l, tp = (src.width - W) // 2, (src.height - H) // 2
    bg = grade(src.crop((l, tp, l + W, tp + H)))
    shade = Image.new("RGB", (W, H), INK)
    bg_dim = Image.blend(bg, shade, 0.62)            # darker after the hook so the text reads
    bg.save(os.path.join(wd, "bg0.jpg"), quality=95)
    bg_dim.save(os.path.join(wd, "bg1.jpg"), quality=95)
    hook = cover(p, H, picture).img
    hook.save(os.path.join(wd, "hook.png"))
    # text layers
    cap_f, mom_f = F("inter_sb", 52), F("serif", 64)

    def top_for(n_lines, lh, extra=0):
        return int(900 - (n_lines * lh + extra) / 2)

    rf_q, rf = F("serif", 70), F("serif", 64)

    def moment_layer(c):
        f, ls = fit(f"\u201c{p['quote']}\u201d", "serif", 76, 60, X1 - X0, 5)
        lh = int(f.size * 1.14)
        y0 = top_for(len(ls), lh, 70) + int(f.size * 0.82)
        for i, ln in enumerate(ls):
            c.text((X0, y0 + i * lh), ln, f, CREAM, anchor="ls")
        yb = y0 + len(ls) * lh + 30
        c.d.line([(X0, yb - 9), (X0 + 34, yb - 9)], fill=STRIKE_GRAY, width=2)
        c.text((X0 + 50, yb), txt_case(p["speaker"]), F("inter_m", 30), STRIKE_GRAY, anchor="ls", count=False)

    def dont_layer(c, prog):
        f, ls = fit(f"\u201c{p['dont']}\u201d", "inter_m", 72, 60, X1 - X0 - 30, 6)
        lh = int(f.size * 1.2)
        y0 = top_for(len(ls), lh) + int(f.size * 0.82)
        xh = f.getbbox("x", anchor="ls"); mid = (xh[1] + xh[3]) / 2
        widths = [f.getlength(smart(x)) + 20 for x in ls]
        full = sum(widths)
        for i, ln in enumerate(ls):
            yy = y0 + i * lh
            c.text((X0 + 8, yy), ln, f, STRIKE_GRAY, anchor="ls")
            done = max(0.0, min(1.0, (prog * full - sum(widths[:i])) / widths[i]))
            if done > 0.02:
                pen_strike(c.d, X0 - 2, X0 - 2 + widths[i] * done, yy + mid, ln, width=max(3, round(f.size / 11)))

    def say_layer(c, prog):
        f, ls = fit(p["say"], "inter_sb", 72, 58, X1 - X0 - 40, 7)
        lh = int(f.size * 1.32)
        y0 = top_for(len(ls), lh) + int(f.size * 0.82)
        n = len(ls)
        for i, ln in enumerate(ls):
            lp = max(0.0, min(1.0, prog * n - i))
            swipe_lines(c, X0 + 14, y0 + i * lh, [ln], f, lh, progress=lp)

    def end_layer(c):
        f = F("serif", 96)
        c.text((X0, 840), "Save it.", f, CREAM, anchor="ls")
        c.text((X0, 960), "Send it.", f, CREAM, anchor="ls")
        swipe_lines(c, X0 + 14, 1080, ["Say it."], f, 110)

    fps = 30
    seq = []   # (png, t0, t1)
    def add(img, t0, t1, name):
        f = os.path.join(wd, name + ".png"); img.save(f); seq.append((f, t0, t1))
    add(_layer(moment_layer).img, starts[0], starts[1], "moment")
    n_anim = int(0.4 * fps)
    for k in range(n_anim + 1):
        add(_layer(lambda c: dont_layer(c, k / n_anim)).img, starts[1] + (k / fps if k < n_anim else n_anim / fps),
            starts[1] + ((k + 1) / fps if k < n_anim else durs[1]), f"dont{k:02d}")
    for k in range(n_anim + 1):
        add(_layer(lambda c: say_layer(c, k / n_anim)).img, starts[2] + (k / fps if k < n_anim else n_anim / fps),
            starts[2] + ((k + 1) / fps if k < n_anim else durs[2]), f"say{k:02d}")
    add(_layer(end_layer).img, starts[3], total, "end")
    # build with ffmpeg: zoompan background, the hook card for the first beat, the layers with enable windows
    frames = int(total * fps)
    inputs = ["-loop", "1", "-i", os.path.join(wd, "bg1.jpg"), "-loop", "1", "-t", f"{hook_d:.2f}", "-i", os.path.join(wd, "hook.png")]
    fl = [f"[0:v]scale=1188:2112,zoompan=z='1+0.08*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={fps}[bg]",
          f"[bg][1:v]overlay=0:0:enable='lt(t,{hook_d})'[v0]"]
    last = "v0"
    for i, (f, t0, t1) in enumerate(seq):
        inputs += ["-loop", "1", "-i", f]
        fl.append(f"[{last}][{i + 2}:v]overlay=0:0:enable='between(t,{t0:.3f},{t1 - 0.001:.3f})'[v{i + 1}]")
        last = f"v{i + 1}"
    # audio: voice parts at their beat starts, music low underneath
    a_inputs, a_parts = [], []
    base = len(seq) + 2
    k = 0
    for i, m in enumerate(mp3s):
        if m:
            a_inputs += ["-i", m]
            a_parts.append(f"[{base + k}:a]adelay={int(starts[i] * 1000)}|{int(starts[i] * 1000)},volume=1.0[a{k}]")
            k += 1
    mix = [f"[a{j}]" for j in range(k)]
    if music:
        a_inputs += ["-stream_loop", "-1", "-i", music]
        a_parts.append(f"[{base + k}:a]volume={0.10 if k else 0.22},afade=t=out:st={total - 1:.2f}:d=1[mu]")
        mix.append("[mu]")
    if mix:
        a_parts.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0,atrim=0:{total:.2f}[aout]")
    cmd = ["ffmpeg", "-v", "error", "-y"] + inputs + a_inputs + ["-filter_complex", ";".join(fl + a_parts),
           "-map", f"[{last}]"] + (["-map", "[aout]", "-c:a", "aac", "-b:a", "160k"] if mix else []) + \
          ["-t", f"{total:.2f}", "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", out_mp4]
    subprocess.run(cmd, check=True)
    return {"reel": out_mp4, "duration": total, "errors": gate(p, None, picture) +
            ([f"reel {total:.1f}s is outside 12 to 20 s"] if not 12 <= total <= 20.5 else [])}


def render_short_reel(p, out_mp4, picture, music=None, workdir=None):
    """The 7 pm reel (Jacob, Dec 14): 7 to 12 s, cut from that day's carousel. Cover scene + hook (2.2 s),
    the struck-out line (3.2 s, red pen draws across), the better line (4.4 s, highlighter wipes on), and the
    SAVE THIS / SEND IT end card (2.0 s). No voice; music low underneath."""
    wd = workdir or tempfile.mkdtemp()
    os.makedirs(wd, exist_ok=True)
    H, fps = 1920, 30
    hook_d, dont_d, say_d, end_d = 2.2, 3.2, 4.4, 2.0
    t_dont, t_say, t_end = hook_d, hook_d + dont_d, hook_d + dont_d + say_d
    total = t_end + end_d
    src = Image.open(picture).convert("RGB")
    s = max(W / src.width, H / src.height)
    src = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    l, tp = (src.width - W) // 2, (src.height - H) // 2
    bg = grade(src.crop((l, tp, l + W, tp + H)))
    Image.blend(bg, Image.new("RGB", (W, H), INK), 0.66).save(os.path.join(wd, "bg1.jpg"), quality=95)
    hook_img = cover(p, H, picture).img
    hook_img.save(os.path.join(wd, "hook.png"))
    thumb = os.path.splitext(out_mp4)[0] + "_thumb.jpg"   # the cover is the thumbnail everywhere (Jacob, Dec 15)
    hook_img.convert("RGB").save(thumb, quality=90)
    cta(H, p).img.save(os.path.join(wd, "end.png"))

    def top_for(n_lines, lh):
        return int(900 - n_lines * lh / 2)

    def dont_layer(c, prog):
        f, ls = fit(f"“{p['dont']}”", "inter_m", 72, 60, X1 - X0 - 30, 6)
        lh = int(f.size * 1.2)
        y0 = top_for(len(ls), lh) + int(f.size * 0.82)
        xh = f.getbbox("x", anchor="ls"); mid = (xh[1] + xh[3]) / 2
        widths = [f.getlength(smart(x)) + 20 for x in ls]
        full = sum(widths)
        for i, ln in enumerate(ls):
            yy = y0 + i * lh
            c.text((X0 + 8, yy), ln, f, STRIKE_GRAY, anchor="ls")
            done = max(0.0, min(1.0, (prog * full - sum(widths[:i])) / widths[i]))
            if done > 0.02:
                pen_strike(c.d, X0 - 2, X0 - 2 + widths[i] * done, yy + mid, ln, width=max(3, round(f.size / 11)))

    def say_layer(c, prog):
        fs = F("inter_m", 34)
        f, ls = fit(p["say"], "inter_sb", 72, 58, X1 - X0 - 40, 7)
        lh = int(f.size * 1.32)
        y0 = top_for(len(ls), lh) + int(f.size * 0.82)
        # the struck line, small, above (same contrast as slide 4)
        sm, sl = fit(f"“{p['dont']}”", "inter_m", 34, 30, X1 - X0 - 30, 3)
        sy = y0 - int(f.size * 0.82) - 60 - (len(sl) - 1) * int(sm.size * 1.4)
        strike_lines(c, X0 + 8, sy, sl, sm, int(sm.size * 1.4))
        for i, ln in enumerate(ls):
            lp = max(0.0, min(1.0, prog * len(ls) - i))
            swipe_lines(c, X0 + 14, y0 + i * lh, [ln], f, lh, progress=lp)

    seq = []
    def add(img, t0, t1, name):
        fp = os.path.join(wd, name + ".png"); img.save(fp); seq.append((fp, t0, t1))
    lead, n = 0.3, int(0.5 * fps)                      # strike and highlight draw over 0.5 s
    add(_layer(lambda c: dont_layer(c, 0)).img, t_dont, t_dont + lead, "dont_pre")
    for k in range(n + 1):
        t0 = t_dont + lead + k / fps
        add(_layer(lambda c: dont_layer(c, k / n)).img, t0, (t0 + 1 / fps) if k < n else t_say, f"dont{k:02d}")
    add(_layer(lambda c: say_layer(c, 0)).img, t_say, t_say + lead, "say_pre")
    for k in range(n + 1):
        t0 = t_say + lead + k / fps
        add(_layer(lambda c: say_layer(c, k / n)).img, t0, (t0 + 1 / fps) if k < n else t_end, f"say{k:02d}")
    frames = int(total * fps)
    inputs = ["-loop", "1", "-i", os.path.join(wd, "bg1.jpg"),
              "-loop", "1", "-t", f"{hook_d:.2f}", "-i", os.path.join(wd, "hook.png"),
              "-loop", "1", "-i", os.path.join(wd, "end.png")]
    fl = [f"[0:v]scale=1188:2112,zoompan=z='1+0.06*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={fps}[bg]",
          f"[bg][1:v]overlay=0:0:enable='lt(t,{hook_d})'[h]",
          f"[h][2:v]overlay=0:0:enable='gte(t,{t_end})'[v0]"]
    last = "v0"
    for i, (fp, t0, t1) in enumerate(seq):
        inputs += ["-loop", "1", "-i", fp]
        fl.append(f"[{last}][{i + 3}:v]overlay=0:0:enable='between(t,{t0:.3f},{t1 - 0.001:.3f})'[v{i + 1}]")
        last = f"v{i + 1}"
    a = []
    if music:
        inputs += ["-stream_loop", "-1", "-i", music]
        a = [f"[{len(seq) + 3}:a]volume=0.85,afade=t=in:d=0.2,afade=t=out:st={total - 1:.2f}:d=1,atrim=0:{total:.2f}[aout]"]
    cmd = ["ffmpeg", "-v", "error", "-y"] + inputs + ["-filter_complex", ";".join(fl + a), "-map", f"[{last}]"] + \
          (["-map", "[aout]", "-c:a", "aac", "-b:a", "160k"] if a else []) + \
          ["-t", f"{total:.2f}", "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", out_mp4]
    subprocess.run(cmd, check=True)
    errs = gate(p, None, picture)
    if not 7 <= total <= 12:
        errs.append(f"reel {total:.1f}s is outside 7 to 12 s")
    return {"reel": out_mp4, "thumb": thumb, "duration": total, "errors": errs}
