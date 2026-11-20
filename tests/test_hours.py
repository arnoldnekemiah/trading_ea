"""The more-hours check (tools/tester/hours.py): its runs, the pair settings typed in as inputs, and its verdicts.
Nothing here needs MetaTrader."""

from __future__ import annotations

import pandas as pd
import pytest

from tools.presets import default_inputs
from tools.tester import hours as h


def utc(text: str) -> pd.Timestamp:
    return pd.Timestamp(text, tz="UTC")


def test_the_run_table():
    runs = h.select_runs()
    assert len(runs) == 41
    assert len({r.name for r in runs}) == len(runs)
    assert {(r.slot, r.base) for r in runs} == set(h.PAIRS)
    for r in runs:
        if r.hours == "now":
            assert r.window == {}
    by_name = {r.name: r for r in runs}
    assert by_name["e2-gbpusd-london"].window == {"E2_SessionStart": "07:00", "E2_SessionEnd": "12:00"}
    assert "e2-gbpusd-newyork" not in by_name  # GBPUSD's order block already trades 12-17
    assert "e3-eurusd-london" not in by_name and "e3-eurusd-newyork" not in by_name


def test_every_window_is_one_the_ea_accepts():
    """Zone windows: start differs from end and no new block repeats the current hours. Range breakouts: start <
    end < entry end <= exit, the exit before the 21:00 UTC rollover on the London clock in winter and summer."""
    for r in h.select_runs():
        inputs = {**h.current_inputs(r.slot, r.base), **r.window}
        if r.slot in h.ZONE_SLOTS:
            start, end = h.to_minute(inputs[f"{r.slot}_SessionStart"]), h.to_minute(inputs[f"{r.slot}_SessionEnd"])
            assert start != end
            if r.hours != "now":
                now = h.minutes(*h.zone_window(r.slot, r.base))
                assert not h.minutes(start, end) & now, r.name
            continue
        times = [h.to_minute(inputs[f"{r.slot}_{k}"]) for k in ("RangeStart", "RangeEnd", "EntryEnd", "ExitTime")]
        assert times[0] < times[1] < times[2] <= times[3], r.name
        clock = h.TZ_NAME[inputs[f"{r.slot}_Tz"]]
        for day in ("2025-01-15", "2025-07-15"):
            local = pd.Timestamp(f"{day} {h.hhmm(times[3])}", tz=clock)
            exit_utc = local.tz_convert("UTC")
            assert exit_utc.hour * 60 + exit_utc.minute < 21 * 60, r.name


def test_every_pair_setting_is_typed_in():
    """Every parameter of every built-in pair setting is set by an input, is one the inputs always give, or is one
    the built-in table does not set either; none is dropped, and every input named exists in the EA."""
    names = set(default_inputs())
    for row in h.pair_rows():
        keys = set(h.flatten(row["params"]))
        assert keys == h.mapped_keys(row["slot"]), (row["slot"], row["symbol"], keys ^ h.mapped_keys(row["slot"]))
        typed = h.pair_inputs(row)
        assert set(typed) <= names, set(typed) - names


def test_typed_in_values():
    gbp = h.pair_inputs(h.pair_row("E2", "GBPUSD"))
    assert gbp["E2_SessionStart"] == "12:00" and gbp["E2_SessionEnd"] == "17:00"
    assert gbp["E2_RR"] == "3.0" and gbp["E2_MinStopAtr"] == "1.0" and gbp["E2_MaxStopAtr"] == "0.0"
    assert gbp["E2_TrendFilter"] == "1" and gbp["E2_VolBand"] == "false" and gbp["E2_RequireBos"] == "true"
    jpy = h.pair_inputs(h.pair_row("E1L", "USDJPY"))
    assert jpy["E1L_Tz"] == "0" and jpy["E1L_Stop"] == "2" and jpy["E1L_RR"] == "1.5"
    assert jpy["E1L_RangeEnd"] == "07:00" and jpy["E1L_MaxRangeAtr"] == "5.0"
    vp = h.pair_inputs(h.pair_row("E5", "USDJPY"))
    assert vp["E5_Setups"] == ",".join(h.pair_row("E5", "USDJPY")["params"]["setups"])


def test_a_setting_no_input_can_carry_is_refused():
    row = h.pair_row("E3", "EURUSD")
    row["params"]["lookback_bars"] = 200
    with pytest.raises(ValueError, match="lookback_bars"):
        h.pair_inputs(row)


def test_run_inputs():
    run = next(r for r in h.select_runs() if r.name == "e2-eurusd-asia")
    inputs = h.run_inputs(run)
    assert inputs["E2_Enable"] == "true" and inputs["E2_Symbols"] == "EURUSD"
    assert all(inputs[f"{s}_Enable"] == "false" for s in h.SLOTS if s != "E2")
    assert inputs["E2_PairSettings"] == "1" and inputs["E2_SessionStart"] == "22:00"
    assert inputs["E2_RR"] == "3.0"  # the pair's own, not the slot's input default
    assert inputs["InpMaxDrawdownPct"] == "100" and inputs["InpMaxDailyLossPct"] == "100"
    assert inputs["InpTesterMode"] == "3" and inputs["InpMaxTradesPerSymbolPerDay"] == "1"
    builtin = h.run_inputs(next(r for r in h.select_runs() if r.name == "e2-eurusd-now"), builtin=True)
    assert builtin["E2_PairSettings"] == "0" and builtin["E2_RR"] == default_inputs()["E2_RR"]
    gold = h.run_inputs(next(r for r in h.select_runs() if r.name == "e1u-xauusd-later"))
    assert gold["E1U_EntryEnd"] == "18:30" and gold["E1U_ExitTime"] == "20:45"


def test_trades_are_split_by_their_hours_across_midnight():
    trades = pd.DataFrame(
        {
            "open_time_utc": [
                utc(t)
                for t in (
                    "2025-03-04 23:30",
                    "2025-03-05 06:59",
                    "2025-03-05 07:00",
                    "2025-03-05 16:59",
                    "2025-03-05 17:00",
                    "2025-03-05 20:54",
                )
            ]
        }
    )
    assert list(h.hours_of(trades, "E3", "EURUSD")) == ["asia", "asia", "now", "now", "late", "late"]
    london = pd.DataFrame(
        {
            "open_time_utc": [
                utc("2025-01-07 09:01"),
                utc("2025-01-07 09:15"),
                utc("2025-07-01 08:01"),
                utc("2025-07-01 08:15"),
            ]
        }
    )
    # 09:00 London is 09:00 UTC in winter and 08:00 UTC in summer; the order goes out within a minute
    assert list(h.hours_of(london, "E1L", "EURUSD")) == ["now", "later", "now", "later"]


def test_joined_window():
    b = h.BLOCK
    assert h.joined_window(7 * 60, 12 * 60, [b["newyork"]]) == (7 * 60, 17 * 60, ["newyork"])
    first, last, joined = h.joined_window(7 * 60, 12 * 60, [b["late"]])
    assert (first, last, joined) == (7 * 60, 12 * 60, [])  # one window per engine: late does not touch 07-12
    assert h.joined_window(7 * 60, 12 * 60, [b["late"], b["newyork"]])[2] == ["newyork", "late"]
    assert h.joined_window(7 * 60, 17 * 60, [b["asia"], b["late"]])[:2] == (22 * 60, 20 * 60 + 55)


def trades_of(r: list[float], spread_pts: float = 10.0) -> pd.DataFrame:
    """Made-up trades: entry 1.1000, stop 0.0010 away, `net` = 10 USD per R."""
    return pd.DataFrame(
        {
            "r": r,
            "net": [v * 10 for v in r],
            "open_price": 1.1,
            "initial_sl": 1.099,
            "spread_at_entry_pts": spread_pts,
            "point": 0.00001,
        }
    )


def test_the_choosing_bar():
    good = h.score(trades_of([2.0, -1.0] * 40))  # 80 trades, profit factor 2, average +0.5R
    assert h.choose_fails(good) == []
    few = h.score(trades_of([2.0, -1.0] * 20))
    assert any("trades" in f for f in h.choose_fails(few))
    weak = h.score(trades_of([1.0, -1.0] * 40))
    fails = h.choose_fails(weak)
    assert any("profit factor" in f for f in fails) and any("t " in f for f in fails)
    # a spread of 1000 points against a 100-point stop: half of it again costs 5R a trade
    costly = h.score(trades_of([2.0, -1.0] * 40, spread_pts=1000.0))
    assert any("spread" in f for f in h.choose_fails(costly))


def test_the_holdout_bar():
    now = h.score(trades_of([2.0, -1.0] * 10))
    added = h.score(trades_of([2.0, -1.0] * 5))
    joined = h.score(trades_of([2.0, -1.0] * 15))
    assert h.holdout_fails(added, joined, now) == []
    losing = h.score(trades_of([-1.0] * 5))
    assert any("new hours made" in f for f in h.holdout_fails(losing, now, now))


def test_compare_runs(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for folder in (a, b):
        folder.mkdir()
        (folder / "decisions.csv").write_text("time_utc,engine,reason\n2025-01-01 07:00,order_block,no zone\n")
    (a / "trades.csv").write_text("kind,ticket,r\nlive,1,2.0\n")
    (b / "trades.csv").write_text("kind,ticket,r\nlive,9,2.0\n")
    assert h.compare(a, b) is None  # tickets may differ
    (b / "trades.csv").write_text("kind,ticket,r\nlive,9,-1.0\n")
    assert "trades.csv row 0" in h.compare(a, b)
