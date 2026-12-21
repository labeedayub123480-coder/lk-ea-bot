import os
import asyncio
"""LK EA BOT bridge API.

Endpoints the phone calls (all require a Firebase ID token):
  POST /bridge/connect  -> link broker account
  POST /bridge/start    -> start robot (mode, risk, symbol)
  POST /bridge/stop     -> stop robot
  POST /bridge/panic    -> close all + stop
  POST /ai/scan         -> AI chart scanner

Run locally:   uvicorn main:app --reload
Deploy:        set env vars (see config.py) and run uvicorn on the host.
"""
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
import html as _html
from pydantic import BaseModel
from typing import Optional

import store
from config import settings
from trade_engine import engine
from ai_scanner import scan_chart

app = FastAPI(title="LK EA BOT Bridge")

from fastapi.middleware.cors import CORSMiddleware
# Browser (web) version of the app; requests are still protected by Firebase ID tokens.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
async def _startup():
    store.init()
    asyncio.create_task(_keep_alive())
    asyncio.create_task(_restore_bots())
    asyncio.create_task(engine.watchdog())


async def _keep_alive():
    """Ping our own public URL so the free Render instance does not sleep."""
    import httpx
    url = os.environ.get("RENDER_EXTERNAL_URL", "https://lk-ea-bot.onrender.com")
    while True:
        await asyncio.sleep(240)
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                await c.get(url + "/")
        except Exception:
            pass


async def _restore_bots():
    """After a server restart, switch back on every robot that was ON."""
    await asyncio.sleep(5)
    if os.environ.get("RESTORE_BOTS", "1") == "0":
        return
    try:
        docs = store.db().collection("bots").where("enabled", "==", True).stream()
        for d in docs:
            cfg = d.to_dict()
            try:
                await engine.start_bot(d.id, {
                    "mode": cfg.get("mode", "scalping"),
                    "riskPercent": cfg.get("riskPercent", 1.0),
                    "symbol": cfg.get("symbol", "XAUUSD"),
                    "enabled": True,
                })
            except Exception as e:
                await store.update_bot_status(d.id, {"lastMessage": f"Restart: {str(e)[:120]}"})
    except Exception:
        pass


def _uid(authorization: Optional[str]) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing token")
    try:
        return store.verify_token(authorization.split(" ", 1)[1])
    except Exception:
        raise HTTPException(401, "Invalid token")


class ConnectReq(BaseModel):
    server: str
    login: str
    password: str
    platform: str = "mt5"


class StartReq(BaseModel):
    mode: str = "scalping"
    riskPercent: float = 1.0
    symbol: str = "XAUUSD"
    enabled: bool = True
    brokerServer: str = ""
    brokerLogin: str = ""


class RemoveReq(BaseModel):
    accountId: str


class SupportReq(BaseModel):
    message: str
    lang: str = "roman"


class ScanReq(BaseModel):
    image: str  # base64


@app.get("/")
async def health():
    return {"ok": True, "service": "LK EA BOT bridge"}


@app.post("/bridge/connect")
async def connect(req: ConnectReq, authorization: str = Header(None)):
    uid = _uid(authorization)
    try:
        await engine.connect_account(
            uid, req.server, req.login, req.password, req.platform)
        await store.update_bot_status(uid, {"connection": "connected",
                                            "brokerServer": req.server,
                                            "brokerLogin": req.login})
        return {"ok": True}
    except Exception as e:
        await store.update_bot_status(uid, {"connection": "error",
                                            "lastMessage": str(e)[:160]})
        raise HTTPException(400, str(e))


@app.post("/bridge/start")
async def start(req: StartReq, authorization: str = Header(None)):
    uid = _uid(authorization)
    try:
        await engine.start_bot(uid, req.model_dump())
        return {"ok": True}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/bridge/stop")
async def stop(authorization: str = Header(None)):
    uid = _uid(authorization)
    await engine.stop_bot(uid)
    return {"ok": True}


@app.post("/bridge/panic")
async def panic(authorization: str = Header(None)):
    uid = _uid(authorization)
    await engine.panic(uid)
    return {"ok": True}


@app.post("/bridge/remove")
async def remove_account(req: RemoveReq, authorization: str = Header(None)):
    uid = _uid(authorization)
    if uid != settings.OWNER_UID:
        raise HTTPException(403, "Only the owner can remove accounts")
    await engine.remove_account(uid, req.accountId)
    return {"ok": True}


@app.post("/support/chat")
async def support_chat(req: SupportReq, authorization: str = Header(None)):
    uid = _uid(authorization)
    import support
    return await support.answer(uid, req.message[:1000], req.lang)


@app.post("/ai/scan")
async def ai_scan(req: ScanReq, authorization: str = Header(None)):
    _uid(authorization)
    try:
        return await scan_chart(req.image)
    except Exception as e:
        raise HTTPException(400, str(e))


@app.get("/live", response_class=HTMLResponse)
async def live(k: str = ""):
    """Read-only live robot status for the owner (secret link, no Firestore)."""
    if not os.environ.get("LIVE_KEY") or k != os.environ["LIVE_KEY"]:
        raise HTTPException(404, "Not found")
    rows = []
    for key, w in engine.workers.items():
        if not key.startswith(settings.OWNER_UID + ":"):
            continue
        t = w.connection.terminal_state if w.connection else None
        info = (t.account_information or {}) if t else {}
        pos = w._mine(t.positions, w.cfg["symbol"]) if t else []
        p = t.price(w.cfg["symbol"]) if t else None
        ptxt = "".join(
            f"<li>{_html.escape(str(x.get('type','')).replace('POSITION_TYPE_',''))} {x.get('volume')} @ {x.get('openPrice')} "
            f"SL {x.get('stopLoss')} TP {x.get('takeProfit')} | P/L ${x.get('profit', 0):.2f}</li>" for x in pos) or "<li>Koi trade khuli nahi</li>"
        rows.append(f"""<div class=card><h2>{_html.escape(str(w.meta.get('login','')))} · {_html.escape(str(w.meta.get('server','')))}</h2>
<p><b>Symbol:</b> {_html.escape(w.cfg['symbol'])} &nbsp; <b>Price:</b> {p['bid'] if p else '-'} / {p['ask'] if p else '-'}</p>
<p><b>Balance:</b> ${info.get('balance', 0):.2f} &nbsp; <b>Equity:</b> ${info.get('equity', 0):.2f}</p>
<p><b>Robot:</b> {_html.escape(str(w.last.get('lastMessage', 'Shuru ho raha hai…')))}</p>
<p><b>Market:</b> {'Khula' if w._market_open() else 'Band'} &nbsp; <b>Aaj trades:</b> {w._trades_today}</p>
<h3>Khuli trades</h3><ul>{ptxt}</ul></div>""")
    body = "".join(rows) or "<div class=card><h2>Robot OFF</h2><p>Koi account chal nahi raha.</p></div>"
    now = __import__("datetime").datetime.now(__import__("zoneinfo").ZoneInfo("Asia/Karachi")).strftime("%d %b %Y, %I:%M:%S %p PKT")
    return f"""<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv=refresh content=15><title>LK EA BOT Live</title><style>
body{{background:#0b1426;color:#e8eef9;font-family:system-ui,sans-serif;margin:0;padding:16px}}
h1{{color:#e8b84b;font-size:22px}} .card{{background:#13203a;border:1px solid #24365c;border-radius:14px;padding:14px;margin:12px 0}}
h2{{font-size:17px;margin:0 0 8px}} h3{{font-size:15px;color:#e8b84b}} p{{margin:6px 0}} small{{color:#8da2c6}}</style></head>
<body><h1>LK EA BOT · Live</h1><small>{now} · har 15 second me refresh</small>{body}</body></html>"""
