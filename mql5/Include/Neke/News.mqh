//+------------------------------------------------------------------+
//| News.mqh: the news blackout (EA-FR-23, EA-FR-33).                |
//| Live: high-importance events from MT5's economic calendar,       |
//| re-read every 6 hours. Strategy Tester: Files/Neke/news.csv      |
//| (time UTC, currency, importance[, title]) when present.          |
//+------------------------------------------------------------------+
#ifndef NEKE_NEWS_MQH
#define NEKE_NEWS_MQH

#include "Types.mqh"
#include "Clock.mqh"

#define NK_NEWS_REREAD_S  (6 * 3600)

class CNkNews
  {
private:
   datetime          m_time[];       // UTC, ascending
   string            m_currency[];
   string            m_title[];
   int               m_count;
   datetime          m_loaded_at;    // UTC of the last successful read
   datetime          m_tried_at;
   bool              m_available;
   string            m_source;       // "calendar", "csv", "off"
   string            m_warning;

   void              Add(const datetime when, const string currency, const string title)
     {
      ArrayResize(m_time, m_count + 1, 256);
      ArrayResize(m_currency, m_count + 1, 256);
      ArrayResize(m_title, m_count + 1, 256);
      m_time[m_count] = when;
      m_currency[m_count] = currency;
      m_title[m_count] = title;
      m_count++;
     }

   void              Sort(void)
     {
      //--- insertion sort by time: the lists are short and nearly sorted
      for(int i = 1; i < m_count; i++)
        {
         datetime t = m_time[i];
         string c = m_currency[i], s = m_title[i];
         int j = i - 1;
         while(j >= 0 && m_time[j] > t)
           {
            m_time[j + 1] = m_time[j];
            m_currency[j + 1] = m_currency[j];
            m_title[j + 1] = m_title[j];
            j--;
           }
         m_time[j + 1] = t;
         m_currency[j + 1] = c;
         m_title[j + 1] = s;
        }
     }

public:
                     CNkNews(void)
     {
      m_count = 0;
      m_loaded_at = 0;
      m_tried_at = 0;
      m_available = false;
      m_source = "off";
      m_warning = "";
     }

   void              Clear(void)
     {
      m_count = 0;
      ArrayResize(m_time, 0);
      ArrayResize(m_currency, 0);
      ArrayResize(m_title, 0);
     }

   int               Count(void) const { return(m_count); }
   bool              Available(void) const { return(m_available); }
   string            Source(void) const { return(m_source); }
   string            Warning(void) const { return(m_warning); }

   //--- for tests and for events given by hand
   void              AddEvent(const datetime utc, const string currency, const string title = "")
     {
      Add(utc, currency, title);
      Sort();
      m_available = true;
     }

   //--- "2026-01-09 13:30,USD,high,Non-Farm Employment Change" lines; a header line is skipped.
   //    Looks in MQL5/Files first, then in the terminals' common Files folder (which the Strategy Tester's
   //    agents can read).
   bool              LoadCsv(const string file_name)
     {
      int h = FileOpen(file_name, FILE_READ | FILE_TXT | FILE_ANSI | FILE_SHARE_READ);
      if(h == INVALID_HANDLE)
         h = FileOpen(file_name, FILE_READ | FILE_TXT | FILE_ANSI | FILE_SHARE_READ | FILE_COMMON);
      if(h == INVALID_HANDLE)
        {
         m_available = false;
         m_source = "off";
         m_warning = "news blackout off: " + file_name + " not found";
         return(false);
        }
      Clear();
      while(!FileIsEnding(h))
        {
         string line = FileReadString(h);
         StringTrimLeft(line);
         StringTrimRight(line);
         if(StringLen(line) == 0)
            continue;
         string cols[];
         int n = StringSplit(line, ',', cols);
         if(n < 3)
            continue;
         string when = cols[0];
         StringReplace(when, "-", ".");
         StringReplace(when, "T", " ");
         datetime t = StringToTime(when);
         if(t <= 0 || StringFind(cols[0], "time") >= 0)
            continue;
         string importance = cols[2];
         StringToLower(importance);
         StringTrimLeft(importance);
         StringTrimRight(importance);
         if(importance != "high")
            continue;
         string cur = cols[1];
         StringTrimLeft(cur);
         StringTrimRight(cur);
         StringToUpper(cur);
         Add(t, cur, (n > 3 ? cols[3] : ""));
        }
      FileClose(h);
      Sort();
      m_available = true;
      m_source = "csv";
      m_warning = "";
      return(true);
     }

   //--- high-importance events of the currencies from MT5's calendar, one day back to a week ahead
   bool              LoadCalendar(const string &currencies[], const CNkClock &clock)
     {
      datetime now_server = clock.NowServer();
      datetime now_utc = clock.NowUtc();
      m_tried_at = now_utc;
      datetime from = now_server - NK_DAY_S;
      datetime to = now_server + 7 * NK_DAY_S;
      int kept = 0;
      bool any_ok = false;
      datetime times[];
      string curs[];
      string titles[];
      for(int c = 0; c < ArraySize(currencies); c++)
        {
         if(StringLen(currencies[c]) != 3)
            continue;
         MqlCalendarValue values[];
         ResetLastError();
         int got = CalendarValueHistory(values, from, to, NULL, currencies[c]);
         int err = GetLastError();
         if(got < 0 || (got == 0 && err != 0 && err != ERR_CALENDAR_NO_DATA))
            continue;
         any_ok = true;
         int total = ArraySize(values);
         for(int i = 0; i < total; i++)
           {
            MqlCalendarEvent ev;
            if(!CalendarEventById(values[i].event_id, ev))
               continue;
            if(ev.importance != CALENDAR_IMPORTANCE_HIGH || ev.time_mode != CALENDAR_TIMEMODE_DATETIME)
               continue;
            ArrayResize(times, kept + 1, 64);
            ArrayResize(curs, kept + 1, 64);
            ArrayResize(titles, kept + 1, 64);
            times[kept] = clock.ServerToUtc(values[i].time);
            curs[kept] = currencies[c];
            titles[kept] = ev.name;
            kept++;
           }
        }
      if(!any_ok)
        {
         m_source = "calendar";
         //--- the events read before reach a week ahead: they stay in force while they still cover now
         if(m_count > 0 && m_loaded_at > 0 && now_utc - m_loaded_at < 6 * NK_DAY_S)
           {
            m_available = true;
            m_warning = "news calendar could not be read again: using the events read at "
                        + TimeToString(m_loaded_at, TIME_DATE | TIME_MINUTES) + " UTC";
            return(false);
           }
         m_available = false;
         m_warning = "news calendar unavailable: entries continue without the news blackout";
         return(false);
        }
      Clear();
      for(int i = 0; i < kept; i++)
         Add(times[i], curs[i], titles[i]);
      Sort();
      m_loaded_at = now_utc;
      m_available = true;
      m_source = "calendar";
      m_warning = "";
      return(true);
     }

   //--- is it time to read the calendar again (every 6 hours; a failed read is retried after 10 minutes)
   bool              Due(const datetime now_utc) const
     {
      if(m_source == "csv")
         return(false);
      if(m_loaded_at == 0 || !m_available || StringLen(m_warning) > 0)
         return(m_tried_at == 0 || now_utc - m_tried_at >= 600);
      return(now_utc - m_loaded_at >= NK_NEWS_REREAD_S);
     }

   //--- why `now` is inside a blackout for the pair, "" when it is not: from `before` minutes before to `after`
   //    minutes after a high-importance event of either currency (reference: bot/news.py blackout)
   string            Blackout(const string base, const datetime now_utc, const int minutes_before,
                              const int minutes_after) const
     {
      if(!m_available || m_count == 0)
         return("");
      string first, second;
      NkCurrencies(base, first, second);
      datetime lo = now_utc - minutes_after * 60;
      datetime hi = now_utc + minutes_before * 60;
      for(int i = 0; i < m_count; i++)
        {
         if(m_time[i] > hi)
            break;
         if(m_time[i] >= lo && (m_currency[i] == first || m_currency[i] == second))
            return(StringFormat("%s %s at %s UTC", m_currency[i], m_title[i],
                                TimeToString(m_time[i], TIME_DATE | TIME_MINUTES)));
        }
      return("");
     }

   //--- the next event for the pair at or after `now`; 0 when none is known
   datetime          NextEvent(const string base, const datetime now_utc) const
     {
      string first, second;
      NkCurrencies(base, first, second);
      for(int i = 0; i < m_count; i++)
         if(m_time[i] >= now_utc && (m_currency[i] == first || m_currency[i] == second))
            return(m_time[i]);
      return(0);
     }
  };

#endif // NEKE_NEWS_MQH
