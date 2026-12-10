//+------------------------------------------------------------------+
//| TestParity.mqh: the engines against the reference, bar by bar,   |
//| on recorded Exness gold bars (PRD 9.1, Phases 2 and 6).          |
//| Reads MQL5/Files/NekeTest/parity/ (written by                    |
//| `python -m tools.fixtures mql5`; copy or link mql5/Files/NekeTest|
//| into the terminal's MQL5/Files): the bars and what the reference |
//| decided on each of them with the presets of PRD 7.2.             |
//| Pass: identical signal / no-signal on every bar, entry, SL and   |
//| TP within one point, the same time exit, the same kind of reason.|
//| The engines are built from the default inputs (the presets).     |
//+------------------------------------------------------------------+
#ifndef NEKE_TEST_PARITY_MQH
#define NEKE_TEST_PARITY_MQH

#include <Neke\EngineInputs.mqh>
#include <Neke\Dump.mqh>
#include "TestKit.mqh"

#define NK_PARITY_DIR "NekeTest\\parity\\"

//--- the kind of a reason: the text before " (" or ":"; a signal's reason is "signal"
string NkReasonKind(const string reason)
  {
   string s = reason;
   int at = StringFind(s, " (");
   if(at >= 0)
      s = StringSubstr(s, 0, at);
   at = StringFind(s, ":");
   if(at >= 0)
      s = StringSubstr(s, 0, at);
   StringTrimLeft(s);
   StringTrimRight(s);
   return(s);
  }

//--- where a fixture file is: the terminal's MQL5/Files (0) or the common Files folder (FILE_COMMON)
int NkOpenFixtureFlags(const string name)
  {
   int flags = 0;
   int h = NkOpenFixture(name, flags);
   if(h != INVALID_HANDLE)
      FileClose(h);
   return(flags);
  }

int NkOpenFixture(const string name, int &flags)
  {
   flags = 0;
   int h = FileOpen(NK_PARITY_DIR + name, FILE_READ | FILE_TXT | FILE_ANSI | FILE_SHARE_READ);
   if(h == INVALID_HANDLE)
     {
      flags = FILE_COMMON;
      h = FileOpen(NK_PARITY_DIR + name, FILE_READ | FILE_TXT | FILE_ANSI | FILE_SHARE_READ | FILE_COMMON);
     }
   return(h);
  }

//--- `min_rows`, `min_months`: what the fixture must cover (E7 and E8 are checked on the bars they look at only)
void NkParityOne(CNkTestKit &t, CNkEngine *engine, const string base, const int min_rows = 20000,
                 const double min_months = 12.0)
  {
   string tf_name = NkTfName(engine.tf);
   string bars_file = base + "-" + tf_name + "-bars.csv";
   string expected_file = engine.name + "-" + base + "-expected.csv";
   string who = engine.name + " " + base;
   int flags = 0;
   int probe = NkOpenFixture(bars_file, flags);
   if(probe == INVALID_HANDLE)
     {
      t.Check(false, who + ": fixture files", "MQL5\\Files\\" + NK_PARITY_DIR + bars_file + " not found: run "
              "`python -m tools.fixtures mql5` and copy mql5/Files/NekeTest into the terminal's MQL5/Files");
      return;
     }
   FileClose(probe);
   CBarCtx x;
   if(!NkLoadBarsCsv(NK_PARITY_DIR + bars_file, flags, PeriodSeconds(engine.tf), x))
     {
      t.Check(false, who + ": bars", "could not read " + bars_file);
      return;
     }
   NkSpec spec;
   spec.name = base;
   spec.base = base;
   if(!NkRecordedSpec(base, spec.digits, spec.point))
     {
      t.Check(false, who + ": specification", "no recorded digits and point for " + base);
      return;
     }
   spec.tick_size = spec.point;
   spec.tick_value = 1.0;
   spec.crypto = NkIsCryptoBase(base);
   spec.index = NkIsIndexBase(base);
   spec.vol_min = 0.01;
   spec.vol_max = 200.0;
   spec.vol_step = 0.01;
   spec.ok = true;
   x.point = spec.point;
   engine.Prepare(x);
   int h = NkOpenFixture(expected_file, flags);
   if(h == INVALID_HANDLE)
     {
      t.Check(false, who + ": expected decisions", expected_file + " not found");
      return;
     }
   int rows = 0, signals = 0, signal_diffs = 0, price_diffs = 0, reason_diffs = 0, missing = 0;
   datetime first = 0, last = 0;
   NkDecision d;
   NkTick tick;
   while(!FileIsEnding(h))
     {
      string line = FileReadString(h);
      if(StringLen(line) < 3)
         continue;
      //--- time_utc,signal,side,entry,sl,tp,expires_utc,reason (the reason may hold commas, in quotes)
      string cols[8];
      int start = 0;
      for(int k = 0; k < 7; k++)
        {
         int comma = StringFind(line, ",", start);
         if(comma < 0)
           {
            start = -1;
            break;
           }
         cols[k] = StringSubstr(line, start, comma - start);
         start = comma + 1;
        }
      if(start < 0)
         continue;
      cols[7] = StringSubstr(line, start);
      StringReplace(cols[7], "\"", "");
      datetime when = (datetime)StringToInteger(cols[0]);
      if(when <= 0)
         continue;                                 // the header
      rows++;
      if(first == 0)
         first = when;
      last = when;
      int i = x.LowerBound(when);
      if(i >= x.n || x.t[i] != when)
        {
         missing++;
         continue;
        }
      NkBarTick(x, i, spec, tick);
      engine.Evaluate(x, i, tick, spec, d);
      bool want_signal = (cols[1] == "1");
      if(want_signal)
         signals++;
      string at = who + " at " + cols[0];
      if(want_signal != d.has_signal)
        {
         signal_diffs++;
         t.Check(false, at + ": signal", "reference '" + cols[7] + "', EA '" + d.reason + "'");
         continue;
        }
      if(want_signal)
        {
         bool same = (NkSideName(d.signal.side) == cols[2]
                      && MathAbs(d.signal.entry - StringToDouble(cols[3])) <= spec.point * 1.000001
                      && MathAbs(d.signal.sl - StringToDouble(cols[4])) <= spec.point * 1.000001
                      && MathAbs(d.signal.tp - StringToDouble(cols[5])) <= spec.point * 1.000001
                      && (long)d.signal.expires == StringToInteger(cols[6]));
         if(!same)
           {
            price_diffs++;
            t.Check(false, at + ": levels", StringFormat("reference %s %s %s %s exit %s, EA %s %s %s %s exit %I64d", cols[2],
                    cols[3], cols[4], cols[5], cols[6], NkSideName(d.signal.side), DoubleToString(d.signal.entry, 3),
                    DoubleToString(d.signal.sl, 3), DoubleToString(d.signal.tp, 3), (long)d.signal.expires));
           }
        }
      else
         if(NkReasonKind(cols[7]) != NkReasonKind(d.reason))
           {
            reason_diffs++;
            t.Check(false, at + ": reason", "reference '" + cols[7] + "', EA '" + d.reason + "'");
           }
     }
   FileClose(h);
   double months = (double)(last - first) / 86400.0 / 30.4;
   string summary = StringFormat("%d bars over %.1f months, %d signals, differences: signal %d, levels %d, reason %d, "
                                 "missing bars %d", rows, months, signals, signal_diffs, price_diffs, reason_diffs, missing);
   Print("Neke tests: parity ", who, ": ", summary);
   t.Check(rows > min_rows && months >= min_months, who + StringFormat(": at least %.0f months of bars", min_months),
           summary);
   t.Check(signals > 3, who + ": the period holds signals", summary);
   t.Check(signal_diffs == 0 && price_diffs == 0 && reason_diffs == 0 && missing == 0,
           who + ": identical decisions on every bar", summary);
  }

//--- PRD 16 B55: an engine's rule exits against the mirror's, bar for bar: would a buy, and a sell, be out here
void NkParityExits(CNkTestKit &t, CNkEngine *engine, const string base)
  {
   string who = engine.name + " " + base + " exits";
   int flags = 0;
   CBarCtx x;
   if(!NkLoadBarsCsv(NK_PARITY_DIR + base + "-" + NkTfName(engine.tf) + "-bars.csv", (NkOpenFixtureFlags(
                        base + "-" + NkTfName(engine.tf) + "-bars.csv")), PeriodSeconds(engine.tf), x))
     {
      t.Check(false, who + ": bars", "could not read the bars");
      return;
     }
   int digits = 0;
   double point = 0.0;
   NkRecordedSpec(base, digits, point);
   x.point = point;
   engine.Prepare(x);
   int h = NkOpenFixture(engine.name + "-" + base + "-exits.csv", flags);
   if(h == INVALID_HANDLE)
     {
      t.Check(false, who + ": expected exits", engine.name + "-" + base + "-exits.csv not found");
      return;
     }
   int rows = 0, buys = 0, sells = 0, diffs = 0, missing = 0;
   string why;
   while(!FileIsEnding(h))
     {
      string cols[];
      if(StringSplit(FileReadString(h), ',', cols) != 3)
         continue;
      datetime when = (datetime)StringToInteger(cols[0]);
      if(when <= 0)
         continue;
      rows++;
      int i = x.LowerBound(when);
      if(i >= x.n || x.t[i] != when)
        {
         missing++;
         continue;
        }
      bool buy = engine.ExitNow(x, i, NK_BUY, 0, why);
      bool sell = engine.ExitNow(x, i, NK_SELL, 0, why);
      buys += buy ? 1 : 0;
      sells += sell ? 1 : 0;
      if(buy != (cols[1] == "1") || sell != (cols[2] == "1"))
        {
         diffs++;
         if(diffs <= 5)
            t.Check(false, who + " at " + cols[0], StringFormat("mirror %s/%s, EA %d/%d", cols[1], cols[2], buy, sell));
        }
     }
   FileClose(h);
   string summary = StringFormat("%d bars, buy exits %d, sell exits %d, differences %d, missing bars %d", rows, buys,
                                 sells, diffs, missing);
   Print("Neke tests: parity ", who, ": ", summary);
   t.Check(rows > 1000 && buys > 100 && diffs == 0 && missing == 0, who + ": identical on every bar", summary);
  }

void NkTestParity(CNkTestKit &t)
  {
   t.Begin("parity");
   //--- the gold presets of PRD 7.2 (the engines' own inputs)
   CNkRangeBreakout *london = NkMakeE1L();
   CNkRangeBreakout *us = NkMakeE1U();
   CNkOrderBlock *ob = NkMakeE2();
   NkParityOne(t, london, "XAUUSD");
   NkParityOne(t, us, "XAUUSD");
   NkParityOne(t, ob, "XAUUSD");
   delete london;
   delete us;
   delete ob;
   //--- every built-in pair setting (PairSettings.mqh)
   for(int k = 0; k < NK_PAIR_SETTINGS_COUNT; k++)
     {
      bool builtin = false;
      CNkEngine *e = NkMakePairEngine(NK_PAIR_SLOT[k], NK_PAIR_BASE[k], builtin);
      t.Check(e != NULL && builtin, NK_PAIR_SLOT[k] + " " + NK_PAIR_BASE[k] + ": built-in settings exist");
      if(e == NULL)
         continue;
      NkParityOne(t, e, NK_PAIR_BASE[k]);
      delete e;
     }
   //--- E6, the overlap scalper: against the Python mirror's decisions (PRD 16 B34-B36)
   CNkOverlapScalper *scalper = NkMakeE6();
   NkParityOne(t, scalper, "XAUUSD");
   NkParityOne(t, scalper, "BTCUSD");   // BTCUSD's bars include weekends: the weekday rule is checked here
   delete scalper;
   //--- E7 and E8, on the broker's own index bars: against the Python mirror's decisions and rule exits (B55)
   CNkNoiseArea *noise = NkMakeE7();
   NkParityOne(t, noise, "USTEC", 1000, 4.0);
   NkParityExits(t, noise, "USTEC");
   delete noise;
   CNkIndexDip *dip = NkMakeE8();
   NkParityOne(t, dip, "USTEC", 1000, 60.0);
   NkParityExits(t, dip, "USTEC");
   NkParityOne(t, dip, "US500", 1000, 60.0);
   NkParityExits(t, dip, "US500");
   delete dip;
   t.End();
  }

#endif // NEKE_TEST_PARITY_MQH
