# -*- coding: utf-8 -*-
"""
¿QUE FUNCIONA EN LOS MERCADOS DONDE EL COMBO NO GANO? (forex, oro, plata, cripto, DAX). Precios reales de 1H.
Cada mercado tiene su personalidad, asi que se prueban FAMILIAS de estrategias distintas:
  1. RUPTURA Donchian (tendencia)            4. RUPTURA DE SESION (rango de Asia 0-7 UTC roto en Londres/NY)
  2. RSI extremo (vuelta a la media)          5. MOMENTUM (hacia donde fue el precio 24/72 h)
  3. Bandas de Bollinger (vuelta a la media)  6. FIN DE SEMANA cripto (lunes vs viernes)
Cada familia con varias medidas. HONESTO: la medida se ELIGE solo con los datos hasta 2025 y luego se examina en
2026-1 y 2026-2 sin tocarla. Ademas: de las 10 mejores medidas de 2025, ¿cuantas siguen ganando en 2026?
Una operacion a la vez, SL en ATR, spread descontado (el swap no esta incluido). No envia nada.
"""
import numpy as np
import pandas as pd

import estudio_combo as ec

MERCADOS = ["EUR/USD", "GBP/USD", "USD/JPY", "GBP/JPY", "Plata (XAG)", "Oro (XAU)", "Ethereum (ETH)",
            "Bitcoin (BTC)", "DAX (GER40)"]
C1, C2 = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")


def sim(o, h, l, c, a, ent, sl, tp, H, sp, salida=None):
    """ent: lista de (i, d, stop_opcional). Devuelve [(i, R)]. Una a la vez."""
    out, libre, n = [], -1, len(c)
    for e in ent:
        i, d = e[0], e[1]
        if i <= libre or i + 1 >= n or not a[i] > 0:
            continue
        stop = e[2] if len(e) > 2 and e[2] is not None else c[i] - d * sl * a[i]
        riesgo = abs(c[i] - stop)
        if riesgo <= 0:
            continue
        meta = c[i] + d * tp * riesgo if tp else None
        fin = min(i + H, n - 1)
        if salida is not None:
            fin = min(fin, salida(i))
        r, k_fin = None, fin
        for k in range(i + 1, fin + 1):
            if (l[k] <= stop) if d > 0 else (h[k] >= stop):
                r, k_fin = -1.0, k
                break
            if meta is not None and ((h[k] >= meta) if d > 0 else (l[k] <= meta)):
                r, k_fin = tp, k
                break
        if r is None:
            r = d * (c[fin] - c[i]) / riesgo
        out.append((i, r - sp / riesgo))
        libre = k_fin
    return out


def rsi(c, n):
    d = np.diff(c, prepend=c[0])
    up = pd.Series(np.maximum(d, 0)).ewm(alpha=1 / n).mean()
    dn = pd.Series(np.maximum(-d, 0)).ewm(alpha=1 / n).mean()
    return (100 - 100 / (1 + up / dn.replace(0, np.nan))).to_numpy()


def variantes(df, a):
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = df.index
    hora, dow = idx.hour, idx.dayofweek
    cs = pd.Series(c)
    V = {}
    # 1. Donchian
    for N in (24, 48, 120):
        hi = pd.Series(h).rolling(N).max().shift(1).to_numpy()
        lo = pd.Series(l).rolling(N).min().shift(1).to_numpy()
        ent = [(i, 1 if c[i] > hi[i] else -1) for i in range(N + 1, len(c)) if c[i] > hi[i] or c[i] < lo[i]]
        for H in (12, 48):
            for sl in (1.5, 3.0):
                V[f"Donchian {N}h · SL {sl} ATR · {H}h"] = (ent, sl, None, H)
    # 2. RSI
    for n, lim in ((2, 5), (14, 25)):
        r = rsi(c, n)
        ema = cs.ewm(span=200).mean().to_numpy()
        for filtro in (False, True):
            ent = [(i, 1 if r[i] < lim else -1) for i in range(200, len(c))
                   if (r[i] < lim or r[i] > 100 - lim) and (not filtro or (r[i] < lim) == (c[i] > ema[i]))]
            for H in (6, 24):
                V[f"RSI{n} {lim}/{100 - lim}{' +EMA200' if filtro else ''} · {H}h"] = (ent, 2.0, None, H)
    # 3. Bollinger
    for z in (2.0, 2.5):
        m, s = cs.rolling(20).mean(), cs.rolling(20).std()
        zz = ((cs - m) / s).to_numpy()
        ent = [(i, -1 if zz[i] > 0 else 1) for i in range(20, len(c)) if abs(zz[i]) > z]
        for H in (6, 24):
            V[f"Bollinger z>{z} vuelta · {H}h"] = (ent, 2.0, None, H)
    # 4. Ruptura de sesion de Asia (0-7 UTC), entrada 7-12 UTC, salida 20 UTC
    dia = idx.floor("D")
    g = pd.DataFrame({"h": h, "l": l, "d": dia, "hr": hora})
    asia = g[g.hr < 7].groupby("d").agg(hi=("h", "max"), lo=("l", "min"))
    AH = asia.hi.reindex(dia).to_numpy()
    AL = asia.lo.reindex(dia).to_numpy()
    for tp in (1.0, 2.0, None):
        ent, usado = [], set()
        for i in range(len(c)):
            if not (7 <= hora[i] < 12) or dia[i] in usado or not np.isfinite(AH[i]):
                continue
            if c[i] > AH[i]:
                ent.append((i, 1, AL[i]))
                usado.add(dia[i])
            elif c[i] < AL[i]:
                ent.append((i, -1, AH[i]))
                usado.add(dia[i])
        fin = lambda i, hora=hora: next((k for k in range(i, min(i + 16, len(c))) if hora[k] == 20), i + 13)
        V[f"Ruptura de Asia · TP {tp or 'no'}R"] = (ent, None, tp, 16, fin)
        # al reves: falsa ruptura
        ent2 = [(i, -d, c[i] + d * 1.0 * a[i]) for i, d, _s in ent]
        V[f"Falsa ruptura de Asia (contra) · TP {tp or 'no'}R"] = (ent2, None, tp, 16, fin)
    # 5. Momentum
    for k in (24, 72):
        ret = cs.pct_change(k).to_numpy()
        ent = [(i, int(np.sign(ret[i]))) for i in range(k, len(c)) if hora[i] == 0 and ret[i] != 0]
        for H in (24,):
            V[f"Momentum {k}h (a las 0 UTC) · {H}h"] = (ent, 2.0, None, H)
            V[f"Contra-momentum {k}h (a las 0 UTC) · {H}h"] = ([(i, -d) for i, d in ent], 2.0, None, H)
    # 6. Fin de semana / dia
    for dd, nombre in ((0, "lunes"), (4, "viernes"), (5, "sábado")):
        for d in (1, -1):
            ent = [(i, d) for i in range(len(c)) if dow[i] == dd and hora[i] == 0]
            V[f"{'Compra' if d > 0 else 'Venta'} el {nombre} 0 UTC · 24h"] = (ent, 3.0, None, 24)
    return V


def txt(r):
    r = np.asarray(r, float)
    return f"{100 * (r > 0).mean():3.0f}% {r.mean():+.3f}R (n{len(r):4d})" if len(r) else "     sin casos     "


def mercado(m, x):
    df = x["df"]
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    a = np.asarray(x["a"], float)
    t = df.index
    V = variantes(df, a)
    filas = []
    for nombre, v in V.items():
        ent, sl, tp, H = v[:4]
        sal = v[4] if len(v) > 4 else None
        ops = sim(o, h, l, c, a, ent, sl, tp, H, x["sp"], sal)
        if not ops:
            continue
        tr = np.array([0 if t[i] < C1 else (1 if t[i] < C2 else 2) for i, _ in ops])
        R = np.array([r for _, r in ops])
        filas.append(dict(v=nombre, R0=R[tr == 0], R1=R[tr == 1], R2=R[tr == 2]))
    T = pd.DataFrame(filas)
    T["m0"] = [r.mean() if len(r) >= 30 else -9 for r in T.R0]
    T = T.sort_values("m0", ascending=False).reset_index(drop=True)
    print(f"\n{m}  ({len(df)} velas desde {t[0]:%Y-%m-%d}; {len(T)} estrategias probadas)")
    vivas = 0
    for j, f in T.head(10).iterrows():
        ok = len(f.R1) and len(f.R2) and f.R1.mean() > 0 and f.R2.mean() > 0
        vivas += bool(ok)
        print(f"  {'✅' if ok else '  '} {'⭐' if j == 0 else ' '} {f.v:46s} hasta 2025 {txt(f.R0)} · 2026-1 {txt(f.R1)}"
              f" · 2026-2 {txt(f.R2)}")
    print(f"  → de las 10 mejores de 2025 siguen ganando en los dos tramos de 2026: {vivas} de 10 "
          f"(⭐ = la elegida solo con 2025)")


def main():
    for m in MERCADOS:
        try:
            x = ec.cargar(m)
        except Exception as e:  # noqa: BLE001
            print(m, "error", e)
            continue
        if x is not None:
            mercado(m, x)


if __name__ == "__main__":
    main()
