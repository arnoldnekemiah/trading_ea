//+------------------------------------------------------------------+
//| DecisionDump.mq5: what each engine decides on every closed bar   |
//| of a period (PRD 9.1), for the parity check against the          |
//| reference: python -m tools.parity.compare <folder>.              |
//| Bars come from the terminal's history, or from recorded CSV      |
//| files in MQL5/Files/NekeTest/parity/ (BarsFromFixtures).         |
//| The engines use the inputs below: the same inputs as the EA.     |
//| It only reads bars and writes files under MQL5/Files/Neke/dump/. |
//| No trading function is called.                                   |
//+------------------------------------------------------------------+
#property copyright "Neketrader"
#property strict
#property script_show_inputs

#include <Neke\EngineInputs.mqh>
#include <Neke\Dump.mqh>

input group "DecisionDump"
input bool            InpAllEngines        = true;          // AllEngines: dump every engine (false = only those with Enable on)
input bool            InpBarsFromFixtures  = false;         // BarsFromFixtures: read NekeTest\parity\XAUUSD-<TF>-bars.csv instead of history
input string          InpSymbolMap         = "";            // SymbolMap: broker names, e.g. XAUUSD=XAUUSDm (empty = find by itself)
input string          InpFrom              = "";            // From: first day, UTC, YYYY.MM.DD (empty = all bars)
input string          InpTo                = "";            // To: day after the last, UTC (empty = now)
input double          InpServerUtcOffsetHours = 99;         // ServerUtcOffsetHours: server time minus UTC (99 = read it from the terminal)
input ENUM_NK_DST     InpServerDst         = NK_DST_NONE;   // ServerDst: the server's daylight-saving rule over the period

void OnStart()
  {
   CNkClock clock;
   if(InpServerUtcOffsetHours > 24)
      clock.SetLive();
   else
      clock.SetFixed(InpServerUtcOffsetHours, InpServerDst);
   string a = InpFrom, b = InpTo;
   StringReplace(a, "-", ".");
   StringReplace(b, "-", ".");
   datetime from_utc = (StringLen(a) > 0) ? StringToTime(a) : 0;
   datetime to_utc = (StringLen(b) > 0) ? StringToTime(b) : clock.NowUtc() + 86400;
   CNkEngine *engines[];
   string symbol_lists[];
   int n = NkBuildEngines(!InpAllEngines, engines, symbol_lists);
   int done = 0;
   for(int i = 0; i < n; i++)
     {
      string bases[];
      int m = NkSplitSymbols(symbol_lists[i], bases);
      for(int s = 0; s < m; s++)
        {
         CBarCtx x;
         NkSpec spec;
         string tf_name = NkTfName(engines[i].tf);
         bool builtin = false;
         CNkEngine *impl = NkMakePairEngine(engines[i].code, bases[s], builtin);
         string problem = (impl == NULL) ? "cannot be built" : impl.Validate();
         if(StringLen(problem) > 0)
           {
            Print("DecisionDump: ", engines[i].label, " ", bases[s], ": ", problem);
            if(impl != NULL)
               delete impl;
            continue;
           }
         if(InpBarsFromFixtures)
           {
            string file = "NekeTest\\parity\\" + bases[s] + "-" + tf_name + "-bars.csv";
            if(!NkLoadBarsCsv(file, 0, PeriodSeconds(impl.tf), x) && !NkLoadBarsCsv(file, FILE_COMMON, PeriodSeconds(impl.tf), x))
              {
               Print("DecisionDump: MQL5\\Files\\", file, " not found");
               delete impl;
               continue;
              }
            //--- recorded bars: the digits and point they were recorded with
            spec.name = bases[s];
            spec.base = bases[s];
            if(!NkRecordedSpec(bases[s], spec.digits, spec.point))
              {
               Print("DecisionDump: no recorded specification for ", bases[s]);
               delete impl;
               continue;
              }
            spec.tick_size = spec.point;
            spec.tick_value = 1.0;
            spec.vol_min = 0.01;
            spec.vol_max = 100.0;
            spec.vol_step = 0.01;
            spec.crypto = NkIsCryptoBase(bases[s]);
            spec.index = NkIsIndexBase(bases[s]);
            spec.ok = true;
           }
         else
           {
            string name = NkResolveSymbol(bases[s], InpSymbolMap);
            if(StringLen(name) == 0 || !NkReadSpec(name, bases[s], spec))
              {
               Print("DecisionDump: symbol ", bases[s], " not found at this broker (set SymbolMap)");
               delete impl;
               continue;
              }
            int tf_s = PeriodSeconds(impl.tf);
            datetime load_from = (from_utc > 0) ? from_utc - (datetime)impl.HistoryBars() * tf_s * 2 : 0;
            datetime server_from = (load_from > 0) ? clock.UtcToServer(load_from) : (datetime)86400;
            if(!NkLoadHistory(name, impl.tf, server_from, clock.UtcToServer(to_utc), clock, x))
              {
               Print("DecisionDump: no bars for ", name, " ", tf_name, " (error ", GetLastError(), ")");
               delete impl;
               continue;
              }
           }
         string summary;
         if(NkDumpEngine(impl, spec, x, from_utc, to_utc, engines[i].name + "-" + bases[s], 0, summary))
            done++;
         Print("DecisionDump: ", summary, (builtin ? " (built-in pair settings)" : ""));
         delete impl;
        }
     }
   for(int i = 0; i < n; i++)
      delete engines[i];
   Alert("DecisionDump: ", done, " dump(s) written to MQL5\\Files\\", NK_DUMP_DIR, " (see the Experts log)");
  }
