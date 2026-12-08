#ifndef CAVB_PAPER_EXECUTION_MQH
#define CAVB_PAPER_EXECUTION_MQH

#include "Types.mqh"
#include "Logger.mqh"
#include "Utils.mqh"
#include "TradeThesisEngine.mqh"

class CAVBPaperExecution
{
private:
   bool m_open;
   string m_signal_id;
   string m_context_profile;
   ENUM_SIGNAL_DIRECTION m_direction;
   datetime m_entry_time;
   datetime m_entry_bar_time;
   double m_entry_price;
   double m_original_sl;
   double m_original_tp;
   double m_sl;
   double m_tp;
   double m_base_tp;
   double m_volume;
   double m_initial_volume;
   double m_risk_money;
   double m_initial_risk_price;
   double m_mfe_r;
   double m_mae_r;
   double m_risk_reward_ratio;
   double m_sl_buffer_atr;
   string m_trade_management_mode;
   string m_entry_model;
   int m_trigger_hour;
   int m_trigger_minute;
   double m_risk_multiplier;
   double m_learned_strength_score;
   string m_learned_strength_tier;
   double m_learned_context_score;
   string m_learned_context_tier;
   double m_learned_hostility_score;
   string m_learned_hostility_tier;
   double m_learned_conviction_score;
   string m_learned_conviction_tier;
   double m_learned_payoff_score;
   string m_learned_quality_grade;
   string m_learned_exit_profile;
   double m_robust_quality_score;
   string m_robust_quality_tier;
   double m_setup_quality_score;
   double m_scalping_opportunity_score;
   double m_directional_di_separation;
   double m_directional_rsi_bias;
   double m_flow_context_score;
   double m_trade_directional_momentum_atr;
   int m_max_bars_in_trade;
   double m_min_progress_r;
   bool m_partial_runner;
   bool m_partial_taken;
   double m_partial_realized_r;
   double m_runner_remaining_fraction;
   bool m_thesis_exit_requested;
   double m_thesis_exit_score;
   int m_thesis_exit_bars;
   datetime m_thesis_exit_time;
   bool m_thesis_shadow_active[32];
   string m_thesis_shadow_signal_id[32];
   ENUM_SIGNAL_DIRECTION m_thesis_shadow_direction[32];
   datetime m_thesis_shadow_entry_time[32];
   datetime m_thesis_shadow_invalidation_time[32];
   double m_thesis_shadow_entry_price[32];
   double m_thesis_shadow_invalidation_price[32];
   double m_thesis_shadow_sl[32];
   double m_thesis_shadow_tp[32];
   double m_thesis_shadow_risk[32];
   double m_thesis_shadow_invalidation_r[32];
   double m_thesis_shadow_score[32];
   int m_thesis_shadow_bars[32];
   int m_thesis_shadow_horizon_bars[32];
   bool m_target_shadow_active[32];
   string m_target_shadow_signal_id[32];
   ENUM_SIGNAL_DIRECTION m_target_shadow_direction[32];
   datetime m_target_shadow_entry_time[32];
   datetime m_target_shadow_target_time[32];
   double m_target_shadow_entry_price[32];
   double m_target_shadow_target_price[32];
   double m_target_shadow_risk[32];
   double m_target_shadow_realized_r[32];
   double m_target_shadow_max_r[32];
   double m_target_shadow_min_r[32];
   string m_target_shadow_grade[32];
   string m_target_shadow_strength[32];
   string m_target_shadow_mode[32];
   int m_target_shadow_hour[32];
   int m_target_shadow_policy_125_state[32];
   int m_target_shadow_policy_150_state[32];
   int m_target_shadow_policy_200_state[32];
   double m_target_shadow_policy_125_r[32];
   double m_target_shadow_policy_150_r[32];
   double m_target_shadow_policy_200_r[32];
   int m_open_count;
   int m_close_count;
   int m_daily_key;
   int m_daily_open_count;
   bool m_last_closed_was_loss;
   int m_last_closed_date_key;
   string m_last_closed_model;
   ENUM_SIGNAL_DIRECTION m_last_closed_direction;
   double m_mode_results[4][64];
   int m_mode_counts[4];
   int m_mode_next[4];
   double m_segment_results[180][64];
   int m_segment_counts[180];
   int m_segment_next[180];

   int AdaptiveModelIndex(const string entry_model) const
   {
      if(entry_model == "SUPERTREND_MACD")
         return 0;
      if(entry_model == "COMPRESSION_BREAKOUT")
         return 1;
      if(entry_model == "COMPRESSION_RETEST")
         return 2;
      if(entry_model == "TREND_PULLBACK_EXPANSION")
         return 3;
      if(entry_model == "LIQUIDITY_SWEEP_RECLAIM")
         return 4;
      return 5;
   }

   int WeeklySegmentIndex(const datetime when, const int hour, const ENUM_SIGNAL_DIRECTION direction, const string entry_model = "") const
   {
      MqlDateTime value;
      TimeToStruct(when, value);
      if(value.day_of_week < 1 || value.day_of_week > 5)
         return -1;
      int hour_index = hour == 9 ? 0 : (hour == 10 ? 1 : (hour == 15 ? 2 : -1));
      int direction_index = direction == SIGNAL_LONG ? 0 : (direction == SIGNAL_SHORT ? 1 : -1);
      if(hour_index < 0 || direction_index < 0)
         return -1;
      int base_index = (value.day_of_week - 1) * 6 + hour_index * 2 + direction_index;
      if(!Use_Adaptive_Model_Segment_Performance)
         return base_index;
      return AdaptiveModelIndex(entry_model) * 30 + base_index;
   }

   void RecordAdaptiveSegmentResult(const datetime when, const int hour, const ENUM_SIGNAL_DIRECTION direction, const string entry_model, const double result_r)
   {
      if(!Use_Adaptive_Weekly_Segment_Performance)
         return;
      int index = WeeklySegmentIndex(when, hour, direction, entry_model);
      if(index < 0)
         return;
      int window = MathMax(1, MathMin(Adaptive_Segment_Window, 64));
      int slot = m_segment_next[index];
      m_segment_results[index][slot] = result_r;
      m_segment_next[index] = (slot + 1) % window;
      if(m_segment_counts[index] < window)
         m_segment_counts[index]++;
   }

   void StartThesisShadow(const double invalidation_price, const double invalidation_result_r)
   {
      if(!Log_Thesis_Decisions || m_initial_risk_price <= 0.0)
         return;

      int slot = -1;
      for(int i = 0; i < 32; i++)
      {
         if(!m_thesis_shadow_active[i])
         {
            slot = i;
            break;
         }
      }
      if(slot < 0)
         return;

      int remaining_bars = MathMax(1, m_max_bars_in_trade - m_thesis_exit_bars);
      int audit_limit = MathMax(1, Dynamic_Thesis_Shadow_Max_Bars);
      m_thesis_shadow_active[slot] = true;
      m_thesis_shadow_signal_id[slot] = m_signal_id;
      m_thesis_shadow_direction[slot] = m_direction;
      m_thesis_shadow_entry_time[slot] = m_entry_time;
      m_thesis_shadow_invalidation_time[slot] = m_thesis_exit_time;
      m_thesis_shadow_entry_price[slot] = m_entry_price;
      m_thesis_shadow_invalidation_price[slot] = invalidation_price;
      m_thesis_shadow_sl[slot] = m_original_sl;
      m_thesis_shadow_tp[slot] = m_original_tp;
      m_thesis_shadow_risk[slot] = m_initial_risk_price;
      m_thesis_shadow_invalidation_r[slot] = invalidation_result_r;
      m_thesis_shadow_score[slot] = m_thesis_exit_score;
      m_thesis_shadow_bars[slot] = m_thesis_exit_bars;
      m_thesis_shadow_horizon_bars[slot] = MathMin(remaining_bars, audit_limit);
   }

   void ManageThesisShadows(const MqlTick &tick, CAVBLogger &logger)
   {
      for(int i = 0; i < 32; i++)
      {
         if(!m_thesis_shadow_active[i])
            continue;

         double price = m_thesis_shadow_direction[i] == SIGNAL_LONG ? tick.bid : tick.ask;
         string reason = "";
         double exit_price = price;
         if(m_thesis_shadow_direction[i] == SIGNAL_LONG)
         {
            if(tick.bid <= m_thesis_shadow_sl[i])
            {
               exit_price = m_thesis_shadow_sl[i];
               reason = "ORIGINAL_STOP_LOSS";
            }
            else if(tick.bid >= m_thesis_shadow_tp[i])
            {
               exit_price = m_thesis_shadow_tp[i];
               reason = "ORIGINAL_TAKE_PROFIT";
            }
         }
         else
         {
            if(tick.ask >= m_thesis_shadow_sl[i])
            {
               exit_price = m_thesis_shadow_sl[i];
               reason = "ORIGINAL_STOP_LOSS";
            }
            else if(tick.ask <= m_thesis_shadow_tp[i])
            {
               exit_price = m_thesis_shadow_tp[i];
               reason = "ORIGINAL_TAKE_PROFIT";
            }
         }

         int bars_since = iBarShift(_Symbol, Trigger_Timeframe, m_thesis_shadow_invalidation_time[i], false);
         if(reason == "" && bars_since >= m_thesis_shadow_horizon_bars[i])
            reason = "ORIGINAL_HORIZON";
         if(reason == "")
            continue;

         double counterfactual_r = m_thesis_shadow_direction[i] == SIGNAL_LONG
            ? (exit_price - m_thesis_shadow_entry_price[i]) / m_thesis_shadow_risk[i]
            : (m_thesis_shadow_entry_price[i] - exit_price) / m_thesis_shadow_risk[i];
         double advantage_r = m_thesis_shadow_invalidation_r[i] - counterfactual_r;
         string quality = "NEUTRAL";
         if(advantage_r > 0.10)
            quality = "GOOD_EXIT";
         else if(advantage_r < -0.10)
            quality = "PREMATURE_EXIT";

         logger.ThesisDecision(m_thesis_shadow_signal_id[i], _Symbol, m_thesis_shadow_direction[i],
            m_thesis_shadow_entry_time[i], m_thesis_shadow_invalidation_time[i], TimeCurrent(),
            m_thesis_shadow_entry_price[i], m_thesis_shadow_invalidation_price[i],
            m_thesis_shadow_sl[i], m_thesis_shadow_tp[i], m_thesis_shadow_risk[i],
            m_thesis_shadow_invalidation_r[i], m_thesis_shadow_score[i], m_thesis_shadow_bars[i],
            exit_price, counterfactual_r, reason, advantage_r, quality);
         m_thesis_shadow_active[i] = false;
      }
   }

   void StartTargetContinuationShadow(const double target_price, const double realized_target_r)
   {
      if(!Log_Target_Continuation || m_initial_risk_price <= 0.0)
         return;

      int slot = -1;
      for(int i = 0; i < 32; i++)
      {
         if(!m_target_shadow_active[i])
         {
            slot = i;
            break;
         }
      }
      if(slot < 0)
         return;

      m_target_shadow_active[slot] = true;
      m_target_shadow_signal_id[slot] = m_signal_id;
      m_target_shadow_direction[slot] = m_direction;
      m_target_shadow_entry_time[slot] = m_entry_time;
      m_target_shadow_target_time[slot] = TimeCurrent();
      m_target_shadow_entry_price[slot] = m_entry_price;
      m_target_shadow_target_price[slot] = target_price;
      m_target_shadow_risk[slot] = m_initial_risk_price;
      m_target_shadow_realized_r[slot] = realized_target_r;
      m_target_shadow_max_r[slot] = realized_target_r;
      m_target_shadow_min_r[slot] = realized_target_r;
      m_target_shadow_grade[slot] = m_learned_quality_grade;
      m_target_shadow_strength[slot] = m_learned_strength_tier;
      m_target_shadow_mode[slot] = m_trade_management_mode;
      m_target_shadow_hour[slot] = m_trigger_hour;
      m_target_shadow_policy_125_state[slot] = 0;
      m_target_shadow_policy_150_state[slot] = 0;
      m_target_shadow_policy_200_state[slot] = 0;
      m_target_shadow_policy_125_r[slot] = realized_target_r;
      m_target_shadow_policy_150_r[slot] = realized_target_r;
      m_target_shadow_policy_200_r[slot] = realized_target_r;
   }

   void ManageTargetContinuationShadows(const MqlTick &tick, CAVBLogger &logger)
   {
      int horizon = MathMax(1, Target_Continuation_Audit_Bars);
      for(int i = 0; i < 32; i++)
      {
         if(!m_target_shadow_active[i])
            continue;

         double price = m_target_shadow_direction[i] == SIGNAL_LONG ? tick.bid : tick.ask;
         double current_r = m_target_shadow_direction[i] == SIGNAL_LONG
            ? (price - m_target_shadow_entry_price[i]) / m_target_shadow_risk[i]
            : (m_target_shadow_entry_price[i] - price) / m_target_shadow_risk[i];
         m_target_shadow_max_r[i] = MathMax(m_target_shadow_max_r[i], current_r);
         m_target_shadow_min_r[i] = MathMin(m_target_shadow_min_r[i], current_r);

         double stop_125 = MathMax(0.10, m_target_shadow_realized_r[i] - 0.25);
         double stop_150 = MathMax(0.10, m_target_shadow_realized_r[i] - 0.30);
         double stop_200 = MathMax(0.10, m_target_shadow_realized_r[i] - 0.35);
         if(m_target_shadow_policy_125_state[i] == 0)
         {
            if(current_r >= 1.25)
            {
               m_target_shadow_policy_125_state[i] = 1;
               m_target_shadow_policy_125_r[i] = 1.25;
            }
            else if(current_r <= stop_125)
            {
               m_target_shadow_policy_125_state[i] = -1;
               m_target_shadow_policy_125_r[i] = stop_125;
            }
         }
         if(m_target_shadow_policy_150_state[i] == 0)
         {
            if(current_r >= 1.50)
            {
               m_target_shadow_policy_150_state[i] = 1;
               m_target_shadow_policy_150_r[i] = 1.50;
            }
            else if(current_r <= stop_150)
            {
               m_target_shadow_policy_150_state[i] = -1;
               m_target_shadow_policy_150_r[i] = stop_150;
            }
         }
         if(m_target_shadow_policy_200_state[i] == 0)
         {
            if(current_r >= 2.00)
            {
               m_target_shadow_policy_200_state[i] = 1;
               m_target_shadow_policy_200_r[i] = 2.00;
            }
            else if(current_r <= stop_200)
            {
               m_target_shadow_policy_200_state[i] = -1;
               m_target_shadow_policy_200_r[i] = stop_200;
            }
         }

         int bars_since = iBarShift(_Symbol, Trigger_Timeframe, m_target_shadow_target_time[i], false);
         if(bars_since < horizon)
            continue;

         if(m_target_shadow_policy_125_state[i] == 0)
            m_target_shadow_policy_125_r[i] = current_r;
         if(m_target_shadow_policy_150_state[i] == 0)
            m_target_shadow_policy_150_r[i] = current_r;
         if(m_target_shadow_policy_200_state[i] == 0)
            m_target_shadow_policy_200_r[i] = current_r;
         string outcome_125 = m_target_shadow_policy_125_state[i] > 0 ? "TARGET" : (m_target_shadow_policy_125_state[i] < 0 ? "STOP" : "HORIZON");
         string outcome_150 = m_target_shadow_policy_150_state[i] > 0 ? "TARGET" : (m_target_shadow_policy_150_state[i] < 0 ? "STOP" : "HORIZON");
         string outcome_200 = m_target_shadow_policy_200_state[i] > 0 ? "TARGET" : (m_target_shadow_policy_200_state[i] < 0 ? "STOP" : "HORIZON");

         logger.TargetContinuation(m_target_shadow_signal_id[i], _Symbol, m_target_shadow_direction[i],
            m_target_shadow_entry_time[i], m_target_shadow_target_time[i], TimeCurrent(),
            m_target_shadow_entry_price[i], m_target_shadow_target_price[i], m_target_shadow_risk[i],
            m_target_shadow_realized_r[i], current_r, m_target_shadow_max_r[i], m_target_shadow_min_r[i],
            bars_since, outcome_125, m_target_shadow_policy_125_r[i],
            outcome_150, m_target_shadow_policy_150_r[i], outcome_200, m_target_shadow_policy_200_r[i],
            m_target_shadow_grade[i], m_target_shadow_strength[i], m_target_shadow_mode[i],
            m_target_shadow_hour[i]);
         m_target_shadow_active[i] = false;
      }
   }

   int AdaptiveModeIndex(const string mode) const
   {
      if(StringFind(mode, "H9_FREQ") >= 0)
         return 0;
      if(StringFind(mode, "H9_POWER") >= 0)
         return 1;
      if(StringFind(mode, "H15_POWER") >= 0 || StringFind(mode, "H15_LATE") >= 0)
         return 2;
      if(StringFind(mode, "DEFENSIVE") >= 0)
         return 3;
      return -1;
   }

   void RecordAdaptiveModeResult(const string mode, const double result_r)
   {
      if(!Use_Adaptive_Mode_Performance)
         return;
      int mode_index = AdaptiveModeIndex(mode);
      if(mode_index < 0)
         return;
      int window = MathMax(1, MathMin(Adaptive_Mode_Window, 64));
      int slot = m_mode_next[mode_index];
      m_mode_results[mode_index][slot] = result_r;
      m_mode_next[mode_index] = (slot + 1) % window;
      if(m_mode_counts[mode_index] < window)
         m_mode_counts[mode_index]++;
   }

public:
   CAVBPaperExecution()
   {
      Reset();
      m_open_count = 0;
      m_close_count = 0;
      m_daily_key = 0;
      m_daily_open_count = 0;
      m_last_closed_was_loss = false;
      m_last_closed_date_key = 0;
      m_last_closed_model = "";
      m_last_closed_direction = SIGNAL_NONE;
      ArrayInitialize(m_mode_results, 0.0);
      ArrayInitialize(m_mode_counts, 0);
      ArrayInitialize(m_mode_next, 0);
      ArrayInitialize(m_segment_results, 0.0);
      ArrayInitialize(m_segment_counts, 0);
      ArrayInitialize(m_segment_next, 0);
      ArrayInitialize(m_thesis_shadow_active, false);
      ArrayInitialize(m_target_shadow_active, false);
   }

   void Reset()
   {
      m_open = false;
      m_signal_id = "";
      m_context_profile = "";
      m_direction = SIGNAL_NONE;
      m_entry_time = 0;
      m_entry_bar_time = 0;
      m_entry_price = 0.0;
      m_original_sl = 0.0;
      m_original_tp = 0.0;
      m_sl = 0.0;
      m_tp = 0.0;
      m_base_tp = 0.0;
      m_volume = 0.0;
      m_initial_volume = 0.0;
      m_risk_money = 0.0;
      m_initial_risk_price = 0.0;
      m_mfe_r = 0.0;
      m_mae_r = 0.0;
      m_risk_reward_ratio = 0.0;
      m_sl_buffer_atr = 0.0;
      m_trade_management_mode = "";
      m_entry_model = "";
      m_trigger_hour = -1;
      m_trigger_minute = -1;
      m_risk_multiplier = 1.0;
      m_learned_strength_score = 0.0;
      m_learned_strength_tier = "";
      m_learned_context_score = 0.0;
      m_learned_context_tier = "";
      m_learned_hostility_score = 0.0;
      m_learned_hostility_tier = "";
      m_learned_conviction_score = 0.0;
      m_learned_conviction_tier = "";
      m_learned_payoff_score = 0.0;
      m_learned_quality_grade = "";
      m_learned_exit_profile = "";
      m_robust_quality_score = 0.0;
      m_robust_quality_tier = "";
      m_setup_quality_score = 0.0;
      m_scalping_opportunity_score = 0.0;
      m_directional_di_separation = 0.0;
      m_directional_rsi_bias = 0.0;
      m_flow_context_score = 0.0;
      m_trade_directional_momentum_atr = 0.0;
      m_max_bars_in_trade = 0;
      m_min_progress_r = 0.0;
      m_partial_runner = false;
      m_partial_taken = false;
      m_partial_realized_r = 0.0;
      m_runner_remaining_fraction = 1.0;
      m_thesis_exit_requested = false;
      m_thesis_exit_score = 0.0;
      m_thesis_exit_bars = 0;
      m_thesis_exit_time = 0;
   }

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

   bool DailyTradeLimitPass(const datetime when, ENUM_BLOCK_REASON &reason)
   {
      reason = BLOCK_NONE;
      if(Max_Paper_Trades_Per_Day <= 0)
         return true;

      RefreshDailyCounter(when);
      if(m_daily_open_count >= Max_Paper_Trades_Per_Day)
      {
         reason = BLOCK_DAILY_TRADE_LIMIT;
         return false;
      }

      return true;
   }

   void ApplyRepeatedThesisRisk(const datetime when, SignalResult &signal, CAVBLogger &logger) const
   {
      if(!Use_Repeated_Thesis_After_Loss_Dampening
         || !m_last_closed_was_loss
         || m_last_closed_date_key != DateKey(when)
         || signal.entry_model != m_last_closed_model
         || signal.direction != m_last_closed_direction)
         return;

      signal.risk_multiplier *= MathMax(0.0,
         MathMin(1.0, Repeated_Thesis_After_Loss_Risk_Multiplier));
      logger.Event("INFO", "REPEATED_THESIS_AFTER_LOSS_DAMPENED",
         "signal_id=" + signal.signal_id
         + ";model=" + signal.entry_model
         + ";direction=" + CAVB_DirectionToString(signal.direction)
         + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3));
   }

   bool HasOpenPosition() const
   {
      return m_open;
   }

   int OpenCount() const
   {
      return m_open_count;
   }

   int CloseCount() const
   {
      return m_close_count;
   }

   void ReevaluateThesis(const MarketSnapshot &snapshot, CAVBLogger &logger)
   {
      if(!m_open || !snapshot.valid)
         return;

      int bars_held = iBarShift(_Symbol, Trigger_Timeframe, m_entry_bar_time, false);
      double current_price = m_direction == SIGNAL_LONG ? snapshot.bid : snapshot.ask;
      double floating_r = 0.0;
      if(m_initial_risk_price > 0.0)
         floating_r = m_direction == SIGNAL_LONG
            ? (current_price - m_entry_price) / m_initial_risk_price
            : (m_entry_price - current_price) / m_initial_risk_price;
      double thesis_score = CAVB_DynamicThesisScore(snapshot, m_direction);
      string lifecycle_decision = Use_Dynamic_Trade_Thesis ? "HOLD" : "OBSERVE_ONLY";

      if(Use_Dynamic_Trade_Thesis && bars_held < Dynamic_Thesis_Min_Bars)
         lifecycle_decision = "WAIT_MIN_BARS";
      else if(Use_Dynamic_Trade_Thesis && Dynamic_Thesis_Allow_Close
         && thesis_score <= Dynamic_Thesis_Invalidate_Score
         && floating_r <= Dynamic_Thesis_Close_Max_R)
      {
         m_thesis_exit_requested = true;
         m_thesis_exit_score = thesis_score;
         m_thesis_exit_bars = bars_held;
         m_thesis_exit_time = snapshot.time;
         lifecycle_decision = "EXIT_REQUEST";
      }
      else if(Use_Dynamic_Trade_Thesis
         && thesis_score <= Dynamic_Thesis_Protect_Score
         && floating_r >= Dynamic_Thesis_Protect_Min_R)
      {
         double protected_sl = m_direction == SIGNAL_LONG
            ? m_entry_price + m_initial_risk_price * Dynamic_Thesis_Protect_Lock_R
            : m_entry_price - m_initial_risk_price * Dynamic_Thesis_Protect_Lock_R;
         if((m_direction == SIGNAL_LONG && protected_sl > m_sl) || (m_direction == SIGNAL_SHORT && protected_sl < m_sl))
         {
            m_sl = protected_sl;
            lifecycle_decision = "PROTECT";
         }
      }

      double sl_distance_r = 0.0;
      double tp_distance_r = 0.0;
      if(m_initial_risk_price > 0.0)
      {
         sl_distance_r = m_direction == SIGNAL_LONG
            ? (m_sl - m_entry_price) / m_initial_risk_price
            : (m_entry_price - m_sl) / m_initial_risk_price;
         tp_distance_r = m_direction == SIGNAL_LONG
            ? (m_tp - m_entry_price) / m_initial_risk_price
            : (m_entry_price - m_tp) / m_initial_risk_price;
      }
      logger.TradeLifecycle(m_signal_id, snapshot.time, m_entry_model, m_direction, bars_held,
         current_price, floating_r, m_mfe_r, m_mae_r, thesis_score, lifecycle_decision,
         sl_distance_r, tp_distance_r, m_learned_quality_grade, m_robust_quality_score,
         m_context_profile, m_trigger_hour, snapshot);

      if(Use_Dynamic_Trade_Thesis)
         logger.Event("INFO", "DYNAMIC_THESIS",
            "signal_id=" + m_signal_id
            + ";bars=" + IntegerToString(bars_held)
            + ";score=" + DoubleToString(thesis_score, 2)
            + ";floating_r=" + DoubleToString(floating_r, 3)
            + ";decision=" + lifecycle_decision);
   }

   void ApplyAdaptiveModeRisk(const MarketSnapshot &snapshot, SignalResult &signal, CAVBLogger &logger) const
   {
      if(Use_Adaptive_Mode_Performance)
      {
      int mode_index = AdaptiveModeIndex(signal.trade_management_mode);
      if(mode_index >= 0 && m_mode_counts[mode_index] >= MathMax(1, Adaptive_Mode_Min_Samples))
      {

      double sum_r = 0.0;
      double gross_profit_r = 0.0;
      double gross_loss_r = 0.0;
      int count = m_mode_counts[mode_index];
      for(int i = 0; i < count; i++)
      {
         double value = m_mode_results[mode_index][i];
         sum_r += value;
         if(value > 0.0)
            gross_profit_r += value;
         else
            gross_loss_r -= value;
      }

      double expectancy_r = sum_r / count;
      double profit_factor_r = gross_loss_r > 0.0 ? gross_profit_r / gross_loss_r : 99.0;
      double bias = 1.0;
      string tier = "NEUTRAL";
      if(expectancy_r <= Adaptive_Mode_Hostile_Expectancy_R)
      {
         bias = Adaptive_Mode_Hostile_Risk_Bias;
         tier = "HOSTILE";
      }
      else if(expectancy_r <= Adaptive_Mode_Weak_Expectancy_R)
      {
         bias = Adaptive_Mode_Weak_Risk_Bias;
         tier = "WEAK";
      }
      else if(expectancy_r >= Adaptive_Mode_Strong_Expectancy_R && profit_factor_r >= Adaptive_Mode_Strong_Min_PF)
      {
         bias = Adaptive_Mode_Strong_Risk_Bias;
         tier = "STRONG";
      }

      signal.risk_multiplier *= bias;
      if(Learned_Max_Risk_Multiplier > 0.0)
         signal.risk_multiplier = MathMin(signal.risk_multiplier, Learned_Max_Risk_Multiplier);
      logger.Event("INFO", "ADAPTIVE_MODE_RISK",
         "mode=" + signal.trade_management_mode
         + ";samples=" + IntegerToString(count)
         + ";expectancy_r=" + DoubleToString(expectancy_r, 4)
         + ";pf_r=" + DoubleToString(profit_factor_r, 3)
         + ";tier=" + tier
         + ";bias=" + DoubleToString(bias, 3));
      }
      }

      if(!Use_Adaptive_Weekly_Segment_Performance)
         return;
      int segment_index = WeeklySegmentIndex(snapshot.time, snapshot.trigger_hour, signal.direction, signal.entry_model);
      if(segment_index < 0 || m_segment_counts[segment_index] < MathMax(1, Adaptive_Segment_Min_Samples))
         return;
      int segment_count = m_segment_counts[segment_index];
      double segment_sum = 0.0;
      double segment_gp = 0.0;
      double segment_gl = 0.0;
      for(int j = 0; j < segment_count; j++)
      {
         double result = m_segment_results[segment_index][j];
         segment_sum += result;
         if(result > 0.0)
            segment_gp += result;
         else
            segment_gl -= result;
      }
      double segment_expectancy = segment_sum / segment_count;
      double segment_pf = segment_gl > 0.0 ? segment_gp / segment_gl : 99.0;
      double segment_bias = 1.0;
      if(segment_expectancy <= Adaptive_Segment_Hostile_Expectancy_R)
         segment_bias = Adaptive_Segment_Hostile_Risk_Bias;
      else if(segment_expectancy <= Adaptive_Segment_Weak_Expectancy_R)
         segment_bias = Adaptive_Segment_Weak_Risk_Bias;
      else if(segment_expectancy >= Adaptive_Segment_Strong_Expectancy_R && segment_pf >= Adaptive_Segment_Strong_Min_PF)
         segment_bias = Adaptive_Segment_Strong_Risk_Bias;
      signal.risk_multiplier *= segment_bias;
      if(Learned_Max_Risk_Multiplier > 0.0)
         signal.risk_multiplier = MathMin(signal.risk_multiplier, Learned_Max_Risk_Multiplier);
      logger.Event("INFO", "ADAPTIVE_SEGMENT_RISK",
         "segment=" + IntegerToString(segment_index)
         + ";samples=" + IntegerToString(segment_count)
         + ";expectancy_r=" + DoubleToString(segment_expectancy, 4)
         + ";pf_r=" + DoubleToString(segment_pf, 3)
         + ";bias=" + DoubleToString(segment_bias, 3));
   }

   bool ResolveLearnedProtection(double &trigger_r, double &lock_r) const
   {
      trigger_r = Learned_Protect_Base_Trigger_R;
      lock_r = Learned_Protect_Base_Lock_R;

      bool continuation = StringFind(m_trade_management_mode, "_CONT") >= 0;
      bool strong = m_learned_quality_grade == "A+" || StringFind(m_trade_management_mode, "POWER") >= 0 || StringFind(m_trade_management_mode, "_CONT_RUN") >= 0;

      if(continuation)
      {
         trigger_r = Learned_Protect_Continuation_Trigger_R;
         lock_r = Learned_Protect_Continuation_Lock_R;
      }

      if(strong)
      {
         trigger_r = MathMax(trigger_r, Learned_Protect_Strong_Trigger_R);
         lock_r = MathMax(lock_r, Learned_Protect_Strong_Lock_R);
      }

      if(Use_Hour15_Long_Expansion_Protection
         && m_direction == SIGNAL_LONG
         && StringFind(m_trade_management_mode, "_H15X") >= 0)
      {
         trigger_r = Hour15_Long_Protect_Trigger_R;
         lock_r = Hour15_Long_Protect_Lock_R;
      }

      if(trigger_r <= 0.0 || lock_r < 0.0 || lock_r >= trigger_r)
         return false;

      return true;
   }

   bool Open(const SignalResult &signal, const RiskResult &risk, const MarketSnapshot &snapshot, CAVBLogger &logger)
   {
      if(m_open || !signal.valid || !risk.valid)
         return false;

      m_open = true;
      m_signal_id = signal.signal_id;
      m_context_profile = signal.context_profile;
      m_direction = signal.direction;
      m_entry_time = TimeCurrent();
      m_entry_bar_time = snapshot.time;
      m_entry_price = risk.entry_price;
      m_sl = risk.stop_price;
      m_tp = risk.take_profit_price;
      m_original_sl = risk.stop_price;
      m_original_tp = risk.take_profit_price;
      m_volume = risk.volume;
      m_initial_volume = risk.volume;
      m_risk_money = risk.risk_money;
      m_initial_risk_price = MathAbs(m_entry_price - m_sl);
      m_risk_reward_ratio = signal.risk_reward_ratio > 0.0 ? signal.risk_reward_ratio : Risk_Reward_Ratio;
      m_sl_buffer_atr = signal.sl_buffer_atr;
      m_trade_management_mode = signal.trade_management_mode;
      m_entry_model = signal.entry_model;
      m_trigger_hour = snapshot.trigger_hour;
      m_trigger_minute = snapshot.trigger_minute;
      m_risk_multiplier = signal.risk_multiplier;
      m_learned_strength_score = signal.learned_strength_score;
      m_learned_strength_tier = signal.learned_strength_tier;
      m_learned_context_score = signal.learned_context_score;
      m_learned_context_tier = signal.learned_context_tier;
      m_learned_hostility_score = signal.learned_hostility_score;
      m_learned_hostility_tier = signal.learned_hostility_tier;
      m_learned_conviction_score = signal.learned_conviction_score;
      m_learned_conviction_tier = signal.learned_conviction_tier;
      m_learned_payoff_score = signal.learned_payoff_score;
      m_learned_quality_grade = signal.learned_quality_grade;
      m_learned_exit_profile = signal.learned_exit_profile;
      m_robust_quality_score = signal.robust_quality_score;
      m_robust_quality_tier = signal.robust_quality_tier;
      m_setup_quality_score = signal.setup_quality_score;
      m_scalping_opportunity_score = signal.scalping_opportunity_score;
      m_directional_di_separation = signal.directional_di_separation;
      m_directional_rsi_bias = signal.directional_rsi_bias;
      m_flow_context_score = signal.flow_context_score;
      m_trade_directional_momentum_atr = signal.trade_directional_momentum_atr;
      m_max_bars_in_trade = signal.max_bars_in_trade > 0 ? signal.max_bars_in_trade : Max_Bars_In_Trade;
      m_min_progress_r = signal.min_progress_r;
      double min_volume = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
      bool grade_allowed = signal.learned_quality_grade != ""
         && StringFind("," + Partial_Runner_Allowed_Quality_Grades + ",", "," + signal.learned_quality_grade + ",") >= 0;
      bool strength_allowed = Partial_Runner_Allowed_Strength_Tiers == ""
         || (signal.learned_strength_tier != ""
            && StringFind("," + Partial_Runner_Allowed_Strength_Tiers + ",", "," + signal.learned_strength_tier + ",") >= 0);
      bool mode_allowed = !(Partial_Runner_Block_H9_Freq && StringFind(signal.trade_management_mode, "H9_FREQ") >= 0)
         && !(Partial_Runner_Block_H15_Late && StringFind(signal.trade_management_mode, "H15_LATE") >= 0);
      m_partial_runner = Use_Partial_Runner && grade_allowed && strength_allowed && mode_allowed && min_volume > 0.0 && risk.volume + 1e-8 >= min_volume * 2.0;
      if(m_partial_runner)
      {
         m_base_tp = risk.take_profit_price;
         double base_rr = signal.risk_reward_ratio > 0.0 ? signal.risk_reward_ratio : risk.effective_rr;
         double runner_rr = Partial_Runner_Absolute_Target_R > 0.0
            ? Partial_Runner_Absolute_Target_R
            : MathMin(Partial_Runner_Max_RR, base_rr * Partial_Runner_Extended_RR_Multiplier);
         m_tp = signal.direction == SIGNAL_LONG
            ? m_entry_price + m_initial_risk_price * runner_rr
            : m_entry_price - m_initial_risk_price * runner_rr;
         m_tp = CAVB_NormalizePrice(_Symbol, m_tp);
      }
      RefreshDailyCounter(snapshot.time);
      m_open_count++;
      m_daily_open_count++;

      logger.Event("INFO", "PAPER_OPEN", "signal_id=" + m_signal_id + ";direction=" + CAVB_DirectionToString(m_direction));
      return true;
   }

   void Manage(CAVBLogger &logger)
   {
      MqlTick tick;
      if(!SymbolInfoTick(_Symbol, tick))
         return;

      ManageThesisShadows(tick, logger);
      ManageTargetContinuationShadows(tick, logger);
      if(!m_open)
         return;

      int bars_held = 0;
      int entry_shift = iBarShift(_Symbol, Trigger_Timeframe, m_entry_bar_time, false);
      if(entry_shift >= 0)
         bars_held = entry_shift;

      double current_exit_price = 0.0;
      if(m_direction == SIGNAL_LONG)
         current_exit_price = tick.bid;
      else if(m_direction == SIGNAL_SHORT)
         current_exit_price = tick.ask;

      double floating_r = 0.0;
      if(m_initial_risk_price > 0.0 && current_exit_price > 0.0)
      {
         if(m_direction == SIGNAL_LONG)
            floating_r = (current_exit_price - m_entry_price) / m_initial_risk_price;
         else
            floating_r = (m_entry_price - current_exit_price) / m_initial_risk_price;

         if(floating_r > m_mfe_r)
            m_mfe_r = floating_r;
         if(floating_r < m_mae_r)
            m_mae_r = floating_r;
      }

      if(Use_Breakeven && m_initial_risk_price > 0.0 && floating_r >= Breakeven_Trigger_R)
      {
         if(m_direction == SIGNAL_LONG)
         {
            double protected_sl = m_entry_price + m_initial_risk_price * Breakeven_Offset_R;
            if(protected_sl > m_sl)
            {
               m_sl = protected_sl;
               logger.Event("INFO", "PAPER_BREAKEVEN", "signal_id=" + m_signal_id + ";sl=" + DoubleToString(m_sl, _Digits));
            }
         }
         else if(m_direction == SIGNAL_SHORT)
         {
            double protected_sl = m_entry_price - m_initial_risk_price * Breakeven_Offset_R;
            if(protected_sl < m_sl)
            {
               m_sl = protected_sl;
               logger.Event("INFO", "PAPER_BREAKEVEN", "signal_id=" + m_signal_id + ";sl=" + DoubleToString(m_sl, _Digits));
            }
         }
      }

      if(m_partial_runner && !m_partial_taken && m_initial_risk_price > 0.0)
      {
         bool base_target_hit = (m_direction == SIGNAL_LONG && current_exit_price >= m_base_tp)
            || (m_direction == SIGNAL_SHORT && current_exit_price <= m_base_tp);
         if(base_target_hit)
         {
            bool post_entry_qualified = !Partial_Runner_Use_PostEntry_Qualification
               || (bars_held <= Partial_Runner_Max_Bars_To_Base
                  && MathAbs(MathMin(0.0, m_mae_r)) <= Partial_Runner_Max_Adverse_R);
            if(!post_entry_qualified)
            {
               m_tp = m_base_tp;
               logger.Event("INFO", "PAPER_RUNNER_REJECTED",
                  "signal_id=" + m_signal_id
                  + ";bars_to_base=" + IntegerToString(bars_held)
                  + ";mae_r=" + DoubleToString(m_mae_r, 3));
            }
            else
            {
            double min_volume = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
            double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
            double partial_volume = step > 0.0
               ? MathFloor((m_initial_volume * Partial_Runner_Close_Percent / 100.0) / step + 1e-8) * step
               : 0.0;
            partial_volume = NormalizeDouble(partial_volume, 8);
            if(partial_volume >= min_volume && m_initial_volume - partial_volume >= min_volume - 1e-8)
            {
               double closed_fraction = partial_volume / m_initial_volume;
               double base_rr = MathAbs(m_base_tp - m_entry_price) / m_initial_risk_price;
               m_partial_realized_r = closed_fraction * base_rr;
               m_runner_remaining_fraction = 1.0 - closed_fraction;
               m_volume = m_initial_volume - partial_volume;
               m_partial_taken = true;
               double lock_r = Partial_Runner_Lock_R;
               if(Partial_Runner_Use_Dynamic_Lock)
               {
                  double base_rr = MathAbs(m_base_tp - m_entry_price) / m_initial_risk_price;
                  lock_r = MathMax(0.10, base_rr - Partial_Runner_Lock_Distance_From_Base_R);
               }
               double lock_sl = m_direction == SIGNAL_LONG
                  ? m_entry_price + m_initial_risk_price * lock_r
                  : m_entry_price - m_initial_risk_price * lock_r;
               if((m_direction == SIGNAL_LONG && lock_sl > m_sl) || (m_direction == SIGNAL_SHORT && lock_sl < m_sl))
                  m_sl = lock_sl;
               logger.Event("INFO", "PAPER_PARTIAL_RUNNER",
                  "signal_id=" + m_signal_id
                  + ";closed_fraction=" + DoubleToString(closed_fraction, 3)
                  + ";base_rr=" + DoubleToString(base_rr, 3)
                  + ";remaining_volume=" + DoubleToString(m_volume, 2));
            }
            }
         }
      }

      if(Use_Entry_Model_Profit_Protection && m_initial_risk_price > 0.0)
      {
         double model_trigger_r = 0.0;
         double model_lock_r = 0.0;
         if(m_entry_model == "TREND_PULLBACK_EXPANSION")
         {
            model_trigger_r = TPX_Protect_Trigger_R;
            model_lock_r = TPX_Protect_Lock_R;
            if(StringLen(TPX_Protect_Allowed_Hours) > 0)
            {
               string allowed = "," + TPX_Protect_Allowed_Hours + ",";
               StringReplace(allowed, " ", "");
               if(StringFind(allowed, "," + IntegerToString(m_trigger_hour) + ",") < 0)
                  model_trigger_r = 0.0;
            }
         }
         else if(m_entry_model == "COMPRESSION_BREAKOUT")
         {
            model_trigger_r = Compression_Protect_Trigger_R;
            model_lock_r = Compression_Protect_Lock_R;
         }
         else if(m_entry_model == "COMPRESSION_RETEST")
         {
            model_trigger_r = Compression_Retest_Protect_Trigger_R;
            model_lock_r = Compression_Retest_Protect_Lock_R;
            if(Compression_Retest_Protect_Direction != SIGNAL_NONE
               && m_direction != Compression_Retest_Protect_Direction)
               model_trigger_r = 0.0;
            if(StringLen(Compression_Retest_Protect_Allowed_Hours) > 0)
            {
               string allowed = "," + Compression_Retest_Protect_Allowed_Hours + ",";
               StringReplace(allowed, " ", "");
               if(StringFind(allowed, "," + IntegerToString(m_trigger_hour) + ",") < 0)
                  model_trigger_r = 0.0;
            }
         }
         else if(m_entry_model == "LIQUIDITY_SWEEP_RECLAIM")
         {
            model_trigger_r = Liquidity_Sweep_Reclaim_Protect_Trigger_R;
            model_lock_r = Liquidity_Sweep_Reclaim_Protect_Lock_R;
         }

         if(model_trigger_r > 0.0 && model_lock_r >= 0.0
            && model_lock_r < model_trigger_r && m_mfe_r >= model_trigger_r)
         {
            double protected_sl = m_direction == SIGNAL_LONG
               ? m_entry_price + m_initial_risk_price * model_lock_r
               : m_entry_price - m_initial_risk_price * model_lock_r;
            if((m_direction == SIGNAL_LONG && protected_sl > m_sl)
               || (m_direction == SIGNAL_SHORT && protected_sl < m_sl))
            {
               m_sl = protected_sl;
               logger.Event("INFO", "PAPER_MODEL_PROTECT",
                  "signal_id=" + m_signal_id
                  + ";model=" + m_entry_model
                  + ";trigger_r=" + DoubleToString(model_trigger_r, 2)
                  + ";lock_r=" + DoubleToString(model_lock_r, 2));
            }
         }
      }

      if(Use_Learned_Profit_Protection && m_initial_risk_price > 0.0)
      {
         double protect_trigger_r = 0.0;
         double protect_lock_r = 0.0;
         if(ResolveLearnedProtection(protect_trigger_r, protect_lock_r) && m_mfe_r >= protect_trigger_r)
         {
            if(m_direction == SIGNAL_LONG)
            {
               double protected_sl = m_entry_price + m_initial_risk_price * protect_lock_r;
               if(protected_sl > m_sl)
               {
                  m_sl = protected_sl;
                  logger.Event("INFO", "PAPER_LEARNED_PROTECT", "signal_id=" + m_signal_id + ";trigger_r=" + DoubleToString(protect_trigger_r, 2) + ";lock_r=" + DoubleToString(protect_lock_r, 2) + ";sl=" + DoubleToString(m_sl, _Digits));
               }
            }
            else if(m_direction == SIGNAL_SHORT)
            {
               double protected_sl = m_entry_price - m_initial_risk_price * protect_lock_r;
               if(protected_sl < m_sl)
               {
                  m_sl = protected_sl;
                  logger.Event("INFO", "PAPER_LEARNED_PROTECT", "signal_id=" + m_signal_id + ";trigger_r=" + DoubleToString(protect_trigger_r, 2) + ";lock_r=" + DoubleToString(protect_lock_r, 2) + ";sl=" + DoubleToString(m_sl, _Digits));
               }
            }
         }
      }

      bool runner_signal = m_learned_quality_grade == "A+"
         || m_learned_exit_profile == "RUNNER"
         || StringFind(m_trade_management_mode, "_CONT_RUN") >= 0;
      if(Use_Learned_Runner_Trailing && m_initial_risk_price > 0.0
         && (!Learned_Runner_Only_Strong || runner_signal)
         && Learned_Runner_Trail_Start_R > 0.0
         && Learned_Runner_Trail_Distance_R > 0.0
         && floating_r >= Learned_Runner_Trail_Start_R)
      {
         double trail_lock_r = floating_r - Learned_Runner_Trail_Distance_R;
         if(m_direction == SIGNAL_LONG)
         {
            double trail_sl = m_entry_price + m_initial_risk_price * trail_lock_r;
            if(trail_sl > m_sl)
               m_sl = trail_sl;
         }
         else if(m_direction == SIGNAL_SHORT)
         {
            double trail_sl = m_entry_price - m_initial_risk_price * trail_lock_r;
            if(trail_sl < m_sl)
               m_sl = trail_sl;
         }
      }

      double exit_price = 0.0;
      string exit_reason = "";

      if(m_direction == SIGNAL_LONG)
      {
         if(tick.bid <= m_sl)
         {
            exit_price = m_sl;
            exit_reason = "STOP_LOSS";
         }
         else if(tick.bid >= m_tp)
         {
            exit_price = m_tp;
            exit_reason = "TAKE_PROFIT";
         }
      }
      else if(m_direction == SIGNAL_SHORT)
      {
         if(tick.ask >= m_sl)
         {
            exit_price = m_sl;
            exit_reason = "STOP_LOSS";
         }
         else if(tick.ask <= m_tp)
         {
            exit_price = m_tp;
            exit_reason = "TAKE_PROFIT";
         }
      }

      if(exit_reason == "" && Use_Time_Stop && m_max_bars_in_trade > 0 && bars_held >= m_max_bars_in_trade && floating_r < m_min_progress_r)
      {
         exit_price = current_exit_price;
         exit_reason = "TIME_STOP";
      }

      if(exit_reason == "" && m_thesis_exit_requested)
      {
         exit_price = current_exit_price;
         exit_reason = "THESIS_INVALIDATED";
      }

      if(exit_reason == "")
         return;

      double result_r = 0.0;
      if(m_initial_risk_price > 0.0)
      {
         if(m_direction == SIGNAL_LONG)
            result_r = (exit_price - m_entry_price) / m_initial_risk_price;
         else
            result_r = (m_entry_price - exit_price) / m_initial_risk_price;
      }
      if(m_partial_taken)
         result_r = m_partial_realized_r + m_runner_remaining_fraction * result_r;

      if(exit_reason == "THESIS_INVALIDATED")
         StartThesisShadow(exit_price, result_r);
      if(exit_reason == "TAKE_PROFIT")
         StartTargetContinuationShadow(exit_price, result_r);

      logger.PaperTrade(m_signal_id, m_context_profile, _Symbol, m_direction, m_entry_time, TimeCurrent(), m_entry_price, exit_price, m_sl, m_tp, m_volume, m_risk_money, m_risk_reward_ratio, m_sl_buffer_atr, m_trade_management_mode, m_entry_model, m_trigger_hour, m_trigger_minute, m_risk_multiplier, m_learned_strength_score, m_learned_strength_tier, m_learned_context_score, m_learned_context_tier, m_learned_hostility_score, m_learned_hostility_tier, m_learned_conviction_score, m_learned_conviction_tier, m_learned_payoff_score, m_learned_quality_grade, m_learned_exit_profile, m_robust_quality_score, m_robust_quality_tier, m_setup_quality_score, m_scalping_opportunity_score, m_directional_di_separation, m_directional_rsi_bias, m_flow_context_score, m_trade_directional_momentum_atr, result_r, exit_reason, bars_held, m_mfe_r, m_mae_r);
      logger.Event("INFO", "PAPER_CLOSE", "signal_id=" + m_signal_id + ";result_r=" + DoubleToString(result_r, 4) + ";reason=" + exit_reason);
      RecordAdaptiveModeResult(m_trade_management_mode, result_r);
      RecordAdaptiveSegmentResult(m_entry_time, m_trigger_hour, m_direction, m_entry_model, result_r);
      m_last_closed_was_loss = result_r < 0.0;
      m_last_closed_date_key = DateKey(TimeCurrent());
      m_last_closed_model = m_entry_model;
      m_last_closed_direction = m_direction;
      m_close_count++;
      Reset();
   }
};

#endif












