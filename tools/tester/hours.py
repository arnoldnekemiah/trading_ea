"""Can the engines trade more of the forex day and keep their quality? (owner's request, 2026-11-20)

    python -m tools.tester.hours plan          # list the runs; nothing is started
    python -m tools.tester.hours equivalence   # built-in pair settings against the same values as inputs
    python -m tools.tester.hours select        # 2023-01-02 to 2025-10-15: the current hours and each new block
    python -m tools.tester.hours holdout       # 2025-10-16 to 2026-11-01, once: the current hours, and with what passed
    python -m tools.tester.hours ticks         # the same on real ticks, 2026-08-01 to 2026-11-01 (best effort)
    python -m tools.tester.hours portfolio     # the owner's low-balance settings on the holdout, 100 USD
    python -m tools.tester.hours report        # out/hours/report.md from what was collected
    options: --only NAME (repeatable), --keep (skip runs that already finished cleanly)

Each run is one engine on one pair in the Strategy Tester of the lab terminal (scripts/lab_terminal.sh,
tools.tester.e2e.run_tester): Auto on the broker's own history (OHLC M1), 10,000 USD at 0.5% risk, the shipped
caps (one trade a day and one open per pair), the news blackout from the recorded calendar, and the loss limits
opened up so that no run stops part-way. The engine enters only in the hours under test.

The forex day is cut into blocks (UTC): Asia 22:00-07:00, London 07:00-12:00, New York 12:00-17:00, Late New
York 17:00-20:55. The rollover (20:55-22:00) stays closed. The range breakouts (E1L, E1U) cannot cross midnight,
so their new hours are a later entry end, and their trades are split at today's entry end.

A block of new hours passes when, in the choosing period, it meets the numbers of the PRD 9.3 gate
(tools/reports/gate.py): at least 50 trades, profit factor after costs >= 1.3, t >= 1.64, still profitable with
the spread 1.5 times wider, drawdown <= 15% at 0.5% risk. Then, on the holdout, its trades make money, and joined
to the current hours they give more R without a lower profit factor or a deeper drawdown.

Built-in pair settings (PairSettings.mqh) replace the window inputs, so a run on such a pair switches the slot to
NK_PAIRS_INPUTS and types the pair's settings in (pair_inputs). `equivalence` first checks that both ways trade
the same. Nothing here changes the EA or a preset, and nothing places an order on a broker account.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from tools import package
from tools.pairs import TABLE
from tools.presets import BROKERS, ENUMS, ROOT
from tools.reports import gate
from tools.tester import e2e
from tools.tester.plan import MODEL_OHLC_M1, MODEL_REAL_TICKS
from tools.tester.run import read_set

OUT = ROOT / "out" / "hours"
EA = ROOT / "build" / "ex5" / "NeketraderEA.ex5"
OWNER_PRESET = ROOT / "build" / "presets" / "exness-low-balance.set"

CHOOSE = (date(2023, 1, 2), date(2025, 10, 15))
HOLDOUT = (date(2025, 10, 16), date(2026, 11, 1))  # the old bot's holdout began 2025-10-16 too
TICKS = (date(2026, 8, 1), date(2026, 11, 1))
EQUIVALENCE = (date(2025, 4, 1), date(2025, 10, 1))
DEPOSIT = 10_000.0
OWNER_DEPOSIT = 100.0
MIN_TRADES = 50

SLOTS = ("E1L", "E1U", "E2", "E3", "E5")
ZONE_SLOTS = ("E2", "E3", "E5")
# the engine-pairs the owner's preset trades on forex hours (BTCUSD trades every hour already)
PAIRS = [
    ("E2", "XAUUSD"),
    ("E2", "EURUSD"),
    ("E2", "GBPUSD"),
    ("E2", "USDJPY"),
    ("E3", "XAUUSD"),
    ("E3", "EURUSD"),
    ("E3", "GBPUSD"),
    ("E3", "USDJPY"),
    ("E5", "USDJPY"),
    ("E1L", "XAUUSD"),
    ("E1L", "EURUSD"),
    ("E1L", "GBPUSD"),
    ("E1L", "USDJPY"),
    ("E1U", "XAUUSD"),
]
# the range breakouts' new hours: a later entry end (and for E1U a later exit, still before the 21:00 rollover)
LATER = {"E1L": {"EntryEnd": "12:00"}, "E1U": {"EntryEnd": "18:30", "ExitTime": "20:45"}}
# what every run sets: the tester's own inputs (e2e.BASE), and loss limits that never switch a run off part-way
RESEARCH = {
    "InpMaxDailyLossPct": "100",
    "InpMaxDrawdownPct": "100",
    "InpMaxWeeklyLossPct": "0",
    "InpAdaptiveDrawdownSteps": "",
}
DAY = 24 * 60


@dataclass(frozen=True)
class Block:
    name: str
    label: str
    start: int  # minute of the UTC day
    end: int  # exclusive; start > end wraps past midnight


BLOCKS = [
    Block("asia", "Asia", 22 * 60, 7 * 60),
    Block("london", "London", 7 * 60, 12 * 60),
    Block("newyork", "New York", 12 * 60, 17 * 60),
    Block("late", "Late New York", 17 * 60, 20 * 60 + 55),
]
BLOCK = {b.name: b for b in BLOCKS}


def minutes(start: int, end: int) -> set[int]:
    """The minutes of the window [start, end) on a 24-hour circle."""
    if start == end:
        return set(range(DAY))
    if start < end:
        return set(range(start, end))
    return set(range(start, DAY)) | set(range(0, end))


def in_window(minute: int, start: int, end: int) -> bool:
    return start <= minute < end if start < end else minute >= start or minute < end


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def to_minute(text: str) -> int:
    h, m = str(text).split(":")
    return int(h) * 60 + int(m)


# ----------------------------------------------------------------------------- pair settings as inputs

TZ_CODE = {None: "0", "Europe/London": "1", "America/New_York": "2"}
TZ_NAME = {"0": "UTC", "1": "Europe/London", "2": "America/New_York"}
HTF_CODE = {"none": "0", "h1": "1", "h4": "2"}
STOP_CODE = {"range_mid": "0", "range_opposite": "1", "atr": "2"}


def _n(v) -> str:
    return "0.0" if v is None else repr(float(v))


def _i(v) -> str:
    return str(int(v or 0))


def _b(v) -> str:
    return "true" if v else "false"


def _t(v) -> str:
    return str(v)


def _trend(v) -> str:
    return "1" if v == "ema" else "0"


# (input after the slot's prefix, the fixture's key, how the value is written) - the same values tools/pairs.py
# writes into PairSettings.mqh, onto the inputs NkMakeE1L ... NkMakeE5 read (EngineInputs.mqh)
MGMT = [
    ("BreakevenAtR", "management.breakeven_at_r", _n),
    ("TrailAtrMult", "management.trail_atr_mult", _n),
    ("TrailAfterR", "management.trail_after_r", _n),
    ("PartialTpR", "management.partial_tp_r", _n),
    ("PartialFraction", "management.partial_fraction", _n),
    ("StaleAfterBars", "management.stale_after_bars", _i),
    ("StaleMinR", "management.stale_min_r", _n),
    ("MinStepR", "management.min_step_r", _n),
]
RANGE = [
    ("AtrPeriod", "atr_period", _i),
    ("Tz", "tz", TZ_CODE.__getitem__),
    ("RangeStart", "range_start_utc", _t),
    ("RangeEnd", "range_end_utc", _t),
    ("EntryEnd", "entry_end_utc", _t),
    ("ExitTime", "exit_utc", _t),
    ("BufferAtr", "buffer_atr", _n),
    ("MaxRangeAtr", "max_range_atr", _n),
    ("MinRangeAtr", "min_range_atr", _n),
    ("MaxSpreadStopFrac", "max_spread_stop_frac", _n),
    ("MaxHoldMinutes", "max_hold_minutes", _i),
    ("Stop", "sl", STOP_CODE.__getitem__),
    ("SlAtrMult", "sl_atr_mult", _n),
    ("RR", "rr", _n),
    ("TargetPrevDay", "tp", lambda v: _b(v == "prev_day")),
    ("MinTargetR", "min_target_r", _n),
    ("TrendFilter", "trend_filter", _trend),
    ("EmaPeriod", "ema_period", _i),
    ("HtfTrend", "htf_trend", HTF_CODE.__getitem__),
    *MGMT,
]
SESSION_EXIT = [
    ("SessionTz", "session.tz", TZ_CODE.__getitem__),
    ("SessionStart", "session.start_utc", _t),
    ("SessionEnd", "session.end_utc", _t),
    ("RR", "exit.rr", _n),
    ("SlBufferAtr", "exit.sl_buffer_atr", _n),
    ("MinStopAtr", "exit.min_stop_atr", _n),
    ("MaxStopAtr", "exit.max_stop_atr", _n),
    ("MaxHoldMinutes", "exit.max_hold_minutes", _i),
    ("ExitBeforeRollover", "exit.exit_before_rollover", _b),
    ("RolloverUtc", "exit.rollover_utc", _t),
    *MGMT,
]
ZONE = [
    ("AtrPeriod", "atr_period", _i),
    ("MaxZoneAgeBars", "max_zone_age_bars", _i),
    ("DisplacementAtr", "displacement_atr", _n),
    ("SwingLen", "swing_len", _i),
    ("Confirm", "confirm", lambda v: "1" if v == "rejection" else "0"),
    ("TrendFilter", "trend_filter", _trend),
    ("EmaPeriod", "ema_period", _i),
    ("HtfTrend", "htf_trend", HTF_CODE.__getitem__),
    ("TargetStructure", "exit.tp", lambda v: _b(v == "structure")),
    ("MinTargetR", "exit.min_target_r", _n),
    *SESSION_EXIT,
]
PROFILE = [
    ("AtrPeriod", "atr_period", _i),
    ("Tz", "tz", TZ_CODE.__getitem__),
    ("ProfileStart", "profile_start_utc", _t),
    ("ProfileEnd", "profile_end_utc", _t),
    ("MinProfileFill", "min_profile_fill", _n),
    ("Rows", "rows", _i),
    ("ValueAreaPct", "value_area_pct", _n),
    ("HvnPct", "hvn_pct", _n),
    ("Setups", "setups", ",".join),
    ("WickFrac", "wick_frac", _n),
    ("MinExcursionAtr", "min_excursion_atr", _n),
    ("MinTargetR", "min_target_r", _n),
    ("BreakoutVolumeMult", "breakout_volume_mult", _n),
    ("VolumeLookback", "volume_lookback", _i),
    ("RetestAtr", "retest_atr", _n),
    ("MaxSetupBars", "max_setup_bars", _i),
    ("PocSequence", "poc_trend", lambda v: _b(v == "sequence")),
    ("HtfTrend", "htf_trend", HTF_CODE.__getitem__),
    *SESSION_EXIT,
]


@dataclass(frozen=True)
class PairMap:
    inputs: list  # (input, key, writer)
    band: bool  # the slot has VolBand inputs
    fixed: dict = field(default_factory=dict)  # keys no input sets: the value the slot always has
    unused: tuple = ()  # keys the built-in table does not set either (tools/pairs.py)


MAPS = {
    "E1L": PairMap(RANGE, band=True),
    "E1U": PairMap(RANGE, band=True),
    "E2": PairMap(
        [*ZONE, ("RequireBos", "require_bos", _b)],
        band=True,
        fixed={"lookback_bars": 300, "base_max_candles": 3, "base_max_range_atr": 0.8},
    ),
    "E3": PairMap(
        [*ZONE, ("BaseMaxCandles", "base_max_candles", _i), ("BaseMaxRangeAtr", "base_max_range_atr", _n)],
        band=False,
        fixed={"lookback_bars": 300, "require_bos": True, "vol_band": None},
    ),
    "E5": PairMap(PROFILE, band=False, unused=("exit.min_target_r", "exit.tp")),
}


def flatten(params: dict, prefix: str = "") -> dict:
    """Dotted keys of the fixture's nested parameters; the volatility band stays one value (None or a dict)."""
    out = {}
    for key, value in params.items():
        name = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict) and key != "vol_band":
            out.update(flatten(value, name))
        else:
            out[name] = value
    return out


def pair_rows() -> list[dict]:
    return json.loads(TABLE.read_text())


def pair_row(slot: str, base: str) -> dict | None:
    return next((r for r in pair_rows() if r["slot"] == slot and r["symbol"] == base), None)


def pair_inputs(row: dict) -> dict:
    """A pair's built-in settings written as the slot's inputs, so a run can change its hours (NK_PAIRS_INPUTS)."""
    slot, p, m = row["slot"], flatten(row["params"]), MAPS[row["slot"]]
    for key, value in m.fixed.items():
        if p.get(key) != value:
            raise ValueError(
                f"{slot} {row['symbol']}: {key} = {p.get(key)!r} has no input (the inputs always give {value!r})"
            )
    out = {f"{slot}_{name}": write(p[key]) for name, key, write in m.inputs}
    if m.band:
        band = p["vol_band"]
        out[f"{slot}_VolBand"] = _b(band)
        if band:
            out[f"{slot}_VolLookbackBars"] = _i(band["lookback_bars"])
            out[f"{slot}_VolMinPct"] = _n(band["min_percentile"])
            out[f"{slot}_VolMaxPct"] = _n(band["max_percentile"])
    return out


def mapped_keys(slot: str) -> set[str]:
    """Every fixture key the mapping accounts for: set by an input, fixed, or not set by the built-in table."""
    m = MAPS[slot]
    return {key for _, key, _ in m.inputs} | set(m.fixed) | set(m.unused) | ({"vol_band"} if m.band else set())


# ----------------------------------------------------------------------------- the runs


@dataclass
class Run:
    name: str
    slot: str
    base: str
    hours: str  # "now", a block's name, "later" (E1), or "joined" (the current hours with what passed)
    window: dict  # the inputs that set these hours


def run_name(slot: str, base: str, hours: str) -> str:
    return f"{slot.lower()}-{base.lower()}-{hours}"


def preset_inputs() -> dict:
    return e2e.standard_preset()


def base_inputs() -> dict:
    inputs = preset_inputs()
    inputs.update(e2e.BASE)
    inputs.update(RESEARCH)
    for slot in SLOTS:
        inputs[f"{slot}_Enable"] = "false"
    return inputs


def current_inputs(slot: str, base: str) -> dict:
    """The slot's inputs as the pair trades them today: its built-in settings, or the preset's inputs."""
    inputs = preset_inputs()
    row = pair_row(slot, base)
    if row is not None:
        inputs.update(pair_inputs(row))
    return {k: v for k, v in inputs.items() if k.startswith(f"{slot}_")}


def zone_window(slot: str, base: str) -> tuple[int, int]:
    """The current entry window of a zone or volume-profile engine on a pair, minutes of the UTC day."""
    inputs = current_inputs(slot, base)
    if inputs[f"{slot}_SessionTz"] != "0":
        raise ValueError(f"{slot} {base}: the session is not on UTC; the blocks are")
    return to_minute(inputs[f"{slot}_SessionStart"]), to_minute(inputs[f"{slot}_SessionEnd"])


def e1_window(slot: str, base: str) -> tuple[str, int]:
    """(clock, entry end) of a range breakout on a pair today."""
    inputs = current_inputs(slot, base)
    return TZ_NAME[inputs[f"{slot}_Tz"]], to_minute(inputs[f"{slot}_EntryEnd"])


def new_blocks(slot: str, base: str) -> list[Block]:
    start, end = zone_window(slot, base)
    now = minutes(start, end)
    return [b for b in BLOCKS if not minutes(b.start, b.end) & now]


def block_window(slot: str, block: Block) -> dict:
    return {f"{slot}_SessionStart": hhmm(block.start), f"{slot}_SessionEnd": hhmm(block.end)}


def select_runs() -> list[Run]:
    runs = []
    for slot, base in PAIRS:
        runs.append(Run(run_name(slot, base, "now"), slot, base, "now", {}))
        if slot in ZONE_SLOTS:
            for b in new_blocks(slot, base):
                runs.append(Run(run_name(slot, base, b.name), slot, base, b.name, block_window(slot, b)))
        else:
            window = {f"{slot}_{k}": v for k, v in LATER[slot].items()}
            runs.append(Run(run_name(slot, base, "later"), slot, base, "later", window))
    return runs


def run_inputs(run: Run, builtin: bool = False) -> dict:
    """The inputs of one run: only this engine, only this pair, these hours. `builtin` keeps the pair's built-in
    settings (the equivalence check); otherwise they are typed in as inputs."""
    inputs = base_inputs()
    inputs[f"{run.slot}_Enable"] = "true"
    inputs[f"{run.slot}_Symbols"] = run.base
    row = pair_row(run.slot, run.base)
    if row is not None:
        inputs[f"{run.slot}_PairSettings"] = str(ENUMS["NK_PAIRS_BUILTIN" if builtin else "NK_PAIRS_INPUTS"])
        if not builtin:
            inputs.update(pair_inputs(row))
    inputs.update(run.window)
    return inputs


def broker_symbol(base: str) -> str:
    mapping = dict(pair.split("=") for pair in BROKERS["exness-standard"]["InpSymbolMap"].split(","))
    return mapping[base]


# ----------------------------------------------------------------------------- the trades of a run


def load(out: Path) -> pd.DataFrame:
    file = out / "trades.csv"
    if not file.exists() or file.stat().st_size == 0:
        return pd.DataFrame(columns=["r", "net", "open_time_utc", "close_time_utc"])
    return gate.load_trades(file)


def hours_of(trades: pd.DataFrame, slot: str, base: str) -> pd.Series:
    """Which hours each trade entered in: "now" inside today's window, else the block (E1: "later")."""
    if not len(trades):
        return pd.Series(dtype=str)
    if slot in ZONE_SLOTS:
        start, end = zone_window(slot, base)

        def label(t: pd.Timestamp) -> str:
            minute = t.hour * 60 + t.minute
            if in_window(minute, start, end):
                return "now"
            return next((b.name for b in BLOCKS if in_window(minute, b.start, b.end)), "rollover")

        return trades["open_time_utc"].map(label)
    clock, entry_end = e1_window(slot, base)

    def e1_label(t: pd.Timestamp) -> str:
        local = t if clock == "UTC" else t.tz_convert(clock)
        return "now" if local.hour * 60 + local.minute <= entry_end + 1 else "later"  # sent within a minute

    return trades["open_time_utc"].map(e1_label)


def score(trades: pd.DataFrame) -> dict:
    if not len(trades):
        return {
            "trades": 0,
            "win_rate": 0.0,
            "profit_factor": 0.0,
            "avg_r": 0.0,
            "total_r": 0.0,
            "net": 0.0,
            "t": 0.0,
            "stressed_r": 0.0,
            "drawdown_pct": 0.0,
        }
    r = trades["r"].astype(float)
    return {
        "trades": int(len(trades)),
        "win_rate": float((r > 0).mean()),
        "profit_factor": gate.profit_factor(trades["net"].astype(float)),
        "avg_r": float(r.mean()),
        "total_r": float(r.sum()),
        "net": float(trades["net"].astype(float).sum()),
        "t": gate.t_statistic(r),
        "stressed_r": float(gate.stressed_r(trades).sum()),
        "drawdown_pct": gate.max_drawdown_pct(r),
    }


def choose_fails(s: dict) -> list[str]:
    """Why a block's trades in the choosing period miss the gate's numbers (empty: it passes)."""
    fails = []
    if s["trades"] < MIN_TRADES:
        fails.append(f"{s['trades']} trades (< {MIN_TRADES})")
    if s["profit_factor"] < gate.GATE_PROFIT_FACTOR:
        fails.append(f"profit factor {s['profit_factor']:.2f} (< {gate.GATE_PROFIT_FACTOR})")
    if s["t"] < gate.GATE_T_STAT:
        fails.append(f"t {s['t']:.2f} (< {gate.GATE_T_STAT})")
    if s["stressed_r"] <= 0:
        fails.append(f"{s['stressed_r']:+.1f}R with the spread {gate.SPREAD_STRESS}x wider")
    if s["drawdown_pct"] > gate.GATE_MAX_DRAWDOWN_PCT:
        fails.append(f"drawdown {s['drawdown_pct']:.1f}% (> {gate.GATE_MAX_DRAWDOWN_PCT:.0f}%)")
    return fails


def holdout_fails(added: dict, joined: dict, now: dict) -> list[str]:
    """Why the new hours fail the holdout: their own trades, and the current hours with them against without."""
    fails = []
    if added["net"] <= 0:
        fails.append(f"the new hours made {added['net']:+.2f} on the holdout")
    if joined["total_r"] <= now["total_r"]:
        fails.append(f"joined {joined['total_r']:+.1f}R, no more than the current hours' {now['total_r']:+.1f}R")
    if joined["profit_factor"] < now["profit_factor"]:
        fails.append(f"joined profit factor {joined['profit_factor']:.2f} < {now['profit_factor']:.2f} now")
    if joined["drawdown_pct"] > now["drawdown_pct"]:
        fails.append(f"joined drawdown {joined['drawdown_pct']:.1f}% > {now['drawdown_pct']:.1f}% now")
    return fails


def joined_window(start: int, end: int, blocks: list[Block]) -> tuple[int, int, list[str]]:
    """The current window grown by the blocks that touch it (in turn); the EA has one window per engine, so a
    block that does not touch it is left out. Returns (start, end, the blocks joined)."""
    covered = minutes(start, end)
    joined: list[str] = []
    grown = True
    while grown:
        grown = False
        for b in blocks:
            if b.name in joined:
                continue
            bm = minutes(b.start, b.end)
            if any((m - 1) % DAY in covered or (m + 1) % DAY in covered or m in covered for m in bm):
                covered |= bm
                joined.append(b.name)
                grown = True
    first = next(m for m in sorted(covered) if (m - 1) % DAY not in covered)
    last = first
    while (last + 1) % DAY in covered:
        last = (last + 1) % DAY
    return first, (last + 1) % DAY, joined


# ----------------------------------------------------------------------------- running


def execute(
    name: str,
    symbol: str,
    inputs: dict,
    period: tuple[date, date],
    out: Path,
    keep: bool,
    model: int = MODEL_OHLC_M1,
    deposit: float = DEPOSIT,
    expert: str | None = None,
    leverage: int | None = None,
) -> dict:
    health = out / "health.json"
    if keep and health.exists() and not json.loads(health.read_text())["problems"]:
        return json.loads(health.read_text())
    e2e.run_tester(
        name,
        symbol,
        inputs,
        period[0],
        period[1],
        out,
        model=model,
        deposit=deposit,
        prefix="neke-hours",
        expert=expert,
        leverage=leverage,
    )
    log = (out / "agent.log").read_text() if (out / "agent.log").exists() else ""
    problems = e2e.log_problems(log) + e2e.order_problems(e2e.read_csv(out / "orders.csv"))
    if leverage is not None and e2e.leverage_of(log) != leverage:  # a run at another leverage is another test
        problems.append(f"the tester ran at leverage 1:{e2e.leverage_of(log)}, not the 1:{leverage} asked for")
    if "did not start:" in log:  # a refused start also ends with "thread finished", and with no trade
        problems.append("the EA refused to start: " + log.split("did not start:", 1)[1].splitlines()[0].strip()[:160])
    facts = {
        "run": name,
        "seconds": int((out / "seconds.txt").read_text()),
        "problems": problems,
        "trades": len(load(out)),
    }
    health.write_text(json.dumps(facts, indent=1))
    return facts


def say(facts: dict) -> None:
    state = "ok" if not facts["problems"] else "PROBLEM: " + "; ".join(facts["problems"][:2])
    print(f"{facts['run']:32s} {facts['trades']:5d} trades {facts['seconds']:5d} s  {state}", flush=True)


def chosen(runs: list[Run], only: list[str]) -> list[Run]:
    """The runs named in --only: a run's name, or an engine-pair (e2-eurusd) for all of its runs."""
    return [r for r in runs if not only or r.name in only or f"{r.slot.lower()}-{r.base.lower()}" in only]


def prepare() -> None:
    package.check_fresh(EA, package.sources())
    subprocess.run([str(ROOT / "scripts" / "lab_terminal.sh"), "setup"], check=True)


def compare(a: Path, b: Path) -> str | None:
    """None when two runs traded and decided the same; else what differs first."""
    for file, drop in (("trades.csv", ["ticket"]), ("decisions.csv", [])):
        x, y = e2e.read_csv(a / file), e2e.read_csv(b / file)
        if file == "decisions.csv" and len(x):
            x, y = x[x["engine"] != ""], y[y["engine"] != ""] if len(y) else y
        x = x.drop(columns=[c for c in drop if c in x.columns]).reset_index(drop=True)
        y = y.drop(columns=[c for c in drop if c in y.columns]).reset_index(drop=True)
        if len(x) != len(y):
            return f"{file}: {len(x)} rows against {len(y)}"
        if len(x) and not x.equals(y):
            row = next(i for i in range(len(x)) if not x.iloc[i].equals(y.iloc[i]))
            return f"{file} row {row}: {x.iloc[row].to_dict()} against {y.iloc[row].to_dict()}"
    return None


def equivalence(only: list[str], keep: bool) -> int:
    results = {}
    folder = OUT / "equivalence"
    for run in chosen([r for r in select_runs() if r.hours == "now" and pair_row(r.slot, r.base)], only):
        sym = broker_symbol(run.base)
        built = execute(
            run.name + "-builtin",
            sym,
            run_inputs(run, builtin=True),
            EQUIVALENCE,
            folder / (run.name + "-builtin"),
            keep,
        )
        typed = execute(run.name + "-inputs", sym, run_inputs(run), EQUIVALENCE, folder / (run.name + "-inputs"), keep)
        say(built)
        say(typed)
        problems = built["problems"] + typed["problems"]
        diff = compare(folder / (run.name + "-builtin"), folder / (run.name + "-inputs"))
        results[f"{run.slot} {run.base}"] = {
            "same": not problems and diff is None,
            "trades": built["trades"],
            "detail": "; ".join(problems) or diff or "",
        }
        print(
            f"   {run.slot} {run.base}: {'same' if results[f'{run.slot} {run.base}']['same'] else 'DIFFERS'} "
            f"{results[f'{run.slot} {run.base}']['detail'][:200]}",
            flush=True,
        )
    file = folder / "result.json"
    old = json.loads(file.read_text()) if file.exists() else {}
    old.update(results)
    file.write_text(json.dumps(old, indent=1))
    return 0 if all(v["same"] for v in results.values()) else 1


def equivalent(slot: str, base: str) -> bool:
    """A pair with built-in settings is only run with typed-in settings once both were seen to trade the same."""
    if pair_row(slot, base) is None:
        return True
    file = OUT / "equivalence" / "result.json"
    result = json.loads(file.read_text()) if file.exists() else {}
    return bool(result.get(f"{slot} {base}", {}).get("same"))


def select(only: list[str], keep: bool) -> int:
    folder = OUT / "select"
    for run in chosen(select_runs(), only):
        if not equivalent(run.slot, run.base):
            print(f"{run.name:32s} skipped: its typed-in settings were not seen to equal the built-in ones")
            continue
        say(execute(run.name, broker_symbol(run.base), run_inputs(run), CHOOSE, folder / run.name, keep))
    return 0


def select_scores() -> dict:
    """Each run of the choosing period: its health, its trades' score, and for a new block its verdict."""
    out = {}
    for run in select_runs():
        folder = OUT / "select" / run.name
        if not (folder / "health.json").exists():
            continue
        health = json.loads((folder / "health.json").read_text())
        trades = load(folder)
        labels = hours_of(trades, run.slot, run.base)
        part = trades[labels == run.hours] if len(trades) else trades
        s = score(part)
        fails = health["problems"] + ([] if run.hours == "now" else choose_fails(s))
        # a later-entries run (E1) also takes today's trades; any other run enters only in its own hours
        outside = (
            len(trades[(labels != run.hours) & (labels != "now")]) if run.hours == "later" else len(trades) - len(part)
        )
        if outside:
            fails.append(f"{outside} trades outside the hours under test")
        out[run.name] = {
            "slot": run.slot,
            "base": run.base,
            "hours": run.hours,
            "score": s,
            "now_fails": choose_fails(s) if run.hours == "now" else [],
            "fails": fails,
            "passed": run.hours != "now" and not fails,
        }
    return out


def holdout_runs(scores: dict) -> list[Run]:
    """The current hours of every pair, and of each pair with new hours that passed, the current hours joined."""
    runs = []
    for slot, base in PAIRS:
        runs.append(Run(run_name(slot, base, "now"), slot, base, "now", {}))
        passed = [v["hours"] for v in scores.values() if v["slot"] == slot and v["base"] == base and v["passed"]]
        if not passed:
            continue
        if slot in ZONE_SLOTS:
            start, end = zone_window(slot, base)
            first, last, joined = joined_window(start, end, [BLOCK[h] for h in passed])
            if joined:
                runs.append(
                    Run(
                        run_name(slot, base, "joined"),
                        slot,
                        base,
                        "joined",
                        {f"{slot}_SessionStart": hhmm(first), f"{slot}_SessionEnd": hhmm(last)},
                    )
                )
        else:
            window = {f"{slot}_{k}": v for k, v in LATER[slot].items()}
            runs.append(Run(run_name(slot, base, "joined"), slot, base, "joined", window))
    return runs


def holdout(only: list[str], keep: bool) -> int:
    scores = select_scores()
    if not scores:
        print("run `select` first")
        return 1
    folder = OUT / "holdout"
    for run in chosen(holdout_runs(scores), only):
        say(execute(run.name, broker_symbol(run.base), run_inputs(run), HOLDOUT, folder / run.name, keep))
    return 0


def holdout_parts(slot: str, base: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame] | None:
    """(current hours, joined, the joined run's trades in the new hours) on the holdout; None without a joined run."""
    held = OUT / "holdout"
    now_dir, joined_dir = held / run_name(slot, base, "now"), held / run_name(slot, base, "joined")
    if not (now_dir / "health.json").exists() or not (joined_dir / "health.json").exists():
        return None
    now, joined = load(now_dir), load(joined_dir)
    added = joined[hours_of(joined, slot, base) != "now"] if len(joined) else joined
    return now, joined, added


def holdout_verdict(slot: str, base: str) -> list[str] | None:
    """Why a pair's new hours fail the holdout (empty: they pass); None when none reached it."""
    parts = holdout_parts(slot, base)
    if parts is None:
        return None
    now, joined, added = parts
    return holdout_fails(score(added), score(joined), score(now))


def ticks(only: list[str], keep: bool) -> int:
    """Only the new hours that passed the holdout, with the current hours, on every real tick."""
    runs = [r for r in holdout_runs(select_scores()) if r.hours == "joined" and holdout_verdict(r.slot, r.base) == []]
    if not runs:
        print("no new hours passed the holdout: nothing to run on real ticks")
        return 0
    runs += [Run(run_name(r.slot, r.base, "now"), r.slot, r.base, "now", {}) for r in runs]
    folder = OUT / "ticks"
    for run in chosen(runs, only):
        say(
            execute(
                run.name,
                broker_symbol(run.base),
                run_inputs(run),
                TICKS,
                folder / run.name,
                keep,
                model=MODEL_REAL_TICKS,
            )
        )
    return 0


def portfolio(only: list[str], keep: bool) -> int:
    """The owner's own settings (every engine on, the low-balance caps) on the holdout with 100 USD: what the
    current hours would have done to such an account. The same with new hours needs per-pair windows in the EA."""
    inputs = read_set(OWNER_PRESET)
    inputs.update({k: v for k, v in e2e.BASE.items() if not k.endswith("_Symbols")})
    folder = OUT / "portfolio" / "owner-now"
    say(execute("owner-now", "XAUUSDm", inputs, HOLDOUT, folder, keep, deposit=OWNER_DEPOSIT))
    return 0


# ----------------------------------------------------------------------------- the report


def fmt_pf(v: float) -> str:
    return "inf" if math.isinf(v) else f"{v:.2f}"


def row_of(label: str, s: dict, verdict: str) -> str:
    return (
        f"| {label} | {s['trades']} | {s['win_rate'] * 100:.0f}% | {fmt_pf(s['profit_factor'])} | "
        f"{s['avg_r']:+.2f} | {s['total_r']:+.1f} | {s['t']:.2f} | {s['stressed_r']:+.1f} | "
        f"{s['drawdown_pct']:.1f}% | {verdict} |"
    )


def hours_label(slot: str, base: str, hours: str) -> str:
    if hours == "now":
        if slot in ZONE_SLOTS:
            start, end = zone_window(slot, base)
            return f"current {hhmm(start)}-{hhmm(end)} UTC"
        clock, entry_end = e1_window(slot, base)
        return f"current, entries to {hhmm(entry_end)} {clock}"
    if hours == "later":
        return "later entries: " + ", ".join(f"{k} {v}" for k, v in LATER[slot].items())
    b = BLOCK[hours]
    return f"{b.label} {hhmm(b.start)}-{hhmm(b.end)} UTC"


def report() -> str:
    scores = select_scores()
    eq_file = OUT / "equivalence" / "result.json"
    eq = json.loads(eq_file.read_text()) if eq_file.exists() else {}
    lines = [
        "# More forex hours: the check",
        "",
        "Strategy Tester in the lab terminal, the Exness demo server's history, OHLC M1, 10,000 USD at 0.5% risk, one",
        "trade a day and one open per pair, news blackout from the recorded calendar, loss limits opened up. One",
        "engine on one pair per run, entering only in the hours named. R and net are after the spread and swaps of",
        "the history; no commission (Exness Standard). Tester trades are simulated; no broker order was placed.",
        "",
        f"Choosing period {CHOOSE[0]} to {CHOOSE[1]}; holdout {HOLDOUT[0]} to {HOLDOUT[1]}.",
        "",
        f"A block of new hours passes the choosing period with at least {MIN_TRADES} trades, profit factor after costs",
        f">= {gate.GATE_PROFIT_FACTOR}, t >= {gate.GATE_T_STAT}, still profitable with the spread "
        f"{gate.SPREAD_STRESS}x wider, drawdown <= {gate.GATE_MAX_DRAWDOWN_PCT:.0f}% at "
        f"{gate.GATE_RISK_PCT}% risk (the numbers of PRD 9.3). The current hours are measured on the same scale.",
        "",
        "## Equivalence of built-in and typed-in pair settings",
        "",
    ]
    for key, v in sorted(eq.items()):
        lines.append(
            f"- {key}: {'same trades and decisions' if v['same'] else 'DIFFERENT: ' + v['detail']}"
            f" ({v['trades']} trades, {EQUIVALENCE[0]} to {EQUIVALENCE[1]})"
        )
    if not eq:
        lines.append("- not run")
    lines += ["", "## Choosing period", ""]
    head = [
        "| Hours | Trades | Win | PF | Avg R | Total R | t | R at 1.5x spread | Drawdown | Verdict |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for slot, base in PAIRS:
        rows = [v for v in scores.values() if v["slot"] == slot and v["base"] == base]
        if not rows:
            continue
        lines += [f"### {slot} {base}", "", *head]
        for v in rows:
            if v["hours"] == "now":
                verdict = "meets the bar" if not v["now_fails"] else "misses: " + "; ".join(v["now_fails"])
            else:
                verdict = "**passes**" if v["passed"] else "fails: " + "; ".join(v["fails"])
            lines.append(row_of(hours_label(slot, base, v["hours"]), v["score"], verdict))
        lines.append("")
    lines += ["## Holdout", ""]
    held = OUT / "holdout"
    windows = {r.name: r.window for r in holdout_runs(scores)}
    any_holdout = False
    for slot, base in PAIRS:
        now_dir, joined_dir = held / run_name(slot, base, "now"), held / run_name(slot, base, "joined")
        if not (now_dir / "health.json").exists():
            continue
        any_holdout = True
        now = load(now_dir)
        lines += [f"### {slot} {base}", "", *head]
        lines.append(row_of(hours_label(slot, base, "now"), score(now), ""))
        parts = holdout_parts(slot, base)
        if parts is not None:
            _, joined, added = parts
            fails = holdout_fails(score(added), score(joined), score(now))
            window = ", ".join(f"{k} {v}" for k, v in windows.get(joined_dir.name, {}).items())
            lines.append(
                row_of(
                    f"current with the new hours ({window})",
                    score(joined),
                    "**passes**" if not fails else "fails: " + "; ".join(fails),
                )
            )
            lines.append(row_of("... of which the new hours", score(added), ""))
        lines.append("")
    if not any_holdout:
        lines += ["Not run yet.", ""]
    for stage, title in (
        ("ticks", "Real ticks (information only, 3 months)"),
        ("portfolio", "The owner's low-balance settings, 100 USD, holdout"),
    ):
        folder = OUT / stage
        runs = sorted(p for p in folder.glob("*") if (p / "health.json").exists()) if folder.exists() else []
        if not runs:
            continue
        lines += [f"## {title}", "", *head]
        for p in runs:
            health = json.loads((p / "health.json").read_text())
            lines.append(row_of(p.name, score(load(p)), "; ".join(health["problems"]) or ""))
        lines.append("")
    return "\n".join(lines) + "\n"


def plan() -> None:
    runs = select_runs()
    for run in runs:
        window = ", ".join(f"{k}={v}" for k, v in run.window.items()) or "the current hours"
        built = " (built-in settings typed in)" if pair_row(run.slot, run.base) else ""
        print(f"{run.name:28s} {broker_symbol(run.base):9s} {window}{built}")
    print(f"{len(runs)} runs in the choosing period {CHOOSE[0]} to {CHOOSE[1]}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["plan", "equivalence", "select", "holdout", "ticks", "portfolio", "report"])
    parser.add_argument("--only", action="append", default=[], help="a run's name, or an engine-pair like e2-eurusd")
    parser.add_argument("--keep", action="store_true", help="skip runs that already finished cleanly")
    args = parser.parse_args(argv)
    if args.stage == "plan":
        plan()
        return 0
    if args.stage == "report":
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "report.md").write_text(report())
        (OUT / "select-scores.json").write_text(json.dumps(select_scores(), indent=1, default=str))
        print(OUT / "report.md")
        return 0
    prepare()
    stage = {"equivalence": equivalence, "select": select, "holdout": holdout, "ticks": ticks, "portfolio": portfolio}
    return stage[args.stage](args.only, args.keep)


if __name__ == "__main__":
    sys.exit(main())
