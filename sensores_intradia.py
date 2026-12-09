# -*- coding: utf-8 -*-
"""
⚡ SENSORES INTRADIA del ⭐ COMBO (estudio_sensores7.py, PRECIOS REALES). Se leen en la MISMA vela de 1H de la senal
(ya cerrada, sin mirar el futuro). Cortes = medianas hasta 2025:
  1. Volatilidad del momento ALTA: el ATR esta por encima del 62 % de su ultimo ano (hay movimiento para llegar)
  2. Precio cerca o DETRAS del VWAP de la sesion de Nueva York (desde las 14 UTC): no entra estirado
  3. Volumen BAJO en la vela de senal (<= 1,03 veces la misma hora de los ultimos 20 dias): sin euforia
Examen, COMBO con el 🚦 semaforo >= 3 y el sensor a favor vs en contra (R por COMBO):  2025 | 2026-1 | 2026-2
  volatilidad alta   +0,51R | +0,58R | +0,68R   frente a  +0,19R | +0,08R | +0,14R
  cerca del VWAP     +0,46R | +0,66R | +0,52R   frente a  +0,14R | +0,29R | +0,18R
  volumen bajo       +0,34R | +0,66R | +0,45R   frente a  +0,32R | +0,16R | +0,31R
Examen del CODIGO INSTALADO (estudio_sensores9.py), COMBO con 🚦 >= 3:
  ⚡ 2 o 3 de 3      +0,54R | +0,75R | +0,66R   (58 % | 62 % | 57 % ganadas)
  ⚡ 0 o 1 de 3      +0,14R | +0,17R | +0,11R
  ⚡ 3 de 3          +1,31R | +1,14R | +1,07R   (pocas: 19 | 9 | 22)
"""
import numpy as np
import pandas as pd

ATR_PCT_MIN, VWAP_MAX, RVOL_MAX = 0.62, -0.44, 1.03
VENTANA = 250 * 23              # ~1 ano de velas de 1H de futuros


def lectura(h1, d, a):
    """(puntos 0-3, cuantos se pudieron leer, texto). h1 = velas de 1H hasta la de la senal; a = ATR (array)."""
    o, c = h1["open"].to_numpy(float), h1["close"].to_numpy(float)
    v = h1["volume"].to_numpy(float) if "volume" in h1 else np.zeros(len(h1))
    a = np.asarray(a, float)
    i = len(c) - 1
    idx = h1.index
    marcas = []
    ventana = a[max(0, i - VENTANA + 1): i + 1]
    ventana = ventana[np.isfinite(ventana)]
    if len(ventana) >= 500 and a[i] > 0:
        pct = (ventana < a[i]).mean() + 0.5 * (ventana == a[i]).mean()
        marcas.append(("volatilidad alta", pct > ATR_PCT_MIN))
    hoy = np.nonzero(idx.floor("D") == idx[i].floor("D"))[0]
    ses = [k for k in hoy if 14 <= idx[k].hour <= idx[i].hour]
    if ses and v[ses].sum() > 0 and a[i] > 0:
        vw = (c[ses] * v[ses]).sum() / v[ses].sum()
        marcas.append(("cerca del VWAP", d * (c[i] - vw) / a[i] <= VWAP_MAX))
    misma = np.nonzero(idx.hour[:i] == idx[i].hour)[0][-20:]
    if len(misma) >= 10 and np.median(v[misma]) > 0:
        marcas.append(("volumen bajo", v[i] / np.median(v[misma]) <= RVOL_MAX))
    if not marcas:
        return None, 0, ""
    pts = sum(ok for _, ok in marcas)
    det = " · ".join(f"{n} {'✅' if ok else '❌'}" for n, ok in marcas)
    nota = (" → ⚡ A FAVOR (con 2+ ganó mucho más en el examen)" if pts >= 2 else " → normal")
    return pts, len(marcas), f"⚡ Intradía {pts}/{len(marcas)}: {det}{nota}"
