//+------------------------------------------------------------------+
//| TestClock.mqh: Clock.mqh against Python's zoneinfo and the       |
//| reference's day, week, weekend and exit-time functions, across   |
//| every daylight-saving change of London and New York 2023-2028    |
//| (EA-FR-1..3). The same cases as tests/test_clock.py.             |
//+------------------------------------------------------------------+
#ifndef NEKE_TEST_CLOCK_MQH
#define NEKE_TEST_CLOCK_MQH

#include <Neke\Clock.mqh>
#include "TestKit.mqh"
#include "..\cases\ClockCases.mqh"

void NkTestClock(CNkTestKit &t)
  {
   t.Begin("clock");
   int n = ArrayRange(NK_CLOCK_TZ, 0);
   CNkClock eu, us;
   eu.SetFixed(2.0, NK_DST_EU);
   us.SetFixed(2.0, NK_DST_US);
   for(int i = 0; i < n; i++)
     {
      datetime utc = (datetime)NK_CLOCK_TZ[i][0];
      string at = IntegerToString(NK_CLOCK_TZ[i][0]);
      t.EqualL(NkTzOffset(NK_TZ_LONDON, utc), NK_CLOCK_TZ[i][1], "London offset at " + at);
      t.EqualL(NkTzOffset(NK_TZ_NEWYORK, utc), NK_CLOCK_TZ[i][2], "New York offset at " + at);
      t.EqualL(NkTzOffset(NK_TZ_UTC, utc), 0, "UTC offset at " + at);
      t.EqualL(NkClockMinutes(utc, NK_TZ_LONDON), ((NK_CLOCK_TZ[i][0] + NK_CLOCK_TZ[i][1]) % 86400) / 60,
               "London minute of day at " + at);
      //--- a server on EU / US daylight saving
      t.EqualL(eu.OffsetAtUtc(utc), 7200 + NK_CLOCK_TZ[i][1], "EU server offset at " + at);
      t.EqualL(us.OffsetAtUtc(utc), 7200 + NK_CLOCK_TZ[i][2] + 18000, "US server offset at " + at);
      t.EqualL((long)eu.UtcToServer(utc) - (long)utc, eu.OffsetAtUtc(utc), "EU UtcToServer at " + at);
     }
   n = ArrayRange(NK_CLOCK_L2U, 0);
   for(int i = 0; i < n; i++)
     {
      ENUM_NK_TZ tz = (NK_CLOCK_L2U[i][0] == 1) ? NK_TZ_LONDON : NK_TZ_NEWYORK;
      t.EqualL((long)NkLocalToUtc((datetime)NK_CLOCK_L2U[i][1], tz), NK_CLOCK_L2U[i][2],
               StringFormat("wall clock %I64d of tz %I64d", NK_CLOCK_L2U[i][1], NK_CLOCK_L2U[i][0]));
     }
   n = ArrayRange(NK_CLOCK_DAY, 0);
   for(int i = 0; i < n; i++)
     {
      CNkClock c;
      c.SetFixed((double)NK_CLOCK_DAY[i][0], NK_DST_NONE);
      ENUM_NK_TRADING_DAY mode = (NK_CLOCK_DAY[i][2] == 1) ? NK_DAY_BROKER : NK_DAY_UTC;
      string label = StringFormat("offset %I64d now %I64d mode %I64d", NK_CLOCK_DAY[i][0], NK_CLOCK_DAY[i][1], NK_CLOCK_DAY[i][2]);
      t.EqualL((long)c.DayStartUtc((datetime)NK_CLOCK_DAY[i][1], mode), NK_CLOCK_DAY[i][3], "day start, " + label);
      t.EqualL((long)c.WeekStartUtc((datetime)NK_CLOCK_DAY[i][1], mode), NK_CLOCK_DAY[i][4], "week start, " + label);
     }
   n = ArrayRange(NK_CLOCK_WEEKEND, 0);
   for(int i = 0; i < n; i++)
      t.EqualL(NkWeekendBlocked((datetime)NK_CLOCK_WEEKEND[i][0], 20 * 60, 22 * 60) ? 1 : 0, NK_CLOCK_WEEKEND[i][1],
               "weekend rule at " + IntegerToString(NK_CLOCK_WEEKEND[i][0]));
   n = ArrayRange(NK_CLOCK_EXIT, 0);
   for(int i = 0; i < n; i++)
      t.EqualL((long)NkExitTime((datetime)NK_CLOCK_EXIT[i][0], (int)NK_CLOCK_EXIT[i][1], NK_CLOCK_EXIT[i][2] == 1,
                                (int)NK_CLOCK_EXIT[i][3]), NK_CLOCK_EXIT[i][4],
               "exit time of a bar closing at " + IntegerToString(NK_CLOCK_EXIT[i][0]));
   //--- round trips away from the hour of a change, rollover, half-hour servers, windows, HH:MM
   long samples[3] = {1750000000, 1765000000, 1780000000};
   for(int i = 0; i < 3; i++)
     {
      t.EqualL((long)eu.ServerToUtc(eu.UtcToServer((datetime)samples[i])), samples[i], "EU server round trip");
      t.EqualL((long)us.ServerToUtc(us.UtcToServer((datetime)samples[i])), samples[i], "US server round trip");
     }
   CNkClock plus3, zero, half;
   plus3.SetFixed(3.0, NK_DST_NONE);
   zero.SetFixed(0.0, NK_DST_NONE);
   half.SetFixed(5.5, NK_DST_NONE);
   t.EqualL(plus3.RolloverUtcMinutes(0), 21 * 60, "a UTC+3 server rolls over at 21:00 UTC");
   t.EqualL(zero.RolloverUtcMinutes(0), 0, "a UTC server rolls over at 00:00 UTC");
   t.EqualL(half.OffsetAtUtc(0), 19800, "a half-hour server offset");
   t.Check(NkInWindow(7 * 60, 7 * 60, 12 * 60) && !NkInWindow(12 * 60, 7 * 60, 12 * 60), "window [start, end)");
   t.Check(NkInWindow(23 * 60, 22 * 60, 10 * 60) && NkInWindow(9 * 60, 22 * 60, 10 * 60) && !NkInWindow(12 * 60, 22 * 60, 10 * 60),
           "a window across midnight");
   t.EqualL(NkParseHHMM("08:30"), 510, "HH:MM");
   t.EqualL(NkParseHHMM(" 16:00 "), 960, "HH:MM with spaces");
   t.EqualL(NkParseHHMM("25:00"), -1, "a wrong hour");
   t.EqualL(NkParseHHMM("abc"), -1, "not a time");
   t.EqualS(NkHHMM(510), "08:30", "minutes to HH:MM");
   //--- PRD 16 B55: the US stock market's calendar (tests/test_us_calendar.py holds the exchange's lists)
   t.Check(NkEaster(2025) == D'2025.04.20' && NkEaster(2026) == D'2026.04.05' && NkEaster(2027) == D'2027.03.28',
           "Easter Sunday");
   t.Check(NkUsMarketHoliday(D'2026.04.03') && NkUsMarketHoliday(D'2026.07.03') && NkUsMarketHoliday(D'2026.11.26'),
           "Good Friday, Independence Day kept on the Friday, Thanksgiving");
   t.Check(NkUsMarketHoliday(D'2027.06.18') && NkUsMarketHoliday(D'2027.12.24') && NkUsMarketHoliday(D'2022.06.20'),
           "Juneteenth on the Friday before a Saturday and the Monday after a Sunday; Christmas on a Saturday");
   t.Check(!NkUsMarketHoliday(D'2021.12.31') && !NkUsMarketHoliday(D'2026.12.07'),
           "New Year's Day on a Saturday closes nothing on the Friday before; an ordinary Monday");
   t.Check(NkUsMarketEarlyClose(D'2026.11.27') && NkUsMarketEarlyClose(D'2026.12.24') && NkUsMarketEarlyClose(D'2025.07.03'),
           "the day after Thanksgiving, and December 24 and July 3 from Monday to Thursday close at 13:00");
   t.Check(!NkUsMarketEarlyClose(D'2026.07.03') && !NkUsMarketEarlyClose(D'2027.12.24'),
           "... not when they are the holiday itself");
   t.Check(NkUsShortSession(D'2026.01.19') && !NkUsShortSession(D'2026.01.20'), "MLK Day is short, the next day full");
   //--- PRD 16 B56: the live offset from a fresh quote (tests/test_clock_live.py, same numbers)
   t.EqualL(NkRoundOffset(0), 0, "UTC+0");
   t.EqualL(NkRoundOffset(3), 0, "a quote 3 seconds old is still UTC+0");
   t.EqualL(NkRoundOffset(-899), 0, "under a quarter of an hour behind: UTC+0");
   t.EqualL(NkRoundOffset(901), 1800, "just over a quarter of an hour: the next half hour");
   t.EqualL(NkRoundOffset(3600 + 7), 3600, "UTC+1");
   t.EqualL(NkRoundOffset(-5 * 3600 - 2), -5 * 3600, "UTC-5");
   t.EqualL(NkRoundOffset(19800), 19800, "UTC+5:30");
   t.Check(NkQuoteFresh(D'2026.12.09 12:10:13', D'2026.12.09 12:10:12', 1000), "a quote that moved on within a second");
   t.Check(!NkQuoteFresh(D'2026.12.09 12:10:13', D'2026.12.09 12:10:13', 1000), "the same quote is not fresh");
   t.Check(!NkQuoteFresh(D'2026.12.09 12:10:13', 0, 1000), "the first call has nothing to compare with");
   t.Check(!NkQuoteFresh(D'2026.12.09 12:10:13', D'2026.12.09 12:00:00', 6000), "the last call 6 seconds ago: not sure");
   t.Check(!NkQuoteFresh(D'2026.12.09 12:10:13', D'2026.12.09 12:10:12', -1), "no last call");
   t.End();
  }

#endif // NEKE_TEST_CLOCK_MQH
