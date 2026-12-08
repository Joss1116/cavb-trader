#ifndef CAVB_RISK_GUARDIAN_MQH
#define CAVB_RISK_GUARDIAN_MQH

#include "Config.mqh"
#include "Types.mqh"
#include <Trade\Trade.mqh>

class CAVBRiskGuardian
{
private:
   double m_peak_equity;
   double m_daily_start_equity;
   double m_monthly_start_equity;
   double m_funded_initial_balance;
   double m_funded_daily_start_balance;
   double m_funded_highest_daily_balance;
   int m_funded_last_trade_day_key;
   int m_funded_trading_days;
   int m_funded_daily_safety_stops;
   int m_funded_total_safety_stops;
   CTrade m_trade;

   void CloseManagedPositions()
   {
      if(!Funded_Close_Positions_On_Limit)
         return;
      m_trade.SetExpertMagicNumber((long)MagicNumber);
      m_trade.SetDeviationInPoints(Max_Deviation_Points);
      for(int i = PositionsTotal() - 1; i >= 0; i--)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket == 0 || !PositionSelectByTicket(ticket))
            continue;
         if((ulong)PositionGetInteger(POSITION_MAGIC) != MagicNumber)
            continue;
         m_trade.PositionClose(ticket);
      }
   }
   int m_daily_key;
   int m_monthly_key;
   datetime m_recovery_until;
   bool m_locked;
   string m_lock_reason;

   int DateKey(const datetime when) const
   {
      MqlDateTime value;
      TimeToStruct(when, value);
      return value.year * 10000 + value.mon * 100 + value.day;
   }

   int FundedDateKey(const datetime when) const
   {
      return DateKey(when - Funded_Daily_Reset_Hour_Server * 3600);
   }

   int MonthKey(const datetime when) const
   {
      MqlDateTime value;
      TimeToStruct(when, value);
      return value.year * 100 + value.mon;
   }

   void Lock(const string reason)
   {
      if(!m_locked)
         m_lock_reason = reason;
      m_locked = true;
   }

public:
   CAVBRiskGuardian()
   {
      m_peak_equity = 0.0;
      m_daily_start_equity = 0.0;
      m_monthly_start_equity = 0.0;
      m_funded_initial_balance = 0.0;
      m_funded_daily_start_balance = 0.0;
      m_funded_highest_daily_balance = 0.0;
      m_funded_last_trade_day_key = 0;
      m_funded_trading_days = 0;
      m_funded_daily_safety_stops = 0;
      m_funded_total_safety_stops = 0;
      m_daily_key = 0;
      m_monthly_key = 0;
      m_recovery_until = 0;
      m_locked = false;
      m_lock_reason = "";
   }

   void Init()
   {
      m_peak_equity = AccountInfoDouble(ACCOUNT_EQUITY);
      m_daily_start_equity = m_peak_equity;
      m_monthly_start_equity = m_peak_equity;
      m_daily_key = Use_Funded_Account_Policy ? FundedDateKey(TimeCurrent()) : DateKey(TimeCurrent());
      m_monthly_key = MonthKey(TimeCurrent());
      double current_balance = AccountInfoDouble(ACCOUNT_BALANCE);
      m_funded_initial_balance = Funded_Initial_Balance > 0.0 ? Funded_Initial_Balance : current_balance;
      m_funded_daily_start_balance = current_balance;
      m_funded_highest_daily_balance = MathMax(m_funded_initial_balance, current_balance);
      m_funded_last_trade_day_key = 0;
      m_funded_trading_days = 0;
      m_funded_daily_safety_stops = 0;
      m_funded_total_safety_stops = 0;
      m_recovery_until = 0;
      m_locked = false;
      m_lock_reason = "";
   }

   bool Locked() const
   {
      return m_locked;
   }

   string LockReason() const
   {
      return m_lock_reason;
   }

   double DailyDrawdownPercent() const
   {
      double equity = AccountInfoDouble(ACCOUNT_EQUITY);
      if(m_daily_start_equity <= 0.0)
         return 0.0;

      return MathMax(0.0, (m_daily_start_equity - equity) / m_daily_start_equity * 100.0);
   }

   double EquityDrawdownPercent() const
   {
      double equity = AccountInfoDouble(ACCOUNT_EQUITY);
      if(m_peak_equity <= 0.0)
         return 0.0;

      return MathMax(0.0, (m_peak_equity - equity) / m_peak_equity * 100.0);
   }

   double MonthlyReturnPercent() const
   {
      double equity = AccountInfoDouble(ACCOUNT_EQUITY);
      if(m_monthly_start_equity <= 0.0)
         return 0.0;

      return (equity - m_monthly_start_equity) / m_monthly_start_equity * 100.0;
   }

   double RiskThrottleMultiplier() const
   {
      if(!Use_Risk_Guardian_Risk_Throttle)
         return 1.0;

      double multiplier = 1.0;
      double daily_dd = DailyDrawdownPercent();
      double equity_dd = EquityDrawdownPercent();
      double monthly_return = MonthlyReturnPercent();

      if(Guardian_Daily_Soft_Loss_Percent > 0.0 && daily_dd >= Guardian_Daily_Soft_Loss_Percent)
         multiplier *= MathMax(Guardian_Risk_Throttle_Min, 1.0 - (daily_dd / MathMax(Max_Daily_Loss_Percent, Guardian_Daily_Soft_Loss_Percent * 2.0)));

      if(Guardian_EquityDD_Soft_Percent > 0.0 && equity_dd >= Guardian_EquityDD_Soft_Percent)
         multiplier *= MathMax(Guardian_Risk_Throttle_Min, 1.0 - (equity_dd / MathMax(Max_Equity_Drawdown_Percent, Guardian_EquityDD_Soft_Percent * 2.0)));

      if(monthly_return >= Guardian_Monthly_Profit_Boost_Trigger_Percent)
         multiplier *= MathMin(Guardian_Monthly_Profit_Risk_Boost, Guardian_Max_Risk_Boost);

      return MathMax(Guardian_Risk_Throttle_Min, MathMin(Guardian_Max_Risk_Boost, multiplier));
   }

   void RegisterTradingDay(const datetime when)
   {
      if(!Use_Funded_Account_Policy)
         return;
      int trade_day_key = FundedDateKey(when);
      if(trade_day_key != m_funded_last_trade_day_key)
      {
         m_funded_last_trade_day_key = trade_day_key;
         m_funded_trading_days++;
      }
   }

   int FundedTradingDays() const
   {
      return m_funded_trading_days;
   }

   int FundedDailySafetyStops() const
   {
      return m_funded_daily_safety_stops;
   }

   int FundedTotalSafetyStops() const
   {
      return m_funded_total_safety_stops;
   }

   void ApplyRiskThrottle(SignalResult &signal) const
   {
      if(!Use_Risk_Guardian_Risk_Throttle)
         return;

      signal.risk_multiplier *= RiskThrottleMultiplier();
   }

   void Update()
   {
      datetime now = TimeCurrent();
      int current_key = Use_Funded_Account_Policy ? FundedDateKey(now) : DateKey(now);
      int current_month_key = MonthKey(now);
      double equity = AccountInfoDouble(ACCOUNT_EQUITY);

      if(m_locked && m_lock_reason == "MAX_EQUITY_DRAWDOWN" && Use_Risk_Guardian_Recovery_Cooldown && m_recovery_until > 0 && now >= m_recovery_until)
      {
         m_locked = false;
         m_lock_reason = "";
         m_recovery_until = 0;
         if(Guardian_Reset_Peak_After_Recovery)
            m_peak_equity = equity;
      }

      if(current_key != m_daily_key)
      {
         m_daily_key = current_key;
         m_daily_start_equity = equity;
         double current_balance = AccountInfoDouble(ACCOUNT_BALANCE);
         m_funded_daily_start_balance = current_balance;
         if(current_balance > m_funded_highest_daily_balance)
            m_funded_highest_daily_balance = current_balance;
         if(m_locked && (m_lock_reason == "DAILY_LOSS_LIMIT" || m_lock_reason == "FUNDED_DAILY_LOSS"))
         {
            m_locked = false;
            m_lock_reason = "";
         }
      }

      if(current_month_key != m_monthly_key)
      {
         m_monthly_key = current_month_key;
         m_monthly_start_equity = equity;
      }

      if(equity > m_peak_equity)
         m_peak_equity = equity;

      if(!Use_Risk_Guardian_Locks)
         return;

      if(Use_Funded_Account_Policy && m_funded_initial_balance > 0.0)
      {
         double daily_limit_money = m_funded_initial_balance * Funded_Daily_Loss_Limit_Percent / 100.0;
         double daily_equity_floor = m_funded_daily_start_balance - daily_limit_money;
         if(Funded_Daily_Loss_Limit_Percent > 0.0 && equity <= daily_equity_floor)
         {
            m_funded_daily_safety_stops++;
            CloseManagedPositions();
            Lock("FUNDED_DAILY_LOSS");
            Print("CAVB funded daily safety stop activated. Equity=", equity, ";floor=", daily_equity_floor);
            return;
         }

         double total_anchor = Funded_Use_Trailing_Total_Limit
            ? MathMax(m_funded_initial_balance, m_funded_highest_daily_balance)
            : m_funded_initial_balance;
         double total_equity_floor = total_anchor - m_funded_initial_balance * Funded_Total_Loss_Limit_Percent / 100.0;
         if(Funded_Total_Loss_Limit_Percent > 0.0 && equity <= total_equity_floor)
         {
            m_funded_total_safety_stops++;
            CloseManagedPositions();
            Lock("FUNDED_TOTAL_LOSS");
            Print("CAVB funded total safety stop activated. Equity=", equity, ";floor=", total_equity_floor);
            return;
         }

         double balance = AccountInfoDouble(ACCOUNT_BALANCE);
         double target_balance = m_funded_initial_balance * (1.0 + Funded_Profit_Target_Percent / 100.0);
         if(Funded_Lock_When_Target_Reached && Funded_Profit_Target_Percent > 0.0
            && balance >= target_balance && PositionsTotal() == 0
            && (Funded_Min_Trading_Days <= 0 || m_funded_trading_days >= Funded_Min_Trading_Days))
         {
            Lock("FUNDED_TARGET_REACHED");
            return;
         }
      }

      if(Lock_After_Daily_Limit && Max_Daily_Loss_Percent > 0.0 && m_daily_start_equity > 0.0)
      {
         double daily_dd_percent = (m_daily_start_equity - equity) / m_daily_start_equity * 100.0;
         if(daily_dd_percent >= Max_Daily_Loss_Percent)
         {
            Lock("DAILY_LOSS_LIMIT");
            return;
         }
      }

      if(Max_Equity_Drawdown_Percent > 0.0 && m_peak_equity > 0.0)
      {
         double equity_dd_percent = (m_peak_equity - equity) / m_peak_equity * 100.0;
         if(equity_dd_percent >= Max_Equity_Drawdown_Percent)
         {
            if(Use_Risk_Guardian_Recovery_Cooldown && Guardian_EquityDD_Cooldown_Days > 0)
               m_recovery_until = now + Guardian_EquityDD_Cooldown_Days * 86400;
            Lock("MAX_EQUITY_DRAWDOWN");
         }
      }
   }
};

#endif
