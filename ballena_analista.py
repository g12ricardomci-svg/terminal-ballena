# -*- coding: utf-8 -*-
"""
🐋📊 BALLENA ANALISTA · lectura de mercado al estilo de las mesas cuantitativas
==============================================================================
No busca una sola senal: LEE el mercado como un analista de un fondo y lo resume en un mensaje de Telegram.

  1) REGIMEN: tendencia, rango o transicion (ADX 4H, eficiencia de Kaufman y "memoria" del precio con el
     cociente de varianzas de Lo-MacKinlay: > 1 las subidas siguen, < 1 el precio vuelve a su media).
  2) VOLATILIDAD: percentil del ATR contra el ultimo ano y COMPRESION de Bollinger en 4H (se viene movimiento).
  3) TENDENCIA multi-temporalidad (1H, 4H, 1D contra su EMA 50) y MOMENTUM de series de tiempo de 20 y 60
     dias medido en desviaciones (time-series momentum, Moskowitz-Ooi-Pedersen / AQR).
  4) ESTIRAMIENTO: cuantas desviaciones esta el precio de su media de 4H (riesgo de agotamiento).
  5) INTERMERCADO: VIX (miedo), dolar (DXY), bono a 10 anos y NASDAQ para Bitcoin, con su correlacion real
     de los ultimos 60 dias.
  6) ESTACIONALIDAD HORARIA: cuanto se mueve normalmente la proxima hora y si tiene sesgo comprobado.
  7) MODELO CUANTITATIVO: regresion logistica con 13 rasgos que aprende de 1 ano de velas de 1H y se prueba
     en walk-forward (siempre con datos que no vio). Solo opina si demostro ventaja fuera de muestra.
  8) NIVELES (pivotes, maximo/minimo de ayer y de la semana, VWAP del dia y POC del perfil de volumen),
     ESCENARIO PRINCIPAL y ALTERNO, y que estrategia de la Ballena Dorada encaja hoy.

  9) LA JEFA (24/7 segun el mercado abierto): cada 5 minutos pregunta a TODAS las ballenas (Dorada, Riki CRT,
     EMAs, Pips CRT, Rango CRT y Liquidez), cruza sus senales con la lectura del mercado y manda SOLO la mejor
     decision. DECIDE ELLA con todo lo que lee (las ballenas solo suman o restan 8 puntos cada una): opera cuando
     su score llega a +-25 y el grafico de 15M da el momento. Una operacion a la vez y aviso de TP o SL.
 10) NOTICIAS EN TIEMPO REAL: calendario economico (noticias de alto impacto: no opera 15 min antes y despues),
     titulares del mundo (Google News y Yahoo Finance) con su sentimiento por mercado como un voto mas, y aviso
     de NOTICIA IMPORTANTE (Fed, guerra, aranceles, ETF, hackeos...).
 12) MAS LECTURAS: estructura del VIX (1 mes vs 3 meses), indice de miedo y codicia (acciones y cripto),
     derivados de Bitcoin (funding, interes abierto, largos/cortos), las 6 gigantes del NASDAQ y su calendario de
     resultados, el informe COT de la CFTC (que hacen los grandes especuladores) y el bono a 2 anos (la Fed).
 13) APRENDE DE SUS RESULTADOS: cada fuente que acierta gana peso y la que falla lo pierde (y los domingos te
     cuenta lo que aprendio).
 11) CRECER EL CAPITAL: lleva tu capital con cada resultado, calcula los lotes con el 2 % de riesgo (interes
     compuesto: al crecer la cuenta crecen los lotes) y para el dia tras 3 stops.

Uso:  python ballena_analista.py                       -> imprime la lectura (no envia nada)
      python ballena_analista.py --enviar              -> la manda al Telegram de la Ballena Dorada
      python ballena_analista.py --jefa --minutos 330  -> la jefa en bucle (GitHub Actions)
Herramienta educativa, no es asesoria financiera.
"""
import argparse
import importlib
import json
import os
import re
import time
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

import ballena_dorada as bd
import sombra_ballenas as sombra

NY = bd.NY
HORIZONTE = 4                    # el modelo predice si en 4 velas de 1H el precio estara mas arriba
ENCABEZADO = "🐋📊 BALLENA ANALISTA"

# nombre: (nombre en Ballena Dorada o None, Yahoo, exchange, familia)
MERCADOS = {
    "Oro (XAU)": ("XAU/USD (Oro)", "GC=F", "PAXG/USDT", "oro"),
    "NASDAQ 100": ("NASDAQ 100", "NQ=F", None, "indice"),
    "Dow Jones (US30)": ("Dow Jones (US30)", "YM=F", None, "indice"),
    "S&P 500": (None, "ES=F", None, "indice"),
    "DAX (GER40)": (None, "^GDAXI", None, "indice"),
    "Bitcoin": ("BTC/USD", "BTC-USD", "BTC/USDT", "cripto"),
    "EUR/USD": (None, "EURUSD=X", None, "forex"),
    "GBP/USD": (None, "GBPUSD=X", None, "forex"),
    "USD/JPY": (None, "JPY=X", None, "forex"),
    "USD/CAD": (None, "CAD=X", None, "forex"),
    "AUD/USD": (None, "AUDUSD=X", None, "forex"),
    "Plata (XAG)": (None, "SI=F", None, "oro"),
    "Petróleo WTI": (None, "CL=F", None, "energia"),
}
# mercados que SOLO usa el ⭐ COMBO (no entran en las operaciones normales de la jefa)
COMBO_EXTRA = {"Russell 2000": (None, "RTY=F", None, "indice")}
# 🧭 Mercados de la brujula que elige Riki (avisos por Telegram). Ethereum solo existe aqui.
BRUJULA_EXTRA = {"Ethereum": (None, "ETH-USD", "ETH/USDT", "cripto"), "FTSE 100 (UK100)": (None, "^FTSE", None, "indice"),
                 "NZD/USD": (None, "NZDUSD=X", None, "forex"), "USD/CHF": (None, "CHF=X", None, "forex")}
BRUJULA_MERCADOS = ["EUR/USD", "Bitcoin", "USD/CAD", "Oro (XAU)", "S&P 500", "Dow Jones (US30)", "FTSE 100 (UK100)", "Ethereum", "GBP/USD", "USD/JPY",
                    "AUD/USD", "NZD/USD", "USD/CHF", "NASDAQ 100", "Plata (XAG)", "Petróleo WTI"]
# 🐋🔬 BALLENA ESCÁNER (pedido del usuario, 10-dic-2026): analiza TODOS los mercados del bot (los 18).
ESCANER_MERCADOS = list(dict.fromkeys(BRUJULA_MERCADOS + list(MERCADOS) + list(COMBO_EXTRA) + list(BRUJULA_EXTRA)))
# 🔕 Pedido del usuario (10-dic-2026): el Ballena Escáner ya no lee Petróleo, Plata ni Russell (para volver: vaciar la lista)
# 🔕 Pedido del usuario (11-dic-2026): fuera también Dow, DAX y FTSE (sus datos gratis llegan 10-15 min tarde)
ESCANER_FUERA = ["Petróleo WTI", "Plata (XAG)", "Russell 2000", "Dow Jones (US30)", "DAX (GER40)", "FTSE 100 (UK100)"]
ESCANER_MERCADOS = [m for m in ESCANER_MERCADOS if m not in ESCANER_FUERA]
# mercados que la Ballena Dorada no tenia: se le agregan para que tambien opine en ellos
EXTRA_DORADA = {"Russell 2000": {"tipo": "indice", "yf": "RTY=F", "spread": 0.4, "valor": 0.01},   # US2000 en Vantage
                "S&P 500": {"tipo": "indice", "yf": "ES=F", "spread": 0.5, "valor": 0.01},
                "DAX (GER40)": {"tipo": "indice", "yf": "^GDAXI", "spread": 1.2, "valor": 0.011},
                # 0,01 lotes = 1.000 EUR: 1 pip (0,0001) = $0,10 · spread Vantage Standard ~1,3 pips
                "EUR/USD": {"tipo": "forex", "yf": "EURUSD=X", "spread": 0.00013, "valor": 1000.0},
                # 0,01 lotes = 1.000 unidades de la primera moneda; "valor" = $ por 1,0 de movimiento del precio
                "GBP/USD": {"tipo": "forex", "yf": "GBPUSD=X", "spread": 0.00015, "valor": 1000.0},
                "AUD/USD": {"tipo": "forex", "yf": "AUDUSD=X", "spread": 0.00015, "valor": 1000.0},
                "USD/JPY": {"tipo": "forex", "yf": "JPY=X", "spread": 0.015, "valor": 6.7},      # 1.000 JPY ≈ $6,7
                "USD/CAD": {"tipo": "forex", "yf": "CAD=X", "spread": 0.0002, "valor": 730.0},   # 1.000 CAD ≈ $730
                "NZD/USD": {"tipo": "forex", "yf": "NZDUSD=X", "spread": 0.0002, "valor": 1000.0},
                "USD/CHF": {"tipo": "forex", "yf": "CHF=X", "spread": 0.0002, "valor": 1250.0},  # 1.000 CHF ≈ $1.250
                # plata: 0,01 lotes = 50 onzas (Vantage 1 lote = 5.000 oz) · petroleo: 0,01 lotes = 10 barriles
                "Plata (XAG)": {"tipo": "oro", "yf": "SI=F", "spread": 0.03, "valor": 50.0},
                "Petróleo WTI": {"tipo": "energia", "yf": "CL=F", "spread": 0.03, "valor": 10.0}}
EXTERNOS = {"VIX": "^VIX", "DXY": "DX-Y.NYB", "BONO10": "^TNX", "NAS": "NQ=F", "CRUDO": "CL=F"}
FRED_BONO2 = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2"
FRED_REAL10 = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFII10"   # rendimiento REAL a 10 anos (TIPS)
TESORO_URL = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
              "{anio}/all?type=daily_treasury_yield_curve&field_tdr_date_value={anio}&page&_format=csv")
# cada impulsor: (clave, signo esperado: +1 el mercado sube cuando sube el impulsor, -1 al reves, nombre)
IMPULSORES = {
    "oro": [("DXY", -1, "Dólar (DXY)"), ("BONO10", -1, "Bono 10 años"), ("BONO2", -1, "Bono 2 años (Fed)"),
            ("VIX", +1, "VIX (miedo)")],
    "indice": [("VIX", -1, "VIX (miedo)"), ("BONO10", -1, "Bono 10 años"), ("BONO2", -1, "Bono 2 años (Fed)"),
               ("DXY", -1, "Dólar (DXY)")],
    # el euro sube cuando bajan las tasas de EE. UU. y cuando hay calma (el dolar es refugio)
    "forex": [("BONO2", -1, "Bono 2 años (Fed)"), ("BONO10", -1, "Bono 10 años"), ("VIX", -1, "VIX (miedo)"),
              ("NAS", +1, "NASDAQ (apetito por riesgo)")],
    "cripto": [("NAS", +1, "NASDAQ"), ("DXY", -1, "Dólar (DXY)"), ("VIX", -1, "VIX (miedo)"),
               ("BONO2", -1, "Bono 2 años (Fed)")],
    "energia": [("DXY", -1, "Dólar (DXY)"), ("NAS", +1, "NASDAQ (apetito por riesgo)"), ("VIX", -1, "VIX (miedo)")],
    # pares con impulsores propios (si el mercado tiene los suyos, mandan sobre los de su familia)
    "GBP/USD": [("DXY", -1, "Dólar (DXY)"), ("BONO2", -1, "Bono 2 años (Fed)"), ("VIX", -1, "VIX (miedo)")],
    "AUD/USD": [("DXY", -1, "Dólar (DXY)"), ("NAS", +1, "NASDAQ (apetito por riesgo)"), ("VIX", -1, "VIX (miedo)")],
    "USD/JPY": [("BONO10", +1, "Bono 10 años"), ("BONO2", +1, "Bono 2 años (Fed)"),
                ("VIX", -1, "VIX (miedo: el yen es refugio)"), ("NAS", +1, "NASDAQ (apetito por riesgo)")],
    "USD/CAD": [("DXY", +1, "Dólar (DXY)"), ("CRUDO", -1, "Petróleo (el CAD sube con él)"), ("VIX", +1, "VIX (miedo)")],
}
OHLCV = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}


# ----------------------------------------------------------------- 1) REGIMEN
def eficiencia(c, n=20):
    """Eficiencia de Kaufman: recorrido neto / recorrido total (1 = linea recta, 0 = ruido)."""
    c = np.asarray(c, float)[-(n + 1):]
    total = np.abs(np.diff(c)).sum()
    return float(abs(c[-1] - c[0]) / total) if total > 0 else 0.0


def cociente_varianzas(c, q=8, n=1000):
    """Lo-MacKinlay: var(retornos de q velas) / (q * var(1 vela)). > 1 tendencia (memoria), < 1 vuelve a la media."""
    r = np.diff(np.log(np.asarray(c, float)[-(n + 1):]))
    if len(r) < 4 * q:
        return 1.0
    rq = np.convolve(r, np.ones(q), "valid")
    v1 = r.var()
    return float(rq.var() / (q * v1)) if v1 > 0 else 1.0


def regimen(h1):
    h4 = bd.mayor(h1, "4h", OHLCV).dropna()
    a = float(bd.adx(h4).iloc[-1]) if len(h4) > 40 else 0.0
    er = eficiencia(h4["close"], 20) if len(h4) > 21 else 0.0
    vr = cociente_varianzas(h1["close"])
    if a >= 25 and er >= 0.25:
        tipo = "TENDENCIA"
    elif a < 20 or er < 0.12:
        tipo = "RANGO"
    else:
        tipo = "TRANSICIÓN"
    return {"tipo": tipo, "adx": a, "er": er, "vr": vr}


# ----------------------------------------------------------------- 2) VOLATILIDAD
def percentil(serie, valor):
    s = np.asarray(serie, float)
    s = s[np.isfinite(s)]
    return float(100 * (s < valor).mean()) if len(s) else 50.0


def volatilidad(h1):
    a = bd.atr(h1)
    atrp = (a / h1["close"]).to_numpy()
    p = percentil(atrp[-2000:], atrp[-1])
    h4 = bd.mayor(h1, "4h", OHLCV).dropna()
    c4 = h4["close"]
    ancho = (4 * c4.rolling(20).std() / c4.rolling(20).mean()).to_numpy()
    pc = percentil(ancho[-500:], ancho[-1]) if np.isfinite(ancho[-1]) else 50.0
    nivel = "muy baja" if p < 15 else "baja" if p < 35 else "normal" if p < 70 else "alta" if p < 90 else "muy alta"
    return {"percentil": p, "nivel": nivel, "compresion": pc < 15, "pct_ancho": pc, "atr": float(a.iloc[-1])}


# ----------------------------------------------------------------- 3-4) TENDENCIA, MOMENTUM, ESTIRAMIENTO
def momentum_z(cierres_diarios, dias):
    """Retorno de N dias dividido por la volatilidad esperada en esos N dias (en desviaciones)."""
    c = np.asarray(cierres_diarios, float)
    if len(c) <= max(dias, 60):
        return 0.0
    r = np.diff(np.log(c))
    vol = r[-120:].std() * np.sqrt(dias)
    return float(np.log(c[-1] / c[-1 - dias]) / vol) if vol > 0 else 0.0


def tendencias(h1, diario):
    h4 = bd.mayor(h1, "4h", OHLCV).dropna()
    out = {}
    for nombre, df in (("1H", h1), ("4H", h4), ("1D", diario)):
        if df is None or len(df) < 60:
            out[nombre] = 0
            continue
        c = df["close"]
        out[nombre] = int(np.sign(c.iloc[-1] - bd.ema(c, 50).iloc[-1]))
    cd = diario["close"] if diario is not None else pd.Series(dtype=float)
    c4 = h4["close"]
    z4 = float((c4.iloc[-1] - c4.rolling(20).mean().iloc[-1]) / c4.rolling(20).std().iloc[-1]) if len(c4) > 21 else 0.0
    return {"tf": out, "mom20": momentum_z(cd, 20), "mom60": momentum_z(cd, 60), "z4h": z4 if np.isfinite(z4) else 0.0}


# ----------------------------------------------------------------- 5) INTERMERCADO
def intermercado(familia, diario, ext):
    """Que dicen los impulsores del mercado (cambio de 5 dias) y su correlacion real de 60 dias."""
    out = []
    if not ext or diario is None or len(diario) < 70:
        return out
    rm = np.log(diario["close"]).diff()
    rm.index = rm.index.tz_convert(NY).normalize().tz_localize(None) if rm.index.tz is not None else rm.index.normalize()
    rm = rm.groupby(level=0).last()
    for clave, signo, nombre in IMPULSORES[familia]:
        s = ext.get(clave)
        if s is None or len(s) < 70:
            continue
        c = s["close"]
        cambio = float(c.iloc[-1] - c.iloc[-6]) if clave.startswith("BONO") else float(100 * (c.iloc[-1] / c.iloc[-6] - 1))
        ri = (c.diff() if clave.startswith("BONO") else np.log(c).diff())
        ri.index = ri.index.tz_convert(NY).normalize().tz_localize(None) if ri.index.tz is not None else ri.index.normalize()
        ri = ri.groupby(level=0).last()
        j = pd.concat([rm, ri], axis=1, join="inner").dropna().iloc[-60:]
        corr = float(j.iloc[:, 0].corr(j.iloc[:, 1])) if len(j) > 20 else 0.0
        umbral = 0.03 if clave.startswith("BONO") else 0.5
        favor = int(np.sign(cambio) * signo) if abs(cambio) >= umbral else 0
        out.append({"clave": clave, "nombre": nombre, "nivel": float(c.iloc[-1]), "cambio": cambio,
                    "favorece": favor, "corr": corr if np.isfinite(corr) else 0.0})
    return out


def texto_vix(v):
    return "calma" if v < 15 else "normal" if v < 20 else "nervios" if v < 30 else "pánico"


# ----------------------------------------------------------------- 6) ESTACIONALIDAD HORARIA
def estacionalidad(h1, horas=3):
    a = bd.atr(h1).shift(1)
    hr = h1.index.tz_convert(NY).hour
    t = pd.DataFrame({"h": hr, "rango": (h1["high"] - h1["low"]) / a, "ret": (h1["close"] - h1["open"]) / a}).dropna()
    t = t.iloc[-24 * 300:]
    g = t.groupby("h")
    rango = g["rango"].mean()
    media, desv, n = g["ret"].mean(), g["ret"].std(), g["ret"].count()
    base = float(rango.mean()) if len(rango) else 1.0
    siguiente = (h1.index[-1] + pd.Timedelta(hours=1)).tz_convert(NY).hour
    out = []
    for k in range(horas):
        h = (siguiente + k) % 24
        if h not in rango.index:
            continue
        tstat = float(media[h] / (desv[h] / np.sqrt(n[h]))) if desv[h] > 0 and n[h] > 30 else 0.0
        out.append({"hora": h, "x": float(rango[h] / base) if base > 0 else 1.0,
                    "sesgo": int(np.sign(media[h])) if abs(tstat) >= 2.5 else 0, "t": tstat,
                    "mas_movida": h == int(rango.idxmax())})
    return out


# ----------------------------------------------------------------- 7) MODELO CUANTITATIVO
def rasgos(h1):
    c, a = h1["close"], bd.atr(h1)
    lc = np.log(c)
    vol = lc.diff().rolling(100).std()
    F = pd.DataFrame(index=h1.index)
    for k in (1, 4, 24, 120):
        F[f"r{k}"] = (lc - lc.shift(k)) / (vol * np.sqrt(k))
    F["z20"] = (c - c.rolling(20).mean()) / c.rolling(20).std()
    F["rsi"] = (bd.rsi(c) - 50) / 50
    F["adx"] = bd.adx(h1) / 50
    camino = c.diff().abs().rolling(20).sum()
    F["er"] = (c - c.shift(20)).abs() / camino
    F["ema"] = (c - bd.ema(c, 200)) / a
    F["atrp"] = a / a.rolling(500, min_periods=100).mean()
    hr = h1.index.tz_convert(NY).hour
    F["hs"], F["hc"] = np.sin(2 * np.pi * hr / 24), np.cos(2 * np.pi * hr / 24)
    F["vant"] = bd.vantage_series(h1)["dir"].astype(float)
    return F.replace([np.inf, -np.inf], np.nan).clip(-5, 5)


def objetivo(h1, horizonte=HORIZONTE):
    c = h1["close"]
    fut = c.shift(-horizonte)
    return (fut > c).astype(float).where(fut.notna())


def _sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def ajustar_logistica(X, y, l2=1.0, iteraciones=300, paso=0.5):
    w, b = np.zeros(X.shape[1]), 0.0
    n = len(y)
    for _ in range(iteraciones):
        g = _sig(X @ w + b) - y
        w -= paso * (X.T @ g / n + l2 * w / n)
        b -= paso * g.mean()
    return w, b


def walk_forward(F, y, pliegues=5, separacion=HORIZONTE):
    """Entrena con el pasado, prueba en el bloque siguiente que NO vio (con separacion para no espiar)."""
    ok = F.notna().all(axis=1) & y.notna()
    X, Y = F[ok].to_numpy(float), y[ok].to_numpy(float)
    n = len(X)
    if n < 600:
        return {"n": 0, "acierto": 0.5, "base": 0.5, "z": 0.0, "ventaja": False}
    ini = n // 2
    paso = (n - ini) // pliegues
    aciertos, base = [], []
    for k in range(pliegues):
        a, b = ini + k * paso, (ini + (k + 1) * paso if k < pliegues - 1 else n)
        tr = slice(0, a - separacion)
        mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
        w, b0 = ajustar_logistica((X[tr] - mu) / sd, Y[tr])
        p = _sig(((X[a:b] - mu) / sd) @ w + b0)
        aciertos.extend((p > 0.5) == (Y[a:b] == 1))
        base.extend(Y[a:b] == (Y[tr].mean() >= 0.5))
    m = len(aciertos)
    acierto, ref = float(np.mean(aciertos)), float(np.mean(base))
    z = (acierto - 0.5) / np.sqrt(0.25 / (m / separacion))      # muestras efectivas: las etiquetas se solapan
    return {"n": m, "acierto": acierto, "base": ref, "z": float(z),
            "ventaja": bool(acierto >= 0.52 and acierto - ref >= 0.01 and z >= 2.0)}


def modelo(h1):
    F, y = rasgos(h1), objetivo(h1)
    wf = walk_forward(F, y)
    ok = F.notna().all(axis=1) & y.notna()
    prob = 0.5
    if ok.sum() >= 600 and F.iloc[-1].notna().all():
        X, Y = F[ok].to_numpy(float), y[ok].to_numpy(float)
        mu, sd = X.mean(0), X.std(0) + 1e-9
        w, b = ajustar_logistica((X - mu) / sd, Y)
        prob = float(_sig(((F.iloc[-1].to_numpy(float) - mu) / sd) @ w + b))
    return {**wf, "prob": prob}


# ----------------------------------------------------------------- 8) NIVELES
def niveles(h1):
    d = bd.mayor(h1, "1D", OHLCV).dropna()
    precio = float(h1["close"].iloc[-1])
    lv = []
    if len(d) >= 2:
        lv += [("máx. de ayer", float(d["high"].iloc[-2])), ("mín. de ayer", float(d["low"].iloc[-2]))]
    if len(d) >= 6:
        lv += [("máx. semana", float(d["high"].iloc[-6:-1].max())), ("mín. semana", float(d["low"].iloc[-6:-1].min()))]
    p = bd.pivotes(h1)
    if p:
        lv += [(k, float(v)) for k, v in p.items()]
    tp = (h1["high"] + h1["low"] + h1["close"]) / 3
    v = h1["volume"]
    hoy = h1.index >= d.index[-1] if len(d) else np.zeros(len(h1), bool)
    if v[hoy].sum() > 0:
        lv.append(("VWAP de hoy", float((tp[hoy] * v[hoy]).sum() / v[hoy].sum())))
    ult = h1.index >= (d.index[-5] if len(d) >= 5 else h1.index[0])
    if v[ult].sum() > 0:
        x, w = tp[ult].to_numpy(), v[ult].to_numpy()
        hist, bordes = np.histogram(x, bins=40, weights=w)
        k = int(np.argmax(hist))
        lv.append(("POC 5 días", float((bordes[k] + bordes[k + 1]) / 2)))
    a = float(bd.atr(h1).iloc[-1])

    def juntar(lista):
        out = []
        for nombre, x in lista:
            if out and abs(out[-1][1] - x) < 0.3 * a:
                out[-1] = (out[-1][0] + " + " + nombre, out[-1][1])
            else:
                out.append((nombre, x))
        return out
    arriba = juntar(sorted([z for z in lv if z[1] > precio], key=lambda z: z[1]))[:3]
    abajo = juntar(sorted([z for z in lv if z[1] < precio], key=lambda z: -z[1]))[:3]
    return {"precio": precio, "resistencias": arriba, "soportes": abajo}


# ----------------------------------------------------------------- SINTESIS
def puntuar_votos(detalle, pesos=None):
    """Score de -100 a +100 con los votos (fuente, direccion, peso) y los pesos aprendidos de cada fuente."""
    pesos = pesos or {}
    total = sum(p * pesos.get(f, 1.0) for f, _, p in detalle)
    return 100 * sum(d * p * pesos.get(f, 1.0) for f, d, p in detalle) / total if total else 0.0


def sesgo(tend, inter, mod, reg, noticias=None, analistas=None, extras=None, pesos=None):
    votos = []                                          # (fuente, direccion, peso)
    if noticias and noticias.get("dir"):
        votos.append(("noticias", noticias["dir"], 1.0))
    if analistas and analistas.get("dir"):
        votos.append(("páginas de trading", analistas["dir"], 1.0))
    for tf, peso in (("1D", 2.0), ("4H", 1.5), ("1H", 1.0)):
        votos.append((f"tendencia {tf}", tend["tf"].get(tf, 0), peso))
    for nombre, m in (("momentum 20d", tend["mom20"]), ("momentum 60d", tend["mom60"])):
        votos.append((nombre, int(np.sign(m)) if abs(m) >= 0.5 else 0, 1.0))
    for x in inter:
        votos.append((x.get("nombre", x.get("clave", "intermercado")), x["favorece"], 0.75))
    if mod["ventaja"] and abs(mod["prob"] - 0.5) >= 0.03:
        votos.append(("modelo", 1 if mod["prob"] > 0.5 else -1, 2.0))
    if tend["z4h"] >= 2:
        votos.append(("estiramiento", -1, 1.0 if reg["tipo"] != "TENDENCIA" else 0.5))
    elif tend["z4h"] <= -2:
        votos.append(("estiramiento", 1, 1.0 if reg["tipo"] != "TENDENCIA" else 0.5))
    for x in extras or []:
        if x.get("dir"):
            votos.append((x["fuente"], x["dir"], x.get("peso", 1.0)))
    score = puntuar_votos(votos, pesos)
    con = [d for _, d, _ in votos if d != 0]
    acuerdo = sum(1 for d in con if d == np.sign(score)) if score else 0
    etiqueta = ("ALCISTA FUERTE 🟢🟢" if score >= 50 else "ALCISTA 🟢" if score >= 20 else
                "BAJISTA FUERTE 🔴🔴" if score <= -50 else "BAJISTA 🔴" if score <= -20 else "NEUTRAL ⚪")
    return {"score": score, "etiqueta": etiqueta, "dir": int(np.sign(score)) if abs(score) >= 20 else 0,
            "acuerdo": acuerdo, "votos": len(con), "detalle": votos}


def estrategia_que_encaja(reg, vol, s):
    flecha = "▲" if s["dir"] > 0 else "▼" if s["dir"] < 0 else ""
    if vol["compresion"]:
        return "espera la RUPTURA de la compresión y súmate con el pivote o el giro en esa dirección"
    if reg["tipo"] == "TENDENCIA" and s["dir"]:
        return f"giros y rechazos de pivote A FAVOR de la tendencia ({flecha}); evita ir en contra"
    if reg["tipo"] == "RANGO":
        return "rango de la vela madre (el precio vuelve a los extremos); no persigas rupturas"
    return "pocas operaciones: solo las señales de la Ballena Dorada que coincidan con el sesgo" + (f" ({flecha})" if flecha else "")


def escenarios(niv, s):
    r, sp = niv["resistencias"], niv["soportes"]
    f = bd.fmt
    if s["dir"] >= 0 and r and sp:
        principal = f"mientras se mantenga sobre {f(sp[0][1])} ({sp[0][0]}), buscar {f(r[0][1])} ({r[0][0]})" + (
            f" y luego {f(r[1][1])}" if len(r) > 1 else "")
        alterno = f"si pierde {f(sp[0][1])}, puede bajar a {f(sp[1][1])} ({sp[1][0]})" if len(sp) > 1 else \
            f"si pierde {f(sp[0][1])}, el sesgo se anula"
    elif r and sp:
        principal = f"mientras siga bajo {f(r[0][1])} ({r[0][0]}), buscar {f(sp[0][1])} ({sp[0][0]})" + (
            f" y luego {f(sp[1][1])}" if len(sp) > 1 else "")
        alterno = f"si supera {f(r[0][1])}, puede subir a {f(r[1][1])} ({r[1][0]})" if len(r) > 1 else \
            f"si supera {f(r[0][1])}, el sesgo se anula"
    else:
        principal, alterno = "sin niveles cercanos claros", "-"
    if s["dir"] == 0:
        principal = "NEUTRAL: esperar a que rompa " + (f"{f(r[0][1])} o {f(sp[0][1])}" if r and sp else "un nivel")
    return principal, alterno


def leer(nombre, h1, diario, ext, familia, noticias=None, eventos=None, analistas=None, extras=None):
    reg, vol = regimen(h1), volatilidad(h1)
    tend = tendencias(h1, diario)
    inter = intermercado(nombre if nombre in IMPULSORES else familia, diario, ext)
    mod = modelo(h1)
    s = sesgo(tend, inter, mod, reg, noticias, analistas, extras)
    niv = niveles(h1)
    return {"nombre": nombre, "familia": familia, "vela": h1.index[-1], "reg": reg, "vol": vol, "tend": tend,
            "inter": inter, "hora": estacionalidad(h1), "mod": mod, "sesgo": s, "niv": niv,
            "escenarios": escenarios(niv, s), "estrategia": estrategia_que_encaja(reg, vol, s),
            "noticias": noticias, "analistas": analistas, "extras": extras or [], "proxima": noticia_cerca(nombre, eventos or [], h1.index[-1] + pd.Timedelta(hours=1))[1]}


# ----------------------------------------------------------------- MENSAJE
def _cuando(ts):
    n = pd.Timestamp(ts).tz_convert(NY)
    return f"{['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom'][n.weekday()]} {n:%H:%M}"


def _fl(d):
    return "▲" if d > 0 else "▼" if d < 0 else "·"


def texto(L):
    f = bd.fmt
    reg, vol, tend, mod, s, niv = L["reg"], L["vol"], L["tend"], L["mod"], L["sesgo"], L["niv"]
    hora = (L["vela"] + pd.Timedelta(hours=1)).tz_convert(NY)
    memoria = "las subidas/bajadas siguen" if reg["vr"] > 1.05 else "vuelve a su media" if reg["vr"] < 0.95 else "neutral"
    dia = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"][hora.weekday()]
    li = [f"📊 {L['nombre']} · lectura {dia} {hora:%d/%m %H:%M} NY",
          f"Precio {f(niv['precio'])}",
          f"🧭 SESGO: {s['etiqueta']} (score {s['score']:+.0f} · {s['acuerdo']} de {s['votos']} señales de acuerdo)",
          "",
          f"1) Régimen: {reg['tipo']} (ADX 4H {reg['adx']:.0f} · eficiencia {reg['er']:.2f} · memoria {reg['vr']:.2f} = {memoria})",
          f"2) Volatilidad: {vol['nivel']} (percentil {vol['percentil']:.0f} del año)"
          + (" · ⚡ COMPRESIÓN en 4H: se viene un movimiento fuerte" if vol["compresion"] else ""),
          f"3) Tendencia: 1D {_fl(tend['tf']['1D'])} · 4H {_fl(tend['tf']['4H'])} · 1H {_fl(tend['tf']['1H'])} · "
          f"momentum 20d {tend['mom20']:+.1f}σ · 60d {tend['mom60']:+.1f}σ"]
    z = tend["z4h"]
    li.append(f"4) Estiramiento: {z:+.1f}σ de su media 4H" + (
        " (muy estirado: cuidado con perseguir)" if abs(z) >= 2 else " (sano)"))
    if L["inter"]:
        partes = []
        for x in L["inter"]:
            niv_txt = f"{x['nivel']:.1f} ({texto_vix(x['nivel'])})" if x["clave"] == "VIX" else (
                f"{x['nivel']:.2f}%" if x["clave"].startswith("BONO") else f(x["nivel"]))
            cam = f"{x['cambio']:+.2f}" if x["clave"].startswith("BONO") else f"{x['cambio']:+.1f}%"
            partes.append(f"{x['nombre']} {niv_txt}, 5d {cam} → {'favorece ' + _fl(x['favorece']) if x['favorece'] else 'sin efecto'}"
                          f" (correl. 60d {x['corr']:+.2f})")
        li.append("5) Intermercado: " + " · ".join(partes))
    if L["hora"]:
        partes = []
        for x in L["hora"]:
            t = f"{x['hora']:02d}h {x['x']:.1f}× lo normal"
            if x["mas_movida"]:
                t += " (la más movida del día)"
            if x["sesgo"]:
                t += f" sesgo {_fl(x['sesgo'])}"
            partes.append(t)
        li.append("6) Próximas horas: " + " · ".join(partes))
    if mod["n"]:
        li.append(f"7) Modelo cuantitativo (1 año, probado sin ver el futuro): {100 * mod['acierto']:.1f}% de aciertos "
                  f"vs {100 * mod['base']:.1f}% base → " + (
                      f"ventaja ✅ · ahora: {100 * mod['prob']:.0f}% de que suba en {HORIZONTE}h" if mod["ventaja"]
                      else "sin ventaja demostrada (no opina)"))
    nt = L.get("noticias")
    if nt and nt["n"]:
        li.append(f"8) Noticias (últimas 12 h, {nt['n']} titulares): {nt['alcistas']} alcistas · {nt['bajistas']} bajistas → "
                  + (f"favorecen {_fl(nt['dir'])}" if nt["dir"] else "sin dirección clara"))
        for p, tit in nt["destacados"]:
            li.append(f"   {'🟢' if p > 0 else '🔴'} {tit[:110]}")
    an = L.get("analistas")
    if an and an["n"]:
        li.append(f"9) Páginas de trading y analistas (24 h, {an['n']} artículos): {an['alcistas']} alcistas · "
                  f"{an['bajistas']} bajistas → " + (f"favorecen {_fl(an['dir'])}" if an["dir"] else "sin dirección clara"))
        for p, tit in an["destacados"][:2]:
            li.append(f"   {'🟢' if p > 0 else '🔴'} {tit[:110]}")
    if L.get("extras"):
        li.append("10) Más lecturas:")
        for x in L["extras"]:
            li.append(f"   {_fl(x.get('dir', 0))} {x['texto']}")
    if L.get("proxima"):
        e = L["proxima"]
        li.append(f"📅 Próxima noticia fuerte: {e['titulo']} ({e['pais']}) {_cuando(e['hora'])} NY")
    li.append("")
    li.append("🧱 Resistencias: " + (" · ".join(f"{n} {f(x)}" for n, x in niv["resistencias"]) or "-"))
    li.append("🧱 Soportes: " + (" · ".join(f"{n} {f(x)}" for n, x in niv["soportes"]) or "-"))
    li.append(f"🎯 Escenario principal: {L['escenarios'][0]}")
    li.append(f"🔁 Escenario alterno: {L['escenarios'][1]}")
    li.append(f"🐋 Qué encaja hoy: {L['estrategia']}")
    li.append("Herramienta educativa, no es asesoría.")
    return "\n".join(li)


# ----------------------------------------------------------------- DATOS Y EJECUCION
def _diario(ticker, dias=800):
    return bd.velas_yf(ticker, "1d", desde=datetime.now(bd.UTC) - timedelta(days=dias))


def bono2():
    """Rendimiento del bono del Tesoro a 2 anos (diario): el que mejor refleja lo que se espera de la Fed.
    Primero FRED; si no responde, la tabla oficial del Tesoro de EE. UU."""
    import io
    try:
        r = _get(FRED_BONO2, timeout=10)
        d = pd.read_csv(io.StringIO(r.text))
        d.columns = ["fecha", "close"]
    except Exception:
        partes = []
        for anio in (datetime.now().year - 1, datetime.now().year):
            r = _get(TESORO_URL.format(anio=anio), timeout=20)
            x = pd.read_csv(io.StringIO(r.text))
            partes.append(x[["Date", "2 Yr"]].rename(columns={"Date": "fecha", "2 Yr": "close"}))
        d = pd.concat(partes)
    d["close"] = pd.to_numeric(d["close"], errors="coerce")
    d.index = pd.to_datetime(d["fecha"]).dt.tz_localize("UTC")
    return d.dropna(subset=["close"]).sort_index().tail(800)[["close"]]


def rendimiento_real():
    """Bono a 10 anos protegido contra la inflacion (TIPS): el impulsor clasico del oro (World Gold Council).
    Si el rendimiento real baja, guardar oro cuesta menos y el oro tiende a subir."""
    import io
    try:
        d = pd.read_csv(io.StringIO(_get(FRED_REAL10, timeout=10).text))
        d.columns = ["fecha", "v"]
    except Exception:                                          # FRED no responde: tabla oficial del Tesoro
        partes = []
        for anio in (datetime.now().year - 1, datetime.now().year):
            x = pd.read_csv(io.StringIO(_get(TESORO_URL.format(anio=anio).replace(
                "daily_treasury_yield_curve", "daily_treasury_real_yield_curve"), timeout=20).text))
            col = next(c for c in x.columns if c.strip().upper() == "10 YR")
            partes.append(x[["Date", col]].rename(columns={"Date": "fecha", col: "v"}))
        d = pd.concat(partes)
    d["v"] = pd.to_numeric(d["v"], errors="coerce")
    d = d.dropna().assign(t=lambda x: pd.to_datetime(x["fecha"])).sort_values("t")
    v = d["v"]
    return {"nivel": float(v.iloc[-1]), "cambio5d": float(v.iloc[-1] - v.iloc[-6]), "fecha": str(d["fecha"].iloc[-1])}


def cargar_externos():
    ext = {k: _diario(t) for k, t in EXTERNOS.items()}
    try:
        ext["BONO2"] = bono2()
    except Exception as e:
        print(f"  ! bono 2 años: {e}", flush=True)
    return ext


def registrar(nombre):
    """El nombre del mercado en la Ballena Dorada (lo agrega si no lo tenia)."""
    ref, yf_t, ex, familia = {**BRUJULA_EXTRA, **COMBO_EXTRA, **MERCADOS}[nombre]
    clave = ref or nombre
    if clave not in bd.MERCADOS:
        x = EXTRA_DORADA.get(clave, {"tipo": familia, "yf": yf_t, "spread": 0.0, "valor": 0.01})
        bd.MERCADOS[clave] = {"tipo": x["tipo"], "yf": x["yf"], "spread": x["spread"], **({"ccxt": ex} if ex else {})}
        bd.CONFIG["valor_001"].setdefault(clave, x["valor"])
    return clave


def cargar(nombre):
    clave = registrar(nombre)
    h1 = bd.solo_cerradas(bd.historial(clave, "1h"), "1h")
    return h1, _diario(MERCADOS[nombre][1])


# ----------------------------------------------------------------- 10) NOTICIAS EN TIEMPO REAL
CALENDARIO_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
BUSQUEDAS = {"Oro (XAU)": "gold price", "NASDAQ 100": "Nasdaq stocks", "Dow Jones (US30)": "Dow Jones",
             "S&P 500": "S&P 500 stocks", "DAX (GER40)": "DAX German stocks", "Bitcoin": "bitcoin price",
             "EUR/USD": "EUR/USD euro dollar", "GBP/USD": "GBP/USD pound sterling",
             "USD/JPY": "USD/JPY yen dollar", "USD/CAD": "USD/CAD canadian dollar loonie",
             "AUD/USD": "AUD/USD australian dollar", "Plata (XAG)": "silver price", "Petróleo WTI": "crude oil price WTI"}
YAHOO = {"Oro (XAU)": "GC=F", "NASDAQ 100": "^NDX", "Dow Jones (US30)": "^DJI", "S&P 500": "^GSPC",
         "DAX (GER40)": "^GDAXI", "Bitcoin": "BTC-USD", "EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X",
         "USD/JPY": "JPY=X", "USD/CAD": "CAD=X", "AUD/USD": "AUDUSD=X", "Plata (XAG)": "SI=F", "Petróleo WTI": "CL=F"}
PAISES = {"DAX (GER40)": ("USD", "EUR"), "EUR/USD": ("USD", "EUR"), "GBP/USD": ("USD", "GBP"),
          "USD/JPY": ("USD", "JPY"), "USD/CAD": ("USD", "CAD"), "AUD/USD": ("USD", "AUD", "CNY")}
# la otra moneda de cada par (regex) y si sube el par cuando sube ella (+1) o al reves (-1)
MONEDA_PAR = {"EUR/USD": (r"\b(euro|eur|ecb|eurozone|lagarde)\b", 1),
              "GBP/USD": (r"\b(pound|sterling|gbp|boe|bank of england|cable)\b", 1),
              "AUD/USD": (r"\b(aussie|australian|aud|rba)\b", 1),
              "USD/JPY": (r"\b(yen|jpy|boj|bank of japan)\b", -1),
              "USD/CAD": (r"\b(loonie|canadian dollar|cad|boc|bank of canada)\b", -1)}
METAL = {"Oro (XAU)": r"\b(gold|bullion|xau)\b", "Plata (XAG)": r"\b(silver|xag)\b"}
P_CRUDO_ALC = re.compile(r"opec\+? .*(cut|curb|reduce)|supply (cut|disruption)|(inventor(y|ies)|stockpiles?) "
                         r"(draw|fall|drop|decline)|sanctions? on .*oil|pipeline (attack|outage)", re.I)
P_CRUDO_BAJ = re.compile(r"opec\+? .*(raise|boost|increase|hike) (output|production)|(inventor(y|ies)|stockpiles?) "
                         r"(build|rise|jump|swell)|demand (worries|concerns|slump)", re.I)
ALCISTAS = ["surge", "soar", "rally", "rallies", "jump", "gain", "record high", "all-time high", "beat", "rate cut",
            "cuts rates", "dovish", "easing", "stimulus", "approve", "approval", "inflow", "upgrade", "rebound",
            "bullish", "climb", "rise", "rose", "higher", "optimism", "deal reached", "ceasefire", "boom",
            "sube", "suben", "dispara", "récord", "repunta", "alza"]
BAJISTAS = ["plunge", "tumble", "slump", "drop", "fall", "fell", "sell-off", "selloff", "crash", "miss", "rate hike",
            "hikes rates", "hawkish", "tightening", "recession", "tariff", "ban", "hack", "hacker", "outflow",
            "downgrade", "bearish", "slide", "sink", "sank", "lower", "fear", "lawsuit", "bankrupt", "bankruptcy",
            "war", "attack", "crisis", "cae", "caen", "desploma", "hunde", "pánico"]
REFUGIO = ["war", "attack", "fear", "crisis", "recession", "tension", "conflict", "rate cut", "cuts rates", "dovish",
           "weak dollar", "dollar falls", "guerra"]                           # suben el oro aunque asusten a la bolsa
FUERTES = ["federal reserve", "fed", "fomc", "powell", "rate decision", "cpi", "inflation", "nonfarm", "payrolls",
           "war", "invasion", "tariff", "etf", "hack", "hacker", "bankrupt", "bankruptcy", "default", "emergency",
           "sanction", "opec", "attack"]


def _patron(palabras):
    """Palabras COMPLETAS (con plural y tiempos: falls, fell, rallied...), nunca dentro de otra (war != Warren)."""
    alt = "|".join(re.escape(w) for w in sorted(palabras, key=len, reverse=True))
    return re.compile(r"(?<![\w])(?:" + alt + r")(?:s|es|ed|d|ing|ies|ied)?(?![\w])", re.IGNORECASE)


P_ALC, P_BAJ, P_REF, P_FUE = (_patron(x) for x in (ALCISTAS, BAJISTAS, REFUGIO, FUERTES))


def _get(url, timeout=12):
    return bd.requests.get(url, timeout=timeout, headers={"User-Agent": "Mozilla/5.0 (ballena-analista)"})


def calendario(_c={"t": 0.0, "d": []}):
    """Noticias de ALTO impacto de la semana (cache de 1 hora): [{titulo, pais, hora UTC, previsto, anterior}]."""
    if time.time() - _c["t"] < 3600:
        return _c["d"]
    try:
        r = _get(CALENDARIO_URL)
        ev = []
        for x in r.json() if r.ok else []:
            if str(x.get("impact", "")).lower() != "high":
                continue
            try:
                h = pd.Timestamp(x["date"]).tz_convert("UTC")
            except Exception:
                continue
            ev.append({"titulo": x.get("title", ""), "pais": x.get("country", ""), "hora": h,
                       "previsto": x.get("forecast", ""), "anterior": x.get("previous", "")})
        _c["d"], _c["t"] = ev, time.time()
    except Exception as e:
        print(f"  ! calendario: {e}", flush=True)
        _c["t"] = time.time() - 3000
    return _c["d"]


def noticia_cerca(nombre, eventos, ahora=None, antes=15, despues=15):
    """El evento de alto impacto dentro de la ventana de bloqueo (o None) y el proximo evento."""
    ahora = pd.Timestamp(ahora or datetime.now(bd.UTC))
    ahora = ahora.tz_localize("UTC") if ahora.tzinfo is None else ahora.tz_convert("UTC")
    paises = PAISES.get(nombre, ("USD",))
    mios = sorted([e for e in eventos if e["pais"] in paises], key=lambda e: e["hora"])
    bloqueo = next((e for e in mios if -pd.Timedelta(minutes=despues) <= e["hora"] - ahora <= pd.Timedelta(minutes=antes)), None)
    proximo = next((e for e in mios if e["hora"] > ahora), None)
    return bloqueo, proximo


def _rss(url):
    import xml.etree.ElementTree as ET
    try:
        r = _get(url)
        if not r.ok:
            return []
        out = []
        for it in ET.fromstring(r.content).iter("item"):
            titulo = (it.findtext("title") or "").strip()
            try:
                h = pd.Timestamp(it.findtext("pubDate")).tz_convert("UTC")
            except Exception:
                h = pd.Timestamp.now("UTC")
            out.append({"titulo": titulo, "hora": h, "link": it.findtext("link") or ""})
        return out
    except Exception:
        return []


P_RECORTE = re.compile(r"\b(cuts? (interest )?rates?|rate cuts?|lowers? (interest )?rates?|eas(es|ing) policy)\b", re.I)
P_SUBIDA = re.compile(r"\b(hikes? (interest )?rates?|rate hikes?|raises? (interest )?rates?)\b", re.I)


def puntuar(titulo, familia, mercado=None):
    """Sentimiento de un titular para ESE mercado: +1 alcista, -1 bajista, 0 neutro (lexico financiero)."""
    usd = -MONEDA_PAR[mercado][1] if mercado in MONEDA_PAR else -1      # signo del par cuando sube el dolar
    if P_RECORTE.search(titulo):
        return -usd                                  # recorte de tasas: dolar abajo, activos (y EUR/USD) arriba
    if P_SUBIDA.search(titulo):
        return usd
    if familia == "energia":
        if P_CRUDO_ALC.search(titulo):
            return 1
        if P_CRUDO_BAJ.search(titulo):
            return -1
    a, b = len(P_ALC.findall(titulo)), len(P_BAJ.findall(titulo))
    if familia == "oro" and P_REF.search(titulo):
        return 1                                     # el miedo y los recortes de tasas empujan al oro
    t = titulo.lower()
    if familia == "oro" and re.search(r"\b(dollar|greenback|usd)\b", t) and not re.search(r"\b(gold|bullion|xau)\b", t):
        return -int(np.sign(a - b))                  # "el dolar sube" = el oro baja
    if familia == "forex" and re.search(r"\b(dollar|greenback|usd)\b", t) and \
            not re.search(MONEDA_PAR.get(mercado, MONEDA_PAR["EUR/USD"])[0], t):
        return usd * int(np.sign(a - b))             # "el dolar sube" = EUR/USD baja (USD/JPY sube)
    return int(np.sign(a - b))


# ----------------------------------------------------------------- IA QUE LEE NOTICIAS (FinBERT, publico y gratis)
# FinBERT (ProsusAI, Hugging Face) corre DENTRO del servidor de GitHub, sin claves ni costes. En estudios con casi un
# millon de noticias supera a los diccionarios de palabras (Kirtac y Germano 2024: Sharpe 2,07 frente a 1,23).
_FINBERT = {"pipe": None, "probado": False, "cache": {}}


def _finbert():
    if not _FINBERT["probado"]:
        _FINBERT["probado"] = True
        if os.environ.get("JEFA_FINBERT") == "1":
            try:
                from transformers import pipeline
                _FINBERT["pipe"] = pipeline("text-classification", model="ProsusAI/finbert", truncation=True)
                print("  🤖 FinBERT cargado: la jefa lee las noticias con IA", flush=True)
            except Exception as e:
                print(f"  ! FinBERT no disponible ({type(e).__name__}): sigo con el léxico", flush=True)
    return _FINBERT["pipe"]


def polaridad_ia(titulo, minimo=0.7):
    """+1 / -1 / 0 segun FinBERT (positivo / negativo / neutro con confianza >= 0,7); None sin IA."""
    pipe = _finbert()
    if pipe is None:
        return None
    c = _FINBERT["cache"]
    if titulo not in c:
        try:
            r = pipe(titulo[:300])[0]
            c[titulo] = (1 if r["label"] == "positive" else -1 if r["label"] == "negative" else 0) \
                if r["score"] >= minimo else 0
        except Exception:
            c[titulo] = 0
        if len(c) > 5000:
            c.clear()
    return c.get(titulo, 0)


def puntuar_ia(titulo, familia, mercado=None):
    """El lexico manda; si no encuentra nada, la IA da la polaridad, traducida a la direccion de ESE mercado."""
    p = puntuar(titulo, familia, mercado)
    if p:
        return p
    q = polaridad_ia(titulo)
    if not q:
        return 0
    t = titulo.lower()
    if familia == "oro":                                       # el oro es refugio: solo si habla del metal
        return q if re.search(METAL.get(mercado, METAL["Oro (XAU)"]), t) else 0
    if familia == "forex":
        rx, sg = MONEDA_PAR.get(mercado, MONEDA_PAR["EUR/USD"])
        if re.search(rx, t):
            return sg * q
        return -sg * q if re.search(r"\b(dollar|greenback|usd)\b", t) else 0
    return q


def titulares(nombre, horas=12, _c={}):
    """Titulares recientes del mercado (cache 15 min)."""
    x = _c.get(nombre)
    if x and time.time() - x[0] < 900:
        return x[1]
    q = bd.requests.utils.quote(BUSQUEDAS[nombre] + " when:1d")
    lista = _rss(f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en")
    lista += _rss(f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={bd.requests.utils.quote(YAHOO[nombre])}"
                  "&region=US&lang=en-US")
    out = _filtrar(lista, horas, 80)
    _c[nombre] = (time.time(), out)
    return out


PAGINAS_TRADING = ["fxstreet.com", "investing.com", "forexlive.com", "kitco.com", "tradingview.com", "dailyfx.com",
                   "marketwatch.com", "cnbc.com", "bloomberg.com", "reuters.com", "barrons.com", "seekingalpha.com",
                   "benzinga.com", "coindesk.com", "cointelegraph.com", "theblock.co", "fxempire.com", "babypips.com"]
FEEDS_TRADING = ["https://www.fxstreet.com/rss/news", "https://www.investing.com/rss/news_25.rss",
                 "https://www.investing.com/rss/news_1.rss", "https://www.forexlive.com/feed/news",
                 "https://feeds.content.dowjones.io/public/rss/mw_topstories",
                 "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664",
                 "https://www.coindesk.com/arc/outboundfeeds/rss/", "https://cointelegraph.com/rss"]
CLAVES = {"Oro (XAU)": ["gold", "xau", "bullion"], "NASDAQ 100": ["nasdaq", "tech stocks", "ndx", "us100"],
          "Dow Jones (US30)": ["dow", "us30", "djia", "blue chip"], "S&P 500": ["s&p", "sp500", "spx", "wall street"],
          "DAX (GER40)": ["dax", "german stocks", "ger40", "european stocks"], "Bitcoin": ["bitcoin", "btc", "crypto"],
          "EUR/USD": ["eur/usd", "eurusd", "euro", "ecb", "lagarde"],
          "GBP/USD": ["gbp/usd", "gbpusd", "pound", "sterling", "boe", "bank of england"],
          "USD/JPY": ["usd/jpy", "usdjpy", "yen", "boj", "bank of japan"],
          "USD/CAD": ["usd/cad", "usdcad", "loonie", "canadian dollar", "bank of canada"],
          "AUD/USD": ["aud/usd", "audusd", "aussie", "australian dollar", "rba"],
          "Plata (XAG)": ["silver", "xag"], "Petróleo WTI": ["crude", "oil", "wti", "opec", "brent"]}
FEEDS_ALGORITMOS = ["https://export.arxiv.org/rss/q-fin.TR", "https://export.arxiv.org/rss/q-fin.ST",
                    "https://export.arxiv.org/rss/q-fin.PM", "https://quantocracy.com/feed/", "https://quantpedia.com/feed/", "https://blog.quantinsti.com/rss/",
                    "https://alphaarchitect.com/feed/", "https://robotwealth.com/feed/", "https://hudsonthames.org/feed/"]


def _filtrar(lista, horas, maximo):
    corte = pd.Timestamp.now("UTC") - pd.Timedelta(hours=horas)
    vistos, out = set(), []
    for n in sorted(lista, key=lambda n: n["hora"], reverse=True):
        clave = n["titulo"].lower()[:70]
        if n["hora"] >= corte and clave not in vistos:
            vistos.add(clave)
            out.append(n)
    return out[:maximo]


def _feeds_trading(_c={"t": 0.0, "d": []}):
    if time.time() - _c["t"] > 900:
        _c["d"] = [n for url in FEEDS_TRADING for n in _rss(url)]
        _c["t"] = time.time()
    return _c["d"]


def paginas_trading(nombre, horas=24, _c={}):
    """Lo que publican las paginas de trading y sus analistas (pronosticos, analisis tecnico, ideas de TradingView):
    Google News filtrado a esas paginas + sus propios RSS filtrados por el mercado (cache 15 min)."""
    x = _c.get(nombre)
    if x and time.time() - x[0] < 900:
        return x[1]
    sitios = " OR ".join(f"site:{s}" for s in PAGINAS_TRADING)
    q = bd.requests.utils.quote(f"{BUSQUEDAS[nombre]} (forecast OR analysis OR outlook OR technical) ({sitios}) when:1d")
    lista = _rss(f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en")
    claves = CLAVES[nombre]
    lista += [n for n in _feeds_trading() if any(k in n["titulo"].lower() for k in claves)]
    out = _filtrar(lista, horas, 80)
    _c[nombre] = (time.time(), out)
    return out


def investigacion_algoritmos(horas=24 * 7):
    """Lo nuevo de la semana en las paginas de algoritmos y trading cuantitativo (Quantocracy, Quantpedia...)."""
    return _filtrar([n for url in FEEDS_ALGORITMOS for n in _rss(url)], horas, 8)


def sentimiento(nombre, familia, lista=None):
    lista = titulares(nombre) if lista is None else lista
    pts = [puntuar_ia(n["titulo"], familia, nombre) for n in lista]
    con = [p for p in pts if p]
    score = float(np.mean(con)) if con else 0.0
    destacados = [(p, n["titulo"]) for p, n in zip(pts, lista) if p][:3]
    return {"n": len(lista), "score": score, "alcistas": pts.count(1), "bajistas": pts.count(-1),
            "dir": int(np.sign(score)) if abs(score) >= 0.3 and len(con) >= 4 else 0, "destacados": destacados}


# resumenes, previas y opinion: hablan de la Fed o del IPC pero no son una noticia que mueva el precio AHORA
P_RUIDO = re.compile(r"week ahead|weekly|the week|outlook|preview|what to watch|things to (know|watch)|"
                     r"and (much )?more|morning (brief|report)|recap|wrap|explained|guide|how to|should you|"
                     r"\?|opinion|podcast|\(nyse|\(nasdaq|seeking alpha", re.I)
P_HECHO = _patron(["cut", "cuts", "raise", "raises", "hike", "hikes", "hold", "holds", "approve", "approves",
                   "approved", "ban", "bans", "launch", "launches", "attack", "attacks", "strike", "invade", "invades",
                   "impose", "imposes", "announce", "announces", "surge", "surges", "plunge", "plunges", "crash",
                   "crashes", "soar", "soars", "tumble", "tumbles", "jump", "jumps", "slump", "slumps", "collapse",
                   "collapses", "beat", "beats", "miss", "misses", "hotter", "cooler", "file", "files", "halt", "halts"])

# hechos que ya son noticia por si solos (no necesitan verbo)
P_EVENTO = _patron(["hack", "hacked", "hacker", "hackers", "exploit", "bankrupt", "bankruptcy", "defaults",
                    "emergency", "invasion", "sanctions", "war"])


def es_importante(titulo):
    """Noticia fuerte de verdad: tema de alto impacto + un HECHO (sube, recorta, aprueba, ataca...) y no un
    resumen semanal, una previa o un articulo de opinion."""
    if P_RUIDO.search(titulo):
        return False
    return bool(P_EVENTO.search(titulo)) or (bool(P_FUE.search(titulo)) and bool(P_HECHO.search(titulo)))


# ----------------------------------------------------------------- 12) MAS LECTURAS
NAVEGADOR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                           "Chrome/124.0 Safari/537.36", "Accept": "application/json,text/plain,*/*"}
GIGANTES = {"NVDA": "NVIDIA", "AAPL": "Apple", "MSFT": "Microsoft", "AMZN": "Amazon", "META": "Meta", "GOOGL": "Google"}
COT_CODIGOS = {"Oro (XAU)": "088691", "NASDAQ 100": "209742", "S&P 500": "13874A", "Dow Jones (US30)": "124603",
               "Bitcoin": "133741", "EUR/USD": "099741", "GBP/USD": "096742", "USD/JPY": "097741",
               "USD/CAD": "090741", "AUD/USD": "232741", "Plata (XAG)": "084691", "Petróleo WTI": "067651"}
COT_INVERSO = {"USD/JPY", "USD/CAD"}       # el COT es de la otra moneda: su extremo se lee al reves en el par
COT_URL = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"


def _cache(clave, minutos, fn, _c={}):
    x = _c.get(clave)
    if x and time.time() - x[0] < minutos * 60:
        return x[1]
    try:
        v = fn()
    except Exception as e:
        print(f"  ! {clave}: {type(e).__name__}: {e}", flush=True)
        v = None
    _c[clave] = (time.time(), v)
    return v


def vix_estructura():
    desde = datetime.now(bd.UTC) - timedelta(days=60)
    v1, v3 = bd.velas_yf("^VIX", "1d", desde=desde), bd.velas_yf("^VIX3M", "1d", desde=desde)
    return {"vix": float(v1["close"].iloc[-1]), "vix3m": float(v3["close"].iloc[-1]),
            "ratio": float(v1["close"].iloc[-1] / v3["close"].iloc[-1])}


def miedo_codicia_cripto():
    x = bd.requests.get("https://api.alternative.me/fng/?limit=1", timeout=15).json()["data"][0]
    return {"valor": int(x["value"]), "texto": x["value_classification"]}


def miedo_codicia_acciones():
    r = bd.requests.get("https://production.dataviz.cnn.io/index/fearandgreed/graphdata", timeout=15,
                        headers={**NAVEGADOR, "Referer": "https://edition.cnn.com/", "Origin": "https://edition.cnn.com"})
    x = r.json()["fear_and_greed"]
    return {"valor": int(round(float(x["score"]))), "texto": x["rating"]}


def derivados_btc():
    """Funding, largos/cortos e interes abierto de los perpetuos de BTC en OKX."""
    base = "https://www.okx.com/api/v5"
    g = lambda url: bd.requests.get(base + url, timeout=15, headers=NAVEGADOR).json()["data"]
    funding = float(g("/public/funding-rate?instId=BTC-USDT-SWAP")[0]["fundingRate"])
    ls = g("/rubik/stat/contracts/long-short-account-ratio?ccy=BTC&period=1H")
    oi = g("/rubik/stat/contracts/open-interest-volume?ccy=BTC&period=1H")
    oi_hoy, oi_ayer = float(oi[0][1]), float(oi[min(24, len(oi) - 1)][1])
    return {"funding": funding, "largos_cortos": float(ls[0][1]),
            "oi_cambio": 100 * (oi_hoy / oi_ayer - 1) if oi_ayer else 0.0}


def dix_gex():
    """DIX (compras en dark pools) y GEX (gamma de los creadores de mercado) del S&P 500, SqueezeMetrics, gratis."""
    r = _get("https://squeezemetrics.com/monitor/static/DIX.csv")
    filas = [x.split(",") for x in r.text.strip().splitlines()]
    cab = filas[0]
    u = dict(zip(cab, filas[-1]))
    dix = [float(f[cab.index("dix")]) for f in filas[-252:] if len(f) == len(cab)]
    return {"fecha": u["date"], "dix": float(u["dix"]), "gex": float(u["gex"]),
            "dix_pct": percentil(pd.Series(dix[:-1]), dix[-1])}


def flujo_ordenes_btc():
    """FLUJO DE ORDENES de Bitcoin, gratis (OKX publico), lo que ven Bookmap/ATAS/Sierra Chart:
    - desequilibrio del libro (Cont, Kukanov y Stoikov 2014): compras vs ventas apoyadas a +-0,5 % del precio
    - delta de agresores (CVD) de la ultima hora: compras a mercado vs ventas a mercado."""
    base = "https://www.okx.com/api/v5"
    g = lambda url: bd.requests.get(base + url, timeout=15, headers=NAVEGADOR).json()["data"]
    libro = g("/market/books?instId=BTC-USDT&sz=400")[0]
    bids = [(float(p), float(q)) for p, q, *_ in libro["bids"]]
    asks = [(float(p), float(q)) for p, q, *_ in libro["asks"]]
    medio = (bids[0][0] + asks[0][0]) / 2
    cb = sum(q for p, q in bids if p >= medio * 0.995)
    ca = sum(q for p, q in asks if p <= medio * 1.005)
    tk = g("/rubik/stat/taker-volume?ccy=BTC&instType=CONTRACTS&period=5m")[:12]       # ultima hora
    venta = sum(float(x[1]) for x in tk)
    compra = sum(float(x[2]) for x in tk)
    return {"libro": (cb - ca) / (cb + ca) if cb + ca else 0.0,
            "delta": (compra - venta) / (compra + venta) if compra + venta else 0.0}


# ----------------------------------------------------------------- 14) LO QUE CASI NADIE MIRA (fuentes publicas)
def opciones_btc():
    """Opciones de BTC en Deribit: DVOL (el 'VIX' de Bitcoin) y su percentil de 1 ano, y el put/call del interes
    abierto (cuanta proteccion compran los grandes)."""
    base = "https://www.deribit.com/api/v2/public"
    fin = int(time.time() * 1000)
    dv = bd.requests.get(f"{base}/get_volatility_index_data", timeout=20, params={
        "currency": "BTC", "start_timestamp": fin - 365 * 86400000, "end_timestamp": fin, "resolution": "1D"}).json()
    cierres = [float(x[4]) for x in dv["result"]["data"]]
    bs = bd.requests.get(f"{base}/get_book_summary_by_currency", timeout=20,
                         params={"currency": "BTC", "kind": "option"}).json()["result"]
    puts = sum(float(x.get("open_interest") or 0) for x in bs if x["instrument_name"].endswith("-P"))
    calls = sum(float(x.get("open_interest") or 0) for x in bs if x["instrument_name"].endswith("-C"))
    return {"dvol": cierres[-1], "pct": percentil(pd.Series(cierres[:-1]), cierres[-1]) if len(cierres) > 30 else 50.0,
            "put_call": puts / calls if calls else 1.0}


def liquidez_stablecoins():
    """Dolares digitales en circulacion (DefiLlama): si crecen, entra dinero nuevo a cripto."""
    d = bd.requests.get("https://stablecoins.llama.fi/stablecoincharts/all", timeout=20).json()
    v = [float(x["totalCirculatingUSD"]["peggedUSD"]) for x in d[-8:]]
    return {"total": v[-1], "cambio7d": 100 * (v[-1] / v[0] - 1)}


def fed_polymarket():
    """Lo que apuesta la gente con dinero real en Polymarket sobre la proxima decision de la Fed: probabilidad de
    recorte y cuanto cambio en 24 h."""
    r = bd.requests.get("https://gamma-api.polymarket.com/public-search", timeout=20,
                        params={"q": "Fed decision", "events_status": "active", "limit_per_type": 10}).json()
    eventos = [e for e in r.get("events", []) if not e.get("closed") and re.search(r"fed", e.get("title", ""), re.I)
               and re.search(r"decision|rate", e.get("title", ""), re.I)]
    eventos.sort(key=lambda e: e.get("endDate") or "9999")
    for e in eventos:
        recorte = subida = cambio = 0.0
        n = 0
        for m in e.get("markets", []):
            q = m.get("question", "") + " " + m.get("groupItemTitle", "")
            signo = 1 if re.search(r"decrease|cut", q, re.I) else -1 if re.search(r"increase|hike", q, re.I) else 0
            if not signo or m.get("closed"):
                continue
            precios = m.get("outcomePrices")
            precios = json.loads(precios) if isinstance(precios, str) else precios
            if signo > 0:
                recorte += float(precios[0])
            else:
                subida += float(precios[0])
            cambio += signo * float(m.get("oneDayPriceChange") or 0)        # + = mas recortes / menos subidas
            n += 1
        if n:
            return {"evento": e.get("title", ""), "recorte": 100 * recorte, "subida": 100 * subida,
                    "cambio": 100 * cambio}
    return None


def gigantes():
    """Cuantas de las 6 gigantes estan sobre su media de 20 dias y cuales presentan resultados en los proximos 2 dias."""
    desde = datetime.now(bd.UTC) - timedelta(days=90)
    arriba, cambios, resultados = 0, [], []
    hoy = bd._ny().date()
    for tk, nombre in GIGANTES.items():
        d = bd.velas_yf(tk, "1d", desde=desde)
        if d is None or len(d) < 25:
            continue
        c = d["close"]
        arriba += int(c.iloc[-1] > bd.ema(c, 20).iloc[-1])
        cambios.append(100 * (c.iloc[-1] / c.iloc[-6] - 1))
        try:
            cal = bd.yf.Ticker(tk).calendar or {}
            fechas = cal.get("Earnings Date", []) if isinstance(cal, dict) else []
            for f in fechas:
                f = pd.Timestamp(f).date()
                if 0 <= (f - hoy).days <= 2:
                    resultados.append(f"{nombre} ({f:%d/%m})")
        except Exception:
            pass
    return {"arriba": arriba, "total": len(cambios), "cambio5d": float(np.mean(cambios)) if cambios else 0.0,
            "resultados": resultados}


def cot(codigo):
    """Informe COT (CFTC): posicion neta de los grandes especuladores y su percentil de los ultimos 3 anos."""
    r = bd.requests.get(COT_URL, timeout=20, params={
        "$where": f"cftc_contract_market_code='{codigo}'", "$order": "report_date_as_yyyy_mm_dd DESC", "$limit": "156",
        "$select": "report_date_as_yyyy_mm_dd,noncomm_positions_long_all,noncomm_positions_short_all"})
    filas = r.json()
    neto = np.array([float(x["noncomm_positions_long_all"]) - float(x["noncomm_positions_short_all"]) for x in filas])
    if len(neto) < 20:
        return None
    lo, hi = neto.min(), neto.max()
    return {"neto": float(neto[0]), "cambio": float(neto[0] - neto[1]), "fecha": filas[0]["report_date_as_yyyy_mm_dd"][:10],
            "indice": float(100 * (neto[0] - lo) / (hi - lo)) if hi > lo else 50.0}


STOCKTWITS = {"Bitcoin": "BTC.X", "NASDAQ 100": "QQQ", "S&P 500": "SPY", "Dow Jones (US30)": "DIA",
              "DAX (GER40)": "EWG", "Oro (XAU)": "GLD", "EUR/USD": "FXE", "Plata (XAG)": "SLV", "Petróleo WTI": "USO"}


def masa_stocktwits(simbolo):
    """Sentimiento de la masa en StockTwits (mensajes que el propio usuario marca Bullish/Bearish), ultimas 2 h.
    Estudios: el sentimiento NEGATIVO predice la siguiente hora (Deng y otros, LSE) y los extremos se revierten."""
    r = _get(f"https://api.stocktwits.com/api/2/streams/symbol/{simbolo}.json")
    msgs = r.json().get("messages", [])
    ahora = pd.Timestamp.now(tz="UTC")
    alc = baj = 0
    for m in msgs:
        t = pd.Timestamp(m.get("created_at"))
        if (ahora - t).total_seconds() > 2 * 3600:
            continue
        s_ = ((m.get("entities") or {}).get("sentiment") or {}).get("basic")
        alc += s_ == "Bullish"
        baj += s_ == "Bearish"
    n = alc + baj
    return {"alc": alc, "baj": baj, "n": n, "pct_alc": 100 * alc / n if n else 50.0} if msgs else None


# ----------------------------------------------------------------- 22) CEREBROS ESPECIALISTAS POR MERCADO
# Cada mercado tiene su propio cerebro con los impulsores que los especialistas de ESE mercado vigilan. Cada impulsor
# se examina con 2 anos de datos diarios (muestras cada 5 dias, sin solaparse): solo vota si acerto >= 55 % de las
# veces la direccion de los 5 dias siguientes; si no, solo informa.
# (nombre, ticker, ticker base para la razon o None, umbral % en 5 dias)
_IND_EEUU = [("amplitud (RSP vs SPY)", "RSP", "SPY", 0.5), ("crédito (bonos HYG)", "HYG", None, 0.5),
             ("pequeñas empresas (IWM vs SPY)", "IWM", "SPY", 1.0)]
ESPECIALISTAS = {
    "Oro (XAU)": ("🥇 Cerebro del oro", [("plata", "SI=F", None, 1.0), ("mineras (GDX vs oro)", "GDX", "GC=F", 1.0),
                                       ("relación oro/plata", "GC=F", "SI=F", 1.0)]),
    "NASDAQ 100": ("📈 Cerebro del NASDAQ", _IND_EEUU + [("semiconductores (SMH vs QQQ)", "SMH", "QQQ", 1.0)]),
    "S&P 500": ("📈 Cerebro del S&P", _IND_EEUU + [("bancos (KBE vs SPY)", "KBE", "SPY", 1.0)]),
    "Dow Jones (US30)": ("📈 Cerebro del Dow", _IND_EEUU + [("transportes (IYT vs DIA)", "IYT", "DIA", 1.0)]),
    "DAX (GER40)": ("🇩🇪 Cerebro del DAX", [("Euro Stoxx 50", "^STOXX50E", None, 1.0), ("S&P futuros", "ES=F", None, 1.0),
                                          ("euro", "EURUSD=X", None, 0.7)]),
    "Bitcoin": ("₿ Cerebro de Bitcoin", [("Ethereum vs BTC", "ETH-USD", "BTC-USD", 2.0), ("ETF IBIT", "IBIT", None, 3.0),
                                       ("mineras de BTC (WGMI)", "WGMI", None, 4.0)]),
    "GBP/USD": ("💷 Cerebro de la libra", [("FTSE 100", "^FTSE", None, 1.0), ("euro", "EURUSD=X", None, 0.5),
                                         ("oro", "GC=F", None, 1.0)]),
    "USD/JPY": ("💴 Cerebro del yen", [("Nikkei 225", "^N225", None, 1.5), ("bono 10 años EE. UU.", "^TNX", None, 2.0),
                                     ("S&P futuros", "ES=F", None, 1.0)]),
    "USD/CAD": ("🍁 Cerebro del dólar canadiense", [("petróleo", "CL=F", None, 2.0),
                                                  ("Canadá vs EE. UU. (EWC vs SPY)", "EWC", "SPY", 1.0),
                                                  ("dólar (UUP)", "UUP", None, 0.5)]),
    "AUD/USD": ("🦘 Cerebro del dólar australiano", [("cobre", "HG=F", None, 1.5), ("mineras (BHP)", "BHP", None, 2.0),
                                                   ("China (FXI)", "FXI", None, 2.0)]),
    "Plata (XAG)": ("🥈 Cerebro de la plata", [("oro", "GC=F", None, 1.0), ("cobre", "HG=F", None, 1.5),
                                             ("mineras de plata (SIL)", "SIL", None, 2.0)]),
    "Petróleo WTI": ("🛢 Cerebro del petróleo", [("Brent", "BZ=F", None, 1.5), ("petroleras (XLE)", "XLE", None, 1.5),
                                               ("gasolina", "RB=F", None, 2.0)]),
    "EUR/USD": ("💶 Cerebro del EUR/USD", [("Europa vs EE. UU. (EWG vs SPY)", "EWG", "SPY", 1.0),
                                         ("libra (GBP/USD)", "GBPUSD=X", None, 0.5), ("oro", "GC=F", None, 1.0)]),
}


def _serie_impulsor(tk, base, dias=800):
    a = _diario(tk, dias)["close"]
    a.index = a.index.normalize()
    a = a.groupby(level=0).last()
    if base:
        b = _diario(base, dias)["close"]
        b.index = b.index.normalize()
        a = (a / b.groupby(level=0).last()).dropna()
    return a


def examen_impulsor(senal, precio, umbral, paso=5):
    """Acierto de la direccion de los 5 dias siguientes cuando el impulsor se movio mas del umbral."""
    j = pd.concat([100 * (senal / senal.shift(5) - 1), precio.shift(-5) / precio - 1], axis=1, join="inner").dropna()
    j = j.iloc[::paso]
    j = j[j.iloc[:, 0].abs() >= umbral]
    if len(j) < 20:
        return {"n": len(j), "acierto": 0.5}
    return {"n": len(j), "acierto": float((np.sign(j.iloc[:, 0]) == np.sign(j.iloc[:, 1])).mean())}


def cerebro_mercado(nombre):
    """El informe del cerebro especialista: cada impulsor con su lectura de hoy y su acierto historico."""
    titulo, imp = ESPECIALISTAS[nombre]
    precio = _serie_impulsor(MERCADOS[nombre][1], None)
    out = []
    for etiqueta, tk, base, umbral in imp:
        try:
            s = _serie_impulsor(tk, base)
            ex = examen_impulsor(s, precio, umbral)
            cambio = float(100 * (s.iloc[-1] / s.iloc[-6] - 1))
        except Exception as e:
            print(f"  ! {titulo} · {etiqueta}: {e}", flush=True)
            continue
        d = int(np.sign(cambio)) if abs(cambio) >= umbral else 0
        signo = 1 if ex["acierto"] >= 0.55 else -1 if ex["acierto"] <= 0.45 else 0   # tambien vale si va al reves
        out.append({"etiqueta": etiqueta, "cambio": cambio, "dir": d * signo, "n": ex["n"],
                    "acierto": ex["acierto"] if signo >= 0 else 1 - ex["acierto"], "inverso": signo < 0,
                    "vota": ex["n"] >= 20 and signo != 0})
    return {"titulo": titulo, "impulsores": out}


def lecturas_extra(nombre, familia):
    """Las lecturas nuevas como votos: [{fuente, dir, peso, texto, riesgo_mitad}]."""
    out = []
    if nombre in ESPECIALISTAS:
        cm = _cache(f"cerebro {nombre}", 6 * 60, lambda: cerebro_mercado(nombre))
        for x in (cm or {}).get("impulsores", []):
            flecha = "↑" if x["cambio"] > 0 else "↓"
            out.append({"fuente": f"{cm['titulo'][2:]}: {x['etiqueta']}", "dir": x["dir"] if x["vota"] else 0,
                        "peso": 0.5,
                        "texto": f"{cm['titulo']} · {x['etiqueta']} {flecha}{abs(x['cambio']):.1f}% en 5d"
                                 + (f" → {'a favor de subir' if x['dir'] > 0 else 'a favor de bajar'}" if x["dir"] and x["vota"] else "")
                                 + f" (acierto {100 * x['acierto']:.0f}% en {x['n']} casos"
                                 + (", relación inversa" if x.get("inverso") else "")
                                 + (")" if x["vota"] else ", solo informa)")})
    v = _cache("vix", 30, vix_estructura) if familia in ("indice", "cripto", "oro", "forex") else None
    if v:
        r = v["ratio"]
        d = 0
        if r >= 1.0:
            d = 1 if familia == "oro" else -1
        elif r <= 0.85 and familia != "oro":
            d = 1
        estado = "ESTRÉS (VIX de 1 mes sobre el de 3)" if r >= 1.0 else "calma" if r <= 0.85 else "normal"
        out.append({"fuente": "estructura del VIX", "dir": d, "peso": 1.0,
                    "texto": f"Estructura del VIX {v['vix']:.1f}/{v['vix3m']:.1f} = {r:.2f}: {estado}"})
    fg = (_cache("fg_cripto", 60, miedo_codicia_cripto) if familia == "cripto" else
          _cache("fg_acciones", 60, miedo_codicia_acciones) if familia == "indice" else None)
    if fg:
        d = 1 if fg["valor"] <= 20 else -1 if fg["valor"] >= 80 else 0
        out.append({"fuente": "miedo y codicia", "dir": d, "peso": 1.0,
                    "texto": f"Miedo y codicia {fg['valor']}/100 ({fg['texto']})"
                             + (": miedo extremo, suele venir rebote" if d > 0 else
                                ": codicia extrema, suele venir corrección" if d < 0 else "")})
    if familia == "cripto":
        x = _cache("derivados", 15, derivados_btc)
        if x:
            f, ls = x["funding"], x["largos_cortos"]
            d = -1 if (f > 0.0003 or ls > 2.0) else 1 if (f < -0.0001 or ls < 0.9) else 0
            out.append({"fuente": "derivados BTC", "dir": d, "peso": 1.0,
                        "texto": f"Derivados: funding {100 * f:+.3f}% · largos/cortos {ls:.2f} · interés abierto 24h "
                                 f"{x['oi_cambio']:+.1f}%" + (" → demasiados largos apalancados" if d < 0 else
                                                               " → demasiados cortos: posible apretón al alza" if d > 0 else "")})
    pm = _cache("polymarket_fed", 30, fed_polymarket)
    if pm:
        d = 1 if pm["cambio"] >= 5 else -1 if pm["cambio"] <= -5 else 0      # mas recortes = dolar abajo, activos arriba
        out.append({"fuente": "Polymarket (Fed)", "dir": d, "peso": 1.0,
                    "texto": f"Polymarket · {pm['evento']}: recorte {pm['recorte']:.0f}% · subida "
                             f"{pm.get('subida', 0):.0f}% · mantener {max(0, 100 - pm['recorte'] - pm.get('subida', 0)):.0f}% "
                             f"(giro hacia recortes {pm['cambio']:+.0f} puntos en 24 h)" + (" → más recortes esperados" if d > 0 else
                                                                        " → menos recortes esperados" if d < 0 else "")})
    if familia == "cripto":
        op = _cache("opciones_btc", 30, opciones_btc)
        if op:
            d = 1 if op["put_call"] >= 1.0 else -1 if op["put_call"] <= 0.45 else 0
            out.append({"fuente": "opciones BTC", "dir": d, "peso": 0.5, "riesgo_mitad": op["pct"] >= 90,
                        "texto": f"Opciones BTC (Deribit): DVOL {op['dvol']:.0f} (percentil {op['pct']:.0f} del año) · "
                                 f"put/call {op['put_call']:.2f}" + (" → mucha protección comprada: suele marcar suelos"
                                 if d > 0 else " → demasiada confianza" if d < 0 else "")
                                 + (" · ⚠ volatilidad extrema: riesgo a la mitad" if op["pct"] >= 90 else "")})
        fo = _cache("flujo_btc", 5, flujo_ordenes_btc)
        if fo and "libro" in fo and "delta" in fo:
            lb, dl = fo["libro"], fo["delta"]
            d = 1 if dl >= 0.1 and lb >= 0 else -1 if dl <= -0.1 and lb <= 0 else 0
            out.append({"fuente": "flujo de órdenes BTC", "dir": d, "peso": 0.75,
                        "texto": f"Flujo de órdenes: delta de agresores 1h {100 * dl:+.0f}% · libro ±0,5% "
                                 f"{100 * lb:+.0f}% " + ("→ compradores agresivos y libro a favor" if d > 0 else
                                                         "→ vendedores agresivos y libro en contra" if d < 0 else
                                                         "→ equilibrado")})
        st = _cache("stablecoins", 60, liquidez_stablecoins)
        if st:
            d = 1 if st["cambio7d"] >= 0.5 else -1 if st["cambio7d"] <= -0.5 else 0
            out.append({"fuente": "liquidez stablecoins", "dir": d, "peso": 0.75,
                        "texto": f"Stablecoins: ${st['total'] / 1e9:.0f} mil millones · 7d {st['cambio7d']:+.2f}%"
                                 + (" → entra dinero a cripto" if d > 0 else " → sale dinero de cripto" if d < 0 else "")})
    if familia == "oro":
        rr = _cache("real10", 6 * 60, rendimiento_real)
        if rr and "cambio5d" in rr:
            d = 1 if rr["cambio5d"] <= -0.05 else -1 if rr["cambio5d"] >= 0.05 else 0
            out.append({"fuente": "rendimiento real (TIPS)", "dir": d, "peso": 0.75,
                        "texto": f"Rendimiento real 10 años {rr['nivel']:.2f}% · 5d {rr['cambio5d']:+.2f}"
                                 + (" → baja: favorece al oro" if d > 0 else " → sube: frena al oro" if d < 0 else "")})
    if nombre in ("NASDAQ 100", "S&P 500", "Dow Jones (US30)"):
        dg = _cache("dix_gex", 6 * 60, dix_gex)
        if dg and "dix" in dg:
            d = 1 if dg["dix_pct"] >= 80 else -1 if dg["dix_pct"] <= 10 else 0
            out.append({"fuente": "dark pools (DIX)", "dir": d, "peso": 0.75, "riesgo_mitad": dg["gex"] < 0,
                        "texto": f"Dark pools: DIX {100 * dg['dix']:.1f}% (percentil {dg['dix_pct']:.0f} del año) · "
                                 f"GEX {dg['gex'] / 1e9:+.1f} mil M" + (" → los grandes compran en la sombra" if d > 0 else
                                 " → los grandes no compran" if d < 0 else "")
                                 + (" · ⚠ gamma negativa: movimientos bruscos, riesgo a la mitad" if dg["gex"] < 0 else "")})
        g = _cache("gigantes", 60, gigantes)
        if g and g["total"]:
            d = 1 if g["arriba"] >= 5 else -1 if g["arriba"] <= 1 else 0
            out.append({"fuente": "6 gigantes", "dir": d, "peso": 1.0,
                        "texto": f"Gigantes (NVIDIA, Apple, Microsoft, Amazon, Meta, Google): {g['arriba']}/{g['total']} "
                                 f"sobre su media de 20 días · 5d {g['cambio5d']:+.1f}%"})
            if g["resultados"]:
                out.append({"fuente": "resultados", "dir": 0, "riesgo_mitad": True,
                            "texto": f"⚠ Presentan resultados: {', '.join(g['resultados'])} → riesgo a la mitad"})
    sm = STOCKTWITS.get(nombre)
    st_m = _cache(f"stocktwits_{sm}", 15, lambda: masa_stocktwits(sm)) if sm else None
    if st_m and st_m.get("n", 0) >= 8 and "pct_alc" in st_m:
        pa = st_m["pct_alc"]
        d = -1 if pa <= 40 else 0                       # la masa NEGATIVA anticipa caidas en la proxima hora
        extremo = pa >= 90 and st_m["n"] >= 15          # euforia extrema: suele revertir
        out.append({"fuente": "masa StockTwits", "dir": d, "peso": 0.5,
                    "texto": f"Masa en StockTwits ({sm}, 2 h): {pa:.0f}% alcista de {st_m['n']} opiniones"
                             + (" → pesimismo: suele anticipar caída" if d < 0 else
                                " → euforia extrema: cuidado con comprar arriba" if extremo else "")})
    if nombre in COT_CODIGOS:
        c = _cache(f"cot_{nombre}", 12 * 60, lambda: cot(COT_CODIGOS[nombre]))
        if c:
            d = -1 if c["indice"] >= 90 else 1 if c["indice"] <= 10 else 0
            d = -d if nombre in COT_INVERSO else d
            out.append({"fuente": "COT", "dir": d, "peso": 0.75,
                        "texto": f"COT ({c['fecha']}): grandes especuladores en el percentil {c['indice']:.0f} de 3 años, "
                                 f"cambio semanal {c['cambio']:+,.0f} contratos"
                                 + (" → extremo comprado, cuidado" if d < 0 else " → extremo vendido, posible giro" if d > 0 else "")})
    return out


# ----------------------------------------------------------------- 13) APRENDE DE SUS RESULTADOS
def pesos_aprendidos(mem):
    """Peso de cada fuente segun sus aciertos (suavizado: hacen falta varios resultados para moverse), de 0,5 a 1,5."""
    out = {}
    for f, x in mem.d.get("aprendizaje", {}).items():
        out[f] = float(np.clip(((x["ok"] + 2) / (x["n"] + 4)) / 0.5, 0.5, 1.5))
    return out


def aprender(mem, fuentes, realizado):
    """Anota que fuentes acertaron la direccion que tomo el precio."""
    if not realizado:
        return
    ap = mem.d.setdefault("aprendizaje", {})
    for f, d in (fuentes or {}).items():
        if d:
            x = ap.setdefault(f, {"ok": 0, "n": 0})
            x["n"] += 1
            x["ok"] += int(d == realizado)


def texto_aprendizaje(mem):
    ap = [(f, x) for f, x in mem.d.get("aprendizaje", {}).items() if x["n"] >= 3]
    rk = sombra.ranking(mem)
    if not ap:
        return rk
    ap.sort(key=lambda z: -z[1]["ok"] / z[1]["n"])
    return "🧠 LO QUE APRENDIÓ LA JEFA (aciertos de cada fuente)\n" + "\n".join(
        f"{'🟢' if x['ok'] / x['n'] >= 0.55 else '🔴' if x['ok'] / x['n'] < 0.45 else '⚪'} {f}: "
        f"{100 * x['ok'] / x['n']:.0f}% ({x['n']} operaciones)" for f, x in ap[:15]) + (f"\n\n{rk}" if rk else "")


# ----------------------------------------------------------------- 11) CRECER EL CAPITAL
# capital REAL de la cuenta de Vantage: solo para los lotes y el riesgo del ⭐ COMBO (no toca la contabilidad de la jefa)
CAPITAL_CUENTA = float(os.environ.get("CAPITAL_CUENTA", "10"))
CAPITAL = {"inicial": float(os.environ.get("CAPITAL_INICIAL", "50")), "riesgo_pct": 2.0, "max_stops_dia": 3,
           "max_perdida_dia_pct": 5.0,     # limite de perdida diaria de las cuentas de fondeo (prop firms)
           "riesgo_max_pct": 5.0,          # si 0,01 lotes arriesga mas que esto, la senal es solo para mirar
           "max_abiertas": 3, "max_por_familia": 2}    # sin amontonar riesgo en mercados que se mueven juntos


def kelly_x(ex):
    """Medio Kelly (Ernest Chan, Quantitative Trading) con el acierto y el TP del examen: f* = p - (1-p)/b.
    Devuelve el multiplicador del riesgo (0,25 a 1): nunca sube del 2 %, solo lo baja si la ventaja es pequeña."""
    g = (ex or {}).get("gestion") or {}
    p, b = g.get("acierto"), g.get("tp_r")
    if not p or not b:
        return 1.0
    f = p - (1 - p) / b
    return float(np.clip(0.5 * f / (CAPITAL["riesgo_pct"] / 100), 0.25, 1.0))


def lotes_para(capital, riesgo_usd_001):
    """Lotes para arriesgar el 2 % del capital (minimo 0,01). Interes compuesto: crece la cuenta, crecen los lotes."""
    if riesgo_usd_001 <= 0:
        return 0.01
    return max(0.01, round(float(np.floor(capital * CAPITAL["riesgo_pct"] / 100 / riesgo_usd_001 + 1e-9)) * 0.01, 2))


# ----------------------------------------------------------------- 9) LA JEFA: lee todo y decide ella
BALLENAS = {   # nombre: (modulo, peso del voto)
    "Dorada": ("ballena_dorada", 1.5), "Riki CRT": ("ballena_riki", 1.2), "EMAs": ("ballena_emas", 1.0),
    "Pips CRT": ("ballena_pips", 1.0), "Rango CRT": ("ballena_rango", 1.0), "Liquidez": ("ballena_liquidez", 1.0),
}
TF_ORDEN = {"1m": 0, "5m": 1, "15m": 2, "1h": 3, "4h": 4}
_MOD = {}


def modulo(ballena):
    if ballena not in _MOD:
        try:
            _MOD[ballena] = importlib.import_module(BALLENAS[ballena][0])
        except Exception as e:                                   # pragma: no cover
            print(f"No pude cargar {ballena}: {e}", flush=True)
            _MOD[ballena] = None
    return _MOD[ballena]


def _dir(x):
    return 1 if x in (1, "LONG", "COMPRA") else -1 if x in (-1, "SHORT", "VENTA") else 0


def normalizar(ballena, s):
    """Cualquier senal de cualquier ballena -> {ballena, estrategia, tf, dir, entrada, tp, sl, ev, peso, id}."""
    d = _dir(s.get("dir"))
    plan = s.get("plan") or {}
    tp = plan.get("tp", s.get("tp", s.get("tp1")))
    sl = plan.get("sl", s.get("sl"))
    ev = (s.get("hist") or {}).get("ev", s.get("ev"))
    peso = BALLENAS[ballena][1] * (0.5 if s.get("practica") else 1.0)
    f = lambda v: float(v) if isinstance(v, (int, float, np.floating)) and np.isfinite(v) else None
    return {"ballena": ballena, "estrategia": str(s.get("estrategia", "")), "tf": s.get("tf", ""), "dir": d,
            "entrada": f(s.get("entrada")), "tp": f(tp), "sl": f(sl), "ev": f(ev), "peso": peso,
            "practica": bool(s.get("practica")), "id": f"{ballena}|{s.get('id', s.get('estrategia'))}|{s.get('vela', '')}"}


def recolectar(nombre, ahora=None):
    """Pregunta a todas las ballenas que tienen ese mercado. Devuelve (votos, {ballena: error})."""
    clave = registrar(nombre)
    votos, errores = [], {}
    for ballena in BALLENAS:
        m = modulo(ballena)
        if m is None or clave not in getattr(m, "MERCADOS", {}):
            continue
        try:
            if ballena == "EMAs":
                senales = [s for tf in m.CONFIG["tfs"] for s in m.analizar_todas(clave, tf, ahora=ahora)[0]]
            else:
                senales = m.analizar_todas(clave, ahora=ahora)[0]
            votos += [v for v in (normalizar(ballena, s) for s in senales) if v["dir"]]
        except Exception as e:
            errores[ballena] = f"{type(e).__name__}: {e}"
    return votos, errores


def _plan_valido(v):
    e, tp, sl, d = v["entrada"], v["tp"], v["sl"], v["dir"]
    return None not in (e, tp, sl) and (tp - e) * d > 0 and (e - sl) * d > 0


UMBRAL_SCORE = 25          # la jefa opera cuando su lectura tiene al menos este score (de -100 a +100)


def _gatillo_en(o, h, l, c, a, i, d):
    """El gatillo de 15M en la vela i (sirve en vivo y en el examen): (entrada, sl, primera vela del retroceso)."""
    rango = h[i] - l[i]
    if a <= 0 or rango <= 0 or abs(c[i] - o[i]) < 0.4 * rango:
        return None
    contra = sum(1 for k in range(i - 4, i) if (c[k] - o[k]) * d < 0)
    rompe = c[i] > h[i - 1] if d > 0 else c[i] < l[i - 1]
    if contra < 2 or not rompe or (c[i] - o[i]) * d <= 0:
        return None
    k0 = next(k for k in range(i - 4, i) if (c[k] - o[k]) * d < 0)    # el SL va detras del retroceso
    extremo = l[k0:i + 1].min() if d > 0 else h[k0:i + 1].max()
    sl = extremo - d * 0.2 * a
    if abs(c[i] - sl) < 0.5 * a:
        sl = c[i] - d * 0.5 * a
    if abs(c[i] - sl) > 3 * a:
        return None                                             # stop demasiado lejos
    return float(c[i]), float(sl), k0


def gatillo(df, d):
    """El momento de entrar en 15M a favor de la lectura: retroceso (2 de las 4 velas anteriores en contra) y una
    vela con cuerpo que cierra mas alla de la anterior en la direccion de la lectura. Devuelve (entrada, sl) o None."""
    if df is None or len(df) < 30:
        return None
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    g = _gatillo_en(o, h, l, c, float(bd.atr(df).iloc[-1]), len(c) - 1, d)
    return None if g is None else g[:2]


# ----------------------------------------------------------------- PIEZAS DEL VEREDICTO CONSENSO
# Barrido de liquidez, estructura BOS/ChoCH, modo reversion (Z-Score/RSI(2) de Connors) y TP1 + break-even.
# Cada pieza pasa un EXAMEN EN LINEA con el historial real de 15M de cada mercado: solo se usa si ayuda.
def estructura(df, izq=3, der=2, edad=35):
    """Swings, barridos y rupturas vela a vela (sin mirar el futuro): barrido_alc / barrido_baj (rompe el swing y
    cierra dentro) y estr (+1 / -1 = la ultima ruptura BOS/ChoCH de las ultimas `edad` velas; 0 = ninguna)."""
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    n = len(c)
    b_alc, b_baj, estr = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, int)
    alto = bajo = np.nan
    e_alto = e_bajo = 0
    ult, e_ult = 0, 10 ** 9
    for i in range(n):
        k = i - der                                             # el swing se confirma `der` velas despues
        if k - izq >= 0:
            if h[k] == h[k - izq:i + 1].max():
                alto, e_alto = h[k], 0
            if l[k] == l[k - izq:i + 1].min():
                bajo, e_bajo = l[k], 0
        e_alto, e_bajo, e_ult = e_alto + 1, e_bajo + 1, e_ult + 1
        if e_alto > edad:
            alto = np.nan
        if e_bajo > edad:
            bajo = np.nan
        if not np.isnan(bajo) and l[i] < bajo < c[i]:
            b_alc[i] = True
        if not np.isnan(alto) and h[i] > alto > c[i]:
            b_baj[i] = True
        if i and not np.isnan(alto) and c[i] > alto >= c[i - 1]:
            ult, e_ult, alto = 1, 0, np.nan
        if i and not np.isnan(bajo) and c[i] < bajo <= c[i - 1]:
            ult, e_ult, bajo = -1, 0, np.nan
        estr[i] = ult if e_ult <= edad else 0
    return {"barrido_alc": b_alc, "barrido_baj": b_baj, "estr": estr}


def _rsi(c, n=2):
    d = pd.Series(c).diff()
    sube = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    baja = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return (100 - 100 / (1 + sube / baja.replace(0, np.nan))).fillna(50).to_numpy()


def reversion_votos(df, est=None, n=20, rango=48, div=8):
    """Votos del modo REVERSION por vela: R1 Z-Score/RSI(2) (1,5), R2 posicion en el rango (1), R3 barrido (2),
    R4 divergencia (1,5). Devuelve (votos en % con signo, media de 20, z)."""
    est = est or estructura(df)
    c, h, l = (df[x].to_numpy(float) for x in ("close", "high", "low"))
    s = pd.Series(c)
    m, sd = s.rolling(n).mean().to_numpy(), s.rolling(n).std().to_numpy()
    z = np.where(sd > 0, (c - m) / np.where(sd > 0, sd, 1), 0.0)
    r2 = _rsi(c)
    hi, lo = pd.Series(h).rolling(rango).max().to_numpy(), pd.Series(l).rolling(rango).min().to_numpy()
    pos = np.where(hi - lo > 0, (c - lo) / np.where(hi - lo > 0, hi - lo, 1) * 100, 50)
    prev_l = pd.Series(l).shift().rolling(div).min().to_numpy()
    prev_h = pd.Series(h).shift().rolling(div).max().to_numpy()
    prev_zl = pd.Series(z).shift().rolling(div).min().to_numpy()
    prev_zh = pd.Series(z).shift().rolling(div).max().to_numpy()
    arriba = (z <= -1.5) | (r2 <= 30)
    abajo = (z >= 1.5) | (r2 >= 70)
    v1 = np.where(arriba & ~abajo, 1, np.where(abajo & ~arriba, -1, 0))
    v2 = np.where(pos <= 35, 1, np.where(pos >= 65, -1, 0))
    v3 = np.where(est["barrido_alc"], 1, np.where(est["barrido_baj"], -1, 0))
    v4 = np.where((l < prev_l) & (z > prev_zl) & (z < -0.8), 1, np.where((h > prev_h) & (z < prev_zh) & (z > 0.8), -1, 0))
    total = 1.5 + 1.0 + 2.0 + 1.5
    alc = (1.5 * (v1 == 1) + 1.0 * (v2 == 1) + 2.0 * (v3 == 1) + 1.5 * (v4 == 1)) / total * 100
    baj = (1.5 * (v1 == -1) + 1.0 * (v2 == -1) + 2.0 * (v3 == -1) + 1.5 * (v4 == -1)) / total * 100
    return alc - baj, alc, baj, m, z


def senal_reversion(o, c, alc, baj, m, a, i, minimo=55.0):
    """Reversion en la vela i: consenso >= 55 % del peso, vela que ya gira a favor y la media a >= 0,8 R.
    Devuelve (dir, entrada, sl, tp) o None. SL = 1,5 ATR, TP = la media de 20."""
    for d, pct in ((1, alc[i]), (-1, baj[i])):
        if pct < minimo or (c[i] - o[i]) * d <= 0 or np.isnan(m[i]) or a <= 0:
            continue
        e = float(c[i])
        sl, tp = e - d * 1.5 * a, float(m[i])
        if (tp - e) * d >= 0.8 * 1.5 * a:
            return d, e, float(sl), tp
    return None


def simular(o, h, l, c, i, d, e, sl, tp, coste, max_velas=96, parcial=False, be=False, trail=None):
    """R neto (con spread) de una operacion abierta al cierre de la vela i. Con `parcial`: 50 % en 1R y SL a la
    entrada. Si una vela toca SL y TP a la vez, cuenta el SL (lo peor)."""
    r = abs(e - sl)
    if r <= 0:
        return None, i
    tp1, banco, resto, stop = e + d * r, 0.0, 1.0, sl
    mejor = e
    for k in range(i + 1, min(len(c), i + 1 + max_velas)):
        if (l[k] <= stop) if d > 0 else (h[k] >= stop):
            return banco + resto * (stop - e) * d / r - coste / r, k
        if trail:                                               # STOP DINAMICO: desde +1R sigue al CIERRE a `trail` R
            # (con el maximo de la vela el examen se inflaba ~+0,07R: en un paseo al azar "ganaba"; con cierres da 0)
            mejor = max(mejor, c[k]) if d > 0 else min(mejor, c[k])
            if (mejor - e) * d >= r:
                nuevo = mejor - d * trail * r
                if (nuevo - stop) * d > 0:
                    stop = nuevo
        if parcial and resto == 1.0 and ((h[k] >= tp1) if d > 0 else (l[k] <= tp1)):
            banco, resto, stop = 0.5, 0.5, e
        elif be and stop != e and ((h[k] >= tp1) if d > 0 else (l[k] <= tp1)):
            stop = e                                            # +1R: SL a la entrada, sin cerrar nada
        if (h[k] >= tp) if d > 0 else (l[k] <= tp):
            return banco + resto * (tp - e) * d / r - coste / r, k
    k = min(len(c) - 1, i + max_velas)
    if k <= i:
        return None, i
    return banco + resto * (c[k] - e) * d / r - coste / r, k


# ----------------------------------------------------------------- 16) FISICA DEL PRECIO (econofisica)
# Tres medidas fisicas de "cuanto orden hay en el ruido", cada una solo se usa si el examen demuestra que mejora:
#  - eficiencia fractal de Kaufman: camino neto / camino recorrido (1 = linea recta, 0 = puro ruido)
#  - entropia de permutacion (Bandt y Pompe 2002): desorden de los patrones de 3 velas (baja = mercado ordenado)
#  - persistencia (razon de varianzas de Lo y MacKinlay, pariente del exponente de Hurst): >1 los movimientos
#    se continuan, <1 se devuelven
DIAS_ES = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
FISICA = {"eficiencia": "eficiencia fractal", "orden": "orden (entropía baja)", "persistencia": "persistencia (Hurst)",
          "contraccion": "contracción de volatilidad (VCP de Minervini)"}


def fisica(df, n_er=20, n_pe=30, n_vr=64, q=4):
    """Arrays (uno por vela) de eficiencia, orden (= 1 - entropia normalizada) y persistencia (razon de varianzas)."""
    c = df["close"].to_numpy(float)
    s = pd.Series(c)
    mov = s.diff().abs()
    er = ((s - s.shift(n_er)).abs() / mov.rolling(n_er).sum().replace(0, np.nan)).to_numpy()
    # patrones ordinales de 3 cierres (6 posibles); los empates (precio parado) no cuentan
    a, b, d = c[:-2], c[1:-1], c[2:]
    cod = np.full(len(c), -1)
    pat = np.select([(a < b) & (b < d), (a < d) & (d < b), (d < a) & (a < b), (b < a) & (a < d), (b < d) & (d < a),
                     (d < b) & (b < a)], [0, 1, 2, 3, 4, 5], -1)
    cod[2:] = pat
    cuentas = np.stack([pd.Series((cod == k).astype(float)).rolling(n_pe).sum().to_numpy() for k in range(6)], 1)
    tot = cuentas.sum(1, keepdims=True)
    pr = np.divide(cuentas, tot, out=np.zeros_like(cuentas), where=tot > 0)
    ent = -np.nansum(np.where(pr > 0, pr * np.log(np.where(pr > 0, pr, 1)), 0), 1) / np.log(6)
    orden = np.where(tot[:, 0] >= n_pe * 0.5, 1 - ent, np.nan)
    r = np.log(s).diff()
    v1 = r.rolling(n_vr).var()
    vq = r.rolling(q).sum().rolling(n_vr).var()
    vr = (vq / (q * v1.replace(0, np.nan))).to_numpy()
    # VCP (Minervini, Trade Like a Stock Market Wizard): el rango se comprime antes de la ruptura buena.
    # 1 - (rango de las ultimas 10 velas / rango de las ultimas 40): alto = muy comprimido
    hi = (df["high"] if "high" in df else df["close"]).astype(float)
    lo = (df["low"] if "low" in df else df["close"]).astype(float)
    r10 = (hi.rolling(10).max() - lo.rolling(10).min()).to_numpy()
    r40 = (hi.rolling(40).max() - lo.rolling(40).min()).to_numpy()
    contr = 1 - np.divide(r10, r40, out=np.full(len(c), np.nan), where=r40 > 0)
    return {"eficiencia": er, "orden": orden, "persistencia": vr, "contraccion": contr}


def examen_fisica(fis, t_base, base, corte, b1, b2):
    """Para cada medida: umbral = mediana en el PASADO (60 % antiguo). Se usa como filtro solo si las entradas con la
    medida por encima del umbral ganan mas que todas, en el pasado Y en lo reciente."""
    med = lambda x: float(np.mean(x)) if x else 0.0
    out = {}
    for k, arr in fis.items():
        vals = [(t, r, arr[t]) for t, r in zip(t_base, base) if np.isfinite(arr[t])]
        pasado = [v for t, _, v in vals if t < corte]
        if len(pasado) < 10:
            out[k] = {"n": 0, "r": 0.0, "umbral": None, "usa": False}
            continue
        u = float(np.median(pasado))
        sub = [(t, r) for t, r, v in vals if v >= u]
        s1, s2 = [r for t, r in sub if t < corte], [r for t, r in sub if t >= corte]
        out[k] = {"n": len(sub), "r": med([r for _, r in sub]), "umbral": u,
                  "usa": len(s1) >= 5 and len(s2) >= 3 and med(s1) > max(med(b1), 0) and med(s2) > max(med(b2), 0)}
    return out


# ----------------------------------------------------------------- 17) ENJAMBRE DE AGENTES (inteligencia de enjambre)
# Como en los estudios de "swarm" (Rosenberg y otros: el grupo acierta mas que cada uno) y los conjuntos con voto
# ponderado (Numin, ICAIF 2024): 10 agentes simples opinan sobre cada entrada; el voto de cada uno pesa lo que ganó
# en el pasado. Incluye el agente del RITMO del dia (las horas que historicamente pagan en ese mercado).
AGENTES = ("estructura", "barrido", "eficiencia", "orden", "persistencia", "pendiente", "rsi", "media", "volatilidad",
           "ritmo")


def contexto_enjambre(df, est=None, fis=None):
    c = df["close"].to_numpy(float)
    s = pd.Series(c)
    a = bd.atr(df).to_numpy()
    return {"est": est if est is not None else estructura(df), "fis": fis if fis is not None else fisica(df),
            "e20": s.ewm(span=20).mean().to_numpy(), "rsi": _rsi(c, 14), "sma": s.rolling(20).mean().to_numpy(),
            "c": c, "atr": a, "atr_med": pd.Series(a).rolling(100, min_periods=20).median().to_numpy(),
            "hora": np.array([t.hour for t in df.index.tz_convert("UTC")]) if hasattr(df.index, "tz_convert")
            else np.zeros(len(c), int)}


def votos_agentes(ctx, i, d, umbrales=None, horas=None, k0=None):
    """Lo que vota cada agente (True = adelante) para entrar en direccion d en la vela i."""
    u = umbrales or {}
    f = ctx["fis"]
    e = ctx["est"]
    k0 = max(0, i - 4) if k0 is None else k0
    v = {"estructura": e["estr"][i] == d,
         "barrido": bool((e["barrido_alc"] if d > 0 else e["barrido_baj"])[k0:i + 1].any()),
         "pendiente": i >= 4 and (ctx["e20"][i] - ctx["e20"][i - 4]) * d > 0,
         "rsi": (ctx["rsi"][i] - 50) * d > 0,
         "media": np.isfinite(ctx["sma"][i]) and (ctx["c"][i] - ctx["sma"][i]) * d > 0,
         "volatilidad": np.isfinite(ctx["atr_med"][i]) and ctx["atr"][i] >= ctx["atr_med"][i],
         "ritmo": horas is not None and int(ctx["hora"][i]) in horas}
    for k in ("eficiencia", "orden", "persistencia"):
        x = f[k][i]
        v[k] = bool(np.isfinite(x) and u.get(k) is not None and x >= u[k])
    return {k: bool(v[k]) for k in AGENTES}


def consenso(votos, pesos):
    tot = sum(pesos.values())
    return sum(pesos[k] for k, x in votos.items() if x and k in pesos) / tot if tot > 0 else 0.0


def examen_enjambre(ctx, t_base, d_base, k_base, base, corte, b1, b2, fis_ex):
    """Pesos de cada agente = cuanto mejor le fue a la entrada cuando votaba SI (solo con el pasado). Se usa como
    filtro si las entradas con consenso alto ganan mas que todas, en el pasado Y en lo reciente."""
    med = lambda x: float(np.mean(x)) if x else 0.0
    u = {k: v.get("umbral") for k, v in fis_ex.items()}
    pas = [(t, r) for t, r in zip(t_base, base) if t < corte]
    horas = {}
    for t, r in pas:
        horas.setdefault(int(ctx["hora"][t]), []).append(r)
    buenas = {h for h, rs in horas.items() if len(rs) >= 3 and med(rs) > 0}
    votos = [votos_agentes(ctx, t, d, u, buenas, k) for t, d, k in zip(t_base, d_base, k_base)]
    pesos = {}
    for k in AGENTES:
        si = [r for v, t, r in zip(votos, t_base, base) if t < corte and v[k]]
        no = [r for v, t, r in zip(votos, t_base, base) if t < corte and not v[k]]
        pesos[k] = round(max(0.0, med(si) - med(no)), 3) if len(si) >= 5 and len(no) >= 5 else 0.0
    if not any(pesos.values()) or len(pas) < 10:
        return {"usa": False, "n": 0, "r": 0.0, "pesos": pesos, "umbral": None, "horas": sorted(buenas), "umbrales": u}
    cons = [consenso(v, pesos) for v in votos]
    umbral = float(np.median([x for x, t in zip(cons, t_base) if t < corte]))
    sub = [(t, r) for t, r, x in zip(t_base, base, cons) if x >= umbral]
    s1, s2 = [r for t, r in sub if t < corte], [r for t, r in sub if t >= corte]
    return {"usa": len(s1) >= 5 and len(s2) >= 3 and med(s1) > max(med(b1), 0) and med(s2) > max(med(b2), 0),
            "n": len(sub), "r": med([r for _, r in sub]), "r_reciente": med(s2), "pesos": pesos, "umbral": umbral,
            "horas": sorted(buenas), "umbrales": u}


MAYOR = {"5m": "1h", "15m": "1h", "1h": "4h"}


def tendencia_mayor(df):
    """La tendencia de la temporalidad MAYOR (1H para 5M/15M, 4H para 1H) vela a vela, sin mirar el futuro:
    +1 si el cierre de la ultima vela mayor YA cerrada esta sobre su EMA 50, -1 si esta debajo."""
    paso = (df.index[1:] - df.index[:-1]).median() if len(df) > 2 else pd.Timedelta(minutes=15)
    regla = "4h" if paso >= pd.Timedelta(hours=1) else "1h"
    c = df["close"].resample(regla, label="right", closed="left").last().dropna()
    t = np.sign(c - c.ewm(span=50, adjust=False).mean())
    t = t.reindex(df.index + paso, method="ffill")           # la vela mayor cuenta solo cuando ya cerro
    return np.nan_to_num(t.to_numpy())


# ----------------------------------------------------------------- 18) TRANSFORMER DE SERIES TEMPORALES (Chronos-Bolt)
# Modelo fundacional de Amazon (arquitectura Transformer, entrenado con millones de series); publico, gratis y corre
# en el servidor de GitHub. Pronostica las proximas 4 velas. Solo se usa si el examen demuestra que mejora.
_CHRONOS = {"pipe": None, "probado": False}


def _chronos():
    if not _CHRONOS["probado"]:
        _CHRONOS["probado"] = True
        if os.environ.get("JEFA_FINBERT") == "1":
            try:
                from chronos import BaseChronosPipeline
                _CHRONOS["pipe"] = BaseChronosPipeline.from_pretrained("amazon/chronos-bolt-tiny", device_map="cpu")
                print("  🧠 Chronos-Bolt cargado: la jefa pronostica con un Transformer", flush=True)
            except Exception as e:
                print(f"  ! Chronos no disponible ({type(e).__name__})", flush=True)
    return _CHRONOS["pipe"]


def pronostico_ia(contextos, h=4, lote=64):
    """Direccion (+1/-1/0) que pronostica el Transformer para cada serie de cierres, h velas adelante; None sin IA."""
    pipe = _chronos()
    if pipe is None or not contextos:
        return None
    import torch
    out = []
    for k in range(0, len(contextos), lote):
        grupo = [torch.tensor(np.asarray(x, dtype=np.float32)) for x in contextos[k:k + lote]]
        q, _ = pipe.predict_quantiles(grupo, prediction_length=h, quantile_levels=[0.5])
        med = q[:, -1, 0].numpy()
        out += [int(np.sign(m - x[-1])) for m, x in zip(med, contextos[k:k + lote])]
    return out


# ----------------------------------------------------------------- 19) FLUJO DE ORDENES GRATIS PARA TODOS (BVC)
# Clasificacion por volumen en bloque (Easley, Lopez de Prado y O'Hara): con solo la vela y su volumen estima que
# parte fue compra agresiva (91 % de acierto en e-mini S&P, 87 % en oro, segun sus autores). Sirve para indices,
# oro y BTC con los datos gratis de Yahoo/exchanges. El examen decide si ayuda en cada mercado.
def flujo_bvc(df, n=4, ventana=100):
    """Desequilibrio de compras-ventas (-1..+1) de las ultimas n velas, vela a vela (sin mirar el futuro)."""
    c = df["close"].astype(float)
    v = df["volume"].astype(float).fillna(0)
    dp = c.diff()
    sd = dp.rolling(ventana, min_periods=20).std()
    from math import erf, sqrt
    z = (dp / sd.replace(0, np.nan)).fillna(0).clip(-6, 6).to_numpy()
    phi = 0.5 * (1 + np.vectorize(erf)(z / sqrt(2)))
    neto = pd.Series((2 * phi - 1) * v.to_numpy(), index=df.index).rolling(n).sum()
    tot = v.rolling(n).sum()
    return (neto / tot.replace(0, np.nan)).to_numpy()


# ----------------------------------------------------------------- 20) SEGUNDO CEREBRO (META-ETIQUETADO)
# Lopez de Prado (Advances in Financial ML, cap. 3): un segundo modelo aprende de las senales PASADAS de la jefa
# cuales acabaron en ganancia, mezclando todo lo que ella mide (fisica, flujo, tendencia, volatilidad, hora,
# estructura). Solo filtra si, entrenado con lo antiguo, acierta en lo reciente que nunca vio.
META_RASGOS = ("eficiencia", "orden", "persistencia", "flujo", "dist_ema200", "ema50_200", "volatilidad",
               "hora_sin", "hora_cos", "impulso_4", "estructura")
META_DIR = np.array([0, 0, 0, 1, 1, 1, 0, 0, 0, 1, 1], bool)      # los que cambian de signo con la direccion


def rasgos_meta(df, est=None, fis=None):
    """Matriz (velas x rasgos) para el segundo cerebro; los direccionales van en signo 'alcista'."""
    c = df["close"].astype(float)
    a = bd.atr(df).replace(0, np.nan)
    e50, e200 = c.ewm(span=50).mean(), c.ewm(span=200).mean()
    fis = fis if fis is not None else fisica(df)
    est = est if est is not None else estructura(df)
    try:
        fl = flujo_bvc(df)
    except Exception:
        fl = np.full(len(df), np.nan)
    hora = df.index.hour + df.index.minute / 60
    cols = [fis["eficiencia"], fis["orden"], fis["persistencia"], fl,
            ((c - e200) / a).to_numpy(), ((e50 - e200) / a).to_numpy(), (a / a.rolling(100, min_periods=20).mean()).to_numpy(),
            np.sin(2 * np.pi * hora / 24), np.cos(2 * np.pi * hora / 24), ((c - c.shift(4)) / a).to_numpy(),
            np.asarray(est["estr"], float)]
    return np.column_stack([np.asarray(x, float) for x in cols])


def _x_meta(F, ts, ds):
    X = F[ts].copy()
    X[:, META_DIR] *= np.asarray(ds, float)[:, None]
    return X


def modelo_meta(X, y, l2=1.0, iters=400, lr=0.3):
    """Regresion logistica con L2 (numpy puro). Devuelve el modelo listo para guardar en JSON."""
    mu = np.nanmean(X, 0)
    sd = np.nanstd(X, 0)
    sd[~np.isfinite(sd) | (sd == 0)] = 1.0
    mu[~np.isfinite(mu)] = 0.0
    Z = np.nan_to_num((X - mu) / sd)
    Z = np.clip(Z, -5, 5)
    w, b = np.zeros(Z.shape[1]), 0.0
    y = np.asarray(y, float)
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(Z @ w + b)))
        w -= lr * (Z.T @ (p - y) / len(y) + l2 * w / len(y))
        b -= lr * float(np.mean(p - y))
    return {"mu": mu.tolist(), "sd": sd.tolist(), "w": w.tolist(), "b": b}


def prob_meta(modelo, X):
    Z = np.clip(np.nan_to_num((np.asarray(X, float) - np.array(modelo["mu"])) / np.array(modelo["sd"])), -5, 5)
    return 1 / (1 + np.exp(-(Z @ np.array(modelo["w"]) + modelo["b"])))


def examen_meta(F, t_base, d_base, base, corte, emb=24):
    """Entrena con lo ANTIGUO, prueba en lo RECIENTE (con embargo). Si las senales que el modelo aprueba ganan mas
    que todas en lo reciente, se usa: modelo final con todo el historial y umbral = mediana de sus probabilidades."""
    t_base, d_base, base = np.asarray(t_base), np.asarray(d_base), np.asarray(base, float)
    pas, rec = t_base < corte, t_base >= corte + emb
    if pas.sum() < 40 or rec.sum() < 15:
        return {"n": 0, "r": 0.0, "usa": False}
    X = _x_meta(F, t_base, d_base)
    m1 = modelo_meta(X[pas], base[pas] > 0)
    p_pas, p_rec = prob_meta(m1, X[pas]), prob_meta(m1, X[rec])
    u = float(np.median(p_pas))
    ok = p_rec >= u
    r_ok = float(np.mean(base[rec][ok])) if ok.sum() else 0.0
    r_todo = float(np.mean(base[rec]))
    usa = bool(ok.sum() >= 8 and r_ok > max(r_todo, 0) + 0.03)
    final = modelo_meta(X, base > 0)
    return {"n": int(ok.sum()), "r": r_ok, "r_todas": r_todo, "usa": usa, "modelo": final,
            "umbral": float(np.median(prob_meta(final, X)))}


# ----------------------------------------------------------------- 21) LIBROS CLASICOS CONVERTIDOS EN PRUEBAS
# Carter (Mastering the Trade): TTM Squeeze, Bollinger dentro de Keltner = volatilidad comprimida antes de explotar.
# Nison / Bulkowski: velas japonesas de giro (envolvente, martillo/pin bar) solo cuentan si las estadisticas lo dicen.
# Hirsch (Stock Trader's Almanac): estacionalidad por dia de la semana, aprendida del pasado de cada mercado.
def squeeze_ttm(df, n=20, k_bb=2.0, k_kc=1.5, ventana=6):
    """True en las velas con el squeeze activo en alguna de las ultimas `ventana` velas."""
    c = df["close"].astype(float)
    m, sd = c.rolling(n).mean(), c.rolling(n).std()
    a = bd.atr(df)
    on = ((m + k_bb * sd) < (m + k_kc * a)) & ((m - k_bb * sd) > (m - k_kc * a))
    return on.astype(float).rolling(ventana, min_periods=1).max().fillna(0).to_numpy() > 0


def vela_giro(o, h, l, c, i, d):
    """Envolvente o pin bar a favor de d en la vela i (Nison)."""
    if i < 1:
        return False
    cuerpo, rango = abs(c[i] - o[i]), h[i] - l[i]
    if rango <= 0:
        return False
    env = (c[i] - o[i]) * d > 0 and (c[i - 1] - o[i - 1]) * d < 0 and cuerpo >= abs(c[i - 1] - o[i - 1]) \
        and (c[i] - o[i - 1]) * d >= 0
    mecha = (min(o[i], c[i]) - l[i]) if d > 0 else (h[i] - max(o[i], c[i]))
    tercio = (c[i] - l[i]) / rango >= 2 / 3 if d > 0 else (h[i] - c[i]) / rango >= 2 / 3
    return bool(env or (mecha >= 2 * cuerpo and tercio))


def examen_piezas(df, coste):
    """EXAMEN EN LINEA con el historial real de 15M: ¿cada pieza nueva mejora a la jefa en este mercado?
    La direccion de fondo se aproxima con la EMA 50/200 de 15M (la lectura completa no existe hacia atras)."""
    if df is None or len(df) < 400:
        return None
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    a = bd.atr(df).to_numpy()
    s = pd.Series(c)
    e50, e200 = s.ewm(span=50).mean().to_numpy(), s.ewm(span=200).mean().to_numpy()
    est = estructura(df)
    neto, alc, baj, m, _ = reversion_votos(df, est)
    base, parc, con_barrido, con_estr, rev, contra_ema = [], [], [], [], [], []
    t_base, d_base, k_base = [], [], []                         # vela, direccion e inicio del retroceso
    fin_base = []                                               # vela en que termino cada operacion
    trail_r = []                                                # la misma entrada con STOP DINAMICO (1R detras)
    GESTIONES = [(t, b) for t in (1.0, 1.5, 2.0, 3.0) for b in (False, True)]
    gest = {g: [] for g in GESTIONES}
    i, libre = 250, 250
    while i < len(c) - 1:
        if i < libre:
            i += 1
            continue
        d = 1 if e50[i] > e200[i] and c[i] > e200[i] else -1 if e50[i] < e200[i] and c[i] < e200[i] else 0
        g = _gatillo_en(o, h, l, c, a[i], i, d) if d else None
        if d and not g:                                         # la misma entrada CONTRA la tendencia de 15M
            gc = _gatillo_en(o, h, l, c, a[i], i, -d)
            if gc:
                rc, _ = simular(o, h, l, c, i, -d, gc[0], gc[1], gc[0] - d * 1.5 * abs(gc[0] - gc[1]), coste)
                if rc is not None:
                    contra_ema.append(rc)
        if g:
            e, sl, k0 = g
            tp = e + d * 1.5 * abs(e - sl)
            r1, fin = simular(o, h, l, c, i, d, e, sl, tp, coste)
            r2, _ = simular(o, h, l, c, i, d, e, sl, tp, coste, parcial=True)
            if r1 is not None:
                base.append(r1)
                t_base.append(i)
                d_base.append(d)
                k_base.append(k0)
                fin_base.append(fin)
                parc.append(r2)
                trail_r.append(simular(o, h, l, c, i, d, e, sl, e + d * 5 * abs(e - sl), coste, trail=1.0)[0])
                for t_r, b_e in GESTIONES:
                    gest[(t_r, b_e)].append(simular(o, h, l, c, i, d, e, sl, e + d * t_r * abs(e - sl), coste,
                                                    be=b_e)[0])
                barr = (est["barrido_alc"] if d > 0 else est["barrido_baj"])[k0:i + 1].any()
                if barr:
                    con_barrido.append((i, r1))
                if est["estr"][i] == d:
                    con_estr.append((i, r1))
                libre = fin + 1
                i += 1
                continue
        sr = senal_reversion(o, c, alc, baj, m, a[i], i)
        if sr:
            d, e, sl, tp = sr
            r, fin = simular(o, h, l, c, i, d, e, sl, tp, coste, max_velas=5)
            if r is not None:
                rev.append((i, r))
                libre = fin + 1
        i += 1
    med = lambda x: float(np.mean(x)) if x else 0.0
    b = med(base)
    acierto = lambda x: float(np.mean([v > 0 for v in x])) if x else 0.0
    # VALIDACION FUERA DE MUESTRA: se elige con el 60 % mas antiguo y solo se usa si tambien gana en el 40 % reciente
    corte = t_base[int(len(t_base) * 0.6)] if len(t_base) >= 10 else len(c)
    base_t = list(zip(t_base, base))
    # EMBARGO (Lopez de Prado, Advances in Financial ML): las operaciones abiertas justo antes del corte siguen vivas
    # despues; se deja un hueco de 24 velas para que lo "reciente" no comparta informacion con lo antiguo
    emb = 24
    partes = lambda xs: ([r for t, r in xs if t < corte], [r for t, r in xs if t >= corte + emb])
    b1, b2 = partes(base_t)

    def mejora(sub):
        s1, s2 = partes(sub)
        return len(s1) >= 5 and len(s2) >= 3 and med(s1) > max(med(b1), 0) and med(s2) > max(med(b2), 0)
    vals = lambda xs: [r for _, r in xs]
    res = {"n": len(base), "base": b, "dias": round((df.index[-1] - df.index[0]).days), "acierto": acierto(base),
           "acierto_piezas": acierto(vals(con_estr)) if len(con_estr) >= 8 else acierto(base),
           "barrido": {"n": len(con_barrido), "r": med(vals(con_barrido))},
           "estructura": {"n": len(con_estr), "r": med(vals(con_estr))},
           "contra_ema": {"n": len(contra_ema), "r": med(contra_ema)},
           "parcial": {"n": len(parc), "r": med(parc)},
           "reversion": {"n": len(rev), "r": med(vals(rev)), "acierto": acierto(vals(rev))}}
    g_t = {g: list(zip(t_base, gest[g])) for g in GESTIONES}
    mejor = max(GESTIONES, key=lambda g: med(partes(g_t[g])[0]))       # elegida SOLO con el pasado
    if med(partes(g_t[mejor])[1]) < med(partes(g_t[(1.5, False)])[1]):
        mejor = (1.5, False)                                     # no se confirmo en lo reciente: la normal
    res["gestion"] = {"tp_r": mejor[0], "be": mejor[1], "r": med(gest[mejor]), "acierto": acierto(gest[mejor]),
                      "r_reciente": med(partes(g_t[mejor])[1]),
                      "tabla": {f"{t:g}R{' +BE' if b else ''}": round(med(gest[(t, b)]), 3) for t, b in GESTIONES}}
    tr_t = list(zip(t_base, trail_r))
    s1, s2 = partes(tr_t)
    g1, g2 = partes(g_t[mejor])
    res["trailing"] = {"n": len(trail_r), "r": med(trail_r), "r_reciente": med(s2),
                       "usa": len(s1) >= 10 and len(s2) >= 5 and med(s1) > max(med(g1), 0) + 0.02
                       and med(s2) > max(med(g2), 0) + 0.02}
    # SIN REVANCHA (Livermore, Mark Douglas): tras una perdida, esperar 16 velas antes de volver a entrar
    calma = [(t, r) for j, (t, r) in enumerate(base_t)
             if not (j and base[j - 1] < 0 and t - fin_base[j - 1] < 16)]
    res["calma"] = {"n": len(calma), "r": med(vals(calma)), "quita": len(base_t) - len(calma),
                    "usa": len(base_t) - len(calma) >= 8 and mejora(calma)}
    try:
        sq = squeeze_ttm(df)
        con_sq = [(t, r) for t, r in base_t if sq[t]]
        res["squeeze"] = {"n": len(con_sq), "r": med(vals(con_sq)), "usa": len(con_sq) >= 8 and mejora(con_sq)}
    except Exception:
        res["squeeze"] = {"n": 0, "r": 0.0, "usa": False}
    con_v = [(t, r) for t, d_, r in zip(t_base, d_base, base) if vela_giro(o, h, l, c, t, d_)]
    res["velas"] = {"n": len(con_v), "r": med(vals(con_v)), "usa": len(con_v) >= 8 and mejora(con_v)}
    dia = np.asarray(df.index.dayofweek)
    por_dia = {}
    for t, r in base_t:
        if t < corte:
            por_dia.setdefault(int(dia[t]), []).append(r)
    buenos = sorted(k for k, v in por_dia.items() if len(v) >= 5 and np.mean(v) > 0)
    con_d = [(t, r) for t, r in base_t if int(dia[t]) in buenos]
    res["estacional"] = {"n": len(con_d), "r": med(vals(con_d)), "dias": buenos,
                         "usa": 0 < len(buenos) < len(por_dia) and len(con_d) >= 8 and mejora(con_d)}
    res["barrido"]["usa"] = res["barrido"]["n"] >= 8 and mejora(con_barrido)
    res["estructura"]["usa"] = res["estructura"]["n"] >= 8 and mejora(con_estr)
    res["contra_ema"]["bloquea"] = len(contra_ema) >= 10 and med(contra_ema) < min(b, 0.0)
    p1, p2 = partes(list(zip(t_base, parc)))
    res["parcial"]["usa"] = len(parc) >= 8 and med(p1) > med(b1) + 0.02 and med(p2) > med(b2) + 0.02
    r1_, r2_ = partes(rev)
    res["reversion"]["usa"] = len(rev) >= 10 and len(r2_) >= 3 and med(r1_) > 0.05 and med(r2_) > 0.05
    fis = fisica(df)
    res["fisica"] = examen_fisica(fis, t_base, base, corte, b1, b2)
    try:
        fl = flujo_bvc(df)
        con_fl = [(t, r) for t, d_, r in zip(t_base, d_base, base) if np.isfinite(fl[t]) and fl[t] * d_ >= 0.1]
        res["flujo"] = {"n": len(con_fl), "r": med(vals(con_fl)), "usa": len(con_fl) >= 8 and mejora(con_fl)}
    except Exception:
        res["flujo"] = {"n": 0, "r": 0.0, "usa": False}
    try:
        pr = pronostico_ia([c[max(0, t - 255):t + 1] for t in t_base])
    except Exception as e:
        print(f"  ! examen transformer: {e}", flush=True)
        pr = None
    if pr is not None:
        acuerdo = [(t, r) for t, d_, r, x in zip(t_base, d_base, base, pr) if x == d_]
        res["transformer"] = {"n": len(acuerdo), "r": med(vals(acuerdo)),
                              "usa": len(acuerdo) >= 8 and mejora(acuerdo)}
    try:                                                         # entradas A FAVOR de la temporalidad mayor
        tm = tendencia_mayor(df)
        ali = [(t, r) for t, d_, r in zip(t_base, d_base, base) if tm[t] == d_]
        a1, a2 = partes(ali)
        res["alineado"] = {"n": len(ali), "r": med(vals(ali)), "r_reciente": med(a2),
                           "usa": len(a1) >= 10 and len(a2) >= 5 and med(a1) > 0.05 and med(a2) > 0.05}
    except Exception:
        res["alineado"] = {"n": 0, "r": 0.0, "r_reciente": 0.0, "usa": False}
    res["enjambre"] = examen_enjambre(contexto_enjambre(df, est, fis), t_base, d_base, k_base, base, corte, b1, b2,
                                      res["fisica"])
    try:
        res["meta"] = examen_meta(rasgos_meta(df, est, fis), t_base, d_base, base, corte, emb)
    except Exception as e:
        print(f"  ! examen segundo cerebro: {e}", flush=True)
        res["meta"] = {"n": 0, "r": 0.0, "usa": False}
    return res


# ----------------------------------------------------------------- 15) MOMENTUM INTRADIA (Gao, Han, Li y Zhou 2018;
# Baltussen, Da y otros 2021: en mas de 60 futuros y 45 anos, la primera media hora de la sesion -mas el movimiento
# de la noche- predice la ULTIMA media hora, por la cobertura de gamma de los bancos)
HORARIO_EEUU = ("America/New_York", "09:30", "10:00", "15:30", "16:00")
HORARIO_INTRADIA = {"DAX (GER40)": ("Europe/Berlin", "09:00", "09:30", "17:00", "17:30")}


def horario_intradia(nombre):
    return None if MERCADOS[nombre][3] == "cripto" else HORARIO_INTRADIA.get(nombre, HORARIO_EEUU)


def _hm(t, menos=15):
    h, m = map(int, t.split(":"))
    m = h * 60 + m - menos
    return f"{m // 60:02d}:{m % 60:02d}"


def dias_intradia(df, horario):
    """Cada sesion: (posicion de la vela que cierra al empezar la ultima media hora, direccion de la manana)."""
    tz, _, med, fin_ini, fin = horario
    loc = df.index.tz_convert(tz)
    clave = {(t.date(), f"{t:%H:%M}"): i for i, t in enumerate(loc)}
    c = df["close"].to_numpy(float)
    fechas = sorted({t.date() for t in loc})
    out, previo = [], None
    for f in fechas:
        i_med, i_ent, i_fin = (clave.get((f, _hm(x))) for x in (med, fin_ini, fin))
        if previo is not None and i_med is not None and i_ent is not None:
            r1 = c[i_med] / c[previo] - 1                       # noche + primera media hora
            out.append((i_ent, int(np.sign(r1)), r1, i_fin))
        if i_fin is not None:
            previo = i_fin
    return out


def senal_intradia(df15, horario, a=None):
    """En vivo: si la ultima vela cerrada es la que abre la ultima media hora de HOY, opera en la direccion de la
    manana. SL 1 ATR, TP 3 ATR (casi nunca llega: sale por tiempo al cierre, a los 30 min). (dir, e, sl, tp) o None."""
    if df15 is None or len(df15) < 60 or not horario:
        return None
    dias = dias_intradia(df15.iloc[-400:], horario)
    if not dias or dias[-1][0] != len(df15.iloc[-400:]) - 1 or not dias[-1][1]:
        return None
    d = dias[-1][1]
    e = float(df15["close"].iloc[-1])
    a = a or float(bd.atr(df15).iloc[-1])
    return d, e, e - d * a, e + d * 3 * a


def examen_5m(clave, coste):
    """El mismo gatillo probado en velas de 5M (para quien entra en 5M): n, R medio y acierto. Solo informa."""
    try:
        r = examen_piezas(bd.historial(clave, "5m"), coste)
    except Exception:
        r = None
    return {"n": r["n"], "base": r["base"], "acierto": r["acierto"]} if r else None


def examen_intradia(df, coste, horario):
    """Prueba el momentum intradia con las sesiones reales del historial (con spread), validado fuera de muestra."""
    if not horario or df is None or len(df) < 400:
        return None
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    a = bd.atr(df).to_numpy()
    rs = []
    for i, d, _, _ in dias_intradia(df, horario):
        if d and i + 2 < len(c):
            r, _ = simular(o, h, l, c, i, d, c[i], c[i] - d * a[i], c[i] + d * 3 * a[i], coste, max_velas=2)
            if r is not None:
                rs.append(r)
    if not rs:
        return {"n": 0, "r": 0.0, "acierto": 0.0, "usa": False, "horario": list(horario)}
    k = int(len(rs) * 0.6)
    m1, m2 = (float(np.mean(x)) if x else 0.0 for x in (rs[:k], rs[k:]))
    return {"n": len(rs), "r": float(np.mean(rs)), "acierto": float(np.mean([x > 0 for x in rs])),
            "usa": len(rs) >= 25 and m1 > 0 and m2 > 0, "horario": list(horario)}


def texto_examen(nombre, ex):
    """El examen en linea en 2 lineas: como gana en este mercado y que piezas usa."""
    if not ex:
        return f"🧪 {nombre}: sin historial suficiente para el examen"
    nombres = {"barrido": "barrido", "estructura": "BOS/ChoCH", "parcial": "TP1", "reversion": "reversión"}
    usa = [v for k, v in nombres.items() if ex[k]["usa"]]
    g = ex.get("gestion") or {}
    return (f"🧪 {nombre} · {ex['dias']} días reales: {ex['n']} ops · {g.get('r', ex['base']):+.2f}R/op · "
            f"acierto {100 * g.get('acierto', ex['acierto']):.0f}%\n"
            f"Usa: TP {g.get('tp_r', 1.5):g}R{' + SL a la entrada en 1R' if g.get('be') else ''}"
            + (f", {', '.join(usa)}" if usa else "")
            + (" · no opera contra la tendencia de 15M" if ex.get("contra_ema", {}).get("bloquea") else "")
            + ("\n🔬 Física: " + ", ".join(FISICA[k] for k, v in ex["fisica"].items() if v["usa"])
               if any(v["usa"] for v in (ex.get("fisica") or {}).values()) else "")
            + (f"\n🧩 Segundo cerebro: {ex['meta']['n']} ops · {ex['meta']['r']:+.2f}R (vs {ex['meta']['r_todas']:+.2f}R todas)"
               if (ex.get("meta") or {}).get("usa") else "")
            + (f"\n🗜 TTM Squeeze (Carter): {ex['squeeze']['n']} ops · {ex['squeeze']['r']:+.2f}R"
               if (ex.get("squeeze") or {}).get("usa") else "")
            + (f"\n🕯 Velas de giro (Nison): {ex['velas']['n']} ops · {ex['velas']['r']:+.2f}R"
               if (ex.get("velas") or {}).get("usa") else "")
            + (f"\n📅 Días buenos (Almanac): {', '.join(DIAS_ES[k] for k in ex['estacional']['dias'])}"
               if (ex.get("estacional") or {}).get("usa") else "")
            + (f"\n🧘 Sin revancha: tras un stop espera 16 velas ({ex['calma']['r']:+.2f}R/op)"
               if (ex.get("calma") or {}).get("usa") else "")
            + (f"\n📈 Stop dinámico: {ex['trailing']['r']:+.2f}R/op" if (ex.get("trailing") or {}).get("usa") else "")
            + (f"\n📊 Flujo de órdenes: {ex['flujo']['n']} ops · {ex['flujo']['r']:+.2f}R"
               if (ex.get("flujo") or {}).get("usa") else "")
            + (f"\n🧠 Transformer: {ex['transformer']['n']} ops · {ex['transformer']['r']:+.2f}R"
               if (ex.get("transformer") or {}).get("usa") else "")
            + (f"\n🐝 Enjambre: {ex['enjambre']['n']} ops · {ex['enjambre']['r']:+.2f}R"
               if (ex.get("enjambre") or {}).get("usa") else "")
            + (f"\n⏱ En 5M: {ex['en_5m']['n']} entradas · {ex['en_5m']['base']:+.2f}R · acierto "
               f"{100 * ex['en_5m']['acierto']:.0f}%" if ex.get("en_5m") and ex["en_5m"]["n"] else "")
            + (f"\n⏰ Momentum intradía: {ex['intradia']['n']} sesiones · {ex['intradia']['r']:+.2f}R · acierto "
               f"{100 * ex['intradia']['acierto']:.0f}% → {'✅ lo uso' if ex['intradia']['usa'] else '❌ no'}"
               if ex.get("intradia") and ex["intradia"]["n"] else ""))


def piezas_vivas(df15, d):
    """Lo que dicen ahora las piezas en la ultima vela de 15M (para la direccion d de la lectura)."""
    df = df15.iloc[-400:]
    est = estructura(df)
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    i = len(c) - 1
    g = _gatillo_en(o, h, l, c, float(bd.atr(df).iloc[-1]), i, d) if d else None
    k0 = g[2] if g else max(0, i - 4)
    barr = bool((est["barrido_alc"] if d > 0 else est["barrido_baj"])[k0:i + 1].any()) if d else False
    neto, alc, baj, m, z = reversion_votos(df, est)
    sr = senal_reversion(o, c, alc, baj, m, float(bd.atr(df).iloc[-1]), i)
    return {"barrido": barr, "estr": int(est["estr"][i]), "reversion": sr, "rev_alc": float(alc[i]),
            "rev_baj": float(baj[i]), "z": float(z[i])}


def objetivo_tp(e, sl, d, niv, rr_min=1.2):
    """TP en el primer nivel de la lectura con R:R >= 1,2; si no hay, 1,5 R."""
    riesgo = abs(e - sl)
    lista = niv["resistencias"] if d > 0 else niv["soportes"]
    for nombre, x in lista:
        if (x - e) * d > 0 and abs(x - e) / riesgo >= rr_min:
            return float(x), nombre
    return float(e + d * 1.5 * riesgo), "1,5 R"


def razones(L, d):
    """Por que la jefa decide eso: lo que leyo a favor y en contra."""
    pro, contra = [], []
    tend, reg = L["tend"], L["reg"]
    tfs = [tf for tf in ("1D", "4H", "1H") if tend["tf"].get(tf) == d]
    (pro if len(tfs) >= 2 else contra).append(f"tendencia {'/'.join(tfs) or 'ninguna'} a favor")
    m = tend["mom20"] * d
    if abs(m) >= 0.5:
        (pro if m > 0 else contra).append(f"momentum 20d {tend['mom20']:+.1f}σ")
    for x in L["inter"]:
        if x["favorece"]:
            (pro if x["favorece"] == d else contra).append(f"{x['nombre']} {'a favor' if x['favorece'] == d else 'en contra'}")
    for clave, nombre in (("noticias", "noticias"), ("analistas", "páginas de trading")):  # (extras: en decidir)
        n = L.get(clave)
        if n and n.get("dir"):
            (pro if n["dir"] == d else contra).append(f"{nombre} {n['alcistas']}▲/{n['bajistas']}▼")
    if L["mod"]["ventaja"]:
        (pro if (L["mod"]["prob"] - 0.5) * d > 0 else contra).append(f"modelo {100 * L['mod']['prob']:.0f}% sube")
    if reg["tipo"] == "TENDENCIA":
        pro.append(f"régimen de tendencia (ADX {reg['adx']:.0f})")
    if L["vol"]["compresion"]:
        pro.append("compresión: se viene movimiento")
    return pro, contra


def decidir(L, votos, df15, pesos=None, examen=None):
    """LA JEFA DECIDE CON TODO LO QUE LEE: grafico, intermercado, modelo, noticias y paginas de trading.
    Las ballenas son una opinion mas (cada una suma o resta 8 puntos), no mandan. Opera cuando su score llega a
    +-25 y el grafico de 15M da el momento (retroceso y vela que reanuda). ⭐ 25-44 (riesgo a la mitad),
    ⭐⭐ 45-59, ⭐⭐⭐ 60 o mas. Con `examen`, suma las piezas que aprobaron en este mercado: estructura BOS/ChoCH
    (+-8), barrido de liquidez (+10), TP1 + break-even y el modo REVERSION cuando no hay entrada de tendencia."""
    if not L:
        return None
    pesos = pesos or {}
    ex = examen or {}
    usa = lambda k: bool(ex.get(k, {}).get("usa"))
    base = puntuar_votos(L["sesgo"]["detalle"], pesos) if L["sesgo"].get("detalle") else L["sesgo"]["score"]
    neto = sum(v["dir"] * v["peso"] * pesos.get(f"ballena {v['ballena']}", 1.0) for v in votos)
    score = float(np.clip(base + 8 * neto, -100, 100))
    pz = None
    if ex and df15 is not None and len(df15) >= 30:
        try:
            pz = piezas_vivas(df15, int(np.sign(score)))
        except Exception:
            pz = None
    extra_fuentes, pro_extra, contra_extra = {}, [], []
    if pz and usa("estructura") and pz["estr"]:
        score = float(np.clip(score + 8 * pz["estr"] * pesos.get("estructura 15M", 1.0), -100, 100))
        extra_fuentes["estructura 15M"] = pz["estr"]
        (pro_extra if pz["estr"] == np.sign(score) else contra_extra).append(
            "estructura 15M " + ("alcista" if pz["estr"] > 0 else "bajista") + " (BOS/ChoCH)")

    def por_reversion(motivo, paso):
        """Sin entrada de tendencia: la jefa mira si hay una REVERSION aprobada por el examen."""
        r = pz["reversion"] if pz and usa("reversion") else None
        if r and score * r[0] > -45:                            # la lectura no puede estar fuerte en contra
            d, e, sl, tp = r
            fu = {f: dd for f, dd, _ in L["sesgo"].get("detalle", []) if dd}
            fu["reversión 15M"] = d
            pct = pz["rev_alc"] if d > 0 else pz["rev_baj"]
            return {"fuentes": fu, "tipo": "decision", "modo": "REVERSIÓN", "dir": d, "estrellas": 1,
                    "score": score, "base": base, "titulo": "REVERSIÓN A LA MEDIA (riesgo a la mitad)",
                    "plan": {"entrada": e, "tp": tp, "sl": sl, "tf": "15m", "donde": "media de 20",
                             "tp1": e + d * abs(e - sl) if usa("parcial") else None, "expira_min": 75},
                    "a_favor": [v for v in votos if v["dir"] == d], "en_contra": [v for v in votos if v["dir"] == -d],
                    "pro": [f"consenso de reversión {pct:.0f}% (Z {pz['z']:+.1f})"]
                           + (["barrido de liquidez"] if pz["barrido"] else []),
                    "contra": [f"la lectura va {'a favor' if score * d > 0 else 'en contra'} (score {score:+.0f})"],
                    "riesgo_x": 0.5}
        return {"tipo": "descartada", "motivo": motivo, "dir": int(np.sign(score)), "score": score, "paso": paso,
                "frenada": paso == 2 and bool(gatillo(df15, int(np.sign(score)))) if df15 is not None and score else False}

    hi = ex.get("intradia") or {}
    si = senal_intradia(df15, tuple(hi["horario"])) if hi.get("usa") and hi.get("horario") else None
    if si:
        d, e, sl, tp = si
        return {"fuentes": {"momentum intradía": d}, "tipo": "decision", "modo": "INTRADÍA", "dir": d,
                "estrellas": 1, "score": score, "base": base, "titulo": "MOMENTUM DE CIERRE (riesgo a la mitad)",
                "plan": {"entrada": e, "tp": tp, "sl": sl, "tf": "15m", "donde": "cierre de la sesión",
                         "expira_min": 30},
                "a_favor": [v for v in votos if v["dir"] == d], "en_contra": [v for v in votos if v["dir"] == -d],
                "pro": [f"la mañana fue {'alcista' if d > 0 else 'bajista'}: la última media hora suele seguirla "
                        f"({hi['n']} sesiones, acierto {100 * hi['acierto']:.0f}%)"],
                "contra": [] if score * d >= 0 else [f"la lectura va en contra (score {score:+.0f})"], "riesgo_x": 0.5}
    if abs(score) < UMBRAL_SCORE:
        return por_reversion(f"lectura sin fuerza (score {score:+.0f})", 0)
    d = 1 if score > 0 else -1
    if L["tend"]["z4h"] * d >= 2.5:
        return por_reversion("precio muy estirado: espero un retroceso", 1)
    if ex.get("contra_ema", {}).get("bloquea") and df15 is not None and len(df15) >= 200:
        cc = df15["close"]
        e50, e200 = cc.ewm(span=50).mean().iloc[-1], cc.ewm(span=200).mean().iloc[-1]
        fondo = 1 if e50 > e200 and cc.iloc[-1] > e200 else -1 if e50 < e200 and cc.iloc[-1] < e200 else 0
        if fondo == -d:
            return por_reversion("la lectura va contra la tendencia de 15M (EMA 50/200) y aquí eso pierde", 1)
        if fondo == 0:
            return por_reversion("tendencia de 15M sin definir (EMA 50/200 mezcladas): el examen no la probó", 1)
    g = gatillo(df15, d)
    if not g:
        return por_reversion("esperando el momento en 15M (retroceso y vela que reanuda)", 2)
    e, sl = g
    fx = {k: v for k, v in (ex.get("fisica") or {}).items() if v.get("usa") and v.get("umbral") is not None}
    if fx:
        ahora = fisica(df15.iloc[-300:])
        for k, v in fx.items():
            x = ahora[k][-1]
            if np.isfinite(x) and x < v["umbral"]:
                return por_reversion(f"física: {FISICA[k]} {x:.2f} bajo su umbral {v['umbral']:.2f} "
                                     f"(mercado con ruido, el examen dice que ahí pierde)", 2)
            pro_extra.append(f"física: {FISICA[k]} {x:.2f} ✓")
    enj = ex.get("enjambre") or {}
    if enj.get("usa") and enj.get("umbral") is not None:
        dfe = df15.iloc[-400:]
        ctx = contexto_enjambre(dfe)
        i = len(dfe) - 1
        gg = _gatillo_en(*(dfe[x].to_numpy(float) for x in ("open", "high", "low", "close")),
                         float(ctx["atr"][-1]), i, d)
        v = votos_agentes(ctx, i, d, enj.get("umbrales"), set(enj.get("horas", [])), gg[2] if gg else None)
        x = consenso(v, enj["pesos"])
        if x < enj["umbral"]:
            return por_reversion(f"🐝 el enjambre no la aprueba ({100 * x:.0f}% < {100 * enj['umbral']:.0f}%)", 2)
        pro_extra.append(f"🐝 enjambre {100 * x:.0f}% a favor")
    if usa("flujo") and "volume" in df15:
        fl = flujo_bvc(df15.iloc[-200:])[-1]
        if not np.isfinite(fl) or fl * d < 0.1:
            return por_reversion(f"📊 flujo de órdenes sin fuerza a favor ({100 * (fl if np.isfinite(fl) else 0):+.0f}%)", 2)
        pro_extra.append(f"📊 flujo de órdenes {100 * fl:+.0f}% a favor (compras/ventas agresivas)")
    if usa("squeeze") and not squeeze_ttm(df15.iloc[-200:])[-1]:
        return por_reversion("🗜 sin TTM Squeeze reciente (el examen dice que sin compresión pierde)", 2)
    if usa("squeeze"):
        pro_extra.append("🗜 salida de un TTM Squeeze (volatilidad comprimida)")
    if usa("velas"):
        ov, hv, lv, cv = (df15[x].to_numpy(float)[-3:] for x in ("open", "high", "low", "close"))
        if not vela_giro(ov, hv, lv, cv, 2, d):
            return por_reversion("🕯 sin vela de giro (envolvente o martillo) a favor", 2)
        pro_extra.append("🕯 vela de giro a favor (Nison)")
    dia_flojo = usa("estacional") and int(df15.index[-1].dayofweek) not in ex["estacional"]["dias"]
    if dia_flojo:                                              # opera todos los dias: el dia flojo va a la mitad
        contra_extra.append(f"📅 hoy ({DIAS_ES[int(df15.index[-1].dayofweek)]}) es día flojo en este mercado: riesgo a la mitad")
    if usa("meta") and ex["meta"].get("modelo"):
        try:
            dfm = df15.iloc[-400:]
            pm = float(prob_meta(ex["meta"]["modelo"], _x_meta(rasgos_meta(dfm), [len(dfm) - 1], [d]))[0])
        except Exception:
            pm = None
        if pm is not None:
            if pm < ex["meta"]["umbral"]:
                return por_reversion(f"🧩 el segundo cerebro la ve floja ({100 * pm:.0f}% < {100 * ex['meta']['umbral']:.0f}%)", 2)
            pro_extra.append(f"🧩 segundo cerebro: {100 * pm:.0f}% de probabilidad de ganar")
    if usa("transformer"):
        try:
            pr = pronostico_ia([df15["close"].to_numpy(float)[-256:]])
        except Exception:
            pr = None
        if pr and pr[0] != d:
            return por_reversion("🧠 el Transformer (Chronos) no ve el movimiento a favor", 2)
        if pr:
            pro_extra.append("🧠 Transformer (Chronos) pronostica a favor")
    if pz and pz["barrido"]:
        if usa("barrido"):
            score = float(np.clip(score + 10 * d * pesos.get("barrido 15M", 1.0), -100, 100))
            extra_fuentes["barrido 15M"] = d
        pro_extra.append("barrido de liquidez en el retroceso")
    tp, donde = objetivo_tp(e, sl, d, L["niv"])
    g_ex = ex.get("gestion") or {}
    if g_ex.get("tp_r"):                                        # el TP que el examen probo en ESTE mercado
        tope = e + d * g_ex["tp_r"] * abs(e - sl)
        if (tp - tope) * d > 0 or abs(tp - e) < abs(tope - e) * 0.8:
            tp, donde = float(tope), f"{g_ex['tp_r']:g}R (examen)"
    trail = None
    if usa("trailing"):                                         # el examen prefirio dejar correr con stop dinamico
        tp, donde, trail = e + d * 5 * abs(e - sl), "5R con stop dinámico (examen)", 1.0
    a = abs(score)
    estrellas = 3 if a >= 60 else 2 if a >= 45 else 1
    pro, contra = razones(L, d)
    pro += pro_extra
    contra += contra_extra
    mitad = estrellas == 1 or dia_flojo
    for x in L.get("extras", []):
        if x.get("dir"):
            (pro if x["dir"] == d else contra).append(x["fuente"])
        if x.get("riesgo_mitad"):
            mitad = True
            contra.append(x["texto"].replace("⚠ ", ""))
    fuentes = {f: dd for f, dd, _ in L["sesgo"].get("detalle", []) if dd}
    fuentes.update(extra_fuentes)
    fuentes.update({f"ballena {v['ballena']}": v["dir"] for v in votos})
    return {"fuentes": fuentes, "tipo": "decision", "modo": "TENDENCIA", "dir": d, "estrellas": estrellas,
            "score": score, "base": base,
            "titulo": {3: "DECISIÓN FUERTE", 2: "DECISIÓN", 1: "OPORTUNIDAD (riesgo a la mitad)"}[estrellas],
            "plan": {"entrada": e, "tp": tp, "sl": sl, "tf": "15m", "donde": donde,
                     "tp1": e + d * abs(e - sl) if usa("parcial") and abs(tp - e) > abs(e - sl) * 1.05 else None,
                     "be": bool(g_ex.get("be")) and abs(tp - e) > abs(e - sl) * 1.05 and not trail,
                     "trail": trail},
            "a_favor": [v for v in votos if v["dir"] == d], "en_contra": [v for v in votos if v["dir"] == -d],
            "pro": pro, "contra": contra, "riesgo_x": 0.5 if mitad else 1.0}


def valor_001(nombre):
    return float(bd.CONFIG["valor_001"].get(registrar(nombre), 0.01))


def texto_decision(nombre, dec, L, capital=None):
    """La senal en pocas lineas: que hacer, a que precio, con cuantos lotes y por que."""
    f = bd.fmt
    p, d = dec["plan"], dec["dir"]
    riesgo, premio = abs(p["entrada"] - p["sl"]), abs(p["tp"] - p["entrada"])
    r_usd = riesgo * valor_001(nombre)
    cap = capital or CAPITAL["inicial"]
    lot = lotes_para(cap * dec.get("riesgo_x", 1.0), r_usd)
    li = [f"{'⭐' * dec['estrellas']} {dec['titulo']} · {nombre} · {bd.NOMBRE_TF.get(dec['plan'].get('tf', '15m'), '15M')} · "
          f"score {dec['score']:+.0f}",
          f"🎯 Entrada {f(p['entrada'])} · TP {f(p['tp'])} · SL {f(p['sl'])} (1:{premio / riesgo:.1f})",
          f"💵 {lot:.2f} lotes · arriesgas ${r_usd * lot / 0.01:.2f} → ganas ${premio * valor_001(nombre) * lot / 0.01:.2f}",
          f"⏱ Válida entre {f(p['entrada'] - d * 0.5 * riesgo)} y {f(p['entrada'] + d * 0.3 * riesgo)}"]
    if p.get("tp1"):
        li.append(f"🎯 TP1 {f(p['tp1'])}: cierra 50% y SL a la entrada")
    if p.get("trail"):
        li.append(f"📈 Stop dinámico: desde {f(p['entrada'] + d * riesgo)} (+1R) el SL sigue al cierre de cada vela a 1R de distancia")
    if p.get("be"):
        li.append(f"🛡 En {f(p['entrada'] + d * riesgo)}: SL a la entrada")
    if dec.get("modo") == "REVERSIÓN":
        li.append("↩️ Reversión a la media: máximo 75 min")
    if dec.get("modo") == "INTRADÍA":
        li.append("⏰ Ciérrala al final de la sesión (30 min) aunque no llegue al TP")
    if dec["pro"]:
        li.append("✅ " + ", ".join(dec["pro"][:3]))
    if dec["contra"]:
        li.append("⚠ " + ", ".join(dec["contra"][:2]))
    if L and L.get("proxima"):
        li.append(f"📅 {L['proxima']['titulo']} {_cuando(L['proxima']['hora'])} NY")
    li.append(f"📈 Capital ${cap:.2f}")
    return "\n".join(li)


def seguir(abierta, velas):
    """Resultado de la operacion abierta con las velas cerradas despues de la entrada: 'tp', 'sl', 'tp1' (50 % en
    1R y SL a break-even; deja la hora en abierta['t_evento']), 'expira' o None."""
    if velas is None or velas.empty:
        return None
    t0 = pd.Timestamp(abierta["t"])
    v = velas[velas.index > t0]
    d, tp, sl = abierta["dir"], abierta["tp"], abierta["sl"]
    tp1 = abierta.get("tp1") if not abierta.get("tp1_ok") else None
    for t, x in v.iterrows():
        if (x["low"] <= sl) if d > 0 else (x["high"] >= sl):
            return "sl"
        if (x["high"] >= tp) if d > 0 else (x["low"] <= tp):
            return "tp"
        if abierta.get("trail"):
            r0 = abierta.get("r0") or abs(abierta["entrada"] - sl)
            mejor = abierta.get("mejor", abierta["entrada"])
            mejor = max(mejor, x["close"]) if d > 0 else min(mejor, x["close"])   # sigue al CIERRE (como el examen)
            abierta["mejor"] = float(mejor)
            nuevo = mejor - d * abierta["trail"] * r0
            if (mejor - abierta["entrada"]) * d >= r0 and (nuevo - sl) * d >= 0.5 * r0:
                abierta["sl_nuevo"], abierta["t_evento"] = float(nuevo), str(t)
                return "trail"
        if tp1 is not None and ((x["high"] >= tp1) if d > 0 else (x["low"] <= tp1)):
            abierta["t_evento"] = str(t)
            return "tp1"
        uno = abierta["entrada"] + d * abs(abierta["entrada"] - sl) if abierta.get("be") else None
        if uno is not None and not abierta.get("be_ok") and ((x["high"] >= uno) if d > 0 else (x["low"] <= uno)):
            abierta["t_evento"] = str(t)
            return "be"
    if len(v) and v.index[-1] - pd.Timestamp(abierta.get("t0", abierta["t"])) >= pd.Timedelta(
            minutes=abierta.get("expira_min", 24 * 60)):
        return "expira"
    return None


class Memoria:
    def __init__(self, ruta):
        self.ruta, self.d = ruta, {"usados": [], "abiertas": {}, "lecturas": []}
        try:
            with open(ruta, encoding="utf-8") as fh:
                self.d.update(json.load(fh))
        except Exception:
            pass

    def guardar(self):
        self.d["usados"], self.d["lecturas"] = self.d["usados"][-2000:], self.d["lecturas"][-50:]
        tmp = self.ruta + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.d, fh, ensure_ascii=False, default=str)
        os.replace(tmp, self.ruta)


_LECTURAS, _EXT = {}, {"t": 0.0, "d": None}


def lectura_cacheada(nombre, max_min=60):
    """La lectura del mercado se recalcula como mucho cada hora (el modelo tarda)."""
    x = _LECTURAS.get(nombre)
    if x and time.time() - x[0] < max_min * 60:
        return x[1]
    if time.time() - _EXT["t"] > 3 * 3600 or _EXT["d"] is None:
        _EXT["d"], _EXT["t"] = cargar_externos(), time.time()
    h1, diario = cargar(nombre)
    if h1 is None or len(h1) < 800:
        return None
    fam = MERCADOS[nombre][3]
    try:
        nt = sentimiento(nombre, fam)
    except Exception:
        nt = None
    try:
        an = sentimiento(nombre, fam, paginas_trading(nombre))
    except Exception:
        an = None
    try:
        ex = lecturas_extra(nombre, fam)
    except Exception as e:
        print(f"  ! más lecturas {nombre}: {e}", flush=True)
        ex = []
    L = leer(nombre, h1, diario, _EXT["d"], fam, nt, calendario(), an, ex)
    _LECTURAS[nombre] = (time.time(), L)
    return L


JEFA_CHATS_EXTRA = ["5880373359"]                 # mas ids que reciben a la jefa (pedido del usuario)


def chats_jefa():
    """La jefa manda a sus DOS chats: el de la Ballena Riki/Dorada y el otro id (secreto TELEGRAM_CHAT_IDS, que el
    flujo le pasa como JEFA_CHAT_IDS). Sin repetir."""
    ids = (bd._chats() + [i.strip() for i in os.environ.get("JEFA_CHAT_IDS", "").replace(";", ",").split(",")]
           + JEFA_CHATS_EXTRA)
    return list(dict.fromkeys(i for i in ids if i))


def franja(d, operar=True):
    """La franja de color de la primera linea: se ve en la notificacion antes de abrir el mensaje."""
    if not operar:
        return "⬜⬜⬜ SOLO PARA MIRAR ⬜⬜⬜"
    return "🟩🟩🟩 ¡OPERA AHORA! · COMPRA 🟩🟩🟩" if d > 0 else "🟥🟥🟥 ¡OPERA AHORA! · VENTA 🟥🟥🟥"


# 🔕 Pedido de Riki: por Telegram SOLO lo que es para operar (entradas, salidas, mover SL) y las noticias.
# Lecturas, panel, examenes, brujula y resumenes se siguen calculando y quedan en el registro, sin mandarse.
SOLO_OPERAR = True


# 🔕 Pedido del usuario (15-dic-2026): "Quiero F4 y Segundo toque, el que acabamos de integrar a la jefa". A Telegram
# SOLO llegan los mensajes de 🧭 F4 (entrada, ✔️ confirmación y cierre) y de 🎯 2.º TOQUE (entrada y cierre). Todo lo
# demás se sigue calculando y queda en el registro, pero no se manda. Para volver a como estaba: SOLO_F4_Y_2TOQUE = False
SOLO_F4_Y_2TOQUE = True
# 16-dic-2026: "que solo lleguen los mensajes de William y cuáles más que son buenos" → se suman 📉📈 Williams %R 30m,
# 🥇 Oro cansancio con Williams %R(10) (O2: aprobó 3 exámenes y sigue +0,19R/op en las dos mitades de oct→dic) y
# ✅ F6 (+0,38R/op, positivo en las dos mitades). F4 (+0,31R) y 2.º toque (+0,21R) siguen.
AVISOS_AMPLIOS = ("🧭 F4 ·", "✔️ F4 CONFIRMADO", "· F4 ·", "2.º TOQUE", "WILLIAMS %R", "Williams %R(10)",
                  "✅ F6 ·", "· F6 ·")              # lista amplia (se guarda; para usarla: AVISOS_PERMITIDOS = AVISOS_AMPLIOS)
AVISOS_WILLIAMS_Y_2TOQUE = ("WILLIAMS %R", "2.º TOQUE")
# 16-dic: "solo deja William y vamos a perfeccionarla" → a Telegram SOLO llega 📉📈 Williams %R 30m.
# Lo demás se sigue midiendo en papel. Para volver: AVISOS_PERMITIDOS = AVISOS_WILLIAMS_Y_2TOQUE (o AVISOS_AMPLIOS)
AVISOS_PERMITIDOS = ("WILLIAMS %R",)
# 🔱 20-dic-2026: "lo montes a la jefa al bot y que me envíe mensajes al Telegram" → se suma el MAPA DIVINO
# (mapa_divino.py). Para quitarlo: mapa_divino.ACTIVO = False (o sacar "MAPA DIVINO" de esta lista).
AVISOS_PERMITIDOS = AVISOS_PERMITIDOS + ("MAPA DIVINO",)
# 🕯 20-dic-2026: "Y este también móntalo a la jefa … se va a llamar vela mecha" → VELA MECHA (vela_mecha.py).
AVISOS_PERMITIDOS = AVISOS_PERMITIDOS + ("VELA MECHA",)
# 🪤 20-dic-2026: "lo incrustas en la jefa y lo llamas la trampa y que me envíes mensajes al Telegram" → LA TRAMPA.
AVISOS_PERMITIDOS = AVISOS_PERMITIDOS + ("LA TRAMPA",)
# 🤖 26-dic-2026: "que la jefa lo corra … activar ya solo ese" → BOT 3 EN 1 (tres_en_uno.py). Con SOLO_3EN1 = True la jefa
# corre ÚNICAMENTE el 3 en 1; todo lo demás queda guardado y apagado. Para volver a la jefa completa: SOLO_3EN1 = False
# (y la variable JEFA_COMPLETA = 1 en GitHub, que instala la IA de noticias).
SOLO_3EN1 = True
# 🤖 29-dic-2026: "apaga todo en el bot y deja solo este cuatro en uno" → BOT 4 EN 1 (cuatro_en_uno.py). Con SOLO_4EN1 = True
# corre ÚNICAMENTE el 4 en 1; el 3 en 1 queda guardado y apagado. Para volver al 3 en 1: SOLO_4EN1 = False
SOLO_4EN1 = True
# 🤖 29-dic-2026: "que el bot me envíe las señales del 3 en 1 como este código, los otros apágalos" → BOT 3 EN 1 SENCILLO
# (sencillo_3en1.py). Con SOLO_SENCILLO encendido corre ÚNICAMENTE ese; el 4 en 1 y el 3 en 1 completo quedan guardados y
# apagados. Para volver al 4 en 1: SOLO_SENCILLO = False
SOLO_SENCILLO = True


def aviso_permitido(msg):
    return not SOLO_F4_Y_2TOQUE or (any(k in msg for k in AVISOS_PERMITIDOS) and "TORNEO EN PAPEL" not in msg)


def enviar(msg, mandar=True, encabezado=None):
    print("\n" + (encabezado + "\n" if encabezado else "") + msg, flush=True)
    if mandar and not aviso_permitido(msg):
        print("  -> 🔕 no se manda (solo F4 y 2.º toque)", flush=True)
        return
    if mandar:
        bd.ENCABEZADO = f"{encabezado}\n{ENCABEZADO}" if encabezado else ENCABEZADO
        ok, r = bd.enviar_telegram(msg, chats=chats_jefa())
        print(f"  -> Telegram: {'OK' if ok else r}", flush=True)


def resultado_usd(ab, res, velas):
    """Ganancia o perdida en $ con los lotes sugeridos (cuenta el 50 % ya cerrado en el TP1)."""
    v, lot = ab.get("valor", 0.01), ab.get("lotes", 0.01)
    resto = 0.5 if ab.get("tp1_ok") else 1.0
    banco = 0.5 * abs(ab["tp1"] - ab["entrada"]) if ab.get("tp1_ok") else 0.0
    if res == "tp":
        mov = (ab["tp"] - ab["entrada"]) * ab["dir"]
    elif res == "sl":
        mov = (ab["sl"] - ab["entrada"]) * ab["dir"]
    else:
        mov = (float(velas["close"].iloc[-1]) - ab["entrada"]) * ab["dir"] if velas is not None and len(velas) else 0.0
    return (banco + resto * mov) * v * lot / 0.01


def limite_diario(mem, ahora=None):
    """Regla de cuenta de fondeo: si hoy ya se perdio el max_perdida_dia_pct del capital, no hay mas entradas."""
    perdida = -(mem.d.get("pnl_dia") or {}).get(f"{bd._ny(ahora):%Y-%m-%d}", 0.0)
    cap0 = mem.d.get("capital", CAPITAL["inicial"]) + perdida          # capital al empezar el dia
    return perdida > 0 and perdida >= cap0 * CAPITAL["max_perdida_dia_pct"] / 100


def stops_hoy(mem, ahora=None):
    return mem.d.get("stops", {}).get(f"{bd._ny(ahora):%Y-%m-%d}", 0)


_TRADUCIDAS = {}


def traducir(texto, destino="es"):
    """El titular en español (Google Translate publico; si falla, MyMemory; si todo falla, el original)."""
    texto = (texto or "").strip()
    if not texto:
        return texto
    if texto in _TRADUCIDAS:
        return _TRADUCIDAS[texto]
    q = bd.requests.utils.quote(texto)
    out = None
    try:
        r = _get(f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl={destino}&dt=t&q={q}")
        j = r.json()
        if j and j[0]:
            out = "".join(x[0] for x in j[0] if x and x[0])
            if j[2] == destino:                                # ya estaba en español
                out = texto
    except Exception:
        out = None
    if not out:
        try:
            r = _get(f"https://api.mymemory.translated.net/get?q={q}&langpair=en|{destino}")
            t = r.json()["responseData"]["translatedText"]
            out = t if t and "MYMEMORY WARNING" not in t.upper() else None
        except Exception:
            out = None
    out = out or texto
    if len(_TRADUCIDAS) > 2000:
        _TRADUCIDAS.clear()
    _TRADUCIDAS[texto] = out
    return out


def aviso_operacion(ab, p):
    """Que hacer con la operacion abierta de ese mercado cuando llega una noticia fuerte."""
    if not ab:
        return ""
    lado = "COMPRA" if ab["dir"] > 0 else "VENTA"
    if p and p != ab["dir"]:
        return f"\n⚠️ En contra de tu {lado}: si va ganando, SL a la entrada; si no, respeta el SL."
    if p == ab["dir"]:
        return f"\n✅ A favor de tu {lado}: déjala correr."
    return f"\n👀 Tienes una {lado} abierta: vigila."


def noticias_importantes(mem, mandar=True):
    """Aviso unico de titulares de alto impacto (Fed, guerra, aranceles, ETF...), maximo 1 por mercado cada hora."""
    vistos = mem.d.setdefault("titulares", [])
    ult = mem.d.setdefault("ult_alerta", {})
    for nombre in MERCADOS:
        if time.time() - ult.get(nombre, 0) < 3600:
            continue
        try:
            lista = titulares(nombre, horas=2)
        except Exception:
            continue
        for n in lista:
            k = n["titulo"].lower()[:80]
            if k in vistos or not es_importante(n["titulo"]):
                continue
            vistos.append(k)
            p = puntuar_ia(n["titulo"], MERCADOS[nombre][3], nombre)
            efecto = "posible impulso ▲" if p > 0 else "posible caída ▼" if p < 0 else "volatilidad: espera a que se calme"
            enviar(f"📰 {nombre} · {n['hora'].tz_convert(NY):%H:%M} NY · {efecto}\n{traducir(n['titulo'])[:160]}"
                   + aviso_operacion(mem.d.get("abiertas", {}).get(nombre), p), mandar)
            ult[nombre] = time.time()
            break
    mem.d["titulares"] = vistos[-500:]


def datos_atrasados(df15, ahora=None, max_min=35, tf_min=15):
    """Minutos de atraso de la ultima vela cerrada de 15M (0 si esta al dia). Yahoo a veces llega tarde o se
    queda en un feriado: decidir con velas viejas es decidir a ciegas."""
    ahora = pd.Timestamp(ahora or datetime.now(bd.UTC))
    ahora = ahora.tz_localize("UTC") if ahora.tzinfo is None else ahora.tz_convert("UTC")
    edad = (ahora - (df15.index[-1] + pd.Timedelta(minutes=tf_min))).total_seconds() / 60
    return int(edad) if edad > max_min else 0


def precio_actual(clave):
    """El ultimo precio conocido (vela de 5M en curso incluida)."""
    try:
        v = bd.obtener(clave, "5m")
        return float(v["close"].iloc[-1]) if v is not None and len(v) else None
    except Exception:
        return None


def llega_tarde(plan, d, precio, max_favor=0.3, max_contra=0.5):
    """No perseguir: si el precio ya se fue mas de 0,3R a favor (o 0,5R en contra) desde la entrada, la senal
    llego tarde y la entrada real seria peor que la probada."""
    if precio is None:
        return ""
    r = abs(plan["entrada"] - plan["sl"]) or 1e-9
    mov = (precio - plan["entrada"]) * d / r
    if mov > max_favor:
        return f"llegó tarde: el precio ya se fue {mov:.2f}R a favor, no la persigo"
    if mov < -max_contra:
        return f"llegó tarde: el precio ya va {-mov:.2f}R en contra, la descarto"
    return ""


def motivo_sin_capital(mem, nombre, riesgo_001):
    """Protege el capital: no opera si el lote minimo arriesga demasiado o si ya hay mucho riesgo junto."""
    cap = mem.d.get("capital", CAPITAL["inicial"])
    if riesgo_001 > cap * CAPITAL["riesgo_max_pct"] / 100:
        return (f"Con 0,01 lotes arriesgarías ${riesgo_001:.2f} = {100 * riesgo_001 / cap:.1f}% de tu capital "
                f"(${cap:.2f}); el máximo seguro es {CAPITAL['riesgo_max_pct']:g}%. Con más capital la tomaría.")
    abiertas = mem.d.get("abiertas", {})
    if len(abiertas) >= CAPITAL["max_abiertas"]:
        return f"Ya hay {len(abiertas)} operaciones abiertas (máximo {CAPITAL['max_abiertas']})."
    fam = MERCADOS[nombre][3]
    misma = [m for m in abiertas if m in MERCADOS and MERCADOS[m][3] == fam]
    if len(misma) >= CAPITAL["max_por_familia"]:
        return f"Ya hay {len(misma)} abiertas en mercados que se mueven juntos ({', '.join(misma)})."
    return ""


def velas_15m_frescas(clave, ahora=None, intentos=12, espera=3.0):
    return velas_frescas(clave, "15m", ahora, intentos, espera)


def velas_frescas(clave, tf, ahora=None, intentos=12, espera=3.0):
    """Las velas cerradas de 15M, esperando unos segundos a que el proveedor publique la que ACABA de cerrar
    (asi la senal sale al instante del cierre y no 15 minutos tarde)."""
    m = bd.TF_MIN[tf]
    df = bd.solo_cerradas(bd.obtener(clave, tf), tf, ahora)
    if ahora is not None:
        return df
    for _ in range(intentos):
        fin = pd.Timestamp.now(tz="UTC").floor(f"{m}min") - pd.Timedelta(minutes=m)
        if df is None or df.empty or df.index[-1] >= fin:
            return df
        if (pd.Timestamp.now(tz="UTC") - fin).total_seconds() > m * 60 + 60:
            return df                                         # ya no es el cierre recien hecho: no esperes
        time.sleep(espera)
        bd._CACHE.pop((clave, tf), None)
        df = bd.solo_cerradas(bd.obtener(clave, tf), tf, ahora)
    return df


def ronda_jefa(mem, mandar=True, ahora=None):
    """Una pasada: sigue las operaciones abiertas y busca la mejor decision en cada mercado abierto."""
    enviados = 0
    mem.d.setdefault("capital", CAPITAL["inicial"])
    try:       # marcador en sombra: sigue en silencio cada senal de cada ballena para saber a cual creerle
        n = sombra.seguir(mem, lambda m: bd.solo_cerradas(bd.historial(registrar(m), "15m"), "15m", ahora))
        if n:
            print(f"  🐋 sombra: {n} señales de ballenas cerradas", flush=True)
    except Exception as e:
        print(f"  ! sombra: {e}", flush=True)
    eventos = calendario()
    for nombre in MERCADOS:
        if not bd.mercado_abierto(MERCADOS[nombre][3], ahora):
            continue
        clave = registrar(nombre)
        ab = mem.d["abiertas"].get(nombre)
        if ab:
            try:
                velas = bd.solo_cerradas(bd.obtener(clave, "5m"), "5m", ahora)
                if velas is not None and len(velas):
                    ab["precio"] = float(velas["close"].iloc[-1])          # para el panel: como va
                res = seguir(ab, velas)
            except Exception:
                velas, res = None, None
            if res == "be":
                ab["be_ok"], ab["sl"], ab["t"] = True, ab["entrada"], ab.pop("t_evento", ab["t"])
                enviar(f"🛡 SIN RIESGO · {'COMPRA' if ab['dir'] > 0 else 'VENTA'} {nombre}: llegó a +1R, mueve el SL a la "
                       f"entrada {bd.fmt(ab['entrada'])}.\nLo peor ya es salir en cero; sigue hacia el TP {bd.fmt(ab['tp'])}.",
                       mandar)
                enviados += 1
                mem.guardar()
                continue
            if res == "trail":
                ab["sl"], ab["t"] = ab.pop("sl_nuevo"), ab.pop("t_evento", ab["t"])
                asegura = (ab["sl"] - ab["entrada"]) * ab["dir"] / (ab.get("r0") or 1)
                enviar(f"📈 STOP DINÁMICO · {'COMPRA' if ab['dir'] > 0 else 'VENTA'} {nombre}: sube el SL a "
                       f"{bd.fmt(ab['sl'])} (aseguras {asegura:+.1f}R).\nSigue corriendo hacia {bd.fmt(ab['tp'])}.", mandar)
                enviados += 1
                mem.guardar()
                continue
            if res == "tp1":
                ab["tp1_ok"], ab["sl"], ab["t"] = True, ab["entrada"], ab.pop("t_evento", ab["t"])
                banco = 0.5 * abs(ab["tp1"] - ab["entrada"]) * ab.get("valor", 0.01) * ab.get("lotes", 0.01) / 0.01
                enviar(f"🎯 TP1 ✓ · {'COMPRA' if ab['dir'] > 0 else 'VENTA'} {nombre}: cierra el 50% en "
                       f"{bd.fmt(ab['tp1'])} (+${banco:.2f}) y mueve el SL a la entrada {bd.fmt(ab['entrada'])}.\n"
                       f"El resto sigue hacia el TP {bd.fmt(ab['tp'])} sin riesgo.", mandar)
                enviados += 1
                mem.guardar()
                continue
            if res:
                usd = resultado_usd(ab, res, velas)
                mem.d["capital"] = round(mem.d["capital"] + usd, 2)
                aprender(mem, ab.get("fuentes"), ab["dir"] if res == "tp" else -ab["dir"] if res == "sl"
                         else int(np.sign(usd)))
                dia_pnl = f"{bd._ny(ahora):%Y-%m-%d}"
                pnl = mem.d.setdefault("pnl_dia", {})
                pnl[dia_pnl] = round(pnl.get(dia_pnl, 0.0) + usd, 2)
                for k in sorted(pnl)[:-7]:
                    pnl.pop(k, None)
                if usd < 0:
                    mem.d.setdefault("ultima_perdida", {})[nombre] = str(pd.Timestamp(ahora) if ahora is not None
                                                                        else pd.Timestamp.now(tz="UTC"))
                if res == "sl" and usd < 0:
                    dia = f"{bd._ny(ahora):%Y-%m-%d}"
                    stops = mem.d.setdefault("stops", {})
                    stops[dia] = stops.get(dia, 0) + 1
                txt = {"tp": "✅ LLEGÓ AL TP", "sl": "🔒 STOP DINÁMICO: salió con ganancia asegurada" if ab.get("trail") and usd > 0
                       else "🛡 BREAK-EVEN: salió en la entrada" if ab.get("tp1_ok") or ab.get("be_ok")
                       else "🛑 TOCÓ EL SL", "expira": "⌛ tiempo cumplido sin llegar: ciérrala a mano"}[res]
                cap = mem.d["capital"]
                enviar(f"{txt} · {'COMPRA' if ab['dir'] > 0 else 'VENTA'} {nombre} ({ab['tf']}) · entrada "
                       f"{bd.fmt(ab['entrada'])} · TP {bd.fmt(ab['tp'])} · SL {bd.fmt(ab['sl'])}\n"
                       f"💵 {usd:+.2f} $ con {ab.get('lotes', 0.01):.2f} lotes · 📈 Capital ${cap:.2f} "
                       f"({100 * (cap / CAPITAL['inicial'] - 1):+.1f}% desde ${CAPITAL['inicial']:g})"
                       + (f"\n⛔ {CAPITAL['max_stops_dia']} stops hoy: paro hasta mañana para proteger tu capital."
                          if res == "sl" and stops_hoy(mem, ahora) >= CAPITAL["max_stops_dia"] else "")
                       + (f"\n⛔ Perdí hoy el {CAPITAL['max_perdida_dia_pct']:g}% del capital (regla de cuentas de fondeo): "
                          f"no abro más hasta mañana." if usd < 0 and limite_diario(mem, ahora) else ""), mandar)
                mem.d["abiertas"].pop(nombre, None)
                enviados += 1
            else:
                continue                                         # una operacion a la vez por mercado
        if stops_hoy(mem, ahora) >= CAPITAL["max_stops_dia"] or limite_diario(mem, ahora):
            continue                                         # protege el capital: no mas entradas hoy
        comun = {}
        for tf in tfs_activos(mem, nombre, clave, mandar):
            n_env, abrio = _decidir_tf(mem, nombre, clave, tf, eventos, mandar, ahora, comun)
            enviados += n_env
            if abrio:
                break                                        # una operacion a la vez por mercado
        fichas = (mem.d.get("panel_tf") or {}).get(nombre) or {}
        if fichas:
            mem.d.setdefault("panel", {})[nombre] = max(fichas.values(), key=preparacion_pct)
    mem.guardar()
    return enviados


def _frenada_panel(mem, nombre, tf, motivo):
    """La señal llegó pero una regla de riesgo la paró: que el panel lo diga en vez de 'falta la vela'."""
    f = (mem.d.get("panel_tf") or {}).get(nombre, {}).get(tf)
    if f is not None:
        f["frenada"], f["paso"] = True, 2
        f["falta"] = f"🚫 la vela rompió pero la frené: {motivo}"


def _decidir_tf(mem, nombre, clave, tf, eventos, mandar, ahora, comun):
    """La decision de la jefa en UNA temporalidad (5M, 15M o 1H) con el examen de esa temporalidad.
    Devuelve (mensajes enviados, abrio operacion)."""
    tfm = bd.TF_MIN[tf]
    NTF = bd.NOMBRE_TF.get(tf, tf)
    try:
        df15 = velas_frescas(clave, tf, ahora)
    except Exception:
        df15 = None
    if df15 is None or len(df15) < 30:
        return 0, False
    atraso = datos_atrasados(df15, ahora, max_min=max(35, 2 * tfm + 5), tf_min=tfm)
    if atraso:
        if tf == "15m":
            mem.d.setdefault("panel", {}).get(nombre, {})["falta"] = f"⏳ datos atrasados {atraso} min: espero velas nuevas"
        print(f"  {nombre} {NTF}: datos atrasados {atraso} min, no decido", flush=True)
        return 0, False
    vela = f"{nombre}|{df15.index[-1]}" if tf == "15m" else f"{nombre}|{tf}|{df15.index[-1]}"
    if vela in mem.d["usados"]:
        return 0, False                                  # cada vela se decide una sola vez
    mem.d["usados"].append(vela)
    mem.d["usados"] = mem.d["usados"][-3000:]
    if "votos" not in comun:
        comun["votos"], errores = recolectar(nombre, ahora)
        for b, e in errores.items():
            print(f"  ! {nombre} · {b}: {e}", flush=True)
        try:
            sombra.anotar(mem, nombre, comun["votos"], ahora)
        except Exception as e:
            print(f"  ! sombra {nombre}: {e}", flush=True)
        try:
            comun["L"] = lectura_cacheada(nombre, max_min=30)
        except Exception as e:
            print(f"  ! lectura {nombre}: {e}", flush=True)
            comun["L"] = None
    votos, L = comun["votos"], comun["L"]
    ex = examen_cacheado(mem, nombre, clave, mandar) if tf == "15m" else examen_tf(mem, nombre, clave, tf)
    dec = decidir(L, votos, df15, {**pesos_aprendidos(mem), **sombra.pesos(mem, nombre)}, ex)
    bloqueo, _ = noticia_cerca(nombre, eventos, ahora)
    try:
        f = ficha_mercado(nombre, dec, L, df15, votos, bloqueo)
        f["tf"] = tf
        mem.d.setdefault("panel_tf", {}).setdefault(nombre, {})[tf] = f
    except Exception as e:
        print(f"  ! panel {nombre}: {e}", flush=True)
    if dec and dec["tipo"] == "decision" and bloqueo:
        dec = {"tipo": "descartada", "motivo": f"noticia fuerte {bloqueo['titulo']} a las "
                                               f"{bloqueo['hora'].tz_convert(NY):%H:%M} NY"}
    if not dec or dec["tipo"] != "decision":
        print(f"  {nombre} {NTF}: sin decisión · {dec['motivo'] if dec else 'sin lectura'}", flush=True)
        return 0, False
    p = dec["plan"]
    p["tf"] = tf
    kx = kelly_x(ex)
    if kx < 1.0:
        dec["riesgo_x"] = round(dec.get("riesgo_x", 1.0) * kx, 3)
        dec.setdefault("contra", []).append(f"medio Kelly del examen: riesgo x{kx:.2f}")
    perd = (mem.d.get("ultima_perdida") or {}).get(nombre)
    if ((ex or {}).get("calma") or {}).get("usa") and perd and \
            (pd.Timestamp(ahora) if ahora is not None else pd.Timestamp.now(tz="UTC")) - pd.Timestamp(perd) < \
            pd.Timedelta(minutes=16 * tfm):
        print(f"  {nombre} {NTF}: 🧘 sin revancha, hubo un stop hace poco (el examen dice que esperar gana)", flush=True)
        _frenada_panel(mem, nombre, tf, "sin revancha tras un stop")
        return 0, False
    juntos = riesgo_correlado(mem.d.get("abiertas"), nombre, dec["dir"])
    if len(juntos) >= 2:
        print(f"  {nombre} {NTF}: ya hay {len(juntos)} operaciones que son la misma apuesta ({', '.join(juntos)})", flush=True)
        _frenada_panel(mem, nombre, tf, f"misma apuesta que {', '.join(juntos)}")
        return 0, False
    if juntos:
        dec["riesgo_x"] = round(dec.get("riesgo_x", 1.0) * 0.5, 3)
        dec.setdefault("contra", []).insert(0, f"ya tienes {juntos[0]} en la misma dirección (se mueven juntos): riesgo a la mitad")
    if tf != "15m" and (mem.d.get("tf_modo", {}).get(nombre, {}).get(tf) == "alineado"):
        try:
            mayor = bd.solo_cerradas(bd.obtener(clave, MAYOR[tf]), MAYOR[tf], ahora)
            cm = mayor["close"]
            tmy = int(np.sign(cm.iloc[-1] - cm.ewm(span=50, adjust=False).mean().iloc[-1]))
        except Exception:
            tmy = 0
        if dec.get("estrellas", 1) < 3 or tmy != dec["dir"]:
            print(f"  {nombre} {NTF}: modo alineado · necesita ⭐⭐⭐ y {bd.NOMBRE_TF[MAYOR[tf]]} a favor "
                  f"(tiene {'⭐' * dec.get('estrellas', 1)}, mayor {tmy:+d})", flush=True)
            _frenada_panel(mem, nombre, tf, "modo alineado: falta ⭐⭐⭐ o TF mayor a favor")
            return 0, False
        dec.setdefault("pro", []).append(f"{bd.NOMBRE_TF[MAYOR[tf]]} a favor (modo alineado, aprobado por el examen)")
    if tf != "15m":
        if dec.get("modo") == "REVERSIÓN":
            p["expira_min"] = 5 * tfm
        else:
            p.setdefault("expira_min", 96 * tfm)
    v = valor_001(nombre)
    tarde = llega_tarde(p, dec["dir"], precio_actual(clave))
    if tarde:
        print(f"  {nombre} {NTF}: {tarde}", flush=True)
        _frenada_panel(mem, nombre, tf, f"llegó tarde: {tarde}")
        return 0, False
    bloqueo_capital = motivo_sin_capital(mem, nombre, abs(p["entrada"] - p["sl"]) * v)
    if bloqueo_capital:
        enviar("📋 SEÑAL SOLO PARA MIRAR (no la cuento como operación)\n" + texto_decision(nombre, dec, L, mem.d["capital"])
               + f"\n⛔ {bloqueo_capital}", mandar and not SOLO_OPERAR, encabezado=franja(dec["dir"], operar=False))
        return 1, False
    enviar(texto_decision(nombre, dec, L, mem.d["capital"]), mandar, encabezado=franja(dec["dir"]) + f" · {NTF}")
    if ahora is None:
        cierre = df15.index[-1] + pd.Timedelta(minutes=tfm)
        print(f"  ⏱ señal de {nombre} {NTF} enviada {(pd.Timestamp.now(tz='UTC') - cierre).total_seconds():.0f} s "
              f"después del cierre de la vela", flush=True)
    mem.d["abiertas"][nombre] = {"dir": dec["dir"], "entrada": p["entrada"], "tp": p["tp"], "sl": p["sl"],
                                 "valor": v, "lotes": lotes_para(mem.d["capital"] * dec.get("riesgo_x", 1.0),
                                                                 abs(p["entrada"] - p["sl"]) * v),
                                 "tf": NTF,
                                 "fuentes": dec.get("fuentes", {}), "modo": dec.get("modo", "TENDENCIA"),
                                 "tp1": p.get("tp1"), "be": p.get("be", False),
                                 "trail": p.get("trail"), "r0": abs(p["entrada"] - p["sl"]),
                                 "expira_min": p.get("expira_min", 24 * 60),
                                 "t": str(df15.index[-1] + pd.Timedelta(minutes=tfm - 1)),   # desde el cierre de la vela
                                 "t0": str(df15.index[-1] + pd.Timedelta(minutes=tfm - 1))}
    return 1, True


# Mercados que se mueven juntos (signo: +1 igual, -1 al reves). Dos ventas en NASDAQ y S&P son casi la misma
# apuesta: la segunda va a la mitad y la tercera no se abre.
GRUPOS_CORR = [{"NASDAQ 100": 1, "S&P 500": 1, "Dow Jones (US30)": 1, "DAX (GER40)": 1},
               # todo lo que se mueve CONTRA el dolar (USD/JPY y USD/CAD van al reves)
               {"Oro (XAU)": 1, "Plata (XAG)": 1, "EUR/USD": 1, "GBP/USD": 1, "AUD/USD": 1, "USD/CAD": -1,
                "USD/JPY": -1}]


def riesgo_correlado(abiertas, nombre, d):
    """Operaciones abiertas en mercados del mismo grupo que equivalen a la misma direccion."""
    out = []
    for g in GRUPOS_CORR:
        if nombre in g:
            for otro, ab in (abiertas or {}).items():
                if otro != nombre and otro in g and ab.get("dir") * g[otro] == d * g[nombre]:
                    out.append(otro)
    return out


TFS_JEFA = ("15m", "1h", "5m")          # la jefa busca oportunidades en todas; opera solo en las que aprueban


def examen_tf(mem, nombre, clave, tf, horas=12):
    """El examen en linea de la jefa en otra temporalidad (5M o 1H), con su propio historial real."""
    exs = mem.d.setdefault("examen_tf", {}).setdefault(nombre, {})
    x = exs.get(tf)
    if x and time.time() - x.get("t", 0) < horas * 3600 and x.get("v") == 6:
        return x.get("res")
    try:
        res = examen_piezas(bd.historial(clave, tf), float(bd.MERCADOS[clave].get("spread", 0.0)))
    except Exception as e:
        print(f"  ! examen {nombre} {tf}: {e}", flush=True)
        res = None
    exs[tf] = {"t": time.time(), "res": res, "v": 6}
    return res


def tf_aprobada(res):
    """Una temporalidad se opera entera si gana en el examen (también en lo más reciente). Si no, pero las entradas
    A FAVOR de la temporalidad mayor sí ganan, se opera en modo "alineado": solo ⭐⭐⭐ y a favor de la mayor.
    Devuelve "todo", "alineado" o "" (no se opera)."""
    g = (res or {}).get("gestion") or {}
    if bool(res) and res.get("n", 0) >= 20 and g.get("r", 0) > 0.05 and g.get("r_reciente", 0) > 0:
        return "todo"
    if (res or {}).get("alineado", {}).get("usa"):
        return "alineado"
    return ""


def quince_aprobada(ex):
    """15M se opera si gana en el examen o si algun filtro aprobado deja un grupo de entradas que gana.
    Si no, la jefa vigila ese mercado sin operar (protege el capital en mercados nuevos que aun no demuestran ventaja)."""
    if not ex:
        return True
    if ((ex.get("gestion") or {}).get("r", ex.get("base", 0))) > 0:
        return True
    for k in ("meta", "enjambre", "transformer", "flujo", "squeeze", "velas", "calma"):
        x = ex.get(k) or {}
        if x.get("usa") and x.get("r", 0) > 0:
            return True
    return any(v.get("usa") and v.get("r", 0) > 0 for v in (ex.get("fisica") or {}).values())


def tfs_activos(mem, nombre, clave, mandar=True):
    """15M si gana su examen (o un filtro aprobado gana); 5M y 1H solo si aprueban el suyo. Avisa cuando cambia."""
    activas = ["15m"] if quince_aprobada(examen_cacheado(mem, nombre, clave, mandar)) else []
    modos = mem.d.setdefault("tf_modo", {}).setdefault(nombre, {})
    for tf in TFS_JEFA:
        if tf != "15m":
            modos[tf] = tf_aprobada(examen_tf(mem, nombre, clave, tf))
            if modos[tf]:
                activas.append(tf)
    previas = mem.d.setdefault("tfs", {}).get(nombre)
    if previas is None or sorted(previas) != sorted(activas):
        res = {tf: (mem.d.get("examen_tf", {}).get(nombre, {}).get(tf) or {}).get("res") for tf in TFS_JEFA if tf != "15m"}
        partes = [f"{bd.NOMBRE_TF[tf]} {'✅' if modos.get(tf) == 'todo' else '⭐⭐⭐ alineado' if modos.get(tf) else '❌'}"
                  + (f" ({res[tf]['gestion']['r']:+.2f}R/op)" if res.get(tf) and res[tf].get("gestion") else "")
                  for tf in TFS_JEFA if tf != "15m"]
        enviar((f"⏱ {nombre}: opero en {', '.join(bd.NOMBRE_TF[t] for t in activas)} · " if activas else
                f"👀 {nombre}: lo vigilo sin operar (aún no gana en su examen) · ")
               + ("" if "15m" in activas else "15M ❌ · ") + " · ".join(partes), mandar and not SOLO_OPERAR)
    mem.d["tfs"][nombre] = activas
    return activas


def examen_cacheado(mem, nombre, clave, mandar=True, horas=12):
    """El examen en linea de las piezas nuevas, repetido cada 12 h con el historial real de 15M. Avisa por Telegram
    cuando cambia lo que la jefa usa en ese mercado."""
    exs = mem.d.setdefault("examen", {})
    x = exs.get(nombre)
    if x and time.time() - x.get("t", 0) < horas * 3600 and (x.get("res") is None or x["res"].get("v") == 6):
        return x.get("res")
    try:
        hist = bd.historial(clave, "15m")
        coste = float(bd.MERCADOS[clave].get("spread", 0.0))
        res = examen_piezas(hist, coste)
        if res is not None:
            res["intradia"] = examen_intradia(hist, coste, horario_intradia(nombre))
            res["en_5m"] = examen_5m(clave, coste)
            res["v"] = 6
    except Exception as e:
        print(f"  ! examen {nombre}: {e}", flush=True)
        res = None
    usa = lambda r: sorted([k for k in ("barrido", "estructura", "parcial", "reversion") if r and r[k]["usa"]]
                           + [f"física {k}" for k, v in ((r or {}).get("fisica") or {}).items() if v.get("usa")]
                           + [k for k in ("enjambre", "intradia", "transformer", "flujo", "meta", "trailing", "calma", "squeeze",
                                          "velas", "estacional") if ((r or {}).get(k) or {}).get("usa")])
    if res and (not x or usa(x.get("res")) != usa(res)):
        enviar(texto_examen(nombre, res), mandar and not SOLO_OPERAR)
    exs[nombre] = {"t": time.time(), "res": res}
    print(f"  {nombre}: examen en línea → usa {', '.join(usa(res)) or 'ninguna pieza nueva'}", flush=True)
    return res


def preparacion(df, d):
    """Cuanto le falta al gatillo de 15M para la PROXIMA vela: velas en contra de las 4 ultimas (necesita 2),
    el nivel que la proxima vela tiene que romper al cierre y el ultimo precio."""
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    contra = sum(1 for k in range(len(c) - 4, len(c)) if (c[k] - o[k]) * d < 0)
    return contra, float(h[-1] if d > 0 else l[-1]), float(c[-1])


def ficha_mercado(nombre, dec, L, df15, votos=(), bloqueo=None):
    """Lo que la jefa sabe de un mercado ahora mismo, para el panel de cada 5 minutos."""
    dec = dec or {}
    d, score, paso = dec.get("dir", 0), float(dec.get("score", 0)), dec.get("paso", 0)
    f = {"nombre": nombre, "dir": d, "score": score, "paso": paso, "precio": float(df15["close"].iloc[-1]),
         "vela": str(df15.index[-1]), "motivo": dec.get("motivo", "sin lectura"), "claves": [], "falta": ""}
    if L and L.get("sesgo", {}).get("detalle"):
        lista = sorted((x for x in L["sesgo"]["detalle"] if x[1]), key=lambda x: -abs(x[2]))
        f["claves"] = [("🟢" if x[1] > 0 else "🔴") + " " + x[0] for x in lista[:4]]
    for v in votos:
        f["claves"].append(("🟢" if v["dir"] > 0 else "🔴") + f" ballena {v['ballena']}")
    if not d or paso == 0:
        f["falta"] = f"que la lectura llegue a ±{UMBRAL_SCORE} (ahora {score:+.0f})"
    elif paso == 1:
        f["falta"] = ("que el precio retroceda: está muy estirado" if "estirado" in f["motivo"]
                      else f["motivo"])
    else:
        contra, nivel, _ = preparacion(df15, d)
        f["contra"] = contra
        lado = "por encima de" if d > 0 else "por debajo de"
        accion = "COMPRA" if d > 0 else "VENTA"
        if contra >= 2:
            f["paso"] = 3
            f["falta"] = (f"LISTA ⚡ {accion} si la próxima vela de 15M cierra {lado} {bd.fmt(nivel)} "
                          f"con cuerpo fuerte")
        else:
            f["falta"] = (f"retroceso {contra}/2 velas en contra; luego {accion.lower()} si una vela de 15M "
                          f"cierra {lado} la anterior")
    if dec.get("frenada"):                                     # la vela SI rompio, pero un filtro la paro
        f["paso"], f["frenada"] = 2, True
        f["falta"] = f"🚫 la vela rompió pero la frené: {f['motivo']}"
    if bloqueo:
        f["falta"] += f" · ⛔ noticia {bloqueo['titulo']} a las {bloqueo['hora'].tz_convert(NY):%H:%M} NY"
    return f


def texto_como_va(ab):
    """Como va la operacion abierta, en una linea: resultado, % del camino y probabilidad de TP."""
    e, d, x = ab["entrada"], ab["dir"], ab["precio"]
    r = abs(e - ab["sl"]) if not ab.get("tp1_ok") else abs(e - ab.get("tp1", e)) or 1e-9
    usd = resultado_usd(ab, "expira", pd.DataFrame({"close": [x]}))
    a_tp, a_sl = abs(ab["tp"] - e), abs(e - ab["sl"])
    mov = (x - e) * d
    if mov >= 0:
        avance = f"{min(100.0, 100 * mov / max(a_tp, 1e-9)):.0f}% al TP"
    else:
        avance = f"{min(100.0, 100 * -mov / max(a_sl, 1e-9)):.0f}% al SL" if a_sl > 0 else "en la entrada"
    hasta_tp, hasta_sl = max(abs(ab["tp"] - x), 1e-9), abs(x - ab["sl"])
    prob = 100 * hasta_sl / (hasta_tp + hasta_sl) if not ab.get("tp1_ok") or hasta_sl > 0 else 100.0
    return f"{'🟢' if usd >= 0 else '🔴'} {usd:+.2f} $ ({mov / r:+.2f}R) · {avance} · prob. TP {prob:.0f}%"


def preparacion_pct(f):
    """Cuanto de la senal ya se cumplio (0-100 %): lectura con fuerza 40 %, precio no estirado 20 %, retroceso en
    15M 40 % (cada vela en contra 20 %). Al 100 % solo falta la vela que rompe."""
    p = 40 * min(1.0, abs(f.get("score", 0)) / UMBRAL_SCORE)
    if f.get("paso", 0) >= 2:
        p += 20 + 20 * min(2, f.get("contra", 2 if f["paso"] >= 3 else 0))
    return round(p)


def FRENOS_CORTOS(t):
    for clave, corto in (("enjambre", "el enjambre no la aprueba"), ("física", "física (mercado con ruido)"),
                         ("segundo cerebro", "segundo cerebro la ve floja"), ("Transformer", "el Transformer no la ve"),
                         ("flujo", "flujo de órdenes en contra"), ("vela de giro", "sin vela de giro"),
                         ("Squeeze", "sin squeeze"), ("revancha", "sin revancha tras un stop"),
                         ("misma apuesta", "ya hay operaciones correlacionadas"), ("alineado", "falta ⭐⭐⭐ o TF mayor"),
                         ("tarde", "el precio ya se fue"), ("capital", "riesgo muy alto para el capital"),
                         ("contra la tendencia", "va contra la tendencia de 15M")):
        if clave in t:
            return corto
    return t.replace("🚫 la vela rompió pero la frené: ", "")[:40]


def falta_corto(f):
    """Lo que le falta a un mercado, en pocas palabras."""
    t = f.get("falta", "")
    if f.get("frenada") or t.startswith("🚫"):
        return "🚫 frenada: " + FRENOS_CORTOS(t)
    if "LISTA" in t:
        return "⚡ falta la vela que rompe"
    if "retroceso" in t and "/2" in t:
        return f"retroceso {f.get('contra', 0)}/2"
    if "±" in t:
        return "lectura floja"
    if "estirado" in t:
        return "muy estirado"
    if "atrasados" in t:
        return "⏳ datos atrasados"
    if "noticia" in t:
        return "⛔ noticia cerca"
    if "tendencia de 15M" in t:
        return "tendencia 15M en contra" if "contra" in t else "tendencia 15M sin definir"
    return t[:40]


def texto_panel(mem, ahora=None):
    """El estado de la jefa en pocas lineas: capital, operaciones abiertas y los mercados mas cerca de entrar."""
    n = bd._ny(ahora)
    panel = mem.d.get("panel", {})
    abiertos = [m for m in MERCADOS if bd.mercado_abierto(MERCADOS[m][3], ahora)]
    cerrados = [m for m in MERCADOS if m not in abiertos]
    fichas = [panel[m] for m in abiertos if m in panel and m not in mem.d["abiertas"]]
    fichas.sort(key=lambda f: (-preparacion_pct(f), -abs(f["score"])))
    lineas = [f"📡 {n:%H:%M} NY · 💰 ${mem.d.get('capital', CAPITAL['inicial']):.2f} · stops "
              f"{stops_hoy(mem, ahora)}/{CAPITAL['max_stops_dia']}"]
    for m, ab in mem.d["abiertas"].items():
        lineas.append(f"💼 {m} {'COMPRA' if ab['dir'] > 0 else 'VENTA'}"
                      + (" " + texto_como_va(ab) if ab.get("precio") else f" · entrada {bd.fmt(ab['entrada'])}"))
    medallas = ["🥇", "🥈", "🥉"]
    for k, f in enumerate(fichas[:3]):
        lado = "🟢" if f["dir"] > 0 else "🔴" if f["dir"] < 0 else "⚪"
        tfx = f" {bd.NOMBRE_TF.get(f['tf'], f['tf'])}" if f.get("tf") else ""
        lineas.append(f"{medallas[k]} {f['nombre']}{tfx} {lado} {preparacion_pct(f)}% · {falta_corto(f)}")
    if len(fichas) > 3:
        lineas.append("· " + " · ".join(f"{f['nombre']} {preparacion_pct(f)}%" for f in fichas[3:]))
    if not fichas and not mem.d["abiertas"]:
        lineas.append("Todo cerrado ahora mismo.")
    if cerrados:
        lineas.append(f"⏸ {', '.join(cerrados)}")
    return "\n".join(lineas)


def panel_periodico(mem, mandar=True, ahora=None, cada=5):
    """Manda el estado de la jefa cada `cada` minutos (0 = nunca)."""
    if not cada:
        return
    n = bd._ny(ahora)
    clave = f"{n:%Y-%m-%d %H}:{n.minute // cada * cada:02d}"
    if mem.d.get("ult_panel") == clave:
        return
    mem.d["ult_panel"] = clave
    enviar(texto_panel(mem, ahora), mandar)
    mem.guardar()


def lecturas_programadas(mem, mandar=True, ahora=None):
    """Las lecturas completas de las 02:45 y 08:45 NY (una vez por horario)."""
    n = bd._ny(ahora)
    clave = f"{n:%Y-%m-%d}-{n.hour}"
    if not toca_enviar(ahora) or n.minute < 45 or clave in mem.d["lecturas"]:
        return
    mem.d["lecturas"].append(clave)
    for nombre in MERCADOS:
        try:
            L = lectura_cacheada(nombre, max_min=0)
            if L:
                enviar(texto(L), mandar)
        except Exception as e:
            print(f"  ! lectura {nombre}: {e}", flush=True)
    mem.guardar()


def resumen_algoritmos(mem, mandar=True, ahora=None):
    """Domingo desde las 18:00 NY: lo nuevo de la semana en las paginas de algoritmos (una vez por semana)."""
    n = bd._ny(ahora)
    clave = f"algo-{n:%G-%V}"
    if n.weekday() != 6 or n.hour < 18 or clave in mem.d["lecturas"]:
        return
    mem.d["lecturas"].append(clave)
    ap = texto_aprendizaje(mem)
    if ap:
        enviar(ap + f"\n📈 Capital ${mem.d.get('capital', CAPITAL['inicial']):.2f}", mandar)
    lista = investigacion_algoritmos()
    if lista:
        enviar("📚 LO NUEVO EN ALGORITMOS DE TRADING (semana)\n" + "\n".join(
            f"• {x['titulo'][:120]}\n  {x['link']}" for x in lista) +
               "\nLo reviso y, si alguna idea sirve para tus mercados, la pruebo con el historial antes de usarla.", mandar)
    mem.guardar()


def preparar_riki(ruta):
    m = modulo("Riki CRT")
    if m is not None:
        try:
            m.preparar_modelos(m.Estado(ruta))
        except Exception as e:
            print(f"Riki sin modelos: {e}", flush=True)


def esperar_con_s2(mem, a, seg=300):
    """Espera la próxima vuelta (2 s después del cierre de la vela de 5m) y, mientras tanto, revisa el 🎯 2.º toque
    20 s después del cierre de cada vela de 3m, para avisar el gatillo al momento (pedido del usuario 15-dic-2026)."""
    fin = time.time() - (time.time() % seg) + seg + 2
    while True:
        prox = time.time() - (time.time() % 180) + 180 + 20
        if not TORNEO_ACTIVO or prox >= fin - 15:
            time.sleep(max(0.0, fin - time.time()))
            return
        time.sleep(max(0.0, prox - time.time()))
        try:
            import ballena_torneo as bt
            n = bt.ronda_s2_rapida(mem, enviar, a.enviar and TORNEO_AVISOS, registrar=registrar,
                                   nombres=ESCANER_MERCADOS, mercados={**MERCADOS, **COMBO_EXTRA, **BRUJULA_EXTRA})
            if n:
                print(f"  -> 🎯 2.º toque al momento: {n} aviso(s)", flush=True)
                mem.guardar()
        except Exception as e:  # noqa: BLE001
            print(f"  ! 🎯 2.º toque rápido: {e}", flush=True)


def ronda_mapa_divino(mem, mandar=True, ahora=None):
    """🔱 MAPA DIVINO (tradingview/mapa_divino.pine) en los mercados del escáner, 5m, 15m y 1H. Reglas en mapa_divino.py."""
    try:
        import mapa_divino as md
        n = md.ronda(mem, enviar, mandar, registrar, lambda c, tf: velas_frescas(c, tf, ahora), fmt=bd.fmt, ahora=ahora,
                     nombres=ESCANER_MERCADOS, abierto=lambda m: bd.mercado_abierto(_familia(m), ahora))
        if n:
            print(f"  -> 🔱 Mapa Divino: {n} aviso(s)", flush=True)
            mem.guardar()
    except Exception as e:  # noqa: BLE001
        print(f"  ! 🔱 Mapa Divino: {e}", flush=True)


def _familia(m):
    return {**BRUJULA_EXTRA, **COMBO_EXTRA, **MERCADOS}[m][3]


def ronda_vela_mecha(mem, mandar=True, ahora=None):
    """🕯 VELA MECHA (tradingview/vela_mecha.pine = 1D Range Pro v4.10) en los mercados del escáner, 5m, 15m y 1H."""
    try:
        import vela_mecha as vm
        n = vm.ronda(mem, enviar, mandar, registrar, lambda c, tf: velas_frescas(c, tf, ahora), ESCANER_MERCADOS,
                     _familia, fmt=bd.fmt, abierto=lambda m: bd.mercado_abierto(_familia(m), ahora))
        if n:
            print(f"  -> 🕯 Vela Mecha: {n} aviso(s)", flush=True)
            mem.guardar()
    except Exception as e:  # noqa: BLE001
        print(f"  ! 🕯 Vela Mecha: {e}", flush=True)


def ronda_la_trampa(mem, mandar=True, ahora=None):
    """🪤 LA TRAMPA (la_trampa.py / tradingview/la_trampa.pine): entra después de la cacería de stops. 12 mercados, 5m/15m/1H."""
    try:
        import la_trampa as lt
        n = lt.ronda(mem, enviar, mandar, registrar, lambda c, tf: velas_frescas(c, tf, ahora), ESCANER_MERCADOS,
                     _familia, fmt=bd.fmt, abierto=lambda m: bd.mercado_abierto(_familia(m), ahora))
        if n:
            print(f"  -> 🪤 La Trampa: {n} aviso(s)", flush=True)
            mem.guardar()
    except Exception as e:  # noqa: BLE001
        print(f"  ! 🪤 La Trampa: {e}", flush=True)


def enviar_3en1(msg, mandar=True, encabezado="🤖 BOT 3 EN 1", chats=None):
    """Manda con el nombre del bot. True si llegó al menos a un chat (así no se repite en el que ya llegó)."""
    print("\n" + msg, flush=True)
    if not mandar:
        return True
    bd.ENCABEZADO = encabezado
    llegaron = 0
    for chat in chats or chats_jefa():
        ok, r = bd.enviar_telegram(msg, chats=[chat])
        llegaron += bool(ok)
        print(f"  -> Telegram: {'OK' if ok else r}", flush=True)
    return llegaron > 0


def velas_3en1(nombre, tf, ahora=None):
    """Velas cerradas para el 3 en 1. El oro sale de fuente_spot (como el XAUUSD de Vantage) y sin las velas de cuando el
    mercado está cerrado; si esa fuente falla no se usa otra, porque su precio es distinto. Bitcoin y Ethereum salen de
    Bitstamp (la del gráfico del usuario) y, si falla, de KuCoin como antes. El forex sale de FXOpen y, si falla, de Yahoo."""
    import fuente_spot as fs
    intentos, espera = (4, 2.0) if tf == "1m" else (10, 3.0)      # en 1m puede faltar un minuto sin compras: no se espera más
    if nombre not in fs.FUENTES:
        import fuente_bitstamp as fb
        import fuente_fxopen as fx
        df = (fx if nombre in fx.PARES else fb).velas(nombre, tf, ahora)      # forex: FXOpen · cripto: Bitstamp, la de su gráfico
        return df if df is not None else velas_frescas(registrar(nombre), tf, ahora, intentos, espera)
    m = bd.TF_MIN[tf]
    for k in range(intentos):
        df = fs.velas(nombre, tf, ahora=ahora)
        fin = pd.Timestamp.now(tz="UTC").floor(f"{m}min") - pd.Timedelta(minutes=m)
        if ahora is not None or (df is not None and df.index[-1] >= fin) or k == intentos - 1:
            break
        fs._CACHE.pop((nombre, tf), None)                     # la vela que acaba de cerrar aún no salió
        time.sleep(espera)
    if df is None or tf == "1d":
        return df
    return df[[bd.mercado_abierto(_familia(nombre), t) for t in df.index]]


_EVENTOS_3EN1 = []


def noticia_3en1(nombre, ahora=None):
    """Noticia fuerte de 30 min antes a 15 después. Usa el calendario ya bajado: nunca retrasa el mensaje."""
    try:
        ahora = pd.Timestamp(ahora) if ahora is not None else pd.Timestamp.now(tz="UTC")
        e, _ = noticia_cerca(nombre, _EVENTOS_3EN1, ahora, antes=30, despues=15)
        if not e:
            return None
        m = round((e["hora"] - ahora).total_seconds() / 60)
        return f"Noticia fuerte {f'en {m} min' if m > 0 else f'hace {-m} min' if m else 'ahora'}: {e['titulo']} ({e['pais']}) → mejor esperar"
    except Exception as e:  # noqa: BLE001
        print(f"  ! 📰 3 en 1: {type(e).__name__}: {e}", flush=True)
        return None


def ronda_3en1(mem, mandar=True, ahora=None):
    """🤖 BOT 3 EN 1 (tres_en_uno.py = indicador 3EN1 v1.6): Buy y Sell de 15m en Oro, Bitcoin y Ethereum."""
    try:
        import maquina_tiempo
        import tres_en_uno as t3
        n = t3.ronda(mem, enviar_3en1, mandar, lambda n: n, lambda c, tf: velas_3en1(c, tf, ahora), fmt=bd.fmt, ahora=ahora,
                     abierto=lambda m: bd.mercado_abierto(_familia(m), ahora), noticia=lambda m: noticia_3en1(m, ahora),
                     maquina=maquina_tiempo.texto)
        mem.guardar()
        if n:
            print(f"  -> 🤖 3 en 1: {n} aviso(s)", flush=True)
        if ahora is None:
            _EVENTOS_3EN1[:] = calendario()                   # después de mandar, para la próxima ronda
        return n
    except Exception as e:  # noqa: BLE001
        print(f"  ! 🤖 3 en 1: {type(e).__name__}: {e}", flush=True)
        return 0


def preparar_tiempo_3en1(margen=60):
    """⏳ Baja la historia de la Máquina del Tiempo solo si falta más de `margen` segundos para el próximo cierre de 5m."""
    try:
        import maquina_tiempo
        import tres_en_uno as t3
        limite = (time.time() // 300 + 1) * 300 - margen
        while time.time() < limite and maquina_tiempo.preparar(t3.MERCADOS, t3.TFS, limite=limite):
            pass
    except Exception as e:  # noqa: BLE001
        print(f"  ! ⏳ Máquina del Tiempo: {type(e).__name__}: {e}", flush=True)


def ronda_gatillo_3en1(mem, mandar=True, ahora=None):
    """⚡ Entrada del 3 en 1: dirección de 15m + zona de 5m + gatillo de 1m. Se revisa cada minuto."""
    try:
        import tres_en_uno as t3
        n = t3.ronda_gatillo(mem, enviar_3en1, mandar, lambda c, tf: velas_3en1(c, tf, ahora), fmt=bd.fmt, ahora=ahora,
                             abierto=lambda m: bd.mercado_abierto(_familia(m), ahora))
        mem.guardar()
        if n:
            print(f"  -> ⚡ 3 en 1, entrada: {n} aviso(s)", flush=True)
        return n
    except Exception as e:  # noqa: BLE001
        print(f"  ! ⚡ 3 en 1, entrada: {type(e).__name__}: {e}", flush=True)
        return 0


def correr_3en1(a):
    """La jefa corriendo SOLO el 3 en 1: cada 5m las señales de 15m y cada minuto la entrada (2 s después del cierre)."""
    mem, t0, seg, bloque = Memoria(a.estado), time.time(), 60, None
    if a.ping:
        try:
            import tres_en_uno as t3
            enviar_3en1(t3.resumen(lambda n: n, velas_3en1, bd.fmt, lambda m: bd.mercado_abierto(_familia(m))), a.enviar)
        except Exception as e:  # noqa: BLE001
            print(f"  ! 🤖 3 en 1, arranque: {type(e).__name__}: {e}", flush=True)
    while True:
        if int(time.time() // 300) != bloque:
            bloque = int(time.time() // 300)
            print(f"\n[{datetime.now(NY):%Y-%m-%d %H:%M:%S} NY] La jefa revisa el 3 en 1", flush=True)
            ronda_3en1(mem, a.enviar)
        ronda_gatillo_3en1(mem, a.enviar)
        if a.una_vez:
            break
        if a.minutos and time.time() - t0 + seg > a.minutos * 60:
            print("Fin del bucle: me relanzo.", flush=True)
            break
        if a.minutos and bd.hay_version_nueva():
            print("Versión nueva en GitHub: me relanzo con ella.", flush=True)
            break
        preparar_tiempo_3en1()
        time.sleep(seg - time.time() % seg + 2)


def enviar_4en1(msg, mandar=True):
    return enviar_3en1(msg, mandar, "🤖 BOT 4 EN 1")


def ronda_4en1(mem, mandar=True, ahora=None):
    """🤖 BOT 4 EN 1 (cuatro_en_uno.py = indicador Cuatro en Uno PRO v1.0): BUY y SELL de 15m y 1h."""
    try:
        import cuatro_en_uno as c4
        n = c4.ronda(mem, enviar_4en1, mandar, lambda c, tf: velas_3en1(c, tf, ahora), fmt=bd.fmt, ahora=ahora,
                     abierto=lambda m: bd.mercado_abierto(_familia(m), ahora), noticia=lambda m: noticia_3en1(m, ahora))
        mem.guardar()
        if n:
            print(f"  -> 🤖 4 en 1: {n} aviso(s)", flush=True)
        if ahora is None:
            _EVENTOS_3EN1[:] = calendario()                   # después de mandar, para la próxima ronda
        return n
    except Exception as e:  # noqa: BLE001
        print(f"  ! 🤖 4 en 1: {type(e).__name__}: {e}", flush=True)
        return 0


def preparar_tiempo_4en1(margen=60):
    """⏳ Baja la historia del 4 en 1 solo si falta más de `margen` segundos para el próximo cierre de 5m."""
    try:
        import cuatro_en_uno as c4
        import maquina_tiempo
        limite = (time.time() // 300 + 1) * 300 - margen
        while time.time() < limite and maquina_tiempo.preparar(c4.MERCADOS, c4.TFS, limite=limite, calc=c4.casos):
            pass
    except Exception as e:  # noqa: BLE001
        print(f"  ! ⏳ Máquina del Tiempo: {type(e).__name__}: {e}", flush=True)


def correr_4en1(a):
    """La jefa corriendo SOLO el 4 en 1: revisa 2 s después de cada cierre de 5m."""
    mem, t0, seg, bloque = Memoria(a.estado), time.time(), 60, None
    if a.ping:
        import cuatro_en_uno as c4
        enviar_4en1(c4.resumen(lambda m: bd.mercado_abierto(_familia(m))), a.enviar)
    while True:
        if int(time.time() // 300) != bloque:
            bloque = int(time.time() // 300)
            print(f"\n[{datetime.now(NY):%Y-%m-%d %H:%M:%S} NY] La jefa revisa el 4 en 1", flush=True)
            ronda_4en1(mem, a.enviar)
        if a.una_vez:
            break
        if a.minutos and time.time() - t0 + seg > a.minutos * 60:
            print("Fin del bucle: me relanzo.", flush=True)
            break
        if a.minutos and bd.hay_version_nueva():
            print("Versión nueva en GitHub: me relanzo con ella.", flush=True)
            break
        preparar_tiempo_4en1()
        time.sleep(seg - time.time() % seg + 2)


def ronda_sencillo(mem, mandar=True, ahora=None):
    """🤖 BOT 3 EN 1 SENCILLO (sencillo_3en1.py = indicador Tres en Uno sencillo v1.2, Heikin Ashi): cada Buy y Sell de 15m y 1h."""
    try:
        import cuatro_en_uno as c4
        import sencillo_3en1 as s3
        n = c4.ronda(mem, enviar_3en1, mandar, lambda c, tf: velas_3en1(c, tf, ahora), fmt=bd.fmt, ahora=ahora,
                     abierto=lambda m: bd.mercado_abierto(_familia(m), ahora), noticia=lambda m: noticia_3en1(m, ahora), regla=s3)
        mem.guardar()
        if n:
            print(f"  -> 🤖 3 en 1 sencillo: {n} aviso(s)", flush=True)
        if ahora is None:
            _EVENTOS_3EN1[:] = calendario()                   # después de mandar, para la próxima ronda
        return n
    except Exception as e:  # noqa: BLE001
        print(f"  ! 🤖 3 en 1 sencillo: {type(e).__name__}: {e}", flush=True)
        return 0


def enviar_fibo(msg, mandar=True):
    """📐 FIBO va SOLO al Telegram principal del usuario (no a los chats extra)."""
    return enviar_3en1(msg, mandar, "📐 FIBO", bd._chats()[:1])


def ronda_fibo(mem, mandar=True, ahora=None):
    """📐 FIBO (fibo_cero.py): el cero del Fibonacci en 15m, como el indicador v6.4. Apagar: fibo_cero.ACTIVO = False.
    El aviso como el indicador v6.1 (fibo_v61.py) sigue guardado y apagado."""
    try:
        import fibo_cero
        import fibo_v61
        if mandar and fibo_cero.ACTIVO and not mem.d.get("fibo_cero_vuelta"):
            mem.d["fibo_cero_vuelta"] = enviar_fibo(fibo_cero.resumen())
        if mandar and fibo_v61.ACTIVO and not mem.d.get("fibo_v61_hola"):
            mem.d["fibo_v61_hola"] = enviar_fibo(fibo_v61.resumen())     # una sola vez, para que sepa que ya está encendido
        n = 0
        for regla in (fibo_v61, fibo_cero):                   # la que esté apagada no hace nada
            n += regla.ronda(mem, enviar_fibo, mandar, lambda c, tf: velas_3en1(c, tf, ahora), fmt=bd.fmt, ahora=ahora,
                             abierto=lambda m: bd.mercado_abierto(_familia(m), ahora))
        mem.guardar()
        if n:
            print(f"  -> 📐 FIBO: {n} aviso(s)", flush=True)
        return n
    except Exception as e:  # noqa: BLE001
        print(f"  ! 📐 FIBO: {type(e).__name__}: {e}", flush=True)
        return 0


def correr_sencillo(a):
    """La jefa corriendo SOLO el 3 en 1 sencillo: revisa 2 s después de cada cierre de 5m."""
    mem, t0, seg, bloque = Memoria(a.estado), time.time(), 60, None
    if a.ping:
        import sencillo_3en1 as s3
        enviar_3en1(s3.resumen(lambda m: bd.mercado_abierto(_familia(m))), a.enviar)
    while True:
        if int(time.time() // 300) != bloque:
            bloque = int(time.time() // 300)
            print(f"\n[{datetime.now(NY):%Y-%m-%d %H:%M:%S} NY] La jefa revisa el 3 en 1 sencillo", flush=True)
            ronda_sencillo(mem, a.enviar)
            ronda_fibo(mem, a.enviar)                         # 📐 después, para no retrasar al 3 en 1
        if a.una_vez:
            break
        if a.minutos and time.time() - t0 + seg > a.minutos * 60:
            print("Fin del bucle: me relanzo.", flush=True)
            break
        if a.minutos and bd.hay_version_nueva():
            print("Versión nueva en GitHub: me relanzo con ella.", flush=True)
            break
        time.sleep(seg - time.time() % seg + 2)


def correr_jefa(a):
    if SOLO_SENCILLO:
        correr_sencillo(a)
        return
    if SOLO_4EN1:
        correr_4en1(a)
        return
    if SOLO_3EN1:
        correr_3en1(a)
        return
    mem = Memoria(a.estado)
    preparar_riki(a.estado_riki)
    t0 = time.time()
    if a.ping:
        enviar(f"✅ ACTIVA 24/7 · la jefa escucha a todas las ballenas ({', '.join(BALLENAS)})\n"
               f"Mercados: {', '.join(MERCADOS)} (cada uno cuando está abierto)\n"
               "La jefa decide con TODO lo que lee (gráfico, intermercado, modelo, noticias y páginas de trading); "
               "las ballenas solo opinan. Una operación a la vez por mercado.\n"
               f"📰 Noticias del mundo en tiempo real · 📈 capital ${Memoria(a.estado).d.get('capital', CAPITAL['inicial']):.2f}, "
               f"riesgo {CAPITAL['riesgo_pct']:g}% por operación, máximo {CAPITAL['max_stops_dia']} stops al día.\n"
               "⭐ COMBO activo en Nasdaq, Dow, S&P, Oro y Russell (1H, 20-23 UTC) con nota de la IA (LightGBM) y "
               "⭐⭐⭐ ALTA cuando hay consenso: te aviso la entrada y la salida.\n"
               "🔕 Ahora SOLO te llegan dos cosas: ⭐ COMBO (entrada y salida) y 🐋🔬 BALLENA ESCÁNER.\n"
               "🟪 🐋🔬 BALLENA ESCÁNER (15 mercados: Oro, Nasdaq, Dow, S&P, DAX, FTSE, Bitcoin, Ethereum y 7 pares de forex): señal CRT con "
               "activación, SL, TP, objetivo del rango y la 🔬 naturaleza del mercado (rebote/tendencia, régimen calma/pánico) "
               "+ aviso cuando un mercado entra en 😰 pánico o vuelve a la calma · es contexto, lote mínimo.\n"
               "🟢 Escáner SOLO CONFIANZA ALTA (mismas reglas que tu TradingView): en 5m, 15m y 1H, solo cuando los votos son claros (3/4-4/4 rebote o 1/4-0/4 tendencia) y el riesgo está 🟢 NORMAL.\n"
               "🔕 Jefa, ruptura de oro, brújula, noticias y paneles siguen calculando en silencio.",
               a.enviar)
    while True:
        print(f"\n[{datetime.now(NY):%Y-%m-%d %H:%M:%S} NY] La jefa revisa {len(MERCADOS)} mercados", flush=True)
        try:
            print(f"  -> {ronda_jefa(mem, a.enviar and JEFA_AVISOS)} mensajes", flush=True)   # primero las entradas
            ronda_estrella(mem, a.enviar)                     # ⭐ COMBO: SÍ llega
            ronda_mapa_divino(mem, a.enviar)                  # 🔱 MAPA DIVINO: SÍ llega (pedido 20-dic-2026)
            ronda_vela_mecha(mem, a.enviar)                   # 🕯 VELA MECHA: SÍ llega (pedido 20-dic-2026)
            ronda_la_trampa(mem, a.enviar)                    # 🪤 LA TRAMPA: SÍ llega (pedido 20-dic-2026)
            ronda_oro(mem, a.enviar and ORO_AVISOS)
            ronda_brujula(mem, a.enviar and BRUJULA_AVISOS)   # 🔕 se calcula en silencio (no paso el examen como entrada)
            ronda_crt(mem, a.enviar and CRT_AVISOS)           # 🐋🔬 Ballena Escáner: CRT + naturaleza (SÍ llega)
            ronda_escaner(mem, a.enviar and ESCANER_PANICO)   # 🐋🔬 Ballena Escáner: pánico / calma (SÍ llega)
            ronda_lecturas_alta(mem, a.enviar and ESCANER_LECTURAS)   # 🟢 Escáner: confianza ALTA 5m/15m/1H (SÍ llega)
            if TORNEO_ACTIVO:
                ronda_torneo(mem, a.enviar and TORNEO_AVISOS)    # 🏆 Torneo en papel + ✅ F6 (validada) avisa entradas y resultados
            ronda_inside(mem, a.enviar and IB_AVISOS)         # 🟦 Inside bar diario (Oro, BTC, ETH, USD/JPY)
            lecturas_programadas(mem, a.enviar and not SOLO_OPERAR and PANEL_AVISOS)
            noticias_importantes(mem, a.enviar and NOTICIAS_AVISOS)
            resumen_algoritmos(mem, a.enviar and not SOLO_OPERAR and PANEL_AVISOS)
            panel_periodico(mem, a.enviar and PANEL_AVISOS, cada=a.panel)
        except Exception as e:
            print(f"  ! Error en la ronda: {e}", flush=True)
        if a.una_vez:
            break
        seg = 300
        if a.minutos and time.time() - t0 + seg > a.minutos * 60:
            print("Fin del bucle: me relanzo.", flush=True)
            break
        if a.minutos and bd.hay_version_nueva():
            print("Versión nueva en GitHub: me relanzo con ella.", flush=True)
            break
        if time.time() - mem.d.get("riki_t", 0) > 24 * 3600:
            preparar_riki(a.estado_riki)
            mem.d["riki_t"] = time.time()
        esperar_con_s2(mem, a, seg)                                  # 2 s despues del cierre de la vela


# Colores para distinguir de un vistazo quien habla en Telegram
BANDA_COMBO = "🟨🟨🟨🟨🟨 ⭐ COMBO ⭐ 🟨🟨🟨🟨🟨\n"
BANDA_BRUJULA = "🟦🟦🟦 🧭 brújula (solo orienta) 🟦🟦🟦\n"
BANDA_ORO = "🟧🟧🟧🟧 🥇 RUPTURA ORO 🥇 🟧🟧🟧🟧\n"
ORO_RUPTURA_ACTIVA = True           # examen del codigo instalado: +0,22R · +0,31R · +0,16R (precios reales)
# 🔕 Pedido del usuario (9-dic-2026): la brujula ya NO manda mensajes; solo llega lo que paso el examen con precios
# reales (⭐ COMBO con 🚦/⚡/🚦🚦, 🥇 ruptura de oro y las entradas de la jefa que aprueban su examen) + noticias.
# La brujula se sigue calculando y queda en el registro. Para volver a recibirla: BRUJULA_AVISOS = True.
BRUJULA_AVISOS = False
# 📐 MENSAJE CRT por Telegram (pedido del usuario, 9-dic-2026): rango H12 -> Diario -> 2 Dias, activacion en 1H, SL y TP.
# Es CONTEXTO (no paso el examen con precios reales): el mensaje lo dice y sugiere lote minimo. Apagar: CRT_AVISOS = False.
# 🔕 Pedido del usuario (11-dic-2026): "deja solo las reglas validadas y el F4". estudio_2026 midió todo 2026 con las
# mismas reglas del bot: las lecturas del escáner PERDIERON (1H −77,8R · 15m −125,8R) y el CRT es solo contexto.
# Se apagan (no se borra nada: siguen calculando). Llegan solo: 🥇 Oro cansancio, ✅ F6, 💱 Forex IBS, 🧭 F4 y ⭐ COMBO.
CRT_AVISOS = False
# 🟦 INSIDE BAR diario (pedido del usuario, 9-dic-2026): paso estudio_mundo + estudio_insidebar SOLO en Oro, BTC, ETH y
# USD/JPY. Ordenes pendientes OCO al cierre de la vela diaria (17:00 NY). Apagar: IB_AVISOS = False.
IB_AVISOS = False          # apagado a pedido del usuario (9-dic-2026): solo CRT y COMBO
# 🔕 Pedido del usuario (10-dic-2026): "deja solo a COMBO y al bot escáner; el resto que no envíe".
# Todo se sigue calculando y queda en el registro; solo deja de llegar a Telegram. Para volver: poner en True.
JEFA_AVISOS = False        # entradas de la jefa
ORO_AVISOS = False         # 🥇 ruptura de oro
NOTICIAS_AVISOS = False    # 📰 noticias importantes
PANEL_AVISOS = False       # panel periódico, lecturas y resumen de algoritmos
# 🐋🔬 BALLENA ESCÁNER (10-dic-2026): el 📐 CRT llega con la naturaleza del mercado, y un aviso cuando un mercado
# entra en 😰 PÁNICO o vuelve a la calma (1H). Apagar: ESCANER_PANICO = False (y crt_senal.ESCANER = False).
ESCANER_PANICO = False       # apagado 11-dic-2026 (solo reglas validadas)
# 🟢 BALLENA ESCÁNER · CONFIANZA ALTA (pedido del usuario, 10-dic-2026): en TODOS los mercados y en 5m, 15m y 1H,
# avisa solo cuando la confianza es ALTA y los votos son claros (3/4-4/4 rebote o 1/4-0/4 tendencia).
# Un aviso por episodio y mínimo 24 velas entre avisos del mismo mercado y temporalidad. Apagar: ESCANER_LECTURAS = False.
ESCANER_LECTURAS = False     # apagado 11-dic-2026: en 2026 perdieron (−77,8R 1H · −125,8R 15m)
# 🏆 Pedido del usuario (10-dic-2026): torneo EN PAPEL con todas las técnicas probadas (sin dinero, en silencio) y un
# marcador al día por Telegram. Para apagarlo: TORNEO_ACTIVO = False (o solo el marcador: TORNEO_AVISOS = False)
TORNEO_ACTIVO = True
TORNEO_AVISOS = True


def con_banda(banda):
    return lambda msg, mandar=True, encabezado=None: enviar(banda + msg, mandar, encabezado)


def ronda_oro(mem, mandar=True, ahora=None):
    """🥇 Ruptura real de 24h en Oro (1H, a cualquier hora)."""
    if not ORO_RUPTURA_ACTIVA:
        return 0
    try:
        import oro_ruptura as orr
        n = orr.ronda(mem, con_banda(BANDA_ORO), mandar, ahora, registrar=registrar, mercados=MERCADOS,
                      valor_001=valor_001, lotes_para=lotes_para, capital=CAPITAL_CUENTA)
        if n:
            print(f"  -> 🥇 Ruptura oro: {n} mensajes", flush=True)
        return n
    except Exception as e:
        print(f"  ! 🥇 Ruptura oro: {e}", flush=True)
        return 0


def ronda_estrella(mem, mandar=True, ahora=None):
    """El ⭐ COMBO (1H, 20-23 UTC, Lectura + Reversion de acuerdo): aviso de entrada y de salida por Telegram."""
    try:
        import combo_estrella as ce
        tope = CAPITAL_CUENTA * CAPITAL["riesgo_max_pct"] / 100
        cap_max = lambda m, n, r: (f"Con 0,01 lotes arriesgarías ${r:.2f} = {100 * r / CAPITAL_CUENTA:.0f}% de tu cuenta "
                                   f"(${CAPITAL_CUENTA:.0f}); lo seguro es máximo {CAPITAL['riesgo_max_pct']:g}% "
                                   f"(${tope:.2f})." if r > tope else "")
        n = ce.ronda_combo(mem, con_banda(BANDA_COMBO), mandar, ahora, registrar=registrar, mercados={**MERCADOS, **COMBO_EXTRA},
                           valor_001=valor_001, sin_capital=cap_max, lotes_para=lotes_para, capital=CAPITAL_CUENTA)
        if n:
            print(f"  -> ⭐ COMBO: {n} mensajes", flush=True)
        return n
    except Exception as e:
        print(f"  ! ⭐ COMBO: {e}", flush=True)
        return 0


def ronda_crt(mem, mandar=True, ahora=None):
    """📐 MENSAJE CRT: activacion, SL, TP y objetivo del rango en los mercados de la brujula (1H)."""
    try:
        import crt_senal as cs
        n = cs.ronda(mem, enviar, mandar, ahora, registrar=registrar, nombres=ESCANER_MERCADOS,
                     mercados={**MERCADOS, **COMBO_EXTRA, **BRUJULA_EXTRA})
        if n:
            print(f"  -> 📐 CRT: {n} mensajes", flush=True)
        return n
    except Exception as e:
        print(f"  ! 📐 CRT: {e}", flush=True)
        return 0


def ronda_escaner(mem, mandar=True, ahora=None):
    """🐋🔬 Ballena Escáner: aviso cuando un mercado entra en 😰 pánico o vuelve a la calma (1H)."""
    try:
        import ballena_escaner as be
        n = be.ronda_panico(mem, enviar, mandar, ahora, registrar=registrar, nombres=ESCANER_MERCADOS,
                            mercados={**MERCADOS, **COMBO_EXTRA, **BRUJULA_EXTRA})
        if n:
            print(f"  -> 🔬 Escáner: {n} mensajes", flush=True)
        return n
    except Exception as e:
        print(f"  ! 🔬 Escáner: {e}", flush=True)
        return 0


def ronda_lecturas_alta(mem, mandar=True, ahora=None):
    """🟢 Ballena Escáner: lecturas con confianza ALTA y votos claros (5m, 15m, 1H) en todos los mercados."""
    try:
        import ballena_escaner as be
        n = be.ronda_lecturas(mem, enviar, mandar, ahora, registrar=registrar, nombres=ESCANER_MERCADOS,
                              mercados={**MERCADOS, **COMBO_EXTRA, **BRUJULA_EXTRA})
        if n:
            print(f"  -> 🟢 Escáner confianza alta: {n} mensajes", flush=True)
        return n
    except Exception as e:
        print(f"  ! 🟢 Escáner confianza alta: {e}", flush=True)
        return 0


def ronda_torneo(mem, mandar=True, ahora=None):
    """🏆 Torneo en papel (sin dinero): todas las técnicas probadas, seguidas en vivo con su gemela al azar."""
    try:
        import ballena_torneo as bt
        n = bt.ronda(mem, enviar, mandar, ahora, registrar=registrar, nombres=ESCANER_MERCADOS,
                     mercados={**MERCADOS, **COMBO_EXTRA, **BRUJULA_EXTRA})
        if n:
            print(f"  -> 🏆 Torneo en papel: {n} operaciones nuevas (en silencio)", flush=True)
        return n
    except Exception as e:
        print(f"  ! 🏆 Torneo en papel: {e}", flush=True)
        return 0


def ronda_inside(mem, mandar=True, ahora=None):
    """🟦 Inside bar diario: ordenes pendientes, activacion y resultado en los mercados que pasaron el examen."""
    try:
        import inside_nr7 as ib
        n = ib.ronda(mem, enviar, mandar, ahora, registrar=registrar, mercados={**MERCADOS, **COMBO_EXTRA, **BRUJULA_EXTRA})
        if n:
            print(f"  -> 🟦 Inside bar: {n} mensajes", flush=True)
        return n
    except Exception as e:
        print(f"  ! 🟦 Inside bar: {e}", flush=True)
        return 0


def ronda_brujula(mem, mandar=True, ahora=None):
    """🧭 Brújula (lo mismo que en TradingView): aviso cuando un mercado pasa a ✅ DIRECCIÓN CORRECTA en 15m, 1H, 4H o 1D."""
    try:
        import brujula as bj
        import combo_estrella as ce
        n = bj.ronda(mem, con_banda(BANDA_BRUJULA), mandar, ahora, registrar=registrar,
                     diario=lambda t: ce.diario(t) if t else None, nombres=BRUJULA_MERCADOS,
                     mercados={**MERCADOS, **COMBO_EXTRA, **BRUJULA_EXTRA},
                     resumen=not SOLO_OPERAR, valor_001=valor_001)          # los mercados que eligió Riki
        if n:
            print(f"  -> 🧭 Brújula: {n} avisos", flush=True)
        return n
    except Exception as e:
        print(f"  ! 🧭 Brújula: {e}", flush=True)
        return 0


def toca_enviar(ahora=None, horas=(2, 8)):
    """Lectura antes de Londres (02:45 NY) y antes de Nueva York (08:45 NY), de lunes a viernes."""
    n = bd._ny(ahora)
    return n.weekday() < 5 and n.hour in horas


def main():
    ap = argparse.ArgumentParser(description="Ballena Analista: lectura de mercado al estilo cuantitativo")
    ap.add_argument("--enviar", action="store_true", help="manda la lectura al Telegram de la Ballena Dorada")
    ap.add_argument("--programado", action="store_true", help="solo envia en los horarios de lectura (02 y 08 NY)")
    ap.add_argument("--mercados", default="", help="lista separada por comas (por defecto todos)")
    ap.add_argument("--jefa", action="store_true", help="modo jefa: todas las ballenas -> la mejor decision, en bucle")
    ap.add_argument("--minutos", type=float, default=0, help="bucle durante N minutos (GitHub Actions)")
    ap.add_argument("--una-vez", action="store_true")
    ap.add_argument("--ping", action="store_true")
    ap.add_argument("--panel", type=int, default=0, help="estado de la jefa cada N minutos (0 = no: solo avisos para operar)")
    ap.add_argument("--estado", default="estado_analista.json")
    ap.add_argument("--estado-riki", default="estado_analista_riki.json")
    a = ap.parse_args()
    if a.jefa:
        correr_jefa(a)
        return
    if a.programado and not toca_enviar():
        print(f"No es hora de lectura ({bd._ny():%H:%M} NY).", flush=True)
        return
    ext = cargar_externos()
    nombres = [m.strip() for m in a.mercados.split(",") if m.strip()] or list(MERCADOS)
    bd.ENCABEZADO = ENCABEZADO
    for nombre in nombres:
        try:
            h1, diario = cargar(nombre)
            if h1 is None or len(h1) < 800:
                print(f"{nombre}: sin datos suficientes", flush=True)
                continue
            fam = MERCADOS[nombre][3]
            msg = texto(leer(nombre, h1, diario, ext, fam, sentimiento(nombre, fam), calendario(),
                             sentimiento(nombre, fam, paginas_trading(nombre)), lecturas_extra(nombre, fam)))
        except Exception as e:
            print(f"{nombre}: ERROR {type(e).__name__}: {e}", flush=True)
            continue
        print("\n" + msg, flush=True)
        if a.enviar and aviso_permitido(msg):
            ok, r = bd.enviar_telegram(msg, chats=chats_jefa())
            print(f"  -> Telegram: {'OK' if ok else r}", flush=True)


if __name__ == "__main__":
    main()
