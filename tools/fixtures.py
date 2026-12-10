"""Build the test fixtures.

    python -m tools.fixtures reference   # needs the old bot: recompute every expected value from the reference
    python -m tools.fixtures mql5        # from the committed fixtures: the MQL5 case files and the parity CSVs
    python -m tools.fixtures index       # needs the broker's index bars (tools/research/store.py): E7 and E8

`reference` writes tests/fixtures/*.json and tests/fixtures/parity/*.csv.gz (committed, so CI needs neither the
old bot nor MetaTrader). `mql5` turns them into mql5/Scripts/Neke/cases/*.mqh (committed: the test scripts
compile without Python) and into plain CSV files under mql5/Files/NekeTest/ (not committed: copy or link that
folder into the terminal's MQL5/Files to run Test_Parity and DecisionDump on recorded bars).

Expected values come from the reference implementation (bot/risk.py, bot/indicators.py, bot/strategies) and,
for the clocks, from Python's zoneinfo. Nothing here is computed by the code under test.
"""

from __future__ import annotations

import gzip
import json
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
CASES_DIR = ROOT / "mql5" / "Scripts" / "Neke" / "cases"
MQL5_FILES = ROOT / "mql5" / "Files" / "NekeTest"

PARITY_FROM = "2025-06-01"  # bars from here (warm-up)
PARITY_DECIDE_FROM = (2025, 8, 1)  # decisions from here: more than 14 months to the end of the recorded data

GOLD = {
    "name": "XAUUSDm",
    "base": "XAUUSD",
    "digits": 3,
    "point": 0.001,
    "tick_size": 0.001,
    "tick_value": 0.1,
    "vol_min": 0.01,
    "vol_max": 200.0,
    "vol_step": 0.01,
}
EURUSD = {
    "name": "EURUSDm",
    "base": "EURUSD",
    "digits": 5,
    "point": 0.00001,
    "tick_size": 0.00001,
    "tick_value": 1.0,
    "vol_min": 0.01,
    "vol_max": 200.0,
    "vol_step": 0.01,
}
BTCUSD = {
    "name": "BTCUSDm",
    "base": "BTCUSD",
    "digits": 2,
    "point": 0.01,
    "tick_size": 0.01,
    "tick_value": 0.01,
    "vol_min": 0.01,
    "vol_max": 100.0,
    "vol_step": 0.01,
    "crypto": True,
}
USDJPY = {
    "name": "USDJPYm",
    "base": "USDJPY",
    "digits": 3,
    "point": 0.001,
    "tick_size": 0.001,
    "tick_value": 0.65,
    "vol_min": 0.1,
    "vol_max": 50.0,
    "vol_step": 0.1,
}


def ts(dt: datetime) -> int:
    return int(dt.timestamp())


# ----------------------------------------------------------------------------- clock cases (zoneinfo)


def clock_cases() -> dict:
    london, new_york = ZoneInfo("Europe/London"), ZoneInfo("America/New_York")
    rng = random.Random(11)
    instants: list[datetime] = []
    for year in range(2023, 2029):
        for zone in (london, new_york):
            # every transition of the year, found by scanning the hours, with the hours around it
            t = datetime(year, 1, 1, tzinfo=UTC)
            prev = t.astimezone(zone).utcoffset()
            while t.year == year:
                off = t.astimezone(zone).utcoffset()
                if off != prev:
                    for minutes in (-181, -61, -60, -1, 0, 1, 59, 60, 61, 121, 1440):
                        instants.append(t + timedelta(minutes=minutes))
                    prev = off
                t += timedelta(hours=1)
    for _ in range(150):
        instants.append(datetime(2023, 1, 1, tzinfo=UTC) + timedelta(seconds=rng.randrange(0, 6 * 365 * 86400)))
    instants = sorted(set(instants))
    tz_rows = [
        [
            ts(t),
            int(t.astimezone(london).utcoffset().total_seconds()),
            int(t.astimezone(new_york).utcoffset().total_seconds()),
        ]
        for t in instants
    ]

    # wall-clock -> UTC, including hours that happen twice or not at all (fold = 0, as the reference reads them)
    l2u_rows = []
    for t in instants:
        for code, zone in ((1, london), (2, new_york)):
            local = t.astimezone(zone).replace(tzinfo=None, second=0, microsecond=0)
            for shift in (0, 30, 60):
                wall = local + timedelta(minutes=shift)
                expected = wall.replace(tzinfo=zone).astimezone(UTC)
                l2u_rows.append([code, ts(wall.replace(tzinfo=UTC)), ts(expected)])
    l2u_rows = [list(r) for r in sorted({tuple(r) for r in l2u_rows})]

    # trading day and week, weekend rule, zone exit time: the reference's own functions
    from tools.parity import reference as ref

    ref._load()
    from bot.config import WeekendGuard
    from bot.risk import day_start, rollover_from_offset, week_start, weekend_blocked
    from bot.strategies.structure import exit_time

    day_rows = []
    for _ in range(120):
        now = datetime(2024, 1, 1, tzinfo=UTC) + timedelta(seconds=rng.randrange(0, 3 * 365 * 86400))
        for offset_hours in (0, 2, 3, -5):
            roll = rollover_from_offset(offset_hours * 3600)
            day_rows.append(
                [offset_hours, ts(now), 1, ts(day_start(now, "broker", roll)), ts(week_start(now, "broker", roll))]
            )
        day_rows.append([0, ts(now), 0, ts(day_start(now, "utc", "21:00")), ts(week_start(now, "utc", "21:00"))])
    weekend_rows = []
    guard = WeekendGuard()
    base = datetime(2026, 11, 13, tzinfo=UTC)  # a Friday
    for minutes in list(range(0, 4 * 1440, 97)) + [1199, 1200, 1201, 2 * 1440 + 1319, 2 * 1440 + 1320, 2 * 1440 + 1321]:
        now = base + timedelta(minutes=minutes)
        weekend_rows.append([ts(now), int(weekend_blocked(now, guard))])
    exit_rows = []
    for _ in range(60):
        close_t = datetime(2026, 3, 1, tzinfo=UTC) + timedelta(minutes=rng.randrange(0, 60 * 24 * 30))
        hold = rng.choice([15, 90, 480, 1440, 4320])
        before = rng.choice([True, False])
        roll_min = rng.choice([21 * 60, 22 * 60, 0, 23 * 60 + 55])
        expected = exit_time(close_t, hold, before, f"{roll_min // 60:02d}:{roll_min % 60:02d}")
        exit_rows.append([ts(close_t), hold, int(before), roll_min, ts(expected)])
    return {"tz": tz_rows, "local_to_utc": l2u_rows, "day": day_rows, "weekend": weekend_rows, "exit": exit_rows}


# ----------------------------------------------------------------------------- indicator cases (reference)


def indicator_cases() -> dict:
    import numpy as np

    from tools.parity import reference as ref

    ref._load()
    from bot.indicators import atr, atr_percentile
    from bot.strategies.structure import confirmed_swings, ema, htf_trend

    bars = ref.load_research_bars("XAUUSD", "M15")
    bars = bars[(bars.index >= "2026-03-18") & (bars.index < "2026-04-10")].iloc[:1400]
    a14 = atr(bars, 14)
    tf = timedelta(minutes=15)
    sh, sl = confirmed_swings(bars["high"].to_numpy(float), bars["low"].to_numpy(float), 3)

    def clean(values) -> list:
        return [None if (v != v) else float(v) for v in np.asarray(values, dtype=float)]

    return {
        "tf_seconds": 900,
        "time": bars.index.as_unit("s").asi8.tolist(),
        "open": bars["open"].tolist(),
        "high": bars["high"].tolist(),
        "low": bars["low"].tolist(),
        "close": bars["close"].tolist(),
        "spread": [int(v) for v in bars["spread"].tolist()],
        "atr14": clean(a14),
        "ema20": clean(ema(bars["close"], 20)),
        "ema200": clean(ema(bars["close"], 200)),
        "atr_pct100": clean(atr_percentile(a14, 100)),
        "swing_high3": clean(sh),
        "swing_low3": clean(sl),
        "htf_h1": clean(htf_trend(bars, "h1", tf)),
        "htf_h4": clean(htf_trend(bars, "h4", tf)),
    }


# ----------------------------------------------------------------------------- risk cases (reference)


def _reference_spec(spec: dict):
    from bot.domain import SymbolSpec

    return SymbolSpec(
        name=spec["name"],
        base=spec["base"],
        digits=spec["digits"],
        point=spec["point"],
        tick_size=spec["tick_size"],
        tick_value=spec["tick_value"],
        contract_size=100.0,
        volume_min=spec["vol_min"],
        volume_max=spec["vol_max"],
        volume_step=spec["vol_step"],
        stops_level=0,
        freeze_level=0,
        filling_flags=3,
        swap_long=0.0,
        swap_short=0.0,
        swap_mode=1,
        swap_rollover3days=3,
        currency_profit=spec["base"][3:6],
        currency_margin=spec["base"][:3],
        category="crypto" if spec.get("crypto") else "forex",
    )


def size_cases() -> list[dict]:
    from bot.risk import size_position

    rng = random.Random(5)
    cases = []

    def add(spec, equity, risk_pct, entry, sl, lpl=0.0, cap=0.0):
        res = size_position(equity, risk_pct, entry, sl, _reference_spec(spec), lpl or None, cap or None)
        kind = 0 if (res.volume > 0 and not res.reason) else (1 if res.volume > 0 else 2)
        cases.append(
            {
                "spec": spec,
                "equity": equity,
                "risk_pct": risk_pct,
                "entry": entry,
                "sl": sl,
                "loss_per_lot": lpl,
                "min_lot_cap": cap,
                "volume": res.volume,
                "risk_amount": round(res.risk_amount, 6),
                "kind": kind,
            }
        )

    # the step boundary: a size of exactly 0.03 lots must stay 0.03, a hair under it must round down to 0.02
    add(GOLD, 10_000.0, 0.5, 2650.000, 2633.333)
    add(GOLD, 6_000.0, 0.5, 2650.000, 2640.000)  # 30 / (10.000 / 0.001 * 0.1 = 1000) = 0.03 exactly
    add(GOLD, 5_999.99, 0.5, 2650.000, 2640.000)  # just under: 0.02
    add(EURUSD, 10_000.0, 0.5, 1.10000, 1.09900)  # 50 / 100 = 0.5 exactly
    add(EURUSD, 9_999.0, 0.5, 1.10000, 1.09900)
    add(EURUSD, 100.0, 0.5, 1.10000, 1.09900)  # below the minimum lot: refused
    add(EURUSD, 100.0, 0.5, 1.10000, 1.09900, cap=5.0)  # the minimum lot risks 1%: allowed by the cap
    add(EURUSD, 100.0, 0.5, 1.10000, 1.09000, cap=5.0)  # the minimum lot risks 10%: refused
    add(EURUSD, 100.0, 0.5, 1.10000, 1.09000, cap=100.0)
    add(GOLD, 50_000_000.0, 2.0, 2650.000, 2649.000)  # capped at the maximum volume
    add(USDJPY, 10_000.0, 1.0, 150.000, 149.500)  # a 0.1 lot step
    add(USDJPY, 10_000.0, 1.0, 150.000, 149.500, lpl=333.33)  # the broker's own loss per lot wins
    add(GOLD, 10_000.0, 0.5, 2650.000, 2650.000)  # zero stop distance
    for _ in range(60):
        spec = rng.choice([GOLD, EURUSD, USDJPY])
        entry = {"XAUUSD": 2650.0, "EURUSD": 1.1, "USDJPY": 150.0}[spec["base"]] * rng.uniform(0.8, 1.6)
        entry = round(entry, spec["digits"])
        dist = round(entry * rng.uniform(0.0003, 0.01), spec["digits"])
        sl = round(entry - rng.choice([1, -1]) * dist, spec["digits"])
        add(
            spec,
            round(rng.choice([150.0, 1_000.0, 10_000.0, 250_000.0]) * rng.uniform(0.5, 1.5), 2),
            rng.choice([0.25, 0.5, 1.0, 2.0]),
            entry,
            sl,
            lpl=rng.choice([0.0, 0.0, round(rng.uniform(50, 2000), 2)]),
            cap=rng.choice([0.0, 0.0, 2.0, 10.0]),
        )
    return cases


def bot_result_cases() -> list[dict]:
    from bot.risk import bot_result

    rng = random.Random(9)
    day = datetime(2026, 11, 17, tzinfo=UTC)
    cases = []

    def add(closed, open_, equity, peak_since=None, the_day=day):
        res = bot_result(
            [(datetime.fromtimestamp(t, UTC), n, (b or None)) for t, n, b in closed],
            [(n, (b or None)) for n, b in open_],
            equity,
            the_day,
            peak_since,
        )
        cases.append(
            {
                "closed": closed,
                "open": open_,
                "equity": equity,
                "day": ts(the_day),
                "peak_since": ts(peak_since) if peak_since else 0,
                "expected": [res.pnl_today, res.drawdown, res.day_pct, res.drawdown_pct],
            }
        )

    add([], [], 10_000.0)
    # a deposit changes nothing: each trade counts in % of the equity it was sized on
    add(
        [
            (ts(day) - 86400 * 3, 100.0, 10_000.0),
            (ts(day) - 86400 * 2, -150.0, 10_100.0),
            (ts(day) + 3600, -200.0, 50_000.0),
        ],
        [(-50.0, 50_000.0)],
        49_750.0,
    )
    # a trade whose entry equity is unknown counts against the current equity
    add([(ts(day) + 60, -120.0, 0.0)], [(30.0, 0.0)], 5_000.0)
    # the drawdown counted afresh from a date: older trades still count for today
    add(
        [
            (ts(day) - 86400 * 9, 500.0, 10_000.0),
            (ts(day) - 86400 * 2, -900.0, 10_500.0),
            (ts(day) + 7200, -50.0, 9_600.0),
        ],
        [],
        9_550.0,
        peak_since=day - timedelta(days=5),
    )
    for _ in range(30):
        t = ts(day) - 86400 * 20
        equity = 10_000.0
        closed = []
        for _ in range(rng.randrange(0, 25)):
            t += rng.randrange(600, 86400 * 2)
            net = round(rng.gauss(5, 60), 2)
            closed.append((t, net, round(equity, 2) if rng.random() > 0.1 else 0.0))
            equity += net
            if rng.random() < 0.1:
                equity += rng.choice([5_000.0, -3_000.0])  # deposit / withdrawal
        open_ = [
            (round(rng.gauss(0, 40), 2), round(equity, 2) if rng.random() > 0.2 else 0.0)
            for _ in range(rng.randrange(0, 4))
        ]
        add(
            closed,
            open_,
            round(max(equity, 100.0), 2),
            peak_since=(day - timedelta(days=rng.randrange(1, 15))) if rng.random() < 0.3 else None,
        )
    return cases


CHECK_KEYWORD = {
    "allow": "",
    "crypto_rollover": "over rollover",
    "min_lot": "minimum lot",
    "daily": "daily loss",
    "drawdown": "drawdown",
    "weekly": "weekly loss",
    "open_total": "open trades",
    "open_symbol": "open trades on",
    "trades_today": "already traded",
    "window": "window already closed",
    "no_cap": "max spread for",
    "spread": "spread",
    "weekend": "weekend",
    "news": "news blackout",
    "exposure": "already held",
    "size": "below the minimum",
    "open_risk": "open risk",
}


def check_cases() -> list[dict]:
    from bot.config import RiskConfig
    from bot.domain import Side, Signal, Tick
    from bot.news import NewsEvent, StaticCalendar
    from bot.risk import AccountState, check_entry

    now = datetime(2026, 11, 17, 10, 0, tzinfo=UTC)  # a Tuesday
    cases = []

    def add(
        intent: str,
        spec=GOLD,
        side=1,
        entry=2650.0,
        dist=10.0,
        equity=10_000.0,
        at=now,
        expires_in=3600,
        spread_pts=150.0,
        max_spread=300.0,
        atr_ratio=0.0,
        loss_per_lot=0.0,
        state=None,
        cfg=None,
        news=None,
    ):
        state = state or {}
        cfg = cfg or {}
        news = news or []
        sl = round(entry - side * dist, spec["digits"])
        tp = round(entry + side * 2 * dist, spec["digits"])
        bid = round(entry - (spread_pts * spec["point"] if side == 1 else 0.0), spec["digits"])
        ask = round(bid + spread_pts * spec["point"], spec["digits"])
        signal = Signal(
            "session_breakout",
            spec["base"],
            Side.BUY if side == 1 else Side.SELL,
            entry,
            sl,
            tp,
            "case",
            at - timedelta(minutes=15),
            (at + timedelta(seconds=expires_in)) if expires_in else None,
            1,
        )
        rc = RiskConfig.model_validate(
            {
                "limits": {
                    "risk_per_trade_pct": cfg.get("risk_per_trade_pct", 0.5),
                    "max_daily_loss_pct": cfg.get("max_daily_loss_pct", 2.0),
                    "max_drawdown_pct": cfg.get("max_drawdown_pct", 10.0),
                    "max_open_trades_total": cfg.get("max_open_total", 4),
                    "max_open_trades_per_symbol": cfg.get("max_open_per_symbol", 1),
                },
                "max_weekly_loss_pct": cfg.get("max_weekly_loss_pct") or None,
                "max_open_risk_pct": cfg.get("max_open_risk_pct") or None,
                "symbols": {spec["base"]: {"max_spread_points": max_spread or None}},
                "min_lot_max_risk_pct": cfg.get("min_lot_max_risk_pct") or None,
                "max_same_currency_direction": cfg.get("max_same_currency_direction") or None,
                "max_trades_per_symbol_per_day": cfg.get("max_trades_per_symbol_per_day", 1),
                "news": {"enabled": cfg.get("news_enabled", True), "minutes_before": 30, "minutes_after": 30},
                "adaptive": {
                    "drawdown_steps": cfg.get("dd_steps", []),
                    "high_vol_atr_ratio": cfg.get("high_vol_atr_ratio") or None,
                    "high_vol_multiplier": cfg.get("high_vol_multiplier", 1.0),
                },
            }
        )
        opened = state.get("open", [])
        st = AccountState(
            equity=equity,
            day_start_equity=equity,
            peak_equity=equity,
            open_total=state.get("open_total", len(opened)),
            open_by_symbol={spec["base"]: state.get("open_on_symbol", 0)},
            trades_today={spec["base"]: state.get("trades_today", 0)},
            bot_day_pct=state.get("day_pct", 0.0),
            bot_drawdown_pct=state.get("drawdown_pct", 0.0),
            bot_week_pct=state.get("week_pct", 0.0),
            open_risk_pct=state.get("open_risk_pct", 0.0),
            open_positions=[(b, "buy" if s == 1 else "sell") for b, s in opened],
        )
        calendar = StaticCalendar([NewsEvent(datetime.fromtimestamp(t, UTC), c, "high", "event") for t, c in news])
        res = check_entry(
            signal,
            _reference_spec(spec),
            Tick(spec["base"], at, bid, ask),
            rc,
            st,
            at,
            calendar,
            loss_per_lot or None,
            atr_ratio or None,
        )
        cases.append(
            {
                "intent": intent,
                "spec": spec,
                "side": side,
                "entry": entry,
                "sl": sl,
                "expires": ts(at) + expires_in if expires_in else 0,
                "atr_ratio": atr_ratio,
                "bid": bid,
                "ask": ask,
                "now": ts(at),
                "max_spread": max_spread,
                "equity": equity,
                "loss_per_lot": loss_per_lot,
                "state": {
                    "day_pct": state.get("day_pct", 0.0),
                    "drawdown_pct": state.get("drawdown_pct", 0.0),
                    "week_pct": state.get("week_pct", 0.0),
                    "open_total": state.get("open_total", len(opened)),
                    "open_on_symbol": state.get("open_on_symbol", 0),
                    "trades_today": state.get("trades_today", 0),
                    "open_risk_pct": state.get("open_risk_pct", 0.0),
                    "open": opened,
                },
                "cfg": {
                    "risk_per_trade_pct": cfg.get("risk_per_trade_pct", 0.5),
                    "max_daily_loss_pct": cfg.get("max_daily_loss_pct", 2.0),
                    "max_drawdown_pct": cfg.get("max_drawdown_pct", 10.0),
                    "max_weekly_loss_pct": cfg.get("max_weekly_loss_pct", 0.0),
                    "max_open_total": cfg.get("max_open_total", 4),
                    "max_open_per_symbol": cfg.get("max_open_per_symbol", 1),
                    "max_trades_per_symbol_per_day": cfg.get("max_trades_per_symbol_per_day", 1),
                    "min_lot_max_risk_pct": cfg.get("min_lot_max_risk_pct", 0.0),
                    "max_open_risk_pct": cfg.get("max_open_risk_pct", 0.0),
                    "max_same_currency_direction": cfg.get("max_same_currency_direction", 0),
                    "news_enabled": cfg.get("news_enabled", True),
                    "dd_steps": cfg.get("dd_steps", []),
                    "high_vol_atr_ratio": cfg.get("high_vol_atr_ratio", 0.0),
                    "high_vol_multiplier": cfg.get("high_vol_multiplier", 1.0),
                },
                "news": news,
                "expected": {
                    "verdict": res.verdict.value,
                    "volume": res.volume,
                    "risk_pct": round(res.risk_pct, 6),
                    "reference_reason": res.reason,
                },
            }
        )

    add("allow")
    add("allow", side=-1)
    add("allow", spec=EURUSD, entry=1.1, dist=0.001, spread_pts=10.0, max_spread=15.0)
    add("allow", loss_per_lot=1234.5)
    add("daily", state={"day_pct": -2.0})
    add("allow", state={"day_pct": -1.99})
    add("drawdown", state={"drawdown_pct": 10.0})
    add("allow", state={"drawdown_pct": 9.99})
    add("weekly", state={"week_pct": -5.0}, cfg={"max_weekly_loss_pct": 5.0})
    add("allow", state={"week_pct": -5.0})  # no weekly limit set
    add("open_total", state={"open_total": 4})
    add("open_symbol", state={"open_on_symbol": 1, "open_total": 1})
    add("allow", state={"open_on_symbol": 1, "open_total": 1}, cfg={"max_open_per_symbol": 2})
    add("trades_today", state={"trades_today": 1})
    add("allow", state={"trades_today": 1}, cfg={"max_trades_per_symbol_per_day": 2})
    add("window", expires_in=-60)
    add("allow", expires_in=0)  # no time exit
    add("no_cap", max_spread=0.0)
    add("spread", spread_pts=301.0)
    add("allow", spread_pts=300.0)
    add("weekend", at=datetime(2026, 11, 13, 20, 0, tzinfo=UTC))
    add("allow", at=datetime(2026, 11, 13, 19, 59, tzinfo=UTC))
    add("weekend", at=datetime(2026, 11, 14, 12, 0, tzinfo=UTC))
    add("weekend", at=datetime(2026, 11, 15, 21, 59, tzinfo=UTC))
    add("allow", at=datetime(2026, 11, 15, 22, 0, tzinfo=UTC))
    add("news", news=[(ts(now) + 30 * 60, "USD")])  # 30 minutes before the event: inside
    add("allow", news=[(ts(now) + 31 * 60, "USD")])
    add("news", news=[(ts(now) - 30 * 60, "USD")])  # 30 minutes after: inside
    add("allow", news=[(ts(now) - 31 * 60, "USD")])
    add("allow", news=[(ts(now), "EUR")])  # another currency
    add("allow", news=[(ts(now), "USD")], cfg={"news_enabled": False})
    add("news", spec=EURUSD, entry=1.1, dist=0.001, spread_pts=10.0, max_spread=15.0, news=[(ts(now) + 600, "EUR")])
    add(
        "exposure",
        spec=EURUSD,
        side=-1,
        entry=1.1,
        dist=0.001,
        spread_pts=10.0,
        max_spread=15.0,
        state={"open": [["GBPUSD", -1]]},
        cfg={"max_same_currency_direction": 1},
    )  # both long USD
    add(
        "allow",
        spec=EURUSD,
        side=1,
        entry=1.1,
        dist=0.001,
        spread_pts=10.0,
        max_spread=15.0,
        state={"open": [["GBPUSD", -1]]},
        cfg={"max_same_currency_direction": 1},
    )
    add("exposure", side=1, state={"open": [["USDJPY", -1], ["EURUSD", 1]]}, cfg={"max_same_currency_direction": 2})
    add("allow", state={"drawdown_pct": 6.0}, cfg={"dd_steps": [[5, 0.5], [10, 0.25]], "max_drawdown_pct": 20.0})
    add("allow", state={"drawdown_pct": 12.0}, cfg={"dd_steps": [[5, 0.5], [10, 0.25]], "max_drawdown_pct": 20.0})
    add("allow", atr_ratio=1.6, cfg={"high_vol_atr_ratio": 1.5, "high_vol_multiplier": 0.5})
    add("allow", atr_ratio=1.4, cfg={"high_vol_atr_ratio": 1.5, "high_vol_multiplier": 0.5})
    add("size", equity=150.0)
    add("min_lot", equity=150.0, cfg={"min_lot_max_risk_pct": 10.0})
    add("size", equity=150.0, cfg={"min_lot_max_risk_pct": 5.0})
    add("open_risk", state={"open_risk_pct": 1.2, "open": [["EURUSD", 1]]}, cfg={"max_open_risk_pct": 1.5})
    # crypto (BTCUSD): no weekend rule; no entry whose time exit crosses the 21:00 UTC rollover
    btc = {"spec": BTCUSD, "entry": 95000.0, "dist": 400.0, "spread_pts": 1500.0, "max_spread": 7704.0}
    add("allow", at=datetime(2026, 11, 14, 12, 0, tzinfo=UTC), expires_in=3600, **btc)  # a Saturday
    add("crypto_rollover", at=datetime(2026, 11, 17, 20, 30, tzinfo=UTC), expires_in=3600, **btc)
    add("allow", at=datetime(2026, 11, 17, 21, 30, tzinfo=UTC), expires_in=3600, **btc)  # just after it
    add("allow", at=datetime(2026, 11, 17, 14, 0, tzinfo=UTC), expires_in=3 * 3600, **btc)
    add("allow", state={"open_risk_pct": 0.9, "open": [["EURUSD", 1]]}, cfg={"max_open_risk_pct": 1.5})
    return cases


def effective_cases() -> list[dict]:
    from bot.config import AdaptiveRisk
    from bot.risk import effective_risk_pct

    rng = random.Random(3)
    cases = []
    for _ in range(40):
        steps = rng.choice([[], [[5, 0.5]], [[5, 0.5], [10, 0.25]], [[3, 0.75], [6, 0.5], [9, 0.9]]])
        ratio = rng.choice([0.0, 1.5, 2.0])
        mult = rng.choice([1.0, 0.5, 0.75])
        base = rng.choice([0.5, 1.0])
        dd = round(rng.uniform(0, 12), 2)
        atr_ratio = rng.choice([0.0, round(rng.uniform(0.5, 2.5), 3)])
        expected = effective_risk_pct(
            base,
            dd,
            atr_ratio or None,
            AdaptiveRisk(drawdown_steps=steps, high_vol_atr_ratio=ratio or None, high_vol_multiplier=mult),
        )
        cases.append(
            {
                "base": base,
                "drawdown_pct": dd,
                "atr_ratio": atr_ratio,
                "dd_steps": steps,
                "high_vol_atr_ratio": ratio,
                "high_vol_multiplier": mult,
                "expected": expected,
            }
        )
    return cases


def risk_cases() -> dict:
    from tools.parity import reference as ref

    ref._load()
    return {
        "size": size_cases(),
        "bot_result": bot_result_cases(),
        "check": check_cases(),
        "effective": effective_cases(),
        "check_keywords": CHECK_KEYWORD,
    }


# ----------------------------------------------------------------------------- licence test vector


def licence_vector() -> dict:
    """A throwaway RSA-2048 key pair signs two messages; only the public numbers and the signatures are kept."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa

    from tools.licence.rsa_ref import key_constants

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    n = key.public_key().public_numbers().n
    messages = [
        "v1|ok|NK-7Q4M-X2PD-9KTA-HC3W|12345678|Exness-MT5Real30|1790000000|1763400000|9f2c44d1a07be653",
        "v1|expired|NK-TEST-0000-0000-0001|87654321|Demo-Server|1700000000|1763400000|00112233aabbccdd",
    ]
    sigs = [key.sign(m.encode(), padding.PKCS1v15(), hashes.SHA256()).hex() for m in messages]
    limbs, r2, n0inv = key_constants(n)
    return {
        "n_hex": f"{n:0512x}",
        "n_limbs": limbs,
        "r2_limbs": r2,
        "n0inv": n0inv,
        "messages": messages,
        "signatures": sigs,
    }


# ----------------------------------------------------------------------------- parity fixtures


SLOT_NAMES = {"E1L": "range_breakout_london", "E1U": "range_breakout_us", "E2": "order_block", "E3": "supply_demand",
              "E5": "volume_profile"}


def parity_cases() -> list[tuple[str, str, str, str, dict]]:
    """(fixture name, symbol, reference strategy, timeframe, params): the gold presets of PRD 7.2 and every
    built-in pair setting (tools/pairs.py)."""
    from tools.pairs import TABLE
    from tools.parity.presets import PRESETS

    cases = [(name, "XAUUSD", ref_name, tf, params) for name, (ref_name, tf, params) in PRESETS.items()]
    for row in json.loads(TABLE.read_text()):
        cases.append((SLOT_NAMES[row["slot"]], row["symbol"], row["strategy"], row["timeframe"], row["params"]))
    return cases


def parity_fixtures() -> None:
    from tools.pairs import SPECS
    from tools.parity import reference as ref

    out = FIXTURES / "parity"
    out.mkdir(parents=True, exist_ok=True)
    decide_from = ref.utc(*PARITY_DECIDE_FROM)
    cases = parity_cases()
    for symbol, timeframe in sorted({(c[1], c[3]) for c in cases}):
        bars = ref.load_research_bars(symbol, timeframe)
        bars = bars[bars.index >= PARITY_FROM]
        frame = bars[["open", "high", "low", "close", "spread", "tick_volume"]].copy()
        frame.insert(0, "time_utc", bars.index.as_unit("s").asi8)
        frame["spread"] = frame["spread"].astype(int)
        frame["tick_volume"] = frame["tick_volume"].astype("int64")
        digits = SPECS[symbol][0]
        with gzip.open(out / f"{symbol}-{timeframe}-bars.csv.gz", "wt", newline="") as f:
            frame.to_csv(f, index=False, float_format=f"%.{digits}f")
    for name, symbol, reference_name, timeframe, params in cases:
        digits, point = SPECS[symbol]
        bars = ref.load_research_bars(symbol, timeframe)
        bars = bars[bars.index >= PARITY_FROM]
        # the recorded bars are rounded to the symbol's digits when written: decide on exactly those
        bars = bars.round({"open": digits, "high": digits, "low": digits, "close": digits})
        expected = ref.reference_decisions(bars, reference_name, timeframe, params, symbol, digits, point, decide_from)
        with gzip.open(out / f"{name}-{symbol}-expected.csv.gz", "wt", newline="") as f:
            expected.to_csv(f, index=False, float_format=f"%.{digits}f")
        print(f"parity fixture {name} {symbol}: {len(expected)} bars, {int(expected['signal'].sum())} signals")
    (out / "README.md").write_text(
        "Recorded Exness bars (bid OHLC, spread in points, tick volume, UTC open times) and what the reference\n"
        "engines decide on each bar from "
        f"{PARITY_DECIDE_FROM[0]}-{PARITY_DECIDE_FROM[1]:02d}-{PARITY_DECIDE_FROM[2]:02d}"
        ": the gold presets of PRD 7.2 and every built-in pair setting (tools/pairs.py).\n"
        "Written by `python -m tools.fixtures reference`; do not edit by hand.\n"
    )


# ----------------------------------------------------------------------------- MQL5 case files


def _num(v) -> str:
    if v is None:
        return "EMPTY_VALUE"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, int):
        return str(v)
    return repr(float(v))


def _rows(name: str, ctype: str, rows: list[list], width: int) -> str:
    body = ",\n".join("   {" + ", ".join(_num(v) for v in row) + "}" for row in rows)
    return f"const {ctype} {name}[][{width}] =\n  {{\n{body}\n  }};\n"


def _vector(name: str, ctype: str, values: list) -> str:
    lines = []
    for i in range(0, len(values), 8):
        lines.append("   " + ", ".join(_num(v) for v in values[i : i + 8]))
    return f"const {ctype} {name}[] =\n  {{\n" + ",\n".join(lines) + "\n  };\n"


def _strings(name: str, values: list[str]) -> str:
    body = ",\n".join('   "' + v.replace("\\", "\\\\").replace('"', '\\"') + '"' for v in values)
    return f"const string {name}[] =\n  {{\n{body}\n  }};\n"


def _header(title: str, guard: str) -> str:
    return (
        "//+------------------------------------------------------------------+\n"
        f"//| {title:<65}|\n"
        "//| GENERATED by `python -m tools.fixtures mql5` from tests/fixtures.  |\n"
        "//| Do not edit: expected values come from the reference bot.       |\n"
        "//+------------------------------------------------------------------+\n"
        f"#ifndef {guard}\n#define {guard}\n\n"
    )


def write_mql5_cases() -> None:
    CASES_DIR.mkdir(parents=True, exist_ok=True)
    clock = json.loads((FIXTURES / "clock_cases.json").read_text())
    text = _header("ClockCases.mqh: expected clock values (zoneinfo, reference).", "NEKE_CLOCK_CASES_MQH")
    text += "// {utc, London offset s, New York offset s}\n" + _rows("NK_CLOCK_TZ", "long", clock["tz"], 3) + "\n"
    text += "// {tz (1 London, 2 New York), wall-clock time, expected UTC}\n"
    text += _rows("NK_CLOCK_L2U", "long", clock["local_to_utc"], 3) + "\n"
    text += "// {server offset hours, now UTC, mode (0 UTC day, 1 broker day), day start, week start}\n"
    text += _rows("NK_CLOCK_DAY", "long", clock["day"], 5) + "\n"
    text += "// {now UTC, blocked}\n" + _rows("NK_CLOCK_WEEKEND", "long", clock["weekend"], 2) + "\n"
    text += "// {bar close UTC, max hold minutes, before rollover, rollover minute of the UTC day, expected exit}\n"
    text += _rows("NK_CLOCK_EXIT", "long", clock["exit"], 5) + "\n#endif\n"
    (CASES_DIR / "ClockCases.mqh").write_text(text)

    ind = json.loads((FIXTURES / "indicator_cases.json").read_text())
    text = _header("IndicatorCases.mqh: bars and the reference's indicator values.", "NEKE_INDICATOR_CASES_MQH")
    text += f"#define NK_IND_TF_SECONDS {ind['tf_seconds']}\n"
    text += _vector("NK_IND_TIME", "long", ind["time"]) + "\n"
    for key, name in (
        ("open", "NK_IND_OPEN"),
        ("high", "NK_IND_HIGH"),
        ("low", "NK_IND_LOW"),
        ("close", "NK_IND_CLOSE"),
        ("atr14", "NK_IND_ATR14"),
        ("ema20", "NK_IND_EMA20"),
        ("ema200", "NK_IND_EMA200"),
        ("atr_pct100", "NK_IND_PCT100"),
        ("swing_high3", "NK_IND_SH3"),
        ("swing_low3", "NK_IND_SL3"),
        ("htf_h1", "NK_IND_HTF_H1"),
        ("htf_h4", "NK_IND_HTF_H4"),
    ):
        text += _vector(name, "double", ind[key]) + "\n"
    text += "#endif\n"
    (CASES_DIR / "IndicatorCases.mqh").write_text(text)

    risk = json.loads((FIXTURES / "risk_cases.json").read_text())
    text = _header("RiskCases.mqh: sizing, loss-limit and entry-check cases.", "NEKE_RISK_CASES_MQH")
    text += (
        "// {equity, risk %, entry, sl, tick size, tick value, vol min, vol max, vol step, loss per lot (0 = none),\n"
        "//  min-lot cap % (0 = off), expected volume, expected risk amount,\n"
        "//  kind (0 sized, 1 minimum lot, 2 refused)}\n"
    )
    text += (
        _rows(
            "NK_SIZE_CASES",
            "double",
            [
                [
                    c["equity"],
                    c["risk_pct"],
                    c["entry"],
                    c["sl"],
                    c["spec"]["tick_size"],
                    c["spec"]["tick_value"],
                    c["spec"]["vol_min"],
                    c["spec"]["vol_max"],
                    c["spec"]["vol_step"],
                    c["loss_per_lot"],
                    c["min_lot_cap"],
                    c["volume"],
                    c["risk_amount"],
                    float(c["kind"]),
                ]
                for c in risk["size"]
            ],
            14,
        )
        + "\n"
    )
    text += "// {equity, day start UTC, peak since UTC (0 = all time), pnl today, drawdown, day %, drawdown %}\n"
    text += (
        _rows(
            "NK_BOT_CASES",
            "double",
            [[c["equity"], float(c["day"]), float(c["peak_since"]), *c["expected"]] for c in risk["bot_result"]],
            7,
        )
        + "\n"
    )
    closed_rows, open_rows = [], []
    for k, c in enumerate(risk["bot_result"]):
        closed_rows += [[float(k), float(t), n, b] for t, n, b in c["closed"]]
        open_rows += [[float(k), n, b] for n, b in c["open"]]
    text += "// {case, close time UTC, net, equity at entry (0 = unknown)}\n"
    text += _rows("NK_BOT_CLOSED", "double", closed_rows, 4) + "\n"
    text += "// {case, floating net, equity at entry}\n" + _rows("NK_BOT_OPEN", "double", open_rows, 3) + "\n"
    text += (
        "// {base risk %, drawdown %, ATR ratio, step1 at, step1 mult, step2 at, step2 mult, step3 at, step3 mult,\n"
        "//  high-vol ratio, high-vol multiplier, expected}\n"
    )
    eff_rows = []
    for c in risk["effective"]:
        steps = [v for s in c["dd_steps"] for v in s] + [0.0] * (6 - 2 * len(c["dd_steps"]))
        eff_rows.append(
            [
                c["base"],
                c["drawdown_pct"],
                c["atr_ratio"],
                *[float(v) for v in steps],
                c["high_vol_atr_ratio"],
                c["high_vol_multiplier"],
                c["expected"],
            ]
        )
    text += _rows("NK_EFF_CASES", "double", eff_rows, 12) + "\n"
    verdicts = {"allow": 0, "block": 1, "force_off": 2}
    check_rows, check_open, check_news, bases, intents, keywords = [], [], [], [], [], []
    for k, c in enumerate(risk["check"]):
        s, g, sp = c["state"], c["cfg"], c["spec"]
        steps = [float(v) for st in g["dd_steps"] for v in st] + [0.0] * (4 - 2 * len(g["dd_steps"]))
        check_rows.append(
            [
                float(c["side"]),
                c["entry"],
                c["sl"],
                float(c["expires"]),
                c["atr_ratio"],
                c["bid"],
                c["ask"],
                float(c["now"]),
                c["max_spread"],
                c["equity"],
                c["loss_per_lot"],
                s["day_pct"],
                s["drawdown_pct"],
                s["week_pct"],
                float(s["open_total"]),
                float(s["open_on_symbol"]),
                float(s["trades_today"]),
                s["open_risk_pct"],
                g["risk_per_trade_pct"],
                g["max_daily_loss_pct"],
                g["max_drawdown_pct"],
                g["max_weekly_loss_pct"],
                float(g["max_open_total"]),
                float(g["max_open_per_symbol"]),
                float(g["max_trades_per_symbol_per_day"]),
                g["min_lot_max_risk_pct"],
                g["max_open_risk_pct"],
                float(g["max_same_currency_direction"]),
                1.0 if g["news_enabled"] else 0.0,
                *steps,
                g["high_vol_atr_ratio"],
                g["high_vol_multiplier"],
                float(sp["digits"]),
                sp["point"],
                sp["tick_size"],
                sp["tick_value"],
                sp["vol_min"],
                sp["vol_max"],
                sp["vol_step"],
                float(verdicts[c["expected"]["verdict"]]),
                c["expected"]["volume"],
                c["expected"]["risk_pct"],
                1.0 if sp.get("crypto") else 0.0,
                21.0 * 60,
            ]
        )
        check_open += [[float(k), float(side)] for _, side in s["open"]]
        bases.append(sp["base"])
        intents.append(c["intent"])
        keywords.append(risk["check_keywords"][c["intent"]])
        check_news += [[float(k), float(t)] for t, _ in c["news"]]
    width = len(check_rows[0])
    text += (
        "// {side, entry, sl, expires UTC, ATR ratio, bid, ask, now UTC, max spread pts, equity, loss per lot,\n"
        "//  day %, drawdown %, week %, open total, open on symbol, trades today, open risk %, risk %, max daily %,\n"
        "//  max drawdown %, max weekly %, max open total, max open per symbol, max trades per day, min-lot cap %,\n"
        "//  max open risk %, max same currency direction, news enabled, step1 at, step1 mult, step2 at, step2 mult,\n"
        "//  high-vol ratio, high-vol multiplier, digits, point, tick size, tick value, vol min, vol max, vol step,\n"
        "//  expected verdict (0 allow, 1 block, 2 force off), expected volume, expected risk %, crypto (1 = yes),\n"
        "//  the broker's rollover, minutes of the UTC day}\n"
    )
    text += f"#define NK_CHECK_WIDTH {width}\n" + _rows("NK_CHECK_CASES", "double", check_rows, width) + "\n"
    text += _strings("NK_CHECK_BASE", bases) + "\n" + _strings("NK_CHECK_INTENT", intents) + "\n"
    text += '// a word the refusal\'s reason must contain ("" for an allowed entry)\n'
    text += _strings("NK_CHECK_KEYWORD", keywords) + "\n"
    text += "// open EA trades of a case: {case, side}; their symbols follow in NK_CHECK_OPEN_BASE\n"
    text += _rows("NK_CHECK_OPEN", "double", check_open or [[-1.0, 0.0]], 2) + "\n"
    text += _strings("NK_CHECK_OPEN_BASE", [b for c in risk["check"] for b, _ in c["state"]["open"]] or [""]) + "\n"
    text += "// high-importance news of a case: {case, time UTC}; their currencies follow in NK_CHECK_NEWS_CUR\n"
    text += _rows("NK_CHECK_NEWS", "double", check_news or [[-1.0, 0.0]], 2) + "\n"
    text += _strings("NK_CHECK_NEWS_CUR", [cur for c in risk["check"] for _, cur in c["news"]] or [""]) + "\n#endif\n"
    (CASES_DIR / "RiskCases.mqh").write_text(text)

    pins = json.loads((FIXTURES / "management_pins.json").read_text())
    text = _header("ManagementCases.mqh: the 80 recorded management cases.", "NEKE_MANAGEMENT_CASES_MQH")
    path_names = sorted(pins["paths"])
    config_names = sorted(pins["configs"])
    flat, starts = [], []
    for name in path_names:
        starts.append([len(flat), len(pins["paths"][name])])
        flat += pins["paths"][name]
    text += _strings("NK_PIN_PATH_NAME", path_names) + "\n"
    text += "// {first index in NK_PIN_PATH, number of M1 closes}\n" + _rows("NK_PIN_PATH_AT", "int", starts, 2) + "\n"
    text += _vector("NK_PIN_PATH", "double", flat) + "\n"
    text += _strings("NK_PIN_CONFIG_NAME", config_names) + "\n"
    text += (
        "// {breakeven at R, trail ATR mult, trail after R, partial TP R, partial fraction, stale after bars,\n"
        "//  stale min R, min step R}; 0 = off\n"
    )
    text += _rows(
        "NK_PIN_CONFIG",
        "double",
        [
            [
                c.get("breakeven_at_r") or 0.0,
                c.get("trail_atr_mult") or 0.0,
                c.get("trail_after_r") or 0.0,
                c.get("partial_tp_r") or 0.0,
                c.get("partial_fraction", 0.5),
                float(c.get("stale_after_bars") or 0),
                c.get("stale_min_r", 0.3),
                c.get("min_step_r") or 0.0,
            ]
            for c in (pins["configs"][n] for n in config_names)
        ],
        8,
    )
    text += "\n// {path, config, side (1 buy, -1 sell), exit second, exit price, label, MFE R, MAE R}\n"
    labels = ["sl", "tp", "be", "trail", "time", "stale"]
    rows = []
    for key in sorted(pins["exits"]):
        path, config, side = key.split("|")
        seconds, price, reason, mfe, mae = pins["exits"][key]
        rows.append(
            [
                float(path_names.index(path)),
                float(config_names.index(config)),
                1.0 if side == "buy" else -1.0,
                seconds,
                price,
                float(labels.index(reason)),
                mfe,
                mae,
            ]
        )
    text += _rows("NK_PIN_CASES", "double", rows, 8) + "\n" + _strings("NK_PIN_LABEL", labels) + "\n#endif\n"
    (CASES_DIR / "ManagementCases.mqh").write_text(text)

    lic = json.loads((FIXTURES / "licence_vector.json").read_text())
    text = _header("LicenceCases.mqh: an RSA-2048 test key and two signed messages.", "NEKE_LICENCE_CASES_MQH")
    text += "// the PUBLIC half of a throwaway key; its private half was never stored\n"
    text += f"const uint NK_LICT_N0INV = {lic['n0inv']};\n"
    text += _vector("NK_LICT_N", "uint", lic["n_limbs"]) + "\n" + _vector("NK_LICT_R2", "uint", lic["r2_limbs"]) + "\n"
    text += _strings("NK_LICT_MESSAGE", lic["messages"]) + "\n" + _strings("NK_LICT_SIGNATURE", lic["signatures"])
    text += "\n#endif\n"
    (CASES_DIR / "LicenceCases.mqh").write_text(text)


E6_SYMBOLS = ("XAUUSD", "BTCUSD")  # E6's default Symbols (PRD 16 B34, B35)


def e6_expected() -> None:
    """E6, the owner build's overlap scalper (PRD 16 B34, B35), has no reference in trading_bot: its expected
    decisions on the recorded gold and BTCUSD M5 bars come from the Python mirror with the default inputs. The
    mirror itself is checked against the research class written apart from it (tests/test_overlap_scalper.py)."""
    for symbol in E6_SYMBOLS:
        _e6_expected(symbol)


def _e6_expected(symbol: str) -> None:
    import pandas as pd

    from tools.mirror import engines as me
    from tools.mirror import indicators as ind
    from tools.pairs import SPECS
    from tools.parity import reference as ref

    out = FIXTURES / "parity"
    with gzip.open(out / f"{symbol}-M5-bars.csv.gz", "rt") as f:
        bars = pd.read_csv(f)
    digits, point = SPECS[symbol]
    x = ind.BarCtx(
        300,
        bars["time_utc"].astype(int).tolist(),
        bars["open"].tolist(),
        bars["high"].tolist(),
        bars["low"].tolist(),
        bars["close"].tolist(),
        bars["spread"].astype(int).tolist(),
    )
    engine = me.OverlapScalper(me.ScalpParams())
    engine.prepare(x)
    spec = me.Spec(symbol, symbol, digits, point)
    decide_from = ref.utc(*PARITY_DECIDE_FROM)
    rows = []
    for i in range(x.n):
        if x.t[i] < decide_from:
            continue
        d = engine.evaluate(x, i, me.bar_tick(x, i, spec), spec)
        if d.has_signal:
            rows.append((x.t[i], 1, me.side_name(d.side), d.entry, d.sl, d.tp, d.expires, d.reason))
        else:
            rows.append((x.t[i], 0, "", float("nan"), float("nan"), float("nan"), 0, d.reason))
    frame = pd.DataFrame(rows, columns=["time_utc", "signal", "side", "entry", "sl", "tp", "expires_utc", "reason"])
    with gzip.open(out / f"overlap_scalper-{symbol}-expected.csv.gz", "wt", newline="") as f:
        frame.to_csv(f, index=False, float_format=f"%.{digits}f")
    n = int(frame["signal"].sum())
    print(f"parity fixture overlap_scalper {symbol} (from the mirror): {len(frame)} bars, {n} signals")


# ----------------------------------------------------------------------------- E7 and E8 (PRD 16 B55)

INDEX_M1_FROM = "2026-07-01"  # E7's one-minute bars: the 14 full sessions before its first decision, and more
INDEX_E7_DECIDE_FROM = (2026, 8, 1)
INDEX_SOURCES = {"USTEC": "USTECm", "US500": "US500m"}  # our name: the broker's, in the research store
INDEX_CASES = [("noise_area", "USTEC", "M1"), ("index_dip", "USTEC", "H1"), ("index_dip", "US500", "H1")]
INDEX_COLUMNS = ["time_utc", "signal", "side", "entry", "sl", "tp", "expires_utc", "reason"]


def _hourly(bars):
    """One-minute bars -> H1 bars as the server builds them (tests/test_index_engines.py hourly)."""
    agg = bars.resample("1h", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "spread": "last", "tick_volume": "sum"}
    )
    return agg.dropna(subset=["open"])


def index_bars() -> None:
    """The recorded index bars E7 and E8 are checked on, from the broker's own history (the research store):
    USTEC's one-minute bars from INDEX_M1_FROM, and USTEC's and US500's H1 bars over everything the store has."""
    from tools.research import store

    out = FIXTURES / "parity"
    for base, symbol in INDEX_SOURCES.items():
        bars, _ = store.load(symbol)
        frames = {"H1": _hourly(bars)}
        if base == "USTEC":
            frames["M1"] = bars[bars.index >= INDEX_M1_FROM]
        for tf, b in frames.items():
            frame = b[["open", "high", "low", "close", "spread", "tick_volume"]].copy()
            frame.insert(0, "time_utc", store.seconds(b.index))
            frame["spread"] = frame["spread"].astype(int)
            frame["tick_volume"] = frame["tick_volume"].astype("int64")
            with gzip.open(out / f"{base}-{tf}-bars.csv.gz", "wt", newline="") as f:
                frame.to_csv(f, index=False, float_format="%.2f")
            print(f"parity bars {base} {tf}: {len(frame)} bars")


def index_decisions(engine_name: str, base: str, bars):
    """What the mirror of E7 or E8 decides at each bar it looks at, and whether a buy and a sell would be out there
    by its rule. Returns (decisions, exits)."""
    import pandas as pd

    from tools.mirror import engines as me
    from tools.mirror import indicators as ind
    from tools.pairs import SPECS

    digits, point = SPECS[base]
    engine = me.NoiseArea() if engine_name == "noise_area" else me.IndexDip()
    x = ind.BarCtx(
        engine.tf_s,
        bars["time_utc"].astype(int).tolist(),
        bars["open"].tolist(),
        bars["high"].tolist(),
        bars["low"].tolist(),
        bars["close"].tolist(),
        bars["spread"].astype(int).tolist(),
    )
    x.v = bars["tick_volume"].astype(float).tolist()
    x.point = point
    engine.prepare(x)
    spec = me.Spec(base, base, digits, point)
    decide_from = int(datetime(*INDEX_E7_DECIDE_FROM, tzinfo=UTC).timestamp()) if engine_name == "noise_area" else 0
    rows, exits = [], []
    for i in range(x.n):
        if x.t[i] < decide_from or not engine.wants(x.t[i]):
            continue
        d = engine.evaluate(x, i, me.bar_tick(x, i, spec), spec)
        if d.has_signal:
            rows.append((x.t[i], 1, me.side_name(d.side), d.entry, d.sl, d.tp, d.expires, d.reason))
        else:
            rows.append((x.t[i], 0, "", float("nan"), float("nan"), float("nan"), 0, d.reason))
        exits.append((x.t[i], int(engine.exit_now(x, i, me.BUY)), int(engine.exit_now(x, i, me.SELL))))
    return (
        pd.DataFrame(rows, columns=INDEX_COLUMNS),
        pd.DataFrame(exits, columns=["time_utc", "exit_buy", "exit_sell"]),
    )


def index_expected() -> None:
    """E7 and E8 have no reference in trading_bot: their expected decisions on the recorded bars come from the
    Python mirror, which is checked against the research code that judged the rules (tests/test_index_engines.py)."""
    import pandas as pd

    from tools.pairs import SPECS

    out = FIXTURES / "parity"
    for engine_name, base, tf in INDEX_CASES:
        with gzip.open(out / f"{base}-{tf}-bars.csv.gz", "rt") as f:
            bars = pd.read_csv(f)
        decisions, exits = index_decisions(engine_name, base, bars)
        digits = SPECS[base][0]
        with gzip.open(out / f"{engine_name}-{base}-expected.csv.gz", "wt", newline="") as f:
            decisions.to_csv(f, index=False, float_format=f"%.{digits}f")
        with gzip.open(out / f"{engine_name}-{base}-exits.csv.gz", "wt", newline="") as f:
            exits.to_csv(f, index=False)
        n = int(decisions["signal"].sum())
        print(f"parity fixture {engine_name} {base} (from the mirror): {len(decisions)} bars, {n} signals, "
              f"{int(exits['exit_buy'].sum())} buy and {int(exits['exit_sell'].sum())} sell exits")  # fmt: skip


def write_mql5_files() -> None:
    """Plain CSV copies of the recorded bars and expected decisions, where MQL5 scripts can read them."""
    src = FIXTURES / "parity"
    dst = MQL5_FILES / "parity"
    dst.mkdir(parents=True, exist_ok=True)
    for gz in sorted(src.glob("*.csv.gz")):
        with gzip.open(gz, "rt") as f:
            (dst / gz.name.removesuffix(".gz")).write_text(f.read().replace("\r\n", "\n"))
    print(f"MQL5 fixture files written to {dst}")


def build_reference() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    (FIXTURES / "clock_cases.json").write_text(json.dumps(clock_cases(), separators=(",", ":")))
    (FIXTURES / "indicator_cases.json").write_text(json.dumps(indicator_cases(), separators=(",", ":")))
    (FIXTURES / "risk_cases.json").write_text(json.dumps(risk_cases(), indent=1))
    if not (FIXTURES / "licence_vector.json").exists():
        (FIXTURES / "licence_vector.json").write_text(json.dumps(licence_vector(), indent=1))
    parity_fixtures()


def main(argv: list[str]) -> int:
    what = argv[1] if len(argv) > 1 else ""
    if what == "reference":
        build_reference()
        e6_expected()
        write_mql5_cases()
        write_mql5_files()
    elif what == "mql5":
        e6_expected()
        index_expected()
        write_mql5_cases()
        write_mql5_files()
    elif what == "index":
        index_bars()
        index_expected()
        write_mql5_files()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
