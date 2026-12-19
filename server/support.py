"""Instant support assistant.

Looks at the member's LIVE status (broker link, robot, balance, membership,
market, news) and answers in Roman Urdu within a second. If AI_API_KEY is
set, Claude writes the reply using the same live facts; otherwise a
built-in rule engine answers. Every reply offers WhatsApp support.
"""
import datetime as dt
import httpx
import store
import news
from config import settings

WA = settings.SUPPORT_WHATSAPP

from support_i18n import T, FAQ, LANG_NAME


def _t(key, lang, **kw):
    d = T[key]
    return d.get(lang, d['roman']).format(**kw)


def _market_open(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    wd, h = now.weekday(), now.hour
    if wd == 5 or (wd == 6 and h < 23) or (wd == 4 and h >= 22):
        return False
    return True


async def _facts(uid: str) -> dict:
    bot = await store.get_bot_status(uid)
    user = store.get_user(uid)
    linked = bool(await store.get_mt_account(uid))
    nb, title = await news.blocked()
    exp = user.get("expiry")
    active = uid == settings.OWNER_UID or (exp is not None and exp.replace(tzinfo=dt.timezone.utc) > dt.datetime.now(dt.timezone.utc)
                                          and user.get("plan", "none") != "none" and not user.get("blocked"))
    return {
        "owner": uid == settings.OWNER_UID,
        "name": user.get("name") or "",
        "membership_active": active,
        "broker_linked": linked,
        "robot_on": bool(bot.get("enabled")),
        "connection": bot.get("connection", "not connected"),
        "balance": bot.get("balance"),
        "today_pnl": bot.get("todayPnl"),
        "open_trades": bot.get("openTrades"),
        "robot_message": bot.get("lastMessage", ""),
        "day_locked": bot.get("dayLocked", ""),
        "market_open": _market_open(),
        "news_pause": title if nb else "",
    }


def _diagnose(f: dict, lang: str) -> list:
    out = []
    if not f["membership_active"]:
        out.append(_t("not_member", lang))
    if not f["broker_linked"]:
        out.append(_t("not_linked", lang))
    if f["broker_linked"] and not f["robot_on"]:
        out.append(_t("robot_off", lang))
    if f["connection"] == "error":
        out.append(_t("error", lang, msg=f["robot_message"]))
    if f["balance"] is not None and f["balance"] < settings.MIN_DEPOSIT and f["membership_active"] and f["broker_linked"] and not f["owner"]:
        out.append(_t("low_balance", lang, bal=f["balance"], min=settings.MIN_DEPOSIT))
    if not f["market_open"]:
        out.append(_t("market_closed", lang))
    if f["news_pause"]:
        out.append(_t("news", lang, t=f["news_pause"]))
    if f["day_locked"] == "target":
        out.append(_t("target_hit", lang, p=settings.MEMBER_DAILY_TARGET))
    if f["day_locked"] == "loss":
        out.append(_t("loss_hit", lang, p=settings.MEMBER_DAILY_LOSS))
    if not out and f["robot_on"]:
        out.append(_t("all_ok", lang, c=f["connection"], m=f["robot_message"]))
    return out


def _rule_reply(msg: str, f: dict, lang: str) -> str:
    m = msg.lower()
    parts = _diagnose(f, lang)
    for keys, ans in FAQ:
        if any(k in m for k in keys):
            parts.append(ans.get(lang, ans["roman"]).format(min=settings.MIN_DEPOSIT))
            break
    else:
        if not parts:
            parts.append(_t("ask_detail", lang))
    parts.append(_t("whatsapp", lang, wa=WA))
    return "\n\n".join(parts)


async def _ai_reply(msg: str, f: dict, lang: str) -> str | None:
    if not settings.AI_API_KEY:
        return None
    system = (
        "You are the support assistant of LK EA BOT, a gold (XAUUSD) trading robot app. "
        f"Reply ONLY in {LANG_NAME.get(lang, LANG_NAME['roman'])}, short and simple, max 6 lines, step by step. "
        "Use the LIVE FACTS to find the exact cause. Rules: members stop for the day at +10% profit "
        "or -5% loss; no trades 5 minutes before/after high-impact USD news; minimum deposit $100; "
        "robot needs ~1 hour of candles after market opens. Never promise profit. "
        f"End by offering WhatsApp support: {WA}.")
    try:
        async with httpx.AsyncClient(timeout=25) as c:
            r = await c.post("https://api.anthropic.com/v1/messages", headers={
                "x-api-key": settings.AI_API_KEY, "anthropic-version": "2023-06-01",
                "content-type": "application/json"}, json={
                "model": "claude-haiku-5-5", "max_tokens": 400, "system": system,
                "messages": [{"role": "user", "content": f"LIVE FACTS: {f}\n\nUser: {msg}"}]})
            if r.status_code == 200:
                return "".join(b.get("text", "") for b in r.json().get("content", []))
    except Exception:
        pass
    return None


async def answer(uid: str, msg: str, lang: str = "roman") -> dict:
    lang = lang if lang in LANG_NAME else "roman"
    f = await _facts(uid)
    reply = await _ai_reply(msg, f, lang) or _rule_reply(msg, f, lang)
    return {"reply": reply, "whatsapp": WA}
