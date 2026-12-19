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

FAQ = [
    (("trade nahi", "trade nhi", "no trade", "trade kyu", "trade ku", "kuch nahi", "chal nahi"),
     "Robot sirf tab trade leta hai jab setup bane. Market khulne ke ~1 ghante baad tak robot chart padhta hai, news ke 5 minute pehle/baad trade nahi leta, aur aaj ka 10% profit ya 5% loss pura ho jaye to kal tak ruk jata hai."),
    (("error", "masla", "problem", "issue", "kaam nahi"),
     "App band karke dobara kholein. Robot tab me 'Connected' hara hona chahiye. Agar laal 'Error' ho to Robot switch OFF karke 10 second baad ON karein."),
    (("link", "connect", "broker", "login", "server", "password"),
     "Robot tab → Link Broker Account → apna MT5 server naam (jaise ICMarketsSC-MT5-3), login number aur trading password daalein → Connect. 1–3 minute lagte hain."),
    (("deposit", "paise", "balance", "fund"),
     f"Robot chalane ke liye account me kam se kam ${settings.MIN_DEPOSIT:.0f} hone chahiye. Deposit apne broker ki website/app se karein, robot khud naya balance dekh lega."),
    (("withdraw", "nikal"),
     "Withdrawal apne broker (IC Markets, Exness, waghera) ki website/app se karein. Pehle Robot OFF kar dein taake khuli trade na ho."),
    (("loss", "nuqsan", "nuksan"),
     f"Member account me din ka {settings.MEMBER_DAILY_LOSS:.0f}% loss hote hi robot us din band ho jata hai, aur har trade me SL lagta hai."),
    (("profit", "nafa", "target"),
     f"Din ka {settings.MEMBER_DAILY_TARGET:.0f}% profit pura hote hi robot trades band karke kal tak ruk jata hai."),
    (("membership", "plan", "subscription", "payment", "renew", "expire"),
     "Membership ke liye Account tab → Plans dekhein. Payment ke baad admin aapka plan active kar dega."),
    (("stop", "band", "off"),
     "Robot tab me switch OFF karein. Sab trades foran band karni hon to laal STOP button dabayein."),
    (("market", "time", "waqt", "khulta", "band hai"),
     "Gold market Monday subah ~4 baje (PKT) khulta hai aur Saturday subah ~3 baje band hota hai."),
    (("funded", "prop", "ftmo"),
     "Funded account bhi link ho sakta hai agar aapki prop firm EA/robot allow karti hai. Apne firm ke rules zaroor check karein."),
]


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


def _diagnose(f: dict) -> list:
    out = []
    if not f["membership_active"]:
        out.append("❗ Aapki membership active nahi hai — Account tab → Plans se renew karein.")
    if not f["broker_linked"]:
        out.append("❗ Broker abhi link nahi hai — Robot tab → Link Broker Account.")
    if f["broker_linked"] and not f["robot_on"]:
        out.append("❗ Robot OFF hai — Robot tab me switch ON karein.")
    if f["connection"] == "error":
        out.append(f"❗ Robot me error: {f['robot_message']} — switch OFF karke 10 second baad ON karein.")
    if f["balance"] is not None and f["balance"] < settings.MIN_DEPOSIT and f["membership_active"] and f["broker_linked"] and not f["owner"]:
        out.append(f"❗ Balance ${f['balance']:.2f} hai — kam se kam ${settings.MIN_DEPOSIT:.0f} chahiye.")
    if not f["market_open"]:
        out.append("ℹ️ Market abhi band hai — Monday ~4 AM (PKT) khulega.")
    if f["news_pause"]:
        out.append(f"ℹ️ Abhi news ki wajah se 5 minute ka pause hai: {f['news_pause']}.")
    if f["day_locked"] == "target":
        out.append("✅ Aaj ka 10% profit target pura ho gaya — robot kal phir trade karega.")
    if f["day_locked"] == "loss":
        out.append("ℹ️ Aaj 5% loss limit lag gayi — robot kal phir trade karega.")
    if not out and f["robot_on"]:
        out.append(f"✅ Sab theek hai. Robot ON aur {f['connection']}. Status: {f['robot_message']}")
    return out


def _rule_reply(msg: str, f: dict) -> str:
    m = msg.lower()
    parts = _diagnose(f)
    for keys, ans in FAQ:
        if any(k in m for k in keys):
            parts.append(ans)
            break
    else:
        if not parts:
            parts.append("Apna masla thoda detail me likhein (jaise: trade nahi le raha, error, broker link, deposit).")
    parts.append(f"Masla hal na ho to WhatsApp karein: {WA}")
    return "\n\n".join(parts)


async def _ai_reply(msg: str, f: dict) -> str | None:
    if not settings.AI_API_KEY:
        return None
    system = (
        "You are the support assistant of LK EA BOT, a gold (XAUUSD) trading robot app. "
        "Reply in short, simple Roman Urdu (Urdu in English letters), max 6 lines, step by step. "
        "Use the LIVE FACTS to find the exact cause. Rules: members stop for the day at +10% profit "
        "or -5% loss; no trades 5 minutes before/after high-impact USD news; minimum deposit $100; "
        "robot needs ~1 hour of candles after market opens. Never promise profit. "
        f"End with: 'Masla hal na ho to WhatsApp karein: {WA}'.")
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


async def answer(uid: str, msg: str) -> dict:
    f = await _facts(uid)
    reply = await _ai_reply(msg, f) or _rule_reply(msg, f)
    return {"reply": reply, "whatsapp": WA}
