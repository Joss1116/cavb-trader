#ifndef CAVB_MEAN_REVERSION_ENGINE_MQH
#define CAVB_MEAN_REVERSION_ENGINE_MQH

#include "Config.mqh"
#include "Types.mqh"
#include "Utils.mqh"

class CAVBMeanReversionEngine
{
public:
   SignalResult EvaluateShadow(const MarketSnapshot &snapshot) const
   {
      SignalResult signal;
      ZeroMemory(signal);
      signal.valid = false;
      signal.direction = SIGNAL_NONE;
      signal.block_reason = BLOCK_NEUTRAL_REGIME;

      if(!Use_Mean_Reversion_Shadow || !snapshot.valid || snapshot.atr_trigger <= 0.0)
         return signal;

      bool range_context = snapshot.adx_trigger <= Mean_Reversion_Max_ADX
         && snapshot.ema_alignment_score == 0.0
         && snapshot.bollinger_width_atr >= Mean_Reversion_Min_Bollinger_Width_ATR
         && snapshot.bollinger_width_atr <= Mean_Reversion_Max_Bollinger_Width_ATR
         && snapshot.tick_volume_ratio >= Mean_Reversion_Min_TickVolume_Ratio
         && snapshot.tick_volume_ratio <= Mean_Reversion_Max_TickVolume_Ratio
         && snapshot.expansion_atr <= Mean_Reversion_Max_Expansion_ATR;
      if(!range_context)
         return signal;

      bool long_rejection = snapshot.trigger_low <= snapshot.bollinger_lower
         && snapshot.trigger_close > snapshot.bollinger_lower
         && snapshot.rsi_trigger <= Mean_Reversion_Long_Max_RSI
         && snapshot.lower_wick_ratio >= Mean_Reversion_Min_Rejection_Wick_Ratio
         && snapshot.close_location >= 0.45;
      bool short_rejection = snapshot.trigger_high >= snapshot.bollinger_upper
         && snapshot.trigger_close < snapshot.bollinger_upper
         && snapshot.rsi_trigger >= Mean_Reversion_Short_Min_RSI
         && snapshot.upper_wick_ratio >= Mean_Reversion_Min_Rejection_Wick_Ratio
         && snapshot.close_location <= 0.55;

      if(long_rejection)
         signal.direction = SIGNAL_LONG;
      else if(short_rejection)
         signal.direction = SIGNAL_SHORT;
      else
         return signal;

      double entry = signal.direction == SIGNAL_LONG ? snapshot.ask : snapshot.bid;
      double stop = signal.direction == SIGNAL_LONG
         ? snapshot.trigger_low - snapshot.atr_trigger * Mean_Reversion_SL_Buffer_ATR
         : snapshot.trigger_high + snapshot.atr_trigger * Mean_Reversion_SL_Buffer_ATR;
      double stop_distance = MathAbs(entry - stop);
      double target_distance = MathAbs(snapshot.ema_trigger - entry);
      if(stop_distance <= 0.0 || target_distance <= 0.0)
         return signal;

      signal.risk_reward_ratio = MathMax(Mean_Reversion_Min_RR,
         MathMin(Mean_Reversion_Max_RR, target_distance / stop_distance));
      double directional_structure = signal.direction == SIGNAL_LONG
         ? snapshot.market_structure_score
         : -snapshot.market_structure_score;
      double rsi_extreme = signal.direction == SIGNAL_LONG
         ? MathMax(0.0, 50.0 - snapshot.rsi_trigger) / 10.0
         : MathMax(0.0, snapshot.rsi_trigger - 50.0) / 10.0;
      double rejection = signal.direction == SIGNAL_LONG ? snapshot.lower_wick_ratio : snapshot.upper_wick_ratio;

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
      signal.setup_quality_score = rsi_extreme + rejection * 2.0
         + MathMax(0.0, directional_structure) * 0.5
         + MathMax(0.0, 1.0 - snapshot.adx_trigger / MathMax(Mean_Reversion_Max_ADX, 1.0));
      signal.directional_di_separation = signal.direction == SIGNAL_LONG
         ? snapshot.plus_di_trigger - snapshot.minus_di_trigger
         : snapshot.minus_di_trigger - snapshot.plus_di_trigger;
      signal.directional_rsi_bias = rsi_extreme;
      signal.flow_context_score = snapshot.flow_pressure_score;
      signal.entry_model = "MEAN_REVERSION";
      signal.scalping_opportunity_score = signal.setup_quality_score;
      signal.trade_management_mode = "SHADOW_RANGE_MEAN_REVERSION";
      signal.sl_buffer_atr = Mean_Reversion_SL_Buffer_ATR;
      signal.risk_multiplier = 1.0;
      signal.max_bars_in_trade = Mean_Reversion_Max_Bars_In_Trade;
      signal.context_profile = "RANGE_SHADOW";
      signal.regime_label = "RANGE_MEAN_REVERSION";
      signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction) + "_MR";
      return signal;
   }
};

#endif
