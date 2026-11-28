# -*- coding: utf-8 -*-
"""
¿QUE OTROS MERCADOS SE ALINEAN A TU ESTRATEGIA? (rango de la vela madre + filtro Vantage 4H, 0,01 lotes)
Para cada mercado: SL tipico en $, % de senales cuyo SL cabe en $1, resultado, peor caida y si gana en las 2 mitades.
Valores aproximados de Vantage con 0,01 lotes (revisalos en MT5) y spreads tipicos de cuenta estandar.
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd

# nombre: (ticker Yahoo, simbolo exchange, $ por cada 1 de precio con 0,01 lotes, spread en precio)
CANDIDATOS = {
    "NASDAQ 100 (NAS100)": ("NQ=F", None, 0.01, 1.35),
    "Dow Jones (US30)": ("YM=F", None, 0.01, 2.0),
    "S&P 500 (US500)": ("ES=F", None, 0.01, 0.5),
    "DAX (GER40)": ("^GDAXI", None, 0.011, 1.2),
    "EUR/USD": ("EURUSD=X", None, 1000.0, 0.00012),
    "GBP/USD": ("GBPUSD=X", None, 1000.0, 0.00015),
    "USD/JPY": ("JPY=X", None, 6.45, 0.015),
    "GBP/JPY": ("GBPJPY=X", None, 6.45, 0.03),
    "Plata (XAG)": ("SI=F", None, 50.0, 0.025),
    "Oro (XAU)": ("GC=F", "PAXG/USDT", 1.0, 0.30),
    "Ethereum (ETH)": ("ETH-USD", "ETH/USDT", 0.01, 2.0),
    "Bitcoin (BTC)": ("BTC-USD", "BTC/USDT", 0.01, 20.0),
}
DIAS = {"5m": 30, "15m": 59, "1h": 365}


def datos(yf_t, ex, tf):
    desde = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=DIAS[tf])
    df = bd.velas_ccxt(ex, tf, desde=desde) if ex else None
    if df is None or len(df) < 500:
        df = bd.velas_yf(yf_t, tf, desde=desde)
    return df


def simular(df, valor, sp):
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    a = bd.atr(df).to_numpy()
    senal = bd.rango_madre(df)
    vdir = bd.vantage_series(df)["dir"].to_numpy()
    nv = bd.CONFIG["rm_velas"]
    ops, libre = [], 0
    for i in np.nonzero(senal)[0]:
        if i < max(libre, 15) or i + nv >= len(c):
            continue
        d, rev = int(np.sign(senal[i])), abs(senal[i]) == 2
        if vdir[i] != d:
            continue
        e, tp, sl = bd._plan_rango(o, h, l, c, a, i, d, rev)
        riesgo = abs(e - sl)
        if riesgo <= 0 or abs(tp - e) / riesgo < bd.CONFIG["rm_min_rr"]:
            continue
        res, fin = None, i + nv
        for k in range(i + 1, i + 1 + nv):
            if (l[k] <= sl) if d > 0 else (h[k] >= sl):
                res, fin = -riesgo, k
                break
            if (h[k] >= tp) if d > 0 else (l[k] <= tp):
                res, fin = abs(tp - e), k
                break
        if res is None:
            res = (c[i + nv] - e) * d
        ops.append(((res - sp) * valor, (riesgo + sp) * valor))
        libre = fin + 1
    return np.array(ops) if ops else np.zeros((0, 2))


def main():
    print(f"{'mercado':<22}{'tf':<5}{'ops':>5}{'SL típico':>11}{'cabe en $1':>12}{'resultado':>11}{'$/op':>8}"
          f"{'caída':>9}  mitades")
    resumen = []
    for nombre, (yf_t, ex, valor, sp) in CANDIDATOS.items():
        for tf in ("5m", "15m", "1h"):
            try:
                df = datos(yf_t, ex, tf)
                if df is None or len(df) < 500:
                    print(f"{nombre:<22}{tf:<5} sin datos")
                    continue
                df = bd.solo_cerradas(df, tf)
                t = simular(df, valor, sp)
            except Exception as e:
                print(f"{nombre:<22}{tf:<5} ERROR {e}")
                continue
            if len(t) < 10:
                print(f"{nombre:<22}{tf:<5} pocos casos ({len(t)})")
                continue
            usd, slu = t[:, 0], t[:, 1]
            m = len(usd) // 2
            eq = np.cumsum(usd)
            caida = float((np.maximum.accumulate(np.r_[0, eq])[1:] - eq).max())
            cabe = 100 * (slu <= 1.0).mean()
            ok = usd[:m].sum() > 0 and usd[m:].sum() > 0
            marca = "✅" if ok and cabe >= 50 else "🟡" if ok else "  "
            print(f"{marca}{nombre:<20}{tf:<5}{len(usd):>5}{np.median(slu):>10.2f}${cabe:>10.0f}%{usd.sum():>+10.2f}$"
                  f"{usd.mean():>+7.2f}${caida:>8.2f}$  {usd[:m].sum():+.2f}/{usd[m:].sum():+.2f}")
            resumen.append((nombre, tf, ok, cabe, usd.sum(), caida))
    print("\n✅ = gana en las 2 mitades Y el SL cabe en $1 la mayoria de las veces · 🟡 = gana pero el SL no cabe en $1")


if __name__ == "__main__":
    main()
