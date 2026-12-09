# -*- coding: utf-8 -*-
"""
CRT + MONTECARLO + LEY DE LOS GRANDES NUMEROS (pedido del usuario, 9-dic-2026). PRECIOS REALES, 1H. No envia nada.
Mismas entradas y salidas que estudio_crt_salidas.py. Tres preguntas:
  1) BOOTSTRAP (10.000 remuestreos): probabilidad de que la ganancia media REAL sea > 0, para cada salida.
  2) CONTROL DEL AZAR: se repite TODO con la direccion de cada entrada echada a la suerte (30 veces) y se cuenta cuantas
     combinaciones mercado x salida "pasan los 3 tramos" por pura suerte. Si con el CRT real pasan muchas mas que con el
     azar, hay algo real; si pasan las mismas, eran casualidad.
  3) MONTECARLO de las proximas 100 operaciones (10.000 futuros): probabilidad de terminar ganando, resultado tipico,
     peor caida y peor racha de perdidas seguidas. Para todos los mercados y para Oro + Nasdaq + S&P.
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_crt as ecrt
import estudio_crt_salidas as cs
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

RNG = np.random.default_rng(2026)
SALIDAS = ["TP 2R (el de ahora)", "trailing 1R desde +1R (sin TP)", "mitad en +1R, resto a 2R (BE)",
           "mitad en +1R, resto al objetivo (BE)", "sin TP, cierra a las 24 velas"]
TRES = ["Oro (XAU)", "NASDAQ 100 (NAS100)", "S&P 500 (US500)"]


def tramo(t):
    t = pd.DatetimeIndex(t)
    return np.where(t < ecrt.C1, 0, np.where(t < ecrt.C2, 1, 2))


def al_azar(h1, entr):
    """Mismas velas de entrada, direccion echada a la suerte (riesgo recalculado para ese lado)."""
    h, l = h1.high.to_numpy(), h1.low.to_numpy()
    a = bd.atr(h1).to_numpy()
    out = []
    for i, _d, e, _R, obj, f in entr:
        d = int(RNG.choice((-1, 1)))
        R = max((e - (l[i] - 0.1 * a[i])) if d > 0 else ((h[i] + 0.1 * a[i]) - e), 0.2 * a[i])
        out.append((i, d, e, R, e + d * abs(obj - e), f))
    return out


def pasan(T):
    n = 0
    for (_m, _s), y in T.groupby(["m", "salida"]):
        k = tramo(y.t)
        if all((k == j).sum() >= 20 and y.r[k == j].mean() > 0 for j in range(3)):
            n += 1
    return n


def bootstrap(r, n=10000):
    r = np.asarray(r)
    medias = RNG.choice(r, size=(n, len(r)), replace=True).mean(axis=1)
    return (medias > 0).mean(), np.percentile(medias, 5), np.percentile(medias, 95)


def futuros(r, n_ops=100, n=10000):
    r = np.asarray(r)
    x = RNG.choice(r, size=(n, n_ops), replace=True)
    eq = x.cumsum(axis=1)
    caida = (np.maximum.accumulate(np.maximum(eq, 0), axis=1) - eq).max(axis=1)
    racha = np.zeros(n, int)
    for j in range(n):
        neg = x[j] < 0
        mejor = cur = 0
        for v in neg:
            cur = cur + 1 if v else 0
            mejor = max(mejor, cur)
        racha[j] = mejor
    return (eq[:, -1] > 0).mean(), np.median(eq[:, -1]), np.percentile(eq[:, -1], 10), np.median(caida), \
        np.percentile(caida, 95), np.median(racha), np.percentile(racha, 95)


def main():
    real, datos = [], {}
    for nombre, (yf_t, ex, _v, sp) in CANDIDATOS.items():
        h1 = et.datos(yf_t, ex, "1h")
        if h1 is None or len(h1) < 500:
            continue
        e = cs.entradas(h1)
        datos[nombre] = (h1, sp, e)
        real += [(nombre, *f) for f in cs.correr(h1, sp, e)]
        print(f"{nombre}: {len(e)} entradas", flush=True)
    cols = ["m", "t", "salida", "fuente", "dist_obj", "r"]
    T = pd.DataFrame(real, columns=cols)

    print("\n================ 1) BOOTSTRAP: ¿probabilidad de que gane de verdad? (todos los mercados) ================")
    for s in SALIDAS:
        x = T[T.salida == s]
        for etq, y in (("todo", x), ("solo 2026", x[tramo(x.t) > 0])):
            p, lo, hi = bootstrap(y.r)
            print(f"   {s:<40} {etq:<10} media {y.r.mean():+.3f}R · P(gana) {100 * p:4.1f}% · rango 90% [{lo:+.3f}, {hi:+.3f}] n{len(y)}")
    print("   (lo mismo solo en Oro + Nasdaq + S&P)")
    for s in SALIDAS:
        y = T[(T.salida == s) & T.m.isin(TRES)]
        p, lo, hi = bootstrap(y.r)
        print(f"   {s:<40} 3 merc.    media {y.r.mean():+.3f}R · P(gana) {100 * p:4.1f}% · rango 90% [{lo:+.3f}, {hi:+.3f}] n{len(y)}")

    print("\n================ 2) CONTROL DEL AZAR: combinaciones mercado x salida que pasan los 3 tramos ================")
    n_real = pasan(T)
    azar = []
    for rep in range(30):
        filas = []
        for nombre, (h1, sp, e) in datos.items():
            filas += [(nombre, *f) for f in cs.correr(h1, sp, al_azar(h1, e))]
        azar.append(pasan(pd.DataFrame(filas, columns=cols)))
        print(f"   azar {rep + 1:2d}: pasan {azar[-1]}", flush=True)
    azar = np.array(azar)
    print(f"   CRT REAL: pasan {n_real} · AZAR: media {azar.mean():.1f}, maximo {azar.max()} · "
          f"el azar iguala o supera al CRT real en {100 * (azar >= n_real).mean():.0f}% de las veces")
    print("   -> " + ("HAY ALGO REAL (el CRT pasa mas que el azar)" if (azar >= n_real).mean() < 0.05
                     else "NO se distingue del azar: los 'ganadores' por mercado pueden ser suerte"))

    print("\n================ 3) MONTECARLO: las próximas 100 operaciones (10.000 futuros) ================")
    for etq, filtro in (("todos los mercados", None), ("Oro + Nasdaq + S&P", TRES)):
        for s in SALIDAS:
            y = T[T.salida == s]
            if filtro:
                y = y[y.m.isin(filtro)]
            y = y[tramo(y.t) > 0]                       # el presente: 2026
            p, med, p10, cai, cai95, rac, rac95 = futuros(y.r)
            print(f"   {etq:<20} {s:<40} P(terminar ganando) {100 * p:4.1f}% · típico {med:+.1f}R · "
                  f"malo (10%) {p10:+.1f}R · caída típica {cai:.1f}R (peor 5%: {cai95:.1f}R) · "
                  f"racha de pérdidas {rac:.0f} (peor 5%: {rac95:.0f})", flush=True)


if __name__ == "__main__":
    main()
