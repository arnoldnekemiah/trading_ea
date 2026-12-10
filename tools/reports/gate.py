"""The validation gate of PRD 9.3, computed from the EA's own trades journal (trades.csv, EA-FR-46).

    python -m tools.reports.gate --walk-forward out/tester/wf --holdout out/tester/holdout [--forward out/demo]

Each argument is a folder with a trades.csv (or a trades.csv itself). The result is the gate table of one preset,
as Markdown, for docs/validation.md. A preset ships switched on only when every row passes.

Two of the rows are computed from the journal instead of from a second tester run, and say so:
  - "spread 1.5 times wider": every trade pays half of its entry spread again (in R of its own stop). Fills and
    stop-outs are not simulated again, so a trade that a wider spread would have stopped out is not found;
  - "maximum drawdown at 0.5% risk": each trade's R is compounded at 0.5% of equity, whatever risk the run used.
"""

from __future__ import annotations

import argparse
import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

GATE_PROFIT_FACTOR = 1.3
GATE_TRADES = 100
GATE_T_STAT = 1.64
GATE_MAX_DRAWDOWN_PCT = 15.0
GATE_FORWARD_WEEKS = 8
GATE_RISK_PCT = 0.5
SPREAD_STRESS = 1.5


def load_trades(path: Path, kind: str = "live") -> pd.DataFrame:
    """The journal rows of one kind ("live": real or tester trades; "paper": Watch mode), oldest first.
    A `point` column is added: the EA prints prices with the symbol's digits, so the decimals tell the point."""
    file = path / "trades.csv" if path.is_dir() else path
    df = pd.read_csv(file, dtype={"open_price": str})
    df = df[df["kind"] == kind].copy()
    decimals = df["open_price"].map(lambda v: len(v.split(".")[1]) if "." in v else 0)
    df["point"] = decimals.map(lambda d: 10.0**-d)
    df["open_price"] = df["open_price"].astype(float)
    for col in ("open_time_utc", "close_time_utc"):
        df[col] = pd.to_datetime(df[col].str.replace(".", "-", regex=False), utc=True)
    return df.sort_values("close_time_utc").reset_index(drop=True)


def profit_factor(values: pd.Series) -> float:
    gains = float(values[values > 0].sum())
    losses = float(-values[values < 0].sum())
    if losses == 0:
        return math.inf if gains > 0 else 0.0
    return gains / losses


def t_statistic(r: pd.Series) -> float:
    """The t-statistic of the average R against zero."""
    n = len(r)
    if n < 2:
        return 0.0
    sd = float(r.std(ddof=1))
    if sd == 0:
        return 0.0
    return float(r.mean()) / (sd / math.sqrt(n))


def max_drawdown_pct(r: pd.Series, risk_pct: float = GATE_RISK_PCT) -> float:
    """Deepest fall of the equity curve from its peak, in %, when every trade risks risk_pct of equity."""
    equity = peak = 1.0
    worst = 0.0
    for value in r:
        equity *= 1.0 + float(value) * risk_pct / 100.0
        peak = max(peak, equity)
        worst = max(worst, (peak - equity) / peak * 100.0)
    return worst


def stressed_r(trades: pd.DataFrame, factor: float = SPREAD_STRESS) -> pd.Series:
    """R of each trade if the spread had been `factor` times wider: the extra spread is paid once per trade
    (half at the entry, half at the exit), measured in the trade's own stop distance."""
    stop = (trades["open_price"] - trades["initial_sl"]).abs()
    extra = (factor - 1.0) * trades["spread_at_entry_pts"].fillna(0.0) * trades["point"]
    return trades["r"] - (extra / stop).where(stop > 0, 0.0)


@dataclass
class GateRow:
    check: str
    bar: str
    value: str
    passed: bool | None  # None = not measured yet


def forward_inside_range(
    backtest_r: pd.Series, forward_r: pd.Series, draws: int = 5000, seed: int = 7
) -> tuple[bool, float, float]:
    """Is the forward test's average R inside the 5%-95% range of what the backtest gives for as many trades?
    (The range comes from drawing that many trades from the backtest, with replacement.)"""
    n = len(forward_r)
    if n == 0 or backtest_r.empty:
        return False, 0.0, 0.0
    rng = random.Random(seed)
    values = backtest_r.tolist()
    means = sorted(sum(rng.choice(values) for _ in range(n)) / n for _ in range(draws))
    low, high = means[int(0.05 * draws)], means[int(0.95 * draws) - 1]
    return low <= float(forward_r.mean()) <= high, low, high


FORWARD_Z = 1.645  # the 5% and 95% points of the normal distribution


def forward_range_normal(avg_r: float, sd_r: float, n: int, z: float = FORWARD_Z) -> tuple[float, float]:
    """The range the panel uses for `forward_inside_range` (PRD 16 B54 (4)), from a pair's tested average R and its
    standard deviation alone: avg_r -/+ z * sd_r / sqrt(n). The MQL5 twin is NkForwardRange (PanelView.mqh)."""
    half = z * sd_r / math.sqrt(n) if n > 0 else 0.0
    return avg_r - half, avg_r + half


def gate(
    walk_forward: pd.DataFrame, holdout: pd.DataFrame | None = None, forward: pd.DataFrame | None = None
) -> list[GateRow]:
    wf_r = walk_forward["r"] if len(walk_forward) else pd.Series(dtype=float)
    rows = []
    pf = profit_factor(walk_forward["net"]) if len(walk_forward) else 0.0
    rows.append(
        GateRow(
            "Walk-forward profit factor, after costs",
            f">= {GATE_PROFIT_FACTOR}",
            "inf" if math.isinf(pf) else f"{pf:.2f}",
            pf >= GATE_PROFIT_FACTOR,
        )
    )
    rows.append(
        GateRow("Walk-forward trades", f">= {GATE_TRADES}", str(len(walk_forward)), len(walk_forward) >= GATE_TRADES)
    )
    t = t_statistic(wf_r)
    rows.append(GateRow("t-statistic of the average R", f">= {GATE_T_STAT}", f"{t:.2f}", t >= GATE_T_STAT))
    stressed = float(stressed_r(walk_forward).sum()) if len(walk_forward) else 0.0
    rows.append(
        GateRow(
            f"Still profitable with the spread {SPREAD_STRESS} times wider",
            "yes",
            f"{stressed:+.1f}R (from the journal)",
            stressed > 0,
        )
    )
    dd = max_drawdown_pct(wf_r)
    rows.append(
        GateRow(
            f"Maximum drawdown at {GATE_RISK_PCT}% risk",
            f"<= {GATE_MAX_DRAWDOWN_PCT:.0f}%",
            f"{dd:.1f}%",
            dd <= GATE_MAX_DRAWDOWN_PCT,
        )
    )
    if holdout is None:
        rows.append(GateRow("Holdout year", "profitable", "not run", None))
    else:
        net = float(holdout["net"].sum()) if len(holdout) else 0.0
        rows.append(
            GateRow(
                "Holdout year",
                "profitable",
                f"{net:+.2f} net, {len(holdout)} trades, {float(holdout['r'].sum()) if len(holdout) else 0.0:+.1f}R",
                net > 0,
            )
        )
    if forward is None or forward.empty:
        rows.append(
            GateRow(
                "Demo forward test",
                f">= {GATE_FORWARD_WEEKS} weeks, results inside the backtest's range",
                "not run",
                None,
            )
        )
    else:
        weeks = (forward["close_time_utc"].max() - forward["open_time_utc"].min()).days / 7.0
        inside, low, high = forward_inside_range(wf_r, forward["r"])
        rows.append(
            GateRow(
                "Demo forward test",
                f">= {GATE_FORWARD_WEEKS} weeks, results inside the backtest's range",
                f"{weeks:.1f} weeks, {len(forward)} trades, average {float(forward['r'].mean()):+.2f}R "
                f"(backtest range {low:+.2f}R to {high:+.2f}R)",
                weeks >= GATE_FORWARD_WEEKS and inside,
            )
        )
    return rows


def passed(rows: list[GateRow]) -> bool:
    """A preset passes the gate only when every row was measured and passed."""
    return all(r.passed is True for r in rows)


def markdown(title: str, rows: list[GateRow]) -> str:
    mark = {True: "pass", False: "FAIL", None: "open"}
    lines = [f"### {title}", "", "| Check | Bar | Result | |", "|---|---|---|---|"]
    lines += [f"| {r.check} | {r.bar} | {r.value} | {mark[r.passed]} |" for r in rows]
    verdict = (
        "**Passes the gate: may ship switched on.**"
        if passed(rows)
        else "**Does not pass the gate: ships switched off, labelled experimental.**"
    )
    return "\n".join(lines + ["", verdict, ""])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--walk-forward",
        required=True,
        type=Path,
        nargs="+",
        help="folders (one per out-of-sample window) or trades.csv files",
    )
    parser.add_argument("--holdout", type=Path)
    parser.add_argument("--forward", type=Path)
    parser.add_argument("--forward-kind", default="live", choices=["live", "paper"])
    parser.add_argument("--title", default="Gate")
    args = parser.parse_args(argv)
    wf = pd.concat([load_trades(p) for p in args.walk_forward], ignore_index=True).sort_values("close_time_utc")
    holdout = load_trades(args.holdout) if args.holdout else None
    forward = load_trades(args.forward, args.forward_kind) if args.forward else None
    print(markdown(args.title, gate(wf, holdout, forward)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
