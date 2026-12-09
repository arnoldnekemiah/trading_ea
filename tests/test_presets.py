"""The presets (tools/presets.py): the shipped ones (a broker's, and variants of it with other risk settings, every
engine off) and the owner's own (a shipped preset with engines on, written to build/ only)."""

from __future__ import annotations

import pytest

from tools import package
from tools import presets as ps

SHIPPED = sorted([*ps.BROKERS, *ps.VARIANTS])


def engines_on(inputs: dict) -> list[str]:
    return sorted(k for k, v in inputs.items() if k.endswith("_Enable") and str(v).lower() == "true")


@pytest.mark.parametrize("name", sorted(ps.VARIANTS))
def test_a_variant_changes_only_what_it_lists_and_keeps_every_engine_off(name):
    broker, changes = ps.VARIANTS[name]
    base, mine = ps.shipped_inputs(broker), ps.shipped_inputs(name)
    assert mine.keys() == base.keys()
    assert {k for k in mine if mine[k] != base[k]} <= set(changes)
    assert engines_on(mine) == []


@pytest.mark.parametrize("name", sorted(ps.PERSONAL))
def test_a_personal_preset_is_a_shipped_one_with_engines_on(name):
    base_name, changes = ps.PERSONAL[name]
    base, mine = ps.shipped_inputs(base_name), ps.personal_inputs(name)
    assert {k for k in mine if mine[k] != base[k]} <= set(changes)
    assert all(k.endswith("_Enable") for k in changes)


def test_the_shipped_low_balance_preset_is_the_owners_with_the_engines_off():
    """The owner asked (2026-11-19) for the preset they run to ship: the same settings, engines left to the customer."""
    shipped, mine = ps.shipped_inputs("exness-low-balance"), ps.personal_inputs("exness-low-balance")
    assert {k for k in mine if mine[k] != shipped[k]} == {f"{e}_Enable" for e in ps.ENGINES}
    assert engines_on(mine) == [f"{e}_Enable" for e in ps.ENGINES]


@pytest.mark.parametrize("name", SHIPPED + sorted(ps.PERSONAL))
def test_every_preset_passes_the_eas_input_checks(name):
    """The ranges ReadRiskInputs in NeketraderEA.mq5 accepts; a value outside them stops the EA at start."""
    v = ps.personal_inputs(name) if name in ps.PERSONAL else ps.shipped_inputs(name)
    for pct in ("InpRiskPerTradePct", "InpMaxDailyLossPct", "InpMaxDrawdownPct"):
        assert 0 < float(v[pct]) <= 100, pct
    for pct in ("InpMinLotMaxRiskPct", "InpMaxOpenRiskPct", "InpMaxWeeklyLossPct"):
        assert 0 <= float(v[pct]) <= 100, pct
    for count in ("InpMaxOpenTradesTotal", "InpMaxOpenTradesPerSymbol", "InpMaxTradesPerSymbolPerDay"):
        assert int(v[count]) >= 1, count
    assert int(v["InpTradesPerDayScope"]) in (ps.ENUMS["NK_SCOPE_PAIR"], ps.ENUMS["NK_SCOPE_ENGINE_PAIR"])
    # PRD 16 B51: a preset carries no symbol's own risk (the customer types it), and what it carries must read
    from tools.mirror import risk as rk

    assert v["InpRiskPerTradeBySymbol"] == ""
    limits = rk.RiskConfig(
        max_daily_loss_pct=float(v["InpMaxDailyLossPct"]),
        max_drawdown_pct=float(v["InpMaxDrawdownPct"]),
        max_weekly_loss_pct=float(v["InpMaxWeeklyLossPct"]),
        max_open_risk_pct=float(v["InpMaxOpenRiskPct"]),
    )
    assert (
        rk.parse_risk_by_symbol(v["InpRiskPerTradeBySymbol"], limits) == "" and rk.risk_by_symbol_problem(limits) == ""
    )
    assert not set(v) & set(ps.NOT_IN_PRESETS)  # loading a preset keeps the licence key
    assert not set(v) & set(ps.TESTER_ONLY)  # nor does it carry the Strategy Tester's own inputs (PRD 16 B42)
    assert set(ps.TESTER_ONLY) <= set(ps.default_inputs())


def test_a_variant_that_switches_an_engine_on_is_refused(monkeypatch):
    monkeypatch.setitem(ps.VARIANTS, "bad", ("exness-standard", {"E1U_Enable": "true"}))
    with pytest.raises(ValueError, match="E1U_Enable"):
        ps.shipped_inputs("bad")


def test_a_misspelt_input_is_refused(monkeypatch):
    monkeypatch.setitem(ps.VARIANTS, "typo", ("exness-standard", {"InpMaxDailyLosPct": "40"}))
    with pytest.raises(KeyError, match="InpMaxDailyLosPct"):
        ps.shipped_inputs("typo")


def test_the_preset_files_in_the_repository_are_the_generated_ones():
    """mql5/Presets/Neke holds exactly the shipped presets, as `python -m tools.presets` writes them."""
    from tools.tester.run import read_set

    files = {p.stem: p for p in package.PRESETS.glob("*.set")}
    assert sorted(files) == SHIPPED
    for name, path in files.items():
        assert read_set(path) == {k: str(v) for k, v in ps.shipped_inputs(name).items()}, name


def test_every_shipped_preset_says_what_it_is_for():
    assert sorted(ps.PURPOSE) == SHIPPED
    text = package.read_me("1.0", package.Licence("ab", "https://x.neke-test.net"), [f"{n}.set" for n in SHIPPED], [])
    for name in SHIPPED:
        line = next(ln for ln in text.splitlines() if f"Presets/{name}.set" in ln)
        assert f"Presets/{name}.set  " in line and ps.PURPOSE[name] in line  # two spaces at least between columns
