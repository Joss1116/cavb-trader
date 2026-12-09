"""Modo monitor: no opera. Vigila la cuenta de cTrader donde corre el cBot CAVB.Spotware
(o cualquier otro) y registra en Postgres saldo, equity, posiciones y cierres de TODOS los simbolos,
para que el dashboard muestre como va operando.

Se activa con BOT_MODE=monitor. El boton "Cerrar todo" del dashboard cierra todas las posiciones
de la cuenta. "Pausa" no puede detener al cBot (corre en otro contenedor): solo se registra.
"""
import asyncio
import hashlib
import re
import logging
import os
import sys
import threading
import time

from ctrader_open_api.messages import OpenApiMessages_pb2 as M
from ctrader_open_api.messages import OpenApiModelMessages_pb2 as MM

from .alerts import Telegram
from .ctrader import HOSTS, OpenApiClient, OpenApiError
from .store import Store, database_url

log = logging.getLogger("cavb.monitor")

ALGO_PATH = os.environ.get("CBOT_ALGO", "/app/cbot/CAVB.Spotware.algo")
CBOT_LOG = os.environ.get("CBOT_LOG", "/cbotlogs/cbot.log")
OFFSET_FILE = os.path.join(os.environ.get("STATE_DIR", "/data"), "cbotlog.offset")
MAX_LOG_BYTES = 20 * 1024 * 1024

_NUM = r"[-+]?[\d.,]+"
RE_SIGNAL = re.compile(r"CAVB SIGNAL \| (\S+) \| (\w+) \| (\S+) \| score=(" + _NUM + r") p=(" + _NUM + r")\s*%\s*"
                       r"ev=(" + _NUM + r")R horizon=(\d+)m \| (.*)$")
RE_SIMPLE = re.compile(r"CAVB (BLOCK|OPEN|EXIT|CLOSED|ORDER FAILED|MODIFY FAILED|BLOCKED|exception|analysis failed"
                       r"|Spotware started|\| symbol unavailable)(.*)$")


def _f(x):
    x = x.strip()
    if "," in x and "." not in x:
        x = x.replace(",", ".")
    return float(x.replace(",", ""))


class CBotLog:
    """Lee el log del cBot (lo escribe el contenedor cbot con tee) y lo convierte en senales y eventos."""

    def __init__(self, monitor):
        self.m = monitor
        self.offset = 0
        self.min_score = float(os.environ.get("CBOT_MIN_SCORE", "62"))
        self.min_prob = float(os.environ.get("CBOT_MIN_PROB", "0.58"))
        self.last_signal = ""
        self.signals = 0
        self.locked = False
        self.last_by_symbol = {}
        try:
            with open(OFFSET_FILE) as fh:
                self.offset = int(fh.read().strip() or 0)
        except (OSError, ValueError):
            self.offset = 0

    def poll(self):
        try:
            size = os.path.getsize(CBOT_LOG)
        except OSError:
            return
        if size < self.offset:
            self.offset = 0
        if size == self.offset:
            return
        with open(CBOT_LOG, "rb") as fh:
            fh.seek(self.offset)
            data = fh.read(4 * 1024 * 1024)
        cut = data.rfind(b"\n")
        if cut < 0:
            return
        chunk = data[:cut + 1]
        self.offset += len(chunk)
        for raw in chunk.decode("utf-8", "replace").splitlines():
            try:
                self.handle(raw)
            except Exception:  # noqa: BLE001
                log.exception("no pude interpretar linea del cBot: %s", raw[:200])
        if self.offset > MAX_LOG_BYTES and self.offset >= size:
            try:
                os.truncate(CBOT_LOG, 0)       # tee escribe en modo append: es seguro vaciarlo
                self.offset = 0
            except OSError:
                pass
        try:
            with open(OFFSET_FILE, "w") as fh:
                fh.write(str(self.offset))
        except OSError:
            pass

    def _block_reason(self, score, prob, ev):
        if score < self.min_score:
            return f"score<{self.min_score:g}"
        if prob < self.min_prob:
            return f"prob<{self.min_prob:g}"
        if ev <= 0.05:
            return "ev<=0.05R"
        return "spread vs stop"

    def handle(self, line):
        m = RE_SIGNAL.search(line)
        if m:
            sym, direction, strategy = m.group(1), m.group(2), m.group(3)
            score, prob, ev = _f(m.group(4)), _f(m.group(5)) / 100.0, _f(m.group(6))
            horizon, expl = int(m.group(7)), m.group(8).strip()
            kv = dict(p.split("=", 1) for p in expl.split(";") if "=" in p)
            valid = direction in ("Long", "Short")
            row = {"bar_time": int(time.time()), "valid": valid,
                   "direction": {"Long": "BUY", "Short": "SELL"}.get(direction, "NONE"),
                   "entry_model": strategy, "block_reason": "" if valid else self._block_reason(score, prob, ev),
                   "hour": time.gmtime().tm_hour, "symbol": sym, "score": score, "probability": prob,
                   "ev_r": ev, "horizon_min": horizon, "regime": kv.get("regime", ""), **kv}
            self.m.store.signal(row)
            self.last_by_symbol[sym] = row
            self.signals += 1
            self.last_signal = f"{sym} {time.strftime('%H:%M', time.gmtime())} UTC"
            return
        m = RE_SIMPLE.search(line)
        if not m:
            return
        kind, rest = m.group(1), m.group(2).strip(" |")
        if kind == "BLOCK":
            parts = [p.strip() for p in rest.split("|")]
            sym, reason = parts[0], (parts[1] if len(parts) > 1 else "")
            self.locked = reason == "risk guardian locked"
            # la senal valida de ese simbolo queda marcada con el motivo del bloqueo
            self.m.store.write("UPDATE signals SET block_reason=%s WHERE id=(SELECT id FROM signals "
                               "WHERE data->>'symbol'=%s AND valid ORDER BY id DESC LIMIT 1)", (reason, sym))
            self.m.store.event("INFO", "CBOT_BLOCK", f"symbol={sym};reason={reason}")
            return
        level = "WARN" if kind in ("ORDER FAILED", "MODIFY FAILED", "BLOCKED", "| symbol unavailable") else (
            "ERROR" if kind in ("exception", "analysis failed") else "INFO")
        name = "CBOT_" + kind.strip("| ").upper().replace(" ", "_")
        self.m.store.event(level, name, rest[:500])
        if kind == "OPEN":
            self.locked = False
        if level == "ERROR":
            self.m.tg.send(f"⚠️ cBot {kind}: {rest[:300]}")


def algo_version():
    try:
        with open(ALGO_PATH, "rb") as fh:
            return "cbot-" + hashlib.sha1(fh.read()).hexdigest()[:8]
    except OSError:
        return "cbot-desconocido"


class Monitor:
    def __init__(self):
        self.env = os.environ.get("CTRADER_ENV", "demo").lower()
        self.preset = os.environ.get("CBOT_NAME", "CAVB.Spotware")
        self.version = algo_version()
        self.client = None
        self.account_id = None
        self.money_digits = 2
        self.balance = 0.0
        self.deposit_ccy = ""
        self.login = 0
        self.broker = ""
        self.symbols = {}          # symbolId -> {"name", "lot", "digits"}
        self.names = {}            # symbolId -> name (lista ligera)
        self.positions = {}        # positionId -> dict
        self.unrealized = 0.0
        self.last_event = ""
        self.deals_seen = set()
        self.disconnected = threading.Event()
        self.ready = threading.Event()
        self.reset_ts = 0.0
        self.cblog = None

    # ------------------------------------------------------------------ arranque
    def run(self):
        logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                            format="%(asctime)s %(levelname)s %(name)s: %(message)s")
        if self.env == "live" and os.environ.get("ALLOW_LIVE", "").lower() != "yes":
            log.error("CTRADER_ENV=live sin ALLOW_LIVE=yes: no monitoreo cuentas reales.")
            sys.exit(3)
        self.tg = Telegram(os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID"),
                           prefix=f"CAVB.Spotware {self.env.upper()}")
        self.store = Store(database_url(), self.version, self.preset, self.env)
        self._archive_previous()
        self.tokens, acc = self.store.load_tokens()
        if not self.tokens or not os.environ.get("CTRADER_CLIENT_ID"):
            self.store.status(state="SIN_CREDENCIALES", preset=self.preset, model_version=self.version,
                              environment=self.env, symbol="multi")
            log.error("Faltan credenciales de cTrader. Conecta la cuenta desde el dashboard.")
            time.sleep(60)
            sys.exit(4)
        self.account_id = int(os.environ.get("CTRADER_ACCOUNT_ID") or acc or 0) or None
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self._run_loop, daemon=True, name="ctrader").start()
        if not self.ready.wait(120):
            log.error("cTrader no quedo listo en 2 minutos")
            time.sleep(30)
            sys.exit(5)
        self.tg.send(f"👀 Monitor iniciado para {self.preset} ({self.version}). Cuenta {self.login} "
                     f"({self.broker}), saldo {self.balance:.2f} {self.deposit_ccy}.")
        self.main_loop()

    def _archive_previous(self):
        """Reinicio del dashboard: una vez por etiqueta, copia los datos anteriores al esquema 'archivo'
        y vacia las tablas, para que el dashboard muestre solo este modelo desde ahora. No borra nada."""
        tag = os.environ.get("DASHBOARD_RESET_TAG", "").strip()
        if not tag:
            return
        safe = "".join(ch for ch in tag.lower() if ch.isalnum() or ch == "_")
        self.store.query("CREATE TABLE IF NOT EXISTS resets (tag TEXT PRIMARY KEY, ts TIMESTAMPTZ DEFAULT now())")
        row = self.store.query("SELECT extract(epoch FROM ts) FROM resets WHERE tag=%s", (tag,))
        if row:
            self.reset_ts = float(row[0][0])
            # operaciones anteriores al reinicio ya estan en el archivo: no se vuelven a mostrar
            self.store.query("DELETE FROM trades WHERE entry_time < to_timestamp(%s)", (self.reset_ts,))
            return
        self.store.query("CREATE SCHEMA IF NOT EXISTS archivo")
        for t in ("trades", "equity", "events", "signals", "paper_trades"):
            self.store.query(f"CREATE TABLE IF NOT EXISTS archivo.{t}_{safe} AS SELECT * FROM {t}")
            self.store.query(f"TRUNCATE {t}")
        self.store.query("UPDATE control SET paused=false, close_all=false WHERE id=1")
        self.store.query("INSERT INTO resets (tag) VALUES (%s)", (tag,))
        self.reset_ts = time.time()
        self.store.query("INSERT INTO events (level, name, detail, model_version) VALUES "
                         "('INFO','DASHBOARD_REINICIADO',%s,%s)",
                         (f"Datos anteriores guardados en el esquema archivo (*_{safe})", self.version))
        log.info("dashboard reiniciado: datos anteriores archivados con sufijo %s", safe)

    def _run_loop(self):
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._start())
        except Exception as exc:  # noqa: BLE001
            log.exception("fallo al conectar cTrader: %s", exc)
            self.disconnected.set()
            return
        self.loop.run_forever()

    async def _start(self):
        self.client = OpenApiClient(HOSTS[self.env])
        self.client.handlers.append(self._on_event)
        await self.client.connect()
        await self.client.request(M.ProtoOAApplicationAuthReq(clientId=os.environ["CTRADER_CLIENT_ID"],
                                                              clientSecret=os.environ["CTRADER_CLIENT_SECRET"]))
        exp = self.tokens.get("expires_at") or 0
        if exp and exp - time.time() < 3 * 86400 and self.tokens.get("refresh_token"):
            res = await self.client.request(M.ProtoOARefreshTokenReq(refreshToken=self.tokens["refresh_token"]))
            self.tokens = {"access_token": res.accessToken, "refresh_token": res.refreshToken,
                           "expires_at": time.time() + res.expiresIn}
            self.store.save_tokens(self.tokens)
        if not self.account_id:
            res = await self.client.request(M.ProtoOAGetAccountListByAccessTokenReq(
                accessToken=self.tokens["access_token"]))
            accs = [a for a in res.ctidTraderAccount if a.isLive == (self.env == "live")]
            if not accs:
                raise OpenApiError(f"El token no tiene cuentas {self.env}")
            self.account_id = accs[0].ctidTraderAccountId
        await self.client.request(M.ProtoOAAccountAuthReq(ctidTraderAccountId=self.account_id,
                                                          accessToken=self.tokens["access_token"]))
        tr = (await self.client.request(M.ProtoOATraderReq(ctidTraderAccountId=self.account_id))).trader
        self.money_digits = tr.moneyDigits or 2
        self.balance = tr.balance / 10 ** self.money_digits
        self.login = tr.traderLogin
        self.broker = tr.brokerName
        assets = await self.client.request(M.ProtoOAAssetListReq(ctidTraderAccountId=self.account_id))
        self.deposit_ccy = {a.assetId: a.name for a in assets.asset}.get(tr.depositAssetId, "")
        lst = await self.client.request(M.ProtoOASymbolsListReq(ctidTraderAccountId=self.account_id))
        self.names = {s.symbolId: s.symbolName for s in lst.symbol}
        await self._reconcile(initial=True)
        await self._backfill_deals(days=int(os.environ.get("MONITOR_BACKFILL_DAYS", "7")))
        self.ready.set()
        log.info("monitor listo: cuenta %s %s saldo %.2f %s, %d posiciones abiertas", self.login, self.env,
                 self.balance, self.deposit_ccy, len(self.positions))

    # ------------------------------------------------------------------ utilidades
    async def _symbol(self, sid):
        if sid not in self.symbols:
            res = await self.client.request(M.ProtoOASymbolByIdReq(ctidTraderAccountId=self.account_id,
                                                                   symbolId=[sid]))
            s = res.symbol[0]
            self.symbols[sid] = {"name": self.names.get(sid, str(sid)), "lot": s.lotSize or 10000000,
                                 "digits": s.digits}
            await asyncio.sleep(0.2)
        return self.symbols[sid]

    async def _pos_dict(self, p):
        td = p.tradeData
        sym = await self._symbol(td.symbolId)
        md = p.moneyDigits or self.money_digits
        return {"id": p.positionId, "sid": td.symbolId, "symbol": sym["name"], "side": MM.ProtoOATradeSide.Name(td.tradeSide),
                "volume": td.volume / sym["lot"], "price": p.price, "time": td.openTimestamp / 1000.0,
                "sl": p.stopLoss if p.HasField("stopLoss") else 0.0,
                "tp": p.takeProfit if p.HasField("takeProfit") else 0.0,
                "label": td.label, "comment": td.comment or td.label,
                "swap": p.swap / 10 ** md, "commission": p.commission / 10 ** md}

    def _decision(self, comment, label):
        """El cBot pone en el comentario 'Estrategia|p=0.62|h=45'."""
        d = {"model": label or self.preset}
        if comment and "|" in comment:
            parts = comment.split("|")
            d["model"] = parts[0]
            for part in parts[1:]:
                if part.startswith("p="):
                    d["probability"] = part[2:]
                elif part.startswith("h="):
                    d["horizon_min"] = part[2:]
        return d

    def _open_trade(self, d):
        self.store.trade_open(d["id"], d["symbol"], d["side"], d["volume"], d["price"], d["time"], d["sl"], d["tp"],
                              d["comment"], self._decision(d["comment"], d["label"]))

    async def _reconcile(self, initial=False):
        res = await self.client.request(M.ProtoOAReconcileReq(ctidTraderAccountId=self.account_id))
        current = {}
        for p in res.position:
            d = await self._pos_dict(p)
            current[d["id"]] = d
            old = self.positions.get(d["id"])
            if old is None:
                self._open_trade(d)
            elif (old["sl"], old["tp"]) != (d["sl"], d["tp"]):
                self.store.trade_update_sltp(d["id"], d["sl"], d["tp"])
        if initial:
            # posiciones que el dashboard tiene abiertas pero ya no existen: se completan con sus deals
            rows = self.store.query("SELECT position_id FROM trades WHERE status IN ('OPEN','PARTIAL')")
            gone = [r[0] for r in rows if r[0] not in current]
        else:
            gone = [pid for pid in self.positions if pid not in current]
        self.positions = current
        for pid in gone:
            await self._close_from_deals(pid)

    async def _close_from_deals(self, pid):
        now_ms = int(time.time() * 1000)
        try:
            res = await self.client.request(M.ProtoOADealListByPositionIdReq(
                ctidTraderAccountId=self.account_id, positionId=pid,
                fromTimestamp=max(now_ms - 30 * 86400 * 1000, int(self.reset_ts * 1000)), toTimestamp=now_ms))
        except OpenApiError as exc:
            log.warning("sin deals para %s: %s", pid, exc)
            return
        for d in sorted(res.deal, key=lambda x: x.executionTimestamp):
            await self._record_deal(d, position_open=False)

    async def _backfill_deals(self, days):
        now_ms = int(time.time() * 1000)
        try:
            res = await self.client.request(M.ProtoOADealListReq(
                ctidTraderAccountId=self.account_id,
                fromTimestamp=max(now_ms - days * 86400 * 1000, int(self.reset_ts * 1000)),
                toTimestamp=now_ms, maxRows=1000), timeout=60)
        except OpenApiError as exc:
            log.warning("no se pudo traer el historial de deals: %s", exc)
            return
        known = {r[0] for r in self.store.query("SELECT position_id FROM trades WHERE status='CLOSED'")}
        for d in sorted(res.deal, key=lambda x: x.executionTimestamp):
            if d.positionId in known:
                continue
            await self._record_deal(d, position_open=d.positionId in self.positions)

    async def _record_deal(self, d, position_open):
        if d.dealId in self.deals_seen:
            return
        if MM.ProtoOADealStatus.Name(d.dealStatus) not in ("FILLED", "PARTIALLY_FILLED"):
            return
        self.deals_seen.add(d.dealId)
        sym = await self._symbol(d.symbolId)
        md = d.moneyDigits or self.money_digits
        ts = d.executionTimestamp / 1000.0
        side = MM.ProtoOATradeSide.Name(d.tradeSide)
        vol = d.filledVolume / sym["lot"]
        commission = abs(d.commission) / 10 ** md
        if not d.HasField("closePositionDetail"):
            exists = self.store.query("SELECT 1 FROM trades WHERE position_id=%s", (d.positionId,))
            if not exists:
                self.store.trade_open(d.positionId, sym["name"], side, vol, d.executionPrice, ts, 0.0, 0.0,
                                      self.preset, {"model": self.preset})
            if commission:
                self.store.add_commission(d.positionId, commission)
            return
        cpd = d.closePositionDetail
        cmd = cpd.moneyDigits or md
        profit, swap = cpd.grossProfit / 10 ** cmd, cpd.swap / 10 ** cmd
        exists = self.store.query("SELECT 1 FROM trades WHERE position_id=%s", (d.positionId,))
        if not exists:
            # el cierre llego sin la apertura registrada: se crea la fila con el precio de entrada
            opp = "SELL" if side == "BUY" else "BUY"
            self.store.trade_open(d.positionId, sym["name"], opp, vol, cpd.entryPrice, ts, 0.0, 0.0,
                                  self.preset, {"model": self.preset})
        self.store.trade_close(d.positionId, d.executionPrice, ts, profit, commission, swap, not position_open)
        self.balance = cpd.balance / 10 ** cmd
        return profit - commission + swap, sym["name"]

    # ------------------------------------------------------------------ eventos en vivo
    def _on_event(self, msg):
        if msg is None:
            self.disconnected.set()
            return
        if isinstance(msg, M.ProtoOAExecutionEvent):
            asyncio.ensure_future(self._on_execution(msg))
        elif isinstance(msg, M.ProtoOATraderUpdatedEvent):
            self.balance = msg.trader.balance / 10 ** (msg.trader.moneyDigits or self.money_digits)
        elif isinstance(msg, (M.ProtoOAAccountsTokenInvalidatedEvent, M.ProtoOAClientDisconnectEvent,
                              M.ProtoOAAccountDisconnectEvent)):
            log.warning("cTrader: %s", type(msg).__name__)
            self.disconnected.set()

    async def _on_execution(self, ev):
        etype = MM.ProtoOAExecutionType.Name(ev.executionType)
        pos = None
        if ev.HasField("position"):
            pos = await self._pos_dict(ev.position)
            is_open = MM.ProtoOAPositionStatus.Name(ev.position.positionStatus) == "POSITION_STATUS_OPEN"
            old = self.positions.get(pos["id"])
            if is_open:
                self.positions[pos["id"]] = pos
                if old is None:
                    self._open_trade(pos)
                elif (old["sl"], old["tp"]) != (pos["sl"], pos["tp"]):
                    self.store.trade_update_sltp(pos["id"], pos["sl"], pos["tp"])
            else:
                self.positions.pop(pos["id"], None)
        if ev.HasField("deal") and etype in ("ORDER_FILLED", "ORDER_PARTIAL_FILL"):
            d = ev.deal
            still_open = d.positionId in self.positions
            out = await self._record_deal(d, still_open)
            side = MM.ProtoOATradeSide.Name(d.tradeSide)
            if out:
                net, name = out
                self.tg.send(f"{'✅' if net >= 0 else '🔴'} Cierre {name} #{d.positionId}: {net:+.2f} "
                             f"{self.deposit_ccy}. Saldo {self.balance:.2f}")
                self.store.event("INFO", "CBOT_CLOSE", f"position={d.positionId};symbol={name};net={net:.2f}")
            elif pos:
                self.tg.send(f"🟢 {'COMPRA' if side == 'BUY' else 'VENTA'} {pos['symbol']} {pos['volume']:.2f} lotes "
                             f"@ {d.executionPrice} ({pos['label'] or 'manual'})")
                self.store.event("INFO", "CBOT_OPEN", f"position={d.positionId};symbol={pos['symbol']};side={side};"
                                 f"volume={pos['volume']:.2f};price={d.executionPrice};label={pos['label']}")
        self.last_event = f"{etype} {time.strftime('%H:%M:%S', time.gmtime())}"

    async def _unrealized(self):
        if not self.positions:
            return 0.0
        res = await self.client.request(M.ProtoOAGetPositionUnrealizedPnLReq(ctidTraderAccountId=self.account_id))
        md = res.moneyDigits or self.money_digits
        return sum(p.netUnrealizedPnL for p in res.positionUnrealizedPnL) / 10 ** md

    async def _close_all(self):
        n = 0
        for pid, p in list(self.positions.items()):
            sym = await self._symbol(p["sid"])
            try:
                await self.client.request(M.ProtoOAClosePositionReq(ctidTraderAccountId=self.account_id,
                                                                    positionId=pid,
                                                                    volume=int(round(p["volume"] * sym["lot"]))))
                n += 1
            except OpenApiError as exc:
                log.warning("no se pudo cerrar %s: %s", pid, exc)
        return n

    def _call(self, coro, timeout=40):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)

    # ------------------------------------------------------------------ bucle principal
    def main_loop(self):
        next_status = next_equity = next_control = next_reconcile = 0.0
        self.cblog = CBotLog(self)
        while True:
            if self.disconnected.is_set():
                self.store.status(state="RECONECTANDO", preset=self.preset, model_version=self.version,
                                  environment=self.env, symbol="multi")
                time.sleep(3)
                os._exit(2)
            time.sleep(1)
            now = time.monotonic()
            try:
                self.cblog.poll()
            except Exception:  # noqa: BLE001
                log.exception("error leyendo el log del cBot")
            try:
                if now >= next_control:
                    next_control = now + 5
                    _, close_all = self.store.control()
                    if close_all:
                        self.store.ack_close_all()
                        n = self._call(self._close_all(), timeout=120)
                        self.tg.send(f"🛑 Cierre manual de {n} posicion(es) desde el dashboard.")
                if now >= next_reconcile:
                    next_reconcile = now + 60
                    self._call(self._reconcile())
                if now >= next_equity:
                    next_equity = now + 30
                    self.unrealized = self._call(self._unrealized())
                    self.store.equity(self.balance, self.balance + self.unrealized, len(self.positions))
                if now >= next_status:
                    next_status = now + 10
                    syms = sorted({p["symbol"] for p in self.positions.values()})
                    self.store.status(
                        state="MONITOREANDO CBOT", preset=self.preset, model_version=self.version,
                        environment=self.env, account=f"{self.login}", broker=self.broker,
                        symbol=",".join(syms) or "multi", bid=None, ask=None, last_bar=self.last_event,
                        lock_reason="risk guardian locked (cBot)" if self.cblog.locked else "",
                        extra={"mode": "monitor", "timeframe": "M5/M15/H1/H4", "deposit_ccy": self.deposit_ccy,
                               "open_positions": len(self.positions), "floating": round(self.unrealized, 2),
                               "trading_enabled": os.environ.get("CBOT_ENABLE_EXECUTION", "false") == "true",
                               "last_eval_bar": self.last_event, "regime": "cBot",
                               "last_signal": self.cblog.last_signal, "evals": self.cblog.signals,
                               "risk_locked": self.cblog.locked})
            except Exception:  # noqa: BLE001
                log.exception("error en el monitor")


def main():
    Monitor().run()
