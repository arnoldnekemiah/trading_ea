"""The walk-forward of PRD 9.2 as a plan: for one engine, the rolling windows (optimise on 12 months, test the
next 3; the last 12 months are the holdout and are never optimised on), a .set file with the optimisation ranges
for each window, and the commands of every step.

    python -m tools.tester.walkforward --engine E1U --symbol XAUUSDm --from 2023-01-02 --to 2026-10-19 \
        --out out/tester/e1u

It writes files and prints the steps; it starts nothing. The optimisation itself is run by the owner in
MetaTrader's Strategy Tester (criterion "Custom max": the EA's OnTester returns its total R), because choosing a
setting is a judgement the lab makes with stability in mind, not the single best pass. The test windows and the
holdout are then run with `tools.tester.run`, and `tools.reports.gate` fills the gate table.

The ranges are the lab's own grids for each engine (the old bot's research/grids.py), as far as an optimiser's
start/step/stop can express them.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from tools.presets import default_inputs
from tools.tester.e2e import STANDARD_COUNTS
from tools.tester.plan import walk_forward_windows, write_set_file
from tools.tester.run import read_set

ROOT = Path(__file__).resolve().parents[2]
PRESET = ROOT / "mql5" / "Presets" / "Neke" / "exness-standard.set"

# input -> (start, step, stop): what the lab varied for each engine
RANGES: dict[str, dict[str, tuple]] = {
    "E1U": {"E1U_Stop": (0, 1, 1), "E1U_RR": (1.5, 0.5, 3.0)},
    "E1L": {"E1L_BufferAtr": (0.0, 0.2, 0.2), "E1L_Stop": (0, 2, 2), "E1L_RR": (1.0, 0.5, 2.0),
            "E1L_TrendFilter": (0, 1, 1), "E1L_MaxRangeAtr": (0.0, 5.0, 5.0)},
    "E2": {"E2_DisplacementAtr": (1.2, 0.4, 2.0), "E2_Confirm": (0, 1, 1), "E2_TrendFilter": (0, 1, 1),
           "E2_RR": (1.5, 0.5, 3.0), "E2_MaxZoneAgeBars": (48, 48, 96)},
}
PERIOD = {"E1U": "M5", "E1L": "M15", "E2": "M15"}


def plan(engine: str, symbol: str, data_from: date, data_to: date, out: Path) -> list[str]:
    """Write the per-window .set files into `out` and return the steps as text lines."""
    windows, holdout = walk_forward_windows(data_from, data_to)
    inputs = read_set(PRESET) if PRESET.exists() else {k: str(v) for k, v in default_inputs().items()}
    inputs.update(STANDARD_COUNTS)  # one trade a pair a day, as every validation run (PRD 16 B40)
    inputs["InpGroupExits"] = "false"
    inputs[f"{engine}_Enable"] = "true"
    period = PERIOD[engine]
    out.mkdir(parents=True, exist_ok=True)
    lines = [f"Walk-forward of {engine} on {symbol} {period}: {len(windows)} windows; "
             f"holdout {holdout[0]} to {holdout[1]} (run once, at the end)", ""]
    if not windows:
        lines.append("Not enough data for one window of 12 + 3 months before the holdout.")
        return lines
    for k, w in enumerate(windows, start=1):
        set_name = f"{engine.lower()}-wf{k}-optimise.set"
        write_set_file(out / set_name, inputs, RANGES[engine])
        lines += [
            f"Window {k}",
            f"  1. Optimise {w.optimise_from} to {w.optimise_to} in MetaTrader's Strategy Tester:",
            f"     load {out / set_name},",
            f"     symbol {symbol}, {period}, every tick based on real ticks, criterion Custom max.",
            f"     Save the chosen inputs as {out / f'{engine.lower()}-wf{k}-chosen.set'}.",
            f"  2. Test {w.test_from} to {w.test_to}:",
            f"     python -m tools.tester.run --symbol {symbol} --period {period} --from {w.test_from} --to {w.test_to}"
            f" --set {out / f'{engine.lower()}-wf{k}-chosen.set'} --out {out / f'wf{k}'}",
            "",
        ]
    folders = " ".join(str(out / f"wf{k}") for k in range(1, len(windows) + 1))
    lines += [
        "Holdout (once, with the settings of the last window)",
        f"  python -m tools.tester.run --symbol {symbol} --period {period} --from {holdout[0]} --to {holdout[1]}"
        f" --set {out / f'{engine.lower()}-wf{len(windows)}-chosen.set'} --out {out / 'holdout'}",
        "",
        "Gate table (docs/validation.md)",
        f"  python -m tools.reports.gate --walk-forward {folders} --holdout {out / 'holdout'}",
    ]
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", required=True, choices=sorted(RANGES))
    parser.add_argument("--symbol", required=True, help="the broker's symbol, e.g. XAUUSDm")
    parser.add_argument("--from", dest="data_from", required=True, type=date.fromisoformat)
    parser.add_argument("--to", dest="data_to", required=True, type=date.fromisoformat)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    print("\n".join(plan(args.engine, args.symbol, args.data_from, args.data_to, args.out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
