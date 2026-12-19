"""Prueba de truncado del régimen (§1): 1.000 días al azar (<= 2022), etiqueta recalculada cortando en D-1 22:00 UTC."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from multiprocessing import Pool
from base import (MERCADOS, SEMILLA, cargar, diarias, indicadores_diarios, etiquetas, clave_dia, TRAB, RES,
                  CORTE_NO_EXAMEN, minuto)


def prueba(args):
    m, dias = args
    d = cargar(m)
    D = diarias(d, m); I = indicadores_diarios(D)
    out = []
    for di in dias:
        k = int(np.searchsorted(D["dia"], di) - 1)
        corte = int(di) * 1440 - 120
        n = int(np.searchsorted(d["t"], corte))
        dt = {x: v[:n] for x, v in d.items()}
        D2 = diarias(dt, m); I2 = indicadores_diarios(D2)
        k2 = len(D2["C"]) - 1
        a = [x[0] for x in etiquetas(I, np.array([k]))] + [bool(I["nr7"][k]), float(I["dir"][k])]
        b = [x[0] for x in etiquetas(I2, np.array([k2]))] + [bool(I2["nr7"][k2]), float(I2["dir"][k2])]
        num = all(np.isclose(I[x][k], I2[x][k2], rtol=1e-12, atol=1e-12, equal_nan=True)
                  for x in ("er", "adx", "pct", "atr"))
        mismo_dia = D["dia"][k] == D2["dia"][k2]
        out.append({"m": m, "dia": int(di), "ok": bool(a == b and num and mismo_dia), "etq": [bool(x) for x in a[:4]]})
    return out


if __name__ == "__main__":
    rng = np.random.default_rng(SEMILLA)
    lim = CORTE_NO_EXAMEN // 1440
    # días con régimen válido de cada mercado, <= 2022
    pool = []
    for m in MERCADOS:
        d = cargar(m); D = diarias(d, m)
        ds = D["dia"][250:]
        ds = ds[ds < lim]
        pool += [(m, int(x)) for x in ds]
    sel = rng.choice(len(pool), 1000, replace=False)
    por = {}
    for s in sel:
        m, di = pool[s]
        por.setdefault(m, []).append(di)
    with Pool(4) as p:
        res = sum(p.map(prueba, list(por.items())), [])
    ok = sum(r["ok"] for r in res)
    json.dump(res, open(f"{RES}/truncado.json", "w"))
    print(f"truncado: {ok}/{len(res)} coinciden; fallos: {[r for r in res if not r['ok']][:5]}")
    import collections
    print("etiquetas en la muestra (val, ten, ran, com):", collections.Counter(tuple(r["etq"]) for r in res).most_common())
