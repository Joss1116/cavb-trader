//+------------------------------------------------------------------+
//|  WebhookNotifier.mqh — CAVB v3 · Trading Signal Webhook         |
//|  Sends a validated CAVB signal+risk payload to the FastAPI       |
//|  signal service running at CAVB_WEBHOOK_URL via HTTP POST.       |
//|                                                                  |
//|  SETUP (MetaTrader 5 → Tools → Options → Expert Advisors):      |
//|    Allow WebRequest for listed URLs:                             |
//|      http://13.140.40.139:8000                                   |
//+------------------------------------------------------------------+
#ifndef CAVB_WEBHOOK_NOTIFIER_MQH
#define CAVB_WEBHOOK_NOTIFIER_MQH

#include <CAVB\Types.mqh>

//--- Configuration — edit these two lines to point at your server
#define CAVB_WEBHOOK_URL     "http://13.140.40.139:8000/signal"
#define CAVB_WEBHOOK_API_KEY "VavyustMNl2noiGOqKXGzV2Ci5hO_IennnN6UvSJ1Qg"
#define CAVB_WEBHOOK_TIMEOUT 5000   // ms

//+------------------------------------------------------------------+
//| Escape a string for embedding inside a JSON value                |
//+------------------------------------------------------------------+
string _WHK_JsonEscape(const string s)
{
   string r = s;
   StringReplace(r, "\\", "\\\\");
   StringReplace(r, "\"", "\\\"");
   StringReplace(r, "\n", "\\n");
   StringReplace(r, "\r", "\\r");
   StringReplace(r, "\t", "\\t");
   return r;
}

//+------------------------------------------------------------------+
//| Build the JSON body expected by POST /signal                     |
//+------------------------------------------------------------------+
string _WHK_BuildJson(const SignalResult &signal,
                      const RiskResult   &risk,
                      const MarketSnapshot &snap)
{
   string action = (signal.direction == SIGNAL_LONG) ? "BUY" : "SELL";
   int    digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);

   string body = "{";
   body += "\"symbol\":\""   + _WHK_JsonEscape(_Symbol)                           + "\",";
   body += "\"action\":\""   + action                                              + "\",";
   body += "\"price\":"      + DoubleToString(risk.entry_price,      digits)       + ",";
   body += "\"sl\":"         + DoubleToString(risk.stop_price,       digits)       + ",";
   body += "\"tp\":"         + DoubleToString(risk.take_profit_price, digits)      + ",";
   body += "\"lot\":"        + DoubleToString(risk.volume,           2)            + ",";
   body += "\"magic\":"      + IntegerToString(MagicNumber)                        + ",";
   body += "\"comment\":\""  + _WHK_JsonEscape(signal.signal_id
                                + "|" + signal.entry_model
                                + "|rr=" + DoubleToString(risk.effective_rr, 2))   + "\",";
   body += "\"risk_money\":" + DoubleToString(risk.risk_money,       2)            + ",";
   body += "\"quality\":"    + DoubleToString(signal.setup_quality_score, 4)       + ",";
   body += "\"bar_time\":"   + IntegerToString((long)snap.time);
   body += "}";
   return body;
}

//+------------------------------------------------------------------+
//| Send signal to the webhook endpoint.                             |
//| Returns true on HTTP 200/201, false on any error.                |
//+------------------------------------------------------------------+
bool CAVB_SendWebhook(const SignalResult   &signal,
                      const RiskResult     &risk,
                      const MarketSnapshot &snap)
{
   //--- Skip in Strategy Tester — WebRequest is not supported there
   if(MQLInfoInteger(MQL_TESTER))
      return false;

   string json   = _WHK_BuildJson(signal, risk, snap);
   string hdrs   = "Content-Type: application/json\r\n"
                 + "x-api-key: " + CAVB_WEBHOOK_API_KEY + "\r\n";

   char   body[];
   char   resp[];
   string resp_hdrs;

   //--- Convert JSON string to byte array (UTF-8)
   StringToCharArray(json, body, 0, StringLen(json));

   int http_code = WebRequest("POST",
                              CAVB_WEBHOOK_URL,
                              hdrs,
                              CAVB_WEBHOOK_TIMEOUT,
                              body,
                              resp,
                              resp_hdrs);

   if(http_code == 200 || http_code == 201)
   {
      string resp_str = CharArrayToString(resp);
      Print("CAVB_WHK: OK (", http_code, ") signal_id=", signal.signal_id,
            " payload_bytes=", ArraySize(body),
            " response=", StringSubstr(resp_str, 0, 120));
      return true;
   }

   // http_code == -1 means WebRequest itself failed (URL not whitelisted, timeout, etc.)
   int err = GetLastError();
   Print("CAVB_WHK: FAILED http=", http_code, " err=", err,
         " (check MT5 Options → Expert Advisors → Allow WebRequest for ", CAVB_WEBHOOK_URL, ")");
   return false;
}

#endif // CAVB_WEBHOOK_NOTIFIER_MQH
