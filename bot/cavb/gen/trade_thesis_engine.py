"""Traducido automaticamente desde TradeThesisEngine.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


def CAVB_DynamicThesisScore(snapshot, direction):
    if not snapshot.valid or (direction != SIGNAL_LONG and direction != SIGNAL_SHORT):
        return -10.0
    sign = (1.0 if direction == SIGNAL_LONG else -1.0)
    score = 0.0
    di_separation = (snapshot.plus_di_trigger - snapshot.minus_di_trigger if direction == SIGNAL_LONG else snapshot.minus_di_trigger - snapshot.plus_di_trigger)
    directional_momentum = sign * snapshot.two_bar_momentum_atr
    directional_macd = sign * snapshot.macd_histogram
    macro_distance = (sign * (snapshot.macro_close - snapshot.ema_macro) / snapshot.atr_macro if snapshot.atr_macro > 0.0 else 0.0)
    ema200_alignment = sign * snapshot.ema200_distance_atr
    if macro_distance > 0.0:
        score += 1.0
    elif macro_distance < -0.20:
        score -= 1.0
    if di_separation >= 8.0:
        score += 2.0
    elif di_separation >= 3.0:
        score += 1.0
    elif di_separation < -3.0:
        score -= 2.0
    if directional_momentum >= 0.20:
        score += 2.0
    elif directional_momentum >= 0.0:
        score += 0.5
    elif directional_momentum <= -0.25:
        score -= 2.0
    if directional_macd >= 0.0:
        score += 1.0
    else:
        score -= 1.0
    if ema200_alignment >= 0.0:
        score += 1.0
    else:
        score -= 1.0
    if snapshot.breakout_efficiency >= 0.25:
        score += 1.0
    if snapshot.tick_volume_ratio >= 0.80 and snapshot.tick_volume_ratio <= 2.40:
        score += 0.5
    return score

