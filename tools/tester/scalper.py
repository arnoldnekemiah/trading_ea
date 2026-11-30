"""Engine E6, the scalper, in the lab's Strategy Tester (PRD 7.2 E6, 16 B34-B37).

    python -m tools.tester.scalper run [--keep]     # the runs below, build/ex5/NeketraderEA.ex5
    python -m tools.tester.scalper report           # out/scalper/report.md

E6 is part of the one EA (B36), off by default. Its rule was chosen in the lab for gold in the London-New York overlap
(pullback, a 1R target, out within 60 minutes; docs/strategy-search.md, fourth search) and failed the gate. Since
B37 it scalps at every hour by default (Hours Always); Hours Overlap keeps the tested window. This runs the EA with E6
on, from bars the EA reads itself, to check that it trades what the lab traded and keeps its own rules:

  standard  the shipped standard preset from 10,000 USD: 0.5% a trade, loss limits 2% a day and 10% drawdown
  owner     the owner's own low-balance preset (licence lines left out) from 100 USD, as on the owner's demo:
            the smallest lot while it risks at most 20%, loss limits 40% a day and 60% drawdown

Checked: the health checks of the other tester runs (log, every order with its SL and TP); every trade out within 60
minutes; at most E6_TradesPerDay trades a day on each symbol; with Hours Overlap also every entry inside 13:00-15:45
London on a weekday and every trade out by 16:00 London; the trades and R of the standard runs against the lab's for
the same days. Nothing is attached to a live chart: the lab terminal runs the Strategy Tester only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

import pandas as pd

from tools import package
from tools.presets import NOT_IN_PRESETS, ROOT
from tools.tester import e2e, hours
from tools.tester import lowbalance as lb
from tools.tester.run import read_set

OUT = ROOT / "out" / "scalper"
EA = package.EA_BUILT
EXPERT = "Neke\\NeketraderEA.ex5"
STANDARD = ROOT / "mql5" / "Presets" / "Neke" / "exness-standard.set"
TRADES_PER_DAY = 4
E6_SYMBOLS = "XAUUSD,BTCUSD"  # E6's default (EngineInputs.mqh)
HOURS = {"always": "0", "overlap": "1"}  # ENUM_NK_SCALP_HOURS
SLOTS = ("E1L", "E1U", "E2", "E3", "E5")
ACCOUNTS: dict[str, tuple[str, float]] = {
    "standard": ("the standard preset, 10,000 USD", 10_000.0),
    "owner": ("the owner's low-balance preset, 100 USD", 100.0),
}
# folder: (account, E6 symbols, period, hours); only E6 is on
RUNS: dict[str, tuple[str, str, str, str]] = {
    "always-standard-choose": ("standard", E6_SYMBOLS, "choose", "always"),
    "always-standard-holdout": ("standard", E6_SYMBOLS, "holdout", "always"),
    "always-owner-holdout": ("owner", E6_SYMBOLS, "holdout", "always"),
    # the tested window, as it ran before B36 and B37 (gold, holdout: 415 trades, +3.5R): it must not change
    "overlap-standard-holdout": ("standard", "XAUUSD", "holdout", "overlap"),
}
LONDON = "Europe/London"


def inputs_of(account: str, symbols: str = E6_SYMBOLS, when: str = "always") -> dict[str, str]:
    """The account's preset, the tester's switches (not its symbol lists), every engine off but E6."""
    if account == "standard":
        out = e2e.standard_preset()
    else:
        out = {k: v for k, v in read_set(hours.OWNER_PRESET).items() if k not in NOT_IN_PRESETS}
    out.update({k: v for k, v in e2e.BASE.items() if not k.endswith("_Symbols")})
    out.update({f"{slot}_Enable": "false" for slot in SLOTS})
    out.update({"E6_Enable": "true", "E6_Symbols": symbols, "E6_Hours": HOURS[when]})
    return out


def chart_of(symbols: str) -> str:
    return "BTCUSDm" if symbols == "BTCUSD" else "XAUUSDm"


SHARED = OUT / "shared-holdout"
FULL = OUT / "owner-full-holdout"
FULL_PAIRS = 17  # the owner's 15 engine-symbol pairs and E6 on two symbols (PRD 16 B35, B36)


def shared_inputs() -> dict[str, str]:
    """E6 and E1U both on gold, the standard preset: E6's own daily count must not take E1U's turn, nor E1U's E6's."""
    out = inputs_of("standard", "XAUUSD")
    out.update({"E1U_Enable": "true", "E1U_Symbols": "XAUUSD"})
    return out


def full_inputs() -> dict[str, str]:
    """The owner's preset as saved, its engines and symbol lists (licence lines left out), and E6 on both symbols:
    the 17 pairs the owner will run, over the 16 the customer EA allows."""
    out = {k: v for k, v in read_set(hours.OWNER_PRESET).items() if k not in NOT_IN_PRESETS}
    out.update({k: v for k, v in e2e.BASE.items() if not k.endswith("_Symbols")})
    out.update({"E6_Enable": "true", "E6_Symbols": E6_SYMBOLS, "E6_Hours": HOURS["always"]})
    return out


def shared_problems(trades: pd.DataFrame, decisions: pd.DataFrame) -> tuple[dict, list[str]]:
    """What the run with both engines shows: trades per engine, days both traded, and any refusal of one engine's
    signal because of the other's trades (there must be none)."""
    problems: list[str] = []
    e6 = trades[trades["engine"] == "overlap_scalper"] if len(trades) else trades
    e1 = trades[trades["engine"] == "range_breakout_us"] if len(trades) else trades
    if len(e6):
        problems += rule_problems(e6, hours="always")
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


def started_pairs(log: str) -> int | None:
    """The pair count of the EA's start line ("... started: mode Auto, 17 engine-symbol pair(s) ...")."""
    m = re.search(r"started: mode \w+, (\d+) engine-symbol pair", log)
    return int(m.group(1)) if m else None


def full_problems(log: str, trades: pd.DataFrame) -> tuple[dict, list[str]]:
    problems: list[str] = []
    pairs = started_pairs(log)
    if pairs != FULL_PAIRS:
        problems.append(f"started with {pairs} pairs, not {FULL_PAIRS}")
    if "too many engine-symbol pairs" in log:
        problems.append("refused: too many engine-symbol pairs")
    e6 = trades[trades["engine"] == "overlap_scalper"] if len(trades) else trades
    if len(e6):
        problems += rule_problems(e6, hours="always")
    by_engine = {str(k): int(v) for k, v in trades["engine"].value_counts().items()} if len(trades) else {}
    return {"pairs": pairs, "by_engine": by_engine}, problems


def prepare() -> None:
    package.check_fresh(EA, package.sources())
    hours.prepare()


def run(keep: bool) -> int:
    prepare()
    for name, (account, symbols, period, when) in RUNS.items():
        facts = hours.execute(
            f"scalper-{name}",
            chart_of(symbols),
            inputs_of(account, symbols, when),
            lb.PERIODS[period],
            OUT / name,
            keep,
            deposit=ACCOUNTS[account][1],
            expert=EXPERT,
        )
        hours.say(facts)
    hours.say(
        hours.execute(
            "scalper-shared-holdout", "XAUUSDm", shared_inputs(), lb.PERIODS["holdout"], SHARED, keep, expert=EXPERT
        )
    )
    if hours.OWNER_PRESET.exists():
        hours.say(
            hours.execute(
                "scalper-owner-full-holdout",
                "XAUUSDm",
                full_inputs(),
                lb.PERIODS["holdout"],
                FULL,
                keep,
                deposit=ACCOUNTS["owner"][1],
                expert=EXPERT,
            )
        )
    return 0


def rule_problems(trades: pd.DataFrame, per_day: int = TRADES_PER_DAY, hours: str = "overlap") -> list[str]:
    """E6's own rules, on the EA's trade journal: the exit within 60 minutes, the daily count on each symbol; with
    Hours Overlap also the London weekday window and the 16:00 exit."""
    out: list[str] = []
    if trades.empty:
        return out
    t = trades[trades["engine"] == "overlap_scalper"] if "engine" in trades else trades
    others = len(trades) - len(t)
    if others:
        out.append(f"{others} trades of other engines")
    opened = t["open_time_utc"].dt.tz_convert(LONDON)
    closed = t["close_time_utc"].dt.tz_convert(LONDON)
    if hours == "overlap":
        m_open = opened.dt.hour * 60 + opened.dt.minute
        bad_open = t[(m_open <= 13 * 60) | (m_open > 15 * 60 + 46)]
        if len(bad_open):
            first = bad_open["open_time_utc"].iloc[0]
            out.append(f"{len(bad_open)} entries outside 13:00-15:45 London, first {first}")
        weekend = t[opened.dt.day_of_week >= 5]
        if len(weekend):
            out.append(f"{len(weekend)} entries on a weekend, first {weekend['open_time_utc'].iloc[0]}")
        same_day = closed.dt.normalize() != opened.dt.normalize()
        late = t[same_day | (closed.dt.hour * 60 + closed.dt.minute > 16 * 60 + 1)]
        if len(late):
            out.append(f"{len(late)} trades still open after 16:00 London, first {late['open_time_utc'].iloc[0]}")
    held = (t["close_time_utc"] - t["open_time_utc"]).dt.total_seconds() / 60
    if (held > 62).any():
        out.append(f"{int((held > 62).sum())} trades held over 60 minutes")
    sym = t["base"] if "base" in t else pd.Series("", index=t.index)
    per = t.groupby([sym, t["open_time_utc"].dt.normalize()]).size()
    if (per > per_day).any():
        out.append(f"{int((per > per_day).sum())} days with more than {per_day} trades on a symbol")
    return out


def lab_trades(period: str, symbol: str, hours: str = "overlap") -> pd.DataFrame:
    """The lab's trades of the EA's setting (pullback, 1R, 60 minutes) on `symbol`, in the overlap or at every hour."""
    from tools.research import lab  # noqa: PLC0415

    family = "scalp_always" if hours == "always" else "overlap_scalp"
    t = lab.load("choose" if period == "choose" else "holdout", family, symbol)
    if t.empty:
        return t
    return t[t["key"] == lab.GRIDS[family][lab.OWNER_SETTING[family]].key()]


def against_lab(ea: pd.DataFrame, period: str, symbol: str, hours: str = "overlap") -> dict | None:
    """Trades and R of the EA and the lab on `symbol`, on the days both cover."""
    lab_t = lab_trades(period, symbol, hours)
    if "base" in ea:
        ea = ea[ea["base"] == symbol]
    if ea.empty or lab_t.empty:
        return None
    a = max(ea["open_time_utc"].min(), lab_t["open_time"].min()).normalize()
    b = min(ea["open_time_utc"].max(), lab_t["open_time"].max()).normalize()
    e = ea[(ea["open_time_utc"] >= a) & (ea["open_time_utc"] < b)]
    k = lab_t[(lab_t["open_time"] >= a) & (lab_t["open_time"] < b)]
    same = len(set(e["open_time_utc"].dt.floor("5min")) & set(k["open_time"].dt.floor("5min")))
    return {
        "symbol": symbol,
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


def summarise(name: str) -> dict | None:
    account, symbols, period, when = RUNS[name]
    out = OUT / name
    if not (out / "health.json").exists():
        return None
    trades = hours.load(out)
    decisions = pd.DataFrame(e2e.read_csv(out / "decisions.csv"))
    s = lb.summary(trades, decisions, ACCOUNTS[account][1])
    health = json.loads((out / "health.json").read_text())
    s["problems"] = list(health["problems"]) + rule_problems(trades, hours=when)
    s["sum_r"] = float(trades["r"].astype(float).sum()) if len(trades) else 0.0
    s["win"] = float((trades["r"].astype(float) > 0).mean()) if len(trades) else 0.0
    s["r_by_symbol"] = (
        {str(k): float(v) for k, v in trades.groupby("base")["r"].apply(lambda r: r.astype(float).sum()).items()}
        if len(trades)
        else {}
    )
    s["lab"] = (
        [c for c in (against_lab(trades, period, x, when) for x in symbols.split(",")) if c]
        if account == "standard"
        else []
    )
    return s


def report() -> str:
    lines = ["# Engine E6, the scalper, in the Strategy Tester", "", __doc__.split("\n\n", 2)[2], ""]
    lines += [
        "| Run | Period | Hours | E6 on | Trades | Win | Total R | End | Lowest | Deepest fall | "
        "Risk a trade: median, max | Refused | Switched off by a loss limit | Checks |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    compared: list[str] = []
    for name, (account, symbols, period, hours_) in RUNS.items():
        when = lb.span_text(lb.PERIODS[period])
        s = summarise(name)
        if s is None:
            lines.append(f"| {ACCOUNTS[account][0]} | {when} | {hours_} | {symbols} | not run | | | | | | | | | |")
            continue
        checks = "pass" if not s["problems"] else "; ".join(s["problems"][:3])
        r_text = f"{s['sum_r']:+.1f}"
        if len(s["r_by_symbol"]) > 1:
            r_text += " (" + ", ".join(f"{k} {v:+.1f}" for k, v in s["r_by_symbol"].items()) + ")"
        lines.append(
            f"| {ACCOUNTS[account][0]} | {when} | {hours_} | {symbols} | {s['trades']} | {s['win'] * 100:.0f}% | "
            f"{r_text} | "
            f"{s['end']:.2f} | {s['low']:.2f} | {s['fall_pct']:.1f}% | {s['risk_median']:.2f}%, "
            f"{s['risk_max']:.2f}% | {s['refused']} | {s['off'] or 'no'} | {checks} |"
        )
        for c in s["lab"]:
            compared.append(
                f"- {name}, {c['symbol']} ({c['from']} to {c['to']}): the EA {c['ea_trades']} trades, "
                f"{c['ea_r']:+.1f}R, {c['ea_win'] * 100:.0f}% won; the lab {c['lab_trades']} trades, "
                f"{c['lab_r']:+.1f}R, {c['lab_win'] * 100:.0f}% won; {c['same_bar']} entered on the same bar in both."
            )
    if compared:
        lines += ["", "Against the lab on the same days:", "", *compared]
    lines.append("")
    if (SHARED / "health.json").exists():
        health = json.loads((SHARED / "health.json").read_text())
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
    if (FULL / "health.json").exists():
        health = json.loads((FULL / "health.json").read_text())
        log = (FULL / "agent.log").read_text(errors="ignore") if (FULL / "agent.log").exists() else ""
        trades = hours.load(FULL)
        facts, problems = full_problems(log, trades)
        problems = list(health["problems"]) + problems
        s = lb.summary(trades, pd.DataFrame(e2e.read_csv(FULL / "decisions.csv")), ACCOUNTS["owner"][1])
        engines = ", ".join(f"{k} {v}" for k, v in facts["by_engine"].items()) or "none"
        lines += [
            "## The owner's whole preset and E6 on both symbols (holdout, 100 USD)",
            "",
            f"Started with {facts['pairs']} engine-symbol pairs (the EA allows 18). "
            f"Trades: {engines}. End {s['end']:.2f}, lowest {s['low']:.2f}, deepest fall {s['fall_pct']:.1f}%; "
            f"switched off by a loss limit: {s['off'] or 'no'}. Checks: "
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
