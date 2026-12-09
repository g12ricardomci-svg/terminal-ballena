# -*- coding: utf-8 -*-
"""
BARRIDOS DE LIQUIDEZ (la "fuga" del algoritmo creador de mercado) y ¿EN CUANTAS VELAS LLEGA?  Precios reales, 1H.
El algoritmo empuja el precio a donde estan los stops (encima de maximos / debajo de minimos), los "caza" y vuelve.
Senal de barrido: la vela pasa el nivel con la mecha pero CIERRA de vuelta dentro -> operar hacia el otro lado.
  Niveles: maximo/minimo de 24 h y 72 h · maximo/minimo de AYER (PDH/PDL) · rango de Asia (0-7 UTC) en Londres/NY
  Tambien lo contrario (ruptura real: cierra FUERA -> seguirla), para comparar.
Para cada senal: R con SL detras de la mecha (+0,1 ATR), TP 2R, maximo 24 velas, spread descontado.
Y el RELOJ: % de veces que llega a +1 y +2 ATR y la MEDIANA de velas que tarda (tambien para el ⭐ COMBO).
Examen: hasta 2025 | 2026-1 | 2026-2. No envia nada.
"""
import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_combo2 as c2
from estudio_mercados import CANDIDATOS

CANDIDATOS.setdefault("Russell 2000 (US2000)", ("RTY=F", None, 0.01, 0.4))
MERC = ["NASDAQ 100 (NAS100)", "Dow Jones (US30)", "S&P 500 (US500)", "Oro (XAU)", "Russell 2000 (US2000)",
        "Bitcoin (BTC)", "EUR/USD"]
C1, C2 = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")
VENT = 32


def tramo(t):
    return 0 if t < C1 else (1 if t < C2 else 2)


def reloj(h, l, c, a, i, d, n=VENT):
    """Velas hasta tocar +1 y +2 ATR a favor (None si no llega en n velas)."""
    out = []
    for m in (1.0, 2.0):
        meta = c[i] + d * m * a[i]
        k = next((k - i for k in range(i + 1, min(i + n + 1, len(c))) if (h[k] >= meta if d > 0 else l[k] <= meta)),
                 None)
        out.append(k)
    return out


def operar(h, l, c, a, i, d, stop, sp, H=24, tp=2.0):
    riesgo = abs(c[i] - stop)
    if riesgo <= 0 or i + H >= len(c):
        return None, i
    meta = c[i] + d * tp * riesgo
    for k in range(i + 1, i + H + 1):
        if (l[k] <= stop) if d > 0 else (h[k] >= stop):
            return -1.0 - sp / riesgo, k
        if (h[k] >= meta) if d > 0 else (l[k] <= meta):
            return tp - sp / riesgo, k
    return d * (c[i + H] - c[i]) / riesgo - sp / riesgo, i + H


def senales(df, a):
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    idx = df.index
    hora = idx.hour
    dia = idx.floor("D")
    S = {}
    for N in (24, 72):
        hi = pd.Series(h).rolling(N).max().shift(1).to_numpy()
        lo = pd.Series(l).rolling(N).min().shift(1).to_numpy()
        S[f"barrido máx/mín {N}h"] = [(i, -1, h[i] + 0.1 * a[i]) if h[i] > hi[i] else (i, 1, l[i] - 0.1 * a[i])
                                      for i in range(N, len(c))
                                      if (h[i] > hi[i] and c[i] < hi[i]) or (l[i] < lo[i] and c[i] > lo[i])]
        S[f"ruptura real {N}h (cierra fuera)"] = [(i, 1, c[i] - 1.5 * a[i]) if c[i] > hi[i] else (i, -1, c[i] + 1.5 * a[i])
                                                  for i in range(N, len(c)) if c[i] > hi[i] or c[i] < lo[i]]
    g = pd.DataFrame({"h": h, "l": l, "d": dia, "hr": hora})
    dd = g.groupby("d").agg(hi=("h", "max"), lo=("l", "min"))
    PDH = dd.hi.shift(1).reindex(dia).to_numpy()
    PDL = dd.lo.shift(1).reindex(dia).to_numpy()
    S["barrido máx/mín de AYER"] = [(i, -1, h[i] + 0.1 * a[i]) if h[i] > PDH[i] else (i, 1, l[i] - 0.1 * a[i])
                                    for i in range(len(c)) if np.isfinite(PDH[i]) and (
                                        (h[i] > PDH[i] and c[i] < PDH[i]) or (l[i] < PDL[i] and c[i] > PDL[i]))]
    asia = g[g.hr < 7].groupby("d").agg(hi=("h", "max"), lo=("l", "min"))
    AH, AL = asia.hi.reindex(dia).to_numpy(), asia.lo.reindex(dia).to_numpy()
    S["barrido rango de Asia (7-16 UTC)"] = [
        (i, -1, h[i] + 0.1 * a[i]) if h[i] > AH[i] else (i, 1, l[i] - 0.1 * a[i])
        for i in range(len(c)) if 7 <= hora[i] < 16 and np.isfinite(AH[i]) and (
            (h[i] > AH[i] and c[i] < AH[i]) or (l[i] < AL[i] and c[i] > AL[i]))]
    return S


def txt(r):
    r = np.asarray(r, float)
    return f"{100 * (r > 0).mean():3.0f}% {r.mean():+.3f}R (n{len(r):4d})" if len(r) else "     sin casos     "


def txt_reloj(R):
    """R: lista de (v1, v2) velas hasta +1 y +2 ATR."""
    if not R:
        return "sin casos"
    v1 = [x for x, _ in R]
    v2 = [y for _, y in R]
    p1 = np.mean([x is not None for x in v1])
    p2 = np.mean([y is not None for y in v2])
    m1 = np.median([x for x in v1 if x is not None]) if p1 else np.nan
    m2 = np.median([y for y in v2 if y is not None]) if p2 else np.nan
    return f"+1 ATR {100 * p1:3.0f}% en ~{m1:.0f} velas · +2 ATR {100 * p2:3.0f}% en ~{m2:.0f} velas"


def main():
    M = {}
    for m in MERC:
        x = ec.cargar(m)
        if x is None:
            continue
        M[m] = x
        df = x["df"]
        h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
        a = np.asarray(x["a"], float)
        t = df.index
        print(f"\n{m}  ({len(df)} velas desde {t[0]:%Y-%m-%d})")
        for nombre, ent in senales(df, a).items():
            R = {0: [], 1: [], 2: []}
            Q = {0: [], 1: [], 2: []}
            libre = -1
            for i, d, stop in ent:
                if i <= libre or not a[i] > 0:
                    continue
                r, fin = operar(h, l, c, a, i, d, stop, x["sp"])
                if r is None:
                    continue
                k = tramo(t[i])
                R[k].append(r)
                Q[k].append(reloj(h, l, c, a, i, d))
                libre = fin
            ok = all(len(R[k]) and np.mean(R[k]) > 0 for k in range(3))
            print(f"  {'✅' if ok else '  '} {nombre:34s} " + " · ".join(
                f"{p} {txt(R[k])}" for k, p in enumerate(("≤2025", "2026-1", "2026-2"))))
            print(f"       ⏱️ 2026: {txt_reloj(Q[1] + Q[2])}")
    # RELOJ del ⭐ COMBO
    combo = [m for m in M if m in ec.MERC or m == "Russell 2000 (US2000)"]
    if combo:
        ec.candidatos({m: M[m] for m in combo})
        mac = c2.macro_diario()
        for m in combo:
            c2.extras(M[m], mac)
        D = c2.tabla_ops({m: M[m] for m in combo}, combo)
        print("\n⭐ COMBO: ¿a cuántas velas llega?")
        for m in combo:
            df = M[m]["df"]
            h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
            a = np.asarray(M[m]["a"], float)
            Q = {0: [], 1: [], 2: []}
            for t_ in D.t[D.mercado == m]:
                i = df.index.get_loc(t_)
                d = int(np.sign(M[m]["base"][i]))
                Q[tramo(t_)].append(reloj(h, l, c, a, i, d))
            print(f"  {m:24s} ≤2025: {txt_reloj(Q[0])}")
            print(f"  {'':24s} 2026:  {txt_reloj(Q[1] + Q[2])}")


if __name__ == "__main__":
    main()
