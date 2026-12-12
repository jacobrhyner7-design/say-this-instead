"""Renders preview posts with the real brand voice (GitHub has the ElevenLabs key). Nothing is posted.
Reads data/brand_preview.json {"dates": [...]} and writes previews/<date>/..."""
import json, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brand, brand_voice

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
req = json.load(open(os.path.join(ROOT, "data", "brand_preview.json")))
q = json.load(open(os.path.join(ROOT, "data", "v3_queue.json")))
out = os.path.join(ROOT, "previews")
os.makedirs(out, exist_ok=True)
report = {}
try:
    report["voice"] = brand_voice.voice_info()
except Exception as e:
    report["voice_error"] = str(e)[:300]
music_dir = os.path.join(ROOT, "engine", "music", "emotional")
tracks = sorted(f for f in os.listdir(music_dir) if f.endswith(".m4a") and f.split("_")[0] in ("uplift", "nostalgia", "comfort"))
for d in req["dates"]:
    p = next(x for x in q if x["date"] == d)
    pic = os.path.join(ROOT, "engine", "scenes", p["cover_file"])
    if p["kind"] == "reel":
        f = os.path.join(out, f"{d}_reel.mp4")
        r = brand.render_reel(p, f, pic, voice_fn=brand_voice.tts,
                              music=os.path.join(music_dir, tracks[sum(map(ord, d)) % len(tracks)]),
                              workdir=f"/tmp/rw_{d}")
        report[d] = {"duration": r["duration"], "errors": r["errors"]}
    else:
        r = brand.render_carousel(p, f"/tmp/car_{d}", pic)
        report[d] = {"errors": r["errors"]}
json.dump(report, open(os.path.join(out, "report.json"), "w"), indent=1)
print(json.dumps(report, indent=1))
