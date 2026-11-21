//+------------------------------------------------------------------+
//| Test_All.mq5: every MQL5 test suite in one run (PRD 9.1, 9.4):   |
//| clock, indicators, risk, stop management (the 80 recorded        |
//| cases), licence signature, and engine parity on recorded bars.   |
//| Drag it onto any chart. It reads only files of                   |
//| MQL5/Files/NekeTest and calls no trading function.               |
//| Results: the Experts log and MQL5/Files/Neke/tests/results.csv   |
//| (read by tests/test_mql5_results.py).                            |
//+------------------------------------------------------------------+
#property copyright "Neketrader"
#property strict

#define NEKE_OWNER_BUILD   // the tests also check engine E6 of the owner build (PRD 16 B34)

#include "tests\TestClock.mqh"
#include "tests\TestIndicators.mqh"
#include "tests\TestRisk.mqh"
#include "tests\TestManage.mqh"
#include "tests\TestLicence.mqh"
#include "tests\TestParity.mqh"

void OnStart()
  {
   CNkTestKit kit;
   kit.Open(true);
   NkTestClock(kit);
   NkTestIndicators(kit);
   NkTestRisk(kit);
   NkTestManage(kit);
   NkTestLicence(kit);
   NkTestParity(kit);
   int failed = kit.Finish();
   Alert("Neke Test_All: ", (failed == 0 ? "ALL PASS" : IntegerToString(failed) + " FAILED"), " (see the Experts log)");
  }
