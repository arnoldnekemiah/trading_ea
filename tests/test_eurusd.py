"""The EURUSD size study in the Strategy Tester (tools/tester/eurusd.py, PRD 16 B52 part 2): the variants are the
ones fixed before the runs, and a run's journals are read correctly. No MetaTrader needed."""

from __future__ import annotations

import pandas as pd
import pytest

from tools.tester import e2e, hours
from tools.tester import eurusd as eu
from tools.tester.e2e import default_inputs

PRESET = {  # the owner's preset since 0.12.0 (PRD 16 B46), with every engine on
    "InpRiskPerTradePct": "0.5",
    "InpRiskPerTradeBySymbol": "",
    "InpMinLotMaxRiskPct": "10",
    "InpMaxDailyLossPct": "20",
    "InpMaxDrawdownPct": "60",
    "InpEntryWithinLossLimits": "true",
    "E1L_Symbols": "XAUUSD,EURUSD,GBPUSD,USDJPY",
    "E2_Symbols": "XAUUSD,EURUSD,GBPUSD,USDJPY",
    "E3_Symbols": "XAUUSD,EURUSD,GBPUSD,USDJPY",
    "E1U_Symbols": "XAUUSD,BTCUSD",
    "E6_Symbols": "XAUUSD,BTCUSD",
    **{f"{e}_Enable": "true" for e in ("E1L", "E1U", "E2", "E3", "E5", "E6")},
}


def test_the_variants_are_the_ones_fixed_before_the_runs():
    assert list(eu.VARIANTS) == ["S0", "S2", "S5", "S10", "S20", "Q1", "Q2", "P0", "P2", "P5", "G5"]
    v = {name: eu.inputs_of(name, PRESET) for name in eu.VARIANTS}
    # S: EURUSD alone with the three engines that trade it, on the preset's own limits, from 100 USD
    for name, pct in (("S0", ""), ("S2", "EURUSD=2"), ("S5", "EURUSD=5"), ("S10", "EURUSD=10"), ("S20", "EURUSD=20")):
        s = v[name]
        assert s["InpRiskPerTradeBySymbol"] == pct and s["InpRiskPerTradePct"] == "0.5"
        assert [s[f"{e}_Symbols"] for e in ("E1L", "E2", "E3")] == ["EURUSD"] * 3
        assert [s[f"{e}_Enable"] for e in ("E1L", "E2", "E3", "E1U", "E5", "E6")] == ["true"] * 3 + ["false"] * 3
        assert (s["InpMaxDailyLossPct"], s["InpMaxDrawdownPct"], s["InpEntryWithinLossLimits"]) == ("20", "60", "true")
        assert eu.VARIANTS[name][2:4] == ("EURUSDm", 100.0) and s["InpTesterMode"] == e2e.BASE["InpTesterMode"]
    # P and G: the owner's whole preset, its own symbol lists, every engine on
    for name, pct, cap in (
        ("P0", "", "10"),
        ("P2", "EURUSD=2", "10"),
        ("P5", "EURUSD=5", "10"),
        ("G5", "EURUSD=2", "5"),
    ):
        p = v[name]
        assert (p["InpRiskPerTradeBySymbol"], p["InpMinLotMaxRiskPct"]) == (pct, cap)
        assert p["E1L_Symbols"] == PRESET["E1L_Symbols"] and p["E6_Symbols"] == "XAUUSD,BTCUSD"
        assert all(p[f"{e}_Enable"] == "true" for e in ("E1L", "E1U", "E2", "E3", "E5", "E6"))
        assert eu.VARIANTS[name][2:4] == ("XAUUSDm", 100.0)
    assert {k: x for k, x in v["P0"].items() if k not in e2e.BASE} == {
        k: x for k, x in PRESET.items() if k not in e2e.BASE
    }
    # Q: E6 alone on EURUSD as built, as the hours study ran the other engines (10,000 USD, 0.5%, limits opened)
    for name, when in (("Q1", "0"), ("Q2", "1")):
        q = v[name]
        assert (q["E6_Enable"], q["E6_Symbols"], q["E6_Hours"]) == ("true", "EURUSD", when)
        assert all(q[f"{e}_Enable"] == "false" for e in hours.SLOTS)
        assert (q["InpRiskPerTradePct"], q["InpMaxDailyLossPct"], q["InpMaxDrawdownPct"]) == ("0.5", "100", "100")
        assert q["InpRiskPerTradeBySymbol"] == "" and eu.VARIANTS[name][2:4] == ("EURUSDm", hours.DEPOSIT)
    # the check beside the study: the general risk at 2% on EURUSD alone, to hold against S2
    i2 = eu.inputs_of("I2", PRESET)
    same = {k: x for k, x in i2.items() if k not in ("InpRiskPerTradePct", "InpRiskPerTradeBySymbol")}
    assert same == {k: x for k, x in v["S2"].items() if k not in ("InpRiskPerTradePct", "InpRiskPerTradeBySymbol")}
    assert (i2["InpRiskPerTradePct"], i2["InpRiskPerTradeBySymbol"]) == ("2", "")
    assert eu.LEVERAGE == 2000 and eu.PERIODS == {"choose": hours.CHOOSE, "holdout": hours.HOLDOUT}


def test_every_changed_input_exists_in_the_ea_and_every_list_reads():
    from tools.mirror import risk as rk

    known = default_inputs()
    for _, _, _, _, changes in eu.VARIANTS.values():
        assert set(changes) <= set(known)
        limits = rk.RiskConfig(max_daily_loss_pct=20.0, max_drawdown_pct=60.0)  # the owner's preset
        assert rk.parse_risk_by_symbol(changes.get("InpRiskPerTradeBySymbol", ""), limits) == ""
        assert rk.risk_by_symbol_problem(limits) == ""
    assert set(eu.IDENTITY[2]) <= set(known)


def trades() -> pd.DataFrame:
    """Four trades from 100 USD: EURUSD 0.03 lots on a 10-pip stop (3% at risk) that wins; gold; EURUSD 0.05 lots
    on a 20-pip stop from 105 USD (9.5%) that is closed at -0.6R as a "stop"; EURUSD stopped at -1R."""
    return pd.DataFrame(
        {
            "base": ["EURUSD", "XAUUSD", "EURUSD", "EURUSD"],
            "volume": [0.03, 0.01, 0.05, 0.02],
            "open_price": [1.10000, 2000.0, 1.10000, 1.10000],
            "initial_sl": [1.09900, 1995.0, 1.10200, 1.09900],
            "equity_at_entry": [100.0, 106.0, 105.0, 99.0],
            "net": [6.0, -5.0, -6.0, -2.0],
            "r": [2.0, -1.0, -0.6, -1.0],
            "exit": ["tp", "sl", "sl", "sl"],
            "close_time_utc": [
                "2025.10.16 10:00:00",
                "2025.10.16 12:00:00",
                "2025.10.17 10:00:00",
                "2025.10.17 12:00:00",
            ],
        }
    )


def test_what_is_read_from_a_runs_journals():
    orders = pd.DataFrame(
        {
            "signal_id": ["A", "B", "B", "C"],
            "action": ["open", "check", "check", "open"],
            "retcode_name": ["DONE", "NO_MONEY", "NO_MONEY", "DONE"],
        }
    )
    decisions = pd.DataFrame(
        {
            "time_utc": ["2025.10.16 09:00:00"] * 4,
            "symbol": ["EURUSDm", "EURUSDm", "XAUUSDm", "EURUSDm"],
            "reason": [
                "signal E1L-1 blocked (risk): this trade's 5.00% risk does not fit today's loss limit: 3.20% left",
                "signal E2-2 blocked (risk): this trade's 5.00% risk does not fit today's loss limit: 1.00% left",
                "signal E6-3 blocked (risk): already traded XAUUSD today (4 of max 4)",
                "no signal",
            ],
        }
    )
    log = "CS\t0\t19:02:03.253\tTester\tinitial deposit 100.00 USD, leverage 1:2000\n"
    x = eu.extras(trades(), orders, decisions, log)
    assert (x["eurusd_trades"], x["eurusd_net"]) == (3, pytest.approx(-2.0))
    assert (x["lot_median"], x["lot_max"]) == (0.03, 0.05)
    assert x["real_risk_max"] == pytest.approx(0.05 * 20 * 10 / 105.0 * 100)  # 0.05 lots, 20 pips, of 105 USD
    assert x["no_money"] == 1  # one signal, asked twice
    assert x["closed_early"] == 1  # the "stop" at -0.6R: the broker closed it
    assert x["worst_day_pct"] == pytest.approx(((1 - 6 / 105) * (1 - 2 / 99) - 1) * 100)
    assert x["leverage"] == 2000 and x["last_trade"] == "2025-10-17"
    parsed = trades().assign(close_time_utc=e2e.to_time(trades()["close_time_utc"]))  # as hours.load hands them over
    assert eu.extras(parsed, orders, decisions, log)["worst_day_pct"] == pytest.approx(x["worst_day_pct"])
    assert list(x["eurusd_refused"].values()) == [2]  # the two EURUSD refusals are one reason; gold's is not counted
    empty = eu.extras(trades().iloc[:0], orders.iloc[:0], decisions.iloc[:0], "")
    assert (empty["eurusd_trades"], empty["no_money"], empty["leverage"], empty["worst_day_pct"]) == (0, 0, None, 0.0)


def test_two_runs_are_held_against_each_other_trade_by_trade(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for folder in (a, b):
        folder.mkdir()
        (folder / "health.json").write_text("{}")
        trades().assign(ticket=["1", "2", "3", "4"]).to_csv(folder / "trades.csv", index=False)
    assert eu.same_trades(a, b) is None
    trades().assign(ticket=["9", "8", "7", "6"]).to_csv(b / "trades.csv", index=False)
    assert eu.same_trades(a, b) is None  # the ticket is the tester's own number
    other = trades()
    other.loc[2, "volume"] = 0.04
    other.to_csv(b / "trades.csv", index=False)
    assert eu.same_trades(a, b) == "trade 3 differs"
    trades().iloc[:3].to_csv(b / "trades.csv", index=False)
    assert eu.same_trades(a, b) == "4 trades against 3"
    assert eu.same_trades(tmp_path / "x", tmp_path / "y") == "a run is missing"


def test_a_row_of_the_report():
    assert eu.account_row("S5", None).startswith("| S5: EURUSD only, EURUSD=5 | not run |")
    facts = {
        "trades": 4, "end": 93.0, "high": 106.0, "fall_pct": 12.3, "worst_day_pct": -7.6, "eurusd_trades": 3,
        "eurusd_net": -2.0, "lot_median": 0.03, "lot_max": 0.05, "real_risk_max": 9.52, "refused": 7, "no_money": 1,
        "closed_early": 1, "last_trade": "2025-10-17", "off": None,
    }  # fmt: skip
    assert eu.account_row("S5", facts) == (
        "| S5: EURUSD only, EURUSD=5 | 4 | 93.00 | 106.00 | 12% | -7.6% | 3, -2.00 | 0.03, 0.05 | 9.5% | 7 | 1 | 1 "
        "| 2025-10-17 | no |"
    )
    assert eu.ACCOUNT_HEAD.count("|") == eu.account_row("S5", facts).count("|")
