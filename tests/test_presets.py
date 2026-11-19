"""The owner's own presets (tools/presets.py PERSONAL): built on a broker preset, valid inputs, never shipped."""

from __future__ import annotations

import pytest

from tools import package
from tools import presets as ps


@pytest.mark.parametrize("name", sorted(ps.PERSONAL))
def test_a_personal_preset_changes_only_what_it_lists(name):
    broker, changes = ps.PERSONAL[name]
    base = {k: v for k, v in ps.default_inputs().items() if k not in ps.NOT_IN_PRESETS}
    base.update(ps.BROKERS[broker])
    mine = ps.personal_inputs(name)
    assert mine.keys() == base.keys()
    assert {k for k in mine if mine[k] != base[k]} <= set(changes)
    assert not set(mine) & set(ps.NOT_IN_PRESETS)  # loading it keeps the licence key


@pytest.mark.parametrize("name", sorted(ps.PERSONAL))
def test_a_personal_preset_passes_the_eas_input_checks(name):
    """The ranges ReadRiskInputs in NeketraderEA.mq5 accepts; a value outside them stops the EA at start."""
    v = ps.personal_inputs(name)
    for pct in ("InpRiskPerTradePct", "InpMaxDailyLossPct", "InpMaxDrawdownPct"):
        assert 0 < float(v[pct]) <= 100, pct
    for pct in ("InpMinLotMaxRiskPct", "InpMaxOpenRiskPct", "InpMaxWeeklyLossPct"):
        assert 0 <= float(v[pct]) <= 100, pct
    for count in ("InpMaxOpenTradesTotal", "InpMaxOpenTradesPerSymbol", "InpMaxTradesPerSymbolPerDay"):
        assert int(v[count]) >= 1, count
    assert int(v["InpTradesPerDayScope"]) in (ps.ENUMS["NK_SCOPE_PAIR"], ps.ENUMS["NK_SCOPE_ENGINE_PAIR"])


def test_a_misspelt_input_is_refused(monkeypatch):
    monkeypatch.setitem(ps.PERSONAL, "typo", ("exness-standard", {"InpMaxDailyLosPct": "40"}))
    with pytest.raises(KeyError, match="InpMaxDailyLosPct"):
        ps.personal_inputs("typo")


def test_personal_presets_never_ship():
    shipped = {p.stem for p in package.PRESETS.glob("*.set")}
    assert not shipped & set(ps.PERSONAL)
    assert not set(ps.BROKERS) & set(ps.PERSONAL)
