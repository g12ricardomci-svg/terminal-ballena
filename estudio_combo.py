# -*- coding: utf-8 -*-
"""
MEJORAR EL ⭐ COMBO (1H, 20-23 UTC, Lectura + Reversion de acuerdo) con ideas que aun no probamos:
  1) consenso entre mercados (el COMBO sale a la vez en varios indices)
  2) salida: TP/SL/plazo distintos y break-even en +1R
  3) entrada con orden limite esperando un retroceso
  4) filtros de fuerza: hora exacta, primera del dia, Lectura/Reversion mas fuertes, Direccion/Enjambre/EMA a favor,
     volatilidad, dia de la semana
  5) meta-modelo (regresion logistica) que aprende que COMBOs ganan
Se elige SOLO con datos hasta 2025; examen en 2026 (ene-jun | jul-hoy). Todo junto en Nasdaq, Dow, S&P y Oro.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_busqueda2 as b2
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

MERC = ["NASDAQ 100 (NAS100)", "Dow Jones (US30)", "S&P 500 (US500)", "Oro (XAU)"]
CONTROL = ["DAX (GER40)", "Plata (XAG)"]
INI, MITAD = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")


def cargar(nombre):
    yf_t, ex, _v, sp = CANDIDATOS[nombre]
    df = b2.datos(yf_t, ex, "1h")
    sup = [b2.superior(yf_t, ex, r) for r in b2.SUPERIOR["1h"]]
    if df is None or any(s is None or len(s) < 30 for s in sup):
        return None
    cas, _f, a = et.casillas(df, sup)
    raw = dict(et.CRUDO)
    return {"df": df, "cas": cas, "a": a, "raw": raw, "sp": sp}


def operar(o, h, l, c, a, i, d, tp, sl, H, lim, be, sp):
    """R (en unidades del riesgo) de una operacion; None si la orden limite no se llena."""
    n = len(c)
    if not a[i] > 0 or i + H >= n:
        return None
    if lim > 0:
        e = c[i] - d * lim * a[i]
        j = next((k for k in (i + 1, i + 2) if (l[k] <= e if d > 0 else h[k] >= e)), None)
        if j is None:
            return None
        ini = j
    else:
        e, ini = c[i], i + 1
    riesgo = sl * a[i]
    stop, meta = e - d * riesgo, e + d * tp * a[i]
    coste = sp / riesgo
    for k in range(ini, i + H + 1):
        if (l[k] <= stop) if d > 0 else (h[k] >= stop):
            return (stop - e) * d / riesgo - coste
        if (h[k] >= meta) if d > 0 else (l[k] <= meta):
            return tp / sl - coste
        if be and ((h[k] >= e + d * riesgo) if d > 0 else (l[k] <= e - riesgo * 1)):
            stop = e
    return d * (c[i + H] - e) / riesgo - coste


def candidatos(M):
    """Barras COMBO base de cada mercado y el consenso entre mercados a la misma hora."""
    base = {}
    for m, x in M.items():
        cas, df = x["cas"], x["df"]
        lec, rev = cas["Lectura (score)"].to_numpy(), cas["Reversión (▲ vs ▼)"].to_numpy()
        s = np.where((df.index.hour >= 19) & (lec != 0) & (lec == rev), lec, 0)
        base[m] = pd.Series(s, df.index)
    idx = sorted(set().union(*[set(v.index) for v in base.values()]))
    tabla = pd.DataFrame({m: v.reindex(idx) for m, v in base.items()}).fillna(0)
    for m, x in M.items():
        t = tabla.drop(columns=[m]).reindex(x["df"].index).fillna(0).to_numpy()
        s = base[m].to_numpy()[:, None]
        x["consenso"] = ((t == s) & (s != 0)).sum(axis=1)
        x["base"] = base[m].to_numpy()


def filtros(x):
    df, cas, raw = x["df"], x["cas"], x["raw"]
    s = x["base"]
    hora, dia = df.index.hour.to_numpy(), df.index.dayofweek.to_numpy()
    fecha = df.index.floor("D")
    F = {"COMBO base (20-23 UTC)": hora >= 20,
         "19-23 UTC": hora >= 19,
         "solo 20 UTC": hora == 20, "solo 21 UTC": hora == 21, "solo 22 UTC": hora == 22, "solo 23 UTC": hora == 23,
         "20-21 UTC": (hora == 20) | (hora == 21), "22-23 UTC": hora >= 22}
    sb = np.where(hora >= 20, s, 0)
    prim = pd.Series(sb != 0, df.index).groupby(fecha).cumsum().to_numpy() == 1
    F["primera del día"] = (hora >= 20) & prim
    sc, rv, ej = raw["score"], raw["rev"], raw["enj"]
    F["Lectura fuerte |≥25|"] = (hora >= 20) & (np.abs(sc) >= 25)
    F["Lectura fuerte |≥40|"] = (hora >= 20) & (np.abs(sc) >= 40)
    F["Reversión fuerte |≥30|"] = (hora >= 20) & (np.abs(rv) >= 30)
    F["Reversión fuerte |≥50|"] = (hora >= 20) & (np.abs(rv) >= 50)
    for col, nom in (("🧭 Dirección", "Dirección a favor"), ("Enjambre (▲ vs ▼)", "Enjambre a favor"),
                     ("Tendencia 15M (EMA50/200)", "EMA50/200 a favor"), ("EMA 200", "EMA200 a favor")):
        F[nom] = (hora >= 20) & (cas[col].to_numpy() == s)
        F[nom.replace("a favor", "en contra")] = (hora >= 20) & (cas[col].to_numpy() == -s)
    F["Enjambre fuerte a favor (≥30)"] = (hora >= 20) & (np.sign(ej) == s) & (np.abs(ej) >= 30)
    ar = raw["atr_rel"]
    F["vol alta"] = (hora >= 20) & (ar >= 1)
    F["vol baja"] = (hora >= 20) & (ar < 1)
    F["sin viernes"] = (hora >= 20) & (dia != 4)
    F["sin lunes"] = (hora >= 20) & (dia != 0)
    F["z20 estirado |≥1,5|"] = (hora >= 20) & (np.abs(raw["z20"]) >= 1.5)
    for k in (1, 2):
        F[f"consenso ≥{k} mercado(s) más"] = (hora >= 20) & (x["consenso"] >= k)
    return F


def tramo(t):
    return 0 if t < INI else 1 if t < MITAD else 2


def evaluar(M, nombres, filtro, tp, sl, H, lim, be):
    """Suma por tramo: n, ganadas, R."""
    out = np.zeros((3, 3))
    for m in nombres:
        x = M[m]
        df = x["df"]
        o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        s = np.where(x["F"][filtro], x["base"], 0)
        libre = 0
        for i in np.nonzero(s)[0]:
            if i < max(libre, 300):
                continue
            r = operar(o, h, l, c, x["a"], i, int(s[i]), tp, sl, H, lim, be, x["sp"])
            if r is None:
                continue
            libre = i + H
            t = tramo(df.index[i])
            out[t] += (1, r > 0, r)
    return out


def txt(v):
    n = int(v[0])
    return f"{100 * v[1] / n:4.0f}% {v[2] / n:+.3f}R (n{n:4d})" if n else "      sin casos      "


def meta_modelo(M, nombres):
    """Regresion logistica: aprende hasta 2025 que COMBOs ganan; en 2026 solo toma los de probabilidad alta."""
    X, Y, T, R = [], [], [], []
    for m in nombres:
        x = M[m]
        df = x["df"]
        o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        raw, cas = x["raw"], x["cas"]
        s = np.where(df.index.hour >= 20, x["base"], 0)
        libre = 0
        for i in np.nonzero(s)[0]:
            if i < max(libre, 300):
                continue
            d = int(s[i])
            r = operar(o, h, l, c, x["a"], i, d, 2.0, 1.0, 16, 0, False, x["sp"])
            if r is None:
                continue
            libre = i + 16
            f = [d * raw["score"][i] / 100, d * raw["rev"][i] / 100, d * raw["enj"][i] / 100, d * raw["z20"][i],
                 raw["atr_rel"][i], df.index[i].hour - 21.5, x["consenso"][i],
                 d * cas["🧭 Dirección"].iat[i], d * cas["Tendencia 15M (EMA50/200)"].iat[i], d * cas["EMA 200"].iat[i],
                 float(df.index[i].dayofweek == 4), float(m == "Oro (XAU)")]
            X.append(np.nan_to_num(f))
            Y.append(float(r > 0))
            T.append(tramo(df.index[i]))
            R.append(r)
    X, Y, T, R = (np.array(v, float) for v in (X, Y, T, R))
    tr = T == 0
    mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
    Z = np.c_[np.ones(len(X)), (X - mu) / sd]
    w = np.zeros(Z.shape[1])
    for _ in range(3000):
        p = 1 / (1 + np.exp(-Z[tr] @ w))
        w -= 0.1 * (Z[tr].T @ (p - Y[tr]) / tr.sum() + 0.01 * np.r_[0, w[1:]])
    p = 1 / (1 + np.exp(-Z @ w))
    print("\nMETA-MODELO (regresión logística, aprende hasta 2025)")
    nombres_f = ["Lectura", "Reversión", "Enjambre", "z20", "volatilidad", "hora", "consenso", "Dirección", "EMA50/200",
                 "EMA200", "viernes", "es oro"]
    print("  pesos:", ", ".join(f"{n} {v:+.2f}" for n, v in zip(nombres_f, w[1:])))
    for q in (0, 30, 50, 70):
        corte = np.percentile(p[tr], q) if q else 0.0
        fila = []
        for t in (0, 1, 2):
            m_ = (T == t) & (p >= corte)
            fila.append(f"{100 * Y[m_].mean():.0f}% {R[m_].mean():+.3f}R (n{m_.sum()})" if m_.any() else "sin casos")
        print(f"  el {100 - q}% más probable (p ≥ {corte:.2f}): hasta 2025 {fila[0]} · 2026-1 {fila[1]} · 2026-2 {fila[2]}")


def main():
    M = {}
    for m in MERC + CONTROL:
        try:
            x = cargar(m)
        except Exception as e:
            print(m, "error", e)
            continue
        if x is not None:
            M[m] = x
            print(f"{m}: {len(x['df'])} velas desde {x['df'].index[0]:%Y-%m-%d}", flush=True)
    candidatos(M)
    for x in M.values():
        x["F"] = filtros(x)
    nombres = [m for m in MERC if m in M]
    salidas = [(tp, sl, H) for tp in (1.0, 1.5, 2.0, 3.0) for sl in (0.75, 1.0, 1.5) for H in (8, 16, 24)]
    variantes = {("COMBO base (20-23 UTC)", tp, sl, H, lim, be)
                 for (tp, sl, H), lim, be in itertools.product(salidas, (0, 0.25, 0.5), (False, True))}
    for fil in M[nombres[0]]["F"]:
        for tp, H, lim, be in itertools.product((1.5, 2.0, 3.0), (16, 24), (0, 0.25), (False, True)):
            variantes.add((fil, tp, 1.0, H, lim, be))
    filas = []
    for k in sorted(variantes, key=str):
        filas.append((k, evaluar(M, nombres, *k)))
    print(f"\n{len(filas)} variantes probadas (4 mercados juntos)")
    clave = lambda k: f"{k[0]} | TP {k[1]} / SL {k[2]} ATR | {k[3]} velas | " \
                      f"{'límite ' + str(k[4]) + ' ATR' if k[4] else 'a mercado'}{' | BE +1R' if k[5] else ''}"
    base = dict(filas)[("COMBO base (20-23 UTC)", 2.0, 1.0, 16, 0, False)]
    print(f"\nREFERENCIA ⭐ COMBO actual: hasta 2025 {txt(base[0])} · 2026-1 {txt(base[1])} · 2026-2 {txt(base[2])}")

    print("\nCADA FILTRO con la salida actual (TP 2 / SL 1, 16 velas, a mercado)")
    for (k, v) in filas:
        if k[1:] == (2.0, 1.0, 16, 0, False):
            print(f"  {k[0]:34s} hasta 2025 {txt(v[0])} · 2026-1 {txt(v[1])} · 2026-2 {txt(v[2])}")

    print("\nCADA SALIDA/ENTRADA con el filtro base")
    for (k, v) in sorted(filas, key=lambda f: -(f[1][0][2] / max(f[1][0][0], 1))):
        if k[0] == "COMBO base (20-23 UTC)" and v[0][0] >= 100:
            print(f"  {clave(k)[25:]:52s} hasta 2025 {txt(v[0])} · 2026-1 {txt(v[1])} · 2026-2 {txt(v[2])}")

    print("\nLAS 25 MEJORES VARIANTES ELEGIDAS SOLO CON DATOS HASTA 2025 (mín. 120 ops), y su examen en 2026")
    ok = [f for f in filas if f[1][0][0] >= 120]
    ok.sort(key=lambda f: -(f[1][0][2] / f[1][0][0]) * np.sqrt(f[1][0][0]))
    g1 = g2 = amb = 0
    for k, v in ok[:25]:
        r1 = v[1][2] / max(v[1][0], 1)
        r2 = v[2][2] / max(v[2][0], 1)
        g1, g2, amb = g1 + (r1 > 0), g2 + (r2 > 0), amb + (r1 > 0 and r2 > 0)
        print(f"  {clave(k)}\n     hasta 2025 {txt(v[0])} · 2026-1 {txt(v[1])} · 2026-2 {txt(v[2])}")
    print(f"  → ganan 2026-1: {g1}/25 · 2026-2: {g2}/25 · las dos: {amb}/25")

    ctrl = [m for m in CONTROL if m in M]
    if ctrl:
        print("\nCONTROL en mercados que NO se usaron para elegir (DAX, Plata), las 5 mejores:")
        for k, v in ok[:5]:
            w = evaluar(M, ctrl, *k)
            print(f"  {clave(k)}\n     hasta 2025 {txt(w[0])} · 2026-1 {txt(w[1])} · 2026-2 {txt(w[2])}")
    meta_modelo(M, nombres)


if __name__ == "__main__":
    main()
