"""Logo v2 (Jacob, Dec 13): INK circle, cream DM Serif "Say" on the HIGHLIGHT swipe (same lockup as v1),
and above it a short STRIKE_GRAY bar with a REDPEN strike through it: the bad line, crossed out."""
import os, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brand
from brand import INK, CREAM, TEXT, STRIKE_GRAY, HIGHLIGHT, REDPEN, F, _rng, grain, pen_strike

OUT = os.path.join(brand.ROOT, "brand_assets")


def swipe(d, x, base, w, size, seed):
    r = _rng(seed)
    x0, x1 = x - 0.11 * size, x + w + 0.11 * size + r.uniform(0, 0.05 * size)
    top, bot = base - 0.70 * size, base + 0.20 * size
    t = r.uniform(-0.02, 0.02) * size
    d.polygon([(x0 + r.uniform(0, 4), top + t), (x1, top - t), (x1 + r.uniform(-4, 2), (top + bot) / 2),
               (x1 - r.uniform(0, 5), bot - t), (x0, bot + t), (x0 - r.uniform(0, 4), (top + bot) / 2)], fill=HIGHLIGHT)


def logo_v2(size=1080, text_color=CREAM, name="logo_v2_1080.png"):
    S = size * 2                       # draw at 2x, scale down for clean edges
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([0, 0, S - 1, S - 1], fill=INK + (255,))
    fs = int(S * 0.34)
    f = F("serif", fs)
    w = f.getlength("Say")
    x = (S - w) / 2
    base = S * 0.5 + fs * 0.40
    swipe(d, x, base, w, fs, "Say")
    d.text((x, base), "Say", font=f, fill=text_color, anchor="ls")
    # the struck bad line above: short gray bar, red pen through it
    bw, bh = w * 0.58, fs * 0.15
    bx, by = (S - bw) / 2, base - fs * 0.70 - fs * 0.36
    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh / 2, fill=STRIKE_GRAY)
    pen_strike(d, bx - fs * 0.06, bx + bw + fs * 0.06, by + bh / 2, "logo", color=REDPEN, width=int(fs * 0.032))
    img = img.resize((size, size), Image.LANCZOS)
    img.save(os.path.join(OUT, name))
    return img


def v1(size=1080):
    return Image.open(os.path.join(OUT, "avatar_1080.png")).convert("RGBA").resize((size, size), Image.LANCZOS)


def circle(img):
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).ellipse([0, 0, img.width - 1, img.height - 1], fill=255)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.paste(img, (0, 0), m)
    return out


def compare(path):
    """v1 vs v2: large, and at 110 px on white and on black."""
    a, b, b_ink = circle(v1(420)), logo_v2(420, name="_tmp.png"), logo_v2(420, TEXT, name="_tmp2.png")
    os.remove(os.path.join(OUT, "_tmp.png")); os.remove(os.path.join(OUT, "_tmp2.png"))
    W, H = 1620, 870
    sheet = Image.new("RGB", (W, H), (236, 233, 226))
    d = ImageDraw.Draw(sheet)
    lab = F("inter_m", 30)
    cols = [("v1 (current)", a), ("v2 as specified", b), ("v2, ink Say (option)", b_ink)]
    for i, (t, im) in enumerate(cols):
        cx = 60 + i * 520
        d.text((cx, 40), t, font=lab, fill=TEXT)
        sheet.paste(im, (cx, 100), im)
        for j, bg in enumerate(((255, 255, 255), (0, 0, 0))):
            bx, by = cx + j * 230, 560
            d.rectangle([bx, by, bx + 210, by + 210], fill=bg)
            sm = im.resize((110, 110), Image.LANCZOS)
            sheet.paste(sm, (bx + 50, by + 50), sm)
        d.text((cx, 800), "110 px on white / on black", font=F("inter", 24), fill=brand.TEXT_2)
    sheet.save(path, quality=92)


if __name__ == "__main__":
    logo_v2()
    logo_v2(800, name="logo_v2_800.png")
    compare("/tmp/logo/logo_v1_vs_v2.jpg")


def highlight_cover_v2(word, fname, text_color=TEXT):
    """Instagram highlight cover in the v2 look: INK, the word on the swipe, the struck bar above.
    Everything sits inside the centre circle Instagram crops to."""
    W, H = 1080, 1920
    S = 2
    img = Image.new("RGB", (W * S, H * S), INK)
    d = ImageDraw.Draw(img)
    fs = 300 * S
    while F("serif", fs).getlength(word) > 820 * S:
        fs -= 4
    f = F("serif", fs)
    w = f.getlength(word)
    x = (W * S - w) / 2
    base = H * S / 2 + fs * 0.40
    swipe(d, x, base, w, fs, word)
    d.text((x, base), word, font=f, fill=text_color, anchor="ls")
    bw, bh = min(w * 0.42, 300 * S), max(fs * 0.15, 30 * S) * 0.8
    bx, by = (W * S - bw) / 2, base - fs * 0.70 - max(fs * 0.36, 70 * S)
    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh / 2, fill=STRIKE_GRAY)
    pen_strike(d, bx - 14 * S, bx + bw + 14 * S, by + bh / 2, word, color=REDPEN, width=int(bh * 0.32))
    img = grain(img.resize((W, H), Image.LANCZOS), 3)
    img.save(os.path.join(OUT, f"highlight_v2_{fname}.png"))
    return img


def highlights_sheet(path):
    ims = [highlight_cover_v2(w, fn) for w, fn in (("Start here", "start_here"), ("Scripts", "scripts"),
                                                     ("Reply all", "reply_all"))]
    sheet = Image.new("RGB", (1500, 740), (236, 233, 226))
    d = ImageDraw.Draw(sheet)
    for i, im in enumerate(ims):
        sq = im.crop((0, 420, 1080, 1500))
        c = circle(sq.convert("RGBA").resize((380, 380), Image.LANCZOS))
        sheet.paste(c, (80 + i * 470, 60), c)
        sm = circle(sq.convert("RGBA").resize((90, 90), Image.LANCZOS))
        sheet.paste(sm, (225 + i * 470, 520), sm)
    d.text((80, 680), "As they appear in the profile (large, and at actual highlight size)", font=F("inter", 26), fill=brand.TEXT_2)
    sheet.save(path, quality=92)
