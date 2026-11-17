"""PRD 7.2 indicator definitions: the mirror of Indicators.mqh against the reference's values on 1,400 recorded
M15 gold bars (tests/fixtures/indicator_cases.json). Pass: within 1e-6 relative after warm-up, and unavailable
on exactly the same bars. Indicators.mqh itself runs the same bars in Test_Indicators.mq5."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.mirror import indicators as ind

CASE = json.loads((Path(__file__).parent / "fixtures" / "indicator_cases.json").read_text())


@pytest.fixture(scope="module")
def bars() -> ind.BarCtx:
    return ind.BarCtx(
        tf_s=CASE["tf_seconds"],
        t=CASE["time"],
        o=CASE["open"],
        h=CASE["high"],
        l=CASE["low"],
        c=CASE["close"],
        spread=CASE["spread"],
    )


def same(got: list[float], want: list, rel: float = 1e-6) -> None:
    assert len(got) == len(want)
    for i, (g, w) in enumerate(zip(got, want, strict=True)):
        if w is None:
            assert ind.is_na(g), f"bar {i}: {g} should be unavailable"
        else:
            assert not ind.is_na(g) and abs(g - w) <= rel * max(1.0, abs(w)), f"bar {i}: {g} != {w}"


def test_wilder_atr(bars):
    got = ind.atr(bars, 14)
    assert ind.is_na(got[12]) and not ind.is_na(got[13])  # valid after 14 bars
    same(got, CASE["atr14"])


def test_ema(bars):
    same(ind.ema_of(bars.c, 20), CASE["ema20"])
    same(ind.ema_of(bars.c, 200), CASE["ema200"])


def test_atr_percentile_rank(bars):
    same(ind.atr_percentile(ind.atr(bars, 14), 100), CASE["atr_pct100"])


def test_confirmed_swings_are_known_only_k_bars_later(bars):
    sh, sl = ind.confirmed_swings(bars, 3)
    same(sh, CASE["swing_high3"], rel=0.0)
    same(sl, CASE["swing_low3"], rel=0.0)


def test_higher_timeframe_trend(bars):
    for rule, key in ((ind.HTF_H1, "htf_h1"), (ind.HTF_H4, "htf_h4")):
        got = ind.htf_trend(bars, rule)
        assert got == [float(v) for v in CASE[key]]
        assert {-1.0, 0.0, 1.0} >= set(got) and 1.0 in got and -1.0 in got and got[0] == 0.0


def test_no_value_looks_ahead(bars):
    """EA-NFR-3: a value at bar t is the same whether or not later bars exist."""
    cut = 900
    short = ind.BarCtx(
        tf_s=bars.tf_s,
        t=bars.t[:cut],
        o=bars.o[:cut],
        h=bars.h[:cut],
        l=bars.l[:cut],
        c=bars.c[:cut],
        spread=bars.spread[:cut],
    )
    full_sh, full_sl = ind.confirmed_swings(bars, 3)
    short_sh, short_sl = ind.confirmed_swings(short, 3)
    same(short_sh, [None if ind.is_na(v) else v for v in full_sh[:cut]], rel=0.0)
    same(short_sl, [None if ind.is_na(v) else v for v in full_sl[:cut]], rel=0.0)
    assert ind.htf_trend(short, ind.HTF_H1) == ind.htf_trend(bars, ind.HTF_H1)[:cut]
    same(ind.atr(short, 14), [None if ind.is_na(v) else v for v in ind.atr(bars, 14)[:cut]], rel=0.0)


def test_the_atr_as_of_a_moment_is_the_last_closed_bars(bars):
    a = ind.atr(bars, 14)
    last = bars.n - 1
    assert ind.atr_as_of(bars, a, bars.t[last] + bars.tf_s) == a[last]  # just closed
    assert ind.atr_as_of(bars, a, bars.t[last] + bars.tf_s - 1) == a[last - 1]
    assert ind.is_na(ind.atr_as_of(bars, a, bars.t[0]))  # nothing had closed yet
    assert ind.vol_ratio(a) > 0 and ind.vol_ratio([ind.NA, ind.NA]) == 0.0
