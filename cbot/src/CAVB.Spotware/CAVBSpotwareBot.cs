using System;
using System.Collections.Generic;
using System.Linq;
using cAlgo.API;
using cAlgo.API.Internals;

namespace CAVB.Spotware;

[Robot(TimeZone = TimeZones.UTC, AccessRights = AccessRights.None)]
public sealed class CAVBSpotwareBot : Robot
{
    private const string LabelPrefix = "CAVB-SW";

    [Parameter("Symbols", DefaultValue = "EURUSD,GBPUSD,USDJPY,USDCHF,AUDUSD,USDCAD,NZDUSD")]
    public string SymbolList { get; set; } = string.Empty;
    [Parameter("Entry timeframe", DefaultValue = "Minute5")]
    public TimeFrame EntryTimeFrame { get; set; } = TimeFrame.Minute5;
    [Parameter("Confirmation timeframe", DefaultValue = "Minute15")]
    public TimeFrame ConfirmationTimeFrame { get; set; } = TimeFrame.Minute15;
    [Parameter("Regime timeframe", DefaultValue = "Hour")]
    public TimeFrame RegimeTimeFrame { get; set; } = TimeFrame.Hour;
    [Parameter("Macro timeframe", DefaultValue = "Hour4")]
    public TimeFrame MacroTimeFrame { get; set; } = TimeFrame.Hour4;

    [Parameter("Enable order execution", DefaultValue = false)]
    public bool EnableExecution { get; set; }
    [Parameter("Demo accounts only", DefaultValue = true)]
    public bool DemoOnly { get; set; }
    [Parameter("Risk per trade %", DefaultValue = 0.50, MinValue = 0.05, MaxValue = 2.00, Step = 0.05)]
    public double RiskPerTradePercent { get; set; }
    [Parameter("Maximum portfolio risk %", DefaultValue = 3.00, MinValue = 0.50, MaxValue = 8.00)]
    public double MaxPortfolioRiskPercent { get; set; }
    [Parameter("Maximum daily loss %", DefaultValue = 2.00, MinValue = 0.25, MaxValue = 5.00)]
    public double MaxDailyLossPercent { get; set; }
    [Parameter("Maximum equity drawdown %", DefaultValue = 8.00, MinValue = 1.00, MaxValue = 20.00)]
    public double MaxEquityDrawdownPercent { get; set; }
    [Parameter("Maximum open positions", DefaultValue = 4, MinValue = 1, MaxValue = 12)]
    public int MaxOpenPositions { get; set; }
    [Parameter("Maximum consecutive losses", DefaultValue = 5, MinValue = 1, MaxValue = 12)]
    public int MaxConsecutiveLosses { get; set; }
    [Parameter("Minimum model score", DefaultValue = 62.0, MinValue = 50, MaxValue = 90)]
    public double MinimumScore { get; set; }
    [Parameter("Minimum probability", DefaultValue = 0.58, MinValue = 0.50, MaxValue = 0.85)]
    public double MinimumProbability { get; set; }
    [Parameter("Maximum correlated exposure", DefaultValue = 0.80, MinValue = 0.30, MaxValue = 1.00)]
    public double MaximumCorrelation { get; set; }
    [Parameter("Stagnation review minutes", DefaultValue = 120, MinValue = 30, MaxValue = 720)]
    public int StagnationReviewMinutes { get; set; }

    private sealed class SymbolRuntime
    {
        public Symbol Symbol { get; init; } = null!;
        public Bars EntryBars { get; init; } = null!;
        public Bars ConfirmBars { get; init; } = null!;
        public Bars RegimeBars { get; init; } = null!;
        public Bars MacroBars { get; init; } = null!;
        public MarketDepth Depth { get; init; } = null!;
        public MarketSnapshot? LastSnapshot { get; set; }
        public TradeSignal? LastSignal { get; set; }
    }

    private readonly Dictionary<string, SymbolRuntime> _runtimes = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<long, PositionThesis> _theses = new();
    private readonly CAVBModelEngine _model = new();
    private double _dayStartEquity;
    private double _peakEquity;
    private DateTime _riskDay;
    private int _consecutiveLosses;
    private bool _dailyLocked;

    protected override void OnStart()
    {
        _dayStartEquity = Account.Equity;
        _peakEquity = Account.Equity;
        _riskDay = Server.Time.Date;
        Positions.Closed += OnPositionClosed;

        foreach (var name in ParseSymbols())
        {
            var symbol = Symbols.GetSymbol(name);
            if (symbol == null)
            {
                Print("CAVB | symbol unavailable: {0}", name);
                continue;
            }
            var runtime = new SymbolRuntime
            {
                Symbol = symbol,
                EntryBars = MarketData.GetBars(EntryTimeFrame, symbol.Name),
                ConfirmBars = MarketData.GetBars(ConfirmationTimeFrame, symbol.Name),
                RegimeBars = MarketData.GetBars(RegimeTimeFrame, symbol.Name),
                MacroBars = MarketData.GetBars(MacroTimeFrame, symbol.Name),
                Depth = MarketData.GetMarketDepth(symbol.Name)
            };
            _runtimes[symbol.Name] = runtime;
            runtime.EntryBars.BarOpened += _ => Evaluate(runtime);
        }

        RestoreOpenPositionTheses();

        Timer.Start(TimeSpan.FromSeconds(5));
        Print("CAVB Spotware started | symbols={0} | execution={1} | account={2}",
            string.Join(",", _runtimes.Keys), EnableExecution, Account.IsLive ? "LIVE" : "DEMO");
        if (EnableExecution && DemoOnly && Account.IsLive)
        {
            Print("CAVB BLOCKED: DemoOnly is enabled on a live account.");
            Stop();
        }
    }

    protected override void OnTimer()
    {
        RefreshRiskState();
        ManagePositions();
        RenderDashboard();
    }

    protected override void OnException(Exception exception)
    {
        Print("CAVB exception: {0}", exception);
    }

    private void Evaluate(SymbolRuntime runtime)
    {
        try
        {
            var snapshot = _model.BuildSnapshot(runtime.Symbol, runtime.EntryBars, runtime.ConfirmBars,
                runtime.RegimeBars, runtime.MacroBars, runtime.Depth);
            var signal = _model.Evaluate(runtime.Symbol, snapshot, MinimumScore, MinimumProbability);
            runtime.LastSnapshot = snapshot;
            runtime.LastSignal = signal;
            Print("CAVB SIGNAL | {0} | {1} | {2} | score={3:F1} p={4:P1} ev={5:F2}R horizon={6}m | {7}",
                signal.SymbolName, signal.Direction, signal.Strategy, signal.Score, signal.Probability,
                signal.ExpectedValueR, signal.ExpectedHorizonMinutes, signal.Explanation);

            var reason = string.Empty;
            if (signal.IsValid && CanOpen(runtime, signal, out reason))
                Execute(runtime, signal);
            else if (signal.IsValid)
                Print("CAVB BLOCK | {0} | {1}", signal.SymbolName, reason);
        }
        catch (Exception ex)
        {
            Print("CAVB analysis failed for {0}: {1}", runtime.Symbol.Name, ex.Message);
        }
    }

    private bool CanOpen(SymbolRuntime runtime, TradeSignal signal, out string reason)
    {
        reason = string.Empty;
        if (!EnableExecution) { reason = "execution disabled"; return false; }
        if (DemoOnly && Account.IsLive) { reason = "demo only"; return false; }
        if (_dailyLocked) { reason = "risk guardian locked"; return false; }
        var ownPositions = Positions.Where(IsOwnPosition).ToArray();
        if (ownPositions.Length >= MaxOpenPositions) { reason = "max positions"; return false; }
        if (ownPositions.Any(p => p.SymbolName.Equals(signal.SymbolName, StringComparison.OrdinalIgnoreCase)))
        { reason = "symbol already open"; return false; }
        if ((ownPositions.Length + 1) * RiskPerTradePercent > MaxPortfolioRiskPercent + 1e-9)
        { reason = "portfolio risk budget"; return false; }
        if (HasCorrelatedExposure(runtime, signal.Direction, ownPositions, out var correlation))
        { reason = $"correlated exposure {correlation:F2}"; return false; }
        return true;
    }

    private void Execute(SymbolRuntime runtime, TradeSignal signal)
    {
        var symbol = runtime.Symbol;
        var volume = symbol.VolumeForProportionalRisk(ProportionalAmountType.Equity,
            RiskPerTradePercent, signal.StopPips, RoundingMode.Down);
        volume = symbol.NormalizeVolumeInUnits(volume, RoundingMode.Down);
        if (volume < symbol.VolumeInUnitsMin)
        {
            Print("CAVB BLOCK | {0} | calculated volume below broker minimum", symbol.Name);
            return;
        }

        var tradeType = signal.Direction == SignalDirection.Long ? TradeType.Buy : TradeType.Sell;
        var label = $"{LabelPrefix}|{symbol.Name}";
        var comment = $"{signal.Strategy}|p={signal.Probability:F2}|h={signal.ExpectedHorizonMinutes}";
        var result = ExecuteMarketOrder(tradeType, symbol.Name, volume, label,
            signal.StopPips, signal.TargetPips, comment, false, StopTriggerMethod.Trade);
        if (!result.IsSuccessful || result.Position == null)
        {
            Print("CAVB ORDER FAILED | {0} | {1}", symbol.Name, result.Error);
            return;
        }

        var position = result.Position;
        _theses[position.Id] = new PositionThesis
        {
            PositionId = position.Id, SymbolName = symbol.Name, Direction = signal.Direction,
            Strategy = signal.Strategy, EntryTime = position.EntryTime, EntryPrice = position.EntryPrice,
            InitialStopPrice = signal.StopPrice, InitialTargetPrice = signal.TargetPrice,
            InitialRiskPrice = Math.Abs(position.EntryPrice - signal.StopPrice),
            InitialAtr = runtime.LastSnapshot?.Atr ?? 0, InitialProbability = signal.Probability,
            ExpectedHorizonMinutes = signal.ExpectedHorizonMinutes
        };
        Print("CAVB OPEN | {0} | {1} | volume={2} sl={3:F1}p tp={4:F1}p risk={5:F2}%",
            symbol.Name, signal.Direction, volume, signal.StopPips, signal.TargetPips, RiskPerTradePercent);
    }

    private void ManagePositions()
    {
        foreach (var position in Positions.Where(IsOwnPosition).ToArray())
        {
            if (!_theses.TryGetValue(position.Id, out var thesis) || !_runtimes.TryGetValue(position.SymbolName, out var runtime))
                continue;
            var snapshot = runtime.LastSnapshot;
            var signal = runtime.LastSignal;
            if (snapshot == null || signal == null || thesis.InitialRiskPrice <= 0) continue;

            var symbol = runtime.Symbol;
            var current = position.TradeType == TradeType.Buy ? symbol.Bid : symbol.Ask;
            var favourable = position.TradeType == TradeType.Buy ? current - thesis.EntryPrice : thesis.EntryPrice - current;
            var r = favourable / thesis.InitialRiskPrice;
            var ageMinutes = (Server.Time - thesis.EntryTime).TotalMinutes;
            var sameDirection = signal.Direction == thesis.Direction;
            var oppositeConviction = signal.Direction != SignalDirection.None && !sameDirection && signal.Probability >= 0.66;

            if (oppositeConviction && ageMinutes >= 10 && r < 0.45)
            {
                Print("CAVB EXIT | {0} | thesis invalidated by opposite market evidence", position.SymbolName);
                ClosePosition(position);
                continue;
            }
            if (ageMinutes >= StagnationReviewMinutes && r < 0.20 && (!sameDirection || signal.Probability < 0.56))
            {
                Print("CAVB EXIT | {0} | stagnant and confidence deteriorated", position.SymbolName);
                ClosePosition(position);
                continue;
            }

            double? newStop = position.StopLoss;
            if (r >= 0.75 && !thesis.BreakEvenApplied)
            {
                var offset = symbol.PipSize * Math.Max(0.2, snapshot.SpreadPips * 0.25);
                newStop = position.TradeType == TradeType.Buy ? thesis.EntryPrice + offset : thesis.EntryPrice - offset;
                thesis.BreakEvenApplied = true;
            }
            if (r >= 1.15 && snapshot.Atr > 0)
            {
                var trail = position.TradeType == TradeType.Buy ? current - snapshot.Atr * 1.1 : current + snapshot.Atr * 1.1;
                newStop = BetterStop(position.TradeType, newStop, trail);
            }

            double? newTarget = position.TakeProfit;
            var nearTarget = position.TakeProfit.HasValue && Math.Abs(position.TakeProfit.Value - current) <= thesis.InitialRiskPrice * 0.35;
            if (nearTarget && sameDirection && signal.Probability >= 0.70 && thesis.TargetExtensions < 2)
            {
                newTarget = position.TradeType == TradeType.Buy
                    ? position.TakeProfit!.Value + thesis.InitialRiskPrice * 0.65
                    : position.TakeProfit!.Value - thesis.InitialRiskPrice * 0.65;
                thesis.TargetExtensions++;
            }

            if (newStop != position.StopLoss || newTarget != position.TakeProfit)
            {
                var modify = ModifyPosition(position, newStop, newTarget, ProtectionType.Absolute, false, StopTriggerMethod.Trade);
                if (!modify.IsSuccessful) Print("CAVB MODIFY FAILED | {0} | {1}", position.SymbolName, modify.Error);
            }
        }
    }

    private void RefreshRiskState()
    {
        if (Server.Time.Date != _riskDay)
        {
            _riskDay = Server.Time.Date;
            _dayStartEquity = Account.Equity;
            _consecutiveLosses = 0;
            _dailyLocked = false;
        }
        _peakEquity = Math.Max(_peakEquity, Account.Equity);
        var dailyLoss = _dayStartEquity > 0 ? (_dayStartEquity - Account.Equity) / _dayStartEquity * 100 : 0;
        var drawdown = _peakEquity > 0 ? (_peakEquity - Account.Equity) / _peakEquity * 100 : 0;
        if (dailyLoss >= MaxDailyLossPercent || drawdown >= MaxEquityDrawdownPercent || _consecutiveLosses >= MaxConsecutiveLosses)
            _dailyLocked = true;
    }

    private void RestoreOpenPositionTheses()
    {
        foreach (var position in Positions.Where(IsOwnPosition))
        {
            if (!position.StopLoss.HasValue || !_runtimes.ContainsKey(position.SymbolName)) continue;
            var direction = position.TradeType == TradeType.Buy ? SignalDirection.Long : SignalDirection.Short;
            var risk = Math.Abs(position.EntryPrice - position.StopLoss.Value);
            if (risk <= 0) continue;
            _theses[position.Id] = new PositionThesis
            {
                PositionId = position.Id, SymbolName = position.SymbolName, Direction = direction,
                Strategy = "RESTORED", EntryTime = position.EntryTime, EntryPrice = position.EntryPrice,
                InitialStopPrice = position.StopLoss.Value,
                InitialTargetPrice = position.TakeProfit ?? (direction == SignalDirection.Long
                    ? position.EntryPrice + risk * 1.5 : position.EntryPrice - risk * 1.5),
                InitialRiskPrice = risk, InitialAtr = 0, InitialProbability = 0.5,
                ExpectedHorizonMinutes = 60
            };
        }
    }

    private void OnPositionClosed(PositionClosedEventArgs args)
    {
        if (!IsOwnPosition(args.Position)) return;
        if (args.Position.NetProfit < 0) _consecutiveLosses++; else if (args.Position.NetProfit > 0) _consecutiveLosses = 0;
        _theses.Remove(args.Position.Id);
        Print("CAVB CLOSED | {0} | net={1:F2} | consecutive_losses={2}",
            args.Position.SymbolName, args.Position.NetProfit, _consecutiveLosses);
    }

    private bool HasCorrelatedExposure(SymbolRuntime candidate, SignalDirection direction, Position[] positions, out double strongest)
    {
        strongest = 0;
        foreach (var position in positions)
        {
            if (!_runtimes.TryGetValue(position.SymbolName, out var other)) continue;
            var correlation = SeriesMath.Correlation(candidate.ConfirmBars, other.ConfirmBars, 72);
            strongest = Math.Abs(correlation) > Math.Abs(strongest) ? correlation : strongest;
            var existingDirection = position.TradeType == TradeType.Buy ? SignalDirection.Long : SignalDirection.Short;
            var sameEffectiveDirection = correlation >= 0 ? existingDirection == direction : existingDirection != direction;
            if (Math.Abs(correlation) >= MaximumCorrelation && sameEffectiveDirection) return true;
        }
        return false;
    }

    private void RenderDashboard()
    {
        var ranked = _runtimes.Values.Where(x => x.LastSignal != null)
            .OrderByDescending(x => x.LastSignal!.ExpectedValueR).Take(7).ToArray();
        var lines = new List<string>
        {
            $"CAVB Spotware | {(EnableExecution ? "EXECUTION" : "ANALYSIS")} | {(Account.IsLive ? "LIVE" : "DEMO")}",
            $"Equity {Account.Equity:F2} | Positions {Positions.Count(IsOwnPosition)}/{MaxOpenPositions} | Risk lock {_dailyLocked}",
            "Symbol   Dir   Strategy                 Score   Prob    EV(R)  Horizon"
        };
        lines.AddRange(ranked.Select(x =>
        {
            var s = x.LastSignal!;
            return $"{s.SymbolName,-8} {s.Direction,-5} {s.Strategy,-24} {s.Score,5:F1} {s.Probability,6:P0} {s.ExpectedValueR,6:F2} {s.ExpectedHorizonMinutes,4}m";
        }));
        Chart.DrawStaticText("CAVB_SPOTWARE_PANEL", string.Join("\n", lines), VerticalAlignment.Top,
            HorizontalAlignment.Left, _dailyLocked ? Color.Red : Color.White);
    }

    private IEnumerable<string> ParseSymbols() => SymbolList.Split(new[] { ',', ';', ' ' }, StringSplitOptions.RemoveEmptyEntries)
        .Select(x => x.Trim().ToUpperInvariant()).Distinct(StringComparer.OrdinalIgnoreCase);
    private bool IsOwnPosition(Position p) => p.Label != null && p.Label.StartsWith(LabelPrefix, StringComparison.Ordinal);
    private static double? BetterStop(TradeType type, double? current, double candidate)
        => !current.HasValue ? candidate : type == TradeType.Buy ? Math.Max(current.Value, candidate) : Math.Min(current.Value, candidate);
}
