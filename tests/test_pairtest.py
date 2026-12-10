"""The one-pair Strategy Tester study (tools.tester.pairtest): what its runs set, and its bar."""

import pytest

from tools.presets import ENUMS
from tools.tester import e2e, hours, pairtest


def test_a_run_trades_one_engine_on_one_pair_as_the_live_ea_does():
    inputs = pairtest.run_inputs("E1U", "BTCUSD", "record")
    on = sorted(k for k, v in inputs.items() if k.endswith("_Enable") and v == "true")
    assert on == ["E1U_Enable"]
    assert inputs["E1U_Symbols"] == "BTCUSD"
    assert inputs["E1U_PairSettings"] == str(ENUMS["NK_PAIRS_BUILTIN"])  # the built-in settings, not typed in
    assert inputs["InpRiskPerTradePct"] == "0.5"
    for key, value in hours.RESEARCH.items():  # no loss limit stops a run part-way
        assert inputs[key] == value


def test_the_two_sets_of_counts():
    record = pairtest.run_inputs("E1U", "BTCUSD", "record")
    b40 = pairtest.run_inputs("E1U", "BTCUSD", "b40")
    for key, value in e2e.STANDARD_COUNTS.items():
        assert record[key] == value
    assert b40["InpMaxOpenTradesPerSymbol"] == "6"
    assert b40["InpMaxTradesPerSymbolPerDay"] == "6"
    assert b40["InpMaxOpenTradesTotal"] == "6"
    assert b40["InpMaxOpenRiskPct"] == "2.0"


def test_four_runs_on_the_periods_of_the_panels_records():
    runs = pairtest.runs("E1U", "BTCUSD")
    assert [r[0] for r in runs] == [
        "e1u-btcusd-choose-record",
        "e1u-btcusd-holdout-record",
        "e1u-btcusd-choose-b40",
        "e1u-btcusd-holdout-b40",
    ]
    assert {r[2] for r in runs} == {hours.CHOOSE, hours.HOLDOUT}


def test_engines_with_their_own_studies_are_refused():
    with pytest.raises(ValueError):
        pairtest.run_inputs("E6", "BTCUSD", "record")


def score(**kw):
    s = {"trades": 200, "profit_factor": 1.5, "t": 3.5, "stressed_r": 10.0, "drawdown_pct": 8.0, "net": 100.0}
    s.update(kw)
    return s


def test_the_bar_fixed_before_the_first_run():
    assert pairtest.verdict(score(), score(), []) == ("passed", [])
    word, why = pairtest.verdict(score(t=2.0), score(), [])
    assert word.startswith("passed the gate's numbers, not enough evidence")
    word, why = pairtest.verdict(score(profit_factor=1.0, t=0.1), score(), [])
    assert word == "failed the gate" and len(why) == 2
    word, why = pairtest.verdict(score(), score(net=-5.0), [])
    assert word == "failed the gate" and "holdout" in why[0]
    word, why = pairtest.verdict(score(), score(), ["e1u-x: a problem"])
    assert word.startswith("no verdict")
