"""Traducido automaticamente desde Indicators.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBIndicators:
    def ReadBuffer(self, handle, buffer_index, shift, value):
        buffer = []
        if CopyBuffer(handle, buffer_index, shift, 1, buffer) != 1:
            return False
        value.v = buffer[0]
        return CAVB_IsValidNumber(value.v)

    def __init__(self):
        self.m_symbol = ""
        self.m_trend_tf = 0
        self.m_trigger_tf = 0
        self.m_ema_macro_handle = 0
        self.m_atr_macro_handle = 0
        self.m_ema_trigger_handle = 0
        self.m_ema50_trigger_handle = 0
        self.m_bollinger_trigger_handle = 0
        self.m_atr_trigger_handle = 0
        self.m_adx_trigger_handle = 0
        self.m_rsi_trigger_handle = 0
        self.m_ichimoku_trigger_handle = 0
        self.m_macd_trigger_handle = 0
        self.m_ema200_trigger_handle = 0
        self.m_symbol = ""
        self.m_trend_tf = PERIOD_CURRENT
        self.m_trigger_tf = PERIOD_CURRENT
        self.m_ema_macro_handle = INVALID_HANDLE
        self.m_atr_macro_handle = INVALID_HANDLE
        self.m_ema_trigger_handle = INVALID_HANDLE
        self.m_ema50_trigger_handle = INVALID_HANDLE
        self.m_bollinger_trigger_handle = INVALID_HANDLE
        self.m_atr_trigger_handle = INVALID_HANDLE
        self.m_adx_trigger_handle = INVALID_HANDLE
        self.m_rsi_trigger_handle = INVALID_HANDLE
        self.m_ichimoku_trigger_handle = INVALID_HANDLE
        self.m_macd_trigger_handle = INVALID_HANDLE
        self.m_ema200_trigger_handle = INVALID_HANDLE

    def Init(self, symbol, trend_tf, trigger_tf, ema_period, trigger_ema_period, trigger_ema50_period, bollinger_period, bollinger_deviation, atr_period, adx_period, rsi_period, ichimoku_tenkan, ichimoku_kijun, ichimoku_senkou, macd_fast, macd_slow, macd_signal, trigger_ema200_period):
        self.m_symbol = symbol
        self.m_trend_tf = trend_tf
        self.m_trigger_tf = trigger_tf
        self.m_ema_macro_handle = iMA(symbol, trend_tf, ema_period, 0, MODE_EMA, PRICE_CLOSE)
        self.m_atr_macro_handle = iATR(symbol, trend_tf, atr_period)
        self.m_ema_trigger_handle = iMA(symbol, trigger_tf, trigger_ema_period, 0, MODE_EMA, PRICE_CLOSE)
        self.m_ema50_trigger_handle = iMA(symbol, trigger_tf, trigger_ema50_period, 0, MODE_EMA, PRICE_CLOSE)
        self.m_bollinger_trigger_handle = iBands(symbol, trigger_tf, bollinger_period, 0, bollinger_deviation, PRICE_CLOSE)
        self.m_atr_trigger_handle = iATR(symbol, trigger_tf, atr_period)
        self.m_adx_trigger_handle = iADX(symbol, trigger_tf, adx_period)
        self.m_rsi_trigger_handle = iRSI(symbol, trigger_tf, rsi_period, PRICE_CLOSE)
        self.m_ichimoku_trigger_handle = iIchimoku(symbol, trigger_tf, ichimoku_tenkan, ichimoku_kijun, ichimoku_senkou)
        self.m_macd_trigger_handle = iMACD(symbol, trigger_tf, macd_fast, macd_slow, macd_signal, PRICE_CLOSE)
        self.m_ema200_trigger_handle = iMA(symbol, trigger_tf, trigger_ema200_period, 0, MODE_EMA, PRICE_CLOSE)
        return self.m_ema_macro_handle != INVALID_HANDLE and self.m_atr_macro_handle != INVALID_HANDLE and self.m_ema_trigger_handle != INVALID_HANDLE and self.m_ema50_trigger_handle != INVALID_HANDLE and self.m_bollinger_trigger_handle != INVALID_HANDLE and self.m_atr_trigger_handle != INVALID_HANDLE and self.m_adx_trigger_handle != INVALID_HANDLE and self.m_rsi_trigger_handle != INVALID_HANDLE and self.m_ichimoku_trigger_handle != INVALID_HANDLE and self.m_macd_trigger_handle != INVALID_HANDLE and self.m_ema200_trigger_handle != INVALID_HANDLE

    def Release(self):
        if self.m_ema_macro_handle != INVALID_HANDLE:
            IndicatorRelease(self.m_ema_macro_handle)
        if self.m_atr_macro_handle != INVALID_HANDLE:
            IndicatorRelease(self.m_atr_macro_handle)
        if self.m_ema_trigger_handle != INVALID_HANDLE:
            IndicatorRelease(self.m_ema_trigger_handle)
        if self.m_ema50_trigger_handle != INVALID_HANDLE:
            IndicatorRelease(self.m_ema50_trigger_handle)
        if self.m_bollinger_trigger_handle != INVALID_HANDLE:
            IndicatorRelease(self.m_bollinger_trigger_handle)
        if self.m_atr_trigger_handle != INVALID_HANDLE:
            IndicatorRelease(self.m_atr_trigger_handle)
        if self.m_adx_trigger_handle != INVALID_HANDLE:
            IndicatorRelease(self.m_adx_trigger_handle)
        if self.m_rsi_trigger_handle != INVALID_HANDLE:
            IndicatorRelease(self.m_rsi_trigger_handle)
        if self.m_ichimoku_trigger_handle != INVALID_HANDLE:
            IndicatorRelease(self.m_ichimoku_trigger_handle)
        if self.m_macd_trigger_handle != INVALID_HANDLE:
            IndicatorRelease(self.m_macd_trigger_handle)
        if self.m_ema200_trigger_handle != INVALID_HANDLE:
            IndicatorRelease(self.m_ema200_trigger_handle)

    def Ready(self, slope_lookback):
        macro_needed = MathMax(3, slope_lookback + 2)
        trigger_needed = 60
        return BarsCalculated(self.m_ema_macro_handle) >= macro_needed and BarsCalculated(self.m_atr_macro_handle) >= macro_needed and BarsCalculated(self.m_ema_trigger_handle) >= trigger_needed and BarsCalculated(self.m_ema50_trigger_handle) >= trigger_needed and BarsCalculated(self.m_bollinger_trigger_handle) >= trigger_needed and BarsCalculated(self.m_atr_trigger_handle) >= trigger_needed and BarsCalculated(self.m_adx_trigger_handle) >= trigger_needed and BarsCalculated(self.m_rsi_trigger_handle) >= trigger_needed and BarsCalculated(self.m_ichimoku_trigger_handle) >= trigger_needed and BarsCalculated(self.m_macd_trigger_handle) >= trigger_needed and BarsCalculated(self.m_ema200_trigger_handle) >= trigger_needed

    def TriggerATR(self, shift, value):
        return self.ReadBuffer(self.m_atr_trigger_handle, 0, shift, value)

    def TriggerEMA(self, shift, value):
        return self.ReadBuffer(self.m_ema_trigger_handle, 0, shift, value)

    def TriggerEMA200(self, shift, value):
        return self.ReadBuffer(self.m_ema200_trigger_handle, 0, shift, value)

    def TriggerEMA50(self, shift, value):
        return self.ReadBuffer(self.m_ema50_trigger_handle, 0, shift, value)

    def TriggerBollingerUpper(self, shift, value):
        return self.ReadBuffer(self.m_bollinger_trigger_handle, 1, shift, value)

    def TriggerBollingerLower(self, shift, value):
        return self.ReadBuffer(self.m_bollinger_trigger_handle, 2, shift, value)

    def TriggerADX(self, shift, value):
        return self.ReadBuffer(self.m_adx_trigger_handle, 0, shift, value)

    def TriggerPlusDI(self, shift, value):
        return self.ReadBuffer(self.m_adx_trigger_handle, 1, shift, value)

    def TriggerMinusDI(self, shift, value):
        return self.ReadBuffer(self.m_adx_trigger_handle, 2, shift, value)

    def TriggerRSI(self, shift, value):
        return self.ReadBuffer(self.m_rsi_trigger_handle, 0, shift, value)

    def TriggerIchimokuTenkan(self, shift, value):
        return self.ReadBuffer(self.m_ichimoku_trigger_handle, 0, shift, value)

    def TriggerIchimokuKijun(self, shift, value):
        return self.ReadBuffer(self.m_ichimoku_trigger_handle, 1, shift, value)

    def TriggerIchimokuSpanA(self, shift, value):
        return self.ReadBuffer(self.m_ichimoku_trigger_handle, 2, shift, value)

    def TriggerIchimokuSpanB(self, shift, value):
        return self.ReadBuffer(self.m_ichimoku_trigger_handle, 3, shift, value)

    def TriggerMACDMain(self, shift, value):
        return self.ReadBuffer(self.m_macd_trigger_handle, 0, shift, value)

    def TriggerMACDSignal(self, shift, value):
        return self.ReadBuffer(self.m_macd_trigger_handle, 1, shift, value)

    def MacroATR(self, shift, value):
        return self.ReadBuffer(self.m_atr_macro_handle, 0, shift, value)

    def MacroEMA(self, shift, value):
        return self.ReadBuffer(self.m_ema_macro_handle, 0, shift, value)

