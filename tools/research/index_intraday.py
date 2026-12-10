"""Intraday momentum on stock-index CFDs: candidate K1 of the eleventh search (PRD section 16 B53)

    python -m tools.research.index_intraday      # out/research/eleventh/k1.md

Two published rules, at their published settings, on the broker's own one-minute bars (`tools/research/store.py`):

  K1A  the last half hour (Gao, Han, Li, Zhou 2018; Baltussen, Da, Lammers, Martens 2021): at 15:30 New York the
       price is compared with the close of the session before; above it buy, below it sell; out at the close.
  K1B  the noise area (Zarattini, Aziz, Barbon 2024): the day's move from its open, at each minute, is compared
       with its average at that minute over the 14 sessions before. Looked at every half hour from 10:00: a price
       beyond that band and beyond the day's VWAP is followed, and left when it is no longer beyond both; out at
       the close.

Nothing is chosen on this data. Entries and exits are at the bid and the ask of the bar's recorded spread, and
every trade carries the stop an EA order would (PRD B53 says which). A CFD has no traded volume, so the VWAP is
weighted by tick volume: an approximation of the published rule, and the band alone is reported beside it.

The verdict is PRD B53's: passes (t of the average trade at least 3 on all the data, above zero after publication
and at the spread 1.5 times wider), not refuted (above zero on all of those, t under 3), or fails.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

from tools.mirror import clock as ck
from tools.presets import ROOT
from tools.reports import gate
from tools.research import store

OUT = ROOT / "out" / "research" / "eleventh"
LOOKBACK = 14  # sessions in the noise area's average (the paper's)
STEP = 30  # minutes between looks (the paper's)
STOP_PCT = 0.005  # K1A's stop, of the entry price (PRD B53)
MIN_SHARE = 300 / 390  # a session with fewer of its minutes is left out (PRD B53)
T_PASS = 3.0
SCALES = (1.0, 1.5, 2.0)
FRIDAY_CUTOFF_MIN = 20 * 60  # the EA's weekend rule: no entry from Friday 20:00 UTC (EA-FR-22)
COLUMNS = ["day", "side", "minute_in", "minute_out", "entry", "exit", "ret", "risk", "exit_kind"]
PAUSE_MIN, PAUSE_MAX = 30 * 60, 6 * 3600  # a daily pause: bars missing for half an hour to six hours
PAUSE_AT, PAUSE_SLACK = 17 * 60, 5  # US index CFDs stop at 17:00 New York (the futures' daily maintenance hour)
TARGET_R = 3.0  # the target every order of the EA's E7 carries (PRD B55): reported, not judged


@dataclass(frozen=True)
class Session:
    """A cash session on a local clock: `extra_s` is added to the named clock (Frankfurt is London + 1 hour)."""

    name: str
    tz: int
    extra_s: int
    open_min: int
    length: int


NEW_YORK = Session("New York 09:30 to 16:00", ck.TZ_NEWYORK, 0, 9 * 60 + 30, 390)
FRANKFURT = Session("Frankfurt 09:00 to 17:30", ck.TZ_LONDON, ck.HOUR_S, 9 * 60, 510)
# symbol: (its session, the day K1B counts as "after publication" from, judged or only reported)
SYMBOLS = {"US500m": (NEW_YORK, True), "USTECm": (NEW_YORK, True), "DE30m": (FRANKFURT, False)}
PUBLISHED = {"K1A": "2018-01-01", "K1B": "2024-05-10"}


@dataclass
class Grid:
    """The sessions of a symbol, one row a day and one column a session minute; NaN where no bar was recorded."""

    days: pd.DatetimeIndex  # the session's calendar day
    open_utc: np.ndarray  # Unix seconds of each session's first minute
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray  # as recorded
    last: np.ndarray  # the newest close so far in the session (the price at that minute)
    spread: np.ndarray  # points, the newest so far
    volume: np.ndarray


def session_grid(bars: pd.DataFrame, s: Session, min_share: float = MIN_SHARE) -> Grid:
    """One-minute bars (UTC open times) -> the sessions that have at least `min_share` of their minutes and their
    first one (a day's open is the open of its first bar). A recorded spread of zero or less is read as missing:
    the last one above zero stands."""
    t = store.seconds(bars.index)
    day = t // ck.DAY_S
    opens: dict[int, int] = {}
    for d in np.unique(day):
        noon = int(d) * ck.DAY_S + 12 * ck.HOUR_S  # the session does not cross a daylight-saving change
        opens[int(d)] = int(d) * ck.DAY_S + s.open_min * 60 - (ck.tz_offset(s.tz, noon) + s.extra_s)
    open_utc = np.array([opens[int(d)] for d in day], dtype=np.int64)
    minute = (t - open_utc) // 60
    inside = (minute >= 0) & (minute < s.length)
    counts = pd.Series(1, index=day[inside]).groupby(level=0).sum()
    kept = counts[counts >= min_share * s.length].index.to_numpy()
    kept = kept[np.isin(kept, day[inside & (minute == 0)])]
    row_of = {int(d): i for i, d in enumerate(kept)}
    shape = (len(kept), s.length)
    cols = {name: np.full(shape, np.nan) for name in ("open", "high", "low", "close", "spread", "volume")}
    use = inside & np.isin(day, kept)
    rows = np.array([row_of[int(d)] for d in day[use]], dtype=np.int64)
    m = minute[use]
    for name, source in (("open", "open"), ("high", "high"), ("low", "low"), ("close", "close"),
                         ("spread", "spread"), ("volume", "tick_volume")):  # fmt: skip
        cols[name][rows, m] = bars[source].to_numpy(float)[use]
    last = pd.DataFrame(cols["close"]).ffill(axis=1).to_numpy()
    recorded = np.where(cols["spread"] > 0, cols["spread"], np.nan)
    spread = pd.Series(recorded.ravel()).ffill().bfill().to_numpy().reshape(shape)
    return Grid(
        days=pd.to_datetime(kept * ck.DAY_S, unit="s"),
        open_utc=np.array([opens[int(d)] for d in kept], dtype=np.int64),
        open=cols["open"], high=cols["high"], low=cols["low"], close=cols["close"], last=last, spread=spread,
        volume=np.nan_to_num(cols["volume"]),
    )  # fmt: skip


def daily_pause(bars: pd.DataFrame, s: Session) -> dict[int, dict]:
    """Where the bars' daily pause begins and ends on the session's own clock, by year (the median, in minutes of
    the day). It is how the times are checked on the data itself: on 2026-12-09 an export wrote every bar an hour
    early, and the pause sat at 16:00 New York."""
    t = store.seconds(bars.index)
    gap = np.diff(t)
    at = np.nonzero((gap >= PAUSE_MIN) & (gap <= PAUSE_MAX))[0]
    rows = []
    for i in at:
        begins, ends = int(t[i]) + 60, int(t[i + 1])  # the minute after the last bar, and the first bar after
        local = [ck.utc_to_local(u, s.tz) + s.extra_s for u in (begins, ends)]
        summer = ck.us_dst(begins) if s.tz == ck.TZ_NEWYORK else ck.uk_dst(begins)
        rows.append(
            (pd.Timestamp(local[0], unit="s").year, (local[0] % ck.DAY_S) // 60, (local[1] % ck.DAY_S) // 60, summer)
        )
    df = pd.DataFrame(rows, columns=["year", "begins", "ends", "summer"])

    def season(d: pd.DataFrame, summer: bool) -> int | None:
        part = d.loc[d["summer"] == summer, "begins"]
        return int(part.median()) if len(part) else None

    return {
        int(year): {
            "begins": int(d["begins"].median()),
            "ends": int(d["ends"].median()),
            "days": int(len(d)),
            "begins_summer": season(d, True),
            "begins_winter": season(d, False),
        }  # fmt: skip
        for year, d in df.groupby("year")
    }


def clock_problem(pause: dict[int, dict]) -> str:
    """Why a New York symbol's times cannot be trusted; empty when its newest year pauses at 17:00 New York, in
    summer time and in winter time (an offset wrong in one season only moves one of the two)."""
    if not pause:
        return "no daily pause is found in the bars, so their times cannot be checked"
    year = max(pause)
    for name, begins in (("", pause[year]["begins"]), (" in summer time", pause[year].get("begins_summer")),
                         (" in winter time", pause[year].get("begins_winter"))):  # fmt: skip
        if begins is not None and abs(begins - PAUSE_AT) > PAUSE_SLACK:
            return (
                f"the daily pause of {year}{name} begins at {begins // 60:02d}:{begins % 60:02d} New York, not at "
                "17:00: the bars' times are not what they say"
            )
    return ""


def friday_refused(g: Grid, d: int, minute: int) -> bool:
    """Would the EA's weekend rule refuse an entry at this session minute (Friday from 20:00 UTC)?"""
    at = int(g.open_utc[d]) + (minute + 1) * 60
    return pd.Timestamp(at, unit="s").day_of_week == 4 and (at % ck.DAY_S) // 60 >= FRIDAY_CUTOFF_MIN


def stopped(g: Grid, d: int, first: int, last: int, side: int, stop: float, cost: np.ndarray) -> int | None:
    """The first session minute in [first, last] at which the stop is touched: the bid's low for a buy, the ask's
    high for a sell."""
    if last < first:
        return None
    if side > 0:
        hit = np.nonzero(g.low[d, first : last + 1] <= stop)[0]
    else:
        hit = np.nonzero(g.high[d, first : last + 1] + cost[first : last + 1] >= stop)[0]
    return first + int(hit[0]) if len(hit) else None


def trade(g: Grid, d: int, side: int, i_in: int, i_out: int, entry: float, exit_: float, stop: float, how: str) -> dict:
    return {
        "day": g.days[d], "side": side, "minute_in": i_in + 1, "minute_out": i_out + 1, "entry": entry, "exit": exit_,
        "ret": side * (exit_ - entry) / entry, "risk": abs(entry - stop) / entry, "exit_kind": how,
    }  # fmt: skip


def last_half_hour(g: Grid, point: float, scale: float = 1.0, weekend_rule: bool = False) -> pd.DataFrame:
    """K1A. The look is at the close of the bar that ends 30 minutes before the session does."""
    length = g.last.shape[1]
    i_in, i_out = length - STEP - 1, length - 1
    out = []
    for d in range(1, len(g.days)):
        price, before = g.last[d, i_in], g.last[d - 1, i_out]
        if not (np.isfinite(price) and np.isfinite(before)) or price == before:
            continue
        if weekend_rule and friday_refused(g, d, i_in):
            continue
        side = 1 if price > before else -1
        cost = g.spread[d] * point * scale
        entry = price + cost[i_in] if side > 0 else price
        stop = entry * (1 - side * STOP_PCT)
        hit = stopped(g, d, i_in + 1, i_out, side, stop, cost)
        if hit is not None:
            out.append(trade(g, d, side, i_in, hit, entry, stop, stop, "stop"))
            continue
        exit_ = g.last[d, i_out] if side > 0 else g.last[d, i_out] + cost[i_out]
        out.append(trade(g, d, side, i_in, i_out, entry, exit_, stop, "close"))
    return pd.DataFrame(out, columns=COLUMNS)


def noise_area(
    g: Grid, point: float, scale: float = 1.0, vwap: bool = True, weekend_rule: bool = False, lookback: int = LOOKBACK
) -> pd.DataFrame:
    """K1B. `vwap` off is the band alone."""
    n, length = g.last.shape
    i_out = length - 1
    looks = list(range(STEP - 1, length - STEP, STEP))  # 10:00, 10:30 ... 15:30 for New York
    day_open = g.open[:, 0]
    move = np.abs(g.last / day_open[:, None] - 1.0)
    typical = np.nan_to_num((g.high + g.low + g.close) / 3.0)
    out = []
    for d in range(lookback, n):
        before = g.last[d - 1, i_out]
        if not (np.isfinite(day_open[d]) and np.isfinite(before)):
            continue
        sigma = np.nanmean(move[d - lookback : d], axis=0)
        upper = max(day_open[d], before) * (1.0 + sigma)
        lower = min(day_open[d], before) * (1.0 - sigma)
        if vwap:
            volume = np.cumsum(g.volume[d])
            mean_price = np.where(volume > 0, np.cumsum(typical[d] * g.volume[d]) / np.maximum(volume, 1e-12), np.nan)
            upper_stop = np.fmax(upper, mean_price)
            lower_stop = np.fmin(lower, mean_price)
        else:
            upper_stop, lower_stop = upper, lower
        cost = g.spread[d] * point * scale
        side = 0
        entry = stop = 0.0
        i_in = prev = looks[0]
        for i in [*looks, i_out]:
            if side != 0:
                hit = stopped(g, d, prev + 1, i, side, stop, cost)
                if hit is not None:
                    out.append(trade(g, d, side, i_in, hit, entry, stop, stop, "stop"))
                    side = 0
            prev = i
            price = g.last[d, i]
            if not np.isfinite(price):
                continue
            if side != 0 and (i == i_out or (price <= upper_stop[i] if side > 0 else price >= lower_stop[i])):
                exit_ = price if side > 0 else price + cost[i]
                out.append(trade(g, d, side, i_in, i, entry, exit_, stop, "close" if i == i_out else "band"))
                side = 0
            if side == 0 and i != i_out and not (weekend_rule and friday_refused(g, d, i)):
                if price > upper_stop[i]:
                    side, entry, stop, i_in = 1, price + cost[i], lower[i], i
                elif price < lower_stop[i]:
                    side, entry, stop, i_in = -1, price, upper[i], i
    return pd.DataFrame(out, columns=COLUMNS)


def target_touches(g: Grid, trades: pd.DataFrame, point: float, r: float = TARGET_R) -> int:
    """How many trades would have touched a target `r` times their stop distance from the entry before they ended
    (PRD B55): the bid's high for a buy, the ask's low for a sell, from the minute after the entry to the exit."""
    row_of = {day: i for i, day in enumerate(g.days)}
    touched = 0
    for t in trades.itertuples():
        d, first, last = row_of[t.day], int(t.minute_in), int(t.minute_out) - 1  # minute_in is the entry's + 1
        if last < first:
            continue
        target = t.entry + t.side * r * t.risk * t.entry
        if t.side > 0:
            touched += bool(np.nanmax(g.high[d, first : last + 1], initial=-np.inf) >= target)
        else:
            ask_low = g.low[d, first : last + 1] + g.spread[d, first : last + 1] * point
            touched += bool(np.nanmin(ask_low, initial=np.inf) <= target)
    return touched


def early_closes(bars: pd.DataFrame, s: Session, min_share: float = MIN_SHARE) -> dict[int, int]:
    """Sessions that have their first bar and fewer than `min_share` of their minutes, by year. B53 left them out;
    the EA's E7 cannot know at 10:00 that a session will close early, and trades them (PRD B55)."""
    t = store.seconds(bars.index)
    day = t // ck.DAY_S
    out: dict[int, int] = {}
    for d in np.unique(day):
        noon = int(d) * ck.DAY_S + 12 * ck.HOUR_S
        open_utc = int(d) * ck.DAY_S + s.open_min * 60 - (ck.tz_offset(s.tz, noon) + s.extra_s)
        minute = (t[day == d] - open_utc) // 60
        inside = minute[(minute >= 0) & (minute < s.length)]
        if (inside == 0).any() and len(inside) < min_share * s.length:
            year = pd.Timestamp(int(d) * ck.DAY_S, unit="s").year
            out[year] = out.get(year, 0) + 1
    return out


def stats(trades: pd.DataFrame, sessions: pd.DatetimeIndex | None = None) -> dict:
    """The trades as the verdict reads them: each a share of the price it was opened at. `sessions`: every session
    of the period, so that one without a trade counts as a day that made nothing (the Sharpe ratio, the days' t)."""
    if trades.empty:
        return {"trades": 0, "days": 0, "per_year": 0.0, "won": 0.0, "avg_bp": 0.0, "t": 0.0, "pf": 0.0,
                "total_pct": 0.0, "day_t": 0.0, "sharpe": 0.0, "fall_pct": 0.0, "avg_risk_pct": 0.0}  # fmt: skip
    r = trades["ret"].astype(float)
    by_day = r.groupby(trades["day"]).sum()
    traded = int(len(by_day))
    if sessions is not None:
        by_day = by_day.reindex(sessions, fill_value=0.0)
    years = max((trades["day"].max() - trades["day"].min()).days / 365.25, 1 / 365.25)
    equity = (1.0 + by_day).cumprod()
    return {
        "trades": int(len(r)),
        "days": traded,
        "per_year": float(len(r) / years),
        "won": float((r > 0).mean() * 100.0),
        "avg_bp": float(r.mean() * 1e4),
        "t": gate.t_statistic(r),
        "pf": gate.profit_factor(r),
        "total_pct": float(r.sum() * 100.0),
        "day_t": gate.t_statistic(by_day),
        "sharpe": float(by_day.mean() / by_day.std() * math.sqrt(252)) if len(by_day) > 1 and by_day.std() > 0 else 0.0,
        "fall_pct": float((1.0 - equity / equity.cummax().clip(lower=1.0)).max() * 100.0),  # from the start
        "avg_risk_pct": float(trades["risk"].mean() * 100.0),
    }


def after(trades: pd.DataFrame, day: str) -> pd.DataFrame:
    return trades[trades["day"] >= pd.Timestamp(day)] if len(trades) else trades


def verdict(everything: dict, published: dict, wider: dict, wider_published: dict) -> str:
    """PRD B53, for a rule with trades. `wider`: the same at the spread 1.5 times wider."""
    above = all(s["trades"] > 0 and s["avg_bp"] > 0 for s in (everything, published, wider, wider_published))
    if not above:
        return "fails"
    return "passes" if everything["t"] >= T_PASS else "not refuted"


def smallest_account(spec: dict, price: float, risk_pct: float) -> float:
    """The balance at which the broker's smallest lot risks 1% on a usual trade of the rule."""
    notional = float(spec.get("volume_min", 0.0)) * float(spec.get("contract_size", 1.0)) * price
    return notional * risk_pct / 100.0 * 100.0


def _k1a(g: Grid, point: float, scale: float, weekend: bool = False) -> pd.DataFrame:
    return last_half_hour(g, point, scale, weekend)


def _k1b(g: Grid, point: float, scale: float, weekend: bool = False) -> pd.DataFrame:
    return noise_area(g, point, scale, True, weekend)


def _k1b_band(g: Grid, point: float, scale: float, weekend: bool = False) -> pd.DataFrame:
    return noise_area(g, point, scale, False, weekend)


RULES = {
    "K1A": ("the last half hour", _k1a),
    "K1B": ("the noise area, band and VWAP", _k1b),
    "K1B band": ("the noise area, band alone (reported)", _k1b_band),
}


def study(symbol: str) -> dict:
    bars, spec = store.load(symbol)
    session, judged = SYMBOLS[symbol]
    pause = daily_pause(bars, session)
    if session is NEW_YORK and clock_problem(pause):
        raise ValueError(f"{symbol}: {clock_problem(pause)}")
    g = session_grid(bars, session)
    point = float(spec["point"])
    price = float(g.last[-1, -1])
    res: dict = {
        "symbol": symbol, "session": session.name, "judged": judged, "sessions": len(g.days),
        "first": f"{g.days[0]:%Y-%m-%d}", "last": f"{g.days[-1]:%Y-%m-%d}", "bars": len(bars),
        "spread_points": float(np.nanmedian(g.spread)),
        "spread_bp": float(np.nanmedian(g.spread) * point / price * 1e4),
        "spread_close_points": float(np.nanmedian(g.spread[:, -1])), "volume_min": spec.get("volume_min"),
        "contract_size": spec.get("contract_size"), "swap_long": spec.get("swap_long"), "pause": pause,
        "currency": spec.get("currency_profit", "USD"), "rules": {},
        "early_closes": early_closes(bars, session),
    }  # fmt: skip
    for name, (text, run) in RULES.items():
        published = PUBLISHED[name.split()[0]]
        by_scale = {scale: run(g, point, scale) for scale in SCALES}
        base, wide = by_scale[1.0], by_scale[1.5]
        every, since = g.days, g.days[g.days >= pd.Timestamp(published)]
        rows = {
            "all": stats(base, every), "published": stats(after(base, published), since),
            "wider": stats(wide, every), "wider_published": stats(after(wide, published), since),
            "double": stats(by_scale[2.0], every), "weekend_rule": stats(run(g, point, 1.0, True), every),
            "free": stats(run(g, point, 0.0), every),
        }  # fmt: skip
        rows["verdict"] = verdict(rows["all"], rows["published"], rows["wider"], rows["wider_published"])
        rows["text"], rows["published_from"] = text, published
        rows["smallest_account"] = smallest_account(spec, price, rows["all"]["avg_risk_pct"])
        rows["target_touches"] = target_touches(g, base, point)
        rows["by_year"] = {
            str(y): stats(t, g.days[g.days.year == y]) for y, t in base.groupby(base["day"].dt.year)
        } if len(base) else {}  # fmt: skip
        res["rules"][name] = rows
    return res


def clock_text(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def line(label: str, s: dict) -> str:
    if not s["trades"]:
        return f"| {label} | 0 | | | | | | | | |"
    return (
        f"| {label} | {s['trades']} | {s['per_year']:.0f} | {s['won']:.0f}% | {s['avg_bp']:+.2f} | {s['t']:.2f} | "
        f"{s['day_t']:.2f} | {s['pf']:.2f} | {s['total_pct']:+.1f}% | {s['sharpe']:.2f} | {s['fall_pct']:.1f}% |"
    )


def markdown(results: list[dict]) -> str:
    out = ["# Eleventh search, K1: intraday momentum on index CFDs", "", __doc__.split("\n\n", 2)[2].rstrip(), ""]
    for res in results:
        out += [
            f"## {res['symbol']}: {res['sessions']} sessions, {res['first']} to {res['last']} ({res['session']})",
            "",
            f"{res['bars']:,} one-minute bars. Median recorded spread {res['spread_points']:.0f} points "
            f"({res['spread_bp']:.2f} hundredths of a percent of the price); at the session's last minute "
            f"{res['spread_close_points']:.0f} points. Smallest lot {res['volume_min']}, contract size "
            f"{res['contract_size']}, long swap {res['swap_long']}. "
            + ("" if res["judged"] else "**A test of whether the rule carries over: reported, not judged.**"),
            "",
            "The clock, read off the bars: the daily pause begins and ends, on the session's own clock, at "
            + "; ".join(f"{clock_text(p['begins'])} to {clock_text(p['ends'])} in {y}" for y, p in res["pause"].items())
            + ".",
            "",
            "Sessions left out because they closed early (their first bar is there, fewer than 300 of their minutes): "
            + (", ".join(f"{n} in {y}" for y, n in sorted(res["early_closes"].items())) or "none")
            + ". The EA cannot know at 10:00 that a session will close early (PRD B55).",
            "",
        ]
        for name, rows in res["rules"].items():
            head = f"### {name}, {rows['text']}"
            if res["judged"] and "reported" not in rows["text"]:
                head += f": **{rows['verdict']}**"
            out += [
                head,
                "",
                "| | Trades | A year | Won | Average trade, 0.01% of price | t | t of the days | Profit factor | "
                "Sum of trades | Sharpe (daily) | Deepest fall |",
                "|---|---|---|---|---|---|---|---|---|---|---|",
                line("All the data", rows["all"]),
                line(f"After publication ({rows['published_from']} on)", rows["published"]),
                line("Spread 1.5 times wider", rows["wider"]),
                line("... after publication", rows["wider_published"]),
                line("Spread 2 times wider", rows["double"]),
                line("With the EA's Friday 20:00 UTC rule", rows["weekend_rule"]),
                line("With no spread at all (what the rule finds before costs)", rows["free"]),
            ]
            out += [line(f"{year}", s) for year, s in rows["by_year"].items()]
            out += [
                "",
                f"A usual trade's stop is {rows['all']['avg_risk_pct']:.2f}% of the price away; with the smallest lot "
                f"that is 1% of an account of about {rows['smallest_account']:,.0f} {res['currency']}. "
                f"A target {TARGET_R:g} times the stop distance from the entry (the EA's, PRD B55) would have been "
                f"touched by {rows['target_touches']} of its {rows['all']['trades']} trades.",
                "",
            ]
    out += [
        "`Average trade` is after the spread, in hundredths of a percent of the entry price. `t` is of the average "
        "trade and is what the verdict reads; `t of the days` is of the days' sums, which does not count two trades "
        "of one day as two tries. `Sharpe` and `Deepest fall` are of the days' sums at the full price of one unit, "
        "no leverage; in both a session without a trade is a day that made nothing.",
        "",
    ]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--symbol", action="append", default=[], choices=list(SYMBOLS))
    args = parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    results = [study(s) for s in (args.symbol or SYMBOLS) if store.have(s)]
    (OUT / "k1.json").write_text(json.dumps(results, indent=1, default=str))
    (OUT / "k1.md").write_text(markdown(results))
    print(OUT / "k1.md")
    for res in results:
        for name, rows in res["rules"].items():
            a = rows["all"]
            head = f"{res['symbol']:8s} {name:9s} {a['trades']:5d} trades"
            print(f"{head} {a['avg_bp']:+6.2f} t {a['t']:5.2f} {rows['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
