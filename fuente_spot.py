# -*- coding: utf-8 -*-
"""
💱 PRECIO COMO EL DEL BRÓKER (pedido 11-dic-2026: "mi bróker es Vantage y el que envía los mensajes es el bot, así que
arréglalo"). El oro del bot venía de PAXG (~22 USD por debajo del XAUUSD de Vantage) y la vela no era la misma.
Comparado con la vela de Vantage (11-dic, 18:00 UTC, máximo 3,726.99):
    Hyperliquid XYZ-GOLD   3,727.70  (+0.71)   ← la más parecida: perpetuo que sigue al oro al contado
    Bitget XAU/USDT        3,730.73  (+3.74)   ← respaldo
    PAXG / XAUT            ~3,705    (−20)     ← la de antes
    Yahoo GC=F (futuros)   3,749.40  (+22)
Aquí se bajan las velas de esa fuente para los AVISOS DE PATRONES (vela, precio y objetivos como en Vantage).
Si falla, el aviso sale con los datos de siempre y la nota de "usa las distancias".
"""
import time

import pandas as pd

# mercado → [(exchange de ccxt, símbolo), ...] en orden de preferencia
FUENTES = {
    "Oro (XAU)": [("hyperliquid", "XYZ-GOLD/USDC:USDC"), ("bitget", "XAU/USDT:USDT")],
    "Plata (XAG)": [("hyperliquid", "XYZ-SILVER/USDC:USDC")],   # solo para comparar la fuerza del oro (FIBO v6.1)
    # ⏱️ índices EN VIVO: Yahoo da los futuros con ~10 min de atraso (medido 11-dic-2026: la vela no llegaba a tiempo y no
    # se avisaba); Hyperliquid entrega la vela 5 s después del cierre. Se corre al contado con ajuste(base=...).
    "S&P 500": [("hyperliquid", "XYZ-SP500/USDC:USDC")],
    "NASDAQ 100": [("hyperliquid", "XYZ-XYZ100/USDC:USDC")],
}
NOMBRE = {"Oro (XAU)": "XAUUSD al contado"}
_CACHE = {}
_EX = {}


def _ex(nombre):
    if nombre not in _EX:
        import ccxt
        _EX[nombre] = getattr(ccxt, nombre)({"enableRateLimit": True})
    return _EX[nombre]


def velas(mercado, tf, n=1500, ahora=None):
    """DataFrame (open, high, low, close, volume) con índice UTC, solo velas CERRADAS, o None si no hay fuente."""
    if mercado not in FUENTES:
        return None
    ahora = pd.Timestamp(ahora or pd.Timestamp.now(tz="UTC"))
    ahora = ahora.tz_localize("UTC") if ahora.tzinfo is None else ahora
    paso = pd.Timedelta(tf)
    clave = (mercado, tf)
    ult_cierre = ahora.floor(tf.replace("m", "min"))
    if clave in _CACHE and _CACHE[clave][0] == ult_cierre and time.time() - _CACHE[clave][2] < 240:
        return _CACHE[clave][1]
    for ex_id, sym in FUENTES[mercado]:
        try:
            desde = int((ahora - n * paso).timestamp() * 1000)
            raw = _ex(ex_id).fetch_ohlcv(sym, tf, since=desde, limit=n)
            if not raw or len(raw) < 320:
                continue
            d = pd.DataFrame(raw, columns=["t", "open", "high", "low", "close", "volume"])
            d.index = pd.to_datetime(d.t, unit="ms", utc=True)
            d = d.drop(columns="t").astype(float)
            d = d[~d.index.duplicated(keep="last")].sort_index()
            d = d[d.index + paso <= ahora]                     # solo cerradas
            if d.empty or ahora - (d.index[-1] + paso) > 3 * paso:
                continue                                       # fuente atrasada: se prueba la siguiente
            _CACHE[clave] = (ult_cierre, d, time.time())
            return d
        except Exception as ex:  # noqa: BLE001
            print(f"  ! 💱 {mercado} {tf} {ex_id}: {str(ex)[:120]}", flush=True)
    return None


# ── 📈 ÍNDICES: el bot lee los FUTUROS (se mueven casi 24 h, igual que el CFD del bróker), pero el CFD del bróker cotiza
# al CONTADO. Comparado el 11-dic-2026: NASDAQ futuros +20 a +33 puntos sobre el contado, Dow +34, S&P +4 a +7.
# Solución: misma vela de los futuros (la forma no cambia) corrida por la diferencia futuro − contado medida en la
# última sesión de bolsa (cambia muy despacio: es el "valor justo" hasta el vencimiento).
CONTADO = {"NASDAQ 100": ("^NDX", "NQ=F"), "S&P 500": ("^GSPC", "ES=F"), "Dow Jones (US30)": ("^DJI", "YM=F"),
           "Russell 2000": ("^RUT", "RTY=F")}
_AJ = {}


def ajuste(mercado, ahora=None, base=None):
    """Puntos a SUMAR a los futuros (o a `base`, velas de 15m de otra fuente) para llevarlos al contado, o None."""
    if mercado not in CONTADO:
        return None
    clave = (mercado, base is not None)
    if clave in _AJ and time.time() - _AJ[clave][1] < 3600:
        return _AJ[clave][0]
    try:
        import ballena_dorada as bd
        cash_tk, fut_tk = CONTADO[mercado]
        desde = pd.Timestamp(ahora or pd.Timestamp.now(tz="UTC")) - pd.Timedelta(days=6)
        cash = bd.velas_yf(cash_tk, "15m", desde=desde)
        fut = base if base is not None else bd.velas_yf(fut_tk, "15m", desde=desde)
        if cash is None or fut is None or not len(cash) or not len(fut):
            return None
        corte = pd.Timestamp.now(tz="UTC") - pd.Timedelta(minutes=17)   # solo velas CERRADAS en las dos fuentes
        comun = cash.index.intersection(fut.index)
        comun = comun[comun <= corte]
        if len(comun) < 8:
            return None
        dif = (cash.loc[comun, "close"] - fut.loc[comun, "close"]).iloc[-26:]
        off = float(dif.median())
        _AJ[clave] = (off, time.time())
        return off
    except Exception as ex:  # noqa: BLE001
        print(f"  ! 💱 ajuste {mercado}: {str(ex)[:120]}", flush=True)
        return None


def correr(df, off):
    """Las mismas velas, corridas `off` puntos (open/high/low/close)."""
    if df is None:
        return None
    d = df.copy()
    for c in ("open", "high", "low", "close"):
        if c in d.columns:
            d[c] = d[c] + off
    return d
