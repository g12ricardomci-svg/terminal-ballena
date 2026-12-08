# -*- coding: utf-8 -*-
"""
BUSQUEDA GRANDE CON EXAMEN EN 2026 (datos de este ano que ninguna regla vio).
- Aprende SOLO con datos hasta el 31-12-2025 (entreno).
- Examen: 2026 primera mitad (ene-jun) y 2026 segunda mitad (jul-hoy). Una regla buena gana en las dos.
- Reglas: casilla sola, pares y TRIOS de casillas de acuerdo, x filtros (hora en bloques de 2 h, sesiones,
  dia de la semana, volatilidad, a favor de la tendencia 1D) x plazo x TP/SL. Cada regla puede ir al reves.
- Ademas examina en 2026, sin elegir nada, la regla ⭐ que salio en la busqueda anterior.
"""
import itertools
import sys

import numpy as np
import pandas as pd

import estudio_busqueda as eb
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

INI_2026 = pd.Timestamp("2026-01-01", tz="UTC")
MITAD_2026 = pd.Timestamp("2026-07-01", tz="UTC")
EMB = 24
SUPERIOR = {"1h": ("1wk", "1d", "4h"), "4h": ("1mo", "1wk", "1d")}
NMIN = {"1h": (150, 25, 25), "4h": (60, 12, 12)}
ESTRELLA = [("Lectura (score) + Reversión (▲ vs ▼)", "hora 20-23 UTC", 16, 2.0, 1.0),
            ("Tendencia general (1D) + Reversión (▲ vs ▼)", "hora 20-23 UTC", 16, 2.0, 1.0)]


def superior(yf_t, ex, regla):
    if regla == "1mo":
        d = et.superior(yf_t, ex, "1d", None)
        return None if d is None else et._rs(d, "MS")
    return et.superior(yf_t, ex, regla, None)


def datos(yf_t, ex, tf):
    h1 = et.datos(yf_t, ex, "1h")
    if h1 is None:
        return None
    return h1 if tf == "1h" else et._rs(h1, "4h")


def tramos(idx, H):
    n = len(idx)
    a = int(idx.searchsorted(INI_2026))
    b = int(idx.searchsorted(MITAD_2026))
    return (300, a - EMB), (a, b - H), (b, n - H)


def filtros(df, a, t1d):
    hora, dia = df.index.hour.to_numpy(), df.index.dayofweek.to_numpy()
    med = pd.Series(a, df.index).rolling(200).median().to_numpy()
    f = {"siempre": None, "vol alta": a >= med, "vol baja": a < med, "a favor 1D": "1D",
         "hora 20-23 UTC": (hora >= 20)}
    for h0 in range(0, 24, 2):
        f[f"hora {h0:02d}-{h0 + 1:02d} UTC"] = (hora >= h0) & (hora < h0 + 2)
    f["Asia 00-06"] = hora < 7
    f["Londres 07-12"] = (hora >= 7) & (hora < 13)
    f["Nueva York 13-19"] = (hora >= 13) & (hora < 20)
    for k, nd in enumerate(("lunes", "martes", "miércoles", "jueves", "viernes")):
        f[nd] = dia == k
    return f


def bases(cas):
    cols = list(cas.columns)
    S = {k: cas[k].to_numpy(float) for k in cols}
    out = dict(S)
    for x, y in itertools.combinations(cols, 2):
        out[f"{x} + {y}"] = np.where(S[x] == S[y], S[x], 0)
    for x, y, z in itertools.combinations(cols, 3):
        out[f"{x} + {y} + {z}"] = np.where((S[x] == S[y]) & (S[y] == S[z]), S[x], 0)
    return out, S["Tendencia general (1D)"]


def aplicar(s0, f, t1d):
    if f is None:
        return s0
    if isinstance(f, str):
        return np.where(s0 == t1d, s0, 0)
    return np.where(f, s0, 0)


def buscar(df, cas, a, sp, tf, planes):
    B, t1d = bases(cas)
    F = filtros(df, a, t1d)
    filas = []
    for H, tp, sl in planes:
        tr = tramos(df.index, H)
        if tr[1][1] - tr[1][0] < 50 or tr[2][1] - tr[2][0] < 50:
            continue
        R, mov = eb.resultados(df, a, H, tp, sl, sp)
        for nb, s0 in B.items():
            if not s0.any():
                continue
            for nf, f in F.items():
                s = aplicar(s0, f, t1d)
                e = eb.medir(s, R, mov, tr[0])
                if e[0] < NMIN[tf][0]:
                    continue
                lado = 1
                if e[2] < 0:
                    s, lado = -s, -1
                    e = eb.medir(s, R, mov, tr[0])
                filas.append(((nb, nf, H, tp, sl, lado), e, eb.medir(s, R, mov, tr[1]), eb.medir(s, R, mov, tr[2])))
    return filas


def estrella(df, cas, a, sp):
    B, t1d = bases(cas)
    F = filtros(df, a, t1d)
    out = []
    for nb, nf, H, tp, sl in ESTRELLA:
        R, mov = eb.resultados(df, a, H, tp, sl, sp)
        s = aplicar(B[nb], F[nf], t1d)
        tr = tramos(df.index, H)
        out.append((nb, eb.medir(s, R, mov, tr[0]), eb.medir(s, R, mov, tr[1]), eb.medir(s, R, mov, tr[2])))
    return out


def nombre(k):
    nb, nf, H, tp, sl, lado = k
    return f"{'AL REVÉS: ' if lado < 0 else ''}{nb} | {nf} | {H} velas | TP {tp} / SL {sl}"


def fmt(x):
    return f"{x[1]:.0f}% {x[2]:+.2f}R (n{x[0]})" if x[0] else "sin casos"


def main():
    tfs = sys.argv[1:] or ["1h", "4h"]
    for tf in tfs:
        planes = [(H, tp, sl) for H in ((4, 8, 16) if tf == "1h" else (3, 6, 12))
                  for tp, sl in ((1.0, 1.0), (1.5, 1.0), (2.0, 1.0), (1.0, 1.5))]
        print(f"\n{'=' * 110}\nTEMPORALIDAD {tf} · aprende hasta 2025 · examen 2026 (ene-jun | jul-hoy)\n{'=' * 110}", flush=True)
        todas, est_tot, resumen = {}, {}, []
        for mercado, (yf_t, ex, _v, sp) in CANDIDATOS.items():
            try:
                df = datos(yf_t, ex, tf)
                if df is None or df.index[0] > pd.Timestamp("2025-06-01", tz="UTC"):
                    print(f"{mercado}: no hay datos de 2025 para aprender", flush=True)
                    continue
                sup = [superior(yf_t, ex, r) for r in SUPERIOR[tf]]
                if any(s is None or len(s) < 30 for s in sup):
                    print(f"{mercado}: sin TF mayor", flush=True)
                    continue
                cas, _f, a = et.casillas(df, sup)
                H0 = 16 if tf == "1h" else 6
                R0, _m0 = eb.resultados(df, a, H0, 2.0, 1.0, sp)
                tr0 = tramos(df.index, H0)
                ref = [f"{np.nanmean(R0[d][x0:x1]):+.3f}" for x0, x1 in tr0 for d in (1, -1)]
                print(f"   (referencia {mercado}: comprar siempre / vender siempre, TP2/SL1 → hasta 2025 {ref[0]}/{ref[1]} · "
                      f"2026-1 {ref[2]}/{ref[3]} · 2026-2 {ref[4]}/{ref[5]})", flush=True)
                if tf == "1h":
                    for nb, e, v, p in estrella(df, cas, a, sp):
                        est_tot.setdefault(nb, []).append((mercado, e, v, p))
                filas = buscar(df, cas, a, sp, tf, planes)
            except Exception as e:
                print(f"{mercado}: error {e}", flush=True)
                continue
            for k, e, v, p in filas:
                todas.setdefault(k, {})[mercado] = (e[2], e[0], v[1], v[2], p[1], p[2])
            n0, n1 = NMIN[tf][1], NMIN[tf][2]
            # elegir SOLO con el entreno (t de entreno), sin mirar 2026
            ordenadas = sorted(filas, key=lambda f: -f[1][2] * np.sqrt(f[1][0]))
            top = [f for f in ordenadas if f[2][0] >= n0 and f[3][0] >= n1][:20]
            g1 = sum(f[2][2] > 0 for f in top)
            g2 = sum(f[3][2] > 0 for f in top)
            ambas = sum(f[2][2] > 0 and f[3][2] > 0 for f in top)
            resumen.append((mercado, len(filas), g1, g2, ambas, len(top),
                            np.mean([f[2][2] for f in top]) if top else np.nan, np.mean([f[3][2] for f in top]) if top else np.nan))
            print(f"\n── {mercado} [{tf}] {len(filas)} reglas · 20 mejores del entreno → ganan 2026-1: {g1} · 2026-2: {g2} · las dos: {ambas}", flush=True)
            for k, e, v, p in top[:5]:
                print(f"   {nombre(k)}\n      hasta 2025 {fmt(e)} · 2026 ene-jun {fmt(v)} · 2026 jul-hoy {fmt(p)}", flush=True)

        if est_tot:
            print(f"\n{'*' * 110}\n⭐ LA REGLA DE LA BÚSQUEDA ANTERIOR, EXAMINADA EN 2026 SIN TOCAR NADA (TP 2 / SL 1, 16 velas, 20-23 UTC)\n{'*' * 110}")
            for nb, filas_m in est_tot.items():
                print(f"  {nb}")
                r1, r2, n1, n2 = [], [], 0, 0
                for mercado, e, v, p in filas_m:
                    print(f"     {mercado:22s} hasta 2025 {fmt(e):22s} · 2026 ene-jun {fmt(v):22s} · 2026 jul-hoy {fmt(p)}")
                    if v[0]:
                        r1 += [v[2]] * v[0]
                        n1 += v[0]
                    if p[0]:
                        r2 += [p[2]] * p[0]
                        n2 += p[0]
                print(f"     TOTAL 2026 ene-jun: {np.mean(r1) if r1 else np.nan:+.3f}R (n{n1}) · jul-hoy: {np.mean(r2) if r2 else np.nan:+.3f}R (n{n2})")

        print(f"\n{'#' * 110}\nREGLAS ELEGIDAS EN VARIOS MERCADOS A LA VEZ (solo con datos hasta 2025) [{tf}]\n{'#' * 110}")
        glob = []
        for k, dm in todas.items():
            if len(dm) < 6:
                continue
            x = np.array(list(dm.values()), float)
            e, ne = x[:, 0], x[:, 1]
            if np.mean(e) <= 0 or np.mean(e > 0) < .75:
                continue
            v, p, hv, hp = x[:, 3], x[:, 5], np.nanmean(x[:, 2]), np.nanmean(x[:, 4])
            glob.append((k, len(dm), np.mean(e) * np.sqrt(ne.sum()), np.mean(e), np.nanmean(v), np.nanmean(p),
                         int(np.nansum(v > 0)), int(np.nansum(p > 0)), hv, hp))
        glob.sort(key=lambda g: -g[2])
        print(f"  {len(glob)} reglas ganan hasta 2025 en ≥75 % de sus mercados (≥6 mercados)")
        for k, nm, _t, e, v, p, gv, gp, hv, hp in glob[:30]:
            print(f"  {nombre(k)}\n     {nm} merc. · hasta 2025 {e:+.3f}R · 2026 ene-jun {hv:.0f}% {v:+.3f}R ({gv}/{nm}) · 2026 jul-hoy {hp:.0f}% {p:+.3f}R ({gp}/{nm})")
        if glob:
            t = glob[:30]
            print(f"\n  → De las {len(t)} mejores: ganan en 2026 ene-jun {sum(g[4] > 0 for g in t)}, jul-hoy {sum(g[5] > 0 for g in t)},"
                  f" en las dos {sum(g[4] > 0 and g[5] > 0 for g in t)}")

        print("\nRESUMEN POR MERCADO (20 mejores del entreno, examen 2026)")
        for m, nr, g1, g2, amb, nt, r1, r2 in resumen:
            print(f"  {m:22s} {nr:8d} reglas · ganan ene-jun {g1}/{nt} ({r1:+.3f}R) · jul-hoy {g2}/{nt} ({r2:+.3f}R) · las dos {amb}/{nt}")


if __name__ == "__main__":
    main()
