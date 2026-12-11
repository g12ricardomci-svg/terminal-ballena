# -*- coding: utf-8 -*-
"""
📈 TODO A FAVOR DE LA TENDENCIA (pedido del usuario, 10-dic-2026: "prueba todo con la tendencia").
Búsqueda en TODO el historial (5m, 15m, 1H) del patrón de 1 a 4 velas que mejor SIGUE la tendencia:
  · TENDENCIA, dos definiciones (cada una por separado):
      A) la EMA200 de la propia temporalidad (precio del lado de la EMA y la EMA inclinada a favor)
      B) la diaria: cierre de AYER sobre/bajo la EMA50 diaria y la EMA50 subiendo/bajando (el "clima" de F6)
  · RETROCESO: el precio está del lado "barato" de su media de 25 (bajo la media en tendencia alcista).
  · Cada vela es una letra (G verde fuerte · g verde · R roja fuerte · r roja · D doji · H martillo · S estrella fugaz),
    en espejo para la tendencia bajista. Se prueban los 2.800 patrones de 1 a 4 velas.
  · Operación A FAVOR de la tendencia: entrada al cierre del patrón · SL bajo el mínimo del patrón (−0,1 ATR) ·
    TP 2R · máximo 48 velas · costes al doble.
DISCIPLINA: se elige con el BLOQUE VIEJO (→ abr-2026) con Bonferroni (t contra cero) y los 10 mejores van UNA vez al
examen ciego (abr-2026 → hoy).
Además, prerregistrado: EXAMEN CIEGO de "tres soldados en 1H a favor de la tendencia, con confirmación, SL bajo el patrón,
TP 3R" (casi pasó el protocolo: 58 % de hermanas, ETH 88 %, Oro 67 %). No envía nada.
"""
import math
from statistics import NormalDist

import numpy as np
import pandas as pd

import estudio_15m as e15
from estudio_impulso import ESPEJO, letras

CORTE = pd.Timestamp("2026-04-01", tz="UTC")
MERCADOS = ("Oro (XAU)", "Bitcoin", "Ethereum")
MA, MAXB, NMIN, TPR = 25, 48, 60, 2.0


def tend_diaria(df):
    D = df["close"].resample("1D").last().dropna()
    e = D.ewm(span=50, adjust=False).mean()
    t = np.where((D > e) & (e > e.shift(5)), 1, np.where((D < e) & (e < e.shift(5)), -1, 0))
    t = pd.Series(t, index=D.index).shift(1)                     # se usa la de AYER (sin mirar el futuro)
    return t.reindex(df.index.floor("D")).fillna(0).to_numpy()


def eventos(M, ten):
    o, h, l, c, a = M["o"], M["h"], M["l"], M["c"], M["atr"]
    ma = pd.Series(c).rolling(MA).mean().to_numpy()
    L = letras(o, h, l, c)
    ret = ((ten > 0) & (c < ma)) | ((ten < 0) & (c > ma))
    filas = []
    for i in np.nonzero(ret)[0]:
        if i < 4 or i + 1 >= len(c) or not a[i] > 0:
            continue
        d = int(ten[i])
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
            s = e15.sim(h, l, c, i, d, sl, c[i] + d * TPR * r, coste, MAXB)
            fila[f"R{k}"] = np.nan if s is None else s[0]
        filas.append(fila)
    return pd.DataFrame(filas)


def informe(E, etq):
    print(f"\n━━━━━━━━ 📈 PATRÓN A FAVOR DE LA TENDENCIA · {etq} ━━━━━━━━")
    if E.empty:
        print("   sin datos")
        return
    V, N = E[E.t < CORTE], E[E.t >= CORTE]
    print(f"   línea base (cualquier vela en retroceso a favor de la tendencia): viejo n={V.R1.notna().sum()} "
          f"{V.R1.mean():+.3f}R · nuevo n={N.R1.notna().sum()} {N.R1.mean():+.3f}R")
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
    zc = NormalDist().inv_cdf(1 - 0.05 / len(T))
    print(f"   patrones probados (≥{NMIN} casos): {len(T)} · ganan (>0R) {np.mean(T.R > 0) * 100:.0f}% · "
          f"umbral Bonferroni t>{zc:.2f} · pasan {int((T.t > zc).sum())}")
    T = T.sort_values("t", ascending=False)
    print("   🏆 10 mejores del bloque viejo:")
    vals = []
    for _, r in T.head(10).iterrows():
        nv = N[N[f"p{r.k}"] == r.patrón][f"R{r.k}"].dropna()
        if len(nv) >= 10:
            vals.append(nv.mean())
        print(f"      {'✅' if r.t > zc else '  '} {r.patrón:<5} viejo n={r.n:<6} {r.R:+.3f}R (t={r.t:+.1f}) → 📝 EXAMEN "
              f"n={len(nv):<5} {nv.mean() if len(nv) else float('nan'):+.3f}R")
    print(f"   📝 los 10 en el examen ciego: media {np.mean(vals) if vals else float('nan'):+.3f}R · ganan "
          f"{np.mean(np.array(vals) > 0) * 100 if vals else 0:.0f}%")
    g1 = T[T.k == 1].set_index("patrón").R.sort_values(ascending=False)
    print("   por vela sola (viejo): " + " · ".join(f"{p}={v:+.3f}R" for p, v in g1.items()))
    # por mercado, el mejor patrón
    if "m" in E:
        best = T.iloc[0]
        for m, Em in E.groupby("m"):
            a_ = Em[(Em.t < CORTE) & (Em[f"p{best.k}"] == best.patrón)][f"R{best.k}"].dropna()
            b_ = Em[(Em.t >= CORTE) & (Em[f"p{best.k}"] == best.patrón)][f"R{best.k}"].dropna()
            print(f"      {best.patrón} en {m:<12} viejo n={len(a_):<5} {a_.mean() if len(a_) else float('nan'):+.3f}R · "
                  f"examen n={len(b_):<4} {b_.mean() if len(b_) else float('nan'):+.3f}R")


def a_tf(df, regla):
    return df.resample(regla).agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    import datos_fx
    import estudio_velas as ev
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
    fx = datos_fx.fx_15m("EUR/USD", log=lambda t: print(t, flush=True))
    if fx is not None:
        c15["EUR/USD"] = (fx, usu.get("EUR/USD", (None, 0.00012))[1])

    # 📝 examen ciego prerregistrado: tres soldados en 1H a favor de la tendencia
    print("\n━━━━━━━━ 📝 EXAMEN CIEGO PRERREGISTRADO · TRES SOLDADOS 1H a favor de la tendencia ━━━━━━━━")
    print("   regla: a favor tendencia · con confirmación · SL bajo el patrón · TP 3R · (elegida ANTES con el bloque viejo)")
    todas = []
    for m, (df, sp) in c15.items():
        M = e15.preparar(a_tf(df, "1h"), sp)
        o = [x for x in e15.correr(M, ev.senales(M, ev.patron(M, "tres soldados"), "a favor tendencia", "con confirmación",
                                                  "bajo el patrón", "3R")) if x[0] >= CORTE]
        todas += [(m,) + x for x in o]
        print(f"      {m:<12} {e15.linea([(m,) + x for x in o])}")
    print(f"   🎯 Ethereum + Oro (la pista): {e15.linea([x for x in todas if x[0] in ('Ethereum', 'Oro (XAU)')])}")
    print(f"   los 4 mercados: {e15.linea(todas)}")

    for etq, crudo, f in (("5 MINUTOS (Oro, BTC, ETH)", c5, None), ("15 MINUTOS", c15, None), ("1 HORA", c15, "1h")):
        for nom_t in ("EMA200 propia", "diaria EMA50 (clima F6)"):
            E = []
            for m, (df, sp) in crudo.items():
                dd = df if f is None else a_tf(df, f)
                M = e15.preparar(dd, sp)
                ten = M["tend"] if nom_t == "EMA200 propia" else tend_diaria(dd)
                e = eventos(M, np.asarray(ten))
                e["m"] = m
                E.append(e)
            informe(pd.concat(E, ignore_index=True), f"{etq} · tendencia {nom_t}")


if __name__ == "__main__":
    main()
