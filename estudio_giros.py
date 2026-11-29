# -*- coding: utf-8 -*-
"""
PIVOTES DE GIRO (swing low / swing high) - deteccion, confirmacion y medicion con datos reales (no envia nada)
==========================================================================================================
COMPRA (la venta es el espejo):
  1) GIRO: una vela marca el minimo de las ultimas 30 velas y queda como minimo de 3 velas a cada lado (fractal)
  2) CONFIRMACION (cambio de estructura): en las 15 velas siguientes una vela CIERRA sobre el maximo de las 5
     velas anteriores al giro (el ultimo maximo de la bajada) -> entrada al cierre de esa vela
  3) SL bajo el minimo del giro (+0,1 ATR) · TP a 1R / 2R / 3R · maximo 30 velas · spread de Vantage
Variantes: base · +barrido (el giro perforo el minimo anterior = toma de liquidez) · +Vantage (a favor del voto 4H)
Medicion: cuantas veces llego a 1R, 2R y 3R, recorrido tipico (en R) y SL tipico en $ con 0,01 lotes.
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd

MERC = {"BTC/USD": ("BTC-USD", "BTC/USDT", 0.01, 20.0), "NASDAQ 100": ("NQ=F", None, 0.01, 1.35),
        "XAU/USD (Oro)": ("GC=F", "PAXG/USDT", 1.0, 0.30), "Dow Jones (US30)": ("YM=F", None, 0.01, 2.0)}
DIAS = {"5m": 30, "15m": 59, "1h": 365}
K, VENTANA, CONF, PREV, NV = 3, 30, 15, 5, 30


def giros(df, d):
    """Lista de (i_giro, t_confirmacion, entrada, sl, barrido) para compras (d=1) o ventas (d=-1)."""
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    if d < 0:
        h, l, c = -l, -h, -c
    a = bd.atr(df).to_numpy()
    n = len(c)
    out = []
    for j in range(VENTANA, n - K - 1):
        if l[j] != l[j - VENTANA:j + 1].min() or l[j] != l[j - K:j + K + 1].min():
            continue
        lh = h[j - PREV:j].max()
        prev_low = l[j - VENTANA:j - K].min()
        barrido = l[j] < prev_low
        for t in range(j + K, min(j + CONF + 1, n)):
            if l[t] < l[j]:
                break                                                   # el giro se rompio
            if c[t] > lh:
                e = c[t]
                sl = l[j] - 0.1 * a[t]
                out.append((j, t, e * (1 if d > 0 else -1), sl * (1 if d > 0 else -1), barrido))
                break
    return out


def medir(df, casos, d, valor, sp, vdir=None, filtro_v=False, solo_barrido=False):
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    filas = []
    libre = 0
    for j, t, e, sl, barr in casos:
        if t < libre or t + NV >= len(c):
            continue
        if solo_barrido and not barr:
            continue
        if filtro_v and vdir[t] != d:
            continue
        r = abs(e - sl)
        if r <= 0:
            continue
        H, L = h[t + 1:t + 1 + NV], l[t + 1:t + 1 + NV]
        fav = np.maximum.accumulate((H - e) if d > 0 else (e - L)) / r
        adv = np.maximum.accumulate((e - L) if d > 0 else (H - e)) / r
        t_sl = int(np.argmax(adv >= 1)) if (adv >= 1).any() else 10 ** 6
        res = {}
        for rr in (1, 2, 3):
            t_tp = int(np.argmax(fav >= rr)) if (fav >= rr).any() else 10 ** 6
            if t_sl < NV and t_sl <= t_tp:
                R = -1.0
            elif t_tp < NV:
                R = float(rr)
            else:
                R = (c[t + NV] - e) * d / r
            res[rr] = R - sp / r
        filas.append({"r1": res[1], "r2": res[2], "r3": res[3], "mfe": fav.max(), "sl_usd": (r + sp) * valor,
                      "usd_per_r": r * valor, "llega1": (fav >= 1).any() and t_sl >= int(np.argmax(fav >= 1)),
                      "llega2": (fav >= 2).any(), "llega3": (fav >= 3).any()})
        libre = t + 1
    return pd.DataFrame(filas)


def main():
    for nombre, (yf_t, ex, valor, sp) in MERC.items():
        for tf in ("5m", "15m", "1h"):
            desde = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=DIAS[tf])
            df = bd.velas_ccxt(ex, tf, desde=desde) if ex else None
            if df is None or len(df) < 500:
                df = bd.velas_yf(yf_t, tf, desde=desde)
            if df is None or len(df) < 500:
                print(f"\n{nombre} {tf}: sin datos")
                continue
            df = bd.solo_cerradas(df, tf)
            vdir = bd.vantage_series(df)["dir"].to_numpy()
            print(f"\n===== {nombre} {tf} · {len(df)} velas · {df.index[0]:%Y-%m-%d} -> {df.index[-1]:%Y-%m-%d} =====")
            for d, lado in ((1, "COMPRA (giro en piso)"), (-1, "VENTA (giro en techo)")):
                casos = giros(df, d)
                for nom, kw in (("base", {}), ("+ barrido", {"solo_barrido": True}),
                                ("+ Vantage", {"filtro_v": True}), ("+ barrido + Vantage",
                                                                    {"solo_barrido": True, "filtro_v": True})):
                    m = medir(df, casos, d, valor, sp, vdir, **kw)
                    if len(m) < 10:
                        print(f"  {lado:<22} {nom:<20} pocos casos ({len(m)})")
                        continue
                    mid = len(m) // 2
                    linea = []
                    for rr in (1, 2, 3):
                        col = m[f"r{rr}"] * m["usd_per_r"]
                        ok = "✅" if col.iloc[:mid].sum() > 0 and col.iloc[mid:].sum() > 0 else "  "
                        linea.append(f"{ok}TP{rr}R {col.sum():+7.2f}$")
                    print(f"  {lado:<22} {nom:<20} {len(m):>4} giros · " + " · ".join(linea)
                          + f" · llegó a 1R {100 * m['llega1'].mean():.0f}% 2R {100 * m['llega2'].mean():.0f}% "
                          f"3R {100 * m['llega3'].mean():.0f}% · recorrido típico {m['mfe'].median():.1f}R · "
                          f"SL típico {m['sl_usd'].median():.2f}$")


if __name__ == "__main__":
    main()
