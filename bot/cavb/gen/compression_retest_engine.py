"""Traducido automaticamente desde CompressionRetestEngine.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBCompressionRetestEngine:
    def HourAllowed(self, hour):
        if StringLen(C.Compression_Retest_Allowed_Hours) <= 0:
            return True
        normalized = "," + C.Compression_Retest_Allowed_Hours + ","
        normalized = normalized.replace(" ", "")
        return StringFind(normalized, "," + IntegerToString(hour) + ",") >= 0

    def Clear(self):
        self.m_pending = False
        self.m_direction = SIGNAL_NONE
        self.m_level = 0.0
        self.m_arm_time = 0
        self.m_age_bars = 0

    def ArmFromBreakout(self, snapshot):
        if snapshot.breakout_distance_atr < C.Compression_Retest_Min_Breakout_ATR or snapshot.expansion_atr < C.Compression_Retest_Min_Arm_Expansion_ATR or snapshot.body_ratio < C.Compression_Retest_Min_Arm_Body_Ratio or snapshot.tick_volume_ratio < C.Compression_Retest_Min_Volume_Ratio:
            return
        if snapshot.trigger_close > snapshot.breakout_high and snapshot.close_location >= 0.62:
            self.m_pending = True
            self.m_direction = SIGNAL_LONG
            self.m_level = snapshot.breakout_high
        elif snapshot.trigger_close < snapshot.breakout_low and snapshot.close_location <= 0.38:
            self.m_pending = True
            self.m_direction = SIGNAL_SHORT
            self.m_level = snapshot.breakout_low
        else:
            return
        self.m_arm_time = snapshot.time
        self.m_age_bars = 0

    def __init__(self):
        self.m_pending = False
        self.m_direction = 0
        self.m_level = 0.0
        self.m_arm_time = 0
        self.m_age_bars = 0
        self.Clear()

    def EvaluateShadow(self, snapshot):
        signal = SignalResult()
        signal.reset()
        signal.valid = False
        signal.direction = SIGNAL_NONE
        signal.block_reason = BLOCK_NO_BREAKOUT
        if not C.Use_Compression_Retest_Shadow or not snapshot.valid or snapshot.atr_trigger <= 0.0:
            return signal
        if self.m_pending and snapshot.time > self.m_arm_time:
            self.m_age_bars += 1
            tolerance = snapshot.atr_trigger * C.Compression_Retest_Level_Tolerance_ATR
            long_retest = self.m_direction == SIGNAL_LONG and snapshot.trigger_low <= self.m_level + tolerance and snapshot.trigger_close > self.m_level and snapshot.trigger_close > snapshot.trigger_open and snapshot.close_location >= C.Compression_Retest_Min_Close_Location
            short_retest = self.m_direction == SIGNAL_SHORT and snapshot.trigger_high >= self.m_level - tolerance and snapshot.trigger_close < self.m_level and snapshot.trigger_close < snapshot.trigger_open and snapshot.close_location <= 1.0 - C.Compression_Retest_Min_Close_Location
            confirmation_di = (snapshot.plus_di_trigger - snapshot.minus_di_trigger if self.m_direction == SIGNAL_LONG else snapshot.minus_di_trigger - snapshot.plus_di_trigger)
            if (long_retest or short_retest) and (snapshot.tick_volume_ratio < C.Compression_Retest_Min_Confirmation_Volume_Ratio or confirmation_di < C.Compression_Retest_Min_Confirmation_DI):
                self.Clear()
                return signal
            if (long_retest or short_retest) and self.HourAllowed(snapshot.trigger_hour) and snapshot.adx_trigger >= C.Compression_Retest_Min_ADX and (C.Compression_Retest_Max_ADX <= 0.0 or snapshot.adx_trigger <= C.Compression_Retest_Max_ADX):
                directional_structure = (snapshot.market_structure_score if self.m_direction == SIGNAL_LONG else -snapshot.market_structure_score)
                if directional_structure >= C.Compression_Retest_Min_Directional_Structure:
                    directional_di = confirmation_di
                    directional_momentum = (snapshot.two_bar_momentum_atr if self.m_direction == SIGNAL_LONG else -snapshot.two_bar_momentum_atr)
                    signal.valid = True
                    signal.direction = self.m_direction
                    signal.block_reason = BLOCK_NONE
                    signal.signal_high = snapshot.trigger_high
                    signal.signal_low = snapshot.trigger_low
                    signal.body_ratio = snapshot.body_ratio
                    signal.expansion_atr = snapshot.expansion_atr
                    signal.close_location = snapshot.close_location
                    signal.extension_atr = snapshot.extension_atr
                    signal.trade_directional_momentum_atr = directional_momentum
                    signal.setup_quality_score = 2.0 + snapshot.body_ratio + MathMax(0.0, directional_structure) * 0.50 + MathMax(0.0, directional_di) / 30.0 + MathMin(snapshot.tick_volume_ratio, 2.0) * 0.20
                    signal.directional_di_separation = directional_di
                    signal.directional_rsi_bias = ((snapshot.rsi_trigger - 50.0) / 50.0 if self.m_direction == SIGNAL_LONG else (50.0 - snapshot.rsi_trigger) / 50.0)
                    signal.flow_context_score = snapshot.flow_pressure_score
                    signal.entry_model = "COMPRESSION_RETEST"
                    signal.scalping_opportunity_score = signal.setup_quality_score
                    signal.trade_management_mode = "SHADOW_COMPRESSION_RETEST"
                    signal.sl_buffer_atr = C.Compression_Retest_SL_Buffer_ATR
                    signal.risk_multiplier = C.Compression_Retest_Risk_Multiplier
                    signal.risk_reward_ratio = C.Compression_Retest_RR
                    signal.trigger_hour = snapshot.trigger_hour
                    signal.max_bars_in_trade = C.Compression_Retest_Max_Bars_In_Trade
                    signal.min_progress_r = 0.0
                    signal.context_profile = "COMPRESSION_RETEST_SHADOW"
                    signal.regime_label = ("BREAKOUT_RETEST_LONG" if self.m_direction == SIGNAL_LONG else "BREAKOUT_RETEST_SHORT")
                    signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction) + "_CRT"
                    self.Clear()
                    return signal
            if self.m_age_bars >= MathMax(1, C.Compression_Retest_Max_Wait_Bars):
                self.Clear()
        if not self.m_pending:
            self.ArmFromBreakout(snapshot)
        return signal

    def EvaluateEntry(self, snapshot):
        signal = self.EvaluateShadow(snapshot)
        if not C.Enable_Compression_Retest_Entries:
            signal.valid = False
            signal.direction = SIGNAL_NONE
            return signal
        if signal.valid:
            signal.trade_management_mode = "COMPRESSION_RETEST"
            signal.context_profile = "COMPRESSION_RETEST"
        return signal

