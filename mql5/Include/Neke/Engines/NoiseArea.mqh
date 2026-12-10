//+------------------------------------------------------------------+
//| NoiseArea.mqh: engine E7, the noise area on US index CFDs        |
//| (PRD 16 B55; the rule of B53 K1B: Zarattini, Aziz, Barbon 2024). |
//| One-minute bars; the New York cash session 09:30-16:00.          |
//| It has no reference in trading_bot: its twin is the Python       |
//| mirror (tools/mirror/engines.py NoiseArea), checked against the  |
//| research code that judged the rule                               |
//| (tools/research/index_intraday.py noise_area).                   |
//| EXPERIMENTAL: "not refuted" by B53; it has not passed the gate.  |
//|                                                                  |
//| The day's move is |price / the day's open - 1|; sigma(t) is its  |
//| average at minute t over the 14 full sessions before today. The  |
//| bands: max(open, close before) x (1 + sigma), min(...) x         |
//| (1 - sigma). Looked at every half hour from 10:00 to 15:30: buy  |
//| above the upper band and the VWAP, sell below the lower band and |
//| the VWAP; out at a look where it is no longer beyond both (a rule|
//| exit), at the opposite band of the entry (the stop), or at 16:00.|
//+------------------------------------------------------------------+
#ifndef NEKE_NOISE_AREA_MQH
#define NEKE_NOISE_AREA_MQH

#include "Engine.mqh"

#define NK_NA_LOOKBACK     14       // full sessions in sigma (the paper's)
#define NK_NA_STEP         30       // minutes between looks (the paper's)
#define NK_NA_OPEN_MIN     570      // 09:30 New York
#define NK_NA_LENGTH       390      // minutes to 16:00
#define NK_NA_FULL_MIN     300      // a past session counts with this many of its minutes (B53)
#define NK_NA_TARGET_R     3.0      // the target every order carries (B55)

//--- what the rule does at a look (CBarCtx.na_why)
#define NK_NA_NOT_LOOK     0        // not a look of a session the rule trades
#define NK_NA_NO_OPEN      1        // today has no 09:30 bar
#define NK_NA_SHORT_DAY    2        // a US market holiday or early close
#define NK_NA_HISTORY      3        // fewer than 14 full sessions before today
#define NK_NA_INSIDE       4        // flat, and the price is not beyond a band and the VWAP
#define NK_NA_HOLDING      5        // the rule is in a position: no new one
#define NK_NA_OPENS        6        // the rule opens a position here

class CNkNoiseArea : public CNkEngine
  {
public:
                     CNkNoiseArea(void)
     {
      kind = NK_ENGINE_NOISE_AREA;
      tf = PERIOD_M1;
      trades_per_day = 12;                 // at most one entry a look
     }

   virtual string    ReferenceName(void) const { return("noise_area"); }
   //--- 15 sessions of one-minute bars and the nights and weekends between them
   virtual int       HistoryBars(void) const { return(40000); }
   virtual bool      HasRuleExits(void) const { return(true); }

   //--- the bars that close at 10:00, 10:30 ... 15:30 New York, Monday to Friday
   virtual bool      Wants(const datetime bar_open_utc) const
     {
      datetime close = bar_open_utc + 60;
      int m = NkClockMinutes(close, NK_TZ_NEWYORK);
      if(m < NK_NA_OPEN_MIN + NK_NA_STEP || m > NK_NA_OPEN_MIN + NK_NA_LENGTH - NK_NA_STEP
         || (m - NK_NA_OPEN_MIN) % NK_NA_STEP != 0)
         return(false);
      int dow = NkDayOfWeek(NkUtcToLocal(close, NK_TZ_NEWYORK));
      return(dow >= 1 && dow <= 5);
     }

   virtual string    Validate(void) const
     {
      if(tf != PERIOD_M1)
         return(label + ": runs on M1 bars only");
      return("");
     }

   virtual string    ParamsJson(void) const
     {
      return(StringFormat("{\"lookback\":%d,\"step\":%d,\"session\":\"09:30-16:00 America/New_York\",\"min_minutes\":%d,"
                          "\"target_r\":%s,\"vwap\":\"tick volume\"}", NK_NA_LOOKBACK, NK_NA_STEP, NK_NA_FULL_MIN,
                          NkJsonNum(NK_NA_TARGET_R)));
     }

   //--- everything a decision reads, for every bar at once. What is stored at a bar reads no later bar
   virtual void      Prepare(CBarCtx &x) const
     {
      int n = x.n;
      ArrayResize(x.ns_of, n);
      ArrayResize(x.ns_min, n);
      ArrayResize(x.na_upper, n);
      ArrayResize(x.na_lower, n);
      ArrayResize(x.na_vwap, n);
      ArrayResize(x.na_price, n);
      ArrayResize(x.na_side, n);
      ArrayResize(x.na_why, n);
      ArrayResize(x.na_since, n);
      ArrayInitialize(x.na_upper, NK_NA);
      ArrayInitialize(x.na_lower, NK_NA);
      ArrayInitialize(x.na_vwap, NK_NA);
      ArrayInitialize(x.na_price, NK_NA);
      ArrayInitialize(x.na_side, 0);
      ArrayInitialize(x.na_why, NK_NA_NOT_LOOK);
      ArrayInitialize(x.na_since, -1);
      //--- 1. the sessions: each bar's New York date and minute from 09:30
      datetime day_of[];
      int first_bar[];
      int sessions = 0;
      datetime current = -1;
      for(int k = 0; k < n; k++)
        {
         datetime local = NkUtcToLocal(x.t[k], NK_TZ_NEWYORK);
         int minute = (int)((local % NK_DAY_S) / 60) - NK_NA_OPEN_MIN;
         x.ns_of[k] = -1;
         x.ns_min[k] = -1;
         if(minute < 0 || minute >= NK_NA_LENGTH)
            continue;
         datetime day = local - (local % NK_DAY_S);
         if(day != current)
           {
            current = day;
            ArrayResize(day_of, sessions + 1);
            ArrayResize(first_bar, sessions + 1);
            day_of[sessions] = day;
            first_bar[sessions] = k;
            sessions++;
           }
         x.ns_of[k] = sessions - 1;
         x.ns_min[k] = minute;
        }
      ArrayResize(x.ns_close_utc, sessions);
      //--- 2. each session's minutes: the newest close at each minute, the newest spread above 0 (carried over from
      //    the session before), and the VWAP of tick volume
      int cells = sessions * NK_NA_LENGTH;
      double last[];
      double spread[];
      double vwap[];
      int bar_at[];
      ArrayResize(last, cells);
      ArrayResize(spread, cells);
      ArrayResize(vwap, cells);
      ArrayResize(bar_at, cells);
      ArrayInitialize(last, NK_NA);
      ArrayInitialize(spread, NK_NA);
      ArrayInitialize(vwap, NK_NA);
      ArrayInitialize(bar_at, -1);
      for(int k = 0; k < n; k++)
         if(x.ns_of[k] >= 0)
            bar_at[x.ns_of[k] * NK_NA_LENGTH + x.ns_min[k]] = k;
      bool has_open[];
      bool full[];
      double day_open[];
      ArrayResize(has_open, sessions);
      ArrayResize(full, sessions);
      ArrayResize(day_open, sessions);
      double carried = NK_NA;
      for(int s = 0; s < sessions; s++)
        {
         x.ns_close_utc[s] = NkLocalToUtc(day_of[s] + (NK_NA_OPEN_MIN + NK_NA_LENGTH) * 60, NK_TZ_NEWYORK);
         int count = 0;
         double price = NK_NA, pv = 0.0, vol = 0.0;
         for(int m = 0; m < NK_NA_LENGTH; m++)
           {
            int cell = s * NK_NA_LENGTH + m;
            int k = bar_at[cell];
            if(k >= 0)
              {
               count++;
               price = x.c[k];
               if(x.spread[k] > 0)
                  carried = (double)x.spread[k];
               pv += (x.h[k] + x.l[k] + x.c[k]) / 3.0 * x.v[k];
               vol += x.v[k];
              }
            last[cell] = price;
            spread[cell] = carried;
            vwap[cell] = (vol > 0) ? pv / vol : NK_NA;
           }
         has_open[s] = (bar_at[s * NK_NA_LENGTH] >= 0);
         full[s] = has_open[s] && count >= NK_NA_FULL_MIN;
         day_open[s] = has_open[s] ? x.o[bar_at[s * NK_NA_LENGTH]] : NK_NA;
        }
      //--- the first spread above 0 stands for the minutes before it (the research's back-fill)
      double first_spread = NK_NA;
      for(int cell = 0; cell < cells && NkIsNA(first_spread); cell++)
         if(!NkIsNA(spread[cell]))
            first_spread = spread[cell];
      for(int cell = 0; cell < cells && NkIsNA(spread[cell]); cell++)
         spread[cell] = first_spread;
      //--- 3. each session the rule trades: its bands at the looks, and the rule replayed look by look
      for(int s = 0; s < sessions; s++)
        {
         int why = NK_NA_NOT_LOOK;
         if(!has_open[s])
            why = NK_NA_NO_OPEN;
         else
            if(NkUsShortSession(day_of[s]))
               why = NK_NA_SHORT_DAY;
         int before[];
         int found = 0;
         ArrayResize(before, NK_NA_LOOKBACK);
         for(int b = s - 1; b >= 0 && found < NK_NA_LOOKBACK; b--)
            if(full[b])
               before[found++] = b;
         if(why == NK_NA_NOT_LOOK && found < NK_NA_LOOKBACK)
            why = NK_NA_HISTORY;
         if(why != NK_NA_NOT_LOOK)
           {
            for(int L = NK_NA_STEP - 1; L < NK_NA_LENGTH - NK_NA_STEP; L += NK_NA_STEP)
              {
               int k = bar_at[s * NK_NA_LENGTH + L];
               if(k >= 0)
                  x.na_why[k] = why;
              }
            continue;
           }
         double prev_close = last[before[0] * NK_NA_LENGTH + NK_NA_LENGTH - 1];
         double hi_base = MathMax(day_open[s], prev_close);
         double lo_base = MathMin(day_open[s], prev_close);
         int side = 0, since = -1, prev = NK_NA_STEP - 1;
         double stop = 0.0;
         for(int L = NK_NA_STEP - 1; L < NK_NA_LENGTH - NK_NA_STEP; L += NK_NA_STEP)
           {
            int cell = s * NK_NA_LENGTH + L;
            //--- the stop, touched on a minute after the last look: the bid's low for a buy, the ask's high for a sell
            if(side != 0)
               for(int m = prev + 1; m <= L; m++)
                 {
                  int k = bar_at[s * NK_NA_LENGTH + m];
                  if(k < 0)
                     continue;
                  double cost = spread[s * NK_NA_LENGTH + m] * x.point;
                  if((side > 0 && x.l[k] <= stop) || (side < 0 && x.h[k] + cost >= stop))
                    {
                     side = 0;
                     break;
                    }
                 }
            prev = L;
            double sigma = 0.0;
            for(int b = 0; b < NK_NA_LOOKBACK; b++)
               sigma += MathAbs(last[before[b] * NK_NA_LENGTH + L] / day_open[before[b]] - 1.0);
            sigma /= NK_NA_LOOKBACK;
            double upper = hi_base * (1.0 + sigma);
            double lower = lo_base * (1.0 - sigma);
            double mean = vwap[cell];
            double up_stop = NkIsNA(mean) ? upper : MathMax(upper, mean);
            double lo_stop = NkIsNA(mean) ? lower : MathMin(lower, mean);
            double price = last[cell];
            int k = bar_at[cell];
            if(k >= 0)
              {
               x.na_upper[k] = upper;
               x.na_lower[k] = lower;
               x.na_vwap[k] = mean;
               x.na_price[k] = price;
               x.na_why[k] = NK_NA_INSIDE;
              }
            if(NkIsNA(price))
               continue;
            if(side != 0 && (side > 0 ? price <= up_stop : price >= lo_stop))
               side = 0;                      // the rule's own exit at this look
            if(side != 0)
              {
               if(k >= 0)
                 {
                  x.na_why[k] = NK_NA_HOLDING;
                  x.na_since[k] = since;
                 }
               continue;
              }
            if(price > up_stop)
              {
               side = NK_BUY;
               stop = lower;
              }
            else
               if(price < lo_stop)
                 {
                  side = NK_SELL;
                  stop = upper;
                 }
            if(side != 0)
              {
               since = L;
               if(k >= 0)
                 {
                  x.na_side[k] = side;
                  x.na_why[k] = NK_NA_OPENS;
                 }
              }
           }
        }
     }

   virtual void      Evaluate(const CBarCtx &x, const int i, const NkTick &tick, const NkSpec &spec,
                              NkDecision &d) const
     {
      if(i < 0 || i >= x.n || !Wants(x.t[i]))
        {
         NkDecisionNone(d, "outside the looks");
         return;
        }
      int why = x.na_why[i];
      switch(why)
        {
         case NK_NA_NOT_LOOK:
            NkDecisionNone(d, "outside the looks");
            return;
         case NK_NA_NO_OPEN:
            NkDecisionNone(d, "no 09:30 bar today");
            return;
         case NK_NA_SHORT_DAY:
            NkDecisionNone(d, "outside session: a US market holiday or early close");
            return;
         case NK_NA_HISTORY:
            NkDecisionNone(d, "not enough history: fewer than 14 full sessions");
            return;
         case NK_NA_INSIDE:
            NkDecisionNone(d, StringFormat("inside the noise area (%s to %s, VWAP %s)", NkNum(x.na_lower[i], spec.digits),
                                           NkNum(x.na_upper[i], spec.digits),
                                           (NkIsNA(x.na_vwap[i]) ? "none" : NkNum(x.na_vwap[i], spec.digits))));
            return;
         case NK_NA_HOLDING:
            NkDecisionNone(d, "the rule is in a position since " + NkHHMM(NK_NA_OPEN_MIN + x.na_since[i] + 1));
            return;
        }
      int side = x.na_side[i];
      double entry = (side == NK_BUY) ? tick.ask : tick.bid;
      double sl = (side == NK_BUY) ? x.na_lower[i] : x.na_upper[i];
      double risk = (entry - sl) * side;
      if(!(risk > 0))
        {
         NkDecisionNone(d, "price beyond the stop");
         return;
        }
      double tp = entry + side * NK_NA_TARGET_R * risk;
      datetime expires = x.ns_close_utc[x.ns_of[i]];
      NkSignalClear(d.signal);
      d.signal.base = spec.base;
      d.signal.symbol = spec.name;
      d.signal.side = side;
      d.signal.entry = NkRound(entry, spec.digits);
      d.signal.sl = NkRound(sl, spec.digits);
      d.signal.tp = NkRound(tp, spec.digits);
      d.signal.bar_time = x.t[i];
      d.signal.created = tick.time;
      d.signal.expires = expires;
      d.signal.reason = StringFormat("noise area %s: price %s the band %s and the VWAP %s", NkSideName(side),
                                     (side == NK_BUY ? "above" : "below"),
                                     NkNum(side == NK_BUY ? x.na_upper[i] : x.na_lower[i], spec.digits),
                                     (NkIsNA(x.na_vwap[i]) ? "none" : NkNum(x.na_vwap[i], spec.digits)));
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

   //--- the rule's exit at a look: a buy when the price is no longer above both the band and the VWAP, a sell when
   //    it is no longer below both
   virtual bool      ExitNow(const CBarCtx &x, const int i, const int side, const datetime open_utc, string &why) const
     {
      why = "";
      if(i < 0 || i >= x.n || !Wants(x.t[i]) || NkIsNA(x.na_price[i]) || NkIsNA(x.na_upper[i]))
         return(false);
      double mean = x.na_vwap[i];
      if(side == NK_BUY)
        {
         double level = NkIsNA(mean) ? x.na_upper[i] : MathMax(x.na_upper[i], mean);
         if(x.na_price[i] > level)
            return(false);
         why = StringFormat("noise area: price %s no longer above the band and the VWAP (%s)", NkNum(x.na_price[i], 8),
                            NkNum(level, 8));
         return(true);
        }
      double level = NkIsNA(mean) ? x.na_lower[i] : MathMin(x.na_lower[i], mean);
      if(x.na_price[i] < level)
         return(false);
      why = StringFormat("noise area: price %s no longer below the band and the VWAP (%s)", NkNum(x.na_price[i], 8),
                         NkNum(level, 8));
      return(true);
     }
  };

#endif // NEKE_NOISE_AREA_MQH
