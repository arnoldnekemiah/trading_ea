"""The presets of PRD 7.2 in the reference's parameter names, and the conversion of such a parameter set (the
`params` object of a DecisionDump's params.json) into the Python mirror of the MQL5 engines."""

from __future__ import annotations

from tools.mirror import clock as ck
from tools.mirror import engines as en
from tools.mirror import indicators as ind

TF_SECONDS = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600}

NO_MANAGEMENT = {
    "breakeven_at_r": None,
    "trail_atr_mult": None,
    "trail_after_r": None,
    "partial_tp_r": None,
    "partial_fraction": 0.5,
    "stale_after_bars": None,
    "stale_min_r": 0.3,
    "min_step_r": None,
}

# engine name -> (reference strategy, timeframe, params). Must equal the defaults of EngineInputs.mqh.
PRESETS: dict[str, tuple[str, str, dict]] = {
    "range_breakout_london": (
        "session_breakout",
        "M15",
        {
            "atr_period": 14,
            "tz": "Europe/London",
            "range_start_utc": "00:00",
            "range_end_utc": "08:00",
            "entry_end_utc": "09:00",
            "exit_utc": "16:00",
            "buffer_atr": 0.2,
            "max_range_atr": 5.0,
            "min_range_atr": None,
            "max_spread_stop_frac": None,
            "max_hold_minutes": None,
            "sl": "atr",
            "sl_atr_mult": 1.5,
            "rr": 2.0,
            "tp": "rr",
            "min_target_r": 1.0,
            "trend_filter": "ema",
            "ema_period": 200,
            "htf_trend": "none",
            "vol_band": None,
            "management": NO_MANAGEMENT,
        },
    ),
    "range_breakout_us": (
        "scalp_breakout",
        "M5",
        {
            "atr_period": 14,
            "tz": None,
            "range_start_utc": "13:30",
            "range_end_utc": "14:00",
            "entry_end_utc": "16:30",
            "exit_utc": "19:30",
            "buffer_atr": 0.0,
            "max_range_atr": None,
            "min_range_atr": 0.5,
            "max_spread_stop_frac": 0.25,
            "max_hold_minutes": None,
            "sl": "range_opposite",
            "sl_atr_mult": 1.5,
            "rr": 2.0,
            "tp": "rr",
            "min_target_r": 1.0,
            "trend_filter": "none",
            "ema_period": 200,
            "htf_trend": "none",
            "vol_band": None,
            "management": NO_MANAGEMENT,
        },
    ),
    "order_block": (
        "order_block",
        "M15",
        {
            "atr_period": 14,
            "lookback_bars": 300,
            "max_zone_age_bars": 48,
            "displacement_atr": 1.5,
            "swing_len": 3,
            "require_bos": True,
            "confirm": "touch",
            "trend_filter": "none",
            "ema_period": 200,
            "htf_trend": "none",
            "session": {"start_utc": "07:00", "end_utc": "12:00", "tz": None},
            "vol_band": None,
            "exit": {
                "rr": 3.0,
                "tp": "rr",
                "min_target_r": 1.0,
                "sl_buffer_atr": 0.2,
                "min_stop_atr": 1.0,
                "max_stop_atr": None,
                "max_hold_minutes": 480,
                "exit_before_rollover": True,
                "rollover_utc": "21:00",
            },
            "management": NO_MANAGEMENT,
        },
    ),
}

_TZ = {None: ck.TZ_UTC, "Europe/London": ck.TZ_LONDON, "America/New_York": ck.TZ_NEWYORK}
_HTF = {"none": ind.HTF_NONE, "h1": ind.HTF_H1, "h4": ind.HTF_H4}


def minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def mirror_engine(reference: str, timeframe: str, params: dict):
    """The Python mirror of the MQL5 engine with these settings (0 where the reference has null = off)."""
    tf_s = TF_SECONDS[timeframe]
    band = params.get("vol_band")
    if reference in ("session_breakout", "scalp_breakout"):
        p = en.RangeParams(
            tz=_TZ[params.get("tz")],
            range_start=minutes(params["range_start_utc"]),
            range_end=minutes(params["range_end_utc"]),
            entry_end=minutes(params["entry_end_utc"]),
            exit_time=minutes(params["exit_utc"]),
            buffer_atr=params["buffer_atr"],
            min_range_atr=params.get("min_range_atr") or 0.0,
            max_range_atr=params.get("max_range_atr") or 0.0,
            stop={"range_mid": en.STOP_RANGE_MID, "range_opposite": en.STOP_RANGE_OPPOSITE, "atr": en.STOP_ATR}[
                params["sl"]
            ],
            sl_atr_mult=params["sl_atr_mult"],
            rr=params["rr"],
            target=en.TARGET_PREV_DAY if params.get("tp") == "prev_day" else en.TARGET_RR,
            min_target_r=params.get("min_target_r", 1.0),
            trend=en.TREND_EMA if params.get("trend_filter") == "ema" else en.TREND_NONE,
            ema_period=params.get("ema_period", 200),
            htf=_HTF[params.get("htf_trend", "none")],
            vol_band=band is not None,
            vol_lookback=(band or {}).get("lookback_bars", 1920),
            vol_min_pct=(band or {}).get("min_percentile", 0.0),
            vol_max_pct=(band or {}).get("max_percentile", 100.0),
            max_spread_stop_frac=params.get("max_spread_stop_frac") or 0.0,
            max_hold_minutes=params.get("max_hold_minutes") or 0,
            range_name="US-open" if reference == "scalp_breakout" else "Asian",
        )
        return en.RangeBreakout(p=p, atr_period=params["atr_period"], tf_s=tf_s)
    if reference in ("order_block", "supply_demand"):
        s, e = params["session"], params["exit"]
        p = en.ZoneParams(
            lookback_bars=params.get("lookback_bars", 300),
            max_zone_age_bars=params["max_zone_age_bars"],
            displacement_atr=params["displacement_atr"],
            swing_len=params["swing_len"],
            require_bos=params["require_bos"],
            base_max_candles=params.get("base_max_candles", 3),
            base_max_range_atr=params.get("base_max_range_atr", 0.8),
            confirm=en.CONFIRM_REJECTION if params["confirm"] == "rejection" else en.CONFIRM_TOUCH,
            trend=en.TREND_EMA if params.get("trend_filter") == "ema" else en.TREND_NONE,
            ema_period=params.get("ema_period", 200),
            htf=_HTF[params.get("htf_trend", "none")],
            session_tz=_TZ[s.get("tz")],
            session_start=minutes(s["start_utc"]),
            session_end=minutes(s["end_utc"]),
            vol_band=band is not None,
            vol_lookback=(band or {}).get("lookback_bars", 1920),
            vol_min_pct=(band or {}).get("min_percentile", 0.0),
            vol_max_pct=(band or {}).get("max_percentile", 100.0),
            rr=e["rr"],
            target=en.TARGET_STRUCTURE if e.get("tp") == "structure" else en.TARGET_RR,
            min_target_r=e.get("min_target_r", 1.0),
            sl_buffer_atr=e["sl_buffer_atr"],
            min_stop_atr=e.get("min_stop_atr") or 0.0,
            max_stop_atr=e.get("max_stop_atr") or 0.0,
            max_hold_minutes=e["max_hold_minutes"],
            exit_before_rollover=e["exit_before_rollover"],
            rollover_utc=minutes(e.get("rollover_utc", "21:00")),
        )
        cls = en.SupplyDemand if reference == "supply_demand" else en.OrderBlock
        return cls(p=p, atr_period=params["atr_period"], tf_s=tf_s)
    raise ValueError(f"no mirror for reference strategy {reference!r}")
