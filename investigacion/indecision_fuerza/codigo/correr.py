"""Corre P1 y P2 en DECIDIR+VALIDAR (nada >= 2023-01-01 se carga). Uso: python3 -I correr.py REGLA [TFS] [MERCADOS]
REGLA: base | RL1 | RL2 (las relajaciones solo si una tf muere en E1 por falta de operaciones, §8)."""
import sys, os, time, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from multiprocessing import Pool
from indec import *


def uno(args):
    m, regla, tfs = args
    t0 = time.time()
    M = Mercado(m, CORTE_NO_EXAMEN)
    assert M.t.max() < CORTE_NO_EXAMEN
    an = pd.Series(anio(M.t)).value_counts().sort_index()
    out = {"mkt": m, "min_por_anio": {int(a): int(n) for a, n in an.items()}, "picos_1m": M.npicos,
           "dias_malos": len(M.malos), "tf": {}}
    mi = MERCADOS.index(m)
    for tfn, tf in TFS.items():
        if tfn not in tfs:
            continue
        V = velas(M.d, tf)
        rng = np.random.default_rng([SEMILLA, mi, tf])
        P1, bdia, best, azar, rec1 = p1_mercado(M, V, tf, PARAM[regla], rng)
        P2, rec2 = p2_mercado(M, V, tf, PARAM[regla], regla)
        out["tf"][tfn] = {"P1": P1, "base_dia": bdia, "base_est": best, "azar": azar, "rec_p1": rec1, "rec_p2": rec2,
                          "velas": len(V["C"]), "incompletas": V["incompletas"], "P2": P2}
    out["seg"] = round(time.time() - t0, 1)
    pickle.dump(out, open(f"{TRAB}/m_{regla}_{m}.pkl", "wb"))
    return m, out["seg"]


if __name__ == "__main__":
    regla = sys.argv[1]
    tfs = sys.argv[2].split(",") if len(sys.argv) > 2 else list(TFS)
    mk = sys.argv[3].split(",") if len(sys.argv) > 3 else MERCADOS
    with Pool(4) as p:
        for m, s in p.imap_unordered(uno, [(m, regla, tfs) for m in mk]):
            print(m, s, flush=True)
