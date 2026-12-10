//+------------------------------------------------------------------+
//| Dump.mqh: DecisionDump and bar export (PRD 9.1).                 |
//| For every closed bar of a period it writes what the engine       |
//| decided, with the quote a bar's close stands for (bid = close,   |
//| ask = close + the bar's spread). The Python parity harness runs  |
//| the reference engine on the same bars and compares.              |
//| Bars come from the terminal's history or from a CSV file, so the |
//| check can run on recorded bars on any terminal.                  |
//| Files (MQL5/Files/Neke/dump/, or the common folder):             |
//|   <name>-bars.csv        time_utc,open,high,low,close,spread     |
//|   <name>-decisions.csv   one row per bar                         |
//|   <name>-indicators.csv  ATR, EMA, swings, ... per bar           |
//|   <name>-params.json     the settings, in the reference's names  |
//| Reading bars and writing files only: no trading function is      |
//| called from this file.                                           |
//+------------------------------------------------------------------+
#ifndef NEKE_DUMP_MQH
#define NEKE_DUMP_MQH

#include "Types.mqh"
#include "Clock.mqh"
#include "Bars.mqh"
#include "Symbols.mqh"
#include "Engines\Engine.mqh"

#define NK_DUMP_DIR "Neke\\dump\\"

string NkDumpNum(const double v, const int digits = 10)
  {
   if(NkIsNA(v))
      return("");
   return(DoubleToString(v, digits));
  }

//--- "time_utc,open,high,low,close,spread[,tick_volume]" rows (time as Unix seconds or "YYYY.MM.DD HH:MM") -> bars
bool NkLoadBarsCsv(const string file_name, const int flags, const int tf_seconds, CBarCtx &x)
  {
   int h = FileOpen(file_name, FILE_READ | FILE_TXT | FILE_ANSI | FILE_SHARE_READ | flags);
   if(h == INVALID_HANDLE)
      return(false);
   int n = 0;
   x.tf_s = tf_seconds;
   x.Resize(0);
   while(!FileIsEnding(h))
     {
      string line = FileReadString(h);
      if(StringLen(line) < 5)
         continue;
      string cols[];
      if(StringSplit(line, ',', cols) < 6)
         continue;
      datetime t = 0;
      if(StringFind(cols[0], ".") >= 0 || StringFind(cols[0], "-") >= 0)
        {
         string s = cols[0];
         StringReplace(s, "-", ".");
         t = StringToTime(s);
        }
      else
         t = (datetime)StringToInteger(cols[0]);
      if(t <= 0)
         continue;                               // the header
      if(n >= ArraySize(x.t))
        {
         int room = n + 65536;
         ArrayResize(x.t, room);
         ArrayResize(x.o, room);
         ArrayResize(x.h, room);
         ArrayResize(x.l, room);
         ArrayResize(x.c, room);
         ArrayResize(x.spread, room);
         ArrayResize(x.v, room);
        }
      x.t[n] = t;
      x.o[n] = StringToDouble(cols[1]);
      x.h[n] = StringToDouble(cols[2]);
      x.l[n] = StringToDouble(cols[3]);
      x.c[n] = StringToDouble(cols[4]);
      x.spread[n] = (int)StringToInteger(cols[5]);
      x.v[n] = (ArraySize(cols) > 6) ? StringToDouble(cols[6]) : 1.0;
      n++;
     }
   FileClose(h);
   x.Resize(n);
   return(n > 0);
  }

bool NkWriteBarsCsv(const string file_name, const int flags, const CBarCtx &x, const int digits)
  {
   int h = FileOpen(file_name, FILE_WRITE | FILE_TXT | FILE_ANSI | flags);
   if(h == INVALID_HANDLE)
      return(false);
   FileWriteString(h, "time_utc,open,high,low,close,spread,tick_volume\r\n");
   for(int i = 0; i < x.n; i++)
      FileWriteString(h, IntegerToString((long)x.t[i]) + "," + DoubleToString(x.o[i], digits) + ","
                      + DoubleToString(x.h[i], digits) + "," + DoubleToString(x.l[i], digits) + ","
                      + DoubleToString(x.c[i], digits) + "," + IntegerToString(x.spread[i]) + ","
                      + DoubleToString(x.v[i], 0) + "\r\n");
   FileClose(h);
   return(true);
  }

//--- every closed bar of a symbol and timeframe with a server open time in [from_server, to_server)
bool NkLoadHistory(const string symbol, const ENUM_TIMEFRAMES tf, const datetime from_server,
                   const datetime to_server, const CNkClock &clock, CBarCtx &x)
  {
   //--- ask for the history first: a script may run before the terminal has loaded it
   for(int attempt = 0; attempt < 40; attempt++)
     {
      if(NkLoadBarsRange(symbol, tf, from_server, to_server, clock, x) && x.n > 0)
         return(true);
      Sleep(250);
     }
   return(false);
  }

//--- run one engine over the bars and write the four files. Decisions are written for bars whose UTC open
//    time lies in [from_utc, to_utc); the indicators are computed on all the bars given.
bool NkDumpEngine(const CNkEngine *engine, const NkSpec &spec, CBarCtx &x, const datetime from_utc,
                  const datetime to_utc, const string name, const int flags, string &summary)
  {
   string base_name = NK_DUMP_DIR + name;
   if(!NkWriteBarsCsv(base_name + "-bars.csv", flags, x, spec.digits))
     {
      summary = "cannot write " + base_name + "-bars.csv";
      return(false);
     }
   if(!(x.point > 0))
      x.point = spec.point;
   engine.Prepare(x);
   //--- params
   int hp = FileOpen(base_name + "-params.json", FILE_WRITE | FILE_TXT | FILE_ANSI | flags);
   if(hp == INVALID_HANDLE)
     {
      summary = "cannot write " + base_name + "-params.json";
      return(false);
     }
   FileWriteString(hp, StringFormat("{\"engine\":\"%s\",\"reference\":\"%s\",\"timeframe\":\"%s\",\"tf_seconds\":%d,"
                                    "\"symbol\":\"%s\",\"base\":\"%s\",\"digits\":%d,\"point\":%s,\"bars\":%d,"
                                    "\"from_utc\":%I64d,\"to_utc\":%I64d,\"ea_version\":\"%s\",\"params\":%s}\r\n",
                                    engine.name, engine.ReferenceName(), NkTfName(engine.tf), x.tf_s, spec.name,
                                    spec.base, spec.digits, NkNum(spec.point, 10), x.n, (long)from_utc, (long)to_utc,
                                    NK_VERSION, engine.ParamsJson()));
   FileClose(hp);
   //--- indicators
   int hi = FileOpen(base_name + "-indicators.csv", FILE_WRITE | FILE_TXT | FILE_ANSI | flags);
   if(hi == INVALID_HANDLE)
     {
      summary = "cannot write " + base_name + "-indicators.csv";
      return(false);
     }
   FileWriteString(hi, "time_utc,atr,ema,htf,atr_pct,swing_high,swing_low,impulse\r\n");
   bool has_swings = (ArraySize(x.sh) == x.n);
   bool has_impulse = (ArraySize(x.impulse) == x.n);
   for(int i = 0; i < x.n; i++)
     {
      if(x.t[i] < from_utc || x.t[i] >= to_utc)
         continue;
      string line = IntegerToString((long)x.t[i]) + "," + NkDumpNum(x.atr[i]) + "," + NkDumpNum(x.ema[i]) + ","
                    + NkDumpNum(x.htf[i], 0) + "," + NkDumpNum(x.pct[i]) + ",";
      line += (has_swings ? NkDumpNum(x.sh[i]) : "") + "," + (has_swings ? NkDumpNum(x.sl[i]) : "") + ",";
      line += (has_impulse ? (x.impulse[i] ? "1" : "0") : "");
      FileWriteString(hi, line + "\r\n");
     }
   FileClose(hi);
   //--- decisions
   int hd = FileOpen(base_name + "-decisions.csv", FILE_WRITE | FILE_TXT | FILE_ANSI | flags);
   if(hd == INVALID_HANDLE)
     {
      summary = "cannot write " + base_name + "-decisions.csv";
      return(false);
     }
   FileWriteString(hd, "time_utc,signal,side,entry,sl,tp,expires_utc,reason\r\n");
   int rows = 0, signals = 0;
   NkDecision d;
   NkTick tick;
   for(int i = 0; i < x.n; i++)
     {
      if(x.t[i] < from_utc || x.t[i] >= to_utc)
         continue;
      NkBarTick(x, i, spec, tick);
      engine.Evaluate(x, i, tick, spec, d);
      rows++;
      string line = IntegerToString((long)x.t[i]) + ",";
      if(d.has_signal)
        {
         signals++;
         line += "1," + NkSideName(d.signal.side) + "," + DoubleToString(d.signal.entry, spec.digits) + ","
                 + DoubleToString(d.signal.sl, spec.digits) + "," + DoubleToString(d.signal.tp, spec.digits) + ","
                 + IntegerToString((long)d.signal.expires) + ",";
        }
      else
         line += "0,,,,,,";
      FileWriteString(hd, line + NkCsv(d.reason) + "\r\n");
     }
   FileClose(hd);
   summary = StringFormat("%s: %d bars, %d decisions, %d signals", name, x.n, rows, signals);
   return(true);
  }

#endif // NEKE_DUMP_MQH
