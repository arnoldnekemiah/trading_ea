"""The Strategy Tester runs of engine E6 (tools/tester/scalper.py): only E6 on, the one EA, no licence lines, both
Hours modes, and the checks of its own rules on the trade journal. No MetaTrader needed."""

from __future__ import annotations

import pandas as pd
import pytest

from tools.presets import NOT_IN_PRESETS
from tools.tester import e2e, hours, scalper


def test_the_standard_run_switches_on_e6_only_in_the_one_ea():
    v = scalper.inputs_of("standard")
    assert v["E6_Enable"] == "true" and v["E6_Symbols"] == "XAUUSD,BTCUSD"  # the EA's default (PRD 16 B35)
    assert v["E6_Hours"] == "0" and scalper.inputs_of("standard", "XAUUSD", "overlap")["E6_Hours"] == "1"  # B37
    assert scalper.inputs_of("standard", "BTCUSD")["E6_Symbols"] == "BTCUSD"
    assert scalper.chart_of("BTCUSD") == "BTCUSDm" and scalper.chart_of("XAUUSD,BTCUSD") == "XAUUSDm"
    assert {h for *_, h in scalper.RUNS.values()} == {"always", "overlap"}
    assert all(v[f"{slot}_Enable"] == "false" for slot in hours.SLOTS)
    assert v["InpTesterMode"] == e2e.BASE["InpTesterMode"] and float(v["InpRiskPerTradePct"]) == 0.5
    assert scalper.EXPERT == "Neke\\NeketraderEA.ex5" and scalper.EA.name == "NeketraderEA.ex5"
    assert scalper.ACCOUNTS["standard"][1] == 10_000.0 and scalper.ACCOUNTS["owner"][1] == 100.0


@pytest.mark.skipif(not hours.OWNER_PRESET.exists(), reason="the owner's saved preset is on the owner's computer only")
def test_the_owner_run_leaves_the_licence_out():
    v = scalper.inputs_of("owner")
    assert not set(v) & set(NOT_IN_PRESETS)
    assert v["E6_Enable"] == "true" and all(v[f"{slot}_Enable"] == "false" for slot in hours.SLOTS)


def journal(rows: list[tuple[str, str]]) -> pd.DataFrame:
    t = pd.DataFrame(rows, columns=["open_time_utc", "close_time_utc"])
    for k in t:
        t[k] = pd.to_datetime(t[k], utc=True)
    t["engine"] = "overlap_scalper"
    t["r"] = 0.5
    return t


def test_the_rule_checks_pass_good_trades_and_name_bad_ones():
    winter_ok = ("2025-01-15 13:05:03", "2025-01-15 13:50:00")  # London = UTC in winter
    summer_ok = ("2025-07-15 12:05:03", "2025-07-15 13:05:03")  # 13:05 BST, out after 60 minutes
    assert scalper.rule_problems(journal([winter_ok, summer_ok])) == []
    early = ("2025-01-15 12:59:00", "2025-01-15 13:10:00")
    late_exit = ("2025-01-15 15:40:00", "2025-01-15 16:05:00")
    summer_after = ("2025-07-15 15:10:00", "2025-07-15 15:20:00")  # 16:10 BST: after the entry window
    problems = scalper.rule_problems(journal([early, late_exit, summer_after]))
    assert any("outside 13:00-15:45 London" in p for p in problems)
    assert any("still open after 16:00 London" in p for p in problems)
    five = journal([(f"2025-01-15 13:{m:02d}:00", f"2025-01-15 13:{m + 4:02d}:00") for m in (5, 15, 25, 35, 45)])
    assert any("more than 4 trades" in p for p in scalper.rule_problems(five))
    # the count is per symbol: 4 on gold and 4 on BTCUSD the same day is allowed
    eight = journal([(f"2025-01-15 13:{m:02d}:00", f"2025-01-15 13:{m + 4:02d}:00") for m in (5, 15, 25, 35)] * 2)
    eight["base"] = ["XAUUSD"] * 4 + ["BTCUSD"] * 4
    assert scalper.rule_problems(eight) == []
    eight.loc[0, "base"] = "BTCUSD"
    assert any("more than 4 trades on a symbol" in p for p in scalper.rule_problems(eight))
    saturday = journal([("2025-01-18 13:05:03", "2025-01-18 13:50:00")])  # BTCUSD trades, the overlap does not
    assert any("on a weekend" in p for p in scalper.rule_problems(saturday))
    other = journal([winter_ok])
    other["engine"] = "range_breakout_us"
    assert any("other engines" in p for p in scalper.rule_problems(other))


def test_the_shared_run_puts_e1u_next_to_e6_and_finds_a_crossed_count():
    v = scalper.shared_inputs()
    assert v["E6_Enable"] == "true" and v["E1U_Enable"] == "true" and v["E1U_Symbols"] == "XAUUSD"
    assert all(v[f"{slot}_Enable"] == "false" for slot in ("E1L", "E2", "E3", "E5"))
    trades = journal([("2025-01-15 13:05:03", "2025-01-15 13:50:00"), ("2025-01-15 14:05:03", "2025-01-15 15:00:00")])
    trades.loc[1, "engine"] = "range_breakout_us"
    clean = pd.DataFrame({"engine": ["range_breakout_us"], "reason": ["open trades on XAUUSD >= max 1"]})
    facts, problems = scalper.shared_problems(trades, clean)
    assert facts == {"e6": 1, "e1u": 1, "both_days": 1, "crossed": 0} and problems == []
    crossed = pd.DataFrame(
        {"engine": ["range_breakout_us"], "reason": ["already traded XAUUSD today (by E6 Overlap scalper)"]}
    )
    _, problems = scalper.shared_problems(trades, crossed)
    assert any("other engine's daily count" in p for p in problems)


def test_the_full_run_reads_the_pair_count_from_the_start_line():
    line = "2025.10.16 00:00:00   Neketrader EA 0.9.1 started: mode Auto, 17 engine-symbol pair(s), account <n> (demo)"
    assert scalper.started_pairs(line) == 17 and scalper.started_pairs("nothing") is None
    trades = journal([("2025-01-15 13:05:03", "2025-01-15 13:50:00")])
    facts, problems = scalper.full_problems(line, trades)
    assert facts["pairs"] == 17 and problems == []
    _, problems = scalper.full_problems("too many engine-symbol pairs (the limit is 16)", trades)
    assert any("not 17" in p for p in problems) and any("too many" in p for p in problems)


@pytest.mark.skipif(not hours.OWNER_PRESET.exists(), reason="the owner's saved preset is on the owner's computer only")
def test_the_full_run_is_the_owners_preset_with_e6_on_both_symbols():
    v = scalper.full_inputs()
    assert not set(v) & set(NOT_IN_PRESETS)
    on = [s for s in (*hours.SLOTS, "E6") if v.get(f"{s}_Enable") == "true"]
    pairs = sum(len([x for x in v[f"{s}_Symbols"].split(",") if x.strip()]) for s in on)
    assert v["E6_Symbols"] == "XAUUSD,BTCUSD" and pairs == scalper.FULL_PAIRS


def test_with_hours_always_only_the_hold_and_the_daily_count_are_checked():
    saturday_night = journal([("2025-01-18 23:05:00", "2025-01-19 00:04:00")])  # BTCUSD, any hour, any day
    assert scalper.rule_problems(saturday_night, hours="always") == []
    assert scalper.rule_problems(saturday_night, hours="overlap")  # outside the overlap
    long = journal([("2025-01-15 03:00:00", "2025-01-15 04:10:00")])
    assert any("held over 60 minutes" in p for p in scalper.rule_problems(long, hours="always"))
