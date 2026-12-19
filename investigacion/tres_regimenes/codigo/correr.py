"""Corre todas las variantes en todos los mercados. Uso: python3 -I correr.py ETIQUETA HASTA(YYYY-MM-DD) CORTE(YYYY-MM-DD)
HASTA: límite de entradas. CORTE: no se carga ningún minuto >= CORTE (nunca > 2023-01-01 fuera del examen)."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from multiprocessing import Pool
from base import MERCADOS, minuto, TRAB, CORTE_NO_EXAMEN
from motor import correr_mercado


def uno(args):
    m, hasta, corte = args
    t0 = time.time()
    df, rec = correr_mercado(m, hasta, corte)
    rec["seg"] = round(time.time() - t0, 1)
    return m, df, rec


if __name__ == "__main__":
    et, h, c = sys.argv[1], sys.argv[2], sys.argv[3]
    hasta, corte = minuto(h), minuto(c)
    assert corte <= CORTE_NO_EXAMEN, "fuera del examen no se carga nada >= 2023-01-01"
    mk = sys.argv[4].split(",") if len(sys.argv) > 4 else MERCADOS
    with Pool(4) as p:
        out = p.map(uno, [(m, hasta, corte) for m in mk], chunksize=1)
    dfs = [o[1] for o in out if len(o[1])]
    df = pd.concat(dfs, ignore_index=True)
    df.to_pickle(f"{TRAB}/ops_{et}.pkl")
    json.dump({o[0]: o[2] for o in out}, open(f"{TRAB}/recuento_{et}.json", "w"), indent=1, default=int)
    print(et, len(df), {o[0]: o[2]["seg"] for o in out})
