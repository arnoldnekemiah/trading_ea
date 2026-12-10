//+------------------------------------------------------------------+
//| ClockCheck.mq5: the terminal's clocks side by side, to tell which|
//| of them is off when the EA reads an unexpected server offset     |
//| (it reads TimeTradeServer() - TimeGMT(), Clock.mqh). Reads only: |
//| no trading function. Run in the lab terminal:                    |
//|   scripts/lab_terminal.sh script ClockCheck                      |
//| Result: MQL5/Files/NekeClock/result.txt                          |
//+------------------------------------------------------------------+
#property copyright "Neketrader"
#property strict

input string InpSymbol = "XAUUSDm";   // a symbol whose last quote is read

string Stamp(const datetime t)
  {
   return(TimeToString(t, TIME_DATE | TIME_SECONDS) + StringFormat(" (%I64d)", (long)t));
  }

void OnStart()
  {
   SymbolSelect(InpSymbol, true);
   Sleep(3000);                              // let a quote arrive
   MqlTick tick;
   bool have = SymbolInfoTick(InpSymbol, tick);
   datetime local = TimeLocal();
   datetime gmt = TimeGMT();
   datetime srv = TimeTradeServer();
   datetime cur = TimeCurrent();
   string out = "";
   out += "TimeLocal       " + Stamp(local) + "\r\n";
   out += "TimeGMT         " + Stamp(gmt) + "\r\n";
   out += "TimeTradeServer " + Stamp(srv) + "\r\n";
   out += "TimeCurrent     " + Stamp(cur) + "  (the last quote of any symbol)\r\n";
   out += "last tick " + InpSymbol + " " + (have ? Stamp(tick.time) : "none") + "\r\n";
   out += StringFormat("TimeGMTOffset %d s, TimeDaylightSavings %d s\r\n", TimeGMTOffset(), TimeDaylightSavings());
   out += StringFormat("server - GMT %+.2f h (what the EA reads); local - GMT %+.2f h; server - local %+.2f h\r\n",
                       ((long)srv - (long)gmt) / 3600.0, ((long)local - (long)gmt) / 3600.0,
                       ((long)srv - (long)local) / 3600.0);
   out += "account server " + AccountInfoString(ACCOUNT_SERVER) + "\r\n";
   FolderCreate("NekeClock");
   int h = FileOpen("NekeClock\\result.txt", FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h != INVALID_HANDLE)
     {
      FileWriteString(h, out);
      FileClose(h);
     }
   Print(out);
  }
