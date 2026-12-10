//+------------------------------------------------------------------+
//| Panel.mqh: the on-chart panel (EA-FR-44, EA-FR-9, EA-FR-10;      |
//| the layout of PRD 16 B43).                                       |
//| Mode buttons; equity, today's result and drawdown as tiles, the  |
//| two results with a bar of how much of their limit is used; why   |
//| it is not trading; a grid with one cell per engine-symbol pair   |
//| (symbols down, engines across) and, for the selected pair, a box |
//| with its whole last reason, today's count and its switch; open   |
//| EA trades with R so far and pending approvals with Yes / No and  |
//| a countdown; warnings; Close all and Report.                     |
//| B54: a button shows each pair's own result in the grid instead  |
//| of its state; the box also shows the pair's live result, its     |
//| tested record and verdict, and what its last size risked; a pair |
//| whose size carried more than twice the set risk is in red, and   |
//| the red line names it; a line tracks the forward test.           |
//| Switching to Auto and closing all positions ask for a second     |
//| click. Switching to Off or Watch never asks.                     |
//| Not created in non-visual Strategy Tester runs (EA-NFR-4).       |
//| What is shown is an NkPanelView (PanelView.mqh): Collect() fills |
//| it from the EA's state, Draw() only sets texts and colours.      |
//+------------------------------------------------------------------+
#ifndef NEKE_PANEL_MQH
#define NEKE_PANEL_MQH

#include <Controls\Dialog.mqh>
#include <Controls\Button.mqh>
#include <Controls\Label.mqh>
#include <Controls\Panel.mqh>
#include "PanelView.mqh"
#include "PairRecord.mqh"
#include "Context.mqh"
#include "Trader.mqh"

#define NK_PANEL_PAIRS      NK_MAX_PAIRS   // every pair has its cell and its switch (EA-FR-10)
#define NK_PANEL_WIDTH      720
#define NK_PANEL_ROW        18
#define NK_PANEL_MARGIN     8
#define NK_PANEL_BUTTON     20             // height of the mode buttons, Close all and Report
#define NK_PANEL_TILE       40             // height of the equity, today and drawdown tiles
#define NK_PANEL_SYMBOL     64             // width of the grid's symbol column
#define NK_PANEL_CELL       56             // a cell and the gap after it
#define NK_PANEL_GRID       410            // where the selected pair's box starts
#define NK_PANEL_BOX_ROWS   9              // the box's lines; the grid block is at least this tall (B54: 6 + 3)
#define NK_PANEL_CHROME_W   10             // the dialog's own borders: MetaTrader does not scale them
#define NK_PANEL_CHROME_H   34             // ... and its caption
//--- every line is cut to NK_PANEL_CHARS (PanelView.mqh), with "...", or made to fit
#define NK_PANEL_CHARS_BOX  42             // a line of the selected pair's box (its pixel width, 8-point text)
#define NK_PANEL_CHARS_TILE 38             // a tile's caption
#define NK_CONFIRM_MS       6000

//--- colours
#define NK_COL_TILE         clrWhite
#define NK_COL_TILE_BORDER  C'0xC8,0xC8,0xC8'
#define NK_COL_TRACK        C'0xE4,0xE4,0xE4'
#define NK_COL_MUTED        C'0x6E,0x6E,0x6E'
#define NK_COL_TEXT         C'0x20,0x20,0x20'
#define NK_COL_GAIN         C'0x1E,0x7D,0x34'
#define NK_COL_LOSS         C'0xB8,0x2E,0x2E'
#define NK_COL_SELECTED     C'0x20,0x20,0x20'
#define NK_COL_BUTTON       C'0xDD,0xE2,0xEB'
#define NK_COL_BUTTON_EDGE  C'0xB2,0xC3,0xCF'

//--- a script cannot create the application dialog (the preview script, PanelPreview.mq5): there the same layout
//    and drawing run on the plain dialog, which only lacks the fold button
#ifdef NK_PANEL_PREVIEW
#define NK_PANEL_BASE CDialog
#else
#define NK_PANEL_BASE CAppDialog
#endif

//--- A terminal that is killed does not let the EA remove its panel: the objects stay in the chart's file and come
//    back with it, as a dead picture under the new panel or, once the EA is removed, in its place (the owner's
//    terminal, 2026-11-30: a 0.10.0 panel "in Auto with three open trades" on a chart with no EA). So before a
//    panel is built, every dialog left on this chart whose caption is ours is deleted. The objects of a dialog
//    share the start of their names; its caption's name ends "Caption". Returns the number of objects removed.
int NkPanelSweep(const long chart)
  {
   string prefixes[];
   int found = 0;
   int total = ObjectsTotal(chart, -1, -1);
   for(int i = 0; i < total; i++)
     {
      string name = ObjectName(chart, i, -1, -1);
      int at = StringLen(name) - 7;
      if(at < 3 || StringSubstr(name, at) != "Caption")
         continue;
      if(StringFind(ObjectGetString(chart, name, OBJPROP_TEXT), NK_PRODUCT + " ") != 0)
         continue;
      ArrayResize(prefixes, found + 1);
      prefixes[found++] = StringSubstr(name, 0, at);
     }
   int removed = 0;
   for(int k = 0; k < found; k++)
      removed += ObjectsDeleteAll(chart, prefixes[k]);
   return(removed);
  }

class CNkPanel : public NK_PANEL_BASE
  {
private:
   CNkContext       *m_ctx;
   CNkTrader        *m_trader;
   bool              m_created;
   NkPanelView       m_view;             // what is on the panel now
   CButton           m_mode[4];
   CLabel            m_account;          // the account and the news source
   CPanel            m_tile[3];          // equity, today, drawdown
   CLabel            m_tile_cap[3];
   CLabel            m_tile_val[3];
   CPanel            m_track[2];         // today, drawdown: the whole limit ...
   CPanel            m_fill[2];          // ... and the part of it that is used
   CLabel            m_status;
   CLabel            m_col_lbl[NK_PANEL_PAIRS];
   CLabel            m_row_lbl[NK_PANEL_PAIRS];
   CButton           m_cell[NK_PANEL_PAIRS];
   CPanel            m_box;
   CLabel            m_box_title;
   CButton           m_switch;
   CLabel            m_box_state;
   CLabel            m_box_reason[NK_PANEL_BOX_LINES];
   CLabel            m_box_live;         // B54: its live result, its tested record, what its size risked
   CLabel            m_box_tested;
   CLabel            m_box_risk;
   CLabel            m_box_bar;
   CLabel            m_forward;          // B54 (4): only when ForwardTestSince is set
   bool              m_has_forward;
   CButton           m_results;          // B54 (1): the grid shows results / state
   bool              m_show_results;
   CLabel            m_line[NK_PANEL_ROWS];      // an open trade, or a note
   CLabel            m_appr_lbl[NK_PANEL_ROWS];  // a signal that waits for Yes / No
   CButton           m_yes[NK_PANEL_ROWS];
   CButton           m_no[NK_PANEL_ROWS];
   CLabel            m_warn[2];
   CButton           m_close_all;
   CButton           m_report;
   uint              m_confirm_auto;     // GetTickCount of the first click on Auto; 0 = none
   uint              m_confirm_close;
   string            m_message;          // the answer to the last click
   uint              m_message_at;
   //--- the grid: which engine each column is and which symbol each row
   int               m_pairs_shown;
   int               m_cols;
   int               m_rows;
   int               m_selected;         // the pair the customer clicked; -1 = none yet
   int               m_shown;            // the pair the box shows now
   int               m_track_w;
   //--- sizes in pixels of THIS screen: the layout is written for 96 DPI and scaled (a Retina or 4K screen
   //    draws the same 8-point text twice as large, and an unscaled panel would be cramped and clipped)
   double            m_scale;
   int               m_width;
   int               m_height;
   int               m_row;
   int               m_margin;

   int               S(const int v) const { return((int)MathRound(v * m_scale)); }

   bool              MakeLabel(CLabel &label, const string id, const int x, const int y, const int w,
                               const int font = 8, const color ink = NK_COL_TEXT)
     {
      if(!label.Create(m_chart_id, m_name + id, m_subwin, x, y, x + w, y + m_row))
         return(false);
      label.FontSize(font);
      label.Color(ink);
      label.Text(" ");
      return(Add(label));
     }

   bool              MakeButton(CButton &button, const string id, const string text, const int x, const int y,
                                const int w, const int h)
     {
      if(!button.Create(m_chart_id, m_name + id, m_subwin, x, y, x + w, y + h))
         return(false);
      button.FontSize(8);
      button.Text(text);
      return(Add(button));
     }

   bool              MakeRect(CPanel &rect, const string id, const int x, const int y, const int w, const int h,
                              const color back, const color edge)
     {
      if(!rect.Create(m_chart_id, m_name + id, m_subwin, x, y, x + w, y + h))
         return(false);
      rect.ColorBackground(back);
      rect.ColorBorder(edge);
      return(Add(rect));
     }

   static string     Cut(const string text, const int chars = NK_PANEL_CHARS)
     {
      return(NkPanelCut(text, chars));
     }

   void              Say(const string text)
     {
      m_message = text;
      m_message_at = GetTickCount();
     }

   //--- B46: why the terminal or the account lets no order of the EA through now (NK_TRADING_*). The tester
   //    has no such switch
   int               Blocked(void) const
     {
      return(m_ctx.tester ? NK_TRADING_OK : Entry::TradingBlock());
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
         //--- B46: when it is the terminal or the account that lets no order through, the answer is what to do
         //    about it (the cause is in the red line); any other refusal is said whole, over two lines if need be
         int block = Blocked();
         if(block != NK_TRADING_OK && refused == NkTradingCause(block))
            Say(NkBlockedAnswer(NkModeName(mode), block));
         else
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

   //--- the switch of the pair the box shows (EA-FR-10)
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

   //--- the EA's state as the panel shows it --------------------------------
   void              Collect(NkPanelView &v)
     {
      NkPanelViewClear(v);
      datetime now = m_ctx.clock.NowUtc();
      uint ticks = GetTickCount();
      v.mode = (int)m_ctx.mode;
      v.confirm_auto = (m_confirm_auto != 0 && ticks - m_confirm_auto <= NK_CONFIRM_MS);
      if(!v.confirm_auto)
         m_confirm_auto = 0;
      v.confirm_close = (m_confirm_close != 0 && ticks - m_confirm_close <= NK_CONFIRM_MS);
      if(!v.confirm_close)
         m_confirm_close = 0;
      bool switched_off = (m_ctx.mode == NK_MODE_OFF && StringLen(m_ctx.off_reason) > 0);
      v.blocked = Blocked();
      string status = "Mode: " + NkModeName(m_ctx.mode);
      if(switched_off)
         status += ". The EA switched itself off; why is in red below.";
      else
         if(m_ctx.mode == NK_MODE_OFF)
           {
            //--- B46: "click Auto" is no advice while MetaTrader would refuse it
            if(v.blocked != NK_TRADING_OK)
               status += ". Trading is not allowed yet: see the red line.";
            else
               status += ". No new trades. Click Auto twice to trade.";
           }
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
               else
                 {
                  status += ". Waiting for a signal.";
                  //--- pairs switched off on the panel take no trades: said here, where it is read first
                  int off = 0;
                  for(int i = 0; i < m_ctx.pair_count; i++)
                     if(!m_ctx.pairs[i].switch_on)
                        off++;
                  if(off > 0)
                     status += StringFormat(" %d of %d pairs off.", off, m_ctx.pair_count);
                 }
              }
      v.status = status;
      v.equity = m_ctx.equity;
      v.currency = m_ctx.currency;
      v.day_pct = m_ctx.result.day_pct;
      v.day_limit = m_ctx.risk.max_daily_loss_pct;
      v.drawdown_pct = m_ctx.result.drawdown_pct;
      v.drawdown_limit = m_ctx.risk.max_drawdown_pct;
      v.week_pct = m_ctx.week_pct;
      v.week_limit = m_ctx.risk.max_weekly_loss_pct;
      //--- pairs
      v.pair_count = MathMin(m_ctx.pair_count, NK_PANEL_PAIRS);
      for(int i = 0; i < v.pair_count; i++)
        {
         int engine = m_ctx.pairs[i].engine;
         //--- the engine's code as the Inputs tab names it (E1L, E1U, E2, E3, E5, E6)
         v.cells[i].code = (engine >= 0 && engine < m_ctx.engine_count) ? m_ctx.engines[engine].code : "adopted";
         v.cells[i].base = m_ctx.pairs[i].base;
         v.cells[i].label = m_ctx.EngineLabel(engine);
         v.cells[i].on = m_ctx.pairs[i].switch_on;
         v.cells[i].spread_paused = m_ctx.pairs[i].spread_paused;
         v.cells[i].today = m_ctx.PairTradesToday(i, now);
         int open = 0;
         for(int k = 0; k < m_ctx.trade_count; k++)
            if(m_ctx.trades[k].engine == engine && m_ctx.trades[k].base == m_ctx.pairs[i].base)
               open++;
         v.cells[i].open = open;
         v.cells[i].reason = m_ctx.pairs[i].last_reason;
         v.cells[i].bar = m_ctx.pairs[i].last_reason_bar;
         //--- B54 (2), (3)
         v.cells[i].risk_set_pct = m_ctx.pairs[i].risk_set_pct;
         v.cells[i].risk_size_pct = m_ctx.pairs[i].risk_size_pct;
         NkPairTested rec;
         v.cells[i].tested = NkPairRecordFor(m_ctx.EngineName(engine), m_ctx.pairs[i].base, rec);
         v.cells[i].tested_trades = rec.trades;
         v.cells[i].tested_pf = rec.pf;
         v.cells[i].tested_avg_r = rec.avg_r;
         v.cells[i].tested_sd_r = rec.sd_r;
         v.cells[i].tested_verdict = rec.verdict;
        }
      //--- B54 (1): each pair's closed trades in the period, totalled as the Report totals them
      v.show_results = m_show_results;
      v.forward_since = m_ctx.forward_since;
      v.now = now;
      PairResults(v);
      //--- approvals first, then the open EA trades, in the rows they share
      int row = 0;
      int approvals = MathMin(m_ctx.approval_count, m_ctx.trade_count > 0 ? NK_PANEL_ROWS - 1 : NK_PANEL_ROWS);
      for(int i = 0; i < approvals; i++)
        {
         int left_s = (int)MathMax(0, (long)m_ctx.approvals[i].expires - (long)now);
         v.rows[row] = StringFormat("%s %s %s lots, SL %s, TP %s  (%d s left)", NkSideName(m_ctx.approvals[i].signal.side),
                                    m_ctx.approvals[i].signal.base, NkNum(m_ctx.approvals[i].volume, 8),
                                    NkNum(m_ctx.approvals[i].signal.sl, 8), NkNum(m_ctx.approvals[i].signal.tp, 8), left_s);
         v.row_approval[row] = i;
         row++;
        }
      int room = NK_PANEL_ROWS - row;
      for(int i = 0; i < m_ctx.trade_count && row < NK_PANEL_ROWS; i++)
        {
         if(row == NK_PANEL_ROWS - 1 && m_ctx.trade_count > room)
           {
            v.rows[row++] = StringFormat("... and %d more open EA trade(s)", m_ctx.trade_count - room + 1);
            break;
           }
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
         v.rows[row++] = line;
        }
      if(m_ctx.trade_count == 0 && row < NK_PANEL_ROWS)
         v.rows[row++] = "No open EA trades.";
      if(m_ctx.approval_count == 0 && m_ctx.mode == NK_MODE_APPROVE && row < NK_PANEL_ROWS)
         v.rows[row++] = "No signal is waiting for your Yes / No.";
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
      //--- B46: the EA switched itself off because MetaTrader let no order through. While that lasts the fix below
      //    says it all; once it is over, the old cause would only mislead
      bool off_for_block = (switched_off && NkIsTradingCause(m_ctx.off_reason));
      if(switched_off && !off_for_block)
         w0 = "Switched off: " + m_ctx.off_reason + (StringLen(w0) > 0 ? " | " + w0 : "");
      if(off_for_block && v.blocked == NK_TRADING_OK)
         w0 = "Trading is allowed again: click Auto twice to trade." + (StringLen(w0) > 0 ? " | " + w0 : "");
      //--- first of all, in every mode: MetaTrader lets no order through, and what to do about it
      if(v.blocked != NK_TRADING_OK)
         w0 = NkBlockedLine(v.blocked) + (StringLen(w0) > 0 ? " | " + w0 : "");
      //--- B54 (2): last, so that nothing that stops trading is pushed off the line by it
      string risky = NkRiskWarning(v);
      if(StringLen(risky) > 0)
         w0 += (StringLen(w0) > 0 ? " | " : "") + risky;
      v.warn0_answer = NkWarnLines(w0, w1, v.warn0, v.warn1);
      v.account = StringFormat("%s account %I64d | news: %s", (m_ctx.demo ? "Demo" : "Real"), m_ctx.login,
                               m_ctx.news.Source());
     }

   //--- B54 (1): the ledger's rows of each pair, from ForwardTestSince when it is set. A row is a pair's when its
   //    engine's name and its symbol are the pair's (as the daily count reads them, Context.mqh)
   void              PairResults(NkPanelView &v)
     {
      NkReportRow live[NK_PANEL_PAIRS];
      NkReportRow paper[NK_PANEL_PAIRS];
      string names[NK_PANEL_PAIRS];
      for(int i = 0; i < v.pair_count; i++)
        {
         NkReportRowClear(live[i], "");
         NkReportRowClear(paper[i], "");
         names[i] = m_ctx.EngineName(m_ctx.pairs[i].engine);
        }
      for(int k = 0; k < m_ctx.ledger_count; k++)
        {
         if(m_ctx.ledger[k].close_time < m_ctx.forward_since)
            continue;
         for(int i = 0; i < v.pair_count; i++)
           {
            if(m_ctx.ledger[k].base != m_ctx.pairs[i].base || m_ctx.ledger[k].engine_name != names[i])
               continue;
            if(m_ctx.ledger[k].paper)
               NkReportRowAdd(paper[i], m_ctx.ledger[k]);
            else
               NkReportRowAdd(live[i], m_ctx.ledger[k]);
            break;
           }
        }
      for(int i = 0; i < v.pair_count; i++)
        {
         v.cells[i].live_trades = live[i].trades;
         v.cells[i].live_r = live[i].sum_r;
         v.cells[i].live_net = live[i].net;
         v.cells[i].paper_trades = paper[i].trades;
         v.cells[i].paper_r = paper[i].sum_r;
        }
     }

   //--- texts and colours only -----------------------------------------------
   void              Draw(const NkPanelView &v)
     {
      //--- modes
      for(int i = 0; i < 4; i++)
        {
         bool active = (v.mode == i);
         color back = NK_COL_BUTTON;
         if(active)
            back = (i == 0) ? clrSilver : (i == 1 ? clrLightSkyBlue : (i == 2 ? clrKhaki : C'0x8F,0xD9,0x8F'));
         m_mode[i].ColorBackground(back);
         m_mode[i].ColorBorder(active ? NK_COL_SELECTED : NK_COL_BUTTON_EDGE);
        }
      m_mode[3].Text(v.confirm_auto ? "Confirm?" : "Auto");
      m_close_all.Text(v.confirm_close ? "Confirm?" : "Close all");
      m_account.Text(Cut(v.account, 48));
      m_status.Text(Cut(v.status));
      //--- tiles
      m_tile_cap[0].Text("EQUITY");
      m_tile_val[0].Text(Cut(StringFormat("%.2f %s", v.equity, v.currency), 24));
      string today = StringFormat("TODAY | limit -%s%%", NkNum(v.day_limit));
      if(v.week_limit > 0)
         today += StringFormat(" | week %+.2f%% of -%s%%", v.week_pct, NkNum(v.week_limit));
      m_tile_cap[1].Text(Cut(today, NK_PANEL_CHARS_TILE));
      m_tile_val[1].Text(StringFormat("%+.2f%%", v.day_pct));
      m_tile_val[1].Color(v.day_pct < 0 ? NK_COL_LOSS : NK_COL_GAIN);
      m_tile_cap[2].Text(Cut(StringFormat("DRAWDOWN | limit %s%%", NkNum(v.drawdown_limit)), NK_PANEL_CHARS_TILE));
      m_tile_val[2].Text(StringFormat("%.2f%%", v.drawdown_pct));
      Bar(0, NkLimitShare(-v.day_pct, v.day_limit));
      Bar(1, NkLimitShare(v.drawdown_pct, v.drawdown_limit));
      //--- the grid and the selected pair's box
      int shown = MathMin(v.pair_count, m_pairs_shown);
      m_shown = (m_selected >= 0 && m_selected < shown) ? m_selected : NkPickCell(v);
      if(m_shown >= shown)
         m_shown = -1;
      for(int i = 0; i < shown; i++)
        {
         int state = NkPairCell(v.cells[i]);
         bool risky = NkCellRiskTooHigh(v.cells[i]);          // B54 (2): written in red, in both views
         if(v.show_results)
           {
            m_cell[i].Text(NkResultText(v.cells[i]));
            m_cell[i].ColorBackground(NkResultColor(v.cells[i]));
            m_cell[i].Color(risky ? NK_COL_LOSS : NK_COL_TEXT);
           }
         else
           {
            m_cell[i].Text(NkCellText(v.cells[i], state));
            m_cell[i].ColorBackground(NkCellColor(state));
            m_cell[i].Color(risky ? NK_COL_LOSS : NkCellTextColor(state));
           }
         m_cell[i].ColorBorder(i == m_shown ? NK_COL_SELECTED : (risky ? NK_COL_LOSS : NK_COL_BUTTON_EDGE));
        }
      m_results.Text(v.show_results ? "Show state" : "Show results");
      if(m_has_forward)
         m_forward.Text(Cut(NkForwardLine(v)));
      string lines[NK_PANEL_BOX_LINES];
      if(m_shown < 0)
        {
         m_box_title.Text("No engine is enabled");
         m_box_state.Text("Enable one in the EA's inputs.");
         NkWrap("", NK_PANEL_CHARS_BOX, lines, NK_PANEL_BOX_LINES);
         m_box_live.Text(" ");
         m_box_tested.Text(" ");
         m_box_risk.Text(" ");
         m_box_bar.Text(" ");
         m_switch.Hide();
        }
      else
        {
         int state = NkPairCell(v.cells[m_shown]);
         m_box_title.Text(Cut(v.cells[m_shown].code + " " + v.cells[m_shown].base, 24));
         m_box_state.Text(Cut(StringFormat("%s | %d today", NkCellMeaning(state), v.cells[m_shown].today),
                              NK_PANEL_CHARS_BOX));
         bool decided = (StringLen(v.cells[m_shown].reason) > 0);
         NkWrap(decided ? v.cells[m_shown].reason : "waiting for its next closed bar", NK_PANEL_CHARS_BOX, lines,
                NK_PANEL_BOX_LINES);
         string foot = v.cells[m_shown].label;
         if(decided)
            foot += " | bar " + TimeToString(v.cells[m_shown].bar, TIME_MINUTES) + " UTC";
         m_box_bar.Text(Cut(foot, NK_PANEL_CHARS_BOX));
         //--- B54
         m_box_live.Text(Cut(NkLiveLine(v.cells[m_shown], v.currency), NK_PANEL_CHARS_BOX));
         m_box_live.Color(v.cells[m_shown].live_trades > 0 ? (v.cells[m_shown].live_r < 0 ? NK_COL_LOSS : NK_COL_GAIN)
                          : NK_COL_MUTED);
         m_box_tested.Text(Cut(NkTestedLine(v.cells[m_shown]), NK_PANEL_CHARS_BOX));
         m_box_risk.Text(Cut(NkRiskLine(v.cells[m_shown]), NK_PANEL_CHARS_BOX));
         m_box_risk.Color(NkCellRiskTooHigh(v.cells[m_shown]) ? NK_COL_LOSS : NK_COL_MUTED);
         //--- the button names what a click does ("ON" read as a state to some and as an action to others)
         m_switch.Text(v.cells[m_shown].on ? "Switch off" : "Switch on");
         m_switch.ColorBackground(v.cells[m_shown].on ? NK_COL_BUTTON : C'0x8F,0xD9,0x8F');
         m_switch.Show();
        }
      for(int i = 0; i < NK_PANEL_BOX_LINES; i++)
         m_box_reason[i].Text(lines[i]);
      //--- approvals and open trades
      for(int i = 0; i < NK_PANEL_ROWS; i++)
        {
         if(v.row_approval[i] >= 0)
           {
            //--- the buttons are there only while a signal waits for an answer
            m_appr_lbl[i].Text(Cut(v.rows[i]));
            m_line[i].Text(" ");
            m_yes[i].ColorBackground(C'0x8F,0xD9,0x8F');
            m_no[i].ColorBackground(clrLightSalmon);
            m_yes[i].Show();
            m_no[i].Show();
           }
         else
           {
            m_line[i].Text(Cut(v.rows[i]));
            m_appr_lbl[i].Text(" ");
            m_yes[i].Hide();
            m_no[i].Hide();
           }
        }
      m_warn[0].Text(Cut(v.warn0));
      m_warn[0].Color(v.warn0_answer ? NK_COL_MUTED : clrFireBrick);
      m_warn[1].Text(Cut(v.warn1));
      ChartRedraw(m_chart_id);            // the timer refreshes it: without this a quiet chart repaints late
     }

   //--- the bar of a limit: `share` of its track, in the colour of how near the limit is
   void              Bar(const int which, const double share)
     {
      int w = (int)MathRound(m_track_w * share);
      if(share > 0 && w < 2)
         w = 2;
      if(w <= 0)
        {
         m_fill[which].Hide();
         return;
        }
      m_fill[which].Width(w);
      m_fill[which].ColorBackground(NkLimitColor(share));
      m_fill[which].ColorBorder(NkLimitColor(share));
      m_fill[which].Show();
     }

   //--- the grid's layout: an engine a column, a symbol a row, in the order the pairs were added. Two pairs of
   //    one engine on one symbol (the inputs do not allow it) would get a row each
   void              PlaceCells(const NkPanelView &v, int &col_of[], int &row_of[], string &col_code[], string &row_base[])
     {
      bool used[];
      ArrayResize(used, NK_PANEL_PAIRS * NK_PANEL_PAIRS);
      ArrayInitialize(used, false);
      m_cols = 0;
      m_rows = 0;
      for(int i = 0; i < m_pairs_shown; i++)
        {
         int col = -1;
         for(int k = 0; k < m_cols; k++)
            if(col_code[k] == v.cells[i].code)
               col = k;
         if(col < 0)
           {
            col = m_cols;
            col_code[m_cols++] = v.cells[i].code;
           }
         int row = -1;
         for(int k = 0; k < m_rows && row < 0; k++)
            if(row_base[k] == v.cells[i].base && !used[k * NK_PANEL_PAIRS + col])
               row = k;
         if(row < 0)
           {
            row = m_rows;
            row_base[m_rows++] = v.cells[i].base;
           }
         used[row * NK_PANEL_PAIRS + col] = true;
         col_of[i] = col;
         row_of[i] = row;
        }
     }

   bool              BuildControls(const int x, const int y, const int scale_pct)
     {
      m_pairs_shown = MathMin(m_view.pair_count, NK_PANEL_PAIRS);
      m_scale = (scale_pct > 0) ? scale_pct / 100.0 : TerminalInfoInteger(TERMINAL_SCREEN_DPI) / 96.0;
      m_scale = MathMax(0.75, MathMin(4.0, m_scale));
      m_width = S(NK_PANEL_WIDTH);
      m_row = S(NK_PANEL_ROW);
      m_margin = S(NK_PANEL_MARGIN);
      int col_of[NK_PANEL_PAIRS];
      int row_of[NK_PANEL_PAIRS];
      string col_code[NK_PANEL_PAIRS];
      string row_base[NK_PANEL_PAIRS];
      PlaceCells(m_view, col_of, row_of, col_code, row_base);
      int block_rows = MathMax(m_rows + 1, NK_PANEL_BOX_ROWS);
      int button = S(NK_PANEL_BUTTON);
      int tile = S(NK_PANEL_TILE);
      //--- the height first: the dialog is created at its full size
      m_has_forward = (m_view.forward_since > 0);
      m_height = m_margin + button + S(6) + tile + S(6) + m_row + S(2) + (m_has_forward ? m_row : 0)
                 + block_rows * m_row + S(4)
                 + NK_PANEL_ROWS * m_row + S(2) + 2 * m_row + S(2) + button + m_margin + S(8) + NK_PANEL_CHROME_H;
      if(!Create(0, "NekePanel", 0, x, y, x + m_width, y + m_height))
         return(false);
      Caption(NK_PRODUCT + " " + NK_VERSION);
      int inner = m_width - 2 * m_margin - NK_PANEL_CHROME_W;
      int left = m_margin;
      int top = m_margin;
      //--- mode buttons, and the account at their right
      string names[4] = {"Off", "Watch", "Approve", "Auto"};
      int bw = S(84);
      for(int i = 0; i < 4; i++)
         if(!MakeButton(m_mode[i], "Mode" + IntegerToString(i), names[i], left + i * (bw + S(6)), top, bw, button))
            return(false);
      int ax = left + 4 * (bw + S(6)) + S(10);
      if(!MakeLabel(m_account, "Account", ax, top + S(2), left + inner - ax, 8, NK_COL_MUTED))
         return(false);
      top += button + S(6);
      //--- tiles: equity, today, drawdown
      int gap = S(6);
      int tw = (inner - 2 * gap) / 3;
      m_track_w = tw - 2 * S(8);
      for(int i = 0; i < 3; i++)
        {
         int tx = left + i * (tw + gap);
         string n = IntegerToString(i);
         if(!MakeRect(m_tile[i], "Tile" + n, tx, top, tw, tile, NK_COL_TILE, NK_COL_TILE_BORDER))
            return(false);
         if(!MakeLabel(m_tile_cap[i], "TileCap" + n, tx + S(8), top + S(2), tw - S(16), 7, NK_COL_MUTED))
            return(false);
         if(!MakeLabel(m_tile_val[i], "TileVal" + n, tx + S(8), top + S(13), tw - S(16), 11))
            return(false);
         if(i == 0)
            continue;
         if(!MakeRect(m_track[i - 1], "Track" + n, tx + S(8), top + tile - S(8), m_track_w, S(4), NK_COL_TRACK, NK_COL_TRACK))
            return(false);
         if(!MakeRect(m_fill[i - 1], "Fill" + n, tx + S(8), top + tile - S(8), m_track_w, S(4), NK_COL_GAIN, NK_COL_GAIN))
            return(false);
        }
      top += tile + S(6);
      if(!MakeLabel(m_status, "Status", left, top, inner))
         return(false);
      top += m_row;
      if(m_has_forward)
        {
         if(!MakeLabel(m_forward, "Forward", left, top, inner, 8, NK_COL_MUTED))
            return(false);
         top += m_row;
        }
      top += S(2);
      //--- the grid: engines across, symbols down
      int gx = left + S(NK_PANEL_SYMBOL);
      int pitch = S(NK_PANEL_CELL);
      if(m_cols > 6)
         pitch = (S(NK_PANEL_GRID) - S(NK_PANEL_SYMBOL) - S(10)) / m_cols;
      for(int k = 0; k < m_cols; k++)
        {
         if(!MakeLabel(m_col_lbl[k], "Col" + IntegerToString(k), gx + k * pitch + S(12), top, pitch - S(12), 8, NK_COL_MUTED))
            return(false);
         m_col_lbl[k].Text(col_code[k]);
        }
      for(int k = 0; k < m_rows; k++)
        {
         if(!MakeLabel(m_row_lbl[k], "Row" + IntegerToString(k), left, top + (k + 1) * m_row, S(NK_PANEL_SYMBOL) - S(4)))
            return(false);
         m_row_lbl[k].Text(Cut(row_base[k], 10));
        }
      for(int i = 0; i < m_pairs_shown; i++)
         if(!MakeButton(m_cell[i], "Cell" + IntegerToString(i), "wait", gx + col_of[i] * pitch,
                        top + (row_of[i] + 1) * m_row, pitch - S(2), m_row - S(2)))
            return(false);
      //--- the selected pair's box
      int bx = left + S(NK_PANEL_GRID);
      int box_w = left + inner - bx;
      if(!MakeRect(m_box, "Box", bx, top, box_w, block_rows * m_row - S(2), NK_COL_TILE, NK_COL_TILE_BORDER))
         return(false);
      int tx = bx + S(8);
      int text_w = box_w - S(16);
      int sw = S(76);
      if(!MakeLabel(m_box_title, "BoxTitle", tx, top + S(3), text_w - sw - S(6), 9))
         return(false);
      if(!MakeButton(m_switch, "Switch", "Switch off", bx + box_w - S(8) - sw, top + S(4), sw, m_row - S(1)))
         return(false);
      if(!MakeLabel(m_box_state, "BoxState", tx, top + S(3) + m_row, text_w, 8, NK_COL_MUTED))
         return(false);
      for(int i = 0; i < NK_PANEL_BOX_LINES; i++)
         if(!MakeLabel(m_box_reason[i], "BoxReason" + IntegerToString(i), tx, top + S(3) + (i + 2) * m_row, text_w))
            return(false);
      int after = top + S(3) + (NK_PANEL_BOX_LINES + 2) * m_row;
      if(!MakeLabel(m_box_live, "BoxLive", tx, after, text_w, 8, NK_COL_MUTED))
         return(false);
      if(!MakeLabel(m_box_tested, "BoxTested", tx, after + m_row, text_w, 8, NK_COL_MUTED))
         return(false);
      if(!MakeLabel(m_box_risk, "BoxRisk", tx, after + 2 * m_row, text_w, 8, NK_COL_MUTED))
         return(false);
      if(!MakeLabel(m_box_bar, "BoxBar", tx, top + S(1) + (NK_PANEL_BOX_ROWS - 1) * m_row, text_w, 7, NK_COL_MUTED))
         return(false);
      top += block_rows * m_row + S(4);
      //--- approvals (with Yes / No) and open trades
      for(int i = 0; i < NK_PANEL_ROWS; i++)
        {
         string n = IntegerToString(i);
         if(!MakeLabel(m_line[i], "Line" + n, left, top, inner))
            return(false);
         if(!MakeButton(m_yes[i], "Yes" + n, "Yes", left, top, S(40), m_row - S(2)))
            return(false);
         if(!MakeButton(m_no[i], "No" + n, "No", left + S(44), top, S(40), m_row - S(2)))
            return(false);
         if(!MakeLabel(m_appr_lbl[i], "Appr" + n, left + S(90), top, inner - S(90)))
            return(false);
         top += m_row;
        }
      top += S(2);
      for(int i = 0; i < 2; i++)
        {
         if(!MakeLabel(m_warn[i], "Warn" + IntegerToString(i), left, top, inner, 8, (i == 0 ? clrFireBrick : NK_COL_MUTED)))
            return(false);
         top += m_row;
        }
      top += S(2);
      if(!MakeButton(m_close_all, "CloseAll", "Close all", left, top, S(90), button))
         return(false);
      if(!MakeButton(m_report, "Report", "Report", left + S(96), top, S(90), button))
         return(false);
      if(!MakeButton(m_results, "Results", "Show results", left + S(192), top, S(110), button))
         return(false);
      m_created = true;
      Draw(m_view);
      return(true);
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
      m_cols = 0;
      m_rows = 0;
      m_selected = -1;
      m_shown = -1;
      m_track_w = 0;
      m_has_forward = false;
      m_show_results = false;
      m_scale = 1.0;
      m_width = NK_PANEL_WIDTH;
      m_height = 0;
      m_row = NK_PANEL_ROW;
      m_margin = NK_PANEL_MARGIN;
      NkPanelViewClear(m_view);
     }

   bool              IsCreated(void) const { return(m_created); }
   int               PixelWidth(void) const { return(m_width); }
   int               PixelHeight(void) const { return(m_height); }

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
#ifndef NK_PANEL_PREVIEW
      ChartEvent(id, lparam, dparam, sparam);
#endif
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
      m_ctx = context;
      m_trader = trader_ptr;
      m_selected = -1;
      //--- no panel of this EA exists here (it builds one, and only while it has none): what is found is dead
      int swept = NkPanelSweep(0);
      if(swept > 0)
         Print(NK_PRODUCT, ": removed ", swept, " object(s) of a panel an earlier session left on this chart");
      Collect(m_view);
      if(BuildControls(x, y, scale_pct))
         return(true);
      m_created = false;
      Destroy(REASON_INITFAILED);       // not REASON_PROGRAM: that one would remove the EA
      return(false);
     }

   //--- the panel drawn from a view written by hand, with no EA behind it (PanelPreview.mq5)
   bool              BuildPreview(const NkPanelView &view, const int selected, const int x, const int y, const int scale_pct)
     {
      m_ctx = NULL;
      m_trader = NULL;
      m_view = view;
      m_selected = selected;
      m_show_results = view.show_results;
      if(BuildControls(x, y, scale_pct))
         return(true);
      m_created = false;
      Destroy(REASON_INITFAILED);
      return(false);
     }

   virtual bool      OnEvent(const int id, const long &lparam, const double &dparam, const string &sparam)
     {
      if(m_created && m_ctx != NULL && id == ON_CLICK + CHARTEVENT_CUSTOM)
        {
         for(int i = 0; i < 4; i++)
            if(lparam == m_mode[i].Id())
              {
               ClickMode(i);
               Refresh();
               return(true);
              }
         //--- a cell selects its pair: the box shows it, with its switch
         for(int i = 0; i < m_pairs_shown; i++)
            if(lparam == m_cell[i].Id())
              {
               m_selected = i;
               Refresh();
               return(true);
              }
         if(lparam == m_switch.Id())
           {
            //--- the box stays on the pair that was switched. Without this, while no cell had been clicked, the
            //    box moved on to the next pair it picks by itself, still saying ON, and every further click
            //    switched off another pair (the owner's real account, 2026-11-30: six pairs in a minute)
            m_selected = m_shown;
            ClickPair(m_shown);
            Refresh();
            return(true);
           }
         for(int i = 0; i < NK_PANEL_ROWS; i++)
           {
            int approval = m_view.row_approval[i];
            if(lparam == m_yes[i].Id())
              {
               if(approval >= 0 && approval < m_ctx.approval_count)
                 {
                  m_trader.Approve(approval);
                  Say("Approval sent.");
                 }
               Refresh();
               return(true);
              }
            if(lparam == m_no[i].Id())
              {
               if(approval >= 0 && approval < m_ctx.approval_count)
                 {
                  m_trader.Reject(approval);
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
         if(lparam == m_results.Id())
           {
            m_show_results = !m_show_results;      // B54 (1): display only
            Refresh();
            return(true);
           }
        }
      return(NK_PANEL_BASE::OnEvent(id, lparam, dparam, sparam));
     }

   //--- once a second
   void              Refresh(void)
     {
      if(!m_created || m_ctx == NULL || m_minimized)
         return;
      Collect(m_view);
      Draw(m_view);
     }
  };

#endif // NEKE_PANEL_MQH
