//+------------------------------------------------------------------+
//| Engine.mqh: what every signal engine provides (PRD 7.2).         |
//| An engine is pure: the same bars and quote give the same answer, |
//| live, in the Strategy Tester and in DecisionDump.                |
//+------------------------------------------------------------------+
#ifndef NEKE_ENGINE_MQH
#define NEKE_ENGINE_MQH

#include "..\Types.mqh"
#include "..\Clock.mqh"
#include "..\Bars.mqh"
#include "..\Indicators.mqh"

class CNkEngine
  {
public:
   string            name;        // "range_breakout_london"; used in journals and file names
   string            label;       // shown on the panel
   string            code;        // short, used in signal ids
   ENUM_NK_ENGINE_KIND kind;
   long              magic;
   ENUM_TIMEFRAMES   tf;
   int               atr_period;
   int               trades_per_day; // its own count per pair per day, apart from the other engines; 0 = shared
   NkManagement      mgmt;

                     CNkEngine(void)
     {
      name = "";
      label = "";
      code = "";
      kind = NK_ENGINE_RANGE_BREAKOUT;
      magic = 0;
      tf = PERIOD_M15;
      atr_period = 14;
      trades_per_day = 0;
      NkManagementOff(mgmt);
     }
   virtual          ~CNkEngine(void) {}

   //--- how many closed bars a live decision reads
   virtual int       HistoryBars(void) const { return(600); }
   //--- cheap pre-check: is the bar that opened at `bar_open_utc` inside the engine's entry hours
   virtual bool      Wants(const datetime bar_open_utc) const { return(true); }
   //--- compute the indicators for the bars
   virtual void      Prepare(CBarCtx &x) const {}
   //--- the decision for closed bar i, reading only bars <= i (EA-FR-11, EA-NFR-3)
   virtual void      Evaluate(const CBarCtx &x, const int i, const NkTick &tick, const NkSpec &spec,
                              NkDecision &d) const
     {
      NkDecisionNone(d, "engine not implemented");
     }
   //--- PRD 16 B55: an engine whose rule closes its own trades on a closed bar of its timeframe (E7, E8). The EA
   //    asks it for every open trade of the pair, real or paper, on each new closed bar it evaluates, before it
   //    looks for an entry. The other engines have none
   virtual bool      HasRuleExits(void) const { return(false); }
   //--- ... the answer for one trade of its own on closed bar i: true = out now, and `why` says why
   virtual bool      ExitNow(const CBarCtx &x, const int i, const int side, const datetime open_utc, string &why) const
     {
      why = "";
      return(false);
     }
   //--- "" when the settings are consistent, else a message that names the input (EA-FR-48)
   virtual string    Validate(void) const { return(""); }
   //--- the settings as JSON with the reference project's parameter names (DecisionDump, parity)
   virtual string    ParamsJson(void) const { return("{}"); }
   //--- the reference project's strategy name
   virtual string    ReferenceName(void) const { return(""); }

   int               MinHistory(void) const { return(MathMax(3 * atr_period, 30)); }
  };

//--- JSON helpers for ParamsJson
string NkJsonNum(const double v, const bool off_is_null = false)
  {
   if(off_is_null && !(v > 0))
      return("null");
   return(NkNum(v, 8));
  }

string NkJsonBool(const bool v)
  {
   return(v ? "true" : "false");
  }

string NkJsonTz(const ENUM_NK_TZ tz)
  {
   if(tz == NK_TZ_LONDON)
      return("\"Europe/London\"");
   if(tz == NK_TZ_NEWYORK)
      return("\"America/New_York\"");
   return("null");
  }

string NkJsonHtf(const ENUM_NK_HTF h)
  {
   if(h == NK_HTF_H1)
      return("\"h1\"");
   if(h == NK_HTF_H4)
      return("\"h4\"");
   return("\"none\"");
  }

string NkJsonManagement(const NkManagement &m)
  {
   return(StringFormat("{\"breakeven_at_r\":%s,\"trail_atr_mult\":%s,\"trail_after_r\":%s,\"partial_tp_r\":%s,"
                       "\"partial_fraction\":%s,\"stale_after_bars\":%s,\"stale_min_r\":%s,\"min_step_r\":%s}",
                       NkJsonNum(m.breakeven_at_r, true), NkJsonNum(m.trail_atr_mult, true),
                       NkJsonNum(m.trail_after_r, true), NkJsonNum(m.partial_tp_r, true),
                       NkJsonNum(m.partial_fraction), (m.stale_after_bars > 0 ? IntegerToString(m.stale_after_bars) : "null"),
                       NkJsonNum(m.stale_min_r), NkJsonNum(m.min_step_r, true)));
  }

#endif // NEKE_ENGINE_MQH
