"""Traducido automaticamente desde RiskEngine.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBRiskEngine:
    def __init__(self):
        pass

    def CalculatePreview(self, snapshot, signal):
        risk = RiskResult()
        risk.reset()
        risk.valid = False
        if not snapshot.valid or not signal.valid:
            risk.rejection_reason = "NO_VALID_SIGNAL"
            return risk
        entry = (snapshot.ask if signal.direction == SIGNAL_LONG else snapshot.bid)
        effective_sl_buffer = (signal.sl_buffer_atr if signal.sl_buffer_atr > 0.0 else C.SL_Buffer_ATR)
        stop = (signal.signal_low - snapshot.atr_trigger * effective_sl_buffer if signal.direction == SIGNAL_LONG else signal.signal_high + snapshot.atr_trigger * effective_sl_buffer)
        stop_distance = MathAbs(entry - stop)
        if stop_distance <= 0.0:
            risk.rejection_reason = "ZERO_STOP_DISTANCE"
            return risk
        spread_multiple = (stop_distance / snapshot.spread if snapshot.spread > 0.0 else 999.0)
        if spread_multiple < C.Min_SL_Spread_Multiple:
            risk.rejection_reason = "SL_TOO_SMALL_VS_SPREAD"
            return risk
        if C.Min_SL_ATR > 0.0 and stop_distance < snapshot.atr_trigger * C.Min_SL_ATR:
            risk.rejection_reason = "SL_TOO_SMALL"
            return risk
        if C.Max_SL_ATR > 0.0 and stop_distance > snapshot.atr_trigger * C.Max_SL_ATR:
            risk.rejection_reason = "SL_TOO_LARGE"
            return risk
        point = SymbolInfoDouble(_Symbol, SYMBOL_POINT)
        if C.Emergency_Max_SL_Points > 0 and point > 0.0 and stop_distance / point > C.Emergency_Max_SL_Points:
            risk.rejection_reason = "EMERGENCY_MAX_SL"
            return risk
        capital = (AccountInfoDouble(ACCOUNT_EQUITY) if C.Risk_Use_Equity else AccountInfoDouble(ACCOUNT_BALANCE))
        signal_risk_multiplier = (signal.risk_multiplier if signal.risk_multiplier > 0.0 else 1.0)
        risk_money = capital * MathMin(C.Risk_Percent * signal_risk_multiplier, C.Max_Risk_Percent) / 100.0
        effective_rr = (signal.risk_reward_ratio if signal.risk_reward_ratio > 0.0 else C.Risk_Reward_Ratio)
        loss_per_lot = 0.0
        _t1 = Ref(loss_per_lot)
        _t2 = not OrderCalcProfit((ORDER_TYPE_BUY if signal.direction == SIGNAL_LONG else ORDER_TYPE_SELL), _Symbol, 1.0, entry, stop, _t1)
        loss_per_lot = _t1.v
        if _t2:
            risk.rejection_reason = "ORDER_CALC_PROFIT_FAILED"
            return risk
        loss_per_lot = MathAbs(loss_per_lot)
        if loss_per_lot <= 0.0:
            risk.rejection_reason = "LOSS_PER_LOT_ZERO"
            return risk
        requested_volume = risk_money / loss_per_lot
        min_profit_sizing_applied = False
        min_profit_risk_cap = capital * C.MinProfit_Max_Risk_Percent / 100.0
        min_profit_quality_pass = not C.MinProfit_Require_Quality_Grade or (signal.learned_quality_grade != "" and StringFind("," + C.MinProfit_Allowed_Quality_Grades + ",", "," + signal.learned_quality_grade + ",") >= 0)
        if C.Use_Min_Expected_Profit_Sizing and min_profit_quality_pass and C.Min_Expected_Profit_Money > 0.0 and effective_rr > 0.0 and C.MinProfit_Max_Risk_Percent > 0.0:
            required_risk_money = C.Min_Expected_Profit_Money / effective_rr
            if required_risk_money > risk_money and required_risk_money <= min_profit_risk_cap:
                requested_volume = required_risk_money / loss_per_lot
                min_profit_sizing_applied = True
            elif required_risk_money > min_profit_risk_cap and C.Reject_If_Min_Profit_Unreachable:
                risk.rejection_reason = "MIN_EXPECTED_PROFIT_RISK_CAP"
                return risk
        volume = (CAVB_NormalizeVolumeUp(_Symbol, requested_volume) if min_profit_sizing_applied else CAVB_NormalizeVolume(_Symbol, requested_volume))
        if volume <= 0.0:
            risk.rejection_reason = "VOLUME_ZERO"
            return risk
        tp = (entry + stop_distance * effective_rr if signal.direction == SIGNAL_LONG else entry - stop_distance * effective_rr)
        actual_loss = 0.0
        actual_profit = 0.0
        _t3 = Ref(actual_loss)
        _t4 = Ref(actual_profit)
        _t5 = not OrderCalcProfit((ORDER_TYPE_BUY if signal.direction == SIGNAL_LONG else ORDER_TYPE_SELL), _Symbol, volume, entry, stop, _t3) or not OrderCalcProfit((ORDER_TYPE_BUY if signal.direction == SIGNAL_LONG else ORDER_TYPE_SELL), _Symbol, volume, entry, tp, _t4)
        actual_loss = _t3.v
        actual_profit = _t4.v
        if _t5:
            risk.rejection_reason = "ORDER_CALC_ACTUAL_FAILED"
            return risk
        actual_loss = MathAbs(actual_loss)
        actual_profit = MathAbs(actual_profit)
        if min_profit_sizing_applied and actual_loss > min_profit_risk_cap + 0.01:
            volume = CAVB_NormalizeVolume(_Symbol, risk_money / loss_per_lot)
            _t6 = Ref(actual_loss)
            _t7 = Ref(actual_profit)
            _t8 = volume <= 0.0 or not OrderCalcProfit((ORDER_TYPE_BUY if signal.direction == SIGNAL_LONG else ORDER_TYPE_SELL), _Symbol, volume, entry, stop, _t6) or not OrderCalcProfit((ORDER_TYPE_BUY if signal.direction == SIGNAL_LONG else ORDER_TYPE_SELL), _Symbol, volume, entry, tp, _t7)
            actual_loss = _t6.v
            actual_profit = _t7.v
            if _t8:
                risk.rejection_reason = "MIN_PROFIT_FALLBACK_FAILED"
                return risk
            actual_loss = MathAbs(actual_loss)
            actual_profit = MathAbs(actual_profit)
        if C.Use_Min_Expected_Profit_Sizing and min_profit_quality_pass and C.Reject_If_Min_Profit_Unreachable and actual_profit + 0.01 < C.Min_Expected_Profit_Money:
            risk.rejection_reason = "MIN_EXPECTED_PROFIT_UNREACHABLE"
            return risk
        risk.valid = True
        risk.entry_price = CAVB_NormalizePrice(_Symbol, entry)
        risk.stop_price = CAVB_NormalizePrice(_Symbol, stop)
        risk.take_profit_price = CAVB_NormalizePrice(_Symbol, tp)
        risk.stop_distance_price = stop_distance
        risk.stop_distance_points = (stop_distance / point if point > 0.0 else 0.0)
        risk.risk_money = actual_loss
        risk.volume = volume
        risk.expected_loss = actual_loss
        risk.expected_profit = actual_profit
        risk.effective_rr = effective_rr
        risk.effective_sl_buffer_atr = effective_sl_buffer
        risk.rejection_reason = ""
        return risk

