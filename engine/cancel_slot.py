"""Cancel what is still scheduled in Blotato at one time slot (Jacob, Dec 12: the new look starts tonight,
so the old-style 8pm post is cancelled). data/cancel.json {"date": "YYYY-MM-DD", "slot": "20:00", "mode": "list"|"cancel"}
Writes data/cancel-result.json."""
import datetime as dt, json, os, sys, urllib.request
from zoneinfo import ZoneInfo
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
from publish import _call  # noqa: E402

cfg = json.load(open(os.path.join(ROOT, "config.json")))
job = json.load(open(os.path.join(ROOT, "data", "cancel.json")))
tz = ZoneInfo(cfg["timezone"])
when = dt.datetime.fromisoformat(f"{job['date']}T{job['slot']}").replace(tzinfo=tz).astimezone(dt.timezone.utc)
ACCTS = {}
for plat in ("tiktok", "instagram", "facebook", "youtube"):
    a = cfg.get(plat, {}).get("account_id")
    if a:
        ACCTS[str(a)] = plat


def find(obj, *names):
    if isinstance(obj, dict):
        for n in names:
            if n in obj and obj[n] not in (None, ""):
                return obj[n]
        for v in obj.values():
            got = find(v, *names)
            if got not in (None, ""):
                return got
    return None


def at_slot():
    out, cursor = [], None
    for _ in range(10):
        res = _call("GET", "/schedules?limit=50" + (f"&cursor={cursor}" if cursor else ""))
        items = res.get("items") or res.get("data") or []
        for it in items:
            acct = str(find(it, "accountId") or find(find(it, "account") or {}, "id") or "")
            t = find(it, "scheduledAt", "scheduledTime")
            try:
                t = dt.datetime.fromisoformat(str(t).replace("Z", "+00:00"))
            except Exception:
                continue
            if acct in ACCTS and abs((t - when).total_seconds()) <= 90:
                out.append({"id": str(it.get("id")), "platform": ACCTS[acct]})
        cursor = res.get("cursor")
        if not cursor:
            break
    return out


def cancel(sid):
    req = urllib.request.Request(f"https://backend.blotato.com/v2/schedules/{sid}", method="DELETE",
                                 headers={"blotato-api-key": os.environ["BLOTATO_API_KEY"]})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status


old = at_slot()
result = {"when_utc": when.isoformat(), "found": old, "mode": job["mode"], "cancelled": [], "errors": []}
if job["mode"] == "cancel":
    for m in old:
        try:
            cancel(m["id"])
            result["cancelled"].append(m)
        except Exception as e:
            result["errors"].append(f"{m['id']}: {str(e)[:100]}")
    result["after"] = at_slot()
json.dump(result, open(os.path.join(ROOT, "data", "cancel-result.json"), "w"), indent=2)
print(json.dumps(result, indent=2))
