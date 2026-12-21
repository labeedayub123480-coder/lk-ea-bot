"""High-impact USD/EUR news filter (ForexFactory weekly calendar, free feed).

No new trades / pending orders from NEWS_MINUTES before until NEWS_MINUTES
after any high-impact USD event. Applies to owner AND members.
"""
import datetime as dt
import time
import httpx

FEEDS = ["https://nfs.faireconomy.media/ff_calendar_thisweek.json",
         "https://nfs.faireconomy.media/ff_calendar_nextweek.json"]
NEWS_MINUTES = 5
_cache = {"at": 0.0, "events": []}


async def _refresh():
    if time.time() - _cache["at"] < 3600 and _cache["events"]:
        return
    events = []
    async with httpx.AsyncClient(timeout=20) as c:
        for url in FEEDS:
            try:
                r = await c.get(url)
                if r.status_code != 200:
                    continue
                for e in r.json():
                    if e.get("country") in ("USD", "EUR") and e.get("impact") == "High":
                        try:
                            t = dt.datetime.fromisoformat(e["date"]).astimezone(dt.timezone.utc)
                        except Exception:
                            continue
                        events.append((t, e.get("title", "News")))
            except Exception:
                pass
    if events:
        _cache["events"] = sorted(set(events))
        _cache["at"] = time.time()


async def blocked(now: dt.datetime | None = None):
    """Return (True, 'title @ HH:MM UTC') if we are inside a news window."""
    await _refresh()
    now = now or dt.datetime.now(dt.timezone.utc)
    w = dt.timedelta(minutes=NEWS_MINUTES)
    for t, title in _cache["events"]:
        if t - w <= now <= t + w:
            return True, f"{title} ({t.strftime('%H:%M')} UTC)"
    return False, ""


async def upcoming(limit=3):
    await _refresh()
    now = dt.datetime.now(dt.timezone.utc)
    return [(t, title) for t, title in _cache["events"] if t >= now][:limit]
