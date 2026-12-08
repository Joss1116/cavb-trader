#ifndef CAVB_STMACD_CONFIRMATION_ENGINE_MQH
#define CAVB_STMACD_CONFIRMATION_ENGINE_MQH

#include "Config.mqh"
#include "Types.mqh"
#include "Utils.mqh"

class CAVBSTMACDConfirmationEngine
{
private:
   bool m_pending;
   datetime m_arm_time;
   ENUM_SIGNAL_DIRECTION m_direction;
   SignalResult m_original;
   string m_last_decision;

   void Clear()
   {
      m_pending = false;
      m_arm_time = 0;
      m_direction = SIGNAL_NONE;
      ZeroMemory(m_original);
   }

public:
   CAVBSTMACDConfirmationEngine()
   {
      m_last_decision = "";
      Clear();
   }

   void Arm(const MarketSnapshot &snapshot, const SignalResult &signal)
   {
      if(!Use_STMACD_Delayed_Confirmation_Shadow || m_pending)
         return;
      m_pending = true;
      m_arm_time = snapshot.time;
      m_direction = signal.direction;
      m_original = signal;
      m_last_decision = "ARMED";
   }

   string LastDecision() const
   {
      return m_last_decision;
   }

   SignalResult EvaluateShadow(const MarketSnapshot &snapshot)
   {
      SignalResult signal;
      ZeroMemory(signal);
      signal.valid = false;
      signal.direction = SIGNAL_NONE;
      signal.block_reason = BLOCK_CANDLE_GEOMETRY;
      m_last_decision = "";

      if(!Use_STMACD_Delayed_Confirmation_Shadow || !m_pending || snapshot.time <= m_arm_time)
         return signal;

      double directional_di = m_direction == SIGNAL_LONG
         ? snapshot.plus_di_trigger - snapshot.minus_di_trigger
         : snapshot.minus_di_trigger - snapshot.plus_di_trigger;
      double directional_momentum = m_direction == SIGNAL_LONG
         ? snapshot.two_bar_momentum_atr
         : -snapshot.two_bar_momentum_atr;
      bool supertrend_aligned = (m_direction == SIGNAL_LONG && snapshot.supertrend_direction > 0.0)
         || (m_direction == SIGNAL_SHORT && snapshot.supertrend_direction < 0.0);
      bool candle_confirms = (m_direction == SIGNAL_LONG && snapshot.trigger_close > snapshot.trigger_open)
         || (m_direction == SIGNAL_SHORT && snapshot.trigger_close < snapshot.trigger_open);
      bool confirmed = supertrend_aligned
         && candle_confirms
         && directional_momentum >= STMACD_Delayed_Min_Momentum_ATR
         && directional_di >= STMACD_Delayed_Min_DI_Separation
         && snapshot.tick_volume_ratio >= STMACD_Delayed_Min_Volume_Ratio;

      if(!confirmed)
      {
         m_last_decision = "REJECTED";
         Clear();
         return signal;
      }

      signal = m_original;
      signal.valid = true;
      signal.block_reason = BLOCK_NONE;
      signal.signal_high = snapshot.trigger_high;
      signal.signal_low = snapshot.trigger_low;
      signal.body_ratio = snapshot.body_ratio;
      signal.expansion_atr = snapshot.expansion_atr;
      signal.close_location = snapshot.close_location;
      signal.extension_atr = snapshot.extension_atr;
      signal.trade_directional_momentum_atr = directional_momentum;
      signal.directional_di_separation = directional_di;
      signal.directional_rsi_bias = m_direction == SIGNAL_LONG
         ? (snapshot.rsi_trigger - 50.0) / 50.0
         : (50.0 - snapshot.rsi_trigger) / 50.0;
      signal.setup_quality_score = m_original.setup_quality_score
         + MathMax(0.0, directional_momentum) * 0.50
         + MathMax(0.0, directional_di) / 40.0;
      signal.scalping_opportunity_score = signal.setup_quality_score;
      signal.trigger_hour = snapshot.trigger_hour;
      signal.entry_model = "SUPERTREND_MACD_DELAYED";
      signal.context_profile = "STMACD_DELAYED_CONFIRMATION_SHADOW";
      signal.trade_management_mode = "SHADOW_STMACD_DELAYED";
      signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, m_direction) + "_STMD";
      m_last_decision = "CONFIRMED";
      Clear();
      return signal;
   }
};

#endif
