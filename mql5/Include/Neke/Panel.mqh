//+------------------------------------------------------------------+
//| Panel.mqh: the on-chart panel (EA-FR-44, EA-FR-9, EA-FR-10).     |
//| Mode buttons; why it is Off; equity, today's result and drawdown |
//| against the limits; one row per engine-symbol pair with its      |
//| switch, last decision and today's count; open EA trades with R   |
//| so far; pending approvals with Yes / No and a countdown;         |
//| warnings; Close all and Report.                                  |
//| Switching to Auto and closing all positions ask for a second     |
//| click. Switching to Off or Watch never asks.                     |
//| Not created in non-visual Strategy Tester runs (EA-NFR-4).       |
//+------------------------------------------------------------------+
#ifndef NEKE_PANEL_MQH
#define NEKE_PANEL_MQH

#include <Controls\Dialog.mqh>
#include <Controls\Button.mqh>
#include <Controls\Label.mqh>
#include "Context.mqh"
#include "Trader.mqh"

#define NK_PANEL_PAIRS      NK_MAX_PAIRS   // every pair has its row and its switch (EA-FR-10)
#define NK_PANEL_TRADES     3
#define NK_PANEL_APPROVALS  2
#define NK_PANEL_WIDTH      600
#define NK_PANEL_WIDTH_WIDE 720            // with two columns of engine-symbol lines
#define NK_PANEL_ROW        18
#define NK_PANEL_MARGIN     8
//--- MetaTrader draws at most 63 characters of a chart label and drops the rest without a sign (seen on the
//    owner's terminal, 2026-11-19), so every line is cut here, with "...", or made to fit
#define NK_PANEL_CHARS      63
#define NK_PANEL_CHARS_HALF 50             // a line in one of two columns (its pixel width, 8-point text)
#define NK_CONFIRM_MS       6000

class CNkPanel : public CAppDialog
  {
private:
   CNkContext       *m_ctx;
   CNkTrader        *m_trader;
   bool              m_created;
   CButton           m_mode[4];
   CLabel            m_status;
   CLabel            m_account;          // equity and today's result
   CLabel            m_account2;         // drawdown (and the week): one label holds only 63 characters
   CButton           m_pair_btn[NK_PANEL_PAIRS];
   CLabel            m_pair_lbl[NK_PANEL_PAIRS];
   CLabel            m_trade_lbl[NK_PANEL_TRADES];
   CLabel            m_appr_lbl[NK_PANEL_APPROVALS];
   CButton           m_yes[NK_PANEL_APPROVALS];
   CButton           m_no[NK_PANEL_APPROVALS];
   CLabel            m_warn[2];
   CButton           m_close_all;
   CButton           m_report;
   CLabel            m_version;
   uint              m_confirm_auto;     // GetTickCount of the first click on Auto; 0 = none
   uint              m_confirm_close;
   string            m_message;          // the answer to the last click
   uint              m_message_at;
   int               m_pairs_shown;
   //--- sizes in pixels of THIS screen: the layout is written for 96 DPI and scaled (a Retina or 4K screen
   //    draws the same 8-point text twice as large, and an unscaled panel would be cramped and clipped)
   double            m_scale;
   int               m_width;
   int               m_row;
   int               m_margin;

   int               S(const int v) const { return((int)MathRound(v * m_scale)); }

   bool              MakeLabel(CLabel &label, const string id, const int x, const int y, const int w)
     {
      if(!label.Create(m_chart_id, m_name + id, m_subwin, x, y, x + w, y + m_row))
         return(false);
      label.FontSize(8);
      label.Text(" ");
      return(Add(label));
     }

   bool              MakeButton(CButton &button, const string id, const string text, const int x, const int y,
                                const int w)
     {
      if(!button.Create(m_chart_id, m_name + id, m_subwin, x, y, x + w, y + m_row - S(2)))
         return(false);
      button.FontSize(8);
      button.Text(text);
      return(Add(button));
     }

   static string     Cut(const string text, const int chars = NK_PANEL_CHARS)
     {
      if(StringLen(text) <= chars)
         return(StringLen(text) > 0 ? text : " ");
      return(StringSubstr(text, 0, chars - 3) + "...");
     }

   void              Say(const string text)
     {
      m_message = text;
      m_message_at = GetTickCount();
     }

   //--- clicks ---------------------------------------------------------------
   void              ClickMode(const int which)
     {
      ENUM_NK_MODE mode = (ENUM_NK_MODE)which;
      uint now = GetTickCount();
      if(mode == m_ctx.mode)
        {
         m_confirm_auto = 0;
         //--- B38: a click on Watch while the licence holds the EA there makes Watch the customer's choice
         //    (no return to Auto by itself). Any other click on the current mode changes nothing
         m_trader.SetMode(mode, "", true);
         return;
        }
      string refused = m_trader.ModeRefused(mode);
      if(StringLen(refused) > 0)
        {
         Say("Cannot switch to " + NkModeName(mode) + ": " + refused);
         m_confirm_auto = 0;
         return;
        }
      if(mode == NK_MODE_AUTO)
        {
         //--- EA-FR-9: Auto asks for a second click
         //    ... and a double-click is one click: the second must come at least a second after the first
         if(m_confirm_auto == 0 || now - m_confirm_auto > NK_CONFIRM_MS || now - m_confirm_auto < 1000)
           {
            if(m_confirm_auto == 0 || now - m_confirm_auto > NK_CONFIRM_MS)
               m_confirm_auto = now;
            Say("Auto trades by itself: click Auto again within 6 s to confirm.");
            return;
           }
        }
      m_confirm_auto = 0;
      m_trader.SetMode(mode, "", true);
      Say("Mode is now " + NkModeName(mode) + ".");
     }

   void              ClickPair(const int row)
     {
      if(row < 0 || row >= m_ctx.pair_count)
         return;
      m_ctx.pairs[row].switch_on = !m_ctx.pairs[row].switch_on;
      m_ctx.dirty = true;
      Say(m_ctx.EngineLabel(m_ctx.pairs[row].engine) + " " + m_ctx.pairs[row].base + " switched "
          + (m_ctx.pairs[row].switch_on ? "on" : "off") + ".");
     }

   void              ClickCloseAll(void)
     {
      uint now = GetTickCount();
      if(m_ctx.CountTrades(false) + m_ctx.CountTrades(true) == 0)
        {
         Say("There are no open EA trades.");
         return;
        }
      if(m_confirm_close == 0 || now - m_confirm_close > NK_CONFIRM_MS || now - m_confirm_close < 1000)
        {
         if(m_confirm_close == 0 || now - m_confirm_close > NK_CONFIRM_MS)
            m_confirm_close = now;
         Say("Close ALL EA positions? Click Close all again within 6 s.");
         return;
        }
      m_confirm_close = 0;
      m_trader.CloseAll("panel");
      Say("Close all sent.");
     }

   void              ClickReport(void)
     {
      string file = NkWriteReport(m_ctx.ledger, m_ctx.ledger_count, m_ctx.clock.NowUtc(), m_ctx.report_days,
                                  m_ctx.journal.Dir(), m_ctx.journal.Flags(), m_ctx.login, m_ctx.currency,
                                  m_trader.DiagnosticsHtml());
      if(StringLen(file) > 0)
         Say("Report written: MQL5\\Files\\" + file);
      else
         Say("The report could not be written (see the Experts log).");
     }

public:
                     CNkPanel(void)
     {
      m_ctx = NULL;
      m_trader = NULL;
      m_created = false;
      m_confirm_auto = 0;
      m_confirm_close = 0;
      m_message = "";
      m_message_at = 0;
      m_pairs_shown = 0;
      m_scale = 1.0;
      m_width = NK_PANEL_WIDTH;
      m_row = NK_PANEL_ROW;
      m_margin = NK_PANEL_MARGIN;
     }

   bool              IsCreated(void) const { return(m_created); }

   //--- the dialog's X: the standard dialog would remove the whole EA without asking, while Close all and Auto
   //    ask twice. Here the X does nothing but say how the panel is folded and how the EA is removed.
   virtual void      OnClickButtonClose(void)
     {
      Say("The EA keeps running. Remove it: chart > Expert List > Remove.");
      Refresh();
     }

   //--- chart events for the dialog. A change of the chart's size is not passed on while the chart is shorter
   //    than the panel: the standard dialog would fold the panel away on every such change, and the mode
   //    buttons with it.
   void              OnChart(const int id, const long &lparam, const double &dparam, const string &sparam)
     {
      if(!m_created)
         return;
      if(id == CHARTEVENT_CHART_CHANGE && !m_minimized
         && (int)ChartGetInteger(m_chart_id, CHART_HEIGHT_IN_PIXELS, m_subwin) < Height() + CONTROLS_BORDER_WIDTH)
         return;
      ChartEvent(id, lparam, dparam, sparam);
     }

   //--- more than 6 engine-symbol pairs are shown in two columns
   int               PairColumns(void) const { return(m_pairs_shown > 6 ? 2 : 1); }
   int               PairRows(void) const { return((m_pairs_shown + PairColumns() - 1) / PairColumns()); }

   int               PanelHeight(void) const
     {
      int rows = 3 + PairRows() + NK_PANEL_TRADES + NK_PANEL_APPROVALS + 2 + 1;
      return(rows * m_row + 2 * m_margin + S(12) + 34);
     }

   //--- remove the dialog (OnDeinit). The object can be built again by the next OnInit.
   void              Teardown(const int reason)
     {
      if(!m_created)
         return;
      m_created = false;
      Destroy(reason);
     }

   //--- `scale_pct`: 100 = the layout as written for a 96 DPI screen; 0 = from this screen's DPI.
   //    A build that stops half-way removes what it made, so the EA can try again (it does, from its timer)
   bool              Build(CNkContext *context, CNkTrader *trader_ptr, const int x, const int y, const int scale_pct)
     {
      if(BuildControls(context, trader_ptr, x, y, scale_pct))
         return(true);
      m_created = false;
      Destroy(REASON_INITFAILED);       // not REASON_PROGRAM: that one would remove the EA
      return(false);
     }

   bool              BuildControls(CNkContext *context, CNkTrader *trader_ptr, const int x, const int y,
                                   const int scale_pct)
     {
      m_ctx = context;
      m_trader = trader_ptr;
      m_pairs_shown = MathMin(m_ctx.pair_count, NK_PANEL_PAIRS);
      m_scale = (scale_pct > 0) ? scale_pct / 100.0 : TerminalInfoInteger(TERMINAL_SCREEN_DPI) / 96.0;
      m_scale = MathMax(0.75, MathMin(4.0, m_scale));
      m_width = S(PairColumns() == 2 ? NK_PANEL_WIDTH_WIDE : NK_PANEL_WIDTH);
      m_row = S(NK_PANEL_ROW);
      m_margin = S(NK_PANEL_MARGIN);
      int height = PanelHeight();
      if(!Create(0, "NekePanel", 0, x, y, x + m_width, y + height))
         return(false);
      Caption(NK_PRODUCT + " " + NK_VERSION);
      int inner = m_width - 2 * m_margin - 10;
      int left = m_margin;
      int top = m_margin;
      //--- mode buttons
      string names[4] = {"Off", "Watch", "Approve", "Auto"};
      int bw = S(90);
      for(int i = 0; i < 4; i++)
         if(!MakeButton(m_mode[i], "Mode" + IntegerToString(i), names[i], left + i * (bw + S(6)), top, bw))
            return(false);
      top += m_row + S(4);
      if(!MakeLabel(m_status, "Status", left, top, inner))
         return(false);
      top += m_row;
      if(!MakeLabel(m_account, "Account", left, top, inner / 2))
         return(false);
      if(!MakeLabel(m_account2, "Account2", left + inner / 2, top, inner - inner / 2))
         return(false);
      top += m_row + S(2);
      //--- one line per engine-symbol pair (two columns when there are many)
      int col_w = inner / PairColumns();
      for(int i = 0; i < m_pairs_shown; i++)
        {
         int col = i / PairRows();
         int row = i % PairRows();
         int x0 = left + col * col_w;
         int y0 = top + row * m_row;
         if(!MakeButton(m_pair_btn[i], "PairBtn" + IntegerToString(i), "ON", x0, y0, S(40)))
            return(false);
         if(!MakeLabel(m_pair_lbl[i], "PairLbl" + IntegerToString(i), x0 + S(46), y0, col_w - S(52)))
            return(false);
        }
      top += PairRows() * m_row;
      top += S(2);
      for(int i = 0; i < NK_PANEL_TRADES; i++)
        {
         if(!MakeLabel(m_trade_lbl[i], "Trade" + IntegerToString(i), left, top, inner))
            return(false);
         top += m_row;
        }
      for(int i = 0; i < NK_PANEL_APPROVALS; i++)
        {
         if(!MakeButton(m_yes[i], "Yes" + IntegerToString(i), "Yes", left, top, S(40)))
            return(false);
         if(!MakeButton(m_no[i], "No" + IntegerToString(i), "No", left + S(44), top, S(40)))
            return(false);
         if(!MakeLabel(m_appr_lbl[i], "Appr" + IntegerToString(i), left + S(90), top, inner - S(90)))
            return(false);
         top += m_row;
        }
      for(int i = 0; i < 2; i++)
        {
         if(!MakeLabel(m_warn[i], "Warn" + IntegerToString(i), left, top, inner))
            return(false);
         m_warn[i].Color(clrFireBrick);
         top += m_row;
        }
      if(!MakeButton(m_close_all, "CloseAll", "Close all", left, top, S(90)))
         return(false);
      if(!MakeButton(m_report, "Report", "Report", left + S(96), top, S(90)))
         return(false);
      if(!MakeLabel(m_version, "Version", left + S(200), top, inner - S(200)))
         return(false);
      m_created = true;
      Refresh();
      return(true);
     }

   virtual bool      OnEvent(const int id, const long &lparam, const double &dparam, const string &sparam)
     {
      if(m_created && id == ON_CLICK + CHARTEVENT_CUSTOM)
        {
         for(int i = 0; i < 4; i++)
            if(lparam == m_mode[i].Id())
              {
               ClickMode(i);
               Refresh();
               return(true);
              }
         for(int i = 0; i < m_pairs_shown; i++)
            if(lparam == m_pair_btn[i].Id())
              {
               ClickPair(i);
               Refresh();
               return(true);
              }
         for(int i = 0; i < NK_PANEL_APPROVALS; i++)
           {
            if(lparam == m_yes[i].Id())
              {
               if(i < m_ctx.approval_count)
                 {
                  m_trader.Approve(i);
                  Say("Approval sent.");
                 }
               Refresh();
               return(true);
              }
            if(lparam == m_no[i].Id())
              {
               if(i < m_ctx.approval_count)
                 {
                  m_trader.Reject(i);
                  Say("Signal rejected.");
                 }
               Refresh();
               return(true);
              }
           }
         if(lparam == m_close_all.Id())
           {
            ClickCloseAll();
            Refresh();
            return(true);
           }
         if(lparam == m_report.Id())
           {
            ClickReport();
            Refresh();
            return(true);
           }
        }
      return(CAppDialog::OnEvent(id, lparam, dparam, sparam));
     }

   //--- once a second
   void              Refresh(void)
     {
      if(!m_created || m_ctx == NULL || m_minimized)
         return;
      datetime now = m_ctx.clock.NowUtc();
      uint ticks = GetTickCount();
      //--- modes
      for(int i = 0; i < 4; i++)
        {
         bool active = ((int)m_ctx.mode == i);
         color back = clrGainsboro;
         if(active)
            back = (i == 0) ? clrSilver : (i == 1 ? clrLightSkyBlue : (i == 2 ? clrKhaki : clrLightGreen));
         m_mode[i].ColorBackground(back);
        }
      bool confirming = (m_confirm_auto != 0 && ticks - m_confirm_auto <= NK_CONFIRM_MS);
      m_mode[3].Text(confirming ? "Confirm?" : "Auto");
      if(!confirming)
         m_confirm_auto = 0;
      bool confirming_close = (m_confirm_close != 0 && ticks - m_confirm_close <= NK_CONFIRM_MS);
      m_close_all.Text(confirming_close ? "Confirm?" : "Close all");
      if(!confirming_close)
         m_confirm_close = 0;
      bool switched_off = (m_ctx.mode == NK_MODE_OFF && StringLen(m_ctx.off_reason) > 0);
      string status = "Mode: " + NkModeName(m_ctx.mode);
      if(switched_off)
         status += ". The EA switched itself off; why is in red below.";
      else
         if(m_ctx.mode == NK_MODE_OFF)
            status += ". No new trades. Click Auto twice to trade.";
         else
            if(m_ctx.mode == NK_MODE_WATCH)
              {
               //--- B38: Watch for the licence only; the chosen mode comes back by itself
               if(!m_ctx.licensed && m_ctx.chosen_mode != NK_MODE_WATCH && m_ctx.chosen_mode != NK_MODE_OFF)
                  status += ". Paper only; " + NkModeName(m_ctx.chosen_mode) + " returns with the licence.";
               else
                  status += ". Paper trades only; no orders.";
              }
            else
              {
               string todo;
               string why = m_trader.WhyNoTrades(todo);
               if(StringLen(why) > 0)
                  status += ". Not trading: " + why + ".";
              }
      m_status.Text(Cut(status));
      m_account.Text(Cut(StringFormat("Equity %.2f %s | Today %+.2f%% (limit -%s%%)", m_ctx.equity, m_ctx.currency,
                                      m_ctx.result.day_pct, NkNum(m_ctx.risk.max_daily_loss_pct)), NK_PANEL_CHARS_HALF));
      string limits = StringFormat("Drawdown %.2f%% (limit %s%%)", m_ctx.result.drawdown_pct,
                                   NkNum(m_ctx.risk.max_drawdown_pct));
      if(m_ctx.risk.max_weekly_loss_pct > 0)
         limits += StringFormat(" | Week %+.2f%% (limit -%s%%)", m_ctx.week_pct, NkNum(m_ctx.risk.max_weekly_loss_pct));
      m_account2.Text(Cut(limits, NK_PANEL_CHARS_HALF));
      //--- pairs
      for(int i = 0; i < m_pairs_shown; i++)
        {
         bool on = m_ctx.pairs[i].switch_on;
         m_pair_btn[i].Text(on ? "ON" : "OFF");
         m_pair_btn[i].ColorBackground(on ? clrLightGreen : clrGainsboro);
         //--- the engine's code as the Inputs tab names it (E1L, E1U, E2, E3, E5, E6): the reason gets the room
         int engine = m_ctx.pairs[i].engine;
         string code = (engine >= 0 && engine < m_ctx.engine_count) ? m_ctx.engines[engine].code : "adopted";
         string line = code + " " + m_ctx.pairs[i].base + ": ";
         bool two = (PairColumns() == 2);
         if(StringLen(m_ctx.pairs[i].last_reason) > 0)
           {
            line += m_ctx.pairs[i].last_reason;
            if(!two)
               line += " (" + TimeToString(m_ctx.pairs[i].last_reason_bar, TIME_MINUTES) + " UTC)";
           }
         else
            line += "waiting for its next closed bar";
         int chars = two ? NK_PANEL_CHARS_HALF : NK_PANEL_CHARS;
         string tail = StringFormat(" | %d today", m_ctx.PairTradesToday(i, now));
         if(m_ctx.pairs[i].spread_paused)
            tail += " | SPREAD";
         m_pair_lbl[i].Text(Cut(line, chars - StringLen(tail)) + tail);
        }
      //--- open EA trades
      int shown = 0;
      for(int i = 0; i < m_ctx.trade_count && shown < NK_PANEL_TRADES; i++)
        {
         NkSpec spec;
         bool have_spec = m_ctx.SpecFor(m_ctx.trades[i], spec);
         int digits = have_spec ? spec.digits : 5;
         double r = 0.0;
         NkTick tick;
         if(have_spec && NkGetTick(spec.name, m_ctx.clock, tick))
            r = NkProfitR(m_ctx.trades[i].side, m_ctx.trades[i].entry, m_ctx.trades[i].initial_sl,
                          (m_ctx.trades[i].side == NK_BUY ? tick.bid : tick.ask));
         string line = StringFormat("%s %s %s %s @ %s SL %s TP %s %+.2fR", (m_ctx.trades[i].paper ? "PAPER" : "OPEN"),
                                    NkSideName(m_ctx.trades[i].side), NkNum(m_ctx.trades[i].volume, 8), m_ctx.trades[i].base,
                                    DoubleToString(m_ctx.trades[i].entry, digits), DoubleToString(m_ctx.trades[i].sl, digits),
                                    DoubleToString(m_ctx.trades[i].tp, digits), r);
         if(m_ctx.trades[i].adopted)
            line += "  (adopted: no time exit)";
         m_trade_lbl[shown++].Text(Cut(line));
        }
      if(shown == 0)
         m_trade_lbl[shown++].Text("No open EA trades.");
      else
         if(m_ctx.trade_count > NK_PANEL_TRADES)
            m_trade_lbl[NK_PANEL_TRADES - 1].Text(StringFormat("... and %d more open EA trade(s)", m_ctx.trade_count - NK_PANEL_TRADES + 1));
      for(int i = shown; i < NK_PANEL_TRADES; i++)
         m_trade_lbl[i].Text(" ");
      //--- approvals
      for(int i = 0; i < NK_PANEL_APPROVALS; i++)
        {
         if(i < m_ctx.approval_count)
           {
            int left_s = (int)MathMax(0, (long)m_ctx.approvals[i].expires - (long)now);
            string line = StringFormat("%s %s %s lots, SL %s, TP %s  (%d s left)", NkSideName(m_ctx.approvals[i].signal.side),
                                       m_ctx.approvals[i].signal.base, NkNum(m_ctx.approvals[i].volume, 8),
                                       NkNum(m_ctx.approvals[i].signal.sl, 8), NkNum(m_ctx.approvals[i].signal.tp, 8), left_s);
            m_appr_lbl[i].Text(Cut(line));
            m_yes[i].ColorBackground(clrLightGreen);
            m_no[i].ColorBackground(clrLightSalmon);
            m_yes[i].Show();
            m_no[i].Show();
           }
         else
           {
            //--- the buttons are there only while a signal waits for an answer
            m_appr_lbl[i].Text(i == 0 ? (m_ctx.mode == NK_MODE_APPROVE ? "No signal is waiting for your Yes / No."
                                         : "Yes / No requests appear here in Approve mode.") : " ");
            m_yes[i].Hide();
            m_no[i].Hide();
           }
        }
      //--- warnings and the answer to the last click
      string w0 = m_ctx.warnings;
      string w1 = "";
      if(m_message_at != 0 && ticks - m_message_at <= 15000)
         w1 = m_message;
      else
         if(StringLen(m_ctx.group_note) > 0)
            w1 = "Group: " + m_ctx.group_note;      // EA-FR-56: the open groups, while no click is being answered
      if(!m_ctx.licensed)
         w0 = "Licence: " + m_ctx.licence_note + ". Watch mode only." + (StringLen(w0) > 0 ? " | " + w0 : "");
      if(switched_off)
         w0 = "Switched off: " + m_ctx.off_reason + (StringLen(w0) > 0 ? " | " + w0 : "");
      m_warn[0].Text(Cut(w0));
      m_warn[1].Text(Cut(w1));
      m_version.Text(Cut(StringFormat("Account %I64d %s | news: %s", m_ctx.login, (m_ctx.demo ? "(demo)" : "(real)"),
                                      m_ctx.news.Source()), 60));
      ChartRedraw(m_chart_id);            // the timer refreshes it: without this a quiet chart repaints late
     }
  };

#endif // NEKE_PANEL_MQH
