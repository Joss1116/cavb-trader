#ifndef CAVB_SIGNAL_ENGINE_MQH
#define CAVB_SIGNAL_ENGINE_MQH

#include "Config.mqh"
#include "Utils.mqh"

class CAVBSignalEngine
{
private:
   void ResetSignal(SignalResult &signal) const
   {
      ZeroMemory(signal);
      signal.valid = false;
      signal.direction = SIGNAL_NONE;
      signal.block_reason = BLOCK_NONE;
      signal.signal_id = "";
      signal.context_profile = "";
      signal.regime_label = "";
      signal.risk_reward_ratio = 0.0;
      signal.max_bars_in_trade = 0;
      signal.min_progress_r = 0.0;
      signal.risk_multiplier = 1.0;
      signal.learned_strength_score = 0.0;
      signal.learned_strength_tier = "";
      signal.learned_context_score = 0.0;
      signal.learned_context_tier = "";
      signal.learned_hostility_score = 0.0;
      signal.learned_hostility_tier = "";
      signal.learned_conviction_score = 0.0;
      signal.learned_conviction_tier = "";
      signal.learned_payoff_score = 0.0;
      signal.learned_quality_grade = "";
      signal.learned_exit_profile = "";
      signal.robust_quality_score = 0.0;
      signal.robust_quality_tier = "";
   }

   void ApplyRobustQualityScore(SignalResult &signal) const
   {
      double score = 40.0;
      if(signal.learned_context_tier == "FAVORABLE")
         score += 20.0;
      else if(signal.learned_context_tier == "NEUTRAL")
         score += 5.0;

      if(signal.learned_hostility_tier == "CLEAR")
         score += 20.0;
      else if(signal.learned_hostility_tier == "CAUTION")
         score += 5.0;
      else if(signal.learned_hostility_tier == "HOSTILE" || signal.learned_hostility_tier == "EXTREME")
         score -= 15.0;

      if(signal.learned_strength_tier == "QUALITY")
         score += 15.0;
      else if(signal.learned_strength_tier == "BASE")
         score += 5.0;
      else if(signal.learned_strength_tier == "POWER")
         score += 2.0;

      if(signal.entry_model == "TREND_PULLBACK")
         score += 5.0;

      signal.robust_quality_score = MathMax(0.0, MathMin(100.0, score));
      if(signal.robust_quality_score >= 85.0)
         signal.robust_quality_tier = "Q4";
      else if(signal.robust_quality_score >= 70.0)
         signal.robust_quality_tier = "Q3";
      else if(signal.robust_quality_score >= 55.0)
         signal.robust_quality_tier = "Q2";
      else
         signal.robust_quality_tier = "Q1";
   }

   bool BreakoutLongPass(const MarketSnapshot &snapshot) const
   {
      double buffer = snapshot.atr_trigger * Breakout_Buffer_ATR;
      if(Require_Close_Breakout)
         return snapshot.trigger_close > snapshot.breakout_high + buffer;

      return snapshot.trigger_high > snapshot.breakout_high + buffer;
   }

   bool BreakoutShortPass(const MarketSnapshot &snapshot) const
   {
      double buffer = snapshot.atr_trigger * Breakout_Buffer_ATR;
      if(Require_Close_Breakout)
         return snapshot.trigger_close < snapshot.breakout_low - buffer;

      return snapshot.trigger_low < snapshot.breakout_low - buffer;
   }

   bool LongGeometryPass(const MarketSnapshot &snapshot, ENUM_BLOCK_REASON &reason) const
   {
      if(Use_Trigger_EMA_Alignment && snapshot.trigger_close < snapshot.ema_trigger)
      {
         reason = BLOCK_CANDLE_GEOMETRY;
         return false;
      }

      if(snapshot.close_location < Min_Long_Close_Location || snapshot.lower_wick_ratio > Max_Opposite_Wick_Ratio)
      {
         reason = BLOCK_CANDLE_GEOMETRY;
         return false;
      }

      return true;
   }

   bool ShortGeometryPass(const MarketSnapshot &snapshot, ENUM_BLOCK_REASON &reason) const
   {
      if(Use_Trigger_EMA_Alignment && snapshot.trigger_close > snapshot.ema_trigger)
      {
         reason = BLOCK_CANDLE_GEOMETRY;
         return false;
      }

      if(snapshot.close_location > Max_Short_Close_Location || snapshot.upper_wick_ratio > Max_Opposite_Wick_Ratio)
      {
         reason = BLOCK_CANDLE_GEOMETRY;
         return false;
      }

      return true;
   }

   bool HourListed(const string list, const int hour) const
   {
      if(StringLen(list) <= 0)
         return false;

      string normalized = "," + list + ",";
      StringReplace(normalized, " ", "");
      return StringFind(normalized, "," + IntegerToString(hour) + ",") >= 0;
   }

   bool ModeStartsWith(const string mode, const string prefix) const
   {
      if(Use_Learned_Mode_Suffix_Base_Risk_Matching)
         return StringFind(mode, prefix) == 0;

      return mode == prefix;
   }

   bool ModeMatchesEdgeBias(const string mode, const string prefix) const
   {
      if(Use_Learned_Edge_Bias_LH_Suffix_Matching)
         return StringFind(mode, prefix) == 0;

      return ModeStartsWith(mode, prefix);
   }

   bool ModeHasBase(const string mode, const string prefix) const
   {
      return StringFind(mode, prefix) == 0;
   }

   double SmoothStep(const double value, const double start, const double full) const
   {
      if(full <= start)
         return value >= full ? 1.0 : 0.0;

      return MathMax(0.0, MathMin(1.0, (value - start) / (full - start)));
   }

   bool NeutralHourAllowed(const int hour) const
   {
      if(StringLen(Neutral_Allowed_Hours) > 0 && !HourListed(Neutral_Allowed_Hours, hour))
         return false;

      if(StringLen(Neutral_Blocked_Hours) > 0 && HourListed(Neutral_Blocked_Hours, hour))
         return false;

      return true;
   }

   bool DailyHourAllowed(const int hour) const
   {
      if(StringLen(Daily_Allowed_Hours) > 0 && !HourListed(Daily_Allowed_Hours, hour))
         return false;

      if(StringLen(Daily_Blocked_Hours) > 0 && HourListed(Daily_Blocked_Hours, hour))
         return false;

      return true;
   }
   double TradeDirectionalMomentum(const MarketSnapshot &snapshot, const ENUM_SIGNAL_DIRECTION direction) const
   {
      if(direction == SIGNAL_LONG)
         return snapshot.two_bar_momentum_atr;
      if(direction == SIGNAL_SHORT)
         return -snapshot.two_bar_momentum_atr;
      return 0.0;
   }

   double SetupQualityScore(const MarketSnapshot &snapshot, const ENUM_SIGNAL_DIRECTION direction) const
   {
      double directional_momentum = TradeDirectionalMomentum(snapshot, direction);
      double controlled_volume = MathMin(snapshot.tick_volume_ratio, 2.0) * 0.25;
      double extension_penalty = MathMax(0.0, snapshot.extension_atr - 2.0) * 0.25;
      double macro_extension_penalty = MathAbs(snapshot.macro_ema_distance_atr) * 0.03;
      return snapshot.impulse_score + directional_momentum + snapshot.breakout_efficiency + controlled_volume - extension_penalty - macro_extension_penalty;
   }

   double DirectionalDISeparation(const MarketSnapshot &snapshot, const ENUM_SIGNAL_DIRECTION direction) const
   {
      if(direction == SIGNAL_LONG)
         return snapshot.plus_di_trigger - snapshot.minus_di_trigger;
      if(direction == SIGNAL_SHORT)
         return snapshot.minus_di_trigger - snapshot.plus_di_trigger;
      return 0.0;
   }

   double DirectionalRSIBias(const MarketSnapshot &snapshot, const ENUM_SIGNAL_DIRECTION direction) const
   {
      if(direction == SIGNAL_LONG)
         return (snapshot.rsi_trigger - 50.0) / 50.0;
      if(direction == SIGNAL_SHORT)
         return (50.0 - snapshot.rsi_trigger) / 50.0;
      return 0.0;
   }

   double FlowContextScore(const MarketSnapshot &snapshot, const ENUM_SIGNAL_DIRECTION direction, const double setup_quality_score) const
   {
      double di_component = DirectionalDISeparation(snapshot, direction) / 25.0;
      double rsi_component = DirectionalRSIBias(snapshot, direction);
      double adx_component = snapshot.adx_trigger / 25.0;
      double extension_penalty = MathMax(0.0, snapshot.extension_atr - 1.50) * 0.20;
      return setup_quality_score + adx_component + di_component + rsi_component - extension_penalty;
   }


   double DirectionalEMA200Distance(const MarketSnapshot &snapshot, const ENUM_SIGNAL_DIRECTION direction) const
   {
      if(direction == SIGNAL_LONG)
         return snapshot.ema200_distance_atr;
      if(direction == SIGNAL_SHORT)
         return -snapshot.ema200_distance_atr;
      return 0.0;
   }
   double DirectionalMACDHistogram(const MarketSnapshot &snapshot, const ENUM_SIGNAL_DIRECTION direction) const
   {
      if(direction == SIGNAL_LONG)
         return snapshot.macd_histogram;
      if(direction == SIGNAL_SHORT)
         return -snapshot.macd_histogram;
      return 0.0;
   }

   double DirectionalMACDSlope(const MarketSnapshot &snapshot, const ENUM_SIGNAL_DIRECTION direction) const
   {
      if(direction == SIGNAL_LONG)
         return snapshot.macd_histogram_slope;
      if(direction == SIGNAL_SHORT)
         return -snapshot.macd_histogram_slope;
      return 0.0;
   }

   bool LearnedStrongContext(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      return snapshot.adx_trigger >= Learned_Strong_ADX
         && signal.directional_di_separation >= Learned_Strong_DI
         && DirectionalMACDHistogram(snapshot, signal.direction) >= 0.0;
   }

   double LearnedPersistentContextScore(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      double score = 50.0;
      double abs_macro_distance = MathAbs(snapshot.macro_ema_distance_atr);
      double directional_ema200 = DirectionalEMA200Distance(snapshot, signal.direction);
      double macd_hist = DirectionalMACDHistogram(snapshot, signal.direction);
      double macd_slope = DirectionalMACDSlope(snapshot, signal.direction);

      if(snapshot.adx_trigger >= 20.0 && snapshot.adx_trigger <= 32.0)
         score += 12.0;
      else if(snapshot.adx_trigger < 18.0)
         score -= 12.0;
      else if(snapshot.adx_trigger > 38.0)
         score -= 10.0;

      if(snapshot.tick_volume_ratio >= 0.75 && snapshot.tick_volume_ratio <= 1.90)
         score += 12.0;
      else if(snapshot.tick_volume_ratio < 0.55)
         score -= 12.0;
      else if(snapshot.tick_volume_ratio > 2.30)
         score -= 10.0;

      if(directional_ema200 >= -0.20 && directional_ema200 <= 1.75)
         score += 10.0;
      else if(directional_ema200 < -0.50)
         score -= 14.0;
      else if(directional_ema200 > 3.50)
         score -= 8.0;

      if(abs_macro_distance <= 3.25)
         score += 6.0;
      else if(abs_macro_distance > 5.00)
         score -= 8.0;

      if(signal.directional_di_separation >= 6.0)
         score += 8.0;
      else if(signal.directional_di_separation < 0.0)
         score -= 12.0;

      if(macd_hist >= 0.0)
         score += 5.0;
      else
         score -= 6.0;

      if(macd_slope >= 0.0)
         score += 3.0;

      if(snapshot.trigger_hour == 15 && snapshot.trigger_minute < 30)
         score += 8.0;
      else if(snapshot.trigger_hour == 16 || (snapshot.trigger_hour == 15 && snapshot.trigger_minute >= 30))
         score -= 10.0;

      if(snapshot.impulse_score > 1.60)
         score -= 6.0;
      if(snapshot.range_compression_ratio > 1.60)
         score -= 5.0;

      if(Use_Learned_MultiDay_Context)
      {
         double directional_daily = signal.direction == SIGNAL_LONG ? snapshot.daily_return_atr : -snapshot.daily_return_atr;
         double directional_weekly = signal.direction == SIGNAL_LONG ? snapshot.weekly_return_atr : -snapshot.weekly_return_atr;

         if(directional_daily <= Learned_MultiDay_Hostile_Direction_ATR)
            score -= 14.0;
         else if(directional_daily >= Learned_MultiDay_Favorable_Direction_ATR)
            score += 10.0;

         if(directional_weekly <= Learned_MultiDay_Hostile_Direction_ATR)
            score -= 8.0;
         else if(directional_weekly >= Learned_MultiDay_Favorable_Direction_ATR)
            score += 6.0;

         if(snapshot.daily_range_atr >= Learned_MultiDay_High_Range_ATR && snapshot.daily_body_ratio <= Learned_MultiDay_Low_Body_Ratio)
            score -= 10.0;
      }

      return MathMax(0.0, MathMin(100.0, score));
   }

   void ApplyLearnedContextTier(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Learned_Context_Adaptation)
      {
         signal.learned_context_score = 0.0;
         signal.learned_context_tier = "OFF";
         return;
      }

      double score = LearnedPersistentContextScore(snapshot, signal);
      signal.learned_context_score = score;

      if(score < Learned_Context_Hostile_Score)
         signal.learned_context_tier = "HOSTILE";
      else if(score >= Learned_Context_Favorable_Score)
         signal.learned_context_tier = "FAVORABLE";
      else
         signal.learned_context_tier = "NEUTRAL";
   }

   double LearnedEntryStrengthScore(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      double score = 0.0;
      double directional_ema200 = DirectionalEMA200Distance(snapshot, signal.direction);
      double abs_ema200 = MathAbs(directional_ema200);
      double macd_hist = DirectionalMACDHistogram(snapshot, signal.direction);
      double macd_slope = DirectionalMACDSlope(snapshot, signal.direction);

      // Learned from LEARN7: controlled participation beat explosive participation.
      if(snapshot.tick_volume_ratio > 0.0 && snapshot.tick_volume_ratio <= 1.90)
         score += 2.25;
      else if(snapshot.tick_volume_ratio <= 2.10)
         score += 1.25;
      else if(snapshot.tick_volume_ratio <= 2.30)
         score -= 0.25;
      else
         score -= 1.50;

      if(snapshot.adx_trigger >= 22.00 && snapshot.adx_trigger <= 28.00)
         score += 1.25;
      else if(snapshot.adx_trigger >= 18.00 && snapshot.adx_trigger <= 32.00)
         score += 0.75;
      else if(snapshot.adx_trigger > 36.00)
         score -= 0.75;
      else if(snapshot.adx_trigger < 18.00)
         score -= 0.25;

      if(abs_ema200 <= 1.00)
         score += 1.75;
      else if(abs_ema200 <= 1.25)
         score += 1.25;
      else if(abs_ema200 <= 1.75)
         score += 0.75;
      else if(abs_ema200 <= 2.00)
         score += 0.40;
      else if(abs_ema200 >= 5.00)
         score -= 0.25;

      if(signal.directional_di_separation >= 7.00)
         score += 1.00;
      else if(signal.directional_di_separation >= 4.00)
         score += 0.50;
      else if(signal.directional_di_separation < 0.00)
         score -= 0.75;

      if(macd_hist >= 0.0)
         score += 0.25;
      if(macd_slope >= 0.0)
         score += 0.25;

      if(signal.trade_management_mode == "LEARNED_STMACD_H9_POWER")
         score += 1.25;
      else if(signal.trade_management_mode == "LEARNED_STMACD_H15_POWER")
         score += 0.75;
      else if(signal.trade_management_mode == "LEARNED_STMACD_H9_FREQ")
         score += 0.25;
      else if(signal.trade_management_mode == "LEARNED_STMACD_DEFENSIVE")
         score -= 1.50;
      else if(signal.entry_model == "RSI_EMA200_PULLBACK")
         score -= 0.50;

      // Losses tended to show more impulse/setup-quality than winners; do not reward noisy candles.
      if(snapshot.impulse_score > 1.35)
         score -= 0.35;
      if(signal.setup_quality_score > 2.25)
         score -= 0.35;
      if(snapshot.breakout_distance_atr > 0.15)
         score -= 0.25;

      return score;
   }
   void ApplyLearnedStrengthTier(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Learned_Strength_Score)
      {
         signal.learned_strength_score = 0.0;
         signal.learned_strength_tier = "OFF";
         return;
      }

      double score = LearnedEntryStrengthScore(snapshot, signal);
      signal.learned_strength_score = score;

      if(score >= Learned_Power_Strength_Score)
         signal.learned_strength_tier = "POWER";
      else if(score >= Learned_Quality_Strength_Score)
         signal.learned_strength_tier = "QUALITY";
      else if(score >= Learned_Base_Strength_Score)
         signal.learned_strength_tier = "BASE";
      else
         signal.learned_strength_tier = "WEAK";
   }

   double LearnedSTMACDScorePenalty(const MarketSnapshot &snapshot, const ENUM_SIGNAL_DIRECTION direction, const double di, const double macd_hist) const
   {
      if(!Use_Learned_Production_Routing)
         return 0.0;

      double penalty = 0.0;
      if(snapshot.trigger_hour == 10)
         penalty += Learned_STMACD_Hour10_Penalty;
      if(macd_hist < 0.0 || di < Learned_Strong_DI * 0.60)
         penalty += Learned_STMACD_Weak_Context_Penalty;

      return penalty;
   }

   double TrendPullbackScoreForDirection(const MarketSnapshot &snapshot, const ENUM_SIGNAL_DIRECTION direction) const
   {
      if(!Enable_RSI_EMA200_Pullback_Entries || direction == SIGNAL_NONE || snapshot.adx_trigger < Scalping_Min_ADX)
         return 0.0;

      double di = DirectionalDISeparation(snapshot, direction);
      double rsi_bias = DirectionalRSIBias(snapshot, direction);
      double macd_hist = DirectionalMACDHistogram(snapshot, direction);
      bool pullback = direction == SIGNAL_LONG
         ? snapshot.trigger_close > snapshot.ema200_trigger
            && MathAbs(snapshot.ema200_distance_atr) <= Pullback_Max_EMA200_Distance_ATR
            && snapshot.rsi_trigger >= Pullback_Long_RSI_Min
            && snapshot.rsi_trigger <= Pullback_Long_RSI_Max
         : snapshot.trigger_close < snapshot.ema200_trigger
            && MathAbs(snapshot.ema200_distance_atr) <= Pullback_Max_EMA200_Distance_ATR
            && snapshot.rsi_trigger >= Pullback_Short_RSI_Min
            && snapshot.rsi_trigger <= Pullback_Short_RSI_Max;
      bool momentum_recovery = (direction == SIGNAL_LONG && macd_hist >= -snapshot.atr_trigger * 0.08)
         || (direction == SIGNAL_SHORT && macd_hist <= snapshot.atr_trigger * 0.08);
      if(!pullback || !momentum_recovery)
         return 0.0;

      double score = 2.20 + MathMax(0.0, di) / 35.0 + MathMax(0.0, rsi_bias) * 0.60
         + MathMax(0.0, 1.0 - MathAbs(snapshot.ema200_distance_atr)) * 0.70;
      if(Use_Learned_Production_Routing)
         score += Learned_RSI_Priority_Bonus;
      return score;
   }

   double ScalpingScoreForDirection(const MarketSnapshot &snapshot, const ENUM_SIGNAL_DIRECTION direction, string &entry_model, const bool include_rsi = true) const
   {
      entry_model = "";
      if(direction == SIGNAL_NONE || snapshot.adx_trigger < Scalping_Min_ADX)
         return 0.0;

      double best_score = 0.0;
      double di = DirectionalDISeparation(snapshot, direction);
      double rsi_bias = DirectionalRSIBias(snapshot, direction);
      double macd_hist = DirectionalMACDHistogram(snapshot, direction);
      double macd_slope = DirectionalMACDSlope(snapshot, direction);
      double ema200_directional_distance = DirectionalEMA200Distance(snapshot, direction);

      if(Scalping_Require_EMA200_Alignment && ema200_directional_distance < Scalping_Min_Directional_EMA200_ATR)
         return 0.0;
      if(Scalping_Require_DI_Alignment && di < Scalping_Min_Directional_DI)
         return 0.0;

      if(Enable_Ichimoku_Trend_Entries)
      {
         bool ichimoku_long = direction == SIGNAL_LONG && snapshot.ichimoku_bias > 0.0;
         bool ichimoku_short = direction == SIGNAL_SHORT && snapshot.ichimoku_bias < 0.0;
         if(ichimoku_long || ichimoku_short)
         {
            double tenkan_kijun_gap = MathAbs(snapshot.ichimoku_tenkan - snapshot.ichimoku_kijun) / snapshot.atr_trigger;
            double score = 2.00 + snapshot.adx_trigger / 25.0 + MathMax(0.0, di) / 25.0 + tenkan_kijun_gap + MathMax(0.0, rsi_bias) * 0.50;
            if(score > best_score)
            {
               best_score = score;
               entry_model = "ICHIMOKU_TREND";
            }
         }
      }

      if(Enable_Institutional_Flow_Entries)
      {
         bool institutional_long = direction == SIGNAL_LONG && snapshot.liquidity_sweep_direction > 0.0;
         bool institutional_short = direction == SIGNAL_SHORT && snapshot.liquidity_sweep_direction < 0.0;
         bool controlled_participation = Institutional_Max_TickVolume_Ratio <= 0.0 || snapshot.tick_volume_ratio <= Institutional_Max_TickVolume_Ratio;
         if((institutional_long || institutional_short)
            && controlled_participation
            && snapshot.liquidity_sweep_atr >= Institutional_Min_Sweep_ATR
            && snapshot.displacement_score >= Institutional_Min_Displacement_Score
            && snapshot.institutional_flow_score >= Institutional_Min_Flow_Score)
         {
            double score = snapshot.institutional_flow_score
               + MathMax(0.0, di) / 35.0
               + MathMax(0.0, rsi_bias) * 0.35
               + MathMax(0.0, macd_hist >= 0.0 ? 0.25 : -0.10);
            if(score > best_score)
            {
               best_score = score;
               entry_model = "INSTITUTIONAL_FLOW";
            }
         }
      }

      if(Enable_SuperTrend_MACD_Entries)
      {
         bool supertrend_aligned = (direction == SIGNAL_LONG && snapshot.supertrend_direction > 0.0) || (direction == SIGNAL_SHORT && snapshot.supertrend_direction < 0.0);
         if(supertrend_aligned && macd_hist >= 0.0 && macd_slope >= -0.00003)
         {
            double score = 2.10 + snapshot.adx_trigger / 30.0 + MathMax(0.0, di) / 30.0 + MathMax(0.0, snapshot.supertrend_distance_atr) * 0.20 + MathMax(0.0, macd_slope / snapshot.atr_trigger) * 2.0;
            score -= LearnedSTMACDScorePenalty(snapshot, direction, di, macd_hist);
            if(score > best_score)
            {
               best_score = score;
               entry_model = "SUPERTREND_MACD";
            }
         }
      }

      if(include_rsi && Enable_RSI_EMA200_Pullback_Entries)
      {
         double score = TrendPullbackScoreForDirection(snapshot, direction);
         if(score > 0.0)
         {
            if(score > best_score)
            {
               best_score = score;
               entry_model = "RSI_EMA200_PULLBACK";
            }
         }
      }

      return best_score;
   }

   bool SelectScalpingOpportunity(const MarketSnapshot &snapshot, ENUM_SIGNAL_DIRECTION &direction, string &entry_model, double &score) const
   {
      entry_model = "";
      score = 0.0;

      if(!Use_Scalping_Opportunity_Models)
         return false;

      if(Trade_Direction_Filter == SIGNAL_LONG || Trade_Direction_Filter == SIGNAL_SHORT)
      {
         direction = Trade_Direction_Filter;
         if(Use_RSI_EMA200_As_Secondary_Fallback)
         {
            score = ScalpingScoreForDirection(snapshot, direction, entry_model, false);
            if(score < Scalping_Min_Opportunity_Score)
            {
               score = TrendPullbackScoreForDirection(snapshot, direction);
               entry_model = score > 0.0 ? "TREND_PULLBACK" : "";
            }
         }
         else
            score = ScalpingScoreForDirection(snapshot, direction, entry_model);
         return score >= Scalping_Min_Opportunity_Score;
      }

      string long_model = "";
      string short_model = "";
      double long_score = ScalpingScoreForDirection(snapshot, SIGNAL_LONG, long_model, !Use_RSI_EMA200_As_Secondary_Fallback);
      double short_score = ScalpingScoreForDirection(snapshot, SIGNAL_SHORT, short_model, !Use_RSI_EMA200_As_Secondary_Fallback);

      if(Use_RSI_EMA200_As_Secondary_Fallback && long_score < Scalping_Min_Opportunity_Score && short_score < Scalping_Min_Opportunity_Score)
      {
         long_score = TrendPullbackScoreForDirection(snapshot, SIGNAL_LONG);
         short_score = TrendPullbackScoreForDirection(snapshot, SIGNAL_SHORT);
         long_model = long_score > 0.0 ? "TREND_PULLBACK" : "";
         short_model = short_score > 0.0 ? "TREND_PULLBACK" : "";
      }

      if(long_score >= short_score && long_score >= Scalping_Min_Opportunity_Score)
      {
         direction = SIGNAL_LONG;
         entry_model = long_model;
         score = long_score;
         return true;
      }

      if(short_score > long_score && short_score >= Scalping_Min_Opportunity_Score)
      {
         direction = SIGNAL_SHORT;
         entry_model = short_model;
         score = short_score;
         return true;
      }

      return false;
   }

   void ApplyAdaptiveTradeManagement(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Adaptive_Trade_Management)
      {
         signal.trade_management_mode = "PROFILE_FIXED";
         signal.sl_buffer_atr = SL_Buffer_ATR;
         return;
      }

      double momentum = signal.trade_directional_momentum_atr;
      bool aggressive = signal.setup_quality_score >= Adaptive_Aggressive_Min_Setup_Quality
         && momentum >= Adaptive_Aggressive_Min_Momentum_ATR
         && snapshot.tick_volume_ratio >= Adaptive_Aggressive_Min_TickVolume_Ratio
         && snapshot.breakout_efficiency >= Adaptive_Aggressive_Min_Breakout_Efficiency
         && snapshot.extension_atr <= Adaptive_Aggressive_Max_Extension_ATR;

      bool defensive = signal.setup_quality_score < Adaptive_Defensive_Min_Setup_Quality
         || momentum < Adaptive_Defensive_Min_Momentum_ATR
         || snapshot.extension_atr > Adaptive_Defensive_Max_Extension_ATR;

      if(aggressive)
      {
         signal.trade_management_mode = "AGGRESSIVE_FLOW";
         signal.risk_reward_ratio = Adaptive_Aggressive_Risk_Reward_Ratio;
         signal.sl_buffer_atr = Adaptive_Aggressive_SL_Buffer_ATR;
         signal.max_bars_in_trade = Adaptive_Aggressive_Max_Bars_In_Trade;
         return;
      }

      if(defensive)
      {
         signal.trade_management_mode = "DEFENSIVE_PROBE";
         signal.risk_reward_ratio = Adaptive_Defensive_Risk_Reward_Ratio;
         signal.sl_buffer_atr = Adaptive_Defensive_SL_Buffer_ATR;
         signal.max_bars_in_trade = Adaptive_Defensive_Max_Bars_In_Trade;
         return;
      }

      signal.trade_management_mode = "BALANCED_FLOW";
      signal.risk_reward_ratio = Adaptive_Balanced_Risk_Reward_Ratio;
      signal.sl_buffer_atr = Adaptive_Balanced_SL_Buffer_ATR;
      signal.max_bars_in_trade = Adaptive_Balanced_Max_Bars_In_Trade;
   }

   void ApplyEntryModelExitTuning(SignalResult &signal) const
   {
      if(!Use_Entry_Model_Exit_Tuning)
         return;

      if(signal.entry_model == "SUPERTREND_MACD")
      {
         signal.trade_management_mode = "STMACD_EXIT_TUNED";
         signal.risk_reward_ratio = STMACD_Risk_Reward_Ratio;
         signal.sl_buffer_atr = STMACD_SL_Buffer_ATR;
         signal.max_bars_in_trade = STMACD_Max_Bars_In_Trade;
         signal.min_progress_r = STMACD_Min_Progress_R;
         return;
      }

      if(signal.entry_model == "RSI_EMA200_PULLBACK")
      {
         signal.trade_management_mode = "RSI_EMA200_EXIT_TUNED";
         signal.risk_reward_ratio = RSI_EMA200_Risk_Reward_Ratio;
         signal.sl_buffer_atr = RSI_EMA200_SL_Buffer_ATR;
         signal.max_bars_in_trade = RSI_EMA200_Max_Bars_In_Trade;
         signal.min_progress_r = RSI_EMA200_Min_Progress_R;
         return;
      }

      if(signal.entry_model == "ICHIMOKU_TREND")
      {
         signal.trade_management_mode = "ICHIMOKU_EXIT_TUNED";
         signal.risk_reward_ratio = Ichimoku_Risk_Reward_Ratio;
         signal.sl_buffer_atr = Ichimoku_SL_Buffer_ATR;
         signal.max_bars_in_trade = Ichimoku_Max_Bars_In_Trade;
         signal.min_progress_r = Ichimoku_Min_Progress_R;
         return;
      }
   }

   void ApplyLearnedProductionTuning(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Learned_Production_Routing)
         return;

      bool strong_context = LearnedStrongContext(snapshot, signal);

      if(signal.entry_model == "RSI_EMA200_PULLBACK")
      {
         signal.trade_management_mode = strong_context ? "LEARNED_RSI_POWER" : "LEARNED_RSI_BASE";
         signal.risk_reward_ratio = strong_context ? Learned_RSI_Strong_RR : Learned_RSI_Base_RR;
         signal.sl_buffer_atr = Learned_RSI_SL_Buffer_ATR;
         signal.max_bars_in_trade = Learned_RSI_Max_Bars;
         signal.min_progress_r = 0.0;
      signal.risk_multiplier = 1.0;
         return;
      }

      if(signal.entry_model == "INSTITUTIONAL_FLOW")
      {
         signal.trade_management_mode = strong_context ? "LEARNED_INSTITUTIONAL_POWER" : "LEARNED_INSTITUTIONAL_BASE";
         signal.risk_reward_ratio = strong_context ? MathMax(Institutional_Risk_Reward_Ratio, 1.00) : Institutional_Risk_Reward_Ratio;
         signal.sl_buffer_atr = Institutional_SL_Buffer_ATR;
         signal.max_bars_in_trade = Institutional_Max_Bars_In_Trade;
         signal.min_progress_r = 0.0;
         signal.risk_multiplier = 1.0;
         return;
      }

      if(signal.entry_model == "SUPERTREND_MACD")
      {
         bool macd_positive = DirectionalMACDHistogram(snapshot, signal.direction) >= 0.0;
         bool ema200_aligned = DirectionalEMA200Distance(snapshot, signal.direction) >= 0.0;
         bool stmacd_power = strong_context && macd_positive && ema200_aligned;

         if(snapshot.trigger_hour == 15 && stmacd_power)
         {
            if(Use_Learned_Hour15_Late_Protection && snapshot.trigger_minute >= Learned_STMACD_Hour15_Late_Minute)
            {
               signal.trade_management_mode = "LEARNED_STMACD_H15_LATE_PROTECT";
               signal.risk_reward_ratio = Learned_STMACD_Hour15_Late_RR;
               signal.sl_buffer_atr = Learned_STMACD_Hour15_Late_SL_Buffer_ATR;
               signal.max_bars_in_trade = Learned_STMACD_Hour15_Late_Max_Bars;
            }
            else
            {
               signal.trade_management_mode = "LEARNED_STMACD_H15_POWER";
               signal.risk_reward_ratio = Learned_STMACD_Hour15_Strong_RR;
               signal.sl_buffer_atr = Learned_STMACD_Hour15_Strong_SL_Buffer_ATR;
               signal.max_bars_in_trade = Learned_STMACD_Hour15_Strong_Max_Bars;
            }
            signal.min_progress_r = 0.0;
      signal.risk_multiplier = 1.0;
            return;
         }

         if(snapshot.trigger_hour == 9)
         {
            signal.trade_management_mode = stmacd_power ? "LEARNED_STMACD_H9_POWER" : "LEARNED_STMACD_H9_FREQ";
            signal.risk_reward_ratio = Learned_STMACD_Hour9_RR;
            signal.sl_buffer_atr = Learned_STMACD_Hour9_SL_Buffer_ATR;
            signal.max_bars_in_trade = Learned_STMACD_Hour9_Max_Bars;
            signal.min_progress_r = 0.0;
      signal.risk_multiplier = 1.0;
            return;
         }

         signal.trade_management_mode = "LEARNED_STMACD_DEFENSIVE";
         signal.risk_reward_ratio = Learned_STMACD_Weak_RR;
         signal.sl_buffer_atr = Learned_STMACD_Weak_SL_Buffer_ATR;
         signal.max_bars_in_trade = Learned_STMACD_Weak_Max_Bars;
         signal.min_progress_r = 0.0;
      signal.risk_multiplier = 1.0;
         return;
      }
   }

   void ApplyLearnedContextAdaptation(SignalResult &signal) const
   {
      if(!Use_Learned_Context_Adaptation)
         return;

      if(signal.trade_management_mode != "LEARNED_STMACD_H9_FREQ" && signal.trade_management_mode != "LEARNED_STMACD_H9_POWER")
         return;

      if(signal.learned_context_tier == "HOSTILE")
      {
         signal.risk_reward_ratio = Learned_H9_Hostile_RR;
         signal.sl_buffer_atr = Learned_H9_Hostile_SL_Buffer_ATR;
         signal.max_bars_in_trade = Learned_H9_Hostile_Max_Bars;
         return;
      }

      if(signal.learned_context_tier == "FAVORABLE")
         signal.risk_reward_ratio = MathMax(signal.risk_reward_ratio, Learned_H9_Favorable_RR);
   }

   void ApplyLearnedHourConviction(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Learned_Hour_Conviction_Bias)
         return;

      if(signal.trade_management_mode == "LEARNED_STMACD_H15_POWER")
      {
         signal.risk_reward_ratio += Learned_Hour15_Power_RR_Bonus;
         return;
      }

      if(snapshot.trigger_hour == 10 &&
         (signal.trade_management_mode == "LEARNED_STMACD_H9_FREQ" || signal.trade_management_mode == "LEARNED_STMACD_H9_POWER"))
      {
         signal.risk_reward_ratio += Learned_Hour10_RR_Bonus;
         return;
      }

      if(signal.trade_management_mode == "LEARNED_STMACD_H15_LATE_PROTECT" || snapshot.trigger_hour == 16)
         signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_Hour16_Late_RR_Cap);
   }

   double LearnedRegimeHostilityScore(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      double score = 0.0;
      double directional_daily = signal.direction == SIGNAL_LONG ? snapshot.daily_return_atr : -snapshot.daily_return_atr;
      double directional_weekly = signal.direction == SIGNAL_LONG ? snapshot.weekly_return_atr : -snapshot.weekly_return_atr;
      double directional_ema200 = DirectionalEMA200Distance(snapshot, signal.direction);
      double macd_hist = DirectionalMACDHistogram(snapshot, signal.direction);
      double macd_slope = DirectionalMACDSlope(snapshot, signal.direction);
      double abs_daily = MathAbs(snapshot.daily_return_atr);

      if(abs_daily < Learned_Regime_Mixed_Daily_ATR)
         score += 18.0;
      if(snapshot.daily_range_atr >= Learned_Regime_Mixed_Range_ATR && snapshot.daily_body_ratio <= Learned_Regime_Min_Body_Ratio)
         score += 20.0;
      if(directional_daily < -Learned_Regime_Mixed_Daily_ATR)
         score += 16.0;
      if(directional_weekly < -Learned_Regime_Mixed_Daily_ATR)
         score += 10.0;

      if(signal.learned_strength_tier == "QUALITY" || signal.learned_strength_tier == "POWER")
      {
         if(signal.directional_di_separation < Learned_Strong_DI)
            score += 16.0;
         if(macd_hist < 0.0 || macd_slope < 0.0)
            score += 14.0;
         if(directional_ema200 < 0.0)
            score += 12.0;
      }

      if(snapshot.adx_trigger > 34.0 && signal.directional_di_separation < Learned_Strong_DI)
         score += 12.0;
      if(snapshot.tick_volume_ratio > 1.95)
         score += 8.0;
      if(snapshot.impulse_score > 1.60 || snapshot.range_compression_ratio > 1.60)
         score += 8.0;
      if(snapshot.trigger_hour == 10 && abs_daily < Learned_Regime_Mixed_Daily_ATR)
         score += 8.0;
      if(snapshot.trigger_hour == 15 && signal.trade_management_mode == "LEARNED_STMACD_H15_POWER" && signal.directional_di_separation >= Learned_Strong_DI && macd_hist >= 0.0)
         score -= 10.0;

      return MathMax(0.0, MathMin(100.0, score));
   }

   void ApplyLearnedRegimeHostility(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Learned_Regime_Hostility)
      {
         signal.learned_hostility_score = 0.0;
         signal.learned_hostility_tier = "OFF";
         return;
      }

      double score = LearnedRegimeHostilityScore(snapshot, signal);
      signal.learned_hostility_score = score;

      if(score >= Learned_Regime_Extreme_Score)
      {
         signal.learned_hostility_tier = "EXTREME";
         signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_Regime_Hostile_RR_Cap);
      }
      else if(score >= Learned_Regime_Hostile_Score)
      {
         signal.learned_hostility_tier = "HOSTILE";
         signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_Regime_Hostile_RR_Cap);
      }
      else if(score >= Learned_Regime_Caution_Score)
      {
         signal.learned_hostility_tier = "CAUTION";
         signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_Regime_Caution_RR_Cap);
      }
      else
         signal.learned_hostility_tier = "CLEAR";
   }

   bool InstitutionalConfluencePass(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      if(!Use_Learned_Institutional_Confluence)
         return false;
      if(snapshot.liquidity_sweep_atr < Institutional_Confluence_Min_Sweep_ATR)
         return false;
      if(snapshot.institutional_flow_score < Institutional_Confluence_Min_Flow_Score)
         return false;
      if(signal.direction == SIGNAL_LONG && snapshot.liquidity_sweep_direction > 0.0)
         return true;
      if(signal.direction == SIGNAL_SHORT && snapshot.liquidity_sweep_direction < 0.0)
         return true;
      return false;
   }

   double InstitutionalConfluenceQualityScore(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      if(!InstitutionalConfluencePass(snapshot, signal))
         return 0.0;

      double score = snapshot.institutional_flow_score;
      double directional_momentum = TradeDirectionalMomentum(snapshot, signal.direction);
      double directional_ema200 = DirectionalEMA200Distance(snapshot, signal.direction);
      double macd_hist = DirectionalMACDHistogram(snapshot, signal.direction);
      double macd_slope = DirectionalMACDSlope(snapshot, signal.direction);
      double rejection_quality = signal.direction == SIGNAL_LONG ? snapshot.close_location : 1.0 - snapshot.close_location;

      score += MathMax(0.0, signal.directional_di_separation) / 30.0;
      score += MathMax(0.0, directional_momentum) * 0.50;
      score += MathMax(0.0, rejection_quality - 0.50) * 1.25;
      if(directional_ema200 >= -0.20)
         score += 0.25;
      if(macd_hist >= 0.0)
         score += 0.25;
      if(macd_slope >= 0.0)
         score += 0.20;
      if(signal.learned_hostility_tier == "HOSTILE" || signal.learned_hostility_tier == "EXTREME")
         score -= 0.45;
      else if(signal.learned_hostility_tier == "CLEAR")
         score += 0.20;

      return MathMax(0.0, score);
   }

   void ApplyLearnedInstitutionalConfluence(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!InstitutionalConfluencePass(snapshot, signal))
         return;

      if(signal.trade_management_mode == "LEARNED_STMACD_H9_FREQ"
         || signal.trade_management_mode == "LEARNED_STMACD_H9_POWER"
         || signal.trade_management_mode == "LEARNED_STMACD_H15_POWER")
      {
         if(Use_Learned_Institutional_Quality_Tiers)
         {
            double quality = InstitutionalConfluenceQualityScore(snapshot, signal);
            if(quality >= Institutional_Quality_Premium_Score)
               signal.risk_reward_ratio += Institutional_Quality_Premium_RR_Bonus;
            else if(quality >= Institutional_Quality_Good_Score)
               signal.risk_reward_ratio += Institutional_Quality_Good_RR_Bonus;
            else
               signal.risk_reward_ratio += Institutional_Confluence_RR_Bonus;
         }
         else
            signal.risk_reward_ratio += Institutional_Confluence_RR_Bonus;
      }
   }

   double LearnedMovementPotentialScore(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      double score = 50.0;
      double directional_momentum = TradeDirectionalMomentum(snapshot, signal.direction);
      double directional_ema200 = DirectionalEMA200Distance(snapshot, signal.direction);
      double macd_hist = DirectionalMACDHistogram(snapshot, signal.direction);
      double macd_slope = DirectionalMACDSlope(snapshot, signal.direction);

      if(snapshot.expansion_atr >= 0.85 && snapshot.expansion_atr <= 1.65)
         score += 10.0;
      else if(snapshot.expansion_atr > 2.10)
         score -= 8.0;

      if(snapshot.adx_trigger >= 22.0 && snapshot.adx_trigger <= 34.0)
         score += 9.0;
      else if(snapshot.adx_trigger > 40.0)
         score -= 6.0;

      if(signal.directional_di_separation >= Learned_Strong_DI)
         score += 8.0;
      else if(signal.directional_di_separation < 3.0)
         score -= 8.0;

      if(directional_momentum > 0.0)
         score += MathMin(8.0, directional_momentum * 5.0);
      else
         score -= MathMin(8.0, MathAbs(directional_momentum) * 5.0);

      if(directional_ema200 >= -0.20 && directional_ema200 <= 2.00)
         score += 6.0;
      else if(directional_ema200 < -0.50 || directional_ema200 > 3.25)
         score -= 7.0;

      if(macd_hist >= 0.0)
         score += 4.0;
      if(macd_slope >= 0.0)
         score += 3.0;

      if(InstitutionalConfluencePass(snapshot, signal))
      {
         double quality = InstitutionalConfluenceQualityScore(snapshot, signal);
         if(quality >= Institutional_Quality_Premium_Score)
            score += 8.0;
         else if(quality >= Institutional_Quality_Good_Score)
            score += 5.0;
         else
            score += 2.0;
      }

      if(signal.trade_management_mode == "LEARNED_STMACD_H15_POWER")
         score += 8.0;
      else if(signal.trade_management_mode == "LEARNED_STMACD_H9_POWER")
         score += 5.0;
      else if(signal.trade_management_mode == "LEARNED_STMACD_H15_LATE_PROTECT")
         score -= 8.0;

      if(signal.learned_hostility_tier == "HOSTILE" || signal.learned_hostility_tier == "EXTREME")
         score -= 12.0;
      else if(signal.learned_hostility_tier == "CAUTION")
         score -= 5.0;
      else if(signal.learned_hostility_tier == "CLEAR")
         score += 4.0;

      if(snapshot.range_compression_ratio > 1.70)
         score -= 6.0;
      if(snapshot.tick_volume_ratio > 2.20)
         score -= 6.0;

      return MathMax(0.0, MathMin(100.0, score));
   }

   void ApplyLearnedMovementPotential(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Learned_Movement_Potential)
         return;

      double score = LearnedMovementPotentialScore(snapshot, signal);
      if(score >= Learned_Movement_Elite_Score)
      {
         signal.risk_reward_ratio = MathMin(Learned_Movement_Max_RR, signal.risk_reward_ratio + Learned_Movement_Elite_RR_Bonus);
         signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, 4);
      }
      else if(score >= Learned_Movement_High_Score)
      {
         signal.risk_reward_ratio = MathMin(Learned_Movement_Max_RR, signal.risk_reward_ratio + Learned_Movement_High_RR_Bonus);
      }
      else if(score < Learned_Movement_Low_Score)
      {
         signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_Movement_Low_RR_Cap);
         signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 3);
      }
   }

   bool LearnedMidFlowLossCluster(const SignalResult &signal) const
   {
      return signal.flow_context_score >= Learned_LossCluster_MidFlow_Min
         && signal.flow_context_score < Learned_LossCluster_MidFlow_Max;
   }

   bool LearnedLowMomentumLossCluster(const SignalResult &signal) const
   {
      return signal.trade_directional_momentum_atr >= Learned_LossCluster_LowMomentum_Min
         && signal.trade_directional_momentum_atr < Learned_LossCluster_LowMomentum_Max;
   }

   void ApplyLearnedLossClusterDampening(SignalResult &signal) const
   {
      if(!Use_Learned_Loss_Cluster_Dampening)
         return;

      bool mid_flow = LearnedMidFlowLossCluster(signal);
      bool low_momentum = LearnedLowMomentumLossCluster(signal);
      if(mid_flow)
         signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_LossCluster_MidFlow_RR_Cap);
      if(low_momentum)
         signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_LossCluster_LowMomentum_RR_Cap);
   }

   double LearnedLongHorizonFragilityScore(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      double score = 0.0;
      double directional_daily = signal.direction == SIGNAL_LONG ? snapshot.daily_return_atr : -snapshot.daily_return_atr;
      double directional_weekly = signal.direction == SIGNAL_LONG ? snapshot.weekly_return_atr : -snapshot.weekly_return_atr;
      double directional_ema200 = DirectionalEMA200Distance(snapshot, signal.direction);
      double macd_hist = DirectionalMACDHistogram(snapshot, signal.direction);
      double macd_slope = DirectionalMACDSlope(snapshot, signal.direction);

      if(directional_daily < -0.80)
         score += 16.0;
      if(directional_weekly < -1.20)
         score += 14.0;
      if(snapshot.daily_range_atr >= 7.00 && snapshot.daily_body_ratio <= 0.40)
         score += 16.0;
      if(snapshot.range_compression_ratio > 1.45)
         score += 10.0;
      if(signal.directional_di_separation < 3.0)
         score += 12.0;
      if(snapshot.adx_trigger < 18.0 || snapshot.adx_trigger > 38.0)
         score += 8.0;
      if(macd_hist < 0.0)
         score += 8.0;
      if(macd_slope < 0.0)
         score += 6.0;
      if(directional_ema200 < -0.35 || directional_ema200 > 3.25)
         score += 10.0;
      if(snapshot.tick_volume_ratio < 0.65 || snapshot.tick_volume_ratio > 2.20)
         score += 8.0;
      if(signal.trade_directional_momentum_atr < 0.10)
         score += 8.0;
      if(signal.learned_hostility_tier == "HOSTILE" || signal.learned_hostility_tier == "EXTREME")
         score += 12.0;
      else if(signal.learned_hostility_tier == "CLEAR")
         score -= 6.0;

      if(InstitutionalConfluencePass(snapshot, signal) && InstitutionalConfluenceQualityScore(snapshot, signal) >= Institutional_Quality_Good_Score)
         score -= 10.0;
      if(signal.learned_strength_tier == "POWER")
         score -= 8.0;
      else if(signal.learned_strength_tier == "QUALITY")
         score -= 4.0;

      return MathMax(0.0, MathMin(100.0, score));
   }

   double LearnedLongHorizonOpportunityScore(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      double score = 45.0;
      double directional_daily = signal.direction == SIGNAL_LONG ? snapshot.daily_return_atr : -snapshot.daily_return_atr;
      double directional_weekly = signal.direction == SIGNAL_LONG ? snapshot.weekly_return_atr : -snapshot.weekly_return_atr;
      double directional_ema200 = DirectionalEMA200Distance(snapshot, signal.direction);
      double macd_hist = DirectionalMACDHistogram(snapshot, signal.direction);
      double macd_slope = DirectionalMACDSlope(snapshot, signal.direction);

      if(directional_daily >= 0.20)
         score += 8.0;
      if(directional_weekly >= -0.20)
         score += 6.0;
      if(snapshot.adx_trigger >= 20.0 && snapshot.adx_trigger <= 34.0)
         score += 10.0;
      if(signal.directional_di_separation >= Learned_Strong_DI)
         score += 10.0;
      if(signal.trade_directional_momentum_atr >= 0.35)
         score += 8.0;
      if(snapshot.breakout_efficiency >= 0.55)
         score += 6.0;
      if(snapshot.tick_volume_ratio >= 0.80 && snapshot.tick_volume_ratio <= 1.95)
         score += 7.0;
      if(directional_ema200 >= -0.15 && directional_ema200 <= 2.25)
         score += 6.0;
      if(macd_hist >= 0.0)
         score += 5.0;
      if(macd_slope >= 0.0)
         score += 4.0;
      if(InstitutionalConfluencePass(snapshot, signal))
         score += 6.0;
      if(signal.trade_management_mode == "LEARNED_STMACD_H15_POWER")
         score += 8.0;
      else if(signal.trade_management_mode == "LEARNED_STMACD_H9_POWER")
         score += 5.0;

      score -= LearnedLongHorizonFragilityScore(snapshot, signal) * 0.35;
      return MathMax(0.0, MathMin(100.0, score));
   }

   double LearnedConvictionScore(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      double score = 48.0;
      double fragility = LearnedLongHorizonFragilityScore(snapshot, signal);
      double opportunity = LearnedLongHorizonOpportunityScore(snapshot, signal);

      score += (opportunity - 50.0) * 0.55;
      score -= fragility * 0.42;
      score += signal.learned_strength_score * 5.0;

      if(ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"))
         score += 6.0;
      else if(ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER"))
         score -= Learned_Conviction_H9Power_Penalty;
      else if(ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER"))
         score += 9.0;
      else if(ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_LATE_PROTECT"))
         score += 7.0;
      else if(ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"))
         score -= 3.0;

      if(snapshot.trigger_hour == 15 && signal.directional_di_separation >= Learned_Strong_DI)
         score += 5.0;
      if(snapshot.trigger_hour == 16)
         score += 3.0;
      if(snapshot.trigger_hour == 9 && snapshot.tick_volume_ratio < 0.80)
         score -= 5.0;

      if(signal.trade_directional_momentum_atr >= 0.45)
         score += 5.0;
      else if(signal.trade_directional_momentum_atr < 0.12)
         score -= 7.0;

      if(snapshot.breakout_efficiency >= 0.62)
         score += 4.0;
      if(InstitutionalConfluencePass(snapshot, signal))
         score += 5.0;

      if(signal.learned_hostility_tier == "HOSTILE" || signal.learned_hostility_tier == "EXTREME")
         score -= 10.0;
      else if(signal.learned_hostility_tier == "CLEAR")
         score += 4.0;

      return MathMax(0.0, MathMin(100.0, score));
   }

   void ApplyLearnedConvictionAllocation(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Learned_Conviction_Allocation)
         return;

      double score = LearnedConvictionScore(snapshot, signal);
      signal.learned_conviction_score = score;
      if(score < Learned_Conviction_Defend_Score)
      {
         signal.learned_conviction_tier = "DEFEND";
         signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_Conviction_Defend_RR_Cap);
         signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 2);
         signal.trade_management_mode = signal.trade_management_mode + "_CV_DEFEND";
      }
      else if(score >= Learned_Conviction_Prime_Score)
      {
         signal.learned_conviction_tier = "PRIME";
         signal.risk_reward_ratio = MathMin(Learned_Conviction_Max_RR, signal.risk_reward_ratio + Learned_Conviction_Prime_RR_Bonus);
         signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, Learned_Conviction_Prime_Max_Bars);
         signal.trade_management_mode = signal.trade_management_mode + "_CV_PRIME";
      }
      else if(score >= Learned_Conviction_Press_Score)
      {
         signal.learned_conviction_tier = "PRESS";
         signal.risk_reward_ratio = MathMin(Learned_Conviction_Max_RR, signal.risk_reward_ratio + Learned_Conviction_Press_RR_Bonus);
         signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, 4);
         signal.trade_management_mode = signal.trade_management_mode + "_CV_PRESS";
      }
      else
      {
         signal.learned_conviction_tier = "NORMAL";
         signal.trade_management_mode = signal.trade_management_mode + "_CV_NORMAL";
      }
   }

   double LearnedPayoffScore(const MarketSnapshot &snapshot, const SignalResult &signal) const
   {
      double score = 45.0;
      double movement = LearnedMovementPotentialScore(snapshot, signal);
      double opportunity = LearnedLongHorizonOpportunityScore(snapshot, signal);
      double fragility = LearnedLongHorizonFragilityScore(snapshot, signal);
      double directional_ema200 = DirectionalEMA200Distance(snapshot, signal.direction);

      score += (movement - 50.0) * 0.35;
      score += (opportunity - 50.0) * 0.30;
      score -= fragility * 0.24;

      if(signal.learned_conviction_score > 0.0)
         score += (signal.learned_conviction_score - 50.0) * 0.22;
      if(signal.learned_strength_tier == "POWER")
         score += 8.0;
      else if(signal.learned_strength_tier == "QUALITY")
         score += 5.0;
      else if(signal.learned_strength_tier == "WEAK")
         score -= 8.0;

      if(InstitutionalConfluencePass(snapshot, signal))
      {
         double inst_quality = InstitutionalConfluenceQualityScore(snapshot, signal);
         if(inst_quality >= Institutional_Quality_Premium_Score)
            score += 9.0;
         else if(inst_quality >= Institutional_Quality_Good_Score)
            score += 5.0;
         else
            score += 2.0;
      }

      if(signal.trade_directional_momentum_atr >= 0.45)
         score += 5.0;
      else if(signal.trade_directional_momentum_atr < 0.10)
         score -= 7.0;

      if(signal.directional_di_separation >= Learned_Strong_DI)
         score += 5.0;
      else if(signal.directional_di_separation < 3.0)
         score -= 6.0;

      if(snapshot.tick_volume_ratio >= 0.80 && snapshot.tick_volume_ratio <= 1.90)
         score += 4.0;
      else if(snapshot.tick_volume_ratio > 2.30 || snapshot.tick_volume_ratio < 0.55)
         score -= 5.0;

      if(directional_ema200 >= -0.15 && directional_ema200 <= 2.20)
         score += 4.0;
      else if(directional_ema200 < -0.45 || directional_ema200 > 3.35)
         score -= 6.0;

      if(signal.learned_hostility_tier == "HOSTILE" || signal.learned_hostility_tier == "EXTREME")
         score -= 10.0;
      else if(signal.learned_hostility_tier == "CLEAR")
         score += 4.0;

      return MathMax(0.0, MathMin(100.0, score));
   }

   void ApplyLearnedConfidencePayoff(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Learned_Confidence_Payoff_Engine)
         return;

      double payoff = LearnedPayoffScore(snapshot, signal);
      signal.learned_payoff_score = payoff;

      if(payoff >= Learned_Confidence_APlus_Grade_Min)
      {
         signal.learned_quality_grade = "A+";
         signal.learned_exit_profile = "RUNNER";
         if(Learned_Confidence_Adjust_Exits)
         {
            signal.risk_reward_ratio = MathMin(Learned_Confidence_Max_RR, signal.risk_reward_ratio + Learned_Confidence_APlus_RR_Bonus);
            signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, Learned_Confidence_APlus_Max_Bars);
         }
         signal.trade_management_mode = signal.trade_management_mode + "_Q_APLUS";
      }
      else if(payoff >= Learned_Confidence_A_Grade_Min && LearnedMovementPotentialScore(snapshot, signal) >= Learned_Confidence_Min_Movement_For_A)
      {
         signal.learned_quality_grade = "A";
         signal.learned_exit_profile = "EXPAND";
         if(Learned_Confidence_Adjust_Exits)
         {
            signal.risk_reward_ratio = MathMin(Learned_Confidence_Max_RR, signal.risk_reward_ratio + Learned_Confidence_A_RR_Bonus);
            signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, Learned_Confidence_A_Max_Bars);
         }
         signal.trade_management_mode = signal.trade_management_mode + "_Q_A";
      }
      else if(payoff >= Learned_Confidence_B_Grade_Min)
      {
         signal.learned_quality_grade = "B";
         signal.learned_exit_profile = "BASE";
         if(Learned_Confidence_Adjust_Exits)
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_Confidence_B_RR_Cap);
         signal.trade_management_mode = signal.trade_management_mode + "_Q_B";
      }
      else
      {
         signal.learned_quality_grade = "C";
         signal.learned_exit_profile = "DEFEND";
         if(Learned_Confidence_Adjust_Exits)
         {
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, MathMin(Learned_Confidence_C_RR_Cap, Learned_Confidence_Low_MFE_Defense_Cap));
            signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 2);
         }
         signal.trade_management_mode = signal.trade_management_mode + "_Q_C";
      }
   }

   void ApplyLearnedContinuationCapture(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Learned_Continuation_Capture)
         return;

      bool growth = StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0;
      bool candidate_mode = ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ")
         || ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER")
         || ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER");
      if(!growth || !candidate_mode)
         return;

      double payoff = signal.learned_payoff_score > 0.0 ? signal.learned_payoff_score : LearnedPayoffScore(snapshot, signal);
      double movement = LearnedMovementPotentialScore(snapshot, signal);
      bool continuation_quality = payoff >= Learned_Continuation_Min_Payoff
         && movement >= Learned_Continuation_Min_Movement
         && signal.directional_di_separation >= Learned_Continuation_Min_DI
         && signal.trade_directional_momentum_atr >= Learned_Continuation_Min_Momentum_ATR
         && snapshot.breakout_efficiency >= Learned_Continuation_Min_Breakout_Efficiency
         && snapshot.range_compression_ratio <= Learned_Continuation_Max_Range_Compression
         && snapshot.tick_volume_ratio <= Learned_Continuation_Max_TickVolume_Ratio
         && (signal.learned_strength_tier == "POWER" || signal.learned_strength_tier == "QUALITY");

      if(!continuation_quality)
         return;

      if(signal.learned_quality_grade == "A+" || signal.learned_strength_tier == "POWER")
      {
         signal.risk_reward_ratio = MathMax(signal.risk_reward_ratio, Learned_Continuation_APlus_RR);
         signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, Learned_Continuation_APlus_Max_Bars);
         signal.trade_management_mode = signal.trade_management_mode + "_CONT_RUN";
      }
      else
      {
         signal.risk_reward_ratio = MathMax(signal.risk_reward_ratio, Learned_Continuation_A_RR);
         signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, Learned_Continuation_Max_Bars);
         signal.trade_management_mode = signal.trade_management_mode + "_CONT";
      }

      signal.min_progress_r = MathMax(signal.min_progress_r, Learned_Continuation_TimeStop_Min_Progress_R);
   }

   bool LearnedShadowRecoveryPass(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Learned_Shadow_Recovery)
         return false;
      if(snapshot.trigger_hour != Learned_Shadow_Recovery_Target_Hour)
         return false;
      if(!ModeHasBase(signal.trade_management_mode, Learned_Shadow_Recovery_Mode_Prefix))
         return false;
      if(signal.setup_quality_score < Learned_Shadow_Recovery_Min_Setup_Quality)
         return false;
      if(signal.scalping_opportunity_score < Learned_Shadow_Recovery_Min_Scalping_Score)
         return false;
      if(signal.directional_di_separation < Learned_Shadow_Recovery_Min_DI_Separation)
         return false;
      if(signal.trade_directional_momentum_atr < Learned_Shadow_Recovery_Min_Momentum_ATR)
         return false;

      signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_Shadow_Recovery_RR_Cap);
      signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, Learned_Shadow_Recovery_Max_Bars);
      signal.risk_multiplier *= Learned_Shadow_Recovery_Risk_Bias;
      signal.trade_management_mode = signal.trade_management_mode + "_SH_RECOVERY";
      return true;
   }

   void ApplyLearnedLongHorizonAdaptation(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Learned_Long_Horizon_Adaptation)
         return;

      double fragility = LearnedLongHorizonFragilityScore(snapshot, signal);
      double opportunity = LearnedLongHorizonOpportunityScore(snapshot, signal);

      if(Use_Learned_Long_Horizon_Smooth_Mode)
      {
         double fragility_weight = SmoothStep(fragility, Learned_LongHorizon_Smooth_Caution_Start, Learned_LongHorizon_Smooth_Weak_Full);
         double opportunity_weight = SmoothStep(opportunity, Learned_LongHorizon_Smooth_Favorable_Start, Learned_LongHorizon_Smooth_Favorable_Full);
         double rr_cap = Learned_LongHorizon_Caution_RR_Cap - (Learned_LongHorizon_Caution_RR_Cap - Learned_LongHorizon_Weak_RR_Cap) * fragility_weight;
         double rr_bonus = Learned_LongHorizon_Favorable_RR_Bonus * opportunity_weight * (1.0 - fragility_weight);

         if(fragility_weight > 0.0)
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, rr_cap);
         if(rr_bonus > 0.0)
            signal.risk_reward_ratio = MathMin(Learned_LongHorizon_Max_RR, signal.risk_reward_ratio + rr_bonus);

         if(fragility_weight >= 0.70)
         {
            signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 2);
            signal.trade_management_mode = signal.trade_management_mode + "_LH_DEF";
         }
         else if(fragility_weight >= 0.25)
         {
            signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 3);
            signal.trade_management_mode = signal.trade_management_mode + "_LH_CAUTION";
         }
         else if(opportunity_weight >= 0.35)
         {
            signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, 4);
            signal.trade_management_mode = signal.trade_management_mode + "_LH_GROWTH";
         }
         return;
      }

      if(fragility >= Learned_LongHorizon_WeakRegime_Score)
      {
         signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_LongHorizon_Weak_RR_Cap);
         signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 2);
         signal.trade_management_mode = signal.trade_management_mode + "_LH_DEF";
      }
      else if(fragility >= Learned_LongHorizon_Caution_Score)
      {
         signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_LongHorizon_Caution_RR_Cap);
         signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 3);
         signal.trade_management_mode = signal.trade_management_mode + "_LH_CAUTION";
      }
      else if(opportunity >= Learned_LongHorizon_Favorable_Score)
      {
         signal.risk_reward_ratio = MathMin(Learned_LongHorizon_Max_RR, signal.risk_reward_ratio + Learned_LongHorizon_Favorable_RR_Bonus);
         signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, 4);
         signal.trade_management_mode = signal.trade_management_mode + "_LH_GROWTH";
      }
   }

   void ApplyLearnedRiskMultiplier(const MarketSnapshot &snapshot, SignalResult &signal) const
   {
      if(!Use_Learned_Risk_Scaling)
      {
         signal.risk_multiplier = 1.0;
         return;
      }

      double multiplier = 1.0;
      if(Use_Learned_Strength_Score)
      {
         if(signal.learned_strength_tier == "POWER")
            multiplier = Learned_Power_Strength_Risk_Multiplier;
         else if(signal.learned_strength_tier == "QUALITY")
            multiplier = Learned_Quality_Strength_Risk_Multiplier;
         else if(signal.learned_strength_tier == "BASE")
            multiplier = Learned_Base_Strength_Risk_Multiplier;
         else
            multiplier = Learned_Weak_Strength_Risk_Multiplier;

         // Secondary RSI entries retain their strength tier, but consume only
         // the explicitly assigned fraction of that tier's risk budget.
         if(signal.entry_model == "RSI_EMA200_PULLBACK")
            multiplier *= Learned_RSI_Risk_Multiplier;
      }
      else if(ModeStartsWith(signal.trade_management_mode, "LEARNED_RSI_BASE") || ModeStartsWith(signal.trade_management_mode, "LEARNED_RSI_POWER"))
         multiplier = Learned_RSI_Risk_Multiplier;
      else if(ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"))
         multiplier = Learned_STMACD_H9_Freq_Risk_Multiplier;
      else if(ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER"))
         multiplier = Learned_STMACD_H9_Power_Risk_Multiplier;
      else if(ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER"))
         multiplier = Learned_STMACD_H15_Power_Risk_Multiplier;
      else if(ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"))
         multiplier = Learned_STMACD_Defensive_Risk_Multiplier;
      else if(ModeStartsWith(signal.trade_management_mode, "LEARNED_INSTITUTIONAL_BASE") || ModeStartsWith(signal.trade_management_mode, "LEARNED_INSTITUTIONAL_POWER"))
         multiplier = Institutional_Risk_Multiplier;

      if(Use_Learned_Edge_Risk_Bias)
      {
         if(ModeMatchesEdgeBias(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"))
            multiplier *= Learned_STMACD_H9_Freq_Edge_Risk_Bias;
         else if(ModeMatchesEdgeBias(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER"))
            multiplier *= Learned_STMACD_H9_Power_Edge_Risk_Bias;
         else if(ModeMatchesEdgeBias(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER"))
            multiplier *= Learned_STMACD_H15_Power_Edge_Risk_Bias;
         else if(ModeMatchesEdgeBias(signal.trade_management_mode, "LEARNED_STMACD_H15_LATE_PROTECT"))
            multiplier *= Learned_STMACD_H15_Late_Edge_Risk_Bias;
         else if(ModeMatchesEdgeBias(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"))
            multiplier *= Learned_STMACD_Defensive_Edge_Risk_Bias;

         if(snapshot.trigger_hour == 15 && snapshot.trigger_minute >= Learned_STMACD_Hour15_Late_Minute)
            multiplier = MathMin(multiplier, Learned_Quality_Strength_Risk_Multiplier);
      }

      if(Use_Learned_Context_Adaptation)
      {
         if((ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ") || ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER")) && signal.learned_context_tier == "HOSTILE")
            multiplier *= Learned_H9_Hostile_Risk_Bias;
         else if((ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ") || ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER")) && signal.learned_context_tier == "FAVORABLE")
            multiplier *= Learned_H9_Favorable_Risk_Bias;
      }

      if(Use_Learned_MultiDay_Context)
      {
         double directional_daily = signal.direction == SIGNAL_LONG ? snapshot.daily_return_atr : -snapshot.daily_return_atr;
         double directional_weekly = signal.direction == SIGNAL_LONG ? snapshot.weekly_return_atr : -snapshot.weekly_return_atr;
         bool h9_mode = ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ") || ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER");

         if(h9_mode && (directional_daily <= Learned_MultiDay_Hostile_Direction_ATR || directional_weekly <= Learned_MultiDay_Hostile_Direction_ATR))
            multiplier *= Learned_MultiDay_Hostile_Risk_Bias;
         else if(h9_mode && directional_daily >= Learned_MultiDay_Favorable_Direction_ATR && directional_weekly >= 0.0)
            multiplier *= Learned_MultiDay_Favorable_Risk_Bias;
      }

      if(Use_Learned_Hour_Conviction_Bias)
      {
         if(ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER"))
            multiplier *= Learned_Hour15_Power_Risk_Bias;
         else if(ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H15_LATE_PROTECT") || snapshot.trigger_hour == 16)
            multiplier *= Learned_Hour16_Late_Risk_Bias;
         else if(snapshot.trigger_hour == 10)
            multiplier *= Learned_Hour10_Risk_Bias;
         else if(snapshot.trigger_hour == 9)
            multiplier *= Learned_Hour9_Risk_Bias;
      }

      if(Use_Learned_Regime_Hostility)
      {
         if(signal.learned_hostility_tier == "EXTREME" || signal.learned_hostility_tier == "HOSTILE")
            multiplier *= Learned_Regime_Hostile_Risk_Bias;
         else if(signal.learned_hostility_tier == "CAUTION")
            multiplier *= Learned_Regime_Caution_Risk_Bias;
         else if(signal.learned_hostility_tier == "CLEAR")
            multiplier *= Learned_Regime_Clear_Risk_Bias;
      }

      if(InstitutionalConfluencePass(snapshot, signal))
      {
         if(Use_Learned_Institutional_Quality_Tiers)
         {
            double quality = InstitutionalConfluenceQualityScore(snapshot, signal);
            if(signal.learned_hostility_tier == "HOSTILE" || signal.learned_hostility_tier == "EXTREME")
               multiplier *= Institutional_Quality_Hostile_Risk_Bias;
            else if(quality >= Institutional_Quality_Premium_Score)
               multiplier *= Institutional_Quality_Premium_Risk_Bias;
            else if(quality >= Institutional_Quality_Good_Score)
               multiplier *= Institutional_Quality_Good_Risk_Bias;
            else
               multiplier *= Institutional_Confluence_Risk_Bias;
         }
         else
            multiplier *= Institutional_Confluence_Risk_Bias;
      }

      if(Use_Learned_Movement_Potential)
      {
         double movement_score = LearnedMovementPotentialScore(snapshot, signal);
         if(movement_score >= Learned_Movement_Elite_Score)
            multiplier *= Learned_Movement_Elite_Risk_Bias;
         else if(movement_score >= Learned_Movement_High_Score)
            multiplier *= Learned_Movement_High_Risk_Bias;
         else if(movement_score < Learned_Movement_Low_Score)
            multiplier *= Learned_Movement_Low_Risk_Bias;
      }

      if(Use_Learned_Loss_Cluster_Dampening)
      {
         bool mid_flow = LearnedMidFlowLossCluster(signal);
         bool low_momentum = LearnedLowMomentumLossCluster(signal);
         if(mid_flow && low_momentum)
            multiplier *= Learned_LossCluster_Combined_Risk_Bias;
         else if(mid_flow)
            multiplier *= Learned_LossCluster_MidFlow_Risk_Bias;
         else if(low_momentum)
            multiplier *= Learned_LossCluster_LowMomentum_Risk_Bias;
      }

      if(Use_Learned_Long_Horizon_Adaptation)
      {
         double fragility = LearnedLongHorizonFragilityScore(snapshot, signal);
         double opportunity = LearnedLongHorizonOpportunityScore(snapshot, signal);
         if(Use_Learned_Long_Horizon_Smooth_Mode)
         {
            double fragility_weight = SmoothStep(fragility, Learned_LongHorizon_Smooth_Caution_Start, Learned_LongHorizon_Smooth_Weak_Full);
            double opportunity_weight = SmoothStep(opportunity, Learned_LongHorizon_Smooth_Favorable_Start, Learned_LongHorizon_Smooth_Favorable_Full) * (1.0 - fragility_weight);
            double defensive_bias = 1.0 - (1.0 - Learned_LongHorizon_Weak_Risk_Bias) * fragility_weight;
            double opportunity_bias = 1.0 + (Learned_LongHorizon_Favorable_Risk_Bias - 1.0) * opportunity_weight;
            multiplier *= defensive_bias * opportunity_bias;
         }
         else if(fragility >= Learned_LongHorizon_WeakRegime_Score)
            multiplier *= Learned_LongHorizon_Weak_Risk_Bias;
         else if(fragility >= Learned_LongHorizon_Caution_Score)
            multiplier *= Learned_LongHorizon_Caution_Risk_Bias;
         else if(opportunity >= Learned_LongHorizon_Favorable_Score)
            multiplier *= Learned_LongHorizon_Favorable_Risk_Bias;
      }

      if(Use_Learned_Conviction_Allocation)
      {
         double conviction = signal.learned_conviction_score > 0.0 ? signal.learned_conviction_score : LearnedConvictionScore(snapshot, signal);
         if(conviction < Learned_Conviction_Defend_Score)
            multiplier *= Learned_Conviction_Defend_Risk_Bias;
         else if(conviction >= Learned_Conviction_Prime_Score)
            multiplier *= Learned_Conviction_Prime_Risk_Bias;
         else if(conviction >= Learned_Conviction_Press_Score)
            multiplier *= Learned_Conviction_Press_Risk_Bias;
      }

      if(Use_Learned_Defensive_Afternoon_Dampening &&
         snapshot.trigger_hour >= Learned_Defensive_Afternoon_Start_Hour &&
         ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"))
      {
         multiplier *= Learned_Defensive_Afternoon_Risk_Bias;
         signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_Defensive_Afternoon_RR_Cap);
         signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 2);
      }

      if(Use_Learned_Segment_Edge_Allocation)
      {
         if(ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER") &&
            StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0)
         {
            multiplier *= Learned_Segment_H15Power_Growth_Risk_Bias;
            signal.risk_reward_ratio = MathMin(Learned_Segment_Max_RR, signal.risk_reward_ratio + Learned_Segment_H15Power_Growth_RR_Bonus);
         }
         else if(ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ") &&
                 StringFind(signal.trade_management_mode, "_LH_CAUTION") >= 0)
         {
            multiplier *= Learned_Segment_H9Freq_Caution_Risk_Bias;
            signal.risk_reward_ratio = MathMin(Learned_Segment_Max_RR, signal.risk_reward_ratio + Learned_Segment_H9Freq_Caution_RR_Bonus);
         }
         else if(ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE") &&
                 StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0)
         {
            multiplier *= Learned_Segment_Defensive_Growth_Risk_Bias;
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_Segment_Defensive_Growth_RR_Cap);
            signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 3);
         }
         else if(ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER") &&
                 StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0)
         {
            multiplier *= Learned_Segment_H9Power_Growth_Risk_Bias;
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, Learned_Segment_H9Power_Growth_RR_Cap);
            signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 3);
         }

         if(signal.setup_quality_score >= Learned_Segment_Setup_Mid_Min &&
            signal.setup_quality_score <= Learned_Segment_Setup_Mid_Max)
            multiplier *= Learned_Segment_Setup_Mid_Risk_Bias;

         if(signal.direction == SIGNAL_SHORT)
            multiplier *= Learned_Segment_Short_Risk_Bias;
      }

      if(Use_Learned_Confidence_Payoff_Engine)
      {
         if(signal.learned_quality_grade == "A+")
            multiplier *= Learned_Confidence_APlus_Risk_Bias;
         else if(signal.learned_quality_grade == "A")
            multiplier *= Learned_Confidence_A_Risk_Bias;
         else if(signal.learned_quality_grade == "B")
            multiplier *= Learned_Confidence_B_Risk_Bias;
         else if(signal.learned_quality_grade == "C")
            multiplier *= Learned_Confidence_C_Risk_Bias;
      }

      if(Use_Learned_Segment_Quality_Allocation && signal.learned_quality_grade != "")
      {
         bool growth = StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0;
         bool caution = StringFind(signal.trade_management_mode, "_LH_CAUTION") >= 0;

         if(growth && signal.learned_quality_grade == "B" &&
            ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"))
            multiplier *= Learned_SQ_Defensive_Growth_B_Risk_Bias;
         else if(growth && signal.learned_quality_grade == "B" &&
                 ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER"))
            multiplier *= Learned_SQ_H15Power_Growth_B_Risk_Bias;
         else if(growth && signal.learned_quality_grade == "A" &&
                 ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"))
            multiplier *= Learned_SQ_H9Freq_Growth_A_Risk_Bias;
         else if(growth && signal.learned_quality_grade == "A+" &&
                 ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"))
            multiplier *= Learned_SQ_H9Freq_Growth_APlus_Risk_Bias;
         else if(growth && signal.learned_quality_grade == "A" &&
                 ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER"))
            multiplier *= Learned_SQ_H9Power_Growth_A_Risk_Bias;
         else if(growth && signal.learned_quality_grade == "B" &&
                 ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER"))
            multiplier *= Learned_SQ_H9Power_Growth_B_Risk_Bias;
         else if(growth && signal.learned_quality_grade == "C" &&
                 ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"))
            multiplier *= Learned_SQ_H9Freq_Growth_C_Risk_Bias;
         else if(growth && signal.learned_quality_grade == "A+" &&
                 ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"))
            multiplier *= Learned_SQ_Defensive_Growth_APlus_Risk_Bias;
         else if(growth && signal.learned_quality_grade == "A+" &&
                 ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_LATE_PROTECT"))
            multiplier *= Learned_SQ_H15Late_Growth_APlus_Risk_Bias;
         else if(caution && signal.learned_quality_grade == "B" &&
                 ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"))
            multiplier *= Learned_SQ_Defensive_Caution_B_Risk_Bias;
      }

      if(Use_Learned_Strength_Segment_Allocation && signal.learned_quality_grade != "" && signal.learned_strength_tier != "")
      {
         bool growth = StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0;

         if(growth && ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"))
         {
            if(signal.learned_strength_tier == "BASE" && signal.learned_quality_grade == "A")
               multiplier *= Learned_SS_H9Freq_Growth_Base_A_Risk_Bias;
            else if(signal.learned_strength_tier == "QUALITY" && signal.learned_quality_grade == "A")
               multiplier *= Learned_SS_H9Freq_Growth_Quality_A_Risk_Bias;
            else if(signal.learned_strength_tier == "QUALITY" && signal.learned_quality_grade == "A+")
               multiplier *= Learned_SS_H9Freq_Growth_Quality_APlus_Risk_Bias;
            else if(signal.learned_strength_tier == "BASE" && signal.learned_quality_grade == "A+")
               multiplier *= Learned_SS_H9Freq_Growth_Base_APlus_Risk_Bias;
         }

         if(growth && ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER"))
         {
            if(signal.learned_strength_tier == "QUALITY" && signal.learned_quality_grade == "B")
               multiplier *= Learned_SS_H9Power_Growth_Quality_B_Risk_Bias;
            else if(signal.learned_strength_tier == "QUALITY" && signal.learned_quality_grade == "A+")
               multiplier *= Learned_SS_H9Power_Growth_Quality_APlus_Risk_Bias;
            else if(signal.learned_strength_tier == "POWER" && signal.learned_quality_grade == "A+")
               multiplier *= Learned_SS_H9Power_Growth_Power_APlus_Risk_Bias;
         }

         if(growth && ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"))
         {
            if(signal.learned_strength_tier == "QUALITY" && signal.learned_quality_grade == "A")
               multiplier *= Learned_SS_Defensive_Growth_Quality_A_Risk_Bias;
            else if(signal.learned_strength_tier == "BASE" && signal.learned_quality_grade == "A")
               multiplier *= Learned_SS_Defensive_Growth_Base_A_Risk_Bias;
            else if(signal.learned_strength_tier == "QUALITY" && signal.learned_quality_grade == "A+")
               multiplier *= Learned_SS_Defensive_Growth_Quality_APlus_Risk_Bias;
            else if(signal.learned_strength_tier == "BASE" && signal.learned_quality_grade == "A+")
               multiplier *= Learned_SS_Defensive_Growth_Base_APlus_Risk_Bias;
         }

         if(growth && ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_LATE_PROTECT") &&
            signal.learned_strength_tier == "QUALITY" && signal.learned_quality_grade == "A+")
            multiplier *= Learned_SS_H15Late_Growth_Quality_APlus_Risk_Bias;

         if(growth && ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER") &&
            signal.learned_strength_tier == "POWER" && signal.learned_quality_grade == "A+")
            multiplier *= Learned_SS_H15Power_Growth_Power_APlus_Risk_Bias;
      }

      if(Use_Learned_Evidence_Calibration && signal.learned_quality_grade != "" && signal.learned_strength_tier != "")
      {
         bool growth = StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0;
         bool caution = StringFind(signal.trade_management_mode, "_LH_CAUTION") >= 0;

         if(growth && ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ") &&
            signal.learned_strength_tier == "POWER" && signal.learned_quality_grade == "A+")
            multiplier *= Learned_EC_H9Freq_Growth_Power_APlus_Risk_Bias;
         else if(growth && ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER") &&
                 signal.learned_strength_tier == "QUALITY" && signal.learned_quality_grade == "A")
            multiplier *= Learned_EC_H9Power_Growth_Quality_A_Risk_Bias;
         else if(caution && ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE") &&
                 signal.learned_strength_tier == "BASE" && signal.learned_quality_grade == "C")
            multiplier *= Learned_EC_Defensive_Caution_Base_C_Risk_Bias;
      }

      if(Use_Final_Evidence_Risk_Allocation)
      {
         if(signal.learned_quality_grade == "A+" && signal.learned_strength_tier == "POWER")
            multiplier *= Final_Evidence_APlus_Power_Risk_Bias;
         else if(signal.learned_quality_grade == "A+" && signal.learned_strength_tier == "BASE")
            multiplier *= Final_Evidence_APlus_Base_Risk_Bias;
         else if(signal.learned_quality_grade == "B" && signal.learned_strength_tier == "QUALITY")
            multiplier *= Final_Evidence_B_Quality_Risk_Bias;
         else if(signal.learned_quality_grade == "C" && signal.learned_strength_tier == "BASE")
            multiplier *= Final_Evidence_C_Base_Risk_Bias;
      }

      if(Use_Short_APlus_Mode_Dampening && signal.direction == SIGNAL_SHORT
         && signal.learned_quality_grade == "A+"
         && StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0)
      {
         if(ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"))
            multiplier *= Short_APlus_Defensive_Growth_Risk_Bias;
         else if(ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"))
            multiplier *= Short_APlus_H9Freq_Growth_Risk_Bias;
      }

      if(Use_Hour15_Directional_Risk_Reallocation && snapshot.trigger_hour == 15)
      {
         if(signal.direction == SIGNAL_LONG)
            multiplier *= Hour15_Long_Risk_Bias;
         else if(signal.direction == SIGNAL_SHORT)
            multiplier *= Hour15_Short_Risk_Bias;
      }

      if(Use_Hour9_Directional_Risk_Reallocation && snapshot.trigger_hour == 9)
      {
         if(signal.direction == SIGNAL_LONG)
            multiplier *= Hour9_Long_Risk_Bias;
         else if(signal.direction == SIGNAL_SHORT)
            multiplier *= Hour9_Short_Risk_Bias;
      }

      if(Use_Empirical_Grade_A_Dampening
         && signal.entry_model == "SUPERTREND_MACD"
         && signal.learned_quality_grade == "A")
         multiplier *= Empirical_Grade_A_Risk_Bias;

      // Keep the learned allocator inside an empirically defensible range. This
      // changes exposure only; the underlying signal and trade count stay intact.
      if(Use_STMACD_Risk_Calibration_Band
         && signal.entry_model == "SUPERTREND_MACD")
      {
         double min_risk = MathMax(0.0, STMACD_Min_Risk_Multiplier);
         double max_risk = MathMax(min_risk, STMACD_Max_Risk_Multiplier);
         multiplier = MathMax(min_risk, MathMin(multiplier, max_risk));
      }

      signal.risk_multiplier = MathMin(multiplier, Learned_Max_Risk_Multiplier);
   }
   bool NeutralQualityPass(const MarketSnapshot &snapshot, ENUM_BLOCK_REASON &reason) const
   {
      if(!NeutralHourAllowed(snapshot.trigger_hour))
      {
         reason = BLOCK_SESSION;
         return false;
      }

      if(Neutral_Min_Breakout_Distance_ATR > 0.0 && snapshot.breakout_distance_atr < Neutral_Min_Breakout_Distance_ATR)
      {
         reason = BLOCK_NO_BREAKOUT;
         return false;
      }

      if(Neutral_Min_Impulse_Score > 0.0 && snapshot.impulse_score < Neutral_Min_Impulse_Score)
      {
         reason = BLOCK_CANDLE_GEOMETRY;
         return false;
      }

      return true;
   }


   int MinuteOfDay(const datetime value) const
   {
      MqlDateTime dt;
      TimeToStruct(value, dt);
      return dt.hour * 60 + dt.min;
   }

   bool InTimeWindow(const int current, const int start, const int end) const
   {
      if(start <= end)
         return current >= start && current <= end;

      return current >= start || current <= end;
   }

   bool InSecondSession(const datetime value) const
   {
      if(!Use_Second_Session_Filter)
         return false;

      int current = MinuteOfDay(value);
      int start = Session2_Start_Hour * 60 + Session2_Start_Minute;
      int end = Session2_End_Hour * 60 + Session2_End_Minute;
      return InTimeWindow(current, start, end);
   }

   bool Session2QualityPass(const MarketSnapshot &snapshot, ENUM_BLOCK_REASON &reason) const
   {
      if(!InSecondSession(snapshot.time))
         return true;

      if(Session2_Max_TickVolume_Ratio > 0.0 && snapshot.tick_volume_ratio > Session2_Max_TickVolume_Ratio)
      {
         reason = BLOCK_EXTREME_VOLATILITY;
         return false;
      }

      if(Session2_Max_Impulse_Score > 0.0 && snapshot.impulse_score > Session2_Max_Impulse_Score)
      {
         reason = BLOCK_CANDLE_GEOMETRY;
         return false;
      }

      if(Session2_Min_Breakout_Distance_ATR > 0.0 && snapshot.breakout_distance_atr < Session2_Min_Breakout_Distance_ATR)
      {
         reason = BLOCK_NO_BREAKOUT;
         return false;
      }

      return true;
   }

   bool SelectAdaptiveDailyProfile(const int hour,
                                   string &profile,
                                   double &min_body,
                                   double &min_expansion,
                                   double &min_volume,
                                   double &max_volume,
                                   double &min_extension,
                                   double &max_extension,
                                   double &min_breakout,
                                   double &max_breakout,
                                   double &max_macro_distance,
                                   double &max_impulse,
                                   double &profile_rr,
                                   int &profile_max_signal_minute,
                                   int &profile_max_bars,
                                   double &profile_min_progress) const
   {
      if(!Use_Adaptive_Daily_Profiles)
         return false;

      if(HourListed(Adaptive_Profile1_Hours, hour))
      {
         profile = Adaptive_Profile1_Name;
         min_body = Adaptive_Profile1_Min_Body_Ratio;
         min_expansion = Adaptive_Profile1_Min_Expansion_ATR;
         min_volume = Adaptive_Profile1_Min_TickVolume_Ratio;
         max_volume = Adaptive_Profile1_Max_TickVolume_Ratio;
         min_extension = Adaptive_Profile1_Min_Extension_ATR;
         max_extension = Adaptive_Profile1_Max_Extension_ATR;
         min_breakout = Adaptive_Profile1_Min_Breakout_Distance_ATR;
         max_breakout = Adaptive_Profile1_Max_Breakout_Distance_ATR;
         max_macro_distance = Adaptive_Profile1_Max_Macro_EMA_Distance_ATR;
         max_impulse = Adaptive_Profile1_Max_Impulse_Score;
         profile_rr = Adaptive_Profile1_Risk_Reward_Ratio;
         profile_max_signal_minute = Adaptive_Profile1_Max_Signal_Minute;
         profile_max_bars = Adaptive_Profile1_Max_Bars_In_Trade;
         profile_min_progress = Adaptive_Profile1_Min_Progress_R;
         return true;
      }

      if(HourListed(Adaptive_Profile2_Hours, hour))
      {
         profile = Adaptive_Profile2_Name;
         min_body = Adaptive_Profile2_Min_Body_Ratio;
         min_expansion = Adaptive_Profile2_Min_Expansion_ATR;
         min_volume = Adaptive_Profile2_Min_TickVolume_Ratio;
         max_volume = Adaptive_Profile2_Max_TickVolume_Ratio;
         min_extension = Adaptive_Profile2_Min_Extension_ATR;
         max_extension = Adaptive_Profile2_Max_Extension_ATR;
         min_breakout = Adaptive_Profile2_Min_Breakout_Distance_ATR;
         max_breakout = Adaptive_Profile2_Max_Breakout_Distance_ATR;
         max_macro_distance = Adaptive_Profile2_Max_Macro_EMA_Distance_ATR;
         max_impulse = Adaptive_Profile2_Max_Impulse_Score;
         profile_rr = Adaptive_Profile2_Risk_Reward_Ratio;
         profile_max_signal_minute = Adaptive_Profile2_Max_Signal_Minute;
         profile_max_bars = Adaptive_Profile2_Max_Bars_In_Trade;
         profile_min_progress = Adaptive_Profile2_Min_Progress_R;
         return true;
      }

      if(HourListed(Adaptive_Profile3_Hours, hour))
      {
         profile = Adaptive_Profile3_Name;
         min_body = Adaptive_Profile3_Min_Body_Ratio;
         min_expansion = Adaptive_Profile3_Min_Expansion_ATR;
         min_volume = Adaptive_Profile3_Min_TickVolume_Ratio;
         max_volume = Adaptive_Profile3_Max_TickVolume_Ratio;
         min_extension = Adaptive_Profile3_Min_Extension_ATR;
         max_extension = Adaptive_Profile3_Max_Extension_ATR;
         min_breakout = Adaptive_Profile3_Min_Breakout_Distance_ATR;
         max_breakout = Adaptive_Profile3_Max_Breakout_Distance_ATR;
         max_macro_distance = Adaptive_Profile3_Max_Macro_EMA_Distance_ATR;
         max_impulse = Adaptive_Profile3_Max_Impulse_Score;
         profile_rr = Adaptive_Profile3_Risk_Reward_Ratio;
         profile_max_signal_minute = Adaptive_Profile3_Max_Signal_Minute;
         profile_max_bars = Adaptive_Profile3_Max_Bars_In_Trade;
         profile_min_progress = Adaptive_Profile3_Min_Progress_R;
         return true;
      }

      return false;
   }

   bool DailyOpportunityPass(const MarketSnapshot &snapshot, const ENUM_CAVB_REGIME regime, SignalResult &signal) const
   {
      ENUM_SIGNAL_DIRECTION direction = SIGNAL_NONE;
      if(Trade_Direction_Filter != SIGNAL_NONE)
         direction = Trade_Direction_Filter;
      else if(regime == REGIME_LONG)
         direction = SIGNAL_LONG;
      else if(regime == REGIME_SHORT)
         direction = SIGNAL_SHORT;
      else
         direction = snapshot.trigger_close >= snapshot.ema_trigger ? SIGNAL_LONG : SIGNAL_SHORT;
      string profile = "DAILY_BASE";
      double min_body = Daily_Min_Body_Ratio;
      double min_expansion = Daily_Min_Expansion_ATR;
      double min_volume = Daily_Min_TickVolume_Ratio;
      double max_volume = Max_TickVolume_Ratio;
      double min_extension = Daily_Min_Extension_ATR;
      double max_extension = Daily_Max_Extension_ATR;
      double min_breakout = Daily_Min_Breakout_Distance_ATR;
      double max_breakout = Daily_Max_Breakout_Distance_ATR;
      double max_macro_distance = Max_Macro_EMA_Distance_ATR;
      double max_impulse = Max_Impulse_Score;
      double profile_rr = Risk_Reward_Ratio;
      int profile_max_signal_minute = 59;
      int profile_max_bars = Max_Bars_In_Trade;
      double profile_min_progress = Min_Progress_R;

      if(Use_Adaptive_Daily_Profiles)
      {
         if(!SelectAdaptiveDailyProfile(snapshot.trigger_hour, profile, min_body, min_expansion, min_volume, max_volume, min_extension, max_extension, min_breakout, max_breakout, max_macro_distance, max_impulse, profile_rr, profile_max_signal_minute, profile_max_bars, profile_min_progress))
         {
            signal.block_reason = BLOCK_SESSION;
            return false;
         }
      }
      else if(!DailyHourAllowed(snapshot.trigger_hour))
      {
         signal.block_reason = BLOCK_SESSION;
         return false;
      }

      if(snapshot.trigger_minute > profile_max_signal_minute)
      {
         signal.block_reason = BLOCK_SESSION;
         return false;
      }

      bool scalping_entry = false;
      string scalping_entry_model = "";
      double scalping_score = 0.0;
      if(Use_Scalping_Opportunity_Models)
      {
         ENUM_SIGNAL_DIRECTION scalping_direction = direction;
         scalping_entry = SelectScalpingOpportunity(snapshot, scalping_direction, scalping_entry_model, scalping_score);
         if(!scalping_entry)
         {
            signal.block_reason = BLOCK_CANDLE_GEOMETRY;
            return false;
         }
         direction = scalping_direction;
      }

      if(direction == SIGNAL_NONE)
      {
         signal.block_reason = BLOCK_DIRECTION_FILTER;
         return false;
      }

      double trade_directional_momentum_atr = TradeDirectionalMomentum(snapshot, direction);
      double setup_quality_score = SetupQualityScore(snapshot, direction);
      signal.trade_directional_momentum_atr = trade_directional_momentum_atr;
      signal.setup_quality_score = setup_quality_score;
      signal.directional_di_separation = DirectionalDISeparation(snapshot, direction);
      signal.directional_rsi_bias = DirectionalRSIBias(snapshot, direction);
      signal.flow_context_score = FlowContextScore(snapshot, direction, setup_quality_score);

      if(!scalping_entry && Daily_Min_Trade_Directional_Momentum_ATR > 0.0 && trade_directional_momentum_atr < Daily_Min_Trade_Directional_Momentum_ATR)
      {
         signal.block_reason = BLOCK_CANDLE_GEOMETRY;
         return false;
      }

      if(Daily_Min_Breakout_Efficiency > 0.0 && snapshot.breakout_efficiency < Daily_Min_Breakout_Efficiency)
      {
         signal.block_reason = BLOCK_NO_BREAKOUT;
         return false;
      }

      if(!scalping_entry && Daily_Min_Setup_Quality_Score > 0.0 && setup_quality_score < Daily_Min_Setup_Quality_Score)
      {
         signal.block_reason = BLOCK_CANDLE_GEOMETRY;
         return false;
      }

      if(Daily_Max_Range_Compression_Ratio > 0.0 && snapshot.range_compression_ratio > Daily_Max_Range_Compression_Ratio)
      {
         signal.block_reason = BLOCK_CANDLE_GEOMETRY;
         return false;
      }

      if(Use_Flow_Context_Filter)
      {
         if(Flow_Min_ADX > 0.0 && snapshot.adx_trigger < Flow_Min_ADX)
         {
            signal.block_reason = BLOCK_NEUTRAL_REGIME;
            return false;
         }

         if(Flow_Min_DI_Separation > 0.0 && signal.directional_di_separation < Flow_Min_DI_Separation)
         {
            signal.block_reason = BLOCK_DIRECTION_FILTER;
            return false;
         }

         if(Flow_Min_RSI_Bias > 0.0 && signal.directional_rsi_bias < Flow_Min_RSI_Bias)
         {
            signal.block_reason = BLOCK_DIRECTION_FILTER;
            return false;
         }

         if(direction == SIGNAL_LONG && snapshot.rsi_trigger > Flow_Max_Long_RSI)
         {
            signal.block_reason = BLOCK_EXCESS_EXTENSION;
            return false;
         }

         if(direction == SIGNAL_SHORT && snapshot.rsi_trigger < Flow_Min_Short_RSI)
         {
            signal.block_reason = BLOCK_EXCESS_EXTENSION;
            return false;
         }

         if(Flow_Min_Context_Score > 0.0 && signal.flow_context_score < Flow_Min_Context_Score)
         {
            signal.block_reason = BLOCK_CANDLE_GEOMETRY;
            return false;
         }
      }

      if(Daily_Require_Macro_Direction)
      {
         if(direction == SIGNAL_LONG && snapshot.macro_close < snapshot.ema_macro)
         {
            signal.block_reason = BLOCK_DIRECTION_FILTER;
            return false;
         }
         if(direction == SIGNAL_SHORT && snapshot.macro_close > snapshot.ema_macro)
         {
            signal.block_reason = BLOCK_DIRECTION_FILTER;
            return false;
         }
      }

      if(Daily_Require_Trigger_EMA_Side)
      {
         if(direction == SIGNAL_LONG && snapshot.trigger_close < snapshot.ema_trigger)
         {
            signal.block_reason = BLOCK_CANDLE_GEOMETRY;
            return false;
         }
         if(direction == SIGNAL_SHORT && snapshot.trigger_close > snapshot.ema_trigger)
         {
            signal.block_reason = BLOCK_CANDLE_GEOMETRY;
            return false;
         }
      }

      double effective_min_body = scalping_entry ? MathMin(min_body, 0.25) : min_body;
      double effective_min_expansion = scalping_entry ? MathMin(min_expansion, 0.35) : min_expansion;
      if(snapshot.body_ratio < effective_min_body || snapshot.expansion_atr < effective_min_expansion)
      {
         signal.block_reason = BLOCK_CANDLE_GEOMETRY;
         return false;
      }

      if(snapshot.impulse_score < Daily_Min_Impulse_Score)
      {
         signal.block_reason = BLOCK_CANDLE_GEOMETRY;
         return false;
      }

      if(max_impulse > 0.0 && snapshot.impulse_score > max_impulse)
      {
         signal.block_reason = BLOCK_CANDLE_GEOMETRY;
         return false;
      }

      double effective_min_volume = scalping_entry ? MathMin(min_volume, 0.75) : min_volume;
      if(snapshot.tick_volume_ratio < effective_min_volume)
      {
         signal.block_reason = BLOCK_LOW_VOLATILITY;
         return false;
      }

      if(max_volume > 0.0 && snapshot.tick_volume_ratio > max_volume)
      {
         signal.block_reason = BLOCK_EXTREME_VOLATILITY;
         return false;
      }

      if(max_macro_distance > 0.0 && MathAbs(snapshot.macro_ema_distance_atr) > max_macro_distance)
      {
         signal.block_reason = BLOCK_EXCESS_EXTENSION;
         return false;
      }

      if(min_breakout > 0.0 && snapshot.breakout_distance_atr < min_breakout)
      {
         signal.block_reason = BLOCK_NO_BREAKOUT;
         return false;
      }

      if(max_breakout > 0.0 && snapshot.breakout_distance_atr > max_breakout)
      {
         signal.block_reason = BLOCK_EXCESS_EXTENSION;
         return false;
      }

      if(snapshot.extension_atr < min_extension || snapshot.extension_atr > max_extension)
      {
         signal.block_reason = BLOCK_EXCESS_EXTENSION;
         return false;
      }

      if(Daily_Min_Trend_Strength_ATR > 0.0 && snapshot.trend_strength_atr < Daily_Min_Trend_Strength_ATR)
      {
         signal.block_reason = BLOCK_NEUTRAL_REGIME;
         return false;
      }

      ENUM_BLOCK_REASON session2_reason = BLOCK_NONE;
      if(!Session2QualityPass(snapshot, session2_reason))
      {
         signal.block_reason = session2_reason;
         return false;
      }

      signal.direction = direction;
      signal.context_profile = profile;
      signal.entry_model = scalping_entry ? scalping_entry_model : "DAILY_BREAKOUT";
      signal.scalping_opportunity_score = scalping_score;
      signal.risk_reward_ratio = profile_rr;
      signal.max_bars_in_trade = profile_max_bars;
      signal.min_progress_r = profile_min_progress;
      signal.sl_buffer_atr = SL_Buffer_ATR;
      signal.trade_management_mode = "PROFILE_FIXED";
      ApplyAdaptiveTradeManagement(snapshot, signal);
      ApplyEntryModelExitTuning(signal);
      ApplyLearnedProductionTuning(snapshot, signal);
      ApplyLearnedStrengthTier(snapshot, signal);
      ApplyLearnedContextTier(snapshot, signal);
      ApplyLearnedContextAdaptation(signal);
      ApplyLearnedHourConviction(snapshot, signal);
      ApplyLearnedRegimeHostility(snapshot, signal);
      ApplyLearnedInstitutionalConfluence(snapshot, signal);
      ApplyLearnedMovementPotential(snapshot, signal);
      ApplyLearnedLossClusterDampening(signal);
      ApplyLearnedLongHorizonAdaptation(snapshot, signal);
      ApplyLearnedConvictionAllocation(snapshot, signal);
      ApplyLearnedConfidencePayoff(snapshot, signal);
      ApplyLearnedContinuationCapture(snapshot, signal);
      ApplyRobustQualityScore(signal);
      if(Use_Hour15_Long_Payoff_Expansion
         && snapshot.trigger_hour == 15
         && signal.direction == SIGNAL_LONG)
      {
         signal.risk_reward_ratio = MathMin(Hour15_Long_Max_RR,
            signal.risk_reward_ratio * Hour15_Long_RR_Multiplier);
         signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, Hour15_Long_Min_Bars);
         signal.trade_management_mode = signal.trade_management_mode + "_H15X";
      }
      else if(Use_Hour15_Long_Expansion_Protection
         && snapshot.trigger_hour == 15
         && signal.direction == SIGNAL_LONG)
      {
         signal.trade_management_mode = signal.trade_management_mode + "_H15X";
      }
      if(Use_Learned_Production_Routing)
      {
         if(Use_Learned_Strength_Score && Learned_Min_Strength_Score > 0.0 && signal.learned_strength_score < Learned_Min_Strength_Score)
         {
            if(LearnedShadowRecoveryPass(snapshot, signal))
            {
               ApplyLearnedRiskMultiplier(snapshot, signal);
               return true;
            }
            signal.block_reason = BLOCK_CANDLE_GEOMETRY;
            return false;
         }

         if(Learned_Reject_STMACD_Defensive && ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"))
         {
            if(LearnedShadowRecoveryPass(snapshot, signal))
            {
               ApplyLearnedRiskMultiplier(snapshot, signal);
               return true;
            }
            signal.block_reason = BLOCK_CANDLE_GEOMETRY;
            return false;
         }

         if(Learned_Reject_RSI_Entries && signal.entry_model == "RSI_EMA200_PULLBACK")
         {
            signal.block_reason = BLOCK_CANDLE_GEOMETRY;
            return false;
         }

         if(signal.entry_model == "RSI_EMA200_PULLBACK"
            && Learned_RSI_Allowed_Strength_Tiers != ""
            && StringFind("," + Learned_RSI_Allowed_Strength_Tiers + ",", "," + signal.learned_strength_tier + ",") < 0)
         {
            signal.block_reason = BLOCK_CANDLE_GEOMETRY;
            return false;
         }

         if(Learned_Max_TickVolume_Ratio > 0.0 && snapshot.tick_volume_ratio >= Learned_Max_TickVolume_Ratio)
         {
            signal.block_reason = BLOCK_EXTREME_VOLATILITY;
            return false;
         }

         if(Learned_Max_ADX > 0.0 && snapshot.adx_trigger >= Learned_Max_ADX)
         {
            signal.block_reason = BLOCK_EXTREME_VOLATILITY;
            return false;
         }

         if(Learned_Max_EMA200_Distance_ATR > 0.0 && DirectionalEMA200Distance(snapshot, signal.direction) >= Learned_Max_EMA200_Distance_ATR)
         {
            signal.block_reason = BLOCK_EXCESS_EXTENSION;
            return false;
         }
      }
      ApplyLearnedRiskMultiplier(snapshot, signal);
      return true;
   }
public:
   SignalResult Evaluate(const MarketSnapshot &snapshot, const ENUM_CAVB_REGIME regime) const
   {
      SignalResult signal;
      ResetSignal(signal);

      if(!snapshot.valid)
      {
         signal.block_reason = BLOCK_DATA_INVALID;
         return signal;
      }

      signal.signal_high = snapshot.trigger_high;
      signal.signal_low = snapshot.trigger_low;
      signal.body_ratio = snapshot.body_ratio;
      signal.expansion_atr = snapshot.expansion_atr;
      signal.close_location = snapshot.close_location;
      signal.extension_atr = snapshot.extension_atr;
      signal.regime_label = CAVB_RegimeToString(regime);

      if(Use_Daily_Opportunity_Mode)
      {
         if(!DailyOpportunityPass(snapshot, regime, signal))
            return signal;

         signal.valid = true;
         signal.block_reason = BLOCK_NONE;
         signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction);
         return signal;
      }

      bool neutral_breakout_allowed = (regime == REGIME_NEUTRAL
         && Allow_Neutral_Regime_Breakouts
         && MathAbs(snapshot.normalized_ema_slope) <= Neutral_Max_Slope_ATR);

      if((regime == REGIME_NEUTRAL || regime == REGIME_UNKNOWN) && !neutral_breakout_allowed)
      {
         signal.block_reason = BLOCK_NEUTRAL_REGIME;
         return signal;
      }

      if(snapshot.body_ratio < Min_Body_Ratio || snapshot.expansion_atr < Min_Expansion_ATR)
      {
         signal.block_reason = BLOCK_CANDLE_GEOMETRY;
         return signal;
      }

      if(Max_Expansion_ATR > 0.0 && snapshot.expansion_atr > Max_Expansion_ATR)
      {
         signal.block_reason = BLOCK_CANDLE_GEOMETRY;
         return signal;
      }

      if(Use_Volume_Filter && snapshot.tick_volume_ratio < Min_TickVolume_Ratio)
      {
         signal.block_reason = BLOCK_LOW_VOLATILITY;
         return signal;
      }

      if(Max_TickVolume_Ratio > 0.0 && snapshot.tick_volume_ratio > Max_TickVolume_Ratio)
      {
         signal.block_reason = BLOCK_EXTREME_VOLATILITY;
         return signal;
      }

      if(Max_Impulse_Score > 0.0 && snapshot.impulse_score > Max_Impulse_Score)
      {
         signal.block_reason = BLOCK_CANDLE_GEOMETRY;
         return signal;
      }

      if(Max_Macro_EMA_Distance_ATR > 0.0 && MathAbs(snapshot.macro_ema_distance_atr) > Max_Macro_EMA_Distance_ATR)
      {
         signal.block_reason = BLOCK_EXCESS_EXTENSION;
         return signal;
      }

      ENUM_BLOCK_REASON session2_reason = BLOCK_NONE;
      if(!Session2QualityPass(snapshot, session2_reason))
      {
         signal.block_reason = session2_reason;
         return signal;
      }

      if(snapshot.extension_atr < Min_Extension_ATR || snapshot.extension_atr > Max_Extension_ATR)
      {
         signal.block_reason = BLOCK_EXCESS_EXTENSION;
         return signal;
      }

      ENUM_BLOCK_REASON geometry_reason = BLOCK_NONE;

      if(regime == REGIME_LONG)
      {
         signal.direction = SIGNAL_LONG;
         if(!LongGeometryPass(snapshot, geometry_reason))
         {
            signal.block_reason = geometry_reason;
            return signal;
         }

         if(!BreakoutLongPass(snapshot))
         {
            signal.block_reason = BLOCK_NO_BREAKOUT;
            return signal;
         }
      }
      else if(regime == REGIME_SHORT)
      {
         signal.direction = SIGNAL_SHORT;
         if(!ShortGeometryPass(snapshot, geometry_reason))
         {
            signal.block_reason = geometry_reason;
            return signal;
         }

         if(!BreakoutShortPass(snapshot))
         {
            signal.block_reason = BLOCK_NO_BREAKOUT;
            return signal;
         }
      }
      else if(neutral_breakout_allowed)
      {
         if(!NeutralQualityPass(snapshot, geometry_reason))
         {
            signal.block_reason = geometry_reason;
            return signal;
         }

         bool long_breakout = BreakoutLongPass(snapshot);
         bool short_breakout = BreakoutShortPass(snapshot);

         if(Trade_Direction_Filter == SIGNAL_LONG)
            short_breakout = false;
         if(Trade_Direction_Filter == SIGNAL_SHORT)
            long_breakout = false;

         if(long_breakout)
         {
            signal.direction = SIGNAL_LONG;
            if(!LongGeometryPass(snapshot, geometry_reason))
            {
               signal.block_reason = geometry_reason;
               return signal;
            }
         }
         else if(short_breakout)
         {
            signal.direction = SIGNAL_SHORT;
            if(!ShortGeometryPass(snapshot, geometry_reason))
            {
               signal.block_reason = geometry_reason;
               return signal;
            }
         }
         else
         {
            signal.block_reason = BLOCK_NO_BREAKOUT;
            return signal;
         }
      }

      if(Trade_Direction_Filter != SIGNAL_NONE && signal.direction != Trade_Direction_Filter)
      {
         signal.block_reason = BLOCK_DIRECTION_FILTER;
         signal.valid = false;
         return signal;
      }

      signal.valid = true;
      signal.block_reason = BLOCK_NONE;
      signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction);
      return signal;
   }
};

#endif









































