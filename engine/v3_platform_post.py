"""Repost one v3 carousel slot to ONE platform only, photos only (no video cover slide).
Reads data/v3_platform_post.json {"date","time","platform"}; posts 20 minutes from now; writes the result next to it.
Used when one platform mangled or refused the day's post (first use: Dec 16 Facebook)."""
import datetime as dt, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import brand, daily_v3
from publish import upload, schedule_carousel
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
req = json.load(open(os.path.join(ROOT, "data", "v3_platform_post.json")))
cfg = json.load(open(os.path.join(ROOT, "config.json")))
p = next(x for x in json.load(open(os.path.join(ROOT, "data", "v3_queue.json")))
         if x["date"] == req["date"] and x["time"] == req["time"] and x["kind"] == "carousel")
r = daily_v3.render(p)
cap = brand.caption(p)
hook = p.get("story_title") or f"{p['keyword']} {p['subtitle']}"
when = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
urls = [upload(f) for f in r["ig"]]
sid = schedule_carousel(req["platform"], urls, cap, when, cfg, title=hook)
out = dict(req, submission_id=sid, slides=len(urls), scheduled_for=when, done=dt.datetime.utcnow().isoformat())
json.dump(out, open(os.path.join(ROOT, "data", "v3_platform_post-result.json"), "w"), indent=1)
print(out)
