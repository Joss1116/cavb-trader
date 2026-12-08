#ifndef CAVB_COMPRESSION_RETEST_ENGINE_MQH
#define CAVB_COMPRESSION_RETEST_ENGINE_MQH

#include "Config.mqh"
#include "Types.mqh"
#include "Utils.mqh"

class CAVBCompressionRetestEngine
{
private:
   bool m_pending;
   ENUM_SIGNAL_DIRECTION m_direction;
   double m_level;
   datetime m_arm_time;
   int m_age_bars;

   bool HourAllowed(const int hour) const
   {
      if(StringLen(Compression_Retest_Allowed_Hours) <= 0)
         return true;
      string normalized = "," + Compression_Retest_Allowed_Hours + ",";
      StringReplace(normalized, " ", "");
      return StringFind(normalized, "," + IntegerToString(hour) + ",") >= 0;
   }

   void Clear()
   {
      m_pending = false;
      m_direction = SIGNAL_NONE;
      m_level = 0.0;
      m_arm_time = 0;
      m_age_bars = 0;
   }

   void ArmFromBreakout(const MarketSnapshot &snapshot)
   {
      if(snapshot.breakout_distance_atr < Compression_Retest_Min_Breakout_ATR
         || snapshot.expansion_atr < Compression_Retest_Min_Arm_Expansion_ATR
         || snapshot.body_ratio < Compression_Retest_Min_Arm_Body_Ratio
         || snapshot.tick_volume_ratio < Compression_Retest_Min_Volume_Ratio)
         return;

      if(snapshot.trigger_close > snapshot.breakout_high && snapshot.close_location >= 0.62)
      {
         m_pending = true;
         m_direction = SIGNAL_LONG;
         m_level = snapshot.breakout_high;
      }
      else if(snapshot.trigger_close < snapshot.breakout_low && snapshot.close_location <= 0.38)
      {
         m_pending = true;
         m_direction = SIGNAL_SHORT;
         m_level = snapshot.breakout_low;
      }
      else
         return;

      m_arm_time = snapshot.time;
      m_age_bars = 0;
   }

public:
   CAVBCompressionRetestEngine()
   {
      Clear();
   }

   SignalResult EvaluateShadow(const MarketSnapshot &snapshot)
   {
      SignalResult signal;
      ZeroMemory(signal);
      signal.valid = false;
      signal.direction = SIGNAL_NONE;
      signal.block_reason = BLOCK_NO_BREAKOUT;

      if(!Use_Compression_Retest_Shadow || !snapshot.valid || snapshot.atr_trigger <= 0.0)
         return signal;

      if(m_pending && snapshot.time > m_arm_time)
      {
         m_age_bars++;
         double tolerance = snapshot.atr_trigger * Compression_Retest_Level_Tolerance_ATR;
         bool long_retest = m_direction == SIGNAL_LONG
            && snapshot.trigger_low <= m_level + tolerance
            && snapshot.trigger_close > m_level
            && snapshot.trigger_close > snapshot.trigger_open
            && snapshot.close_location >= Compression_Retest_Min_Close_Location;
         bool short_retest = m_direction == SIGNAL_SHORT
            && snapshot.trigger_high >= m_level - tolerance
            && snapshot.trigger_close < m_level
            && snapshot.trigger_close < snapshot.trigger_open
            && snapshot.close_location <= 1.0 - Compression_Retest_Min_Close_Location;

         double confirmation_di = m_direction == SIGNAL_LONG
            ? snapshot.plus_di_trigger - snapshot.minus_di_trigger
            : snapshot.minus_di_trigger - snapshot.plus_di_trigger;
         if((long_retest || short_retest)
            && (snapshot.tick_volume_ratio < Compression_Retest_Min_Confirmation_Volume_Ratio
               || confirmation_di < Compression_Retest_Min_Confirmation_DI))
         {
            Clear();
            return signal;
         }

         if((long_retest || short_retest)
            && HourAllowed(snapshot.trigger_hour)
            && snapshot.adx_trigger >= Compression_Retest_Min_ADX
            && (Compression_Retest_Max_ADX <= 0.0 || snapshot.adx_trigger <= Compression_Retest_Max_ADX))
         {
            double directional_structure = m_direction == SIGNAL_LONG
               ? snapshot.market_structure_score
               : -snapshot.market_structure_score;
            if(directional_structure >= Compression_Retest_Min_Directional_Structure)
            {
               double directional_di = confirmation_di;
               double directional_momentum = m_direction == SIGNAL_LONG
                  ? snapshot.two_bar_momentum_atr
                  : -snapshot.two_bar_momentum_atr;
               signal.valid = true;
               signal.direction = m_direction;
               signal.block_reason = BLOCK_NONE;
               signal.signal_high = snapshot.trigger_high;
               signal.signal_low = snapshot.trigger_low;
               signal.body_ratio = snapshot.body_ratio;
               signal.expansion_atr = snapshot.expansion_atr;
               signal.close_location = snapshot.close_location;
               signal.extension_atr = snapshot.extension_atr;
               signal.trade_directional_momentum_atr = directional_momentum;
               signal.setup_quality_score = 2.0
                  + snapshot.body_ratio
                  + MathMax(0.0, directional_structure) * 0.50
                  + MathMax(0.0, directional_di) / 30.0
                  + MathMin(snapshot.tick_volume_ratio, 2.0) * 0.20;
               signal.directional_di_separation = directional_di;
               signal.directional_rsi_bias = m_direction == SIGNAL_LONG
                  ? (snapshot.rsi_trigger - 50.0) / 50.0
                  : (50.0 - snapshot.rsi_trigger) / 50.0;
               signal.flow_context_score = snapshot.flow_pressure_score;
               signal.entry_model = "COMPRESSION_RETEST";
               signal.scalping_opportunity_score = signal.setup_quality_score;
               signal.trade_management_mode = "SHADOW_COMPRESSION_RETEST";
               signal.sl_buffer_atr = Compression_Retest_SL_Buffer_ATR;
               signal.risk_multiplier = Compression_Retest_Risk_Multiplier;
               signal.risk_reward_ratio = Compression_Retest_RR;
               signal.trigger_hour = snapshot.trigger_hour;
               signal.max_bars_in_trade = Compression_Retest_Max_Bars_In_Trade;
               signal.min_progress_r = 0.0;
               signal.context_profile = "COMPRESSION_RETEST_SHADOW";
               signal.regime_label = m_direction == SIGNAL_LONG ? "BREAKOUT_RETEST_LONG" : "BREAKOUT_RETEST_SHORT";
               signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction) + "_CRT";
               Clear();
               return signal;
            }
         }

         if(m_age_bars >= MathMax(1, Compression_Retest_Max_Wait_Bars))
            Clear();
      }

      if(!m_pending)
         ArmFromBreakout(snapshot);
      return signal;
   }

   SignalResult EvaluateEntry(const MarketSnapshot &snapshot)
   {
      SignalResult signal = EvaluateShadow(snapshot);
      if(!Enable_Compression_Retest_Entries)
      {
         signal.valid = false;
         signal.direction = SIGNAL_NONE;
         return signal;
      }
      if(signal.valid)
      {
         signal.trade_management_mode = "COMPRESSION_RETEST";
         signal.context_profile = "COMPRESSION_RETEST";
      }
      return signal;
   }
};

#endif
