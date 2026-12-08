#ifndef CAVB_METRICS_MQH
#define CAVB_METRICS_MQH

double CAVB_ExpectancyR(const double win_rate, const double average_win_r, const double average_loss_r)
{
   return win_rate * average_win_r - (1.0 - win_rate) * MathAbs(average_loss_r);
}

int CAVB_FindMonthIndex(string &months[], const string month)
{
   for(int i = 0; i < ArraySize(months); i++)
      if(months[i] == month)
         return i;
   return -1;
}

void CAVB_WriteMT5MonthlyStats(const string trade_comment, const long magic_number)
{
   if(!MQLInfoInteger(MQL_TESTER) || !HistorySelect(0, TimeCurrent()))
      return;

   string months[];
   double net_profit[];
   double gross_profit[];
   double gross_loss[];
   int trades[];
   int wins[];
   int losses[];

   int total = HistoryDealsTotal();
   for(int i = 0; i < total; i++)
   {
      ulong ticket = HistoryDealGetTicket(i);
      if(ticket == 0)
         continue;
      if(HistoryDealGetString(ticket, DEAL_SYMBOL) != _Symbol)
         continue;
      if((long)HistoryDealGetInteger(ticket, DEAL_MAGIC) != magic_number)
         continue;

      ENUM_DEAL_ENTRY entry = (ENUM_DEAL_ENTRY)HistoryDealGetInteger(ticket, DEAL_ENTRY);
      if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_OUT_BY)
         continue;

      datetime deal_time = (datetime)HistoryDealGetInteger(ticket, DEAL_TIME);
      MqlDateTime parts;
      TimeToStruct(deal_time, parts);
      string month = IntegerToString(parts.year) + "-" + StringFormat("%02d", parts.mon);
      int index = CAVB_FindMonthIndex(months, month);
      if(index < 0)
      {
         index = ArraySize(months);
         ArrayResize(months, index + 1);
         ArrayResize(net_profit, index + 1);
         ArrayResize(gross_profit, index + 1);
         ArrayResize(gross_loss, index + 1);
         ArrayResize(trades, index + 1);
         ArrayResize(wins, index + 1);
         ArrayResize(losses, index + 1);
         months[index] = month;
         net_profit[index] = 0.0;
         gross_profit[index] = 0.0;
         gross_loss[index] = 0.0;
         trades[index] = 0;
         wins[index] = 0;
         losses[index] = 0;
      }

      double deal_net = HistoryDealGetDouble(ticket, DEAL_PROFIT)
         + HistoryDealGetDouble(ticket, DEAL_COMMISSION)
         + HistoryDealGetDouble(ticket, DEAL_SWAP)
         + HistoryDealGetDouble(ticket, DEAL_FEE);
      net_profit[index] += deal_net;
      trades[index]++;
      if(deal_net > 0.0)
      {
         wins[index]++;
         gross_profit[index] += deal_net;
      }
      else if(deal_net < 0.0)
      {
         losses[index]++;
         gross_loss[index] += deal_net;
      }
   }

   if(ArraySize(months) == 0)
      return;

   FolderCreate("Logs");
   string stamp = TimeToString(TimeCurrent(), TIME_DATE | TIME_MINUTES);
   StringReplace(stamp, ".", "-");
   StringReplace(stamp, ":", "-");
   StringReplace(stamp, " ", "_");
   string file_name = "Logs\\" + trade_comment + "_mt5_monthly_stats_" + stamp + "_" + IntegerToString((int)GetTickCount()) + ".csv";
   int handle = FileOpen(file_name, FILE_WRITE | FILE_CSV | FILE_ANSI, '\t');
   if(handle == INVALID_HANDLE)
      return;

   FileWrite(handle, "month", "opening_balance", "closing_balance", "net_profit", "return_on_opening_percent", "return_on_initial_percent", "trades", "wins", "losses", "winrate_percent", "gross_profit", "gross_loss", "profit_factor", "reached_10_percent");
   double initial_deposit = TesterStatistics(STAT_INITIAL_DEPOSIT);
   double balance = initial_deposit;
   for(int i = 0; i < ArraySize(months); i++)
   {
      double opening_balance = balance;
      balance += net_profit[i];
      double return_opening = opening_balance > 0.0 ? net_profit[i] / opening_balance * 100.0 : 0.0;
      double return_initial = initial_deposit > 0.0 ? net_profit[i] / initial_deposit * 100.0 : 0.0;
      double winrate = trades[i] > 0 ? (double)wins[i] / trades[i] * 100.0 : 0.0;
      double profit_factor = gross_loss[i] < 0.0 ? gross_profit[i] / MathAbs(gross_loss[i]) : 0.0;
      FileWrite(handle, months[i], opening_balance, balance, net_profit[i], return_opening, return_initial, trades[i], wins[i], losses[i], winrate, gross_profit[i], gross_loss[i], profit_factor, return_opening >= 10.0 ? 1 : 0);
   }
   FileClose(handle);
}

#endif
