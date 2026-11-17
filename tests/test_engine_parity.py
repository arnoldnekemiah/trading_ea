"""PRD 9.1 on the Python side: the mirror of the MQL5 engines (tools/mirror, statement for statement the code of
Include/Neke/Engines) against the reference engines of the old bot, on the recorded Exness gold bars.

Pass: identical signal / no-signal on every bar, entry, SL and TP within one point, the same time exit, and the
same kind of reason on every bar. The EA's own DecisionDump is compared the same way (tools.parity.compare)."""

from __future__ import annotations

import copy

import pytest

from tools.parity import reference as ref
from tools.parity.compare import compare_decisions, mirror_decisions
from tools.parity.presets import PRESETS

pytestmark = pytest.mark.reference

DIGITS, POINT = 3, 0.001


def run(bars, reference_name, timeframe, params, from_utc, to_utc=None):
    expected = ref.reference_decisions(
        bars, reference_name, timeframe, params, "XAUUSD", DIGITS, POINT, from_utc, to_utc
    )
    actual = mirror_decisions(bars, reference_name, timeframe, params, "XAUUSD", DIGITS, POINT, from_utc, to_utc)
    return compare_decisions(expected, actual, POINT)


def assert_same(result):
    assert result.passed, result.summary() + f" {(result.signal_mismatches + result.price_mismatches)[:5]}"
    assert not result.reason_mismatches, f"reasons differ: {result.reason_mismatches[:5]}"


@pytest.mark.slow
@pytest.mark.parametrize("name", sorted(PRESETS))
def test_the_presets_decide_like_the_reference_on_the_whole_recorded_history(name, gold_bars):
    """2023-01 to 2026-10: every daylight-saving change of London in the range is inside."""
    reference_name, timeframe, params = PRESETS[name]
    bars = gold_bars(timeframe)
    result = run(bars, reference_name, timeframe, params, 0)
    assert result.bars > 80_000 and result.signals_expected > 30
    assert_same(result)


def variant(name: str, **changes):
    reference_name, timeframe, params = PRESETS[name]
    params = copy.deepcopy(params)
    for key, value in changes.items():
        if key.startswith("exit__"):
            params["exit"][key.removeprefix("exit__")] = value
        elif key.startswith("session__"):
            params["session"][key.removeprefix("session__")] = value
        else:
            params[key] = value
    return reference_name, timeframe, params


VARIANTS = {
    "london: range-mid stop, no trend filter": variant("range_breakout_london", sl="range_mid", trend_filter="none"),
    "london: H1 trend, previous-day target": variant(
        "range_breakout_london",
        htf_trend="h1",
        tp="prev_day",
        min_target_r=1.0,
        trend_filter="none",
        max_range_atr=None,
    ),
    "london: H4 trend, range-opposite stop": variant("range_breakout_london", htf_trend="h4", sl="range_opposite"),
    "london: volatility band": variant(
        "range_breakout_london",
        trend_filter="none",
        vol_band={"lookback_bars": 480, "min_percentile": 20, "max_percentile": 80},
    ),
    "london: read on UTC, short hold": variant(
        "range_breakout_london",
        tz=None,
        max_hold_minutes=120,
        range_end_utc="07:00",
        entry_end_utc="11:00",
        buffer_atr=0.1,
    ),
    "us: New York clock, EMA filter, buffer": variant(
        "range_breakout_us",
        tz="America/New_York",
        range_start_utc="09:30",
        range_end_utc="10:00",
        entry_end_utc="12:30",
        exit_utc="15:30",
        buffer_atr=0.1,
        trend_filter="ema",
        max_range_atr=6.0,
    ),
    "us: ATR stop, hold 90 minutes, no spread rule": variant(
        "range_breakout_us",
        sl="atr",
        sl_atr_mult=1.0,
        max_hold_minutes=90,
        max_spread_stop_frac=None,
        min_range_atr=None,
    ),
    "order block: rejection, EMA trend, structure target": variant(
        "order_block",
        confirm="rejection",
        trend_filter="ema",
        exit__tp="structure",
        exit__min_target_r=1.5,
        exit__min_stop_atr=0.0,
    ),
    "order block: no break of structure, wide session, stop cap": variant(
        "order_block",
        require_bos=False,
        max_zone_age_bars=96,
        session__start_utc="00:00",
        session__end_utc="23:00",
        exit__max_stop_atr=3.0,
        exit__exit_before_rollover=False,
        exit__max_hold_minutes=240,
        displacement_atr=1.2,
    ),
    "order block: London session over midnight, H1 trend, volatility band": variant(
        "order_block",
        session__tz="Europe/London",
        session__start_utc="22:00",
        session__end_utc="10:00",
        htf_trend="h1",
        swing_len=2,
        vol_band={"lookback_bars": 200, "min_percentile": 10, "max_percentile": 90},
    ),
}


@pytest.mark.parametrize("label", sorted(VARIANTS))
def test_other_settings_decide_like_the_reference_too(label, gold_bars):
    """Every option of an engine is switched on in at least one variant, over twelve months that hold both
    daylight-saving changes (2025-03 and 2025-10/11)."""
    reference_name, timeframe, params = VARIANTS[label]
    bars = gold_bars(timeframe)
    bars = bars[(bars.index >= "2024-11-01") & (bars.index < "2025-12-15")]
    result = run(bars, reference_name, timeframe, params, ref.utc(2024, 12, 15))
    assert result.bars > 20_000
    assert_same(result)
