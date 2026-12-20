"""Control obligatorio §2: en 500 instantes al azar (semilla 20261218) las zonas de mapa_vec deben ser
IDENTICAS a las de mapa_liquidez.analizar(tf='1h') sobre los mismos datos 1H cortados en t.
El corte diario del preregistro (22:00 UTC) se inyecta en mapa_liquidez.clave_dia."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(1, "/home/user/terminal-ballena")
import numpy as np
import pandas as pd
import mapa_liquidez as ML
from comun import MERCADOS, SEED, RES, CRIPTO
from mapa_vec import Mercado

ML.clave_dia = lambda idx, conv: (idx + pd.Timedelta(hours=2)).date


def comparar(za, zb):
    if len(za) != len(zb):
        return False, f"n {len(za)} vs {len(zb)}"
    for a, b in zip(za, zb):
        if abs(a["precio"] - b["precio"]) > 1e-9 * abs(b["precio"]) or a["fuerza"] != b["fuerza"] \
                or a["tipos"] != b["tipos"]:
            return False, f"{a} vs {b}"
    return True, ""


def main(n=500, semilla=SEED, salida="control_mapa"):
    rng = np.random.default_rng(semilla)
    mk = {}
    # instantes elegibles: todos los cierres 1H con >=200 dias completos de historia y desde 2010
    pool = []
    for m in MERCADOS:
        M = Mercado(m)
        mk[m] = M
        ok = np.nonzero((M.D >= 200) & (M.T >= 1262304000 // 60))[0]
        pool.append((m, ok))
    tot = sum(len(o) for _, o in pool)
    elegidos = np.sort(rng.choice(tot, size=n, replace=False))
    acum = np.cumsum([0] + [len(o) for _, o in pool])
    fallos, res = 0, []
    for g in elegidos:
        k = int(np.searchsorted(acum, g, side="right") - 1)
        m, ok = pool[k]
        i = int(ok[g - acum[k]])
        M = mk[m]
        df = pd.DataFrame({"o": M.O[:i + 1], "h": M.H[:i + 1], "l": M.L[:i + 1], "c": M.C[:i + 1]},
                          index=pd.to_datetime(M.T[:i + 1] * 60, unit="s", utc=True))
        ahora = pd.Timestamp((int(M.T[i]) + 60) * 60, unit="s", tz="UTC")
        mio = M.mapa(i)
        ref = ML.analizar(df, "1h", "utc", ahora, mio["paso"])
        ok1, msg1 = comparar(mio["arriba"], ref["arriba"])
        ok2, msg2 = comparar(mio["abajo"], ref["abajo"])
        ok3 = abs(mio["atr"] - ref["atr"]) <= 1e-12 * ref["atr"]
        ok4 = mio["barridos"] == ref["barridos"]
        bien = ok1 and ok2 and ok3 and ok4
        fallos += not bien
        res.append({"mercado": m, "t": str(df.index[-1]), "ok": bien, "zonas_arriba": len(ref["arriba"]),
                    "zonas_abajo": len(ref["abajo"]), "msg": (msg1 + " | " + msg2 + f" atr {ok3} barr {ok4}")[:400]})
        if not bien:
            print("FALLO", m, df.index[-1], msg1, msg2, ok3, ok4, mio["barridos"], ref["barridos"], flush=True)
    pd.DataFrame(res).to_csv(f"{RES}/{salida}.csv", index=False)
    print(f"{salida}: {n - fallos}/{n} identicos; zonas comparadas:",
          sum(r["zonas_arriba"] + r["zonas_abajo"] for r in res))
    return fallos


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
