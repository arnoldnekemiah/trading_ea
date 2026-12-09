"""The six combinations together (tools/tester/selected.py): the variants are the ones fixed before the runs, and
the first trade of a day is told from the later ones correctly. No MetaTrader needed."""

from __future__ import annotations

import pandas as pd

from tools.tester import e2e
from tools.tester import selected as sel
from tools.tester.e2e import default_inputs


def test_the_variants_differ_in_their_counts_only():
    assert list(sel.VARIANTS) == ["A", "B", "C", "D"]
    a, b, c, d = (sel.inputs_of(v) for v in sel.VARIANTS)
    counts = (
        "InpMaxTradesPerSymbolPerDay",
        "InpTradesPerDayScope",
        "InpMaxOpenTradesPerSymbol",
        "InpMaxOpenTradesTotal",
    )
    assert [a[k] for k in counts] == ["1", "0", "1", "4"]  # the standard preset
    assert [b[k] for k in counts] == ["1", "1", "2", "6"]
    assert [c[k] for k in counts] == ["3", "1", "2", "6"]
    assert [d[k] for k in counts] == ["5", "1", "2", "8"]
    for v in (b, c, d):
        assert {k: x for k, x in v.items() if k not in counts} == {k: x for k, x in a.items() if k not in counts}
    # the six, and nothing else: no scalper, no pair that lost in a period of docs/validation.md
    on = {k[:-7]: a[f"{k[:-7]}_Symbols"] for k, x in a.items() if k.endswith("_Enable") and x == "true"}
    assert on == {"E1U": "XAUUSD", "E2": "XAUUSD", "E3": "XAUUSD", "E1L": "USDJPY,EURUSD", "E5": "USDJPY"}
    # sound size and no limit that stops a run part-way; forex pairs on their built-in settings
    assert (a["InpRiskPerTradePct"], a["InpMinLotMaxRiskPct"]) == ("0.5", "0.0")
    assert (a["InpMaxDailyLossPct"], a["InpMaxDrawdownPct"]) == ("100", "100") and a["E1L_PairSettings"] == "0"


def test_every_changed_input_exists_in_the_ea():
    known = default_inputs()
    assert set(sel.SIX) <= set(known)
    for _, changes in sel.VARIANTS.values():
        assert set(changes) <= set(known)


def test_the_first_trade_of_a_day_is_counted_per_engine_and_pair():
    t = pd.DataFrame(
        {
            "engine": ["e1", "e1", "e2", "e1", "e1", "e1"],
            "base": ["XAUUSD", "XAUUSD", "XAUUSD", "USDJPY", "XAUUSD", "XAUUSD"],
            "open_time_utc": pd.to_datetime(
                [
                    "2025-01-02 14:35",
                    "2025-01-02 15:10",
                    "2025-01-02 15:00",
                    "2025-01-02 16:00",
                    "2025-01-03 14:35",
                    "2025-01-02 16:20",
                ],
                utc=True,
            ),
        }
    )
    assert sel.nth_of_day(t).tolist() == [1, 2, 1, 1, 1, 3]
    assert sel.nth_of_day(t.iloc[0:0]).empty
    d = sel.per_day(t)  # 5 trades on Thursday, 1 on Friday: 2 weekdays
    assert d == {"a_day": 3.0, "busy_share": 0.5, "most": 5}
    assert sel.per_day(t.iloc[0:0]) == {"a_day": 0.0, "busy_share": 0.0, "most": 0}


def test_the_small_account_run_is_forex_only_with_its_limits_in_force():
    s = sel.small_inputs()
    on = sorted(k[:-7] for k, x in s.items() if k.endswith("_Enable") and x == "true")
    assert on == ["E1L", "E5"] and (s["E1L_Symbols"], s["E5_Symbols"]) == ("USDJPY,EURUSD", "USDJPY")
    assert (s["InpMinLotMaxRiskPct"], s["InpMaxDailyLossPct"], s["InpMaxDrawdownPct"]) == ("2.5", "6", "20")
    assert set(sel.SMALL[1]) <= set(default_inputs()) and sel.SMALL_DEPOSIT == 100.0


def test_the_owner_presets_are_the_standard_preset_with_what_was_tested():
    """They are for a chart, not for the tester: none of the tester's switches, the standard loss limits in force
    (the small one its own), no licence input, and never the scalper."""
    from tools import presets

    standard = presets.shipped_inputs("exness-standard")
    full, small = sel.owner_inputs("exness-selected"), sel.owner_inputs("exness-selected-small")
    assert full.keys() == standard.keys() == small.keys()
    # as tested: the counts of the recorded runs and no group exits (PRD 16 B39 and B40 changed the defaults later)
    tested = set(e2e.STANDARD_COUNTS) | {"InpGroupExits"}
    assert {k for k in full if full[k] != standard[k]} <= set(sel.SIX) | tested
    assert {k for k in small if small[k] != standard[k]} <= set(sel.SIX) | set(sel.SMALL[1]) | tested
    for v in (full, small):
        assert v["InpGroupExits"] == "false" and all(v[k] == x for k, x in e2e.STANDARD_COUNTS.items())
    assert (full["InpMaxDailyLossPct"], full["InpMaxDrawdownPct"]) == (
        standard["InpMaxDailyLossPct"],
        standard["InpMaxDrawdownPct"],
    )
    for v in (full, small):
        assert v["E6_Enable"] == "false" and not any(k.startswith("InpLicence") for k in v)
        assert not any(k.startswith("InpTester") for k in v) and v["InpShowPanel"] == standard["InpShowPanel"]
    assert [k for k in ("E1U", "E2", "E3") if small[f"{k}_Enable"] == "true"] == []


def test_the_small_preset_with_gold_is_the_six_at_the_low_balance_risk():
    """Owner, 2026-11-27: gold on about 100 USD. Its smallest lot risks 12 to 25 USD, so it trades only with the
    low-balance preset's settings of that day (20%, 40% a day, 60%); nothing else differs from what was tested.
    The low-balance preset went to 10% and 20% a day with 0.12.0 (PRD 16 B46); this one stays as tested."""
    from tools import presets

    gold, plain = sel.small_gold_inputs(), sel.inputs_of("A")
    assert {k for k in gold if gold[k] != plain[k]} == set(sel.SMALL_GOLD[1])
    assert sel.SMALL_GOLD[1] == {"InpMinLotMaxRiskPct": "20", "InpMaxDailyLossPct": "40", "InpMaxDrawdownPct": "60"}
    assert gold["InpEntryWithinLossLimits"] == "false"
    low = presets.shipped_inputs("exness-low-balance")
    assert float(gold["InpMaxDrawdownPct"]) == float(low["InpMaxDrawdownPct"])
    owner = sel.owner_inputs("exness-selected-small-gold")
    on = sorted(k[:-7] for k, x in owner.items() if k.endswith("_Enable") and x == "true")
    assert on == ["E1L", "E1U", "E2", "E3", "E5"] and owner["E1U_Symbols"] == "XAUUSD"
    assert owner["InpGroupExits"] == "false" and float(owner["InpMaxOpenRiskPct"]) == 0.0  # as tested

