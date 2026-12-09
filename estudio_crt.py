# -*- coding: utf-8 -*-
"""
EXAMEN con PRECIOS REALES del CRT de STREETPIPS (Candle Range Theory + Power of 3), traducido a reglas fijas:
  DIRECCION (orden ascendente, sin mirar el futuro): velas H12 que abren 5:00 y 17:00 hora Nueva York.
    rango activo = la vela anterior barre SOLO un extremo de la vela madre y CIERRA dentro de ella
      barre maximo y cierra adentro -> VENTA, objetivo (DOL) = minimo de la madre
      barre minimo y cierra adentro -> COMPRA, objetivo = maximo de la madre
    si no hay rango en H12 se mira el DIARIO (vela 17:00-17:00 NY); si tampoco, dia NO operativo.
  ENTRADA (PO3: manipulacion contra la direccion y confirmacion), dentro de la vela H12 en curso, velas de 1H:
    compra: una vela de 1H rompe el minimo de la anterior y CIERRA por encima de el (venta al reves)
    stop = extremo de esa vela de manipulacion (+0,1 ATR) · meta 1:2  o  meta = DOL · plazo 24 h · 1 operacion por vela H12
  Variantes: todas las horas · solo apertura de Nueva York (9:00-11:59 NY) · "Triple A" (H12 y diario a favor)
Tramos: hasta 2025 | 2026-1 | 2026-2 (spread descontado).
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

C1, C2 = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")
NY = "America/New_York"
H = 24


def velas(h1, horas, desfase):
    """Velas de 'horas' que abren en hora NY (desfase en horas desde medianoche NY). Indice = apertura en UTC."""
    loc = h1.tz_convert(NY).tz_localize(None)
    clave = (loc.index - pd.Timedelta(hours=desfase)).floor(f"{horas}h") + pd.Timedelta(hours=desfase)
    g = loc.groupby(clave).agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    g.index = g.index.tz_localize(NY, ambiguous="NaT", nonexistent="shift_forward").tz_convert("UTC")
    return g[g.index.notna()]


def rango(v):
    """Para cada vela, la direccion del rango activo formado por las DOS anteriores (ya cerradas) y el objetivo."""
    m, s = v.shift(2), v.shift(1)
    arriba = (s.high > m.high) & (s.low >= m.low) & (s.close < m.high) & (s.close > m.low)
    abajo = (s.low < m.low) & (s.high <= m.high) & (s.close > m.low) & (s.close < m.high)
    d = np.where(arriba, -1, np.where(abajo, 1, 0))
    obj = np.where(arriba, m.low, np.where(abajo, m.high, np.nan))
    return pd.DataFrame({"d": d, "obj": obj}, index=v.index)


def operaciones(h1, sp):
    h12 = rango(velas(h1, 12, 5))
    d1 = rango(velas(h1, 24, 17))
    o, h, l, c = (h1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    a = bd.atr(h1).to_numpy()
    idx = h1.index
    # vela H12 y diaria a la que pertenece cada vela de 1H (la ultima que abrio antes o en ese momento)
    p12 = h12.index.searchsorted(idx, side="right") - 1
    p1d = d1.index.searchsorted(idx, side="right") - 1
    hora_ny = idx.tz_convert(NY).hour
    out, usada = [], set()
    for i in range(30, len(c) - H - 1):
        if p12[i] < 2 or p1d[i] < 2 or not a[i] > 0:
            continue
        r12, rd = h12.iloc[p12[i]], d1.iloc[p1d[i]]
        if r12.d != 0:
            d, obj, fuente = int(r12.d), r12.obj, "H12"
        elif rd.d != 0:
            d, obj, fuente = int(rd.d), rd.obj, "Diario"
        else:
            continue
        if p12[i] in usada:
            continue
        manip = (l[i] < l[i - 1] and c[i] > l[i - 1]) if d > 0 else (h[i] > h[i - 1] and c[i] < h[i - 1])
        if not manip or (obj - c[i]) * d <= 0:
            continue
        usada.add(p12[i])
        e = c[i]
        stop = (l[i] - 0.1 * a[i]) if d > 0 else (h[i] + 0.1 * a[i])
        riesgo = max((e - stop) * d, 0.2 * a[i])
        stop = e - d * riesgo
        triple = fuente == "H12" and rd.d == d
        for meta_n, meta in (("1:2", e + d * 2 * riesgo), ("DOL", obj)):
            r = None
            for k in range(i + 1, i + H + 1):
                if (l[k] <= stop) if d > 0 else (h[k] >= stop):
                    r = -1.0
                    break
                if (h[k] >= meta) if d > 0 else (l[k] <= meta):
                    r = (meta - e) * d / riesgo
                    break
            if r is None:
                r = d * (c[i + H] - e) / riesgo
            out.append((idx[i], meta_n, fuente, 9 <= hora_ny[i] <= 11, triple, r - sp / riesgo))
    return pd.DataFrame(out, columns=["t", "meta", "fuente", "ny", "triple", "r"])


def linea(T, etq):
    T = T.assign(tramo=np.where(T.t < C1, "hasta 2025", np.where(T.t < C2, "2026-1", "2026-2")))
    partes, ok = [], True
    for tr in ("hasta 2025", "2026-1", "2026-2"):
        y = T[T.tramo == tr]
        if len(y) == 0:
            partes.append("—")
            ok = False
            continue
        partes.append(f"{y.r.mean():+.2f}R ({100 * (y.r > 0).mean():.0f}% n{len(y)})")
        ok &= y.r.mean() > 0
    print(f"   {etq:<26} " + " | ".join(partes) + ("   ✅ PASA" if ok else ""))


def informe(T):
    for meta in ("1:2", "DOL"):
        x = T[T.meta == meta]
        linea(x, f"{meta} todas")
        linea(x[x.ny], f"{meta} apertura NY 9-12")
        linea(x[x.triple], f"{meta} Triple A")
        linea(x[x.fuente == "H12"], f"{meta} solo rango H12")


def main():
    todo = []
    for nombre, (yf_t, ex, _v, sp) in CANDIDATOS.items():
        h1 = et.datos(yf_t, ex, "1h")
        if h1 is None or len(h1) < 500:
            print(f"\n{nombre}: sin datos")
            continue
        T = operaciones(h1, sp)
        print(f"\n=== {nombre} · 1H {h1.index[0]:%Y-%m-%d} → {h1.index[-1]:%Y-%m-%d} · {len(T) // 2} operaciones")
        if len(T):
            informe(T)
            todo.append(T.assign(m=nombre))
    print("\n================ TODOS LOS MERCADOS JUNTOS ================")
    informe(pd.concat(todo))
    print("\nControl: 'PASA' = R medio > 0 en los 3 tramos, con spread descontado.")


if __name__ == "__main__":
    main()
