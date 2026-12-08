# -*- coding: utf-8 -*-
"""
CAZADOR DE ANOMALIAS: IA buscando lo que el ojo humano no ve, en TODOS los mercados (1H, precios reales, spread
descontado). Aprende solo con datos hasta 2025 y se examina en 2026-1 y 2026-2 (para 2026-2 se re-entrena con datos
hasta junio 2026). No envia nada.
  A. LightGBM (la IA de las firmas cuant): ~40 rasgos por vela (retornos, hora, dia, ATR, EMAs, rango, volumen y lo
     que hicieron LOS OTROS mercados y Bitcoin en la ultima hora y 4 horas). Opera solo el 10 % de senales mas fuertes.
  B. Isolation Forest (detector de anomalias): velas "raras" -> despues, ¿se da la vuelta o sigue?
  C. Minero de reglas: miles de combinaciones de 2 condiciones buscadas en 2025; ¿cuantas siguen ganando en 2026?
     (si fuera azar, la mitad ganaria; solo vale si sobreviven muchas mas de la mitad)
Salida: 4 velas (y 8), resultado en R = movimiento / ATR de 1H, menos el spread.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_combo as ec
from estudio_mercados import CANDIDATOS

CANDIDATOS.setdefault("Russell 2000 (US2000)", ("RTY=F", None, 0.01, 0.4))
TODOS = list(CANDIDATOS)
C1, C2 = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")
H = 4


def rasgos(df, a):
    c = df["close"].astype(float)
    o, h, l = (df[k].astype(float) for k in ("open", "high", "low"))
    a = pd.Series(a, index=df.index).replace(0, np.nan)
    F = pd.DataFrame(index=df.index)
    for k in (1, 2, 4, 8, 24, 72):
        F[f"r{k}"] = (c - c.shift(k)) / a
    for n in (20, 50, 200):
        F[f"ema{n}"] = (c - c.ewm(span=n).mean()) / a
    F["atr_rel"] = a / c * 100
    F["atr_cambio"] = a / a.rolling(100).mean()
    hi, lo = h.rolling(24).max(), l.rolling(24).min()
    F["pos24"] = (c - lo) / (hi - lo)
    F["cuerpo"] = (c - o) / a
    F["mecha_arr"] = (h - np.maximum(o, c)) / a
    F["mecha_aba"] = (np.minimum(o, c) - l) / a
    v = df["volume"].astype(float).replace(0, np.nan)
    F["vol_rel"] = v / v.rolling(24 * 20, min_periods=48).median()
    F["hora"] = df.index.hour
    F["dia"] = df.index.dayofweek
    F["rachas"] = np.sign(c.diff()).rolling(6).sum()
    return F


def objetivo(df, a, sp, n):
    c = df["close"].to_numpy(float)
    a = np.asarray(a, float)
    fut = np.r_[c[n:], np.full(n, np.nan)]
    return (fut - c) / a, sp / a


def tramo(idx):
    return np.where(idx < C1, 0, np.where(idx < C2, 1, 2))


def txt(r):
    r = np.asarray(r, float)
    r = r[np.isfinite(r)]
    return f"{100 * (r > 0).mean():3.0f}% {r.mean():+.3f}R (n{len(r):5d})" if len(r) else "      sin casos      "


def main():
    M = {}
    for m in TODOS:
        try:
            x = ec.cargar(m)
        except Exception as e:  # noqa: BLE001
            print(m, "error", e)
            x = None
        if x is not None:
            M[m] = x
            print(f"{m}: {len(x['df'])} velas {x['df'].index[0]:%Y-%m-%d} → {x['df'].index[-1]:%Y-%m-%d}", flush=True)
    # retornos de todos en una tabla comun (para "lo que hicieron los otros")
    R1 = pd.DataFrame({m: (M[m]["df"]["close"].astype(float)).pct_change() for m in M})
    R1.index = pd.DatetimeIndex(R1.index)
    filas = []
    for m, x in M.items():
        df = x["df"]
        F = rasgos(df, x["a"])
        otros = R1.reindex(df.index).drop(columns=[m], errors="ignore")
        F["otros_1h"] = otros.mean(axis=1) * 100
        F["otros_4h"] = otros.rolling(4, min_periods=1).sum().mean(axis=1) * 100
        if "Bitcoin (BTC)" in R1 and m != "Bitcoin (BTC)":
            b = R1["Bitcoin (BTC)"].reindex(df.index)
            F["btc_1h"], F["btc_4h"] = b * 100, b.rolling(4, min_periods=1).sum() * 100
        F["mercado"] = TODOS.index(m)
        for n in (4, 8):
            y, cost = objetivo(df, x["a"], x["sp"], n)
            F[f"y{n}"], F[f"coste{n}"] = y, cost
        F["m"] = m
        F["t"] = df.index
        filas.append(F.iloc[250:])
    D = pd.concat(filas, ignore_index=True)
    D = D[np.isfinite(D.y8)].reset_index(drop=True)
    D["tramo"] = tramo(pd.DatetimeIndex(D.t))
    X = [c for c in D.columns if c not in ("m", "t", "tramo") and not c.startswith(("y", "coste"))]
    print(f"\nTabla: {len(D)} velas · {len(X)} rasgos · por tramo {np.bincount(D.tramo)}", flush=True)

    # ---------- A. LightGBM ----------
    import lightgbm as lgb
    print("\n=== A. LightGBM: el 10 % de señales más fuertes (dirección = signo de la predicción) ===")
    for n in (4, 8):
        res = {1: [], 2: []}
        for k in (1, 2):
            tr = D.tramo < k
            mod = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=200,
                                    subsample=0.8, subsample_freq=1, colsample_bytree=0.7, reg_lambda=5,
                                    random_state=7, verbose=-1)
            yv = D.loc[tr, f"y{n}"].clip(-6, 6)
            mod.fit(D.loc[tr, X], yv)
            p_tr = mod.predict(D.loc[tr, X])
            corte = np.quantile(np.abs(p_tr), 0.9)
            te = (D.tramo == k).to_numpy()
            p = mod.predict(D.loc[te, X])
            fuerte = np.abs(p) >= corte
            r = np.sign(p) * D.loc[te, f"y{n}"].to_numpy() - D.loc[te, f"coste{n}"].to_numpy()
            res[k] = (r[fuerte], D.loc[te, "m"].to_numpy()[fuerte], r)
            if k == 1:
                imp = pd.Series(mod.feature_importances_, index=X).sort_values(ascending=False)
                print(f"  rasgos que más usa (salida {n}): {', '.join(imp.index[:8])}")
        print(f"  salida {n} velas · 2026-1 {txt(res[1][0])} · 2026-2 {txt(res[2][0])}"
              f"   (todas las velas: {txt(res[1][2])} | {txt(res[2][2])})")
        for m in M:
            print(f"     {m:24s} 2026-1 {txt(res[1][0][res[1][1] == m])} · 2026-2 {txt(res[2][0][res[2][1] == m])}")

    # ---------- B. Isolation Forest ----------
    from sklearn.ensemble import IsolationForest
    print("\n=== B. Isolation Forest: el 2 % de velas más raras (aprendido hasta 2025) ===")
    Xi = D[X].replace([np.inf, -np.inf], np.nan).fillna(0).clip(-20, 20)
    tr = (D.tramo == 0).to_numpy()
    iso = IsolationForest(n_estimators=200, random_state=7, n_jobs=-1).fit(Xi[tr].sample(min(60000, tr.sum()),
                                                                                         random_state=7))
    s = -iso.score_samples(Xi)
    raro = s >= np.quantile(s[tr], 0.98)
    lado = np.sign(D.r4.to_numpy())                     # hacia donde fue el precio en las ultimas 4 velas
    for n in (4, 8):
        y, co = D[f"y{n}"].to_numpy(), D[f"coste{n}"].to_numpy()
        for nom, d in (("seguir el movimiento", lado), ("darse la vuelta", -lado)):
            r = d * y - co
            print(f"  {nom:22s} salida {n}: " + " · ".join(
                f"{t} {txt(r[raro & (D.tramo == k).to_numpy()])}" for k, t in enumerate(("2025", "2026-1", "2026-2"))))

    # ---------- C. Minero de reglas ----------
    print("\n=== C. Minero de reglas (2 condiciones, en quintiles; aprendidas en 2025, examen 2026) ===")
    cols = [c for c in X if c not in ("mercado",)]
    Q = {}
    for c in cols:
        if c == "hora":
            Q[c] = D[c].to_numpy() // 4
        elif c == "dia":
            Q[c] = D[c].to_numpy()
        else:
            qs = np.nanquantile(D.loc[tr, c], [0.2, 0.4, 0.6, 0.8])
            Q[c] = np.digitize(D[c].to_numpy(), qs)
    y = D.y4.to_numpy()
    co = D.coste4.to_numpy()
    reglas = []
    for c1, c2 in itertools.combinations(cols, 2):
        a1, a2 = Q[c1], Q[c2]
        for v1 in np.unique(a1[tr]):
            m1 = a1 == v1
            for v2 in np.unique(a2[tr]):
                mm = m1 & (a2 == v2)
                yt = y[mm & tr]
                yt = yt[np.isfinite(yt)]
                if len(yt) < 150:
                    continue
                tt = yt.mean() / (yt.std() + 1e-9) * np.sqrt(len(yt))
                if abs(tt) > 4:
                    reglas.append((abs(tt), c1, v1, c2, v2, np.sign(yt.mean())))
    reglas.sort(key=lambda z: -z[0])
    print(f"  reglas fuertes en 2025 (|t|>4, n≥150): {len(reglas)}")
    vivas = {1: 0, 2: 0}
    top = reglas[:300]
    top = [(tt, c1, v1, c2, v2, d, (Q[c1] == v1) & (Q[c2] == v2)) for tt, c1, v1, c2, v2, d in top]
    for k in (1, 2):
        for _t, *_x, d, mm in top:
            r = d * y[mm & (D.tramo == k).to_numpy()] - co[mm & (D.tramo == k).to_numpy()]
            r = r[np.isfinite(r)]
            vivas[k] += len(r) > 0 and r.mean() > 0
    print(f"  de las {len(top)} mejores siguen ganando (con spread): 2026-1 {vivas[1]} · 2026-2 {vivas[2]}"
          f"   (azar ≈ la mitad o menos por el spread)")
    for tt, c1, v1, c2, v2, d, mm in top[:15]:
        print(f"   t={tt:4.1f} {c1}={v1} & {c2}={v2} → {'COMPRA' if d > 0 else 'VENTA'} · " + " · ".join(
            f"{t} {txt(d * y[mm & (D.tramo == k).to_numpy()] - co[mm & (D.tramo == k).to_numpy()])}"
            for k, t in enumerate(("2025", "2026-1", "2026-2"))))


if __name__ == "__main__":
    main()
