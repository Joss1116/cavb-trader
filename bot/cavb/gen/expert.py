"""Traducido automaticamente desde ea.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBExpert:
    def __init__(self):
        self.g_logger = CAVBLogger()
        self.g_indicators = CAVBIndicators()
        self.g_market_data = CAVBMarketData()
        self.g_regime_engine = CAVBRegimeEngine()
        self.g_signal_engine = CAVBSignalEngine()
        self.g_trade_horizon_engine = CAVBTradeHorizonEngine()
        self.g_entry_validator = CAVBEntryValidator()
        self.g_risk_engine = CAVBRiskEngine()
        self.g_portfolio_risk = CAVBPortfolioRisk()
        self.g_execution_engine = CAVBExecutionEngine()
        self.g_paper_execution = CAVBPaperExecution()
        self.g_shadow_opportunity = CAVBShadowOpportunity()
        self.g_compression_breakout_engine = CAVBCompressionBreakoutEngine()
        self.g_compression_retest_engine = CAVBCompressionRetestEngine()
        self.g_mean_reversion_engine = CAVBMeanReversionEngine()
        self.g_trend_pullback_expansion_engine = CAVBTrendPullbackExpansionEngine()
        self.g_liquidity_sweep_reclaim_engine = CAVBLiquiditySweepReclaimEngine()
        self.g_stmacd_confirmation_engine = CAVBSTMACDConfirmationEngine()
        self.g_position_manager = CAVBPositionManager()
        self.g_risk_guardian = CAVBRiskGuardian()
        self.g_specs = SymbolSpecs()
        self.g_compression_retest_candidate = SignalResult()
        self.g_state = 0
        self.g_tick_debug_count = 0

    def ValidateInputs(self):
        if C.EMA_Period <= 0 or C.Trigger_EMA_Period <= 0 or C.ATR_Period <= 0 or C.ADX_Period <= 0 or C.RSI_Period <= 0 or C.Trigger_EMA200_Period <= 0:
            return False
        if C.EMA_Slope_Lookback <= 0 or C.Breakout_Lookback <= 0:
            return False
        if C.Risk_Percent <= 0.0 or C.Max_Risk_Percent <= 0.0 or C.Risk_Percent > C.Max_Risk_Percent:
            return False
        if C.Min_Body_Ratio < 0.0 or C.Min_Body_Ratio > 1.0:
            return False
        if C.Min_Long_Close_Location < 0.0 or C.Min_Long_Close_Location > 1.0:
            return False
        if C.Max_Short_Close_Location < 0.0 or C.Max_Short_Close_Location > 1.0:
            return False
        if C.Risk_Reward_Ratio <= 0.0:
            return False
        if C.Ichimoku_Tenkan_Period <= 0 or C.Ichimoku_Kijun_Period <= 0 or C.Ichimoku_Senkou_Period <= 0:
            return False
        if C.MACD_Fast_EMA <= 0 or C.MACD_Slow_EMA <= C.MACD_Fast_EMA or C.MACD_Signal_SMA <= 0:
            return False
        return True

    def LogBlockedSignal(self, snapshot, reason):
        blocked = SignalResult()
        blocked.reset()
        blocked.valid = False
        blocked.direction = SIGNAL_NONE
        blocked.block_reason = reason
        blocked.signal_id = ""
        self.g_logger.Signal(snapshot, blocked)

    def TrackShadowRejected(self, snapshot, signal, reason):
        shadow_signal = copy.copy(signal)
        shadow_signal.valid = True
        shadow_risk = self.g_risk_engine.CalculatePreview(snapshot, shadow_signal)
        self.g_shadow_opportunity.TrackRejected(snapshot, signal, shadow_risk, reason)

    def TrackCompressionBreakoutShadow(self, snapshot):
        candidate = self.g_compression_breakout_engine.EvaluateShadow(snapshot)
        if not candidate.valid:
            return
        risk = self.g_risk_engine.CalculatePreview(snapshot, candidate)
        self.g_shadow_opportunity.TrackRejected(snapshot, candidate, risk, BLOCK_NONE)

    def TrackCompressionRetestShadow(self, snapshot):
        self.g_compression_retest_candidate = self.g_compression_retest_engine.EvaluateShadow(snapshot)
        if not self.g_compression_retest_candidate.valid:
            return
        risk = self.g_risk_engine.CalculatePreview(snapshot, self.g_compression_retest_candidate)
        self.g_shadow_opportunity.TrackRejected(snapshot, self.g_compression_retest_candidate, risk, BLOCK_NONE)

    def TrackMeanReversionShadow(self, snapshot):
        candidate = self.g_mean_reversion_engine.EvaluateShadow(snapshot)
        if not candidate.valid:
            return
        risk = self.g_risk_engine.CalculatePreview(snapshot, candidate)
        self.g_shadow_opportunity.TrackRejected(snapshot, candidate, risk, BLOCK_NONE)

    def TrackTrendPullbackExpansionShadow(self, snapshot):
        candidate = self.g_trend_pullback_expansion_engine.EvaluateShadow(snapshot)
        if not candidate.valid:
            return
        risk = self.g_risk_engine.CalculatePreview(snapshot, candidate)
        self.g_shadow_opportunity.TrackRejected(snapshot, candidate, risk, BLOCK_NONE)

    def TrackLiquiditySweepReclaimShadow(self, snapshot):
        candidate = self.g_liquidity_sweep_reclaim_engine.EvaluateShadow(snapshot)
        if not candidate.valid:
            return
        risk = self.g_risk_engine.CalculatePreview(snapshot, candidate)
        self.g_shadow_opportunity.TrackRejected(snapshot, candidate, risk, BLOCK_NONE)

    def TrackSTMACDDelayedConfirmationShadow(self, snapshot):
        candidate = self.g_stmacd_confirmation_engine.EvaluateShadow(snapshot)
        decision = self.g_stmacd_confirmation_engine.LastDecision()
        if decision == "REJECTED":
            self.g_logger.Event("INFO", "STMACD_DELAYED_CONFIRMATION_REJECTED", "The armed weak impulse did not persist through the next closed bar.")
        if not candidate.valid:
            return
        risk = self.g_risk_engine.CalculatePreview(snapshot, candidate)
        self.g_shadow_opportunity.TrackRejected(snapshot, candidate, risk, BLOCK_NONE)
        self.g_logger.Event("INFO", "STMACD_DELAYED_CONFIRMATION_ACCEPTED", "signal_id=" + candidate.signal_id + ";direction=" + CAVB_DirectionToString(candidate.direction) + ";momentum_atr=" + DoubleToString(candidate.trade_directional_momentum_atr, 3) + ";directional_di=" + DoubleToString(candidate.directional_di_separation, 2))

    def ApplySTMACDSegmentCalibration(self, snapshot, signal):
        if not C.Use_STMACD_Segment_Calibration or not signal.valid or signal.entry_model != "SUPERTREND_MACD":
            return
        negative_segment = signal.direction == SIGNAL_SHORT and ((snapshot.trigger_hour == 9 and signal.learned_quality_grade == "B") or signal.learned_quality_grade == "A+" or signal.learned_strength_tier == "BASE" or (snapshot.trigger_hour == 15 and signal.learned_strength_tier == "QUALITY"))
        positive_segment = signal.direction == SIGNAL_LONG and (snapshot.trigger_hour == 15 or (snapshot.trigger_hour == 9 and signal.learned_strength_tier == "QUALITY"))
        calibration = 1.0
        segment = "BASELINE"
        if negative_segment:
            calibration = MathMax(0.0, MathMin(1.0, C.STMACD_Segment_Negative_Risk_Multiplier))
            segment = "ROBUST_NEGATIVE"
        elif positive_segment:
            calibration = MathMax(1.0, C.STMACD_Segment_Positive_Risk_Multiplier)
            segment = "ROBUST_POSITIVE"
        if calibration == 1.0:
            return
        signal.risk_multiplier *= calibration
        self.g_logger.Event("INFO", "STMACD_SEGMENT_CALIBRATION", "signal_id=" + signal.signal_id + ";segment=" + segment + ";direction=" + CAVB_DirectionToString(signal.direction) + ";hour=" + IntegerToString(snapshot.trigger_hour) + ";quality=" + signal.learned_quality_grade + ";strength=" + signal.learned_strength_tier + ";calibration=" + DoubleToString(calibration, 3) + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3))

    def ApplyCompressionBreakoutCalibration(self, snapshot, signal):
        if not C.Use_Compression_Breakout_H14_Calibration or not signal.valid or signal.entry_model != "COMPRESSION_BREAKOUT" or snapshot.trigger_hour != 14:
            return
        calibration = MathMax(1.0, C.Compression_Breakout_H14_Risk_Multiplier)
        if calibration == 1.0:
            return
        signal.risk_multiplier *= calibration
        self.g_logger.Event("INFO", "COMPRESSION_BREAKOUT_H14_CALIBRATION", "signal_id=" + signal.signal_id + ";direction=" + CAVB_DirectionToString(signal.direction) + ";hour=" + IntegerToString(snapshot.trigger_hour) + ";calibration=" + DoubleToString(calibration, 3) + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3))

    def ApplyExecutionCostRiskGuard(self, snapshot, signal):
        if not C.Use_Execution_Cost_Risk_Guard or not signal.valid:
            return
        preview = self.g_risk_engine.CalculatePreview(snapshot, signal)
        if not preview.valid or preview.stop_distance_price <= 0.0:
            return
        spread_cost_r = snapshot.spread / preview.stop_distance_price
        rolling_slippage_r = self.g_execution_engine.RollingSlippageR()
        expected_cost_r = rolling_slippage_r + MathMax(0.0, C.Execution_Cost_Estimated_Slippage_R) + MathMax(0.0, C.Execution_Cost_Estimated_Commission_R)
        soft_limit = MathMax(0.0, C.Execution_Cost_Soft_Limit_R)
        hard_limit = MathMax(soft_limit + 0.0001, C.Execution_Cost_Hard_Limit_R)
        floor_multiplier = MathMax(0.0, MathMin(1.0, C.Execution_Cost_Min_Risk_Multiplier))
        cost_multiplier = 1.0
        if expected_cost_r >= hard_limit:
            cost_multiplier = floor_multiplier
        elif expected_cost_r > soft_limit:
            pressure = (expected_cost_r - soft_limit) / (hard_limit - soft_limit)
            cost_multiplier = 1.0 - pressure * (1.0 - floor_multiplier)
        if cost_multiplier < 1.0:
            signal.risk_multiplier *= cost_multiplier
        self.g_logger.Event("INFO", "EXECUTION_COST_RISK_GUARD", "signal_id=" + signal.signal_id + ";spread_cost_r=" + DoubleToString(spread_cost_r, 4) + ";rolling_slippage_r=" + DoubleToString(rolling_slippage_r, 4) + ";slippage_samples=" + IntegerToString(self.g_execution_engine.SlippageSamples()) + ";estimated_slippage_r=" + DoubleToString(C.Execution_Cost_Estimated_Slippage_R, 4) + ";estimated_commission_r=" + DoubleToString(C.Execution_Cost_Estimated_Commission_R, 4) + ";expected_cost_r=" + DoubleToString(expected_cost_r, 4) + ";cost_multiplier=" + DoubleToString(cost_multiplier, 3) + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3))

    def ApplyOperationalStateRisk(self, signal):
        if not C.Use_Operational_State_Engine or not signal.valid:
            return
        execution_cost_r = self.g_execution_engine.RollingSlippageR() + self.g_execution_engine.RollingCommissionR() + MathMax(0.0, C.Execution_Cost_Estimated_Slippage_R) + MathMax(0.0, C.Execution_Cost_Estimated_Commission_R)
        daily_dd = self.g_risk_guardian.DailyDrawdownPercent()
        equity_dd = self.g_risk_guardian.EquityDrawdownPercent()
        state = "NORMAL"
        multiplier = 1.0
        if execution_cost_r >= C.Operational_Defensive_Cost_R or daily_dd >= C.Operational_Defensive_Daily_DD_Percent or equity_dd >= C.Operational_Defensive_Equity_DD_Percent:
            state = "DEFENSIVE"
            multiplier = MathMax(0.0, MathMin(1.0, C.Operational_Defensive_Risk_Multiplier))
        elif execution_cost_r >= C.Operational_Caution_Cost_R or daily_dd >= C.Operational_Caution_Daily_DD_Percent or equity_dd >= C.Operational_Caution_Equity_DD_Percent:
            state = "CAUTION"
            multiplier = MathMax(0.0, MathMin(1.0, C.Operational_Caution_Risk_Multiplier))
        signal.risk_multiplier *= multiplier
        self.g_logger.Event("INFO", "OPERATIONAL_STATE", "signal_id=" + signal.signal_id + ";state=" + state + ";execution_cost_r=" + DoubleToString(execution_cost_r, 4) + ";daily_dd_percent=" + DoubleToString(daily_dd, 3) + ";equity_dd_percent=" + DoubleToString(equity_dd, 3) + ";state_multiplier=" + DoubleToString(multiplier, 3) + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3))

    def OnInit(self):
        self.g_state = STATE_INITIALIZING
        if not self.ValidateInputs():
            Print("CAVB: invalid input parameters.")
            self.g_state = STATE_ERROR
            return INIT_PARAMETERS_INCORRECT
        if not self.g_logger.Init(C.TradeComment, C.Log_Events, C.Log_Snapshots, C.Log_Signals, C.Log_Paper_Trades, C.Log_Regimes, C.Log_Shadow_Opportunities, C.Log_Thesis_Decisions, C.Log_Target_Continuation, C.Log_Trade_Lifecycle):
            Print("CAVB: logger initialization failed.")
            self.g_state = STATE_ERROR
            return INIT_FAILED
        if not self.g_market_data.Init(_Symbol, C.Trigger_Timeframe, C.Trend_Timeframe, self.g_specs):
            Print("CAVB: could not load symbol specifications.")
            self.g_logger.Event("ERROR", "SYMBOL_SPECS", "Could not load symbol specifications.")
            self.g_state = STATE_ERROR
            return INIT_FAILED
        if not self.g_indicators.Init(_Symbol, C.Trend_Timeframe, C.Trigger_Timeframe, C.EMA_Period, C.Trigger_EMA_Period, C.Trigger_EMA50_Period, C.Bollinger_Period, C.Bollinger_Deviation, C.ATR_Period, C.ADX_Period, C.RSI_Period, C.Ichimoku_Tenkan_Period, C.Ichimoku_Kijun_Period, C.Ichimoku_Senkou_Period, C.MACD_Fast_EMA, C.MACD_Slow_EMA, C.MACD_Signal_SMA, C.Trigger_EMA200_Period):
            Print("CAVB: could not create indicator handles.")
            self.g_logger.Event("ERROR", "INDICATORS", "Could not create indicator handles.")
            self.g_state = STATE_ERROR
            return INIT_FAILED
        self.g_risk_guardian.Init()
        self.g_shadow_opportunity.Init()
        self.g_execution_engine.Init()
        if not MQLInfoInteger(MQL_TESTER):
            EventSetTimer(30)
        Print(("CAVB v3.0 initialized. Demo forward test mode armed." if C.EnableTrading else "CAVB v3.0 initialized. Paper/research mode."))
        self.g_logger.Event("INFO", "INIT", ("CAVB v3.0 initialized with protected demo execution enabled." if C.EnableTrading else "CAVB v3.0 initialized in paper/research mode."))
        self.g_logger.Event("INFO", "CONFIG_DAILY_MODE", "Use_Daily_Opportunity_Mode=" + (("true" if C.Use_Daily_Opportunity_Mode else "false")) + ";Daily_Min_Body_Ratio=" + DoubleToString(C.Daily_Min_Body_Ratio, 2) + ";Daily_Min_Expansion_ATR=" + DoubleToString(C.Daily_Min_Expansion_ATR, 2) + ";Daily_Min_Impulse_Score=" + DoubleToString(C.Daily_Min_Impulse_Score, 2) + ";Daily_Min_TickVolume_Ratio=" + DoubleToString(C.Daily_Min_TickVolume_Ratio, 2) + ";Daily_Min_Breakout_Distance_ATR=" + DoubleToString(C.Daily_Min_Breakout_Distance_ATR, 2) + ";Daily_Max_Breakout_Distance_ATR=" + DoubleToString(C.Daily_Max_Breakout_Distance_ATR, 2) + ";Daily_Allowed_Hours=" + C.Daily_Allowed_Hours + ";Daily_Blocked_Hours=" + C.Daily_Blocked_Hours + ";Daily_Require_Macro_Direction=" + (("true" if C.Daily_Require_Macro_Direction else "false")) + ";Daily_Require_Trigger_EMA_Side=" + (("true" if C.Daily_Require_Trigger_EMA_Side else "false")))
        self.g_logger.Event("INFO", "CONFIG_ADAPTIVE_PROFILES", "Use_Adaptive_Daily_Profiles=" + (("true" if C.Use_Adaptive_Daily_Profiles else "false")) + ";P1=" + C.Adaptive_Profile1_Name + ":" + C.Adaptive_Profile1_Hours + ";P2=" + C.Adaptive_Profile2_Name + ":" + C.Adaptive_Profile2_Hours + ";P3=" + C.Adaptive_Profile3_Name + ":" + C.Adaptive_Profile3_Hours)
        self.g_logger.Event("INFO", "CONFIG_PREDICTIVE_CONTEXT", "Daily_Min_Trade_Directional_Momentum_ATR=" + DoubleToString(C.Daily_Min_Trade_Directional_Momentum_ATR, 2) + ";Daily_Min_Breakout_Efficiency=" + DoubleToString(C.Daily_Min_Breakout_Efficiency, 2) + ";Daily_Min_Setup_Quality_Score=" + DoubleToString(C.Daily_Min_Setup_Quality_Score, 2) + ";Daily_Max_Range_Compression_Ratio=" + DoubleToString(C.Daily_Max_Range_Compression_Ratio, 2) + ";Trigger_Timeframe=" + IntegerToString(int(C.Trigger_Timeframe)) + ";EnableTrading=" + (("true" if C.EnableTrading else "false")) + ";Demo_Only_Execution=" + (("true" if C.Demo_Only_Execution else "false")) + ";Use_Adaptive_Trade_Management=" + (("true" if C.Use_Adaptive_Trade_Management else "false")) + ";Use_Flow_Context_Filter=" + (("true" if C.Use_Flow_Context_Filter else "false")) + ";Flow_Min_ADX=" + DoubleToString(C.Flow_Min_ADX, 2) + ";Flow_Min_DI_Separation=" + DoubleToString(C.Flow_Min_DI_Separation, 2) + ";Flow_Min_Context_Score=" + DoubleToString(C.Flow_Min_Context_Score, 2))
        self.g_logger.Event("INFO", "CONFIG_SCALPING_MODELS", "Use_Scalping_Opportunity_Models=" + (("true" if C.Use_Scalping_Opportunity_Models else "false")) + ";Ichimoku=" + (("true" if C.Enable_Ichimoku_Trend_Entries else "false")) + ";SuperTrend_MACD=" + (("true" if C.Enable_SuperTrend_MACD_Entries else "false")) + ";RSI_EMA200_Pullback=" + (("true" if C.Enable_RSI_EMA200_Pullback_Entries else "false")) + ";Scalping_Min_Opportunity_Score=" + DoubleToString(C.Scalping_Min_Opportunity_Score, 2) + ";Scalping_Min_ADX=" + DoubleToString(C.Scalping_Min_ADX, 2))
        self.g_logger.Event("INFO", "CONFIG_ENTRY_EXIT_TUNING", "Use_Entry_Model_Exit_Tuning=" + (("true" if C.Use_Entry_Model_Exit_Tuning else "false")) + ";STMACD_RR=" + DoubleToString(C.STMACD_Risk_Reward_Ratio, 2) + ";RSI_EMA200_RR=" + DoubleToString(C.RSI_EMA200_Risk_Reward_Ratio, 2) + ";Ichimoku_RR=" + DoubleToString(C.Ichimoku_Risk_Reward_Ratio, 2))
        self.g_logger.Event("INFO", "CONFIG_LEARNED_PRODUCTION_ROUTING", "Use_Learned_Production_Routing=" + (("true" if C.Use_Learned_Production_Routing else "false")) + ";RSI_Priority_Bonus=" + DoubleToString(C.Learned_RSI_Priority_Bonus, 2) + ";STMACD_Hour10_Penalty=" + DoubleToString(C.Learned_STMACD_Hour10_Penalty, 2) + ";STMACD_H9_RR=" + DoubleToString(C.Learned_STMACD_Hour9_RR, 2) + ";STMACD_H15_Strong_RR=" + DoubleToString(C.Learned_STMACD_Hour15_Strong_RR, 2) + ";RSI_Base_RR=" + DoubleToString(C.Learned_RSI_Base_RR, 2) + ";RSI_Strong_RR=" + DoubleToString(C.Learned_RSI_Strong_RR, 2))
        if C.EnableTrading:
            self.g_logger.Event("WARN", "DEMO_EXECUTION_ARMED", "Order sending is enabled only when broker account is demo and algo trading is allowed.")
        self.g_state = STATE_READY
        return INIT_SUCCEEDED

    def OnDeinit(self, reason):
        if not MQLInfoInteger(MQL_TESTER):
            EventKillTimer()
        self.g_logger.Event("INFO", "PAPER_SUMMARY", "opens=" + IntegerToString(self.g_paper_execution.OpenCount()) + ";closes=" + IntegerToString(self.g_paper_execution.CloseCount()))
        self.g_logger.Event("INFO", "DEINIT", "Reason=" + IntegerToString(reason))
        self.g_indicators.Release()
        self.g_logger.Close()

    def OnTimer(self):
        self.g_logger.Event("INFO", "HEARTBEAT", "EA timer active; waiting for market ticks/new trigger bars.")

    def OnTick(self):
        self.g_tick_debug_count += 1
        if self.g_tick_debug_count <= 5:
            self.g_logger.Event("INFO", "TICK_SEEN", "First tester/live ticks are reaching OnTick. Count=" + IntegerToString(self.g_tick_debug_count))
        self.g_risk_guardian.Update()
        self.g_shadow_opportunity.Manage(self.g_logger)
        self.g_position_manager.Manage()
        self.g_paper_execution.Manage(self.g_logger)
        if self.g_risk_guardian.Locked():
            self.g_state = STATE_LOCKED
            self.g_logger.Event("WARN", "RISK_GUARDIAN_LOCKED", self.g_risk_guardian.LockReason())
            return
        if not self.g_market_data.IsNewTriggerBar():
            self.g_state = STATE_WAIT_NEW_BAR
            return
        self.g_state = STATE_EVALUATING
        snapshot = MarketSnapshot()
        if not self.g_market_data.BuildSnapshot(self.g_indicators, C.EMA_Slope_Lookback, C.Breakout_Lookback, snapshot):
            self.g_logger.Event("WARN", "DATA_INVALID", snapshot.invalid_reason)
            self.g_state = STATE_READY
            return
        self.g_logger.Snapshot(snapshot)
        self.g_position_manager.ReevaluateThesis(snapshot)
        self.g_paper_execution.ReevaluateThesis(snapshot, self.g_logger)
        regime_state = self.g_regime_engine.Analyze(snapshot)
        self.g_logger.Regime(snapshot, regime_state)
        self.TrackCompressionBreakoutShadow(snapshot)
        self.TrackCompressionRetestShadow(snapshot)
        self.TrackMeanReversionShadow(snapshot)
        self.TrackTrendPullbackExpansionShadow(snapshot)
        self.TrackLiquiditySweepReclaimShadow(snapshot)
        self.TrackSTMACDDelayedConfirmationShadow(snapshot)
        regime = self.g_regime_engine.Classify(snapshot)
        block_reason = BLOCK_NONE
        _t1 = Ref(block_reason)
        _t2 = not self.g_regime_engine.VolatilityPass(snapshot, _t1)
        block_reason = _t1.v
        if _t2:
            self.LogBlockedSignal(snapshot, block_reason)
            self.g_state = STATE_READY
            return
        signal = self.g_signal_engine.Evaluate(snapshot, regime)
        if signal.valid and C.Use_STMACD_Weak_Impulse_Shadow and signal.entry_model == "SUPERTREND_MACD":
            failed_checks = 0
            if signal.trade_directional_momentum_atr < C.STMACD_Weak_Impulse_Min_Momentum_ATR:
                failed_checks += 1
            if signal.directional_di_separation < C.STMACD_Weak_Impulse_Min_DI_Separation:
                failed_checks += 1
            if snapshot.tick_volume_ratio < C.STMACD_Weak_Impulse_Min_Volume_Ratio:
                failed_checks += 1
            if failed_checks >= MathMax(1, C.STMACD_Weak_Impulse_Min_Failed_Checks):
                self.g_stmacd_confirmation_engine.Arm(snapshot, signal)
                weak_impulse_shadow = copy.copy(signal)
                weak_impulse_shadow.context_profile = "STMACD_WEAK_IMPULSE_SHADOW"
                self.TrackShadowRejected(snapshot, weak_impulse_shadow, BLOCK_CANDLE_GEOMETRY)
                self.g_logger.Event("INFO", "STMACD_WEAK_IMPULSE_SHADOW", "signal_id=" + signal.signal_id + ";failed_checks=" + IntegerToString(failed_checks) + ";momentum_atr=" + DoubleToString(signal.trade_directional_momentum_atr, 3) + ";directional_di=" + DoubleToString(signal.directional_di_separation, 2) + ";volume_ratio=" + DoubleToString(snapshot.tick_volume_ratio, 3) + ";decision=" + (("BLOCK" if C.Enable_STMACD_Weak_Impulse_Block else "OBSERVE")))
                if C.Enable_STMACD_Weak_Impulse_Block:
                    signal.valid = False
                    signal.block_reason = BLOCK_CANDLE_GEOMETRY
                elif C.STMACD_Weak_Impulse_Risk_Multiplier < 1.0:
                    signal.risk_multiplier *= MathMax(0.0, C.STMACD_Weak_Impulse_Risk_Multiplier)
                    self.g_logger.Event("INFO", "STMACD_WEAK_IMPULSE_RISK_CALIBRATED", "signal_id=" + signal.signal_id + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3))
        if signal.valid and C.Use_STMACD_Countertrend_Chase_Guard and signal.entry_model == "SUPERTREND_MACD" and signal.direction == SIGNAL_LONG and (C.STMACD_Chase_Guard_Target_Hour < 0 or snapshot.trigger_hour == C.STMACD_Chase_Guard_Target_Hour) and snapshot.macro_ema_distance_atr < C.STMACD_Chase_Guard_Max_Macro_Distance_ATR and snapshot.trigger_ema_distance_atr > C.STMACD_Chase_Guard_Min_Trigger_Extension_ATR and signal.trade_directional_momentum_atr > C.STMACD_Chase_Guard_Min_Momentum_ATR and signal.setup_quality_score < C.STMACD_Chase_Guard_Max_Quality:
            signal.valid = False
            signal.block_reason = BLOCK_EXCESS_EXTENSION
            self.TrackShadowRejected(snapshot, signal, signal.block_reason)
            self.g_logger.Event("INFO", "STMACD_COUNTERTREND_CHASE_BLOCK", "signal_id=" + signal.signal_id + ";macro_distance_atr=" + DoubleToString(snapshot.macro_ema_distance_atr, 3) + ";trigger_extension_atr=" + DoubleToString(snapshot.trigger_ema_distance_atr, 3) + ";momentum_atr=" + DoubleToString(signal.trade_directional_momentum_atr, 3) + ";quality=" + DoubleToString(signal.setup_quality_score, 3))
        self.ApplySTMACDSegmentCalibration(snapshot, signal)
        if not signal.valid and C.Enable_Trend_Pullback_Expansion_Entries:
            signal = self.g_trend_pullback_expansion_engine.EvaluateEntry(snapshot)
        if not signal.valid and C.Enable_Compression_Breakout_Entries:
            signal = self.g_compression_breakout_engine.EvaluateEntry(snapshot)
        if not signal.valid and C.Enable_Compression_Retest_Entries:
            signal = copy.copy(self.g_compression_retest_candidate)
            if signal.valid:
                signal.trade_management_mode = "COMPRESSION_RETEST"
                signal.context_profile = "COMPRESSION_RETEST"
        if not signal.valid and C.Enable_Liquidity_Sweep_Reclaim_Entries:
            signal = self.g_liquidity_sweep_reclaim_engine.EvaluateEntry(snapshot)
        if not signal.valid:
            self.TrackShadowRejected(snapshot, signal, signal.block_reason)
            self.g_logger.Signal(snapshot, signal)
            self.g_state = STATE_READY
            return
        self.ApplyCompressionBreakoutCalibration(snapshot, signal)
        self.g_trade_horizon_engine.Apply(snapshot, signal, self.g_logger)
        _t3 = Ref(block_reason)
        _t4 = Ref(block_reason)
        _t5 = Ref(block_reason)
        _t6 = not self.g_entry_validator.SessionPass(snapshot.time, _t3) or not self.g_entry_validator.NewsPass(snapshot.time, _t4) or not self.g_entry_validator.SpreadPass(snapshot, _t5)
        block_reason = _t3.v
        block_reason = _t4.v
        block_reason = _t5.v
        if _t6:
            signal.valid = False
            signal.block_reason = block_reason
            self.TrackShadowRejected(snapshot, signal, block_reason)
            self.g_logger.Signal(snapshot, signal)
            self.g_state = STATE_READY
            return
        _t7 = Ref(block_reason)
        _t8 = not self.g_portfolio_risk.AllowsNewTrade(_t7)
        block_reason = _t7.v
        if _t8:
            signal.valid = False
            signal.block_reason = block_reason
            self.TrackShadowRejected(snapshot, signal, block_reason)
            self.g_logger.Signal(snapshot, signal)
            self.g_state = STATE_READY
            return
        _t9 = Ref(block_reason)
        _t10 = not self.g_paper_execution.DailyTradeLimitPass(snapshot.time, _t9)
        block_reason = _t9.v
        if _t10:
            signal.valid = False
            signal.block_reason = block_reason
            self.TrackShadowRejected(snapshot, signal, block_reason)
            self.g_logger.Signal(snapshot, signal)
            self.g_state = STATE_READY
            return
        live_demo_candidate = C.EnableTrading and not C.Block_Live_When_Position_Open
        if not live_demo_candidate and self.g_paper_execution.HasOpenPosition():
            self.TrackShadowRejected(snapshot, signal, BLOCK_MAX_POSITIONS)
            self.g_logger.Event("INFO", "PAPER_SKIP_OPEN_POSITION", "Signal ignored because one paper position is already active.")
            self.g_state = STATE_READY
            return
        self.g_paper_execution.ApplyRepeatedThesisRisk(snapshot.time, signal, self.g_logger)
        if C.Use_Midweek_Short_Risk_Dampening and signal.direction == SIGNAL_SHORT:
            decision_time = MqlDateTime()
            decision_time = TimeToStruct(snapshot.time)
            if decision_time.day_of_week == 3:
                signal.risk_multiplier *= MathMax(0.0, MathMin(1.0, C.Midweek_Short_Risk_Multiplier))
                self.g_logger.Event("INFO", "MIDWEEK_SHORT_RISK_DAMPENED", "signal_id=" + signal.signal_id + ";model=" + signal.entry_model + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3))
        self.g_risk_guardian.ApplyRiskThrottle(signal)
        self.g_paper_execution.ApplyAdaptiveModeRisk(snapshot, signal, self.g_logger)
        self.ApplyOperationalStateRisk(signal)
        self.ApplyExecutionCostRiskGuard(snapshot, signal)
        self.g_logger.Signal(snapshot, signal)
        risk = self.g_risk_engine.CalculatePreview(snapshot, signal)
        if risk.valid:
            current_portfolio_risk = 0.0
            projected_portfolio_risk_percent = 0.0
            _t11 = Ref(block_reason)
            _t12 = Ref(current_portfolio_risk)
            _t13 = Ref(projected_portfolio_risk_percent)
            _t14 = not self.g_portfolio_risk.AllowsRisk(risk, _t11, _t12, _t13)
            block_reason = _t11.v
            current_portfolio_risk = _t12.v
            projected_portfolio_risk_percent = _t13.v
            if _t14:
                signal.valid = False
                signal.block_reason = block_reason
                self.TrackShadowRejected(snapshot, signal, block_reason)
                self.g_logger.Event("WARN", "PORTFOLIO_RISK_REJECTED", "current_risk_money=" + DoubleToString(current_portfolio_risk, 2) + ";candidate_risk_money=" + DoubleToString(risk.risk_money, 2) + ";projected_risk_percent=" + DoubleToString(projected_portfolio_risk_percent, 3))
                self.g_state = STATE_READY
                return
            self.g_logger.Event("INFO", "RISK_PREVIEW", "signal_id=" + signal.signal_id + ";direction=" + CAVB_DirectionToString(signal.direction) + ";entry=" + DoubleToString(risk.entry_price, self.g_specs.digits) + ";sl=" + DoubleToString(risk.stop_price, self.g_specs.digits) + ";tp=" + DoubleToString(risk.take_profit_price, self.g_specs.digits) + ";rr=" + DoubleToString(risk.effective_rr, 2) + ";sl_buffer_atr=" + DoubleToString(risk.effective_sl_buffer_atr, 2) + ";management_mode=" + signal.trade_management_mode + ";volume=" + DoubleToString(risk.volume, 2) + ";risk_money=" + DoubleToString(risk.risk_money, 2))
            decision_equity = AccountInfoDouble(ACCOUNT_EQUITY)
            decision_risk_percent = (risk.risk_money / decision_equity * 100.0 if decision_equity > 0.0 else 0.0)
            self.g_logger.Event("INFO", "ENTRY_DECISION", "signal_id=" + signal.signal_id + ";model=" + signal.entry_model + ";direction=" + CAVB_DirectionToString(signal.direction) + ";regime=" + regime_state.label + ";context_profile=" + signal.context_profile + ";management_mode=" + signal.trade_management_mode + ";quality_grade=" + signal.learned_quality_grade + ";strength_tier=" + signal.learned_strength_tier + ";strength_score=" + DoubleToString(signal.learned_strength_score, 2) + ";context_tier=" + signal.learned_context_tier + ";context_score=" + DoubleToString(signal.learned_context_score, 2) + ";hostility_tier=" + signal.learned_hostility_tier + ";hostility_score=" + DoubleToString(signal.learned_hostility_score, 2) + ";conviction_tier=" + signal.learned_conviction_tier + ";conviction_score=" + DoubleToString(signal.learned_conviction_score, 2) + ";setup_quality=" + DoubleToString(signal.setup_quality_score, 3) + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3) + ";equity=" + DoubleToString(decision_equity, 2) + ";risk_percent=" + DoubleToString(decision_risk_percent, 3) + ";risk_money=" + DoubleToString(risk.risk_money, 2) + ";volume=" + DoubleToString(risk.volume, 2) + ";rr=" + DoubleToString(risk.effective_rr, 3) + ";sl_buffer_atr=" + DoubleToString(risk.effective_sl_buffer_atr, 3) + ";max_bars=" + IntegerToString(signal.max_bars_in_trade) + ";adx=" + DoubleToString(snapshot.adx_trigger, 2) + ";directional_di=" + DoubleToString(signal.directional_di_separation, 2) + ";momentum_atr=" + DoubleToString(signal.trade_directional_momentum_atr, 3) + ";volume_ratio=" + DoubleToString(snapshot.tick_volume_ratio, 3) + ";compression_ratio=" + DoubleToString(snapshot.range_compression_ratio, 3) + ";bollinger_width_atr=" + DoubleToString(snapshot.bollinger_width_atr, 3) + ";market_structure=" + DoubleToString(snapshot.market_structure_score, 3) + ";macro_distance_atr=" + DoubleToString(snapshot.macro_ema_distance_atr, 3) + ";daily_return_atr=" + DoubleToString(snapshot.daily_return_atr, 3) + ";weekly_return_atr=" + DoubleToString(snapshot.weekly_return_atr, 3))
            live_demo_enabled = self.g_execution_engine.TradingEnabledForThisBuild(self.g_logger)
            if live_demo_enabled:
                if self.g_execution_engine.Open(signal, risk, self.g_logger):
                    self.g_risk_guardian.RegisterTradingDay(TimeCurrent())
                    if C.Mirror_Live_Trades_To_Paper_Log:
                        self.g_paper_execution.Open(signal, risk, snapshot, self.g_logger)
            else:
                if self.g_paper_execution.Open(signal, risk, snapshot, self.g_logger):
                    self.g_risk_guardian.RegisterTradingDay(TimeCurrent())
        else:
            self.g_shadow_opportunity.TrackRejected(snapshot, signal, risk, BLOCK_SL_TOO_SMALL)
            self.g_logger.Event("WARN", "RISK_PREVIEW_REJECTED", risk.rejection_reason)
        self.g_state = STATE_READY

    def OnTradeTransaction(self, trans, request, result):
        self.g_execution_engine.OnTradeTransaction(trans, self.g_logger)
        self.g_logger.Event("INFO", "TRADE_TRANSACTION", "Observed transaction type=" + IntegerToString(int(trans.type)))

    def WriteMT5TesterStats(self):
        if not MQLInfoInteger(MQL_TESTER):
            return
        FolderCreate("Logs")
        stamp = TimeToString(TimeCurrent(), TIME_DATE | TIME_MINUTES)
        stamp = stamp.replace(".", "-")
        stamp = stamp.replace(":", "-")
        stamp = stamp.replace(" ", "_")
        file_name = "Logs\\" + C.TradeComment + "_mt5_tester_stats_" + stamp + "_" + IntegerToString(int(GetTickCount())) + ".csv"
        handle = FileOpen(file_name, FILE_WRITE | FILE_CSV | FILE_ANSI, "\t")
        if handle == INVALID_HANDLE:
            Print("CAVB: could not create MT5 tester stats file. Error=", GetLastError())
            return
        trades = TesterStatistics(STAT_TRADES)
        wins = TesterStatistics(STAT_PROFIT_TRADES)
        losses = TesterStatistics(STAT_LOSS_TRADES)
        winrate = (wins / trades * 100.0 if trades > 0.0 else 0.0)
        net_profit = TesterStatistics(STAT_PROFIT)
        initial_deposit = TesterStatistics(STAT_INITIAL_DEPOSIT)
        return_percent = (net_profit / initial_deposit * 100.0 if initial_deposit > 0.0 else 0.0)
        FileWrite(handle, "time", "trade_comment", "symbol", "period", "initial_deposit", "net_profit", "return_percent", "gross_profit", "gross_loss", "profit_factor", "expected_payoff", "recovery_factor", "sharpe_ratio", "deals", "trades", "profit_trades", "loss_trades", "winrate_percent", "short_trades", "long_trades", "profit_short_trades", "profit_long_trades", "balance_min", "balance_dd_money", "balance_dd_percent", "balance_ddrel_percent", "balance_dd_relative_money", "equity_min", "equity_dd_money", "equity_dd_percent", "equity_ddrel_percent", "equity_dd_relative_money", "max_profit_trade", "max_loss_trade", "max_consecutive_profit_money", "max_consecutive_profit_trades", "max_consecutive_loss_money", "max_consecutive_loss_trades", "funded_trading_days", "funded_daily_safety_stops", "funded_total_safety_stops", "guardian_lock_reason")
        FileWrite(handle, TimeToString(TimeCurrent(), TIME_DATE | TIME_SECONDS), C.TradeComment, _Symbol, EnumToString(int(_Period)), initial_deposit, net_profit, return_percent, TesterStatistics(STAT_GROSS_PROFIT), TesterStatistics(STAT_GROSS_LOSS), TesterStatistics(STAT_PROFIT_FACTOR), TesterStatistics(STAT_EXPECTED_PAYOFF), TesterStatistics(STAT_RECOVERY_FACTOR), TesterStatistics(STAT_SHARPE_RATIO), TesterStatistics(STAT_DEALS), trades, wins, losses, winrate, TesterStatistics(STAT_SHORT_TRADES), TesterStatistics(STAT_LONG_TRADES), TesterStatistics(STAT_PROFIT_SHORTTRADES), TesterStatistics(STAT_PROFIT_LONGTRADES), TesterStatistics(STAT_BALANCEMIN), TesterStatistics(STAT_BALANCE_DD), TesterStatistics(STAT_BALANCEDD_PERCENT), TesterStatistics(STAT_BALANCE_DDREL_PERCENT), TesterStatistics(STAT_BALANCE_DD_RELATIVE), TesterStatistics(STAT_EQUITYMIN), TesterStatistics(STAT_EQUITY_DD), TesterStatistics(STAT_EQUITYDD_PERCENT), TesterStatistics(STAT_EQUITY_DDREL_PERCENT), TesterStatistics(STAT_EQUITY_DD_RELATIVE), TesterStatistics(STAT_MAX_PROFITTRADE), TesterStatistics(STAT_MAX_LOSSTRADE), TesterStatistics(STAT_CONPROFITMAX), TesterStatistics(STAT_CONPROFITMAX_TRADES), TesterStatistics(STAT_CONLOSSMAX), TesterStatistics(STAT_CONLOSSMAX_TRADES), self.g_risk_guardian.FundedTradingDays(), self.g_risk_guardian.FundedDailySafetyStops(), self.g_risk_guardian.FundedTotalSafetyStops(), self.g_risk_guardian.LockReason())
        FileClose(handle)

    def OnTester(self):
        self.WriteMT5TesterStats()
        CAVB_WriteMT5MonthlyStats(C.TradeComment, C.MagicNumber)
        return TesterStatistics(STAT_PROFIT_FACTOR)

