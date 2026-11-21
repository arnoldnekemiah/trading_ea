"""The research candidates (tools/research): no look-ahead, the right hours, and the walk-forward's selection."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tools.parity.reference import reference_available

pytestmark = pytest.mark.skipif(not reference_available(), reason="needs the old bot (NEKE_REFERENCE_REPO)")


def bars(n: int = 600, freq: str = "15min", seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2024-03-04 00:00", periods=n, freq=freq, tz="UTC")
    c = 1.1 + np.cumsum(rng.normal(0, 0.0005, n))
    o = np.concatenate([[c[0]], c[:-1]])
    h = np.maximum(o, c) + rng.uniform(0, 0.0003, n)
    lo = np.minimum(o, c) - rng.uniform(0, 0.0003, n)
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c, "spread": 8.0}, index=idx)


@pytest.mark.parametrize(
    "family,tf,freq",
    [("donchian", "H1", "1h"), ("pullback", "H1", "1h"), ("asian_fade", "M15", "15min"), ("pdh_break", "M15", "15min")],
)
def test_no_signal_depends_on_a_later_bar(family, tf, freq):
    """The signal on bar i is the same whether or not the bars after i exist."""
    from tools.research import strategies as st

    b = bars(freq=freq)
    s = st.make(st.Params(family, tf=tf))
    full = s.prepare(b, None, "EURUSD")
    for cut in (250, 400, 520):
        part = s.prepare(b.iloc[:cut], None, "EURUSD")
        assert np.array_equal(full["side"].to_numpy()[:cut], part["side"].to_numpy()), (family, cut)
        np.testing.assert_allclose(full["atr"].to_numpy()[:cut], part["atr"].to_numpy(), equal_nan=True)


def test_entries_stay_in_their_hours_and_skip_the_rollover():
    from tools.research import strategies as st

    idx = pd.date_range("2024-03-04 00:00", periods=96, freq="15min", tz="UTC")
    close_minute = lambda m: (idx + pd.Timedelta(minutes=15))[m]  # noqa: E731
    fade = st.make(st.Params("asian_fade", tf="M15")).wanted_mask(idx, None, "EURUSD")
    hours = {close_minute(i).hour for i in np.flatnonzero(fade)}
    assert hours == {23, 0, 1, 2, 3, 4, 5}
    trend = st.make(st.Params("donchian", tf="M15")).wanted_mask(idx, None, "EURUSD")
    closes = [close_minute(i) for i in np.flatnonzero(~trend)]
    assert [t.strftime("%H:%M") for t in closes] == ["21:00", "21:15", "21:30", "21:45", "22:00"]


def test_rsi_and_atr():
    from tools.research import strategies as st

    c = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    assert st.rsi(c, 3)[-1] == pytest.approx(100.0)
    h, lo = c + 0.5, c - 0.5
    # true ranges 1.0 (no previous close), then 1.5; Wilder: seeded with the mean of the first 3, then x += (tr - x) / 3
    x = (1.0 + 1.5 + 1.5) / 3
    for _ in range(3):
        x += (1.5 - x) / 3
    assert st.atr(h, lo, c, 3)[-1] == pytest.approx(x)


def test_the_walk_forward_trades_the_setting_that_was_best_before_each_window():
    from tools.research import lab

    rows = []
    for key, sign_2023, sign_2024 in (("a", 1, -1), ("b", -1, 1)):
        for day in pd.date_range("2023-01-10", "2025-09-30", freq="5D", tz="UTC"):
            sign = sign_2023 if day.year == 2023 else sign_2024
            rows.append({"key": key, "open_time": day, "close_time": day, "r_net": float(sign), "net": 50.0 * sign})
    oos = lab.walk_forward(pd.DataFrame(rows))
    first = oos[oos["fold"] == oos["fold"].min()]
    assert set(first["key"]) == {"a"}  # 2023 favoured a; the first test window (2024-01) trades a, and loses
    assert (first["r_net"] < 0).all()
    later = oos[oos["open_time"] >= pd.Timestamp("2025-01-02", tz="UTC")]
    assert set(later["key"]) == {"b"}


def test_the_us_open_families_run_the_reference_rule_in_its_window():
    from tools.research import lab
    from tools.research import strategies as st

    assert [len(lab.GRIDS[f]) for f in ("us_open_fx", "us_open_gold")] == [6, 4]
    assert lab.symbols_of("us_open_fx") == ["EURUSD", "GBPUSD", "USDJPY"]
    assert lab.symbols_of("us_open_gold") == ["XAUUSD"]
    assert lab.symbols_of("donchian") == lab.SYMBOLS
    p = st.RefParams("us_open_gold", rr=st.NO_TARGET, per_day=1)
    assert p.label() == "stop other side, target none, 1 a day"
    strategy, config = st.build(p, "XAUUSD")
    assert type(strategy).__name__ == "ScalpBreakout" and config.timeframe == "M5"
    q = config.params_for("XAUUSD")
    assert (q.range_start_utc, q.range_end_utc, q.entry_end_utc, q.exit_utc) == ("13:30", "14:00", "16:30", "19:30")
    assert (q.sl, q.rr, q.tz, q.max_hold_minutes, q.min_range_atr) == ("range_opposite", st.NO_TARGET, None, None, 0.5)
    idx = pd.date_range("2024-03-05 00:00", periods=288, freq="5min", tz="UTC")
    closes = (idx + pd.Timedelta(minutes=5))[strategy.wanted_mask(idx, config, "XAUUSD")]
    assert closes.min().strftime("%H:%M") == "14:05" and closes.max().strftime("%H:%M") == "16:30"


def minute_bars(start: str, end: str, drift_hour: int | None = None, seed: int = 5) -> pd.DataFrame:
    """One-minute bars on weekdays: noise, and at `drift_hour` a steady rise of 6 basis points an hour."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, end, freq="1min", tz="UTC", inclusive="left")
    idx = idx[idx.day_of_week < 5]
    step = rng.normal(0, 0.00003, len(idx))
    if drift_hour is not None:
        step = step + np.where(idx.hour == drift_hour, 0.0006 / 60, 0.0)
    close = 1.1 * np.exp(np.cumsum(step))
    open_ = np.concatenate([[1.1], close[:-1]])
    return pd.DataFrame({"open": open_, "close": close, "spread": 8.0}, index=idx)


def test_the_hours_study_never_keeps_a_holdout_bar():
    from tools.research import hours_study as hs
    from tools.research import lab

    h = hs.hourly(minute_bars("2025-10-13", "2025-10-21"))
    assert len(h) and h.index.max() < pd.Timestamp(lab.HOLDOUT_START)
    assert h.index.max() == pd.Timestamp("2025-10-15 23:00", tz="UTC")


def test_the_hours_study_finds_a_planted_drift_and_nothing_in_noise():
    from tools.research import hours_study as hs

    planted = hs.study(hs.hourly(minute_bars("2023-01-02", "2025-10-16", drift_hour=14)), 0.00001, 2)
    assert [k for k, v in planted.items() if not v["fails"]][:1] == ["14:00"]
    assert planted["14:00"]["design"]["excess"] > 5 and planted["14:00"]["check"]["t"] > 2
    assert "New York 12-17" in [k for k, v in planted.items() if not v["fails"]]  # the block that holds the hour
    noise = hs.study(hs.hourly(minute_bars("2023-01-02", "2025-10-16")), 0.00001, 2)
    assert [k for k, v in noise.items() if not v["fails"]] == []


def test_a_slot_over_midnight_belongs_to_the_day_it_started_on():
    from tools.research import hours_study as hs

    assert hs.block_hours(22, 7) == [22, 23, 0, 1, 2, 3, 4, 5, 6]
    h = hs.hourly(minute_bars("2024-03-04", "2024-03-07"))
    d = hs.slot_moves(h, hs.block_hours(22, 7))
    assert [str(x.date()) for x in d.index] == ["2024-03-04", "2024-03-05"]  # Mon 22:00 and Tue 22:00; Wed's is cut
    assert d["k"].tolist() == [9, 9]


def test_the_hours_study_verdict():
    from tools.research import hours_study as hs

    good = {"excess": 3.0, "t": 2.5, "cost": 1.0}
    assert hs.verdict(good, good) == []
    assert hs.verdict(good, {**good, "excess": -3.0}) == ["the sign changes"]
    assert hs.verdict(good, {**good, "t": 1.9}) == ["t below 2"]
    assert hs.verdict(good, {**good, "cost": 3.5}) == ["smaller than the cost"]


def test_the_scalping_mode_is_the_breakout_with_a_quick_exit_on_each_symbols_own_settings():
    from tools.research import lab
    from tools.research import strategies as st

    grid = lab.GRIDS["scalp_quick"]
    assert lab.symbols_of("scalp_quick") == ["XAUUSD", "BTCUSD"]
    assert sorted((p.rr, p.hold_min) for p in grid) == [(1.0, 30), (1.0, 60), (1.5, 30), (1.5, 60)]
    gold = st.build(grid[0], "XAUUSD")[1].params_for("XAUUSD")
    btc = st.build(grid[0], "BTCUSD")[1].params_for("BTCUSD")
    assert (gold.entry_end_utc, gold.exit_utc, gold.max_hold_minutes, gold.rr) == ("16:30", "19:30", 30, 1.0)
    assert (btc.entry_end_utc, btc.exit_utc, btc.max_hold_minutes) == ("17:00", "20:00", 30)
    # the earlier families' keys are unchanged, so their saved results still match their settings
    assert "hold_min" not in lab.GRIDS["us_open_gold"][0].key()


def test_a_trade_re_priced_on_a_cheaper_account():
    from tools.research import lab

    t = pd.DataFrame(
        {
            "r_net": [-1.05, 1.9],
            "spread_at_entry": [240.0, 240.0],
            "point": [0.001, 0.001],
            "lot_price": [0.01, 0.01],  # gold: 0.01 price a lot costs 1 USD
            "stop_dist": [20.0, 20.0],
            "risk_money": [50.0, 50.0],
        }
    )
    raw = lab.priced(t, spread_x=0.4, commission_rt=7.0)
    # 0.6 x 0.24 spread saved, 7 x 0.01 = 0.07 commission paid: +0.074 price, against a 20.0 stop
    assert raw["r_net"].tolist() == pytest.approx([-1.05 + 0.074 / 20, 1.9 + 0.074 / 20])
    assert raw["net"].tolist() == pytest.approx((raw["r_net"] * 50).tolist())
    assert raw["spread_at_entry"].tolist() == pytest.approx([96.0, 96.0])
    same = lab.priced(t, spread_x=1.0, commission_rt=0.0)
    assert same["r_net"].tolist() == pytest.approx(t["r_net"].tolist())


def test_the_overlap_scalper_reads_the_london_clock_and_is_priced_three_ways():
    """Its window and exit are on London time in winter and summer, and it is judged on Raw and Zero too."""
    from datetime import UTC, datetime

    from tools.research import lab
    from tools.research import strategies as st

    assert st.london_exit(datetime(2025, 1, 15, 14, 0, tzinfo=UTC), 16 * 60) == datetime(2025, 1, 15, 16, 0, tzinfo=UTC)
    assert st.london_exit(datetime(2025, 7, 15, 13, 0, tzinfo=UTC), 16 * 60) == datetime(2025, 7, 15, 15, 0, tzinfo=UTC)
    idx = pd.DatetimeIndex(["2025-01-15 12:55", "2025-01-15 13:00", "2025-07-15 12:00", "2025-07-15 14:45"], tz="UTC")
    s = st.OverlapScalp(st.ScalpParams("overlap_scalp"))
    # bars closing 13:00 (excluded), 13:05, 13:05 BST and 15:50 BST (after 15:45)
    assert s.wanted_mask(idx, None, "XAUUSD").tolist() == [False, True, True, False]
    grid = lab.GRIDS["overlap_scalp"]
    assert len(grid) == 8 and {p.rule for p in grid} == {"pullback", "burst"}
    assert {(p.rr, p.hold_min) for p in grid} == {(1.0, 30), (1.0, 60), (1.5, 30), (1.5, 60)}
    assert all(p.per_day == 4 for p in grid) and "overlap_scalp" in lab.PRICED
    assert lab.symbols_of("overlap_scalp") == ["XAUUSD", "EURUSD", "GBPUSD"]
