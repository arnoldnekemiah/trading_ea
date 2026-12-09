"""What a bigger lot does to the EURUSD trades we already have (2026-12-03, PRD section 16 B52, part 1)

    python -m tools.tester.lots [--leverage 2000]      # out/lots/report.md

On 2026-12-03 the owner traded EURUSD by hand at 0.5 and 1 lot on a demo account of about 100 USD, and asked for
the EA's strategies to be tested on EURUSD "with bigger lot sizes". A lot multiplies the result of a trade; it does
not change which trades are taken. So no backtest is run again: this reads the EURUSD trades that were already made
and walks an account through them at each size.

  the trades   E1L, E2 and E3 on EURUSD in the hours study's Strategy Tester journals (out/hours, both periods),
               and E6's own setting in the research lab (out/research, the choosing period)
  fixed lots   0.01, 0.05, 0.1, 0.5, 1 and 2, from 100, 1,000 and 10,000 USD
  a risk %     0.5, 2, 5, 10 and 20% of the balance a trade, with the lot step and the smallest lot as the EA
               applies them (what `RiskPerTradeBySymbol` does, PRD section 16 B51), without the loss limits

A trade ends the account when its worst open loss reaches the balance. A trade is not opened when its margin is
above the balance. Trades are taken one after another: where two engines held a trade at the same time, the real
account was a little worse off than this says. The Strategy Tester, with margin, the loss limits and every trade
as it overlapped, is the second part (`tools/tester/eurusd.py`).
"""

from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

from tools.mirror import risk as rk
from tools.presets import ROOT
from tools.reports import gate
from tools.tester import basket, hours

OUT = ROOT / "out" / "lots"
LAB_SCALPER = ROOT / "out" / "research" / "choose" / "overlap_scalp-EURUSD.parquet"
PIP = 0.0001
PIP_USD = 10.0  # one pip of EURUSD on 1.00 lot, in USD (the contract is 100,000 EUR)
CONTRACT = 100_000.0
LOTS = (0.01, 0.05, 0.1, 0.5, 1.0, 2.0)
BALANCES = (100.0, 1_000.0, 10_000.0)
RISKS = (0.5, 2.0, 5.0, 10.0, 20.0)
FALLS = (60.0, 30.0)
LEVERAGE = 2000  # the owner's demo held 2 lots on about 103 USD: its leverage is at least this
MIN_LOT_CAP = 10.0  # the low-balance preset's MinLotMaxRiskPct
ENGINES = {"E1L": "e1l", "E2": "e2", "E3": "e3"}
PERIODS = {"choose": "select", "holdout": "holdout"}
PERIOD_NAMES = {"choose": "choosing, 2023-01 to 2025-10", "holdout": "holdout, 2025-10 to 2026-11"}
SCALPER = {"rule": "pullback", "rr": 1.0, "hold_min": 60}  # E6 as it is built (EngineInputs.mqh)
SPEC = rk.Spec(name="EURUSDm", base="EURUSD", digits=5, point=0.00001, tick_size=0.00001, tick_value=1.0)
COLUMNS = ["when", "price", "stop_pips", "net", "worst", "r", "exit"]
# how far EURUSD moves in the minutes a hand-made scalp is held: the hours of the UTC day, the minutes, the pips
MOVE_HOURS = {"17:00 to 20:00 UTC": (17, 20), "13:00 to 17:00 UTC, London and New York together": (13, 17)}
MOVE_MINUTES = (2, 5, 10, 30)
MOVE_PIPS = (2.0, 5.0, 10.0)


def with_worst(t: pd.DataFrame, mae_r: pd.Series) -> pd.DataFrame:
    """`worst`: the largest open loss of each trade, USD on 1.00 lot. The journal's `mae_r` stops just short of
    1 even on a stop-out, so the loss the trade closed with counts too."""
    t = t.copy()
    excursion = mae_r.astype(float).clip(lower=0.0) * t["stop_pips"] * PIP_USD
    t["worst"] = np.maximum(excursion, (-t["net"]).clip(lower=0.0))
    return t[COLUMNS].sort_values("when").reset_index(drop=True)


def from_journal(trades: pd.DataFrame) -> pd.DataFrame:
    """The EA's trades journal -> each trade as it would be at 1.00 lot (EURUSD: money is linear in lots)."""
    if not len(trades):
        return pd.DataFrame(columns=COLUMNS)
    price = trades["open_price"].astype(float)
    t = pd.DataFrame(
        {
            "when": trades["close_time_utc"],
            "price": price,
            "stop_pips": (price - trades["initial_sl"].astype(float)).abs() / PIP,
            "net": trades["net"].astype(float) / trades["volume"].astype(float),
            "r": trades["r"].astype(float),
            "exit": trades["exit"].astype(str),
        }
    )
    return with_worst(t, trades["mae_r"])


def from_lab(trades: pd.DataFrame) -> pd.DataFrame:
    """The research lab's trades (tools/research/lab.py) -> the same."""
    if not len(trades):
        return pd.DataFrame(columns=COLUMNS)
    t = pd.DataFrame(
        {
            "when": trades["close_time"],
            "price": trades["open_price"].astype(float),
            "stop_pips": trades["stop_dist"].astype(float) / PIP,
            "net": trades["net"].astype(float) / trades["volume"].astype(float),
            "r": trades["r_net"].astype(float),
            "exit": trades["close_reason"].astype(str),
        }
    )
    return with_worst(t, trades["mae_r"])


def facts(t: pd.DataFrame) -> dict:
    """What the trades are, whatever the lot: counts, pips, stops."""
    if not len(t):
        return {"trades": 0}
    net = t["net"]
    run = longest = 0
    for lost in net < 0:
        run = run + 1 if lost else 0
        longest = max(longest, run)
    return {
        "trades": int(len(t)),
        "won_pct": float((net > 0).mean() * 100),
        "profit_factor": gate.profit_factor(net),
        "net_pips": float(net.sum() / PIP_USD),
        # every stop filled one pip worse than its price: the tester and the lab fill a stop exactly
        "net_pips_stops_worse": float((net.sum() - PIP_USD * (t["exit"] == "sl").sum()) / PIP_USD),
        "stop_median": float(t["stop_pips"].median()),
        "stop_min": float(t["stop_pips"].min()),
        "stop_max": float(t["stop_pips"].max()),
        "losing_run": int(longest),
    }


def margin(lot: float, price: float, leverage: int) -> float:
    return lot * CONTRACT * price / leverage


def path(steps: list[tuple[pd.Timestamp, float, float, float]], balance: float) -> dict:
    """An account through its trades, each (when, margin, worst open loss, result) in USD. It ends in one of
    three ways. `gone`: a trade's worst open loss reached the balance. `stuck`: the margin of the next trade is
    above the balance, and as nothing else can change the balance no later trade is opened either (with no trade
    taken at all, the lot could never be opened). Otherwise the account comes through, at `end`."""
    high = balance
    fall = 0.0
    taken = 0
    out = {"gone": None, "stuck": None, "when": None}
    for i, (when, need, worst, net) in enumerate(steps, 1):
        if need > balance:
            out = {"gone": None, "stuck": i, "when": when}
            break
        taken += 1
        if worst >= balance:
            out = {"gone": i, "stuck": None, "when": when}
            balance, fall = 0.0, 100.0
            break
        balance += net
        high = max(high, balance)
        fall = max(fall, (high - balance) / high * 100.0)
    return {**out, "end": balance, "fall_pct": fall, "taken": taken}


def walk(t: pd.DataFrame, lot: float, balance: float, leverage: int = LEVERAGE) -> dict:
    """The account at one fixed lot."""
    steps = [(r.when, margin(lot, r.price, leverage), r.worst * lot, r.net * lot) for r in t.itertuples()]
    return path(steps, balance)


def need(t: pd.DataFrame, max_fall_pct: float) -> float:
    """The balance one lot needs, USD for 1.00 lot (it is linear in the lot): the account is never gone, and never
    falls more than `max_fall_pct` from a high, on closed trades. With c the running result of one lot, the first
    asks balance > worst(t) - c(t-1) for every trade, the second balance >= (high - c) / fall - high."""
    if not len(t):
        return 0.0
    c = t["net"].cumsum().to_numpy()
    before = np.concatenate([[0.0], c[:-1]])
    survive = float((t["worst"].to_numpy() - before).max())
    high = np.maximum.accumulate(np.maximum(c, 0.0))
    fall = float(((high - c) / (max_fall_pct / 100.0) - high).max())
    return max(survive, fall, 0.0)


def risk_walk(t: pd.DataFrame, pct: float, balance: float, cap: float = MIN_LOT_CAP, leverage: int = LEVERAGE) -> dict:
    """The account at `pct` of the balance a trade, sized as the EA sizes (the mirror of NkSizePosition: the lot
    step, never rounded up, the smallest lot while it risks at most `cap` %). The loss limits are not applied."""
    start = high = balance
    fall = 0.0
    lots: list[float] = []
    risks: list[float] = []
    refused = 0
    out = {"gone": None, "when": None}
    for i, r in enumerate(t.itertuples(), 1):
        stop_usd = r.stop_pips * PIP_USD
        size = rk.size_position(balance, pct, r.price, r.price - r.stop_pips * PIP, SPEC, stop_usd, cap)
        if not size.volume > 0:
            refused += 1
            continue
        if margin(size.volume, r.price, leverage) > balance:
            refused += 1
            continue
        lots.append(size.volume)
        risks.append(size.volume * stop_usd / balance * 100.0)
        if r.worst * size.volume >= balance:
            out = {"gone": i, "when": r.when}
            balance, fall = 0.0, 100.0
            break
        balance += r.net * size.volume
        high = max(high, balance)
        fall = max(fall, (high - balance) / high * 100.0)
    return {
        **out,
        "end": balance if lots else start,
        "fall_pct": fall,
        "taken": len(lots),
        "refused": refused,
        "lot_median": float(np.median(lots)) if lots else 0.0,
        "lot_max": max(lots, default=0.0),
        "risk_max_pct": max(risks, default=0.0),
    }


def adverse(bars: pd.DataFrame, minutes: int, pips: float) -> pd.Series:
    """For each one-minute bar: did the price move `pips` or more against a position opened at its close within
    the next `minutes` bars? The mean of a buy (how far the lows fell) and a sell (how far the highs rose), so
    0.5 is "one of the two", 1.0 "either way"."""
    ahead_high = bars["high"][::-1].rolling(minutes, min_periods=1).max()[::-1].shift(-1)
    ahead_low = bars["low"][::-1].rolling(minutes, min_periods=1).min()[::-1].shift(-1)
    up = (ahead_high - bars["close"]) / PIP >= pips - 1e-9
    down = (bars["close"] - ahead_low) / PIP >= pips - 1e-9
    return (up.astype(float) + down.astype(float)) / 2.0


def moves() -> pd.DataFrame | None:
    """The last year of the research store's one-minute EURUSD bars; None where the store is not on this machine."""
    file = basket.BARS / "EURUSD" / "M1.parquet"
    if not file.exists():
        return None
    bars = pd.read_parquet(file, columns=["high", "low", "close"])
    return bars[bars.index > bars.index.max() - pd.Timedelta(days=365)]


def journal(period: str, engine: str) -> pd.DataFrame:
    return from_journal(hours.load(hours.OUT / PERIODS[period] / f"{ENGINES[engine]}-eurusd-now"))


def together(frames: list[pd.DataFrame]) -> pd.DataFrame:
    frames = [f for f in frames if len(f)]
    if not frames:
        return pd.DataFrame(columns=COLUMNS)
    return pd.concat(frames).sort_values("when").reset_index(drop=True)


def scalper() -> pd.DataFrame:
    """E6's own setting on EURUSD, the research lab's stored trades of the fourth search (choosing period)."""
    if not LAB_SCALPER.exists():
        return pd.DataFrame(columns=COLUMNS)
    df = pd.read_parquet(LAB_SCALPER)
    keys = df["key"].map(json.loads)
    mine = keys.map(lambda k: all(k.get(name) == value for name, value in SCALPER.items()))
    return from_lab(df[mine])


def sets() -> dict[str, dict[str, pd.DataFrame]]:
    """Each set of trades, by period."""
    out: dict[str, dict[str, pd.DataFrame]] = {e: {p: journal(p, e) for p in PERIODS} for e in ENGINES}
    out["E1L + E2 + E3"] = {p: together([out[e][p] for e in ENGINES]) for p in PERIODS}
    out["E6 (research lab)"] = {"choose": scalper()}
    return out


def money(v: float) -> str:
    return f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.2f}"


def lot_text(lot: float) -> str:
    return f"{lot:g}"


def cell(w: dict, need: float = 0.0) -> str:
    """One walk in words. `need`: the margin of the lot, for an account that could not open it."""
    if w["gone"]:
        return f"gone on trade {w['gone']} ({w['when']:%Y-%m-%d})"
    if w.get("stuck") and not w["taken"]:
        return f"cannot be opened (margin {need:,.0f} USD)"
    if w.get("stuck"):
        return (
            f"stops at trade {w['stuck']} ({w['when']:%Y-%m-%d}) with {w['end']:,.0f} USD: too little to open another"
        )
    if not w["taken"]:
        return "no trade taken"
    return f"{w['end']:,.0f}, fall {w['fall_pct']:.0f}%"


def report(leverage: int = LEVERAGE) -> str:
    data = sets()
    both = data["E1L + E2 + E3"]
    lab = data["E6 (research lab)"]["choose"]
    lines = ["# EURUSD: what a bigger lot does to the trades we have", "", __doc__.split("\n\n", 2)[2].rstrip(), ""]
    lines += [
        f"One pip of EURUSD is {PIP_USD:.0f} USD on 1 lot and {PIP_USD / 100:.2f} USD on 0.01 lots. Margin is counted "
        f"at 1:{leverage} (1 lot: about {margin(1.0, 1.08, leverage):.0f} USD).",
        "",
        "## The trades",
        "",
        "| Trades of | Period | Trades | Won | Profit factor at one fixed lot | Net pips | Net pips, stops filled 1 "
        "pip worse | Stop in pips: median (smallest to largest) | Longest losing run |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, by_period in data.items():
        for period, t in by_period.items():
            f = facts(t)
            if not f["trades"]:
                lines.append(f"| {name} | {PERIOD_NAMES[period]} | not found | | | | | | |")
                continue
            lines.append(
                f"| {name} | {PERIOD_NAMES[period]} | {f['trades']} | {f['won_pct']:.0f}% | {f['profit_factor']:.2f} | "
                f"{f['net_pips']:+,.0f} | {f['net_pips_stops_worse']:+,.0f} | {f['stop_median']:.1f} "
                f"({f['stop_min']:.1f} to {f['stop_max']:.1f}) | {f['losing_run']} |"
            )
    lines += [
        "",
        "The profit factor here is at one fixed lot for every trade, so it differs from the hours study's, which "
        "sized each trade at 0.5% of the balance: a fixed lot lets the trades with wide stops count for more.",
        "",
        "## What one loss costs",
        "",
    ]
    everything = together(list(both.values()))
    if len(everything):
        median, largest = float(everything["stop_pips"].median()), float(everything["stop_pips"].max())
        scalp = float(lab["stop_pips"].median()) if len(lab) else 0.0
        lines += [
            f"| Lots | A usual loss of E1L, E2, E3 (the median stop, {median:.1f} pips) | Their largest stop "
            f"({largest:.1f} pips) | A usual loss of E6 ({scalp:.1f} pips) |",
            "|---|---|---|---|",
        ]
        for lot in LOTS:
            lines.append(
                f"| {lot_text(lot)} | {money(median * PIP_USD * lot)} USD | {money(largest * PIP_USD * lot)} USD | "
                f"{money(scalp * PIP_USD * lot)} USD |"
            )
    bars = moves()
    if bars is not None and len(bars):
        lines += [
            "",
            "## How far EURUSD moves in a few minutes",
            "",
            f"One-minute bars, {bars.index.min():%Y-%m-%d} to {bars.index.max():%Y-%m-%d}: how often the price moved "
            "that many pips or more against a position within the minutes that followed (a buy and a sell counted "
            "alike). At 2 lots a pip is 20 USD, so on 100 USD a move of 5 pips is the account.",
            "",
            "| Hours | Against by | " + " | ".join(f"within {m} minutes" for m in MOVE_MINUTES) + " |",
            "|---|---|" + "---|" * len(MOVE_MINUTES),
        ]
        for label, (first, last) in MOVE_HOURS.items():
            inside = (bars.index.hour >= first) & (bars.index.hour < last)
            for pips in MOVE_PIPS:
                shares = [adverse(bars, m, pips)[inside].mean() * 100.0 for m in MOVE_MINUTES]
                lines.append(f"| {label} | {pips:g} pips | " + " | ".join(f"{v:.1f}%" for v in shares) + " |")
    for name in ("E1L + E2 + E3", "E1L", "E6 (research lab)"):
        by_period = {k: t for k, t in data[name].items() if len(t)}
        lines += [
            "",
            f"## A fixed lot, trade by trade: {name}",
            "",
            "Each cell: where the account ends and its deepest fall from a high, or the trade on which it is gone. "
            + ("First the choosing period, then the holdout." if len(by_period) > 1 else "The choosing period."),
            "",
            "| Lots | " + " | ".join(f"From {b:,.0f} USD" for b in BALANCES) + " |",
            "|---|" + "---|" * len(BALANCES),
        ]
        for lot in LOTS:
            cells = []
            for balance in BALANCES:
                parts = [
                    cell(walk(t, lot, balance, leverage), margin(lot, float(t["price"].iloc[0]), leverage))
                    for t in by_period.values()
                ]
                cells.append("; ".join(parts) if parts else "not found")
            lines.append(f"| {lot_text(lot)} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## The balance a lot needs",
        "",
        "The smallest balance at which the account comes through both periods without being gone and without "
        "falling more than the given share from a high (on closed trades; margin not counted). A rule that loses, as "
        "E6 does on EURUSD, needs no table: a larger balance only makes it last longer.",
        "",
        "| Lots | E1L + E2 + E3: fall at most 60% | at most 30% | E1L alone: fall at most 60% | at most 30% |",
        "|---|---|---|---|---|",
    ]
    for lot in LOTS:
        row = []
        for name in ("E1L + E2 + E3", "E1L"):
            for fall in FALLS:
                per_lot = max((need(t, fall) for t in data[name].values() if len(t)), default=0.0)
                row.append(f"{per_lot * lot:,.0f} USD")
        lines.append(f"| {lot_text(lot)} | " + " | ".join(row) + " |")
    lines += [
        "",
        "## A risk % a trade, E1L + E2 + E3",
        "",
        "What `RiskPerTradeBySymbol` does (PRD 16 B51): the lot follows the balance and each trade's own stop, "
        f"rounded down to 0.01; below 0.01 lots the smallest lot is traded while it risks at most {MIN_LOT_CAP:.0f}% "
        "(the low-balance preset), else the trade is refused. The loss limits are not applied here. Each cell: where "
        "the account ends, its deepest fall, the largest lot it traded and the most it really risked on one trade; "
        "first the choosing period, then the holdout.",
        "",
        "| Risk a trade | " + " | ".join(f"From {b:,.0f} USD" for b in BALANCES) + " |",
        "|---|" + "---|" * len(BALANCES),
    ]
    for pct in RISKS:
        cells = []
        for balance in BALANCES:
            parts = []
            for t in both.values():
                if not len(t):
                    continue
                w = risk_walk(t, pct, balance, leverage=leverage)
                text = cell(w)
                if w["taken"]:
                    text += f", up to {w['lot_max']:.2f} lots and {w['risk_max_pct']:.1f}%"
                if w["refused"]:
                    text += f", {w['refused']} refused"
                parts.append(text)
            cells.append("; ".join(parts) if parts else "not found")
        lines.append(f"| {pct:g}% | " + " | ".join(cells) + " |")
    lines += [
        "",
        "`gone on trade N`: that trade's worst open loss reached the balance. `stops at trade N`: the balance no "
        "longer covers the margin of the lot. `refused`: the smallest lot would have risked more than the cap, or its "
        "margin was above the balance.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--leverage", type=int, default=LEVERAGE, help="the account's leverage, for the margin")
    args = parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.md").write_text(report(args.leverage))
    print(OUT / "report.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
