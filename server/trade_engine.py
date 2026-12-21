"""MetaApi execution engine — runs each member's robot 24/7 server-side.

One worker loop per connected account. It:
  1. pulls recent candles,
  2. asks strategy.evaluate() for a setup,
  3. sizes the lot from the member's risk%,
  4. opens the trade WITH sl + tp,
  5. enforces the daily-loss lock and max-trades cap,
  6. writes live balance/equity/pnl back to Firestore for the app.

Requires MetaApi credentials (settings.METAAPI_TOKEN). The member's broker
password is decrypted only in memory here to create the MetaApi account,
then discarded.
"""
import asyncio
import datetime as dt
import time
from zoneinfo import ZoneInfo
from typing import Dict

from metaapi_cloud_sdk import MetaApi

from config import settings
from strategy import Mode, Candle, evaluate, lot_for_risk, trailing_sl, atr
import store  # firestore + encryption helpers
import news
import eur_strategy as fx


PKT = ZoneInfo("Asia/Karachi")
MAGIC = 777


def _is_buy(t: str) -> bool:
    return "BUY" in (t or "").upper()


class AccountWorker:
    """One robot per account.

    OWNER  -> grid system (BUY STOP / SELL STOP ladder, lots double every
              2 levels, many trades at once, SL trails profit). No daily
              limits, no max trades.
    MEMBER -> EMA strategy, 1 trade at a time, stops for the day at
              +MEMBER_DAILY_TARGET % profit or -MEMBER_DAILY_LOSS % loss,
              max MAX_TRADES_PER_DAY trades.
    BOTH   -> no new trades from 5 min before to 5 min after high-impact
              USD news.
    """

    def __init__(self, uid: str, mt_account_id: str, cfg: dict, meta: dict | None = None, on_status=None):
        self.uid = uid
        self.meta = meta or {}
        self.on_status = on_status
        self.last = {}
        self.last_ok = time.time()
        self.mt_account_id = mt_account_id
        self.cfg = {**cfg, "symbol": cfg.get("symbol") if str(cfg.get("symbol", "")).startswith(fx.SYMBOL) else fx.SYMBOL}
        self.is_owner = uid == settings.OWNER_UID
        self.running = False
        self._task = None
        self._sampler = None
        self._bars = []
        self._last_tick = None
        self._day = None
        self._day_start_equity = None
        self._trades_today = 0
        self._day_locked = ""
        self._had_positions = False
        self._grid_built_at = 0.0

    # ---------- candles from live ticks (no paid market-data API) ----------
    def _tf_seconds(self):
        return 60 if self.cfg.get("mode", "scalping") == "scalping" else 900

    async def _sample(self, terminal, symbol):
        tf = self._tf_seconds()
        while self.running:
            try:
                p = terminal.price(symbol)
                if p and p.get("bid"):
                    t = p.get("time")
                    ts = t.timestamp() if hasattr(t, "timestamp") else time.time()
                    if ts != self._last_tick:
                        self._last_tick = ts
                        px = (p["bid"] + p.get("ask", p["bid"])) / 2
                        b = int(ts // tf) * tf
                        if self._bars and self._bars[-1].time == b:
                            c = self._bars[-1]
                            c.high = max(c.high, px); c.low = min(c.low, px); c.close = px
                        elif not self._bars or b > self._bars[-1].time:
                            self._bars.append(Candle(b, px, px, px, px))
                            self._bars = self._bars[-200:]
            except Exception:
                pass
            await asyncio.sleep(1)

    def _market_open(self):
        return self._last_tick is not None and time.time() - self._last_tick < 180

    def _candles(self):
        return [Candle(c.time, c.open, c.high, c.low, c.close) for c in self._bars[:-1]]

    # ---------------------------- lifecycle ----------------------------
    async def start(self, connection, account=None):
        self.account = account
        self.connection = connection
        self.running = True
        symbol = self.cfg.get("symbol", "XAUUSD")
        self._sampler = asyncio.create_task(self._sample(connection.terminal_state, symbol))
        st = (await store.get_account_status(self.uid, self.mt_account_id)) if self.is_owner \
            else (await store.get_bot_status(self.uid))
        if self.is_owner:
            await self._upd({"login": self.meta.get("login", ""), "server": self.meta.get("server", ""),
                             "connection": "connected"})
        if st.get("dayDate") == dt.datetime.now(PKT).date().isoformat():
            self._day = dt.datetime.now(PKT).date()
            self._day_start_equity = st.get("dayStartEquity")
            self._trades_today = int(st.get("tradesToday", 0))
            self._day_locked = st.get("dayLocked", "") or ""
        loop = self._sar_loop if settings.FX_STRATS.strip() == "SAR" else self._fx_loop
        self._task = asyncio.create_task(loop(connection))

    async def stop(self):
        self.running = False
        for t in (self._task, self._sampler):
            if t:
                t.cancel()
        if self.is_owner:
            try:
                await self._cancel_pending(self.connection, self.cfg.get("symbol", "XAUUSD"))
            except Exception:
                pass

    # ---------------------------- helpers ----------------------------
    async def _upd(self, d: dict):
        """Owner: per-account doc (+ summary). Member: the single bot doc."""
        if self.is_owner:
            self.last.update({k: v for k, v in d.items() if k != "updatedAt"})
            await store.update_account_status(self.uid, self.mt_account_id, dict(d))
            if self.on_status:
                await self.on_status(self.uid)
        else:
            await store.update_bot_status(self.uid, d)
    async def _new_day(self, equity):
        today = dt.datetime.now(PKT).date()
        if self._day != today or self._day_start_equity is None:
            self._day = today
            self._day_start_equity = equity
            self._trades_today = 0
            self._day_locked = ""
            await self._upd({
                "dayDate": today.isoformat(), "dayStartEquity": equity,
                "tradesToday": 0, "dayLocked": ""})

    def _mine(self, items, symbol):
        return [x for x in items if x.get("symbol") == symbol and
                (x.get("magic") == MAGIC or str(x.get("comment", "")).startswith("LK"))]

    async def _close_all(self, connection, symbol):
        for p in self._mine(connection.terminal_state.positions, symbol):
            try:
                await connection.close_position(p["id"])
            except Exception:
                pass

    async def _cancel_pending(self, connection, symbol):
        for o in self._mine(connection.terminal_state.orders, symbol):
            try:
                await connection.cancel_order(o["id"])
            except Exception:
                pass

    async def _status(self, info, positions, extra=None):
        eq = info["equity"]
        d = {"balance": info["balance"], "equity": eq,
             "todayPnl": round(eq - (self._day_start_equity or eq), 2),
             "openTrades": len(positions), "connection": "connected"}
        if extra:
            d.update(extra)
        await self._upd(d)

    # ============================ MEMBER ============================
    async def _member_loop(self, connection):
        terminal = connection.terminal_state
        symbol = self.cfg.get("symbol", "XAUUSD")
        mode = Mode(self.cfg.get("mode", "scalping")) if self.cfg.get("mode") in ("scalping", "sniper") else Mode.scalping
        risk = min(float(self.cfg.get("riskPercent", 1.0)), settings.MAX_RISK_PERCENT)
        while self.running:
            try:
                info = terminal.account_information
                if not info:
                    await asyncio.sleep(5); continue
                self.last_ok = time.time()
                equity = info["equity"]
                await self._new_day(equity)
                positions = self._mine(terminal.positions, symbol)
                await self._status(info, positions)

                start = self._day_start_equity or equity
                pnl_pct = (equity - start) / max(start, 1) * 100
                if not self._day_locked:
                    if pnl_pct >= settings.MEMBER_DAILY_TARGET:
                        self._day_locked = "target"
                    elif pnl_pct <= -settings.MEMBER_DAILY_LOSS:
                        self._day_locked = "loss"
                    if self._day_locked:
                        await self._close_all(connection, symbol)
                        await self._upd({"dayLocked": self._day_locked})
                if self._day_locked:
                    msg = (f"Aaj ka {settings.MEMBER_DAILY_TARGET:.0f}% profit target pura — robot kal phir trade karega"
                           if self._day_locked == "target" else
                           f"Aaj {settings.MEMBER_DAILY_LOSS:.0f}% loss limit — robot kal phir trade karega")
                    await self._upd({"lastMessage": msg})
                    await asyncio.sleep(30); continue

                candles = self._candles()
                if self.cfg.get("trailingStop", True) and positions and len(candles) > 15:
                    await self._trail_member(connection, terminal, symbol, candles, positions)

                if self._trades_today >= settings.MAX_TRADES_PER_DAY:
                    await self._upd({"lastMessage": "Aaj ki max trades poori"})
                    await asyncio.sleep(30); continue
                if positions:
                    await asyncio.sleep(5); continue
                if not self._market_open():
                    await self._upd({"lastMessage": "Market band hai — khulte hi robot khud trade karega"})
                    await asyncio.sleep(10); continue
                nb, title = await news.blocked()
                if nb:
                    await self._upd({"lastMessage": f"News pause: {title}"})
                    await asyncio.sleep(10); continue
                if len(candles) < 61:
                    await self._upd({
                        "lastMessage": f"Robot ON - reading market ({len(candles)}/61 candles). "
                                       "Trades start automatically when market is open."})
                    await asyncio.sleep(10); continue
                intent = evaluate(candles, mode, settings.MIN_RR)
                if intent:
                    await self._open_member(connection, terminal, symbol, intent, info["balance"], risk)
                    self._trades_today += 1
                    await self._upd({"tradesToday": self._trades_today})
                else:
                    await self._upd({"lastMessage": "Setup ka intezar…"})
            except asyncio.CancelledError:
                break
            except Exception as e:
                await self._upd({"connection": "error", "lastMessage": str(e)[:160]})
            await asyncio.sleep(5 if mode == Mode.scalping else 15)

    async def _trail_member(self, connection, terminal, symbol, candles, positions):
        a = atr(candles)
        price = terminal.price(symbol)
        if a <= 0 or not price:
            return
        for p in positions:
            side = "buy" if _is_buy(p.get("type")) else "sell"
            mark = price["bid"] if side == "buy" else price["ask"]
            new_sl = trailing_sl(side, mark, p.get("stopLoss") or 0.0, a)
            if new_sl is not None:
                try:
                    await connection.modify_position(p["id"], stop_loss=new_sl, take_profit=p.get("takeProfit"))
                except Exception:
                    pass

    async def _open_member(self, connection, terminal, symbol, intent, balance, risk):
        spec = terminal.specification(symbol) or {}
        price = terminal.price(symbol)
        entry = price["ask"] if intent.side == "buy" else price["bid"]
        lots = lot_for_risk(balance, risk, abs(entry - intent.sl), spec.get("tickValue", 1.0),
                            spec.get("tickSize", 0.01), spec.get("minVolume", 0.01),
                            spec.get("volumeStep", 0.01), spec.get("maxVolume", 50.0))
        opts = {"comment": "LK_EA_BOT"}
        fn = connection.create_market_buy_order if intent.side == "buy" else connection.create_market_sell_order
        await fn(symbol, lots, intent.sl, intent.tp, opts)
        await self._upd({"lastMessage": f"{intent.side.upper()} {lots} {symbol} — {intent.reason}"})

    # ============================ EURUSD (owner + members) ============================
    async def _closed_candles(self, tf: str, secs: int, limit: int = 400):
        now = dt.datetime.now(dt.timezone.utc)
        cs = await self.account.get_historical_candles(self.cfg["symbol"], tf, None, limit)
        out = []
        for c in sorted(cs, key=lambda x: x["time"]):
            t = c["time"] if isinstance(c["time"], dt.datetime) else dt.datetime.fromisoformat(str(c["time"]).replace("Z", "+00:00"))
            if t.tzinfo is None:
                t = t.replace(tzinfo=dt.timezone.utc)
            if t + dt.timedelta(seconds=secs) <= now:
                out.append({"time": t, "high": c["high"], "low": c["low"], "close": c["close"]})
        return out

    def _fx_lot(self, balance, spec):
        step = spec.get("volumeStep", 0.01) or 0.01
        lots = int(balance // settings.FX_BALANCE_PER_001) * 0.01
        lots = max(spec.get("minVolume", 0.01), round(lots / step) * step)
        return round(min(lots, spec.get("maxVolume", 50.0)), 2)

    async def _fx_loop(self, connection):
        """Back-tested EURUSD strategies (see eur_strategy.py). Trades only on a
        freshly closed D1/H4 candle (<= 30 min old), one position per strategy."""
        terminal = connection.terminal_state
        symbol = self.cfg["symbol"]
        done = {"D1": None, "H4": None, "M5": None, "M5B": None}
        next_fetch = 0.0
        while self.running:
            try:
                info = terminal.account_information
                if not info:
                    await asyncio.sleep(5); continue
                self.last_ok = time.time()
                equity = info["equity"]
                await self._new_day(equity)
                positions = self._mine(terminal.positions, symbol)
                await self._status(info, positions)

                if not self.is_owner:
                    start = self._day_start_equity or equity
                    pnl_pct = (equity - start) / max(start, 1) * 100
                    if not self._day_locked:
                        if pnl_pct >= settings.MEMBER_DAILY_TARGET:
                            self._day_locked = "target"
                        elif pnl_pct <= -settings.MEMBER_DAILY_LOSS:
                            self._day_locked = "loss"
                        if self._day_locked:
                            await self._close_all(connection, symbol)
                            await self._upd({"dayLocked": self._day_locked})
                    if self._day_locked:
                        msg = (f"Aaj ka {settings.MEMBER_DAILY_TARGET:.0f}% profit target pura — robot kal phir trade karega"
                               if self._day_locked == "target" else
                               f"Aaj {settings.MEMBER_DAILY_LOSS:.0f}% loss limit — robot kal phir trade karega")
                        await self._upd({"lastMessage": msg})
                        await asyncio.sleep(30); continue
                    if self._trades_today >= settings.MAX_TRADES_PER_DAY:
                        await self._upd({"lastMessage": "Aaj ki max trades poori"})
                        await asyncio.sleep(30); continue

                await self._trail_m5(connection, terminal, symbol, positions)
                await self._manage_m5b(connection, terminal, symbol, positions)
                if time.time() < next_fetch:
                    await asyncio.sleep(10); continue
                next_fetch = time.time() + 30

                if info["balance"] < settings.FX_MIN_BALANCE:
                    await self._upd({"lastMessage": f"Balance ${info['balance']:.2f} — EURUSD robot ke liye kam se kam ${settings.FX_MIN_BALANCE:.0f} chahiye"})
                    continue
                if not self._market_open():
                    await self._upd({"lastMessage": "Market band hai — khulte hi robot khud trade karega"})
                    continue
                nb, title = await news.blocked()
                if nb:
                    await self._upd({"lastMessage": f"News pause (5 min pehle/baad): {title}"})
                    continue

                strats = [x.strip() for x in settings.FX_STRATS.split(",") if x.strip()]
                d1 = await self._closed_candles("1d", 86400) if ("D1" in strats or "H4" in strats) else []
                h4 = await self._closed_candles("4h", 14400) if "H4" in strats else []
                m5 = await self._closed_candles("5m", 300, 300) if ("M5" in strats or "M5B" in strats) else []
                now = dt.datetime.now(dt.timezone.utc)
                sigs = []
                plan = []
                if "D1" in strats: plan.append(("D1", 86400, d1, fx.signal_d1(d1) if d1 else None))
                if "H4" in strats: plan.append(("H4", 14400, h4, fx.signal_h4(h4, d1) if h4 and d1 else None))
                if "M5" in strats: plan.append(("M5", 300, m5, fx.signal_m5(m5) if m5 else None))
                if "M5B" in strats: plan.append(("M5B", 300, m5, fx.signal_m5b(m5) if m5 else None))
                for strat, secs, bars, sig in plan:
                    if not bars:
                        continue
                    closed_at = bars[-1]["time"] + dt.timedelta(seconds=secs)
                    fresh = (now - closed_at) <= dt.timedelta(minutes=30 if secs > 300 else 3)
                    # M5B = continuous: a new trade on every signal candle, even with trades open
                    open_here = strat != "M5B" and any(str(p.get("comment", "")).split("_")[1:2] == [strat] for p in positions)
                    if sig and fresh and not open_here and done[strat] != sig.bar_time:
                        sigs.append(sig)
                    if sig:
                        done[strat] = done[strat] if not fresh else sig.bar_time
                for sig in sigs:
                    await self._open_fx(connection, terminal, symbol, sig, info["balance"])
                    done[sig.strat] = sig.bar_time
                    self._trades_today += 1
                    await self._upd({"tradesToday": self._trades_today})
                if not sigs:
                    n = len(positions)
                    await self._upd({"lastMessage": (f"{n} trade khuli — TP/SL lage hue hain" if n else
                                                     f"EURUSD — setup ka intezar ({settings.FX_STRATS})")})
            except asyncio.CancelledError:
                break
            except Exception as e:
                await self._upd({"connection": "error", "lastMessage": str(e)[:160]})
                await asyncio.sleep(20)

    async def _trail_m5(self, connection, terminal, symbol, positions):
        """M5 scalps: at +0.5 ATR move SL to entry, then trail 1 ATR behind price."""
        a = getattr(self, "_m5_atr", None)
        price = terminal.price(symbol)
        if not price:
            return
        for p in positions:
            if str(p.get("comment", "")).split("_")[1:2] != ["M5"]:
                continue
            atr_ = a or abs((p.get("takeProfit") or p["openPrice"]) - p["openPrice"]) / 2
            if not atr_:
                continue
            buy = _is_buy(p.get("type")); e = p["openPrice"]; cur = p.get("stopLoss") or 0.0
            mark = price["bid"] if buy else price["ask"]
            fav = (mark - e) if buy else (e - mark)
            if fav < fx.M5_BE_ATR * atr_:
                continue
            new = max(e + 0.00002, mark - fx.M5_TRAIL_ATR * atr_) if buy else min(e - 0.00002, mark + fx.M5_TRAIL_ATR * atr_)
            new = round(new, 5)
            if (buy and new > cur + 0.00001) or ((not buy) and (cur == 0 or new < cur - 0.00001)):
                try:
                    await connection.modify_position(p["id"], stop_loss=new, take_profit=p.get("takeProfit"))
                except Exception:
                    pass

    async def _manage_m5b(self, connection, terminal, symbol, positions):
        """M5B: breakeven at +5 ATR, then trail 5 ATR behind price; close after 8 hours."""
        price = terminal.price(symbol)
        if not price:
            return
        now = dt.datetime.now(dt.timezone.utc)
        for p in positions:
            parts = str(p.get("comment", "")).split("_")
            if parts[1:2] != ["M5B"]:
                continue
            try:
                atr_ = int(parts[2]) / 1e6
            except Exception:
                atr_ = 0.0
            opened = p.get("time")
            if isinstance(opened, dt.datetime):
                if opened.tzinfo is None:
                    opened = opened.replace(tzinfo=dt.timezone.utc)
                if now - opened > dt.timedelta(hours=fx.M5B_MAX_HOURS):
                    try:
                        await connection.close_position(p["id"])
                        await self._upd({"lastMessage": "M5B trade 8 ghante baad band ki"})
                    except Exception:
                        pass
                    continue
            if not atr_:
                continue
            buy = _is_buy(p.get("type")); e = p["openPrice"]; cur = p.get("stopLoss") or 0.0
            mark = price["bid"] if buy else price["ask"]
            fav = (mark - e) if buy else (e - mark)
            if fav < fx.M5B_BE_ATR * atr_:
                continue
            new = max(e + 0.00006, mark - fx.M5B_TRAIL_ATR * atr_) if buy else min(e - 0.00006, mark + fx.M5B_TRAIL_ATR * atr_)
            new = round(new, 5)
            if (buy and new > cur + 0.00001) or ((not buy) and (cur == 0 or new < cur - 0.00001)):
                try:
                    await connection.modify_position(p["id"], stop_loss=new, take_profit=p.get("takeProfit"))
                except Exception:
                    pass

    async def _open_fx(self, connection, terminal, symbol, sig, balance):
        spec = terminal.specification(symbol) or {}
        price = terminal.price(symbol)
        entry = price["ask"] if sig.side == "buy" else price["bid"]
        d = 1 if sig.side == "buy" else -1
        digits = 5
        sl = round(entry - d * sig.sl_dist, digits)
        tp = round(entry + d * sig.tp_dist, digits) if sig.tp_dist > 0 else None
        lots = self._fx_lot(balance, spec)
        fn = connection.create_market_buy_order if sig.side == "buy" else connection.create_market_sell_order
        comment = f"LK_{sig.strat}"
        if sig.strat == "M5B":   # keep ATR (in 0.01 pip) in the comment for trailing after restarts
            comment += f"_{int(round(sig.sl_dist / fx.M5B_SL_ATR * 1e6))}"
        await fn(symbol, lots, sl, tp, {"comment": comment})
        if sig.strat == "M5":
            self._m5_atr = sig.sl_dist / 8
        await self._upd({"lastMessage": f"{sig.side.upper()} {lots} {symbol} ({sig.strat}) — TP {tp or 'khula'} / SL {sl}"})

    # ============================ SAR (owner's video system) ============================
    async def _sar_loop(self, connection):
        """M1 system from the owner's video:
        - follow the current M1 candle: price below its open -> SELL, above -> BUY
        - SL trails right behind price (distance D)
        - an opposite STOP order sits at the SL level, so when price turns the
          trade closes and the opposite trade opens
        - when the minute ends, everything is closed and it starts again."""
        terminal = connection.terminal_state
        symbol = self.cfg["symbol"]
        minute = None
        last_mod = 0.0
        while self.running:
            try:
                info = terminal.account_information
                price = terminal.price(symbol)
                if not info or not price:
                    await asyncio.sleep(2); continue
                self.last_ok = time.time()
                await self._new_day(info["equity"])
                positions = self._mine(terminal.positions, symbol)
                orders = self._mine(terminal.orders, symbol)
                await self._status(info, positions)
                if not self._market_open():
                    await self._upd({"lastMessage": "Market band hai — khulte hi robot khud trade karega"})
                    await asyncio.sleep(10); continue
                nb, title = await news.blocked()
                if nb:
                    if positions or orders:
                        await self._close_all(connection, symbol); await self._cancel_pending(connection, symbol)
                    await self._upd({"lastMessage": f"News pause (5 min pehle/baad): {title}"})
                    await asyncio.sleep(5); continue

                now_min = int(time.time() // 60) * 60
                if minute != now_min:                       # new M1 candle: close all, start again
                    if positions or orders:
                        await self._close_all(connection, symbol)
                        await self._cancel_pending(connection, symbol)
                    minute = now_min
                    await asyncio.sleep(1); continue
                bar = self._bars[-1] if self._bars and self._bars[-1].time == now_min else None
                if bar is None:
                    await asyncio.sleep(1); continue
                bid, ask = price["bid"], price["ask"]
                D = round(bid * settings.SAR_DIST, 5)
                spec = terminal.specification(symbol) or {}
                lots = self._fx_lot(info["balance"], spec)

                if not positions:
                    if orders and time.time() - last_mod < 5:
                        await asyncio.sleep(1); continue
                    if orders:
                        await self._cancel_pending(connection, symbol)
                    mid = (bid + ask) / 2
                    if mid < bar.open:
                        await connection.create_market_sell_order(symbol, lots, round(ask + D, 5), None, {"comment": "LK_SAR"})
                        await self._upd({"lastMessage": f"SELL {lots} {symbol} (M1 candle neeche)"})
                    elif mid > bar.open:
                        await connection.create_market_buy_order(symbol, lots, round(bid - D, 5), None, {"comment": "LK_SAR"})
                        await self._upd({"lastMessage": f"BUY {lots} {symbol} (M1 candle upar)"})
                    self._trades_today += 1
                    last_mod = time.time()
                    await asyncio.sleep(1); continue

                p = positions[0]
                buy = _is_buy(p.get("type"))
                cur = p.get("stopLoss") or 0.0
                new_sl = round(bid - D, 5) if buy else round(ask + D, 5)
                better = (new_sl > cur + 0.00001) if buy else (cur == 0 or new_sl < cur - 0.00001)
                if better and time.time() - last_mod >= 1.5:
                    try:
                        await connection.modify_position(p["id"], stop_loss=new_sl, take_profit=p.get("takeProfit"))
                        cur = new_sl
                    except Exception:
                        pass
                    last_mod = time.time()
                # opposite STOP order at the SL level
                opp_sl = round(cur - D, 5) if buy else round(cur + D, 5)
                if not orders:
                    try:
                        if buy:
                            await connection.create_stop_sell_order(symbol, lots, cur, round(cur + D, 5), None, {"comment": "LK_SAR"})
                        else:
                            await connection.create_stop_buy_order(symbol, lots, cur, round(cur - D, 5), None, {"comment": "LK_SAR"})
                    except Exception:
                        pass
                else:
                    o = orders[0]
                    if abs((o.get("openPrice") or 0) - cur) > 0.00001:
                        try:
                            await connection.modify_order(o["id"], cur, round(cur + D, 5) if buy else round(cur - D, 5), None)
                        except Exception:
                            pass
                await self._upd({"lastMessage": f"{'BUY' if buy else 'SELL'} khuli — SL {cur} peeche chal raha hai, ulta STOP order wahin laga hai"})
            except asyncio.CancelledError:
                break
            except Exception as e:
                await self._upd({"connection": "error", "lastMessage": str(e)[:160]})
                await asyncio.sleep(3)
            await asyncio.sleep(1)

    # ============================ OWNER (grid) ============================
    def _grid_lot(self, i, spec):
        lot = 0.01 * (2 ** (i // 2))
        lot = min(lot, settings.GRID_MAX_LOT, spec.get("maxVolume", 50.0))
        step = spec.get("volumeStep", 0.01) or 0.01
        return max(spec.get("minVolume", 0.01), round(round(lot / step) * step, 2))

    async def _build_grid(self, connection, terminal, symbol):
        price = terminal.price(symbol)
        spec = terminal.specification(symbol) or {}
        digits = spec.get("digits", 2)
        s, sl = settings.GRID_STEP, settings.GRID_STEP * settings.GRID_SL_STEPS
        ask, bid = price["ask"], price["bid"]
        placed = 0
        for i in range(settings.GRID_LEVELS):
            lot = self._grid_lot(i, spec)
            bp = round(ask + s * (i + 1), digits)
            sp = round(bid - s * (i + 1), digits)
            for fn, op, stop in ((connection.create_stop_buy_order, bp, round(bp - sl, digits)),
                                 (connection.create_stop_sell_order, sp, round(sp + sl, digits))):
                try:
                    await fn(symbol, lot, op, stop, None, {"comment": f"LK_GRID_{i+1}"})
                    placed += 1
                except Exception as e:
                    await self._upd({"lastMessage": f"Grid order: {str(e)[:120]}"})
        self._grid_built_at = time.time()
        await self._upd({
            "lastMessage": f"Grid lag gaya: {placed} orders (BUY STOP upar, SELL STOP neeche), step {s}"})

    async def _trail_grid(self, connection, terminal, symbol, positions):
        price = terminal.price(symbol)
        if not price:
            return
        trail = settings.GRID_STEP * settings.GRID_TRAIL_STEPS
        digits = (terminal.specification(symbol) or {}).get("digits", 2)
        for side in ("buy", "sell"):
            ps = [p for p in positions if _is_buy(p.get("type")) == (side == "buy")]
            if not ps:
                continue
            if side == "buy":
                target = round(price["bid"] - trail, digits)
                best_entry = min(p["openPrice"] for p in ps)
                if target <= best_entry:      # not yet in profit enough
                    continue
                for p in ps:
                    if (p.get("stopLoss") or 0) < target - 0.05:
                        try:
                            await connection.modify_position(p["id"], stop_loss=target, take_profit=p.get("takeProfit"))
                        except Exception:
                            pass
            else:
                target = round(price["ask"] + trail, digits)
                best_entry = max(p["openPrice"] for p in ps)
                if target >= best_entry:
                    continue
                for p in ps:
                    cur = p.get("stopLoss") or 0
                    if cur == 0 or cur > target + 0.05:
                        try:
                            await connection.modify_position(p["id"], stop_loss=target, take_profit=p.get("takeProfit"))
                        except Exception:
                            pass

    async def _owner_loop(self, connection):
        terminal = connection.terminal_state
        symbol = self.cfg.get("symbol", "XAUUSD")
        while self.running:
            try:
                info = terminal.account_information
                price = terminal.price(symbol)
                if not info or not price:
                    await asyncio.sleep(5); continue
                self.last_ok = time.time()
                await self._new_day(info["equity"])
                positions = self._mine(terminal.positions, symbol)
                orders = self._mine(terminal.orders, symbol)
                await self._status(info, positions)

                if positions:
                    self._had_positions = True
                    await self._trail_grid(connection, terminal, symbol, positions)

                if not self._market_open():
                    await self._upd({"lastMessage": "Market band hai — khulte hi grid khud lagega"})
                    await asyncio.sleep(10); continue

                nb, title = await news.blocked()
                if nb:
                    if orders:
                        await self._cancel_pending(connection, symbol)
                    await self._upd({"lastMessage": f"News pause (5 min pehle/baad): {title}"})
                    await asyncio.sleep(5); continue

                if not positions:
                    stale = orders and (time.time() - self._grid_built_at > settings.GRID_REFRESH_MIN * 60)
                    if self._had_positions or stale:
                        # basket closed (SL/trailing) or ladder too old -> rebuild around new price
                        await self._cancel_pending(connection, symbol)
                        self._had_positions = False
                        await asyncio.sleep(2)
                        orders = []
                    if not orders:
                        await self._build_grid(connection, terminal, symbol)
                else:
                    await self._upd({
                        "lastMessage": f"{len(positions)} trades khuli — SL profit ke peeche chal raha hai"})
            except asyncio.CancelledError:
                break
            except Exception as e:
                await self._upd({"connection": "error", "lastMessage": str(e)[:160]})
            await asyncio.sleep(3)


class EngineManager:
    """Keeps all account workers alive and reconnects on restart."""

    def __init__(self):
        self.api: MetaApi | None = None
        self.workers: Dict[str, AccountWorker] = {}

    async def _ensure_api(self):
        if self.api is None:
            self.api = MetaApi(settings.METAAPI_TOKEN)
        return self.api

    def _is_owner(self, uid):
        return uid == settings.OWNER_UID

    async def connect_account(self, uid: str, server: str, login: str,
                              password: str, platform: str) -> str:
        """Owner: ADDS another account (no limit). Member: 1 account per
        membership — linking a new one replaces the old one."""
        api = await self._ensure_api()
        account = None
        for a in await api.metatrader_account_api.get_accounts_with_infinite_scroll_pagination():
            if str(a.login) == str(login) and a.server == server:
                account = a
                break
        if account is not None:
            await account.update({"name": f"lk-{uid}", "password": password,
                                  "server": server, "magic": 777})
            if account.state == "DEPLOYED":
                await account.undeploy()
                await account.wait_undeployed()
        else:
            account = await api.metatrader_account_api.create_account({
                "name": f"lk-{uid}",
                "type": "cloud-g1",
                "login": login,
                "password": password,      # used once, not persisted here
                "server": server,
                "platform": platform,
                "magic": 777,
                "reliability": "regular",
            })
        await account.deploy()
        # Do not keep the app waiting: finish linking in the background.
        asyncio.create_task(self._finish_link(uid, account, login, server))
        return account.id

    async def watchdog(self):
        """If a worker gets no data from MetaApi for 10 min, reconnect it."""
        while True:
            await asyncio.sleep(60)
            for key, w in list(self.workers.items()):
                if time.time() - w.last_ok < 600:
                    continue
                uid, mt_id = key.split(":", 1)
                w.last_ok = time.time()          # back-off: next try in 10 min
                try:
                    if w.is_owner:
                        await store.update_account_status(uid, mt_id, {"lastMessage": "Broker se dobara jud raha hai…"})
                    try:
                        await w.connection.close()
                    except Exception:
                        pass
                    await asyncio.wait_for(self._start_one(uid, mt_id, w.cfg, w.meta), 300)
                    print(f"watchdog: reconnected {key}", flush=True)
                except Exception as e:
                    print(f"watchdog: reconnect failed {key}: {e}", flush=True)

    async def _finish_link(self, uid, account, login, server):
        """Runs after /bridge/connect returned: save the account, wait for the
        broker login, then (owner) start it if the robot is running."""
        try:
            if self._is_owner(uid):
                await store.add_account(uid, account.id, login, server)
            else:
                old = await store.get_mt_account(uid)
                if old and old != account.id:
                    await self._stop_keys([k for k in self.workers if k.startswith(uid + ":")])
                    try:
                        o = await self.api.metatrader_account_api.get_account(old)
                        await o.undeploy()
                    except Exception:
                        pass
                await store.save_mt_account(uid, account.id)
        except Exception as e:
            print(f"link save failed {uid}: {e}", flush=True)
        upd = (lambda d: store.update_account_status(uid, account.id, d)) if self._is_owner(uid) \
            else (lambda d: store.update_bot_status(uid, d))
        await upd({"login": str(login), "server": server, "connection": "connecting",
                   "lastMessage": "Broker se jud raha hai…"})
        try:
            await account.wait_connected(timeout_in_seconds=600)
        except Exception:
            await upd({"connection": "error",
                       "lastMessage": "Broker login fail — login, trading password aur server check karein"})
            return
        await upd({"connection": "connected", "lastMessage": "Linked — Robot ON karte hi chalega"})
        if self._is_owner(uid) and any(k.startswith(uid + ":") for k in self.workers):
            cfg = next(w.cfg for k, w in self.workers.items() if k.startswith(uid + ":"))
            try:
                await self._start_one(uid, account.id, cfg, {"login": str(login), "server": server})
            except Exception as e:
                await upd({"connection": "error", "lastMessage": str(e)[:160]})

    async def _stop_keys(self, keys):
        for k in keys:
            w = self.workers.pop(k, None)
            if w:
                await w.stop()

    async def _summary(self, uid: str):
        """Owner: add up all accounts into the main bot doc for the Home screen."""
        ws = [w for k, w in self.workers.items() if k.startswith(uid + ":")]
        if not ws:
            return
        tot = lambda f: round(sum(float(w.last.get(f) or 0) for w in ws), 2)
        conn = "connected" if all(w.last.get("connection", "connected") == "connected" for w in ws) else "error"
        await store.update_bot_status(uid, {
            "balance": tot("balance"), "equity": tot("equity"), "todayPnl": tot("todayPnl"),
            "openTrades": int(tot("openTrades")), "connection": conn, "accounts": len(ws),
            "lastMessage": f"{len(ws)} account(s) chal rahe hain"})

    async def _start_one(self, uid: str, mt_id: str, cfg: dict, meta: dict):
        api = await self._ensure_api()
        account = await api.metatrader_account_api.get_account(mt_id)
        if account.state != "DEPLOYED":
            await account.deploy()
            await account.wait_connected(timeout_in_seconds=240)
        connection = account.get_streaming_connection()
        await connection.connect()
        await connection.wait_synchronized()
        # broker symbol name: EURUSD, EURUSDm, EURUSD.raw ...
        names = [x.get("symbol", "") for x in (connection.terminal_state.specifications or [])]
        cands = sorted([n for n in names if n.upper().startswith(fx.SYMBOL)], key=len)
        symbol = fx.SYMBOL if fx.SYMBOL in names or not cands else cands[0]
        cfg = {**cfg, "symbol": symbol}
        try:
            await connection.subscribe_to_market_data(symbol)
        except Exception as e:
            raise RuntimeError(f"Symbol '{symbol}' not found on this broker ({e})")
        for _ in range(20):
            if connection.terminal_state.price(symbol):
                break
            await asyncio.sleep(0.5)

        # Minimum-deposit gate — applies to members, NOT to the owner.
        if not self._is_owner(uid):
            info = connection.terminal_state.account_information or {}
            balance = info.get("balance", 0)
            if balance < settings.MIN_DEPOSIT:
                await store.update_bot_status(uid, {
                    "enabled": False,
                    "lastMessage":
                        f"Minimum deposit is ${settings.MIN_DEPOSIT:.0f}. "
                        f"Your balance is ${balance:.2f}.",
                })
                raise RuntimeError(
                    f"Minimum deposit is ${settings.MIN_DEPOSIT:.0f}. "
                    f"Please fund your account to at least that amount.")

        key = f"{uid}:{mt_id}"
        await self._stop_keys([key])
        worker = AccountWorker(uid, mt_id, cfg, meta, on_status=self._summary)
        self.workers[key] = worker
        await worker.start(connection, account)

    async def start_bot(self, uid: str, cfg: dict):
        if self._is_owner(uid):
            accs = await store.list_accounts(uid)
            # MetaApi is the source of truth: keep only accounts that exist there,
            # and add any account linked under this uid that Firestore missed.
            try:
                api = await self._ensure_api()
                live = {a.id: a for a in await api.metatrader_account_api.get_accounts_with_infinite_scroll_pagination()}
                accs = {k: v for k, v in accs.items() if k in live}
                for a in live.values():
                    if a.name == f"lk-{uid}" and a.id not in accs:
                        accs[a.id] = {"login": str(a.login), "server": a.server}
            except Exception as e:
                print(f"account list from MetaApi failed: {e}", flush=True)
        else:
            mt = await store.get_mt_account(uid)
            accs = {mt: {}} if mt else {}
        if not accs:
            raise RuntimeError("Broker not linked yet")
        errors = []
        for mt_id, meta in accs.items():
            try:
                await self._start_one(uid, mt_id, cfg, meta)
            except Exception as e:
                errors.append(str(e))
                if self._is_owner(uid):
                    await store.update_account_status(uid, mt_id, {"connection": "error", "lastMessage": str(e)[:160]})
        if len(errors) == len(accs):
            raise RuntimeError(errors[0])
        await store.update_bot_status(uid, {"enabled": True, "connection": "connected"})

    async def stop_bot(self, uid: str):
        await self._stop_keys([k for k in self.workers if k.startswith(uid + ":")])
        await store.update_bot_status(uid, {"enabled": False})

    async def remove_account(self, uid: str, mt_id: str):
        await self._stop_keys([f"{uid}:{mt_id}"])
        api = await self._ensure_api()
        try:
            a = await api.metatrader_account_api.get_account(mt_id)
            await a.undeploy()
        except Exception:
            pass
        try:
            await a.remove()
        except Exception:
            pass
        try:
            await store.remove_account(uid, mt_id)
        except Exception as e:
            print(f"remove save failed {uid}: {e}", flush=True)
        await self._summary(uid)

    async def panic(self, uid: str):
        api = await self._ensure_api()
        if self._is_owner(uid):
            ids = list((await store.list_accounts(uid)).keys())
        else:
            mt = await store.get_mt_account(uid)
            ids = [mt] if mt else []
        for mt_id in ids:
            try:
                account = await api.metatrader_account_api.get_account(mt_id)
                connection = account.get_rpc_connection()
                await connection.connect()
                await connection.wait_synchronized()
                for p in await connection.get_positions():
                    await connection.close_position(p["id"])
                for o in await connection.get_orders():
                    try:
                        await connection.cancel_order(o["id"])
                    except Exception:
                        pass
            except Exception:
                pass
        await self.stop_bot(uid)
        await store.update_bot_status(uid, {"lastMessage": "Emergency stop — all closed"})


engine = EngineManager()
