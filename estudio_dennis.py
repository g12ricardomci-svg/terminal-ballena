# -*- coding: utf-8 -*-
"""
🐢 RICHARD DENNIS · RUPTURAS DE RANGO + TENDENCIA (texto del usuario, 11-dic-2026), con PRECIOS REALES. No envía nada.
PARTE 1 · LA VERSIÓN DEL TEXTO (15m, un mercado a la vez):
  TENDENCIA: el precio sobre la EMA 200 de 1H → solo compras (debajo → solo ventas).
  RANGO: máximo y mínimo de la madrugada (00:00-07:00 hora Colombia, o las 5 h de 02:00-07:00).
  VENTANA: 7:00-11:00 hora Colombia (apertura de Nueva York). Una operación por día.
  A · RUPTURA (Dennis): una vela ELEFANTE (cuerpo ≥ 1,5× el medio de 20) cierra fuera del rango a favor de la EMA 200 →
      entrada al cierre, o en el RETROCESO (la primera vela que vuelve a tocar el borde del rango y cierra afuera).
  B · TRAMPA (CRT): una vela rompe el rango EN CONTRA de la tendencia con mecha larga (≥ 50 % de la vela) y cierra
      de vuelta dentro → entrada a favor de la tendencia al cierre.
  STOP: detrás de la vela (estructura, ±0,1 ATR) o 2 ATR · OBJETIVO 1:2 o 1:3 · máximo 8 horas.
PARTE 2 · EL SISTEMA ORIGINAL DE LAS TORTUGAS (velas diarias, cartera de mercados como Dennis):
  ENTRADA: el cierre rompe el máximo (mínimo) de los últimos 20 (o 55) días · STOP 2N (2 ATR) o 3N ·
  SALIDA: el cierre rompe el mínimo (máximo) de los últimos 10 (o 20) días · filtro opcional EMA 200 diaria.
PROTOCOLO: costes al doble · gemela al azar · BLOQUE VIEJO con todas las hermanas: si menos del 60 % gana, se
descarta sin mirar el examen · si pasa: regla TAL CUAL y mejor hermana UNA vez en lo nuevo.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15
from estudio_crt_amd import CORTE, MERCADOS


# ───────────────────────── PARTE 1 · 15m
def preparar(df, sp):
    M = e15.preparar(df, sp)
    h1 = df.close.resample("1h").last().dropna()
    e = h1.ewm(span=200, adjust=False).mean()
    e.index = e.index + pd.Timedelta(hours=1)                         # solo la hora YA cerrada
    M["e200h"] = e.reindex(df.index, method="ffill").to_numpy()
    cu = (df.close - df.open).abs()
    M["cu_med"] = cu.rolling(20).mean().shift(1).to_numpy()
    col = df.index.tz_convert("America/Bogota")
    M["hm"] = col.hour.values * 60 + col.minute.values
    M["dcol"] = col.normalize().tz_localize(None).values
    return M


def senales(M, rango, opcion, entrada, stop, tpr):
    o, h, l, c, a = M["o"], M["h"], M["l"], M["c"], M["atr"]
    hm, dcol, e200, cm = M["hm"], M["dcol"], M["e200h"], M["cu_med"]
    r0 = 0 if rango == "00:00-07:00" else 120
    cambio = np.r_[True, dcol[1:] != dcol[:-1]]
    ini = np.nonzero(cambio)[0]
    fin = np.r_[ini[1:], len(c)]
    ent = []
    for s, e in zip(ini, fin):
        rg = np.nonzero((hm[s:e] >= r0) & (hm[s:e] < 420))[0] + s
        vent = np.nonzero((hm[s:e] >= 420) & (hm[s:e] < 660))[0] + s
        if len(rg) < 8 or len(vent) < 4 or not np.isfinite(e200[vent[0]]):
            continue
        H, L = h[rg].max(), l[rg].min()
        d = 1 if c[vent[0] - 1] > e200[vent[0]] else -1
        hecho = False
        for k in vent:
            if hecho or a[k] <= 0:
                break
            if opcion == "A ruptura":
                cu = c[k] - o[k]
                if not (cm[k] > 0 and abs(cu) >= 1.5 * cm[k] and np.sign(cu) == d and ((c[k] > H) if d > 0 else (c[k] < L))):
                    continue
                i = k
                if entrada == "retroceso":
                    i = -1
                    for j in range(k + 1, min(k + 9, vent[-1] + 1)):
                        if ((l[j] <= H and c[j] > H) if d > 0 else (h[j] >= L and c[j] < L)):
                            i = j
                            break
                    if i < 0:
                        break
                sl = (min(l[k], l[i]) - 0.1 * a[i]) if d > 0 else (max(h[k], h[i]) + 0.1 * a[i])
            else:                                                     # B trampa contra la tendencia
                vela = h[k] - l[k]
                if vela <= 0:
                    continue
                if d > 0 and not (l[k] < L and c[k] > L and (min(o[k], c[k]) - l[k]) >= 0.5 * vela):
                    continue
                if d < 0 and not (h[k] > H and c[k] < H and (h[k] - max(o[k], c[k])) >= 0.5 * vela):
                    continue
                i = k
                sl = (l[k] - 0.1 * a[k]) if d > 0 else (h[k] + 0.1 * a[k])
            if stop == "2 ATR":
                sl = c[i] - d * 2 * a[i]
            r = abs(c[i] - sl)
            if r <= 0:
                break
            ent.append((i, d, sl, c[i] + d * tpr * r, 32, None, None))
            hecho = True
    return ent


BASES = {"A · ruptura con elefante (Dennis)": ("00:00-07:00", "A ruptura", "retroceso", "estructura", 2.0),
         "B · trampa (CRT)": ("00:00-07:00", "B trampa", "cierre", "estructura", 2.0)}
GRID = list(itertools.product(["00:00-07:00", "02:00-07:00"], ["A ruptura", "B trampa"], ["cierre", "retroceso"],
                              ["estructura", "2 ATR"], [2.0, 3.0]))
GRID = [g for g in GRID if not (g[1] == "B trampa" and g[2] == "retroceso")]
PIEZAS = ["rango", "opción", "entrada", "stop", "objetivo (R)"]


# ───────────────────────── PARTE 2 · TORTUGAS (diario)
def preparar_d(df, sp):
    M = e15.preparar(df, sp)
    hi, lo, c = df.high, df.low, df.close
    for n in (10, 20, 55):
        M[f"max{n}"] = hi.rolling(n).max().shift(1).to_numpy()
        M[f"min{n}"] = lo.rolling(n).min().shift(1).to_numpy()
    M["e200d"] = c.ewm(span=200, adjust=False).mean().to_numpy()
    return M


def senales_t(M, n_in, n_out, stop, ema):
    c, a = M["c"], M["atr"]
    sal_l = c < M[f"min{n_out}"]
    sal_c = c > M[f"max{n_out}"]
    ent = []
    for i in range(210, len(c)):
        for d in (1, -1):
            if not ((c[i] > M[f"max{n_in}"][i]) if d > 0 else (c[i] < M[f"min{n_in}"][i])):
                continue
            if ema and not ((c[i] > M["e200d"][i]) if d > 0 else (c[i] < M["e200d"][i])):
                continue
            k = 2 if stop == "2N" else 3
            sl = c[i] - d * k * a[i]
            ent.append((i, d, sl, c[i] + d * 100 * k * a[i], 300, sal_l, sal_c))
    return ent


BASE_T = (20, 10, "2N", False)
GRID_T = list(itertools.product([20, 55], [10, 20], ["2N", "3N"], [False, True]))
CORTE_T = pd.Timestamp("2023-01-01", tz="UTC")
DIARIO = {"Oro": "GC=F", "NASDAQ": "NQ=F", "S&P 500": "ES=F", "Dow": "YM=F", "EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X",
          "USD/JPY": "JPY=X", "AUD/USD": "AUDUSD=X", "Petróleo": "CL=F", "Plata": "SI=F", "Bitcoin": "BTC-USD",
          "Ethereum": "ETH-USD"}


def examen(nombre, datos, grid, bases, fsen, corte, piezas, minimo=30):
    viejo = lambda o: [x for x in o if pd.Timestamp(x[1]) < corte]
    nuevo = lambda o: [x for x in o if pd.Timestamp(x[1]) >= corte]
    res = {v: [(m,) + x for m, M in datos.items() for x in e15.correr(M, fsen(M, *v))] for v in grid}
    print(f"\n▶ {nombre}")
    for et, b in bases.items():
        print(f"   📘 BLOQUE VIEJO · {et} tal cual: {e15.linea(viejo(res[b]))}")
    tabla = [(np.mean([x[2] for x in viejo(o)]) if len(viejo(o)) >= minimo else np.nan, len(viejo(o)), v) for v, o in res.items()]
    exps = np.array([x[0] for x in tabla])
    gana = np.nanmean(exps > 0) * 100 if np.isfinite(exps).any() else 0.0
    print(f"   🏔️ {len(grid)} hermanas: {np.isfinite(exps).sum()} con ≥{minimo} operaciones · ganan {gana:.0f}% · "
          f"mediana {np.nanmedian(exps):+.3f}R")
    tabla.sort(key=lambda x: -np.nan_to_num(x[0], nan=-9))
    for e, nn, v in tabla[:4]:
        print(f"      {str(v):<62} n={nn:<5} {e:+.3f}R")
    for k, nom in enumerate(piezas):
        g = pd.DataFrame([(str(x[2][k]), x[0]) for x in tabla if x[0] == x[0]], columns=["k", "R"]).groupby("k").R.mean()
        print(f"      {nom}: " + " · ".join(f"{i}={r:+.3f}R" for i, r in g.items()))
    if gana < 60:
        b = list(bases.values())[0]
        print(f"   ❌ DESCARTADA (menos del 60 % de hermanas gana). Sin valor de examen, tal cual en lo nuevo → "
              f"{e15.linea(nuevo(res[b]))}")
        return
    mejor = tabla[0][2]
    for et, v in list(bases.items()) + [(f"mejor hermana {mejor}", mejor)]:
        print(f"   📝 EXAMEN CIEGO · {et}: {e15.linea(nuevo(res[v]))}")
        if len(datos) > 1:
            for m in datos:
                print(f"         {m:<10} {e15.linea([x for x in nuevo(res[v]) if x[0] == m])}")


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    import datos_fx
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    print("━━━━━━━━ 🐢 PARTE 1 · RANGO DE LA MADRUGADA + APERTURA DE NUEVA YORK (15m, un mercado a la vez) ━━━━━━━━")
    datos = {}
    for m in MERCADOS:
        df = bd.velas_ccxt(merc[m][2], "15m", desde=ahora - pd.Timedelta(days=950))
        if df is not None and len(df) > 20000:
            datos[m] = preparar(df, usu.get(m, (None, 0.0))[1] or float(df.close.median()) * 0.0004)
    fx = datos_fx.fx_15m("EUR/USD", log=lambda t: None)
    if fx is not None:
        datos["EUR/USD"] = preparar(fx, usu.get("EUR/USD", (None, 0.00012))[1] or 0.00012)
    for m, M in datos.items():
        examen(m, {m: M}, GRID, BASES, senales, CORTE, PIEZAS)
    print("\n━━━━━━━━ 🐢 PARTE 2 · EL SISTEMA ORIGINAL DE LAS TORTUGAS (diario, 2016 → hoy; examen 2023 → hoy) ━━━━━━━━")
    dd = {}
    for m, tk in DIARIO.items():
        d = bd.velas_yf(tk, "1d", desde=ahora - pd.Timedelta(days=3650))
        if d is not None and len(d) > 1000:
            if "volume" not in d:
                d["volume"] = 1.0
            dd[m] = preparar_d(d, float(d.close.median()) * 0.0002)
            print(f"  {m}: {len(d)} días desde {d.index[0]:%Y-%m-%d}", flush=True)
    piezas_t = ["entrada (días)", "salida (días)", "stop", "filtro EMA 200"]
    examen("CARTERA COMPLETA (como Dennis: todos los mercados a la vez)", dd, GRID_T, {"Tortugas tal cual": BASE_T},
           senales_t, CORTE_T, piezas_t)
    for m, M in dd.items():
        examen(m, {m: M}, GRID_T, {"Tortugas tal cual": BASE_T}, senales_t, CORTE_T, piezas_t, minimo=15)


if __name__ == "__main__":
    main()
