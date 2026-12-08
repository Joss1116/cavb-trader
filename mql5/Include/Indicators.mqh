#ifndef CAVB_INDICATORS_MQH
#define CAVB_INDICATORS_MQH

#include "Utils.mqh"

class CAVBIndicators
{
private:
   string m_symbol;
   ENUM_TIMEFRAMES m_trend_tf;
   ENUM_TIMEFRAMES m_trigger_tf;
   int m_ema_macro_handle;
   int m_atr_macro_handle;
   int m_ema_trigger_handle;
   int m_ema50_trigger_handle;
   int m_bollinger_trigger_handle;
   int m_atr_trigger_handle;
   int m_adx_trigger_handle;
   int m_rsi_trigger_handle;
   int m_ichimoku_trigger_handle;
   int m_macd_trigger_handle;
   int m_ema200_trigger_handle;

   bool ReadBuffer(const int handle, const int buffer_index, const int shift, double &value) const
   {
      double buffer[];
      ArraySetAsSeries(buffer, true);

      if(CopyBuffer(handle, buffer_index, shift, 1, buffer) != 1)
         return false;

      value = buffer[0];
      return CAVB_IsValidNumber(value);
   }

public:
   CAVBIndicators()
   {
      m_symbol = "";
      m_trend_tf = PERIOD_CURRENT;
      m_trigger_tf = PERIOD_CURRENT;
      m_ema_macro_handle = INVALID_HANDLE;
      m_atr_macro_handle = INVALID_HANDLE;
      m_ema_trigger_handle = INVALID_HANDLE;
      m_ema50_trigger_handle = INVALID_HANDLE;
      m_bollinger_trigger_handle = INVALID_HANDLE;
      m_atr_trigger_handle = INVALID_HANDLE;
      m_adx_trigger_handle = INVALID_HANDLE;
      m_rsi_trigger_handle = INVALID_HANDLE;
      m_ichimoku_trigger_handle = INVALID_HANDLE;
      m_macd_trigger_handle = INVALID_HANDLE;
      m_ema200_trigger_handle = INVALID_HANDLE;
   }

   bool Init(const string symbol,
             const ENUM_TIMEFRAMES trend_tf,
             const ENUM_TIMEFRAMES trigger_tf,
             const int ema_period,
             const int trigger_ema_period,
             const int trigger_ema50_period,
             const int bollinger_period,
             const double bollinger_deviation,
             const int atr_period,
             const int adx_period,
             const int rsi_period,
             const int ichimoku_tenkan,
             const int ichimoku_kijun,
             const int ichimoku_senkou,
             const int macd_fast,
             const int macd_slow,
             const int macd_signal,
             const int trigger_ema200_period)
   {
      m_symbol = symbol;
      m_trend_tf = trend_tf;
      m_trigger_tf = trigger_tf;

      m_ema_macro_handle = iMA(symbol, trend_tf, ema_period, 0, MODE_EMA, PRICE_CLOSE);
      m_atr_macro_handle = iATR(symbol, trend_tf, atr_period);
      m_ema_trigger_handle = iMA(symbol, trigger_tf, trigger_ema_period, 0, MODE_EMA, PRICE_CLOSE);
      m_ema50_trigger_handle = iMA(symbol, trigger_tf, trigger_ema50_period, 0, MODE_EMA, PRICE_CLOSE);
      m_bollinger_trigger_handle = iBands(symbol, trigger_tf, bollinger_period, 0, bollinger_deviation, PRICE_CLOSE);
      m_atr_trigger_handle = iATR(symbol, trigger_tf, atr_period);
      m_adx_trigger_handle = iADX(symbol, trigger_tf, adx_period);
      m_rsi_trigger_handle = iRSI(symbol, trigger_tf, rsi_period, PRICE_CLOSE);
      m_ichimoku_trigger_handle = iIchimoku(symbol, trigger_tf, ichimoku_tenkan, ichimoku_kijun, ichimoku_senkou);
      m_macd_trigger_handle = iMACD(symbol, trigger_tf, macd_fast, macd_slow, macd_signal, PRICE_CLOSE);
      m_ema200_trigger_handle = iMA(symbol, trigger_tf, trigger_ema200_period, 0, MODE_EMA, PRICE_CLOSE);

      return m_ema_macro_handle != INVALID_HANDLE
         && m_atr_macro_handle != INVALID_HANDLE
         && m_ema_trigger_handle != INVALID_HANDLE
         && m_ema50_trigger_handle != INVALID_HANDLE
         && m_bollinger_trigger_handle != INVALID_HANDLE
         && m_atr_trigger_handle != INVALID_HANDLE
         && m_adx_trigger_handle != INVALID_HANDLE
         && m_rsi_trigger_handle != INVALID_HANDLE
         && m_ichimoku_trigger_handle != INVALID_HANDLE
         && m_macd_trigger_handle != INVALID_HANDLE
         && m_ema200_trigger_handle != INVALID_HANDLE;
   }

   void Release()
   {
      if(m_ema_macro_handle != INVALID_HANDLE)
         IndicatorRelease(m_ema_macro_handle);
      if(m_atr_macro_handle != INVALID_HANDLE)
         IndicatorRelease(m_atr_macro_handle);
      if(m_ema_trigger_handle != INVALID_HANDLE)
         IndicatorRelease(m_ema_trigger_handle);
      if(m_ema50_trigger_handle != INVALID_HANDLE)
         IndicatorRelease(m_ema50_trigger_handle);
      if(m_bollinger_trigger_handle != INVALID_HANDLE)
         IndicatorRelease(m_bollinger_trigger_handle);
      if(m_atr_trigger_handle != INVALID_HANDLE)
         IndicatorRelease(m_atr_trigger_handle);
      if(m_adx_trigger_handle != INVALID_HANDLE)
         IndicatorRelease(m_adx_trigger_handle);
      if(m_rsi_trigger_handle != INVALID_HANDLE)
         IndicatorRelease(m_rsi_trigger_handle);
      if(m_ichimoku_trigger_handle != INVALID_HANDLE)
         IndicatorRelease(m_ichimoku_trigger_handle);
      if(m_macd_trigger_handle != INVALID_HANDLE)
         IndicatorRelease(m_macd_trigger_handle);
      if(m_ema200_trigger_handle != INVALID_HANDLE)
         IndicatorRelease(m_ema200_trigger_handle);
   }

   bool Ready(const int slope_lookback) const
   {
      int macro_needed = MathMax(3, slope_lookback + 2);
      int trigger_needed = 60;

      return BarsCalculated(m_ema_macro_handle) >= macro_needed
         && BarsCalculated(m_atr_macro_handle) >= macro_needed
         && BarsCalculated(m_ema_trigger_handle) >= trigger_needed
         && BarsCalculated(m_ema50_trigger_handle) >= trigger_needed
         && BarsCalculated(m_bollinger_trigger_handle) >= trigger_needed
         && BarsCalculated(m_atr_trigger_handle) >= trigger_needed
         && BarsCalculated(m_adx_trigger_handle) >= trigger_needed
         && BarsCalculated(m_rsi_trigger_handle) >= trigger_needed
         && BarsCalculated(m_ichimoku_trigger_handle) >= trigger_needed
         && BarsCalculated(m_macd_trigger_handle) >= trigger_needed
         && BarsCalculated(m_ema200_trigger_handle) >= trigger_needed;
   }

   bool TriggerATR(const int shift, double &value) const
   {
      return ReadBuffer(m_atr_trigger_handle, 0, shift, value);
   }

   bool TriggerEMA(const int shift, double &value) const
   {
      return ReadBuffer(m_ema_trigger_handle, 0, shift, value);
   }

   bool TriggerEMA200(const int shift, double &value) const
   {
      return ReadBuffer(m_ema200_trigger_handle, 0, shift, value);
   }

   bool TriggerEMA50(const int shift, double &value) const
   {
      return ReadBuffer(m_ema50_trigger_handle, 0, shift, value);
   }

   bool TriggerBollingerUpper(const int shift, double &value) const
   {
      return ReadBuffer(m_bollinger_trigger_handle, 1, shift, value);
   }

   bool TriggerBollingerLower(const int shift, double &value) const
   {
      return ReadBuffer(m_bollinger_trigger_handle, 2, shift, value);
   }

   bool TriggerADX(const int shift, double &value) const
   {
      return ReadBuffer(m_adx_trigger_handle, 0, shift, value);
   }

   bool TriggerPlusDI(const int shift, double &value) const
   {
      return ReadBuffer(m_adx_trigger_handle, 1, shift, value);
   }

   bool TriggerMinusDI(const int shift, double &value) const
   {
      return ReadBuffer(m_adx_trigger_handle, 2, shift, value);
   }

   bool TriggerRSI(const int shift, double &value) const
   {
      return ReadBuffer(m_rsi_trigger_handle, 0, shift, value);
   }

   bool TriggerIchimokuTenkan(const int shift, double &value) const
   {
      return ReadBuffer(m_ichimoku_trigger_handle, 0, shift, value);
   }

   bool TriggerIchimokuKijun(const int shift, double &value) const
   {
      return ReadBuffer(m_ichimoku_trigger_handle, 1, shift, value);
   }

   bool TriggerIchimokuSpanA(const int shift, double &value) const
   {
      return ReadBuffer(m_ichimoku_trigger_handle, 2, shift, value);
   }

   bool TriggerIchimokuSpanB(const int shift, double &value) const
   {
      return ReadBuffer(m_ichimoku_trigger_handle, 3, shift, value);
   }

   bool TriggerMACDMain(const int shift, double &value) const
   {
      return ReadBuffer(m_macd_trigger_handle, 0, shift, value);
   }

   bool TriggerMACDSignal(const int shift, double &value) const
   {
      return ReadBuffer(m_macd_trigger_handle, 1, shift, value);
   }

   bool MacroATR(const int shift, double &value) const
   {
      return ReadBuffer(m_atr_macro_handle, 0, shift, value);
   }

   bool MacroEMA(const int shift, double &value) const
   {
      return ReadBuffer(m_ema_macro_handle, 0, shift, value);
   }
};

#endif
