//+------------------------------------------------------------------+
//| PanelView.mqh: what the panel shows, as plain data, and the pure |
//| rules that turn it into words and colours (EA-FR-44, PRD 16 B43).|
//| Panel.mqh fills an NkPanelView from the EA's state and draws it; |
//| the preview script fills one by hand. Nothing here reads the     |
//| market or the account, and no decision reads anything from here. |
//+------------------------------------------------------------------+
#ifndef NEKE_PANEL_VIEW_MQH
#define NEKE_PANEL_VIEW_MQH

#include "Types.mqh"

#define NK_PANEL_ROWS       3              // rows shared by the approvals (first) and the open trades
#define NK_PANEL_BOX_LINES  3              // lines of the selected pair's reason
//--- MetaTrader draws at most 63 characters of a chart label and drops the rest without a sign (seen on the
//    owner's terminal, 2026-11-19), so every line is cut to this, with "...", or made to fit
#define NK_PANEL_CHARS      63

//--- the state of one engine-symbol pair, for its cell in the grid
enum ENUM_NK_CELL
  {
   NK_CELL_OFF = 0,     // switched off on the panel
   NK_CELL_SPREAD,      // entries paused: spread above its cap
   NK_CELL_OPEN,        // it has an open trade
   NK_CELL_TRADED,      // it traded today
   NK_CELL_BLOCKED,     // its last signal was refused, or its order failed
   NK_CELL_IDLE,        // outside its hours
   NK_CELL_WAIT         // in its hours, no signal yet
  };

struct NkPanelCell
  {
   string            code;            // E1L, E1U, E2, E3, E5, E6
   string            base;
   string            label;           // the engine's name
   bool              on;
   bool              spread_paused;
   int               today;           // trades it opened today
   int               open;            // its open trades
   string            reason;          // its last decision (EA-FR-14); "" = none yet
   datetime          bar;             // UTC open of the bar that decision was made on
  };

struct NkPanelView
  {
   int               mode;            // ENUM_NK_MODE
   bool              confirm_auto;    // Auto waits for its second click
   bool              confirm_close;   // Close all waits for its second click
   string            status;
   double            equity;
   string            currency;
   double            day_pct;
   double            day_limit;       // % (positive)
   double            drawdown_pct;
   double            drawdown_limit;
   double            week_pct;
   double            week_limit;      // 0 = no weekly limit
   int               pair_count;
   NkPanelCell       cells[NK_MAX_PAIRS];
   string            rows[NK_PANEL_ROWS];
   int               row_approval[NK_PANEL_ROWS]; // the approval a row asks Yes / No for; -1 = none
   int               blocked;         // NK_TRADING_*: why the terminal or the account lets no EA order through
   string            warn0;           // warnings (red)
   bool              warn0_answer;    // ... or the first half of a long answer to the last click (not red)
   string            warn1;           // the answer to the last click, or the open groups
   string            account;         // the account and the news source
  };

void NkPanelViewClear(NkPanelView &v)
  {
   v.mode = NK_MODE_OFF;
   v.confirm_auto = false;
   v.confirm_close = false;
   v.status = "";
   v.equity = 0.0;
   v.currency = "";
   v.day_pct = 0.0;
   v.day_limit = 0.0;
   v.drawdown_pct = 0.0;
   v.drawdown_limit = 0.0;
   v.week_pct = 0.0;
   v.week_limit = 0.0;
   v.pair_count = 0;
   for(int i = 0; i < NK_PANEL_ROWS; i++)
     {
      v.rows[i] = "";
      v.row_approval[i] = -1;
     }
   v.blocked = NK_TRADING_OK;
   v.warn0 = "";
   v.warn0_answer = false;
   v.warn1 = "";
   v.account = "";
  }

//--- a line cut to `chars` with "..." (MetaTrader draws at most 63 characters of a chart label)
string NkPanelCut(const string text, const int chars)
  {
   if(StringLen(text) <= chars)
      return(StringLen(text) > 0 ? text : " ");
   return(StringSubstr(text, 0, chars - 3) + "...");
  }

//--- PRD 16 B46: what to do when the terminal or the account lets no EA order through, short enough to follow
//    "Cannot trade yet: " or "Approve refused: " on one line of the panel. "" when trading is allowed
string NkTradingFix(const int block)
  {
   switch(block)
     {
      case NK_TRADING_TERMINAL:
         return("click \"Algo Trading\" in the toolbar");
      case NK_TRADING_EA_BOX:
         return("press F7 > Common > tick \"Allow Algo Trading\"");
      case NK_TRADING_ACCOUNT:
         return("this login cannot trade (investor password?)");
      case NK_TRADING_BROKER:
         return("the broker allows no EAs on this account");
     }
   return("");
  }

//--- the red line while that lasts, in every mode
string NkBlockedLine(const int block)
  {
   string fix = NkTradingFix(block);
   return(StringLen(fix) > 0 ? "Cannot trade yet: " + fix : "");
  }

//--- the answer to a click on Approve or Auto while it lasts
string NkBlockedAnswer(const string mode_name, const int block)
  {
   return(mode_name + " refused: " + NkTradingFix(block));
  }

//--- the two lines under the trades: the warnings (red) and the answer to the last click. An answer longer than
//    a line takes both when there is no warning (true: the first line is then the answer's, not a warning); a
//    warning is never pushed out by an answer
bool NkWarnLines(const string warnings, const string answer, string &line0, string &line1)
  {
   line0 = warnings;
   line1 = answer;
   if(StringLen(warnings) > 0 || StringLen(answer) <= NK_PANEL_CHARS)
      return(false);
   string lines[2];
   NkWrap(answer, NK_PANEL_CHARS, lines, 2);
   line0 = lines[0];
   line1 = lines[1];
   return(true);
  }

//--- the state of a pair. The first words of its last reason tell "outside its hours" and "refused" apart from
//    "waiting": those words are written by the engines and by Trader.mqh (tests/test_repo_rules.py holds them)
int NkPairCell(const NkPanelCell &c)
  {
   if(!c.on)
      return(NK_CELL_OFF);
   if(c.spread_paused)
      return(NK_CELL_SPREAD);
   if(c.open > 0)
      return(NK_CELL_OPEN);
   if(c.today > 0)
      return(NK_CELL_TRADED);
   if(StringFind(c.reason, "signal blocked") == 0 || StringFind(c.reason, "order failed") == 0)
      return(NK_CELL_BLOCKED);
   if(StringFind(c.reason, "outside ") == 0)
      return(NK_CELL_IDLE);
   return(NK_CELL_WAIT);
  }

string NkCellText(const NkPanelCell &c, const int state)
  {
   switch(state)
     {
      case NK_CELL_OFF:
         return("off");
      case NK_CELL_SPREAD:
         return("spread");
      case NK_CELL_OPEN:
         return(c.open > 1 ? IntegerToString(c.open) + " open" : "open");
      case NK_CELL_TRADED:
         return(IntegerToString(c.today) + " today");
      case NK_CELL_BLOCKED:
         return("blocked");
      case NK_CELL_IDLE:
         return("idle");
     }
   return("wait");
  }

//--- the same state in a few words, for the selected pair's box
string NkCellMeaning(const int state)
  {
   switch(state)
     {
      case NK_CELL_OFF:
         return("SWITCHED OFF: takes no trades");
      case NK_CELL_SPREAD:
         return("paused: spread above its cap");
      case NK_CELL_OPEN:
         return("in a trade");
      case NK_CELL_TRADED:
         return("traded today");
      case NK_CELL_BLOCKED:
         return("last signal not taken");
      case NK_CELL_IDLE:
         return("outside its hours");
     }
   return("waiting for a signal");
  }

color NkCellColor(const int state)
  {
   switch(state)
     {
      case NK_CELL_OFF:
         return(C'0xC8,0xC8,0xC8');
      case NK_CELL_SPREAD:
         return(C'0xF4,0xD0,0x6F');
      case NK_CELL_OPEN:
         return(C'0x6C,0xC6,0x7B');
      case NK_CELL_TRADED:
         return(C'0xBF,0xE8,0xC4');
      case NK_CELL_BLOCKED:
         return(C'0xF5,0xB7,0xA6');
      case NK_CELL_IDLE:
         return(C'0xEC,0xEC,0xEC');
     }
   return(C'0xCF,0xE4,0xF7');
  }

color NkCellTextColor(const int state)
  {
   return((state == NK_CELL_OFF || state == NK_CELL_IDLE) ? C'0x80,0x80,0x80' : C'0x20,0x20,0x20');
  }

//--- the pair the box shows while the customer has clicked none: the one with the most to say (a trade, a refusal,
//    today's trades, a pause, a wait), the newest decision first among equals, then the first. -1 = no pair
int NkPickCell(const NkPanelView &v)
  {
   int best = -1;
   int best_rank = -1;
   datetime best_bar = 0;
   for(int i = 0; i < v.pair_count && i < NK_MAX_PAIRS; i++)
     {
      int rank = 0;
      switch(NkPairCell(v.cells[i]))
        {
         case NK_CELL_OPEN:
            rank = 5;
            break;
         case NK_CELL_BLOCKED:
            rank = 4;
            break;
         case NK_CELL_TRADED:
            rank = 3;
            break;
         case NK_CELL_SPREAD:
            rank = 2;
            break;
         case NK_CELL_WAIT:
            rank = 1;
            break;
        }
      if(rank > best_rank || (rank == best_rank && v.cells[i].bar > best_bar))
        {
         best = i;
         best_rank = rank;
         best_bar = v.cells[i].bar;
        }
     }
   return(best);
  }

//--- `text` over at most `max_lines` lines of `chars` characters, broken at spaces; what does not fit ends "...".
//    Returns the number of lines used; the others are " "
int NkWrap(const string text, const int chars, string &lines[], const int max_lines)
  {
   for(int i = 0; i < max_lines; i++)
      lines[i] = " ";
   string rest = text;
   int n = 0;
   while(StringLen(rest) > 0 && n < max_lines)
     {
      if(StringLen(rest) <= chars)
        {
         lines[n++] = rest;
         break;
        }
      if(n == max_lines - 1)
        {
         lines[n++] = StringSubstr(rest, 0, chars - 3) + "...";
         break;
        }
      int cut = chars;
      for(int k = chars; k > 0; k--)      // the last space that fits; a word longer than a line is cut
         if(StringGetCharacter(rest, k) == ' ')
           {
            cut = k;
            break;
           }
      lines[n++] = StringSubstr(rest, 0, cut);
      rest = StringSubstr(rest, cut);
      while(StringLen(rest) > 0 && StringGetCharacter(rest, 0) == ' ')
         rest = StringSubstr(rest, 1);
     }
   return(n);
  }

//--- how much of a limit is used, 0 to 1. `used_pct` is a loss or a drawdown in % (a gain uses nothing)
double NkLimitShare(const double used_pct, const double limit_pct)
  {
   if(!(limit_pct > 0) || !(used_pct > 0))
      return(0.0);
   return(MathMin(1.0, used_pct / limit_pct));
  }

color NkLimitColor(const double share)
  {
   if(share >= 0.8)
      return(C'0xD6,0x45,0x41');
   if(share >= 0.5)
      return(C'0xE8,0xA3,0x17');
   return(C'0x3F,0xA3,0x5C');
  }

#endif // NEKE_PANEL_VIEW_MQH
