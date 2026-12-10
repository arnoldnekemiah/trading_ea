"""PRD 16 B55: the US stock market's calendar (Clock.mqh NkUsShortSession; the mirror tools/mirror/clock.py), which
E7 reads to leave out the sessions B53 left out for being short. It has no reference: it is checked against the
exchange's published calendars (2024 to 2027; TestClock.mqh holds some of the same dates) and against the broker's
own bars, whose short sessions are exactly these days."""

from __future__ import annotations

import numpy as np
import pytest

from tools.mirror import clock as ck
from tools.research import index_intraday as k1
from tools.research import store

# the exchange's published closures and 13:00 closes
HOLIDAYS = {
    2024: ["01-01", "01-15", "02-19", "03-29", "05-27", "06-19", "07-04", "09-02", "11-28", "12-25"],
    2025: ["01-01", "01-20", "02-17", "04-18", "05-26", "06-19", "07-04", "09-01", "11-27", "12-25"],
    2026: ["01-01", "01-19", "02-16", "04-03", "05-25", "06-19", "07-03", "09-07", "11-26", "12-25"],
    2027: ["01-01", "01-18", "02-15", "03-26", "05-31", "06-18", "07-05", "09-06", "11-25", "12-24"],
}
EARLY = {2024: ["07-03", "11-29", "12-24"], 2025: ["07-03", "11-28", "12-24"], 2026: ["11-27", "12-24"],
         2027: ["11-26"]}  # fmt: skip


def day(text: str) -> int:
    y, m, d = (int(v) for v in text.split("-"))
    return ck.date(y, m, d)


@pytest.mark.parametrize("year", sorted(HOLIDAYS))
def test_the_published_calendar(year):
    days = range(ck.date(year, 1, 1), ck.date(year + 1, 1, 1), ck.DAY_S)
    holidays = {d for d in days if ck.us_market_holiday(d)}
    early = {d for d in days if ck.us_market_early_close(d)}
    assert holidays == {day(f"{year}-{md}") for md in HOLIDAYS[year]}
    assert early == {day(f"{year}-{md}") for md in EARLY[year]}


def test_new_years_day_on_a_saturday_closes_nothing():
    assert ck.day_of_week(ck.date(2022, 1, 1)) == 6
    assert not ck.us_market_holiday(ck.date(2021, 12, 31)) and not ck.us_market_holiday(ck.date(2022, 1, 1))
    assert ck.us_market_holiday(ck.date(2021, 12, 24))  # Christmas on a Saturday: the Friday before


def test_easter():
    assert [ck.easter(y) for y in (2024, 2025, 2026, 2027)] == [
        ck.date(2024, 3, 31), ck.date(2025, 4, 20), ck.date(2026, 4, 5), ck.date(2027, 3, 28)
    ]  # fmt: skip


@pytest.mark.skipif(not store.have("USTECm"), reason="needs the broker's USTECm bars (tools/research/store.py)")
def test_the_brokers_short_sessions_are_the_calendars():
    bars, _ = store.load("USTECm")
    s = k1.NEW_YORK
    t = store.seconds(bars.index)
    by_day = t // ck.DAY_S
    short, full = [], []
    for d in np.unique(by_day):
        noon = int(d) * ck.DAY_S + 12 * ck.HOUR_S
        open_utc = int(d) * ck.DAY_S + s.open_min * 60 - ck.tz_offset(s.tz, noon)
        minute = (t[by_day == d] - open_utc) // 60
        inside = minute[(minute >= 0) & (minute < s.length)]
        if not (inside == 0).any():
            continue
        (short if len(inside) < k1.MIN_SHARE * s.length else full).append(int(d) * ck.DAY_S)
    gaps = [d for d in short if not ck.us_short_session(d)]
    assert gaps == [ck.date(2021, 7, 16)]  # a gap in the data (its last bar 14:13), not a short day
    assert len(short) == 49 and not [d for d in full if ck.us_short_session(d)]
