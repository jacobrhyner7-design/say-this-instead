"""Profile and YouTube assets in the brand system (spec v1 sections 1 to 3)."""
import math, os, sys
import cairocffi as cairo
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brand
from brand import INK, INK_2, CREAM, HIGHLIGHT, REDPEN, STRIKE_GRAY, F, smart

OUT = os.path.join(brand.ROOT, "brand_assets")
os.makedirs(OUT, exist_ok=True)


def rgb(c):
    return tuple(v / 255 for v in c)


def rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def bubble_mark(ctx, cx, cy, s):
    """Speech bubble outline (CREAM), a short gray line with a red strike, a thicker yellow bar under it.
    s is the bubble width."""
    w, h = s, s * 0.72
    x, y = cx - w / 2, cy - h / 2 - s * 0.05
    lw = s * 0.055
    ctx.set_line_width(lw)
    ctx.set_source_rgb(*rgb(CREAM))
    r = h * 0.28
    # bubble body with a tail at bottom left
    ctx.new_path()
    ctx.move_to(x + r, y)
    ctx.line_to(x + w - r, y); ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.line_to(x + w, y + h - r); ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.line_to(x + w * 0.40, y + h)
    ctx.line_to(x + w * 0.20, y + h + s * 0.17)
    ctx.line_to(x + w * 0.24, y + h)
    ctx.line_to(x + r, y + h); ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.line_to(x, y + r); ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke()
    # gray line + red strike
    gx0, gx1, gy = x + w * 0.24, x + w * 0.62, y + h * 0.38
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(*rgb(STRIKE_GRAY)); ctx.set_line_width(s * 0.075)
    ctx.move_to(gx0, gy); ctx.line_to(gx1, gy); ctx.stroke()
    ctx.set_source_rgb(*rgb(REDPEN)); ctx.set_line_width(s * 0.026)
    ctx.move_to(gx0 - s * 0.06, gy + s * 0.012); ctx.line_to(gx1 + s * 0.06, gy - s * 0.012); ctx.stroke()
    # thicker yellow bar
    ctx.set_source_rgb(*rgb(HIGHLIGHT))
    rrect(ctx, x + w * 0.22, y + h * 0.58, w * 0.56, s * 0.13, s * 0.03); ctx.fill()


def surface(w, h, bg=INK):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    ctx = cairo.Context(surf)
    ctx.set_source_rgb(*rgb(bg)); ctx.paint()
    return surf, ctx


def to_pil(surf):
    w, h = surf.get_width(), surf.get_height()
    return Image.frombuffer("RGBA", (w, h), bytes(surf.get_data()), "raw", "BGRA", 0, 1).convert("RGB")


def avatar(size=1080, name="avatar_1080.png"):
    surf, ctx = surface(size, size)
    ctx.set_source_rgb(*rgb(INK)); ctx.arc(size / 2, size / 2, size / 2, 0, 2 * math.pi); ctx.fill()
    bubble_mark(ctx, size / 2, size / 2, size * 0.56)
    img = to_pil(surf)
    img.save(os.path.join(OUT, name))
    return img


def highlight_cover(word):
    W, H = 1080, 1920
    surf, ctx = surface(W, H)
    ctx.set_source_rgb(*rgb(INK_2)); ctx.arc(W / 2, H / 2, 330, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgb(*rgb(HIGHLIGHT)); rrect(ctx, W / 2 - 120, H / 2 - 120, 240, 36, 10); ctx.fill()
    img = to_pil(surf)
    d = ImageDraw.Draw(img)
    f = F("inter_b", 76 if len(word) > 8 else 92)
    while f.getlength(word) > 500:
        f = F("inter_b", f.size - 4)
    d.text((W / 2, H / 2 + 40), word, font=f, fill=CREAM, anchor="mm")
    fn = os.path.join(OUT, f"highlight_{word.lower().replace(' ', '_')}.png")
    img.save(fn)
    return img


def yt_banner():
    W, H = 2560, 1440
    surf, ctx = surface(W, H)
    # safe area 1546 x 423, centered
    big, sub = F("anton", 140), F("serif", 46)
    t = "The exact words for the moments that cost you money."
    text_w = max(big.getlength("SAY THIS INSTEAD"), sub.getlength(t))
    group = 250 + 60 + text_w
    left = (W - group) / 2
    bubble_mark(ctx, left + 125, 712, 230)
    img = to_pil(surf)
    d = ImageDraw.Draw(img)
    x = left + 310
    d.text((x, 702), "SAY THIS INSTEAD", font=big, fill=CREAM, anchor="ls")
    d.text((x, 776), t, font=sub, fill=CREAM, anchor="ls")
    # signature: strike + highlight on the tagline
    tf = F("inter_b", 40)
    words = ["Save it.", "Send it.", "Say it."]
    tx = x
    for i, w in enumerate(words):
        wl = tf.getlength(w)
        if i == 2:
            d.rounded_rectangle([tx - 12, 808, tx + wl + 18, 864], radius=6, fill=HIGHLIGHT)
            d.text((tx, 850), w, font=tf, fill=brand.TEXT, anchor="ls")
        else:
            d.text((tx, 850), w, font=tf, fill=CREAM, anchor="ls")
        tx += wl + 26
    img.save(os.path.join(OUT, "youtube_banner_2560x1440.png"))
    # guide copy to check the safe area
    g = img.copy(); gd = ImageDraw.Draw(g)
    gd.rectangle([(W - 1546) / 2, (H - 423) / 2, (W + 1546) / 2, (H + 423) / 2], outline=REDPEN, width=4)
    g.save("/tmp/v3/banner_guide.png")
    return img


if __name__ == "__main__":
    a = avatar()
    avatar(800, "youtube_avatar_800.png")
    a.resize((110, 110), Image.LANCZOS).save("/tmp/v3/avatar_110.png")
    for w in ("START HERE", "SCRIPTS", "REPLY ALL"):
        highlight_cover(w)
    yt_banner()
    print(sorted(os.listdir(OUT)))
