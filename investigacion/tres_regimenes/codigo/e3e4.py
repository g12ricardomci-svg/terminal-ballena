"""E3 (walk-forward anclado 2019-2022) y E4 (Monte Carlo + libro 10 $).
Formal solo para variantes que pasaron E2; para el resto se calcula EN SOMBRA (dato, no cuenta, no promueve).
Uso: python3 -I e3e4.py ETIQUETA"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from analisis import *
from base import spread, desliz, MERCADOS

et = sys.argv[1]
d = cargar_ops(et)
ver = json.load(open(f"{RES}/veredicto_e1e2_decidir.json"))
ORD = {m: i for i, m in enumerate(MERCADOS)}
ANIOS = [2019, 2020, 2021, 2022]
UMBRAL = 0.05 / 12


def wf(v):
    x = d[d.variante == v]
    out = {"anios": {}}
    on_ops = []
    for Y in ANIOS:
        prev = x[x.anio < Y]
        enc = bool(prev.Rn.mean() > 0)
        y = x[x.anio == Y]
        out["anios"][Y] = {"encendida": enc, "n": len(y), "neta": round(float(y.Rn.mean()), 4),
                           "bruta": round(float(y.Rb.mean()), 4), "doble": round(float(y.Rd.mean()), 4),
                           "media_anclada_previa": round(float(prev.Rn.mean()), 4)}
        if enc:
            on_ops.append(y)
    val = x[x.periodo == "VALIDAR"]
    out["sombra_todo_VALIDAR"] = {"n": len(val), "bruta": round(float(val.Rb.mean()), 4), "neta": round(float(val.Rn.mean()), 4),
                                  "doble": round(float(val.Rd.mean()), 4), "coste": round(float(val.Rc.mean()), 4)}
    on = pd.concat(on_ops) if on_ops else x.iloc[:0]
    out["n_encendida"] = len(on)
    if len(on) == 0:
        out["criterios"] = "apagada los 4 años (media anclada <= 0): 0 operaciones cuentan"
        return out, val
    mu, se, t, p = t_agrupado(on.Rn, on.semana)
    anos_pos = sum(1 for Y in ANIOS if out["anios"][Y]["encendida"] and out["anios"][Y]["neta"] > 0)
    sin5 = on.Rn.sort_values().iloc[:-5].mean() if len(on) > 5 else np.nan
    pm = on.groupby("mkt").Rn.agg(["size", "mean", "sum"])
    pm10 = pm[pm["size"] >= 10]
    frac_pos = float((pm10["mean"] > 0).mean()) if len(pm10) else np.nan
    tot = on.Rn.sum()
    max_aporte = float(pm["sum"].max() / tot) if tot > 0 else np.nan
    gem = gemelas_sorteo(on, "gemL_neto", "gemS_neto")
    pct_gem = float((gem < mu).mean() * 100)
    fo = d[(d.variante == FUERA.get(v, v)) & (d.periodo == "VALIDAR")]
    c = {"1_media_neta": round(mu, 4), "1_p": p, "1_pasa": bool(mu > 0 and p < UMBRAL),
         "2_anios_pos": anos_pos, "2_pasa": anos_pos >= 3,
         "3_doble": round(float(on.Rd.mean()), 4), "3_pasa": bool(on.Rd.mean() > 0),
         "4_sin5": round(float(sin5), 4), "4_pasa": bool(sin5 > 0),
         "5_frac_mercados_pos": frac_pos, "5_max_aporte": max_aporte,
         "5_pasa": bool(frac_pos >= 0.6 and (max_aporte <= 0.4 if np.isfinite(max_aporte) else False)),
         "6_pct_gemela": pct_gem, "6_fuera_neta": round(float(fo.Rn.mean()), 4) if len(fo) else None,
         "6_pasa": bool(pct_gem >= 99.6 and len(fo) and mu >= fo.Rn.mean() + 0.03)}
    c["PASA"] = all(c[k] for k in c if k.endswith("_pasa"))
    out["criterios"] = c
    return out, val


def libro10(x, sin_saldo=False):
    """Libro 10 $: una posición a la vez en todos los mercados; desempate por orden de §5.
    sin_saldo=True: secuencia que la cuenta PODRÍA tomar (una a la vez, riesgo con 0,01 <= 5 $), sin mirar el saldo
    (es la bolsa de operaciones para el Monte Carlo del libro 10 $; corrección del 19-dic, ver REGISTRO)."""
    x = x.assign(o=x.mkt.map(ORD)).sort_values(["t_ent", "o"])
    sal = 10.0; libre = -1
    filas = []
    nocabe = sobre = 0
    for r in x.itertuples():
        if r.t_ent <= libre:
            continue
        spr = spread(r.mkt); sd = desliz(r.mkt, r.ent)
        r01 = (r.dist_sl + spr + sd) * r.usd_unidad
        if r01 > 5.0 or (not sin_saldo and r01 > 0.5 * sal):
            nocabe += 1
            continue
        lot = max(1, int(math.floor(0.50 / r01 + 1e-12)))
        sobre += int(r01 > 0.5)
        pnl = r.neto_p * r.usd_unidad * lot
        sal += pnl
        libre = r.t_sal
        filas.append({"t_ent": r.t_ent, "semana": r.semana, "anio": r.anio, "r01": r01, "lot": lot, "pnl": pnl,
                      "Rn": r.Rn, "saldo": sal})
        if sal <= 1.0 and not sin_saldo:
            break
    return pd.DataFrame(filas), nocabe, sobre


def maxdd(c):
    pk = np.maximum.accumulate(np.concatenate([np.zeros((c.shape[0], 1)), c], axis=1), axis=1)[:, 1:]
    return (pk - c).max(axis=1)


def peor_racha(R):
    neg = R < 0
    best = np.zeros(R.shape[0], int); cur = np.zeros(R.shape[0], int)
    for j in range(R.shape[1]):
        cur = np.where(neg[:, j], cur + 1, 0)
        best = np.maximum(best, cur)
    return best


def boot_semanas(sem_ops, H, nsim, rng, media=4):
    """Bootstrap estacionario por semanas (Politis-Romano). sem_ops: lista de arrays (una por semana, en orden)."""
    W = len(sem_ops)
    out = []
    for _ in range(nsim):
        seq = []
        k = rng.integers(W)
        while len(seq) < H:
            seq.extend(sem_ops[k])
            k = rng.integers(W) if rng.random() < 1.0 / media else (k + 1) % W
        out.append(seq[:H])
    return np.array(out)


def mc(val, lib, nombre, rng):
    res = {}
    H = max(1, int(round(len(val) / 4)))
    R = val.sort_values("t_ent").Rn.values
    res["horizonte_R"] = H
    # (a) reordenar
    A = np.array([rng.permutation(R)[:H] for _ in range(10000)])
    # (b) bootstrap por semanas
    semanas = pd.date_range("2019-01-01", "2022-12-31", freq="W-MON")
    vs = val.sort_values("t_ent")
    g = vs.groupby("semana").Rn.apply(np.array).to_dict()
    todas = sorted(set(int(s.isocalendar()[0]) * 100 + int(s.isocalendar()[1]) for s in semanas))
    sem_ops = [g.get(w, np.array([])) for w in todas]
    B = boot_semanas(sem_ops, H, 10000, rng)
    for k, M in (("reordenar", A), ("bootstrap", B)):
        c = np.cumsum(M, axis=1)
        dd = maxdd(c); pr = peor_racha(M)
        res[k] = {"dd_R_mediana": float(np.median(dd)), "dd_R_peor5": float(np.percentile(dd, 95)),
                  "racha_peor5": float(np.percentile(pr, 95)), "suma_R_mediana": float(np.median(c[:, -1]))}
        # teórica 1 %
        sal = 10 * np.cumprod(1 + 0.01 * M, axis=1)
        res[k]["teor1pct"] = {"final_mediana": float(np.median(sal[:, -1])), "final_peor5": float(np.percentile(sal[:, -1], 5)),
                              "P_ruina(<=5$)": float((sal.min(axis=1) <= 5).mean())}
    real = np.cumsum(R[:H]) if len(R) >= H else np.cumsum(R)
    res["dd_real_primer_anio_R"] = float(maxdd(real[None, :])[0]) if len(real) else None
    res["dd_real_4anios_R"] = float(maxdd(np.cumsum(R)[None, :])[0]) if len(R) else None
    # libro 10 $
    if len(lib):
        H10 = max(1, int(round(len(lib) / 4)))
        P = lib.pnl.values; r01 = lib.r01.values; lot = lib.lot.values
        minr = r01.min()
        out = {}
        for k in ("reordenar", "bootstrap"):
            if k == "reordenar":
                idx = np.array([rng.permutation(len(P))[:H10] for _ in range(10000)])
            else:
                g = lib.assign(ix=np.arange(len(lib))).groupby("semana").ix.apply(np.array).to_dict()
                so = [g.get(w, np.array([], int)) for w in todas]
                idx = boot_semanas(so, H10, 10000, rng).astype(int)
            sal = np.full(10000, 10.0); mn = sal.copy(); quiebra = np.zeros(10000, bool)
            for j in range(idx.shape[1]):
                q = idx[:, j]
                cabe = (r01[q] <= 0.5 * sal) & ~quiebra
                sal = sal + np.where(cabe, P[q], 0.0)
                mn = np.minimum(mn, sal)
                quiebra |= (sal <= 1.0) | (0.5 * sal < minr)
            out[k] = {"horizonte": H10, "final_mediana": float(np.median(sal)), "final_peor5": float(np.percentile(sal, 5)),
                      "P_ruina(<=5$ en algún momento)": float((mn <= 5).mean()), "P_ruina(final<=5$)": float((sal <= 5).mean()),
                      "P_quiebra": float(quiebra.mean())}
            out[k]["pasa"] = bool(out[k]["P_ruina(<=5$ en algún momento)"] <= 0.10 and out[k]["P_quiebra"] <= 0.02 and
                                  out[k]["final_mediana"] > 10)
        res["libro10"] = out
    return res


if __name__ == "__main__":
    rng = np.random.default_rng(SEMILLA)
    todo = {}
    for v in BASES + RELAJ + CTRL:
        w, val = wf(v)
        formal = bool(ver.get(v, {}).get("E2")) if v not in CTRL else False
        w["formal"] = formal
        lib, nocabe, sobre = libro10(d[(d.variante == v) & (d.periodo == "VALIDAR")])
        w["libro10_VALIDAR"] = {"ops": len(lib), "no_cabe": nocabe, "sobre_riesgo": sobre,
                               "saldo_final": float(lib.saldo.iloc[-1]) if len(lib) else 10.0,
                               "saldo_min": float(lib.saldo.min()) if len(lib) else 10.0,
                               "lote_medio": float(lib.lot.mean()) if len(lib) else None}
        libD, ncD, sbD = libro10(d[(d.variante == v) & (d.periodo == "DECIDIR")])
        w["libro10_DECIDIR"] = {"ops": len(libD), "no_cabe": ncD, "sobre_riesgo": sbD,
                               "saldo_final": float(libD.saldo.iloc[-1]) if len(libD) else 10.0,
                               "saldo_min": float(libD.saldo.min()) if len(libD) else 10.0}
        if v not in CTRL:
            bolsa, _, _ = libro10(d[(d.variante == v) & (d.periodo == "VALIDAR")], sin_saldo=True)
            w["bolsa10_VALIDAR"] = {"ops": len(bolsa), "pnl_medio": float(bolsa.pnl.mean()) if len(bolsa) else None,
                                     "riesgo01_medio": float(bolsa.r01.mean()) if len(bolsa) else None,
                                     "frac_sobre_riesgo": float((bolsa.r01 > 0.5).mean()) if len(bolsa) else None}
            w["E4"] = mc(val, bolsa, v, rng)
        todo[v] = w
        print(v, "formal" if formal else "SOMBRA", json.dumps(w["anios"]), w["sombra_todo_VALIDAR"])
    json.dump(todo, open(f"{RES}/e3e4_{et}.json", "w"), indent=1, default=float, ensure_ascii=False)
