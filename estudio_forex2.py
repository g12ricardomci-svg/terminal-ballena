# -*- coding: utf-8 -*-
"""
💱 FOREX 2 · ¿EL "CANSANCIO DIARIO A FAVOR DE LA TENDENCIA" ES REAL O SUERTE DE UN PAR? (usuario, 11-dic-2026: "Busca")
estudio_forex encontró que el IBS DIARIO a favor de la tendencia ganaba en el 100 % de sus hermanas en 6 de 7 pares.
Aquí se prueba SIN ELEGIR NADA:
  REGLA PRE-REGISTRADA (fijada antes de ver estos datos): IBS < 0,1 → comprar si la tendencia "triple" es alcista
  (IBS > 0,9 → vender si es bajista) · SL 2 ATR · TP 3R (el riesgo de O1).
  1. CARTERA de los 7 pares ya vistos · 3 periodos (lejano 2004-09, viejo 2010-19, ciego 2020-hoy)
  2. PARES NUEVOS que NUNCA se miraron (cruces + exóticos) → la prueba limpia: si gana ahí, no es suerte
  3. Todas las 8 hermanas (IBS 0,1/0,2 · triple / diaria+4H · 2 riesgos) en la cartera de pares nuevos, para ver
     que no depende de un ajuste fino
  4. Lo mismo con las otras familias de cansancio (Estocástico, RSI, Williams, Bollinger, cierres) en los pares nuevos
Costes al doble. Gemela al azar. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15
import estudio_retroceso as er

VISTOS = {"EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X", "AUD/USD": "AUDUSD=X", "USD/JPY": "JPY=X",
          "USD/CAD": "CAD=X", "USD/CHF": "CHF=X", "NZD/USD": "NZDUSD=X"}
NUEVOS = {"EUR/JPY": "EURJPY=X", "GBP/JPY": "GBPJPY=X", "EUR/GBP": "EURGBP=X", "AUD/JPY": "AUDJPY=X",
          "EUR/CHF": "EURCHF=X", "EUR/AUD": "EURAUD=X", "GBP/CHF": "GBPCHF=X", "CAD/JPY": "CADJPY=X",
          "AUD/NZD": "AUDNZD=X", "EUR/CAD": "EURCAD=X", "GBP/AUD": "GBPAUD=X", "NZD/JPY": "NZDJPY=X",
          "USD/MXN": "MXN=X", "USD/SGD": "SGD=X", "USD/NOK": "NOK=X", "USD/SEK": "SEK=X", "USD/ZAR": "ZAR=X"}
PERIODOS = [("PASADO lejano 2004-09", "2004-01-01", "2010-01-01"), ("VIEJO 2010-19", "2010-01-01", "2020-01-01"),
            ("CIEGO 2020-hoy", "2020-01-01", "2100-01-01")]
REGLA = ("IBS", 0.1, "triple", (2.0, 3.0))


def diario(t):
    import yfinance as yf

    import ballena_dorada as bd
    try:
        d = bd._limpiar_yf(yf.download(t, interval="1d", start="2003-06-01", progress=False, auto_adjust=False,
                                       threads=False))
    except Exception:  # noqa: BLE001
        return None
    if d is None or len(d) < 2000:
        return None
    return d[d.high > d.low]


def cortar(o, a, b):
    a, b = pd.Timestamp(a, tz="UTC"), pd.Timestamp(b, tz="UTC")
    return [x for x in o if a <= x[1] < b]


def lin(o):
    return e15.linea(o)


def bloque(titulo, datos, fam, p, tn, rg):
    o = []
    for m, M in datos.items():
        o += [(m,) + tuple(x) for x in er.ops(M, fam, p, tn, rg)]
    o.sort(key=lambda x: x[1])
    print(f"\n   {titulo} · {fam} {p} · {tn} · SL {rg[0]} ATR TP {rg[1]}R")
    for nom, a, b in PERIODOS:
        print(f"      {nom:<22} {lin(cortar(o, a, b))}")
    print(f"      {'TODO':<22} {lin(o)}")
    por_par = {m: np.mean([x[2] for x in o if x[0] == m] or [np.nan]) for m in datos}
    pos = sum(1 for v in por_par.values() if v == v and v > 0)
    print(f"      pares que ganan: {pos}/{len(por_par)} · " +
          " · ".join(f"{m} {v:+.2f}" for m, v in sorted(por_par.items(), key=lambda kv: -np.nan_to_num(kv[1]))))
    return o


def main():
    usu = {}
    try:
        from estudio_scalping import mercados_usuario
        usu = mercados_usuario()
    except Exception:  # noqa: BLE001
        pass
    vistos, nuevos = {}, {}
    for grupo, dic in ((vistos, VISTOS), (nuevos, NUEVOS)):
        for m, t in dic.items():
            d = diario(t)
            if d is None:
                print(f"  {m}: sin datos", flush=True)
                continue
            sp = usu.get(m, (None, None))[1] or 0.00025 * float(d.close.iloc[-1])   # spread prudente si no se conoce
            grupo[m] = er.preparar(d, sp)
            print(f"  {m}: {len(d)} velas diarias desde {d.index[0]:%Y-%m-%d}", flush=True)
    fam, p, tn, rg = REGLA
    print("\n━━━━━━━━ 1️⃣  REGLA PRE-REGISTRADA · CARTERA DE LOS 7 PARES YA VISTOS ━━━━━━━━")
    bloque("Pares vistos", vistos, fam, p, tn, rg)
    print("\n━━━━━━━━ 2️⃣  REGLA PRE-REGISTRADA · PARES NUEVOS (NUNCA MIRADOS) — LA PRUEBA LIMPIA ━━━━━━━━")
    bloque("Pares nuevos", nuevos, fam, p, tn, rg)
    print("\n━━━━━━━━ 3️⃣  LAS 8 HERMANAS DEL IBS · PARES NUEVOS ━━━━━━━━")
    for p_, tn_, rg_ in itertools.product(er.FAMS["IBS"], er.TENDS, er.RIESGOS):
        o = []
        for m, M in nuevos.items():
            o += [(m,) + tuple(x) for x in er.ops(M, "IBS", p_, tn_, rg_)]
        print(f"   IBS {p_} · {tn_:<12} · {rg_} → {lin(o)}")
    print("\n━━━━━━━━ 4️⃣  LAS OTRAS FAMILIAS DE CANSANCIO · PARES NUEVOS (mediana de hermanas y % que ganan) ━━━━━━━━")
    for f, params in er.FAMS.items():
        es = []
        for p_, tn_, rg_ in itertools.product(params, er.TENDS, er.RIESGOS):
            o = []
            for m, M in nuevos.items():
                o += [x[1] for x in er.ops(M, f, p_, tn_, rg_)]
            if len(o) >= 50:
                es.append(np.mean(o))
        if es:
            print(f"   {f:<28} hermanas ganan {np.mean(np.array(es) > 0) * 100:3.0f}% · mediana {np.median(es):+.3f}R · "
                  f"mejor {max(es):+.3f}R · peor {min(es):+.3f}R")
    print("\n━━━━━━━━ 5️⃣  REGLA PRE-REGISTRADA · TODOS LOS PARES JUNTOS ━━━━━━━━")
    bloque("Los 24 pares", {**vistos, **nuevos}, fam, p, tn, rg)


if __name__ == "__main__":
    main()
