//+------------------------------------------------------------------+
//| Context.mqh: what the EA knows at run time, in one place: the    |
//| engines, the engine-symbol pairs and their switches, the open    |
//| trades (real and paper), the ledger of closed trades, pending    |
//| approvals and the mode. The other modules work on it.            |
//| (Not in the PRD's module table: it replaces loose globals.)      |
//+------------------------------------------------------------------+
#ifndef NEKE_CONTEXT_MQH
#define NEKE_CONTEXT_MQH

#include "Types.mqh"
#include "Clock.mqh"
#include "Bars.mqh"
#include "Symbols.mqh"
#include "News.mqh"
#include "Risk.mqh"
#include "Manage.mqh"
#include "Journal.mqh"
#include "Notify.mqh"
#include "Engines\Engine.mqh"

//--- one engine on one symbol (EA-FR-10)
struct NkPair
  {
   int               engine;          // the slot (magic number, name, label)
   CNkEngine        *impl;            // the engine this pair runs: the slot's settings or the pair's own (owned)
   bool              builtin;         // its settings are the pair's built-in ones
   string            base;
   NkSpec            spec;
   bool              switch_on;
   datetime          last_bar;        // server open time of the last bar it evaluated
   string            last_reason;     // EA-FR-14
   datetime          last_reason_bar; // UTC
   bool              last_signal;
   bool              retry;           // its newest closed bar could not be read yet: look again next second
   //--- spread watch (EA-FR-24)
   datetime          breach_since;    // UTC; 0 = the spread is under the cap
   bool              spread_paused;
   datetime          paused_since;
   //--- B54 (2): its last signal that reached the size: the risk % set and the risk % its size carried (0 = none
   //    yet; not saved). For the panel only
   double            risk_set_pct;
   double            risk_size_pct;
  };

class CNkContext
  {
public:
   //--- where it runs
   bool              tester;
   bool              optimization;
   bool              visual;
   bool              demo;
   long              login;
   string            server;
   string            currency;
   //--- settings
   NkRiskConfig      risk;
   int               catch_up_seconds;   // a bar that closed longer ago than this is not acted on
   bool              resume_mode;        // EA-FR-7
   int               report_days;
   datetime          forward_since;      // B54 (4): ForwardTestSince, UTC; 0 = off. For the panel only
   //--- helpers
   CNkClock          clock;
   CNkNews           news;
   CNkJournal        journal;
   CNkNotify         notify;
   //--- engines and pairs
   CNkEngine        *engines[];
   int               engine_count;
   NkPair            pairs[];
   int               pair_count;
   //--- state
   ENUM_NK_MODE      mode;
   ENUM_NK_MODE      chosen_mode;        // the last mode the customer chose
   string            off_reason;         // why it is Off, when the EA switched itself off (EA-FR-8)
   NkTrade           trades[];
   int               trade_count;
   NkClosed          ledger[];
   int               ledger_count;
   NkApproval        approvals[];
   int               approval_count;
   uint              signal_seq;
   ulong             paper_seq;
   bool              dirty;              // the state file is behind
   //--- licence (EA-FR-51..54)
   bool              licensed;           // new real orders are allowed
   string            licence_note;
   string            licence_detail;     // B38, for the report's diagnostics: the key in part, last and next check
   string            group_note;         // EA-FR-56: the open groups in one line, for the panel ("" = none)
   string            mode_history;       // B38: the last mode changes of this run, one per line, newest last
   //--- the EA's own result, refreshed each loop
   NkBotResult       result;
   double            week_pct;
   double            floating_pct;       // the open real trades' floating result, % (B46)
   int               open_real;          // how many real EA trades are open (B50)
   double            equity;
   string            warnings;

                     CNkContext(void)
     {
      tester = false;
      optimization = false;
      visual = false;
      demo = false;
      login = 0;
      server = "";
      currency = "";
      NkRiskDefaults(risk);
      catch_up_seconds = 120;
      resume_mode = true;
      report_days = 30;
      forward_since = 0;
      engine_count = 0;
      pair_count = 0;
      mode = NK_MODE_OFF;
      chosen_mode = NK_MODE_OFF;
      off_reason = "";
      trade_count = 0;
      ledger_count = 0;
      approval_count = 0;
      signal_seq = 0;
      paper_seq = 0;
      dirty = false;
      licensed = false;
      licence_note = "";
      licence_detail = "";
      mode_history = "";
      group_note = "";
      result.pnl_today = 0.0;
      result.drawdown = 0.0;
      result.day_pct = 0.0;
      result.drawdown_pct = 0.0;
      week_pct = 0.0;
      floating_pct = 0.0;
      open_real = 0;
      equity = 0.0;
      warnings = "";
     }

                    ~CNkContext(void)
     {
      Reset();
     }

   //--- back to an empty context. MetaTrader keeps an EA's globals across a change of inputs or of the chart's
   //    timeframe and only calls OnDeinit / OnInit: every start therefore begins from here, builds the engines
   //    from the inputs of now and reads the state file again.
   void              Reset(void)
     {
      for(int i = 0; i < pair_count; i++)
         if(CheckPointer(pairs[i].impl) == POINTER_DYNAMIC)
            delete pairs[i].impl;
      for(int i = 0; i < engine_count; i++)
         if(CheckPointer(engines[i]) == POINTER_DYNAMIC)
            delete engines[i];
      engine_count = 0;
      ArrayResize(engines, 0);
      pair_count = 0;
      ArrayResize(pairs, 0);
      trade_count = 0;
      ArrayResize(trades, 0);
      ledger_count = 0;
      ArrayResize(ledger, 0);
      approval_count = 0;
      ArrayResize(approvals, 0);
      mode = NK_MODE_OFF;
      chosen_mode = NK_MODE_OFF;
      off_reason = "";
      signal_seq = 0;
      paper_seq = 0;
      dirty = false;
      licensed = false;
      licence_note = "";
      licence_detail = "";
      mode_history = "";
      group_note = "";
      warnings = "";
      news.Clear();
     }

   //--- engines and pairs --------------------------------------------------
   int               AddEngine(CNkEngine *engine)
     {
      ArrayResize(engines, engine_count + 1);
      engines[engine_count] = engine;
      return(engine_count++);
     }

   //--- `impl`: the engine this pair runs; the context owns it from here
   int               AddPair(const int engine, const string base, const NkSpec &spec, CNkEngine *impl, const bool builtin)
     {
      ArrayResize(pairs, pair_count + 1);
      pairs[pair_count].engine = engine;
      pairs[pair_count].impl = impl;
      pairs[pair_count].builtin = builtin;
      pairs[pair_count].base = base;
      pairs[pair_count].spec = spec;
      pairs[pair_count].switch_on = true;
      pairs[pair_count].last_bar = 0;
      pairs[pair_count].last_reason = "";
      pairs[pair_count].last_reason_bar = 0;
      pairs[pair_count].last_signal = false;
      pairs[pair_count].retry = false;
      pairs[pair_count].breach_since = 0;
      pairs[pair_count].spread_paused = false;
      pairs[pair_count].paused_since = 0;
      pairs[pair_count].risk_set_pct = 0.0;
      pairs[pair_count].risk_size_pct = 0.0;
      return(pair_count++);
     }

   int               FindPair(const int engine, const string base) const
     {
      for(int i = 0; i < pair_count; i++)
         if(pairs[i].engine == engine && pairs[i].base == base)
            return(i);
      return(-1);
     }

   //--- the engine a slot runs on a symbol: the pair's own, else the slot's (an open trade whose pair is gone)
   CNkEngine        *ImplFor(const int engine, const string base) const
     {
      for(int i = 0; i < pair_count; i++)
         if(pairs[i].engine == engine && pairs[i].base == base)
            return(pairs[i].impl);
      if(engine >= 0 && engine < engine_count)
         return(engines[engine]);
      return(NULL);
     }

   int               EngineByMagic(const long magic) const
     {
      for(int i = 0; i < engine_count; i++)
         if(engines[i].magic == magic)
            return(i);
      return(-1);
     }

   bool              IsOurMagic(const long magic) const { return(EngineByMagic(magic) >= 0); }

   string            EngineName(const int engine) const
     {
      if(engine < 0 || engine >= engine_count)
         return("adopted");
      return(engines[engine].name);
     }

   string            EngineLabel(const int engine) const
     {
      if(engine < 0 || engine >= engine_count)
         return("adopted");
      return(engines[engine].label);
     }


   //--- the spec to manage or close a trade with: the configured one when it is for the trade's own broker
   //    symbol, else read from the terminal (the engine was switched off, or the symbol mapping changed, while
   //    the trade was open: it is still ours to look after)
   bool              SpecFor(const NkTrade &t, NkSpec &spec) const
     {
      for(int i = 0; i < pair_count; i++)
         if(pairs[i].base == t.base && pairs[i].spec.name == t.symbol)
           {
            spec = pairs[i].spec;
            return(true);
           }
      if(!NkReadSpec(t.symbol, t.base, spec))
         return(false);
      spec.deviation_points = NkDefaultDeviation(0.0);
      return(true);
     }

   //--- open trades whose engine is not enabled now (they keep SL, TP and their time exit; no stop management)
   int               OrphanTrades(void) const
     {
      int n = 0;
      for(int i = 0; i < trade_count; i++)
         if(!trades[i].paper && trades[i].engine < 0)
            n++;
      return(n);
     }

   bool              SymbolPaused(const string base) const
     {
      for(int i = 0; i < pair_count; i++)
         if(pairs[i].base == base && pairs[i].spread_paused)
            return(true);
      return(false);
     }

   //--- a short id that fits in an order comment and is unique on this account
   string            NewSignalId(const int engine, const datetime bar_utc)
     {
      signal_seq++;
      dirty = true;
      string code = (engine >= 0 && engine < engine_count) ? engines[engine].code : "X";
      return(StringFormat("%s-%X-%u", code, (uint)bar_utc, signal_seq % 100000));
     }

   //--- trades ------------------------------------------------------------
   int               AddTrade(const NkTrade &t)
     {
      ArrayResize(trades, trade_count + 1, 8);
      trades[trade_count] = t;
      dirty = true;
      return(trade_count++);
     }

   void              RemoveTrade(const int index)
     {
      if(index < 0 || index >= trade_count)
         return;
      for(int i = index; i < trade_count - 1; i++)
         trades[i] = trades[i + 1];
      trade_count--;
      ArrayResize(trades, trade_count, 8);
      dirty = true;
     }

   int               FindTrade(const ulong ticket, const bool paper) const
     {
      for(int i = 0; i < trade_count; i++)
         if(trades[i].paper == paper && trades[i].ticket == ticket)
            return(i);
      return(-1);
     }

   int               CountTrades(const bool paper) const
     {
      int n = 0;
      for(int i = 0; i < trade_count; i++)
         if(trades[i].paper == paper)
            n++;
      return(n);
     }

   //--- the ledger is kept in closing order (the loss-limit arithmetic and the daily counts rely on it); trades
   //    that closed while the EA was not running arrive in any order
   void              AddClosed(const NkClosed &c)
     {
      ArrayResize(ledger, ledger_count + 1, 256);
      int at = ledger_count;
      while(at > 0 && ledger[at - 1].close_time > c.close_time)
        {
         ledger[at] = ledger[at - 1];
         at--;
        }
      ledger[at] = c;
      ledger_count++;
      dirty = true;
     }

   //--- approvals -----------------------------------------------------------
   int               AddApproval(const NkApproval &a)
     {
      ArrayResize(approvals, approval_count + 1);
      approvals[approval_count] = a;
      return(approval_count++);
     }

   void              RemoveApproval(const int index)
     {
      if(index < 0 || index >= approval_count)
         return;
      for(int i = index; i < approval_count - 1; i++)
         approvals[i] = approvals[i + 1];
      approval_count--;
      ArrayResize(approvals, approval_count);
     }

   bool              ApprovalPendingFor(const string base) const
     {
      for(int i = 0; i < approval_count; i++)
         if(approvals[i].signal.base == base)
            return(true);
      return(false);
     }

   //--- the EA's own result -------------------------------------------------
   //    floating result (profit + swap) and equity at entry of every open EA position
   int               OpenResults(double &net[], double &base_equity[]) const
     {
      int n = 0;
      ArrayResize(net, trade_count);
      ArrayResize(base_equity, trade_count);
      for(int i = 0; i < trade_count; i++)
        {
         if(trades[i].paper)
            continue;
         if(!PositionSelectByTicket(trades[i].ticket))
            continue;
         net[n] = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
         base_equity[n] = trades[i].equity_at_entry;
         n++;
        }
      return(n);
     }

   //--- recompute the day's result, the drawdown and the week's result (EA-FR-20)
   void              RefreshResult(const datetime now_utc)
     {
      equity = AccountInfoDouble(ACCOUNT_EQUITY);
      double net[], base_equity[];
      int n = OpenResults(net, base_equity);
      datetime day = clock.DayStartUtc(now_utc, risk.trading_day);
      NkBotResultCalc(ledger, ledger_count, net, base_equity, n, equity, day, risk.drawdown_peak_since, result);
      floating_pct = NkFloatingPct(net, base_equity, n, equity);
      open_real = n;
      week_pct = 0.0;
      if(risk.max_weekly_loss_pct > 0)
        {
         NkBotResult week;
         NkBotResultCalc(ledger, ledger_count, net, base_equity, n, equity,
                         clock.WeekStartUtc(now_utc, risk.trading_day), risk.drawdown_peak_since, week);
         week_pct = week.day_pct;
        }
     }

   //--- an engine's own trades-per-day count (E6, PRD 16 B34); 0 = it shares MaxTradesPerSymbolPerDay
   int               OwnDailyCount(const int engine) const
     {
      if(engine < 0 || engine >= engine_count)
         return(0);
      return(engines[engine].trades_per_day);
     }

   bool              HasOwnDailyCount(const string engine_name) const
     {
      for(int i = 0; i < engine_count; i++)
         if(engines[i].name == engine_name)
            return(engines[i].trades_per_day > 0);
      return(false);
     }

   //--- does a trade of `engine_name` use up the turn of `signal`: an engine with its own count counts only its
   //    own trades, and its trades never use up the other engines' turn (the reference's separate scalp count)
   bool              SharesTurn(const string engine_name, const NkSignal &signal) const
     {
      string mine = EngineName(signal.engine);
      if(OwnDailyCount(signal.engine) > 0)
         return(engine_name == mine);
      if(HasOwnDailyCount(engine_name))
         return(false);
      return(risk.trades_scope != NK_SCOPE_ENGINE_PAIR || engine_name == mine);
     }

   //--- trades opened today that use up the signal's turn (EA-FR-21): open ones and closed ones
   int               TradesToday(const NkSignal &signal, const bool paper, const datetime now_utc, string &used_by) const
     {
      datetime day = clock.DayStartUtc(now_utc, risk.trading_day);
      int n = 0;
      used_by = "";
      for(int i = 0; i < trade_count; i++)
        {
         if(trades[i].paper != paper || trades[i].base != signal.base || trades[i].open_time < day)
            continue;
         if(!SharesTurn(trades[i].engine_name, signal))
            continue;
         n++;
         NoteUser(used_by, trades[i].engine_name, signal.engine);
        }
      for(int i = ledger_count - 1; i >= 0; i--)
        {
         if(ledger[i].close_time < day)
            break;                              // the ledger is in closing order: nothing older opened today
         if(ledger[i].paper != paper || ledger[i].base != signal.base || ledger[i].open_time < day)
            continue;
         if(!SharesTurn(ledger[i].engine_name, signal))
            continue;
         n++;
         NoteUser(used_by, ledger[i].engine_name, signal.engine);
        }
      return(n);
     }

   void              NoteUser(string &used_by, const string engine_name, const int asking) const
     {
      if(engine_name == EngineName(asking))
         return;
      string name = engine_name;
      for(int i = 0; i < engine_count; i++)
         if(engines[i].name == engine_name)
            name = engines[i].label;
      if(StringFind(used_by, name) >= 0)
         return;
      used_by += (StringLen(used_by) > 0 ? ", " : "") + name;
     }

   //--- EA-FR-56, B40: one open trade as a leg of its group. A live trade: the position's own profit and swap.
   //    A paper trade: from the quote, no swap. false when it cannot be read now
   bool              GroupLeg(const NkTrade &t, NkGroupLeg &leg) const
     {
      NkSpec spec;
      if(!SpecFor(t, spec) || !(spec.tick_size > 0))
         return(false);
      double open_price = t.entry, volume = t.volume;
      leg.swap = 0.0;
      if(!t.paper)
        {
         if(!PositionSelectByTicket(t.ticket))
            return(false);
         open_price = PositionGetDouble(POSITION_PRICE_OPEN);
         volume = PositionGetDouble(POSITION_VOLUME);
         leg.swap = PositionGetDouble(POSITION_SWAP);
         leg.net = PositionGetDouble(POSITION_PROFIT) + leg.swap;
        }
      else
        {
         NkTick tick;
         if(!NkGetTick(spec.name, clock, tick))
            return(false);
         double price = (t.side == NK_BUY) ? tick.bid : tick.ask;      // the closing side
         leg.net = (price - open_price) * t.side / spec.tick_size * spec.tick_value * volume;
        }
      leg.open_price = open_price;
      leg.volume = volume;
      leg.risk_money = MathAbs(open_price - t.initial_sl) / spec.tick_size * spec.tick_value * volume;
      return(true);
     }

   //--- what the risk check sees for this signal. In Watch the open trades and today's count are the paper
   //    ones; the loss limits always read the real trades (EA-FR-36: paper trades never count toward them).
   void              AccountStateFor(const NkSignal &signal, const bool paper, const datetime now_utc,
                                     NkAccountState &s)
     {
      NkAccountStateClear(s);
      RefreshResult(now_utc);
      s.equity = equity;
      s.day_pct = result.day_pct;
      s.drawdown_pct = result.drawdown_pct;
      s.week_pct = week_pct;
      s.floating_pct = paper ? 0.0 : floating_pct;   // B46: the limits read the real trades; so does this
      s.open_real = open_real;                       // B50: in Watch too
      s.pnl_today = result.pnl_today;
      double risk_money = 0.0;
      for(int i = 0; i < trade_count; i++)
        {
         if(trades[i].paper != paper)
            continue;
         s.open_total++;
         if(trades[i].base == signal.base)
            s.open_on_symbol++;
         //--- B40: the open trades on the signal's symbol and side, and what they make together now
         if(trades[i].base == signal.base && trades[i].side == signal.side)
           {
            s.group_open++;
            NkGroupLeg leg;
            if(GroupLeg(trades[i], leg))
               s.group_net += leg.net;
           }
         int k = ArraySize(s.open_bases);
         ArrayResize(s.open_bases, k + 1);
         ArrayResize(s.open_sides, k + 1);
         s.open_bases[k] = trades[i].base;
         s.open_sides[k] = trades[i].side;
         NkSpec spec;
         if(SpecFor(trades[i], spec))
           {
            double sl = trades[i].sl, volume = trades[i].volume, open_price = trades[i].entry;
            if(!paper && PositionSelectByTicket(trades[i].ticket))
              {
               sl = PositionGetDouble(POSITION_SL);
               volume = PositionGetDouble(POSITION_VOLUME);
               open_price = PositionGetDouble(POSITION_PRICE_OPEN);
              }
            risk_money += NkOpenRiskMoney(trades[i].side, open_price, sl, volume, spec);
           }
        }
      s.open_risk_pct = (equity > 0) ? NormalizeDouble(risk_money / equity * 100.0, 3) : 0.0;
      s.trades_today = TradesToday(signal, paper, now_utc, s.used_by);
     }

   //--- how many trades a pair opened today (the panel)
   int               PairTradesToday(const int pair, const datetime now_utc) const
     {
      datetime day = clock.DayStartUtc(now_utc, risk.trading_day);
      bool paper = (mode == NK_MODE_WATCH);
      int n = 0;
      for(int i = 0; i < trade_count; i++)
         if(trades[i].paper == paper && trades[i].engine_name == EngineName(pairs[pair].engine)
            && trades[i].base == pairs[pair].base && trades[i].open_time >= day)
            n++;
      for(int i = ledger_count - 1; i >= 0; i--)
        {
         if(ledger[i].close_time < day)
            break;
         if(ledger[i].paper == paper && ledger[i].engine_name == EngineName(pairs[pair].engine)
            && ledger[i].base == pairs[pair].base && ledger[i].open_time >= day)
            n++;
        }
      return(n);
     }
  };

#endif // NEKE_CONTEXT_MQH
