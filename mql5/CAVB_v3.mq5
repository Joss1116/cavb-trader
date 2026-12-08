#property strict
#property version   "3.00"
#property description "CAVB v3.0 - Context-Aware Volatility Breakout"
#property description "Phase 3 demo forward test: protected demo-only order execution when explicitly enabled."

#include <CAVB\Config.mqh>
#include <CAVB\Types.mqh>
#include <CAVB\Utils.mqh>
#include <CAVB\Logger.mqh>
#include <CAVB\Indicators.mqh>
#include <CAVB\MarketData.mqh>
#include <CAVB\RegimeEngine.mqh>
#include <CAVB\SignalEngine.mqh>
#include <CAVB\TradeHorizonEngine.mqh>
#include <CAVB\EntryValidator.mqh>
#include <CAVB\RiskEngine.mqh>
#include <CAVB\PortfolioRisk.mqh>
#include <CAVB\ExecutionEngine.mqh>
#include <CAVB\PaperExecution.mqh>
#include <CAVB\ShadowOpportunity.mqh>
#include <CAVB\CompressionBreakoutEngine.mqh>
#include <CAVB\CompressionRetestEngine.mqh>
#include <CAVB\MeanReversionEngine.mqh>
#include <CAVB\TrendPullbackExpansionEngine.mqh>
#include <CAVB\LiquiditySweepReclaimEngine.mqh>
#include <CAVB\STMACDConfirmationEngine.mqh>
#include <CAVB\PositionManager.mqh>
#include <CAVB\RiskGuardian.mqh>
#include <CAVB\Metrics.mqh>

CAVBLogger g_logger;
CAVBIndicators g_indicators;
CAVBMarketData g_market_data;
CAVBRegimeEngine g_regime_engine;
CAVBSignalEngine g_signal_engine;
CAVBTradeHorizonEngine g_trade_horizon_engine;
CAVBEntryValidator g_entry_validator;
CAVBRiskEngine g_risk_engine;
CAVBPortfolioRisk g_portfolio_risk;
CAVBExecutionEngine g_execution_engine;
CAVBPaperExecution g_paper_execution;
CAVBShadowOpportunity g_shadow_opportunity;
CAVBCompressionBreakoutEngine g_compression_breakout_engine;
CAVBCompressionRetestEngine g_compression_retest_engine;
CAVBMeanReversionEngine g_mean_reversion_engine;
CAVBTrendPullbackExpansionEngine g_trend_pullback_expansion_engine;
CAVBLiquiditySweepReclaimEngine g_liquidity_sweep_reclaim_engine;
CAVBSTMACDConfirmationEngine g_stmacd_confirmation_engine;
CAVBPositionManager g_position_manager;
CAVBRiskGuardian g_risk_guardian;

SymbolSpecs g_specs;
SignalResult g_compression_retest_candidate;
ENUM_CAVB_STATE g_state = STATE_INITIALIZING;
int g_tick_debug_count = 0;

bool ValidateInputs()
{
   if(EMA_Period <= 0 || Trigger_EMA_Period <= 0 || ATR_Period <= 0 || ADX_Period <= 0 || RSI_Period <= 0 || Trigger_EMA200_Period <= 0)
      return false;
   if(EMA_Slope_Lookback <= 0 || Breakout_Lookback <= 0)
      return false;
   if(Risk_Percent <= 0.0 || Max_Risk_Percent <= 0.0 || Risk_Percent > Max_Risk_Percent)
      return false;
   if(Min_Body_Ratio < 0.0 || Min_Body_Ratio > 1.0)
      return false;
   if(Min_Long_Close_Location < 0.0 || Min_Long_Close_Location > 1.0)
      return false;
   if(Max_Short_Close_Location < 0.0 || Max_Short_Close_Location > 1.0)
      return false;
   if(Risk_Reward_Ratio <= 0.0)
      return false;
   if(Ichimoku_Tenkan_Period <= 0 || Ichimoku_Kijun_Period <= 0 || Ichimoku_Senkou_Period <= 0)
      return false;
   if(MACD_Fast_EMA <= 0 || MACD_Slow_EMA <= MACD_Fast_EMA || MACD_Signal_SMA <= 0)
      return false;

   return true;
}

void LogBlockedSignal(const MarketSnapshot &snapshot, const ENUM_BLOCK_REASON reason)
{
   SignalResult blocked;
   ZeroMemory(blocked);
   blocked.valid = false;
   blocked.direction = SIGNAL_NONE;
   blocked.block_reason = reason;
   blocked.signal_id = "";
   g_logger.Signal(snapshot, blocked);
}

void TrackShadowRejected(const MarketSnapshot &snapshot, const SignalResult &signal, const ENUM_BLOCK_REASON reason)
{
   SignalResult shadow_signal = signal;
   shadow_signal.valid = true;
   RiskResult shadow_risk = g_risk_engine.CalculatePreview(snapshot, shadow_signal);
   g_shadow_opportunity.TrackRejected(snapshot, signal, shadow_risk, reason);
}

void TrackCompressionBreakoutShadow(const MarketSnapshot &snapshot)
{
   SignalResult candidate = g_compression_breakout_engine.EvaluateShadow(snapshot);
   if(!candidate.valid)
      return;
   RiskResult risk = g_risk_engine.CalculatePreview(snapshot, candidate);
   g_shadow_opportunity.TrackRejected(snapshot, candidate, risk, BLOCK_NONE);
}

void TrackCompressionRetestShadow(const MarketSnapshot &snapshot)
{
   g_compression_retest_candidate = g_compression_retest_engine.EvaluateShadow(snapshot);
   if(!g_compression_retest_candidate.valid)
      return;
   RiskResult risk = g_risk_engine.CalculatePreview(snapshot, g_compression_retest_candidate);
   g_shadow_opportunity.TrackRejected(snapshot, g_compression_retest_candidate, risk, BLOCK_NONE);
}

void TrackMeanReversionShadow(const MarketSnapshot &snapshot)
{
   SignalResult candidate = g_mean_reversion_engine.EvaluateShadow(snapshot);
   if(!candidate.valid)
      return;
   RiskResult risk = g_risk_engine.CalculatePreview(snapshot, candidate);
   g_shadow_opportunity.TrackRejected(snapshot, candidate, risk, BLOCK_NONE);
}

void TrackTrendPullbackExpansionShadow(const MarketSnapshot &snapshot)
{
   SignalResult candidate = g_trend_pullback_expansion_engine.EvaluateShadow(snapshot);
   if(!candidate.valid)
      return;
   RiskResult risk = g_risk_engine.CalculatePreview(snapshot, candidate);
   g_shadow_opportunity.TrackRejected(snapshot, candidate, risk, BLOCK_NONE);
}

void TrackLiquiditySweepReclaimShadow(const MarketSnapshot &snapshot)
{
   SignalResult candidate = g_liquidity_sweep_reclaim_engine.EvaluateShadow(snapshot);
   if(!candidate.valid)
      return;
   RiskResult risk = g_risk_engine.CalculatePreview(snapshot, candidate);
   g_shadow_opportunity.TrackRejected(snapshot, candidate, risk, BLOCK_NONE);
}

void TrackSTMACDDelayedConfirmationShadow(const MarketSnapshot &snapshot)
{
   SignalResult candidate = g_stmacd_confirmation_engine.EvaluateShadow(snapshot);
   string decision = g_stmacd_confirmation_engine.LastDecision();
   if(decision == "REJECTED")
      g_logger.Event("INFO", "STMACD_DELAYED_CONFIRMATION_REJECTED", "The armed weak impulse did not persist through the next closed bar.");
   if(!candidate.valid)
      return;
   RiskResult risk = g_risk_engine.CalculatePreview(snapshot, candidate);
   g_shadow_opportunity.TrackRejected(snapshot, candidate, risk, BLOCK_NONE);
   g_logger.Event("INFO", "STMACD_DELAYED_CONFIRMATION_ACCEPTED",
      "signal_id=" + candidate.signal_id
      + ";direction=" + CAVB_DirectionToString(candidate.direction)
      + ";momentum_atr=" + DoubleToString(candidate.trade_directional_momentum_atr, 3)
      + ";directional_di=" + DoubleToString(candidate.directional_di_separation, 2));
}

void ApplySTMACDSegmentCalibration(const MarketSnapshot &snapshot, SignalResult &signal)
{
   if(!Use_STMACD_Segment_Calibration || !signal.valid || signal.entry_model != "SUPERTREND_MACD")
      return;

   bool negative_segment = signal.direction == SIGNAL_SHORT
      && ((snapshot.trigger_hour == 9 && signal.learned_quality_grade == "B")
         || signal.learned_quality_grade == "A+"
         || signal.learned_strength_tier == "BASE"
         || (snapshot.trigger_hour == 15 && signal.learned_strength_tier == "QUALITY"));
   bool positive_segment = signal.direction == SIGNAL_LONG
      && (snapshot.trigger_hour == 15
         || (snapshot.trigger_hour == 9 && signal.learned_strength_tier == "QUALITY"));

   double calibration = 1.0;
   string segment = "BASELINE";
   if(negative_segment)
   {
      calibration = MathMax(0.0, MathMin(1.0, STMACD_Segment_Negative_Risk_Multiplier));
      segment = "ROBUST_NEGATIVE";
   }
   else if(positive_segment)
   {
      calibration = MathMax(1.0, STMACD_Segment_Positive_Risk_Multiplier);
      segment = "ROBUST_POSITIVE";
   }

   if(calibration == 1.0)
      return;
   signal.risk_multiplier *= calibration;
   g_logger.Event("INFO", "STMACD_SEGMENT_CALIBRATION",
      "signal_id=" + signal.signal_id
      + ";segment=" + segment
      + ";direction=" + CAVB_DirectionToString(signal.direction)
      + ";hour=" + IntegerToString(snapshot.trigger_hour)
      + ";quality=" + signal.learned_quality_grade
      + ";strength=" + signal.learned_strength_tier
      + ";calibration=" + DoubleToString(calibration, 3)
      + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3));
}

void ApplyCompressionBreakoutCalibration(const MarketSnapshot &snapshot, SignalResult &signal)
{
   if(!Use_Compression_Breakout_H14_Calibration
      || !signal.valid
      || signal.entry_model != "COMPRESSION_BREAKOUT"
      || snapshot.trigger_hour != 14)
      return;

   double calibration = MathMax(1.0, Compression_Breakout_H14_Risk_Multiplier);
   if(calibration == 1.0)
      return;

   signal.risk_multiplier *= calibration;
   g_logger.Event("INFO", "COMPRESSION_BREAKOUT_H14_CALIBRATION",
      "signal_id=" + signal.signal_id
      + ";direction=" + CAVB_DirectionToString(signal.direction)
      + ";hour=" + IntegerToString(snapshot.trigger_hour)
      + ";calibration=" + DoubleToString(calibration, 3)
      + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3));
}

void ApplyExecutionCostRiskGuard(const MarketSnapshot &snapshot, SignalResult &signal)
{
   if(!Use_Execution_Cost_Risk_Guard || !signal.valid)
      return;

   RiskResult preview = g_risk_engine.CalculatePreview(snapshot, signal);
   if(!preview.valid || preview.stop_distance_price <= 0.0)
      return;

   double spread_cost_r = snapshot.spread / preview.stop_distance_price;
   double rolling_slippage_r = g_execution_engine.RollingSlippageR();
   double expected_cost_r = rolling_slippage_r
      + MathMax(0.0, Execution_Cost_Estimated_Slippage_R)
      + MathMax(0.0, Execution_Cost_Estimated_Commission_R);
   double soft_limit = MathMax(0.0, Execution_Cost_Soft_Limit_R);
   double hard_limit = MathMax(soft_limit + 0.0001, Execution_Cost_Hard_Limit_R);
   double floor_multiplier = MathMax(0.0, MathMin(1.0, Execution_Cost_Min_Risk_Multiplier));
   double cost_multiplier = 1.0;
   if(expected_cost_r >= hard_limit)
      cost_multiplier = floor_multiplier;
   else if(expected_cost_r > soft_limit)
   {
      double pressure = (expected_cost_r - soft_limit) / (hard_limit - soft_limit);
      cost_multiplier = 1.0 - pressure * (1.0 - floor_multiplier);
   }

   if(cost_multiplier < 1.0)
      signal.risk_multiplier *= cost_multiplier;
   g_logger.Event("INFO", "EXECUTION_COST_RISK_GUARD",
      "signal_id=" + signal.signal_id
      + ";spread_cost_r=" + DoubleToString(spread_cost_r, 4)
      + ";rolling_slippage_r=" + DoubleToString(rolling_slippage_r, 4)
      + ";slippage_samples=" + IntegerToString(g_execution_engine.SlippageSamples())
      + ";estimated_slippage_r=" + DoubleToString(Execution_Cost_Estimated_Slippage_R, 4)
      + ";estimated_commission_r=" + DoubleToString(Execution_Cost_Estimated_Commission_R, 4)
      + ";expected_cost_r=" + DoubleToString(expected_cost_r, 4)
      + ";cost_multiplier=" + DoubleToString(cost_multiplier, 3)
      + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3));
}

void ApplyOperationalStateRisk(SignalResult &signal)
{
   if(!Use_Operational_State_Engine || !signal.valid)
      return;

   double execution_cost_r = g_execution_engine.RollingSlippageR()
      + g_execution_engine.RollingCommissionR()
      + MathMax(0.0, Execution_Cost_Estimated_Slippage_R)
      + MathMax(0.0, Execution_Cost_Estimated_Commission_R);
   double daily_dd = g_risk_guardian.DailyDrawdownPercent();
   double equity_dd = g_risk_guardian.EquityDrawdownPercent();
   string state = "NORMAL";
   double multiplier = 1.0;

   if(execution_cost_r >= Operational_Defensive_Cost_R
      || daily_dd >= Operational_Defensive_Daily_DD_Percent
      || equity_dd >= Operational_Defensive_Equity_DD_Percent)
   {
      state = "DEFENSIVE";
      multiplier = MathMax(0.0, MathMin(1.0, Operational_Defensive_Risk_Multiplier));
   }
   else if(execution_cost_r >= Operational_Caution_Cost_R
      || daily_dd >= Operational_Caution_Daily_DD_Percent
      || equity_dd >= Operational_Caution_Equity_DD_Percent)
   {
      state = "CAUTION";
      multiplier = MathMax(0.0, MathMin(1.0, Operational_Caution_Risk_Multiplier));
   }

   signal.risk_multiplier *= multiplier;
   g_logger.Event("INFO", "OPERATIONAL_STATE",
      "signal_id=" + signal.signal_id
      + ";state=" + state
      + ";execution_cost_r=" + DoubleToString(execution_cost_r, 4)
      + ";daily_dd_percent=" + DoubleToString(daily_dd, 3)
      + ";equity_dd_percent=" + DoubleToString(equity_dd, 3)
      + ";state_multiplier=" + DoubleToString(multiplier, 3)
      + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3));
}

int OnInit()
{
   g_state = STATE_INITIALIZING;

   if(!ValidateInputs())
   {
      Print("CAVB: invalid input parameters.");
      g_state = STATE_ERROR;
      return INIT_PARAMETERS_INCORRECT;
   }

   if(!g_logger.Init(TradeComment, Log_Events, Log_Snapshots, Log_Signals, Log_Paper_Trades, Log_Regimes, Log_Shadow_Opportunities, Log_Thesis_Decisions, Log_Target_Continuation, Log_Trade_Lifecycle))
   {
      Print("CAVB: logger initialization failed.");
      g_state = STATE_ERROR;
      return INIT_FAILED;
   }

   if(!g_market_data.Init(_Symbol, Trigger_Timeframe, Trend_Timeframe, g_specs))
   {
      Print("CAVB: could not load symbol specifications.");
      g_logger.Event("ERROR", "SYMBOL_SPECS", "Could not load symbol specifications.");
      g_state = STATE_ERROR;
      return INIT_FAILED;
   }

   if(!g_indicators.Init(_Symbol, Trend_Timeframe, Trigger_Timeframe, EMA_Period, Trigger_EMA_Period, Trigger_EMA50_Period, Bollinger_Period, Bollinger_Deviation, ATR_Period, ADX_Period, RSI_Period, Ichimoku_Tenkan_Period, Ichimoku_Kijun_Period, Ichimoku_Senkou_Period, MACD_Fast_EMA, MACD_Slow_EMA, MACD_Signal_SMA, Trigger_EMA200_Period))
   {
      Print("CAVB: could not create indicator handles.");
      g_logger.Event("ERROR", "INDICATORS", "Could not create indicator handles.");
      g_state = STATE_ERROR;
      return INIT_FAILED;
   }

   g_risk_guardian.Init();
   g_shadow_opportunity.Init();
   g_execution_engine.Init();
   if(!MQLInfoInteger(MQL_TESTER))
      EventSetTimer(30);
   Comment(EnableTrading ? "CAVB v3.0 running - DEMO forward test armed" : "CAVB v3.0 running - paper/research mode");
   Print(EnableTrading ? "CAVB v3.0 initialized. Demo forward test mode armed." : "CAVB v3.0 initialized. Paper/research mode.");
   g_logger.Event("INFO", "INIT", EnableTrading ? "CAVB v3.0 initialized with protected demo execution enabled." : "CAVB v3.0 initialized in paper/research mode.");
   g_logger.Event("INFO", "CONFIG_DAILY_MODE",
      "Use_Daily_Opportunity_Mode=" + (Use_Daily_Opportunity_Mode ? "true" : "false")
      + ";Daily_Min_Body_Ratio=" + DoubleToString(Daily_Min_Body_Ratio, 2)
      + ";Daily_Min_Expansion_ATR=" + DoubleToString(Daily_Min_Expansion_ATR, 2)
      + ";Daily_Min_Impulse_Score=" + DoubleToString(Daily_Min_Impulse_Score, 2)
      + ";Daily_Min_TickVolume_Ratio=" + DoubleToString(Daily_Min_TickVolume_Ratio, 2)
      + ";Daily_Min_Breakout_Distance_ATR=" + DoubleToString(Daily_Min_Breakout_Distance_ATR, 2)
      + ";Daily_Max_Breakout_Distance_ATR=" + DoubleToString(Daily_Max_Breakout_Distance_ATR, 2)
      + ";Daily_Allowed_Hours=" + Daily_Allowed_Hours
      + ";Daily_Blocked_Hours=" + Daily_Blocked_Hours
      + ";Daily_Require_Macro_Direction=" + (Daily_Require_Macro_Direction ? "true" : "false")
      + ";Daily_Require_Trigger_EMA_Side=" + (Daily_Require_Trigger_EMA_Side ? "true" : "false"));

   g_logger.Event("INFO", "CONFIG_ADAPTIVE_PROFILES",
      "Use_Adaptive_Daily_Profiles=" + (Use_Adaptive_Daily_Profiles ? "true" : "false")
      + ";P1=" + Adaptive_Profile1_Name + ":" + Adaptive_Profile1_Hours
      + ";P2=" + Adaptive_Profile2_Name + ":" + Adaptive_Profile2_Hours
      + ";P3=" + Adaptive_Profile3_Name + ":" + Adaptive_Profile3_Hours);

   g_logger.Event("INFO", "CONFIG_PREDICTIVE_CONTEXT",
      "Daily_Min_Trade_Directional_Momentum_ATR=" + DoubleToString(Daily_Min_Trade_Directional_Momentum_ATR, 2)
      + ";Daily_Min_Breakout_Efficiency=" + DoubleToString(Daily_Min_Breakout_Efficiency, 2)
      + ";Daily_Min_Setup_Quality_Score=" + DoubleToString(Daily_Min_Setup_Quality_Score, 2)
      + ";Daily_Max_Range_Compression_Ratio=" + DoubleToString(Daily_Max_Range_Compression_Ratio, 2)
      + ";Trigger_Timeframe=" + IntegerToString((int)Trigger_Timeframe)
      + ";EnableTrading=" + (EnableTrading ? "true" : "false")
      + ";Demo_Only_Execution=" + (Demo_Only_Execution ? "true" : "false")
      + ";Use_Adaptive_Trade_Management=" + (Use_Adaptive_Trade_Management ? "true" : "false")
      + ";Use_Flow_Context_Filter=" + (Use_Flow_Context_Filter ? "true" : "false")
      + ";Flow_Min_ADX=" + DoubleToString(Flow_Min_ADX, 2)
      + ";Flow_Min_DI_Separation=" + DoubleToString(Flow_Min_DI_Separation, 2)
      + ";Flow_Min_Context_Score=" + DoubleToString(Flow_Min_Context_Score, 2));
   g_logger.Event("INFO", "CONFIG_SCALPING_MODELS",
      "Use_Scalping_Opportunity_Models=" + (Use_Scalping_Opportunity_Models ? "true" : "false")
      + ";Ichimoku=" + (Enable_Ichimoku_Trend_Entries ? "true" : "false")
      + ";SuperTrend_MACD=" + (Enable_SuperTrend_MACD_Entries ? "true" : "false")
      + ";RSI_EMA200_Pullback=" + (Enable_RSI_EMA200_Pullback_Entries ? "true" : "false")
      + ";Scalping_Min_Opportunity_Score=" + DoubleToString(Scalping_Min_Opportunity_Score, 2)
      + ";Scalping_Min_ADX=" + DoubleToString(Scalping_Min_ADX, 2));
   g_logger.Event("INFO", "CONFIG_ENTRY_EXIT_TUNING",
      "Use_Entry_Model_Exit_Tuning=" + (Use_Entry_Model_Exit_Tuning ? "true" : "false")
      + ";STMACD_RR=" + DoubleToString(STMACD_Risk_Reward_Ratio, 2)
      + ";RSI_EMA200_RR=" + DoubleToString(RSI_EMA200_Risk_Reward_Ratio, 2)
      + ";Ichimoku_RR=" + DoubleToString(Ichimoku_Risk_Reward_Ratio, 2));
   g_logger.Event("INFO", "CONFIG_LEARNED_PRODUCTION_ROUTING",
      "Use_Learned_Production_Routing=" + (Use_Learned_Production_Routing ? "true" : "false")
      + ";RSI_Priority_Bonus=" + DoubleToString(Learned_RSI_Priority_Bonus, 2)
      + ";STMACD_Hour10_Penalty=" + DoubleToString(Learned_STMACD_Hour10_Penalty, 2)
      + ";STMACD_H9_RR=" + DoubleToString(Learned_STMACD_Hour9_RR, 2)
      + ";STMACD_H15_Strong_RR=" + DoubleToString(Learned_STMACD_Hour15_Strong_RR, 2)
      + ";RSI_Base_RR=" + DoubleToString(Learned_RSI_Base_RR, 2)
      + ";RSI_Strong_RR=" + DoubleToString(Learned_RSI_Strong_RR, 2));
   if(EnableTrading)
      g_logger.Event("WARN", "DEMO_EXECUTION_ARMED", "Order sending is enabled only when broker account is demo and algo trading is allowed.");

   g_state = STATE_READY;
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(!MQLInfoInteger(MQL_TESTER))
      EventKillTimer();
   Comment("");
   g_logger.Event("INFO", "PAPER_SUMMARY", "opens=" + IntegerToString(g_paper_execution.OpenCount()) + ";closes=" + IntegerToString(g_paper_execution.CloseCount()));
   g_logger.Event("INFO", "DEINIT", "Reason=" + IntegerToString(reason));
   g_indicators.Release();
   g_logger.Close();
}

void OnTimer()
{
   g_logger.Event("INFO", "HEARTBEAT", "EA timer active; waiting for market ticks/new trigger bars.");
   Comment((EnableTrading ? "CAVB v3.0 running - DEMO forward test armed" : "CAVB v3.0 running - paper/research mode") + "\nLast heartbeat: " + TimeToString(TimeCurrent(), TIME_DATE | TIME_SECONDS));
}

void OnTick()
{
   g_tick_debug_count++;
   if(g_tick_debug_count <= 5)
      g_logger.Event("INFO", "TICK_SEEN", "First tester/live ticks are reaching OnTick. Count=" + IntegerToString(g_tick_debug_count));
   g_risk_guardian.Update();
   g_shadow_opportunity.Manage(g_logger);
   g_position_manager.Manage();
   g_paper_execution.Manage(g_logger);

   if(g_risk_guardian.Locked())
   {
      g_state = STATE_LOCKED;
      g_logger.Event("WARN", "RISK_GUARDIAN_LOCKED", g_risk_guardian.LockReason());
      return;
   }

   if(!g_market_data.IsNewTriggerBar())
   {
      g_state = STATE_WAIT_NEW_BAR;
      return;
   }

   g_state = STATE_EVALUATING;

   MarketSnapshot snapshot;
   if(!g_market_data.BuildSnapshot(g_indicators, EMA_Slope_Lookback, Breakout_Lookback, snapshot))
   {
      g_logger.Event("WARN", "DATA_INVALID", snapshot.invalid_reason);
      g_state = STATE_READY;
      return;
   }

   g_logger.Snapshot(snapshot);

   g_position_manager.ReevaluateThesis(snapshot);
   g_paper_execution.ReevaluateThesis(snapshot, g_logger);

   RegimeState regime_state = g_regime_engine.Analyze(snapshot);
   g_logger.Regime(snapshot, regime_state);
   TrackCompressionBreakoutShadow(snapshot);
   TrackCompressionRetestShadow(snapshot);
   TrackMeanReversionShadow(snapshot);
   TrackTrendPullbackExpansionShadow(snapshot);
   TrackLiquiditySweepReclaimShadow(snapshot);
   TrackSTMACDDelayedConfirmationShadow(snapshot);

   ENUM_CAVB_REGIME regime = g_regime_engine.Classify(snapshot);
   ENUM_BLOCK_REASON block_reason = BLOCK_NONE;

   if(!g_regime_engine.VolatilityPass(snapshot, block_reason))
   {
      LogBlockedSignal(snapshot, block_reason);
      g_state = STATE_READY;
      return;
   }

   SignalResult signal = g_signal_engine.Evaluate(snapshot, regime);
   if(signal.valid
      && Use_STMACD_Weak_Impulse_Shadow
      && signal.entry_model == "SUPERTREND_MACD")
   {
      int failed_checks = 0;
      if(signal.trade_directional_momentum_atr < STMACD_Weak_Impulse_Min_Momentum_ATR)
         failed_checks++;
      if(signal.directional_di_separation < STMACD_Weak_Impulse_Min_DI_Separation)
         failed_checks++;
      if(snapshot.tick_volume_ratio < STMACD_Weak_Impulse_Min_Volume_Ratio)
         failed_checks++;

      if(failed_checks >= MathMax(1, STMACD_Weak_Impulse_Min_Failed_Checks))
      {
         g_stmacd_confirmation_engine.Arm(snapshot, signal);
         SignalResult weak_impulse_shadow = signal;
         weak_impulse_shadow.context_profile = "STMACD_WEAK_IMPULSE_SHADOW";
         TrackShadowRejected(snapshot, weak_impulse_shadow, BLOCK_CANDLE_GEOMETRY);
         g_logger.Event("INFO", "STMACD_WEAK_IMPULSE_SHADOW",
            "signal_id=" + signal.signal_id
            + ";failed_checks=" + IntegerToString(failed_checks)
            + ";momentum_atr=" + DoubleToString(signal.trade_directional_momentum_atr, 3)
            + ";directional_di=" + DoubleToString(signal.directional_di_separation, 2)
            + ";volume_ratio=" + DoubleToString(snapshot.tick_volume_ratio, 3)
            + ";decision=" + (Enable_STMACD_Weak_Impulse_Block ? "BLOCK" : "OBSERVE"));

         if(Enable_STMACD_Weak_Impulse_Block)
         {
            signal.valid = false;
            signal.block_reason = BLOCK_CANDLE_GEOMETRY;
         }
         else if(STMACD_Weak_Impulse_Risk_Multiplier < 1.0)
         {
            signal.risk_multiplier *= MathMax(0.0, STMACD_Weak_Impulse_Risk_Multiplier);
            g_logger.Event("INFO", "STMACD_WEAK_IMPULSE_RISK_CALIBRATED",
               "signal_id=" + signal.signal_id
               + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3));
         }
      }
   }
   if(signal.valid
      && Use_STMACD_Countertrend_Chase_Guard
      && signal.entry_model == "SUPERTREND_MACD"
      && signal.direction == SIGNAL_LONG
      && (STMACD_Chase_Guard_Target_Hour < 0 || snapshot.trigger_hour == STMACD_Chase_Guard_Target_Hour)
      && snapshot.macro_ema_distance_atr < STMACD_Chase_Guard_Max_Macro_Distance_ATR
      && snapshot.trigger_ema_distance_atr > STMACD_Chase_Guard_Min_Trigger_Extension_ATR
      && signal.trade_directional_momentum_atr > STMACD_Chase_Guard_Min_Momentum_ATR
      && signal.setup_quality_score < STMACD_Chase_Guard_Max_Quality)
   {
      signal.valid = false;
      signal.block_reason = BLOCK_EXCESS_EXTENSION;
      TrackShadowRejected(snapshot, signal, signal.block_reason);
      g_logger.Event("INFO", "STMACD_COUNTERTREND_CHASE_BLOCK",
         "signal_id=" + signal.signal_id
         + ";macro_distance_atr=" + DoubleToString(snapshot.macro_ema_distance_atr, 3)
         + ";trigger_extension_atr=" + DoubleToString(snapshot.trigger_ema_distance_atr, 3)
         + ";momentum_atr=" + DoubleToString(signal.trade_directional_momentum_atr, 3)
         + ";quality=" + DoubleToString(signal.setup_quality_score, 3));
   }
   ApplySTMACDSegmentCalibration(snapshot, signal);
   if(!signal.valid && Enable_Trend_Pullback_Expansion_Entries)
      signal = g_trend_pullback_expansion_engine.EvaluateEntry(snapshot);
   if(!signal.valid && Enable_Compression_Breakout_Entries)
      signal = g_compression_breakout_engine.EvaluateEntry(snapshot);
   if(!signal.valid && Enable_Compression_Retest_Entries)
   {
      signal = g_compression_retest_candidate;
      if(signal.valid)
      {
         signal.trade_management_mode = "COMPRESSION_RETEST";
         signal.context_profile = "COMPRESSION_RETEST";
      }
   }
   if(!signal.valid && Enable_Liquidity_Sweep_Reclaim_Entries)
      signal = g_liquidity_sweep_reclaim_engine.EvaluateEntry(snapshot);
   if(!signal.valid)
   {
      TrackShadowRejected(snapshot, signal, signal.block_reason);
      g_logger.Signal(snapshot, signal);
      g_state = STATE_READY;
      return;
   }

   ApplyCompressionBreakoutCalibration(snapshot, signal);
   g_trade_horizon_engine.Apply(snapshot, signal, g_logger);

   if(!g_entry_validator.SessionPass(snapshot.time, block_reason) || !g_entry_validator.NewsPass(snapshot.time, block_reason) || !g_entry_validator.SpreadPass(snapshot, block_reason))
   {
      signal.valid = false;
      signal.block_reason = block_reason;
      TrackShadowRejected(snapshot, signal, block_reason);
      g_logger.Signal(snapshot, signal);
      g_state = STATE_READY;
      return;
   }

   if(!g_portfolio_risk.AllowsNewTrade(block_reason))
   {
      signal.valid = false;
      signal.block_reason = block_reason;
      TrackShadowRejected(snapshot, signal, block_reason);
      g_logger.Signal(snapshot, signal);
      g_state = STATE_READY;
      return;
   }

   if(!g_paper_execution.DailyTradeLimitPass(snapshot.time, block_reason))
   {
      signal.valid = false;
      signal.block_reason = block_reason;
      TrackShadowRejected(snapshot, signal, block_reason);
      g_logger.Signal(snapshot, signal);
      g_state = STATE_READY;
      return;
   }

   bool live_demo_candidate = EnableTrading && !Block_Live_When_Position_Open;
   if(!live_demo_candidate && g_paper_execution.HasOpenPosition())
   {
      TrackShadowRejected(snapshot, signal, BLOCK_MAX_POSITIONS);
      g_logger.Event("INFO", "PAPER_SKIP_OPEN_POSITION", "Signal ignored because one paper position is already active.");
      g_state = STATE_READY;
      return;
   }

   g_paper_execution.ApplyRepeatedThesisRisk(snapshot.time, signal, g_logger);
   if(Use_Midweek_Short_Risk_Dampening && signal.direction == SIGNAL_SHORT)
   {
      MqlDateTime decision_time;
      TimeToStruct(snapshot.time, decision_time);
      if(decision_time.day_of_week == 3)
      {
         signal.risk_multiplier *= MathMax(0.0, MathMin(1.0, Midweek_Short_Risk_Multiplier));
         g_logger.Event("INFO", "MIDWEEK_SHORT_RISK_DAMPENED",
            "signal_id=" + signal.signal_id
            + ";model=" + signal.entry_model
            + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3));
      }
   }
   g_risk_guardian.ApplyRiskThrottle(signal);
   g_paper_execution.ApplyAdaptiveModeRisk(snapshot, signal, g_logger);
   ApplyOperationalStateRisk(signal);
   ApplyExecutionCostRiskGuard(snapshot, signal);
   g_logger.Signal(snapshot, signal);

   RiskResult risk = g_risk_engine.CalculatePreview(snapshot, signal);
   if(risk.valid)
   {
      double current_portfolio_risk = 0.0;
      double projected_portfolio_risk_percent = 0.0;
      if(!g_portfolio_risk.AllowsRisk(risk, block_reason, current_portfolio_risk, projected_portfolio_risk_percent))
      {
         signal.valid = false;
         signal.block_reason = block_reason;
         TrackShadowRejected(snapshot, signal, block_reason);
         g_logger.Event("WARN", "PORTFOLIO_RISK_REJECTED",
            "current_risk_money=" + DoubleToString(current_portfolio_risk, 2)
            + ";candidate_risk_money=" + DoubleToString(risk.risk_money, 2)
            + ";projected_risk_percent=" + DoubleToString(projected_portfolio_risk_percent, 3));
         g_state = STATE_READY;
         return;
      }

      g_logger.Event("INFO", "RISK_PREVIEW",
         "signal_id=" + signal.signal_id
         + ";direction=" + CAVB_DirectionToString(signal.direction)
         + ";entry=" + DoubleToString(risk.entry_price, g_specs.digits)
         + ";sl=" + DoubleToString(risk.stop_price, g_specs.digits)
         + ";tp=" + DoubleToString(risk.take_profit_price, g_specs.digits)
         + ";rr=" + DoubleToString(risk.effective_rr, 2)
         + ";sl_buffer_atr=" + DoubleToString(risk.effective_sl_buffer_atr, 2)
         + ";management_mode=" + signal.trade_management_mode
         + ";volume=" + DoubleToString(risk.volume, 2)
         + ";risk_money=" + DoubleToString(risk.risk_money, 2));
      double decision_equity = AccountInfoDouble(ACCOUNT_EQUITY);
      double decision_risk_percent = decision_equity > 0.0
         ? risk.risk_money / decision_equity * 100.0
         : 0.0;
      g_logger.Event("INFO", "ENTRY_DECISION",
         "signal_id=" + signal.signal_id
         + ";model=" + signal.entry_model
         + ";direction=" + CAVB_DirectionToString(signal.direction)
         + ";regime=" + regime_state.label
         + ";context_profile=" + signal.context_profile
         + ";management_mode=" + signal.trade_management_mode
         + ";quality_grade=" + signal.learned_quality_grade
         + ";strength_tier=" + signal.learned_strength_tier
         + ";strength_score=" + DoubleToString(signal.learned_strength_score, 2)
         + ";context_tier=" + signal.learned_context_tier
         + ";context_score=" + DoubleToString(signal.learned_context_score, 2)
         + ";hostility_tier=" + signal.learned_hostility_tier
         + ";hostility_score=" + DoubleToString(signal.learned_hostility_score, 2)
         + ";conviction_tier=" + signal.learned_conviction_tier
         + ";conviction_score=" + DoubleToString(signal.learned_conviction_score, 2)
         + ";setup_quality=" + DoubleToString(signal.setup_quality_score, 3)
         + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3)
         + ";equity=" + DoubleToString(decision_equity, 2)
         + ";risk_percent=" + DoubleToString(decision_risk_percent, 3)
         + ";risk_money=" + DoubleToString(risk.risk_money, 2)
         + ";volume=" + DoubleToString(risk.volume, 2)
         + ";rr=" + DoubleToString(risk.effective_rr, 3)
         + ";sl_buffer_atr=" + DoubleToString(risk.effective_sl_buffer_atr, 3)
         + ";max_bars=" + IntegerToString(signal.max_bars_in_trade)
         + ";adx=" + DoubleToString(snapshot.adx_trigger, 2)
         + ";directional_di=" + DoubleToString(signal.directional_di_separation, 2)
         + ";momentum_atr=" + DoubleToString(signal.trade_directional_momentum_atr, 3)
         + ";volume_ratio=" + DoubleToString(snapshot.tick_volume_ratio, 3)
         + ";compression_ratio=" + DoubleToString(snapshot.range_compression_ratio, 3)
         + ";bollinger_width_atr=" + DoubleToString(snapshot.bollinger_width_atr, 3)
         + ";market_structure=" + DoubleToString(snapshot.market_structure_score, 3)
         + ";macro_distance_atr=" + DoubleToString(snapshot.macro_ema_distance_atr, 3)
         + ";daily_return_atr=" + DoubleToString(snapshot.daily_return_atr, 3)
         + ";weekly_return_atr=" + DoubleToString(snapshot.weekly_return_atr, 3));
      bool live_demo_enabled = g_execution_engine.TradingEnabledForThisBuild(g_logger);
      if(live_demo_enabled)
      {
         if(g_execution_engine.Open(signal, risk, g_logger))
         {
            g_risk_guardian.RegisterTradingDay(TimeCurrent());
            if(Mirror_Live_Trades_To_Paper_Log)
               g_paper_execution.Open(signal, risk, snapshot, g_logger);
         }
      }
      else
      {
         if(g_paper_execution.Open(signal, risk, snapshot, g_logger))
            g_risk_guardian.RegisterTradingDay(TimeCurrent());
      }
   }
   else
   {
      g_shadow_opportunity.TrackRejected(snapshot, signal, risk, BLOCK_SL_TOO_SMALL);
      g_logger.Event("WARN", "RISK_PREVIEW_REJECTED", risk.rejection_reason);
   }

   g_state = STATE_READY;
}

void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
{
   g_execution_engine.OnTradeTransaction(trans, g_logger);
   g_logger.Event("INFO", "TRADE_TRANSACTION", "Observed transaction type=" + IntegerToString((int)trans.type));
}

void WriteMT5TesterStats()
{
   if(!MQLInfoInteger(MQL_TESTER))
      return;

   FolderCreate("Logs");

   string stamp = TimeToString(TimeCurrent(), TIME_DATE | TIME_MINUTES);
   StringReplace(stamp, ".", "-");
   StringReplace(stamp, ":", "-");
   StringReplace(stamp, " ", "_");

   string file_name = "Logs\\" + TradeComment + "_mt5_tester_stats_" + stamp + "_" + IntegerToString((int)GetTickCount()) + ".csv";
   int handle = FileOpen(file_name, FILE_WRITE | FILE_CSV | FILE_ANSI, '\t');
   if(handle == INVALID_HANDLE)
   {
      Print("CAVB: could not create MT5 tester stats file. Error=", GetLastError());
      return;
   }

   double trades = TesterStatistics(STAT_TRADES);
   double wins = TesterStatistics(STAT_PROFIT_TRADES);
   double losses = TesterStatistics(STAT_LOSS_TRADES);
   double winrate = trades > 0.0 ? wins / trades * 100.0 : 0.0;
   double net_profit = TesterStatistics(STAT_PROFIT);
   double initial_deposit = TesterStatistics(STAT_INITIAL_DEPOSIT);
   double return_percent = initial_deposit > 0.0 ? net_profit / initial_deposit * 100.0 : 0.0;

   FileWrite(handle,
      "time", "trade_comment", "symbol", "period",
      "initial_deposit", "net_profit", "return_percent",
      "gross_profit", "gross_loss", "profit_factor", "expected_payoff", "recovery_factor", "sharpe_ratio",
      "deals", "trades", "profit_trades", "loss_trades", "winrate_percent",
      "short_trades", "long_trades", "profit_short_trades", "profit_long_trades",
      "balance_min", "balance_dd_money", "balance_dd_percent", "balance_ddrel_percent", "balance_dd_relative_money",
      "equity_min", "equity_dd_money", "equity_dd_percent", "equity_ddrel_percent", "equity_dd_relative_money",
      "max_profit_trade", "max_loss_trade", "max_consecutive_profit_money", "max_consecutive_profit_trades",
      "max_consecutive_loss_money", "max_consecutive_loss_trades",
      "funded_trading_days", "funded_daily_safety_stops", "funded_total_safety_stops", "guardian_lock_reason");

   FileWrite(handle,
      TimeToString(TimeCurrent(), TIME_DATE | TIME_SECONDS), TradeComment, _Symbol, EnumToString((ENUM_TIMEFRAMES)_Period),
      initial_deposit, net_profit, return_percent,
      TesterStatistics(STAT_GROSS_PROFIT), TesterStatistics(STAT_GROSS_LOSS), TesterStatistics(STAT_PROFIT_FACTOR), TesterStatistics(STAT_EXPECTED_PAYOFF), TesterStatistics(STAT_RECOVERY_FACTOR), TesterStatistics(STAT_SHARPE_RATIO),
      TesterStatistics(STAT_DEALS), trades, wins, losses, winrate,
      TesterStatistics(STAT_SHORT_TRADES), TesterStatistics(STAT_LONG_TRADES), TesterStatistics(STAT_PROFIT_SHORTTRADES), TesterStatistics(STAT_PROFIT_LONGTRADES),
      TesterStatistics(STAT_BALANCEMIN), TesterStatistics(STAT_BALANCE_DD), TesterStatistics(STAT_BALANCEDD_PERCENT), TesterStatistics(STAT_BALANCE_DDREL_PERCENT), TesterStatistics(STAT_BALANCE_DD_RELATIVE),
      TesterStatistics(STAT_EQUITYMIN), TesterStatistics(STAT_EQUITY_DD), TesterStatistics(STAT_EQUITYDD_PERCENT), TesterStatistics(STAT_EQUITY_DDREL_PERCENT), TesterStatistics(STAT_EQUITY_DD_RELATIVE),
      TesterStatistics(STAT_MAX_PROFITTRADE), TesterStatistics(STAT_MAX_LOSSTRADE), TesterStatistics(STAT_CONPROFITMAX), TesterStatistics(STAT_CONPROFITMAX_TRADES),
      TesterStatistics(STAT_CONLOSSMAX), TesterStatistics(STAT_CONLOSSMAX_TRADES),
      g_risk_guardian.FundedTradingDays(), g_risk_guardian.FundedDailySafetyStops(), g_risk_guardian.FundedTotalSafetyStops(), g_risk_guardian.LockReason());

   FileClose(handle);
}

double OnTester()
{
   WriteMT5TesterStats();
   CAVB_WriteMT5MonthlyStats(TradeComment, MagicNumber);
   return TesterStatistics(STAT_PROFIT_FACTOR);
}






















