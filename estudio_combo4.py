# -*- coding: utf-8 -*-
"""
⭐ COMBO cuarta ronda:
  A) MERCADOS NUEVOS con la regla fija (no se ajusta nada: todo es examen): cripto, forex, energia, metales.
  B) SALIDAS INTELIGENTES: stop que persigue (trailing), mitad en +1R y el resto a 3R, aguantar hasta la apertura
     de Nueva York del dia siguiente, break-even.
  C) TU CUENTA DE $10 EN 2026: lotes de 0,01 en Vantage, cuanto habria ganado/perdido y la peor caida.
No envia nada.
"""
import numpy as np
import pandas as pd

import estudio_combo as ec
from estudio_mercados import CANDIDATOS

NUEVOS = {"Russell 2000 (US2000)": ("RTY=F", None, 0.01, 0.4),
          "Bitcoin (BTC)": ("BTC-USD", "BTC/USDT", 0.01, 20.0), "Ethereum (ETH)": ("ETH-USD", "ETH/USDT", 0.01, 2.0),
          "EUR/USD": ("EURUSD=X", None, 1000.0, 0.00012), "GBP/USD": ("GBPUSD=X", None, 1000.0, 0.00015),
          "USD/JPY": ("JPY=X", None, 6.45, 0.015), "AUD/USD": ("AUDUSD=X", None, 1000.0, 0.00015),
          "GBP/JPY": ("GBPJPY=X", None, 6.45, 0.03), "Petróleo WTI": ("CL=F", None, 10.0, 0.03),
          "Gas natural": ("NG=F", None, 100.0, 0.005), "Cobre": ("HG=F", None, 250.0, 0.003),
          "Platino": ("PL=F", None, 1.0, 1.0)}
for k, v in NUEVOS.items():
    CANDIDATOS.setdefault(k, v)
CINCO = ec.MERC + ["Russell 2000 (US2000)"]


def txt(R):
    R = np.asarray(R, float)
    return f"{100 * (R > 0).mean():3.0f}% {R.mean():+.3f}R (n{len(R):3d})" if len(R) else "     sin casos     "


def fin_mes(t):
    return t.days_in_month - t.day <= 2


def salida(o, h, l, c, a, idx, i, d, modo, sp):
    """R de una operacion COMBO con distintas salidas (entrada al cierre de la vela i, SL 1 ATR)."""
    n = len(c)
    e, at = c[i], a[i]
    if not at > 0:
        return None
    coste = sp / at
    stop = e - d * at
    if modo == "base":                      # TP 2 / SL 1 / 16 velas
        return ec.operar(o, h, l, c, a, i, d, 2.0, 1.0, 16, 0, False, sp)
    if modo == "BE en +1R":
        return ec.operar(o, h, l, c, a, i, d, 2.0, 1.0, 16, 0, True, sp)
    if modo == "mitad en 1R, resto a 3R":
        H = 24
        if i + H >= n:
            return None
        tp1, tp2, mitad = e + d * at, e + d * 3 * at, False
        for k in range(i + 1, i + H + 1):
            if (l[k] <= stop) if d > 0 else (h[k] >= stop):
                return (0.5 * 1.0 + 0.5 * 0.0 if mitad else -1.0) - coste
            if not mitad and ((h[k] >= tp1) if d > 0 else (l[k] <= tp1)):
                mitad, stop = True, e
            if mitad and ((h[k] >= tp2) if d > 0 else (l[k] <= tp2)):
                return 0.5 + 1.5 - coste
        fin = d * (c[i + H] - e) / at
        return (0.5 + 0.5 * fin if mitad else fin) - coste
    if modo.startswith("trailing"):         # tras +1R el stop persigue a X ATR del mejor precio
        X = 1.0 if "1 ATR" in modo else 1.5
        H = 32
        if i + H >= n:
            return None
        mejor, activo = e, False
        for k in range(i + 1, i + H + 1):
            if (l[k] <= stop) if d > 0 else (h[k] >= stop):
                return d * (stop - e) / at - coste
            mejor = max(mejor, h[k]) if d > 0 else min(mejor, l[k])
            if d * (mejor - e) >= at:
                activo = True
            if activo:
                nuevo = mejor - d * X * at
                stop = max(stop, nuevo, e) if d > 0 else min(stop, nuevo, e)
        return d * (c[i + H] - e) / at - coste
    if modo == "hasta apertura NY (14 UTC)":   # solo SL, cierra a las 14:00 UTC del dia siguiente
        lim = idx[i].normalize() + pd.Timedelta(days=1, hours=14)
        for k in range(i + 1, n):
            if (l[k] <= stop) if d > 0 else (h[k] >= stop):
                return -1.0 - coste
            if idx[k] >= lim:
                return d * (c[k] - e) / at - coste
        return None
    raise ValueError(modo)


MODOS = ["base", "BE en +1R", "mitad en 1R, resto a 3R", "trailing 1 ATR tras +1R", "trailing 1,5 ATR tras +1R",
         "hasta apertura NY (14 UTC)"]


def ops(x, modo, hmin=20):
    df = x["df"]
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    s = np.where(df.index.hour >= hmin, x["base"], 0)
    out, libre = [], 0
    for i in np.nonzero(s)[0]:
        if i < max(libre, 300) or fin_mes(df.index[i]):
            continue
        r = salida(o, h, l, c, x["a"], df.index, i, int(s[i]), modo, x["sp"])
        if r is None:
            continue
        libre = i + 16
        out.append((df.index[i], ec.tramo(df.index[i]), r, i))
    return out


def linea(L):
    T = np.array([z[1] for z in L])
    R = np.array([z[2] for z in L])
    return f"hasta 2025 {txt(R[T == 0])} · 2026-1 {txt(R[T == 1])} · 2026-2 {txt(R[T == 2])}"


def main():
    M = {}
    for m in CINCO + [k for k in NUEVOS if k not in CINCO]:
        try:
            x = ec.cargar(m)
        except Exception as e:  # noqa: BLE001
            print(m, "error", e)
            continue
        if x is not None:
            M[m] = x
            print(f"{m}: {len(x['df'])} velas desde {x['df'].index[0]:%Y-%m-%d}", flush=True)
    ec.candidatos(M)

    print("\nA) ⭐ COMBO (regla fija, 20-23 UTC, TP 2 / SL 1, sin fin de mes) EN CADA MERCADO")
    for m in M:
        print(f"  {m:24s} {linea(ops(M[m], 'base'))}")
    print("  (los que ganen en 2025, 2026-1 y 2026-2 son candidatos; los demás, fuera)")

    print("\nB) SALIDAS en los 5 mercados del COMBO (todos juntos)")
    for modo in MODOS:
        L = [z for m in CINCO if m in M for z in ops(M[m], modo)]
        print(f"  {modo:28s} {linea(L)}")

    print("\nC) TU CUENTA DE $10 EN 2026 (0,01 lotes, salida actual, una operación a la vez por mercado)")
    filas = []
    for m in CINCO:
        if m not in M:
            continue
        x = M[m]
        v = CANDIDATOS[m][2]
        for t, tr, r, i in ops(x, "base"):
            if tr == 0:
                continue
            filas.append((t, m, r, r * x["a"][i] * v, x["a"][i] * v))
    F = pd.DataFrame(filas, columns=["t", "mercado", "R", "usd", "riesgo"]).sort_values("t")
    for nom, sub in (("todas las señales", F), ("solo las que arriesgan ≤ $0,50 (5 % de $10)", F[F.riesgo <= 0.5]),
                     ("solo índices (sin Oro)", F[F.mercado != "Oro (XAU)"])):
        eq = 10 + sub.usd.cumsum().to_numpy()
        pico = np.maximum.accumulate(np.r_[10, eq])
        dd = np.max(pico - np.r_[10, eq]) if len(eq) else 0
        print(f"  {nom:44s} {len(sub):3d} ops · cuenta final ${eq[-1] if len(eq) else 10:7.2f} · "
              f"peor caída ${dd:6.2f} · riesgo medio por op ${sub.riesgo.mean() if len(sub) else 0:5.2f}"
              f" · {'se quema' if len(eq) and eq.min() <= 0 else 'no se quema'} (mínimo ${eq.min() if len(eq) else 10:.2f})")
    print("  riesgo medio por operación (0,01 lotes) en cada mercado:")
    for m, g in F.groupby("mercado"):
        print(f"    {m:24s} ${g.riesgo.mean():6.2f} por op · {len(g)} ops · {g.usd.sum():+8.2f} $ en 2026")


if __name__ == "__main__":
    main()
