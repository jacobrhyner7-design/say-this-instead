"""Say This Instead v2 templates (Jacob approved Dec 11, 2026).

Cover slide: the tense moment as an illustration (flat editorial style) with the hook on top.
Inner slides: plain light background, one dark text color, the bad line struck through in gray,
the "Say this instead" line in one accent color, hook 64pt+, script 48pt+, handle in the same spot on every slide.
Alternate template ("message"): the bad line vs the better line as a mock chat message, A/B tested against "plain".

Formats: A swap carousel (7 slides), B slide reel (8 to 12 s), C objection carousel (7 slides).
Sizes: Instagram/Facebook carousels 1080x1350, TikTok slides and all reels 1080x1920.
"""
import os, re, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
F = lambda n: os.path.join(HERE, "fonts", n)

BG = (250, 247, 241)
INK = (33, 37, 58)
GRAY = (150, 150, 158)
ACCENT = (176, 116, 14)        # the only accent: the "Say this instead" line
LINE = (226, 221, 210)
HANDLE = "@saythis.instead"
W = 1080


def _font(name, size, weight=None):
    f = ImageFont.truetype(F(name), size)
    if weight:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def bold(s): return _font("Poppins-Bold.ttf", s)
def medium(s): return _font("Poppins-Medium.ttf", s)
def serif(s): return _font("Lora-Variable.ttf", s, 650)


def wrap(d, text, font, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit(d, text, name, size, width, max_lines, min_size):
    """Largest size from `size` down to `min_size` that fits in max_lines."""
    while size >= min_size:
        f = _font(name, size) if name != "serif" else serif(size)
        ls = wrap(d, text, f, width)
        if len(ls) <= max_lines:
            return f, ls, size
        size -= 2
    f = _font(name, min_size) if name != "serif" else serif(min_size)
    return f, wrap(d, text, f, width), min_size


def safe(H):
    """Top and bottom of the text area: clear of the handle and, on 9:16, of TikTok's buttons and caption."""
    return (230, 1180) if H == 1350 else (330, 1480)


def canvas(H):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    hy = 110 if H == 1350 else 200
    d.text((W / 2, hy), HANDLE, font=medium(30), fill=INK, anchor="mm")   # same spot on every slide
    return img, d


def label(d, x, y, text, color):
    d.text((x, y), text.upper(), font=bold(30), fill=color)
    return y + 62


def block(d, x, y, lines, font, fill, gap=1.22, strike=False):
    lh = int(font.size * gap)
    for ln in lines:
        d.text((x, y), ln, font=font, fill=fill)
        if strike:
            wdt = d.textlength(ln, font=font)
            ym = y + int(font.size * 0.58)
            d.line([(x - 4, ym), (x + wdt + 4, ym)], fill=fill, width=max(4, font.size // 14))
        y += lh
    return y


def centered(H, height):
    top, bot = safe(H)
    return top + max(0, (bot - top - height) // 2)


X, TW = 96, W - 192


def slide_text(H, parts):
    """parts: list of (kind, text). kinds: label_ink, label_gray, label_accent, body, bad, script, big."""
    img, d = canvas(H)
    laid, total = [], 0
    for kind, text in parts:
        if kind.startswith("label"):
            laid.append((kind, text, None, None)); total += 62
        else:
            spec = {"body": ("Poppins-Medium.ttf", 60, 6, 48, INK),
                    "bad": ("Poppins-Medium.ttf", 62, 5, 48, GRAY),
                    "script": ("Poppins-Bold.ttf", 72, 7, 48, ACCENT),
                    "big": ("Poppins-Bold.ttf", 74, 5, 64, INK)}[kind]
            f, ls, sz = fit(d, text, spec[0], spec[1], TW, spec[2], spec[3])
            laid.append((kind, ls, f, spec[4])); total += int(sz * 1.22) * len(ls) + 54
    y = centered(H, total)
    for kind, a, f, col in laid:
        if kind.startswith("label"):
            c = {"label_ink": INK, "label_gray": GRAY, "label_accent": ACCENT}[kind]
            y = label(d, X, y, a, c)
        else:
            y = block(d, X, y, a, f, col, strike=(kind == "bad")) + 54
    return img


def cover(H, hook, picture):
    """The tense moment as the illustration, hook on the plain wall above the people (64pt+)."""
    hy = 110 if H == 1350 else 200
    probe = ImageDraw.Draw(Image.new("RGB", (W, H)))
    f, ls, sz = fit(probe, hook, "serif", 82, TW, 4, 64)
    lh = int(sz * 1.18)
    top = hy + 70
    text_bottom = top + lh * len(ls) + 50
    src = Image.open(picture).convert("RGB")
    full = src.resize((W, round(src.height * W / src.width)))
    # pick the crop that keeps the most picture while every face sits below the hook
    try:
        from make_video import find_faces
        faces = find_faces(full)
    except Exception:
        faces = []
    spare = max(0, full.height - H)
    y0 = int(spare * 0.62)
    if faces:
        y0 = min(y0, max(0, int(min(f_[1] for f_ in faces)) - text_bottom))
    if full.height < H:
        img = ImageOps.fit(src, (W, H))
    else:
        img = full.crop((0, y0, W, y0 + H))
    # a soft wash so the hook always reads, even where the wall is busy
    wash = Image.new("L", (W, H), 0)
    ImageDraw.Draw(wash).rectangle([0, 0, W, top + lh * len(ls) + 90], fill=190)
    from PIL import ImageFilter
    img = Image.composite(Image.new("RGB", (W, H), BG), img, wash.filter(ImageFilter.GaussianBlur(40)))
    d = ImageDraw.Draw(img)
    d.text((W / 2, hy), HANDLE, font=medium(30), fill=INK, anchor="mm")
    y = top
    for ln in ls:
        d.text((W / 2, y), ln, font=f, fill=INK, anchor="ma")
        y += lh
    return img


def bubble(d, x, y, text, font, fill, outline, txt, width, align="right", strike=False):
    ls = wrap(d, text, font, width - 80)
    lh = int(font.size * 1.28)
    h = lh * len(ls) + 64
    bw = min(width, int(max(d.textlength(l, font=font) for l in ls)) + 80)
    x0 = x + width - bw if align == "right" else x
    d.rounded_rectangle([x0, y, x0 + bw, y + h], radius=42, fill=fill, outline=outline, width=4 if outline else 0)
    ty = y + 32
    for ln in ls:
        d.text((x0 + 40, ty), ln, font=font, fill=txt)
        if strike:
            wdt = d.textlength(ln, font=font); ym = ty + int(font.size * 0.58)
            d.line([(x0 + 36, ym), (x0 + 44 + wdt, ym)], fill=txt, width=max(4, font.size // 14))
        ty += lh
    return y + h


def slide_message(H, who, incoming, mine, good):
    """Mock chat: the other person's message, then your reply (struck gray = don't send, accent = send this)."""
    def draw(d, top, card_bottom):
        x, w = 70, W - 140
        head = 96
        if card_bottom:
            d.rounded_rectangle([x, top, x + w, card_bottom], radius=48, fill=(255, 255, 255), outline=LINE, width=3)
            d.line([(x, top + head), (x + w, top + head)], fill=LINE, width=3)
            d.ellipse([x + 36, top + 22, x + 88, top + 74], fill=LINE)
            d.text((x + 108, top + 48), who, font=bold(34), fill=INK, anchor="lm")
        y = top + head + 50
        if incoming:
            y = bubble(d, x + 36, y, incoming, medium(48), (238, 236, 231), None, INK, int(w * 0.78), align="left") + 60
        if good:
            y = label(d, x + 40, y, "Send this instead", ACCENT) - 6
            y = bubble(d, x + 36, y, mine, bold(56), (252, 244, 228), ACCENT, ACCENT, w - 72)
        else:
            y = label(d, x + 40, y, "Don't send", GRAY) - 6
            y = bubble(d, x + 36, y, mine, medium(52), (246, 245, 242), None, GRAY, w - 72, strike=True)
        return y + 56
    probe = ImageDraw.Draw(Image.new("RGB", (W, H)))
    height = draw(probe, 0, None)
    img, d = canvas(H)
    top = centered(H, height)
    d2 = ImageDraw.Draw(img)
    end = draw(ImageDraw.Draw(Image.new("RGB", (W, H))), top, None)
    draw(d2, top, end)
    return img


WHO = {"Raises, reviews and promotions": "Manager", "Job offers and salary negotiation": "Recruiter",
       "Bosses, coworkers and meetings": "Boss", "Clients and freelancing": "Client",
       "Sales and objections": "Prospect", "Money talks": "Group chat"}


def slides(p, H):
    """All slides of a post at height H (1350 for Instagram/Facebook, 1920 for TikTok and reels)."""
    pic = os.path.join(ROOT, "engine", "scenes", p["cover_file"])
    out = [cover(H, p["hook"], pic)]
    if p["format"] in ("A", "B"):
        out.append(slide_text(H, [("label_ink", "The moment"), ("body", p["moment"])]))
        if p.get("template") == "message":
            who = p.get("who") or WHO.get(p["pillar"], "Boss")
            incoming = p.get("incoming")
            out.append(slide_message(H, who, incoming, p["dont"], good=False))
            out.append(slide_message(H, who, incoming, p["say"], good=True))
        else:
            out.append(slide_text(H, [("label_gray", "Don't say"), ("bad", p["dont"])]))
            out.append(slide_text(H, [("label_accent", "Say this instead"), ("script", p["say"])]))
        out.append(slide_text(H, [("label_ink", "Why it works"), ("body", p["why"])]))
        if p.get("variant"):
            out.append(slide_text(H, [("label_ink", p["variant"][0]), ("script", p["variant"][1])]))
    else:  # C objection carousel
        for theirs, yours in p["pairs"]:
            out.append(slide_text(H, [("label_gray", "If they say"), ("body", theirs),
                                      ("label_accent", "You say"), ("script", yours)]))
    out.append(slide_text(H, [("big", f"SAVE this for your next {p['save_moment']}."),
                              ("big", f"SEND this to {p['send_to']}.")]))
    return out


def render(p, outdir):
    """Writes ig_NN.jpg (1080x1350) and tt_NN.jpg (1080x1920); for format B also reel.mp4 (1080x1920)."""
    os.makedirs(outdir, exist_ok=True)
    ig, tt = [], []
    for i, im in enumerate(slides(p, 1350), 1):
        f = os.path.join(outdir, f"ig_{i:02d}.jpg"); im.save(f, quality=92); ig.append(f)
    tall = slides(p, 1920)
    for i, im in enumerate(tall, 1):
        f = os.path.join(outdir, f"tt_{i:02d}.jpg"); im.save(f, quality=92); tt.append(f)
    reel = None
    if p["format"] == "B":
        reel = os.path.join(outdir, "reel.mp4")
        make_reel(p, tt, reel)
    return {"ig": ig, "tt": tt, "reel": reel}


def make_reel(p, tt, out, music=None):
    """8 to 12 s slide reel: cover, don't, say, why, save/send (2 to 3 s a card), low music, no voice."""
    msg = p.get("template") == "message"
    picks = [0, 2, 3, 4, len(tt) - 1]
    durs = [2.2, 2.2, 3.4, 2.0, 1.8]
    cards = [(tt[i], dd) for i, dd in zip(picks, durs)]
    lst = out + ".txt"
    with open(lst, "w") as fh:
        for f, dd in cards:
            fh.write(f"file '{f}'\nduration {dd}\n")
        fh.write(f"file '{cards[-1][0]}'\n")
    music = music or pick_music(p)
    total = sum(dd for _, dd in cards)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst]
    if music:
        cmd += ["-i", music, "-filter_complex",
                f"[1:a]volume=0.22,afade=t=in:d=0.4,afade=t=out:st={total - 0.8:.2f}:d=0.8[a]",
                "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "160k"]
    cmd += ["-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-t", f"{total:.2f}", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    os.remove(lst)
    return out


def pick_music(p):
    d = os.path.join(HERE, "music", "emotional")
    try:
        fs = sorted(f for f in os.listdir(d) if f.endswith(".m4a") and f.split("_")[0] in ("uplift", "nostalgia", "comfort"))
    except FileNotFoundError:
        return None
    return os.path.join(d, fs[sum(map(ord, p["date"])) % len(fs)]) if fs else None


def giveaway(p):
    """No-giveaway rule: the hook may quote the bad line or their line, never the replacement script."""
    def grams(s, n=4):
        w = re.findall(r"[a-z0-9']+", s.lower())
        return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}
    scripts = [p.get("say", "")] + [b for _, b in p.get("pairs", [])] + ([p["variant"][1]] if p.get("variant") else [])
    return bool(grams(p["hook"]) & grams(" ".join(scripts)))


def caption(p):
    """Line 1 the moment (not the answer), the script in plain text, why it works, SAVE / SEND, up to 5 tags."""
    if p["format"] == "C":
        body = "\n".join(f"If they say: \"{a}\"\nYou say: \"{b}\"\n" for a, b in p["pairs"]).strip()
        lines = [p["hook"], "", body]
    else:
        lines = [p["hook"], "", "Don't say: \"" + p["dont"].strip("()") + "\"" if not p["dont"].startswith("(") else "Don't: " + p["dont"].strip("()"),
                 "Say this instead: \"" + p["say"] + "\"", "", p["why"]]
    lines += ["", f"SAVE this for your next {p['save_moment']}.", f"SEND this to {p['send_to']}.", "",
              " ".join(p["tags"][:5])]
    return "\n".join(lines)
