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


def bias_jefa(M5, M15):
    """Pedido del usuario: "une el CRT que ya teníamos con este". La dirección y el TP salen del CRT 2D de la jefa
    (barrido del rango de 2 días + cierre de vuelta + estructura 4H/1H en zona, regla C2 actual); el timing del video
    pone la entrada. Vale desde el cierre de la vela de 15m que confirma el CRT hasta que toca el TP o acaba el bloque."""
    import estudio_crt_v2 as v2
    b, o = np.zeros(len(M5["t"]), int), np.full(len(M5["t"]), np.nan)
    t5 = pd.DatetimeIndex(M5["t"]).asi8
    t15 = pd.DatetimeIndex(M15["t"]).asi8
    h, l = M15["h"], M15["l"]
    for j, d, sl, obj, maxb, _, _ in v2.senales(M15, "2D", "estructura 4H + 1H en zona", "opuesto (DOL)",
                                                 "último alto 10"):
        fin = min(j + maxb + 1, len(t15))
        for k in range(j + 1, fin):                     # se apaga al tocar el TP
            if (h[k] >= obj) if d > 0 else (l[k] <= obj):
                fin = k
                break
        a_ = np.searchsorted(t5, t15[j] + 15 * 60 * 10 ** 9)
        z_ = np.searchsorted(t5, t15[fin - 1] + 15 * 60 * 10 ** 9) if fin < len(t15) else len(t5)
        b[a_:z_], o[a_:z_] = d, obj
    return b, o


def preparar5(M, M15=None):
    """M = velas de 5m ya preparadas (e15.preparar / menor). Añade hora NY, día de forex y el bias diario."""
    t = pd.DatetimeIndex(M["t"])
    ny = t.tz_convert("America/New_York").tz_localize(None)
    dia = (ny - pd.Timedelta(hours=17)).floor("D")      # el día de forex cierra a las 5:00 p. m. NY
    df = pd.DataFrame({"h": M["h"], "l": M["l"], "c": M["c"]}, index=dia)
    D = df.groupby(level=0).agg(h=("h", "max"), l=("l", "min"), c=("c", "last"))
    bias = np.where(D.c.shift(1) > D.h.shift(2), 1, np.where(D.c.shift(1) < D.l.shift(2), -1, 0))
    obj = np.where(bias > 0, D.h.shift(1), np.where(bias < 0, D.l.shift(1), np.nan))
    # variante "color de ayer" (pedido del usuario: "que dé una diaria o dos"): si no hay cierre fuera, manda el color
    # de la vela de ayer (verde → compras hacia el máximo de ayer · roja → ventas hacia el mínimo de ayer)
    col = np.sign(D.c.shift(1) - D.c.shift(2)).fillna(0).to_numpy()
    b2 = np.where(bias != 0, bias, col)
    o2 = np.where(b2 > 0, D.h.shift(1), np.where(b2 < 0, D.l.shift(1), np.nan))
    sD = pd.DataFrame({"b": bias, "o": obj, "b2": b2, "o2": o2}, index=D.index).reindex(dia)
    M["bias"], M["obj"] = sD.b.fillna(0).to_numpy().astype(int), sD.o.to_numpy()
    M["bias_c"], M["obj_c"] = sD.b2.fillna(0).to_numpy().astype(int), sD.o2.to_numpy()
    if M15 is not None:
        M["bias_j"], M["obj_j"] = bias_jefa(M, M15)
        ok = (M["bias_j"] == M["bias"]) & (M["bias_j"] != 0)          # los dos de acuerdo (TP = el del CRT)
        M["bias_jv"], M["obj_jv"] = np.where(ok, M["bias_j"], 0), np.where(ok, M["obj_j"], np.nan)
    M["ny_h"], M["ny_m"] = ny.hour.to_numpy(), ny.minute.to_numpy()
    nd = np.r_[np.flatnonzero(np.diff(dia.asi8)) + 1, len(t)]            # primera vela del día siguiente
    M["fin_dia"] = nd[np.searchsorted(nd, np.arange(len(t)), side="right")]
    g = pd.DataFrame({"h": M["h"], "l": M["l"]}).groupby(dia.asi8)
    M["dh"], M["dl"] = g.h.cummax().to_numpy(), g.l.cummin().to_numpy()   # máximo/mínimo de HOY hasta cada vela
    M["_crudas"] = {}
    # EMA 200 de 1H y de 4H con velas YA cerradas (pedido: "la tendencia la manda la temporalidad mayor")
    cs = pd.Series(M["c"], index=t)
    for nom, regla in (("ema1h", "1h"), ("ema4h", "4h")):
        cc = cs.resample(regla, label="left", closed="left").last().dropna()
        e = cc.ewm(span=200, adjust=False).mean()
        e.index = e.index + pd.Timedelta(regla)        # se conoce al CIERRE de esa vela
        M[nom] = e.reindex(t, method="ffill").to_numpy()
    # dirección = TENDENCIA (pedido: "que busque entradas con la tendencia"): precio arriba de la EMA 200 de 1H Y de 4H
    # → compras; abajo de las dos → ventas. TP = máximo/mínimo de ayer si queda por delante; si no, el de 5 días; si
    # tampoco, 1:3 fijo.
    c = M["c"]
    bt = np.where((c > M["ema1h"]) & (c > M["ema4h"]), 1, np.where((c < M["ema1h"]) & (c < M["ema4h"]), -1, 0))
    D5h = D.h.shift(1).rolling(5).max().reindex(dia).to_numpy()
    D5l = D.l.shift(1).rolling(5).min().reindex(dia).to_numpy()
    yh, yl = D.h.shift(1).reindex(dia).to_numpy(), D.l.shift(1).reindex(dia).to_numpy()
    ot = np.where(bt > 0, np.where(yh > c, yh, np.where(D5h > c, D5h, np.nan)),
                  np.where(bt < 0, np.where(yl < c, yl, np.where(D5l < c, D5l, np.nan)), np.nan))
    M["bias_t"], M["obj_t"] = bt.astype(int), ot
    return M


def _crudas(M, vela, manip, conf, bias="cierre fuera (video)", horario="Londres + NY (video)"):
    """Señales sin filtro de R:R → [(j, d, ext, obj, fin_dia)]. Se calculan UNA vez por (vela, manip, conf)."""
    k = (vela, manip, conf, bias, horario)
    if k in M["_crudas"]:
        return M["_crudas"][k]
    h, l, c, o = M["h"], M["l"], M["c"], M["o"]
    P, horas, paso = VELA[vela]
    if horario == "todo el día":                       # mercados 24 h (cripto, oro): también Asia y la tarde
        horas = [x for x in range(24) if x not in (16, 17)] if vela == "H1" else [21, 1, 5, 9, 13]
    BI, OB = {"cierre fuera (video)": ("bias", "obj"), "color de ayer": ("bias_c", "obj_c"),
              "CRT 2D (jefa)": ("bias_j", "obj_j"), "CRT 2D + cierre fuera": ("bias_jv", "obj_jv"),
              "tendencia EMA 200 1H/4H": ("bias_t", "obj_t")}[bias]
    if BI not in M:
        M["_crudas"][k] = []
        return []
    BI, OB = M[BI], M[OB]
    ini = np.flatnonzero(np.isin(M["ny_h"], horas) & (M["ny_m"] == 0) & (M["t"] >= DESDE))
    out, hecho = [], {}
    for t0 in ini:
        d, T = BI[t0], OB[t0]
        libre_T = bias == "tendencia EMA 200 1H/4H"     # en tendencia el TP puede faltar → 1:3 fijo
        if d == 0 or (not T == T and not libre_T) or t0 < P or t0 + P > len(c):
            continue
        dk = M["fin_dia"][t0]
        if hecho.get(dk):                               # el TP del día ya se cumplió: no hay más que buscar
            continue
        mismo = M["fin_dia"][t0 - 1] == dk               # la vela anterior es de HOY
        if mismo and ((M["dh"][t0 - 1] >= T) if d > 0 else (M["dl"][t0 - 1] <= T)):
            hecho[dk] = True
            continue
        O = o[t0]
        if not ((c[t0 + 2] < O) if d > 0 else (c[t0 + 2] > O)):           # 15 min: abre EN CONTRA del bias
            continue
        prev = l[t0 - P:t0].min() if d > 0 else h[t0 - P:t0].max()
        ext, kext, barrio = None, t0, False
        for b in range(t0, t0 + P - paso, paso):         # velas de confirmación (M5 o M15) dentro de la vela H1/H4
            hb, lb, cb = h[b:b + paso].max(), l[b:b + paso].min(), c[b + paso - 1]
            if T == T and ((hb >= T) if d > 0 else (lb <= T)):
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


def senales(M, vela, manip, conf, rr, tp, gest, bias="cierre fuera (video)", horario="Londres + NY (video)",
            ema=False):
    c, a = M["c"], M["atr"]
    ent = []
    for j, d, ext, T, dk in _crudas(M, vela, manip, conf, bias, horario):
        sl = ext - d * 0.1 * a[j]
        r = (c[j] - sl) * d
        if ema and ((c[j] - M["ema1h"][j]) * d <= 0 or (c[j] - M["ema4h"][j]) * d <= 0):   # a favor de EMA 200 1H y 4H
            continue
        if r <= 0 or (T == T and (T - c[j]) * d < rr * r):
            continue
        obj = T if tp == "máximo de ayer" and T == T else c[j] + d * 3 * r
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
                              ["aguantar", "BE 1R"], ["cierre fuera (video)", "color de ayer", "CRT 2D (jefa)",
                                                                 "CRT 2D + cierre fuera", "tendencia EMA 200 1H/4H"],
                              ["Londres + NY (video)", "todo el día"]))
BASE = ("H1", "abre en contra (15 min)", "MSS", 3, "máximo de ayer", "BE 1R", "cierre fuera (video)",
        "Londres + NY (video)")                                                  # lo que hace en el video
MAS = ("H1", "abre en contra (15 min)", "MSS", 2, "máximo de ayer", "BE 1R", "color de ayer", "todo el día")
TENDENCIA = ("H1", "abre en contra (15 min)", "MSS", 2, "máximo de ayer", "BE 1R", "tendencia EMA 200 1H/4H",
             "todo el día")
UNIDO = ("H1", "abre en contra (15 min)", "MSS", 2, "máximo de ayer", "BE 1R", "CRT 2D (jefa)", "todo el día")


def por_dia(ops, M):
    """Operaciones por día de mercado (2026)."""
    dias = len(set(pd.DatetimeIndex(M["t"][M["t"] >= pd.Timestamp("2026-01-01", tz="UTC")]).normalize()))
    return len(ops) / max(dias, 1)
