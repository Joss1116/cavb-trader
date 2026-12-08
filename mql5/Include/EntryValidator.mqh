#ifndef CAVB_ENTRY_VALIDATOR_MQH
#define CAVB_ENTRY_VALIDATOR_MQH

#include "Config.mqh"

class CAVBEntryValidator
{
private:
   bool MinutesInsideWindow(const int now_minutes, const int start_minutes, const int end_minutes) const
   {
      if(start_minutes <= end_minutes)
         return now_minutes >= start_minutes && now_minutes <= end_minutes;

      return now_minutes >= start_minutes || now_minutes <= end_minutes;
   }

   bool DateListed(const string list, const datetime when) const
   {
      if(StringLen(list) <= 0)
         return false;

      MqlDateTime value;
      TimeToStruct(when, value);
      string date_dash = StringFormat("%04d-%02d-%02d", value.year, value.mon, value.day);
      string date_dot = StringFormat("%04d.%02d.%02d", value.year, value.mon, value.day);

      string normalized = "," + list + ",";
      StringReplace(normalized, " ", "");
      return StringFind(normalized, "," + date_dash + ",") >= 0 || StringFind(normalized, "," + date_dot + ",") >= 0;
   }

public:
   bool SpreadPass(const MarketSnapshot &snapshot, ENUM_BLOCK_REASON &reason) const
   {
      reason = BLOCK_NONE;
      double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
      if(!snapshot.valid || point <= 0.0 || snapshot.atr_trigger <= 0.0)
      {
         reason = BLOCK_DATA_INVALID;
         return false;
      }

      double spread_points = snapshot.spread / point;
      if(Max_Spread_Points > 0 && spread_points > Max_Spread_Points)
      {
         reason = BLOCK_SPREAD;
         return false;
      }

      if(Max_Spread_ATR_Ratio > 0.0 && snapshot.spread / snapshot.atr_trigger > Max_Spread_ATR_Ratio)
      {
         reason = BLOCK_SPREAD;
         return false;
      }

      return true;
   }

   bool SessionPass(const datetime signal_time, ENUM_BLOCK_REASON &reason) const
   {
      reason = BLOCK_NONE;
      if(!Use_Session_Filter)
         return true;

      MqlDateTime current;
      TimeToStruct(signal_time, current);
      int now_minutes = current.hour * 60 + current.min;

      int start_minutes = Session_Start_Hour * 60 + Session_Start_Minute;
      int end_minutes = Session_End_Hour * 60 + Session_End_Minute;
      bool inside = MinutesInsideWindow(now_minutes, start_minutes, end_minutes);

      if(Use_Second_Session_Filter)
      {
         int start2_minutes = Session2_Start_Hour * 60 + Session2_Start_Minute;
         int end2_minutes = Session2_End_Hour * 60 + Session2_End_Minute;
         inside = inside || MinutesInsideWindow(now_minutes, start2_minutes, end2_minutes);
      }

      if(!inside)
      {
         reason = BLOCK_SESSION;
         return false;
      }

      return true;
   }

   bool NewsPass(const datetime signal_time, ENUM_BLOCK_REASON &reason) const
   {
      reason = BLOCK_NONE;
      if(!Use_News_Filter)
         return true;

      if(DateListed(News_Block_Dates, signal_time))
      {
         reason = BLOCK_NEWS;
         return false;
      }

      return true;
   }
};

#endif
