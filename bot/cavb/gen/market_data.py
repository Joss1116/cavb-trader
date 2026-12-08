"""Traducido automaticamente desde MarketData.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBMarketData:
    def LoadRates(self, symbol, timeframe, start_shift, count, rates):
        return CopyRates(symbol, timeframe, start_shift, count, rates) == count

    def __init__(self):
        self.m_symbol = ""
        self.m_trigger_tf = 0
        self.m_trend_tf = 0
        self.m_last_processed_bar_time = 0
        self.m_specs = SymbolSpecs()
        self.m_symbol = ""
        self.m_trigger_tf = PERIOD_CURRENT
        self.m_trend_tf = PERIOD_CURRENT
        self.m_last_processed_bar_time = 0

    def Init(self, symbol, trigger_tf, trend_tf, specs):
        self.m_symbol = symbol
        self.m_trigger_tf = trigger_tf
        self.m_trend_tf = trend_tf
        if not CAVB_LoadSymbolSpecs(symbol, self.m_specs):
            return False
        assign_struct(specs, self.m_specs)
        return True

    def IsNewTriggerBar(self):
        current_bar_time = iTime(self.m_symbol, self.m_trigger_tf, 0)
        if current_bar_time <= 0:
            return False
        if current_bar_time == self.m_last_processed_bar_time:
            return False
        self.m_last_processed_bar_time = current_bar_time
        return True

    def BuildSnapshot(self, indicators, ema_slope_lookback, breakout_lookback, snapshot):
        snapshot.reset()
        snapshot.valid = False
        snapshot.invalid_reason = ""
        tick = MqlTick()
        if not SymbolInfoTick(self.m_symbol, tick):
            snapshot.invalid_reason = "NO_TICK"
            return False
        if not indicators.Ready(ema_slope_lookback):
            snapshot.invalid_reason = "INDICATORS_NOT_READY"
            return False
        trigger_count = MathMax(MathMax(MathMax(8, breakout_lookback + 2), C.Volume_Lookback + 2), MathMax(C.Trigger_EMA200_Period + 5, MathMax(C.Trigger_EMA50_Period + 5, C.Bollinger_Period + 5)))
        trigger_count = MathMax(trigger_count, C.Ichimoku_Senkou_Period + C.Ichimoku_Kijun_Period + 5)
        trigger_rates = []
        if not self.LoadRates(self.m_symbol, self.m_trigger_tf, 0, trigger_count, trigger_rates):
            snapshot.invalid_reason = "TRIGGER_RATES_INCOMPLETE"
            return False
        macro_rates = []
        if not self.LoadRates(self.m_symbol, self.m_trend_tf, 1, ema_slope_lookback + 1, macro_rates):
            snapshot.invalid_reason = "MACRO_RATES_INCOMPLETE"
            return False
        daily_rates = []
        daily_context_ready = self.LoadRates(self.m_symbol, PERIOD_D1, 1, 6, daily_rates)
        weekly_rates = []
        weekly_context_ready = self.LoadRates(self.m_symbol, PERIOD_W1, 1, 3, weekly_rates)
        atr_trigger = 0.0
        ema_trigger = 0.0
        ema50_trigger = 0.0
        bollinger_upper = 0.0
        bollinger_lower = 0.0
        atr_macro = 0.0
        ema_macro = 0.0
        ema_macro_past = 0.0
        adx_trigger = 0.0
        plus_di_trigger = 0.0
        minus_di_trigger = 0.0
        rsi_trigger = 50.0
        ichimoku_tenkan = 0.0
        ichimoku_kijun = 0.0
        ichimoku_span_a = 0.0
        ichimoku_span_b = 0.0
        macd_main = 0.0
        macd_signal = 0.0
        macd_main_past = 0.0
        macd_signal_past = 0.0
        ema200_trigger = 0.0
        _t1 = Ref(atr_trigger)
        _t2 = Ref(ema_trigger)
        _t3 = Ref(ema50_trigger)
        _t4 = Ref(bollinger_upper)
        _t5 = Ref(bollinger_lower)
        _t6 = Ref(atr_macro)
        _t7 = Ref(ema_macro)
        _t8 = Ref(ema_macro_past)
        _t9 = Ref(adx_trigger)
        _t10 = Ref(plus_di_trigger)
        _t11 = Ref(minus_di_trigger)
        _t12 = Ref(rsi_trigger)
        _t13 = Ref(ichimoku_tenkan)
        _t14 = Ref(ichimoku_kijun)
        _t15 = Ref(ichimoku_span_a)
        _t16 = Ref(ichimoku_span_b)
        _t17 = Ref(macd_main)
        _t18 = Ref(macd_signal)
        _t19 = Ref(macd_main_past)
        _t20 = Ref(macd_signal_past)
        _t21 = Ref(ema200_trigger)
        _t22 = not indicators.TriggerATR(1, _t1) or not indicators.TriggerEMA(1, _t2) or not indicators.TriggerEMA50(1, _t3) or not indicators.TriggerBollingerUpper(1, _t4) or not indicators.TriggerBollingerLower(1, _t5) or not indicators.MacroATR(1, _t6) or not indicators.MacroEMA(1, _t7) or not indicators.MacroEMA(1 + ema_slope_lookback, _t8) or not indicators.TriggerADX(1, _t9) or not indicators.TriggerPlusDI(1, _t10) or not indicators.TriggerMinusDI(1, _t11) or not indicators.TriggerRSI(1, _t12) or not indicators.TriggerIchimokuTenkan(1, _t13) or not indicators.TriggerIchimokuKijun(1, _t14) or not indicators.TriggerIchimokuSpanA(1, _t15) or not indicators.TriggerIchimokuSpanB(1, _t16) or not indicators.TriggerMACDMain(1, _t17) or not indicators.TriggerMACDSignal(1, _t18) or not indicators.TriggerMACDMain(2, _t19) or not indicators.TriggerMACDSignal(2, _t20) or not indicators.TriggerEMA200(1, _t21)
        atr_trigger = _t1.v
        ema_trigger = _t2.v
        ema50_trigger = _t3.v
        bollinger_upper = _t4.v
        bollinger_lower = _t5.v
        atr_macro = _t6.v
        ema_macro = _t7.v
        ema_macro_past = _t8.v
        adx_trigger = _t9.v
        plus_di_trigger = _t10.v
        minus_di_trigger = _t11.v
        rsi_trigger = _t12.v
        ichimoku_tenkan = _t13.v
        ichimoku_kijun = _t14.v
        ichimoku_span_a = _t15.v
        ichimoku_span_b = _t16.v
        macd_main = _t17.v
        macd_signal = _t18.v
        macd_main_past = _t19.v
        macd_signal_past = _t20.v
        ema200_trigger = _t21.v
        if _t22:
            snapshot.invalid_reason = "INDICATOR_BUFFER_INVALID"
            return False
        if atr_trigger <= 0.0 or atr_macro <= 0.0:
            snapshot.invalid_reason = "ATR_ZERO"
            return False
        signal_bar = copy.copy(trigger_rates[1])
        range_ = signal_bar.high - signal_bar.low
        if range_ <= 0.0:
            snapshot.invalid_reason = "ZERO_RANGE_BAR"
            return False
        breakout_high = -DBL_MAX
        breakout_low = DBL_MAX
        for i in range(2, breakout_lookback + 2):
            breakout_high = MathMax(breakout_high, trigger_rates[i].high)
            breakout_low = MathMin(breakout_low, trigger_rates[i].low)
        body = MathAbs(signal_bar.close - signal_bar.open)
        upper_wick = signal_bar.high - MathMax(signal_bar.open, signal_bar.close)
        lower_wick = MathMin(signal_bar.open, signal_bar.close) - signal_bar.low
        avg_tick_volume = 0.0
        volume_samples = 0
        volume_lookback = MathMax(1, C.Volume_Lookback)
        for i in range(2, volume_lookback + 2):
            avg_tick_volume += float(trigger_rates[i].tick_volume)
            volume_samples += 1
        if volume_samples > 0:
            avg_tick_volume /= volume_samples
        avg_range = 0.0
        range_samples = 0
        range_lookback = MathMax(1, breakout_lookback)
        for i in range(2, range_lookback + 2):
            avg_range += trigger_rates[i].high - trigger_rates[i].low
            range_samples += 1
        if range_samples > 0:
            avg_range /= range_samples
        previous_range = trigger_rates[2].high - trigger_rates[2].low
        prior_bar_return = trigger_rates[2].close - trigger_rates[2].open
        two_bar_momentum = signal_bar.close - trigger_rates[2].close
        signal_bar_direction = (1.0 if signal_bar.close >= signal_bar.open else -1.0)
        snapshot.valid = True
        snapshot.time = signal_bar.time
        snapshot.bid = tick.bid
        snapshot.ask = tick.ask
        snapshot.spread = tick.ask - tick.bid
        snapshot.trigger_open = signal_bar.open
        snapshot.trigger_high = signal_bar.high
        snapshot.trigger_low = signal_bar.low
        snapshot.trigger_close = signal_bar.close
        snapshot.atr_trigger = atr_trigger
        snapshot.ema_trigger = ema_trigger
        snapshot.ema50_trigger = ema50_trigger
        snapshot.bollinger_upper = bollinger_upper
        snapshot.bollinger_lower = bollinger_lower
        snapshot.bollinger_width_atr = MathMax(0.0, bollinger_upper - bollinger_lower) / atr_trigger
        snapshot.macro_close = macro_rates[0].close
        snapshot.atr_macro = atr_macro
        snapshot.ema_macro = ema_macro
        snapshot.normalized_ema_slope = (ema_macro - ema_macro_past) / atr_macro
        snapshot.macro_ema_distance_atr = (snapshot.macro_close - ema_macro) / atr_macro
        snapshot.trigger_ema_distance_atr = (signal_bar.close - ema_trigger) / atr_trigger
        snapshot.trend_strength_atr = MathAbs(snapshot.normalized_ema_slope)
        snapshot.daily_return_atr = 0.0
        snapshot.daily_range_atr = 0.0
        snapshot.daily_body_ratio = 0.0
        if daily_context_ready:
            daily_range_sum = 0.0
            daily_body_ratio_sum = 0.0
            daily_samples = 0
            for i in range(0, 5):
                daily_range = daily_rates[i].high - daily_rates[i].low
                if daily_range > 0.0:
                    daily_range_sum += daily_range / atr_macro
                    daily_body_ratio_sum += MathAbs(daily_rates[i].close - daily_rates[i].open) / daily_range
                    daily_samples += 1
            if daily_samples > 0:
                snapshot.daily_range_atr = daily_range_sum / daily_samples
                snapshot.daily_body_ratio = daily_body_ratio_sum / daily_samples
            snapshot.daily_return_atr = (daily_rates[0].close - daily_rates[4].close) / atr_macro
        snapshot.weekly_return_atr = 0.0
        snapshot.weekly_range_atr = 0.0
        if weekly_context_ready:
            weekly_range_sum = 0.0
            weekly_samples = 0
            for i in range(0, 2):
                weekly_range = weekly_rates[i].high - weekly_rates[i].low
                if weekly_range > 0.0:
                    weekly_range_sum += weekly_range / atr_macro
                    weekly_samples += 1
            if weekly_samples > 0:
                snapshot.weekly_range_atr = weekly_range_sum / weekly_samples
            snapshot.weekly_return_atr = (weekly_rates[0].close - weekly_rates[1].close) / atr_macro
        snapshot.body = body
        snapshot.range = range_
        snapshot.body_ratio = body / range_
        snapshot.upper_wick = MathMax(0.0, upper_wick)
        snapshot.lower_wick = MathMax(0.0, lower_wick)
        snapshot.upper_wick_ratio = snapshot.upper_wick / range_
        snapshot.lower_wick_ratio = snapshot.lower_wick / range_
        snapshot.close_location = (signal_bar.close - signal_bar.low) / range_
        snapshot.expansion_atr = range_ / atr_trigger
        snapshot.extension_atr = MathAbs(signal_bar.close - ema_trigger) / atr_trigger
        snapshot.tick_volume = float(signal_bar.tick_volume)
        snapshot.avg_tick_volume = avg_tick_volume
        snapshot.tick_volume_ratio = (snapshot.tick_volume / avg_tick_volume if avg_tick_volume > 0.0 else 0.0)
        snapshot.prior_bar_return_atr = prior_bar_return / atr_trigger
        snapshot.two_bar_momentum_atr = two_bar_momentum / atr_trigger
        snapshot.trade_directional_momentum_atr = signal_bar_direction * two_bar_momentum / atr_trigger
        snapshot.avg_range_atr = avg_range / atr_trigger
        snapshot.range_compression_ratio = (previous_range / avg_range if avg_range > 0.0 else 0.0)
        snapshot.wick_pressure_ratio = (snapshot.upper_wick - snapshot.lower_wick) / range_
        snapshot.breakout_high = breakout_high
        snapshot.breakout_low = breakout_low
        snapshot.breakout_distance_atr = 0.0
        if signal_bar.close > breakout_high:
            snapshot.breakout_distance_atr = (signal_bar.close - breakout_high) / atr_trigger
        elif signal_bar.close < breakout_low:
            snapshot.breakout_distance_atr = (breakout_low - signal_bar.close) / atr_trigger
        snapshot.breakout_range_atr = (breakout_high - breakout_low) / atr_trigger
        snapshot.breakout_efficiency = (snapshot.breakout_distance_atr / snapshot.expansion_atr if snapshot.expansion_atr > 0.0 else 0.0)
        snapshot.liquidity_sweep_direction = 0.0
        snapshot.liquidity_sweep_atr = 0.0
        high_sweep_atr = ((signal_bar.high - breakout_high) / atr_trigger if signal_bar.high > breakout_high and signal_bar.close < breakout_high else 0.0)
        low_sweep_atr = ((breakout_low - signal_bar.low) / atr_trigger if signal_bar.low < breakout_low and signal_bar.close > breakout_low else 0.0)
        if low_sweep_atr > high_sweep_atr and snapshot.close_location >= C.Institutional_Min_Rejection_Close:
            snapshot.liquidity_sweep_direction = 1.0
            snapshot.liquidity_sweep_atr = low_sweep_atr
        elif high_sweep_atr > low_sweep_atr and snapshot.close_location <= 1.0 - C.Institutional_Min_Rejection_Close:
            snapshot.liquidity_sweep_direction = -1.0
            snapshot.liquidity_sweep_atr = high_sweep_atr
        snapshot.displacement_score = snapshot.body_ratio + snapshot.expansion_atr + MathMax(0.0, snapshot.tick_volume_ratio - 0.80) * 0.35
        snapshot.institutional_flow_score = snapshot.liquidity_sweep_atr * 3.0 + snapshot.displacement_score + MathAbs(plus_di_trigger - minus_di_trigger) / 25.0 + MathMax(0.0, snapshot.breakout_range_atr) * 0.10
        snapshot.impulse_score = snapshot.body_ratio * snapshot.expansion_atr * MathMax(1.0, snapshot.tick_volume_ratio)
        snapshot.adx_trigger = adx_trigger
        snapshot.plus_di_trigger = plus_di_trigger
        snapshot.minus_di_trigger = minus_di_trigger
        snapshot.rsi_trigger = rsi_trigger
        snapshot.di_pressure = plus_di_trigger - minus_di_trigger
        snapshot.flow_pressure_score = (adx_trigger / 25.0) + (MathAbs(snapshot.di_pressure) / 25.0) + snapshot.trade_directional_momentum_atr + snapshot.breakout_efficiency + MathMin(snapshot.tick_volume_ratio, 2.5) * 0.25
        snapshot.ichimoku_tenkan = ichimoku_tenkan
        snapshot.ichimoku_kijun = ichimoku_kijun
        snapshot.ichimoku_span_a = ichimoku_span_a
        snapshot.ichimoku_span_b = ichimoku_span_b
        snapshot.ichimoku_cloud_top = MathMax(ichimoku_span_a, ichimoku_span_b)
        snapshot.ichimoku_cloud_bottom = MathMin(ichimoku_span_a, ichimoku_span_b)
        snapshot.ichimoku_bias = 0.0
        if signal_bar.close > snapshot.ichimoku_cloud_top and ichimoku_tenkan > ichimoku_kijun:
            snapshot.ichimoku_bias = 1.0
        elif signal_bar.close < snapshot.ichimoku_cloud_bottom and ichimoku_tenkan < ichimoku_kijun:
            snapshot.ichimoku_bias = -1.0
        snapshot.macd_main = macd_main
        snapshot.macd_signal = macd_signal
        snapshot.macd_histogram = macd_main - macd_signal
        snapshot.macd_histogram_slope = (macd_main - macd_signal) - (macd_main_past - macd_signal_past)
        snapshot.ema200_trigger = ema200_trigger
        snapshot.ema200_distance_atr = (signal_bar.close - ema200_trigger) / atr_trigger
        snapshot.ema_alignment_score = 0.0
        if ema_trigger > ema50_trigger and ema50_trigger > ema200_trigger:
            snapshot.ema_alignment_score = 1.0
        elif ema_trigger < ema50_trigger and ema50_trigger < ema200_trigger:
            snapshot.ema_alignment_score = -1.0
        bullish_structure = 0
        bearish_structure = 0
        for i in range(1, (4) + 1):
            if trigger_rates[i].high > trigger_rates[i + 1].high and trigger_rates[i].low > trigger_rates[i + 1].low:
                bullish_structure += 1
            elif trigger_rates[i].high < trigger_rates[i + 1].high and trigger_rates[i].low < trigger_rates[i + 1].low:
                bearish_structure += 1
        snapshot.market_structure_score = (bullish_structure - bearish_structure) / 4.0
        snapshot.supertrend_direction = 0.0
        supertrend_mid = (signal_bar.high + signal_bar.low) * 0.5
        supertrend_upper = supertrend_mid + atr_trigger * C.SuperTrend_ATR_Multiplier
        supertrend_lower = supertrend_mid - atr_trigger * C.SuperTrend_ATR_Multiplier
        if signal_bar.close > supertrend_lower and snapshot.macd_histogram >= 0.0:
            snapshot.supertrend_direction = 1.0
        if signal_bar.close < supertrend_upper and snapshot.macd_histogram <= 0.0:
            snapshot.supertrend_direction = -1.0
        snapshot.supertrend_distance_atr = ((signal_bar.close - supertrend_lower) / atr_trigger if snapshot.supertrend_direction > 0.0 else (supertrend_upper - signal_bar.close) / atr_trigger)
        snapshot.scalping_opportunity_score = snapshot.flow_pressure_score + MathAbs(snapshot.macd_histogram) / atr_trigger + MathMax(0.0, snapshot.supertrend_distance_atr) * 0.25 + MathAbs(snapshot.ema200_distance_atr) * 0.10
        signal_dt = MqlDateTime()
        signal_dt = TimeToStruct(signal_bar.time)
        snapshot.trigger_hour = signal_dt.hour
        snapshot.trigger_minute = signal_dt.min
        return True

