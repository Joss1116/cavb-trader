"""Proceso principal del bot: conecta cTrader, corre el EA traducido 24/7 y registra todo en Postgres.

Variables de entorno principales (ver .env.example):
  CAVB_PRESET, SYMBOL, CTRADER_ENV (demo|live), CTRADER_CLIENT_ID, CTRADER_CLIENT_SECRET,
  CTRADER_ACCESS_TOKEN / CTRADER_REFRESH_TOKEN (o conectar desde el dashboard), CTRADER_ACCOUNT_ID,
  DATABASE_URL, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, SERVER_TIME_MODE, ALLOW_LIVE.
"""
import asyncio
import glob
import hashlib
import json
import logging
import os
import queue
import sys
import threading
import time
from datetime import datetime, timezone
from types import SimpleNamespace

from . import engine, logger, mql
from .alerts import Telegram
from .config import C, PRESET_DIR
from .ctrader import CTraderTerminal
from .store import Store, database_url

log = logging.getLogger("cavb.main")


def model_version():
    h = hashlib.sha1()
    here = os.path.dirname(__file__)
    for path in sorted(glob.glob(os.path.join(here, "gen", "*.py"))) + [os.path.join(here, "mql.py")]:
        with open(path, "rb") as fh:
            h.update(fh.read())
    h.update(json.dumps(C.as_dict(), sort_keys=True, default=str).encode())
    commit = os.environ.get("GIT_COMMIT", "")[:7]
    return h.hexdigest()[:8] + (f"-{commit}" if commit else "")


def history_bars_for(tf):
    """Velas base necesarias para calentar la EMA200 de H4 (~260 velas H4) con margen."""
    sec = mql.TF_SECONDS.get(tf, 1800)
    return int(min(60000, max(9000, 260 * 14400 / sec * 1.6)))


def parse_kv(detail):
    out = {}
    for part in detail.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


class Sink:
    """Sink del logger del EA: guarda en DB y captura las decisiones de entrada."""

    def __init__(self, store, bot):
        self.store = store
        self.bot = bot
        self._last = {}

    THROTTLED = {"RISK_GUARDIAN_LOCKED": 600, "DATA_INVALID": 300, "LIVE_EXECUTION_BLOCKED": 600}

    def event(self, level, name, detail):
        window = self.THROTTLED.get(name)
        if window:
            key = (name, detail)
            last = self._last.get(key, 0)
            if time.monotonic() - last < window:
                return
            self._last[key] = time.monotonic()
        self.store.event(level, name, detail)
        if name == "ENTRY_DECISION":
            self.bot.pending_decision = parse_kv(detail)
        elif name == "LIVE_DEMO_ORDER_SENT" and self.bot.last_opened:
            kv = parse_kv(detail)
            self.store.write("UPDATE trades SET requested_price=%s, slippage_r=%s WHERE position_id=%s",
                             (float(kv.get("requested_price", 0) or 0), float(kv.get("slippage_r", 0) or 0),
                              self.bot.last_opened))
        elif name in ("RISK_GUARDIAN_LOCKED",):
            self.bot.lock_reason = detail
        elif level == "ERROR":
            self.bot.tg.send(f"⚠️ {name}: {detail[:300]}")

    def signal(self, row):
        self.store.signal(row)

    def paper_trade(self, row):
        self.store.paper_trade(row)

    def regime(self, row):
        # se llama una vez por vela evaluada por el modelo
        self.bot.regime = row.get("label")
        self.bot.last_eval_bar = mql.TimeToString(row.get("time", 0))
        self.bot.evals += 1


class Bot:
    def __init__(self):
        self.env = os.environ.get("CTRADER_ENV", "demo").lower()
        self.symbol = os.environ.get("SYMBOL", "EURUSD")
        self.preset = os.environ.get("CAVB_PRESET", "CAVB_L175_DEMO_ACTIVE")
        self.pending_decision = None
        self.last_opened = None
        self.lock_reason = ""
        self.regime = ""
        self.last_eval_bar = ""
        self.evals = 0
        self.disconnected = threading.Event()
        self.last_lock_alert = ""
        self.summary_day = None

    def run(self):
        logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                            format="%(asctime)s %(levelname)s %(name)s: %(message)s")
        C.load(self.preset)
        allow_live = os.environ.get("ALLOW_LIVE", "").lower() == "yes"
        if self.env == "live" and not allow_live:
            log.error("CTRADER_ENV=live sin ALLOW_LIVE=yes: me niego a operar dinero real.")
            sys.exit(3)
        if not allow_live:
            C.Demo_Only_Execution = True        # doble candado: el EA bloquea cuentas reales
        if os.environ.get("CAVB_EnableTrading") is None and os.environ.get("TRADING_ENABLED", "true").lower() == "false":
            C.EnableTrading = False
        self.version = model_version()
        self.tg = Telegram(os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID"),
                           prefix=f"CAVB {self.env.upper()}")
        self.store = Store(database_url(), self.version, C.preset_name, self.env)
        logger.set_sink(Sink(self.store, self))

        tokens, acc = self.store.load_tokens()
        if not tokens and os.environ.get("CTRADER_ACCESS_TOKEN"):
            tokens = {"access_token": os.environ["CTRADER_ACCESS_TOKEN"],
                      "refresh_token": os.environ.get("CTRADER_REFRESH_TOKEN", ""),
                      "expires_at": float(os.environ.get("CTRADER_TOKEN_EXPIRES_AT", "0") or 0)}
            self.store.save_tokens(tokens)
        if not tokens or not os.environ.get("CTRADER_CLIENT_ID"):
            self.store.status(state="SIN_CREDENCIALES", preset=C.preset_name, model_version=self.version,
                              environment=self.env, symbol=self.symbol)
            log.error("Faltan credenciales de cTrader (client id/secret y token). Conecta la cuenta desde el dashboard.")
            time.sleep(60)
            sys.exit(4)

        self.term = CTraderTerminal(
            self.symbol, os.environ["CTRADER_CLIENT_ID"], os.environ["CTRADER_CLIENT_SECRET"], tokens,
            account_id=os.environ.get("CTRADER_ACCOUNT_ID") or acc, environment=self.env,
            server_time_mode=os.environ.get("SERVER_TIME_MODE", "ny_close"), state_dir=os.environ.get("STATE_DIR", "/data"),
            on_tokens=self.store.save_tokens, base_tf=int(C.Trigger_Timeframe),
            history_bars=history_bars_for(int(C.Trigger_Timeframe)),
            max_bars=history_bars_for(int(C.Trigger_Timeframe)) + 3000)
        self.term.listeners.append(self.on_terminal_event)
        self.q = queue.Queue()
        self.term.tick_queue = self.q

        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self._run_loop, daemon=True, name="ctrader").start()
        if not self.term.ready.wait(240):
            log.error("cTrader no quedo listo en 4 minutos")
            self.tg.send("❌ No pude conectar con cTrader. Reintento en 1 minuto.")
            time.sleep(60)
            sys.exit(5)

        self.expert = engine.create_expert(self.term)
        rc = self.expert.OnInit()
        if rc != mql.INIT_SUCCEEDED:
            log.error("OnInit devolvio %s", rc)
            sys.exit(6)
        self.tg.send(f"✅ Bot iniciado. {self.symbol} {C.preset_name} v{self.version}. "
                     f"Cuenta {self.term.trader_login} ({self.term.broker_name}), saldo "
                     f"{self.term.balance:.2f} {self.term.deposit_ccy}. Trading {'ACTIVO' if C.EnableTrading else 'APAGADO'}.")
        self.main_loop()

    def _run_loop(self):
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self.term.start())
        except Exception as exc:  # noqa: BLE001
            log.exception("fallo al conectar cTrader: %s", exc)
            self.disconnected.set()
            return
        self.loop.run_forever()

    # ------------------------------------------------------------- eventos del terminal (hilo asyncio)
    def on_terminal_event(self, kind, data):
        if kind == "disconnected":
            self.disconnected.set()
            return
        if kind == "modify":
            self.store.trade_update_sltp(data["ticket"], data["sl"], data["tp"])
            return
        if kind != "deal":
            return
        info = data["deal"]
        if info.get("magic") != int(C.MagicNumber):
            return
        pid = data["position_id"]
        ts = info.get("time") or time.time()
        if info["entry"] == mql.DEAL_ENTRY_IN:
            pos = data.get("position")
            d = self.pending_decision or {}
            self.pending_decision = None
            self.last_opened = pid
            side = "BUY" if info["side"] == "BUY" else "SELL"
            self.store.trade_open(pid, self.symbol, side, info["volume"], info["price"], ts,
                                  pos.sl if pos else 0.0, pos.tp if pos else 0.0, pos.comment if pos else "", d)
            if info.get("commission"):
                self.store.add_commission(pid, info["commission"])
            self.tg.send(f"🟢 {('COMPRA' if side == 'BUY' else 'VENTA')} {self.symbol} {info['volume']:.2f} lotes @ "
                         f"{info['price']:.5f} | {d.get('model', '?')} H{d.get('hour', '?')} "
                         f"riesgo {float(d.get('risk_money', 0) or 0):.2f} ({float(d.get('risk_percent', 0) or 0):.2f}%)")
        else:
            net = info.get("profit", 0.0) - info.get("commission", 0.0) + info.get("swap", 0.0)
            self.store.trade_close(pid, info["price"], ts, info.get("profit", 0.0), info.get("commission", 0.0),
                                   info.get("swap", 0.0), not data.get("position_open"))
            icon = "✅" if net >= 0 else "🔴"
            self.tg.send(f"{icon} Cierre {self.symbol} #{pid} @ {info['price']:.5f}: {net:+.2f} "
                         f"{self.term.deposit_ccy}. Saldo {info.get('balance', self.term.balance):.2f}")

    # ------------------------------------------------------------- bucle del EA (hilo principal)
    def main_loop(self):
        next_status = next_equity = next_control = next_timer = 0.0
        paused = False
        while True:
            if self.disconnected.is_set():
                self.tg.send("⚠️ Conexion con cTrader perdida. Reiniciando el bot...")
                self.store.status(state="RECONECTANDO", preset=C.preset_name, model_version=self.version,
                                  environment=self.env, symbol=self.symbol)
                time.sleep(3)
                os._exit(2)
            try:
                kind, payload = self.q.get(timeout=1.0)
            except queue.Empty:
                kind, payload = None, None
            try:
                if kind == "newbar":
                    self.term.refresh_recent()
                elif kind == "deal":
                    trans = SimpleNamespace(type=mql.TRADE_TRANSACTION_DEAL_ADD, deal=payload)
                    self.expert.OnTradeTransaction(trans, None, None)
                elif kind == "tick":
                    # si se acumularon ticks, procesar solo el ultimo (sin saltar velas nuevas ni deals)
                    if self.q.qsize() and self._next_is_tick():
                        continue
                    if not paused:
                        self.expert.OnTick()
            except Exception:  # noqa: BLE001
                log.exception("error en el EA")
                self.store.event("ERROR", "BOT_EXCEPTION", repr(sys.exc_info()[1])[:500])

            now = time.monotonic()
            if now >= next_control:
                next_control = now + 5
                try:
                    paused_db, close_all = self.store.control()
                except Exception:  # noqa: BLE001
                    paused_db, close_all = paused, False
                if paused_db != paused:
                    paused = paused_db
                    self.tg.send("⏸️ Bot en PAUSA (no abre ni gestiona operaciones; los SL/TP siguen en el broker)."
                                 if paused else "▶️ Bot reanudado.")
                if close_all:
                    self.store.ack_close_all()
                    n = len([p for p in self.term.positions() if p.magic == int(C.MagicNumber)])
                    self.term.close_all(int(C.MagicNumber))
                    self.tg.send(f"🛑 Cierre manual de {n} posicion(es) desde el dashboard.")
            if now >= next_timer:
                next_timer = now + 30
                self.expert.OnTimer()
                self.check_feed()
            if now >= next_equity:
                next_equity = now + 60
                self.store.equity(self.term.account("balance"), self.term.account("equity"),
                                  len(self.term.positions()))
                self.daily_summary()
            if now >= next_status:
                next_status = now + 10
                guardian = self.expert.g_risk_guardian
                lock = guardian.LockReason() if guardian.Locked() else ""
                if lock and lock != self.last_lock_alert:
                    self.tg.send(f"🔒 RiskGuardian bloqueo nuevas entradas: {lock}")
                self.last_lock_alert = lock
                bars = self.term.bars(self.term.base_tf)
                self.store.status(
                    state="PAUSADO" if paused else ("BLOQUEADO" if lock else ("OPERANDO" if C.EnableTrading else "OBSERVANDO")),
                    preset=C.preset_name, model_version=self.version, environment=self.env,
                    account=f"{self.term.trader_login}", broker=self.term.broker_name, symbol=self.symbol,
                    bid=self.term._bid, ask=self.term._ask,
                    last_bar=mql.TimeToString(bars.time[-1]) if bars.time else "", lock_reason=lock,
                    extra={"regime": self.regime, "last_eval_bar": self.last_eval_bar, "evals": self.evals,
                           "timeframe": mql.TF_NAMES.get(self.term.base_tf, ""), "daily_dd": guardian.DailyDrawdownPercent(),
                           "equity_dd": guardian.EquityDrawdownPercent(), "deposit_ccy": self.term.deposit_ccy,
                           "server_time": mql.TimeToString(self.term.server_time(), 7),
                           "risk_percent": C.Risk_Percent, "max_daily_loss": C.Max_Daily_Loss_Percent,
                           "max_equity_dd": C.Max_Equity_Drawdown_Percent, "trading_enabled": bool(C.EnableTrading),
                           "spread_points": round((self.term._ask - self.term._bid) / self.term.spec("point"), 1)})

    def _next_is_tick(self):
        with self.q.mutex:
            return bool(self.q.queue) and self.q.queue[0][0] == "tick"

    def check_feed(self):
        now_utc = datetime.now(timezone.utc)
        wd, hour = now_utc.weekday(), now_utc.hour
        market_closed = (wd == 4 and hour >= 21) or wd == 5 or (wd == 6 and hour < 22)
        idle = time.monotonic() - (self.term.last_spot_monotonic or time.monotonic())
        if not market_closed and idle > 600:
            log.warning("sin precios hace %.0fs: reconectando", idle)
            self.disconnected.set()

    def daily_summary(self):
        now = datetime.now(timezone.utc)
        if now.hour != 21 or self.summary_day == now.date():
            return
        self.summary_day = now.date()
        try:
            rows = self.store.query(
                "SELECT count(*), COALESCE(sum(profit - commission + swap),0), "
                "COALESCE(sum(CASE WHEN profit - commission + swap > 0 THEN 1 ELSE 0 END),0) "
                "FROM trades WHERE status='CLOSED' AND exit_time >= date_trunc('day', now())")
            n, pnl, wins = rows[0]
        except Exception:  # noqa: BLE001
            return
        self.tg.send(f"📊 Resumen del dia: {n} cierres, {wins} ganadoras, PnL {pnl:+.2f} {self.term.deposit_ccy}. "
                     f"Equity {self.term.account('equity'):.2f}.")


def main():
    if os.environ.get("BOT_MODE", "model").lower() == "monitor":
        from .monitor import Monitor
        Monitor().run()
    else:
        Bot().run()


if __name__ == "__main__":
    main()
