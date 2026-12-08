"""Traducido automaticamente desde TradeHorizonEngine.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBTradeHorizonEngine:
    def __init__(self):
        pass

    def HorizonScore(self, snapshot, signal):
        score = 0.0
        if signal.learned_quality_grade == "A":
            score += 2.0
        elif signal.learned_quality_grade == "A+":
            score += 1.0
        if signal.learned_payoff_score >= 65.0:
            score += 2.0
        elif signal.learned_payoff_score >= 55.0:
            score += 1.0
        if signal.learned_context_score >= 65.0:
            score += 1.0
        if signal.learned_hostility_score <= 30.0:
            score += 1.0
        if signal.directional_di_separation >= 6.0:
            score += 1.0
        momentum = MathAbs(signal.trade_directional_momentum_atr)
        if momentum >= 0.10 and momentum <= 1.00:
            score += 1.0
        if snapshot.breakout_efficiency >= 0.30:
            score += 1.0
        if snapshot.range_compression_ratio > 0.0 and snapshot.range_compression_ratio <= 1.75:
            score += 1.0
        return score

    def Apply(self, snapshot, signal, logger):
        if not C.Use_Trade_Horizon_Engine or not signal.valid:
            return
        score = self.HorizonScore(snapshot, signal)
        profile = "FAST"
        risk_bias = 1.0
        if C.Horizon_Use_Continuous_Controller:
            denominator = MathMax(0.01, C.Horizon_Continuous_Max_Score - C.Horizon_Continuous_Min_Score)
            weight = MathMax(0.0, MathMin(1.0, (score - C.Horizon_Continuous_Min_Score) / denominator))
            bars_value = C.Horizon_Continuous_Min_Bars + weight * (C.Horizon_Continuous_Max_Bars - C.Horizon_Continuous_Min_Bars)
            rr_value = C.Horizon_Continuous_Min_RR + weight * (C.Horizon_Continuous_Max_RR - C.Horizon_Continuous_Min_RR)
            risk_bias = C.Horizon_Continuous_Min_Risk_Bias + weight * (C.Horizon_Continuous_Max_Risk_Bias - C.Horizon_Continuous_Min_Risk_Bias)
            signal.max_bars_in_trade = MathMax(1, int(MathRound(signal.max_bars_in_trade * (1.0 - weight) + bars_value * weight)))
            if C.Horizon_Continuous_Use_Relative_RR:
                signal.risk_reward_ratio = MathMax(0.20, signal.risk_reward_ratio * rr_value)
            else:
                signal.risk_reward_ratio = rr_value
            signal.min_progress_r = C.Horizon_Min_Progress_R * (0.50 + 0.50 * weight)
            profile = "DYNAMIC_" + DoubleToString(weight, 2)
        elif score >= C.Horizon_Extended_Min_Score:
            profile = "EXTENDED"
            signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, C.Horizon_Extended_Max_Bars)
            signal.risk_reward_ratio = MathMax(signal.risk_reward_ratio, C.Horizon_Extended_RR_Floor)
            signal.min_progress_r = MathMax(signal.min_progress_r, C.Horizon_Min_Progress_R)
            risk_bias = C.Horizon_Extended_Risk_Bias
        elif score >= C.Horizon_Intraday_Min_Score:
            profile = "INTRADAY"
            signal.max_bars_in_trade = MathMax(signal.max_bars_in_trade, C.Horizon_Intraday_Max_Bars)
            signal.risk_reward_ratio = MathMax(signal.risk_reward_ratio, C.Horizon_Intraday_RR_Floor)
            signal.min_progress_r = MathMax(signal.min_progress_r, C.Horizon_Min_Progress_R)
            risk_bias = C.Horizon_Intraday_Risk_Bias
        signal.risk_multiplier *= risk_bias
        if C.Learned_Max_Risk_Multiplier > 0.0:
            signal.risk_multiplier = MathMin(signal.risk_multiplier, C.Learned_Max_Risk_Multiplier)
        signal.learned_exit_profile = "HORIZON_" + profile
        logger.Event("INFO", "TRADE_HORIZON", "signal_id=" + signal.signal_id + ";profile=" + profile + ";score=" + DoubleToString(score, 2) + ";max_bars=" + IntegerToString(signal.max_bars_in_trade) + ";rr=" + DoubleToString(signal.risk_reward_ratio, 2) + ";risk_bias=" + DoubleToString(risk_bias, 2))

