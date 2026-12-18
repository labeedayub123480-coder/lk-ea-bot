"""Trading strategy + risk engine for LK EA BOT.

This is YOUR OWN strategy logic (not a copy of any licensed EA). It is
intentionally conservative and transparent:

  * Risk-based position sizing — lot is computed so that if the stop-loss
    is hit, the loss equals (risk% x balance). No martingale, no grid,
    no averaging down.
  * Every trade has a stop-loss AND a take-profit, with a minimum
    reward:risk ratio.
  * Two modes:
      - scalping: trades the pullback on a fast EMA cross (M1/M5),
        tighter SL/TP, more frequent.
      - sniper:   only takes trades when the fast trend, slow trend and
        momentum all agree (M15/H1), fewer but higher-conviction.
  * Daily loss lock: once the day's loss reaches the cap, trading stops
    until the next day.

Signals are computed from candle data; execution is done by trade_engine.py
through MetaApi. Tune the numbers to match the behaviour you want.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Optional, List


class Mode(str, Enum):
    scalping = "scalping"
    sniper = "sniper"


@dataclass
class Candle:
    time: float
    open: float
    high: float
    low: float
    close: float


@dataclass
class TradeIntent:
    side: str          # 'buy' | 'sell'
    sl: float
    tp: float
    reason: str


def ema(values: List[float], period: int) -> List[float]:
    if not values:
        return []
    k = 2 / (period + 1)
    out = [values[0]]
    for v in values[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def atr(candles: List[Candle], period: int = 14) -> float:
    if len(candles) < period + 1:
        return 0.0
    trs = []
    for i in range(1, len(candles)):
        h, l, pc = candles[i].high, candles[i].low, candles[i - 1].close
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    recent = trs[-period:]
    return sum(recent) / len(recent) if recent else 0.0


def evaluate(candles: List[Candle], mode: Mode, min_rr: float) -> Optional[TradeIntent]:
    """Return a TradeIntent if a valid setup exists, else None."""
    if len(candles) < 60:
        return None

    closes = [c.close for c in candles]
    price = closes[-1]
    a = atr(candles)
    if a <= 0:
        return None

    fast = ema(closes, 9)
    mid = ema(closes, 21)
    slow = ema(closes, 50)

    up_trend = fast[-1] > mid[-1] > slow[-1]
    down_trend = fast[-1] < mid[-1] < slow[-1]

    if mode == Mode.scalping:
        # Enter on a fresh fast/mid cross in the direction of the mid/slow bias.
        crossed_up = fast[-2] <= mid[-2] and fast[-1] > mid[-1]
        crossed_dn = fast[-2] >= mid[-2] and fast[-1] < mid[-1]
        sl_mult, tp_mult = 1.2, 2.0
        if crossed_up and fast[-1] > slow[-1]:
            return _build("buy", price, a, sl_mult, tp_mult, min_rr,
                          "Scalp: EMA9>EMA21 cross up, above EMA50")
        if crossed_dn and fast[-1] < slow[-1]:
            return _build("sell", price, a, sl_mult, tp_mult, min_rr,
                          "Scalp: EMA9<EMA21 cross down, below EMA50")
        return None

    # sniper: all three must align AND momentum confirm.
    momentum_up = closes[-1] > closes[-4]
    momentum_dn = closes[-1] < closes[-4]
    sl_mult, tp_mult = 1.5, 3.5
    if up_trend and momentum_up:
        return _build("buy", price, a, sl_mult, tp_mult, min_rr,
                      "Sniper: full up-trend + momentum")
    if down_trend and momentum_dn:
        return _build("sell", price, a, sl_mult, tp_mult, min_rr,
                      "Sniper: full down-trend + momentum")
    return None


def _build(side, price, a, sl_mult, tp_mult, min_rr, reason) -> Optional[TradeIntent]:
    sl_dist = a * sl_mult
    tp_dist = a * tp_mult
    if sl_dist <= 0 or (tp_dist / sl_dist) < min_rr:
        return None
    if side == "buy":
        return TradeIntent("buy", price - sl_dist, price + tp_dist, reason)
    return TradeIntent("sell", price + sl_dist, price - tp_dist, reason)


def trailing_sl(side: str, price: float, current_sl: float, atr_value: float,
                activate_mult: float = 1.0, trail_mult: float = 1.2):
    """Return a new stop-loss that follows price as the trade profits.

    SL only ever moves in the profit direction (never backward), and only
    after price has moved at least `activate_mult * ATR` in our favour.
    Returns None if no change is needed.
    """
    if atr_value <= 0:
        return None
    activate = atr_value * activate_mult
    trail = atr_value * trail_mult
    if side == "buy":
        if price - current_sl <= trail:           # already close / entry
            pass
        new_sl = price - trail
        # only move up, and only once in enough profit
        if new_sl > current_sl and price > current_sl + activate + trail:
            return round(new_sl, 2)
    else:  # sell
        new_sl = price + trail
        if (current_sl == 0 or new_sl < current_sl) and \
                price < current_sl - activate - trail:
            return round(new_sl, 2)
    return None


def lot_for_risk(balance: float, risk_percent: float, sl_distance_price: float,
                 tick_value: float, tick_size: float,
                 min_lot: float = 0.01, lot_step: float = 0.01,
                 max_lot: float = 50.0) -> float:
    """Volume so that hitting SL loses exactly risk% of balance.

    loss = (sl_distance / tick_size) * tick_value * lots
    => lots = risk_money / ((sl_distance / tick_size) * tick_value)
    """
    risk_money = balance * (risk_percent / 100.0)
    if sl_distance_price <= 0 or tick_value <= 0 or tick_size <= 0:
        return min_lot
    ticks = sl_distance_price / tick_size
    per_lot_loss = ticks * tick_value
    if per_lot_loss <= 0:
        return min_lot
    raw = risk_money / per_lot_loss
    stepped = max(min_lot, round(raw / lot_step) * lot_step)
    return min(stepped, max_lot)
