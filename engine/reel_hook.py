"""Say This Instead wide-net HOOK reels (Jacob, Dec 26, format "v4h"). Reels only, 2 experiment reels a week.

Same brand and finish as v4 (Ink and Highlighter, red pen strike, yellow highlighter, Brian's voice, recap card with
save/send, 15 to 22 s, hard cut), but the first 3 to 6 seconds are a high-stakes visual pattern interrupt that anyone
scrolling understands, and the better line is never shown or said before second 6.

Shape:
  0.0 s   concept scene already moving (no cover intro, no setup): one crisp on-screen line with the stakes word in
          REDPEN or HIGHLIGHT, the prop doing the explaining, and the voice starting at 0.0 with hook_vo.
  setup   setup_vo raises the stakes; the weak reply sits in STRIKE_GRAY and is red-struck as the setup ends.
  >= 6 s  "Say this instead." then each better line with the yellow highlighter sweep (says: 1 or 2 lines).
  last    recap card with the better lines and the save/send pill, hard cut.

Queue item fields (kind "reel", "format": "v4h", "experiment": "hook", "hook_concept": 1 to 6):
  concept    "price_tag" | "landlord_text" (more concepts are added as they are greenlit)
  hook_text  on-screen line; wrap the stakes words in [r]...[/r] (REDPEN) or [h]...[/h] (HIGHLIGHT)
  hook_vo    first spoken line (from 0.0 s);  setup_vo  second spoken line (raises the stakes, no answer)
  weak       the weak reply (struck);  says  [better line, optional second line] (max 12 words each)
  concept props: price_tag -> tag_text ("$4,000"), weak_label ("YOU SAID")
                 landlord_text -> sender ("LANDLORD"), message ("Rent is going up [r]$200[/r].")
  share, caption_share, lead, tags, cover_title (thumbnail line, optional)
"""
import json, os, re, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw
import cv2

import brand as B
from brand import F, fit, smart, W, X0, X1, INK, INK_2, CREAM, PAPER, HIGHLIGHT, REDPEN, STRIKE_GRAY, TEXT_2
import reel_v4 as R

H, FPS, SR = R.H, R.FPS, R.SR
MIN_S, MAX_S, RECAP_S = 15.0, 22.0, 2.4   # hook reels hold the recap a little longer (length margin)
ANSWER_AFTER = 6.0
CONCEPTS = ("price_tag", "reply_all", "cake_text", "split_bill", "landlord_text", "options")   # hook_concept 1 to 6


# ---------------------------------------------------------------- sound
def sfx_click(seed):
    n = int(0.03 * SR); x = R._noise(n, seed); t = np.arange(n) / SR
    return (np.diff(np.concatenate([[0], x])) * np.exp(-t / 0.004) * 0.10).astype(np.float32)


def sfx_ding():
    n = int(0.6 * SR); t = np.arange(n) / SR
    y = (np.sin(2 * np.pi * 1318 * t) + 0.5 * np.sin(2 * np.pi * 1976 * t)) * np.exp(-t / 0.18)
    return (y * 0.08).astype(np.float32)


# ---------------------------------------------------------------- picture helpers
def ink_bg(seed=7):
    """INK paper with soft grain and a slow light falloff: always moving under _push (background motion rule)."""
    rng = np.random.default_rng(seed)
    g = rng.normal(0, 1, (H // 4, W // 4)).astype(np.float32)
    g = cv2.resize(cv2.GaussianBlur(g, (0, 0), 1.2), (W, H), interpolation=cv2.INTER_CUBIC)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    light = 1.0 - 0.55 * np.clip(np.hypot((xx - W * 0.35) / W, (yy - H * 0.3) / H) * 1.3, 0, 1)
    base = np.array(INK, np.float32)[None, None, :] + np.array([10, 10, 12], np.float32)[None, None, :] * light[..., None]
    img = base + g[..., None] * 3.2
    return cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)


class Sprite:
    def __init__(self, rgba):
        a = np.asarray(rgba); c = cv2.cvtColor(a, cv2.COLOR_RGBA2BGRA).astype(np.float32)
        self.rgb, self.al = c[..., :3], c[..., 3:] / 255.0; self.h, self.w = a.shape[:2]

    def at(self, frame, cx, cy, alpha=1.0):
        x0, y0 = int(cx - self.w / 2), int(cy - self.h / 2)
        fx0, fy0, fx1, fy1 = max(0, x0), max(0, y0), min(W, x0 + self.w), min(H, y0 + self.h)
        if fx1 <= fx0 or fy1 <= fy0 or alpha <= 0:
            return
        sx0, sy0 = fx0 - x0, fy0 - y0
        rgb = self.rgb[sy0:sy0 + fy1 - fy0, sx0:sx0 + fx1 - fx0]; a = self.al[sy0:sy0 + fy1 - fy0, sx0:sx0 + fx1 - fx0] * alpha
        roi = frame[fy0:fy1, fx0:fx1].astype(np.float32)
        frame[fy0:fy1, fx0:fx1] = (roi * (1 - a) + rgb * a).astype(np.uint8)


def _runs(text, base):
    """'Rent is going up [r]$200[/r].' -> [(chunk, color)]"""
    out = []
    for part in re.split(r"(\[r\].*?\[/r\]|\[h\].*?\[/h\])", text):
        if not part:
            continue
        m = re.match(r"\[(r|h)\](.*)\[/\1\]", part)
        out.append((m.group(2), REDPEN if m.group(1) == "r" else HIGHLIGHT) if m else (part, base))
    return out


def plain(text):
    return re.sub(r"\[/?[rh]\]", "", text)


def colored_lines(d, text, font_name, hi, lo, width, max_lines, y_top, base, stroke=0, center=True):
    """Draw colour-run text wrapped to lines; returns the bottom y."""
    f, ls = fit(plain(text), font_name, hi, lo, width, max_lines)
    runs = _runs(text, base); flat = []
    for chunk, col in runs:
        for ch in chunk:
            flat.append((ch, col))
    k = 0; lh = int(f.size * 1.18); y = y_top + int(f.size * 0.9)
    for ln in ls:
        while k < len(flat) and flat[k][0] == " " and not ln.startswith(" "):
            k += 1
        segs = []
        for ch in ln:
            col = flat[k][1] if k < len(flat) else base; k += 1
            if segs and segs[-1][1] == col:
                segs[-1][0] += ch
            else:
                segs.append([ch, col])
        tw = f.getlength(smart(ln)); x = R.CX - tw / 2 if center else X0
        for s, col in segs:
            d.text((x, y), smart(s), font=f, fill=col + (255,), anchor="ls",
                   stroke_width=stroke, stroke_fill=INK + (255,))
            x += f.getlength(smart(s))
        y += lh
    return y - lh + int(f.size * 0.3)


def hook_line_layer(p):
    L = R.Layer()
    colored_lines(L.d, p["hook_text"], "anton", 74, 54, R.SAFE_X1 - R.SAFE_X0, 3, R.SAFE_TOP + 20, CREAM, stroke=4)   # safe zone (Dec 28)
    return L.done()


def price_tag_sprite(text, label="CONTRACTOR QUOTE"):
    w, h = 560, 300
    im = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    ox, oy = 40, 40
    d.polygon([(ox + 70, oy), (ox + w, oy), (ox + w, oy + h), (ox + 70, oy + h), (ox, oy + h / 2)], fill=PAPER + (255,))
    d.ellipse((ox + 42, oy + h / 2 - 16, ox + 74, oy + h / 2 + 16), fill=INK + (255,))
    d.line([(ox + 58, oy + h / 2), (ox - 30, oy + h / 2 - 70)], fill=STRIKE_GRAY + (255,), width=4)
    f = F("anton", 150)
    while f.getlength(text) > w - 140 and f.size > 80:
        f = F("anton", f.size - 6)
    cx = ox + 70 + (w - 70) / 2
    if label:   # small label for silent scrollers (Jacob, Dec 27)
        fl = F("inter_b", 30); d.text((cx, oy + 62), label.upper(), font=fl, fill=REDPEN + (255,), anchor="ms")
    d.text((cx, oy + h / 2 + f.size * 0.36 + (22 if label else 0)), text, font=f, fill=INK + (255,), anchor="ms")
    im = im.rotate(-6, resample=Image.BICUBIC, expand=True)
    return Sprite(im)


def bubble_layer(sender, message, y_top):
    L = R.Layer(); d = L.d
    fl = F("inter_sb", 30); d.text((X0 + 6, y_top), sender.upper(), font=fl, fill=STRIKE_GRAY + (255,), anchor="ls")
    f, ls = fit(plain(message), "inter_sb", 60, 48, X1 - X0 - 200, 3)
    lh = int(f.size * 1.25); bh = len(ls) * lh + 50
    bw = max(f.getlength(smart(l)) for l in ls) + 70
    d.rounded_rectangle((X0, y_top + 18, X0 + bw, y_top + 18 + bh), 34, fill=PAPER + (255,))
    d.polygon([(X0 + 6, y_top + 18 + bh - 30), (X0 - 14, y_top + 18 + bh + 8), (X0 + 40, y_top + 18 + bh - 4)], fill=PAPER + (255,))
    # colour runs on one or more lines (left aligned inside the bubble)
    runs = _runs(message, INK); flat = [(ch, c) for chunk, c in runs for ch in chunk]; k = 0
    y = y_top + 18 + 25 + int(f.size * 0.9)
    for ln in ls:
        while k < len(flat) and flat[k][0] == " " and not ln.startswith(" "):
            k += 1
        x = X0 + 35
        for ch in ln:
            col = flat[k][1] if k < len(flat) else INK; k += 1
            d.text((x, y), ch, font=f, fill=col + (255,), anchor="ls"); x += f.getlength(ch)
        y += lh
    return L.done(), y_top + 18 + bh


def reply_box(y_top, text, cursor_on, struck=0.0, seed="rb"):
    L = R.Layer(); d = L.d; h = 150
    d.rounded_rectangle((X0, y_top, X1, y_top + h), 30, fill=INK_2 + (255,), outline=STRIKE_GRAY + (255,), width=3)
    f = F("inter_sb", 58); x = X0 + 40; y = y_top + h / 2 + f.size * 0.35
    if text:
        d.text((x, y), smart(text), font=f, fill=STRIKE_GRAY + (255,), anchor="ls"); x += f.getlength(smart(text))
    if cursor_on:
        d.rectangle((x + 6, y - f.size * 0.85, x + 11, y + f.size * 0.12), fill=HIGHLIGHT + (255,))
    if struck > 0 and text:
        w = f.getlength(smart(text))
        B.pen_strike(d, X0 + 30, X0 + 30 + (w + 20) * struck, y - f.size * 0.33, seed, color=REDPEN, width=7)
    return L.done()


def sfx_thump():
    n = int(0.35 * SR); t = np.arange(n) / SR
    y = np.sin(2 * np.pi * (90 - 40 * t) * t) * np.exp(-t / 0.07) + R._noise(n, 77) * np.exp(-t / 0.02) * 0.3
    return (y * 0.35).astype(np.float32)


def email_layer(to, subject, body, sent_scale=None):
    """REPLY ALL email card (PAPER) with a SEND button; sent_scale: None (no stamp) or the stamp's scale."""
    L = R.Layer(); d = L.d; x0, x1, y0 = X0, X1, 520
    d.rounded_rectangle((x0, y0, x1, y0 + 520), 28, fill=PAPER + (255,))
    fs = F("inter_sb", 32); fb = F("inter_m", 46)
    d.text((x0 + 40, y0 + 70), "To:", font=fs, fill=STRIKE_GRAY + (255,), anchor="ls")
    d.text((x0 + 110, y0 + 70), to, font=fs, fill=INK + (255,), anchor="ls")
    d.line([(x0 + 30, y0 + 95), (x1 - 30, y0 + 95)], fill=(220, 214, 202, 255), width=2)
    d.text((x0 + 40, y0 + 145), smart(subject), font=F("inter_b", 36), fill=INK + (255,), anchor="ls")
    f, ls = fit(body, "inter_m", 50, 40, x1 - x0 - 80, 3); y = y0 + 230
    rows = []
    for ln in ls:
        d.text((x0 + 40, y), smart(ln), font=f, fill=INK + (255,), anchor="ls")
        rows.append((x0 + 40, y, f.getlength(smart(ln)), f.size, -f.size * 0.33)); y += int(f.size * 1.3)
    d.rounded_rectangle((x1 - 230, y0 + 420, x1 - 40, y0 + 490), 35, fill=(0x2F, 0x6F, 0xE0, 255))
    d.text((x1 - 135, y0 + 467), "SEND", font=F("inter_b", 34), fill=(255, 255, 255, 255), anchor="ms")
    return L.done(), rows


def stamp_sprite(text="SENT"):
    im = Image.new("RGBA", (520, 240), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 20, 500, 220), 24, outline=REDPEN + (255,), width=14)
    d.text((260, 165), text, font=F("anton", 150), fill=REDPEN + (255,), anchor="ms")
    return im.rotate(12, resample=Image.BICUBIC, expand=True)


def cursor_sprite():
    im = Image.new("RGBA", (60, 80), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.polygon([(4, 4), (4, 64), (20, 50), (32, 76), (42, 71), (30, 46), (52, 46)], fill=(255, 255, 255, 255), outline=INK + (255,))
    return Sprite(im)


def cake_layer(t):
    """A lit birthday cake with an envelope labeled I QUIT on top (concept 3). Flames flicker with t."""
    L = R.Layer(); d = L.d; cx, base = W // 2, 1180
    d.ellipse((cx - 330, base - 30, cx + 330, base + 40), fill=(0x2A, 0x2D, 0x33, 255))           # plate
    d.rectangle((cx - 260, base - 230, cx + 260, base), fill=PAPER + (255,))                        # cake
    d.rectangle((cx - 260, base - 250, cx + 260, base - 200), fill=HIGHLIGHT + (255,))              # frosting
    for k in range(9):
        x = cx - 240 + k * 60
        d.ellipse((x - 18, base - 220, x + 18, base - 180), fill=HIGHLIGHT + (255,))
    for k, x in enumerate((cx - 170, cx - 60, cx + 60, cx + 170)):
        d.rectangle((x - 9, base - 340, x + 9, base - 250), fill=REDPEN + (255,))
        fl = 1 + 0.18 * np.sin(t * 17 + k * 1.7)
        d.ellipse((x - 13, base - 340 - 46 * fl, x + 13, base - 336), fill=(255, 214, 102, 255))
        d.ellipse((x - 6, base - 340 - 26 * fl, x + 6, base - 338), fill=(255, 250, 230, 255))
    ex0, ey0 = cx - 210, base - 520                                                                 # envelope
    d.polygon([(ex0, ey0), (ex0 + 420, ey0 - 22), (ex0 + 432, ey0 + 230), (ex0 + 10, ey0 + 252)], fill=CREAM + (255,))
    d.line([(ex0, ey0), (ex0 + 216, ey0 + 120), (ex0 + 420, ey0 - 22)], fill=STRIKE_GRAY + (255,), width=4)
    d.text((cx + 6, ey0 + 190), "I QUIT", font=F("anton", 96), fill=INK + (255,), anchor="ms")
    return L.done()


def receipt_layer(items, total_a, total_b, t):
    """Split restaurant bill on PAPER with two amounts and a hovering pen (concept 4)."""
    L = R.Layer(); d = L.d; x0, x1, y0 = 230, 850, 500
    d.polygon([(x0, y0)] + [(x0 + (x1 - x0) * k / 12, y0 + 760 + (14 if k % 2 else 0)) for k in range(13)] + [(x1, y0)],
              fill=PAPER + (255,))
    fh = F("inter_b", 40); fi = F("inter_m", 36); fa = F("anton", 64)
    d.text((W / 2, y0 + 70), "TABLE 12", font=fh, fill=INK + (255,), anchor="ms")
    y = y0 + 150
    for name, amt in items:
        d.text((x0 + 40, y), name, font=fi, fill=TEXT_2 + (255,), anchor="ls")
        d.text((x1 - 40, y), amt, font=fi, fill=TEXT_2 + (255,), anchor="rs"); y += 56
    d.line([(x0 + 30, y), (x1 - 30, y)], fill=STRIKE_GRAY + (255,), width=3); y += 90
    d.text((x0 + 40, y), "YOU", font=fh, fill=INK + (255,), anchor="ls"); d.text((x1 - 40, y), total_a, font=fa, fill=REDPEN + (255,), anchor="rs"); y += 100
    d.text((x0 + 40, y), "FRIEND", font=fh, fill=INK + (255,), anchor="ls"); d.text((x1 - 40, y), total_b, font=fa, fill=INK + (255,), anchor="rs")
    px, py = x1 + 30 + 14 * np.sin(t * 3.1), y0 + 600 + 12 * np.sin(t * 4.3)                        # pen hovering beside the totals
    d.polygon([(px, py), (px + 22, py - 30), (px + 170, py - 230), (px + 200, py - 205), (px + 52, py - 6)], fill=INK_2 + (255,), outline=CREAM + (255,))
    d.polygon([(px, py), (px + 22, py - 30), (px + 52, py - 6)], fill=REDPEN + (255,))
    return L.done()


def options_layer(question, chips, shown, struck):
    """Boss line in DM Serif with A / B / C chips (concept 6). shown: chips visible; struck: {index: progress}."""
    L = R.Layer(); d = L.d
    fl = F("inter_sb", 30); d.text((X0 + 6, 520), "BOSS", font=fl, fill=STRIKE_GRAY + (255,), anchor="ls")
    f, ls = fit(question, "serif", 66, 52, X1 - X0 - 80, 3); y = 600
    bh = len(ls) * int(f.size * 1.2) + 50
    d.rounded_rectangle((X0, 540, X1, 540 + bh), 30, fill=PAPER + (255,))
    for ln in ls:
        d.text((X0 + 40, y), smart(ln), font=f, fill=INK + (255,), anchor="ls"); y += int(f.size * 1.2)
    cy = 540 + bh + 80; fc = F("inter_b", 52)
    for k, txt in enumerate(chips[:shown]):
        w = fc.getlength(smart(txt)) + 80; x = (W - w) / 2
        d.rounded_rectangle((x, cy, x + w, cy + 96), 48, fill=INK_2 + (255,), outline=CREAM + (255,), width=3)
        d.text((W / 2, cy + 66), smart(txt), font=fc, fill=CREAM + (255,), anchor="ms")
        if struck.get(k, 0) > 0:
            B.pen_strike(d, x + 20, x + 20 + (w - 40) * struck[k], cy + 48, f"chip{k}", color=REDPEN, width=8)
        cy += 130
    return L.done()


# ---------------------------------------------------------------- render
def script(p):
    return [p["hook_vo"], p["setup_vo"], "Say this instead."] + [f"\u201c{s}\u201d" for s in p["says"]]


def check(p):
    errs = []
    for k in ("concept", "hook_text", "hook_vo", "setup_vo", "weak", "says"):
        if not p.get(k):
            errs.append(f"{k} is required")
    if p.get("concept") not in CONCEPTS:
        errs.append(f"unknown concept {p.get('concept')}")
    if not 1 <= len(p.get("says", [])) <= 2:
        errs.append("1 or 2 better lines")
    for s in p.get("says", []):
        if len(s.split()) > 12:
            errs.append(f"better line too long: {s}")
    if len(plain(p.get("hook_text", "")).split()) > 10:
        errs.append("hook_text must read in 1 second (10 words max)")
    if "[r]" not in p.get("hook_text", "") + p.get("message", "") + str(p.get("tag_text", "")) and "[h]" not in p.get("hook_text", ""):
        if p.get("concept") not in ("price_tag", "split_bill"):
            errs.append("mark the stakes word in REDPEN or HIGHLIGHT ([r]..[/r] or [h]..[/h])")
    low = (p.get("hook_vo", "") + " " + p.get("setup_vo", "") + " " + plain(p.get("hook_text", ""))).lower()
    for s in p.get("says", []):
        if s.lower()[:25] in low:
            errs.append("the better line shows up before second 6")
    if "\u2014" in json.dumps(p, ensure_ascii=False):
        errs.append("em dash")
    return errs


def render(p, out_mp4, music=None, workdir=None, voice_fn=None):
    wd = workdir or tempfile.mkdtemp(); os.makedirs(wd, exist_ok=True)
    errs = check(p)
    if errs:
        return {"errors": errs}
    vo, spans, words = R.voice_track(script(p), wd, voice_fn)
    speech_end = spans[-1][1]
    recap_t = speech_end + 0.25
    total = round(recap_t + RECAP_S, 3)
    if not MIN_S <= total <= MAX_S:
        errs.append(f"length {total:.1f} s (must be {MIN_S:.0f} to {MAX_S:.0f} s)")
    ans_t = spans[3][0]
    if ans_t < ANSWER_AFTER:
        errs.append(f"the better line starts at {ans_t:.1f} s; it must come after {ANSWER_AFTER:.0f} s (lengthen setup_vo)")
    setup_a, setup_b = spans[1]
    strike_t = max(setup_a + 0.4, setup_b - 0.35)
    strike_t = min(strike_t, spans[2][0] - 0.6)         # the strike finishes before the box clears
    say_t = spans[2][0]

    bg = ink_bg(); hook = hook_line_layer(p)
    errs += R.safe_errors(hook)
    sfx = np.zeros(int((total + 1) * SR), np.float32)
    def put(x, t):
        i = int(t * SR); sfx[i:i + len(x)] += x[:max(0, len(sfx) - i)]

    c = p["concept"]
    if c == "price_tag":
        tag = price_tag_sprite(p.get("tag_text", "$4,000"), p.get("tag_label", "CONTRACTOR QUOTE"))
        _c = R.CREAM; R.CREAM = STRIKE_GRAY              # the weak line sits in STRIKE_GRAY (Jacob, Dec 26)
        try:
            weakL, wrows, _ = R.phrase_layers(p["weak"], "dont", 1180, "weak")
        finally:
            R.CREAM = _c
        lab = R.Layer(); R._label(lab.d, p.get("weak_label", "YOU SAID"), STRIKE_GRAY, 1060); lab = lab.done()
        slide_a, slide_b = 0.5, 2.5            # Jacob, Dec 27: the tag starts leaving at 0.5 s and is gone by 2.5 s
        put(R.sfx_whoosh(0.6, seed=4), slide_a + 0.6)
    elif c == "reply_all":
        em, erows = email_layer(p.get("to", "All Staff (43)"), p.get("subject", "Re: Re: Q3 timeline"), p["weak"])
        stamp = stamp_sprite(); cur_s = cursor_sprite()
        click_t, stamp_t = 0.8, 1.15
        put(sfx_click(5), click_t); put(sfx_thump(), stamp_t)
    elif c == "split_bill":
        _c = R.CREAM; R.CREAM = STRIKE_GRAY
        try:
            weakL, wrows, _ = R.phrase_layers(p["weak"], "dont", 1440, "weak", small=True)
        finally:
            R.CREAM = _c
        rec_cache = {}
    elif c == "options":
        chips = p.get("chips", ["A: Sure!", "B: I'm swamped.", "C: ???"]); opt_cache = {}
        for k in range(3):
            put(sfx_click(30 + k), 0.25 + 0.3 * k)
        put(R.sfx_pen(seed=12), strike_t - 0.55)
    if c in ("landlord_text", "cake_text"):
        bub, bub_bottom = bubble_layer(p.get("sender", "LANDLORD"), p["message"], 600)
        box_y = bub_bottom + 150
        put(sfx_ding(), 0.0 if c == "landlord_text" else setup_a)
        typed = p["weak"]; ty0, ty1 = setup_a + 0.2, setup_a + 0.2 + min(1.6, 0.07 * len(typed))
        for i in range(len(typed)):
            put(sfx_click(100 + i), ty0 + (ty1 - ty0) * i / max(1, len(typed)))
    put(R.sfx_pen(seed=11), strike_t)

    # better-line layers
    say_lay = []
    for k, s in enumerate(p["says"]):
        T, rows, f = R.phrase_layers(s, "say", 1160, f"say{k}")
        say_lay.append((T, rows, spans[3 + k][0] + 0.12))
        put(R.sfx_swish(seed=20 + k), spans[3 + k][0] + 0.12)
    small_y = (bub_bottom + 75) if c in ("landlord_text", "cake_text") else 740
    small, srows, _ = R.phrase_layers(p["weak"], "dont", small_y, "small", small=True)
    small_strike = R.strike_layer(srows, 1.0, "small")
    sayL = R.Layer(); R._label(sayL.d, "C: SAY THIS" if c == "options" else "SAY THIS INSTEAD", HIGHLIGHT, 880); sayL = sayL.done()
    recap = R.recap_layer({"swaps": [("", s) for s in p["says"]], "share": p.get("share")})
    put(R.sfx_whoosh(0.45, seed=99), max(0, recap_t - 0.15))
    if c in ("landlord_text", "cake_text"):
        bub_small = bub                                  # the landlord's text stays on screen as context

    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                             "-pix_fmt", "yuv420p", os.path.join(wd, "pic.mp4")], stdin=subprocess.PIPE)
    box_cache = {}
    nfr = int(round(total * FPS)); thumb_frame = None
    for fi in range(nfr):
        t = fi / FPS
        if t >= recap_t:
            frame = R._push(bg, 9, min(1, (t - recap_t) / RECAP_S))
            R.comp(frame, recap, alpha=min(1, (t - recap_t) / 0.12), dy=int(max(0, 1 - (t - recap_t) / 0.15) * 30))
            proc.stdin.write(frame.tobytes()); continue
        phase = 0 if t < say_t else 1
        beat = 0 if t < setup_a else (1 if t < say_t else 2 + sum(1 for _, _, h in say_lay if t >= h - 0.12))
        nxt = [setup_a, say_t] + [h - 0.12 for _, _, h in say_lay] + [recap_t]
        a = ([0.0, setup_a, say_t] + [h - 0.12 for _, _, h in say_lay])[beat]
        u = (t - a) / max(0.01, nxt[beat] - a)
        frame = R._push(bg, beat, u)
        R.comp(frame, hook)
        if phase == 0:
            if c == "price_tag":
                e = min(1.0, max(0.0, (t - slide_a) / (slide_b - slide_a))); e = e * e * (3 - 2 * e) * 0.3 + e ** 2 * 0.7
                wob = 10 * np.sin(t * 9) if t < slide_a else 0              # a small shake in the first half second
                if e < 1.0:
                    tag.at(frame, 540 + wob + e * 980, 690 + e * 70)
                R.comp(frame, lab); R.comp(frame, weakL)
                sp = min(1, max(0, (t - strike_t) / 0.40))
                if sp > 0:
                    R.comp(frame, R.strike_layer(wrows, sp, "weak"))
            elif c == "reply_all":
                R.comp(frame, em)
                if t < click_t + 0.1:                                   # cursor glides to SEND and clicks
                    k = min(1, t / click_t); cur_s.at(frame, 560 + 270 * k, 1180 - 190 * k)
                if t >= stamp_t:
                    sc = max(1.0, 1.8 - (t - stamp_t) / 0.12 * 0.8)
                    im = stamp.resize((int(stamp.width * sc / 1.0), int(stamp.height * sc / 1.0)))
                    Sprite(im).at(frame, 600, 1010, alpha=min(1, (t - stamp_t) / 0.06))
                sp = min(1, max(0, (t - strike_t) / 0.40))
                if sp > 0:
                    R.comp(frame, R.strike_layer(erows, sp, "em"))
            elif c == "split_bill":
                k = int(t * 15)
                if k not in rec_cache:
                    rec_cache = {k: receipt_layer(p.get("items", [["Steak", "$42.00"], ["Salad", "$14.50"], ["Drinks", "$24.00"]]),
                                                  p.get("total_you", "$51.25"), p.get("total_friend", "$29.25"), t)}
                R.comp(frame, rec_cache[k]); R.comp(frame, weakL)
                sp = min(1, max(0, (t - strike_t) / 0.40))
                if sp > 0:
                    R.comp(frame, R.strike_layer(wrows, sp, "weak"))
            elif c == "options":
                shown = 3 if t >= 0.85 else (2 if t >= 0.55 else 1)
                st = {0: min(1, max(0, (t - (strike_t - 0.55)) / 0.4)), 1: min(1, max(0, (t - strike_t) / 0.4))}
                key = (shown, round(st[0], 2), round(st[1], 2))
                if key not in opt_cache:
                    opt_cache[key] = options_layer(p.get("question", "Can you take on this extra project?"), chips, shown, st)
                R.comp(frame, opt_cache[key])
            elif c == "cake_text" and t < setup_a:
                R.comp(frame, cake_layer(t))
            else:
                pop = min(1, (t - (0 if c == "landlord_text" else setup_a)) / 0.12); R.comp(frame, bub, alpha=pop, dy=int((1 - pop) * 20))
                n = 0 if t < ty0 else min(len(typed), int(len(typed) * (t - ty0) / max(0.05, ty1 - ty0)) + 1)
                sp = min(1, max(0, (t - strike_t) / 0.40)); cur = (int(t * 2) % 2 == 0) and sp == 0
                key = (n, cur, round(sp, 2))
                if key not in box_cache:
                    box_cache[key] = reply_box(box_y, typed[:n], cur, sp)
                fade = min(1.0, max(0.0, (say_t - t) / 0.18))  # Jacob, Dec 27: box fully gone when SAY THIS INSTEAD lands
                R.comp(frame, box_cache[key], alpha=fade)
            if thumb_frame is None and t >= 1.2:
                thumb_frame = frame.copy()
        else:
            if c in ("landlord_text", "cake_text"):
                R.comp(frame, bub_small, alpha=0.85)
            if c == "options":
                pass                                             # C is revealed as the highlighted line
            R.comp(frame, small, alpha=0.9); R.comp(frame, small_strike, alpha=0.9)
            pop = min(1, (t - say_t) / 0.10); R.comp(frame, sayL, alpha=pop)
            cur = None
            for T, rows, h in say_lay:
                if t >= h - 0.12:
                    cur = (T, rows, h)
            if cur:
                T, rows, h = cur
                hp = min(1, max(0, (t - h) / 0.38)); pp = min(1, (t - (h - 0.12)) / 0.10)
                R.comp(frame, R.highlight_layer(rows, hp, f"h{h}")); R.comp(frame, T, dy=int((1 - pp) * 24))
        proc.stdin.write(frame.tobytes())
    proc.stdin.close(); proc.wait()

    n = int(total * SR); mix = np.zeros(n, np.float32); v = vo[:n]; mix[:len(v)] += v; mix += sfx[:n]
    f = int(0.008 * SR); mix[-f:] *= np.linspace(1, 0, f)
    p_wav = os.path.join(wd, "mix.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", p_wav],
                   input=mix.astype(np.float32).tobytes(), check=True)
    ins = ["-i", os.path.join(wd, "pic.mp4"), "-i", p_wav]
    fc = "[1:a]aformat=channel_layouts=stereo[v]"
    if music:
        ins += ["-stream_loop", "-1", "-i", music]
        fc += ";[2:a]volume=0.10,aformat=channel_layouts=stereo[m];[v][m]amix=inputs=2:duration=first:normalize=0[a]"
    else:
        fc += ";[v]anull[a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", "-movflags", "+faststart", out_mp4],
                   check=True)
    thumb = os.path.splitext(out_mp4)[0] + "_thumb.jpg"
    if thumb_frame is not None:
        cv2.imwrite(thumb, thumb_frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return {"reel": out_mp4, "thumb": thumb, "errors": errs, "duration": total, "answer_at": round(ans_t, 2),
            "strike_at": round(strike_t, 2), "spans": [(round(a, 2), round(b, 2)) for a, b in spans]}


def caption(p):
    lines = [p.get("lead") or plain(p["hook_text"]), "", f"\u274c {p['weak']}"]
    lines += [f"\u2705 {s}" for s in p["says"]]
    lines += ["", p.get("caption_share") or "Save this for the next time. Send it to a friend who needs it.", "",
              " ".join(p.get("tags", []))]
    return "\n".join(lines).strip()
