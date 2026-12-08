#ifndef CAVB_EXECUTION_ENGINE_MQH
#define CAVB_EXECUTION_ENGINE_MQH

#include <Trade\Trade.mqh>
#include "Config.mqh"
#include "Types.mqh"
#include "Logger.mqh"

class CAVBExecutionEngine
{
private:
   CTrade m_trade;
   double m_rolling_slippage_r;
   double m_rolling_commission_r;
   int m_slippage_samples;
   int m_commission_samples;
   double m_pending_risk_money;
   ulong m_position_ids[];
   double m_position_risk_money[];

   int PositionRiskIndex(const ulong position_id) const
   {
      for(int i = 0; i < ArraySize(m_position_ids); i++)
         if(m_position_ids[i] == position_id)
            return i;
      return -1;
   }

   void RegisterPositionRisk(const ulong position_id, const double risk_money)
   {
      if(position_id == 0 || risk_money <= 0.0)
         return;
      int index = PositionRiskIndex(position_id);
      if(index >= 0)
      {
         m_position_risk_money[index] = risk_money;
         return;
      }
      int size = ArraySize(m_position_ids);
      ArrayResize(m_position_ids, size + 1);
      ArrayResize(m_position_risk_money, size + 1);
      m_position_ids[size] = position_id;
      m_position_risk_money[size] = risk_money;
   }

   bool PartialRunnerEligible(const SignalResult &signal, const double volume) const
   {
      double min_volume = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
      bool grade_allowed = signal.learned_quality_grade != ""
         && StringFind("," + Partial_Runner_Allowed_Quality_Grades + ",", "," + signal.learned_quality_grade + ",") >= 0;
      bool strength_allowed = Partial_Runner_Allowed_Strength_Tiers == ""
         || (signal.learned_strength_tier != ""
            && StringFind("," + Partial_Runner_Allowed_Strength_Tiers + ",", "," + signal.learned_strength_tier + ",") >= 0);
      bool mode_allowed = !(Partial_Runner_Block_H9_Freq && StringFind(signal.trade_management_mode, "H9_FREQ") >= 0)
         && !(Partial_Runner_Block_H15_Late && StringFind(signal.trade_management_mode, "H15_LATE") >= 0);
      return Use_Partial_Runner && grade_allowed && strength_allowed && mode_allowed && min_volume > 0.0 && volume + 1e-8 >= min_volume * 2.0;
   }

   string BuildPositionComment(const SignalResult &signal, const bool partial_runner) const
   {
      string grade = signal.learned_quality_grade;
      if(grade == "A+")
         grade = "AP";
      else if(grade == "")
         grade = "NA";

      string strength = signal.learned_strength_tier;
      if(strength == "POWER")
         strength = "P";
      else if(strength == "QUALITY")
         strength = "Q";
      else if(strength == "BASE")
         strength = "B";
      else
         strength = "N";

      string continuation = "N";
      if(StringFind(signal.trade_management_mode, "_CONT_RUN") >= 0)
         continuation = "R";
      else if(StringFind(signal.trade_management_mode, "_CONT") >= 0)
         continuation = "C";

      string runner = partial_runner ? "PR" + IntegerToString((int)MathRound(signal.risk_reward_ratio * 100.0)) + "|" : "";
      string h15_expansion = StringFind(signal.trade_management_mode, "_H15X") >= 0 ? "X" : "";
      string model = "N";
      if(signal.entry_model == "TREND_PULLBACK_EXPANSION")
         model = "E";
      else if(signal.entry_model == "COMPRESSION_BREAKOUT")
         model = "B";
      else if(signal.entry_model == "COMPRESSION_RETEST")
         model = "R";
      else if(signal.entry_model == "LIQUIDITY_SWEEP_RECLAIM")
         model = "L";
      string trigger_hour = StringFormat("%02d", signal.trigger_hour);
      string comment = runner + "M" + model + "H" + trigger_hour + "Q" + grade + "S" + strength + "C" + continuation + h15_expansion + "|" + TradeComment;
      if(StringLen(comment) > 31)
         comment = StringSubstr(comment, 0, 31);

      return comment;
   }

public:
   void Init()
   {
      m_rolling_slippage_r = 0.0;
      m_rolling_commission_r = 0.0;
      m_slippage_samples = 0;
      m_commission_samples = 0;
      m_pending_risk_money = 0.0;
      ArrayResize(m_position_ids, 0);
      ArrayResize(m_position_risk_money, 0);
      m_trade.SetExpertMagicNumber((long)MagicNumber);
      m_trade.SetDeviationInPoints(Max_Deviation_Points);
      m_trade.SetAsyncMode(false);
   }

   double RollingSlippageR() const
   {
      return m_rolling_slippage_r;
   }

   int SlippageSamples() const
   {
      return m_slippage_samples;
   }

   double RollingCommissionR() const
   {
      return m_rolling_commission_r;
   }

   int CommissionSamples() const
   {
      return m_commission_samples;
   }

   void OnTradeTransaction(const MqlTradeTransaction &trans, CAVBLogger &logger)
   {
      if(trans.type != TRADE_TRANSACTION_DEAL_ADD || trans.deal == 0 || !HistoryDealSelect(trans.deal))
         return;
      if((ulong)HistoryDealGetInteger(trans.deal, DEAL_MAGIC) != MagicNumber
         || HistoryDealGetString(trans.deal, DEAL_SYMBOL) != _Symbol)
         return;

      ulong position_id = (ulong)HistoryDealGetInteger(trans.deal, DEAL_POSITION_ID);
      ENUM_DEAL_ENTRY entry_type = (ENUM_DEAL_ENTRY)HistoryDealGetInteger(trans.deal, DEAL_ENTRY);
      if((entry_type == DEAL_ENTRY_IN || entry_type == DEAL_ENTRY_INOUT) && m_pending_risk_money > 0.0)
         RegisterPositionRisk(position_id, m_pending_risk_money);
      int index = PositionRiskIndex(position_id);
      double risk_money = index >= 0 ? m_position_risk_money[index] : m_pending_risk_money;
      double commission = MathAbs(HistoryDealGetDouble(trans.deal, DEAL_COMMISSION));
      double fee = MathAbs(HistoryDealGetDouble(trans.deal, DEAL_FEE));
      double commission_r = risk_money > 0.0 ? (commission + fee) / risk_money : 0.0;
      if(commission_r > 0.0)
      {
         double alpha = MathMax(0.01, MathMin(1.0, Execution_Cost_Slippage_EWMA_Alpha));
         if(m_commission_samples <= 0)
            m_rolling_commission_r = commission_r;
         else
            m_rolling_commission_r = alpha * commission_r + (1.0 - alpha) * m_rolling_commission_r;
         m_commission_samples++;
      }
      logger.Event("INFO", "EXECUTION_DEAL_COST",
         "deal=" + IntegerToString((int)trans.deal)
         + ";position_id=" + IntegerToString((int)position_id)
         + ";entry_type=" + IntegerToString((int)entry_type)
         + ";commission=" + DoubleToString(commission, 2)
         + ";fee=" + DoubleToString(fee, 2)
         + ";risk_money=" + DoubleToString(risk_money, 2)
         + ";commission_r=" + DoubleToString(commission_r, 4)
         + ";rolling_commission_r=" + DoubleToString(m_rolling_commission_r, 4));
   }

   bool TradingEnabledForThisBuild(CAVBLogger &logger) const
   {
      if(!EnableTrading)
         return false;

      if(Demo_Only_Execution && AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO)
      {
         logger.Event("ERROR", "LIVE_EXECUTION_BLOCKED", "EnableTrading=true but account is not demo. Order sending blocked.");
         return false;
      }

      if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED))
      {
         logger.Event("WARN", "LIVE_EXECUTION_BLOCKED", "Terminal algo trading is disabled.");
         return false;
      }

      if(!MQLInfoInteger(MQL_TRADE_ALLOWED))
      {
         logger.Event("WARN", "LIVE_EXECUTION_BLOCKED", "EA trading permission is disabled for this chart/test.");
         return false;
      }

      return true;
   }

   bool HasOpenPosition() const
   {
      int total_positions = PositionsTotal();
      for(int i = 0; i < total_positions; i++)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket == 0)
            continue;

         if(!PositionSelectByTicket(ticket))
            continue;

         if(PositionGetString(POSITION_SYMBOL) == _Symbol && (ulong)PositionGetInteger(POSITION_MAGIC) == MagicNumber)
            return true;
      }

      return false;
   }

   bool Open(const SignalResult &signal, const RiskResult &risk, CAVBLogger &logger)
   {
      if(!signal.valid || !risk.valid)
         return false;

      if(Block_Live_When_Position_Open && HasOpenPosition())
      {
         logger.Event("INFO", "LIVE_SKIP_OPEN_POSITION", "Existing CAVB demo position is already active.");
         return false;
      }

      m_trade.SetExpertMagicNumber((long)MagicNumber);
      m_trade.SetDeviationInPoints(Max_Deviation_Points);

      bool partial_runner = PartialRunnerEligible(signal, risk.volume);
      string comment = BuildPositionComment(signal, partial_runner);
      double take_profit = risk.take_profit_price;
      if(partial_runner)
      {
         double base_rr = signal.risk_reward_ratio > 0.0 ? signal.risk_reward_ratio : risk.effective_rr;
         double runner_rr = Partial_Runner_Absolute_Target_R > 0.0
            ? Partial_Runner_Absolute_Target_R
            : MathMin(Partial_Runner_Max_RR, base_rr * Partial_Runner_Extended_RR_Multiplier);
         double distance = risk.stop_distance_price * runner_rr;
         take_profit = signal.direction == SIGNAL_LONG ? risk.entry_price + distance : risk.entry_price - distance;
         take_profit = NormalizeDouble(take_profit, (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS));
      }
      bool sent = false;
      m_pending_risk_money = risk.risk_money;
      if(signal.direction == SIGNAL_LONG)
         sent = m_trade.Buy(risk.volume, _Symbol, 0.0, risk.stop_price, take_profit, comment);
      else if(signal.direction == SIGNAL_SHORT)
         sent = m_trade.Sell(risk.volume, _Symbol, 0.0, risk.stop_price, take_profit, comment);

      string detail = "signal_id=" + signal.signal_id
         + ";direction=" + CAVB_DirectionToString(signal.direction)
         + ";volume=" + DoubleToString(risk.volume, 2)
         + ";sl=" + DoubleToString(risk.stop_price, (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS))
         + ";tp=" + DoubleToString(take_profit, (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS))
         + ";partial_runner=" + (partial_runner ? "1" : "0")
         + ";requested_price=" + DoubleToString(risk.entry_price, (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS))
         + ";fill_price=" + DoubleToString(m_trade.ResultPrice(), (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS))
         + ";slippage_points=" + DoubleToString(risk.stop_distance_points > 0.0
            ? MathAbs(m_trade.ResultPrice() - risk.entry_price) / SymbolInfoDouble(_Symbol, SYMBOL_POINT)
            : 0.0, 1)
         + ";slippage_r=" + DoubleToString(risk.stop_distance_price > 0.0
            ? MathAbs(m_trade.ResultPrice() - risk.entry_price) / risk.stop_distance_price
            : 0.0, 4)
         + ";retcode=" + IntegerToString((int)m_trade.ResultRetcode())
         + ";comment=" + m_trade.ResultRetcodeDescription();

      if(sent)
      {
         double realized_slippage_r = risk.stop_distance_price > 0.0
            ? MathAbs(m_trade.ResultPrice() - risk.entry_price) / risk.stop_distance_price
            : 0.0;
         double alpha = MathMax(0.01, MathMin(1.0, Execution_Cost_Slippage_EWMA_Alpha));
         if(m_slippage_samples <= 0)
            m_rolling_slippage_r = realized_slippage_r;
         else
            m_rolling_slippage_r = alpha * realized_slippage_r + (1.0 - alpha) * m_rolling_slippage_r;
         m_slippage_samples++;
         logger.Event("INFO", "LIVE_DEMO_ORDER_SENT", detail);
         return true;
      }

      logger.Event("ERROR", "LIVE_DEMO_ORDER_FAILED", detail);
      return false;
   }
};

#endif
