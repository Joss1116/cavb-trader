#ifndef CAVB_REGIME_ENGINE_MQH
#define CAVB_REGIME_ENGINE_MQH

#include "Config.mqh"
#include "Utils.mqh"

class CAVBRegimeEngine
{
private:
   double ClampScore(const double value) const
   {
      return MathMax(0.0, MathMin(100.0, value));
   }

public:
   RegimeState Analyze(const MarketSnapshot &snapshot) const
   {
      RegimeState state;
      ZeroMemory(state);
      state.regime = REGIME_UNKNOWN;
      state.confidence = 0.0;
      state.trend_score = 0.0;
      state.volatility_score = 0.0;
      state.structure_score = 0.0;
      state.label = "UNKNOWN";

      if(!snapshot.valid)
         return state;

      double slope_score = MathAbs(snapshot.normalized_ema_slope) / MathMax(TrendSlopeMinATR, 0.01) * 35.0;
      double macro_distance_score = MathMin(MathAbs(snapshot.macro_ema_distance_atr), 4.0) * 8.0;
      double adx_score = snapshot.adx_trigger / 35.0 * 35.0;
      double ema_alignment_score = MathAbs(snapshot.ema_alignment_score) * 12.0;
      state.trend_score = ClampScore(slope_score + macro_distance_score + adx_score + ema_alignment_score);

      double volume_score = snapshot.tick_volume_ratio * 25.0;
      double expansion_score = snapshot.expansion_atr * 25.0;
      double breakout_score = snapshot.breakout_range_atr * 10.0;
      state.volatility_score = ClampScore(volume_score + expansion_score + breakout_score);

      double body_score = snapshot.body_ratio * 40.0;
      double impulse_score = MathMin(snapshot.impulse_score, 3.0) * 15.0;
      state.structure_score = ClampScore(body_score + impulse_score + MathAbs(snapshot.close_location - 0.5) * 30.0 + MathAbs(snapshot.market_structure_score) * 20.0);

      bool trend_up = snapshot.macro_close > snapshot.ema_macro && snapshot.normalized_ema_slope >= TrendSlopeMinATR;
      bool trend_down = snapshot.macro_close < snapshot.ema_macro && snapshot.normalized_ema_slope <= -TrendSlopeMinATR;
      bool high_volatility = snapshot.tick_volume_ratio >= 2.30 || snapshot.expansion_atr >= 1.80 || snapshot.impulse_score >= 2.40;
      bool breakout = snapshot.breakout_range_atr >= 1.50 && snapshot.body_ratio >= 0.35 && snapshot.tick_volume_ratio >= 0.90;
      bool range = snapshot.adx_trigger > 0.0 && snapshot.adx_trigger < 18.0 && MathAbs(snapshot.normalized_ema_slope) < Neutral_Max_Slope_ATR;
      bool low_volatility = snapshot.tick_volume_ratio > 0.0 && snapshot.tick_volume_ratio < 0.70 && snapshot.expansion_atr < 0.50;
      bool compression = snapshot.bollinger_width_atr > 0.0
         && snapshot.bollinger_width_atr <= 2.20
         && snapshot.range_compression_ratio > 0.0
         && snapshot.range_compression_ratio <= 0.85
         && snapshot.adx_trigger < 24.0;

      if(high_volatility)
      {
         state.regime = REGIME_HIGH_VOLATILITY;
         state.confidence = ClampScore(55.0 + state.volatility_score * 0.45);
      }
      else if(trend_up)
      {
         state.regime = REGIME_TREND_UP;
         state.confidence = ClampScore(50.0 + state.trend_score * 0.50);
      }
      else if(trend_down)
      {
         state.regime = REGIME_TREND_DOWN;
         state.confidence = ClampScore(50.0 + state.trend_score * 0.50);
      }
      else if(breakout)
      {
         state.regime = REGIME_BREAKOUT;
         state.confidence = ClampScore(45.0 + state.volatility_score * 0.40 + state.structure_score * 0.15);
      }
      else if(range)
      {
         state.regime = REGIME_RANGE;
         state.confidence = ClampScore(55.0 + (18.0 - snapshot.adx_trigger) * 1.50);
      }
      else if(compression)
      {
         state.regime = REGIME_COMPRESSION;
         state.confidence = ClampScore(55.0 + (2.20 - snapshot.bollinger_width_atr) * 12.0 + (0.85 - snapshot.range_compression_ratio) * 25.0);
      }
      else if(low_volatility)
      {
         state.regime = REGIME_LOW_VOLATILITY;
         state.confidence = ClampScore(55.0 + (0.70 - snapshot.tick_volume_ratio) * 30.0);
      }
      else
      {
         state.regime = REGIME_TRANSITION;
         state.confidence = 50.0;
      }

      state.label = CAVB_RegimeToString(state.regime);
      return state;
   }

   ENUM_CAVB_REGIME Classify(const MarketSnapshot &snapshot) const
   {
      if(!snapshot.valid)
         return REGIME_UNKNOWN;

      RegimeState state = Analyze(snapshot);

      if(state.regime == REGIME_TREND_UP)
         return REGIME_LONG;
      if(state.regime == REGIME_TREND_DOWN)
         return REGIME_SHORT;

      return REGIME_NEUTRAL;
   }

   bool VolatilityPass(const MarketSnapshot &snapshot, ENUM_BLOCK_REASON &reason) const
   {
      reason = BLOCK_NONE;

      if(!snapshot.valid || snapshot.atr_trigger <= 0.0)
      {
         reason = BLOCK_DATA_INVALID;
         return false;
      }

      double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
      if(Min_ATR_Points > 0.0 && point > 0.0 && snapshot.atr_trigger / point < Min_ATR_Points)
      {
         reason = BLOCK_LOW_VOLATILITY;
         return false;
      }

      return true;
   }
};

#endif
