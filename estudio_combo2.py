# -*- coding: utf-8 -*-
"""
MEJORAR EL ⭐ COMBO (segunda ronda) con cosas que aun no habiamos medido:
  1) contexto macro del dia anterior (VIX, dolar DXY, bono US10Y) y la vela diaria de ayer
  2) volumen relativo de la vela de la senal, fin de mes
  3) IA mas potente: bosque aleatorio y gradient boosting vs regresion logistica,
     entrenando hasta 2025 y tambien re-entrenando cada mes en 2026 (walk-forward)
  4) tamano de la apuesta segun la nota del modelo (equity y caida maxima en 2026)
  5) el COMBO en grafico de 2 horas y en mercados nuevos (Russell 2000, Nikkei)
Se elige SOLO con datos hasta 2025; examen en 2026 (ene-jun | jul-hoy). No envia nada.
"""
import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

NUEVOS = {"Russell 2000 (US2000)": ("RTY=F", None, 0.01, 0.4), "Nikkei 225 (JP225)": ("NKD=F", None, 0.01, 10.0)}
CANDIDATOS.update(NUEVOS)
MACRO = {"vix": "^VIX", "dxy": "DX-Y.NYB", "tnx": "^TNX"}
TP, SL, H = 2.0, 1.0, 16


def macro_diario():
    out = {}
    for k, t in MACRO.items():
        try:
            d = et.superior(t, None, "1d", None)
        except Exception as e:  # noqa: BLE001
            print("macro", t, "error", e)
            d = None
        if d is not None and len(d) > 30:
            c = d["close"]
            c.index = c.index.tz_convert("UTC") if c.index.tz is not None else c.index.tz_localize("UTC")
            c.index = c.index.floor("D")
            out[k] = c[~c.index.duplicated(keep="last")]
    return out


def al_dia(serie, idx):
    """Valor del dia ANTERIOR ya cerrado para cada vela horaria (sin mirar el futuro)."""
    s = serie.shift(1)
    dias = idx.floor("D")
    u = dias.unique()
    return s.reindex(s.index.union(u)).ffill().reindex(u).reindex(dias).to_numpy()


def extras(x, mac):
    df = x["df"]
    idx = df.index
    e = {}
    for k, c in mac.items():
        e[k] = al_dia(c, idx)
        e[k + "_5d"] = al_dia(c.pct_change(5) if k != "tnx" else c.diff(5), idx)
    v = df["volume"].astype(float).replace(0, np.nan)
    hora = idx.hour
    med = v.groupby(hora).transform(lambda s: s.rolling(40, min_periods=10).median().shift(1))
    e["vol_rel"] = np.nan_to_num((v / med).to_numpy(), nan=1.0)
    d1 = et._rs(df, "1D")
    rango = (d1["high"] - d1["low"]).replace(0, np.nan)
    e["ayer_dir"] = al_dia(np.sign(d1["close"] - d1["open"]), idx)
    e["ayer_pos"] = al_dia((d1["close"] - d1["low"]) / rango, idx)
    hoy_ab = df["open"].groupby(idx.floor("D")).transform("first")
    e["hoy_mov"] = ((df["close"] - hoy_ab) / np.maximum(x["a"], 1e-9)).to_numpy()
    e["fin_mes"] = (idx.days_in_month - idx.day <= 2).astype(float)
    x["ext"] = e


def tabla_ops(M, nombres, hora_min=20):
    """Una fila por COMBO operado (una operacion a la vez por mercado)."""
    filas = []
    for m in nombres:
        x = M[m]
        df = x["df"]
        o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        raw, cas, e = x["raw"], x["cas"], x["ext"]
        s = np.where(df.index.hour >= hora_min, x["base"], 0)
        libre = 0
        for i in np.nonzero(s)[0]:
            if i < max(libre, 300):
                continue
            d = int(s[i])
            r = ec.operar(o, h, l, c, x["a"], i, d, TP, SL, H, 0, False, x["sp"])
            if r is None:
                continue
            libre = i + H
            f = {"Lectura": d * raw["score"][i] / 100, "Reversión": d * raw["rev"][i] / 100,
                 "Enjambre": d * raw["enj"][i] / 100, "z20": d * raw["z20"][i], "volatilidad": raw["atr_rel"][i],
                 "hora": df.index[i].hour - 21.5, "consenso": x["consenso"][i],
                 "Dirección": d * cas["🧭 Dirección"].iat[i], "EMA50/200": d * cas["Tendencia 15M (EMA50/200)"].iat[i],
                 "EMA200": d * cas["EMA 200"].iat[i], "viernes": float(df.index[i].dayofweek == 4),
                 "es oro": float(m == "Oro (XAU)"),
                 "VIX": e.get("vix", np.zeros(len(df)))[i], "VIX 5d": e.get("vix_5d", np.zeros(len(df)))[i],
                 "dólar 5d ·dir": d * e.get("dxy_5d", np.zeros(len(df)))[i],
                 "bono 5d ·dir": d * e.get("tnx_5d", np.zeros(len(df)))[i],
                 "volumen rel": e["vol_rel"][i], "vela de ayer ·dir": d * e["ayer_dir"][i],
                 "cierre ayer en rango": e["ayer_pos"][i] if d > 0 else 1 - e["ayer_pos"][i],
                 "movimiento de hoy ·dir": d * e["hoy_mov"][i], "fin de mes": e["fin_mes"][i]}
            filas.append({"mercado": m, "t": df.index[i], "tramo": ec.tramo(df.index[i]), "R": r,
                          "gana": float(r > 0), **{k: float(np.nan_to_num(v)) for k, v in f.items()}})
    return pd.DataFrame(filas)


BASICAS = ["Lectura", "Reversión", "Enjambre", "z20", "volatilidad", "hora", "consenso", "Dirección", "EMA50/200",
           "EMA200", "viernes", "es oro"]


def txt(R):
    R = np.asarray(R, float)
    return f"{100 * (R > 0).mean():3.0f}% {R.mean():+.3f}R (n{len(R):3d})" if len(R) else "     sin casos     "


def logistica():
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=2000))


def bosque():
    from sklearn.ensemble import RandomForestClassifier
    return RandomForestClassifier(n_estimators=400, min_samples_leaf=25, max_features=0.5, random_state=7, n_jobs=-1)


def boosting():
    from sklearn.ensemble import GradientBoostingClassifier
    return GradientBoostingClassifier(n_estimators=150, max_depth=2, learning_rate=0.05, subsample=0.8,
                                      min_samples_leaf=25, random_state=7)


def probar_modelos(D):
    print("\n1-3) IA: ¿qué COMBOs ganan? (aprende con datos hasta 2025; examen 2026)")
    print(f"  referencia todos los COMBOs: hasta 2025 {txt(D.R[D.tramo == 0])} · "
          f"2026-1 {txt(D.R[D.tramo == 1])} · 2026-2 {txt(D.R[D.tramo == 2])}")
    todas = [c for c in D.columns if c not in ("mercado", "t", "tramo", "R", "gana")]
    juegos = {"básicas (12)": BASICAS, "básicas + macro + volumen + ayer (21)": todas}
    modelos = {"logística": logistica, "bosque aleatorio": bosque, "gradient boosting": boosting}
    tr = (D.tramo == 0).to_numpy()
    mejores = {}
    for jn, cols in juegos.items():
        X, Y = D[cols].to_numpy(float), D.gana.to_numpy()
        for mn, fab in modelos.items():
            # a) entrenado una vez hasta 2025
            mod = fab().fit(X[tr], Y[tr])
            p_fijo = mod.predict_proba(X)[:, 1]
            # b) walk-forward: cada mes de 2026 se re-entrena con todo lo cerrado antes de ese mes
            p_wf = p_fijo.copy()
            mes_de = D.t.dt.tz_convert(None).dt.to_period("M")
            meses = mes_de[~tr].unique()
            for mes in meses:
                ini = mes.to_timestamp().tz_localize("UTC")
                ent = (D.t < ini - pd.Timedelta(days=1)).to_numpy()
                sel = (mes_de == mes).to_numpy()
                if sel.any():
                    p_wf[sel] = fab().fit(X[ent], Y[ent]).predict_proba(X[sel])[:, 1]
            for modo, p in (("fijo", p_fijo), ("re-entrena cada mes", p_wf)):
                print(f"\n  {mn} · {jn} · {modo}")
                for q in (50, 70):
                    corte = np.percentile(p[tr], q)
                    m_ = p >= corte
                    print(f"    el {100 - q}% mejor: hasta 2025 {txt(D.R[tr & m_])} · "
                          f"2026-1 {txt(D.R[(D.tramo == 1) & m_])} · 2026-2 {txt(D.R[(D.tramo == 2) & m_])}")
                mejores[(mn, jn, modo)] = p
            if mn == "bosque aleatorio" and jn.startswith("básicas +"):
                imp = sorted(zip(cols, mod.feature_importances_), key=lambda z: -z[1])
                print("    lo que más mira el bosque:", ", ".join(f"{c} {v:.2f}" for c, v in imp[:8]))
            if mn == "logística" and jn.startswith("básicas +"):
                w = mod[-1].coef_[0]
                print("    pesos:", ", ".join(f"{c} {v:+.2f}" for c, v in sorted(zip(cols, w), key=lambda z: -abs(z[1]))))
    return mejores


def una_por_una(D):
    print("\n1-2) CADA DATO NUEVO SOLO (mitad de arriba vs mitad de abajo según la mediana hasta 2025)")
    tr = D.tramo == 0
    for c in ["VIX", "VIX 5d", "dólar 5d ·dir", "bono 5d ·dir", "volumen rel", "vela de ayer ·dir",
              "cierre ayer en rango", "movimiento de hoy ·dir", "fin de mes"]:
        med = D[c][tr].median()
        for nom, m_ in ((f"{c} > {med:.3g}", D[c] > med), (f"{c} ≤ {med:.3g}", D[c] <= med)):
            print(f"  {nom:34s} hasta 2025 {txt(D.R[tr & m_])} · 2026-1 {txt(D.R[(D.tramo == 1) & m_])} · "
                  f"2026-2 {txt(D.R[(D.tramo == 2) & m_])}")


def equity(R):
    eq = np.cumsum(R)
    dd = np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]) if len(R) else 0
    return f"total {eq[-1] if len(R) else 0:+6.1f}R · caída máx {dd:5.1f}R · n{len(R)}"


def tamano(D, mejores):
    print("\n4) TAMAÑO DE LA APUESTA SEGÚN LA NOTA (2026, todas las señales, orden por fecha)")
    tr = (D.tramo == 0).to_numpy()
    E = D[~tr].sort_values("t")
    print(f"  siempre 1 unidad            {equity(E.R.to_numpy())}")
    for k, p in mejores.items():
        if k[2] != "re-entrena cada mes":
            continue
        q1, q2 = np.percentile(p[tr], [33, 67])
        pe = pd.Series(p, D.index)[E.index].to_numpy()
        peso = np.where(pe >= q2, 1.5, np.where(pe >= q1, 1.0, 0.5))
        solo = pe >= np.percentile(p[tr], 50)
        jn = "con macro" if "+" in k[1] else "básicas"
        print(f"  {k[0][:12]:12s} {jn:9s} 0,5/1/1,5x  {equity(E.R.to_numpy() * peso)}")
        print(f"  {k[0][:12]:12s} {jn:9s} solo mitad  {equity(E.R.to_numpy()[solo])}")
    for k in (1, 2):
        m_ = E.consenso.to_numpy() >= k
        print(f"  solo consenso ≥{k}            {equity(E.R.to_numpy()[m_])}")


def combinado(D, mejores):
    print("\n   IA (logística básicas, re-entrena) + consenso entre mercados")
    p = mejores.get(("logística", "básicas (12)", "re-entrena cada mes"))
    if p is None:
        return
    tr = (D.tramo == 0).to_numpy()
    for q in (0, 50, 70):
        alta = p >= (np.percentile(p[tr], q) if q else -1)
        for k in (0, 1, 2):
            m_ = alta & (D.consenso.to_numpy() >= k)
            print(f"    IA top {100 - q:3d}% y consenso ≥{k}: hasta 2025 {txt(D.R[tr & m_])} · "
                  f"2026-1 {txt(D.R[(D.tramo == 1) & m_])} · 2026-2 {txt(D.R[(D.tramo == 2) & m_])}")


def por_mercado(M, nombres, titulo, hmin=20, horas=H, df_key="df"):
    print(f"\n{titulo}")
    for m in nombres:
        x = M[m]
        df = x[df_key]
        o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        s = np.where(df.index.hour >= hmin, x["base" if df_key == "df" else "base2"], 0)
        a = x["a" if df_key == "df" else "a2"]
        R, T, libre = [], [], 0
        for i in np.nonzero(s)[0]:
            if i < max(libre, 150):
                continue
            r = ec.operar(o, h, l, c, a, i, int(s[i]), TP, SL, horas, 0, False, x["sp"])
            if r is None:
                continue
            libre = i + horas
            R.append(r)
            T.append(ec.tramo(df.index[i]))
        R, T = np.array(R), np.array(T)
        print(f"  {m:24s} hasta 2025 {txt(R[T == 0])} · 2026-1 {txt(R[T == 1])} · 2026-2 {txt(R[T == 2])}")


def combo_2h(M, nombres):
    for m in nombres:
        x = M[m]
        yf_t, ex, _v, _sp = CANDIDATOS[m]
        d2 = et._rs(x["df"], "2h")
        sup = [ec.b2.superior(yf_t, ex, r) for r in ec.b2.SUPERIOR["1h"]]
        cas, _f, a = et.casillas(d2, sup)
        lec, rev = cas["Lectura (score)"].to_numpy(), cas["Reversión (▲ vs ▼)"].to_numpy()
        x["df2"], x["a2"] = d2, a
        x["base2"] = np.where((lec != 0) & (lec == rev), lec, 0)


def main():
    M = {}
    for m in ec.MERC + ec.CONTROL + list(NUEVOS):
        try:
            x = ec.cargar(m)
        except Exception as e:  # noqa: BLE001
            print(m, "error", e)
            continue
        if x is not None:
            M[m] = x
            print(f"{m}: {len(x['df'])} velas desde {x['df'].index[0]:%Y-%m-%d}", flush=True)
    ec.candidatos(M)
    mac = macro_diario()
    print("macro cargado:", ", ".join(f"{k} {len(v)} días" for k, v in mac.items()) or "nada")
    for x in M.values():
        extras(x, mac)
    nombres = [m for m in ec.MERC if m in M]

    D = tabla_ops(M, nombres)
    una_por_una(D)
    mejores = probar_modelos(D)
    combinado(D, mejores)
    tamano(D, mejores)

    nuevos = [m for m in list(NUEVOS) + ec.CONTROL if m in M]
    por_mercado(M, nombres + nuevos, "5a) ⭐ COMBO actual (1H, 20-23 UTC) mercado por mercado, incluidos los NUEVOS")
    try:
        combo_2h(M, nombres + nuevos)
        for hmin in (20, 18):
            por_mercado(M, nombres + nuevos, f"5b) ⭐ COMBO en gráfico de 2 HORAS (desde {hmin} UTC, plazo 8 velas)",
                        hmin=hmin, horas=8, df_key="df2")
    except Exception as e:  # noqa: BLE001
        print("2h error", e)


if __name__ == "__main__":
    main()
