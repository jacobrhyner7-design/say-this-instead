"""Say This Instead reels, format v4 (Jacob, Dec 19). Carousels are unchanged; this is reels only.

Shape (15 to 22 s, hard cut, no title card inside the video):
  0.0 s   the weak phrase is already on screen and the red pen starts striking it while the voice says the hook
          ("Stop saying 'sorry for the delay' at work."). Voice starts at 0.0 with no silence.
  then    2 or 3 fast swaps: "Instead of '<dont>'" (phrase appears, red pen strikes it, pen sound)
          then "say '<say>'" (yellow highlighter sweeps behind the replacement, swish sound).
  last 2s recap card: all replacement lines at once + the save/send overlay, then a hard cut.
Motion from frame 1: the day's scene picture is always moving (a slow push that changes direction on every beat),
and every beat (about every 1.5 to 2 s) brings new kinetic type. Word-by-word captions follow the voice.
The cover style is used only for the reel's cover image (thumbnail), never inside the video.

Queue item fields (kind "reel", "format": "v4"):
  hook_text  "Sorry for the delay!"                     the weak phrase on screen at frame 0
  hook_vo    "Stop saying 'sorry for the delay' at work." the first spoken line
  swaps      [["Sorry for the delay!", "Thanks for your patience."], ...]   2 or 3 pairs
  share      "SAVE THIS · SEND TO A COWORKER" (one line on the recap card)
  plus keyword / subtitle / cover_file (the reel's own cover image, Dec 16 rule), lead, tags.
"""
import json, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw
import cv2

import brand as B
from brand import F, fit, smart, pen_strike, W, X0, X1, INK, CREAM, HIGHLIGHT, REDPEN, STRIKE_GRAY

H, FPS, SR = 1920, 30, 44100
MIN_S, MAX_S, RECAP_S = 15.0, 22.0, 1.8
CTA_SIZE = 42                   # recap CTA pill: INK #121417 pill, HIGHLIGHT #FFC83D Anton text, same size on every reel
# On-screen text safe zone for reels (Jacob, Dec 28): out of the top 13% (y < 250), the bottom 25% (y > 1440)
# and the right edge where TikTok and Instagram put their buttons (x > 900).
SAFE_X0, SAFE_X1, SAFE_TOP, SAFE_BOTTOM = 90, 900, 250, 1440
CX = (SAFE_X0 + SAFE_X1) / 2
GAP = 0.12                      # breath between spoken pieces


# ---------------------------------------------------------------- sound
def _noise(n, seed):
    return np.random.default_rng(seed).normal(0, 1, n).astype(np.float32)


def sfx_pen(d=0.32, seed=1):
    """Marker scratch: bright noise, fast amplitude flutter, quick decay."""
    n = int(d * SR); x = _noise(n, seed)
    x = np.diff(np.concatenate([[0], x]))                       # tilt to the treble
    t = np.arange(n) / SR
    env = (1 - np.exp(-t / 0.01)) * np.exp(-t / 0.16) * (0.65 + 0.35 * np.sin(2 * np.pi * 38 * t))
    return (x * env * 0.10).astype(np.float32)


def sfx_whoosh(d=0.38, seed=2):
    """Soft air sweep: noise through a moving one-pole filter, rise and fall."""
    n = int(d * SR); x = _noise(n, seed); y = np.zeros(n, np.float32); a = 0.0
    for i in range(n):
        k = 0.02 + 0.25 * (i / n)
        a += k * (x[i] - a); y[i] = a
    t = np.arange(n) / n
    return (y * np.sin(np.pi * t) ** 1.5 * 0.35).astype(np.float32)


def sfx_swish(d=0.28, seed=3):
    """Highlighter pass: softer, lower than the pen."""
    n = int(d * SR); x = _noise(n, seed); y = np.zeros(n, np.float32); a = 0.0
    for i in range(n):
        a += 0.08 * (x[i] - a); y[i] = a
    t = np.arange(n) / n
    return (y * np.sin(np.pi * t) * 0.45).astype(np.float32)


def _decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-af", "silenceremove=start_periods=1:start_threshold=-45dB",
                          "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def _words_for(text, mp3, dur):
    """Word start times from ElevenLabs alignment; even spread if the free voice was used."""
    wj = mp3 + ".words.json"
    words = text.split()
    if os.path.exists(wj):
        got = json.load(open(wj))
        if got:
            t0 = got[0][1] or 0.0           # leading silence was trimmed, shift to match
            return [[w, max(0.0, (s or 0) - t0)] for w, s in got]
    return [[w, dur * i / max(1, len(words))] for i, w in enumerate(words)]


def eleven_speaker(voice_id, model="eleven_multilingual_v2", stability=0.50, similarity=0.78, speed=1.08, strict=False):
    """An ElevenLabs voice with fixed settings (Jacob, Dec 19 voice test: Chris, Brian, Daniel)."""
    import voice as V

    def speak(text, out_mp3, hook=False):
        old = dict(V.VCFG)
        V.VCFG.update({"eleven_voice_id": voice_id, "eleven_model": model,
                       "eleven_settings": {"stability": stability, "similarity_boost": similarity, "style": 0.0,
                                           "use_speaker_boost": True, "speed": speed}})
        V.VCFG["hook_settings"] = V.VCFG["eleven_settings"]
        try:
            if strict:   # voice tests: never fall back to another voice silently
                got = V._eleven(text, out_mp3, hook)
                if not got:
                    raise RuntimeError(f"ElevenLabs gave no audio for voice {voice_id}")
                return got
            return V.speak(text, out_mp3, hook)
        finally:
            V.VCFG.clear(); V.VCFG.update(old)
    return speak


def brand_speaker():
    """The locked Say This Instead reel voice from config.json (sti_reel_v4.voice), else the page default."""
    try:
        v = json.load(open(os.path.join(B.ROOT, "config.json"))).get("sti_reel_v4", {}).get("voice")
    except Exception:
        v = None
    if v and v.get("voice_id"):
        return eleven_speaker(v["voice_id"], v.get("model", "eleven_multilingual_v2"), v.get("stability", 0.5),
                              v.get("similarity", 0.78), v.get("speed", 1.08))
    import voice as V
    return V.speak


def voice_track(pieces, wd, voice_fn=None):
    """pieces: list of text. Returns audio (np), [(start, end)], word list [(word, t)]."""
    speak = voice_fn or brand_speaker()
    out, spans, words, t = [], [], [], 0.0
    for i, text in enumerate(pieces):
        mp3 = os.path.join(wd, f"vo{i}.mp3")
        for f in (mp3, mp3 + ".words.json"):
            if os.path.exists(f): os.remove(f)
        got = speak(text, mp3, hook=(i == 0))
        a = _decode(got) if got else np.zeros(int(1.2 * SR), np.float32)
        d = len(a) / SR
        for w, s in _words_for(text, mp3, d):
            words.append((w, t + s, i))
        spans.append((t, t + d)); out.append(a)
        g = 0.38 if text.lower().startswith("say") else GAP   # let each better line land before the next beat
        gap = np.zeros(int(g * SR), np.float32)
        out.append(gap); t += d + g
    return np.concatenate(out), spans, words


# ---------------------------------------------------------------- picture
def _bg(picture):
    src = Image.open(picture).convert("RGB")
    s = max(W / src.width, H / src.height) * 1.0
    src = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    l, tp = (src.width - W) // 2, (src.height - H) // 2
    bg = np.asarray(B.grade(src.crop((l, tp, l + W, tp + H)))).astype(np.float32)
    ink = np.array(INK, np.float32)
    g = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    shade = 0.34 + 0.25 * np.abs(g - 0.45) * 2                  # darker band where the words sit, darker edges
    bg = bg * (1 - shade) + ink * shade
    return cv2.cvtColor(np.clip(bg, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)


def _push(bg, beat, u):
    """Continuous Ken Burns move, about 7% zoom plus a slow pan on every beat (Jacob, Dec 19: the frame must always be
    moving). The direction changes on each beat, so every swap reads as a new shot."""
    dirs = [(0, -1), (1, 0), (0, 1), (-1, 0), (1, -1), (-1, 1)]
    dx, dy = dirs[beat % len(dirs)]
    e = u * u * (3 - 2 * u) * 0.35 + u * 0.65          # steady drift with a soft start
    z = (1.04 + 0.07 * e) if beat % 2 == 0 else (1.11 - 0.07 * e)   # push in, then pull out
    cx, cy = W / 2 + dx * 70 * (e - 0.5), H / 2 + dy * 90 * (e - 0.5)
    M = np.float32([[z, 0, W / 2 - z * cx], [0, z, H / 2 - z * cy]])
    return cv2.warpAffine(bg, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


class Layer:
    """An RGBA layer drawn once, composited on the frame inside its box."""
    def __init__(self):
        self.img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); self.d = ImageDraw.Draw(self.img)

    def done(self):
        a = np.asarray(self.img); ys, xs = np.nonzero(a[..., 3])
        if len(ys) == 0:
            self.box = None; return self
        self.box = (max(0, xs.min() - 4), max(0, ys.min() - 4), min(W, xs.max() + 5), min(H, ys.max() + 5))
        x0, y0, x1, y1 = self.box
        c = cv2.cvtColor(a[y0:y1, x0:x1], cv2.COLOR_RGBA2BGRA).astype(np.float32)
        self.rgb, self.al = c[..., :3], c[..., 3:] / 255.0
        return self


def safe_errors(L, what="hook text"):
    """The layer's ink must sit inside the reel safe zone (Jacob, Dec 28)."""
    if getattr(L, "box", None) is None:
        return []
    x0, y0, x1, y1 = L.box
    e = []
    if y0 + 4 < SAFE_TOP: e.append(f"{what} enters the top 13% (y {y0})")
    if y1 - 5 > SAFE_BOTTOM: e.append(f"{what} enters the bottom 25% (y {y1})")
    if x1 - 5 > SAFE_X1: e.append(f"{what} reaches the right edge (x {x1})")
    return e


def comp(frame, L, alpha=1.0, dy=0):
    if L is None or L.box is None or alpha <= 0:
        return
    x0, y0, x1, y1 = L.box; y0 += dy; y1 += dy
    if y0 < 0 or y1 > H:
        return
    roi = frame[y0:y1, x0:x1].astype(np.float32)
    a = L.al * alpha
    frame[y0:y1, x0:x1] = (roi * (1 - a) + L.rgb * a).astype(np.uint8)


def _label(d, text, color, y):
    f = F("anton", 44); w = f.getlength(text)
    d.text((CX - w / 2, y), text, font=f, fill=color + (255,), anchor="ls", stroke_width=4, stroke_fill=INK + (255,))


def phrase_layers(text, kind, y_mid, seed, small=False):
    """kind 'dont': cream-gray phrase, returns (text layer, strike frames list builder info).
    kind 'say': INK phrase on a highlighter that sweeps in; returns (text layer, highlight rects)."""
    if kind == "dont":
        f, ls = fit(f"\u201c{text}\u201d", "inter_sb", 52 if small else 84, 44 if small else 60, SAFE_X1 - SAFE_X0 - 20, 2 if small else 4)
        col = STRIKE_GRAY if small else CREAM
    else:
        f, ls = fit(text, "serif", 92, 64, SAFE_X1 - SAFE_X0 - 40, 4)
        col = INK
    lh = int(f.size * 1.25)
    top = int(y_mid - len(ls) * lh / 2) + int(f.size * 0.85)
    T = Layer(); rows = []
    for i, ln in enumerate(ls):
        w = f.getlength(smart(ln)); x = CX - w / 2; y = top + i * lh
        if kind == "dont":   # dark outline so the words read over a bright screen or lamp in the scene
            T.d.text((x, y), smart(ln), font=f, fill=col + (255,), anchor="ls", stroke_width=max(3, f.size // 16), stroke_fill=INK + (255,))
        else:
            T.d.text((x, y), smart(ln), font=f, fill=col + (255,), anchor="ls")
        xh = f.getbbox("x", anchor="ls")
        rows.append((x, y, w, f.size, (xh[1] + xh[3]) / 2))
    return T.done(), rows, f


def strike_layer(rows, prog, seed):
    L = Layer(); full = sum(r[2] + 20 for r in rows); acc = 0
    for i, (x, y, w, s, mid) in enumerate(rows):
        done = max(0.0, min(1.0, (prog * full - acc) / (w + 20))); acc += w + 20
        if done > 0.02:
            pen_strike(L.d, x - 10, x - 10 + (w + 20) * done, y + mid, f"{seed}{i}", color=REDPEN, width=max(5, round(s / 10)))
    return L.done()


def highlight_layer(rows, prog, seed):
    L = Layer(); r = np.random.default_rng(abs(hash(seed)) % 2**32)
    for i, (x, y, w, s, mid) in enumerate(rows):
        lp = max(0.0, min(1.0, prog * len(rows) - i))
        if lp <= 0: continue
        x0 = x - 16; x1 = x0 + (w + 34) * lp
        top, bot = y - 0.78 * s, y + 0.22 * s; tilt = r.uniform(-3, 3)
        L.d.polygon([(x0, top + tilt), (x1, top - tilt), (x1 + 3, (top + bot) / 2), (x1, bot - tilt), (x0, bot + tilt),
                     (x0 - 4, (top + bot) / 2)], fill=HIGHLIGHT + (255,))
    return L.done()


def caption_layer(words, i):
    """Bold word-by-word caption: the chunk of up to 4 words around word i (never across two spoken pieces),
    the spoken word in yellow."""
    piece = words[i][2]; idx = [k for k, w in enumerate(words) if w[2] == piece]
    pos = idx.index(i); s = idx[(pos // 4) * 4]; chunk = words[s:s + min(4, len(idx) - (pos // 4) * 4)]
    f = F("inter_b", 56); L = Layer()
    parts = [smart(w[0]) for w in chunk]
    total = sum(f.getlength(p + " ") for p in parts); x = (W - total) / 2; y = 1430
    for k, p in enumerate(parts):
        col = HIGHLIGHT if s + k == i else CREAM
        L.d.text((x, y), p, font=f, fill=col + (255,), anchor="ls", stroke_width=5, stroke_fill=INK + (255,))
        x += f.getlength(p + " ")
    return L.done()


def recap_layer(p):
    L = Layer(); d = L.d
    rows = []
    for k, (_, say) in enumerate(p["swaps"]):
        fs, ls = fit(say, "serif", 66, 46, X1 - X0 - 130, 2); rows.append((fs, ls))
    share = (p.get("share") or "SAVE THIS \u00b7 SEND TO A COWORKER").upper()   # one line (Jacob, Dec 19)
    sf = F("anton", CTA_SIZE)          # one fixed CTA button on every reel (Jacob, Dec 27): black pill, yellow Anton
    sl = [share]
    h = 110 + sum(len(ls) * int(fs.size * 1.2) + 40 for fs, ls in rows) + 30 + len(sl) * 54 + 40
    top = int(900 - h / 2)
    d.rounded_rectangle((X0 - 20, top, X1 + 20, top + h), 36, fill=CREAM + (248,))
    f = F("anton", 60); t = "SAY THIS INSTEAD"
    d.text(((W - f.getlength(t)) / 2, top + 88), t, font=f, fill=INK + (255,), anchor="ls")
    y = top + 130
    for k, (fs, ls) in enumerate(rows):
        lh = int(fs.size * 1.2)
        d.text((X0 + 22, y + int(fs.size * 0.85)), f"{k + 1}", font=F("anton", 56), fill=REDPEN + (255,), anchor="ls")
        for j, ln in enumerate(ls):
            yy = y + int(fs.size * 0.85) + j * lh; w = fs.getlength(smart(ln))
            d.rectangle((X0 + 74, yy - 0.74 * fs.size, X0 + 96 + w, yy + 0.2 * fs.size), fill=HIGHLIGHT + (255,))
            d.text((X0 + 85, yy), smart(ln), font=fs, fill=INK + (255,), anchor="ls")
        y += len(ls) * lh + 40
    y += 10
    d.rounded_rectangle((X0 + 10, y, X1 - 10, y + len(sl) * 54 + 20), 18, fill=INK + (255,))
    for j, ln in enumerate(sl):
        d.text(((W - sf.getlength(ln)) / 2, y + 52 + j * 54), ln, font=sf, fill=HIGHLIGHT + (255,), anchor="ls")
    return L.done()


def script(p):
    """The spoken pieces: hook, then for each swap 'Instead of ...' and 'say ...'."""
    pieces = [p["hook_vo"]]
    for k, (dont, say) in enumerate(p["swaps"]):
        if not (k == 0 and _same(dont, p["hook_text"])):
            pieces.append(f"Instead of \u201c{dont.rstrip('.!')}\u201d")
        pieces.append(f"Say \u201c{say}\u201d" if k == 0 and _same(dont, p["hook_text"]) else f"say \u201c{say}\u201d")
    return pieces


def _same(a, b):
    import re
    return re.sub(r"[^a-z ]", "", a.lower()).strip() == re.sub(r"[^a-z ]", "", b.lower()).strip()


def check(p):
    errs = []
    if not p.get("hook_text") or not p.get("hook_vo"): errs.append("hook_text and hook_vo are required")
    if not 2 <= len(p.get("swaps", [])) <= 3: errs.append("2 or 3 swaps required")
    for a, b in p.get("swaps", []):
        if len(a.split()) > 9 or len(b.split()) > 12: errs.append(f"swap too long to read fast: {a} / {b}")
    if "\u2014" in json.dumps(p, ensure_ascii=False): errs.append("em dash")
    sh = (p.get("share") or "SAVE THIS \u00b7 SEND TO A COWORKER").upper()
    if F("anton", CTA_SIZE).getlength(sh) > X1 - X0 - 80: errs.append("share line too long for the standard CTA button")
    return errs


def render(p, out_mp4, picture, music=None, workdir=None, voice_fn=None, music_style="current"):
    """music_style "v2" = scored pulse (Jacob, Dec 24): text and highlights on the beat, music 20 dB under the voice."""
    wd = workdir or tempfile.mkdtemp(); os.makedirs(wd, exist_ok=True)
    errs = check(p)
    if errs:
        return {"errors": errs}
    vo, spans, words = voice_track(script(p), wd, voice_fn)
    speech_end = spans[-1][1]
    total = round(speech_end + 0.25 + RECAP_S, 3)
    if not MIN_S <= total <= MAX_S:
        errs.append(f"length {total:.1f} s (must be {MIN_S:.0f} to {MAX_S:.0f} s): add or trim a swap")

    # beats: hook, then dont/say per swap, then recap
    beats = [("hook", 0.0, spans[0][1], p["hook_text"])]
    j = 1
    for k, (dont, say) in enumerate(p["swaps"]):
        if not (k == 0 and _same(dont, p["hook_text"])):
            beats.append(("dont", spans[j][0], spans[j][1], dont)); j += 1
        beats.append(("say", spans[j][0], spans[j][1], say)); j += 1
    recap_t = speech_end + 0.25
    v2 = music_style == "v2"
    st_t, hl_t, bpm = {}, {}, None
    for k, (kind, a, b, text) in enumerate(beats):   # default timings (current style)
        if kind in ("hook", "dont"):
            st_t[k] = 0.15 if kind == "hook" else a + 0.35
        else:
            hl_t[k] = a + 0.12
    if v2:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import score
        ev = [a for _, a, _, _ in beats[1:]] + list(st_t.values()) + [t + 0.38 for t in hl_t.values()]
        bpm = score.sti_grid(ev)
        for k in st_t:                                # red pen starts on the beat
            a = beats[k][1]; c = score.snap(st_t[k], bpm)
            if a + 0.1 <= c <= a + 0.75 or (beats[k][0] == "hook" and 0.05 <= c <= 0.5):
                st_t[k] = c
        for k in hl_t:                                # highlight lands on the beat
            a = beats[k][1]; c = score.snap(hl_t[k] + 0.38, bpm) - 0.38
            if a <= c <= a + 0.6:
                hl_t[k] = c
        q = 60 / bpm                                  # recap card lands on the next beat
        recap_t = round(np.ceil((speech_end + 0.15) / q) * q, 3)
        total = round(recap_t + RECAP_S, 3)
    longest = max(b[2] - b[1] for b in beats)
    if longest > 3.2:
        errs.append(f"a beat runs {longest:.1f} s; keep every beat near 1.5 to 2 s")

    bg = _bg(picture)
    lay = {}
    for k, (kind, a, b, text) in enumerate(beats):
        if kind == "say":
            prev = beats[k - 1][3]
            small, srows, sf = phrase_layers(prev, "dont", 720, f"s{k}", small=True)
            lay[k] = {"small": small, "srows": srows}
            T, rows, f = phrase_layers(text, "say", 1010, f"b{k}")
            lay[k].update(T=T, rows=rows, label="SAY THIS")
        else:
            T, rows, f = phrase_layers(text, "dont", 960, f"b{k}")
            lay[k] = {"T": T, "rows": rows, "label": "STOP SAYING" if kind == "hook" else "INSTEAD OF"}
            if kind == "hook":
                errs += safe_errors(T)
        Lb = Layer(); _label(Lb.d, lay[k]["label"], HIGHLIGHT if kind == "say" else STRIKE_GRAY, 700 if kind != "say" else 860)
        lay[k]["lab"] = Lb.done()
    recap = recap_layer(p)
    struck_small = {}

    cap_cache = {}
    sfx = np.zeros(int((total + 1) * SR), np.float32)
    def put(x, t):
        i = int(t * SR); sfx[i:i + len(x)] += x[:max(0, len(sfx) - i)]

    for k, (kind, a, b, text) in enumerate(beats):
        if kind in ("hook", "dont"):
            put(sfx_whoosh(seed=k), max(0, a - 0.12) if k else 0.0)
            put(sfx_pen(seed=k + 10), st_t[k])
        else:
            put(sfx_swish(seed=k + 20), hl_t[k])
    put(sfx_whoosh(0.45, seed=99), max(0, recap_t - 0.15))

    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                             "-pix_fmt", "yuv420p", os.path.join(wd, "pic.mp4")], stdin=subprocess.PIPE)
    nfr = int(round(total * FPS))
    for fi in range(nfr):
        t = fi / FPS
        if t >= recap_t:
            frame = _push(bg, len(beats), min(1, (t - recap_t) / RECAP_S))
            comp(frame, recap, alpha=min(1, (t - recap_t) / 0.12), dy=int(max(0, 1 - (t - recap_t) / 0.15) * 30))
            proc.stdin.write(frame.tobytes()); continue
        k = max(i for i, bt in enumerate(beats) if bt[1] <= t + 1e-6) if t >= beats[0][1] else 0
        kind, a, b, text = beats[k]
        nxt = beats[k + 1][1] if k + 1 < len(beats) else recap_t
        u = (t - a) / max(0.01, nxt - a)
        frame = _push(bg, k, u)
        L = lay[k]; pop = min(1, (t - a) / 0.10) if k else 1.0
        comp(frame, L["lab"], alpha=pop)
        if kind == "say":
            if k not in struck_small:
                struck_small[k] = strike_layer(L["srows"], 1.0, f"s{k}")
            comp(frame, L["small"], alpha=0.9); comp(frame, struck_small[k], alpha=0.9)
            hp = min(1, max(0, (t - hl_t[k]) / 0.38))
            comp(frame, highlight_layer(L["rows"], hp, f"h{k}"))
            comp(frame, L["T"], dy=int((1 - pop) * 24))
        else:
            comp(frame, L["T"], alpha=pop, dy=int((1 - pop) * 24))
            s0 = st_t[k]
            sp = min(1, max(0, (t - s0) / 0.40))
            if sp > 0:
                comp(frame, strike_layer(L["rows"], sp, f"b{k}"))
        proc.stdin.write(frame.tobytes())
    proc.stdin.close(); proc.wait()

    # sound: voice from 0.0, effects, low dark music bed, hard cut at the end
    n = int(total * SR)
    mix = np.zeros(n, np.float32); v = vo[:n]; mix[:len(v)] += v
    if v2:
        sb = [(kind, a, b, st_t.get(k), (hl_t[k] + 0.38) if k in hl_t else None) for k, (kind, a, b, text) in enumerate(beats)]
        mus = score.sti_score(total, sb, recap_t, bpm)[:n]
        mix, _ = score.mix(mix, mus, under_db=float(B.CFG.get("sti_music_v2", {}).get("under_db", 19)) if hasattr(B, "CFG") else 19.0,
                           ref=(0.0, recap_t))
        music = None                                  # the score replaces the bed
    mix += sfx[:n]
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
    # the reel's own cover image (cover style lives only here, never inside the video)
    thumb = os.path.splitext(out_mp4)[0] + "_thumb.jpg"
    cov_pic = os.path.join(B.ROOT, "engine", "scenes", p["cover_file"]) if p.get("cover_file") else picture
    B.cover(p, H, cov_pic).img.convert("RGB").save(thumb, quality=90)
    return {"reel": out_mp4, "thumb": thumb, "errors": errs, "duration": total, "bpm": bpm, "music_style": music_style,
            "beats": [(k, round(a, 2), round(b, 2)) for k, a, b, _ in beats], "recap_at": round(recap_t, 2)}


def caption(p):
    """Copy-pasteable scripts in the caption so the reel loops while people read (Jacob, Dec 19)."""
    lines = [p.get("lead") or p["hook_vo"], ""]
    for dont, say in p["swaps"]:
        lines += [f"\u274c {dont}", f"\u2705 {say}", ""]
    lines += [p.get("caption_share") or "Save this for later. Send it to a coworker who needs it.", "", " ".join(p.get("tags", []))]
    return "\n".join(lines).strip()
