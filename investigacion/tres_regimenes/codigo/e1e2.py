"""E1 (trades mínimos) y E2 (coste real) en DECIDIR. Uso: python3 -I e1e2.py ETIQUETA"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analisis import *

et = sys.argv[1]
d = cargar_ops(et)
d = d[d.periodo == "DECIDIR"]
rec = json.load(open(f"{TRAB}/recuento_{et}.json"))
dias = pd.read_csv(f"{TRAB}/dias_regimen_decidir.csv").set_index("mkt").sum()
filas = []
todas = list(FUERA) + CTRL + [v for v in FUERA.values() if v not in CTRL]
for v in dict.fromkeys(todas):
    x = d[d.variante == v]
    pm = x.groupby("mkt").size()
    mu, se, t, p = t_agrupado(x.Rn, x.semana)
    tb = t_agrupado(x.Rb, x.semana)
    gb = t_agrupado(x.gem_b, x.semana)
    cont = {k: sum(rec[m][v][k] for m in rec) for k in rec["EURUSD"][v]}
    filas.append({"variante": v, "n": len(x), "mercados>=5": int((pm >= 5).sum()), "mercados_con_ops": len(pm),
                  "bruta": x.Rb.mean(), "t_bruta": tb[2], "neta": mu, "t_neta": t, "doble": x.Rd.mean(),
                  "coste": x.Rc.mean(), "coste_mediana": x.Rc.median(), "acierto": (x.Rn > 0).mean(),
                  "gem_bruta": gb[0], "t_gem_bruta": gb[2], "gem_neta": x.gem_n.mean(),
                  **{f"c_{k}": v_ for k, v_ in cont.items()}})
T = pd.DataFrame(filas).set_index("variante")
pd.set_option("display.width", 250)
print(T[["n", "mercados>=5", "bruta", "t_bruta", "neta", "doble", "coste", "acierto", "gem_bruta", "t_gem_bruta"]].round(3).to_string())
print()
print(T[[c for c in T.columns if c.startswith("c_")]].to_string())
T.to_csv(f"{RES}/e1e2_{et}.csv")
# veredictos
print("\nDías en régimen (DECIDIR, suma):", dias.to_dict())
ver = {}
for v in BASES + RELAJ + CTRL:
    r = T.loc[v]
    if v in CTRL:
        ver[v] = {"E1": "pasa (control con fuerza)" if r.n >= 100 else "control sin fuerza"}
        continue
    e1 = bool(r.n >= 300 and r["mercados>=5"] >= 12)
    fo = T.loc[FUERA[v]]
    e2c = {"bruta>0": bool(r.bruta > 0), "neta>0": bool(r.neta > 0), "doble>0": bool(r.doble > 0),
           "dentro>=fuera+0.03": bool(r.neta >= fo.neta + 0.03), "fuera_neta": round(float(fo.neta), 4),
           "fuera_n": int(fo.n)}
    ver[v] = {"E1": e1, "E2": (all(e2c[k] for k in ["bruta>0", "neta>0", "doble>0", "dentro>=fuera+0.03"]) if e1 else None),
              "E2_detalle": e2c}
print(json.dumps(ver, indent=1, ensure_ascii=False))
json.dump(ver, open(f"{RES}/veredicto_e1e2_{et}.json", "w"), indent=1, ensure_ascii=False)
# coste medio en R por mercado (bases)
cm = d[d.variante.isin(BASES)].groupby(["variante", "mkt"]).Rc.mean().unstack(0).round(3)
cm.to_csv(f"{RES}/coste_por_mercado_{et}.csv")
print("\nCoste medio en R por mercado (bases, DECIDIR); > 0,3 R marcado:")
print(cm.to_string())
print("mercados con coste > 0,3 R:", {v: list(cm.index[cm[v] > 0.3]) for v in cm.columns})
by = d[d.variante.isin(BASES)].groupby(["variante", "mkt"]).agg(n=("Rn", "size"), bruta=("Rb", "mean"), neta=("Rn", "mean")).round(3)
by.to_csv(f"{RES}/por_mercado_{et}.csv")
