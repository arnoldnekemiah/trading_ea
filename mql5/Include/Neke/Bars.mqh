//+------------------------------------------------------------------+
//| Bars.mqh: closed bars per symbol and timeframe, new-bar          |
//| detection and searching by time (PRD 6.3, product principle 4).  |
//| Bars are bid OHLC with UTC open times, oldest first.             |
//+------------------------------------------------------------------+
#ifndef NEKE_BARS_MQH
#define NEKE_BARS_MQH

#include "Types.mqh"
#include "Clock.mqh"

//--- the arrays an engine decides on (the reference's "context"); index n-1 is the newest closed bar
class CBarCtx
  {
public:
   int               n;
   int               tf_s;          // bar length in seconds
   datetime          t[];           // UTC open time
   double            o[];
   double            h[];
   double            l[];
   double            c[];
   int               spread[];      // points
   double            v[];           // tick volume (the volume-profile engine)
   //--- indicators, filled by the engine's Prepare()
   double            atr[];
   double            ema[];
   double            ema2[];        // E6: the slow EMA
   double            htf[];         // +1 / -1 / 0
   double            pct[];         // ATR percentile rank 0..100, NK_NA while warming up
   double            sh[];          // last confirmed swing high, NK_NA before the first
   double            sl[];          // last confirmed swing low
   bool              impulse[];     // zone engines: candidate impulse bars
   //--- volume profile: the levels of the latest profile complete before the bar, and the first bar of its session
   double            vp_poc[];
   double            vp_vah[];
   double            vp_val[];
   double            vp_zlo[];
   double            vp_zhi[];
   double            vp_pclose[];
   double            vp_poc1[];
   double            vp_poc2[];
   int               vp_pid[];
   int               vp_seg[];

                     CBarCtx(void) { n = 0; tf_s = 300; }

   void              Resize(const int count)
     {
      n = count;
      ArrayResize(t, count);
      ArrayResize(o, count);
      ArrayResize(h, count);
      ArrayResize(l, count);
      ArrayResize(c, count);
      ArrayResize(spread, count);
      ArrayResize(v, count);
     }

   //--- index of the first bar whose open time is >= when (numpy searchsorted, side "left")
   int               LowerBound(const datetime when) const
     {
      int lo = 0, hi = n;
      while(lo < hi)
        {
         int mid = (lo + hi) / 2;
         if(t[mid] < when)
            lo = mid + 1;
         else
            hi = mid;
        }
      return(lo);
     }

   //--- index of the first bar whose open time is > when (searchsorted, side "right")
   int               UpperBound(const datetime when) const
     {
      int lo = 0, hi = n;
      while(lo < hi)
        {
         int mid = (lo + hi) / 2;
         if(t[mid] <= when)
            lo = mid + 1;
         else
            hi = mid;
        }
      return(lo);
     }

   double            MaxHigh(const int from, const int to_excl) const
     {
      double best = -DBL_MAX;
      for(int k = from; k < to_excl; k++)
         if(h[k] > best)
            best = h[k];
      return(best);
     }

   double            MinLow(const int from, const int to_excl) const
     {
      double best = DBL_MAX;
      for(int k = from; k < to_excl; k++)
         if(l[k] < best)
            best = l[k];
      return(best);
     }
  };

//--- the last `count` CLOSED bars of a symbol; a bar the quote clock has not passed yet is left out.
//    Returns false when the terminal has no bars for it yet.
bool NkLoadClosedBars(const string symbol, const ENUM_TIMEFRAMES tf, const int count, const CNkClock &clock,
                      CBarCtx &x)
  {
   MqlRates r[];
   ArraySetAsSeries(r, false);
   ResetLastError();
   int got = CopyRates(symbol, tf, 0, count + 1, r);
   if(got <= 0)
     {
      x.Resize(0);
      return(false);
     }
   int tf_s = PeriodSeconds(tf);
   datetime now = clock.QuoteServer();
   int keep = got;
   if(r[got - 1].time + tf_s > now)        // the newest bar has not closed yet
      keep = got - 1;
   int first = 0;
   if(keep > count)
      first = keep - count;
   x.tf_s = tf_s;
   x.Resize(keep - first);
   for(int k = first; k < keep; k++)
     {
      int j = k - first;
      x.t[j] = clock.ServerToUtc(r[k].time);
      x.o[j] = r[k].open;
      x.h[j] = r[k].high;
      x.l[j] = r[k].low;
      x.c[j] = r[k].close;
      x.spread[j] = r[k].spread;
      x.v[j] = (double)r[k].tick_volume;
     }
   return(x.n > 0);
  }

//--- closed bars whose open time (server) lies in [from_server, to_server)
bool NkLoadBarsRange(const string symbol, const ENUM_TIMEFRAMES tf, const datetime from_server,
                     const datetime to_server, const CNkClock &clock, CBarCtx &x)
  {
   MqlRates r[];
   ArraySetAsSeries(r, false);
   ResetLastError();
   x.tf_s = PeriodSeconds(tf);
   if(to_server <= from_server)
     {
      x.Resize(0);
      return(true);
     }
   int got = CopyRates(symbol, tf, from_server, to_server - 1, r);
   if(got < 0)
     {
      x.Resize(0);
      return(false);
     }
   datetime now = clock.QuoteServer();
   int keep = 0;
   for(int k = 0; k < got; k++)
      if(r[k].time >= from_server && r[k].time < to_server && r[k].time + x.tf_s <= now)
         keep++;
   x.Resize(keep);
   int j = 0;
   for(int k = 0; k < got; k++)
     {
      if(!(r[k].time >= from_server && r[k].time < to_server && r[k].time + x.tf_s <= now))
         continue;
      x.t[j] = clock.ServerToUtc(r[k].time);
      x.o[j] = r[k].open;
      x.h[j] = r[k].high;
      x.l[j] = r[k].low;
      x.c[j] = r[k].close;
      x.spread[j] = r[k].spread;
      x.v[j] = (double)r[k].tick_volume;
      j++;
     }
   return(true);
  }

//--- the open time (server) of the newest CLOSED bar; 0 when unknown. `quote_now`: CNkClock::QuoteServer()
datetime NkLastClosedBar(const string symbol, const ENUM_TIMEFRAMES tf, const datetime quote_now)
  {
   datetime times[];
   ArraySetAsSeries(times, false);
   int got = CopyTime(symbol, tf, 0, 2, times);
   if(got <= 0)
      return(0);
   int tf_s = PeriodSeconds(tf);
   if(times[got - 1] + tf_s <= quote_now)
      return(times[got - 1]);
   if(got >= 2)
      return(times[got - 2]);
   return(0);
  }

//--- the current quote; false when the terminal has none
bool NkGetTick(const string symbol, const CNkClock &clock, NkTick &tick)
  {
   MqlTick q;
   if(!SymbolInfoTick(symbol, q) || q.bid <= 0 || q.ask <= 0)
     {
      tick.bid = 0.0;
      tick.ask = 0.0;
      tick.time = 0;
      return(false);
     }
   tick.bid = q.bid;
   tick.ask = q.ask;
   tick.time = clock.ServerToUtc(q.time);
   return(true);
  }

//--- the quote a bar's close stands for: bid = close, ask = close + the bar's spread (reference: backtester)
void NkBarTick(const CBarCtx &x, const int i, const NkSpec &spec, NkTick &tick)
  {
   tick.bid = x.c[i];
   tick.ask = NkRound(x.c[i] + x.spread[i] * spec.point, spec.digits);
   tick.time = x.t[i] + x.tf_s;
  }

#endif // NEKE_BARS_MQH
