"""Is there a safer version of the low-balance preset? (2026-11-20, before version 0.9.1 ships; run again on
2026-12-02 with version 0.12.0 and the variant E that then became the shipped preset, PRD section 16 B46)

    python -m tools.tester.lowbalance run [--keep] [--only A --only E]   # variants x 2 periods in the lab's tester
    python -m tools.tester.lowbalance report           # out/lowbalance/report.md

Until 0.11.0 the shipped exness-low-balance preset let the minimum lot risk up to 20% of the account on one trade,
with two open trades a pair and a loss limit of 40% a day. In two days of real use that moved a 100-160 USD demo
account by +51 and then -47 USD on single gold breakouts, and on 2026-12-01 it took 40% of the owner's real account
in one day. This runs the owner's own settings (every engine on) from 100 USD, on the choosing period and on the
holdout, in five variants fixed before their runs:

  A  the preset as shipped until 0.11.0: the minimum lot while it risks at most 20%; 40% a day
  B  the minimum lot only while it risks at most 5%; one open trade a pair; open risk capped at 25%
  C  B with 3% instead of 5%
  D  C without the four pairs that lost in both periods of the hours check (E1L GBPUSD, E2 GBPUSD, E3 EURUSD,
     E3 USDJPY)
  E  the preset as shipped from 0.12.0: the minimum lot while it risks at most 10%; 20% a day; no trade whose
     stop-out would pass a loss limit (EntryWithinLossLimits)

Judged on whether the account survives and how deep it falls, not on profit: no engine has a proven edge, so a
variant that makes more money in one period proves nothing. A to D change nothing in a preset; E is the owner's
decision of 2026-12-02 (PRD section 16 B33, B46). E's first run, on 0.12.0, ended in Auto just under the drawdown
limit with every signal refused; from 0.12.1 the EA switches itself Off there (B50), which is the run kept here.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from tools.presets import ROOT
from tools.tester import e2e, hours
from tools.tester.run import read_set

OUT = ROOT / "out" / "lowbalance"
DEPOSIT = hours.OWNER_DEPOSIT
PERIODS = {"choose": hours.CHOOSE, "holdout": hours.HOLDOUT}
SAFER = {"InpMaxOpenTradesPerSymbol": "1", "InpMaxOpenRiskPct": "25"}
FEWER = {"E1L_Symbols": "XAUUSD,EURUSD,USDJPY", "E2_Symbols": "XAUUSD,EURUSD,USDJPY", "E3_Symbols": "XAUUSD,GBPUSD"}
# what the owner's preset held when A to D were fixed (0.9.1 to 0.11.0). They are pinned here: the preset itself
# changed with 0.12.0 (B46), and A to D must stay the variants that were decided
AS_RUN = {"InpMinLotMaxRiskPct": "20", "InpMaxDailyLossPct": "40", "InpEntryWithinLossLimits": "false"}
VARIANTS: dict[str, tuple[str, dict[str, str]]] = {
    "A": ("as shipped until 0.11.0: minimum lot up to 20% risk, 2 open a pair, 40% a day", {**AS_RUN}),
    "B": ("minimum lot up to 5%, 1 open a pair, open risk 25%", {**AS_RUN, "InpMinLotMaxRiskPct": "5", **SAFER}),
    "C": ("minimum lot up to 3%, 1 open a pair, open risk 25%", {**AS_RUN, "InpMinLotMaxRiskPct": "3", **SAFER}),
    "D": ("C without the four losing pairs", {**AS_RUN, "InpMinLotMaxRiskPct": "3", **SAFER, **FEWER}),
    "E": ("as shipped from 0.12.0: minimum lot up to 10% risk, 20% a day, no trade past a loss limit", {}),
}


def inputs_of(variant: str, preset: dict[str, str]) -> dict[str, str]:
    """The owner's preset, the tester's switches (not its symbol lists), then the variant's changes."""
    out = dict(preset)
    out.update({k: v for k, v in e2e.BASE.items() if not k.endswith("_Symbols")})
    out.update(VARIANTS[variant][1])
    return out


def folder(variant: str, period: str) -> Path:
    return OUT / f"{variant}-{period}"


def run(keep: bool, only: list[str] | None = None) -> int:
    hours.prepare()
    preset = read_set(hours.OWNER_PRESET)
    for period, span in PERIODS.items():
        for v in VARIANTS:
            if only and v not in only:
                continue
            name = f"lowbal-{v}-{period}"
            hours.say(
                hours.execute(name, "XAUUSDm", inputs_of(v, preset), span, folder(v, period), keep, deposit=DEPOSIT)
            )
    return 0


def summary(trades: pd.DataFrame, decisions: pd.DataFrame, deposit: float = DEPOSIT) -> dict:
    """What the account went through, from the EA's own journals: the balance after each closed trade, the deepest
    fall from a high, and whether a loss limit switched the EA off (it then stays off for the rest of the run)."""
    reason = decisions["reason"].astype(str) if len(decisions) else pd.Series([], dtype=str)
    off = decisions[reason.str.startswith("mode Auto -> Off:")] if len(decisions) else decisions
    out = {
        "trades": int(len(trades)),
        "end": deposit,
        "low": deposit,
        "high": deposit,
        "fall_pct": 0.0,
        "risk_median": 0.0,
        "risk_max": 0.0,
        "refused": int(reason.str.contains("blocked (risk)", regex=False).sum()),
        "off": None if off.empty else f"{str(off.iloc[0]['time_utc'])[:10]} ({str(off.iloc[0]['reason'])[18:]})",
        "by_symbol": {},
    }
    if trades.empty:
        return out
    t = trades.sort_values("close_time_utc")
    balance = deposit + t["net"].astype(float).cumsum()
    path = pd.concat([pd.Series([deposit]), balance], ignore_index=True)
    high = path.cummax()
    out.update(
        end=float(path.iloc[-1]),
        low=float(path.min()),
        high=float(path.max()),
        fall_pct=float(((high - path) / high).max() * 100),
        risk_median=float(t["risk_pct"].median()),
        risk_max=float(t["risk_pct"].max()),
        by_symbol={k: int(v) for k, v in t["base"].value_counts().items()},
    )
    return out


def summarise(variant: str, period: str) -> dict | None:
    out = folder(variant, period)
    if not (out / "health.json").exists():
        return None
    decisions = e2e.read_csv(out / "decisions.csv")
    return summary(hours.load(out), pd.DataFrame(decisions))


def span_text(span: tuple[date, date]) -> str:
    return f"{span[0]} to {span[1]}"


def report() -> str:
    lines = ["# The low-balance preset: is there a safer version?", "", __doc__.split("\n\n", 2)[2], ""]
    for period, span in PERIODS.items():
        lines += [
            f"## {'Choosing period' if period == 'choose' else 'Holdout'}: {span_text(span)}, from {DEPOSIT:.0f} USD",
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
                f"| {v}: {text} | {s['trades']} | {s['end']:.2f} | {s['high']:.2f} | {s['low']:.2f} | "
                f"{s['fall_pct']:.0f}% | {s['risk_median']:.1f}%, {s['risk_max']:.1f}% | {s['refused']} | "
                f"{s['off'] or 'no'} |"
            )
        lines.append("")
        for v in VARIANTS:
            s = summarise(v, period)
            if s and s["by_symbol"]:
                lines.append(f"- {v} trades by symbol: " + ", ".join(f"{k} {n}" for k, n in s["by_symbol"].items()))
        lines.append("")
    lines += [
        "`Refused` counts signals the risk rules turned down (mostly: the minimum lot would risk more than the cap).",
        "`Deepest fall` is from a high of the balance to a later low, on closed trades.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["run", "report"])
    parser.add_argument("--keep", action="store_true", help="skip runs that already finished cleanly")
    parser.add_argument("--only", action="append", default=[], choices=list(VARIANTS), help="run only these variants")
    args = parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if args.stage == "run":
        run(args.keep, args.only)
    (OUT / "report.md").write_text(report())
    print(OUT / "report.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
