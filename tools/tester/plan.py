"""Strategy Tester runs as files (PRD 9.2): the .ini a run is started with, the .set of its inputs, and the
windows of the walk-forward (optimise on 12 months, test the next 3, rolling, never touching the last 12 months,
which are the holdout and are run once)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

MODEL_REAL_TICKS = 4  # "Every tick based on real ticks"
MODEL_OHLC_M1 = 1
EXPERT = "Neke\\NeketraderEA.ex5"


@dataclass(frozen=True)
class Window:
    optimise_from: date
    optimise_to: date  # exclusive
    test_from: date
    test_to: date  # exclusive


def add_months(d: date, months: int) -> date:
    index = d.year * 12 + (d.month - 1) + months
    return date(index // 12, index % 12 + 1, 1)


def walk_forward_windows(
    data_from: date, data_to: date, optimise_months: int = 12, test_months: int = 3, holdout_months: int = 12
) -> tuple[list[Window], tuple[date, date]]:
    """(the rolling windows, the holdout period). Months are calendar months; `data_to` is exclusive. No window
    reaches into the holdout."""
    start = date(data_from.year, data_from.month, 1)
    if data_from.day != 1:
        start = add_months(start, 1)
    end = date(data_to.year, data_to.month, 1)
    holdout_from = add_months(end, -holdout_months)
    windows = []
    cursor = start
    while True:
        optimise_to = add_months(cursor, optimise_months)
        test_to = add_months(optimise_to, test_months)
        if test_to > holdout_from:
            break
        windows.append(Window(cursor, optimise_to, optimise_to, test_to))
        cursor = add_months(cursor, test_months)
    return windows, (holdout_from, end)


def format_value(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def set_file_text(inputs: dict, ranges: dict[str, tuple] | None = None) -> str:
    """The text of a .set file. `ranges`: input -> (start, step, stop) for an optimisation."""
    lines = ["; Neketrader EA inputs, written by tools/tester/plan.py"]
    for name, value in inputs.items():
        if ranges and name in ranges:
            start, step, stop = ranges[name]
            lines.append(
                f"{name}={format_value(value)}||{format_value(start)}||{format_value(step)}||{format_value(stop)}||Y"
            )
        else:
            lines.append(f"{name}={format_value(value)}")
    return "\r\n".join(lines) + "\r\n"


def write_set_file(path: Path, inputs: dict, ranges: dict[str, tuple] | None = None) -> None:
    """MetaTrader reads .set files as UTF-16 with a byte-order mark."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\xff\xfe" + set_file_text(inputs, ranges).encode("utf-16-le"))


def tester_ini(
    symbol: str,
    period: str,
    date_from: date,
    date_to: date,
    set_name: str,
    report: str,
    deposit: float = 10_000.0,
    currency: str = "USD",
    leverage: int = 100,
    model: int = MODEL_REAL_TICKS,
    optimisation: int = 0,
    shutdown: bool = True,
    expert: str = EXPERT,
) -> str:
    """The [Tester] start configuration of one run. `set_name`: a file in MQL5/Profiles/Tester; `report`: the
    report file, relative to the terminal's data folder. optimisation: 0 = a single run, 2 = the genetic search."""
    lines = [
        "[Tester]",
        f"Expert={expert}",
        f"ExpertParameters={set_name}",
        f"Symbol={symbol}",
        f"Period={period}",
        f"Model={model}",
        "ExecutionMode=0",
        f"Optimization={optimisation}",
        "OptimizationCriterion=6",
        f"FromDate={date_from:%Y.%m.%d}",
        f"ToDate={date_to:%Y.%m.%d}",
        "ForwardMode=0",
        f"Deposit={deposit:g}",
        f"Currency={currency}",
        f"Leverage=1:{leverage}",  # as a ratio: a bare number is ignored and the run is at 1:100 (found 2026-12-03)
        "ProfitInPips=0",
        f"Report={report}",
        "ReplaceReport=1",
        f"ShutdownTerminal={1 if shutdown else 0}",
    ]
    return "\r\n".join(lines) + "\r\n"
