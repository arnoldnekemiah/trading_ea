"""The demo forward test of PRD 9.3, read from the EA's own journals of one account (EA-FR-46).

    python -m tools.reports.forward --login 477453989 --since 2026-12-02
    python -m tools.reports.forward --files path/to/MQL5/Files/Neke/<login>       # another terminal's journals

It only reads: `trades.csv` and `decisions.csv` under MetaTrader's `MQL5/Files/Neke/<login>/`. The report says, for
the account and for each engine-symbol pair, what was traded and how it went, which signals were refused and why,
the worst day, and whether the result is inside the range the pair's backtest gives for as many trades
(`tools.reports.gate.forward_inside_range`; the backtest is the pair's Strategy Tester journal of
`python -m tools.tester.hours`, both periods). Written to out/forward/<date>-<login>.md and printed.

It judges nothing by itself: the gate needs 8 weeks (PRD 9.3), and a pair with a handful of trades is inside
almost any range.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from tools.presets import ROOT
from tools.reports import gate

MT5_FILES = (
    Path.home()
    / "Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/Program Files/MetaTrader 5/MQL5/Files/Neke"
)
BACKTESTS = ROOT / "out" / "hours"
OUT = ROOT / "out" / "forward"
REFUSED = re.compile(r"blocked \((\w+)\): (.*)")
NUMBER = re.compile(r"[-+]?\d[\d.,]*")


def slot_of(signal_id: str) -> str:
    """E1L, E1U, E2, ...: the engine's slot is the first part of every signal id."""
    return str(signal_id).split("-")[0]


def load(folder: Path, kind: str, since: pd.Timestamp | None) -> pd.DataFrame:
    t = gate.load_trades(folder, kind)
    if since is not None:
        t = t[t["open_time_utc"] >= since]
    t = t.copy()
    t["slot"] = t["signal_id"].map(slot_of)
    for col in ("net", "r", "equity_at_entry", "risk_pct"):
        t[col] = pd.to_numeric(t[col], errors="coerce")
    return t.reset_index(drop=True)


def backtest_r(slot: str, base: str, root: Path = BACKTESTS) -> pd.Series:
    """The R of every backtest trade of a pair at its current hours, choosing period and holdout together."""
    parts = []
    for period in ("select", "holdout"):
        folder = root / period / f"{slot.lower()}-{base.lower()}-now"
        if (folder / "trades.csv").exists():
            parts.append(pd.to_numeric(gate.load_trades(folder)["r"], errors="coerce"))
    return pd.concat(parts, ignore_index=True).dropna() if parts else pd.Series([], dtype=float)


def stats(t: pd.DataFrame) -> dict:
    r = t["r"].astype(float)
    return {
        "trades": int(len(t)),
        "win": float((t["net"] > 0).mean()) if len(t) else 0.0,
        "pf": gate.profit_factor(t["net"].astype(float)) if len(t) else 0.0,
        "sum_r": float(r.sum()),
        "avg_r": float(r.mean()) if len(t) else 0.0,
        "net": float(t["net"].sum()),
    }


def worst_day(t: pd.DataFrame) -> tuple[str, float]:
    """The worst UTC day as the EA counts one (EA-FR-20): each trade a % of the equity it was sized on, compounded
    over the day it closed on. ("", 0.0) when no day lost."""
    if t.empty:
        return "", 0.0
    r = t["net"] / t["equity_at_entry"]
    result = (1.0 + r).groupby(t["close_time_utc"].dt.floor("D").to_numpy()).prod() - 1.0
    if not (result < 0).any():
        return "", 0.0
    day = result.idxmin()
    return str(pd.Timestamp(day).date()), float(result.min() * 100.0)


def refusals(decisions: pd.DataFrame, since: pd.Timestamp | None) -> tuple[Counter, list[str]]:
    """Refused signals by reason (numbers taken out, so that one reason is one line), and the times the EA switched
    itself Off."""
    if decisions.empty:
        return Counter(), []
    d = decisions
    if since is not None:
        when = pd.to_datetime(d["time_utc"].astype(str).str.replace(".", "-", regex=False), utc=True, errors="coerce")
        d = d[when >= since]
    reason = d["reason"].astype(str)
    counts: Counter = Counter()
    for text in reason[reason.str.contains("blocked (", regex=False)]:
        m = REFUSED.search(text)
        if m:
            counts[f"{m.group(1)}: {NUMBER.sub('N', m.group(2))[:70]}"] += 1
    offs = [
        f"{str(row.time_utc)[:16]} {str(row.reason)[len('mode ') :]}"
        for row in d[reason.str.contains("-> Off:", regex=False)].itertuples()
    ]
    return counts, offs


def pf_text(pf: float) -> str:
    return "inf" if pf == float("inf") else f"{pf:.2f}"


def report(
    login: str,
    trades: pd.DataFrame,
    decisions: pd.DataFrame,
    since: pd.Timestamp | None,
    kind: str,
    backtests: Path = BACKTESTS,
    now: datetime | None = None,
) -> str:
    now = now or datetime.now(UTC)
    lines = [
        f"# Forward test: account {login}",
        "",
        f"Read {now:%Y-%m-%d %H:%M} UTC from the EA's own journals ({kind} trades"
        + (f", opened from {since:%Y-%m-%d}" if since is not None else "")
        + "). Read-only; nothing here places or changes an order.",
        "",
    ]
    if trades.empty:
        lines += ["No trade yet in this period.", ""]
    else:
        s = stats(trades)
        first, last = trades["open_time_utc"].min(), trades["close_time_utc"].max()
        weeks = (last - first).days / 7.0
        day, pct = worst_day(trades)
        lines += [
            f"**{s['trades']} trades** from {first:%Y-%m-%d} to {last:%Y-%m-%d} ({weeks:.1f} weeks): "
            f"{s['win'] * 100:.0f}% won, profit factor {pf_text(s['pf'])}, {s['sum_r']:+.2f}R, "
            f"{s['net']:+.2f} in money.",
            "",
            f"- Risk a trade: median {trades['risk_pct'].median():.1f}% of equity, highest "
            f"{trades['risk_pct'].max():.1f}%.",
            f"- Worst day: {day} ({pct:+.1f}%)." if day else "- No losing day.",
            f"- Closed by hand: {int((trades['exit'] == 'manual').sum())} of {s['trades']} "
            "(the backtests let every trade run to its stop, target or time exit).",
            "",
            "## By engine and symbol",
            "",
            "| Pair | Trades | Won | Profit factor | Total R | Money | Average R | "
            "Backtest's range for as many trades |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for (slot, base), t in sorted(trades.groupby(["slot", "base"]), key=lambda kv: kv[0]):
            p = stats(t)
            back = backtest_r(slot, base, backtests)
            if back.empty:
                against = "no backtest journal for this pair"
            else:
                inside, low, high = gate.forward_inside_range(back, t["r"].astype(float))
                against = f"{low:+.2f}R to {high:+.2f}R a trade: {'inside' if inside else 'OUTSIDE'}"
            lines.append(
                f"| {slot} {base} | {p['trades']} | {p['win'] * 100:.0f}% | {pf_text(p['pf'])} | {p['sum_r']:+.2f} | "
                f"{p['net']:+.2f} | {p['avg_r']:+.2f} | {against} |"
            )
        lines += [
            "",
            f"The gate's forward row needs {gate.GATE_FORWARD_WEEKS} weeks; this is {weeks:.1f}. With few trades "
            'almost any result is inside the range, so "inside" is not yet evidence.',
            "",
        ]
    counts, offs = refusals(decisions, since)
    lines += ["## Signals the EA refused", ""]
    if counts:
        lines += ["| Refused | Why (numbers left out) |", "|---|---|"]
        lines += [f"| {n} | {why} |" for why, n in counts.most_common(10)]
    else:
        lines.append("None.")
    lines += ["", "## Times the EA switched itself Off", ""]
    lines += [f"- {text}" for text in offs] if offs else ["None."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--login", help="the account number: its journals are read from MetaTrader's Files folder")
    parser.add_argument("--files", type=Path, help="the folder with trades.csv and decisions.csv, instead of --login")
    parser.add_argument("--since", help="only trades opened from this UTC date, e.g. 2026-12-02")
    parser.add_argument("--kind", default="live", choices=["live", "paper"])
    args = parser.parse_args(argv)
    if not args.login and not args.files:
        parser.error("give --login or --files")
    folder = args.files or MT5_FILES / args.login
    if not (folder / "trades.csv").exists():
        print(f"{folder}: no trades.csv (has the EA run on this account?)", file=sys.stderr)
        return 1
    since = pd.Timestamp(args.since, tz="UTC") if args.since else None
    trades = load(folder, args.kind, since)
    file = folder / "decisions.csv"
    decisions = pd.read_csv(file, usecols=["time_utc", "reason"], dtype=str) if file.exists() else pd.DataFrame()
    login = args.login or folder.name
    text = report(login, trades, decisions, since, args.kind)
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"{datetime.now(UTC):%Y-%m-%d}-{login}.md"
    target.write_text(text)
    print(text)
    print(target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
