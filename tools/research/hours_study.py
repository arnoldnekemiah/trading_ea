"""Does any part of the forex day drift one way by more than it costs to trade? (second batch, 2026-11-20)

    python -m tools.research.hours_study      # out/research/hours-study.md

A measurement, not a strategy: it runs no rule and no backtest. For gold, EURUSD, GBPUSD, USDJPY and BTCUSD it takes
the recorded M1 bars before the holdout (2025-10-16; no later bar is kept) and measures, for every UTC hour and for
the four blocks of the day used in the hours check, how far the price moves from the slot's open to its close.

A market that rises all year rises in most hours, and that is not a time-of-day pattern. So each slot is measured
against the symbol's average hour in the same period ("excess"). Two periods, as in the old bot's gold study:
design (2023-01-02 to 2024-02-01) and check (2024-02-01 to 2025-10-16).

The rule, fixed before the run: a slot is worth turning into a strategy only when its excess move has the same sign
in both periods, a t of at least 2 in each, and is larger than one round trip's cost (the slot's median spread plus
slippage both ways) in each. With 28 slots a symbol and 5 symbols, about 0.2 slots would meet the two t conditions
by chance alone.
"""

from __future__ import annotations

import math
import sys
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from tools.presets import ROOT
from tools.research import lab

OUT = ROOT / "out" / "research"
SYMBOLS = ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY", "BTCUSD"]
DESIGN = (lab.IS_START, datetime(2024, 2, 1, tzinfo=UTC))
CHECK = (datetime(2024, 2, 1, tzinfo=UTC), lab.HOLDOUT_START)
BLOCKS = {"Asia 22-07": (22, 7), "London 07-12": (7, 12), "New York 12-17": (12, 17), "Late 17-21": (17, 21)}
SLIPPAGE = {**lab.SLIPPAGE, "BTCUSD": 300}  # points, the old lab's figures
MIN_T = 2.0
MIN_BARS = 30  # one-minute bars an hour needs to count
BP = 1e4


def hourly(m1: pd.DataFrame) -> pd.DataFrame:
    """Hours from M1 bars before the holdout: the move from the hour's open to its close (log, so hours add up),
    the median spread in points and the price. An hour with too few bars (a gap, the weekend's edge) is left out."""
    m1 = m1[m1.index < pd.Timestamp(lab.HOLDOUT_START)]
    g = m1.groupby(m1.index.floor("h"))
    h = pd.DataFrame(
        {"open": g["open"].first(), "close": g["close"].last(), "spread": g["spread"].median(), "n": g.size()}
    )
    h = h[h["n"] >= MIN_BARS]
    h["ret"] = np.log(h["close"] / h["open"])
    return h


def block_hours(start: int, end: int) -> list[int]:
    return list(range(start, end)) if start < end else list(range(start, 24)) + list(range(0, end))


def slot_moves(h: pd.DataFrame, hours: list[int]) -> pd.DataFrame:
    """One row per day for a slot of consecutive hours: its move, how many hours it had, its median spread and
    price. A day counts when at least 80% of the slot's hours are there. A slot that crosses midnight belongs to
    the day it started on."""
    x = h[h.index.hour.isin(hours)]
    shift = pd.to_timedelta(np.where(x.index.hour < hours[0], 1, 0), unit="D")
    day = (x.index - shift).floor("D")
    g = x.groupby(day)
    d = pd.DataFrame({"ret": g["ret"].sum(), "k": g.size(), "spread": g["spread"].median(), "price": g["open"].first()})
    return d[d["k"] >= math.ceil(0.8 * len(hours))]


def stats(h: pd.DataFrame, hours: list[int], period: tuple[datetime, datetime], point: float, slip: float) -> dict:
    """The slot's move in one period, in basis points: raw, in excess of the average hour, the t of the excess and
    the cost of one round trip."""
    a, b = pd.Timestamp(period[0]), pd.Timestamp(period[1])
    hp = h[(h.index >= a) & (h.index < b)]
    d = slot_moves(hp, hours)
    if len(d) < 30:
        return {"n": int(len(d)), "raw": 0.0, "excess": 0.0, "t": 0.0, "cost": float("nan")}
    excess = d["ret"] - d["k"] * hp["ret"].mean()
    sd = float(excess.std(ddof=1))
    cost = ((d["spread"] + 2 * slip) * point / d["price"]).median()
    return {
        "n": int(len(d)),
        "raw": float(d["ret"].mean() * BP),
        "excess": float(excess.mean() * BP),
        "t": float(excess.mean() / (sd / math.sqrt(len(d)))) if sd > 0 else 0.0,
        "cost": float(cost * BP),
    }


def verdict(design: dict, check: dict) -> list[str]:
    """Why the slot is not worth a strategy; empty when it is."""
    out = []
    if design["excess"] * check["excess"] <= 0:
        out.append("the sign changes")
    if abs(design["t"]) < MIN_T or abs(check["t"]) < MIN_T:
        out.append(f"t below {MIN_T:g}")
    if not (abs(design["excess"]) > design["cost"] and abs(check["excess"]) > check["cost"]):
        out.append("smaller than the cost")
    return out


def slots() -> dict[str, list[int]]:
    return {f"{h:02d}:00": [h] for h in range(24)} | {k: block_hours(*v) for k, v in BLOCKS.items()}


def study(h: pd.DataFrame, point: float, slip: float) -> dict:
    out = {}
    for name, hours in slots().items():
        d, c = stats(h, hours, DESIGN, point, slip), stats(h, hours, CHECK, point, slip)
        out[name] = {"design": d, "check": c, "fails": verdict(d, c)}
    return out


def run() -> dict:
    from research.data_io import load_bars, load_spec  # noqa: PLC0415

    return {s: study(hourly(load_bars(s, "M1")), load_spec(s).point, SLIPPAGE[s]) for s in SYMBOLS}


def report(res: dict) -> str:
    lines = ["# Time of day: does any part of the day drift by more than it costs?", "", __doc__.split("\n\n", 2)[2]]
    passed = [(s, k) for s, r in res.items() for k, v in r.items() if not v["fails"]]
    lines += ["", "## Answer", ""]
    if passed:
        lines.append("Slots that meet the rule: " + ", ".join(f"{s} {k}" for s, k in passed) + ".")
    else:
        lines.append("**No slot meets the rule.** No hour or block of the day is worth turning into a strategy.")
    lines += ["", "Moves are in basis points (1 bp = 0.01% of the price). `d` = design, `c` = check.", ""]
    for s, r in res.items():
        lines += [
            f"## {s}",
            "",
            "| Slot (UTC) | days d | raw d | excess d | t d | days c | raw c | excess c | t c | cost | Verdict |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for k, v in r.items():
            d, c = v["design"], v["check"]
            shown = k in BLOCKS or abs(d["t"]) >= MIN_T or abs(c["t"]) >= MIN_T
            if not shown:
                continue
            lines.append(
                f"| {k} | {d['n']} | {d['raw']:+.2f} | {d['excess']:+.2f} | {d['t']:+.2f} | {c['n']} | "
                f"{c['raw']:+.2f} | {c['excess']:+.2f} | {c['t']:+.2f} | {c['cost']:.2f} | "
                f"{'**meets the rule**' if not v['fails'] else '; '.join(v['fails'])} |"
            )
        quiet = sum(1 for k, v in r.items() if k not in BLOCKS and max(abs(v["design"]["t"]), abs(v["check"]["t"])) < 2)
        lines += ["", f"The other {quiet} single hours have a t below {MIN_T:g} in both periods.", ""]
    return "\n".join(lines) + "\n"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    res = run()
    (OUT / "hours-study.md").write_text(report(res))
    print(OUT / "hours-study.md")
    for s, r in res.items():
        ok = [k for k, v in r.items() if not v["fails"]]
        print(f"{s}: {len(ok)} slot(s) meet the rule {ok}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
