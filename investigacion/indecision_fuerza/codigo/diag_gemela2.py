"""Diagnóstico v2 de la alerta residual de la gemela en 5m (DECIDIR, solo gemelas). Hipótesis R: la gemela entra a la APERTURA del
minuto de llenado, y ya se sabe que dentro de ese minuto el precio fue hasta el nivel (a favor de la gemela contraria a la señal)."""
import sys, os, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from indec import *
fs = []
for m in MERCADOS:
    o = pickle.load(open(f"{TRAB}/m_base_{m}.pkl", "rb"))
    P = o["tf"]["5m"]["P2"]; fs.append(P[(P.blk == 1) & (P.grupo == "IF")])
d = pd.concat(fs)
for v, g in d.groupby("var"):
    # gemela a FAVOR de la señal y gemela EN CONTRA
    fav = np.where(g.dir > 0, g.gemL_b, g.gemS_b); con = np.where(g.dir > 0, g.gemS_b, g.gemL_b)
    print(v, "n", len(g), "gemela a favor de la señal", round(fav.mean(), 4), "| en contra", round(con.mean(), 4),
          "| media", round(0.5 * (fav.mean() + con.mean()), 4))
