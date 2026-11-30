//+------------------------------------------------------------------+
//| Manage.mqh: exits and stop management shared by live trades,     |
//| paper trades and the tests (PRD 7.6).                            |
//| Reference, rule for rule: bot/fills.py (resolve_bar_exit,        |
//| managed_sl, TradeManager, exit_label, stop_label).               |
//| Bars carry bid prices. Buys exit at bid, sells at ask = bid +    |
//| spread. When one bar holds both the stop and the target the stop |
//| is taken first.                                                  |
//+------------------------------------------------------------------+
#ifndef NEKE_MANAGE_MQH
#define NEKE_MANAGE_MQH

#include "Types.mqh"

#define NK_PRICE_EPS 1e-9

bool NkSamePrice(const double a, const double b)
  {
   return(MathAbs(a - b) < NK_PRICE_EPS);
  }

//--- where the trade stands in R at `price` (the closing price: bid for a buy, ask for a sell)
double NkProfitR(const int side, const double entry, const double initial_sl, const double price)
  {
   double risk = MathAbs(entry - initial_sl);
   return(risk > 0 ? (price - entry) * side / risk : 0.0);
  }

double NkRMultiple(const int side, const double entry, const double exit_price, const double initial_sl)
  {
   double risk = MathAbs(entry - initial_sl);
   if(!(risk > 0))
      return(0.0);
   return((exit_price - entry) * side / risk);
  }

//--- exit inside one bar. `spread` is in price units; `open_bid` lets a gap fill past the stop.
//    Returns true with reason "sl" or "tp" and the fill price.
bool NkResolveBarExit(const int side, const double sl, const double tp, const double high_bid,
                      const double low_bid, const double spread, const double open_bid, string &reason,
                      double &price)
  {
   bool hit_sl, hit_tp, gapped;
   double op;
   if(side == NK_BUY)
     {
      op = open_bid;
      hit_sl = (sl > 0 && low_bid <= sl);
      hit_tp = (tp > 0 && high_bid >= tp);
      gapped = (sl > 0 && op > 0 && op <= sl);
     }
   else
     {
      double hi = high_bid + spread, lo = low_bid + spread;
      op = (open_bid > 0) ? open_bid + spread : 0.0;
      hit_sl = (sl > 0 && hi >= sl);
      hit_tp = (tp > 0 && lo <= tp);
      gapped = (sl > 0 && op > 0 && op >= sl);
     }
   if(hit_sl)
     {
      reason = "sl";
      price = gapped ? op : sl;
      return(true);
     }
   if(hit_tp)
     {
      reason = "tp";
      price = tp;
      return(true);
     }
   return(false);
  }

//--- exit at the current quote
bool NkResolveTickExit(const int side, const double sl, const double tp, const double bid, const double ask,
                       string &reason, double &price)
  {
   double px = (side == NK_BUY) ? bid : ask;
   if(side == NK_BUY)
     {
      if(sl > 0 && px <= sl)
        {
         reason = "sl";
         price = px;
         return(true);
        }
      if(tp > 0 && px >= tp)
        {
         reason = "tp";
         price = tp;
         return(true);
        }
     }
   else
     {
      if(sl > 0 && px >= sl)
        {
         reason = "sl";
         price = px;
         return(true);
        }
      if(tp > 0 && px <= tp)
        {
         reason = "tp";
         price = tp;
         return(true);
        }
     }
   return(false);
  }

//--- new stop for the break-even / trailing rules, only ever moving in the trade's favour.
//    breakeven_at_r 0 = off; trail_distance 0 = no trailing now; trail_after_r 0 = trail at once.
bool NkManagedSl(const int side, const double entry, const double initial_sl, const double current_sl,
                 const double price, const double breakeven_at_r, const double trail_distance,
                 const double trail_after_r, double &new_sl)
  {
   double risk = MathAbs(entry - initial_sl);
   if(!(risk > 0))
      return(false);
   double profit_r = (price - entry) * side / risk;
   bool have = false;
   double best = 0.0;
   if(breakeven_at_r > 0 && profit_r >= breakeven_at_r)
     {
      best = entry;
      have = true;
     }
   if(trail_distance > 0 && (!(trail_after_r > 0) || profit_r >= trail_after_r))
     {
      double trailed = price - side * trail_distance;
      if(!have || (side == NK_BUY ? trailed > best : trailed < best))
         best = trailed;
      have = true;
     }
   if(!have)
      return(false);
   bool improves = (side == NK_BUY) ? (best > current_sl) : (best < current_sl);
   if(!improves)
      return(false);
   new_sl = best;
   return(true);
  }

//--- the price at which partial_tp_r R of profit is reached
double NkPartialLevel(const int side, const double entry, const double initial_sl, const double partial_tp_r)
  {
   return(entry + side * partial_tp_r * MathAbs(entry - initial_sl));
  }

//--- did the bar reach the partial take-profit level (a buy on the bid high, a sell on the ask low)
bool NkPartialHit(const int side, const double level, const double high_bid, const double low_bid,
                  const double spread)
  {
   return(side == NK_BUY ? high_bid >= level : low_bid + spread <= level);
  }

//--- one exit price for a trade closed in two parts
double NkBlendedExit(const bool partial_done, const double partial_price, const double fraction,
                     const double exit_price)
  {
   return(partial_done ? fraction * partial_price + (1.0 - fraction) * exit_price : exit_price);
  }

//--- why a stop-out happened: the original stop ("sl"), the stop moved to the entry ("be") or a trailed stop
string NkExitLabel(const double entry, const double initial_sl, const double sl)
  {
   if(NkSamePrice(sl, initial_sl))
      return("sl");
   return(NkSamePrice(sl, entry) ? "be" : "trail");
  }

//--- the exit reason of a live trade the broker closed at its stop: "be" or "trail" when the EA had moved the
//    stop in the trade's favour, else `reason` unchanged. A stop widened by hand stays "sl".
string NkStopLabel(const int side, const double entry, const double initial_sl, const double sl,
                   const string reason)
  {
   if(reason != "sl" || !(sl > 0) || !(initial_sl > 0) || (sl - initial_sl) * side <= 0)
      return(reason);
   return(NkExitLabel(entry, initial_sl, sl));
  }

//--- the management of one open trade after a closed M1 bar that hit neither stop nor target: the stale check,
//    once, then break-even and trailing (EA-FR-27). `close_px`: the bar's closing price on the closing side
//    (bid for a buy, bid + spread for a sell); `atr_now`: the ATR of the engine's timeframe known at `bar_end`
//    (NK_NA: no trailing yet). Returns "stale" when the trade is to be closed at `close_px` now; else "" with
//    t.sl moved when the rules moved it.
string NkManagerAfterBar(NkTrade &t, const NkManagement &m, const datetime bar_end, const double close_px,
                         const double atr_now, const int digits)
  {
   if(m.stale_after_bars > 0 && !t.stale_checked && bar_end >= t.open_time + m.stale_after_bars * t.tf_seconds)
     {
      t.stale_checked = true;                // once: a trade in profit at the check runs on
      if(NkProfitR(t.side, t.entry, t.initial_sl, close_px) < m.stale_min_r)
         return("stale");
     }
   if(!(m.breakeven_at_r > 0) && !(m.trail_atr_mult > 0))
      return("");
   bool atr_ok = (!NkIsNA(atr_now) && atr_now > 0);
   double trail = (m.trail_atr_mult > 0 && atr_ok) ? atr_now * m.trail_atr_mult : 0.0;
   double new_sl = 0.0;
   if(NkManagedSl(t.side, t.entry, t.initial_sl, t.sl, close_px, m.breakeven_at_r, trail, m.trail_after_r, new_sl))
     {
      new_sl = NkRound(new_sl, digits);
      double min_step = (m.min_step_r > 0 ? m.min_step_r : 0.0) * MathAbs(t.entry - t.initial_sl);
      if(MathAbs(new_sl - t.sl) >= min_step - NK_PRICE_EPS)
         t.sl = new_sl;
     }
   return("");
  }

//--- one closed M1 bar of a paper trade (EA-FR-36; reference: bot/paper.py _update_one, the backtester's
//    _simulate_exit): stop and target first (stop first when the bar holds both), the partial take-profit,
//    then the manager. Returns true when the trade is closed, with the label, the raw exit price (before the
//    partial blend) and the time. `spread` is the bar's spread in price units.
bool NkPaperBar(NkTrade &t, const NkManagement &m, const datetime bar_open, const double open_bid,
                const double high_bid, const double low_bid, const double close_bid, const double spread,
                const double atr_now, const int digits, string &label, double &price, datetime &when)
  {
   string hit = "";
   double hit_price = 0.0;
   bool is_hit = NkResolveBarExit(t.side, t.sl, t.tp, high_bid, low_bid, spread, open_bid, hit, hit_price);
   //--- how far it went for and against the trade, in R of the initial stop
   double risk = MathAbs(t.entry - t.initial_sl);
   if(risk > 0)
     {
      double fav = (t.side == NK_BUY) ? (high_bid - t.entry) : (t.entry - (low_bid + spread));
      double adv = (t.side == NK_BUY) ? (t.entry - low_bid) : ((high_bid + spread) - t.entry);
      t.mfe_r = MathMax(t.mfe_r, fav / risk);
      t.mae_r = MathMax(t.mae_r, adv / risk);
     }
   if(m.partial_tp_r > 0 && !t.partial_done && !(is_hit && hit != "tp"))
     {
      double level = NkPartialLevel(t.side, t.entry, t.initial_sl, m.partial_tp_r);
      if(NkPartialHit(t.side, level, high_bid, low_bid, spread))
        {
         t.partial_done = true;
         t.partial_price = level;
        }
     }
   if(is_hit)
     {
      label = (hit == "sl") ? NkExitLabel(t.entry, t.initial_sl, t.sl) : "tp";
      price = hit_price;
      when = bar_open + 59;
      return(true);
     }
   if(!NkManagementEnabled(m))
      return(false);
   double close_px = close_bid + (t.side == NK_SELL ? spread : 0.0);
   datetime bar_end = bar_open + 60;
   if(NkManagerAfterBar(t, m, bar_end, close_px, atr_now, digits) == "stale")
     {
      label = "stale";
      price = close_px;
      when = bar_open + 59;
      return(true);
     }
   return(false);
  }

//+------------------------------------------------------------------+
//| Group exits (EA-FR-56, PRD 16 B39): several positions of the EA  |
//| on one symbol and one side, looked at together. No reference:    |
//| the old bot held one position a symbol. Mirror:                  |
//| tools/mirror/manage.py.                                          |
//+------------------------------------------------------------------+
//--- one position of a group
struct NkGroupLeg
  {
   double            open_price;
   double            volume;      // lots it still holds
   double            risk_money;  // what it risked at its first stop
   double            net;         // floating profit + swap now, money
   double            swap;        // the swap part of `net`
  };

//--- the group's result in R: what its positions have made together, over what they risked at their first
//    stops together. 0 when that risk is unknown
double NkGroupR(const NkGroupLeg &legs[], const int n)
  {
   double net = 0.0, risk = 0.0;
   for(int i = 0; i < n; i++)
     {
      net += legs[i].net;
      risk += legs[i].risk_money;
     }
   return(risk > 0 ? net / risk : 0.0);
  }

//--- what the total take-profit and stop-loss ask for at this result: "group_tp", "group_sl" or "" (0 = off)
string NkGroupExit(const double group_r, const double take_profit_r, const double stop_loss_r)
  {
   if(take_profit_r > 0 && group_r >= take_profit_r)
      return("group_tp");
   if(stop_loss_r > 0 && group_r <= -stop_loss_r)
      return("group_sl");
   return("");
  }

//--- the gain the lock holds at this result, in R; NK_NA while the group has not reached lock_at_r (or the
//    lock is off). At lock_at_r the lock is lock_r, and it follows the result up at that same distance
double NkGroupLockR(const double group_r, const double lock_at_r, const double lock_r)
  {
   if(!(lock_at_r > 0) || group_r < lock_at_r)
      return(NK_NA);
   return(group_r - (lock_at_r - lock_r));
  }

//--- the one price at which the group, closed there together, makes target_r: the stop the lock asks for.
//    `tick_value` / `tick_size` is the money one lot makes per unit of price. NK_NA when it cannot be told
double NkGroupLockPrice(const int side, const NkGroupLeg &legs[], const int n, const double target_r,
                        const double tick_size, const double tick_value)
  {
   double risk = 0.0, volume = 0.0, volume_open = 0.0, swap = 0.0;
   for(int i = 0; i < n; i++)
     {
      risk += legs[i].risk_money;
      volume += legs[i].volume;
      volume_open += legs[i].volume * legs[i].open_price;
      swap += legs[i].swap;
     }
   if(!(risk > 0) || !(volume > 0) || !(tick_size > 0) || !(tick_value > 0))
      return(NK_NA);
   double per_price = tick_value / tick_size;
   //--- target_r x risk = side x per_price x (price x volume - volume_open) + swap
   return(((target_r * risk - swap) / (side * per_price) + volume_open) / volume);
  }

//--- is `price` a better stop than `current_sl` for this side (a higher one for a buy, a lower one for a sell)
bool NkStopImproves(const int side, const double current_sl, const double price)
  {
   if(!(current_sl > 0))
      return(true);
   return((price - current_sl) * side > NK_PRICE_EPS);
  }

#endif // NEKE_MANAGE_MQH
