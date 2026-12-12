# -*- coding: utf-8 -*-
"""
📦 CRT ESTILO STREETPIPS (12-dic-2026, el usuario compartió el método de Juan Sebastián Castro):
  1 · Vela 1 = RANGO (4H, 12H, diaria o la sesión de Asia): su máximo y mínimo con mechas.
  2 · Vela 2 = MANIPULACIÓN: supera UN extremo (turtle soup) y vuelve a cerrar DENTRO del rango.
        'vela de rango cierra dentro' = se espera el cierre de la vela 2 en SU temporalidad (como en las láminas) ·
        '15m cierra dentro' = basta una vela de 15m que vuelva a cerrar dentro.
  · Killzones: el barrido ocurre en Londres (2-5 am NY) o Nueva York (7-11 am NY) · o todo el día.
  · FVG: tras el barrido queda un hueco de valor (desplazamiento) a favor de la reversión · o sin exigirlo.
  · Bias: sin filtro · o a favor de la tendencia diaria (EMA 20 del día anterior).
  3 · Vela 3 = EXPANSIÓN hacia el 50 % (TP1) o el extremo opuesto (TP2). SL tras la mecha del barrido.
  El gatillo en 5m (CISD / MSS) lo ponen los modos de confirmación de estudio_confirmaciones. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_crt_rango as cr

CORTE = cr.CORTE
RANGOS = ("4H", "12H", "1D", "Asia")


def preparar(df, sp):
    M = cr.preparar(df, sp)
    ny = df.index.tz_convert("America/New_York")
    hh = ny.hour.to_numpy()
    M["kz"] = ((hh >= 2) & (hh < 5)) | ((hh >= 7) & (hh < 11))
    x = ny.tz_localize(None) - pd.Timedelta(hours=17)
    dias = ((x - pd.Timestamp("2000-01-01")) // pd.Timedelta(days=1)).to_numpy()
    xh = x.hour.to_numpy()
    asia = (xh >= 3) & (xh < 7)                 # 20:00-00:00 NY
    vent = (xh >= 8) & (xh < 17)                # 01:00-10:00 NY (Londres + Nueva York)
    lista = []
    h, l = M["h"], M["l"]
    for dd in np.unique(dias):
        ia = np.nonzero((dias == dd) & asia)[0]
        iv = np.nonzero((dias == dd) & vent)[0]
        if len(ia) < 8 or len(iv) < 8 or iv[-1] - iv[0] + 1 != len(iv):
            continue
        lista.append((h[ia].max(), l[ia].min(), iv[0], iv[-1] + 1))
    M["asia"] = lista
    return M


def _fvg(h, l, d, k0, j):
    for k in range(max(k0 + 2, 2), j + 1):
        if (l[k] > h[k - 2]) if d > 0 else (h[k] < l[k - 2]):
            return True
    return False


def _tp(H, L, d, tp):
    return (H + L) / 2 if tp == "50 %" else (H if d > 0 else L)


def senales(M, rango, gatillo, kz, fvg, bias, tp):
    h, l, c, a, tend, K = M["h"], M["l"], M["c"], M["atr"], M["tend_d"], M["kz"]
    ent = []

    def ok(d, k0, j, H, L, ext, maxb):
        if kz == "killzones" and not K[k0]:
            return
        if fvg == "con FVG" and not _fvg(h, l, d, k0, j):
            return
        if bias == "a favor de la tendencia" and tend[j] != d:
            return
        obj = _tp(H, L, d, tp)
        sl = ext - d * 0.1 * a[j]
        if (obj - c[j]) * d <= 0 or (c[j] - sl) * d <= 0:
            return
        ent.append((j, d, sl, obj, max(int(maxb), 1), None, None))

    if rango == "Asia":
        if gatillo != "15m cierra dentro":
            return []
        bloques = M["asia"]
    else:
        ini, fin, HH, LL = M["ini_" + rango], M["fin_" + rango], M["H_" + rango], M["L_" + rango]
        if gatillo == "vela de rango cierra dentro":
            for q in range(1, len(ini) - 1):
                s, e = ini[q], fin[q]
                H, L = HH[q - 1], LL[q - 1]
                if not (H > L) or e - s < 2:
                    continue
                cq = c[e - 1]
                if LL[q] < L and HH[q] <= H and cq > L:
                    d, ext = 1, LL[q]
                    k0 = s + int(np.argmax(l[s:e] < L))
                elif HH[q] > H and LL[q] >= L and cq < H:
                    d, ext = -1, HH[q]
                    k0 = s + int(np.argmax(h[s:e] > H))
                else:
                    continue
                ok(d, k0, e - 1, H, L, ext, fin[q + 1] - ini[q + 1])
            return ent
        bloques = [(HH[q - 1], LL[q - 1], ini[q], fin[q]) for q in range(1, len(ini))]
    for H, L, s, e in bloques:
        if not (H > L) or e - s < 2:
            continue
        d, ext, k0 = 0, None, None
        for k in range(s, e - 1):
            if d == 0:
                if l[k] < L and h[k] <= H:
                    d, ext, k0 = 1, l[k], k
                elif h[k] > H and l[k] >= L:
                    d, ext, k0 = -1, h[k], k
                else:
                    continue
            else:
                ext = min(ext, l[k]) if d > 0 else max(ext, h[k])
                if (h[k] > H) if d > 0 else (l[k] < L):          # barrió los dos lados: no es CRT limpio
                    break
            if (c[k] > L) if d > 0 else (c[k] < H):              # volvió a cerrar dentro (incluso la misma vela)
                ok(d, k0, k, H, L, ext, e - k - 1)
                break
    return ent


GRID = list(itertools.product(RANGOS, ["vela de rango cierra dentro", "15m cierra dentro"], ["killzones", "todo el día"],
                              ["con FVG", "sin FVG"], ["sin filtro", "a favor de la tendencia"], ["50 %", "opuesto (DOL)"]))
BASE = ("4H", "vela de rango cierra dentro", "killzones", "con FVG", "sin filtro", "opuesto (DOL)")
