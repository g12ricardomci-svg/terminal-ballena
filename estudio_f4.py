# -*- coding: utf-8 -*-
"""
🔬 F4 A FONDO (10-dic-2026, "sigue mirando qué más se puede hacer"). F4 = 🧭 Fractal exacto 15m, la única regla del
torneo que ganó en el examen ciego (+0.13R, n=57) pero sin aprobar todavía (pocas operaciones). Aquí se ataca la duda
con lo que haría un científico:
  1) MÁS DATOS NUNCA VISTOS: 15m de ~2,5 años por ccxt. Todo lo anterior a abril-2026 NO se usó al elegir F4:
     es un SEGUNDO EXAMEN CIEGO, hacia atrás, con muchas más operaciones.
  2) ¿MESETA O PICO? 162 vecinas de F4 (umbral, SL, TP, puerta, clima). Si casi todas ganan, la idea es sólida;
     si solo gana F4, fue suerte de elegir.
  3) ¿UN SOLO MERCADO? F4 mercado por mercado.
  4) CORDURA: 20 paseos al azar (1H sacado del mismo paseo de 15m) → cuánto da F4 por pura suerte.
Costes conservadores: spread del bróker + slippage 0,10 ATR (el doble del torneo). No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import ballena_torneo as bt
import estudio_torneo as et

F4 = bt.REGLAS["F4"]["v"]
SLIP = 0.10
LAB = pd.Timestamp("2026-04-01", tz="UTC")       # desde aquí el laboratorio ya miró (eligió F4 hasta 2026-09-15)
CIEGO = pd.Timestamp("2026-09-15", tz="UTC")
TRAMOS = [("🆕 NUNCA VISTO (antes de abr-2026)", None, LAB), ("📘 donde se eligió", LAB, CIEGO),
          ("📝 examen ciego (desde 15-sep)", CIEGO, None)]
VECINAS = list(itertools.product(["pine", "a favor", "no contra"], ["pine"], ["cualquier giro", "fuerte o envolvente"],
                                 ["tendencia"], [30, 40, 50], ["plan", "2R", "3R"], ["1ATR", "2ATR", "pine"]))


def ops(T, db, sp, v):
    """Operaciones con las reglas del torneo (una abierta a la vez, 24 velas entre entradas). (t, R, R_gemela)."""
    pos, d, sl, tp, _ = bt.senales_fractal(T, v)
    ii = db.index.get_indexer(T.index)
    h, l, c = (db[k].to_numpy(float) for k in ("high", "low", "close"))
    a = bt.atr_w(db)
    out, libre, ult = [], -1, -10 ** 9
    for k in pos:
        i = ii[k]
        if i <= libre or i - ult < bt.ESPERA:
            continue
        coste, dd = sp + SLIP * a[i], int(d[k])
        s = et.simular(h, l, c, i, dd, sl[k], tp[k], coste)
        if s is None:
            continue
        rr, rt = abs(c[i] - sl[k]), abs(tp[k] - c[i])
        s2 = et.simular(h, l, c, i, -dd, c[i] + dd * rr, c[i] - dd * rt, coste)
        out.append((db.index[i], s[0], s[0] if s2 is None else s2[0]))
        libre, ult = s[1], i
    return out


def tramo(o, a, b):
    return [x for x in o if (a is None or x[0] >= a) and (b is None or x[0] < b)]


def linea(o):
    if not o:
        return "sin operaciones"
    r = np.array([x[1] for x in o])
    z = np.array([x[2] for x in o])
    g, p_ = r[r > 0].sum(), -r[r <= 0].sum()
    sims = np.where(et.RNG.random((20000, len(r))) < 0.5, r, z).mean(1)
    p = (np.sum(sims >= r.mean()) + 1) / 20001
    curva = np.r_[0, np.cumsum(r)]
    dd = (np.maximum.accumulate(curva) - curva).max()
    return (f"n={len(r)} · {r.mean():+.3f}R/op · gana {(r > 0).mean() * 100:.0f}% · PF {g / p_ if p_ > 0 else np.inf:.2f} · "
            f"drawdown {dd:.1f}R · total {r.sum():+.1f}R · gemela {sims.mean():+.3f}R · p={p:.4f}")


def cargar():
    import ballena_analista as ba
    import ballena_dorada as bd
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    out = {}
    for nombre in ba.ESCANER_MERCADOS:
        ex = merc[nombre][2]
        if not ex:
            continue
        try:
            h1 = bd.velas_ccxt(ex, "1h", desde=ahora - pd.Timedelta(days=1100))
            m15 = bd.velas_ccxt(ex, "15m", desde=ahora - pd.Timedelta(days=950))
        except Exception as e:  # noqa: BLE001
            print(f"! {nombre}: {e}", flush=True)
            continue
        if h1 is None or m15 is None or len(m15) < 20000:
            print(f"  {nombre}: sin datos suficientes", flush=True)
            continue
        h1, m15 = (x[["open", "high", "low", "close"]].astype(float) for x in (h1, m15))
        sp = usu.get(nombre, (None, 0.0))[1] or 0.0
        print(f"  {nombre}: 15m {len(m15)} velas desde {m15.index[0]:%Y-%m-%d} · 1H desde {h1.index[0]:%Y-%m-%d} · spread {sp}", flush=True)
        out[nombre] = (m15, h1, sp)
    return out


def main():
    datos = cargar()
    tablas = {}
    for n, (m15, h1, sp) in datos.items():
        T = bt.tabla(m15, h1, "A", None).dropna(subset=["p_ix", "z_atr"])
        T = T[T.index >= m15.index[0] + pd.Timedelta(days=120)]     # calentamiento del clima de 2D (EMA 50)
        tablas[n] = (T, m15, sp)
        print(f"  pantallas listas {n}: {len(T)} velas desde {T.index[0]:%Y-%m-%d}", flush=True)

    print("\n================ 1) F4 EN CADA TRAMO (costes ×2) ================")
    todas = {v: [] for v in VECINAS}
    por_m = {}
    for n, (T, db, sp) in tablas.items():
        for v in VECINAS:
            o = ops(T, db, sp, v)
            todas[v] += o
            if v == F4:
                por_m[n] = o
    for etq, a, b in TRAMOS:
        print(f"   {etq:<38} {linea(tramo(todas[F4], a, b))}")
    print(f"   {'TODO':<38} {linea(todas[F4])}")
    print("   (para aprobar con 3 tramos: p < 0,0167 en el tramo NUNCA VISTO y que gane en los tres)")

    print("\n================ 2) ¿MESETA O PICO? 162 vecinas de F4 en el tramo NUNCA VISTO ================")
    filas = []
    for v in VECINAS:
        o = tramo(todas[v], None, LAB)
        if len(o) >= 30:
            r = np.array([x[1] for x in o])
            filas.append((r.mean(), len(r), v))
    filas.sort(reverse=True)
    if filas:
        e = np.array([f[0] for f in filas])
        print(f"   {len(filas)} vecinas con ≥30 operaciones · ganan {np.mean(e > 0) * 100:.0f}% · mediana {np.median(e):+.3f}R")
        print("   10 mejores:")
        for m, nn, v in filas[:10]:
            print(f"      {str(v):<80} n={nn:<5} {m:+.3f}R")
        print("   5 peores:")
        for m, nn, v in filas[-5:]:
            print(f"      {str(v):<80} n={nn:<5} {m:+.3f}R")
        for nombre_p, idx in (("clima", 0), ("puerta", 2), ("umbral", 4), ("TP", 5), ("SL", 6)):
            g = pd.DataFrame([(f[2][idx], f[0]) for f in filas], columns=["k", "R"]).groupby("k").R.agg(["mean", "count"])
            print(f"   por {nombre_p}: " + " · ".join(f"{k}={r['mean']:+.3f}R ({int(r['count'])})" for k, r in g.iterrows()))

    print("\n================ 2b) AL REVÉS: la mejor del tramo VIEJO, examinada UNA vez en lo nuevo ================")
    if filas:
        mejor = filas[0][2]
        print(f"   elegida con datos antes de abr-2026: {mejor}")
        for etq, a_, b_ in TRAMOS[1:] + [("🆕+📘+📝 todo desde abr-2026", LAB, None)]:
            print(f"   {etq:<38} {linea(tramo(todas[mejor], a_, b_))}")
        top = [f[2] for f in filas[:10]]
        r10 = [np.mean([x[1] for x in tramo(todas[v], CIEGO, None)] or [np.nan]) for v in top]
        print(f"   las 10 mejores del tramo viejo en el examen ciego: media {np.nanmean(r10):+.3f}R · ganan {np.mean(np.array(r10) > 0) * 100:.0f}%")

    print("\n================ 3) F4 MERCADO POR MERCADO (todo) ================")
    for n, o in por_m.items():
        print(f"   {n:<14} {linea(o)}")

    print("\n================ 4) CORDURA: F4 en 20 paseos al azar (aquí debería dar ~0 o menos) ================")
    za = []
    for s in range(20):
        z = et.paseo(60000, 500 + s, "15min")
        z = z.assign(open=z.close.shift(1).fillna(z.open))
        h1 = bt.rs(z, "1h")
        T = bt.tabla(z, h1, "A", None).dropna(subset=["p_ix", "z_atr"])
        T = T[T.index >= z.index[0] + pd.Timedelta(days=120)]
        o = ops(T, z, 0.0, F4)
        if o:
            za.append((np.mean([x[1] for x in o]), len(o)))
    if za:
        e = np.array([x[0] for x in za])
        print(f"   20 paseos: media {e.mean():+.3f}R · desviación {e.std():.3f} · rango {e.min():+.3f}..{e.max():+.3f} · n medio {np.mean([x[1] for x in za]):.0f}")


if __name__ == "__main__":
    main()
