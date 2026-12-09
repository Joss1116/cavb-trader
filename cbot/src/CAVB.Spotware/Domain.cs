using System;

namespace CAVB.Spotware;

public enum SignalDirection { None = 0, Long = 1, Short = -1 }
public enum MarketRegime { Unknown, Range, Trend, Breakout, Compression, Expansion, Chaotic }

public sealed class MarketSnapshot
{
    public string SymbolName { get; init; } = string.Empty;
    public DateTime Time { get; init; }
    public double Bid { get; init; }
    public double Ask { get; init; }
    public double SpreadPips { get; init; }
    public double Close { get; init; }
    public double Atr { get; init; }
    public double AtrPercent { get; init; }
    public double EmaFast { get; init; }
    public double EmaSlow { get; init; }
    public double MacroEma { get; init; }
    public double MacroClose { get; init; }
    public double Rsi { get; init; }
    public double Adx { get; init; }
    public double PlusDi { get; init; }
    public double MinusDi { get; init; }
    public double MomentumAtr { get; init; }
    public double VolumeRatio { get; init; }
    public double RangeCompression { get; init; }
    public double BreakoutEfficiency { get; init; }
    public double BollingerZ { get; init; }
    public double Vwap { get; init; }
    public double VwapDistanceAtr { get; init; }
    public double LiquidityHigh { get; init; }
    public double LiquidityLow { get; init; }
    public double DomImbalance { get; init; }
    public double TrendAlignment { get; init; }
    public double StructureScore { get; init; }
    public double VolatilityScore { get; init; }
    public MarketRegime Regime { get; init; }
}

public sealed class TradeSignal
{
    public string SymbolName { get; init; } = string.Empty;
    public DateTime Time { get; init; }
    public SignalDirection Direction { get; init; }
    public string Strategy { get; init; } = "NONE";
    public double Score { get; init; }
    public double Probability { get; init; }
    public double ExpectedValueR { get; init; }
    public double EntryPrice { get; init; }
    public double StopPrice { get; init; }
    public double TargetPrice { get; init; }
    public double StopPips { get; init; }
    public double TargetPips { get; init; }
    public double RewardRisk { get; init; }
    public int ExpectedHorizonMinutes { get; init; }
    public string Explanation { get; init; } = string.Empty;
    public bool IsValid => Direction != SignalDirection.None && StopPips > 0 && TargetPips > 0;
}

public sealed class PositionThesis
{
    public long PositionId { get; init; }
    public string SymbolName { get; init; } = string.Empty;
    public SignalDirection Direction { get; init; }
    public string Strategy { get; init; } = string.Empty;
    public DateTime EntryTime { get; init; }
    public double EntryPrice { get; init; }
    public double InitialStopPrice { get; init; }
    public double InitialTargetPrice { get; init; }
    public double InitialRiskPrice { get; init; }
    public double InitialAtr { get; init; }
    public double InitialProbability { get; init; }
    public int ExpectedHorizonMinutes { get; init; }
    public int TargetExtensions { get; set; }
    public bool BreakEvenApplied { get; set; }
}
