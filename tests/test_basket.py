"""The basket replay (tools/tester/basket.py): closing the whole book at a collective profit or loss."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tools.tester import basket as b

M = 60 * 10**9  # a minute in ns


def book(trades: list[tuple[int, int, float]], updates: list[tuple[int, int, float]]) -> b.Book:
    """trades: (open minute, close minute, net); updates: (minute, trade, open result)."""
    t = pd.DataFrame(
        {
            "open_ns": [o * M for o, _, _ in trades],
            "close_ns": [c * M for _, c, _ in trades],
            "net": [n for *_, n in trades],
        }
    )
    return b.Book(
        t,
        np.array([m * M for m, _, _ in updates], dtype=np.int64),
        np.array([i for _, i, _ in updates]),
        np.array([v for *_, v in updates], dtype=float),
    )


NO_LIMIT = {"dd_limit_pct": None}


def test_without_a_rule_every_trade_keeps_its_result():
    bk = book([(0, 10, 5.0), (2, 20, -3.0)], [(1, 0, 2.0), (3, 1, -1.0), (5, 0, 4.0)])
    r = b.replay(bk, b.Rule(**NO_LIMIT), start=100.0)
    assert r.final == pytest.approx(102.0) and r.traded == 2 and r.cut == 0


def test_the_target_closes_every_trade_at_its_open_result():
    # gain reaches +10 (10% of 100) at minute 5: trade 0 at +8, trade 1 at +2; both cut there
    bk = book(
        [(0, 30, -20.0), (1, 30, 50.0), (40, 50, 7.0)],
        [(2, 0, 3.0), (3, 1, 1.0), (5, 0, 8.0), (5, 1, 2.0), (10, 0, -5.0), (45, 2, 1.0)],
    )
    r = b.replay(bk, b.Rule(target_pct=10, **NO_LIMIT), start=100.0)
    assert r.targets == 1 and r.cut == 2
    assert r.final == pytest.approx(100 + 8 + 2 + 7)  # the later trade runs as it did; the cut ones never close again


def test_the_stop_closes_every_trade():
    bk = book([(0, 30, 40.0), (1, 30, 40.0)], [(2, 0, -10.0), (3, 1, -11.0)])
    r = b.replay(bk, b.Rule(stop_pct=20, **NO_LIMIT), start=100.0)
    assert r.stops == 1 and r.final == pytest.approx(79.0)


def test_winners_only_leaves_the_losers_to_their_own_exit():
    bk = book([(0, 30, 6.0), (1, 30, -9.0)], [(2, 0, 15.0), (2, 1, -4.0)])
    r = b.replay(bk, b.Rule(target_pct=10, winners_only=True, **NO_LIMIT), start=100.0)
    assert r.cut == 1 and r.final == pytest.approx(100 + 15 - 9)


def test_the_drawdown_limit_stops_new_trades_but_not_open_ones():
    bk = book([(0, 10, -70.0), (5, 20, 30.0), (30, 40, 50.0)], [(4, 0, -65.0)])
    r = b.replay(bk, b.Rule(), start=100.0)  # 60% limit: reached at minute 4
    assert r.switched_off is not None and r.traded == 1
    assert r.final == pytest.approx(30.0)


def test_open_result_buys_at_the_bid_and_sells_at_the_ask():
    close, spread = np.array([1.1010]), np.array([10.0])  # EURUSD: 10 points = 0.0001
    assert b.open_result("buy", 1.1000, 0.01, "EURUSD", close, spread)[0] == pytest.approx(1.0)
    assert b.open_result("sell", 1.1020, 0.01, "EURUSD", close, spread)[0] == pytest.approx(0.9)
    jpy = b.open_result("buy", 150.0, 0.01, "USDJPY", np.array([150.5]), np.array([0.0]))[0]
    assert jpy == pytest.approx(0.5 * 1000 / 150.5)  # yen converted at the price


def test_trades_and_bars_line_up_whatever_unit_pandas_holds():
    """The tester's times come back in microseconds, the recorded bars in milliseconds: both are made ns."""
    index = pd.date_range("2025-03-04 14:00", periods=10, freq="min", tz="UTC").as_unit("ms")
    bars = {"EURUSD": b.bars_of(pd.DataFrame({"close": 1.1 + np.arange(10) * 0.0001, "spread": 0.0}, index=index))}
    trades = pd.DataFrame(
        {
            "open_time_utc": pd.to_datetime(["2025-03-04 14:02:00"], utc=True).as_unit("us"),
            "close_time_utc": pd.to_datetime(["2025-03-04 14:07:30"], utc=True).as_unit("us"),
            "side": ["buy"],
            "open_price": [1.1002],
            "volume": [0.01],
            "base": ["EURUSD"],
            "net": [0.5],
        }
    )
    bk = b.build_book(trades, bars)
    # bars 14:02 to 14:06 close while the trade is open (the 14:07 bar closes after it)
    assert len(bk.upd_time) == 5
    assert bk.upd_value[0] == pytest.approx(0.0) and bk.upd_value[-1] == pytest.approx(0.4)
    assert pd.Timestamp(int(bk.upd_time[0]), tz="UTC") == pd.Timestamp("2025-03-04 14:03", tz="UTC")


def test_the_rule_list_has_the_owners_own_numbers():
    labels = {r.label for r in b.RULES}
    assert "target +150% (close all), stop -60%" in labels
    assert "target +120% (close winners), stop -60%" in labels
    assert b.RULES[0].label.startswith("no basket rule")
