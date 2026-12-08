"""Traducido automaticamente desde MeanReversionEngine.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBMeanReversionEngine:
    def __init__(self):
        pass

    def EvaluateShadow(self, snapshot):
        signal = SignalResult()
        signal.reset()
        signal.valid = False
        signal.direction = SIGNAL_NONE
        signal.block_reason = BLOCK_NEUTRAL_REGIME
        if not C.Use_Mean_Reversion_Shadow or not snapshot.valid or snapshot.atr_trigger <= 0.0:
            return signal
        range_context = snapshot.adx_trigger <= C.Mean_Reversion_Max_ADX and snapshot.ema_alignment_score == 0.0 and snapshot.bollinger_width_atr >= C.Mean_Reversion_Min_Bollinger_Width_ATR and snapshot.bollinger_width_atr <= C.Mean_Reversion_Max_Bollinger_Width_ATR and snapshot.tick_volume_ratio >= C.Mean_Reversion_Min_TickVolume_Ratio and snapshot.tick_volume_ratio <= C.Mean_Reversion_Max_TickVolume_Ratio and snapshot.expansion_atr <= C.Mean_Reversion_Max_Expansion_ATR
        if not range_context:
            return signal
        long_rejection = snapshot.trigger_low <= snapshot.bollinger_lower and snapshot.trigger_close > snapshot.bollinger_lower and snapshot.rsi_trigger <= C.Mean_Reversion_Long_Max_RSI and snapshot.lower_wick_ratio >= C.Mean_Reversion_Min_Rejection_Wick_Ratio and snapshot.close_location >= 0.45
        short_rejection = snapshot.trigger_high >= snapshot.bollinger_upper and snapshot.trigger_close < snapshot.bollinger_upper and snapshot.rsi_trigger >= C.Mean_Reversion_Short_Min_RSI and snapshot.upper_wick_ratio >= C.Mean_Reversion_Min_Rejection_Wick_Ratio and snapshot.close_location <= 0.55
        if long_rejection:
            signal.direction = SIGNAL_LONG
        elif short_rejection:
            signal.direction = SIGNAL_SHORT
        else:
            return signal
        entry = (snapshot.ask if signal.direction == SIGNAL_LONG else snapshot.bid)
        stop = (snapshot.trigger_low - snapshot.atr_trigger * C.Mean_Reversion_SL_Buffer_ATR if signal.direction == SIGNAL_LONG else snapshot.trigger_high + snapshot.atr_trigger * C.Mean_Reversion_SL_Buffer_ATR)
        stop_distance = MathAbs(entry - stop)
        target_distance = MathAbs(snapshot.ema_trigger - entry)
        if stop_distance <= 0.0 or target_distance <= 0.0:
            return signal
        signal.risk_reward_ratio = MathMax(C.Mean_Reversion_Min_RR, MathMin(C.Mean_Reversion_Max_RR, target_distance / stop_distance))
        directional_structure = (snapshot.market_structure_score if signal.direction == SIGNAL_LONG else -snapshot.market_structure_score)
        rsi_extreme = (MathMax(0.0, 50.0 - snapshot.rsi_trigger) / 10.0 if signal.direction == SIGNAL_LONG else MathMax(0.0, snapshot.rsi_trigger - 50.0) / 10.0)
        rejection = (snapshot.lower_wick_ratio if signal.direction == SIGNAL_LONG else snapshot.upper_wick_ratio)
        signal.valid = True
        signal.block_reason = BLOCK_NONE
        signal.signal_high = snapshot.trigger_high
        signal.signal_low = snapshot.trigger_low
        signal.body_ratio = snapshot.body_ratio
        signal.expansion_atr = snapshot.expansion_atr
        signal.close_location = snapshot.close_location
        signal.extension_atr = snapshot.extension_atr
        signal.trade_directional_momentum_atr = (snapshot.two_bar_momentum_atr if signal.direction == SIGNAL_LONG else -snapshot.two_bar_momentum_atr)
        signal.setup_quality_score = rsi_extreme + rejection * 2.0 + MathMax(0.0, directional_structure) * 0.5 + MathMax(0.0, 1.0 - snapshot.adx_trigger / MathMax(C.Mean_Reversion_Max_ADX, 1.0))
        signal.directional_di_separation = (snapshot.plus_di_trigger - snapshot.minus_di_trigger if signal.direction == SIGNAL_LONG else snapshot.minus_di_trigger - snapshot.plus_di_trigger)
        signal.directional_rsi_bias = rsi_extreme
        signal.flow_context_score = snapshot.flow_pressure_score
        signal.entry_model = "MEAN_REVERSION"
        signal.scalping_opportunity_score = signal.setup_quality_score
        signal.trade_management_mode = "SHADOW_RANGE_MEAN_REVERSION"
        signal.sl_buffer_atr = C.Mean_Reversion_SL_Buffer_ATR
        signal.risk_multiplier = 1.0
        signal.max_bars_in_trade = C.Mean_Reversion_Max_Bars_In_Trade
        signal.context_profile = "RANGE_SHADOW"
        signal.regime_label = "RANGE_MEAN_REVERSION"
        signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction) + "_MR"
        return signal

