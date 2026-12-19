"""Render v4 reels for Jacob's review without posting anything (Jacob, Dec 19: first two reels in the new format
are reviewed before scheduling). Reads data/v4_preview.json {"dates": ["2026-12-28", ...]} and writes
previews/v4_<date>.mp4, _thumb.jpg and _caption.txt, plus previews/v4_result.json."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import daily_v3, reel_v4
ROOT = daily_v3.ROOT
req = json.load(open(os.path.join(ROOT, "data", "v4_preview.json")))
q = json.load(open(os.path.join(ROOT, "data", "v3_queue.json")))
os.makedirs(os.path.join(ROOT, "previews"), exist_ok=True)
res = {}
for d in req["dates"]:
    p = next(x for x in q if x["date"] == d and x["kind"] == "reel")
    out = os.path.join(ROOT, "previews", f"v4_{d}.mp4")
    pic = os.path.join(ROOT, "engine", "scenes", p.get("bg_file") or p["cover_file"])
    r = reel_v4.render(p, out, pic, music=daily_v3.music_for(p), workdir=f"/tmp/v4_{d}")
    open(os.path.join(ROOT, "previews", f"v4_{d}_caption.txt"), "w").write(reel_v4.caption(p))
    res[d] = {k: v for k, v in r.items() if k in ("errors", "duration", "beats", "recap_at")}
    res[d]["voice"] = "elevenlabs" if os.path.exists(f"/tmp/v4_{d}/vo0.mp3.words.json") else "free voice"
    print(d, res[d])
json.dump(res, open(os.path.join(ROOT, "previews", "v4_result.json"), "w"), indent=1)
