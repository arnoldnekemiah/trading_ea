"""Engine E6, the owner build's overlap scalper, in the lab's Strategy Tester (PRD 16 B34, 2026-11-21).

    python -m tools.tester.scalper run [--keep]     # 2 accounts x 2 periods, build/ex5/NeketraderEA_Owner.ex5
    python -m tools.tester.scalper report           # out/scalper/report.md

The owner asked for a scalper for the London-New York overlap on the owner's own demo account. The lab chose gold,
the pullback rule, a 1R target and out within 60 minutes (docs/strategy-search.md, fourth search); it failed the
gate. This runs the owner build with only E6 switched on, from bars the EA reads itself, to check that the EA
trades what the lab traded and keeps its own rules:

  standard  the shipped standard preset from 10,000 USD: 0.5% a trade, loss limits 2% a day and 10% drawdown
  owner     the owner's own low-balance preset (licence lines left out) from 100 USD, as on the owner's demo:
            the smallest lot while it risks at most 20%, loss limits 40% a day and 60% drawdown

Checked: the health checks of the other tester runs (log, every order with its SL and TP); every entry inside
13:00-15:45 London (sent within a minute of the bar's close); every trade out by 16:00 London; at most E6_TradesPerDay
trades a day; the trades and R of the standard run against the lab's for the same days. Nothing is attached to a
live chart: the lab terminal runs the Strategy Tester only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from tools import package
from tools.presets import NOT_IN_PRESETS, ROOT
from tools.tester import e2e, hours
from tools.tester import lowbalance as lb
from tools.tester.run import read_set

OUT = ROOT / "out" / "scalper"
OWNER_EA = ROOT / "build" / "ex5" / "NeketraderEA_Owner.ex5"
OWNER_SOURCE = ROOT / "mql5" / "Experts" / "Neke" / "NeketraderEA_Owner.mq5"
EXPERT = "Neke\\NeketraderEA_Owner.ex5"
STANDARD = ROOT / "mql5" / "Presets" / "Neke" / "exness-standard.set"
TRADES_PER_DAY = 4
SLOTS = ("E1L", "E1U", "E2", "E3", "E5")
ACCOUNTS: dict[str, tuple[str, float]] = {
    "standard": ("the standard preset, 10,000 USD", 10_000.0),
    "owner": ("the owner's low-balance preset, 100 USD", 100.0),
}
LONDON = "Europe/London"


def inputs_of(account: str) -> dict[str, str]:
    """The account's preset, the tester's switches (not its symbol lists), every engine off but E6."""
    if account == "standard":
        out = read_set(STANDARD)
    else:
        out = {k: v for k, v in read_set(hours.OWNER_PRESET).items() if k not in NOT_IN_PRESETS}
    out.update({k: v for k, v in e2e.BASE.items() if not k.endswith("_Symbols")})
    out.update({f"{slot}_Enable": "false" for slot in SLOTS})
    out.update({"E6_Enable": "true", "E6_Symbols": "XAUUSD"})
    return out


def folder(account: str, period: str) -> Path:
    return OUT / f"{account}-{period}"


SHARED = OUT / "shared-holdout"


def shared_inputs() -> dict[str, str]:
    """E6 and E1U both on gold, the standard preset: E6's own daily count must not take E1U's turn, nor E1U's E6's."""
    out = inputs_of("standard")
    out.update({"E1U_Enable": "true", "E1U_Symbols": "XAUUSD"})
    return out


def shared_problems(trades: pd.DataFrame, decisions: pd.DataFrame) -> tuple[dict, list[str]]:
    """What the run with both engines shows: trades per engine, days both traded, and any refusal of one engine's
    signal because of the other's trades (there must be none)."""
    problems: list[str] = []
    e6 = trades[trades["engine"] == "overlap_scalper"] if len(trades) else trades
    e1 = trades[trades["engine"] == "range_breakout_us"] if len(trades) else trades
    if len(e6):
        problems += rule_problems(e6)
    if len(e1) and (e1.groupby(e1["open_time_utc"].dt.normalize()).size() > 1).any():
        problems.append("E1U traded more than once on a day")
    reason = decisions["reason"].astype(str) if len(decisions) else pd.Series([], dtype=str)
    crossed = 0
    if len(decisions):
        e1_by_e6 = (decisions["engine"] == "range_breakout_us") & reason.str.contains("(by E6", regex=False)
        e6_by_e1 = (decisions["engine"] == "overlap_scalper") & reason.str.contains("(by E1", regex=False)
        crossed = int((e1_by_e6 | e6_by_e1).sum())
    if crossed:
        problems.append(f"{crossed} signals refused because of the other engine's daily count")
    both = 0
    if len(e6) and len(e1):
        both = len(set(e6["open_time_utc"].dt.normalize()) & set(e1["open_time_utc"].dt.normalize()))
    return {"e6": int(len(e6)), "e1u": int(len(e1)), "both_days": both, "crossed": crossed}, problems


def prepare() -> None:
    package.check_fresh(OWNER_EA, [OWNER_SOURCE, *package.sources()])
    hours.prepare()


def run(keep: bool) -> int:
    prepare()
    for period, span in lb.PERIODS.items():
        for account, (_, deposit) in ACCOUNTS.items():
            facts = hours.execute(
                f"scalper-{account}-{period}",
                "XAUUSDm",
                inputs_of(account),
                span,
                folder(account, period),
                keep,
                deposit=deposit,
                expert=EXPERT,
            )
            hours.say(facts)
    hours.say(
        hours.execute(
            "scalper-shared-holdout", "XAUUSDm", shared_inputs(), lb.PERIODS["holdout"], SHARED, keep, expert=EXPERT
        )
    )
    return 0


def rule_problems(trades: pd.DataFrame, per_day: int = TRADES_PER_DAY) -> list[str]:
    """E6's own rules, on the EA's trade journal: London hours, the exit, the daily count."""
    out: list[str] = []
    if trades.empty:
        return out
    t = trades[trades["engine"] == "overlap_scalper"] if "engine" in trades else trades
    others = len(trades) - len(t)
    if others:
        out.append(f"{others} trades of other engines")
    opened = t["open_time_utc"].dt.tz_convert(LONDON)
    closed = t["close_time_utc"].dt.tz_convert(LONDON)
    m_open = opened.dt.hour * 60 + opened.dt.minute
    bad_open = t[(m_open <= 13 * 60) | (m_open > 15 * 60 + 46)]
    if len(bad_open):
        out.append(f"{len(bad_open)} entries outside 13:00-15:45 London, first {bad_open['open_time_utc'].iloc[0]}")
    late = t[(closed.dt.normalize() != opened.dt.normalize()) | (closed.dt.hour * 60 + closed.dt.minute > 16 * 60 + 1)]
    if len(late):
        out.append(f"{len(late)} trades still open after 16:00 London, first {late['open_time_utc'].iloc[0]}")
    held = (t["close_time_utc"] - t["open_time_utc"]).dt.total_seconds() / 60
    if (held > 62).any():
        out.append(f"{int((held > 62).sum())} trades held over 60 minutes")
    per = t.groupby(t["open_time_utc"].dt.normalize()).size()
    if (per > per_day).any():
        out.append(f"{int((per > per_day).sum())} days with more than {per_day} trades")
    return out


def lab_trades(period: str) -> pd.DataFrame:
    """The lab's trades of the chosen setting (pullback, 1R, 60 minutes), on gold."""
    from tools.research import lab  # noqa: PLC0415

    t = lab.load("choose" if period == "choose" else "holdout", "overlap_scalp", "XAUUSD")
    if t.empty:
        return t
    return t[t["key"] == lab.GRIDS["overlap_scalp"][1].key()]


def against_lab(ea: pd.DataFrame, period: str) -> dict | None:
    """Trades and R of the EA and the lab on the days both cover."""
    lab_t = lab_trades(period)
    if ea.empty or lab_t.empty:
        return None
    a = max(ea["open_time_utc"].min(), lab_t["open_time"].min()).normalize()
    b = min(ea["open_time_utc"].max(), lab_t["open_time"].max()).normalize()
    e = ea[(ea["open_time_utc"] >= a) & (ea["open_time_utc"] < b)]
    k = lab_t[(lab_t["open_time"] >= a) & (lab_t["open_time"] < b)]
    same = len(set(e["open_time_utc"].dt.floor("5min")) & set(k["open_time"].dt.floor("5min")))
    return {
        "from": str(a.date()),
        "to": str(b.date()),
        "ea_trades": int(len(e)),
        "lab_trades": int(len(k)),
        "same_bar": same,
        "ea_r": float(e["r"].astype(float).sum()),
        "lab_r": float(k["r_net"].astype(float).sum()),
        "ea_win": float((e["r"].astype(float) > 0).mean()) if len(e) else 0.0,
        "lab_win": float((k["r_net"].astype(float) > 0).mean()) if len(k) else 0.0,
    }


def summarise(account: str, period: str) -> dict | None:
    out = folder(account, period)
    if not (out / "health.json").exists():
        return None
    trades = hours.load(out)
    decisions = pd.DataFrame(e2e.read_csv(out / "decisions.csv"))
    s = lb.summary(trades, decisions, ACCOUNTS[account][1])
    health = __import__("json").loads((out / "health.json").read_text())
    s["problems"] = list(health["problems"]) + rule_problems(trades)
    s["sum_r"] = float(trades["r"].astype(float).sum()) if len(trades) else 0.0
    s["win"] = float((trades["r"].astype(float) > 0).mean()) if len(trades) else 0.0
    s["lab"] = against_lab(trades, period) if account == "standard" else None
    return s


def report() -> str:
    lines = ["# Engine E6, the overlap scalper, in the Strategy Tester", "", __doc__.split("\n\n", 2)[2], ""]
    for period, span in lb.PERIODS.items():
        lines += [
            f"## {'Choosing period' if period == 'choose' else 'Holdout'}: {lb.span_text(span)}",
            "",
            "| Account | Trades | Win | Total R | End | Lowest | Deepest fall | Risk a trade: median, max | Refused | "
            "Switched off by a loss limit | Checks |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for account, (text, _) in ACCOUNTS.items():
            s = summarise(account, period)
            if s is None:
                lines.append(f"| {text} | not run | | | | | | | | | |")
                continue
            checks = "pass" if not s["problems"] else "; ".join(s["problems"][:3])
            lines.append(
                f"| {text} | {s['trades']} | {s['win'] * 100:.0f}% | {s['sum_r']:+.1f} | {s['end']:.2f} | "
                f"{s['low']:.2f} | {s['fall_pct']:.1f}% | {s['risk_median']:.2f}%, {s['risk_max']:.2f}% | "
                f"{s['refused']} | {s['off'] or 'no'} | {checks} |"
            )
        s = summarise("standard", period)
        if s and s["lab"]:
            c = s["lab"]
            lines += [
                "",
                f"Against the lab on the same days ({c['from']} to {c['to']}): the EA {c['ea_trades']} trades, "
                f"{c['ea_r']:+.1f}R, {c['ea_win'] * 100:.0f}% won; the lab {c['lab_trades']} trades, "
                f"{c['lab_r']:+.1f}R, {c['lab_win'] * 100:.0f}% won; {c['same_bar']} trades entered on the same bar "
                "in both.",
            ]
        lines.append("")
    if (SHARED / "health.json").exists():
        health = __import__("json").loads((SHARED / "health.json").read_text())
        facts, problems = shared_problems(hours.load(SHARED), pd.DataFrame(e2e.read_csv(SHARED / "decisions.csv")))
        problems = list(health["problems"]) + problems
        lines += [
            "## E6 and E1U both on gold (holdout, standard preset, 10,000 USD)",
            "",
            f"E6 {facts['e6']} trades, E1U {facts['e1u']}; both traded on {facts['both_days']} days; signals refused "
            f"because of the other engine's daily count: {facts['crossed']}. Checks: "
            + ("pass" if not problems else "; ".join(problems[:3])),
            "",
        ]
    lines += [
        "`Total R` is from the EA's journal (after spread and swap). `Refused`: signals the risk rules turned down.",
        "",
    ]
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
