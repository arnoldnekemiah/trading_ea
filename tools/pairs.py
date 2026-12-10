"""The built-in per-pair settings of the engines (owner decision 2026-11-18, PRD section 16 B28-B29): forex pairs
and BTCUSD trade with the settings the trading_bot project used for them.

    python -m tools.pairs reference    # needs the old bot: resolve every setting from its configs and lab results
    python -m tools.pairs mql5         # from the committed table: write mql5/Include/Neke/PairSettings.mqh

Where each pair's settings come from, in the old repo:
  - what trading_bot ran live: its strategy config with that pair's overrides (config/strategies/<engine>.yaml);
  - otherwise the settings its lab chose for that pair (config/lab/main.json, scalp_btc.json), applied over the
    engine's config defaults, as trading_bot's own scalping options did (bot/scalping.py pair_params);
validated and completed by the reference's own parameter models, so every value is spelled out.

The table is committed (tests/fixtures/pair_settings.json) so the EA builds and CI runs without the old repo.
Symbols that are not in the table (gold, for the engines whose inputs already are its preset) use the inputs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "tests" / "fixtures" / "pair_settings.json"
TARGET = ROOT / "mql5" / "Include" / "Neke" / "PairSettings.mqh"

# EA slot -> (reference strategy, timeframe)
SLOTS = {
    "E1L": ("session_breakout", "M15"),
    "E1U": ("scalp_breakout", "M5"),
    "E2": ("order_block", "M15"),
    "E3": ("supply_demand", "M15"),
    "E5": ("volume_profile", "M15"),
}

# (slot, our symbol, source): "yaml" = trading_bot's live config for that pair; "lab:<file>" = its lab's choice
ENTRIES = [
    ("E1L", "EURUSD", "lab:main"),
    ("E1L", "GBPUSD", "lab:main"),
    ("E1L", "USDJPY", "lab:main"),
    ("E1U", "BTCUSD", "lab:scalp_btc"),
    ("E2", "EURUSD", "lab:main"),
    ("E2", "GBPUSD", "lab:main"),
    ("E2", "USDJPY", "lab:main"),
    ("E3", "XAUUSD", "lab:main"),
    ("E3", "EURUSD", "lab:main"),
    ("E3", "GBPUSD", "lab:main"),
    ("E3", "USDJPY", "lab:main"),
    ("E5", "XAUUSD", "lab:main"),
    ("E5", "EURUSD", "lab:main"),
    ("E5", "GBPUSD", "lab:main"),
    ("E5", "USDJPY", "yaml"),
]

# the symbols' specifications on Exness Standard (recorded by the old repo; the EA reads the live ones)
SPECS = {
    "XAUUSD": (3, 0.001),
    "EURUSD": (5, 0.00001),
    "GBPUSD": (5, 0.00001),
    "USDJPY": (3, 0.001),
    "BTCUSD": (2, 0.01),
    "USTEC": (2, 0.01),  # PRD 16 B55: the index CFDs of E7 and E8 (Exness: USTECm, US500m)
    "US500": (2, 0.01),
}


def nest(dotted: dict) -> dict:
    out: dict = {}
    for key, value in dotted.items():
        node = out
        parts = key.split(".")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value
    return out


def resolve() -> list[dict]:
    from tools.parity import reference as ref

    ref._load()
    import yaml
    from bot.config import PARAMS_BY_STRATEGY, deep_merge

    rows = []
    for slot, symbol, source in ENTRIES:
        strategy, timeframe = SLOTS[slot]
        cfg = yaml.safe_load((ref.REFERENCE_REPO / "config" / "strategies" / f"{strategy}.yaml").read_text())
        params = dict(cfg.get("defaults") or {})
        if source == "yaml":
            overrides = (cfg.get("overrides") or {}).get(symbol)
            if overrides is None:
                raise SystemExit(f"{strategy}.yaml has no overrides for {symbol}")
            params = deep_merge(params, overrides)
        else:
            lab = json.loads((ref.REFERENCE_REPO / "config" / "lab" / f"{source.split(':')[1]}.json").read_text())
            hit = [r for r in lab["results"] if r["strategy"] == strategy and r["symbol"] == symbol]
            if not hit:
                raise SystemExit(f"no lab result for {strategy} {symbol} in {source}")
            params = deep_merge(params, nest(hit[0]["params"]))
            verdict = hit[0].get("verdict")
        model = PARAMS_BY_STRATEGY[strategy].model_validate(params)
        rows.append(
            {
                "slot": slot,
                "symbol": symbol,
                "strategy": strategy,
                "timeframe": timeframe,
                "source": source,
                "verdict": verdict if source != "yaml" else "live in trading_bot",
                "params": model.model_dump(mode="json"),
            }
        )
    return rows


# ----------------------------------------------------------------------------- MQL5


TZ = {None: "NK_TZ_UTC", "Europe/London": "NK_TZ_LONDON", "America/New_York": "NK_TZ_NEWYORK"}
HTF = {"none": "NK_HTF_NONE", "h1": "NK_HTF_H1", "h4": "NK_HTF_H4"}


def num(v) -> str:
    if v is None:
        return "0.0"
    return repr(float(v))


def hhmm(v: str) -> str:
    h, m = v.split(":")
    return str(int(h) * 60 + int(m))


def mgmt(m: dict) -> list[str]:
    return [
        f"e.mgmt.breakeven_at_r = {num(m['breakeven_at_r'])};",
        f"e.mgmt.trail_atr_mult = {num(m['trail_atr_mult'])};",
        f"e.mgmt.trail_after_r = {num(m['trail_after_r'])};",
        f"e.mgmt.partial_tp_r = {num(m['partial_tp_r'])};",
        f"e.mgmt.partial_fraction = {num(m['partial_fraction'])};",
        f"e.mgmt.stale_after_bars = {int(m['stale_after_bars'] or 0)};",
        f"e.mgmt.stale_min_r = {num(m['stale_min_r'])};",
        f"e.mgmt.min_step_r = {num(m['min_step_r'])};",
    ]


def band(p: dict) -> list[str]:
    b = p.get("vol_band")
    if not b:
        return ["e.p.vol_band = false;"]
    return [
        "e.p.vol_band = true;",
        f"e.p.vol_lookback = {int(b['lookback_bars'])};",
        f"e.p.vol_min_pct = {num(b['min_percentile'])};",
        f"e.p.vol_max_pct = {num(b['max_percentile'])};",
    ]


def range_lines(p: dict) -> list[str]:
    stop = {"range_mid": "NK_STOP_RANGE_MID", "range_opposite": "NK_STOP_RANGE_OPPOSITE", "atr": "NK_STOP_ATR"}
    return [
        f"e.atr_period = {int(p['atr_period'])};",
        f"e.p.tz = {TZ[p['tz']]};",
        f"e.p.range_start = {hhmm(p['range_start_utc'])};",
        f"e.p.range_end = {hhmm(p['range_end_utc'])};",
        f"e.p.entry_end = {hhmm(p['entry_end_utc'])};",
        f"e.p.exit_time = {hhmm(p['exit_utc'])};",
        f"e.p.buffer_atr = {num(p['buffer_atr'])};",
        f"e.p.max_range_atr = {num(p['max_range_atr'])};",
        f"e.p.min_range_atr = {num(p['min_range_atr'])};",
        f"e.p.max_spread_stop_frac = {num(p['max_spread_stop_frac'])};",
        f"e.p.max_hold_minutes = {int(p['max_hold_minutes'] or 0)};",
        f"e.p.stop = {stop[p['sl']]};",
        f"e.p.sl_atr_mult = {num(p['sl_atr_mult'])};",
        f"e.p.rr = {num(p['rr'])};",
        f"e.p.target = {'NK_TARGET_PREV_DAY' if p['tp'] == 'prev_day' else 'NK_TARGET_RR'};",
        f"e.p.min_target_r = {num(p['min_target_r'])};",
        f"e.p.trend = {'NK_TREND_EMA' if p['trend_filter'] == 'ema' else 'NK_TREND_NONE'};",
        f"e.p.ema_period = {int(p['ema_period'])};",
        f"e.p.htf = {HTF[p['htf_trend']]};",
        *band(p),
        *mgmt(p["management"]),
    ]


def exit_lines(x: dict, target: bool = True) -> list[str]:
    return [
        f"e.p.rr = {num(x['rr'])};",
        *([f"e.p.min_target_r = {num(x['min_target_r'])};"] if target else []),
        f"e.p.sl_buffer_atr = {num(x['sl_buffer_atr'])};",
        f"e.p.min_stop_atr = {num(x['min_stop_atr'])};",
        f"e.p.max_stop_atr = {num(x['max_stop_atr'])};",
        f"e.p.max_hold_minutes = {int(x['max_hold_minutes'])};",
        f"e.p.exit_before_rollover = {'true' if x['exit_before_rollover'] else 'false'};",
        f"e.p.rollover_utc = {hhmm(x['rollover_utc'])};",
    ]


def session_lines(s: dict) -> list[str]:
    return [
        f"e.p.session_tz = {TZ[s['tz']]};",
        f"e.p.session_start = {hhmm(s['start_utc'])};",
        f"e.p.session_end = {hhmm(s['end_utc'])};",
    ]


def zone_lines(p: dict) -> list[str]:
    return [
        f"e.atr_period = {int(p['atr_period'])};",
        f"e.p.lookback_bars = {int(p['lookback_bars'])};",
        f"e.p.max_zone_age_bars = {int(p['max_zone_age_bars'])};",
        f"e.p.displacement_atr = {num(p['displacement_atr'])};",
        f"e.p.swing_len = {int(p['swing_len'])};",
        f"e.p.require_bos = {'true' if p['require_bos'] else 'false'};",
        f"e.p.base_max_candles = {int(p['base_max_candles'])};",
        f"e.p.base_max_range_atr = {num(p['base_max_range_atr'])};",
        f"e.p.confirm = {'NK_CONFIRM_REJECTION' if p['confirm'] == 'rejection' else 'NK_CONFIRM_TOUCH'};",
        f"e.p.trend = {'NK_TREND_EMA' if p['trend_filter'] == 'ema' else 'NK_TREND_NONE'};",
        f"e.p.ema_period = {int(p['ema_period'])};",
        f"e.p.htf = {HTF[p['htf_trend']]};",
        *session_lines(p["session"]),
        *band(p),
        f"e.p.target = {'NK_TARGET_STRUCTURE' if p['exit']['tp'] == 'structure' else 'NK_TARGET_RR'};",
        *exit_lines(p["exit"]),
        *mgmt(p["management"]),
    ]


def vp_lines(p: dict) -> list[str]:
    return [
        f"e.atr_period = {int(p['atr_period'])};",
        f"e.p.tz = {TZ[p['tz']]};",
        f"e.p.profile_start = {hhmm(p['profile_start_utc'])};",
        f"e.p.profile_end = {hhmm(p['profile_end_utc'])};",
        f"e.p.min_profile_fill = {num(p['min_profile_fill'])};",
        f"e.p.rows = {int(p['rows'])};",
        f"e.p.value_area_pct = {num(p['value_area_pct'])};",
        f"e.p.hvn_pct = {num(p['hvn_pct'])};",
        f'e.SetSetups("{",".join(p["setups"])}");',
        f"e.p.wick_frac = {num(p['wick_frac'])};",
        f"e.p.min_excursion_atr = {num(p['min_excursion_atr'])};",
        f"e.p.min_target_r = {num(p['min_target_r'])};",
        f"e.p.breakout_volume_mult = {num(p['breakout_volume_mult'])};",
        f"e.p.volume_lookback = {int(p['volume_lookback'])};",
        f"e.p.retest_atr = {num(p['retest_atr'])};",
        f"e.p.max_setup_bars = {int(p['max_setup_bars'])};",
        f"e.p.poc_sequence = {'true' if p['poc_trend'] == 'sequence' else 'false'};",
        f"e.p.htf = {HTF[p['htf_trend']]};",
        *session_lines(p["session"]),
        *exit_lines(p["exit"], target=False),
        *mgmt(p["management"]),
    ]


KIND = {
    "E1L": ("CNkRangeBreakout", range_lines),
    "E1U": ("CNkRangeBreakout", range_lines),
    "E2": ("CNkOrderBlock", zone_lines),
    "E3": ("CNkSupplyDemand", zone_lines),
    "E5": ("CNkVolumeProfile", vp_lines),
}


def render(rows: list[dict]) -> str:
    out = [
        "//+------------------------------------------------------------------+",
        "//| PairSettings.mqh: the engines' built-in settings per pair: what  |",
        "//| the trading_bot project used for each pair (PRD section 16 B29). |",
        "//| GENERATED by `python -m tools.pairs mql5` from                   |",
        "//| tests/fixtures/pair_settings.json. Do not edit.                  |",
        "//+------------------------------------------------------------------+",
        "#ifndef NEKE_PAIR_SETTINGS_MQH",
        "#define NEKE_PAIR_SETTINGS_MQH",
        "",
        '#include "Engines\\RangeBreakout.mqh"',
        '#include "Engines\\Zones.mqh"',
        '#include "Engines\\VolumeProfile.mqh"',
        "",
    ]
    for slot, (cls, lines) in KIND.items():
        out.append(f"//--- {slot} ({SLOTS[slot][0]}): true when `base` has built-in settings, which are then set")
        out.append(f"bool NkPairSettings{slot}({cls} *e, const string base)")
        out.append("  {")
        for row in (r for r in rows if r["slot"] == slot):
            out.append(f'   if(base == "{row["symbol"]}")   // {row["source"]}: {row["verdict"]}')
            out.append("     {")
            out += ["      " + line for line in lines(row["params"])]
            out.append("      return(true);")
            out.append("     }")
        out += ["   return(false);", "  }", ""]
    out.append("//--- the digits and point of the recorded bars of a symbol (DecisionDump, the tests on recorded bars)")
    out.append("bool NkRecordedSpec(const string base, int &digits, double &point)")
    out.append("  {")
    for sym, (d, pt) in SPECS.items():
        out.append(f'   if(base == "{sym}")')
        out.append("     {")
        out.append(f"      digits = {d};")
        out.append(f"      point = {pt!r};")
        out.append("      return(true);")
        out.append("     }")
    out += ["   return(false);", "  }", ""]
    out.append("//--- every (slot, pair) with built-in settings, and the pair's recorded digits and point (the tests)")
    out.append(f"#define NK_PAIR_SETTINGS_COUNT {len(rows)}")
    out.append("const string NK_PAIR_SLOT[] = {" + ", ".join(f'"{r["slot"]}"' for r in rows) + "};")
    out.append("const string NK_PAIR_BASE[] = {" + ", ".join(f'"{r["symbol"]}"' for r in rows) + "};")
    out.append("const int    NK_PAIR_DIGITS[] = {" + ", ".join(str(SPECS[r["symbol"]][0]) for r in rows) + "};")
    out.append("const double NK_PAIR_POINT[] = {" + ", ".join(repr(SPECS[r["symbol"]][1]) for r in rows) + "};")
    out += ["", "#endif // NEKE_PAIR_SETTINGS_MQH", ""]
    return "\n".join(out)


def main(argv: list[str]) -> int:
    what = argv[1] if len(argv) > 1 else ""
    if what == "reference":
        rows = resolve()
        TABLE.write_text(json.dumps(rows, indent=1))
        print(f"{TABLE.relative_to(ROOT)}: {len(rows)} pair settings")
    elif what != "mql5":
        print(__doc__)
        return 2
    TARGET.write_text(render(json.loads(TABLE.read_text())))
    print(f"{TARGET.relative_to(ROOT)} written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
