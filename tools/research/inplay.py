"""An "in play" filter on the signals of E1L and E1U: does a breakout taken on unusual volume do better?
The ninth search, candidate A (PRD 16 B47; owner's request of 2026-12-02), research only.

    python -m tools.research.inplay     # walk-forward on 2023-01 to 2025-10: out/research/inplay.md

Why: the opening-range breakout paper finds its edge on instruments that trade unusual volume at the open, and a
replication without that filter nets zero after spread; E1L and E1U are that breakout, without the filter.

The trades are the Strategy Tester journals of the five E1 pairs of docs/hours-check.md at their current hours
(out/hours/select; `python -m tools.tester.hours` makes them): the EA's own entries, stops, targets and costs.
Nothing about a trade changes here. For each signal: the tick volume of the 60 minutes before its bar closed,
divided by the median of the same 60 UTC minutes on the 14 days before that have them (the lab's recorded M1
bars). A signal is kept at a ratio of at least 1.0, 1.25 or 1.5. In each 3-month test window from 2024-01 on, the
threshold is the one with the highest t-statistic of the average R over the 12 months before, among the thresholds
that keep at least 40 trades there. The kept trades of the test windows, put together, are the out-of-sample result.

The bar: the kept trades meet the walk-forward numbers of PRD 9.3 and make more R a trade than the ones left out.
"""

from __future__ import annotations

import argparse
import json
import math
import sys

import numpy as np
import pandas as pd

from tools.reports import gate
from tools.research import grade

OUT = grade.OUT
SLOTS = ("E1L", "E1U")
THRESHOLDS = (1.0, 1.25, 1.5)
MINUTES = 60
DAYS = 14
MIN_DAYS = 5  # with fewer earlier days that traded in those minutes there is no "usual" to compare with
LOOK_BACK_DAYS = 30  # how far back the 14 days are looked for (weekends and holidays have none)
MIN_TRAIN_TRADES = grade.MIN_TRAIN_TRADES
TRAIN_MONTHS = grade.TRAIN_MONTHS


def window_volume(tick_volume: pd.Series) -> pd.Series:
    """For every minute of the calendar, the tick volume of the MINUTES minutes that end with it (a minute bar is
    named by its open, so the value at 13:59 is the volume from 13:00 up to 14:00). Minutes with no bar count 0."""
    per_minute = tick_volume.resample("1min").sum()
    return per_minute.rolling(MINUTES, min_periods=MINUTES).sum()


def relative_volume(volume: pd.Series, closes: pd.DatetimeIndex) -> np.ndarray:
    """For each bar close: the volume of the MINUTES minutes before it, over the median of the same UTC minutes on
    the DAYS days before that traded in them. NaN when fewer than MIN_DAYS such days are found, or nothing traded.
    `volume` is `window_volume` of the symbol; only minutes before the close are read."""
    out = np.full(len(closes), np.nan)
    minute = pd.Timedelta(minutes=1)
    for i, close in enumerate(closes):
        at = close - minute
        now = volume.get(at, np.nan)
        if not now > 0:
            continue
        before = []
        for k in range(1, LOOK_BACK_DAYS + 1):
            v = volume.get(at - pd.Timedelta(days=k), np.nan)
            if v > 0:
                before.append(v)
                if len(before) == DAYS:
                    break
        if len(before) >= MIN_DAYS:
            out[i] = now / float(np.median(before))
    return out


def load_trades(period: str = "choose") -> pd.DataFrame:
    """The E1 trades of one period with the close of their signal's bar (the signal id carries its open)."""
    t = grade.load_trades(period)
    t = t[t["slot"].isin(SLOTS)].copy()
    t["bar_close"] = pd.to_datetime(t["bar_utc"] + t["tf_s"], unit="s", utc=True)
    return t.reset_index(drop=True)


def add_relative_volume(trades: pd.DataFrame, volume_of) -> pd.DataFrame:
    """`volume_of(base)` -> the symbol's M1 tick volume."""
    out = trades.copy()
    out["relvol"] = np.nan
    for base, g in out.groupby("base"):
        out.loc[g.index, "relvol"] = relative_volume(
            window_volume(volume_of(str(base))), pd.DatetimeIndex(g["bar_close"])
        )
    return out


def choose(train: pd.DataFrame) -> float | None:
    """The threshold with the highest t-statistic of the average R on the training trades, among those that keep
    at least MIN_TRAIN_TRADES of them; None when none keeps that many."""
    best, best_t = None, -math.inf
    for th in THRESHOLDS:
        r = train.loc[train["relvol"] >= th, "r"]
        if len(r) < MIN_TRAIN_TRADES:
            continue
        t = gate.t_statistic(r)
        if t > best_t:
            best, best_t = th, t
    return best


def walk(trades: pd.DataFrame, windows) -> tuple[pd.DataFrame, list[dict]]:
    """The out-of-sample trades of every test window with `graded` (kept by the threshold chosen on the 12 months
    before), and what each window chose. A trade whose ratio is not known is not kept."""
    parts, picks = [], []
    when = trades["open_time_utc"]
    for a, b in windows:
        train = trades[(when >= a - pd.DateOffset(months=TRAIN_MONTHS)) & (when < a)]
        test = trades[(when >= a) & (when < b)].copy()
        th = choose(train)
        test["graded"] = (test["relvol"] >= th) if th is not None else False
        test["fold"] = str(a.date())
        parts.append(test)
        picks.append({"fold": str(a.date()), "threshold": th, "train_trades": int(len(train))})
    return (pd.concat(parts) if parts else trades.iloc[0:0].assign(graded=False, fold="")), picks


def results(trades: pd.DataFrame, windows) -> dict:
    walked, picks = walk(trades, windows)
    whole = {}
    for th in THRESHOLDS:
        kept = trades["relvol"] >= th
        whole[str(th)] = {
            "kept": grade.score(trades[kept]),
            "rest": grade.score(trades[~kept]),
            "difference_t": grade.difference_t(
                trades.loc[kept, "r"].astype(float), trades.loc[~kept, "r"].astype(float)
            ),
        }
    known = trades["relvol"].notna()
    return {
        "trades": int(len(trades)),
        "ratio_known": int(known.sum()),
        "ratio_median": float(trades["relvol"].median()),
        "walk": {**grade.summary(walked), "picks": picks},
        "by_slot": {
            str(slot): {"kept": grade.score(g[g["graded"]]), "rest": grade.score(g[~g["graded"]])}
            for slot, g in walked.groupby("slot")
        },
        "whole": whole,
        "correlation": float(trades.loc[known, "relvol"].rank().corr(trades.loc[known, "r"].astype(float).rank())),
    }


def markdown(res: dict) -> str:
    w = res["walk"]
    lines = [
        '# An "in play" filter on E1L and E1U (PRD 16 B47, candidate A)',
        "",
        f"{res['trades']} trades of the five E1 pairs, 2023-01 to 2025-10; the volume ratio is known for "
        f"{res['ratio_known']} of them (median {res['ratio_median']:.2f}).",
        "",
        "## Walk-forward, out of sample (2024-01 to 2025-10)",
        "",
        *grade.HEAD,
        f"| Kept by the filter | {grade.fmt(w['graded'])} |",
        f"| Left out | {grade.fmt(w['rest'])} |",
        f"| All E1 trades | {grade.fmt(w['all'])} |",
        "",
        "Verdict: " + ("passes the walk-forward rows" if not w["fails"] else "fails: " + "; ".join(w["fails"])) + ". "
        f"The kept trades against the rest: t {w['difference_t']:.2f}.",
        "",
        "Chosen threshold by window: "
        + ", ".join(f"{p['fold']}: {p['threshold'] if p['threshold'] is not None else 'none'}" for p in w["picks"])
        + ".",
        "",
        "## Each threshold over the whole choosing period (in sample)",
        "",
        "| Ratio at least | Kept: trades | PF | Avg R | Total R | Left out: trades | Avg R | Total R | "
        "t of the difference |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for th, x in res["whole"].items():
        k, r = x["kept"], x["rest"]
        lines.append(
            f"| {th} | {k['trades']} | {k['pf']:.2f} | {k['avg_r']:+.3f} | {k['sum_r']:+.1f} | {r['trades']} | "
            f"{r['avg_r']:+.3f} | {r['sum_r']:+.1f} | {x['difference_t']:.2f} |"
        )
    lines += ["", f"Rank correlation of the ratio with a trade's R: {res['correlation']:+.3f}.", ""]
    return "\n".join(lines) + "\n"


def holdout(choose_trades: pd.DataFrame, held_trades: pd.DataFrame, start: pd.Timestamp) -> dict:
    """The threshold chosen on the 12 months before the holdout, applied to it. Run once (PRD 16 B47)."""
    when = choose_trades["open_time_utc"]
    th = choose(choose_trades[(when >= start - pd.DateOffset(months=TRAIN_MONTHS)) & (when < start)])
    held = held_trades.copy()
    held["graded"] = (held["relvol"] >= th) if th is not None else False
    kept, rest = held[held["graded"]], held[~held["graded"]]
    return {
        "threshold": th,
        "kept": grade.score(kept),
        "rest": grade.score(rest),
        "all": grade.score(held),
        "difference_t": grade.difference_t(kept["r"].astype(float), rest["r"].astype(float)),
        "by_slot": {
            str(slot): {"kept": grade.score(g[g["graded"]]), "rest": grade.score(g[~g["graded"]])}
            for slot, g in held.groupby("slot")
        },
    }


def holdout_markdown(held: dict) -> str:
    lines = [
        "## Holdout year, run once",
        "",
        f"The threshold chosen on the 12 months before it: a ratio of at least {held['threshold']}.",
        "",
        *grade.HEAD,
        f"| Kept by the filter | {grade.fmt(held['kept'])} |",
        f"| Left out | {grade.fmt(held['rest'])} |",
        f"| All E1 trades | {grade.fmt(held['all'])} |",
        "",
        f"The kept trades against the rest: t {held['difference_t']:.2f}.",
        "",
    ]
    for slot, x in held["by_slot"].items():
        lines.append(
            f"- {slot}: kept {x['kept']['trades']} trades, {x['kept']['sum_r']:+.1f}R; left out "
            f"{x['rest']['trades']}, {x['rest']['sum_r']:+.1f}R"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    from tools.research import lab  # noqa: PLC0415

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", nargs="?", default="select", choices=["select", "holdout"])
    args = parser.parse_args(argv)
    lab._data  # noqa: B018  (the lab puts the old bot's package on the path)
    from research.data_io import load_bars  # noqa: PLC0415

    start = pd.Timestamp(lab.HOLDOUT_START)

    def volume_until(last: pd.Timestamp):
        def volume_of(base: str) -> pd.Series:
            m1 = load_bars(base, "M1")
            return m1.loc[m1.index < last, "tick_volume"].astype(float)

        return volume_of

    OUT.mkdir(parents=True, exist_ok=True)
    held_file = OUT / "inplay-holdout.json"
    trades = add_relative_volume(load_trades("choose"), volume_until(start))  # nothing of the holdout year is read
    if args.stage == "holdout":
        held_trades = add_relative_volume(load_trades("holdout"), volume_until(pd.Timestamp(lab.HOLDOUT_END)))
        held_file.write_text(json.dumps(holdout(trades, held_trades, start), indent=1, default=str))
    res = results(trades, lab.fold_windows())
    text = markdown(res)
    if held_file.exists():
        text += "\n" + holdout_markdown(json.loads(held_file.read_text()))
    (OUT / "inplay.json").write_text(json.dumps(res, indent=1, default=str))
    (OUT / "inplay.md").write_text(text)
    print(text)
    print(OUT / "inplay.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
