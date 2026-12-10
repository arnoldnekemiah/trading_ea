//+------------------------------------------------------------------+
//| ExportBars.mq5: write a symbol's closed bars to CSV (PRD 9.1,    |
//| Phase 1): time_utc (Unix seconds), open, high, low, close,       |
//| spread (points). Bid prices, UTC open times.                     |
//| It first waits for the server's own history of the symbol, as    |
//| far back as was asked (a script may run before the terminal has  |
//| downloaded it), and writes beside the bars what the terminal     |
//| says of the symbol: <symbol>-spec.csv (PRD 16 B53).              |
//| It only reads bars and writes files under                        |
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
input int             InpWaitSeconds       = 900;           // WaitSeconds: how long to wait for the server's history to download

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

//--- Download the symbol's history back to `start` (or to the first bar the server has), as the MQL5 reference
//    does it ("Organizing Data Access", CheckLoadHistory): each CopyTime beyond the bars already built makes the
//    terminal fetch the next part. Returns the first bar the terminal then has (0 = none), and the server's.
datetime EnsureHistory(const string symbol, const ENUM_TIMEFRAMES tf, datetime start, const int wait_s,
                       datetime &first_server)
  {
   datetime first = 0;
   datetime times[100];
   first_server = 0;
   uint began = GetTickCount();
   while(!SeriesInfoInteger(symbol, PERIOD_M1, SERIES_SERVER_FIRSTDATE, first_server) && !IsStopped()
         && (GetTickCount() - began) / 1000 < (uint)wait_s)
      Sleep(50);
   if(first_server > 0 && start < first_server)
      start = first_server;
   long max_bars = TerminalInfoInteger(TERMINAL_MAXBARS);
   int fails = 0;
   while(!IsStopped() && (GetTickCount() - began) / 1000 < (uint)wait_s)
     {
      if(!SeriesInfoInteger(symbol, tf, SERIES_SYNCHRONIZED))
        {
         Sleep(50);
         continue;
        }
      int bars = Bars(symbol, tf);
      SeriesInfoInteger(symbol, tf, SERIES_FIRSTDATE, first);
      if(bars > 0 && first > 0 && first <= start + 86400)
         break;                          // everything asked for is here
      if(bars >= max_bars)
         break;                          // the terminal keeps no more (Tools > Options > Charts > Max bars)
      int copied = CopyTime(symbol, tf, bars, 100, times);
      if(copied > 0)
         fails = 0;
      else
        {
         fails++;
         if(fails >= 400)
            break;                       // the server has no more to give
         Sleep(50);
        }
     }
   SeriesInfoInteger(symbol, tf, SERIES_FIRSTDATE, first);
   return(first);
  }

//--- what the terminal says of the symbol, one "key,value" a line: read by tools/research/store.py
bool WriteSpec(const string symbol, const string lines)
  {
   int h = FileOpen(NK_DUMP_DIR + symbol + "-spec.csv", FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE)
      return(false);
   string s = "key,value\r\n";
   s += "symbol," + symbol + "\r\n";
   s += "description," + SymbolInfoString(symbol, SYMBOL_DESCRIPTION) + "\r\n";
   s += "path," + SymbolInfoString(symbol, SYMBOL_PATH) + "\r\n";
   s += "currency_profit," + SymbolInfoString(symbol, SYMBOL_CURRENCY_PROFIT) + "\r\n";
   s += "currency_margin," + SymbolInfoString(symbol, SYMBOL_CURRENCY_MARGIN) + "\r\n";
   s += "digits," + IntegerToString(SymbolInfoInteger(symbol, SYMBOL_DIGITS)) + "\r\n";
   s += "point," + DoubleToString(SymbolInfoDouble(symbol, SYMBOL_POINT), 10) + "\r\n";
   s += "tick_size," + DoubleToString(SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE), 10) + "\r\n";
   s += "tick_value," + DoubleToString(SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE), 10) + "\r\n";
   s += "contract_size," + DoubleToString(SymbolInfoDouble(symbol, SYMBOL_TRADE_CONTRACT_SIZE), 8) + "\r\n";
   s += "volume_min," + DoubleToString(SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN), 8) + "\r\n";
   s += "volume_step," + DoubleToString(SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP), 8) + "\r\n";
   s += "volume_max," + DoubleToString(SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX), 8) + "\r\n";
   s += "stops_level," + IntegerToString(SymbolInfoInteger(symbol, SYMBOL_TRADE_STOPS_LEVEL)) + "\r\n";
   s += "spread_now," + IntegerToString(SymbolInfoInteger(symbol, SYMBOL_SPREAD)) + "\r\n";
   s += "swap_mode," + IntegerToString(SymbolInfoInteger(symbol, SYMBOL_SWAP_MODE)) + "\r\n";
   s += "swap_long," + DoubleToString(SymbolInfoDouble(symbol, SYMBOL_SWAP_LONG), 8) + "\r\n";
   s += "swap_short," + DoubleToString(SymbolInfoDouble(symbol, SYMBOL_SWAP_SHORT), 8) + "\r\n";
   s += "swap_rollover3days," + IntegerToString(SymbolInfoInteger(symbol, SYMBOL_SWAP_ROLLOVER3DAYS)) + "\r\n";
   s += "margin_initial," + DoubleToString(SymbolInfoDouble(symbol, SYMBOL_MARGIN_INITIAL), 8) + "\r\n";
   s += "trade_mode," + IntegerToString(SymbolInfoInteger(symbol, SYMBOL_TRADE_MODE)) + "\r\n";
   s += "account_leverage," + IntegerToString(AccountInfoInteger(ACCOUNT_LEVERAGE)) + "\r\n";
   s += "server," + AccountInfoString(ACCOUNT_SERVER) + "\r\n";
   FileWriteString(h, s + lines);
   FileClose(h);
   return(true);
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
   //--- the offset the times are written with goes into the specification, for the reader to check: an offset
   //    read from the terminal as a script starts can be wrong (2026-12-09: +1 hour on a UTC server)
   string spec_lines = "utc_offset_from," + (InpServerUtcOffsetHours > 24 ? "terminal" : "input") + "\r\n";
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
      //--- the server's history first, as far back as asked: the terminal may hold only the newest part
      datetime first_server = 0;
      datetime first_have = EnsureHistory(symbol, tf, from_server, InpWaitSeconds, first_server);
      spec_lines += "first_server_" + tf_name + "," + IntegerToString((long)first_server) + "\r\n";
      spec_lines += "first_terminal_" + tf_name + "," + IntegerToString((long)first_have) + "\r\n";
      Print("ExportBars: ", symbol, " ", tf_name, ": the server's history starts ", TimeToString(first_server),
            ", the terminal now has it from ", TimeToString(first_have), " (server time), ", Bars(symbol, tf), " bars");
      CBarCtx x;
      if(!NkLoadHistory(symbol, tf, from_server, to_server, clock, x))
        {
         Print("ExportBars: no bars for ", symbol, " ", tf_name, " (error ", GetLastError(), "). Open its chart and "
               "scroll back, or raise Tools > Options > Charts > Max bars in chart.");
         continue;
        }
      string file = NK_DUMP_DIR + symbol + "-" + tf_name + "-bars.csv";
      if(NkWriteBarsCsv(file, 0, x, digits))
        {
         Print("ExportBars: ", x.n, " bars of ", symbol, " ", tf_name, " from ", TimeToString(x.t[0]), " to ",
               TimeToString(x.t[x.n - 1]), " UTC written to MQL5\\Files\\", file);
         spec_lines += "bars_" + tf_name + "," + IntegerToString(x.n) + "\r\n";
         spec_lines += "first_utc_" + tf_name + "," + IntegerToString((long)x.t[0]) + "\r\n";
         spec_lines += "last_utc_" + tf_name + "," + IntegerToString((long)x.t[x.n - 1]) + "\r\n";
         spec_lines += "utc_offset_first_s_" + tf_name + "," + IntegerToString(clock.OffsetAtUtc(x.t[0])) + "\r\n";
         spec_lines += "utc_offset_s_" + tf_name + "," + IntegerToString(clock.OffsetAtUtc(x.t[x.n - 1])) + "\r\n";
        }
      else
         Print("ExportBars: cannot write ", file, " (error ", GetLastError(), ")");
     }
   if(!WriteSpec(symbol, spec_lines))
      Print("ExportBars: cannot write the specification of ", symbol, " (error ", GetLastError(), ")");
   Alert("ExportBars: done (see the Experts log)");
  }
