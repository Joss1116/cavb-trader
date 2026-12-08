"""Funciones de Utils.mqh (CAVB v3)."""
import math

from .mql import (MathFloor, MathMax, MathMin, NormalizeDouble, SymbolInfoDouble, SymbolInfoInteger, TimeToString,
                  TIME_DATE, TIME_MINUTES, SYMBOL_DIGITS, SYMBOL_VOLUME_MAX, SYMBOL_VOLUME_MIN, SYMBOL_VOLUME_STEP,
                  SYMBOL_POINT, SYMBOL_TRADE_TICK_SIZE, SYMBOL_TRADE_TICK_VALUE, SYMBOL_TRADE_STOPS_LEVEL, EMPTY_VALUE)
from .types import SIGNAL_LONG, SIGNAL_SHORT

_REGIMES = ["UNKNOWN", "NEUTRAL", "LONG", "SHORT", "TREND_UP", "TREND_DOWN", "RANGE", "BREAKOUT",
            "HIGH_VOLATILITY", "LOW_VOLATILITY", "COMPRESSION", "TRANSITION"]
_BLOCKS = ["NONE", "NEUTRAL_REGIME", "LOW_VOLATILITY", "EXTREME_VOLATILITY", "NO_BREAKOUT", "CANDLE_GEOMETRY",
           "EXCESS_EXTENSION", "SPREAD", "SESSION", "NEWS", "SL_TOO_SMALL", "SL_TOO_LARGE", "MARGIN",
           "PORTFOLIO_RISK", "DAILY_DD", "MAX_POSITIONS", "COOLDOWN", "DATA_INVALID", "DIRECTION_FILTER",
           "DAILY_TRADE_LIMIT"]


def CAVB_IsValidNumber(value):
    return isinstance(value, (int, float)) and math.isfinite(value) and value != EMPTY_VALUE


def CAVB_RegimeToString(regime):
    return _REGIMES[regime] if 0 <= regime < len(_REGIMES) else "UNKNOWN"


def CAVB_DirectionToString(direction):
    return "LONG" if direction == SIGNAL_LONG else ("SHORT" if direction == SIGNAL_SHORT else "NONE")


def CAVB_BlockReasonToString(reason):
    return _BLOCKS[reason] if 0 <= reason < len(_BLOCKS) else "NONE"


def CAVB_NormalizePrice(symbol, price):
    return NormalizeDouble(price, SymbolInfoInteger(symbol, SYMBOL_DIGITS))


def _decimals(step):
    decimals = 0
    probe = step
    while decimals < 8 and abs(probe - round(probe)) > 0.00000001:
        probe *= 10.0
        decimals += 1
    return decimals


def CAVB_NormalizeVolume(symbol, volume):
    vmin = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN)
    vmax = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX)
    step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP)
    if step <= 0.0:
        return 0.0
    normalized = MathFloor(volume / step) * step
    normalized = MathMax(vmin, MathMin(vmax, normalized))
    return NormalizeDouble(normalized, _decimals(step))


def CAVB_NormalizeVolumeUp(symbol, volume):
    vmin = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN)
    vmax = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX)
    step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP)
    if step <= 0.0:
        return 0.0
    normalized = math.ceil((volume - 0.0000000001) / step) * step
    normalized = MathMax(vmin, MathMin(vmax, normalized))
    return NormalizeDouble(normalized, _decimals(step))


def CAVB_LoadSymbolSpecs(symbol, specs):
    specs.point = SymbolInfoDouble(symbol, SYMBOL_POINT)
    specs.digits = SymbolInfoInteger(symbol, SYMBOL_DIGITS)
    specs.tick_size = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE)
    specs.tick_value = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE)
    specs.volume_min = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN)
    specs.volume_max = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX)
    specs.volume_step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP)
    specs.stops_level = SymbolInfoInteger(symbol, SYMBOL_TRADE_STOPS_LEVEL)
    return (specs.point > 0.0 and specs.digits >= 0 and specs.tick_size > 0.0 and specs.tick_value > 0.0
            and specs.volume_min > 0.0 and specs.volume_max >= specs.volume_min and specs.volume_step > 0.0)


def CAVB_BuildSignalId(symbol, t, direction):
    return symbol + "_" + TimeToString(t, TIME_DATE | TIME_MINUTES) + "_" + CAVB_DirectionToString(direction)


def CAVB_WriteMT5MonthlyStats(comment, magic):
    pass
