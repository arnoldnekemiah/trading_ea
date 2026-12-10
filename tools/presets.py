"""Write the shipped preset files (EA-FR-49): mql5/Presets/Neke/<broker>-<account type>.set.

    python -m tools.presets

A preset carries the symbol mapping, the spread caps and the engine settings. The values are the EA's own
defaults (PRD 7.2 and 7.4) read from the input declarations, so a preset can never drift from the code; only the
broker's part (symbol names, spread caps) is added here. Every engine stays switched OFF until it passes the
gate of PRD 9.3.

VARIANTS are shipped presets too: a broker preset with other risk settings (PRD 16 B33), engines still off.
The owner's own presets (PERSONAL, engines on) go to build/presets/ and never ship.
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
        # PRD 16 B55: the two US indices of E7 and E8 (both engines off), capped at about 2.5 times the spread the
        # broker's bars record in the cash session at the engines' decisions (median from 2025-06 on: USTECm 192
        # points, highest 360; US500m 64, highest 129)
        "InpSymbolMap": "XAUUSD=XAUUSDm,EURUSD=EURUSDm,GBPUSD=GBPUSDm,USDJPY=USDJPYm,BTCUSD=BTCUSDm,USTEC=USTECm,"
        "US500=US500m",
        "InpMaxSpreadPoints": "XAUUSD=300,EURUSD=15,GBPUSD=18,USDJPY=17,BTCUSD=7704,USTEC=500,US500=160",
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
    "NK_SCALP_PULLBACK": 0,
    "NK_SCALP_BURST": 1,
    "NK_SCALP_ALWAYS": 0,
    "NK_SCALP_OVERLAP": 1,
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
# nor the Strategy Tester's own inputs (PRD 16 B42): they do nothing on a chart, and a customer's preset should
# not carry "TesterMode = Auto". In the tester an input a .set file leaves out keeps the EA's default
TESTER_ONLY = (
    "InpTesterServerUtcOffsetHours",
    "InpTesterServerDst",
    "InpTesterMode",
    "InpTesterJournal",
    "InpDevRestartMinutes",
)


# Strategy Tester input sets: the broker preset with ONE engine switched on. They are development files, written
# to build/ (never committed, never shipped): a shipped preset keeps every engine off until it passes the gate.
TESTER_ENGINES = {"e1u": "E1U_Enable", "e1l": "E1L_Enable", "e2": "E2_Enable"}

ENGINES = ("E1L", "E1U", "E2", "E3", "E5", "E6", "E7", "E8")  # every engine; the owner's own presets turn them all on

# Shipped variants of a broker preset (PRD 16 B33): other risk and count settings, every engine still OFF (a shipped
# preset never switches one on; the packager refuses it too). The customer switches on the engines they choose.
VARIANTS = {
    # owner's choice of 2026-11-19: low balances, as many trades as the engines find, scalping included
    "exness-low-balance": (
        "exness-standard",
        {
            # how often: each engine counts its own trades per pair (trading_bot's more_trades profile, 2026-11-13)
            "InpMaxTradesPerSymbolPerDay": "5",
            "InpTradesPerDayScope": str(ENUMS["NK_SCOPE_ENGINE_PAIR"]),
            "InpMaxOpenTradesPerSymbol": "2",
            "InpMaxOpenTradesTotal": "8",
            "InpNewsMinutesBefore": "15",
            "InpNewsMinutesAfter": "15",
            # small accounts: 0.5% is below 0.01 lot there, so trade 0.01 lot while it risks at most 10%; the
            # lot grows by itself with the balance (0.5% of equity) once 0.5% buys more than 0.01.
            # 10 and 20 since 0.12.0 (PRD 16 B46; 20 and 40 before): on 2026-11-30 and 2026-12-01 the owner's
            # real account of under 50 USD lost 17% to 20% on each of three stop-outs, and 40% in one day
            "InpMinLotMaxRiskPct": "10",
            # loss limits loose enough for two minimum-lot losses in a day ...
            "InpMaxDailyLossPct": "20",
            "InpMaxDrawdownPct": "60",
            # ... and held: no trade whose stop-out would pass one (B46)
            "InpEntryWithinLossLimits": "true",
            # no cap on the open risk: one minimum lot may be 10% here, and the standard 2% cap (PRD 16 B40)
            # would refuse every trade
            "InpMaxOpenRiskPct": "0",
        },
    ),
}

# what each shipped preset is for (the package's READ ME FIRST.txt)
PURPOSE = {
    "exness-standard": "Exness Standard accounts",
    "exness-low-balance": "Exness Standard, small balances: larger risks, read the install guide first",
}

# The owner's own presets: a shipped preset with engines switched on. Like the tester sets they are written to
# build/ only, never committed, never shipped: none of the engines has passed the gate.
PERSONAL = {
    # the low-balance preset with every engine on its shipped symbol list (E1U on XAUUSD is trading_bot's gold
    # scalper): what the owner runs on the demo since 2026-11-19; E7 and E8 on too since 2026-12-09 (owner's word:
    # "all engines true by default up to E8")
    "exness-low-balance": ("exness-low-balance", {f"{e}_Enable": "true" for e in ENGINES}),
}


def changed(name: str, inputs: dict, changes: dict) -> dict:
    unknown = sorted(set(changes) - set(inputs))
    if unknown:
        raise KeyError(f"{name}: not an input of the EA: {', '.join(unknown)}")
    return {**inputs, **changes}


def shipped_inputs(name: str) -> dict:
    """A shipped preset: a broker's, or a variant of one. It never switches an engine on."""
    if name in BROKERS:
        inputs = {k: v for k, v in default_inputs().items() if k not in NOT_IN_PRESETS and k not in TESTER_ONLY}
        return changed(name, inputs, BROKERS[name])
    broker, changes = VARIANTS[name]
    on = sorted(k for k, v in changes.items() if k.endswith("_Enable") and str(v).lower() == "true")
    if on:
        raise ValueError(f"{name}: a shipped preset keeps every engine off, not {', '.join(on)}")
    return changed(name, shipped_inputs(broker), changes)


def personal_inputs(name: str) -> dict:
    base, changes = PERSONAL[name]
    return changed(name, shipped_inputs(base), changes)


def main() -> int:
    for name in [*BROKERS, *VARIANTS]:
        inputs = shipped_inputs(name)
        target = ROOT / "mql5" / "Presets" / "Neke" / f"{name}.set"
        write_set_file(target, inputs)
        print(f"{target.relative_to(ROOT)}: {len(inputs)} inputs")
        if name not in BROKERS:
            continue
        for short, enable in TESTER_ENGINES.items():
            tester = dict(inputs)
            tester[enable] = "true"
            target = ROOT / "build" / "tester-sets" / f"neke-tester-{short}-{name}.set"
            write_set_file(target, tester)
            print(f"{target.relative_to(ROOT)}: {enable} on (Strategy Tester only)")
    for name in PERSONAL:
        target = ROOT / "build" / "presets" / f"{name}.set"
        write_set_file(target, personal_inputs(name))
        print(f"{target.relative_to(ROOT)}: the owner's own preset (never shipped)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
