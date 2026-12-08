"""Traducido automaticamente desde RiskGuardian.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBRiskGuardian:
    def CloseManagedPositions(self):
        if not C.Funded_Close_Positions_On_Limit:
            return
        self.m_trade.SetExpertMagicNumber(int(C.MagicNumber))
        self.m_trade.SetDeviationInPoints(C.Max_Deviation_Points)
        for i in range(PositionsTotal() - 1, (0) - 1, -1):
            ticket = PositionGetTicket(i)
            if ticket == 0 or not PositionSelectByTicket(ticket):
                continue
            if int(PositionGetInteger(POSITION_MAGIC)) != C.MagicNumber:
                continue
            self.m_trade.PositionClose(ticket)

    def DateKey(self, when):
        value = MqlDateTime()
        value = TimeToStruct(when)
        return value.year * 10000 + value.mon * 100 + value.day

    def FundedDateKey(self, when):
        return self.DateKey(when - C.Funded_Daily_Reset_Hour_Server * 3600)

    def MonthKey(self, when):
        value = MqlDateTime()
        value = TimeToStruct(when)
        return value.year * 100 + value.mon

    def Lock(self, reason):
        if not self.m_locked:
            self.m_lock_reason = reason
        self.m_locked = True

    def __init__(self):
        self.m_peak_equity = 0.0
        self.m_daily_start_equity = 0.0
        self.m_monthly_start_equity = 0.0
        self.m_funded_initial_balance = 0.0
        self.m_funded_daily_start_balance = 0.0
        self.m_funded_highest_daily_balance = 0.0
        self.m_funded_last_trade_day_key = 0
        self.m_funded_trading_days = 0
        self.m_funded_daily_safety_stops = 0
        self.m_funded_total_safety_stops = 0
        self.m_trade = CTrade()
        self.m_daily_key = 0
        self.m_monthly_key = 0
        self.m_recovery_until = 0
        self.m_locked = False
        self.m_lock_reason = ""
        self.m_peak_equity = 0.0
        self.m_daily_start_equity = 0.0
        self.m_monthly_start_equity = 0.0
        self.m_funded_initial_balance = 0.0
        self.m_funded_daily_start_balance = 0.0
        self.m_funded_highest_daily_balance = 0.0
        self.m_funded_last_trade_day_key = 0
        self.m_funded_trading_days = 0
        self.m_funded_daily_safety_stops = 0
        self.m_funded_total_safety_stops = 0
        self.m_daily_key = 0
        self.m_monthly_key = 0
        self.m_recovery_until = 0
        self.m_locked = False
        self.m_lock_reason = ""

    def Init(self):
        self.m_peak_equity = AccountInfoDouble(ACCOUNT_EQUITY)
        self.m_daily_start_equity = self.m_peak_equity
        self.m_monthly_start_equity = self.m_peak_equity
        self.m_daily_key = (self.FundedDateKey(TimeCurrent()) if C.Use_Funded_Account_Policy else self.DateKey(TimeCurrent()))
        self.m_monthly_key = self.MonthKey(TimeCurrent())
        current_balance = AccountInfoDouble(ACCOUNT_BALANCE)
        self.m_funded_initial_balance = (C.Funded_Initial_Balance if C.Funded_Initial_Balance > 0.0 else current_balance)
        self.m_funded_daily_start_balance = current_balance
        self.m_funded_highest_daily_balance = MathMax(self.m_funded_initial_balance, current_balance)
        self.m_funded_last_trade_day_key = 0
        self.m_funded_trading_days = 0
        self.m_funded_daily_safety_stops = 0
        self.m_funded_total_safety_stops = 0
        self.m_recovery_until = 0
        self.m_locked = False
        self.m_lock_reason = ""

    def Locked(self):
        return self.m_locked

    def LockReason(self):
        return self.m_lock_reason

    def DailyDrawdownPercent(self):
        equity = AccountInfoDouble(ACCOUNT_EQUITY)
        if self.m_daily_start_equity <= 0.0:
            return 0.0
        return MathMax(0.0, (self.m_daily_start_equity - equity) / self.m_daily_start_equity * 100.0)

    def EquityDrawdownPercent(self):
        equity = AccountInfoDouble(ACCOUNT_EQUITY)
        if self.m_peak_equity <= 0.0:
            return 0.0
        return MathMax(0.0, (self.m_peak_equity - equity) / self.m_peak_equity * 100.0)

    def MonthlyReturnPercent(self):
        equity = AccountInfoDouble(ACCOUNT_EQUITY)
        if self.m_monthly_start_equity <= 0.0:
            return 0.0
        return (equity - self.m_monthly_start_equity) / self.m_monthly_start_equity * 100.0

    def RiskThrottleMultiplier(self):
        if not C.Use_Risk_Guardian_Risk_Throttle:
            return 1.0
        multiplier = 1.0
        daily_dd = self.DailyDrawdownPercent()
        equity_dd = self.EquityDrawdownPercent()
        monthly_return = self.MonthlyReturnPercent()
        if C.Guardian_Daily_Soft_Loss_Percent > 0.0 and daily_dd >= C.Guardian_Daily_Soft_Loss_Percent:
            multiplier *= MathMax(C.Guardian_Risk_Throttle_Min, 1.0 - (daily_dd / MathMax(C.Max_Daily_Loss_Percent, C.Guardian_Daily_Soft_Loss_Percent * 2.0)))
        if C.Guardian_EquityDD_Soft_Percent > 0.0 and equity_dd >= C.Guardian_EquityDD_Soft_Percent:
            multiplier *= MathMax(C.Guardian_Risk_Throttle_Min, 1.0 - (equity_dd / MathMax(C.Max_Equity_Drawdown_Percent, C.Guardian_EquityDD_Soft_Percent * 2.0)))
        if monthly_return >= C.Guardian_Monthly_Profit_Boost_Trigger_Percent:
            multiplier *= MathMin(C.Guardian_Monthly_Profit_Risk_Boost, C.Guardian_Max_Risk_Boost)
        return MathMax(C.Guardian_Risk_Throttle_Min, MathMin(C.Guardian_Max_Risk_Boost, multiplier))

    def RegisterTradingDay(self, when):
        if not C.Use_Funded_Account_Policy:
            return
        trade_day_key = self.FundedDateKey(when)
        if trade_day_key != self.m_funded_last_trade_day_key:
            self.m_funded_last_trade_day_key = trade_day_key
            self.m_funded_trading_days += 1

    def FundedTradingDays(self):
        return self.m_funded_trading_days

    def FundedDailySafetyStops(self):
        return self.m_funded_daily_safety_stops

    def FundedTotalSafetyStops(self):
        return self.m_funded_total_safety_stops

    def ApplyRiskThrottle(self, signal):
        if not C.Use_Risk_Guardian_Risk_Throttle:
            return
        signal.risk_multiplier *= self.RiskThrottleMultiplier()

    def Update(self):
        now = TimeCurrent()
        current_key = int((self.FundedDateKey(now) if C.Use_Funded_Account_Policy else self.DateKey(now)))
        current_month_key = self.MonthKey(now)
        equity = AccountInfoDouble(ACCOUNT_EQUITY)
        if self.m_locked and self.m_lock_reason == "MAX_EQUITY_DRAWDOWN" and C.Use_Risk_Guardian_Recovery_Cooldown and self.m_recovery_until > 0 and now >= self.m_recovery_until:
            self.m_locked = False
            self.m_lock_reason = ""
            self.m_recovery_until = 0
            if C.Guardian_Reset_Peak_After_Recovery:
                self.m_peak_equity = equity
        if current_key != self.m_daily_key:
            self.m_daily_key = current_key
            self.m_daily_start_equity = equity
            current_balance = AccountInfoDouble(ACCOUNT_BALANCE)
            self.m_funded_daily_start_balance = current_balance
            if current_balance > self.m_funded_highest_daily_balance:
                self.m_funded_highest_daily_balance = current_balance
            if self.m_locked and (self.m_lock_reason == "DAILY_LOSS_LIMIT" or self.m_lock_reason == "FUNDED_DAILY_LOSS"):
                self.m_locked = False
                self.m_lock_reason = ""
        if current_month_key != self.m_monthly_key:
            self.m_monthly_key = current_month_key
            self.m_monthly_start_equity = equity
        if equity > self.m_peak_equity:
            self.m_peak_equity = equity
        if not C.Use_Risk_Guardian_Locks:
            return
        if C.Use_Funded_Account_Policy and self.m_funded_initial_balance > 0.0:
            daily_limit_money = self.m_funded_initial_balance * C.Funded_Daily_Loss_Limit_Percent / 100.0
            daily_equity_floor = self.m_funded_daily_start_balance - daily_limit_money
            if C.Funded_Daily_Loss_Limit_Percent > 0.0 and equity <= daily_equity_floor:
                self.m_funded_daily_safety_stops += 1
                self.CloseManagedPositions()
                self.Lock("FUNDED_DAILY_LOSS")
                Print("CAVB funded daily safety stop activated. Equity=", equity, ";floor=", daily_equity_floor)
                return
            total_anchor = (MathMax(self.m_funded_initial_balance, self.m_funded_highest_daily_balance) if C.Funded_Use_Trailing_Total_Limit else self.m_funded_initial_balance)
            total_equity_floor = total_anchor - self.m_funded_initial_balance * C.Funded_Total_Loss_Limit_Percent / 100.0
            if C.Funded_Total_Loss_Limit_Percent > 0.0 and equity <= total_equity_floor:
                self.m_funded_total_safety_stops += 1
                self.CloseManagedPositions()
                self.Lock("FUNDED_TOTAL_LOSS")
                Print("CAVB funded total safety stop activated. Equity=", equity, ";floor=", total_equity_floor)
                return
            balance = AccountInfoDouble(ACCOUNT_BALANCE)
            target_balance = self.m_funded_initial_balance * (1.0 + C.Funded_Profit_Target_Percent / 100.0)
            if C.Funded_Lock_When_Target_Reached and C.Funded_Profit_Target_Percent > 0.0 and balance >= target_balance and PositionsTotal() == 0 and (C.Funded_Min_Trading_Days <= 0 or self.m_funded_trading_days >= C.Funded_Min_Trading_Days):
                self.Lock("FUNDED_TARGET_REACHED")
                return
        if C.Lock_After_Daily_Limit and C.Max_Daily_Loss_Percent > 0.0 and self.m_daily_start_equity > 0.0:
            daily_dd_percent = (self.m_daily_start_equity - equity) / self.m_daily_start_equity * 100.0
            if daily_dd_percent >= C.Max_Daily_Loss_Percent:
                self.Lock("DAILY_LOSS_LIMIT")
                return
        if C.Max_Equity_Drawdown_Percent > 0.0 and self.m_peak_equity > 0.0:
            equity_dd_percent = (self.m_peak_equity - equity) / self.m_peak_equity * 100.0
            if equity_dd_percent >= C.Max_Equity_Drawdown_Percent:
                if C.Use_Risk_Guardian_Recovery_Cooldown and C.Guardian_EquityDD_Cooldown_Days > 0:
                    self.m_recovery_until = now + C.Guardian_EquityDD_Cooldown_Days * 86400
                self.Lock("MAX_EQUITY_DRAWDOWN")

