//+------------------------------------------------------------------+
//| Notify.mqh: push notifications to the MT5 phone app and terminal |
//| alerts, each switchable (EA-FR-45). Nothing is sent in the       |
//| Strategy Tester (EA-NFR-4).                                      |
//+------------------------------------------------------------------+
#ifndef NEKE_NOTIFY_MQH
#define NEKE_NOTIFY_MQH

#include "Types.mqh"

class CNkNotify
  {
private:
   bool              m_push;
   bool              m_alert;
   bool              m_tester;
   string            m_last;
   uint              m_last_at;
   bool              m_push_warned;

public:
                     CNkNotify(void)
     {
      m_push = true;
      m_alert = true;
      m_tester = false;
      m_last = "";
      m_last_at = 0;
      m_push_warned = false;
     }

   void              Init(const bool push, const bool alert, const bool tester)
     {
      m_push = push;
      m_alert = alert;
      m_tester = tester;
     }

   //--- one message to the Experts log, and to the phone and the alert window when they are switched on
   void              Send(const string text)
     {
      Print(NK_PRODUCT, ": ", text);
      if(m_tester)
         return;
      //--- the same text twice within 5 seconds is sent once
      uint now = GetTickCount();
      if(text == m_last && now - m_last_at < 5000)
         return;
      m_last = text;
      m_last_at = now;
      if(m_alert)
         Alert(NK_PRODUCT, ": ", text);
      if(m_push)
        {
         if(!TerminalInfoInteger(TERMINAL_NOTIFICATIONS_ENABLED))
           {
            if(!m_push_warned)
               Print(NK_PRODUCT, ": push notifications are off in this terminal (Tools -> Options -> Notifications)");
            m_push_warned = true;
            return;
           }
         string msg = NK_PRODUCT + ": " + text;
         if(StringLen(msg) > 255)
            msg = StringSubstr(msg, 0, 252) + "...";
         ResetLastError();
         if(!SendNotification(msg))
            Print(NK_PRODUCT, ": push notification not sent (error ", GetLastError(), ")");
        }
     }

   //--- Experts log only (EA-NFR-6: nothing is silently skipped)
   void              Log(const string text) const
     {
      Print(NK_PRODUCT, ": ", text);
     }
  };

#endif // NEKE_NOTIFY_MQH
