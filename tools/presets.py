"""Write the shipped preset files (EA-FR-49): mql5/Presets/Neke/<broker>-<account type>.set.

    python -m tools.presets

A preset carries the symbol mapping, the spread caps and the engine settings. The values are the EA's own
defaults (PRD 7.2 and 7.4) read from the input declarations, so a preset can never drift from the code; only the
broker's part (symbol names, spread caps) is added here. Every engine stays switched OFF until it passes the
gate of PRD 9.3.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from tools.tester.plan import write_set_file

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [
    ROOT / "mql5" / "Experts" / "Neke" / "NeketraderEA.mq5",
    ROOT / "mql5" / "Include" / "Neke" / "EngineInputs.mqh",
]
INPUT = re.compile(r"^input\s+(?!group)[A-Za-z_0-9]+\s+([A-Za-z_0-9]+)\s*=\s*(.+?);")

BROKERS = {
    # Exness Standard: gold is XAUUSDm, 3 digits, 1 point = $0.001; cap from the lab of 2026-10-19
    # Exness Standard: the symbols trading_bot traded (gold, the three forex pairs, BTCUSD as the one crypto pair)
    # and its spread caps (config/risk.yaml; gold's from the lab of 2026-10-19). Every engine stays off; enabling
    # one trades the symbols in its list, each with its own built-in settings (PRD section 16 B28-B29).
    "exness-standard": {
        "InpSymbolMap": "XAUUSD=XAUUSDm,EURUSD=EURUSDm,GBPUSD=GBPUSDm,USDJPY=USDJPYm,BTCUSD=BTCUSDm",
        "InpMaxSpreadPoints": "XAUUSD=300,EURUSD=15,GBPUSD=18,USDJPY=17,BTCUSD=7704",
        "E1L_Symbols": "XAUUSD,EURUSD,GBPUSD,USDJPY",
        "E1U_Symbols": "XAUUSD,BTCUSD",
        "E2_Symbols": "XAUUSD,EURUSD,GBPUSD,USDJPY",
        "E3_Symbols": "XAUUSD,EURUSD,GBPUSD,USDJPY",
        "E5_Symbols": "USDJPY",
    },
}

ENUMS = {
    "NK_PAIRS_BUILTIN": 0,
    "NK_PAIRS_INPUTS": 1,
    "NK_TZ_UTC": 0,
    "NK_TZ_LONDON": 1,
    "NK_TZ_NEWYORK": 2,
    "NK_DST_NONE": 0,
    "NK_DST_EU": 1,
    "NK_DST_US": 2,
    "NK_DAY_UTC": 0,
    "NK_DAY_BROKER": 1,
    "NK_SCOPE_PAIR": 0,
    "NK_SCOPE_ENGINE_PAIR": 1,
    "NK_STOP_RANGE_MID": 0,
    "NK_STOP_RANGE_OPPOSITE": 1,
    "NK_STOP_ATR": 2,
    "NK_TREND_NONE": 0,
    "NK_TREND_EMA": 1,
    "NK_HTF_NONE": 0,
    "NK_HTF_H1": 1,
    "NK_HTF_H4": 2,
    "NK_CONFIRM_TOUCH": 0,
    "NK_CONFIRM_REJECTION": 1,
    "NK_MODE_OFF": 0,
    "NK_MODE_WATCH": 1,
    "NK_MODE_APPROVE": 2,
    "NK_MODE_AUTO": 3,
    "PERIOD_M1": 1,
    "PERIOD_M5": 5,
    "PERIOD_M15": 15,
    "PERIOD_M30": 30,
    "PERIOD_H1": 16385,
    "PERIOD_H4": 16388,
}


def default_inputs() -> dict:
    """Every input of the EA with its default, in declaration order."""
    out = {}
    for source in SOURCES:
        for line in source.read_text().splitlines():
            m = INPUT.match(line.strip())
            if not m:
                continue
            name, value = m.group(1), m.group(2).strip()
            if value.startswith('"'):
                value = value.strip('"')
            elif value in ENUMS:
                value = ENUMS[value]
            out[name] = value
    return out


# never in a preset: loading one must not wipe the customer's licence key
NOT_IN_PRESETS = ("InpLicenceKey", "InpLicenceServerUrl")


# Strategy Tester input sets: the broker preset with ONE engine switched on. They are development files, written
# to build/ (never committed, never shipped): a shipped preset keeps every engine off until it passes the gate.
TESTER_ENGINES = {"e1u": "E1U_Enable", "e1l": "E1L_Enable", "e2": "E2_Enable"}


def main() -> int:
    for broker, extra in BROKERS.items():
        inputs = {k: v for k, v in default_inputs().items() if k not in NOT_IN_PRESETS}
        inputs.update(extra)
        target = ROOT / "mql5" / "Presets" / "Neke" / f"{broker}.set"
        write_set_file(target, inputs)
        print(f"{target.relative_to(ROOT)}: {len(inputs)} inputs")
        for short, enable in TESTER_ENGINES.items():
            tester = dict(inputs)
            tester[enable] = "true"
            target = ROOT / "build" / "tester-sets" / f"neke-tester-{short}-{broker}.set"
            write_set_file(target, tester)
            print(f"{target.relative_to(ROOT)}: {enable} on (Strategy Tester only)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
