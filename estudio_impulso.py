# -*- coding: utf-8 -*-
"""
🔎 ¿QUÉ VELA (o patrón de 2, 3 o 4 velas) DA EL IMPULSO QUE LLEVA EL PRECIO DE VUELTA A LA MEDIA? (pedido del usuario,
10-dic-2026, idea de la cauchera de Kotegawa). Búsqueda en TODO el historial, en 5m, 15m y 1H.
  · ESTIRADO: el precio está a más de 2 ATR por debajo de su media de 25 (compras) o por encima (ventas, en espejo).
  · Cada vela se traduce a una letra:  G verde fuerte · g verde · R roja fuerte · r roja · D doji ·
    H martillo (mecha inferior larga) · S estrella fugaz (mecha superior larga). En ventas se usa el espejo
    (G↔R, g↔r, H↔S), así que un patrón cuenta igual para compras y ventas.
  · Se prueban TODOS los patrones de 1 a 4 velas (7 + 49 + 343 + 2401) que terminan en una vela estirada.
  · Operación: entrada al cierre del patrón · SL bajo el mínimo del patrón (−0,1 ATR) · SALE cuando el precio vuelve a la
    media de 25 · máximo 48 velas · costes al doble.
  · Un patrón vale solo si GANA (>0R) con fuerza estadística (t contra cero, Bonferroni). La línea base (todas las velas
    estiradas) se muestra como referencia; "perder menos que la base" NO cuenta (es un truco de dónde queda el SL).
DISCIPLINA: se elige con el BLOQUE VIEJO (→ abr-2026), con corrección de Bonferroni por los miles de patrones, y los
10 mejores van UNA vez al examen ciego (abr-2026 → hoy). No envía nada.
"""
import itertools
import math

import numpy as np
import pandas as pd

import estudio_15m as e15

CORTE = pd.Timestamp("2026-04-01", tz="UTC")
MERCADOS = ("Oro (XAU)", "Bitcoin", "Ethereum")
Z, MA, MAXB, NMIN = 2.0, 25, 48, 60
ESPEJO = str.maketrans("GgRrHSD", "RrGgSHD")


def letras(o, h, l, c):
    rg = np.maximum(h - l, 1e-12)
    cu = np.abs(c - o) / rg
    mi = (np.minimum(o, c) - l) / rg
    ms = (h - np.maximum(o, c)) / rg
    L = np.where(c >= o, np.where(cu >= 0.6, "G", "g"), np.where(cu >= 0.6, "R", "r")).astype("<U1")
    L = np.where(cu < 0.2, "D", L)
    L = np.where((mi >= 0.6), "H", L)
    L = np.where((ms >= 0.6), "S", L)
    return L


def eventos(M):
    """→ DataFrame de eventos estirados: t, d, patrones p1..p4 (en clave de compra), R1..R4 (según el SL de k velas)."""
    o, h, l, c, a = M["o"], M["h"], M["l"], M["c"], M["atr"]
    ma = pd.Series(c).rolling(MA).mean().to_numpy()
    dev = (c - ma) / np.where(a > 0, a, np.nan)
    L = letras(o, h, l, c)
    sL, sC = c >= ma, c <= ma
    filas = []
    for i in np.nonzero(np.abs(np.nan_to_num(dev)) > Z)[0]:
        if i < 4 or i + 1 >= len(c):
            continue
        d = 1 if dev[i] < 0 else -1
        coste = M["sp"] + e15.SLIP * a[i]
        fila = {"t": M["t"][i], "d": d}
        for k in range(1, 5):
            p = "".join(L[i - k + 1:i + 1])
            fila[f"p{k}"] = p if d > 0 else p.translate(ESPEJO)
            ext = l[i - k + 1:i + 1].min() if d > 0 else h[i - k + 1:i + 1].max()
            sl = ext - d * 0.1 * a[i]
            r = (c[i] - sl) * d
            if not (0.2 * a[i] < r < 5 * a[i]):
                fila[f"R{k}"] = np.nan
                continue
            s = e15.sim(h, l, c, i, d, sl, c[i] + d * 50 * r, coste, MAXB, sL if d > 0 else sC)
            fila[f"R{k}"] = np.nan if s is None else s[0]
        filas.append(fila)
    return pd.DataFrame(filas)


def informe(E, etq):
    print(f"\n━━━━━━━━ 🔎 PATRÓN DE IMPULSO A LA MEDIA · {etq} ━━━━━━━━")
    if E.empty:
        print("   sin datos")
        return
    V, N = E[E.t < CORTE], E[E.t >= CORTE]
    base_v = V.R1.mean()
    print(f"   línea base (cualquier vela estirada, SL bajo esa vela): viejo n={V.R1.notna().sum()} {base_v:+.3f}R · "
          f"nuevo n={N.R1.notna().sum()} {N.R1.mean():+.3f}R")
    filas = []
    for k in range(1, 5):
        g = V.groupby(f"p{k}")[f"R{k}"].agg(["count", "mean", "std"])
        g = g[g["count"] >= NMIN]
        for p, r in g.iterrows():
            se = r["std"] / math.sqrt(r["count"]) if r["std"] > 0 else np.nan
            filas.append((p, k, int(r["count"]), r["mean"], r["mean"] / se if se == se else np.nan))
    T = pd.DataFrame(filas, columns=["patrón", "k", "n", "R", "t"]).dropna()
    if T.empty:
        print("   ningún patrón con suficientes casos")
        return
    nt = len(T)
    from statistics import NormalDist
    zc = NormalDist().inv_cdf(1 - 0.05 / nt)
    print(f"   patrones probados (≥{NMIN} casos en el viejo): {nt} · ganan (>0R) {np.mean(T.R > 0) * 100:.0f}% · "
          f"superan la línea base {np.mean(T.R > base_v) * 100:.0f}% · umbral Bonferroni t>{zc:.2f}")
    T = T.sort_values("t", ascending=False)
    print("   🏆 10 mejores del bloque viejo (por fuerza estadística):")
    for _, r in T.head(10).iterrows():
        nv = N[N[f"p{r.k}"] == r.patrón][f"R{r.k}"].dropna()
        sello = "✅" if r.t > zc else "  "
        print(f"      {sello} {r.patrón:<5} viejo n={r.n:<5} {r.R:+.3f}R (t={r.t:+.1f}) → 📝 EXAMEN n={len(nv):<4} "
              f"{nv.mean() if len(nv) else float('nan'):+.3f}R")
    top = T.head(10)
    ex = [N[N[f"p{r.k}"] == r.patrón][f"R{r.k}"].dropna() for _, r in top.iterrows()]
    vals = [x.mean() for x in ex if len(x) >= 10]
    print(f"   📝 los 10 en el examen ciego: {sum(len(x) for x in ex)} ops · media {np.mean(vals) if vals else float('nan'):+.3f}R "
          f"· ganan {np.mean(np.array(vals) > 0) * 100 if vals else 0:.0f}% · superan la línea base nueva "
          f"{np.mean(np.array(vals) > N.R1.mean()) * 100 if vals else 0:.0f}%")
    # resumen por vela única (lo más simple de operar)
    g1 = T[T.k == 1].set_index("patrón").R.sort_values(ascending=False)
    print("   por vela sola (viejo): " + " · ".join(f"{p}={v:+.3f}R" for p, v in g1.items()))


def a_tf(df, regla):
    return df.resample(regla).agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    import datos_fx
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    c15, c5 = {}, {}
    for m in MERCADOS:
        df = bd.velas_ccxt(merc[m][2], "15m", desde=ahora - pd.Timedelta(days=950))
        if df is not None and len(df) > 20000:
            c15[m] = (df, usu.get(m, (None, 0.0))[1] or 0.0)
            print(f"  {m} 15m: {len(df)} velas desde {df.index[0]:%Y-%m-%d}", flush=True)
        d5 = bd.velas_ccxt(merc[m][2], "5m", desde=ahora - pd.Timedelta(days=500))
        if d5 is not None and len(d5) > 50000:
            c5[m] = (d5, usu.get(m, (None, 0.0))[1] or 0.0)
            print(f"  {m} 5m: {len(d5)} velas desde {d5.index[0]:%Y-%m-%d}", flush=True)
    fx = datos_fx.fx_15m("EUR/USD", log=lambda t: print(t, flush=True))
    if fx is not None:
        c15["EUR/USD"] = (fx, usu.get("EUR/USD", (None, 0.00012))[1])
    for etq, crudo, f in (("5 MINUTOS (Oro, BTC, ETH)", c5, None), ("15 MINUTOS", c15, None), ("1 HORA", c15, "1h")):
        E = []
        for m, (df, sp) in crudo.items():
            e = eventos(e15.preparar(df if f is None else a_tf(df, f), sp))
            e["m"] = m
            E.append(e)
            print(f"  {etq} · {m}: {len(e)} velas estiradas", flush=True)
        informe(pd.concat(E, ignore_index=True) if E else pd.DataFrame(), etq)


if __name__ == "__main__":
    main()
