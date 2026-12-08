# -*- coding: utf-8 -*-
"""
BUSQUEDA DE MILES DE REGLAS PARA SUBIR EL % DE ACIERTO (sin enganarnos).
Reglas = casilla sola o 2 casillas de acuerdo, x filtro (hora UTC, volatilidad, tendencia 1D a favor),
x plazo (4/8/16 velas) x TP/SL en ATR. Cada regla puede usarse al reves si asi gana.
Datos en 3 partes con separacion: ENTRENO (50 %) elige, VALIDACION (25 %) confirma, PRUEBA (25 %) es el examen final
que ninguna regla vio. Si las elegidas ganan en la PRUEBA, hay algo real; si quedan ~mitad y mitad, era suerte.
"""
import itertools
import sys

import numpy as np
import pandas as pd

import estudio_tabla as et
from estudio_mercados import CANDIDATOS

PLAZOS = (4, 8, 16)
TPSL = ((1.0, 1.0), (1.5, 1.0), (2.0, 1.0), (1.0, 1.5))
EMB = 24
NMIN = (120, 40, 30)


def resultados(df, a, H, tp, sl, sp):
    """R por vela para compra y venta (stop primero si toca ambos en la misma vela)."""
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    n = len(c)
    out = {}
    for d in (1, -1):
        r = np.full(n, np.nan)
        hecho = np.zeros(n, bool)
        for k in range(1, H + 1):
            hk, lk = np.full(n, np.nan), np.full(n, np.nan)
            hk[:n - k], lk[:n - k] = h[k:], l[k:]
            stop = (lk <= c - sl * a) if d > 0 else (hk >= c + sl * a)
            meta = (hk >= c + tp * a) if d > 0 else (lk <= c - tp * a)
            m = ~hecho & stop
            r[m] = -sl
            hecho |= m
            m = ~hecho & meta
            r[m] = tp
            hecho |= m
        cf = np.full(n, np.nan)
        cf[:n - H] = c[H:]
        m = ~hecho
        r[m] = d * (cf[m] - c[m]) / a[m]
        r = r - sp / a
        r[n - H:] = np.nan
        out[d] = r
    mov = np.full(n, np.nan)
    mov[:n - H] = np.sign(c[H:] - c[:n - H])
    return out, mov


def partes(n, H):
    ini = 300
    u = n - H - ini
    a, b = ini + int(u * .5), ini + int(u * .75)
    return (ini, a), (a + EMB, b), (b + EMB, n - H)


def medir(s, R, mov, tramo):
    x0, x1 = tramo
    ss = s[x0:x1]
    m = (ss != 0) & ~np.isnan(R[1][x0:x1])
    if m.sum() == 0:
        return 0, np.nan, np.nan
    r = np.where(ss[m] > 0, R[1][x0:x1][m], R[-1][x0:x1][m])
    mv = mov[x0:x1][m]
    ok = mv != 0
    return int(m.sum()), 100 * np.mean(mv[ok] == ss[m][ok]) if ok.any() else np.nan, float(np.mean(r))


def reglas(cas, df, a):
    """Senales base (casilla o par de acuerdo) y filtros."""
    cols = list(cas.columns)
    S = {k: cas[k].to_numpy(float) for k in cols}
    base = dict(S)
    for x, y in itertools.combinations(cols, 2):
        base[f"{x} + {y}"] = np.where(S[x] == S[y], S[x], 0)
    hora = df.index.hour.to_numpy()
    med = pd.Series(a, df.index).rolling(200).median().to_numpy()
    t1d = S["Tendencia general (1D)"]
    filtros = {"siempre": None, "vol alta": a >= med, "vol baja": a < med}
    for h0 in range(0, 24, 4):
        filtros[f"hora {h0:02d}-{h0 + 3:02d} UTC"] = (hora >= h0) & (hora < h0 + 4)
    filtros["a favor 1D"] = "1D"
    return base, filtros, t1d


def buscar(df, cas, a, sp):
    base, filtros, t1d = reglas(cas, df, a)
    filas = []
    n = len(df)
    for H in PLAZOS:
        tr = partes(n, H)
        for tp, sl in TPSL:
            R, mov = resultados(df, a, H, tp, sl, sp)
            for nb, s0 in base.items():
                for nf, f in filtros.items():
                    s = s0 if f is None else np.where(s0 == t1d, s0, 0) if isinstance(f, str) else np.where(f, s0, 0)
                    e = medir(s, R, mov, tr[0])
                    if e[0] < NMIN[0]:
                        continue
                    lado = 1
                    if e[2] < 0:  # al reves
                        s, lado = -s, -1
                        e = medir(s, R, mov, tr[0])
                    v, p = medir(s, R, mov, tr[1]), medir(s, R, mov, tr[2])
                    filas.append(((nb, nf, H, tp, sl, lado), e, v, p))
    return filas


def nombre(k):
    nb, nf, H, tp, sl, lado = k
    return f"{'AL REVÉS: ' if lado < 0 else ''}{nb} | {nf} | {H} velas | TP {tp} / SL {sl}"


def main():
    tfs = sys.argv[1:] or ["15m", "1h"]
    for tf in tfs:
        print(f"\n{'=' * 110}\nTEMPORALIDAD {tf}\n{'=' * 110}")
        todas = {}
        resumen = []
        for mercado, (yf_t, ex, _v, sp) in CANDIDATOS.items():
            try:
                df = et.datos(yf_t, ex, tf)
                if df is None or len(df) < 1500:
                    print(f"{mercado}: pocos datos")
                    continue
                sup = [et.superior(yf_t, ex, r, df) for r in et.SUPERIOR[tf]]
                if any(s is None or len(s) < 60 for s in sup):
                    continue
                cas, _f, a = et.casillas(df, sup)
                filas = buscar(df, cas, a, sp)
            except Exception as e:
                print(f"{mercado}: error {e}")
                continue
            for k, e, v, p in filas:
                todas.setdefault(k, {})[mercado] = (e, v, p)
            # por mercado: pasan entreno y validacion
            pas = [f for f in filas if f[1][2] > 0 and f[2][0] >= NMIN[1] and f[2][2] > 0 and f[3][0] >= NMIN[2]]
            pas.sort(key=lambda f: -min(f[1][2], f[2][2]))
            top = pas[:20]
            gan = sum(f[3][2] > 0 for f in top)
            rp = np.mean([f[3][2] for f in top]) if top else np.nan
            resumen.append((mercado, len(filas), len(pas), gan, len(top), rp))
            print(f"\n── {mercado} [{tf}]: {len(filas)} reglas probadas · {len(pas)} pasan entreno+validación · "
                  f"de las 20 mejores, {gan} ganan en la PRUEBA final (R medio {rp:+.3f})")
            for k, e, v, p in top[:6]:
                print(f"   {nombre(k)}\n      entreno {e[1]:.0f}% {e[2]:+.2f}R (n{e[0]}) · valid. {v[1]:.0f}% {v[2]:+.2f}R (n{v[0]})"
                      f" · PRUEBA {p[1]:.0f}% {p[2]:+.2f}R (n{p[0]})")
        # reglas que sirven en MUCHOS mercados (las mas creibles)
        print(f"\n{'#' * 110}\nREGLAS QUE GANAN EN VARIOS MERCADOS A LA VEZ [{tf}] (elegidas solo con entreno+validación)\n{'#' * 110}")
        glob = []
        for k, dm in todas.items():
            if len(dm) < 6:
                continue
            e = np.array([x[0][2] for x in dm.values()])
            v = np.array([x[1][2] for x in dm.values()], float)
            p = np.array([x[2][2] for x in dm.values()], float)
            he = np.nanmean([x[0][1] for x in dm.values()])
            hp = np.nanmean([x[2][1] for x in dm.values()])
            if np.nanmean(e) > 0 and np.nanmean(v) > 0 and np.nansum(e > 0) >= .7 * len(dm) and np.nansum(v > 0) >= .6 * len(dm):
                glob.append((k, len(dm), np.nanmean(e), np.nanmean(v), np.nanmean(p), int(np.nansum(p > 0)), he, hp))
        glob.sort(key=lambda g: -min(g[2], g[3]))
        print(f"  {len(glob)} reglas pasan en ≥70 % de los mercados (entreno) y ≥60 % (validación)")
        for k, nm, e, v, p, gp, he, hp in glob[:25]:
            print(f"  {nombre(k)}\n     {nm} mercados · entreno {he:.0f}% {e:+.3f}R · valid. {v:+.3f}R · PRUEBA {hp:.0f}% {p:+.3f}R, gana en {gp}/{nm}")
        if glob:
            pp = [g[4] for g in glob[:25]]
            print(f"\n  → De las {len(pp)} mejores globales, {sum(x > 0 for x in pp)} siguen ganando en la PRUEBA (R medio {np.mean(pp):+.3f})")
        print("\nRESUMEN POR MERCADO")
        for m, nr, npas, gan, nt, rp in resumen:
            print(f"  {m:22s} {nr:6d} reglas · {npas:5d} pasan · PRUEBA: {gan}/{nt} ganan · R medio {rp:+.3f}")


if __name__ == "__main__":
    main()
