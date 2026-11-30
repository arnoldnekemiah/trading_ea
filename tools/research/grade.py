"""A grade over the signals of E1-E5: which of the trades the engines already take are worth a larger size?
The seventh search, candidate G (PRD 16 B44; owner's request of 2026-11-30), research only.

    python -m tools.research.grade select     # walk-forward on 2023-01 to 2025-10: out/research/grade.md
    python -m tools.research.grade holdout    # once, for the rule that is built: the holdout year

The trades are the Strategy Tester journals of the 14 engine-pairs of docs/hours-check.md at their current hours
(out/hours/select and out/hours/holdout; `python -m tools.tester.hours` makes them): the EA's own entries, stops,
targets and costs. Nothing about a trade changes here. A rule only says which trades are "A".

A condition is something known when the signal's bar closed (CONDITIONS below; fixed in the PRD before any run).
A rule is one condition, or two together. In each 3-month test window from 2024-01 on, the rule is the one with the
highest t-statistic of the average R in the 12 months before, among rules with at least 40 trades there; the
thresholds of the conditions that have one (stop size, spread share) come from those 12 months too. The test
windows' graded trades, put together, are the out-of-sample result. It is chosen twice: one rule for all pairs
together, and one rule for each engine.

The bar: the graded trades meet the walk-forward numbers of PRD 9.3 (tools/reports/gate.py) and make a higher
average R than the trades the rule left out.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from tools.presets import ROOT
from tools.reports import gate

OUT = ROOT / "out" / "research"
JOURNALS = ROOT / "out" / "hours"
TF_SECONDS = {"E1L": 900, "E1U": 300, "E2": 900, "E3": 900, "E5": 900}
RANK_LOOKBACK = 1920  # the engines' own vol_lookback (PRD 7.2)
MIN_TRAIN_TRADES = 40
TRAIN_MONTHS = 12
CONFLUENCE_HOURS = 4
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri")
# name -> what it says; the order is the order of the report
CONDITIONS = {
    "h1": "the H1 trend agrees",
    "h4": "the H4 trend agrees",
    "rank50": "ATR rank at least 50",
    "rank70": "ATR rank at least 70",
    "calm": "ATR rank at most 50",
    "tight": "stop in the lowest third (in ATR)",
    "wide": "stop in the highest third (in ATR)",
    "cheap": "spread share of the stop at most the median",
    "prev_day": "the previous day moved the same way",
    "confluence": f"another engine entered the same side in the {CONFLUENCE_HOURS} hours before",
    **{d: f"the bar closed on a {d.title()}" for d in WEEKDAYS},
}
# conditions that cannot go together in one rule: they read the same thing
GROUPS = [{"rank50", "rank70", "calm"}, {"tight", "wide"}, set(WEEKDAYS)]


def rules() -> list[tuple[str, ...]]:
    """Every rule: one condition, or two that do not read the same thing."""
    names = list(CONDITIONS)
    pairs = [
        (a, b) for a, b in itertools.combinations(names, 2) if not any(a in g and b in g for g in GROUPS)
    ]
    return [(n,) for n in names] + pairs


def rule_text(rule: tuple[str, ...]) -> str:
    return " and ".join(CONDITIONS[n] for n in rule)


# ----------------------------------------------------------------------------- the trades and their features


def pairs() -> list[tuple[str, str]]:
    from tools.tester import hours  # noqa: PLC0415

    return list(hours.PAIRS)


def journal(period: str, slot: str, base: str) -> Path:
    return JOURNALS / ("select" if period == "choose" else "holdout") / f"{slot.lower()}-{base.lower()}-now"


def load_trades(period: str) -> pd.DataFrame:
    """Every pair's trades of one period, with the bar its signal came from (the signal id carries it)."""
    parts = []
    for slot, base in pairs():
        folder = journal(period, slot, base)
        if not (folder / "trades.csv").exists():
            raise FileNotFoundError(f"{folder}: run `python -m tools.tester.hours` first")
        t = gate.load_trades(folder)
        if t.empty:
            continue
        t["slot"] = slot
        t["tf_s"] = TF_SECONDS[slot]
        t["bar_utc"] = t["signal_id"].map(lambda s: int(str(s).split("-")[1], 16))
        t["dir"] = np.where(t["side"] == "buy", 1, -1)
        parts.append(t)
    out = pd.concat(parts, ignore_index=True)
    return out.sort_values("open_time_utc").reset_index(drop=True)


def bar_features(bars: pd.DataFrame, tf_s: int) -> pd.DataFrame:
    """For every bar of one symbol and timeframe, from bars up to it only: the ATR, its rank, the H1 and H4 trend
    (all as Indicators.mqh defines them, through the mirror) and the previous UTC day's direction."""
    from tools.mirror import indicators as ind  # noqa: PLC0415

    t = bars.index.as_unit("s").asi8.tolist()
    o, h, lo, c = (bars[k].tolist() for k in ("open", "high", "low", "close"))
    x = ind.BarCtx(tf_s, t, o, h, lo, c, [])
    a = np.asarray(ind.atr(x, 14), float)
    rank = pd.Series(a).rolling(RANK_LOOKBACK, min_periods=max(RANK_LOOKBACK // 4, 5)).rank(pct=True).to_numpy() * 100.0
    day = bars.index.normalize()
    daily = bars.groupby(day).agg(open=("open", "first"), close=("close", "last"), n=("close", "size"))
    per_day = 86400 // tf_s
    move = np.sign(daily["close"] - daily["open"]).where(daily["n"] >= per_day // 2)  # half a day of bars or more
    prev = move.shift(1).ffill().reindex(day).to_numpy(float)  # a day's own bars never decide it
    return pd.DataFrame(
        {
            "atr": a,
            "rank": np.where(np.isfinite(a), rank, np.nan),
            "h1": np.asarray(ind.htf_trend(x, ind.HTF_H1), float),
            "h4": np.asarray(ind.htf_trend(x, ind.HTF_H4), float),
            "prev_day": prev,
        },
        index=pd.Index(t, name="bar_utc"),
    )


def confluence(trades: pd.DataFrame) -> np.ndarray:
    """For every trade: did another engine open the same side on the same symbol in the hours before it?"""
    out = pd.Series(False, index=trades.index)
    seconds = (trades["open_time_utc"] - pd.Timestamp(0, tz="UTC")).dt.total_seconds()
    for _, g in trades.groupby(["base", "dir"]):
        times = seconds.loc[g.index].to_numpy()
        slots = g["slot"].to_numpy()
        for k, i in enumerate(g.index):
            earlier = (times < times[k]) & (times >= times[k] - CONFLUENCE_HOURS * 3600) & (slots != slots[k])
            out.loc[i] = bool(earlier.any())
    return out.to_numpy()


def with_features(trades: pd.DataFrame, bars_of) -> pd.DataFrame:
    """The trades with what was known at each signal bar's close. `bars_of(base, tf_s)` gives the bars."""
    t = trades.copy()
    for col in ("atr", "rank", "h1", "h4", "prev_day"):
        t[col] = np.nan
    for (base, tf_s), g in t.groupby(["base", "tf_s"]):
        f = bar_features(bars_of(base, int(tf_s)), int(tf_s))
        got = f.reindex(g["bar_utc"].to_numpy())
        for col in f.columns:
            t.loc[g.index, col] = got[col].to_numpy()
    stop = (t["open_price"] - t["initial_sl"]).abs()
    t["stop_atr"] = stop / t["atr"].where(t["atr"] > 0)
    t["spread_share"] = t["spread_at_entry_pts"].fillna(0.0) * t["point"] / stop.where(stop > 0)
    t["confluence"] = confluence(t)
    close = pd.to_datetime(t["bar_utc"] + t["tf_s"], unit="s", utc=True)
    t["weekday"] = close.dt.day_of_week
    return t


def store_bars(base: str, tf_s: int, last: pd.Timestamp | None = None) -> pd.DataFrame:
    """The old bot's recorded M1 bars of a symbol as bars of `tf_s` seconds."""
    from tools.research import strategies as _  # noqa: F401, PLC0415, I001  (puts the old repo on the path)
    from bot.synthetic import resample  # noqa: PLC0415, I001
    from research.data_io import load_bars  # noqa: PLC0415, I001

    m1 = load_bars(base, "M1")
    if last is not None:
        m1 = m1[m1.index < last]
    return resample(m1, tf_s)


# ----------------------------------------------------------------------------- conditions, rules, the walk-forward


def thresholds(train: pd.DataFrame) -> dict[str, float]:
    """What the conditions with a threshold read from the training window."""
    s, sp = train["stop_atr"].dropna(), train["spread_share"].dropna()
    return {
        "tight": float(s.quantile(1 / 3)) if len(s) else math.nan,
        "wide": float(s.quantile(2 / 3)) if len(s) else math.nan,
        "cheap": float(sp.median()) if len(sp) else math.nan,
    }


def masks(t: pd.DataFrame, th: dict[str, float]) -> pd.DataFrame:
    """Each condition for each trade. A value that is not known (the indicators still warming up) is a No."""
    m = pd.DataFrame(index=t.index)
    m["h1"] = (t["h1"] == t["dir"]) & (t["h1"] != 0)
    m["h4"] = (t["h4"] == t["dir"]) & (t["h4"] != 0)
    m["rank50"] = t["rank"] >= 50
    m["rank70"] = t["rank"] >= 70
    m["calm"] = t["rank"] <= 50
    m["tight"] = t["stop_atr"] <= th["tight"]
    m["wide"] = t["stop_atr"] >= th["wide"]
    m["cheap"] = t["spread_share"] <= th["cheap"]
    m["prev_day"] = (t["prev_day"] == t["dir"]) & (t["prev_day"] != 0)
    m["confluence"] = t["confluence"].astype(bool)
    for k, d in enumerate(WEEKDAYS):
        m[d] = t["weekday"] == k
    return m.fillna(False).astype(bool)


def rule_mask(m: pd.DataFrame, rule: tuple[str, ...]) -> pd.Series:
    out = m[rule[0]]
    for name in rule[1:]:
        out = out & m[name]
    return out


def choose(train: pd.DataFrame) -> tuple[tuple[str, ...] | None, dict[str, float]]:
    """The rule with the highest t-statistic of the average R on the training trades, among the rules that keep at
    least MIN_TRAIN_TRADES of them; None when no rule keeps that many."""
    th = thresholds(train)
    m = masks(train, th)
    best, best_t = None, -math.inf
    for rule in rules():
        r = train.loc[rule_mask(m, rule), "r"]
        if len(r) < MIN_TRAIN_TRADES:
            continue
        t = gate.t_statistic(r)
        if t > best_t:
            best, best_t = rule, t
    return best, th


def walk(trades: pd.DataFrame, windows: list[tuple[pd.Timestamp, pd.Timestamp]]) -> tuple[pd.DataFrame, list[dict]]:
    """The out-of-sample trades of every test window, with `graded` (the rule chosen on the 12 months before the
    window says A), and what was chosen for each window."""
    parts, picks = [], []
    when = trades["open_time_utc"]
    for a, b in windows:
        train = trades[(when >= a - pd.DateOffset(months=TRAIN_MONTHS)) & (when < a)]
        test = trades[(when >= a) & (when < b)].copy()
        rule, th = choose(train)
        test["graded"] = rule_mask(masks(test, th), rule) if rule is not None and len(test) else False
        test["fold"] = str(a.date())
        parts.append(test)
        picks.append({"fold": str(a.date()), "rule": list(rule) if rule else None, "train_trades": int(len(train))})
    return (pd.concat(parts) if parts else trades.iloc[0:0].assign(graded=False, fold="")), picks


def walk_per_engine(trades: pd.DataFrame, windows) -> tuple[pd.DataFrame, dict[str, list[dict]]]:
    parts, picks = [], {}
    for slot, g in trades.groupby("slot"):
        w, p = walk(g, windows)
        parts.append(w)
        picks[str(slot)] = p
    return pd.concat(parts).sort_values("open_time_utc"), picks


# ----------------------------------------------------------------------------- scoring


def score(t: pd.DataFrame) -> dict:
    if t.empty:
        return {"trades": 0, "pf": 0.0, "avg_r": 0.0, "sum_r": 0.0, "t": 0.0, "stressed_r": 0.0, "dd": 0.0, "win": 0.0}
    t = t.sort_values("close_time_utc")
    r = t["r"].astype(float)
    return {
        "trades": int(len(t)),
        "pf": gate.profit_factor(t["net"].astype(float)),
        "avg_r": float(r.mean()),
        "sum_r": float(r.sum()),
        "t": gate.t_statistic(r),
        "stressed_r": float(gate.stressed_r(t).sum()),
        "dd": gate.max_drawdown_pct(r),
        "win": float((r > 0).mean()),
    }


def fails(graded: dict, rest: dict) -> list[str]:
    out = []
    if graded["trades"] < gate.GATE_TRADES:
        out.append(f"{graded['trades']} trades (< {gate.GATE_TRADES})")
    if graded["pf"] < gate.GATE_PROFIT_FACTOR:
        out.append(f"profit factor {graded['pf']:.2f}")
    if graded["t"] < gate.GATE_T_STAT:
        out.append(f"t {graded['t']:.2f}")
    if graded["stressed_r"] <= 0:
        out.append(f"{graded['stressed_r']:+.1f}R at 1.5x spread")
    if graded["dd"] > gate.GATE_MAX_DRAWDOWN_PCT:
        out.append(f"drawdown {graded['dd']:.1f}%")
    if rest["trades"] and graded["avg_r"] <= rest["avg_r"]:
        out.append(f"no better than the rest ({graded['avg_r']:+.3f}R against {rest['avg_r']:+.3f}R a trade)")
    return out


def fmt(s: dict) -> str:
    pf = "inf" if math.isinf(s["pf"]) else f"{s['pf']:.2f}"
    return (
        f"{s['trades']} | {s['win'] * 100:.0f}% | {pf} | {s['avg_r']:+.3f} | {s['sum_r']:+.1f} | {s['t']:.2f} | "
        f"{s['stressed_r']:+.1f} | {s['dd']:.1f}%"
    )


HEAD = [
    "| | Trades | Win | PF | Avg R | Total R | t | R at 1.5x spread | Drawdown |",
    "|---|---|---|---|---|---|---|---|---|",
]


def difference_t(graded: pd.Series, rest: pd.Series) -> float:
    """Welch's t of "the graded trades make more R a trade than the rest": below about 1.64 the difference is
    within what luck gives. Reported, not part of the bar."""
    if len(graded) < 2 or len(rest) < 2:
        return 0.0
    se = math.sqrt(float(graded.var(ddof=1)) / len(graded) + float(rest.var(ddof=1)) / len(rest))
    return 0.0 if se == 0 else (float(graded.mean()) - float(rest.mean())) / se


def summary(walked: pd.DataFrame) -> dict:
    graded, rest = walked[walked["graded"]], walked[~walked["graded"]]
    g, r = score(graded), score(rest)
    return {
        "graded": g,
        "rest": r,
        "all": score(walked),
        "fails": fails(g, r),
        "difference_t": difference_t(graded["r"].astype(float), rest["r"].astype(float)),
    }


def results(trades: pd.DataFrame, windows) -> dict:
    pooled, pooled_picks = walk(trades, windows)
    engine, engine_picks = walk_per_engine(trades, windows)
    whole = masks(trades, thresholds(trades))
    return {
        "rules_tried": len(rules()),
        "pooled": {**summary(pooled), "picks": pooled_picks},
        "per_engine": {
            **summary(engine),
            "picks": engine_picks,
            "by_engine": {
                str(slot): {"graded": score(g[g["graded"]]), "rest": score(g[~g["graded"]])}
                for slot, g in engine.groupby("slot")
            },
        },
        "by_pair": {
            f"{slot} {base}": score(g) for (slot, base), g in pooled.groupby(["slot", "base"], sort=False)
        },
        # in sample: to read, not to choose from
        "conditions": {
            name: {"yes": score(trades[whole[name]]), "no": score(trades[~whole[name]])} for name in CONDITIONS
        },
    }


def markdown(res: dict, held: dict | None) -> str:
    lines = ["# A grade over the engines' own signals (seventh search, candidate G)", ""]
    lines += [__doc__.split("\n\n", 2)[2], ""]
    tried = f"{res['rules_tried']} ({len(CONDITIONS)} conditions, alone or in twos)"
    lines += [f"Rules tried in every window: {tried}.", ""]
    for key, title in (("pooled", "One rule for all pairs together"), ("per_engine", "One rule for each engine")):
        r = res[key]
        verdict = "**passes**" if not r["fails"] else "fails: " + "; ".join(r["fails"])
        lines += [f"## {title}: {verdict}", "", "Walk-forward, out of sample (2024-01 to 2025-10):", "", *HEAD]
        lines += [f"| graded A | {fmt(r['graded'])} |", f"| the rest | {fmt(r['rest'])} |"]
        lines += [f"| all trades | {fmt(r['all'])} |"]
        if key == "per_engine":
            for slot, v in r["by_engine"].items():
                lines += [f"| {slot}: graded A | {fmt(v['graded'])} |", f"| {slot}: the rest | {fmt(v['rest'])} |"]
        lines += [
            "",
            f"Graded against the rest: {r['graded']['avg_r'] - r['rest']['avg_r']:+.3f}R a trade, "
            f"t {r['difference_t']:.2f} (below 1.64 the difference is within luck).",
        ]
        lines += ["", "The rule chosen for each test window (on the 12 months before it):", ""]
        picks = r["picks"] if key == "per_engine" else {"all pairs": r["picks"]}
        for who, rows in picks.items():
            for p in rows:
                rule = rule_text(tuple(p["rule"])) if p["rule"] else f"none (no rule kept {MIN_TRAIN_TRADES} trades)"
                lines.append(f"- {who}, from {p['fold']}: {rule}")
        lines.append("")
    lines += ["## The trades the rules chose from, out of sample, by pair", "", *HEAD]
    lines += [f"| {k} | {fmt(v)} |" for k, v in res["by_pair"].items()]
    lines += ["", "## Each condition alone on the whole choosing period (in sample: to read, not to choose from)", ""]
    lines += HEAD
    for name, v in res["conditions"].items():
        lines += [f"| {CONDITIONS[name]}: yes | {fmt(v['yes'])} |", f"| ... no | {fmt(v['no'])} |"]
    lines += ["", "## Holdout (2025-10-16 on, run once)", ""]
    if held is None:
        lines += ["Not run.", ""]
    else:
        lines += [
            "The year is not clean for these engines: the six combinations of docs/selected-check.md were picked "
            "with it. Run once, for the rule that is built whatever the walk-forward said (PRD 16 B44).",
            "",
            f"Scope: {held['scope']}. Rule(s), chosen on the 12 months before the holdout:",
            "",
        ]
        lines += [f"- {who}: {rule_text(tuple(rule)) if rule else 'none'}" for who, rule in held["rules"].items()]
        lines += ["", *HEAD, f"| graded A | {fmt(held['graded'])} |", f"| the rest | {fmt(held['rest'])} |"]
        lines += [f"| all trades | {fmt(held['all'])} |", ""]
        lines += [
            f"Graded against the rest: {held['graded']['avg_r'] - held['rest']['avg_r']:+.3f}R a trade, "
            f"t {held['difference_t']:.2f}.",
            "",
        ]
    return "\n".join(lines) + "\n"


def holdout(scope: str, choose_trades: pd.DataFrame, held_trades: pd.DataFrame, start: pd.Timestamp) -> dict:
    """The rule chosen on the 12 months before the holdout, applied to it: one rule, or one for each engine."""
    when = choose_trades["open_time_utc"]
    train = choose_trades[(when >= start - pd.DateOffset(months=TRAIN_MONTHS)) & (when < start)]
    held = held_trades.copy()
    held["graded"] = False
    chosen = {}
    groups = [("all pairs", None)] if scope == "pooled" else [(s, s) for s in sorted(train["slot"].unique())]
    for who, slot in groups:
        tr = train if slot is None else train[train["slot"] == slot]
        he = held if slot is None else held[held["slot"] == slot]
        rule, th = choose(tr)
        chosen[who] = list(rule) if rule else None
        if rule is not None and len(he):
            held.loc[he.index, "graded"] = rule_mask(masks(he, th), rule)
    graded, rest = held[held["graded"]], held[~held["graded"]]
    return {
        "scope": scope,
        "rules": chosen,
        "graded": score(graded),
        "rest": score(rest),
        "all": score(held),
        "difference_t": difference_t(graded["r"].astype(float), rest["r"].astype(float)),
    }


def main(argv: list[str] | None = None) -> int:
    from tools.research import lab  # noqa: PLC0415

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["select", "holdout"])
    parser.add_argument("--scope", choices=["pooled", "per_engine"], default="pooled", help="holdout: which rule")
    args = parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    start = pd.Timestamp(lab.HOLDOUT_START)
    cache: dict = {}

    def bars_of(last):
        def get(base: str, tf_s: int) -> pd.DataFrame:
            key = (base, tf_s, last)
            if key not in cache:
                cache[key] = store_bars(base, tf_s, last)
            return cache[key]

        return get

    # the holdout's bars are cut off before the choosing period is read
    trades = with_features(load_trades("choose"), bars_of(start))
    trades = trades[trades["open_time_utc"] < start]
    trades.to_parquet(OUT / "grade-trades.parquet")
    held_file = OUT / "grade-holdout.json"
    if args.stage == "holdout":
        held_trades = with_features(load_trades("holdout"), bars_of(None))
        held_file.write_text(json.dumps(holdout(args.scope, trades, held_trades, start), indent=1))
    res = results(trades, lab.fold_windows())
    held = json.loads(held_file.read_text()) if held_file.exists() else None
    (OUT / "grade.json").write_text(json.dumps(res, indent=1, default=str))
    (OUT / "grade.md").write_text(markdown(res, held))
    print(OUT / "grade.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
