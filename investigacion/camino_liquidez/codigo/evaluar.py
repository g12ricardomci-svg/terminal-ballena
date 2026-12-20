"""Evaluacion. Fases:
  validar : elige base y modelo de contexto por log-loss en VALIDAR, descriptivo en VALIDAR, niveles vacios,
            mineria (DECIDIR -> VALIDAR), operables en VALIDAR (elige p*), importancia por permutacion.
            Guarda trabajo/congelado.pkl.
  examen  : abre el EXAMEN UNA vez con todo congelado y escribe res/examen_*.csv.
Uso: python3 -I evaluar.py validar | examen"""
import os, sys, json, math, pickle, time, hashlib, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from scipy.stats import norm, skew, kurtosis
from sklearn.metrics import roc_auc_score
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from comun import TRAB, RES, CAM, SEED, CRIPTO
from datos_modelo import VARS58
import modelos as MO
import mineria as MI
import operables as OP

ETS = ["Y1", "Y2", "Y3"]
# Modo PRUEBA (solo para depurar el codigo antes de abrir VALIDAR): 'VALIDAR' := DECIDIR 2017-2018,
# no se lee ninguna fila real de VALIDAR ni de EXAMEN. Salidas en res/prueba y trabajo/prueba_*.
PRUEBA = os.environ.get("CAMINO_PRUEBA") == "1"
if PRUEBA:
    RES = RES + "/prueba"
    os.makedirs(RES, exist_ok=True)
_read_pickle = pd.read_pickle


def leer(path):
    d = _read_pickle(path)
    if PRUEBA and "periodo" in d.columns:
        d = d[d.periodo == "DECIDIR"].copy()
        d.loc[d.anio >= 2017, "periodo"] = "VALIDAR"
        d.loc[(d.anio >= 2015) & (d.anio <= 2016), "periodo"] = "EXAMEN"
        d = d.reset_index(drop=True)
    return d


pd.read_pickle = leer
PRINC = {"Y1": 0, "Y2": 1, "Y3": 1}      # A primero, vuelta, retroceso
PSTARS = [0.50, 0.55, 0.60]
GRUPO_NOM = {0: "mayor", 1: "cruce", 2: "exotico", 4: "cripto"}
EPS = 1e-15


def log(*a):
    print(*a, flush=True)


class _Unp(pickle.Unpickler):
    def find_class(self, mod, name):
        if mod == "__main__" and name == "Estandar":
            return MO.Estandar
        return super().find_class(mod, name)


def cargar_mods(et, pre=""):
    with open(f"{TRAB}/modelos_{pre}{et}.pkl", "rb") as f:
        return _Unp(f).load()


def perdida(P, y):
    return -np.log(np.clip(P[np.arange(len(y)), y], EPS, 1))


# ------------------------------------------------------------------ descriptivo
def boot_rel(lb, lc, sem, B=2000, seed=SEED):
    u, g = np.unique(sem, return_inverse=True)
    sb = np.bincount(g, weights=lb); sc = np.bincount(g, weights=lc)
    rng = np.random.default_rng(seed)
    G = len(u)
    rel = np.empty(B)
    for b in range(B):
        w = np.bincount(rng.integers(0, G, G), minlength=G)
        rel[b] = 1 - (w @ sc) / (w @ sb)
    return rel


def ece_pend(p, y):
    bins = np.clip((p * 10).astype(int), 0, 9)
    ece = 0.0
    for b in range(10):
        k = bins == b
        if k.any():
            ece += k.mean() * abs(y[k].mean() - p[k].mean())
    lg = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    sl = LogisticRegression(C=1e6, max_iter=1000).fit(lg[:, None], y).coef_[0, 0]
    return ece, sl


def descriptivo(df, y, Pb, Pc, et, anios):
    lb = perdida(Pb, y); lc = perdida(Pc, y)
    LLb, LLc = lb.mean(), lc.mean()
    rel = (LLb - LLc) / LLb
    bs = boot_rel(lb, lc, df.semana.values)
    lo = np.quantile(bs, 0.008)
    c = PRINC[et]
    yb = (y == c).astype(int)
    auc_b = roc_auc_score(yb, Pb[:, c]); auc_c = roc_auc_score(yb, Pc[:, c])
    ece, slope = ece_pend(Pc[:, c], yb)
    # consistencia por mercado (>=300 casos) y por anio
    g = pd.DataFrame({"mkt": df.mkt.values, "anio": df.anio.values, "grupo": df.grupo.values, "lb": lb, "lc": lc})
    pm = g.groupby("mkt").agg(n=("lb", "size"), lb=("lb", "sum"), lc=("lc", "sum"))
    pm = pm[pm.n >= 300]
    frac_m = float(((pm.lb - pm.lc) > 0).mean()) if len(pm) else float("nan")
    pa = g.groupby("anio").agg(lb=("lb", "sum"), lc=("lc", "sum")).reindex(anios)
    anios_pos = int(((pa.lb - pa.lc) > 0).sum())
    pg = g.groupby("grupo").agg(lb=("lb", "sum"), lc=("lc", "sum"))
    contrib = pg.lb - pg.lc
    gmax = int(contrib.idxmax())
    rest = g[g.grupo != gmax]
    rel_sin = (rest.lb.sum() - rest.lc.sum()) / rest.lb.sum()
    d = {"n": len(y), "LL_base": LLb, "LL_ctx": LLc, "mejora_rel": rel, "IC99.2_inf": lo,
         "AUC_base": auc_b, "AUC_ctx": auc_c, "dAUC": auc_c - auc_b, "ECE": ece, "pend_calib": slope,
         "frac_mercados_mejora": frac_m, "n_mercados_300": len(pm), "anios_mejora": anios_pos, "anios": len(anios),
         "grupo_que_mas_aporta": GRUPO_NOM[gmax], "mejora_sin_ese_grupo": rel_sin}
    d["c1_logloss"] = bool(rel >= 0.01 and lo > 0)
    d["c2_auc"] = bool(auc_c - auc_b >= 0.02)
    d["c3_calibracion"] = bool(ece <= 0.02 and 0.8 <= slope <= 1.2)
    d["c4_consistencia"] = bool(frac_m >= 0.70 and anios_pos >= 3)
    d["c5_sin_grupo"] = bool(rel_sin > 0)
    return d


# ------------------------------------------------------------------ operables
def filas_hipoteticas(inst, et, lado):
    d = inst.copy()
    d["lado"] = 0 if lado == "A" else 1
    dS = d.d_A.values if lado == "A" else d.d_B.values
    dO = d.d_B.values if lado == "A" else d.d_A.values
    if et == "Y2":
        seg = d.seg_A.values if lado == "A" else d.seg_B.values
        d["mas_alla"] = np.maximum(seg - dS, 1e-6).astype(np.float32)
        d["contraria"] = (dS + dO).astype(np.float32)
    else:
        d["d_S"] = dS; d["d_opp"] = dO; d["r"] = np.float32(0.5)
    return d


def probs_operables(inst, elec, mods):
    """Probabilidades del modelo de contexto elegido ('ctx') y de la base elegida ('base') para O1-O3."""
    out = {}
    for tipo in ("ctx", "base"):
        p = {}
        P1 = MO.predecir(mods["Y1"], elec["Y1"][tipo], inst, "Y1")
        p["pA"], p["pB"] = P1[:, 0], P1[:, 1]
        for lado in ("A", "B"):
            P2 = MO.predecir(mods["Y2"], elec["Y2"][tipo], filas_hipoteticas(inst, "Y2", lado), "Y2")
            p["pv" + lado], p["pr" + lado] = P2[:, 1], P2[:, 0]
            P3 = MO.predecir(mods["Y3"], elec["Y3"][tipo], filas_hipoteticas(inst, "Y3", lado), "Y3")
            p["p3" + lado] = P3[:, 1]
        out[tipo] = p
    return out


def media_p(ops):
    """media en R, error agrupado por semana, p unilateral."""
    r = ops.R_mult.values
    m = r.mean()
    u, g = np.unique(ops.semana.values, return_inverse=True)
    S = np.bincount(g, weights=r - m)
    G = len(u)
    se = math.sqrt((S ** 2).sum() / len(r) ** 2 * G / max(G - 1, 1))
    z = m / se if se > 0 else 0.0
    return m, se, z, float(norm.sf(z))


def sr_stats(r):
    sd = r.std(ddof=1) if len(r) > 1 else np.nan
    return r.mean() / sd if sd and sd > 0 else 0.0


def dsr(r, N, Vsr):
    T = len(r)
    if T < 3:
        return float("nan")
    sr = sr_stats(r)
    g3 = skew(r); g4 = kurtosis(r, fisher=False)
    em = 0.5772156649
    sr0 = math.sqrt(Vsr) * ((1 - em) * norm.ppf(1 - 1 / N) + em * norm.ppf(1 - 1 / (N * math.e)))
    den = math.sqrt(max(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2, 1e-12))
    return float(norm.cdf((sr - sr0) * math.sqrt(T - 1) / den))


def gemela_azar(ops, n=1000, seed=SEED):
    rng = np.random.default_rng(seed)
    a = ops.R_mult.values; b = ops.R_alt.values
    M = np.empty(n)
    for k in range(n):
        s = rng.random(len(a)) < 0.5
        M[k] = np.where(s, a, b).mean()
    return M


def estrato(h):
    return np.where(h == 7, "Londres", np.where(h == 13, "NY", "resto"))


def criterios_operable(ops, ops2, gem_dist, N_op, N_dsr, Vsr, anios, min_ops):
    d = {"n_ops": len(ops)}
    if len(ops) == 0:
        d["veredicto"] = "sin veredicto (0 operaciones)"
        return d
    m, se, z, p = media_p(ops)
    d.update({"media_R": m, "z": z, "p_unilateral": p, "c1_n": bool(len(ops) >= min_ops)})
    d["c2_media_p"] = bool(m > 0 and p < 0.05 / N_op)
    d["DSR"] = dsr(ops.R_mult.values, N_dsr, Vsr)
    d["c3_dsr"] = bool(d["DSR"] >= 0.95)
    d["media_R_coste_doble"] = ops2.R_mult.mean() if len(ops2) else float("nan")
    d["c4_coste_doble"] = bool(len(ops2) and ops2.R_mult.mean() > 0)
    r = np.sort(ops.R_mult.values)
    d["media_sin_5_mejores"] = r[:-5].mean() if len(r) > 5 else float("nan")
    d["c5_sin_5"] = bool(len(r) > 5 and r[:-5].mean() > 0)
    pa = ops.groupby("anio").R_mult.mean().reindex(anios)
    d["anios_positivos"] = int((pa > 0).sum())
    d["c6_anios"] = bool(d["anios_positivos"] >= 3)
    pm = ops.groupby("mkt").R_mult.agg(["size", "mean", "sum"])
    pm20 = pm[pm["size"] >= 20]
    d["frac_mercados_pos"] = float((pm20["mean"] > 0).mean()) if len(pm20) else float("nan")
    tot = ops.R_mult.sum()
    d["max_aporte_mercado"] = float(pm["sum"].max() / tot) if tot > 0 else float("nan")
    d["c7_mercados"] = bool(len(pm20) and d["frac_mercados_pos"] >= 0.6 and tot > 0 and d["max_aporte_mercado"] <= 0.4)
    gz = gemela_azar(ops)
    d["p99_gemela_azar"] = float(np.quantile(gz, 0.99))
    d["media_gemela_distancia"] = gem_dist
    d["c8_gemelas"] = bool(m > d["p99_gemela_azar"] and (not np.isnan(gem_dist)) and m - gem_dist >= 0.03) \
        if not np.isnan(gem_dist) else bool(m > d["p99_gemela_azar"] and m >= 0.03)
    es = ops.assign(e=estrato(ops.hora.values)).groupby("e").R_mult.mean()
    d["estratos"] = es.round(4).to_dict()
    d["c9_estratos"] = bool(len(es) and all(np.sign(v) == np.sign(m) for v in es.values))
    d["frac_1R_le_0.50usd"] = float((ops.R_usd <= 0.50).mean())
    d["todos"] = all(d[k] for k in d if k.startswith("c") and k[1].isdigit())
    return d


# ------------------------------------------------------------------ reglas minadas -> operativa natural
def operativa_regla(regla, inst, cz, pbase):
    obj, v1, c1, v2, c2, signo = regla
    k = MI.celdas(inst, v1, cz[v1]) == c1
    if v2:
        k &= MI.celdas(inst, v2, cz[v2]) == c2
    on = k.astype(float)
    n = len(inst)
    if obj in ("Y1_A", "Y1_B"):
        compra = (obj == "Y1_A") == (signo > 0)
        return "O1", {"pA": on * compra, "pB": on * (not compra)}, 0.5
    if obj == "Y2_vuelta":
        if signo > 0:
            return "O2", {"pvA": on, "pvB": on, "prA": np.zeros(n), "prB": np.zeros(n)}, 0.5
        return "O2", {"pvA": np.zeros(n), "pvB": np.zeros(n), "prA": on, "prB": on}, 0.5
    if obj == "Y3_retroceso" and signo > 0:
        a = pbase["p3A"] >= pbase["p3B"]
        return "O3", {"p3A": on * a, "p3B": on * (~a)}, 0.5
    return None, None, None


# ------------------------------------------------------------------ fase VALIDAR
def fase_validar():
    t0 = time.time()
    reg = {}
    elec = {}
    mods = {et: cargar_mods(et) for et in ETS}
    conj = {et: pd.read_pickle(f"{TRAB}/conj_{et}.pkl") for et in ETS}
    tabla_ll = []
    desc_val = {}
    for et in ETS:
        df = conj[et]
        va = df[df.periodo == "VALIDAR"].reset_index(drop=True)
        y = va.y.values.astype(int)
        P = {}
        for nom in MO.BASES + MO.CONFIGS:
            P[nom] = MO.predecir(mods[et], nom, va, et)
            ll = perdida(P[nom], y).mean()
            tabla_ll.append({"etiqueta": et, "modelo": nom, "logloss_VALIDAR": ll})
            log(et, nom, round(ll, 5))
        bsel = min(MO.BASES, key=lambda n: perdida(P[n], y).mean())
        csel = min(MO.CONFIGS, key=lambda n: perdida(P[n], y).mean())
        elec[et] = {"base": bsel, "ctx": csel}
        desc_val[et] = descriptivo(va, y, P[bsel], P[csel], et, [2019, 2020, 2021, 2022])
        desc_val[et].update({"base": bsel, "ctx": csel})
        log(et, "elegidos", bsel, csel, json.dumps({k: v for k, v in desc_val[et].items()}, default=str))
    pd.DataFrame(tabla_ll).to_csv(f"{RES}/validar_logloss_rejilla.csv", index=False)
    pd.DataFrame(desc_val).T.to_csv(f"{RES}/validar_descriptivo.csv")
    reg["elegidos"] = elec

    # ---- niveles vacios: base pareja + configuracion elegida, entrenados en DECIDIR (informativo)
    vac = {}
    for et in (ETS if not (PRUEBA and os.environ.get("CAMINO_SALTAR_VACIO")) else []):
        subprocess.run([sys.executable, "-I", os.path.abspath(__file__).replace("evaluar.py", "modelos.py"),
                        "ajustar", et, "v", "base_logit", "base_hgb", elec[et]["ctx"]], check=True)
        mv = cargar_mods(et, "v")
        dv = pd.read_pickle(f"{TRAB}/conj_v{et}.pkl")
        va = dv[dv.periodo == "VALIDAR"].reset_index(drop=True)
        y = va.y.values.astype(int)
        Pb = {n: MO.predecir(mv, n, va, et) for n in MO.BASES}
        bsel = min(MO.BASES, key=lambda n: perdida(Pb[n], y).mean())
        Pc = MO.predecir(mv, elec[et]["ctx"], va, et)
        vac[et] = descriptivo(va, y, Pb[bsel], Pc, et, [2019, 2020, 2021, 2022])
        vac[et].update({"base": bsel, "ctx": elec[et]["ctx"]})
        elec[et]["base_vacio"] = bsel
        log("vacio", et, json.dumps(vac[et], default=str))
    pd.DataFrame(vac).T.to_csv(f"{RES}/validar_niveles_vacios.csv")

    # ---- mineria
    y1 = conj["Y1"]; y2 = conj["Y2"]; y3 = conj["Y3"]
    cz = MI.cortes_decidir(y1[y1.periodo == "DECIDIR"])
    uno, dos, NR = MI.n_reglas(cz)
    reg["N_reglas"] = NR; reg["reglas_1var"] = uno; reg["reglas_2var"] = dos
    log("N_reglas", NR, uno, dos)
    with open(f"{CAM}/REGISTRO.md" if not PRUEBA else f"{RES}/REGISTRO_prueba.md", "a") as f:
        f.write(f"\n- {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}: N_reglas = {NR} "
                f"(celdas 1 variable {uno}, celdas 2 variables {dos}, x 4 objetivos). Contado antes de calcular resultados.\n")

    def datos_obj(periodo):
        out = {}
        a = y1[y1.periodo == periodo].reset_index(drop=True)
        Pb = MO.predecir(mods["Y1"], elec["Y1"]["base"], a, "Y1")
        out["Y1_A"] = a.assign(y01=(a.y == 0).astype(float), pb=Pb[:, 0])
        out["Y1_B"] = a.assign(y01=(a.y == 1).astype(float), pb=Pb[:, 1])
        b = y2[y2.periodo == periodo].reset_index(drop=True)
        out["Y2_vuelta"] = b.assign(y01=(b.y == 1).astype(float), pb=MO.predecir(mods["Y2"], elec["Y2"]["base"], b, "Y2")[:, 1])
        c = y3[y3.periodo == periodo].reset_index(drop=True)
        out["Y3_retroceso"] = c.assign(y01=(c.y == 1).astype(float), pb=MO.predecir(mods["Y3"], elec["Y3"]["base"], c, "Y3")[:, 1])
        return out
    dec = datos_obj("DECIDIR")
    rd = MI.minar(dec, cz)
    assert len(rd) == NR, (len(rd), NR)
    zc = norm.isf(0.05 / NR / 2)
    rd["pasa_DECIDIR"] = (rd.efecto.abs() >= 0.02) & (rd.n >= 2000) & (rd.semanas >= 50) & (rd.p < 0.05 / NR)
    sup = rd[rd.pasa_DECIDIR].copy()
    log("supervivientes DECIDIR", len(sup))
    # BH descriptivo
    pv = rd.p.fillna(1).values
    o = np.argsort(pv); q = pv[o] * len(pv) / (np.arange(len(pv)) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    bh = np.zeros(len(pv), bool); bh[o] = q <= 0.05
    rd["BH_q05"] = bh
    rd.to_csv(f"{RES}/mineria_DECIDIR.csv.gz", index=False)
    del dec
    val = datos_obj("VALIDAR")
    if len(sup):
        lst = list(zip(sup.obj, sup.v1, sup.c1, sup.v2, sup.c2))
        rv = MI.minar(val, cz, reglas=lst)
        rv = rv.merge(sup[["obj", "v1", "c1", "v2", "c2", "efecto", "z"]].rename(columns={"efecto": "efecto_DEC", "z": "z_DEC"}),
                      on=["obj", "v1", "c1", "v2", "c2"], how="inner")
        ns = len(sup)
        fr = []
        for r in rv.itertuples():
            pmk = MI.por_mercado(val[r.obj], r.v1, r.c1, r.v2, r.c2, cz)
            pmk = pmk[pmk["size"] >= 200]
            fr.append(float((np.sign(pmk["mean"]) == np.sign(r.efecto_DEC)).mean()) if len(pmk) else 0.0)
        rv["frac_mercados_mismo_signo"] = fr
        rv["pasa_VALIDAR"] = (np.sign(rv.efecto) == np.sign(rv.efecto_DEC)) & (rv.efecto.abs() >= 0.01) & \
                             (rv.p < 0.05 / ns) & (rv.frac_mercados_mismo_signo >= 0.60)
        rv = rv.sort_values("z", key=np.abs, ascending=False)
        rv.to_csv(f"{RES}/mineria_VALIDAR.csv", index=False)
        sv = rv[rv.pasa_VALIDAR]
        al_examen = sv.head(10)
    else:
        sv = al_examen = pd.DataFrame(columns=["obj", "v1", "c1", "v2", "c2", "efecto_DEC"])
        pd.DataFrame().to_csv(f"{RES}/mineria_VALIDAR.csv", index=False)
    reg["supervivientes_DECIDIR"] = int(len(sup)); reg["supervivientes_VALIDAR"] = int(len(sv))
    reg["reglas_al_examen"] = [(r.obj, r.v1, int(r.c1), r.v2, int(r.c2), float(np.sign(r.efecto_DEC)))
                               for r in al_examen.itertuples()]
    reg["cortes"] = cz
    log("reglas al examen", reg["reglas_al_examen"])

    # ---- operables en VALIDAR
    inst = pd.read_pickle(f"{TRAB}/conj_inst.pkl")
    inst = inst.loc[:, ~inst.columns.duplicated()]
    iv = inst[inst.periodo == "VALIDAR"].reset_index(drop=True)
    pr = probs_operables(iv, elec, mods)
    filas, srs = [], []
    reg["pstar"] = {}
    for regla in ("O1", "O2", "O3"):
        mejor = None
        for ps in PSTARS:
            ops = OP.simular_regla(regla, iv, pr["ctx"], ps, cm=1.0, con_alt=False)
            n = len(ops); mR = ops.R_mult.mean() if n else float("nan")
            srs.append(sr_stats(ops.R_mult.values) if n > 2 else 0.0)
            filas.append({"regla": regla, "pstar": ps, "n_ops": n, "media_R": mR})
            log("VALIDAR", regla, ps, n, mR)
            clave = (n >= 500, mR if n >= 500 else n)
            if mejor is None or clave > mejor[0]:
                mejor = (clave, ps)
        reg["pstar"][regla] = mejor[1]
    for k, rg in enumerate(reg["reglas_al_examen"]):
        tipo, probs, ps = operativa_regla(rg, iv, cz, pr["base"])
        if tipo is None:
            filas.append({"regla": f"minada_{k}", "pstar": None, "n_ops": 0, "media_R": float("nan"), "nota": "sin operativa natural"})
            continue
        ops = OP.simular_regla(tipo, iv, probs, ps, cm=1.0, con_alt=False)
        n = len(ops); mR = ops.R_mult.mean() if n else float("nan")
        srs.append(sr_stats(ops.R_mult.values) if n > 2 else 0.0)
        filas.append({"regla": f"minada_{k}", "operativa": tipo, "n_ops": n, "media_R": mR})
    pd.DataFrame(filas).to_csv(f"{RES}/validar_operables.csv", index=False)
    reg["N_operables"] = 9 + len(reg["reglas_al_examen"])
    reg["Var_SR_validar"] = float(np.var(srs, ddof=1)) if len(srs) > 1 else 0.0
    reg["N_dsr"] = reg["N_operables"] + 7 * 3 + reg["N_reglas"]
    reg["ops_validar_n"] = {}
    for f_ in filas:
        if f_["regla"].startswith("minada_") or f_["pstar"] == reg["pstar"].get(f_["regla"]):
            reg["ops_validar_n"][f_["regla"]] = f_["n_ops"]

    # ---- importancia por permutacion (solo para explicar), 200.000 filas de VALIDAR, 2 repeticiones
    imp = []
    rng = np.random.default_rng(SEED)
    for et in ETS:
        df = conj[et]; va = df[df.periodo == "VALIDAR"].reset_index(drop=True)
        s = va.iloc[np.sort(rng.choice(len(va), min(200000, len(va)), replace=False))].reset_index(drop=True)
        y = s.y.values.astype(int)
        base = perdida(MO.predecir(mods[et], elec[et]["ctx"], s, et), y).mean()
        for v in MO.ctx_cols(et):
            dl = []
            for rep in range(2):
                s2 = s.copy(); s2[v] = s[v].values[rng.permutation(len(s))]
                dl.append(perdida(MO.predecir(mods[et], elec[et]["ctx"], s2, et), y).mean() - base)
            imp.append({"etiqueta": et, "variable": v, "aumento_logloss": float(np.mean(dl))})
    pd.DataFrame(imp).sort_values(["etiqueta", "aumento_logloss"], ascending=[True, False]).to_csv(
        f"{RES}/validar_importancia_permutacion.csv", index=False)

    reg["elegidos"] = elec
    with open(f"{TRAB}/{'prueba_' if PRUEBA else ''}congelado.pkl", "wb") as f:
        pickle.dump(reg, f)
    log("fase validar terminada en", round(time.time() - t0), "s")


# ------------------------------------------------------------------ fase EXAMEN
def fase_examen():
    marca = f"{TRAB}/{'prueba_' if PRUEBA else ''}EXAMEN_ABIERTO"
    if os.path.exists(marca):
        raise SystemExit("El EXAMEN ya se abrio una vez. Prohibido abrirlo de nuevo.")
    with open(marca, "w") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
    with open(f"{TRAB}/{'prueba_' if PRUEBA else ''}congelado.pkl", "rb") as f:
        reg = pickle.load(f)
    elec = reg["elegidos"]
    mods = {et: cargar_mods(et) for et in ETS}
    anios = [2023, 2024, 2025, 2026] if not PRUEBA else [2015, 2016]
    tabla, desc = [], {}
    for et in ETS:
        df = pd.read_pickle(f"{TRAB}/conj_{et}.pkl")
        ex = df[df.periodo == "EXAMEN"].reset_index(drop=True)
        y = ex.y.values.astype(int)
        Pb = MO.predecir(mods[et], elec[et]["base"], ex, et)
        Pc = MO.predecir(mods[et], elec[et]["ctx"], ex, et)
        desc[et] = descriptivo(ex, y, Pb, Pc, et, anios)
        desc[et].update({"base": elec[et]["base"], "ctx": elec[et]["ctx"]})
        # secundario: reentrenado con DECIDIR+VALIDAR (no decide nada)
        tr = df[df.periodo.isin(["DECIDIR", "VALIDAR"])].reset_index(drop=True)
        nom = elec[et]["ctx"]
        cols = MO.ctx_cols(et)
        if nom.startswith("ctx_hgb"):
            dd = int(nom.split("_d")[1].split("_")[0]); it = int(nom.split("_i")[1])
            m2 = HistGradientBoostingClassifier(learning_rate=0.05, max_depth=dd, max_iter=it, min_samples_leaf=1000,
                                                early_stopping=False, random_state=SEED,
                                                categorical_features=np.array([c in MO.CATS for c in cols])).fit(
                tr[cols].values.astype(np.float32), tr.y.values.astype(int))
            P2 = m2.predict_proba(ex[cols].values.astype(np.float32))
        else:
            est = MO.Estandar(tr, et)
            m2 = LogisticRegression(C=float(nom.split("_C")[1]), max_iter=1000).fit(est(tr), tr.y.values.astype(int))
            P2 = m2.predict_proba(est(ex))
        desc[et]["secundario_DEC+VAL_LL"] = perdida(P2, y).mean()
        desc[et]["secundario_mejora_rel"] = (desc[et]["LL_base"] - desc[et]["secundario_DEC+VAL_LL"]) / desc[et]["LL_base"]
        log("EXAMEN", et, json.dumps(desc[et], default=str))
        # niveles vacios en el examen (informativo)
        if "base_vacio" not in elec[et]:
            continue
        mv = cargar_mods(et, "v")
        dv = pd.read_pickle(f"{TRAB}/conj_v{et}.pkl")
        exv = dv[dv.periodo == "EXAMEN"].reset_index(drop=True)
        yv = exv.y.values.astype(int)
        dvac = descriptivo(exv, yv, MO.predecir(mv, elec[et]["base_vacio"], exv, et), MO.predecir(mv, nom, exv, et), et, anios)
        desc[et]["vacio_mejora_rel"] = dvac["mejora_rel"]; desc[et]["vacio_dAUC"] = dvac["dAUC"]
    pd.DataFrame(desc).T.to_csv(f"{RES}/examen_descriptivo.csv")
    # reglas minadas en el examen
    y1 = pd.read_pickle(f"{TRAB}/conj_Y1.pkl"); y2 = pd.read_pickle(f"{TRAB}/conj_Y2.pkl"); y3 = pd.read_pickle(f"{TRAB}/conj_Y3.pkl")
    cz = reg["cortes"]
    filas_r = []
    if reg["reglas_al_examen"]:
        a = y1[y1.periodo == "EXAMEN"].reset_index(drop=True)
        Pb = MO.predecir(mods["Y1"], elec["Y1"]["base"], a, "Y1")
        dat = {"Y1_A": a.assign(y01=(a.y == 0).astype(float), pb=Pb[:, 0]),
               "Y1_B": a.assign(y01=(a.y == 1).astype(float), pb=Pb[:, 1])}
        b = y2[y2.periodo == "EXAMEN"].reset_index(drop=True)
        dat["Y2_vuelta"] = b.assign(y01=(b.y == 1).astype(float), pb=MO.predecir(mods["Y2"], elec["Y2"]["base"], b, "Y2")[:, 1])
        c = y3[y3.periodo == "EXAMEN"].reset_index(drop=True)
        dat["Y3_retroceso"] = c.assign(y01=(c.y == 1).astype(float), pb=MO.predecir(mods["Y3"], elec["Y3"]["base"], c, "Y3")[:, 1])
        lst = [(r[0], r[1], r[2], r[3], r[4]) for r in reg["reglas_al_examen"]]
        re_ = MI.minar(dat, cz, reglas=lst)
        re_ = re_.merge(pd.DataFrame(reg["reglas_al_examen"], columns=["obj", "v1", "c1", "v2", "c2", "signo"]),
                        on=["obj", "v1", "c1", "v2", "c2"])
        re_["mismo_signo"] = np.sign(re_.efecto) == re_.signo
        re_.to_csv(f"{RES}/examen_reglas_minadas.csv", index=False)
    # operables
    inst = pd.read_pickle(f"{TRAB}/conj_inst.pkl")
    inst = inst.loc[:, ~inst.columns.duplicated()]
    ie = inst[inst.periodo == "EXAMEN"].reset_index(drop=True)
    pr = probs_operables(ie, elec, mods)
    res = {}
    todos_ops = []
    variantes = [(r, pr["ctx"], reg["pstar"][r], pr["base"]) for r in ("O1", "O2", "O3")]
    for k, rg in enumerate(reg["reglas_al_examen"]):
        tipo, probs, ps = operativa_regla(rg, ie, cz, pr["base"])
        if tipo is not None:
            variantes.append((f"minada_{k}:{tipo}", probs, ps, None))
    for nombre, probs, ps, pbase in variantes:
        regla = nombre.split(":")[-1] if ":" in nombre else nombre
        ops = OP.simular_regla(regla, ie, probs, ps, cm=1.0, con_alt=True)
        ops2 = OP.simular_regla(regla, ie, probs, ps, cm=2.0, con_alt=False)
        if pbase is not None:
            od = OP.simular_regla(regla, ie, pbase, ps, cm=1.0, con_alt=False)
            gd = od.R_mult.mean() if len(od) else float("nan")
            n_gd = len(od)
        else:
            gd, n_gd = float("nan"), 0
        n_val = reg["ops_validar_n"].get(nombre.split(":")[0], 0)
        d = criterios_operable(ops, ops2, gd, reg["N_operables"], reg["N_dsr"], reg["Var_SR_validar"], anios, 300)
        d["pstar"] = ps; d["n_ops_VALIDAR"] = n_val; d["n_gemela_distancia"] = n_gd
        d["c1_n"] = bool(d.get("c1_n") and n_val >= 500)
        if d.get("n_ops", 0):
            d["todos"] = all(d[k] for k in d if k.startswith("c") and k[1].isdigit())
        et = {"O1": "Y1", "O2": "Y2", "O3": "Y3"}[regla]
        desc_ok = all(desc[et][c] for c in ("c1_logloss", "c2_auc", "c3_calibracion", "c4_consistencia", "c5_sin_grupo"))
        d["descriptivo_de_su_etiqueta"] = desc_ok
        d["OPERABLE"] = bool(d.get("todos") and desc_ok)
        res[nombre] = d
        if len(ops):
            todos_ops.append(ops.assign(variante=nombre))
        log("EXAMEN", nombre, json.dumps(d, default=str))
    pd.DataFrame(res).T.to_csv(f"{RES}/examen_operables.csv")
    if todos_ops:
        pd.concat(todos_ops).to_csv(f"{RES}/examen_operaciones.csv.gz", index=False)
    with open(f"{RES}/examen_resumen.json", "w") as f:
        json.dump({"descriptivo": desc, "operables": res}, f, default=str, indent=1)


if __name__ == "__main__":
    {"validar": fase_validar, "examen": fase_examen}[sys.argv[1]]()
