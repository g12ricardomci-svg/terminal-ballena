# -*- coding: utf-8 -*-
"""
🔬 ESCANER DE LA NATURALEZA DEL MERCADO (10-dic-2026).
Mide en que "modo" esta un mercado con las velas YA CERRADAS (nunca mira el futuro):
  - Hurst (DFA), corregido por el sesgo de muestra pequena: se le resta el Hurst que da un paseo al azar
    del mismo tamano (calibrado por simulacion). < 0 -> tiende a REBOTAR · > 0 -> tiende a SEGUIR.
  - Variance Ratio (Lo-MacKinlay, q=4): < 1 rebote · > 1 tendencia.
  - Autocorrelacion (lag 1): < 0 rebote · > 0 tendencia.
  - Eficiencia de Kaufman (20 velas): baja = serrucho · alta = linea recta.
  - Entropia de permutacion (orden 3), normalizada 0-1: cerca de 1 = azar puro · mas baja = hay estructura.
  - Volatilidad relativa: ATR 14 dividido por su mediana de las ultimas 500 velas.
Uso: medir(h1) -> dict con todo, sobre las ultimas VENTANA velas de 1H.
"""
import math

import numpy as np

VENTANA = 512
ESCALAS = (8, 16, 32, 64, 128)
_CAL = {}


def _dfa(r):
    y = np.cumsum(r - r.mean())
    F = []
    for n in ESCALAS:
        m = len(y) // n
        if m < 2:
            return float("nan")
        seg = y[: m * n].reshape(m, n)
        x = np.arange(n)
        xc = x - x.mean()
        b = (seg - seg.mean(axis=1, keepdims=True)) @ xc / (xc @ xc)
        res = seg - seg.mean(axis=1, keepdims=True) - np.outer(b, xc)
        F.append(math.sqrt((res ** 2).mean()))
    F = np.array(F)
    if not np.all(F > 0):
        return float("nan")
    return float(np.polyfit(np.log(ESCALAS), np.log(F), 1)[0])


def hurst_azar(n, reps=300):
    """Hurst DFA medio de un paseo al azar de n retornos (la vara de medir; se cachea)."""
    if n not in _CAL:
        g = np.random.default_rng(12345)
        _CAL[n] = float(np.nanmean([_dfa(g.standard_normal(n)) for _ in range(reps)]))
    return _CAL[n]


def hurst(r):
    r = np.asarray(r, float)
    return _dfa(r) - hurst_azar(len(r))


def variance_ratio(r, q=4):
    r = np.asarray(r, float) - np.mean(r)
    v1 = r.var()
    if not v1 > 0:
        return float("nan")
    s = np.convolve(r, np.ones(q), "valid")
    return float(s.var() / (q * v1))


def autocorr(r):
    r = np.asarray(r, float)
    a, b = r[:-1] - r[:-1].mean(), r[1:] - r[1:].mean()
    d = math.sqrt((a @ a) * (b @ b))
    return float(a @ b / d) if d > 0 else float("nan")


def eficiencia(c, n=20):
    c = np.asarray(c, float)[-(n + 1):]
    camino = np.abs(np.diff(c)).sum()
    return float(abs(c[-1] - c[0]) / camino) if camino > 0 else float("nan")


def entropia(r, orden=3):
    r = np.asarray(r, float)
    n = len(r) - orden + 1
    if n < 10:
        return float("nan")
    w = np.lib.stride_tricks.sliding_window_view(r, orden)
    codigos = np.argsort(w, axis=1, kind="stable") @ (orden ** np.arange(orden))
    _, cuenta = np.unique(codigos, return_counts=True)
    p = cuenta / cuenta.sum()
    return float(-(p * np.log(p)).sum() / math.log(math.factorial(orden)))


def volatilidad(h, l, c, n=14, base=500):
    h, l, c = (np.asarray(x, float)[-(base + n + 1):] for x in (h, l, c))
    tr = np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))
    atr = np.convolve(tr, np.ones(n) / n, "valid")
    med = np.median(atr)
    return float(atr[-1] / med) if med > 0 else float("nan")


def medir_arrays(h, l, c, ventana=VENTANA):
    """Escaner sobre arrays que terminan en la ultima vela CERRADA."""
    c = np.asarray(c, float)
    if len(c) < ventana + 1:
        return None
    r = np.diff(np.log(c[-(ventana + 1):]))
    return {
        "hurst": hurst(r), "vr": variance_ratio(r), "ac": autocorr(r[-200:]),
        "er": eficiencia(c), "ent": entropia(r[-200:]), "vol": volatilidad(h, l, c),
    }


def medir(h1, ventana=VENTANA):
    return medir_arrays(h1.high.to_numpy(), h1.low.to_numpy(), h1.close.to_numpy(), ventana)


def votos_rebote(x):
    """Cuantos de los 4 medidores de memoria dicen 'modo rebote' (lo que le conviene al CRT)."""
    return int(x["hurst"] < 0) + int(x["vr"] < 1) + int(x["ac"] < 0) + int(x["er"] < 0.3)


def texto(x):
    v = votos_rebote(x)
    modo = "🔄 REBOTE" if v >= 3 else ("📈 TENDENCIA" if v <= 1 else "⚖️ MIXTO")
    return (f"🔬 Naturaleza: {modo} ({v}/4) · Hurst {x['hurst']:+.2f} · VR {x['vr']:.2f} · "
            f"autocorr {x['ac']:+.2f} · eficiencia {x['er']:.2f} · entropía {x['ent']:.2f} · vol ×{x['vol']:.2f}")
