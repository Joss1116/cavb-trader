#ifndef CAVB_UTILS_MQH
#define CAVB_UTILS_MQH

#include "Types.mqh"

bool CAVB_IsValidNumber(const double value)
{
   return MathIsValidNumber(value) && value != EMPTY_VALUE;
}

string CAVB_RegimeToString(const ENUM_CAVB_REGIME regime)
{
   switch(regime)
   {
      case REGIME_NEUTRAL: return "NEUTRAL";
      case REGIME_LONG: return "LONG";
      case REGIME_SHORT: return "SHORT";
      case REGIME_TREND_UP: return "TREND_UP";
      case REGIME_TREND_DOWN: return "TREND_DOWN";
      case REGIME_RANGE: return "RANGE";
      case REGIME_BREAKOUT: return "BREAKOUT";
      case REGIME_HIGH_VOLATILITY: return "HIGH_VOLATILITY";
      case REGIME_LOW_VOLATILITY: return "LOW_VOLATILITY";
      case REGIME_COMPRESSION: return "COMPRESSION";
      case REGIME_TRANSITION: return "TRANSITION";
      case REGIME_UNKNOWN:
      default: return "UNKNOWN";
   }
}

string CAVB_DirectionToString(const ENUM_SIGNAL_DIRECTION direction)
{
   switch(direction)
   {
      case SIGNAL_LONG: return "LONG";
      case SIGNAL_SHORT: return "SHORT";
      case SIGNAL_NONE:
      default: return "NONE";
   }
}

string CAVB_BlockReasonToString(const ENUM_BLOCK_REASON reason)
{
   switch(reason)
   {
      case BLOCK_NEUTRAL_REGIME: return "NEUTRAL_REGIME";
      case BLOCK_LOW_VOLATILITY: return "LOW_VOLATILITY";
      case BLOCK_EXTREME_VOLATILITY: return "EXTREME_VOLATILITY";
      case BLOCK_NO_BREAKOUT: return "NO_BREAKOUT";
      case BLOCK_CANDLE_GEOMETRY: return "CANDLE_GEOMETRY";
      case BLOCK_EXCESS_EXTENSION: return "EXCESS_EXTENSION";
      case BLOCK_SPREAD: return "SPREAD";
      case BLOCK_SESSION: return "SESSION";
      case BLOCK_NEWS: return "NEWS";
      case BLOCK_SL_TOO_SMALL: return "SL_TOO_SMALL";
      case BLOCK_SL_TOO_LARGE: return "SL_TOO_LARGE";
      case BLOCK_MARGIN: return "MARGIN";
      case BLOCK_PORTFOLIO_RISK: return "PORTFOLIO_RISK";
      case BLOCK_DAILY_DD: return "DAILY_DD";
      case BLOCK_MAX_POSITIONS: return "MAX_POSITIONS";
      case BLOCK_COOLDOWN: return "COOLDOWN";
      case BLOCK_DATA_INVALID: return "DATA_INVALID";
      case BLOCK_DIRECTION_FILTER: return "DIRECTION_FILTER";
      case BLOCK_DAILY_TRADE_LIMIT: return "DAILY_TRADE_LIMIT";
      case BLOCK_NONE:
      default: return "NONE";
   }
}

double CAVB_NormalizePrice(const string symbol, const double price)
{
   int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   return NormalizeDouble(price, digits);
}

double CAVB_NormalizeVolume(const string symbol, const double volume)
{
   double min_volume = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
   double max_volume = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
   double step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);

   if(step <= 0.0)
      return 0.0;

   double normalized = MathFloor(volume / step) * step;
   normalized = MathMax(min_volume, MathMin(max_volume, normalized));

   int decimals = 0;
   double probe = step;
   while(decimals < 8 && MathAbs(probe - MathRound(probe)) > 0.00000001)
   {
      probe *= 10.0;
      decimals++;
   }

   return NormalizeDouble(normalized, decimals);
}

double CAVB_NormalizeVolumeUp(const string symbol, const double volume)
{
   double min_volume = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
   double max_volume = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
   double step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);

   if(step <= 0.0)
      return 0.0;

   double normalized = MathCeil((volume - 0.0000000001) / step) * step;
   normalized = MathMax(min_volume, MathMin(max_volume, normalized));

   int decimals = 0;
   double probe = step;
   while(decimals < 8 && MathAbs(probe - MathRound(probe)) > 0.00000001)
   {
      probe *= 10.0;
      decimals++;
   }

   return NormalizeDouble(normalized, decimals);
}

bool CAVB_LoadSymbolSpecs(const string symbol, SymbolSpecs &specs)
{
   specs.point = SymbolInfoDouble(symbol, SYMBOL_POINT);
   specs.digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   specs.tick_size = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE);
   specs.tick_value = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE);
   specs.volume_min = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
   specs.volume_max = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
   specs.volume_step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);
   specs.stops_level = (int)SymbolInfoInteger(symbol, SYMBOL_TRADE_STOPS_LEVEL);

   return specs.point > 0.0
      && specs.digits >= 0
      && specs.tick_size > 0.0
      && specs.tick_value > 0.0
      && specs.volume_min > 0.0
      && specs.volume_max >= specs.volume_min
      && specs.volume_step > 0.0;
}

string CAVB_BuildSignalId(const string symbol, const datetime time, const ENUM_SIGNAL_DIRECTION direction)
{
   return symbol + "_" + TimeToString(time, TIME_DATE | TIME_MINUTES) + "_" + CAVB_DirectionToString(direction);
}

#endif


