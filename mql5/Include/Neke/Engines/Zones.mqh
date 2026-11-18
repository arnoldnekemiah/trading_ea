//+------------------------------------------------------------------+
//| Zones.mqh: engine E2, the order block (PRD 7.2).                 |
//| An impulse candle that breaks structure leaves a zone: the last  |
//| opposite candle before it. The first return to a fresh zone is   |
//| traded. Reference, rule for rule: bot/strategies/zones.py        |
//| (class OrderBlock, _ZoneStrategy.evaluate_at).                   |
//+------------------------------------------------------------------+
#ifndef NEKE_ZONES_MQH
#define NEKE_ZONES_MQH

#include "Engine.mqh"

#define NK_OB_LOOKBACK 5   // how far back from the impulse to look for the opposite candle

struct NkZone
  {
   int               side;      // the trade direction at the zone
   double            distal;
   double            proximal;
   int               impulse;   // index of the impulse bar; the zone is valid from impulse + 1
  };

struct NkZoneParams
  {
   int               lookback_bars;      // zones are searched in this many recent bars (live history)
   int               max_zone_age_bars;
   double            displacement_atr;   // impulse candle body >= this many ATR
   int               swing_len;
   bool              require_bos;        // the impulse must close beyond the last confirmed swing (order block)
   int               base_max_candles;   // supply/demand: candles in the base before the leg-out
   double            base_max_range_atr; // supply/demand: each base candle's range <= this many ATR
   ENUM_NK_CONFIRM   confirm;
   ENUM_NK_TREND     trend;
   int               ema_period;
   ENUM_NK_HTF       htf;
   ENUM_NK_TZ        session_tz;
   int               session_start;      // minutes of the day
   int               session_end;
   bool              vol_band;
   int               vol_lookback;
   double            vol_min_pct;
   double            vol_max_pct;
   double            rr;
   ENUM_NK_TARGET    target;             // RR or Structure
   double            min_target_r;
   double            sl_buffer_atr;
   double            min_stop_atr;       // 0 = off
   double            max_stop_atr;       // 0 = off
   int               max_hold_minutes;
   bool              exit_before_rollover;
   int               rollover_utc;       // minutes of the UTC day
  };

class CNkOrderBlock : public CNkEngine
  {
public:
   NkZoneParams      p;

                     CNkOrderBlock(void)
     {
      kind = NK_ENGINE_ORDER_BLOCK;
      p.lookback_bars = 300;
      p.max_zone_age_bars = 96;
      p.displacement_atr = 1.5;
      p.swing_len = 3;
      p.require_bos = true;
      p.base_max_candles = 3;
      p.base_max_range_atr = 0.8;
      p.confirm = NK_CONFIRM_TOUCH;
      p.trend = NK_TREND_EMA;
      p.ema_period = 200;
      p.htf = NK_HTF_NONE;
      p.session_tz = NK_TZ_UTC;
      p.session_start = 7 * 60;
      p.session_end = 17 * 60;
      p.vol_band = false;
      p.vol_lookback = 1920;
      p.vol_min_pct = 0.0;
      p.vol_max_pct = 100.0;
      p.rr = 2.0;
      p.target = NK_TARGET_RR;
      p.min_target_r = 1.0;
      p.sl_buffer_atr = 0.2;
      p.min_stop_atr = 0.0;
      p.max_stop_atr = 0.0;
      p.max_hold_minutes = 480;
      p.exit_before_rollover = true;
      p.rollover_utc = 21 * 60;
     }

   virtual string    ReferenceName(void) const { return("order_block"); }
   //--- how the zones are called in reasons ("order block", "supply/demand")
   virtual string    KindName(void) const { return("order block"); }
   //--- which big candles may be impulses: the order block needs a break of structure
   virtual bool      ImpulseOk(const CBarCtx &x, const int i, const double body) const
     {
      if(!p.require_bos)
         return(true);
      bool up = (i > 0 && body > 0 && !NkIsNA(x.sh[i - 1]) && x.c[i] > x.sh[i - 1]);
      bool down = (i > 0 && body < 0 && !NkIsNA(x.sl[i - 1]) && x.c[i] < x.sl[i - 1]);
      return(up || down);
     }

   virtual int       HistoryBars(void) const
     {
      int tf_s = PeriodSeconds(tf);
      int warm = (p.trend == NK_TREND_EMA) ? 10 * p.ema_period : 0;
      int band = p.vol_band ? p.vol_lookback + 10 * atr_period : 0;
      int need = MathMax(MathMax(warm, 10 * atr_period), MathMax(band, NkHtfBars(p.htf, tf_s)));
      return(p.lookback_bars + need + 10);
     }

   virtual bool      Wants(const datetime bar_open_utc) const
     {
      datetime close_t = bar_open_utc + PeriodSeconds(tf);
      return(NkInWindow(NkClockMinutes(close_t, p.session_tz), p.session_start, p.session_end));
     }

   virtual void      Prepare(CBarCtx &x) const
     {
      NkAtr(x, atr_period, x.atr);
      NkEma(x, p.ema_period, x.ema);
      NkHtfTrend(x, p.htf, x.htf);
      NkConfirmedSwings(x, p.swing_len, x.sh, x.sl);
      if(p.vol_band)
         NkAtrPercentile(x.atr, x.n, p.vol_lookback, x.pct);
      else
        {
         ArrayResize(x.pct, x.n);
         ArrayInitialize(x.pct, NK_NA);
        }
      //--- candidate impulse bars; FindZones re-checks the rest
      ArrayResize(x.impulse, x.n);
      for(int i = 0; i < x.n; i++)
        {
         double a = x.atr[i];
         double body = x.c[i] - x.o[i];
         bool big = (!NkIsNA(a) && a > 0 && MathAbs(body) >= p.displacement_atr * a);
         x.impulse[i] = big && ImpulseOk(x, i, body);
        }
     }

   virtual string    Validate(void) const
     {
      if(p.session_start < 0 || p.session_end < 0)
         return(label + ": SessionStart and SessionEnd must be HH:MM");
      if(p.session_start == p.session_end)
         return(label + ": SessionStart and SessionEnd must differ");
      if(atr_period < 2)
         return(label + ": AtrPeriod must be at least 2");
      if(tf != PERIOD_M1 && tf != PERIOD_M5 && tf != PERIOD_M15 && tf != PERIOD_M30 && tf != PERIOD_H1)
         return(label + ": Timeframe must be M1, M5, M15, M30 or H1 (not \"current\": the EA does not follow the chart)");
      if(p.ema_period < 2)
         return(label + ": EmaPeriod must be at least 2");
      if(!(p.displacement_atr > 0))
         return(label + ": DisplacementAtr must be above 0");
      if(p.swing_len < 1)
         return(label + ": SwingLen must be at least 1");
      if(p.base_max_candles < 1 || !(p.base_max_range_atr > 0))
         return(label + ": BaseMaxCandles must be at least 1 and BaseMaxRangeAtr above 0");
      if(p.max_zone_age_bars < 4)
         return(label + ": MaxZoneAgeBars must be at least 4");
      if(!(p.rr > 0))
         return(label + ": RR must be above 0");
      if(p.sl_buffer_atr < 0)
         return(label + ": SlBufferAtr must not be negative");
      if(p.max_stop_atr > 0 && p.min_stop_atr > p.max_stop_atr)
         return(label + ": MinStopAtr must not be above MaxStopAtr");
      if(p.max_hold_minutes < 15)
         return(label + ": MaxHoldMinutes must be at least 15");
      if(p.rollover_utc < 0)
         return(label + ": RolloverUtc must be HH:MM");
      if(p.trend == NK_TREND_EMA && p.ema_period < 5)
         return(label + ": EmaPeriod must be at least 5");
      if(p.target != NK_TARGET_RR && p.target != NK_TARGET_STRUCTURE)
         return(label + ": Target must be RR or Structure");
      return("");
     }

   virtual string    ParamsJson(void) const
     {
      string band = "null";
      if(p.vol_band)
         band = StringFormat("{\"lookback_bars\":%d,\"min_percentile\":%s,\"max_percentile\":%s}", p.vol_lookback,
                             NkJsonNum(p.vol_min_pct), NkJsonNum(p.vol_max_pct));
      string s = "{";
      s += StringFormat("\"atr_period\":%d,\"lookback_bars\":%d,\"max_zone_age_bars\":%d,", atr_period,
                        p.lookback_bars, p.max_zone_age_bars);
      s += StringFormat("\"displacement_atr\":%s,\"swing_len\":%d,\"require_bos\":%s,", NkJsonNum(p.displacement_atr),
                        p.swing_len, NkJsonBool(p.require_bos));
      s += StringFormat("\"base_max_candles\":%d,\"base_max_range_atr\":%s,", p.base_max_candles,
                        NkJsonNum(p.base_max_range_atr));
      s += StringFormat("\"confirm\":\"%s\",\"trend_filter\":\"%s\",\"ema_period\":%d,\"htf_trend\":%s,",
                        (p.confirm == NK_CONFIRM_REJECTION ? "rejection" : "touch"),
                        (p.trend == NK_TREND_EMA ? "ema" : "none"), p.ema_period, NkJsonHtf(p.htf));
      s += StringFormat("\"session\":{\"start_utc\":\"%s\",\"end_utc\":\"%s\",\"tz\":%s},", NkHHMM(p.session_start),
                        NkHHMM(p.session_end), NkJsonTz(p.session_tz));
      s += "\"vol_band\":" + band + ",";
      s += StringFormat("\"exit\":{\"rr\":%s,\"tp\":\"%s\",\"min_target_r\":%s,\"sl_buffer_atr\":%s,\"min_stop_atr\":%s,"
                        "\"max_stop_atr\":%s,\"max_hold_minutes\":%d,\"exit_before_rollover\":%s,\"rollover_utc\":\"%s\"},",
                        NkJsonNum(p.rr), (p.target == NK_TARGET_STRUCTURE ? "structure" : "rr"),
                        NkJsonNum(p.min_target_r), NkJsonNum(p.sl_buffer_atr), NkJsonNum(p.min_stop_atr),
                        NkJsonNum(p.max_stop_atr, true), p.max_hold_minutes, NkJsonBool(p.exit_before_rollover),
                        NkHHMM(p.rollover_utc));
      s += "\"management\":" + NkJsonManagement(mgmt);
      s += "}";
      return(s);
     }

   //--- zones created by the candidate impulse bars in [from, to_excl)
   virtual int       FindZones(const CBarCtx &x, const int from, const int to_excl, NkZone &zones[]) const
     {
      int count = 0;
      ArrayResize(zones, 0);
      for(int d = from; d < to_excl; d++)
        {
         if(!x.impulse[d])
            continue;
         double a = x.atr[d];
         double body = x.c[d] - x.o[d];
         if(d < NK_OB_LOOKBACK || NkIsNA(a) || !(a > 0) || MathAbs(body) < p.displacement_atr * a)
            continue;
         bool bull = (body > 0);
         if(p.require_bos)
           {
            double level = bull ? x.sh[d - 1] : x.sl[d - 1];
            if(NkIsNA(level) || (bull && x.c[d] <= level) || (!bull && x.c[d] >= level))
               continue;
           }
         for(int b = d - 1; b > d - 1 - NK_OB_LOOKBACK; b--)
           {
            if((bull && x.c[b] < x.o[b]) || (!bull && x.c[b] > x.o[b]))
              {
               ArrayResize(zones, count + 1, 16);
               zones[count].side = bull ? NK_BUY : NK_SELL;
               zones[count].distal = bull ? x.l[b] : x.h[b];
               zones[count].proximal = bull ? x.h[b] : x.l[b];
               zones[count].impulse = d;
               count++;
               break;
              }
           }
        }
      return(count);
     }

   //--- the nearest opposing level beyond the entry: the near edge of an opposite zone or the last confirmed
   //    swing. false when there is none.
   bool              StructureTarget(const CBarCtx &x, const int i, const int side, const double entry,
                                     const NkZone &zones[], const int zone_count, double &level) const
     {
      bool found = false;
      if(side == NK_BUY)
        {
         for(int k = 0; k < zone_count; k++)
           {
            if(zones[k].side != NK_SELL)
               continue;
            double v = MathMin(zones[k].distal, zones[k].proximal);
            if(v > entry && (!found || v < level))
              {
               level = v;
               found = true;
              }
           }
         double s = x.sh[i];
         if(!NkIsNA(s) && s > entry && (!found || s < level))
           {
            level = s;
            found = true;
           }
         return(found);
        }
      for(int k = 0; k < zone_count; k++)
        {
         if(zones[k].side != NK_BUY)
            continue;
         double v = MathMax(zones[k].distal, zones[k].proximal);
         if(v < entry && (!found || v > level))
           {
            level = v;
            found = true;
           }
        }
      double s2 = x.sl[i];
      if(!NkIsNA(s2) && s2 < entry && (!found || s2 > level))
        {
         level = s2;
         found = true;
        }
      return(found);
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
      if(!NkInWindow(NkClockMinutes(close_t, p.session_tz), p.session_start, p.session_end))
        {
         NkDecisionNone(d, "outside session");
         return;
        }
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
      NkZone zones[];
      int start = MathMax(1, i - p.max_zone_age_bars);
      int zone_count = FindZones(x, start, i, zones);
      //--- fresh zones touched by this bar
      int best = -1;
      bool hit_buy = false, hit_sell = false;
      for(int k = 0; k < zone_count; k++)
        {
         int from = zones[k].impulse + 1;
         bool fresh, touched, confirmed;
         if(zones[k].side == NK_BUY)
           {
            fresh = (from >= i) || (x.MinLow(from, i) > zones[k].proximal);
            touched = (x.l[i] <= zones[k].proximal && x.c[i] > zones[k].distal);
            confirmed = (p.confirm == NK_CONFIRM_TOUCH || x.c[i] > zones[k].proximal);
           }
         else
           {
            fresh = (from >= i) || (x.MaxHigh(from, i) < zones[k].proximal);
            touched = (x.h[i] >= zones[k].proximal && x.c[i] < zones[k].distal);
            confirmed = (p.confirm == NK_CONFIRM_TOUCH || x.c[i] < zones[k].proximal);
           }
         if(!(fresh && touched && confirmed))
            continue;
         if(zones[k].side == NK_BUY)
            hit_buy = true;
         else
            hit_sell = true;
         if(best < 0 || zones[k].impulse > zones[best].impulse)
            best = k;
        }
      if(best < 0)
        {
         NkDecisionNone(d, "no fresh " + KindName() + " touched");
         return;
        }
      if(hit_buy && hit_sell)
        {
         NkDecisionNone(d, "conflicting zones");
         return;
        }
      NkZone z = zones[best];
      if(p.trend == NK_TREND_EMA)
        {
         double e = x.ema[i];
         if(NkIsNA(e))
           {
            NkDecisionNone(d, "EMA warming up");
            return;
           }
         if((z.side == NK_BUY && x.c[i] <= e) || (z.side == NK_SELL && x.c[i] >= e))
           {
            NkDecisionNone(d, "against the EMA trend");
            return;
           }
        }
      string why = NkHtfBlock(p.htf, z.side, x.htf[i]);
      if(StringLen(why) > 0)
        {
         NkDecisionNone(d, why);
         return;
        }
      double buf = p.sl_buffer_atr * av;
      double entry, sl, tp;
      if(z.side == NK_BUY)
        {
         entry = tick.ask;
         sl = z.distal - buf;
         tp = entry + p.rr * (entry - sl);
        }
      else
        {
         entry = tick.bid;
         sl = z.distal + buf;
         tp = entry - p.rr * (sl - entry);
        }
      string target_note = NkNum(p.rr, 2) + "R";
      if(p.target == NK_TARGET_STRUCTURE)
        {
         double level = 0.0;
         if(StructureTarget(x, i, z.side, entry, zones, zone_count, level)
            && MathAbs(level - entry) >= p.min_target_r * MathAbs(entry - sl))
           {
            tp = level;
            target_note = StringFormat("structure target %s (%.1fR)", DoubleToString(NkRound(level, spec.digits), spec.digits),
                                       MathAbs(level - entry) / MathAbs(entry - sl));
           }
        }
      double stop_atr = MathAbs(entry - sl) / av;
      if(stop_atr < p.min_stop_atr)
        {
         NkDecisionNone(d, StringFormat("stop too tight (%.2f ATR < %s)", stop_atr, NkNum(p.min_stop_atr)));
         return;
        }
      if(p.max_stop_atr > 0 && stop_atr > p.max_stop_atr)
        {
         NkDecisionNone(d, StringFormat("stop too wide (%.2f ATR > %s)", stop_atr, NkNum(p.max_stop_atr)));
         return;
        }
      NkSignalClear(d.signal);
      d.signal.base = spec.base;
      d.signal.symbol = spec.name;
      d.signal.side = z.side;
      d.signal.entry = NkRound(entry, spec.digits);
      d.signal.sl = NkRound(sl, spec.digits);
      d.signal.tp = NkRound(tp, spec.digits);
      d.signal.bar_time = bar_open;
      d.signal.created = tick.time;
      d.signal.expires = NkExitTime(close_t, p.max_hold_minutes, p.exit_before_rollover, p.rollover_utc);
      MqlDateTime im;
      TimeToStruct(x.t[z.impulse], im);
      d.signal.reason = StringFormat("%s %s zone %s-%s from %02d-%02d %02d:%02d, ATR %s, %s, %s", KindName(),
                                     NkSideName(z.side),
                                     DoubleToString(NkRound(MathMin(z.distal, z.proximal), spec.digits), spec.digits),
                                     DoubleToString(NkRound(MathMax(z.distal, z.proximal), spec.digits), spec.digits),
                                     im.mon, im.day, im.hour, im.min, DoubleToString(av, spec.digits),
                                     (p.confirm == NK_CONFIRM_REJECTION ? "rejection" : "touch"), target_note);
      string bad;
      if(!NkLevelsValid(z.side, d.signal.entry, d.signal.sl, d.signal.tp, bad))
        {
         NkDecisionNone(d, "price beyond levels: " + bad);
         return;
        }
      if((z.side == NK_SELL && d.signal.sl <= tick.ask) || (z.side == NK_BUY && d.signal.sl >= tick.bid))
        {
         NkDecisionNone(d, "SL inside the spread");
         return;
        }
      d.has_signal = true;
      d.reason = d.signal.reason;
     }
  };

//+------------------------------------------------------------------+
//| Engine E3: supply/demand (PRD 7.2; reference: zones.py class     |
//| SupplyDemand). A base of 1 to BaseMaxCandles small candles       |
//| (range <= BaseMaxRangeAtr x ATR) right before a leg-out candle   |
//| with body >= DisplacementAtr x ATR. Demand: distal = the lowest  |
//| base low, proximal = the highest base body top, valid when the   |
//| leg-out closes above it. Supply mirrors it. The rest (fresh      |
//| zones, touch, filters, stop, target) is the order block's.       |
//+------------------------------------------------------------------+
class CNkSupplyDemand : public CNkOrderBlock
  {
public:
                     CNkSupplyDemand(void)
     {
      kind = NK_ENGINE_SUPPLY_DEMAND;
      p.require_bos = true;           // not used by this engine (the reference's default)
     }

   virtual string    ReferenceName(void) const { return("supply_demand"); }
   virtual string    KindName(void) const { return("supply/demand"); }
   //--- every big candle is a candidate leg-out (no break of structure)
   virtual bool      ImpulseOk(const CBarCtx &x, const int i, const double body) const { return(true); }

   virtual int       FindZones(const CBarCtx &x, const int from, const int to_excl, NkZone &zones[]) const
     {
      int count = 0;
      ArrayResize(zones, 0);
      for(int e = from; e < to_excl; e++)
        {
         if(!x.impulse[e])
            continue;
         double a = x.atr[e];
         double body = x.c[e] - x.o[e];
         if(e < p.base_max_candles + 1 || NkIsNA(a) || !(a > 0) || MathAbs(body) < p.displacement_atr * a)
            continue;
         int base_n = 0;
         int first = e;                     // the oldest base candle
         for(int b = e - 1; b > e - 1 - p.base_max_candles; b--)
           {
            double ab = x.atr[b];
            if(!NkIsNA(ab) && ab > 0 && x.h[b] - x.l[b] <= p.base_max_range_atr * ab)
              {
               base_n++;
               first = b;
              }
            else
               break;
           }
         if(base_n == 0)
            continue;
         if(body > 0)
           {
            //--- rally out of the base: demand
            double distal = DBL_MAX, proximal = -DBL_MAX;
            for(int b = first; b < e; b++)
              {
               distal = MathMin(distal, x.l[b]);
               proximal = MathMax(proximal, MathMax(x.o[b], x.c[b]));
              }
            if(proximal > distal && x.c[e] > proximal)
              {
               ArrayResize(zones, count + 1, 16);
               zones[count].side = NK_BUY;
               zones[count].distal = distal;
               zones[count].proximal = proximal;
               zones[count].impulse = e;
               count++;
              }
           }
         else
           {
            //--- drop out of the base: supply
            double distal = -DBL_MAX, proximal = DBL_MAX;
            for(int b = first; b < e; b++)
              {
               distal = MathMax(distal, x.h[b]);
               proximal = MathMin(proximal, MathMin(x.o[b], x.c[b]));
              }
            if(proximal < distal && x.c[e] < proximal)
              {
               ArrayResize(zones, count + 1, 16);
               zones[count].side = NK_SELL;
               zones[count].distal = distal;
               zones[count].proximal = proximal;
               zones[count].impulse = e;
               count++;
              }
           }
        }
      return(count);
     }
  };

#endif // NEKE_ZONES_MQH
