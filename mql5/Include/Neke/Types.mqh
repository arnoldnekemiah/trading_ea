//+------------------------------------------------------------------+
//| Types.mqh: shared types, enums and small helpers.                |
//| PRD 6.3. Everything else in Include/Neke builds on this file.    |
//+------------------------------------------------------------------+
#ifndef NEKE_TYPES_MQH
#define NEKE_TYPES_MQH

#define NK_VERSION        "0.15.0"
#define NK_PRODUCT        "Neketrader EA"
#define NK_DIR            "Neke\\"
#define NK_NA             EMPTY_VALUE     // "not available" for indicator values (the reference's NaN)
#define NK_MAX_PAIRS      24     // what the panel can show with a switch each (EA-FR-10; 18 since PRD 16 B35, B36; 24 since B55)
#define NK_STATE_VERSION  1

//--- modes (EA-FR-6)
enum ENUM_NK_MODE
  {
   NK_MODE_OFF     = 0,   // Off: no new trades
   NK_MODE_WATCH   = 1,   // Watch: paper trades only
   NK_MODE_APPROVE = 2,   // Approve: ask Yes / No before each trade
   NK_MODE_AUTO    = 3    // Auto: trade by itself
  };

//--- clocks (PRD 6.4)
enum ENUM_NK_TZ
  {
   NK_TZ_UTC     = 0,     // UTC
   NK_TZ_LONDON  = 1,     // Europe/London
   NK_TZ_NEWYORK = 2      // America/New_York
  };

enum ENUM_NK_DST
  {
   NK_DST_NONE = 0,       // none: the server never changes its clock
   NK_DST_EU   = 1,       // EU: one hour ahead from the last Sunday of March to the last Sunday of October
   NK_DST_US   = 2        // US: one hour ahead from the second Sunday of March to the first Sunday of November
  };

enum ENUM_NK_TRADING_DAY
  {
   NK_DAY_UTC    = 0,     // UTC day
   NK_DAY_BROKER = 1      // Broker day (server midnight to midnight)
  };

enum ENUM_NK_COUNT_SCOPE
  {
   NK_SCOPE_PAIR        = 0,   // Pair: all engines share one count per pair
   NK_SCOPE_ENGINE_PAIR = 1    // EnginePair: each engine has its own count per pair
  };

enum ENUM_NK_ENGINE_KIND
  {
   NK_ENGINE_RANGE_BREAKOUT = 1,
   NK_ENGINE_ORDER_BLOCK    = 2,
   NK_ENGINE_SUPPLY_DEMAND  = 3,
   NK_ENGINE_VOLUME_PROFILE = 5,
   NK_ENGINE_SCALPER        = 6,   // E6, the overlap scalper (PRD 16 B34-B36)
   NK_ENGINE_NOISE_AREA     = 7,   // E7, the noise area on US indices (PRD 16 B55)
   NK_ENGINE_INDEX_DIP      = 8    // E8, the index dip (PRD 16 B55)
  };

//--- E6: which entry rule the overlap scalper runs
enum ENUM_NK_SCALP_RULE
  {
   NK_SCALP_PULLBACK = 0,        // Pullback: a bounce off EMA(20) in the EMA(20)/EMA(50) trend
   NK_SCALP_BURST    = 1         // Burst: a wide bar with a strong body, closing at its extreme
  };

//--- when E6 scalps (PRD 7.2 E6, 16 B37)
enum ENUM_NK_SCALP_HOURS
  {
   NK_SCALP_ALWAYS   = 0,        // Always: every bar, every day the symbol trades
   NK_SCALP_OVERLAP  = 1         // Overlap: 13:00-15:45 London, Monday to Friday
  };

//--- where an engine's settings for a symbol come from
enum ENUM_NK_PAIR_SETTINGS
  {
   NK_PAIRS_BUILTIN = 0,         // Built-in: each pair's own settings from the research (the inputs for other symbols)
   NK_PAIRS_INPUTS  = 1          // Inputs: the inputs below for every symbol
  };

enum ENUM_NK_STOP
  {
   NK_STOP_RANGE_MID      = 0,   // RangeMid: the midpoint of the range
   NK_STOP_RANGE_OPPOSITE = 1,   // RangeOpposite: the other side of the range
   NK_STOP_ATR            = 2    // Atr: entry -/+ SlAtrMult x ATR
  };

enum ENUM_NK_TARGET
  {
   NK_TARGET_RR        = 0,      // RR: a multiple of the stop distance
   NK_TARGET_PREV_DAY  = 1,      // PrevDay: the previous day's high / low when far enough
   NK_TARGET_STRUCTURE = 2       // Structure: the nearest opposing zone edge or confirmed swing
  };

enum ENUM_NK_TREND
  {
   NK_TREND_NONE = 0,            // none
   NK_TREND_EMA  = 1             // EMA: buys above it, sells below it
  };

enum ENUM_NK_HTF
  {
   NK_HTF_NONE = 0,              // none
   NK_HTF_H1   = 1,              // H1 trend
   NK_HTF_H4   = 2               // H4 trend
  };

enum ENUM_NK_CONFIRM
  {
   NK_CONFIRM_TOUCH     = 0,     // Touch: enter when price reaches the zone
   NK_CONFIRM_REJECTION = 1      // Rejection: only when the bar closes back out of the zone
  };

//--- verdicts of the risk check (reference: bot/risk.py Verdict)
enum ENUM_NK_VERDICT
  {
   NK_ALLOW     = 0,
   NK_BLOCK     = 1,
   NK_FORCE_OFF = 2
  };

#define NK_BUY   1
#define NK_SELL  (-1)

//--- a quote
struct NkTick
  {
   double            bid;
   double            ask;
   datetime          time;       // UTC
  };

//--- what the EA needs to know about a symbol (reference: bot/domain.py SymbolSpec)
struct NkSpec
  {
   string            name;       // the broker's name, e.g. XAUUSDm
   string            base;       // our name, e.g. XAUUSD
   int               digits;
   double            point;
   double            tick_size;
   double            tick_value; // account currency per tick per 1.0 lot (loss side)
   double            vol_min;
   double            vol_max;
   double            vol_step;
   int               stops_level;
   int               freeze_level;
   int               filling_flags;   // 1 = FOK allowed, 2 = IOC allowed
   double            max_spread_points; // the customer's cap; 0 = not set (entries refused)
   int               deviation_points;
   bool              crypto;     // trades every day: the forex weekend rule does not apply
   bool              index;      // a US index CFD (PRD 16 B55): its week ends at 17:00 New York; the weekend rule does not apply
   bool              ok;
  };

//--- open-trade management settings (reference: bot/config.py Management). 0 = off.
struct NkManagement
  {
   double            breakeven_at_r;
   double            trail_atr_mult;
   double            trail_after_r;    // 0 = trail at once
   double            partial_tp_r;
   double            partial_fraction;
   int               stale_after_bars;
   double            stale_min_r;
   double            min_step_r;
  };

//--- a trade idea from an engine (reference: bot/domain.py Signal)
struct NkSignal
  {
   string            id;
   int               engine;     // index into the engine table
   int               pair;       // index into the pair table
   string            base;       // our symbol name
   string            symbol;     // the broker's symbol name
   int               side;       // NK_BUY / NK_SELL
   double            entry;
   double            sl;
   double            tp;
   string            reason;
   datetime          bar_time;   // UTC open of the closed bar that produced it
   datetime          created;    // UTC
   datetime          expires;    // UTC time exit; 0 = none
   double            atr_ratio;  // the engine's ATR over its median (adaptive risk); 0 = unknown
  };

//--- the answer of an engine for one closed bar
struct NkDecision
  {
   bool              has_signal;
   string            reason;
   NkSignal          signal;
  };

//--- the answer of Entry::Decide
struct NkEntry
  {
   bool              ok;
   bool              force_off;
   string            reason;
   string            stage;      // "switch", "market", "spread", "drift", "risk", "size"
   NkSignal          live;       // the signal re-anchored to the price of now
   double            volume;
   double            risk_pct;   // % of equity really at risk
   double            risk_amount;
   double            set_pct;    // B54: the risk % set for it, and the risk % its size carries (panel only)
   double            size_pct;
   NkTick            tick;       // the quote the decision was made on
  };

//--- one open trade, real or paper (the "TradeState" of the PRD)
struct NkTrade
  {
   bool              paper;
   ulong             ticket;     // position ticket; for a paper trade its own number
   ulong             position_id; // POSITION_IDENTIFIER: never changes; the key of the deal history
   string            signal_id;
   int               engine;     // index of the engine now; -1 when that engine is not enabled any more
   string            engine_name; // kept with the trade, so its engine is known even when it is switched off
   long              magic;
   string            base;
   string            symbol;
   int               side;
   double            entry;      // fill price
   double            requested;  // the price asked for
   double            initial_sl;
   double            sl;
   double            tp;
   double            volume;     // lots at the open
   double            equity_at_entry;
   double            risk_pct;
   datetime          open_time;  // UTC
   datetime          expires;    // UTC; 0 = none
   int               tf_seconds; // the engine's bar length
   bool              stale_checked;
   bool              partial_done;
   double            partial_price;
   datetime          last_m1;    // UTC end of the last M1 bar the manager has seen
   double            mfe_r;
   double            mae_r;
   double            spread_pts;
   double            slippage_pts;
   bool              adopted;    // found at the broker with no saved state (EA-FR-40)
   string            pending_close; // why the EA asked to close it ("time", "stale", "manual", "group_tp", "group_sl"); "" = it did not
   //--- waiting times of failed requests, one per purpose so that one cannot hold another back (not saved)
   datetime          close_at;   // UTC: do not retry a failed close before this
   int               close_n;
   datetime          modify_at;  // ... a failed stop move
   int               modify_n;
   datetime          protect_at; // ... a failed restore of SL / TP
   int               protect_n;
   datetime          gone_since; // UTC: when its position was first seen missing; 0 = it is there
   bool              gone_alerted;
  };

//--- one closed trade in the ledger the loss limits and the report read
struct NkClosed
  {
   bool              paper;
   datetime          open_time;  // UTC
   datetime          close_time; // UTC
   int               engine;     // index of the engine now; -1 when it is not enabled
   string            engine_name;
   string            base;
   int               side;
   double            net;        // profit + commission + swap (0 for paper)
   double            equity_at_entry;
   double            r;
   string            label;      // tp, sl, be, trail, time, stale, manual, group_tp, group_sl
  };

//--- a signal waiting for the customer's Yes / No (Approve mode)
struct NkApproval
  {
   NkSignal          signal;
   double            volume;
   string            risk_note;
   datetime          expires;    // UTC
  };

//+------------------------------------------------------------------+
//| Small helpers                                                    |
//+------------------------------------------------------------------+
bool NkIsNA(const double v)
  {
   return(v == NK_NA || !MathIsValidNumber(v));
  }

string NkSideName(const int side)
  {
   return(side >= 0 ? "buy" : "sell");
  }

string NkModeName(const ENUM_NK_MODE mode)
  {
   switch(mode)
     {
      case NK_MODE_WATCH:   return("Watch");
      case NK_MODE_APPROVE: return("Approve");
      case NK_MODE_AUTO:    return("Auto");
      default:              return("Off");
     }
  }

//--- why the terminal or the account does not let the EA send orders (Entry::TradingBlock; PRD 16 B46).
//    In the order they are asked
#define NK_TRADING_OK        0
#define NK_TRADING_TERMINAL  1              // the Algo Trading button in the toolbar is off
#define NK_TRADING_EA_BOX    2              // the EA's own "Allow Algo Trading" box is unticked
#define NK_TRADING_ACCOUNT   3              // trading is disabled for this login
#define NK_TRADING_BROKER    4              // the broker allows no Expert Advisors on the account

//--- the cause in words; "" when trading is allowed
string NkTradingCause(const int block)
  {
   switch(block)
     {
      case NK_TRADING_TERMINAL:
         return("Algo Trading is switched off in the terminal");
      case NK_TRADING_EA_BOX:
         return("this EA is not allowed to trade (its \"Allow Algo Trading\" box is unticked)");
      case NK_TRADING_ACCOUNT:
         return("trading is disabled for this account");
      case NK_TRADING_BROKER:
         return("the broker does not allow Expert Advisors on this account");
     }
   return("");
  }

//--- is `text` one of those causes (the reason the EA switched itself off for)
bool NkIsTradingCause(const string text)
  {
   for(int block = NK_TRADING_TERMINAL; block <= NK_TRADING_BROKER; block++)
      if(text == NkTradingCause(block))
         return(true);
   return(false);
  }

//--- what the customer does about it, for the Experts log (the panel's short line is NkTradingFix, PanelView.mqh)
string NkTradingTodo(const int block)
  {
   switch(block)
     {
      case NK_TRADING_TERMINAL:
         return("click the Algo Trading button in the terminal's toolbar so that it is on");
      case NK_TRADING_EA_BOX:
         return("click the EA's chart, press F7, open the Common tab and tick \"Allow Algo Trading\" (MetaTrader "
                "unticks it when the account is changed)");
      case NK_TRADING_ACCOUNT:
         return("log in with the main password, not the investor password; if it is the main one, ask the broker");
      case NK_TRADING_BROKER:
         return("ask the broker to allow Expert Advisors on this account, or use another account type");
     }
   return("");
  }

//--- "HH:MM" -> minutes of the day; -1 when it cannot be read
int NkParseHHMM(const string text)
  {
   string parts[];
   string s = text;
   StringTrimLeft(s);
   StringTrimRight(s);
   if(StringSplit(s, ':', parts) != 2)
      return(-1);
   int h = (int)StringToInteger(parts[0]);
   int m = (int)StringToInteger(parts[1]);
   if(h < 0 || h > 24 || m < 0 || m > 59 || (h == 24 && m != 0))
      return(-1);
   if(StringLen(parts[0]) == 0 || StringLen(parts[1]) == 0)
      return(-1);
   return(h * 60 + m);
  }

string NkHHMM(const int minutes)
  {
   return(StringFormat("%02d:%02d", minutes / 60, minutes % 60));
  }

//--- price rounding to the symbol's digits (reference: SymbolSpec.round_price)
double NkRound(const double price, const int digits)
  {
   return(NormalizeDouble(price, digits));
  }

//--- a text inside an HTML page (the report)
string NkHtml(const string text)
  {
   string s = text;
   StringReplace(s, "&", "&amp;");
   StringReplace(s, "<", "&lt;");
   StringReplace(s, ">", "&gt;");
   return(s);
  }

//--- "%g"-like text for a number in a message (no trailing zeros)
string NkNum(const double v, const int max_digits = 4)
  {
   string s = DoubleToString(v, max_digits);
   if(StringFind(s, ".") >= 0)
     {
      int n = StringLen(s);
      while(n > 0 && StringGetCharacter(s, n - 1) == '0')
         n--;
      if(n > 0 && StringGetCharacter(s, n - 1) == '.')
         n--;
      s = StringSubstr(s, 0, n);
     }
   return(s);
  }

//--- a field made safe for one CSV cell
string NkCsv(const string text)
  {
   string s = text;
   StringReplace(s, "\r", " ");
   StringReplace(s, "\n", " ");
   if(StringFind(s, ",") >= 0 || StringFind(s, "\"") >= 0)
     {
      StringReplace(s, "\"", "\"\"");
      s = "\"" + s + "\"";
     }
   return(s);
  }

string NkTimeText(const datetime utc)
  {
   if(utc <= 0)
      return("");
   return(TimeToString(utc, TIME_DATE | TIME_MINUTES | TIME_SECONDS));
  }

string NkTfName(const ENUM_TIMEFRAMES tf)
  {
   string s = EnumToString(tf);
   StringReplace(s, "PERIOD_", "");
   return(s);
  }

//--- the first and second currency of a pair name: EURUSD -> EUR, USD (reference: bot/risk.py currency_legs)
void NkCurrencies(const string base, string &first, string &second)
  {
   if(StringLen(base) >= 6)
     {
      first = StringSubstr(base, 0, 3);
      second = StringSubstr(base, 3, 3);
     }
   else
     {
      first = base;
      second = "";
     }
  }

void NkManagementOff(NkManagement &m)
  {
   m.breakeven_at_r = 0.0;
   m.trail_atr_mult = 0.0;
   m.trail_after_r = 0.0;
   m.partial_tp_r = 0.0;
   m.partial_fraction = 0.5;
   m.stale_after_bars = 0;
   m.stale_min_r = 0.3;
   m.min_step_r = 0.0;
  }

bool NkManagementEnabled(const NkManagement &m)
  {
   return(m.breakeven_at_r > 0 || m.trail_atr_mult > 0 || m.partial_tp_r > 0 || m.stale_after_bars > 0);
  }

void NkSignalClear(NkSignal &s)
  {
   s.id = "";
   s.engine = -1;
   s.pair = -1;
   s.base = "";
   s.symbol = "";
   s.side = NK_BUY;
   s.entry = 0.0;
   s.sl = 0.0;
   s.tp = 0.0;
   s.reason = "";
   s.bar_time = 0;
   s.created = 0;
   s.expires = 0;
   s.atr_ratio = 0.0;
  }

void NkDecisionNone(NkDecision &d, const string reason)
  {
   d.has_signal = false;
   d.reason = reason;
   NkSignalClear(d.signal);
  }

void NkTradeClear(NkTrade &t)
  {
   t.paper = false;
   t.ticket = 0;
   t.position_id = 0;
   t.signal_id = "";
   t.engine = -1;
   t.engine_name = "";
   t.magic = 0;
   t.base = "";
   t.symbol = "";
   t.side = NK_BUY;
   t.entry = 0.0;
   t.requested = 0.0;
   t.initial_sl = 0.0;
   t.sl = 0.0;
   t.tp = 0.0;
   t.volume = 0.0;
   t.equity_at_entry = 0.0;
   t.risk_pct = 0.0;
   t.open_time = 0;
   t.expires = 0;
   t.tf_seconds = 300;
   t.stale_checked = false;
   t.partial_done = false;
   t.partial_price = 0.0;
   t.last_m1 = 0;
   t.mfe_r = 0.0;
   t.mae_r = 0.0;
   t.spread_pts = 0.0;
   t.slippage_pts = 0.0;
   t.adopted = false;
   t.pending_close = "";
   t.close_at = 0;
   t.close_n = 0;
   t.modify_at = 0;
   t.modify_n = 0;
   t.protect_at = 0;
   t.protect_n = 0;
   t.gone_since = 0;
   t.gone_alerted = false;
  }

//--- sl < entry < tp for a buy, tp < entry < sl for a sell (reference: Signal.validate)
bool NkLevelsValid(const int side, const double entry, const double sl, const double tp, string &why)
  {
   if(!(sl > 0) || !(tp > 0))
     {
      why = "signal must carry SL and TP";
      return(false);
     }
   if(side == NK_BUY && !(sl < entry && entry < tp))
     {
      why = StringFormat("buy needs sl < entry < tp, got %s %s %s", NkNum(sl, 6), NkNum(entry, 6), NkNum(tp, 6));
      return(false);
     }
   if(side == NK_SELL && !(tp < entry && entry < sl))
     {
      why = StringFormat("sell needs tp < entry < sl, got %s %s %s", NkNum(tp, 6), NkNum(entry, 6), NkNum(sl, 6));
      return(false);
     }
   why = "";
   return(true);
  }

#endif // NEKE_TYPES_MQH
