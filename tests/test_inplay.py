"""Candidate A of the ninth search (tools/research/inplay.py, PRD 16 B47): the volume ratio reads only minutes
before the signal bar's close, and the threshold is chosen on the twelve months before each window."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tools.research import inplay


def minutes(days: int = 40, per_minute: float = 10.0) -> pd.Series:
    """Tick volume of every minute from 07:00 to 20:59 UTC on weekdays."""
    idx = pd.date_range("2024-01-01", periods=days * 1440, freq="1min", tz="UTC")
    idx = idx[(idx.day_of_week < 5) & (idx.hour >= 7) & (idx.hour < 21)]
    return pd.Series(per_minute, index=idx)


def test_the_settings_are_the_ones_fixed_in_the_prd():
    assert inplay.SLOTS == ("E1L", "E1U") and inplay.THRESHOLDS == (1.0, 1.25, 1.5)
    assert (inplay.MINUTES, inplay.DAYS, inplay.MIN_TRAIN_TRADES, inplay.TRAIN_MONTHS) == (60, 14, 40, 12)


def test_the_ratio_is_this_hour_against_the_same_hour_on_the_days_before():
    v = minutes()
    close = pd.Timestamp("2024-02-06 14:00", tz="UTC")  # a Tuesday; the hour 13:00 to 14:00
    hour = (v.index >= close - pd.Timedelta(hours=1)) & (v.index < close)
    v[hour] = 25.0  # two and a half times the usual
    vol = inplay.window_volume(v)
    assert vol[close - pd.Timedelta(minutes=1)] == pytest.approx(60 * 25.0)
    closes = pd.DatetimeIndex([close, close + pd.Timedelta(days=1), close - pd.Timedelta(hours=3)])
    ratio = inplay.relative_volume(vol, closes)
    assert ratio[0] == pytest.approx(2.5)
    assert ratio[1] == pytest.approx(1.0)  # one unusual day among 14 does not move their median
    assert ratio[2] == pytest.approx(1.0)
    # only minutes before the close are read: whatever happens from the close on changes nothing
    later = v.copy()
    later[later.index >= close] = 999.0
    assert inplay.relative_volume(inplay.window_volume(later), closes[:1])[0] == pytest.approx(2.5)
    # the minute of the close itself is not one of the 60
    edge = v.copy()
    edge[close] = 5000.0
    assert inplay.relative_volume(inplay.window_volume(edge), closes[:1])[0] == pytest.approx(2.5)


def test_days_that_did_not_trade_are_not_days_to_compare_with():
    v = minutes()
    monday = pd.Timestamp("2024-02-05 08:00", tz="UTC")
    ratio = inplay.relative_volume(inplay.window_volume(v), pd.DatetimeIndex([monday]))
    assert ratio[0] == pytest.approx(1.0)  # the weekend before it has no such hour: earlier weekdays are used
    # with fewer than five earlier days there is no "usual"
    first_week = pd.Timestamp("2024-01-04 08:00", tz="UTC")
    assert np.isnan(inplay.relative_volume(inplay.window_volume(v), pd.DatetimeIndex([first_week]))[0])
    # nothing traded in the hour itself (07:00 is the first minute of the day): unknown, not zero
    closed = pd.Timestamp("2024-02-05 06:30", tz="UTC")
    assert np.isnan(inplay.relative_volume(inplay.window_volume(v), pd.DatetimeIndex([closed]))[0])


def trades(n: int = 900, seed: int = 4, edge: float = 0.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    when = pd.Timestamp("2023-01-03", tz="UTC") + pd.to_timedelta(np.sort(rng.uniform(0, 1030, n)), unit="D")
    relvol = rng.lognormal(0.0, 0.35, n)
    r = rng.normal(0.0, 1.1, n) + np.where(relvol >= 1.25, edge, 0.0)
    return pd.DataFrame(
        {
            "open_time_utc": when,
            "close_time_utc": when + pd.Timedelta(hours=2),
            "slot": rng.choice(["E1L", "E1U"], n),
            "base": "XAUUSD",
            "r": r,
            "net": r * 50.0,
            "open_price": 100.0,
            "initial_sl": 99.0,
            "spread_at_entry_pts": 10.0,
            "point": 0.01,
            "relvol": relvol,
        }
    )


def windows() -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    starts = pd.date_range("2024-01-02", periods=7, freq=pd.DateOffset(months=3), tz="UTC")
    return [(a, a + pd.DateOffset(months=3)) for a in starts]


def test_a_planted_edge_is_kept_and_noise_is_not_made_into_one():
    res = inplay.results(trades(edge=0.6), windows())
    w = res["walk"]
    assert all(p["threshold"] in (1.25, 1.5) for p in w["picks"]), w["picks"]
    assert w["graded"]["avg_r"] > w["rest"]["avg_r"] + 0.3 and w["difference_t"] > 3
    assert w["graded"]["trades"] + w["rest"]["trades"] == w["all"]["trades"]
    assert res["correlation"] > 0.1
    ts = [inplay.results(trades(seed=seed), windows())["walk"]["difference_t"] for seed in range(6)]
    assert abs(float(np.mean(ts))) < 1.0 and max(abs(x) for x in ts) < 3.0, ts


def test_the_threshold_is_chosen_from_the_twelve_months_before_its_window_only():
    t = trades(edge=0.3)
    wins = windows()
    _, before = inplay.walk(t, wins)
    a, _ = wins[3]
    changed = t.copy()
    later = changed["open_time_utc"] >= a
    changed.loc[later, "r"] = -changed.loc[later, "r"] * 3.0  # whatever happens from the window on ...
    _, after = inplay.walk(changed, wins)
    assert after[: 3 + 1] == before[: 3 + 1]  # ... its threshold, and the earlier ones, are the same
    old = t.copy()
    old.loc[old["open_time_utc"] < a - pd.DateOffset(months=inplay.TRAIN_MONTHS), "r"] = 5.0
    assert inplay.walk(old, wins)[1][3] == before[3]  # and trades older than the twelve months are not read


def test_too_few_trades_or_an_unknown_ratio_keep_nothing():
    t = trades(60)
    assert inplay.choose(t.iloc[: inplay.MIN_TRAIN_TRADES - 1]) is None
    walked, picks = inplay.walk(t.iloc[:30], windows())
    assert not walked["graded"].any() and all(p["threshold"] is None for p in picks)
    unknown = trades(900, edge=0.6)
    unknown.loc[unknown["open_time_utc"] >= pd.Timestamp("2024-01-02", tz="UTC"), "relvol"] = np.nan
    walked, _ = inplay.walk(unknown, windows())
    assert not walked["graded"].any()


def test_each_trade_gets_the_ratio_of_its_own_symbol():
    close = pd.Timestamp("2024-02-06 14:00", tz="UTC")
    quiet, busy = minutes(), minutes()
    busy[(busy.index >= close - pd.Timedelta(hours=1)) & (busy.index < close)] = 20.0
    t = pd.DataFrame({"base": ["EURUSD", "XAUUSD"], "bar_close": [close, close]})
    out = inplay.add_relative_volume(t, {"EURUSD": quiet, "XAUUSD": busy}.__getitem__)
    assert out["relvol"].tolist() == pytest.approx([1.0, 2.0])


def test_the_holdout_uses_the_threshold_of_the_twelve_months_before_it():
    t = trades(1200, edge=0.6)
    start = pd.Timestamp("2025-06-01", tz="UTC")
    before, held = t[t["open_time_utc"] < start], t[t["open_time_utc"] >= start]
    res = inplay.holdout(before, held, start)
    assert res["threshold"] in (1.25, 1.5)
    assert res["kept"]["trades"] + res["rest"]["trades"] == res["all"]["trades"] == len(held)
    assert res["kept"]["avg_r"] > res["rest"]["avg_r"] and set(res["by_slot"]) == {"E1L", "E1U"}
    # what the holdout year itself did cannot move the threshold
    worse = held.assign(r=-held["r"])
    assert inplay.holdout(before, worse, start)["threshold"] == res["threshold"]
    # with too few trades before it nothing is kept
    none = inplay.holdout(before.iloc[:10], held, start)
    assert none["threshold"] is None and none["kept"]["trades"] == 0
    text = inplay.holdout_markdown(res)
    assert "run once" in text and f"at least {res['threshold']}" in text
