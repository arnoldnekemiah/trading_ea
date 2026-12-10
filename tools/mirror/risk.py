"""Line-by-line Python mirror of mql5/Include/Neke/Risk.mqh (sizing, guards, loss-limit accounting).
See tools/mirror/clock.py for why this mirror exists."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from tools.mirror import clock as ck
from tools.mirror.engines import BUY, nk_num

ALLOW, BLOCK, FORCE_OFF = "allow", "block", "force_off"


def normalize(value: float, digits: int) -> float:
    """NormalizeDouble."""
    scale = 10.0**digits
    v = math.floor(abs(value) * scale + 0.5) / scale
    return v if value >= 0 else -v


@dataclass
class Spec:
    name: str = "XAUUSDm"
    base: str = "XAUUSD"
    digits: int = 3
    point: float = 0.001
    tick_size: float = 0.001
    tick_value: float = 0.1
    vol_min: float = 0.01
    vol_max: float = 200.0
    vol_step: float = 0.01
    max_spread_points: float = 0.0
    crypto: bool = False
    index: bool = False  # a US index CFD (PRD 16 B55): the weekend rule does not apply


@dataclass
class RiskConfig:
    risk_per_trade_pct: float = 0.5
    max_daily_loss_pct: float = 2.0
    max_drawdown_pct: float = 10.0
    max_weekly_loss_pct: float = 0.0
    max_open_total: int = 4
    max_open_per_symbol: int = 1
    max_trades_per_symbol_per_day: int = 1
    max_entry_drift_r: float = 0.3
    min_lot_max_risk_pct: float = 0.0
    max_open_risk_pct: float = 0.0
    max_same_currency_direction: int = 0
    weekend_rule: bool = True
    friday_cutoff_min: int = 20 * 60
    sunday_open_min: int = 22 * 60
    crypto_block_over_rollover: bool = True
    rollover_utc_min: int = 21 * 60
    news_enabled: bool = True
    news_minutes_before: int = 30
    news_minutes_after: int = 30
    dd_steps: list[tuple[float, float]] = field(default_factory=list)
    high_vol_atr_ratio: float = 0.0
    high_vol_multiplier: float = 1.0
    # several positions on one symbol (PRD 16 B39, B40; no reference: the old bot held one a symbol)
    no_add_to_losing_group: bool = False
    group_exits: bool = False
    group_take_profit_r: float = 0.0
    group_stop_loss_r: float = 0.0
    group_lock_at_r: float = 0.0
    group_lock_r: float = 0.0
    # PRD 16 B46 (no reference): a trade whose stop-out would pass a loss limit is not opened
    entry_within_loss_limits: bool = False
    # PRD 16 B51 (no reference: the old bot has one risk % for every symbol): (our name, its own risk %)
    risk_by_symbol: list[tuple[str, float]] = field(default_factory=list)
    # the smallest risk % of the symbols that are traded (B50); 0 = not told which are: risk_per_trade_pct
    least_risk_pct: float = 0.0


@dataclass
class Size:
    volume: float = 0.0
    risk_amount: float = 0.0
    loss_per_lot: float = 0.0
    # B54: what the size loses at the stop; under the smallest lot, what that lot would lose (also when it is
    # refused); 0 when unknown
    carried: float = 0.0
    reason: str = ""


def volume_digits(step: float) -> int:
    digits = 0
    s = step
    while digits < 8 and abs(s - round(s)) > 1e-9:
        s *= 10.0
        digits += 1
    return digits


def floor_to_step(raw: float, step: float) -> float:
    if not step > 0:
        return 0.0
    q = normalize(raw, 9) / step
    k = math.floor(q + 1e-10)
    return normalize(k * step, volume_digits(step))


def size_position(
    equity: float,
    risk_pct: float,
    entry: float,
    sl: float,
    spec: Spec,
    loss_per_lot: float,
    min_lot_max_risk_pct: float,
) -> Size:
    out = Size()
    dist = abs(entry - sl)
    if not dist > 0:
        out.reason = "zero SL distance"
        return out
    ticks = normalize(dist / spec.tick_size, 6)
    lpl = loss_per_lot if loss_per_lot > 0 else ticks * spec.tick_value
    out.loss_per_lot = lpl
    risk_amount = equity * risk_pct / 100.0
    if not lpl > 0:
        out.risk_amount = risk_amount
        out.reason = "the loss of one lot is unknown for " + spec.name
        return out
    raw = risk_amount / lpl
    vol = floor_to_step(raw, spec.vol_step)
    if vol > spec.vol_max:
        vol = spec.vol_max
    if vol < spec.vol_min - 1e-12:
        min_risk = spec.vol_min * lpl
        out.carried = min_risk
        if min_lot_max_risk_pct > 0 and equity > 0 and min_risk <= equity * min_lot_max_risk_pct / 100.0:
            out.volume = spec.vol_min
            out.risk_amount = min_risk
            out.reason = (
                f"minimum lot: {min_risk / equity * 100.0:.1f}% of equity at risk (cap {nk_num(min_lot_max_risk_pct)}%)"
            )
            return out
        why = f"size {raw:.4f} lots is below the minimum {nk_num(spec.vol_min)}"
        if min_lot_max_risk_pct > 0 and equity > 0:
            cap = nk_num(min_lot_max_risk_pct)
            why += f" and the minimum lot would risk {min_risk / equity * 100.0:.1f}% (cap {cap}%)"
        out.risk_amount = risk_amount
        out.reason = why
        return out
    out.volume = vol
    out.risk_amount = risk_amount
    out.carried = vol * lpl
    return out


def effective_risk_pct(base: float, drawdown_pct: float, atr_ratio: float, c: RiskConfig) -> float:
    mult = 1.0
    for at, m in c.dd_steps:
        if drawdown_pct >= at and m < mult:
            mult = m
    if c.high_vol_atr_ratio > 0 and atr_ratio > 0 and atr_ratio >= c.high_vol_atr_ratio:
        mult *= c.high_vol_multiplier
    return base * mult


MAX_RISK_SYMBOLS = 8  # NK_MAX_RISK_SYMBOLS


def plain_number(text: str) -> bool:
    """NkPlainNumber: digits with at most one dot and at least one digit ("2", "0.25"); not "0,5", "2%", "1e2"."""
    digits = dots = 0
    for ch in text:
        if "0" <= ch <= "9":
            digits += 1
        elif ch == ".":
            dots += 1
        else:
            return False
    return digits > 0 and dots <= 1


def parse_risk_by_symbol(text: str, c: RiskConfig) -> str:
    """NkParseRiskBySymbol (PRD 16 B51): "EURUSD=2, XAUUSD=0.25" -> c.risk_by_symbol. "" when it reads, else what
    is wrong with it. Strict: a number that cannot be read must not leave a symbol at another risk without a word."""
    c.risk_by_symbol = []
    c.least_risk_pct = 0.0  # a new list: which symbols are traded is told again (risk_traded_symbols)
    for item in text.split(","):
        item = item.strip()
        if not item:
            continue
        kv = item.split("=")
        name = value = ""
        if len(kv) == 2:
            name, value = kv[0].strip().upper(), kv[1].strip()
        problem = ""
        pct = 0.0
        if not name or not plain_number(value):
            problem = f'"{item}" is not NAME=number, for example EURUSD=2'
        else:
            pct = float(value)
            if not pct > 0 or pct > 100:
                problem = f"{name}={value}: the number must be above 0 and at most 100"
        if not problem and any(k == name for k, _ in c.risk_by_symbol):
            problem = f"{name} is named twice"
        if not problem and len(c.risk_by_symbol) >= MAX_RISK_SYMBOLS:
            problem = f"more than {MAX_RISK_SYMBOLS} symbols"
        if problem:
            c.risk_by_symbol = []
            return problem
        c.risk_by_symbol.append((name, pct))
    return ""


def risk_by_symbol_problem(c: RiskConfig) -> str:
    """NkRiskBySymbolProblem (B51): a listed risk that one loss would carry past a loss limit, or that the open-risk
    cap could never let through. A number exactly at a limit fits, as a trade landing exactly on it does (B46)."""
    for name, pct in c.risk_by_symbol:
        head = f"{name}={nk_num(pct)}"
        if pct > c.max_daily_loss_pct + 1e-9:
            return (
                f"{head} is above MaxDailyLossPct ({nk_num(c.max_daily_loss_pct)}): one loss would pass the day's limit"
            )
        if pct > c.max_drawdown_pct + 1e-9:
            return (
                f"{head} is above MaxDrawdownPct ({nk_num(c.max_drawdown_pct)}): one loss would pass the drawdown limit"
            )
        if c.max_weekly_loss_pct > 0 and pct > c.max_weekly_loss_pct + 1e-9:
            return (
                f"{head} is above MaxWeeklyLossPct ({nk_num(c.max_weekly_loss_pct)}): "
                "one loss would pass the week's limit"
            )
        if c.max_open_risk_pct > 0 and pct > c.max_open_risk_pct + 1e-9:
            return f"{head} is above MaxOpenRiskPct ({nk_num(c.max_open_risk_pct)}): no such trade could be opened"
    return ""


def risk_symbol_unknown(c: RiskConfig, bases: list[str]) -> str:
    """NkRiskSymbolUnknown (B51): the first listed symbol the switched-on engines do not trade; "" when all are."""
    for name, _ in c.risk_by_symbol:
        if name not in bases:
            return name
    return ""


def base_risk_pct(c: RiskConfig, base: str) -> float:
    """NkBaseRiskPct (B51): the risk % a trade on `base` starts from: the symbol's own, or risk_per_trade_pct."""
    for name, pct in c.risk_by_symbol:
        if name == base:
            return pct
    return c.risk_per_trade_pct


def smallest_risk_pct(c: RiskConfig) -> float:
    """NkSmallestRiskPct (B51): B50's "one trade's own risk": the smallest risk % of the symbols that are traded.
    Not told which are (the reference's cases): risk_per_trade_pct, as before B51."""
    return c.least_risk_pct if c.least_risk_pct > 0 else c.risk_per_trade_pct


def risk_traded_symbols(c: RiskConfig, bases: list[str]) -> None:
    """NkRiskTradedSymbols (B51): tell the settings which symbols the switched-on engines trade."""
    c.least_risk_pct = 0.0
    for base in bases:
        pct = base_risk_pct(c, base)
        if not c.least_risk_pct > 0 or pct < c.least_risk_pct:
            c.least_risk_pct = pct


def return_of(net: float, base: float, equity: float) -> float:
    b = base if base > 0 else equity
    return net / b if b > 0 else 0.0


def bot_result(
    closed: list[tuple[int, float, float]], open_: list[tuple[float, float]], equity: float, day: int, peak_since: int
) -> tuple[float, float, float, float]:
    """closed: (close time, net, equity at entry; 0 = unknown), oldest first; open_: (floating net, equity at
    entry). Returns (pnl_today, drawdown, day_pct, drawdown_pct)."""
    floating = 0.0
    floating_r = 0.0
    for net, base in open_:
        floating += net
        floating_r += return_of(net, base, equity)
    pnl_today = cum = peak = 0.0
    day_idx = idx = peak_idx = 1.0
    for t, net, base in closed:
        r = return_of(net, base, equity)
        if t >= day:
            pnl_today += net
            day_idx *= 1.0 + r
        if peak_since > 0 and t < peak_since:
            continue
        cum += net
        peak = max(peak, cum)
        idx = max(0.0, idx * (1.0 + r))
        peak_idx = max(peak_idx, idx)
    now_idx = max(0.0, idx * (1.0 + floating_r))
    return (
        normalize(pnl_today + floating, 2),
        normalize(max(0.0, peak - (cum + floating)), 2),
        normalize((day_idx * (1.0 + floating_r) - 1.0) * 100.0, 4),
        normalize(max(0.0, (peak_idx - now_idx) / peak_idx * 100.0), 4),
    )


def floating_pct(open_: list[tuple[float, float]], equity: float) -> float:
    """NkFloatingPct: the open trades' floating result, each as a % of the equity it was sized on, summed."""
    floating_r = 0.0
    for net, base in open_:
        floating_r += return_of(net, base, equity)
    return normalize(floating_r * 100.0, 4)


@dataclass
class AccountState:
    equity: float = 10_000.0
    day_pct: float = 0.0
    drawdown_pct: float = 0.0
    week_pct: float = 0.0
    open_total: int = 0
    open_real: int = 0  # open real EA trades, in every mode: the loss limits read those (B50)
    open_on_symbol: int = 0
    trades_today: int = 0
    open_risk_pct: float = 0.0
    floating_pct: float = 0.0  # the open real trades' floating result, %; 0 for the paper trades of Watch
    open_bases: list[str] = field(default_factory=list)
    open_sides: list[int] = field(default_factory=list)
    group_open: int = 0  # open EA trades on the signal's symbol AND side (B40)
    group_net: float = 0.0  # their floating result together, money


def drawdown_used_up(s: AccountState, c: RiskConfig) -> str:
    """NkDrawdownUsedUp (PRD 16 B50): with no real EA trade open and less than one trade's own risk left of the
    drawdown limit, the limit is used up. "" when it is not, or B46 is off."""
    if not c.entry_within_loss_limits or not c.max_drawdown_pct > 0 or s.open_real > 0:
        return ""
    one = effective_risk_pct(smallest_risk_pct(c), s.drawdown_pct, 0.0, c)  # B51: of a traded symbol
    if not one > 0 or c.max_drawdown_pct - s.drawdown_pct >= one - 1e-9:
        return ""
    return f"drawdown {s.drawdown_pct:.2f}% of {nk_num(c.max_drawdown_pct)}%: no trade fits"


def account_breach(s: AccountState, c: RiskConfig) -> str:
    daily_loss = max(0.0, -s.day_pct)
    weekly_loss = max(0.0, -s.week_pct)
    if c.max_daily_loss_pct > 0 and daily_loss >= c.max_daily_loss_pct:
        return f"daily loss {daily_loss:.2f}% >= limit {nk_num(c.max_daily_loss_pct)}%"
    if c.max_drawdown_pct > 0 and s.drawdown_pct >= c.max_drawdown_pct:
        return f"drawdown {s.drawdown_pct:.2f}% >= limit {nk_num(c.max_drawdown_pct)}%"
    used_up = drawdown_used_up(s, c)
    if used_up:
        return used_up
    if c.max_weekly_loss_pct > 0 and weekly_loss >= c.max_weekly_loss_pct:
        return f"weekly loss {weekly_loss:.2f}% >= limit {nk_num(c.max_weekly_loss_pct)}%"
    return ""


def loss_limit_block(s: AccountState, c: RiskConfig, risk_pct: float) -> str:
    """NkLossLimitBlock (PRD 16 B46): would this trade's stop-out, with every open trade at its stop too, pass a
    loss limit? "" when it fits, or the check is off."""
    if not c.entry_within_loss_limits:
        return ""
    at_stops = s.floating_pct + s.open_risk_pct
    room = c.max_daily_loss_pct - (at_stops - s.day_pct)
    if c.max_daily_loss_pct > 0 and risk_pct > room + 1e-9:
        return (
            f"this trade's {risk_pct:.2f}% risk does not fit today's loss limit: "
            f"{max(0.0, room):.2f}% left of {nk_num(c.max_daily_loss_pct)}%"
        )
    room = c.max_drawdown_pct - (at_stops + s.drawdown_pct)
    if c.max_drawdown_pct > 0 and risk_pct > room + 1e-9:
        return (
            f"this trade's {risk_pct:.2f}% risk does not fit the drawdown limit: "
            f"{max(0.0, room):.2f}% left of {nk_num(c.max_drawdown_pct)}%"
        )
    room = c.max_weekly_loss_pct - (at_stops - s.week_pct)
    if c.max_weekly_loss_pct > 0 and risk_pct > room + 1e-9:
        return (
            f"this trade's {risk_pct:.2f}% risk does not fit this week's loss limit: "
            f"{max(0.0, room):.2f}% left of {nk_num(c.max_weekly_loss_pct)}%"
        )
    return ""


def currencies(base: str) -> tuple[str, str]:
    if len(base) >= 6:
        return base[0:3], base[3:6]
    return base, ""


def currency_leg(base: str, side: int, currency: str) -> int:
    first, second = currencies(base)
    if currency == first:
        return side
    if len(second) > 0 and currency == second:
        return -side
    return 0


def exposure_block(base: str, side: int, s: AccountState, cap: int) -> str:
    if cap <= 0:
        return ""
    for leg in currencies(base):
        if len(leg) == 0:
            continue
        direction = currency_leg(base, side, leg)
        held = [b for b, sd in zip(s.open_bases, s.open_sides, strict=True) if currency_leg(b, sd, leg) == direction]
        if len(held) >= cap:
            return (
                f"{'long' if direction > 0 else 'short'} {leg} already held by {', '.join(held)} "
                f"(max {cap} per currency direction)"
            )
    return ""


def entry_drift(side: int, signal_entry: float, sl: float, bid: float, ask: float, c: RiskConfig) -> str:
    price = ask if side == BUY else bid
    moved = abs(price - signal_entry)
    risk = abs(signal_entry - sl)
    drift_r = moved / risk if risk > 0 else 0.0
    if drift_r > c.max_entry_drift_r:
        return "price moved since the signal"
    return ""


def crosses_rollover(now_utc: int, until_utc: int, rollover_utc_min: int) -> bool:
    nxt = now_utc - (now_utc % 86400) + rollover_utc_min * 60
    if nxt <= now_utc:
        nxt += 86400
    return nxt <= until_utc


def news_blackout(
    events: list[tuple[int, str]], base: str, now_utc: int, minutes_before: int, minutes_after: int
) -> str:
    """CNkNews::Blackout: events are (UTC seconds, currency), ascending."""
    first, second = currencies(base)
    lo = now_utc - minutes_after * 60
    hi = now_utc + minutes_before * 60
    for when, currency in events:
        if when > hi:
            break
        if when >= lo and currency in (first, second):
            return f"{currency} at {when}"
    return ""


@dataclass
class RiskDecision:
    """NkRiskDecision. `set_pct` and `size_pct` (B54) are for the panel only: the risk % set for the trade and the
    risk % its size carries (Size.carried over the equity); both 0 when the check stopped before the size."""

    verdict: str
    reason: str
    volume: float
    risk_pct: float
    set_pct: float = 0.0
    size_pct: float = 0.0


def check_entry_full(
    base: str,
    side: int,
    entry: float,
    sl: float,
    expires: int,
    atr_ratio: float,
    spec: Spec,
    bid: float,
    ask: float,
    c: RiskConfig,
    s: AccountState,
    now_utc: int,
    events: list[tuple[int, str]] | None,
    loss_per_lot: float,
) -> RiskDecision:
    """NkCheckEntry, in the PRD's order (EA-FR-19), with the two numbers of B54."""
    breach = account_breach(s, c)
    if breach:
        return RiskDecision(FORCE_OFF, breach, 0.0, 0.0)
    if s.open_total >= c.max_open_total:
        return RiskDecision(BLOCK, f"open trades {s.open_total} >= max {c.max_open_total}", 0.0, 0.0)
    if s.open_on_symbol >= c.max_open_per_symbol:
        return RiskDecision(BLOCK, f"open trades on {base} >= max {c.max_open_per_symbol}", 0.0, 0.0)
    # B40: the non-goal "no averaging down". A position is added only to a group that is not in loss
    if c.no_add_to_losing_group and s.group_open > 0 and s.group_net < 0:
        name = "buy" if side > 0 else "sell"
        return RiskDecision(
            BLOCK,
            f"the {s.group_open} open {name} {base} trade(s) are in loss together ({s.group_net:.2f}): "
            "no adding to a losing group",
            0.0,
            0.0,
        )
    if s.trades_today >= c.max_trades_per_symbol_per_day:
        return RiskDecision(BLOCK, f"already traded {base} today", 0.0, 0.0)
    if expires > 0 and now_utc >= expires:
        return RiskDecision(BLOCK, "window already closed", 0.0, 0.0)
    spread = normalize((ask - bid) / spec.point, 1) if spec.point > 0 else 0.0
    if not spec.max_spread_points > 0:
        return RiskDecision(BLOCK, f"max spread for {base} not set", 0.0, 0.0)
    if spread > spec.max_spread_points:
        return RiskDecision(
            BLOCK, f"spread {nk_num(spread, 1)} pts > max {nk_num(spec.max_spread_points, 1)}", 0.0, 0.0
        )
    if (
        c.weekend_rule
        and not spec.crypto
        and not spec.index
        and ck.weekend_blocked(now_utc, c.friday_cutoff_min, c.sunday_open_min)
    ):
        return RiskDecision(BLOCK, "forex weekend rule", 0.0, 0.0)
    if (
        spec.crypto
        and c.crypto_block_over_rollover
        and expires > 0
        and c.rollover_utc_min >= 0
        and crosses_rollover(now_utc, expires, c.rollover_utc_min)
    ):
        return RiskDecision(BLOCK, "crypto trade would be held over rollover (swap)", 0.0, 0.0)
    if c.news_enabled and events is not None:
        event = news_blackout(events, base, now_utc, c.news_minutes_before, c.news_minutes_after)
        if event:
            return RiskDecision(BLOCK, "news blackout: " + event, 0.0, 0.0)
    exposure = exposure_block(base, side, s, c.max_same_currency_direction)
    if exposure:
        return RiskDecision(BLOCK, exposure, 0.0, 0.0)
    risk_pct = effective_risk_pct(base_risk_pct(c, base), s.drawdown_pct, atr_ratio, c)
    size = size_position(s.equity, risk_pct, entry, sl, spec, loss_per_lot, c.min_lot_max_risk_pct)
    size_pct = size.carried / s.equity * 100.0 if s.equity > 0 else 0.0
    if not size.volume > 0:
        return RiskDecision(BLOCK, size.reason or "zero size", 0.0, risk_pct, risk_pct, size_pct)
    if c.max_open_risk_pct > 0 and s.equity > 0:
        total = s.open_risk_pct + size.risk_amount / s.equity * 100.0
        if total > c.max_open_risk_pct:
            return RiskDecision(BLOCK, f"open risk would be {total:.2f}% of equity > max", 0.0, 0.0, risk_pct, size_pct)
    ahead = loss_limit_block(s, c, size.risk_amount / s.equity * 100.0 if s.equity > 0 else risk_pct)
    if ahead:
        return RiskDecision(BLOCK, ahead, 0.0, 0.0, risk_pct, size_pct)
    if size.reason:
        return RiskDecision(
            ALLOW,
            size.reason,
            size.volume,
            (size.risk_amount / s.equity * 100.0 if s.equity > 0 else risk_pct),
            risk_pct,
            size_pct,
        )
    return RiskDecision(ALLOW, "", size.volume, risk_pct, risk_pct, size_pct)


def check_entry(*args, **kwargs) -> tuple[str, str, float, float]:
    """check_entry_full as the reference's cases read it: (verdict, reason, volume, risk_pct)."""
    d = check_entry_full(*args, **kwargs)
    return d.verdict, d.reason, d.volume, d.risk_pct
