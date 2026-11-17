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
   t.End();
  }

#endif // NEKE_TEST_CLOCK_MQH
