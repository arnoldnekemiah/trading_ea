"""Run the reference Python engines (the old bot) on bars, bar by bar, with the quote a bar's close stands for.

The reference repo is found from NEKE_REFERENCE_REPO (default ~/Documents/projects/trading_bot). Nothing in it is
changed; its strategy code is imported and called. This gives the "expected decision per closed bar" of PRD 9.1.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

REFERENCE_REPO = Path(os.environ.get("NEKE_REFERENCE_REPO", "~/Documents/projects/trading_bot")).expanduser()

DECISION_COLUMNS = ["time_utc", "signal", "side", "entry", "sl", "tp", "expires_utc", "reason"]


def reference_available() -> bool:
    return (REFERENCE_REPO / "bot" / "strategies" / "session_breakout.py").exists()


def _load():
    if str(REFERENCE_REPO) not in sys.path:
        sys.path.insert(0, str(REFERENCE_REPO))
    from bot.config import StrategyConfig  # noqa: PLC0415
    from bot.domain import SymbolSpec, Tick  # noqa: PLC0415
    from bot.strategies.scalp_breakout import ScalpBreakout  # noqa: PLC0415
    from bot.strategies.session_breakout import SessionBreakout  # noqa: PLC0415
    from bot.strategies.volume_profile import VolumeProfile  # noqa: PLC0415
    from bot.strategies.zones import OrderBlock, SupplyDemand  # noqa: PLC0415

    strategies = {"session_breakout": SessionBreakout, "scalp_breakout": ScalpBreakout, "order_block": OrderBlock,
                  "supply_demand": SupplyDemand, "volume_profile": VolumeProfile}
    return StrategyConfig, SymbolSpec, Tick, strategies


def reference_spec(base: str, digits: int, point: float):
    """A SymbolSpec for the reference: the recorded spec of the symbol when the old repo has one, with the digits
    and point of the bars being compared."""
    _, SymbolSpec, _, _ = _load()
    path = REFERENCE_REPO / "research" / "data" / base / "spec.json"
    if path.exists():
        data = json.loads(path.read_text())
    else:
        data = {
            "name": base,
            "base": base,
            "tick_size": point,
            "tick_value": 1.0,
            "contract_size": 1.0,
            "volume_min": 0.01,
            "volume_max": 100.0,
            "volume_step": 0.01,
            "stops_level": 0,
            "freeze_level": 0,
            "filling_flags": 3,
            "swap_long": 0.0,
            "swap_short": 0.0,
            "swap_mode": 0,
            "swap_rollover3days": 3,
            "currency_profit": base[3:6],
            "currency_margin": base[:3],
        }
    data.update({"digits": digits, "point": point})
    return SymbolSpec(**data)


def clean_params(params: dict) -> dict:
    """The EA's params JSON -> the reference's parameter dict (management is not part of a decision)."""
    return {k: v for k, v in params.items() if k != "management"}


def reference_decisions(
    bars: pd.DataFrame,
    reference: str,
    timeframe: str,
    params: dict,
    base: str,
    digits: int,
    point: float,
    from_utc: int = 0,
    to_utc: int | None = None,
) -> pd.DataFrame:
    """One row per bar whose open time lies in [from_utc, to_utc): what the reference engine decides on it.

    `bars`: bid OHLC + spread (points), UTC DatetimeIndex of open times, ascending. Indicators are computed on all
    the bars given, as the reference's backtester does."""
    StrategyConfig, _, Tick, strategies = _load()
    strategy = strategies[reference]()
    cfg = StrategyConfig(name=reference, magic=1, timeframe=timeframe, symbols=[base], defaults=clean_params(params))
    spec = reference_spec(base, digits, point)
    features = strategy.prepare(bars, cfg, base)
    ctx = strategy.context(bars, features)
    tf = pd.Timedelta(seconds={"M1": 60, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600}[timeframe])
    opens = (bars.index.as_unit("s").asi8).tolist()
    closes = bars["close"].to_numpy(float)
    spreads = bars["spread"].to_numpy(float)
    rows = []
    for i, t in enumerate(opens):
        if t < from_utc or (to_utc is not None and t >= to_utc):
            continue
        bid = float(closes[i])
        ask = spec.round_price(bid + float(spreads[i]) * point)
        at = (bars.index[i] + tf).to_pydatetime()
        d = strategy.evaluate_at(ctx, i, base, spec, Tick(base, at, bid, ask), cfg)
        if d.signal is None:
            rows.append((t, 0, "", float("nan"), float("nan"), float("nan"), 0, d.reason))
        else:
            s = d.signal
            rows.append(
                (
                    t,
                    1,
                    s.side.value,
                    s.entry,
                    s.sl,
                    s.tp,
                    int(s.expires_at.timestamp()) if s.expires_at else 0,
                    d.reason,
                )
            )
    return pd.DataFrame(rows, columns=DECISION_COLUMNS)


def reference_indicators(bars: pd.DataFrame, reference: str, timeframe: str, params: dict, base: str) -> pd.DataFrame:
    """ATR, EMA, higher-timeframe trend, ATR rank and (zones) swings and impulse candidates, per bar."""
    StrategyConfig, _, _, strategies = _load()
    strategy = strategies[reference]()
    cfg = StrategyConfig(name=reference, magic=1, timeframe=timeframe, symbols=[base], defaults=clean_params(params))
    f = strategy.prepare(bars, cfg, base)
    out = pd.DataFrame(
        {
            "time_utc": bars.index.as_unit("s").asi8,
            "atr": f["atr"].to_numpy(float),
            "ema": f["ema"].to_numpy(float),
            "htf": f["htf"].to_numpy(float),
            "atr_pct": f["atr_pct"].to_numpy(float),
        }
    )
    if "swing_high" in f:
        out["swing_high"] = f["swing_high"].to_numpy(float)
        out["swing_low"] = f["swing_low"].to_numpy(float)
        out["impulse"] = f["impulse"].to_numpy(bool).astype(int)
    return out


def load_research_bars(base: str, timeframe: str) -> pd.DataFrame:
    """The old repo's recorded bars (research/data/<base>/M5.parquet); M15 is built from M5 as the lab does."""
    root = REFERENCE_REPO / "research" / "data" / base
    source = "M1" if timeframe == "M1" else "M5"
    df = pd.read_parquet(root / f"{source}.parquet")
    df.index = pd.to_datetime(df.index, utc=True)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    if timeframe in ("M1", "M5"):
        return df
    minutes = {"M15": 15, "M30": 30, "H1": 60}[timeframe]
    out = df.resample(f"{minutes}min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "tick_volume": "sum", "spread": "max"}
    )
    return out.dropna(subset=["open"])


def utc(year: int, month: int, day: int) -> int:
    return int(datetime(year, month, day, tzinfo=UTC).timestamp())
