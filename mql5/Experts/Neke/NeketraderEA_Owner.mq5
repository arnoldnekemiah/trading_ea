//+------------------------------------------------------------------+
//| NeketraderEA_Owner.mq5: the owner's own build (PRD 16 B34).      |
//| The same EA with NEKE_OWNER_BUILD defined: it adds engine E6,    |
//| the London-New York overlap scalper, for the owner's demo        |
//| account. NEVER shipped: tools/package.py ships NeketraderEA.ex5  |
//| only, and a test checks that the package holds no owner build.   |
//| E6 failed the validation gate and starts switched off.           |
//+------------------------------------------------------------------+
#define NEKE_OWNER_BUILD
#include "NeketraderEA.mq5"
