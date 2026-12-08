"""Enums y structs de Types.mqh (CAVB v3) en Python."""
from dataclasses import dataclass, fields

# ENUM_CAVB_REGIME
(REGIME_UNKNOWN, REGIME_NEUTRAL, REGIME_LONG, REGIME_SHORT, REGIME_TREND_UP, REGIME_TREND_DOWN, REGIME_RANGE,
 REGIME_BREAKOUT, REGIME_HIGH_VOLATILITY, REGIME_LOW_VOLATILITY, REGIME_COMPRESSION, REGIME_TRANSITION) = range(12)

# ENUM_CAVB_STATE
(STATE_INITIALIZING, STATE_READY, STATE_WAIT_NEW_BAR, STATE_EVALUATING, STATE_SIGNAL_FOUND, STATE_VALIDATING,
 STATE_RISK_CHECK, STATE_ORDER_PENDING, STATE_POSITION_OPEN, STATE_POSITION_MANAGEMENT, STATE_COOLDOWN,
 STATE_LOCKED, STATE_ERROR) = range(13)

# ENUM_SIGNAL_DIRECTION
SIGNAL_NONE, SIGNAL_LONG, SIGNAL_SHORT = range(3)

# ENUM_EXIT_REASON
(EXIT_UNKNOWN, EXIT_STOP_LOSS, EXIT_TAKE_PROFIT, EXIT_TRAILING, EXIT_TIME_STOP, EXIT_RISK_GUARDIAN,
 EXIT_SESSION_CLOSE, EXIT_MANUAL, EXIT_EMERGENCY) = range(9)

# ENUM_BLOCK_REASON
(BLOCK_NONE, BLOCK_NEUTRAL_REGIME, BLOCK_LOW_VOLATILITY, BLOCK_EXTREME_VOLATILITY, BLOCK_NO_BREAKOUT,
 BLOCK_CANDLE_GEOMETRY, BLOCK_EXCESS_EXTENSION, BLOCK_SPREAD, BLOCK_SESSION, BLOCK_NEWS, BLOCK_SL_TOO_SMALL,
 BLOCK_SL_TOO_LARGE, BLOCK_MARGIN, BLOCK_PORTFOLIO_RISK, BLOCK_DAILY_DD, BLOCK_MAX_POSITIONS, BLOCK_COOLDOWN,
 BLOCK_DATA_INVALID, BLOCK_DIRECTION_FILTER, BLOCK_DAILY_TRADE_LIMIT) = range(20)

# ENUM_EXIT_MODEL
EXIT_FIXED_RR, EXIT_ATR, EXIT_TRAILING_ATR, EXIT_STRUCTURE, EXIT_PARTIAL_RUNNER, EXIT_TIME = range(6)


class _Struct:
    def reset(self):
        for f in fields(self):
            setattr(self, f.name, f.default)


@dataclass
class RegimeState(_Struct):
    regime: int = 0
    confidence: float = 0.0
    trend_score: float = 0.0
    volatility_score: float = 0.0
    structure_score: float = 0.0
    label: str = ""


@dataclass
class ScoreComponents(_Struct):
    trend: float = 0.0
    volatility: float = 0.0
    volume: float = 0.0
    momentum: float = 0.0
    structure: float = 0.0
    breakout: float = 0.0
    session: float = 0.0
    execution: float = 0.0
    total: float = 0.0


@dataclass
class SymbolSpecs(_Struct):
    point: float = 0.0
    digits: int = 0
    tick_size: float = 0.0
    tick_value: float = 0.0
    volume_min: float = 0.0
    volume_max: float = 0.0
    volume_step: float = 0.0
    stops_level: int = 0


_SNAPSHOT_FLOATS = """bid ask spread trigger_open trigger_high trigger_low trigger_close atr_trigger ema_trigger ema50_trigger
ema_alignment_score bollinger_upper bollinger_lower bollinger_width_atr market_structure_score macro_close atr_macro
ema_macro normalized_ema_slope macro_ema_distance_atr trigger_ema_distance_atr trend_strength_atr daily_return_atr
daily_range_atr daily_body_ratio weekly_return_atr weekly_range_atr body range body_ratio upper_wick lower_wick
upper_wick_ratio lower_wick_ratio close_location expansion_atr extension_atr tick_volume avg_tick_volume
tick_volume_ratio breakout_high breakout_low breakout_distance_atr breakout_range_atr liquidity_sweep_direction
liquidity_sweep_atr displacement_score institutional_flow_score impulse_score prior_bar_return_atr
two_bar_momentum_atr trade_directional_momentum_atr avg_range_atr range_compression_ratio breakout_efficiency
wick_pressure_ratio adx_trigger plus_di_trigger minus_di_trigger rsi_trigger di_pressure flow_pressure_score
ichimoku_tenkan ichimoku_kijun ichimoku_span_a ichimoku_span_b ichimoku_cloud_top ichimoku_cloud_bottom
ichimoku_bias macd_main macd_signal macd_histogram macd_histogram_slope ema200_trigger ema200_distance_atr
supertrend_direction supertrend_distance_atr scalping_opportunity_score""".split()


def _make(name, spec, base=_Struct):
    ns = {"__annotations__": {}}
    for fname, ftype, default in spec:
        ns["__annotations__"][fname] = ftype
        ns[fname] = default
    return dataclass(type(name, (base,), ns))


MarketSnapshot = _make("MarketSnapshot",
                       [("valid", bool, False), ("invalid_reason", str, ""), ("time", int, 0)]
                       + [(f, float, 0.0) for f in _SNAPSHOT_FLOATS[:52]]
                       + [("trigger_hour", int, 0), ("trigger_minute", int, 0)]
                       + [(f, float, 0.0) for f in _SNAPSHOT_FLOATS[52:]])

SignalResult = _make("SignalResult", [
    ("valid", bool, False), ("direction", int, 0), ("signal_high", float, 0.0), ("signal_low", float, 0.0),
    ("body_ratio", float, 0.0), ("expansion_atr", float, 0.0), ("close_location", float, 0.0),
    ("extension_atr", float, 0.0), ("trade_directional_momentum_atr", float, 0.0),
    ("setup_quality_score", float, 0.0), ("directional_di_separation", float, 0.0),
    ("directional_rsi_bias", float, 0.0), ("flow_context_score", float, 0.0), ("entry_model", str, ""),
    ("scalping_opportunity_score", float, 0.0), ("trade_management_mode", str, ""), ("sl_buffer_atr", float, 0.0),
    ("risk_multiplier", float, 0.0), ("learned_strength_score", float, 0.0), ("learned_strength_tier", str, ""),
    ("learned_context_score", float, 0.0), ("learned_context_tier", str, ""),
    ("learned_hostility_score", float, 0.0), ("learned_hostility_tier", str, ""),
    ("learned_conviction_score", float, 0.0), ("learned_conviction_tier", str, ""),
    ("learned_payoff_score", float, 0.0), ("learned_quality_grade", str, ""), ("learned_exit_profile", str, ""),
    ("robust_quality_score", float, 0.0), ("robust_quality_tier", str, ""), ("trigger_hour", int, 0),
    ("signal_id", str, ""), ("context_profile", str, ""), ("regime_label", str, ""),
    ("risk_reward_ratio", float, 0.0), ("max_bars_in_trade", int, 0), ("min_progress_r", float, 0.0),
    ("block_reason", int, 0)])

RiskResult = _make("RiskResult", [
    ("valid", bool, False), ("entry_price", float, 0.0), ("stop_price", float, 0.0),
    ("take_profit_price", float, 0.0), ("stop_distance_price", float, 0.0), ("stop_distance_points", float, 0.0),
    ("risk_money", float, 0.0), ("volume", float, 0.0), ("expected_loss", float, 0.0),
    ("expected_profit", float, 0.0), ("effective_rr", float, 0.0), ("effective_sl_buffer_atr", float, 0.0),
    ("rejection_reason", str, "")])

TradeContext = _make("TradeContext", [("signal_id", str, ""), ("direction", int, 0)])


@dataclass
class MqlDateTime(_Struct):
    year: int = 0
    mon: int = 0
    day: int = 0
    hour: int = 0
    min: int = 0
    sec: int = 0
    day_of_week: int = 0
    day_of_year: int = 0


@dataclass
class MqlTick(_Struct):
    time: int = 0
    bid: float = 0.0
    ask: float = 0.0
    last: float = 0.0
    volume: int = 0


@dataclass
class MqlRates(_Struct):
    time: int = 0
    open: float = 0.0
    high: float = 0.0
    low: float = 0.0
    close: float = 0.0
    tick_volume: int = 0
    spread: int = 0
    real_volume: int = 0


class Ref:
    """Caja para parametros por referencia de tipos primitivos."""
    __slots__ = ("v",)

    def __init__(self, v):
        self.v = v


def assign_struct(dst, src):
    for f in fields(dst):
        setattr(dst, f.name, getattr(src, f.name))
