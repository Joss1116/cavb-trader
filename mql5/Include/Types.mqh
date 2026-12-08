#ifndef CAVB_TYPES_MQH
#define CAVB_TYPES_MQH

enum ENUM_CAVB_REGIME
{
   REGIME_UNKNOWN = 0,
   REGIME_NEUTRAL,
   REGIME_LONG,
   REGIME_SHORT,
   REGIME_TREND_UP,
   REGIME_TREND_DOWN,
   REGIME_RANGE,
   REGIME_BREAKOUT,
   REGIME_HIGH_VOLATILITY,
   REGIME_LOW_VOLATILITY,
   REGIME_COMPRESSION,
   REGIME_TRANSITION
};

enum ENUM_CAVB_STATE
{
   STATE_INITIALIZING = 0,
   STATE_READY,
   STATE_WAIT_NEW_BAR,
   STATE_EVALUATING,
   STATE_SIGNAL_FOUND,
   STATE_VALIDATING,
   STATE_RISK_CHECK,
   STATE_ORDER_PENDING,
   STATE_POSITION_OPEN,
   STATE_POSITION_MANAGEMENT,
   STATE_COOLDOWN,
   STATE_LOCKED,
   STATE_ERROR
};

enum ENUM_SIGNAL_DIRECTION
{
   SIGNAL_NONE = 0,
   SIGNAL_LONG,
   SIGNAL_SHORT
};

enum ENUM_EXIT_REASON
{
   EXIT_UNKNOWN = 0,
   EXIT_STOP_LOSS,
   EXIT_TAKE_PROFIT,
   EXIT_TRAILING,
   EXIT_TIME_STOP,
   EXIT_RISK_GUARDIAN,
   EXIT_SESSION_CLOSE,
   EXIT_MANUAL,
   EXIT_EMERGENCY
};

enum ENUM_BLOCK_REASON
{
   BLOCK_NONE = 0,
   BLOCK_NEUTRAL_REGIME,
   BLOCK_LOW_VOLATILITY,
   BLOCK_EXTREME_VOLATILITY,
   BLOCK_NO_BREAKOUT,
   BLOCK_CANDLE_GEOMETRY,
   BLOCK_EXCESS_EXTENSION,
   BLOCK_SPREAD,
   BLOCK_SESSION,
   BLOCK_NEWS,
   BLOCK_SL_TOO_SMALL,
   BLOCK_SL_TOO_LARGE,
   BLOCK_MARGIN,
   BLOCK_PORTFOLIO_RISK,
   BLOCK_DAILY_DD,
   BLOCK_MAX_POSITIONS,
   BLOCK_COOLDOWN,
   BLOCK_DATA_INVALID,
   BLOCK_DIRECTION_FILTER,
   BLOCK_DAILY_TRADE_LIMIT
};

enum ENUM_EXIT_MODEL
{
   EXIT_FIXED_RR = 0,
   EXIT_ATR,
   EXIT_TRAILING_ATR,
   EXIT_STRUCTURE,
   EXIT_PARTIAL_RUNNER,
   EXIT_TIME
};


struct RegimeState
{
   ENUM_CAVB_REGIME regime;
   double confidence;
   double trend_score;
   double volatility_score;
   double structure_score;
   string label;
};

struct ScoreComponents
{
   double trend;
   double volatility;
   double volume;
   double momentum;
   double structure;
   double breakout;
   double session;
   double execution;
   double total;
};
struct SymbolSpecs
{
   double point;
   int digits;
   double tick_size;
   double tick_value;
   double volume_min;
   double volume_max;
   double volume_step;
   int stops_level;
};

struct MarketSnapshot
{
   bool valid;
   string invalid_reason;
   datetime time;

   double bid;
   double ask;
   double spread;

   double trigger_open;
   double trigger_high;
   double trigger_low;
   double trigger_close;

   double atr_trigger;
   double ema_trigger;
   double ema50_trigger;
   double ema_alignment_score;
   double bollinger_upper;
   double bollinger_lower;
   double bollinger_width_atr;
   double market_structure_score;

   double macro_close;
   double atr_macro;
   double ema_macro;

   double normalized_ema_slope;
   double macro_ema_distance_atr;
   double trigger_ema_distance_atr;
   double trend_strength_atr;
   double daily_return_atr;
   double daily_range_atr;
   double daily_body_ratio;
   double weekly_return_atr;
   double weekly_range_atr;

   double body;
   double range;
   double body_ratio;

   double upper_wick;
   double lower_wick;
   double upper_wick_ratio;
   double lower_wick_ratio;

   double close_location;
   double expansion_atr;
   double extension_atr;
   double tick_volume;
   double avg_tick_volume;
   double tick_volume_ratio;

   double breakout_high;
   double breakout_low;
   double breakout_distance_atr;
   double breakout_range_atr;
   double liquidity_sweep_direction;
   double liquidity_sweep_atr;
   double displacement_score;
   double institutional_flow_score;
   double impulse_score;
   int trigger_hour;
   int trigger_minute;
   double prior_bar_return_atr;
   double two_bar_momentum_atr;
   double trade_directional_momentum_atr;
   double avg_range_atr;
   double range_compression_ratio;
   double breakout_efficiency;
   double wick_pressure_ratio;
   double adx_trigger;
   double plus_di_trigger;
   double minus_di_trigger;
   double rsi_trigger;
   double di_pressure;
   double flow_pressure_score;
   double ichimoku_tenkan;
   double ichimoku_kijun;
   double ichimoku_span_a;
   double ichimoku_span_b;
   double ichimoku_cloud_top;
   double ichimoku_cloud_bottom;
   double ichimoku_bias;
   double macd_main;
   double macd_signal;
   double macd_histogram;
   double macd_histogram_slope;
   double ema200_trigger;
   double ema200_distance_atr;
   double supertrend_direction;
   double supertrend_distance_atr;
   double scalping_opportunity_score;
};

struct SignalResult
{
   bool valid;
   ENUM_SIGNAL_DIRECTION direction;

   double signal_high;
   double signal_low;

   double body_ratio;
   double expansion_atr;
   double close_location;
   double extension_atr;
   double trade_directional_momentum_atr;
   double setup_quality_score;
   double directional_di_separation;
   double directional_rsi_bias;
   double flow_context_score;
   string entry_model;
   double scalping_opportunity_score;
   string trade_management_mode;
   double sl_buffer_atr;
   double risk_multiplier;
   double learned_strength_score;
   string learned_strength_tier;
   double learned_context_score;
   string learned_context_tier;
   double learned_hostility_score;
   string learned_hostility_tier;
   double learned_conviction_score;
   string learned_conviction_tier;
   double learned_payoff_score;
   string learned_quality_grade;
   string learned_exit_profile;
   double robust_quality_score;
   string robust_quality_tier;
   int trigger_hour;

   string signal_id;
   string context_profile;
   string regime_label;
   double risk_reward_ratio;
   int max_bars_in_trade;
   double min_progress_r;
   ENUM_BLOCK_REASON block_reason;
};

struct RiskResult
{
   bool valid;

   double entry_price;
   double stop_price;
   double take_profit_price;

   double stop_distance_price;
   double stop_distance_points;

   double risk_money;
   double volume;

   double expected_loss;
   double expected_profit;
   double effective_rr;
   double effective_sl_buffer_atr;

   string rejection_reason;
};

struct TradeContext
{
   string signal_id;

   ENUM_SIGNAL_DIRECTION direction;

   datetime signal_time;
   datetime order_time;
   datetime fill_time;

   double signal_atr;

   double requested_entry;
   double fill_price;

   double initial_sl;
   double current_sl;
   double tp;

   double requested_volume;
   double filled_volume;

   double initial_risk_money;

   ulong order_ticket;
   ulong deal_ticket;
   ulong position_ticket;
};

#endif



















