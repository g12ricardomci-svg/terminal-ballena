# -*- coding: utf-8 -*-
"""
CRT con las mejores salidas en LOS OTROS MERCADOS del usuario (pedido 9-dic-2026): USD/CAD, AUD/USD, NZD/USD, USD/CHF,
FTSE 100, Petroleo WTI y Russell 2000. Son mercados que NINGUN estudio del CRT habia visto: examen limpio.
Ademas, tabla mercado por mercado de los 12 de siempre. Precios reales 1H, spread descontado. No envia nada.
"""
import numpy as np
import pandas as pd

import estudio_crt_montecarlo as mc
import estudio_crt_salidas as cs
import estudio_crt2 as c2
import estudio_tabla as et
from estudio_mercados import CANDIDATOS
from estudio_scalping import mercados_usuario

SAL = ["TP 2R (el de ahora)", "trailing 1R desde +1R (sin TP)", "mitad en +1R, resto a 2R (BE)"]
COLS = ["m", "t", "salida", "fuente", "dist_obj", "r"]


def ops(nombre, yf_t, ex, sp):
    h1 = et.datos(yf_t, ex, "1h")
    if h1 is None or len(h1) < 500:
        print(f"{nombre}: sin datos", flush=True)
        return []
    e = cs.entradas(h1)
    print(f"{nombre}: {len(e)} entradas", flush=True)
    return [(nombre, *f) for f in cs.correr(h1, sp, e)]


def tabla(T, titulo):
    print(f"\n================ {titulo} ================")
    for s in SAL:
        print(f"\n--- {s}")
        for m, y in T[T.salida == s].groupby("m", sort=False):
            c2.linea(y, m)
        y = T[T.salida == s]
        c2.linea(y, "JUNTOS")
        p, lo, hi = mc.bootstrap(y.r)
        print(f"   probabilidad de ganar de verdad (bootstrap): {100 * p:.1f}% · media {y.r.mean():+.3f}R "
              f"· rango 90% [{lo:+.3f}, {hi:+.3f}]")


def main():
    vistos = {v[0] for v in CANDIDATOS.values()}
    nuevos = {m: v for m, v in mercados_usuario().items() if v[0] not in vistos}
    filas = []
    for m, (yf_t, sp) in nuevos.items():
        filas += ops(m, yf_t, None, sp)
    if filas:
        tabla(pd.DataFrame(filas, columns=COLS), f"MERCADOS NUEVOS ({', '.join(nuevos)}) · examen limpio")
    filas = []
    for m, (yf_t, ex, _v, sp) in CANDIDATOS.items():
        filas += ops(m, yf_t, ex, sp)
    tabla(pd.DataFrame(filas, columns=COLS), "LOS 12 DE SIEMPRE, mercado por mercado")


if __name__ == "__main__":
    main()
