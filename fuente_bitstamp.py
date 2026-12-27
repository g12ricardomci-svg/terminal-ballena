# -*- coding: utf-8 -*-
"""
💱 BITSTAMP para el 3 en 1 (pedido 26-dic-2026: "Cambia a Bitstamp"). Es la fuente del gráfico de TradingView del usuario
(BITSTAMP:BTCUSD): las velas del bot y las del gráfico son las mismas. Si falla, el bot usa KuCoin como antes.
Medido el 26-dic-2026: al cerrar una vela, Bitstamp la esconde unos 4 segundos y luego la entrega completa. Por eso se
espera a que aparezca; nunca se usa una vela a medias.
"""
import json
import time
import urllib.request

import pandas as pd

ACTIVO = True                      # False = vuelve a KuCoin
PARES = {"Bitcoin": "btcusd", "Ethereum": "ethusd"}
PASO = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "1d": 86400}
URL = "https://www.bitstamp.net/api/v2/ohlc/{par}/?step={paso}&limit=1000"
ESPERA_MAX = 15                    # segundos esperando la vela recién cerrada; después, KuCoin
PAUSA = 300                        # si Bitstamp falla, no se insiste durante 5 minutos
_CACHE, _PAUSA = {}, {"hasta": 0.0}


def _bajar(par, paso, hasta=None):
    req = urllib.request.Request(URL.format(par=par, paso=paso) + (f"&end={hasta}" if hasta else ""), headers={"User-Agent": "Mozilla/5.0 (compatible; velas/1.0)"})
    with urllib.request.urlopen(req, timeout=6) as r:
        filas = json.load(r)["data"]["ohlc"]
    d = pd.DataFrame([[float(x[k]) for k in ("open", "high", "low", "close", "volume")] for x in filas],
                     columns=["open", "high", "low", "close", "volume"],
                     index=pd.to_datetime([int(x["timestamp"]) for x in filas], unit="s", utc=True))
    return d[~d.index.duplicated(keep="last")].sort_index()


def velas(mercado, tf, ahora=None):
    """Velas cerradas, con la última ya completa, o None (el bot usa entonces la fuente de respaldo)."""
    if not ACTIVO or mercado not in PARES or tf not in PASO or time.time() < _PAUSA["hasta"]:
        return None
    paso, t0, fallos = PASO[tf], time.time(), 0
    while True:
        cierre = pd.Timestamp(int((ahora.timestamp() if ahora is not None else time.time()) // paso * paso), unit="s", tz="UTC")
        ultima = cierre - pd.Timedelta(seconds=paso)
        if (mercado, tf) in _CACHE and _CACHE[mercado, tf].index[-1] == ultima:
            return _CACHE[mercado, tf]
        try:
            d = _bajar(PARES[mercado], paso)
            d = d[d.index <= ultima]
            if len(d) and d.index[-1] == ultima:
                if (mercado, tf) not in _CACHE:
                    print(f"  💱 {mercado} {tf}: velas de Bitstamp hasta {ultima:%H:%M} UTC", flush=True)
                _CACHE[mercado, tf] = d
                return d
        except Exception as e:  # noqa: BLE001
            fallos += 1
            if fallos >= 2:
                print(f"  ! 💱 Bitstamp {mercado} {tf}: {type(e).__name__}: {str(e)[:100]} · sigo con KuCoin", flush=True)
                _PAUSA["hasta"] = time.time() + PAUSA
                return None
        if ahora is not None or time.time() - t0 > ESPERA_MAX:
            print(f"  ! 💱 Bitstamp {mercado} {tf}: no llegó la vela de {ultima} · uso KuCoin", flush=True)
            return None
        time.sleep(1)
