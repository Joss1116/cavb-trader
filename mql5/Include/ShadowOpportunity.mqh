#ifndef CAVB_SHADOW_OPPORTUNITY_MQH
#define CAVB_SHADOW_OPPORTUNITY_MQH

#include "Config.mqh"
#include "Types.mqh"
#include "Logger.mqh"
#include "Utils.mqh"

class CAVBShadowOpportunity
{
private:
   bool m_open[];
   string m_signal_id[];
   string m_block_reason[];
   string m_context_profile[];
   string m_entry_model[];
   ENUM_SIGNAL_DIRECTION m_direction[];
   datetime m_entry_time[];
   datetime m_entry_bar_time[];
   double m_entry_price[];
   double m_sl[];
   double m_tp[];
   double m_initial_risk_price[];
   double m_mfe_r[];
   double m_mae_r[];
   double m_risk_reward_ratio[];
   double m_risk_multiplier[];
   double m_setup_quality_score[];
   double m_scalping_score[];
   double m_directional_di_separation[];
   double m_trade_directional_momentum_atr[];
   string m_trade_management_mode[];
   int m_trigger_hour[];
   int m_max_bars[];
   double m_adx[];
   double m_tick_volume_ratio[];
   double m_range_compression_ratio[];
   double m_bollinger_width_atr[];
   double m_ema_alignment_score[];
   double m_market_structure_score[];
   double m_breakout_distance_atr[];
   double m_expansion_atr[];
   bool m_compression_protected[];
   bool m_compression_partial_taken[];
   double m_realized_result_r[];
   double m_remaining_fraction[];
   int m_daily_key;
   int m_daily_open_count;

   int DateKey(const datetime when) const
   {
      MqlDateTime value;
      TimeToStruct(when, value);
      return value.year * 10000 + value.mon * 100 + value.day;
   }

   void RefreshDailyCounter(const datetime when)
   {
      int current_key = DateKey(when);
      if(current_key != m_daily_key)
      {
         m_daily_key = current_key;
         m_daily_open_count = 0;
      }
   }

   void ResetSlot(const int index)
   {
      m_open[index] = false;
      m_signal_id[index] = "";
      m_block_reason[index] = "";
      m_context_profile[index] = "";
      m_entry_model[index] = "";
      m_direction[index] = SIGNAL_NONE;
      m_entry_time[index] = 0;
      m_entry_bar_time[index] = 0;
      m_entry_price[index] = 0.0;
      m_sl[index] = 0.0;
      m_tp[index] = 0.0;
      m_initial_risk_price[index] = 0.0;
      m_mfe_r[index] = 0.0;
      m_mae_r[index] = 0.0;
      m_risk_reward_ratio[index] = 0.0;
      m_risk_multiplier[index] = 1.0;
      m_setup_quality_score[index] = 0.0;
      m_scalping_score[index] = 0.0;
      m_directional_di_separation[index] = 0.0;
      m_trade_directional_momentum_atr[index] = 0.0;
      m_trade_management_mode[index] = "";
      m_trigger_hour[index] = 0;
      m_max_bars[index] = 0;
      m_adx[index] = 0.0;
      m_tick_volume_ratio[index] = 0.0;
      m_range_compression_ratio[index] = 0.0;
      m_bollinger_width_atr[index] = 0.0;
      m_ema_alignment_score[index] = 0.0;
      m_market_structure_score[index] = 0.0;
      m_breakout_distance_atr[index] = 0.0;
      m_expansion_atr[index] = 0.0;
      m_compression_protected[index] = false;
      m_compression_partial_taken[index] = false;
      m_realized_result_r[index] = 0.0;
      m_remaining_fraction[index] = 1.0;
   }

   int FindFreeSlot() const
   {
      int total = ArraySize(m_open);
      for(int i = 0; i < total; i++)
      {
         if(!m_open[i])
            return i;
      }
      return -1;
   }

   bool AlreadyOpen(const string signal_id) const
   {
      int total = ArraySize(m_open);
      for(int i = 0; i < total; i++)
      {
         if(m_open[i] && m_signal_id[i] == signal_id)
            return true;
      }
      return false;
   }

public:
   CAVBShadowOpportunity()
   {
      m_daily_key = 0;
      m_daily_open_count = 0;
   }

   void Init()
   {
      int slots = MathMax(1, Shadow_Max_Open_Opportunities);
      ArrayResize(m_open, slots);
      ArrayResize(m_signal_id, slots);
      ArrayResize(m_block_reason, slots);
      ArrayResize(m_context_profile, slots);
      ArrayResize(m_entry_model, slots);
      ArrayResize(m_direction, slots);
      ArrayResize(m_entry_time, slots);
      ArrayResize(m_entry_bar_time, slots);
      ArrayResize(m_entry_price, slots);
      ArrayResize(m_sl, slots);
      ArrayResize(m_tp, slots);
      ArrayResize(m_initial_risk_price, slots);
      ArrayResize(m_mfe_r, slots);
      ArrayResize(m_mae_r, slots);
      ArrayResize(m_risk_reward_ratio, slots);
      ArrayResize(m_risk_multiplier, slots);
      ArrayResize(m_setup_quality_score, slots);
      ArrayResize(m_scalping_score, slots);
      ArrayResize(m_directional_di_separation, slots);
      ArrayResize(m_trade_directional_momentum_atr, slots);
      ArrayResize(m_trade_management_mode, slots);
      ArrayResize(m_trigger_hour, slots);
      ArrayResize(m_max_bars, slots);
      ArrayResize(m_adx, slots);
      ArrayResize(m_tick_volume_ratio, slots);
      ArrayResize(m_range_compression_ratio, slots);
      ArrayResize(m_bollinger_width_atr, slots);
      ArrayResize(m_ema_alignment_score, slots);
      ArrayResize(m_market_structure_score, slots);
      ArrayResize(m_breakout_distance_atr, slots);
      ArrayResize(m_expansion_atr, slots);
      ArrayResize(m_compression_protected, slots);
      ArrayResize(m_compression_partial_taken, slots);
      ArrayResize(m_realized_result_r, slots);
      ArrayResize(m_remaining_fraction, slots);

      for(int i = 0; i < slots; i++)
         ResetSlot(i);
   }

   bool TrackRejected(const MarketSnapshot &snapshot,
                      const SignalResult &signal,
                      const RiskResult &risk,
                      const ENUM_BLOCK_REASON reason)
   {
      if(!Use_Shadow_Opportunity_Logger || !snapshot.valid)
         return false;
      if(Shadow_Only_Rejected_With_Direction && signal.direction == SIGNAL_NONE)
         return false;
      if(signal.direction == SIGNAL_NONE || !risk.valid)
         return false;

      RefreshDailyCounter(snapshot.time);
      if(Shadow_Max_Opportunities_Per_Day > 0 && m_daily_open_count >= Shadow_Max_Opportunities_Per_Day)
         return false;

      string signal_id = signal.signal_id;
      if(signal_id == "")
         signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction) + "_SHADOW_" + CAVB_BlockReasonToString(reason);
      if(AlreadyOpen(signal_id))
         return false;

      int slot = FindFreeSlot();
      if(slot < 0)
         return false;

      m_open[slot] = true;
      m_signal_id[slot] = signal_id;
      m_block_reason[slot] = CAVB_BlockReasonToString(reason);
      m_context_profile[slot] = signal.context_profile;
      m_entry_model[slot] = signal.entry_model;
      m_direction[slot] = signal.direction;
      m_entry_time[slot] = TimeCurrent();
      m_entry_bar_time[slot] = snapshot.time;
      m_entry_price[slot] = risk.entry_price;
      m_sl[slot] = risk.stop_price;
      m_tp[slot] = risk.take_profit_price;
      m_initial_risk_price[slot] = MathAbs(risk.entry_price - risk.stop_price);
      m_mfe_r[slot] = 0.0;
      m_mae_r[slot] = 0.0;
      m_risk_reward_ratio[slot] = risk.effective_rr;
      m_risk_multiplier[slot] = signal.risk_multiplier;
      m_setup_quality_score[slot] = signal.setup_quality_score;
      m_scalping_score[slot] = signal.scalping_opportunity_score;
      m_directional_di_separation[slot] = signal.directional_di_separation;
      m_trade_directional_momentum_atr[slot] = signal.trade_directional_momentum_atr;
      m_trade_management_mode[slot] = signal.trade_management_mode;
      m_trigger_hour[slot] = snapshot.trigger_hour;
      m_max_bars[slot] = signal.max_bars_in_trade;
      m_adx[slot] = snapshot.adx_trigger;
      m_tick_volume_ratio[slot] = snapshot.tick_volume_ratio;
      m_range_compression_ratio[slot] = snapshot.range_compression_ratio;
      m_bollinger_width_atr[slot] = snapshot.bollinger_width_atr;
      m_ema_alignment_score[slot] = snapshot.ema_alignment_score;
      m_market_structure_score[slot] = snapshot.market_structure_score;
      m_breakout_distance_atr[slot] = snapshot.breakout_distance_atr;
      m_expansion_atr[slot] = snapshot.expansion_atr;
      m_compression_protected[slot] = false;
      m_compression_partial_taken[slot] = false;
      m_realized_result_r[slot] = 0.0;
      m_remaining_fraction[slot] = 1.0;
      m_daily_open_count++;
      return true;
   }

   void Manage(CAVBLogger &logger)
   {
      if(!Use_Shadow_Opportunity_Logger)
         return;

      MqlTick tick;
      if(!SymbolInfoTick(_Symbol, tick))
         return;

      int total = ArraySize(m_open);
      for(int i = 0; i < total; i++)
      {
         if(!m_open[i])
            continue;

         int bars_held = 0;
         int entry_shift = iBarShift(_Symbol, Trigger_Timeframe, m_entry_bar_time[i], false);
         if(entry_shift >= 0)
            bars_held = entry_shift;

         double current_exit_price = 0.0;
         if(m_direction[i] == SIGNAL_LONG)
            current_exit_price = tick.bid;
         else if(m_direction[i] == SIGNAL_SHORT)
            current_exit_price = tick.ask;

         double floating_r = 0.0;
         if(m_initial_risk_price[i] > 0.0 && current_exit_price > 0.0)
         {
            if(m_direction[i] == SIGNAL_LONG)
               floating_r = (current_exit_price - m_entry_price[i]) / m_initial_risk_price[i];
            else
               floating_r = (m_entry_price[i] - current_exit_price) / m_initial_risk_price[i];

            if(floating_r > m_mfe_r[i])
               m_mfe_r[i] = floating_r;
            if(floating_r < m_mae_r[i])
               m_mae_r[i] = floating_r;

            if(Compression_Shadow_Use_Profit_Protection
               && m_entry_model[i] == "COMPRESSION_BREAKOUT"
               && !m_compression_protected[i]
               && floating_r >= Compression_Shadow_Protect_Trigger_R)
            {
               double protected_price = m_direction[i] == SIGNAL_LONG
                  ? m_entry_price[i] + m_initial_risk_price[i] * Compression_Shadow_Protect_Lock_R
                  : m_entry_price[i] - m_initial_risk_price[i] * Compression_Shadow_Protect_Lock_R;
               if(m_direction[i] == SIGNAL_LONG)
                  m_sl[i] = MathMax(m_sl[i], protected_price);
               else
                  m_sl[i] = MathMin(m_sl[i], protected_price);
               m_compression_protected[i] = true;
            }

            if(Compression_Shadow_Use_Partial
               && m_entry_model[i] == "COMPRESSION_BREAKOUT"
               && !m_compression_partial_taken[i]
               && floating_r >= Compression_Shadow_Partial_Trigger_R)
            {
               double close_fraction = MathMax(0.0, MathMin(1.0, Compression_Shadow_Partial_Close_Percent / 100.0));
               m_realized_result_r[i] += close_fraction * Compression_Shadow_Partial_Trigger_R;
               m_remaining_fraction[i] = 1.0 - close_fraction;
               m_compression_partial_taken[i] = true;
            }
         }

         double exit_price = 0.0;
         string exit_reason = "";

         if(m_direction[i] == SIGNAL_LONG)
         {
            if(tick.bid <= m_sl[i])
            {
               exit_price = m_sl[i];
               exit_reason = "STOP_LOSS";
            }
            else if(tick.bid >= m_tp[i])
            {
               exit_price = m_tp[i];
               exit_reason = "TAKE_PROFIT";
            }
         }
         else if(m_direction[i] == SIGNAL_SHORT)
         {
            if(tick.ask >= m_sl[i])
            {
               exit_price = m_sl[i];
               exit_reason = "STOP_LOSS";
            }
            else if(tick.ask <= m_tp[i])
            {
               exit_price = m_tp[i];
               exit_reason = "TAKE_PROFIT";
            }
         }

         int max_bars = m_max_bars[i] > 0 ? m_max_bars[i]
            : (Shadow_Max_Bars_In_Trade > 0 ? Shadow_Max_Bars_In_Trade : Max_Bars_In_Trade);
         if(exit_reason == "" && max_bars > 0 && bars_held >= max_bars)
         {
            exit_price = current_exit_price;
            exit_reason = "TIME_STOP";
         }

         if(exit_reason == "")
            continue;

         double result_r = 0.0;
         if(m_initial_risk_price[i] > 0.0)
         {
            if(m_direction[i] == SIGNAL_LONG)
               result_r = (exit_price - m_entry_price[i]) / m_initial_risk_price[i];
            else
               result_r = (m_entry_price[i] - exit_price) / m_initial_risk_price[i];
         }
         result_r = m_realized_result_r[i] + m_remaining_fraction[i] * result_r;

         logger.ShadowOpportunity(m_signal_id[i], m_block_reason[i], m_context_profile[i], m_entry_model[i], _Symbol, m_direction[i],
            m_entry_time[i], TimeCurrent(), m_entry_price[i], exit_price, m_sl[i], m_tp[i], m_risk_reward_ratio[i],
            m_risk_multiplier[i], m_trade_management_mode[i], result_r, exit_reason, bars_held, m_mfe_r[i], m_mae_r[i],
            m_trigger_hour[i], m_setup_quality_score[i], m_scalping_score[i], m_directional_di_separation[i],
            m_trade_directional_momentum_atr[i], m_adx[i], m_tick_volume_ratio[i], m_range_compression_ratio[i],
            m_bollinger_width_atr[i], m_ema_alignment_score[i], m_market_structure_score[i],
            m_breakout_distance_atr[i], m_expansion_atr[i]);

         ResetSlot(i);
      }
   }
};

#endif
