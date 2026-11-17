//+------------------------------------------------------------------+
//| Test_Indicators.mq5: one unit-test suite (PRD 9.4). Drag it onto any|
//| chart. It reads no market data and calls no trading function.    |
//| Results: the Experts log and MQL5/Files/Neke/tests/results.csv.  |
//+------------------------------------------------------------------+
#property copyright "Neketrader"
#property strict

#include "tests\TestIndicators.mqh"

void OnStart()
  {
   CNkTestKit kit;
   kit.Open(false);
   NkTestIndicators(kit);
   int failed = kit.Finish();
   Alert("Neke Test_Indicators: ", (failed == 0 ? "ALL PASS" : IntegerToString(failed) + " FAILED"), " (see the Experts log)");
  }
