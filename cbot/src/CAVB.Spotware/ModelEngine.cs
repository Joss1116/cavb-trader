using System;
using System.Collections.Generic;
using System.Linq;
using cAlgo.API;
using cAlgo.API.Internals;

namespace CAVB.Spotware;

public sealed class CAVBModelEngine
{
    public MarketSnapshot BuildSnapshot(Symbol symbol, Bars entry, Bars confirm, Bars regime, Bars macro, MarketDepth? depth)
    {
        var i = entry.Count - 2;
        var ci = confirm.Count - 2;
        var ri = regime.Count - 2;
        var mi = macro.Count - 2;
        if (i < 210 || ci < 60 || ri < 60 || mi < 210)
            throw new InvalidOperationException($"Insufficient history for {symbol.Name}");

        var atr = SeriesMath.Atr(entry, i, 14);
        var fast = SeriesMath.Ema(entry.ClosePrices, i, 20);
        var slow = SeriesMath.Ema(entry.ClosePrices, i, 200);
        var confirmFast = SeriesMath.Ema(confirm.ClosePrices, ci, 20);
        var confirmSlow = SeriesMath.Ema(confirm.ClosePrices, ci, 50);
        var regimeFast = SeriesMath.Ema(regime.ClosePrices, ri, 20);
        var regimeSlow = SeriesMath.Ema(regime.ClosePrices, ri, 50);
        var macroEma = SeriesMath.Ema(macro.ClosePrices, mi, 200);
        var (adx, plusDi, minusDi) = SeriesMath.Adx(entry, i, 14);
        var (mean, sd) = SeriesMath.MeanStd(entry.ClosePrices, i, 20);
        var avgVolume = SeriesMath.Average(entry.TickVolumes, i - 1, 20);
        var avgRange = 0.0;
        for (var n = i - 20; n < i; n++) avgRange += entry.HighPrices[n] - entry.LowPrices[n];
        avgRange /= 20.0;
        var currentRange = entry.HighPrices[i] - entry.LowPrices[i];
        var liquidityHigh = SeriesMath.Highest(entry.HighPrices, i - 1, 24);
        var liquidityLow = SeriesMath.Lowest(entry.LowPrices, i - 1, 24);
        var priorClose = entry.ClosePrices[Math.Max(0, i - 6)];
        var momentum = atr > 0 ? (entry.ClosePrices[i] - priorClose) / atr : 0;
        var direction = Math.Sign(entry.ClosePrices[i] - fast);
        var netMove = Math.Abs(entry.ClosePrices[i] - entry.ClosePrices[i - 6]);
        var path = 0.0;
        for (var n = i - 5; n <= i; n++) path += Math.Abs(entry.ClosePrices[n] - entry.ClosePrices[n - 1]);
        var efficiency = path > 0 ? netMove / path : 0;
        var alignmentVotes = new[]
        {
            Math.Sign(entry.ClosePrices[i] - fast), Math.Sign(fast - slow),
            Math.Sign(confirm.ClosePrices[ci] - confirmFast), Math.Sign(confirmFast - confirmSlow),
            Math.Sign(regimeFast - regimeSlow), Math.Sign(macro.ClosePrices[mi] - macroEma)
        };
        var alignment = alignmentVotes.Sum() / 6.0;
        var dom = DepthImbalance(depth);
        var compression = avgRange > 0 ? currentRange / avgRange : 1;
        var atrPercent = entry.ClosePrices[i] > 0 ? atr / entry.ClosePrices[i] * 100 : 0;
        var trendStrength = SeriesMath.Clamp((Math.Abs(alignment) * 0.55) + (adx / 100.0 * 0.45), 0, 1);
        var structure = SeriesMath.Clamp((efficiency * 0.5) + (Math.Min(2, Math.Abs(momentum)) / 2 * 0.3) + (Math.Abs(dom) * 0.2), 0, 1);
        var volatility = SeriesMath.Clamp(1 - Math.Abs(compression - 1), 0, 1);
        var regimeType = Classify(adx, compression, efficiency, currentRange, atr);
        var vwap = SeriesMath.SessionVwap(entry, i);

        return new MarketSnapshot
        {
            SymbolName = symbol.Name,
            Time = entry.OpenTimes[i], Bid = symbol.Bid, Ask = symbol.Ask,
            SpreadPips = symbol.PipSize > 0 ? (symbol.Ask - symbol.Bid) / symbol.PipSize : 0,
            Close = entry.ClosePrices[i], Atr = atr, AtrPercent = atrPercent,
            EmaFast = fast, EmaSlow = slow, MacroEma = macroEma, MacroClose = macro.ClosePrices[mi],
            Rsi = SeriesMath.Rsi(entry.ClosePrices, i, 14), Adx = adx, PlusDi = plusDi, MinusDi = minusDi,
            MomentumAtr = momentum, VolumeRatio = avgVolume > 0 ? entry.TickVolumes[i] / avgVolume : 1,
            RangeCompression = compression, BreakoutEfficiency = efficiency,
            BollingerZ = sd > 0 ? (entry.ClosePrices[i] - mean) / sd : 0,
            Vwap = vwap, VwapDistanceAtr = atr > 0 ? (entry.ClosePrices[i] - vwap) / atr : 0,
            LiquidityHigh = liquidityHigh, LiquidityLow = liquidityLow, DomImbalance = dom,
            TrendAlignment = alignment, StructureScore = structure,
            VolatilityScore = volatility, Regime = regimeType
        };
    }

    public TradeSignal Evaluate(Symbol symbol, MarketSnapshot s, double minScore, double minProbability)
    {
        var longTrend = SeriesMath.Clamp((s.TrendAlignment + 1) / 2, 0, 1);
        var shortTrend = SeriesMath.Clamp((1 - s.TrendAlignment) / 2, 0, 1);
        var longMomentum = SeriesMath.Clamp(0.5 + s.MomentumAtr / 3, 0, 1);
        var shortMomentum = SeriesMath.Clamp(0.5 - s.MomentumAtr / 3, 0, 1);
        var longFlow = SeriesMath.Clamp(0.5 + (s.PlusDi - s.MinusDi) / 60 + s.DomImbalance * 0.2, 0, 1);
        var shortFlow = SeriesMath.Clamp(0.5 + (s.MinusDi - s.PlusDi) / 60 - s.DomImbalance * 0.2, 0, 1);
        var longLocation = SeriesMath.Clamp(0.5 - s.VwapDistanceAtr / 5, 0, 1);
        var shortLocation = SeriesMath.Clamp(0.5 + s.VwapDistanceAtr / 5, 0, 1);
        var breakoutLong = s.Close >= s.LiquidityHigh ? 1.0 : SeriesMath.Clamp(0.5 + s.MomentumAtr / 4, 0, 1);
        var breakoutShort = s.Close <= s.LiquidityLow ? 1.0 : SeriesMath.Clamp(0.5 - s.MomentumAtr / 4, 0, 1);
        var quality = SeriesMath.Clamp(s.StructureScore * 0.55 + s.BreakoutEfficiency * 0.25 + Math.Min(1.5, s.VolumeRatio) / 1.5 * 0.2, 0, 1);

        var longScore = 100 * (longTrend * 0.28 + longMomentum * 0.20 + longFlow * 0.17 + quality * 0.20 + breakoutLong * 0.10 + longLocation * 0.05);
        var shortScore = 100 * (shortTrend * 0.28 + shortMomentum * 0.20 + shortFlow * 0.17 + quality * 0.20 + breakoutShort * 0.10 + shortLocation * 0.05);
        var direction = longScore > shortScore ? SignalDirection.Long : SignalDirection.Short;
        var score = Math.Max(longScore, shortScore);
        var edge = Math.Abs(longScore - shortScore);
        var probability = SeriesMath.Clamp(0.5 + (score - 50) / 100 + edge / 250, 0.5, 0.88);
        var strategy = SelectStrategy(s, direction);
        var rr = SeriesMath.Clamp(0.8 + probability * 1.7 + s.BreakoutEfficiency * 0.5, 1.15, 2.8);
        var entry = direction == SignalDirection.Long ? symbol.Ask : symbol.Bid;
        var swingStop = direction == SignalDirection.Long ? s.LiquidityLow : s.LiquidityHigh;
        var atrStop = direction == SignalDirection.Long ? entry - s.Atr * 1.35 : entry + s.Atr * 1.35;
        var stop = direction == SignalDirection.Long ? Math.Max(swingStop, atrStop) : Math.Min(swingStop, atrStop);
        var minDistance = Math.Max(s.Atr * 0.8, symbol.PipSize * Math.Max(3, s.SpreadPips * 2.5));
        if (direction == SignalDirection.Long && entry - stop < minDistance) stop = entry - minDistance;
        if (direction == SignalDirection.Short && stop - entry < minDistance) stop = entry + minDistance;
        var risk = Math.Abs(entry - stop);
        var target = direction == SignalDirection.Long ? entry + risk * rr : entry - risk * rr;
        var stopPips = risk / symbol.PipSize;
        var targetPips = Math.Abs(target - entry) / symbol.PipSize;
        var costR = stopPips > 0 ? s.SpreadPips / stopPips : 1;
        var expectedValue = probability * rr - (1 - probability) - costR;
        var horizon = EstimateHorizon(s, rr);
        var valid = score >= minScore && probability >= minProbability && expectedValue > 0.05 && s.SpreadPips <= Math.Max(2.5, stopPips * 0.18);

        return new TradeSignal
        {
            SymbolName = s.SymbolName, Time = s.Time,
            Direction = valid ? direction : SignalDirection.None,
            Strategy = strategy, Score = score, Probability = probability,
            ExpectedValueR = expectedValue, EntryPrice = entry, StopPrice = stop, TargetPrice = target,
            StopPips = stopPips, TargetPips = targetPips, RewardRisk = rr,
            ExpectedHorizonMinutes = horizon,
            Explanation = $"regime={s.Regime};trend={s.TrendAlignment:F2};adx={s.Adx:F1};momentum={s.MomentumAtr:F2};volume={s.VolumeRatio:F2};dom={s.DomImbalance:F2};edge={edge:F1}"
        };
    }

    private static MarketRegime Classify(double adx, double compression, double efficiency, double range, double atr)
    {
        if (atr <= 0) return MarketRegime.Unknown;
        if (compression < 0.65) return MarketRegime.Compression;
        if (range / atr > 1.8 && efficiency > 0.55) return MarketRegime.Breakout;
        if (range / atr > 1.5) return MarketRegime.Expansion;
        if (adx > 24 && efficiency > 0.35) return MarketRegime.Trend;
        if (adx < 18 && efficiency < 0.35) return MarketRegime.Range;
        return MarketRegime.Chaotic;
    }

    private static string SelectStrategy(MarketSnapshot s, SignalDirection direction)
    {
        if (s.Regime == MarketRegime.Breakout || s.Close >= s.LiquidityHigh || s.Close <= s.LiquidityLow) return "BREAKOUT_RETEST";
        if (s.Regime == MarketRegime.Trend && Math.Abs(s.VwapDistanceAtr) < 1.1) return "TREND_PULLBACK";
        if (Math.Abs(s.BollingerZ) > 1.8 && s.Adx < 22) return "MEAN_REVERSION";
        if (Math.Abs(s.DomImbalance) > 0.35 && s.VolumeRatio > 1.1) return "LIQUIDITY_FLOW";
        if (Math.Abs(s.MomentumAtr) > 0.7) return "MOMENTUM_CONTINUATION";
        return direction == SignalDirection.Long ? "MULTI_FACTOR_LONG" : "MULTI_FACTOR_SHORT";
    }

    private static int EstimateHorizon(MarketSnapshot s, double rr)
    {
        var baseMinutes = s.Regime switch
        {
            MarketRegime.Breakout => 30,
            MarketRegime.Trend => 60,
            MarketRegime.Range => 20,
            MarketRegime.Compression => 45,
            MarketRegime.Expansion => 30,
            _ => 25
        };
        return (int)SeriesMath.Clamp(baseMinutes * Math.Max(0.8, rr / 1.5), 15, 180);
    }

    private static double DepthImbalance(MarketDepth? depth)
    {
        if (depth == null) return 0;
        var bid = depth.BidEntries.Take(10).Sum(x => x.VolumeInUnits);
        var ask = depth.AskEntries.Take(10).Sum(x => x.VolumeInUnits);
        return bid + ask <= 0 ? 0 : (bid - ask) / (bid + ask);
    }
}
