"""Diagnóstico DATOS (no rescate): operaciones cuyo día de referencia D-1 es un 'día malo' (falta > 20 % de 07-17 UTC)
o cuya vela diaria D-1 tiene < 1.000 minutos (forex). Solo informa; no cambia ningún veredicto."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from multiprocessing import Pool
from base import MERCADOS, CRIPTO, cargar, diarias, dias_malos, clave_dia
from analisis import cargar_ops, BASES, RELAJ, CTRL


def info(m):
    d = cargar(m); D = diarias(d, m)
    return m, D["dia"], D["n"], set(dias_malos(d, m).tolist())


if __name__ == "__main__":
    with Pool(4) as p:
        I = {m: (a, b, c) for m, a, b, c in p.map(info, MERCADOS)}
    o = cargar_ops("validar")
    o["D"] = [int(clave_dia(t, m)) for t, m in zip(o.t_ent.values, o.mkt.values)]
    o.loc[o.variante.str.startswith("HV"), "D"] = o.loc[o.variante.str.startswith("HV"), "i"]
    prev_malo = []; prev_n = []
    for m, g in o.groupby("mkt"):
        dia, n, malos = I[m]
        k = np.searchsorted(dia, g.D.values) - 1
        prev_malo.append(pd.Series([int(dia[j]) in malos for j in k], index=g.index))
        prev_n.append(pd.Series(n[k], index=g.index))
    o["prev_malo"] = pd.concat(prev_malo); o["prev_n"] = pd.concat(prev_n)
    o["prev_corto"] = (o.prev_n < 1000) & ~o.mkt.isin(CRIPTO)
    for per in ("DECIDIR", "VALIDAR"):
        x = o[(o.periodo == per) & o.variante.isin(BASES + RELAJ + CTRL)]
        g = x.groupby("variante").apply(lambda q: pd.Series({
            "n": len(q), "D-1_malo": int(q.prev_malo.sum()), "D-1_<1000min": int(q.prev_corto.sum()),
            "neta_todas": q.Rn.mean(), "neta_sin_D-1_malo_o_corto": q[~q.prev_malo & ~q.prev_corto].Rn.mean(),
            "bruta_sin": q[~q.prev_malo & ~q.prev_corto].Rb.mean(),
            "neta_solo_afectadas": q[q.prev_malo | q.prev_corto].Rn.mean()}), include_groups=False)
        print(per); print(g.round(4).to_string())
