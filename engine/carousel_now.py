"""One-off: send one queued Say This Instead carousel to TikTok as a draft right now (push data/carousel_now.json).
data/carousel_now.json: {"date": "YYYY-MM-DD", "time": "20:00"}  (the queued post to send; it is removed from the queue)."""
import datetime as dt, json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
import daily, make_video  # noqa: E402
from publish import upload, schedule_carousel, status  # noqa: E402

cfg = json.load(open(os.path.join(ROOT, "config.json")))
req = json.load(open(os.path.join(ROOT, "data", "carousel_now.json")))
qp = os.path.join(ROOT, "data", "queue.json")
q = json.load(open(qp))
p = next(x for x in q if x["date"] == req["date"] and x["time"] == req["time"])
tall, _ = make_video.make_carousel(p, os.path.join(ROOT, "out", "carousel_now"))
urls = [upload(x) for x in tall]
when = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
caption = daily.build_caption(p, 1, cfg["tiktok"].get("caption_add", ""), platform="tiktok")
sid = schedule_carousel("tiktok", urls, caption, when, cfg, title=daily.hook_of(p), draft=True)
q.remove(p); json.dump(q, open(qp, "w"), indent=1, ensure_ascii=False)
out = {"submission_id": sid, "at": when, "post": p.get("title") or p.get("says"), "checks": []}
for _ in range(16):
    time.sleep(30)
    try:
        s = status(sid)
    except Exception as e:
        s = {"status": "lookup failed", "errorMessage": str(e)[:150]}
    out["checks"].append({"status": s.get("status"), "error": s.get("errorMessage"), "url": s.get("publicUrl")})
    if s.get("status") in ("published", "failed") or s.get("errorMessage"):
        break
json.dump(out, open(os.path.join(ROOT, "data", "carousel-now-result.json"), "w"), indent=2, ensure_ascii=False)
print(json.dumps(out, indent=2))
