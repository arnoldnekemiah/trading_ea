//+------------------------------------------------------------------+
//| Indicators.mqh: Wilder ATR, EMA, ATR percentile rank, confirmed  |
//| swings and the higher-timeframe trend (PRD 7.2 definitions).     |
//| Own implementations: iATR / iMA are not used, so the values are  |
//| the reference's (bot/indicators.py, bot/strategies/structure.py).|
//| Every value at bar t uses bars <= t only.                        |
//+------------------------------------------------------------------+
#ifndef NEKE_INDICATORS_MQH
#define NEKE_INDICATORS_MQH

#include "Types.mqh"
#include "Bars.mqh"

#define NK_HTF_PERIOD 50

//--- true range: max(high - low, |high - prevClose|, |low - prevClose|); the first bar is high - low
double NkTrueRange(const CBarCtx &x, const int i)
  {
   double hl = x.h[i] - x.l[i];
   if(i == 0)
      return(hl);
   double a = MathAbs(x.h[i] - x.c[i - 1]);
   double b = MathAbs(x.l[i] - x.c[i - 1]);
   return(MathMax(hl, MathMax(a, b)));
  }

//--- ATR(period), Wilder smoothing, seeded with the first bar's true range, valid after `period` bars
void NkAtr(const CBarCtx &x, const int period, double &out[])
  {
   ArrayResize(out, x.n);
   double prev = 0.0;
   for(int i = 0; i < x.n; i++)
     {
      double tr = NkTrueRange(x, i);
      double v = (i == 0) ? tr : prev + (tr - prev) / period;
      prev = v;
      out[i] = (i + 1 >= period) ? v : NK_NA;
     }
  }

//--- EMA(period) of a series, alpha = 2 / (period + 1), seeded with the first value, valid after `period` values
void NkEmaOf(const double &src[], const int count, const int period, double &out[])
  {
   ArrayResize(out, count);
   double alpha = 2.0 / (period + 1.0);
   double prev = 0.0;
   for(int i = 0; i < count; i++)
     {
      double v = (i == 0) ? src[i] : prev + alpha * (src[i] - prev);
      prev = v;
      out[i] = (i + 1 >= period) ? v : NK_NA;
     }
  }

void NkEma(const CBarCtx &x, const int period, double &out[])
  {
   NkEmaOf(x.c, x.n, period, out);
  }

//--- percentile rank (0-100) of each ATR among the last `lookback` ATR values including itself (ties share the
//    average rank); NK_NA until max(lookback / 4, 5) values exist
void NkAtrPercentile(const double &atr[], const int count, const int lookback, double &out[])
  {
   ArrayResize(out, count);
   int min_periods = MathMax(lookback / 4, 5);
   for(int i = 0; i < count; i++)
     {
      out[i] = NK_NA;
      if(NkIsNA(atr[i]))
         continue;
      int from = MathMax(0, i - lookback + 1);
      int have = 0, less = 0, equal = 0;
      double cur = atr[i];
      for(int k = from; k <= i; k++)
        {
         if(NkIsNA(atr[k]))
            continue;
         have++;
         if(atr[k] < cur)
            less++;
         else
            if(atr[k] == cur)
               equal++;
        }
      if(have < min_periods)
         continue;
      double rank = less + (equal + 1) / 2.0;
      out[i] = rank / have * 100.0;
     }
  }

//--- level of the most recent CONFIRMED swing high / low at each bar. A swing high at j is the highest high of
//    bars j-k..j+k; it is known only at bar j+k and carried forward from there.
void NkConfirmedSwings(const CBarCtx &x, const int k, double &sh[], double &sl[])
  {
   ArrayResize(sh, x.n);
   ArrayResize(sl, x.n);
   double last_h = NK_NA, last_l = NK_NA;
   for(int t = 0; t < x.n; t++)
     {
      int j = t - k;                       // the bar that can be confirmed now
      if(j - k >= 0)
        {
         double hi = -DBL_MAX, lo = DBL_MAX;
         for(int q = j - k; q <= j + k; q++)
           {
            if(x.h[q] > hi)
               hi = x.h[q];
            if(x.l[q] < lo)
               lo = x.l[q];
           }
         if(x.h[j] == hi)
            last_h = x.h[j];
         if(x.l[j] == lo)
            last_l = x.l[j];
        }
      sh[t] = last_h;
      sl[t] = last_l;
     }
  }

//--- higher-timeframe trend: +1 / -1 when the close of the last CLOSED H1 / H4 bar (built from these bars on
//    the UTC clock) is above / below its EMA(50); 0 while warming up. A bar sees only higher-timeframe bars
//    that closed by its own close.
void NkHtfTrend(const CBarCtx &x, const ENUM_NK_HTF rule, double &out[])
  {
   ArrayResize(out, x.n);
   ArrayInitialize(out, 0.0);
   if(rule == NK_HTF_NONE || x.n == 0)
      return;
   int freq = (rule == NK_HTF_H1) ? 3600 : 4 * 3600;
   //--- the last close of every bucket that has bars
   datetime bucket[];
   double last[];
   int m = 0;
   ArrayResize(bucket, x.n);
   ArrayResize(last, x.n);
   for(int i = 0; i < x.n; i++)
     {
      datetime b = x.t[i] - (x.t[i] % freq);
      if(m == 0 || bucket[m - 1] != b)
        {
         bucket[m] = b;
         last[m] = x.c[i];
         m++;
        }
      else
         last[m - 1] = x.c[i];
     }
   double e[];
   NkEmaOf(last, m, NK_HTF_PERIOD, e);
   //--- each bar takes the newest bucket that closed by the bar's own close
   int j = -1;
   for(int i = 0; i < x.n; i++)
     {
      datetime close_t = x.t[i] + x.tf_s;
      while(j + 1 < m && bucket[j + 1] + freq <= close_t)
         j++;
      if(j < 0 || NkIsNA(e[j]))
         continue;
      if(last[j] > e[j])
         out[i] = 1.0;
      else
         if(last[j] < e[j])
            out[i] = -1.0;
     }
  }

//--- bars needed to warm the higher-timeframe EMA up (3 x its period)
int NkHtfBars(const ENUM_NK_HTF rule, const int tf_s)
  {
   if(rule == NK_HTF_NONE || tf_s <= 0)
      return(0);
   int freq = (rule == NK_HTF_H1) ? 3600 : 4 * 3600;
   return(3 * NK_HTF_PERIOD * freq / tf_s);
  }

//--- why the bigger-trend filter skips a signal, "" when it does not
string NkHtfBlock(const ENUM_NK_HTF rule, const int side, const double value)
  {
   if(rule == NK_HTF_NONE)
      return("");
   string name = (rule == NK_HTF_H1) ? "H1" : "H4";
   if(value == 0.0)
      return(name + " trend warming up");
   if((int)value == side)
      return("");
   return("against the " + name + " trend");
  }

//--- current ATR over the median ATR of the bars (adaptive risk, EA-FR-26; reference: bot/indicators.py
//    vol_ratio). 0 when it cannot be told.
double NkVolRatio(const double &atr[], const int count)
  {
   double vals[];
   int m = 0;
   ArrayResize(vals, count);
   for(int i = 0; i < count; i++)
      if(!NkIsNA(atr[i]))
         vals[m++] = atr[i];
   if(m == 0)
      return(0.0);
   double current = vals[m - 1];
   ArrayResize(vals, m);
   ArraySort(vals);
   double median = (m % 2 == 1) ? vals[m / 2] : (vals[m / 2 - 1] + vals[m / 2]) / 2.0;
   if(!(median > 0))
      return(0.0);
   return(NormalizeDouble(current / median, 3));
  }

//--- the ATR known at a moment: the value of the last bar that had closed by then (reference: AtrAsOf)
double NkAtrAsOf(const CBarCtx &x, const double &atr[], const datetime when_utc)
  {
   //--- the last bar with open + tf <= when
   int j = x.UpperBound(when_utc - x.tf_s) - 1;
   if(j < 0 || j >= x.n)
      return(NK_NA);
   return(atr[j]);
  }

#endif // NEKE_INDICATORS_MQH
