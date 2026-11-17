//+------------------------------------------------------------------+
//| RangeBreakout.mqh: engine E1 (PRD 7.2).                          |
//| The first close beyond a session's range, in the breakout        |
//| direction. Reference, rule for rule:                             |
//| bot/strategies/session_breakout.py (evaluate_at).                |
//+------------------------------------------------------------------+
#ifndef NEKE_RANGE_BREAKOUT_MQH
#define NEKE_RANGE_BREAKOUT_MQH

#include "Engine.mqh"

struct NkRangeParams
  {
   ENUM_NK_TZ        tz;               // the clock the times below are read on
   int               range_start;      // minutes of the day
   int               range_end;
   int               entry_end;
   int               exit_time;
   double            buffer_atr;       // the close must clear the range by this many ATR
   double            min_range_atr;    // 0 = off
   double            max_range_atr;    // 0 = off
   ENUM_NK_STOP      stop;
   double            sl_atr_mult;
   double            rr;
   ENUM_NK_TARGET    target;           // RR or PrevDay
   double            min_target_r;
   ENUM_NK_TREND     trend;
   int               ema_period;
   ENUM_NK_HTF       htf;
   bool              vol_band;
   int               vol_lookback;
   double            vol_min_pct;
   double            vol_max_pct;
   double            max_spread_stop_frac; // 0 = off
   int               max_hold_minutes;     // 0 = off
   string            range_name;       // "Asian", "US-open": how the range is called in a signal's reason
   string            reference;        // the reference strategy: "session_breakout" or "scalp_breakout"
  };

class CNkRangeBreakout : public CNkEngine
  {
public:
   NkRangeParams     p;

                     CNkRangeBreakout(void)
     {
      kind = NK_ENGINE_RANGE_BREAKOUT;
      p.tz = NK_TZ_UTC;
      p.range_start = 0;
      p.range_end = 7 * 60;
      p.entry_end = 11 * 60;
      p.exit_time = 16 * 60;
      p.buffer_atr = 0.1;
      p.min_range_atr = 0.0;
      p.max_range_atr = 0.0;
      p.stop = NK_STOP_RANGE_MID;
      p.sl_atr_mult = 1.5;
      p.rr = 1.5;
      p.target = NK_TARGET_RR;
      p.min_target_r = 1.0;
      p.trend = NK_TREND_NONE;
      p.ema_period = 200;
      p.htf = NK_HTF_NONE;
      p.vol_band = false;
      p.vol_lookback = 1920;
      p.vol_min_pct = 0.0;
      p.vol_max_pct = 100.0;
      p.max_spread_stop_frac = 0.0;
      p.max_hold_minutes = 0;
      p.range_name = "Asian";
      p.reference = "session_breakout";
     }

   virtual string    ReferenceName(void) const { return(p.reference); }

   virtual int       HistoryBars(void) const
     {
      int tf_s = PeriodSeconds(tf);
      int per_day = NK_DAY_S / tf_s;
      int warm = 10 * ((p.trend == NK_TREND_EMA) ? MathMax(p.ema_period, atr_period) : atr_period);
      int band = p.vol_band ? p.vol_lookback + 10 * atr_period : 0;
      int htf_bars = NkHtfBars(p.htf, tf_s);
      return(2 * per_day + MathMax(warm, MathMax(band, htf_bars)));
     }

   //--- closed bars ending in (range_end, entry_end]: the bar ending exactly at range_end is part of the range
   virtual bool      Wants(const datetime bar_open_utc) const
     {
      datetime close_t = bar_open_utc + PeriodSeconds(tf);
      int m = NkClockMinutes(close_t, p.tz);
      return(m > p.range_end && m <= p.entry_end);
     }

   virtual void      Prepare(CBarCtx &x) const
     {
      NkAtr(x, atr_period, x.atr);
      NkEma(x, p.ema_period, x.ema);
      NkHtfTrend(x, p.htf, x.htf);
      if(p.vol_band)
         NkAtrPercentile(x.atr, x.n, p.vol_lookback, x.pct);
      else
        {
         ArrayResize(x.pct, x.n);
         ArrayInitialize(x.pct, NK_NA);
        }
     }

   virtual string    Validate(void) const
     {
      if(p.range_start < 0 || p.range_end < 0 || p.entry_end < 0 || p.exit_time < 0)
         return(label + ": RangeStart, RangeEnd, EntryEnd and ExitTime must be HH:MM");
      if(!(p.range_start < p.range_end))
         return(label + ": RangeEnd must be after RangeStart");
      if(!(p.range_end < p.entry_end))
         return(label + ": EntryEnd must be after RangeEnd");
      if(!(p.entry_end <= p.exit_time))
         return(label + ": ExitTime must not be before EntryEnd");
      if(atr_period < 2)
         return(label + ": AtrPeriod must be at least 2");
      if(tf != PERIOD_M1 && tf != PERIOD_M5 && tf != PERIOD_M15 && tf != PERIOD_M30 && tf != PERIOD_H1)
         return(label + ": Timeframe must be M1, M5, M15, M30 or H1 (not \"current\": the EA does not follow the chart)");
      if(p.ema_period < 2)
         return(label + ": EmaPeriod must be at least 2");
      if(!(p.rr > 0))
         return(label + ": RR must be above 0");
      if(p.stop == NK_STOP_ATR && !(p.sl_atr_mult > 0))
         return(label + ": SlAtrMult must be above 0 when Stop is Atr");
      if(p.buffer_atr < 0)
         return(label + ": BufferAtr must not be negative");
      if(p.min_range_atr > 0 && p.max_range_atr > 0 && p.min_range_atr > p.max_range_atr)
         return(label + ": MinRangeAtr must not be above MaxRangeAtr");
      if(p.trend == NK_TREND_EMA && p.ema_period < 5)
         return(label + ": EmaPeriod must be at least 5");
      if(p.max_spread_stop_frac < 0 || p.max_spread_stop_frac > 1)
         return(label + ": MaxSpreadStopFrac must be between 0 and 1");
      if(p.vol_band && (p.vol_lookback < 50 || p.vol_min_pct > p.vol_max_pct))
         return(label + ": the volatility band needs a lookback of at least 50 bars and VolMinPct <= VolMaxPct");
      if(p.target != NK_TARGET_RR && p.target != NK_TARGET_PREV_DAY)
         return(label + ": Target must be RR or PrevDay");
      return("");
     }

   virtual string    ParamsJson(void) const
     {
      string stop = (p.stop == NK_STOP_RANGE_MID) ? "range_mid" : (p.stop == NK_STOP_RANGE_OPPOSITE ? "range_opposite" : "atr");
      string band = "null";
      if(p.vol_band)
         band = StringFormat("{\"lookback_bars\":%d,\"min_percentile\":%s,\"max_percentile\":%s}", p.vol_lookback,
                             NkJsonNum(p.vol_min_pct), NkJsonNum(p.vol_max_pct));
      string s = "{";
      s += StringFormat("\"atr_period\":%d,\"tz\":%s,", atr_period, NkJsonTz(p.tz));
      s += StringFormat("\"range_start_utc\":\"%s\",\"range_end_utc\":\"%s\",\"entry_end_utc\":\"%s\",\"exit_utc\":\"%s\",",
                        NkHHMM(p.range_start), NkHHMM(p.range_end), NkHHMM(p.entry_end), NkHHMM(p.exit_time));
      s += StringFormat("\"buffer_atr\":%s,\"max_range_atr\":%s,\"min_range_atr\":%s,", NkJsonNum(p.buffer_atr),
                        NkJsonNum(p.max_range_atr, true), NkJsonNum(p.min_range_atr, true));
      s += StringFormat("\"max_spread_stop_frac\":%s,\"max_hold_minutes\":%s,", NkJsonNum(p.max_spread_stop_frac, true),
                        (p.max_hold_minutes > 0 ? IntegerToString(p.max_hold_minutes) : "null"));
      s += StringFormat("\"sl\":\"%s\",\"sl_atr_mult\":%s,\"rr\":%s,", stop, NkJsonNum(p.sl_atr_mult), NkJsonNum(p.rr));
      s += StringFormat("\"tp\":\"%s\",\"min_target_r\":%s,", (p.target == NK_TARGET_PREV_DAY ? "prev_day" : "rr"),
                        NkJsonNum(p.min_target_r));
      s += StringFormat("\"trend_filter\":\"%s\",\"ema_period\":%d,\"htf_trend\":%s,",
                        (p.trend == NK_TREND_EMA ? "ema" : "none"), p.ema_period, NkJsonHtf(p.htf));
      s += "\"vol_band\":" + band + ",";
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
         NkDecisionNone(d, "outside entry window");
         return;
        }
      //--- the day, the range and the exit are anchored on the clock of p.tz
      datetime day = NkLocalMidnight(close_t, p.tz);
      datetime r0 = NkLocalToUtc(day + p.range_start * 60, p.tz);
      datetime r1 = NkLocalToUtc(day + p.range_end * 60, p.tz);
      int a0 = x.LowerBound(r0);
      int a1 = x.LowerBound(r1);
      double expected = (double)(r1 - r0) / (double)x.tf_s;
      if((double)(a1 - a0) < 0.8 * expected || a1 > i)
        {
         NkDecisionNone(d, "range incomplete (market gap)");
         return;
        }
      double rh = x.MaxHigh(a0, a1);
      double rl = x.MinLow(a0, a1);
      double mid = (rh + rl) / 2.0;
      double av = x.atr[i];
      if(NkIsNA(av) || !(av > 0))
        {
         NkDecisionNone(d, "ATR unavailable");
         return;
        }
      if(p.vol_band)
        {
         double pct = x.pct[i];
         if(NkIsNA(pct))
           {
            NkDecisionNone(d, "volatility rank warming up");
            return;
           }
         if(!(p.vol_min_pct <= pct && pct <= p.vol_max_pct))
           {
            NkDecisionNone(d, StringFormat("volatility outside band (p%.0f)", pct));
            return;
           }
        }
      double width = rh - rl;
      if(p.max_range_atr > 0 && width > p.max_range_atr * av)
        {
         NkDecisionNone(d, StringFormat("range too wide (%.1f ATR)", width / av));
         return;
        }
      if(p.min_range_atr > 0 && width < p.min_range_atr * av)
        {
         NkDecisionNone(d, StringFormat("range too narrow (%.1f ATR < %s)", width / av, NkNum(p.min_range_atr)));
         return;
        }
      //--- "first close beyond": the previous bar did not qualify by ITS OWN buffer; the first bar after the
      //    range compares with the range's midpoint
      double buf = p.buffer_atr * av;
      double prev = mid, prev_buf = 0.0;
      bool prev_known = true;
      if(i - 1 >= a1)
        {
         prev = x.c[i - 1];
         if(NkIsNA(x.atr[i - 1]))
            prev_known = false;
         else
            prev_buf = p.buffer_atr * x.atr[i - 1];
        }
      int side = 0;
      if(prev_known && x.c[i] > rh + buf && prev <= rh + prev_buf)
         side = NK_BUY;
      else
         if(prev_known && x.c[i] < rl - buf && prev >= rl - prev_buf)
            side = NK_SELL;
      if(side == 0)
        {
         NkDecisionNone(d, "no breakout");
         return;
        }
      if(p.trend == NK_TREND_EMA)
        {
         double e = x.ema[i];
         if(NkIsNA(e))
           {
            NkDecisionNone(d, "EMA warming up");
            return;
           }
         if((side == NK_BUY && x.c[i] <= e) || (side == NK_SELL && x.c[i] >= e))
           {
            NkDecisionNone(d, "against the EMA trend");
            return;
           }
        }
      string why = NkHtfBlock(p.htf, side, x.htf[i]);
      if(StringLen(why) > 0)
        {
         NkDecisionNone(d, why);
         return;
        }
      //--- entry at the quote, stop, target
      double entry, sl, tp;
      if(side == NK_BUY)
        {
         entry = tick.ask;
         sl = (p.stop == NK_STOP_RANGE_MID) ? mid : (p.stop == NK_STOP_RANGE_OPPOSITE ? rl : entry - p.sl_atr_mult * av);
         tp = entry + p.rr * (entry - sl);
        }
      else
        {
         entry = tick.bid;
         sl = (p.stop == NK_STOP_RANGE_MID) ? mid : (p.stop == NK_STOP_RANGE_OPPOSITE ? rh : entry + p.sl_atr_mult * av);
         tp = entry - p.rr * (sl - entry);
        }
      string target_note = NkNum(p.rr, 2) + "R";
      double risk = MathAbs(entry - sl);
      if(!(risk > 0))
        {
         NkDecisionNone(d, "price beyond the stop");
         return;
        }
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
      if(p.target == NK_TARGET_PREV_DAY)
        {
         //--- the previous day's extreme when it is beyond the entry and far enough away
         int d0 = x.LowerBound(NkLocalToUtc(day, p.tz) - NK_DAY_S);
         int d1 = a0;
         if(d1 > d0)
           {
            double level = (side == NK_BUY) ? x.MaxHigh(d0, d1) : x.MinLow(d0, d1);
            if(MathAbs(level - entry) >= p.min_target_r * MathAbs(entry - sl) && (level - entry) * side > 0)
              {
               tp = level;
               target_note = StringFormat("previous day's %s %s", (side == NK_BUY ? "high" : "low"),
                                          DoubleToString(NkRound(level, spec.digits), spec.digits));
              }
           }
        }
      datetime expires = NkLocalToUtc(day + p.exit_time * 60, p.tz);
      if(p.max_hold_minutes > 0 && close_t + p.max_hold_minutes * 60 < expires)
         expires = close_t + p.max_hold_minutes * 60;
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
      string stop_name = (p.stop == NK_STOP_RANGE_MID) ? "range_mid" : (p.stop == NK_STOP_RANGE_OPPOSITE ? "range_opposite" : "atr");
      d.signal.reason = StringFormat("breakout %s of %s range %s-%s (%.1f ATR), SL %s, %s", NkSideName(side),
                                     p.range_name, DoubleToString(NkRound(rl, spec.digits), spec.digits),
                                     DoubleToString(NkRound(rh, spec.digits), spec.digits), width / av, stop_name,
                                     target_note);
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

#endif // NEKE_RANGE_BREAKOUT_MQH
