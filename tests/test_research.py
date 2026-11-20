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
