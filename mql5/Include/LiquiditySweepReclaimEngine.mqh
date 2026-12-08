#ifndef CAVB_LIQUIDITY_SWEEP_RECLAIM_ENGINE_MQH
#define CAVB_LIQUIDITY_SWEEP_RECLAIM_ENGINE_MQH

#include "Config.mqh"
#include "Types.mqh"
#include "Utils.mqh"

class CAVBLiquiditySweepReclaimEngine
{
private:
   bool HourAllowed(const int hour) const
   {
      if(StringLen(Liquidity_Sweep_Reclaim_Allowed_Hours) <= 0)
         return true;

      string normalized = "," + Liquidity_Sweep_Reclaim_Allowed_Hours + ",";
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

      if(!Use_Liquidity_Sweep_Reclaim_Shadow || !snapshot.valid || snapshot.atr_trigger <= 0.0)
         return signal;
      if(!HourAllowed(snapshot.trigger_hour)
         || snapshot.liquidity_sweep_atr < Liquidity_Sweep_Reclaim_Min_Sweep_ATR
         || (Liquidity_Sweep_Reclaim_Max_Sweep_ATR > 0.0
            && snapshot.liquidity_sweep_atr > Liquidity_Sweep_Reclaim_Max_Sweep_ATR)
         || snapshot.tick_volume_ratio < Liquidity_Sweep_Reclaim_Min_Volume_Ratio
         || (Liquidity_Sweep_Reclaim_Max_Volume_Ratio > 0.0
            && snapshot.tick_volume_ratio > Liquidity_Sweep_Reclaim_Max_Volume_Ratio)
         || snapshot.adx_trigger < Liquidity_Sweep_Reclaim_Min_ADX
         || (Liquidity_Sweep_Reclaim_Max_ADX > 0.0 && snapshot.adx_trigger > Liquidity_Sweep_Reclaim_Max_ADX)
         || snapshot.expansion_atr > Liquidity_Sweep_Reclaim_Max_Expansion_ATR)
         return signal;

      bool long_reclaim = snapshot.liquidity_sweep_direction > 0.0
         && snapshot.trigger_close > snapshot.breakout_low
         && snapshot.lower_wick_ratio >= Liquidity_Sweep_Reclaim_Min_Wick_Ratio
         && snapshot.close_location >= Liquidity_Sweep_Reclaim_Min_Close_Location;
      bool short_reclaim = snapshot.liquidity_sweep_direction < 0.0
         && snapshot.trigger_close < snapshot.breakout_high
         && snapshot.upper_wick_ratio >= Liquidity_Sweep_Reclaim_Min_Wick_Ratio
         && snapshot.close_location <= 1.0 - Liquidity_Sweep_Reclaim_Min_Close_Location;

      if(long_reclaim)
         signal.direction = SIGNAL_LONG;
      else if(short_reclaim)
         signal.direction = SIGNAL_SHORT;
      else
         return signal;

      if(Liquidity_Sweep_Reclaim_Direction_Filter != SIGNAL_NONE
         && signal.direction != Liquidity_Sweep_Reclaim_Direction_Filter)
      {
         signal.direction = SIGNAL_NONE;
         return signal;
      }

      double directional_structure = signal.direction == SIGNAL_LONG
         ? snapshot.market_structure_score
         : -snapshot.market_structure_score;
      if(directional_structure < Liquidity_Sweep_Reclaim_Min_Directional_Structure)
         return signal;

      double directional_di = signal.direction == SIGNAL_LONG
         ? snapshot.plus_di_trigger - snapshot.minus_di_trigger
         : snapshot.minus_di_trigger - snapshot.plus_di_trigger;
      if(directional_di < Liquidity_Sweep_Reclaim_Min_DI_Separation)
         return signal;

      double directional_momentum = signal.direction == SIGNAL_LONG
         ? snapshot.two_bar_momentum_atr
         : -snapshot.two_bar_momentum_atr;
      double rejection_wick = signal.direction == SIGNAL_LONG
         ? snapshot.lower_wick_ratio
         : snapshot.upper_wick_ratio;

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
         + snapshot.liquidity_sweep_atr * 2.5
         + rejection_wick
         + MathMax(0.0, directional_structure) * 0.40
         + MathMax(0.0, directional_di) / 30.0
         + MathMin(snapshot.tick_volume_ratio, 2.0) * 0.20;
      signal.directional_di_separation = directional_di;
      signal.directional_rsi_bias = signal.direction == SIGNAL_LONG
         ? (snapshot.rsi_trigger - 50.0) / 50.0
         : (50.0 - snapshot.rsi_trigger) / 50.0;
      signal.flow_context_score = snapshot.institutional_flow_score;
      signal.entry_model = "LIQUIDITY_SWEEP_RECLAIM";
      signal.scalping_opportunity_score = signal.setup_quality_score;
      signal.trade_management_mode = "SHADOW_LIQUIDITY_SWEEP_RECLAIM";
      signal.sl_buffer_atr = Liquidity_Sweep_Reclaim_SL_Buffer_ATR;
      signal.risk_multiplier = MathMax(0.0, Liquidity_Sweep_Reclaim_Risk_Multiplier);
      signal.risk_reward_ratio = Liquidity_Sweep_Reclaim_RR;
      signal.trigger_hour = snapshot.trigger_hour;
      signal.max_bars_in_trade = Liquidity_Sweep_Reclaim_Max_Bars;
      signal.min_progress_r = 0.0;
      signal.context_profile = "LIQUIDITY_SWEEP_RECLAIM_SHADOW";
      signal.regime_label = signal.direction == SIGNAL_LONG ? "SELL_SIDE_SWEEP_RECLAIM" : "BUY_SIDE_SWEEP_RECLAIM";
      signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction) + "_LSR";
      return signal;
   }

   SignalResult EvaluateEntry(const MarketSnapshot &snapshot) const
   {
      SignalResult signal;
      ZeroMemory(signal);
      signal.valid = false;
      signal.direction = SIGNAL_NONE;
      signal.block_reason = BLOCK_NO_BREAKOUT;

      if(!Enable_Liquidity_Sweep_Reclaim_Entries)
         return signal;

      signal = EvaluateShadow(snapshot);
      if(signal.valid)
      {
         double directional_daily_return = signal.direction == SIGNAL_LONG
            ? snapshot.daily_return_atr
            : -snapshot.daily_return_atr;
         if(Use_Liquidity_Sweep_Reclaim_Regime_Selector
            && (signal.directional_di_separation < Liquidity_Sweep_Reclaim_Entry_Min_DI_Separation
               || directional_daily_return > Liquidity_Sweep_Reclaim_Max_Directional_Daily_Return_ATR))
         {
            if(Liquidity_Sweep_Reclaim_Regime_Fallback_Risk_Multiplier <= 0.0)
            {
               signal.valid = false;
               signal.block_reason = directional_daily_return > Liquidity_Sweep_Reclaim_Max_Directional_Daily_Return_ATR
                  ? BLOCK_EXCESS_EXTENSION
                  : BLOCK_NEUTRAL_REGIME;
               return signal;
            }
            signal.risk_multiplier = Liquidity_Sweep_Reclaim_Regime_Fallback_Risk_Multiplier;
            signal.context_profile = "LIQUIDITY_SWEEP_RECLAIM_CAUTION";
         }
         signal.trade_management_mode = "LIQUIDITY_SWEEP_RECLAIM";
         if(signal.context_profile != "LIQUIDITY_SWEEP_RECLAIM_CAUTION")
            signal.context_profile = "LIQUIDITY_SWEEP_RECLAIM";
      }
      return signal;
   }
};

#endif
