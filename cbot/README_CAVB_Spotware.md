# CAVB Spotware

CAVB Spotware is a multi-symbol, multi-timeframe cBot for cTrader Automate. It is a new implementation informed by CAVB v3 rather than a line-by-line MQL5 translation.

## Current model

- Scans a configurable list of FX symbols from one cBot instance.
- Uses M5 for entries, M15 for confirmation, H1 for regime and H4 for macro direction by default.
- Measures EMA alignment, ATR, RSI, ADX/DI, momentum, tick-volume acceleration, range compression, breakout efficiency, Bollinger z-score, session VWAP, liquidity levels, spread and order-book imbalance.
- Routes opportunities among breakout/retest, trend pullback, momentum continuation, mean reversion, liquidity flow and multi-factor strategies.
- Produces score, probability, expected value in R, structural stop, adaptive target and an estimated horizon.
- Rejects duplicate-symbol and strongly correlated exposure.

## Dynamic trade management

There is no unconditional time-based close. A position is reviewed every five seconds and can:

- stay open while its thesis remains valid;
- move to break-even after sufficient progress;
- trail behind current ATR after stronger progress;
- extend the target up to two times when directional evidence remains strong;
- close when high-confidence opposite evidence invalidates the thesis;
- close after prolonged stagnation only when confidence has also deteriorated.

## Default demo risk profile

- Execution disabled until explicitly enabled.
- Demo-only protection enabled.
- 0.50% equity risk per trade.
- 3.00% maximum configured portfolio risk.
- Four simultaneous positions.
- 2.00% daily loss lock.
- 8.00% peak-equity drawdown lock.
- Five consecutive-loss lock.

These are research defaults, not a return guarantee. Validate each broker's symbol names, spreads and commission model in backtesting and demo before considering live execution.

## Build and install

```powershell
dotnet build .\CAVB.Spotware.sln --configuration Release
```

The build generates `CAVB.Spotware.algo` and publishes a copy to:

`%USERPROFILE%\Documents\cAlgo\Sources\Robots\CAVB.Spotware.algo`

Open the `.algo` file with cTrader, start it on a demo account, keep `Enable order execution` disabled for the first analysis run, and confirm that all configured symbols are available under the broker's exact naming convention.

## Next validation work

1. Run symbol-by-symbol and portfolio backtests with commission and realistic spread data.
2. Export the signal stream and calibrate probability by strategy, symbol, regime and session.
3. Run walk-forward and out-of-sample tests; do not optimise and evaluate on the same period.
4. Run a demo forward test and compare predicted horizon, MFE, MAE, slippage and realised R.
5. Promote strategies only after minimum sample, stability and drawdown requirements are met.
