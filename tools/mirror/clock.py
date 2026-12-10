"""Line-by-line Python mirror of mql5/Include/Neke/Clock.mqh.

MQL5 code cannot be run in CI or on a machine without a logged-in terminal, so the logic of every pure MQL5
function is mirrored here, statement for statement, and tested against the reference (zoneinfo, the old bot).
A change to Clock.mqh is made here in the same commit. Times are Unix seconds (int), like MQL5's datetime.
"""

from __future__ import annotations

import calendar
import math
import time

DAY_S = 86400
HOUR_S = 3600

TZ_UTC, TZ_LONDON, TZ_NEWYORK = 0, 1, 2
DST_NONE, DST_EU, DST_US = 0, 1, 2
DAY_UTC, DAY_BROKER = 0, 1


def _struct(t: int) -> time.struct_time:
    return time.gmtime(t)


def _day_of_week(t: int) -> int:
    """MQL5 day_of_week: 0 = Sunday."""
    return (_struct(t).tm_wday + 1) % 7


def nth_sunday(year: int, month: int, n: int) -> int:
    first = calendar.timegm((year, month, 1, 0, 0, 0))
    to_sunday = (7 - _day_of_week(first)) % 7
    first_sunday = first + to_sunday * DAY_S
    if n > 0:
        return first_sunday + (n - 1) * 7 * DAY_S
    last = first_sunday
    while True:
        nxt = last + 7 * DAY_S
        if _struct(nxt).tm_mon != month:
            break
        last = nxt
    return last


def year_of(t: int) -> int:
    return _struct(t).tm_year


def uk_dst(utc: int) -> bool:
    y = year_of(utc)
    start = nth_sunday(y, 3, -1) + HOUR_S
    end = nth_sunday(y, 10, -1) + HOUR_S
    return start <= utc < end


def us_dst(utc: int) -> bool:
    y = year_of(utc)
    start = nth_sunday(y, 3, 2) + 7 * HOUR_S
    end = nth_sunday(y, 11, 1) + 6 * HOUR_S
    return start <= utc < end


def dst_active(rule: int, utc: int) -> bool:
    if rule == DST_EU:
        return uk_dst(utc)
    if rule == DST_US:
        return us_dst(utc)
    return False


def tz_offset(tz: int, utc: int) -> int:
    if tz == TZ_LONDON:
        return HOUR_S if uk_dst(utc) else 0
    if tz == TZ_NEWYORK:
        return -4 * HOUR_S if us_dst(utc) else -5 * HOUR_S
    return 0


def utc_to_local(utc: int, tz: int) -> int:
    return utc + tz_offset(tz, utc)


def local_to_utc(local: int, tz: int) -> int:
    if tz == TZ_UTC:
        return local
    std_off = 0 if tz == TZ_LONDON else -5 * HOUR_S
    dst_off = std_off + HOUR_S
    as_dst = local - dst_off
    dst = uk_dst(as_dst) if tz == TZ_LONDON else us_dst(as_dst)
    if dst:
        return as_dst
    return local - std_off


def clock_minutes(utc: int, tz: int) -> int:
    local = utc_to_local(utc, tz)
    return (local % DAY_S) // 60


def local_midnight(utc: int, tz: int) -> int:
    local = utc_to_local(utc, tz)
    return local - (local % DAY_S)


def in_window(minute_of_day: int, start_min: int, end_min: int) -> bool:
    if start_min < end_min:
        return start_min <= minute_of_day < end_min
    return minute_of_day >= start_min or minute_of_day < end_min


def round_offset(diff_s: int) -> int:
    """NkRoundOffset (PRD 16 B56): a server offset in seconds, rounded to 30 minutes (MathRound: half away from 0)."""
    q = diff_s / 1800.0
    r = math.floor(abs(q) + 0.5)
    return int((r if q >= 0 else -r) * 1800)


def quote_fresh(quote: int, last_quote: int, since_last_call_ms: int) -> bool:
    """NkQuoteFresh (PRD 16 B56): the newest quote time moved on since a call at most 5 seconds ago."""
    return last_quote > 0 and quote > last_quote and 0 <= since_last_call_ms <= 5000


class Clock:
    """CNkClock in fixed mode (tester, scripts): a base offset and a daylight-saving rule."""

    def __init__(self, offset_hours: float = 0.0, rule: int = DST_NONE):
        self.base_s = int(round(offset_hours * 2.0)) * 1800
        self.rule = rule

    def offset_at_utc(self, utc: int) -> int:
        return self.base_s + (HOUR_S if dst_active(self.rule, utc) else 0)

    def server_to_utc(self, server: int) -> int:
        guess = server - self.base_s
        if self.rule != DST_NONE and dst_active(self.rule, guess - HOUR_S):
            return guess - HOUR_S
        return guess

    def utc_to_server(self, utc: int) -> int:
        return utc + self.offset_at_utc(utc)

    def day_start_utc(self, now_utc: int, mode: int) -> int:
        if mode != DAY_BROKER:
            return now_utc - (now_utc % DAY_S)
        srv = self.utc_to_server(now_utc)
        srv_midnight = srv - (srv % DAY_S)
        start = self.server_to_utc(srv_midnight)
        if start > now_utc:
            start -= DAY_S
        return start

    def week_start_utc(self, now_utc: int, mode: int) -> int:
        start = self.day_start_utc(now_utc, mode)
        date_of = self.utc_to_server(start) if mode == DAY_BROKER else start
        monday_based = (_day_of_week(date_of) + 6) % 7
        return start - monday_based * DAY_S

    def rollover_utc_minutes(self, now_utc: int) -> int:
        off = self.offset_at_utc(now_utc)
        secs = ((-off) % DAY_S + DAY_S) % DAY_S
        return secs // 60


def weekend_blocked(now_utc: int, friday_cutoff_min: int, sunday_open_min: int) -> bool:
    d = _struct(now_utc)
    dow = _day_of_week(now_utc)
    minutes = d.tm_hour * 60 + d.tm_min
    if dow == 5 and minutes >= friday_cutoff_min:
        return True
    if dow == 6:
        return True
    return dow == 0 and minutes < sunday_open_min


def exit_time(close_utc: int, max_hold_minutes: int, before_rollover: bool, rollover_utc_min: int) -> int:
    out = close_utc + max_hold_minutes * 60
    if before_rollover:
        roll = close_utc - (close_utc % DAY_S) + rollover_utc_min * 60
        if roll <= close_utc:
            roll += DAY_S
        if roll - 5 * 60 < out:
            out = roll - 5 * 60
    return out


# ----------------------------------------------------------------------------- the US stock market's calendar (B55)


def date(year: int, month: int, day: int) -> int:
    return calendar.timegm((year, month, day, 0, 0, 0))


def day_of_week(t: int) -> int:
    return _day_of_week(t)


def nth_weekday(year: int, month: int, dow: int, n: int) -> int:
    first = date(year, month, 1)
    day = first + ((dow - _day_of_week(first) + 7) % 7) * DAY_S
    if n > 0:
        return day + (n - 1) * 7 * DAY_S
    while True:
        nxt = day + 7 * DAY_S
        if _struct(nxt).tm_mon != month:
            break
        day = nxt
    return day


def observed(day: int) -> int:
    dow = _day_of_week(day)
    if dow == 6:
        return day - DAY_S
    if dow == 0:
        return day + DAY_S
    return day


def easter(year: int) -> int:
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    day = ((h + l_ - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def us_market_holiday(day: int) -> bool:
    y = year_of(day)
    new_year = date(y, 1, 1)
    if _day_of_week(new_year) != 6 and day == observed(new_year):
        return True
    if day in (nth_weekday(y, 1, 1, 3), nth_weekday(y, 2, 1, 3)):
        return True
    if day == easter(y) - 2 * DAY_S:
        return True
    if day == nth_weekday(y, 5, 1, -1):
        return True
    if y >= 2022 and day == observed(date(y, 6, 19)):
        return True
    if day in (observed(date(y, 7, 4)), nth_weekday(y, 9, 1, 1)):
        return True
    return day in (nth_weekday(y, 11, 4, 4), observed(date(y, 12, 25)))


def us_market_early_close(day: int) -> bool:
    y = year_of(day)
    dow = _day_of_week(day)
    if day == nth_weekday(y, 11, 4, 4) + DAY_S:
        return True
    return day in (date(y, 7, 3), date(y, 12, 24)) and 1 <= dow <= 4


def us_short_session(day: int) -> bool:
    return us_market_holiday(day) or us_market_early_close(day)
