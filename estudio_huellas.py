# -*- coding: utf-8 -*-
"""
HUELLAS INSTITUCIONALES (liquidez, IPDA/ICT, FVG, VWAP, rangos de market makers, desplazamiento) medidas de verdad.
Se suman a las casillas de la tabla y entran en la misma busqueda: aprende hasta 2025, examen 2026 (ene-jun | jul-hoy).
"""
import itertools
import sys

import numpy as np
import pandas as pd

import estudio_busqueda as eb
import estudio_busqueda2 as b2
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

HUELLAS = ["Barrido máx/mín de AYER", "Judas: barrido rango Asia (07-12 UTC)", "FVG respetado", "VWAP diario (lado)",
           "VWAP estirado ±2 (vuelve)", "Rango comprimido → ruptura", "Rango comprimido → rebote en extremo",
           "Vela de desplazamiento (>1,5 ATR)"]


def _por_dia(df, col, fun):
    dia = df.index.floor("D")
    return df[col].groupby(dia).transform(fun), dia


def huellas(df, a):
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    n = len(c)
    idx = df.index
    dia = idx.floor("D")
    d = df.groupby(dia).agg(hi=("high", "max"), lo=("low", "min"))
    pdh = pd.Series(d["hi"].shift(1).reindex(dia).to_numpy(), idx)
    pdl = pd.Series(d["lo"].shift(1).reindex(dia).to_numpy(), idx)
    s_ayer = np.where((l < pdl) & (c > pdl), 1, np.where((h > pdh) & (c < pdh), -1, 0))
    s_ayer = pd.Series(s_ayer, idx).replace(0, np.nan).ffill(limit=2).fillna(0).to_numpy()

    hora = idx.hour
    asia = df[hora < 7].groupby(dia[hora < 7]).agg(hi=("high", "max"), lo=("low", "min"))
    ah = asia["hi"].reindex(dia).to_numpy()
    al = asia["lo"].reindex(dia).to_numpy()
    lon = (hora >= 7) & (hora < 13)
    judas = np.where(lon & (l < al) & (c > al), 1, np.where(lon & (h > ah) & (c < ah), -1, 0))

    fvg = np.zeros(n)
    alc = baj = None  # (abajo, arriba, edad)
    for t in range(2, n):
        if l[t] > h[t - 2]:
            alc = [h[t - 2], l[t], 0]
        if h[t] < l[t - 2]:
            baj = [h[t], l[t - 2], 0]
        if alc is not None:
            alc[2] += 1
            if c[t] < alc[0] or alc[2] > 30:
                alc = None
            elif alc[2] > 1 and l[t] <= alc[1] and c[t] > alc[0] and c[t] > o[t]:
                fvg[t] = 1
                alc = None
        if baj is not None:
            baj[2] += 1
            if c[t] > baj[1] or baj[2] > 30:
                baj = None
            elif baj[2] > 1 and h[t] >= baj[0] and c[t] < baj[1] and c[t] < o[t]:
                fvg[t] = -1
                baj = None

    tip = (df["high"] + df["low"] + df["close"]) / 3
    vol = df["volume"].where(df["volume"] > 0, 1.0)
    vw = (tip * vol).groupby(dia).cumsum() / vol.groupby(dia).cumsum()
    dev = df["close"] - vw
    zd = (dev / dev.rolling(100).std()).fillna(0).to_numpy()
    vw_lado = np.sign(dev).to_numpy()
    vw_est = np.where(zd >= 2, -1, np.where(zd <= -2, 1, 0))

    cs = df["close"]
    ancho = (cs.rolling(20).std() / cs.rolling(20).mean())
    comp = (ancho.rolling(100).rank(pct=True) < .2).shift(1).fillna(False).to_numpy(bool)
    h20 = df["high"].rolling(20).max().shift(1).to_numpy()
    l20 = df["low"].rolling(20).min().shift(1).to_numpy()
    ruptura = np.where(comp & (c > h20), 1, np.where(comp & (c < l20), -1, 0))
    pos = (c - l20) / np.where(h20 - l20 > 0, h20 - l20, np.nan)
    rebote = np.where(comp & (pos <= .15), 1, np.where(comp & (pos >= .85) & (pos <= 1), -1, 0))

    desp = np.where(np.abs(c - o) >= 1.5 * a, np.sign(c - o), 0)
    M = [s_ayer, judas, fvg, vw_lado, vw_est, ruptura, rebote, desp]
    return pd.DataFrame({k: np.nan_to_num(v.astype(float)) for k, v in zip(HUELLAS, M)}, index=idx)


def bases_pares(cas):
    """Huellas solas, huellas x casillas, y huellas x huellas (pares)."""
    cols = list(cas.columns)
    S = {k: cas[k].to_numpy(float) for k in cols}
    out = {k: S[k] for k in HUELLAS}
    for x, y in itertools.combinations(cols, 2):
        if x in HUELLAS or y in HUELLAS:
            out[f"{x} + {y}"] = np.where(S[x] == S[y], S[x], 0)
    return out, S["Tendencia general (1D)"]


def main():
    tfs = sys.argv[1:] or ["1h", "4h"]
    b2.bases = bases_pares
    for tf in tfs:
        if tf == "15m":
            planes = [(H, tp, sl) for H in (4, 8, 16) for tp, sl in ((1.0, 1.0), (1.5, 1.0), (2.0, 1.0), (1.0, 1.5))]
        else:
            planes = [(H, tp, sl) for H in ((4, 8, 16) if tf == "1h" else (3, 6, 12))
                      for tp, sl in ((1.0, 1.0), (1.5, 1.0), (2.0, 1.0), (1.0, 1.5))]
        b2.NMIN.setdefault("15m", (150, 25, 25))
        print(f"\n{'=' * 110}\nHUELLAS INSTITUCIONALES · {tf} · aprende hasta 2025 · examen 2026\n{'=' * 110}", flush=True)
        todas, resumen, solas = {}, [], {}
        for mercado, (yf_t, ex, _v, sp) in CANDIDATOS.items():
            try:
                if tf == "15m":
                    df = et.datos(yf_t, ex, "15m")
                    sup = [et.superior(yf_t, ex, r, None) for r in et.SUPERIOR["15m"]]
                else:
                    df = b2.datos(yf_t, ex, tf)
                    sup = [b2.superior(yf_t, ex, r) for r in b2.SUPERIOR[tf]]
                if df is None or df.index[0] > pd.Timestamp("2025-06-01", tz="UTC"):
                    print(f"{mercado}: no hay datos de 2025 para aprender", flush=True)
                    continue
                if any(s is None or len(s) < 30 for s in sup):
                    continue
                cas, _f, a = et.casillas(df, sup)
                cas = pd.concat([cas, huellas(df, a)], axis=1)
                # cada huella sola, sin elegir nada (16 velas TP2/SL1 y 8 velas TP1/SL1)
                for H, tp, sl in ((8, 1.0, 1.0), (16, 2.0, 1.0)):
                    R, mov = eb.resultados(df, a, H, tp, sl, sp)
                    tr = b2.tramos(df.index, H)
                    for k in HUELLAS:
                        s = cas[k].to_numpy(float)
                        solas.setdefault((k, H, tp, sl), []).append([eb.medir(s, R, mov, x) for x in tr])
                filas = b2.buscar(df, cas, a, sp, tf, planes)
            except Exception as e:
                print(f"{mercado}: error {e}", flush=True)
                continue
            for k, e, v, p in filas:
                todas.setdefault(k, {})[mercado] = (e[2], e[0], v[1], v[2], p[1], p[2])
            ordenadas = sorted(filas, key=lambda f: -f[1][2] * np.sqrt(f[1][0]))
            top = [f for f in ordenadas if f[2][0] >= b2.NMIN[tf][1] and f[3][0] >= b2.NMIN[tf][2]][:20]
            g1, g2 = sum(f[2][2] > 0 for f in top), sum(f[3][2] > 0 for f in top)
            amb = sum(f[2][2] > 0 and f[3][2] > 0 for f in top)
            resumen.append((mercado, len(filas), g1, g2, amb, len(top)))
            print(f"\n── {mercado} [{tf}] {len(filas)} reglas · 20 mejores del entreno → ganan 2026-1: {g1} · 2026-2: {g2} · las dos: {amb}", flush=True)
            for k, e, v, p in top[:5]:
                print(f"   {b2.nombre(k)}\n      hasta 2025 {b2.fmt(e)} · 2026 ene-jun {b2.fmt(v)} · 2026 jul-hoy {b2.fmt(p)}", flush=True)

        print(f"\n{'*' * 110}\nCADA HUELLA SOLA (todos los mercados juntos, sin elegir nada)\n{'*' * 110}")
        for (k, H, tp, sl), lst in solas.items():
            tot = []
            for parte in range(3):
                n = sum(x[parte][0] for x in lst)
                r = sum(x[parte][0] * np.nan_to_num(x[parte][2]) for x in lst) / max(n, 1)
                hh = sum(x[parte][0] * np.nan_to_num(x[parte][1]) for x in lst) / max(n, 1)
                tot.append(f"{hh:.0f}% {r:+.3f}R (n{n})")
            print(f"  {k:40s} {H:2d} velas TP{tp}/SL{sl} → hasta 2025 {tot[0]} · 2026-1 {tot[1]} · 2026-2 {tot[2]}")

        print(f"\n{'#' * 110}\nREGLAS CON HUELLAS QUE GANAN EN VARIOS MERCADOS (elegidas solo hasta 2025) [{tf}]\n{'#' * 110}")
        glob = []
        for k, dm in todas.items():
            if len(dm) < 6:
                continue
            x = np.array(list(dm.values()), float)
            e, ne = x[:, 0], x[:, 1]
            if np.mean(e) <= 0 or np.mean(e > 0) < .75:
                continue
            v, p = x[:, 3], x[:, 5]
            glob.append((k, len(dm), np.mean(e) * np.sqrt(ne.sum()), np.mean(e), np.nanmean(v), np.nanmean(p),
                         int(np.nansum(v > 0)), int(np.nansum(p > 0)), np.nanmean(x[:, 2]), np.nanmean(x[:, 4])))
        glob.sort(key=lambda g: -g[2])
        print(f"  {len(glob)} reglas")
        for k, nm, _t, e, v, p, gv, gp, hv, hp in glob[:30]:
            print(f"  {b2.nombre(k)}\n     {nm} merc. · hasta 2025 {e:+.3f}R · 2026 ene-jun {hv:.0f}% {v:+.3f}R ({gv}/{nm}) · 2026 jul-hoy {hp:.0f}% {p:+.3f}R ({gp}/{nm})")
        if glob:
            t = glob[:30]
            print(f"\n  → De las {len(t)} mejores: ganan 2026 ene-jun {sum(g[4] > 0 for g in t)}, jul-hoy {sum(g[5] > 0 for g in t)},"
                  f" en las dos {sum(g[4] > 0 and g[5] > 0 for g in t)}")
        print("\nRESUMEN POR MERCADO")
        for m, nr, g1, g2, amb, nt in resumen:
            print(f"  {m:22s} {nr:7d} reglas · ganan ene-jun {g1}/{nt} · jul-hoy {g2}/{nt} · las dos {amb}/{nt}")


if __name__ == "__main__":
    main()
