"""Evalua un bloque (P1 y P2) con los criterios del preregistro 0a3e0c6.
Uso: python3 -I evaluar.py BLOQUE   -> res/<BLOQUE>_p1.csv, res/<BLOQUE>_p2.csv, res/<BLOQUE>_resumen.json"""
import os, sys, pickle, json, math, gc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from scipy.stats import norm, skew, kurtosis
from comun import *

Z99 = norm.ppf(0.99)


# ---------------------------------------------------------------- utilidades
def p_una(z):
    return float(norm.sf(z))


def media_cluster(y, dk):
    """Media y error estandar agrupado por dia (todos los mercados del dia juntos)."""
    n = len(y)
    if n < 2:
        return float("nan"), float("nan")
    mu = float(np.mean(y, dtype=np.float64))
    u, inv = np.unique(dk, return_inverse=True)
    e = np.bincount(inv, weights=y.astype(np.float64) - mu)
    G = len(u)
    se = math.sqrt(G / max(G - 1, 1) * float((e ** 2).sum())) / n
    return mu, se


def dsr(r, N, Vsr):
    T = len(r)
    if T < 3 or not np.isfinite(Vsr):
        return float("nan")
    r = r.astype(np.float64)
    sr = r.mean() / r.std(ddof=1)
    g3 = skew(r); g4 = kurtosis(r, fisher=False)
    em = 0.5772156649
    sr0 = math.sqrt(Vsr) * ((1 - em) * norm.ppf(1 - 1 / N) + em * norm.ppf(1 - 1 / (N * math.e)))
    den = math.sqrt(max(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2, 1e-12))
    return float(norm.cdf((sr - sr0) * math.sqrt(T - 1) / den))


def conversion():
    """Media anual del cambio para pasar la moneda cotizada a USD (para la cuenta de 10 $)."""
    f = f"{TRAB}/conv.json"
    if os.path.exists(f):
        return {k: {int(a): b for a, b in v.items()} for k, v in json.load(open(f)).items()}
    out = {}
    for p in ["GBPUSD", "AUDUSD", "NZDUSD", "USDJPY", "USDCHF", "USDCAD"]:
        z = np.load(f"{M1}/{p}.npz")
        t = z["t"]; c = z["c"]
        yr = (t // 1440).astype("datetime64[D]").astype("datetime64[Y]").astype(int) + 1970
        s = pd.Series(c).groupby(yr).mean()
        out[p] = {int(a): float(b) for a, b in s.items()}
    json.dump(out, open(f, "w"))
    return out


def usd_por_unidad(m, yr, e0, conv):
    """USD que vale 1 unidad de precio con 0,01 lote (1.000 unidades forex; 0,01 moneda en cripto)."""
    if m in CRIPTO:
        return np.full(len(yr), 0.01)
    q = m[3:]
    if q == "USD":
        f = np.ones(len(yr))
    elif m.startswith("USD"):
        f = 1.0 / e0
    else:
        tab = {"GBP": ("GBPUSD", False), "AUD": ("AUDUSD", False), "NZD": ("NZDUSD", False),
               "JPY": ("USDJPY", True), "CHF": ("USDCHF", True), "CAD": ("USDCAD", True)}[q]
        v = np.array([conv[tab[0]][int(y)] for y in yr])
        f = 1.0 / v if tab[1] else v
    return 1000.0 * f


# ---------------------------------------------------------------- carga
def cargar_bloque(bloque):
    conv = conversion()
    P1 = []; OPS = {}; GEM = {}; EXCL = []; CTRL = {"azar_real": [], "futuro": [], "velas": []}
    for m in MERCADOS:
        f = f"{TRAB}/{bloque}/{m}.pkl"
        d = pickle.load(open(f, "rb"))
        for tf, df in d["p1"].items():
            df = df.copy(); df["m"] = m; df["tf"] = tf
            P1.append(df)
        for key, o in d["ops"].items():
            yr = o["yr"]
            usd = usd_por_unidad(m, yr, o["e0"], conv) * o["R"]
            OPS.setdefault(key, []).append(pd.DataFrame({
                "m": m, "dk": o["dk"], "yr": yr, "hb": o["hb"], "net": o["net"], "net2": o["net2"],
                "bruto": o["bruto"], "coste": o["coste"], "tipo": o["tipo"], "Rusd": usd.astype(np.float32),
                "est": yr.astype(np.int32) * 10 + o["hb"]}))
        for key, g in d["gem"].items():
            s = pd.DataFrame({"est": g["est"], "x": g["net"].astype(np.float64)})
            s["x2"] = s.x ** 2
            a = s.groupby("est").agg(n=("x", "size"), sx=("x", "sum"), sx2=("x2", "sum")).reset_index()
            a["m"] = m
            GEM.setdefault(key, []).append(a)
            if bloque == "EXAMEN":
                GEM.setdefault(("raw",) + key, []).append(pd.DataFrame({"m": m, "est": g["est"], "x": g["net"]}))
        for e in d["excl"]:
            e = dict(e); e["m"] = m; EXCL.append(e)
        for k in CTRL:
            for e in d.get("ctrl_" + k, []):
                e = dict(e); e["m"] = m; CTRL[k].append(e)
        del d; gc.collect()
    P1 = pd.concat(P1, ignore_index=True)
    OPS = {k: pd.concat(v, ignore_index=True) for k, v in OPS.items()}
    GEM = {k: pd.concat(v, ignore_index=True) for k, v in GEM.items()}
    return P1, OPS, GEM, pd.DataFrame(EXCL), {k: pd.DataFrame(v) for k, v in CTRL.items()}


# ---------------------------------------------------------------- P1
def p1_tabla(P1, bloque, rng):
    filas = []
    base_m = P1[P1.r == 0].groupby(["m", "tf"])[["n", "opp", "dj"]].sum()
    base_m["b"] = base_m.opp / base_m.n
    base_m["b_sd"] = base_m.opp / (base_m.n - base_m.dj)
    base_e = P1[P1.r == 0].groupby(["m", "tf", "yr", "hb"])[["n", "opp"]].sum()
    curva = []
    for tf in TFS:
        for r in range(1, 9):
            s = P1[(P1.tf == tf) & (P1.r == r)]
            curva.append(dict(tf=tf, r=r, n=int(s.n.sum()), p_contrario=s.opp.sum() / max(s.n.sum(), 1)))
    for tf in TFS:
        for N in NS:
            res = {}
            for rr in (N, N - 1):
                s = P1[(P1.tf == tf) & (P1.r == rr)].copy()
                s = s.join(base_m[["b", "b_sd"]], on=["m", "tf"])
                s["res"] = s.opp - s.n * s.b
                res[rr] = s
            s = res[N]; s2 = res[N - 1]
            n = s.n.sum(); P = s.opp.sum() / n
            bw = (s.n * s.b).sum() / n
            ef = P - bw
            dd = s.groupby("dk").agg(n=("n", "sum"), rs=("res", "sum"))
            G = len(dd)
            se = math.sqrt(G / (G - 1) * ((dd.rs - dd.n * ef) ** 2).sum()) / n
            z = ef / se
            # sin doji siguiente
            nsd = (s.n - s.dj).sum(); Psd = s.opp.sum() / nsd
            bsd = ((s.n - s.dj) * s.b_sd).sum() / nsd
            # gemela N-1
            n2 = s2.n.sum(); P2_ = s2.opp.sum() / n2
            a1 = s.groupby("dk").agg(n=("n", "sum"), o=("opp", "sum"))
            a2 = s2.groupby("dk").agg(n=("n", "sum"), o=("opp", "sum"))
            a = a1.join(a2, how="outer", lsuffix="1", rsuffix="2").fillna(0)
            e = (a.o1 - a.n1 * P) / n - (a.o2 - a.n2 * P2_) / n2
            G2 = len(a)
            se_g = math.sqrt(G2 / (G2 - 1) * (e ** 2).sum())
            zg = (P - P2_) / se_g
            # momentos al azar: 1000 sorteos (binomial por estrato = sorteo con reemplazo)
            cnt = s.groupby(["m", "yr", "hb"]).n.sum()
            be = base_e.loc[[(mm, tf, y, h) for (mm, y, h) in cnt.index]]
            pe = (be.opp / be.n).values
            draws = np.zeros(1000)
            for j in range(1000):
                draws[j] = rng.binomial(cnt.values, pe).sum() / n
            # mercados y anios
            pm = s.groupby("m").agg(n=("n", "sum"), o=("opp", "sum"), rs=("res", "sum"))
            pm["ef"] = pm.rs / pm.n
            min_m = 300 if bloque == "EXAMEN" else 30
            mk = pm[pm.n >= min_m]
            py = s.groupby("yr").agg(n=("n", "sum"), rs=("res", "sum"))
            py["ef"] = py.rs / py.n
            s["grupo"] = s.m.map(GRUPO)
            pg = s.groupby("grupo").agg(n=("n", "sum"), rs=("res", "sum"))
            gmax = pg.rs.idxmax()
            sin_g = s[s.grupo != gmax]
            ef_sin = sin_g.res.sum() / sin_g.n.sum()
            fx = s[s.grupo != "cripto"]
            ef_fx = fx.res.sum() / fx.n.sum()
            filas.append(dict(
                bloque=bloque, tf=tf, N=N, senales=int(n), p_contrario=P, base=bw, efecto_pp=100 * ef,
                se_pp=100 * se, z=z, p=p_una(z), p_contrario_sin_doji=Psd, base_sin_doji=bsd,
                gemela_N1=P2_, n_gemela=int(n2), dif_vs_N1_pp=100 * (P - P2_), z_vs_N1=zg, p_vs_N1=p_una(zg),
                azar_media=draws.mean(), efecto_vs_azar_pp=100 * (P - draws.mean()), azar_p99=np.quantile(draws, 0.99), p_vs_azar=(draws >= P).mean(),
                ctrl_azar_vs_base_pp=100 * (draws.mean() - bw),
                mercados_pos=f"{int((mk.ef > 0).sum())}/{len(mk)}", pct_mercados_pos=(mk.ef > 0).mean(),
                anios_pos=f"{int((py.ef > 0).sum())}/{len(py)}",
                anios_detalle=";".join(f"{int(y)}:{100*v:+.2f}" for y, v in py.ef.items()),
                grupo_que_mas_aporta=gmax, efecto_sin_ese_grupo_pp=100 * ef_sin, efecto_solo_forex_pp=100 * ef_fx,
                efecto_por_grupo=";".join(f"{g}:{100*v:+.2f}" for g, v in (pg.rs / pg.n).items())))
    return pd.DataFrame(filas), pd.DataFrame(curva)


# ---------------------------------------------------------------- P2
def p2_tabla(OPS, GEM, bloque, rng, reales=()):
    srs = {}
    for k, o in OPS.items():
        x = o.net.values.astype(np.float64)
        srs[k] = x.mean() / x.std(ddof=1) if len(x) > 2 else np.nan
    Vsr = np.nanvar(list(srs.values()), ddof=1)
    filas = []
    for key in sorted(OPS):
        N, tf, Vn, D = key
        o = OPS[key]
        x = o.net.values.astype(np.float64)
        n = len(x)
        mu, se = media_cluster(x, o.dk.values)
        z = mu / se if se > 0 else np.nan
        xs = np.sort(x)
        sin5 = xs[:-5].mean() if n > 5 else np.nan
        sin1 = xs[:int(math.floor(n * 0.99))].mean() if n > 100 else np.nan
        py = o.groupby("yr").net.mean()
        pm = o.groupby("m").net.agg(["size", "mean", "sum"])
        mk = pm[pm["size"] >= 30]
        tot = o.net.sum()
        share = (pm["sum"].max() / tot) if tot > 0 else np.nan
        # gemela al azar: aproximacion normal de la media de 1000 sorteos estratificados
        g = GEM.get(key)
        cnt = o.groupby(["m", "est"]).size().rename("nk").reset_index()
        g = g.merge(cnt, on=["m", "est"])
        g["mu"] = g.sx / g.n
        g["var"] = (g.sx2 / g.n - g.mu ** 2) * g.n / np.maximum(g.n - 1, 1)
        nt = g.nk.sum()
        gmu = (g.nk * g.mu).sum() / nt
        gsd = math.sqrt((g.nk * g["var"]).sum()) / nt
        p99 = gmu + Z99 * gsd
        p99_real = np.nan
        if key in reales:
            raw = GEM[("raw",) + key]
            M = np.zeros(1000)
            grupos = [(gr.x.values.astype(np.float64), int(nk)) for (mm, e), gr in raw.groupby(["m", "est"])
                      for nk in [cnt.set_index(["m", "est"]).nk.get((mm, e), 0)] if nk > 0]
            for j in range(1000):
                tot_ = 0.0
                for vals, nk in grupos:
                    tot_ += vals[rng.integers(0, len(vals), nk)].sum()
                M[j] = tot_ / nt
            p99_real = np.quantile(M, 0.99)
        ctrl = OPS[(N, tf, Vn, "FAVOR" if D == "CONTRA" else "CONTRA")].net.mean()
        hbm = {"Londres": o[o.hb == 1].net.mean(), "NY": o[o.hb == 2].net.mean(),
               "resto": o[o.hb.isin([0, 3])].net.mean()}
        fila = dict(bloque=bloque, N=N, tf=tf, var=Vn, dir=D, ops=n, media_neta_R=mu, se=se, z=z, p=p_una(z),
                    media_bruta_R=o.bruto.mean(), coste_medio_R=o.coste.mean(), coste_mediana_R=o.coste.median(),
                    media_coste_doble_R=o.net2.mean(), media_sin_5_mejores=sin5, media_sin_1pct_mejor=sin1,
                    anios_pos=f"{int((py > 0).sum())}/{len(py)}", anios_detalle=";".join(f"{int(a)}:{v:+.3f}" for a, v in py.items()),
                    pct_mercados_pos=(mk["mean"] > 0).mean() if len(mk) else np.nan,
                    mercados_pos=f"{int((mk['mean'] > 0).sum())}/{len(mk)}", max_cuota_mercado=share,
                    gemela_media=gmu, gemela_p99=p99, gemela_p99_real=p99_real, control_otro_lado=ctrl,
                    dif_vs_control=mu - ctrl, DSR=dsr(x, 56, Vsr), SR_op=srs[key],
                    signo_Londres=hbm["Londres"], signo_NY=hbm["NY"], signo_resto=hbm["resto"],
                    pct_SL=(o.tipo == 1).mean(), pct_1R_le_050usd=(o.Rusd <= 0.5).mean(),
                    acierto_bruto=(o.bruto > 0).mean(), acierto_neto=(o.net > 0).mean(),
                    coste_mediana_por_mercado=";".join(f"{mm}:{v:.2f}" for mm, v in o.groupby("m").coste.median().items()))
        filas.append(fila)
    return pd.DataFrame(filas), Vsr


# ---------------------------------------------------------------- criterios
def criterios(bloque, t1, t2, prev):
    out = {}
    if bloque == "DECIDIR":
        out["p1_pasan"] = [(int(r.tf), int(r.N)) for r in t1.itertuples()
                           if r.efecto_pp > 0 and r.p < 0.05 / 8 and r.senales >= 2000]
        out["p2_pasan"] = [(int(r.N), int(r.tf), r.var, r.dir) for r in t2.itertuples()
                           if r.media_neta_R > 0 and r.p < 0.05 / 48 and r.ops >= 1000]
    elif bloque == "VALIDAR":
        s1 = [tuple(x) for x in prev["p1_pasan"]]; s2 = [tuple(x) for x in prev["p2_pasan"]]
        out["p1_pasan"] = [(int(r.tf), int(r.N)) for r in t1.itertuples() if (r.tf, r.N) in s1
                           and r.efecto_pp > 0 and r.p < 0.05 / max(len(s1), 1) and r.senales >= 500
                           and r.pct_mercados_pos >= 0.6]
        ok2 = [r for r in t2.itertuples() if (r.N, r.tf, r.var, r.dir) in s2 and r.media_neta_R > 0
               and r.p < 0.05 / max(len(s2), 1) and r.ops >= 500 and r.pct_mercados_pos >= 0.6]
        ok2 = sorted(ok2, key=lambda r: -r.z)[:5]
        out["p2_pasan"] = [(int(r.N), int(r.tf), r.var, r.dir) for r in ok2]
    return out


def main(bloque):
    rng = np.random.default_rng([SEED, 7, list(BLOQUES).index(bloque)])
    prev = None
    if bloque == "VALIDAR":
        prev = json.load(open(f"{RES}/DECIDIR_resumen.json"))["supervivientes"]
    if bloque == "EXAMEN":
        prev = json.load(open(f"{RES}/VALIDAR_resumen.json"))["supervivientes"]
    P1, OPS, GEM, EXCL, CTRL = cargar_bloque(bloque)
    t1, curva = p1_tabla(P1, bloque, rng)
    reales = [tuple(x) for x in prev["p2_pasan"]] if bloque == "EXAMEN" else []
    t2, Vsr = p2_tabla(OPS, GEM, bloque, rng, reales)
    t1.to_csv(f"{RES}/{bloque}_p1.csv", index=False)
    curva.to_csv(f"{RES}/{bloque}_curva_rachas.csv", index=False)
    t2.to_csv(f"{RES}/{bloque}_p2.csv", index=False)
    EXCL.to_csv(f"{RES}/{bloque}_exclusiones.csv", index=False)
    for k, v in CTRL.items():
        if len(v):
            v.to_csv(f"{RES}/{bloque}_ctrl_{k}.csv", index=False)
    resumen = {"bloque": bloque, "Vsr": Vsr, "supervivientes": criterios(bloque, t1, t2, prev) if bloque != "EXAMEN" else prev}
    json.dump(resumen, open(f"{RES}/{bloque}_resumen.json", "w"), indent=1, default=str)
    print(json.dumps(resumen, default=str))


if __name__ == "__main__":
    main(sys.argv[1])
