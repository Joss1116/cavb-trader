"""Dashboard de monitoreo del bot CAVB (solo lectura + controles de pausa / cierre).

Protegido con usuario y contrasena (DASHBOARD_USER / DASHBOARD_PASSWORD).
"""
import hashlib
import hmac
import html
import json
import os
import secrets
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from psycopg.rows import dict_row

def _dsn():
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


def _dashboard_password():
    pw = os.environ.get("DASHBOARD_PASSWORD", "").strip().strip('"').strip("'")
    if pw:
        print(f"[CAVB] Dashboard: usuario {os.environ.get('DASHBOARD_USER', 'admin').strip()!r}, "
              f"clave fijada con DASHBOARD_PASSWORD ({len(pw)} caracteres)", flush=True)
        return pw
    path = os.environ.get("DASHBOARD_PASSWORD_FILE", "")
    if path and os.path.exists(path):
        pw = open(path).read().strip()
        print(f"[CAVB] Usuario del dashboard: {os.environ.get('DASHBOARD_USER', 'admin')} / "
              f"contrasena generada: {pw}  (puedes fijar otra con DASHBOARD_PASSWORD)", flush=True)
    return pw


DSN = _dsn()
USER = (os.environ.get("DASHBOARD_USER", "") or "admin").strip()
PASSWORD = _dashboard_password()
CLIENT_ID = os.environ.get("CTRADER_CLIENT_ID", "")
CLIENT_SECRET = os.environ.get("CTRADER_CLIENT_SECRET", "")
PUBLIC_URL = os.environ.get("PUBLIC_URL", "").rstrip("/")
HERE = os.path.dirname(__file__)

# Referencia del backtest MT5 de L175 (2018-2026, reporte CAVB_L175_L177) para comparar contra el forward.
BACKTEST_REF = {"preset": "L175_LSR_SHORT14_RISK050", "win_rate": 65.95, "profit_factor": 1.572,
                "trades_per_month": 1160 / 105, "max_dd_pct": 6.94, "avg_month_pct": 0.94}

app = FastAPI(title="CAVB Monitor", docs_url=None, redoc_url=None, openapi_url=None)
SESSION_KEY = hmac.new(b"cavb-session", (PASSWORD or secrets.token_hex(16)).encode(), hashlib.sha256).digest()
SESSION_DAYS = 14


def _sign(payload: str) -> str:
    return hmac.new(SESSION_KEY, payload.encode(), hashlib.sha256).hexdigest()


def _make_session(user: str) -> str:
    exp = str(int(time.time()) + SESSION_DAYS * 86400)
    payload = f"{user}|{exp}"
    return f"{payload}|{_sign(payload)}"


def _check_session(token: str):
    try:
        user, exp, sig = token.split("|")
    except (ValueError, AttributeError):
        return None
    if not hmac.compare_digest(sig, _sign(f"{user}|{exp}")) or int(exp) < time.time():
        return None
    return user


def auth(request: Request):
    if not PASSWORD:
        raise HTTPException(503, "Configura DASHBOARD_PASSWORD")
    user = _check_session(request.cookies.get("cavb_session", ""))
    if not user:
        if request.url.path.startswith("/api/"):
            raise HTTPException(401, "Sesion expirada")
        raise HTTPException(307, headers={"Location": "/login?next=" + urllib.parse.quote(str(request.url.path))})
    return user


LOGIN_HTML = """<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>CAVB · Entrar</title><style>
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0e1115;color:#e7eaee;font:15px system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
form{background:#161a20;border:1px solid #232932;border-radius:14px;padding:28px;width:300px;display:grid;gap:12px}
h1{font-size:18px;margin:0 0 6px}label{font-size:12px;color:#8b95a3}
input{background:#0e1115;border:1px solid #2a313b;border-radius:8px;color:#e7eaee;padding:10px;font:inherit}
button{background:#2b6cb0;border:0;border-radius:8px;color:#fff;padding:10px;font:inherit;font-weight:600;cursor:pointer}
.err{color:#ff6b6b;font-size:13px}</style></head><body>
<form method="post" action="/login"><h1>CAVB · Monitor</h1>{err}
<input type="hidden" name="next" value="{next}">
<label>Usuario</label><input name="username" autocomplete="username" required autofocus>
<label>Contraseña</label><input name="password" type="password" autocomplete="current-password" required>
<button type="submit">Entrar</button></form></body></html>"""


@app.exception_handler(HTTPException)
async def http_errors(request: Request, exc: HTTPException):
    if exc.status_code == 307 and exc.headers and "Location" in exc.headers:
        return RedirectResponse(exc.headers["Location"], status_code=303)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)


def _safe_next(nxt: str) -> str:
    return nxt if nxt.startswith("/") and not nxt.startswith("//") else "/"


@app.get("/login", response_class=HTMLResponse)
def login_page(next: str = "/", err: int = 0):
    msg = '<div class="err">Usuario o contraseña incorrectos.</div>' if err else ""
    return HTMLResponse(LOGIN_HTML.replace("{err}", msg).replace("{next}", html.escape(_safe_next(next))))


@app.post("/login")
async def login_submit(request: Request):
    form = urllib.parse.parse_qs((await request.body()).decode())
    user = (form.get("username") or [""])[0].strip()
    pw = (form.get("password") or [""])[0].strip()
    nxt = _safe_next((form.get("next") or ["/"])[0])
    ok = bool(PASSWORD) and secrets.compare_digest(user.lower().encode(), USER.lower().encode()) and \
        secrets.compare_digest(pw.encode(), PASSWORD.encode())
    if not ok:
        time.sleep(1)
        return RedirectResponse("/login?err=1&next=" + urllib.parse.quote(nxt), status_code=303)
    resp = RedirectResponse(nxt, status_code=303)
    resp.set_cookie("cavb_session", _make_session(user), max_age=SESSION_DAYS * 86400, httponly=True, samesite="lax")
    return resp


@app.get("/logout")
def logout():
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie("cavb_session")
    return resp


def q(sql, params=(), one=False):
    with psycopg.connect(DSN, row_factory=dict_row) as c, c.cursor() as cur:
        cur.execute(sql, params)
        if cur.description is None:
            return None
        rows = cur.fetchall()
        return (rows[0] if rows else None) if one else rows


def _jsonable(rows):
    return json.loads(json.dumps(rows, default=lambda o: o.isoformat() if hasattr(o, "isoformat") else str(o)))


@app.get("/", response_class=HTMLResponse)
def index(user=Depends(auth)):
    return FileResponse(os.path.join(HERE, "static", "index.html"), headers={"Cache-Control": "no-store"})


@app.get("/static/chart.umd.min.js")
def chartjs(user=Depends(auth)):
    return FileResponse(os.path.join(HERE, "static", "chart.umd.min.js"), media_type="application/javascript")


@app.get("/salud")
def health():
    return {"ok": True}


@app.get("/api/overview")
def overview(user=Depends(auth)):
    status = q("SELECT *, extract(epoch from now()-ts) AS age_s FROM status WHERE id=1", one=True) or {}
    control = q("SELECT paused, close_all FROM control WHERE id=1", one=True) or {}
    eq = q("SELECT balance, equity, ts FROM equity ORDER BY ts DESC LIMIT 1", one=True) or {}
    first = q("SELECT balance FROM equity ORDER BY ts ASC LIMIT 1", one=True) or {}
    peak = q("SELECT max(equity) AS peak FROM equity", one=True) or {}
    stats = q("""
        SELECT count(*) AS trades,
               COALESCE(sum(profit - commission + swap),0) AS net,
               COALESCE(sum(CASE WHEN profit - commission + swap > 0 THEN 1 ELSE 0 END),0) AS wins,
               COALESCE(sum(CASE WHEN profit - commission + swap > 0 THEN profit - commission + swap END),0) AS gross_win,
               COALESCE(-sum(CASE WHEN profit - commission + swap <= 0 THEN profit - commission + swap END),0) AS gross_loss,
               avg(r_multiple) AS avg_r, avg(slippage_r) AS avg_slip_r,
               min(entry_time) AS since
        FROM trades WHERE status='CLOSED'""", one=True)
    today = q("""SELECT COALESCE(sum(profit - commission + swap),0) AS pnl, count(*) AS n FROM trades
                 WHERE status='CLOSED' AND exit_time >= date_trunc('day', now())""", one=True)
    week = q("""SELECT COALESCE(sum(profit - commission + swap),0) AS pnl, count(*) AS n FROM trades
                WHERE status='CLOSED' AND exit_time >= date_trunc('week', now())""", one=True)
    month = q("""SELECT COALESCE(sum(profit - commission + swap),0) AS pnl, count(*) AS n FROM trades
                 WHERE status='CLOSED' AND exit_time >= date_trunc('month', now())""", one=True)
    trades = stats["trades"] or 0
    months = 0.0
    if stats["since"]:
        months = max((datetime.now(timezone.utc) - stats["since"]).days / 30.44, 1 / 30.44)
    out = {
        "status": status, "control": control, "equity": eq, "start_balance": first.get("balance"),
        "peak_equity": peak.get("peak"),
        "stats": {**stats, "win_rate": 100.0 * stats["wins"] / trades if trades else None,
                  "profit_factor": (stats["gross_win"] / stats["gross_loss"]) if stats["gross_loss"] else None,
                  "trades_per_month": trades / months if months else None},
        "today": today, "week": week, "month": month, "backtest": BACKTEST_REF,
        "server_time": datetime.now(timezone.utc).isoformat(),
    }
    return _jsonable(out)


@app.get("/api/equity")
def equity(days: int = 30, user=Depends(auth)):
    days = max(1, min(days, 3650))
    bucket = "5 minutes" if days <= 2 else ("1 hour" if days <= 30 else "1 day")
    rows = q(f"""SELECT DISTINCT ON (t) t, balance, equity FROM (
                   SELECT date_bin('{bucket}', ts, '2000-01-01') AS t, ts, balance, equity FROM equity
                   WHERE ts >= now() - %s * interval '1 day') s
                 ORDER BY t, ts DESC""", (days,))
    return _jsonable(rows)


@app.get("/api/positions")
def positions(user=Depends(auth)):
    return _jsonable(q("SELECT * FROM trades WHERE status IN ('OPEN','PARTIAL') ORDER BY entry_time DESC"))


@app.get("/api/trades")
def trades(limit: int = 200, user=Depends(auth)):
    return _jsonable(q("""SELECT position_id, side, volume, entry_price, entry_time, exit_price, exit_time, sl, tp,
                                 profit - commission + swap AS net, r_multiple, entry_model, hour, quality_grade,
                                 strength_tier, model_version, preset, slippage_r, status
                          FROM trades ORDER BY entry_time DESC LIMIT %s""", (min(limit, 2000),)))


@app.get("/api/breakdown")
def breakdown(user=Depends(auth)):
    by_model = q("""SELECT COALESCE(entry_model,'?') AS k, count(*) AS n,
                           sum(profit - commission + swap) AS net, avg(r_multiple) AS avg_r,
                           (100.0*avg(CASE WHEN profit - commission + swap > 0 THEN 1 ELSE 0 END))::float AS wr
                    FROM trades WHERE status='CLOSED' GROUP BY 1 ORDER BY n DESC""")
    by_version = q("""SELECT t.model_version AS k, min(t.entry_time) AS desde, count(*) AS n,
                             sum(profit - commission + swap) AS net, avg(r_multiple) AS avg_r,
                             (100.0*avg(CASE WHEN profit - commission + swap > 0 THEN 1 ELSE 0 END))::float AS wr,
                             max(v.notes) AS notes, max(t.preset) AS preset
                      FROM trades t LEFT JOIN versions v USING (model_version)
                      WHERE status='CLOSED' GROUP BY 1 ORDER BY desde DESC""")
    by_hour = q("""SELECT hour AS k, count(*) AS n, sum(profit - commission + swap) AS net, avg(r_multiple) AS avg_r
                   FROM trades WHERE status='CLOSED' GROUP BY 1 ORDER BY 1""")
    paper = q("""SELECT entry_model AS k, count(*) AS n, sum(result_r) AS sum_r, avg(result_r) AS avg_r
                 FROM paper_trades GROUP BY 1 ORDER BY n DESC""")
    return _jsonable({"by_model": by_model, "by_version": by_version, "by_hour": by_hour, "paper": paper})


@app.get("/api/signals")
def signals(limit: int = 100, user=Depends(auth)):
    rows = q("""SELECT ts, valid, direction, entry_model, block_reason, hour, data->>'regime' AS regime,
                       data->>'risk_multiplier' AS risk_mult, model_version, data->>'symbol' AS symbol,
                       (data->>'score')::float AS score, (data->>'probability')::float AS prob,
                       (data->>'ev_r')::float AS ev_r
                FROM signals ORDER BY ts DESC LIMIT %s""", (min(limit, 1000),))
    blocks = q("""SELECT block_reason AS k, count(*) AS n FROM signals
                  WHERE ts >= now() - interval '14 days' AND COALESCE(block_reason,'') <> '' GROUP BY 1 ORDER BY n DESC LIMIT 12""")
    return _jsonable({"rows": rows, "blocks": blocks})


@app.get("/api/events")
def events(limit: int = 150, level: str = "", user=Depends(auth)):
    noisy = ("HEARTBEAT", "STMACD_SEGMENT_CALIBRATION", "EXECUTION_COST_RISK_GUARD", "OPERATIONAL_STATE",
             "TRADE_TRANSACTION", "EXECUTION_DEAL_COST")
    if level:
        rows = q("SELECT ts, level, name, detail FROM events WHERE level=%s ORDER BY id DESC LIMIT %s",
                 (level, min(limit, 1000)))
    else:
        rows = q("SELECT ts, level, name, detail FROM events WHERE name <> ALL(%s) ORDER BY id DESC LIMIT %s",
                 (list(noisy), min(limit, 1000)))
    return _jsonable(rows)


@app.post("/api/control")
async def control(request: Request, user=Depends(auth)):
    body = await request.json()
    action = body.get("action")
    if action == "pause":
        q("UPDATE control SET paused=true, updated_at=now(), updated_by=%s WHERE id=1", (user,))
    elif action == "resume":
        q("UPDATE control SET paused=false, updated_at=now(), updated_by=%s WHERE id=1", (user,))
    elif action == "close_all":
        if body.get("confirm") != "CERRAR":
            raise HTTPException(400, "Falta confirmacion")
        q("UPDATE control SET close_all=true, updated_at=now(), updated_by=%s WHERE id=1", (user,))
    elif action == "note":
        q("UPDATE versions SET notes=%s WHERE model_version=%s", (body.get("notes", "")[:500], body.get("version")))
    else:
        raise HTTPException(400, "Accion desconocida")
    return {"ok": True}


# ---------------------------------------------------------------- conexion de la cuenta cTrader (OAuth)

def _redirect_uri(request: Request):
    base = PUBLIC_URL or str(request.base_url).rstrip("/")
    return base + "/ctrader/callback"


@app.get("/ctrader/connect")
def ctrader_connect(request: Request, user=Depends(auth)):
    if not CLIENT_ID:
        raise HTTPException(400, "Configura CTRADER_CLIENT_ID y CTRADER_CLIENT_SECRET")
    params = {"client_id": CLIENT_ID, "redirect_uri": _redirect_uri(request), "scope": "trading", "product": "web"}
    return RedirectResponse("https://id.ctrader.com/my/settings/openapi/grantingaccess/?" + urllib.parse.urlencode(params))


@app.get("/ctrader/callback", response_class=HTMLResponse)
def ctrader_callback(request: Request, code: str = "", user=Depends(auth)):
    if not code:
        raise HTTPException(400, "Falta el codigo de autorizacion")
    params = {"grant_type": "authorization_code", "code": code, "redirect_uri": _redirect_uri(request),
              "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET}
    url = "https://openapi.ctrader.com/apps/token?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=20) as resp:
        data = json.loads(resp.read())
    if not data.get("accessToken"):
        return HTMLResponse(f"<p>cTrader no entrego el token: {data.get('description') or data}</p>", status_code=400)
    q("""INSERT INTO tokens (id, access_token, refresh_token, expires_at) VALUES (1,%s,%s,%s)
         ON CONFLICT (id) DO UPDATE SET access_token=EXCLUDED.access_token, refresh_token=EXCLUDED.refresh_token,
         expires_at=EXCLUDED.expires_at, updated_at=now()""",
      (data["accessToken"], data.get("refreshToken"), time.time() + float(data.get("expiresIn", 2592000))))
    return HTMLResponse("<html><body style='font-family:sans-serif;background:#0f1216;color:#e6e9ee;padding:40px'>"
                        "<h2>Cuenta cTrader conectada</h2><p>El bot tomara el token en su proximo reinicio "
                        "(en menos de un minuto si estaba esperando credenciales).</p><p><a style='color:#7cc4ff' href='/'>"
                        "Volver al dashboard</a></p></body></html>")
