//+------------------------------------------------------------------+
//| Trader.mqh: the working parts of the main loop (PRD 6.2):        |
//| evaluating engines on closed bars, routing a signal by mode,     |
//| sending orders, approvals, reconciling against the terminal      |
//| (EA-FR-40, EA-FR-41), managing open trades (PRD 7.6), paper      |
//| trades (PRD 7.7), loss limits and the spread watch.              |
//| Reference: bot/engine.py, bot/paper.py, bot/reconciler.py.       |
//| (Not in the PRD's module table: it is the body of the main loop, |
//| kept out of the .mq5 so the tests can include it.)               |
//+------------------------------------------------------------------+
#ifndef NEKE_TRADER_MQH
#define NEKE_TRADER_MQH

#include "Context.mqh"
#include "Indicators.mqh"
#include "Entry.mqh"
#include "Orders.mqh"
#include "Manage.mqh"
#include "State.mqh"

class CNkTrader
  {
private:
   CNkContext       *m_ctx;
   CNkOrders        *m_orders;
   //--- orders whose result is unknown: adopted with their full data when the position turns up
   NkSignal          m_unknown[];
   double            m_unknown_equity[];
   datetime          m_unknown_at[];
   int               m_unknown_count;
   long              m_off_said[NK_MAX_PAIRS];   // B38: the UTC day a pair's signal in Off was last said in the log
   datetime          m_lock_minute;              // EA-FR-56: the minute the group lock was last looked at

   //--- wait before the next try of a failed request: 5 s, 10 s, ... up to 5 minutes. Each purpose (close,
   //    stop move, restoring SL / TP) has its own timer in the trade, so one never holds another back.
   void              Backoff(datetime &at, int &n, const datetime now)
     {
      n++;
      int wait = 5 * (1 << MathMin(n - 1, 6));
      at = now + MathMin(wait, 300);
     }

   bool              Due(const datetime at, const datetime now) const
     {
      return(at == 0 || now >= at);
     }

   static string     Row(const string name, const string value)
     {
      return("<tr><td>" + name + "</td><td style=\"text-align:left\">" + NkHtml(value) + "</td></tr>\r\n");
     }

   //--- the ATR series of an engine's own timeframe, to read "as of" a moment (trailing stops)
   bool              EngineAtr(const CNkEngine *engine, const string symbol, CBarCtx &x, double &atr[])
     {
      if(engine == NULL)
         return(false);
      int period = engine.atr_period;
      if(!NkLoadClosedBars(symbol, engine.tf, MathMax(50, 20 * period), m_ctx.clock, x))
         return(false);
      NkAtr(x, period, atr);
      return(x.n > period);
     }

   void              Note(const int pair, const string text)
     {
      datetime now = m_ctx.clock.NowUtc();
      if(pair >= 0 && pair < m_ctx.pair_count)
         m_ctx.journal.Note(now, m_ctx.EngineName(m_ctx.pairs[pair].engine), m_ctx.pairs[pair].base, text);
      else
         m_ctx.journal.Note(now, "", "", text);
     }

   void              RememberUnknown(const NkSignal &signal)
     {
      ArrayResize(m_unknown, m_unknown_count + 1);
      ArrayResize(m_unknown_equity, m_unknown_count + 1);
      ArrayResize(m_unknown_at, m_unknown_count + 1);
      m_unknown[m_unknown_count] = signal;
      m_unknown_equity[m_unknown_count] = AccountInfoDouble(ACCOUNT_EQUITY);
      m_unknown_at[m_unknown_count] = m_ctx.clock.NowUtc();
      m_unknown_count++;
     }

   int               FindUnknown(const string signal_id) const
     {
      for(int i = 0; i < m_unknown_count; i++)
         if(m_unknown[i].id == signal_id)
            return(i);
      return(-1);
     }

public:
                     CNkTrader(void)
     {
      m_ctx = NULL;
      m_orders = NULL;
      m_unknown_count = 0;
      ArrayInitialize(m_off_said, 0);
      m_lock_minute = 0;
     }

   void              Init(CNkContext *context, CNkOrders *order_manager)
     {
      m_ctx = context;
      m_orders = order_manager;
     }

   //+---------------------------------------------------------------+
   //| Modes (EA-FR-6..9)                                            |
   //+---------------------------------------------------------------+
   //--- `by_customer`: a panel click. A switch the EA makes itself (a loss limit, a refused account check)
   //    records why and stays until the customer switches back (EA-FR-8).
   //    `keep_choice` (B38): the switch to Watch for the licence, and the way back. The mode the customer chose
   //    stays in `chosen_mode`, so the EA can return to it when the licence is valid again
   void              SetMode(const ENUM_NK_MODE mode, const string reason, const bool by_customer,
                             const bool keep_choice = false)
     {
      if(mode == m_ctx.mode && (by_customer || reason == m_ctx.off_reason))
        {
         if(by_customer && m_ctx.chosen_mode != mode)
           {
            m_ctx.chosen_mode = mode;      // a click on the mode the licence put the EA in makes it the choice
            m_ctx.dirty = true;
           }
         return;
        }
      ENUM_NK_MODE old = m_ctx.mode;
      m_ctx.mode = mode;
      if(!keep_choice)
         m_ctx.chosen_mode = mode;
      m_ctx.off_reason = by_customer ? "" : reason;
      m_ctx.dirty = true;
      if(mode != NK_MODE_APPROVE && m_ctx.approval_count > 0)
        {
         for(int i = m_ctx.approval_count - 1; i >= 0; i--)
           {
            Note(m_ctx.approvals[i].signal.pair, "approval " + m_ctx.approvals[i].signal.id + " dropped: mode changed");
            m_ctx.RemoveApproval(i);
           }
        }
      string text = "mode " + NkModeName(old) + " -> " + NkModeName(mode);
      if(StringLen(reason) > 0)
         text += ": " + reason;
      Note(-1, text);
      m_ctx.notify.Send(text);
      //--- B38: the last 12 changes, for the report's diagnostics
      string lines[];
      int n = StringSplit(m_ctx.mode_history, '\n', lines);
      string kept = "";
      for(int i = MathMax(0, n - 11); i < n; i++)
         if(StringLen(lines[i]) > 0)
            kept += lines[i] + "\n";
      m_ctx.mode_history = kept + TimeToString(m_ctx.clock.NowUtc(), TIME_DATE | TIME_SECONDS) + " UTC  " + text
                           + (by_customer ? " (panel click)" : "");
     }

   //--- B38: what stands between the EA and a new trade right now, shortest first thing to fix; "" when nothing
   //    does and the EA is waiting for a signal. `todo` says what the customer does about it
   string            WhyNoTrades(string &todo) const
     {
      todo = "";
      if(m_ctx.pair_count == 0)
        {
         todo = "open the EA's inputs, load the preset for your broker and set Enable to true for an engine";
         return("no engine is switched on");
        }
      if(!m_ctx.licensed)
        {
         todo = m_ctx.licence_note;
         return("no valid licence");
        }
      if(!m_ctx.tester)
        {
         int block = Entry::TradingBlock();
         if(block != NK_TRADING_OK)
           {
            todo = NkTradingTodo(block);          // B46: the one for this cause
            return(NkTradingCause(block));
           }
        }
      if(m_ctx.mode == NK_MODE_OFF)
        {
         if(StringLen(m_ctx.off_reason) > 0)
           {
            todo = m_ctx.off_reason + ". Click Auto on the panel when that is solved";
            return("the EA switched itself off");
           }
         todo = "click Auto on the panel, then Auto again within 6 seconds";
         return("the mode is Off");
        }
      if(m_ctx.mode == NK_MODE_WATCH)
        {
         todo = "click Auto on the panel, then Auto again within 6 seconds";
         return("the mode is Watch: paper trades only");
        }
      int on = 0, capped = 0;
      for(int i = 0; i < m_ctx.pair_count; i++)
        {
         if(m_ctx.pairs[i].switch_on)
            on++;
         if(m_ctx.pairs[i].spec.max_spread_points > 0)
            capped++;
        }
      if(on == 0)
        {
         todo = "click the OFF button of an engine-symbol row on the panel";
         return("every engine-symbol switch is OFF");
        }
      if(capped == 0)
        {
         todo = "load the preset for your broker, or fill MaxSpreadPoints (for example XAUUSD=300)";
         return("no spread cap is set");
        }
      return("");
     }

   //--- B38: the state a customer sends to the seller when no trade comes, as an HTML section of the report.
   //    No key, no balance: the licence key is shown in part only
   string            DiagnosticsHtml(void) const
     {
      string todo;
      string why = WhyNoTrades(todo);
      string s = "<h2>Diagnostics</h2>\r\n<table>\r\n";
      s += Row("Version", NK_VERSION);
      s += Row("Account", IntegerToString(m_ctx.login) + (m_ctx.demo ? " (demo)" : " (real)") + " on " + m_ctx.server);
      s += Row("Mode", NkModeName(m_ctx.mode) + ", chosen by the customer: " + NkModeName(m_ctx.chosen_mode));
      s += Row("Taking new trades", StringLen(why) == 0 ? "yes: waiting for a signal" : "NO: " + why + ". " + todo);
      s += Row("Licence", m_ctx.licence_note);
      s += Row("Licence check", m_ctx.licence_detail);
      s += Row("Terminal allows Algo Trading", TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) ? "yes" : "NO");
      s += Row("This EA may trade", MQLInfoInteger(MQL_TRADE_ALLOWED) ? "yes" : "NO");
      s += Row("Account allows trading", AccountInfoInteger(ACCOUNT_TRADE_ALLOWED) ? "yes" : "NO");
      s += Row("Account allows Expert Advisors", AccountInfoInteger(ACCOUNT_TRADE_EXPERT) ? "yes" : "NO");
      s += Row("Open EA trades", IntegerToString(m_ctx.CountTrades(false)) + " live, " + IntegerToString(m_ctx.CountTrades(true))
               + " paper");
      s += Row("Warnings", StringLen(m_ctx.warnings) > 0 ? m_ctx.warnings : "none");
      string history = NkHtml(StringLen(m_ctx.mode_history) > 0 ? m_ctx.mode_history : "no change since the EA started");
      StringReplace(history, "\n", "<br>");
      s += "<tr><td>Mode changes</td><td style=\"text-align:left\">" + history + "</td></tr>\r\n";
      s += "</table>\r\n<table><tr><th>Engine / pair</th><th>Broker symbol</th><th>Switch</th><th>Spread cap</th>"
           "<th>Last decision</th></tr>\r\n";
      for(int i = 0; i < m_ctx.pair_count; i++)
         s += "<tr><td>" + NkHtml(m_ctx.EngineLabel(m_ctx.pairs[i].engine) + " / " + m_ctx.pairs[i].base) + "</td><td>"
              + NkHtml(m_ctx.pairs[i].spec.name) + "</td><td>" + (m_ctx.pairs[i].switch_on ? "on" : "OFF") + "</td><td>"
              + (m_ctx.pairs[i].spec.max_spread_points > 0 ? NkNum(m_ctx.pairs[i].spec.max_spread_points) : "NONE")
              + "</td><td style=\"text-align:left\">" + NkHtml(m_ctx.pairs[i].last_reason) + "</td></tr>\r\n";
      s += "</table>\r\n";
      return(s);
     }

   //--- can the customer switch to this mode now; "" when yes
   string            ModeRefused(const ENUM_NK_MODE mode) const
     {
      if(mode == NK_MODE_OFF || mode == NK_MODE_WATCH)
         return("");
      if(!m_ctx.licensed)
         return("no valid licence: Watch mode only (" + m_ctx.licence_note + ")");
      if(!m_ctx.tester)
        {
         string refused = Entry::TradingRefused();
         if(StringLen(refused) > 0)
            return(refused);
        }
      NkAccountState s;
      NkAccountStateClear(s);
      s.day_pct = m_ctx.result.day_pct;
      s.drawdown_pct = m_ctx.result.drawdown_pct;
      s.week_pct = m_ctx.week_pct;
      s.open_real = m_ctx.open_real;
      string breach = NkAccountBreach(s, m_ctx.risk);
      if(StringLen(breach) > 0)
         return(breach);
      return("");
     }

   //+---------------------------------------------------------------+
   //| Loss limits (EA-FR-20) and the spread watch (EA-FR-24)        |
   //+---------------------------------------------------------------+
   void              CheckLimits(const datetime now)
     {
      m_ctx.RefreshResult(now);
      if(m_ctx.mode != NK_MODE_APPROVE && m_ctx.mode != NK_MODE_AUTO)
         return;
      NkAccountState s;
      NkAccountStateClear(s);
      s.day_pct = m_ctx.result.day_pct;
      s.drawdown_pct = m_ctx.result.drawdown_pct;
      s.week_pct = m_ctx.week_pct;
      s.open_real = m_ctx.open_real;
      string breach = NkAccountBreach(s, m_ctx.risk);
      if(StringLen(breach) > 0)
         SetMode(NK_MODE_OFF, breach, false);
     }

   void              SpreadWatch(const datetime now)
     {
      datetime server_now = m_ctx.clock.NowServer();
      for(int i = 0; i < m_ctx.pair_count; i++)
        {
         double cap = m_ctx.pairs[i].spec.max_spread_points;
         string why;
         bool watch = (m_ctx.mode != NK_MODE_OFF && cap > 0 && m_ctx.pairs[i].switch_on
                       && NkTradableNow(m_ctx.pairs[i].spec.name, server_now, why));
         NkTick tick;
         if(!watch || !NkGetTick(m_ctx.pairs[i].spec.name, m_ctx.clock, tick))
           {
            //--- a closed market's stale quote is never a breach
            m_ctx.pairs[i].breach_since = 0;
            if(m_ctx.pairs[i].spread_paused)
              {
               m_ctx.pairs[i].spread_paused = false;
               Note(i, m_ctx.pairs[i].base + " spread pause lifted: its market closed or the pair is no longer traded");
              }
            continue;
           }
         double spread = NkSpreadPoints(tick, m_ctx.pairs[i].spec);
         if(spread <= cap)
           {
            m_ctx.pairs[i].breach_since = 0;
            if(m_ctx.pairs[i].spread_paused)
              {
               m_ctx.pairs[i].spread_paused = false;
               string text = StringFormat("%s trading again: spread %s <= %s pts (paused %d min)", m_ctx.pairs[i].base,
                                          NkNum(spread, 1), NkNum(cap, 1), (int)((now - m_ctx.pairs[i].paused_since) / 60));
               Note(i, text);
               m_ctx.notify.Log(text);
              }
            continue;
           }
         if(m_ctx.pairs[i].breach_since == 0)
            m_ctx.pairs[i].breach_since = now;
         if(!m_ctx.pairs[i].spread_paused && now - m_ctx.pairs[i].breach_since >= m_ctx.risk.spread_breach_seconds)
           {
            m_ctx.pairs[i].spread_paused = true;
            m_ctx.pairs[i].paused_since = now;
            string text = StringFormat("%s entries paused: spread %s > %s pts for %d s", m_ctx.pairs[i].base,
                                       NkNum(spread, 1), NkNum(cap, 1), m_ctx.risk.spread_breach_seconds);
            Note(i, text);
            m_ctx.notify.Log(text);
           }
        }
     }

   //+---------------------------------------------------------------+
   //| Engines on closed bars (PRD 6.2 step 4, EA-FR-11)             |
   //+---------------------------------------------------------------+
   void              RunEngines(const datetime now)
     {
      datetime quote_now = m_ctx.clock.QuoteServer();
      for(int i = 0; i < m_ctx.pair_count; i++)
        {
         CNkEngine *engine = m_ctx.pairs[i].impl;
         string symbol = m_ctx.pairs[i].spec.name;
         datetime last = NkLastClosedBar(symbol, engine.tf, quote_now);
         if(last == 0 || (last <= m_ctx.pairs[i].last_bar && !m_ctx.pairs[i].retry))
            continue;
         datetime before = m_ctx.pairs[i].last_bar;
         m_ctx.pairs[i].last_bar = last;        // each closed bar is evaluated once
         m_ctx.pairs[i].retry = false;
         m_ctx.dirty = true;
         int tf_s = PeriodSeconds(engine.tf);
         datetime bar_utc = m_ctx.clock.ServerToUtc(last);
         NkDecision d;
         //--- B55: an engine with rule exits is asked about its open trades also while its pair is switched off
         bool exits = (engine.HasRuleExits() && OpenTradesOf(i) > 0);
         bool entries = m_ctx.pairs[i].switch_on;
         if(!entries && !exits)
            continue;
         if(quote_now - (last + tf_s) > m_ctx.catch_up_seconds)
           {
            //--- the terminal was closed or the EA was just attached: an old bar is never acted on. Measured on
            //    the quote clock, so a quiet market or a wrong computer clock does not make a bar look old
            NkDecisionNone(d, "bar closed while the EA was not running: not evaluated");
            if(entries)
               Remember(i, bar_utc, d);
            continue;
           }
         if(!engine.Wants(bar_utc))
           {
            NkDecisionNone(d, engine.kind == NK_ENGINE_ORDER_BLOCK ? "outside session" : "outside entry window");
            if(entries)
               Remember(i, bar_utc, d);
            continue;
           }
         CBarCtx x;
         if(!SeriesInfoInteger(symbol, engine.tf, SERIES_SYNCHRONIZED)
            || !NkLoadClosedBars(symbol, engine.tf, engine.HistoryBars(), m_ctx.clock, x) || x.n == 0
            || x.t[x.n - 1] != bar_utc)
           {
            //--- the terminal is still loading this history: a decision on part of it would not be the tested one
            NkDecisionNone(d, "bars not ready in the terminal");
            Remember(i, bar_utc, d);
            m_ctx.pairs[i].last_bar = before;
            m_ctx.pairs[i].retry = true;        // look again next second
            continue;
           }
         NkTick tick;
         if(!NkGetTick(symbol, m_ctx.clock, tick))
           {
            NkDecisionNone(d, "no quote for " + symbol);
            Remember(i, bar_utc, d);
            continue;
           }
         //--- B48: a bar that cannot be real (the first bar after the account was changed, 2026-12-02): no decision
         //    on it, and a look again next second, as for a history that is still loading
         string fault = NkBarsFault(x, tick);
         if(StringLen(fault) > 0)
           {
            NkDecisionNone(d, "bars not ready in the terminal: " + fault);
            Remember(i, bar_utc, d);
            m_ctx.pairs[i].last_bar = before;
            m_ctx.pairs[i].retry = true;
            continue;
           }
         engine.Prepare(x);
         if(exits)
            RuleExits(i, engine, x, now);       // B55: before any entry on this bar
         if(!entries)
            continue;
         engine.Evaluate(x, x.n - 1, tick, m_ctx.pairs[i].spec, d);
         if(d.has_signal)
           {
            d.signal.engine = m_ctx.pairs[i].engine;
            d.signal.pair = i;
            d.signal.base = m_ctx.pairs[i].base;
            d.signal.symbol = symbol;
            d.signal.id = m_ctx.NewSignalId(d.signal.engine, bar_utc);
            d.signal.created = now;
            d.signal.atr_ratio = (m_ctx.risk.high_vol_atr_ratio > 0) ? NkVolRatio(x.atr, x.n) : 0.0;
           }
         Remember(i, bar_utc, d);
         if(d.has_signal)
            HandleSignal(d.signal);
        }
     }

   //--- the open trades (real or paper) of a pair
   int               OpenTradesOf(const int pair) const
     {
      int count = 0;
      for(int k = 0; k < m_ctx.trade_count; k++)
         if(m_ctx.trades[k].engine == m_ctx.pairs[pair].engine && m_ctx.trades[k].base == m_ctx.pairs[pair].base)
            count++;
      return(count);
     }

   //--- PRD 16 B55: an engine whose rule closes its own trades is asked, on its newest closed bar, about each open
   //    trade of the pair that opened before that bar closed. A real one is closed at the market with the label
   //    "rule" (asked again until it is gone: ManageLive); a paper one at the quote. Adopted trades are left to
   //    their stop, target and time exit
   void              RuleExits(const int pair, const CNkEngine *engine, const CBarCtx &x, const datetime now)
     {
      if(x.n == 0)
         return;
      datetime bar_close = x.t[x.n - 1] + x.tf_s;
      for(int k = m_ctx.trade_count - 1; k >= 0; k--)
        {
         if(m_ctx.trades[k].engine != m_ctx.pairs[pair].engine || m_ctx.trades[k].base != m_ctx.pairs[pair].base
            || m_ctx.trades[k].adopted || StringLen(m_ctx.trades[k].pending_close) > 0
            || m_ctx.trades[k].open_time >= bar_close)
            continue;
         string why;
         if(!engine.ExitNow(x, x.n - 1, m_ctx.trades[k].side, m_ctx.trades[k].open_time, why))
            continue;
         string text = (m_ctx.trades[k].paper ? "paper trade " : "position ") + IntegerToString((long)m_ctx.trades[k].ticket)
                       + " rule exit: " + why;
         Note(pair, text);
         m_ctx.notify.Log(m_ctx.EngineLabel(m_ctx.trades[k].engine) + " " + m_ctx.trades[k].base + ": " + text);
         if(m_ctx.trades[k].paper)
           {
            NkTick tick;
            if(NkGetTick(m_ctx.pairs[pair].spec.name, m_ctx.clock, tick))
               ClosePaper(k, "rule", (m_ctx.trades[k].side == NK_BUY ? tick.bid : tick.ask), now);
           }
         else
            TryClose(k, "rule", now);
        }
     }

   //--- B54 (2): what the size of a pair's signal carried against the risk set for it, for the panel. A decision
   //    that stopped before the size leaves the numbers of the one before
   void              NoteRisk(const int pair, const NkEntry &e)
     {
      if(pair < 0 || pair >= m_ctx.pair_count || !(e.set_pct > 0))
         return;
      m_ctx.pairs[pair].risk_set_pct = e.set_pct;
      m_ctx.pairs[pair].risk_size_pct = e.size_pct;
     }

   //--- the last decision of a pair, for the panel and the journal (EA-FR-14)
   void              Remember(const int pair, const datetime bar_utc, const NkDecision &d)
     {
      //--- the same answer for the same bar (a retry) is journaled once
      if(m_ctx.pairs[pair].last_reason_bar == bar_utc && m_ctx.pairs[pair].last_reason == d.reason && !d.has_signal)
         return;
      m_ctx.pairs[pair].last_reason = d.reason;
      m_ctx.pairs[pair].last_reason_bar = bar_utc;
      m_ctx.pairs[pair].last_signal = d.has_signal;
      m_ctx.journal.Decision(m_ctx.clock.NowUtc(), m_ctx.EngineName(m_ctx.pairs[pair].engine), m_ctx.pairs[pair].base,
                             bar_utc, d, m_ctx.pairs[pair].spec.digits);
     }

   //+---------------------------------------------------------------+
   //| A signal, by mode (EA-FR-6, EA-FR-16)                         |
   //+---------------------------------------------------------------+
   void              HandleSignal(const NkSignal &signal)
     {
      string head = StringFormat("%s %s %s @ %s sl %s tp %s", m_ctx.EngineLabel(signal.engine), NkSideName(signal.side),
                                 signal.base, NkNum(signal.entry, 8), NkNum(signal.sl, 8), NkNum(signal.tp, 8));
      if(m_ctx.mode == NK_MODE_OFF)
        {
         Note(signal.pair, "signal " + signal.id + " logged only (mode Off): " + head);
         //--- B38: said in the Experts log too, once a day for each pair: a customer who waits for trades in
         //    Off otherwise sees nothing
         long day = (long)m_ctx.clock.NowUtc() / 86400;
         if(signal.pair >= 0 && signal.pair < NK_MAX_PAIRS && m_off_said[signal.pair] != day)
           {
            m_off_said[signal.pair] = day;
            m_ctx.notify.Log(head + ": not traded, the mode is Off (click Auto on the panel to trade). Said once a "
                             "day for each engine-symbol pair");
           }
         return;
        }
      NkEntry e;
      Entry::Decide(m_ctx, signal, e);
      NoteRisk(signal.pair, e);
      if(!e.ok)
        {
         string text = "signal " + signal.id + " blocked (" + e.stage + "): " + e.reason;
         Note(signal.pair, text);
         m_ctx.notify.Log(head + ": " + text);
         m_ctx.pairs[signal.pair].last_reason = "signal blocked: " + e.reason;
         if(e.force_off)
            SetMode(NK_MODE_OFF, e.reason, false);
         return;
        }
      if(m_ctx.mode == NK_MODE_WATCH)
        {
         OpenPaper(e);
         return;
        }
      if(m_ctx.mode == NK_MODE_APPROVE)
        {
         if(m_ctx.ApprovalPendingFor(signal.base))
           {
            Note(signal.pair, "signal " + signal.id + " blocked: an approval for " + signal.base + " is already pending");
            return;
           }
         NkApproval a;
         a.signal = signal;                 // the original signal: the Yes is checked against it again
         a.volume = e.volume;
         a.risk_note = e.reason;
         a.expires = m_ctx.clock.NowUtc() + m_ctx.risk.approval_timeout_seconds;
         m_ctx.AddApproval(a);
         Note(signal.pair, "signal " + signal.id + " waiting for approval: " + e.reason);
         m_ctx.notify.Send("signal waiting for your Yes / No: " + head + " (" + e.reason + ")");
         return;
        }
      Execute(e);
     }

   //--- the customer's Yes: steps 1 to 6 run again at this moment (EA-FR-16)
   void              Approve(const int index)
     {
      if(index < 0 || index >= m_ctx.approval_count)
         return;
      NkSignal signal = m_ctx.approvals[index].signal;
      m_ctx.RemoveApproval(index);
      if(m_ctx.mode != NK_MODE_APPROVE && m_ctx.mode != NK_MODE_AUTO)
        {
         Note(signal.pair, "approval " + signal.id + " ignored: mode is " + NkModeName(m_ctx.mode));
         return;
        }
      NkEntry e;
      Entry::Decide(m_ctx, signal, e);
      NoteRisk(signal.pair, e);
      if(!e.ok)
        {
         string text = "approved signal " + signal.id + " not sent (" + e.stage + "): " + e.reason;
         Note(signal.pair, text);
         m_ctx.notify.Send(text);
         if(e.force_off)
            SetMode(NK_MODE_OFF, e.reason, false);
         return;
        }
      Execute(e);
     }

   void              Reject(const int index)
     {
      if(index < 0 || index >= m_ctx.approval_count)
         return;
      Note(m_ctx.approvals[index].signal.pair, "signal " + m_ctx.approvals[index].signal.id + " rejected by the customer");
      m_ctx.RemoveApproval(index);
     }

   void              ExpireApprovals(const datetime now)
     {
      for(int i = m_ctx.approval_count - 1; i >= 0; i--)
        {
         if(now < m_ctx.approvals[i].expires)
            continue;
         Note(m_ctx.approvals[i].signal.pair, "signal " + m_ctx.approvals[i].signal.id + " expired without an answer");
         m_ctx.RemoveApproval(i);
        }
     }

   //+---------------------------------------------------------------+
   //| Sending the order (PRD 7.5)                                   |
   //+---------------------------------------------------------------+
   bool              Execute(const NkEntry &e)
     {
      if(m_ctx.mode != NK_MODE_APPROVE && m_ctx.mode != NK_MODE_AUTO)
         return(false);
      NkSpec spec = m_ctx.pairs[e.live.pair].spec;
      long magic = m_ctx.engines[e.live.engine].magic;
      double equity = AccountInfoDouble(ACCOUNT_EQUITY);
      NkOrderOutcome out;
      m_orders.Open(e.live, e.volume, magic, spec, NkMaxDriftPrice(e.live, m_ctx.risk), out);
      string head = StringFormat("%s %s %s", NkSideName(e.live.side), NkNum(e.volume, 8), e.live.base);
      if(out.unknown)
        {
         RememberUnknown(e.live);
         string text = "order result unknown for " + head + ": " + out.message
                       + ". The EA checks the terminal's positions: a filled order is adopted, otherwise nothing was opened.";
         Note(e.live.pair, text);
         m_ctx.notify.Send(text);
         return(false);
        }
      if(!out.ok)
        {
         string text = "order failed for " + head + ": " + out.message;
         Note(e.live.pair, text);
         m_ctx.notify.Log(text);
         m_ctx.pairs[e.live.pair].last_reason = "order failed: " + out.message;
         if(out.needs_owner)
            SetMode(NK_MODE_OFF, "the terminal refuses trading (" + NkRetcodeName(out.retcode) + "): enable Algo Trading", false);
         return(false);
        }
      NkTrade t;
      NkTradeClear(t);
      t.paper = false;
      t.ticket = out.ticket;
      t.signal_id = e.live.id;
      t.engine = e.live.engine;
      t.engine_name = m_ctx.EngineName(e.live.engine);
      t.magic = magic;
      t.base = e.live.base;
      t.symbol = spec.name;
      t.side = e.live.side;
      t.entry = out.price;
      t.requested = e.live.entry;
      t.initial_sl = NkRound(e.live.sl, spec.digits);
      t.sl = t.initial_sl;
      t.tp = NkRound(e.live.tp, spec.digits);
      t.volume = out.volume;
      t.equity_at_entry = equity;
      t.risk_pct = e.risk_pct;
      t.open_time = m_ctx.clock.NowUtc();
      t.expires = e.live.expires;
      t.tf_seconds = PeriodSeconds(m_ctx.engines[e.live.engine].tf);
      t.spread_pts = NkSpreadPoints(e.tick, spec);
      t.slippage_pts = NormalizeDouble((out.price - e.live.entry) * e.live.side / spec.point, 1);
      if(!PositionSelectByTicket(t.ticket))
        {
         //--- the position's ticket is normally the order's; when a broker numbers it differently, find it by
         //    the signal id in its comment
         ulong found = m_orders.FindBySignal(e.live.id, magic);
         if(found != 0)
            t.ticket = found;
        }
      t.position_id = t.ticket;
      if(PositionSelectByTicket(t.ticket))
        {
         t.entry = PositionGetDouble(POSITION_PRICE_OPEN);
         t.open_time = m_ctx.clock.ServerToUtc((datetime)PositionGetInteger(POSITION_TIME));
         t.position_id = (ulong)PositionGetInteger(POSITION_IDENTIFIER);
        }
      int index = m_ctx.AddTrade(t);
      Protect(index, m_ctx.clock.NowUtc());
      string text = StringFormat("trade opened: %s at %s, SL %s, TP %s (%s)", head, DoubleToString(t.entry, spec.digits),
                                 DoubleToString(t.sl, spec.digits), DoubleToString(t.tp, spec.digits), e.reason);
      Note(e.live.pair, text);
      m_ctx.notify.Send(text);
      return(true);
     }

   //--- principle 1: a position of ours without a broker-side stop or target gets them back at once. When the
   //    price is already beyond the stop the EA knows, the position is closed at market instead: that stop
   //    can no longer be set. When neither can be done the EA says so loudly and switches itself Off.
   void              Protect(const int index, const datetime now)
     {
      if(index < 0 || index >= m_ctx.trade_count || m_ctx.trades[index].paper)
         return;
      ulong ticket = m_ctx.trades[index].ticket;
      if(!PositionSelectByTicket(ticket))
         return;
      double held_sl = PositionGetDouble(POSITION_SL);
      double held_tp = PositionGetDouble(POSITION_TP);
      if(held_sl > 0 && held_tp > 0)
        {
         m_ctx.trades[index].protect_at = 0;
         m_ctx.trades[index].protect_n = 0;
         return;
        }
      if(!Due(m_ctx.trades[index].protect_at, now))
         return;
      int side = m_ctx.trades[index].side;
      double want_sl = (held_sl > 0) ? held_sl : m_ctx.trades[index].sl;
      double want_tp = (held_tp > 0) ? held_tp : m_ctx.trades[index].tp;
      NkSpec spec;
      if(!m_ctx.SpecFor(m_ctx.trades[index], spec))
        {
         if(m_ctx.trades[index].protect_n == 0)
            m_ctx.notify.Send(StringFormat("WARNING: position %I64u on %s has no stop loss or take profit and its symbol "
                                           "cannot be read: protect or close it by hand now", ticket, m_ctx.trades[index].symbol));
         Backoff(m_ctx.trades[index].protect_at, m_ctx.trades[index].protect_n, now);
         return;
        }
      if(!(want_sl > 0) || !(want_tp > 0))
        {
         //--- an adopted position that never had them: the EA cannot know where they belong
         if(m_ctx.trades[index].protect_n % 12 == 0)
            m_ctx.notify.Send(StringFormat("WARNING: position %I64u on %s has no stop loss or take profit and the EA does "
                                           "not know them: set them by hand now", ticket, m_ctx.trades[index].symbol));
         Backoff(m_ctx.trades[index].protect_at, m_ctx.trades[index].protect_n, now);
         return;
        }
      NkTick tick;
      if(NkGetTick(spec.name, m_ctx.clock, tick))
        {
         bool crossed = (side == NK_BUY) ? (tick.bid <= want_sl) : (tick.ask >= want_sl);
         if(crossed)
           {
            m_ctx.notify.Send(StringFormat("position %I64u on %s had no stop loss and the price is beyond its stop %s: "
                                           "closing it at market", ticket, m_ctx.trades[index].symbol,
                                           DoubleToString(want_sl, spec.digits)));
            Backoff(m_ctx.trades[index].protect_at, m_ctx.trades[index].protect_n, now);
            m_ctx.trades[index].close_at = 0;       // this close does not wait for an earlier failed one
            TryClose(index, "sl", now);
            return;
           }
        }
      NkOrderOutcome out;
      m_orders.Modify(ticket, spec, want_sl, want_tp, m_ctx.trades[index].signal_id, out);
      if(out.ok)
        {
         m_ctx.trades[index].protect_at = 0;
         m_ctx.trades[index].protect_n = 0;
         m_ctx.notify.Log(StringFormat("stop and target restored on position %I64u", ticket));
         return;
        }
      bool first = (m_ctx.trades[index].protect_n == 0);
      Backoff(m_ctx.trades[index].protect_at, m_ctx.trades[index].protect_n, now);
      if(first)
         m_ctx.notify.Send(StringFormat("WARNING: position %I64u on %s is without a stop loss or take profit and they "
                                        "could not be set (%s); the EA keeps trying", ticket, m_ctx.trades[index].symbol,
                                        out.message));
      if(m_ctx.mode == NK_MODE_APPROVE || m_ctx.mode == NK_MODE_AUTO)
         SetMode(NK_MODE_OFF, "a position could not be protected with SL and TP", false);
     }

   //+---------------------------------------------------------------+
   //| Paper trades (PRD 7.7)                                        |
   //+---------------------------------------------------------------+
   void              OpenPaper(const NkEntry &e)
     {
      NkSpec spec = m_ctx.pairs[e.live.pair].spec;
      NkTrade t;
      NkTradeClear(t);
      t.paper = true;
      t.ticket = ++m_ctx.paper_seq;
      t.signal_id = e.live.id;
      t.engine = e.live.engine;
      t.engine_name = m_ctx.EngineName(e.live.engine);
      t.magic = m_ctx.engines[e.live.engine].magic;
      t.base = e.live.base;
      t.symbol = spec.name;
      t.side = e.live.side;
      t.entry = e.live.entry;            // the price an order would have used
      t.requested = e.live.entry;
      t.initial_sl = NkRound(e.live.sl, spec.digits);
      t.sl = t.initial_sl;
      t.tp = NkRound(e.live.tp, spec.digits);
      t.volume = e.volume;
      t.equity_at_entry = AccountInfoDouble(ACCOUNT_EQUITY);
      t.risk_pct = e.risk_pct;
      t.open_time = m_ctx.clock.NowUtc();
      t.expires = e.live.expires;
      t.tf_seconds = PeriodSeconds(m_ctx.engines[e.live.engine].tf);
      t.spread_pts = NkSpreadPoints(e.tick, spec);
      t.last_m1 = t.open_time;
      m_ctx.AddTrade(t);
      string text = StringFormat("paper trade opened: %s %s at %s, SL %s, TP %s (%s)", NkSideName(t.side), t.base,
                                 DoubleToString(t.entry, spec.digits), DoubleToString(t.sl, spec.digits),
                                 DoubleToString(t.tp, spec.digits), e.reason);
      Note(e.live.pair, text);
      m_ctx.notify.Log(text);
     }

   void              ClosePaper(const int index, const string label, const double raw_price, const datetime when)
     {
      NkTrade t = m_ctx.trades[index];
      NkSpec spec;
      int digits = m_ctx.SpecFor(t, spec) ? spec.digits : 5;
      double fraction = 0.5;
      CNkEngine *impl = m_ctx.ImplFor(t.engine, t.base);
      if(impl != NULL)
         fraction = impl.mgmt.partial_fraction;
      double price = NkRound(NkBlendedExit(t.partial_done, t.partial_price, fraction, raw_price), digits);
      double r = NormalizeDouble(NkRMultiple(t.side, t.entry, price, t.initial_sl), 3);
      NkClosed c;
      c.paper = true;
      c.open_time = t.open_time;
      c.close_time = when;
      c.engine = t.engine;
      c.engine_name = t.engine_name;
      c.base = t.base;
      c.side = t.side;
      c.net = 0.0;
      c.equity_at_entry = t.equity_at_entry;
      c.r = r;
      c.label = label;
      m_ctx.AddClosed(c);
      m_ctx.journal.Trade(t, t.engine_name, when, price, 0.0, 0.0, 0.0, r, label, digits);
      m_ctx.notify.Log(StringFormat("paper trade closed: %s %s %+.2fR (%s)", NkSideName(t.side), t.base, r, label));
      m_ctx.RemoveTrade(index);
     }

   //--- closed M1 bars since the last look, then the quote, then the time exit (reference: bot/paper.py)
   void              UpdatePaper(const datetime now)
     {
      for(int i = m_ctx.trade_count - 1; i >= 0; i--)
        {
         if(!m_ctx.trades[i].paper)
            continue;
         NkSpec spec;
         if(!m_ctx.SpecFor(m_ctx.trades[i], spec))
            continue;
         NkManagement mgmt;
         NkManagementOff(mgmt);
         CNkEngine *impl = m_ctx.ImplFor(m_ctx.trades[i].engine, m_ctx.trades[i].base);
         if(impl != NULL)
            mgmt = impl.mgmt;
         string label = "";
         double price = 0.0;
         datetime when = now;
         bool closed = false;
         if(now - m_ctx.trades[i].last_m1 >= 60)
           {
            //--- bars that opened after the trade did (the minute of the entry is covered by the quote checks)
            datetime from_utc = (m_ctx.trades[i].last_m1 <= m_ctx.trades[i].open_time)
                                ? m_ctx.trades[i].open_time + 1 : m_ctx.trades[i].last_m1;
            from_utc = from_utc + ((60 - (from_utc % 60)) % 60);   // the next bar boundary
            CBarCtx m1;
            if(NkLoadBarsRange(spec.name, PERIOD_M1, m_ctx.clock.UtcToServer(from_utc), m_ctx.clock.UtcToServer(now),
                               m_ctx.clock, m1) && m1.n > 0)
              {
               CBarCtx tfx;
               double atr[];
               bool have_atr = (mgmt.trail_atr_mult > 0) && EngineAtr(impl, spec.name, tfx, atr);
               for(int k = 0; k < m1.n && !closed; k++)
                 {
                  double spread = m1.spread[k] * spec.point;
                  double atr_now = have_atr ? NkAtrAsOf(tfx, atr, m1.t[k] + 60) : NK_NA;
                  closed = NkPaperBar(m_ctx.trades[i], mgmt, m1.t[k], m1.o[k], m1.h[k], m1.l[k], m1.c[k], spread,
                                      atr_now, spec.digits, label, price, when);
                 }
               m_ctx.trades[i].last_m1 = m1.t[m1.n - 1] + 60;
               m_ctx.dirty = true;
              }
           }
         NkTick tick;
         bool have_tick = NkGetTick(spec.name, m_ctx.clock, tick);
         if(!closed && have_tick)
           {
            string hit;
            if(NkResolveTickExit(m_ctx.trades[i].side, m_ctx.trades[i].sl, m_ctx.trades[i].tp, tick.bid, tick.ask, hit, price))
              {
               label = (hit == "sl") ? NkExitLabel(m_ctx.trades[i].entry, m_ctx.trades[i].initial_sl, m_ctx.trades[i].sl) : "tp";
               when = now;
               closed = true;
              }
           }
         if(!closed && have_tick && m_ctx.trades[i].expires > 0 && now >= m_ctx.trades[i].expires)
           {
            label = "time";
            price = (m_ctx.trades[i].side == NK_BUY) ? tick.bid : tick.ask;
            when = now;
            closed = true;
           }
         if(closed)
            ClosePaper(i, label, price, when);
        }
     }

   //+---------------------------------------------------------------+
   //| Reconciling with the terminal (EA-FR-40, EA-FR-41)            |
   //+---------------------------------------------------------------+
   void              Adopt(const ulong ticket)
     {
      //--- the position is selected
      ulong position_id = (ulong)PositionGetInteger(POSITION_IDENTIFIER);
      string comment_id = CNkOrders::SignalIdFromComment(PositionGetString(POSITION_COMMENT));
      //--- a trade the book already holds under another ticket: the same position (a broker may give a
      //    position a new ticket; its identifier and its comment stay), or the same signal with its own
      //    position gone. That is this trade's position, not a new one.
      for(int i = 0; i < m_ctx.trade_count; i++)
        {
         if(m_ctx.trades[i].paper || m_ctx.trades[i].ticket == ticket)
            continue;
         bool same_position = (position_id != 0 && m_ctx.trades[i].position_id == position_id);
         bool same_signal = (StringLen(comment_id) > 0 && m_ctx.trades[i].signal_id == comment_id);
         if(!same_position && !same_signal)
            continue;
         if(PositionSelectByTicket(m_ctx.trades[i].ticket))
           {
            PositionSelectByTicket(ticket);          // that trade has its own position: select ours again
            continue;
           }
         m_ctx.trades[i].ticket = ticket;
         if(position_id != 0)
            m_ctx.trades[i].position_id = position_id;
         m_ctx.trades[i].gone_since = 0;
         m_ctx.trades[i].gone_alerted = false;
         m_ctx.dirty = true;
         return;
        }
      if(!PositionSelectByTicket(ticket))
         return;
      NkTrade t;
      NkTradeClear(t);
      t.paper = false;
      t.ticket = ticket;
      t.position_id = (position_id != 0) ? position_id : ticket;
      t.magic = PositionGetInteger(POSITION_MAGIC);
      t.engine = m_ctx.EngineByMagic(t.magic);
      t.engine_name = m_ctx.EngineName(t.engine);
      t.symbol = PositionGetString(POSITION_SYMBOL);
      t.base = t.symbol;
      for(int i = 0; i < m_ctx.pair_count; i++)
         if(m_ctx.pairs[i].spec.name == t.symbol)
            t.base = m_ctx.pairs[i].base;
      t.side = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? NK_BUY : NK_SELL;
      t.entry = PositionGetDouble(POSITION_PRICE_OPEN);
      t.requested = t.entry;
      t.sl = PositionGetDouble(POSITION_SL);
      t.initial_sl = t.sl;               // no saved state: the current stop is the initial stop
      t.tp = PositionGetDouble(POSITION_TP);
      t.volume = PositionGetDouble(POSITION_VOLUME);
      t.open_time = m_ctx.clock.ServerToUtc((datetime)PositionGetInteger(POSITION_TIME));
      t.expires = 0;                     // ... and there is no expiry
      t.signal_id = comment_id;
      t.tf_seconds = (t.engine >= 0) ? PeriodSeconds(m_ctx.engines[t.engine].tf) : 300;
      t.adopted = true;
      int known = FindUnknown(t.signal_id);
      if(known >= 0)
        {
         //--- an order whose result was lost: its signal is known, so nothing is missing
         t.requested = m_unknown[known].entry;
         t.initial_sl = m_unknown[known].sl;
         t.expires = m_unknown[known].expires;
         t.equity_at_entry = m_unknown_equity[known];
         t.adopted = false;
        }
      int index = m_ctx.AddTrade(t);
      string text = StringFormat("%s position %I64u on %s (%s %s lots)%s", (t.adopted ? "adopted" : "found the filled"),
                                 ticket, t.symbol, NkSideName(t.side), NkNum(t.volume, 8),
                                 (t.adopted ? ": no saved state, its current stop is taken as the initial stop and it has no time exit" : ""));
      Note(-1, text);
      m_ctx.notify.Send(text);
      Protect(index, m_ctx.clock.NowUtc());
     }

   //--- a trade of ours whose position is gone: read its deals and journal it. Returns false while the deals
   //    are not in the history. A trade is never written off without its deals: its result would be missing
   //    from the loss limits. After five minutes the EA says so once and keeps looking.
   bool              CloseOut(const int index, const datetime now)
     {
      NkTrade t = m_ctx.trades[index];
      NkSpec spec;
      int digits = m_ctx.SpecFor(t, spec) ? spec.digits : (int)SymbolInfoInteger(t.symbol, SYMBOL_DIGITS);
      double profit = 0.0, commission = 0.0, swap = 0.0;
      double out_volume = 0.0, out_value = 0.0;
      datetime out_time = 0;
      long out_reason = -1;
      ulong position_id = (t.position_id != 0) ? t.position_id : t.ticket;
      if(HistorySelectByPosition(position_id))
        {
         int total = HistoryDealsTotal();
         for(int k = 0; k < total; k++)
           {
            ulong deal = HistoryDealGetTicket(k);
            if(deal == 0)
               continue;
            profit += HistoryDealGetDouble(deal, DEAL_PROFIT);
            commission += HistoryDealGetDouble(deal, DEAL_COMMISSION) + HistoryDealGetDouble(deal, DEAL_FEE);
            swap += HistoryDealGetDouble(deal, DEAL_SWAP);
            long entry = HistoryDealGetInteger(deal, DEAL_ENTRY);
            if(entry == DEAL_ENTRY_OUT || entry == DEAL_ENTRY_OUT_BY || entry == DEAL_ENTRY_INOUT)
              {
               double v = HistoryDealGetDouble(deal, DEAL_VOLUME);
               out_volume += v;
               out_value += v * HistoryDealGetDouble(deal, DEAL_PRICE);
               datetime when = (datetime)HistoryDealGetInteger(deal, DEAL_TIME);
               if(when >= out_time)
                 {
                  out_time = when;
                  out_reason = HistoryDealGetInteger(deal, DEAL_REASON);
                 }
              }
           }
        }
      if(!(out_volume > 0))
        {
         if(m_ctx.trades[index].gone_since == 0)
            m_ctx.trades[index].gone_since = now;
         if(!m_ctx.trades[index].gone_alerted && now - m_ctx.trades[index].gone_since >= 300)
           {
            m_ctx.trades[index].gone_alerted = true;
            m_ctx.notify.Send(StringFormat("position %I64u on %s is no longer open, but its closing deal is not in the "
                                           "account history yet. The EA keeps looking; until then the trade counts as "
                                           "open. Check the History tab.", t.ticket, t.symbol));
           }
         return(false);
        }
      double close_price = out_value / out_volume;
      datetime close_utc = (out_time > 0) ? m_ctx.clock.ServerToUtc(out_time) : now;
      string label = "manual";
      if(out_reason == DEAL_REASON_SL || out_reason == DEAL_REASON_SO)
         label = NkStopLabel(t.side, t.entry, t.initial_sl, t.sl, "sl");
      else
         if(out_reason == DEAL_REASON_TP)
            label = "tp";
         else
            if(out_reason == DEAL_REASON_EXPERT && StringLen(t.pending_close) > 0)
               label = t.pending_close;
      double r = NormalizeDouble(NkRMultiple(t.side, t.entry, close_price, t.initial_sl), 3);
      double net = profit + commission + swap;
      NkClosed c;
      c.paper = false;
      c.open_time = t.open_time;
      c.close_time = close_utc;
      c.engine = t.engine;
      c.engine_name = t.engine_name;
      c.base = t.base;
      c.side = t.side;
      c.net = net;
      c.equity_at_entry = t.equity_at_entry;
      c.r = r;
      c.label = label;
      m_ctx.AddClosed(c);
      m_ctx.journal.Trade(t, t.engine_name, close_utc, close_price, profit, commission, swap, r, label, digits);
      string text = StringFormat("trade closed: %s %s %+.2f %s (%+.2fR, %s)", NkSideName(t.side), t.base, net,
                                 m_ctx.currency, r, label);
      Note(-1, text);
      m_ctx.notify.Send(text);
      m_ctx.RemoveTrade(index);
      return(true);
     }

   //--- only while the terminal is connected: before that its list of positions is not to be trusted
   void              Reconcile(const datetime now)
     {
      //--- positions with our magic numbers that the book does not hold: adopt (principle 5: only our own)
      for(int i = PositionsTotal() - 1; i >= 0; i--)
        {
         ulong ticket = PositionGetTicket(i);
         if(ticket == 0)
            continue;
         if(!m_ctx.IsOurMagic(PositionGetInteger(POSITION_MAGIC)))
            continue;
         if(m_ctx.FindTrade(ticket, false) >= 0)
            continue;
         Adopt(ticket);
        }
      //--- trades of ours whose position is gone: closed by the broker, by hand, or by the EA
      for(int i = m_ctx.trade_count - 1; i >= 0; i--)
        {
         if(m_ctx.trades[i].paper)
            continue;
         if(PositionSelectByTicket(m_ctx.trades[i].ticket))
           {
            m_ctx.trades[i].gone_since = 0;
            m_ctx.trades[i].gone_alerted = false;
            continue;
           }
         CloseOut(i, now);
        }
      //--- forget unknown sends after ten minutes
      for(int i = m_unknown_count - 1; i >= 0; i--)
        {
         if(now - m_unknown_at[i] < 600)
            continue;
         for(int k = i; k < m_unknown_count - 1; k++)
           {
            m_unknown[k] = m_unknown[k + 1];
            m_unknown_equity[k] = m_unknown_equity[k + 1];
            m_unknown_at[k] = m_unknown_at[k + 1];
           }
         m_unknown_count--;
        }
     }

   //+---------------------------------------------------------------+
   //| Managing open positions (PRD 7.6)                             |
   //+---------------------------------------------------------------+
   bool              TryClose(const int index, const string reason, const datetime now)
     {
      if(!Due(m_ctx.trades[index].close_at, now))
         return(false);
      NkSpec spec;
      if(!m_ctx.SpecFor(m_ctx.trades[index], spec))
        {
         Backoff(m_ctx.trades[index].close_at, m_ctx.trades[index].close_n, now);
         m_ctx.notify.Send(StringFormat("close (%s) of position %I64u: symbol %s cannot be read; close it by hand",
                                        reason, m_ctx.trades[index].ticket, m_ctx.trades[index].symbol));
         return(false);
        }
      m_ctx.trades[index].pending_close = reason;
      m_ctx.dirty = true;
      NkOrderOutcome out;
      m_orders.Close(m_ctx.trades[index].ticket, spec, 0.0, m_ctx.trades[index].signal_id, out);
      if(out.ok)
        {
         m_ctx.trades[index].close_at = 0;
         m_ctx.trades[index].close_n = 0;
         return(true);
        }
      Backoff(m_ctx.trades[index].close_at, m_ctx.trades[index].close_n, now);
      m_ctx.notify.Log(StringFormat("close (%s) of position %I64u failed: %s; trying again", reason,
                                    m_ctx.trades[index].ticket, out.message));
      return(false);
     }

   void              ManageLive(const datetime now)
     {
      for(int i = m_ctx.trade_count - 1; i >= 0; i--)
        {
         if(m_ctx.trades[i].paper)
            continue;
         ulong ticket = m_ctx.trades[i].ticket;
         if(!PositionSelectByTicket(ticket))
            continue;                              // Reconcile journals it
         double held_sl = PositionGetDouble(POSITION_SL);
         double held_tp = PositionGetDouble(POSITION_TP);
         double held_volume = PositionGetDouble(POSITION_VOLUME);
         double open_price = PositionGetDouble(POSITION_PRICE_OPEN);
         int side = m_ctx.trades[i].side;
         //--- time exit first, every second (EA-FR-34): nothing below may hold it back
         if(m_ctx.trades[i].expires > 0 && now >= m_ctx.trades[i].expires)
           {
            TryClose(i, "time", now);
            continue;
           }
         //--- B55: a rule exit that was decided is asked again until the position is gone
         if(m_ctx.trades[i].pending_close == "rule")
           {
            TryClose(i, "rule", now);
            continue;
           }
         //--- then the broker-side stop and target (principle 1)
         if(!(held_sl > 0) || !(held_tp > 0))
           {
            Protect(i, now);
            if(i >= m_ctx.trade_count || m_ctx.trades[i].ticket != ticket || !PositionSelectByTicket(ticket))
               continue;
           }
         NkSpec spec;
         if(!m_ctx.SpecFor(m_ctx.trades[i], spec))
            continue;
         NkTick tick;
         if(!NkGetTick(spec.name, m_ctx.clock, tick))
            continue;
         double price = (side == NK_BUY) ? tick.bid : tick.ask;      // the closing side
         //--- how far it has gone, for the journal
         double r_now = NkProfitR(side, open_price, m_ctx.trades[i].initial_sl, price);
         if(r_now > m_ctx.trades[i].mfe_r)
            m_ctx.trades[i].mfe_r = r_now;
         if(-r_now > m_ctx.trades[i].mae_r)
            m_ctx.trades[i].mae_r = -r_now;
         int engine = m_ctx.trades[i].engine;
         if(engine < 0 || engine >= m_ctx.engine_count)
            continue;                              // its engine is switched off: SL, TP and the time exit remain
         CNkEngine *impl = m_ctx.ImplFor(engine, m_ctx.trades[i].base);
         NkManagement mgmt = impl.mgmt;
         if(!NkManagementEnabled(mgmt))
            continue;
         //--- partial take-profit, every second (EA-FR-32): once, while the position still has its full size
         //    and at least two minimum lots; the rest keeps its SL and TP
         if(mgmt.partial_tp_r > 0 && !m_ctx.trades[i].partial_done && held_volume >= m_ctx.trades[i].volume - 1e-9
            && held_volume >= 2.0 * spec.vol_min - 1e-9 && r_now >= mgmt.partial_tp_r)
           {
            double lots = NkFloorToStep(held_volume * mgmt.partial_fraction, spec.vol_step);
            if(lots >= spec.vol_min - 1e-9 && lots < held_volume)
              {
               if(!Due(m_ctx.trades[i].close_at, now))
                  continue;
               NkOrderOutcome out;
               m_orders.Close(ticket, spec, lots, m_ctx.trades[i].signal_id, out);
               if(out.ok)
                 {
                  m_ctx.trades[i].close_at = 0;
                  m_ctx.trades[i].close_n = 0;
                  m_ctx.trades[i].partial_done = true;
                  m_ctx.trades[i].partial_price = out.price;
                  m_ctx.dirty = true;
                  m_ctx.notify.Log(StringFormat("partial take-profit: %s of %s lots of position %I64u at %s",
                                                NkNum(lots, 8), NkNum(held_volume, 8), ticket,
                                                DoubleToString(out.price, spec.digits)));
                 }
               else
                 {
                  Backoff(m_ctx.trades[i].close_at, m_ctx.trades[i].close_n, now);
                  m_ctx.notify.Log(StringFormat("partial close of position %I64u failed: %s", ticket, out.message));
                 }
               continue;
              }
           }
         if(mgmt.stale_after_bars <= 0 && !(mgmt.breakeven_at_r > 0) && !(mgmt.trail_atr_mult > 0))
            continue;
         //--- the stale exit, break-even and trailing run once per CLOSED M1 bar (EA-FR-27): this is what was
         //    tested, and it is what the paper tracker does
         if(m_ctx.trades[i].last_m1 == 0)
            m_ctx.trades[i].last_m1 = now - (now % 60);              // first sight: from this minute on
         if(held_sl > 0 && (held_sl - m_ctx.trades[i].sl) * side > 0)
           {
            m_ctx.trades[i].sl = held_sl;                            // tightened by hand: continue from there (EA-FR-35)
            m_ctx.dirty = true;
           }
         if(now - m_ctx.trades[i].last_m1 >= 60)
           {
            CBarCtx m1;
            if(NkLoadBarsRange(spec.name, PERIOD_M1, m_ctx.clock.UtcToServer(m_ctx.trades[i].last_m1),
                               m_ctx.clock.UtcToServer(now), m_ctx.clock, m1) && m1.n > 0)
              {
               CBarCtx tfx;
               double atr[];
               bool have_atr = (mgmt.trail_atr_mult > 0) && EngineAtr(impl, spec.name, tfx, atr);
               bool stale = false;
               //--- the manager works on the fill price and the position's own open time
               NkTrade view = m_ctx.trades[i];
               view.entry = open_price;
               for(int k = 0; k < m1.n; k++)
                 {
                  datetime bar_end = m1.t[k] + 60;
                  double close_px = m1.c[k] + (side == NK_SELL ? m1.spread[k] * spec.point : 0.0);
                  double atr_now = have_atr ? NkAtrAsOf(tfx, atr, bar_end) : NK_NA;
                  if(NkManagerAfterBar(view, mgmt, bar_end, close_px, atr_now, spec.digits) == "stale")
                    {
                     stale = true;
                     break;
                    }
                 }
               m_ctx.trades[i].sl = view.sl;
               m_ctx.trades[i].stale_checked = view.stale_checked;
               m_ctx.trades[i].last_m1 = m1.t[m1.n - 1] + 60;
               m_ctx.dirty = true;
               if(stale)
                 {
                  TryClose(i, "stale", now);
                  continue;
                 }
              }
           }
         //--- one modify, and only when the stop the broker holds really differs after rounding and would improve
         double want = NkRound(m_ctx.trades[i].sl, spec.digits);
         double held = (held_sl > 0) ? NkRound(held_sl, spec.digits) : 0.0;
         if(want > 0 && held > 0 && (want - held) * side > NK_PRICE_EPS && Due(m_ctx.trades[i].modify_at, now))
           {
            NkOrderOutcome out;
            m_orders.Modify(ticket, spec, want, (held_tp > 0 ? held_tp : m_ctx.trades[i].tp), m_ctx.trades[i].signal_id, out);
            if(out.ok)
              {
               m_ctx.trades[i].modify_at = 0;
               m_ctx.trades[i].modify_n = 0;
              }
            else
              {
               //--- a stop too close to the price is ordinary: wait. Only the stop move waits; exits do not.
               Backoff(m_ctx.trades[i].modify_at, m_ctx.trades[i].modify_n, now);
               if(out.retcode != NK_RC_LOCAL_REFUSED)
                  m_ctx.notify.Log(StringFormat("stop move of position %I64u failed: %s", ticket, out.message));
              }
           }
        }
     }

   //+---------------------------------------------------------------+
   //| Group exits (EA-FR-56, PRD 16 B39)                            |
   //+---------------------------------------------------------------+
   //--- The EA's open positions on one symbol and one side, when there are at least two, looked at together:
   //    a total take-profit and a total stop-loss (every second) and a lock that moves the stops up (once a
   //    minute). Live and paper trades each form their own groups. A position whose engine is not enabled any
   //    more is left out (B24). Every position keeps its own SL and TP; a stop is only ever improved (EA-FR-27)
   void              ManageGroups(const datetime now)
     {
      m_ctx.group_note = "";
      if(!m_ctx.risk.group_exits)
         return;
      //--- a group exit that was decided is finished first: a close that failed is asked again, also when the
      //    others are gone and the group is no group any more
      for(int i = m_ctx.trade_count - 1; i >= 0; i--)
        {
         if(m_ctx.trades[i].paper)
            continue;
         string why = m_ctx.trades[i].pending_close;
         if((why == "group_tp" || why == "group_sl") && PositionSelectByTicket(m_ctx.trades[i].ticket))
            TryClose(i, why, now);
        }
      datetime minute = now - (now % 60);
      bool lock_due = (minute != m_lock_minute);
      m_lock_minute = minute;
      bool seen[];
      ArrayResize(seen, m_ctx.trade_count);
      ArrayInitialize(seen, false);
      for(int i = 0; i < m_ctx.trade_count; i++)
        {
         if(seen[i])
            continue;
         bool paper = m_ctx.trades[i].paper;
         string base = m_ctx.trades[i].base;
         int side = m_ctx.trades[i].side;
         int members[];
         NkGroupLeg legs[];
         int n = 0;
         bool readable = true, closing = false;
         for(int k = i; k < m_ctx.trade_count; k++)
           {
            if(seen[k] || m_ctx.trades[k].paper != paper || m_ctx.trades[k].base != base || m_ctx.trades[k].side != side)
               continue;
            seen[k] = true;
            if(m_ctx.trades[k].engine < 0 || m_ctx.trades[k].engine >= m_ctx.engine_count)
               continue;
            if(m_ctx.engines[m_ctx.trades[k].engine].HasRuleExits())
               continue;                           // B55: E7 and E8 trades are no group's: their rules exit them
            if(StringLen(m_ctx.trades[k].pending_close) > 0)
               closing = true;                     // on its way out (a time exit, a group exit): not counted again
            NkGroupLeg leg;
            if(!m_ctx.GroupLeg(m_ctx.trades[k], leg))
              {
               readable = false;
               continue;
              }
            ArrayResize(members, n + 1);
            ArrayResize(legs, n + 1);
            members[n] = k;
            legs[n] = leg;
            n++;
           }
         if(n < 2 || !readable || closing)
            continue;
         NkSpec spec;
         if(!m_ctx.SpecFor(m_ctx.trades[members[0]], spec))
            continue;
         double group_r = NkGroupR(legs, n);
         string who = StringFormat("%d %s%s %s trades", n, (paper ? "paper " : ""), NkSideName(side), base);
         //--- the total take-profit and the total stop-loss
         string exit = NkGroupExit(group_r, m_ctx.risk.group_take_profit_r, m_ctx.risk.group_stop_loss_r);
         if(StringLen(exit) > 0)
           {
            string text = StringFormat("group %s: closing the %s at %+.2fR together", (exit == "group_tp" ? "take-profit"
                                       : "stop-loss"), who, group_r);
            Note(-1, text);
            m_ctx.notify.Send(text);
            if(paper)
              {
               NkTick tick;
               if(NkGetTick(spec.name, m_ctx.clock, tick))
                  for(int m = n - 1; m >= 0; m--)        // from the last: closing a paper trade removes it
                     ClosePaper(members[m], exit, (side == NK_BUY ? tick.bid : tick.ask), now);
              }
            else
               for(int m = n - 1; m >= 0; m--)
                 {
                  m_ctx.trades[members[m]].close_at = 0;
                  TryClose(members[m], exit, now);
                 }
            return;                                // the book changed: the other groups are looked at next second
           }
         //--- the lock: one stop price at which the group, stopped out together, still makes the locked gain
         double lock_r = NkGroupLockR(group_r, m_ctx.risk.group_lock_at_r, m_ctx.risk.group_lock_r);
         m_ctx.group_note += (StringLen(m_ctx.group_note) > 0 ? " | " : "") + StringFormat("%s: %+.2fR together", who, group_r)
                             + (NkIsNA(lock_r) ? "" : StringFormat(", lock %+.2fR", lock_r));
         if(NkIsNA(lock_r) || !lock_due)
            continue;
         double price = NkGroupLockPrice(side, legs, n, lock_r, spec.tick_size, spec.tick_value);
         if(NkIsNA(price) || !(price > 0))
            continue;
         price = NkRound(price, spec.digits);
         //--- a step smaller than 0.05R of the group is not worth a request at the broker
         double risk = 0.0, volume = 0.0;
         for(int m = 0; m < n; m++)
           {
            risk += legs[m].risk_money;
            volume += legs[m].volume;
           }
         double step = 0.05 * risk / (spec.tick_value / spec.tick_size * volume);
         int moved = 0;
         for(int m = 0; m < n; m++)
           {
            int k = members[m];
            if(paper)
              {
               if(NkStopImproves(side, m_ctx.trades[k].sl, price) && (price - m_ctx.trades[k].sl) * side >= step)
                 {
                  m_ctx.trades[k].sl = price;
                  m_ctx.dirty = true;
                  moved++;
                 }
               continue;
              }
            if(!PositionSelectByTicket(m_ctx.trades[k].ticket))
               continue;
            double held_sl = PositionGetDouble(POSITION_SL);
            double held_tp = PositionGetDouble(POSITION_TP);
            if(!(held_sl > 0) || !(held_tp > 0))
               continue;                           // Protect puts them back first (principle 1)
            if(!NkStopImproves(side, held_sl, price) || (price - held_sl) * side < step)
               continue;
            if(!Due(m_ctx.trades[k].modify_at, now))
               continue;
            NkOrderOutcome out;
            m_orders.Modify(m_ctx.trades[k].ticket, spec, price, held_tp, m_ctx.trades[k].signal_id, out);
            if(out.ok)
              {
               m_ctx.trades[k].sl = price;
               m_ctx.trades[k].modify_at = 0;
               m_ctx.trades[k].modify_n = 0;
               m_ctx.dirty = true;
               moved++;
              }
            else
              {
               Backoff(m_ctx.trades[k].modify_at, m_ctx.trades[k].modify_n, now);
               if(out.retcode != NK_RC_LOCAL_REFUSED)
                  m_ctx.notify.Log(StringFormat("group lock: stop move of position %I64u failed: %s",
                                                m_ctx.trades[k].ticket, out.message));
              }
           }
         if(moved > 0)
            m_ctx.notify.Log(StringFormat("group lock: %d stop(s) of the %s moved to %s; together they now hold %+.2fR "
                                          "(the group is at %+.2fR)", moved, who, DoubleToString(price, spec.digits),
                                          lock_r, group_r));
        }
     }

   //--- close every position the EA opened (the panel's Close all, after its second click)
   void              CloseAll(const string reason)
     {
      datetime now = m_ctx.clock.NowUtc();
      int asked = 0, failed = 0;
      for(int i = m_ctx.trade_count - 1; i >= 0; i--)
        {
         if(m_ctx.trades[i].paper)
           {
            NkSpec spec;
            NkTick tick;
            if(m_ctx.SpecFor(m_ctx.trades[i], spec) && NkGetTick(spec.name, m_ctx.clock, tick))
               ClosePaper(i, "manual", (m_ctx.trades[i].side == NK_BUY ? tick.bid : tick.ask), now);
            continue;
           }
         asked++;
         m_ctx.trades[i].close_at = 0;
         if(!TryClose(i, "manual", now))
            failed++;
        }
      string text = StringFormat("close all (%s): %d position(s) asked to close, %d failed", reason, asked, failed);
      Note(-1, text);
      m_ctx.notify.Send(text);
     }
  };

#endif // NEKE_TRADER_MQH
