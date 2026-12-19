"""Utilidades de evaluación del embudo."""
import sys, os, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from base import TRAB, RES, SEMILLA, INI_DECIDIR, INI_VALIDAR, MERCADOS

BASES = ["HT_base", "HR_base", "HV_base"]
RELAJ = ["HT_R1", "HT_R2", "HR_R1", "HR_R2", "HV_R1", "HV_R2"]
CTRL = ["HT_ctrl", "HR_ctrl", "HV_ctrl"]
DOCE = BASES + RELAJ + CTRL
FUERA = {"HT_base": "HT_ctrl", "HR_base": "HR_ctrl", "HV_base": "HV_ctrl",
         "HT_R1": "HT_R1_fuera", "HT_R2": "HT_R2_fuera", "HR_R1": "HR_R1_fuera", "HR_R2": "HR_R2_fuera",
         "HV_R1": "HV_R1_fuera", "HV_R2": "HV_R2_fuera"}


def cargar_ops(et):
    d = pd.read_pickle(f"{TRAB}/ops_{et}.pkl")
    d = d[d.t_ent >= INI_DECIDIR].copy()
    d["Rn"] = d.neto_p / d.R_p
    d["Rb"] = d.bruto_p / d.R_p
    d["Rc"] = d.coste_p / d.R_p
    d["Rd"] = d.Rb - 2 * d.Rc                       # coste doble (mismo recorrido)
    d["gem_b"] = 0.5 * (d.gemL_bruto + d.gemS_bruto)  # esperanza de la gemela (cara o cruz)
    d["gem_n"] = 0.5 * (d.gemL_neto + d.gemS_neto)
    fe = pd.to_datetime(d.t_ent * 60, unit="s")
    d["anio"] = fe.dt.year
    iso = fe.dt.isocalendar()
    d["semana"] = iso.year.astype(int) * 100 + iso.week.astype(int)
    d["periodo"] = np.where(d.t_ent < INI_VALIDAR, "DECIDIR", "VALIDAR")
    return d


def t_agrupado(x, g):
    """Media, error estándar agrupado por semana, t y p unilateral (H1: media > 0)."""
    x = np.asarray(x, float); n = len(x)
    if n < 2:
        return (float(np.mean(x)) if n else np.nan), np.nan, np.nan, np.nan
    mu = x.mean()
    s = pd.Series(x - mu).groupby(np.asarray(g)).sum().values
    G = len(s)
    se = math.sqrt((s ** 2).sum() * G / max(G - 1, 1)) / n
    t = mu / se if se > 0 else np.nan
    p = 0.5 * math.erfc(t / math.sqrt(2)) if np.isfinite(t) else np.nan
    return mu, se, t, p


def gemelas_sorteo(d, col_L, col_S, n=1000, seed=SEMILLA):
    rng = np.random.default_rng(seed)
    L = d[col_L].values; S = d[col_S].values
    medias = np.empty(n)
    for k in range(n):
        u = rng.random(len(L)) < 0.5
        medias[k] = np.where(u, L, S).mean()
    return medias
