"""Say This Instead posting on brand spec v1 (Jacob, Dec 12, 2026), from Mon Dec 14.

One post a day from data/v3_queue.json at its own date and time (7:00pm / 7:30am CT alternating).
  Carousel (8 slides): Instagram carousel 1080x1350, Facebook Page native multi-photo post (same slides,
    same caption, same time), TikTok photo post from the 1080x1920 slides.
  Reel (12 to 20 s, brand voice): Instagram Reel, Facebook Page Reel, TikTok video, YouTube Short.
TikTok auto-posts (tiktok.auto_post in config). If TikTok refuses a post, it goes out as a draft instead and
Jacob's phone gets the reminder with the caption.
Every post passes the section 14 quality gate first; a post that fails is not scheduled, and Jacob is told.
Each run schedules today's and tomorrow's post, so a late GitHub run can't miss a slot; a slot that already
passed today goes out 20 minutes from now.
"""
import datetime as dt, json, os, urllib.request
import brand

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA, OUT = os.path.join(ROOT, "data"), os.path.join(ROOT, "out")
MUSIC = os.path.join(ROOT, "engine", "music", "emotional")


def notify(cfg, title, body, when_utc=None):
    topic = cfg.get("tiktok", {}).get("draft_notify_topic")
    if not topic:
        return
    h = {"Title": title, "Tags": "memo"}
    if when_utc:
        h["Delay"] = str(int(when_utc.timestamp()))
    try:
        urllib.request.urlopen(urllib.request.Request(f"https://ntfy.sh/{topic}", data=body.encode(), method="POST",
                                                      headers=h), timeout=20).read()
    except Exception as e:
        print("notification failed:", e)


def music_for(p):
    fs = sorted(f for f in os.listdir(MUSIC) if f.endswith(".m4a") and f.split("_")[0] in ("uplift", "nostalgia", "comfort"))
    return os.path.join(MUSIC, fs[sum(map(ord, p["date"])) % len(fs)]) if fs else None


def render(p):
    folder = os.path.join(OUT, f"v3_{p['date']}_{p['time'].replace(':', '')}")
    pic = os.path.join(ROOT, "engine", "scenes", p["cover_file"])
    if p["kind"] == "reel":
        import brand_voice
        os.makedirs(folder, exist_ok=True)
        r = brand.render_reel(p, os.path.join(folder, "reel.mp4"), pic, voice_fn=brand_voice.tts,
                              music=music_for(p), workdir=os.path.join(folder, "work"))
        if not os.environ.get("ELEVENLABS_API_KEY"):
            r["errors"].append("no ElevenLabs key: the reel would have no brand voice")
        return r
    return brand.render_carousel(p, folder, pic)


def run(cfg, day, tz, dry, rows):
    queue = json.load(open(os.path.join(DATA, "v3_queue.json")))
    tomorrow = (dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat()
    done = {(r["date"], r["time_ct"]) for r in rows if r.get("format", "").startswith("v3")
            and (r.get("ig_submission_id") or r.get("submission_id") or r.get("status", "").startswith("held"))}
    now = dt.datetime.now(tz)
    todo = sorted((p for p in queue if p["date"] in (day, tomorrow) and (p["date"], p["time"]) not in done),
                  key=lambda q: (q["date"], q["time"]))
    if not todo:
        print("v3: nothing left to schedule for", day, "and", tomorrow)
    for p in todo:
        fmt = f"v3 {p['kind']} | {p['series']} | formula {p['formula']}"
        hook = p.get("story_title") or f"{p['keyword']} {p['subtitle']}"
        row = {"date": p["date"], "time_ct": p["time"], "format": fmt, "topic": p["series"], "hook": hook,
               "caption": "", "file": "", "submission_id": "", "status": "rendered", "url": "", "source": "v3_queue"}
        r = render(p)
        if r["errors"]:
            row["status"] = "held: " + "; ".join(r["errors"])[:160]
            rows.append(row)
            print(p["date"], p["time"], row["status"])
            if not dry:
                notify(cfg, f"Say This Instead {p['date']} {p['time']} held", "Quality gate failed: " + "; ".join(r["errors"]))
            continue
        cap = brand.caption(p)
        row["caption"] = cap
        when = dt.datetime.fromisoformat(f"{p['date']}T{p['time']}").replace(tzinfo=tz)
        if when < now + dt.timedelta(minutes=10):
            when = now + dt.timedelta(minutes=20)
            print(p["date"], p["time"], "slot already passed: posting at", when.strftime("%H:%M"))
        when_utc = when.astimezone(dt.timezone.utc)
        when_s = when_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        if dry:
            print("dry run:", p["date"], p["time"], fmt, "|", hook, "|", r.get("reel") or r["ig"][0])
            continue
        from publish import (upload, schedule, schedule_carousel, schedule_instagram, schedule_facebook,
                             schedule_youtube)
        auto = cfg.get("tiktok", {}).get("auto_post", True)
        if p["kind"] == "reel":
            media = upload(r["reel"])
            jobs = {"ig": lambda: schedule_instagram(media, cap, when_s, cfg),
                    "fb": lambda: schedule_facebook(media, cap, when_s, cfg),
                    "tt": lambda d: schedule(r["reel"], cap, when_s, cfg, media_url=media, draft=d),
                    "yt": lambda: schedule_youtube(media, brand.yt_description(p), brand.yt_title(p), when_s, cfg)}
        else:
            ig_urls = [upload(f) for f in r["ig"]]
            tt_urls = [upload(f) for f in r["tt"]]
            jobs = {"ig": lambda: schedule_carousel("instagram", ig_urls, cap, when_s, cfg, title=hook),
                    "fb": lambda: schedule_carousel("facebook", ig_urls, cap, when_s, cfg, title=hook),
                    "tt": lambda d: schedule_carousel("tiktok", tt_urls, cap, when_s, cfg, title=hook, draft=d)}
        for key, sid, st in (("ig", "ig_submission_id", "ig_status"), ("fb", "fb_submission_id", "fb_status")):
            if key == "fb" and not cfg.get("facebook", {}).get("enabled"):
                continue
            try:
                row[sid], row[st] = jobs[key](), "scheduled"
            except SystemExit as e:
                row[st] = f"error: {e}"[:200]
            except Exception as e:
                row[st] = f"error: {str(e)[:150]}"
        try:
            row["submission_id"] = jobs["tt"](not auto)
            row["status"] = "scheduled" if auto else "draft sent"
        except Exception as e:
            err = str(e)[:150]
            try:  # TikTok refused the auto post: send it as a draft and remind Jacob
                row["submission_id"] = jobs["tt"](True)
                row["status"] = f"draft sent (auto post refused: {err})"[:200]
            except Exception as e2:
                row["status"] = f"error: {str(e2)[:150]}"
        if row["status"].startswith("draft"):
            notify(cfg, "Say This Instead: TikTok draft is in your inbox, post it now", cap, when_utc)
        if "yt" in jobs:
            try:
                row["yt_submission_id"], row["yt_status"] = jobs["yt"](), "scheduled"
            except SystemExit as e:
                row["yt_status"] = f"skipped: {e}"[:200]
            except Exception as e:
                row["yt_status"] = f"error: {str(e)[:150]}"
        rows.append(row)
        print(p["date"], p["time"], fmt, "| tiktok:", row["status"], "| ig:", row.get("ig_status"),
              "| fb:", row.get("fb_status"), "| yt:", row.get("yt_status", "n/a"), "|", hook)
