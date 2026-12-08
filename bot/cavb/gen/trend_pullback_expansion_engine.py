"""Traducido automaticamente desde TrendPullbackExpansionEngine.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBTrendPullbackExpansionEngine:
    def __init__(self):
        pass

    def HourAllowed(self, hour):
        if StringLen(C.Trend_Pullback_Expansion_Allowed_Hours) <= 0:
            return True
        normalized = "," + C.Trend_Pullback_Expansion_Allowed_Hours + ","
        normalized = normalized.replace(" ", "")
        return StringFind(normalized, "," + IntegerToString(hour) + ",") >= 0

    def EvaluateShadow(self, snapshot):
        signal = SignalResult()
        signal.reset()
        signal.valid = False
        signal.direction = SIGNAL_NONE
        signal.block_reason = BLOCK_DIRECTION_FILTER
        if not C.Use_Trend_Pullback_Expansion_Shadow or not snapshot.valid or snapshot.atr_trigger <= 0.0:
            return signal
        if snapshot.adx_trigger < C.Trend_Pullback_Expansion_Min_ADX or (C.Trend_Pullback_Expansion_Max_ADX > 0.0 and snapshot.adx_trigger > C.Trend_Pullback_Expansion_Max_ADX) or snapshot.tick_volume_ratio < C.Trend_Pullback_Expansion_Min_Volume_Ratio or snapshot.tick_volume_ratio > C.Trend_Pullback_Expansion_Max_Volume_Ratio or (C.Trend_Pullback_Expansion_Max_Bollinger_Width_ATR > 0.0 and snapshot.bollinger_width_atr > C.Trend_Pullback_Expansion_Max_Bollinger_Width_ATR) or snapshot.expansion_atr > C.Trend_Pullback_Expansion_Max_Expansion_ATR:
            return signal
        tolerance = snapshot.atr_trigger * C.Trend_Pullback_Expansion_EMA_Tolerance_ATR
        long_trend = snapshot.ema_alignment_score > 0.0
        short_trend = snapshot.ema_alignment_score < 0.0
        long_touch_20 = snapshot.trigger_low <= snapshot.ema_trigger + tolerance and snapshot.trigger_close > snapshot.ema_trigger
        long_touch_50 = snapshot.trigger_low <= snapshot.ema50_trigger + tolerance and snapshot.trigger_close > snapshot.ema50_trigger
        short_touch_20 = snapshot.trigger_high >= snapshot.ema_trigger - tolerance and snapshot.trigger_close < snapshot.ema_trigger
        short_touch_50 = snapshot.trigger_high >= snapshot.ema50_trigger - tolerance and snapshot.trigger_close < snapshot.ema50_trigger
        bullish_recovery = snapshot.trigger_close > snapshot.trigger_open and snapshot.close_location >= 0.55
        bearish_recovery = snapshot.trigger_close < snapshot.trigger_open and snapshot.close_location <= 0.45
        if long_trend and (long_touch_20 or long_touch_50) and bullish_recovery and snapshot.rsi_trigger >= C.Trend_Pullback_Expansion_Long_RSI_Min and snapshot.rsi_trigger <= C.Trend_Pullback_Expansion_Long_RSI_Max:
            signal.direction = SIGNAL_LONG
        elif short_trend and (short_touch_20 or short_touch_50) and bearish_recovery and snapshot.rsi_trigger >= C.Trend_Pullback_Expansion_Short_RSI_Min and snapshot.rsi_trigger <= C.Trend_Pullback_Expansion_Short_RSI_Max:
            signal.direction = SIGNAL_SHORT
        else:
            return signal
        if C.Trend_Pullback_Expansion_Direction_Filter != SIGNAL_NONE and signal.direction != C.Trend_Pullback_Expansion_Direction_Filter:
            signal.direction = SIGNAL_NONE
            return signal
        directional_structure = (snapshot.market_structure_score if signal.direction == SIGNAL_LONG else -snapshot.market_structure_score)
        if directional_structure < C.Trend_Pullback_Expansion_Min_Directional_Structure:
            return signal
        directional_di = (snapshot.plus_di_trigger - snapshot.minus_di_trigger if signal.direction == SIGNAL_LONG else snapshot.minus_di_trigger - snapshot.plus_di_trigger)
        directional_momentum = (snapshot.two_bar_momentum_atr if signal.direction == SIGNAL_LONG else -snapshot.two_bar_momentum_atr)
        ema50_distance = MathAbs(snapshot.trigger_close - snapshot.ema50_trigger) / snapshot.atr_trigger
        signal.valid = True
        signal.block_reason = BLOCK_NONE
        signal.signal_high = snapshot.trigger_high
        signal.signal_low = snapshot.trigger_low
        signal.body_ratio = snapshot.body_ratio
        signal.expansion_atr = snapshot.expansion_atr
        signal.close_location = snapshot.close_location
        signal.extension_atr = snapshot.extension_atr
        signal.trade_directional_momentum_atr = directional_momentum
        signal.setup_quality_score = 2.0 + MathMax(0.0, directional_di) / 25.0 + MathMax(0.0, directional_structure) * 0.50 + MathMax(0.0, directional_momentum) * 0.50 + MathMax(0.0, 1.0 - ema50_distance) * 0.40
        signal.directional_di_separation = directional_di
        signal.directional_rsi_bias = ((snapshot.rsi_trigger - 50.0) / 50.0 if signal.direction == SIGNAL_LONG else (50.0 - snapshot.rsi_trigger) / 50.0)
        signal.flow_context_score = snapshot.flow_pressure_score
        signal.entry_model = "TREND_PULLBACK_EXPANSION"
        signal.scalping_opportunity_score = signal.setup_quality_score
        signal.trade_management_mode = "SHADOW_TREND_PULLBACK_EMA20_50"
        signal.sl_buffer_atr = C.Trend_Pullback_Expansion_SL_Buffer_ATR
        signal.risk_multiplier = MathMax(0.0, C.Trend_Pullback_Expansion_Risk_Multiplier)
        signal.risk_reward_ratio = C.Trend_Pullback_Expansion_RR
        signal.trigger_hour = snapshot.trigger_hour
        signal.max_bars_in_trade = C.Trend_Pullback_Expansion_Max_Bars
        signal.context_profile = "TREND_PULLBACK_SHADOW"
        signal.regime_label = ("TREND_UP_PULLBACK" if signal.direction == SIGNAL_LONG else "TREND_DOWN_PULLBACK")
        signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction) + "_TPX"
        return signal

    def EvaluateEntry(self, snapshot):
        signal = SignalResult()
        signal.reset()
        signal.valid = False
        signal.direction = SIGNAL_NONE
        signal.block_reason = BLOCK_DIRECTION_FILTER
        if not C.Enable_Trend_Pullback_Expansion_Entries or not self.HourAllowed(snapshot.trigger_hour):
            return signal
        signal = self.EvaluateShadow(snapshot)
        if signal.valid:
            signal.trade_management_mode = "TREND_PULLBACK_EMA20_50_EXPANSION"
            signal.context_profile = "TREND_PULLBACK_EXPANSION"
        return signal

