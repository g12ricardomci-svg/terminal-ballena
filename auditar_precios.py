# -*- coding: utf-8 -*-
"""🔍 AUDITORÍA de precios, velas y patrones: ¿la vela que ve el bot es la misma que ve el bróker (CFD al contado)?
Para cada mercado compara, vela de 15m cerrada por vela cerrada (últimos días), la fuente del bot con una referencia
al contado: diferencia de precio, color de la vela y si sale el MISMO patrón. En índices prueba también el ajuste
futuros → contado medido el día anterior (fuera de muestra). No envía nada."""
import numpy as np
import pandas as pd
import yfinance as yf
import ccxt

import velas_japonesas as vj

hl = ccxt.hyperliquid({"enableRateLimit": True})
DESDE = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=6)


def yfd(tk):
    d = yf.download(tk, start=DESDE.to_pydatetime(), interval="15m", progress=False, auto_adjust=False,
                    multi_level_index=False)
    d.columns = [str(c).lower() for c in d.columns]
    d.index = pd.to_datetime(d.index, utc=True)
    return d[["open", "high", "low", "close"]].dropna()


def cxd(ex, sym):
    out, since = [], int(DESDE.timestamp() * 1000)
    while True:
        raw = ex.fetch_ohlcv(sym, "15m", since=since, limit=500)
        if not raw:
            break
        out += raw
        if len(raw) < 2 or raw[-1][0] <= since:
            break
        since = raw[-1][0] + 1
    d = pd.DataFrame(out, columns=["t", "open", "high", "low", "close", "volume"]).drop_duplicates("t")
    d.index = pd.to_datetime(d.t, unit="ms", utc=True)
    return d[["open", "high", "low", "close"]]


def cerradas(d):
    return d[d.index + pd.Timedelta(minutes=15) <= pd.Timestamp.now(tz="UTC") - pd.Timedelta(minutes=2)]


def patrones(d, idx):
    r = {}
    pos = {t: i for i, t in enumerate(d.index)}
    for t in idx:
        i = pos[t]
        if i < 40:
            continue
        p = vj.detectar(d.iloc[: i + 1])
        r[t] = p[0] if p and p[1] != 0 else None
    return r


def firmeza(bot, ref, comun, tols=(0.05, 0.1, 0.2)):
    """Para los patrones del bot (analizar, como el aviso): cuántos quedan si se exige que sean FIRMES y cuántos de
    esos ve igual la referencia."""
    pos_b = {t: i for i, t in enumerate(bot.index)}
    pos_r = {t: i for i, t in enumerate(ref.index)}
    filas = []
    for t in comun[-200:]:
        ib, ir = pos_b.get(t), pos_r.get(t)
        if ib is None or ir is None or ib < 40 or ir < 40:
            continue
        db, dr = bot.iloc[: ib + 1], ref.iloc[: ir + 1]
        P = vj.analizar(db)
        if not P or P["d"] == 0:
            continue
        Q = vj.analizar(dr)
        filas.append((db, P["nom"] == (Q["nom"] if Q else None)))
    if not filas:
        return
    base = sum(ok for _, ok in filas) / len(filas) * 100
    txt = [f"todos {len(filas)} → igual {base:.0f}%"]
    for tol in tols:
        k = [ok for db, ok in filas if vj.firme(db, tol) >= 1.0]
        txt.append(f"firmes ±{tol} ATR: {len(k)} → igual {sum(k) / max(len(k), 1) * 100:.0f}%")
    print("     🛡️ " + " · ".join(txt), flush=True)


def comparar(nombre, bot, ref, etiqueta, off_por_dia=False):
    bot, ref = cerradas(bot), cerradas(ref)
    comun = bot.index.intersection(ref.index)
    if len(comun) < 30:
        print(f"  {etiqueta}: pocas velas en común ({len(comun)})", flush=True)
        return
    b = bot.loc[comun].copy()
    if off_por_dia:                                     # ajuste fuera de muestra: diferencia mediana del día anterior
        dif = (ref.loc[comun, "close"] - b["close"])
        dia = dif.groupby(comun.date).median().shift(1)
        off = pd.Series(comun.date, index=comun).map(dia)
        ok = off.notna()
        comun = comun[ok.to_numpy()]
        b = b.loc[comun]
        for c in ("open", "high", "low", "close"):
            b[c] = b[c] + off[ok].to_numpy()
    r = ref.loc[comun]
    e = (b["close"] - r["close"])
    pct = (e / r["close"]).abs() * 100
    color = ((b.close > b.open) == (r.close > r.open)).mean() * 100
    # patrones: recalculados sobre la serie completa (con el mismo corrimiento si lo hay)
    bfull = bot.copy()
    if off_por_dia:
        bfull = bfull.loc[comun.min():]
        bfull = bfull.loc[bfull.index.isin(comun)].copy()
        for c in ("open", "high", "low", "close"):
            bfull[c] = b[c]
    pb = patrones(bfull, comun[-200:])
    pr = patrones(ref.loc[ref.index.isin(bfull.index)], comun[-200:])
    con = [t for t, v in pb.items() if v]
    igual = sum(1 for t in con if pr.get(t) == pb[t])
    mismo_lado = sum(1 for t in con if pr.get(t) and (("alcista" in pr[t]) == ("alcista" in pb[t])))
    print(f"  {etiqueta}: {len(comun)} velas · diferencia típica {e.abs().median():.5g} ({pct.median():.3f}%), "
          f"máx {e.abs().max():.5g} · mismo color {color:.0f}% · patrones del bot {len(con)}: el bróker ve el "
          f"MISMO {igual} ({igual / max(len(con), 1) * 100:.0f}%), al menos misma dirección {mismo_lado}", flush=True)
    firmeza(bfull, ref.loc[ref.index.isin(bfull.index)], comun)


def main():
    print("━━━ 🔍 AUDITORÍA DE PRECIOS, VELAS Y PATRONES (15m cerradas, últimos días) ━━━", flush=True)
    bn = ccxt.binance({"enableRateLimit": True})
    casos = [
        ("Oro (XAU)", lambda: cxd(hl, "XYZ-GOLD/USDC:USDC"), lambda: cxd(ccxt.bitget(), "XAU/USDT:USDT"),
         "bot (Hyperliquid XYZ-GOLD) vs Bitget XAU", False),
        ("EUR/USD", lambda: yfd("EURUSD=X"), lambda: cxd(hl, "XYZ-EUR/USDC:USDC"), "bot (Yahoo) vs XYZ-EUR", False),
        ("GBP/USD", lambda: yfd("GBPUSD=X"), lambda: cxd(hl, "XYZ-GBP/USDC:USDC"), "bot (Yahoo) vs XYZ-GBP", False),
        ("USD/JPY", lambda: yfd("JPY=X"), lambda: cxd(hl, "XYZ-JPY/USDC:USDC"), "bot (Yahoo) vs XYZ-JPY", False),
        ("Bitcoin", lambda: cxd(ccxt.okx(), "BTC/USDT"), lambda: cxd(hl, "BTC/USDC:USDC"), "bot (Binance) vs Hyperliquid", False),
        ("Ethereum", lambda: cxd(ccxt.okx(), "ETH/USDT"), lambda: cxd(hl, "ETH/USDC:USDC"), "bot (Binance) vs Hyperliquid", False),
    ]
    for m, fut, cash, hlx in (("NASDAQ 100", "NQ=F", "^NDX", "XYZ-XYZ100/USDC:USDC"), ("S&P 500", "ES=F", "^GSPC", "XYZ-SP500/USDC:USDC"),
                              ("Dow Jones (US30)", "YM=F", "^DJI", None), ("Russell 2000", "RTY=F", "^RUT", None)):
        casos.append((m, (lambda f=fut: yfd(f)), (lambda c=cash: yfd(c)), f"futuros SIN ajuste vs contado {cash}", False))
        casos.append((m, (lambda f=fut: yfd(f)), (lambda c=cash: yfd(c)), f"futuros CON ajuste del día anterior vs {cash}", True))
        if hlx:
            casos.append((m, (lambda f=fut: yfd(f)), (lambda s=hlx: cxd(hl, s)), f"futuros vs Hyperliquid {hlx.split('/')[0]}", False))
            casos.append((m, (lambda s=hlx: cxd(hl, s)), (lambda c=cash: yfd(c)), f"Hyperliquid {hlx.split('/')[0]} vs contado {cash}", False))
    cache = {}
    ult = None
    for m, fb, fr, et, aj in casos:
        if m != ult:
            print(f"\n▶ {m}", flush=True)
            ult = m
        try:
            comparar(m, fb(), fr(), et, aj)
        except Exception as ex:  # noqa: BLE001
            print(f"  {et}: error {str(ex)[:120]}", flush=True)


if __name__ == "__main__":
    main()
