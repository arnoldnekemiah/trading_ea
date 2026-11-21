"""Candidate strategies for trading more of the forex day (owner's request, 2026-11-20), research only.

Each one plugs into the old bot's backtester (research/backtest/engine.py) through its strategy interface:
`prepare` computes indicators once on the whole history, `context` / `evaluate_at` decide on the closed bar i from
values that use bars up to i only, `wanted_mask` names the bars it looks at. Nothing here is in the EA; a strategy
that passed the gate would be ported to MQL5 with a mirror and parity tests first.

The four families, fixed before any test was run (their settings are the grid in tools/research/lab.py):

  donchian    trend following on H1 or H4: a close through the highest high / lowest low of the last n bars,
              stop k ATR, either a fixed target or a trailing stop; enters at any hour, holds across sessions
  pullback    trend pullback on H1: price above (below) its 200 EMA, RSI(14) turning back up from below `lo`
              (down from above 100 - lo); enters at any hour
  asian_fade  mean reversion in the quiet Asian hours on M15: a close outside a Bollinger band, faded back toward
              the middle; entries 23:00-06:00 UTC, out by 07:00
  pdh_break   breakout of the previous UTC day's high or low on M15, entries 07:00-19:00 UTC, out by 20:45

Every entry skips the rollover (20:55-22:05 UTC), where spreads are several times wider; the backtester's entry
check applies the weekend rule (no forex entry Friday 20:00 to Sunday 22:00 UTC), the spread cap and sizing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from tools.parity.reference import REFERENCE_REPO

if str(REFERENCE_REPO) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(REFERENCE_REPO))

from bot.config import Management  # noqa: E402
from bot.domain import Side, Signal  # noqa: E402
from bot.strategies.base import Decision  # noqa: E402

ROLLOVER = (20 * 60 + 55, 22 * 60 + 5)  # minutes of the UTC day with no entry


# ----------------------------------------------------------------------------- indicators (closed bars only)


def wilder(x: np.ndarray, n: int) -> np.ndarray:
    """Wilder's smoothing, seeded with the mean of the first n values; NaN before."""
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    out[n - 1] = np.nanmean(x[:n])
    for i in range(n, len(x)):
        out[i] = out[i - 1] + (x[i] - out[i - 1]) / n
    return out


def atr(h: np.ndarray, lo: np.ndarray, c: np.ndarray, n: int = 14) -> np.ndarray:
    prev = np.concatenate([[np.nan], c[:-1]])
    tr = np.nanmax(np.vstack([h - lo, np.abs(h - prev), np.abs(lo - prev)]), axis=0)
    return wilder(tr, n)


def ema(x: np.ndarray, n: int) -> np.ndarray:
    return pd.Series(x).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()


def rsi(c: np.ndarray, n: int = 14) -> np.ndarray:
    d = np.diff(c, prepend=np.nan)
    up, down = wilder(np.where(d > 0, d, 0.0)[1:], n), wilder(np.where(d < 0, -d, 0.0)[1:], n)
    rs = up / np.where(down == 0, np.nan, down)
    out = np.concatenate([[np.nan], 100 - 100 / (1 + rs)])
    out[1:][(down == 0) & (up > 0)] = 100.0
    return out


def minute_of_day(index: pd.DatetimeIndex) -> np.ndarray:
    return (index.hour * 60 + index.minute).to_numpy()


def in_window(m: np.ndarray, start: int, end: int) -> np.ndarray:
    return (m >= start) & (m < end) if start < end else (m >= start) | (m < end)


# ----------------------------------------------------------------------------- the common part


@dataclass
class Params:
    """One grid point. Unused fields stay at their defaults."""

    family: str
    tf: str = "H1"
    n: int = 20  # donchian: channel bars
    lo: float = 30.0  # pullback: RSI level
    band_k: float = 2.0  # asian_fade: Bollinger width
    buffer_atr: float = 0.0  # pdh_break: the close must clear the level by this many ATR
    sl_atr: float = 2.0
    rr: float = 2.0
    target: str = "rr"  # "rr", "trail" (donchian), "mid" (asian_fade: the band's middle)
    max_hold_h: float = 48.0
    management: Management | None = field(default=None, compare=False)

    def key(self) -> str:
        import json

        d = {k: v for k, v in self.__dict__.items() if k != "management"}
        return json.dumps(d, sort_keys=True)


class Config:
    """What the backtester reads from a strategy config: name, symbols, timeframe, version, params_for."""

    def __init__(self, name: str, symbol: str, p: Params):
        self.name, self.symbols, self.timeframe, self.version, self.p = name, [symbol], p.tf, 1, p

    def params_for(self, symbol: str):
        return _Mgmt(self.p.management) if self.p.management is not None else _Mgmt(None)


@dataclass
class _Mgmt:
    management: Management | None
    atr_period: int = 14


TF_SECONDS = {"M5": 300, "M15": 900, "H1": 3600, "H4": 14400}


class Candidate:
    """Shared plumbing; subclasses fill `signals(features, p)` -> (side array: +1 buy, -1 sell, 0 none)."""

    name = "candidate"

    def __init__(self, p: Params):
        self.p = p
        self.tf = timedelta(seconds=TF_SECONDS[p.tf])

    def history_bars(self, config, symbol: str) -> int:
        return 300

    def wants(self, bar_open: datetime, config, symbol: str) -> bool:  # the slow path is never used
        return True

    def wanted_mask(self, index: pd.DatetimeIndex, config, symbol: str) -> np.ndarray:
        close_m = minute_of_day(index + self.tf)
        return ~in_window(close_m, *ROLLOVER) & self.window(close_m)

    def window(self, close_minute: np.ndarray) -> np.ndarray:
        return np.ones(len(close_minute), bool)

    def prepare(self, bars: pd.DataFrame, config, symbol: str) -> pd.DataFrame:
        f = pd.DataFrame(index=bars.index)
        h, lo, c = (bars[k].to_numpy(float) for k in ("high", "low", "close"))
        f["atr"] = atr(h, lo, c, 14)
        self.features(f, bars)
        f["side"] = self.signals(f, bars)
        return f

    def features(self, f: pd.DataFrame, bars: pd.DataFrame) -> None:
        pass

    def signals(self, f: pd.DataFrame, bars: pd.DataFrame) -> np.ndarray:
        raise NotImplementedError

    def context(self, bars: pd.DataFrame, feats: pd.DataFrame) -> dict:
        ctx = {k: feats[k].to_numpy() for k in feats.columns}
        ctx["index"] = bars.index
        return ctx

    def target_price(self, ctx: dict, i: int, side: int, entry: float, stop: float) -> float | None:
        return entry + side * self.p.rr * stop

    def expiry(self, close_t: datetime) -> datetime:
        return close_t + timedelta(hours=self.p.max_hold_h)

    def evaluate_at(self, ctx: dict, i: int, symbol: str, spec, tick, config) -> Decision:
        s = int(ctx["side"][i])
        a = ctx["atr"][i]
        if s == 0 or not np.isfinite(a) or a <= 0:
            return Decision(None, "no setup")
        side = Side.BUY if s > 0 else Side.SELL
        entry = tick.price_for(side)
        stop = self.p.sl_atr * a
        sl = entry - s * stop
        tp = self.target_price(ctx, i, s, entry, stop)
        if tp is None or (tp - entry) * s <= 0:
            return Decision(None, "no room to the target")
        bar_open = ctx["index"][i].to_pydatetime()
        close_t = bar_open + self.tf
        sig = Signal(
            strategy=self.name,
            symbol=symbol,
            side=side,
            entry=spec.round_price(entry),
            sl=spec.round_price(sl),
            tp=spec.round_price(tp),
            reason=f"{self.name} {side.value}",
            bar_time=bar_open,
            expires_at=self.expiry(close_t),
            config_version=1,
            timeframe=self.p.tf,
        )
        return Decision(sig, sig.reason)


# ----------------------------------------------------------------------------- the four families


class Donchian(Candidate):
    name = "donchian"

    def signals(self, f: pd.DataFrame, bars: pd.DataFrame) -> np.ndarray:
        n = self.p.n
        hi = bars["high"].rolling(n).max().shift(1).to_numpy()  # the n bars before this one
        lo = bars["low"].rolling(n).min().shift(1).to_numpy()
        c = bars["close"].to_numpy(float)
        prev_c = np.concatenate([[np.nan], c[:-1]])
        prev_hi = np.concatenate([[np.nan], hi[:-1]])
        prev_lo = np.concatenate([[np.nan], lo[:-1]])
        buy = (c > hi) & ~(prev_c > prev_hi)  # the first close through the channel
        sell = (c < lo) & ~(prev_c < prev_lo)
        return np.where(buy, 1, np.where(sell, -1, 0))

    def target_price(self, ctx, i, side, entry, stop):
        rr = 10.0 if self.p.target == "trail" else self.p.rr
        return entry + side * rr * stop


class Pullback(Candidate):
    name = "pullback"

    def signals(self, f: pd.DataFrame, bars: pd.DataFrame) -> np.ndarray:
        c = bars["close"].to_numpy(float)
        trend = ema(c, 200)
        r = rsi(c, 14)
        prev = np.concatenate([[np.nan], r[:-1]])
        lo, hi = self.p.lo, 100 - self.p.lo
        buy = (c > trend) & (prev < lo) & (r >= lo)
        sell = (c < trend) & (prev > hi) & (r <= hi)
        return np.where(buy, 1, np.where(sell, -1, 0))


class AsianFade(Candidate):
    name = "asian_fade"
    START, END, OUT = 23 * 60, 6 * 60, 7 * 60

    def window(self, close_minute):
        return in_window(close_minute, self.START, self.END)

    def features(self, f, bars):
        c = bars["close"]
        f["mid"] = c.rolling(20).mean().to_numpy()
        f["sd"] = c.rolling(20).std(ddof=0).to_numpy()

    def signals(self, f, bars):
        c = bars["close"].to_numpy(float)
        up, down = f["mid"] + self.p.band_k * f["sd"], f["mid"] - self.p.band_k * f["sd"]
        return np.where(c < down, 1, np.where(c > up, -1, 0))

    def target_price(self, ctx, i, side, entry, stop):
        if self.p.target == "mid":
            return float(ctx["mid"][i])
        return entry + side * self.p.rr * stop

    def expiry(self, close_t):
        out = close_t.replace(hour=self.OUT // 60, minute=self.OUT % 60, second=0, microsecond=0)
        return out if out > close_t else out + timedelta(days=1)


class PdhBreak(Candidate):
    name = "pdh_break"
    START, END, OUT = 7 * 60, 19 * 60, 20 * 60 + 45

    def window(self, close_minute):
        return in_window(close_minute, self.START, self.END)

    def signals(self, f, bars):
        day = bars.index.normalize()
        daily = bars.groupby(day).agg(high=("high", "max"), low=("low", "min"))
        prev = daily.shift(1).reindex(day)  # the previous UTC day's range, known from the day's first bar
        a = f["atr"].to_numpy()
        top = prev["high"].to_numpy() + self.p.buffer_atr * a
        bottom = prev["low"].to_numpy() - self.p.buffer_atr * a
        c = bars["close"].to_numpy(float)
        prev_c = np.concatenate([[np.nan], c[:-1]])
        prev_top, prev_bottom = np.concatenate([[np.nan], top[:-1]]), np.concatenate([[np.nan], bottom[:-1]])
        buy = (c > top) & ~(prev_c > prev_top)
        sell = (c < bottom) & ~(prev_c < prev_bottom)
        return np.where(buy, 1, np.where(sell, -1, 0))

    def expiry(self, close_t):
        return close_t.replace(hour=self.OUT // 60, minute=self.OUT % 60, second=0, microsecond=0)


FAMILIES = {"donchian": Donchian, "pullback": Pullback, "asian_fade": AsianFade, "pdh_break": PdhBreak}


def make(p: Params) -> Candidate:
    return FAMILIES[p.family](p)


# ----------------------------------------------------------------------------- the second batch (2026-11-20)
#
# The US-open breakout is the one rule with evidence (gold: 660 trades, profit factor 1.24, t 2.19 on 2023-01 to
# 2025-10 in the EA's own tester runs, flat on the holdout). These families run the reference's own class
# (bot/strategies/scalp_breakout.py), so the rule tested is the rule the EA's E1U runs:
#
#   us_open_fx    the same rule on EURUSD, GBPUSD and USDJPY, where it was never tested
#   us_open_gold  gold with two changes that were never tested: no target (held to the time exit) and one trade a day

NO_TARGET = 20.0  # a target in R that a session never reaches: the time exit closes the trade

US_OPEN = {  # gold's settings in the reference (research/grids.py, FR-59) and in the EA (E1U)
    "tz": None,
    "range_start_utc": "13:30",
    "range_end_utc": "14:00",
    "entry_end_utc": "16:30",
    "exit_utc": "19:30",
    "buffer_atr": 0.0,
    "min_range_atr": 0.5,
    "max_hold_minutes": None,
    "max_spread_stop_frac": 0.25,
}


@dataclass
class RefParams:
    """One grid point of a family that runs the reference's US-open breakout."""

    family: str
    tf: str = "M5"
    sl: str = "range_opposite"  # or "range_mid"
    rr: float = 2.0  # NO_TARGET = none
    per_day: int = 2  # trades a pair a day (one open at a time)
    hold_min: int | None = None  # scalp_quick: out this many minutes after the entry at the latest

    def key(self) -> str:
        import json

        d = {k: v for k, v in self.__dict__.items() if not (k == "hold_min" and v is None)}
        return json.dumps(d, sort_keys=True)

    def label(self) -> str:
        stop = {"range_opposite": "other side", "range_mid": "middle"}[self.sl]
        target = "none" if self.rr >= NO_TARGET else f"{self.rr:g}R"
        hold = "" if self.hold_min is None else f", out within {self.hold_min} min"
        return f"stop {stop}, target {target}{hold}, {self.per_day} a day"


# The third batch (2026-11-21, owner's request): a scalping mode on the volatile symbols in scope (gold and BTCUSD,
# the only crypto pair, PRD 16 B28). The same US-open breakout with a quick exit: a small target and a short hold.
# Each symbol starts from its own E1U settings (gold: US_OPEN; BTCUSD: its built-in settings from trading_bot's
# scalp_btc lab, tests/fixtures/pair_settings.json).
US_OPEN_BY_SYMBOL = {"BTCUSD": {**US_OPEN, "entry_end_utc": "17:00", "exit_utc": "20:00"}}


def build(p, symbol: str):
    """(strategy, config) for the backtester."""
    if isinstance(p, RefParams):
        from bot.config import StrategyConfig  # noqa: PLC0415
        from bot.strategies.scalp_breakout import ScalpBreakout  # noqa: PLC0415

        defaults = {**US_OPEN_BY_SYMBOL.get(symbol, US_OPEN), "sl": p.sl, "rr": p.rr}
        if p.hold_min is not None:
            defaults["max_hold_minutes"] = p.hold_min
        return ScalpBreakout(), StrategyConfig(
            name="scalp_breakout", version=0, magic=1, timeframe=p.tf, symbols=[symbol], defaults=defaults
        )
    return make(p), Config(p.family, symbol, p)
