#ifndef CAVB_RISK_ENGINE_MQH
#define CAVB_RISK_ENGINE_MQH

#include "Config.mqh"
#include "Utils.mqh"

class CAVBRiskEngine
{
public:
   RiskResult CalculatePreview(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      RiskResult risk;
      ZeroMemory(risk);
      risk.valid = false;
      if(!snapshot.valid || !signal.valid)
      {
         risk.rejection_reason = "NO_VALID_SIGNAL";
         return risk;
      }

      double entry = signal.direction == SIGNAL_LONG ? snapshot.ask : snapshot.bid;
      double effective_sl_buffer = signal.sl_buffer_atr > 0.0 ? signal.sl_buffer_atr : SL_Buffer_ATR;
      double stop = signal.direction == SIGNAL_LONG ? signal.signal_low - snapshot.atr_trigger * effective_sl_buffer : signal.signal_high + snapshot.atr_trigger * effective_sl_buffer;
      double stop_distance = MathAbs(entry - stop);
      if(stop_distance <= 0.0)
      {
         risk.rejection_reason = "ZERO_STOP_DISTANCE";
         return risk;
      }

      double spread_multiple = snapshot.spread > 0.0 ? stop_distance / snapshot.spread : 999.0;
      if(spread_multiple < Min_SL_Spread_Multiple)
      {
         risk.rejection_reason = "SL_TOO_SMALL_VS_SPREAD";
         return risk;
      }
      if(Min_SL_ATR > 0.0 && stop_distance < snapshot.atr_trigger * Min_SL_ATR)
      {
         risk.rejection_reason = "SL_TOO_SMALL";
         return risk;
      }
      if(Max_SL_ATR > 0.0 && stop_distance > snapshot.atr_trigger * Max_SL_ATR)
      {
         risk.rejection_reason = "SL_TOO_LARGE";
         return risk;
      }

      double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
      if(Emergency_Max_SL_Points > 0 && point > 0.0 && stop_distance / point > Emergency_Max_SL_Points)
      {
         risk.rejection_reason = "EMERGENCY_MAX_SL";
         return risk;
      }

      double capital = Risk_Use_Equity ? AccountInfoDouble(ACCOUNT_EQUITY) : AccountInfoDouble(ACCOUNT_BALANCE);
      double signal_risk_multiplier = signal.risk_multiplier > 0.0 ? signal.risk_multiplier : 1.0;
      double risk_money = capital * MathMin(Risk_Percent * signal_risk_multiplier, Max_Risk_Percent) / 100.0;
      double effective_rr = signal.risk_reward_ratio > 0.0 ? signal.risk_reward_ratio : Risk_Reward_Ratio;
      double loss_per_lot = 0.0;
      if(!OrderCalcProfit(signal.direction == SIGNAL_LONG ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, 1.0, entry, stop, loss_per_lot))
      {
         risk.rejection_reason = "ORDER_CALC_PROFIT_FAILED";
         return risk;
      }

      loss_per_lot = MathAbs(loss_per_lot);
      if(loss_per_lot <= 0.0)
      {
         risk.rejection_reason = "LOSS_PER_LOT_ZERO";
         return risk;
      }

      double requested_volume = risk_money / loss_per_lot;
      bool min_profit_sizing_applied = false;
      double min_profit_risk_cap = capital * MinProfit_Max_Risk_Percent / 100.0;
      bool min_profit_quality_pass = !MinProfit_Require_Quality_Grade
         || (signal.learned_quality_grade != "" && StringFind("," + MinProfit_Allowed_Quality_Grades + ",", "," + signal.learned_quality_grade + ",") >= 0);
      if(Use_Min_Expected_Profit_Sizing && min_profit_quality_pass && Min_Expected_Profit_Money > 0.0 && effective_rr > 0.0 && MinProfit_Max_Risk_Percent > 0.0)
      {
         double required_risk_money = Min_Expected_Profit_Money / effective_rr;
         if(required_risk_money > risk_money && required_risk_money <= min_profit_risk_cap)
         {
            requested_volume = required_risk_money / loss_per_lot;
            min_profit_sizing_applied = true;
         }
         else if(required_risk_money > min_profit_risk_cap && Reject_If_Min_Profit_Unreachable)
         {
            risk.rejection_reason = "MIN_EXPECTED_PROFIT_RISK_CAP";
            return risk;
         }
      }

      double volume = min_profit_sizing_applied
         ? CAVB_NormalizeVolumeUp(_Symbol, requested_volume)
         : CAVB_NormalizeVolume(_Symbol, requested_volume);
      if(volume <= 0.0)
      {
         risk.rejection_reason = "VOLUME_ZERO";
         return risk;
      }

      double tp = signal.direction == SIGNAL_LONG ? entry + stop_distance * effective_rr : entry - stop_distance * effective_rr;
      double actual_loss = 0.0;
      double actual_profit = 0.0;
      if(!OrderCalcProfit(signal.direction == SIGNAL_LONG ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, volume, entry, stop, actual_loss)
         || !OrderCalcProfit(signal.direction == SIGNAL_LONG ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, volume, entry, tp, actual_profit))
      {
         risk.rejection_reason = "ORDER_CALC_ACTUAL_FAILED";
         return risk;
      }

      actual_loss = MathAbs(actual_loss);
      actual_profit = MathAbs(actual_profit);
      if(min_profit_sizing_applied && actual_loss > min_profit_risk_cap + 0.01)
      {
         volume = CAVB_NormalizeVolume(_Symbol, risk_money / loss_per_lot);
         if(volume <= 0.0
            || !OrderCalcProfit(signal.direction == SIGNAL_LONG ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, volume, entry, stop, actual_loss)
            || !OrderCalcProfit(signal.direction == SIGNAL_LONG ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, volume, entry, tp, actual_profit))
         {
            risk.rejection_reason = "MIN_PROFIT_FALLBACK_FAILED";
            return risk;
         }
         actual_loss = MathAbs(actual_loss);
         actual_profit = MathAbs(actual_profit);
      }

      if(Use_Min_Expected_Profit_Sizing && min_profit_quality_pass && Reject_If_Min_Profit_Unreachable && actual_profit + 0.01 < Min_Expected_Profit_Money)
      {
         risk.rejection_reason = "MIN_EXPECTED_PROFIT_UNREACHABLE";
         return risk;
      }

      risk.valid = true;
      risk.entry_price = CAVB_NormalizePrice(_Symbol, entry);
      risk.stop_price = CAVB_NormalizePrice(_Symbol, stop);
      risk.take_profit_price = CAVB_NormalizePrice(_Symbol, tp);
      risk.stop_distance_price = stop_distance;
      risk.stop_distance_points = point > 0.0 ? stop_distance / point : 0.0;
      risk.risk_money = actual_loss;
      risk.volume = volume;
      risk.expected_loss = actual_loss;
      risk.expected_profit = actual_profit;
      risk.effective_rr = effective_rr;
      risk.effective_sl_buffer_atr = effective_sl_buffer;
      risk.rejection_reason = "";
      return risk;
   }
};

#endif




