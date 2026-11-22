"""Line-by-line Python mirror of mql5/Include/Neke/Engines/RangeBreakout.mqh and Zones.mqh.

The mirror follows the MQL5 statements (not the reference's numpy code), so comparing it with the reference on
recorded bars checks the port's logic. See tools/mirror/clock.py for why this mirror exists.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

from tools.mirror import clock as ck
from tools.mirror import indicators as ind
from tools.mirror.indicators import NA, BarCtx, is_na

BUY, SELL = 1, -1
STOP_RANGE_MID, STOP_RANGE_OPPOSITE, STOP_ATR = 0, 1, 2
TARGET_RR, TARGET_PREV_DAY, TARGET_STRUCTURE = 0, 1, 2
TREND_NONE, TREND_EMA = 0, 1
CONFIRM_TOUCH, CONFIRM_REJECTION = 0, 1
OB_LOOKBACK = 5


def nk_round(price: float, digits: int) -> float:
    """NormalizeDouble: round half away from zero to `digits` decimals."""
    scale = 10.0**digits
    v = math.floor(abs(price) * scale + 0.5) / scale
    return v if price >= 0 else -v


def side_name(side: int) -> str:
    return "buy" if side >= 0 else "sell"


def nk_num(v: float, max_digits: int = 4) -> str:
    s = f"{v:.{max_digits}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


@dataclass
class Spec:
    name: str
    base: str
    digits: int
    point: float


@dataclass
class Tick:
    bid: float
    ask: float
    time: int


@dataclass
class Decision:
    has_signal: bool
    reason: str
    side: int = 0
    entry: float = 0.0
    sl: float = 0.0
    tp: float = 0.0
    expires: int = 0


def none(reason: str) -> Decision:
    return Decision(False, reason)


def levels_valid(side: int, entry: float, sl: float, tp: float) -> tuple[bool, str]:
    if not sl > 0 or not tp > 0:
        return False, "signal must carry SL and TP"
    if side == BUY and not (sl < entry < tp):
        return False, "buy needs sl < entry < tp"
    if side == SELL and not (tp < entry < sl):
        return False, "sell needs tp < entry < sl"
    return True, ""


def bar_tick(x: BarCtx, i: int, spec: Spec) -> Tick:
    return Tick(x.c[i], nk_round(x.c[i] + x.spread[i] * spec.point, spec.digits), x.t[i] + x.tf_s)


# ----------------------------------------------------------------------------- E1 range breakout


@dataclass
class RangeParams:
    tz: int = ck.TZ_UTC
    range_start: int = 0
    range_end: int = 7 * 60
    entry_end: int = 11 * 60
    exit_time: int = 16 * 60
    buffer_atr: float = 0.1
    min_range_atr: float = 0.0
    max_range_atr: float = 0.0
    stop: int = STOP_RANGE_MID
    sl_atr_mult: float = 1.5
    rr: float = 1.5
    target: int = TARGET_RR
    min_target_r: float = 1.0
    trend: int = TREND_NONE
    ema_period: int = 200
    htf: int = ind.HTF_NONE
    vol_band: bool = False
    vol_lookback: int = 1920
    vol_min_pct: float = 0.0
    vol_max_pct: float = 100.0
    max_spread_stop_frac: float = 0.0
    max_hold_minutes: int = 0
    range_name: str = "Asian"


@dataclass
class RangeBreakout:
    p: RangeParams = field(default_factory=RangeParams)
    atr_period: int = 14
    tf_s: int = 900

    def min_history(self) -> int:
        return max(3 * self.atr_period, 30)

    def wants(self, bar_open_utc: int) -> bool:
        close_t = bar_open_utc + self.tf_s
        m = ck.clock_minutes(close_t, self.p.tz)
        return self.p.range_end < m <= self.p.entry_end

    def prepare(self, x: BarCtx) -> None:
        x.atr = ind.atr(x, self.atr_period)
        x.ema = ind.ema_of(x.c, self.p.ema_period)
        x.htf = ind.htf_trend(x, self.p.htf)
        x.pct = ind.atr_percentile(x.atr, self.p.vol_lookback) if self.p.vol_band else [NA] * x.n

    def evaluate(self, x: BarCtx, i: int, tick: Tick, spec: Spec) -> Decision:
        p = self.p
        if i < 0 or i >= x.n or i + 1 < self.min_history():
            return none("not enough history")
        bar_open = x.t[i]
        close_t = bar_open + x.tf_s
        if not self.wants(bar_open):
            return none("outside entry window")
        day = ck.local_midnight(close_t, p.tz)
        r0 = ck.local_to_utc(day + p.range_start * 60, p.tz)
        r1 = ck.local_to_utc(day + p.range_end * 60, p.tz)
        a0 = x.lower_bound(r0)
        a1 = x.lower_bound(r1)
        expected = (r1 - r0) / x.tf_s
        if (a1 - a0) < 0.8 * expected or a1 > i:
            return none("range incomplete (market gap)")
        rh = x.max_high(a0, a1)
        rl = x.min_low(a0, a1)
        mid = (rh + rl) / 2.0
        av = x.atr[i]
        if is_na(av) or not av > 0:
            return none("ATR unavailable")
        if p.vol_band:
            pct = x.pct[i]
            if is_na(pct):
                return none("volatility rank warming up")
            if not (p.vol_min_pct <= pct <= p.vol_max_pct):
                return none(f"volatility outside band (p{pct:.0f})")
        width = rh - rl
        if p.max_range_atr > 0 and width > p.max_range_atr * av:
            return none(f"range too wide ({width / av:.1f} ATR)")
        if p.min_range_atr > 0 and width < p.min_range_atr * av:
            return none(f"range too narrow ({width / av:.1f} ATR < {nk_num(p.min_range_atr)})")
        buf = p.buffer_atr * av
        prev, prev_buf = mid, 0.0
        prev_known = True
        if i - 1 >= a1:
            prev = x.c[i - 1]
            if is_na(x.atr[i - 1]):
                prev_known = False
            else:
                prev_buf = p.buffer_atr * x.atr[i - 1]
        side = 0
        if prev_known and x.c[i] > rh + buf and prev <= rh + prev_buf:
            side = BUY
        elif prev_known and x.c[i] < rl - buf and prev >= rl - prev_buf:
            side = SELL
        if side == 0:
            return none("no breakout")
        if p.trend == TREND_EMA:
            e = x.ema[i]
            if is_na(e):
                return none("EMA warming up")
            if (side == BUY and x.c[i] <= e) or (side == SELL and x.c[i] >= e):
                return none("against the EMA trend")
        why = ind.htf_block(p.htf, side, x.htf[i])
        if why:
            return none(why)
        if side == BUY:
            entry = tick.ask
            sl = (
                mid
                if p.stop == STOP_RANGE_MID
                else (rl if p.stop == STOP_RANGE_OPPOSITE else entry - p.sl_atr_mult * av)
            )
            tp = entry + p.rr * (entry - sl)
        else:
            entry = tick.bid
            sl = (
                mid
                if p.stop == STOP_RANGE_MID
                else (rh if p.stop == STOP_RANGE_OPPOSITE else entry + p.sl_atr_mult * av)
            )
            tp = entry - p.rr * (sl - entry)
        target_note = nk_num(p.rr, 2) + "R"
        risk = abs(entry - sl)
        if not risk > 0:
            return none("price beyond the stop")
        if p.max_spread_stop_frac > 0:
            spread = tick.ask - tick.bid
            if spread > p.max_spread_stop_frac * risk:
                return none(
                    f"spread {spread / risk * 100.0:.0f}% of the stop (max {p.max_spread_stop_frac * 100.0:.0f}%)"
                )
        if p.target == TARGET_PREV_DAY:
            d0 = x.lower_bound(ck.local_to_utc(day, p.tz) - ck.DAY_S)
            d1 = a0
            if d1 > d0:
                level = x.max_high(d0, d1) if side == BUY else x.min_low(d0, d1)
                if abs(level - entry) >= p.min_target_r * abs(entry - sl) and (level - entry) * side > 0:
                    tp = level
                    target_note = "previous day's " + ("high" if side == BUY else "low")
        expires = ck.local_to_utc(day + p.exit_time * 60, p.tz)
        if p.max_hold_minutes > 0 and close_t + p.max_hold_minutes * 60 < expires:
            expires = close_t + p.max_hold_minutes * 60
        if expires <= close_t:
            return none("after the time exit")
        d = Decision(
            True, "", side, nk_round(entry, spec.digits), nk_round(sl, spec.digits), nk_round(tp, spec.digits), expires
        )
        stop_name = {STOP_RANGE_MID: "range_mid", STOP_RANGE_OPPOSITE: "range_opposite", STOP_ATR: "atr"}[p.stop]
        d.reason = (
            f"breakout {side_name(side)} of {p.range_name} range {nk_round(rl, spec.digits):.{spec.digits}f}-"
            f"{nk_round(rh, spec.digits):.{spec.digits}f} ({width / av:.1f} ATR), SL {stop_name}, {target_note}"
        )
        ok, bad = levels_valid(side, d.entry, d.sl, d.tp)
        if not ok:
            return none("price beyond levels: " + bad)
        if (side == SELL and d.sl <= tick.ask) or (side == BUY and d.sl >= tick.bid):
            return none("SL inside the spread")
        return d


# ----------------------------------------------------------------------------- E2 order block


@dataclass
class Zone:
    side: int
    distal: float
    proximal: float
    impulse: int


@dataclass
class ZoneParams:
    lookback_bars: int = 300
    max_zone_age_bars: int = 96
    displacement_atr: float = 1.5
    swing_len: int = 3
    require_bos: bool = True
    base_max_candles: int = 3
    base_max_range_atr: float = 0.8
    confirm: int = CONFIRM_TOUCH
    trend: int = TREND_EMA
    ema_period: int = 200
    htf: int = ind.HTF_NONE
    session_tz: int = ck.TZ_UTC
    session_start: int = 7 * 60
    session_end: int = 17 * 60
    vol_band: bool = False
    vol_lookback: int = 1920
    vol_min_pct: float = 0.0
    vol_max_pct: float = 100.0
    rr: float = 2.0
    target: int = TARGET_RR
    min_target_r: float = 1.0
    sl_buffer_atr: float = 0.2
    min_stop_atr: float = 0.0
    max_stop_atr: float = 0.0
    max_hold_minutes: int = 480
    exit_before_rollover: bool = True
    rollover_utc: int = 21 * 60


@dataclass
class OrderBlock:
    p: ZoneParams = field(default_factory=ZoneParams)
    atr_period: int = 14
    tf_s: int = 900

    def min_history(self) -> int:
        return max(3 * self.atr_period, 30)

    def wants(self, bar_open_utc: int) -> bool:
        close_t = bar_open_utc + self.tf_s
        return ck.in_window(ck.clock_minutes(close_t, self.p.session_tz), self.p.session_start, self.p.session_end)

    kind_name = "order block"

    def impulse_ok(self, x: BarCtx, i: int, body: float) -> bool:
        if not self.p.require_bos:
            return True
        up = i > 0 and body > 0 and not is_na(x.sh[i - 1]) and x.c[i] > x.sh[i - 1]
        down = i > 0 and body < 0 and not is_na(x.sl[i - 1]) and x.c[i] < x.sl[i - 1]
        return up or down

    def prepare(self, x: BarCtx) -> None:
        p = self.p
        x.atr = ind.atr(x, self.atr_period)
        x.ema = ind.ema_of(x.c, p.ema_period)
        x.htf = ind.htf_trend(x, p.htf)
        x.sh, x.sl = ind.confirmed_swings(x, p.swing_len)
        x.pct = ind.atr_percentile(x.atr, p.vol_lookback) if p.vol_band else [NA] * x.n
        x.impulse = [False] * x.n
        for i in range(x.n):
            a = x.atr[i]
            body = x.c[i] - x.o[i]
            big = (not is_na(a)) and a > 0 and abs(body) >= p.displacement_atr * a
            x.impulse[i] = big and self.impulse_ok(x, i, body)

    def find_zones(self, x: BarCtx, start: int, to_excl: int) -> list[Zone]:
        p = self.p
        zones: list[Zone] = []
        for d in range(start, to_excl):
            if not x.impulse[d]:
                continue
            a = x.atr[d]
            body = x.c[d] - x.o[d]
            if d < OB_LOOKBACK or is_na(a) or not a > 0 or abs(body) < p.displacement_atr * a:
                continue
            bull = body > 0
            if p.require_bos:
                level = x.sh[d - 1] if bull else x.sl[d - 1]
                if is_na(level) or (bull and x.c[d] <= level) or (not bull and x.c[d] >= level):
                    continue
            b = d - 1
            while b > d - 1 - OB_LOOKBACK:
                if (bull and x.c[b] < x.o[b]) or (not bull and x.c[b] > x.o[b]):
                    zones.append(Zone(BUY if bull else SELL, x.l[b] if bull else x.h[b], x.h[b] if bull else x.l[b], d))
                    break
                b -= 1
        return zones

    @staticmethod
    def structure_target(x: BarCtx, i: int, side: int, entry: float, zones: list[Zone]) -> tuple[bool, float]:
        found = False
        level = 0.0
        if side == BUY:
            for z in zones:
                if z.side != SELL:
                    continue
                v = min(z.distal, z.proximal)
                if v > entry and (not found or v < level):
                    level, found = v, True
            s = x.sh[i]
            if not is_na(s) and s > entry and (not found or s < level):
                level, found = s, True
            return found, level
        for z in zones:
            if z.side != BUY:
                continue
            v = max(z.distal, z.proximal)
            if v < entry and (not found or v > level):
                level, found = v, True
        s2 = x.sl[i]
        if not is_na(s2) and s2 < entry and (not found or s2 > level):
            level, found = s2, True
        return found, level

    def evaluate(self, x: BarCtx, i: int, tick: Tick, spec: Spec) -> Decision:
        p = self.p
        if i < 0 or i >= x.n or i + 1 < self.min_history():
            return none("not enough history")
        bar_open = x.t[i]
        close_t = bar_open + x.tf_s
        if not ck.in_window(ck.clock_minutes(close_t, p.session_tz), p.session_start, p.session_end):
            return none("outside session")
        av = x.atr[i]
        if is_na(av) or not av > 0:
            return none("ATR unavailable")
        if p.vol_band:
            pct = x.pct[i]
            if is_na(pct):
                return none("volatility rank warming up")
            if not (p.vol_min_pct <= pct <= p.vol_max_pct):
                return none(f"volatility outside band (p{pct:.0f})")
        start = max(1, i - p.max_zone_age_bars)
        zones = self.find_zones(x, start, i)
        best = -1
        hit_buy = hit_sell = False
        for k, z in enumerate(zones):
            frm = z.impulse + 1
            if z.side == BUY:
                fresh = frm >= i or x.min_low(frm, i) > z.proximal
                touched = x.l[i] <= z.proximal and x.c[i] > z.distal
                confirmed = p.confirm == CONFIRM_TOUCH or x.c[i] > z.proximal
            else:
                fresh = frm >= i or x.max_high(frm, i) < z.proximal
                touched = x.h[i] >= z.proximal and x.c[i] < z.distal
                confirmed = p.confirm == CONFIRM_TOUCH or x.c[i] < z.proximal
            if not (fresh and touched and confirmed):
                continue
            if z.side == BUY:
                hit_buy = True
            else:
                hit_sell = True
            if best < 0 or z.impulse > zones[best].impulse:
                best = k
        if best < 0:
            return none(f"no fresh {self.kind_name} touched")
        if hit_buy and hit_sell:
            return none("conflicting zones")
        z = zones[best]
        if p.trend == TREND_EMA:
            e = x.ema[i]
            if is_na(e):
                return none("EMA warming up")
            if (z.side == BUY and x.c[i] <= e) or (z.side == SELL and x.c[i] >= e):
                return none("against the EMA trend")
        why = ind.htf_block(p.htf, z.side, x.htf[i])
        if why:
            return none(why)
        buf = p.sl_buffer_atr * av
        if z.side == BUY:
            entry = tick.ask
            sl = z.distal - buf
            tp = entry + p.rr * (entry - sl)
        else:
            entry = tick.bid
            sl = z.distal + buf
            tp = entry - p.rr * (sl - entry)
        target_note = nk_num(p.rr, 2) + "R"
        if p.target == TARGET_STRUCTURE:
            found, level = self.structure_target(x, i, z.side, entry, zones)
            if found and abs(level - entry) >= p.min_target_r * abs(entry - sl):
                tp = level
                target_note = "structure target"
        stop_atr = abs(entry - sl) / av
        if stop_atr < p.min_stop_atr:
            return none(f"stop too tight ({stop_atr:.2f} ATR < {nk_num(p.min_stop_atr)})")
        if p.max_stop_atr > 0 and stop_atr > p.max_stop_atr:
            return none(f"stop too wide ({stop_atr:.2f} ATR > {nk_num(p.max_stop_atr)})")
        d = Decision(
            True,
            "",
            z.side,
            nk_round(entry, spec.digits),
            nk_round(sl, spec.digits),
            nk_round(tp, spec.digits),
            ck.exit_time(close_t, p.max_hold_minutes, p.exit_before_rollover, p.rollover_utc),
        )
        d.reason = f"{self.kind_name} {side_name(z.side)} zone, {target_note}"
        ok, bad = levels_valid(z.side, d.entry, d.sl, d.tp)
        if not ok:
            return none("price beyond levels: " + bad)
        if (z.side == SELL and d.sl <= tick.ask) or (z.side == BUY and d.sl >= tick.bid):
            return none("SL inside the spread")
        return d


# ----------------------------------------------------------------------------- E3 supply/demand


@dataclass
class SupplyDemand(OrderBlock):
    """Engines/Zones.mqh CNkSupplyDemand: the order block's rules with a base-and-leg-out zone."""

    kind_name = "supply/demand"

    def impulse_ok(self, x: BarCtx, i: int, body: float) -> bool:
        return True

    def find_zones(self, x: BarCtx, start: int, to_excl: int) -> list[Zone]:
        p = self.p
        zones: list[Zone] = []
        for e in range(start, to_excl):
            if not x.impulse[e]:
                continue
            a = x.atr[e]
            body = x.c[e] - x.o[e]
            if e < p.base_max_candles + 1 or is_na(a) or not a > 0 or abs(body) < p.displacement_atr * a:
                continue
            base_n, first = 0, e
            b = e - 1
            while b > e - 1 - p.base_max_candles:
                ab = x.atr[b]
                if not is_na(ab) and ab > 0 and x.h[b] - x.l[b] <= p.base_max_range_atr * ab:
                    base_n += 1
                    first = b
                    b -= 1
                else:
                    break
            if base_n == 0:
                continue
            if body > 0:
                distal = min(x.l[k] for k in range(first, e))
                proximal = max(max(x.o[k], x.c[k]) for k in range(first, e))
                if proximal > distal and x.c[e] > proximal:
                    zones.append(Zone(BUY, distal, proximal, e))
            else:
                distal = max(x.h[k] for k in range(first, e))
                proximal = min(min(x.o[k], x.c[k]) for k in range(first, e))
                if proximal < distal and x.c[e] < proximal:
                    zones.append(Zone(SELL, distal, proximal, e))
        return zones


# ----------------------------------------------------------------------------- E6 overlap scalper (owner build)
#
# PRD 7.2 E6 and 16 B34. No reference in trading_bot: this mirror and the research class
# tools/research/strategies.py OverlapScalp are written apart and checked against each other on recorded bars.

SCALP_PULLBACK, SCALP_BURST = 0, 1
SCALP_ALWAYS, SCALP_OVERLAP = 0, 1  # ENUM_NK_SCALP_HOURS (PRD 16 B37)


@dataclass
class ScalpParams:
    rule: int = SCALP_PULLBACK
    hours: int = SCALP_ALWAYS  # Always: every bar; Overlap: the window below, weekdays
    tz: int = ck.TZ_LONDON
    session_start: int = 13 * 60  # entries on bars that close after this ...
    entry_end: int = 15 * 60 + 45  # ... up to and including this
    exit_time: int = 16 * 60  # every trade is out by then (London's close)
    ema_fast: int = 20
    ema_slow: int = 50
    pullback_bars: int = 3
    touch_atr: float = 0.2
    sl_buffer_atr: float = 0.2
    burst_range_atr: float = 1.5
    burst_body_frac: float = 0.6
    burst_close_frac: float = 0.25
    min_stop_atr: float = 0.5
    max_stop_atr: float = 2.0
    rr: float = 1.0
    max_hold_minutes: int = 60
    max_spread_stop_frac: float = 0.25


@dataclass
class OverlapScalper:
    """Engines/OverlapScalper.mqh CNkOverlapScalper."""

    p: ScalpParams = field(default_factory=ScalpParams)
    atr_period: int = 14
    tf_s: int = 300

    def min_history(self) -> int:
        return max(3 * self.atr_period, 30)

    def wants(self, bar_open_utc: int) -> bool:
        if self.p.hours == SCALP_ALWAYS:
            return True
        close = bar_open_utc + self.tf_s
        m = ck.clock_minutes(close, self.p.tz)
        if not (self.p.session_start < m <= self.p.entry_end):
            return False
        # Monday to Friday on that clock: BTCUSD trades at weekends, the overlap does not (PRD 16 B35)
        dow = time.gmtime(ck.utc_to_local(close, self.p.tz)).tm_wday  # Monday = 0
        return dow < 5

    def prepare(self, x: BarCtx) -> None:
        x.atr = ind.atr(x, self.atr_period)
        x.ema = ind.ema_of(x.c, self.p.ema_fast)
        x.ema2 = ind.ema_of(x.c, self.p.ema_slow)

    def evaluate(self, x: BarCtx, i: int, tick: Tick, spec: Spec) -> Decision:
        p = self.p
        if i < 0 or i >= x.n or i + 1 < self.min_history():
            return none("not enough history")
        close_t = x.t[i] + x.tf_s
        if not self.wants(x.t[i]):
            return none("outside the overlap")
        av = x.atr[i]
        if is_na(av) or not av > 0:
            return none("ATR unavailable")
        side = 0
        level = 0.0
        if p.rule == SCALP_PULLBACK:
            ef = x.ema[i]
            es = x.ema2[i]
            if is_na(ef) or is_na(es):
                return none("EMA warming up")
            up = ef > es and x.c[i] > es
            down = ef < es and x.c[i] < es
            if not up and not down:
                return none("no trend")
            touched = False
            low = math.inf
            high = -math.inf
            for k in range(i - p.pullback_bars + 1, i + 1):
                if x.l[k] < low:
                    low = x.l[k]
                if x.h[k] > high:
                    high = x.h[k]
                if is_na(x.ema[k]) or is_na(x.atr[k]):
                    continue
                if up and x.l[k] <= x.ema[k] + p.touch_atr * x.atr[k]:
                    touched = True
                if down and x.h[k] >= x.ema[k] - p.touch_atr * x.atr[k]:
                    touched = True
            if not touched:
                return none("no pullback to the EMA")
            if up:
                if not (x.c[i] > x.o[i] and x.c[i] > ef and x.c[i] > x.h[i - 1]):
                    return none("no bounce")
                side = BUY
                level = low - p.sl_buffer_atr * av
            else:
                if not (x.c[i] < x.o[i] and x.c[i] < ef and x.c[i] < x.l[i - 1]):
                    return none("no bounce")
                side = SELL
                level = high + p.sl_buffer_atr * av
            note = "pullback"
        else:
            pa = x.atr[i - 1]
            if is_na(pa) or not pa > 0:
                return none("ATR unavailable")
            rng = x.h[i] - x.l[i]
            body = abs(x.c[i] - x.o[i])
            if rng < p.burst_range_atr * pa:
                return none(f"no burst ({rng / pa:.1f} ATR)")
            if body < p.burst_body_frac * rng:
                return none("burst body too small")
            if x.c[i] > x.o[i] and x.c[i] >= x.h[i] - p.burst_close_frac * rng:
                side = BUY
            elif x.c[i] < x.o[i] and x.c[i] <= x.l[i] + p.burst_close_frac * rng:
                side = SELL
            else:
                return none("burst closed off its extreme")
            level = (x.h[i] + x.l[i]) / 2.0
            note = "burst"
        dist = (x.c[i] - level) * side
        if dist < p.min_stop_atr * av:
            return none(f"stop too small ({dist / av:.2f} ATR)")
        if p.max_stop_atr > 0 and dist > p.max_stop_atr * av:
            return none(f"stop too large ({dist / av:.2f} ATR)")
        entry = tick.ask if side == BUY else tick.bid
        sl = level
        risk = (entry - sl) * side
        if not risk > 0:
            return none("price beyond the stop")
        tp = entry + side * p.rr * risk
        if p.max_spread_stop_frac > 0:
            spread = tick.ask - tick.bid
            if spread > p.max_spread_stop_frac * risk:
                return none(
                    f"spread {spread / risk * 100.0:.0f}% of the stop (max {p.max_spread_stop_frac * 100.0:.0f}%)"
                )
        expires = close_t + p.max_hold_minutes * 60
        if p.hours == SCALP_OVERLAP:
            day = ck.local_midnight(close_t, p.tz)
            expires = ck.local_to_utc(day + p.exit_time * 60, p.tz)
            if p.max_hold_minutes > 0 and close_t + p.max_hold_minutes * 60 < expires:
                expires = close_t + p.max_hold_minutes * 60
        if expires <= close_t:
            return none("after the time exit")
        d = Decision(
            True, "", side, nk_round(entry, spec.digits), nk_round(sl, spec.digits), nk_round(tp, spec.digits), expires
        )
        d.reason = f"{note} {side_name(side)}, stop {dist / av:.1f} ATR, {nk_num(p.rr, 2)}R"
        ok, bad = levels_valid(side, d.entry, d.sl, d.tp)
        if not ok:
            return none("price beyond levels: " + bad)
        if (side == SELL and d.sl <= tick.ask) or (side == BUY and d.sl >= tick.bid):
            return none("SL inside the spread")
        return d
