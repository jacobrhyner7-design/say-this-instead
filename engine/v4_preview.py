"""Render v4 reels for Jacob's review without posting anything. Reads data/v4_preview.json:
  {"renders": [{"date": "2026-12-29", "voice": "chris"}, {"date": "2026-12-28"}]}
  optional "music": "v2" (scored pulse, Jacob Dec 24) and "label" (added to the file name)
"voice" picks an ElevenLabs test voice from VOICES (strict: no silent fallback); no voice = the brand voice in
config.json. Writes previews/v4_<date>[_<voice>].mp4, _thumb.jpg, _caption.txt and previews/v4_result.json."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import daily_v3, reel_v4
ROOT = daily_v3.ROOT
# ElevenLabs premade voices for the Dec 19 voice test (Jacob): Chris, Brian, Daniel
VOICES = {"chris": "iP95p4xoKVk53GoZ742B", "brian": "nPczCjzI2devNBz1zQrb", "daniel": "onwK4e9ZLuTAKqWW03F9"}
req = json.load(open(os.path.join(ROOT, "data", "v4_preview.json")))
q = json.load(open(os.path.join(ROOT, "data", "v3_queue.json")))
os.makedirs(os.path.join(ROOT, "previews"), exist_ok=True)
res = {}
import hashlib, shutil
def cached(speak, tag):
    """Same text -> same recorded take within this run, so music A/B versions differ only in the music."""
    def f(text, out_mp3, hook=False):
        k = hashlib.sha1(f"{tag}|{hook}|{text}".encode()).hexdigest()[:16]
        c = os.path.join("/tmp/vcache", k + ".mp3"); os.makedirs("/tmp/vcache", exist_ok=True)
        if not os.path.exists(c):
            got = speak(text, out_mp3, hook)
            if not got:
                return got
            shutil.copy(got, c)
            if os.path.exists(got + ".words.json"):
                shutil.copy(got + ".words.json", c + ".words.json")
        shutil.copy(c, out_mp3)
        if os.path.exists(c + ".words.json"):
            shutil.copy(c + ".words.json", out_mp3 + ".words.json")
        return out_mp3
    return f
for job in req["renders"]:
    d, v, ms = job["date"], job.get("voice"), job.get("music", "current")
    p = next(x for x in q if x["date"] == d and x["kind"] == "reel")
    name = f"v4_{d}" + (f"_{v}" if v else "") + (f"_music_{job['label']}" if job.get("label") else "")
    out = os.path.join(ROOT, "previews", name + ".mp4")
    pic = os.path.join(ROOT, "engine", "scenes", p.get("bg_file") or p["cover_file"])
    fn = reel_v4.eleven_speaker(VOICES[v], job.get("model", "eleven_multilingual_v2"), 0.50, 0.78, 1.08, strict=True) if v else None
    fn = cached(fn or reel_v4.brand_speaker(), f"{d}_{v}")   # A/B renders of one reel share the same voice takes
    try:
        r = reel_v4.render(p, out, pic, music=daily_v3.music_for(p), workdir=f"/tmp/{name}", voice_fn=fn, music_style=ms)
        res[name] = {k: (float(r[k]) if hasattr(r[k], "item") else r[k]) for k in ("errors", "duration", "recap_at", "bpm", "music_style") if k in r}
        res[name]["voice"] = v or "brand voice"
    except Exception as e:
        res[name] = {"errors": [f"render failed: {str(e)[:200]}"]}
    open(os.path.join(ROOT, "previews", f"v4_{d}_caption.txt"), "w").write(reel_v4.caption(p))
    print(name, res[name])
if req.get("hooks"):   # wide-net hook reel drafts (Jacob, Dec 26): data/hook_drafts.json, format v4h
    import reel_hook
    _hd = json.load(open(os.path.join(ROOT, "data", "hook_drafts.json")))
    for p in _hd["drafts"] + _hd.get("rollout", []):
        out = os.path.join(ROOT, p["file"]); name = os.path.splitext(os.path.basename(out))[0]
        fn = cached(reel_hook.R.brand_speaker(), name)
        try:
            r = reel_hook.render(p, out, music=daily_v3.music_for({"date": name}), workdir=f"/tmp/{name}", voice_fn=fn)
            res[name] = {k: r[k] for k in ("errors", "duration", "answer_at", "strike_at", "spans") if k in r}
        except Exception as e:
            res[name] = {"errors": [f"render failed: {str(e)[:300]}"]}
        open(os.path.splitext(out)[0] + "_caption.txt", "w").write(reel_hook.caption(p))
        print(name, res[name])
json.dump(res, open(os.path.join(ROOT, "previews", "v4_result.json"), "w"), indent=1)
