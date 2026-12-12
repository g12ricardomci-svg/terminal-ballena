# -*- coding: utf-8 -*-
"""
📦 CRT v2 · CAMBIOS DEL USUARIO (12-dic-2026):
  · "el Stop loss por encima del último alto, para darle respeto al precio por si va ahí, me toma la liquidez y luego
    se da el movimiento" → SL más allá del último alto (venta) / bajo (compra) confirmado que quedó por encima / debajo
    del barrido (si está a más de medio rango, se queda tras la mecha).
  · "si la tendencia en 4 horas está bajista sólo búscame ventas, pero si la estructura llega a cambiar en 1 hora
    alcista me puede buscar compras, sólo si está en una buena zona de rechazo" → dirección = estructura de 4H; contra
    ella solo si la estructura de 1H ya cambió a favor Y el barrido llegó al último bajo (alto) de 4H.
  Estructura = el último alto/bajo confirmado (3 velas a cada lado) que una vela CIERRA rompiendo. Todo con datos ya
  cerrados (sin mirar el futuro). Mismo rango, entrada y confirmaciones que estudio_crt_rango. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_crt_rango as cr

CORTE = cr.CORTE


def _estructura(df, regla, n=3):
    o = df.resample(regla, label="left", closed="left").agg({"high": "max", "low": "min", "close": "last"}).dropna()
    h, l, c = o.high.to_numpy(), o.low.to_numpy(), o.close.to_numpy()
    est, zL, zH = np.zeros(len(o)), np.full(len(o), np.nan), np.full(len(o), np.nan)
    e, uH, uL, zl, zh = 0, np.nan, np.nan, np.nan, np.nan
    for i in range(len(o)):
        k = i - n                                       # el pivote k se confirma al cerrar la vela i
        if k >= n:
            if h[k] == h[k - n:i + 1].max():
                uH, zh = h[k], h[k]
            if l[k] == l[k - n:i + 1].min():
                uL, zl = l[k], l[k]
        if uH == uH and c[i] > uH:
            e, uH = 1, np.nan
        if uL == uL and c[i] < uL:
            e, uL = -1, np.nan
        est[i], zL[i], zH[i] = e, zl, zh
    fin = o.index + pd.Timedelta(regla)                 # se sabe al CIERRE de la vela de 4H / 1H
    return pd.DataFrame({"e": est, "zL": zL, "zH": zH}, index=fin)


def preparar(df, sp):
    M = cr.preparar(df, sp)
    cierre15 = df.index + pd.Timedelta("15min")
    for nom, regla in (("4", "4h"), ("1", "1h")):
        s = _estructura(df, regla).reindex(cierre15, method="ffill")
        M["e" + nom] = s.e.fillna(0).to_numpy()
        M["zL" + nom] = s.zL.to_numpy()
        M["zH" + nom] = s.zH.to_numpy()
    h, l = M["h"], M["l"]
    for n in (10, 20):                                  # altos/bajos de 15m confirmados (n velas a cada lado)
        ph, pl = [], []
        for k in range(n, len(h) - n):
            if h[k] == h[k - n:k + n + 1].max():
                ph.append((k + n, h[k]))
            if l[k] == l[k - n:k + n + 1].min():
                pl.append((k + n, l[k]))
        M[f"ph{n}"], M[f"pl{n}"] = ph, pl
    return M


def _stop_respeto(M, n, d, ext, j, alto):
    lista = M[f"ph{n}"] if d < 0 else M[f"pl{n}"]
    for kc, v in reversed(lista):                       # del más reciente al más viejo, ya confirmados
        if kc > j:
            continue
        if (v > ext) if d < 0 else (v < ext):
            return v if abs(v - ext) <= 0.5 * alto else ext
        if j - kc > 2000:
            break
    return ext


def senales(M, rango, bias, tp, stop):
    h, l, c, a, tend = M["h"], M["l"], M["c"], M["atr"], M["tend_d"]
    ini, fin, HH, LL = M["ini_" + rango], M["fin_" + rango], M["H_" + rango], M["L_" + rango]
    ent = []
    for q in range(1, len(ini)):
        s, e = ini[q], fin[q]
        H, L = HH[q - 1], LL[q - 1]
        if not (H > L) or e - s < 2:
            continue
        d, ext = 0, None
        for k in range(s, e - 1):
            if d == 0:
                if l[k] < L and h[k] <= H:
                    d, ext = 1, l[k]
                elif h[k] > H and l[k] >= L:
                    d, ext = -1, h[k]
                continue
            ext = min(ext, l[k]) if d > 0 else max(ext, h[k])
            if (h[k] > H) if d > 0 else (l[k] < L):
                break
            if not ((c[k] > L) if d > 0 else (c[k] < H)):
                continue
            j = k
            if bias == "tendencia diaria" and tend[j] != d:
                break
            if bias.startswith("estructura 4H"):
                ok = M["e4"][j] == d
                if not ok and bias == "estructura 4H + 1H en zona":
                    z = M["zL4"][j] if d > 0 else M["zH4"][j]
                    ok = M["e1"][j] == d and z == z and ((ext <= z) if d > 0 else (ext >= z))
                if not ok:
                    break
            obj = (H + L) / 2 if tp == "50 %" else (H if d > 0 else L)
            base = ext if stop == "tras el barrido" else _stop_respeto(M, 10 if stop.endswith("10") else 20, d, ext, j,
                                                                        H - L)
            sl = base - d * 0.1 * a[j]
            if (obj - c[j]) * d <= 0 or (c[j] - sl) * d <= 0:
                break
            ent.append((j, d, sl, obj, max(int(e - j - 1), 1), None, None))
            break
    return ent


GRID = list(itertools.product(["2D", "1D"], ["tendencia diaria", "estructura 4H", "estructura 4H + 1H en zona"],
                              ["opuesto (DOL)", "50 %"], ["tras el barrido", "último alto 10", "último alto 20"]))
BASE = ("2D", "estructura 4H + 1H en zona", "opuesto (DOL)", "último alto 10")
ACTUAL = ("2D", "tendencia diaria", "opuesto (DOL)", "tras el barrido")       # lo que corre hoy en la jefa (C2)
