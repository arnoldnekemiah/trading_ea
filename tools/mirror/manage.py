"""Line-by-line Python mirror of mql5/Include/Neke/Manage.mqh (exits and stop management).
See tools/mirror/clock.py for why this mirror exists."""

from __future__ import annotations

from dataclasses import dataclass

from tools.mirror.engines import BUY, SELL, nk_round
from tools.mirror.indicators import NA, is_na

PRICE_EPS = 1e-9


@dataclass
class Management:
    breakeven_at_r: float = 0.0
    trail_atr_mult: float = 0.0
    trail_after_r: float = 0.0
    partial_tp_r: float = 0.0
    partial_fraction: float = 0.5
    stale_after_bars: int = 0
    stale_min_r: float = 0.3
    min_step_r: float = 0.0

    @classmethod
    def from_reference(cls, data: dict) -> Management:
        """The reference's Management settings (null = off) -> the MQL5 struct (0 = off)."""
        return cls(
            breakeven_at_r=data.get("breakeven_at_r") or 0.0,
            trail_atr_mult=data.get("trail_atr_mult") or 0.0,
            trail_after_r=data.get("trail_after_r") or 0.0,
            partial_tp_r=data.get("partial_tp_r") or 0.0,
            partial_fraction=data.get("partial_fraction", 0.5),
            stale_after_bars=data.get("stale_after_bars") or 0,
            stale_min_r=data.get("stale_min_r", 0.3),
            min_step_r=data.get("min_step_r") or 0.0,
        )

    @property
    def enabled(self) -> bool:
        return self.breakeven_at_r > 0 or self.trail_atr_mult > 0 or self.partial_tp_r > 0 or self.stale_after_bars > 0


@dataclass
class Trade:
    side: int
    entry: float
    initial_sl: float
    sl: float
    tp: float
    open_time: int
    tf_seconds: int = 300
    stale_checked: bool = False
    partial_done: bool = False
    partial_price: float = 0.0
    mfe_r: float = 0.0
    mae_r: float = 0.0


def same_price(a: float, b: float) -> bool:
    return abs(a - b) < PRICE_EPS


def profit_r(side: int, entry: float, initial_sl: float, price: float) -> float:
    risk = abs(entry - initial_sl)
    return (price - entry) * side / risk if risk > 0 else 0.0


def r_multiple(side: int, entry: float, exit_price: float, initial_sl: float) -> float:
    risk = abs(entry - initial_sl)
    if not risk > 0:
        return 0.0
    return (exit_price - entry) * side / risk


def resolve_bar_exit(
    side: int, sl: float, tp: float, high_bid: float, low_bid: float, spread: float, open_bid: float
) -> tuple[bool, str, float]:
    if side == BUY:
        op = open_bid
        hit_sl = sl > 0 and low_bid <= sl
        hit_tp = tp > 0 and high_bid >= tp
        gapped = sl > 0 and op > 0 and op <= sl
    else:
        hi, lo = high_bid + spread, low_bid + spread
        op = open_bid + spread if open_bid > 0 else 0.0
        hit_sl = sl > 0 and hi >= sl
        hit_tp = tp > 0 and lo <= tp
        gapped = sl > 0 and op > 0 and op >= sl
    if hit_sl:
        return True, "sl", (op if gapped else sl)
    if hit_tp:
        return True, "tp", tp
    return False, "", 0.0


def resolve_tick_exit(side: int, sl: float, tp: float, bid: float, ask: float) -> tuple[bool, str, float]:
    px = bid if side == BUY else ask
    if side == BUY:
        if sl > 0 and px <= sl:
            return True, "sl", px
        if tp > 0 and px >= tp:
            return True, "tp", tp
    else:
        if sl > 0 and px >= sl:
            return True, "sl", px
        if tp > 0 and px <= tp:
            return True, "tp", tp
    return False, "", 0.0


def managed_sl(
    side: int,
    entry: float,
    initial_sl: float,
    current_sl: float,
    price: float,
    breakeven_at_r: float,
    trail_distance: float,
    trail_after_r: float,
) -> tuple[bool, float]:
    risk = abs(entry - initial_sl)
    if not risk > 0:
        return False, 0.0
    pr = (price - entry) * side / risk
    have = False
    best = 0.0
    if breakeven_at_r > 0 and pr >= breakeven_at_r:
        best = entry
        have = True
    if trail_distance > 0 and (not trail_after_r > 0 or pr >= trail_after_r):
        trailed = price - side * trail_distance
        if not have or (trailed > best if side == BUY else trailed < best):
            best = trailed
        have = True
    if not have:
        return False, 0.0
    improves = best > current_sl if side == BUY else best < current_sl
    if not improves:
        return False, 0.0
    return True, best


def partial_level(side: int, entry: float, initial_sl: float, partial_tp_r: float) -> float:
    return entry + side * partial_tp_r * abs(entry - initial_sl)


def partial_hit(side: int, level: float, high_bid: float, low_bid: float, spread: float) -> bool:
    return high_bid >= level if side == BUY else low_bid + spread <= level


def blended_exit(partial_done: bool, partial_price: float, fraction: float, exit_price: float) -> float:
    return fraction * partial_price + (1.0 - fraction) * exit_price if partial_done else exit_price


def exit_label(entry: float, initial_sl: float, sl: float) -> str:
    if same_price(sl, initial_sl):
        return "sl"
    return "be" if same_price(sl, entry) else "trail"


def stop_label(side: int, entry: float, initial_sl: float, sl: float, reason: str) -> str:
    if reason != "sl" or not sl > 0 or not initial_sl > 0 or (sl - initial_sl) * side <= 0:
        return reason
    return exit_label(entry, initial_sl, sl)


def manager_after_bar(t: Trade, m: Management, bar_end: int, close_px: float, atr_now: float, digits: int) -> str:
    if m.stale_after_bars > 0 and not t.stale_checked and bar_end >= t.open_time + m.stale_after_bars * t.tf_seconds:
        t.stale_checked = True
        if profit_r(t.side, t.entry, t.initial_sl, close_px) < m.stale_min_r:
            return "stale"
    if not m.breakeven_at_r > 0 and not m.trail_atr_mult > 0:
        return ""
    atr_ok = (not is_na(atr_now)) and atr_now > 0
    trail = atr_now * m.trail_atr_mult if (m.trail_atr_mult > 0 and atr_ok) else 0.0
    moved, new_sl = managed_sl(t.side, t.entry, t.initial_sl, t.sl, close_px, m.breakeven_at_r, trail, m.trail_after_r)
    if moved:
        new_sl = nk_round(new_sl, digits)
        min_step = (m.min_step_r if m.min_step_r > 0 else 0.0) * abs(t.entry - t.initial_sl)
        if abs(new_sl - t.sl) >= min_step - PRICE_EPS:
            t.sl = new_sl
    return ""


def paper_bar(
    t: Trade,
    m: Management,
    bar_open: int,
    open_bid: float,
    high_bid: float,
    low_bid: float,
    close_bid: float,
    spread: float,
    atr_now: float,
    digits: int,
) -> tuple[bool, str, float, int]:
    is_hit, hit, hit_price = resolve_bar_exit(t.side, t.sl, t.tp, high_bid, low_bid, spread, open_bid)
    risk = abs(t.entry - t.initial_sl)
    if risk > 0:
        fav = (high_bid - t.entry) if t.side == BUY else (t.entry - (low_bid + spread))
        adv = (t.entry - low_bid) if t.side == BUY else ((high_bid + spread) - t.entry)
        t.mfe_r = max(t.mfe_r, fav / risk)
        t.mae_r = max(t.mae_r, adv / risk)
    if m.partial_tp_r > 0 and not t.partial_done and not (is_hit and hit != "tp"):
        level = partial_level(t.side, t.entry, t.initial_sl, m.partial_tp_r)
        if partial_hit(t.side, level, high_bid, low_bid, spread):
            t.partial_done = True
            t.partial_price = level
    if is_hit:
        label = exit_label(t.entry, t.initial_sl, t.sl) if hit == "sl" else "tp"
        return True, label, hit_price, bar_open + 59
    if not m.enabled:
        return False, "", 0.0, 0
    close_px = close_bid + (spread if t.side == SELL else 0.0)
    bar_end = bar_open + 60
    if manager_after_bar(t, m, bar_end, close_px, atr_now, digits) == "stale":
        return True, "stale", close_px, bar_open + 59
    return False, "", 0.0, 0


def simulate_pin(path: list[float], config: dict, side: int, digits: int = 5) -> list:
    """One recorded management case, replayed as Scripts/Neke/tests/TestManage.mqh replays it: an entry at 1.1000
    with a 10-pip stop and a 50-pip target, M1 bars following `path`, a flat ATR of 0.0004, a time exit after two
    hours at 1.1000. Returns [seconds, price, reason, mfe, mae] as the fixture stores them."""
    m = Management.from_reference(config)
    entry = 1.1000
    t = Trade(
        side=side,
        entry=entry,
        initial_sl=1.0990 if side == BUY else 1.1010,
        sl=0.0,
        tp=1.1050 if side == BUY else 1.0950,
        open_time=0,
        tf_seconds=300,
    )
    t.sl = t.initial_sl
    prev = 1.1000
    atr_now = 0.0004 if m.trail_atr_mult > 0 else NA
    for k, c in enumerate(path):
        high = max(prev, c) + 0.00005
        low = min(prev, c) - 0.00005
        closed, label, price, when = paper_bar(t, m, k * 60, prev, high, low, c, 0.0, atr_now, digits)
        prev = c
        if closed:
            final = nk_round(blended_exit(t.partial_done, t.partial_price, m.partial_fraction, price), digits)
            return [float(when), final, label, round(t.mfe_r, 6), round(t.mae_r, 6)]
    final = nk_round(blended_exit(t.partial_done, t.partial_price, m.partial_fraction, 1.1000), digits)
    return [7200.0, final, "time", round(t.mfe_r, 6), round(t.mae_r, 6)]


# ----------------------------------------------------------------------------- group exits (EA-FR-56, B39)
#
# Several positions of the EA on one symbol and one side, looked at together. No reference: the old bot held one
# position a symbol.


@dataclass
class GroupLeg:
    open_price: float
    volume: float  # lots it still holds
    risk_money: float  # what it risked at its first stop
    net: float  # floating profit + swap now, money
    swap: float = 0.0  # the swap part of `net`


def group_r(legs: list[GroupLeg]) -> float:
    net = 0.0
    risk = 0.0
    for leg in legs:
        net += leg.net
        risk += leg.risk_money
    return net / risk if risk > 0 else 0.0


def group_exit(result_r: float, take_profit_r: float, stop_loss_r: float) -> str:
    if take_profit_r > 0 and result_r >= take_profit_r:
        return "group_tp"
    if stop_loss_r > 0 and result_r <= -stop_loss_r:
        return "group_sl"
    return ""


def group_lock_r(result_r: float, lock_at_r: float, lock_r: float) -> float:
    if not lock_at_r > 0 or result_r < lock_at_r:
        return NA
    return result_r - (lock_at_r - lock_r)


def group_lock_price(side: int, legs: list[GroupLeg], target_r: float, tick_size: float, tick_value: float) -> float:
    risk = 0.0
    volume = 0.0
    volume_open = 0.0
    swap = 0.0
    for leg in legs:
        risk += leg.risk_money
        volume += leg.volume
        volume_open += leg.volume * leg.open_price
        swap += leg.swap
    if not risk > 0 or not volume > 0 or not tick_size > 0 or not tick_value > 0:
        return NA
    per_price = tick_value / tick_size
    # target_r x risk = side x per_price x (price x volume - volume_open) + swap
    return ((target_r * risk - swap) / (side * per_price) + volume_open) / volume


def stop_improves(side: int, current_sl: float, price: float) -> bool:
    if not current_sl > 0:
        return True
    return (price - current_sl) * side > PRICE_EPS

