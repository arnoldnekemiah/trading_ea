//+------------------------------------------------------------------+
//| ExportBars.mq5: write a symbol's closed bars to CSV (PRD 9.1,    |
//| Phase 1): time_utc (Unix seconds), open, high, low, close,       |
//| spread (points). Bid prices, UTC open times.                     |
//| It only reads bars and writes a file under                       |
//| MQL5/Files/Neke/dump/. No trading function is called.            |
//+------------------------------------------------------------------+
#property copyright "Neketrader"
#property strict
#property script_show_inputs

#include <Neke\Dump.mqh>

input string          InpSymbol            = "";            // Symbol: the broker's name (empty = this chart's)
input string          InpTimeframes        = "M1,M5,M15";   // Timeframes: comma-separated (M1, M5, M15, M30, H1, H4)
input string          InpFrom              = "";            // From: first day, YYYY.MM.DD server time (empty = all bars)
input string          InpTo                = "";            // To: day after the last (empty = now)
input double          InpServerUtcOffsetHours = 99;         // ServerUtcOffsetHours: server time minus UTC (99 = read it from the terminal)
input ENUM_NK_DST     InpServerDst         = NK_DST_NONE;   // ServerDst: the server's daylight-saving rule over the period

ENUM_TIMEFRAMES TimeframeOf(const string name)
  {
   if(name == "M1")
      return(PERIOD_M1);
   if(name == "M5")
      return(PERIOD_M5);
   if(name == "M15")
      return(PERIOD_M15);
   if(name == "M30")
      return(PERIOD_M30);
   if(name == "H1")
      return(PERIOD_H1);
   if(name == "H4")
      return(PERIOD_H4);
   return(PERIOD_CURRENT);
  }

void OnStart()
  {
   string symbol = (StringLen(InpSymbol) > 0) ? InpSymbol : _Symbol;
   if(!SymbolSelect(symbol, true))
     {
      Alert("ExportBars: symbol ", symbol, " not found");
      return;
     }
   CNkClock clock;
   if(InpServerUtcOffsetHours > 24)
      clock.SetLive();
   else
      clock.SetFixed(InpServerUtcOffsetHours, InpServerDst);
   string a = InpFrom, b = InpTo;
   StringReplace(a, "-", ".");
   StringReplace(b, "-", ".");
   datetime from_server = (StringLen(a) > 0) ? StringToTime(a) : (datetime)86400;
   datetime to_server = (StringLen(b) > 0) ? StringToTime(b) : TimeTradeServer() + 86400;
   int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   string names[];
   int n = StringSplit(InpTimeframes, ',', names);
   for(int i = 0; i < n; i++)
     {
      string tf_name = names[i];
      StringTrimLeft(tf_name);
      StringTrimRight(tf_name);
      StringToUpper(tf_name);
      ENUM_TIMEFRAMES tf = TimeframeOf(tf_name);
      if(tf == PERIOD_CURRENT)
        {
         Print("ExportBars: unknown timeframe ", tf_name);
         continue;
        }
      CBarCtx x;
      if(!NkLoadHistory(symbol, tf, from_server, to_server, clock, x))
        {
         Print("ExportBars: no bars for ", symbol, " ", tf_name, " (error ", GetLastError(), "). Open its chart and "
               "scroll back, or raise Tools > Options > Charts > Max bars in chart.");
         continue;
        }
      string file = NK_DUMP_DIR + symbol + "-" + tf_name + "-bars.csv";
      if(NkWriteBarsCsv(file, 0, x, digits))
         Print("ExportBars: ", x.n, " bars of ", symbol, " ", tf_name, " from ", TimeToString(x.t[0]), " to ",
               TimeToString(x.t[x.n - 1]), " UTC written to MQL5\\Files\\", file);
      else
         Print("ExportBars: cannot write ", file, " (error ", GetLastError(), ")");
     }
   Alert("ExportBars: done (see the Experts log)");
  }
