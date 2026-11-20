"""Does closing the whole book at a collective profit or loss improve the owner's results? (owner, 2026-11-20)

    python -m tools.tester.basket replay     # out/basket/report.md

The owner's idea: a cycle starts at the balance; its gain is everything the EA made since then, closed trades and
open ones together. When the gain reaches a target (e.g. +150% of the cycle's start) every trade is closed and a
new cycle starts at the new balance; when it falls to a loss (e.g. -60%) every trade is closed too. A variant
closes only the winning trades at the target.

The trades are the EA's own, from two Strategy Tester runs of the owner's low-balance settings from 100 USD with
the loss limits opened (out/basket/owner-choose, out/basket/owner-holdout; tools.tester.hours.execute). Each
trade is replayed minute by minute on the M1 bars the old bot recorded from the same broker: its open result at
every bar close (sells at the ask), cut there when a rule closes the book, otherwise its own result from the run.
The preset's 60% drawdown limit is applied as the EA applies it: no new trade after it, open trades run on.

What the replay cannot know: trades the EA would have added when a rule freed its caps, and the sizes the EA would
have chosen on a different balance (each trade keeps its volume). Its daily loss limit (40%) is not modelled.
Nothing here changes the EA or a preset.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from tools.pairs import SPECS
from tools.presets import ROOT
from tools.reports import gate

OUT = ROOT / "out" / "basket"
BARS = Path.home() / "Documents/projects/trading_bot/research/data"
START = 100.0
CONTRACT = {"XAUUSD": 100.0, "EURUSD": 100_000.0, "GBPUSD": 100_000.0, "USDJPY": 100_000.0, "BTCUSD": 1.0}
MINUTE = np.int64(60 * 10**9)


@dataclass(frozen=True)
class Rule:
    target_pct: float | None = None  # the cycle's gain that closes the book, % of the cycle's start balance
    stop_pct: float | None = None  # the cycle's loss that closes the book
    winners_only: bool = False  # at the target, close only the trades in profit
    dd_limit_pct: float | None = 60.0  # the preset's drawdown limit: no new trade once reached

    @property
    def label(self) -> str:
        if self.target_pct is None and self.stop_pct is None:
            return "no basket rule (the preset as it is)"
        target = f"+{self.target_pct:g}%" if self.target_pct is not None else "none"
        stop = f"-{self.stop_pct:g}%" if self.stop_pct is not None else "none"
        what = "close winners" if self.winners_only else "close all"
        return f"target {target} ({what}), stop {stop}"


@dataclass
class Book:
    """The trades and, for each, its open result at every bar close (time in ns, money)."""

    trades: pd.DataFrame  # open_ns, close_ns, net, base, ...
    upd_time: np.ndarray
    upd_trade: np.ndarray
    upd_value: np.ndarray


def open_result(side: str, open_price: float, volume: float, base: str, close: np.ndarray, spread: np.ndarray):
    """The trade's result if it were closed at these bar closes: a buy at the bid, a sell at the ask."""
    point = SPECS[base][1]
    if side == "buy":
        move = close - open_price
    else:
        move = open_price - (close + spread * point)
    money = move * volume * CONTRACT[base]
    if base == "USDJPY":  # the profit is in yen
        money = money / close
    return money


def build_book(trades: pd.DataFrame, bars: dict[str, pd.DataFrame]) -> Book:
    """Every trade's open result at each bar that closes while it is open."""
    t = trades.copy().reset_index(drop=True)
    t["open_ns"] = t["open_time_utc"].dt.as_unit("ns").astype("int64")  # pandas may hold us or ms: make it ns
    t["close_ns"] = t["close_time_utc"].dt.as_unit("ns").astype("int64")
    times, ids, values = [], [], []
    for i, row in t.iterrows():
        b = bars[row["base"]]
        start = (row["open_ns"] // MINUTE) * MINUTE
        lo = np.searchsorted(b["ns"], start, side="left")
        hi = np.searchsorted(b["ns"], row["close_ns"] - MINUTE, side="right")
        if hi <= lo:
            continue
        close, spread = b["close"][lo:hi], b["spread"][lo:hi]
        times.append(b["ns"][lo:hi] + MINUTE)
        ids.append(np.full(hi - lo, i))
        values.append(open_result(row["side"], row["open_price"], row["volume"], row["base"], close, spread))
    if times:
        return Book(t, np.concatenate(times), np.concatenate(ids), np.concatenate(values))
    return Book(t, np.array([], dtype=np.int64), np.array([], dtype=int), np.array([], dtype=float))


@dataclass
class Result:
    rule: Rule
    final: float
    lowest: float
    highest: float
    max_dd_pct: float
    targets: int
    stops: int
    cut: int
    traded: int
    switched_off: pd.Timestamp | None
    wiped: bool


def replay(book: Book, rule: Rule, start: float = START) -> Result:
    """Walk through the trades' opens, bar closes and closes in time order, applying the rule at every step."""
    t = book.trades
    n = len(t)
    # events: 0 close, 1 open, 2 bar close (a close and an open at the same instant come before that bar's check)
    ev_time = np.concatenate([t["close_ns"].to_numpy(), t["open_ns"].to_numpy(), book.upd_time])
    ev_kind = np.concatenate([np.zeros(n, int), np.ones(n, int), np.full(len(book.upd_time), 2)])
    ev_trade = np.concatenate([np.arange(n), np.arange(n), book.upd_trade])
    ev_value = np.concatenate([np.zeros(2 * n), book.upd_value])
    order = np.lexsort((ev_kind, ev_time))
    net = t["net"].to_numpy(dtype=float)

    balance = start
    cycle_start = start
    peak = start
    lowest = highest = start
    max_dd = 0.0
    is_open = np.zeros(n, bool)
    done = np.zeros(n, bool)  # closed (by itself or by a rule)
    floating = np.zeros(n)
    float_sum = 0.0
    targets = stops = cut = traded = 0
    off_at: int | None = None
    wiped = False

    for k in order:
        kind, i, when = ev_kind[k], ev_trade[k], ev_time[k]
        if kind == 1:
            if off_at is None and not wiped and not done[i]:
                is_open[i] = True
                floating[i] = 0.0
                traded += 1
            else:
                done[i] = True  # never taken
            continue
        if not is_open[i]:
            continue
        if kind == 0:
            balance += net[i]
            float_sum -= floating[i]
            floating[i] = 0.0
            is_open[i] = False
            done[i] = True
        else:
            float_sum += ev_value[k] - floating[i]
            floating[i] = ev_value[k]
        equity = balance + float_sum
        peak = max(peak, equity)
        dd = (peak - equity) / peak * 100.0 if peak > 0 else 100.0
        max_dd = max(max_dd, dd)
        lowest, highest = min(lowest, equity), max(highest, equity)
        if equity <= 0 and not wiped:
            wiped = True
        if rule.dd_limit_pct is not None and off_at is None and dd >= rule.dd_limit_pct:
            off_at = int(when)
        gain = equity - cycle_start
        hit_target = rule.target_pct is not None and gain >= rule.target_pct / 100.0 * cycle_start
        hit_stop = rule.stop_pct is not None and gain <= -rule.stop_pct / 100.0 * cycle_start
        if hit_target or hit_stop:
            closing = np.flatnonzero(is_open)
            if hit_target and not hit_stop and rule.winners_only:
                closing = closing[floating[closing] > 0]
            for j in closing:
                balance += floating[j]
                float_sum -= floating[j]
                floating[j] = 0.0
                is_open[j] = False
                done[j] = True
            cut += len(closing)
            targets += int(hit_target and not hit_stop)
            stops += int(hit_stop)
            cycle_start = balance
    return Result(
        rule,
        balance,
        lowest,
        highest,
        max_dd,
        targets,
        stops,
        cut,
        traded,
        pd.Timestamp(off_at, tz="UTC") if off_at is not None else None,
        wiped,
    )


# ----------------------------------------------------------------------------- the data


def bars_of(df: pd.DataFrame) -> dict:
    """M1 bars (index: bar open time, UTC) as arrays, times in ns whatever unit the index holds."""
    return {
        "ns": df.index.as_unit("ns").astype("int64").to_numpy(),
        "close": df["close"].to_numpy(dtype=float),
        "spread": df["spread"].to_numpy(dtype=float),
    }


def load_bars(bases: set[str], first: pd.Timestamp, last: pd.Timestamp) -> dict[str, dict]:
    out = {}
    for base in bases:
        df = pd.read_parquet(BARS / base / "M1.parquet", columns=["close", "spread"])
        df = df[(df.index >= first - pd.Timedelta(days=1)) & (df.index <= last + pd.Timedelta(days=1))]
        out[base] = bars_of(df)
    return out


def book_of(run: Path) -> tuple[Book, tuple[float, float]]:
    trades = gate.load_trades(run)
    bars = load_bars(set(trades["base"]), trades["open_time_utc"].min(), trades["close_time_utc"].max())
    return build_book(trades, bars), check_bars(trades, bars)


def check_bars(trades: pd.DataFrame, bars: dict[str, dict]) -> tuple[float, float]:
    """How well the recorded bars match the run's prices: at each entry, the bar price it opened at (the ask for a
    buy) against the run's own entry, in % of the trade's stop distance; the median and the 90th percentile."""
    gaps = []
    for row in trades.itertuples():
        b = bars[row.base]
        k = np.searchsorted(b["ns"], (int(row.open_time_utc.value) // MINUTE) * MINUTE - MINUTE, side="left")
        if k >= len(b["ns"]):
            continue
        price = b["close"][k] + (b["spread"][k] * SPECS[row.base][1] if row.side == "buy" else 0.0)
        stop = abs(row.open_price - row.initial_sl)
        if stop > 0:
            gaps.append(abs(price - row.open_price) / stop * 100)
    return (float(np.median(gaps)), float(np.quantile(gaps, 0.9))) if gaps else (0.0, 0.0)


RULES = [Rule()] + [
    Rule(target, stop, winners)
    for winners in (False, True)
    for target in (5, 10, 20, 30, 50, 100, 120, 150, None)
    for stop in (None, 20, 40, 60)
    if not (target is None and (stop is None or winners))
]


def table(results: list[Result]) -> list[str]:
    lines = [
        "| Rule | End balance | Lowest | Highest | Deepest fall | Targets hit | Stops hit | Trades cut | Trades "
        "| Drawdown limit reached |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        off = f"{r.switched_off:%Y-%m-%d}" if r.switched_off is not None else "no"
        lines.append(
            f"| {r.rule.label} | {r.final:.2f} | {r.lowest:.2f} | {r.highest:.2f} | {r.max_dd_pct:.1f}% | "
            f"{r.targets} | {r.stops} | {r.cut} | {r.traded} | {off}{' (wiped out)' if r.wiped else ''} |"
        )
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["replay"])
    parser.parse_args(argv)
    lines = ["# Closing the book at a collective profit or loss: the replay", "", __doc__.split("\n\n", 2)[2], ""]
    for name, title in (("owner-choose", "Choosing period"), ("owner-holdout", "Holdout")):
        run = OUT / name
        book, (med, p90) = book_of(run)
        results = [replay(book, rule) for rule in RULES]
        first, last = book.trades["open_time_utc"].min(), book.trades["close_time_utc"].max()
        lines += [
            f"## {title}: {first:%Y-%m-%d} to {last:%Y-%m-%d}, {len(book.trades)} trades in the run",
            "",
            f"The recorded bars against the run's entry prices: median gap {med:.0f}% of the stop distance, 90th "
            f"percentile {p90:.0f}%.",
            "",
            *table(results),
            "",
        ]
    (OUT / "report.md").write_text("\n".join(lines) + "\n")
    print(OUT / "report.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
