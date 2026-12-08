#ifndef CAVB_TRADE_THESIS_ENGINE_MQH
#define CAVB_TRADE_THESIS_ENGINE_MQH

#include "Types.mqh"

double CAVB_DynamicThesisScore(const MarketSnapshot &snapshot, const ENUM_SIGNAL_DIRECTION direction)
{
   if(!snapshot.valid || (direction != SIGNAL_LONG && direction != SIGNAL_SHORT))
      return -10.0;

   double sign = direction == SIGNAL_LONG ? 1.0 : -1.0;
   double score = 0.0;
   double di_separation = direction == SIGNAL_LONG
      ? snapshot.plus_di_trigger - snapshot.minus_di_trigger
      : snapshot.minus_di_trigger - snapshot.plus_di_trigger;
   double directional_momentum = sign * snapshot.two_bar_momentum_atr;
   double directional_macd = sign * snapshot.macd_histogram;
   double macro_distance = snapshot.atr_macro > 0.0
      ? sign * (snapshot.macro_close - snapshot.ema_macro) / snapshot.atr_macro
      : 0.0;
   double ema200_alignment = sign * snapshot.ema200_distance_atr;

   if(macro_distance > 0.0)
      score += 1.0;
   else if(macro_distance < -0.20)
      score -= 1.0;

   if(di_separation >= 8.0)
      score += 2.0;
   else if(di_separation >= 3.0)
      score += 1.0;
   else if(di_separation < -3.0)
      score -= 2.0;

   if(directional_momentum >= 0.20)
      score += 2.0;
   else if(directional_momentum >= 0.0)
      score += 0.5;
   else if(directional_momentum <= -0.25)
      score -= 2.0;

   if(directional_macd >= 0.0)
      score += 1.0;
   else
      score -= 1.0;
   if(ema200_alignment >= 0.0)
      score += 1.0;
   else
      score -= 1.0;
   if(snapshot.breakout_efficiency >= 0.25)
      score += 1.0;
   if(snapshot.tick_volume_ratio >= 0.80 && snapshot.tick_volume_ratio <= 2.40)
      score += 0.5;
   return score;
}

#endif
