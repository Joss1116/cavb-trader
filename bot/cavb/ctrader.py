"""Conexion a cTrader Open API (asyncio + protobuf) y terminal para el EA traducido.

El cliente corre en el loop de asyncio. El EA corre en otro hilo: cuando necesita
abrir/cerrar/modificar, el terminal envia la peticion al loop y espera la respuesta.
"""
import asyncio
import logging
import ssl
import struct
import threading
import time

from ctrader_open_api.messages import OpenApiCommonMessages_pb2 as CM
from ctrader_open_api.messages import OpenApiMessages_pb2 as M
from ctrader_open_api.messages import OpenApiModelMessages_pb2 as MM

from . import mql
from .terminal import BaseTerminal, OrderResult, Position, utc_to_server

log = logging.getLogger("cavb.ctrader")

HOSTS = {"demo": "demo.ctraderapi.com", "live": "live.ctraderapi.com"}
PORT = 5035
PRICE_SCALE = 100000.0  # precios de spots/trendbars vienen como enteros * 1e5

PT = MM.ProtoOAPayloadType
TF_TO_PERIOD = {mql.PERIOD_M1: "M1", mql.PERIOD_M5: "M5", mql.PERIOD_M15: "M15", mql.PERIOD_M30: "M30",
                mql.PERIOD_H1: "H1", mql.PERIOD_H4: "H4"}
HEARTBEAT = CM.ProtoHeartbeatEvent().payloadType

# payloadType -> clase de mensaje
_CLASSES = {}
for _name in dir(M):
    _cls = getattr(M, _name)
    if _name.startswith("ProtoOA") and hasattr(_cls, "DESCRIPTOR") and "payloadType" in _cls.DESCRIPTOR.fields_by_name:
        _CLASSES[_cls().payloadType] = _cls
_CLASSES[CM.ProtoErrorRes().payloadType] = CM.ProtoErrorRes
_CLASSES[HEARTBEAT] = CM.ProtoHeartbeatEvent


class OpenApiError(Exception):
    pass


class OpenApiClient:
    def __init__(self, host):
        self.host = host
        self.reader = None
        self.writer = None
        self.pending = {}
        self.msg_id = 0
        self.handlers = []
        self.connected = asyncio.Event()
        self._tasks = []

    async def connect(self):
        ctx = ssl.create_default_context()
        self.reader, self.writer = await asyncio.open_connection(self.host, PORT, ssl=ctx)
        self._tasks = [asyncio.create_task(self._read_loop()), asyncio.create_task(self._heartbeat())]
        self.connected.set()

    async def close(self):
        self.connected.clear()
        for t in self._tasks:
            t.cancel()
        if self.writer:
            self.writer.close()
        for fut in self.pending.values():
            if not fut.done():
                fut.set_exception(OpenApiError("desconectado"))
        self.pending.clear()

    async def _heartbeat(self):
        while True:
            await asyncio.sleep(10)
            await self._write(CM.ProtoHeartbeatEvent())

    async def _write(self, msg, client_id=None):
        wrapper = CM.ProtoMessage(payloadType=msg.payloadType, payload=msg.SerializeToString())
        if client_id:
            wrapper.clientMsgId = client_id
        data = wrapper.SerializeToString()
        self.writer.write(struct.pack(">I", len(data)) + data)
        await self.writer.drain()

    async def request(self, msg, timeout=30):
        self.msg_id += 1
        cid = f"m{self.msg_id}"
        fut = asyncio.get_running_loop().create_future()
        self.pending[cid] = fut
        await self._write(msg, cid)
        try:
            return await asyncio.wait_for(fut, timeout)
        finally:
            self.pending.pop(cid, None)

    async def _read_loop(self):
        try:
            while True:
                header = await self.reader.readexactly(4)
                size = struct.unpack(">I", header)[0]
                data = await self.reader.readexactly(size)
                wrapper = CM.ProtoMessage()
                wrapper.ParseFromString(data)
                cls = _CLASSES.get(wrapper.payloadType)
                if cls is None:
                    continue
                msg = cls()
                msg.ParseFromString(wrapper.payload)
                cid = wrapper.clientMsgId if wrapper.HasField("clientMsgId") else None
                if cid and cid in self.pending:
                    fut = self.pending[cid]
                    if not fut.done():
                        if isinstance(msg, (M.ProtoOAErrorRes, CM.ProtoErrorRes)):
                            fut.set_exception(OpenApiError(f"{msg.errorCode}: {msg.description}"))
                        elif isinstance(msg, M.ProtoOAOrderErrorEvent):
                            fut.set_exception(OpenApiError(f"{msg.errorCode}: {msg.description}"))
                        else:
                            fut.set_result(msg)
                    # ademas de responder, los eventos de ejecucion se procesan como eventos
                    if not isinstance(msg, (M.ProtoOAExecutionEvent, M.ProtoOAOrderErrorEvent)):
                        continue
                if wrapper.payloadType == HEARTBEAT:
                    continue
                for h in self.handlers:
                    try:
                        h(msg)
                    except Exception:  # noqa: BLE001
                        log.exception("error en handler de evento")
        except (asyncio.IncompleteReadError, ConnectionError, OSError) as exc:
            log.warning("conexion cTrader cerrada: %s", exc)
        finally:
            self.connected.clear()
            for fut in self.pending.values():
                if not fut.done():
                    fut.set_exception(OpenApiError("conexion cerrada"))
            for h in self.handlers:
                try:
                    h(None)
                except Exception:  # noqa: BLE001
                    pass


class CTraderTerminal(BaseTerminal):
    """Terminal real: cTrader Open API."""
    is_tester = False

    def __init__(self, symbol, client_id, client_secret, tokens, account_id=None, environment="demo",
                 history_bars=9000, on_tokens=None, **kw):
        super().__init__(symbol, **kw)
        self.client_id = client_id
        self.client_secret = client_secret
        self.tokens = tokens                     # dict(access_token, refresh_token, expires_at)
        self.account_id = int(account_id) if account_id else None
        self.environment = environment
        self.history_bars = history_bars
        self.on_tokens = on_tokens
        self.loop = None
        self.client = None
        self.symbol_id = None
        self.symbol_info = None
        self.lot_size = 10000000                 # en centavos de unidades (1 lote = 100k unidades)
        self.money_digits = 2
        self.balance = 0.0
        self.deposit_ccy = ""
        self.base_ccy = ""
        self.quote_ccy = ""
        self.quote_to_deposit = 1.0
        self.is_live_account = False
        self.trader_login = 0
        self._positions = []
        self._pos_lock = threading.RLock()
        self.ready = threading.Event()
        self.tick_queue = None                   # lo asigna el runner
        self.last_spot_monotonic = 0.0
        self.broker_name = ""
        self.period_name = TF_TO_PERIOD[self.base_tf]

    # ------------------------------------------------------------- arranque (en el loop)
    async def start(self):
        self.loop = asyncio.get_running_loop()
        host = HOSTS[self.environment]
        self.client = OpenApiClient(host)
        self.client.handlers.append(self._on_event)
        await self.client.connect()
        await self.client.request(M.ProtoOAApplicationAuthReq(clientId=self.client_id, clientSecret=self.client_secret))
        await self._ensure_token()
        if not self.account_id:
            res = await self.client.request(M.ProtoOAGetAccountListByAccessTokenReq(accessToken=self.tokens["access_token"]))
            accounts = [a for a in res.ctidTraderAccount if (a.isLive == (self.environment == "live"))]
            if not accounts:
                raise OpenApiError(f"El token no tiene cuentas {self.environment}")
            self.account_id = accounts[0].ctidTraderAccountId
        await self.client.request(M.ProtoOAAccountAuthReq(ctidTraderAccountId=self.account_id,
                                                          accessToken=self.tokens["access_token"]))
        await self._load_trader()
        await self._load_symbol()
        await self._load_history()
        await self._reconcile()
        await self.client.request(M.ProtoOASubscribeSpotsReq(ctidTraderAccountId=self.account_id,
                                                             symbolId=[self.symbol_id], subscribeToSpotTimestamp=True))
        await self.client.request(M.ProtoOASubscribeLiveTrendbarReq(ctidTraderAccountId=self.account_id,
                                                                    symbolId=self.symbol_id,
                                                                    period=MM.ProtoOATrendbarPeriod.Value(self.period_name)))
        self.ready.set()
        log.info("cTrader listo: cuenta %s (%s) %s, saldo %.2f %s", self.trader_login, self.environment,
                 self.symbol, self.balance, self.deposit_ccy)

    async def _ensure_token(self):
        exp = self.tokens.get("expires_at") or 0
        if exp and exp - time.time() < 3 * 86400 and self.tokens.get("refresh_token"):
            res = await self.client.request(M.ProtoOARefreshTokenReq(refreshToken=self.tokens["refresh_token"]))
            self.tokens = {"access_token": res.accessToken, "refresh_token": res.refreshToken,
                           "expires_at": time.time() + res.expiresIn}
            if self.on_tokens:
                self.on_tokens(self.tokens)
            log.info("token de cTrader renovado")

    async def _load_trader(self):
        res = await self.client.request(M.ProtoOATraderReq(ctidTraderAccountId=self.account_id))
        tr = res.trader
        self.money_digits = tr.moneyDigits or 2
        self.balance = tr.balance / 10 ** self.money_digits
        self.trader_login = tr.traderLogin
        self.broker_name = tr.brokerName
        self.is_live_account = self.environment == "live"
        assets = await self.client.request(M.ProtoOAAssetListReq(ctidTraderAccountId=self.account_id))
        self._assets = {a.assetId: a.name for a in assets.asset}
        self.deposit_ccy = self._assets.get(tr.depositAssetId, "")

    async def _load_symbol(self):
        res = await self.client.request(M.ProtoOASymbolsListReq(ctidTraderAccountId=self.account_id))
        wanted = self.symbol.upper().replace("/", "")
        light = next((s for s in res.symbol if s.symbolName.upper().replace("/", "") == wanted), None)
        if light is None:
            raise OpenApiError(f"Simbolo {self.symbol} no existe en esta cuenta")
        self.symbol_id = light.symbolId
        self.base_ccy = self._assets.get(light.baseAssetId, "")
        self.quote_ccy = self._assets.get(light.quoteAssetId, "")
        full = await self.client.request(M.ProtoOASymbolByIdReq(ctidTraderAccountId=self.account_id,
                                                                symbolId=[self.symbol_id]))
        s = full.symbol[0]
        self.symbol_info = s
        self.lot_size = s.lotSize or 10000000
        digits = s.digits
        point = 10 ** -digits
        units_per_lot = self.lot_size / 100.0
        self._specs = {
            "point": point, "digits": digits, "tick_size": point,
            "tick_value": units_per_lot * point * self._conversion(),
            "volume_min": s.minVolume / self.lot_size, "volume_max": s.maxVolume / self.lot_size,
            "volume_step": s.stepVolume / self.lot_size, "stops_level": 0,
        }
        mql._Digits = digits

    def _conversion(self, price=None):
        """Factor moneda cotizada -> moneda de la cuenta."""
        if self.quote_ccy and self.quote_ccy == self.deposit_ccy:
            return 1.0
        if self.base_ccy and self.base_ccy == self.deposit_ccy:
            px = price or self._bid
            return 1.0 / px if px else 1.0
        return self.quote_to_deposit

    async def _trendbars(self, frm_ms, to_ms):
        # cTrader limita las peticiones de historial (~5 por segundo): pausa y reintento con espera creciente
        for attempt in range(8):
            try:
                res = await self.client.request(M.ProtoOAGetTrendbarsReq(
                    ctidTraderAccountId=self.account_id, fromTimestamp=int(frm_ms), toTimestamp=int(to_ms),
                    period=MM.ProtoOATrendbarPeriod.Value(self.period_name), symbolId=self.symbol_id), timeout=60)
                break
            except OpenApiError as exc:
                if "rate limit" not in str(exc).lower() or attempt == 7:
                    raise
                await asyncio.sleep(1.5 * (attempt + 1))
        await asyncio.sleep(0.4)
        out = []
        for b in res.trendbar:
            low = b.low
            t = b.utcTimestampInMinutes * 60
            out.append((t, (low + b.deltaOpen) / PRICE_SCALE, (low + b.deltaHigh) / PRICE_SCALE,
                        low / PRICE_SCALE, (low + b.deltaClose) / PRICE_SCALE, int(b.volume)))
        return out

    async def _load_history(self):
        now_ms = int(time.time() * 1000)
        # trozos de ~3000 velas por peticion
        chunk = int(max(1, mql.TF_SECONDS[self.base_tf] * 3000 / 86400) * 86400 * 1000)
        bars = {}
        to_ms = now_ms
        while len(bars) < self.history_bars:
            got = await self._trendbars(to_ms - chunk, to_ms)
            for b in got:
                bars[b[0]] = b
            to_ms -= chunk
            if not got and to_ms < now_ms - 5 * 365 * 86400 * 1000:
                break
        for t in sorted(bars):
            _, o, h, l, c, v = bars[t]
            self.add_base_bar(utc_to_server(t, self.server_time_mode), o, h, l, c, v)
        if bars:
            last = bars[max(bars)]
            self._bid = last[4]
            self._ask = last[4]
        log.info("historial cargado: %d velas %s", len(bars), self.period_name)

    async def _reconcile(self):
        res = await self.client.request(M.ProtoOAReconcileReq(ctidTraderAccountId=self.account_id))
        with self._pos_lock:
            self._positions = [self._to_position(p) for p in res.position if p.tradeData.symbolId == self.symbol_id]

    def _to_position(self, p):
        td = p.tradeData
        magic = 0
        if td.label.startswith("CAVB:"):
            try:
                magic = int(td.label[5:])
            except ValueError:
                magic = 0
        open_utc = td.openTimestamp // 1000
        md = p.moneyDigits or self.money_digits
        return Position(ticket=p.positionId, symbol=self.symbol,
                        type=mql.POSITION_TYPE_BUY if td.tradeSide == MM.ProtoOATradeSide.Value("BUY") else mql.POSITION_TYPE_SELL,
                        volume=td.volume / self.lot_size, price_open=p.price, sl=p.stopLoss if p.HasField("stopLoss") else 0.0,
                        tp=p.takeProfit if p.HasField("takeProfit") else 0.0,
                        time=utc_to_server(open_utc, self.server_time_mode),
                        time_msc=utc_to_server(open_utc, self.server_time_mode) * 1000 + td.openTimestamp % 1000,
                        magic=magic, comment=td.comment, swap=p.swap / 10 ** md, commission=p.commission / 10 ** md)

    # ------------------------------------------------------------- eventos
    def _on_event(self, msg):
        if msg is None:
            self.emit("disconnected")
            return
        if isinstance(msg, M.ProtoOASpotEvent):
            if msg.symbolId != self.symbol_id:
                return
            if msg.HasField("bid"):
                self._bid = msg.bid / PRICE_SCALE
            if msg.HasField("ask"):
                self._ask = msg.ask / PRICE_SCALE
            ts = (msg.timestamp // 1000) if msg.HasField("timestamp") else int(time.time())
            self._now = utc_to_server(ts, self.server_time_mode)
            base = self._bars[self.base_tf]
            last_before = base.time[-1] if base.time else 0
            for b in msg.trendbar:
                if b.period == MM.ProtoOATrendbarPeriod.Value(self.period_name):
                    low = b.low
                    t = utc_to_server(b.utcTimestampInMinutes * 60, self.server_time_mode)
                    self.add_base_bar(t, (low + b.deltaOpen) / PRICE_SCALE, (low + b.deltaHigh) / PRICE_SCALE,
                                      low / PRICE_SCALE, self._bid or (low + b.deltaClose) / PRICE_SCALE, int(b.volume))
            self.last_spot_monotonic = time.monotonic()
            if self.tick_queue is not None and base.time and base.time[-1] != last_before and last_before:
                self.tick_queue.put(("newbar", base.time[-1]))
            if self.tick_queue is not None and self._bid > 0 and self._ask > 0:
                self.tick_queue.put(("tick", None))
        elif isinstance(msg, M.ProtoOAExecutionEvent):
            self._on_execution(msg)
        elif isinstance(msg, M.ProtoOATraderUpdatedEvent):
            self.balance = msg.trader.balance / 10 ** (msg.trader.moneyDigits or self.money_digits)
        elif isinstance(msg, (M.ProtoOAAccountsTokenInvalidatedEvent, M.ProtoOAClientDisconnectEvent,
                              M.ProtoOAAccountDisconnectEvent)):
            log.warning("cTrader: %s", type(msg).__name__)
            self.emit("disconnected")

    def _on_execution(self, ev):
        etype = MM.ProtoOAExecutionType.Name(ev.executionType)
        if ev.HasField("position") and ev.position.tradeData.symbolId == self.symbol_id:
            pos = self._to_position(ev.position)
            with self._pos_lock:
                self._positions = [p for p in self._positions if p.ticket != pos.ticket]
                if MM.ProtoOAPositionStatus.Name(ev.position.positionStatus) == "POSITION_STATUS_OPEN":
                    self._positions.append(pos)
        if ev.HasField("deal") and etype in ("ORDER_FILLED", "ORDER_PARTIAL_FILL"):
            d = ev.deal
            md = d.moneyDigits or self.money_digits
            info = {"magic": self._magic_of(ev), "symbol": self.symbol, "position_id": d.positionId,
                    "commission": d.commission / 10 ** md, "fee": 0.0,
                    "entry": mql.DEAL_ENTRY_OUT if d.HasField("closePositionDetail") else mql.DEAL_ENTRY_IN,
                    "price": d.executionPrice, "volume": d.filledVolume / self.lot_size,
                    "side": MM.ProtoOATradeSide.Name(d.tradeSide), "time": d.executionTimestamp // 1000}
            if d.HasField("closePositionDetail"):
                cpd = d.closePositionDetail
                cmd = cpd.moneyDigits or md
                info["profit"] = cpd.grossProfit / 10 ** cmd
                info["swap"] = cpd.swap / 10 ** cmd
                info["balance"] = cpd.balance / 10 ** cmd
                info["entry_price"] = cpd.entryPrice
                self.balance = info["balance"]
                if cpd.HasField("quoteToDepositConversionRate") and cpd.quoteToDepositConversionRate > 0:
                    self.quote_to_deposit = cpd.quoteToDepositConversionRate
            self._deals[d.dealId] = info
            if self.tick_queue is not None:
                self.tick_queue.put(("deal", d.dealId))
            still_open = any(p.ticket == d.positionId for p in self.positions())
            self.emit("deal", deal_id=d.dealId, deal=info, position_id=d.positionId, position_open=still_open,
                      position=next((p for p in self.positions() if p.ticket == d.positionId), None))

    def _magic_of(self, ev):
        label = ev.position.tradeData.label if ev.HasField("position") else ""
        if label.startswith("CAVB:"):
            try:
                return int(label[5:])
            except ValueError:
                return 0
        return 0

    def refresh_recent(self):
        """Al abrir vela nueva: trae del servidor las ultimas velas cerradas con su OHLC y volumen finales."""
        now_ms = int(time.time() * 1000)
        try:
            bars = self._call(self._trendbars(now_ms - 4 * 3600 * 1000, now_ms), timeout=30)
        except Exception as exc:  # noqa: BLE001
            log.warning("no se pudieron reconciliar velas recientes: %s", exc)
            return
        for t, o, h, l, c, v in bars:
            self.add_base_bar(utc_to_server(t, self.server_time_mode), o, h, l, c, v)

    # ------------------------------------------------------------- interfaz del terminal (hilo del EA)
    def positions(self):
        with self._pos_lock:
            return list(self._positions)

    def account(self, prop):
        if prop == "balance":
            return self.balance
        if prop == "equity":
            return self.balance + sum(self._floating(p) for p in self.positions())
        if prop == "login":
            return self.trader_login
        if prop == "trade_mode":
            return mql.ACCOUNT_TRADE_MODE_REAL if self.is_live_account else mql.ACCOUNT_TRADE_MODE_DEMO
        if prop == "margin_mode":
            return mql.ACCOUNT_MARGIN_MODE_RETAIL_HEDGING
        return 0

    def _floating(self, p):
        price = self._bid if p.type == mql.POSITION_TYPE_BUY else self._ask
        return self.calc_profit(p.type, p.volume, p.price_open, price) + p.swap - p.commission

    def calc_profit(self, order_type, volume, price_open, price_close):
        units = volume * self.lot_size / 100.0
        sign = 1.0 if order_type == mql.ORDER_TYPE_BUY else -1.0
        return sign * (price_close - price_open) * units * self._conversion(price_close)

    def _call(self, coro, timeout=40):
        fut = asyncio.run_coroutine_threadsafe(coro, self.loop)
        return fut.result(timeout)

    def market_order(self, order_type, volume, sl, tp, comment, magic):
        side = MM.ProtoOATradeSide.Value("BUY" if order_type == mql.ORDER_TYPE_BUY else "SELL")
        units = int(round(volume * self.lot_size))
        ref_price = self._ask if order_type == mql.ORDER_TYPE_BUY else self._bid
        req = M.ProtoOANewOrderReq(ctidTraderAccountId=self.account_id, symbolId=self.symbol_id,
                                   orderType=MM.ProtoOAOrderType.Value("MARKET"), tradeSide=side, volume=units,
                                   comment=comment[:100], label=f"CAVB:{magic}")
        # En ordenes a mercado cTrader solo acepta SL/TP relativos (en 1/100000 de precio).
        if sl > 0:
            req.relativeStopLoss = int(round(abs(ref_price - sl) * PRICE_SCALE))
        if tp > 0:
            req.relativeTakeProfit = int(round(abs(tp - ref_price) * PRICE_SCALE))
        try:
            ev = self._call(self._send_order(req))
        except Exception as exc:  # noqa: BLE001
            log.error("orden rechazada: %s", exc)
            return OrderResult(False, 0.0, 10006, str(exc))
        pos = ev.position
        fill = ev.deal.executionPrice if ev.HasField("deal") else pos.price
        # Fijar el SL/TP exacto que calculo el modelo (absoluto)
        try:
            if sl > 0 or tp > 0:
                self._call(self._amend(pos.positionId, sl, tp))
                self.emit("modify", ticket=pos.positionId, sl=sl, tp=tp)
        except Exception as exc:  # noqa: BLE001
            log.warning("no se pudo ajustar SL/TP exacto: %s", exc)
        with self._pos_lock:
            if not any(p.ticket == pos.positionId for p in self._positions):
                self._positions.append(self._to_position(pos))
        return OrderResult(True, fill, 10009, "done", pos.positionId)

    async def _send_order(self, req):
        """Espera hasta ORDER_FILLED para esta orden."""
        fut = self.loop.create_future()

        def watcher(msg):
            if isinstance(msg, M.ProtoOAExecutionEvent) and not fut.done():
                et = MM.ProtoOAExecutionType.Name(msg.executionType)
                if et == "ORDER_FILLED" and msg.HasField("order") and msg.order.tradeData.label == req.label:
                    fut.set_result(msg)
                elif et == "ORDER_REJECTED":
                    fut.set_exception(OpenApiError(f"rechazada: {msg.errorCode}"))
            elif isinstance(msg, M.ProtoOAOrderErrorEvent) and not fut.done():
                fut.set_exception(OpenApiError(f"{msg.errorCode}: {msg.description}"))

        self.client.handlers.append(watcher)
        try:
            first = await self.client.request(req)
            if isinstance(first, M.ProtoOAExecutionEvent) and MM.ProtoOAExecutionType.Name(first.executionType) == "ORDER_FILLED":
                return first
            return await asyncio.wait_for(fut, 30)
        finally:
            self.client.handlers.remove(watcher)

    async def _amend(self, position_id, sl, tp):
        req = M.ProtoOAAmendPositionSLTPReq(ctidTraderAccountId=self.account_id, positionId=position_id)
        if sl > 0:
            req.stopLoss = sl
        if tp > 0:
            req.takeProfit = tp
        return await self.client.request(req)

    def modify_position(self, ticket, sl, tp):
        try:
            self._call(self._amend(ticket, sl, tp))
        except Exception as exc:  # noqa: BLE001
            log.warning("modificar %s fallo: %s", ticket, exc)
            return OrderResult(False, 0.0, 10006, str(exc))
        with self._pos_lock:
            for p in self._positions:
                if p.ticket == ticket:
                    p.sl, p.tp = sl, tp
        self.emit("modify", ticket=ticket, sl=sl, tp=tp)
        return OrderResult(True, 0.0, 10009, "done", ticket)

    def close_position(self, ticket, volume=None):
        pos = next((p for p in self.positions() if p.ticket == ticket), None)
        if pos is None:
            return OrderResult(False, 0.0, 10036, "position not found")
        vol = pos.volume if volume is None else volume
        req = M.ProtoOAClosePositionReq(ctidTraderAccountId=self.account_id, positionId=ticket,
                                        volume=int(round(vol * self.lot_size)))
        try:
            self._call(self.client.request(req))
        except Exception as exc:  # noqa: BLE001
            log.warning("cerrar %s fallo: %s", ticket, exc)
            return OrderResult(False, 0.0, 10006, str(exc))
        px = self._bid if pos.type == mql.POSITION_TYPE_BUY else self._ask
        return OrderResult(True, px, 10009, "done", ticket)

    def close_all(self, magic):
        for p in self.positions():
            if p.magic == magic:
                self.close_position(p.ticket)
