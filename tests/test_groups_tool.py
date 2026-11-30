"""The choice of the group exits' defaults (tools/tester/groups.py): the variants are the ones fixed before the
runs, on the EA's new counts, and they pass the EA's own input checks. No MetaTrader needed."""

from __future__ import annotations

import pandas as pd

from tools.tester import groups, selected
from tools.tester.e2e import default_inputs


def test_the_variants_differ_in_the_group_exits_only_and_run_on_the_new_counts():
    assert list(groups.VARIANTS) == ["N", "G1", "G2", "G3", "G4"]
    runs = {v: groups.inputs_of(v) for v in groups.VARIANTS}
    names = {"InpGroupExits", "InpGroupTakeProfitR", "InpGroupStopLossR", "InpGroupLockAtR", "InpGroupLockR"}
    for v, inputs in runs.items():
        assert {k for k in inputs if inputs[k] != runs["N"][k]} <= names, v
        counts = [inputs[k] for k in groups.B40]
        assert [float(x) for x in counts] == [6, 6, 6, 2.0]  # PRD 16 B40
        assert inputs["E6_Enable"] == "false" and all(inputs[k] == x for k, x in selected.SIX.items())
    assert runs["N"]["InpGroupExits"] == "false" and all(runs[v]["InpGroupExits"] == "true" for v in runs if v != "N")
    known = default_inputs()
    for _, changes in groups.VARIANTS.values():
        assert set(changes) <= set(known)


def test_every_variant_passes_the_eas_input_checks():
    """ReadRiskInputs in NeketraderEA.mq5: the stop-loss below 1R, the lock below its level and below the target."""
    for v in groups.VARIANTS:
        i = groups.inputs_of(v)
        tp, sl, at, keep = (
            float(i[k]) for k in ("InpGroupTakeProfitR", "InpGroupStopLossR", "InpGroupLockAtR", "InpGroupLockR")
        )
        assert tp >= 0 and 0 <= sl < 1.0 and (at == 0 or keep < at) and (at == 0 or tp == 0 or at < tp), v


def test_the_most_open_positions_a_symbol_are_counted():
    t = pd.DataFrame(
        {
            "base": ["XAUUSD", "XAUUSD", "XAUUSD", "USDJPY"],
            "open_time_utc": pd.to_datetime(
                ["2025-01-02 14:00", "2025-01-02 14:30", "2025-01-02 16:00", "2025-01-02 14:10"], utc=True
            ),
            "close_time_utc": pd.to_datetime(
                ["2025-01-02 15:00", "2025-01-02 15:30", "2025-01-02 17:00", "2025-01-02 18:00"], utc=True
            ),
        }
    )
    assert groups.most_open(t) == 2 and groups.most_open(t.iloc[2:]) == 1
