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

    def __init__(self, uid: str, mt_account_id: str, cfg: dict):
        self.uid = uid
        self.mt_account_id = mt_account_id
        self.cfg = cfg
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
        st = await store.get_bot_status(self.uid)
        if st.get("dayDate") == dt.datetime.now(PKT).date().isoformat():
            self._day = dt.datetime.now(PKT).date()
            self._day_start_equity = st.get("dayStartEquity")
            self._trades_today = int(st.get("tradesToday", 0))
            self._day_locked = st.get("dayLocked", "") or ""
        loop = self._owner_loop if self.is_owner else self._member_loop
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
    async def _new_day(self, equity):
        today = dt.datetime.now(PKT).date()
        if self._day != today or self._day_start_equity is None:
            self._day = today
            self._day_start_equity = equity
            self._trades_today = 0
            self._day_locked = ""
            await store.update_bot_status(self.uid, {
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
        await store.update_bot_status(self.uid, d)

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
                        await store.update_bot_status(self.uid, {"dayLocked": self._day_locked})
                if self._day_locked:
                    msg = (f"Aaj ka {settings.MEMBER_DAILY_TARGET:.0f}% profit target pura — robot kal phir trade karega"
                           if self._day_locked == "target" else
                           f"Aaj {settings.MEMBER_DAILY_LOSS:.0f}% loss limit — robot kal phir trade karega")
                    await store.update_bot_status(self.uid, {"lastMessage": msg})
                    await asyncio.sleep(30); continue

                candles = self._candles()
                if self.cfg.get("trailingStop", True) and positions and len(candles) > 15:
                    await self._trail_member(connection, terminal, symbol, candles, positions)

                if self._trades_today >= settings.MAX_TRADES_PER_DAY:
                    await store.update_bot_status(self.uid, {"lastMessage": "Aaj ki max trades poori"})
                    await asyncio.sleep(30); continue
                if positions:
                    await asyncio.sleep(5); continue
                if not self._market_open():
                    await store.update_bot_status(self.uid, {"lastMessage": "Market band hai — khulte hi robot khud trade karega"})
                    await asyncio.sleep(10); continue
                nb, title = await news.blocked()
                if nb:
                    await store.update_bot_status(self.uid, {"lastMessage": f"News pause: {title}"})
                    await asyncio.sleep(10); continue
                if len(candles) < 61:
                    await store.update_bot_status(self.uid, {
                        "lastMessage": f"Robot ON - reading market ({len(candles)}/61 candles). "
                                       "Trades start automatically when market is open."})
                    await asyncio.sleep(10); continue
                intent = evaluate(candles, mode, settings.MIN_RR)
                if intent:
                    await self._open_member(connection, terminal, symbol, intent, info["balance"], risk)
                    self._trades_today += 1
                    await store.update_bot_status(self.uid, {"tradesToday": self._trades_today})
                else:
                    await store.update_bot_status(self.uid, {"lastMessage": "Setup ka intezar…"})
            except asyncio.CancelledError:
                break
            except Exception as e:
                await store.update_bot_status(self.uid, {"connection": "error", "lastMessage": str(e)[:160]})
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
        await store.update_bot_status(self.uid, {"lastMessage": f"{intent.side.upper()} {lots} {symbol} — {intent.reason}"})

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
                    await store.update_bot_status(self.uid, {"lastMessage": f"Grid order: {str(e)[:120]}"})
        self._grid_built_at = time.time()
        await store.update_bot_status(self.uid, {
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
                await self._new_day(info["equity"])
                positions = self._mine(terminal.positions, symbol)
                orders = self._mine(terminal.orders, symbol)
                await self._status(info, positions)

                if positions:
                    self._had_positions = True
                    await self._trail_grid(connection, terminal, symbol, positions)

                if not self._market_open():
                    await store.update_bot_status(self.uid, {"lastMessage": "Market band hai — khulte hi grid khud lagega"})
                    await asyncio.sleep(10); continue

                nb, title = await news.blocked()
                if nb:
                    if orders:
                        await self._cancel_pending(connection, symbol)
                    await store.update_bot_status(self.uid, {"lastMessage": f"News pause (5 min pehle/baad): {title}"})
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
                    await store.update_bot_status(self.uid, {
                        "lastMessage": f"{len(positions)} trades khuli — SL profit ke peeche chal raha hai"})
            except asyncio.CancelledError:
                break
            except Exception as e:
                await store.update_bot_status(self.uid, {"connection": "error", "lastMessage": str(e)[:160]})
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

    async def connect_account(self, uid: str, server: str, login: str,
                              password: str, platform: str) -> str:
        api = await self._ensure_api()
        # Reuse an existing MetaApi account for this login/server if present.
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
        await account.wait_connected(timeout_in_seconds=240)
        # store only the MetaApi account id (not the password) for reuse
        await store.save_mt_account(uid, account.id)
        return account.id

    async def start_bot(self, uid: str, cfg: dict):
        api = await self._ensure_api()
        mt_id = await store.get_mt_account(uid)
        if not mt_id:
            raise RuntimeError("Broker not linked yet")
        account = await api.metatrader_account_api.get_account(mt_id)
        connection = account.get_streaming_connection()
        await connection.connect()
        await connection.wait_synchronized()
        symbol = cfg.get("symbol", "XAUUSD")
        try:
            await connection.subscribe_to_market_data(symbol)
        except Exception as e:
            raise RuntimeError(f"Symbol '{symbol}' not found on this broker ({e})")
        for _ in range(20):
            if connection.terminal_state.price(symbol):
                break
            await asyncio.sleep(0.5)

        # Minimum-deposit gate — applies to members, NOT to the owner.
        if uid != settings.OWNER_UID:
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

        if uid in self.workers:
            await self.workers[uid].stop()
        worker = AccountWorker(uid, mt_id, cfg)
        self.workers[uid] = worker
        await worker.start(connection, account)
        await store.update_bot_status(uid, {"enabled": True, "connection": "connected"})

    async def stop_bot(self, uid: str):
        if uid in self.workers:
            await self.workers[uid].stop()
        await store.update_bot_status(uid, {"enabled": False})

    async def panic(self, uid: str):
        api = await self._ensure_api()
        mt_id = await store.get_mt_account(uid)
        if mt_id:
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
        await self.stop_bot(uid)
        await store.update_bot_status(uid, {"lastMessage": "Emergency stop — all closed"})


engine = EngineManager()
