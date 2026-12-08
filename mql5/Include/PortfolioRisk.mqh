#ifndef CAVB_PORTFOLIO_RISK_MQH
#define CAVB_PORTFOLIO_RISK_MQH

#include "Config.mqh"
#include "Types.mqh"

class CAVBPortfolioRisk
{
public:
   bool AllowsNewTrade(ENUM_BLOCK_REASON &reason) const
   {
      reason = BLOCK_NONE;
      int symbol_positions = 0;
      int total_positions = PositionsTotal();
      for(int i = 0; i < total_positions; i++)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket == 0)
            continue;
         if(PositionSelectByTicket(ticket) && PositionGetString(POSITION_SYMBOL) == _Symbol)
            symbol_positions++;
      }
      if(Max_Total_Positions > 0 && total_positions >= Max_Total_Positions)
      {
         reason = BLOCK_MAX_POSITIONS;
         return false;
      }
      if(Max_Positions_Per_Symbol > 0 && symbol_positions >= Max_Positions_Per_Symbol)
      {
         reason = BLOCK_MAX_POSITIONS;
         return false;
      }
      return true;
   }

   bool AllowsRisk(const RiskResult &candidate,
                   ENUM_BLOCK_REASON &reason,
                   double &current_risk_money,
                   double &projected_risk_percent) const
   {
      reason = BLOCK_NONE;
      current_risk_money = 0.0;
      projected_risk_percent = 0.0;

      if(!candidate.valid)
         return false;

      double symbol_risk_money = 0.0;
      int total_positions = PositionsTotal();
      for(int i = 0; i < total_positions; i++)
      {
         ulong ticket = PositionGetTicket(i);
         if(ticket == 0 || !PositionSelectByTicket(ticket))
            continue;
         if((long)PositionGetInteger(POSITION_MAGIC) != MagicNumber)
            continue;

         string symbol = PositionGetString(POSITION_SYMBOL);
         double stop = PositionGetDouble(POSITION_SL);
         if(stop <= 0.0)
         {
            reason = BLOCK_PORTFOLIO_RISK;
            return false;
         }

         ENUM_POSITION_TYPE position_type = (ENUM_POSITION_TYPE)PositionGetInteger(POSITION_TYPE);
         ENUM_ORDER_TYPE order_type = position_type == POSITION_TYPE_BUY ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
         double volume = PositionGetDouble(POSITION_VOLUME);
         double open_price = PositionGetDouble(POSITION_PRICE_OPEN);
         double stop_result = 0.0;
         if(!OrderCalcProfit(order_type, symbol, volume, open_price, stop, stop_result))
         {
            reason = BLOCK_PORTFOLIO_RISK;
            return false;
         }

         double position_risk = stop_result < 0.0 ? -stop_result : 0.0;
         current_risk_money += position_risk;
         if(symbol == _Symbol)
            symbol_risk_money += position_risk;
      }

      double capital = Risk_Use_Equity ? AccountInfoDouble(ACCOUNT_EQUITY) : AccountInfoDouble(ACCOUNT_BALANCE);
      if(capital <= 0.0)
      {
         reason = BLOCK_PORTFOLIO_RISK;
         return false;
      }

      double projected_total = current_risk_money + candidate.risk_money;
      double projected_symbol = symbol_risk_money + candidate.risk_money;
      projected_risk_percent = projected_total / capital * 100.0;

      if(Max_Portfolio_Risk_Percent > 0.0 && projected_risk_percent > Max_Portfolio_Risk_Percent + 0.0001)
      {
         reason = BLOCK_PORTFOLIO_RISK;
         return false;
      }
      if(Max_Symbol_Risk_Percent > 0.0 && projected_symbol / capital * 100.0 > Max_Symbol_Risk_Percent + 0.0001)
      {
         reason = BLOCK_PORTFOLIO_RISK;
         return false;
      }
      return true;
   }
};

#endif
