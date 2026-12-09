# -*- coding: utf-8 -*-
"""
VERIFICACION DURA de INSIDE BAR y NR7 (pasaron en estudio_mundo con velas diarias de Yahoo). Aqui, con PRECIOS REALES
de 1 HORA para ver el camino exacto del precio. No envia nada.
  - Velas diarias armadas desde 1H con cierre a las 17:00 de Nueva York (como el broker).
  - Al cierre de la vela madre se ponen DOS ordenes pendientes (OCO): compra stop en su maximo y venta stop en su minimo.
    Validas solo el dia siguiente. La primera que se activa gana y la otra se cancela.
  - Si el precio abre mas alla (hueco), se llena en la apertura. SL al otro lado de la madre, TP 2R, maximo 5 dias.
  - Si en la MISMA vela de 1H se tocan SL y TP (o la entrada y el SL) se cuenta como PERDIDA (lo peor).
  - Costes: spread + DESLIZAMIENTO extra (0, 1 y 2 spreads mas) para ver si aguanta.
Examen: hasta 2025 | 2026-1 | 2026-2.
"""
import numpy as np
import pandas as pd

import estudio_crt as ecrt
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

DIAS_MAX = 5


def madres(dia, tipo):
    h, l = dia.high.to_numpy(), dia.low.to_numpy()
    rg = h - l
    ok = np.zeros(len(h), bool)
    for i in range(7, len(h)):
        if tipo == "inside":
            ok[i] = h[i] < h[i - 1] and l[i] > l[i - 1]
        else:
            ok[i] = rg[i] <= rg[i - 6:i + 1].min() and rg[i] > 0
    return ok


def simular(h1, dia, i, coste):
    """Vela madre = dia.iloc[i]. Ordenes validas durante dia i+1. Devuelve (dir, R) o None."""
    if i + 1 >= len(dia):
        return None
    H, L = dia.high.iloc[i], dia.low.iloc[i]
    riesgo = H - L
    if not riesgo > 0:
        return None
    ini, fin = dia.index[i + 1], (dia.index[i + 2] if i + 2 < len(dia) else None)
    lim = dia.index[i + 1 + DIAS_MAX] if i + 1 + DIAS_MAX < len(dia) else None
    if lim is None:
        return None
    x = h1[(h1.index >= ini) & (h1.index < lim)]
    o, hh, ll, c = (x[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    t = x.index
    d, e, k0 = 0, 0.0, -1
    for k in range(len(c)):
        if fin is not None and t[k] >= fin:
            return None                                 # no se activo el dia siguiente: se cancela
        arriba, abajo = hh[k] >= H, ll[k] <= L
        if arriba and abajo:                            # las dos en la misma hora: no se sabe -> perdida completa
            return (0, -1.0 - coste / riesgo)
        if arriba:
            d, e, k0 = 1, max(H, o[k]), k
            break
        if abajo:
            d, e, k0 = -1, min(L, o[k]), k
            break
    if d == 0:
        return None
    sl = L if d > 0 else H
    r_ = abs(e - sl)
    tp = e + 2 * d * r_
    for k in range(k0, len(c)):
        toca_sl = (ll[k] <= sl) if d > 0 else (hh[k] >= sl)
        toca_tp = (hh[k] >= tp) if d > 0 else (ll[k] <= tp)
        if k == k0 and toca_tp and not toca_sl:
            # en la vela de entrada solo vale el TP si la entrada vino antes (no se sabe): se cuenta solo si cierra mas alla
            toca_tp = (c[k] >= tp) if d > 0 else (c[k] <= tp)
        if toca_sl:
            return (d, (sl - e) * d / r_ - coste / r_)
        if toca_tp:
            return (d, 2.0 - coste / r_)
    return (d, (c[-1] - e) * d / r_ - coste / r_)


def tramo(t):
    return 0 if t < ecrt.C1 else (1 if t < ecrt.C2 else 2)


def linea(T, etq):
    partes, ok = [], True
    for k, n in enumerate(("hasta 2025", "2026-1", "2026-2")):
        y = T[T.k == k]
        partes.append(f"{n} {y.r.mean():+.2f}R ({100 * (y.r > 0).mean():.0f}% n{len(y)})" if len(y) else f"{n} —")
        ok &= len(y) > 0 and y.r.mean() > 0
    print(f"   {etq:<40} " + " | ".join(partes) + ("   ✅ PASA" if ok else ""), flush=True)


def main():
    filas = []
    for nombre, (yf_t, ex, _v, sp) in CANDIDATOS.items():
        h1 = et.datos(yf_t, ex, "1h")
        if h1 is None or len(h1) < 1000:
            print(f"{nombre}: sin datos")
            continue
        dia = ecrt.velas(h1, 24, 17)
        dia = dia[dia.high > dia.low]
        print(f"{nombre}: {len(dia)} dias", flush=True)
        for tipo in ("inside", "nr7"):
            ok = madres(dia, tipo)
            for i in np.nonzero(ok)[0]:
                for desl in (0, 1, 2):
                    r = simular(h1, dia, i, sp * (1 + desl))
                    if r:
                        filas.append((nombre, tipo, desl, dia.index[i], r[0], r[1]))
    T = pd.DataFrame(filas, columns=["m", "tipo", "desl", "t", "d", "r"])
    T["k"] = [tramo(t) for t in T.t]
    for tipo, nom in (("inside", "INSIDE BAR"), ("nr7", "NR7")):
        print(f"\n================ {nom} (1H, OCO, peor caso en empates) ================")
        for desl in (0, 1, 2):
            linea(T[(T.tipo == tipo) & (T.desl == desl)], f"todos · spread + {desl} de deslizamiento")
        x = T[(T.tipo == tipo) & (T.desl == 1)]
        linea(x[x.d > 0], "   solo compras (desl 1)")
        linea(x[x.d < 0], "   solo ventas (desl 1)")
        print("   por mercado (desl 1):")
        for m, y in x.groupby("m"):
            linea(y, f"   {m}")
    a = T[(T.desl == 1)]
    print("\n================ INSIDE BAR o NR7 (una sola señal por día, desl 1) ================")
    linea(a.drop_duplicates(["m", "t"]), "juntas")


if __name__ == "__main__":
    main()
