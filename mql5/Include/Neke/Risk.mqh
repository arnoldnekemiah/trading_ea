//+------------------------------------------------------------------+
//| Risk.mqh: the only place position size is computed (principle 2),|
//| the checks before every order (EA-FR-19), the loss-limit         |
//| accounting (EA-FR-20) and adaptive risk (EA-FR-26).              |
//| Reference, rule for rule: bot/risk.py.                           |
//| Pure functions: no terminal state is read here except            |
//| NkLossPerLot (OrderCalcProfit).                                  |
//+------------------------------------------------------------------+
#ifndef NEKE_RISK_MQH
#define NEKE_RISK_MQH

#include "Types.mqh"
#include "Clock.mqh"
#include "Symbols.mqh"
#include "News.mqh"

#define NK_MAX_DD_STEPS 6
#define NK_MAX_RISK_SYMBOLS 8

//--- the customer's risk settings (reference: bot/config.py RiskConfig). 0 = off where noted.
struct NkRiskConfig
  {
   double            risk_per_trade_pct;
   double            max_daily_loss_pct;
   double            max_drawdown_pct;
   double            max_weekly_loss_pct;        // 0 = off
   int               max_open_total;
   int               max_open_per_symbol;
   int               max_trades_per_symbol_per_day;
   ENUM_NK_COUNT_SCOPE trades_scope;
   ENUM_NK_TRADING_DAY trading_day;
   double            max_entry_drift_r;
   double            min_lot_max_risk_pct;       // 0 = off
   double            max_open_risk_pct;          // 0 = off
   int               max_same_currency_direction; // 0 = off
   int               spread_breach_seconds;
   bool              weekend_rule;               // forex only: crypto trades every day
   int               friday_cutoff_min;          // minutes of the UTC day
   int               sunday_open_min;
   bool              crypto_block_over_rollover; // no crypto entry whose time exit crosses the rollover (swap)
   int               rollover_utc_min;           // the broker's rollover, minutes of the UTC day; -1 = unknown
   bool              news_enabled;
   int               news_minutes_before;
   int               news_minutes_after;
   int               dd_steps;                   // adaptive risk: number of drawdown steps
   double            dd_step_at[NK_MAX_DD_STEPS];   // drawdown % from which ...
   double            dd_step_mult[NK_MAX_DD_STEPS]; // ... the risk is multiplied by this
   double            high_vol_atr_ratio;         // 0 = off
   double            high_vol_multiplier;
   datetime          drawdown_peak_since;        // UTC; 0 = all time
   int               approval_timeout_seconds;
   //--- several positions on one symbol (PRD 16 B39, B40; no reference: the old bot held one a symbol)
   bool              no_add_to_losing_group;     // no new position while those on its symbol and side lose together
   bool              group_exits;                // EA-FR-56
   double            group_take_profit_r;        // 0 = off
   double            group_stop_loss_r;          // 0 = off
   double            group_lock_at_r;            // 0 = off
   double            group_lock_r;
   //--- PRD 16 B46 (no reference): a trade whose stop-out would pass a loss limit is not opened
   bool              entry_within_loss_limits;
   //--- PRD 16 B51 (no reference: the old bot has one risk % for every symbol): a symbol's own risk %
   int               risk_symbols;               // 0 = risk_per_trade_pct for every symbol
   string            risk_symbol[NK_MAX_RISK_SYMBOLS];      // our names, upper case
   double            risk_symbol_pct[NK_MAX_RISK_SYMBOLS];
   double            least_risk_pct;             // the smallest risk % of the symbols that are traded (B50);
                                                 // 0 = not told which are: risk_per_trade_pct
  };

void NkRiskDefaults(NkRiskConfig &c)
  {
   c.risk_per_trade_pct = 0.5;
   c.max_daily_loss_pct = 2.0;
   c.max_drawdown_pct = 10.0;
   c.max_weekly_loss_pct = 0.0;
   c.max_open_total = 4;
   c.max_open_per_symbol = 1;
   c.max_trades_per_symbol_per_day = 1;
   c.trades_scope = NK_SCOPE_PAIR;
   c.trading_day = NK_DAY_UTC;
   c.max_entry_drift_r = 0.3;
   c.min_lot_max_risk_pct = 0.0;
   c.max_open_risk_pct = 0.0;
   c.max_same_currency_direction = 0;
   c.spread_breach_seconds = 120;
   c.weekend_rule = true;
   c.friday_cutoff_min = 20 * 60;
   c.sunday_open_min = 22 * 60;
   c.crypto_block_over_rollover = true;
   c.rollover_utc_min = 21 * 60;
   c.news_enabled = true;
   c.news_minutes_before = 30;
   c.news_minutes_after = 30;
   c.dd_steps = 0;
   ArrayInitialize(c.dd_step_at, 0.0);
   ArrayInitialize(c.dd_step_mult, 1.0);
   c.high_vol_atr_ratio = 0.0;
   c.high_vol_multiplier = 1.0;
   c.drawdown_peak_since = 0;
   c.approval_timeout_seconds = 300;
   //--- the reference's behaviour: one position a symbol, so no group. The EA's inputs switch these on (B39, B40)
   c.no_add_to_losing_group = false;
   c.group_exits = false;
   c.group_take_profit_r = 0.0;
   c.group_stop_loss_r = 0.0;
   c.group_lock_at_r = 0.0;
   c.group_lock_r = 0.0;
   c.entry_within_loss_limits = false;   // the reference's behaviour: a limit is read after a loss only
   c.risk_symbols = 0;                   // the reference's behaviour: one risk % for every symbol
   c.least_risk_pct = 0.0;
  }

//--- "5:0.5,10:0.25" -> drawdown steps; false when the text cannot be read
bool NkParseDrawdownSteps(const string text, NkRiskConfig &c)
  {
   c.dd_steps = 0;
   string s = text;
   StringTrimLeft(s);
   StringTrimRight(s);
   if(StringLen(s) == 0)
      return(true);
   string items[];
   int n = StringSplit(s, ',', items);
   for(int i = 0; i < n; i++)
     {
      string kv[];
      if(StringSplit(items[i], ':', kv) != 2 || c.dd_steps >= NK_MAX_DD_STEPS)
         return(false);
      double at = StringToDouble(kv[0]);
      double mult = StringToDouble(kv[1]);
      if(!(at > 0) || !(mult > 0) || mult > 1.0)
         return(false);
      c.dd_step_at[c.dd_steps] = at;
      c.dd_step_mult[c.dd_steps] = mult;
      c.dd_steps++;
     }
   return(true);
  }

//--- digits with at most one dot and at least one digit: "2", "0.25". Not "0,5", "2%", "1e2" or "-1"
bool NkPlainNumber(const string text)
  {
   int n = StringLen(text);
   int digits = 0, dots = 0;
   for(int i = 0; i < n; i++)
     {
      ushort ch = StringGetCharacter(text, i);
      if(ch >= '0' && ch <= '9')
         digits++;
      else if(ch == '.')
         dots++;
      else
         return(false);
     }
   return(digits > 0 && dots <= 1);
  }

//--- "EURUSD=2, XAUUSD=0.25" -> the risk % of the symbols it names (PRD 16 B51). "" when it reads, else what is
//    wrong with it. Strict: a number that cannot be read must not leave a symbol at another risk without a word
string NkParseRiskBySymbol(const string text, NkRiskConfig &c)
  {
   c.risk_symbols = 0;
   c.least_risk_pct = 0.0;   // a new list: which symbols are traded is told again (NkRiskTradedSymbols)
   string items[];
   int n = StringSplit(text, ',', items);
   for(int i = 0; i < n; i++)
     {
      string item = items[i];
      StringTrimLeft(item);
      StringTrimRight(item);
      if(StringLen(item) == 0)
         continue;
      string kv[];
      string name = "", value = "";
      if(StringSplit(item, '=', kv) == 2)
        {
         name = kv[0];
         value = kv[1];
         StringTrimLeft(name);
         StringTrimRight(name);
         StringToUpper(name);
         StringTrimLeft(value);
         StringTrimRight(value);
        }
      string problem = "";
      double pct = 0.0;
      if(StringLen(name) == 0 || !NkPlainNumber(value))
         problem = "\"" + item + "\" is not NAME=number, for example EURUSD=2";
      else
        {
         pct = StringToDouble(value);
         if(!(pct > 0) || pct > 100)
            problem = name + "=" + value + ": the number must be above 0 and at most 100";
        }
      for(int k = 0; k < c.risk_symbols && StringLen(problem) == 0; k++)
         if(c.risk_symbol[k] == name)
            problem = name + " is named twice";
      if(StringLen(problem) == 0 && c.risk_symbols >= NK_MAX_RISK_SYMBOLS)
         problem = StringFormat("more than %d symbols", NK_MAX_RISK_SYMBOLS);
      if(StringLen(problem) > 0)
        {
         c.risk_symbols = 0;
         return(problem);
        }
      c.risk_symbol[c.risk_symbols] = name;
      c.risk_symbol_pct[c.risk_symbols] = pct;
      c.risk_symbols++;
     }
   return("");
  }

//--- B51: a listed risk that one loss would carry past a loss limit, or that the open-risk cap could never let
//    through. "" when each fits. A number exactly at a limit fits, as a trade landing exactly on it does (B46)
string NkRiskBySymbolProblem(const NkRiskConfig &c)
  {
   for(int i = 0; i < c.risk_symbols; i++)
     {
      double pct = c.risk_symbol_pct[i];
      string head = c.risk_symbol[i] + "=" + NkNum(pct);
      if(pct > c.max_daily_loss_pct + 1e-9)
         return(head + " is above MaxDailyLossPct (" + NkNum(c.max_daily_loss_pct) + "): one loss would pass the day's limit");
      if(pct > c.max_drawdown_pct + 1e-9)
         return(head + " is above MaxDrawdownPct (" + NkNum(c.max_drawdown_pct) + "): one loss would pass the drawdown limit");
      if(c.max_weekly_loss_pct > 0 && pct > c.max_weekly_loss_pct + 1e-9)
         return(head + " is above MaxWeeklyLossPct (" + NkNum(c.max_weekly_loss_pct) + "): one loss would pass the week's limit");
      if(c.max_open_risk_pct > 0 && pct > c.max_open_risk_pct + 1e-9)
         return(head + " is above MaxOpenRiskPct (" + NkNum(c.max_open_risk_pct) + "): no such trade could be opened");
     }
   return("");
  }

//--- B51: the first listed symbol that is not among `bases` (what the switched-on engines trade); "" when every
//    one is. A mistyped name would otherwise leave its symbol at RiskPerTradePct without a word
string NkRiskSymbolUnknown(const NkRiskConfig &c, const string &bases[], const int n)
  {
   for(int i = 0; i < c.risk_symbols; i++)
     {
      bool found = false;
      for(int k = 0; k < n; k++)
         if(bases[k] == c.risk_symbol[i])
            found = true;
      if(!found)
         return(c.risk_symbol[i]);
     }
   return("");
  }

//+------------------------------------------------------------------+
//| Sizing (EA-FR-17, EA-FR-18; reference: size_position)            |
//+------------------------------------------------------------------+
struct NkSize
  {
   double            volume;
   double            risk_amount;
   double            loss_per_lot;
   double            carried;     // B54: what the size loses at the stop; under the smallest lot, what that lot
                                  // would lose (also when it is refused); 0 when unknown
   string            reason;      // "" for an ordinary size
  };

int NkVolumeDigits(const double step)
  {
   int digits = 0;
   double s = step;
   while(digits < 8 && MathAbs(s - MathRound(s)) > 1e-9)
     {
      s *= 10.0;
      digits++;
     }
   return(digits);
  }

//--- round a volume DOWN to the symbol's step; never up
double NkFloorToStep(const double raw, const double step)
  {
   if(!(step > 0))
      return(0.0);
   double q = NormalizeDouble(raw, 9) / step;
   double k = MathFloor(q + 1e-10);       // 1e-10 only removes float noise; real fractions still round down
   return(NormalizeDouble(k * step, NkVolumeDigits(step)));
  }

//--- account-currency loss of 1.0 lot from entry to the stop, from OrderCalcProfit; 0 when the terminal cannot say
double NkLossPerLot(const string symbol, const int side, const double entry, const double sl)
  {
   double profit = 0.0;
   ResetLastError();
   if(!OrderCalcProfit(side == NK_BUY ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, symbol, 1.0, entry, sl, profit))
      return(0.0);
   return(MathAbs(profit));
  }

//--- lots so that hitting the stop loses risk_pct of equity
void NkSizePosition(const double equity, const double risk_pct, const double entry, const double sl,
                    const NkSpec &spec, const double loss_per_lot, const double min_lot_max_risk_pct, NkSize &out)
  {
   out.volume = 0.0;
   out.risk_amount = 0.0;
   out.loss_per_lot = 0.0;
   out.carried = 0.0;
   out.reason = "";
   double dist = MathAbs(entry - sl);
   if(!(dist > 0))
     {
      out.reason = "zero SL distance";
      return;
     }
   double ticks = NormalizeDouble(dist / spec.tick_size, 6);   // prices sit on the tick grid; drop float noise
   double lpl = (loss_per_lot > 0) ? loss_per_lot : ticks * spec.tick_value;
   out.loss_per_lot = lpl;
   double risk_amount = equity * risk_pct / 100.0;
   if(!(lpl > 0))
     {
      out.risk_amount = risk_amount;
      out.reason = "the loss of one lot is unknown for " + spec.name;
      return;
     }
   double raw = risk_amount / lpl;
   double vol = NkFloorToStep(raw, spec.vol_step);
   if(vol > spec.vol_max)
      vol = spec.vol_max;
   if(vol < spec.vol_min - 1e-12)
     {
      double min_risk = spec.vol_min * lpl;
      out.carried = min_risk;
      if(min_lot_max_risk_pct > 0 && equity > 0 && min_risk <= equity * min_lot_max_risk_pct / 100.0)
        {
         out.volume = spec.vol_min;
         out.risk_amount = min_risk;
         out.reason = StringFormat("minimum lot: %.1f%% of equity at risk (cap %s%%)", min_risk / equity * 100.0,
                                   NkNum(min_lot_max_risk_pct));
         return;
        }
      string why = StringFormat("size %.4f lots is below the minimum %s", raw, NkNum(spec.vol_min));
      if(min_lot_max_risk_pct > 0 && equity > 0)
         why += StringFormat(" and the minimum lot would risk %.1f%% (cap %s%%)", min_risk / equity * 100.0,
                             NkNum(min_lot_max_risk_pct));
      out.risk_amount = risk_amount;
      out.reason = why;
      return;
     }
   out.volume = vol;
   out.risk_amount = risk_amount;
   out.carried = vol * lpl;
  }

//--- adaptive risk (EA-FR-26; reference: effective_risk_pct)
double NkEffectiveRiskPct(const double base, const double drawdown_pct, const double atr_ratio,
                          const NkRiskConfig &c)
  {
   double mult = 1.0;
   for(int i = 0; i < c.dd_steps; i++)
      if(drawdown_pct >= c.dd_step_at[i] && c.dd_step_mult[i] < mult)
         mult = c.dd_step_mult[i];
   if(c.high_vol_atr_ratio > 0 && atr_ratio > 0 && atr_ratio >= c.high_vol_atr_ratio)
      mult *= c.high_vol_multiplier;
   return(base * mult);
  }

//--- PRD 16 B51: the risk % a trade on `base` starts from: the symbol's own number, or RiskPerTradePct
double NkBaseRiskPct(const NkRiskConfig &c, const string base)
  {
   for(int i = 0; i < c.risk_symbols; i++)
      if(c.risk_symbol[i] == base)
         return(c.risk_symbol_pct[i]);
   return(c.risk_per_trade_pct);
  }

//--- ... and B50's "one trade's own risk", when it asks whether any trade still fits under the drawdown limit:
//    the smallest risk % of the symbols that are traded. Not told which are (the reference's cases, the tests of
//    0.12.1): RiskPerTradePct, as before B51
double NkSmallestRiskPct(const NkRiskConfig &c)
  {
   return(c.least_risk_pct > 0 ? c.least_risk_pct : c.risk_per_trade_pct);
  }

//--- B51: tell the settings which symbols the switched-on engines trade (at start, after the list is read). With
//    EURUSD the only one and EURUSD=2, "no trade fits" from 2% left; with gold beside it at 0.5%, from 0.5% left
void NkRiskTradedSymbols(NkRiskConfig &c, const string &bases[], const int n)
  {
   c.least_risk_pct = 0.0;
   for(int i = 0; i < n; i++)
     {
      double pct = NkBaseRiskPct(c, bases[i]);
      if(!(c.least_risk_pct > 0) || pct < c.least_risk_pct)
         c.least_risk_pct = pct;
     }
  }

//+------------------------------------------------------------------+
//| Loss-limit accounting (EA-FR-20; reference: bot_result)          |
//+------------------------------------------------------------------+
struct NkBotResult
  {
   double            pnl_today;      // money: trades closed today + floating on the open ones
   double            drawdown;       // money below the peak of the cumulative net result
   double            day_pct;        // today's result in %
   double            drawdown_pct;   // % below the peak of the compounded result
  };

double NkReturnOf(const double net, const double base, const double equity)
  {
   double b = (base > 0) ? base : equity;
   return(b > 0 ? net / b : 0.0);
  }

//--- closed: the ledger, oldest first (paper rows are skipped); open_net / open_base: floating result and
//    equity at entry of each open EA position. Each trade counts as a % of the equity it was sized on and the
//    %s compound, so deposits, withdrawals and manual trades change nothing. Trades before `peak_since` count
//    only for the day's result.
void NkBotResultCalc(const NkClosed &closed[], const int n_closed, const double &open_net[],
                     const double &open_base[], const int n_open, const double equity, const datetime day,
                     const datetime peak_since, NkBotResult &out)
  {
   double floating = 0.0, floating_r = 0.0;
   for(int i = 0; i < n_open; i++)
     {
      floating += open_net[i];
      floating_r += NkReturnOf(open_net[i], open_base[i], equity);
     }
   double pnl_today = 0.0, cum = 0.0, peak = 0.0;
   double day_idx = 1.0, idx = 1.0, peak_idx = 1.0;
   for(int i = 0; i < n_closed; i++)
     {
      if(closed[i].paper)
         continue;
      double r = NkReturnOf(closed[i].net, closed[i].equity_at_entry, equity);
      if(closed[i].close_time >= day)
        {
         pnl_today += closed[i].net;
         day_idx *= 1.0 + r;
        }
      if(peak_since > 0 && closed[i].close_time < peak_since)
         continue;
      cum += closed[i].net;
      peak = MathMax(peak, cum);
      idx = MathMax(0.0, idx * (1.0 + r));
      peak_idx = MathMax(peak_idx, idx);
     }
   double now_idx = MathMax(0.0, idx * (1.0 + floating_r));
   out.pnl_today = NormalizeDouble(pnl_today + floating, 2);
   out.drawdown = NormalizeDouble(MathMax(0.0, peak - (cum + floating)), 2);
   out.day_pct = NormalizeDouble((day_idx * (1.0 + floating_r) - 1.0) * 100.0, 4);
   out.drawdown_pct = NormalizeDouble(MathMax(0.0, (peak_idx - now_idx) / peak_idx * 100.0), 4);
  }

//--- the open trades' floating result, each as a % of the equity it was sized on, summed (as NkBotResultCalc
//    counts them into the day's result and the drawdown). PRD 16 B46
double NkFloatingPct(const double &open_net[], const double &open_base[], const int n_open, const double equity)
  {
   double floating_r = 0.0;
   for(int i = 0; i < n_open; i++)
      floating_r += NkReturnOf(open_net[i], open_base[i], equity);
   return(NormalizeDouble(floating_r * 100.0, 4));
  }

//+------------------------------------------------------------------+
//| What the limits and guards see                                   |
//+------------------------------------------------------------------+
struct NkAccountState
  {
   double            equity;
   double            day_pct;          // the EA's own result today, %
   double            drawdown_pct;     // the EA's own drawdown, %
   double            week_pct;         // the EA's own result this trading week, %
   double            pnl_today;        // money
   int               open_total;       // open EA trades (paper trades in Watch)
   int               open_real;        // open real EA trades, in every mode: the loss limits read those (B50)
   int               open_on_symbol;   // ... on the signal's symbol
   int               trades_today;     // trades today that use up the signal's turn (EA-FR-21)
   string            used_by;          // the engines that made them, for the message
   double            open_risk_pct;    // the open trades' risk to their stops, % of equity
   double            floating_pct;     // the open real trades' floating result, % (it is inside day_pct,
                                       // week_pct and drawdown_pct); 0 for the paper trades of Watch
   string            open_bases[];     // the open EA trades, for the currency exposure cap
   int               open_sides[];
   int               group_open;       // open EA trades on the signal's symbol AND side (B40)
   double            group_net;        // their floating result together, money (profit + swap)
  };

void NkAccountStateClear(NkAccountState &s)
  {
   s.equity = 0.0;
   s.day_pct = 0.0;
   s.drawdown_pct = 0.0;
   s.week_pct = 0.0;
   s.pnl_today = 0.0;
   s.open_total = 0;
   s.open_real = 0;
   s.open_on_symbol = 0;
   s.trades_today = 0;
   s.used_by = "";
   s.open_risk_pct = 0.0;
   s.floating_pct = 0.0;
   ArrayResize(s.open_bases, 0);
   ArrayResize(s.open_sides, 0);
   s.group_open = 0;
   s.group_net = 0.0;
  }

//--- PRD 16 B50: with the limits asked before a trade (B46) the drawdown stops short of its limit, and unlike a
//    day or a week it never starts again. With no real EA trade open and less than one trade's own risk left of
//    it, the limit is used up: "" when it is not, or B46 is off. Exactly one trade's risk left still fits one
string NkDrawdownUsedUp(const NkAccountState &s, const NkRiskConfig &c)
  {
   if(!c.entry_within_loss_limits || !(c.max_drawdown_pct > 0) || s.open_real > 0)
      return("");
   double one = NkEffectiveRiskPct(NkSmallestRiskPct(c), s.drawdown_pct, 0.0, c);   // B51: of a traded symbol
   if(!(one > 0) || c.max_drawdown_pct - s.drawdown_pct >= one - 1e-9)
      return("");
   return(StringFormat("drawdown %.2f%% of %s%%: no trade fits", s.drawdown_pct, NkNum(c.max_drawdown_pct)));
  }

//--- why a loss limit is breached, "" when none is (reference: account_breach; the drawdown that is used up
//    before it is reached is B50's and has no reference)
string NkAccountBreach(const NkAccountState &s, const NkRiskConfig &c)
  {
   double daily_loss = MathMax(0.0, -s.day_pct);
   double weekly_loss = MathMax(0.0, -s.week_pct);
   if(c.max_daily_loss_pct > 0 && daily_loss >= c.max_daily_loss_pct)
      return(StringFormat("daily loss %.2f%% >= limit %s%%", daily_loss, NkNum(c.max_daily_loss_pct)));
   if(c.max_drawdown_pct > 0 && s.drawdown_pct >= c.max_drawdown_pct)
      return(StringFormat("drawdown %.2f%% >= limit %s%%", s.drawdown_pct, NkNum(c.max_drawdown_pct)));
   string used_up = NkDrawdownUsedUp(s, c);
   if(StringLen(used_up) > 0)
      return(used_up);
   if(c.max_weekly_loss_pct > 0 && weekly_loss >= c.max_weekly_loss_pct)
      return(StringFormat("weekly loss %.2f%% >= limit %s%%", weekly_loss, NkNum(c.max_weekly_loss_pct)));
   return("");
  }

//--- PRD 16 B46: would this trade's stop-out pass a loss limit? "" when it fits, or the check is off. Each limit
//    is asked with every open trade at its stop too: the limit's own figure, without the open trades' floating
//    result (their stops replace it), plus their risk, plus this trade's. A trade that lands exactly on a limit
//    fits. NkAccountBreach reads the limits after a loss; this reads them before one.
string NkLossLimitBlock(const NkAccountState &s, const NkRiskConfig &c, const double risk_pct)
  {
   if(!c.entry_within_loss_limits)
      return("");
   double at_stops = s.floating_pct + s.open_risk_pct;      // what the open trades still take away at their stops
   double room = c.max_daily_loss_pct - (at_stops - s.day_pct);
   if(c.max_daily_loss_pct > 0 && risk_pct > room + 1e-9)
      return(StringFormat("this trade's %.2f%% risk does not fit today's loss limit: %.2f%% left of %s%%", risk_pct,
                          MathMax(0.0, room), NkNum(c.max_daily_loss_pct)));
   room = c.max_drawdown_pct - (at_stops + s.drawdown_pct);
   if(c.max_drawdown_pct > 0 && risk_pct > room + 1e-9)
      return(StringFormat("this trade's %.2f%% risk does not fit the drawdown limit: %.2f%% left of %s%%", risk_pct,
                          MathMax(0.0, room), NkNum(c.max_drawdown_pct)));
   room = c.max_weekly_loss_pct - (at_stops - s.week_pct);
   if(c.max_weekly_loss_pct > 0 && risk_pct > room + 1e-9)
      return(StringFormat("this trade's %.2f%% risk does not fit this week's loss limit: %.2f%% left of %s%%",
                          risk_pct, MathMax(0.0, room), NkNum(c.max_weekly_loss_pct)));
   return("");
  }

//--- +1 long / -1 short of a currency in a trade, 0 when the pair does not hold it
//    (EURUSD sell = short EUR, long USD; reference: currency_legs)
int NkCurrencyLeg(const string base, const int side, const string currency)
  {
   string first, second;
   NkCurrencies(base, first, second);
   if(currency == first)
      return(side);
   if(StringLen(second) > 0 && currency == second)
      return(-side);
   return(0);
  }

//--- why a new trade breaks the currency exposure cap, "" when it does not (EA-FR-25; reference: exposure_block)
string NkExposureBlock(const string base, const int side, const NkAccountState &s, const int cap)
  {
   if(cap <= 0)
      return("");
   string legs[2];
   NkCurrencies(base, legs[0], legs[1]);
   for(int k = 0; k < 2; k++)
     {
      if(StringLen(legs[k]) == 0)
         continue;
      int dir = NkCurrencyLeg(base, side, legs[k]);
      int same = 0;
      string held = "";
      for(int i = 0; i < ArraySize(s.open_bases); i++)
        {
         if(NkCurrencyLeg(s.open_bases[i], s.open_sides[i], legs[k]) != dir)
            continue;
         same++;
         held += (StringLen(held) > 0 ? ", " : "") + s.open_bases[i];
        }
      if(same >= cap)
         return(StringFormat("%s %s already held by %s (max %d per currency direction)", (dir > 0 ? "long" : "short"),
                             legs[k], held, cap));
     }
   return("");
  }

//--- does holding from `now` to `until` cross the next rollover (reference: bot/risk.py crosses_rollover)
bool NkCrossesRollover(const datetime now_utc, const datetime until_utc, const int rollover_utc_min)
  {
   datetime next = now_utc - (now_utc % 86400) + rollover_utc_min * 60;
   if(next <= now_utc)
      next += 86400;
   return(next <= until_utc);
  }

//--- price drift since the signal (Entry::Decide step 4; reference: entry_drift). "" when inside the cap.
string NkEntryDrift(const NkSignal &signal, const NkSpec &spec, const NkTick &tick, const NkRiskConfig &c,
                    double &moved_points)
  {
   double price = (signal.side == NK_BUY) ? tick.ask : tick.bid;
   double moved = MathAbs(price - signal.entry);
   double risk = MathAbs(signal.entry - signal.sl);
   double drift_r = (risk > 0) ? moved / risk : 0.0;
   moved_points = (spec.point > 0) ? moved / spec.point : 0.0;
   if(drift_r > c.max_entry_drift_r)
      return(StringFormat("price moved %.0f pts (%.2f of the stop distance) since the signal", moved_points, drift_r));
   return("");
  }

//--- the most the fill price may move from the signal's entry, in price units (order retries)
double NkMaxDriftPrice(const NkSignal &signal, const NkRiskConfig &c)
  {
   return(c.max_entry_drift_r * MathAbs(signal.entry - signal.sl));
  }

//--- money the open trade would lose at its current stop for 1.0 lot x volume; nothing for a stop at or beyond
//    the entry (reference: open_risk)
double NkOpenRiskMoney(const int side, const double price_open, const double sl, const double volume,
                       const NkSpec &spec)
  {
   if(!(sl > 0) || !(spec.tick_size > 0))
      return(0.0);
   double dist = (price_open - sl) * side;
   if(!(dist > 0))
      return(0.0);
   return(dist / spec.tick_size * spec.tick_value * volume);
  }

//+------------------------------------------------------------------+
//| The risk check before every order (EA-FR-19; reference:          |
//| check_entry + entry_guards)                                      |
//+------------------------------------------------------------------+
struct NkRiskDecision
  {
   ENUM_NK_VERDICT   verdict;
   string            reason;
   double            volume;
   double            risk_pct;
   double            risk_amount;
   //--- B54, for the panel only (no decision reads them): the risk % set for this trade, and the risk % its size
   //    carries (NkSize.carried over the equity). Both 0 when the check stopped before the size
   double            set_pct;
   double            size_pct;
  };

void NkRiskRefuse(NkRiskDecision &d, const ENUM_NK_VERDICT verdict, const string reason, const double risk_pct = 0.0)
  {
   d.verdict = verdict;
   d.reason = reason;
   d.volume = 0.0;
   d.risk_pct = risk_pct;
   d.risk_amount = 0.0;
   d.set_pct = 0.0;
   d.size_pct = 0.0;
  }

//--- B54: the two numbers of a check that reached the size
void NkRiskSized(NkRiskDecision &d, const double set_pct, const double size_pct)
  {
   d.set_pct = set_pct;
   d.size_pct = size_pct;
  }

//--- in the PRD's order: loss limits; open trades in total; open trades on the symbol; no adding to a group in
//    loss (B40); trades per pair per
//    day; the signal's time window; the spread cap (no cap set: refused); the weekend rule; the news blackout;
//    the currency exposure cap; adaptive risk, on the symbol's own risk % when it has one (B51); the size; the
//    open-risk cap; the loss limits with this trade at its stop (B46, when switched on).
void NkCheckEntry(const NkSignal &signal, const NkSpec &spec, const NkTick &tick, const NkRiskConfig &c,
                  const NkAccountState &s, const datetime now_utc, const CNkNews *news,
                  const double loss_per_lot, NkRiskDecision &d)
  {
   string breach = NkAccountBreach(s, c);
   if(StringLen(breach) > 0)
     {
      NkRiskRefuse(d, NK_FORCE_OFF, breach);
      return;
     }
   if(s.open_total >= c.max_open_total)
     {
      NkRiskRefuse(d, NK_BLOCK, StringFormat("open trades %d >= max %d", s.open_total, c.max_open_total));
      return;
     }
   if(s.open_on_symbol >= c.max_open_per_symbol)
     {
      NkRiskRefuse(d, NK_BLOCK, StringFormat("open trades on %s >= max %d", signal.base, c.max_open_per_symbol));
      return;
     }
   //--- B40: the non-goal "no averaging down". A position is added only to a group that is not in loss
   if(c.no_add_to_losing_group && s.group_open > 0 && s.group_net < 0)
     {
      NkRiskRefuse(d, NK_BLOCK, StringFormat("the %d open %s %s trade(s) are in loss together (%.2f): no adding to a "
                                             "losing group", s.group_open, NkSideName(signal.side), signal.base,
                                             s.group_net));
      return;
     }
   if(s.trades_today >= c.max_trades_per_symbol_per_day)
     {
      string why = "already traded " + signal.base + " today";
      if(c.max_trades_per_symbol_per_day > 1)
         why += StringFormat(" (%d of max %d)", s.trades_today, c.max_trades_per_symbol_per_day);
      if(StringLen(s.used_by) > 0)
         why += " (by " + s.used_by + ")";
      NkRiskRefuse(d, NK_BLOCK, why);
      return;
     }
   if(signal.expires > 0 && now_utc >= signal.expires)
     {
      NkRiskRefuse(d, NK_BLOCK, "window already closed");
      return;
     }
   double spread = NkSpreadPoints(tick, spec);
   if(!(spec.max_spread_points > 0))
     {
      NkRiskRefuse(d, NK_BLOCK, "max spread for " + signal.base + " not set");
      return;
     }
   if(spread > spec.max_spread_points)
     {
      NkRiskRefuse(d, NK_BLOCK, StringFormat("spread %s pts > max %s", NkNum(spread, 1), NkNum(spec.max_spread_points, 1)));
      return;
     }
   if(c.weekend_rule && !spec.crypto && !spec.index && NkWeekendBlocked(now_utc, c.friday_cutoff_min, c.sunday_open_min))
     {
      NkRiskRefuse(d, NK_BLOCK, "forex weekend rule");
      return;
     }
   if(spec.crypto && c.crypto_block_over_rollover && signal.expires > 0 && c.rollover_utc_min >= 0
      && NkCrossesRollover(now_utc, signal.expires, c.rollover_utc_min))
     {
      NkRiskRefuse(d, NK_BLOCK, "crypto trade would be held over rollover (swap)");
      return;
     }
   if(c.news_enabled && news != NULL)
     {
      string event = news.Blackout(signal.base, now_utc, c.news_minutes_before, c.news_minutes_after);
      if(StringLen(event) > 0)
        {
         NkRiskRefuse(d, NK_BLOCK, "news blackout: " + event);
         return;
        }
     }
   string exposure = NkExposureBlock(signal.base, signal.side, s, c.max_same_currency_direction);
   if(StringLen(exposure) > 0)
     {
      NkRiskRefuse(d, NK_BLOCK, exposure);
      return;
     }
   double risk_pct = NkEffectiveRiskPct(NkBaseRiskPct(c, signal.base), s.drawdown_pct, signal.atr_ratio, c);
   NkSize size;
   NkSizePosition(s.equity, risk_pct, signal.entry, signal.sl, spec, loss_per_lot, c.min_lot_max_risk_pct, size);
   double size_pct = (s.equity > 0) ? size.carried / s.equity * 100.0 : 0.0;
   if(!(size.volume > 0))
     {
      NkRiskRefuse(d, NK_BLOCK, (StringLen(size.reason) > 0 ? size.reason : "zero size"), risk_pct);
      NkRiskSized(d, risk_pct, size_pct);
      return;
     }
   if(c.max_open_risk_pct > 0 && s.equity > 0)
     {
      double total = s.open_risk_pct + size.risk_amount / s.equity * 100.0;
      if(total > c.max_open_risk_pct)
        {
         NkRiskRefuse(d, NK_BLOCK, StringFormat("open risk would be %.2f%% of equity > max %s%% (%.2f%% already open)",
                                                total, NkNum(c.max_open_risk_pct), s.open_risk_pct));
         NkRiskSized(d, risk_pct, size_pct);
         return;
        }
     }
   string ahead = NkLossLimitBlock(s, c, (s.equity > 0) ? size.risk_amount / s.equity * 100.0 : risk_pct);
   if(StringLen(ahead) > 0)
     {
      NkRiskRefuse(d, NK_BLOCK, ahead);
      NkRiskSized(d, risk_pct, size_pct);
      return;
     }
   d.verdict = NK_ALLOW;
   NkRiskSized(d, risk_pct, size_pct);
   d.volume = size.volume;
   d.risk_amount = size.risk_amount;
   if(StringLen(size.reason) > 0)   // the minimum lot of a small account: more than risk_pct is at risk
     {
      d.risk_pct = (s.equity > 0) ? size.risk_amount / s.equity * 100.0 : risk_pct;
      d.reason = StringFormat("%s lots risking %.2f (%s)", NkNum(size.volume, 8), size.risk_amount, size.reason);
     }
   else
     {
      d.risk_pct = risk_pct;
      d.reason = StringFormat("%s lots risking %.2f (%s%%)", NkNum(size.volume, 8), size.risk_amount, NkNum(risk_pct));
     }
  }

#endif // NEKE_RISK_MQH
