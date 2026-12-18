"""Modelos §6.1-6.2: linea base de distancia (2) y contexto (rejilla fija de 7) por etiqueta.
Entrenados SOLO en DECIDIR. Uso: python3 -I modelos.py ajustar ETIQUETA [v]   (v = niveles vacios)"""
import os, sys, time, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from comun import TRAB, SEED
from datos_modelo import VARS58

GEOM = {"Y1": [], "Y2": ["lado", "mas_alla", "contraria"], "Y3": ["lado", "d_S", "d_opp", "r"]}
BASE_HGB = {"Y1": ["d_A", "d_B"], "Y2": ["lado", "mas_alla", "contraria"], "Y3": ["lado", "d_S", "d_opp", "r"]}
ONEHOT = {"hora": 24, "dia": 6, "grupo": 5}
CATS = ["mercado", "grupo", "hora", "dia"]
CONFIGS = ["ctx_logit_C0.01", "ctx_logit_C0.1", "ctx_logit_C1", "ctx_hgb_d3_i200", "ctx_hgb_d3_i500",
           "ctx_hgb_d5_i200", "ctx_hgb_d5_i500"]
BASES = ["base_logit", "base_hgb"]


def base_logit_X(df, et):
    if et == "Y1":
        return np.column_stack([np.log(df.d_A.values.astype(float)), np.log(df.d_B.values.astype(float)),
                                df.log_dA_dB.values.astype(float)])
    if et == "Y2":
        return np.column_stack([df.lado.values, np.log(df.mas_alla.values.astype(float)),
                                np.log(df.contraria.values.astype(float))])
    return np.column_stack([df.lado.values, np.log(df.d_S.values.astype(float)),
                            np.log(df.d_opp.values.astype(float)), df.r.values])


def ctx_cols(et):
    return VARS58 + GEOM[et]


class Estandar:
    """Estandariza con DECIDIR; hora, dia y grupo en one-hot; sin 'mercado' (solo en arboles)."""
    def __init__(self, df, et):
        self.num = [c for c in ctx_cols(et) if c not in CATS]
        X = df[self.num].values.astype(float)
        self.mu = X.mean(0); sd = X.std(0); sd[sd == 0] = 1.0; self.sd = sd

    def __call__(self, df):
        X = (df[self.num].values.astype(float) - self.mu) / self.sd
        oh = []
        for c, k in ONEHOT.items():
            v = df[c].values.astype(int)
            oh.append(np.eye(k)[v])
        return np.hstack([X] + oh)


def ajustar(et, vacio=False):
    pre = "v" if vacio else ""
    df = pd.read_pickle(f"{TRAB}/conj_{pre}{et}.pkl")
    tr = df[df.periodo == "DECIDIR"].reset_index(drop=True)
    y = tr.y.values.astype(int)
    out = {}
    log = []
    def t_(nom, f):
        t0 = time.time(); r = f(); dtm = time.time() - t0
        log.append((nom, round(dtm, 1))); print(et, pre, nom, f"{dtm:.0f}s", flush=True)
        if dtm > 7200:
            print("AVISO: ajuste > 2 h -> regla de muestreo (hora par)", flush=True)
        return r
    solo = (sys.argv[4:] or None) if vacio else None
    if solo is None or "base_logit" in solo:
        out["base_logit"] = t_("base_logit", lambda: LogisticRegression(max_iter=1000).fit(base_logit_X(tr, et), y))
    if solo is None or "base_hgb" in solo:
        out["base_hgb"] = t_("base_hgb", lambda: HistGradientBoostingClassifier(
            max_depth=3, max_iter=300, min_samples_leaf=1000, early_stopping=False, random_state=SEED).fit(
            tr[BASE_HGB[et]].values.astype(float), y))
    cols = ctx_cols(et)
    est = Estandar(tr, et)
    out["estandar"] = est
    Xl = est(tr)
    for C in (0.01, 0.1, 1):
        nom = f"ctx_logit_C{C}"
        if solo is None or nom in solo:
            out[nom] = t_(nom, lambda: LogisticRegression(C=C, max_iter=1000).fit(Xl, y))
    del Xl
    Xh = tr[cols].values.astype(np.float32)
    catmask = np.array([c in CATS for c in cols])
    for d in (3, 5):
        for it in (200, 500):
            nom = f"ctx_hgb_d{d}_i{it}"
            if solo is None or nom in solo:
                out[nom] = t_(nom, lambda: HistGradientBoostingClassifier(
                    learning_rate=0.05, max_depth=d, max_iter=it, min_samples_leaf=1000, early_stopping=False,
                    categorical_features=catmask, random_state=SEED).fit(Xh, y))
    out["_log"] = log
    with open(f"{TRAB}/modelos_{pre}{et}.pkl", "wb") as f:
        pickle.dump(out, f)


def predecir(mods, nom, df, et):
    m = mods[nom]
    if nom == "base_logit":
        return m.predict_proba(base_logit_X(df, et))
    if nom == "base_hgb":
        return m.predict_proba(df[BASE_HGB[et]].values.astype(float))
    if nom.startswith("ctx_logit"):
        return m.predict_proba(mods["estandar"](df))
    return m.predict_proba(df[ctx_cols(et)].values.astype(np.float32))


if __name__ == "__main__":
    if sys.argv[1] == "ajustar":
        ajustar(sys.argv[2], vacio=(len(sys.argv) > 3 and sys.argv[3] == "v"))
