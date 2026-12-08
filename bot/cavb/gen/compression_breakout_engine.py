"""Traducido automaticamente desde CompressionBreakoutEngine.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBCompressionBreakoutEngine:
    def __init__(self):
        pass

    def HourAllowed(self, hour):
        if StringLen(C.Compression_Allowed_Hours) <= 0:
            return True
        normalized = "," + C.Compression_Allowed_Hours + ","
        normalized = normalized.replace(" ", "")
        return StringFind(normalized, "," + IntegerToString(hour) + ",") >= 0

    def EvaluateShadow(self, snapshot):
        signal = SignalResult()
        signal.reset()
        signal.valid = False
        signal.direction = SIGNAL_NONE
        signal.block_reason = BLOCK_NO_BREAKOUT
        if not C.Use_Compression_Breakout_Shadow or not snapshot.valid or not self.HourAllowed(snapshot.trigger_hour):
            return signal
        compressed = snapshot.bollinger_width_atr > 0.0 and snapshot.bollinger_width_atr <= C.Compression_Max_Bollinger_Width_ATR and snapshot.range_compression_ratio > 0.0 and snapshot.range_compression_ratio <= C.Compression_Max_Range_Ratio
        impulse = snapshot.breakout_distance_atr >= C.Compression_Min_Breakout_ATR and snapshot.expansion_atr >= C.Compression_Min_Expansion_ATR and snapshot.body_ratio >= C.Compression_Min_Body_Ratio and snapshot.tick_volume_ratio >= C.Compression_Min_TickVolume_Ratio and (C.Compression_Max_TickVolume_Ratio <= 0.0 or snapshot.tick_volume_ratio <= C.Compression_Max_TickVolume_Ratio) and (C.Compression_Min_ADX <= 0.0 or snapshot.adx_trigger >= C.Compression_Min_ADX) and (C.Compression_Max_ADX <= 0.0 or snapshot.adx_trigger <= C.Compression_Max_ADX)
        if not compressed or not impulse:
            return signal
        if snapshot.trigger_close > snapshot.breakout_high and snapshot.close_location >= 0.62:
            signal.direction = SIGNAL_LONG
        elif snapshot.trigger_close < snapshot.breakout_low and snapshot.close_location <= 0.38:
            signal.direction = SIGNAL_SHORT
        else:
            return signal
        if C.Compression_Direction_Filter != SIGNAL_NONE and signal.direction != C.Compression_Direction_Filter:
            signal.direction = SIGNAL_NONE
            return signal
        directional_ema = (snapshot.ema_alignment_score if signal.direction == SIGNAL_LONG else -snapshot.ema_alignment_score)
        if C.Compression_Require_EMA_Alignment and directional_ema < 0.0:
            return signal
        directional_structure = (snapshot.market_structure_score if signal.direction == SIGNAL_LONG else -snapshot.market_structure_score)
        signal.setup_quality_score = snapshot.breakout_distance_atr + snapshot.expansion_atr + snapshot.body_ratio + MathMin(snapshot.tick_volume_ratio, 2.0) * 0.25 + MathMax(0.0, directional_structure) * 0.50 + MathMax(0.0, directional_ema) * 0.35
        signal.valid = True
        signal.block_reason = BLOCK_NONE
        signal.signal_high = snapshot.trigger_high
        signal.signal_low = snapshot.trigger_low
        signal.body_ratio = snapshot.body_ratio
        signal.expansion_atr = snapshot.expansion_atr
        signal.close_location = snapshot.close_location
        signal.extension_atr = snapshot.extension_atr
        signal.trade_directional_momentum_atr = (snapshot.two_bar_momentum_atr if signal.direction == SIGNAL_LONG else -snapshot.two_bar_momentum_atr)
        signal.directional_di_separation = (snapshot.plus_di_trigger - snapshot.minus_di_trigger if signal.direction == SIGNAL_LONG else snapshot.minus_di_trigger - snapshot.plus_di_trigger)
        signal.directional_rsi_bias = ((snapshot.rsi_trigger - 50.0) / 50.0 if signal.direction == SIGNAL_LONG else (50.0 - snapshot.rsi_trigger) / 50.0)
        signal.flow_context_score = snapshot.flow_pressure_score
        signal.entry_model = "COMPRESSION_BREAKOUT"
        signal.scalping_opportunity_score = signal.setup_quality_score
        signal.trade_management_mode = "SHADOW_COMPRESSION_BREAKOUT"
        signal.sl_buffer_atr = C.Compression_SL_Buffer_ATR
        signal.risk_multiplier = 1.0
        signal.risk_reward_ratio = C.Compression_Risk_Reward_Ratio
        signal.trigger_hour = snapshot.trigger_hour
        signal.max_bars_in_trade = C.Compression_Max_Bars_In_Trade
        signal.min_progress_r = 0.0
        signal.context_profile = "COMPRESSION_SHADOW"
        signal.regime_label = "COMPRESSION_BREAKOUT"
        signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction) + "_CB"
        return signal

    def EvaluateEntry(self, snapshot):
        signal = SignalResult()
        signal.reset()
        signal.valid = False
        signal.direction = SIGNAL_NONE
        signal.block_reason = BLOCK_NO_BREAKOUT
        if not C.Enable_Compression_Breakout_Entries:
            return signal
        signal = self.EvaluateShadow(snapshot)
        if signal.valid:
            signal.trade_management_mode = "COMPRESSION_BREAKOUT_SELECTIVE"
            signal.context_profile = "COMPRESSION_BREAKOUT"
        return signal

