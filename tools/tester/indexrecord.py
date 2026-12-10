"""Engines E7 and E8 in the lab's Strategy Tester: the check that the EA takes the research's trades, and the forward
record (PRD 16 B55).

    python -m tools.tester.indexrecord check [--keep]      # B53's last months: the EA against the research's trades
    python -m tools.tester.indexrecord forward [--keep]    # from 2026-12-10, the first day after the rules were fixed
    python -m tools.tester.indexrecord report              # out/indexrecord/report.md

Each run has only E7 (USTEC) and E8 (USTEC, US500) on, from 25,000 USD at 0.5% a trade on the shipped standard
preset, with the loss limits opened up so that no run stops part-way, as the hours study ran (docs/hours-check.md).
Model "1 minute OHLC" on the broker's own history; the chart is USTECm.

`check` runs them over the last months of the data B53 judged the rules on and compares every trade with the trades
of the research code itself (tools/research/index_intraday.py noise_area, tools/research/daily_rules.py dip_trades)
on the same days: the same entries (E7: the same look, the same side; E8: the same close), and how each ended.
`forward` is the record that judges the rules from now on: run it once a week. Its trades are held against each
pair's tested range (PRD 16 B54 (4): tools.reports.gate.forward_inside_range on the tested R values). Eight weeks
show whether the EA trades as tested; they cannot show an edge (B53: about four years at a Sharpe ratio of 1).
Nothing is attached to a live chart: the lab terminal runs the Strategy Tester only.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, date, datetime, timedelta

import pandas as pd

from tools import package
from tools import pairrecord as pr
from tools.presets import ROOT
from tools.reports import gate
from tools.tester import e2e, hours

OUT = ROOT / "out" / "indexrecord"
EXPERT = "Neke\\NeketraderEA.ex5"
CHART = "USTECm"
DEPOSIT = 25_000.0  # at 0.5% a trade the smallest lot of USTEC fits stops of up to about 9% (B55)
FROZEN = date(2026, 12, 10)  # the first day after B53 fixed the rules and B55 the engines
CHECK = (date(2026, 6, 1), date(2026, 12, 8))  # the last months of B53's data (its last session: 2026-12-08)
SLOTS = ("E1L", "E1U", "E2", "E3", "E5", "E6")
ENGINES = {"noise_area": "E7", "index_dip": "E8"}
SOURCES = {"USTEC": "USTECm", "US500": "US500m"}


def inputs() -> dict[str, str]:
    """The shipped standard preset, the tester's switches, every engine off but E7 and E8, the loss limits open."""
    out = e2e.standard_preset()
    for key in e2e.STANDARD_COUNTS:  # the EA's own defaults of B40, not the counts pinned for older records
        out.pop(key, None)
    out.update({k: v for k, v in e2e.BASE.items() if not k.endswith("_Symbols")})
    out.update({f"{slot}_Enable": "false" for slot in SLOTS})
    out.update({"E7_Enable": "true", "E8_Enable": "true", "InpRiskPerTradePct": "0.5"})
    out.update({"InpMaxDailyLossPct": "100", "InpMaxDrawdownPct": "100", "InpMaxWeeklyLossPct": "0"})
    return out


def forward_span(today: date | None = None) -> tuple[date, date] | None:
    """From FROZEN to the Saturday after the last full week; None while no week is full."""
    today = today or datetime.now(UTC).date()
    end = today - timedelta(days=(today.weekday() + 2) % 7)  # the last Saturday on or before today
    return (FROZEN, end) if end - FROZEN >= timedelta(days=6) else None


def run(name: str, span: tuple[date, date], keep: bool) -> dict:
    package.check_fresh(hours.EA, package.sources())
    hours.prepare()
    facts = hours.execute(f"index-{name}", CHART, inputs(), span, OUT / name, keep, deposit=DEPOSIT, expert=EXPERT)
    hours.say(facts)
    (OUT / name / "span.json").write_text(json.dumps([str(span[0]), str(span[1])]))
    return facts


# ----------------------------------------------------------------------------- the research's trades


def research_noise_area(first: date, last: date) -> pd.DataFrame:
    """B53 K1B on USTEC: day, entry minute (UTC), side, how it ended, R."""
    from tools.research import index_intraday as k1
    from tools.research import store

    bars, spec = store.load("USTECm")
    g = k1.session_grid(bars, k1.NEW_YORK)
    t = k1.noise_area(g, float(spec["point"]))
    t = t[(t["day"] >= pd.Timestamp(first)) & (t["day"] <= pd.Timestamp(last))].copy()
    row = {day: i for i, day in enumerate(g.days)}
    t["entry_utc"] = [pd.Timestamp(int(g.open_utc[row[d]]) + int(m) * 60, unit="s", tz="UTC")
                      for d, m in zip(t["day"], t["minute_in"], strict=True)]  # fmt: skip
    t["r"] = t["ret"] / t["risk"]
    return t


def research_index_dip(symbol: str, first: date, last: date) -> pd.DataFrame:
    """B53 K2 with the EA's stop, on the broker's bars: entry day, exit day, how it ended, R."""
    from tools.research import daily_rules as k2
    from tools.research import store

    d = k2.broker_daily(symbol)
    rate = k2.financing_of(store.load(symbol)[1], float(d["close"].iloc[-1]))
    t = k2.dip_trades(d["close"], low=d["low"], stop_mult=k2.STOP_MULT, cost=d["cost"], financing=rate)
    t = t[(t["day"] >= pd.Timestamp(first)) & (t["day"] <= pd.Timestamp(last))].copy()
    t["r"] = t["ret"] / t["risk"]
    return t


def against_research(trades: pd.DataFrame, span: tuple[date, date]) -> list[dict]:
    """Each pair's EA trades against the research's on the days of the run (the research's last day is the data's)."""
    out = []
    ny = "America/New_York"
    e7 = trades[trades["engine"] == "noise_area"] if len(trades) else trades
    k1b = research_noise_area(*span)
    ea_keys = {(t.floor("30min"), s) for t, s in zip(e7["open_time_utc"], e7["side"], strict=True)}
    rs_keys = {
        (t.floor("30min"), "buy" if s > 0 else "sell") for t, s in zip(k1b["entry_utc"], k1b["side"], strict=True)
    }
    out.append({
        "pair": "E7 USTEC", "ea": int(len(e7)), "research": int(len(k1b)), "same": len(ea_keys & rs_keys),
        "ea_only": len(ea_keys - rs_keys), "research_only": len(rs_keys - ea_keys),
        "ea_r": float(e7["r"].astype(float).sum()) if len(e7) else 0.0, "research_r": float(k1b["r"].sum()),
        "exits": e7["exit"].value_counts().to_dict() if len(e7) else {},
        "research_exits": k1b["exit_kind"].value_counts().to_dict(),
    })  # fmt: skip
    for base, symbol in SOURCES.items():
        e8 = trades[(trades["engine"] == "index_dip") & (trades["base"] == base)] if len(trades) else trades
        k2t = research_index_dip(symbol, *span)
        ea_days = {t.tz_convert(ny).date() for t in e8["open_time_utc"]}
        rs_days = {d.date() for d in k2t["day"]}
        out.append({
            "pair": f"E8 {base}", "ea": int(len(e8)), "research": int(len(k2t)), "same": len(ea_days & rs_days),
            "ea_only": len(ea_days - rs_days), "research_only": len(rs_days - ea_days),
            "ea_r": float(e8["r"].astype(float).sum()) if len(e8) else 0.0, "research_r": float(k2t["r"].sum()),
            "exits": e8["exit"].value_counts().to_dict() if len(e8) else {},
            "research_exits": k2t["exit_kind"].value_counts().to_dict(),
        })  # fmt: skip
    return out


def in_range(trades: pd.DataFrame) -> list[dict]:
    """Each pair's average R against its tested range (B54 (4)), by the bootstrap and by the panel's normal form."""
    values = pr.load_r_values()
    out = []
    for row in pr.load_table():
        if row["slot"] not in ("E7", "E8"):
            continue
        t = trades[(trades["engine"] == row["engine"]) & (trades["base"] == row["base"])] if len(trades) else trades
        r = t["r"].astype(float) if len(t) else pd.Series([], dtype=float)
        tested = pd.Series(values[f"{row['slot']}-{row['base']}"])
        inside, low, high = gate.forward_inside_range(tested, r) if len(r) else (False, 0.0, 0.0)
        out.append({"pair": f"{row['slot']} {row['base']}", "trades": int(len(r)),
                    "avg_r": float(r.mean()) if len(r) else 0.0, "low": low, "high": high, "inside": bool(inside),
                    "tested_avg": row["avg_r"], "verdict": row["verdict"]})  # fmt: skip
    return out


def summarise(name: str) -> dict | None:
    folder = OUT / name
    if not (folder / "health.json").exists():
        return None
    health = json.loads((folder / "health.json").read_text())
    span = tuple(date.fromisoformat(d) for d in json.loads((folder / "span.json").read_text()))
    trades = hours.load(folder)
    decisions = pd.DataFrame(e2e.read_csv(folder / "decisions.csv"))
    problems = list(health["problems"])
    if len(trades):
        others = trades[~trades["engine"].isin(list(ENGINES))]
        if len(others):
            problems.append(f"{len(others)} trades of other engines")
        e7 = trades[trades["engine"] == "noise_area"]
        opened = e7["open_time_utc"].dt.tz_convert("America/New_York")
        closed = e7["close_time_utc"].dt.tz_convert("America/New_York")
        late = e7[(closed.dt.date != opened.dt.date) | (closed.dt.hour * 60 + closed.dt.minute > 16 * 60 + 1)]
        if len(late):
            problems.append(f"{len(late)} E7 trades still open after 16:01 New York")
    refused = decisions[decisions["reason"].astype(str).str.contains("blocked", regex=False)] if len(decisions) else []
    return {
        "span": [str(span[0]), str(span[1])], "problems": problems, "trades": int(len(trades)),
        "sum_r": float(trades["r"].astype(float).sum()) if len(trades) else 0.0,
        "net": float(trades["net"].astype(float).sum()) if len(trades) else 0.0, "refused": int(len(refused)),
        "pairs": in_range(trades), "research": against_research(trades, span) if name == "check" else [],
    }  # fmt: skip


def report() -> str:
    lines = ["# Engines E7 and E8 in the Strategy Tester (PRD 16 B55)", "", __doc__.split("\n\n", 2)[2], ""]
    for name, title in (("check", "Against the research, B53's last months"), ("forward", "The forward record")):
        s = summarise(name)
        lines += [f"## {title}", ""]
        if s is None:
            lines += ["Not run yet." if name == "check" else f"Not run yet: it starts on {FROZEN}.", ""]
            continue
        checks = "pass" if not s["problems"] else "; ".join(s["problems"][:4])
        lines += [
            f"{s['span'][0]} to {s['span'][1]}: {s['trades']} trades, {s['sum_r']:+.1f}R, {s['net']:+.2f} USD from "
            f"{DEPOSIT:,.0f}; {s['refused']} signals refused. Checks: {checks}.",
            "",
            "| Pair | Trades | Average R | Tested range of the average (5% to 95%) | Inside | Tested average "
            "| Verdict |",
            "|---|---|---|---|---|---|---|",
        ]
        for p in s["pairs"]:
            rng = f"{p['low']:+.2f} to {p['high']:+.2f}" if p["trades"] else "no trade"
            lines.append(f"| {p['pair']} | {p['trades']} | {p['avg_r']:+.2f} | {rng} | "
                         f"{'yes' if p['inside'] else 'no' if p['trades'] else ''} | {p['tested_avg']:+.2f} | "
                         f"{p['verdict']} |")  # fmt: skip
        if s["research"]:
            lines += ["", "| Pair | EA trades | Research trades | Same entries | EA only | Research only | EA R "
                      "| Research R | EA exits | Research exits |",
                      "|---|---|---|---|---|---|---|---|---|---|"]  # fmt: skip
            for c in s["research"]:
                lines.append(f"| {c['pair']} | {c['ea']} | {c['research']} | {c['same']} | {c['ea_only']} | "
                             f"{c['research_only']} | {c['ea_r']:+.1f} | {c['research_r']:+.1f} | {c['exits']} | "
                             f"{c['research_exits']} |")  # fmt: skip
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["check", "forward", "report"])
    parser.add_argument("--keep", action="store_true", help="keep a clean earlier run")
    args = parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if args.what == "check":
        run("check", CHECK, args.keep)
    elif args.what == "forward":
        span = forward_span()
        if span is None:
            print(f"no full week since {FROZEN} yet: nothing to run")
        else:
            run("forward", span, args.keep)
    text = report()
    (OUT / "report.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
