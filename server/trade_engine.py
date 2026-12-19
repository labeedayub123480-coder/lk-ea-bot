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
from typing import Dict

from metaapi_cloud_sdk import MetaApi

from config import settings
from strategy import Mode, Candle, evaluate, lot_for_risk, trailing_sl, atr
import store  # firestore + encryption helpers


class AccountWorker:
    def __init__(self, uid: str, mt_account_id: str, cfg: dict):
        self.uid = uid
        self.mt_account_id = mt_account_id
        self.cfg = cfg            # enabled, mode, riskPercent, symbol
        self.running = False
        self._task = None
        self._day = None
        self._day_start_equity = None
        self._trades_today = 0
        self._bars = []           # candles built locally from live ticks
        self._last_tick = None
        self._sampler = None

    def _tf_seconds(self):
        mode = self.cfg.get("mode", "scalping")
        return 60 if mode == "scalping" else 900

    async def _sample(self, terminal, symbol):
        """Build OHLC candles from the live price stream (no paid market-data API)."""
        tf = self._tf_seconds()
        while self.running:
            try:
                p = terminal.price(symbol)
                if p and p.get("bid"):
                    t = p.get("time")
                    ts = t.timestamp() if hasattr(t, "timestamp") else dt.datetime.utcnow().timestamp()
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

    async def start(self, connection, account=None):
        self.account = account
        self.running = True
        self._sampler = asyncio.create_task(
            self._sample(connection.terminal_state, self.cfg.get("symbol", "XAUUSD")))
        self._task = asyncio.create_task(self._loop(connection))

    async def stop(self):
        self.running = False
        if self._task:
            self._task.cancel()
        if self._sampler:
            self._sampler.cancel()

    async def _loop(self, connection):
        terminal = connection.terminal_state
        symbol = self.cfg.get("symbol", "XAUUSD")
        mode = Mode(self.cfg.get("mode", "scalping"))
        risk = min(float(self.cfg.get("riskPercent", 1.0)),
                   settings.MAX_RISK_PERCENT)

        while self.running:
            try:
                info = terminal.account_information
                if not info:
                    await asyncio.sleep(5)
                    continue

                balance = info["balance"]
                equity = info["equity"]
                today = dt.date.today()
                if self._day != today:
                    self._day = today
                    self._day_start_equity = equity
                    self._trades_today = 0

                open_positions = terminal.positions
                await store.update_bot_status(self.uid, {
                    "balance": balance,
                    "equity": equity,
                    "todayPnl": round(equity - (self._day_start_equity or equity), 2),
                    "openTrades": len(open_positions),
                    "connection": "connected",
                })

                # Daily loss lock
                loss_pct = ((self._day_start_equity or equity) - equity) / \
                    max(self._day_start_equity or 1, 1) * 100
                if loss_pct >= settings.DAILY_LOSS_LOCK_PERCENT:
                    await store.update_bot_status(
                        self.uid, {"lastMessage": "Daily loss limit reached — paused"})
                    await asyncio.sleep(60)
                    continue

                if self._trades_today >= settings.MAX_TRADES_PER_DAY:
                    await asyncio.sleep(30)
                    continue

                candles = await self._candles(connection, symbol, mode)
                if len(candles) < 61:
                    await store.update_bot_status(self.uid, {
                        "lastMessage": f"Robot ON - reading market ({len(candles)}/61 candles). "
                                       "Trades start automatically when market is open."})
                    await asyncio.sleep(10)
                    continue

                # Trailing stop: move SL behind profit on our open trade(s).
                if self.cfg.get("trailingStop", True) and open_positions:
                    await self._trail(connection, terminal, symbol, candles,
                                      open_positions)

                # Only one position per symbol at a time (no grid/averaging)
                if any(p["symbol"] == symbol for p in open_positions):
                    await asyncio.sleep(10)
                    continue

                intent = evaluate(candles, mode, settings.MIN_RR)
                if intent:
                    await self._open(connection, terminal, symbol, intent,
                                     balance, risk)
                    self._trades_today += 1

            except asyncio.CancelledError:
                break
            except Exception as e:  # keep the loop alive
                await store.update_bot_status(
                    self.uid, {"connection": "error", "lastMessage": str(e)[:160]})
            await asyncio.sleep(5 if mode == Mode.scalping else 15)

    async def _trail(self, connection, terminal, symbol, candles, positions):
        """Follow price with the stop-loss on our own open positions."""
        a = atr(candles)
        if a <= 0:
            return
        price = terminal.price(symbol)
        for p in positions:
            if p.get("symbol") != symbol or p.get("comment") != "LK_EA_BOT":
                continue
            side = "buy" if p.get("type", "").lower().endswith("buy") else "sell"
            cur_sl = p.get("stopLoss") or 0.0
            mark = price["bid"] if side == "buy" else price["ask"]
            new_sl = trailing_sl(side, mark, cur_sl, a)
            if new_sl is not None:
                try:
                    await connection.modify_position(
                        p["id"], stop_loss=new_sl,
                        take_profit=p.get("takeProfit"))
                    await store.update_bot_status(
                        self.uid,
                        {"lastMessage": f"Trailing SL -> {new_sl} ({symbol})"})
                except Exception:
                    pass

    async def _candles(self, connection, symbol, mode) -> list:
        # last candle is still forming -> use only closed ones
        return [Candle(c.time, c.open, c.high, c.low, c.close) for c in self._bars[:-1]]

    async def _open(self, connection, terminal, symbol, intent, balance, risk):
        spec = terminal.specification(symbol) or {}
        tick_value = spec.get("tickValue", 1.0)
        tick_size = spec.get("tickSize", 0.01)
        min_lot = spec.get("minVolume", 0.01)
        lot_step = spec.get("volumeStep", 0.01)
        max_lot = spec.get("maxVolume", 50.0)

        price = terminal.price(symbol)
        entry = price["ask"] if intent.side == "buy" else price["bid"]
        sl_distance = abs(entry - intent.sl)

        lots = lot_for_risk(balance, risk, sl_distance, tick_value, tick_size,
                            min_lot, lot_step, max_lot)

        opts = {"comment": "LK_EA_BOT"}
        if intent.side == "buy":
            await connection.create_market_buy_order(
                symbol, lots, intent.sl, intent.tp, opts)
        else:
            await connection.create_market_sell_order(
                symbol, lots, intent.sl, intent.tp, opts)

        await store.update_bot_status(self.uid, {
            "lastMessage": f"{intent.side.upper()} {lots} {symbol} — {intent.reason}"
        })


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
        await self.stop_bot(uid)
        await store.update_bot_status(uid, {"lastMessage": "Emergency stop — all closed"})


engine = EngineManager()
