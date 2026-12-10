# -*- coding: utf-8 -*-
"""
CRT: ¿hay una SALIDA que lo vuelva ganador? (pedido del usuario, 9-dic-2026). PRECIOS REALES, 1H, spread descontado.
Mismas ENTRADAS que estudio_crt2 (reversion, cadena H12 -> Diario -> 2 Dias, barre y cierra de vuelta, SL tras la mecha).
Solo cambia la GESTION de la operacion (maximo 24 velas):
  TP fijo 0,5R / 1R / 1,5R / 2R / 3R · TP = objetivo del rango · TP = el mas cercano entre objetivo y 2R
  break-even al llegar a +1R · mitad en +1R y el resto a 2R (con BE) · trailing de 1R desde +1R · sin TP (24 velas)
Si en la misma vela se tocan SL y TP cuenta el SL (lo peor). Examen: hasta 2025 | 2026-1 | 2026-2. No envia nada.
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_crt2 as c2
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

H = 24


def entradas(h1):
    h, l, c = (h1[k].to_numpy(float) for k in ("high", "low", "close"))
    a = bd.atr(h1).to_numpy()
    dirc, obj, fuente = c2.cadena(h1)
    out, usada = [], set()
    from estudio_crt import velas
    dia = velas(h1, 24, 17)
    pd_ = dia.index.searchsorted(h1.index, side="right") - 1
    for i in range(60, len(c) - H - 1):
        d = int(dirc[i])
        if not d or not a[i] > 0 or pd_[i] < 2 or (fuente[i], pd_[i]) in usada:
            continue
        manip = (l[i] < l[i - 1] and c[i] > l[i - 1]) if d > 0 else (h[i] > h[i - 1] and c[i] < h[i - 1])
        if manip and (obj[i] - c[i]) * d > 0:
            usada.add((fuente[i], pd_[i]))
            e = c[i]
            riesgo = max((e - (l[i] - 0.1 * a[i])) if d > 0 else ((h[i] + 0.1 * a[i]) - e), 0.2 * a[i])
            out.append((i, d, e, riesgo, obj[i], fuente[i]))
    return out


def gestionar(h, l, c, i, d, e, R, tp_r=None, tp_px=None, be=False, mitad=False, trail=False):
    """Devuelve el resultado en R (sin costes)."""
    sl = e - d * R
    tp = tp_px if tp_px is not None else (e + d * tp_r * R if tp_r else None)
    mejor, mejor_c, cobrado, resto = 0.0, 0.0, 0.0, 1.0
    for k in range(i + 1, min(i + 1 + H, len(c))):
        if (l[k] <= sl) if d > 0 else (h[k] >= sl):
            return cobrado + resto * (sl - e) * d / R
        if mitad and resto == 1.0 and ((h[k] >= e + R) if d > 0 else (l[k] <= e - R)):
            cobrado, resto, sl = 0.5, 0.5, e
        if tp is not None and ((h[k] >= tp) if d > 0 else (l[k] <= tp)):
            return cobrado + resto * (tp - e) * d / R
        mejor = max(mejor, ((h[k] - e) if d > 0 else (e - l[k])) / R)
        mejor_c = max(mejor_c, (c[k] - e) * d / R)     # el trailing sigue al CIERRE (con el maximo se inflaba ~+0,07R)
        if be and mejor >= 1:
            sl = e if d > 0 else e
            sl = max(sl, e) if d > 0 else min(sl, e)
        if trail and mejor_c >= 1:
            nuevo = e + d * (mejor_c - 1) * R
            sl = max(sl, nuevo) if d > 0 else min(sl, nuevo)
    k = min(i + H, len(c) - 1)
    return cobrado + resto * (c[k] - e) * d / R


VARIANTES = {
    "TP 0,5R": dict(tp_r=0.5), "TP 1R": dict(tp_r=1), "TP 1,5R": dict(tp_r=1.5), "TP 2R (el de ahora)": dict(tp_r=2),
    "TP 3R": dict(tp_r=3), "TP = objetivo del rango": "obj", "TP = objetivo o 2R (el más cerca)": "obj2",
    "TP 2R + break-even en +1R": dict(tp_r=2, be=True), "mitad en +1R, resto a 2R (BE)": dict(tp_r=2, mitad=True),
    "mitad en +1R, resto al objetivo (BE)": "mitad_obj", "trailing 1R desde +1R (sin TP)": dict(trail=True),
    "TP 1R + break-even en +0,5R": "be05", "sin TP, cierra a las 24 velas": dict(),
}


def correr(h1, sp, entr):
    h, l, c = (h1[k].to_numpy(float) for k in ("high", "low", "close"))
    filas = []
    for i, d, e, R, obj, fuente in entr:
        coste = sp / R
        for nom, v in VARIANTES.items():
            if v == "obj":
                r = gestionar(h, l, c, i, d, e, R, tp_px=obj)
            elif v == "obj2":
                r = gestionar(h, l, c, i, d, e, R, tp_px=obj if abs(obj - e) < 2 * R else e + 2 * d * R)
            elif v == "mitad_obj":
                r = gestionar(h, l, c, i, d, e, R, tp_px=obj, mitad=True)
            elif v == "be05":
                r = gestionar_be05(h, l, c, i, d, e, R)
            else:
                r = gestionar(h, l, c, i, d, e, R, **v)
            filas.append((h1.index[i], nom, fuente, abs(obj - e) / R, r - coste))
    return filas


def gestionar_be05(h, l, c, i, d, e, R):
    sl, tp, mejor = e - d * R, e + d * R, 0.0
    for k in range(i + 1, min(i + 1 + H, len(c))):
        if (l[k] <= sl) if d > 0 else (h[k] >= sl):
            return (sl - e) * d / R
        if (h[k] >= tp) if d > 0 else (l[k] <= tp):
            return 1.0
        mejor = max(mejor, ((h[k] - e) if d > 0 else (e - l[k])) / R)
        if mejor >= 0.5:
            sl = e
    k = min(i + H, len(c) - 1)
    return (c[k] - e) * d / R


def main():
    todo = []
    for nombre, (yf_t, ex, _v, sp) in CANDIDATOS.items():
        h1 = et.datos(yf_t, ex, "1h")
        if h1 is None or len(h1) < 500:
            continue
        e = entradas(h1)
        print(f"{nombre}: {len(e)} entradas CRT", flush=True)
        todo += [(nombre, *f) for f in correr(h1, sp, e)]
    T = pd.DataFrame(todo, columns=["m", "t", "salida", "fuente", "dist_obj", "r"])
    print("\n================ CRT · TODAS LAS SALIDAS · TODOS LOS MERCADOS ================")
    for nom in VARIANTES:
        c2.linea(T[T.salida == nom], nom)
    print("\n================ por fuente del rango (TP 1R y objetivo) ================")
    for f in ("H12", "Diario", "2 Días"):
        for nom in ("TP 1R", "TP = objetivo del rango", "trailing 1R desde +1R (sin TP)"):
            c2.linea(T[(T.salida == nom) & (T.fuente == f)], f"{f} · {nom}")
    print("\n================ objetivo LEJOS (>= 2R) vs CERCA (< 2R), con TP = objetivo ================")
    x = T[T.salida == "TP = objetivo del rango"]
    c2.linea(x[x.dist_obj >= 2], "objetivo a 2R o más")
    c2.linea(x[x.dist_obj < 2], "objetivo a menos de 2R")
    print("\n================ por mercado: la mejor salida de cada uno (ganar en los 3 tramos) ================")
    for m, y in T.groupby("m"):
        for nom in VARIANTES:
            z = y[y.salida == nom]
            k = np.where(z.t < c2.ecrt.C1, 0, np.where(z.t < c2.ecrt.C2, 1, 2))
            if all((k == j).sum() >= 20 and z.r[k == j].mean() > 0 for j in range(3)):
                c2.linea(z, f"{m} · {nom}")


if __name__ == "__main__":
    main()
