"""Intraday momentum on index CFDs, candidate K1 of the eleventh search (tools/research/index_intraday.py, PRD 16
B53): the session clock, the two rules on hand-worked days, nothing read from after a decision, an effect that is
there is found and noise is not. No MetaTrader needed."""

from __future__ import annotations

import calendar
from datetime import date

import numpy as np
import pandas as pd
import pytest

from tools.mirror import clock as ck
from tools.research import index_intraday as k1

POINT = 0.1
SPREAD = 4  # points: 0.4 of price
SHORT = k1.Session("a two-hour session on the UTC clock", ck.TZ_UTC, 0, 9 * 60, 120)


def open_utc(day: str, s: k1.Session) -> int:
    y, m, d = (int(x) for x in day.split("-"))
    local = calendar.timegm(date(y, m, d).timetuple()) + s.open_min * 60
    return ck.local_to_utc(local, s.tz) - s.extra_s


def bars_of(days: dict[str, list[float]], s: k1.Session = k1.NEW_YORK, spread: int = SPREAD) -> pd.DataFrame:
    """One-minute bars of whole sessions: `days[day]` is the close of each session minute. A bar opens where the
    one before closed (the first at its own close), and its high and low are the larger and smaller of the two."""
    rows = []
    for day, closes in days.items():
        start = open_utc(day, s)
        before = closes[0]
        for minute, close in enumerate(closes):
            rows.append((start + minute * 60, before, max(before, close), min(before, close), close, spread, 100.0))
            before = close
    df = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close", "spread", "tick_volume"])
    df.index = pd.to_datetime(df.pop("t"), unit="s", utc=True)
    return df


def flat(price: float, length: int = 390) -> list[float]:
    return [price] * length


def test_the_published_settings_are_the_ones_tested():
    assert (k1.LOOKBACK, k1.STEP, k1.STOP_PCT, k1.T_PASS) == (14, 30, 0.005, 3.0)
    assert k1.PUBLISHED == {"K1A": "2018-01-01", "K1B": "2024-05-10"}
    assert (k1.NEW_YORK.open_min, k1.NEW_YORK.length, k1.NEW_YORK.tz) == (570, 390, ck.TZ_NEWYORK)
    assert {s: judged for s, (_, judged) in k1.SYMBOLS.items()} == {"US500m": True, "USTECm": True, "DE30m": False}
    assert k1.SCALES == (1.0, 1.5, 2.0) and k1.MIN_SHARE == pytest.approx(300 / 390)


def test_the_session_is_on_the_new_york_clock_on_both_sides_of_a_daylight_saving_change():
    """7 March 2025 is winter time (09:30 is 14:30 UTC), 10 March summer time (13:30 UTC)."""
    days = {"2025-03-07": flat(100.0), "2025-03-10": flat(101.0), "2025-03-11": flat(102.0)[:200]}
    bars = bars_of(days)
    early = bars_of({"2025-03-07": flat(55.0, 60)}, k1.Session("x", ck.TZ_NEWYORK, 0, 4 * 60, 60))  # 04:00 New York
    g = k1.session_grid(pd.concat([early, bars]).sort_index(), k1.NEW_YORK)
    assert [f"{d:%Y-%m-%d}" for d in g.days] == ["2025-03-07", "2025-03-10"]  # the half day of the 11th is left out
    assert [pd.Timestamp(t, unit="s").strftime("%H:%M") for t in g.open_utc] == ["14:30", "13:30"]
    assert g.last.shape == (2, 390) and g.last[0, 0] == 100.0 and g.last[1, 389] == 101.0  # nothing of 04:00 is in
    frankfurt = k1.session_grid(
        bars_of({"2025-03-28": flat(9.0, 510), "2025-03-31": flat(9.0, 510)}, k1.FRANKFURT), k1.FRANKFURT
    )
    assert [pd.Timestamp(t, unit="s").strftime("%H:%M") for t in frankfurt.open_utc] == ["08:00", "07:00"]


def test_a_minute_without_a_bar_keeps_the_price_before_it():
    closes = flat(100.0)
    bars = bars_of({"2025-06-02": closes, "2025-06-03": closes})
    bars = bars.drop(bars.index[395:400])  # five minutes of the second day have no bar
    g = k1.session_grid(bars, k1.NEW_YORK)
    assert np.isnan(g.close[1, 5:10]).all() and (g.last[1, 5:10] == 100.0).all() and (g.spread[1, 5:10] == SPREAD).all()


def day_and_night(day: str, shift_s: int = 0) -> pd.DataFrame:
    """A day of one-minute bars that pauses from 17:00 to 18:00 New York, as a US index CFD does."""
    start = open_utc(day, k1.Session("x", ck.TZ_NEWYORK, 0, 18 * 60, 0)) - ck.DAY_S  # 18:00 New York the day before
    times = [start + m * 60 + shift_s for m in range(23 * 60)]
    df = pd.DataFrame(
        {"open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0, "spread": 4, "tick_volume": 1.0}, index=times
    )
    df.index = pd.to_datetime(df.index, unit="s", utc=True)
    return df


def test_the_clock_is_read_off_the_bars_daily_pause():
    """2026-12-09: an export wrote every bar an hour early, and the study ran on 08:30 to 15:00 New York. The pause
    of a US index CFD is at 17:00 to 18:00 New York in winter and in summer, and the study now looks for it."""
    winter = ["2026-01-12", "2026-01-13", "2026-01-14", "2026-01-15"]
    summer = ["2025-07-14", "2025-07-15", "2025-07-16", "2025-07-17"]
    good = pd.concat([day_and_night(d) for d in summer + winter])
    pause = k1.daily_pause(good, k1.NEW_YORK)
    assert pause == {
        2025: {"begins": 1020, "ends": 1080, "days": 3, "begins_summer": 1020, "begins_winter": None},
        2026: {"begins": 1020, "ends": 1080, "days": 3, "begins_summer": None, "begins_winter": 1020},
    }
    assert k1.clock_problem(pause) == ""
    early = pd.concat([day_and_night(d, -3600) for d in summer + winter])
    assert "begins at 16:00 New York, not at 17:00" in k1.clock_problem(k1.daily_pause(early, k1.NEW_YORK))
    assert "cannot be checked" in k1.clock_problem(k1.daily_pause(good.iloc[:300], k1.NEW_YORK))
    assert k1.clock_text(1020) == "17:00"
    # an offset wrong in one season only: seven weeks of summer are right and one week of winter is an hour early.
    # The year's median is still 17:00, and the winter's own is not
    weeks = [f"{d:%Y-%m-%d}" for d in pd.bdate_range("2026-06-01", periods=35)]
    january = [day_and_night(d, -3600) for d in winter]
    one_season = k1.daily_pause(pd.concat(january + [day_and_night(d) for d in weeks]), k1.NEW_YORK)
    assert one_season[2026]["begins"] == 1020 and one_season[2026]["begins_winter"] == 960
    assert "of 2026 in winter time begins at 16:00" in k1.clock_problem(one_season)


def test_a_spread_of_zero_is_not_a_spread_and_a_session_needs_its_first_bar():
    """174 session bars of 2023 carry a recorded spread of 0: a trade opened on one would cost nothing."""
    bars = bars_of({"2025-06-02": flat(100.0), "2025-06-03": flat(101.0), "2025-06-04": flat(102.0)})
    bars.iloc[390:400, bars.columns.get_loc("spread")] = 0  # the first ten minutes of the second session
    bars.iloc[500:510, bars.columns.get_loc("spread")] = -1
    g = k1.session_grid(bars, k1.NEW_YORK)
    assert (g.spread == SPREAD).all()  # the last spread above zero stands, also from the session before
    headless = bars.drop(bars.index[780])  # the third session has no 09:30 bar: no open, so it is left out
    assert [f"{d:%m-%d}" for d in k1.session_grid(headless, k1.NEW_YORK).days] == ["06-02", "06-03"]


def last_half_hour_days() -> dict[str, list[float]]:
    return {
        "2025-06-02": flat(100.0),
        # above the close before at 15:30: bought at 101.0 + 0.4, out at the close at 102.0
        "2025-06-03": [101.0] * 360 + [101.5] * 29 + [102.0],
        # below it: sold at 100.0, bought back at the close at 99.0 + 0.4
        "2025-06-04": [100.0] * 389 + [99.0],
        # above it: bought at 100.4; the stop is 0.5% under, 99.898, and a low of 99.8 touches it
        "2025-06-05": [100.0] * 370 + [99.8] + [100.0] * 19,
        "2025-06-06": [100.0] * 390,  # 100.0 at 15:30 and 100.0 at the close before: no trade
    }


def test_the_last_half_hour_by_hand():
    g = k1.session_grid(bars_of(last_half_hour_days()), k1.NEW_YORK)
    t = k1.last_half_hour(g, POINT)
    assert [f"{d:%m-%d}" for d in t["day"]] == ["06-03", "06-04", "06-05"]
    assert t["side"].tolist() == [1, -1, 1] and t["exit_kind"].tolist() == ["close", "close", "stop"]
    assert t["entry"].tolist() == pytest.approx([101.4, 100.0, 100.4])
    assert t["exit"].tolist() == pytest.approx([102.0, 99.4, 100.4 * 0.995])
    assert t["ret"].tolist() == pytest.approx([0.6 / 101.4, 0.6 / 100.0, -0.005])
    assert (t["minute_in"] == 360).all() and t["minute_out"].tolist() == [390, 390, 371]
    assert t["risk"].tolist() == pytest.approx([0.005] * 3)
    # the spread 1.5 times wider (0.6 here, more than the stop's 0.5%) is paid on the way in, and every stop is
    # inside it: a purchase at 101.6 has its stop at 101.092 above the bid; a sale at 100.0 has its stop at 100.5
    # under the ask of 100.6
    wider = k1.last_half_hour(g, POINT, scale=1.5)
    assert wider["entry"].tolist() == pytest.approx([101.6, 100.0, 100.6])
    assert wider["exit_kind"].tolist() == ["stop"] * 3 and wider["exit"].iloc[1] == pytest.approx(100.5)
    assert (wider["minute_out"] == 361).all() and wider["ret"].tolist() == pytest.approx([-0.005] * 3)


def test_nothing_after_a_decision_is_read():
    days = last_half_hour_days()
    g = k1.session_grid(bars_of(days), k1.NEW_YORK)
    whole = k1.last_half_hour(g, POINT)
    part = k1.last_half_hour(k1.session_grid(bars_of(dict(list(days.items())[:3])), k1.NEW_YORK), POINT)
    pd.testing.assert_frame_equal(whole.iloc[: len(part)], part)
    # the last half hour of a day is turned upside down: the side taken at 15:30 is the same
    turned = dict(days)
    turned["2025-06-03"] = [101.0] * 360 + [100.9] * 30
    again = k1.last_half_hour(k1.session_grid(bars_of(turned), k1.NEW_YORK), POINT)
    assert again["side"].iloc[0] == 1 and again["entry"].iloc[0] == pytest.approx(101.4)
    assert again["ret"].iloc[0] == pytest.approx((100.9 - 101.4) / 101.4)


def noise_days(fourth: list[float]) -> dict[str, list[float]]:
    """Three sessions that stand at 100.2 from their first minute to their last, and a fourth."""
    days = {f"2025-06-0{i}": [100.2] * 120 for i in (2, 3, 4)}
    days["2025-06-05"] = fourth
    return days


def test_the_noise_area_by_hand():
    """Three days whose every minute closes at 100.2, having opened there: the move from the open is 0 at each
    minute, so the band is the open and the close before themselves. Day 4 opens at 100.0 after a close of 100.2:
    upper band 100.2, lower band 100.0."""
    fourth = [100.0] * 30 + [100.8] * 30 + [100.1] * 60
    g = k1.session_grid(bars_of(noise_days(fourth), SHORT), SHORT)
    t = k1.noise_area(g, POINT, lookback=3)
    # at the first look (minute 30) 100.0 is not above the band; at the second 100.8 is above the band and the
    # VWAP: bought at 100.8 + 0.4; at the third 100.1 is under the band: out at 100.1
    assert len(t) == 1 and t["side"].iloc[0] == 1 and t["exit_kind"].iloc[0] == "band"
    assert (t["minute_in"].iloc[0], t["minute_out"].iloc[0]) == (60, 90)
    assert t["entry"].iloc[0] == pytest.approx(101.2) and t["exit"].iloc[0] == pytest.approx(100.1)
    assert t["risk"].iloc[0] == pytest.approx((101.2 - 100.0) / 101.2)  # the stop: the lower band at the entry
    # held to the close when it stays above; sold when it is under the lower band and the VWAP
    stays = k1.noise_area(
        k1.session_grid(bars_of(noise_days([100.0] * 30 + [100.8] * 90), SHORT), SHORT), POINT, lookback=3
    )
    assert stays["exit_kind"].tolist() == ["close"] and stays["minute_out"].iloc[0] == 120
    falls = k1.noise_area(
        k1.session_grid(bars_of(noise_days([100.0] * 30 + [99.5] * 90), SHORT), SHORT), POINT, lookback=3
    )
    assert falls["side"].tolist() == [-1] and falls["entry"].iloc[0] == pytest.approx(99.5)
    assert falls["exit"].iloc[0] == pytest.approx(99.9) and falls["ret"].iloc[0] == pytest.approx(-0.4 / 99.5)
    # a touch of the stop between two looks is out at the stop: bought at 101.2, a low of 99.9 under 100.0
    touched = [100.0] * 30 + [100.8] * 30 + [100.8] * 10 + [99.9] + [100.9] * 49
    stop = k1.noise_area(k1.session_grid(bars_of(noise_days(touched), SHORT), SHORT), POINT, lookback=3)
    assert stop["exit_kind"].iloc[0] == "stop" and stop["exit"].iloc[0] == pytest.approx(100.0)
    assert stop["minute_out"].iloc[0] == 71 and len(stop) == 2  # ... and at the next look it is above again


def test_the_vwap_is_part_of_the_rule_and_the_band_alone_is_not_it():
    """The price is above the band (100.2) but under the day's average price, which the morning at 101.5 left near
    101: the published rule waits all day, the band alone buys at the first look."""
    fourth = [100.0] + [101.5] * 28 + [100.5] * 91
    g = k1.session_grid(bars_of(noise_days(fourth), SHORT), SHORT)
    assert k1.noise_area(g, POINT, lookback=3, vwap=True).empty
    alone = k1.noise_area(g, POINT, lookback=3, vwap=False)
    assert alone["minute_in"].tolist() == [30] and alone["exit_kind"].tolist() == ["close"]
    assert alone["entry"].iloc[0] == pytest.approx(100.9) and alone["exit"].iloc[0] == pytest.approx(100.5)


def sixteen_days(first: list[float]) -> dict[str, list[float]]:
    dates = [f"2025-06-{i:02d}" for i in (2, 3, 4, 5, 6, 9, 10, 11, 12, 13, 16, 17, 18, 19, 20, 23)]
    days = {d: [100.0] * 120 for d in dates}
    days[dates[0]] = first
    days[dates[14]] = [100.0] * 30 + [100.9] * 90
    days[dates[15]] = [100.0] * 30 + [102.0] * 90
    return days


def test_fourteen_sessions_before_are_needed_and_only_those_are_read():
    """Fourteen still sessions, then two that rise. The fifteenth is bought at 100.9: the band is the price itself.
    The sixteenth's band holds the fifteenth's move, a fourteenth of 0.9%, and 102.0 is above it."""
    quiet = k1.noise_area(k1.session_grid(bars_of(sixteen_days([100.0] * 120), SHORT), SHORT), POINT)
    assert quiet["day"].dt.strftime("%m-%d").tolist() == ["06-20", "06-23"] and (quiet["minute_in"] == 60).all()
    assert quiet["entry"].tolist() == pytest.approx([101.3, 102.4])
    # the first session moves 20%: a fourteenth of it, 1.43%, is the fifteenth's band, and 100.9 is inside it.
    # The sixteenth does not read the first session, and its trade is the same
    wild = k1.noise_area(k1.session_grid(bars_of(sixteen_days([100.0] * 30 + [120.0] * 90), SHORT), SHORT), POINT)
    assert wild["day"].dt.strftime("%m-%d").tolist() == ["06-23"]
    pd.testing.assert_frame_equal(wild.reset_index(drop=True), quiet.iloc[1:].reset_index(drop=True))
    # with thirteen sessions before it a day is not traded; and a day's trade does not change when days are added
    days = sixteen_days([100.0] * 120)
    fifteen = k1.noise_area(k1.session_grid(bars_of(dict(list(days.items())[:15]), SHORT), SHORT), POINT)
    pd.testing.assert_frame_equal(fifteen, quiet.iloc[:1])
    assert k1.noise_area(k1.session_grid(bars_of(dict(list(days.items())[1:15]), SHORT), SHORT), POINT).empty


def test_the_eas_weekend_rule_would_refuse_a_winter_fridays_last_looks():
    """Friday from 20:00 UTC (EA-FR-22). 15:30 New York is 20:30 UTC in winter and 19:30 in summer."""
    winter = k1.session_grid(bars_of({"2025-01-09": flat(100.0), "2025-01-10": flat(101.0)}), k1.NEW_YORK)
    summer = k1.session_grid(bars_of({"2025-06-12": flat(100.0), "2025-06-13": flat(101.0)}), k1.NEW_YORK)
    assert k1.friday_refused(winter, 1, 359) and k1.friday_refused(winter, 1, 329)  # 15:30 and 15:00 New York
    assert not k1.friday_refused(winter, 1, 299) and not k1.friday_refused(winter, 0, 359)  # 14:30; a Thursday
    assert not k1.friday_refused(summer, 1, 359)
    assert len(k1.last_half_hour(winter, POINT)) == 1 and k1.last_half_hour(winter, POINT, weekend_rule=True).empty
    assert len(k1.last_half_hour(summer, POINT, weekend_rule=True)) == 1


def drifting(rng: np.random.Generator, days: int, drift: float) -> dict[str, list[float]]:
    """Sessions of one-minute steps of 0.02%; with `drift`, each day also moves that much one way, all day."""
    out = {}
    price = 5000.0
    for day in pd.bdate_range("2025-03-03", periods=days):
        way = rng.choice([-1.0, 1.0])
        steps = rng.normal(way * drift / 390, 0.0002, 390)
        closes = price * np.cumprod(1.0 + steps)
        out[f"{day:%Y-%m-%d}"] = closes.tolist()
        price = float(closes[-1])
    return out


def test_an_effect_that_is_there_is_found_and_noise_is_not():
    rng = np.random.default_rng(11)
    trend = k1.session_grid(bars_of(drifting(rng, 80, 0.012)), k1.NEW_YORK)
    noise = k1.session_grid(bars_of(drifting(rng, 80, 0.0)), k1.NEW_YORK)
    for rule in (k1.last_half_hour, k1.noise_area):
        found, not_found = k1.stats(rule(trend, POINT)), k1.stats(rule(noise, POINT))
        assert found["avg_bp"] > 0 and found["t"] > 3, rule.__name__
        assert not_found["t"] < 3, rule.__name__


def test_the_trades_are_counted_as_the_verdict_reads_them():
    trades = pd.DataFrame(
        {
            "day": pd.to_datetime(["2025-01-02", "2025-01-02", "2025-01-03", "2026-01-02"]),
            "ret": [0.002, -0.001, 0.003, -0.002],
            "risk": [0.004, 0.004, 0.006, 0.006],
        }
    )
    s = k1.stats(trades)
    assert (s["trades"], s["days"]) == (4, 3) and s["won"] == 50.0 and s["per_year"] == pytest.approx(4.0, abs=0.02)
    assert (
        s["avg_bp"] == pytest.approx(5.0) and s["total_pct"] == pytest.approx(0.2) and s["pf"] == pytest.approx(5 / 3)
    )
    assert s["avg_risk_pct"] == pytest.approx(0.5) and s["fall_pct"] == pytest.approx(0.2)
    assert k1.stats(trades.iloc[:0])["trades"] == 0
    # a fall is counted from the start: a first day of -10% is a fall of 10%, not of nothing
    first = pd.DataFrame({"day": pd.to_datetime(["2025-01-02", "2025-01-03"]), "ret": [-0.10, 0.05], "risk": 0.01})
    assert k1.stats(first)["fall_pct"] == pytest.approx(10.0)
    # a session without a trade is a day that made nothing: 3 days traded of 6, and the Sharpe ratio of all 6
    sessions = pd.to_datetime(["2025-01-02", "2025-01-03", "2025-01-06", "2025-01-07", "2026-01-02", "2026-01-05"])
    whole = k1.stats(trades, sessions)
    by_day = pd.Series([0.001, 0.003, 0.0, 0.0, -0.002, 0.0])
    assert whole["days"] == 3 and whole["sharpe"] == pytest.approx(by_day.mean() / by_day.std() * 252**0.5)
    assert whole["sharpe"] < s["sharpe"] and (whole["trades"], whole["avg_bp"], whole["t"]) == (4, s["avg_bp"], s["t"])
    assert len(k1.after(trades, "2025-01-03")) == 2

    def row(avg: float, t: float = 0.0, n: int = 10) -> dict:
        return {"trades": n, "avg_bp": avg, "t": t}

    assert k1.verdict(row(2.0, 3.1), row(1.0), row(1.5), row(0.5)) == "passes"
    assert k1.verdict(row(2.0, 2.9), row(1.0), row(1.5), row(0.5)) == "not refuted"
    assert k1.verdict(row(2.0, 5.0), row(-0.1), row(1.5), row(0.5)) == "fails"  # below zero after publication
    assert k1.verdict(row(2.0, 5.0), row(1.0), row(1.5), row(-0.5)) == "fails"  # ... at the wider spread
    assert k1.verdict(row(2.0, 5.0), row(1.0, n=0), row(1.5), row(0.5)) == "fails"  # no trade after publication
    # 0.14 lots of an index at 7,200 with a stop 0.4% away risk 4.03 USD: 1% of about 403 USD
    assert k1.smallest_account({"volume_min": 0.14, "contract_size": 1.0}, 7200.0, 0.4) == pytest.approx(403.2)
