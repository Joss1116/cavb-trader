#ifndef CAVB_LOGGER_MQH
#define CAVB_LOGGER_MQH

#include "Types.mqh"
#include "Utils.mqh"

class CAVBLogger
{
private:
   int m_event_handle;
   int m_snapshot_handle;
   int m_signal_handle;
   int m_trade_handle;
   int m_regime_handle;
   int m_shadow_handle;
   int m_thesis_handle;
   int m_target_continuation_handle;
   int m_trade_lifecycle_handle;

public:
   CAVBLogger()
   {
      m_event_handle = INVALID_HANDLE;
      m_snapshot_handle = INVALID_HANDLE;
      m_signal_handle = INVALID_HANDLE;
      m_trade_handle = INVALID_HANDLE;
      m_regime_handle = INVALID_HANDLE;
      m_shadow_handle = INVALID_HANDLE;
      m_thesis_handle = INVALID_HANDLE;
      m_target_continuation_handle = INVALID_HANDLE;
      m_trade_lifecycle_handle = INVALID_HANDLE;
   }

   bool Init(const string prefix,
             const bool log_events = true,
             const bool log_snapshots = true,
             const bool log_signals = true,
             const bool log_paper_trades = true,
             const bool log_regimes = true,
             const bool log_shadow_opportunities = false,
             const bool log_thesis_decisions = false,
             const bool log_target_continuation = false,
             const bool log_trade_lifecycle = false)
   {
      FolderCreate("Logs");

      string stamp = TimeToString(TimeCurrent(), TIME_DATE | TIME_MINUTES);
      StringReplace(stamp, ".", "-");
      StringReplace(stamp, ":", "-");
      StringReplace(stamp, " ", "_");
      string run_id = stamp + "_" + IntegerToString((int)GetTickCount());

      if(log_events)
         m_event_handle = FileOpen("Logs\\" + prefix + "_events_" + run_id + ".csv", FILE_WRITE | FILE_CSV | FILE_ANSI);
      if(log_snapshots)
         m_snapshot_handle = FileOpen("Logs\\" + prefix + "_snapshots_" + run_id + ".csv", FILE_WRITE | FILE_CSV | FILE_ANSI);
      if(log_signals)
         m_signal_handle = FileOpen("Logs\\" + prefix + "_signals_" + run_id + ".csv", FILE_WRITE | FILE_CSV | FILE_ANSI);
      if(log_paper_trades)
         m_trade_handle = FileOpen("Logs\\" + prefix + "_paper_trades_" + run_id + ".csv", FILE_WRITE | FILE_CSV | FILE_ANSI);
      if(log_regimes)
         m_regime_handle = FileOpen("Logs\\" + prefix + "_regimes_" + run_id + ".csv", FILE_WRITE | FILE_CSV | FILE_ANSI);
      if(log_shadow_opportunities)
         m_shadow_handle = FileOpen("Logs\\" + prefix + "_shadow_opportunities_" + run_id + ".csv", FILE_WRITE | FILE_CSV | FILE_ANSI);
      if(log_thesis_decisions)
         m_thesis_handle = FileOpen("Logs\\" + prefix + "_thesis_decisions_" + run_id + ".csv", FILE_WRITE | FILE_CSV | FILE_ANSI);
      if(log_target_continuation)
         m_target_continuation_handle = FileOpen("Logs\\" + prefix + "_target_continuation_" + run_id + ".csv", FILE_WRITE | FILE_CSV | FILE_ANSI);
      if(log_trade_lifecycle)
         m_trade_lifecycle_handle = FileOpen("Logs\\" + prefix + "_trade_lifecycle_" + run_id + ".csv", FILE_WRITE | FILE_CSV | FILE_ANSI);

      if((log_events && m_event_handle == INVALID_HANDLE) ||
         (log_snapshots && m_snapshot_handle == INVALID_HANDLE) ||
         (log_signals && m_signal_handle == INVALID_HANDLE) ||
         (log_paper_trades && m_trade_handle == INVALID_HANDLE) ||
         (log_regimes && m_regime_handle == INVALID_HANDLE) ||
         (log_shadow_opportunities && m_shadow_handle == INVALID_HANDLE) ||
         (log_thesis_decisions && m_thesis_handle == INVALID_HANDLE) ||
         (log_target_continuation && m_target_continuation_handle == INVALID_HANDLE) ||
         (log_trade_lifecycle && m_trade_lifecycle_handle == INVALID_HANDLE))
         return false;

      if(m_event_handle != INVALID_HANDLE)
         FileWrite(m_event_handle, "time", "level", "event", "detail");
      if(m_snapshot_handle != INVALID_HANDLE)
         FileWrite(m_snapshot_handle,
         "time", "bid", "ask", "spread", "trigger_open", "trigger_high", "trigger_low", "trigger_close",
         "atr_trigger", "ema_trigger", "macro_close", "atr_macro", "ema_macro", "normalized_ema_slope",
         "macro_ema_distance_atr", "trigger_ema_distance_atr", "trend_strength_atr",
         "daily_return_atr", "daily_range_atr", "daily_body_ratio", "weekly_return_atr", "weekly_range_atr",
         "body_ratio", "close_location", "expansion_atr", "extension_atr", "tick_volume", "avg_tick_volume", "tick_volume_ratio",
         "breakout_high", "breakout_low", "breakout_distance_atr", "breakout_range_atr", "impulse_score", "trigger_hour", "trigger_minute", "prior_bar_return_atr", "two_bar_momentum_atr", "trade_directional_momentum_atr", "avg_range_atr", "range_compression_ratio", "breakout_efficiency", "wick_pressure_ratio", "adx_trigger", "plus_di_trigger", "minus_di_trigger", "rsi_trigger", "di_pressure", "flow_pressure_score", "ichimoku_tenkan", "ichimoku_kijun", "ichimoku_cloud_top", "ichimoku_cloud_bottom", "ichimoku_bias", "macd_histogram", "macd_histogram_slope", "ema200_distance_atr", "supertrend_direction", "supertrend_distance_atr", "scalping_opportunity_score");
      if(m_signal_handle != INVALID_HANDLE)
         FileWrite(m_signal_handle,
         "time", "valid", "direction", "block_reason", "signal_id", "context_profile", "regime_label", "trade_management_mode", "learned_strength_score", "learned_strength_tier", "learned_context_score", "learned_context_tier", "learned_hostility_score", "learned_hostility_tier", "risk_multiplier", "profile_rr", "sl_buffer_atr", "body_ratio", "expansion_atr",
         "close_location", "extension_atr", "tick_volume_ratio", "macro_ema_distance_atr", "trigger_ema_distance_atr",
         "daily_return_atr", "daily_range_atr", "daily_body_ratio", "weekly_return_atr", "weekly_range_atr",
         "breakout_distance_atr", "breakout_range_atr", "liquidity_sweep_direction", "liquidity_sweep_atr", "displacement_score", "institutional_flow_score", "impulse_score", "trigger_hour", "trigger_minute", "prior_bar_return_atr", "two_bar_momentum_atr", "trade_directional_momentum_atr", "avg_range_atr", "range_compression_ratio", "breakout_efficiency", "wick_pressure_ratio", "setup_quality_score", "directional_di_separation", "directional_rsi_bias", "flow_context_score", "entry_model", "signal_scalping_score", "adx_trigger", "plus_di_trigger", "minus_di_trigger", "rsi_trigger", "ichimoku_bias", "macd_histogram", "macd_histogram_slope", "ema200_distance_atr", "supertrend_direction", "signal_high", "signal_low");
      if(m_trade_handle != INVALID_HANDLE)
         FileWrite(m_trade_handle,
         "signal_id", "context_profile", "symbol", "direction", "entry_time", "exit_time", "entry_price", "exit_price", "sl", "tp",
         "volume", "risk_money", "risk_reward_ratio", "sl_buffer_atr", "trade_management_mode", "entry_model",
         "trigger_hour", "trigger_minute", "risk_multiplier", "learned_strength_score", "learned_strength_tier",
         "learned_context_score", "learned_context_tier", "learned_hostility_score", "learned_hostility_tier",
         "learned_conviction_score", "learned_conviction_tier", "learned_payoff_score", "learned_quality_grade",
         "learned_exit_profile", "robust_quality_score", "robust_quality_tier", "setup_quality_score", "signal_scalping_score",
         "directional_di_separation", "directional_rsi_bias", "flow_context_score", "trade_directional_momentum_atr",
         "result_r", "exit_reason", "bars_held", "mfe_r", "mae_r");
      if(m_regime_handle != INVALID_HANDLE)
         FileWrite(m_regime_handle,
         "time", "regime", "confidence", "trend_score", "volatility_score", "structure_score", "ema_alignment_score", "bollinger_width_atr", "market_structure_score",
         "adx_trigger", "tick_volume_ratio", "expansion_atr", "breakout_range_atr", "body_ratio",
         "impulse_score", "macro_ema_distance_atr", "normalized_ema_slope");
      if(m_shadow_handle != INVALID_HANDLE)
         FileWrite(m_shadow_handle,
         "signal_id", "original_block_reason", "context_profile", "entry_model", "symbol", "direction",
         "entry_time", "exit_time", "entry_price", "exit_price", "sl", "tp", "risk_reward_ratio",
         "risk_multiplier", "trade_management_mode", "result_r", "exit_reason", "bars_held", "mfe_r",
         "mae_r", "trigger_hour", "setup_quality_score", "signal_scalping_score", "directional_di_separation",
         "trade_directional_momentum_atr", "adx_trigger", "tick_volume_ratio", "range_compression_ratio",
         "bollinger_width_atr", "ema_alignment_score", "market_structure_score", "breakout_distance_atr", "expansion_atr");
      if(m_thesis_handle != INVALID_HANDLE)
         FileWrite(m_thesis_handle,
         "signal_id", "symbol", "direction", "entry_time", "invalidation_time", "resolution_time",
         "entry_price", "invalidation_price", "original_sl", "original_tp", "initial_risk_price",
         "invalidation_result_r", "thesis_score", "bars_at_invalidation", "counterfactual_exit_price",
         "counterfactual_result_r", "counterfactual_reason", "decision_advantage_r", "decision_quality");
      if(m_target_continuation_handle != INVALID_HANDLE)
         FileWrite(m_target_continuation_handle,
         "signal_id", "symbol", "direction", "entry_time", "target_time", "resolution_time",
         "entry_price", "target_price", "initial_risk_price", "realized_target_r", "final_r",
         "max_r", "min_r", "continuation_gain_r", "retrace_from_max_r", "bars_observed",
         "reached_1_00r", "reached_1_25r", "reached_1_50r", "reached_2_00r",
         "policy_125_outcome", "policy_125_runner_r", "policy_125_combined_r", "policy_125_advantage_r",
         "policy_150_outcome", "policy_150_runner_r", "policy_150_combined_r", "policy_150_advantage_r",
         "policy_200_outcome", "policy_200_runner_r", "policy_200_combined_r", "policy_200_advantage_r",
         "quality_grade", "strength_tier", "management_mode", "trigger_hour");
      if(m_trade_lifecycle_handle != INVALID_HANDLE)
         FileWrite(m_trade_lifecycle_handle,
         "signal_id", "time", "entry_model", "direction", "bars_held", "current_price",
         "floating_r", "mfe_r", "mae_r", "thesis_score", "decision", "sl_distance_r", "tp_distance_r",
         "quality_grade", "robust_quality_score", "context_profile", "trigger_hour",
         "adx", "rsi", "tick_volume_ratio", "ema_alignment_score", "market_structure_score",
         "impulse_score", "trade_directional_momentum_atr", "bollinger_width_atr", "range_compression_ratio");

      if(m_event_handle != INVALID_HANDLE)
         FileFlush(m_event_handle);
      if(m_snapshot_handle != INVALID_HANDLE)
         FileFlush(m_snapshot_handle);
      if(m_signal_handle != INVALID_HANDLE)
         FileFlush(m_signal_handle);
      if(m_trade_handle != INVALID_HANDLE)
         FileFlush(m_trade_handle);
      if(m_regime_handle != INVALID_HANDLE)
         FileFlush(m_regime_handle);
      if(m_shadow_handle != INVALID_HANDLE)
         FileFlush(m_shadow_handle);
      if(m_thesis_handle != INVALID_HANDLE)
         FileFlush(m_thesis_handle);
      if(m_target_continuation_handle != INVALID_HANDLE)
         FileFlush(m_target_continuation_handle);
      if(m_trade_lifecycle_handle != INVALID_HANDLE)
         FileFlush(m_trade_lifecycle_handle);
      return true;
   }

   void Close()
   {
      if(m_event_handle != INVALID_HANDLE)
         FileClose(m_event_handle);
      if(m_snapshot_handle != INVALID_HANDLE)
         FileClose(m_snapshot_handle);
      if(m_signal_handle != INVALID_HANDLE)
         FileClose(m_signal_handle);
      if(m_trade_handle != INVALID_HANDLE)
         FileClose(m_trade_handle);
      if(m_regime_handle != INVALID_HANDLE)
         FileClose(m_regime_handle);
      if(m_shadow_handle != INVALID_HANDLE)
         FileClose(m_shadow_handle);
      if(m_thesis_handle != INVALID_HANDLE)
         FileClose(m_thesis_handle);
      if(m_target_continuation_handle != INVALID_HANDLE)
         FileClose(m_target_continuation_handle);
      if(m_trade_lifecycle_handle != INVALID_HANDLE)
         FileClose(m_trade_lifecycle_handle);

      m_event_handle = INVALID_HANDLE;
      m_snapshot_handle = INVALID_HANDLE;
      m_signal_handle = INVALID_HANDLE;
      m_trade_handle = INVALID_HANDLE;
      m_regime_handle = INVALID_HANDLE;
      m_shadow_handle = INVALID_HANDLE;
      m_thesis_handle = INVALID_HANDLE;
      m_target_continuation_handle = INVALID_HANDLE;
      m_trade_lifecycle_handle = INVALID_HANDLE;
   }

   void Event(const string level, const string event_name, const string detail)
   {
      if(m_event_handle == INVALID_HANDLE)
         return;

      FileWrite(m_event_handle, TimeToString(TimeCurrent(), TIME_DATE | TIME_SECONDS), level, event_name, detail);
      FileFlush(m_event_handle);
   }

   void Snapshot(const MarketSnapshot &snapshot)
   {
      if(m_snapshot_handle == INVALID_HANDLE)
         return;

      FileWrite(m_snapshot_handle,
         TimeToString(snapshot.time, TIME_DATE | TIME_SECONDS), snapshot.bid, snapshot.ask, snapshot.spread,
         snapshot.trigger_open, snapshot.trigger_high, snapshot.trigger_low, snapshot.trigger_close,
         snapshot.atr_trigger, snapshot.ema_trigger, snapshot.macro_close, snapshot.atr_macro, snapshot.ema_macro,
         snapshot.normalized_ema_slope, snapshot.macro_ema_distance_atr, snapshot.trigger_ema_distance_atr, snapshot.trend_strength_atr,
         snapshot.daily_return_atr, snapshot.daily_range_atr, snapshot.daily_body_ratio, snapshot.weekly_return_atr, snapshot.weekly_range_atr,
         snapshot.body_ratio, snapshot.close_location, snapshot.expansion_atr,
         snapshot.extension_atr, snapshot.tick_volume, snapshot.avg_tick_volume, snapshot.tick_volume_ratio,
         snapshot.breakout_high, snapshot.breakout_low, snapshot.breakout_distance_atr, snapshot.breakout_range_atr,
         snapshot.impulse_score, snapshot.trigger_hour, snapshot.trigger_minute, snapshot.prior_bar_return_atr, snapshot.two_bar_momentum_atr, snapshot.trade_directional_momentum_atr, snapshot.avg_range_atr, snapshot.range_compression_ratio, snapshot.breakout_efficiency, snapshot.wick_pressure_ratio, snapshot.adx_trigger, snapshot.plus_di_trigger, snapshot.minus_di_trigger, snapshot.rsi_trigger, snapshot.di_pressure, snapshot.flow_pressure_score, snapshot.ichimoku_tenkan, snapshot.ichimoku_kijun, snapshot.ichimoku_cloud_top, snapshot.ichimoku_cloud_bottom, snapshot.ichimoku_bias, snapshot.macd_histogram, snapshot.macd_histogram_slope, snapshot.ema200_distance_atr, snapshot.supertrend_direction, snapshot.supertrend_distance_atr, snapshot.scalping_opportunity_score);
      FileFlush(m_snapshot_handle);
   }

   void Signal(const MarketSnapshot &snapshot, const SignalResult &signal)
   {
      if(m_signal_handle == INVALID_HANDLE)
         return;

      FileWrite(m_signal_handle,
         TimeToString(snapshot.time, TIME_DATE | TIME_SECONDS), signal.valid ? "true" : "false",
          CAVB_DirectionToString(signal.direction), CAVB_BlockReasonToString(signal.block_reason), signal.signal_id, signal.context_profile, signal.regime_label, signal.trade_management_mode, signal.learned_strength_score, signal.learned_strength_tier, signal.learned_context_score, signal.learned_context_tier, signal.learned_hostility_score, signal.learned_hostility_tier, signal.risk_multiplier, signal.risk_reward_ratio, signal.sl_buffer_atr,
         signal.body_ratio, signal.expansion_atr, signal.close_location, signal.extension_atr,
         snapshot.tick_volume_ratio, snapshot.macro_ema_distance_atr, snapshot.trigger_ema_distance_atr,
         snapshot.daily_return_atr, snapshot.daily_range_atr, snapshot.daily_body_ratio, snapshot.weekly_return_atr, snapshot.weekly_range_atr,
         snapshot.breakout_distance_atr, snapshot.breakout_range_atr, snapshot.liquidity_sweep_direction, snapshot.liquidity_sweep_atr, snapshot.displacement_score, snapshot.institutional_flow_score, snapshot.impulse_score, snapshot.trigger_hour, snapshot.trigger_minute,
         snapshot.prior_bar_return_atr, snapshot.two_bar_momentum_atr, signal.trade_directional_momentum_atr,
         snapshot.avg_range_atr, snapshot.range_compression_ratio, snapshot.breakout_efficiency, snapshot.wick_pressure_ratio,
         signal.setup_quality_score, signal.directional_di_separation, signal.directional_rsi_bias, signal.flow_context_score, signal.entry_model, signal.scalping_opportunity_score, snapshot.adx_trigger, snapshot.plus_di_trigger, snapshot.minus_di_trigger, snapshot.rsi_trigger, snapshot.ichimoku_bias, snapshot.macd_histogram, snapshot.macd_histogram_slope, snapshot.ema200_distance_atr, snapshot.supertrend_direction, signal.signal_high, signal.signal_low);
      FileFlush(m_signal_handle);
   }

   void Regime(const MarketSnapshot &snapshot, const RegimeState &state)
   {
      if(m_regime_handle == INVALID_HANDLE)
         return;

      FileWrite(m_regime_handle,
         TimeToString(snapshot.time, TIME_DATE | TIME_SECONDS), state.label, state.confidence,
         state.trend_score, state.volatility_score, state.structure_score, snapshot.ema_alignment_score, snapshot.bollinger_width_atr, snapshot.market_structure_score,
         snapshot.adx_trigger, snapshot.tick_volume_ratio, snapshot.expansion_atr, snapshot.breakout_range_atr,
         snapshot.body_ratio, snapshot.impulse_score, snapshot.macro_ema_distance_atr, snapshot.normalized_ema_slope);
      FileFlush(m_regime_handle);
   }

   void PaperTrade(const string signal_id,
                   const string context_profile,
                   const string symbol,
                   const ENUM_SIGNAL_DIRECTION direction,
                   const datetime entry_time,
                   const datetime exit_time,
                   const double entry_price,
                   const double exit_price,
                   const double sl,
                   const double tp,
                   const double volume,
                   const double risk_money,
                   const double risk_reward_ratio,
                   const double sl_buffer_atr,
                   const string trade_management_mode,
                   const string entry_model,
                   const int trigger_hour,
                   const int trigger_minute,
                   const double risk_multiplier,
                   const double learned_strength_score,
                   const string learned_strength_tier,
                   const double learned_context_score,
                   const string learned_context_tier,
                   const double learned_hostility_score,
                   const string learned_hostility_tier,
                    const double learned_conviction_score,
                    const string learned_conviction_tier,
                    const double learned_payoff_score,
                    const string learned_quality_grade,
                    const string learned_exit_profile,
                     const double robust_quality_score,
                     const string robust_quality_tier,
                    const double setup_quality_score,
                   const double signal_scalping_score,
                   const double directional_di_separation,
                   const double directional_rsi_bias,
                   const double flow_context_score,
                   const double trade_directional_momentum_atr,
                   const double result_r,
                   const string exit_reason,
                   const int bars_held,
                   const double mfe_r,
                   const double mae_r)
   {
      if(m_trade_handle == INVALID_HANDLE)
         return;

      FileWrite(m_trade_handle,
         signal_id, context_profile, symbol, CAVB_DirectionToString(direction),
         TimeToString(entry_time, TIME_DATE | TIME_SECONDS), TimeToString(exit_time, TIME_DATE | TIME_SECONDS),
         entry_price, exit_price, sl, tp, volume, risk_money, risk_reward_ratio, sl_buffer_atr, trade_management_mode,
         entry_model, trigger_hour, trigger_minute, risk_multiplier, learned_strength_score, learned_strength_tier,
          learned_context_score, learned_context_tier, learned_hostility_score, learned_hostility_tier,
          learned_conviction_score, learned_conviction_tier, learned_payoff_score, learned_quality_grade,
          learned_exit_profile, robust_quality_score, robust_quality_tier, setup_quality_score, signal_scalping_score,
         directional_di_separation, directional_rsi_bias, flow_context_score, trade_directional_momentum_atr,
         result_r, exit_reason, bars_held, mfe_r, mae_r);
      FileFlush(m_trade_handle);
   }

   void ShadowOpportunity(const string signal_id,
                          const string original_block_reason,
                          const string context_profile,
                          const string entry_model,
                          const string symbol,
                          const ENUM_SIGNAL_DIRECTION direction,
                          const datetime entry_time,
                          const datetime exit_time,
                          const double entry_price,
                          const double exit_price,
                          const double sl,
                          const double tp,
                          const double risk_reward_ratio,
                          const double risk_multiplier,
                          const string trade_management_mode,
                          const double result_r,
                          const string exit_reason,
                          const int bars_held,
                          const double mfe_r,
                          const double mae_r,
                          const int trigger_hour,
                          const double setup_quality_score,
                          const double scalping_score,
                          const double directional_di_separation,
                          const double trade_directional_momentum_atr,
                          const double adx_trigger,
                          const double tick_volume_ratio,
                          const double range_compression_ratio,
                          const double bollinger_width_atr,
                          const double ema_alignment_score,
                          const double market_structure_score,
                          const double breakout_distance_atr,
                          const double expansion_atr)
   {
      if(m_shadow_handle == INVALID_HANDLE)
         return;

      FileWrite(m_shadow_handle,
         signal_id, original_block_reason, context_profile, entry_model, symbol, CAVB_DirectionToString(direction),
         TimeToString(entry_time, TIME_DATE | TIME_SECONDS), TimeToString(exit_time, TIME_DATE | TIME_SECONDS),
         entry_price, exit_price, sl, tp, risk_reward_ratio, risk_multiplier, trade_management_mode,
         result_r, exit_reason, bars_held, mfe_r, mae_r, trigger_hour, setup_quality_score, scalping_score,
         directional_di_separation, trade_directional_momentum_atr, adx_trigger, tick_volume_ratio,
         range_compression_ratio, bollinger_width_atr, ema_alignment_score, market_structure_score,
         breakout_distance_atr, expansion_atr);
      FileFlush(m_shadow_handle);
   }

   void TradeLifecycle(const string signal_id,
                       const datetime when,
                       const string entry_model,
                       const ENUM_SIGNAL_DIRECTION direction,
                       const int bars_held,
                       const double current_price,
                       const double floating_r,
                       const double mfe_r,
                       const double mae_r,
                       const double thesis_score,
                       const string decision,
                       const double sl_distance_r,
                       const double tp_distance_r,
                       const string quality_grade,
                       const double robust_quality_score,
                       const string context_profile,
                       const int trigger_hour,
                       const MarketSnapshot &snapshot)
   {
      if(m_trade_lifecycle_handle == INVALID_HANDLE)
         return;

      FileWrite(m_trade_lifecycle_handle,
         signal_id, TimeToString(when, TIME_DATE | TIME_SECONDS), entry_model,
         CAVB_DirectionToString(direction), bars_held, current_price, floating_r, mfe_r, mae_r,
         thesis_score, decision, sl_distance_r, tp_distance_r, quality_grade, robust_quality_score,
         context_profile, trigger_hour, snapshot.adx_trigger, snapshot.rsi_trigger,
         snapshot.tick_volume_ratio, snapshot.ema_alignment_score, snapshot.market_structure_score,
         snapshot.impulse_score, snapshot.trade_directional_momentum_atr,
         snapshot.bollinger_width_atr, snapshot.range_compression_ratio);
      FileFlush(m_trade_lifecycle_handle);
   }

   void ThesisDecision(const string signal_id,
                       const string symbol,
                       const ENUM_SIGNAL_DIRECTION direction,
                       const datetime entry_time,
                       const datetime invalidation_time,
                       const datetime resolution_time,
                       const double entry_price,
                       const double invalidation_price,
                       const double original_sl,
                       const double original_tp,
                       const double initial_risk_price,
                       const double invalidation_result_r,
                       const double thesis_score,
                       const int bars_at_invalidation,
                       const double counterfactual_exit_price,
                       const double counterfactual_result_r,
                       const string counterfactual_reason,
                       const double decision_advantage_r,
                       const string decision_quality)
   {
      if(m_thesis_handle == INVALID_HANDLE)
         return;

      FileWrite(m_thesis_handle,
         signal_id, symbol, CAVB_DirectionToString(direction),
         TimeToString(entry_time, TIME_DATE | TIME_SECONDS),
         TimeToString(invalidation_time, TIME_DATE | TIME_SECONDS),
         TimeToString(resolution_time, TIME_DATE | TIME_SECONDS),
         entry_price, invalidation_price, original_sl, original_tp, initial_risk_price,
         invalidation_result_r, thesis_score, bars_at_invalidation, counterfactual_exit_price,
         counterfactual_result_r, counterfactual_reason, decision_advantage_r, decision_quality);
      FileFlush(m_thesis_handle);
   }

   void TargetContinuation(const string signal_id,
                           const string symbol,
                           const ENUM_SIGNAL_DIRECTION direction,
                           const datetime entry_time,
                           const datetime target_time,
                           const datetime resolution_time,
                           const double entry_price,
                           const double target_price,
                           const double initial_risk_price,
                           const double realized_target_r,
                           const double final_r,
                           const double max_r,
                           const double min_r,
                           const int bars_observed,
                           const string policy_125_outcome,
                           const double policy_125_runner_r,
                           const string policy_150_outcome,
                           const double policy_150_runner_r,
                           const string policy_200_outcome,
                           const double policy_200_runner_r,
                           const string quality_grade,
                           const string strength_tier,
                           const string management_mode,
                           const int trigger_hour)
   {
      if(m_target_continuation_handle == INVALID_HANDLE)
         return;

      double continuation_gain_r = max_r - realized_target_r;
      double retrace_from_max_r = max_r - final_r;
      double close_fraction = MathMax(0.0, MathMin(1.0, Target_Continuation_Audit_Close_Percent / 100.0));
      double runner_fraction = 1.0 - close_fraction;
      double combined_125 = close_fraction * realized_target_r + runner_fraction * policy_125_runner_r;
      double combined_150 = close_fraction * realized_target_r + runner_fraction * policy_150_runner_r;
      double combined_200 = close_fraction * realized_target_r + runner_fraction * policy_200_runner_r;
      FileWrite(m_target_continuation_handle,
         signal_id, symbol, CAVB_DirectionToString(direction),
         TimeToString(entry_time, TIME_DATE | TIME_SECONDS),
         TimeToString(target_time, TIME_DATE | TIME_SECONDS),
         TimeToString(resolution_time, TIME_DATE | TIME_SECONDS),
         entry_price, target_price, initial_risk_price, realized_target_r, final_r,
         max_r, min_r, continuation_gain_r, retrace_from_max_r, bars_observed,
         max_r >= 1.00 ? 1 : 0, max_r >= 1.25 ? 1 : 0, max_r >= 1.50 ? 1 : 0, max_r >= 2.00 ? 1 : 0,
         policy_125_outcome, policy_125_runner_r, combined_125, combined_125 - realized_target_r,
         policy_150_outcome, policy_150_runner_r, combined_150, combined_150 - realized_target_r,
         policy_200_outcome, policy_200_runner_r, combined_200, combined_200 - realized_target_r,
         quality_grade, strength_tier, management_mode, trigger_hour);
      FileFlush(m_target_continuation_handle);
   }
};

#endif
















