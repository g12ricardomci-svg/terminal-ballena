"""Control de mirada al futuro §4:
 (a) 1000 instantes al azar (semilla 20261218): las 58 variables y las zonas recalculadas con los datos
     1m CORTADOS en el cierre de t deben coincidir exactamente con la tabla.
 (b) 200 instantes: etiquetas Y1, Y2, Y3 recalculadas con un codigo independiente (bucle minuto a minuto).
Solo se imprime coincide / no coincide (no se miran valores de etiquetas)."""
import os, sys, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from comun import MERCADOS, SEED, TRAB, RES
import instantes as INS

VARS_CMP = None


def cargar(m):
    with open(f"{TRAB}/inst/{m}.pkl", "rb") as f:
        return pickle.load(f)["X"]


def etiqueta_lenta(m1, M, i, ZA, ZB, P0, atr):
    """Codigo independiente: recorre minuto a minuto."""
    t = m1["t"]; h = m1["h"]; l = m1["l"]
    Tbar = M.T
    # ventana: desde la apertura de la vela 1H i+1 hasta el final de la vela i+24
    ini_t = Tbar[i + 1]; fin_t = Tbar[i + 24] + 60
    a = np.searchsorted(t, ini_t); b = np.searchsorted(t, fin_t)
    tA = tB = tRA = tRB = None
    r = 0.5 * atr
    for k in range(a, b):
        if tA is None and h[k] >= ZA: tA = k
        if tB is None and l[k] <= ZB: tB = k
        if tRA is None and l[k] <= P0 - r: tRA = k
        if tRB is None and h[k] >= P0 + r: tRB = k
    if tA is not None and tA == tB: y1 = -1
    elif tA is None and tB is None: y1 = 2
    elif tB is None or (tA is not None and tA < tB): y1 = 0
    else: y1 = 1
    def y3(tS, tR):
        if tS is None: return 2
        if tR is not None and tR == tS: return -1
        if tR is None or tS < tR: return 0
        return 1
    res = {"Y1": y1, "Y3_A": y3(tA, tRA), "Y3_B": y3(tB, tRB)}
    fin1 = Tbar[i + 1] + 60
    for lado, tS, Z, sg in (("A", tA, ZA, 1), ("B", tB, ZB, -1)):
        if tS is None or t[tS] >= fin1:
            res["Y2_" + lado] = -9; continue
        # vela 1H del toque y las 24 siguientes
        j0 = int(np.searchsorted(Tbar, (t[tS] // 60) * 60))
        if j0 + 24 >= len(Tbar):
            res["Y2_" + lado] = -2; continue
        fin = np.searchsorted(t, Tbar[j0 + 24] + 60)
        x = 0.5 * atr; o_ = i_ = None
        for k in range(tS, fin):
            if o_ is None and ((h[k] >= Z + x) if sg > 0 else (l[k] <= Z - x)): o_ = k
            if i_ is None and ((l[k] <= Z - x) if sg > 0 else (h[k] >= Z + x)): i_ = k
            if o_ is not None and i_ is not None: break
        cierra = any(((M.C[j0 + q] < Z) if sg > 0 else (M.C[j0 + q] > Z)) for q in range(3))
        if o_ is not None and o_ == i_: y = -1
        elif o_ is not None and (i_ is None or o_ < i_): y = 0
        elif i_ is not None and cierra: y = 1
        else: y = 2
        res["Y2_" + lado] = y
    return res


def main():
    rng = np.random.default_rng(SEED)
    tablas = {m: cargar(m) for m in MERCADOS}
    tot = np.cumsum([0] + [len(tablas[m]) for m in MERCADOS])
    sel = np.sort(rng.choice(tot[-1], size=1000, replace=False))
    sel_lab = set(rng.choice(sel, size=200, replace=False).tolist())
    mal_var, mal_lab, filas = 0, 0, []
    por_m = {}
    for g in sel:
        k = int(np.searchsorted(tot, g, side="right") - 1)
        por_m.setdefault(MERCADOS[k], []).append((int(g), int(g - tot[k])))
    for m, lst in por_m.items():
        X = tablas[m]
        z = np.load(f"{TRAB}/m1/{m}.npz"); m1 = {kk: z[kk] for kk in "tohlc"}
        Mfull = None
        for g, r in lst:
            fila = X.iloc[r]
            i = int(fila.i)
            T = int(fila["T"])
            Xc, _, Mc = INS.construir(m, hasta_min=T + 59, solo=[i], vacio_perm=False, con_etiquetas=False)
            assert Mc.T[-1] == T, "corte mal"
            cols = [c for c in Xc.columns]
            a = Xc.iloc[0][cols].values.astype(float); b = fila[cols].values.astype(float)
            igual = np.array_equal(a, b, equal_nan=True)
            if not igual:
                mal_var += 1
                dif = [c for c, x, y in zip(cols, a, b) if not (x == y or (np.isnan(x) and np.isnan(y)))]
                print("VAR distinta", m, T, dif[:10], flush=True)
            filas.append({"mercado": m, "T": T, "vars_y_zonas_identicas": igual, "n_cols": len(cols)})
            if g in sel_lab:
                if Mfull is None:
                    from mapa_vec import Mercado
                    Mfull = Mercado(m, m1=m1)
                e = etiqueta_lenta(m1, Mfull, i, fila.ZA, fila.ZB, fila.P0, fila.atr)
                ok = all(int(fila[k]) == v for k, v in e.items())
                if not ok:
                    mal_lab += 1
                    print("ETIQUETA distinta", m, T, flush=True)
                filas[-1]["etiquetas_identicas"] = ok
    pd.DataFrame(filas).to_csv(f"{RES}/control_futuro.csv", index=False)
    nl = sum(1 for f in filas if "etiquetas_identicas" in f)
    print(f"variables+zonas con datos cortados: {1000 - mal_var}/1000 identicas; etiquetas independientes: {nl - mal_lab}/{nl}")


if __name__ == "__main__":
    main()
