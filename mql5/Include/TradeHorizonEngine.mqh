#ifndef CAVB_TRADE_HORIZON_ENGINE_MQH
#define CAVB_TRADE_HORIZON_ENGINE_MQH

#include "Config.mqh"
#include "Types.mqh"
#include "Logger.mqh"

class CAVBTradeHorizonEngine
{
private:
   double HorizonScore(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      double score = 0.0;
      if(signal.learned_quality_grade == "A")
         score += 2.0;
      else if(signal.learned_quality_grade == "A+")
         score += 1.0;

      if(signal.learned_payoff_score >= 65.0)
         score += 2.0;
      else if(signal.learned_payoff_score >= 55.0)
         score += 1.0;

      if(signal.learned_context_score >= 65.0)
         score += 1.0;
      if(signal.learned_hostility_score <= 30.0)
         score += 1.0;
      if(signal.directional_di_separation >= 6.0)
         score += 1.0;

      double momentum = MathAbs(signal.trade_directional_momentum_atr);
      if(momentum >= 0.10 && momentum <= 1.00)
         score += 1.0;
      if(snapshot.breakout_efficiency >= 0.30)
         score += 1.0;
      if(snapshot.range_compression_ratio > 0.0 && snapshot.range_compression_ratio <= 1.75)
         score += 1.0;
      return score;
   }

public:
   void Apply(const MarketSnapshot &snapshot, SignalResult &signal, CAVBLogger &logger) const
   {
      if(!Use_Trade_Horizon_Engine || !signal.valid)
         return;

      double score = HorizonScore(snapshot, signal);
      string profile = "FAST";
      double risk_bias = 1.0;

      if(Horizon_Use_Continuous_Controller)
      {
         double denominator = MathMax(0.01, Horizon_Continuous_Max_Score - Horizon_Continuous_Min_Score);
         double weight = MathMax(0.0, MathMin(1.0, (score - Horizon_Continuous_Min_Score) / denominator));
         double bars_value = Horizon_Continuous_Min_Bars
            + weight * (Horizon_Continuous_Max_Bars - Horizon_Continuous_Min_Bars);
         double rr_value = Horizon_Continuous_Min_RR
            + weight * (Horizon_Continuous_Max_RR - Horizon_Continuous_Min_RR);
         risk_bias = Horizon_Continuous_Min_Risk_Bias
            + weight * (Horizon_Continuous_Max_Risk_Bias - Horizon_Continuous_Min_Risk_Bias);

         signal.max_bars_in_trade = MathMax(1, (int)MathRound(
            signal.max_bars_in_trade * (1.0 - weight) + bars_value * weight));
         if(Horizon_Continuous_Use_Relative_RR)
            signal.risk_reward_ratio = MathMax(0.20, signal.risk_reward_ratio * rr_value);
         else
            signal.risk_reward_ratio = rr_value;
         signal.min_progress_r = Horizon_Min_Progress_R * (0.50 + 0.50 * weight);
         profile = "DYNAMIC_" + DoubleToString(weight, 2);
      }

      else if(score >= Horizon_Extended_Min_Score)
      {
         profile = "EXTENDED";
         signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, Horizon_Extended_Max_Bars);
         signal.risk_reward_ratio = MathMax(signal.risk_reward_ratio, Horizon_Extended_RR_Floor);
         signal.min_progress_r = MathMax(signal.min_progress_r, Horizon_Min_Progress_R);
         risk_bias = Horizon_Extended_Risk_Bias;
      }
      else if(score >= Horizon_Intraday_Min_Score)
      {
         profile = "INTRADAY";
         signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, Horizon_Intraday_Max_Bars);
         signal.risk_reward_ratio = MathMax(signal.risk_reward_ratio, Horizon_Intraday_RR_Floor);
         signal.min_progress_r = MathMax(signal.min_progress_r, Horizon_Min_Progress_R);
         risk_bias = Horizon_Intraday_Risk_Bias;
      }

      signal.risk_multiplier *= risk_bias;
      if(Learned_Max_Risk_Multiplier > 0.0)
         signal.risk_multiplier = MathMin(signal.risk_multiplier, Learned_Max_Risk_Multiplier);
      signal.learned_exit_profile = "HORIZON_" + profile;

      logger.Event("INFO", "TRADE_HORIZON",
         "signal_id=" + signal.signal_id
         + ";profile=" + profile
         + ";score=" + DoubleToString(score, 2)
         + ";max_bars=" + IntegerToString(signal.max_bars_in_trade)
         + ";rr=" + DoubleToString(signal.risk_reward_ratio, 2)
         + ";risk_bias=" + DoubleToString(risk_bias, 2));
   }
};

#endif
