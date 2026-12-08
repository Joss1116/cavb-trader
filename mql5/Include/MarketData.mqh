#ifndef CAVB_MARKET_DATA_MQH
#define CAVB_MARKET_DATA_MQH

#include "Config.mqh"
#include "Indicators.mqh"

class CAVBMarketData
{
private:
   string m_symbol;
   ENUM_TIMEFRAMES m_trigger_tf;
   ENUM_TIMEFRAMES m_trend_tf;
   datetime m_last_processed_bar_time;
   SymbolSpecs m_specs;

   bool LoadRates(const string symbol, const ENUM_TIMEFRAMES timeframe, const int start_shift, const int count, MqlRates &rates[]) const
   {
      ArraySetAsSeries(rates, true);
      return CopyRates(symbol, timeframe, start_shift, count, rates) == count;
   }

public:
   CAVBMarketData()
   {
      m_symbol = "";
      m_trigger_tf = PERIOD_CURRENT;
      m_trend_tf = PERIOD_CURRENT;
      m_last_processed_bar_time = 0;
   }

   bool Init(const string symbol, const ENUM_TIMEFRAMES trigger_tf, const ENUM_TIMEFRAMES trend_tf, SymbolSpecs &specs)
   {
      m_symbol = symbol;
      m_trigger_tf = trigger_tf;
      m_trend_tf = trend_tf;

      if(!CAVB_LoadSymbolSpecs(symbol, m_specs))
         return false;

      specs = m_specs;
      return true;
   }

   bool IsNewTriggerBar()
   {
      datetime current_bar_time = iTime(m_symbol, m_trigger_tf, 0);
      if(current_bar_time <= 0)
         return false;

      if(current_bar_time == m_last_processed_bar_time)
         return false;

      m_last_processed_bar_time = current_bar_time;
      return true;
   }

   bool BuildSnapshot(CAVBIndicators &indicators,
                      const int ema_slope_lookback,
                      const int breakout_lookback,
                      MarketSnapshot &snapshot) const
   {
      ZeroMemory(snapshot);
      snapshot.valid = false;
      snapshot.invalid_reason = "";

      MqlTick tick;
      if(!SymbolInfoTick(m_symbol, tick))
      {
         snapshot.invalid_reason = "NO_TICK";
         return false;
      }

      if(!indicators.Ready(ema_slope_lookback))
      {
         snapshot.invalid_reason = "INDICATORS_NOT_READY";
         return false;
      }

      int trigger_count = MathMax(MathMax(MathMax(8, breakout_lookback + 2), Volume_Lookback + 2), MathMax(Trigger_EMA200_Period + 5, MathMax(Trigger_EMA50_Period + 5, Bollinger_Period + 5)));
      trigger_count = MathMax(trigger_count, Ichimoku_Senkou_Period + Ichimoku_Kijun_Period + 5);
      MqlRates trigger_rates[];
      if(!LoadRates(m_symbol, m_trigger_tf, 0, trigger_count, trigger_rates))
      {
         snapshot.invalid_reason = "TRIGGER_RATES_INCOMPLETE";
         return false;
      }

      MqlRates macro_rates[];
      if(!LoadRates(m_symbol, m_trend_tf, 1, ema_slope_lookback + 1, macro_rates))
      {
         snapshot.invalid_reason = "MACRO_RATES_INCOMPLETE";
         return false;
      }

      MqlRates daily_rates[];
      bool daily_context_ready = LoadRates(m_symbol, PERIOD_D1, 1, 6, daily_rates);

      MqlRates weekly_rates[];
      bool weekly_context_ready = LoadRates(m_symbol, PERIOD_W1, 1, 3, weekly_rates);

      double atr_trigger = 0.0;
      double ema_trigger = 0.0;
      double ema50_trigger = 0.0;
      double bollinger_upper = 0.0;
      double bollinger_lower = 0.0;
      double atr_macro = 0.0;
      double ema_macro = 0.0;
      double ema_macro_past = 0.0;
      double adx_trigger = 0.0;
      double plus_di_trigger = 0.0;
      double minus_di_trigger = 0.0;
      double rsi_trigger = 50.0;
      double ichimoku_tenkan = 0.0;
      double ichimoku_kijun = 0.0;
      double ichimoku_span_a = 0.0;
      double ichimoku_span_b = 0.0;
      double macd_main = 0.0;
      double macd_signal = 0.0;
      double macd_main_past = 0.0;
      double macd_signal_past = 0.0;
      double ema200_trigger = 0.0;

      if(!indicators.TriggerATR(1, atr_trigger)
         || !indicators.TriggerEMA(1, ema_trigger)
         || !indicators.TriggerEMA50(1, ema50_trigger)
         || !indicators.TriggerBollingerUpper(1, bollinger_upper)
         || !indicators.TriggerBollingerLower(1, bollinger_lower)
         || !indicators.MacroATR(1, atr_macro)
         || !indicators.MacroEMA(1, ema_macro)
         || !indicators.MacroEMA(1 + ema_slope_lookback, ema_macro_past)
         || !indicators.TriggerADX(1, adx_trigger)
         || !indicators.TriggerPlusDI(1, plus_di_trigger)
         || !indicators.TriggerMinusDI(1, minus_di_trigger)
         || !indicators.TriggerRSI(1, rsi_trigger)
         || !indicators.TriggerIchimokuTenkan(1, ichimoku_tenkan)
         || !indicators.TriggerIchimokuKijun(1, ichimoku_kijun)
         || !indicators.TriggerIchimokuSpanA(1, ichimoku_span_a)
         || !indicators.TriggerIchimokuSpanB(1, ichimoku_span_b)
         || !indicators.TriggerMACDMain(1, macd_main)
         || !indicators.TriggerMACDSignal(1, macd_signal)
         || !indicators.TriggerMACDMain(2, macd_main_past)
         || !indicators.TriggerMACDSignal(2, macd_signal_past)
         || !indicators.TriggerEMA200(1, ema200_trigger))
      {
         snapshot.invalid_reason = "INDICATOR_BUFFER_INVALID";
         return false;
      }

      if(atr_trigger <= 0.0 || atr_macro <= 0.0)
      {
         snapshot.invalid_reason = "ATR_ZERO";
         return false;
      }

      MqlRates signal_bar = trigger_rates[1];
      double range = signal_bar.high - signal_bar.low;
      if(range <= 0.0)
      {
         snapshot.invalid_reason = "ZERO_RANGE_BAR";
         return false;
      }

      double breakout_high = -DBL_MAX;
      double breakout_low = DBL_MAX;
      for(int i = 2; i < breakout_lookback + 2; i++)
      {
         breakout_high = MathMax(breakout_high, trigger_rates[i].high);
         breakout_low = MathMin(breakout_low, trigger_rates[i].low);
      }

      double body = MathAbs(signal_bar.close - signal_bar.open);
      double upper_wick = signal_bar.high - MathMax(signal_bar.open, signal_bar.close);
      double lower_wick = MathMin(signal_bar.open, signal_bar.close) - signal_bar.low;
      double avg_tick_volume = 0.0;
      int volume_samples = 0;
      int volume_lookback = MathMax(1, Volume_Lookback);
      for(int i = 2; i < volume_lookback + 2; i++)
      {
         avg_tick_volume += (double)trigger_rates[i].tick_volume;
         volume_samples++;
      }
      if(volume_samples > 0)
         avg_tick_volume /= volume_samples;

      double avg_range = 0.0;
      int range_samples = 0;
      int range_lookback = MathMax(1, breakout_lookback);
      for(int i = 2; i < range_lookback + 2; i++)
      {
         avg_range += trigger_rates[i].high - trigger_rates[i].low;
         range_samples++;
      }
      if(range_samples > 0)
         avg_range /= range_samples;

      double previous_range = trigger_rates[2].high - trigger_rates[2].low;
      double prior_bar_return = trigger_rates[2].close - trigger_rates[2].open;
      double two_bar_momentum = signal_bar.close - trigger_rates[2].close;
      double signal_bar_direction = signal_bar.close >= signal_bar.open ? 1.0 : -1.0;

      snapshot.valid = true;
      snapshot.time = signal_bar.time;
      snapshot.bid = tick.bid;
      snapshot.ask = tick.ask;
      snapshot.spread = tick.ask - tick.bid;

      snapshot.trigger_open = signal_bar.open;
      snapshot.trigger_high = signal_bar.high;
      snapshot.trigger_low = signal_bar.low;
      snapshot.trigger_close = signal_bar.close;

      snapshot.atr_trigger = atr_trigger;
      snapshot.ema_trigger = ema_trigger;
      snapshot.ema50_trigger = ema50_trigger;
      snapshot.bollinger_upper = bollinger_upper;
      snapshot.bollinger_lower = bollinger_lower;
      snapshot.bollinger_width_atr = MathMax(0.0, bollinger_upper - bollinger_lower) / atr_trigger;

      snapshot.macro_close = macro_rates[0].close;
      snapshot.atr_macro = atr_macro;
      snapshot.ema_macro = ema_macro;
      snapshot.normalized_ema_slope = (ema_macro - ema_macro_past) / atr_macro;
      snapshot.macro_ema_distance_atr = (snapshot.macro_close - ema_macro) / atr_macro;
      snapshot.trigger_ema_distance_atr = (signal_bar.close - ema_trigger) / atr_trigger;
      snapshot.trend_strength_atr = MathAbs(snapshot.normalized_ema_slope);
      snapshot.daily_return_atr = 0.0;
      snapshot.daily_range_atr = 0.0;
      snapshot.daily_body_ratio = 0.0;
      if(daily_context_ready)
      {
         double daily_range_sum = 0.0;
         double daily_body_ratio_sum = 0.0;
         int daily_samples = 0;
         for(int i = 0; i < 5; i++)
         {
            double daily_range = daily_rates[i].high - daily_rates[i].low;
            if(daily_range > 0.0)
            {
               daily_range_sum += daily_range / atr_macro;
               daily_body_ratio_sum += MathAbs(daily_rates[i].close - daily_rates[i].open) / daily_range;
               daily_samples++;
            }
         }
         if(daily_samples > 0)
         {
            snapshot.daily_range_atr = daily_range_sum / daily_samples;
            snapshot.daily_body_ratio = daily_body_ratio_sum / daily_samples;
         }
         snapshot.daily_return_atr = (daily_rates[0].close - daily_rates[4].close) / atr_macro;
      }
      snapshot.weekly_return_atr = 0.0;
      snapshot.weekly_range_atr = 0.0;
      if(weekly_context_ready)
      {
         double weekly_range_sum = 0.0;
         int weekly_samples = 0;
         for(int i = 0; i < 2; i++)
         {
            double weekly_range = weekly_rates[i].high - weekly_rates[i].low;
            if(weekly_range > 0.0)
            {
               weekly_range_sum += weekly_range / atr_macro;
               weekly_samples++;
            }
         }
         if(weekly_samples > 0)
            snapshot.weekly_range_atr = weekly_range_sum / weekly_samples;
         snapshot.weekly_return_atr = (weekly_rates[0].close - weekly_rates[1].close) / atr_macro;
      }

      snapshot.body = body;
      snapshot.range = range;
      snapshot.body_ratio = body / range;
      snapshot.upper_wick = MathMax(0.0, upper_wick);
      snapshot.lower_wick = MathMax(0.0, lower_wick);
      snapshot.upper_wick_ratio = snapshot.upper_wick / range;
      snapshot.lower_wick_ratio = snapshot.lower_wick / range;
      snapshot.close_location = (signal_bar.close - signal_bar.low) / range;
      snapshot.expansion_atr = range / atr_trigger;
      snapshot.extension_atr = MathAbs(signal_bar.close - ema_trigger) / atr_trigger;
      snapshot.tick_volume = (double)signal_bar.tick_volume;
      snapshot.avg_tick_volume = avg_tick_volume;
      snapshot.tick_volume_ratio = avg_tick_volume > 0.0 ? snapshot.tick_volume / avg_tick_volume : 0.0;
      snapshot.prior_bar_return_atr = prior_bar_return / atr_trigger;
      snapshot.two_bar_momentum_atr = two_bar_momentum / atr_trigger;
      snapshot.trade_directional_momentum_atr = signal_bar_direction * two_bar_momentum / atr_trigger;
      snapshot.avg_range_atr = avg_range / atr_trigger;
      snapshot.range_compression_ratio = avg_range > 0.0 ? previous_range / avg_range : 0.0;
      snapshot.wick_pressure_ratio = (snapshot.upper_wick - snapshot.lower_wick) / range;
      snapshot.breakout_high = breakout_high;
      snapshot.breakout_low = breakout_low;
      snapshot.breakout_distance_atr = 0.0;
      if(signal_bar.close > breakout_high)
         snapshot.breakout_distance_atr = (signal_bar.close - breakout_high) / atr_trigger;
      else if(signal_bar.close < breakout_low)
         snapshot.breakout_distance_atr = (breakout_low - signal_bar.close) / atr_trigger;
      snapshot.breakout_range_atr = (breakout_high - breakout_low) / atr_trigger;
      snapshot.breakout_efficiency = snapshot.expansion_atr > 0.0 ? snapshot.breakout_distance_atr / snapshot.expansion_atr : 0.0;
      snapshot.liquidity_sweep_direction = 0.0;
      snapshot.liquidity_sweep_atr = 0.0;
      double high_sweep_atr = signal_bar.high > breakout_high && signal_bar.close < breakout_high ? (signal_bar.high - breakout_high) / atr_trigger : 0.0;
      double low_sweep_atr = signal_bar.low < breakout_low && signal_bar.close > breakout_low ? (breakout_low - signal_bar.low) / atr_trigger : 0.0;
      if(low_sweep_atr > high_sweep_atr && snapshot.close_location >= Institutional_Min_Rejection_Close)
      {
         snapshot.liquidity_sweep_direction = 1.0;
         snapshot.liquidity_sweep_atr = low_sweep_atr;
      }
      else if(high_sweep_atr > low_sweep_atr && snapshot.close_location <= 1.0 - Institutional_Min_Rejection_Close)
      {
         snapshot.liquidity_sweep_direction = -1.0;
         snapshot.liquidity_sweep_atr = high_sweep_atr;
      }
      snapshot.displacement_score = snapshot.body_ratio + snapshot.expansion_atr + MathMax(0.0, snapshot.tick_volume_ratio - 0.80) * 0.35;
      snapshot.institutional_flow_score = snapshot.liquidity_sweep_atr * 3.0 + snapshot.displacement_score + MathAbs(plus_di_trigger - minus_di_trigger) / 25.0 + MathMax(0.0, snapshot.breakout_range_atr) * 0.10;
      snapshot.impulse_score = snapshot.body_ratio * snapshot.expansion_atr * MathMax(1.0, snapshot.tick_volume_ratio);
      snapshot.adx_trigger = adx_trigger;
      snapshot.plus_di_trigger = plus_di_trigger;
      snapshot.minus_di_trigger = minus_di_trigger;
      snapshot.rsi_trigger = rsi_trigger;
      snapshot.di_pressure = plus_di_trigger - minus_di_trigger;
      snapshot.flow_pressure_score = (adx_trigger / 25.0) + (MathAbs(snapshot.di_pressure) / 25.0) + snapshot.trade_directional_momentum_atr + snapshot.breakout_efficiency + MathMin(snapshot.tick_volume_ratio, 2.5) * 0.25;
      snapshot.ichimoku_tenkan = ichimoku_tenkan;
      snapshot.ichimoku_kijun = ichimoku_kijun;
      snapshot.ichimoku_span_a = ichimoku_span_a;
      snapshot.ichimoku_span_b = ichimoku_span_b;
      snapshot.ichimoku_cloud_top = MathMax(ichimoku_span_a, ichimoku_span_b);
      snapshot.ichimoku_cloud_bottom = MathMin(ichimoku_span_a, ichimoku_span_b);
      snapshot.ichimoku_bias = 0.0;
      if(signal_bar.close > snapshot.ichimoku_cloud_top && ichimoku_tenkan > ichimoku_kijun)
         snapshot.ichimoku_bias = 1.0;
      else if(signal_bar.close < snapshot.ichimoku_cloud_bottom && ichimoku_tenkan < ichimoku_kijun)
         snapshot.ichimoku_bias = -1.0;
      snapshot.macd_main = macd_main;
      snapshot.macd_signal = macd_signal;
      snapshot.macd_histogram = macd_main - macd_signal;
      snapshot.macd_histogram_slope = (macd_main - macd_signal) - (macd_main_past - macd_signal_past);
      snapshot.ema200_trigger = ema200_trigger;
      snapshot.ema200_distance_atr = (signal_bar.close - ema200_trigger) / atr_trigger;
      snapshot.ema_alignment_score = 0.0;
      if(ema_trigger > ema50_trigger && ema50_trigger > ema200_trigger)
         snapshot.ema_alignment_score = 1.0;
      else if(ema_trigger < ema50_trigger && ema50_trigger < ema200_trigger)
         snapshot.ema_alignment_score = -1.0;

      int bullish_structure = 0;
      int bearish_structure = 0;
      for(int i = 1; i <= 4; i++)
      {
         if(trigger_rates[i].high > trigger_rates[i + 1].high && trigger_rates[i].low > trigger_rates[i + 1].low)
            bullish_structure++;
         else if(trigger_rates[i].high < trigger_rates[i + 1].high && trigger_rates[i].low < trigger_rates[i + 1].low)
            bearish_structure++;
      }
      snapshot.market_structure_score = (bullish_structure - bearish_structure) / 4.0;
      snapshot.supertrend_direction = 0.0;
      double supertrend_mid = (signal_bar.high + signal_bar.low) * 0.5;
      double supertrend_upper = supertrend_mid + atr_trigger * SuperTrend_ATR_Multiplier;
      double supertrend_lower = supertrend_mid - atr_trigger * SuperTrend_ATR_Multiplier;
      if(signal_bar.close > supertrend_lower && snapshot.macd_histogram >= 0.0)
         snapshot.supertrend_direction = 1.0;
      if(signal_bar.close < supertrend_upper && snapshot.macd_histogram <= 0.0)
         snapshot.supertrend_direction = -1.0;
      snapshot.supertrend_distance_atr = snapshot.supertrend_direction > 0.0 ? (signal_bar.close - supertrend_lower) / atr_trigger : (supertrend_upper - signal_bar.close) / atr_trigger;
      snapshot.scalping_opportunity_score = snapshot.flow_pressure_score + MathAbs(snapshot.macd_histogram) / atr_trigger + MathMax(0.0, snapshot.supertrend_distance_atr) * 0.25 + MathAbs(snapshot.ema200_distance_atr) * 0.10;
      MqlDateTime signal_dt;
      TimeToStruct(signal_bar.time, signal_dt);
      snapshot.trigger_hour = signal_dt.hour;
      snapshot.trigger_minute = signal_dt.min;

      return true;
   }
};

#endif













