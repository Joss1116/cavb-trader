#ifndef CAVB_POSITION_MANAGER_MQH
#define CAVB_POSITION_MANAGER_MQH

#include <Trade\Trade.mqh>
#include "Config.mqh"
#include "Types.mqh"
#include "TradeThesisEngine.mqh"

class CAVBPositionManager
{
private:
   CTrade m_trade;
   ulong m_tracked_tickets[];
   double m_initial_risks[];

   bool IsPartialRunner(const string comment) const
   {
      return StringFind(comment, "PR") == 0;
   }

   double PartialRunnerBaseRR(const string comment) const
   {
      if(!IsPartialRunner(comment))
         return 0.0;
      int separator = StringFind(comment, "|");
      if(separator <= 2)
         return 0.0;
      return (double)StringToInteger(StringSubstr(comment, 2, separator - 2)) / 100.0;
   }

   string PositionMetadata(const string comment) const
   {
      int start = 0;
      if(IsPartialRunner(comment))
      {
         int runner_separator = StringFind(comment, "|");
         if(runner_separator < 0)
            return "";
         start = runner_separator + 1;
      }

      int end = StringFind(comment, "|", start);
      if(end < 0)
         end = StringLen(comment);
      return StringSubstr(comment, start, end - start);
   }

   string PartialRunnerStateKey(const ulong ticket, const long open_time_msc) const
   {
      return "CAVB.PR." + (string)AccountInfoInteger(ACCOUNT_LOGIN) + "." + (string)ticket + "." + (string)open_time_msc;
   }

   double NormalizePartialVolume(const double requested, const double total) const
   {
      double min_volume = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
      double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
      if(min_volume <= 0.0 || step <= 0.0)
         return 0.0;
      double value = MathFloor(requested / step + 1e-8) * step;
      value = NormalizeDouble(value, 8);
      if(value < min_volume || total - value < min_volume - 1e-8)
         return 0.0;
      return value;
   }

   double ResolveInitialRisk(const ulong ticket, const double entry, const double sl)
   {
      for(int i = 0; i < ArraySize(m_tracked_tickets); i++)
         if(m_tracked_tickets[i] == ticket)
            return m_initial_risks[i];

      double initial_risk = MathAbs(entry - sl);
      if(initial_risk <= 0.0)
         return 0.0;

      int index = ArraySize(m_tracked_tickets);
      ArrayResize(m_tracked_tickets, index + 1);
      ArrayResize(m_initial_risks, index + 1);
      m_tracked_tickets[index] = ticket;
      m_initial_risks[index] = initial_risk;
      return initial_risk;
   }

   bool IsStrongRunner(const string comment) const
   {
      string metadata = PositionMetadata(comment);
      return StringFind(metadata, "QAP") >= 0
         || StringFind(metadata, "SP") >= 0
         || StringFind(metadata, "CR") >= 0;
   }

   bool ResolveLearnedProtection(const string comment, double &trigger_r, double &lock_r) const
   {
      trigger_r = Learned_Protect_Base_Trigger_R;
      lock_r = Learned_Protect_Base_Lock_R;

      string metadata = PositionMetadata(comment);
      bool continuation = StringFind(metadata, "CR") >= 0 || StringFind(metadata, "CC") >= 0;
      bool strong = StringFind(metadata, "QAP") >= 0 || StringFind(metadata, "SP") >= 0 || StringFind(metadata, "CR") >= 0;

      if(continuation)
      {
         trigger_r = Learned_Protect_Continuation_Trigger_R;
         lock_r = Learned_Protect_Continuation_Lock_R;
      }

      if(strong)
      {
         trigger_r = MathMax(trigger_r, Learned_Protect_Strong_Trigger_R);
         lock_r = MathMax(lock_r, Learned_Protect_Strong_Lock_R);
      }

      if(trigger_r <= 0.0 || lock_r < 0.0 || lock_r >= trigger_r)
         return false;

      return true;
   }

public:
   void ReevaluateThesis(const MarketSnapshot &snapshot)
   {
      if(!Use_Dynamic_Trade_Thesis || !snapshot.valid)
         return;

      int total_positions = PositionsTotal();
      for(int i = 0; i < total_positions; i++)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket == 0 || !PositionSelectByTicket(ticket))
            continue;
         if(PositionGetString(POSITION_SYMBOL) != _Symbol || (ulong)PositionGetInteger(POSITION_MAGIC) != MagicNumber)
            continue;

         ENUM_POSITION_TYPE type = (ENUM_POSITION_TYPE)PositionGetInteger(POSITION_TYPE);
         ENUM_SIGNAL_DIRECTION direction = type == POSITION_TYPE_BUY ? SIGNAL_LONG : SIGNAL_SHORT;
         datetime open_time = (datetime)PositionGetInteger(POSITION_TIME);
         int bars_held = iBarShift(_Symbol, Trigger_Timeframe, open_time, false);
         if(bars_held < Dynamic_Thesis_Min_Bars)
            continue;

         double entry = PositionGetDouble(POSITION_PRICE_OPEN);
         double sl = PositionGetDouble(POSITION_SL);
         double tp = PositionGetDouble(POSITION_TP);
         double initial_risk = ResolveInitialRisk(ticket, entry, sl);
         if(initial_risk <= 0.0)
            continue;
         double current_price = type == POSITION_TYPE_BUY ? snapshot.bid : snapshot.ask;
         double floating_r = type == POSITION_TYPE_BUY
            ? (current_price - entry) / initial_risk
            : (entry - current_price) / initial_risk;
         double thesis_score = CAVB_DynamicThesisScore(snapshot, direction);

         m_trade.SetExpertMagicNumber((long)MagicNumber);
         m_trade.SetDeviationInPoints(Max_Deviation_Points);
         if(Dynamic_Thesis_Allow_Close && thesis_score <= Dynamic_Thesis_Invalidate_Score && floating_r <= Dynamic_Thesis_Close_Max_R)
            m_trade.PositionClose(ticket);
         else if(thesis_score <= Dynamic_Thesis_Protect_Score && floating_r >= Dynamic_Thesis_Protect_Min_R)
         {
            double protected_sl = type == POSITION_TYPE_BUY
               ? entry + initial_risk * Dynamic_Thesis_Protect_Lock_R
               : entry - initial_risk * Dynamic_Thesis_Protect_Lock_R;
            if((type == POSITION_TYPE_BUY && protected_sl > sl) || (type == POSITION_TYPE_SELL && protected_sl < sl))
               m_trade.PositionModify(ticket, NormalizeDouble(protected_sl, (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS)), tp);
         }
      }
   }

   void Manage()
   {
      if(!Use_Entry_Model_Profit_Protection && !Use_Learned_Profit_Protection && !Use_Learned_Runner_Trailing && !Use_Partial_Runner)
         return;

      MqlTick tick;
      if(!SymbolInfoTick(_Symbol, tick))
         return;

      int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
      int total_positions = PositionsTotal();

      for(int i = 0; i < total_positions; i++)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket == 0)
            continue;

         if(!PositionSelectByTicket(ticket))
            continue;

         if(PositionGetString(POSITION_SYMBOL) != _Symbol)
            continue;

         if((ulong)PositionGetInteger(POSITION_MAGIC) != MagicNumber)
            continue;

         ENUM_POSITION_TYPE type = (ENUM_POSITION_TYPE)PositionGetInteger(POSITION_TYPE);
         double entry = PositionGetDouble(POSITION_PRICE_OPEN);
         double sl = PositionGetDouble(POSITION_SL);
         double tp = PositionGetDouble(POSITION_TP);
         double initial_risk = ResolveInitialRisk(ticket, entry, sl);
         if(entry <= 0.0 || sl <= 0.0 || initial_risk <= 0.0)
            continue;

         double current_price = type == POSITION_TYPE_BUY ? tick.bid : tick.ask;
         double floating_r = 0.0;
         if(type == POSITION_TYPE_BUY)
            floating_r = (current_price - entry) / initial_risk;
         else if(type == POSITION_TYPE_SELL)
            floating_r = (entry - current_price) / initial_risk;
         else
            continue;

         string comment = PositionGetString(POSITION_COMMENT);
         string metadata = PositionMetadata(comment);
         if(Use_Partial_Runner && IsPartialRunner(comment))
         {
            long open_time_msc = PositionGetInteger(POSITION_TIME_MSC);
            string state_key = PartialRunnerStateKey(ticket, open_time_msc);
            string mae_key = state_key + "_MAE";
            double adverse_r = MathMin(0.0, floating_r);
            if(!GlobalVariableCheck(mae_key) || adverse_r < GlobalVariableGet(mae_key))
               GlobalVariableSet(mae_key, adverse_r);
            bool partial_done = GlobalVariableCheck(state_key) && GlobalVariableGet(state_key) > 0.5;
            double base_rr = PartialRunnerBaseRR(comment);
            if(!partial_done && base_rr > 0.0 && floating_r >= base_rr)
            {
               datetime open_time = (datetime)PositionGetInteger(POSITION_TIME);
               int bars_to_base = iBarShift(_Symbol, Trigger_Timeframe, open_time, false);
               double mae_r = GlobalVariableCheck(mae_key) ? GlobalVariableGet(mae_key) : 0.0;
               bool post_entry_qualified = !Partial_Runner_Use_PostEntry_Qualification
                  || (bars_to_base <= Partial_Runner_Max_Bars_To_Base
                     && MathAbs(MathMin(0.0, mae_r)) <= Partial_Runner_Max_Adverse_R);
               if(!post_entry_qualified)
               {
                  m_trade.SetExpertMagicNumber((long)MagicNumber);
                  m_trade.SetDeviationInPoints(Max_Deviation_Points);
                  if(m_trade.PositionClose(ticket))
                  {
                     GlobalVariableDel(mae_key);
                     continue;
                  }
               }
               double total_volume = PositionGetDouble(POSITION_VOLUME);
               double partial_volume = NormalizePartialVolume(total_volume * Partial_Runner_Close_Percent / 100.0, total_volume);
               if(partial_volume > 0.0)
               {
                  m_trade.SetExpertMagicNumber((long)MagicNumber);
                  m_trade.SetDeviationInPoints(Max_Deviation_Points);
                  ENUM_ACCOUNT_MARGIN_MODE margin_mode = (ENUM_ACCOUNT_MARGIN_MODE)AccountInfoInteger(ACCOUNT_MARGIN_MODE);
                  bool reduced = false;
                  if(margin_mode == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
                     reduced = m_trade.PositionClosePartial(ticket, partial_volume);
                  else
                     reduced = type == POSITION_TYPE_BUY
                        ? m_trade.Sell(partial_volume, _Symbol, 0.0, 0.0, 0.0, "CAVB_PARTIAL")
                        : m_trade.Buy(partial_volume, _Symbol, 0.0, 0.0, 0.0, "CAVB_PARTIAL");
                  if(reduced)
                  {
                     GlobalVariableSet(state_key, 1.0);
                     GlobalVariableDel(mae_key);
                     double lock_r = Partial_Runner_Lock_R;
                     if(Partial_Runner_Use_Dynamic_Lock)
                        lock_r = MathMax(0.10, base_rr - Partial_Runner_Lock_Distance_From_Base_R);
                     double lock_sl = type == POSITION_TYPE_BUY
                        ? entry + initial_risk * lock_r
                        : entry - initial_risk * lock_r;
                     m_trade.PositionModify(ticket, NormalizeDouble(lock_sl, digits), tp);
                     continue;
                  }
               }
            }
         }

         double protected_sl = sl;
         if(Use_Entry_Model_Profit_Protection)
         {
            double model_trigger_r = 0.0;
            double model_lock_r = 0.0;
            if(StringFind(metadata, "ME") >= 0)
            {
               model_trigger_r = TPX_Protect_Trigger_R;
               model_lock_r = TPX_Protect_Lock_R;
               if(StringLen(TPX_Protect_Allowed_Hours) > 0)
               {
                  int hour_marker = StringFind(metadata, "H");
                  int signal_hour = hour_marker >= 0 ? (int)StringToInteger(StringSubstr(metadata, hour_marker + 1, 2)) : -1;
                  string allowed = "," + TPX_Protect_Allowed_Hours + ",";
                  StringReplace(allowed, " ", "");
                  if(signal_hour < 0 || StringFind(allowed, "," + IntegerToString(signal_hour) + ",") < 0)
                     model_trigger_r = 0.0;
               }
            }
            else if(StringFind(metadata, "MB") >= 0)
            {
               model_trigger_r = Compression_Protect_Trigger_R;
               model_lock_r = Compression_Protect_Lock_R;
            }
            else if(StringFind(metadata, "MR") >= 0)
            {
               model_trigger_r = Compression_Retest_Protect_Trigger_R;
               model_lock_r = Compression_Retest_Protect_Lock_R;
               int hour_marker = StringFind(metadata, "H");
               int signal_hour = hour_marker >= 0 ? (int)StringToInteger(StringSubstr(metadata, hour_marker + 1, 2)) : -1;
               if((Compression_Retest_Protect_Direction == SIGNAL_LONG && type != POSITION_TYPE_BUY)
                  || (Compression_Retest_Protect_Direction == SIGNAL_SHORT && type != POSITION_TYPE_SELL))
                  model_trigger_r = 0.0;
               if(StringLen(Compression_Retest_Protect_Allowed_Hours) > 0)
               {
                  string allowed = "," + Compression_Retest_Protect_Allowed_Hours + ",";
                  StringReplace(allowed, " ", "");
                  if(signal_hour < 0 || StringFind(allowed, "," + IntegerToString(signal_hour) + ",") < 0)
                     model_trigger_r = 0.0;
               }
            }
            else if(StringFind(metadata, "ML") >= 0)
            {
               model_trigger_r = Liquidity_Sweep_Reclaim_Protect_Trigger_R;
               model_lock_r = Liquidity_Sweep_Reclaim_Protect_Lock_R;
            }

            if(model_trigger_r > 0.0 && model_lock_r >= 0.0
               && model_lock_r < model_trigger_r && floating_r >= model_trigger_r)
            {
               double model_sl = type == POSITION_TYPE_BUY
                  ? entry + initial_risk * model_lock_r
                  : entry - initial_risk * model_lock_r;
               if((type == POSITION_TYPE_BUY && model_sl > protected_sl)
                  || (type == POSITION_TYPE_SELL && model_sl < protected_sl))
                  protected_sl = model_sl;
            }
         }

         if(Use_Learned_Profit_Protection)
         {
            double trigger_r = Learned_Protect_Base_Trigger_R;
            double lock_r = Learned_Protect_Base_Lock_R;
            bool protection_valid = ResolveLearnedProtection(comment, trigger_r, lock_r);
            if(Use_Hour15_Long_Expansion_Protection
               && type == POSITION_TYPE_BUY
               && StringFind(metadata, "X") >= 0)
            {
               trigger_r = Hour15_Long_Protect_Trigger_R;
               lock_r = Hour15_Long_Protect_Lock_R;
               protection_valid = trigger_r > 0.0 && lock_r >= 0.0 && lock_r < trigger_r;
            }
            if(protection_valid && floating_r >= trigger_r)
            {
               double static_sl = type == POSITION_TYPE_BUY
                  ? entry + initial_risk * lock_r
                  : entry - initial_risk * lock_r;
               if((type == POSITION_TYPE_BUY && static_sl > protected_sl)
                  || (type == POSITION_TYPE_SELL && static_sl < protected_sl))
                  protected_sl = static_sl;
            }
         }

         bool runner_allowed = !Learned_Runner_Only_Strong || IsStrongRunner(comment);
         if(Use_Learned_Runner_Trailing && runner_allowed
            && Learned_Runner_Trail_Start_R > 0.0
            && Learned_Runner_Trail_Distance_R > 0.0
            && floating_r >= Learned_Runner_Trail_Start_R)
         {
            double trail_lock_r = floating_r - Learned_Runner_Trail_Distance_R;
            double trail_sl = type == POSITION_TYPE_BUY
               ? entry + initial_risk * trail_lock_r
               : entry - initial_risk * trail_lock_r;
            if((type == POSITION_TYPE_BUY && trail_sl > protected_sl)
               || (type == POSITION_TYPE_SELL && trail_sl < protected_sl))
               protected_sl = trail_sl;
         }

         protected_sl = NormalizeDouble(protected_sl, digits);
         if((type == POSITION_TYPE_BUY && protected_sl <= sl)
            || (type == POSITION_TYPE_SELL && protected_sl >= sl))
            continue;

         m_trade.SetExpertMagicNumber((long)MagicNumber);
         m_trade.SetDeviationInPoints(Max_Deviation_Points);
         m_trade.PositionModify(ticket, protected_sl, tp);
      }
   }
};

#endif
