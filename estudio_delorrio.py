# -*- coding: utf-8 -*-
"""
EXAMEN con PRECIOS REALES de la estrategia publica de Ezequiel Delorrio (delorrio.com):
  EMA 30 / 50 / 100 a favor de la tendencia · impulso-retroceso-impulso · entrar en el toque de la EMA 30
  (1.er, 2.do o 3.er toque) · se invalida si un CUERPO cierra al otro lado de la EMA 50 · stop con la EMA 50.
Traduccion mecanica (sin mirar el futuro):
  tendencia alcista = EMA30 > EMA50 > EMA100 (bajista al reves)
  toque = la vela toca la EMA30 (low <= EMA30 en compra) y la anterior no la tocaba
  un toque nuevo cuenta solo si antes hubo IMPULSO: nuevo maximo del tramo desde el toque anterior
  el conteo se reinicia si la tendencia se rompe o un cuerpo cierra al otro lado de la EMA50
  entrada al cierre de la vela del toque (si el cuerpo NO cerro al otro lado de la EMA50)
  stop = EMA50 - 0,25 ATR (minimo 0,5 ATR de riesgo) · meta 1R, 2R, o 2R con break even al llegar a 1R
  plazo 48 velas · se descuenta el spread
1H: tramos hasta 2025 | 2026-1 | 2026-2.  M30 (su temporalidad de entrada): ultimos 59 dias (limite de Yahoo).
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

C1, C2 = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")
H = 48
SEGUIMIENTO = pd.Timestamp("2026-12-10", tz="UTC")   # observacion en silencio desde aqui (datos nuevos)
VIGILADOS = {"Oro (XAU)": ("toque 3", "1R"), "Bitcoin (BTC)": ("toque 3", "2R")}
METAS = (("1R", 1.0, False), ("2R", 2.0, False), ("2R+BE", 2.0, True))


def senales(df):
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    e30, e50, e100 = (bd.ema(df["close"], n).to_numpy() for n in (30, 50, 100))
    a = bd.atr(df).to_numpy()
    out = []
    for d in (1, -1):
        cnt, ext, ext_toque, tocando = 0, np.nan, np.nan, False
        for i in range(101, len(c)):
            tend = (e30[i] > e50[i] > e100[i]) if d > 0 else (e30[i] < e50[i] < e100[i])
            cuerpo_fuera = (min(o[i], c[i]) < e50[i]) if d > 0 else (max(o[i], c[i]) > e50[i])
            if not tend or cuerpo_fuera:
                cnt, ext, ext_toque, tocando = 0, np.nan, np.nan, False
                continue
            hi = h[i] if d > 0 else -l[i]
            toca = (l[i] <= e30[i]) if d > 0 else (h[i] >= e30[i])
            if toca and not tocando:
                impulso = np.isnan(ext_toque) or ext > ext_toque
                if impulso:
                    cnt += 1
                    ext_toque = ext if not np.isnan(ext) else hi
                    if a[i] > 0:
                        out.append((i, d, min(cnt, 4)))
            tocando = toca
            ext = hi if np.isnan(ext) else max(ext, hi)
    return out, (o, h, l, c, e50, a)


def resultado(arr, i, d, tp, be, sp):
    o, h, l, c, e50, a = arr
    if i + H >= len(c):
        return None
    e = c[i]
    stop = e50[i] - d * 0.25 * a[i]
    riesgo = max((e - stop) * d, 0.5 * a[i])
    stop = e - d * riesgo
    meta = e + d * tp * riesgo
    coste = sp / riesgo
    for k in range(i + 1, i + H + 1):
        if (l[k] <= stop) if d > 0 else (h[k] >= stop):
            return (stop - e) * d / riesgo - coste
        if (h[k] >= meta) if d > 0 else (l[k] <= meta):
            return tp - coste
        if be and ((h[k] >= e + riesgo) if d > 0 else (l[k] <= e - riesgo)):
            stop = e
    return d * (c[i + H] - e) / riesgo - coste


def evaluar(df, sp, tramos=True):
    sig, arr = senales(df)
    filas = []
    for i, d, n in sig:
        for etq, tp, be in METAS:
            r = resultado(arr, i, d, tp, be, sp)
            if r is not None:
                t = df.index[i]
                tr = ("hasta 2025" if t < C1 else ("2026-1" if t < C2 else "2026-2")) if tramos else "59 dias"
                filas.append((tr, f"toque {n if n < 4 else '4+'}", etq, r, t))
    return pd.DataFrame(filas, columns=["tramo", "toque", "meta", "r", "t"])


def m30(yf_t):
    import yfinance as yf
    try:
        return bd._limpiar_yf(yf.download(yf_t, interval="30m", period="59d", progress=False,
                                          auto_adjust=False, threads=False))
    except Exception as e:  # noqa: BLE001
        print("  ! m30", e)
        return None


def tabla(T, cols):
    if T.empty:
        print("   sin señales")
        return
    g = T.groupby(["toque", "meta", "tramo"]).r.agg(["mean", "count", lambda x: (x > 0).mean()]).round(3)
    g.columns = ["R", "n", "gana"]
    p = g.unstack("tramo")
    for (toque, meta), fila in p.iterrows():
        partes = []
        for tr in cols:
            if ("R", tr) in fila.index and not np.isnan(fila[("R", tr)]):
                partes.append(f"{fila[('R', tr)]:+.2f}R ({100 * fila[('gana', tr)]:.0f}% n{int(fila[('n', tr)])})")
            else:
                partes.append("—")
        ok = all(("R", tr) in fila.index and fila[("R", tr)] > 0 for tr in cols)
        print(f"   {toque:<8} {meta:<6} " + " | ".join(partes) + ("   ✅ PASA" if ok and len(cols) == 3 else ""))


def main():
    cols = ["hasta 2025", "2026-1", "2026-2"]
    todo1, todo30 = [], []
    for nombre, (yf_t, ex, _v, sp) in CANDIDATOS.items():
        df = et.datos(yf_t, ex, "1h")
        if df is None or len(df) < 500:
            print(f"\n{nombre}: sin datos 1H")
            continue
        print(f"\n=== {nombre} · 1H {df.index[0]:%Y-%m-%d} → {df.index[-1]:%Y-%m-%d} · spread {sp}")
        T = evaluar(df, sp)
        tabla(T, cols)
        T["mercado"] = nombre
        todo1.append(T)
        d30 = m30(yf_t)
        if d30 is not None and len(d30) > 300:
            T3 = evaluar(d30, sp, tramos=False)
            print(f"   -- M30 ultimos 59 dias ({len(d30)} velas)")
            tabla(T3, ["59 dias"])
            T3["mercado"] = nombre
            todo30.append(T3)
    print("\n================ TODOS LOS MERCADOS JUNTOS (1H) ================")
    tabla(pd.concat(todo1), cols)
    if todo30:
        print("\n================ TODOS LOS MERCADOS JUNTOS (M30, 59 dias) ================")
        tabla(pd.concat(todo30), ["59 dias"])
    print(f"\n================ OBSERVACION EN SILENCIO desde {SEGUIMIENTO:%Y-%m-%d} ================")
    for T in todo1:
        nom = T.mercado.iloc[0] if len(T) else ""
        if nom in VIGILADOS:
            tq, mt = VIGILADOS[nom]
            y = T[(T.toque == tq) & (T.meta == mt) & (T.t >= SEGUIMIENTO)]
            print(f"   {nom} {tq} meta {mt}: " + (f"{y.r.mean():+.2f}R · gana {100 * (y.r > 0).mean():.0f}% · n {len(y)} · "
                  f"suma {y.r.sum():+.1f}R" if len(y) else "todavía sin operaciones cerradas"))
    print("\nControl: un 'PASA' necesita R medio > 0 en los 3 tramos (ya descontado el spread).")


if __name__ == "__main__":
    main()
