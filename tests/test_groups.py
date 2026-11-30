"""Group exits and the "no adding to a losing group" guard (PRD 16 B39 and B40, EA-FR-56): the mirror of the pure
arithmetic in Manage.mqh and of the entry check in Risk.mqh. There is no reference for these (the old bot held one
position a symbol), so the cases are worked by hand here and repeated with the same numbers in the MQL5 tests
(TestManage.mqh, TestRisk.mqh)."""

from __future__ import annotations

import pytest

from tools.mirror import manage as mg
from tools.mirror import risk as rk
from tools.mirror.engines import BUY, SELL
from tools.mirror.indicators import is_na

# gold: 0.001 a tick, 0.1 USD a tick a lot -> 100 USD for 1.000 of price on one lot
TICK_SIZE, TICK_VALUE = 0.001, 0.1
PER_PRICE = TICK_VALUE / TICK_SIZE


def buys_at(price: float) -> list[mg.GroupLeg]:
    """Two buys of 0.05 lots: one from 2000 with its first stop 5 away, one from 2004 with its stop 4 away and a
    swap of -1."""
    one = mg.GroupLeg(2000.0, 0.05, 25.0, (price - 2000.0) * PER_PRICE * 0.05)
    two = mg.GroupLeg(2004.0, 0.05, 20.0, (price - 2004.0) * PER_PRICE * 0.05 - 1.0, swap=-1.0)
    return [one, two]


def test_the_groups_result_is_what_it_made_over_what_it_risked():
    assert mg.group_r(buys_at(2006.0)) == pytest.approx(39.0 / 45.0)
    assert mg.group_r(buys_at(2002.0)) == pytest.approx(-1.0 / 45.0)
    assert mg.group_r([]) == 0.0 and mg.group_r([mg.GroupLeg(1.0, 0.1, 0.0, 5.0)]) == 0.0


def test_the_total_take_profit_and_stop_loss():
    assert mg.group_exit(2.0, 2.0, 0.6) == "group_tp" and mg.group_exit(1.99, 2.0, 0.6) == ""
    assert mg.group_exit(-0.6, 2.0, 0.6) == "group_sl" and mg.group_exit(-0.59, 2.0, 0.6) == ""
    assert mg.group_exit(5.0, 0.0, 0.6) == "" and mg.group_exit(-0.9, 2.0, 0.0) == ""  # 0 = off


def test_the_lock_starts_at_its_level_and_follows_the_result_up():
    assert is_na(mg.group_lock_r(0.99, 1.0, 0.25)) and is_na(mg.group_lock_r(3.0, 0.0, 0.25))
    assert mg.group_lock_r(1.0, 1.0, 0.25) == pytest.approx(0.25)
    assert mg.group_lock_r(1.6, 1.0, 0.25) == pytest.approx(0.85)


def test_the_lock_price_is_where_the_group_stopped_out_together_makes_the_locked_gain():
    legs = buys_at(2006.0)
    r = mg.group_r(legs)
    lock = mg.group_lock_r(r, 0.5, 0.1)
    assert lock == pytest.approx(39.0 / 45.0 - 0.4)
    price = mg.group_lock_price(BUY, legs, lock, TICK_SIZE, TICK_VALUE)
    assert price == pytest.approx(2004.2)
    # closed there together: 21 + 1 - 1 (swap) = 21 = lock x 45
    assert mg.group_r(buys_at(price)) == pytest.approx(lock)
    # sells mirror it: two sells from 2006 and 2002, now at 2000
    sells = [
        mg.GroupLeg(2006.0, 0.02, 10.0, (2006.0 - 2000.0) * PER_PRICE * 0.02),
        mg.GroupLeg(2002.0, 0.03, 9.0, (2002.0 - 2000.0) * PER_PRICE * 0.03),
    ]
    target = mg.group_lock_r(mg.group_r(sells), 0.5, 0.25)
    stop = mg.group_lock_price(SELL, sells, target, TICK_SIZE, TICK_VALUE)
    at_stop = (2006.0 - stop) * PER_PRICE * 0.02 + (2002.0 - stop) * PER_PRICE * 0.03
    assert stop > 2000.0 and at_stop / 19.0 == pytest.approx(target)
    assert is_na(mg.group_lock_price(BUY, [], 0.5, TICK_SIZE, TICK_VALUE))
    assert is_na(mg.group_lock_price(BUY, legs, 0.5, 0.0, TICK_VALUE))


def test_a_stop_is_only_ever_improved():
    assert mg.stop_improves(BUY, 1995.0, 2004.2) and not mg.stop_improves(BUY, 2005.0, 2004.2)
    assert mg.stop_improves(SELL, 2010.0, 2003.0) and not mg.stop_improves(SELL, 2001.0, 2003.0)
    assert not mg.stop_improves(BUY, 2004.2, 2004.2) and mg.stop_improves(BUY, 0.0, 2004.2)


def check(cfg: rk.RiskConfig, state: rk.AccountState) -> tuple[str, str]:
    spec = rk.Spec(max_spread_points=300.0)
    verdict, reason, _, _ = rk.check_entry(
        "XAUUSD", BUY, 2000.0, 1995.0, 0, 0.0, spec, 1999.9, 2000.0, cfg, state, 1_763_400_000, None, 500.0
    )
    return verdict, reason


def test_a_position_is_added_only_to_a_group_that_is_not_in_loss():
    six = rk.RiskConfig(max_open_total=6, max_open_per_symbol=6, max_trades_per_symbol_per_day=6, news_enabled=False)
    guarded = rk.RiskConfig(**{**six.__dict__, "no_add_to_losing_group": True})
    losing = rk.AccountState(open_total=2, open_on_symbol=2, group_open=2, group_net=-12.5)
    verdict, reason = check(guarded, losing)
    assert verdict == rk.BLOCK and "losing group" in reason and "2 open buy XAUUSD" in reason and "-12.50" in reason
    # flat or in profit: allowed; and the other side's trades are no group of this signal
    assert check(guarded, rk.AccountState(open_total=2, open_on_symbol=2, group_open=2, group_net=0.0))[0] == rk.ALLOW
    assert check(guarded, rk.AccountState(open_total=2, open_on_symbol=2, group_open=2, group_net=8.0))[0] == rk.ALLOW
    assert check(guarded, rk.AccountState(open_total=2, open_on_symbol=2, group_open=0, group_net=-50.0))[0] == rk.ALLOW
    # the reference's behaviour without the guard, and the count cap still comes first
    assert check(six, losing)[0] == rk.ALLOW
    full = rk.AccountState(open_total=6, open_on_symbol=6, group_open=6, group_net=-1.0)
    one = rk.RiskConfig(**{**guarded.__dict__, "max_open_total": 8})
    assert "open trades on XAUUSD >= max 6" in check(one, full)[1]
