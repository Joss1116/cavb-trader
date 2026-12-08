# CAVB Trader

Bot de trading CAVB (EURUSD, M30) corriendo 24/7 en Dokploy contra una cuenta **demo de cTrader**, con
Postgres y un dashboard web para seguir el forward test.

## Cómo está hecho

```
bot/        Proceso 24/7 (Python)
  cavb/gen/     El EA CAVB v3 traducido línea por línea desde MQL5 (no editar a mano)
  cavb/mql.py   Runtime que imita la API de MT5 (velas, indicadores, posiciones, CTrade...)
  cavb/ctrader.py  Conexión a cTrader Open API (precios, velas, órdenes)
  cavb/presets/    Presets .set del modelo (L175)
  cavb/backtest.py Backtest rápido sobre CSV de velas M30
  cavb/main.py     Orquestador: EA + Postgres + Telegram + controles
dashboard/  Web de monitoreo (FastAPI) con usuario y contraseña
mql5/       Código original del EA (fuente de verdad del modelo)
tools/      Traductor MQL5 -> Python (mql2py.py) y regen.sh
```

La lógica del modelo **no se reescribió a mano**: `tools/mql2py.py` traduce el código MQL5 original
(SignalEngine, motores CB/CR/TPX/LSR, RiskGuardian, PositionManager, etc.) y `cavb/mql.py` reproduce las
funciones de MetaTrader que usa (iATR, iADX, iRSI, iMACD, iBands, iIchimoku con los algoritmos de MT5,
OrderCalcProfit, PositionGet*, CTrade...).

## Flujo para cambiar el modelo

1. Edita el `.mq5`/`.mqh` como siempre (MetaEditor) o los presets `.set`.
2. Copia tus archivos a `mql5/` (y los presets a `bot/cavb/presets/`) y regenera con `tools/regen.sh`.
3. (Opcional) Backtest rápido: `cd bot && python -m cavb.backtest velas_m30.csv --preset L175_LSR_SHORT14_RISK050 --desde 2023-01-01`
4. `git push`: Dokploy redepliega. Cada operación queda marcada con la **versión del modelo**
   (hash del código + parámetros), así el dashboard compara versiones en vivo.

Para probar un preset sin tocar código: cambia `CAVB_PRESET` en Dokploy, o sobreescribe un input
puntual con una variable `CAVB_<NombreDelInput>` (por ejemplo `CAVB_Risk_Percent=0.5`).

## Seguridad

- Por defecto solo opera **demo**: `CTRADER_ENV=demo` y el EA tiene `Demo_Only_Execution=true`.
  Para dinero real hacen falta las dos cosas: `CTRADER_ENV=live` **y** `ALLOW_LIVE=yes`.
- Límites del modelo activos: pérdida diaria, drawdown máximo de equity, riesgo de cartera, 1 posición.
- Dashboard: botón **Pausar** (no abre ni mueve stops) y **Cerrar todo** (cierra a mercado).
- Las credenciales van en variables de entorno de Dokploy; nunca en el repo.
- El dashboard usa usuario/contraseña. Sobre `http://IP:puerto` el tráfico no va cifrado:
  recomendable ponerlo detrás de Tailscale o de un dominio con HTTPS.

## Puesta en marcha

1. Cuenta demo cTrader con un broker que ofrezca cTrader.
2. App en https://openapi.ctrader.com/apps (Client ID / Secret). Spotware debe aprobarla.
   Agrega como Redirect URI: `http://IP_DEL_SERVIDOR:8088/ctrader/callback` (o tu `PUBLIC_URL`).
3. En Dokploy, variables de `.env.example` (mínimo: `POSTGRES_PASSWORD`, `DASHBOARD_PASSWORD`,
   `CTRADER_CLIENT_ID`, `CTRADER_CLIENT_SECRET`, `PUBLIC_URL`).
4. Deploy. Abre el dashboard → **Conectar cTrader** → autoriza la cuenta demo. El bot arranca solo.

## Hora del servidor

El modelo usa horas fijas (sesión 9–15, TPX a las 10, LSR a las 14) calibradas con la hora del servidor
MT5. `SERVER_TIME_MODE=ny_close` replica el horario típico de brokers MT5 (UTC+2 en invierno, UTC+3 en
verano de EE. UU.). Si tu MT5 usaba otro, cámbialo (por ejemplo `SERVER_TIME_MODE=0` para UTC).
