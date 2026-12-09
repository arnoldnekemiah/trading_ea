"""The combinations that lost in neither period, together; and do more trades a day pay? (owner, 2026-11-27)

    python -m tools.tester.selected run [--keep]     # 4 variants x 2 periods in the lab's Strategy Tester
    python -m tools.tester.selected report           # out/selected/report.md
    python -m tools.tester.selected presets          # build/presets/exness-selected*.set, for the owner to load

`docs/validation.md` runs every engine and pair alone. Six of them lost in neither period: E1U, E2 and E3 on gold,
E1L on USDJPY and EURUSD, E5 on USDJPY. The owner asked what those six do together, and whether the EA can take
more trades a day that are profitable. Four variants, fixed before any run; only the counts differ:

  A  the standard preset's counts: one trade a pair a day (the engines share it), one open a pair, 4 in all
  B  each engine its own count of one a day; 2 open a pair, 6 in all
  C  B with 3 a day for each engine and pair
  D  B with 5 a day for each engine and pair (the low-balance preset's count); 8 open in all

10,000 USD, 0.5% a trade, the loss limits opened so that no run stops part-way, model "1 minute OHLC", on the
choosing period (2023-01-02 to 2025-10-15) and the holdout (2025-10-16 to 2026-11-01).

A fifth run, added after the four and fixed before it was run, for an account of 100 USD on Exness Standard:

  S  the three forex combinations only (gold's smallest lot risks 12 to 25 USD: more than a tenth of the account);
     the smallest lot while it risks at most 2.5%; loss limits 6% a day and 20% drawdown, in force (the settings
     of variant F in docs/small-accounts.md); standard counts

How to read it. The six were picked BECAUSE they did not lose on these two periods, so their sum on the same
periods is flattered: it says what the selection looks like, not what it will do. What the runs can answer is the
second question, because the extra trades were not selected: within a run, the first trade an engine takes on a
pair on a day against the later ones that day.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from tools import presets
from tools.presets import ENUMS, ROOT
from tools.tester import e2e, hours, lowbalance
from tools.tester.plan import write_set_file

OUT = ROOT / "out" / "selected"
PERIODS = {"choose": hours.CHOOSE, "holdout": hours.HOLDOUT}
# the six: an engine's Symbols list is its pairs; forex pairs run their built-in settings, gold the preset's
SIX = {
    "E1U_Enable": "true",
    "E1U_Symbols": "XAUUSD",
    "E2_Enable": "true",
    "E2_Symbols": "XAUUSD",
    "E3_Enable": "true",
    "E3_Symbols": "XAUUSD",
    "E1L_Enable": "true",
    "E1L_Symbols": "USDJPY,EURUSD",
    "E5_Enable": "true",
    "E5_Symbols": "USDJPY",
    "E6_Enable": "false",
}
OWN_COUNT = {"InpTradesPerDayScope": str(ENUMS["NK_SCOPE_ENGINE_PAIR"]), "InpMaxOpenTradesPerSymbol": "2"}
VARIANTS: dict[str, tuple[str, dict[str, str]]] = {
    "A": ("standard counts: 1 trade a pair a day (shared), 1 open a pair, 4 in all", {}),
    "B": (
        "each engine its own 1 a day; 2 open a pair, 6 in all",
        {**OWN_COUNT, "InpMaxTradesPerSymbolPerDay": "1", "InpMaxOpenTradesTotal": "6"},
    ),
    "C": (
        "each engine its own 3 a day; 2 open a pair, 6 in all",
        {**OWN_COUNT, "InpMaxTradesPerSymbolPerDay": "3", "InpMaxOpenTradesTotal": "6"},
    ),
    "D": (
        "each engine its own 5 a day; 2 open a pair, 8 in all",
        {**OWN_COUNT, "InpMaxTradesPerSymbolPerDay": "5", "InpMaxOpenTradesTotal": "8"},
    ),
}


SMALL_DEPOSIT = hours.OWNER_DEPOSIT
SMALL = (
    "100 USD: the three forex combinations, smallest lot up to 2.5% risk, limits 6% a day and 20% drawdown",
    {
        "E1U_Enable": "false",
        "E2_Enable": "false",
        "E3_Enable": "false",
        "InpMinLotMaxRiskPct": "2.5",
        "InpMaxDailyLossPct": "6",
        "InpMaxDrawdownPct": "20",
    },
)


# Gold on a small account (owner, 2026-11-27: "I need gold"). Gold's smallest lot risks 12 to 25 USD at its stop,
# so on about 100 USD it can only trade with the low-balance preset's risk settings of that day: the smallest lot
# while it risks at most 20%, loss limits 40% a day and 60% drawdown (the preset itself went to 10% and 20% with
# 0.12.0, PRD 16 B46; this one stays as it was tested). All six combinations; standard counts
SMALL_GOLD = (
    "100 USD: all six with gold, smallest lot up to 20% risk, limits 40% a day and 60% drawdown",
    {"InpMinLotMaxRiskPct": "20", "InpMaxDailyLossPct": "40", "InpMaxDrawdownPct": "60"},
)


def small_gold_inputs() -> dict[str, str]:
    out = inputs_of("A")
    out.update(SMALL_GOLD[1])
    return out


def small_inputs() -> dict[str, str]:
    out = inputs_of("A")
    out.update(SMALL[1])
    return out


def inputs_of(variant: str) -> dict[str, str]:
    """The standard preset, the tester's switches, loss limits that never stop a run, the six, the variant."""
    out = hours.base_inputs()
    out.update(SIX)
    out.update(VARIANTS[variant][1])
    return out


def folder(variant: str, period: str) -> Path:
    return OUT / f"{variant}-{period}"


def run(keep: bool) -> int:
    hours.prepare()
    for period, span in PERIODS.items():
        for v in VARIANTS:
            name = f"selected-{v}-{period}"
            hours.say(hours.execute(name, "XAUUSDm", inputs_of(v), span, folder(v, period), keep))
    for period, span in PERIODS.items():
        out = folder("S", period)
        name = f"selected-S-{period}"
        hours.say(hours.execute(name, "EURUSDm", small_inputs(), span, out, keep, deposit=SMALL_DEPOSIT))
    for period, span in PERIODS.items():
        out = folder("SG", period)
        name = f"selected-SG-{period}"
        hours.say(hours.execute(name, "XAUUSDm", small_gold_inputs(), span, out, keep, deposit=SMALL_DEPOSIT))
    return 0


# The owner's own presets of what was tested (never shipped: an engine is on in them, and none passed the gate).
# The shipped standard preset, the six, and for the small account the changes of S. Like every preset they carry
# no licence input, so loading one keeps the key that is typed in
OWNER_PRESETS = {
    "exness-selected": ("the six, standard risk (variant A): for an account that can size 0.5% a trade", {}),
    "exness-selected-small": ("the three forex combinations for about 100 USD (variant S)", SMALL[1]),
    "exness-selected-small-gold": ("all six with gold for about 100 USD, at the low-balance risk (SG)", SMALL_GOLD[1]),
}


def owner_inputs(name: str) -> dict[str, str]:
    """As tested: the standard preset with the counts of its recorded runs and no group exits (PRD 16 B39 and
    B40 changed the EA's defaults after these runs)."""
    inputs = presets.shipped_inputs("exness-standard")
    tested = {**e2e.STANDARD_COUNTS, "InpGroupExits": "false"}
    return presets.changed(name, inputs, {**tested, **SIX, **OWNER_PRESETS[name][1]})


def write_presets() -> list[Path]:
    out = []
    for name in OWNER_PRESETS:
        target = ROOT / "build" / "presets" / f"{name}.set"
        write_set_file(target, owner_inputs(name))
        out.append(target)
    return out


def nth_of_day(trades: pd.DataFrame) -> pd.Series:
    """For each trade: 1 for the first trade its engine opened on its pair that UTC day, 2 for the second, ..."""
    if not len(trades):
        return pd.Series(dtype=int)
    day = trades["open_time_utc"].dt.floor("D")
    order = trades["open_time_utc"].groupby([trades["engine"], trades["base"], day]).rank(method="first")
    return order.astype(int)


def per_day(trades: pd.DataFrame) -> dict:
    """How busy the days were: trades a weekday of the period on average, and the share of trading days with more
    than one trade."""
    if not len(trades):
        return {"a_day": 0.0, "busy_share": 0.0, "most": 0}
    days = trades["open_time_utc"].dt.floor("D")
    counts = days.value_counts()
    weekdays = len(pd.bdate_range(days.min(), days.max()))
    return {
        "a_day": float(len(trades) / max(weekdays, 1)),
        "busy_share": float((counts > 1).mean()),
        "most": int(counts.max()),
    }


def trades_of(variant: str, period: str) -> pd.DataFrame | None:
    out = folder(variant, period)
    if not (out / "health.json").exists():
        return None
    return hours.load(out)


def row(s: dict) -> str:
    pf = "inf" if s["profit_factor"] == float("inf") else f"{s['profit_factor']:.2f}"
    return (
        f"{s['trades']} | {s['win_rate'] * 100:.0f}% | {pf} | {s['total_r']:+.1f} | {s['t']:.2f} | "
        f"{s['stressed_r']:+.1f} | {s['drawdown_pct']:.1f}%"
    )


HEAD = "Trades | Win | Profit factor | Total R | t | R at 1.5x spread | Drawdown"


def report() -> str:
    lines = ["# The six combinations together, and more trades a day", "", __doc__.split("\n\n", 2)[2], ""]
    for period, span in PERIODS.items():
        title = "Choosing period" if period == "choose" else "Holdout"
        lines += [f"## {title}: {span[0]} to {span[1]}", ""]
        lines += [f"| Variant | {HEAD} | Trades a weekday |", "|" + "---|" * 9]
        loaded = {v: trades_of(v, period) for v in VARIANTS}
        for v, (text, _) in VARIANTS.items():
            t = loaded[v]
            if t is None:
                lines.append(f"| {v}: {text} | not run | | | | | | | |")
                continue
            d = per_day(t)
            lines.append(f"| {v}: {text} | {row(hours.score(t))} | {d['a_day']:.2f} (most in a day: {d['most']}) |")
        lines += ["", "The first trade an engine takes on a pair on a day, against its later ones that day:", ""]
        lines += [f"| Variant | Which trades | {HEAD} |", "|" + "---|" * 9]
        for v in VARIANTS:
            t = loaded[v]
            if t is None or not len(t):
                continue
            n = nth_of_day(t)
            lines.append(f"| {v} | first of the day | {row(hours.score(t[n == 1]))} |")
            if (n > 1).any():
                lines.append(f"| {v} | second and later | {row(hours.score(t[n > 1]))} |")
        a = loaded["A"]
        if a is not None and len(a):
            lines += ["", "Variant A by engine and pair:", "", f"| Engine, pair | {HEAD} |", "|" + "---|" * 8]
            for (engine, base), g in a.groupby(["engine", "base"]):
                lines.append(f"| {engine} {base} | {row(hours.score(g))} |")
        lines.append("")
    lines += ["## On 100 USD", "", f"- S: {SMALL[0]}", f"- SG: {SMALL_GOLD[0]}", ""]
    lines += [
        "| Period | Trades | End | Highest | Lowest | Deepest fall | Risk a trade: median, max | Refused | "
        "Switched off by a loss limit |",
        "|" + "---|" * 9,
    ]
    for which, period, span in [(w, p, sp) for w in ("S", "SG") for p, sp in PERIODS.items()]:
        out = folder(which, period)
        if not (out / "health.json").exists():
            lines.append(f"| {which}, {span[0]} to {span[1]} | not run | | | | | | | |")
            continue
        s = lowbalance.summary(hours.load(out), pd.DataFrame(e2e.read_csv(out / "decisions.csv")), SMALL_DEPOSIT)
        lines.append(
            f"| {which}, {span[0]} to {span[1]} | {s['trades']} | {s['end']:.2f} | {s['high']:.2f} | {s['low']:.2f} | "
            f"{s['fall_pct']:.0f}% | {s['risk_median']:.1f}%, {s['risk_max']:.1f}% | {s['refused']} | "
            f"{s['off'] or 'no'} |"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["run", "report", "presets"])
    parser.add_argument("--keep", action="store_true", help="skip runs that already finished cleanly")
    args = parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if args.stage == "presets":
        for target in write_presets():
            print(f"{target.relative_to(ROOT)}: the owner's own preset (never shipped)")
        return 0
    if args.stage == "run":
        run(args.keep)
    (OUT / "report.md").write_text(report())
    print(OUT / "report.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
