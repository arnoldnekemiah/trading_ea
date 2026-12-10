"""The daily rules of the eleventh search, candidates K2 to K4 (tools/research/daily_rules.py, PRD 16 B53): each
rule on days worked by hand, nothing read from after a decision, an effect that is there is found and noise is not,
the published settings, the costs and the verdicts. No MetaTrader and no network needed."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from tools.research import daily_rules as dr
from tools.research import public, store

COST = 0.0002


def days(values: list[float], start: str = "2020-01-01") -> pd.Series:
    """Closes on every calendar day from `start`: a night between each."""
    return pd.Series(values, index=pd.date_range(start, periods=len(values)), dtype=float)


def test_the_published_settings_are_the_ones_tested():
    assert (dr.RSI_DAYS, dr.RSI_BELOW, dr.TREND_DAYS, dr.EXIT_DAYS) == (2, 10.0, 200, 5)
    assert dr.LOOKBACKS == (5, 10, 20, 30, 60, 90, 150, 250, 360)
    assert (dr.TARGET_VOL, dr.VOL_DAYS, dr.MAX_SIZE) == (0.25, 90, 2.0)
    assert (dr.STOP_MULT, dr.STOP_DAYS, dr.WIDER, dr.T_PASS) == (3.0, 20, 1.5, 3.0)
    assert (dr.COST_ROUND_TRIP, dr.INDEX_FINANCING, dr.BTC_COST, dr.BTC_FINANCING) == (0.0002, 0.075, 0.0010, 0.08)
    assert dr.PUBLISHED == {"K2": "2009-01-01", "K3": "2008-01-01", "K4": "2025-04-01"}
    assert {name: judged for name, judged in dr.INDEX_SERIES.values()} == {
        "Nasdaq 100 (USTEC)": True, "S&P 500 (US500)": True, "Nasdaq Composite": False
    }  # fmt: skip


def test_wilders_rsi_by_hand():
    """Closes 10, 11, 10, 9, 10 with 2 days: the average rise goes 1, 0.5, 0.25, 0.625 and the average fall 0, 0.5,
    0.75, 0.375."""
    r = dr.rsi(days([10, 11, 10, 9, 10]))
    assert math.isnan(r.iloc[0]) and r.iloc[1:].tolist() == pytest.approx([100.0, 50.0, 25.0, 62.5])
    assert dr.rsi(days([10, 10, 10])).isna().all()  # no change at all: no RSI, and so no dip


def dip_closes() -> list[float]:
    """210 closes rising 0.1 a day to 120.9, a fall of 1.0 to 119.9 (the 2-day RSI is 9.09, far above the 200-day
    average), another to 118.9, then 121.0 and on up."""
    return [100.0 + 0.1 * i for i in range(210)] + [119.9, 118.9, 121.0, 121.1, 121.2, 121.3]


def test_the_dip_rule_by_hand():
    close = days(dip_closes())
    assert dr.rsi(close).iloc[210] == pytest.approx(100.0 - 100.0 / 1.1)
    t = dr.dip_trades(close, cost=COST)
    # bought at the close of day 210 at 119.9. Day 211: 118.9 is under the 5-day average 120.24. Day 212: 121.0 is
    # above the 5-day average 120.3: out
    assert len(t) == 1 and t["exit_kind"].iloc[0] == "exit" and t["days"].iloc[0] == 2
    assert (t["day"].iloc[0], t["out"].iloc[0]) == (close.index[210], close.index[212])
    assert t["ret"].iloc[0] == pytest.approx(121.0 / 119.9 - 1.0 - COST)
    assert t["worst"].iloc[0] == pytest.approx(118.9 / 119.9 - 1.0) and math.isnan(t["risk"].iloc[0])
    # costs 1.5 times higher, and two nights of financing at 7.3% a year: 0.04% of the price
    assert dr.dip_trades(close, cost=COST * 1.5)["ret"].iloc[0] == pytest.approx(121.0 / 119.9 - 1.0 - 0.0003)
    financed = dr.dip_trades(close, cost=COST, financing=0.073)
    assert financed["ret"].iloc[0] == pytest.approx(121.0 / 119.9 - 1.0 - COST - 0.0004)
    # a cost for each day (the broker's recorded spread): the entry day's is paid
    by_day = pd.Series(0.0, index=close.index)
    by_day.iloc[210] = 0.001
    assert dr.dip_trades(close, cost=by_day)["ret"].iloc[0] == pytest.approx(121.0 / 119.9 - 1.0 - 0.001)


def test_the_stop_an_ea_order_would_carry_by_hand():
    """The 20-day average absolute change at the entry is (19 x 0.1 + 1.0) / 20 = 0.145: the stop is 3 x 0.145
    under 119.9, at 119.465."""
    close = days(dip_closes())
    on_closes = dr.dip_trades(close, stop_mult=3.0, cost=COST)  # the first close under it is out at that close
    assert on_closes["exit_kind"].tolist() == ["stop"] and on_closes["days"].iloc[0] == 1
    assert on_closes["ret"].iloc[0] == pytest.approx(118.9 / 119.9 - 1.0 - COST)
    assert on_closes["risk"].iloc[0] == pytest.approx(0.435 / 119.9)
    touched = dr.dip_trades(close, low=close - 0.2, stop_mult=3.0, cost=COST)  # with lows a touch is out at the stop
    assert touched["exit_kind"].tolist() == ["stop"]
    assert touched["ret"].iloc[0] == pytest.approx(119.465 / 119.9 - 1.0 - COST)
    # a stop that is not reached changes nothing
    far = dr.dip_trades(close, low=close - 0.2, stop_mult=30.0, cost=COST)
    assert far["exit_kind"].tolist() == ["exit"] and far["ret"].iloc[0] == pytest.approx(121.0 / 119.9 - 1.0 - COST)
    assert dr.trade_stats(touched)["stop_pct"] == pytest.approx(0.435 / 119.9 * 100.0)


def test_no_dip_is_bought_under_the_200_day_average_or_before_it_exists():
    falling = days([200.0 - 0.1 * i for i in range(210)] + [178.1, 177.1, 181.0, 181.1])
    assert dr.rsi(falling).iloc[210] < 10 and dr.dip_trades(falling).empty
    assert list(dr.dip_trades(falling).columns) == dr.DIP_COLUMNS
    early = days(dip_closes()[60:])  # the same dip on the 150th day: no 200-day average yet
    assert dr.dip_trades(early).empty


def walk(seed: int, n: int, drift: float = 0.0, echo: float = 0.0) -> pd.Series:
    """Closes whose daily changes are noise of 1%; with `echo`, a day gives back that share of the day before."""
    noise = np.random.default_rng(seed).normal(0.0, 0.01, n + 1)
    change = drift + noise[1:] - echo * noise[:-1]
    return days((100.0 * np.cumprod(1.0 + change)).tolist(), "2000-01-01")


def test_nothing_after_a_decision_is_read():
    close = walk(5, 1500, drift=0.0004, echo=0.3)
    whole, cut = dr.dip_trades(close), dr.dip_trades(close.iloc[:1000])
    assert len(cut) > 5 and len(whole) > len(cut)
    pd.testing.assert_frame_equal(whole.iloc[: len(cut)], cut)
    held = dr.ensemble_position(close)
    pd.testing.assert_series_equal(dr.ensemble_position(close.iloc[:1000]), held.iloc[:1000])
    rule = dr.trend_returns(close)
    pd.testing.assert_frame_equal(dr.trend_returns(close.iloc[:1000]).iloc[:-1], rule.iloc[:999])


def test_an_effect_that_is_there_is_found_and_noise_is_not():
    found = dr.trade_stats(dr.dip_trades(walk(7, 4000, drift=0.0004, echo=0.6)))
    noise = dr.trade_stats(dr.dip_trades(walk(7, 4000)))
    assert found["trades"] > 30 and found["avg_pct"] > 0 and found["t"] > 3
    assert noise["trades"] > 30 and abs(noise["t"]) < 3


def test_the_200_day_rule_by_hand():
    """With 3 days for 200. Closes 10 11 12 13 12 11 10 12 14: above the 3-day average on days 2, 3, 7 and 8. What
    is decided at a close earns the change to the next close; a change of position costs 0.1% and a night 0.01%."""
    close = days([10, 11, 12, 13, 12, 11, 10, 12, 14])
    r = dr.trend_returns(close, days=3, cost=0.001, financing=0.0365)
    assert r["held"].tolist() == [0, 0, 1, 1, 0, 0, 0, 1, 1]
    expected = [0, 0, 0, 1 / 12 - 0.0011, -1 / 13 - 0.0001, -0.001, 0, 0, 1 / 6 - 0.0011]
    assert r["rule"].tolist() == pytest.approx(expected)
    assert r["hold"].tolist() == pytest.approx([0, 0.1, 1 / 11, 1 / 12, -1 / 13, -1 / 12, -1 / 11, 0.2, 1 / 6])
    # a weekend is three nights of financing
    week = pd.Series([1.0, 1.0, 1.0], index=pd.to_datetime(["2025-06-05", "2025-06-06", "2025-06-09"]))
    assert dr.nights(week.index).tolist() == [1.0, 3.0, 1.0]
    held = pd.Series(1.0, index=week.index)
    assert dr.held_returns(week, held, 0.0, 0.0365)["rule"].tolist() == pytest.approx([0, -0.0001, -0.0003])


def test_the_breakout_ensemble_by_hand():
    """Closes 10 10 11 12 11.4 10 13. The 2-day model: long at 11 (above 10, 10), stop 10.5, then 11.5; 11.4 is
    under the stop 11.7: out; long again at 13. The 3-day model: long at 12, stop 11, then 11.5; out at 11.4; long
    at 13. The size is the cap of 2 here."""
    close = days([10, 10, 11, 12, 11.4, 10, 13])
    two = dr.ensemble_position(close, lookbacks=(2,), target=1000.0, vol_days=2, cap=2.0)
    assert two.tolist() == [0, 0, 2, 2, 0, 0, 2]
    both = dr.ensemble_position(close, lookbacks=(2, 3), target=1000.0, vol_days=2, cap=2.0)
    assert both.tolist() == [0, 0, 1, 2, 0, 0, 2]
    # the stop is never lowered. The 3-day model on 10 10 10 13 12.5 12.8 12.74: long at 13 with the stop at 11.5;
    # at 12.8 the middle of 13, 12.5, 12.8 lifts it to 12.75; then the middle of 12.5, 12.8, 12.74 is 12.65, the
    # stop stays at 12.75, and 12.74 is out
    kept = dr.ensemble_position(days([10, 10, 10, 13, 12.5, 12.8, 12.74]), lookbacks=(3,), target=1000.0, vol_days=2)
    assert kept.tolist() == [0, 0, 0, 2, 2, 2, 0]


def test_the_ensembles_size_is_its_volatility_target():
    change = np.where(np.arange(400) % 2 == 0, 0.01, -0.01) + 0.002  # rises, a new high every other day
    close = days((100.0 * np.cumprod(1.0 + change)).tolist())
    held = dr.ensemble_position(close, lookbacks=(5,))
    vol = float(np.std(change[-90:], ddof=1) * math.sqrt(365))
    assert held.iloc[:90].eq(0).all()  # no 90 days of changes yet: no size
    assert (held.iloc[90:] > 0).any() and held.max() == pytest.approx(0.25 / vol, rel=1e-6)
    assert dr.ensemble_position(close * 0 + 100.0, lookbacks=(5,)).eq(0).all()  # nothing breaks out of a flat line
    quiet = days((100.0 * np.cumprod(1.0 + change / 100.0)).tolist())
    assert dr.ensemble_position(quiet, lookbacks=(5,)).max() == 2.0  # a volatility of 0.2% a year: the cap


def test_an_account_curve_by_hand():
    r = days([0.0, 0.1, -0.5, 0.1])
    s = dr.curve_stats(r)
    assert s["fall_pct"] == pytest.approx(50.0) and s["total_pct"] == pytest.approx(-39.5) and s["days"] == 4
    assert dr.curve_stats(r.iloc[:1])["days"] == 1 and dr.curve_stats(r.iloc[:1])["cagr_pct"] == 0.0
    # a fall is counted from the start: a first day of -50% is a fall of 50%
    assert dr.curve_stats(days([-0.5, 0.1]))["fall_pct"] == pytest.approx(50.0)
    lost = pd.DataFrame({"day": r.index[:2], "out": r.index[1:3], "ret": [-0.2, 0.1], "days": 1, "worst": -0.2,
                         "risk": float("nan"), "exit_kind": "exit"})  # fmt: skip
    assert dr.trade_stats(lost)["fall_pct"] == pytest.approx(20.0)
    year = pd.Series(0.0, index=pd.date_range("2020-01-01", "2021-01-01"))
    year.iloc[-1] = 0.21
    assert dr.curve_stats(year)["cagr_pct"] == pytest.approx(21.0, abs=0.05)


def crash() -> pd.Series:
    """Up 0.1% a day for 300 days, down 1% a day for 100, up 0.3% a day for 300."""
    change = [0.001] * 300 + [-0.01] * 100 + [0.003] * 300
    return days((100.0 * np.cumprod(1.0 + np.array(change))).tolist(), "2010-01-01")


def test_a_brake_holds_when_it_falls_less_and_does_not_when_it_only_pays_costs():
    close = crash()
    rows = dr.brake_study(lambda financing: dr.trend_returns(close, financing=financing), "2010-01-01", 0.075)
    assert rows["from"] == f"{close.index[199]:%Y-%m-%d}"  # from the first close the rule can decide at
    assert rows["verdict"] == "holds" and rows["financed"]["fall_pct"] < 10 < 60 < rows["hold"]["fall_pct"]
    assert rows["financed"]["total_pct"] < rows["free"]["total_pct"]  # financing is a cost
    assert 0 < rows["in_market_pct"] < 100 and rows["changes_a_year"] > 0
    # a price that goes up 2% and down 2% in turn: the 3-day rule buys each rise and sells each fall
    saw = days((100.0 + 2.0 * (np.arange(400) % 2)).tolist(), "2010-01-01")
    lost = dr.brake_study(
        lambda f: dr.trend_returns(saw, days=3, cost=0.001, financing=f), "2010-01-01", 0.075, warmup=2
    )
    assert lost["verdict"] == "does not hold" and lost["financed_published"]["total_pct"] < 0

    def row(total: float, fall: float) -> dict:
        return {"total_pct": total, "fall_pct": fall}

    base = {
        "financed_published": row(5, 10),
        "financed": row(50, 20),
        "hold": row(80, 40),
        "hold_published": row(9, 30),
    }
    assert dr.brake_verdict(base) == "holds"
    assert dr.brake_verdict({**base, "financed_published": row(-1, 10)}) == "does not hold"  # lost after publication
    assert dr.brake_verdict({**base, "financed": row(50, 45)}) == "does not hold"  # fell more than the asset
    assert dr.brake_verdict({**base, "financed_published": row(5, 31)}) == "does not hold"  # ... after publication


def test_the_dip_rules_verdict_and_its_report():
    def row(avg: float, t: float = 0.0, n: int = 10) -> dict:
        return {"trades": n, "avg_pct": avg, "t": t}

    keys = ("all", "published", "wider", "wider_published", "financed", "financed_published")
    good = {k: row(0.3) for k in keys}
    assert dr.dip_verdict({**good, "all": row(0.3, 3.0)}) == "passes"
    assert dr.dip_verdict({**good, "all": row(0.3, 2.99)}) == "not refuted"
    for k in keys:
        assert dr.dip_verdict({**good, "all": row(0.3, 5.0), k: row(-0.01, 5.0)}) == "fails", k
    assert dr.dip_verdict({**good, "all": row(0.3, 5.0), "published": row(0.3, n=0)}) == "fails"
    rows = dr.dip_study(walk(7, 4000, drift=0.0004, echo=0.6), published="2005-01-01")
    assert (
        rows["verdict"] == "passes" and rows["all"]["trades"] == rows["before"]["trades"] + rows["published"]["trades"]
    )
    assert rows["wider"]["avg_pct"] < rows["all"]["avg_pct"] and rows["financed"]["avg_pct"] < rows["all"]["avg_pct"]
    assert rows["stops_hit"] > 0 and rows["with_stop"]["stop_pct"] > 0
    block = "\n".join(dr.dip_block("A walk", {"from": "2000", "to": "2010", "financing_pct": 7.5, **rows}, True))
    assert "**passes**" in block and "Financing charged at 7.5% a year" in block and "| All the data |" in block


def test_what_holding_overnight_costs_is_the_brokers_own_swap():
    """A long swap of -151 points a night at a point of 0.01 is 1.51 a night on a price of 6,850: 8.05% a year."""
    spec = {"swap_mode": 1, "swap_long": -151.0, "point": 0.01}
    assert dr.financing_of(spec, 6850.0) == pytest.approx(1.51 / 6850.0 * 365.0)
    assert dr.financing_of(spec, 6850.0) == pytest.approx(0.0805, abs=0.0001)
    assert dr.financing_of({**spec, "swap_long": 0.0}, 6850.0) == dr.INDEX_FINANCING  # none exported: 7.5% a year
    assert dr.financing_of({**spec, "swap_mode": 5}, 6850.0, default=0.08) == 0.08  # not in points: not guessed
    assert dr.financing_of({}, 6850.0) == dr.INDEX_FINANCING


def test_the_swap_and_the_smallest_lot_come_from_the_brokers_export(monkeypatch):
    """USTECm exported, US500m not: the Nasdaq's financing is the broker's 583.2 points a night on 26,500, the
    S&P's the 7.5% a year of PRD B53. 0.05 lots of 26,500 with a stop 2.7% away risk 35.78 USD: 1% of 3,577.50."""
    bars = pd.DataFrame({"close": [26000.0, 26500.0]}, index=pd.to_datetime(["2026-12-07", "2026-12-08"], utc=True))
    spec = {"swap_mode": 1, "swap_long": -583.2, "point": 0.01, "volume_min": 0.05, "contract_size": 1.0}
    monkeypatch.setattr(store, "have", lambda symbol, tf="M1": symbol == "USTECm")
    monkeypatch.setattr(store, "load", lambda symbol, tf="M1": (bars, spec))
    assert dr.index_financing("NASDAQ100") == pytest.approx(5.832 / 26500.0 * 365.0)
    assert dr.index_financing("NASDAQCOM") == dr.index_financing("NASDAQ100")
    assert dr.index_financing("SP500") == dr.INDEX_FINANCING
    assert dr.smallest_account("USTECm", 2.7) == pytest.approx(3577.5) and dr.smallest_account("US500m", 2.7) == 0.0


def hours(rows: list[tuple[str, float]]) -> pd.DataFrame:
    df = pd.DataFrame({"close": [c for _, c in rows]})
    df.index = pd.to_datetime([t for t, _ in rows], utc=True)
    return df


def test_a_day_of_hourly_bars_ends_at_17_00_new_york_in_winter_and_in_summer():
    winter = hours([
        ("2025-01-12 23:00", 1.0),  # Sunday 18:00 New York: Monday's first bar
        ("2025-01-13 20:00", 2.0), ("2025-01-13 21:00", 3.0),  # ends 22:00 UTC = 17:00 New York: Monday's close
        ("2025-01-13 23:00", 4.0), ("2025-01-14 21:00", 5.0),  # Tuesday
        ("2025-01-17 21:00", 6.0),  # Friday's last bar
    ])  # fmt: skip
    got = dr.daily_from_hours(winter)
    assert [f"{d:%m-%d}" for d in got.index] == ["01-13", "01-14", "01-17"] and got.tolist() == [3.0, 5.0, 6.0]
    summer = hours([
        ("2025-07-14 20:00", 1.0),  # ends 21:00 UTC = 17:00 New York: Monday's close
        ("2025-07-14 21:00", 2.0),  # ends 18:00 New York: Tuesday's
        ("2025-07-15 20:00", 3.0),
    ])  # fmt: skip
    got = dr.daily_from_hours(summer)
    assert [f"{d:%m-%d}" for d in got.index] == ["07-14", "07-15"] and got.tolist() == [1.0, 3.0]
    # bars that stop in the middle of a day: that day has no close yet, and is left out
    going = pd.concat([summer, hours([("2025-07-15 21:00", 4.0), ("2025-07-16 09:00", 5.0)])])
    assert dr.daily_from_hours(going).tolist() == [1.0, 3.0]


def test_the_brokers_bars_as_days(monkeypatch):
    """Two New York sessions in summer (13:30 to 20:00 UTC) and a bar in the night between with a low of 95."""

    def session(day: str, price: float) -> pd.DataFrame:
        t = pd.date_range(f"{day} 13:30", periods=390, freq="min", tz="UTC")
        return pd.DataFrame({"open": price, "high": price, "low": price, "close": price, "spread": 50,
                             "tick_volume": 10.0}, index=t)  # fmt: skip

    night = session("2025-06-03", 99.0).iloc[:1]
    night.index = pd.to_datetime(["2025-06-03 02:00"], utc=True)
    night = night.assign(low=95.0)
    bars = pd.concat([session("2025-06-02", 100.0), night, session("2025-06-03", 101.0)])
    monkeypatch.setattr(store, "load", lambda symbol, tf="M1": (bars, {"point": 0.01}))
    d = dr.broker_daily("US500m")
    assert [f"{x:%m-%d}" for x in d.index] == ["06-02", "06-03"] and d["close"].tolist() == [100.0, 101.0]
    assert math.isnan(d["low"].iloc[0]) and d["low"].iloc[1] == 95.0  # the lowest since the session before closed
    assert d["cost"].tolist() == pytest.approx([0.5 / 100.0, 0.5 / 101.0])  # the spread at the close, of the price


@pytest.mark.skipif(not (public.OUT / "fred-NASDAQ100.csv").exists(), reason="the public closes were not fetched")
def test_the_replication_of_2026_12_09_is_reproduced():
    """PRD B53: the rule was first run on the Nasdaq 100's public closes before the row was written, and the tool
    must give the same. That run counted the trades opened from 2008 on: 160, +0.54% a trade, t 3.83; and 171
    before, +0.60%, t 2.40. From 2009-01-01, the day B53 fixes as "after publication", one trade fewer."""
    close = public.fred("NASDAQ100")[:"2026-12-08"]
    t = dr.dip_trades(close, cost=0.0)
    s = dr.trade_stats(t[t["day"] >= pd.Timestamp("2008-01-01")])
    assert (s["trades"], round(s["avg_pct"], 2), round(s["won"])) == (160, 0.54, 70)
    assert s["t"] == pytest.approx(3.83, abs=0.01) and s["worst_pct"] == pytest.approx(-7.9, abs=0.05)
    before = dr.trade_stats(t[t["day"] < pd.Timestamp("2008-01-01")])
    assert (before["trades"], round(before["avg_pct"], 2)) == (171, 0.60) and before["t"] == pytest.approx(
        2.40, abs=0.01
    )
    assert before["worst_pct"] == pytest.approx(-29.3, abs=0.05)  # October 1987
    published = dr.trade_stats(t[t["day"] >= pd.Timestamp(dr.PUBLISHED["K2"])])
    assert (published["trades"], round(published["avg_pct"], 2)) == (159, 0.57)
