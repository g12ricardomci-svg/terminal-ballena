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


# ── DUKASCOPY (12-dic-2026, pedido: "busca los datos en los otros pares") ────────────────────────────────────────
# Dukascopy (banco suizo) publica gratis las velas REALES de 1 minuto de cada par, un archivo por día. De ahí salen los
# 15m y 5m de los 7 pares. Igual que las demás fuentes, se valida contra Yahoo 1H antes de usarse.
DUKAS = {"EUR/USD": ("EURUSD", 1e5), "GBP/USD": ("GBPUSD", 1e5), "AUD/USD": ("AUDUSD", 1e5),
         "USD/JPY": ("USDJPY", 1e3), "USD/CAD": ("USDCAD", 1e5), "USD/CHF": ("USDCHF", 1e5),
         "NZD/USD": ("NZDUSD", 1e5)}


def _dukas_dia(sim, punto, dia):
    import lzma
    import struct
    import time
    import urllib.request
    url = (f"https://datafeed.dukascopy.com/datafeed/{sim}/{dia.year}/{dia.month - 1:02d}/{dia.day:02d}/"
           "BID_candles_min_1.bi5")
    for intento in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}),
                                        timeout=30) as r:
                raw = r.read()
            break
        except Exception as e:  # noqa: BLE001
            if getattr(e, "code", None) == 404:
                return None
            time.sleep(2 + 3 * intento)          # Dukascopy limita las descargas rápidas: paciencia
    else:
        return None
    if not raw:
        return None
    b = lzma.decompress(raw)
    n = len(b) // 24
    if n == 0:
        return None
    a = np.array(struct.unpack(">" + "iiiiif" * n, b[:n * 24]), dtype=float).reshape(n, 6)
    t0 = pd.Timestamp(dia.year, dia.month, dia.day, tz="UTC")
    d = pd.DataFrame({"open": a[:, 1] / punto, "high": a[:, 4] / punto, "low": a[:, 3] / punto,
                      "close": a[:, 2] / punto, "volume": a[:, 5]},
                     index=t0 + pd.to_timedelta(a[:, 0].astype(int), unit="s"))
    return d[d.volume > 0]                    # minutos sin operaciones (fin de semana) fuera


def dukas_1m(par, desde, hasta=None, log=print):
    from concurrent.futures import ThreadPoolExecutor
    sim, punto = DUKAS[par]
    hasta = hasta or pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=1)
    dias = [x for x in pd.date_range(desde.normalize(), hasta, freq="D") if x.weekday() != 5]   # sábado no hay
    with ThreadPoolExecutor(4) as ex:
        todas = list(ex.map(lambda x: _dukas_dia(sim, punto, x), dias))
    falta = [x for x, p in zip(dias, todas) if (p is None or not len(p)) and x.weekday() < 5
             and not (x.month == 1 and x.day == 1) and not (x.month == 12 and x.day == 25)]
    log(f"    {par} · dukascopy: {len(dias) - len(falta)}/{len(dias)} días bajados · faltan {len(falta)} días hábiles")
    partes = [p for p in todas if p is not None and len(p)]
    if not partes:
        log(f"    {par} · dukascopy: 0 días")
        return None
    d = pd.concat(partes).sort_index()
    return d[~d.index.duplicated()]


def _rs(d, tf):
    return d.resample(tf, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def fx_dukas(par, desde, log=print):
    """(15m, 5m) REALES de Dukascopy validados contra Yahoo 1H, o (None, None)."""
    import os
    import ballena_dorada as bd
    cache = os.environ.get("FX_CACHE")
    arch = os.path.join(cache, DUKAS[par][0] + ".pkl") if cache else None
    if arch and os.path.exists(arch):                 # ya bajado por el trabajo de descarga (un par por máquina)
        d15, d5 = pd.read_pickle(arch)
        log(f"  {par}: ✅ dukascopy (bajado aparte) · {len(d15)} velas 15m / {len(d5)} 5m")
        return d15, d5
    try:
        m1 = dukas_1m(par, desde, log=log)
    except Exception as e:  # noqa: BLE001
        log(f"  {par}: ❌ dukascopy {type(e).__name__}: {e}")
        return None, None
    if m1 is None or len(m1) < 50000:
        log(f"  {par}: ❌ dukascopy pocas velas ({0 if m1 is None else len(m1)})")
        return None, None
    d15, d5 = _rs(m1, "15min"), _rs(m1, "5min")
    corr, nivel = np.nan, np.nan
    try:
        ref = bd.velas_yf(PARES[par][0], "1h", desde=desde)
        if ref is not None and len(ref) > 500:
            h = d15.close.resample("1h").last().dropna()
            j = pd.concat([np.log(h).diff(), np.log(ref.close).diff()], axis=1, join="inner").dropna()
            j = j[(j.abs() < 0.02).all(1)]
            corr = j.corr().iloc[0, 1] if len(j) > 300 else np.nan
            nivel = float(d15.close.median() / ref.close.median())
    except Exception as e:  # noqa: BLE001
        log(f"    {par} · Yahoo para validar: {type(e).__name__}")
    log(f"    {par} · dukascopy: {len(d15)} velas 15m / {len(d5)} 5m desde {d15.index[0]:%Y-%m-%d} · "
        f"se parece a Yahoo {corr:.2f} · nivel de precio {nivel:.3f}")
    if not (corr == corr and corr >= 0.8 and 0.97 < nivel < 1.03):
        log(f"  {par}: ❌ dukascopy no pasa la validación")
        return None, None
    log(f"  {par}: ✅ dukascopy · {len(d15)} velas · correlación con Yahoo {corr:.2f}")
    return d15, d5
