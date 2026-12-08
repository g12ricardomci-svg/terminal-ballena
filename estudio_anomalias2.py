# -*- coding: utf-8 -*-
"""
VERIFICACION DURA de la pista del cazador (estudio_anomalias): LightGBM con salida a 8 velas parecia ganar en S&P,
Dow y Nasdaq. Aqui, solo con datos reales y sin trampas:
  - re-entreno MES A MES con todo lo anterior (como viviria en la jefa)
  - UNA operacion a la vez por mercado (8 velas), spread descontado, y SWAP estimado aparte (-0,02 % por noche)
  - aprende con los 13 mercados (para "lo que hacen los otros"), pero solo opera los indices de EE. UU.
  - cortes de fuerza: 10 % y 5 % de senales mas fuertes; y resultado MES A MES (¿cuantos meses gana?)
No envia nada.
"""
import numpy as np
import pandas as pd

import estudio_anomalias as an
import estudio_combo as ec

INDICES = ["NASDAQ 100 (NAS100)", "Dow Jones (US30)", "S&P 500 (US500)", "Russell 2000 (US2000)"]
SWAP = 0.0002          # 0,02 % del precio por noche (estimado; falta el dato real de Vantage)
N = 8
SL = 2.0          # SL protector en ATR de 1H


def tabla():
    M = {}
    for m in an.TODOS:
        try:
            x = ec.cargar(m)
        except Exception:  # noqa: BLE001
            x = None
        if x is not None:
            M[m] = x
    R1 = pd.DataFrame({m: M[m]["df"]["close"].astype(float).pct_change() for m in M})
    filas = []
    for m, x in M.items():
        df = x["df"]
        F = an.rasgos(df, x["a"])
        otros = R1.reindex(df.index).drop(columns=[m], errors="ignore")
        F["otros_1h"] = otros.mean(axis=1) * 100
        F["otros_4h"] = otros.rolling(4, min_periods=1).sum().mean(axis=1) * 100
        if "Bitcoin (BTC)" in R1 and m != "Bitcoin (BTC)":
            b = R1["Bitcoin (BTC)"].reindex(df.index)
            F["btc_1h"], F["btc_4h"] = b * 100, b.rolling(4, min_periods=1).sum() * 100
        F["mercado"] = an.TODOS.index(m)
        y, co = an.objetivo(df, x["a"], x["sp"], N)
        c = df["close"].to_numpy(float)
        a = np.asarray(x["a"], float)
        noches = np.array([((df.index[min(i + N, len(df) - 1)].normalize() - t.normalize()).days)
                           for i, t in enumerate(df.index)])
        F["y"], F["coste"], F["swap_R"] = y, co, SWAP * c * noches / a
        hh, ll = df["high"].to_numpy(float), df["low"].to_numpy(float)
        for d, col in ((1, "yL"), (-1, "yS")):          # con SL protector de 2 ATR (como se operaria de verdad)
            v = np.full(len(c), np.nan)
            for i in range(len(c) - N):
                stop = c[i] - d * SL * a[i]
                r = d * (c[i + N] - c[i]) / a[i]
                for k in range(i + 1, i + N + 1):
                    if (ll[k] <= stop) if d > 0 else (hh[k] >= stop):
                        r = -SL
                        break
                v[i] = r
            F[col] = v
        F["m"], F["t"] = m, df.index
        filas.append(F.iloc[250:])
    D = pd.concat(filas, ignore_index=True)
    return D[np.isfinite(D.y)].reset_index(drop=True)


def main():
    import lightgbm as lgb
    D = tabla()
    X = [c for c in D.columns if c not in ("m", "t", "y", "coste", "swap_R", "yL", "yS")]
    t = pd.DatetimeIndex(D.t)
    meses = pd.period_range("2026-01", t.max().tz_convert(None).to_period("M"), freq="M")
    ops = []
    for mes in meses:
        ini = mes.start_time.tz_localize("UTC")
        fin = (mes.end_time + pd.Timedelta(seconds=1)).tz_localize("UTC")
        tr = np.asarray(t < ini - pd.Timedelta(hours=N))
        te = np.asarray((t >= ini) & (t < fin)) & D.m.isin(INDICES).to_numpy()
        if te.sum() == 0:
            continue
        mod = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=200,
                                subsample=0.8, subsample_freq=1, colsample_bytree=0.7, reg_lambda=5,
                                random_state=7, verbose=-1)
        mod.fit(D.loc[tr, X], D.loc[tr, "y"].clip(-6, 6))
        p_tr = np.abs(mod.predict(D.loc[tr & D.m.isin(INDICES).to_numpy(), X]))
        cortes = {10: np.quantile(p_tr, 0.90), 5: np.quantile(p_tr, 0.95)}
        sub = D.loc[te].copy()
        sub["p"] = mod.predict(sub[X])
        for q, corte in cortes.items():
            for m, g in sub.groupby("m"):
                g = g.sort_values("t")
                libre = None
                for _, f in g.iterrows():
                    if abs(f.p) < corte or (libre is not None and f.t < libre):
                        continue
                    d = np.sign(f.p)
                    rsl = (f.yL if d > 0 else f.yS) - f.coste - f.swap_R
                    ops.append(dict(q=q, mes=str(mes), m=m, R=d * f.y - f.coste, R_swap=d * f.y - f.coste - f.swap_R,
                                    R_sl=rsl))
                    libre = f.t + pd.Timedelta(hours=N)
        print(f"{mes}: entrenado con {tr.sum()} velas", flush=True)
    O = pd.DataFrame(ops)
    for q in (10, 5):
        o = O[O.q == q]
        print(f"\n=== {q} % más fuerte · {len(o)} operaciones (una a la vez, 8 velas) ===")
        print(f"  TOTAL     sin swap {an.txt(o.R)} · con swap {an.txt(o.R_swap)} · con swap y SL 2 ATR {an.txt(o.R_sl)}")
        print(f"  peor racha acumulada (con swap y SL): {(o.R_sl.cumsum() - o.R_sl.cumsum().cummax()).min():+.1f}R")
        for m, g in o.groupby("m"):
            print(f"  {m:24s} sin swap {an.txt(g.R)} · con swap {an.txt(g.R_swap)} · con SL {an.txt(g.R_sl)}")
        pm = o.groupby("mes").R_sl.agg(["mean", "count", "sum"])
        print(f"  meses que ganan (con swap y SL): {(pm['sum'] > 0).sum()} de {len(pm)}")
        for mes, f in pm.iterrows():
            print(f"    {mes}  {f['count']:4.0f} ops  {f['sum']:+7.2f}R  ({f['mean']:+.3f}R/op)")


if __name__ == "__main__":
    main()
