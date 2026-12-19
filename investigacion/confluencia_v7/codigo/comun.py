"""Común del estudio 'confluencia v7.0' (port del indicador tradingview/mapa_institucional_senales.pine v7.0).
Tiempos: minutos UTC desde 1970 (enteros). Datos 1m del scratchpad (HistData bid / Binance spot).
Reutiliza base.py del estudio tres regímenes (spread, desliz, carga con corte duro, clave de día 22 UTC).

IMPL (decisiones de implementación, declaradas en el prerregistro §2.3):
 - velas del gráfico: slots de reloj UTC; 4H alineada a 22,02,06,10,14,18 UTC (como Vantage MT5, servidor GMT+2/+3);
   solo las velas con >= 80 % de sus minutos forman la serie (15m >= 12, 1H >= 48, 4H >= 192).
 - temporalidad mayor (auto del Pine): 15m -> 4H, 1H -> 4H, 4H -> D. D = corte 22:00 UTC (domingo de forex al lunes),
   >= 300 minutos; 4H mayor con >= 192 minutos.
 - volumen: forex sin volumen (HistData trae 0) -> `na` (en Pine, `na(volume)` hace que el filtro de volumen no actúe).
   Cripto: volumen real de Binance.
"""
import os, sys
import numpy as np
import pandas as pd

COD_TR = "/home/user/terminal-ballena/investigacion/tres_regimenes/codigo"
sys.path.insert(0, COD_TR)
from base import (SP, M1, CRIPTO, MAYORES, CRUCES, EXOTICOS, MERCADOS, cargar, clave_dia, spread, desliz,  # noqa
                  minuto, pip, CORTE_NO_EXAMEN)

RAIZ = SP + "/confluencia_v7"
TRAB = RAIZ + "/trabajo"
REPO = "/home/user/terminal-ballena/investigacion/confluencia_v7"
SEMILLA = 20261219

TFS = {"15m": 15, "1H": 60, "4H": 240}
MINC = {15: 12, 60: 48, 240: 192}
HTF_AUTO = {15: 240, 60: 240, 240: 1440}          # Pine: tf<=5 -> 60; <=60 -> 240; <=240 -> D

FIN_DEC = minuto("2018-12-22")                    # DECIDIR = [2010-01-01 (cripto: datos+calentamiento), 2018-12-22)


def ini_dec(m):
    return minuto("2010-01-01") if m not in CRIPTO else minuto("2017-08-17")


def periodo(e, m):
    """0 = fuera, 1 = DECIDIR, 2 = VALIDAR (2019..2022 con embargo 22-dic..1-ene), 3 = EXAMEN (no se usa aquí)."""
    e = np.asarray(e)
    out = np.zeros(e.shape, np.int8)
    out[(e >= ini_dec(m)) & (e < FIN_DEC)] = 1
    for Y in (2019, 2020, 2021, 2022):
        out[(e >= minuto(f"{Y}-01-02")) & (e < minuto(f"{Y}-12-22"))] = 2
    return out


def cargar_vol(m, t):
    """Volumen por minuto alineado con t (solo cripto); None para forex."""
    if m not in CRIPTO:
        return None
    z = np.load(f"{TRAB}/vol_{m}.npz")
    tv, v = z["t"], z["v"]
    k = np.searchsorted(tv, t)
    k = np.minimum(k, len(tv) - 1)
    out = np.where(tv[k] == t, v[k], np.nan)
    return out


# ------------------------------------------------------------------ indicadores con la semántica de Pine
def rma(x, n):
    """ta.rma: na hasta tener n valores; semilla = SMA de los n primeros; luego alpha = 1/n."""
    x = np.asarray(x, float)
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    a = 1.0 / n
    s = x[:n].mean()
    out[n - 1] = s
    for i in range(n, len(x)):
        s = a * x[i] + (1 - a) * s
        out[i] = s
    return out


def ema(x, n):
    """ta.ema: na hasta n valores no-na consecutivos; semilla = SMA; alpha = 2/(n+1). (IMPL: semilla SMA; con
    el calentamiento de >= 1000 velas la diferencia con otras semillas es < 0,03 % del valor.)"""
    x = np.asarray(x, float)
    out = np.full(len(x), np.nan)
    ok = np.nonzero(~np.isnan(x))[0]
    if len(ok) < n:
        return out
    i0 = ok[0]
    a = 2.0 / (n + 1)
    s = x[i0:i0 + n].mean()
    out[i0 + n - 1] = s
    for i in range(i0 + n, len(x)):
        s = a * x[i] + (1 - a) * s
        out[i] = s
    return out


def sma(x, n):
    return pd.Series(np.asarray(x, float)).rolling(n).mean().values      # na si hay na en la ventana (como Pine)


def atr_pine(H, L, C, n=14):
    Cp = np.r_[np.nan, C[:-1]]
    tr = np.maximum(H - L, np.maximum(np.abs(H - Cp), np.abs(L - Cp)))
    tr[0] = H[0] - L[0]                                                   # ta.tr(true)
    return rma(tr, n)


# ------------------------------------------------------------------ velas
def velas(d, tf, vol=None, minc=None):
    """Velas de tf minutos desde 1m. 4H y D con desfase de 120 min (corte 22 UTC)."""
    t = d["t"]
    off = 120 if tf in (240, 1440) else 0
    b = (t + off) // tf
    u, i0, n = np.unique(b, return_index=True, return_counts=True)
    i1 = i0 + n
    V = {"ini": u * tf - off, "O": d["o"][i0], "H": np.maximum.reduceat(d["h"], i0),
         "L": np.minimum.reduceat(d["l"], i0), "C": d["c"][i1 - 1], "n": n, "i0": i0, "i1": i1}
    if vol is not None:
        vv = np.where(np.isnan(vol), 0.0, vol)
        V["V"] = np.add.reduceat(vv, i0)
    mc = MINC[tf] if minc is None else minc
    ok = n >= mc
    V = {k: v[ok] for k, v in V.items()}
    V["fin"] = V["ini"] + tf
    V["incompletas"] = int((~ok).sum())
    return V


def velas_diarias(d, m):
    """Diaria con corte 22 UTC y domingo de forex sumado al lunes (base.clave_dia); >= 300 minutos."""
    t = d["t"]
    k = clave_dia(t, m)
    u, i0, n = np.unique(k, return_index=True, return_counts=True)
    i1 = i0 + n
    D = {"ini": t[i0], "C": d["c"][i1 - 1], "n": n, "fin": u * 1440 - 120 + 1440}
    # fin = 22:00 UTC del día clave (el día clave D va de D-1 22:00 a D 22:00)
    ok = n >= 300
    return {k_: v[ok] for k_, v in D.items()}


def htf_up(d, m, V, tf):
    """Para cada vela del gráfico: close[1] > ema(close,50)[1] de la temporalidad mayor, con lookahead_on
    (= vela mayor ANTERIOR a la que contiene la vela del gráfico; nunca la que está en curso).
    Devuelve (htfC, htfE, htfUp) por vela del gráfico."""
    htf = HTF_AUTO[tf]
    if htf == 240:
        Hh = velas(d, 240)
        hfin = Hh["fin"]
        cont_ini = (V["ini"] + 120) // 240 * 240 - 120        # inicio de la 4H que contiene la vela del gráfico
    else:
        Hh = velas_diarias(d, m)
        hfin = Hh["fin"]
        cont_ini = (clave_dia(V["ini"], m) * 1440 - 120)       # inicio (22 UTC del día anterior) del día que la contiene
    hc = Hh["C"]
    he = ema(hc, 50)
    j = np.searchsorted(hfin, cont_ini, side="right") - 1    # última vela mayor cerrada con fin <= inicio de la actual
    C1 = np.where(j >= 0, hc[np.maximum(j, 0)], np.nan)
    E1 = np.where(j >= 0, he[np.maximum(j, 0)], np.nan)
    up = C1 > E1                                             # na -> False (en Pine na > x es false -> c5S = true)
    return C1, E1, up


def preparar(m, tf_nombre, desde=None, hasta=CORTE_NO_EXAMEN):
    """Carga 1m [desde, hasta) y construye velas + indicadores del gráfico. Devuelve (d, V)."""
    tf = TFS[tf_nombre]
    d = cargar(m, hasta)
    if desde is not None:
        k = int(np.searchsorted(d["t"], desde))
        d = {x: v[k:] for x, v in d.items()}
    vol = cargar_vol(m, d["t"])
    V = velas(d, tf, vol)
    V["atr"] = atr_pine(V["H"], V["L"], V["C"], 14)
    C = V["C"]
    V["fast"] = ema(ema(C, 13), 8)
    V["slow"] = ema(ema(C, 200), 2)
    V["ema144"] = ema(C, 144)
    if "V" in V:
        V["avgVol"] = sma(V["V"], 20)
    V["htfC"], V["htfE"], V["htfUp"] = htf_up(d, m, V, tf)
    V["tf"] = tf
    V["m"] = m
    return d, V
