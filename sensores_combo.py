# -*- coding: utf-8 -*-
"""
🚦 SEMAFORO DE SENSORES del ⭐ COMBO (estudio_sensores.py + estudio_sensores2.py, PRECIOS REALES).
6 sensores, todos con el dia ANTERIOR ya cerrado (sin mirar el futuro); cortes = medianas hasta 2025:
  1. Bitcoin 5 dias a favor de la operacion (en oro, al reves)      4. VVIX bajo (<= 98,7: poco miedo del miedo)
  2. Miedo y codicia cripto 5 dias a favor (alternative.me)           5. Bitcoin tranquilo (volatilidad 10d <= 2,02 %)
  3. Credito HYG/IEF 5 dias a favor                                   6. Ethereum ganando a Bitcoin (ETH/BTC 5d > -0,65 %)
Examen (R medio por COMBO):   hasta 2025 | 2026-1 | 2026-2
  3 o mas puntos (entra)        +0,30R    | +0,46R | +0,34R   (50 % | 51 % | 48 % ganadas)
  menos de 3 (no entra)         -0,00R    | +0,11R | -0,03R   (39 % | 43 % | 37 %)
Y en 2026 ayudo en Nasdaq, Oro, Russell y S&P (en el Dow, igual).
"""
import time

import numpy as np
import pandas as pd

MINIMO = 3
VVIX_MAX, BTC_VOL_MAX, ETHBTC_MIN = 98.7, 0.0202, -0.00646
_CACHE = {}


def _diario(ticker):
    import ballena_dorada as bd
    d = bd.velas_yf(ticker, "1d", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=60))
    if d is None or d.empty:
        return None
    c = d["close"].astype(float)
    c.index = (c.index.tz_convert("UTC") if c.index.tz is not None else c.index.tz_localize("UTC")).floor("D")
    return c[~c.index.duplicated(keep="last")]


def _miedo_cripto():
    import requests
    j = requests.get("https://api.alternative.me/fng/?limit=30&format=json", timeout=20).json()["data"]
    return pd.Series({pd.Timestamp(int(x["timestamp"]), unit="s", tz="UTC").floor("D"): float(x["value"])
                      for x in j}).sort_index()


def datos():
    """Series diarias reales, una vez por hora."""
    if not _CACHE or time.time() - _CACHE.get("t", 0) > 3600:
        S = {}
        for t in ("BTC-USD", "ETH-USD", "HYG", "IEF", "^VVIX"):
            try:
                S[t] = _diario(t)
            except Exception as e:  # noqa: BLE001
                print(f"  ! sensor {t}: {e}", flush=True)
                S[t] = None
        try:
            S["FG"] = _miedo_cripto()
        except Exception as e:  # noqa: BLE001
            print(f"  ! sensor miedo cripto: {e}", flush=True)
            S["FG"] = None
        _CACHE.clear()
        _CACHE.update(t=time.time(), S=S)
    return _CACHE["S"]


def _hasta_ayer(s, hoy):
    return None if s is None else s[s.index < hoy].dropna()


def semaforo(d, nombre, ahora=None, S=None):
    """(puntos, sensores_leidos, texto). puntos None si no se pudo leer casi nada (entonces no filtra)."""
    S = datos() if S is None else S
    hoy = pd.Timestamp(ahora if ahora is not None else pd.Timestamp.now(tz="UTC"))
    hoy = (hoy.tz_convert("UTC") if hoy.tzinfo else hoy.tz_localize("UTC")).floor("D")
    lado = -d if ("Oro" in nombre or "Plata" in nombre) else d          # riesgo-on a favor de comprar indices; en oro al reves
    A = {k: _hasta_ayer(v, hoy) for k, v in S.items()}
    marcas = []

    def poner(etq, ok):
        if ok is not None:
            marcas.append((etq, bool(ok)))

    b = A.get("BTC-USD")
    if b is not None and len(b) > 11:
        lb = np.log(b)
        poner("₿ 5d", np.sign(lb.iloc[-1] - lb.iloc[-6]) * lado > 0)
        poner("₿ tranquilo", lb.diff().iloc[-10:].std() <= BTC_VOL_MAX)
    fg = A.get("FG")
    if fg is not None and len(fg) > 5:
        poner("miedo cripto", np.sign(fg.iloc[-1] - fg.iloc[-6]) * lado > 0)
    h, i = A.get("HYG"), A.get("IEF")
    if h is not None and i is not None:
        cr = np.log(h / i).dropna()
        if len(cr) > 5:
            poner("crédito", np.sign(cr.iloc[-1] - cr.iloc[-6]) * lado > 0)
    vv = A.get("^VVIX")
    if vv is not None and len(vv):
        poner("VVIX", vv.iloc[-1] <= VVIX_MAX)
    e = A.get("ETH-USD")
    if e is not None and b is not None:
        eb = np.log(e / b).dropna()
        if len(eb) > 5:
            poner("ETH/BTC", eb.iloc[-1] - eb.iloc[-6] > ETHBTC_MIN)
    if len(marcas) < 4:
        return None, len(marcas), "🚦 Sensores: sin datos suficientes hoy"
    pts = sum(ok for _, ok in marcas)
    if len(marcas) < 6:                            # escala a 6 si falto alguno
        pts = int(round(pts * 6 / len(marcas)))
    luz = "🟢" if pts >= 4 else ("🟡" if pts >= MINIMO else "🔴")
    det = " ".join(f"{etq} {'✅' if ok else '❌'}" for etq, ok in marcas)
    return pts, len(marcas), f"🚦 Sensores {luz} {pts}/6: {det}"
