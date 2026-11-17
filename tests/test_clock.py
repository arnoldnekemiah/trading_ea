"""EA-FR-1..3, PRD 6.4: the mirror of Clock.mqh against Python's zoneinfo and the reference's day, week,
weekend and exit-time functions (recorded in tests/fixtures/clock_cases.json), across every daylight-saving
change of London and New York from 2023 to 2028. Clock.mqh itself runs the same cases in Test_Clock.mq5."""

from __future__ import annotations

import json
from pathlib import Path

from tools.mirror import clock as ck

CASES = json.loads((Path(__file__).parent / "fixtures" / "clock_cases.json").read_text())


def test_london_and_new_york_offsets_at_every_recorded_instant():
    assert len(CASES["tz"]) > 300
    for utc, london, new_york in CASES["tz"]:
        assert ck.tz_offset(ck.TZ_LONDON, utc) == london, utc
        assert ck.tz_offset(ck.TZ_NEWYORK, utc) == new_york, utc
        assert ck.clock_minutes(utc, ck.TZ_LONDON) == ((utc + london) % 86400) // 60


def test_a_wall_clock_time_becomes_the_utc_instant_the_reference_reads():
    """Including the hour that happens twice (the first one counts) and the hour that does not exist."""
    assert len(CASES["local_to_utc"]) > 1000
    for tz, local, expected in CASES["local_to_utc"]:
        assert ck.local_to_utc(local, tz) == expected, (tz, local)


def test_the_trading_day_and_week_start_where_the_reference_starts_them():
    for offset_hours, now, mode, day_start, week_start in CASES["day"]:
        clock = ck.Clock(offset_hours, ck.DST_NONE)
        assert clock.day_start_utc(now, mode) == day_start, (offset_hours, now, mode)
        assert clock.week_start_utc(now, mode) == week_start, (offset_hours, now, mode)


def test_the_weekend_rule_and_the_zone_exit_time():
    assert any(b for _, b in CASES["weekend"]) and not all(b for _, b in CASES["weekend"])
    for now, blocked in CASES["weekend"]:
        assert ck.weekend_blocked(now, 20 * 60, 22 * 60) == bool(blocked), now
    for close_t, hold, before, roll, expected in CASES["exit"]:
        assert ck.exit_time(close_t, hold, bool(before), roll) == expected


def test_a_server_on_eu_or_us_daylight_saving_converts_both_ways():
    eu = ck.Clock(2, ck.DST_EU)  # UTC+2 in winter, UTC+3 in summer
    us = ck.Clock(2, ck.DST_US)
    for utc, london, new_york in CASES["tz"]:
        assert eu.offset_at_utc(utc) == 2 * 3600 + london
        assert us.offset_at_utc(utc) == 2 * 3600 + (new_york + 5 * 3600)
        assert eu.utc_to_server(utc) - utc == eu.offset_at_utc(utc)
    # away from the hour of a change the round trip is exact
    for utc in (1_750_000_000, 1_765_000_000, 1_780_000_000):
        assert eu.server_to_utc(eu.utc_to_server(utc)) == utc
        assert us.server_to_utc(us.utc_to_server(utc)) == utc
    assert ck.Clock(3.0).rollover_utc_minutes(0) == 21 * 60 and ck.Clock(0.0).rollover_utc_minutes(0) == 0
    assert ck.Clock(5.5).base_s == 19800  # half-hour servers


def test_session_windows_may_cross_midnight():
    assert ck.in_window(7 * 60, 7 * 60, 12 * 60) and not ck.in_window(12 * 60, 7 * 60, 12 * 60)
    assert ck.in_window(23 * 60, 22 * 60, 10 * 60) and ck.in_window(9 * 60, 22 * 60, 10 * 60)
    assert not ck.in_window(12 * 60, 22 * 60, 10 * 60)
