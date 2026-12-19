"""Análisis por bloque. Uso: python3 -I analisis.py DECIDIR|VALIDAR [REGLA]
DECIDIR: lista de datos, P1 (bloque 1), P2 E1/E2 (16 combinaciones + control + gemela).
VALIDAR: P1 (bloque 2) y P2 en VALIDAR (formal E3 solo para supervivientes de E2; el resto EN SOMBRA, no cuenta)."""
import sys, os, pickle, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from indec import *

BLK = {"DECIDIR": 1, "VALIDAR": 2}[sys.argv[1]]
NOMB = sys.argv[1]
REGLA = sys.argv[2] if len(sys.argv) > 2 else "base"
TFN = {v: k for k, v in TFS.items()}


def cargar_todo():
    P1, BD, AZ, P2, REC, LISTA = [], [], {}, [], {}, []
    for m in MERCADOS:
        o = pickle.load(open(f"{TRAB}/m_{REGLA}_{m}.pkl", "rb"))
        LISTA.append({"mkt": m, **{str(a): n for a, n in o["min_por_anio"].items()}})
        for tfn, x in o["tf"].items():
            tf = TFS[tfn]
            P1.append(x["P1"]); BD.append(x["base_dia"])
            a = x["azar"][BLK]
            z = AZ.setdefault(tf, {"s": np.zeros(1000), "n": 0, "esp": 0.0})
            z["s"] += a["suma_sorteos"]; z["n"] += a["n"]; z["esp"] += a["suma_esperada"]
            if len(x["P2"]):
                P2.append(x["P2"])
            REC[(m, tfn)] = {"p1": x["rec_p1"], "p2": x["rec_p2"], "velas": x["velas"], "incompletas": x["incompletas"]}
    return (pd.concat(P1, ignore_index=True), pd.concat(BD, ignore_index=True), AZ, pd.concat(P2, ignore_index=True), REC,
            pd.DataFrame(LISTA).fillna(0))


def se_dif(xa, ga, xb=None, gb=None, nb_d=None, sb_d=None):
    """Media A − media B con error estándar agrupado por día. B como filas (xb, gb) o como sumas por día (nb_d, sb_d: Series)."""
    xa = np.asarray(xa, float); na = len(xa); ma = xa.mean()
    ia = pd.Series(xa - ma).groupby(np.asarray(ga)).sum() / na
    if xb is not None:
        xb = np.asarray(xb, float); nb = len(xb); mb = xb.mean() if nb else 0.0
        ib = pd.Series(xb - mb).groupby(np.asarray(gb)).sum() / nb if nb else pd.Series(dtype=float)
    elif nb_d is not None:
        nb = nb_d.sum(); mb = sb_d.sum() / nb
        ib = (sb_d - nb_d * mb) / nb
    else:
        nb = 0; mb = 0.0; ib = pd.Series(dtype=float)
    infl = ia.sub(ib, fill_value=0.0)
    G = len(infl)
    se = math.sqrt((infl ** 2).sum() * G / max(G - 1, 1))
    dif = ma - mb
    t = dif / se if se > 0 else np.nan
    p = 0.5 * math.erfc(t / math.sqrt(2)) if np.isfinite(t) else np.nan
    return dif, se, t, p, ma, mb


def t_media(x, g):
    d, se, t, p, ma, _ = se_dif(x, g)
    return ma, se, t, p


def p1(P1, BD, AZ):
    out = []
    pm = []
    for tf in TFS.values():
        A = P1[(P1.tf == tf) & (P1.blk == BLK) & (P1.grupo == "IF")]
        Cc = P1[(P1.tf == tf) & (P1.blk == BLK) & (P1.grupo == "CTL")]
        B = BD[(BD.tf == tf) & (BD.blk == BLK)].groupby("dia")[["size", "sum"]].sum()
        dA = se_dif(A.C1, A.dia, Cc.C1, Cc.dia)
        dB = se_dif(A.C1, A.dia, nb_d=B["size"], sb_d=B["sum"])
        z = AZ[tf]
        azar = z["s"] / max(z["n"], 1)
        r = {"tf": TFN[tf], "n_IF": len(A), "n_CTL": len(Cc), "n_base": int(B["size"].sum()),
             "C1_IF": dA[4], "C1_CTL": dA[5], "C1_base": dB[5], "C1_azar_media": float(azar.mean()),
             "base_estratos_IF": z["esp"] / max(z["n"], 1),
             "azar_menos_base_estratos": float(azar.mean() - z["esp"] / max(z["n"], 1)),
             "azar_menos_base": float(azar.mean() - dB[5]),
             "dA": dA[0], "se_dA": dA[1], "t_dA": dA[2], "p_dA": dA[3],
             "dB": dB[0], "se_dB": dB[1], "t_dB": dB[2], "p_dB": dB[3],
             "Pmismo_IF": float(A.mismo.mean()), "Pmismo_CTL": float(Cc.mismo.mean()),
             "C3_IF": float(A.C3.mean()), "C3_CTL": float(Cc.C3.mean()),
             "mercados_dA_pos": int(sum((g.C1.mean() > Cc[Cc.mkt == m].C1.mean()) for m, g in A.groupby("mkt"))),
             "anios_dA_pos": f"{int(sum((g.C1.mean() > Cc[Cc.anio == y].C1.mean()) for y, g in A.groupby('anio')))}/{A.anio.nunique()}"}
        r["pasa_dA"] = bool(r["p_dA"] < 0.05 / 8 and r["dA"] > 0)
        r["pasa_dB"] = bool(r["p_dB"] < 0.05 / 8 and r["dB"] > 0)
        out.append(r)
        for m in MERCADOS:
            a = A[A.mkt == m]; c = Cc[Cc.mkt == m]
            pm.append({"tf": TFN[tf], "mkt": m, "n_IF": len(a), "C1_IF": a.C1.mean(), "n_CTL": len(c), "C1_CTL": c.C1.mean()})
    return pd.DataFrame(out), pd.DataFrame(pm)


def prep(P2):
    d = P2[P2.blk == BLK].copy()
    d["Rb"] = d.bruto_p / d.R_p
    d["Rn"] = d.neto_p / d.R_p
    d["Rc"] = d.coste_p / d.R_p
    d["Rd"] = d.Rb - 2 * d.Rc
    d["r01"] = (d.R_p + 2 * d.sd) * d.usd_unidad   # riesgo en $ con 0,01 lote hasta el SL (con desliz doble)
    return d


def gem_t(x, n=1000):
    rng = np.random.default_rng(SEMILLA)
    L = x.gemL_b.values; S = x.gemS_b.values
    g = pd.factorize(x.dia.values)[0]
    G = g.max() + 1
    med = np.empty(n); ts = np.empty(n)
    for k in range(n):
        v = np.where(rng.random(len(L)) < 0.5, L, S)
        mu = v.mean()
        s = np.bincount(g, weights=v - mu, minlength=G)
        se = math.sqrt((s ** 2).sum() * G / max(G - 1, 1)) / len(v)
        med[k] = mu; ts[k] = mu / se if se > 0 else 0
    return med, ts


def p2(d):
    filas = []
    for tf in TFS.values():
        for var in VARS:
            x = d[(d.tf == tf) & (d["var"] == var) & (d.grupo == "IF")]
            c = d[(d.tf == tf) & (d["var"] == var) & (d.grupo == "CTL")]
            r = {"comb": f"{TFN[tf]} {var}", "n": len(x), "n_ctl": len(c)}
            pm = x.groupby("mkt").size()
            r["mercados>=5"] = int((pm >= 5).sum())
            r["anios"] = int(x.anio.nunique())
            if len(x):
                mu, se, t, p = t_media(x.Rn, x.dia)
                r.update({"bruta": x.Rb.mean(), "neta": mu, "t_neta": t, "p_neta": p, "doble": x.Rd.mean(),
                          "coste_medio_R": x.Rc.mean(), "coste_mediano_R": x.Rc.median(), "pct_coste>0.3R": (x.Rc > 0.3).mean() * 100,
                          "neta_ctl": c.Rn.mean() if len(c) else np.nan, "bruta_ctl": c.Rb.mean() if len(c) else np.nan,
                          "pct_TP": (x.motivo == "TP").mean() * 100, "pct_SL": (x.motivo == "SL").mean() * 100,
                          "pct_cabe(<=0.5$)": (x.r01 <= 0.5).mean() * 100, "pct_sobre_riesgo": ((x.r01 > 0.5) & (x.r01 <= 5)).mean() * 100,
                          "pct_no_cabe(>5$)": (x.r01 > 5).mean() * 100})
                med, ts = gem_t(x)
                r["gemela_bruta_media"] = float(med.mean()); r["gemela_|t|_mediana"] = float(np.median(np.abs(ts)))
                r["gemela_neta_p99"] = None
                # E1
                r["E1"] = bool(len(x) >= 300 and len(c) >= 100 and r["mercados>=5"] >= 12)
                r["E2_bruta>0"] = bool(r["bruta"] > 0); r["E2_neta>0"] = bool(mu > 0); r["E2_doble>0"] = bool(r["doble"] > 0)
                r["E2_vs_ctl+0.03"] = bool(mu >= r["neta_ctl"] + 0.03)
                r["E2_p<0.05/16"] = bool(p < 0.05 / 16)
                r["E2"] = bool(r["E1"] and r["E2_bruta>0"] and r["E2_neta>0"] and r["E2_doble>0"] and r["E2_vs_ctl+0.03"] and r["E2_p<0.05/16"])
                r["alerta_gemela"] = bool(r["gemela_|t|_mediana"] > 3)
            filas.append(r)
    return pd.DataFrame(filas)


def diag(r):
    if not r.get("E1", False):
        return "E1", "CÓDIGO (0 o casi 0)" if r["n"] < 30 else "DATOS/MERCADO (pocas)"
    if r["alerta_gemela"]:
        return "E2", "CÓDIGO o DATOS (gemela |t|>3)"
    if r["bruta"] <= 0:
        return "E2", "MERCADO (bruta ≤ 0)"
    if r["neta"] <= 0:
        return "E2", "MERCADO + COSTE (bruta > 0, neta ≤ 0)"
    if not r["E2"]:
        return "E2", "MERCADO (no supera control/p/doble)"
    return "—", "sigue"


if __name__ == "__main__":
    P1, BD, AZ, P2, REC, LISTA = cargar_todo()
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60)
    pre = f"{RES}/{REGLA}_{NOMB}"
    if BLK == 1:
        LISTA.to_csv(f"{RES}/datos_minutos_por_anio.csv", index=False)
        L = LISTA.set_index("mkt")
        falt = [(m, y, int(L.loc[m, str(y)])) for m in L.index for y in range(2010, 2023)
                if str(y) in L.columns and L.loc[m, str(y)] < 200000 and not (m in CRIPTO and y < 2018)]
        print("par-años 2010-2022 con < 200.000 minutos:", falt)
        rc = pd.DataFrame([{"mkt": m, "tf": tf, **{f"IF_{k}": v for k, v in r["p1"]["IF"].items()},
                            "velas": r["velas"], "incompletas": r["incompletas"], "base_pico": r["p1"]["BASE"]["pico"]}
                           for (m, tf), r in REC.items()])
        rc.to_csv(f"{RES}/recuento_p1_por_mercado.csv", index=False)
        print(rc.groupby("tf")[[c for c in rc.columns if c.startswith("IF_")] + ["velas", "incompletas"]].sum())
        rp = {}
        for (m, tf), r in REC.items():
            for k, v in r["p2"].items():
                acc = rp.setdefault((tf, k), {})
                for a, b in v.items():
                    acc[a] = acc.get(a, 0) + b
        rp = pd.DataFrame([{"tf": tf, "comb": k, **v} for (tf, k), v in rp.items()])
        rp.to_csv(f"{RES}/recuento_p2.csv", index=False)
        print(rp.to_string(index=False))
    T1, PM = p1(P1, BD, AZ)
    T1.to_csv(f"{pre}_P1.csv", index=False); PM.to_csv(f"{pre}_P1_por_mercado.csv", index=False)
    print(T1.T.to_string())
    d = prep(P2)
    T2 = p2(d)
    T2[["donde", "diag"]] = [diag(r) for r in T2.to_dict("records")]
    T2.to_csv(f"{pre}_P2.csv", index=False)
    print(T2.T.to_string())
    cm = d[d.grupo == "IF"].groupby(["tf", "var", "mkt"]).agg(n=("Rn", "size"), bruta=("Rb", "mean"), neta=("Rn", "mean"),
                                                            coste_medio=("Rc", "mean"), coste_mediano=("Rc", "median"),
                                                            pct_coste_gt_03=("Rc", lambda s: (s > 0.3).mean() * 100))
    cm.to_csv(f"{pre}_P2_por_mercado.csv")
