"""The low-balance preset check (tools/tester/lowbalance.py): the variants are the ones fixed before the runs, and
the account's path is read correctly from the journals. No MetaTrader needed."""

from __future__ import annotations

import pandas as pd
import pytest

from tools.tester import e2e
from tools.tester import lowbalance as lb
from tools.tester.e2e import default_inputs

PRESET = {  # the owner's preset from 0.12.0 (PRD 16 B46)
    "InpMinLotMaxRiskPct": "10",
    "InpMaxDailyLossPct": "20",
    "InpEntryWithinLossLimits": "true",
    "InpMaxOpenTradesPerSymbol": "2",
    "InpMaxOpenRiskPct": "0.0",
    "InpMaxDrawdownPct": "60",
    "E1L_Symbols": "XAUUSD,EURUSD,GBPUSD,USDJPY",
    "E2_Symbols": "XAUUSD,EURUSD,GBPUSD,USDJPY",
    "E3_Symbols": "XAUUSD,EURUSD,GBPUSD,USDJPY",
    "E1U_Symbols": "XAUUSD,BTCUSD",
}


def test_the_variants_are_the_ones_fixed_before_the_runs():
    assert list(lb.VARIANTS) == ["A", "B", "C", "D", "E"]
    a, b, c, d, e = (lb.inputs_of(v, PRESET) for v in lb.VARIANTS)
    # A to D keep the limit and the path they were decided with, whatever the preset holds now ...
    for v in (a, b, c, d):
        assert (v["InpMaxDailyLossPct"], v["InpEntryWithinLossLimits"]) == ("40", "false")
    # ... and E is the preset as it ships from 0.12.0
    assert (e["InpMinLotMaxRiskPct"], e["InpMaxDailyLossPct"], e["InpEntryWithinLossLimits"]) == ("10", "20", "true")
    assert (e["InpMaxOpenTradesPerSymbol"], e["InpMaxOpenRiskPct"]) == ("2", "0.0")
    assert (a["InpMinLotMaxRiskPct"], a["InpMaxOpenTradesPerSymbol"], a["InpMaxOpenRiskPct"]) == ("20", "2", "0.0")
    assert (b["InpMinLotMaxRiskPct"], b["InpMaxOpenTradesPerSymbol"], b["InpMaxOpenRiskPct"]) == ("5", "1", "25")
    assert (c["InpMinLotMaxRiskPct"], c["InpMaxOpenTradesPerSymbol"], c["InpMaxOpenRiskPct"]) == ("3", "1", "25")
    assert {k: v for k, v in d.items() if k not in lb.FEWER} == {k: v for k, v in c.items() if k not in lb.FEWER}
    for v in (a, b, c, e):  # the owner's symbol lists, not the tester's single-symbol ones
        assert v["E1L_Symbols"] == PRESET["E1L_Symbols"] and v["E1U_Symbols"] == "XAUUSD,BTCUSD"
        assert v["InpMaxDrawdownPct"] == "60" and v["InpTesterMode"] == e2e.BASE["InpTesterMode"]
    assert "GBPUSD" not in d["E1L_Symbols"] and "GBPUSD" not in d["E2_Symbols"]
    assert d["E3_Symbols"] == "XAUUSD,GBPUSD" and d["E1U_Symbols"] == "XAUUSD,BTCUSD"


def test_every_changed_input_exists_in_the_ea():
    known = default_inputs()
    for _, changes in lb.VARIANTS.values():
        assert set(changes) <= set(known)


def trades(nets: list[float]) -> pd.DataFrame:
    t = pd.date_range("2025-10-16 10:00", periods=len(nets), freq="1h", tz="UTC")
    risk = [2.0, 18.0, 3.0, 4.0][: len(nets)]
    return pd.DataFrame({"close_time_utc": t, "net": nets, "risk_pct": risk, "base": ["XAUUSD", "BTCUSD"] * 2})


def test_the_account_path_and_the_loss_limit():
    decisions = pd.DataFrame(
        {
            "time_utc": ["2025.10.16 11:00:00", "2025.10.16 12:00:00", "2025.10.16 13:00:05"],
            "reason": [
                "signal E1U-1 blocked (risk): size 0.0002 lots is below the minimum 0.01",
                "no breakout",
                "mode Auto -> Off: drawdown 60.44% >= limit 60%",
            ],
        }
    )
    s = lb.summary(trades([50.0, 50.0, -120.0, 10.0]), decisions)
    assert (s["trades"], s["end"], s["high"], s["low"]) == (4, 90.0, 200.0, 80.0)
    assert s["fall_pct"] == pytest.approx(60.0)
    assert (s["risk_median"], s["risk_max"], s["refused"]) == (3.5, 18.0, 1)
    assert s["off"] == "2025.10.16 (drawdown 60.44% >= limit 60%)"
    assert s["by_symbol"] == {"XAUUSD": 2, "BTCUSD": 2}


def test_an_account_that_never_traded():
    s = lb.summary(pd.DataFrame(columns=["close_time_utc", "net", "risk_pct", "base"]), pd.DataFrame())
    assert (s["trades"], s["end"], s["fall_pct"], s["off"], s["refused"]) == (0, 100.0, 0.0, None, 0)
