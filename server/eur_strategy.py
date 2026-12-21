"""EURUSD strategies, back-tested on 10+ years of M1 data (2016-2026).

Both are mean-reversion entries on CLOSED candles, one position per strategy:

  D1  : close < SMA20 - 2*STD20 and RSI14 < 30  -> BUY   (mirror -> SELL)
        TP = 0.2 x ATR14(D1), SL = 5 x ATR14(D1)
  H4  : daily trend up (D1 close > EMA50 of D1) and H4 close < SMA20 - 2*STD20 -> BUY
        daily trend down and H4 close > SMA20 + 2*STD20                         -> SELL
        TP = 0.5 x ATR14(H4), SL = 5 x ATR14(H4)

Indicator maths match the back-test exactly (Wilder ATR/RSI via EMA span 2n-1,
population std).
"""
from dataclasses import dataclass

SYMBOL = "EURUSD"


@dataclass
class Signal:
    strat: str      # "D1" or "H4"
    side: str       # "buy" / "sell"
    sl_dist: float
    tp_dist: float
    bar_time: str   # time of the closed candle that produced it


def _ema(x, n):
    a = 2 / (n + 1); out = [x[0]]
    for v in x[1:]:
        out.append(a * v + (1 - a) * out[-1])
    return out


def _atr(h, l, c, n=14):
    tr = [h[0] - l[0]]
    for i in range(1, len(c)):
        tr.append(max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])))
    return _ema(tr, 2 * n - 1)


def _rsi(c, n=14):
    up = [0.0]; dn = [0.0]
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]; up.append(max(d, 0.0)); dn.append(max(-d, 0.0))
    au = _ema(up, 2 * n - 1); ad = _ema(dn, 2 * n - 1)
    return [100 - 100 / (1 + u / (d + 1e-9)) for u, d in zip(au, ad)]


def _band(c, n=20):
    w = c[-n:]; m = sum(w) / n
    sd = (sum((x - m) ** 2 for x in w) / n) ** 0.5
    return m, sd


def _ohlc(candles):
    return ([float(x["high"]) for x in candles], [float(x["low"]) for x in candles],
            [float(x["close"]) for x in candles])


def daily_trend_up(d1):
    _, _, c = _ohlc(d1)
    return c[-1] > _ema(c, 50)[-1]


def signal_d1(d1):
    """d1: closed daily candles, oldest first (>= 60)."""
    if len(d1) < 60:
        return None
    h, l, c = _ohlc(d1)
    m, sd = _band(c); r = _rsi(c)[-1]; a = _atr(h, l, c)[-1]
    t = str(d1[-1]["time"])
    if c[-1] < m - 2 * sd and r < 30:
        return Signal("D1", "buy", 5 * a, 0.2 * a, t)
    if c[-1] > m + 2 * sd and r > 70:
        return Signal("D1", "sell", 5 * a, 0.2 * a, t)
    return None


def signal_h4(h4, d1):
    """h4: closed H4 candles (>= 60); d1: closed daily candles (>= 60)."""
    if len(h4) < 60 or len(d1) < 60:
        return None
    h, l, c = _ohlc(h4)
    m, sd = _band(c); a = _atr(h, l, c)[-1]
    up = daily_trend_up(d1)
    t = str(h4[-1]["time"])
    if up and c[-1] < m - 2 * sd:
        return Signal("H4", "buy", 5 * a, 0.5 * a, t)
    if (not up) and c[-1] > m + 2 * sd:
        return Signal("H4", "sell", 5 * a, 0.5 * a, t)
    return None


# ---------------- M5 scalper (user request: continuous scalping, SL trails profit) ----------------
# Asia session (22:00-05:59 UTC) Bollinger/RSI reversion on closed M5 candles.
# TP = 2 x ATR14(M5), SL = 8 x ATR; at +0.5 ATR profit SL -> entry, then trails 1 ATR behind price.
# 10-year test: ~94% win rate, ~9 trades/week, slightly negative after costs.
M5_BE_ATR = 0.5
M5_TRAIL_ATR = 1.0


def signal_m5(m5):
    if len(m5) < 60:
        return None
    h, l, c = _ohlc(m5)
    t_end = m5[-1]["time"]
    hr = (t_end.hour + (1 if t_end.minute >= 55 else 0)) % 24 if hasattr(t_end, "hour") else 0
    asia = hr >= 22 or hr <= 5
    if not asia:
        return None
    m, sd = _band(c); r = _rsi(c)[-1]; a = _atr(h, l, c)[-1]
    t = str(t_end)
    if c[-1] < m - 2 * sd and r < 30:
        return Signal("M5", "buy", 8 * a, 2 * a, t)
    if c[-1] > m + 2 * sd and r > 70:
        return Signal("M5", "sell", 8 * a, 2 * a, t)
    return None


# ---------------- M5B: 24/7 scalper (user choice) ----------------
# Closed M5 candle outside Bollinger(20, 2) -> trade back toward the mean, any hour.
# No fixed TP. SL = 5 x ATR14(M5). Once profit >= 5 ATR, SL -> entry, then trails 5 ATR
# behind price. Positions older than 8 hours are closed.
# 10-year test (2016-2026, 0.6 pip spread): ~4 trades/day, +$405 per 0.01 lot, ~50% winners.
M5B_SL_ATR = 5.0
M5B_BE_ATR = 5.0
M5B_TRAIL_ATR = 5.0
M5B_MAX_HOURS = 8


def signal_m5b(m5):
    if len(m5) < 60:
        return None
    h, l, c = _ohlc(m5)
    m, sd = _band(c); a = _atr(h, l, c)[-1]
    t = str(m5[-1]["time"])
    if c[-1] < m - 2 * sd:
        return Signal("M5B", "buy", M5B_SL_ATR * a, 0.0, t)
    if c[-1] > m + 2 * sd:
        return Signal("M5B", "sell", M5B_SL_ATR * a, 0.0, t)
    return None
