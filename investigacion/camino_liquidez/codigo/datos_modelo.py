"""Une las tablas por mercado y arma los conjuntos Y1, Y2, Y3 (zonas reales y niveles vacios) con
la particion del preregistro (§5). Guarda trabajo/conj_*.pkl y res/exclusiones.csv."""
import os, sys, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from comun import MERCADOS, TRAB, RES, CRIPTO

VARS58 = ["d_A", "d_B", "log_dA_dB", "fuerza_A", "fuerza_B",
          "A_PD", "A_PW", "A_SES", "A_EQ1H", "A_EQ4H", "A_RED", "B_PD", "B_PW", "B_SES", "B_EQ1H", "B_EQ4H", "B_RED",
          "probada_A", "probada_B", "edad_A", "edad_B", "seg_A", "seg_B", "dens_A", "dens_B",
          "tend1H_20", "tend1H_50", "tend1H_200", "tend4H_20", "tend4H_50", "tend4H_200",
          "tend1D_20", "tend1D_50", "tend1D_200", "pend1H", "pend4H", "pend1D",
          "vol1H", "volD", "compresion", "asia", "hora", "dia", "barr_up", "barr_dn", "h_barr_up", "h_barr_dn",
          "mom1", "mom4", "mom24", "pos_dia", "pos_sem", "vela_cuerpo", "vela_mecha_sup", "vela_mecha_inf",
          "gap", "grupo", "mercado"]
assert len(VARS58) == 58
CATEG = ["mercado", "grupo", "hora", "dia"]
BINARIAS = ["A_PD", "A_PW", "A_SES", "A_EQ1H", "A_EQ4H", "A_RED", "B_PD", "B_PW", "B_SES", "B_EQ1H", "B_EQ4H",
            "B_RED", "barr_up", "barr_dn"]


def periodo(T, m):
    """T = apertura de la vela 1H (min). Fecha = fecha UTC del cierre."""
    d = pd.to_datetime((T + 60) * 60, unit="s").normalize()
    fin_ex = pd.Timestamp("2026-11-30") if m in CRIPTO else pd.Timestamp("2026-11-13")
    p = np.full(len(T), "", dtype=object)
    p[(d >= "2010-01-01") & (d <= "2018-12-21")] = "DECIDIR"
    p[(d >= "2019-01-02") & (d <= "2022-12-21")] = "VALIDAR"
    p[(d >= "2023-01-02") & (d <= fin_ex)] = "EXAMEN"
    return p


def semana(T):
    return ((T + 60) // 1440 + 3) // 7       # semanas de calendario (lunes)


def main():
    filas, infos = [], []
    for m in MERCADOS:
        with open(f"{TRAB}/inst/{m}.pkl", "rb") as f:
            d = pickle.load(f)
        X = d["X"]; info = d["info"]
        X["periodo"] = periodo(X["T"].values, m)
        X["semana"] = semana(X["T"].values)
        X["anio"] = pd.to_datetime((X["T"].values + 60) * 60, unit="s").year
        X["mkt"] = m
        info["fuera_de_particion_o_embargo"] = int((X.periodo == "").sum())
        info["empate_Y1"] = int((X.Y1 == -1).sum())
        info["empate_Y3"] = int((X.Y3_A == -1).sum() + (X.Y3_B == -1).sum())
        info["empate_Y2"] = int(((X.Y2_A == -1) & X.Y2ev_A).sum() + ((X.Y2_B == -1) & X.Y2ev_B).sum())
        info["Y2_horizonte_incompleto"] = int(((X.Y2_A == -2) & X.Y2ev_A).sum() + ((X.Y2_B == -2) & X.Y2ev_B).sum())
        info["Y2_repetidos_quitados"] = int(((X.Y2_A != -9) & ~X.Y2ev_A).sum() + ((X.Y2_B != -9) & ~X.Y2ev_B).sum())
        infos.append(info)
        filas.append(X[X.periodo != ""])
    X = pd.concat(filas, ignore_index=True)
    pd.DataFrame(infos).to_csv(f"{RES}/exclusiones.csv", index=False)
    for c in VARS58:
        X[c] = X[c].astype(np.float32) if c not in CATEG else X[c].astype(np.int16)
    comun_cols = VARS58 + ["periodo", "semana", "anio", "mkt", "i", "T", "P0", "atr", "ZA", "ZB"]
    # ---- Y1
    y1 = X[X.Y1 >= 0][comun_cols + ["Y1"]].rename(columns={"Y1": "y"}).reset_index(drop=True)
    # ---- Y3 (2 filas por instante)
    partes = []
    for lado, s in (("A", 0), ("B", 1)):
        k = X[f"Y3_{lado}"] >= 0
        p = X[k][comun_cols].copy()
        p["lado"] = s
        p["d_S"] = X.loc[k, f"d_{lado}"].values
        p["d_opp"] = X.loc[k, "d_B" if lado == "A" else "d_A"].values
        p["r"] = np.float32(0.5)
        p["y"] = X.loc[k, f"Y3_{lado}"].values
        partes.append(p)
    y3 = pd.concat(partes, ignore_index=True).sort_values(["mkt", "T", "lado"]).reset_index(drop=True)
    # ---- Y2 (eventos)
    partes = []
    for lado, s in (("A", 0), ("B", 1)):
        k = X[f"Y2ev_{lado}"].values & (X[f"Y2_{lado}"].values >= 0)
        p = X[k][comun_cols].copy()
        p["lado"] = s
        dS = X.loc[k, f"d_{lado}"].values; seg = X.loc[k, f"seg_{lado}"].values
        p["mas_alla"] = np.maximum(seg - dS, 1e-6).astype(np.float32)
        p["contraria"] = (X.loc[k, "d_A"].values + X.loc[k, "d_B"].values).astype(np.float32)
        p["y"] = X.loc[k, f"Y2_{lado}"].values
        partes.append(p)
    y2 = pd.concat(partes, ignore_index=True).sort_values(["mkt", "T", "lado"]).reset_index(drop=True)
    # ---- niveles vacios
    v = X.copy()
    v["d_A"] = v.dv_A.astype(np.float32); v["d_B"] = v.dv_B.astype(np.float32)
    v["log_dA_dB"] = np.log(v.d_A / v.d_B).astype(np.float32)
    v1 = v[v.v_Y1 >= 0][comun_cols + ["v_Y1"]].rename(columns={"v_Y1": "y"}).reset_index(drop=True)
    partes = []
    for lado, s in (("A", 0), ("B", 1)):
        k = v[f"v_Y3_{lado}"] >= 0
        p = v[k][comun_cols].copy(); p["lado"] = s
        p["d_S"] = v.loc[k, f"d_{lado}"].values; p["d_opp"] = v.loc[k, "d_B" if lado == "A" else "d_A"].values
        p["r"] = np.float32(0.5); p["y"] = v.loc[k, f"v_Y3_{lado}"].values
        partes.append(p)
    v3 = pd.concat(partes, ignore_index=True)
    partes = []
    for lado, s in (("A", 0), ("B", 1)):
        k = v[f"v_Y2ev_{lado}"].values & (v[f"v_Y2_{lado}"].values >= 0)
        p = v[k][comun_cols].copy(); p["lado"] = s
        dS = v.loc[k, f"d_{lado}"].values
        p["mas_alla"] = np.maximum(3.0 - dS, 1e-6).astype(np.float32)
        p["contraria"] = (v.loc[k, "d_A"].values + v.loc[k, "d_B"].values).astype(np.float32)
        p["y"] = v.loc[k, f"v_Y2_{lado}"].values
        partes.append(p)
    v2 = pd.concat(partes, ignore_index=True)
    # instantes completos (para operar: no se filtra por empates, que son futuro)
    inst = X[comun_cols + ["Y1", "Y3_A", "Y3_B", "seg_A", "seg_B"]].reset_index(drop=True)
    for nom, df in (("Y1", y1), ("Y2", y2), ("Y3", y3), ("vY1", v1), ("vY2", v2), ("vY3", v3), ("inst", inst)):
        df.to_pickle(f"{TRAB}/conj_{nom}.pkl")
        print(nom, len(df), df.groupby("periodo").size().to_dict(), flush=True)


if __name__ == "__main__":
    main()
