"""Say This Instead v2 posting (from Dec 14, 2026, approved by Jacob Dec 11/12).

One post a day from data/v2_queue.json at the item's own date and time (first 2 weeks alternate 19:00 and 07:30 CT).
  Instagram: native carousel (1080x1350) for formats A and C, the slide reel for format B.
  Facebook: the same post, as an automatic copy.
  TikTok: its own 1080x1920 renders, sent as a draft (slides or reel), plus a phone reminder (ntfy) at post time
          with the caption to paste.
Captions carry SAVE and SEND only: no comment keywords, no first comment.
Each run schedules today's AND tomorrow's post, so a late GitHub run can never miss a morning slot.
A slot that already passed today goes out 20 minutes from now instead.
"""
import datetime as dt, json, os
import v2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA, OUT = os.path.join(ROOT, "data"), os.path.join(ROOT, "out")


def check(p):
    """Rules from the brief. A post that fails is skipped (logged), never posted."""
    errs = []
    if len(p["hook"].split()) >= 12:
        errs.append("hook is 12+ words")
    if v2.giveaway(p):
        errs.append("hook gives away the script")
    for s in [p.get("say", "")] + [b for _, b in p.get("pairs", [])]:
        if len(s.split()) > 30:
            errs.append(f"script over 30 words: {s[:40]}")
    text = json.dumps(p, ensure_ascii=False)
    if "—" in text:
        errs.append("em dash")
    for kw in ("Comment ", "comment ", "PLAYBOOK", "SCRIPT", "RAISE"):
        if kw in v2.caption(p):
            errs.append(f"keyword in caption: {kw}")
    return errs


def run(cfg, day, tz, dry, rows):
    queue = json.load(open(os.path.join(DATA, "v2_queue.json")))
    tomorrow = (dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat()
    done = {(r["date"], r["time_ct"]) for r in rows if r.get("format", "").startswith("v2")
            and (r.get("ig_submission_id") or r.get("submission_id") or r.get("status", "").startswith("skipped"))}
    now = dt.datetime.now(tz)
    todo = [p for p in queue if p["date"] in (day, tomorrow) and (p["date"], p["time"]) not in done]
    if not todo:
        print("v2: nothing left to schedule for", day, "and", tomorrow)
        return
    for p in sorted(todo, key=lambda q: (q["date"], q["time"])):
        fmt = f"v2 {p['format']} {p.get('template', 'plain')}"
        row = {"date": p["date"], "time_ct": p["time"], "format": fmt, "topic": p.get("pillar", ""),
               "hook": p["hook"], "caption": "", "file": "", "submission_id": "", "status": "rendered",
               "url": "", "source": "v2_queue"}
        errs = check(p)
        if errs:
            row["status"] = "skipped: " + "; ".join(errs)[:150]
            rows.append(row)
            print(p["date"], p["time"], row["status"])
            continue
        folder = os.path.join(OUT, f"v2_{p['date']}_{p['time'].replace(':', '')}")
        r = v2.render(p, folder)
        cap = v2.caption(p)
        row["caption"], row["file"] = cap, os.path.basename(folder)
        when = dt.datetime.fromisoformat(f"{p['date']}T{p['time']}").replace(tzinfo=tz)
        if when < now + dt.timedelta(minutes=10):
            when = now + dt.timedelta(minutes=20)
            print(p["date"], p["time"], "slot already passed: posting at", when.strftime("%H:%M"))
        when_utc = when.astimezone(dt.timezone.utc)
        when_s = when_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        if dry:
            print("dry run:", p["date"], p["time"], fmt, "|", p["hook"], "|", folder)
            continue
        from publish import upload, schedule, schedule_carousel, schedule_instagram, schedule_facebook
        from notify import draft_caption
        title = p["hook"]
        # TikTok: its own 9:16 renders, as a draft
        try:
            if r["reel"]:
                row["submission_id"] = schedule(r["reel"], cap, when_s, cfg, media_url=upload(r["reel"]), draft=True)
            else:
                row["submission_id"] = schedule_carousel("tiktok", [upload(f) for f in r["tt"]], cap, when_s, cfg,
                                                         title=title, draft=True)
            row["status"] = "draft sent"
            draft_caption(cap, "Say This Instead (TikTok draft is in your inbox, post it now)", when_utc)
        except SystemExit as e:
            row["status"] = f"error: {e}"[:200]
        except Exception as e:
            row["status"] = f"error: {str(e)[:150]}"
        # Instagram native, Facebook auto copy
        try:
            if r["reel"]:
                media = upload(r["reel"])
                ig_id = schedule_instagram(media, cap, when_s, cfg)
                fb_call = lambda: schedule_facebook(media, cap, when_s, cfg)
            else:
                urls = [upload(f) for f in r["ig"]]
                ig_id = schedule_carousel("instagram", urls, cap, when_s, cfg, title=title)
                fb_call = lambda: schedule_carousel("facebook", urls, cap, when_s, cfg, title=title)
            row["ig_submission_id"], row["ig_status"] = ig_id, "scheduled"
        except SystemExit as e:
            row["ig_status"], fb_call = f"error: {e}"[:200], None
        except Exception as e:
            row["ig_status"], fb_call = f"error: {str(e)[:150]}", None
        if cfg.get("facebook", {}).get("enabled") and fb_call:
            try:
                row["fb_submission_id"], row["fb_status"] = fb_call(), "scheduled"
            except Exception as e:
                row["fb_status"] = f"error: {str(e)[:150]}"
        rows.append(row)
        print(p["date"], p["time"], fmt, "| tiktok:", row["status"], "| ig:", row.get("ig_status"),
              "| fb:", row.get("fb_status"), "|", p["hook"])
