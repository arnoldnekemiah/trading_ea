"""Daily rules on indices, Bitcoin and gold: candidates K2, K3 and K4 of the eleventh search (PRD section 16 B53)

    python -m tools.research.public           # the public daily closes, once
    python -m tools.research.daily_rules      # out/research/eleventh/daily.md

Three published rules, at their published settings, on daily closes:

  K2  the dip in an uptrend (Connors and Alvarez 2008): the 2-day RSI is under 10 and the close is above its
      200-day average: buy at the close; out at the first close above the 5-day average.
  K3  long only above the 200-day average (Faber 2007): long at a close above it, flat at a close below.
  K4  the Bitcoin breakout ensemble (Zarattini, Pagani, Barbon 2025): nine breakout models of 5 to 360 days, each
      with a stop that trails at the middle of its range, sized to a volatility of 25% a year.

K2 is a rule with trades and is judged as PRD B53 judges one: passes, not refuted or fails. K3 and K4 are an asset
held with a brake: each "holds" when, after costs and with financing charged, it made money after its publication
and fell less than the asset did, on all the data and after publication.

The long test is on public closes (`tools/research/public.py`); the broker's own index bars are reported for the
years they cover. Nothing is chosen on this data.
"""

from __future__ import annotations

import argparse
import json
import math
import sys

import numpy as np
import pandas as pd

from tools.mirror import clock as ck
from tools.presets import ROOT
from tools.reports import gate
from tools.research import index_intraday as k1
from tools.research import public, store

OUT = ROOT / "out" / "research" / "eleventh"
PUBLISHED = {"K2": "2009-01-01", "K3": "2008-01-01", "K4": "2025-04-01"}
RSI_DAYS, RSI_BELOW, TREND_DAYS, EXIT_DAYS = 2, 10.0, 200, 5  # K2 (and K3's 200), as published
STOP_MULT, STOP_DAYS = 3.0, 20  # the stop an EA order would carry (PRD B53); reported, not judged
COST_ROUND_TRIP = 0.0002  # public closes: 0.02% a round trip
INDEX_FINANCING = 0.075  # a year, when the broker charges for holding a long index position
LOOKBACKS = (5, 10, 20, 30, 60, 90, 150, 250, 360)  # K4, as published
TARGET_VOL, VOL_DAYS, MAX_SIZE = 0.25, 90, 2.0
BTC_COST = 0.0010  # of each change of position, as the paper has it
BTC_FINANCING = 0.08
WIDER = 1.5
T_PASS = k1.T_PASS
# what is judged, and on which closes (PRD B53): the index itself for each index the broker offers
INDEX_SERIES = {"NASDAQ100": ("Nasdaq 100 (USTEC)", True), "SP500": ("S&P 500 (US500)", True),
                "NASDAQCOM": ("Nasdaq Composite", False)}  # fmt: skip
BROKER_INDICES = ("USTECm", "US500m")
BROKER_OF = {"NASDAQ100": "USTECm", "SP500": "US500m", "NASDAQCOM": "USTECm"}  # whose swap and smallest lot apply
DIP_COLUMNS = ["day", "out", "ret", "days", "worst", "risk", "exit_kind", "price_in"]


def rsi(close: pd.Series, days: int = RSI_DAYS) -> pd.Series:
    """Wilder's RSI: his smoothing is an exponential average with weight 1/days."""
    change = close.diff()
    up = change.clip(lower=0.0).ewm(alpha=1.0 / days, adjust=False).mean()
    down = (-change).clip(lower=0.0).ewm(alpha=1.0 / days, adjust=False).mean()
    return 100.0 - 100.0 / (1.0 + up / down)  # no fall at all: up / 0 is infinite, and the RSI 100


def dip_trades(
    close: pd.Series,
    low: pd.Series | None = None,
    stop_mult: float | None = None,
    cost: float | pd.Series = COST_ROUND_TRIP,
    financing: float = 0.0,
) -> pd.DataFrame:
    """K2. A decision reads closes up to its own day and nothing later. `stop_mult`: a stop that many times the
    20-day average absolute daily change under the entry; with `low` a touch is out at the stop, on closes alone
    the first close under it is out at that close. `cost`: of a round trip, a share of the price."""
    c = close.to_numpy(float)
    lows = low.reindex(close.index).to_numpy(float) if low is not None else None
    sma_trend = close.rolling(TREND_DAYS).mean().to_numpy()
    sma_exit = close.rolling(EXIT_DAYS).mean().to_numpy()
    strength = rsi(close).to_numpy()
    usual = close.diff().abs().rolling(STOP_DAYS).mean().to_numpy()
    costs = cost.reindex(close.index).to_numpy(float) if isinstance(cost, pd.Series) else None
    out = []
    at = -1
    stop = worst = 0.0
    for i in range(TREND_DAYS, len(c)):
        if at < 0:
            if strength[i] < RSI_BELOW and c[i] > sma_trend[i]:
                at, worst = i, 0.0
                stop = c[i] - stop_mult * usual[i] if stop_mult else -math.inf
            continue
        price, how = c[i], ""
        if lows is not None and lows[i] <= stop:
            price, how = stop, "stop"
        elif lows is None and c[i] < stop:
            how = "stop"
        elif c[i] > sma_exit[i]:
            how = "exit"
        worst = min(worst, c[i] / c[at] - 1.0)
        if not how:
            continue
        nights = (close.index[i] - close.index[at]).days
        paid = (costs[at] if costs is not None else float(cost)) + financing * nights / 365.0
        out.append({"day": close.index[at], "out": close.index[i], "ret": price / c[at] - 1.0 - paid,
                    "days": i - at, "worst": worst, "risk": 1.0 - stop / c[at] if stop_mult else math.nan,
                    "exit_kind": how, "price_in": c[at]})  # fmt: skip
        at = -1
    return pd.DataFrame(out, columns=DIP_COLUMNS)


def trade_stats(trades: pd.DataFrame) -> dict:
    if trades.empty:
        return {"trades": 0, "per_year": 0.0, "won": 0.0, "avg_pct": 0.0, "t": 0.0, "pf": 0.0, "sum_pct": 0.0,
                "worst_pct": 0.0, "worst_inside_pct": 0.0, "days": 0.0, "fall_pct": 0.0, "stop_pct": 0.0}  # fmt: skip
    r = trades["ret"].astype(float)
    years = max((trades["out"].max() - trades["day"].min()).days / 365.25, 1 / 365.25)
    equity = (1.0 + r).cumprod()
    return {
        "trades": int(len(r)),
        "per_year": float(len(r) / years),
        "won": float((r > 0).mean() * 100.0),
        "avg_pct": float(r.mean() * 100.0),
        "t": gate.t_statistic(r),
        "pf": gate.profit_factor(r),
        "sum_pct": float(r.sum() * 100.0),
        "worst_pct": float(r.min() * 100.0),
        "worst_inside_pct": float(trades["worst"].min() * 100.0),
        "days": float(trades["days"].median()),
        "fall_pct": float((1.0 - equity / equity.cummax().clip(lower=1.0)).max() * 100.0),  # from the start
        "stop_pct": float(trades["risk"].mean() * 100.0) if trades["risk"].notna().any() else 0.0,
    }


def dip_verdict(rows: dict) -> str:
    """PRD B53: above zero on all the data and after publication, also at costs 1.5 times higher and with financing
    charged; a t of at least 3 on all the data passes."""
    needed = ("all", "published", "wider", "wider_published", "financed", "financed_published")
    if not all(rows[k]["trades"] > 0 and rows[k]["avg_pct"] > 0 for k in needed):
        return "fails"
    return "passes" if rows["all"]["t"] >= T_PASS else "not refuted"


def dip_study(close: pd.Series, published: str = PUBLISHED["K2"], cost: float | pd.Series = COST_ROUND_TRIP,
              financing: float = INDEX_FINANCING, low: pd.Series | None = None) -> dict:  # fmt: skip
    since = pd.Timestamp(published)

    def after(t: pd.DataFrame) -> pd.DataFrame:
        return t[t["day"] >= since] if len(t) else t

    base = dip_trades(close, cost=cost)
    wider = dip_trades(close, cost=cost * WIDER)
    financed = dip_trades(close, cost=cost, financing=financing)
    stopped = dip_trades(close, low=low, stop_mult=STOP_MULT, cost=cost)
    rows = {
        "all": trade_stats(base), "published": trade_stats(after(base)),
        "before": trade_stats(base[base["day"] < since] if len(base) else base),
        "wider": trade_stats(wider), "wider_published": trade_stats(after(wider)),
        "financed": trade_stats(financed), "financed_published": trade_stats(after(financed)),
        "with_stop": trade_stats(stopped), "with_stop_published": trade_stats(after(stopped)),
    }  # fmt: skip
    rows["stops_hit"] = int((stopped["exit_kind"] == "stop").sum()) if len(stopped) else 0
    rows["verdict"] = dip_verdict(rows)
    return rows


def nights(index: pd.DatetimeIndex) -> np.ndarray:
    """Calendar nights from each close to the next (a weekend is three)."""
    days = np.diff(index.values).astype("timedelta64[D]").astype(float)
    return np.append(days, 1.0)


def trend_returns(close: pd.Series, days: int = TREND_DAYS, cost: float = COST_ROUND_TRIP / 2,
                  financing: float = 0.0) -> pd.DataFrame:  # fmt: skip
    """K3. The position decided at a close earns the change to the next close. `cost`: of each change of position."""
    held = (close > close.rolling(days).mean()).astype(float)  # no average yet: not above it, so flat
    return held_returns(close, held, cost, financing)


def held_returns(close: pd.Series, held: pd.Series, cost: float, financing: float) -> pd.DataFrame:
    """A position decided at each close (a share of the account) -> the days' results of the rule and of holding."""
    change = close.pct_change().shift(-1)  # from this close to the next
    paid = cost * held.diff().abs().fillna(held.abs()) + financing / 365.0 * held * nights(close.index)
    rule = (held * change - paid).shift(1).fillna(0.0)
    return pd.DataFrame({"rule": rule, "hold": close.pct_change().fillna(0.0), "held": held})


def ensemble_position(close: pd.Series, lookbacks: tuple[int, ...] = LOOKBACKS, target: float = TARGET_VOL,
                      vol_days: int = VOL_DAYS, cap: float = MAX_SIZE, year_days: int = 365) -> pd.Series:  # fmt: skip
    """K4. The share of the account held at each close: the nine models' average, each long from a close above the
    highest close of the N days before until a close under its stop (the middle of the last N closes' range, never
    lowered), sized `target` over the 90-day annualised volatility, at most `cap`."""
    c = close.to_numpy(float)
    total = np.zeros(len(c))
    for n in lookbacks:
        high_before = close.shift(1).rolling(n).max().to_numpy()
        middle = ((close.rolling(n).max() + close.rolling(n).min()) / 2.0).to_numpy()
        on = np.zeros(len(c))
        long_, stop = False, -math.inf
        for i in range(len(c)):
            if not np.isfinite(high_before[i]):
                continue
            if long_:
                stop = max(stop, middle[i])
                if c[i] < stop:
                    long_ = False
            elif c[i] > high_before[i]:
                long_, stop = True, middle[i]
            on[i] = 1.0 if long_ else 0.0
        total += on
    vol = close.pct_change().rolling(vol_days).std() * math.sqrt(year_days)
    size = (target / vol).clip(upper=cap).fillna(0.0)
    return pd.Series(total / len(lookbacks), index=close.index) * size


def curve_stats(r: pd.Series, year_days: int = 252) -> dict:
    """A series of daily results as an account: growth a year, deepest fall, Sharpe ratio."""
    r = r.dropna()
    if len(r) < 2:
        return {"days": int(len(r)), "cagr_pct": 0.0, "vol_pct": 0.0, "sharpe": 0.0, "fall_pct": 0.0, "total_pct": 0.0}
    equity = (1.0 + r).cumprod()
    years = max((r.index[-1] - r.index[0]).days / 365.25, 1 / 365.25)
    vol = float(r.std() * math.sqrt(year_days))
    growth = float(equity.iloc[-1] ** (1.0 / years) - 1.0) if equity.iloc[-1] > 0 else -1.0
    return {
        "days": int(len(r)),
        "cagr_pct": growth * 100.0,
        "vol_pct": vol * 100.0,
        "sharpe": float(r.mean() * year_days / vol) if vol > 0 else 0.0,
        "fall_pct": float((1.0 - equity / equity.cummax().clip(lower=1.0)).max() * 100.0),  # from the start
        "total_pct": float((equity.iloc[-1] - 1.0) * 100.0),
    }


def brake_verdict(rows: dict) -> str:
    """PRD B53, for an asset held with a brake: with financing charged, it made money after publication and fell
    less than the asset did, on all the data and after publication."""
    ok = (
        rows["financed_published"]["total_pct"] > 0
        and rows["financed"]["fall_pct"] < rows["hold"]["fall_pct"]
        and rows["financed_published"]["fall_pct"] < rows["hold_published"]["fall_pct"]
    )
    return "holds" if ok else "does not hold"


def brake_study(run, published: str, financing: float, year_days: int = 252, warmup: int = TREND_DAYS - 1) -> dict:
    """`run(financing)` -> the frame of `held_returns`. Free and financed, on all the data and after publication.
    The rule and the asset are compared from the first close at which the rule can decide (`warmup` closes in),
    not from its first purchase, which would start the asset's count at a high."""
    free, financed = run(0.0), run(financing)
    since = pd.Timestamp(published)
    first = free.index[min(warmup, len(free) - 1)]
    free, financed = free[free.index >= first], financed[financed.index >= first]
    rows = {
        "from": f"{first:%Y-%m-%d}", "to": f"{free.index[-1]:%Y-%m-%d}",
        "free": curve_stats(free["rule"], year_days), "financed": curve_stats(financed["rule"], year_days),
        "hold": curve_stats(free["hold"], year_days),
        "free_published": curve_stats(free["rule"][free.index >= since], year_days),
        "financed_published": curve_stats(financed["rule"][financed.index >= since], year_days),
        "hold_published": curve_stats(free["hold"][free.index >= since], year_days),
        "in_market_pct": float(free["held"].ne(0).mean() * 100.0),
        "average_size": float(free["held"].mean()),
        "changes_a_year": float(free["held"].diff().abs().sum() / max(len(free) / year_days, 1e-9)),
    }  # fmt: skip
    rows["verdict"] = brake_verdict(rows)
    return rows


def financing_of(spec: dict, price: float, default: float = INDEX_FINANCING) -> float:
    """What holding a long position costs a year, as a share of its value: the broker's long swap when the
    exported specification gives one in points (swap mode 1), else `default` (PRD B53)."""
    swap_long = float(spec.get("swap_long", 0.0) or 0.0)
    if int(spec.get("swap_mode", 0) or 0) == 1 and swap_long < 0 and price > 0:
        return -swap_long * float(spec["point"]) / price * 365.0
    return default


def index_financing(series: str) -> float:
    """What a long position in the index's CFD costs a year: the broker's own long swap, where it was exported."""
    symbol = BROKER_OF[series]
    if not store.have(symbol):
        return INDEX_FINANCING
    bars, spec = store.load(symbol)
    return financing_of(spec, float(bars["close"].iloc[-1]))


def smallest_account(symbol: str, stop_pct: float) -> float:
    """The balance at which the broker's smallest lot of `symbol` risks 1% with a stop `stop_pct` % away."""
    if not store.have(symbol):
        return 0.0
    bars, spec = store.load(symbol)
    return k1.smallest_account(spec, float(bars["close"].iloc[-1]), stop_pct)


def broker_daily(symbol: str) -> pd.DataFrame:
    """The broker's index bars as days: the close of each cash session, the lowest and highest bid since the
    session before closed, and the spread at the close as a share of the price."""
    bars, spec = store.load(symbol)
    g = k1.session_grid(bars, k1.SYMBOLS[symbol][0])
    close_utc = g.open_utc + g.last.shape[1] * 60
    t = store.seconds(bars.index)
    edges = np.searchsorted(t, close_utc)
    lows = bars["low"].to_numpy(float)
    low = [float(lows[edges[i - 1] : edges[i]].min()) if i and edges[i] > edges[i - 1] else float("nan")
           for i in range(len(edges))]  # fmt: skip
    highs = bars["high"].to_numpy(float)
    high = [float(highs[edges[i - 1] : edges[i]].max()) if i and edges[i] > edges[i - 1] else float("nan")
            for i in range(len(edges))]  # fmt: skip
    close = g.last[:, -1]
    return pd.DataFrame(
        {"close": close, "low": low, "high": high, "cost": g.spread[:, -1] * float(spec["point"]) / close},
        index=g.days,
    )


TARGET_R = 3.0  # the target every order of the EA's E8 carries (PRD B55): reported, not judged


def dip_target_touches(high: pd.Series, trades: pd.DataFrame, r: float = TARGET_R) -> int:
    """How many of the dip rule's trades with the stop would have touched a target `r` times their stop distance
    above the entry close before they ended (PRD B55): the highest bid of each day after the entry, to the exit."""
    touched = 0
    for t in trades.itertuples():
        days = high[(high.index > t.day) & (high.index <= t.out)]
        entry_close = float(t.price_in) if hasattr(t, "price_in") else math.nan
        if days.empty or not math.isfinite(entry_close):
            continue
        touched += bool(days.max() >= entry_close * (1.0 + r * t.risk))
    return touched


def daily_from_hours(bars: pd.DataFrame, close_min: int = 17 * 60, tz: int = ck.TZ_NEWYORK) -> pd.Series:
    """Hourly bars (UTC open times) -> one close a day: the last bar that has ended by 17:00 New York. The newest
    day is left out when the bars stop before its close: an unfinished day has no close yet."""
    end = store.seconds(bars.index) + 3600
    local = np.array([ck.utc_to_local(int(u), tz) for u in end], dtype=np.int64)
    minute = (local % ck.DAY_S) // 60
    day = np.where(minute > close_min, local // ck.DAY_S + 1, local // ck.DAY_S)  # after 17:00 it is the next day
    closes = pd.Series(bars["close"].to_numpy(float), index=day).groupby(level=0).last()
    if len(closes) and minute[-1] != close_min:
        closes = closes.iloc[:-1]
    closes.index = pd.to_datetime(closes.index * ck.DAY_S, unit="s")
    return closes[closes.index.day_of_week < 5].rename("close")


def span(index: pd.DatetimeIndex) -> dict:
    return {"from": f"{index[0]:%Y-%m-%d}", "to": f"{index[-1]:%Y-%m-%d}"}


def study(refresh: bool = False) -> dict:
    res: dict = {"K2": {}, "K2 broker": {}, "K3": {}, "K4": {}}
    for series, (name, judged) in INDEX_SERIES.items():
        close = public.fred(series, refresh)
        rate = index_financing(series)
        rows = dip_study(close, financing=rate)
        rows["smallest_account"] = smallest_account(BROKER_OF[series], rows["with_stop"]["stop_pct"])
        res["K2"][name] = {"judged": judged, **span(close.index), "financing_pct": rate * 100.0, **rows}

        def index_trend(financing: float, c: pd.Series = close) -> pd.DataFrame:
            return trend_returns(c, financing=financing)

        rows = brake_study(index_trend, PUBLISHED["K3"], rate)
        rows["smallest_position"] = smallest_account(BROKER_OF[series], 1.0)  # the smallest lot's own worth
        res["K3"][name] = {"judged": judged, "financing_pct": rate * 100.0, **rows}
    for symbol in BROKER_INDICES:
        if not store.have(symbol):
            continue
        d = broker_daily(symbol)
        rate = financing_of(store.load(symbol)[1], float(d["close"].iloc[-1]))
        rows = dip_study(d["close"], cost=d["cost"], financing=rate, low=d["low"])
        rows["smallest_account"] = smallest_account(symbol, rows["with_stop"]["stop_pct"])
        stopped = dip_trades(d["close"], low=d["low"], stop_mult=STOP_MULT, cost=d["cost"], financing=rate)
        rows["target_touches"] = dip_target_touches(d["high"], stopped)
        res["K2 broker"][symbol] = {**span(d.index), "financing_pct": rate * 100.0, **rows}
    btc = public.binance("BTCUSDT", refresh)["close"]

    def btc_trend(financing: float) -> pd.DataFrame:
        return trend_returns(btc, cost=BTC_COST, financing=financing)

    rows = brake_study(btc_trend, PUBLISHED["K3"], BTC_FINANCING, 365)
    res["K3"]["Bitcoin (BTCUSD)"] = {"judged": True, "financing_pct": BTC_FINANCING * 100.0, **rows}
    if store.have("XAUUSDm", "H1"):
        hours, spec = store.load("XAUUSDm", "H1")
        gold = daily_from_hours(hours)
        rate = financing_of(spec, float(gold.iloc[-1]))
        spread = float((hours["spread"] * float(spec["point"]) / hours["close"]).median())  # of a round trip

        def gold_trend(financing: float) -> pd.DataFrame:
            return trend_returns(gold, cost=spread / 2.0, financing=financing)

        rows = brake_study(gold_trend, PUBLISHED["K3"], rate)
        rows["smallest_position"] = k1.smallest_account(spec, float(gold.iloc[-1]), 1.0)
        res["K3"]["Gold (XAUUSD, the broker's bars)"] = {
            "judged": True, "financing_pct": rate * 100.0, "cost_pct": spread * 100.0, **rows
        }  # fmt: skip
    held = ensemble_position(btc)

    def btc_ensemble(financing: float) -> pd.DataFrame:
        return held_returns(btc, held, BTC_COST, financing)

    rows = brake_study(btc_ensemble, PUBLISHED["K4"], BTC_FINANCING, 365, warmup=max(LOOKBACKS))
    res["K4"]["Bitcoin (BTCUSD)"] = {"judged": True, "financing_pct": BTC_FINANCING * 100.0, **rows}
    return res


def dip_line(label: str, s: dict) -> str:
    if not s["trades"]:
        return f"| {label} | 0 | | | | | | | | |"
    return (
        f"| {label} | {s['trades']} | {s['per_year']:.1f} | {s['won']:.0f}% | {s['avg_pct']:+.2f}% | {s['t']:.2f} | "
        f"{s['pf']:.2f} | {s['sum_pct']:+.0f}% | {s['worst_pct']:.1f}% | {s['fall_pct']:.0f}% |"
    )


def curve_line(label: str, s: dict) -> str:
    return (f"| {label} | {s['cagr_pct']:+.1f}% | {s['vol_pct']:.0f}% | {s['sharpe']:.2f} | {s['fall_pct']:.0f}% | "
            f"{s['total_pct']:+,.0f}% |")  # fmt: skip


def dip_block(title: str, rows: dict, judged: bool) -> list[str]:
    out = [
        f"### {title}, {rows['from']} to {rows['to']}" + (f": **{rows['verdict']}**" if judged else " (reported)"),
        "",
        "| | Trades | A year | Won | Average trade | t | Profit factor | Sum of trades | Worst trade | Deepest fall |",
        "|---|---|---|---|---|---|---|---|---|---|",
        dip_line("All the data", rows["all"]),
        dip_line("Before publication", rows["before"]),
        dip_line(f"After publication ({PUBLISHED['K2']} on)", rows["published"]),
        dip_line("Costs 1.5 times higher", rows["wider"]),
        dip_line("... after publication", rows["wider_published"]),
        dip_line("Financing charged", rows["financed"]),
        dip_line("... after publication", rows["financed_published"]),
        dip_line(f"With the stop ({rows['stops_hit']} hit)", rows["with_stop"]),
        dip_line("... after publication", rows["with_stop_published"]),
        "",
        f"Held {rows['all']['days']:.0f} days at the median; the lowest close inside a trade was "
        f"{rows['all']['worst_inside_pct']:.1f}% under its entry. Financing charged at "
        f"{rows['financing_pct']:.1f}% a year. The stop is {rows['with_stop']['stop_pct']:.1f}% under the entry on "
        "average"
        + (
            f": with the broker's smallest lot that is 1% of an account of about {rows['smallest_account']:,.0f} USD."
            if rows.get("smallest_account")
            else "."
        ),
        "",
    ]
    return out


def brake_block(title: str, rows: dict, published: str) -> list[str]:
    return [
        f"### {title}, {rows['from']} to {rows['to']}: **{rows['verdict']}**",
        "",
        "| | Growth a year | Volatility | Sharpe | Deepest fall | In all |",
        "|---|---|---|---|---|---|",
        curve_line("The rule", rows["free"]),
        curve_line("The rule, financing charged", rows["financed"]),
        curve_line("Holding the asset", rows["hold"]),
        curve_line(f"The rule after publication ({published} on)", rows["free_published"]),
        curve_line("... financing charged", rows["financed_published"]),
        curve_line("Holding, after publication", rows["hold_published"]),
        "",
        f"In the market {rows['in_market_pct']:.0f}% of the days, at {rows['average_size']:.2f} of the account on "
        f"average; {rows['changes_a_year']:.1f} changes of position a year (in units of the account). Financing "
        f"charged at {rows['financing_pct']:.1f}% a year of what is held."
        + (
            f" The rule has no stop, so no account risks 1% a trade with it: the broker's smallest lot is a position "
            f"of about {rows['smallest_position']:,.0f} USD."
            if rows.get("smallest_position")
            else ""
        ),
        "",
    ]


def markdown(res: dict) -> str:
    out = ["# Eleventh search, K2 to K4: daily rules", "", __doc__.split("\n\n", 2)[2].rstrip(), ""]
    out += [
        "## K2, the dip in an uptrend",
        "",
        f"Costs: {COST_ROUND_TRIP * 100:.2f}% a round trip on public closes, the recorded spread on the broker's "
        f"bars; financing at the broker's own long swap as exported ({INDEX_FINANCING * 100:.1f}% a year where no "
        f"export shows one). The stop is {STOP_MULT:g} times the {STOP_DAYS}-day average absolute daily change "
        "under the entry: reported, not judged.",
        "",
    ]
    for name, rows in res["K2"].items():
        out += dip_block(name, rows, rows["judged"])
    for symbol, rows in res["K2 broker"].items():
        out += dip_block(f"{symbol}, the broker's own bars", rows, False)
        out += [
            f"With the stop, a target {TARGET_R:g} times the stop distance above the entry (the EA's, PRD B55) would "
            f"have been touched by {rows['target_touches']} of the {rows['with_stop']['trades']} trades.",
            "",
        ]
    out += ["## K3, long only above the 200-day average", ""]
    for name, rows in res["K3"].items():
        out += brake_block(name, rows, PUBLISHED["K3"])
    out += [
        "## K4, the Bitcoin breakout ensemble",
        "",
        f"Costs: {BTC_COST * 100:.2f}% of each change of position; financing {BTC_FINANCING * 100:.0f}% a year of "
        "what is held when charged.",
        "",
    ]
    for name, rows in res["K4"].items():
        out += brake_block(name, rows, PUBLISHED["K4"])
    out += [
        "`Growth a year` is compounded. `Deepest fall` is from a high to a later low. K3 and K4 hold the whole "
        "account in the asset when they are in (K4: the share its volatility target gives), with no leverage beyond "
        "what is said.",
        "",
    ]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--refresh", action="store_true", help="fetch the public closes again")
    args = parser.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    res = study(args.refresh)
    (OUT / "daily.json").write_text(json.dumps(res, indent=1, default=str))
    (OUT / "daily.md").write_text(markdown(res))
    print(OUT / "daily.md")
    for rule in ("K2", "K3", "K4"):
        for name, rows in res[rule].items():
            print(f"{rule} {name:34s} {rows['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
