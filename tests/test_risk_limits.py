"""PRD 16 B46: with EntryWithinLossLimits on, a trade whose stop-out would pass a loss limit is not opened; B50: the
drawdown limit is then used up when less than one trade's own risk is left of it. The mirror
(tools/mirror/risk.py) against hand-worked cases; the same numbers are in TestRisk.mqh."""

from __future__ import annotations

from dataclasses import replace

import pytest

from tools.mirror import risk as rk
from tools.mirror.engines import BUY

# a 100 USD account: 0.5% is below the smallest lot, which risks 5 USD = 5% here (XAUUSD, a 5 USD stop)
CFG = rk.RiskConfig(
    max_open_total=6,
    max_open_per_symbol=6,
    max_trades_per_symbol_per_day=6,
    news_enabled=False,
    min_lot_max_risk_pct=10.0,
    max_daily_loss_pct=20.0,
    max_drawdown_pct=60.0,
    entry_within_loss_limits=True,
)


def check(state: rk.AccountState, cfg: rk.RiskConfig = CFG) -> tuple[str, str, float, float]:
    spec = rk.Spec(max_spread_points=300.0)
    return rk.check_entry(
        "XAUUSD", BUY, 2000.0, 1995.0, 0, 0.0, spec, 1999.9, 2000.0, cfg, state, 1_763_400_000, None, 500.0
    )


def state(**kw) -> rk.AccountState:
    return rk.AccountState(equity=100.0, **kw)


def test_the_reference_has_no_such_check_and_it_is_off_by_default():
    assert rk.RiskConfig().entry_within_loss_limits is False
    off = replace(CFG, entry_within_loss_limits=False)
    assert check(state(day_pct=-15.01), off)[0] == rk.ALLOW
    assert rk.loss_limit_block(state(day_pct=-19.0), off, 5.0) == ""


def test_a_trade_must_fit_in_what_is_left_of_the_day():
    verdict, _, volume, risk_pct = check(state())
    assert (verdict, volume, risk_pct) == (rk.ALLOW, 0.01, pytest.approx(5.0))
    assert check(state(day_pct=-15.0))[0] == rk.ALLOW  # lands exactly on the limit: fits
    verdict, reason, volume, _ = check(state(day_pct=-15.01))
    assert verdict == rk.BLOCK and volume == 0.0  # blocked: the EA is not switched off for it
    assert "5.00% risk does not fit today's loss limit: 4.99% left of 20%" in reason
    assert check(state(day_pct=3.0))[0] == rk.ALLOW  # a day in profit has more room, as the limit itself reads it


def test_the_open_trades_count_at_their_stops_not_where_they_float():
    # 8% lost and a trade open that risks 8%: 4% is left
    verdict, reason, _, _ = check(state(day_pct=-8.0, open_total=1, open_risk_pct=8.0))
    assert verdict == rk.BLOCK and "4.00% left of 20%" in reason
    # the same day's figure, but 3% of it is that trade's floating loss: its stop takes 5% more, so 7% is left
    assert check(state(day_pct=-8.0, open_total=1, open_risk_pct=8.0, floating_pct=-3.0))[0] == rk.ALLOW
    # a floating profit buys no room: 8% closed loss, and at its stop that trade loses its 8%
    verdict, reason, _, _ = check(state(day_pct=-4.0, open_total=1, open_risk_pct=8.0, floating_pct=4.0))
    assert verdict == rk.BLOCK and "4.00% left of 20%" in reason


def test_the_drawdown_and_the_weekly_limit_are_asked_the_same_way():
    verdict, reason, _, _ = check(state(drawdown_pct=56.0))
    assert verdict == rk.BLOCK and "does not fit the drawdown limit: 4.00% left of 60%" in reason
    assert check(state(drawdown_pct=55.0))[0] == rk.ALLOW
    assert check(state(week_pct=-21.0))[0] == rk.ALLOW  # no weekly limit set
    weekly = replace(CFG, max_weekly_loss_pct=25.0)
    verdict, reason, _, _ = check(state(week_pct=-21.0), weekly)
    assert verdict == rk.BLOCK and "this week's loss limit: 4.00% left of 25%" in reason
    # a limit already reached still switches the EA off (EA-FR-20): that check comes first
    assert check(state(week_pct=-25.0), weekly)[0] == rk.FORCE_OFF
    assert check(state(day_pct=-20.0))[0] == rk.FORCE_OFF


def test_the_first_of_december_would_have_ended_inside_the_limit():
    """The owner's real account, 2026-12-01: limit 40% a day, the day at about -36%, and a BTCUSD trade risking 17%
    was opened; the day ended near -53%. With the check that trade is refused."""
    cfg = replace(CFG, max_daily_loss_pct=40.0, min_lot_max_risk_pct=20.0)
    assert "4.10% left of 40%" in rk.loss_limit_block(rk.AccountState(equity=19.22, day_pct=-35.9), cfg, 17.0)
    assert rk.loss_limit_block(rk.AccountState(equity=19.22, day_pct=-35.9), cfg, 4.1) == ""


def test_the_floating_result_is_counted_as_the_limits_count_it():
    assert rk.floating_pct([(-3.0, 100.0), (5.0, 0.0)], 200.0) == pytest.approx(-0.5)  # unknown base: the equity
    assert rk.floating_pct([], 200.0) == 0.0
    # it is the part of the day's figure that the open trades make
    closed = [(10, -8.0, 100.0)]
    with_open = rk.bot_result(closed, [(-3.0, 100.0)], 100.0, 0, 0)[2]
    without = rk.bot_result(closed, [], 100.0, 0, 0)[2]
    assert with_open - rk.floating_pct([(-3.0, 100.0)], 100.0) == pytest.approx(without, abs=0.3)


def test_the_input_is_off_unless_the_low_balance_preset_switches_it_on():
    """Default off (the reference has no such check); the low-balance preset ships with it on and with the owner's
    limits of 2026-12-01 and 2026-12-02: 10% a trade at the smallest lot, 20% a day."""
    from tools import presets as ps

    assert ps.default_inputs()["InpEntryWithinLossLimits"] == "false"
    assert ps.shipped_inputs("exness-standard")["InpEntryWithinLossLimits"] == "false"
    for low in (ps.shipped_inputs("exness-low-balance"), ps.personal_inputs("exness-low-balance")):
        assert low["InpEntryWithinLossLimits"] == "true"
        assert (float(low["InpMinLotMaxRiskPct"]), float(low["InpMaxDailyLossPct"])) == (10.0, 20.0)
        assert float(low["InpMaxDrawdownPct"]) == 60.0 and float(low["InpMaxOpenRiskPct"]) == 0.0


def test_the_drawdown_limit_is_used_up_when_no_trade_of_the_eas_own_risk_fits():
    """PRD 16 B50. One trade's own risk is 0.5% here; the limit is 60%."""
    assert rk.account_breach(state(drawdown_pct=59.61), CFG) == "drawdown 59.61% of 60%: no trade fits"
    assert check(state(drawdown_pct=59.61))[0] == rk.FORCE_OFF  # a signal then switches the EA off, as at the limit
    assert rk.account_breach(state(drawdown_pct=59.5), CFG) == ""  # exactly one trade's risk left: one more fits
    assert rk.account_breach(state(drawdown_pct=59.51), CFG) == "drawdown 59.51% of 60%: no trade fits"
    # while a real EA trade is open nothing is decided: it can bring the drawdown back
    assert rk.account_breach(state(drawdown_pct=59.51, open_real=1), CFG) == ""
    # with the input off the limit is the reference's: reached or not
    assert rk.account_breach(state(drawdown_pct=59.51), replace(CFG, entry_within_loss_limits=False)) == ""
    assert rk.account_breach(state(drawdown_pct=60.0), CFG) == "drawdown 60.00% >= limit 60%"


def test_one_trades_own_risk_follows_the_drawdown_steps():
    """EA-FR-26: from a drawdown of 50% a trade risks half, 0.25%."""
    stepped = replace(CFG, dd_steps=[(50.0, 0.5)])
    assert rk.account_breach(state(drawdown_pct=59.7), stepped) == ""
    assert rk.account_breach(state(drawdown_pct=59.8), stepped) == "drawdown 59.80% of 60%: no trade fits"


def test_only_the_drawdown_is_used_up_this_way():
    """A day and a week start again by themselves: their signals are refused and the EA stays on."""
    assert rk.account_breach(state(drawdown_pct=59.9), replace(CFG, max_drawdown_pct=0.0)) == ""
    assert rk.account_breach(state(day_pct=-19.9), CFG) == ""
    verdict, reason, _, _ = check(state(day_pct=-19.9))
    assert verdict == rk.BLOCK and "does not fit today's loss limit" in reason
