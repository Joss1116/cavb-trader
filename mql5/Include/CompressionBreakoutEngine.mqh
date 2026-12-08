#ifndef CAVB_COMPRESSION_BREAKOUT_ENGINE_MQH
#define CAVB_COMPRESSION_BREAKOUT_ENGINE_MQH

#include "Config.mqh"
#include "Types.mqh"
#include "Utils.mqh"

class CAVBCompressionBreakoutEngine
{
private:
   bool HourAllowed(const int hour) const
   {
      if(StringLen(Compression_Allowed_Hours) <= 0)
         return true;

      string normalized = "," + Compression_Allowed_Hours + ",";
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
      signal.block_reason = BLOCK_NO_BREAKOUT;

      if(!Use_Compression_Breakout_Shadow || !snapshot.valid || !HourAllowed(snapshot.trigger_hour))
         return signal;

      bool compressed = snapshot.bollinger_width_atr > 0.0
         && snapshot.bollinger_width_atr <= Compression_Max_Bollinger_Width_ATR
         && snapshot.range_compression_ratio > 0.0
         && snapshot.range_compression_ratio <= Compression_Max_Range_Ratio;
      bool impulse = snapshot.breakout_distance_atr >= Compression_Min_Breakout_ATR
         && snapshot.expansion_atr >= Compression_Min_Expansion_ATR
         && snapshot.body_ratio >= Compression_Min_Body_Ratio
         && snapshot.tick_volume_ratio >= Compression_Min_TickVolume_Ratio
         && (Compression_Max_TickVolume_Ratio <= 0.0 || snapshot.tick_volume_ratio <= Compression_Max_TickVolume_Ratio)
         && (Compression_Min_ADX <= 0.0 || snapshot.adx_trigger >= Compression_Min_ADX)
         && (Compression_Max_ADX <= 0.0 || snapshot.adx_trigger <= Compression_Max_ADX);
      if(!compressed || !impulse)
         return signal;

      if(snapshot.trigger_close > snapshot.breakout_high && snapshot.close_location >= 0.62)
         signal.direction = SIGNAL_LONG;
      else if(snapshot.trigger_close < snapshot.breakout_low && snapshot.close_location <= 0.38)
         signal.direction = SIGNAL_SHORT;
      else
         return signal;

      if(Compression_Direction_Filter != SIGNAL_NONE
         && signal.direction != Compression_Direction_Filter)
      {
         signal.direction = SIGNAL_NONE;
         return signal;
      }

      double directional_ema = signal.direction == SIGNAL_LONG
         ? snapshot.ema_alignment_score
         : -snapshot.ema_alignment_score;
      if(Compression_Require_EMA_Alignment && directional_ema < 0.0)
         return signal;

      double directional_structure = signal.direction == SIGNAL_LONG
         ? snapshot.market_structure_score
         : -snapshot.market_structure_score;
      signal.setup_quality_score = snapshot.breakout_distance_atr
         + snapshot.expansion_atr
         + snapshot.body_ratio
         + MathMin(snapshot.tick_volume_ratio, 2.0) * 0.25
         + MathMax(0.0, directional_structure) * 0.50
         + MathMax(0.0, directional_ema) * 0.35;
      signal.valid = true;
      signal.block_reason = BLOCK_NONE;
      signal.signal_high = snapshot.trigger_high;
      signal.signal_low = snapshot.trigger_low;
      signal.body_ratio = snapshot.body_ratio;
      signal.expansion_atr = snapshot.expansion_atr;
      signal.close_location = snapshot.close_location;
      signal.extension_atr = snapshot.extension_atr;
      signal.trade_directional_momentum_atr = signal.direction == SIGNAL_LONG
         ? snapshot.two_bar_momentum_atr
         : -snapshot.two_bar_momentum_atr;
      signal.directional_di_separation = signal.direction == SIGNAL_LONG
         ? snapshot.plus_di_trigger - snapshot.minus_di_trigger
         : snapshot.minus_di_trigger - snapshot.plus_di_trigger;
      signal.directional_rsi_bias = signal.direction == SIGNAL_LONG
         ? (snapshot.rsi_trigger - 50.0) / 50.0
         : (50.0 - snapshot.rsi_trigger) / 50.0;
      signal.flow_context_score = snapshot.flow_pressure_score;
      signal.entry_model = "COMPRESSION_BREAKOUT";
      signal.scalping_opportunity_score = signal.setup_quality_score;
      signal.trade_management_mode = "SHADOW_COMPRESSION_BREAKOUT";
      signal.sl_buffer_atr = Compression_SL_Buffer_ATR;
      signal.risk_multiplier = 1.0;
      signal.risk_reward_ratio = Compression_Risk_Reward_Ratio;
      signal.trigger_hour = snapshot.trigger_hour;
      signal.max_bars_in_trade = Compression_Max_Bars_In_Trade;
      signal.min_progress_r = 0.0;
      signal.context_profile = "COMPRESSION_SHADOW";
      signal.regime_label = "COMPRESSION_BREAKOUT";
      signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction) + "_CB";
      return signal;
   }

   SignalResult EvaluateEntry(const MarketSnapshot &snapshot) const
   {
      SignalResult signal;
      ZeroMemory(signal);
      signal.valid = false;
      signal.direction = SIGNAL_NONE;
      signal.block_reason = BLOCK_NO_BREAKOUT;

      if(!Enable_Compression_Breakout_Entries)
         return signal;

      signal = EvaluateShadow(snapshot);
      if(signal.valid)
      {
         signal.trade_management_mode = "COMPRESSION_BREAKOUT_SELECTIVE";
         signal.context_profile = "COMPRESSION_BREAKOUT";
      }
      return signal;
   }
};

#endif
