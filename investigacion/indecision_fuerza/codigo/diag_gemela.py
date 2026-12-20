"""Diagnóstico de la alerta de la gemela (5m R-xR, |t| ~ 27 en bruto). Solo DECIDIR, solo la gemela y el coste: no mira
resultados nuevos de la regla. Hipótesis: SL dentro del spread al entrar -> el motor sale AL NIVEL del SL (k=0), mejor que el bid real."""
import sys, os, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from indec import *
fs = []
for m in MERCADOS:
    o = pickle.load(open(f"{TRAB}/m_base_{m}.pkl", "rb"))
    for tfn, x in o["tf"].items():
        P = x["P2"]; P = P[(P.blk == 1) & (P.grupo == "IF")]
        fs.append(P)
d = pd.concat(fs)
d["spr"] = d.mkt.map(spread)
d["gem_b"] = 0.5 * (d.gemL_b + d.gemS_b)
d["dentro"] = d.R_p <= d.spr + 3 * d.sd        # el SL de la gemela queda en o dentro del spread+desliz al entrar
for (tf, v), g in d.groupby(["tf", "var"]):
    a = g[g.dentro]; b = g[~g.dentro]
    print(tf, v, "n", len(g), "% SL dentro del spread", round(100 * g.dentro.mean(), 2),
          "| gemela bruta dentro", round(a.gem_b.mean(), 3) if len(a) else None, "fuera", round(b.gem_b.mean(), 4))
