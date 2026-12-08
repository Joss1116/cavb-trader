"""Terminales: la capa que el runtime MQL usa para precios, cuenta y ordenes.

- BaseTerminal: velas M30 en hora del servidor + agregacion H4/D1/W1, variables globales.
- SimTerminal: broker simulado (backtest y paper) con llenado de SL/TP por tick.
- CTraderTerminal vive en cavb/ctrader.py.

Hora del servidor: el modelo se calibro con la hora de un servidor MT5. La mayoria de
brokers MT5 de forex usan "cierre de Nueva York": UTC+2 en invierno y UTC+3 cuando
EE.UU. esta en horario de verano. Se configura con SERVER_TIME_MODE ("ny_close" o un
desfase fijo en horas, p. ej. "2").
"""
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from . import mql


# ------------------------------------------------------------------ hora del servidor

def _us_dst(utc_dt):
    """True si Nueva York esta en horario de verano en ese instante UTC."""
    y = utc_dt.year
    march = datetime(y, 3, 8, tzinfo=timezone.utc)
    start = march + timedelta(days=(6 - march.weekday()) % 7)          # 2do domingo de marzo
    start = start.replace(hour=7)                                     # 02:00 EST = 07:00 UTC
    nov = datetime(y, 11, 1, tzinfo=timezone.utc)
    end = nov + timedelta(days=(6 - nov.weekday()) % 7)               # 1er domingo de noviembre
    end = end.replace(hour=6)                                         # 02:00 EDT = 06:00 UTC
    return start <= utc_dt < end


def server_offset_seconds(utc_ts, mode):
    if mode == "ny_close":
        dt = datetime.fromtimestamp(utc_ts, tz=timezone.utc)
        return (3 if _us_dst(dt) else 2) * 3600
    return int(float(mode) * 3600)


def utc_to_server(utc_ts, mode):
    return int(utc_ts) + server_offset_seconds(utc_ts, mode)


# ------------------------------------------------------------------ velas

class BarSeries:
    __slots__ = ("time", "open", "high", "low", "close", "volume")

    def __init__(self):
        self.time, self.open, self.high, self.low, self.close, self.volume = [], [], [], [], [], []

    def append(self, t, o, h, l, c, v):
        self.time.append(t)
        self.open.append(o)
        self.high.append(h)
        self.low.append(l)
        self.close.append(c)
        self.volume.append(v)

    def update_last(self, h, l, c, v):
        self.high[-1] = max(self.high[-1], h)
        self.low[-1] = min(self.low[-1], l)
        self.close[-1] = c
        self.volume[-1] = v

    def trim(self, keep):
        if len(self.time) > keep:
            for arr in (self.time, self.open, self.high, self.low, self.close, self.volume):
                del arr[:len(arr) - keep]


def bucket_start(t, tf):
    if tf == mql.PERIOD_W1:
        # Semana de MT5: empieza el domingo 00:00 hora del servidor
        days = (t // 86400 + 4) % 7          # 1970-01-01 fue jueves -> 0=domingo
        return (t // 86400 - days) * 86400
    sec = mql.TF_SECONDS[tf]
    return t - t % sec


@dataclass
class Position:
    ticket: int
    symbol: str
    type: int
    volume: float
    price_open: float
    sl: float
    tp: float
    time: int
    time_msc: int
    magic: int
    comment: str
    swap: float = 0.0
    commission: float = 0.0


@dataclass
class OrderResult:
    ok: bool
    price: float = 0.0
    retcode: int = 0
    description: str = ""
    ticket: int = 0


@dataclass
class ClosedTrade:
    ticket: int
    type: int
    volume: float
    price_open: float
    price_close: float
    time_open: int
    time_close: int
    profit: float
    commission: float
    comment: str
    reason: str
    sl: float = 0.0
    tp: float = 0.0
    extra: dict = field(default_factory=dict)


class BaseTerminal:
    is_tester = False

    def __init__(self, symbol, base_tf=mql.PERIOD_M30, server_time_mode="ny_close", state_dir="/data",
                 max_bars=12000):
        self.symbol = symbol
        self.base_tf = base_tf
        self.server_time_mode = server_time_mode
        self.state_dir = state_dir
        self.max_bars = max_bars
        self._bars = {base_tf: BarSeries()}
        self._agg = {}
        self._now = 0
        self._bid = 0.0
        self._ask = 0.0
        self._specs = {}
        self._globals = None
        self._deals = {}
        self.listeners = []

    # ---- eventos hacia el bot (dashboard / alertas)
    def emit(self, kind, **data):
        for fn in self.listeners:
            fn(kind, data)

    def log(self, kind, msg):
        self.emit("log", level=kind, msg=msg)

    # ---- especificaciones del simbolo
    def spec(self, prop):
        return self._specs[prop]

    # ---- tiempo y precio
    def server_time(self):
        return self._now

    def tick(self):
        return self._bid, self._ask, self._now

    # ---- velas
    def bars(self, tf):
        if tf in (mql.PERIOD_CURRENT, self.base_tf):
            return self._bars[self.base_tf]
        series = self._agg.get(tf)
        base = self._bars[self.base_tf]
        if series is None:
            series = self._agg[tf] = [BarSeries(), 0]
        agg, done = series
        n = len(base.time)
        if done > n:
            agg.__init__()
            done = 0
        if agg.time and done > 0:
            # la ultima vela agregada puede estar incompleta: recalcularla
            last_start = agg.time[-1]
            while done > 0 and base.time[done - 1] >= last_start:
                done -= 1
            for arr in (agg.time, agg.open, agg.high, agg.low, agg.close, agg.volume):
                arr.pop()
        for i in range(done, n):
            t = bucket_start(base.time[i], tf)
            if agg.time and agg.time[-1] == t:
                agg.update_last(base.high[i], base.low[i], base.close[i], agg.volume[-1] + base.volume[i])
            else:
                agg.append(t, base.open[i], base.high[i], base.low[i], base.close[i], base.volume[i])
        series[1] = n
        return agg

    def add_base_bar(self, t, o, h, l, c, v):
        """Agrega o actualiza la vela base (hora del servidor)."""
        b = self._bars[self.base_tf]
        if b.time and t <= b.time[-1]:
            # actualizar una vela existente (la ultima o una reciente al reconciliar)
            for k in range(len(b.time) - 1, max(-1, len(b.time) - 8), -1):
                if b.time[k] == t:
                    if k < len(b.time) - 1:
                        b.open[k] = o
                    b.high[k], b.low[k], b.close[k], b.volume[k] = h, l, c, v
                    break
        elif not b.time or t > b.time[-1]:
            b.append(t, o, h, l, c, v)
            if len(b.time) > self.max_bars + 500:
                b.trim(self.max_bars)
                self._agg.clear()
                pass  # los indicadores detectan el recorte y se recalculan

    # ---- variables globales persistentes (estado del partial runner)
    def globals(self):
        if self._globals is None:
            self._globals = {}
            path = os.path.join(self.state_dir, "globals.json")
            if os.path.exists(path):
                try:
                    with open(path) as fh:
                        self._globals = json.load(fh)
                except (OSError, ValueError):
                    self._globals = {}
        return self._globals

    def save_globals(self):
        if self.is_tester:
            return
        try:
            os.makedirs(self.state_dir, exist_ok=True)
            with open(os.path.join(self.state_dir, "globals.json"), "w") as fh:
                json.dump(self._globals or {}, fh)
        except OSError:
            pass

    def deal(self, deal_id):
        return self._deals.get(deal_id)


class SimTerminal(BaseTerminal):
    """Broker simulado. Sirve para backtest (velas historicas) y para paper trading."""
    is_tester = True

    def __init__(self, symbol="EURUSD", balance=10000.0, spread_points=8, commission_per_lot=0.0,
                 contract_size=100000.0, digits=5, account_currency="USD", **kw):
        super().__init__(symbol, **kw)
        point = 10 ** -digits
        self._specs = {"point": point, "digits": digits, "tick_size": point,
                       "tick_value": contract_size * point, "volume_min": 0.01, "volume_max": 50.0,
                       "volume_step": 0.01, "stops_level": 0}
        self.contract_size = contract_size
        self.spread = spread_points * point
        self.commission_per_lot = commission_per_lot
        self.balance = balance
        self.account_currency = account_currency
        self._positions = []
        self._next_ticket = 1
        self.closed = []
        self.equity_curve = []
        self.trade_mode = mql.ACCOUNT_TRADE_MODE_DEMO

    def positions(self):
        return self._positions

    def account(self, prop):
        if prop == "balance":
            return self.balance
        if prop == "equity":
            return self.balance + sum(self._floating(p) for p in self._positions)
        if prop == "login":
            return 1
        if prop == "trade_mode":
            return self.trade_mode
        if prop == "margin_mode":
            return mql.ACCOUNT_MARGIN_MODE_RETAIL_HEDGING
        return 0

    def calc_profit(self, order_type, volume, price_open, price_close):
        sign = 1.0 if order_type == mql.ORDER_TYPE_BUY else -1.0
        return sign * (price_close - price_open) * volume * self.contract_size

    def _floating(self, p):
        price = self._bid if p.type == mql.POSITION_TYPE_BUY else self._ask
        return self.calc_profit(p.type, p.volume, p.price_open, price)

    def market_order(self, order_type, volume, sl, tp, comment, magic):
        price = self._ask if order_type == mql.ORDER_TYPE_BUY else self._bid
        commission = self.commission_per_lot * volume / 2.0
        self.balance -= commission
        p = Position(self._next_ticket, self.symbol, order_type, volume, price, sl, tp, self._now,
                     self._now * 1000, magic, comment[:31], commission=commission)
        self._next_ticket += 1
        self._positions.append(p)
        self.emit("open", position=p)
        return OrderResult(True, price, 10009, "done", p.ticket)

    def modify_position(self, ticket, sl, tp):
        for p in self._positions:
            if p.ticket == ticket:
                p.sl, p.tp = sl, tp
                self.emit("modify", position=p)
                return OrderResult(True, 0.0, 10009, "done", ticket)
        return OrderResult(False, 0.0, 10036, "position not found")

    def close_position(self, ticket, volume=None, reason="MANUAL", price=None):
        for p in list(self._positions):
            if p.ticket != ticket:
                continue
            px = price if price is not None else (self._bid if p.type == mql.POSITION_TYPE_BUY else self._ask)
            vol = p.volume if volume is None else min(volume, p.volume)
            profit = self.calc_profit(p.type, vol, p.price_open, px)
            commission = self.commission_per_lot * vol / 2.0
            self.balance += profit - commission
            frac = vol / p.volume
            open_comm = p.commission * frac
            p.commission -= open_comm
            trade = ClosedTrade(p.ticket, p.type, vol, p.price_open, px, p.time, self._now, profit,
                                commission + open_comm, p.comment, reason, p.sl, p.tp)
            self.closed.append(trade)
            if vol >= p.volume - 1e-9:
                self._positions.remove(p)
            else:
                p.volume = round(p.volume - vol, 2)
            self.emit("close", trade=trade)
            return OrderResult(True, px, 10009, "done", ticket)
        return OrderResult(False, 0.0, 10036, "position not found")

    def set_price(self, t, bid):
        self._now = t
        self._bid = bid
        self._ask = round(bid + self.spread, self._specs["digits"])
        for p in list(self._positions):
            if p.type == mql.POSITION_TYPE_BUY:
                if p.sl > 0 and self._bid <= p.sl:
                    self.close_position(p.ticket, reason="SL", price=p.sl)
                elif p.tp > 0 and self._bid >= p.tp:
                    self.close_position(p.ticket, reason="TP", price=p.tp)
            else:
                if p.sl > 0 and self._ask >= p.sl:
                    self.close_position(p.ticket, reason="SL", price=p.sl)
                elif p.tp > 0 and self._ask <= p.tp:
                    self.close_position(p.ticket, reason="TP", price=p.tp)
