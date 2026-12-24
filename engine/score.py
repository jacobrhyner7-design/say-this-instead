"""Scored music for Reels (Jacob, Dec 24, 2026: music upgrade).

Original music written in code for each Reel, scored to its story beats (never a flat loop), instrumental only.
Instrument samples: FluidR3 GM (Frank Wen), released under CC BY 3.0 / MIT, commercial use allowed; the notes,
melodies and arrangement are our own. Samples live in engine/music/samples/<instrument>/<midi>.mp3.

Mix rules (both pages): voice first, music about 20 dB below the speech level (18 to 22 dB), music kept out of the
speech band and the sub-bass a phone cannot play, audio starts at 0.0 s and ends on a hard cut (no fade-outs) that
loops back into the opening. Each page has its own motif used in every Reel:
  Toddler Translator: D - F# - A (rising major triad; minor D - F - A in the meltdown)
  Say This Instead:   A - E - D  (falling, low and confident)
"""
import os, subprocess, functools
import numpy as np
from scipy.signal import butter, sosfilt

SR = 44100
HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "music", "samples")
SFX_DIR = os.path.join(HERE, "sfx")
NOTE = {n: i for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}
NOTE.update({"Db": 1, "Eb": 3, "Gb": 6, "Ab": 8, "Bb": 10})


def midi(n):
    """'D4' -> 62"""
    name, octv = (n[:-1], int(n[-1])) if n[-2] not in "-" else (n[:-2], int(n[-2:]))
    return 12 * (octv + 1) + NOTE[name]


@functools.lru_cache(maxsize=None)
def _decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).copy()
    # trim the mp3 encoder delay so notes land on time
    nz = np.flatnonzero(np.abs(x) > 1e-3)
    return x[nz[0]:] if len(nz) else x


def sample(inst, m):
    p = os.path.join(SAMPLES, inst, f"{m}.mp3")
    if not os.path.exists(p):
        raise FileNotFoundError(f"missing sample {inst} {m}")
    return _decode(p)


def note(inst, n, dur, vel=0.7, rel=0.15, sustain=False):
    """One note as audio. sustain=True loops the body of the sample so pads and strings can hold past 3 s."""
    m = midi(n) if isinstance(n, str) else n
    x = sample(inst, m)
    need = int((dur + rel) * SR)
    if sustain and need > len(x) - SR // 4:
        a, b = int(0.6 * SR), len(x) - int(0.4 * SR)
        body = x[a:b]; xf = int(0.25 * SR); out = x[:b].copy()
        while len(out) < need:
            w = np.linspace(0, 1, xf, dtype=np.float32)
            out[-xf:] = out[-xf:] * (1 - w) + body[:xf] * w
            out = np.concatenate([out, body[xf:]])
        x = out
    y = x[:need].copy()
    if len(y) < need:
        y = np.pad(y, (0, need - len(y)))
    r = int(rel * SR); k = int(dur * SR)
    if r > 0:
        y[k:k + r] *= np.linspace(1, 0, len(y[k:k + r]), dtype=np.float32)
    att = int(0.004 * SR); y[:att] *= np.linspace(0, 1, att)
    return y * (vel ** 1.6)


class Stem:
    def __init__(self, total):
        self.x = np.zeros(int((total + 4) * SR), np.float32); self.total = total

    def add(self, y, t, gain=1.0):
        i = int(round(t * SR))
        if i < 0:
            y = y[-i:]; i = 0
        j = min(len(self.x), i + len(y))
        if j > i:
            self.x[i:j] += y[:j - i] * gain

    def out(self):
        return self.x[:int(round(self.total * SR))]


def _filt(x, kind, f, order=2):
    return sosfilt(butter(order, f, btype=kind, fs=SR, output="sos"), x).astype(np.float32)


def peq(x, f0, gain_db, q=1.0):
    """Peaking EQ (RBJ biquad)."""
    A = 10 ** (gain_db / 40); w = 2 * np.pi * f0 / SR; al = np.sin(w) / (2 * q)
    b = np.array([1 + al * A, -2 * np.cos(w), 1 - al * A]); a = np.array([1 + al / A, -2 * np.cos(w), 1 - al / A])
    from scipy.signal import lfilter
    return lfilter(b / a[0], a / a[0], x).astype(np.float32)


def phone_safe(x, low=110):
    """Keep music out of the way of the voice on a phone speaker: no sub-bass, a dip in the 1.5 to 4 kHz speech band."""
    x = _filt(x, "highpass", low)
    x = peq(x, 2600, -5.0, 0.9)
    return x


def tick(seed=0, dur=0.05, bright=6000):
    """Soft ticking percussion (filtered noise, a woody click)."""
    rng = np.random.default_rng(seed); n = int(dur * SR)
    y = rng.normal(0, 1, n).astype(np.float32) * np.exp(-np.arange(n) / (0.012 * SR))
    return _filt(y, "bandpass", [bright * 0.5, min(bright * 1.6, 18000)]) * 0.5


def thump(f=62, dur=0.35):
    """Soft low thump (felt mallet / muted kick)."""
    t = np.arange(int(dur * SR)) / SR
    return (np.sin(2 * np.pi * f * t * (1 + 0.6 * np.exp(-t * 30))) * np.exp(-t * 9)).astype(np.float32)


def deep_hit(f=50, dur=1.6):
    """Soft, deep bass hit (sine drop with a gentle body), for the highlight landing."""
    t = np.arange(int(dur * SR)) / SR
    y = np.sin(2 * np.pi * (f + 30 * np.exp(-t * 18)) * t) * np.exp(-t * 2.2)
    y += 0.25 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 4)
    return y.astype(np.float32)


def _synth_foley(name, seed=7):
    """Quiet stand-ins made from filtered noise, used only when engine/sfx/<name>.mp3 is not there."""
    rng = np.random.default_rng(seed)
    if name.startswith("paper_rustle"):
        n = int(0.9 * SR); y = np.zeros(n, np.float32)
        for _ in range(38):
            i = rng.integers(0, n - 2000); L = rng.integers(150, 900)
            y[i:i + L] += rng.normal(0, 1, L).astype(np.float32) * np.exp(-np.arange(L) / (L / 3)) * rng.uniform(0.2, 1)
        y = _filt(y, "bandpass", [1800, 9000]); y *= np.sin(np.linspace(0, np.pi, n)) ** 0.5
        return y
    if name.startswith("box_scoot"):
        n = int(0.4 * SR); x = rng.normal(0, 1, n).astype(np.float32)
        x *= 1 + 0.6 * np.sin(2 * np.pi * 38 * np.arange(n) / SR)
        y = _filt(x, "bandpass", [180, 1400]); y *= np.sin(np.linspace(0, np.pi, n)) ** 1.5
        return y
    if name.startswith("sniffle"):
        out = []
        for d in (0.16, 0.22):
            n = int(d * SR); x = rng.normal(0, 1, n).astype(np.float32)
            env = np.minimum(1, np.arange(n) / (0.7 * n)) * np.minimum(1, (n - np.arange(n)) / (0.12 * n))
            out += [_filt(x, "bandpass", [1400, 5200]) * env, np.zeros(int(0.09 * SR), np.float32)]
        return np.concatenate(out)
    return None


def sfx(name):
    p = os.path.join(SFX_DIR, name + ".mp3")
    return _decode(p) if os.path.exists(p) else _synth_foley(name)


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(np.square(x))) + 1e-12)


def speech_level(voice, win=0.4):
    """Level of the speech itself (mean of the louder 400 ms windows), in dB."""
    n = int(win * SR); k = len(voice) // n
    if k == 0:
        return rms_db(voice)
    w = voice[:k * n].reshape(k, n); r = 20 * np.log10(np.sqrt(np.mean(w ** 2, axis=1)) + 1e-12)
    r = r[r > r.max() - 25]
    return float(np.mean(r))


def music_level(music, win=0.4):
    n = int(win * SR); k = len(music) // n
    if k == 0:
        return rms_db(music)
    w = music[:k * n].reshape(k, n); r = 20 * np.log10(np.sqrt(np.mean(w ** 2, axis=1)) + 1e-12)
    r = r[r > -90]
    return float(np.percentile(r, 75)) if len(r) else -120.0


def mix(voice, music, under_db=20.0, foley=None, foley_under_db=22.0, duck=None, ref=None):
    """voice + music (+ foley). music sits under_db below the speech level; duck = list of (t0, t1, extra_db)
    ranges where the music drops further (for example under the parent's calm line). Hard cut at the end with an
    8 ms declick only (not a fade)."""
    n = len(voice); music = np.pad(music, (0, max(0, n - len(music))))[:n]
    if ref:                                          # level measured where voice and music actually overlap
        i, j = int(ref[0] * SR), int(ref[1] * SR)
        sl = speech_level(voice[i:j]); ml = music_level(music[i:j])
    else:
        sl = speech_level(voice); ml = music_level(music)
    music = music * 10 ** ((sl - under_db - ml) / 20)
    if duck:
        g = np.ones(n, np.float32)
        for t0, t1, db in duck:
            a, b = int(t0 * SR), int(t1 * SR); r = int(0.12 * SR)
            lvl = 10 ** (-db / 20)
            seg = np.full(max(0, b - a), lvl, np.float32)
            g[a:b] = np.minimum(g[a:b], seg[:len(g[a:b])])
            # smooth edges
            if a - r > 0:
                g[a - r:a] = np.minimum(g[a - r:a], np.linspace(1, lvl, r))
            if b + r < n:
                g[b:b + r] = np.minimum(g[b:b + r], np.linspace(lvl, 1, r))
        music = music * g
    out = voice + music
    if foley is not None:
        foley = np.pad(foley, (0, max(0, n - len(foley))))[:n]
        if np.abs(foley).max() > 0:
            out = out + foley * 10 ** ((sl - foley_under_db - music_level(foley)) / 20)
    pk = np.abs(out).max()
    if pk > 0.97:
        out = out * (0.97 / pk)
    f = int(0.008 * SR); out[-f:] *= np.linspace(1, 0, f)
    info = {"speech_db": round(sl, 1), "music_under_db": under_db, "music_db_75pct": round(music_level(music), 1)}
    mix.last_music = music
    return out.astype(np.float32), info


# ---------------------------------------------------------------- Toddler Translator
TT_MOTIF = ["D", "F#", "A"]


def tt_score(total, lines, segs, rewind, kid_side_is, foley_cues=None, bpm=104):
    """Warm animated family film score, cut to the beats of one Reel.
    lines: [{"start","end","who": "kid"/"parent", "style": "dont"/"say"/...}] in order.
    segs: [{"t0","t1","silent": bool}] picture parts. rewind: [t0, t1] or None.
    Returns (music, foley, duck) where duck lists the calm-line ranges for mix()."""
    beat = 60.0 / bpm; e = beat / 2
    pizz, piano, strings, perc, harp, xylo = (Stem(total) for _ in range(6))
    rw0 = rewind[0] if rewind else (lines[0]["end"] + 1.0)
    rw1 = rewind[1] if rewind else rw0
    say_lines = [l for l in lines if l["start"] >= rw1]
    calm = [l for l in say_lines if l["who"] == "parent"]
    silent = [s for s in segs if s.get("silent")]
    cb = lines[-1]                                   # the callback line
    calm_end = calm[-1]["end"] if calm else (silent[0]["t0"] if silent else cb["start"])

    # 1) MELTDOWN (0 to the rewind): playful, lightly tense pizzicato + soft percussion. Opens on the motif (minor).
    cell = [("D4", 0), ("F4", 1), ("A4", 2), ("D4", 4), ("E4", 5), ("F4", 6)]       # bar 1 (eighths)
    cell2 = [("C#4", 0), ("E4", 1), ("A4", 2), ("C#4", 4), ("D4", 5), ("E4", 6)]    # bar 2 (A7 colour, tension)
    bass = [("D3", 0), ("A2", 4)]; bass2 = [("A2", 0), ("E3", 4)]
    t, bar = 0.0, 0
    while t < rw0 - 0.05:
        c, b = (cell, bass) if bar % 2 == 0 else (cell2, bass2)
        for n, k in c:
            at = t + k * e
            if at < rw0 - 0.1:
                pizz.add(note("pizzicato_strings", n, e * 0.9, 0.62 + 0.06 * (k == 0)), at)
        for n, k in b:
            at = t + k * e
            if at < rw0 - 0.1:
                pizz.add(note("pizzicato_strings", n, e * 1.6, 0.7), at)
        for k in range(8):
            at = t + k * e
            if at < rw0 - 0.1:
                perc.add(tick(seed=bar * 8 + k, bright=5200 if k % 2 else 3800), at, 0.55 if k % 2 else 0.3)
        perc.add(thump(), t, 0.35)
        t += 8 * e; bar += 1
    # the rewind: a soft harp run down into the reset
    if rewind:
        for i, n in enumerate(["A5", "F#5", "D5", "A4", "F#4", "D4"]):
            harp.add(note("orchestral_harp", n, 0.25, 0.45), rw0 + 0.08 + i * 0.07)

    # 2) SAY half before the calm line: the child repeats the meltdown line, the music answers very lightly
    first_calm = calm[0]["start"] if calm else calm_end
    tt0 = rw1
    for i, (n, k) in enumerate([("D4", 0), ("F4", 1), ("A4", 2)]):
        at = tt0 + 0.1 + k * e
        if at < first_calm - 0.2:
            pizz.add(note("pizzicato_strings", n, e, 0.45), at)

    # 3) CALM SCRIPT: near silence under the parent's lines (one held, barely there string note)
    duck = []
    for l in calm:
        duck.append((l["start"] - 0.15, l["end"] + 0.2, 14.0))
    if calm:
        strings.add(note("string_ensemble_1", "D3", calm_end - first_calm + 0.4, 0.35, rel=0.5, sustain=True), first_calm, 0.5)
    # the child's lines between calm lines get a single soft pluck each
    for l in say_lines:
        if l["who"] == "kid" and first_calm < l["start"] < calm_end:
            pizz.add(note("pizzicato_strings", "A3", e, 0.4), l["start"])

    # 4) SILENT REACTION: warm felt piano plays the motif (major) as the toddler softens, soft strings underneath
    for s in silent:
        d = s["t1"] - s["t0"]
        step = min(0.42, d / 4)
        for i, n in enumerate(TT_MOTIF):
            piano.add(note("acoustic_grand_piano", n + "4", 1.6, 0.42 - 0.03 * i, rel=0.6), s["t0"] + 0.15 + i * step)
        piano.add(note("acoustic_grand_piano", "D3", d + 0.3, 0.3, rel=0.8), s["t0"] + 0.15)
        strings.add(note("string_ensemble_1", "F#3", d + 0.2, 0.33, rel=0.4, sustain=True), s["t0"], 0.6)
        strings.add(note("string_ensemble_1", "A3", d + 0.2, 0.30, rel=0.4, sustain=True), s["t0"], 0.6)

    # 5) CALLBACK: one light pluck on the motif's top note, then the hard cut (A, the dominant, falls back into the
    # D that opens the Reel when it loops)
    harp.add(note("orchestral_harp", "A5", 0.6, 0.55, rel=0.3), cb["start"])
    pizz.add(note("pizzicato_strings", "A4", 0.4, 0.4), cb["start"])

    # balance the sections against the meltdown bed: the reaction swells a little above it (no voice there), the
    # held note under the calm line stays barely there, the callback pluck is clear
    def lvl(x, t0, t1):
        i, j = int(t0 * SR), int(t1 * SR); seg = x[i:j]
        return rms_db(seg) if len(seg) and np.abs(seg).max() > 0 else -120.0
    melt = pizz.out() + perc.out() * 0.55 + harp.out() * 0.8
    react = _filt(piano.out(), "lowpass", 2600) * 1.1 + strings.out() * 0.7
    ref = lvl(melt, 0, max(0.5, rw0))
    for s_ in silent:
        r = lvl(react, s_["t0"], s_["t1"])
        if r > -100:
            g = 10 ** ((ref + 2 - r) / 20); i, j = int(s_["t0"] * SR), int((s_["t1"] + 0.8) * SR)
            react[i:j] *= g
    if calm:
        r = lvl(react, first_calm, calm_end)
        if r > -100:
            g = 10 ** ((ref - 12 - r) / 20); i, j = int(first_calm * SR), int(calm_end * SR)
            react[i:j] *= g
    music = melt + react
    c0 = int(cb["start"] * SR)
    keep = harp.out() * 0.8 + pizz.out()
    pl = lvl(keep, cb["start"], cb["start"] + 0.5)
    music[c0:] = keep[c0:] * (10 ** ((ref + 1 - pl) / 20) if pl > -100 else 1)
    music = phone_safe(music, 100)

    fol = Stem(total)
    for cue in foley_cues or []:
        snd = cue["sound"]
        if snd.startswith("xylo:"):                  # the toy on screen (a real xylophone sample, not score)
            y = note("xylophone", snd[5:], 0.5, 0.75, rel=0.4)
        else:
            y = sfx(snd)
        if y is not None:
            fol.add(y[:int(cue.get("max_s", 3.0) * SR)], cue["t"], cue.get("gain", 1.0))
    return music.astype(np.float32), fol.out(), duck


# ---------------------------------------------------------------- Say This Instead
STI_MOTIF = ["A2", "E2", "D2"]


def sti_grid(events, lo=90, hi=100, total=None):
    """Pick the bpm in 90 to 100 whose beat grid (anchored at 0.0) lands closest to the key moments."""
    best = None
    for bpm in np.arange(lo, hi + 0.01, 0.5):
        b = 60 / bpm; half = b / 2
        err = sum(min(abs(t - round(t / half) * half), 0.25) ** 2 for t in events)
        if best is None or err < best[0]:
            best = (err, float(bpm))
    return best[1]


def snap(t, bpm, sub=2):
    q = 60 / bpm / sub
    return round(t / q) * q


def sti_score(total, beats, recap_t, bpm):
    """Calm, confident, premium pulse scored to one reel. beats: [(kind, start, end, strike_t, land_t)] with kind
    hook/dont/say (land_t = when the yellow highlight finishes). Grid anchored at 0.0.
      weak phrase: sparse (bass on 1 and 3, off-beat ticks), a low tense pad
      better line: full pulse; a short dip, then a soft deep bass hit as the highlight lands
      recap: the motif (A - E - D) in the bass resolves into one warm chord, then the hard cut"""
    b = 60 / bpm
    bass, tic, pad, hit, keys = (Stem(total) for _ in range(5))
    kind_at = lambda t: next((k for k, s0, *_ in reversed(beats) if s0 <= t + 1e-6), "hook")
    nb = int(recap_t / b) + 1
    motif_at = [recap_t - 2 * b, recap_t - b]
    for i in range(nb):
        t = i * b
        if t >= recap_t - 0.02:
            break
        k = kind_at(t); acc = 0.62 if i % 4 == 0 else 0.5
        in_motif = any(abs(t - m) < b * 0.3 for m in motif_at)
        if in_motif:
            pass
        elif k in ("hook", "dont"):
            if i % 2 == 0:
                bass.add(note("electric_bass_finger", "D2", b * 0.4, acc, rel=0.05), t)
            tic.add(tick(seed=i, bright=7500), t + b / 2, 0.5)
        else:
            bass.add(note("electric_bass_finger", "D2" if (i // 4) % 2 == 0 else "F2", b * 0.4, acc, rel=0.05), t)
            tic.add(tick(seed=i, bright=7000), t, 0.25); tic.add(tick(seed=i + 99, bright=8200), t + b / 2, 0.5)
    for kind, s0, e0, st, land in beats:
        if kind in ("hook", "dont"):
            d = max(0.3, e0 - s0 + 0.2)
            pad.add(note("pad_2_warm", "D3", d, 0.4, rel=0.25, sustain=True), s0, 0.6)
            pad.add(note("pad_2_warm", "G#3", d, 0.3, rel=0.25, sustain=True), s0, 0.45)
    dips = []
    for kind, s0, e0, st, land in beats:
        if kind == "say" and land is not None:
            dips.append((land - 0.32, land - 0.02))
            hit.add(deep_hit(), land, 1.0)
    # motif into the recap chord
    for t, n in zip(motif_at, STI_MOTIF[:2]):
        if t > 0:
            bass.add(note("electric_bass_finger", n, b * 0.8, 0.6, rel=0.08), t)
    hold = total - recap_t + 0.5
    bass.add(note("electric_bass_finger", STI_MOTIF[2], hold, 0.62, rel=0.1), recap_t)
    for n, v in (("D3", 0.42), ("A3", 0.38), ("F#4", 0.36), ("E4", 0.3)):
        keys.add(note("electric_piano_1", n, hold, v, rel=0.2), recap_t)
    hb = _filt(hit.out(), "lowpass", 500)
    pulse = bass.out() + tic.out() * 0.45 + pad.out() * 0.5
    r0 = int(recap_t * SR)
    ref = rms_db(pulse[:r0]) if r0 > 0 else -30
    k = keys.out()
    kl = rms_db(k[r0:r0 + int(1.0 * SR)])
    k = k * 10 ** ((ref + 9 - kl) / 20)              # the warm chord is the loudest moment of the score (no voice there)
    rest_b = pulse[r0:].copy()
    pulse[r0:] = rest_b * 10 ** (6 / 20)               # the motif's last note under the chord
    hl = max((rms_db(hb[int(l * SR):int((l + 0.25) * SR)]) for *_, l in beats if l), default=-120)
    if hl > -100:
        hb = hb * 10 ** ((ref + 4 - hl) / 20)        # each deep hit sits a little above the pulse
    music = pulse + k + hb
    g = np.ones(len(music), np.float32)
    for a, z in dips:
        g[int(a * SR):int(z * SR)] = 0.3
    music = music * _filt(g, "lowpass", 25, 1)
    return phone_safe(music, 38).astype(np.float32)
