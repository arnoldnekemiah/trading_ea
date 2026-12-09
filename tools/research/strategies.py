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
        return _Mgmt(getattr(self.p, "management", None))


@dataclass
class _Mgmt:
    management: Management | None
    atr_period: int = 14


TF_SECONDS = {"M1": 60, "M5": 300, "M15": 900, "H1": 3600, "H4": 14400, "D1": 86400}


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


def carry_over_a_closure(index: pd.DatetimeIndex, side: np.ndarray) -> np.ndarray:
    """A signal on the last bar before the market closed for more than a bar (a weekend) cannot be taken at its
    close: the first bar after the closure takes it, unless it has a signal of its own. Reads earlier bars only."""
    out = np.asarray(side).copy()
    if len(out) < 2:
        return out
    step = np.asarray(index[1:] - index[:-1])
    after = np.concatenate([[False], step > np.timedelta64(1, "D")])
    prev = np.concatenate([[0], out[:-1]])
    return np.where(after & (out == 0), prev, out)


class TrendDaily(Donchian):
    """The ninth search's T (2026-12-02, PRD 16 B47): the channel breakout on the broker's daily bars, 00:00 to
    24:00 UTC, the short Sunday bar of forex and gold included as the broker draws it. A close above the highest
    high of the n bars before is bought, below their lowest low sold, the first such close only; the stop is
    sl_atr ATR(14) from the entry and trails that far behind the price (Params.management); the target is 10R."""

    name = "trend_d1"

    def history_bars(self, config, symbol: str) -> int:
        return self.p.n + 20

    def signals(self, f: pd.DataFrame, bars: pd.DataFrame) -> np.ndarray:
        return carry_over_a_closure(bars.index, super().signals(f, bars))


FAMILIES = {
    "donchian": Donchian,
    "pullback": Pullback,
    "asian_fade": AsianFade,
    "pdh_break": PdhBreak,
    "trend_d1": TrendDaily,
}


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
    if isinstance(p, ScalpParams):
        return OverlapScalp(p), Config(p.family, symbol, p)
    if isinstance(p, SpecParams):
        return (SpecNormal if p.family.startswith("spec_normal") else SpecScalp)(p), Config(p.family, symbol, p)
    if isinstance(p, SweepParams):
        return SweepReclaim(p), Config(p.family, symbol, p)
    if isinstance(p, GapParams):
        return GapFade(p), Config(p.family, symbol, p)
    if isinstance(p, BookParams):
        return BookScalp(p), Config(p.family, symbol, p)
    if isinstance(p, DollarParams):
        return DollarScalp(p, symbol), Config(p.family, symbol, p)
    return make(p), Config(p.family, symbol, p)


# ----------------------------------------------------------------------------- the fourth batch (2026-11-21)
#
# The owner's scalper for the London-New York overlap (owner build only, PRD 7.2 E6 and 16 B34), fixed before any
# run. Gold on M5: there a round trip costs 9% of a median overlap bar, against 19-24% on forex and BTCUSD.
# Entries on bars that close after 13:00 and up to 15:45 London; out at the target, the stop, after hold_min
# minutes, or at 16:00 London. Two rules:
#
#   pullback  trend: EMA(20) above EMA(50) and the close above EMA(50); one of the last 3 bars came within 0.2 ATR
#             of EMA(20); the bar is bullish and closes above EMA(20) and the previous high. Stop 0.2 ATR beyond
#             the 3 bars' extreme. Sells mirror it
#   burst     a bar of at least 1.5 times the previous ATR, its body at least 60% of it, closing in its outer
#             quarter; the stop at the bar's middle
#
# Both: the stop from the close is 0.5 to 2 ATR, the spread at most 25% of the stop, at most 4 trades a day.
# This is a vectorised version written apart from the mirror (tools/mirror/engines.py OverlapScalper, the
# MQL5's twin); tests/test_research.py checks that the two take the same trades on recorded bars.

SCALP_RULES = ("pullback", "burst")


@dataclass
class ScalpParams:
    family: str
    rule: str = "pullback"
    tf: str = "M5"
    rr: float = 1.0
    hold_min: int = 30
    per_day: int = 4
    session_start: int = 13 * 60
    entry_end: int = 15 * 60 + 45
    exit_time: int = 16 * 60
    ema_fast: int = 20
    ema_slow: int = 50
    pullback_bars: int = 3
    touch_atr: float = 0.2
    sl_buffer_atr: float = 0.2
    burst_range_atr: float = 1.5
    burst_body_frac: float = 0.6
    burst_close_frac: float = 0.25
    min_stop_atr: float = 0.5
    max_stop_atr: float = 2.0
    max_spread_stop_frac: float = 0.25
    hours: str = "overlap"  # or "always": every bar, every day, out after hold_min (PRD 16 B37)
    # the sixth search (PRD 16 B41): filters and exits the EA's E6 does not have yet. At these defaults the rule
    # is the one of the fourth search, bar for bar, and key() is the same text
    htf: int = 0  # 1: only with the H1 trend (the last closed H1 bar against its EMA(50), as E2's HtfTrend)
    vol_band: bool = False  # only when the ATR's rank over vol_lookback bars is inside the band (as E1's VolBand)
    vol_min_pct: float = 0.0
    vol_max_pct: float = 100.0
    vol_lookback: int = 1920
    management: Management | None = field(default=None, compare=False)  # break-even, trailing (PRD 7.6)

    SIXTH = {"htf": 0, "vol_band": False, "vol_min_pct": 0.0, "vol_max_pct": 100.0, "vol_lookback": 1920}

    def key(self) -> str:
        import json

        d = {k: v for k, v in self.__dict__.items() if not (k == "hours" and v == "overlap") and k != "management"}
        if all(d[k] == v for k, v in self.SIXTH.items()):
            for k in self.SIXTH:
                d.pop(k)
        if self.management is not None:
            d["management"] = self.management.model_dump(exclude_none=True, exclude_defaults=True)
        return json.dumps(d, sort_keys=True)

    def label(self) -> str:
        hours = ", at every hour" if self.hours == "always" else ""
        if self.hours != "always" and (self.session_start, self.entry_end) != (13 * 60, 15 * 60 + 45):
            hours = (f", {self.session_start // 60:02d}:{self.session_start % 60:02d}-"
                     f"{self.entry_end // 60:02d}:{self.entry_end % 60:02d} London")
        extra = ""
        if self.htf:
            extra += ", with the H1 trend"
        if self.vol_band:
            extra += f", ATR rank {self.vol_min_pct:g}-{self.vol_max_pct:g}"
        if (self.sl_buffer_atr, self.min_stop_atr) != (0.2, 0.5):
            extra += f", stop buffer {self.sl_buffer_atr:g} ATR and at least {self.min_stop_atr:g} ATR"
        m = self.management
        if m is not None and m.breakeven_at_r:
            extra += f", break-even at {m.breakeven_at_r:g}R"
        if m is not None and m.trail_atr_mult:
            extra += f", trail {m.trail_atr_mult:g} ATR" + (f" after {m.trail_after_r:g}R" if m.trail_after_r else "")
        return f"{self.rule}, target {self.rr:g}R, out within {self.hold_min} min{hours}{extra}"


LONDON = "Europe/London"


def overlap_window(close_utc: pd.DatetimeIndex, p: ScalpParams) -> np.ndarray:
    """Bars that close in (session_start, entry_end] on a London weekday: the overlap exists Monday to Friday only
    (PRD 16 B35; BTCUSD trades every day)."""
    if getattr(p, "hours", "overlap") == "always":  # every bar, every day (B37)
        return np.ones(len(close_utc), bool)
    local = close_utc.tz_convert(LONDON)
    m = (local.hour * 60 + local.minute).to_numpy()
    return (m > p.session_start) & (m <= p.entry_end) & (local.day_of_week.to_numpy() < 5)


def london_exit(close_utc: datetime, minute: int) -> datetime:
    """`minute` of the London day the bar closed on, in UTC."""
    local = pd.Timestamp(close_utc).tz_convert(LONDON)
    out = local.normalize() + pd.Timedelta(minutes=minute)
    return out.tz_convert("UTC").to_pydatetime()


def _ea_indicators(bars: pd.DataFrame, p: ScalpParams) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """ATR(14), EMA(fast) and EMA(slow) as the EA defines them (PRD 7.2), from the mirror's verified indicators."""
    from tools.mirror import indicators as ind  # noqa: PLC0415

    x = ind.BarCtx(
        300,
        [0] * len(bars),
        bars["open"].tolist(),
        bars["high"].tolist(),
        bars["low"].tolist(),
        bars["close"].tolist(),
        [0] * len(bars),
    )
    return (
        np.asarray(ind.atr(x, 14), float),
        np.asarray(ind.ema_of(x.c, p.ema_fast), float),
        np.asarray(ind.ema_of(x.c, p.ema_slow), float),
    )


def scalp_setups(bars: pd.DataFrame, p: ScalpParams, tf_s: int = 300) -> pd.DataFrame:
    """For every bar: the side (+1, -1, 0) and the stop level, from bars up to that one only."""
    o, h, lo, c = (bars[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    a, ef, es = _ea_indicators(bars, p)
    n = len(c)
    window = overlap_window(bars.index + pd.Timedelta(seconds=tf_s), p)
    min_hist = max(3 * 14, 30)  # the EA's MinHistory; the EMAs are NaN while they warm up
    ok = window & (np.arange(n) + 1 >= min_hist) & np.isfinite(a) & (a > 0)
    side = np.zeros(n, int)
    level = np.full(n, np.nan)
    prev_h = np.concatenate([[np.nan], h[:-1]])
    prev_l = np.concatenate([[np.nan], lo[:-1]])
    if p.rule == "pullback":
        k = p.pullback_bars
        valid = np.isfinite(ef) & np.isfinite(a)
        up = (ef > es) & (c > es) & np.isfinite(es)
        down = (ef < es) & (c < es) & np.isfinite(es)
        near_up = pd.Series(valid & (lo <= ef + p.touch_atr * a)).rolling(k, min_periods=k).max().to_numpy() > 0
        near_down = pd.Series(valid & (h >= ef - p.touch_atr * a)).rolling(k, min_periods=k).max().to_numpy() > 0
        low_k = pd.Series(lo).rolling(k, min_periods=k).min().to_numpy()
        high_k = pd.Series(h).rolling(k, min_periods=k).max().to_numpy()
        buy = ok & up & near_up & (c > o) & (c > ef) & (c > prev_h)
        sell = ok & down & near_down & (c < o) & (c < ef) & (c < prev_l)
        level = np.where(buy, low_k - p.sl_buffer_atr * a, np.where(sell, high_k + p.sl_buffer_atr * a, np.nan))
    else:
        pa = np.concatenate([[np.nan], a[:-1]])
        rng = h - lo
        body = np.abs(c - o)
        big = ok & np.isfinite(pa) & (pa > 0) & (rng >= p.burst_range_atr * pa) & (body >= p.burst_body_frac * rng)
        buy = big & (c > o) & (c >= h - p.burst_close_frac * rng)
        sell = big & (c < o) & (c <= lo + p.burst_close_frac * rng)
        level = np.where(buy | sell, (h + lo) / 2.0, np.nan)
    side = np.where(buy, 1, np.where(sell, -1, 0))
    dist = (c - level) * side
    sized = (dist >= p.min_stop_atr * a) & ((p.max_stop_atr <= 0) | (dist <= p.max_stop_atr * a))
    side = np.where((side != 0) & sized, side, 0)
    trend, rank = scalp_filters(bars, a, p, tf_s)
    if p.htf:
        side = np.where(side == trend, side, 0)  # a warming-up trend (0) lets nothing through
    if p.vol_band:
        side = np.where(np.isfinite(rank) & (rank >= p.vol_min_pct) & (rank <= p.vol_max_pct), side, 0)
    return pd.DataFrame({"atr": a, "side": side, "level": level, "htf": trend, "pct": rank}, index=bars.index)


def scalp_filters(bars: pd.DataFrame, a: np.ndarray, p: ScalpParams, tf_s: int = 300) -> tuple[np.ndarray, np.ndarray]:
    """The two filters of the sixth search, as the EA's other engines define them (Indicators.mqh, mirrored in
    tools/mirror/indicators.py): the H1 trend at each bar's close (+1, -1, 0 while warming up) and the ATR's
    percentile rank over the last vol_lookback bars. Both use bars up to that one only."""
    from tools.mirror import indicators as ind  # noqa: PLC0415

    t = bars.index.as_unit("s").asi8.tolist()  # Unix seconds of each bar's open, whatever unit the index holds
    x = ind.BarCtx(tf_s, t, [], [], [], bars["close"].tolist(), [])
    trend = np.asarray(ind.htf_trend(x, ind.HTF_H1), float)
    rank = (
        pd.Series(a).rolling(p.vol_lookback, min_periods=max(p.vol_lookback // 4, 5)).rank(pct=True).to_numpy() * 100.0
    )
    return trend, np.where(np.isfinite(a), rank, np.nan)


class OverlapScalp(Candidate):
    name = "overlap_scalp"

    def wanted_mask(self, index: pd.DatetimeIndex, config, symbol: str) -> np.ndarray:
        return overlap_window(index + self.tf, self.p)

    def prepare(self, bars: pd.DataFrame, config, symbol: str) -> pd.DataFrame:
        return scalp_setups(bars, self.p, int(self.tf.total_seconds()))

    def history_bars(self, config, symbol: str) -> int:
        return 600

    def evaluate_at(self, ctx: dict, i: int, symbol: str, spec, tick, config) -> Decision:
        p = self.p
        s = int(ctx["side"][i])
        if s == 0:
            return Decision(None, "no setup")
        side = Side.BUY if s > 0 else Side.SELL
        entry = tick.ask if s > 0 else tick.bid
        sl = float(ctx["level"][i])
        risk = (entry - sl) * s
        if not risk > 0:
            return Decision(None, "price beyond the stop")
        tp = entry + s * p.rr * risk
        if p.max_spread_stop_frac > 0 and tick.ask - tick.bid > p.max_spread_stop_frac * risk:
            return Decision(None, "spread too wide for the stop")
        close_t = ctx["index"][i].to_pydatetime() + self.tf
        if p.hours == "always":
            expires = close_t + timedelta(minutes=p.hold_min)
        else:
            expires = london_exit(close_t, p.exit_time)
            if p.hold_min > 0 and close_t + timedelta(minutes=p.hold_min) < expires:
                expires = close_t + timedelta(minutes=p.hold_min)
        if expires <= close_t:
            return Decision(None, "after the time exit")
        entry_r, sl_r, tp_r = spec.round_price(entry), spec.round_price(sl), spec.round_price(tp)
        if (s > 0 and not (sl_r < entry_r < tp_r)) or (s < 0 and not (tp_r < entry_r < sl_r)):
            return Decision(None, "price beyond levels")
        if (s < 0 and sl_r <= tick.ask) or (s > 0 and sl_r >= tick.bid):
            return Decision(None, "SL inside the spread")
        sig = Signal(
            strategy=self.name,
            symbol=symbol,
            side=side,
            entry=entry_r,
            sl=sl_r,
            tp=tp_r,
            reason=f"{p.rule} {side.value}",
            bar_time=ctx["index"][i].to_pydatetime(),
            expires_at=expires,
            config_version=1,
            timeframe=p.tf,
        )
        return Decision(sig, sig.reason)


# ----------------------------------------------------------------------------- the fifth batch (2026-11-21)
#
# The owner's dual-mode spec ("Multi-Asset Dual-Mode MT5 Expert Advisor Architecture Specification"), fixed before
# any run (docs/strategy-search.md, fifth search): an H1/H4 regime, a trend pullback in regime A ("Normal mode")
# and a Bollinger/RSI sweep fade in regime B ("Scalping mode"). Research only: nothing of it is in the EA.

SPEC_SPREAD_ATR = {"BTCUSD": 0.08}  # the spread at most this share of the M5 ATR; the others 0.10
REGIME_NONE, REGIME_UP, REGIME_DOWN, REGIME_QUIET, REGIME_CHAOS = 0, 1, -1, 2, 3


def adx(h: np.ndarray, lo: np.ndarray, c: np.ndarray, n: int = 14) -> np.ndarray:
    """Wilder's ADX(n): the directional movements and the true range smoothed with `wilder`, then DX smoothed again.
    Index i uses bars up to i only; NaN until both smoothings are seeded."""
    out = np.full(len(c), np.nan)
    if len(c) < 2 * n + 1:
        return out
    up = h[1:] - h[:-1]
    down = lo[:-1] - lo[1:]
    plus_dm = np.where((up > down) & (up > 0), up, 0.0)
    minus_dm = np.where((down > up) & (down > 0), down, 0.0)
    tr = np.maximum.reduce([h[1:] - lo[1:], np.abs(h[1:] - c[:-1]), np.abs(lo[1:] - c[:-1])])
    a, p, m = wilder(tr, n), wilder(plus_dm, n), wilder(minus_dm, n)
    with np.errstate(divide="ignore", invalid="ignore"):
        pdi, mdi = 100 * p / a, 100 * m / a
        total = pdi + mdi
        dx = np.where(total > 0, 100 * np.abs(pdi - mdi) / total, 0.0)
    out[n:] = wilder(dx[n - 1 :], n)  # dx[n - 1] is the first seeded value (bar n of the input)
    return out


def _htf(bars: pd.DataFrame, seconds: int) -> pd.DataFrame:
    """Bars of a higher timeframe, indexed by their CLOSE time (open + length)."""
    rule = f"{seconds // 60}min"
    out = bars.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}
    )
    out = out.dropna(subset=["open"])
    out.index = out.index + pd.Timedelta(seconds=seconds)
    return out


def _as_of(htf_close_index: pd.DatetimeIndex, values: np.ndarray, at: pd.DatetimeIndex) -> np.ndarray:
    """The value of the last higher-timeframe bar closed at or before each time in `at` (NaN before the first)."""
    k = np.searchsorted(htf_close_index.as_unit("ns").asi8, at.as_unit("ns").asi8, side="right") - 1
    out = np.where(k >= 0, values[np.clip(k, 0, None)], np.nan)
    return out.astype(float)


def regime(bars: pd.DataFrame, tf_s: int) -> np.ndarray:
    """The spec's regime at each bar's close, from the last closed H1 and H4 bars: REGIME_UP / REGIME_DOWN (A, with its
    direction), REGIME_QUIET (B), REGIME_CHAOS (C) or REGIME_NONE."""
    at = bars.index + pd.Timedelta(seconds=tf_s)
    h1 = _htf(bars, 3600)
    h4 = _htf(bars, 4 * 3600)
    h, lo, c = (h1[k].to_numpy(float) for k in ("high", "low", "close"))
    a1 = adx(h, lo, c, 14)
    e1 = ema(c, 200)
    slope = e1 - np.concatenate([np.full(5, np.nan), e1[:-5]])
    atr1 = atr(h, lo, c, 14)
    vr = atr1 / pd.Series(atr1).rolling(100, min_periods=100).mean().to_numpy()
    c4 = h4["close"].to_numpy(float)
    e4 = ema(c4, 200)
    a1, e1, slope, vr, c1 = (_as_of(h1.index, v, at) for v in (a1, e1, slope, vr, c))
    e4, c4 = (_as_of(h4.index, v, at) for v in (e4, c4))
    up = (a1 > 25) & (c1 > e1) & (slope > 0) & (c4 > e4)
    down = (a1 > 25) & (c1 < e1) & (slope < 0) & (c4 < e4)
    quiet = (a1 < 20) & (vr >= 0.8) & (vr <= 1.5)
    chaos = vr > 2.5
    return np.where(
        chaos,
        REGIME_CHAOS,
        np.where(up, REGIME_UP, np.where(down, REGIME_DOWN, np.where(quiet, REGIME_QUIET, REGIME_NONE))),
    )


@dataclass
class SpecParams:
    """One grid point of the spec's two modes."""

    family: str  # "spec_normal" or "spec_scalp"
    tf: str = "M15"
    rr: float = 2.5  # normal: 2.5 or NO_TARGET (the trailing stop exits); scalp: 1.3, capped at the middle band
    regime_filter: bool = True  # scalp: regime B only; off: no regime check at all
    hours: str = "spec"  # "spec": 07:00-18:00 UTC (BTCUSD any hour); "overlap": 13:00-15:45 London, weekdays
    per_day: int = 2
    # the spread rule reads the recorded (Standard) spread times this: 0.4 = Raw spreads (the *_raw families, added
    # after the first run showed the rule refuses almost every forex and BTCUSD setup at Standard spreads)
    spread_scale: float = 1.0
    management: Management | None = field(default=None, compare=False)

    def key(self) -> str:
        import json

        d = {k: v for k, v in self.__dict__.items() if k != "management" and not (k == "spread_scale" and v == 1.0)}
        return json.dumps(d, sort_keys=True)

    def label(self) -> str:
        if self.family.startswith("spec_normal"):
            target = "no target, trailing stop" if self.rr >= NO_TARGET else f"target {self.rr:g}R"
            return f"{self.tf}, {target}"
        hours = "07:00-18:00 UTC" if self.hours == "spec" else "the overlap"
        return f"regime filter {'on' if self.regime_filter else 'off'}, {hours}"


def spec_hours(index_close: pd.DatetimeIndex, hours: str, symbol: str) -> np.ndarray:
    if hours == "overlap":
        local = index_close.tz_convert(LONDON)
        m = (local.hour * 60 + local.minute).to_numpy()
        return (m > 13 * 60) & (m <= 15 * 60 + 45) & (local.day_of_week.to_numpy() < 5)
    if symbol == "BTCUSD":
        return np.ones(len(index_close), bool)
    return in_window(minute_of_day(index_close), 7 * 60, 18 * 60)


class _SpecMode(Candidate):
    """Shared by both modes: the window, the spread check against the M5 ATR, the entry at the quote."""

    def wanted_mask(self, index: pd.DatetimeIndex, config, symbol: str) -> np.ndarray:
        close = index + self.tf
        return ~in_window(minute_of_day(close), *ROLLOVER) & spec_hours(close, self.p.hours, symbol)

    def history_bars(self, config, symbol: str) -> int:
        return 4000

    def expiry(self, close_t: datetime) -> datetime:
        raise NotImplementedError

    def target(self, ctx: dict, i: int, s: int, entry: float, risk: float) -> float | None:
        raise NotImplementedError

    def evaluate_at(self, ctx: dict, i: int, symbol: str, spec, tick, config) -> Decision:
        s = int(ctx["side"][i])
        a = float(ctx["atr"][i])
        if s == 0 or not np.isfinite(a) or a <= 0:
            return Decision(None, "no setup")
        m5_atr = a * np.sqrt(300 / self.tf.total_seconds())
        if (tick.ask - tick.bid) * self.p.spread_scale > SPEC_SPREAD_ATR.get(symbol, 0.10) * m5_atr:
            return Decision(None, "spread over its share of the M5 ATR")
        side = Side.BUY if s > 0 else Side.SELL
        entry = tick.ask if s > 0 else tick.bid
        sl = float(ctx["level"][i])
        risk = (entry - sl) * s
        if not risk > 0:
            return Decision(None, "price beyond the stop")
        tp = self.target(ctx, i, s, entry, risk)
        if tp is None or (tp - entry) * s <= 0:
            return Decision(None, "no room to the target")
        close_t = ctx["index"][i].to_pydatetime() + self.tf
        entry_r, sl_r, tp_r = spec.round_price(entry), spec.round_price(sl), spec.round_price(tp)
        if (s > 0 and not (sl_r < entry_r < tp_r)) or (s < 0 and not (tp_r < entry_r < sl_r)):
            return Decision(None, "price beyond levels")
        sig = Signal(
            strategy=self.name,
            symbol=symbol,
            side=side,
            entry=entry_r,
            sl=sl_r,
            tp=tp_r,
            reason=f"{self.name} {side.value}",
            bar_time=ctx["index"][i].to_pydatetime(),
            expires_at=self.expiry(close_t),
            config_version=1,
            timeframe=self.p.tf,
        )
        return Decision(sig, sig.reason)


def _prev(x: np.ndarray) -> np.ndarray:
    return np.concatenate([[np.nan], x[:-1]])


class SpecNormal(_SpecMode):
    """Normal mode: a pullback into the EMA(20)-EMA(50) zone in regime A, confirmed by an engulfing bar, a pin bar or
    RSI(14) crossing 50 on above-average tick volume; stop 1.5 ATR beyond the 10-bar swing."""

    name = "spec_normal"
    symbol = ""

    def prepare(self, bars: pd.DataFrame, config, symbol: str) -> pd.DataFrame:
        self.symbol = symbol
        o, h, lo, c = (bars[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        vol = bars["tick_volume"].to_numpy(float)
        f = pd.DataFrame(index=bars.index)
        a = atr(h, lo, c, 14)
        f["atr"] = a
        reg = regime(bars, int(self.tf.total_seconds()))
        e20, e50 = ema(c, 20), ema(c, 50)
        z_lo, z_hi = np.minimum(e20, e50), np.maximum(e20, e50)
        po, ph, pl, pc = _prev(o), _prev(h), _prev(lo), _prev(c)
        r = rsi(c, 14)
        pr = _prev(r)
        rng = h - lo
        body = np.abs(c - o)
        busy = vol > pd.Series(vol).rolling(20, min_periods=20).mean().to_numpy()
        with np.errstate(invalid="ignore"):
            buy_trigger = (
                ((c > o) & (pc < po) & (c >= po) & (o <= pc))  # bullish engulfing
                | ((rng > 0) & (np.minimum(o, c) - lo >= 0.6 * rng) & (body <= 0.3 * rng))  # pin bar, wick below
                | ((pr < 50) & (r >= 50))
            )
            sell_trigger = (
                ((c < o) & (pc > po) & (c <= po) & (o >= pc))
                | ((rng > 0) & (h - np.maximum(o, c) >= 0.6 * rng) & (body <= 0.3 * rng))
                | ((pr > 50) & (r <= 50))
            )
            buy = (reg == REGIME_UP) & (np.minimum(lo, pl) <= z_hi) & (c > z_lo) & buy_trigger & busy
            sell = (reg == REGIME_DOWN) & (np.maximum(h, ph) >= z_lo) & (c < z_hi) & sell_trigger & busy
        swing_lo = pd.Series(lo).rolling(10, min_periods=10).min().to_numpy()
        swing_hi = pd.Series(h).rolling(10, min_periods=10).max().to_numpy()
        f["side"] = np.where(buy, 1, np.where(sell, -1, 0))
        f["level"] = np.where(buy, swing_lo - 1.5 * a, np.where(sell, swing_hi + 1.5 * a, np.nan))
        f["regime"] = reg
        return f

    def target(self, ctx, i, s, entry, risk):
        return entry + s * self.p.rr * risk

    def expiry(self, close_t):
        """48 hours; BTCUSD out before the next rollover (20:55 UTC), as the EA's crypto rule requires (no BTCUSD
        trade held over the rollover, for its swap); added after the first run, where it refused every one."""
        if self.symbol == "BTCUSD":
            out = close_t.replace(hour=20, minute=55, second=0, microsecond=0)
            return out if out > close_t else out + timedelta(days=1)
        return close_t + timedelta(hours=48)


class SpecScalp(_SpecMode):
    """Scalping mode: the previous bar swept outside the Bollinger band (20, 2.2) with RSI(7) at an extreme; this bar
    closes back inside. Stop 1 ATR beyond the sweep's wick; target the nearer of the middle band and 1.3R; out
    after 6 bars."""

    name = "spec_scalp"

    def prepare(self, bars: pd.DataFrame, config, symbol: str) -> pd.DataFrame:
        h, lo, c = (bars[k].to_numpy(float) for k in ("high", "low", "close"))
        f = pd.DataFrame(index=bars.index)
        a = atr(h, lo, c, 14)
        f["atr"] = a
        cs = pd.Series(c)
        mid = cs.rolling(20, min_periods=20).mean().to_numpy()
        sd = cs.rolling(20, min_periods=20).std(ddof=0).to_numpy()
        upper, lower = mid + 2.2 * sd, mid - 2.2 * sd
        r7 = rsi(c, 7)
        reg = regime(bars, int(self.tf.total_seconds()))
        ok = (reg == REGIME_QUIET) if self.p.regime_filter else np.ones(len(c), bool)
        with np.errstate(invalid="ignore"):
            swept_down = _prev((lo < lower) & (r7 < 20))  # the previous bar: the sweep
            swept_up = _prev((h > upper) & (r7 > 80))
            buy = ok & (swept_down == 1) & (c > lower) & (c < upper)
            sell = ok & (swept_up == 1) & (c < upper) & (c > lower)
        f["side"] = np.where(buy, 1, np.where(sell, -1, 0))
        f["level"] = np.where(buy, _prev(lo) - a, np.where(sell, _prev(h) + a, np.nan))
        f["mid"] = mid
        f["regime"] = reg
        return f

    def target(self, ctx, i, s, entry, risk):
        mid = float(ctx["mid"][i])
        rr_target = entry + s * self.p.rr * risk
        if not np.isfinite(mid) or (mid - entry) * s <= 0:
            return None  # already at or past the middle band
        return mid if (mid - entry) * s < (rr_target - entry) * s else rr_target

    def expiry(self, close_t):
        return close_t + 6 * self.tf


# ----------------------------------------------------------------------------- the seventh batch (2026-11-30)
#
# The owner's request for trades "predictable" enough to take at a fixed lot (PRD 16 B44), fixed there before any
# run. Two families that were never tested (the third candidate, a grade over the engines' own signals, is in
# tools/research/grade.py):
#
#   sweep_reclaim  M15. Price trades through a level and closes back inside it: on the same bar, or after at most
#                  `bars` - 1 closes beyond it. The level is the previous UTC day's high or low ("pdh"; a day needs
#                  12 hours of bars to count, so Monday reads Friday) or the day's 00:00-07:00 UTC range ("asian").
#                  The closing bar moves the trade's way. Enter against the sweep; the stop `buffer_atr` ATR beyond
#                  the sweep's extreme, 0.5 to 3 ATR from the close; the target `rr` R, or the middle of the level's
#                  range when that is at least 1R away. The breakout of the same levels lost (first search)
#   gap_fade       M15. After a closure of 36 hours or more, the first bar opens at least `gap_atr` ATR (the ATR of
#                  the last bar before the closure) from the last close. On bars closing 22:15-23:45 UTC that day,
#                  while the gap is still open: enter toward the last close, which is the target; the stop
#                  `stop_gaps` gaps beyond the close; out by `exit_hour` UTC the next day; one trade a gap
#
# Both refuse a spread over 25% of the stop, as E1U and E6 do.

SWEEP_WINDOWS = {"pdh": (7 * 60, 19 * 60, 20 * 60 + 45), "asian": (7 * 60 + 15, 12 * 60, 16 * 60)}
ASIAN_END = 7 * 60
GAP_CLOSURE_S = 36 * 3600
GAP_WINDOW = (22 * 60 + 15, 23 * 60 + 45)


@dataclass
class SweepParams:
    family: str = "sweep_reclaim"
    tf: str = "M15"
    level: str = "pdh"  # "pdh" or "asian"
    bars: int = 1  # the close back inside comes on the sweeping bar (1) or within this many bars
    buffer_atr: float = 0.1
    target: str = "rr"  # "rr" or "mid" (the middle of the level's range)
    rr: float = 1.5
    min_stop_atr: float = 0.5
    max_stop_atr: float = 3.0
    min_rr: float = 1.0  # "mid": the target at least this many R away
    max_spread_stop_frac: float = 0.25

    def key(self) -> str:
        import json

        return json.dumps(self.__dict__, sort_keys=True)

    def label(self) -> str:
        level = "previous day's high/low" if self.level == "pdh" else "Asian range"
        target = "the range's middle" if self.target == "mid" else f"{self.rr:g}R"
        return f"{level}, within {self.bars} bar(s), stop buffer {self.buffer_atr:g} ATR, target {target}"


@dataclass
class GapParams:
    family: str = "gap_fade"
    tf: str = "M15"
    gap_atr: float = 2.0
    stop_gaps: float = 1.0
    exit_hour: int = 8
    per_day: int = 1
    rr: float = 0.0  # unused: the target is the last close before the closure
    min_rr: float = 0.0
    max_spread_stop_frac: float = 0.25

    def key(self) -> str:
        import json

        return json.dumps(self.__dict__, sort_keys=True)

    def label(self) -> str:
        stop = f"stop {self.stop_gaps:g} gap(s)"
        return f"gap of {self.gap_atr:g} ATR or more, {stop}, out by {self.exit_hour:02d}:00 UTC"


def _shift(x: np.ndarray, k: int) -> np.ndarray:
    return x if k == 0 else np.concatenate([np.full(k, np.nan), x[:-k]])


def _run_before(flag: np.ndarray) -> np.ndarray:
    """For every bar: how many bars in a row, ending on the bar before it, had `flag`."""
    s = pd.Series(flag.astype(int))
    run = s.groupby((s == 0).cumsum()).cumsum().to_numpy()
    return np.concatenate([[0], run[:-1]])


def sweep_levels(bars: pd.DataFrame, level: str) -> tuple[np.ndarray, np.ndarray]:
    """The level above and below each bar, from bars that closed before it opened; NaN where there is none."""
    day = bars.index.normalize()
    if level == "pdh":
        daily = bars.groupby(day).agg(high=("high", "max"), low=("low", "min"), n=("high", "size"))
        per_day = pd.Timedelta(days=1) // (bars.index[1] - bars.index[0]) if len(bars) > 1 else 96
        # each day reads the last day before it that had half a day of bars: Sunday evening's two hours are not a
        # day, so Monday reads Friday. A day's own bars never decide its level (it is not over yet)
        full = daily[["high", "low"]].where(daily["n"] >= per_day // 2)
        prev = full.shift(1).ffill().reindex(day)
        return prev["high"].to_numpy(float), prev["low"].to_numpy(float)
    asia = minute_of_day(bars.index) < ASIAN_END  # bars that close by 07:00 UTC
    part = bars[asia]
    rng = part.groupby(part.index.normalize()).agg(high=("high", "max"), low=("low", "min")).reindex(day)
    return np.where(asia, np.nan, rng["high"].to_numpy(float)), np.where(asia, np.nan, rng["low"].to_numpy(float))


def sweep_setups(bars: pd.DataFrame, p: SweepParams) -> pd.DataFrame:
    """For every bar: the side (+1, -1, 0), the stop level and the target (NaN = `rr` R), from bars up to it only."""
    o, h, lo, c = (bars[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    a = atr(h, lo, c, 14)
    top, bottom = sweep_levels(bars, p.level)
    ok = np.isfinite(a) & (a > 0) & np.isfinite(top) & np.isfinite(bottom)
    with np.errstate(invalid="ignore"):
        run_up = _run_before(c > top)  # closes above the level, in a row, before this bar
        run_down = _run_before(c < bottom)
        swept_up = ((run_up == 0) & (h > top)) | ((run_up >= 1) & (run_up <= p.bars - 1))
        swept_down = ((run_down == 0) & (lo < bottom)) | ((run_down >= 1) & (run_down <= p.bars - 1))
        sell = ok & (c < top) & (c < o) & swept_up
        buy = ok & (c > bottom) & (c > o) & swept_down
        both = sell & buy
        sell, buy = sell & ~both, buy & ~both
        ext_h, ext_l = h.copy(), lo.copy()
        for k in range(1, p.bars):
            ext_h = np.where(run_up >= k, np.fmax(ext_h, _shift(h, k)), ext_h)
            ext_l = np.where(run_down >= k, np.fmin(ext_l, _shift(lo, k)), ext_l)
        level = np.where(sell, ext_h + p.buffer_atr * a, np.where(buy, ext_l - p.buffer_atr * a, np.nan))
        side = np.where(buy, 1, np.where(sell, -1, 0))
        dist = (c - level) * side
        sized = (dist >= p.min_stop_atr * a) & (dist <= p.max_stop_atr * a)
    side = np.where((side != 0) & sized, side, 0)
    target = (top + bottom) / 2.0 if p.target == "mid" else np.full(len(c), np.nan)
    return pd.DataFrame({"atr": a, "side": side, "level": level, "target": target}, index=bars.index)


def gap_setups(bars: pd.DataFrame, p: GapParams) -> pd.DataFrame:
    """For every bar: the side, the stop level and the target of the gap fade, from bars up to it only."""
    o, h, lo, c = (bars[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    a = atr(h, lo, c, 14)
    t = bars.index.as_unit("s").asi8
    first = np.concatenate([[False], np.diff(t) >= GAP_CLOSURE_S])  # the first bar after a closure
    group = np.cumsum(first)
    ref = pd.Series(np.where(first, _shift(c, 1), np.nan)).ffill().to_numpy()  # the last close before the closure
    pa = pd.Series(np.where(first, _shift(a, 1), np.nan)).ffill().to_numpy()
    gap = pd.Series(np.where(first, o - _shift(c, 1), np.nan)).ffill().to_numpy()
    first_day = pd.Series(np.where(first, bars.index.normalize().asi8, np.nan)).ffill().to_numpy()
    low_since = pd.Series(lo).groupby(group).cummin().to_numpy()
    high_since = pd.Series(h).groupby(group).cummax().to_numpy()
    same_day = bars.index.normalize().asi8 == first_day
    with np.errstate(invalid="ignore"):
        big = (group > 0) & same_day & np.isfinite(pa) & (pa > 0) & (np.abs(gap) >= p.gap_atr * pa)
        sell = big & (gap > 0) & (low_since > ref)  # gapped up and never came back: fade it down
        buy = big & (gap < 0) & (high_since < ref)
        side = np.where(buy, 1, np.where(sell, -1, 0))
        level = np.where(side != 0, c - side * p.stop_gaps * np.abs(gap), np.nan)
    target = np.where(side != 0, ref, np.nan)
    return pd.DataFrame({"atr": a, "side": side, "level": level, "target": target}, index=bars.index)


class LevelCandidate(Candidate):
    """A candidate whose setup names its own stop level and, optionally, its target price."""

    def setups(self, bars: pd.DataFrame) -> pd.DataFrame:
        raise NotImplementedError

    def prepare(self, bars: pd.DataFrame, config, symbol: str) -> pd.DataFrame:
        return self.setups(bars)

    def evaluate_at(self, ctx: dict, i: int, symbol: str, spec, tick, config) -> Decision:
        p = self.p
        s = int(ctx["side"][i])
        if s == 0:
            return Decision(None, "no setup")
        side = Side.BUY if s > 0 else Side.SELL
        entry = tick.ask if s > 0 else tick.bid
        sl = float(ctx["level"][i])
        risk = (entry - sl) * s
        if not risk > 0:
            return Decision(None, "price beyond the stop")
        tp = float(ctx["target"][i])
        if np.isfinite(tp):
            if (tp - entry) * s <= 0 or (tp - entry) * s < p.min_rr * risk:
                return Decision(None, "no room to the target")
        else:
            tp = entry + s * p.rr * risk
        if p.max_spread_stop_frac > 0 and tick.ask - tick.bid > p.max_spread_stop_frac * risk:
            return Decision(None, "spread too wide for the stop")
        bar_open = ctx["index"][i].to_pydatetime()
        close_t = bar_open + self.tf
        expires = self.expiry(close_t)
        if expires <= close_t:
            return Decision(None, "after the time exit")
        entry_r, sl_r, tp_r = spec.round_price(entry), spec.round_price(sl), spec.round_price(tp)
        if (s > 0 and not (sl_r < entry_r < tp_r)) or (s < 0 and not (tp_r < entry_r < sl_r)):
            return Decision(None, "price beyond levels")
        if (s < 0 and sl_r <= tick.ask) or (s > 0 and sl_r >= tick.bid):
            return Decision(None, "SL inside the spread")
        sig = Signal(
            strategy=self.name,
            symbol=symbol,
            side=side,
            entry=entry_r,
            sl=sl_r,
            tp=tp_r,
            reason=f"{self.name} {side.value}",
            bar_time=bar_open,
            expires_at=expires,
            config_version=1,
            timeframe=p.tf,
        )
        return Decision(sig, sig.reason)


class SweepReclaim(LevelCandidate):
    name = "sweep_reclaim"

    def setups(self, bars: pd.DataFrame) -> pd.DataFrame:
        return sweep_setups(bars, self.p)

    def window(self, close_minute: np.ndarray) -> np.ndarray:
        start, end, _ = SWEEP_WINDOWS[self.p.level]
        return (close_minute >= start) & (close_minute <= end)

    def expiry(self, close_t: datetime) -> datetime:
        out = SWEEP_WINDOWS[self.p.level][2]
        return close_t.replace(hour=out // 60, minute=out % 60, second=0, microsecond=0)


class GapFade(LevelCandidate):
    name = "gap_fade"

    def setups(self, bars: pd.DataFrame) -> pd.DataFrame:
        return gap_setups(bars, self.p)

    def window(self, close_minute: np.ndarray) -> np.ndarray:
        return (close_minute >= GAP_WINDOW[0]) & (close_minute <= GAP_WINDOW[1])

    def expiry(self, close_t: datetime) -> datetime:
        day = close_t.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        return day + timedelta(hours=self.p.exit_hour)


# ----------------------------------------------------------------------------- the eighth batch (2026-12-01)
#
# The owner's book ("15 Scalping Strategies", Forex Tester), for a gold scalper that a 20 to 50 USD account can
# trade (PRD 16 B45, fixed there before any run). Eleven of its rules, each as written, buys and sells mirrored,
# decided on closed bars. The book's stops are fixed pips for forex pairs; here every rule's stop is `stop_atr`
# ATR(14) of its own timeframe from the close, and its target the book's take-profit over its stop (BOOK_RR).

BOOK_RR = {
    "ema_stoch": 2.0,  # 1: 5 and 10 pips
    "bb_rsi_stoch": 2.0,  # 3: 10 and 20
    "bb_break": 1.0,  # 4: the book names no stop distance
    "sma_stoch": 1.5,  # 5: 10 and 15
    "ema5_rsi": 0.625,  # 6: 8 and 5
    "ha_ema": 1.2,  # 8: 10 and 12
    "ha_sma": 1.2,  # 9: 10 and 12
    "adx_rsi": 1.5,  # 10: 10 and 15
    "macd_stoch": 1.5,  # 11: 10 and 15
    "macd2": 20.0 / 12.0,  # 12: 12 and 20
    "bb_rsi": 0.5,  # 14: 10 and 5
}
BOOK_NUMBER = dict(zip(BOOK_RR, (1, 3, 4, 5, 6, 8, 9, 10, 11, 12, 14), strict=True))
BOOK_HOLD_MIN = {"M1": 30, "M5": 60}
BOOK_DAY = (7 * 60, 20 * 60)  # hours "day": bars closing after 07:00 and up to 20:00 UTC


@dataclass
class BookParams:
    family: str  # "book_" + the rule
    rule: str
    tf: str = "M5"
    stop_atr: float = 1.0
    hours: str = "all"  # or "day"
    per_day: int = 4
    min_rr: float = 0.0
    max_spread_stop_frac: float = 0.25

    @property
    def rr(self) -> float:
        return BOOK_RR[self.rule]

    def key(self) -> str:
        import json

        return json.dumps(self.__dict__, sort_keys=True)

    def label(self) -> str:
        hours = "every hour" if self.hours == "all" else "07:00-20:00 UTC"
        return f"{self.tf}, stop {self.stop_atr:g} ATR, {hours}"


def sma(x: np.ndarray, n: int) -> np.ndarray:
    return pd.Series(x).rolling(n, min_periods=n).mean().to_numpy()


def stochastic(h: np.ndarray, lo: np.ndarray, c: np.ndarray, k: int = 5, slow: int = 3) -> np.ndarray:
    """The slow %K of Stochastic(k, slow, .): the close's place in the last k bars' range, averaged over `slow`."""
    hh = pd.Series(h).rolling(k, min_periods=k).max().to_numpy()
    ll = pd.Series(lo).rolling(k, min_periods=k).min().to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        raw = np.where(hh > ll, 100.0 * (c - ll) / (hh - ll), 50.0)
    raw = np.where(np.isfinite(hh), raw, np.nan)
    return sma(raw, slow)


def macd_hist(c: np.ndarray, fast: int, slow: int, signal: int) -> np.ndarray:
    line = ema(c, fast) - ema(c, slow)
    sig = pd.Series(line).ewm(span=signal, adjust=False, min_periods=signal).mean().to_numpy()
    return line - sig


def directional(h: np.ndarray, lo: np.ndarray, c: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Wilder's +DI(n) and -DI(n), as `adx` computes them; NaN while warming up."""
    pdi, mdi = np.full(len(c), np.nan), np.full(len(c), np.nan)
    if len(c) < n + 1:
        return pdi, mdi
    up = h[1:] - h[:-1]
    down = lo[:-1] - lo[1:]
    plus_dm = np.where((up > down) & (up > 0), up, 0.0)
    minus_dm = np.where((down > up) & (down > 0), down, 0.0)
    tr = np.maximum.reduce([h[1:] - lo[1:], np.abs(h[1:] - c[:-1]), np.abs(lo[1:] - c[:-1])])
    a, p, m = wilder(tr, n), wilder(plus_dm, n), wilder(minus_dm, n)
    with np.errstate(divide="ignore", invalid="ignore"):
        pdi[1:], mdi[1:] = 100 * p / a, 100 * m / a
    return pdi, mdi


def heiken_ashi(o: np.ndarray, h: np.ndarray, lo: np.ndarray, c: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Heiken Ashi open and close. The open is the middle of the candle before it, from the first bar on."""
    ha_c = (o + h + lo + c) / 4.0
    ha_o = np.empty(len(c))
    prev = (o[0] + c[0]) / 2.0 if len(c) else 0.0
    for i in range(len(c)):
        ha_o[i] = prev
        prev = (prev + ha_c[i]) / 2.0
    return ha_o, ha_c


def _crossed_up(x: np.ndarray, level: float) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        return (_shift(x, 1) < level) & (x >= level)


def _crossed_down(x: np.ndarray, level: float) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        return (_shift(x, 1) > level) & (x <= level)


def _within(flag: np.ndarray, bars_n: int) -> np.ndarray:
    return pd.Series(flag.astype(float)).rolling(bars_n, min_periods=1).max().to_numpy() > 0


def book_sides(rule: str, bars: pd.DataFrame) -> np.ndarray:
    """+1 buy, -1 sell, 0 none for every bar, from bars up to it only."""
    o, h, lo, c = (bars[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    with np.errstate(invalid="ignore"):
        if rule in ("ema_stoch", "sma_stoch", "bb_rsi_stoch", "bb_break", "macd_stoch"):
            k = stochastic(h, lo, c)
        if rule in ("bb_rsi_stoch", "bb_break", "bb_rsi"):
            mid = sma(c, 20)
            sd = pd.Series(c).rolling(20, min_periods=20).std(ddof=0).to_numpy()
            upper, lower = mid + 2.0 * sd, mid - 2.0 * sd
        if rule == "ema_stoch":
            e50, e100 = ema(c, 50), ema(c, 100)
            buy = (e50 > e100) & _within(lo <= e50, 5) & (c > e100) & _crossed_up(k, 20.0)
            sell = (e50 < e100) & _within(h >= e50, 5) & (c < e100) & _crossed_down(k, 80.0)
        elif rule == "bb_rsi_stoch":
            r = rsi(c, 14)
            buy = (c < lower) & (r < 30) & (k < 20)
            sell = (c > upper) & (r > 70) & (k > 80)
        elif rule == "bb_break":
            e200 = ema(c, 200)
            buy = (c > e200) & (k > 80) & (c > upper)
            sell = (c < e200) & (k < 20) & (c < lower)
        elif rule == "sma_stoch":
            s200 = sma(c, 200)
            buy = (c > s200) & _crossed_up(k, 20.0)
            sell = (c < s200) & _crossed_down(k, 80.0)
        elif rule == "ema5_rsi":
            r = rsi(c, 9)
            buy = (o < ema(lo, 5)) & (r < 30)
            sell = (o > ema(h, 5)) & (r > 70)
        elif rule in ("ha_ema", "ha_sma"):
            ha_o, ha_c = heiken_ashi(o, h, lo, c)
            if rule == "ha_ema":
                e20, e50 = ema(c, 20), ema(c, 50)
                up = (e20 > e50) & (c > e20) & (ha_c > ha_o) & (lo >= ha_o)  # no lower shadow
                down = (e20 < e50) & (c < e20) & (ha_c < ha_o) & (h <= ha_o)
                buy, sell = up & ~(_shift(up.astype(float), 1) > 0), down & ~(_shift(down.astype(float), 1) > 0)
            else:
                s144 = sma(c, 144)
                buy = (ha_c > ha_o) & (ha_o < s144) & (ha_c > s144)
                sell = (ha_c < ha_o) & (ha_o > s144) & (ha_c < s144)
        elif rule == "adx_rsi":
            pdi, mdi = directional(h, lo, c, 20)
            strong = adx(h, lo, c, 20) >= 20
            r = rsi(c, 7)
            buy = (pdi > mdi) & strong & _crossed_up(r, 70.0)
            sell = (mdi > pdi) & strong & _crossed_down(r, 30.0)
        elif rule == "macd_stoch":
            m = macd_hist(c, 13, 26, 9)
            m1, m2 = _shift(m, 1), _shift(m, 2)
            buy = (m > 0) & (m1 > 0) & (m2 > 0) & (m > m1) & (m1 <= m2) & _within(k < 20, 3)
            sell = (m < 0) & (m1 < 0) & (m2 < 0) & (m < m1) & (m1 >= m2) & _within(k > 80, 3)
        elif rule == "macd2":
            slow, fast = macd_hist(c, 36, 75, 30), macd_hist(c, 12, 26, 9)
            buy = (slow > 0) & (_shift(fast, 1) <= 0) & (fast > 0)
            sell = (slow < 0) & (_shift(fast, 1) >= 0) & (fast < 0)
        elif rule == "bb_rsi":
            r = rsi(c, 9)
            buy = (lo <= lower) & (c > lower) & (r < 30)
            sell = (h >= upper) & (c < upper) & (r > 70)
        else:
            raise KeyError(rule)
    buy, sell = np.asarray(buy, bool), np.asarray(sell, bool)
    return np.where(buy & ~sell, 1, np.where(sell & ~buy, -1, 0))


def book_setups(bars: pd.DataFrame, p: BookParams) -> pd.DataFrame:
    h, lo, c = (bars[k].to_numpy(float) for k in ("high", "low", "close"))
    a = atr(h, lo, c, 14)
    side = book_sides(p.rule, bars)
    side = np.where(np.isfinite(a) & (a > 0), side, 0)
    level = np.where(side != 0, c - side * p.stop_atr * a, np.nan)
    return pd.DataFrame({"atr": a, "side": side, "level": level, "target": np.nan}, index=bars.index)


class BookScalp(LevelCandidate):
    name = "book_scalp"

    def setups(self, bars: pd.DataFrame) -> pd.DataFrame:
        return book_setups(bars, self.p)

    def window(self, close_minute: np.ndarray) -> np.ndarray:
        if self.p.hours == "all":
            return np.ones(len(close_minute), bool)
        return (close_minute > BOOK_DAY[0]) & (close_minute <= BOOK_DAY[1])

    def expiry(self, close_t: datetime) -> datetime:
        return close_t + timedelta(minutes=BOOK_HOLD_MIN[self.p.tf])


# ----------------------------------------------------------------------------- the tenth batch (2026-12-02)
#
# The owner's fixed-dollar scalper (PRD 16 B49), fixed in the PRD before any run: "collect 1-2 dollars a trade,
# close it and start another real fast, making losses also be max 2 or 1 dollar, especially in New York London
# overlap". At 0.01 lots the stop is 1 or 2 USD and the target 1 or 2 USD, both from the entry price: a stop-out
# loses that amount and a target makes it. The entries are signals already defined: E6's pullback and burst
# (scalp_setups, as E6 takes them) and the book's #12 and #1 (book_sides). In the overlap as E6 has it: bars
# closing after 13:00 and up to 15:45 London on weekdays, out by 16:00 London, and out after 30 minutes on M1 or
# 60 on M5. Up to 20 trades a day, one open at a time; no spread-to-stop cap (the owner's rule has none).

USD_PRICE = {"XAUUSD": 1.0, "BTCUSD": 100.0, "EURUSD": 0.0010}  # the price move that is 1 USD at 0.01 lots
DOLLAR_RULES = ("pullback", "burst", "macd2", "ema_stoch")
DOLLAR_PAIRS = ((1.0, 1.0), (2.0, 2.0), (1.0, 2.0), (2.0, 1.0))  # (stop, target) in USD at 0.01 lots
DOLLAR_HOLD_MIN = {"M1": 30, "M5": 60}


@dataclass
class DollarParams:
    family: str  # "usd_" + the rule
    rule: str
    tf: str = "M1"
    stop_usd: float = 1.0
    target_usd: float = 1.0
    per_day: int = 20

    def key(self) -> str:
        import json

        return json.dumps(self.__dict__, sort_keys=True)

    def label(self) -> str:
        return f"{self.tf}, stop {self.stop_usd:g} USD, target {self.target_usd:g} USD"


def dollar_sides(bars: pd.DataFrame, p: DollarParams, tf_s: int) -> np.ndarray:
    """+1, -1, 0 for every bar, from bars up to that one only: the rule's own signal inside the overlap."""
    overlap = ScalpParams(p.family, tf=p.tf)  # E6's window: 13:00 to 15:45 London, weekdays
    if p.rule in SCALP_RULES:
        e6 = ScalpParams(p.family, rule=p.rule, tf=p.tf)
        return scalp_setups(bars, e6, tf_s)["side"].to_numpy()
    side = book_sides(p.rule, bars)
    return np.where(overlap_window(bars.index + pd.Timedelta(seconds=tf_s), overlap), side, 0)


class DollarScalp(Candidate):
    name = "dollar_scalp"

    def __init__(self, p: DollarParams, symbol: str):
        super().__init__(p)
        self.unit = USD_PRICE[symbol]
        self.window_p = ScalpParams(p.family, tf=p.tf)

    def wanted_mask(self, index: pd.DatetimeIndex, config, symbol: str) -> np.ndarray:
        return overlap_window(index + self.tf, self.window_p)

    def history_bars(self, config, symbol: str) -> int:
        return 600

    def prepare(self, bars: pd.DataFrame, config, symbol: str) -> pd.DataFrame:
        return pd.DataFrame({"side": dollar_sides(bars, self.p, int(self.tf.total_seconds()))}, index=bars.index)

    def evaluate_at(self, ctx: dict, i: int, symbol: str, spec, tick, config) -> Decision:
        p = self.p
        s = int(ctx["side"][i])
        if s == 0:
            return Decision(None, "no setup")
        side = Side.BUY if s > 0 else Side.SELL
        entry = tick.ask if s > 0 else tick.bid
        sl = entry - s * p.stop_usd * self.unit
        tp = entry + s * p.target_usd * self.unit
        close_t = ctx["index"][i].to_pydatetime() + self.tf
        expires = min(london_exit(close_t, self.window_p.exit_time), close_t + timedelta(minutes=DOLLAR_HOLD_MIN[p.tf]))
        if expires <= close_t:
            return Decision(None, "after the time exit")
        entry_r, sl_r, tp_r = spec.round_price(entry), spec.round_price(sl), spec.round_price(tp)
        if (s < 0 and sl_r <= tick.ask) or (s > 0 and sl_r >= tick.bid):
            return Decision(None, "SL inside the spread")
        sig = Signal(
            strategy=self.name,
            symbol=symbol,
            side=side,
            entry=entry_r,
            sl=sl_r,
            tp=tp_r,
            reason=f"{p.rule} {side.value}",
            bar_time=ctx["index"][i].to_pydatetime(),
            expires_at=expires,
            config_version=1,
            timeframe=p.tf,
        )
        return Decision(sig, sig.reason)
