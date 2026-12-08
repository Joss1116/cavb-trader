"""Persistencia en Postgres. Un hilo escritor serializa todas las escrituras."""
import json
import os
import re
import logging
import queue
import threading
import time

import psycopg

log = logging.getLogger("cavb.store")

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  id BIGSERIAL PRIMARY KEY, ts TIMESTAMPTZ NOT NULL DEFAULT now(), level TEXT, name TEXT, detail TEXT,
  model_version TEXT);
CREATE INDEX IF NOT EXISTS events_ts ON events (ts DESC);
CREATE TABLE IF NOT EXISTS signals (
  id BIGSERIAL PRIMARY KEY, ts TIMESTAMPTZ NOT NULL DEFAULT now(), bar_time BIGINT, valid BOOLEAN,
  direction TEXT, entry_model TEXT, block_reason TEXT, hour INT, data JSONB, model_version TEXT);
CREATE INDEX IF NOT EXISTS signals_ts ON signals (ts DESC);
CREATE TABLE IF NOT EXISTS trades (
  position_id BIGINT PRIMARY KEY, symbol TEXT, side TEXT, volume DOUBLE PRECISION,
  entry_price DOUBLE PRECISION, entry_time TIMESTAMPTZ, sl DOUBLE PRECISION, tp DOUBLE PRECISION,
  exit_price DOUBLE PRECISION, exit_time TIMESTAMPTZ, profit DOUBLE PRECISION DEFAULT 0,
  commission DOUBLE PRECISION DEFAULT 0, swap DOUBLE PRECISION DEFAULT 0, risk_money DOUBLE PRECISION,
  r_multiple DOUBLE PRECISION, status TEXT, comment TEXT, entry_model TEXT, hour INT, quality_grade TEXT,
  strength_tier TEXT, decision JSONB, preset TEXT, model_version TEXT, environment TEXT,
  requested_price DOUBLE PRECISION, slippage_r DOUBLE PRECISION, updated_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE IF NOT EXISTS equity (
  ts TIMESTAMPTZ PRIMARY KEY DEFAULT now(), balance DOUBLE PRECISION, equity DOUBLE PRECISION,
  open_positions INT, model_version TEXT);
CREATE TABLE IF NOT EXISTS paper_trades (
  id BIGSERIAL PRIMARY KEY, ts TIMESTAMPTZ NOT NULL DEFAULT now(), entry_model TEXT, direction TEXT,
  result_r DOUBLE PRECISION, exit_reason TEXT, data JSONB, model_version TEXT);
CREATE TABLE IF NOT EXISTS status (
  id INT PRIMARY KEY DEFAULT 1, ts TIMESTAMPTZ, state TEXT, preset TEXT, model_version TEXT, environment TEXT,
  account TEXT, broker TEXT, symbol TEXT, bid DOUBLE PRECISION, ask DOUBLE PRECISION, last_bar TEXT,
  lock_reason TEXT, extra JSONB);
CREATE TABLE IF NOT EXISTS control (
  id INT PRIMARY KEY DEFAULT 1, paused BOOLEAN DEFAULT false, close_all BOOLEAN DEFAULT false,
  updated_at TIMESTAMPTZ DEFAULT now(), updated_by TEXT);
INSERT INTO control (id) VALUES (1) ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS tokens (
  id INT PRIMARY KEY DEFAULT 1, access_token TEXT, refresh_token TEXT, expires_at DOUBLE PRECISION,
  account_id BIGINT, updated_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE IF NOT EXISTS versions (
  model_version TEXT PRIMARY KEY, preset TEXT, first_seen TIMESTAMPTZ DEFAULT now(), notes TEXT);
"""


class Store:
    def __init__(self, dsn, model_version, preset, environment):
        self.dsn = dsn
        self.model_version = model_version
        self.preset = preset
        self.environment = environment
        self.q = queue.Queue(maxsize=20000)
        self.conn = None
        self._connect()
        with self.conn.cursor() as cur:
            cur.execute(SCHEMA)
            cur.execute("INSERT INTO versions (model_version, preset) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                        (model_version, preset))
        self.thread = threading.Thread(target=self._writer, daemon=True, name="db-writer")
        self.thread.start()

    def _connect(self):
        for attempt in range(30):
            try:
                self.conn = psycopg.connect(self.dsn, autocommit=True)
                return
            except psycopg.OperationalError as exc:
                log.warning("Postgres no disponible (%s), reintento...", exc)
                time.sleep(2)
        raise SystemExit("No se pudo conectar a Postgres")

    def query(self, sql, params=()):
        with psycopg.connect(self.dsn, autocommit=True) as c, c.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall() if cur.description else None

    def _writer(self):
        while True:
            sql, params = self.q.get()
            for attempt in range(3):
                try:
                    with self.conn.cursor() as cur:
                        cur.execute(sql, params)
                    break
                except psycopg.Error as exc:
                    log.warning("error escribiendo en DB: %s", exc)
                    try:
                        self.conn.close()
                    except Exception:  # noqa: BLE001
                        pass
                    time.sleep(1)
                    self._connect()

    def write(self, sql, params=()):
        try:
            self.q.put_nowait((sql, params))
        except queue.Full:
            log.error("cola de DB llena, se descarta escritura")

    # ---- sink del logger del EA
    def event(self, level, name, detail):
        self.write("INSERT INTO events (level, name, detail, model_version) VALUES (%s,%s,%s,%s)",
                   (level, name, detail, self.model_version))

    def signal(self, row):
        self.write("INSERT INTO signals (bar_time, valid, direction, entry_model, block_reason, hour, data, model_version)"
                   " VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                   (row["bar_time"], row["valid"], row["direction"], row["entry_model"], row["block_reason"],
                    row["hour"], json.dumps(row), self.model_version))

    def paper_trade(self, row):
        self.write("INSERT INTO paper_trades (entry_model, direction, result_r, exit_reason, data, model_version)"
                   " VALUES (%s,%s,%s,%s,%s,%s)",
                   (row.get("entry_model"), row.get("direction"), row.get("result_r"), row.get("exit_reason"),
                    json.dumps(row, default=str), self.model_version))

    def regime(self, row):
        pass

    # ---- operaciones reales
    def trade_open(self, pid, symbol, side, volume, price, ts, sl, tp, comment, decision):
        d = dict(decision or {})
        if d.get("hour") is None and comment:
            m = re.search(r"H(\d{2})", comment)
            if m:
                d["hour"] = int(m.group(1))
        self.write(
            "INSERT INTO trades (position_id, symbol, side, volume, entry_price, entry_time, sl, tp, status, comment,"
            " entry_model, hour, quality_grade, strength_tier, risk_money, decision, preset, model_version, environment,"
            " requested_price, slippage_r)"
            " VALUES (%s,%s,%s,%s,%s,to_timestamp(%s),%s,%s,'OPEN',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"
            " ON CONFLICT (position_id) DO UPDATE SET volume=EXCLUDED.volume, sl=EXCLUDED.sl, tp=EXCLUDED.tp,"
            " updated_at=now()",
            (pid, symbol, side, volume, price, ts, sl, tp, comment, d.get("model"), _int(d.get("hour")),
             d.get("quality_grade"), d.get("strength_tier"), _float(d.get("risk_money")), json.dumps(d),
             self.preset, self.model_version, self.environment, _float(d.get("requested_price")),
             _float(d.get("slippage_r"))))

    def trade_update_sltp(self, pid, sl, tp):
        self.write("UPDATE trades SET sl=%s, tp=%s, updated_at=now() WHERE position_id=%s", (sl, tp, pid))

    def trade_close(self, pid, price, ts, profit, commission, swap, closed_all):
        self.write(
            "UPDATE trades SET exit_price=%s, exit_time=to_timestamp(%s), profit=COALESCE(profit,0)+%s,"
            " commission=COALESCE(commission,0)+%s, swap=COALESCE(swap,0)+%s,"
            " status=CASE WHEN %s THEN 'CLOSED' ELSE 'PARTIAL' END,"
            " r_multiple=CASE WHEN risk_money>0 THEN (COALESCE(profit,0)+%s-COALESCE(commission,0)-%s+COALESCE(swap,0)+%s)/risk_money END,"
            " updated_at=now() WHERE position_id=%s",
            (price, ts, profit, commission, swap, closed_all, profit, commission, swap, pid))

    def add_commission(self, pid, commission):
        self.write("UPDATE trades SET commission=COALESCE(commission,0)+%s WHERE position_id=%s", (commission, pid))

    def equity(self, balance, equity, open_positions):
        self.write("INSERT INTO equity (ts, balance, equity, open_positions, model_version) VALUES (now(),%s,%s,%s,%s)"
                   " ON CONFLICT DO NOTHING", (balance, equity, open_positions, self.model_version))

    def status(self, **kw):
        extra = kw.pop("extra", {})
        cols = ["state", "preset", "model_version", "environment", "account", "broker", "symbol", "bid", "ask",
                "last_bar", "lock_reason"]
        vals = [kw.get(c) for c in cols]
        self.write(
            "INSERT INTO status (id, ts, " + ",".join(cols) + ", extra) VALUES (1, now(), " + ",".join(["%s"] * len(cols))
            + ", %s) ON CONFLICT (id) DO UPDATE SET ts=now(), " + ",".join(f"{c}=EXCLUDED.{c}" for c in cols)
            + ", extra=EXCLUDED.extra", vals + [json.dumps(extra)])

    def control(self):
        rows = self.query("SELECT paused, close_all FROM control WHERE id=1")
        return rows[0] if rows else (False, False)

    def ack_close_all(self):
        self.query("UPDATE control SET close_all=false, updated_at=now(), updated_by='bot' WHERE id=1")

    def load_tokens(self):
        rows = self.query("SELECT access_token, refresh_token, expires_at, account_id FROM tokens WHERE id=1")
        if rows and rows[0][0]:
            a, r, e, acc = rows[0]
            return {"access_token": a, "refresh_token": r, "expires_at": e or 0}, acc
        return None, None

    def save_tokens(self, tokens):
        self.query("INSERT INTO tokens (id, access_token, refresh_token, expires_at) VALUES (1,%s,%s,%s)"
                   " ON CONFLICT (id) DO UPDATE SET access_token=EXCLUDED.access_token,"
                   " refresh_token=EXCLUDED.refresh_token, expires_at=EXCLUDED.expires_at, updated_at=now()",
                   (tokens["access_token"], tokens.get("refresh_token"), tokens.get("expires_at")))


def _float(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _int(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def database_url():
    """DATABASE_URL + clave leida de DATABASE_PASSWORD_FILE (generada por el stack)."""
    import urllib.parse
    url = os.environ["DATABASE_URL"]
    pw_file = os.environ.get("DATABASE_PASSWORD_FILE")
    if pw_file and os.path.exists(pw_file):
        pw = open(pw_file).read().strip()
        p = urllib.parse.urlsplit(url)
        if p.password is None and p.username:
            netloc = f"{p.username}:{urllib.parse.quote(pw, safe='')}@{p.hostname}" + (f":{p.port}" if p.port else "")
            url = urllib.parse.urlunsplit((p.scheme, netloc, p.path, p.query, p.fragment))
    return url
