using System;
using cAlgo.API;
using cAlgo.API.Internals;

namespace CAVB.Spotware;

internal static class SeriesMath
{
    public static double Ema(DataSeries values, int index, int period)
    {
        var start = Math.Max(0, index - period * 4);
        var result = values[start];
        var alpha = 2.0 / (period + 1.0);
        for (var i = start + 1; i <= index; i++)
            result += alpha * (values[i] - result);
        return result;
    }

    public static double Atr(Bars bars, int index, int period)
    {
        var start = Math.Max(1, index - period + 1);
        var sum = 0.0;
        var count = 0;
        for (var i = start; i <= index; i++)
        {
            sum += TrueRange(bars, i);
            count++;
        }
        return count == 0 ? 0 : sum / count;
    }

    public static double TrueRange(Bars bars, int index)
    {
        if (index <= 0) return bars.HighPrices[index] - bars.LowPrices[index];
        return Math.Max(bars.HighPrices[index] - bars.LowPrices[index],
            Math.Max(Math.Abs(bars.HighPrices[index] - bars.ClosePrices[index - 1]),
                Math.Abs(bars.LowPrices[index] - bars.ClosePrices[index - 1])));
    }

    public static double Rsi(DataSeries values, int index, int period)
    {
        if (index < period) return 50;
        var gain = 0.0;
        var loss = 0.0;
        for (var i = index - period + 1; i <= index; i++)
        {
            var change = values[i] - values[i - 1];
            if (change > 0) gain += change; else loss -= change;
        }
        if (loss <= 1e-12) return gain > 0 ? 100 : 50;
        var rs = gain / loss;
        return 100 - 100 / (1 + rs);
    }

    public static (double Adx, double PlusDi, double MinusDi) Adx(Bars bars, int index, int period)
    {
        if (index < period + 2) return (0, 0, 0);
        var tr = 0.0;
        var plus = 0.0;
        var minus = 0.0;
        var start = index - period + 1;
        for (var i = start; i <= index; i++)
        {
            tr += TrueRange(bars, i);
            var up = bars.HighPrices[i] - bars.HighPrices[i - 1];
            var down = bars.LowPrices[i - 1] - bars.LowPrices[i];
            if (up > down && up > 0) plus += up;
            if (down > up && down > 0) minus += down;
        }
        if (tr <= 1e-12) return (0, 0, 0);
        var plusDi = 100 * plus / tr;
        var minusDi = 100 * minus / tr;
        var adx = 100 * Math.Abs(plusDi - minusDi) / Math.Max(plusDi + minusDi, 1e-12);
        return (adx, plusDi, minusDi);
    }

    public static (double Mean, double StdDev) MeanStd(DataSeries values, int index, int period)
    {
        var start = Math.Max(0, index - period + 1);
        var count = index - start + 1;
        var sum = 0.0;
        for (var i = start; i <= index; i++) sum += values[i];
        var mean = sum / Math.Max(1, count);
        var variance = 0.0;
        for (var i = start; i <= index; i++) variance += Math.Pow(values[i] - mean, 2);
        return (mean, Math.Sqrt(variance / Math.Max(1, count)));
    }

    public static double Average(DataSeries values, int index, int period)
    {
        var start = Math.Max(0, index - period + 1);
        var sum = 0.0;
        for (var i = start; i <= index; i++) sum += values[i];
        return sum / Math.Max(1, index - start + 1);
    }

    public static double Highest(DataSeries values, int index, int period)
    {
        var result = double.MinValue;
        for (var i = Math.Max(0, index - period + 1); i <= index; i++) result = Math.Max(result, values[i]);
        return result;
    }

    public static double Lowest(DataSeries values, int index, int period)
    {
        var result = double.MaxValue;
        for (var i = Math.Max(0, index - period + 1); i <= index; i++) result = Math.Min(result, values[i]);
        return result;
    }

    public static double SessionVwap(Bars bars, int index)
    {
        var day = bars.OpenTimes[index].Date;
        var pv = 0.0;
        var volume = 0.0;
        for (var i = index; i >= 0 && bars.OpenTimes[i].Date == day; i--)
        {
            var typical = (bars.HighPrices[i] + bars.LowPrices[i] + bars.ClosePrices[i]) / 3.0;
            var v = Math.Max(1, bars.TickVolumes[i]);
            pv += typical * v;
            volume += v;
        }
        return volume > 0 ? pv / volume : bars.ClosePrices[index];
    }

    public static double Correlation(Bars left, Bars right, int lookback)
    {
        var count = Math.Min(lookback, Math.Min(left.Count - 2, right.Count - 2));
        if (count < 15) return 0;
        var lx = new double[count];
        var rx = new double[count];
        for (var n = 0; n < count; n++)
        {
            var li = left.Count - count - 1 + n;
            var ri = right.Count - count - 1 + n;
            lx[n] = Math.Log(left.ClosePrices[li] / left.ClosePrices[li - 1]);
            rx[n] = Math.Log(right.ClosePrices[ri] / right.ClosePrices[ri - 1]);
        }
        var lm = 0.0; var rm = 0.0;
        for (var i = 0; i < count; i++) { lm += lx[i]; rm += rx[i]; }
        lm /= count; rm /= count;
        var cov = 0.0; var lv = 0.0; var rv = 0.0;
        for (var i = 0; i < count; i++)
        {
            var ld = lx[i] - lm; var rd = rx[i] - rm;
            cov += ld * rd; lv += ld * ld; rv += rd * rd;
        }
        return lv <= 0 || rv <= 0 ? 0 : cov / Math.Sqrt(lv * rv);
    }

    public static double Clamp(double value, double min, double max) => Math.Max(min, Math.Min(max, value));
}
