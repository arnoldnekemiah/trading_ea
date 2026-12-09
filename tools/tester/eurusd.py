"""EURUSD at a bigger size, in the Strategy Tester (2026-12-03, PRD section 16 B52, part 2)

    python -m tools.tester.eurusd probe [--leverage 2000]              # does the tester take that leverage?
    python -m tools.tester.eurusd run [--keep] [--only S0 --only P2]   # the variants x 2 periods, in the lab
    python -m tools.tester.eurusd report                               # out/eurusd/report.md

The owner asked for EURUSD to be traded bigger than gold and BTCUSD, and for the EA's strategies to be tested on
EURUSD "with bigger lot sizes". The size is a risk % per symbol (`RiskPerTradeBySymbol`, PRD section 16 B51), not a
fixed lot. What the trades already made say about each size is the first part (`tools/tester/lots.py`). This is
the second: the EA itself in the tester, with margin, its loss limits and every trade as it overlaps another, in
the variants fixed before any run:

  S0   EURUSD only, E1L + E2 + E3, the owner's low-balance preset as shipped (0.5%, so the smallest lot)
  S2, S5, S10, S20   S0 with RiskPerTradeBySymbol EURUSD=2, 5, 10, 20
  Q1, Q2   E6, the scalper, on EURUSD as built: hours Always and Overlap. From 10,000 USD at 0.5% with the loss
           limits opened, as the hours study ran the other engines, so that its result reads in R
  P0   the owner's whole preset as shipped
  P2, P5   P0 with EURUSD=2, EURUSD=5
  G5   P2 with MinLotMaxRiskPct 5: gold and BTCUSD only while the smallest lot risks at most 5%

S, P and G start from 100 USD. Every run has the leverage of the owner's demo account as far as it is known (it
held 2 lots on about 103 USD), not the tester's usual 1:100, at which 100 USD cannot open 0.1 lots of EURUSD.

Judged on what the size does to the account: whether it survives, how deep it falls, its worst day, the largest
risk on one trade, when the EA switched itself Off. Not on profit: no engine has passed the gate of PRD 9.3 on
EURUSD, a larger size multiplies the result it is given, and more profit in one period proves nothing.
"""

from __future__ import annotations

import argparse
import functools
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from tools.presets import ROOT
from tools.reports import forward
from tools.tester import e2e, hours
from tools.tester import lowbalance as lb
from tools.tester.run import read_set

OUT = ROOT / "out" / "eurusd"
DEPOSIT = hours.OWNER_DEPOSIT
LEVERAGE = 2000
PERIODS = {"choose": hours.CHOOSE, "holdout": hours.HOLDOUT}
PROBE = (date(2026, 6, 1), date(2026, 7, 1))
OTHER_ENGINES = ("E1U", "E5", "E6")
EURUSD_ONLY = {
    **{f"{slot}_Enable": "true" for slot in ("E1L", "E2", "E3")},
    **{f"{slot}_Symbols": "EURUSD" for slot in ("E1L", "E2", "E3")},
    **{f"{slot}_Enable": "false" for slot in OTHER_ENGINES},
}
SCALPER = {"E6_Enable": "true", "E6_Symbols": "EURUSD"}
HOURS = {"Q1": "0", "Q2": "1"}  # ENUM_NK_SCALP_HOURS: Always, Overlap


def own(pct: int) -> dict[str, str]:
    return {"InpRiskPerTradeBySymbol": f"EURUSD={pct}"}


# name: (what it is, the account it runs on, the chart, the deposit, its changes)
VARIANTS: dict[str, tuple[str, str, str, float, dict[str, str]]] = {
    "S0": ("EURUSD only, as shipped (0.5%: the smallest lot)", "owner", "EURUSDm", DEPOSIT, {**EURUSD_ONLY}),
    "S2": ("EURUSD only, EURUSD=2", "owner", "EURUSDm", DEPOSIT, {**EURUSD_ONLY, **own(2)}),
    "S5": ("EURUSD only, EURUSD=5", "owner", "EURUSDm", DEPOSIT, {**EURUSD_ONLY, **own(5)}),
    "S10": ("EURUSD only, EURUSD=10", "owner", "EURUSDm", DEPOSIT, {**EURUSD_ONLY, **own(10)}),
    "S20": ("EURUSD only, EURUSD=20", "owner", "EURUSDm", DEPOSIT, {**EURUSD_ONLY, **own(20)}),
    "Q1": ("E6 on EURUSD, every hour", "research", "EURUSDm", hours.DEPOSIT, {**SCALPER, "E6_Hours": HOURS["Q1"]}),
    "Q2": ("E6 on EURUSD, the overlap", "research", "EURUSDm", hours.DEPOSIT, {**SCALPER, "E6_Hours": HOURS["Q2"]}),
    "P0": ("the whole preset as shipped", "owner", "XAUUSDm", DEPOSIT, {}),
    "P2": ("the whole preset, EURUSD=2", "owner", "XAUUSDm", DEPOSIT, {**own(2)}),
    "P5": ("the whole preset, EURUSD=5", "owner", "XAUUSDm", DEPOSIT, {**own(5)}),
    "G5": (
        "the whole preset, EURUSD=2, smallest lot up to 5%",
        "owner",
        "XAUUSDm",
        DEPOSIT,
        {**own(2), "InpMinLotMaxRiskPct": "5"},
    ),
}
# beside the study, a check of the input itself: on EURUSD alone, RiskPerTradePct 2 must trade as EURUSD=2 does
IDENTITY = ("I2", "S2", {**EURUSD_ONLY, "InpRiskPerTradePct": "2"})


def inputs_of(variant: str, preset: dict[str, str]) -> dict[str, str]:
    """`owner`: the owner's preset and the tester's switches (not its symbol lists), as the low-balance check
    builds them. `research`: the standard preset with the loss limits opened and every engine off, as the hours
    study builds them. Then the variant's changes."""
    _, account, _, _, changes = VARIANTS[variant] if variant in VARIANTS else ("", "owner", "", 0.0, IDENTITY[2])
    if account == "research":
        out = hours.base_inputs()
    else:
        out = dict(preset)
        out.update({k: v for k, v in e2e.BASE.items() if not k.endswith("_Symbols")})
    out.update(changes)
    return out


def folder(variant: str, period: str) -> Path:
    return OUT / f"{variant}-{period}"


def probe(leverage: int) -> int:
    """One month of S0 at the leverage asked for: `hours.execute` reads from the agent's log what the tester
    really used, and says so when it is not that."""
    hours.prepare()
    preset = read_set(hours.OWNER_PRESET)
    out = OUT / f"probe-{leverage}"
    facts = hours.execute(
        f"eurusd-probe-{leverage}",
        "EURUSDm",
        inputs_of("S0", preset),
        PROBE,
        out,
        False,
        deposit=DEPOSIT,
        leverage=leverage,
    )
    hours.say(facts)
    log = (out / "agent.log").read_text() if (out / "agent.log").exists() else ""
    print(f"asked for 1:{leverage}; the tester's log says 1:{e2e.leverage_of(log)}")
    return 0 if not facts["problems"] else 1


def run(keep: bool, only: list[str] | None = None, leverage: int = LEVERAGE) -> int:
    hours.prepare()
    preset = read_set(hours.OWNER_PRESET)
    for period, span in PERIODS.items():
        for v, (_, _, chart, deposit, _) in VARIANTS.items():
            if only and v not in only:
                continue
            name = f"eurusd-{v}-{period}"
            hours.say(
                hours.execute(
                    name, chart, inputs_of(v, preset), span, folder(v, period), keep, deposit=deposit, leverage=leverage
                )
            )
    if not only or IDENTITY[0] in only:
        name = f"eurusd-{IDENTITY[0]}-holdout"
        out = folder(IDENTITY[0], "holdout")
        inputs = inputs_of(IDENTITY[0], preset)
        hours.say(hours.execute(name, "EURUSDm", inputs, hours.HOLDOUT, out, keep, deposit=DEPOSIT, leverage=leverage))
    return 0


def same_trades(a: Path, b: Path) -> str | None:
    """None when two runs took the same trades with the same results; else what differs first."""
    x, y = e2e.read_csv(a / "trades.csv"), e2e.read_csv(b / "trades.csv")
    if not len(x) and not len(y):
        return None if (a / "health.json").exists() and (b / "health.json").exists() else "a run is missing"
    x = x.drop(columns=[c for c in ("ticket",) if c in x.columns]).reset_index(drop=True)
    y = y.drop(columns=[c for c in ("ticket",) if c in y.columns]).reset_index(drop=True)
    if len(x) != len(y):
        return f"{len(x)} trades against {len(y)}"
    if not x.equals(y):
        row = next(i for i in range(len(x)) if not x.iloc[i].equals(y.iloc[i]))
        return f"trade {row + 1} differs"
    return None


def extras(trades: pd.DataFrame, orders: pd.DataFrame, decisions: pd.DataFrame, log: str) -> dict:
    """What the low-balance summary does not hold: EURUSD's own trades and lots, the largest risk a trade really
    carried, the worst day, orders the broker refused for lack of money, positions closed before their stop."""
    out = {
        "eurusd_trades": 0,
        "eurusd_net": 0.0,
        "lot_median": 0.0,
        "lot_max": 0.0,
        "real_risk_max": 0.0,
        "worst_day_pct": 0.0,
        "last_trade": "",
        "no_money": 0,
        "closed_early": 0,
        "leverage": e2e.leverage_of(log),
        "eurusd_refused": {},
    }
    if len(orders) and "retcode_name" in orders.columns:
        out["no_money"] = int(orders.loc[orders["retcode_name"] == "NO_MONEY", "signal_id"].nunique())
    if len(decisions):
        mine = decisions[decisions["symbol"].astype(str).str.startswith("EURUSD")]
        counts, _ = forward.refusals(mine, None)
        out["eurusd_refused"] = dict(counts.most_common(3))
    if trades.empty:
        return out
    r = trades["r"].astype(float)
    # a stop fills at -1R or worse and a moved stop has its own label: an "sl" above -0.98R was closed for it
    out["closed_early"] = int(((trades["exit"] == "sl") & (r > -0.98)).sum())
    out["worst_day_pct"] = e2e.worst_day_pct(trades)
    out["last_trade"] = f"{e2e.to_time(trades['close_time_utc']).max():%Y-%m-%d}"
    eur = trades[trades["base"] == "EURUSD"]
    if len(eur):
        volume = eur["volume"].astype(float)
        stop = (eur["open_price"].astype(float) - eur["initial_sl"].astype(float)).abs()
        risk = volume * stop * 100_000.0 / eur["equity_at_entry"].astype(float) * 100.0
        out.update(
            eurusd_trades=int(len(eur)),
            eurusd_net=float(eur["net"].astype(float).sum()),
            lot_median=float(volume.median()),
            lot_max=float(volume.max()),
            real_risk_max=float(risk.max()),
        )
    return out


@functools.cache  # a whole-preset run's decisions are 100 MB and more: read once
def summarise(variant: str, period: str) -> dict | None:
    out = folder(variant, period)
    if not (out / "health.json").exists():
        return None
    trades = hours.load(out)
    decisions = e2e.read_csv(out / "decisions.csv")
    deposit = VARIANTS[variant][3] if variant in VARIANTS else DEPOSIT
    log = (out / "agent.log").read_text() if (out / "agent.log").exists() else ""
    facts = lb.summary(trades, pd.DataFrame(decisions), deposit)
    facts.update(extras(trades, e2e.read_csv(out / "orders.csv"), decisions, log))
    facts["score"] = hours.score(trades)
    return facts


def span_text(span: tuple[date, date]) -> str:
    return f"{span[0]} to {span[1]}"


ACCOUNT_HEAD = (
    "| Variant | Trades | End | Highest | Deepest fall | Worst day | EURUSD: trades, result | EURUSD lots: median, "
    "largest | Largest risk on one EURUSD trade | Refused | No money | Closed before its stop | Last trade closed | "
    "Switched off by a loss limit |"
)


def account_row(v: str, s: dict | None) -> str:
    text = VARIANTS[v][0]
    if s is None:
        return f"| {v}: {text} | not run | | | | | | | | | | | | |"
    return (
        f"| {v}: {text} | {s['trades']} | {s['end']:.2f} | {s['high']:.2f} | {s['fall_pct']:.0f}% | "
        f"{s['worst_day_pct']:.1f}% | {s['eurusd_trades']}, {s['eurusd_net']:+.2f} | {s['lot_median']:.2f}, "
        f"{s['lot_max']:.2f} | {s['real_risk_max']:.1f}% | {s['refused']} | {s['no_money']} | {s['closed_early']} | "
        f"{s['last_trade'] or 'none'} | {s['off'] or 'no'} |"
    )


def report() -> str:
    lines = ["# EURUSD at a bigger size, in the Strategy Tester", "", __doc__.split("\n\n", 2)[2].rstrip(), ""]
    seen = sorted({s["leverage"] for v in VARIANTS for p in PERIODS if (s := summarise(v, p)) and s["leverage"]})
    lines += [
        "Leverage of the runs, from the tester's own log: " + (", ".join(f"1:{n}" for n in seen) or "no run yet") + "."
    ]
    for group, title in (("S", "EURUSD only (E1L + E2 + E3)"), ("PG", "The owner's whole preset")):
        for period, span in PERIODS.items():
            lines += [
                "",
                f"## {title}, {'choosing period' if period == 'choose' else 'holdout'}: {span_text(span)}, from "
                f"{DEPOSIT:.0f} USD",
                "",
                ACCOUNT_HEAD,
                "|" + "---|" * 14,
            ]
            names = [v for v in VARIANTS if v[0] in group]
            lines += [account_row(v, summarise(v, period)) for v in names]
            lines.append("")
            for v in names:
                s = summarise(v, period)
                if s and group == "PG" and s["by_symbol"]:
                    lines.append(f"- {v} trades by symbol: " + ", ".join(f"{k} {n}" for k, n in s["by_symbol"].items()))
                if s and s["eurusd_refused"]:
                    why = "; ".join(f"{n} x {k}" for k, n in s["eurusd_refused"].items())
                    lines.append(f"- {v}, EURUSD signals refused, the three commonest reasons: {why}")
    lines += [
        "",
        f"## E6, the scalper, on EURUSD as built: from {hours.DEPOSIT:,.0f} USD at 0.5% a trade, loss limits opened",
        "",
        "| Variant | Period | Trades | Won | Profit factor | Total R | t | R with the spread 1.5 times wider | Deepest "
        "fall at 0.5% a trade |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for v in ("Q1", "Q2"):
        for period, span in PERIODS.items():
            s = summarise(v, period)
            if s is None:
                lines.append(f"| {v}: {VARIANTS[v][0]} | {span_text(span)} | not run | | | | | | |")
                continue
            k = s["score"]
            lines.append(
                f"| {v}: {VARIANTS[v][0]} | {span_text(span)} | {k['trades']} | {k['win_rate'] * 100:.0f}% | "
                f"{k['profit_factor']:.2f} | {k['total_r']:+.1f} | {k['t']:.2f} | {k['stressed_r']:+.1f} | "
                f"{k['drawdown_pct']:.1f}% |"
            )
    check = same_trades(folder(IDENTITY[0], "holdout"), folder(IDENTITY[1], "holdout"))
    ran = (folder(IDENTITY[0], "holdout") / "health.json").exists()
    lines += [
        "",
        "## A check of the input itself",
        "",
        "On EURUSD alone, `RiskPerTradePct` 2 and `RiskPerTradeBySymbol` EURUSD=2 must take the same trades with the "
        "same results (holdout): "
        + ("not run." if not ran else "they do." if check is None else f"THEY DO NOT: {check}."),
        "",
        "`Refused` counts signals the risk rules turned down. `No money`: signals whose order the broker refused for "
        "lack of margin. `Closed before its stop`: a position that ended as a stop at better than -0.98R, which is "
        "the broker closing it. `Deepest fall` is from a high of the balance to a later low, on closed trades. "
        "`Largest risk` is the lot times the stop, in % of the equity when the trade opened.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["probe", "run", "report"])
    parser.add_argument("--keep", action="store_true", help="skip runs that already finished cleanly")
    parser.add_argument("--only", action="append", default=[], choices=[*VARIANTS, IDENTITY[0]])
    parser.add_argument("--leverage", type=int, default=LEVERAGE, help="the account's leverage in the tester")
    args = parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if args.stage == "probe":
        return probe(args.leverage)
    if args.stage == "run":
        run(args.keep, args.only, args.leverage)
    (OUT / "report.md").write_text(report())
    print(OUT / "report.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
