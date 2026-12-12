# -*- coding: utf-8 -*-
"""
🎯 CRT CON BIAS + DOL (pedido del usuario, 12-dic-2026: "recuerda el CRT: se busca el DOL y el bias para la dirección
y adónde va a llegar; busca todas las confirmaciones de llegar al DOL a través del bias").

  BIAS (dirección del día, día de Nueva York 17:00 → 17:00; A = anteayer, B = ayer):
    · 'cierre fuera'  : B cierra por ENCIMA del máximo de A → compras (por debajo del mínimo → ventas)
    · 'barrido'       : B barre el mínimo de A y cierra DENTRO del rango de A → compras (al revés: ventas)
    · 'cualquiera'    : cualquiera de las dos
    · 'semanal'       : lo mismo con velas SEMANALES (la semana pasada cierra fuera de la anterior)
  DOL (draw on liquidity = adónde va a llegar; el primer nivel de liquidez a favor del bias):
    · 'PDH/PDL'       : máximo (compras) / mínimo (ventas) de ayer
    · 'rango A-B'     : el extremo del rango de las dos velas (máx de A y B)
    · 'PWH/PWL'       : máximo / mínimo de la semana pasada
    · 'más cercana'   : la liquidez más cercana a favor (de PDH, máx de A, PWH) que todavía no se tomó
    · 'más lejana'    : la más lejana
  ENTRADA: en el día del bias, dentro del bloque de horas, el precio va EN CONTRA (manipulación):
    · 'bajo apertura' : la vela cae bajo la apertura del día (descuento) y hace un mínimo nuevo del día
    · '+ barre 4H'    : además barre el mínimo de la vela de 4H anterior
    · 'AMD Asia'      : Power of 3 (pedido: "acumulación, manipulación y distribución van con el CRT"): ACUMULACIÓN = el
                        rango de Asia (20:00-00:00 NY) · MANIPULACIÓN = después de las 00:00 barre el mínimo de Asia (y
                        está bajo la apertura del día) · DISTRIBUCIÓN = la operación hacia el DOL
    · 'AMD rango'     : ACUMULACIÓN = las 8 velas previas en un rango estrecho (≤ 2 ATR) · MANIPULACIÓN = barre su mínimo
                        bajo la apertura del día · DISTRIBUCIÓN = hacia el DOL
  La vela que hace esa manipulación es la SEÑAL. Luego se prueban TODAS las confirmaciones (estudio_confirmaciones).
  STOP: bajo la vela de la señal (−0,1 ATR) o 1 ATR bajo su mínimo. OBJETIVO: el DOL (nivel fijo; tras confirmar debe
  quedar al menos a 1:1) o, en los modos '2R', 1:2 fijo. Cierre al final del día de Nueva York (17:00).
No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15

CORTE = pd.Timestamp("2026-04-01", tz="UTC")


def preparar(df, sp):
    M = e15.preparar(df, sp)
    ny = df.index.tz_convert("America/New_York").tz_localize(None)
    dia = (ny - pd.Timedelta(hours=17)).floor("D")
    sem = pd.DatetimeIndex(dia).to_period("W-SAT").start_time
    h4 = (ny - pd.Timedelta(hours=1)).floor("4h") + pd.Timedelta(hours=1)
    base = df.assign(dia=dia.values, sem=sem.values)
    D = base.groupby("dia").agg(o=("open", "first"), h=("high", "max"), l=("low", "min"), c=("close", "last"))
    W = base.groupby("sem").agg(o=("open", "first"), h=("high", "max"), l=("low", "min"), c=("close", "last"))
    A, B = D.shift(2), D.shift(1)
    WA, WB = W.shift(2), W.shift(1)
    D["fuera"] = np.where(B.c > A.h, 1, np.where(B.c < A.l, -1, 0))
    D["barrido"] = np.where((B.l < A.l) & (B.c > A.l) & (B.c < A.h), 1,
                            np.where((B.h > A.h) & (B.c < A.h) & (B.c > A.l), -1, 0))
    W["semanal"] = np.where(WB.c > WA.h, 1, np.where(WB.c < WA.l, -1, 0))
    D["Bh"], D["Bl"], D["Ah"], D["Al"] = B.h, B.l, A.h, A.l
    W["Wh"], W["Wl"] = WB.h, WB.l
    for k in ("fuera", "barrido", "Bh", "Bl", "Ah", "Al", "o"):
        M["D_" + k] = D[k].reindex(dia).to_numpy(float)
    for k in ("semanal", "Wh", "Wl"):
        M["W_" + k] = W[k].reindex(sem).to_numpy(float)
    hm = ny.hour * 60 + ny.minute
    asia = (hm >= 20 * 60)                                            # 20:00-00:00 NY (mismo día de NY: empieza 17:00)
    As = base[asia].groupby(base.dia[asia]).agg(h=("high", "max"), l=("low", "min"))
    M["asia_h"] = As.h.reindex(dia).to_numpy(float)
    M["asia_l"] = As.l.reindex(dia).to_numpy(float)
    M["h4"], M["dia_ny"] = h4.values, dia.values
    M["h4_hora"] = h4.hour.values
    M["ny_hm"] = ny.hour.values * 60 + ny.minute.values
    return M


def _bias(M, s, bias):
    if bias == "semanal":
        return M["W_semanal"][s]
    f, b = M["D_fuera"][s], M["D_barrido"][s]
    if bias == "cierre fuera":
        return f
    if bias == "barrido":
        return b
    return f if f != 0 else b


def _dol(M, s, d, precio, dol, maxmin_dia):
    up = d > 0
    cand = {"PDH/PDL": M["D_Bh" if up else "D_Bl"][s],
            "rango A-B": (max(M["D_Ah"][s], M["D_Bh"][s]) if up else min(M["D_Al"][s], M["D_Bl"][s])),
            "PWH/PWL": M["W_Wh" if up else "W_Wl"][s]}
    if dol in cand:
        v = cand[dol]
        return v if np.isfinite(v) and (v - maxmin_dia) * d > 0 else np.nan   # liquidez todavía no tomada hoy
    vivos = [v for v in (cand["PDH/PDL"], M["D_Ah" if up else "D_Al"][s], cand["PWH/PWL"])
             if np.isfinite(v) and (v - maxmin_dia) * d > 0 and (v - precio) * d > 0]
    if not vivos:
        return np.nan
    return (min(vivos) if up else max(vivos)) if dol == "más cercana" else (max(vivos) if up else min(vivos))


def senales(M, bias, dol, manip, bloques, stop):
    h, l, c, a = M["h"], M["l"], M["c"], M["atr"]
    n = len(c)
    ids = M["h4"]
    cambio = np.r_[True, ids[1:] != ids[:-1]]
    ini = np.nonzero(cambio)[0]
    fin = np.r_[ini[1:], n]
    dia = M["dia_ny"]
    dcam = np.r_[True, dia[1:] != dia[:-1]]
    dini = np.maximum.accumulate(np.where(dcam, np.arange(n), 0))      # primera vela del día de NY
    ent, usado = [], set()
    for q in range(1, len(ini)):
        s, e = ini[q], fin[q]
        if bloques != "todo el día" and M["h4_hora"][s] not in bloques:
            continue
        if dia[s] in usado:
            continue
        d = _bias(M, s, bias)
        if not np.isfinite(d) or d == 0:
            continue
        d = int(d)
        o_dia = M["D_o"][s]
        ps = ini[q - 1]
        prev_ext = l[ps:s].min() if d > 0 else h[ps:s].max()
        for k in range(s, e):
            d0 = dini[k]
            ext_dia = l[d0:k].min() if d > 0 and k > d0 else (h[d0:k].max() if k > d0 else np.nan)
            if not np.isfinite(ext_dia):
                continue
            nuevo = (l[k] < ext_dia) if d > 0 else (h[k] > ext_dia)
            descuento = (l[k] < o_dia) if d > 0 else (h[k] > o_dia)
            if not (nuevo and descuento):
                continue
            if manip == "+ barre 4H" and not ((l[k] < prev_ext) if d > 0 else (h[k] > prev_ext)):
                continue
            if manip == "AMD Asia":
                al, ah = M["asia_l"][k], M["asia_h"][k]
                if M["ny_hm"][k] >= 17 * 60 or not np.isfinite(al):      # solo después de cerrar Asia (00:00-17:00)
                    continue
                if not ((l[k] < al) if d > 0 else (h[k] > ah)):
                    continue
            if manip == "AMD rango":
                if k < 9:
                    continue
                hh, ll = h[k - 8:k].max(), l[k - 8:k].min()
                if hh - ll > 2 * a[k] or not ((l[k] < ll) if d > 0 else (h[k] > hh)):
                    continue
            tomado = h[d0:k + 1].max() if d > 0 else l[d0:k + 1].min()          # lo que el día ya alcanzó
            tp = _dol(M, s, d, c[k], dol, tomado)
            if not np.isfinite(tp) or (tp - c[k]) * d <= 0:
                break
            sl = (l[k] - 0.1 * a[k]) if d > 0 else (h[k] + 0.1 * a[k])
            if stop == "1 ATR":
                sl = (l[k] - a[k]) if d > 0 else (h[k] + a[k])
            faltan = ((17 * 60 - M["ny_hm"][k]) % (24 * 60)) // 15
            ent.append((k, d, sl, tp, max(int(faltan), 1), None, None))
            usado.add(dia[s])
            break
    return ent


BASE = ("cierre fuera", "PDH/PDL", "AMD Asia", (1, 5, 9), "vela de la señal")
GRID = list(itertools.product(["cierre fuera", "barrido", "cualquiera", "semanal"],
                              ["PDH/PDL", "rango A-B", "PWH/PWL", "más cercana", "más lejana"],
                              ["bajo apertura", "+ barre 4H", "AMD Asia", "AMD rango"], [(1, 5, 9), "todo el día"],
                              ["vela de la señal", "1 ATR"]))
