# -*- coding: utf-8 -*-
"""
BUSCANDO LA BRECHA: anomalias conocidas del mercado, una por una, con precios reales de 1H y el spread descontado.
Examen honesto: hasta 2025 | 2026-1 | 2026-2. Solo cuenta lo que gana en los tres. No envia nada.
  1. NOCHE: comprar al cierre de la vela de 20 UTC y vender a las 14 UTC (los indices suben mas de noche)
  2. CAMBIO DE MES: comprar el penultimo dia habil a las 20 UTC y vender el 3er dia del mes siguiente
  3. HUECO DE APERTURA (gap): a las 14 UTC, si el precio abrio lejos del cierre de las 20 UTC de ayer, ir a cerrarlo
     (TP = cierre de ayer, SL = el tamano del hueco, salida a las 20 UTC). Tambien al reves (seguir el hueco).
  4. FVG (hueco de valor justo de 3 velas, 1H): cuando el precio vuelve al hueco, operar a su favor (SL al otro lado,
     TP 2R, 24 velas)
  5. HORA DEL DIA: las 3 mejores horas hasta 2025 (comprar al abrir la vela, vender al cerrar), examinadas en 2026
"""
import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_sensores as es

CORTE1, CORTE2 = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")


def tramo(t):
    return 0 if t < CORTE1 else (1 if t < CORTE2 else 2)


def informe(nombre, ops):
    """ops: lista de (tiempo, R o % neto)."""
    if not ops:
        print(f"  {nombre:44s} sin casos")
        return
    t = np.array([tramo(x) for x, _ in ops])
    r = np.array([y for _, y in ops], float)
    partes = []
    gana = 0
    for k in range(3):
        rr = r[t == k]
        if len(rr):
            partes.append(f"{100 * (rr > 0).mean():3.0f}% {rr.mean():+.3f} (n{len(rr):4d})")
            gana += rr.mean() > 0
        else:
            partes.append("     sin casos     ")
    print(f"  {'✅' if gana == 3 else '  '} {nombre:42s} " + " · ".join(partes))


def mercado(nombre, x):
    df = x["df"]
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    a = np.asarray(x["a"], float)
    sp = x["sp"]
    idx = df.index
    hora = idx.hour
    dia = idx.floor("D")
    print(f"\n{nombre}  (velas {len(df)}, {idx[0]:%Y-%m-%d} → {idx[-1]:%Y-%m-%d})")
    pct = lambda e, s, d=1: 100 * (d * (s - e) - sp) / e           # % neto

    # 1. NOCHE
    ops = []
    i20 = np.nonzero(hora == 20)[0]
    for i in i20:
        j = next((k for k in range(i + 1, min(i + 30, len(c))) if hora[k] == 14), None)
        if j is not None:
            ops.append((idx[i], pct(c[i], o[j])))
    informe("1. NOCHE (20 UTC → 14 UTC, compra)", ops)
    # 1b. DIA (14 → 20) como contraste
    ops = []
    for i in np.nonzero(hora == 14)[0]:
        j = next((k for k in range(i, min(i + 8, len(c))) if hora[k] == 20), None)
        if j is not None:
            ops.append((idx[i], pct(o[i], c[j])))
    informe("1b. DÍA (14 UTC → 20 UTC, compra)", ops)

    # 2. CAMBIO DE MES
    ops = []
    dias = pd.DatetimeIndex(sorted(set(dia)))
    meses = pd.Series(dias, index=dias).groupby([dias.year, dias.month])
    lista = [g.sort_values().to_list() for _, g in meses]
    for m_, g in enumerate(lista[:-1]):
        if len(g) < 3 or len(lista[m_ + 1]) < 3:
            continue
        ent_d, sal_d = g[-2], lista[m_ + 1][2]
        ie = np.nonzero((dia == ent_d) & (hora == 20))[0]
        is_ = np.nonzero((dia == sal_d) & (hora == 20))[0]
        if len(ie) and len(is_):
            ops.append((idx[ie[0]], pct(c[ie[0]], c[is_[0]])))
    informe("2. CAMBIO DE MES (penúltimo día → día 3)", ops)

    # 3. HUECO DE APERTURA
    for umbral in (0.3, 0.6):
        cierra, sigue = [], []
        for i in np.nonzero(hora == 14)[0]:
            p = next((k for k in range(i - 1, max(i - 30, 0), -1) if hora[k] == 20), None)
            if p is None or not a[i] > 0:
                continue
            ref = c[p]
            gap = o[i] - ref
            if abs(gap) < umbral * a[i] * 4:          # a = ATR de 1H; ~4 ATR 1H ≈ escala diaria corta
                continue
            fin = next((k for k in range(i, min(i + 8, len(c))) if hora[k] == 20), None)
            if fin is None:
                continue
            d = -np.sign(gap)
            riesgo = abs(gap)
            stop, meta = o[i] - d * riesgo, ref
            r = None
            for k in range(i, fin + 1):
                if (l[k] <= stop) if d > 0 else (h[k] >= stop):
                    r = -1.0
                    break
                if (h[k] >= meta) if d > 0 else (l[k] <= meta):
                    r = 1.0
                    break
            if r is None:
                r = d * (c[fin] - o[i]) / riesgo
            cierra.append((idx[i], r - sp / riesgo))
            sigue.append((idx[i], -d * (c[fin] - o[i]) / riesgo - sp / riesgo))
        informe(f"3. HUECO ≥{umbral} → CERRARLO (R)", cierra)
        informe(f"3b. HUECO ≥{umbral} → SEGUIRLO hasta 20 UTC (R)", sigue)

    # 4. FVG
    for lado_n, lado in (("alcista", 1), ("bajista", -1)):
        ops = []
        libre = 0
        for i in range(2, len(c) - 30):
            if i < libre:
                continue
            if lado > 0 and l[i] > h[i - 2]:
                lo_, hi_ = h[i - 2], l[i]
            elif lado < 0 and h[i] < l[i - 2]:
                lo_, hi_ = h[i], l[i - 2]
            else:
                continue
            if (hi_ - lo_) < 0.3 * a[i]:
                continue
            ent = hi_ if lado > 0 else lo_
            stop = lo_ - 0.1 * a[i] if lado > 0 else hi_ + 0.1 * a[i]
            riesgo = abs(ent - stop)
            j = next((k for k in range(i + 1, min(i + 12, len(c))) if (l[k] <= ent if lado > 0 else h[k] >= ent)), None)
            if j is None:
                continue
            meta = ent + lado * 2 * riesgo
            r = None
            for k in range(j, min(j + 24, len(c))):
                if (l[k] <= stop) if lado > 0 else (h[k] >= stop):
                    r = -1.0
                    break
                if k > j and ((h[k] >= meta) if lado > 0 else (l[k] <= meta)):
                    r = 2.0
                    break
            if r is None:
                r = lado * (c[min(j + 23, len(c) - 1)] - ent) / riesgo
            ops.append((idx[i], r - sp / riesgo))
            libre = j + 24
        informe(f"4. FVG {lado_n} (vuelta al hueco, R)", ops)

    # 5. HORA DEL DIA
    ret = pd.Series(100 * (c - o) / o, index=idx)
    tr = idx < CORTE1
    med = ret[tr].groupby(hora[tr]).mean().sort_values()
    for nombre_h, hs, d in (("mejores", list(med.index[-3:]), 1), ("peores (venta)", list(med.index[:3]), -1)):
        ops = [(t, d * v - 100 * sp / o_) for t, v, o_, hh in zip(idx, ret.to_numpy(), o, hora) if hh in hs]
        informe(f"5. HORAS {nombre_h} {hs} (%)", ops)


def main():
    for m in es.MERC:
        x = ec.cargar(m)
        if x is not None:
            mercado(m, x)


if __name__ == "__main__":
    main()
