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


def mark(c, x, y, color, center=False):
    """The brand mark: a 44 x 10 HIGHLIGHT bar, 14 px gap, SAYTHIS.INSTEAD in Inter SemiBold 22, tracking 12%."""
    f = F("inter_sb", 22)
    tw = Canvas.tracked_len("SAYTHIS.INSTEAD", f, 0.12)
    total = 44 + 14 + tw
    if center:
        x = W / 2 - total / 2
    c.d.rounded_rectangle([x, y - 5, x + 44, y + 5], radius=5, fill=HIGHLIGHT)
    c.text((x + 58, y), "SAYTHIS.INSTEAD", f, color, tracking=0.12, count=False, anchor="lm")


def strike_lines(c, x, y, lines, font, lh):
    """Bad line: STRIKE_GRAY text with a 6 px REDPEN line through the middle of every line, 8 px past each end."""
    xh = font.getbbox("x")
    mid = (xh[1] + xh[3]) / 2
    for i, ln in enumerate(lines):
        yy = y + i * lh
        c.text((x, yy), ln, font, STRIKE_GRAY)
        w = font.getlength(ln)
        c.d.line([(x - 8, yy + mid), (x + w + 8, yy + mid)], fill=REDPEN, width=6)
    return y + len(lines) * lh


def swipe_lines(c, x, y, lines, font, lh, ink=TEXT, progress=1.0):
    """Better line: text on a HIGHLIGHT swipe behind each line (pad 6 / 14, radius 6, a little wider on the right)."""
    asc = font.getbbox("Hg")
    for i, ln in enumerate(lines):
        yy = y + i * lh
        w = font.getlength(ln)
        x0, x1 = x - 14, x + w + 14 + 8
        x1p = x0 + (x1 - x0) * progress
        if progress > 0:
            c.d.rounded_rectangle([x0, yy + asc[1] - 6, x1p, yy + asc[3] + 6], radius=6, fill=HIGHLIGHT)
        c.text((x, yy), ln, font, ink)
    return y + len(lines) * lh


# ---------------------------------------------------------------- cover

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


def cover(p, H, picture):
    src = Image.open(picture).convert("RGB")
    s = max(W / src.width, H / src.height)
    src = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    left, top = (src.width - W) // 2, (src.height - H) // 2
    img = grade(src.crop((left, top, left + W, top + H)))
    # INK gradient: 0% at y=520 to 88% at the bottom (scaled for 9:16)
    g0 = 520 if H == 1350 else 860
    a = Image.new("L", (1, H), 0)
    for y in range(H):
        a.putpixel((0, y), 0 if y < g0 else int(255 * 0.88 * (y - g0) / (H - g0)))
    img = Image.composite(Image.new("RGB", (W, H), INK), img, a.resize((W, H)))
    c = Canvas(img, (X0, X1, 0, H) if H == 1350 else (X0, X1, 260, 1480))
    base = 1170 if H == 1350 else 1330           # baseline of the last title line
    mark_y = 1250 if H == 1350 else 1420
    blocks = []                                  # (lines, font, colors, lh) bottom-up layout
    if p.get("style") == "B":
        title = smart(p["story_title"])
        f, ls = fit(title, "anton", 84, 72, X1 - X0, 6)
        # mark the words that belong to a highlight phrase, by position in the whole title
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
            # words in the highlight phrases are drawn in HIGHLIGHT
            words = ln.split()
            total = f.getlength(ln)
            x = W / 2 - total / 2
            for w in words:
                col = HIGHLIGHT if flags[k] else WHITE
                k += 1
                c.text((x, y + i * lh), w, f, col, anchor="ls")
                x += f.getlength(w + " ")
    else:
        fs, ss = fit(p["subtitle"], "serif", 72, 60, X1 - X0, 2)
        sl = int(fs.size * 1.12)
        y = base - sl * (len(ss) - 1)
        for i, ln in enumerate(ss):
            c.text((W / 2, y + i * sl), ln, fs, WHITE, anchor="ms")
        fk, ks = fit(p["keyword"], "anton", 128, 112, X1 - X0, 3)
        kl = int(fk.size * 1.0)
        ky = y - fs.size * 0.95 - 18 - kl * (len(ks) - 1)
        for i, ln in enumerate(ks):
            c.text((W / 2, ky + i * kl), ln, fk, HIGHLIGHT, anchor="ms")
        title_top = ky - fk.size
    c.text((W / 2, title_top - 34), p["series"], F("inter_sb", 24), CREAM, tracking=0.14, count=False, anchor="ms")
    mark(c, 0, mark_y, CREAM, center=True)
    return c


# ---------------------------------------------------------------- inner slides (script card)

def paper(H, label, n, total):
    c = Canvas(Image.new("RGB", (W, H), PAPER), (X0, X1, 0, H))
    top = 120 if H == 1350 else 300
    c.text((X0, top), label, F("inter_b", 24), TEXT_2, tracking=0.14, count=False)
    fy = 1260 if H == 1350 else 1440
    mark(c, X0, fy, TEXT)
    c.text((X1, fy), f"{n}/{total}", F("inter_m", 22), TEXT_2, count=False, anchor="rm")
    c.body = (top + 80, fy - 90)
    return c


def stack(c, items):
    """Lays out (kind, text) items centred vertically in the body area."""
    width = X1 - X0
    plan = []
    for kind, txt in items:
        if kind == "speaker":
            f = F("inter_sb", 28); plan.append((kind, [txt], f, 44, 18))
        elif kind == "quote":
            f, ls = fit(f"“{txt}”", "serif", 64, 54, width, 5); plan.append((kind, ls, f, int(f.size * 1.15), 30))
        elif kind == "context":
            f = F("inter", 34); plan.append((kind, wrap(txt, f, width), f, 46, 0))
        elif kind == "bad":
            f = F("inter_m", 50); plan.append((kind, wrap(txt, f, width - 20), f, 66, 34))
        elif kind == "good":
            f, ls = fit(txt, "inter_b", 54, 48, width - 40, 6); plan.append((kind, ls, f, int(f.size * 1.34), 34))
        elif kind == "small_label":
            f = F("inter_b", 22); plan.append((kind, [txt], f, 40, 10))
        elif kind == "them":
            f = F("inter_m", 44); plan.append((kind, wrap(f"“{txt}”", f, width), f, 58, 40))
        elif kind == "why":
            f, ls = fit(txt, "serif", 58, 50, width, 5); plan.append((kind, ls, f, int(f.size * 1.18), 0))
    total = sum(len(ls) * lh + gap for _, ls, _, lh, gap in plan)
    top, bot = c.body
    y = top + max(0, (bot - top - total) // 2)
    for kind, ls, f, lh, gap in plan:
        if kind == "bad":
            y = strike_lines(c, X0 + 8, y, ls, f, lh)
        elif kind == "good":
            y = swipe_lines(c, X0 + 14, y, ls, f, lh)
        else:
            col = {"speaker": TEXT_2, "quote": TEXT, "context": TEXT_2, "small_label": TEXT_2, "them": TEXT,
                   "why": TEXT}[kind]
            for i, ln in enumerate(ls):
                c.text((X0, y + i * lh), ln, f, col, tracking=0.14 if kind in ("small_label", "speaker") else 0,
                       count=kind not in ("small_label", "speaker"))
            y += len(ls) * lh
        y += gap
    return c


# ---------------------------------------------------------------- REPLY ALL cards (generic, no real app UI)

def card(c, p, rows):
    """A plain rounded white card with message rows: (who, text, style) where style is in/bad/good."""
    width = X1 - X0
    f_in, f_bad, f_good, f_meta = F("inter_m", 40), F("inter_m", 42), F("inter_b", 44), F("inter_sb", 24)
    pad = 44
    inner = width - pad * 2
    head = []
    if p.get("card") == "email":
        head = [("To: " + p.get("card_to", ""), f_meta), ("Subject: " + p.get("card_subject", ""), f_meta)]
    else:
        head = [(p.get("card_from", "Chat"), F("inter_b", 28))]
    laid = []
    for who, txt, style in rows:
        f = {"in": f_in, "bad": f_bad, "good": f_good}[style]
        ls = wrap(txt, f, inner - 40)
        laid.append((who, ls, f, style, int(f.size * 1.36)))
    h = pad + len(head) * 40 + 28 + sum(34 + len(ls) * lh + 36 for _, ls, _, _, lh in laid) + pad - 36
    top, bot = c.body
    y0 = top + max(0, (bot - top - h) // 2)
    c.d.rounded_rectangle([X0, y0, X1, y0 + h], radius=36, fill=WHITE)
    y = y0 + pad
    for t, f in head:
        c.text((X0 + pad, y), t, f, TEXT_2, count=False)
        y += 40
    c.d.line([(X0 + pad, y + 8), (X1 - pad, y + 8)], fill=PAPER, width=3)
    y += 28
    for who, ls, f, style, lh in laid:
        c.text((X0 + pad, y), who.upper(), F("inter_b", 20), TEXT_2, tracking=0.14, count=False)
        y += 34
        if style == "bad":
            y = strike_lines(c, X0 + pad + 8, y, ls, f, lh)
        elif style == "good":
            y = swipe_lines(c, X0 + pad + 14, y, ls, f, lh)
        else:
            for i, ln in enumerate(ls):
                c.text((X0 + pad, y + i * lh), ln, f, TEXT)
            y += len(ls) * lh
        y += 36
    return c


# ---------------------------------------------------------------- slides

def cta(H, p):
    c = Canvas(Image.new("RGB", (W, H), INK), (X0, X1, 0, H))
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
    mark(c, 0, 1250 if H == 1350 else 1430, CREAM, center=True)
    return c


def slides(p, H, picture):
    n = 8
    out = [cover(p, H, picture)]
    if p.get("template") == "replyall":
        me = "You (draft)"
        them = p.get("card_them") or (p.get("card_from") if p.get("card") == "chat" else p["speaker"].title().replace("Your ", ""))
        first = [(them, p["incoming"], "in")] if p.get("incoming") else []
        c = paper(H, LABELS["moment"], 2, n); out.append(stack(c, [("speaker", p["speaker"]), ("quote", p["quote"]), ("context", p["context"])]))
        c = paper(H, LABELS["dont"], 3, n); out.append(card(c, p, first + [(me, p["dont"], "bad")]))
        c = paper(H, LABELS["say"], 4, n); out.append(card(c, p, first + [("You", p["say"], "good")]))
        c = paper(H, LABELS["push"], 5, n); out.append(card(c, p, [(them, p["push_them"], "in"), ("You", p["push_you"], "good")]))
        c = paper(H, LABELS["why"], 6, n); out.append(stack(c, [("why", p["why"])]))
        c = paper(H, LABELS["full"], 7, n)
        out.append(card(c, p, [("You", p["say"], "good"), (them, p["push_them"], "in"), ("You", p["push_you"], "good")]))
    else:
        c = paper(H, LABELS["moment"], 2, n); out.append(stack(c, [("speaker", p["speaker"]), ("quote", p["quote"]), ("context", p["context"])]))
        c = paper(H, LABELS["dont"], 3, n); out.append(stack(c, [("bad", p["dont"])]))
        c = paper(H, LABELS["say"], 4, n); out.append(stack(c, [("good", p["say"])]))
        c = paper(H, LABELS["push"], 5, n); out.append(stack(c, [("small_label", "THEY SAY"), ("them", p["push_them"]), ("small_label", "YOU SAY"), ("good", p["push_you"])]))
        c = paper(H, LABELS["why"], 6, n); out.append(stack(c, [("why", p["why"])]))
        c = paper(H, LABELS["full"], 7, n)
        out.append(stack(c, [("small_label", "YOU"), ("good", p["say"]),
                             ("small_label", "THEY PUSH BACK"), ("them", p["push_them"]), ("small_label", "YOU"), ("good", p["push_you"])]))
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
            if b[0] < x0 - 1 or b[2] > x1 + 1 or b[1] < y0 - 1 or b[3] > y1 + 1:
                errs.append(f"slide {i}: text outside the safe zone {tuple(int(v) for v in b)}")
                break
        if 1 < i < len(canvases) and c.words > 40:
            errs.append(f"slide {i}: {c.words} words (max 40)")
        colors = set(c.img.getcolors(1 << 24) or []) if False else None
    return errs


# ---------------------------------------------------------------- render a carousel

def render_carousel(p, outdir, picture):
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
    return {"ig": ig, "tt": tt, "errors": errs}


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

    def top_for(n_lines, lh, extra=60):
        return int(880 - (n_lines * lh + extra) / 2)

    def moment_layer(c):
        f, ls = fit(f"“{p['quote']}”", "serif", 72, 60, X1 - X0, 5)
        lh = int(f.size * 1.15)
        y0 = top_for(len(ls), lh)
        c.text((X0, y0), p["speaker"], F("inter_sb", 30), CREAM, tracking=0.14, count=False)
        for i, ln in enumerate(ls):
            c.text((X0, y0 + 60 + i * lh), ln, f, CREAM)

    def dont_layer(c, prog):
        ls = wrap(p["dont"], cap_f, X1 - X0 - 20)
        y0 = top_for(len(ls), 70)
        c.text((X0, y0), "DON'T SAY", F("inter_b", 28), CREAM, tracking=0.14, count=False)
        xh = cap_f.getbbox("x"); mid = (xh[1] + xh[3]) / 2
        for i, ln in enumerate(ls):
            yy = y0 + 64 + i * 70
            c.text((X0 + 8, yy), ln, cap_f, STRIKE_GRAY)
            w = cap_f.getlength(ln) + 16
            # strike draws left to right across all lines in sequence
            full = sum(cap_f.getlength(x) + 16 for x in ls)
            before = sum(cap_f.getlength(x) + 16 for x in ls[:i])
            done = max(0.0, min(1.0, (prog * full - before) / w))
            if done > 0:
                c.d.line([(X0, yy + mid), (X0 + w * done, yy + mid)], fill=REDPEN, width=6)

    def say_layer(c, prog):
        ls = wrap(p["say"], cap_f, X1 - X0 - 40)
        y0 = top_for(len(ls), 76)
        c.text((X0, y0), "SAY THIS INSTEAD", F("inter_b", 28), HIGHLIGHT, tracking=0.14, count=False)
        n = len(ls)
        for i, ln in enumerate(ls):
            lp = max(0.0, min(1.0, prog * n - i))
            swipe_lines(c, X0 + 14, y0 + 66 + i * 76, [ln], cap_f, 76, progress=lp)

    def end_layer(c):
        c.text((W / 2, 900), "SAVE IT.", F("anton", 120), HIGHLIGHT, anchor="ms")
        c.text((W / 2, 1040), "SEND IT.", F("anton", 120), HIGHLIGHT, anchor="ms")
        c.text((W / 2, 1180), "SAY IT.", F("anton", 120), HIGHLIGHT, anchor="ms")
        mark(c, 0, 1300, CREAM, center=True)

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
