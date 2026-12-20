"""Paso 4b: 10 senales al azar de DECIDIR (mezclando temporalidades). Imprime OHLC reconstruido con pandas desde 1m
(codigo distinto), entrada, SL, TP de V3 CONTRA y el recorrido minuto a minuto hasta la salida, para revisarlo a mano."""
import os, sys, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from comun import *

rng = np.random.default_rng(SEED)
tfs = [1, 3, 5, 15, 1, 3, 5, 15, 3, 15]
for i, tf in enumerate(tfs):
    m = MERCADOS[rng.integers(len(MERCADOS))]
    N = int(rng.choice(NS))
    d = pickle.load(open(f"{TRAB}/DECIDIR/{m}.pkl", "rb"))
    o = d["ops"][(N, tf, "V3", "CONTRA")]
    j = int(rng.integers(len(o["net"])))
    te = int(o["te"][j])
    z = np.load(f"{M1}/{m}.npz")
    t = z["t"]; a = np.searchsorted(t, te - (N + 2) * tf); b = np.searchsorted(t, te + 11 * tf)
    df = pd.DataFrame({k: z[k][a:b] for k in "ohlc"}, index=pd.to_datetime(t[a:b] * 60, unit="s"))
    bars = df.resample(f"{tf}min", origin="epoch").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
    bars["n_min"] = df.o.resample(f"{tf}min", origin="epoch").count()
    bars["color"] = np.sign(bars.c - bars.o).map({1: "VERDE", -1: "ROJA", 0: "doji"})
    ent = pd.Timestamp(te * 60, unit="s")
    print(f"\n=== Caso {i+1}: {m} {tf}m N={N}  entrada {ent}  e0(bid)={o['e0'][j]}  ATR=R={o['R'][j]:.6g}")
    print(bars[bars.index < ent + pd.Timedelta(minutes=tf)].tail(N + 2).to_string())
    print(f"  -> V3 CONTRA: neto={o['net'][j]:+.3f}R bruto={o['bruto'][j]:+.3f}R tipo={['tiempo','SL','TP'][o['tipo'][j]]} "
          f"coste={o['coste'][j]:.3f}R  spread={spread(m)}")
    w = df[(df.index >= ent) & (df.index < ent + pd.Timedelta(minutes=10 * tf))]
    w = w[w.index.hour * 60 + w.index.minute < 20 * 60 + 55]
    print("  minutos (bid) desde la entrada:")
    print(w.head(12 if tf > 1 else 10).to_string())
