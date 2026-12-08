"""Traducido automaticamente desde SignalEngine.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBSignalEngine:
    def __init__(self):
        pass

    def ResetSignal(self, signal):
        signal.reset()
        signal.valid = False
        signal.direction = SIGNAL_NONE
        signal.block_reason = BLOCK_NONE
        signal.signal_id = ""
        signal.context_profile = ""
        signal.regime_label = ""
        signal.risk_reward_ratio = 0.0
        signal.max_bars_in_trade = 0
        signal.min_progress_r = 0.0
        signal.risk_multiplier = 1.0
        signal.learned_strength_score = 0.0
        signal.learned_strength_tier = ""
        signal.learned_context_score = 0.0
        signal.learned_context_tier = ""
        signal.learned_hostility_score = 0.0
        signal.learned_hostility_tier = ""
        signal.learned_conviction_score = 0.0
        signal.learned_conviction_tier = ""
        signal.learned_payoff_score = 0.0
        signal.learned_quality_grade = ""
        signal.learned_exit_profile = ""
        signal.robust_quality_score = 0.0
        signal.robust_quality_tier = ""

    def ApplyRobustQualityScore(self, signal):
        score = 40.0
        if signal.learned_context_tier == "FAVORABLE":
            score += 20.0
        elif signal.learned_context_tier == "NEUTRAL":
            score += 5.0
        if signal.learned_hostility_tier == "CLEAR":
            score += 20.0
        elif signal.learned_hostility_tier == "CAUTION":
            score += 5.0
        elif signal.learned_hostility_tier == "HOSTILE" or signal.learned_hostility_tier == "EXTREME":
            score -= 15.0
        if signal.learned_strength_tier == "QUALITY":
            score += 15.0
        elif signal.learned_strength_tier == "BASE":
            score += 5.0
        elif signal.learned_strength_tier == "POWER":
            score += 2.0
        if signal.entry_model == "TREND_PULLBACK":
            score += 5.0
        signal.robust_quality_score = MathMax(0.0, MathMin(100.0, score))
        if signal.robust_quality_score >= 85.0:
            signal.robust_quality_tier = "Q4"
        elif signal.robust_quality_score >= 70.0:
            signal.robust_quality_tier = "Q3"
        elif signal.robust_quality_score >= 55.0:
            signal.robust_quality_tier = "Q2"
        else:
            signal.robust_quality_tier = "Q1"

    def BreakoutLongPass(self, snapshot):
        buffer = snapshot.atr_trigger * C.Breakout_Buffer_ATR
        if C.Require_Close_Breakout:
            return snapshot.trigger_close > snapshot.breakout_high + buffer
        return snapshot.trigger_high > snapshot.breakout_high + buffer

    def BreakoutShortPass(self, snapshot):
        buffer = snapshot.atr_trigger * C.Breakout_Buffer_ATR
        if C.Require_Close_Breakout:
            return snapshot.trigger_close < snapshot.breakout_low - buffer
        return snapshot.trigger_low < snapshot.breakout_low - buffer

    def LongGeometryPass(self, snapshot, reason):
        if C.Use_Trigger_EMA_Alignment and snapshot.trigger_close < snapshot.ema_trigger:
            reason.v = int(BLOCK_CANDLE_GEOMETRY)
            return False
        if snapshot.close_location < C.Min_Long_Close_Location or snapshot.lower_wick_ratio > C.Max_Opposite_Wick_Ratio:
            reason.v = int(BLOCK_CANDLE_GEOMETRY)
            return False
        return True

    def ShortGeometryPass(self, snapshot, reason):
        if C.Use_Trigger_EMA_Alignment and snapshot.trigger_close > snapshot.ema_trigger:
            reason.v = int(BLOCK_CANDLE_GEOMETRY)
            return False
        if snapshot.close_location > C.Max_Short_Close_Location or snapshot.upper_wick_ratio > C.Max_Opposite_Wick_Ratio:
            reason.v = int(BLOCK_CANDLE_GEOMETRY)
            return False
        return True

    def HourListed(self, list_, hour):
        if StringLen(list_) <= 0:
            return False
        normalized = "," + list_ + ","
        normalized = normalized.replace(" ", "")
        return StringFind(normalized, "," + IntegerToString(hour) + ",") >= 0

    def ModeStartsWith(self, mode, prefix):
        if C.Use_Learned_Mode_Suffix_Base_Risk_Matching:
            return StringFind(mode, prefix) == 0
        return mode == prefix

    def ModeMatchesEdgeBias(self, mode, prefix):
        if C.Use_Learned_Edge_Bias_LH_Suffix_Matching:
            return StringFind(mode, prefix) == 0
        return self.ModeStartsWith(mode, prefix)

    def ModeHasBase(self, mode, prefix):
        return StringFind(mode, prefix) == 0

    def SmoothStep(self, value, start, full):
        if full <= start:
            return (1.0 if value >= full else 0.0)
        return MathMax(0.0, MathMin(1.0, (value - start) / (full - start)))

    def NeutralHourAllowed(self, hour):
        if StringLen(C.Neutral_Allowed_Hours) > 0 and not self.HourListed(C.Neutral_Allowed_Hours, hour):
            return False
        if StringLen(C.Neutral_Blocked_Hours) > 0 and self.HourListed(C.Neutral_Blocked_Hours, hour):
            return False
        return True

    def DailyHourAllowed(self, hour):
        if StringLen(C.Daily_Allowed_Hours) > 0 and not self.HourListed(C.Daily_Allowed_Hours, hour):
            return False
        if StringLen(C.Daily_Blocked_Hours) > 0 and self.HourListed(C.Daily_Blocked_Hours, hour):
            return False
        return True

    def TradeDirectionalMomentum(self, snapshot, direction):
        if direction == SIGNAL_LONG:
            return snapshot.two_bar_momentum_atr
        if direction == SIGNAL_SHORT:
            return -snapshot.two_bar_momentum_atr
        return 0.0

    def SetupQualityScore(self, snapshot, direction):
        directional_momentum = self.TradeDirectionalMomentum(snapshot, direction)
        controlled_volume = MathMin(snapshot.tick_volume_ratio, 2.0) * 0.25
        extension_penalty = MathMax(0.0, snapshot.extension_atr - 2.0) * 0.25
        macro_extension_penalty = MathAbs(snapshot.macro_ema_distance_atr) * 0.03
        return snapshot.impulse_score + directional_momentum + snapshot.breakout_efficiency + controlled_volume - extension_penalty - macro_extension_penalty

    def DirectionalDISeparation(self, snapshot, direction):
        if direction == SIGNAL_LONG:
            return snapshot.plus_di_trigger - snapshot.minus_di_trigger
        if direction == SIGNAL_SHORT:
            return snapshot.minus_di_trigger - snapshot.plus_di_trigger
        return 0.0

    def DirectionalRSIBias(self, snapshot, direction):
        if direction == SIGNAL_LONG:
            return (snapshot.rsi_trigger - 50.0) / 50.0
        if direction == SIGNAL_SHORT:
            return (50.0 - snapshot.rsi_trigger) / 50.0
        return 0.0

    def FlowContextScore(self, snapshot, direction, setup_quality_score):
        di_component = self.DirectionalDISeparation(snapshot, direction) / 25.0
        rsi_component = self.DirectionalRSIBias(snapshot, direction)
        adx_component = snapshot.adx_trigger / 25.0
        extension_penalty = MathMax(0.0, snapshot.extension_atr - 1.50) * 0.20
        return setup_quality_score + adx_component + di_component + rsi_component - extension_penalty

    def DirectionalEMA200Distance(self, snapshot, direction):
        if direction == SIGNAL_LONG:
            return snapshot.ema200_distance_atr
        if direction == SIGNAL_SHORT:
            return -snapshot.ema200_distance_atr
        return 0.0

    def DirectionalMACDHistogram(self, snapshot, direction):
        if direction == SIGNAL_LONG:
            return snapshot.macd_histogram
        if direction == SIGNAL_SHORT:
            return -snapshot.macd_histogram
        return 0.0

    def DirectionalMACDSlope(self, snapshot, direction):
        if direction == SIGNAL_LONG:
            return snapshot.macd_histogram_slope
        if direction == SIGNAL_SHORT:
            return -snapshot.macd_histogram_slope
        return 0.0

    def LearnedStrongContext(self, snapshot, signal):
        return snapshot.adx_trigger >= C.Learned_Strong_ADX and signal.directional_di_separation >= C.Learned_Strong_DI and self.DirectionalMACDHistogram(snapshot, signal.direction) >= 0.0

    def LearnedPersistentContextScore(self, snapshot, signal):
        score = 50.0
        abs_macro_distance = MathAbs(snapshot.macro_ema_distance_atr)
        directional_ema200 = self.DirectionalEMA200Distance(snapshot, signal.direction)
        macd_hist = self.DirectionalMACDHistogram(snapshot, signal.direction)
        macd_slope = self.DirectionalMACDSlope(snapshot, signal.direction)
        if snapshot.adx_trigger >= 20.0 and snapshot.adx_trigger <= 32.0:
            score += 12.0
        elif snapshot.adx_trigger < 18.0:
            score -= 12.0
        elif snapshot.adx_trigger > 38.0:
            score -= 10.0
        if snapshot.tick_volume_ratio >= 0.75 and snapshot.tick_volume_ratio <= 1.90:
            score += 12.0
        elif snapshot.tick_volume_ratio < 0.55:
            score -= 12.0
        elif snapshot.tick_volume_ratio > 2.30:
            score -= 10.0
        if directional_ema200 >= -0.20 and directional_ema200 <= 1.75:
            score += 10.0
        elif directional_ema200 < -0.50:
            score -= 14.0
        elif directional_ema200 > 3.50:
            score -= 8.0
        if abs_macro_distance <= 3.25:
            score += 6.0
        elif abs_macro_distance > 5.00:
            score -= 8.0
        if signal.directional_di_separation >= 6.0:
            score += 8.0
        elif signal.directional_di_separation < 0.0:
            score -= 12.0
        if macd_hist >= 0.0:
            score += 5.0
        else:
            score -= 6.0
        if macd_slope >= 0.0:
            score += 3.0
        if snapshot.trigger_hour == 15 and snapshot.trigger_minute < 30:
            score += 8.0
        elif snapshot.trigger_hour == 16 or (snapshot.trigger_hour == 15 and snapshot.trigger_minute >= 30):
            score -= 10.0
        if snapshot.impulse_score > 1.60:
            score -= 6.0
        if snapshot.range_compression_ratio > 1.60:
            score -= 5.0
        if C.Use_Learned_MultiDay_Context:
            directional_daily = (snapshot.daily_return_atr if signal.direction == SIGNAL_LONG else -snapshot.daily_return_atr)
            directional_weekly = (snapshot.weekly_return_atr if signal.direction == SIGNAL_LONG else -snapshot.weekly_return_atr)
            if directional_daily <= C.Learned_MultiDay_Hostile_Direction_ATR:
                score -= 14.0
            elif directional_daily >= C.Learned_MultiDay_Favorable_Direction_ATR:
                score += 10.0
            if directional_weekly <= C.Learned_MultiDay_Hostile_Direction_ATR:
                score -= 8.0
            elif directional_weekly >= C.Learned_MultiDay_Favorable_Direction_ATR:
                score += 6.0
            if snapshot.daily_range_atr >= C.Learned_MultiDay_High_Range_ATR and snapshot.daily_body_ratio <= C.Learned_MultiDay_Low_Body_Ratio:
                score -= 10.0
        return MathMax(0.0, MathMin(100.0, score))

    def ApplyLearnedContextTier(self, snapshot, signal):
        if not C.Use_Learned_Context_Adaptation:
            signal.learned_context_score = 0.0
            signal.learned_context_tier = "OFF"
            return
        score = self.LearnedPersistentContextScore(snapshot, signal)
        signal.learned_context_score = score
        if score < C.Learned_Context_Hostile_Score:
            signal.learned_context_tier = "HOSTILE"
        elif score >= C.Learned_Context_Favorable_Score:
            signal.learned_context_tier = "FAVORABLE"
        else:
            signal.learned_context_tier = "NEUTRAL"

    def LearnedEntryStrengthScore(self, snapshot, signal):
        score = 0.0
        directional_ema200 = self.DirectionalEMA200Distance(snapshot, signal.direction)
        abs_ema200 = MathAbs(directional_ema200)
        macd_hist = self.DirectionalMACDHistogram(snapshot, signal.direction)
        macd_slope = self.DirectionalMACDSlope(snapshot, signal.direction)
        if snapshot.tick_volume_ratio > 0.0 and snapshot.tick_volume_ratio <= 1.90:
            score += 2.25
        elif snapshot.tick_volume_ratio <= 2.10:
            score += 1.25
        elif snapshot.tick_volume_ratio <= 2.30:
            score -= 0.25
        else:
            score -= 1.50
        if snapshot.adx_trigger >= 22.00 and snapshot.adx_trigger <= 28.00:
            score += 1.25
        elif snapshot.adx_trigger >= 18.00 and snapshot.adx_trigger <= 32.00:
            score += 0.75
        elif snapshot.adx_trigger > 36.00:
            score -= 0.75
        elif snapshot.adx_trigger < 18.00:
            score -= 0.25
        if abs_ema200 <= 1.00:
            score += 1.75
        elif abs_ema200 <= 1.25:
            score += 1.25
        elif abs_ema200 <= 1.75:
            score += 0.75
        elif abs_ema200 <= 2.00:
            score += 0.40
        elif abs_ema200 >= 5.00:
            score -= 0.25
        if signal.directional_di_separation >= 7.00:
            score += 1.00
        elif signal.directional_di_separation >= 4.00:
            score += 0.50
        elif signal.directional_di_separation < 0.00:
            score -= 0.75
        if macd_hist >= 0.0:
            score += 0.25
        if macd_slope >= 0.0:
            score += 0.25
        if signal.trade_management_mode == "LEARNED_STMACD_H9_POWER":
            score += 1.25
        elif signal.trade_management_mode == "LEARNED_STMACD_H15_POWER":
            score += 0.75
        elif signal.trade_management_mode == "LEARNED_STMACD_H9_FREQ":
            score += 0.25
        elif signal.trade_management_mode == "LEARNED_STMACD_DEFENSIVE":
            score -= 1.50
        elif signal.entry_model == "RSI_EMA200_PULLBACK":
            score -= 0.50
        if snapshot.impulse_score > 1.35:
            score -= 0.35
        if signal.setup_quality_score > 2.25:
            score -= 0.35
        if snapshot.breakout_distance_atr > 0.15:
            score -= 0.25
        return score

    def ApplyLearnedStrengthTier(self, snapshot, signal):
        if not C.Use_Learned_Strength_Score:
            signal.learned_strength_score = 0.0
            signal.learned_strength_tier = "OFF"
            return
        score = self.LearnedEntryStrengthScore(snapshot, signal)
        signal.learned_strength_score = score
        if score >= C.Learned_Power_Strength_Score:
            signal.learned_strength_tier = "POWER"
        elif score >= C.Learned_Quality_Strength_Score:
            signal.learned_strength_tier = "QUALITY"
        elif score >= C.Learned_Base_Strength_Score:
            signal.learned_strength_tier = "BASE"
        else:
            signal.learned_strength_tier = "WEAK"

    def LearnedSTMACDScorePenalty(self, snapshot, direction, di, macd_hist):
        if not C.Use_Learned_Production_Routing:
            return 0.0
        penalty = 0.0
        if snapshot.trigger_hour == 10:
            penalty += C.Learned_STMACD_Hour10_Penalty
        if macd_hist < 0.0 or di < C.Learned_Strong_DI * 0.60:
            penalty += C.Learned_STMACD_Weak_Context_Penalty
        return penalty

    def TrendPullbackScoreForDirection(self, snapshot, direction):
        if not C.Enable_RSI_EMA200_Pullback_Entries or direction == SIGNAL_NONE or snapshot.adx_trigger < C.Scalping_Min_ADX:
            return 0.0
        di = self.DirectionalDISeparation(snapshot, direction)
        rsi_bias = self.DirectionalRSIBias(snapshot, direction)
        macd_hist = self.DirectionalMACDHistogram(snapshot, direction)
        pullback = (snapshot.trigger_close > snapshot.ema200_trigger and MathAbs(snapshot.ema200_distance_atr) <= C.Pullback_Max_EMA200_Distance_ATR and snapshot.rsi_trigger >= C.Pullback_Long_RSI_Min and snapshot.rsi_trigger <= C.Pullback_Long_RSI_Max if direction == SIGNAL_LONG else snapshot.trigger_close < snapshot.ema200_trigger and MathAbs(snapshot.ema200_distance_atr) <= C.Pullback_Max_EMA200_Distance_ATR and snapshot.rsi_trigger >= C.Pullback_Short_RSI_Min and snapshot.rsi_trigger <= C.Pullback_Short_RSI_Max)
        momentum_recovery = (direction == SIGNAL_LONG and macd_hist >= -snapshot.atr_trigger * 0.08) or (direction == SIGNAL_SHORT and macd_hist <= snapshot.atr_trigger * 0.08)
        if not pullback or not momentum_recovery:
            return 0.0
        score = 2.20 + MathMax(0.0, di) / 35.0 + MathMax(0.0, rsi_bias) * 0.60 + MathMax(0.0, 1.0 - MathAbs(snapshot.ema200_distance_atr)) * 0.70
        if C.Use_Learned_Production_Routing:
            score += C.Learned_RSI_Priority_Bonus
        return score

    def ScalpingScoreForDirection(self, snapshot, direction, entry_model, include_rsi=True):
        entry_model.v = ""
        if direction == SIGNAL_NONE or snapshot.adx_trigger < C.Scalping_Min_ADX:
            return 0.0
        best_score = 0.0
        di = self.DirectionalDISeparation(snapshot, direction)
        rsi_bias = self.DirectionalRSIBias(snapshot, direction)
        macd_hist = self.DirectionalMACDHistogram(snapshot, direction)
        macd_slope = self.DirectionalMACDSlope(snapshot, direction)
        ema200_directional_distance = self.DirectionalEMA200Distance(snapshot, direction)
        if C.Scalping_Require_EMA200_Alignment and ema200_directional_distance < C.Scalping_Min_Directional_EMA200_ATR:
            return 0.0
        if C.Scalping_Require_DI_Alignment and di < C.Scalping_Min_Directional_DI:
            return 0.0
        if C.Enable_Ichimoku_Trend_Entries:
            ichimoku_long = direction == SIGNAL_LONG and snapshot.ichimoku_bias > 0.0
            ichimoku_short = direction == SIGNAL_SHORT and snapshot.ichimoku_bias < 0.0
            if ichimoku_long or ichimoku_short:
                tenkan_kijun_gap = MathAbs(snapshot.ichimoku_tenkan - snapshot.ichimoku_kijun) / snapshot.atr_trigger
                score = 2.00 + snapshot.adx_trigger / 25.0 + MathMax(0.0, di) / 25.0 + tenkan_kijun_gap + MathMax(0.0, rsi_bias) * 0.50
                if score > best_score:
                    best_score = score
                    entry_model.v = "ICHIMOKU_TREND"
        if C.Enable_Institutional_Flow_Entries:
            institutional_long = direction == SIGNAL_LONG and snapshot.liquidity_sweep_direction > 0.0
            institutional_short = direction == SIGNAL_SHORT and snapshot.liquidity_sweep_direction < 0.0
            controlled_participation = C.Institutional_Max_TickVolume_Ratio <= 0.0 or snapshot.tick_volume_ratio <= C.Institutional_Max_TickVolume_Ratio
            if (institutional_long or institutional_short) and controlled_participation and snapshot.liquidity_sweep_atr >= C.Institutional_Min_Sweep_ATR and snapshot.displacement_score >= C.Institutional_Min_Displacement_Score and snapshot.institutional_flow_score >= C.Institutional_Min_Flow_Score:
                score = snapshot.institutional_flow_score + MathMax(0.0, di) / 35.0 + MathMax(0.0, rsi_bias) * 0.35 + MathMax(0.0, (0.25 if macd_hist >= 0.0 else -0.10))
                if score > best_score:
                    best_score = score
                    entry_model.v = "INSTITUTIONAL_FLOW"
        if C.Enable_SuperTrend_MACD_Entries:
            supertrend_aligned = (direction == SIGNAL_LONG and snapshot.supertrend_direction > 0.0) or (direction == SIGNAL_SHORT and snapshot.supertrend_direction < 0.0)
            if supertrend_aligned and macd_hist >= 0.0 and macd_slope >= -0.00003:
                score = 2.10 + snapshot.adx_trigger / 30.0 + MathMax(0.0, di) / 30.0 + MathMax(0.0, snapshot.supertrend_distance_atr) * 0.20 + MathMax(0.0, macd_slope / snapshot.atr_trigger) * 2.0
                score -= self.LearnedSTMACDScorePenalty(snapshot, direction, di, macd_hist)
                if score > best_score:
                    best_score = score
                    entry_model.v = "SUPERTREND_MACD"
        if include_rsi and C.Enable_RSI_EMA200_Pullback_Entries:
            score = self.TrendPullbackScoreForDirection(snapshot, direction)
            if score > 0.0:
                if score > best_score:
                    best_score = score
                    entry_model.v = "RSI_EMA200_PULLBACK"
        return best_score

    def SelectScalpingOpportunity(self, snapshot, direction, entry_model, score):
        entry_model.v = ""
        score.v = 0.0
        if not C.Use_Scalping_Opportunity_Models:
            return False
        if C.Trade_Direction_Filter == SIGNAL_LONG or C.Trade_Direction_Filter == SIGNAL_SHORT:
            direction.v = C.Trade_Direction_Filter
            if C.Use_RSI_EMA200_As_Secondary_Fallback:
                score.v = self.ScalpingScoreForDirection(snapshot, direction.v, entry_model, False)
                if score.v < C.Scalping_Min_Opportunity_Score:
                    score.v = self.TrendPullbackScoreForDirection(snapshot, direction.v)
                    entry_model.v = ("TREND_PULLBACK" if score.v > 0.0 else "")
            else:
                score.v = self.ScalpingScoreForDirection(snapshot, direction.v, entry_model)
            return score.v >= C.Scalping_Min_Opportunity_Score
        long_model = ""
        short_model = ""
        _t1 = Ref(long_model)
        long_score = self.ScalpingScoreForDirection(snapshot, SIGNAL_LONG, _t1, not C.Use_RSI_EMA200_As_Secondary_Fallback)
        long_model = _t1.v
        _t2 = Ref(short_model)
        short_score = self.ScalpingScoreForDirection(snapshot, SIGNAL_SHORT, _t2, not C.Use_RSI_EMA200_As_Secondary_Fallback)
        short_model = _t2.v
        if C.Use_RSI_EMA200_As_Secondary_Fallback and long_score < C.Scalping_Min_Opportunity_Score and short_score < C.Scalping_Min_Opportunity_Score:
            long_score = self.TrendPullbackScoreForDirection(snapshot, SIGNAL_LONG)
            short_score = self.TrendPullbackScoreForDirection(snapshot, SIGNAL_SHORT)
            long_model = ("TREND_PULLBACK" if long_score > 0.0 else "")
            short_model = ("TREND_PULLBACK" if short_score > 0.0 else "")
        if long_score >= short_score and long_score >= C.Scalping_Min_Opportunity_Score:
            direction.v = int(SIGNAL_LONG)
            entry_model.v = long_model
            score.v = long_score
            return True
        if short_score > long_score and short_score >= C.Scalping_Min_Opportunity_Score:
            direction.v = int(SIGNAL_SHORT)
            entry_model.v = short_model
            score.v = short_score
            return True
        return False

    def ApplyAdaptiveTradeManagement(self, snapshot, signal):
        if not C.Use_Adaptive_Trade_Management:
            signal.trade_management_mode = "PROFILE_FIXED"
            signal.sl_buffer_atr = C.SL_Buffer_ATR
            return
        momentum = signal.trade_directional_momentum_atr
        aggressive = signal.setup_quality_score >= C.Adaptive_Aggressive_Min_Setup_Quality and momentum >= C.Adaptive_Aggressive_Min_Momentum_ATR and snapshot.tick_volume_ratio >= C.Adaptive_Aggressive_Min_TickVolume_Ratio and snapshot.breakout_efficiency >= C.Adaptive_Aggressive_Min_Breakout_Efficiency and snapshot.extension_atr <= C.Adaptive_Aggressive_Max_Extension_ATR
        defensive = signal.setup_quality_score < C.Adaptive_Defensive_Min_Setup_Quality or momentum < C.Adaptive_Defensive_Min_Momentum_ATR or snapshot.extension_atr > C.Adaptive_Defensive_Max_Extension_ATR
        if aggressive:
            signal.trade_management_mode = "AGGRESSIVE_FLOW"
            signal.risk_reward_ratio = C.Adaptive_Aggressive_Risk_Reward_Ratio
            signal.sl_buffer_atr = C.Adaptive_Aggressive_SL_Buffer_ATR
            signal.max_bars_in_trade = C.Adaptive_Aggressive_Max_Bars_In_Trade
            return
        if defensive:
            signal.trade_management_mode = "DEFENSIVE_PROBE"
            signal.risk_reward_ratio = C.Adaptive_Defensive_Risk_Reward_Ratio
            signal.sl_buffer_atr = C.Adaptive_Defensive_SL_Buffer_ATR
            signal.max_bars_in_trade = C.Adaptive_Defensive_Max_Bars_In_Trade
            return
        signal.trade_management_mode = "BALANCED_FLOW"
        signal.risk_reward_ratio = C.Adaptive_Balanced_Risk_Reward_Ratio
        signal.sl_buffer_atr = C.Adaptive_Balanced_SL_Buffer_ATR
        signal.max_bars_in_trade = C.Adaptive_Balanced_Max_Bars_In_Trade

    def ApplyEntryModelExitTuning(self, signal):
        if not C.Use_Entry_Model_Exit_Tuning:
            return
        if signal.entry_model == "SUPERTREND_MACD":
            signal.trade_management_mode = "STMACD_EXIT_TUNED"
            signal.risk_reward_ratio = C.STMACD_Risk_Reward_Ratio
            signal.sl_buffer_atr = C.STMACD_SL_Buffer_ATR
            signal.max_bars_in_trade = C.STMACD_Max_Bars_In_Trade
            signal.min_progress_r = C.STMACD_Min_Progress_R
            return
        if signal.entry_model == "RSI_EMA200_PULLBACK":
            signal.trade_management_mode = "RSI_EMA200_EXIT_TUNED"
            signal.risk_reward_ratio = C.RSI_EMA200_Risk_Reward_Ratio
            signal.sl_buffer_atr = C.RSI_EMA200_SL_Buffer_ATR
            signal.max_bars_in_trade = C.RSI_EMA200_Max_Bars_In_Trade
            signal.min_progress_r = C.RSI_EMA200_Min_Progress_R
            return
        if signal.entry_model == "ICHIMOKU_TREND":
            signal.trade_management_mode = "ICHIMOKU_EXIT_TUNED"
            signal.risk_reward_ratio = C.Ichimoku_Risk_Reward_Ratio
            signal.sl_buffer_atr = C.Ichimoku_SL_Buffer_ATR
            signal.max_bars_in_trade = C.Ichimoku_Max_Bars_In_Trade
            signal.min_progress_r = C.Ichimoku_Min_Progress_R
            return

    def ApplyLearnedProductionTuning(self, snapshot, signal):
        if not C.Use_Learned_Production_Routing:
            return
        strong_context = self.LearnedStrongContext(snapshot, signal)
        if signal.entry_model == "RSI_EMA200_PULLBACK":
            signal.trade_management_mode = ("LEARNED_RSI_POWER" if strong_context else "LEARNED_RSI_BASE")
            signal.risk_reward_ratio = (C.Learned_RSI_Strong_RR if strong_context else C.Learned_RSI_Base_RR)
            signal.sl_buffer_atr = C.Learned_RSI_SL_Buffer_ATR
            signal.max_bars_in_trade = C.Learned_RSI_Max_Bars
            signal.min_progress_r = 0.0
            signal.risk_multiplier = 1.0
            return
        if signal.entry_model == "INSTITUTIONAL_FLOW":
            signal.trade_management_mode = ("LEARNED_INSTITUTIONAL_POWER" if strong_context else "LEARNED_INSTITUTIONAL_BASE")
            signal.risk_reward_ratio = (MathMax(C.Institutional_Risk_Reward_Ratio, 1.00) if strong_context else C.Institutional_Risk_Reward_Ratio)
            signal.sl_buffer_atr = C.Institutional_SL_Buffer_ATR
            signal.max_bars_in_trade = C.Institutional_Max_Bars_In_Trade
            signal.min_progress_r = 0.0
            signal.risk_multiplier = 1.0
            return
        if signal.entry_model == "SUPERTREND_MACD":
            macd_positive = self.DirectionalMACDHistogram(snapshot, signal.direction) >= 0.0
            ema200_aligned = self.DirectionalEMA200Distance(snapshot, signal.direction) >= 0.0
            stmacd_power = strong_context and macd_positive and ema200_aligned
            if snapshot.trigger_hour == 15 and stmacd_power:
                if C.Use_Learned_Hour15_Late_Protection and snapshot.trigger_minute >= C.Learned_STMACD_Hour15_Late_Minute:
                    signal.trade_management_mode = "LEARNED_STMACD_H15_LATE_PROTECT"
                    signal.risk_reward_ratio = C.Learned_STMACD_Hour15_Late_RR
                    signal.sl_buffer_atr = C.Learned_STMACD_Hour15_Late_SL_Buffer_ATR
                    signal.max_bars_in_trade = C.Learned_STMACD_Hour15_Late_Max_Bars
                else:
                    signal.trade_management_mode = "LEARNED_STMACD_H15_POWER"
                    signal.risk_reward_ratio = C.Learned_STMACD_Hour15_Strong_RR
                    signal.sl_buffer_atr = C.Learned_STMACD_Hour15_Strong_SL_Buffer_ATR
                    signal.max_bars_in_trade = C.Learned_STMACD_Hour15_Strong_Max_Bars
                signal.min_progress_r = 0.0
                signal.risk_multiplier = 1.0
                return
            if snapshot.trigger_hour == 9:
                signal.trade_management_mode = ("LEARNED_STMACD_H9_POWER" if stmacd_power else "LEARNED_STMACD_H9_FREQ")
                signal.risk_reward_ratio = C.Learned_STMACD_Hour9_RR
                signal.sl_buffer_atr = C.Learned_STMACD_Hour9_SL_Buffer_ATR
                signal.max_bars_in_trade = C.Learned_STMACD_Hour9_Max_Bars
                signal.min_progress_r = 0.0
                signal.risk_multiplier = 1.0
                return
            signal.trade_management_mode = "LEARNED_STMACD_DEFENSIVE"
            signal.risk_reward_ratio = C.Learned_STMACD_Weak_RR
            signal.sl_buffer_atr = C.Learned_STMACD_Weak_SL_Buffer_ATR
            signal.max_bars_in_trade = C.Learned_STMACD_Weak_Max_Bars
            signal.min_progress_r = 0.0
            signal.risk_multiplier = 1.0
            return

    def ApplyLearnedContextAdaptation(self, signal):
        if not C.Use_Learned_Context_Adaptation:
            return
        if signal.trade_management_mode != "LEARNED_STMACD_H9_FREQ" and signal.trade_management_mode != "LEARNED_STMACD_H9_POWER":
            return
        if signal.learned_context_tier == "HOSTILE":
            signal.risk_reward_ratio = C.Learned_H9_Hostile_RR
            signal.sl_buffer_atr = C.Learned_H9_Hostile_SL_Buffer_ATR
            signal.max_bars_in_trade = C.Learned_H9_Hostile_Max_Bars
            return
        if signal.learned_context_tier == "FAVORABLE":
            signal.risk_reward_ratio = MathMax(signal.risk_reward_ratio, C.Learned_H9_Favorable_RR)

    def ApplyLearnedHourConviction(self, snapshot, signal):
        if not C.Use_Learned_Hour_Conviction_Bias:
            return
        if signal.trade_management_mode == "LEARNED_STMACD_H15_POWER":
            signal.risk_reward_ratio += C.Learned_Hour15_Power_RR_Bonus
            return
        if snapshot.trigger_hour == 10 and (signal.trade_management_mode == "LEARNED_STMACD_H9_FREQ" or signal.trade_management_mode == "LEARNED_STMACD_H9_POWER"):
            signal.risk_reward_ratio += C.Learned_Hour10_RR_Bonus
            return
        if signal.trade_management_mode == "LEARNED_STMACD_H15_LATE_PROTECT" or snapshot.trigger_hour == 16:
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_Hour16_Late_RR_Cap)

    def LearnedRegimeHostilityScore(self, snapshot, signal):
        score = 0.0
        directional_daily = (snapshot.daily_return_atr if signal.direction == SIGNAL_LONG else -snapshot.daily_return_atr)
        directional_weekly = (snapshot.weekly_return_atr if signal.direction == SIGNAL_LONG else -snapshot.weekly_return_atr)
        directional_ema200 = self.DirectionalEMA200Distance(snapshot, signal.direction)
        macd_hist = self.DirectionalMACDHistogram(snapshot, signal.direction)
        macd_slope = self.DirectionalMACDSlope(snapshot, signal.direction)
        abs_daily = MathAbs(snapshot.daily_return_atr)
        if abs_daily < C.Learned_Regime_Mixed_Daily_ATR:
            score += 18.0
        if snapshot.daily_range_atr >= C.Learned_Regime_Mixed_Range_ATR and snapshot.daily_body_ratio <= C.Learned_Regime_Min_Body_Ratio:
            score += 20.0
        if directional_daily < -C.Learned_Regime_Mixed_Daily_ATR:
            score += 16.0
        if directional_weekly < -C.Learned_Regime_Mixed_Daily_ATR:
            score += 10.0
        if signal.learned_strength_tier == "QUALITY" or signal.learned_strength_tier == "POWER":
            if signal.directional_di_separation < C.Learned_Strong_DI:
                score += 16.0
            if macd_hist < 0.0 or macd_slope < 0.0:
                score += 14.0
            if directional_ema200 < 0.0:
                score += 12.0
        if snapshot.adx_trigger > 34.0 and signal.directional_di_separation < C.Learned_Strong_DI:
            score += 12.0
        if snapshot.tick_volume_ratio > 1.95:
            score += 8.0
        if snapshot.impulse_score > 1.60 or snapshot.range_compression_ratio > 1.60:
            score += 8.0
        if snapshot.trigger_hour == 10 and abs_daily < C.Learned_Regime_Mixed_Daily_ATR:
            score += 8.0
        if snapshot.trigger_hour == 15 and signal.trade_management_mode == "LEARNED_STMACD_H15_POWER" and signal.directional_di_separation >= C.Learned_Strong_DI and macd_hist >= 0.0:
            score -= 10.0
        return MathMax(0.0, MathMin(100.0, score))

    def ApplyLearnedRegimeHostility(self, snapshot, signal):
        if not C.Use_Learned_Regime_Hostility:
            signal.learned_hostility_score = 0.0
            signal.learned_hostility_tier = "OFF"
            return
        score = self.LearnedRegimeHostilityScore(snapshot, signal)
        signal.learned_hostility_score = score
        if score >= C.Learned_Regime_Extreme_Score:
            signal.learned_hostility_tier = "EXTREME"
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_Regime_Hostile_RR_Cap)
        elif score >= C.Learned_Regime_Hostile_Score:
            signal.learned_hostility_tier = "HOSTILE"
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_Regime_Hostile_RR_Cap)
        elif score >= C.Learned_Regime_Caution_Score:
            signal.learned_hostility_tier = "CAUTION"
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_Regime_Caution_RR_Cap)
        else:
            signal.learned_hostility_tier = "CLEAR"

    def InstitutionalConfluencePass(self, snapshot, signal):
        if not C.Use_Learned_Institutional_Confluence:
            return False
        if snapshot.liquidity_sweep_atr < C.Institutional_Confluence_Min_Sweep_ATR:
            return False
        if snapshot.institutional_flow_score < C.Institutional_Confluence_Min_Flow_Score:
            return False
        if signal.direction == SIGNAL_LONG and snapshot.liquidity_sweep_direction > 0.0:
            return True
        if signal.direction == SIGNAL_SHORT and snapshot.liquidity_sweep_direction < 0.0:
            return True
        return False

    def InstitutionalConfluenceQualityScore(self, snapshot, signal):
        if not self.InstitutionalConfluencePass(snapshot, signal):
            return 0.0
        score = snapshot.institutional_flow_score
        directional_momentum = self.TradeDirectionalMomentum(snapshot, signal.direction)
        directional_ema200 = self.DirectionalEMA200Distance(snapshot, signal.direction)
        macd_hist = self.DirectionalMACDHistogram(snapshot, signal.direction)
        macd_slope = self.DirectionalMACDSlope(snapshot, signal.direction)
        rejection_quality = (snapshot.close_location if signal.direction == SIGNAL_LONG else 1.0 - snapshot.close_location)
        score += MathMax(0.0, signal.directional_di_separation) / 30.0
        score += MathMax(0.0, directional_momentum) * 0.50
        score += MathMax(0.0, rejection_quality - 0.50) * 1.25
        if directional_ema200 >= -0.20:
            score += 0.25
        if macd_hist >= 0.0:
            score += 0.25
        if macd_slope >= 0.0:
            score += 0.20
        if signal.learned_hostility_tier == "HOSTILE" or signal.learned_hostility_tier == "EXTREME":
            score -= 0.45
        elif signal.learned_hostility_tier == "CLEAR":
            score += 0.20
        return MathMax(0.0, score)

    def ApplyLearnedInstitutionalConfluence(self, snapshot, signal):
        if not self.InstitutionalConfluencePass(snapshot, signal):
            return
        if signal.trade_management_mode == "LEARNED_STMACD_H9_FREQ" or signal.trade_management_mode == "LEARNED_STMACD_H9_POWER" or signal.trade_management_mode == "LEARNED_STMACD_H15_POWER":
            if C.Use_Learned_Institutional_Quality_Tiers:
                quality = self.InstitutionalConfluenceQualityScore(snapshot, signal)
                if quality >= C.Institutional_Quality_Premium_Score:
                    signal.risk_reward_ratio += C.Institutional_Quality_Premium_RR_Bonus
                elif quality >= C.Institutional_Quality_Good_Score:
                    signal.risk_reward_ratio += C.Institutional_Quality_Good_RR_Bonus
                else:
                    signal.risk_reward_ratio += C.Institutional_Confluence_RR_Bonus
            else:
                signal.risk_reward_ratio += C.Institutional_Confluence_RR_Bonus

    def LearnedMovementPotentialScore(self, snapshot, signal):
        score = 50.0
        directional_momentum = self.TradeDirectionalMomentum(snapshot, signal.direction)
        directional_ema200 = self.DirectionalEMA200Distance(snapshot, signal.direction)
        macd_hist = self.DirectionalMACDHistogram(snapshot, signal.direction)
        macd_slope = self.DirectionalMACDSlope(snapshot, signal.direction)
        if snapshot.expansion_atr >= 0.85 and snapshot.expansion_atr <= 1.65:
            score += 10.0
        elif snapshot.expansion_atr > 2.10:
            score -= 8.0
        if snapshot.adx_trigger >= 22.0 and snapshot.adx_trigger <= 34.0:
            score += 9.0
        elif snapshot.adx_trigger > 40.0:
            score -= 6.0
        if signal.directional_di_separation >= C.Learned_Strong_DI:
            score += 8.0
        elif signal.directional_di_separation < 3.0:
            score -= 8.0
        if directional_momentum > 0.0:
            score += MathMin(8.0, directional_momentum * 5.0)
        else:
            score -= MathMin(8.0, MathAbs(directional_momentum) * 5.0)
        if directional_ema200 >= -0.20 and directional_ema200 <= 2.00:
            score += 6.0
        elif directional_ema200 < -0.50 or directional_ema200 > 3.25:
            score -= 7.0
        if macd_hist >= 0.0:
            score += 4.0
        if macd_slope >= 0.0:
            score += 3.0
        if self.InstitutionalConfluencePass(snapshot, signal):
            quality = self.InstitutionalConfluenceQualityScore(snapshot, signal)
            if quality >= C.Institutional_Quality_Premium_Score:
                score += 8.0
            elif quality >= C.Institutional_Quality_Good_Score:
                score += 5.0
            else:
                score += 2.0
        if signal.trade_management_mode == "LEARNED_STMACD_H15_POWER":
            score += 8.0
        elif signal.trade_management_mode == "LEARNED_STMACD_H9_POWER":
            score += 5.0
        elif signal.trade_management_mode == "LEARNED_STMACD_H15_LATE_PROTECT":
            score -= 8.0
        if signal.learned_hostility_tier == "HOSTILE" or signal.learned_hostility_tier == "EXTREME":
            score -= 12.0
        elif signal.learned_hostility_tier == "CAUTION":
            score -= 5.0
        elif signal.learned_hostility_tier == "CLEAR":
            score += 4.0
        if snapshot.range_compression_ratio > 1.70:
            score -= 6.0
        if snapshot.tick_volume_ratio > 2.20:
            score -= 6.0
        return MathMax(0.0, MathMin(100.0, score))

    def ApplyLearnedMovementPotential(self, snapshot, signal):
        if not C.Use_Learned_Movement_Potential:
            return
        score = self.LearnedMovementPotentialScore(snapshot, signal)
        if score >= C.Learned_Movement_Elite_Score:
            signal.risk_reward_ratio = MathMin(C.Learned_Movement_Max_RR, signal.risk_reward_ratio + C.Learned_Movement_Elite_RR_Bonus)
            signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, 4)
        elif score >= C.Learned_Movement_High_Score:
            signal.risk_reward_ratio = MathMin(C.Learned_Movement_Max_RR, signal.risk_reward_ratio + C.Learned_Movement_High_RR_Bonus)
        elif score < C.Learned_Movement_Low_Score:
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_Movement_Low_RR_Cap)
            signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 3)

    def LearnedMidFlowLossCluster(self, signal):
        return signal.flow_context_score >= C.Learned_LossCluster_MidFlow_Min and signal.flow_context_score < C.Learned_LossCluster_MidFlow_Max

    def LearnedLowMomentumLossCluster(self, signal):
        return signal.trade_directional_momentum_atr >= C.Learned_LossCluster_LowMomentum_Min and signal.trade_directional_momentum_atr < C.Learned_LossCluster_LowMomentum_Max

    def ApplyLearnedLossClusterDampening(self, signal):
        if not C.Use_Learned_Loss_Cluster_Dampening:
            return
        mid_flow = self.LearnedMidFlowLossCluster(signal)
        low_momentum = self.LearnedLowMomentumLossCluster(signal)
        if mid_flow:
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_LossCluster_MidFlow_RR_Cap)
        if low_momentum:
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_LossCluster_LowMomentum_RR_Cap)

    def LearnedLongHorizonFragilityScore(self, snapshot, signal):
        score = 0.0
        directional_daily = (snapshot.daily_return_atr if signal.direction == SIGNAL_LONG else -snapshot.daily_return_atr)
        directional_weekly = (snapshot.weekly_return_atr if signal.direction == SIGNAL_LONG else -snapshot.weekly_return_atr)
        directional_ema200 = self.DirectionalEMA200Distance(snapshot, signal.direction)
        macd_hist = self.DirectionalMACDHistogram(snapshot, signal.direction)
        macd_slope = self.DirectionalMACDSlope(snapshot, signal.direction)
        if directional_daily < -0.80:
            score += 16.0
        if directional_weekly < -1.20:
            score += 14.0
        if snapshot.daily_range_atr >= 7.00 and snapshot.daily_body_ratio <= 0.40:
            score += 16.0
        if snapshot.range_compression_ratio > 1.45:
            score += 10.0
        if signal.directional_di_separation < 3.0:
            score += 12.0
        if snapshot.adx_trigger < 18.0 or snapshot.adx_trigger > 38.0:
            score += 8.0
        if macd_hist < 0.0:
            score += 8.0
        if macd_slope < 0.0:
            score += 6.0
        if directional_ema200 < -0.35 or directional_ema200 > 3.25:
            score += 10.0
        if snapshot.tick_volume_ratio < 0.65 or snapshot.tick_volume_ratio > 2.20:
            score += 8.0
        if signal.trade_directional_momentum_atr < 0.10:
            score += 8.0
        if signal.learned_hostility_tier == "HOSTILE" or signal.learned_hostility_tier == "EXTREME":
            score += 12.0
        elif signal.learned_hostility_tier == "CLEAR":
            score -= 6.0
        if self.InstitutionalConfluencePass(snapshot, signal) and self.InstitutionalConfluenceQualityScore(snapshot, signal) >= C.Institutional_Quality_Good_Score:
            score -= 10.0
        if signal.learned_strength_tier == "POWER":
            score -= 8.0
        elif signal.learned_strength_tier == "QUALITY":
            score -= 4.0
        return MathMax(0.0, MathMin(100.0, score))

    def LearnedLongHorizonOpportunityScore(self, snapshot, signal):
        score = 45.0
        directional_daily = (snapshot.daily_return_atr if signal.direction == SIGNAL_LONG else -snapshot.daily_return_atr)
        directional_weekly = (snapshot.weekly_return_atr if signal.direction == SIGNAL_LONG else -snapshot.weekly_return_atr)
        directional_ema200 = self.DirectionalEMA200Distance(snapshot, signal.direction)
        macd_hist = self.DirectionalMACDHistogram(snapshot, signal.direction)
        macd_slope = self.DirectionalMACDSlope(snapshot, signal.direction)
        if directional_daily >= 0.20:
            score += 8.0
        if directional_weekly >= -0.20:
            score += 6.0
        if snapshot.adx_trigger >= 20.0 and snapshot.adx_trigger <= 34.0:
            score += 10.0
        if signal.directional_di_separation >= C.Learned_Strong_DI:
            score += 10.0
        if signal.trade_directional_momentum_atr >= 0.35:
            score += 8.0
        if snapshot.breakout_efficiency >= 0.55:
            score += 6.0
        if snapshot.tick_volume_ratio >= 0.80 and snapshot.tick_volume_ratio <= 1.95:
            score += 7.0
        if directional_ema200 >= -0.15 and directional_ema200 <= 2.25:
            score += 6.0
        if macd_hist >= 0.0:
            score += 5.0
        if macd_slope >= 0.0:
            score += 4.0
        if self.InstitutionalConfluencePass(snapshot, signal):
            score += 6.0
        if signal.trade_management_mode == "LEARNED_STMACD_H15_POWER":
            score += 8.0
        elif signal.trade_management_mode == "LEARNED_STMACD_H9_POWER":
            score += 5.0
        score -= self.LearnedLongHorizonFragilityScore(snapshot, signal) * 0.35
        return MathMax(0.0, MathMin(100.0, score))

    def LearnedConvictionScore(self, snapshot, signal):
        score = 48.0
        fragility = self.LearnedLongHorizonFragilityScore(snapshot, signal)
        opportunity = self.LearnedLongHorizonOpportunityScore(snapshot, signal)
        score += (opportunity - 50.0) * 0.55
        score -= fragility * 0.42
        score += signal.learned_strength_score * 5.0
        if self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"):
            score += 6.0
        elif self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER"):
            score -= C.Learned_Conviction_H9Power_Penalty
        elif self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER"):
            score += 9.0
        elif self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_LATE_PROTECT"):
            score += 7.0
        elif self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"):
            score -= 3.0
        if snapshot.trigger_hour == 15 and signal.directional_di_separation >= C.Learned_Strong_DI:
            score += 5.0
        if snapshot.trigger_hour == 16:
            score += 3.0
        if snapshot.trigger_hour == 9 and snapshot.tick_volume_ratio < 0.80:
            score -= 5.0
        if signal.trade_directional_momentum_atr >= 0.45:
            score += 5.0
        elif signal.trade_directional_momentum_atr < 0.12:
            score -= 7.0
        if snapshot.breakout_efficiency >= 0.62:
            score += 4.0
        if self.InstitutionalConfluencePass(snapshot, signal):
            score += 5.0
        if signal.learned_hostility_tier == "HOSTILE" or signal.learned_hostility_tier == "EXTREME":
            score -= 10.0
        elif signal.learned_hostility_tier == "CLEAR":
            score += 4.0
        return MathMax(0.0, MathMin(100.0, score))

    def ApplyLearnedConvictionAllocation(self, snapshot, signal):
        if not C.Use_Learned_Conviction_Allocation:
            return
        score = self.LearnedConvictionScore(snapshot, signal)
        signal.learned_conviction_score = score
        if score < C.Learned_Conviction_Defend_Score:
            signal.learned_conviction_tier = "DEFEND"
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_Conviction_Defend_RR_Cap)
            signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 2)
            signal.trade_management_mode = signal.trade_management_mode + "_CV_DEFEND"
        elif score >= C.Learned_Conviction_Prime_Score:
            signal.learned_conviction_tier = "PRIME"
            signal.risk_reward_ratio = MathMin(C.Learned_Conviction_Max_RR, signal.risk_reward_ratio + C.Learned_Conviction_Prime_RR_Bonus)
            signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, C.Learned_Conviction_Prime_Max_Bars)
            signal.trade_management_mode = signal.trade_management_mode + "_CV_PRIME"
        elif score >= C.Learned_Conviction_Press_Score:
            signal.learned_conviction_tier = "PRESS"
            signal.risk_reward_ratio = MathMin(C.Learned_Conviction_Max_RR, signal.risk_reward_ratio + C.Learned_Conviction_Press_RR_Bonus)
            signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, 4)
            signal.trade_management_mode = signal.trade_management_mode + "_CV_PRESS"
        else:
            signal.learned_conviction_tier = "NORMAL"
            signal.trade_management_mode = signal.trade_management_mode + "_CV_NORMAL"

    def LearnedPayoffScore(self, snapshot, signal):
        score = 45.0
        movement = self.LearnedMovementPotentialScore(snapshot, signal)
        opportunity = self.LearnedLongHorizonOpportunityScore(snapshot, signal)
        fragility = self.LearnedLongHorizonFragilityScore(snapshot, signal)
        directional_ema200 = self.DirectionalEMA200Distance(snapshot, signal.direction)
        score += (movement - 50.0) * 0.35
        score += (opportunity - 50.0) * 0.30
        score -= fragility * 0.24
        if signal.learned_conviction_score > 0.0:
            score += (signal.learned_conviction_score - 50.0) * 0.22
        if signal.learned_strength_tier == "POWER":
            score += 8.0
        elif signal.learned_strength_tier == "QUALITY":
            score += 5.0
        elif signal.learned_strength_tier == "WEAK":
            score -= 8.0
        if self.InstitutionalConfluencePass(snapshot, signal):
            inst_quality = self.InstitutionalConfluenceQualityScore(snapshot, signal)
            if inst_quality >= C.Institutional_Quality_Premium_Score:
                score += 9.0
            elif inst_quality >= C.Institutional_Quality_Good_Score:
                score += 5.0
            else:
                score += 2.0
        if signal.trade_directional_momentum_atr >= 0.45:
            score += 5.0
        elif signal.trade_directional_momentum_atr < 0.10:
            score -= 7.0
        if signal.directional_di_separation >= C.Learned_Strong_DI:
            score += 5.0
        elif signal.directional_di_separation < 3.0:
            score -= 6.0
        if snapshot.tick_volume_ratio >= 0.80 and snapshot.tick_volume_ratio <= 1.90:
            score += 4.0
        elif snapshot.tick_volume_ratio > 2.30 or snapshot.tick_volume_ratio < 0.55:
            score -= 5.0
        if directional_ema200 >= -0.15 and directional_ema200 <= 2.20:
            score += 4.0
        elif directional_ema200 < -0.45 or directional_ema200 > 3.35:
            score -= 6.0
        if signal.learned_hostility_tier == "HOSTILE" or signal.learned_hostility_tier == "EXTREME":
            score -= 10.0
        elif signal.learned_hostility_tier == "CLEAR":
            score += 4.0
        return MathMax(0.0, MathMin(100.0, score))

    def ApplyLearnedConfidencePayoff(self, snapshot, signal):
        if not C.Use_Learned_Confidence_Payoff_Engine:
            return
        payoff = self.LearnedPayoffScore(snapshot, signal)
        signal.learned_payoff_score = payoff
        if payoff >= C.Learned_Confidence_APlus_Grade_Min:
            signal.learned_quality_grade = "A+"
            signal.learned_exit_profile = "RUNNER"
            if C.Learned_Confidence_Adjust_Exits:
                signal.risk_reward_ratio = MathMin(C.Learned_Confidence_Max_RR, signal.risk_reward_ratio + C.Learned_Confidence_APlus_RR_Bonus)
                signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, C.Learned_Confidence_APlus_Max_Bars)
            signal.trade_management_mode = signal.trade_management_mode + "_Q_APLUS"
        elif payoff >= C.Learned_Confidence_A_Grade_Min and self.LearnedMovementPotentialScore(snapshot, signal) >= C.Learned_Confidence_Min_Movement_For_A:
            signal.learned_quality_grade = "A"
            signal.learned_exit_profile = "EXPAND"
            if C.Learned_Confidence_Adjust_Exits:
                signal.risk_reward_ratio = MathMin(C.Learned_Confidence_Max_RR, signal.risk_reward_ratio + C.Learned_Confidence_A_RR_Bonus)
                signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, C.Learned_Confidence_A_Max_Bars)
            signal.trade_management_mode = signal.trade_management_mode + "_Q_A"
        elif payoff >= C.Learned_Confidence_B_Grade_Min:
            signal.learned_quality_grade = "B"
            signal.learned_exit_profile = "BASE"
            if C.Learned_Confidence_Adjust_Exits:
                signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_Confidence_B_RR_Cap)
            signal.trade_management_mode = signal.trade_management_mode + "_Q_B"
        else:
            signal.learned_quality_grade = "C"
            signal.learned_exit_profile = "DEFEND"
            if C.Learned_Confidence_Adjust_Exits:
                signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, MathMin(C.Learned_Confidence_C_RR_Cap, C.Learned_Confidence_Low_MFE_Defense_Cap))
                signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 2)
            signal.trade_management_mode = signal.trade_management_mode + "_Q_C"

    def ApplyLearnedContinuationCapture(self, snapshot, signal):
        if not C.Use_Learned_Continuation_Capture:
            return
        growth = StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0
        candidate_mode = self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ") or self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER") or self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER")
        if not growth or not candidate_mode:
            return
        payoff = (signal.learned_payoff_score if signal.learned_payoff_score > 0.0 else self.LearnedPayoffScore(snapshot, signal))
        movement = self.LearnedMovementPotentialScore(snapshot, signal)
        continuation_quality = payoff >= C.Learned_Continuation_Min_Payoff and movement >= C.Learned_Continuation_Min_Movement and signal.directional_di_separation >= C.Learned_Continuation_Min_DI and signal.trade_directional_momentum_atr >= C.Learned_Continuation_Min_Momentum_ATR and snapshot.breakout_efficiency >= C.Learned_Continuation_Min_Breakout_Efficiency and snapshot.range_compression_ratio <= C.Learned_Continuation_Max_Range_Compression and snapshot.tick_volume_ratio <= C.Learned_Continuation_Max_TickVolume_Ratio and (signal.learned_strength_tier == "POWER" or signal.learned_strength_tier == "QUALITY")
        if not continuation_quality:
            return
        if signal.learned_quality_grade == "A+" or signal.learned_strength_tier == "POWER":
            signal.risk_reward_ratio = MathMax(signal.risk_reward_ratio, C.Learned_Continuation_APlus_RR)
            signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, C.Learned_Continuation_APlus_Max_Bars)
            signal.trade_management_mode = signal.trade_management_mode + "_CONT_RUN"
        else:
            signal.risk_reward_ratio = MathMax(signal.risk_reward_ratio, C.Learned_Continuation_A_RR)
            signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, C.Learned_Continuation_Max_Bars)
            signal.trade_management_mode = signal.trade_management_mode + "_CONT"
        signal.min_progress_r = MathMax(signal.min_progress_r, C.Learned_Continuation_TimeStop_Min_Progress_R)

    def LearnedShadowRecoveryPass(self, snapshot, signal):
        if not C.Use_Learned_Shadow_Recovery:
            return False
        if snapshot.trigger_hour != C.Learned_Shadow_Recovery_Target_Hour:
            return False
        if not self.ModeHasBase(signal.trade_management_mode, C.Learned_Shadow_Recovery_Mode_Prefix):
            return False
        if signal.setup_quality_score < C.Learned_Shadow_Recovery_Min_Setup_Quality:
            return False
        if signal.scalping_opportunity_score < C.Learned_Shadow_Recovery_Min_Scalping_Score:
            return False
        if signal.directional_di_separation < C.Learned_Shadow_Recovery_Min_DI_Separation:
            return False
        if signal.trade_directional_momentum_atr < C.Learned_Shadow_Recovery_Min_Momentum_ATR:
            return False
        signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_Shadow_Recovery_RR_Cap)
        signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, C.Learned_Shadow_Recovery_Max_Bars)
        signal.risk_multiplier *= C.Learned_Shadow_Recovery_Risk_Bias
        signal.trade_management_mode = signal.trade_management_mode + "_SH_RECOVERY"
        return True

    def ApplyLearnedLongHorizonAdaptation(self, snapshot, signal):
        if not C.Use_Learned_Long_Horizon_Adaptation:
            return
        fragility = self.LearnedLongHorizonFragilityScore(snapshot, signal)
        opportunity = self.LearnedLongHorizonOpportunityScore(snapshot, signal)
        if C.Use_Learned_Long_Horizon_Smooth_Mode:
            fragility_weight = self.SmoothStep(fragility, C.Learned_LongHorizon_Smooth_Caution_Start, C.Learned_LongHorizon_Smooth_Weak_Full)
            opportunity_weight = self.SmoothStep(opportunity, C.Learned_LongHorizon_Smooth_Favorable_Start, C.Learned_LongHorizon_Smooth_Favorable_Full)
            rr_cap = C.Learned_LongHorizon_Caution_RR_Cap - (C.Learned_LongHorizon_Caution_RR_Cap - C.Learned_LongHorizon_Weak_RR_Cap) * fragility_weight
            rr_bonus = C.Learned_LongHorizon_Favorable_RR_Bonus * opportunity_weight * (1.0 - fragility_weight)
            if fragility_weight > 0.0:
                signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, rr_cap)
            if rr_bonus > 0.0:
                signal.risk_reward_ratio = MathMin(C.Learned_LongHorizon_Max_RR, signal.risk_reward_ratio + rr_bonus)
            if fragility_weight >= 0.70:
                signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 2)
                signal.trade_management_mode = signal.trade_management_mode + "_LH_DEF"
            elif fragility_weight >= 0.25:
                signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 3)
                signal.trade_management_mode = signal.trade_management_mode + "_LH_CAUTION"
            elif opportunity_weight >= 0.35:
                signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, 4)
                signal.trade_management_mode = signal.trade_management_mode + "_LH_GROWTH"
            return
        if fragility >= C.Learned_LongHorizon_WeakRegime_Score:
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_LongHorizon_Weak_RR_Cap)
            signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 2)
            signal.trade_management_mode = signal.trade_management_mode + "_LH_DEF"
        elif fragility >= C.Learned_LongHorizon_Caution_Score:
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_LongHorizon_Caution_RR_Cap)
            signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 3)
            signal.trade_management_mode = signal.trade_management_mode + "_LH_CAUTION"
        elif opportunity >= C.Learned_LongHorizon_Favorable_Score:
            signal.risk_reward_ratio = MathMin(C.Learned_LongHorizon_Max_RR, signal.risk_reward_ratio + C.Learned_LongHorizon_Favorable_RR_Bonus)
            signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, 4)
            signal.trade_management_mode = signal.trade_management_mode + "_LH_GROWTH"

    def ApplyLearnedRiskMultiplier(self, snapshot, signal):
        if not C.Use_Learned_Risk_Scaling:
            signal.risk_multiplier = 1.0
            return
        multiplier = 1.0
        if C.Use_Learned_Strength_Score:
            if signal.learned_strength_tier == "POWER":
                multiplier = C.Learned_Power_Strength_Risk_Multiplier
            elif signal.learned_strength_tier == "QUALITY":
                multiplier = C.Learned_Quality_Strength_Risk_Multiplier
            elif signal.learned_strength_tier == "BASE":
                multiplier = C.Learned_Base_Strength_Risk_Multiplier
            else:
                multiplier = C.Learned_Weak_Strength_Risk_Multiplier
            if signal.entry_model == "RSI_EMA200_PULLBACK":
                multiplier *= C.Learned_RSI_Risk_Multiplier
        elif self.ModeStartsWith(signal.trade_management_mode, "LEARNED_RSI_BASE") or self.ModeStartsWith(signal.trade_management_mode, "LEARNED_RSI_POWER"):
            multiplier = C.Learned_RSI_Risk_Multiplier
        elif self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"):
            multiplier = C.Learned_STMACD_H9_Freq_Risk_Multiplier
        elif self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER"):
            multiplier = C.Learned_STMACD_H9_Power_Risk_Multiplier
        elif self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER"):
            multiplier = C.Learned_STMACD_H15_Power_Risk_Multiplier
        elif self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"):
            multiplier = C.Learned_STMACD_Defensive_Risk_Multiplier
        elif self.ModeStartsWith(signal.trade_management_mode, "LEARNED_INSTITUTIONAL_BASE") or self.ModeStartsWith(signal.trade_management_mode, "LEARNED_INSTITUTIONAL_POWER"):
            multiplier = C.Institutional_Risk_Multiplier
        if C.Use_Learned_Edge_Risk_Bias:
            if self.ModeMatchesEdgeBias(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"):
                multiplier *= C.Learned_STMACD_H9_Freq_Edge_Risk_Bias
            elif self.ModeMatchesEdgeBias(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER"):
                multiplier *= C.Learned_STMACD_H9_Power_Edge_Risk_Bias
            elif self.ModeMatchesEdgeBias(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER"):
                multiplier *= C.Learned_STMACD_H15_Power_Edge_Risk_Bias
            elif self.ModeMatchesEdgeBias(signal.trade_management_mode, "LEARNED_STMACD_H15_LATE_PROTECT"):
                multiplier *= C.Learned_STMACD_H15_Late_Edge_Risk_Bias
            elif self.ModeMatchesEdgeBias(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"):
                multiplier *= C.Learned_STMACD_Defensive_Edge_Risk_Bias
            if snapshot.trigger_hour == 15 and snapshot.trigger_minute >= C.Learned_STMACD_Hour15_Late_Minute:
                multiplier = MathMin(multiplier, C.Learned_Quality_Strength_Risk_Multiplier)
        if C.Use_Learned_Context_Adaptation:
            if (self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ") or self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER")) and signal.learned_context_tier == "HOSTILE":
                multiplier *= C.Learned_H9_Hostile_Risk_Bias
            elif (self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ") or self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER")) and signal.learned_context_tier == "FAVORABLE":
                multiplier *= C.Learned_H9_Favorable_Risk_Bias
        if C.Use_Learned_MultiDay_Context:
            directional_daily = (snapshot.daily_return_atr if signal.direction == SIGNAL_LONG else -snapshot.daily_return_atr)
            directional_weekly = (snapshot.weekly_return_atr if signal.direction == SIGNAL_LONG else -snapshot.weekly_return_atr)
            h9_mode = self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ") or self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER")
            if h9_mode and (directional_daily <= C.Learned_MultiDay_Hostile_Direction_ATR or directional_weekly <= C.Learned_MultiDay_Hostile_Direction_ATR):
                multiplier *= C.Learned_MultiDay_Hostile_Risk_Bias
            elif h9_mode and directional_daily >= C.Learned_MultiDay_Favorable_Direction_ATR and directional_weekly >= 0.0:
                multiplier *= C.Learned_MultiDay_Favorable_Risk_Bias
        if C.Use_Learned_Hour_Conviction_Bias:
            if self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER"):
                multiplier *= C.Learned_Hour15_Power_Risk_Bias
            elif self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_H15_LATE_PROTECT") or snapshot.trigger_hour == 16:
                multiplier *= C.Learned_Hour16_Late_Risk_Bias
            elif snapshot.trigger_hour == 10:
                multiplier *= C.Learned_Hour10_Risk_Bias
            elif snapshot.trigger_hour == 9:
                multiplier *= C.Learned_Hour9_Risk_Bias
        if C.Use_Learned_Regime_Hostility:
            if signal.learned_hostility_tier == "EXTREME" or signal.learned_hostility_tier == "HOSTILE":
                multiplier *= C.Learned_Regime_Hostile_Risk_Bias
            elif signal.learned_hostility_tier == "CAUTION":
                multiplier *= C.Learned_Regime_Caution_Risk_Bias
            elif signal.learned_hostility_tier == "CLEAR":
                multiplier *= C.Learned_Regime_Clear_Risk_Bias
        if self.InstitutionalConfluencePass(snapshot, signal):
            if C.Use_Learned_Institutional_Quality_Tiers:
                quality = self.InstitutionalConfluenceQualityScore(snapshot, signal)
                if signal.learned_hostility_tier == "HOSTILE" or signal.learned_hostility_tier == "EXTREME":
                    multiplier *= C.Institutional_Quality_Hostile_Risk_Bias
                elif quality >= C.Institutional_Quality_Premium_Score:
                    multiplier *= C.Institutional_Quality_Premium_Risk_Bias
                elif quality >= C.Institutional_Quality_Good_Score:
                    multiplier *= C.Institutional_Quality_Good_Risk_Bias
                else:
                    multiplier *= C.Institutional_Confluence_Risk_Bias
            else:
                multiplier *= C.Institutional_Confluence_Risk_Bias
        if C.Use_Learned_Movement_Potential:
            movement_score = self.LearnedMovementPotentialScore(snapshot, signal)
            if movement_score >= C.Learned_Movement_Elite_Score:
                multiplier *= C.Learned_Movement_Elite_Risk_Bias
            elif movement_score >= C.Learned_Movement_High_Score:
                multiplier *= C.Learned_Movement_High_Risk_Bias
            elif movement_score < C.Learned_Movement_Low_Score:
                multiplier *= C.Learned_Movement_Low_Risk_Bias
        if C.Use_Learned_Loss_Cluster_Dampening:
            mid_flow = self.LearnedMidFlowLossCluster(signal)
            low_momentum = self.LearnedLowMomentumLossCluster(signal)
            if mid_flow and low_momentum:
                multiplier *= C.Learned_LossCluster_Combined_Risk_Bias
            elif mid_flow:
                multiplier *= C.Learned_LossCluster_MidFlow_Risk_Bias
            elif low_momentum:
                multiplier *= C.Learned_LossCluster_LowMomentum_Risk_Bias
        if C.Use_Learned_Long_Horizon_Adaptation:
            fragility = self.LearnedLongHorizonFragilityScore(snapshot, signal)
            opportunity = self.LearnedLongHorizonOpportunityScore(snapshot, signal)
            if C.Use_Learned_Long_Horizon_Smooth_Mode:
                fragility_weight = self.SmoothStep(fragility, C.Learned_LongHorizon_Smooth_Caution_Start, C.Learned_LongHorizon_Smooth_Weak_Full)
                opportunity_weight = self.SmoothStep(opportunity, C.Learned_LongHorizon_Smooth_Favorable_Start, C.Learned_LongHorizon_Smooth_Favorable_Full) * (1.0 - fragility_weight)
                defensive_bias = 1.0 - (1.0 - C.Learned_LongHorizon_Weak_Risk_Bias) * fragility_weight
                opportunity_bias = 1.0 + (C.Learned_LongHorizon_Favorable_Risk_Bias - 1.0) * opportunity_weight
                multiplier *= defensive_bias * opportunity_bias
            elif fragility >= C.Learned_LongHorizon_WeakRegime_Score:
                multiplier *= C.Learned_LongHorizon_Weak_Risk_Bias
            elif fragility >= C.Learned_LongHorizon_Caution_Score:
                multiplier *= C.Learned_LongHorizon_Caution_Risk_Bias
            elif opportunity >= C.Learned_LongHorizon_Favorable_Score:
                multiplier *= C.Learned_LongHorizon_Favorable_Risk_Bias
        if C.Use_Learned_Conviction_Allocation:
            conviction = (signal.learned_conviction_score if signal.learned_conviction_score > 0.0 else self.LearnedConvictionScore(snapshot, signal))
            if conviction < C.Learned_Conviction_Defend_Score:
                multiplier *= C.Learned_Conviction_Defend_Risk_Bias
            elif conviction >= C.Learned_Conviction_Prime_Score:
                multiplier *= C.Learned_Conviction_Prime_Risk_Bias
            elif conviction >= C.Learned_Conviction_Press_Score:
                multiplier *= C.Learned_Conviction_Press_Risk_Bias
        if C.Use_Learned_Defensive_Afternoon_Dampening and snapshot.trigger_hour >= C.Learned_Defensive_Afternoon_Start_Hour and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"):
            multiplier *= C.Learned_Defensive_Afternoon_Risk_Bias
            signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_Defensive_Afternoon_RR_Cap)
            signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 2)
        if C.Use_Learned_Segment_Edge_Allocation:
            if self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER") and StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0:
                multiplier *= C.Learned_Segment_H15Power_Growth_Risk_Bias
                signal.risk_reward_ratio = MathMin(C.Learned_Segment_Max_RR, signal.risk_reward_ratio + C.Learned_Segment_H15Power_Growth_RR_Bonus)
            elif self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ") and StringFind(signal.trade_management_mode, "_LH_CAUTION") >= 0:
                multiplier *= C.Learned_Segment_H9Freq_Caution_Risk_Bias
                signal.risk_reward_ratio = MathMin(C.Learned_Segment_Max_RR, signal.risk_reward_ratio + C.Learned_Segment_H9Freq_Caution_RR_Bonus)
            elif self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE") and StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0:
                multiplier *= C.Learned_Segment_Defensive_Growth_Risk_Bias
                signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_Segment_Defensive_Growth_RR_Cap)
                signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 3)
            elif self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER") and StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0:
                multiplier *= C.Learned_Segment_H9Power_Growth_Risk_Bias
                signal.risk_reward_ratio = MathMin(signal.risk_reward_ratio, C.Learned_Segment_H9Power_Growth_RR_Cap)
                signal.max_bars_in_trade = MathMin(signal.max_bars_in_trade, 3)
            if signal.setup_quality_score >= C.Learned_Segment_Setup_Mid_Min and signal.setup_quality_score <= C.Learned_Segment_Setup_Mid_Max:
                multiplier *= C.Learned_Segment_Setup_Mid_Risk_Bias
            if signal.direction == SIGNAL_SHORT:
                multiplier *= C.Learned_Segment_Short_Risk_Bias
        if C.Use_Learned_Confidence_Payoff_Engine:
            if signal.learned_quality_grade == "A+":
                multiplier *= C.Learned_Confidence_APlus_Risk_Bias
            elif signal.learned_quality_grade == "A":
                multiplier *= C.Learned_Confidence_A_Risk_Bias
            elif signal.learned_quality_grade == "B":
                multiplier *= C.Learned_Confidence_B_Risk_Bias
            elif signal.learned_quality_grade == "C":
                multiplier *= C.Learned_Confidence_C_Risk_Bias
        if C.Use_Learned_Segment_Quality_Allocation and signal.learned_quality_grade != "":
            growth = StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0
            caution = StringFind(signal.trade_management_mode, "_LH_CAUTION") >= 0
            if growth and signal.learned_quality_grade == "B" and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"):
                multiplier *= C.Learned_SQ_Defensive_Growth_B_Risk_Bias
            elif growth and signal.learned_quality_grade == "B" and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER"):
                multiplier *= C.Learned_SQ_H15Power_Growth_B_Risk_Bias
            elif growth and signal.learned_quality_grade == "A" and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"):
                multiplier *= C.Learned_SQ_H9Freq_Growth_A_Risk_Bias
            elif growth and signal.learned_quality_grade == "A+" and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"):
                multiplier *= C.Learned_SQ_H9Freq_Growth_APlus_Risk_Bias
            elif growth and signal.learned_quality_grade == "A" and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER"):
                multiplier *= C.Learned_SQ_H9Power_Growth_A_Risk_Bias
            elif growth and signal.learned_quality_grade == "B" and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER"):
                multiplier *= C.Learned_SQ_H9Power_Growth_B_Risk_Bias
            elif growth and signal.learned_quality_grade == "C" and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"):
                multiplier *= C.Learned_SQ_H9Freq_Growth_C_Risk_Bias
            elif growth and signal.learned_quality_grade == "A+" and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"):
                multiplier *= C.Learned_SQ_Defensive_Growth_APlus_Risk_Bias
            elif growth and signal.learned_quality_grade == "A+" and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_LATE_PROTECT"):
                multiplier *= C.Learned_SQ_H15Late_Growth_APlus_Risk_Bias
            elif caution and signal.learned_quality_grade == "B" and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"):
                multiplier *= C.Learned_SQ_Defensive_Caution_B_Risk_Bias
        if C.Use_Learned_Strength_Segment_Allocation and signal.learned_quality_grade != "" and signal.learned_strength_tier != "":
            growth = StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0
            if growth and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"):
                if signal.learned_strength_tier == "BASE" and signal.learned_quality_grade == "A":
                    multiplier *= C.Learned_SS_H9Freq_Growth_Base_A_Risk_Bias
                elif signal.learned_strength_tier == "QUALITY" and signal.learned_quality_grade == "A":
                    multiplier *= C.Learned_SS_H9Freq_Growth_Quality_A_Risk_Bias
                elif signal.learned_strength_tier == "QUALITY" and signal.learned_quality_grade == "A+":
                    multiplier *= C.Learned_SS_H9Freq_Growth_Quality_APlus_Risk_Bias
                elif signal.learned_strength_tier == "BASE" and signal.learned_quality_grade == "A+":
                    multiplier *= C.Learned_SS_H9Freq_Growth_Base_APlus_Risk_Bias
            if growth and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER"):
                if signal.learned_strength_tier == "QUALITY" and signal.learned_quality_grade == "B":
                    multiplier *= C.Learned_SS_H9Power_Growth_Quality_B_Risk_Bias
                elif signal.learned_strength_tier == "QUALITY" and signal.learned_quality_grade == "A+":
                    multiplier *= C.Learned_SS_H9Power_Growth_Quality_APlus_Risk_Bias
                elif signal.learned_strength_tier == "POWER" and signal.learned_quality_grade == "A+":
                    multiplier *= C.Learned_SS_H9Power_Growth_Power_APlus_Risk_Bias
            if growth and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"):
                if signal.learned_strength_tier == "QUALITY" and signal.learned_quality_grade == "A":
                    multiplier *= C.Learned_SS_Defensive_Growth_Quality_A_Risk_Bias
                elif signal.learned_strength_tier == "BASE" and signal.learned_quality_grade == "A":
                    multiplier *= C.Learned_SS_Defensive_Growth_Base_A_Risk_Bias
                elif signal.learned_strength_tier == "QUALITY" and signal.learned_quality_grade == "A+":
                    multiplier *= C.Learned_SS_Defensive_Growth_Quality_APlus_Risk_Bias
                elif signal.learned_strength_tier == "BASE" and signal.learned_quality_grade == "A+":
                    multiplier *= C.Learned_SS_Defensive_Growth_Base_APlus_Risk_Bias
            if growth and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_LATE_PROTECT") and signal.learned_strength_tier == "QUALITY" and signal.learned_quality_grade == "A+":
                multiplier *= C.Learned_SS_H15Late_Growth_Quality_APlus_Risk_Bias
            if growth and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H15_POWER") and signal.learned_strength_tier == "POWER" and signal.learned_quality_grade == "A+":
                multiplier *= C.Learned_SS_H15Power_Growth_Power_APlus_Risk_Bias
        if C.Use_Learned_Evidence_Calibration and signal.learned_quality_grade != "" and signal.learned_strength_tier != "":
            growth = StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0
            caution = StringFind(signal.trade_management_mode, "_LH_CAUTION") >= 0
            if growth and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ") and signal.learned_strength_tier == "POWER" and signal.learned_quality_grade == "A+":
                multiplier *= C.Learned_EC_H9Freq_Growth_Power_APlus_Risk_Bias
            elif growth and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_POWER") and signal.learned_strength_tier == "QUALITY" and signal.learned_quality_grade == "A":
                multiplier *= C.Learned_EC_H9Power_Growth_Quality_A_Risk_Bias
            elif caution and self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE") and signal.learned_strength_tier == "BASE" and signal.learned_quality_grade == "C":
                multiplier *= C.Learned_EC_Defensive_Caution_Base_C_Risk_Bias
        if C.Use_Final_Evidence_Risk_Allocation:
            if signal.learned_quality_grade == "A+" and signal.learned_strength_tier == "POWER":
                multiplier *= C.Final_Evidence_APlus_Power_Risk_Bias
            elif signal.learned_quality_grade == "A+" and signal.learned_strength_tier == "BASE":
                multiplier *= C.Final_Evidence_APlus_Base_Risk_Bias
            elif signal.learned_quality_grade == "B" and signal.learned_strength_tier == "QUALITY":
                multiplier *= C.Final_Evidence_B_Quality_Risk_Bias
            elif signal.learned_quality_grade == "C" and signal.learned_strength_tier == "BASE":
                multiplier *= C.Final_Evidence_C_Base_Risk_Bias
        if C.Use_Short_APlus_Mode_Dampening and signal.direction == SIGNAL_SHORT and signal.learned_quality_grade == "A+" and StringFind(signal.trade_management_mode, "_LH_GROWTH") >= 0:
            if self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"):
                multiplier *= C.Short_APlus_Defensive_Growth_Risk_Bias
            elif self.ModeHasBase(signal.trade_management_mode, "LEARNED_STMACD_H9_FREQ"):
                multiplier *= C.Short_APlus_H9Freq_Growth_Risk_Bias
        if C.Use_Hour15_Directional_Risk_Reallocation and snapshot.trigger_hour == 15:
            if signal.direction == SIGNAL_LONG:
                multiplier *= C.Hour15_Long_Risk_Bias
            elif signal.direction == SIGNAL_SHORT:
                multiplier *= C.Hour15_Short_Risk_Bias
        if C.Use_Hour9_Directional_Risk_Reallocation and snapshot.trigger_hour == 9:
            if signal.direction == SIGNAL_LONG:
                multiplier *= C.Hour9_Long_Risk_Bias
            elif signal.direction == SIGNAL_SHORT:
                multiplier *= C.Hour9_Short_Risk_Bias
        if C.Use_Empirical_Grade_A_Dampening and signal.entry_model == "SUPERTREND_MACD" and signal.learned_quality_grade == "A":
            multiplier *= C.Empirical_Grade_A_Risk_Bias
        if C.Use_STMACD_Risk_Calibration_Band and signal.entry_model == "SUPERTREND_MACD":
            min_risk = MathMax(0.0, C.STMACD_Min_Risk_Multiplier)
            max_risk = MathMax(min_risk, C.STMACD_Max_Risk_Multiplier)
            multiplier = MathMax(min_risk, MathMin(multiplier, max_risk))
        signal.risk_multiplier = MathMin(multiplier, C.Learned_Max_Risk_Multiplier)

    def NeutralQualityPass(self, snapshot, reason):
        if not self.NeutralHourAllowed(snapshot.trigger_hour):
            reason.v = int(BLOCK_SESSION)
            return False
        if C.Neutral_Min_Breakout_Distance_ATR > 0.0 and snapshot.breakout_distance_atr < C.Neutral_Min_Breakout_Distance_ATR:
            reason.v = int(BLOCK_NO_BREAKOUT)
            return False
        if C.Neutral_Min_Impulse_Score > 0.0 and snapshot.impulse_score < C.Neutral_Min_Impulse_Score:
            reason.v = int(BLOCK_CANDLE_GEOMETRY)
            return False
        return True

    def MinuteOfDay(self, value):
        dt = MqlDateTime()
        dt = TimeToStruct(value)
        return dt.hour * 60 + dt.min

    def InTimeWindow(self, current, start, end):
        if start <= end:
            return current >= start and current <= end
        return current >= start or current <= end

    def InSecondSession(self, value):
        if not C.Use_Second_Session_Filter:
            return False
        current = self.MinuteOfDay(value)
        start = C.Session2_Start_Hour * 60 + C.Session2_Start_Minute
        end = C.Session2_End_Hour * 60 + C.Session2_End_Minute
        return self.InTimeWindow(current, start, end)

    def Session2QualityPass(self, snapshot, reason):
        if not self.InSecondSession(snapshot.time):
            return True
        if C.Session2_Max_TickVolume_Ratio > 0.0 and snapshot.tick_volume_ratio > C.Session2_Max_TickVolume_Ratio:
            reason.v = int(BLOCK_EXTREME_VOLATILITY)
            return False
        if C.Session2_Max_Impulse_Score > 0.0 and snapshot.impulse_score > C.Session2_Max_Impulse_Score:
            reason.v = int(BLOCK_CANDLE_GEOMETRY)
            return False
        if C.Session2_Min_Breakout_Distance_ATR > 0.0 and snapshot.breakout_distance_atr < C.Session2_Min_Breakout_Distance_ATR:
            reason.v = int(BLOCK_NO_BREAKOUT)
            return False
        return True

    def SelectAdaptiveDailyProfile(self, hour, profile, min_body, min_expansion, min_volume, max_volume, min_extension, max_extension, min_breakout, max_breakout, max_macro_distance, max_impulse, profile_rr, profile_max_signal_minute, profile_max_bars, profile_min_progress):
        if not C.Use_Adaptive_Daily_Profiles:
            return False
        if self.HourListed(C.Adaptive_Profile1_Hours, hour):
            profile.v = C.Adaptive_Profile1_Name
            min_body.v = C.Adaptive_Profile1_Min_Body_Ratio
            min_expansion.v = C.Adaptive_Profile1_Min_Expansion_ATR
            min_volume.v = C.Adaptive_Profile1_Min_TickVolume_Ratio
            max_volume.v = C.Adaptive_Profile1_Max_TickVolume_Ratio
            min_extension.v = C.Adaptive_Profile1_Min_Extension_ATR
            max_extension.v = C.Adaptive_Profile1_Max_Extension_ATR
            min_breakout.v = C.Adaptive_Profile1_Min_Breakout_Distance_ATR
            max_breakout.v = C.Adaptive_Profile1_Max_Breakout_Distance_ATR
            max_macro_distance.v = C.Adaptive_Profile1_Max_Macro_EMA_Distance_ATR
            max_impulse.v = C.Adaptive_Profile1_Max_Impulse_Score
            profile_rr.v = C.Adaptive_Profile1_Risk_Reward_Ratio
            profile_max_signal_minute.v = C.Adaptive_Profile1_Max_Signal_Minute
            profile_max_bars.v = C.Adaptive_Profile1_Max_Bars_In_Trade
            profile_min_progress.v = C.Adaptive_Profile1_Min_Progress_R
            return True
        if self.HourListed(C.Adaptive_Profile2_Hours, hour):
            profile.v = C.Adaptive_Profile2_Name
            min_body.v = C.Adaptive_Profile2_Min_Body_Ratio
            min_expansion.v = C.Adaptive_Profile2_Min_Expansion_ATR
            min_volume.v = C.Adaptive_Profile2_Min_TickVolume_Ratio
            max_volume.v = C.Adaptive_Profile2_Max_TickVolume_Ratio
            min_extension.v = C.Adaptive_Profile2_Min_Extension_ATR
            max_extension.v = C.Adaptive_Profile2_Max_Extension_ATR
            min_breakout.v = C.Adaptive_Profile2_Min_Breakout_Distance_ATR
            max_breakout.v = C.Adaptive_Profile2_Max_Breakout_Distance_ATR
            max_macro_distance.v = C.Adaptive_Profile2_Max_Macro_EMA_Distance_ATR
            max_impulse.v = C.Adaptive_Profile2_Max_Impulse_Score
            profile_rr.v = C.Adaptive_Profile2_Risk_Reward_Ratio
            profile_max_signal_minute.v = C.Adaptive_Profile2_Max_Signal_Minute
            profile_max_bars.v = C.Adaptive_Profile2_Max_Bars_In_Trade
            profile_min_progress.v = C.Adaptive_Profile2_Min_Progress_R
            return True
        if self.HourListed(C.Adaptive_Profile3_Hours, hour):
            profile.v = C.Adaptive_Profile3_Name
            min_body.v = C.Adaptive_Profile3_Min_Body_Ratio
            min_expansion.v = C.Adaptive_Profile3_Min_Expansion_ATR
            min_volume.v = C.Adaptive_Profile3_Min_TickVolume_Ratio
            max_volume.v = C.Adaptive_Profile3_Max_TickVolume_Ratio
            min_extension.v = C.Adaptive_Profile3_Min_Extension_ATR
            max_extension.v = C.Adaptive_Profile3_Max_Extension_ATR
            min_breakout.v = C.Adaptive_Profile3_Min_Breakout_Distance_ATR
            max_breakout.v = C.Adaptive_Profile3_Max_Breakout_Distance_ATR
            max_macro_distance.v = C.Adaptive_Profile3_Max_Macro_EMA_Distance_ATR
            max_impulse.v = C.Adaptive_Profile3_Max_Impulse_Score
            profile_rr.v = C.Adaptive_Profile3_Risk_Reward_Ratio
            profile_max_signal_minute.v = C.Adaptive_Profile3_Max_Signal_Minute
            profile_max_bars.v = C.Adaptive_Profile3_Max_Bars_In_Trade
            profile_min_progress.v = C.Adaptive_Profile3_Min_Progress_R
            return True
        return False

    def DailyOpportunityPass(self, snapshot, regime, signal):
        direction = SIGNAL_NONE
        if C.Trade_Direction_Filter != SIGNAL_NONE:
            direction = C.Trade_Direction_Filter
        elif regime == REGIME_LONG:
            direction = int(SIGNAL_LONG)
        elif regime == REGIME_SHORT:
            direction = int(SIGNAL_SHORT)
        else:
            direction = (SIGNAL_LONG if snapshot.trigger_close >= snapshot.ema_trigger else SIGNAL_SHORT)
        profile = "DAILY_BASE"
        min_body = C.Daily_Min_Body_Ratio
        min_expansion = C.Daily_Min_Expansion_ATR
        min_volume = C.Daily_Min_TickVolume_Ratio
        max_volume = C.Max_TickVolume_Ratio
        min_extension = C.Daily_Min_Extension_ATR
        max_extension = C.Daily_Max_Extension_ATR
        min_breakout = C.Daily_Min_Breakout_Distance_ATR
        max_breakout = C.Daily_Max_Breakout_Distance_ATR
        max_macro_distance = C.Max_Macro_EMA_Distance_ATR
        max_impulse = C.Max_Impulse_Score
        profile_rr = C.Risk_Reward_Ratio
        profile_max_signal_minute = 59
        profile_max_bars = C.Max_Bars_In_Trade
        profile_min_progress = C.Min_Progress_R
        if C.Use_Adaptive_Daily_Profiles:
            _t1 = Ref(profile)
            _t2 = Ref(min_body)
            _t3 = Ref(min_expansion)
            _t4 = Ref(min_volume)
            _t5 = Ref(max_volume)
            _t6 = Ref(min_extension)
            _t7 = Ref(max_extension)
            _t8 = Ref(min_breakout)
            _t9 = Ref(max_breakout)
            _t10 = Ref(max_macro_distance)
            _t11 = Ref(max_impulse)
            _t12 = Ref(profile_rr)
            _t13 = Ref(profile_max_signal_minute)
            _t14 = Ref(profile_max_bars)
            _t15 = Ref(profile_min_progress)
            _t16 = not self.SelectAdaptiveDailyProfile(snapshot.trigger_hour, _t1, _t2, _t3, _t4, _t5, _t6, _t7, _t8, _t9, _t10, _t11, _t12, _t13, _t14, _t15)
            profile = _t1.v
            min_body = _t2.v
            min_expansion = _t3.v
            min_volume = _t4.v
            max_volume = _t5.v
            min_extension = _t6.v
            max_extension = _t7.v
            min_breakout = _t8.v
            max_breakout = _t9.v
            max_macro_distance = _t10.v
            max_impulse = _t11.v
            profile_rr = _t12.v
            profile_max_signal_minute = _t13.v
            profile_max_bars = _t14.v
            profile_min_progress = _t15.v
            if _t16:
                signal.block_reason = BLOCK_SESSION
                return False
        elif not self.DailyHourAllowed(snapshot.trigger_hour):
            signal.block_reason = BLOCK_SESSION
            return False
        if snapshot.trigger_minute > profile_max_signal_minute:
            signal.block_reason = BLOCK_SESSION
            return False
        scalping_entry = False
        scalping_entry_model = ""
        scalping_score = 0.0
        if C.Use_Scalping_Opportunity_Models:
            scalping_direction = direction
            _t17 = Ref(scalping_direction)
            _t18 = Ref(scalping_entry_model)
            _t19 = Ref(scalping_score)
            scalping_entry = self.SelectScalpingOpportunity(snapshot, _t17, _t18, _t19)
            scalping_direction = _t17.v
            scalping_entry_model = _t18.v
            scalping_score = _t19.v
            if not scalping_entry:
                signal.block_reason = BLOCK_CANDLE_GEOMETRY
                return False
            direction = scalping_direction
        if direction == SIGNAL_NONE:
            signal.block_reason = BLOCK_DIRECTION_FILTER
            return False
        trade_directional_momentum_atr = self.TradeDirectionalMomentum(snapshot, direction)
        setup_quality_score = self.SetupQualityScore(snapshot, direction)
        signal.trade_directional_momentum_atr = trade_directional_momentum_atr
        signal.setup_quality_score = setup_quality_score
        signal.directional_di_separation = self.DirectionalDISeparation(snapshot, direction)
        signal.directional_rsi_bias = self.DirectionalRSIBias(snapshot, direction)
        signal.flow_context_score = self.FlowContextScore(snapshot, direction, setup_quality_score)
        if not scalping_entry and C.Daily_Min_Trade_Directional_Momentum_ATR > 0.0 and trade_directional_momentum_atr < C.Daily_Min_Trade_Directional_Momentum_ATR:
            signal.block_reason = BLOCK_CANDLE_GEOMETRY
            return False
        if C.Daily_Min_Breakout_Efficiency > 0.0 and snapshot.breakout_efficiency < C.Daily_Min_Breakout_Efficiency:
            signal.block_reason = BLOCK_NO_BREAKOUT
            return False
        if not scalping_entry and C.Daily_Min_Setup_Quality_Score > 0.0 and setup_quality_score < C.Daily_Min_Setup_Quality_Score:
            signal.block_reason = BLOCK_CANDLE_GEOMETRY
            return False
        if C.Daily_Max_Range_Compression_Ratio > 0.0 and snapshot.range_compression_ratio > C.Daily_Max_Range_Compression_Ratio:
            signal.block_reason = BLOCK_CANDLE_GEOMETRY
            return False
        if C.Use_Flow_Context_Filter:
            if C.Flow_Min_ADX > 0.0 and snapshot.adx_trigger < C.Flow_Min_ADX:
                signal.block_reason = BLOCK_NEUTRAL_REGIME
                return False
            if C.Flow_Min_DI_Separation > 0.0 and signal.directional_di_separation < C.Flow_Min_DI_Separation:
                signal.block_reason = BLOCK_DIRECTION_FILTER
                return False
            if C.Flow_Min_RSI_Bias > 0.0 and signal.directional_rsi_bias < C.Flow_Min_RSI_Bias:
                signal.block_reason = BLOCK_DIRECTION_FILTER
                return False
            if direction == SIGNAL_LONG and snapshot.rsi_trigger > C.Flow_Max_Long_RSI:
                signal.block_reason = BLOCK_EXCESS_EXTENSION
                return False
            if direction == SIGNAL_SHORT and snapshot.rsi_trigger < C.Flow_Min_Short_RSI:
                signal.block_reason = BLOCK_EXCESS_EXTENSION
                return False
            if C.Flow_Min_Context_Score > 0.0 and signal.flow_context_score < C.Flow_Min_Context_Score:
                signal.block_reason = BLOCK_CANDLE_GEOMETRY
                return False
        if C.Daily_Require_Macro_Direction:
            if direction == SIGNAL_LONG and snapshot.macro_close < snapshot.ema_macro:
                signal.block_reason = BLOCK_DIRECTION_FILTER
                return False
            if direction == SIGNAL_SHORT and snapshot.macro_close > snapshot.ema_macro:
                signal.block_reason = BLOCK_DIRECTION_FILTER
                return False
        if C.Daily_Require_Trigger_EMA_Side:
            if direction == SIGNAL_LONG and snapshot.trigger_close < snapshot.ema_trigger:
                signal.block_reason = BLOCK_CANDLE_GEOMETRY
                return False
            if direction == SIGNAL_SHORT and snapshot.trigger_close > snapshot.ema_trigger:
                signal.block_reason = BLOCK_CANDLE_GEOMETRY
                return False
        effective_min_body = (MathMin(min_body, 0.25) if scalping_entry else min_body)
        effective_min_expansion = (MathMin(min_expansion, 0.35) if scalping_entry else min_expansion)
        if snapshot.body_ratio < effective_min_body or snapshot.expansion_atr < effective_min_expansion:
            signal.block_reason = BLOCK_CANDLE_GEOMETRY
            return False
        if snapshot.impulse_score < C.Daily_Min_Impulse_Score:
            signal.block_reason = BLOCK_CANDLE_GEOMETRY
            return False
        if max_impulse > 0.0 and snapshot.impulse_score > max_impulse:
            signal.block_reason = BLOCK_CANDLE_GEOMETRY
            return False
        effective_min_volume = (MathMin(min_volume, 0.75) if scalping_entry else min_volume)
        if snapshot.tick_volume_ratio < effective_min_volume:
            signal.block_reason = BLOCK_LOW_VOLATILITY
            return False
        if max_volume > 0.0 and snapshot.tick_volume_ratio > max_volume:
            signal.block_reason = BLOCK_EXTREME_VOLATILITY
            return False
        if max_macro_distance > 0.0 and MathAbs(snapshot.macro_ema_distance_atr) > max_macro_distance:
            signal.block_reason = BLOCK_EXCESS_EXTENSION
            return False
        if min_breakout > 0.0 and snapshot.breakout_distance_atr < min_breakout:
            signal.block_reason = BLOCK_NO_BREAKOUT
            return False
        if max_breakout > 0.0 and snapshot.breakout_distance_atr > max_breakout:
            signal.block_reason = BLOCK_EXCESS_EXTENSION
            return False
        if snapshot.extension_atr < min_extension or snapshot.extension_atr > max_extension:
            signal.block_reason = BLOCK_EXCESS_EXTENSION
            return False
        if C.Daily_Min_Trend_Strength_ATR > 0.0 and snapshot.trend_strength_atr < C.Daily_Min_Trend_Strength_ATR:
            signal.block_reason = BLOCK_NEUTRAL_REGIME
            return False
        session2_reason = BLOCK_NONE
        _t20 = Ref(session2_reason)
        _t21 = not self.Session2QualityPass(snapshot, _t20)
        session2_reason = _t20.v
        if _t21:
            signal.block_reason = session2_reason
            return False
        signal.direction = direction
        signal.context_profile = profile
        signal.entry_model = (scalping_entry_model if scalping_entry else "DAILY_BREAKOUT")
        signal.scalping_opportunity_score = scalping_score
        signal.risk_reward_ratio = profile_rr
        signal.max_bars_in_trade = profile_max_bars
        signal.min_progress_r = profile_min_progress
        signal.sl_buffer_atr = C.SL_Buffer_ATR
        signal.trade_management_mode = "PROFILE_FIXED"
        self.ApplyAdaptiveTradeManagement(snapshot, signal)
        self.ApplyEntryModelExitTuning(signal)
        self.ApplyLearnedProductionTuning(snapshot, signal)
        self.ApplyLearnedStrengthTier(snapshot, signal)
        self.ApplyLearnedContextTier(snapshot, signal)
        self.ApplyLearnedContextAdaptation(signal)
        self.ApplyLearnedHourConviction(snapshot, signal)
        self.ApplyLearnedRegimeHostility(snapshot, signal)
        self.ApplyLearnedInstitutionalConfluence(snapshot, signal)
        self.ApplyLearnedMovementPotential(snapshot, signal)
        self.ApplyLearnedLossClusterDampening(signal)
        self.ApplyLearnedLongHorizonAdaptation(snapshot, signal)
        self.ApplyLearnedConvictionAllocation(snapshot, signal)
        self.ApplyLearnedConfidencePayoff(snapshot, signal)
        self.ApplyLearnedContinuationCapture(snapshot, signal)
        self.ApplyRobustQualityScore(signal)
        if C.Use_Hour15_Long_Payoff_Expansion and snapshot.trigger_hour == 15 and signal.direction == SIGNAL_LONG:
            signal.risk_reward_ratio = MathMin(C.Hour15_Long_Max_RR, signal.risk_reward_ratio * C.Hour15_Long_RR_Multiplier)
            signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, C.Hour15_Long_Min_Bars)
            signal.trade_management_mode = signal.trade_management_mode + "_H15X"
        elif C.Use_Hour15_Long_Expansion_Protection and snapshot.trigger_hour == 15 and signal.direction == SIGNAL_LONG:
            signal.trade_management_mode = signal.trade_management_mode + "_H15X"
        if C.Use_Learned_Production_Routing:
            if C.Use_Learned_Strength_Score and C.Learned_Min_Strength_Score > 0.0 and signal.learned_strength_score < C.Learned_Min_Strength_Score:
                if self.LearnedShadowRecoveryPass(snapshot, signal):
                    self.ApplyLearnedRiskMultiplier(snapshot, signal)
                    return True
                signal.block_reason = BLOCK_CANDLE_GEOMETRY
                return False
            if C.Learned_Reject_STMACD_Defensive and self.ModeStartsWith(signal.trade_management_mode, "LEARNED_STMACD_DEFENSIVE"):
                if self.LearnedShadowRecoveryPass(snapshot, signal):
                    self.ApplyLearnedRiskMultiplier(snapshot, signal)
                    return True
                signal.block_reason = BLOCK_CANDLE_GEOMETRY
                return False
            if C.Learned_Reject_RSI_Entries and signal.entry_model == "RSI_EMA200_PULLBACK":
                signal.block_reason = BLOCK_CANDLE_GEOMETRY
                return False
            if signal.entry_model == "RSI_EMA200_PULLBACK" and C.Learned_RSI_Allowed_Strength_Tiers != "" and StringFind("," + C.Learned_RSI_Allowed_Strength_Tiers + ",", "," + signal.learned_strength_tier + ",") < 0:
                signal.block_reason = BLOCK_CANDLE_GEOMETRY
                return False
            if C.Learned_Max_TickVolume_Ratio > 0.0 and snapshot.tick_volume_ratio >= C.Learned_Max_TickVolume_Ratio:
                signal.block_reason = BLOCK_EXTREME_VOLATILITY
                return False
            if C.Learned_Max_ADX > 0.0 and snapshot.adx_trigger >= C.Learned_Max_ADX:
                signal.block_reason = BLOCK_EXTREME_VOLATILITY
                return False
            if C.Learned_Max_EMA200_Distance_ATR > 0.0 and self.DirectionalEMA200Distance(snapshot, signal.direction) >= C.Learned_Max_EMA200_Distance_ATR:
                signal.block_reason = BLOCK_EXCESS_EXTENSION
                return False
        self.ApplyLearnedRiskMultiplier(snapshot, signal)
        return True

    def Evaluate(self, snapshot, regime):
        signal = SignalResult()
        self.ResetSignal(signal)
        if not snapshot.valid:
            signal.block_reason = BLOCK_DATA_INVALID
            return signal
        signal.signal_high = snapshot.trigger_high
        signal.signal_low = snapshot.trigger_low
        signal.body_ratio = snapshot.body_ratio
        signal.expansion_atr = snapshot.expansion_atr
        signal.close_location = snapshot.close_location
        signal.extension_atr = snapshot.extension_atr
        signal.regime_label = CAVB_RegimeToString(regime)
        if C.Use_Daily_Opportunity_Mode:
            if not self.DailyOpportunityPass(snapshot, regime, signal):
                return signal
            signal.valid = True
            signal.block_reason = BLOCK_NONE
            signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction)
            return signal
        neutral_breakout_allowed = (regime == REGIME_NEUTRAL and C.Allow_Neutral_Regime_Breakouts and MathAbs(snapshot.normalized_ema_slope) <= C.Neutral_Max_Slope_ATR)
        if (regime == REGIME_NEUTRAL or regime == REGIME_UNKNOWN) and not neutral_breakout_allowed:
            signal.block_reason = BLOCK_NEUTRAL_REGIME
            return signal
        if snapshot.body_ratio < C.Min_Body_Ratio or snapshot.expansion_atr < C.Min_Expansion_ATR:
            signal.block_reason = BLOCK_CANDLE_GEOMETRY
            return signal
        if C.Max_Expansion_ATR > 0.0 and snapshot.expansion_atr > C.Max_Expansion_ATR:
            signal.block_reason = BLOCK_CANDLE_GEOMETRY
            return signal
        if C.Use_Volume_Filter and snapshot.tick_volume_ratio < C.Min_TickVolume_Ratio:
            signal.block_reason = BLOCK_LOW_VOLATILITY
            return signal
        if C.Max_TickVolume_Ratio > 0.0 and snapshot.tick_volume_ratio > C.Max_TickVolume_Ratio:
            signal.block_reason = BLOCK_EXTREME_VOLATILITY
            return signal
        if C.Max_Impulse_Score > 0.0 and snapshot.impulse_score > C.Max_Impulse_Score:
            signal.block_reason = BLOCK_CANDLE_GEOMETRY
            return signal
        if C.Max_Macro_EMA_Distance_ATR > 0.0 and MathAbs(snapshot.macro_ema_distance_atr) > C.Max_Macro_EMA_Distance_ATR:
            signal.block_reason = BLOCK_EXCESS_EXTENSION
            return signal
        session2_reason = BLOCK_NONE
        _t1 = Ref(session2_reason)
        _t2 = not self.Session2QualityPass(snapshot, _t1)
        session2_reason = _t1.v
        if _t2:
            signal.block_reason = session2_reason
            return signal
        if snapshot.extension_atr < C.Min_Extension_ATR or snapshot.extension_atr > C.Max_Extension_ATR:
            signal.block_reason = BLOCK_EXCESS_EXTENSION
            return signal
        geometry_reason = BLOCK_NONE
        if regime == REGIME_LONG:
            signal.direction = SIGNAL_LONG
            _t3 = Ref(geometry_reason)
            _t4 = not self.LongGeometryPass(snapshot, _t3)
            geometry_reason = _t3.v
            if _t4:
                signal.block_reason = geometry_reason
                return signal
            if not self.BreakoutLongPass(snapshot):
                signal.block_reason = BLOCK_NO_BREAKOUT
                return signal
        elif regime == REGIME_SHORT:
            signal.direction = SIGNAL_SHORT
            _t5 = Ref(geometry_reason)
            _t6 = not self.ShortGeometryPass(snapshot, _t5)
            geometry_reason = _t5.v
            if _t6:
                signal.block_reason = geometry_reason
                return signal
            if not self.BreakoutShortPass(snapshot):
                signal.block_reason = BLOCK_NO_BREAKOUT
                return signal
        elif neutral_breakout_allowed:
            _t7 = Ref(geometry_reason)
            _t8 = not self.NeutralQualityPass(snapshot, _t7)
            geometry_reason = _t7.v
            if _t8:
                signal.block_reason = geometry_reason
                return signal
            long_breakout = self.BreakoutLongPass(snapshot)
            short_breakout = self.BreakoutShortPass(snapshot)
            if C.Trade_Direction_Filter == SIGNAL_LONG:
                short_breakout = False
            if C.Trade_Direction_Filter == SIGNAL_SHORT:
                long_breakout = False
            if long_breakout:
                signal.direction = SIGNAL_LONG
                _t9 = Ref(geometry_reason)
                _t10 = not self.LongGeometryPass(snapshot, _t9)
                geometry_reason = _t9.v
                if _t10:
                    signal.block_reason = geometry_reason
                    return signal
            elif short_breakout:
                signal.direction = SIGNAL_SHORT
                _t11 = Ref(geometry_reason)
                _t12 = not self.ShortGeometryPass(snapshot, _t11)
                geometry_reason = _t11.v
                if _t12:
                    signal.block_reason = geometry_reason
                    return signal
            else:
                signal.block_reason = BLOCK_NO_BREAKOUT
                return signal
        if C.Trade_Direction_Filter != SIGNAL_NONE and signal.direction != C.Trade_Direction_Filter:
            signal.block_reason = BLOCK_DIRECTION_FILTER
            signal.valid = False
            return signal
        signal.valid = True
        signal.block_reason = BLOCK_NONE
        signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction)
        return signal

