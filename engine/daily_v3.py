"""Say This Instead posting on brand spec v1 (Jacob, Dec 12, 2026), from Mon Dec 14.

Two posts a day from data/v3_queue.json (Jacob, Dec 14): 7:30am CT carousel, 7:00pm CT reel (7 to 12 s,
cut from that day's carousel). Never skip a slot: a post that fails the quality gate is swapped for an
approved backup from data/v3_backups.json (same kind), and the failed post goes to data/v3_fix.json to be
fixed and used in the next open slot. Jacob gets a notification either way.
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
    """Say This Instead's own beds (Jacob, Dec 15): premium, dark, luxury, confident. engine/music/premium."""
    d = os.path.join(ROOT, "engine", "music", "premium")
    fs = sorted(f for f in os.listdir(d) if f.endswith(".m4a")) if os.path.isdir(d) else []
    return os.path.join(d, fs[sum(map(ord, p["date"])) % len(fs)]) if fs else None


def yt_item(p):
    """v4 and v4h reels carry swaps/says instead of one dont/say pair; the YouTube description needs the pair
    (Dec 26 and Dec 28 YouTube posts failed with KeyError 'dont')."""
    if "dont" in p and "say" in p:
        return p
    q = dict(p)
    if p.get("swaps"):
        q["dont"], q["say"] = p["swaps"][0][0], p["swaps"][0][1]
    elif p.get("weak"):
        q["dont"], q["say"] = p["weak"], p["says"][0]
    q.setdefault("keyword", p.get("hook_text", "")); q.setdefault("subtitle", "")
    return q


def render(p):
    folder = os.path.join(OUT, f"v3_{p['date']}_{p['time'].replace(':', '')}")
    if p["kind"] == "reel" and p.get("format") == "v4h":  # Jacob, Dec 26/27: wide-net hook reels (reel_hook.py)
        import reel_hook
        os.makedirs(folder, exist_ok=True)
        r = reel_hook.render(p, os.path.join(folder, "reel.mp4"), music=music_for(p), workdir=os.path.join(folder, "work"))
        r.setdefault("errors", [])
        return r
    pic = os.path.join(ROOT, "engine", "scenes", p["cover_file"])
    if p["kind"] == "reel" and p.get("format") == "v4":   # Jacob, Dec 19: new reel format (reel_v4.py)
        import reel_v4
        os.makedirs(folder, exist_ok=True)
        r = reel_v4.render(p, os.path.join(folder, "reel.mp4"), pic, music=music_for(p), workdir=os.path.join(folder, "work"))
        r.setdefault("errors", [])
        r["errors"] += review_errors(p)
        return r
    if p["kind"] == "reel":   # Jacob, Dec 14: 7 to 12 s reel cut from that day's carousel, no voice
        os.makedirs(folder, exist_ok=True)
        return brand.render_short_reel(p, os.path.join(folder, "reel.mp4"), pic, music=music_for(p),
                                       workdir=os.path.join(folder, "work"))
    return brand.render_carousel(p, folder, pic, music=music_for(dict(p, date=p["date"] + "c")))


def review_errors(p):
    """Jacob, Dec 19: the first two v4 reels are not scheduled until he approves them (data/v4_approved.json)."""
    rv = CFG_V4.get("review_first", [])
    if p.get("date") not in rv:
        return []
    ap = os.path.join(DATA, "v4_approved.json")
    ok = json.load(open(ap)) if os.path.exists(ap) else []
    return [] if p["date"] in ok else ["waiting for Jacob's review (v4 reel)"]


try:
    CFG_V4 = json.load(open(os.path.join(ROOT, "config.json"))).get("sti_reel_v4", {})
except Exception:
    CFG_V4 = {}


def use_backup(failed, errs, dry):
    """Swap a post that failed the gate for the first approved backup of the same kind that passes.
    The backup takes the failed post's date and time; the failed post goes to data/v3_fix.json."""
    path = os.path.join(DATA, "v3_backups.json")
    backups = json.load(open(path)) if os.path.exists(path) else []
    for i, b in enumerate(backups):
        if b.get("kind") != failed["kind"]:
            continue
        cand = dict(b, date=failed["date"], time=failed["time"])
        r = render(cand)
        if r["errors"]:
            print("backup failed the gate too:", b.get("keyword"), r["errors"])
            continue
        if not dry:
            json.dump(backups[:i] + backups[i + 1:], open(path, "w"), indent=1, ensure_ascii=False)
            fpath = os.path.join(DATA, "v4_held.json" if any("review" in e for e in errs) else "v3_fix.json")
            fix = json.load(open(fpath)) if os.path.exists(fpath) else []
            fix.append(dict(failed, gate_errors=errs))
            json.dump(fix, open(fpath, "w"), indent=1, ensure_ascii=False)
        return cand, r
    return None, None


def headline(p):
    return (p.get("story_title") or f"{p.get('keyword')} {p.get('subtitle')}").strip().upper()


def _words(t):
    import re
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", (t or "").lower().replace("'", "")).split())


def neighbour_errors(queue, p):
    """Jacob, Dec 16: the same cover may never sit on back-to-back posts. A post fails the gate if the slot before
    or after it uses the same cover picture or the same cover headline (a reel needs its own picture and title,
    even when it is cut from that day's carousel). Also no picture reused within 7 days."""
    qs = sorted(queue, key=lambda q: (q["date"], q["time"]))
    i = next(k for k, q in enumerate(qs) if q["date"] == p["date"] and q["time"] == p["time"])
    errs = []
    for j in (i - 1, i + 1):
        if 0 <= j < len(qs):
            n = qs[j]
            if n.get("cover_file") == p.get("cover_file"):
                errs.append(f"same cover picture as {n['date']} {n['time']}")
            if headline(n) == headline(p):
                errs.append(f"same cover headline as {n['date']} {n['time']}")
            a, b = _words(p.get("keyword") or p.get("story_title")), _words(headline(n))
            c, e = _words(n.get("keyword") or n.get("story_title")), _words(headline(p))
            if (a and a in b) or (c and c in e):
                errs.append(f"cover title repeats the title of {n['date']} {n['time']}")
    d0 = dt.date.fromisoformat(p["date"])
    for n in qs:
        if n is not qs[i] and n.get("cover_file") == p.get("cover_file") and abs((dt.date.fromisoformat(n["date"]) - d0).days) < 7:
            errs.append(f"cover picture reused within 7 days ({n['date']} {n['time']})")
            break
    return sorted(set(errs))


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
        r["errors"] = r["errors"] + neighbour_errors(queue, p)
        if r["errors"]:
            failed, errs = p, r["errors"]
            p, r = use_backup(failed, errs, dry)
            if p is None:
                row["status"] = "held: " + "; ".join(errs)[:160]
                rows.append(row)
                print(failed["date"], failed["time"], row["status"], "(no backup passed)")
                if not dry:
                    notify(cfg, f"Say This Instead {failed['date']} {failed['time']}: NO POST", "Quality gate failed and no backup passed: " + "; ".join(errs))
                continue
            fmt = f"v3 {p['kind']} | {p['series']} | formula {p['formula']} | backup"
            hook = p.get("story_title") or f"{p['keyword']} {p['subtitle']}"
            row.update({"format": fmt, "topic": p["series"], "hook": hook})
            print(failed["date"], failed["time"], "failed the gate:", "; ".join(errs), "| posting backup:", hook)
            if not dry:
                notify(cfg, f"Say This Instead {failed['date']} {failed['time']}: backup posted",
                       f"Quality gate failed ({'; '.join(errs)}). Posted backup '{hook}' instead. The original is in data/v3_fix.json for the next open slot.")
        if p.get("format") == "v4h":
            import reel_hook
            cap = reel_hook.caption(p)
        elif p.get("format") == "v4":
            import reel_v4
            cap = reel_v4.caption(p)
        else:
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
            thumb = upload(r["thumb"]) if r.get("thumb") else None   # cover = thumbnail (Jacob, Dec 15)
            jobs = {"ig": lambda: schedule_instagram(media, cap, when_s, cfg, cover_url=thumb),
                    "fb": lambda: schedule_facebook(media, cap, when_s, cfg),
                    "tt": lambda d: schedule(r["reel"], cap, when_s, cfg, media_url=media, draft=d),
                    "yt": lambda: schedule_youtube(media, brand.yt_description(yt_item(p)), brand.yt_title(yt_item(p)), when_s, cfg,
                                                  thumbnail_url=thumb)}
        else:
            ig_urls = [upload(f) for f in r["ig"]]
            tt_urls = [upload(f) for f in r["tt"]]
            # slide 1 as a video with our music (Jacob, Dec 15); photos only if the platform refuses the mix
            mixed = ([upload(r["cover_video"])] + ig_urls[1:]) if r.get("cover_video") else ig_urls

            def with_music(platform):
                if not cfg.get("carousel_video", {}).get(platform, True):   # platform posts photos only
                    return schedule_carousel(platform, ig_urls, cap, when_s, cfg, title=hook)
                try:
                    return schedule_carousel(platform, mixed, cap, when_s, cfg, title=hook)
                except (SystemExit, Exception) as e:
                    if mixed is ig_urls:
                        raise
                    print(platform, "refused the video cover slide, posting photos only:", str(e)[:150])
                    return schedule_carousel(platform, ig_urls, cap, when_s, cfg, title=hook)
            jobs = {"ig": lambda: with_music("instagram"),
                    "fb": lambda: with_music("facebook"),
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
