# -*- coding: utf-8 -*-
"""
🐘 ACCIÓN DEL PRECIO Y TENDENCIA (estilo Oliver Vélez), texto del usuario 11-dic-2026, en reglas exactas, 15m reales:
  TENDENCIA: cierre sobre la EMA 200, EMA 20 sobre la EMA 200 y la EMA 200 subiendo (ventas: al revés).
  RETROCESO ORDENADO: en las últimas 6 velas el precio tocó la EMA 20.
  IGNICIÓN: VELA ELEFANTE a favor (cuerpo ≥ 1,5× el cuerpo medio de 20 velas, cierra en el 25 % extremo de su rango)
            que cierra del lado bueno de la EMA 20. Entrada al cierre.
  STOP: bajo la vela elefante (−0,1 ATR) · OBJETIVO 1:2,5 (asimetría del texto) · máximo 12 horas.
  ESPECIALIZACIÓN: una ventana fija, 8:00-10:30 hora Colombia (apertura de Nueva York); cada mercado se mira por separado.
PROTOCOLO (el de siempre): costes al doble · gemela al azar · BLOQUE VIEJO (hasta abr-2026) con TODAS las hermanas:
si menos del 60 % gana, se descarta sin mirar el examen · si pasa: la regla TAL CUAL y la mejor hermana, UNA vez en lo
nuevo (abr-2026 → hoy). No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15
from estudio_crt_amd import CORTE, MERCADOS


def preparar(df, sp):
    M = e15.preparar(df, sp)
    cs = df.close
    M["e20"] = cs.ewm(span=20, adjust=False).mean().to_numpy()
    e200 = cs.ewm(span=200, adjust=False).mean()
    M["e200"] = e200.to_numpy()
    M["pend"] = (e200 - e200.shift(16)).to_numpy()
    cu = (df.close - df.open).abs()
    M["cu_med"] = cu.rolling(20).mean().shift(1).to_numpy()
    col = df.index.tz_convert("America/Bogota")
    hm = col.hour.values * 60 + col.minute.values
    M["v_ny"] = (hm >= 8 * 60) & (hm < 10 * 60 + 30)                  # 8:00-10:30 Colombia (apertura NY)
    M["v_lny"] = (hm >= 2 * 60) & (hm < 10 * 60 + 30)                 # Londres + Nueva York
    M["v_todo"] = np.ones(len(df), bool)
    return M


def senales(M, ventana, mult, retroceso, pendiente, stop, tpr):
    o, h, l, c, a = M["o"], M["h"], M["l"], M["c"], M["atr"]
    e20, e200, pend, cm = M["e20"], M["e200"], M["pend"], M["cu_med"]
    vent = M[{"8:00-10:30": "v_ny", "Londres+NY": "v_lny", "todo el día": "v_todo"}[ventana]]
    ent = []
    for i in range(210, len(c)):
        if not vent[i] or not cm[i] > 0:
            continue
        cu, rg = c[i] - o[i], h[i] - l[i]
        if rg <= 0 or abs(cu) < mult * cm[i]:
            continue
        d = 1 if cu > 0 else -1
        if d > 0 and not (c[i] > e200[i] and e20[i] > e200[i] and c[i] > e20[i] and (c[i] - l[i]) >= 0.75 * rg):
            continue
        if d < 0 and not (c[i] < e200[i] and e20[i] < e200[i] and c[i] < e20[i] and (h[i] - c[i]) >= 0.75 * rg):
            continue
        if pendiente and not (pend[i] * d > 0):
            continue
        if retroceso:
            k = slice(i - 6, i)
            if not ((l[k] <= e20[k]).any() if d > 0 else (h[k] >= e20[k]).any()):
                continue
        sl = (l[i] - 0.1 * a[i]) if d > 0 else (h[i] + 0.1 * a[i])
        if stop == "2 ATR":
            sl = c[i] - d * 2 * a[i]
        r = abs(c[i] - sl)
        ent.append((i, d, sl, c[i] + d * tpr * r, 48, None, None))
    return ent


BASE = ("8:00-10:30", 1.5, True, True, "bajo la elefante", 2.5)
GRID = list(itertools.product(["8:00-10:30", "Londres+NY", "todo el día"], [1.5, 2.0], [True, False], [True, False],
                              ["bajo la elefante", "2 ATR"], [2.0, 2.5, 3.0]))
PIEZAS = ["ventana", "tamaño elefante", "retroceso a la EMA 20", "EMA 200 subiendo", "stop", "objetivo (R)"]


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    import datos_fx
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    datos = {}
    for m in MERCADOS:
        df = bd.velas_ccxt(merc[m][2], "15m", desde=ahora - pd.Timedelta(days=950))
        if df is not None and len(df) > 20000:
            datos[m] = preparar(df, usu.get(m, (None, 0.0))[1] or float(df.close.median()) * 0.0004)
            print(f"  {m}: {len(df)} velas desde {df.index[0]:%Y-%m-%d}", flush=True)
    fx = datos_fx.fx_15m("EUR/USD", log=lambda t: None)
    if fx is not None:
        datos["EUR/USD"] = preparar(fx, usu.get("EUR/USD", (None, 0.00012))[1] or 0.00012)
        print(f"  EUR/USD: {len(fx)} velas desde {fx.index[0]:%Y-%m-%d}", flush=True)
    viejo = lambda o: [x for x in o if pd.Timestamp(x[1]) < CORTE]
    nuevo = lambda o: [x for x in o if pd.Timestamp(x[1]) >= CORTE]
    print("\n━━━━━━━━ 🐘 VELAS ELEFANTE + EMA 20/200 (estilo Oliver Vélez) ━━━━━━━━")
    print("   regla TAL CUAL: 8:00-10:30 Colombia · elefante ≥1,5× · retroceso a la EMA 20 · EMA 200 a favor · "
          "stop bajo la elefante · 1:2,5 · costes al doble")
    # ESPECIALIZACIÓN: cada mercado es su propio examen (un activo, un horario, un patrón)
    for m, M in datos.items():
        res = {v: [(m,) + x for x in e15.correr(M, senales(M, *v))] for v in GRID}
        print(f"\n▶ {m}")
        print(f"   📘 BLOQUE VIEJO · regla tal cual: {e15.linea(viejo(res[BASE]))}")
        tabla = [(np.mean([x[2] for x in viejo(o)]) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), v) for v, o in res.items()]
        exps = np.array([x[0] for x in tabla])
        gana = np.nanmean(exps > 0) * 100 if np.isfinite(exps).any() else 0.0
        print(f"   🏔️ {len(GRID)} hermanas: {np.isfinite(exps).sum()} con ≥30 operaciones · ganan {gana:.0f}% · "
              f"mediana {np.nanmedian(exps):+.3f}R")
        tabla.sort(key=lambda x: -np.nan_to_num(x[0], nan=-9))
        for e, nn, v in tabla[:5]:
            print(f"      {str(v):<70} n={nn:<5} {e:+.3f}R")
        for k, nom in enumerate(PIEZAS):
            g = pd.DataFrame([(str(x[2][k]), x[0]) for x in tabla if x[0] == x[0]], columns=["k", "R"]).groupby("k").R.mean()
            print(f"      {nom}: " + " · ".join(f"{i}={r:+.3f}R" for i, r in g.items()))
        if gana < 60:
            print(f"   ❌ DESCARTADA en {m} (menos del 60 % de hermanas gana). Sin valor de examen, la regla tal cual en lo "
                  f"nuevo → {e15.linea(nuevo(res[BASE]))}")
            continue
        mejor = tabla[0][2]
        for etq, v in (("regla TAL CUAL", BASE), (f"mejor hermana {mejor}", mejor)):
            print(f"   📝 EXAMEN CIEGO · {etq}: {e15.linea(nuevo(res[v]))}")
        r10 = [np.mean([x[2] for x in nuevo(res[x[2]])] or [np.nan]) for x in tabla[:10]]
        print(f"   🏔️ las 10 mejores en el examen: media {np.nanmean(r10):+.3f}R · ganan {np.mean(np.array(r10) > 0) * 100:.0f}%")


if __name__ == "__main__":
    main()
