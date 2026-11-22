//+------------------------------------------------------------------+
//| OverlapScalper.mqh: engine E6, the scalper for the London-New    |
//| York overlap (PRD 7.2 E6, section 16 B34-B36), part of the EA    |
//| for everyone since B36, off by default.                          |
//| It has no reference in trading_bot: its                          |
//| twin is the Python mirror (tools/mirror/engines.py               |
//| OverlapScalper), checked against the research class written      |
//| apart from it (tools/research/strategies.py OverlapScalp).       |
//| It has NOT passed the validation gate (PRD 9.3).                 |
//+------------------------------------------------------------------+
#ifndef NEKE_OVERLAP_SCALPER_MQH
#define NEKE_OVERLAP_SCALPER_MQH

#include "Engine.mqh"

struct NkScalpParams
  {
   ENUM_NK_SCALP_RULE rule;
   ENUM_NK_SCALP_HOURS hours;          // Always: every bar; Overlap: the window below, weekdays (B37)
   ENUM_NK_TZ        tz;               // the clock the times below are read on
   int               session_start;    // entries on bars that close after this ...
   int               entry_end;        // ... up to and including this (minutes of the day)
   int               exit_time;        // every trade is out by then
   int               ema_fast;
   int               ema_slow;
   int               pullback_bars;
   double            touch_atr;
   double            sl_buffer_atr;
   double            burst_range_atr;
   double            burst_body_frac;
   double            burst_close_frac;
   double            min_stop_atr;
   double            max_stop_atr;     // 0 = off
   double            rr;
   int               max_hold_minutes; // 0 = off
   double            max_spread_stop_frac; // 0 = off
  };

class CNkOverlapScalper : public CNkEngine
  {
public:
   NkScalpParams     p;

                     CNkOverlapScalper(void)
     {
      kind = NK_ENGINE_SCALPER;
      tf = PERIOD_M5;
      p.rule = NK_SCALP_PULLBACK;
      p.hours = NK_SCALP_ALWAYS;
      p.tz = NK_TZ_LONDON;
      p.session_start = 13 * 60;
      p.entry_end = 15 * 60 + 45;
      p.exit_time = 16 * 60;
      p.ema_fast = 20;
      p.ema_slow = 50;
      p.pullback_bars = 3;
      p.touch_atr = 0.2;
      p.sl_buffer_atr = 0.2;
      p.burst_range_atr = 1.5;
      p.burst_body_frac = 0.6;
      p.burst_close_frac = 0.25;
      p.min_stop_atr = 0.5;
      p.max_stop_atr = 2.0;
      p.rr = 1.0;
      p.max_hold_minutes = 60;
      p.max_spread_stop_frac = 0.25;
     }

   virtual string    ReferenceName(void) const { return("overlap_scalper"); }

   virtual int       HistoryBars(void) const
     {
      return(10 * MathMax(MathMax(p.ema_fast, p.ema_slow), atr_period) + 100);
     }

   virtual bool      Wants(const datetime bar_open_utc) const
     {
      if(p.hours == NK_SCALP_ALWAYS)
         return(true);
      datetime close = bar_open_utc + PeriodSeconds(tf);
      int m = NkClockMinutes(close, p.tz);
      if(!(m > p.session_start && m <= p.entry_end))
         return(false);
      //--- Monday to Friday on that clock: BTCUSD trades at weekends, the overlap does not (PRD 16 B35)
      MqlDateTime d;
      TimeToStruct(NkUtcToLocal(close, p.tz), d);
      return(d.day_of_week >= 1 && d.day_of_week <= 5);   // 0 = Sunday
     }

   virtual void      Prepare(CBarCtx &x) const
     {
      NkAtr(x, atr_period, x.atr);
      NkEma(x, p.ema_fast, x.ema);
      NkEma(x, p.ema_slow, x.ema2);
     }

   virtual string    Validate(void) const
     {
      if(p.session_start < 0 || p.entry_end < 0 || p.exit_time < 0)
         return(label + ": SessionStart, EntryEnd and ExitTime must be HH:MM");
      if(!(p.session_start < p.entry_end))
         return(label + ": EntryEnd must be after SessionStart");
      if(!(p.entry_end <= p.exit_time))
         return(label + ": ExitTime must not be before EntryEnd");
      if(atr_period < 2)
         return(label + ": AtrPeriod must be at least 2");
      if(tf != PERIOD_M1 && tf != PERIOD_M5 && tf != PERIOD_M15)
         return(label + ": Timeframe must be M1, M5 or M15 (not \"current\": the EA does not follow the chart)");
      if(p.ema_fast < 2 || !(p.ema_fast < p.ema_slow))
         return(label + ": EmaFast must be at least 2 and below EmaSlow");
      if(p.pullback_bars < 1 || p.pullback_bars > 10)
         return(label + ": PullbackBars must be between 1 and 10");
      if(p.touch_atr < 0 || p.sl_buffer_atr < 0)
         return(label + ": TouchAtr and SlBufferAtr must not be negative");
      if(!(p.burst_range_atr > 0) || !(p.burst_body_frac > 0 && p.burst_body_frac <= 1)
         || !(p.burst_close_frac > 0 && p.burst_close_frac < 1))
         return(label + ": BurstRangeAtr must be above 0, BurstBodyFrac in (0, 1], BurstCloseFrac in (0, 1)");
      if(!(p.min_stop_atr > 0) || (p.max_stop_atr > 0 && p.max_stop_atr < p.min_stop_atr))
         return(label + ": MinStopAtr must be above 0 and not above MaxStopAtr");
      if(!(p.rr > 0))
         return(label + ": RR must be above 0");
      if(p.max_spread_stop_frac < 0 || p.max_spread_stop_frac > 1)
         return(label + ": MaxSpreadStopFrac must be between 0 and 1");
      if(p.rule != NK_SCALP_PULLBACK && p.rule != NK_SCALP_BURST)
         return(label + ": Rule must be Pullback or Burst");
      if(p.hours != NK_SCALP_ALWAYS && p.hours != NK_SCALP_OVERLAP)
         return(label + ": Hours must be Always or Overlap");
      if(p.hours == NK_SCALP_ALWAYS && p.max_hold_minutes <= 0)
         return(label + ": Hours Always needs MaxHoldMinutes above 0 (it is the only time exit then)");
      return("");
     }

   virtual string    ParamsJson(void) const
     {
      string s = "{";
      s += StringFormat("\"rule\":\"%s\",\"hours\":\"%s\",\"atr_period\":%d,\"tz\":%s,",
                        (p.rule == NK_SCALP_PULLBACK ? "pullback" : "burst"),
                        (p.hours == NK_SCALP_ALWAYS ? "always" : "overlap"), atr_period, NkJsonTz(p.tz));
      s += StringFormat("\"session_start\":\"%s\",\"entry_end\":\"%s\",\"exit_time\":\"%s\",", NkHHMM(p.session_start),
                        NkHHMM(p.entry_end), NkHHMM(p.exit_time));
      s += StringFormat("\"ema_fast\":%d,\"ema_slow\":%d,\"pullback_bars\":%d,\"touch_atr\":%s,\"sl_buffer_atr\":%s,",
                        p.ema_fast, p.ema_slow, p.pullback_bars, NkJsonNum(p.touch_atr), NkJsonNum(p.sl_buffer_atr));
      s += StringFormat("\"burst_range_atr\":%s,\"burst_body_frac\":%s,\"burst_close_frac\":%s,",
                        NkJsonNum(p.burst_range_atr), NkJsonNum(p.burst_body_frac), NkJsonNum(p.burst_close_frac));
      s += StringFormat("\"min_stop_atr\":%s,\"max_stop_atr\":%s,\"rr\":%s,\"max_hold_minutes\":%s,",
                        NkJsonNum(p.min_stop_atr), NkJsonNum(p.max_stop_atr, true), NkJsonNum(p.rr),
                        (p.max_hold_minutes > 0 ? IntegerToString(p.max_hold_minutes) : "null"));
      s += StringFormat("\"max_spread_stop_frac\":%s,\"trades_per_day\":%d,", NkJsonNum(p.max_spread_stop_frac, true),
                        trades_per_day);
      s += "\"management\":" + NkJsonManagement(mgmt);
      s += "}";
      return(s);
     }

   virtual void      Evaluate(const CBarCtx &x, const int i, const NkTick &tick, const NkSpec &spec,
                              NkDecision &d) const
     {
      if(i < 0 || i >= x.n || i + 1 < MinHistory())
        {
         NkDecisionNone(d, "not enough history");
         return;
        }
      datetime bar_open = x.t[i];
      datetime close_t = bar_open + x.tf_s;
      if(!Wants(bar_open))
        {
         NkDecisionNone(d, "outside the overlap");
         return;
        }
      double av = x.atr[i];
      if(NkIsNA(av) || !(av > 0))
        {
         NkDecisionNone(d, "ATR unavailable");
         return;
        }
      int side = 0;
      double level = 0.0;
      string note = "";
      if(p.rule == NK_SCALP_PULLBACK)
        {
         double ef = x.ema[i];
         double es = x.ema2[i];
         if(NkIsNA(ef) || NkIsNA(es))
           {
            NkDecisionNone(d, "EMA warming up");
            return;
           }
         bool up = (ef > es && x.c[i] > es);
         bool down = (ef < es && x.c[i] < es);
         if(!up && !down)
           {
            NkDecisionNone(d, "no trend");
            return;
           }
         bool touched = false;
         double low = DBL_MAX;
         double high = -DBL_MAX;
         for(int k = i - p.pullback_bars + 1; k <= i; k++)
           {
            if(x.l[k] < low)
               low = x.l[k];
            if(x.h[k] > high)
               high = x.h[k];
            if(NkIsNA(x.ema[k]) || NkIsNA(x.atr[k]))
               continue;
            if(up && x.l[k] <= x.ema[k] + p.touch_atr * x.atr[k])
               touched = true;
            if(down && x.h[k] >= x.ema[k] - p.touch_atr * x.atr[k])
               touched = true;
           }
         if(!touched)
           {
            NkDecisionNone(d, "no pullback to the EMA");
            return;
           }
         if(up)
           {
            if(!(x.c[i] > x.o[i] && x.c[i] > ef && x.c[i] > x.h[i - 1]))
              {
               NkDecisionNone(d, "no bounce");
               return;
              }
            side = NK_BUY;
            level = low - p.sl_buffer_atr * av;
           }
         else
           {
            if(!(x.c[i] < x.o[i] && x.c[i] < ef && x.c[i] < x.l[i - 1]))
              {
               NkDecisionNone(d, "no bounce");
               return;
              }
            side = NK_SELL;
            level = high + p.sl_buffer_atr * av;
           }
         note = "pullback";
        }
      else
        {
         double pa = x.atr[i - 1];
         if(NkIsNA(pa) || !(pa > 0))
           {
            NkDecisionNone(d, "ATR unavailable");
            return;
           }
         double rng = x.h[i] - x.l[i];
         double body = MathAbs(x.c[i] - x.o[i]);
         if(rng < p.burst_range_atr * pa)
           {
            NkDecisionNone(d, StringFormat("no burst (%.1f ATR)", rng / pa));
            return;
           }
         if(body < p.burst_body_frac * rng)
           {
            NkDecisionNone(d, "burst body too small");
            return;
           }
         if(x.c[i] > x.o[i] && x.c[i] >= x.h[i] - p.burst_close_frac * rng)
            side = NK_BUY;
         else
            if(x.c[i] < x.o[i] && x.c[i] <= x.l[i] + p.burst_close_frac * rng)
               side = NK_SELL;
            else
              {
               NkDecisionNone(d, "burst closed off its extreme");
               return;
              }
         level = (x.h[i] + x.l[i]) / 2.0;
         note = "burst";
        }
      //--- the stop's size, from the bar's close
      double dist = (x.c[i] - level) * side;
      if(dist < p.min_stop_atr * av)
        {
         NkDecisionNone(d, StringFormat("stop too small (%.2f ATR)", dist / av));
         return;
        }
      if(p.max_stop_atr > 0 && dist > p.max_stop_atr * av)
        {
         NkDecisionNone(d, StringFormat("stop too large (%.2f ATR)", dist / av));
         return;
        }
      //--- entry at the quote, stop at the level, target in R
      double entry = (side == NK_BUY) ? tick.ask : tick.bid;
      double sl = level;
      double risk = (entry - sl) * side;
      if(!(risk > 0))
        {
         NkDecisionNone(d, "price beyond the stop");
         return;
        }
      double tp = entry + side * p.rr * risk;
      if(p.max_spread_stop_frac > 0)
        {
         double spread = tick.ask - tick.bid;
         if(spread > p.max_spread_stop_frac * risk)
           {
            NkDecisionNone(d, StringFormat("spread %.0f%% of the stop (max %.0f%%)", spread / risk * 100.0,
                                           p.max_spread_stop_frac * 100.0));
            return;
           }
        }
      //--- out after MaxHoldMinutes; in the overlap also by ExitTime on the London day at the latest
      datetime expires = close_t + p.max_hold_minutes * 60;
      if(p.hours == NK_SCALP_OVERLAP)
        {
         datetime day = NkLocalMidnight(close_t, p.tz);
         expires = NkLocalToUtc(day + p.exit_time * 60, p.tz);
         if(p.max_hold_minutes > 0 && close_t + p.max_hold_minutes * 60 < expires)
            expires = close_t + p.max_hold_minutes * 60;
        }
      if(expires <= close_t)
        {
         NkDecisionNone(d, "after the time exit");
         return;
        }
      NkSignalClear(d.signal);
      d.signal.base = spec.base;
      d.signal.symbol = spec.name;
      d.signal.side = side;
      d.signal.entry = NkRound(entry, spec.digits);
      d.signal.sl = NkRound(sl, spec.digits);
      d.signal.tp = NkRound(tp, spec.digits);
      d.signal.bar_time = bar_open;
      d.signal.created = tick.time;
      d.signal.expires = expires;
      d.signal.reason = StringFormat("%s %s, stop %.1f ATR, %sR", note, NkSideName(side), dist / av, NkNum(p.rr, 2));
      string bad;
      if(!NkLevelsValid(side, d.signal.entry, d.signal.sl, d.signal.tp, bad))
        {
         NkDecisionNone(d, "price beyond levels: " + bad);
         return;
        }
      if((side == NK_SELL && d.signal.sl <= tick.ask) || (side == NK_BUY && d.signal.sl >= tick.bid))
        {
         NkDecisionNone(d, "SL inside the spread");
         return;
        }
      d.has_signal = true;
      d.reason = d.signal.reason;
     }
  };

#endif // NEKE_OVERLAP_SCALPER_MQH
