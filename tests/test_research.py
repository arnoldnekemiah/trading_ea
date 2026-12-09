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
    [
        ("donchian", "H1", "1h"),
        ("pullback", "H1", "1h"),
        ("asian_fade", "M15", "15min"),
        ("pdh_break", "M15", "15min"),
        ("trend_d1", "D1", "1D"),
    ],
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
    # Monday to Friday only: BTCUSD trades at weekends, the overlap does not (PRD 16 B35)
    weekend = pd.DatetimeIndex(
        ["2025-01-17 13:00", "2025-01-18 13:00", "2025-01-19 13:00", "2025-01-20 13:00"], tz="UTC"
    )
    assert s.wanted_mask(weekend, None, "BTCUSD").tolist() == [True, False, False, True]  # Fri, Sat, Sun, Mon
    grid = lab.GRIDS["overlap_scalp"]
    assert len(grid) == 8 and {p.rule for p in grid} == {"pullback", "burst"}
    assert {(p.rr, p.hold_min) for p in grid} == {(1.0, 30), (1.0, 60), (1.5, 30), (1.5, 60)}
    assert all(p.per_day == 4 for p in grid) and "overlap_scalp" in lab.PRICED
    assert lab.symbols_of("overlap_scalp") == ["XAUUSD", "EURUSD", "GBPUSD", "BTCUSD"]
    chosen = grid[lab.OWNER_SETTING["overlap_scalp"]]  # the setting the EA trades, run on the holdout
    assert (chosen.rule, chosen.rr, chosen.hold_min) == ("pullback", 1.0, 60)


def test_the_sixth_search_starts_from_the_rule_as_shipped_and_uses_the_eas_own_filters():
    """PRD 16 B41. The grid is the one written into docs/strategy-search.md before the runs; its first setting is
    E6 as shipped, so the comparison is like for like; and the two filters it adds are the definitions the EA
    already has (Indicators.mqh through the mirror), so a setting that won could be ported rule for rule."""
    import json

    from tools.mirror import indicators as ind
    from tools.research import lab
    from tools.research import strategies as st

    grid = lab.GRIDS["scalp_six"]
    assert len(grid) == 3 * 2 * 3 * 6 * 2 == 216 and len({p.key() for p in grid}) == 216
    assert len({p.label() for p in grid}) == 216 and "scalp_six" in lab.PRICED
    assert lab.symbols_of("scalp_six") == ["XAUUSD", "BTCUSD"] and "scalp_six" not in lab.OWNER_SETTING
    first, shipped = json.loads(grid[0].key()), json.loads(lab.GRIDS["overlap_scalp"][1].key())
    first.pop("family"), shipped.pop("family")
    assert first == shipped
    assert all(p.rule == "pullback" and p.per_day == 4 and p.hours == "overlap" for p in grid)
    windows = {(p.session_start, p.entry_end, p.exit_time) for p in grid}
    assert windows == {(780, 945, 960), (780, 1185, 1200), (480, 945, 960)}
    bands = {(p.vol_band, p.vol_min_pct, p.vol_max_pct) for p in grid}
    assert bands == {(False, 0.0, 100.0), (True, 50.0, 100.0), (True, 70.0, 100.0)}
    assert {(p.rr, p.hold_min) for p in grid} == {(1.0, 60), (1.5, 60), (1.5, 120), (2.0, 120)}
    assert {(p.sl_buffer_atr, p.min_stop_atr) for p in grid} == {(0.2, 0.5), (0.5, 1.0)}
    managed = {p.key() for p in grid if p.management is not None}
    assert len(managed) == 2 * 36 and all(p.rr == 2.0 for p in grid if p.management is not None)
    # the settings of the earlier searches keep their keys (their stored results are read by key)
    assert "htf" not in grid[0].key() and "vol_band" not in lab.GRIDS["scalp_always"][0].key()

    # the filters on made-up bars: a rising then falling market, 5-minute bars over 40 days
    n = 40 * 288
    index = pd.date_range("2025-01-06", periods=n, freq="5min", tz="UTC")
    rng = np.random.default_rng(7)
    close = 2000 + np.cumsum(np.where(np.arange(n) < n // 2, 0.05, -0.05) + rng.normal(0, 0.4, n))
    spread = np.abs(rng.normal(0.5, 0.2, n)) + 0.1
    ohlc = {"open": close - 0.1, "high": close + spread, "low": close - spread, "close": close}
    bars = pd.DataFrame(ohlc, index=index)
    p = st.ScalpParams("scalp_six", htf=1, vol_band=True, vol_min_pct=70.0, vol_lookback=400)
    plain = st.scalp_setups(bars, st.ScalpParams("scalp_six"))
    both = st.scalp_setups(bars, p)
    # the rank is the mirror's atr_percentile, the trend the mirror's htf_trend
    want_rank = np.asarray(ind.atr_percentile(both["atr"].tolist(), 400), float)
    assert np.allclose(both["pct"].to_numpy(), want_rank, equal_nan=True)
    x = ind.BarCtx(300, (index.as_unit("s").asi8).tolist(), [], [], [], close.tolist(), [])
    assert both["htf"].tolist() == ind.htf_trend(x, ind.HTF_H1)
    # a filter only removes setups, and what is left agrees with both
    kept = both["side"].to_numpy() != 0
    assert kept.sum() > 0 and (plain["side"].to_numpy() != 0).sum() > kept.sum()
    assert (both["side"].to_numpy()[kept] == plain["side"].to_numpy()[kept]).all()
    assert (both["side"].to_numpy()[kept] == both["htf"].to_numpy()[kept]).all()
    assert (both["pct"].to_numpy()[kept] >= 70.0).all()
    # no lookahead: the same values when later bars are cut off
    cut = st.scalp_setups(bars.iloc[: n // 2], p)
    assert cut["side"].tolist() == both["side"].iloc[: n // 2].tolist()


# ----------------------------------------------------------------------------- the owner's dual-mode spec


def spec_bars(n: int, freq: str, seed: int = 5) -> pd.DataFrame:
    """A random walk with trending and quiet stretches, and tick volume."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2024-01-01 00:00", periods=n, freq=freq, tz="UTC")
    drift = np.where((np.arange(n) // 900) % 2 == 0, 0.00012, 0.0)
    c = 1.1 + np.cumsum(drift + rng.normal(0, 0.0006, n))
    o = np.concatenate([[c[0]], c[:-1]])
    h = np.maximum(o, c) + rng.uniform(0, 0.0004, n)
    lo = np.minimum(o, c) - rng.uniform(0, 0.0004, n)
    vol = rng.integers(50, 400, n).astype(float)
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c, "tick_volume": vol, "spread": 8.0}, index=idx)


def adx_by_hand(h, lo, c, n=14):
    """ADX written out bar by bar, Wilder's way (sums seeded with the first n values)."""
    tr, pdm, mdm = [], [], []
    for i in range(1, len(c)):
        up, down = h[i] - h[i - 1], lo[i - 1] - lo[i]
        pdm.append(up if up > down and up > 0 else 0.0)
        mdm.append(down if down > up and down > 0 else 0.0)
        tr.append(max(h[i] - lo[i], abs(h[i] - c[i - 1]), abs(lo[i] - c[i - 1])))
    out = [float("nan")] * len(c)
    a = p = m = 0.0
    dxs = []
    adx_v = None
    for k in range(len(tr)):
        if k < n - 1:
            continue
        if k == n - 1:
            a, p, m = sum(tr[:n]), sum(pdm[:n]), sum(mdm[:n])
        else:
            a, p, m = a - a / n + tr[k], p - p / n + pdm[k], m - m / n + mdm[k]
        pdi, mdi = 100 * p / a, 100 * m / a
        dxs.append(100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi > 0 else 0.0)
        if len(dxs) == n:
            adx_v = sum(dxs) / n
        elif len(dxs) > n:
            adx_v = (adx_v * (n - 1) + dxs[-1]) / n
        if adx_v is not None:
            out[k + 1] = adx_v
    return np.array(out)


def test_adx_matches_wilders_definition_by_hand():
    from tools.research import strategies as st

    b = spec_bars(400, "1h")
    h, lo, c = (b[k].to_numpy(float) for k in ("high", "low", "close"))
    got, want = st.adx(h, lo, c, 14), adx_by_hand(h, lo, c, 14)
    np.testing.assert_allclose(got, want, rtol=1e-9, equal_nan=True)
    assert np.isnan(got[:27]).all() and np.isfinite(got[27:]).all() and (got[27:] >= 0).all() and (got <= 100).any()


def test_the_regime_reads_closed_higher_timeframe_bars_only():
    from tools.research import strategies as st

    b = spec_bars(12000, "5min")
    full = st.regime(b, 300)
    assert set(np.unique(full)) <= {st.REGIME_NONE, st.REGIME_UP, st.REGIME_DOWN, st.REGIME_QUIET, st.REGIME_CHAOS}
    assert (full == st.REGIME_UP).any() and (full == st.REGIME_QUIET).any()
    for cut in (9001, 10007, 11500):  # cut inside an H1 and an H4 bar: the open bar must not count
        part = st.regime(b.iloc[:cut], 300)
        assert np.array_equal(full[:cut], part), cut
    # the label changes only when an H1 bar closes (on the hour)
    close = b.index + pd.Timedelta(minutes=5)
    changes = np.flatnonzero(np.diff(full) != 0) + 1
    assert len(changes) and all(close[k].minute == 0 for k in changes)


@pytest.mark.parametrize("family", ["spec_normal", "spec_scalp"])
def test_the_spec_modes_trade_only_in_their_regime_and_hours_and_never_look_ahead(family):
    from tools.research import lab
    from tools.research import strategies as st

    grid = lab.GRIDS[family]
    assert (
        len(grid) == 4 and family in lab.PRICED and lab.symbols_of(family) == ["XAUUSD", "EURUSD", "GBPUSD", "BTCUSD"]
    )
    freq = {"M5": "5min", "M15": "15min", "H1": "1h"}
    for p in grid:
        b = spec_bars(14000 if p.tf != "H1" else 6000, freq[p.tf])
        s, _ = st.build(p, "EURUSD")
        f = s.prepare(b, None, "EURUSD")
        side, reg = f["side"].to_numpy(), f["regime"].to_numpy()
        assert (side != 0).sum() > 5, p.label()
        if family == "spec_normal":
            assert (reg[side == 1] == st.REGIME_UP).all() and (reg[side == -1] == st.REGIME_DOWN).all()
            assert p.management.breakeven_at_r == 1.0 and p.management.trail_atr_mult == 2.0
        elif p.regime_filter:
            assert (reg[side != 0] == st.REGIME_QUIET).all()
        hit = f.index[side != 0]
        wanted = s.wanted_mask(hit, None, "EURUSD")
        close = hit + s.tf
        expected = st.spec_hours(close, p.hours, "EURUSD")
        assert np.array_equal(wanted, expected & ~st.in_window(st.minute_of_day(close), *st.ROLLOVER))
        cut = len(b) - 1777
        part = s.prepare(b.iloc[:cut], None, "EURUSD")
        assert np.array_equal(side[:cut], part["side"].to_numpy()), p.label()
        np.testing.assert_allclose(f["level"].to_numpy()[:cut], part["level"].to_numpy(), equal_nan=True)
    btc = st.spec_hours(pd.DatetimeIndex(["2025-01-18 03:00"], tz="UTC"), "spec", "BTCUSD")
    fx = st.spec_hours(pd.DatetimeIndex(["2025-01-17 03:00", "2025-01-17 12:00"], tz="UTC"), "spec", "EURUSD")
    assert btc.tolist() == [True] and fx.tolist() == [False, True]


def test_the_scalp_target_is_the_nearer_of_the_middle_band_and_1_3r():
    from tools.research import strategies as st

    s = st.SpecScalp(st.SpecParams("spec_scalp", tf="M5", rr=1.3))
    assert s.target({"mid": [1.1010]}, 0, 1, 1.1000, 0.0010) == 1.1010  # mid 1R away: nearer than 1.3R
    assert s.target({"mid": [1.1020]}, 0, 1, 1.1000, 0.0010) == pytest.approx(1.1013)  # 1.3R nearer
    assert s.target({"mid": [1.0995]}, 0, 1, 1.1000, 0.0010) is None  # past the middle already
    assert s.target({"mid": [1.0990]}, 0, -1, 1.1000, 0.0010) == 1.0990


def test_the_pyramid_lock_covers_the_new_layers_loss_and_the_lots_shrink():
    from tools.research import pyramid as py

    for side, layers, price in [
        (1, [(2650.0, 1.0)], 2654.0),
        (1, [(2650.0, 1.0), (2654.0, 0.5)], 2659.0),
        (-1, [(1.1000, 1.0)], 1.0950),
    ]:
        lots = py.LAYERS["spec_normal"][len(layers)]
        buffer = 0.3 if side > 0 else 0.0002
        s = py.lock_stop(side, layers, price, lots, buffer)
        locked = sum(v * (s - e) * side for e, v in layers)
        loss = lots * (price - s) * side
        assert locked - loss == pytest.approx(buffer * (sum(v for _, v in layers) + lots))  # >= 0 by the buffer
        assert (price - s) * side > 0  # the stop is still on the safe side of the new entry
    for plan in py.LAYERS.values():
        assert plan[0] == 1.0 and all(b < a for a, b in zip(plan, plan[1:], strict=False))
    assert len(py.LAYERS["spec_normal"]) == 3 and len(py.LAYERS["spec_scalp"]) == 2


def m1_path(prices: list[float], start: str = "2024-03-05 10:00") -> pd.DataFrame:
    idx = pd.date_range(start, periods=len(prices), freq="1min", tz="UTC")
    c = np.array(prices)
    o = np.concatenate([[c[0]], c[:-1]])
    return pd.DataFrame(
        {"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c, "spread": 0.0}, index=idx
    )


class _Spec:
    point = 0.01

    @staticmethod
    def round_price(x: float) -> float:
        return round(x, 2)


def test_a_layered_basket_that_reverses_closes_at_or_above_zero_without_a_gap():
    """Up 3 ATR in steps (layers added), then straight down through every stop: the free-roll lock holds."""
    from tools.research import pyramid as py

    up = list(np.linspace(100.0, 106.0, 61))
    m1 = m1_path(up + list(np.linspace(106.0, 90.0, 40)))
    # 5-minute strategy bars: every one closes up with high volume while price rises
    tf = m1.resample("5min", label="left", closed="left").agg({"open": "first", "close": "last"}).dropna()
    feats = pd.DataFrame(
        {"open": tf["open"], "close": tf["close"], "atr": 1.0, "rsi7": 60.0, "busy": True}, index=tf.index
    )
    args = (1, 100.0, 98.0, 150.0, m1.index[-1] + pd.Timedelta(minutes=5), m1, feats, 300, "spec_scalp", _Spec, 0.0)
    base = py.replay(*args, None, None, pyramid=False)
    more = py.replay(*args, None, None, pyramid=True)
    assert base.reason == "sl" and base.r == pytest.approx(-1.0)
    assert more.layers == 2 and more.r > -1e-9  # the lock moved the first layer's stop to the basket's break-even


def test_the_scalp_basket_closes_at_the_first_layers_target_profit():
    from tools.research import pyramid as py

    m1 = m1_path(list(np.linspace(100.0, 101.2, 80)))
    tf = m1.resample("5min", label="left", closed="left").agg({"open": "first", "close": "last"}).dropna()
    feats = pd.DataFrame(
        {"open": tf["open"], "close": tf["close"], "atr": 0.5, "rsi7": 60.0, "busy": True}, index=tf.index
    )
    args = (1, 100.0, 99.0, 101.0, m1.index[-1] + pd.Timedelta(minutes=5), m1, feats, 300, "spec_scalp", _Spec, 0.0)
    more = py.replay(*args, None, None, pyramid=True)
    assert more.layers == 2 and more.reason == "basket" and 1.0 <= more.r < 1.2


def test_the_raw_variants_only_read_the_spread_at_raw_and_btcusd_normal_exits_before_the_rollover():
    from datetime import UTC, datetime

    from tools.research import lab
    from tools.research import strategies as st

    for f in ("spec_normal", "spec_scalp"):
        base, raw = lab.GRIDS[f], lab.GRIDS[f"{f}_raw"]
        assert [p.spread_scale for p in raw] == [0.4] * 4 and all(p.spread_scale == 1.0 for p in base)
        assert [p.label() for p in raw] == [p.label() for p in base] and f"{f}_raw" in lab.PRICED
        assert '"spread_scale"' not in base[0].key() and '"spread_scale": 0.4' in raw[0].key()
        assert isinstance(st.build(raw[0], "EURUSD")[0], st.SpecNormal if f == "spec_normal" else st.SpecScalp)
    s = st.SpecNormal(lab.GRIDS["spec_normal"][0])
    s.symbol = "BTCUSD"
    assert s.expiry(datetime(2025, 3, 4, 10, 15, tzinfo=UTC)) == datetime(2025, 3, 4, 20, 55, tzinfo=UTC)
    assert s.expiry(datetime(2025, 3, 4, 22, 30, tzinfo=UTC)) == datetime(2025, 3, 5, 20, 55, tzinfo=UTC)
    s.symbol = "XAUUSD"
    assert s.expiry(datetime(2025, 3, 4, 10, 15, tzinfo=UTC)) == datetime(2025, 3, 6, 10, 15, tzinfo=UTC)


# ----------------------------------------------------------------------------- the seventh search (PRD 16 B44)


def m15(rows: list[tuple], start: str) -> pd.DataFrame:
    """M15 bars from (open, high, low, close) rows."""
    idx = pd.date_range(start, periods=len(rows), freq="15min", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx).assign(spread=8.0)


def quiet_day(start: str, level: float = 1.1000, bars_n: int = 96) -> pd.DataFrame:
    """A day that stays within 10 pips of `level`: high level + 0.0010, low level - 0.0010."""
    rows = [(level, level + 0.0010, level - 0.0010, level)] * bars_n
    return m15(rows, start)


@pytest.mark.parametrize("family", ["sweep_reclaim", "gap_fade"])
def test_the_seventh_search_grids_are_the_ones_fixed_in_the_prd_and_never_look_ahead(family):
    from tools.research import lab
    from tools.research import strategies as st

    grid = lab.GRIDS[family]
    assert len(grid) == {"sweep_reclaim": 24, "gap_fade": 12}[family] == len({p.key() for p in grid})
    assert len({p.label() for p in grid}) == len(grid)
    if family == "sweep_reclaim":
        assert {(p.level, p.bars, p.buffer_atr) for p in grid} == {
            (lv, n, b) for lv in ("pdh", "asian") for n in (1, 3) for b in (0.1, 0.3)
        }
        assert {(p.target, p.rr) for p in grid} == {("rr", 1.5), ("rr", 2.5), ("mid", 0.0)}
        assert lab.symbols_of(family) == ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY", "BTCUSD"]
    else:
        assert {(p.gap_atr, p.stop_gaps, p.exit_hour) for p in grid} == {
            (g, k, x) for g in (1.0, 2.0, 4.0) for k in (1.0, 2.0) for x in (8, 20)
        }
        assert all(p.per_day == 1 for p in grid)  # one trade a gap
        assert "BTCUSD" not in lab.symbols_of(family)
    assert all(p.max_spread_stop_frac == 0.25 and p.tf == "M15" for p in grid)
    # three weeks of bars with weekends in them: a setup on bar i is the same whether the later bars exist or not
    b = bars(n=2000)
    b = b[b.index.day_of_week < 5]
    for p in grid:
        s, config = st.build(p, "EURUSD")
        full = s.prepare(b, config, "EURUSD")
        for cut in (333, 777, 1200):
            part = s.prepare(b.iloc[:cut], config, "EURUSD")
            for col in ("side", "level", "target", "atr"):
                np.testing.assert_allclose(
                    full[col].to_numpy()[:cut], part[col].to_numpy(), equal_nan=True, err_msg=f"{p.label()} {col}"
                )


def test_a_sweep_of_the_previous_days_high_that_closes_back_inside_is_sold():
    from tools.research import strategies as st

    day1 = quiet_day("2024-03-05 00:00")  # Tuesday: high 1.1010, low 1.0990
    flat = (1.1005, 1.1008, 1.1002, 1.1005)
    sweep = (1.1006, 1.1016, 1.1003, 1.1004)  # trades through 1.1010 and closes back under it, a falling bar
    day2 = m15([flat] * 40 + [sweep] + [flat] * 10, "2024-03-06 00:00")
    b = pd.concat([day1, day2])
    p = st.SweepParams(level="pdh", bars=1, buffer_atr=0.1, min_stop_atr=0.0, max_stop_atr=99.0)
    f = st.sweep_setups(b, p)
    i = 96 + 40
    assert f["side"].to_numpy()[i] == -1 and int((f["side"] != 0).sum()) == 1
    assert f["level"].to_numpy()[i] == pytest.approx(1.1016 + 0.1 * f["atr"].to_numpy()[i])  # beyond the sweep's high
    assert np.isnan(f["target"].to_numpy()[i])  # an R target
    mid = st.sweep_setups(b, st.SweepParams(level="pdh", target="mid", min_stop_atr=0.0, max_stop_atr=99.0))
    assert mid["target"].to_numpy()[i] == pytest.approx(1.1000)  # the middle of the previous day's range
    # a rising bar that does the same is not a rejection; nor is a bar that never traded through the level
    up = (1.1003, 1.1016, 1.1002, 1.1004)
    inside = (1.1006, 1.1009, 1.1003, 1.1004)
    for other in (up, inside):
        b2 = pd.concat([day1, m15([flat] * 40 + [other] + [flat] * 10, "2024-03-06 00:00")])
        assert not (st.sweep_setups(b2, p)["side"] != 0).any()
    # the stop must be within its band of ATR from the close: it is 12 pips and a bit here
    stop_atr = (f["level"].to_numpy()[i] - 1.1004) / f["atr"].to_numpy()[i]
    bands = ((0.0, stop_atr - 0.01, False), (stop_atr + 0.01, 99.0, False), (stop_atr - 0.01, stop_atr + 0.01, True))
    for lo_k, hi_k, kept in bands:
        q = st.SweepParams(level="pdh", min_stop_atr=lo_k, max_stop_atr=hi_k)
        assert bool((st.sweep_setups(b, q)["side"] != 0).any()) is kept


def test_a_close_beyond_the_level_may_come_back_within_three_bars_only():
    from tools.research import strategies as st

    day1 = quiet_day("2024-03-05 00:00")
    flat = (1.1005, 1.1008, 1.1002, 1.1005)
    out1 = (1.1005, 1.1018, 1.1004, 1.1014)  # closes above 1.1010
    out2 = (1.1014, 1.1022, 1.1012, 1.1016)
    back = (1.1016, 1.1017, 1.1003, 1.1005)  # the first close back inside, a falling bar

    def setups(outside: list[tuple], n: int) -> pd.DataFrame:
        b = pd.concat([day1, m15([flat] * 40 + outside + [back] + [flat] * 5, "2024-03-06 00:00")])
        p = st.SweepParams(level="pdh", bars=n, buffer_atr=0.0, min_stop_atr=0.0, max_stop_atr=99.0)
        return st.sweep_setups(b, p)

    two = setups([out1, out2], 3)
    i = 96 + 42
    assert two["side"].to_numpy()[i] == -1
    assert two["level"].to_numpy()[i] == pytest.approx(1.1022)  # the highest high of the whole sweep
    assert not (setups([out1, out2], 1)["side"] != 0).any()  # "on the same bar" does not take it
    assert not (setups([out1, out2, out2], 3)["side"] != 0).any()  # three closes outside: a breakout, not a sweep


def test_the_asian_range_is_known_from_seven_and_sunday_evening_is_not_a_day():
    from tools.research import strategies as st

    # Friday, then two hours of Sunday evening, then Monday
    friday = quiet_day("2024-03-08 00:00", 1.1000, 84)  # to 21:00
    sunday = quiet_day("2024-03-10 22:00", 1.2000, 8)
    monday = quiet_day("2024-03-11 00:00", 1.1500, 60)
    b = pd.concat([friday, sunday, monday])
    top, bottom = st.sweep_levels(b, "pdh")
    assert np.isnan(top[:84]).all()  # no day before the first
    assert top[84:92] == pytest.approx(1.1010)  # Sunday evening reads Friday
    assert top[92:] == pytest.approx(1.1010) and bottom[92:] == pytest.approx(1.0990)  # and so does Monday
    top, bottom = st.sweep_levels(b, "asian")
    mon = np.arange(92, 152)
    assert np.isnan(top[mon[:28]]).all()  # bars opening before 07:00: the range is not complete
    assert top[mon[28:]] == pytest.approx(1.1510) and bottom[mon[28:]] == pytest.approx(1.1490)
    assert np.isnan(top[84:92]).all()  # Sunday evening has no 00:00-07:00 range
    # the entry hours and the exits
    idx = pd.date_range("2024-03-11 00:00", periods=96, freq="15min", tz="UTC")
    closes = idx + pd.Timedelta(minutes=15)
    for level, first, last, out in (("pdh", "07:00", "19:00", "20:45"), ("asian", "07:15", "12:00", "16:00")):
        s = st.SweepReclaim(st.SweepParams(level=level))
        wanted = closes[s.wanted_mask(idx, None, "EURUSD")]
        assert (wanted[0].strftime("%H:%M"), wanted[-1].strftime("%H:%M")) == (first, last)
        assert s.expiry(wanted[0].to_pydatetime()).strftime("%d %H:%M") == f"11 {out}"


def test_a_weekend_gap_is_faded_toward_the_last_close_while_it_is_open():
    from tools.research import strategies as st

    friday = quiet_day("2024-03-08 00:00", 1.1000, 84)  # last close 1.1000, ATR about 20 pips
    up = (1.1060, 1.1065, 1.1055, 1.1060)  # Sunday opens 60 pips higher and stays there
    sunday = m15([up] * 8, "2024-03-10 22:00")
    b = pd.concat([friday, sunday])
    p = st.GapParams(gap_atr=2.0, stop_gaps=1.0, exit_hour=8)
    f = st.gap_setups(b, p)
    side = f["side"].to_numpy()
    assert (side[:84] == 0).all() and (side[84:] == -1).all()  # sell: back toward Friday's close
    assert f["target"].to_numpy()[84:] == pytest.approx(1.1000)
    assert f["level"].to_numpy()[84:] == pytest.approx(1.1060 + 0.0060)  # one gap beyond the close
    assert st.gap_setups(b, st.GapParams(stop_gaps=2.0))["level"].to_numpy()[-1] == pytest.approx(1.1060 + 0.0120)
    assert not (st.gap_setups(b, st.GapParams(gap_atr=4.0))["side"] != 0).any()  # 60 pips is not 4 ATR here
    # once price has come back to the last close the gap is closed, for the rest of the day
    fill = (1.1060, 1.1061, 1.0999, 1.1050)
    filled = pd.concat([friday, m15([up] * 2 + [fill] + [up] * 5, "2024-03-10 22:00")])
    assert st.gap_setups(filled, p)["side"].to_numpy()[84:].tolist() == [-1, -1, 0, 0, 0, 0, 0, 0]
    # a night's pause is not a closure, and the day after the gap does not trade it
    monday = m15([up] * 8, "2024-03-11 00:00")
    assert (st.gap_setups(pd.concat([friday, sunday, monday]), p)["side"].to_numpy()[92:] == 0).all()
    night = pd.concat([friday.iloc[:40], m15([up] * 8, "2024-03-08 22:00")])
    assert not (st.gap_setups(night, p)["side"] != 0).any()
    # entries on bars closing 22:15 to 23:45 UTC (the rollover's bars are skipped), out by 08:00 the next day
    s = st.GapFade(p)
    idx = sunday.index
    wanted = (idx + pd.Timedelta(minutes=15))[s.wanted_mask(idx, None, "EURUSD")]
    assert [t.strftime("%H:%M") for t in wanted] == ["22:15", "22:30", "22:45", "23:00", "23:15", "23:30", "23:45"]
    assert s.expiry(wanted[0].to_pydatetime()) == pd.Timestamp("2024-03-11 08:00", tz="UTC").to_pydatetime()


# ----------------------------------------------------------------------------- the eighth search (PRD 16 B45)


def test_the_book_grid_is_the_one_fixed_in_the_prd_and_no_rule_looks_ahead():
    from tools.research import lab
    from tools.research import strategies as st

    assert list(st.BOOK_NUMBER.values()) == [1, 3, 4, 5, 6, 8, 9, 10, 11, 12, 14]  # 2, 7, 13 and 15 are not testable
    assert lab.BOOK_FAMILIES == [f"book_{rule}" for rule in st.BOOK_RR] and len(lab.BOOK_FAMILIES) == 11
    targets = {"ema_stoch": 2.0, "bb_rsi_stoch": 2.0, "sma_stoch": 1.5, "ema5_rsi": 0.625, "ha_ema": 1.2, "bb_rsi": 0.5}
    for rule, rr in targets.items():  # the book's take-profit over its stop
        assert st.BOOK_RR[rule] == rr
    assert st.BOOK_RR["macd2"] == pytest.approx(20 / 12)
    b = bars(n=1500, freq="5min", seed=9)
    for family in lab.BOOK_FAMILIES:
        grid = lab.GRIDS[family]
        assert lab.symbols_of(family) == ["XAUUSD", "BTCUSD"]  # E6's two symbols
        assert {(p.tf, p.stop_atr, p.hours) for p in grid} == {
            (tf, k, hrs) for tf in ("M1", "M5") for k in (1.0, 2.0) for hrs in ("all", "day")
        }
        assert len({p.key() for p in grid}) == 8
        assert all(p.per_day == 4 and p.max_spread_stop_frac == 0.25 for p in grid)
        s, config = st.build(grid[0], "XAUUSD")
        full = s.prepare(b, config, "XAUUSD")
        assert (full["side"] != 0).any(), family  # the rule fires at all
        for cut in (400, 777, 1203):
            part = s.prepare(b.iloc[:cut], config, "XAUUSD")
            for col in ("side", "level", "atr"):
                np.testing.assert_allclose(
                    full[col].to_numpy()[:cut], part[col].to_numpy(), equal_nan=True, err_msg=f"{family} {col}"
                )
        # the stop is stop_atr ATR from the close, on the losing side
        i = np.flatnonzero(full["side"].to_numpy())
        c = b["close"].to_numpy()[i]
        want = c - full["side"].to_numpy()[i] * grid[0].stop_atr * full["atr"].to_numpy()[i]
        np.testing.assert_allclose(full["level"].to_numpy()[i], want)
    # E6's own rule on M1, at every hour
    assert [(p.tf, p.hours, p.rule, p.rr, p.hold_min) for p in lab.GRIDS["scalp_m1"]] == [
        ("M1", "always", "pullback", 1.0, 20),
        ("M1", "always", "pullback", 1.0, 60),
    ]
    # hours and the time exit
    idx = pd.date_range("2024-03-05 00:00", periods=288, freq="5min", tz="UTC")
    closes = idx + pd.Timedelta(minutes=5)
    day = st.BookScalp(st.BookParams("book_macd2", "macd2", hours="day"))
    wanted = closes[day.wanted_mask(idx, None, "XAUUSD")]
    assert (wanted[0].strftime("%H:%M"), wanted[-1].strftime("%H:%M")) == ("07:05", "20:00")
    every = closes[st.BookScalp(st.BookParams("book_macd2", "macd2")).wanted_mask(idx, None, "XAUUSD")]
    assert len(every) == 288 - 14  # all but the rollover: bars closing 20:55 to 22:00
    t0 = closes[100].to_pydatetime()
    assert (day.expiry(t0) - t0).total_seconds() == 3600
    m1 = st.BookScalp(st.BookParams("book_macd2", "macd2", tf="M1"))
    assert (m1.expiry(t0) - t0).total_seconds() == 1800


def test_the_books_indicators_by_hand():
    from tools.research import strategies as st

    h = np.array([10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0])
    lo = h - 2.0
    c = np.array([9.0, 10.0, 11.5, 12.0, 14.0, 13.0, 15.5])
    k = st.stochastic(h, lo, c, 5, 1)  # raw %K: the close's place in the last 5 bars' range
    assert np.isnan(k[:4]).all()
    assert k[4] == pytest.approx(100 * (14.0 - 8.0) / (14.0 - 8.0))
    assert k[5] == pytest.approx(100 * (13.0 - 9.0) / (15.0 - 9.0))
    slow = st.stochastic(h, lo, c, 5, 3)
    assert np.isnan(slow[:6]).all() and slow[6] == pytest.approx(np.mean(k[4:7]))
    flat = st.stochastic(np.full(6, 5.0), np.full(6, 5.0), np.full(6, 5.0), 5, 1)
    assert flat[5] == 50.0  # no range: the middle
    # Heiken Ashi: the close is the bar's average, the open the middle of the candle before
    o = np.array([10.0, 12.0, 11.0])
    hh, ll, cc = o + 2.0, o - 1.0, o + 1.0
    ha_o, ha_c = st.heiken_ashi(o, hh, ll, cc)
    assert ha_c.tolist() == [(10 + 12 + 9 + 11) / 4, (12 + 14 + 11 + 13) / 4, (11 + 13 + 10 + 12) / 4]
    assert ha_o.tolist() == [10.5, (10.5 + 10.5) / 2, (10.5 + 12.5) / 2]
    # the MACD histogram is above zero in a steady rise that speeds up, below in a fall that speeds up
    up = np.cumsum(np.linspace(0.1, 2.0, 300))
    assert st.macd_hist(up, 12, 26, 9)[-1] > 0 > st.macd_hist(-up, 12, 26, 9)[-1]
    # +DI over -DI in a rising market
    rise = np.arange(100, 200, dtype=float)
    pdi, mdi = st.directional(rise + 1, rise - 1, rise, 20)
    assert pdi[-1] > 0 and mdi[-1] == 0.0 and np.isnan(pdi[:20]).all()
    assert st.sma(np.array([1.0, 2.0, 3.0, 4.0]), 2).tolist()[1:] == [1.5, 2.5, 3.5]


def test_a_book_rule_fires_on_the_bar_its_conditions_meet():
    from tools.research import strategies as st

    # rule 14: a touch of the lower Bollinger band and a close back inside, with RSI(9) under 30
    rng = np.random.default_rng(2)
    c = 100 + np.cumsum(rng.normal(0, 0.05, 80))
    c = np.concatenate([c, c[-1] - np.arange(1, 9) * 0.6])  # eight falling bars: RSI low, price at the band
    o = np.concatenate([[c[0]], c[:-1]])
    b = pd.DataFrame(
        {"open": o, "high": np.maximum(o, c) + 0.02, "low": np.minimum(o, c) - 0.02, "close": c},
        index=pd.date_range("2024-03-05", periods=len(c), freq="5min", tz="UTC"),
    )
    assert st.book_sides("bb_rsi", b)[-1] == 0  # the last bar closes outside the band: no bounce yet
    assert st.book_sides("bb_rsi_stoch", b)[-1] == 1  # rule 3 buys that close outside
    mid = pd.Series(c).rolling(20).mean().iloc[-1]
    sd = pd.Series(c).rolling(20).std(ddof=0).iloc[-1]
    lower = mid - 2 * sd
    bounce = b.copy()
    bounce.iloc[-1, bounce.columns.get_loc("low")] = lower - 1.0
    bounce.iloc[-1, bounce.columns.get_loc("close")] = lower + 5 * sd  # far back inside: the band moves with it
    sides = st.book_sides("bb_rsi", bounce)
    r9 = st.rsi(bounce["close"].to_numpy(), 9)[-1]
    assert sides[-1] == (1 if r9 < 30 else 0)
    with pytest.raises(KeyError):
        st.book_sides("ichimoku", b)


def test_a_stopped_selection_keeps_the_pairs_it_finished_and_resume_skips_them(tmp_path, monkeypatch):
    """Each family-symbol's file is written when its last setting is in (a run killed later loses only the pair it
    was on), and `resume` runs only the pairs without a file."""
    from tools.research import lab

    ran: list[tuple[str, str, int]] = []

    class Stopped(Exception):
        pass

    class Pool:
        def __init__(self, max_workers):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def map(self, fn, tasks, chunksize=1):
            for f, s, i, _ in tasks:
                if stop_at == (s, i):
                    raise Stopped
                ran.append((f, s, i))
                yield pd.DataFrame({"setting": [f"{i}"], "r": [1.0]}) if i else pd.DataFrame()

    monkeypatch.setattr(lab, "OUT", tmp_path)
    monkeypatch.setattr(lab, "ProcessPoolExecutor", Pool)
    family, n = "scalp_m1", len(lab.GRIDS["scalp_m1"])
    stop_at = ("BTCUSD", n - 1)
    with pytest.raises(Stopped):
        lab.run_all("choose", [family], 2)
    saved = sorted(p.name for p in (tmp_path / "choose").iterdir())
    assert saved == [f"{family}-XAUUSD.parquet"]
    assert lab.load("choose", family, "XAUUSD")["setting"].tolist() == [f"{i}" for i in range(1, n)]
    ran.clear()
    stop_at = None
    lab.run_all("choose", [family], 2, resume=True)
    assert ran == [(family, "BTCUSD", i) for i in range(n)]
    ran.clear()
    lab.run_all("choose", [family], 2, only=["XAUUSD"])  # without `resume` a pair is run again
    assert ran == [(family, "XAUUSD", i) for i in range(n)]


def daily(n: int = 400, seed: int = 9) -> pd.DataFrame:
    """Daily bars as a broker draws forex: Monday to Friday, and Sunday's two hours as a bar of their own."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2024-01-01", periods=n, freq="1D", tz="UTC")
    idx = idx[idx.day_of_week != 5]
    c = 100.0 + np.cumsum(rng.normal(0.05, 1.0, len(idx)))
    o = np.concatenate([[c[0]], c[:-1]])
    wide = np.where(idx.day_of_week == 6, 0.1, 1.0)  # Sunday's bar is short
    return pd.DataFrame(
        {"open": o, "high": np.maximum(o, c) + 0.4 * wide, "low": np.minimum(o, c) - 0.4 * wide, "close": c}, index=idx
    )


def test_the_ninth_searchs_trend_grid_is_the_one_fixed_in_the_prd():
    """PRD 16 B47, T: the channel breakout on daily bars. N 20 or 55, stop and trail 2 or 3 ATR, a 10R target so the
    order has one, out after 90 days, on the five symbols; sized so that no trade falls below the smallest lot, and
    BTCUSD held over the rollover with its swap counted."""
    from tools.research import lab
    from tools.research import strategies as st

    grid = lab.GRIDS["trend_d1"]
    assert [(p.n, p.sl_atr) for p in grid] == [(20, 2.0), (20, 3.0), (55, 2.0), (55, 3.0)]
    assert len({p.key() for p in grid}) == 4
    for p in grid:
        assert (p.tf, p.target, p.max_hold_h) == ("D1", "trail", 24.0 * 90) and st.TF_SECONDS[p.tf] == 86400
        assert p.management.trail_atr_mult == p.sl_atr and p.management.trail_after_r is None  # trails at once
        assert p.management.breakeven_at_r is None and p.management.partial_tp_r is None
        s = st.make(p)
        assert isinstance(s, st.TrendDaily) and s.target_price({}, 0, 1, 100.0, 5.0) == 150.0  # 10R
        assert s.history_bars(None, "XAUUSD") == p.n + 20
    assert lab.symbols_of("trend_d1") == ["XAUUSD", "BTCUSD", "EURUSD", "GBPUSD", "USDJPY"]
    assert lab.FAMILY_EQUITY == {"trend_d1": 1_000_000.0} and lab.HOLDS_OVER_ROLLOVER == {"trend_d1"}
    assert lab.risk_config("BTCUSD", 2, True).crypto_block_over_rollover is False
    assert lab.risk_config("BTCUSD", 2).crypto_block_over_rollover is True  # every other family


def test_a_signal_before_a_weekend_is_taken_at_the_first_bar_after_it():
    from tools.research import strategies as st

    b = daily()
    s = st.make(st.Params("trend_d1", tf="D1", n=20))
    plain = st.Donchian(s.p).signals(None, b)
    side = s.prepare(b, None, "EURUSD")["side"].to_numpy()
    friday = b.index.day_of_week == 4
    after = np.concatenate([[False], friday[:-1]])  # Sunday's bar: the first after the closure
    assert (b.index[after].day_of_week == 6).all()
    # a Friday signal is repeated on Sunday's bar unless that bar has its own; nothing else changes
    carried = after & (plain == 0) & (np.concatenate([[0], plain[:-1]]) != 0)
    assert carried.sum() >= 3, "the sample has no Friday breakout to carry"
    assert np.array_equal(side[carried], np.concatenate([[0], plain[:-1]])[carried])
    assert np.array_equal(side[~carried], plain[~carried])
    # and it reads earlier bars only
    for cut in (120, 233, 301):
        part = s.prepare(b.iloc[:cut], None, "EURUSD")["side"].to_numpy()
        assert np.array_equal(side[:cut], part), cut
    # a market that never closes (BTCUSD) carries nothing
    every_day = bars(n=300, freq="1D")
    assert np.array_equal(
        st.carry_over_a_closure(every_day.index, st.Donchian(s.p).signals(None, every_day)),
        st.Donchian(s.p).signals(None, every_day),
    )
    assert st.carry_over_a_closure(b.index[:1], np.array([1])).tolist() == [1]


def test_the_trend_rule_buys_the_first_close_above_the_channel():
    from tools.research import strategies as st

    idx = pd.date_range("2024-03-04", periods=40, freq="1D", tz="UTC")  # no gaps: as BTCUSD
    c = np.concatenate([np.full(25, 100.0), [103.0, 104.0, 105.0], np.full(12, 105.0)])
    b = pd.DataFrame({"open": c, "high": c + 1.0, "low": c - 1.0, "close": c}, index=idx)
    side = st.make(st.Params("trend_d1", tf="D1", n=20)).prepare(b, None, "BTCUSD")["side"].to_numpy()
    # 103 closes above the 20 bars' high of 101; the closes after it do not repeat the signal
    assert side[25] == 1 and side.sum() == 1
    down = 200.0 - c  # the mirror image: the first close below the 20 bars' low of 99 is sold
    b = pd.DataFrame({"open": down, "high": down + 1.0, "low": down - 1.0, "close": down}, index=idx)
    side = st.make(st.Params("trend_d1", tf="D1", n=20)).prepare(b, None, "BTCUSD")["side"].to_numpy()
    assert side[25] == -1 and side.sum() == -1


def test_the_trend_setting_is_chosen_for_the_five_symbols_together(monkeypatch):
    """PRD 16 B47: one symbol has too few trades in 12 months, so each window takes the setting with the most R
    over the 12 months before, all symbols pooled, and trades it on every symbol."""
    from tools.research import lab

    grid = lab.GRIDS["trend_d1"]
    good, bad = grid[0].key(), grid[1].key()
    months = pd.date_range("2023-02-01", "2025-09-01", freq="MS", tz="UTC")

    def frame(symbol: str, key: str, r: float) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "open_time": months,
                "close_time": months + pd.Timedelta(days=10),
                "key": key,
                "symbol": symbol,
                "r_net": r,
                "net": r * 5000.0,
                "risk_money": 5000.0,
                "swap": -50.0,
                "spread_at_entry": 10.0,
                "point": 0.01,
                "stop_dist": 5.0,
            }
        )

    # a symbol alone has 12 trades a year for a setting; the good setting wins only when the symbols are pooled
    data = {
        "XAUUSD": pd.concat([frame("XAUUSD", good, 1.0), frame("XAUUSD", bad, 1.5)]),
        "EURUSD": pd.concat([frame("EURUSD", good, 0.5), frame("EURUSD", bad, -1.5)]),
    }
    monkeypatch.setattr(lab, "load", lambda period, family, s: data.get(s, pd.DataFrame()))
    res = lab.trend_results()
    assert set(res["chosen"].values()) == {lab.trend_label(grid[0])} and len(res["chosen"]) == 7
    assert res["pooled"]["trades"] == res["per_symbol"]["XAUUSD"]["trades"] + res["per_symbol"]["EURUSD"]["trades"]
    assert res["per_symbol"]["BTCUSD"]["trades"] == 0 and res["pooled"]["avg_r"] == pytest.approx(0.75)
    assert res["swap_r"] == pytest.approx(-0.01 * res["pooled"]["trades"]) and res["hold_days"] == pytest.approx(10.0)
    assert list(res["whole"]) == [lab.trend_label(p) for p in grid]
    assert res["whole"][lab.trend_label(grid[1])]["sum_r"] == 0
    monkeypatch.setattr(lab, "load", lambda period, family, s: pd.DataFrame())
    assert lab.trend_results() == {}


def test_a_daily_bar_is_priced_with_the_spread_of_its_last_minute():
    """Not with the widest of its day, which is the rollover's: on forex that is above the EA's spread cap, and
    every entry at a daily close was refused (PRD 16 B47)."""
    from tools.research import lab

    idx = pd.date_range("2024-03-04 00:00", periods=3 * 1440, freq="1min", tz="UTC")
    spread = pd.Series(8.0, index=idx)
    spread[idx.hour == 21] = 60.0  # the rollover hour
    spread[idx[1439]] = 9.0  # the last minute of the first day
    m1 = pd.DataFrame({"spread": spread}).drop(idx[2 * 1440 - 1])  # the second day's last minute is missing
    days = pd.DatetimeIndex(sorted(set(idx.floor("D"))))
    assert lab.closing_spread(m1, days).tolist() == [9.0, 8.0, 8.0]


def test_the_fixed_dollar_scalper_is_the_one_the_owner_specified():
    """PRD 16 B49: at 0.01 lots a stop of 1 or 2 USD and a target of 1 or 2 USD, four entry rules, M1 and M5, in
    the London-New York overlap, up to 20 trades a day, on gold, BTCUSD and EURUSD."""
    from tools.research import lab
    from tools.research import strategies as st

    assert lab.DOLLAR_FAMILIES == ["usd_pullback", "usd_burst", "usd_macd2", "usd_ema_stoch"]
    for family in lab.DOLLAR_FAMILIES:
        grid = lab.GRIDS[family]
        assert lab.symbols_of(family) == ["XAUUSD", "BTCUSD", "EURUSD"]
        assert [(p.tf, p.stop_usd, p.target_usd) for p in grid] == [
            (tf, stop, target) for tf in ("M1", "M5") for stop, target in ((1, 1), (2, 2), (1, 2), (2, 1))
        ]
        assert len({p.key() for p in grid}) == 8 and {p.per_day for p in grid} == {20}
        assert {p.rule for p in grid} == {family[4:]} and grid[0].label() == "M1, stop 1 USD, target 1 USD"
    # the price move that is 1 USD at 0.01 lots, from each symbol's own contract
    from research.data_io import load_spec  # noqa: PLC0415  (importing the lab put the reference on the path)

    for symbol, unit in st.USD_PRICE.items():
        spec = load_spec(symbol)
        assert unit / spec.tick_size * spec.tick_value * 0.01 == pytest.approx(1.0), symbol
    assert st.DOLLAR_HOLD_MIN == {"M1": 30, "M5": 60}


@pytest.mark.parametrize("rule", ["pullback", "burst", "macd2", "ema_stoch"])
def test_the_dollar_scalper_enters_only_in_the_overlap_and_reads_no_later_bar(rule):
    from tools.research import strategies as st

    b = bars(n=6000, freq="1min", seed=21)  # four days of minutes from Monday 2024-03-04
    p = st.DollarParams(f"usd_{rule}", rule, tf="M1")
    full = st.dollar_sides(b, p, 60)
    close = (b.index + pd.Timedelta(minutes=1)).tz_convert("Europe/London")
    minute = close.hour * 60 + close.minute
    inside = (minute > 13 * 60) & (minute <= 15 * 60 + 45) & (close.day_of_week < 5)
    assert (full[~inside] == 0).all() and set(np.unique(full)) <= {-1, 0, 1}
    for cut in (2500, 4100, 5555):
        assert np.array_equal(full[:cut], st.dollar_sides(b.iloc[:cut], p, 60)), (rule, cut)
    s = st.DollarScalp(p, "XAUUSD")
    assert np.array_equal(s.wanted_mask(b.index, None, "XAUUSD"), inside)
    assert np.array_equal(s.prepare(b, None, "XAUUSD")["side"].to_numpy(), full)


def test_a_dollar_trade_loses_its_stop_and_makes_its_target_from_the_entry_price():
    from types import SimpleNamespace

    from tools.research import strategies as st

    idx = pd.DatetimeIndex([pd.Timestamp("2024-03-04 14:00", tz="UTC"), pd.Timestamp("2024-03-04 15:50", tz="UTC")])
    spec = SimpleNamespace(round_price=lambda x: round(x, 3))
    tick = SimpleNamespace(ask=2000.24, bid=2000.00)
    gold = st.DollarScalp(st.DollarParams("usd_pullback", "pullback", tf="M1", stop_usd=1.0, target_usd=2.0), "XAUUSD")
    buy = gold.evaluate_at({"side": np.array([1, 1]), "index": idx}, 0, "XAUUSD", spec, tick, None).signal
    assert (buy.entry, buy.sl, buy.tp) == (2000.24, 1999.24, 2002.24)  # from the ask: 1 USD down, 2 USD up
    assert buy.expires_at == pd.Timestamp("2024-03-04 14:31", tz="UTC").to_pydatetime()  # 30 minutes after the close
    sell = gold.evaluate_at({"side": np.array([-1, -1]), "index": idx}, 0, "XAUUSD", spec, tick, None).signal
    assert (sell.entry, sell.sl, sell.tp) == (2000.0, 2001.0, 1998.0)  # from the bid
    late = gold.evaluate_at({"side": np.array([1, 1]), "index": idx}, 1, "XAUUSD", spec, tick, None).signal
    assert late.expires_at == pd.Timestamp("2024-03-04 16:00", tz="UTC").to_pydatetime()  # out by 16:00 London
    assert gold.evaluate_at({"side": np.array([0, 0]), "index": idx}, 0, "XAUUSD", spec, tick, None).signal is None
    # the same dollars are 100 times the price on BTCUSD and a thousandth on EURUSD
    btc = st.DollarScalp(st.DollarParams("usd_macd2", "macd2", tf="M5", stop_usd=2.0, target_usd=1.0), "BTCUSD")
    b = btc.evaluate_at(
        {"side": np.array([1, 1]), "index": idx}, 0, "BTCUSD", spec, SimpleNamespace(ask=60010.0, bid=60000.0), None
    )
    assert (b.signal.sl, b.signal.tp) == (59810.0, 60110.0)
    assert b.signal.expires_at == pd.Timestamp("2024-03-04 15:05", tz="UTC").to_pydatetime()  # an M5 bar, 60 minutes
    eur = st.DollarScalp(st.DollarParams("usd_burst", "burst", tf="M1"), "EURUSD")
    e = eur.evaluate_at(
        {"side": np.array([-1, -1]), "index": idx},
        0,
        "EURUSD",
        SimpleNamespace(round_price=lambda x: round(x, 5)),
        SimpleNamespace(ask=1.08010, bid=1.08000),
        None,
    )
    assert (e.signal.sl, e.signal.tp) == (1.08100, 1.07900)  # 10 pips each way
    # a spread wider than the stop leaves no room for one
    wide = SimpleNamespace(ask=2001.5, bid=2000.0)
    assert gold.evaluate_at({"side": np.array([1, 1]), "index": idx}, 0, "XAUUSD", spec, wide, None).signal is None


def test_the_dollar_results_are_counted_at_the_smallest_lot():
    """A trade's R times what its stop cost at 0.01 lots (the entry's slippage is part of that cost)."""
    from tools.research import lab

    when = pd.to_datetime(["2024-03-04 13:10", "2024-03-04 14:00", "2024-03-05 13:30", "2024-04-04 13:30"], utc=True)
    t = pd.DataFrame({"open_time": when, "r_net": [1.0, -1.0, -1.0, 0.5], "stop_dist": [1.03, 1.03, 2.06, 1.03]})
    d = lab.dollars(t, "XAUUSD")
    assert (d["trades"], d["days"]) == (4, 3) and d["per_day"] == pytest.approx(4 / 3)
    assert d["usd"] == pytest.approx(1.03 - 1.03 - 2.06 + 0.515) and d["usd_trade"] == pytest.approx(d["usd"] / 4)
    assert d["worst_day"] == pytest.approx(-2.06) and d["usd_month"] == pytest.approx(d["usd"] / (31 / 30.44))
    btc = lab.dollars(t.assign(stop_dist=[103.0, 103.0, 206.0, 103.0]), "BTCUSD")
    assert btc["usd"] == pytest.approx(d["usd"])  # 100 of BTCUSD's price is the same dollar
    assert lab.dollars(t.iloc[0:0], "XAUUSD")["trades"] == 0
