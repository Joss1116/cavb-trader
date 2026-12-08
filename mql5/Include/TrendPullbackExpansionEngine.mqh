#ifndef CAVB_TREND_PULLBACK_EXPANSION_ENGINE_MQH
#define CAVB_TREND_PULLBACK_EXPANSION_ENGINE_MQH

#include "Config.mqh"
#include "Types.mqh"
#include "Utils.mqh"

class CAVBTrendPullbackExpansionEngine
{
private:
   bool HourAllowed(const int hour) const
   {
      if(StringLen(Trend_Pullback_Expansion_Allowed_Hours) <= 0)
         return true;

      string normalized = "," + Trend_Pullback_Expansion_Allowed_Hours + ",";
      StringReplace(normalized, " ", "");
      return StringFind(normalized, "," + IntegerToString(hour) + ",") >= 0;
   }

public:
   SignalResult EvaluateShadow(const MarketSnapshot &snapshot) const
   {
      SignalResult signal;
      ZeroMemory(signal);
      signal.valid = false;
      signal.direction = SIGNAL_NONE;
      signal.block_reason = BLOCK_DIRECTION_FILTER;

      if(!Use_Trend_Pullback_Expansion_Shadow || !snapshot.valid || snapshot.atr_trigger <= 0.0)
         return signal;
      if(snapshot.adx_trigger < Trend_Pullback_Expansion_Min_ADX
         || (Trend_Pullback_Expansion_Max_ADX > 0.0 && snapshot.adx_trigger > Trend_Pullback_Expansion_Max_ADX)
         || snapshot.tick_volume_ratio < Trend_Pullback_Expansion_Min_Volume_Ratio
         || snapshot.tick_volume_ratio > Trend_Pullback_Expansion_Max_Volume_Ratio
         || (Trend_Pullback_Expansion_Max_Bollinger_Width_ATR > 0.0
            && snapshot.bollinger_width_atr > Trend_Pullback_Expansion_Max_Bollinger_Width_ATR)
         || snapshot.expansion_atr > Trend_Pullback_Expansion_Max_Expansion_ATR)
         return signal;

      double tolerance = snapshot.atr_trigger * Trend_Pullback_Expansion_EMA_Tolerance_ATR;
      bool long_trend = snapshot.ema_alignment_score > 0.0;
      bool short_trend = snapshot.ema_alignment_score < 0.0;
      bool long_touch_20 = snapshot.trigger_low <= snapshot.ema_trigger + tolerance
         && snapshot.trigger_close > snapshot.ema_trigger;
      bool long_touch_50 = snapshot.trigger_low <= snapshot.ema50_trigger + tolerance
         && snapshot.trigger_close > snapshot.ema50_trigger;
      bool short_touch_20 = snapshot.trigger_high >= snapshot.ema_trigger - tolerance
         && snapshot.trigger_close < snapshot.ema_trigger;
      bool short_touch_50 = snapshot.trigger_high >= snapshot.ema50_trigger - tolerance
         && snapshot.trigger_close < snapshot.ema50_trigger;
      bool bullish_recovery = snapshot.trigger_close > snapshot.trigger_open && snapshot.close_location >= 0.55;
      bool bearish_recovery = snapshot.trigger_close < snapshot.trigger_open && snapshot.close_location <= 0.45;

      if(long_trend && (long_touch_20 || long_touch_50) && bullish_recovery
         && snapshot.rsi_trigger >= Trend_Pullback_Expansion_Long_RSI_Min
         && snapshot.rsi_trigger <= Trend_Pullback_Expansion_Long_RSI_Max)
         signal.direction = SIGNAL_LONG;
      else if(short_trend && (short_touch_20 || short_touch_50) && bearish_recovery
         && snapshot.rsi_trigger >= Trend_Pullback_Expansion_Short_RSI_Min
         && snapshot.rsi_trigger <= Trend_Pullback_Expansion_Short_RSI_Max)
         signal.direction = SIGNAL_SHORT;
      else
         return signal;

      if(Trend_Pullback_Expansion_Direction_Filter != SIGNAL_NONE
         && signal.direction != Trend_Pullback_Expansion_Direction_Filter)
      {
         signal.direction = SIGNAL_NONE;
         return signal;
      }

      double directional_structure = signal.direction == SIGNAL_LONG
         ? snapshot.market_structure_score
         : -snapshot.market_structure_score;
      if(directional_structure < Trend_Pullback_Expansion_Min_Directional_Structure)
         return signal;

      double directional_di = signal.direction == SIGNAL_LONG
         ? snapshot.plus_di_trigger - snapshot.minus_di_trigger
         : snapshot.minus_di_trigger - snapshot.plus_di_trigger;
      double directional_momentum = signal.direction == SIGNAL_LONG
         ? snapshot.two_bar_momentum_atr
         : -snapshot.two_bar_momentum_atr;
      double ema50_distance = MathAbs(snapshot.trigger_close - snapshot.ema50_trigger) / snapshot.atr_trigger;

      signal.valid = true;
      signal.block_reason = BLOCK_NONE;
      signal.signal_high = snapshot.trigger_high;
      signal.signal_low = snapshot.trigger_low;
      signal.body_ratio = snapshot.body_ratio;
      signal.expansion_atr = snapshot.expansion_atr;
      signal.close_location = snapshot.close_location;
      signal.extension_atr = snapshot.extension_atr;
      signal.trade_directional_momentum_atr = directional_momentum;
      signal.setup_quality_score = 2.0
         + MathMax(0.0, directional_di) / 25.0
         + MathMax(0.0, directional_structure) * 0.50
         + MathMax(0.0, directional_momentum) * 0.50
         + MathMax(0.0, 1.0 - ema50_distance) * 0.40;
      signal.directional_di_separation = directional_di;
      signal.directional_rsi_bias = signal.direction == SIGNAL_LONG
         ? (snapshot.rsi_trigger - 50.0) / 50.0
         : (50.0 - snapshot.rsi_trigger) / 50.0;
      signal.flow_context_score = snapshot.flow_pressure_score;
      signal.entry_model = "TREND_PULLBACK_EXPANSION";
      signal.scalping_opportunity_score = signal.setup_quality_score;
      signal.trade_management_mode = "SHADOW_TREND_PULLBACK_EMA20_50";
      signal.sl_buffer_atr = Trend_Pullback_Expansion_SL_Buffer_ATR;
      signal.risk_multiplier = MathMax(0.0, Trend_Pullback_Expansion_Risk_Multiplier);
      signal.risk_reward_ratio = Trend_Pullback_Expansion_RR;
      signal.trigger_hour = snapshot.trigger_hour;
      signal.max_bars_in_trade = Trend_Pullback_Expansion_Max_Bars;
      signal.context_profile = "TREND_PULLBACK_SHADOW";
      signal.regime_label = signal.direction == SIGNAL_LONG ? "TREND_UP_PULLBACK" : "TREND_DOWN_PULLBACK";
      signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction) + "_TPX";
      return signal;
   }

   SignalResult EvaluateEntry(const MarketSnapshot &snapshot) const
   {
      SignalResult signal;
      ZeroMemory(signal);
      signal.valid = false;
      signal.direction = SIGNAL_NONE;
      signal.block_reason = BLOCK_DIRECTION_FILTER;

      if(!Enable_Trend_Pullback_Expansion_Entries || !HourAllowed(snapshot.trigger_hour))
         return signal;

      signal = EvaluateShadow(snapshot);
      if(signal.valid)
      {
         signal.trade_management_mode = "TREND_PULLBACK_EMA20_50_EXPANSION";
         signal.context_profile = "TREND_PULLBACK_EXPANSION";
      }
      return signal;
   }
};

#endif
