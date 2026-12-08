"""Traducido automaticamente desde ExecutionEngine.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBExecutionEngine:
    def __init__(self):
        self.m_trade = CTrade()
        self.m_rolling_slippage_r = 0.0
        self.m_rolling_commission_r = 0.0
        self.m_slippage_samples = 0
        self.m_commission_samples = 0
        self.m_pending_risk_money = 0.0
        self.m_position_ids = []
        self.m_position_risk_money = []

    def PositionRiskIndex(self, position_id):
        for i in range(0, ArraySize(self.m_position_ids)):
            if self.m_position_ids[i] == position_id:
                return i
        return -1

    def RegisterPositionRisk(self, position_id, risk_money):
        if position_id == 0 or risk_money <= 0.0:
            return
        index = self.PositionRiskIndex(position_id)
        if index >= 0:
            self.m_position_risk_money[index] = risk_money
            return
        size = ArraySize(self.m_position_ids)
        ArrayResize(self.m_position_ids, size + 1)
        ArrayResize(self.m_position_risk_money, size + 1)
        self.m_position_ids[size] = position_id
        self.m_position_risk_money[size] = risk_money

    def PartialRunnerEligible(self, signal, volume):
        min_volume = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN)
        grade_allowed = signal.learned_quality_grade != "" and StringFind("," + C.Partial_Runner_Allowed_Quality_Grades + ",", "," + signal.learned_quality_grade + ",") >= 0
        strength_allowed = C.Partial_Runner_Allowed_Strength_Tiers == "" or (signal.learned_strength_tier != "" and StringFind("," + C.Partial_Runner_Allowed_Strength_Tiers + ",", "," + signal.learned_strength_tier + ",") >= 0)
        mode_allowed = not (C.Partial_Runner_Block_H9_Freq and StringFind(signal.trade_management_mode, "H9_FREQ") >= 0) and not (C.Partial_Runner_Block_H15_Late and StringFind(signal.trade_management_mode, "H15_LATE") >= 0)
        return C.Use_Partial_Runner and grade_allowed and strength_allowed and mode_allowed and min_volume > 0.0 and volume + 1e-8 >= min_volume * 2.0

    def BuildPositionComment(self, signal, partial_runner):
        grade = signal.learned_quality_grade
        if grade == "A+":
            grade = "AP"
        elif grade == "":
            grade = "NA"
        strength = signal.learned_strength_tier
        if strength == "POWER":
            strength = "P"
        elif strength == "QUALITY":
            strength = "Q"
        elif strength == "BASE":
            strength = "B"
        else:
            strength = "N"
        continuation = "N"
        if StringFind(signal.trade_management_mode, "_CONT_RUN") >= 0:
            continuation = "R"
        elif StringFind(signal.trade_management_mode, "_CONT") >= 0:
            continuation = "C"
        runner = ("PR" + IntegerToString(int(MathRound(signal.risk_reward_ratio * 100.0))) + "|" if partial_runner else "")
        h15_expansion = ("X" if StringFind(signal.trade_management_mode, "_H15X") >= 0 else "")
        model = "N"
        if signal.entry_model == "TREND_PULLBACK_EXPANSION":
            model = "E"
        elif signal.entry_model == "COMPRESSION_BREAKOUT":
            model = "B"
        elif signal.entry_model == "COMPRESSION_RETEST":
            model = "R"
        elif signal.entry_model == "LIQUIDITY_SWEEP_RECLAIM":
            model = "L"
        trigger_hour = StringFormat("%02d", signal.trigger_hour)
        comment = runner + "M" + model + "H" + trigger_hour + "Q" + grade + "S" + strength + "C" + continuation + h15_expansion + "|" + C.TradeComment
        if StringLen(comment) > 31:
            comment = StringSubstr(comment, 0, 31)
        return comment

    def Init(self):
        self.m_rolling_slippage_r = 0.0
        self.m_rolling_commission_r = 0.0
        self.m_slippage_samples = 0
        self.m_commission_samples = 0
        self.m_pending_risk_money = 0.0
        ArrayResize(self.m_position_ids, 0)
        ArrayResize(self.m_position_risk_money, 0)
        self.m_trade.SetExpertMagicNumber(int(C.MagicNumber))
        self.m_trade.SetDeviationInPoints(C.Max_Deviation_Points)
        self.m_trade.SetAsyncMode(False)

    def RollingSlippageR(self):
        return self.m_rolling_slippage_r

    def SlippageSamples(self):
        return self.m_slippage_samples

    def RollingCommissionR(self):
        return self.m_rolling_commission_r

    def CommissionSamples(self):
        return self.m_commission_samples

    def OnTradeTransaction(self, trans, logger):
        if trans.type != TRADE_TRANSACTION_DEAL_ADD or trans.deal == 0 or not HistoryDealSelect(trans.deal):
            return
        if int(HistoryDealGetInteger(trans.deal, DEAL_MAGIC)) != C.MagicNumber or HistoryDealGetString(trans.deal, DEAL_SYMBOL) != _Symbol:
            return
        position_id = int(HistoryDealGetInteger(trans.deal, DEAL_POSITION_ID))
        entry_type = int(HistoryDealGetInteger(trans.deal, DEAL_ENTRY))
        if (entry_type == DEAL_ENTRY_IN or entry_type == DEAL_ENTRY_INOUT) and self.m_pending_risk_money > 0.0:
            self.RegisterPositionRisk(position_id, self.m_pending_risk_money)
        index = self.PositionRiskIndex(position_id)
        risk_money = (self.m_position_risk_money[index] if index >= 0 else self.m_pending_risk_money)
        commission = MathAbs(HistoryDealGetDouble(trans.deal, DEAL_COMMISSION))
        fee = MathAbs(HistoryDealGetDouble(trans.deal, DEAL_FEE))
        commission_r = ((commission + fee) / risk_money if risk_money > 0.0 else 0.0)
        if commission_r > 0.0:
            alpha = MathMax(0.01, MathMin(1.0, C.Execution_Cost_Slippage_EWMA_Alpha))
            if self.m_commission_samples <= 0:
                self.m_rolling_commission_r = commission_r
            else:
                self.m_rolling_commission_r = alpha * commission_r + (1.0 - alpha) * self.m_rolling_commission_r
            self.m_commission_samples += 1
        logger.Event("INFO", "EXECUTION_DEAL_COST", "deal=" + IntegerToString(int(trans.deal)) + ";position_id=" + IntegerToString(int(position_id)) + ";entry_type=" + IntegerToString(int(entry_type)) + ";commission=" + DoubleToString(commission, 2) + ";fee=" + DoubleToString(fee, 2) + ";risk_money=" + DoubleToString(risk_money, 2) + ";commission_r=" + DoubleToString(commission_r, 4) + ";rolling_commission_r=" + DoubleToString(self.m_rolling_commission_r, 4))

    def TradingEnabledForThisBuild(self, logger):
        if not C.EnableTrading:
            return False
        if C.Demo_Only_Execution and AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO:
            logger.Event("ERROR", "LIVE_EXECUTION_BLOCKED", "EnableTrading=true but account is not demo. Order sending blocked.")
            return False
        if not TerminalInfoInteger(TERMINAL_TRADE_ALLOWED):
            logger.Event("WARN", "LIVE_EXECUTION_BLOCKED", "Terminal algo trading is disabled.")
            return False
        if not MQLInfoInteger(MQL_TRADE_ALLOWED):
            logger.Event("WARN", "LIVE_EXECUTION_BLOCKED", "EA trading permission is disabled for this chart/test.")
            return False
        return True

    def HasOpenPosition(self):
        total_positions = PositionsTotal()
        for i in range(0, total_positions):
            ticket = PositionGetTicket(i)
            if ticket == 0:
                continue
            if not PositionSelectByTicket(ticket):
                continue
            if PositionGetString(POSITION_SYMBOL) == _Symbol and int(PositionGetInteger(POSITION_MAGIC)) == C.MagicNumber:
                return True
        return False

    def Open(self, signal, risk, logger):
        if not signal.valid or not risk.valid:
            return False
        if C.Block_Live_When_Position_Open and self.HasOpenPosition():
            logger.Event("INFO", "LIVE_SKIP_OPEN_POSITION", "Existing CAVB demo position is already active.")
            return False
        self.m_trade.SetExpertMagicNumber(int(C.MagicNumber))
        self.m_trade.SetDeviationInPoints(C.Max_Deviation_Points)
        partial_runner = self.PartialRunnerEligible(signal, risk.volume)
        comment = self.BuildPositionComment(signal, partial_runner)
        take_profit = risk.take_profit_price
        if partial_runner:
            base_rr = (signal.risk_reward_ratio if signal.risk_reward_ratio > 0.0 else risk.effective_rr)
            runner_rr = (C.Partial_Runner_Absolute_Target_R if C.Partial_Runner_Absolute_Target_R > 0.0 else MathMin(C.Partial_Runner_Max_RR, base_rr * C.Partial_Runner_Extended_RR_Multiplier))
            distance = risk.stop_distance_price * runner_rr
            take_profit = (risk.entry_price + distance if signal.direction == SIGNAL_LONG else risk.entry_price - distance)
            take_profit = NormalizeDouble(take_profit, int(SymbolInfoInteger(_Symbol, SYMBOL_DIGITS)))
        sent = False
        self.m_pending_risk_money = risk.risk_money
        if signal.direction == SIGNAL_LONG:
            sent = self.m_trade.Buy(risk.volume, _Symbol, 0.0, risk.stop_price, take_profit, comment)
        elif signal.direction == SIGNAL_SHORT:
            sent = self.m_trade.Sell(risk.volume, _Symbol, 0.0, risk.stop_price, take_profit, comment)
        detail = "signal_id=" + signal.signal_id + ";direction=" + CAVB_DirectionToString(signal.direction) + ";volume=" + DoubleToString(risk.volume, 2) + ";sl=" + DoubleToString(risk.stop_price, int(SymbolInfoInteger(_Symbol, SYMBOL_DIGITS))) + ";tp=" + DoubleToString(take_profit, int(SymbolInfoInteger(_Symbol, SYMBOL_DIGITS))) + ";partial_runner=" + (("1" if partial_runner else "0")) + ";requested_price=" + DoubleToString(risk.entry_price, int(SymbolInfoInteger(_Symbol, SYMBOL_DIGITS))) + ";fill_price=" + DoubleToString(self.m_trade.ResultPrice(), int(SymbolInfoInteger(_Symbol, SYMBOL_DIGITS))) + ";slippage_points=" + DoubleToString((MathAbs(self.m_trade.ResultPrice() - risk.entry_price) / SymbolInfoDouble(_Symbol, SYMBOL_POINT) if risk.stop_distance_points > 0.0 else 0.0), 1) + ";slippage_r=" + DoubleToString((MathAbs(self.m_trade.ResultPrice() - risk.entry_price) / risk.stop_distance_price if risk.stop_distance_price > 0.0 else 0.0), 4) + ";retcode=" + IntegerToString(int(self.m_trade.ResultRetcode())) + ";comment=" + self.m_trade.ResultRetcodeDescription()
        if sent:
            realized_slippage_r = (MathAbs(self.m_trade.ResultPrice() - risk.entry_price) / risk.stop_distance_price if risk.stop_distance_price > 0.0 else 0.0)
            alpha = MathMax(0.01, MathMin(1.0, C.Execution_Cost_Slippage_EWMA_Alpha))
            if self.m_slippage_samples <= 0:
                self.m_rolling_slippage_r = realized_slippage_r
            else:
                self.m_rolling_slippage_r = alpha * realized_slippage_r + (1.0 - alpha) * self.m_rolling_slippage_r
            self.m_slippage_samples += 1
            logger.Event("INFO", "LIVE_DEMO_ORDER_SENT", detail)
            return True
        logger.Event("ERROR", "LIVE_DEMO_ORDER_FAILED", detail)
        return False

