"""The cent-account check (tools/tester/cent.py): the two variants fixed before the runs, on the shipped standard
preset with every engine on, from the cent equivalent of 10 USD. No MetaTrader needed."""

from __future__ import annotations

from tools.tester import cent, e2e, hours
from tools.tester.e2e import default_inputs


def test_ten_dollars_in_cents():
    assert cent.DEPOSIT == 1000.0 and cent.REAL_USD == 10.0


def test_the_variants_are_the_ones_fixed_before_the_runs():
    preset = e2e.standard_preset()  # the counts of the recorded runs (PRD 16 B40 changed the defaults)
    e, f = cent.inputs_of("E", preset), cent.inputs_of("F", preset)
    assert list(cent.VARIANTS) == ["E", "F"]
    for v in (e, f):
        assert all(v[f"{slot}_Enable"] == "true" for slot in hours.SLOTS)
        assert v["E1U_Symbols"] == preset["E1U_Symbols"] and "BTCUSD" in v["E1U_Symbols"]
        assert v["InpTesterMode"] == e2e.BASE["InpTesterMode"]
        assert float(v["InpRiskPerTradePct"]) == 0.5 and v["InpMaxTradesPerSymbolPerDay"] == "1"
    assert (float(e["InpMinLotMaxRiskPct"]), float(e["InpMaxDailyLossPct"]), float(e["InpMaxDrawdownPct"])) == (
        0,
        2,
        10,
    )
    assert (f["InpMinLotMaxRiskPct"], f["InpMaxDailyLossPct"], f["InpMaxDrawdownPct"]) == ("2.5", "6", "20")
    assert {k for k in f if f[k] != e[k]} == {"InpMinLotMaxRiskPct", "InpMaxDailyLossPct", "InpMaxDrawdownPct"}


def test_every_changed_input_exists_in_the_ea():
    known = default_inputs()
    for _, changes in cent.VARIANTS.values():
        assert set(changes) <= set(known)
