"""Group exits: which values for the defaults? (PRD 16 B39, 2026-11-27)

    python -m tools.tester.groups run [--keep]     # 5 variants x 2 periods in the lab's Strategy Tester
    python -m tools.tester.groups report           # out/groups/report.md

The owner decided that the group exits ship switched on (B39) with up to 6 positions a symbol (B40). This chooses
their default values, and measures what they do, on the six combinations of `tools/tester/selected.py` with the
EA's new counts: 6 open a symbol, 6 in all, 6 trades a pair a day, open risk capped at 2%, no adding to a group in
loss. Five variants, fixed before any run; only the group exits differ:

  N   group exits off
  G1  total take-profit 2R, total stop-loss 0.6R, lock 0.25R from 1R on
  G2  no take-profit, total stop-loss 0.6R, lock 0.25R from 1R on
  G3  total take-profit 3R, no stop-loss, lock 0.5R from 1.5R on
  G4  the lock alone: 0.25R from 1R on

R is the group's: what its positions have made together, over what they risked at their first stops together.
10,000 USD, 0.5% a trade, the loss limits opened so that no run stops part-way, model "1 minute OHLC", on the
choosing period (2023-01-02 to 2025-10-15) and the holdout (2025-10-16 to 2026-11-01).

The default is the variant with the most R on the choosing period among G1 to G4 (they ship on, by the owner's
decision, whether or not one beats N); the holdout then says what that choice did on a year it was not chosen on.
The six themselves were picked on both periods (`docs/selected-check.md`), so every row is flattered alike: the
comparison between the rows is what counts.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from tools.presets import ROOT, default_inputs
from tools.tester import hours, selected

OUT = ROOT / "out" / "groups"
PERIODS = selected.PERIODS
# the EA's new defaults for the counts (B40), read from the EA itself, over the pinned counts of the tester tools
B40 = ("InpMaxOpenTradesTotal", "InpMaxOpenTradesPerSymbol", "InpMaxTradesPerSymbolPerDay", "InpMaxOpenRiskPct")
OFF = {"InpGroupExits": "false"}


def exits(tp: float, sl: float, lock_at: float, lock: float) -> dict[str, str]:
    return {
        "InpGroupExits": "true",
        "InpGroupTakeProfitR": f"{tp:g}",
        "InpGroupStopLossR": f"{sl:g}",
        "InpGroupLockAtR": f"{lock_at:g}",
        "InpGroupLockR": f"{lock:g}",
    }


VARIANTS: dict[str, tuple[str, dict[str, str]]] = {
    "N": ("group exits off", OFF),
    "G1": ("total take-profit 2R, total stop-loss 0.6R, lock 0.25R from 1R", exits(2.0, 0.6, 1.0, 0.25)),
    "G2": ("no take-profit, total stop-loss 0.6R, lock 0.25R from 1R", exits(0.0, 0.6, 1.0, 0.25)),
    "G3": ("total take-profit 3R, no stop-loss, lock 0.5R from 1.5R", exits(3.0, 0.0, 1.5, 0.5)),
    "G4": ("the lock alone: 0.25R from 1R", exits(0.0, 0.0, 1.0, 0.25)),
}


def inputs_of(variant: str) -> dict[str, str]:
    out = selected.inputs_of("A")
    defaults = default_inputs()
    out.update({k: str(defaults[k]) for k in B40})
    out.update(VARIANTS[variant][1])
    return out


def folder(variant: str, period: str) -> Path:
    return OUT / f"{variant}-{period}"


def run(keep: bool) -> int:
    hours.prepare()
    for period, span in PERIODS.items():
        for v in VARIANTS:
            name = f"groups-{v}-{period}"
            hours.say(hours.execute(name, "XAUUSDm", inputs_of(v), span, folder(v, period), keep))
    return 0


def trades_of(variant: str, period: str) -> pd.DataFrame | None:
    out = folder(variant, period)
    if not (out / "health.json").exists():
        return None
    return hours.load(out)


def most_open(trades: pd.DataFrame) -> int:
    """The most positions open at once on one symbol."""
    best = 0
    for _, group in trades.sort_values("open_time_utc").groupby("base"):
        closes: list = []
        for row in group.itertuples():
            closes = [c for c in closes if c > row.open_time_utc]
            closes.append(row.close_time_utc)
            best = max(best, len(closes))
    return best


def chosen() -> str | None:
    """The default: the most R on the choosing period among the variants with group exits."""
    best, best_r = None, None
    for v in VARIANTS:
        t = trades_of(v, "choose")
        if v == "N" or t is None:
            continue
        r = float(t["r"].astype(float).sum()) if len(t) else 0.0
        if best_r is None or r > best_r:
            best, best_r = v, r
    return best


def report() -> str:
    lines = ["# Group exits: which values for the defaults?", "", __doc__.split("\n\n", 2)[2], ""]
    for period, span in PERIODS.items():
        title = "Choosing period" if period == "choose" else "Holdout"
        lines += [f"## {title}: {span[0]} to {span[1]}", ""]
        lines += [f"| Variant | {selected.HEAD} | Most open a symbol | Closed by the group |", "|" + "---|" * 10]
        for v, (text, _) in VARIANTS.items():
            t = trades_of(v, period)
            if t is None:
                lines.append(f"| {v}: {text} | not run | | | | | | | | |")
                continue
            by_group = t["exit"].isin(["group_tp", "group_sl"]) if len(t) else pd.Series(dtype=bool)
            tp = int((t["exit"] == "group_tp").sum()) if len(t) else 0
            sl = int((t["exit"] == "group_sl").sum()) if len(t) else 0
            note = f"{int(by_group.sum())} (take-profit {tp}, stop-loss {sl})"
            lines.append(f"| {v}: {text} | {selected.row(hours.score(t))} | {most_open(t) if len(t) else 0} | {note} |")
        lines.append("")
    pick = chosen()
    if pick is not None:
        lines += [f"**Chosen for the defaults: {pick}** ({VARIANTS[pick][0]}).", ""]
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
