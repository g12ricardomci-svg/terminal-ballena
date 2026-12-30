# -*- coding: utf-8 -*-
"""
💱 FXOPEN para el forex del 3 en 1 (pedido 26-dic-2026: "Forex en el bot", "revisa más fuentes"). Es la API pública de un
bróker real, sin clave y con volumen. Comparada ese día en 15m con Dukascopy (banco suizo):
    EUR/USD: FXOpen a 0,1 pips · Yahoo a 3,1 pips
    USD/JPY: FXOpen 19 de 22 señales en la misma vela · Yahoo 12 de 19
La vela cerrada sale cerca de 1 segundo después del cierre. Si falla, el bot usa Yahoo.
"""
import json
import time
import urllib.request

import pandas as pd

ACTIVO = True                      # False = vuelve a Yahoo
PARES = {"EUR/USD": "EURUSD", "GBP/USD": "GBPUSD", "USD/JPY": "USDJPY", "USD/CHF": "USDCHF"}      # el CHF solo sirve para comparar (FIBO v6.1)
TFS = {"1m": ("M1", 60), "5m": ("M5", 300), "15m": ("M15", 900), "1h": ("H1", 3600), "1d": ("D1", 86400)}
URL = "https://ttlivewebapi.fxopen.net/api/v2/public/quotehistory/{par}/{tf}/bars/bid?timestamp={ms}&count=-1000"
COLCHON = 2                        # segundos tras el cierre, para que entre el último precio de la vela
ESPERA_MAX = 10                    # segundos esperando la vela recién cerrada; después, Yahoo
PAUSA = 300                        # si falla, no se insiste durante 5 minutos
_CACHE, _PAUSA = {}, {"hasta": 0.0}


def _bajar(par, tf, ahora_s):
    req = urllib.request.Request(URL.format(par=par, tf=tf, ms=int(ahora_s * 1000)),
                                 headers={"User-Agent": "Mozilla/5.0 (compatible; velas/1.0)", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=8) as r:
        filas = json.load(r)["Bars"]
    d = pd.DataFrame([[float(x[k]) for k in ("Open", "High", "Low", "Close", "Volume")] for x in filas],
                     columns=["open", "high", "low", "close", "volume"],
                     index=pd.to_datetime([int(x["Timestamp"]) for x in filas], unit="ms", utc=True))
    return d[~d.index.duplicated(keep="last")].sort_index()


def velas(mercado, tf, ahora=None):
    """Velas cerradas, o None (el bot usa entonces Yahoo). La diaria no espera: el fin de semana no hay vela de ayer."""
    if not ACTIVO or mercado not in PARES or tf not in TFS or time.time() < _PAUSA["hasta"]:
        return None
    (nom, paso), t0, fallos = TFS[tf], time.time(), 0
    while True:
        s = ahora.timestamp() if ahora is not None else time.time()
        cierre = pd.Timestamp(int(s // paso * paso), unit="s", tz="UTC")
        ultima = cierre - pd.Timedelta(seconds=paso)
        if (mercado, tf) in _CACHE and _CACHE[mercado, tf][0] == ultima:
            return _CACHE[mercado, tf][1]
        if ahora is None and s - cierre.timestamp() < COLCHON:
            time.sleep(COLCHON - (s - cierre.timestamp()))
        try:
            d = _bajar(PARES[mercado], nom, s)
            d = d[d.index <= ultima]
            if len(d) and (d.index[-1] == ultima or tf == "1d"):
                if (mercado, tf) not in _CACHE:
                    print(f"  💱 {mercado} {tf}: velas de FXOpen hasta {d.index[-1]:%d-%b %H:%M} UTC", flush=True)
                _CACHE[mercado, tf] = (ultima, d)
                return d
        except Exception as e:  # noqa: BLE001
            fallos += 1
            if fallos >= 2:
                print(f"  ! 💱 FXOpen {mercado} {tf}: {type(e).__name__}: {str(e)[:100]} · sigo con Yahoo", flush=True)
                _PAUSA["hasta"] = time.time() + PAUSA
                return None
        if ahora is not None or time.time() - t0 > ESPERA_MAX:
            print(f"  ! 💱 FXOpen {mercado} {tf}: no llegó la vela de {ultima} · uso Yahoo", flush=True)
            return None
        time.sleep(1)
