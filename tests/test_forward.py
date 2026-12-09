"""The forward-test report (tools/reports/forward.py, PRD 9.3): read from the EA's own journals, read-only."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from tools.reports import forward as fw

HEAD = (
    "kind,ticket,signal_id,engine,symbol,base,side,open_time_utc,close_time_utc,open_price,requested_price,"
    "close_price,initial_sl,sl,tp,volume,profit,commission,swap,net,r,mfe_r,mae_r,exit,spread_at_entry_pts,"
    "slippage_pts,equity_at_entry,risk_pct\n"
)


def row(kind, slot, base, opened, closed, net, r, exit_, equity, risk) -> str:
    return (
        f"{kind},1,{slot}-6B0E65E4-1,engine,{base}m,{base},buy,{opened},{closed},100.000,100.000,101.000,99.000,"
        f"99.000,101.000,0.01,{net},0.00,0.00,{net},{r},0,0,{exit_},10,0,{equity},{risk}\n"
    )


def journal(folder: Path) -> Path:
    folder.mkdir(parents=True)
    (folder / "trades.csv").write_text(
        HEAD
        + row("live", "E6", "BTCUSD", "2026.12.01 09:00:00", "2026.12.01 09:10:00", -10.0, -1.0, "sl", 100.0, 10.0)
        + row("live", "E6", "BTCUSD", "2026.12.02 09:00:00", "2026.12.02 09:10:00", -9.0, -1.0, "sl", 90.0, 10.0)
        + row("live", "E1U", "XAUUSD", "2026.12.02 14:30:00", "2026.12.02 15:00:00", 8.1, 1.0, "tp", 81.0, 10.0)
        + row("live", "E1U", "XAUUSD", "2026.12.02 15:30:00", "2026.12.02 23:59:00", -4.45, -0.5, "manual", 89.1, 10.0)
        + row("paper", "E2", "EURUSD", "2026.12.02 08:00:00", "2026.12.02 09:00:00", 5.0, 1.0, "tp", 100.0, 0.5)
    )
    (folder / "decisions.csv").write_text(
        "time_utc,engine,symbol,bar_utc,signal,reason,side,entry,sl,tp,expires_utc\n"
        "2026.12.01 08:00:00,,,,0,mode Off -> Auto,,,,,\n"
        "2026.12.01 09:40:00,overlap_scalper,XAUUSD,2026.12.01 09:35:00,1,signal E6-1 blocked (risk): size 0.0002 "
        "lots is below the minimum 0.01 and the minimum lot would risk 27.7% (cap 10%),buy,1,1,1,\n"
        "2026.12.02 10:35:00,overlap_scalper,XAUUSD,2026.12.02 10:30:00,1,signal E6-2 blocked (risk): size 0.0001 "
        "lots is below the minimum 0.01 and the minimum lot would risk 38.1% (cap 10%),buy,1,1,1,\n"
        "2026.12.02 11:00:00,overlap_scalper,BTCUSD,2026.12.02 10:55:00,1,signal E6-3 blocked (risk): this trade's "
        "9.90% risk does not fit today's loss limit: 0.00% left of 20%,buy,1,1,1,\n"
        "2026.12.02 17:33:10,,,,0,mode Auto -> Off: daily loss 20.04% >= limit 20%,,,,,\n"
    )
    return folder


def backtest(root: Path, r: list[float]) -> None:
    folder = root / "select" / "e1u-xauusd-now"
    folder.mkdir(parents=True)
    rows = [
        row("live", "E1U", "XAUUSD", "2024.01.02 14:30:00", "2024.01.02 15:00:00", x * 50.0, x, "tp", 10000.0, 0.5)
        for x in r
    ]
    (folder / "trades.csv").write_text(HEAD + "".join(rows))


def test_the_report_reads_the_journals_of_one_account(tmp_path):
    folder = journal(tmp_path / "Neke" / "12345678")
    backtest(tmp_path / "hours", [1.0, -1.0, 1.0, -1.0, 0.5, -0.5] * 20)
    trades = fw.load(folder, "live", None)
    assert len(trades) == 4 and sorted(trades["slot"].unique()) == ["E1U", "E6"]  # the paper trade is not live
    decisions = pd.read_csv(folder / "decisions.csv", usecols=["time_utc", "reason"], dtype=str)
    now = datetime(2026, 12, 3, 6, 0, tzinfo=UTC)
    text = fw.report("12345678", trades, decisions, None, "live", tmp_path / "hours", now)
    assert "**4 trades** from 2026-12-01 to 2026-12-02" in text and "25% won" in text
    assert "| E1U XAUUSD | 2 | 50% | 1.82 | +0.50 | +3.65 | +0.25 |" in text and "a trade: inside" in text
    assert "| E6 BTCUSD | 2 | 0% | 0.00 | -2.00 | -19.00 | -1.00 | no backtest journal for this pair |" in text
    assert "Closed by hand: 1 of 4" in text and "needs 8 weeks" in text
    # the worst day as the EA counts one: 1 Dec lost 10%; 2 Dec 0.9 * 1.1 * 0.95 - 1 = -5.9%
    assert "Worst day: 2026-12-01 (-10.0%)" in text
    # one reason is one line, whatever its numbers
    assert "| 2 | risk: size N lots is below the minimum N and the minimum lot would risk N% (" in text
    assert "| 1 | risk: this trade's N% risk does not fit today's loss limit: N% left of N% |" in text
    assert "- 2026.12.02 17:33 Auto -> Off: daily loss 20.04% >= limit 20%" in text
    assert "places or changes an order" in text


def test_since_leaves_out_what_came_before(tmp_path):
    folder = journal(tmp_path / "Neke" / "12345678")
    since = pd.Timestamp("2026-12-02", tz="UTC")
    trades = fw.load(folder, "live", since)
    assert len(trades) == 3 and trades["open_time_utc"].min() >= since
    decisions = pd.read_csv(folder / "decisions.csv", usecols=["time_utc", "reason"], dtype=str)
    counts, offs = fw.refusals(decisions, since)
    assert sum(counts.values()) == 2 and len(offs) == 1
    text = fw.report("12345678", trades.iloc[0:0], decisions.iloc[0:0], since, "live", tmp_path / "hours")
    assert "No trade yet in this period." in text and "opened from 2026-12-02" in text
    assert text.count("None.") == 2


def test_the_pieces():
    assert fw.slot_of("E1U-6AFF0338-2") == "E1U" and fw.slot_of("E6-6B0E65E4-22") == "E6"
    assert fw.backtest_r("E9", "NOPE", Path("/nonexistent")).empty
    t = pd.DataFrame(
        {
            "net": [10.0, 5.0],
            "equity_at_entry": [100.0, 110.0],
            "close_time_utc": pd.to_datetime(["2026-12-01 10:00", "2026-12-02 10:00"], utc=True),
        }
    )
    assert fw.worst_day(t) == ("", 0.0)  # no losing day
    t["net"] = [-10.0, -22.0]
    day, pct = fw.worst_day(t)
    assert day == "2026-12-02" and pct == pytest.approx(-20.0)


def test_the_command_reads_a_folder_and_writes_only_its_report(tmp_path, monkeypatch, capsys):
    folder = journal(tmp_path / "Neke" / "12345678")
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    monkeypatch.setattr(fw, "OUT", tmp_path / "out")
    assert fw.main(["--files", str(folder), "--since", "2026-12-02"]) == 0
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before  # the journals are untouched
    written = list((tmp_path / "out").iterdir())
    assert len(written) == 1 and written[0].name.endswith("-12345678.md")
    assert "**3 trades**" in capsys.readouterr().out
    assert fw.main(["--files", str(tmp_path / "nothing")]) == 1
