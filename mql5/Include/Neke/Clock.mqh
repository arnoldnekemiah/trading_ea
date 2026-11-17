//+------------------------------------------------------------------+
//| Clock.mqh: server time <-> UTC, the London and New York clocks,  |
//| session windows, the trading day and week (PRD 6.4, EA-FR-1..3). |
//| Every time in the EA goes through this file.                     |
//+------------------------------------------------------------------+
#ifndef NEKE_CLOCK_MQH
#define NEKE_CLOCK_MQH

#include "Types.mqh"

#define NK_DAY_S   86400
#define NK_HOUR_S  3600

//--- 00:00 of the n-th Sunday of a month (n = 1..4), or of the last one (n = -1)
datetime NkNthSunday(const int year, const int month, const int n)
  {
   MqlDateTime d;
   d.year = year;
   d.mon = month;
   d.day = 1;
   d.hour = 0;
   d.min = 0;
   d.sec = 0;
   d.day_of_week = 0;
   d.day_of_year = 0;
   datetime first = StructToTime(d);
   MqlDateTime f;
   TimeToStruct(first, f);
   int to_sunday = (7 - f.day_of_week) % 7;          // days from the 1st to the first Sunday
   datetime first_sunday = first + to_sunday * NK_DAY_S;
   if(n > 0)
      return(first_sunday + (n - 1) * 7 * NK_DAY_S);
   datetime last = first_sunday;
   while(true)
     {
      datetime next = last + 7 * NK_DAY_S;
      MqlDateTime x;
      TimeToStruct(next, x);
      if(x.mon != month)
         break;
      last = next;
     }
   return(last);
  }

int NkYearOf(const datetime t)
  {
   MqlDateTime d;
   TimeToStruct(t, d);
   return(d.year);
  }

//--- UK / EU summer time at a UTC instant: last Sunday of March 01:00 UTC to last Sunday of October 01:00 UTC
bool NkUkDst(const datetime utc)
  {
   int y = NkYearOf(utc);
   datetime start = NkNthSunday(y, 3, -1) + NK_HOUR_S;
   datetime end = NkNthSunday(y, 10, -1) + NK_HOUR_S;
   return(utc >= start && utc < end);
  }

//--- US daylight time at a UTC instant: second Sunday of March 02:00 EST (07:00 UTC) to first Sunday of
//    November 02:00 EDT (06:00 UTC)
bool NkUsDst(const datetime utc)
  {
   int y = NkYearOf(utc);
   datetime start = NkNthSunday(y, 3, 2) + 7 * NK_HOUR_S;
   datetime end = NkNthSunday(y, 11, 1) + 6 * NK_HOUR_S;
   return(utc >= start && utc < end);
  }

bool NkDstActive(const ENUM_NK_DST rule, const datetime utc)
  {
   if(rule == NK_DST_EU)
      return(NkUkDst(utc));
   if(rule == NK_DST_US)
      return(NkUsDst(utc));
   return(false);
  }

//--- seconds a named clock is ahead of UTC at a UTC instant
int NkTzOffset(const ENUM_NK_TZ tz, const datetime utc)
  {
   if(tz == NK_TZ_LONDON)
      return(NkUkDst(utc) ? NK_HOUR_S : 0);
   if(tz == NK_TZ_NEWYORK)
      return(NkUsDst(utc) ? -4 * NK_HOUR_S : -5 * NK_HOUR_S);
   return(0);
  }

//--- the wall-clock time of `tz` at a UTC instant (returned as a datetime to read hours and dates from)
datetime NkUtcToLocal(const datetime utc, const ENUM_NK_TZ tz)
  {
   return(utc + NkTzOffset(tz, utc));
  }

//--- the UTC instant of a wall-clock time of `tz`. An hour that happens twice (clocks going back) is the first
//    one; an hour that does not exist (clocks going forward) is read with the offset before the change. This is
//    what the reference does (Python zoneinfo, fold = 0).
datetime NkLocalToUtc(const datetime local, const ENUM_NK_TZ tz)
  {
   if(tz == NK_TZ_UTC)
      return(local);
   int std_off = (tz == NK_TZ_LONDON) ? 0 : -5 * NK_HOUR_S;
   int dst_off = std_off + NK_HOUR_S;
   datetime as_dst = local - dst_off;
   bool dst = (tz == NK_TZ_LONDON) ? NkUkDst(as_dst) : NkUsDst(as_dst);
   if(dst)
      return(as_dst);
   return(local - std_off);
  }

//--- minute of the day (0..1439) on the clock of `tz` at a UTC instant
int NkClockMinutes(const datetime utc, const ENUM_NK_TZ tz)
  {
   datetime local = NkUtcToLocal(utc, tz);
   return((int)((local % NK_DAY_S) / 60));
  }

//--- 00:00 of the local day a UTC instant falls in, as a wall-clock datetime
datetime NkLocalMidnight(const datetime utc, const ENUM_NK_TZ tz)
  {
   datetime local = NkUtcToLocal(utc, tz);
   return(local - (local % NK_DAY_S));
  }

//--- [start, end) on a clock, in minutes of the day; the window may cross midnight
bool NkInWindow(const int minute_of_day, const int start_min, const int end_min)
  {
   if(start_min < end_min)
      return(minute_of_day >= start_min && minute_of_day < end_min);
   return(minute_of_day >= start_min || minute_of_day < end_min);
  }

string NkTzName(const ENUM_NK_TZ tz)
  {
   if(tz == NK_TZ_LONDON)
      return("London time");
   if(tz == NK_TZ_NEWYORK)
      return("New York time");
   return("UTC");
  }

//+------------------------------------------------------------------+
//| The broker clock                                                 |
//+------------------------------------------------------------------+
class CNkClock
  {
private:
   bool              m_fixed;        // true: the offset is given (tester, scripts); false: read from the terminal
   int               m_base_s;       // server time minus UTC in seconds, without daylight saving
   ENUM_NK_DST       m_rule;         // the server's daylight-saving rule (fixed mode)
   int               m_live_s;       // the offset read from the terminal (live mode)
   datetime          m_read_at;      // when it was last read (server time)
   bool              m_known;

public:
                     CNkClock(void)
     {
      m_fixed = false;
      m_base_s = 0;
      m_rule = NK_DST_NONE;
      m_live_s = 0;
      m_read_at = 0;
      m_known = false;
     }

   //--- tester and scripts: the offset is an input (EA-FR-1)
   void              SetFixed(const double offset_hours, const ENUM_NK_DST rule)
     {
      m_fixed = true;
      m_base_s = (int)MathRound(offset_hours * 2.0) * 1800;
      m_rule = rule;
      m_known = true;
     }

   //--- live: TimeTradeServer() - TimeGMT(), rounded to 30 minutes
   void              SetLive(void)
     {
      m_fixed = false;
      m_known = false;
      Refresh(true);
     }

   bool              IsFixed(void) const { return(m_fixed); }
   bool              IsKnown(void) const { return(m_known); }

   //--- re-read the live offset when a minute has passed (EA-FR-1)
   void              Refresh(const bool force = false)
     {
      if(m_fixed)
         return;
      datetime srv = TimeTradeServer();
      datetime gmt = TimeGMT();
      if(srv <= 0 || gmt <= 0)
         return;
      if(!force && m_known && MathAbs((long)srv - (long)m_read_at) < 60)
         return;
      long diff = (long)srv - (long)gmt;
      m_live_s = (int)(MathRound((double)diff / 1800.0) * 1800.0);
      m_read_at = srv;
      m_known = true;
     }

   //--- seconds the server is ahead of UTC at a UTC instant
   int               OffsetAtUtc(const datetime utc) const
     {
      if(!m_fixed)
         return(m_live_s);
      return(m_base_s + (NkDstActive(m_rule, utc) ? NK_HOUR_S : 0));
     }

   int               OffsetNow(void) const
     {
      if(!m_fixed)
         return(m_live_s);
      return(OffsetAtUtc(ServerToUtc(TimeTradeServer())));
     }

   datetime          ServerToUtc(const datetime server) const
     {
      if(!m_fixed)
         return(server - m_live_s);
      datetime guess = server - m_base_s;                 // right unless daylight saving is on
      if(m_rule != NK_DST_NONE && NkDstActive(m_rule, guess - NK_HOUR_S))
         return(guess - NK_HOUR_S);
      return(guess);
     }

   datetime          UtcToServer(const datetime utc) const
     {
      return(utc + OffsetAtUtc(utc));
     }

   //--- now, UTC, on the server's clock (the simulated time in the Strategy Tester)
   datetime          NowUtc(void) const
     {
      return(ServerToUtc(TimeTradeServer()));
     }

   datetime          NowServer(void) const
     {
      return(TimeTradeServer());
     }

   //--- the time of the last quote the terminal received, server time. A bar is closed only when THIS clock
   //    has passed its end: TimeTradeServer() runs on the computer's own clock between quotes, and a computer
   //    whose clock is fast would call a bar closed while it is still forming (principle 4).
   datetime          QuoteServer(void) const
     {
      return(TimeCurrent());
     }

   //--- start of the trading day `now` is in (EA-FR-3; reference: bot/risk.py day_start)
   datetime          DayStartUtc(const datetime now_utc, const ENUM_NK_TRADING_DAY mode) const
     {
      if(mode != NK_DAY_BROKER)
         return(now_utc - (now_utc % NK_DAY_S));
      datetime srv = UtcToServer(now_utc);
      datetime srv_midnight = srv - (srv % NK_DAY_S);
      datetime start = ServerToUtc(srv_midnight);
      if(start > now_utc)                                 // the hour of a clock change
         start -= NK_DAY_S;
      return(start);
     }

   //--- start of Monday's trading day of the week `now` is in (reference: bot/risk.py week_start)
   datetime          WeekStartUtc(const datetime now_utc, const ENUM_NK_TRADING_DAY mode) const
     {
      datetime start = DayStartUtc(now_utc, mode);
      datetime date_of = (mode == NK_DAY_BROKER) ? UtcToServer(start) : start;
      MqlDateTime d;
      TimeToStruct(date_of, d);
      int monday_based = (d.day_of_week + 6) % 7;         // Monday = 0
      return(start - monday_based * NK_DAY_S);
     }

   //--- the server's midnight as minutes of the UTC day (the broker's rollover)
   int               RolloverUtcMinutes(const datetime now_utc) const
     {
      int off = OffsetAtUtc(now_utc);
      int secs = ((-off) % NK_DAY_S + NK_DAY_S) % NK_DAY_S;
      return(secs / 60);
     }
  };

//--- no new entries from Friday `friday_cutoff` to Sunday `sunday_open`, minutes of the UTC day
//    (EA-FR-22; reference: bot/risk.py weekend_blocked)
bool NkWeekendBlocked(const datetime now_utc, const int friday_cutoff_min, const int sunday_open_min)
  {
   MqlDateTime d;
   TimeToStruct(now_utc, d);
   int minutes = d.hour * 60 + d.min;
   if(d.day_of_week == 5 && minutes >= friday_cutoff_min)
      return(true);
   if(d.day_of_week == 6)
      return(true);
   if(d.day_of_week == 0 && minutes < sunday_open_min)
      return(true);
   return(false);
  }

//--- time exit of the zone engines: after max_hold minutes, and 5 minutes before the next rollover when asked
//    (reference: bot/strategies/structure.py exit_time)
datetime NkExitTime(const datetime close_utc, const int max_hold_minutes, const bool before_rollover,
                    const int rollover_utc_min)
  {
   datetime out = close_utc + max_hold_minutes * 60;
   if(before_rollover)
     {
      datetime roll = close_utc - (close_utc % NK_DAY_S) + rollover_utc_min * 60;
      if(roll <= close_utc)
         roll += NK_DAY_S;
      if(roll - 5 * 60 < out)
         out = roll - 5 * 60;
     }
   return(out);
  }

#endif // NEKE_CLOCK_MQH
