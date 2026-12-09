"""Find a strategy that holds up across the forex day (owner's request, 2026-11-20), research only.

    python -m tools.research.lab select     # every family, pair and setting on 2023-01-02 to 2025-10-15
    python -m tools.research.lab holdout    # the families that passed: once, on 2025-10-16 to 2026-10-15
    python -m tools.research.lab report     # out/research/report.md

The candidates and their settings are fixed in GRIDS before anything is run (tools/research/strategies.py says
why each family is there). Each (family, pair, setting) is backtested with the old bot's backtester (fills on the
recorded bid/ask, stop and target resolved on M1 bars, slippage, swaps; Exness Standard, no commission) at 0.5%
risk on 10,000 USD, with the EA's spread caps and weekend rule, two trades a pair a day, one open at a time. The
holdout's bars are cut off before the choosing period is run.

Walk-forward: in each 3-month test window from 2024-01 on, each pair trades the setting that made the most R in the
12 months before it; the test windows' trades, put together, are the out-of-sample result. A family passes when
that result, over its pairs together, meets the PRD 9.3 numbers (tools/reports/gate.py): profit factor after
costs >= 1.3, at least 100 trades, t >= 1.64, still profitable with the spread 1.5 times wider, drawdown <= 15%
at 0.5% risk. Then, once: each pair's setting chosen on the 12 months before the holdout must make money on it.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from tools.presets import ROOT
from tools.reports import gate
from tools.research import strategies as st

OUT = ROOT / "out" / "research"
SYMBOLS = ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY"]
IS_START = datetime(2023, 1, 2, tzinfo=UTC)
HOLDOUT_START = datetime(2025, 10, 16, tzinfo=UTC)
HOLDOUT_END = datetime(2026, 10, 15, tzinfo=UTC)
WARMUP_DAYS = 30
TRAIN_MONTHS = 12
MIN_TRAIN_TRADES = 10
EQUITY = 10_000.0
RISK_PCT = 0.5
TRADES_PER_DAY = 2
SLIPPAGE = {"XAUUSD": 30, "EURUSD": 2, "GBPUSD": 3, "USDJPY": 3, "BTCUSD": 300}  # points, the old lab's figures
SPREAD_CAP = {"XAUUSD": 300, "EURUSD": 15, "GBPUSD": 18, "USDJPY": 17, "BTCUSD": 7704}  # the EA's InpMaxSpreadPoints
MIN_OOS_TRADES = gate.GATE_TRADES
FAMILY_SYMBOLS = {
    "us_open_fx": ["EURUSD", "GBPUSD", "USDJPY"],
    "us_open_gold": ["XAUUSD"],
    "scalp_quick": ["XAUUSD", "BTCUSD"],
    "overlap_scalp": ["XAUUSD", "EURUSD", "GBPUSD", "BTCUSD"],  # BTCUSD on the owner's request (PRD 16 B35)
    "scalp_always": ["XAUUSD", "BTCUSD"],  # E6 at every hour (PRD 16 B37)
    "scalp_six": ["XAUUSD", "BTCUSD"],  # the sixth search (PRD 16 B41)
    "spec_normal": ["XAUUSD", "EURUSD", "GBPUSD", "BTCUSD"],  # the owner's dual-mode spec (fifth search)
    "spec_scalp": ["XAUUSD", "EURUSD", "GBPUSD", "BTCUSD"],
    "spec_normal_raw": ["XAUUSD", "EURUSD", "GBPUSD", "BTCUSD"],
    "spec_scalp_raw": ["XAUUSD", "EURUSD", "GBPUSD", "BTCUSD"],
    "sweep_reclaim": ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY", "BTCUSD"],  # the seventh search (PRD 16 B44)
    "gap_fade": ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY"],  # BTCUSD never closes for a weekend
}
# The setting each owner-built family runs in the EA (GRIDS index): with --owner-build the holdout runs this one on
# every symbol, the one the EA trades, rather than a setting chosen per symbol
OWNER_SETTING = {"overlap_scalp": 1, "scalp_always": 0}
# Families also judged on the cheaper Exness account types: the old lab's figures (research/evidence.py
# COST_SCENARIOS: Raw spread 0.4x Standard's and 7 USD a lot round trip; Zero 0.2x and 11 USD). The same trades,
# re-priced; the walk-forward chooses on each account type's own costs.
PRICED = {
    "scalp_quick",
    "overlap_scalp",
    "scalp_always",
    "scalp_six",
    "spec_normal",
    "spec_scalp",
    "spec_normal_raw",
    "spec_scalp_raw",
}


def symbols_of(family: str) -> list[str]:
    return FAMILY_SYMBOLS.get(family, SYMBOLS)


def trail() -> st.Management:
    return st.Management(trail_atr_mult=3.0, trail_after_r=1.0)


GRIDS: dict[str, list] = {
    "donchian": [
        st.Params(
            "donchian",
            tf=tf,
            n=n,
            sl_atr=k,
            target=t,
            rr=3.0,
            max_hold_h=120.0 if t == "rr" else 240.0,
            management=trail() if t == "trail" else None,
        )
        for tf in ("H1", "H4")
        for n in (20, 50)
        for k in (2.0, 3.0)
        for t in ("rr", "trail")
    ],
    "pullback": [
        st.Params("pullback", tf="H1", lo=lo, sl_atr=k, rr=rr, max_hold_h=48.0)
        for lo in (30.0, 35.0)
        for k in (1.5, 2.5)
        for rr in (2.0, 3.0)
    ],
    "asian_fade": [
        st.Params("asian_fade", tf="M15", band_k=b, sl_atr=k, target=t, rr=1.0)
        for b in (2.0, 2.5)
        for k in (1.0, 1.5)
        for t in ("mid", "rr")
    ],
    "pdh_break": [
        st.Params("pdh_break", tf="M15", buffer_atr=b, sl_atr=k, rr=rr)
        for b in (0.0, 0.25)
        for k in (1.5, 3.0)
        for rr in (1.5, 2.5)
    ],
    # the second batch (2026-11-20): the reference's own US-open breakout, see tools/research/strategies.py
    "us_open_fx": [
        st.RefParams("us_open_fx", sl=sl, rr=rr) for sl in ("range_opposite", "range_mid") for rr in (1.5, 2.0, 3.0)
    ],
    "us_open_gold": [st.RefParams("us_open_gold", rr=rr, per_day=n) for rr in (2.0, st.NO_TARGET) for n in (1, 2)],
    # the third batch (2026-11-21): a scalping mode, the same breakout with a quick exit
    "scalp_quick": [st.RefParams("scalp_quick", rr=rr, hold_min=m) for rr in (1.0, 1.5) for m in (30, 60)],
    # the fourth batch (2026-11-21): the owner's overlap scalper (engine E6, owner build only)
    "overlap_scalp": [
        st.ScalpParams("overlap_scalp", rule=r, rr=rr, hold_min=m)
        for r in st.SCALP_RULES
        for rr in (1.0, 1.5)
        for m in (30, 60)
    ],
    # E6 at every hour, the owner's choice of 2026-11-22 (PRD 16 B37): the EA's setting only, measured before the build
    "scalp_always": [st.ScalpParams("scalp_always", rule="pullback", rr=1.0, hold_min=60, hours="always")],
    # the fifth batch (2026-11-21): the owner's dual-mode spec, research only (docs/strategy-search.md)
    "spec_normal": [
        st.SpecParams("spec_normal", tf=tf, rr=rr, management=st.Management(breakeven_at_r=1.0, trail_atr_mult=2.0))
        for tf in ("M15", "H1")
        for rr in (2.5, st.NO_TARGET)
    ],
    "spec_scalp": [
        st.SpecParams("spec_scalp", tf="M5", rr=1.3, regime_filter=f, hours=h, per_day=4)
        for f in (True, False)
        for h in ("spec", "overlap")
    ],
}
# the sixth batch (2026-11-27, PRD 16 B41): can filters, hours or exits improve E6's pullback rule? Fixed in
# docs/strategy-search.md before any run. The first setting is the rule as shipped (GRIDS["overlap_scalp"][1])
SIX_WINDOWS = ((13 * 60, 15 * 60 + 45, 16 * 60), (13 * 60, 19 * 60 + 45, 20 * 60), (8 * 60, 15 * 60 + 45, 16 * 60))
SIX_BANDS = ((False, 0.0), (True, 50.0), (True, 70.0))
SIX_EXITS = (
    (1.0, 60, None),
    (1.5, 60, None),
    (1.5, 120, None),
    (2.0, 120, None),
    (2.0, 120, {"breakeven_at_r": 1.0}),
    (2.0, 120, {"trail_atr_mult": 2.0, "trail_after_r": 1.0}),
)
SIX_STOPS = ((0.2, 0.5), (0.5, 1.0))
GRIDS["scalp_six"] = [
    st.ScalpParams(
        "scalp_six",
        rule="pullback",
        session_start=w[0],
        entry_end=w[1],
        exit_time=w[2],
        htf=h,
        vol_band=band[0],
        vol_min_pct=band[1],
        rr=x[0],
        hold_min=x[1],
        management=st.Management(**x[2]) if x[2] else None,
        sl_buffer_atr=stop[0],
        min_stop_atr=stop[1],
    )
    for w in SIX_WINDOWS
    for h in (0, 1)
    for band in SIX_BANDS
    for x in SIX_EXITS
    for stop in SIX_STOPS
]
# the seventh batch (2026-11-30, PRD 16 B44): two families never tested, fixed there before any run
GRIDS["sweep_reclaim"] = [
    st.SweepParams(level=lv, bars=n, buffer_atr=b, target=t[0], rr=t[1])
    for lv in ("pdh", "asian")
    for n in (1, 3)
    for b in (0.1, 0.3)
    for t in (("rr", 1.5), ("rr", 2.5), ("mid", 0.0))
]
GRIDS["gap_fade"] = [
    st.GapParams(gap_atr=g, stop_gaps=k, exit_hour=x) for g in (1.0, 2.0, 4.0) for k in (1.0, 2.0) for x in (8, 20)
]
# the eighth batch (2026-12-01, PRD 16 B45): eleven rules of the owner's book and E6's own rule on M1, on E6's two
# symbols (gold first; BTCUSD added by the owner the same day, before any result was read)
BOOK_SYMBOLS = ["XAUUSD", "BTCUSD"]
BOOK_FAMILIES = [f"book_{rule}" for rule in st.BOOK_RR]
for _rule in st.BOOK_RR:
    GRIDS[f"book_{_rule}"] = [
        st.BookParams(f"book_{_rule}", _rule, tf=tf, stop_atr=k, hours=hrs)
        for tf in ("M1", "M5")
        for k in (1.0, 2.0)
        for hrs in ("all", "day")
    ]
    FAMILY_SYMBOLS[f"book_{_rule}"] = BOOK_SYMBOLS
# The ninth search (2026-12-02, PRD 16 B47), fixed in the PRD before any run. T: the channel breakout on daily
# bars, on the five symbols, 4 settings. Sized on 1,000,000 so that no trade falls below the smallest lot (a
# daily stop on gold is 80 to 150 USD an ounce; R is what is measured); the setting is chosen for the five
# symbols together (`trend_results`): one symbol has too few trades in 12 months for the lab's own choice.
TREND_SYMBOLS = ["XAUUSD", "BTCUSD", "EURUSD", "GBPUSD", "USDJPY"]
TREND_HOLD_DAYS = 90
GRIDS["trend_d1"] = [
    st.Params(
        "trend_d1",
        tf="D1",
        n=n,
        sl_atr=k,
        target="trail",
        rr=10.0,
        max_hold_h=24.0 * TREND_HOLD_DAYS,
        management=st.Management(trail_atr_mult=k),
    )
    for n in (20, 55)
    for k in (2.0, 3.0)
]
FAMILY_SYMBOLS["trend_d1"] = TREND_SYMBOLS
FAMILY_EQUITY = {"trend_d1": 1_000_000.0}
HOLDS_OVER_ROLLOVER = {"trend_d1"}  # BTCUSD too: its swap is paid and counted (every other family is refused it)

# The tenth search (2026-12-02, PRD 16 B49), fixed in the PRD before any run: the owner's fixed-dollar scalper in
# the London-New York overlap. Four entry rules, M1 and M5, four pairs of stop and target: 8 settings a rule, on
# gold, BTCUSD and EURUSD.
DOLLAR_SYMBOLS = ["XAUUSD", "BTCUSD", "EURUSD"]
DOLLAR_FAMILIES = [f"usd_{rule}" for rule in st.DOLLAR_RULES]
for _rule in st.DOLLAR_RULES:
    GRIDS[f"usd_{_rule}"] = [
        st.DollarParams(f"usd_{_rule}", _rule, tf=tf, stop_usd=stop, target_usd=target)
        for tf in ("M1", "M5")
        for stop, target in st.DOLLAR_PAIRS
    ]
    FAMILY_SYMBOLS[f"usd_{_rule}"] = DOLLAR_SYMBOLS

GRIDS["scalp_m1"] = [
    st.ScalpParams("scalp_m1", rule="pullback", tf="M1", rr=1.0, hold_min=m, hours="always") for m in (20, 60)
]
FAMILY_SYMBOLS["scalp_m1"] = BOOK_SYMBOLS
# the same with the spread rule at Raw spreads (0.4 x Standard): to be read on Raw pricing
for _f in ("spec_normal", "spec_scalp"):
    GRIDS[f"{_f}_raw"] = [dataclasses.replace(p, family=f"{_f}_raw", spread_scale=0.4) for p in GRIDS[_f]]


# ----------------------------------------------------------------------------- one backtest

_CACHE: dict = {}


def closing_spread(m1: pd.DataFrame, days: pd.DatetimeIndex) -> np.ndarray:
    """The spread of each UTC day's last recorded minute. A resampled bar carries the widest spread inside it, and
    a decision at its close is priced with that: right for an M5 bar, wrong for a day, whose widest spread is the
    rollover's (on forex above the EA's spread cap, so that every entry was refused: PRD 16 B47)."""
    last = m1["spread"].groupby(m1.index.floor("D")).last()
    return last.reindex(days).to_numpy(float)


def _data(symbol: str, tf: str, first: datetime | None, last: datetime):
    from bot.synthetic import resample  # noqa: PLC0415
    from research.backtest.engine import SymbolData  # noqa: PLC0415
    from research.data_io import load_bars, load_spec  # noqa: PLC0415

    key = (symbol, tf, first, last)
    if key not in _CACHE:
        if (symbol, "recorded M1", first, last) not in _CACHE:
            m1 = load_bars(symbol, "M1")
            m1 = m1[m1.index < pd.Timestamp(last)]  # nothing after the period is ever loaded
            if first is not None:
                m1 = m1[m1.index >= pd.Timestamp(first)]
            _CACHE[(symbol, "recorded M1", first, last)] = m1
        m1 = _CACHE[(symbol, "recorded M1", first, last)]
        bars = resample(m1, st.TF_SECONDS[tf])
        if tf == "D1":
            bars = bars.assign(spread=closing_spread(m1, bars.index))
        _CACHE[key] = (SymbolData(bars, m1), load_spec(symbol))
    return _CACHE[key]


def risk_config(symbol: str, per_day: int = TRADES_PER_DAY, over_rollover: bool = False):
    from bot.config import RiskConfig, load_risk_config  # noqa: PLC0415
    from research.backtest.engine import research_risk_config  # noqa: PLC0415

    data = research_risk_config(load_risk_config(), RISK_PCT, [symbol], per_day).model_dump()
    data["symbols"][symbol]["max_spread_points"] = SPREAD_CAP[symbol]
    if over_rollover:  # B47: a trade held for days pays the swap instead of being refused for it
        data["crypto_block_over_rollover"] = False
    return RiskConfig.model_validate(data)


def backtest(p, symbol: str, start: datetime, end: datetime, data_from: datetime | None) -> pd.DataFrame:
    from research.backtest.costs import CostModel  # noqa: PLC0415
    from research.backtest.engine import Backtester  # noqa: PLC0415

    data, spec = _data(symbol, p.tf, data_from, end)
    costs = CostModel(commission_per_lot_side=0.0, slippage_points=SLIPPAGE[symbol], rollover_utc="21:00")
    strategy, config = st.build(p, symbol)
    family = getattr(p, "family", "")
    risk = risk_config(symbol, getattr(p, "per_day", TRADES_PER_DAY), family in HOLDS_OVER_ROLLOVER)
    bt = Backtester(strategy, config, risk, {symbol: spec}, costs, FAMILY_EQUITY.get(family, EQUITY))
    res = bt.run({symbol: data}, start=start, end=end)
    t = res.trades.copy()
    if t.empty:
        return t
    risk = (t["open_price"] - t["sl"]).abs() / spec.tick_size * spec.tick_value * t["volume"]
    t["net"] = t["profit"] + t["commission"] + t["swap"]
    t["r_net"] = t["net"] / risk  # R after every cost, swaps included
    t["stop_dist"] = (t["open_price"] - t["sl"]).abs()
    t["point"] = spec.point
    t["risk_money"] = risk
    t["lot_price"] = spec.tick_size / spec.tick_value  # the price distance that costs 1 USD on one lot
    t["symbol"] = symbol
    t["key"] = p.key()
    return t


def _task(args) -> pd.DataFrame:
    family, symbol, i, period = args
    p = GRIDS[family][i]
    if period == "choose":
        start = datetime.fromtimestamp(IS_START.timestamp() + WARMUP_DAYS * 86400, UTC)
        return backtest(p, symbol, start, HOLDOUT_START, None)
    return backtest(
        p, symbol, HOLDOUT_START, HOLDOUT_END, datetime.fromtimestamp(HOLDOUT_START.timestamp() - 120 * 86400, UTC)
    )


# ----------------------------------------------------------------------------- walk-forward and the gate


def fold_windows() -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    from research.evidence import fold_windows as fw  # noqa: PLC0415

    return fw(IS_START, HOLDOUT_START, TRAIN_MONTHS, 3)


def pick(trades: pd.DataFrame, a: pd.Timestamp, b: pd.Timestamp) -> str | None:
    """The setting with the most R after costs in [a, b), among those with enough trades there."""
    t = trades[(trades["open_time"] >= a) & (trades["open_time"] < b)]
    if t.empty:
        return None
    g = t.groupby("key")["r_net"].agg(["sum", "size"])
    g = g[g["size"] >= MIN_TRAIN_TRADES]
    return None if g.empty else str(g["sum"].idxmax())


def walk_forward(trades: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for a, b in fold_windows():
        key = pick(trades, a - pd.DateOffset(months=TRAIN_MONTHS), a)
        if key is None:
            continue
        t = trades[(trades["key"] == key) & (trades["open_time"] >= a) & (trades["open_time"] < b)]
        parts.append(t.assign(fold=str(a.date())))
    return pd.concat(parts) if parts else trades.iloc[0:0]


def cost_scenarios() -> dict[str, dict[str, float]]:
    from research.evidence import COST_SCENARIOS  # noqa: PLC0415

    return COST_SCENARIOS


def priced(t: pd.DataFrame, spread_x: float, commission_rt: float) -> pd.DataFrame:
    """The same trades on a cheaper account type: the spread `spread_x` times the recorded one (paid once a round
    trip, as research.evidence.cost_scenario_r prices it) plus `commission_rt` USD a lot for the round trip. Each
    trade's R and money result change; its spread at entry is scaled too, so the 1.5x-spread check reads the
    account's own spread."""
    if t.empty:
        return t
    out = t.copy()
    spread_price = out["spread_at_entry"].astype(float) * out["point"]
    commission_price = commission_rt * out["lot_price"]
    out["r_net"] = out["r_net"] + ((1.0 - spread_x) * spread_price - commission_price) / out["stop_dist"]
    out["net"] = out["r_net"] * out["risk_money"]
    out["spread_at_entry"] = out["spread_at_entry"].astype(float) * spread_x
    return out


def stressed(t: pd.DataFrame) -> pd.Series:
    extra = (gate.SPREAD_STRESS - 1.0) * t["spread_at_entry"].astype(float) * t["point"]
    return t["r_net"] - extra / t["stop_dist"].where(t["stop_dist"] > 0)


def score(t: pd.DataFrame) -> dict:
    if t.empty:
        return {"trades": 0, "pf": 0.0, "avg_r": 0.0, "sum_r": 0.0, "t": 0.0, "stressed_r": 0.0, "dd": 0.0, "win": 0.0}
    t = t.sort_values("close_time")
    r = t["r_net"].astype(float)
    return {
        "trades": int(len(t)),
        "pf": gate.profit_factor(t["net"].astype(float)),
        "avg_r": float(r.mean()),
        "sum_r": float(r.sum()),
        "t": gate.t_statistic(r),
        "stressed_r": float(stressed(t).sum()),
        "dd": gate.max_drawdown_pct(r),
        "win": float((r > 0).mean()),
    }


def fails(s: dict) -> list[str]:
    out = []
    if s["trades"] < MIN_OOS_TRADES:
        out.append(f"{s['trades']} trades (< {MIN_OOS_TRADES})")
    if s["pf"] < gate.GATE_PROFIT_FACTOR:
        out.append(f"profit factor {s['pf']:.2f}")
    if s["t"] < gate.GATE_T_STAT:
        out.append(f"t {s['t']:.2f}")
    if s["stressed_r"] <= 0:
        out.append(f"{s['stressed_r']:+.1f}R at 1.5x spread")
    if s["dd"] > gate.GATE_MAX_DRAWDOWN_PCT:
        out.append(f"drawdown {s['dd']:.1f}%")
    return out


# ----------------------------------------------------------------------------- stages


def run_all(
    period: str, families: list[str], workers: int, only: list[str] | None = None, resume: bool = False
) -> None:
    """Every setting of every family on its symbols. A family-symbol's file is written as soon as its last setting
    is in, so a run that is stopped keeps what it finished; `resume` then skips the files that are there."""
    folder = OUT / period
    folder.mkdir(parents=True, exist_ok=True)
    tasks = [
        (f, s, i, period)
        for f in families
        for s in symbols_of(f)
        if not only or s in only
        if not (resume and (folder / f"{f}-{s}.parquet").exists())
        for i in range(len(GRIDS[f]))
    ]
    parts: list[pd.DataFrame] = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for n, ((f, s, i, _), t) in enumerate(zip(tasks, pool.map(_task, tasks, chunksize=1), strict=True), 1):
            parts.append(t)
            print(f"{n:4d}/{len(tasks)} {f:10s} {s} #{i:2d} {len(t):5d} trades", flush=True)
            if i == len(GRIDS[f]) - 1:  # the results come in the order of the tasks
                df = pd.concat([p for p in parts if not p.empty]) if any(not p.empty for p in parts) else pd.DataFrame()
                df.to_parquet(folder / f"{f}-{s}.parquet")
                parts = []


def load(period: str, family: str, symbol: str) -> pd.DataFrame:
    path = OUT / period / f"{family}-{symbol}.parquet"
    return pd.read_parquet(path) if path.exists() else pd.DataFrame()


def trend_label(p) -> str:
    return f"N {p.n}, stop and trail {p.sl_atr:g} ATR"


def trend_results(period: str = "choose") -> dict:
    """T of the ninth search (PRD 16 B47). One symbol has too few trades in 12 months for `pick`, so the setting is
    chosen for the five symbols together: in each window, the one with the most R over the 12 months before, all
    symbols pooled. Returns the pooled walk-forward score, the same trades by symbol, what each window chose, and
    every setting over the whole period (in sample)."""
    family = "trend_d1"
    parts = [load(period, family, s) for s in symbols_of(family)]
    parts = [t for t in parts if not t.empty]
    if not parts:
        return {}
    pooled = pd.concat(parts)
    w = walk_forward(pooled)
    label = {p.key(): trend_label(p) for p in GRIDS[family]}
    return {
        "pooled": score(w),
        "fails": fails(score(w)),
        "per_symbol": {s: score(w[w["symbol"] == s]) for s in symbols_of(family)},
        "chosen": {} if w.empty else {f: label[k] for f, k in w.groupby("fold")["key"].first().items()},
        "whole": {label[p.key()]: score(pooled[pooled["key"] == p.key()]) for p in GRIDS[family]},
        "whole_per_symbol": {
            s: {label[p.key()]: score(t[t["key"] == p.key()]) for p in GRIDS[family]}
            for s, t in pooled.groupby("symbol")
        },
        "hold_days": float((w["close_time"] - w["open_time"]).dt.total_seconds().median() / 86400) if len(w) else 0.0,
        "swap_r": float((w["swap"] / w["risk_money"]).sum()) if len(w) else 0.0,
    }


def dollars(t: pd.DataFrame, symbol: str) -> dict:
    """What a set of the tenth search's trades made at 0.01 lots, in USD: a trade's R times what its stop cost."""
    if t.empty:
        return dict.fromkeys(("trades", "days", "per_day", "usd", "usd_trade", "usd_month", "worst_day"), 0.0)
    usd = t["r_net"] * t["stop_dist"] / st.USD_PRICE[symbol]
    day = t["open_time"].dt.floor("D")
    months = max((t["open_time"].max() - t["open_time"].min()).days / 30.44, 1.0)
    return {
        "trades": int(len(t)),
        "days": int(day.nunique()),
        "per_day": float(len(t) / day.nunique()),
        "usd": float(usd.sum()),
        "usd_trade": float(usd.mean()),
        "usd_month": float(usd.sum() / months),
        "worst_day": float(usd.groupby(day).sum().min()),
    }


def dollar_results(period: str = "choose") -> dict:
    """The tenth search (PRD 16 B49), a symbol at a time: each rule's walk-forward score and what it made in USD
    at 0.01 lots, and every setting over the whole period (in sample)."""
    out: dict = {}
    for symbol in DOLLAR_SYMBOLS:
        rules = {}
        for family in DOLLAR_FAMILIES:
            t = load(period, family, symbol)
            if t.empty:
                continue
            w = walk_forward(t)
            rules[family] = {
                "score": score(w),
                "usd": dollars(w, symbol),
                "chosen": {} if w.empty else {f: json.loads(k) for f, k in w.groupby("fold")["key"].first().items()},
                "whole": {
                    p.label(): {"score": score(x), "usd": dollars(x, symbol)}
                    for p in GRIDS[family]
                    for x in [t[t["key"] == p.key()]]
                },
            }
        out[symbol] = rules
    return out


def chosen_for_holdout(family: str, symbol: str) -> int | None:
    trades = load("choose", family, symbol)
    if trades.empty:
        return None
    a = pd.Timestamp(HOLDOUT_START)
    key = pick(trades, a - pd.DateOffset(months=TRAIN_MONTHS), a)
    return None if key is None else next(i for i, p in enumerate(GRIDS[family]) if p.key() == key)


def select_results() -> dict:
    out = {}
    for f, grid in GRIDS.items():
        oos = []
        per = {}
        whole = {}
        for s in symbols_of(f):
            t = load("choose", f, s)
            if t.empty:
                continue
            w = walk_forward(t)
            per[s] = score(w)
            oos.append(w)
            # each setting on the whole choosing period
            if hasattr(grid[0], "label"):
                whole[s] = {p.label(): score(t[t["key"] == p.key()]) for p in grid}
        pooled = pd.concat(oos) if oos else pd.DataFrame()
        s = score(pooled)
        hours = pooled["open_time"].dt.hour.value_counts().sort_index().to_dict() if len(pooled) else {}
        accounts = {}
        if f in PRICED:
            for name, sc in cost_scenarios().items():
                loaded = {x: load("choose", f, x) for x in symbols_of(f)}
                parts = {x: walk_forward(priced(t, **sc)) for x, t in loaded.items() if not t.empty}
                parts = {x: w for x, w in parts.items() if len(w)}
                both = pd.concat(parts.values()) if parts else pd.DataFrame()
                sa = score(both)
                accounts[name] = {
                    "pooled": sa,
                    "fails": fails(sa),
                    "per_symbol": {x: score(w) for x, w in parts.items()},
                }
        out[f] = {
            "pooled": s,
            "fails": fails(s),
            "per_symbol": per,
            "hours": hours,
            "settings": len(grid),
            "whole": whole,
            "accounts": accounts,
        }
    return out


def fmt(s: dict) -> str:
    pf = "inf" if math.isinf(s["pf"]) else f"{s['pf']:.2f}"
    return (
        f"{s['trades']} | {s['win'] * 100:.0f}% | {pf} | {s['avg_r']:+.3f} | {s['sum_r']:+.1f} | {s['t']:.2f} | "
        f"{s['stressed_r']:+.1f} | {s['dd']:.1f}%"
    )


HEAD = [
    "| | Trades | Win | PF | Avg R | Total R | t | R at 1.5x spread | Drawdown |",
    "|---|---|---|---|---|---|---|---|---|",
]


def report() -> str:
    res = select_results()
    lines = ["# Strategies for more of the forex day: walk-forward and holdout", "", __doc__.split("\n\n", 2)[2], ""]
    lines += ["## Walk-forward (out of sample, 2024-01 to 2025-10)", ""]
    for f, r in res.items():
        verdict = "**passes**" if not r["fails"] else "fails: " + "; ".join(r["fails"])
        lines += [
            f"### {f} ({r['settings']} settings per pair): {verdict}",
            "",
            *HEAD,
            f"| all its pairs | {fmt(r['pooled'])} |",
        ]
        lines += [f"| {s} | {fmt(v)} |" for s, v in r["per_symbol"].items()]
        if r["hours"]:
            lines += ["", "Entries by UTC hour: " + ", ".join(f"{h:02d}h {n}" for h, n in r["hours"].items())]
        for name, a in r.get("accounts", {}).items():
            verdict_a = "**passes**" if not a["fails"] else "fails: " + "; ".join(a["fails"])
            lines += ["", f"On an Exness {name.title()} account (re-priced, chosen on its own costs): {verdict_a}", ""]
            lines += HEAD
            lines += [f"| all its pairs | {fmt(a['pooled'])} |"]
            lines += [f"| {x} | {fmt(v)} |" for x, v in a["per_symbol"].items()]
        if r["whole"]:
            lines += ["", "Each setting on the whole choosing period (in sample: to read, not to choose from):", ""]
            lines += HEAD
            for s, per in r["whole"].items():
                rows = list(per.items())
                if len(rows) > 24:  # a long grid: the rule as first listed, then its best and worst by total R
                    ranked = sorted(rows[1:], key=lambda kv: kv[1]["sum_r"], reverse=True)
                    rows = [rows[0], *ranked[:10], *ranked[-3:]]
                    note = f"({len(per)} settings; the first, the 10 best and the 3 worst follow)"
                    lines += [f"| {s}: {note} | | | | | | | | |"]
                lines += [f"| {s}: {k} | {fmt(v)} |" for k, v in rows]
        lines.append("")
    held = [f for f in GRIDS if any((OUT / "holdout" / f"{f}-{s}.parquet").exists() for s in symbols_of(f))]
    lines += ["## Holdout (2025-10-16 to 2026-10-15, run once)", ""]
    if not held:
        lines += [
            "Not run: no family passed the walk-forward."
            if not any(not r["fails"] for r in res.values())
            else "Not run yet.",
            "",
        ]
    for f in held:
        parts = []
        lines += [f"### {f}", ""]
        if res[f]["fails"]:
            lines += [
                "Run once although it failed the walk-forward: the owner builds it anyway (PRD 16 B34). "
                + (
                    f"Only the setting the EA trades ({GRIDS[f][OWNER_SETTING[f]].label()}) is run, on every symbol."
                    if f in OWNER_SETTING
                    else "Only the setting the walk-forward chose last (the 12 months before the holdout) is run."
                ),
                "",
            ]
        lines += HEAD
        for s in symbols_of(f):
            i = OWNER_SETTING[f] if res[f]["fails"] and f in OWNER_SETTING else chosen_for_holdout(f, s)
            t = load("holdout", f, s)
            if i is None or t.empty:
                continue
            t = t[t["key"] == GRIDS[f][i].key()]
            parts.append(t)
            lines.append(f"| {s} | {fmt(score(t))} |")
        pooled = pd.concat(parts) if parts else pd.DataFrame()
        sc = score(pooled)
        lines += [
            f"| all its pairs | {fmt(sc)} |",
            "",
            f"Holdout: {'**profitable**' if sc['trades'] and pooled['net'].sum() > 0 else 'not profitable'}.",
            "",
        ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["select", "holdout", "report"])
    parser.add_argument("--family", action="append", default=[])
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument(
        "--owner-build",
        action="store_true",
        help="holdout: run it once for the named --family although it did not pass, because the owner builds it "
        "anyway (PRD 16 B34); the report says so",
    )
    parser.add_argument(
        "--symbol", action="append", default=[], help="only these symbols (the other symbols' results are kept)"
    )
    parser.add_argument(
        "--resume", action="store_true", help="select: skip the family-symbol pairs whose results are already saved"
    )
    args = parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if args.stage == "select":
        run_all("choose", args.family or list(GRIDS), args.workers, args.symbol, args.resume)
    elif args.stage == "holdout":
        res = select_results()
        passed = [f for f, r in res.items() if not r["fails"] and (not args.family or f in args.family)]
        if args.owner_build:
            passed = list(args.family)
        if not passed:
            print("no family passed the walk-forward: the holdout stays untouched")
            return 0
        for f in passed:  # only the setting chosen for each pair is run
            for s in symbols_of(f):
                if args.symbol and s not in args.symbol:
                    continue
                i = OWNER_SETTING.get(f) if args.owner_build else chosen_for_holdout(f, s)
                if i is not None:
                    t = _task((f, s, i, "holdout"))
                    (OUT / "holdout").mkdir(parents=True, exist_ok=True)
                    t.to_parquet(OUT / "holdout" / f"{f}-{s}.parquet")
                    print(f"holdout {f} {s}: {len(t)} trades", flush=True)
    (OUT / "report.md").write_text(report())
    (OUT / "results.json").write_text(json.dumps(select_results(), indent=1, default=str))
    print(OUT / "report.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
