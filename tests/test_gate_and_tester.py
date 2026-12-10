"""PRD 9.2 and 9.3: the walk-forward windows, the files a tester run is started with, and the gate table
computed from the EA's trades journal."""

from __future__ import annotations

import math
from datetime import date

import pandas as pd
import pytest

from tools.reports import gate as g
from tools.tester import plan
from tools.tester.run import main as run_main
from tools.tester.run import read_set

HEADER = (
    "kind,ticket,signal_id,engine,symbol,base,side,open_time_utc,close_time_utc,open_price,requested_price,"
    "close_price,initial_sl,sl,tp,volume,profit,commission,swap,net,r,mfe_r,mae_r,exit,spread_at_entry_pts,"
    "slippage_pts,equity_at_entry,risk_pct"
)


def journal(
    tmp_path,
    results: list[float],
    kind: str = "live",
    spread: float = 150.0,
    days_apart: float = 1.0,
    name: str = "trades.csv",
):
    """A trades.csv as the EA writes it: a 10.000 stop on gold, one trade a day, `results` in R."""
    rows = [HEADER]
    t0 = pd.Timestamp("2025-01-06 14:05", tz="UTC")
    for i, r in enumerate(results):
        opened = t0 + pd.Timedelta(days=days_apart * i)
        closed = opened + pd.Timedelta(hours=2)
        net = "" if kind == "paper" else f"{r * 50:.2f}"
        money = ",,,," if kind == "paper" else f"{r * 50:.2f},0.00,0.00,{net},"
        rows.append(
            f"{kind},{1000 + i},E1U-1-{i},range_breakout_us,XAUUSDm,XAUUSD,buy,"
            f"{opened:%Y.%m.%d %H:%M:%S},{closed:%Y.%m.%d %H:%M:%S},2650.000,2650.000,{2650 + 10 * r:.3f},"
            f"2640.000,2640.000,2670.000,0.05,{money}{r:.3f},1.000,0.500,tp,{spread},0.0,10000.00,0.5"
        )
    path = tmp_path / name
    path.write_text("\n".join(rows) + "\n")
    return path


def test_walk_forward_windows_roll_by_three_months_and_stop_before_the_holdout():
    windows, holdout = plan.walk_forward_windows(date(2023, 1, 2), date(2026, 10, 19))
    assert holdout == (date(2025, 10, 1), date(2026, 10, 1))
    assert windows[0] == plan.Window(date(2023, 2, 1), date(2024, 2, 1), date(2024, 2, 1), date(2024, 5, 1))
    assert all(w.test_to <= holdout[0] for w in windows) and windows[-1].test_to == date(2025, 8, 1)
    for a, b in zip(windows, windows[1:], strict=False):
        assert b.optimise_from == plan.add_months(a.optimise_from, 3) and b.test_from == a.test_to
    assert plan.walk_forward_windows(date(2025, 1, 1), date(2026, 1, 1))[0] == []  # too little data


def test_a_tester_run_is_described_by_an_ini_and_a_set_file(tmp_path):
    ini = plan.tester_ini("XAUUSDm", "M5", date(2025, 1, 1), date(2025, 4, 1), "neke-x.set", "neke-x")
    assert "Expert=Neke\\NeketraderEA.ex5" in ini and "Model=4" in ini  # every tick based on real ticks
    assert "FromDate=2025.01.01" in ini and "ToDate=2025.04.01" in ini and "ShutdownTerminal=1" in ini
    plan.write_set_file(
        tmp_path / "a.set",
        {"E1U_Enable": True, "InpRiskPerTradePct": 0.5, "E1U_RR": 2.0},
        ranges={"E1U_RR": (1.0, 0.5, 3.0)},
    )
    assert (tmp_path / "a.set").read_bytes()[:2] == b"\xff\xfe"
    assert read_set(tmp_path / "a.set") == {"E1U_Enable": "true", "InpRiskPerTradePct": "0.5", "E1U_RR": "2.0"}
    assert "E1U_RR=2.0||1.0||0.5||3.0||Y" in plan.set_file_text({"E1U_RR": 2.0}, {"E1U_RR": (1.0, 0.5, 3.0)})


def test_the_testers_leverage_is_asked_for_and_read_back():
    """PRD 16 B52: a study may ask for the account's own leverage (every run before it had 1:100), and what the
    tester really used is read from the agent's own line, not taken on trust."""
    from tools.tester import e2e

    args = ("EURUSDm", "M5", date(2025, 1, 1), date(2025, 4, 1), "neke-x.set", "neke-x")
    # written as a ratio: the tester ignores a bare number (a run asked for 2000 that way had 1:100)
    assert "Leverage=1:100\r\n" in plan.tester_ini(*args)
    assert "Leverage=1:2000\r\n" in plan.tester_ini(*args, leverage=2000)
    log = "CS\t0\t19:02:03.253\tTester\tinitial deposit 100.00 USD, leverage 1:2000\nCS\t0\t19:02:03\tTester\tok"
    assert e2e.leverage_of(log) == 2000
    assert e2e.leverage_of("CS\t0\tTester\tinitial deposit 10000.00 USD, leverage 1:100") == 100
    assert e2e.leverage_of("no such line") is None


def test_a_run_that_crosses_midnight_keeps_both_of_its_log_files(tmp_path):
    from tools.tester import e2e

    first, second = tmp_path / "20261203.log", tmp_path / "20261204.log"
    first.write_bytes("\ufeffCS\t0\t23:59:59\tTester\tlogin 477453989 ok\r\n".encode("utf-16-le"))
    second.write_bytes("\ufeffCS\t0\t00:00:01\tTester\tthread finished\r\n".encode("utf-16-le"))
    text = e2e.joined_logs(sorted([second, first]))
    assert text.index("23:59:59") < text.index("thread finished") and "477453989" not in text and "<n>" in text
    assert e2e.joined_logs([]) == ""


def test_a_dry_run_writes_the_files_and_starts_nothing(tmp_path):
    out = tmp_path / "e1u"
    assert (
        run_main(
            [
                "--symbol",
                "XAUUSDm",
                "--from",
                "2025-01-01",
                "--to",
                "2025-02-01",
                "--input",
                "E1U_Enable=true",
                "--out",
                str(out),
                "--dry-run",
            ]
        )
        == 0
    )
    assert "Symbol=XAUUSDm" in (out / "tester.ini").read_text()
    assert read_set(out / "neke-e1u.set") == {"E1U_Enable": "true"}


def test_the_shipped_preset_keeps_every_engine_switched_off():
    """PRD principle 8: nothing ships switched on that has not passed the gate. Today none has."""
    from pathlib import Path

    preset = read_set(Path(__file__).resolve().parents[1] / "mql5" / "Presets" / "Neke" / "exness-standard.set")
    assert preset["E1L_Enable"] == "false" and preset["E1U_Enable"] == "false" and preset["E2_Enable"] == "false"
    assert preset["InpRiskPerTradePct"] == "0.5" and preset["InpMaxDailyLossPct"] == "2.0"
    assert preset["InpMaxSpreadPoints"] == "XAUUSD=300,EURUSD=15,GBPUSD=18,USDJPY=17,BTCUSD=7704,USTEC=500,US500=160"
    assert preset["InpSymbolMap"].startswith("XAUUSD=XAUUSDm,") and "BTCUSD=BTCUSDm" in preset["InpSymbolMap"]
    engines = ("E1L", "E1U", "E2", "E3", "E5", "E6", "E7", "E8")
    assert all(preset[f"{e}_Enable"] == "false" for e in engines)  # E7 and E8 too (PRD 16 B55)
    symbols = [s for e in engines for s in preset[f"{e}_Symbols"].split(",")]
    assert {s for s in symbols if s.startswith(("BTC", "ETH", "LTC", "XRP"))} == {"BTCUSD"}  # the one crypto pair
    assert len(symbols) <= 24  # NK_MAX_PAIRS: every engine enabled still starts
    management = [
        k
        for k in preset
        if any(k.endswith(s) for s in ("BreakevenAtR", "TrailAtrMult", "PartialTpR", "StaleAfterBars"))
    ]
    assert len(management) == 24 and all(float(preset[k]) == 0 for k in management)  # optional exits default off


def test_gate_numbers():
    r = pd.Series([2.0, -1.0, 2.0, -1.0, -1.0, 2.0])
    assert g.profit_factor(r) == pytest.approx(2.0)
    assert g.profit_factor(pd.Series([1.0, 2.0])) == math.inf and g.profit_factor(pd.Series([-1.0])) == 0.0
    assert g.t_statistic(r) == pytest.approx(r.mean() / (r.std(ddof=1) / math.sqrt(6)))
    assert g.t_statistic(pd.Series([1.0])) == 0.0
    # three losses in a row at 0.5% risk: 1 - 0.995^3
    assert g.max_drawdown_pct(pd.Series([2.0, -1.0, -1.0, -1.0, 2.0])) == pytest.approx((1 - 0.995**3) * 100)


def test_a_strong_journal_passes_every_measured_row_and_a_weak_one_fails(tmp_path):
    strong = g.load_trades(journal(tmp_path, [2.0, -1.0] * 80))
    rows = g.gate(strong, holdout=g.load_trades(journal(tmp_path, [2.0, -1.0] * 20, name="h.csv")))
    by = {r.check.split(",")[0].split(" at ")[0]: r for r in rows}
    assert by["Walk-forward profit factor"].passed and by["Walk-forward trades"].passed
    assert by["t-statistic of the average R"].passed and by["Maximum drawdown"].passed and by["Holdout year"].passed
    assert by["Demo forward test"].passed is None and not g.passed(rows)  # the forward test is still open
    assert "ships switched off" in g.markdown("x", rows)

    weak = g.load_trades(journal(tmp_path, [1.0, -1.0] * 30, name="w.csv"))
    rows = g.gate(weak)
    assert [r.passed for r in rows[:3]] == [False, False, False] and rows[5].passed is None


def test_a_wider_spread_is_paid_in_r_of_the_trades_own_stop(tmp_path):
    trades = g.load_trades(journal(tmp_path, [1.0, -1.0], spread=200.0))
    # half of a 200-point (0.200) spread again, on a 10.000 stop: 0.01R per trade
    assert g.stressed_r(trades).tolist() == pytest.approx([0.99, -1.01])
    thin = g.load_trades(journal(tmp_path, [0.005] * 150, spread=200.0, name="t.csv"))
    assert not next(r for r in g.gate(thin) if "spread" in r.check).passed  # the edge is smaller than the cost


def test_the_forward_test_must_run_eight_weeks_and_stay_inside_the_backtests_range(tmp_path):
    backtest = g.load_trades(journal(tmp_path, [2.0, -1.0] * 80))
    like_it = g.load_trades(journal(tmp_path, [2.0, -1.0] * 30, name="f1.csv"))
    short = g.load_trades(journal(tmp_path, [2.0, -1.0] * 10, name="f2.csv"))
    unlike = g.load_trades(journal(tmp_path, [-1.0] * 60, name="f3.csv"))
    paper = g.load_trades(journal(tmp_path, [2.0, -1.0] * 30, kind="paper", name="f4.csv"), "paper")
    assert g.gate(backtest, backtest, like_it)[-1].passed
    assert not g.gate(backtest, backtest, short)[-1].passed  # under eight weeks
    assert not g.gate(backtest, backtest, unlike)[-1].passed  # outside the range
    assert g.gate(backtest, backtest, paper)[-1].passed  # a Watch-mode forward test counts in R
    assert g.passed(g.gate(backtest, backtest, like_it))


def test_the_command_prints_the_table(tmp_path, capsys):
    wf = journal(tmp_path, [2.0, -1.0] * 80)
    assert g.main(["--walk-forward", str(wf), "--title", "US-open range breakout, XAUUSD M5"]) == 0
    out = capsys.readouterr().out
    assert "### US-open range breakout, XAUUSD M5" in out and "| Walk-forward trades | >= 100 | 160 | pass |" in out


def test_the_walk_forward_plan_names_every_step_and_never_optimises_on_the_holdout(tmp_path):
    from tools.tester import walkforward as wf

    lines = wf.plan("E1U", "XAUUSDm", date(2023, 1, 2), date(2026, 10, 19), tmp_path)
    text = "\n".join(lines)
    assert "6 windows; holdout 2025-10-01 to 2026-10-01" in lines[0]
    assert text.count("Optimise ") == 6 and text.count("tools.tester.run") == 7 and "tools.reports.gate" in text
    assert "Optimise 2024-08-01 to 2025-08-01" not in text and "Test 2025-05-01 to 2025-08-01" in text
    optimise = read_set(tmp_path / "e1u-wf1-optimise.set")
    assert optimise["E1U_Enable"] == "true" and optimise["E1L_Enable"] == "false" and optimise["E1U_RR"] == "2.0"
    raw = (tmp_path / "e1u-wf1-optimise.set").read_bytes().decode("utf-16")
    assert "E1U_RR=2.0||1.5||0.5||3.0||Y" in raw
    # every range names an input the EA really has
    known = set(default_inputs_names())
    assert all(name in known for ranges in wf.RANGES.values() for name in ranges)
    assert (
        wf.main(
            [
                "--engine",
                "E2",
                "--symbol",
                "XAUUSDm",
                "--from",
                "2023-01-02",
                "--to",
                "2026-10-19",
                "--out",
                str(tmp_path / "e2"),
            ]
        )
        == 0
    )


def default_inputs_names():
    from tools.presets import default_inputs

    return default_inputs().keys()


def test_the_end_to_end_audit_reads_each_pairs_own_entry_window():
    """The audit's window rule is the reference's: breakouts (range end, entry end], zone engines [start, end),
    on the bar's close; a pair in the built-in table uses its own window (GBPUSD order block: 12:00-17:00 UTC)."""
    from tools.tester import e2e

    by_name = {s.name: s for s in e2e.SCENARIOS}
    assert e2e.entry_window(by_name["e2-auto"], "E2", "XAUUSD") == ("UTC", 7 * 60, 12 * 60)
    assert e2e.entry_window(by_name["forex-zones"], "E2", "GBPUSD") == ("UTC", 12 * 60, 17 * 60)
    assert e2e.entry_window(by_name["forex-london"], "E1L", "USDJPY") == ("UTC", 7 * 60, 9 * 60)
    assert e2e.entry_window(by_name["e1l-auto"], "E1L", "XAUUSD") == ("Europe/London", 8 * 60, 9 * 60)
    assert e2e.entry_window(by_name["btc-weekend"], "E1U", "BTCUSD") == ("UTC", 14 * 60, 17 * 60)

    def utc(text):
        return pd.Timestamp(text, tz="UTC")

    zone = ("UTC", 7 * 60, 12 * 60)
    assert e2e.opened_in_window(utc("2025-02-07 07:00"), "E2", zone)  # the bar closing at 07:00 is in
    assert not e2e.opened_in_window(utc("2025-02-07 06:59"), "E2", zone)
    assert not e2e.opened_in_window(utc("2025-02-07 12:02"), "E2", zone)
    breakout = ("UTC", 14 * 60, 16 * 60 + 30)
    assert not e2e.opened_in_window(utc("2025-02-07 14:00"), "E1U", breakout)  # that bar belongs to the range
    assert e2e.opened_in_window(utc("2025-02-07 14:05"), "E1U", breakout)
    assert e2e.opened_in_window(utc("2025-02-07 16:31"), "E1U", breakout)  # sent a minute after the 16:30 close
    london = ("Europe/London", 8 * 60, 9 * 60)
    assert e2e.opened_in_window(utc("2025-07-01 07:15"), "E1L", london)  # 08:15 in London in summer
    assert not e2e.opened_in_window(utc("2025-01-07 07:15"), "E1L", london)  # 07:15 in London in winter


def test_the_worst_day_is_counted_as_the_ea_counts_a_day():
    """PRD 16 B46's scenario is judged on it: each trade a % of the equity it was sized on, compounded over the UTC
    day it closed on."""
    from tools.tester import e2e

    when = ["2026.06.01 14:00:00", "2026.06.01 23:59:59", "2026.06.02 00:00:00", "2026.06.03 10:00:00"]
    trades = pd.DataFrame(
        {
            "close_time_utc": when,
            "net": ["-10.0", "-9.0", "-5.0", "8.0"],
            "equity_at_entry": ["100.0", "90.0", "81.0", "76.0"],
        }
    )
    assert e2e.worst_day_pct(trades) == pytest.approx(-19.0)  # 0.9 * 0.9 - 1
    assert e2e.worst_day_pct(trades.iloc[3:]) == 0.0 and e2e.worst_day_pct(trades.iloc[0:0]) == 0.0
    within = next(s for s in e2e.SCENARIOS if s.name == "e1u-small-within")
    assert within.inputs["InpEntryWithinLossLimits"] == "true" and within.deposit == 100.0
    assert float(within.inputs["InpMinLotMaxRiskPct"]) < float(within.inputs["InpMaxDailyLossPct"]) == 20.0
    assert within.expect["day_loss_max"] == 20.0 and "does not fit today's loss limit" in within.expect["blocked"]
