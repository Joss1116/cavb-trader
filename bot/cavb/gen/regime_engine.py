"""Traducido automaticamente desde RegimeEngine.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBRegimeEngine:
    def __init__(self):
        pass

    def ClampScore(self, value):
        return MathMax(0.0, MathMin(100.0, value))

    def Analyze(self, snapshot):
        state = RegimeState()
        state.reset()
        state.regime = REGIME_UNKNOWN
        state.confidence = 0.0
        state.trend_score = 0.0
        state.volatility_score = 0.0
        state.structure_score = 0.0
        state.label = "UNKNOWN"
        if not snapshot.valid:
            return state
        slope_score = MathAbs(snapshot.normalized_ema_slope) / MathMax(C.TrendSlopeMinATR, 0.01) * 35.0
        macro_distance_score = MathMin(MathAbs(snapshot.macro_ema_distance_atr), 4.0) * 8.0
        adx_score = snapshot.adx_trigger / 35.0 * 35.0
        ema_alignment_score = MathAbs(snapshot.ema_alignment_score) * 12.0
        state.trend_score = self.ClampScore(slope_score + macro_distance_score + adx_score + ema_alignment_score)
        volume_score = snapshot.tick_volume_ratio * 25.0
        expansion_score = snapshot.expansion_atr * 25.0
        breakout_score = snapshot.breakout_range_atr * 10.0
        state.volatility_score = self.ClampScore(volume_score + expansion_score + breakout_score)
        body_score = snapshot.body_ratio * 40.0
        impulse_score = MathMin(snapshot.impulse_score, 3.0) * 15.0
        state.structure_score = self.ClampScore(body_score + impulse_score + MathAbs(snapshot.close_location - 0.5) * 30.0 + MathAbs(snapshot.market_structure_score) * 20.0)
        trend_up = snapshot.macro_close > snapshot.ema_macro and snapshot.normalized_ema_slope >= C.TrendSlopeMinATR
        trend_down = snapshot.macro_close < snapshot.ema_macro and snapshot.normalized_ema_slope <= -C.TrendSlopeMinATR
        high_volatility = snapshot.tick_volume_ratio >= 2.30 or snapshot.expansion_atr >= 1.80 or snapshot.impulse_score >= 2.40
        breakout = snapshot.breakout_range_atr >= 1.50 and snapshot.body_ratio >= 0.35 and snapshot.tick_volume_ratio >= 0.90
        range_ = snapshot.adx_trigger > 0.0 and snapshot.adx_trigger < 18.0 and MathAbs(snapshot.normalized_ema_slope) < C.Neutral_Max_Slope_ATR
        low_volatility = snapshot.tick_volume_ratio > 0.0 and snapshot.tick_volume_ratio < 0.70 and snapshot.expansion_atr < 0.50
        compression = snapshot.bollinger_width_atr > 0.0 and snapshot.bollinger_width_atr <= 2.20 and snapshot.range_compression_ratio > 0.0 and snapshot.range_compression_ratio <= 0.85 and snapshot.adx_trigger < 24.0
        if high_volatility:
            state.regime = REGIME_HIGH_VOLATILITY
            state.confidence = self.ClampScore(55.0 + state.volatility_score * 0.45)
        elif trend_up:
            state.regime = REGIME_TREND_UP
            state.confidence = self.ClampScore(50.0 + state.trend_score * 0.50)
        elif trend_down:
            state.regime = REGIME_TREND_DOWN
            state.confidence = self.ClampScore(50.0 + state.trend_score * 0.50)
        elif breakout:
            state.regime = REGIME_BREAKOUT
            state.confidence = self.ClampScore(45.0 + state.volatility_score * 0.40 + state.structure_score * 0.15)
        elif range_:
            state.regime = REGIME_RANGE
            state.confidence = self.ClampScore(55.0 + (18.0 - snapshot.adx_trigger) * 1.50)
        elif compression:
            state.regime = REGIME_COMPRESSION
            state.confidence = self.ClampScore(55.0 + (2.20 - snapshot.bollinger_width_atr) * 12.0 + (0.85 - snapshot.range_compression_ratio) * 25.0)
        elif low_volatility:
            state.regime = REGIME_LOW_VOLATILITY
            state.confidence = self.ClampScore(55.0 + (0.70 - snapshot.tick_volume_ratio) * 30.0)
        else:
            state.regime = REGIME_TRANSITION
            state.confidence = 50.0
        state.label = CAVB_RegimeToString(state.regime)
        return state

    def Classify(self, snapshot):
        if not snapshot.valid:
            return REGIME_UNKNOWN
        state = self.Analyze(snapshot)
        if state.regime == REGIME_TREND_UP:
            return REGIME_LONG
        if state.regime == REGIME_TREND_DOWN:
            return REGIME_SHORT
        return REGIME_NEUTRAL

    def VolatilityPass(self, snapshot, reason):
        reason.v = int(BLOCK_NONE)
        if not snapshot.valid or snapshot.atr_trigger <= 0.0:
            reason.v = int(BLOCK_DATA_INVALID)
            return False
        point = SymbolInfoDouble(_Symbol, SYMBOL_POINT)
        if C.Min_ATR_Points > 0.0 and point > 0.0 and snapshot.atr_trigger / point < C.Min_ATR_Points:
            reason.v = int(BLOCK_LOW_VOLATILITY)
            return False
        return True

