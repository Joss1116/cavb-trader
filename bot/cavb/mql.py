"""Runtime que imita la API de MQL5 que usa CAVB.

El codigo traducido (cavb/gen) llama a estas funciones igual que en MetaTrader.
Por debajo todo se resuelve contra un "terminal" (ver cavb/terminal.py), que puede
ser el simulador de backtest/paper o la conexion real a cTrader.

Los indicadores replican los algoritmos de los indicadores nativos de MT5
(iMA EMA, iATR, iRSI, iADX, iBands, iMACD, iIchimoku) y se calculan solo sobre
velas cerradas, igual que los lee el EA (shift >= 1).
"""
import calendar
import math
import sys
import time as _time
from datetime import datetime, timezone

from .types import *  # noqa: F401,F403
from .types import MqlDateTime, MqlRates, MqlTick, Ref, assign_struct  # noqa: F401

# ------------------------------------------------------------------ constantes
DBL_MAX = sys.float_info.max
EMPTY_VALUE = DBL_MAX
INVALID_HANDLE = -1
INIT_SUCCEEDED, INIT_FAILED, INIT_PARAMETERS_INCORRECT = 0, 1, 32767

PERIOD_CURRENT = 0
PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_M30 = 1, 5, 15, 30
PERIOD_H1, PERIOD_H4, PERIOD_D1, PERIOD_W1 = 16385, 16388, 16408, 32769
TF_SECONDS = {PERIOD_M1: 60, PERIOD_M5: 300, PERIOD_M15: 900, PERIOD_M30: 1800, PERIOD_H1: 3600,
              PERIOD_H4: 14400, PERIOD_D1: 86400, PERIOD_W1: 604800}
TF_NAMES = {PERIOD_M1: "PERIOD_M1", PERIOD_M5: "PERIOD_M5", PERIOD_M15: "PERIOD_M15", PERIOD_M30: "PERIOD_M30",
            PERIOD_H1: "PERIOD_H1", PERIOD_H4: "PERIOD_H4", PERIOD_D1: "PERIOD_D1", PERIOD_W1: "PERIOD_W1"}

MODE_SMA, MODE_EMA = 0, 1
PRICE_CLOSE = 1

ORDER_TYPE_BUY, ORDER_TYPE_SELL = 0, 1
POSITION_TYPE_BUY, POSITION_TYPE_SELL = 0, 1

ACCOUNT_BALANCE, ACCOUNT_EQUITY = "balance", "equity"
ACCOUNT_LOGIN, ACCOUNT_TRADE_MODE, ACCOUNT_MARGIN_MODE = "login", "trade_mode", "margin_mode"
ACCOUNT_TRADE_MODE_DEMO, ACCOUNT_TRADE_MODE_CONTEST, ACCOUNT_TRADE_MODE_REAL = 0, 1, 2
ACCOUNT_MARGIN_MODE_RETAIL_NETTING, ACCOUNT_MARGIN_MODE_EXCHANGE, ACCOUNT_MARGIN_MODE_RETAIL_HEDGING = 0, 1, 2

SYMBOL_POINT, SYMBOL_DIGITS, SYMBOL_TRADE_TICK_SIZE, SYMBOL_TRADE_TICK_VALUE = "point", "digits", "tick_size", "tick_value"
SYMBOL_VOLUME_MIN, SYMBOL_VOLUME_MAX, SYMBOL_VOLUME_STEP = "volume_min", "volume_max", "volume_step"
SYMBOL_TRADE_STOPS_LEVEL = "stops_level"

POSITION_SYMBOL, POSITION_COMMENT = "symbol", "comment"
POSITION_MAGIC, POSITION_TYPE, POSITION_TIME, POSITION_TIME_MSC = "magic", "type", "time", "time_msc"
POSITION_PRICE_OPEN, POSITION_SL, POSITION_TP, POSITION_VOLUME = "price_open", "sl", "tp", "volume"

DEAL_COMMISSION, DEAL_FEE, DEAL_MAGIC, DEAL_SYMBOL = "commission", "fee", "magic", "symbol"
DEAL_POSITION_ID, DEAL_ENTRY = "position_id", "entry"
DEAL_ENTRY_IN, DEAL_ENTRY_OUT, DEAL_ENTRY_INOUT = 0, 1, 2
TRADE_TRANSACTION_DEAL_ADD = 6

TERMINAL_TRADE_ALLOWED, MQL_TRADE_ALLOWED, MQL_TESTER = "terminal_trade_allowed", "mql_trade_allowed", "tester"
TIME_DATE, TIME_MINUTES, TIME_SECONDS = 1, 2, 4
FILE_WRITE, FILE_CSV, FILE_ANSI = 2, 8, 32

STAT_NAMES = """STAT_INITIAL_DEPOSIT STAT_PROFIT STAT_GROSS_PROFIT STAT_GROSS_LOSS STAT_PROFIT_FACTOR STAT_EXPECTED_PAYOFF
STAT_RECOVERY_FACTOR STAT_SHARPE_RATIO STAT_DEALS STAT_TRADES STAT_PROFIT_TRADES STAT_LOSS_TRADES STAT_SHORT_TRADES
STAT_LONG_TRADES STAT_PROFIT_SHORTTRADES STAT_PROFIT_LONGTRADES STAT_BALANCEMIN STAT_BALANCE_DD STAT_BALANCEDD_PERCENT
STAT_BALANCE_DDREL_PERCENT STAT_BALANCE_DD_RELATIVE STAT_EQUITYMIN STAT_EQUITY_DD STAT_EQUITYDD_PERCENT
STAT_EQUITY_DDREL_PERCENT STAT_EQUITY_DD_RELATIVE STAT_MAX_PROFITTRADE STAT_MAX_LOSSTRADE STAT_CONPROFITMAX
STAT_CONPROFITMAX_TRADES STAT_CONLOSSMAX STAT_CONLOSSMAX_TRADES""".split()
for _i, _n in enumerate(STAT_NAMES):
    globals()[_n] = _i

# ------------------------------------------------------------------ terminal activo
_T = None


def set_terminal(terminal):
    global _T, _Symbol, _Digits, _Point
    _T = terminal
    _Symbol = terminal.symbol
    _Digits = terminal.spec("digits")
    _Point = terminal.spec("point")


def terminal():
    return _T


_Symbol = ""
_Digits = 5
_Point = 0.00001
_Period = PERIOD_M15

# ------------------------------------------------------------------ matematicas y texto


def MathMax(a, b):
    return a if a >= b else b


def MathMin(a, b):
    return a if a <= b else b


def MathAbs(x):
    return abs(x)


def MathFloor(x):
    return float(math.floor(x))


def MathCeil(x):
    return float(math.ceil(x))


def MathRound(x):
    return float(math.floor(x + 0.5)) if x >= 0 else -float(math.floor(-x + 0.5))


def MathSqrt(x):
    return math.sqrt(x) if x >= 0 else float("nan")


def MathPow(a, b):
    return math.pow(a, b)


def MathLog(x):
    return math.log(x)


def MathExp(x):
    return math.exp(x)


def MathIsValidNumber(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


def CDIV(a, b):
    """Division entera de C (trunca hacia cero)."""
    q = abs(int(a)) // abs(int(b))
    return q if (a >= 0) == (b >= 0) else -q


def NormalizeDouble(x, digits):
    m = 10 ** int(digits)
    return MathRound(x * m) / m


def StringFind(s, sub, start=0):
    return s.find(sub, start)


def StringLen(s):
    return len(s)


def StringSubstr(s, start, length=-1):
    return s[start:] if length < 0 else s[start:start + length]


def StringToInteger(s):
    digits = ""
    for ch in s.strip():
        if ch.isdigit() or (ch in "+-" and not digits):
            digits += ch
        else:
            break
    try:
        return int(digits)
    except ValueError:
        return 0


def StringToDouble(s):
    try:
        return float(s)
    except ValueError:
        return 0.0


def IntegerToString(x, width=0, fill=" "):
    s = str(int(x))
    return s.rjust(width, fill) if width else s


def DoubleToString(x, digits=8):
    return f"{x:.{int(digits)}f}"


def StringFormat(fmt, *args):
    return fmt % args


def EnumToString(v):
    return TF_NAMES.get(v, str(v))


def Print(*args):
    if _T is not None:
        _T.log("PRINT", "".join(str(a) for a in args))


def GetLastError():
    return 0


def GetTickCount():
    return int(_time.monotonic() * 1000) & 0xFFFFFFFF


# ------------------------------------------------------------------ tiempo (hora del servidor, en segundos)


def TimeToStruct(t):
    dt = datetime.fromtimestamp(int(t), tz=timezone.utc)
    return MqlDateTime(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second,
                       (dt.weekday() + 1) % 7, dt.timetuple().tm_yday - 1)


def StructToTime(s):
    return calendar.timegm((s.year, s.mon, s.day, s.hour, s.min, s.sec, 0, 0, 0))


def TimeToString(t, flags=TIME_DATE | TIME_MINUTES):
    dt = datetime.fromtimestamp(int(t), tz=timezone.utc)
    parts = []
    if flags & TIME_DATE:
        parts.append(dt.strftime("%Y.%m.%d"))
    if flags & TIME_SECONDS:
        parts.append(dt.strftime("%H:%M:%S"))
    elif flags & TIME_MINUTES:
        parts.append(dt.strftime("%H:%M"))
    return " ".join(parts)


def TimeCurrent():
    return _T.server_time()


# ------------------------------------------------------------------ simbolo y cuenta


def SymbolInfoDouble(symbol, prop):
    return float(_T.spec(prop))


def SymbolInfoInteger(symbol, prop):
    return int(_T.spec(prop))


def SymbolInfoTick(symbol, tick):
    bid, ask, t = _T.tick()
    if bid <= 0 or ask <= 0:
        return False
    tick.bid, tick.ask, tick.time = bid, ask, t
    return True


def AccountInfoDouble(prop):
    return float(_T.account(prop))


def AccountInfoInteger(prop):
    return int(_T.account(prop))


def TerminalInfoInteger(prop):
    return 1


def MQLInfoInteger(prop):
    if prop == MQL_TESTER:
        return 1 if _T.is_tester else 0
    return 1


def OrderCalcProfit(order_type, symbol, volume, price_open, price_close, out):
    value = _T.calc_profit(order_type, volume, price_open, price_close)
    if value is None:
        return False
    out.v = value
    return True


# ------------------------------------------------------------------ posiciones abiertas
_selected = None


def PositionsTotal():
    return len(_T.positions())


def PositionGetTicket(index):
    global _selected
    pos = _T.positions()
    if 0 <= index < len(pos):
        _selected = pos[index]
        return _selected.ticket
    return 0


def PositionSelectByTicket(ticket):
    global _selected
    for p in _T.positions():
        if p.ticket == ticket:
            _selected = p
            return True
    return False


def PositionGetString(prop):
    return getattr(_selected, prop)


def PositionGetInteger(prop):
    return int(getattr(_selected, prop))


def PositionGetDouble(prop):
    return float(getattr(_selected, prop))


class CTrade:
    """Equivalente a CTrade de MQL5 sobre el terminal activo."""

    def __init__(self):
        self.magic = 0
        self.deviation = 0
        self._price = 0.0
        self._retcode = 0
        self._desc = ""

    def SetExpertMagicNumber(self, magic):
        self.magic = int(magic)

    def SetDeviationInPoints(self, points):
        self.deviation = int(points)

    def SetAsyncMode(self, flag):
        pass

    def _result(self, res):
        self._price = res.price
        self._retcode = res.retcode
        self._desc = res.description
        return res.ok

    def Buy(self, volume, symbol, price, sl, tp, comment=""):
        return self._result(_T.market_order(ORDER_TYPE_BUY, volume, sl, tp, comment, self.magic))

    def Sell(self, volume, symbol, price, sl, tp, comment=""):
        return self._result(_T.market_order(ORDER_TYPE_SELL, volume, sl, tp, comment, self.magic))

    def PositionModify(self, ticket, sl, tp):
        return self._result(_T.modify_position(ticket, sl, tp))

    def PositionClose(self, ticket, deviation=-1):
        return self._result(_T.close_position(ticket, None))

    def PositionClosePartial(self, ticket, volume, deviation=-1):
        return self._result(_T.close_position(ticket, volume))

    def ResultPrice(self):
        return self._price

    def ResultRetcode(self):
        return self._retcode

    def ResultRetcodeDescription(self):
        return self._desc


# ------------------------------------------------------------------ historial de deals (comisiones)


def HistoryDealSelect(deal):
    return _T.deal(deal) is not None


def HistoryDealGetInteger(deal, prop):
    return int(_T.deal(deal).get(prop, 0))


def HistoryDealGetDouble(deal, prop):
    return float(_T.deal(deal).get(prop, 0.0))


def HistoryDealGetString(deal, prop):
    return str(_T.deal(deal).get(prop, ""))


# ------------------------------------------------------------------ variables globales del terminal (persistentes)


def GlobalVariableCheck(name):
    return name in _T.globals()


def GlobalVariableGet(name):
    return float(_T.globals().get(name, 0.0))


def GlobalVariableSet(name, value):
    _T.globals()[name] = float(value)
    _T.save_globals()
    return _T.server_time()


def GlobalVariableDel(name):
    _T.globals().pop(name, None)
    _T.save_globals()
    return True


# ------------------------------------------------------------------ arrays


def ArraySize(a):
    return len(a)


def ArrayResize(a, n, reserve=0):
    if len(a) > n:
        del a[n:]
    else:
        a.extend([0] * (n - len(a)))
    return n


def ArrayInitialize(a, value):
    def fill(x):
        return [fill(v) for v in x] if isinstance(x, list) else value
    return fill(a)


# ------------------------------------------------------------------ velas


def iTime(symbol, tf, shift):
    bars = _T.bars(tf)
    n = len(bars.time)
    if shift >= n:
        return 0
    return bars.time[n - 1 - shift]


def iBarShift(symbol, tf, t, exact=False):
    bars = _T.bars(tf)
    times = bars.time
    n = len(times)
    if n == 0:
        return -1
    import bisect
    i = bisect.bisect_right(times, t) - 1
    if i < 0:
        return -1 if exact else n - 1
    if exact and times[i] != t:
        return -1
    return n - 1 - i


def CopyRates(symbol, tf, start, count, rates):
    bars = _T.bars(tf)
    n = len(bars.time)
    del rates[:]
    for s in range(start, start + count):
        i = n - 1 - s
        if i < 0:
            break
        rates.append(MqlRates(bars.time[i], bars.open[i], bars.high[i], bars.low[i], bars.close[i], bars.volume[i]))
    return len(rates)


# ------------------------------------------------------------------ indicadores
_handles = {}


class _Ind:
    """Indicador incremental sobre velas cerradas de un timeframe."""

    def __init__(self, tf):
        self.tf = tf
        self.n = 0          # velas cerradas procesadas
        self.first_time = None
        self.buffers = []

    def sync(self):
        bars = _T.bars(self.tf)
        closed = len(bars.time) - 1
        if closed <= 0:
            return bars
        if self.first_time != bars.time[0] or closed < self.n:
            self.reset()
            self.first_time = bars.time[0]
        while self.n < closed:
            i = self.n
            self.step(bars, i)
            self.n += 1
        return bars

    def reset(self):
        self.n = 0
        for b in self.buffers:
            del b[:]


def _ema(prev, price, period):
    a = 2.0 / (period + 1.0)
    return price * a + prev * (1.0 - a)


class _EMA(_Ind):
    def __init__(self, tf, period):
        super().__init__(tf)
        self.period = period
        self.v = []
        self.buffers = [self.v]

    def step(self, b, i):
        c = b.close[i]
        self.v.append(c if i == 0 else _ema(self.v[-1], c, self.period))


class _ATR(_Ind):
    def __init__(self, tf, period):
        super().__init__(tf)
        self.period = period
        self.tr = []
        self.v = []
        self.buffers = [self.v, self.tr]

    def step(self, b, i):
        p = self.period
        tr = 0.0 if i == 0 else max(b.high[i], b.close[i - 1]) - min(b.low[i], b.close[i - 1])
        self.tr.append(tr)
        if i < p:
            self.v.append(0.0)
        elif i == p:
            self.v.append(sum(self.tr[1:p + 1]) / p)
        else:
            self.v.append(self.v[-1] + (self.tr[i] - self.tr[i - p]) / p)


class _RSI(_Ind):
    def __init__(self, tf, period):
        super().__init__(tf)
        self.period = period
        self.v, self.pos, self.neg = [], [], []
        self.buffers = [self.v, self.pos, self.neg]

    def step(self, b, i):
        p = self.period
        if i < p:
            self.v.append(0.0)
            self.pos.append(0.0)
            self.neg.append(0.0)
            return
        if i == p:
            sp = sn = 0.0
            for k in range(1, p + 1):
                d = b.close[k] - b.close[k - 1]
                sp += d if d > 0 else 0.0
                sn += -d if d < 0 else 0.0
            pos, neg = sp / p, sn / p
        else:
            d = b.close[i] - b.close[i - 1]
            pos = (self.pos[-1] * (p - 1) + (d if d > 0 else 0.0)) / p
            neg = (self.neg[-1] * (p - 1) + (-d if d < 0 else 0.0)) / p
        self.pos.append(pos)
        self.neg.append(neg)
        if neg != 0.0:
            self.v.append(100.0 - 100.0 / (1.0 + pos / neg))
        else:
            self.v.append(100.0 if pos != 0.0 else 50.0)


class _ADX(_Ind):
    def __init__(self, tf, period):
        super().__init__(tf)
        self.period = period
        self.adx, self.pdi, self.ndi = [], [], []
        self.buffers = [self.adx, self.pdi, self.ndi]

    def step(self, b, i):
        p = self.period
        if i == 0:
            self.adx.append(0.0)
            self.pdi.append(0.0)
            self.ndi.append(0.0)
            return
        tmp_pos = b.high[i] - b.high[i - 1]
        tmp_neg = b.low[i - 1] - b.low[i]
        tmp_pos = max(tmp_pos, 0.0)
        tmp_neg = max(tmp_neg, 0.0)
        if tmp_pos > tmp_neg:
            tmp_neg = 0.0
        elif tmp_pos < tmp_neg:
            tmp_pos = 0.0
        else:
            tmp_pos = tmp_neg = 0.0
        pc = b.close[i - 1]
        tr = max(max(abs(b.high[i] - b.low[i]), abs(b.high[i] - pc)), abs(b.low[i] - pc))
        pd = 100.0 * tmp_pos / tr if tr != 0.0 else 0.0
        nd = 100.0 * tmp_neg / tr if tr != 0.0 else 0.0
        pdi = _ema(self.pdi[-1], pd, p)
        ndi = _ema(self.ndi[-1], nd, p)
        s = pdi + ndi
        dx = 100.0 * abs((pdi - ndi) / s) if s != 0.0 else 0.0
        self.pdi.append(pdi)
        self.ndi.append(ndi)
        self.adx.append(_ema(self.adx[-1], dx, p))


class _Bands(_Ind):
    def __init__(self, tf, period, dev):
        super().__init__(tf)
        self.period, self.dev = period, dev
        self.mid, self.up, self.lo = [], [], []
        self.buffers = [self.mid, self.up, self.lo]

    def step(self, b, i):
        p = self.period
        if i < p - 1:
            self.mid.append(0.0)
            self.up.append(0.0)
            self.lo.append(0.0)
            return
        window = b.close[i - p + 1:i + 1]
        ma = sum(window) / p
        sd = math.sqrt(sum((c - ma) ** 2 for c in window) / p)
        self.mid.append(ma)
        self.up.append(ma + self.dev * sd)
        self.lo.append(ma - self.dev * sd)


class _MACD(_Ind):
    def __init__(self, tf, fast, slow, signal):
        super().__init__(tf)
        self.fast, self.slow, self.sig = fast, slow, signal
        self.ef, self.es, self.main, self.signal = [], [], [], []
        self.buffers = [self.main, self.signal, self.ef, self.es]

    def step(self, b, i):
        c = b.close[i]
        ef = c if i == 0 else _ema(self.ef[-1], c, self.fast)
        es = c if i == 0 else _ema(self.es[-1], c, self.slow)
        self.ef.append(ef)
        self.es.append(es)
        self.main.append(ef - es)
        p = self.sig
        if i >= p - 1:
            self.signal.append(sum(self.main[i - p + 1:i + 1]) / p)
        else:
            self.signal.append(0.0)


class _Ichimoku(_Ind):
    def __init__(self, tf, tenkan, kijun, senkou):
        super().__init__(tf)
        self.tk, self.kj, self.sk = tenkan, kijun, senkou
        self.ten, self.kij, self.sa, self.sb = [], [], [], []
        self.buffers = [self.ten, self.kij, self.sa, self.sb]

    def _mid(self, b, i, n):
        lo = max(0, i - n + 1)
        return (max(b.high[lo:i + 1]) + min(b.low[lo:i + 1])) / 2.0

    def step(self, b, i):
        t = self._mid(b, i, self.tk)
        k = self._mid(b, i, self.kj)
        self.ten.append(t)
        self.kij.append(k)
        self.sa.append((t + k) / 2.0)
        self.sb.append(self._mid(b, i, self.sk))


def _register(ind):
    h = len(_handles) + 1
    _handles[h] = ind
    return h


def reset_indicators():
    _handles.clear()


def iMA(symbol, tf, period, shift, method, price):
    return _register(_EMA(tf, period))


def iATR(symbol, tf, period):
    return _register(_ATR(tf, period))


def iRSI(symbol, tf, period, price):
    return _register(_RSI(tf, period))


def iADX(symbol, tf, period):
    return _register(_ADX(tf, period))


def iBands(symbol, tf, period, shift, dev, price):
    return _register(_Bands(tf, period, dev))


def iMACD(symbol, tf, fast, slow, signal, price):
    return _register(_MACD(tf, fast, slow, signal))


def iIchimoku(symbol, tf, tenkan, kijun, senkou):
    return _register(_Ichimoku(tf, tenkan, kijun, senkou))


def IndicatorRelease(h):
    _handles.pop(h, None)
    return True


def BarsCalculated(h):
    ind = _handles.get(h)
    if ind is None:
        return -1
    bars = ind.sync()
    return len(bars.time)


def CopyBuffer(h, buffer_index, start, count, out):
    ind = _handles.get(h)
    if ind is None:
        return -1
    ind.sync()
    buf = ind.buffers[buffer_index]
    n = len(buf)
    del out[:]
    for s in range(start, start + count):
        # shift 0 = vela en formacion (no se calcula: el EA solo lee shift >= 1)
        i = n - s
        if s == 0 or i < 0 or i >= n:
            break
        out.append(buf[i])
    return len(out)


# ------------------------------------------------------------------ archivos / timers (no aplican fuera de MT5)


def EventSetTimer(seconds):
    return True


def EventKillTimer():
    pass


def FolderCreate(name):
    return True


def FileOpen(*args):
    return INVALID_HANDLE


def FileWrite(*args):
    pass


def FileClose(*args):
    pass


def TesterStatistics(stat):
    return 0.0
