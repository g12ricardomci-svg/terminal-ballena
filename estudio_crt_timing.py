# -*- coding: utf-8 -*-
"""
⏱️ CRT "TIMING" (video de StreetPips que mandó el usuario, 12-dic-2026: "CRT estrategia rentable forex paso a paso").
  1) BIAS en DIARIO: si la vela de ayer CIERRA con el cuerpo por encima del máximo de anteayer → hoy se busca llegar al
     MÁXIMO DE AYER (TP del día). Al revés para ventas. Si no, no hay día.
  2) TIMING en H1 / H4 (hora Nueva York): aperturas de H4 a la 1:00, 5:00 y 9:00 a. m. (Londres y Nueva York, hasta la
     1:00 p. m.). En los primeros 15 minutos de la vela, el precio debe abrir EN CONTRA (manipulación: hace el mínimo de
     la vela si el bias es alcista). Variante: además debe barrer el mínimo de la vela anterior.
  3) CONFIRMACIÓN en M5 (para H1) o M15 (para H4): ruptura de estructura (cierre por encima del último alto antes del
     mínimo) o cierre de vuelta por encima de la apertura. Entrada al cierre de esa vela, SL debajo del mínimo creado.
     Solo se toma si el TP del día da al menos 1:3 (variantes 1:2 y 1:1).
  Gestión: TP = máximo de ayer (o 1:3 fijo) · variante "BE 1R" (SL a la entrada al ir 1R a favor) · todo se cierra a las
  5:00 p. m. de Nueva York (fin del día de forex). Datos ya cerrados, sin mirar el futuro. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15

CORTE = pd.Timestamp("2026-04-01", tz="UTC")
DESDE = pd.Timestamp("2025-12-01", tz="UTC")           # solo se juzga 2026: no hace falta mirar más atrás
VELA = {"H1": (12, list(range(1, 13)), 1), "H4": (48, [1, 5, 9], 3)}   # (velas de 5m, horas de apertura NY, paso conf.)


def preparar5(M):
    """M = velas de 5m ya preparadas (e15.preparar / menor). Añade hora NY, día de forex y el bias diario."""
    t = pd.DatetimeIndex(M["t"])
    ny = t.tz_convert("America/New_York").tz_localize(None)
    dia = (ny - pd.Timedelta(hours=17)).floor("D")      # el día de forex cierra a las 5:00 p. m. NY
    df = pd.DataFrame({"h": M["h"], "l": M["l"], "c": M["c"]}, index=dia)
    D = df.groupby(level=0).agg(h=("h", "max"), l=("l", "min"), c=("c", "last"))
    bias = np.where(D.c.shift(1) > D.h.shift(2), 1, np.where(D.c.shift(1) < D.l.shift(2), -1, 0))
    obj = np.where(bias > 0, D.h.shift(1), np.where(bias < 0, D.l.shift(1), np.nan))
    sD = pd.DataFrame({"b": bias, "o": obj}, index=D.index).reindex(dia)
    M["ny_h"], M["ny_m"] = ny.hour.to_numpy(), ny.minute.to_numpy()
    M["bias"], M["obj"] = sD.b.fillna(0).to_numpy().astype(int), sD.o.to_numpy()
    nd = np.r_[np.flatnonzero(np.diff(dia.asi8)) + 1, len(t)]            # primera vela del día siguiente
    M["fin_dia"] = nd[np.searchsorted(nd, np.arange(len(t)), side="right")]
    g = pd.DataFrame({"h": M["h"], "l": M["l"]}).groupby(dia.asi8)
    M["dh"], M["dl"] = g.h.cummax().to_numpy(), g.l.cummin().to_numpy()   # máximo/mínimo de HOY hasta cada vela
    M["_crudas"] = {}
    return M


def _crudas(M, vela, manip, conf):
    """Señales sin filtro de R:R → [(j, d, ext, obj, fin_dia)]. Se calculan UNA vez por (vela, manip, conf)."""
    k = (vela, manip, conf)
    if k in M["_crudas"]:
        return M["_crudas"][k]
    h, l, c, o = M["h"], M["l"], M["c"], M["o"]
    P, horas, paso = VELA[vela]
    ini = np.flatnonzero(np.isin(M["ny_h"], horas) & (M["ny_m"] == 0) & (M["t"] >= DESDE))
    out, hecho = [], {}
    for t0 in ini:
        d, T = M["bias"][t0], M["obj"][t0]
        if d == 0 or not T == T or t0 < P or t0 + P > len(c):
            continue
        dk = M["fin_dia"][t0]
        if hecho.get(dk):                               # el TP del día ya se cumplió: no hay más que buscar
            continue
        if (M["dh"][t0 - 1] >= T) if d > 0 else (M["dl"][t0 - 1] <= T):
            hecho[dk] = True
            continue
        O = o[t0]
        if not ((c[t0 + 2] < O) if d > 0 else (c[t0 + 2] > O)):           # 15 min: abre EN CONTRA del bias
            continue
        prev = l[t0 - P:t0].min() if d > 0 else h[t0 - P:t0].max()
        ext, kext, barrio = None, t0, False
        for b in range(t0, t0 + P - paso, paso):         # velas de confirmación (M5 o M15) dentro de la vela H1/H4
            hb, lb, cb = h[b:b + paso].max(), l[b:b + paso].min(), c[b + paso - 1]
            if (hb >= T) if d > 0 else (lb <= T):
                break
            nuevo = ext is None or ((lb < ext) if d > 0 else (hb > ext))
            if nuevo:
                ext, kext = (lb if d > 0 else hb), b
                barrio = barrio or ((ext < prev) if d > 0 else (ext > prev))
                continue
            if b + paso - 1 < t0 + 2:                    # los 15 min aún no cierran: no se confirma antes
                continue
            if manip == "barre la vela anterior" and not barrio:
                continue
            if conf == "MSS":
                ref = h[t0:kext + paso].max() if d > 0 else l[t0:kext + paso].min()   # el alto antes del mínimo
                if kext == t0:
                    ref = h[kext:kext + paso].max() if d > 0 else l[kext:kext + paso].min()
            else:                                                                   # vuelve sobre la apertura
                ref = O
            if (cb > ref) if d > 0 else (cb < ref):
                out.append((b + paso - 1, d, ext, T, dk))
                break
    M["_crudas"][k] = out
    return out


def senales(M, vela, manip, conf, rr, tp, gest):
    c, a = M["c"], M["atr"]
    ent = []
    for j, d, ext, T, dk in _crudas(M, vela, manip, conf):
        sl = ext - d * 0.1 * a[j]
        r = (c[j] - sl) * d
        if r <= 0 or (T - c[j]) * d < rr * r:
            continue
        obj = T if tp == "máximo de ayer" else c[j] + d * 3 * r
        ent.append((j, d, sl, obj, max(int(dk - j - 1), 1), gest, None))
    return ent


def _sim(h, l, c, i, d, sl, tp, coste, maxb, be):
    r = abs(c[i] - sl)
    fin = min(len(c), i + 1 + maxb)
    s = sl
    for j in range(i + 1, fin):
        if (l[j] <= s) if d > 0 else (h[j] >= s):
            return d * (s - c[i]) / r - coste / r, j
        if (h[j] >= tp) if d > 0 else (l[j] <= tp):
            return abs(tp - c[i]) / r - coste / r, j
        if be and ((h[j] >= c[i] + r) if d > 0 else (l[j] <= c[i] - r)):
            s = c[i]                                    # 1R a favor → SL a la entrada (desde la vela siguiente)
    if fin - i - 1 < maxb:
        return None
    return d * (c[fin - 1] - c[i]) / r - coste / r, fin - 1


def correr(M, ent):
    h, l, c, a = M["h"], M["l"], M["c"], M["atr"]
    out, libre = [], -1
    for i, d, sl, tp, maxb, gest, _ in ent:
        if i <= libre or a[i] <= 0:
            continue
        coste = M["sp"] + e15.SLIP * a[i]
        s = _sim(h, l, c, i, d, sl, tp, coste, maxb, gest == "BE 1R")
        if s is None:
            continue
        r, j = s
        rr, rt = abs(c[i] - sl), abs(tp - c[i])
        z = _sim(h, l, c, i, -d, c[i] + d * rr, c[i] - d * rt, coste, j - i, gest == "BE 1R")
        out.append((M["t"][i], r, r if z is None else z[0]))
        libre = j
    return out


GRID = list(itertools.product(["H1", "H4"], ["abre en contra (15 min)", "barre la vela anterior"],
                              ["MSS", "vuelve sobre la apertura"], [3, 2, 1], ["máximo de ayer", "1:3 fijo"],
                              ["aguantar", "BE 1R"]))
BASE = ("H1", "abre en contra (15 min)", "MSS", 3, "máximo de ayer", "BE 1R")      # lo que hace en el video
