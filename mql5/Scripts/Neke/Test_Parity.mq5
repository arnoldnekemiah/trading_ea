//+------------------------------------------------------------------+
//| Test_Parity.mq5: one unit-test suite (PRD 9.4). Drag it onto any |
//| chart. It reads no market data and calls no trading function.    |
//| Results: the Experts log and MQL5/Files/Neke/tests/results.csv.  |
//+------------------------------------------------------------------+
#property copyright "Neketrader"
#property strict

#define NEKE_OWNER_BUILD   // the tests also check engine E6 of the owner build (PRD 16 B34)

#include "tests\TestParity.mqh"

void OnStart()
  {
   CNkTestKit kit;
   kit.Open(false);
   NkTestParity(kit);
   int failed = kit.Finish();
   Alert("Neke Test_Parity: ", (failed == 0 ? "ALL PASS" : IntegerToString(failed) + " FAILED"), " (see the Experts log)");
  }
