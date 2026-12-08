"""Traducido automaticamente desde PortfolioRisk.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBPortfolioRisk:
    def __init__(self):
        pass

    def AllowsNewTrade(self, reason):
        reason.v = int(BLOCK_NONE)
        symbol_positions = 0
        total_positions = PositionsTotal()
        for i in range(0, total_positions):
            ticket = PositionGetTicket(i)
            if ticket == 0:
                continue
            if PositionSelectByTicket(ticket) and PositionGetString(POSITION_SYMBOL) == _Symbol:
                symbol_positions += 1
        if C.Max_Total_Positions > 0 and total_positions >= C.Max_Total_Positions:
            reason.v = int(BLOCK_MAX_POSITIONS)
            return False
        if C.Max_Positions_Per_Symbol > 0 and symbol_positions >= C.Max_Positions_Per_Symbol:
            reason.v = int(BLOCK_MAX_POSITIONS)
            return False
        return True

    def AllowsRisk(self, candidate, reason, current_risk_money, projected_risk_percent):
        reason.v = int(BLOCK_NONE)
        current_risk_money.v = 0.0
        projected_risk_percent.v = 0.0
        if not candidate.valid:
            return False
        symbol_risk_money = 0.0
        total_positions = PositionsTotal()
        for i in range(0, total_positions):
            ticket = PositionGetTicket(i)
            if ticket == 0 or not PositionSelectByTicket(ticket):
                continue
            if int(PositionGetInteger(POSITION_MAGIC)) != C.MagicNumber:
                continue
            symbol = PositionGetString(POSITION_SYMBOL)
            stop = PositionGetDouble(POSITION_SL)
            if stop <= 0.0:
                reason.v = int(BLOCK_PORTFOLIO_RISK)
                return False
            position_type = int(PositionGetInteger(POSITION_TYPE))
            order_type = (ORDER_TYPE_BUY if position_type == POSITION_TYPE_BUY else ORDER_TYPE_SELL)
            volume = PositionGetDouble(POSITION_VOLUME)
            open_price = PositionGetDouble(POSITION_PRICE_OPEN)
            stop_result = 0.0
            _t1 = Ref(stop_result)
            _t2 = not OrderCalcProfit(order_type, symbol, volume, open_price, stop, _t1)
            stop_result = _t1.v
            if _t2:
                reason.v = int(BLOCK_PORTFOLIO_RISK)
                return False
            position_risk = (-stop_result if stop_result < 0.0 else 0.0)
            current_risk_money.v += position_risk
            if symbol == _Symbol:
                symbol_risk_money += position_risk
        capital = (AccountInfoDouble(ACCOUNT_EQUITY) if C.Risk_Use_Equity else AccountInfoDouble(ACCOUNT_BALANCE))
        if capital <= 0.0:
            reason.v = int(BLOCK_PORTFOLIO_RISK)
            return False
        projected_total = current_risk_money.v + candidate.risk_money
        projected_symbol = symbol_risk_money + candidate.risk_money
        projected_risk_percent.v = projected_total / capital * 100.0
        if C.Max_Portfolio_Risk_Percent > 0.0 and projected_risk_percent.v > C.Max_Portfolio_Risk_Percent + 0.0001:
            reason.v = int(BLOCK_PORTFOLIO_RISK)
            return False
        if C.Max_Symbol_Risk_Percent > 0.0 and projected_symbol / capital * 100.0 > C.Max_Symbol_Risk_Percent + 0.0001:
            reason.v = int(BLOCK_PORTFOLIO_RISK)
            return False
        return True

