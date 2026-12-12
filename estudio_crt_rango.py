# -*- coding: utf-8 -*-
"""
📦 CRT CON EL PROCEDIMIENTO DEL USUARIO (12-dic-2026): "primero busco el RANGO (en 4H, 12H, 1 día o 2 días) · segundo
el BIAS, que me da la dirección hacia dónde va el precio · busco en temporalidad el tipo de entrada · y por último
busco CONFIRMACIÓN en 15 minutos o 5 minutos".

  1 · RANGO  : la vela madre de 4H, 12H, 1D o 2D (alineadas al día de Nueva York, 17:00): su máximo y su mínimo.
  2 · BIAS   : en la vela SIGUIENTE el precio barre un extremo del rango (saca la liquidez) → la dirección es hacia el
               extremo OPUESTO (el DOL). 'barrido' = solo eso · 'barrido + tendencia' = además a favor de la tendencia
               DIARIA (el día anterior cerró por encima / debajo de su EMA 20 diaria).
  3 · ENTRADA: 'regreso al rango' = una vela de 15m cierra otra vez DENTRO del rango tras barrer (turtle soup) ·
               'barrido' = la vela de 15m que barre.
  4 · CONFIRMACIÓN en 15m o 5m: la prueban todos los modos de estudio_confirmaciones (fuerte, MSS, con paciencia
               durante toda la vela del rango, en 15m o en 5m).
  STOP tras el extremo del barrido (−0,1 ATR o −1 ATR) · OBJETIVO: el extremo opuesto del rango (DOL) o su 50 % ·
  se cierra al terminar la vela del rango siguiente si no tocó nada. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15

CORTE = pd.Timestamp("2026-04-01", tz="UTC")
RANGOS = ("4H", "12H", "1D", "2D")


def preparar(df, sp):
    M = e15.preparar(df, sp)
    x = df.index.tz_convert("America/New_York").tz_localize(None) - pd.Timedelta(hours=17)
    dias = ((x - pd.Timestamp("2000-01-01")) // pd.Timedelta(days=1)).to_numpy()
    hrs = x.hour.to_numpy()
    blq = {"4H": dias * 6 + hrs // 4, "12H": dias * 2 + hrs // 12, "1D": dias, "2D": dias // 2}
    cd_ = pd.Series(M["c"]).groupby(dias).last()
    e20 = cd_.ewm(span=20, adjust=False).mean()
    td = np.sign(cd_ - e20).shift(1)                       # tendencia del día ANTERIOR (sin mirar el futuro)
    M["tend_d"] = td.reindex(dias).fillna(0).to_numpy()
    h, l = M["h"], M["l"]
    for k, b in blq.items():
        cambio = np.r_[True, b[1:] != b[:-1]]
        ini = np.nonzero(cambio)[0]
        M["ini_" + k] = ini
        M["fin_" + k] = np.r_[ini[1:], len(b)]
        M["H_" + k] = np.maximum.reduceat(h, ini)
        M["L_" + k] = np.minimum.reduceat(l, ini)
    return M


def senales(M, rango, bias, entrada, tp, stop):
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
                else:
                    continue
                if entrada == "barrido":
                    j = k
                else:
                    continue
            else:
                ext = min(ext, l[k]) if d > 0 else max(ext, h[k])
                if (h[k] > H) if d > 0 else (l[k] < L):          # barrió los dos lados: no es CRT limpio
                    break
                if not ((c[k] > L) if d > 0 else (c[k] < H)):
                    continue
                j = k
            if bias == "barrido + tendencia" and tend[j] != d:
                break
            obj = H if d > 0 else L
            if tp == "50 %":
                obj = (H + L) / 2
            sl = ext - d * (0.1 if stop == "tras el barrido" else 1.0) * a[j]
            if (obj - c[j]) * d <= 0 or (c[j] - sl) * d <= 0:
                break
            ent.append((j, d, sl, obj, max(int(e - j - 1), 1), None, None))
            break
    return ent


GRID = list(itertools.product(RANGOS, ["barrido", "barrido + tendencia"], ["regreso al rango", "barrido"],
                              ["opuesto (DOL)", "50 %"], ["tras el barrido", "1 ATR"]))
BASE = ("1D", "barrido", "regreso al rango", "opuesto (DOL)", "tras el barrido")
