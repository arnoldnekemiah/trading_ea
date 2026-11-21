"""Can a 10 USD account trade with sound risk rules? (owner's request, 2026-11-21)

    python -m tools.tester.cent run [--keep]     # 2 variants x 2 periods in the lab's Strategy Tester
    python -m tools.tester.cent report           # out/cent/report.md

On a Standard account it cannot: the smallest lot (0.01) risks 0.60 to 1.70 USD a forex trade and 12 to 25 USD a
gold trade (the EA's own tester trades, 2026), which is 6% to 17% and more than 100% of 10 USD. No strategy changes
that; only a smaller lot does.

A cent account has that smaller lot. Its lot is 1/100 of a standard lot and its balance is counted in US cents, so
10 USD is 1,000 cents. The two cancel: a 10 USD cent account has the same numbers as a 1,000 USD Standard account
(the same lots, the same profit and loss in account units, the same percentages). The lab has no cent account, so
this runs that equivalent: the shipped standard preset from 1,000 USD with every engine on, on both periods.

  E  the standard preset as shipped: 0.5% a trade, never rounded up to the smallest lot, 1 trade a pair a day,
     loss limits 2% a day and 10% drawdown
  F  E, with the smallest lot allowed while it risks at most 2.5% (what gold needs), and the loss limits widened
     to fit such a trade: 6% a day, 20% drawdown

Both were fixed before any run. Not checked: a real cent account (its symbols, spreads, largest lot and the
contract size Exness publishes). No engine has passed the gate, so this shows how the balance is managed, not a
profit.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from tools.presets import ROOT
from tools.tester import e2e, hours
from tools.tester import lowbalance as lb
from tools.tester.run import read_set

OUT = ROOT / "out" / "cent"
STANDARD = ROOT / "mql5" / "Presets" / "Neke" / "exness-standard.set"
REAL_USD = 10.0
DEPOSIT = REAL_USD * 100  # 10 USD in cents; with a lot 1/100 the size, the same numbers as 1,000 USD on Standard
VARIANTS: dict[str, tuple[str, dict[str, str]]] = {
    "E": ("standard preset: 0.5% a trade, limits 2% a day and 10% drawdown", {}),
    "F": (
        "E, smallest lot allowed up to 2.5% risk, limits 6% a day and 20% drawdown",
        {"InpMinLotMaxRiskPct": "2.5", "InpMaxDailyLossPct": "6", "InpMaxDrawdownPct": "20"},
    ),
}


def inputs_of(variant: str, preset: dict[str, str]) -> dict[str, str]:
    """The shipped standard preset, the tester's switches (not its symbol lists), every engine on, the variant."""
    out = dict(preset)
    out.update({k: v for k, v in e2e.BASE.items() if not k.endswith("_Symbols")})
    out.update({f"{slot}_Enable": "true" for slot in hours.SLOTS})
    out.update(VARIANTS[variant][1])
    return out


def folder(variant: str, period: str) -> Path:
    return OUT / f"{variant}-{period}"


def run(keep: bool) -> int:
    hours.prepare()
    preset = read_set(STANDARD)
    for period, span in lb.PERIODS.items():
        for v in VARIANTS:
            name = f"cent-{v}-{period}"
            facts = hours.execute(name, "XAUUSDm", inputs_of(v, preset), span, folder(v, period), keep, deposit=DEPOSIT)
            hours.say(facts)
    return 0


def summarise(variant: str, period: str) -> dict | None:
    out = folder(variant, period)
    if not (out / "health.json").exists():
        return None
    return lb.summary(hours.load(out), pd.DataFrame(e2e.read_csv(out / "decisions.csv")), DEPOSIT)


def report() -> str:
    lines = ["# A 10 USD account on a cent account", "", __doc__.split("\n\n", 2)[2], ""]
    lines += [f"Money below is in USD of a {REAL_USD:.0f} USD cent account (the run's figures divided by 100).", ""]
    for period, span in lb.PERIODS.items():
        lines += [
            f"## {'Choosing period' if period == 'choose' else 'Holdout'}: {lb.span_text(span)}",
            "",
            "| Variant | Trades | End | Highest | Lowest | Deepest fall | Risk a trade: median, max | Refused | "
            "Switched off by a loss limit |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for v, (text, _) in VARIANTS.items():
            s = summarise(v, period)
            if s is None:
                lines.append(f"| {v}: {text} | not run | | | | | | | |")
                continue
            lines.append(
                f"| {v}: {text} | {s['trades']} | {s['end'] / 100:.2f} | {s['high'] / 100:.2f} | "
                f"{s['low'] / 100:.2f} | {s['fall_pct']:.1f}% | {s['risk_median']:.2f}%, {s['risk_max']:.2f}% | "
                f"{s['refused']} | {s['off'] or 'no'} |"
            )
        lines.append("")
        for v in VARIANTS:
            s = summarise(v, period)
            if s and s["by_symbol"]:
                lines.append(f"- {v} trades by symbol: " + ", ".join(f"{k} {n}" for k, n in s["by_symbol"].items()))
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["run", "report"])
    parser.add_argument("--keep", action="store_true", help="skip runs that already finished cleanly")
    args = parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if args.stage == "run":
        run(args.keep)
    (OUT / "report.md").write_text(report())
    print(OUT / "report.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
