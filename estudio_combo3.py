# -*- coding: utf-8 -*-
"""
TERCERA RONDA: IA de trading mas avanzada sobre el ⭐ COMBO (1H, 20-23 UTC).
  A) Sobre las operaciones COMBO (5 mercados: Nasdaq, Dow, S&P, Oro, Russell):
     LightGBM regularizado, red neuronal (MLP), red que "lee el grafico" (ultimas 24 velas),
     IA online que aprende cada dia, conjunto que vota, todo re-entrenando cada mes (walk-forward).
  B) Detector de regimen (mezcla gaussiana sobre el diario: tendencia / rango / panico).
  C) IA que decide SOLA la direccion en todas las velas 20-23 UTC (triple barrera), sin esperar al COMBO.
  D) Tamano con Kelly (medio Kelly) segun la probabilidad.
Se aprende SOLO con datos hasta 2025 (y luego solo con el pasado de cada mes); examen 2026. No envia nada.
"""
import warnings

import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_combo2 as c2
import estudio_tabla as et

warnings.filterwarnings("ignore")
MERC = ec.MERC + ["Russell 2000 (US2000)"]
TP, SL, H = 2.0, 1.0, 16
NVELAS = 24
DIRECC = ["Lectura", "Reversión", "Enjambre", "z20", "Dirección", "EMA50/200", "EMA200", "dólar 5d ·dir",
          "bono 5d ·dir", "vela de ayer ·dir", "movimiento de hoy ·dir"]


# ---------------------------------------------------------------- datos por vela
def por_vela(M, m):
    """Datos de cada vela SIN direccion (la direccion se aplica despues)."""
    x = M[m]
    df, raw, cas, e = x["df"], x["raw"], x["cas"], x["ext"]
    n = len(df)
    z = np.zeros(n)
    F = pd.DataFrame({
        "Lectura": raw["score"] / 100, "Reversión": raw["rev"] / 100, "Enjambre": raw["enj"] / 100,
        "z20": raw["z20"], "volatilidad": raw["atr_rel"], "hora": df.index.hour - 21.5,
        "Dirección": cas["🧭 Dirección"].to_numpy(float), "EMA50/200": cas["Tendencia 15M (EMA50/200)"].to_numpy(float),
        "EMA200": cas["EMA 200"].to_numpy(float), "viernes": (df.index.dayofweek == 4).astype(float),
        "es oro": float(m == "Oro (XAU)"), "VIX": e.get("vix", z), "VIX 5d": e.get("vix_5d", z),
        "dólar 5d ·dir": e.get("dxy_5d", z), "bono 5d ·dir": e.get("tnx_5d", z), "volumen rel": e["vol_rel"],
        "vela de ayer ·dir": e["ayer_dir"], "cierre ayer en rango": e["ayer_pos"],
        "movimiento de hoy ·dir": e["hoy_mov"], "fin de mes": e["fin_mes"]}, index=df.index)
    c = df["close"].to_numpy(float)
    r = np.r_[0, np.diff(c)] / np.maximum(x["a"], 1e-9)
    for k in range(NVELAS):  # el "grafico": las ultimas 24 velas en ATR
        F[f"v{k}"] = np.r_[np.zeros(k), r[:n - k]]
    return F.fillna(0)


def dirigir(F, d):
    G = F.copy()
    for col in DIRECC + [f"v{k}" for k in range(NVELAS)]:
        G[col] = G[col] * d
    G["cierre ayer en rango"] = F["cierre ayer en rango"] if d > 0 else 1 - F["cierre ayer en rango"]
    return G


def otros(M, nombres):
    base = {m: pd.Series(M[m]["base"], M[m]["df"].index) for m in M}
    idx = sorted(set().union(*[set(v.index) for v in base.values()]))
    tabla = pd.DataFrame({m: v.reindex(idx) for m, v in base.items()}).fillna(0)
    for m in nombres:
        M[m]["otros"] = tabla.drop(columns=[m]).reindex(M[m]["df"].index).fillna(0).to_numpy()


# ---------------------------------------------------------------- tablas de operaciones
def ops_combo(M, nombres):
    filas = []
    for m in nombres:
        x = M[m]
        df = x["df"]
        o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        F = x["F"]
        s = np.where(df.index.hour >= 20, x["base"], 0)
        libre = 0
        for i in np.nonzero(s)[0]:
            if i < max(libre, 300):
                continue
            d = int(s[i])
            r = ec.operar(o, h, l, c, x["a"], i, d, TP, SL, H, 0, False, x["sp"])
            if r is None:
                continue
            libre = i + H
            g = dirigir(F.iloc[[i]], d).iloc[0].to_dict()
            g["consenso"] = float((x["otros"][i] == d).sum())
            filas.append({"mercado": m, "t": df.index[i], "tramo": ec.tramo(df.index[i]), "R": r, "gana": float(r > 0),
                          "d": d, "i": i, **g})
    return pd.DataFrame(filas).sort_values("t").reset_index(drop=True)


def ops_todas(M, nombres):
    """Cada vela 20-23 UTC, en las DOS direcciones (la IA elige)."""
    filas = []
    for m in nombres:
        x = M[m]
        df = x["df"]
        o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        F = x["F"]
        idx = np.nonzero(df.index.hour >= 20)[0]
        idx = idx[(idx >= 300) & (idx + H < len(df))]
        for d in (1, -1):
            G = dirigir(F.iloc[idx], d)
            G["consenso"] = (x["otros"][idx] == d).sum(axis=1).astype(float)
            G["es COMBO"] = (x["base"][idx] == d).astype(float)
            R = [ec.operar(o, h, l, c, x["a"], i, d, TP, SL, H, 0, False, x["sp"]) for i in idx]
            G["R"] = np.array([np.nan if r is None else r for r in R])
            G["gana"] = (G["R"] > 0).astype(float)
            G["d"], G["i"], G["mercado"], G["t"] = d, idx, m, df.index[idx]
            filas.append(G)
    T = pd.concat(filas).dropna(subset=["R"]).reset_index(drop=True)
    T["tramo"] = [ec.tramo(t) for t in T["t"]]
    return T


# ---------------------------------------------------------------- modelos
def lgbm():
    import lightgbm as lgb
    return lgb.LGBMClassifier(n_estimators=250, learning_rate=0.03, num_leaves=7, min_child_samples=40,
                              subsample=0.8, subsample_freq=1, colsample_bytree=0.6, reg_lambda=5.0, verbose=-1,
                              random_state=7)


def mlp():
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return make_pipeline(StandardScaler(), MLPClassifier((32, 16), alpha=0.05, max_iter=400, early_stopping=True,
                                                         random_state=7))


class Conjunto:
    """Vota: media de los rangos de logistica, LightGBM y red neuronal."""

    def fit(self, X, Y):
        self.m = [f().fit(X, Y) for f in (c2.logistica, lgbm, mlp)]
        self.ref = [np.sort(m.predict_proba(X)[:, 1]) for m in self.m]
        return self

    def predict_proba(self, X):
        p = np.mean([np.searchsorted(r, m.predict_proba(X)[:, 1]) / len(r) for m, r in zip(self.m, self.ref)], 0)
        return np.c_[1 - p, p]


def walk_forward(D, cols, fab, online=False):
    """p fija (entrena hasta 2025) y p walk-forward (re-entrena cada mes; online = cada dia)."""
    X, Y = D[cols].to_numpy(float), D.gana.to_numpy()
    tr = (D.tramo == 0).to_numpy()
    p_fijo = fab().fit(X[tr], Y[tr]).predict_proba(X)[:, 1]
    p_wf = p_fijo.copy()
    t_ = D.t.dt.tz_convert(None)
    paso = t_.dt.to_period("D" if online else "M")
    for per in paso[~tr].unique():
        ini = per.to_timestamp()
        ent = (t_ < ini - pd.Timedelta(days=1)).to_numpy()
        sel = (paso == per).to_numpy()
        p_wf[sel] = fab().fit(X[ent], Y[ent]).predict_proba(X[sel])[:, 1]
    return p_fijo, p_wf


def linea(D, m_, tr):
    return (f"hasta 2025 {c2.txt(D.R[tr & m_])} · 2026-1 {c2.txt(D.R[(D.tramo == 1) & m_])} · "
            f"2026-2 {c2.txt(D.R[(D.tramo == 2) & m_])}")


def parte_a(D):
    print(f"\nA) IA AVANZADA SOBRE LAS OPERACIONES ⭐ COMBO ({D.mercado.nunique()} mercados)")
    tr = (D.tramo == 0).to_numpy()
    print(f"  referencia todos:          {linea(D, np.ones(len(D), bool), tr)}")
    sin_v = [c for c in D.columns if c not in ("mercado", "t", "tramo", "R", "gana", "d", "i") and not c[1:].isdigit()]
    con_v = sin_v + [f"v{k}" for k in range(NVELAS)]
    pruebas = [("logística (referencia)", sin_v, c2.logistica, False),
               ("LightGBM regularizado", sin_v, lgbm, False),
               ("red neuronal", sin_v, mlp, False),
               ("red neuronal + gráfico 24 velas", con_v, mlp, False),
               ("LightGBM + gráfico 24 velas", con_v, lgbm, False),
               ("conjunto que vota (3 IAs)", sin_v, Conjunto, False),
               ("logística online (aprende cada día)", sin_v, c2.logistica, True)]
    P = {}
    for nom, cols, fab, onl in pruebas:
        try:
            pf, pw = walk_forward(D, cols, fab, onl)
        except Exception as e:  # noqa: BLE001
            print("  ", nom, "error", e)
            continue
        P[nom] = pw
        for modo, p in (("fijo", pf), ("walk-forward", pw)):
            for q in (50, 70):
                m_ = p >= np.percentile(p[tr], q)
                print(f"  {nom[:30]:30s} {modo:12s} top {100 - q}% {linea(D, m_, tr)}")
    print("\n  + consenso ≥2 (los otros mercados dan el mismo COMBO)")
    for nom, p in P.items():
        m_ = (p >= np.percentile(p[tr], 50)) & (D.consenso.to_numpy() >= 2)
        print(f"  {nom[:30]:30s} top 50% y consenso≥2 {linea(D, m_, tr)}")
    return P


def kelly(D, P):
    print("\nD) TAMAÑO CON KELLY (medio Kelly, TP 2 : SL 1, normalizado a 1 unidad de media) · 2026")
    tr = (D.tramo == 0).to_numpy()
    E = ~tr
    print(f"  siempre 1 unidad                    {c2.equity(D.R[E].to_numpy())}")
    for nom, p in P.items():
        # calibra la probabilidad con lo aprendido hasta 2025: tasa de acierto real por quintil de p
        q = np.percentile(p[tr], [20, 40, 60, 80])
        cub = np.digitize(p, q)
        tasa = np.array([D.gana[tr & (cub == k)].mean() if (tr & (cub == k)).any() else 0.44 for k in range(5)])
        pc = tasa[cub]
        f = np.clip(pc - (1 - pc) / 2, 0, None) / 2
        f = f / max(f[tr].mean(), 1e-9)
        print(f"  {nom[:34]:34s}  {c2.equity((D.R * f)[E].to_numpy())}")


def parte_b(M, D):
    print("\nB) DETECTOR DE RÉGIMEN (mezcla gaussiana sobre el diario, aprende hasta 2025)")
    from sklearn.mixture import GaussianMixture
    reg = []
    for m in D.mercado.unique():
        df = M[m]["df"]
        d1 = et._rs(df, "1D")
        ret = np.log(d1.close).diff()
        X = pd.DataFrame({"tend": ret.rolling(10).sum() / (ret.rolling(10).std() * np.sqrt(10)),
                          "vol": ret.rolling(10).std() / ret.rolling(60).std()}).dropna()
        tr = X.index < ec.INI
        gm = GaussianMixture(3, random_state=7).fit(X[tr])
        lab = pd.Series(gm.predict(X), X.index)
        orden = np.argsort(gm.means_[:, 1])  # por volatilidad: 0 calma, 1 normal, 2 panico
        nombre = {orden[0]: "calma", orden[1]: "normal", orden[2]: "pánico"}
        etiqueta = lab.map(nombre).shift(1)  # regimen del dia ANTERIOR
        tend = X["tend"].shift(1)
        sub = D[D.mercado == m]
        dias = sub.t.dt.floor("D")
        r = etiqueta.reindex(etiqueta.index.union(dias.unique())).ffill().reindex(dias).to_numpy()
        tt = tend.reindex(tend.index.union(dias.unique())).ffill().reindex(dias).to_numpy() * sub.d.to_numpy()
        reg.append(pd.DataFrame({"reg": r, "tend_dir": tt}, index=sub.index))
    R = pd.concat(reg).reindex(D.index)
    tr = (D.tramo == 0).to_numpy()
    for k in ("calma", "normal", "pánico"):
        print(f"  régimen {k:7s}                  {linea(D, (R.reg == k).to_numpy(), tr)}")
    for nom, m_ in (("a favor de la tendencia 10d", R.tend_dir > 0.5), ("en contra de la tendencia 10d", R.tend_dir < -0.5),
                    ("tendencia 10d plana", R.tend_dir.abs() <= 0.5)):
        print(f"  {nom:32s} {linea(D, m_.to_numpy(), tr)}")


def parte_c(T):
    print("\nC) IA QUE DECIDE SOLA LA DIRECCIÓN en cada vela 20-23 UTC (sin esperar al COMBO)")
    cols = [c for c in T.columns if c not in ("mercado", "t", "tramo", "R", "gana", "d", "i")]
    tr = (T.tramo == 0).to_numpy()
    print(f"  velas×direcciones: {len(T)} · al azar gana {100 * T.gana.mean():.0f}% {T.R.mean():+.3f}R")
    for nom, fab in (("logística", c2.logistica), ("LightGBM", lgbm)):
        try:
            _pf, p = walk_forward(T, cols, fab, False)
        except Exception as e:  # noqa: BLE001
            print("  ", nom, "error", e)
            continue
        T["p"] = p
        for q in (80, 90, 95):
            corte = np.percentile(p[tr], q)
            res = {0: [], 1: [], 2: []}
            for m, g in T[T.p >= corte].sort_values("p", ascending=False).groupby("mercado"):
                libre, usado = -1, set()
                for _, f in g.sort_values("i").iterrows():
                    if f.i < libre or f.i in usado:
                        continue
                    alt = g[(g.i == f.i)]
                    f = alt.loc[alt.p.idxmax()]
                    usado.add(f.i)
                    libre = f.i + H
                    res[int(f.tramo)].append(f.R)
            print(f"  {nom:10s} top {100 - q}%: hasta 2025 {c2.txt(res[0])} · 2026-1 {c2.txt(res[1])} · "
                  f"2026-2 {c2.txt(res[2])}")


def main():
    M = {}
    for m in MERC + ec.CONTROL:
        try:
            x = ec.cargar(m)
        except Exception as e:  # noqa: BLE001
            print(m, "error", e)
            continue
        if x is not None:
            M[m] = x
            print(f"{m}: {len(x['df'])} velas", flush=True)
    ec.candidatos(M)
    mac = c2.macro_diario()
    nombres = [m for m in MERC if m in M]
    otros(M, nombres)
    for m in nombres:
        c2.extras(M[m], mac)
        M[m]["F"] = por_vela(M, m)
    D = ops_combo(M, nombres)
    P = parte_a(D)
    kelly(D, P)
    try:
        parte_b(M, D)
    except Exception as e:  # noqa: BLE001
        print("régimen error", e)
    try:
        parte_c(ops_todas(M, nombres))
    except Exception as e:  # noqa: BLE001
        print("IA sola error", e)


if __name__ == "__main__":
    main()
