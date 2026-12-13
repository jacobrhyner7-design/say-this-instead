"""Profile and YouTube assets in the premium style (Jacob, Dec 13): paper and ink, DM Serif Display,
the hand-drawn highlighter. No logo mark, no handle, no icons."""
import os, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brand
from brand import INK, PAPER, CREAM, TEXT, STRIKE_GRAY, HIGHLIGHT, F, Canvas, grain, swipe_lines

OUT = os.path.join(brand.ROOT, "brand_assets")
os.makedirs(OUT, exist_ok=True)


def word_on_marker(img, word, size, cx, cy, ink=TEXT):
    c = Canvas(img, (0, img.width, 0, img.height))
    f = F("serif", size)
    w = f.getlength(word)
    x = cx - w / 2
    base = cy + size * 0.30
    swipe_lines(c, x, base, [word], f, size, ink=ink)
    return c.img


def avatar(size=1080, name="avatar_1080.png"):
    img = grain(Image.new("RGB", (size, size), PAPER), 4)
    img = word_on_marker(img, "Say", int(size * 0.36), size / 2, size / 2)
    img.save(os.path.join(OUT, name))
    return img


def highlight_cover(word, fname):
    W, H = 1080, 1920
    img = grain(Image.new("RGB", (W, H), PAPER), 4)
    size = 200
    while F("serif", size).getlength(word) > 640:
        size -= 4
    img = word_on_marker(img, word, size, W / 2, H / 2)
    img.save(os.path.join(OUT, f"highlight_{fname}.png"))
    return img


def yt_banner():
    W, H = 2560, 1440
    img = grain(Image.new("RGB", (W, H), INK), 4)
    c = Canvas(img, (0, W, 0, H))
    big, sub, tag = F("serif", 150), F("serif_i", 52), F("serif", 54)
    t1, t2 = "Say This Instead", "The exact words for the moments that cost you money."
    width = max(big.getlength(t1), sub.getlength(t2))
    x = (W - width) / 2
    c.text((x, 690), t1, big, CREAM, anchor="ls", count=False)
    c.text((x, 776), t2, sub, STRIKE_GRAY, anchor="ls", count=False)
    tx = x
    for i, w in enumerate(["Save it.", "Send it.", "Say it."]):
        if i == 2:   # marker painted directly (a multiply pass vanishes on ink)
            ww = tag.getlength(w)
            c.d.polygon([(tx - 10, 868 - 0.70 * tag.size), (tx + ww + 16, 868 - 0.73 * tag.size),
                         (tx + ww + 12, 868 + 0.20 * tag.size), (tx - 12, 868 + 0.22 * tag.size)], fill=HIGHLIGHT)
            c.text((tx, 868), w, tag, INK, anchor="ls", count=False)
        else:
            c.text((tx, 868), w, tag, CREAM, anchor="ls", count=False)
        tx += tag.getlength(w + "  ")
    c.img.save(os.path.join(OUT, "youtube_banner_2560x1440.png"))
    g = c.img.copy()
    ImageDraw.Draw(g).rectangle([(W - 1546) / 2, (H - 423) / 2, (W + 1546) / 2, (H + 423) / 2], outline=(224, 69, 58), width=4)
    g.save("/tmp/v4/banner_guide.png")


if __name__ == "__main__":
    a = avatar()
    avatar(800, "youtube_avatar_800.png")
    a.resize((110, 110), Image.LANCZOS).save("/tmp/v4/avatar_110.png")
    for w, fn in (("Start here", "start_here"), ("Scripts", "scripts"), ("Reply all", "reply_all")):
        highlight_cover(w, fn)
    yt_banner()
    print(sorted(os.listdir(OUT)))
