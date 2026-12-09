//+------------------------------------------------------------------+
//| TestPanel.mqh: the pure rules of the panel (PanelView.mqh,       |
//| PRD 16 B43): the state of a pair's cell, the pair the box shows, |
//| the wrapping of a reason and the bar of a limit. What is drawn   |
//| from them is checked on screenshots (PanelPreview.mq5).          |
//+------------------------------------------------------------------+
#ifndef NEKE_TEST_PANEL_MQH
#define NEKE_TEST_PANEL_MQH

#include <Neke\PanelView.mqh>
#include "TestKit.mqh"

void NkPanelTestCell(NkPanelCell &c, const bool on, const bool spread, const int open, const int today,
                     const string reason, const datetime bar = 0)
  {
   c.code = "E2";
   c.base = "XAUUSD";
   c.label = "Order block";
   c.on = on;
   c.spread_paused = spread;
   c.open = open;
   c.today = today;
   c.reason = reason;
   c.bar = bar;
  }

void NkTestPanel(CNkTestKit &t)
  {
   t.Begin("panel");
   NkPanelCell c;
   //--- the state of a cell: the first that applies, in this order
   NkPanelTestCell(c, false, true, 1, 2, "signal blocked: x");
   t.EqualL(NkPairCell(c), NK_CELL_OFF, "a pair switched off is off, whatever else is true");
   t.EqualS(NkCellText(c, NkPairCell(c)), "off", "... and says so");
   NkPanelTestCell(c, true, true, 1, 2, "signal blocked: x");
   t.EqualL(NkPairCell(c), NK_CELL_SPREAD, "a spread pause comes before its trades");
   NkPanelTestCell(c, true, false, 1, 2, "signal blocked: x");
   t.EqualL(NkPairCell(c), NK_CELL_OPEN, "an open trade comes before today's count");
   t.EqualS(NkCellText(c, NK_CELL_OPEN), "open", "one open trade");
   NkPanelTestCell(c, true, false, 3, 3, "");
   t.EqualS(NkCellText(c, NK_CELL_OPEN), "3 open", "several open trades are counted");
   NkPanelTestCell(c, true, false, 0, 2, "signal blocked: already traded XAUUSD today");
   t.EqualL(NkPairCell(c), NK_CELL_TRADED, "a pair that traded today shows its count, also when it then refuses");
   t.EqualS(NkCellText(c, NK_CELL_TRADED), "2 today", "today's count");
   NkPanelTestCell(c, true, false, 0, 0, "signal blocked: spread 40 pts > max 30");
   t.EqualL(NkPairCell(c), NK_CELL_BLOCKED, "a refused signal");
   NkPanelTestCell(c, true, false, 0, 0, "order failed: no money");
   t.EqualL(NkPairCell(c), NK_CELL_BLOCKED, "a failed order");
   NkPanelTestCell(c, true, false, 0, 0, "outside entry window");
   t.EqualL(NkPairCell(c), NK_CELL_IDLE, "outside its entry window");
   NkPanelTestCell(c, true, false, 0, 0, "outside session");
   t.EqualL(NkPairCell(c), NK_CELL_IDLE, "outside its session");
   NkPanelTestCell(c, true, false, 0, 0, "outside the overlap");
   t.EqualL(NkPairCell(c), NK_CELL_IDLE, "outside the overlap");
   NkPanelTestCell(c, true, false, 0, 0, "no breakout");
   t.EqualL(NkPairCell(c), NK_CELL_WAIT, "in its hours with no signal: waiting");
   NkPanelTestCell(c, true, false, 0, 0, "");
   t.EqualL(NkPairCell(c), NK_CELL_WAIT, "no decision yet: waiting");
   NkPanelTestCell(c, true, false, 0, 0, "price is outside the range");
   t.EqualL(NkPairCell(c), NK_CELL_WAIT, "'outside' later in a reason is not 'outside its hours'");
   //--- the pair the box shows before any click
   NkPanelView v;
   NkPanelViewClear(v);
   t.EqualL(NkPickCell(v), -1, "no pair: nothing to show");
   v.pair_count = 4;
   NkPanelTestCell(v.cells[0], true, false, 0, 0, "outside session", 500);
   NkPanelTestCell(v.cells[1], true, false, 0, 0, "no breakout", 100);
   NkPanelTestCell(v.cells[2], true, false, 0, 0, "no bounce", 300);
   NkPanelTestCell(v.cells[3], false, false, 0, 0, "", 900);
   t.EqualL(NkPickCell(v), 2, "among waiting pairs: the newest decision; idle and off pairs come last");
   NkPanelTestCell(v.cells[1], true, false, 0, 1, "no breakout", 100);
   t.EqualL(NkPickCell(v), 1, "a pair that traded today comes before a waiting one");
   NkPanelTestCell(v.cells[0], true, false, 0, 0, "signal blocked: x", 50);
   t.EqualL(NkPickCell(v), 0, "a refused signal comes before today's trades");
   NkPanelTestCell(v.cells[2], true, false, 1, 1, "no bounce", 10);
   t.EqualL(NkPickCell(v), 2, "an open trade comes first");
   v.pair_count = 2;
   NkPanelTestCell(v.cells[0], true, false, 0, 0, "outside session", 0);
   NkPanelTestCell(v.cells[1], false, false, 0, 0, "", 0);
   t.EqualL(NkPickCell(v), 0, "all idle or off: the first pair");
   //--- wrapping
   string lines[3];
   t.EqualL(NkWrap("no breakout", 20, lines, 3), 1, "a short reason takes one line");
   t.EqualS(lines[0], "no breakout", "... whole");
   t.EqualS(lines[1], " ", "... and the other lines are blank");
   t.EqualL(NkWrap("", 20, lines, 3), 0, "nothing to say: no line");
   t.EqualS(lines[0], " ", "... all blank");
   t.EqualL(NkWrap("no fresh supply/demand touched since the open", 20, lines, 3), 3, "a long reason is wrapped");
   t.EqualS(lines[0], "no fresh", "... at the last space that fits (the 21st character is not one)");
   t.EqualS(lines[1], "supply/demand", "... the next line starts without its space");
   t.EqualS(lines[2], "touched since the...", "... and what does not fit in the last line ends with dots");
   t.EqualL(NkWrap("aaaa bbbb cccc dddd", 9, lines, 3), 2, "two lines of exactly the width");
   t.EqualS(lines[0], "aaaa bbbb", "... the first");
   t.EqualS(lines[1], "cccc dddd", "... the second");
   t.EqualL(NkWrap("abcdefghijklmnopqrstuvwxyz", 10, lines, 3), 3, "a word longer than a line is cut");
   t.EqualS(lines[0], "abcdefghij", "... at the width");
   t.EqualS(lines[2], "uvwxyz", "... and continues");
   bool fits = true;
   NkWrap("signal blocked: the 2 open XAUUSD buy trade(s) are in loss together (-12.40): no adding to a losing group",
          42, lines, 3);
   for(int i = 0; i < 3; i++)
      if(StringLen(lines[i]) > 42)
         fits = false;
   t.Check(fits, "no line is longer than the width");
   t.EqualS(NkPanelCut("abcdefghij", 8), "abcde...", "a line cut to its width");
   t.EqualS(NkPanelCut("", 8), " ", "an empty line is one space (a label with no text shows the word Label)");
   //--- B46: MetaTrader lets no order of the EA through: the cause, and a fix that fits one line of the panel
   t.EqualS(NkTradingCause(NK_TRADING_OK), "", "trading allowed: no cause");
   t.EqualS(NkTradingFix(NK_TRADING_OK), "", "... no fix");
   t.EqualS(NkBlockedLine(NK_TRADING_OK), "", "... and no red line");
   for(int block = NK_TRADING_TERMINAL; block <= NK_TRADING_BROKER; block++)
     {
      string name = "cause " + IntegerToString(block);
      t.Check(StringLen(NkTradingCause(block)) > 0 && NkIsTradingCause(NkTradingCause(block)), name + " has its words");
      t.Check(StringLen(NkTradingTodo(block)) > 0, name + " has its what-to-do for the log");
      t.Check(StringLen(NkTradingFix(block)) > 0, name + " has its fix for the panel");
      t.Check(StringLen(NkBlockedLine(block)) <= NK_PANEL_CHARS, name + ": the red line fits a chart label");
      t.Check(StringLen(NkBlockedAnswer("Approve", block)) <= NK_PANEL_CHARS, name + ": the answer to a click fits");
     }
   t.EqualS(NkBlockedLine(NK_TRADING_EA_BOX), "Cannot trade yet: press F7 > Common > tick \"Allow Algo Trading\"",
            "the box MetaTrader unticks when the account is changed: where to tick it");
   t.EqualS(NkBlockedAnswer("Auto", NK_TRADING_TERMINAL), "Auto refused: click \"Algo Trading\" in the toolbar",
            "a click on Auto is answered with the fix");
   t.Check(!NkIsTradingCause("") && !NkIsTradingCause("daily loss 40.04% >= limit 40%"),
           "a loss limit is not one of these causes");
   //--- the two lines under the trades
   string w0, w1;
   t.Check(!NkWarnLines("XAUUSD has no spread cap", "Mode is now Watch.", w0, w1), "a warning and a short answer");
   t.EqualS(w0, "XAUUSD has no spread cap", "... the warning in the red line");
   t.EqualS(w1, "Mode is now Watch.", "... the answer in the other");
   string long_answer = "Cannot switch to Auto: no valid licence: Watch mode only (the licence server could not be reached)";
   t.Check(!NkWarnLines("XAUUSD has no spread cap", long_answer, w0, w1), "a warning is never pushed out by an answer");
   t.EqualS(w0, "XAUUSD has no spread cap", "... it stays");
   t.EqualS(w1, long_answer, "... and the answer is cut when drawn");
   t.Check(NkWarnLines("", long_answer, w0, w1), "no warning: a long answer takes both lines");
   t.EqualS(w0, "Cannot switch to Auto: no valid licence: Watch mode only (the", "... broken at a space");
   t.EqualS(w1, "licence server could not be reached)", "... and whole");
   t.Check(!NkWarnLines("", "Mode is now Off.", w0, w1) && w0 == "" && w1 == "Mode is now Off.",
           "a short answer stays in its own line");
   //--- the bar of a limit
   t.Near(NkLimitShare(1.0, 2.0), 0.5, 1e-12, "half the limit is used");
   t.Near(NkLimitShare(3.0, 2.0), 1.0, 1e-12, "more than the limit fills the bar");
   t.Near(NkLimitShare(-4.41, 40.0), 0.0, 1e-12, "a gain uses nothing of a loss limit");
   t.Near(NkLimitShare(1.0, 0.0), 0.0, 1e-12, "no limit: an empty bar");
   t.Check(NkLimitColor(0.49) != NkLimitColor(0.5) && NkLimitColor(0.79) != NkLimitColor(0.8),
           "the bar changes colour at half and at four fifths of the limit");
   t.End();
  }

#endif // NEKE_TEST_PANEL_MQH
