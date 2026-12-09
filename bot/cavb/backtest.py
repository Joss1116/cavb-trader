"""Backtest del EA traducido sobre velas M30 historicas (CSV).

Genera 4 ticks por vela (apertura, extremo, extremo, cierre) igual que el modo
"OHLC de M1" de MT5 pero sobre M30, asi que es una aproximacion: sirve para
comprobar que el modelo corre y produce operaciones parecidas, no para replicar
al centavo el tester de MT5.

Uso:
  python -m cavb.backtest datos.csv --preset CAVB_L175_DEMO_ACTIVE --desde 2018-01-01 --hasta 2022-01-01
El CSV debe tener columnas: fecha/hora (hora del servidor), open, high, low, close, tick_volume.
"""
import argparse
import calendar
import csv
import logging
import time
from collections import defaultdict
from datetime import datetime

from . import engine, logger, mql
from .config import C
from .terminal import SimTerminal


def load_csv(path, scale=None):
    rows = []
    with open(path) as fh:
        reader = csv.reader(fh)
        header = next(reader)
        for r in reader:
            dt = datetime.strptime(r[0][:19], "%Y-%m-%d %H:%M:%S")
            t = calendar.timegm(dt.timetuple())
            o, h, l, c = (float(x) for x in r[1:5])
            v = int(float(r[5])) if len(r) > 5 else 1
            rows.append([t, o, h, l, c, v])
    if scale is None:
        scale = 1e-5 if rows and rows[0][1] > 1000 else 1.0
    if scale != 1.0:
        for r in rows:
            for k in range(1, 5):
                r[k] = round(r[k] * scale, 5)
    return rows


class MemorySink:
    def __init__(self):
        self.events = defaultdict(int)
        self.paper = []
        self.signals = 0
        self.blocks = defaultdict(int)

    def event(self, level, name, detail):
        self.events[name] += 1

    def signal(self, row):
        self.signals += 1
        self.blocks[(row.get("entry_model") or "?", row.get("block_reason"))] += 1

    def paper_trade(self, row):
        self.paper.append(row)

    def regime(self, row):
        pass


def run(rows, preset, start=None, end=None, balance=10000.0, spread_points=8, commission_per_lot=0.0,
        warmup_bars=3000, verbose=False):
    C.load(preset)
    term = SimTerminal(balance=balance, spread_points=spread_points, commission_per_lot=commission_per_lot,
                       state_dir="/tmp", max_bars=10 ** 9, base_tf=int(C.Trigger_Timeframe))
    bar_sec = mql.TF_SECONDS[int(C.Trigger_Timeframe)]
    sink = MemorySink()
    logger.set_sink(sink)
    expert = engine.create_expert(term)
    t_start = calendar.timegm(datetime.strptime(start, "%Y-%m-%d").timetuple()) if start else None
    t_end = calendar.timegm(datetime.strptime(end, "%Y-%m-%d").timetuple()) if end else None

    first = 0
    if t_start is not None:
        while first < len(rows) and rows[first][0] < t_start:
            first += 1
    warm = max(0, first - warmup_bars)
    for r in rows[warm:first]:
        term.add_base_bar(*r)
    if first > warm:
        term.set_price(rows[first - 1][0] + bar_sec - 1, rows[first - 1][4])

    init = expert.OnInit()
    if init != 0:
        raise SystemExit(f"OnInit fallo: {init}")
    t0 = time.time()
    daily_equity = {}
    for idx in range(first, len(rows)):
        t, o, h, l, c, v = rows[idx]
        if t_end is not None and t >= t_end:
            break
        up = c >= o
        path = [(0, o), (bar_sec // 3, l if up else h), (2 * bar_sec // 3, h if up else l), (bar_sec - 1, c)]
        hi = lo = o
        for k, (dt, px) in enumerate(path):
            hi = max(hi, px)
            lo = min(lo, px)
            vol = max(1, int(v * (k + 1) / 4))
            term.add_base_bar(t, o, hi, lo, px, vol)
            term.set_price(t + dt, px)
            expert.OnTick()
        day = t - t % 86400
        daily_equity[day] = term.account("equity")
    for p in list(term.positions()):
        term.close_position(p.ticket, reason="END")
    return term, sink, daily_equity, time.time() - t0


def summarize(term, daily_equity, balance):
    trades = term.closed
    by_ticket = defaultdict(float)
    for tr in trades:
        by_ticket[tr.ticket] += tr.profit - tr.commission
    results = list(by_ticket.values())
    wins = [x for x in results if x > 0]
    losses = [x for x in results if x <= 0]
    gp, gl = sum(wins), -sum(losses)
    peak, max_dd = balance, 0.0
    for d in sorted(daily_equity):
        eq = daily_equity[d]
        peak = max(peak, eq)
        max_dd = max(max_dd, (peak - eq) / peak * 100 if peak else 0)
    years = defaultdict(lambda: [0, 0.0])
    for tr in trades:
        y = datetime.utcfromtimestamp(tr.time_close).year
        years[y][0] += 1
        years[y][1] += tr.profit - tr.commission
    return {
        "trades": len(results), "winrate": 100.0 * len(wins) / len(results) if results else 0.0,
        "profit_factor": gp / gl if gl > 0 else float("inf"), "net": term.balance - balance,
        "return_pct": (term.balance - balance) / balance * 100, "max_dd_pct_daily": max_dd,
        "years": {y: {"cierres": n, "neto": round(p, 2)} for y, (n, p) in sorted(years.items())},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--preset", default="CAVB_L175_DEMO_ACTIVE")
    ap.add_argument("--desde")
    ap.add_argument("--hasta")
    ap.add_argument("--balance", type=float, default=10000.0)
    ap.add_argument("--spread", type=float, default=8, help="spread en puntos (0.1 pip)")
    ap.add_argument("--comision", type=float, default=0.0, help="comision ida y vuelta por lote")
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)
    rows = load_csv(args.csv)
    term, sink, eq, secs = run(rows, args.preset, args.desde, args.hasta, args.balance, args.spread, args.comision)
    s = summarize(term, eq, args.balance)
    print(f"Backtest {C.preset_name} en {secs:.0f}s")
    for k, v in s.items():
        print(f"  {k}: {v}")
    models = defaultdict(lambda: [0, 0.0])
    for row in sink.paper:
        models[row.get("entry_model", "?")][0] += 1
        models[row.get("entry_model", "?")][1] += row.get("result_r", 0.0)
    print("  R por motor (espejo paper):", {k: (n, round(r, 2)) for k, (n, r) in models.items()})
    print("  senales evaluadas:", sink.signals)
    print("  top bloqueos (motor, motivo):")
    for (m, b), n in sorted(sink.blocks.items(), key=lambda x: -x[1])[:15]:
        print(f"    {n:6d}  {m}  {b}")
    print("  top eventos:")
    for k, n in sorted(sink.events.items(), key=lambda x: -x[1])[:25]:
        print(f"    {n:6d}  {k}")
    by_day = defaultdict(int)
    for tr in term.closed:
        by_day[tr.time_open // 86400] += 1
    if by_day:
        print(f"  operaciones por dia con actividad: media {sum(by_day.values()) / len(by_day):.1f}, dias con trades {len(by_day)}")


if __name__ == "__main__":
    main()
