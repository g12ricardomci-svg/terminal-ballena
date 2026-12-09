# -*- coding: utf-8 -*-
"""
MILLONES DE COMBINACIONES para burlar al algoritmo, con un examen en TRES pasos para que la suerte no engane:
  1) se buscan las reglas en 2025 (y 2024 en oro/bitcoin)       -> "candidatas"
  2) se VALIDAN en 2026-1 sin tocarlas                          -> "validadas"
  3) se EXAMINAN en 2026-2, que nunca se miro                   -> resultado final
Regla = evento base (ruptura real o barrido de 24h/72h/ayer/Asia) x mercado x salida x hasta 3 filtros de ~30
(hora, dia, EMA200, pendiente EMA50, tendencia diaria, volatilidad, volumen, tamano de vela, ultimas 24 h,
lo que hicieron los otros mercados y Bitcoin, posicion en el rango...). Precios reales, spread descontado.
Tambien se compara con el AZAR: las mismas reglas con la direccion al reves.
No envia nada.
"""
import itertools
import time

import numpy as np
import pandas as pd

import estudio_barridos as eb
import estudio_combo as ec

SALIDAS = {"SL mecha/1,5 ATR · TP 2R · 24h": (2.0, 24), "SL · sin TP · 48h": (None, 48), "SL · TP 1R · 8h": (1.0, 8)}


def filtros(df, a, R1, m):
    h, l, c, o = (df[k].to_numpy(float) for k in ("high", "low", "close", "open"))
    idx = df.index
    cs = pd.Series(c, index=idx)
    ema200 = cs.ewm(span=200).mean().to_numpy()
    ema50 = cs.ewm(span=50).mean()
    pend50 = np.sign(ema50.diff(5).to_numpy())
    d1 = cs.resample("1D").last().dropna()
    tend_d = np.sign(d1.ewm(span=20).mean().diff()).shift(1).reindex(idx.floor("D")).to_numpy()
    ar = pd.Series(a, index=idx)
    vol_alto = (ar > ar.rolling(200).median()).to_numpy()
    v = df["volume"].astype(float).replace(0, np.nan)
    vrel = (v / v.rolling(480, min_periods=48).median()).to_numpy()
    cuerpo = np.abs(c - o) / a
    r24 = np.sign(cs.diff(24).to_numpy())
    hi, lo = pd.Series(h).rolling(120).max().to_numpy(), pd.Series(l).rolling(120).min().to_numpy()
    pos = (c - lo) / (hi - lo)
    otros = R1.reindex(idx).drop(columns=[m], errors="ignore")
    o4 = np.sign(otros.rolling(4, min_periods=1).sum().mean(axis=1).to_numpy())
    btc = np.sign(R1["Bitcoin (BTC)"].reindex(idx).rolling(4, min_periods=1).sum().to_numpy()) \
        if "Bitcoin (BTC)" in R1 and m != "Bitcoin (BTC)" else np.zeros(len(c))
    hora, dow = idx.hour, idx.dayofweek
    # cada filtro: (nombre, array, depende_de_direccion)
    F = [(f"hora {a_}-{a_ + 3}", (hora >= a_) & (hora < a_ + 4), False) for a_ in range(0, 24, 4)]
    F += [(f"día {n}", dow == k, False) for k, n in enumerate(("lun", "mar", "mié", "jue", "vie"))]
    F += [("vol alta", vol_alto, False), ("vol baja", ~vol_alto, False),
          ("volumen alto", np.nan_to_num(vrel) > 1.3, False), ("volumen bajo", np.nan_to_num(vrel) < 0.8, False),
          ("vela grande", cuerpo > 1.0, False), ("vela pequeña", cuerpo < 0.4, False),
          ("rango 5d arriba", np.nan_to_num(pos) > 0.8, False), ("rango 5d abajo", np.nan_to_num(pos) < 0.2, False)]
    F += [("a favor EMA200", np.sign(c - ema200), True), ("a favor EMA50", pend50, True),
          ("a favor tendencia diaria", np.nan_to_num(tend_d), True), ("a favor 24h", r24, True),
          ("a favor otros mercados", o4, True), ("a favor Bitcoin", btc, True)]
    F += [("contra EMA200", -np.sign(c - ema200), True), ("contra 24h", -r24, True),
          ("contra otros mercados", -o4, True), ("contra tendencia diaria", -np.nan_to_num(tend_d), True)]
    return F


def eventos(M):
    R1 = pd.DataFrame({m: M[m]["df"]["close"].astype(float).pct_change() for m in M})
    E = []
    for m, x in M.items():
        df = x["df"]
        h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
        a = np.asarray(x["a"], float)
        t = df.index
        F = filtros(df, a, R1, m)
        for base, ent in eb.senales(df, a).items():
            for sal, (tp, H) in SALIDAS.items():
                filas, libre = [], -1
                for i, d, stop in ent:
                    if i <= libre or not a[i] > 0:
                        continue
                    r, fin = eb.operar(h, l, c, a, i, d, stop, x["sp"], H=H, tp=tp or 99.0)
                    if r is None:
                        continue
                    r_inv, _ = eb.operar(h, l, c, a, i, -d, c[i] + d * abs(c[i] - stop), x["sp"], H=H, tp=tp or 99.0)
                    fil = np.array([(f[1][i] * d > 0) if dep else bool(f[1][i]) for f in F for dep in [f[2]]])
                    filas.append((eb.tramo(t[i]), r, r_inv if r_inv is not None else 0.0, fil))
                    libre = fin
                if len(filas) < 60:
                    continue
                E.append(dict(m=m, base=base, sal=sal, tr=np.array([f[0] for f in filas]),
                              R=np.array([f[1] for f in filas]), Rinv=np.array([f[2] for f in filas]),
                              F=np.stack([f[3] for f in filas]), nombres=[f[0] for f in F]))
    return E


def buscar(E, Rkey="R"):
    """Todas las reglas de hasta 3 filtros. Devuelve lista de dict con medias por tramo."""
    out, total = [], 0
    for e in E:
        F, R, tr = e["F"].astype(float), e[Rkey], e["tr"]
        nf = F.shape[1]
        T = [(tr == k).astype(float) for k in range(3)]
        combos = [()] + [(i,) for i in range(nf)] + list(itertools.combinations(range(nf), 2))
        for cmb in combos:
            base = np.ones(len(R)) if not cmb else F[:, list(cmb)].prod(axis=1)
            # tercer filtro vectorizado (incluye "ninguno")
            M3 = np.c_[base, base[:, None] * F] if len(cmb) == 2 else base[:, None]
            total += M3.shape[1]
            n = [T[k] @ M3 for k in range(3)]
            s = [(T[k] * R) @ M3 for k in range(3)]
            s2 = (T[0] * R * R) @ M3
            for j in range(M3.shape[1]):
                if len(cmb) == 2 and j > 0 and j - 1 <= cmb[1]:      # sin repetir ni permutar filtros
                    continue
                if n[0][j] < 40:
                    continue
                m0 = s[0][j] / n[0][j]
                sd = np.sqrt(max(s2[j] / n[0][j] - m0 * m0, 1e-9))
                tt = m0 / sd * np.sqrt(n[0][j])
                if m0 > 0.15 and tt > 2.5:
                    nombre = " & ".join(e["nombres"][i] for i in cmb + ((j - 1,) if len(cmb) == 2 and j > 0 else ()))
                    out.append(dict(m=e["m"], base=e["base"], sal=e["sal"], filtros=nombre or "(sin filtro)",
                                    n0=n[0][j], m0=m0, t0=tt, n1=n[1][j], m1=s[1][j] / max(n[1][j], 1),
                                    n2=n[2][j], m2=s[2][j] / max(n[2][j], 1)))
    return out, total


def main():
    t0 = time.time()
    M = {}
    for m in eb.MERC:
        x = ec.cargar(m)
        if x is not None:
            M[m] = x
    E = eventos(M)
    print(f"{len(E)} grupos de eventos (mercado x evento x salida) en {time.time() - t0:.0f}s", flush=True)
    for clave, titulo in (("R", "REGLAS REALES"), ("Rinv", "CONTROL DEL AZAR (misma regla, dirección al revés)")):
        C, total = buscar(E, clave)
        C = pd.DataFrame(C)
        print(f"\n=== {titulo} ===")
        print(f"  combinaciones probadas: {total:,}".replace(",", "."))
        if C.empty:
            print("  ninguna candidata")
            continue
        print(f"  1) candidatas en 2025 (media > +0,15R y t > 2,5): {len(C):,}".replace(",", "."))
        V = C[(C.n1 >= 15) & (C.m1 > 0)]
        print(f"  2) validadas en 2026-1 (siguen ganando): {len(V):,} ({100 * len(V) / len(C):.0f} %)".replace(",", "."))
        X = V[V.n2 >= 10]
        if len(X):
            print(f"  3) examen final 2026-2: ganan {(X.m2 > 0).mean():.0%} de {len(X)} · media {X.m2.mean():+.3f}R "
                  f"(ponderada por casos {np.average(X.m2, weights=X.n2):+.3f}R)")
        if clave == "R" and len(X):
            print("\n  LAS MEJORES (ordenadas por 2025 + 2026-1, y su examen 2026-2):")
            X = X.assign(score=X.m0 * np.sqrt(X.n0) + X.m1 * np.sqrt(X.n1)).sort_values("score", ascending=False)
            for _, f in X.head(40).iterrows():
                print(f"   {'✅' if f.m2 > 0 else '❌'} {f.m:22s} {f.base:32s} {f.sal:30s} {f.filtros:50s} "
                      f"2025 {f.m0:+.2f}R n{f.n0:.0f} · 2026-1 {f.m1:+.2f}R n{f.n1:.0f} · 2026-2 {f.m2:+.2f}R n{f.n2:.0f}")
            print("\n  POR FAMILIA (validadas, examen 2026-2):")
            for k in ("m", "base", "sal"):
                g = X.groupby(k).apply(lambda d: pd.Series({"reglas": len(d), "ganan": (d.m2 > 0).mean(),
                                                            "media": d.m2.mean()}))
                print(g.sort_values("media", ascending=False).to_string())
    print(f"\nTiempo total {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
