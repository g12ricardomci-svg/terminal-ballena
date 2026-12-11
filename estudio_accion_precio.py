# -*- coding: utf-8 -*-
"""
📙 TRES PDF MÁS DEL USUARIO (11-dic-2026): ACCIÓN DEL PRECIO. Las reglas que se pueden medir:
  PA1 "Riesgo micro y beneficio macro" (Rubén López, Traders' 09-2021): secuencia de la temporalidad MAYOR (máximos y
      mínimos crecientes) + retroceso en la menor + micro-ruptura a favor (cierre sobre el máximo de 5 velas).
      SL detrás de la micro-secuencia y TP 5R ("ratio 5/1") · o SL 2 ATR / TP 3R.
  PA2 Cambio de rol (capítulo 4 "Acción del precio" y el "Pull Back" de Admiral): rompe el máximo/mínimo de 20 velas,
      vuelve a probar el nivel roto en ≤ 10 velas y cierra de nuevo a favor → entrada.
  PA3 Fibonacci tras un movimiento AGRESIVO (Manual avanzado de Admiral Markets): impulso ≥ 4 ATR en ≤ 10 velas que hace
      máximo de 20 → compra en el retroceso (50 % o 61,8 %), SL en el 78,6 % o en el inicio del impulso, TP en el 100 %
      (el máximo del impulso). El manual entra en 3 tramos (38/50/62); aquí un solo tramo en el nivel (aproximación).
  Temporalidad mayor por múltiplos: 15m → 4H · 1H → diario · diario → semanal.
Mismo marco y MISMO PROTOCOLO que los libros de velas: 12 hermanas por regla (contexto × entrada × riesgo), Oro/BTC/ETH/
SOL 15m y 1H + 24 pares Forex diario, bloque viejo ≥ 60 % → trozos 3/4 → examen ciego Y pasado lejano, una vez.
Costes al doble. Gemela al azar. No envía nada.
"""
import numpy as np
import pandas as pd

import estudio_15m as e15
import estudio_libro_velas as lv
import estudio_retroceso as er

NOMS = ("PA1 Riesgo micro · beneficio macro", "PA2 Cambio de rol (vuelve a probar el nivel roto)",
        "PA3 Fibonacci tras movimiento agresivo")


def preparar(df, sp):
    M = er.preparar(df, sp)
    c, h, l = M["c"], M["h"], M["l"]
    cs, hs, ls = pd.Series(c), pd.Series(h), pd.Series(l)
    paso = df.index.to_series().diff().median()
    m = 16 if paso <= pd.Timedelta("15min") else 24 if paso <= pd.Timedelta("1h") else 5
    w = 10 * m
    hhA, hhB = hs.rolling(w).max(), hs.rolling(w).max().shift(w)
    llA, llB = ls.rolling(w).min(), ls.rolling(w).min().shift(w)
    M["macro"] = np.where((hhA > hhB) & (llA > llB), 1, np.where((hhA < hhB) & (llA < llB), -1, 0))
    e20 = cs.ewm(span=20, adjust=False).mean()
    M["mov"] = np.where((cs < e20) & (e20 < e20.shift(5)), -1, np.where((cs > e20) & (e20 > e20.shift(5)), 1, 0))
    M["e20"] = e20.to_numpy()
    M["P"] = {k: None for k in NOMS}
    return M


def _ctx_ok(M, ctx, i, d):
    if ctx == "libro":
        return M["macro"][i] == d
    if ctx.startswith("a favor"):
        return M["T_triple"][i] == d
    return True


def _pa1(M, ctx, ent, rg):
    c, h, l, o, a, e20 = M["c"], M["h"], M["l"], M["o"], M["atr"], M["e20"]
    N, out = len(c), []
    for i in range(30, N - 1):
        for d in (1, -1):
            br = c[i] > h[i - 5:i].max() if d > 0 else c[i] < l[i - 5:i].min()
            ret = (c[i - 10:i] < e20[i - 10:i]).any() if d > 0 else (c[i - 10:i] > e20[i - 10:i]).any()
            if not (br and ret) or not _ctx_ok(M, ctx, i, d):     # "libro" = secuencia mayor a favor
                continue
            j = i
            if ent == "con confirmación":
                j = i + 1
                if (c[j] - o[j]) * d <= 0:
                    continue
            if rg.startswith("SL tras"):
                ext = l[i - 5:j + 1].min() if d > 0 else h[i - 5:j + 1].max()
                sl = ext - d * 0.1 * a[j]
                r = (c[j] - sl) * d
                if not (0.3 * a[j] < r < 4 * a[j]):
                    continue
                tp = c[j] + d * 5 * r
            else:
                sl, tp = c[j] - d * 2 * a[j], c[j] + d * 6 * a[j]
            out.append((j, d, sl, tp, 192, None, None))
    return out


def _pa2(M, ctx, ent, rg):
    c, h, l, o, a = M["c"], M["h"], M["l"], M["o"], M["atr"]
    N, out = len(c), []
    hh = pd.Series(h).rolling(20).max().shift(1).to_numpy()
    ll = pd.Series(l).rolling(20).min().shift(1).to_numpy()
    nivel = {1: None, -1: None}
    for i in range(21, N - 1):
        for d in (1, -1):
            if (d > 0 and c[i] > hh[i] and c[i - 1] <= hh[i - 1]) or (d < 0 and c[i] < ll[i] and c[i - 1] >= ll[i - 1]):
                nivel[d] = (hh[i] if d > 0 else ll[i], i)
                continue
            if nivel[d] is None:
                continue
            L, b = nivel[d]
            if i - b > 10:
                nivel[d] = None
                continue
            toca = l[i] <= L + 0.2 * a[i] if d > 0 else h[i] >= L - 0.2 * a[i]
            if not (toca and (c[i] - L) * d > 0):
                continue
            nivel[d] = None
            if not _ctx_ok(M, ctx, i, d):
                continue
            j = i
            if ent == "con confirmación":
                j = i + 1
                if (c[j] - o[j]) * d <= 0:
                    continue
            if rg.startswith("SL tras"):
                ext = min(l[i], L) if d > 0 else max(h[i], L)
                sl = ext - d * 0.2 * a[j]
                r = (c[j] - sl) * d
                if not (0.3 * a[j] < r < 4 * a[j]):
                    continue
                tp = c[j] + d * 2 * r
            else:
                sl, tp = c[j] - d * 2 * a[j], c[j] + d * 6 * a[j]
            out.append((j, d, sl, tp, 96, None, None))
    return out


def _pa3(M, ctx, ent, rg):
    """ent: 'al cierre' = retroceso 50 % · 'con confirmación' = 61,8 %. rg: 'SL tras' = inicio del impulso · '2 ATR' = 78,6 %."""
    c, h, l, a = M["c"], M["h"], M["l"], M["atr"]
    N, out = len(c), []
    lev = 0.5 if ent == "al cierre" else 0.618
    imp = {1: None, -1: None}
    for i in range(21, N):
        for d in (1, -1):
            nuevo = h[i] >= h[i - 20:i].max() if d > 0 else l[i] <= l[i - 20:i].min()
            if nuevo:
                ini = l[i - 10:i + 1].min() if d > 0 else h[i - 10:i + 1].max()
                ext = h[i] if d > 0 else l[i]
                if abs(ext - ini) >= 4 * a[i]:
                    if imp[d] is None:
                        imp[d] = [ini, ext, i]
                    else:
                        imp[d][1], imp[d][2] = ext, i
                elif imp[d] is not None:
                    imp[d][1], imp[d][2] = (max(imp[d][1], ext), i) if d > 0 else (min(imp[d][1], ext), i)
                continue
            if imp[d] is None:
                continue
            ini, ext, b = imp[d]
            if i - b > 48:
                imp[d] = None
                continue
            nivel = ext - d * lev * abs(ext - ini)
            sl = ini - d * 0.1 * a[i] if rg.startswith("SL tras") else ext - d * 0.786 * abs(ext - ini)
            if (l[i] <= nivel if d > 0 else h[i] >= nivel):
                imp[d] = None
                if (c[i] - sl) * d <= 0.2 * a[i] or not _ctx_ok(M, ctx, i, d):
                    continue
                out.append((i, d, sl, ext, 96, None, None))
    return out


def ops(M, nom, ctx, ent, rg):
    f = {NOMS[0]: _pa1, NOMS[1]: _pa2, NOMS[2]: _pa3}[nom]
    return e15.correr(M, f(M, ctx, ent, rg))


if __name__ == "__main__":
    lv.preparar = preparar
    lv.ops = ops
    lv.main(titulo="📙 ACCIÓN DEL PRECIO · 3 reglas de los 3 PDF (macro/micro · cambio de rol · Fibonacci) · 12 hermanas cada una")
