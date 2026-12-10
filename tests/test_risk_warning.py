"""PRD 16 B54 (2): the risk set for a trade and the risk its size carries, two outputs of the risk check for the
panel only. The mirror (tools/mirror/risk.py check_entry_full) against hand-worked cases; the same numbers are in
TestRisk.mqh. No verdict, volume or reason changes: the reference's recorded cases still pass through check_entry
(tests/test_risk_cases.py)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from tools.mirror import risk as rk
from tools.mirror.engines import BUY

NOW = 1_763_400_000
GOLD = rk.Spec(name="XAUUSDm", base="XAUUSD", max_spread_points=300.0)
CFG = rk.RiskConfig(max_open_total=6, max_open_per_symbol=6, max_trades_per_symbol_per_day=6, news_enabled=False)


def gold(cfg: rk.RiskConfig, state: rk.AccountState) -> rk.RiskDecision:
    """XAUUSD buy 2000, stop 1995: 500 USD a lot, the smallest lot (0.01) 5 USD."""
    return rk.check_entry_full(
        "XAUUSD", BUY, 2000.0, 1995.0, 0, 0.0, GOLD, 1999.9, 2000.0, cfg, state, NOW, None, 500.0
    )


def test_an_ordinary_size_carries_what_was_set_or_less():
    d = gold(CFG, rk.AccountState(equity=10_000.0))
    assert (d.verdict, d.volume) == (rk.ALLOW, 0.10)
    assert d.set_pct == pytest.approx(0.5) and d.size_pct == pytest.approx(0.5)
    d = gold(CFG, rk.AccountState(equity=9_990.0))  # 49.95 USD is 0.0999 lots: rounded down
    assert d.volume == 0.09
    assert d.size_pct == pytest.approx(45.0 / 9_990.0 * 100.0)


def test_the_smallest_lot_is_shown_whether_it_is_refused_or_taken():
    d = gold(CFG, rk.AccountState(equity=100.0))
    assert d.verdict == rk.BLOCK and "below the minimum" in d.reason
    assert d.set_pct == pytest.approx(0.5) and d.size_pct == pytest.approx(5.0)
    d = gold(replace(CFG, min_lot_max_risk_pct=10.0), rk.AccountState(equity=100.0))
    assert (d.verdict, d.volume) == (rk.ALLOW, 0.01)
    assert d.size_pct == pytest.approx(5.0)  # ten times the 0.5% set


def test_a_refusal_after_the_size_keeps_both_and_one_before_it_has_neither():
    cfg = replace(CFG, max_open_risk_pct=2.0)
    d = gold(cfg, rk.AccountState(equity=10_000.0, open_risk_pct=1.8))
    assert d.verdict == rk.BLOCK and "open risk" in d.reason
    assert (d.set_pct, d.size_pct) == (pytest.approx(0.5), pytest.approx(0.5))
    d = gold(cfg, rk.AccountState(equity=10_000.0, open_risk_pct=1.8, open_total=6))
    assert (d.set_pct, d.size_pct) == (0.0, 0.0)


def test_check_entry_still_answers_as_the_reference_reads_it():
    full = gold(CFG, rk.AccountState(equity=100.0))
    assert rk.check_entry(
        "XAUUSD", BUY, 2000.0, 1995.0, 0, 0.0, GOLD, 1999.9, 2000.0, CFG, rk.AccountState(equity=100.0), NOW, None,
        500.0,
    ) == (full.verdict, full.reason, full.volume, full.risk_pct)  # fmt: skip
