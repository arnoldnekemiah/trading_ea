"""End-to-end tests of the EA in MetaTrader 5's Strategy Tester (PRD 9.2, Phases 4 and 5).

    python -m tools.tester.e2e                    # every scenario
    python -m tools.tester.e2e --only e1u-auto    # one scenario (repeatable)
    python -m tools.tester.e2e --list

Each scenario is one tester run of the compiled EA in the lab terminal (scripts/lab_terminal.sh: a separate,
portable MetaTrader 5 with algorithmic trading off on live charts). The tester trades a simulated account on the
broker's own history. After each run the EA's journals (orders.csv, trades.csv, decisions.csv), the tester agent's
log and the report are collected into out/e2e/<scenario>/ and audited:

  - every order the EA opened carries a stop loss and a take profit on the correct side of its fill (principle 1);
  - every trade opened inside its engine's entry window, at most one per symbol per day and one open at a time
    (EA-FR-19, EA-FR-21), and closed by stop, target, its time exit or a management rule (labels of EA-FR-35);
  - each trade's R matches its prices, and its money result matches profit + commission + swap;
  - the simulated restarts rebuilt the same book (no "SIMULATED RESTART MISMATCH");
  - the scenario's own expectation (a loss limit switching the EA off, a small account refusing, ...).

out/e2e/summary.md collects the results. Nothing here places an order on a broker account.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from tools.pairs import resolve
from tools.presets import ROOT, default_inputs
from tools.tester.plan import MODEL_OHLC_M1, MODEL_REAL_TICKS, tester_ini, write_set_file
from tools.tester.run import read_set

LAB = ROOT / "build" / "lab"
OUT = ROOT / "out" / "e2e"
PRESET = ROOT / "mql5" / "Presets" / "Neke" / "exness-standard.set"
WINE_USERS = Path.home() / "Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/users"
NEWS_SOURCE = Path.home() / "Documents/projects/trading_bot/research/data/news/history.csv"

LABELS = {"sl", "tp", "be", "trail", "time", "stale", "manual", "group_tp", "group_sl"}
# the engine names the EA writes -> their input slot
SLOT_OF = {
    "range_breakout_london": "E1L",
    "range_breakout_us": "E1U",
    "order_block": "E2",
    "supply_demand": "E3",
    "volume_profile": "E5",
}
BREAKOUT_SLOTS = {"E1L", "E1U"}
CLOCKS = {"0": "UTC", "1": "Europe/London", "2": "America/New_York"}  # ENUM_NK_TZ


@dataclass
class Scenario:
    name: str
    purpose: str
    inputs: dict
    date_from: date
    date_to: date
    model: int = MODEL_OHLC_M1
    deposit: float = 10_000.0
    expect: dict = field(default_factory=dict)
    news: str = "history"  # "history": the recorded calendar; "us-open": a USD event at 14:15 UTC every weekday
    symbol: str = "XAUUSDm"


BASE = {
    "InpTesterServerUtcOffsetHours": "0",
    "InpTesterServerDst": "0",
    "InpTesterMode": "3",
    "InpTesterJournal": "true",
    "InpDevRestartMinutes": "0",
    "InpShowPanel": "false",
    "InpPushNotifications": "false",
    "InpTerminalAlerts": "false",
    # the recorded runs had no group exits (PRD 16 B39 switched them on by default); a scenario that tests them
    # switches them on itself
    "InpGroupExits": "false",
    "E1L_Symbols": "XAUUSD",
    "E1U_Symbols": "XAUUSD",
    "E2_Symbols": "XAUUSD",
    "E3_Symbols": "XAUUSD",
    "E5_Symbols": "USDJPY",
}

# The counts every run from the standard preset was made with, before PRD 16 B40 changed the EA's defaults to 6
# open a symbol, 6 in all, 6 a day and an open-risk cap of 2%. The tester tools pin them, so that each recorded
# check keeps meaning what its document says; a scenario that tests several positions a symbol sets its own.
STANDARD_COUNTS = {
    "InpMaxOpenTradesTotal": "4",
    "InpMaxOpenTradesPerSymbol": "1",
    "InpMaxTradesPerSymbolPerDay": "1",
    "InpMaxOpenRiskPct": "0.0",
}


def standard_preset() -> dict:
    """The shipped standard preset as the tester tools run it: with the counts of STANDARD_COUNTS."""
    inputs = read_set(PRESET) if PRESET.exists() else {k: str(v) for k, v in default_inputs().items()}
    inputs.update(STANDARD_COUNTS)
    return inputs


SCENARIOS = [
    Scenario(
        "e1u-auto",
        "US-open breakout in Auto over 22 months, news blackout from a CSV, a simulated restart every 4 hours",
        {"E1U_Enable": "true", "InpDevRestartMinutes": "240"},
        date(2025, 1, 1),
        date(2026, 11, 1),
        expect={"min_trades": 100},
    ),
    Scenario(
        "e1u-watch",
        "the same in Watch: paper trades only, no order",
        {"E1U_Enable": "true", "InpTesterMode": "1"},
        date(2025, 1, 1),
        date(2026, 11, 1),
        expect={"paper_only": True, "min_trades": 100},
    ),
    Scenario(
        "e1l-auto",
        "London-open breakout in Auto over 34 months",
        {"E1L_Enable": "true"},
        date(2024, 1, 1),
        date(2026, 11, 1),
        expect={"min_trades": 10},
    ),
    Scenario(
        "e2-auto",
        "order block in Auto over 34 months",
        {"E2_Enable": "true"},
        date(2024, 1, 1),
        date(2026, 11, 1),
        expect={"min_trades": 20},
    ),
    Scenario(
        "all-engines",
        "all three engines at once: one trade per pair per day shared by the engines",
        {"E1U_Enable": "true", "E1L_Enable": "true", "E2_Enable": "true"},
        date(2025, 1, 1),
        date(2026, 11, 1),
        expect={"min_trades": 100, "engines": 3},
    ),
    Scenario(
        "e1u-managed",
        "every optional exit on: break-even, trailing, partial take-profit, stale exit",
        {
            "E1U_Enable": "true",
            "E1U_BreakevenAtR": "1.0",
            "E1U_TrailAtrMult": "1.5",
            "E1U_TrailAfterR": "1.5",
            "E1U_PartialTpR": "1.0",
            "E1U_PartialFraction": "0.5",
            "E1U_StaleAfterBars": "6",
            "E1U_StaleMinR": "0.2",
            "InpDevRestartMinutes": "240",
        },
        date(2025, 1, 1),
        date(2026, 11, 1),
        expect={"modifies": True, "partials": True, "labels": {"be", "trail", "stale"}},
    ),
    Scenario(
        "e1u-small-refused",
        "a 100 USD account: the minimum lot risks more than 0.5%, so every entry is refused",
        {"E1U_Enable": "true"},
        date(2026, 6, 1),
        date(2026, 11, 1),
        deposit=100.0,
        expect={"max_trades": 0, "blocked": "below the minimum"},
    ),
    Scenario(
        "e1u-small-minlot",
        "the same account allowing the minimum lot up to 50% risk, loss limits opened up: sizing only",
        {"E1U_Enable": "true", "InpMinLotMaxRiskPct": "50", "InpMaxDailyLossPct": "100", "InpMaxDrawdownPct": "100"},
        date(2026, 6, 1),
        date(2026, 11, 1),
        deposit=100.0,
        expect={"min_trades": 5, "volume": 0.01},
    ),
    Scenario(
        "e1u-small-limits",
        "the same with the default limits: the minimum lot risks ~12%, so a 2% floating loss switches the EA Off",
        {"E1U_Enable": "true", "InpMinLotMaxRiskPct": "50"},
        date(2026, 6, 1),
        date(2026, 11, 1),
        deposit=100.0,
        expect={"forced_off": "daily loss", "stops_after_off": True},
    ),
    Scenario(
        "e1u-loss-limit",
        "a daily loss limit of 0.4%: the first day whose loss reaches it switches the EA Off for good",
        {"E1U_Enable": "true", "InpMaxDailyLossPct": "0.4"},
        date(2025, 1, 1),
        date(2025, 7, 1),
        expect={"forced_off": "daily loss", "stops_after_off": True},
    ),
    Scenario(
        "e1u-approve",
        "Approve mode with nobody to answer: every request expires, no order",
        {"E1U_Enable": "true", "InpTesterMode": "2"},
        date(2026, 6, 1),
        date(2026, 9, 1),
        expect={"max_trades": 0, "approvals_expire": True},
    ),
    Scenario(
        "e1u-real-ticks",
        "US-open breakout on every real tick for three months",
        {"E1U_Enable": "true", "InpDevRestartMinutes": "240"},
        date(2026, 8, 1),
        date(2026, 11, 1),
        model=MODEL_REAL_TICKS,
        expect={"min_trades": 20},
    ),
    Scenario(
        "e1u-real-ticks-watch",
        "the same in Watch: paper trades against the tester's own fills on every real tick",
        {"E1U_Enable": "true", "InpTesterMode": "1", "InpDevRestartMinutes": "240"},
        date(2026, 8, 1),
        date(2026, 11, 1),
        model=MODEL_REAL_TICKS,
        expect={"paper_only": True, "min_trades": 20},
    ),
    Scenario(
        "e1u-news",
        "a USD event at 14:15 UTC every weekday: no entry from 13:45 to 14:45 (EA-FR-23, EA-FR-33)",
        {"E1U_Enable": "true"},
        date(2026, 7, 1),
        date(2026, 9, 1),
        news="us-open",
        expect={"news_blocks": True, "no_entry_utc": (13 * 60 + 45, 14 * 60 + 45)},
    ),
    Scenario(
        "btc-weekend",
        "BTCUSD on the US-open engine with its built-in settings: it trades on weekends too, never over 21:00 UTC",
        {"E1U_Enable": "true", "E1U_Symbols": "BTCUSD"},
        date(2026, 6, 1),
        date(2026, 10, 1),
        symbol="BTCUSDm",
        expect={"min_trades": 20, "weekend_trades": True, "no_hold_over_utc": 21 * 60},
    ),
    Scenario(
        "forex-london",
        "the London-open breakout on EURUSD, GBPUSD and USDJPY with trading_bot's settings for each",
        {"E1L_Enable": "true", "E1L_Symbols": "EURUSD,GBPUSD,USDJPY"},
        date(2025, 6, 1),
        date(2026, 11, 1),
        symbol="EURUSDm",
        expect={"min_trades": 60, "bases": {"EURUSD", "GBPUSD", "USDJPY"}},
    ),
    Scenario(
        "risk-by-symbol",
        "a risk % per symbol (PRD 16 B51): the London-open breakout with EURUSD at 1% a trade, GBPUSD and USDJPY at "
        "the general 0.5%",
        {"E1L_Enable": "true", "E1L_Symbols": "EURUSD,GBPUSD,USDJPY", "InpRiskPerTradeBySymbol": "EURUSD=1"},
        date(2025, 6, 1),
        date(2026, 11, 1),
        symbol="EURUSDm",
        expect={
            "min_trades": 20,
            "bases": {"EURUSD", "GBPUSD", "USDJPY"},
            "risk_by_base": {"EURUSD": 1.0, "GBPUSD": 0.5, "USDJPY": 0.5},
        },
    ),
    Scenario(
        "risk-by-symbol-refused",
        "a mistyped name in RiskPerTradeBySymbol: the EA refuses to start, instead of trading that symbol at another "
        "risk without a word",
        {"E1L_Enable": "true", "E1L_Symbols": "EURUSD", "InpRiskPerTradeBySymbol": "EURUSDm=1"},
        date(2026, 6, 1),
        date(2026, 7, 1),
        symbol="EURUSDm",
        expect={"refused_start": "EURUSDM is not a symbol of a switched-on engine", "max_trades": 0},
    ),
    Scenario(
        "forex-zones",
        "order block and supply/demand on the forex pairs and gold",
        {
            "E2_Enable": "true",
            "E2_Symbols": "EURUSD,GBPUSD,USDJPY",
            "E3_Enable": "true",
            "E3_Symbols": "XAUUSD,EURUSD,GBPUSD,USDJPY",
        },
        date(2025, 1, 1),
        date(2026, 11, 1),
        symbol="EURUSDm",
        expect={"min_trades": 30, "engines": 2},
    ),
    Scenario(
        "usdjpy-volume-profile",
        "the volume-profile engine on USDJPY as trading_bot ran it live",
        {"E5_Enable": "true", "E5_Symbols": "USDJPY"},
        date(2025, 1, 1),
        date(2026, 11, 1),
        symbol="USDJPYm",
        expect={"min_trades": 10},
    ),
    Scenario(
        "crypto-refused",
        "ETHUSD in a Symbols list: the EA refuses to start (BTCUSD is the only crypto pair)",
        {"E1U_Enable": "true", "E1U_Symbols": "ETHUSD"},
        date(2026, 6, 1),
        date(2026, 7, 1),
        symbol="BTCUSDm",
        expect={"refused_start": "no crypto other than BTCUSD", "max_trades": 0},
    ),
    Scenario(
        "e1u-groups",
        "several positions a symbol (PRD 16 B39, B40): up to 3 gold breakouts open at once, 6 a day; the total "
        "take-profit, the total stop-loss and the lock, set tight so that each is reached; no adding to a group in "
        "loss",
        {
            "E1U_Enable": "true",
            "InpMaxOpenTradesPerSymbol": "3",
            "InpMaxOpenTradesTotal": "6",
            "InpMaxTradesPerSymbolPerDay": "6",
            "InpMaxOpenRiskPct": "2.0",
            "InpGroupExits": "true",
            "InpGroupTakeProfitR": "0.8",
            "InpGroupStopLossR": "0.3",
            "InpGroupLockAtR": "0.4",
            "InpGroupLockR": "0.1",
        },
        date(2025, 1, 1),
        date(2026, 11, 1),
        expect={
            "several": 3,
            "per_day": 6,
            "min_trades": 100,
            "labels": {"group_tp", "group_sl"},
            "blocked": "in loss together",
            "modifies": True,
        },
    ),
    Scenario(
        "e1u-small-within",
        "a 100 USD account, the minimum lot up to 15% risk, 20% a day and EntryWithinLossLimits (PRD 16 B46): a "
        "trade whose stop-out would take the day past its limit is refused, and no day loses more than the limit",
        {
            "E1U_Enable": "true",
            "InpMinLotMaxRiskPct": "15",
            "InpMaxDailyLossPct": "20",
            "InpMaxDrawdownPct": "100",
            "InpMaxTradesPerSymbolPerDay": "6",
            "InpEntryWithinLossLimits": "true",
        },
        date(2026, 6, 1),
        date(2026, 11, 1),
        deposit=100.0,
        expect={
            "per_day": 6,
            "min_trades": 5,
            "volume": 0.01,
            "blocked": "does not fit today's loss limit",
            "day_loss_max": 20.0,
        },
    ),
]


# ----------------------------------------------------------------------------- running


def common_files() -> Path:
    for user in ("ikonde", "user"):
        folder = WINE_USERS / user / "AppData/Roaming/MetaQuotes/Terminal/Common/Files"
        if folder.exists():
            return folder
    raise SystemExit("the common Files folder of MetaTrader 5 was not found")


def prepare_news(kind: str = "history") -> None:
    """EA-FR-33: in the tester the blackout reads Neke/news.csv from the common Files folder."""
    target = common_files() / "Neke" / "news.csv"
    target.parent.mkdir(parents=True, exist_ok=True)
    if kind == "us-open":
        days = pd.bdate_range("2026-06-01", "2026-10-01")
        rows = ["time_utc,currency,impact,title"] + [f"{d:%Y-%m-%d} 14:15,USD,high,e2e test event" for d in days]
        target.write_text("\n".join(rows) + "\n")
    elif NEWS_SOURCE.exists():
        shutil.copy2(NEWS_SOURCE, target)


def run(s: Scenario) -> Path:
    inputs = standard_preset()
    inputs.update(BASE)
    inputs.update(s.inputs)
    return run_tester(
        s.name, s.symbol, inputs, s.date_from, s.date_to, OUT / s.name, model=s.model, deposit=s.deposit, news=s.news
    )


def lab_log_sizes() -> dict[Path, int]:
    """How long each of the lab terminal's own logs is now (they are appended to, one file a day)."""
    return {f: f.stat().st_size for f in (LAB / "logs").glob("2*.log")}


def account_lines(before: dict[Path, int]) -> list[str]:
    """What the lab terminal wrote about its account since `before` (lab_log_sizes())."""
    out = []
    for f in sorted((LAB / "logs").glob("2*.log")):
        with f.open("rb") as fh:
            start = before.get(f, 0)
            fh.seek(start - start % 2)  # UTF-16: never start inside a character
            text = fh.read().decode("utf-16-le", "replace")
        out += [line for line in text.splitlines() if " account" in line]
    return out


def require_demo_account(lines: list[str]) -> None:
    """The lab runs on a demo account only (PRD 16 B43). A run whose terminal did not say "demo account" is not
    used: the owner's own MetaTrader, whose saved accounts the lab copies, may be on a real one."""
    if any("real account" in line for line in lines):
        raise RuntimeError(
            "the lab terminal logged in to a REAL account: the run is discarded. Log the lab in to "
            "the demo account (scripts/lab_terminal.sh open) before any other run"
        )
    if not any("demo account" in line for line in lines):
        raise RuntimeError(
            "the lab terminal did not say it is on a demo account: the run is discarded "
            "(build/lab/logs; scripts/lab_terminal.sh open shows which account it uses)"
        )


def joined_logs(files: list[Path]) -> str:
    """The tester agent's log of one run, numbers of 8 digits and more masked (logins). The agent starts a new
    file at midnight, so a run that crosses it has two: joined in the order of their names, which are dates.
    (Found 2026-12-04: a run from 23:57 to 00:02 was kept as its first half and read as "did not finish".)"""
    return re.sub(r"\d{8,}", "<n>", "".join(f.read_bytes().decode("utf-16", "replace") for f in files))


def run_tester(
    name: str,
    symbol: str,
    inputs: dict,
    date_from: date,
    date_to: date,
    out: Path,
    model: int = MODEL_OHLC_M1,
    deposit: float = 10_000.0,
    news: str = "history",
    prefix: str = "neke-e2e",
    expert: str | None = None,
    leverage: int | None = None,
) -> Path:
    """One tester run of the EA in the lab terminal with these inputs; its journals, the agent's log and the
    report are collected into `out` (emptied first). Runs must go one at a time: they share the journal folder.
    `leverage`: the account's leverage in the tester (1:100 when not given, as every run before PRD 16 B52);
    `leverage_of` reads from the run's log what the tester really used."""
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    set_name = f"{prefix}-{name}.set"
    write_set_file(LAB / "MQL5" / "Profiles" / "Tester" / set_name, inputs)
    write_set_file(out / set_name, inputs)
    prepare_news(news)
    extra: dict = {"expert": expert} if expert else {}
    if leverage is not None:
        extra["leverage"] = leverage
    ini = tester_ini(
        symbol, "M5", date_from, date_to, set_name, f"{prefix}-{name}", deposit=deposit, model=model, **extra
    )
    (out / "tester.ini").write_text(ini)
    journal = common_files() / "Neke" / "tester"
    shutil.rmtree(journal, ignore_errors=True)
    agent_logs = LAB / "Tester"
    for log in agent_logs.glob("Agent-*/logs/*.log"):
        log.unlink()
    started = time.time()
    logs_before = lab_log_sizes()
    done = subprocess.run(
        [str(ROOT / "scripts" / "lab_terminal.sh"), "tester", str(out / "tester.ini")],
        env={**__import__("os").environ, "LAB_NO_SETUP": "1", "LAB_TIMEOUT": "5400"},
        check=False,
        stdout=subprocess.DEVNULL,
    )
    if done.returncode == 0:  # a refused start (not a demo server) has said so itself and left no journal
        require_demo_account(account_lines(logs_before))
    (out / "seconds.txt").write_text(f"{time.time() - started:.0f}\n")
    if journal.exists():
        for f in journal.glob("*.csv"):
            shutil.copy2(f, out / f.name)
    text = joined_logs(sorted(agent_logs.glob("Agent-*/logs/*.log")))
    if text:
        (out / "agent.log").write_text(text)
    for report in LAB.glob(f"{prefix}-{name}*"):
        shutil.move(str(report), out / report.name)
    return out


# ----------------------------------------------------------------------------- auditing


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, keep_default_na=False, dtype=str)


def to_time(series: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(series):  # a journal read by gate.load_trades: parsed already
        return series
    return pd.to_datetime(series.str.replace(".", "-", regex=False), utc=True, errors="coerce")


def hhmm(text: str) -> int:
    h, m = str(text).split(":")
    return int(h) * 60 + int(m)


_WINDOWS: dict[tuple[str, str, str], tuple[str, int, int]] = {}


def entry_window(s: Scenario, slot: str, base: str) -> tuple[str, int, int]:
    key = (s.name, slot, base)
    if key not in _WINDOWS:
        _WINDOWS[key] = _entry_window(s, slot, base)
    return _WINDOWS[key]


def _entry_window(s: Scenario, slot: str, base: str) -> tuple[str, int, int]:
    """(clock, start, end) of the bars an engine-symbol pair may enter on, as the EA builds that pair: the
    built-in table (tools/pairs.py) when the slot uses it and has the symbol, otherwise the inputs."""
    inputs = {**default_inputs(), **BASE, **s.inputs}
    if str(inputs.get(f"{slot}_PairSettings", "0")) == "0":
        for row in resolve():
            if row["slot"] == slot and row["symbol"] == base:
                p = row["params"]
                if slot in BREAKOUT_SLOTS:
                    return p["tz"] or "UTC", hhmm(p["range_end_utc"]), hhmm(p["entry_end_utc"])
                sess = p["session"]
                return sess["tz"] or "UTC", hhmm(sess["start_utc"]), hhmm(sess["end_utc"])
    if slot in BREAKOUT_SLOTS:
        return CLOCKS[str(inputs[f"{slot}_Tz"])], hhmm(inputs[f"{slot}_RangeEnd"]), hhmm(inputs[f"{slot}_EntryEnd"])
    return (
        CLOCKS[str(inputs[f"{slot}_SessionTz"])],
        hhmm(inputs[f"{slot}_SessionStart"]),
        hhmm(inputs[f"{slot}_SessionEnd"]),
    )


def opened_in_window(t: pd.Timestamp, slot: str, window: tuple[str, int, int]) -> bool:
    """The reference's rules on the bar's close: breakouts (range end, entry end], the zone and volume-profile
    engines [session start, session end). The order goes out within a minute of that close."""
    clock, start, end = window
    local = t if clock == "UTC" else t.tz_convert(clock)
    minute = local.hour * 60 + local.minute
    if slot in BREAKOUT_SLOTS:
        return start < minute <= end + 1
    return start <= minute <= end


RUNTIME_ERROR = re.compile(r"(critical|array out of range|zero divide|invalid pointer|stack overflow)", re.I)


def leverage_of(log: str) -> int | None:
    """The leverage a tester run really had, from the agent's own line ("initial deposit 100.00 USD, leverage
    1:100"); None when the log does not say."""
    m = re.search(r"initial deposit [\d.]+ \w+, leverage 1:(\d+)", log)
    return int(m.group(1)) if m else None


def log_problems(log: str) -> list[str]:
    """The tester agent's log: the run finished, and without a runtime error."""
    problems = []
    if "test" not in log or "thread finished" not in log:
        problems.append("the tester run did not finish (see agent.log)")
    for line in log.splitlines():
        if RUNTIME_ERROR.search(line):
            problems.append("runtime error: " + line.strip()[-160:])
    return problems


def order_problems(orders: pd.DataFrame) -> list[str]:
    """Every filled open carries a stop loss and a take profit on the correct side of its fill (principle 1)."""
    problems = []
    if not len(orders):
        return problems
    filled = orders[(orders["action"] == "open") & (orders["retcode"] == "10009")]
    for row in filled.itertuples():
        sl, tp, price = float(row.sl), float(row.tp), float(row.fill_price or row.price)
        ok = sl > 0 and tp > 0 and ((row.side == "buy" and sl < price < tp) or (row.side == "sell" and tp < price < sl))
        if not ok:
            problems.append(f"order without a valid SL/TP: {row.signal_id} {row.side} {price} sl {sl} tp {tp}")
    return problems


# a stop can be filled a little beyond its price: this much over a day's limit is slippage, not a broken rule
DAY_LOSS_SLACK = 1.1


def worst_day_pct(trades: pd.DataFrame) -> float:
    """The worst UTC day of the closed trades, as the EA counts a day (EA-FR-20): each trade a % of the equity it
    was sized on, compounded over the day it closed on. 0.0 when no day lost."""
    if trades.empty:
        return 0.0
    r = pd.to_numeric(trades["net"]) / pd.to_numeric(trades["equity_at_entry"])
    day = to_time(trades["close_time_utc"]).dt.floor("D")
    result = (1.0 + r).groupby(day.to_numpy()).prod() - 1.0
    return float(min(0.0, result.min()) * 100.0)


def audit(s: Scenario, out: Path) -> dict:
    facts: dict = {"scenario": s.name, "purpose": s.purpose, "seconds": int((out / "seconds.txt").read_text())}
    log = (out / "agent.log").read_text() if (out / "agent.log").exists() else ""
    problems = log_problems(log)
    m = re.search(r"final balance ([0-9.]+)", log)
    facts["final_balance"] = float(m.group(1)) if m else None
    if "SIMULATED RESTART MISMATCH" in log:
        problems.append("a simulated restart did not rebuild the same book")
    facts["restarts_simulated"] = s.inputs.get("InpDevRestartMinutes", "0") != "0"
    if facts["restarts_simulated"]:
        # the EA prints the count when the run ends; a restart that matched prints nothing else
        m = re.search(r"simulated restarts: (\d+), mismatches: (\d+)", log)
        facts["restarts"] = int(m.group(1)) if m else 0
        if not m or int(m.group(1)) == 0:
            problems.append("no simulated restart happened")
        elif int(m.group(2)) > 0:
            problems.append(f"{m.group(2)} of {m.group(1)} simulated restarts did not rebuild the same book")

    orders, trades, decisions = (
        read_csv(out / "orders.csv"),
        read_csv(out / "trades.csv"),
        read_csv(out / "decisions.csv"),
    )
    facts["orders_rows"] = len(orders)
    # --- every filled open carries SL and TP on the correct side (principle 1)
    problems += order_problems(orders)
    if len(orders):
        opens = orders[(orders["action"] == "open")]
        facts["retcodes"] = opens["retcode_name"].value_counts().to_dict()
        facts["orders_opened"] = int((opens["retcode"] == "10009").sum())
        facts["modifies"] = int((orders["action"] == "modify").sum())
        closes = orders[orders["action"] == "close"]
        facts["closes_sent"] = len(closes)
        # a partial take-profit: the first close of a position for less than it opened with
        done = orders[orders["retcode_name"] == "DONE"]
        volume = pd.to_numeric(done["volume"], errors="coerce").astype(float)
        opened_volume = volume[done["action"] == "open"].groupby(done["signal_id"]).first()
        is_close = done["action"] == "close"
        at_open = done.loc[is_close, "signal_id"].map(opened_volume).astype(float)
        smaller = done.loc[is_close][volume[is_close] < at_open - 1e-9]
        facts["partials"] = int(smaller["signal_id"].nunique())
    else:
        facts["orders_opened"] = 0
        facts["modifies"] = 0
        facts["closes_sent"] = 0
        facts["partials"] = 0

    # --- the trades
    facts["trades"] = len(trades)
    if len(trades):
        kinds = set(trades["kind"])
        facts["kinds"] = sorted(kinds)
        if s.expect.get("paper_only") and kinds != {"paper"}:
            problems.append(f"Watch mode produced {kinds} trades")
        if not s.expect.get("paper_only") and "paper" in kinds:
            problems.append("paper trades outside Watch mode")
        trades["open_t"] = to_time(trades["open_time_utc"])
        trades["close_t"] = to_time(trades["close_time_utc"])
        facts["labels"] = trades["exit"].value_counts().to_dict()
        bad_labels = set(trades["exit"]) - LABELS
        if bad_labels:
            problems.append(f"unknown exit labels {bad_labels}")
        facts["engines"] = sorted(set(trades["engine"]))
        facts["total_r"] = round(pd.to_numeric(trades["r"]).sum(), 2)
        facts["win_rate"] = round(float((pd.to_numeric(trades["r"]) > 0).mean()), 3)
        if kinds == {"live"}:
            facts["net"] = round(pd.to_numeric(trades["net"]).sum(), 2)
        for row in trades.itertuples():
            side = 1 if row.side == "buy" else -1
            entry, close, initial = float(row.open_price), float(row.close_price), float(row.initial_sl)
            risk = abs(entry - initial)
            if risk > 0 and row.exit not in ("manual",):
                want_r = (close - entry) * side / risk
                if (
                    abs(want_r - float(row.r)) > 0.02
                    and row.exit != "tp"
                    or (row.exit == "tp" and abs(want_r - float(row.r)) > 0.02)
                ):
                    problems.append(f"trade {row.ticket}: R {row.r} but prices give {want_r:.3f}")
            if row.kind == "live":
                net = float(row.profit) + float(row.commission) + float(row.swap)
                if abs(net - float(row.net)) > 0.011:
                    problems.append(f"trade {row.ticket}: net {row.net} != profit + commission + swap {net:.2f}")
            slot = SLOT_OF.get(row.engine)
            if slot is None:
                problems.append(f"trade {row.ticket}: unknown engine {row.engine}")
            elif not opened_in_window(row.open_t, slot, entry_window(s, slot, row.base)):
                problems.append(
                    f"trade {row.ticket} ({row.engine} {row.base}) opened at {row.open_t} outside its window"
                )
        # one trade per pair per day (TradesPerDayScope = Pair) and one open at a time per symbol; a scenario
        # with several positions a symbol (`several`: its cap for both) is held to that cap instead
        cap = int(s.expect.get("several", 1))
        day_cap = int(s.expect.get("per_day", cap))
        per_day = trades.groupby([trades["base"], trades["open_t"].dt.date]).size()
        if (per_day > day_cap).any():
            over = per_day[per_day > day_cap].head(3).to_dict()
            problems.append(f"more than {day_cap} trade(s) per pair per day: {over}")
        ordered = trades.sort_values("open_t")
        most_open = 0
        for base, group in ordered.groupby("base"):
            closes: list = []
            for row in group.itertuples():
                closes = [c for c in closes if c > row.open_t]
                if len(closes) >= cap:
                    problems.append(f"{base}: trade {row.ticket} opened while {len(closes)} were open (cap {cap})")
                closes.append(row.close_t)
                most_open = max(most_open, len(closes))
        facts["most_open_a_symbol"] = most_open
        if cap > 1 and most_open < 2:
            problems.append("no two positions were ever open on one symbol: the group rules were not exercised")

    # --- decisions: refusals and mode changes
    if len(decisions):
        blocked = decisions[decisions["reason"].str.contains("blocked", na=False)]
        reasons = blocked["reason"].str.extract(r"blocked \(\w+\): (.*)$")[0].fillna("")
        reasons = reasons.str.replace(r"[0-9][0-9.:-]*", "#", regex=True).str.slice(0, 70)
        facts["blocked"] = reasons.value_counts().head(8).to_dict()
        facts["signals"] = int((decisions["signal"] == "1").sum())
        modes = decisions[decisions["reason"].str.startswith("mode ", na=False)]
        facts["mode_changes"] = modes["reason"].tolist()[:5]
        if s.expect.get("news_blocks"):
            facts["news_blocks"] = int(decisions["reason"].str.contains("news blackout", na=False).sum())
        if s.expect.get("approvals_expire"):
            facts["approvals_expired"] = int(
                decisions["reason"].str.contains("expired without an answer", na=False).sum()
            )

    # --- the scenario's own expectations
    e = s.expect
    if "min_trades" in e and facts["trades"] < e["min_trades"]:
        problems.append(f"expected at least {e['min_trades']} trades, got {facts['trades']}")
    if "max_trades" in e and facts["trades"] > e["max_trades"]:
        problems.append(f"expected at most {e['max_trades']} trades, got {facts['trades']}")
    if e.get("news_blocks") and not facts.get("news_blocks"):
        problems.append("no signal was held back by the news blackout: is Neke/news.csv read?")
    if e.get("modifies") and not facts["modifies"]:
        problems.append("no stop was moved although break-even and trailing are on")
    if e.get("partials") and not facts["partials"]:
        problems.append("no partial take-profit was sent")
    if not e.get("partials") and facts["partials"]:
        problems.append(f"{facts['partials']} partial closes although partial take-profit is off")
    if "labels" in e and len(trades):
        missing = e["labels"] - set(trades["exit"])
        if missing:
            problems.append(f"exit labels never seen: {sorted(missing)}")
    if "blocked" in e and not any(e["blocked"] in k for k in facts.get("blocked", {})):
        problems.append(f"no entry was refused with '{e['blocked']}'")
    if "volume" in e and len(trades) and set(pd.to_numeric(trades["volume"])) != {e["volume"]}:
        problems.append(f"volumes {set(trades['volume'])}, expected only {e['volume']}")
    if "day_loss_max" in e and len(trades):
        worst = worst_day_pct(trades)
        facts["worst_day_pct"] = round(worst, 2)
        if worst < -e["day_loss_max"] * DAY_LOSS_SLACK:
            problems.append(f"a day lost {-worst:.2f}%, more than its limit of {e['day_loss_max']}%")
    if "forced_off" in e:
        offs = [m for m in facts.get("mode_changes", []) if "-> Off" in m and e["forced_off"] in m]
        if not offs:
            problems.append(f"the EA never switched itself Off for '{e['forced_off']}'")
        elif e.get("stops_after_off") and len(trades):
            off_time = to_time(decisions[decisions["reason"].str.contains("-> Off", na=False)]["time_utc"]).min()
            later = trades[trades["open_t"] > off_time]
            if len(later):
                problems.append(f"{len(later)} trade(s) opened after the EA switched itself Off")
            facts["off_at"] = str(off_time)
    if e.get("approvals_expire") and not facts.get("approvals_expired"):
        problems.append("no approval request expired")
    if "engines" in e and len(facts.get("engines", [])) < e["engines"]:
        problems.append(f"only these engines traded: {facts.get('engines')}")
    if "refused_start" in e:
        if e["refused_start"] not in log:
            problems.append(f"the EA did not refuse to start with '{e['refused_start']}'")
        else:
            facts["refused_start"] = True
    if "bases" in e and len(trades):
        missing = e["bases"] - set(trades["base"])
        if missing:
            problems.append(f"no trade on {sorted(missing)}")
        facts["bases"] = trades["base"].value_counts().to_dict()
    if "risk_by_base" in e and len(trades):  # PRD 16 B51: each symbol's trades at its own risk %
        risk = pd.to_numeric(trades["risk_pct"]).round(4)
        facts["risk_by_base"] = {b: sorted(set(risk[trades["base"] == b])) for b in sorted(e["risk_by_base"])}
        for base, pct in e["risk_by_base"].items():
            if facts["risk_by_base"][base] != [pct]:
                problems.append(f"{base} trades risked {facts['risk_by_base'][base]}%, not {pct}%")
    if "no_entry_utc" in e and len(trades):
        lo, hi = e["no_entry_utc"]
        minutes = trades["open_t"].dt.hour * 60 + trades["open_t"].dt.minute
        inside = trades[(minutes >= lo) & (minutes <= hi) & (trades["open_t"].dt.day_of_week < 5)]
        if len(inside):
            problems.append(f"{len(inside)} trade(s) opened inside the news blackout")
    if e.get("weekend_trades") and len(trades):
        weekend = int((trades["open_t"].dt.day_of_week >= 5).sum())
        facts["weekend_trades"] = weekend
        if not weekend:
            problems.append("no weekend trade on BTCUSD (crypto trades every day)")
    if "no_hold_over_utc" in e and len(trades):
        roll = e["no_hold_over_utc"]
        for row in trades.itertuples():
            nxt = row.open_t.normalize() + pd.Timedelta(minutes=roll)
            if nxt <= row.open_t:
                nxt += pd.Timedelta(days=1)
            if row.close_t > nxt + pd.Timedelta(minutes=1) and row.exit == "time":
                problems.append(f"trade {row.ticket} was held over the rollover ({row.open_t} -> {row.close_t})")
    facts["problems"] = problems
    facts["passed"] = not problems
    (out / "audit.json").write_text(json.dumps(facts, indent=1, default=str))
    return facts


def summary(results: list[dict]) -> str:
    lines = [
        "# End-to-end tests in the Strategy Tester",
        "",
        f"Run {datetime.now():%Y-%m-%d %H:%M}, lab terminal, the Exness demo server's own history (XAUUSDm, "
        "EURUSDm, GBPUSDm, USDJPYm, BTCUSDm). Tester trades are simulated; no broker order was placed.",
        "",
        "| Scenario | What it checks | Trades | Orders | Stop moves | Result R | Net | Time | |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for f in results:
        net = f.get("net")
        lines.append(
            f"| {f['scenario']} | {f['purpose']} | {f['trades']} | {f['orders_opened']} | {f['modifies']} | "
            f"{f.get('total_r', 0):+} | {'' if net is None else f'{net:+.2f}'} | {f['seconds']} s | "
            f"{'pass' if f['passed'] else 'FAIL'} |"
        )
    lines.append("")
    for f in results:
        if f["problems"]:
            lines.append(f"**{f['scenario']}**: " + "; ".join(f["problems"][:8]))
    lines += [
        "",
        "Result R and Net are what the engines did in this simulation, not a forecast. None of the engines has "
        "passed the validation gate (docs/validation.md).",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--audit-only", action="store_true", help="audit the collected runs again, run nothing")
    args = parser.parse_args(argv)
    if args.list:
        for s in SCENARIOS:
            print(f"{s.name:20s} {s.purpose}")
        return 0
    chosen = [s for s in SCENARIOS if not args.only or s.name in args.only]
    if not args.audit_only:
        subprocess.run([str(ROOT / "scripts" / "lab_terminal.sh"), "setup"], check=True)
    results = []
    for s in chosen:
        out = OUT / s.name if args.audit_only else run(s)
        facts = audit(s, out)
        results.append(facts)
        print(
            f"{s.name:20s} {'pass' if facts['passed'] else 'FAIL'}  trades {facts['trades']}  "
            f"{facts['seconds']} s  {'; '.join(facts['problems'][:3])}",
            flush=True,
        )
    all_results = []
    for s in SCENARIOS:
        audit_file = OUT / s.name / "audit.json"
        if audit_file.exists():
            all_results.append(json.loads(audit_file.read_text()))
    (OUT / "summary.md").write_text(summary(all_results))
    return 0 if all(f["passed"] for f in results) else 1


if __name__ == "__main__":
    sys.exit(main())
