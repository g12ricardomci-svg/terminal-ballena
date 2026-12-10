# -*- coding: utf-8 -*-
"""
💱 15m LARGOS DE FOREX para los laboratorios (10-dic-2026, pedido del usuario: "aplícalo al Forex, los pares que me
gustan"). Yahoo solo da ~59 días de 15m de divisas: no alcanza para un examen. Aquí se buscan años de 15m en las
plataformas que cotizan pares de divisas (Bitstamp, Kraken, OKX, Bybit, KuCoin, Binance) y CADA fuente se VALIDA contra
el precio real de Yahoo en 1H (correlación de los retornos por hora). Solo se usa si se parece de verdad (≥ 0,8).
"""
import numpy as np
import pandas as pd

PARES = {
    "EUR/USD": ("EURUSD=X", [("bitstamp", "EUR/USD"), ("kraken", "EUR/USD"), ("okx", "EUR/USDT"), ("bybit", "EUR/USDT"),
                             ("kucoin", "EUR/USDT"), ("binance", "EUR/USDT")], False),
    "GBP/USD": ("GBPUSD=X", [("bitstamp", "GBP/USD"), ("kraken", "GBP/USD"), ("okx", "GBP/USDT"), ("bybit", "GBP/USDT"),
                             ("binance", "GBP/USDT")], False),
    "AUD/USD": ("AUDUSD=X", [("kraken", "AUD/USD"), ("bitstamp", "AUD/USD"), ("okx", "AUD/USDT"), ("binance", "AUD/USDT")], False),
    "USD/JPY": ("JPY=X", [("kraken", "USD/JPY"), ("bitstamp", "USD/JPY"), ("okx", "JPY/USDT")], False),
    "USD/CAD": ("CAD=X", [("kraken", "USD/CAD"), ("bitstamp", "USD/CAD")], False),
    "USD/CHF": ("CHF=X", [("kraken", "USD/CHF"), ("bitstamp", "USD/CHF")], False),
    "NZD/USD": ("NZDUSD=X", [("kraken", "NZD/USD"), ("bitstamp", "NZD/USD")], False),
}


def _bajar(ex_nombre, simbolo, tf, desde):
    import ccxt
    ex = getattr(ccxt, ex_nombre)({"enableRateLimit": True, "timeout": 20000})
    ex.load_markets()
    if simbolo not in ex.markets:
        return None
    partes, t = [], int(desde.timestamp() * 1000)
    for _ in range(600):
        raw = ex.fetch_ohlcv(simbolo, tf, since=t, limit=1000)
        if not raw:
            break
        partes.append(raw)
        if raw[-1][0] + 1 <= t:
            break
        t = raw[-1][0] + 1
        if len(raw) < 2:
            break
    if not partes:
        return None
    d = pd.DataFrame([x for p in partes for x in p], columns=["t", "open", "high", "low", "close", "volume"])
    d.index = pd.to_datetime(d.t, unit="ms", utc=True)
    d = d[~d.index.duplicated()].sort_index().drop(columns="t").astype(float)
    return d


def fx_15m(par, dias=950, log=print):
    """15m largos y VALIDADOS de un par de divisas, o None."""
    import ballena_dorada as bd
    yf_t, fuentes, _ = PARES[par]
    ahora = pd.Timestamp.now(tz="UTC")
    ref = bd.velas_yf(yf_t, "1h", desde=ahora - pd.Timedelta(days=700))
    mejor = None
    for ex_n, sim in fuentes:
        try:
            d = _bajar(ex_n, sim, "15m", ahora - pd.Timedelta(days=dias))
        except Exception as e:  # noqa: BLE001
            log(f"    {par} · {ex_n} {sim}: {type(e).__name__}")
            continue
        if d is None or len(d) < 20000:
            log(f"    {par} · {ex_n} {sim}: {0 if d is None else len(d)} velas (pocas)")
            continue
        if sim.startswith("JPY/"):                       # JPY/USDT → USD/JPY
            d = pd.DataFrame({"open": 1 / d.open, "high": 1 / d.low, "low": 1 / d.high, "close": 1 / d.close,
                              "volume": d.volume}, index=d.index)
        corr = np.nan
        if ref is not None and len(ref) > 500:
            h = d.close.resample("1h").last().dropna()
            r1 = np.log(h).diff()
            r2 = np.log(ref.close).diff()
            j = pd.concat([r1, r2], axis=1, join="inner").dropna()
            j = j[(j.abs() < 0.02).all(1)]
            corr = j.corr().iloc[0, 1] if len(j) > 300 else np.nan
        log(f"    {par} · {ex_n} {sim}: {len(d)} velas desde {d.index[0]:%Y-%m-%d} · se parece a Yahoo {corr:.2f}")
        if corr == corr and corr >= 0.8 and (mejor is None or len(d) > len(mejor[0])):
            mejor = (d, f"{ex_n} {sim}", corr)
    if mejor is None:
        log(f"  {par}: ❌ sin 15m largos validados")
        return None
    log(f"  {par}: ✅ {mejor[1]} · {len(mejor[0])} velas · correlación con Yahoo {mejor[2]:.2f}")
    return mejor[0]
