"""VALIDAR en sombra (dato, no cuenta): métricas E3 sin el interruptor del walk-forward + chequeo de DD real vs MC."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analisis import *
d = cargar_ops("validar")
j = json.load(open(f"{RES}/e3e4_validar.json"))
f = []
for v in BASES + RELAJ + CTRL:
    x = d[(d.variante == v) & (d.periodo == "VALIDAR")]
    mu, se, t, p = t_agrupado(x.Rn, x.semana)
    gem = gemelas_sorteo(x, "gemL_neto", "gemS_neto")
    gb = t_agrupado(x.gem_b, x.semana)
    fo = d[(d.variante == FUERA.get(v, v)) & (d.periodo == "VALIDAR")]
    an = x.groupby("anio").Rn.mean()
    fila = {"variante": v, "n": len(x), "bruta": x.Rb.mean(), "neta": mu, "p_unil": p, "doble": x.Rd.mean(),
            "coste": x.Rc.mean(), "sin5mejores": x.Rn.sort_values().iloc[:-5].mean(), "anios_pos": int((an > 0).sum()),
            "pct_vs_gemela": (gem < mu).mean() * 100, "t_gem_bruta": gb[2], "dentro-fuera": (mu - fo.Rn.mean()) if v not in CTRL else np.nan}
    if "E4" in j[v]:
        e = j[v]["E4"]; H = e["horizonte_R"]
        dd_anios = []
        for Y in range(2019, 2023):
            r = x[x.anio == Y].sort_values("t_ent").Rn.values
            c = np.cumsum(r); dd_anios.append(float((np.maximum.accumulate(np.r_[0, c])[1:] - c).max()) if len(c) else 0)
        fila.update({"H": H, "DD_mc_med": e["bootstrap"]["dd_R_mediana"], "DD_mc_p95": e["bootstrap"]["dd_R_peor5"],
                     "DD_real_anios": "/".join(f"{q:.0f}" for q in dd_anios), "racha_p95": e["bootstrap"]["racha_peor5"]})
    f.append(fila)
T = pd.DataFrame(f).set_index("variante")
pd.set_option("display.width", 250)
print(T.round(3).to_string())
T.to_csv(f"{RES}/validar_sombra.csv")
print("\nHV_base por grupo (DECIDIR y VALIDAR):")
from base import MAYORES, CRUCES, EXOTICOS, CRIPTO
gr = {**{m: "mayores" for m in MAYORES}, **{m: "cruces" for m in CRUCES}, **{m: "exoticos" for m in EXOTICOS}, **{m: "cripto" for m in CRIPTO}}
for v in BASES:
    x = d[d.variante == v].assign(g=lambda q: q.mkt.map(gr))
    print(v); print(x.groupby(["periodo", "g"]).agg(n=("Rn", "size"), bruta=("Rb", "mean"), neta=("Rn", "mean"), coste=("Rc", "mean")).round(3).to_string())
