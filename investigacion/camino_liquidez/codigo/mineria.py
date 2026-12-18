"""Mineria de reglas simples §6.3: celdas de 1 variable y de 2 variables (cortes de DECIDIR),
4 objetivos, efecto = media de (y - p_base), error agrupado por semana de calendario."""
import os, sys, math, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from scipy.stats import norm
from datos_modelo import VARS58, BINARIAS

MINAR = [v for v in VARS58 if v != "mercado"]      # 57
OBJETIVOS = ["Y1_A", "Y1_B", "Y2_vuelta", "Y3_retroceso"]


def cortes_decidir(df_dec):
    """Devuelve dict var -> ('tipo', cortes) con los cortes de DECIDIR."""
    cz = {}
    for v in MINAR:
        if v in BINARIAS:
            cz[v] = ("bin", None)
        elif v == "hora":
            cz[v] = ("hora", None)
        elif v == "dia":
            cz[v] = ("dia", None)
        elif v == "grupo":
            cz[v] = ("grupo", None)
        else:
            q = np.quantile(df_dec[v].values.astype(float), [1 / 3, 2 / 3])
            cz[v] = ("ter", np.unique(q))
    return cz


def n_celdas(c):
    t, q = c
    return {"bin": 2, "hora": 4, "dia": 6, "grupo": 4}.get(t, None) if t != "ter" else len(q) + 1


def celdas(df, v, c):
    t, q = c
    x = df[v].values
    if t == "bin":
        return x.astype(np.int64)
    if t == "hora":
        h = x.astype(int)
        return np.select([h < 7, h < 12, h < 17], [0, 1, 2], 3)
    if t == "dia":
        return x.astype(np.int64)
    if t == "grupo":
        return np.searchsorted(np.array([0, 1, 2, 4]), x.astype(int))
    return np.searchsorted(q, x.astype(float), side="left")


def n_reglas(cz):
    k = [n_celdas(cz[v]) for v in MINAR]
    uno = sum(k)
    dos = sum(a * b for a, b in itertools.combinations(k, 2))
    return uno, dos, 4 * (uno + dos)


def stats_celdas(cel, ncel, e, sem, nsem, mk=None, nmk=None):
    """Para cada celda: n, media, se agrupado por semana, n semanas, z."""
    idx = cel * nsem + sem
    S = np.bincount(idx, weights=e, minlength=ncel * nsem).reshape(ncel, nsem)
    N = np.bincount(idx, minlength=ncel * nsem).reshape(ncel, nsem).astype(float)
    n = N.sum(1); s = S.sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        m = s / n
        G = (N > 0).sum(1)
        ss = ((S - m[:, None] * N) ** 2).sum(1)
        var = ss / n ** 2 * np.where(G > 1, G / (G - 1.0), np.nan)
        se = np.sqrt(var)
        z = m / se
    return n, m, se, G, z


def minar(datos, cz, pbase_col="pb", reglas=None):
    """datos: dict objetivo -> DataFrame con columnas de variables, 'y01', 'pb', 'semana', 'mkt'.
    reglas=None: todas; si no, lista de (obj, v1, c1, v2, c2) a evaluar. Devuelve DataFrame."""
    res = []
    for obj, df in datos.items():
        e = (df.y01.values - df[pbase_col].values).astype(float)
        semu, sem = np.unique(df.semana.values, return_inverse=True)
        nsem = len(semu)
        C = {v: celdas(df, v, cz[v]) for v in MINAR}
        K = {v: n_celdas(cz[v]) for v in MINAR}
        if reglas is None:
            pares = [(v, None) for v in MINAR] + list(itertools.combinations(MINAR, 2))
        else:
            pares = sorted({(r[1], r[3]) for r in reglas if r[0] == obj}, key=str)
        for v1, v2 in pares:
            if not v2:
                v2 = None
                cel, nc = C[v1], K[v1]
            else:
                cel, nc = C[v1] * K[v2] + C[v2], K[v1] * K[v2]
            n, m, se, G, z = stats_celdas(cel, nc, e, sem, nsem)
            for k in range(nc):
                c1, c2 = (k, None) if v2 is None else (k // K[v2], k % K[v2])
                res.append((obj, v1, c1, v2 if v2 else "", -1 if c2 is None else c2, n[k], m[k], se[k], G[k], z[k]))
    out = pd.DataFrame(res, columns=["obj", "v1", "c1", "v2", "c2", "n", "efecto", "se", "semanas", "z"])
    out["p"] = 2 * norm.sf(np.abs(out.z.values))
    return out


def por_mercado(df, v1, c1, v2, c2, cz):
    """Efecto por mercado de una regla (para el criterio de VALIDAR)."""
    k = celdas(df, v1, cz[v1]) == c1
    if v2:
        k &= celdas(df, v2, cz[v2]) == c2
    d = df[k]
    g = d.assign(e=d.y01 - d.pb).groupby("mkt").e.agg(["size", "mean"])
    return g
