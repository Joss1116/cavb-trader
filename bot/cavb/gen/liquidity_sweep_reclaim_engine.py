"""Traducido automaticamente desde LiquiditySweepReclaimEngine.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBLiquiditySweepReclaimEngine:
    def __init__(self):
        pass

    def HourAllowed(self, hour):
        if StringLen(C.Liquidity_Sweep_Reclaim_Allowed_Hours) <= 0:
            return True
        normalized = "," + C.Liquidity_Sweep_Reclaim_Allowed_Hours + ","
        normalized = normalized.replace(" ", "")
        return StringFind(normalized, "," + IntegerToString(hour) + ",") >= 0

    def EvaluateShadow(self, snapshot):
        signal = SignalResult()
        signal.reset()
        signal.valid = False
        signal.direction = SIGNAL_NONE
        signal.block_reason = BLOCK_NO_BREAKOUT
        if not C.Use_Liquidity_Sweep_Reclaim_Shadow or not snapshot.valid or snapshot.atr_trigger <= 0.0:
            return signal
        if not self.HourAllowed(snapshot.trigger_hour) or snapshot.liquidity_sweep_atr < C.Liquidity_Sweep_Reclaim_Min_Sweep_ATR or (C.Liquidity_Sweep_Reclaim_Max_Sweep_ATR > 0.0 and snapshot.liquidity_sweep_atr > C.Liquidity_Sweep_Reclaim_Max_Sweep_ATR) or snapshot.tick_volume_ratio < C.Liquidity_Sweep_Reclaim_Min_Volume_Ratio or (C.Liquidity_Sweep_Reclaim_Max_Volume_Ratio > 0.0 and snapshot.tick_volume_ratio > C.Liquidity_Sweep_Reclaim_Max_Volume_Ratio) or snapshot.adx_trigger < C.Liquidity_Sweep_Reclaim_Min_ADX or (C.Liquidity_Sweep_Reclaim_Max_ADX > 0.0 and snapshot.adx_trigger > C.Liquidity_Sweep_Reclaim_Max_ADX) or snapshot.expansion_atr > C.Liquidity_Sweep_Reclaim_Max_Expansion_ATR:
            return signal
        long_reclaim = snapshot.liquidity_sweep_direction > 0.0 and snapshot.trigger_close > snapshot.breakout_low and snapshot.lower_wick_ratio >= C.Liquidity_Sweep_Reclaim_Min_Wick_Ratio and snapshot.close_location >= C.Liquidity_Sweep_Reclaim_Min_Close_Location
        short_reclaim = snapshot.liquidity_sweep_direction < 0.0 and snapshot.trigger_close < snapshot.breakout_high and snapshot.upper_wick_ratio >= C.Liquidity_Sweep_Reclaim_Min_Wick_Ratio and snapshot.close_location <= 1.0 - C.Liquidity_Sweep_Reclaim_Min_Close_Location
        if long_reclaim:
            signal.direction = SIGNAL_LONG
        elif short_reclaim:
            signal.direction = SIGNAL_SHORT
        else:
            return signal
        if C.Liquidity_Sweep_Reclaim_Direction_Filter != SIGNAL_NONE and signal.direction != C.Liquidity_Sweep_Reclaim_Direction_Filter:
            signal.direction = SIGNAL_NONE
            return signal
        directional_structure = (snapshot.market_structure_score if signal.direction == SIGNAL_LONG else -snapshot.market_structure_score)
        if directional_structure < C.Liquidity_Sweep_Reclaim_Min_Directional_Structure:
            return signal
        directional_di = (snapshot.plus_di_trigger - snapshot.minus_di_trigger if signal.direction == SIGNAL_LONG else snapshot.minus_di_trigger - snapshot.plus_di_trigger)
        if directional_di < C.Liquidity_Sweep_Reclaim_Min_DI_Separation:
            return signal
        directional_momentum = (snapshot.two_bar_momentum_atr if signal.direction == SIGNAL_LONG else -snapshot.two_bar_momentum_atr)
        rejection_wick = (snapshot.lower_wick_ratio if signal.direction == SIGNAL_LONG else snapshot.upper_wick_ratio)
        signal.valid = True
        signal.block_reason = BLOCK_NONE
        signal.signal_high = snapshot.trigger_high
        signal.signal_low = snapshot.trigger_low
        signal.body_ratio = snapshot.body_ratio
        signal.expansion_atr = snapshot.expansion_atr
        signal.close_location = snapshot.close_location
        signal.extension_atr = snapshot.extension_atr
        signal.trade_directional_momentum_atr = directional_momentum
        signal.setup_quality_score = 2.0 + snapshot.liquidity_sweep_atr * 2.5 + rejection_wick + MathMax(0.0, directional_structure) * 0.40 + MathMax(0.0, directional_di) / 30.0 + MathMin(snapshot.tick_volume_ratio, 2.0) * 0.20
        signal.directional_di_separation = directional_di
        signal.directional_rsi_bias = ((snapshot.rsi_trigger - 50.0) / 50.0 if signal.direction == SIGNAL_LONG else (50.0 - snapshot.rsi_trigger) / 50.0)
        signal.flow_context_score = snapshot.institutional_flow_score
        signal.entry_model = "LIQUIDITY_SWEEP_RECLAIM"
        signal.scalping_opportunity_score = signal.setup_quality_score
        signal.trade_management_mode = "SHADOW_LIQUIDITY_SWEEP_RECLAIM"
        signal.sl_buffer_atr = C.Liquidity_Sweep_Reclaim_SL_Buffer_ATR
        signal.risk_multiplier = MathMax(0.0, C.Liquidity_Sweep_Reclaim_Risk_Multiplier)
        signal.risk_reward_ratio = C.Liquidity_Sweep_Reclaim_RR
        signal.trigger_hour = snapshot.trigger_hour
        signal.max_bars_in_trade = C.Liquidity_Sweep_Reclaim_Max_Bars
        signal.min_progress_r = 0.0
        signal.context_profile = "LIQUIDITY_SWEEP_RECLAIM_SHADOW"
        signal.regime_label = ("SELL_SIDE_SWEEP_RECLAIM" if signal.direction == SIGNAL_LONG else "BUY_SIDE_SWEEP_RECLAIM")
        signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction) + "_LSR"
        return signal

    def EvaluateEntry(self, snapshot):
        signal = SignalResult()
        signal.reset()
        signal.valid = False
        signal.direction = SIGNAL_NONE
        signal.block_reason = BLOCK_NO_BREAKOUT
        if not C.Enable_Liquidity_Sweep_Reclaim_Entries:
            return signal
        signal = self.EvaluateShadow(snapshot)
        if signal.valid:
            directional_daily_return = (snapshot.daily_return_atr if signal.direction == SIGNAL_LONG else -snapshot.daily_return_atr)
            if C.Use_Liquidity_Sweep_Reclaim_Regime_Selector and (signal.directional_di_separation < C.Liquidity_Sweep_Reclaim_Entry_Min_DI_Separation or directional_daily_return > C.Liquidity_Sweep_Reclaim_Max_Directional_Daily_Return_ATR):
                if C.Liquidity_Sweep_Reclaim_Regime_Fallback_Risk_Multiplier <= 0.0:
                    signal.valid = False
                    signal.block_reason = (BLOCK_EXCESS_EXTENSION if directional_daily_return > C.Liquidity_Sweep_Reclaim_Max_Directional_Daily_Return_ATR else BLOCK_NEUTRAL_REGIME)
                    return signal
                signal.risk_multiplier = C.Liquidity_Sweep_Reclaim_Regime_Fallback_Risk_Multiplier
                signal.context_profile = "LIQUIDITY_SWEEP_RECLAIM_CAUTION"
            signal.trade_management_mode = "LIQUIDITY_SWEEP_RECLAIM"
            if signal.context_profile != "LIQUIDITY_SWEEP_RECLAIM_CAUTION":
                signal.context_profile = "LIQUIDITY_SWEEP_RECLAIM"
        return signal

