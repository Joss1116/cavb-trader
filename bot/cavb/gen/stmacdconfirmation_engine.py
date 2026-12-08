"""Traducido automaticamente desde STMACDConfirmationEngine.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBSTMACDConfirmationEngine:
    def Clear(self):
        self.m_pending = False
        self.m_arm_time = 0
        self.m_direction = SIGNAL_NONE
        self.m_original.reset()

    def __init__(self):
        self.m_pending = False
        self.m_arm_time = 0
        self.m_direction = 0
        self.m_original = SignalResult()
        self.m_last_decision = ""
        self.m_last_decision = ""
        self.Clear()

    def Arm(self, snapshot, signal):
        if not C.Use_STMACD_Delayed_Confirmation_Shadow or self.m_pending:
            return
        self.m_pending = True
        self.m_arm_time = snapshot.time
        self.m_direction = signal.direction
        self.m_original = signal
        self.m_last_decision = "ARMED"

    def LastDecision(self):
        return self.m_last_decision

    def EvaluateShadow(self, snapshot):
        signal = SignalResult()
        signal.reset()
        signal.valid = False
        signal.direction = SIGNAL_NONE
        signal.block_reason = BLOCK_CANDLE_GEOMETRY
        self.m_last_decision = ""
        if not C.Use_STMACD_Delayed_Confirmation_Shadow or not self.m_pending or snapshot.time <= self.m_arm_time:
            return signal
        directional_di = (snapshot.plus_di_trigger - snapshot.minus_di_trigger if self.m_direction == SIGNAL_LONG else snapshot.minus_di_trigger - snapshot.plus_di_trigger)
        directional_momentum = (snapshot.two_bar_momentum_atr if self.m_direction == SIGNAL_LONG else -snapshot.two_bar_momentum_atr)
        supertrend_aligned = (self.m_direction == SIGNAL_LONG and snapshot.supertrend_direction > 0.0) or (self.m_direction == SIGNAL_SHORT and snapshot.supertrend_direction < 0.0)
        candle_confirms = (self.m_direction == SIGNAL_LONG and snapshot.trigger_close > snapshot.trigger_open) or (self.m_direction == SIGNAL_SHORT and snapshot.trigger_close < snapshot.trigger_open)
        confirmed = supertrend_aligned and candle_confirms and directional_momentum >= C.STMACD_Delayed_Min_Momentum_ATR and directional_di >= C.STMACD_Delayed_Min_DI_Separation and snapshot.tick_volume_ratio >= C.STMACD_Delayed_Min_Volume_Ratio
        if not confirmed:
            self.m_last_decision = "REJECTED"
            self.Clear()
            return signal
        signal = copy.copy(self.m_original)
        signal.valid = True
        signal.block_reason = BLOCK_NONE
        signal.signal_high = snapshot.trigger_high
        signal.signal_low = snapshot.trigger_low
        signal.body_ratio = snapshot.body_ratio
        signal.expansion_atr = snapshot.expansion_atr
        signal.close_location = snapshot.close_location
        signal.extension_atr = snapshot.extension_atr
        signal.trade_directional_momentum_atr = directional_momentum
        signal.directional_di_separation = directional_di
        signal.directional_rsi_bias = ((snapshot.rsi_trigger - 50.0) / 50.0 if self.m_direction == SIGNAL_LONG else (50.0 - snapshot.rsi_trigger) / 50.0)
        signal.setup_quality_score = self.m_original.setup_quality_score + MathMax(0.0, directional_momentum) * 0.50 + MathMax(0.0, directional_di) / 40.0
        signal.scalping_opportunity_score = signal.setup_quality_score
        signal.trigger_hour = snapshot.trigger_hour
        signal.entry_model = "SUPERTREND_MACD_DELAYED"
        signal.context_profile = "STMACD_DELAYED_CONFIRMATION_SHADOW"
        signal.trade_management_mode = "SHADOW_STMACD_DELAYED"
        signal.signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, self.m_direction) + "_STMD"
        self.m_last_decision = "CONFIRMED"
        self.Clear()
        return signal

