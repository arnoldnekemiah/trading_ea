//+------------------------------------------------------------------+
//| TestKit.mqh: a small test runner for the MQL5 unit tests         |
//| (PRD 9.4). Results go to the Experts log and to                  |
//| MQL5/Files/Neke/tests/results.csv, which the Python tests read   |
//| (tests/test_mql5_results.py).                                    |
//|   suite,case,result,detail   one row per failed check (first 40  |
//|                              of a suite) and one "summary" row   |
//|                              per suite                           |
//+------------------------------------------------------------------+
#ifndef NEKE_TEST_KIT_MQH
#define NEKE_TEST_KIT_MQH

#include <Neke\Types.mqh>

#define NK_TEST_DIR "Neke\\tests\\"

class CNkTestKit
  {
private:
   int               m_handle;
   string            m_suite;
   int               m_suite_passed;
   int               m_suite_failed;
   int               m_total_passed;
   int               m_total_failed;
   int               m_suites_failed;

   void              Row(const string name, const string result, const string detail)
     {
      if(m_handle == INVALID_HANDLE)
         return;
      FileWriteString(m_handle, m_suite + "," + NkCsv(name) + "," + result + "," + NkCsv(detail) + "\r\n");
     }

public:
                     CNkTestKit(void)
     {
      m_handle = INVALID_HANDLE;
      m_suite = "";
      m_suite_passed = 0;
      m_suite_failed = 0;
      m_total_passed = 0;
      m_total_failed = 0;
      m_suites_failed = 0;
     }

   //--- `fresh`: start a new results file (Test_All); otherwise the suite's rows are appended
   bool              Open(const bool fresh)
     {
      string name = NK_TEST_DIR + "results.csv";
      int flags = FILE_READ | FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_SHARE_READ;
      if(fresh)
         FileDelete(name);
      m_handle = FileOpen(name, flags);
      if(m_handle == INVALID_HANDLE)
        {
         Print("Neke tests: cannot write ", name, " (error ", GetLastError(), ")");
         return(false);
        }
      if(FileSize(m_handle) == 0)
         FileWriteString(m_handle, "suite,case,result,detail\r\n");
      FileSeek(m_handle, 0, SEEK_END);
      return(true);
     }

   void              Begin(const string suite)
     {
      m_suite = suite;
      m_suite_passed = 0;
      m_suite_failed = 0;
     }

   void              Check(const bool ok, const string name, const string detail = "")
     {
      if(ok)
        {
         m_suite_passed++;
         return;
        }
      m_suite_failed++;
      if(m_suite_failed <= 40)
        {
         Row(name, "FAIL", detail);
         Print("Neke tests: FAIL ", m_suite, " / ", name, (StringLen(detail) > 0 ? ": " + detail : ""));
        }
     }

   void              Near(const double got, const double want, const double tolerance, const string name)
     {
      bool ok;
      if(NkIsNA(want))
         ok = NkIsNA(got);
      else
         ok = (!NkIsNA(got) && MathAbs(got - want) <= tolerance);
      Check(ok, name, StringFormat("got %s, want %s", (NkIsNA(got) ? "NA" : DoubleToString(got, 10)),
                                   (NkIsNA(want) ? "NA" : DoubleToString(want, 10))));
     }

   //--- within `relative` of the wanted value (PRD 9.1: 1e-6 relative after warm-up)
   void              NearRel(const double got, const double want, const double relative, const string name)
     {
      if(NkIsNA(want))
        {
         Near(got, want, 0.0, name);
         return;
        }
      Near(got, want, relative * MathMax(1.0, MathAbs(want)), name);
     }

   void              EqualL(const long got, const long want, const string name)
     {
      Check(got == want, name, StringFormat("got %I64d, want %I64d", got, want));
     }

   void              EqualS(const string got, const string want, const string name)
     {
      Check(got == want, name, "got '" + got + "', want '" + want + "'");
     }

   void              Contains(const string text, const string part, const string name)
     {
      Check(StringLen(part) == 0 || StringFind(text, part) >= 0, name, "'" + text + "' does not contain '" + part + "'");
     }

   void              End(void)
     {
      Row("summary", (m_suite_failed == 0 ? "PASS" : "FAIL"),
          StringFormat("%d passed; %d failed", m_suite_passed, m_suite_failed));
      Print("Neke tests: ", m_suite, ": ", m_suite_passed, " passed, ", m_suite_failed, " failed",
            (m_suite_failed == 0 ? "  PASS" : "  FAIL"));
      m_total_passed += m_suite_passed;
      m_total_failed += m_suite_failed;
      if(m_suite_failed > 0)
         m_suites_failed++;
      if(m_handle != INVALID_HANDLE)
         FileFlush(m_handle);
     }

   int               Finish(void)
     {
      Print("Neke tests: TOTAL ", m_total_passed, " passed, ", m_total_failed, " failed",
            (m_total_failed == 0 ? "  ALL PASS" : "  FAILURES"));
      if(m_handle != INVALID_HANDLE)
        {
         m_suite = "all";
         Row("total", (m_total_failed == 0 ? "PASS" : "FAIL"),
             StringFormat("%d passed; %d failed; EA %s", m_total_passed, m_total_failed, NK_VERSION));
         FileClose(m_handle);
         m_handle = INVALID_HANDLE;
        }
      return(m_total_failed);
     }
  };

#endif // NEKE_TEST_KIT_MQH
