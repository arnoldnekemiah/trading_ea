"""The 80 recorded management cases of the old project (tests/fixtures/management_pins.json, PRD 9.1): what the
lab's exit simulation returned for 5 price paths x 8 management settings x 2 sides. The mirror of Manage.mqh
must return exactly the same exit second, price, label and excursions. The MQL5 code itself replays the same
cases in Scripts/Neke/Test_Manage.mq5."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.mirror import manage as mg
from tools.mirror.engines import BUY, SELL

PINS = json.loads((Path(__file__).parent / "fixtures" / "management_pins.json").read_text())


@pytest.mark.parametrize("key", sorted(PINS["exits"]))
def test_a_managed_exit_is_exactly_what_the_lab_recorded(key):
    path, config, side = key.split("|")
    got = mg.simulate_pin(PINS["paths"][path], PINS["configs"][config], BUY if side == "buy" else SELL)
    want = PINS["exits"][key]
    assert got[0] == want[0] and got[2] == want[2], f"{key}: {got} != {want}"
    assert got[1] == pytest.approx(want[1], abs=1e-9)
    assert got[3] == pytest.approx(want[3], abs=1e-6) and got[4] == pytest.approx(want[4], abs=1e-6)


def test_the_pins_cover_every_kind_of_managed_exit():
    assert {v[2] for v in PINS["exits"].values()} == {"sl", "time", "trail", "be", "stale"} and len(PINS["exits"]) == 80


def manager(**settings) -> tuple[mg.Trade, mg.Management]:
    t = mg.Trade(side=BUY, entry=1.1000, initial_sl=1.0990, sl=1.0990, tp=1.1050, open_time=0, tf_seconds=300)
    return t, mg.Management.from_reference(settings)


def test_break_even_and_trailing_only_ever_move_the_stop_in_the_trades_favour():
    t, m = manager(breakeven_at_r=1.0, trail_atr_mult=1.0, trail_after_r=1.5)
    assert mg.manager_after_bar(t, m, 60, 1.1008, 0.0004, 5) == "" and t.sl == 1.0990  # +0.8R: nothing yet
    mg.manager_after_bar(t, m, 60, 1.1011, 0.0004, 5)
    assert t.sl == pytest.approx(1.1000)  # break-even at +1R
    mg.manager_after_bar(t, m, 60, 1.1020, 0.0004, 5)
    assert t.sl == pytest.approx(1.1016)  # 1 ATR behind, from +1.5R
    mg.manager_after_bar(t, m, 60, 1.1012, 0.0004, 5)
    assert t.sl == pytest.approx(1.1016)  # never loosened
    mg.manager_after_bar(t, m, 60, 1.1030, float("nan"), 5)
    assert t.sl == pytest.approx(1.1016)  # no ATR known: no trailing


def test_the_stale_check_is_made_once_at_its_time():
    t, m = manager(stale_after_bars=2, stale_min_r=0.3)
    assert mg.manager_after_bar(t, m, 540, 1.1001, float("nan"), 5) == "" and not t.stale_checked  # too early
    assert mg.manager_after_bar(t, m, 600, 1.1005, float("nan"), 5) == "" and t.stale_checked  # +0.5R: runs on
    assert mg.manager_after_bar(t, m, 660, 1.0995, float("nan"), 5) == ""  # never again
    late, m2 = manager(stale_after_bars=2, stale_min_r=0.3)
    assert mg.manager_after_bar(late, m2, 600, 1.1001, float("nan"), 5) == "stale"  # +0.1R at the check


def test_a_minimum_step_holds_back_small_stop_moves():
    free, mf = manager(trail_atr_mult=1.0)
    stepped, ms = manager(trail_atr_mult=1.0, min_step_r=0.5)
    for px in (1.1010, 1.1011, 1.1012, 1.1016):
        mg.manager_after_bar(free, mf, 60, px, 0.0004, 5)
        mg.manager_after_bar(stepped, ms, 60, px, 0.0004, 5)
    assert free.sl == pytest.approx(1.1012) and stepped.sl == pytest.approx(1.1012)
    held, mh = manager(trail_atr_mult=1.0, min_step_r=0.5)
    moves = []
    for px in (1.1010, 1.1011, 1.1012, 1.1013):
        mg.manager_after_bar(held, mh, 60, px, 0.0004, 5)
        moves.append(held.sl)
    assert moves == [pytest.approx(1.1006)] * 4


def test_a_stop_out_after_break_even_or_trailing_is_labelled_as_in_the_lab():
    buy = (BUY, 1.1000, 1.0990)
    assert mg.stop_label(*buy, 1.0990, "sl") == "sl"
    assert mg.stop_label(*buy, 1.1000, "sl") == "be" and mg.stop_label(*buy, 1.1008, "sl") == "trail"
    assert mg.stop_label(*buy, 1.0980, "sl") == "sl"  # widened by hand: still a stop-out
    assert mg.stop_label(*buy, 1.1008, "tp") == "tp" and mg.stop_label(*buy, 1.1008, "time") == "time"
    sell = (SELL, 1.1000, 1.1010)
    assert mg.stop_label(*sell, 1.1000, "sl") == "be" and mg.stop_label(*sell, 1.0992, "sl") == "trail"
    assert mg.stop_label(*sell, 1.1020, "sl") == "sl"


def test_a_bar_holding_stop_and_target_takes_the_stop_first():
    assert mg.resolve_bar_exit(BUY, 1.0990, 1.1010, 1.1020, 1.0980, 0.0, 1.1000) == (True, "sl", 1.0990)
    assert mg.resolve_bar_exit(SELL, 1.1010, 1.0990, 1.1020, 1.0980, 0.0, 1.1000) == (True, "sl", 1.1010)
    assert mg.resolve_bar_exit(BUY, 1.0990, 1.1010, 1.1005, 1.0970, 0.0, 1.0980) == (True, "sl", 1.0980)  # gap
    hit, reason, price = mg.resolve_bar_exit(SELL, 1.1010, 1.0990, 1.1000, 1.0985, 0.0002, 1.1000)  # ask low
    assert (hit, reason, price) == (True, "tp", 1.0990)
