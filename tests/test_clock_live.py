"""PRD 16 B56: the live server offset from a fresh quote's own time (Clock.mqh NkRoundOffset, NkQuoteFresh; the
mirror tools/mirror/clock.py). No reference: hand-worked cases, the same numbers as TestClock.mqh. The terminal
functions themselves (TimeTradeServer, TimeCurrent, TimeGMT) are read in MetaTrader only: `ClockCheck`."""

from __future__ import annotations

import pytest

from tools.mirror import clock as ck

T = ck.date(2026, 12, 9) + 12 * 3600 + 10 * 60 + 13  # 12:10:13


@pytest.mark.parametrize(
    ("diff", "offset"),
    [(0, 0), (3, 0), (-899, 0), (901, 1800), (3600 + 7, 3600), (-5 * 3600 - 2, -5 * 3600), (19800, 19800)],
)
def test_round_offset(diff, offset):
    assert ck.round_offset(diff) == offset


def test_a_quote_is_fresh_only_when_it_moved_on_since_a_call_seconds_ago():
    assert ck.quote_fresh(T, T - 1, 1000)
    assert not ck.quote_fresh(T, T, 1000)
    assert not ck.quote_fresh(T, 0, 1000)
    assert not ck.quote_fresh(T, T - 613, 6000)
    assert not ck.quote_fresh(T, T - 1, -1)


def test_what_the_lab_terminal_read_on_2026_12_09():
    """ClockCheck: the last quote 12:10:13 at UTC 12:10:13, the terminal's server time 13:10:13. The quotes give
    UTC+0, as the Exness server is; the terminal's estimate gave the EA's UTC+1."""
    gmt, quote, terminal = T, T, T + 3600
    assert ck.round_offset(quote - gmt) == 0
    assert ck.round_offset(terminal - gmt) == 3600
