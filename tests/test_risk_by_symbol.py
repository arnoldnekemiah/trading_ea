"""PRD 16 B51: a symbol's own risk % (`RiskPerTradeBySymbol`). The mirror (tools/mirror/risk.py) against hand-worked
cases; the same numbers are in TestRisk.mqh. The reference has one risk % for every symbol, so there are no
reference cases: with the list empty every recorded case is unchanged (tests/test_risk_cases.py)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from tools.mirror import risk as rk
from tools.mirror.engines import BUY

NOW = 1_763_400_000
CFG = rk.RiskConfig(max_open_total=6, max_open_per_symbol=6, max_trades_per_symbol_per_day=6, news_enabled=False)
EURUSD = rk.Spec(
    name="EURUSDm", base="EURUSD", digits=5, point=0.00001, tick_size=0.00001, tick_value=1.0, max_spread_points=15.0
)
GOLD = rk.Spec(max_spread_points=300.0)


def listed(text: str, cfg: rk.RiskConfig = CFG, **changes) -> rk.RiskConfig:
    out = replace(cfg, **changes)
    assert rk.parse_risk_by_symbol(text, out) == ""
    return out


def eurusd(
    cfg: rk.RiskConfig, state: rk.AccountState, sl: float = 1.09900, loss_per_lot: float = 100.0
) -> tuple[str, str, float, float]:
    """EURUSD buy 1.10000, stop 1.09900: 10 pips, 100 USD a lot."""
    return rk.check_entry(
        "EURUSD", BUY, 1.10000, sl, 0, 0.0, EURUSD, 1.09992, 1.10000, cfg, state, NOW, None, loss_per_lot
    )


def gold(cfg: rk.RiskConfig, state: rk.AccountState) -> tuple[str, str, float, float]:
    """XAUUSD buy 2000, stop 1995: 500 USD a lot."""
    return rk.check_entry("XAUUSD", BUY, 2000.0, 1995.0, 0, 0.0, GOLD, 1999.9, 2000.0, cfg, state, NOW, None, 500.0)


def state(equity: float = 10_000.0, **kw) -> rk.AccountState:
    return rk.AccountState(equity=equity, **kw)


def test_the_reference_has_one_risk_for_every_symbol_and_that_is_the_default():
    assert rk.RiskConfig().risk_by_symbol == []
    verdict, _, volume, risk_pct = eurusd(CFG, state())
    assert (verdict, volume, risk_pct) == (rk.ALLOW, 0.50, pytest.approx(0.5))


def test_a_named_symbol_is_sized_by_its_own_number_and_the_others_are_not():
    cfg = listed("EURUSD=2")
    verdict, _, volume, risk_pct = eurusd(cfg, state())
    assert (verdict, volume, risk_pct) == (rk.ALLOW, 2.00, pytest.approx(2.0))  # 200 USD over 100 USD a lot
    _, _, volume, risk_pct = gold(cfg, state())
    assert (volume, risk_pct) == (0.10, pytest.approx(0.5))
    assert rk.base_risk_pct(cfg, "EURUSD") == 2.0 and rk.base_risk_pct(cfg, "GBPUSD") == 0.5
    smaller = listed("XAUUSD=0.25")
    _, _, volume, risk_pct = gold(smaller, state())
    assert (volume, risk_pct) == (0.05, pytest.approx(0.25))
    again = listed("EURUSD=2", smaller)  # the list is replaced, not added to
    assert rk.base_risk_pct(again, "XAUUSD") == 0.5


def test_everything_after_the_number_still_reads_it():
    cfg = listed("EURUSD=2")
    # the drawdown steps (EA-FR-26): from 5% the risk is halved
    _, _, volume, risk_pct = eurusd(replace(cfg, dd_steps=[(5.0, 0.5)]), state(drawdown_pct=6.0))
    assert (volume, risk_pct) == (1.00, pytest.approx(1.0))
    # the open-risk cap: 0.5% open + 2% is over 2%, gold's 0.5% is not
    capped = replace(cfg, max_open_risk_pct=2.0)
    verdict, reason, _, _ = eurusd(capped, state(open_total=1, open_risk_pct=0.5))
    assert verdict == rk.BLOCK and "open risk would be 2.50% of equity > max" in reason
    assert gold(capped, state(open_total=1, open_risk_pct=0.5))[0] == rk.ALLOW
    # B46: 20% a day, 60% drawdown
    within = replace(cfg, entry_within_loss_limits=True, max_daily_loss_pct=20.0, max_drawdown_pct=60.0)
    assert eurusd(within, state(day_pct=-18.0))[0] == rk.ALLOW  # lands exactly on the limit: fits
    verdict, reason, _, _ = eurusd(within, state(day_pct=-18.5))
    assert verdict == rk.BLOCK and "2.00% risk does not fit today's loss limit: 1.50% left of 20%" in reason
    assert gold(within, state(day_pct=-18.5))[0] == rk.ALLOW


SMALL = replace(
    CFG, entry_within_loss_limits=True, max_daily_loss_pct=20.0, max_drawdown_pct=60.0, min_lot_max_risk_pct=10.0
)


def test_what_it_gives_on_a_small_account_and_as_the_balance_grows():
    cfg = listed("EURUSD=2", SMALL)
    _, _, volume, risk_pct = eurusd(cfg, state(100.0))
    assert (volume, risk_pct) == (0.02, pytest.approx(2.0))
    verdict, _, volume, _ = eurusd(listed("EURUSD=20", SMALL), state(100.0))
    assert (verdict, volume) == (rk.ALLOW, 0.20)  # fits a fresh day of 20% exactly
    # a 30-pip stop: 2% buys less than the smallest lot, which is traded and risks 3%
    _, reason, volume, risk_pct = eurusd(cfg, state(100.0), sl=1.09700, loss_per_lot=300.0)
    assert (volume, risk_pct) == (0.01, pytest.approx(3.0))
    assert "minimum lot: 3.0% of equity at risk (cap 10%)" in reason
    # a 14-pip stop, EURUSD's median: never rounded up, and the lot grows with the balance
    lots = [eurusd(cfg, state(equity), sl=1.09860, loss_per_lot=140.0)[2] for equity in (100.0, 1000.0, 7000.0)]
    assert lots == [0.01, 0.14, 1.00]


def test_the_drawdown_limit_is_used_up_only_when_a_trade_of_no_traded_symbol_fits():
    """B50 with a list: "one trade's own risk" is the smallest risk % of the symbols that are traded."""
    cfg = listed("EURUSD=2", SMALL)
    assert rk.smallest_risk_pct(cfg) == 0.5  # not told which symbols are traded: the general number, as before B51
    rk.risk_traded_symbols(cfg, ["XAUUSD", "EURUSD"])
    assert rk.smallest_risk_pct(cfg) == 0.5  # gold at the general 0.5% beside EURUSD=2
    assert rk.account_breach(state(100.0, drawdown_pct=59.0), cfg) == ""  # a gold trade of 0.5% still fits
    verdict, reason, _, _ = eurusd(cfg, state(100.0, drawdown_pct=59.0))
    assert verdict == rk.BLOCK  # the EURUSD signal of 2% is refused; that is not a switch to Off
    assert "2.00% risk does not fit the drawdown limit: 1.00% left of 60%" in reason
    assert rk.account_breach(state(100.0, drawdown_pct=59.61), cfg) == "drawdown 59.61% of 60%: no trade fits"
    # EURUSD the only traded symbol: from less than 2% left no trade fits, and the EA says so and goes Off
    rk.risk_traded_symbols(cfg, ["EURUSD"])
    assert rk.smallest_risk_pct(cfg) == 2.0
    assert rk.account_breach(state(100.0, drawdown_pct=59.0), cfg) == "drawdown 59.00% of 60%: no trade fits"
    assert eurusd(cfg, state(100.0, drawdown_pct=59.0))[0] == rk.FORCE_OFF
    assert rk.account_breach(state(100.0, drawdown_pct=58.0), cfg) == ""  # exactly 2% left: one more fits
    assert eurusd(cfg, state(100.0, drawdown_pct=58.0))[0] == rk.ALLOW
    # a new list is not yet told which symbols are traded
    assert rk.parse_risk_by_symbol("BTCUSD=0.25", cfg) == "" and rk.smallest_risk_pct(cfg) == 0.5
    rk.risk_traded_symbols(cfg, ["XAUUSD", "BTCUSD"])
    assert rk.smallest_risk_pct(cfg) == 0.25
    assert rk.account_breach(state(100.0, drawdown_pct=59.7), cfg) == ""
    assert rk.account_breach(state(100.0, drawdown_pct=59.8), cfg) == "drawdown 59.80% of 60%: no trade fits"
    rk.risk_traded_symbols(cfg, [])  # no engine switched on
    assert rk.smallest_risk_pct(cfg) == 0.5


def test_the_text_is_read_strictly():
    cfg = replace(CFG)
    assert rk.parse_risk_by_symbol("EURUSD=2, xauusd=0.25", cfg) == ""
    assert cfg.risk_by_symbol == [("EURUSD", 2.0), ("XAUUSD", 0.25)]
    assert rk.parse_risk_by_symbol("", cfg) == "" and cfg.risk_by_symbol == []
    assert rk.parse_risk_by_symbol(" , ", cfg) == ""
    for bad in ("EURUSD", "=2", "EURUSD=2%", "EURUSD=1e2", "EURUSD=-1", "EURUSD=2=3", "EURUSD=2;XAUUSD=1"):
        assert "is not NAME=number" in rk.parse_risk_by_symbol(bad, cfg), bad
    for bad in ("EURUSD=0", "EURUSD=0,5", "EURUSD=101"):  # a decimal comma is two items; the first is refused
        assert "must be above 0 and at most 100" in rk.parse_risk_by_symbol(bad, cfg), bad
    assert "EURUSD is named twice" in rk.parse_risk_by_symbol("EURUSD=2,eurusd=3", cfg)
    assert "more than 8 symbols" in rk.parse_risk_by_symbol("A=1,B=1,C=1,D=1,E=1,F=1,G=1,H=1,I=1", cfg)
    assert cfg.risk_by_symbol == []  # a refused text leaves no list behind


def test_a_listed_number_must_fit_the_limits_it_will_be_held_to():
    base = rk.RiskConfig()  # 2% a day, 10% drawdown, no weekly limit, no open-risk cap
    assert rk.risk_by_symbol_problem(listed("EURUSD=2", base)) == ""
    assert "EURUSD=2.5 is above MaxDailyLossPct (2)" in rk.risk_by_symbol_problem(listed("EURUSD=2.5", base))
    day20 = replace(base, max_daily_loss_pct=20.0)
    assert "EURUSD=15 is above MaxDrawdownPct (10)" in rk.risk_by_symbol_problem(listed("EURUSD=15", day20))
    loose = replace(day20, max_drawdown_pct=60.0)
    assert rk.risk_by_symbol_problem(listed("EURUSD=20", loose)) == ""  # exactly the day's limit: fits
    weekly = listed("EURUSD=6", loose, max_weekly_loss_pct=5.0)
    assert "EURUSD=6 is above MaxWeeklyLossPct (5)" in rk.risk_by_symbol_problem(weekly)
    capped = listed("XAUUSD=0.25,EURUSD=5", loose, max_open_risk_pct=2.0)
    assert "EURUSD=5 is above MaxOpenRiskPct (2): no such trade could be opened" in rk.risk_by_symbol_problem(capped)


def test_a_listed_name_must_be_a_symbol_that_is_traded():
    traded = ["XAUUSD", "EURUSD"]
    assert rk.risk_symbol_unknown(listed("EURUSD=2,XAUSD=0.1"), traded) == "XAUSD"
    assert rk.risk_symbol_unknown(listed("EURUSD=2,XAUUSD=0.1"), traded) == ""
    assert rk.risk_symbol_unknown(listed("EURUSD=2,XAUUSD=0.1"), []) == "EURUSD"
    assert rk.risk_symbol_unknown(listed(""), []) == ""
