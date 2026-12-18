# -*- coding: utf-8 -*-
"""
BOT PRO - Institutional Quant Terminal (TODO en un solo archivo)
=================================================================
Mercados: BTC/USDT · EUR/USD · GBP/USD · USD/JPY · XAU/USD (Oro)

  python bot_pro.py --ping          -> igual, y manda "✅ Bot activo" a Telegram al arrancar
  python bot_pro.py                 -> bot 24/7: escanea al cierre de cada vela y avisa por Telegram
  python bot_pro.py --una-vez       -> una sola pasada (es lo que usa GitHub Actions)
  python bot_pro.py --crear-github  -> crea .github/workflows/bot.yml para correrlo gratis en GitHub
  python bot_pro.py backtest --activos BTC/USDT "GBP/USD" -> backtest vela a vela
  streamlit run bot_pro.py          -> panel + MOTOR 24/7 en segundo plano (Streamlit Cloud): escanea al cierre de
                                       cada vela de 5m y avisa por Telegram aunque nadie tenga la pagina abierta.
                                       Streamlit Cloud duerme la app tras 12 h sin visitas: para 24/7 real
                                       usa tambien GitHub Actions (python bot_pro.py --crear-github).

Estrategias y en que mercado corre cada una (ESTRATEGIAS_ACTIVO):
  SMC      (todos)        : sesgo 1H -> BOS -> Order Block + OTE + FVG + POC + OB fresco.
  Barrido  (todos)        : estructura 1H -> barrido de liquidez (dia anterior / Asia) -> cambio de estructura.
  Tortugas (BTC, JPY, Oro): Sistema 1 de las Tortugas de Richard Dennis: ruptura de 20 dias,
                            stop 2N (ATR 20 dias), salida en el minimo/maximo de 10 dias.
  Londres  (EUR, GBP)     : Ruptura de Londres: rango 00-07 GMT, primera vela que cierra fuera
                            entre 07 y 11 GMT, stop 1,5 pips tras el ultimo swing, objetivo 1,5R.
  Setup91  (todos)        : Setup 9.1 de Larry Williams, el mas difundido en Brasil (Palex; Wolwacz 2010):
                            giro de la media exponencial de 9, orden stop en el extremo de la vela
                            senal, stop en el otro extremo, salida cuando la MME9 gira en contra.
  ORB      (todos)        : Opening Range Breakout de Zarattini y Aziz (2023/2024): direccion de la 1a vela
                            de la apertura (Londres, Tokio o Wall Street), stop en su otro extremo, 10R o fin de sesion.
  HolyGrail(todos)        : Holy Grail de Linda Raschke: ADX>30 subiendo + retroceso a la EMA 20, orden stop.
  VWAP     (todos)        : Confluencia VWAP + ADX + EMA9/21 + CVD + OB/FVG del Quant Terminal, TP 2,5R.
  Ruido    (todos)        : Noise Area de Zarattini, Aziz y Barbon ("Beat the Market"): fuera de la zona de ruido
                            de 14 dias y del lado del VWAP, control cada 30 min, stop dinamico, cierre fin de sesion.
  HoraBTC  (BTC)          : estacionalidad de Bitcoin (Quantpedia): compra 21:00 UTC, vende 23:00 UTC.
  NocheOro (Oro)          : efecto noche del oro (Blose et al. 2018): compra 19:00 NY, cierra 08:00 NY.
  ORBRetest(NY + DAX)     : rango de los primeros 30 min de Wall Street (DAX: Frankfurt), ruptura y retest, TP 2R.
  AsiaSweep(Londres)      : falsa ruptura del rango asiatico en la apertura de Londres + quiebre de estructura,
                            objetivo el lado opuesto del rango.
  EMAVWAP  (todos)        : tendencia con VWAP diario + retroceso a EMA21/VWAP + giro de EMA9, TP 2R.
  Hyenuk Chu ("Hazlo simple"): ORB15 (rango 9:30-9:45 NY, ruptura con volumen, 2R) · MaxHist (rompe el maximo
                            del historial diario en tendencia, solo compras) · Medias (rebote en EMA8 5m / SMA20 15m
                            con SMA200 + martillo/envolvente) · Gap (cierre o continuacion del gap de apertura, indices).
  Dr. Inversor (todos)    : DI_EMA (EMA200 de 15m da el sesgo, rebote en EMA20 con vela fuerte) · DI_Ruptura
                            (rompe el max/min de ayer con volumen y entra en el pullback) · DI_RSI (divergencia
                            RSI 15m + quiebre de estructura). Todas 2R y descartan si el objetivo esta bloqueado.
  RSI2     (todos)        : RSI(2) de Larry Connors a favor de la SMA 200: compra RSI2<5 / vende >95, TP 1 ATR, SL 2 ATR.
  Squeeze  (todos)        : TTM Squeeze de John Carter: Bollinger dentro de Keltner 6+ velas y disparo con momentum.
  ZonaBOS  (todos)        : escenario tipo Aura: BOS -> orden limite en el borde de la zona que lo origino,
                            stop debajo de la zona, TP en la liquidez (>= 2R).
  Gotobi   (USD/JPY)      : dias de pago en Japon (5, 10, 15...): compra 8:00 JST, cierre en el fixing 9:55 JST.

Horario de alertas: BTC 24/7 · Oro 24h (dom 18:00 a vie 17:00 NY, pausa 17-18) ·
Forex en killzones Londres (2-5 NY) y Nueva York (7-10 NY). Se cambia en KZ_DEFAULT.
Todas las decisiones se toman SOLO con velas cerradas (sin repintado).
Herramienta educativa. No es asesoria financiera. Prueba primero en demo.
"""
import argparse
import json
import os
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

try:
    import ccxt
except Exception:  # pragma: no cover
    ccxt = None
try:
    import yfinance as yf
except Exception:  # pragma: no cover
    yf = None

NY = ZoneInfo("America/New_York")
UTC = timezone.utc

DEFAULT_SECRETS = {
    "TELEGRAM_TOKEN": "9148434925:AAH_AuswS-GGPHadFBwcrDOUUIwBFbXvtDs",
    "TELEGRAM_CHAT_IDS": "1496321437,5880373359",
}

# ----------------------------------------------------------------- ACTIVOS
# Los 5 mercados que vigila el bot. Para agregar otro, sumalo aqui y en ESTRATEGIAS_ACTIVO.
CRIPTO = ["BTC/USDT"]
FOREX = {"EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X", "USD/JPY": "USDJPY=X", "USD/CAD": "USDCAD=X"}
ORO = {"XAU/USD (Oro)": "GC=F"}   # respaldo: futuro COMEX. En vivo se usa PAXG/USDT (spot, sin cambios de contrato)
ORO_CCXT = {"XAU/USD (Oro)": "PAXG/USDT"}  # token 1:1 con oro fisico: sigue al spot y no tiene saltos de "roll"
INDICES = {"NASDAQ 100 (NQ)": "NQ=F", "S&P 500 (ES)": "ES=F", "DOW 30 (YM)": "YM=F", "DAX 40": "^GDAXI",
           "FTSE 100": "^FTSE", "NIKKEI 225": "^N225", "EURO STOXX 50": "^STOXX50E", "CAC 40": "^FCHI"}
# Metales y energia (futuros CME/ICE, horario Globex): se tratan como el oro
METALES = {"XAG/USD (Plata)": "SI=F", "WTI (Petróleo)": "CL=F", "BRENT (Petróleo)": "BZ=F"}
# USD por punto de 1 micro contrato (MNQ, MES, MYM, micro DAX FDXS ~1 EUR)
PUNTO_MICRO = {"NASDAQ 100 (NQ)": 2.0, "S&P 500 (ES)": 5.0, "DOW 30 (YM)": 0.5, "DAX 40": 1.1,
               "FTSE 100": 1.27, "NIKKEI 225": 0.07, "EURO STOXX 50": 1.08, "CAC 40": 1.08}

# Que estrategias corre cada mercado (ver la cabecera del archivo)
ESTRATEGIAS_ACTIVO = {
    "BTC/USDT": ["SMC", "Barrido", "Tortugas", "Setup91", "ORB", "HolyGrail", "VWAP", "Ruido", "HoraBTC", "ORBRetest", "EMAVWAP", "ORB15", "MaxHist", "Medias", "DI_EMA", "DI_Ruptura", "DI_RSI", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "EUR/USD": ["SMC", "Barrido", "Londres", "Setup91", "ORB", "HolyGrail", "VWAP", "Ruido", "ORBRetest", "AsiaSweep", "EMAVWAP", "ORB15", "Medias", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "GBP/USD": ["SMC", "Barrido", "Londres", "Setup91", "ORB", "HolyGrail", "VWAP", "Ruido", "AsiaSweep", "EMAVWAP", "Medias", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "USD/JPY": ["SMC", "Barrido", "Tortugas", "Setup91", "ORB", "HolyGrail", "Gotobi", "VWAP", "Ruido", "ORBRetest", "AsiaSweep", "EMAVWAP", "ORB15", "Medias", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "USD/CAD": ["SMC", "Barrido", "Londres", "Setup91", "ORB", "HolyGrail", "VWAP", "Ruido", "ORBRetest", "AsiaSweep", "EMAVWAP", "ORB15", "Medias", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "XAU/USD (Oro)": ["SMC", "Barrido", "Tortugas", "Setup91", "ORB", "HolyGrail", "VWAP", "Ruido", "NocheOro", "ORBRetest", "AsiaSweep", "EMAVWAP", "ORB15", "MaxHist", "Medias", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "NASDAQ 100 (NQ)": ["SMC", "Barrido", "ORB", "VWAP", "Ruido", "ORBRetest", "EMAVWAP", "ORB15", "MaxHist", "Medias", "Gap", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "S&P 500 (ES)": ["SMC", "Barrido", "ORB", "VWAP", "Ruido", "ORBRetest", "EMAVWAP", "ORB15", "MaxHist", "Medias", "Gap", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "DOW 30 (YM)": ["SMC", "Barrido", "ORB", "VWAP", "Ruido", "ORBRetest", "EMAVWAP", "ORB15", "MaxHist", "Medias", "Gap", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "DAX 40": ["SMC", "Barrido", "ORB", "VWAP", "Ruido", "ORBRetest", "AsiaSweep", "EMAVWAP", "Medias", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "FTSE 100": ["SMC", "Barrido", "ORB", "VWAP", "Ruido", "ORBRetest", "EMAVWAP", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "NIKKEI 225": ["SMC", "Barrido", "ORB", "VWAP", "Ruido", "ORBRetest", "EMAVWAP", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "EURO STOXX 50": ["SMC", "Barrido", "ORB", "VWAP", "Ruido", "ORBRetest", "EMAVWAP", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "CAC 40": ["SMC", "Barrido", "ORB", "VWAP", "Ruido", "ORBRetest", "EMAVWAP", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "XAG/USD (Plata)": ["SMC", "Barrido", "Tortugas", "ORB", "VWAP", "ORBRetest", "EMAVWAP", "DI_EMA", "DI_Ruptura", "DI_RSI", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "WTI (Petróleo)": ["SMC", "Barrido", "Tortugas", "ORB", "VWAP", "ORBRetest", "EMAVWAP", "DI_EMA", "DI_Ruptura", "DI_RSI", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "BRENT (Petróleo)": ["SMC", "Barrido", "Tortugas", "ORB", "VWAP", "ORBRetest", "EMAVWAP", "DI_EMA", "DI_Ruptura", "DI_RSI", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
}

# ================================================================= PERFIL GANADOR
# Combinaciones que PASARON el backtest de 2 ANOS en 15m (Dukascopy/ccxt, costes incluidos): positivas, siguen
# positivas con costes x2 y ganan en la 1a y la 2a mitad. En vivo el bot solo avisa de estas.
#   ORB apertura S&P 500 + "solo_confirma": 62 ops, +0,35 R, PF 1,47, costes x2 +0,20
#   Divergencia RSI (Dr. Inversor) S&P 500: 32 ops, +0,22 R, PF 1,48
#   EMA 20/200 (Dr. Inversor) S&P 500 + "solo_confirma": 52 ops, +0,09 R, PF 1,18
#   ORB + Retest Dow 30: 101 ops, +0,16 R, PF 1,30
#   ORB apertura DAX + "sin_contradice": 227 ops, +0,16 R, PF 1,22
#   Confluencia VWAP Oro + "sin_contradice": 520 ops, +0,09 R, PF 1,15
#   Tortugas Oro: 24 ops, +0,44 R, PF 1,99 (sistema diario clasico, pocas operaciones)
# Descartadas a 2 anos (iban bien a 6 meses): ORB + Retest DAX, EMA 20/200 DAX, Ruptura de Londres EUR/USD,
# Tortugas BTC (1a mitad negativa).
GANADORAS = {
    ("S&P 500 (ES)", "15m"): ["ORB", "DI_RSI", "DI_EMA"],
    ("DAX 40", "15m"): ["ORB"],
    ("DOW 30 (YM)", "15m"): ["ORBRetest"],
    ("XAU/USD (Oro)", "15m"): ["VWAP", "Tortugas", "MaxHist", "NocheOro"],
}
#   Maximos historicos (Hyenuk Chu) Oro: 46 ops, +0,63 R, PF 2,36, costes x2 +0,57 -> ROBUSTA (depende de que
#     el oro siga en tendencia alcista: solo compra en maximos)
#   Oro de noche (Blose et al.) + "solo_confirma": 162 ops, +0,14 R, PF 1,27 -> ROBUSTA

# EXPERIMENTALES: positivas a 2 anos pero SIN pasar todas las pruebas (pocas ops o una mitad negativa).
# Se envian marcadas con 🧪 para tener senales en forex y BTC; el diario y el apagado automatico las vigilan.
EXPERIMENTALES = {
    # Aura+ (BOS + FVG/OTE + 1H + descuento), 2 anos con costes BAJOS (cuenta Raw/ECN):
    #   USD/JPY 15m: 152 ops, +0,12 R, PF 1,17 (robusta solo con spread bajo); GBP/USD 15m: 152 ops, +0,09 R
    ("USD/JPY", "15m"): ["DI_RSI", "AuraPlus"],   # DI_RSI: 36 ops, +0,20 R, PF 1,56 (1a mitad -0,09)
    ("GBP/USD", "15m"): ["HolyGrail", "AuraPlus"],  # HolyGrail: 15 ops, +0,32 R, PF 1,65 (pocas ops)
    ("BTC/USDT", "15m"): ["Tortugas"],   # 31 ops, +0,15 R, PF 1,28 (1a mitad -0,35)
    # Capital Trading (bloque M15), backtest 23/11/2026 con ~2 meses (Dukascopy bloqueado): positiva en las dos
    # mitades y con costes x2. Dow: 32 ops +0,32R PF 1,37 · S&P: 29 ops +0,61R PF 1,66. Forex, oro y BTC: negativa.
    ("DOW 30 (YM)", "15m"): ["CT_Bloque"],
    ("S&P 500 (ES)", "15m"): ["CT_Bloque"],
}

# Filtro de LECTURA DE ESTRUCTURA por combinacion (confirmado a 2 anos). Solo donde mejora.
FILTRO_LECTURA = {
    ("S&P 500 (ES)", "15m", "ORB"): "solo_confirma",
    ("S&P 500 (ES)", "15m", "DI_EMA"): "solo_confirma",
    ("DAX 40", "15m", "ORB"): "sin_contradice",
    ("XAU/USD (Oro)", "15m", "VWAP"): "sin_contradice",
    ("XAU/USD (Oro)", "15m", "NocheOro"): "solo_confirma",
}

ACTIVOS = {}
for _c in CRIPTO:
    ACTIVOS[_c] = {"tipo": "cripto", "yf": _c.replace("/USDT", "-USD")}
for _k, _v in FOREX.items():
    ACTIVOS[_k] = {"tipo": "forex", "yf": _v}
for _k, _v in ORO.items():
    ACTIVOS[_k] = {"tipo": "oro", "yf": _v, "ccxt": ORO_CCXT.get(_k)}
# Mercados que escanea el bot en vivo: los de Cisco (forex, oro, BTC) + los indices robustos a 2 anos.
# FTSE, Nikkei, Euro Stoxx, CAC, plata y petroleo quedan definidos solo para investigar con el backtest.
MIS_MERCADOS = set(CRIPTO) | set(FOREX) | set(ORO) | {"S&P 500 (ES)", "DAX 40", "DOW 30 (YM)"}
for _k, _v in INDICES.items():
    ACTIVOS[_k] = {"tipo": "indice", "yf": _v}
for _k, _v in METALES.items():
    ACTIVOS[_k] = {"tipo": "oro", "yf": _v}

def mercados_vivos():
    """Mercados que escanea el bot: los 17 en modo 'todas'; si no, MIS_MERCADOS."""
    return list(ACTIVOS) if CUENTA.get("modo") == "todas" else [x for x in ACTIVOS if x in MIS_MERCADOS]


ADX_MIN = {"cripto": 18, "forex": 20, "oro": 20, "indice": 20}
EXCHANGES = ["kucoin", "okx", "bybit", "binance"]   # binance al final: bloquea IPs de EE.UU.
TF_MIN = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}
# Yahoo: intervalos < 1h solo ultimos 60 dias; 1h solo ultimos 730 dias.
YF_CFG = {"1m": ("1m", "5d"), "5m": ("5m", "15d"), "15m": ("15m", "30d"), "1h": ("1h", "60d"), "1d": ("1d", "2y")}
YF_LIMITE_DIAS = {"1m": 7, "5m": 59, "15m": 59, "30m": 59, "1h": 729, "1d": 3650}
COOLDOWN_H = 4
VENTANA = 300          # velas de entrada que mira el motor (igual en vivo y en backtest)
VENTANA_CTX = 200      # velas 1H de contexto

# Killzones en hora de Nueva York (ICT). Se pueden editar.
KILLZONES = {
    "Asia": (19.0, 22.0),
    "Londres": (2.0, 5.0),
    "Nueva York": (7.0, 10.0),
    "London Close": (10.0, 12.0),
}
# Lista vacia = alertas 24 horas (siempre que el mercado este abierto)
KZ_DEFAULT = {"cripto": [],                          # BTC: 24/7
              "forex": ["Londres", "Nueva York"],
              "oro": [],                             # Oro: 24h de domingo 18:00 a viernes 17:00 NY
              "indice": ["Nueva York"]}

# ================================================================= TU CUENTA (EDITA AQUI)
# Copia estos datos de tu MT5/MT4: clic derecho en el simbolo -> "Especificacion" (Specification):
#   "Tamano del contrato" (Contract size) y "Volumen minimo" (Minimum volume).
# Valores por defecto = cuenta estandar habitual: forex 100.000 unidades por lote, oro 100 oz por lote.
# Si tu cuenta es CENT, escribe aqui el tamano de contrato que muestre tu MT5 para ese simbolo.
CUENTA = {
    "activo": False,            # False = bot APAGADO: termina al arrancar sin escanear ni enviar nada
    "banco": 50.0,              # capital en USD
    "riesgo_pct": 2.0,          # % del capital que arriesgas por operacion ($0.20 con $10)
    "riesgo_max_pct": 5.0,      # si el lote minimo obliga a arriesgar mas que esto, la senal se marca NO OPERABLE
    "lote_min": 0.01,
    "paso_lote": 0.01,
    "contrato_forex": 100_000,
    "contrato_oro": 100,
    "apalancamiento_max": 20,   # BTC: si la posicion necesita mas apalancamiento que esto, NO OPERABLE
    "solo_operables": False,    # True = no envia las senales que tu cuenta no puede operar
    "filtro_noticias": True,    # no avisar 30 min antes ni 15 min despues de una noticia de ALTO impacto
    "reactivar": [],            # nombres de estrategias apagadas por el freno que quieres volver a activar
    "modo": "todas",            # "todas" = TODAS las estrategias, los 17 mercados, 24 h (cada alerta dice si esta
                                #   probada) · "ganadoras" = solo las robustas a 2 anos · "comite" = votan y filtran
                                # (backtest del comite 23/11/2026: a 2 anos en DAX y Dow TODOS los niveles pierden
                                #  y A+ ~ C; el comite no crea ventaja -> se usan solo las GANADORAS)
    "max_abiertas": 15,         # cartera: maximo de operaciones abiertas a la vez (5 por nivel x 3 niveles)
    "una_por_mercado": True,    # cartera: no abrir otra senal en un mercado con una operacion abierta
    "motor_streamlit": False,   # True = el panel de Streamlit TAMBIEN envia alertas (duplica a GitHub Actions)
    "filtro_estructura": "anotar",  # lectura de estructura: "anotar" (solo informa), "sin_contradice" o "solo_confirma"
    "tfs": ["5m", "15m"],       # temporalidades de entrada que escanea el bot (alertas de 5m y de 15m)
    # --- Gestion de riesgo por NIVEL del comite (modo comite) ---
    # A+ = senal mas solida (riesgo bajo) · A = media · B = la mas debil (riesgo alto). C = solo observacion.
    "riesgo_nivel": {"A+": 2.0, "A": 1.0, "B": 0.5},   # % del capital que arriesga cada nivel
    "cupos": {"A+": 5, "A": 5, "B": 5},                 # maximo de operaciones abiertas por nivel
    "riesgo_total_max_pct": 6.0,  # suma del riesgo de TODAS las abiertas (no se abre otra si se pasa)
    "max_por_exposicion": 2,      # maximo de abiertas apostando lo mismo (p. ej. 2 contra el USD, 2 indices USA)
    "rr_min": 1.5,                # ratio minimo beneficio:riesgo del TP1 (menos = solo observacion)
    "agrupar_alertas": True,      # True = UN mensaje por escaneo con todas las senales nuevas
    "pausa_min": 60,              # minutos entre dos alertas de la MISMA estrategia, mercado, direccion y TF
                                  # (el mismo setup nunca se repite; el backtest sigue usando COOLDOWN_H)
    "formato": "corto",           # "corto" = senal estilo canal (activo, direccion, tiempo, ejecucion, niveles)
                                  # "completo" = ficha con votos, lectura de estructura y maquina del tiempo
    "solo_senales": True,         # True = a Telegram SOLO llegan las senales operables (sin lista de observacion,
                                  # cierres del diario, noticias, informes ni avisos de freno). Todo se sigue
                                  # registrando y se consulta en el chat con /diario y /estado.
    "imagen_alertas": False,      # True = cada alerta operable llega con su grafico (ahora: solo mensaje resumido)
}

LOTE = {"forex": CUENTA["contrato_forex"], "oro": CUENTA["contrato_oro"]}
NQ_USD_PUNTO, MNQ_USD_PUNTO = 20.0, 2.0

PARAMS_DEFAULT = {
    "min_score": 3,                 # de 4 confluencias reales
    "banco": CUENTA["banco"],
    "riesgo": CUENTA["riesgo_pct"], # % del banco por operacion
    "kz": dict(KZ_DEFAULT),         # tipo -> lista de killzones ([] = sin filtro)
    "fib": (0.5, 0.79),             # zona OTE (retroceso del impulso)
    "ventana_bos": 40,              # el BOS debe estar dentro de las ultimas N velas
    "estrategias": ["SMC", "Barrido", "Tortugas", "Londres", "Setup91", "ORB", "HolyGrail", "Gotobi", "VWAP", "Ruido", "HoraBTC", "NocheOro", "ORBRetest", "AsiaSweep", "EMAVWAP", "ORB15", "MaxHist", "Medias", "Gap", "DI_EMA", "DI_Ruptura", "DI_RSI", "Judas", "RSI2", "Squeeze", "ZonaBOS", "BOSFVG", "AuraPlus", "BOSMercado", "CT_Bloque", "CT_Confirma"],
    "s91_filtro_1h": True,          # Setup 9.1 solo a favor del sesgo 1H (False = reglas puras)
    "solo_ganadoras": True,         # en vivo: solo las combinaciones de GANADORAS (python bot_pro.py --todas = todas)
}


# ----------------------------------------------------------------- SECRETS
def secreto(name):
    """Prioridad: variable de entorno (o st.secrets, que app.py copia al entorno) -> valor por defecto."""
    return str(os.environ.get(name) or DEFAULT_SECRETS.get(name, "")).strip()


TG_MAX = 3900          # Telegram acepta 4096 caracteres por mensaje: dejamos margen
TG_PAUSA = 1.1         # segundos entre mensajes al mismo chat (limite de Telegram: ~1 por segundo)
_TG = {"ultimo": 0.0}
_dormir = time.sleep   # se sustituye en los tests


def trozos_telegram(texto, maximo=TG_MAX):
    """Parte un texto largo en mensajes <= maximo, cortando por bloques en blanco y luego por lineas."""
    texto = str(texto)
    if len(texto) <= maximo:
        return [texto]
    partes, actual = [], ""
    for linea in texto.split("\n"):
        while len(linea) > maximo:                    # una linea gigante: se corta a la fuerza
            if actual:
                partes.append(actual)
                actual = ""
            partes.append(linea[:maximo])
            linea = linea[maximo:]
        if len(actual) + len(linea) + 1 > maximo:
            partes.append(actual)
            actual = linea
        else:
            actual = f"{actual}\n{linea}" if actual else linea
    if actual:
        partes.append(actual)
    return [p for p in partes if p.strip()]


def _post_telegram(token, chat_id, texto):
    """Un envio con pausa minima entre mensajes y un reintento si Telegram pide esperar (429)."""
    for intento in range(3):
        espera = TG_PAUSA - (time.time() - _TG["ultimo"])
        if espera > 0:
            _dormir(espera)
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat_id, "text": texto}, timeout=15)
        _TG["ultimo"] = time.time()
        if r.status_code == 429 and intento < 2:
            try:
                retry = float(r.json().get("parameters", {}).get("retry_after", 5))
            except Exception:
                retry = 5.0
            _dormir(min(retry, 60) + 0.5)
            continue
        return r
    return r


def avisar(texto):
    """Mensajes informativos (diario, noticias, informes, freno): no se envian si CUENTA['solo_senales']."""
    if CUENTA.get("solo_senales"):
        print(f"  (no enviado: solo señales) {str(texto).splitlines()[0][:80]}", flush=True)
        return True, "Omitido (solo señales)"
    return enviar_telegram(texto)


ENCABEZADO = "🏛️ TERMINAL BALLENA"


def con_encabezado(texto):
    """Nombre del bot en la primera linea de cada mensaje (para distinguirlo de Ballena EMAs)."""
    texto = str(texto)
    return texto if texto.startswith(ENCABEZADO) else f"{ENCABEZADO}\n{texto}"


def enviar_telegram(texto):
    texto = con_encabezado(texto)
    token = secreto("TELEGRAM_TOKEN")
    ids = [i.strip() for i in secreto("TELEGRAM_CHAT_IDS").replace(";", ",").split(",") if i.strip()]
    if not token or not ids:
        return False, "Faltan TELEGRAM_TOKEN / TELEGRAM_CHAT_IDS"
    errores = []
    for chat_id in ids:
        for parte in trozos_telegram(texto):
            try:
                r = _post_telegram(token, chat_id, parte)
                if not r.ok:
                    errores.append(f"{chat_id}: {r.status_code} {r.text[:120]}")
                    break
            except Exception as e:
                errores.append(f"{chat_id}: {e}")
                break
    return (not errores), ("; ".join(errores) or "Enviado")


# ----------------------------------------------------------------- HORARIOS
def _ny(ahora=None):
    if ahora is None:
        return datetime.now(NY)
    if isinstance(ahora, pd.Timestamp):
        ahora = ahora.to_pydatetime()
    if ahora.tzinfo is None:
        ahora = ahora.replace(tzinfo=UTC)
    return ahora.astimezone(NY)


def mercado_abierto(tipo, ahora=None):
    """
    Cripto: 24/7.
    Forex:  domingo 17:00 -> viernes 17:00 (hora NY).
    Oro (GC) y Nasdaq (NQ) en CME Globex: domingo 18:00 -> viernes 17:00 NY,
    con pausa diaria 17:00-18:00 NY.
    """
    if tipo == "cripto":
        return True
    n = _ny(ahora)
    h, wd = n.hour + n.minute / 60, n.weekday()   # lunes=0 ... domingo=6
    if wd == 5:
        return False
    if tipo == "forex":
        if wd == 4 and h >= 17:
            return False
        if wd == 6 and h < 17:
            return False
        return True
    # oro e indices (CME Globex)
    if wd == 6:
        return h >= 18
    if wd == 4 and h >= 17:
        return False
    return not (17 <= h < 18)


def killzone_actual(ahora=None):
    n = _ny(ahora)
    h = n.hour + n.minute / 60
    for nombre, (a, b) in KILLZONES.items():
        if a <= h < b:
            return nombre
    return None


def en_killzone(tipo, p, ahora=None):
    """True si no hay filtro para ese mercado o si estamos dentro de alguna killzone elegida."""
    zonas = (p.get("kz") or {}).get(tipo, [])
    if not zonas:
        return True
    return killzone_actual(ahora) in zonas


# ----------------------------------------------------------------- DATOS
_EX = {}


def _exchange(nombre):
    if nombre not in _EX:
        _EX[nombre] = getattr(ccxt, nombre)({"enableRateLimit": True, "timeout": 15000})
    return _EX[nombre]


def _ts_utc(x):
    t = pd.Timestamp(x)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def _df_ccxt(raw):
    df = pd.DataFrame(raw, columns=["t", "open", "high", "low", "close", "volume"])
    df["t"] = pd.to_datetime(df["t"], unit="ms", utc=True)
    df = df.drop_duplicates("t").set_index("t").sort_index()
    return df.astype(float)


def ohlcv_ccxt(simbolo, tf, limite=None):
    if ccxt is None:
        return None
    if limite is None:                       # mas historia en 5m/15m: la maquina del tiempo agrupa por hora del dia
        limite = 1000 if tf in ("5m", "15m") else 500
    for nombre in EXCHANGES:
        for lim in dict.fromkeys((limite, 500, 300)):       # algunos exchanges topan en 300-500 velas
            try:
                raw = _exchange(nombre).fetch_ohlcv(simbolo, timeframe=tf, limit=lim)
                if raw and len(raw) > 50:
                    return _df_ccxt(raw)
            except Exception:
                continue
    return None


def historico_ccxt(simbolo, tf, desde, hasta=None, max_lotes=400):
    """Descarga paginada (since = ultima vela + 1 ms), como en los ejemplos oficiales de ccxt."""
    if ccxt is None:
        return None
    desde_ms = int(_ts_utc(desde).timestamp() * 1000)
    hasta_ms = int(_ts_utc(hasta or datetime.now(UTC)).timestamp() * 1000)
    for nombre in EXCHANGES:
        try:
            ex = _exchange(nombre)
            since, filas = desde_ms, []
            for _ in range(max_lotes):
                lote = ex.fetch_ohlcv(simbolo, timeframe=tf, since=since, limit=1000)
                if not lote:
                    break
                filas += lote
                nuevo = lote[-1][0] + 1
                if nuevo <= since or lote[-1][0] >= hasta_ms:
                    break
                since = nuevo
            if len(filas) > 200:
                df = _df_ccxt(filas)
                return df[df.index < pd.Timestamp(hasta_ms, unit="ms", tz="UTC")]
        except Exception:
            continue
    return None


def _limpiar_yf(d):
    if d is None or d.empty:
        return None
    if isinstance(d.columns, pd.MultiIndex):
        d.columns = d.columns.get_level_values(0)
    d = d.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
    d.index = pd.to_datetime(d.index, utc=True)
    return d.astype(float)


def ohlcv_yf(ticker, tf):
    if yf is None:
        return None
    interval, periodo = YF_CFG[tf]
    try:
        return _limpiar_yf(yf.download(ticker, interval=interval, period=periodo, progress=False,
                                       auto_adjust=False, threads=False))
    except Exception:
        return None


def historico_yf(ticker, tf, desde=None, hasta=None):
    """Respeta los limites de Yahoo: <1h = 60 dias, 1h = 730 dias."""
    if yf is None:
        return None
    lim = datetime.now(UTC) - timedelta(days=YF_LIMITE_DIAS[tf])
    ini = max(_ts_utc(desde) if desde else _ts_utc(lim), _ts_utc(lim))
    fin = _ts_utc(hasta) if hasta else None
    try:
        return _limpiar_yf(yf.download(ticker, interval=tf, start=ini.to_pydatetime(),
                                       end=fin.to_pydatetime() if fin is not None else None,
                                       progress=False, auto_adjust=False, threads=False))
    except Exception:
        return None


_CACHE_DATOS = {}
CACHE_SEG = 120


def obtener(nombre, tf):
    """Velas recientes con cache de 2 minutos (un escaneo de 17 mercados no descarga dos veces lo mismo)."""
    k = (nombre, tf)
    v = _CACHE_DATOS.get(k)
    if v is not None and time.time() - v[0] < CACHE_SEG:
        return v[1]
    df = _obtener_red(nombre, tf)
    if df is not None:
        _CACHE_DATOS[k] = (time.time(), df)
    return df


# 💱 Pedido de la dueña (18-dic-2026): el diario de forex de Yahoo (intervalo 1d) trae el CIERRE del día anterior
# (ver investigacion/audita_fx_yahoo/propuesta.md). Con True, el diario de forex (Tortugas, salida por canal) se arma
# con velas de 1H cortando el día a las 22:00 UTC, como en ballena_dorada.FX_DIARIO_DE_1H. Si la 1H falla, se usa el
# diario de Yahoo de siempre. Con False vuelve al diario de Yahoo tal cual.
FX_DIARIO_DE_1H = True
FX_CORTE_UTC = 22
FX_DIAS_1H = 100        # ~70 días hábiles: Tortugas mira las últimas 60 velas diarias


def diario_fx_de_1h(df_1h, corte_utc=FX_CORTE_UTC):
    """Velas diarias de forex desde 1H (copia de ballena_dorada.diario_fx_de_1h: bot_pro no depende de ese modulo).
    Día D = de las 22:00 UTC de D-1 a las 22:00 UTC de D, etiquetado D 00:00 UTC. Domingo se suma al lunes; sin
    sábados ni días vacíos."""
    if df_1h is None or len(df_1h) == 0:
        return None
    d = df_1h[["open", "high", "low", "close", "volume"]].astype(float).sort_index()
    idx = pd.DatetimeIndex(pd.to_datetime(d.index, utc=True))
    dia = (idx + pd.Timedelta(hours=24 - corte_utc)).floor("D")
    dia = dia.where(dia.dayofweek != 6, dia + pd.Timedelta(days=1))
    ok = np.asarray(dia.dayofweek != 5)
    d, dia = d[ok], dia[ok]
    if d.empty:
        return None
    out = d.groupby(dia).agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    out = out.dropna(subset=["open", "high", "low", "close"])
    out.index = pd.DatetimeIndex(out.index).tz_convert("UTC")
    out.index.name = "Date"
    return out if len(out) else None


def _fx_diario(nombre, meta):
    """Diario de forex desde 1H (100 días de Yahoo; si no, la 1H de obtener). None si no hay 1H."""
    h = None
    try:
        h = historico_yf(meta["yf"], "1h", desde=datetime.now(UTC) - timedelta(days=FX_DIAS_1H))
    except Exception:
        h = None
    if h is None or h.empty:
        try:
            h = obtener(nombre, "1h")
        except Exception:
            h = None
    d = diario_fx_de_1h(h)
    if d is None or len(d) < 2:
        return None
    return d.iloc[1:]          # el primer día puede venir a medias


def _obtener_red(nombre, tf):
    meta = ACTIVOS[nombre]
    if FX_DIARIO_DE_1H and meta.get("tipo") == "forex" and tf == "1d":
        d = _fx_diario(nombre, meta)
        if d is not None and len(d):
            return d
    sym = meta.get("ccxt") or (nombre if meta["tipo"] == "cripto" else None)
    df = ohlcv_ccxt(sym, tf) if sym else None
    if df is None:
        df = ohlcv_yf(meta["yf"], tf)
    return df


def historico(nombre, tf, desde, hasta=None):
    meta = ACTIVOS[nombre]
    df = historico_ccxt(nombre, tf, desde, hasta) if meta["tipo"] == "cripto" else None
    if df is None:
        df = historico_yf(meta["yf"], tf, desde, hasta)
    return df


def solo_cerradas(df, tf, ahora=None):
    """Elimina la vela en formacion: se queda con las velas cuyo cierre (apertura + tf) ya paso."""
    if df is None or df.empty:
        return df
    ahora = _ts_utc(ahora if ahora is not None else datetime.now(UTC))
    cierre = df.index + pd.Timedelta(minutes=TF_MIN[tf])
    return df[cierre <= ahora]


def remuestrear(df, tf):
    """Construye velas de mayor temporalidad (p. ej. 15m -> 1h) con apertura a la izquierda."""
    regla = {"1d": "1D", "1h": "1h", "4h": "4h", "30m": "30min", "15m": "15min"}[tf]
    r = df.resample(regla, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    return r.dropna(subset=["open", "close"])


# ----------------------------------------------------------------- INDICADORES
def atr(df, n=14):
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(),
                    (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def adx(df, n=14):
    up, dn = df["high"].diff(), -df["low"].diff()
    plus = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    minus = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    a = atr(df, n)
    pdi = 100 * plus.ewm(alpha=1 / n, adjust=False).mean() / a
    mdi = 100 * minus.ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False).mean()


def williams_r(df, n=14):
    hh, ll = df["high"].rolling(n).max(), df["low"].rolling(n).min()
    return -100 * (hh - df["close"]) / (hh - ll).replace(0, np.nan)


def swings(df, k=3):
    """Swings confirmados: necesitan k velas cerradas a cada lado."""
    h, l = df["high"].to_numpy(), df["low"].to_numpy()
    sh, sl = [], []
    for i in range(k, len(df) - k):
        if h[i] == h[i - k:i + k + 1].max():
            sh.append(i)
        if l[i] == l[i - k:i + k + 1].min():
            sl.append(i)
    return sh, sl


def perfil_volumen(df, bins=48, area=0.70):
    """POC / VAH / VAL. Si no hay volumen (forex en Yahoo) pondera por tiempo (TPO)."""
    lo, hi = df["low"].min(), df["high"].max()
    if not hi > lo:
        return None
    edges = np.linspace(lo, hi, bins + 1)
    centros = (edges[:-1] + edges[1:]) / 2
    vol = np.zeros(bins)
    pesos = df["volume"].to_numpy() if df["volume"].sum() > 0 else np.ones(len(df))
    i0s = np.clip(np.searchsorted(edges, df["low"].to_numpy(), side="right") - 1, 0, bins - 1)
    i1s = np.clip(np.searchsorted(edges, df["high"].to_numpy(), side="right") - 1, 0, bins - 1)
    for i0, i1, v in zip(i0s, i1s, pesos):
        vol[i0:i1 + 1] += v / (i1 - i0 + 1)
    p = int(vol.argmax())
    objetivo, acc, a, b = vol.sum() * area, vol[p], p, p
    while acc < objetivo and (a > 0 or b < bins - 1):
        arriba = vol[b + 1] if b < bins - 1 else -1
        abajo = vol[a - 1] if a > 0 else -1
        if arriba >= abajo:
            b += 1
            acc += vol[b]
        else:
            a -= 1
            acc += vol[a]
    return {"poc": float(centros[p]), "vah": float(edges[b + 1]), "val": float(edges[a])}


def sesgo_ctx(d1):
    """+1 alcista, -1 bajista, 0 neutral (EMA21/50 + posicion vs POC) sobre velas 1H cerradas."""
    c = d1["close"]
    e21, e50 = c.ewm(span=21, adjust=False).mean(), c.ewm(span=50, adjust=False).mean()
    vp = perfil_volumen(d1.tail(120))
    s, x = 0, c.iloc[-1]
    if x > e50.iloc[-1] and e21.iloc[-1] > e50.iloc[-1]:
        s += 1
    if x < e50.iloc[-1] and e21.iloc[-1] < e50.iloc[-1]:
        s -= 1
    if vp:
        s += 1 if x > vp["poc"] else -1
    return (1 if s >= 1 else -1 if s <= -1 else 0), vp


def _flip(df):
    """Espejo de precios para reutilizar la logica LONG en SHORT."""
    f = pd.DataFrame(index=df.index)
    f["open"], f["close"] = -df["open"], -df["close"]
    f["high"], f["low"] = -df["low"], -df["high"]
    f["volume"] = df["volume"]
    return f


def setup_long(df, ventana=40, fib=(0.5, 0.79), k=3):
    """
    BOS alcista reciente + Order Block (ultima vela bajista antes del impulso).
    Devuelve las piezas por separado para que el score cuente solo confluencias reales:
      toco   -> alguna de las 3 ultimas velas cerradas (posteriores al BOS) tocó el OB sin cerrar debajo
      ote    -> retroceso Fibonacci del impulso dentro de la zona OTE (por defecto 50%-79%)
      fvg    -> hay un Fair Value Gap alcista en el tramo del impulso (entre el minimo y la vela del BOS)
      fresco -> el OB no habia sido mitigado entre el BOS y el toque actual
      roto   -> el precio perdio el origen del impulso (retroceso > 100%): setup invalido
    """
    n = len(df)
    o, h, l, c = (df[x].to_numpy() for x in ("open", "high", "low", "close"))
    sh, _ = swings(df, k)
    for j in reversed([x for x in sh if x < n - 4]):
        if j < n - 90:
            break
        idx = np.where(c[j + 1:] > h[j])[0]
        if len(idx) == 0:
            continue
        i = j + 1 + int(idx[0])                       # vela que cierra por encima del swing (BOS)
        if i < n - ventana or i > n - 2:
            continue
        m = j + int(np.argmin(l[j:i + 1]))            # minimo previo al impulso
        ob = m
        for q in range(m, max(m - 6, -1), -1):
            if c[q] < o[q]:
                ob = q
                break
        ob_lo, ob_hi = float(l[ob]), float(h[ob])
        top, base = float(h[i:].max()), float(l[m])
        if top <= base:
            continue
        px = float(c[-1])
        ratio = (top - px) / (top - base)             # 0.5 = 50% de retroceso
        ini_toque = max(i + 1, n - 3)
        toco = bool((l[ini_toque:] <= ob_hi).any() and px >= ob_lo)
        fresco = not bool((l[i + 1:ini_toque] <= ob_hi).any())
        fvg = any(l[q] > h[q - 2] and l[q] >= ob_lo for q in range(max(m + 2, 2), min(i, n - 1) + 1))
        return {"ob_lo": ob_lo, "ob_hi": ob_hi, "ratio": float(ratio), "toco": toco,
                "ote": bool(fib[0] <= ratio <= fib[1]), "fvg": bool(fvg), "fresco": fresco,
                "roto": bool(ratio > 1.0), "ob_t": df.index[ob], "bos_t": df.index[i],
                "base": base, "top": top}
    return None


# ----------------------------------------------------------------- ANALISIS
def fmt(x):
    return f"{x:,.2f}" if abs(x) >= 100 else (f"{x:.3f}" if abs(x) >= 10 else
                                             (f"{x:.5f}" if abs(x) >= 0.1 else f"{x:.6f}"))


def tamano(nombre, tipo, riesgo_usd, dist, precio):
    """Unidades para cripto; lotes estandar para forex/oro (con valor por punto en USD)."""
    if dist <= 0:
        return 0.0, ""
    if tipo == "cripto":
        u = riesgo_usd / dist
        return u, f"{u:.6f} unid."
    if tipo == "indice":
        cts = riesgo_usd / (dist * PUNTO_MICRO.get(nombre, MNQ_USD_PUNTO))
        return cts, f"{cts:.2f} micro contratos"
    contrato = LOTE[tipo]
    usd_por_unidad = 1.0
    if tipo == "forex" and nombre.startswith("USD/"):   # p. ej. USD/JPY: P&L en JPY -> USD
        usd_por_unidad = 1.0 / precio
    lotes = riesgo_usd / (dist * contrato * usd_por_unidad)
    return lotes, f"{lotes:.4f} lotes"


def usd_por_punto_lote(nombre, tipo, precio):
    """Cuantos USD gana/pierde 1 lote por cada 1.0 de movimiento del precio."""
    if tipo == "indice":
        return PUNTO_MICRO.get(nombre, MNQ_USD_PUNTO)
    usd = 1.0 / precio if (tipo == "forex" and nombre.startswith("USD/")) else 1.0
    return LOTE[tipo] * usd


def viabilidad(s, p):
    """Ajusta el tamano a TU cuenta (lote minimo, paso de lote, apalancamiento) y marca si es operable."""
    banco, dist, px = p["banco"], abs(s["entrada"] - s["sl"]), s["entrada"]
    s["viable"], s["aviso"] = True, ""
    if dist <= 0:
        s["viable"], s["aviso"] = False, "SL invalido"
        return s
    if s["tipo"] == "cripto":
        unid = s["riesgo_usd"] / dist
        nocional = unid * px
        apal = nocional / banco
        s["tamano_txt"] = f"{unid:.6f} unid. · nocional ${nocional:,.2f} (~{apal:.1f}x apalancamiento)"
        if apal > CUENTA["apalancamiento_max"]:
            s["viable"] = False
            s["aviso"] = (f"⚠️ NO OPERABLE: necesitas ~{apal:.0f}x de apalancamiento "
                          f"(tu máximo es {CUENTA['apalancamiento_max']}x).")
        return s
    lote_min, paso = CUENTA["lote_min"], CUENTA["paso_lote"]
    if s["tipo"] == "indice":
        lote_min, paso = 1, 1                       # 1 contrato MNQ
    valor = usd_por_punto_lote(s["activo"], s["tipo"], px)
    lotes = s["riesgo_usd"] / (dist * valor)
    lotes_ok = np.floor(lotes / paso + 1e-9) * paso
    unidad = "micro contratos" if s["tipo"] == "indice" else "lotes"
    if lotes_ok >= lote_min:
        r_real = lotes_ok * dist * valor
        s["tamano_txt"] = f"{lotes_ok:.2f} {unidad} (riesgo real ${r_real:.2f})"
        return s
    r_min = lote_min * dist * valor
    pct = 100 * r_min / banco
    s["tamano_txt"] = f"{lote_min:g} {unidad} (mínimo de tu cuenta)"
    if pct > CUENTA["riesgo_max_pct"]:
        s["viable"] = False
        s["aviso"] = (f"⚠️ NO OPERABLE con ${banco:g}: el lote mínimo ({lote_min:g}) arriesga ${r_min:.2f} "
                      f"({pct:.0f}% de tu cuenta). Opérala solo si tu cuenta permite lotes más pequeños (cent).")
    else:
        s["aviso"] = f"ℹ️ Con el lote mínimo arriesgas ${r_min:.2f} ({pct:.1f}% de tu cuenta)."
    return s


def evaluar_smc(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Estrategia 1 (SMC / Order Blocks). Nucleo comun (vivo y backtest). df y d1 deben contener SOLO velas cerradas a la hora 'ahora'.
    Devuelve (diagnostico, senal|None).
    """
    diag = {"Estrategia": "SMC", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-", "Score": 0,
            "Confluencias": ""}
    if not mercado_abierto(tipo, ahora):
        diag["Estado"] = "Mercado cerrado"
        return diag, None
    if df is None or d1 is None or len(df) < 120 or len(d1) < 60:
        diag["Estado"] = "Sin datos"
        return diag, None
    df, d1 = df.tail(VENTANA), d1.tail(VENTANA_CTX)

    bias, vp = sesgo_ctx(d1)
    diag["Sesgo 1H"] = {1: "Alcista", -1: "Bajista", 0: "Neutral"}[bias]
    diag["_vp"] = vp
    if bias == 0:
        diag["Estado"] = "Sesgo neutral: sin operar"
        return diag, None

    adx_v = float(adx(df).iloc[-1])
    if not adx_v >= ADX_MIN[tipo]:
        diag["Estado"] = f"ADX bajo ({adx_v:.0f} < {ADX_MIN[tipo]})"
        return diag, None

    fib = tuple(p.get("fib", (0.5, 0.79)))
    s = setup_long(df, p.get("ventana_bos", 40), fib) if bias == 1 else \
        setup_long(_flip(df), p.get("ventana_bos", 40), fib)
    if s is None:
        diag["Estado"] = "Sin BOS reciente"
        return diag, None
    if bias == -1:   # deshacer el espejo
        s = {**s, "ob_lo": -s["ob_hi"], "ob_hi": -s["ob_lo"], "base": -s["base"], "top": -s["top"]}
    diag["_ob"] = (s["ob_lo"], s["ob_hi"])
    diag["_ote"] = tuple(sorted((s["top"] - fib[0] * (s["top"] - s["base"]),
                                 s["top"] - fib[1] * (s["top"] - s["base"]))))
    diag["Dir"] = "LONG" if bias == 1 else "SHORT"
    if s["roto"]:
        diag["Estado"] = "Estructura rota (retroceso > 100%)"
        return diag, None

    px = float(df["close"].iloc[-1])
    a_v = float(atr(df).iloc[-1])
    wr = float(williams_r(df).iloc[-1])
    poc_ok = vp is not None and ((px <= vp["poc"]) if bias == 1 else (px >= vp["poc"]))
    conf = {"OTE": s["ote"], "FVG": s["fvg"], "Valor<POC" if bias == 1 else "Valor>POC": poc_ok,
            "OB fresco": s["fresco"]}
    score = int(sum(conf.values()))
    diag["Score"] = score
    diag["Confluencias"] = " · ".join(k for k, v in conf.items() if v) or "-"
    diag["Fib %"] = round(100 * s["ratio"], 1)

    if not s["toco"]:
        diag["Estado"] = f"Esperando retroceso al OB ({score}/4)"
        return diag, None
    if (bias == 1 and wr > -20) or (bias == -1 and wr < -80):
        diag["Estado"] = f"Filtro exhaustacion (Williams {wr:.0f})"
        return diag, None
    if score < p["min_score"]:
        diag["Estado"] = f"Score insuficiente ({score}/4, minimo {p['min_score']})"
        return diag, None
    if not en_killzone(tipo, p, ahora):
        diag["Estado"] = f"Setup valido {score}/4 fuera de killzone"
        return diag, None

    sl = s["ob_lo"] - 0.3 * a_v if bias == 1 else s["ob_hi"] + 0.3 * a_v
    riesgo_px = abs(px - sl)
    if (bias == 1 and sl >= px) or (bias == -1 and sl <= px) or riesgo_px > 3 * a_v:
        diag["Estado"] = "SL invalido o demasiado lejos"
        return diag, None
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, riesgo_px, px)
    diag["Estado"] = "🚨 SEÑAL"
    vela = df.index[-1]
    return diag, {"estrategia": "SMC Order Block", "score_max": 4, "activo": nombre, "tipo": tipo, "dir": diag["Dir"], "bias": bias,
                  "entrada": px, "sl": sl, "tp1": px + bias * 2 * riesgo_px,
                  "tp2": px + bias * 3 * riesgo_px, "riesgo_usd": riesgo_usd,
                  "tamano": tam, "tamano_txt": tam_txt, "score": score,
                  "confluencias": diag["Confluencias"], "kz": killzone_actual(ahora) or "-",
                  "vela": vela, "id": f"SMC|{nombre}|{diag['Dir']}|{s['ob_t']}"}


# ================================================================= ESTRATEGIA 2: BARRIDO DE LIQUIDEZ
def sesgo_estructura(d1, k=3):
    """Sesgo SIN indicadores: maximos y minimos crecientes (+1) o decrecientes (-1) en 1H."""
    sh, sl = swings(d1, k)
    if len(sh) < 2 or len(sl) < 2:
        return 0
    h, l = d1["high"].to_numpy(), d1["low"].to_numpy()
    if h[sh[-1]] > h[sh[-2]] and l[sl[-1]] > l[sl[-2]]:
        return 1
    if h[sh[-1]] < h[sh[-2]] and l[sl[-1]] < l[sl[-2]]:
        return -1
    return 0


def niveles_liquidez(d1, ahora):
    """Maximo/minimo del dia anterior (PDH/PDL) y rango de Asia (19:00-00:00 NY) con velas 1H cerradas."""
    ny = d1.index.tz_convert(NY)
    hoy = _ny(ahora).date()
    dias = sorted({x.date() for x in ny if x.date() < hoy})
    if not dias:
        return None
    ayer = dias[-1]
    m_ayer = np.array([x.date() == ayer for x in ny])
    ini_asia = pd.Timestamp(datetime.combine(hoy, datetime.min.time()), tz=NY) - pd.Timedelta(hours=5)
    fin_asia = pd.Timestamp(datetime.combine(hoy, datetime.min.time()), tz=NY)
    m_asia = (ny >= ini_asia) & (ny < fin_asia)
    niv = {"PDH": float(d1["high"][m_ayer].max()), "PDL": float(d1["low"][m_ayer].min())}
    if m_asia.any():
        niv["Asia H"] = float(d1["high"][m_asia].max())
        niv["Asia L"] = float(d1["low"][m_asia].min())
    return niv


def _barrido_long(df, lows, buscar=12, ref=5):
    """
    LONG: una vela perfora un nivel de liquidez inferior con la mecha y CIERRA por encima (barrido),
    y luego una vela cierra por encima del maximo de las 'ref' velas previas al barrido (cambio de estructura).
    Solo dispara si ese cambio de estructura ocurre en la ULTIMA vela cerrada (una alerta por setup).
    """
    n = len(df)
    o, h, l, c = (df[x].to_numpy() for x in ("open", "high", "low", "close"))
    if c[-1] <= o[-1]:
        return None
    for j in range(n - 2, max(n - 2 - buscar, ref), -1):
        barridos = [nm for nm, lv in lows.items() if l[j] < lv < c[j]]
        if not barridos:
            continue
        nivel_mss = h[j - ref:j].max()
        if c[j] > nivel_mss:                                      # la propia vela del barrido ya rompio
            return None
        previos = c[j + 1:n - 1]
        if (previos > nivel_mss).any() or c[-1] <= nivel_mss:   # ya habia confirmado antes, o no confirma
            return None
        minimo = float(l[j:].min())
        fvg = any(l[q] > h[q - 2] for q in range(j + 2, n))
        return {"barridos": barridos, "minimo": minimo, "mss": float(nivel_mss), "fvg": bool(fvg),
                "vela_barrido": df.index[j]}
    return None


def evaluar_barrido(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Estrategia 'Liquidez + Estructura' (sin indicadores): contexto estructural 1H -> barrido de
    liquidez (PDH/PDL o rango de Asia) -> cambio de estructura en la temporalidad de entrada.
    Basada en los conceptos PUBLICOS de SMC (estructura, bloques institucionales, liquidez).
    No es la estrategia privada de ningun trader.
    """
    diag = {"Estrategia": "Barrido", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora):
        diag["Estado"] = "Mercado cerrado"
        return diag, None
    if df is None or d1 is None or len(df) < 60 or len(d1) < 48:
        diag["Estado"] = "Sin datos"
        return diag, None
    df, d1 = df.tail(VENTANA), d1.tail(VENTANA_CTX)
    bias = sesgo_estructura(d1)
    diag["Sesgo 1H"] = {1: "Alcista", -1: "Bajista", 0: "Rango"}[bias]
    if bias == 0:
        diag["Estado"] = "Estructura 1H en rango: sin operar"
        return diag, None
    niv = niveles_liquidez(d1, ahora)
    if not niv:
        diag["Estado"] = "Sin niveles de liquidez"
        return diag, None
    diag["_niveles"] = niv
    if bias == 1:
        s = _barrido_long(df, {k: v for k, v in niv.items() if k in ("PDL", "Asia L")})
    else:
        s = _barrido_long(_flip(df), {k: -v for k, v in niv.items() if k in ("PDH", "Asia H")})
        if s:
            s = {**s, "minimo": -s["minimo"], "mss": -s["mss"]}
    diag["Dir"] = "LONG" if bias == 1 else "SHORT"
    if s is None:
        diag["Estado"] = "Esperando barrido + cambio de estructura"
        return diag, None
    conf = {"Barrio dia anterior": any(b in ("PDL", "PDH") for b in s["barridos"]), "FVG": s["fvg"]}
    score = int(sum(conf.values()))
    diag["Score"] = score
    diag["Confluencias"] = " · ".join(k for k, v in conf.items() if v) or "-"
    if not en_killzone(tipo, p, ahora):
        diag["Estado"] = f"Barrido valido fuera de killzone ({', '.join(s['barridos'])})"
        return diag, None
    px = float(df["close"].iloc[-1])
    sl = s["minimo"] - bias * 0.1 * abs(px - s["minimo"])
    riesgo_px = abs(px - sl)
    if riesgo_px <= 0 or (bias == 1 and sl >= px) or (bias == -1 and sl <= px):
        diag["Estado"] = "SL invalido"
        return diag, None
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, riesgo_px, px)
    diag["Estado"] = "🚨 SEÑAL"
    return diag, {"estrategia": "Barrido de liquidez", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": px, "sl": sl, "tp1": px + bias * 2 * riesgo_px,
                  "tp2": px + bias * 3 * riesgo_px, "riesgo_usd": riesgo_usd, "tamano": tam,
                  "tamano_txt": tam_txt, "score": score, "score_max": 2,
                  "confluencias": f"barrio {', '.join(s['barridos'])}" + (" · FVG" if s["fvg"] else ""),
                  "kz": killzone_actual(ahora) or "-", "vela": df.index[-1],
                  "id": f"BARRIDO|{nombre}|{diag['Dir']}|{s['vela_barrido']}"}


# ================================================================= ESTRATEGIA 3: TORTUGAS (Richard Dennis)
def atr_n(dd, n=20):
    """N de las Tortugas: media exponencial de 20 dias del rango verdadero."""
    return atr(dd, n)


def evaluar_tortugas(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Sistema 1 de las Tortugas (reglas publicas de Richard Dennis / William Eckhardt):
      Entrada : el precio rompe el maximo (LONG) o minimo (SHORT) de los 20 dias anteriores.
      Stop    : 2N desde la entrada (N = ATR de 20 dias).
      Salida  : cuando el precio toca el minimo de 10 dias (LONG) o el maximo de 10 dias (SHORT).
    Aqui la ruptura se confirma con el CIERRE de la vela de entrada (sin repintado).
    No aplica killzone: es un sistema diario de seguimiento de tendencia.
    """
    diag = {"Estrategia": "Tortugas", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora):
        diag["Estado"] = "Mercado cerrado"
        return diag, None
    if dd is None or df is None or len(dd) < 25 or len(df) < 3:
        diag["Estado"] = "Sin datos diarios"
        return diag, None
    dd = dd.tail(60)
    h20, l20 = float(dd["high"].tail(20).max()), float(dd["low"].tail(20).min())
    h10, l10 = float(dd["high"].tail(10).max()), float(dd["low"].tail(10).min())
    n_val = float(atr_n(dd).iloc[-1])
    c_ant, c_act = float(df["close"].iloc[-2]), float(df["close"].iloc[-1])
    diag["Confluencias"] = f"canal 20d {fmt(l20)} - {fmt(h20)}"
    if c_act > h20 >= c_ant:
        bias = 1
    elif c_act < l20 <= c_ant:
        bias = -1
    else:
        diag["Estado"] = "Dentro del canal de 20 días"
        return diag, None
    diag["Dir"] = "LONG" if bias == 1 else "SHORT"
    sl = c_act - bias * 2 * n_val
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, abs(c_act - sl), c_act)
    salida = l10 if bias == 1 else h10
    diag["Estado"] = "🚨 SEÑAL"
    return diag, {"estrategia": "Tortugas (ruptura 20 días)", "activo": nombre, "tipo": tipo,
                  "dir": diag["Dir"], "bias": bias, "entrada": c_act, "sl": sl, "tp1": None, "tp2": None,
                  "salida": "canal",
                  "salida_txt": f"Salida: cuando toque el {'mínimo' if bias == 1 else 'máximo'} de 10 días "
                                f"(hoy {fmt(salida)}). Sin TP fijo: deja correr la tendencia.",
                  "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1,
                  "score_max": 1, "confluencias": f"rompió {'máximo' if bias == 1 else 'mínimo'} de 20 días · "
                                                  f"N={fmt(n_val)}",
                  "kz": killzone_actual(ahora) or "-", "vela": df.index[-1],
                  "id": f"TORTUGAS|{nombre}|{diag['Dir']}|{dd.index[-1]:%Y-%m-%d}"}


# ================================================================= ESTRATEGIA 4: RUPTURA DE LONDRES
def _pip(nombre):
    return 0.01 if "JPY" in nombre else 0.0001


def evaluar_londres(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Ruptura de Londres (London Breakout, version publicada por DailyForex para GBP/USD):
      Rango  : maximo y minimo de 00:00 a 07:00 GMT.
      Entrada: primera vela que CIERRA fuera del rango entre 07:00 y 11:00 GMT.
      Filtro : se descarta si la vela de ruptura es un pin bar en contra (mecha contraria >= 2x cuerpo).
      Stop   : 1,5 pips mas alla del ultimo swing (minimo para LONG, maximo para SHORT).
      Objetivo: 1,5R.
    """
    diag = {"Estrategia": "Londres", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if tipo != "forex":
        diag["Estado"] = "Solo forex"
        return diag, None
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 40:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    t = _ts_utc(ahora)
    hoy = t.normalize()
    if not (hoy + pd.Timedelta(hours=7) < t <= hoy + pd.Timedelta(hours=11)):
        diag["Estado"] = "Fuera de la ventana 07:00-11:00 GMT"
        return diag, None
    rango = df[(df.index >= hoy) & (df.index < hoy + pd.Timedelta(hours=7))]
    if len(rango) < 4:
        diag["Estado"] = "Sin rango 00-07 GMT"
        return diag, None
    r_hi, r_lo = float(rango["high"].max()), float(rango["low"].min())
    diag["Confluencias"] = f"rango {fmt(r_lo)} - {fmt(r_hi)}"
    diag["_niveles"] = {"Rango H": r_hi, "Rango L": r_lo}
    sesion = df[df.index >= hoy + pd.Timedelta(hours=7)]
    cierres = sesion["close"].to_numpy()
    fuera = (cierres > r_hi) | (cierres < r_lo)
    if not fuera.any() or fuera.argmax() != len(cierres) - 1:     # solo la PRIMERA ruptura del dia
        diag["Estado"] = "Esperando ruptura" if not fuera.any() else "Ruptura de hoy ya avisada"
        return diag, None
    v = df.iloc[-1]
    bias = 1 if v["close"] > r_hi else -1
    cuerpo = abs(v["close"] - v["open"])
    mecha_contra = (v["high"] - max(v["open"], v["close"])) if bias == 1 else (min(v["open"], v["close"]) - v["low"])
    diag["Dir"] = "LONG" if bias == 1 else "SHORT"
    if mecha_contra >= 2 * max(cuerpo, 1e-12):
        diag["Estado"] = "Ruptura con pin bar en contra: descartada"
        return diag, None
    _, sls = swings(df.tail(60), 2)
    shs, _ = swings(_flip(df.tail(60)), 2)
    px, pip = float(v["close"]), _pip(nombre)
    if bias == 1:
        ref = float(df.tail(60)["low"].iloc[sls[-1]]) if sls else float(df["low"].tail(5).min())
        sl = ref - 1.5 * pip
    else:
        ref = float(df.tail(60)["high"].iloc[shs[-1]]) if shs else float(df["high"].tail(5).max())
        sl = ref + 1.5 * pip
    riesgo_px = abs(px - sl)
    if (bias == 1 and sl >= px) or (bias == -1 and sl <= px):
        diag["Estado"] = "SL invalido"
        return diag, None
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, riesgo_px, px)
    diag["Estado"] = "🚨 SEÑAL"
    return diag, {"estrategia": "Ruptura de Londres", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": px, "sl": sl, "tp1": px + bias * 1.5 * riesgo_px, "tp2": None,
                  "r1": 1.5, "tp_r": 1.5, "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt,
                  "score": 1, "score_max": 1, "confluencias": f"rompió rango 00-07 GMT ({fmt(r_lo)}-{fmt(r_hi)})",
                  "kz": killzone_actual(ahora) or "-", "vela": df.index[-1],
                  "id": f"LONDRES|{nombre}|{hoy:%Y-%m-%d}"}


# ================================================================= ESTRATEGIA 5: SETUP 9.1 (Larry Williams / Brasil)
def evaluar_setup91(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Setup 9.1 de Larry Williams, muy difundido en Brasil (Palex - Alexandre Fernandes; citado por
    Alexandre Wolwacz, 2010). Reglas publicas:
      Media    : exponencial de 9 periodos (MME9) sobre el cierre.
      Compra   : la MME9 venia cayendo y GIRA hacia arriba en la vela cerrada (vela senal).
                 Orden de compra stop por encima del maximo de la vela senal.
      Venta    : espejo (la MME9 venia subiendo y gira hacia abajo; venta stop bajo el minimo).
      Stop     : minimo (compra) / maximo (venta) de la vela senal.
      Salida   : al cierre de la vela en que la MME9 gira en contra.
      Anulacion: si la MME9 vuelve a girar en contra antes de activarse la orden.
    """
    diag = {"Estrategia": "Setup 9.1", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora):
        diag["Estado"] = "Mercado cerrado"
        return diag, None
    if df is None or len(df) < 30:
        diag["Estado"] = "Sin datos"
        return diag, None
    ema = df["close"].ewm(span=9, adjust=False).mean().to_numpy()
    sube_ahora, subia_antes = ema[-1] > ema[-2], ema[-2] > ema[-3]
    if sube_ahora and not subia_antes:
        bias = 1
    elif (not sube_ahora) and subia_antes and ema[-1] < ema[-2]:
        bias = -1
    else:
        diag["Estado"] = "MME9 sin giro en la última vela"
        return diag, None
    diag["Dir"] = "LONG" if bias == 1 else "SHORT"
    if p.get("s91_filtro_1h", True) and d1 is not None and len(d1) >= 60:
        b1, _ = sesgo_ctx(d1.tail(VENTANA_CTX))         # filtro opcional: solo a favor del sesgo de 1H
        diag["Sesgo 1H"] = {1: "Alcista", -1: "Bajista", 0: "Neutral"}[b1]
        if b1 != bias:
            diag["Estado"] = "Giro de MME9 contra el sesgo 1H: descartado"
            return diag, None
    if not en_killzone(tipo, p, ahora):
        diag["Estado"] = "Giro de MME9 fuera de killzone"
        return diag, None
    v = df.iloc[-1]
    tick = _pip(nombre) if tipo == "forex" else 0.0
    gatillo = float(v["high"]) + tick if bias == 1 else float(v["low"]) - tick
    sl = float(v["low"]) - tick if bias == 1 else float(v["high"]) + tick
    if abs(gatillo - sl) <= 0:
        diag["Estado"] = "Vela señal sin rango"
        return diag, None
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, abs(gatillo - sl), gatillo)
    diag["Estado"] = "🚨 SEÑAL"
    lado = "COMPRA" if bias == 1 else "VENTA"
    return diag, {"estrategia": "Setup 9.1 (Larry Williams)", "activo": nombre, "tipo": tipo,
                  "dir": diag["Dir"], "bias": bias, "entrada": gatillo, "sl": sl, "tp1": None, "tp2": None,
                  "orden": "stop", "salida": "mme9",
                  "salida_txt": (f"Orden: {lado} STOP en {fmt(gatillo)} ({'máximo' if bias == 1 else 'mínimo'} "
                                 f"de la vela señal). Se anula si la MME9 vuelve a girar en contra.\n"
                                 f"Salida: al cierre de la vela en que la MME9 gire en contra."),
                  "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"MME9 giró {'al alza' if bias == 1 else 'a la baja'}",
                  "kz": killzone_actual(ahora) or "-", "vela": df.index[-1],
                  "id": f"S91|{nombre}|{diag['Dir']}|{df.index[-1]}"}


def simular_91(o, h, l, c, ema, k0, d, gatillo, sl, max_barras):
    """Orden stop: se activa si el precio toca el gatillo antes de que la MME9 gire en contra.
    Sale en el stop o al cierre de la vela en que la MME9 gira en contra. Devuelve (R, idx salida, motivo, entrada)."""
    n = len(c)
    k = None
    for b in range(k0, min(k0 + 10, n)):
        if (d == 1 and h[b] >= gatillo) or (d == -1 and l[b] <= gatillo):
            k = b
            break
        if (ema[b] - ema[b - 1]) * d < 0:            # la media giro en contra: orden anulada
            return None
    if k is None:
        return None
    e = max(o[k], gatillo) if d == 1 else min(o[k], gatillo)   # si abre con gap, entra a la apertura
    riesgo = (e - sl) * d
    if riesgo <= 0:
        return None
    for b in range(k, min(k + max_barras, n)):
        if (d == 1 and l[b] <= sl) or (d == -1 and h[b] >= sl):
            return (sl - e) * d / riesgo, b, "SL", e
        if b > k and (ema[b] - ema[b - 1]) * d < 0:
            return (c[b] - e) * d / riesgo, b, "Giro MME9", e
    b = min(k + max_barras, n) - 1
    return (c[b] - e) * d / riesgo, b, "Tiempo", e


# ================================================================= ESTRATEGIA 6: ORB (Zarattini, Barbon y Aziz)
# Apertura de cada mercado (hora local de su sesion) y duracion de la sesion en horas.
SESION_ORB = {
    "EUR/USD": ("Europe/London", 8, 0, 8.0),        # apertura de Londres
    "GBP/USD": ("Europe/London", 8, 0, 8.0),
    "USD/JPY": ("Asia/Tokyo", 9, 0, 6.0),           # apertura de Tokio
    "USD/CAD": ("America/Toronto", 9, 30, 6.5),     # apertura de Toronto / Wall Street
    "XAU/USD (Oro)": ("America/New_York", 9, 30, 6.5),   # apertura de Wall Street
    "BTC/USDT": ("America/New_York", 9, 30, 6.5),
    "NASDAQ 100 (NQ)": ("America/New_York", 9, 30, 6.5),
    "S&P 500 (ES)": ("America/New_York", 9, 30, 6.5),
    "DOW 30 (YM)": ("America/New_York", 9, 30, 6.5),
    "DAX 40": ("Europe/Berlin", 9, 0, 8.5),
    "FTSE 100": ("Europe/London", 8, 0, 8.5),
    "NIKKEI 225": ("Asia/Tokyo", 9, 0, 6.0),
    "EURO STOXX 50": ("Europe/Berlin", 9, 0, 8.5),
    "CAC 40": ("Europe/Berlin", 9, 0, 8.5),
    "XAG/USD (Plata)": ("America/New_York", 9, 30, 6.5),
    "WTI (Petróleo)": ("America/New_York", 9, 0, 5.5),
    "BRENT (Petróleo)": ("America/New_York", 9, 0, 5.5),
}


def evaluar_orb(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Opening Range Breakout de 5 minutos (Zarattini y Aziz 2023, "Can Day Trading Really Be Profitable?";
    Zarattini, Barbon y Aziz 2024). Reglas publicadas:
      - La PRIMERA vela de la sesion define la direccion: alcista -> LONG, bajista -> SHORT, doji -> nada.
      - Entrada a mercado al cierre de esa primera vela (apertura de la segunda).
      - Stop en el extremo contrario de la primera vela.
      - Objetivo 10R; si no llega, se cierra al final de la sesion.
    En 15m usa la primera vela de 15 minutos (el paper tambien compara rangos de 15/30/60 min).
    """
    diag = {"Estrategia": "ORB", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    ses = SESION_ORB.get(nombre)
    if ses is None or not mercado_abierto(tipo, ahora) or df is None or len(df) < 20:
        diag["Estado"] = ("Sin sesion definida" if ses is None else
                          "Mercado cerrado" if not mercado_abierto(tipo, ahora) else "Sin datos")
        return diag, None
    zona, hh, mm, dur = ses
    v_t = df.index[-1]
    loc = v_t.tz_convert(ZoneInfo(zona))
    if loc.weekday() >= 5 or (loc.hour, loc.minute) != (hh, mm):
        diag["Estado"] = f"Esperando la apertura {hh:02d}:{mm:02d} ({zona.split('/')[-1]})"
        return diag, None
    v = df.iloc[-1]
    cuerpo, rango = float(v["close"] - v["open"]), float(v["high"] - v["low"])
    if rango <= 0 or abs(cuerpo) < 0.1 * rango:
        diag["Estado"] = "Primera vela doji: sin operar"
        return diag, None
    bias = 1 if cuerpo > 0 else -1
    diag["Dir"] = "LONG" if bias == 1 else "SHORT"
    px = float(v["close"])
    sl = float(v["low"]) if bias == 1 else float(v["high"])
    riesgo_px = abs(px - sl)
    if riesgo_px <= 0:
        diag["Estado"] = "SL invalido"
        return diag, None
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, riesgo_px, px)
    tf_min = max(int(df.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
    fin = (v_t + pd.Timedelta(hours=dur)).tz_convert(NY)
    diag["Estado"] = "🚨 SEÑAL"
    return diag, {"estrategia": "ORB apertura (Zarattini/Aziz)", "activo": nombre, "tipo": tipo,
                  "dir": diag["Dir"], "bias": bias, "entrada": px, "sl": sl,
                  "tp1": px + bias * 10 * riesgo_px, "tp2": None, "tp_r": 10, "r1": 10,
                  "max_barras": int(dur * 60 / tf_min),
                  "salida_txt": f"TP (10R): {fmt(px + bias * 10 * riesgo_px)}\n"
                                f"Si no llega, cierra a las {fin:%H:%M} NY (fin de sesion).",
                  "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"1a vela {'alcista' if bias == 1 else 'bajista'} de la apertura",
                  "kz": killzone_actual(ahora) or "-", "vela": v_t,
                  "id": f"ORB|{nombre}|{v_t:%Y-%m-%d}"}


# ================================================================= ESTRATEGIA 7: HOLY GRAIL (Linda Raschke)
def evaluar_holygrail(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Holy Grail de Linda Raschke (Street Smarts, Raschke y Connors). Reglas publicas:
      - ADX(14) > 30 y subiendo: tendencia fuerte. Direccion por +DI / -DI.
      - El precio retrocede y TOCA la EMA 20.
      - Orden stop por encima del maximo (LONG) / bajo el minimo (SHORT) de la vela que toco la EMA.
      - Stop en el otro extremo de esa vela. Objetivo: el ultimo maximo/minimo de la tendencia (min 1,5R).
    """
    diag = {"Estrategia": "HolyGrail", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 60:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    d = df.tail(VENTANA)
    hi, lo, cl = d["high"], d["low"], d["close"]
    up, dn = hi.diff(), -lo.diff()
    a = atr(d, 14)
    pdi = 100 * pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=d.index).ewm(alpha=1 / 14, adjust=False).mean() / a
    mdi = 100 * pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=d.index).ewm(alpha=1 / 14, adjust=False).mean() / a
    ax = adx(d, 14)
    ema = cl.ewm(span=20, adjust=False).mean()
    ax1, ax2 = float(ax.iloc[-1]), float(ax.iloc[-2])
    if not (ax1 > 30 and ax1 >= ax2):
        diag["Estado"] = f"ADX {ax1:.0f}: sin tendencia fuerte"
        return diag, None
    bias = 1 if pdi.iloc[-1] > mdi.iloc[-1] else -1
    diag["Dir"] = "LONG" if bias == 1 else "SHORT"
    v = d.iloc[-1]
    e = float(ema.iloc[-1])
    toca = (v["low"] <= e < v["high"]) if bias == 1 else (v["low"] < e <= v["high"])
    previas_lejos = (lo.iloc[-6:-1] > ema.iloc[-6:-1]).all() if bias == 1 else (hi.iloc[-6:-1] < ema.iloc[-6:-1]).all()
    if not (toca and previas_lejos):
        diag["Estado"] = "Tendencia fuerte, esperando retroceso a la EMA 20"
        return diag, None
    tick = _pip(nombre) if tipo == "forex" else 0.0
    gatillo = float(v["high"]) + tick if bias == 1 else float(v["low"]) - tick
    sl = float(v["low"]) - tick if bias == 1 else float(v["high"]) + tick
    riesgo_px = abs(gatillo - sl)
    extremo = float(hi.tail(20).max()) if bias == 1 else float(lo.tail(20).min())
    tp = extremo if (extremo - gatillo) * bias >= 1.5 * riesgo_px else gatillo + bias * 1.5 * riesgo_px
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, riesgo_px, gatillo)
    lado = "COMPRA" if bias == 1 else "VENTA"
    diag["Estado"] = "🚨 SEÑAL"
    return diag, {"estrategia": "Holy Grail (Raschke)", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": gatillo, "sl": sl, "tp1": tp, "tp2": None, "orden": "stop_tp",
                  "salida_txt": f"Orden: {lado} STOP en {fmt(gatillo)} (válida 3 velas).\n"
                                f"TP: {fmt(tp)} ({abs(tp - gatillo) / riesgo_px:.1f}R)",
                  "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"ADX {ax1:.0f} subiendo · retroceso a EMA20",
                  "kz": killzone_actual(ahora) or "-", "vela": d.index[-1],
                  "id": f"HG|{nombre}|{diag['Dir']}|{d.index[-1]}"}


# ================================================================= ESTRATEGIA 8: GOTOBI (fixing de Tokio, USD/JPY)
JST = ZoneInfo("Asia/Tokyo")


def es_gotobi(fecha):
    """Dias 5, 10, 15, 20, 25 y ultimo del mes (hora de Japon). Si cae en fin de semana, se adelanta al viernes."""
    import calendar
    ult = calendar.monthrange(fecha.year, fecha.month)[1]
    objetivos = []
    for dia in (5, 10, 15, 20, 25, ult):
        f = fecha.replace(day=dia)
        while f.weekday() >= 5:
            f -= timedelta(days=1)
        objetivos.append(f)
    return fecha in objetivos


def evaluar_gotobi(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Efecto Gotobi: en los dias de pago de Japon (5, 10, 15...) los importadores compran dolares antes del
    fixing de Tokio de las 9:55 JST, y USD/JPY tiende a subir de 8:00 a 9:55 JST (NBER w22820 sobre el
    fixing de Tokio; flujos descritos por la prensa de mercado). Regla: COMPRA a las 8:00 JST, cierre
    a las 9:55 JST. Stop = 1 ATR de 1H.
    """
    diag = {"Estrategia": "Gotobi", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if nombre != "USD/JPY" or df is None or d1 is None or len(d1) < 20:
        diag["Estado"] = "Solo USD/JPY"
        return diag, None
    v_t = df.index[-1]
    tf_min = max(int(df.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
    cierre = (v_t + pd.Timedelta(minutes=tf_min)).tz_convert(JST)
    if (cierre.hour, cierre.minute) != (8, 0) or not es_gotobi(cierre.date()):
        diag["Estado"] = "Esperando día Gotobi 8:00 JST"
        return diag, None
    px = float(df["close"].iloc[-1])
    sl = px - float(atr(d1).iloc[-1])
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, px - sl, px)
    diag["Dir"], diag["Estado"] = "LONG", "🚨 SEÑAL"
    fin = cierre.replace(hour=9, minute=55).tz_convert(NY)
    return diag, {"estrategia": "Gotobi (fixing Tokio)", "activo": nombre, "tipo": tipo, "dir": "LONG",
                  "bias": 1, "entrada": px, "sl": sl, "tp1": None, "tp2": None, "tp_r": 50,
                  "max_barras": max(int(115 / tf_min), 1),
                  "salida_txt": f"Salida: a las 9:55 JST ({fin:%H:%M} NY), en el fixing de Tokio.",
                  "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"día Gotobi {cierre:%d/%m}", "kz": killzone_actual(ahora) or "-",
                  "vela": v_t, "id": f"GOTOBI|{cierre:%Y-%m-%d}"}


def simular_stop(o, h, l, c, k0, d, gatillo, sl, tp, max_barras, validez=3):
    """Orden stop pendiente 'validez' velas, luego SL / TP fijos. Devuelve (R, idx salida, motivo, entrada)."""
    n = len(c)
    k = None
    for b in range(k0, min(k0 + validez, n)):
        if (d == 1 and l[b] <= sl) or (d == -1 and h[b] >= sl):
            return None                                  # invalidada antes de activarse
        if (d == 1 and h[b] >= gatillo) or (d == -1 and l[b] <= gatillo):
            k = b
            break
    if k is None:
        return None
    e = max(o[k], gatillo) if d == 1 else min(o[k], gatillo)
    riesgo = (e - sl) * d
    if riesgo <= 0:
        return None
    for b in range(k, min(k + max_barras, n)):
        if (d == 1 and l[b] <= sl) or (d == -1 and h[b] >= sl):
            return (sl - e) * d / riesgo, b, "SL", e
        if (d == 1 and h[b] >= tp) or (d == -1 and l[b] <= tp):
            return (tp - e) * d / riesgo, b, "TP", e
    b = min(k + max_barras, n) - 1
    return (c[b] - e) * d / riesgo, b, "Tiempo", e


# ================================================================= ESTRATEGIA 9: CONFLUENCIA VWAP (tu Quant Terminal)
ADX_VWAP = {"oro": 40.0, "cripto": 38.0, "forex": 35.0, "indice": 35.0}


def evaluar_vwap(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    'Senal Conjunta Unificada' del Institutional Quant Terminal, con sus reglas originales:
      ADX (suavizado span 14) > 35 forex / 38 cripto / 40 oro.
      Confluencias LONG (minimo 2 de 3, y precio >= VWAP):
        1) precio >= VWAP y EMA9 >= EMA21
        2) CVD subiendo o volumen > 1,35x su media de 20
        3) Order Block alcista, FVG alcista o descuento >= 35% del rango de 20 velas
      SHORT en espejo. Freno de exhaustacion: si la vela es enorme tras un tramo largo, no entra.
      SL: swing de 6 velas -/+ 0,6 rango medio (minimo 0,9 rango medio). TP: 2,5R.
    Correcciones: solo velas cerradas, VWAP que se reinicia cada dia (00:00 UTC) y, sin volumen
    (forex en Yahoo), VWAP / CVD ponderados por tiempo en lugar de quedar anulados.
    """
    diag = {"Estrategia": "VWAP", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 85:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    d = df.tail(VENTANA).copy()
    vol = d["volume"] if d["volume"].tail(85).sum() > 0 else pd.Series(1.0, index=d.index)
    tp_ = (d["high"] + d["low"] + d["close"]) / 3
    dia = d.index.floor("1D")
    vwap = (tp_ * vol).groupby(dia).cumsum() / vol.groupby(dia).cumsum()
    up, dn = d["high"].diff(), d["low"].shift() - d["low"]
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=d.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=d.index)
    tr = pd.concat([d["high"] - d["low"], (d["high"] - d["close"].shift()).abs(),
                    (d["low"] - d["close"].shift()).abs()], axis=1).max(axis=1)
    a_ = tr.ewm(span=14, adjust=False).mean().replace(0, np.nan)
    pdi = 100 * pdm.ewm(span=14, adjust=False).mean() / a_
    mdi = 100 * mdm.ewm(span=14, adjust=False).mean() / a_
    adx_v = float((100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)).ewm(span=14, adjust=False).mean().iloc[-1])
    umbral = ADX_VWAP[tipo]
    if not adx_v > umbral:
        diag["Estado"] = f"ADX {adx_v:.0f} (mínimo {umbral:.0f})"
        return diag, None
    w = d.tail(85)
    o, h, l, c = (w[x].to_numpy() for x in ("open", "high", "low", "close"))
    v = vol.tail(85).to_numpy()
    rngo = np.where(h - l == 0, np.nan, h - l)
    cvd = np.nancumsum(v * np.nan_to_num((c - o) / rngo))
    ef = w["close"].ewm(span=9, adjust=False).mean().iloc[-1]
    es = w["close"].ewm(span=21, adjust=False).mean().iloc[-1]
    px, vw = float(c[-1]), float(vwap.iloc[-1])
    rangos = h[-21:-1] - l[-21:-1]
    atr_ref = float(rangos.mean()) if rangos.mean() > 0 else max(h[-1] - l[-1], px * 0.0025)
    # freno de exhaustacion
    if (h[-1] - l[-1]) > rangos.max() * 1.15 and abs(c[-2] - c[-10]) > rangos.mean() * 3:
        diag["Estado"] = "Freno de exhaustación: esperar retroceso"
        return diag, None
    vol_ma = float(v[-20:].mean())
    desbalance = vol_ma > 0 and v[-1] > vol_ma * 1.35
    fvg = None
    for k in (len(c) - 1, len(c) - 2):
        if l[k] > h[k - 2]:
            fvg = "up"
            break
        if h[k] < l[k - 2]:
            fvg = "dn"
            break
    rmax, rmin = h[-20:].max(), l[-20:].min()
    amp = max(rmax - rmin, 1e-12)
    ob_up = c[-2] < o[-2] and c[-1] > o[-1] and px > h[-2]
    ob_dn = c[-2] > o[-2] and c[-1] < o[-1] and px < l[-2]
    sw_lo, sw_hi = float(l[-7:-1].min()), float(h[-7:-1].max())
    bias, motivos = 0, []
    m_l = [("VWAP/EMA alcista", px >= vw and ef >= es), ("CVD/volumen comprador", cvd[-1] > cvd[-2] or desbalance),
           ("OB/FVG/descuento", ob_up or fvg == "up" or (rmax - px) / amp * 100 >= 35)]
    m_s = [("VWAP/EMA bajista", px <= vw and ef <= es), ("CVD/volumen vendedor", cvd[-1] < cvd[-2] or desbalance),
           ("OB/FVG/premium", ob_dn or fvg == "dn" or (px - rmin) / amp * 100 >= 35)]
    if sum(x for _, x in m_l) >= 2 and px >= vw:
        bias, motivos = 1, [n for n, x in m_l if x]
        riesgo = max(px - (min(sw_lo, l[-1]) - atr_ref * 0.6), atr_ref * 0.9)
    elif sum(x for _, x in m_s) >= 2 and px <= vw:
        bias, motivos = -1, [n for n, x in m_s if x]
        riesgo = max((max(sw_hi, h[-1]) + atr_ref * 0.6) - px, atr_ref * 0.9)
    if bias == 0:
        diag["Estado"] = "Sin confluencia 2/3"
        return diag, None
    diag["Dir"], diag["Score"] = ("LONG" if bias == 1 else "SHORT"), len(motivos)
    sl = px - bias * riesgo
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, riesgo, px)
    diag["Estado"] = "🚨 SEÑAL"
    return diag, {"estrategia": "Confluencia VWAP (Quant Terminal)", "activo": nombre, "tipo": tipo,
                  "dir": diag["Dir"], "bias": bias, "entrada": px, "sl": sl, "tp1": px + bias * 2.5 * riesgo,
                  "tp2": None, "tp_r": 2.5, "r1": 2.5, "riesgo_usd": riesgo_usd, "tamano": tam,
                  "tamano_txt": tam_txt, "score": len(motivos), "score_max": 3,
                  "confluencias": f"ADX {adx_v:.0f} · " + " · ".join(motivos),
                  "kz": killzone_actual(ahora) or "-", "vela": d.index[-1],
                  "id": f"VWAP|{nombre}|{diag['Dir']}|{d.index[-1]}"}


# ================================================================= ESTRATEGIA 10: NOISE AREA (Zarattini, Aziz y Barbon)
def _sigma_ruido(d1, t0, horas, dias=14):
    """Movimiento medio absoluto desde la apertura, por hora de sesion, de los 14 dias previos (velas 1H)."""
    base0 = t0.floor("1h")
    movs = {k: [] for k in range(1, horas + 1)}
    usados = 0
    for n in range(1, 40):
        if usados >= dias:
            break
        b = base0 - pd.Timedelta(days=n)
        if b not in d1.index:
            continue
        o_d = float(d1.at[b, "open"])
        usados += 1
        for k in range(1, horas + 1):
            t = b + pd.Timedelta(hours=k - 1)
            if t in d1.index:
                movs[k].append(abs(float(d1.at[t, "close"]) / o_d - 1))
    if usados < 5:
        return None
    return {k: (float(np.mean(v)) if v else np.nan) for k, v in movs.items()}


def _inicio_sesion(nombre, cierre):
    ses = SESION_ORB.get(nombre)
    if ses is None:
        return None
    zona, hh, mm, dur = ses
    loc = cierre.tz_convert(ZoneInfo(zona))
    t0 = loc.normalize() + pd.Timedelta(hours=hh, minutes=mm)
    if loc.weekday() >= 5 or not (t0 < loc <= t0 + pd.Timedelta(hours=dur)):
        return None
    return t0.tz_convert("UTC"), dur


def evaluar_ruido(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Intraday momentum 'Noise Area' (Zarattini, Aziz y Barbon 2024, "Beat the Market"):
      - Zona de ruido: apertura (o cierre previo) +/- movimiento medio de los ultimos 14 dias a esa hora.
      - Cada 30 minutos: si el precio cierra FUERA de la zona y del lado correcto del VWAP -> entra a favor.
      - Stop dinamico: el mayor entre el limite de la zona y el VWAP (LONG); sale si una vela de 30 min
        cierra al otro lado. Cierre obligatorio al final de la sesion.
    Sesiones: Londres (EUR, GBP), Tokio (JPY), Wall Street 9:30 (Oro, BTC).
    """
    diag = {"Estrategia": "Ruido", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or d1 is None or len(df) < 30:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    tf_min = max(int(df.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
    cierre = df.index[-1] + pd.Timedelta(minutes=tf_min)
    ini = _inicio_sesion(nombre, cierre)
    if ini is None:
        diag["Estado"] = "Fuera de sesión"
        return diag, None
    t0, dur = ini
    m = int((cierre - t0).total_seconds() // 60)
    if m < 30 or m % 30 or m >= dur * 60:
        diag["Estado"] = "Esperando control de cada 30 min"
        return diag, None
    ses, prev = df[df.index >= t0], df[df.index < t0]
    if ses.empty or prev.empty or ses.index[0] != t0:
        diag["Estado"] = "Sin apertura de sesión en los datos"
        return diag, None
    sig = _sigma_ruido(d1, t0, int(np.ceil(dur)))
    k = int(np.ceil(m / 60))
    if sig is None or not np.isfinite(sig.get(k, np.nan)):
        diag["Estado"] = "Sin 14 días de historial"
        return diag, None
    o_d, c_prev = float(ses["open"].iloc[0]), float(prev["close"].iloc[-1])
    hi_b, lo_b = max(o_d, c_prev), min(o_d, c_prev)
    ub, lb = hi_b * (1 + sig[k]), lo_b * (1 - sig[k])
    vol = ses["volume"] if ses["volume"].sum() > 0 else pd.Series(1.0, index=ses.index)
    vwap = float(((ses["high"] + ses["low"] + ses["close"]) / 3 * vol).sum() / vol.sum())
    px = float(ses["close"].iloc[-1])
    diag["_niveles"] = {"Ruido sup": ub, "Ruido inf": lb, "VWAP": vwap}
    if px > ub and px > vwap:
        bias, trail = 1, max(ub, vwap)
    elif px < lb and px < vwap:
        bias, trail = -1, min(lb, vwap)
    else:
        diag["Estado"] = "Precio dentro de la zona de ruido"
        return diag, None
    # stop de emergencia a un 'ancho de ruido'; la salida normal es el stop dinamico cada 30 min
    sl = px - bias * max(sig[k] * hi_b, abs(px - trail))
    if abs(px - sl) <= 0:
        diag["Estado"] = "SL invalido"
        return diag, None
    diag["Dir"] = "LONG" if bias == 1 else "SHORT"
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, abs(px - sl), px)
    fin = (t0 + pd.Timedelta(hours=dur)).tz_convert(NY)
    diag["Estado"] = "🚨 SEÑAL"
    return diag, {"estrategia": "Noise Area (Zarattini/Aziz)", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": px, "sl": sl, "tp1": None, "tp2": None, "orden": "ruido",
                  "t0": t0, "dur": dur, "sig": sig, "base": hi_b if bias == 1 else lo_b,
                  "salida_txt": (f"Stop dinámico: {'el mayor' if bias == 1 else 'el menor'} entre el límite de "
                                 f"ruido y el VWAP (hoy {fmt(trail)}). Revisa cada 30 min: sal si una vela cierra al "
                                 f"otro lado.\nSL de emergencia: {fmt(sl)}. Cierre obligatorio a las {fin:%H:%M} NY."),
                  "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"fuera de la zona de ruido ({fmt(lb)} - {fmt(ub)}) · VWAP {fmt(vwap)}",
                  "kz": killzone_actual(ahora) or "-", "vela": df.index[-1],
                  "id": f"RUIDO|{nombre}|{diag['Dir']}|{t0:%Y-%m-%d}"}


def simular_ruido(df, k, s, paso):
    """Entra a la apertura de la vela k. Stop inicial fijo intravela; cada 30 min sale si el cierre cruza
    el stop dinamico max(limite de ruido, VWAP); sale al final de la sesion."""
    d, sl, t0 = s["bias"], s["sl"], s["t0"]
    o, h, l, c = (df[x].to_numpy() for x in ("open", "high", "low", "close"))
    v = df["volume"].to_numpy() if df["volume"].sum() > 0 else np.ones(len(df))
    if k >= len(c):
        return None
    e = o[k]
    riesgo = (e - sl) * d
    if riesgo <= 0:
        return None
    i0 = int(df.index.searchsorted(t0))
    tp_ = (h + l + c) / 3
    pv, vv = np.cumsum(tp_ * v), np.cumsum(v)
    fin_t = t0 + pd.Timedelta(hours=s["dur"])
    b = k
    for b in range(k, len(c)):
        cierre = df.index[b] + paso
        if (d == 1 and l[b] <= sl) or (d == -1 and h[b] >= sl):
            return (sl - e) * d / riesgo, b, "SL", e
        if cierre >= fin_t:
            return (c[b] - e) * d / riesgo, b, "Fin sesión", e
        m = int((cierre - t0).total_seconds() // 60)
        if m % 30 == 0:
            vw = (pv[b] - (pv[i0 - 1] if i0 > 0 else 0)) / (vv[b] - (vv[i0 - 1] if i0 > 0 else 0))
            sg = s["sig"].get(int(np.ceil(m / 60)), np.nan)
            lim = s["base"] * (1 + d * sg) if np.isfinite(sg) else vw
            trail = max(lim, vw) if d == 1 else min(lim, vw)
            if (c[b] - trail) * d < 0:
                return (c[b] - e) * d / riesgo, b, "Stop dinámico", e
    return (c[b] - e) * d / riesgo, b, "Tiempo", e


# ================================================================= ESTRATEGIAS 11-12: ESTACIONALIDAD HORARIA
def _por_hora(nombre, tipo, df, d1, p, ahora, clave, titulo, zona, h_ent, h_sal, dir_, fuente):
    """Compra (o vende) al cierre de la vela que termina a h_ent (hora 'zona') y cierra a h_sal.
    Stop de emergencia: 1,5 ATR de 1H."""
    diag = {"Estrategia": clave, "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or d1 is None or len(d1) < 20 or len(df) < 30:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    tf_min = max(int(df.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
    cierre = (df.index[-1] + pd.Timedelta(minutes=tf_min)).tz_convert(ZoneInfo(zona))
    if (cierre.hour, cierre.minute) != (h_ent, 0) or (tipo != "cripto" and cierre.weekday() == 4 and h_sal < h_ent):
        diag["Estado"] = f"Esperando las {h_ent:02d}:00 ({zona.split('/')[-1]})"
        return diag, None
    px = float(df["close"].iloc[-1])
    sl = px - dir_ * 1.5 * float(atr(d1).iloc[-1])
    horas = (h_sal - h_ent) % 24
    salida = (cierre + pd.Timedelta(hours=horas)).tz_convert(NY)
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, abs(px - sl), px)
    diag["Dir"], diag["Estado"] = ("LONG" if dir_ == 1 else "SHORT"), "🚨 SEÑAL"
    return diag, {"estrategia": titulo, "activo": nombre, "tipo": tipo, "dir": diag["Dir"], "bias": dir_,
                  "entrada": px, "sl": sl, "tp1": None, "tp2": None, "tp_r": 50,
                  "max_barras": max(int(horas * 60 / tf_min), 1),
                  "salida_txt": f"Salida: a las {salida:%H:%M} NY ({h_sal:02d}:00 {zona.split('/')[-1]}), gane o pierda.",
                  "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": fuente, "kz": killzone_actual(ahora) or "-", "vela": df.index[-1],
                  "id": f"{clave}|{nombre}|{cierre:%Y-%m-%d}"}


def evaluar_hora_btc(nombre, tipo, df, d1, p, ahora, dd=None):
    """Estacionalidad de Bitcoin (Quantpedia, 'The Seasonality of Bitcoin'): compra a las 21:00 UTC y vende
    a las 23:00 UTC, las dos horas con mayor rendimiento medio (mercados tradicionales cerrados)."""
    if tipo != "cripto":
        return {"Estrategia": "HoraBTC", "Activo": nombre, "Estado": "Solo cripto"}, None
    return _por_hora(nombre, tipo, df, d1, p, ahora, "HoraBTC", "BTC 21-23 UTC (Quantpedia)", "UTC",
                     21, 23, 1, "estacionalidad horaria 21-23 UTC")


def evaluar_noche_oro(nombre, tipo, df, d1, p, ahora, dd=None):
    """Efecto noche del oro (Blose, Gondhalekar y Kort 2018, Journal of Economics and Finance): el rendimiento
    del oro es positivo de noche y negativo de dia. Compra a las 19:00 NY (reapertura de Globex) y cierra a
    las 08:00 NY, antes de la apertura de COMEX. No abre el viernes (fin de semana)."""
    if tipo != "oro":
        return {"Estrategia": "NocheOro", "Activo": nombre, "Estado": "Solo oro"}, None
    return _por_hora(nombre, tipo, df, d1, p, ahora, "NocheOro", "Oro de noche (Blose et al.)",
                     "America/New_York", 19, 8, 1, "efecto noche del oro")


# ================================================================= ESTRATEGIA 13: ORB + RETEST (sesion de Nueva York)
APERTURA_RETEST = {"DAX 40": ("Europe/Berlin", 9, 0), "FTSE 100": ("Europe/London", 8, 0),
                   "NIKKEI 225": ("Asia/Tokyo", 9, 0), "EURO STOXX 50": ("Europe/Berlin", 9, 0),
                   "CAC 40": ("Europe/Berlin", 9, 0), "WTI (Petróleo)": ("America/New_York", 9, 0),
                   "BRENT (Petróleo)": ("America/New_York", 9, 0)}      # el resto: Wall Street 9:30 NY


def evaluar_orb_retest(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Opening Range Breakout + Retest:
      Rango  : maximo y minimo de los primeros 30 min tras la apertura (9:30-10:00 NY; DAX 9:00-9:30 Frankfurt).
      Ruptura: una vela CIERRA fuera del rango. No se entra en la ruptura.
      Retest : el precio vuelve a tocar el nivel roto y cierra a favor (vela de rechazo) -> entrada.
               Si antes una vela cierra de nuevo dentro del rango, el setup se anula.
      Stop   : detras del ultimo minimo/maximo desde la ruptura. TP: 2R. Ventana: hasta 2,5 h tras la apertura.
    """
    diag = {"Estrategia": "ORBRetest", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 30:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    zona, hh, mm = APERTURA_RETEST.get(nombre, ("America/New_York", 9, 30))
    tf_min = max(int(df.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
    cierre = (df.index[-1] + pd.Timedelta(minutes=tf_min)).tz_convert(ZoneInfo(zona))
    t0 = cierre.normalize() + pd.Timedelta(hours=hh, minutes=mm)
    t_r, t_fin = t0 + pd.Timedelta(minutes=30), t0 + pd.Timedelta(hours=2.5)
    if cierre.weekday() >= 5 or not (t_r < cierre <= t_fin):
        diag["Estado"] = "Fuera de la ventana de apertura"
        return diag, None
    t0u, tru = t0.tz_convert("UTC"), t_r.tz_convert("UTC")
    rango = df[(df.index >= t0u) & (df.index < tru)]
    if len(rango) < max(30 // tf_min, 1):
        diag["Estado"] = "Sin rango de apertura completo"
        return diag, None
    rh, rl = float(rango["high"].max()), float(rango["low"].min())
    diag["_niveles"] = {"Rango H": rh, "Rango L": rl}
    post = df[df.index >= tru]
    c, o, h, l = (post[x].to_numpy() for x in ("close", "open", "high", "low"))
    for d_, nivel in ((1, rh), (-1, rl)):
        fuera = np.where((c > nivel) if d_ == 1 else (c < nivel))[0]
        if len(fuera) == 0 or fuera[0] >= len(c) - 1:
            continue
        b0 = int(fuera[0])                                    # vela de ruptura
        tras = slice(b0 + 1, len(c))
        dentro = (c[tras] < nivel) if d_ == 1 else (c[tras] > nivel)
        toca = (l[tras] <= nivel) if d_ == 1 else (h[tras] >= nivel)
        rechazo = toca & ~dentro & ((c[tras] > o[tras]) if d_ == 1 else (c[tras] < o[tras]))
        if dentro.any() and (not rechazo.any() or dentro.argmax() < rechazo.argmax()):
            continue                                          # volvio al rango antes del retest: anulado
        if not rechazo.any() or rechazo.argmax() != len(rechazo) - 1:
            continue                                          # el retest valido debe ser la ultima vela
        px = float(c[-1])
        ext = float(l[b0:].min()) if d_ == 1 else float(h[b0:].max())
        buf = 0.1 * float(atr(df.tail(100)).iloc[-1])
        sl = ext - d_ * buf
        if (px - sl) * d_ <= 0:
            continue
        r = abs(px - sl)
        riesgo_usd = p["banco"] * p["riesgo"] / 100
        tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, px)
        diag["Dir"], diag["Estado"] = ("LONG" if d_ == 1 else "SHORT"), "🚨 SEÑAL"
        return diag, {"estrategia": "ORB + Retest", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                      "bias": d_, "entrada": px, "sl": sl, "tp1": px + d_ * 2 * r, "tp2": None, "tp_r": 2, "r1": 2,
                      "max_barras": int(6 * 60 / tf_min), "riesgo_usd": riesgo_usd, "tamano": tam,
                      "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                      "confluencias": f"rompió y re-testeó el {'máximo' if d_ == 1 else 'mínimo'} del rango "
                                      f"de apertura ({fmt(rl)} - {fmt(rh)})",
                      "kz": killzone_actual(ahora) or "-", "vela": df.index[-1],
                      "id": f"ORBR|{nombre}|{t0:%Y-%m-%d}"}
    diag["Estado"] = "Esperando ruptura + retest"
    return diag, None


# ================================================================= ESTRATEGIA 14: BARRIDO DEL RANGO ASIATICO
def _sweep_long(df, lo, hi, ini_idx, ref=5):
    """LONG: alguna vela desde la apertura de Londres perforo el minimo de Asia; la ultima vela cerrada vuelve
    DENTRO del rango y rompe el maximo de las 'ref' velas previas al extremo del barrido (MSS). Primera vez."""
    l, c, h = df["low"].to_numpy(), df["close"].to_numpy(), df["high"].to_numpy()
    n = len(c)
    seg = l[ini_idx:]
    if len(seg) < 2 or seg[:-1].min() >= lo:
        return None
    j = ini_idx + int(np.argmin(l[ini_idx:n - 1]))          # extremo del barrido
    if j < ref or l[j] >= lo:
        return None
    mss = float(h[j - ref:j].max())
    if not (c[-1] > mss and lo < c[-1] < hi):
        return None
    previos = c[j + 1:n - 1]
    if ((previos > mss) & (previos > lo)).any():            # ya habia confirmado antes
        return None
    return {"extremo": float(l[j]), "mss": mss}


def evaluar_asia_sweep(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Liquidity Sweep del rango asiatico en la apertura de Londres:
      Rango Asia: 00:00-07:00 UTC (19:00-02:00 hora Colombia).
      Ventana   : 07:00-10:30 UTC (2:00-5:30 hora Colombia).
      Setup     : falsa ruptura (mecha fuera del rango), el precio vuelve a entrar y hace un quiebre de
                  estructura interno (MSS) -> entrada en contra del barrido.
      Stop      : detras del extremo del barrido. TP: el lado opuesto del rango asiatico (minimo 1R).
    """
    diag = {"Estrategia": "AsiaSweep", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 40:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    tf_min = max(int(df.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
    cierre = df.index[-1] + pd.Timedelta(minutes=tf_min)
    hoy = cierre.normalize()
    t_ld, t_fin = hoy + pd.Timedelta(hours=7), hoy + pd.Timedelta(hours=10, minutes=30)
    if cierre.weekday() >= 5 or not (t_ld < cierre <= t_fin):
        diag["Estado"] = "Fuera de la ventana de Londres"
        return diag, None
    asia = df[(df.index >= hoy) & (df.index < t_ld)]
    if len(asia) < 7 * 60 // tf_min // 2:
        diag["Estado"] = "Sin rango asiático"
        return diag, None
    hi, lo = float(asia["high"].max()), float(asia["low"].min())
    diag["_niveles"] = {"Asia H": hi, "Asia L": lo}
    d = df[df.index >= hoy - pd.Timedelta(hours=2)]
    ini = int(d.index.searchsorted(t_ld))
    s = _sweep_long(d, lo, hi, ini)
    bias = 1
    if s is None:
        s = _sweep_long(_flip(d), -hi, -lo, ini)
        if s is not None:
            s, bias = {"extremo": -s["extremo"], "mss": -s["mss"]}, -1
    if s is None:
        diag["Estado"] = "Esperando barrido de Asia + quiebre de estructura"
        return diag, None
    px = float(d["close"].iloc[-1])
    buf = 0.1 * float(atr(df.tail(100)).iloc[-1])
    sl = s["extremo"] - bias * buf
    tp = hi if bias == 1 else lo
    r = abs(px - sl)
    if r <= 0 or (tp - px) * bias < r:
        diag["Estado"] = "Barrido válido pero objetivo < 1R"
        return diag, None
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, px)
    diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
    return diag, {"estrategia": "Barrido de Asia (Londres)", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": px, "sl": sl, "tp1": tp, "tp2": None, "tp_r": (tp - px) * bias / r,
                  "r1": round((tp - px) * bias / r, 1), "max_barras": int(8 * 60 / tf_min),
                  "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"barrió el {'mínimo' if bias == 1 else 'máximo'} de Asia y volvió al rango",
                  "kz": killzone_actual(ahora) or "-", "vela": df.index[-1],
                  "id": f"ASIA|{nombre}|{hoy:%Y-%m-%d}"}


# ================================================================= ESTRATEGIA 15: EMA 9/21 + VWAP (retroceso)
def evaluar_ema_vwap(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Tendencia con VWAP + EMA 9/21:
      Contexto: precio sobre el VWAP del dia -> solo compras; debajo -> solo ventas.
      Setup   : retroceso que toca la EMA 21 o el VWAP en las ultimas 3 velas.
      Gatillo : la EMA 9 vuelve a apuntar a favor (giro) con EMA9 del lado correcto de la EMA21.
      Volumen : si hay volumen, la vela gatillo supera la media de 20 velas.
      Stop    : extremo del retroceso (5 velas) -/+ 0,1 ATR. TP: 2R.
    """
    diag = {"Estrategia": "EMAVWAP", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 60:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    d = df.tail(VENTANA)
    dia = d.index.floor("1D")
    hoy = d[dia == dia[-1]]
    if len(hoy) < 6:
        diag["Estado"] = "Inicio del día: VWAP sin datos"
        return diag, None
    vol = hoy["volume"] if hoy["volume"].sum() > 0 else pd.Series(1.0, index=hoy.index)
    vwap = ((hoy["high"] + hoy["low"] + hoy["close"]) / 3 * vol).cumsum() / vol.cumsum()
    e9, e21 = d["close"].ewm(span=9, adjust=False).mean(), d["close"].ewm(span=21, adjust=False).mean()
    px, vw = float(d["close"].iloc[-1]), float(vwap.iloc[-1])
    bias = 1 if px > vw else -1
    giro = (e9.iloc[-1] - e9.iloc[-2]) * bias > 0 and (e9.iloc[-2] - e9.iloc[-3]) * bias <= 0
    lado = (e9.iloc[-1] - e21.iloc[-1]) * bias > 0
    l3, h3 = d["low"].iloc[-3:], d["high"].iloc[-3:]
    vw3 = vwap.reindex(d.index[-3:]).ffill().fillna(vw)
    toca = ((l3 <= e21.iloc[-3:]) | (l3 <= vw3)).any() if bias == 1 else ((h3 >= e21.iloc[-3:]) | (h3 >= vw3)).any()
    v = d["volume"]
    vol_ok = True if v.tail(20).sum() == 0 else float(v.iloc[-1]) > float(v.tail(20).mean())
    if not (giro and lado and toca and vol_ok):
        diag["Estado"] = "Esperando retroceso + giro de EMA 9"
        return diag, None
    buf = 0.1 * float(atr(d).iloc[-1])
    sl = float(d["low"].tail(5).min()) - buf if bias == 1 else float(d["high"].tail(5).max()) + buf
    r = abs(px - sl)
    if (px - sl) * bias <= 0:
        diag["Estado"] = "SL invalido"
        return diag, None
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, px)
    diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
    return diag, {"estrategia": "EMA 9/21 + VWAP", "activo": nombre, "tipo": tipo, "dir": diag["Dir"], "bias": bias,
                  "entrada": px, "sl": sl, "tp1": px + bias * 2 * r, "tp2": None, "tp_r": 2, "r1": 2,
                  "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"{'sobre' if bias == 1 else 'bajo'} VWAP {fmt(vw)} · retroceso a EMA21/VWAP · giro EMA9",
                  "kz": killzone_actual(ahora) or "-", "vela": d.index[-1],
                  "id": f"EMAVWAP|{nombre}|{diag['Dir']}|{d.index[-1]}"}


# ================================================================= ESTRATEGIAS 16-19: HYENUK CHU ("Hazlo simple")
def _apertura_ny(df, ahora):
    """(cierre de la ultima vela en NY, apertura 9:30 NY de ese dia, minutos de la vela)."""
    tf_min = max(int(df.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
    cierre = (df.index[-1] + pd.Timedelta(minutes=tf_min)).tz_convert(NY)
    return cierre, cierre.normalize() + pd.Timedelta(hours=9, minutes=30), tf_min


def evaluar_orb15(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    ORB de 15 minutos (Hyenuk Chu): rango de los primeros 15 min tras la apertura de NY (9:30-9:45).
    Entrada en la PRIMERA vela que cierra fuera del rango (con volumen superior a su media, si hay volumen),
    stop en el lado opuesto del rango, objetivo 2R. Ventana: hasta las 12:00 NY.
    """
    diag = {"Estrategia": "ORB15", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 30:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    cierre, t0, tf_min = _apertura_ny(df, ahora)
    t_r, t_fin = t0 + pd.Timedelta(minutes=15), t0 + pd.Timedelta(hours=2.5)
    if cierre.weekday() >= 5 or not (t_r < cierre <= t_fin) or tf_min > 15:
        diag["Estado"] = "Fuera de la ventana 9:45-12:00 NY"
        return diag, None
    rango = df[(df.index >= t0.tz_convert("UTC")) & (df.index < t_r.tz_convert("UTC"))]
    if len(rango) < 15 // tf_min:
        diag["Estado"] = "Sin rango de 15 min"
        return diag, None
    rh, rl = float(rango["high"].max()), float(rango["low"].min())
    post = df[df.index >= t_r.tz_convert("UTC")]
    c = post["close"].to_numpy()
    fuera = (c > rh) | (c < rl)
    if not fuera.any() or fuera.argmax() != len(c) - 1:
        diag["Estado"] = "Esperando ruptura" if not fuera.any() else "Ruptura de hoy ya avisada"
        return diag, None
    v = df["volume"]
    if v.tail(20).sum() > 0 and not float(v.iloc[-1]) > float(v.tail(20).mean()):
        diag["Estado"] = "Ruptura sin volumen: descartada"
        return diag, None
    px = float(c[-1])
    bias = 1 if px > rh else -1
    sl = rl if bias == 1 else rh
    r = abs(px - sl)
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, px)
    diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
    return diag, {"estrategia": "ORB 15 min (Hyenuk Chu)", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": px, "sl": sl, "tp1": px + bias * 2 * r, "tp2": None, "tp_r": 2, "r1": 2,
                  "max_barras": int(6.5 * 60 / tf_min), "riesgo_usd": riesgo_usd, "tamano": tam,
                  "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"rompió el rango 9:30-9:45 ({fmt(rl)} - {fmt(rh)})",
                  "kz": killzone_actual(ahora) or "-", "vela": df.index[-1], "id": f"ORB15|{nombre}|{t0:%Y-%m-%d}"}


def evaluar_max_hist(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Rompimiento de maximos (Hyenuk Chu): activo en tendencia alcista diaria (cierre > SMA20 diaria y SMA20
    subiendo) que rompe el MAXIMO de todo el historial diario disponible (hasta 1 ano). Gatillo: la primera
    vela intradia que cierra por encima. Solo compras. Stop 0,5 ATR diario, objetivo 2R, hasta 3 dias.
    """
    diag = {"Estrategia": "MaxHist", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or dd is None or len(dd) < 60 or len(df) < 3:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos diarios"
        return diag, None
    dd = dd.tail(250)
    techo = float(dd["high"].max())
    sma = dd["close"].rolling(20).mean()
    if not (dd["close"].iloc[-1] > sma.iloc[-1] > sma.iloc[-6]):
        diag["Estado"] = "Sin tendencia alcista diaria"
        return diag, None
    c_ant, c_act = float(df["close"].iloc[-2]), float(df["close"].iloc[-1])
    if not (c_act > techo >= c_ant):
        diag["Estado"] = f"Bajo el máximo de {len(dd)} días ({fmt(techo)})"
        return diag, None
    tf_min = max(int(df.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
    r = 0.5 * float(atr(dd).iloc[-1])
    sl = c_act - r
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, c_act)
    diag["Dir"], diag["Estado"] = "LONG", "🚨 SEÑAL"
    return diag, {"estrategia": "Máximos históricos (Hyenuk Chu)", "activo": nombre, "tipo": tipo, "dir": "LONG",
                  "bias": 1, "entrada": c_act, "sl": sl, "tp1": c_act + 2 * r, "tp2": None, "tp_r": 2, "r1": 2,
                  "max_barras": int(3 * 24 * 60 / tf_min), "riesgo_usd": riesgo_usd, "tamano": tam,
                  "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"rompió el máximo de {len(dd)} días ({fmt(techo)}) en tendencia alcista",
                  "kz": killzone_actual(ahora) or "-", "vela": df.index[-1],
                  "id": f"MAXH|{nombre}|{dd.index[-1]:%Y-%m-%d}"}


def evaluar_medias(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Rebote en medias moviles (Hyenuk Chu): tendencia por la SMA 200; retroceso a la EMA 8 (en 5m) o a la
    SMA 20 (en 15m) y vela de confirmacion (martillo / estrella fugaz o envolvente) a favor de la tendencia.
    Stop tras la vela de confirmacion, objetivo 2R.
    """
    diag = {"Estrategia": "Medias", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 210:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    d = df.tail(VENTANA)
    tf_min = max(int(d.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
    c = d["close"]
    ma = c.ewm(span=8, adjust=False).mean() if tf_min <= 5 else c.rolling(20).mean()
    nombre_ma = "EMA 8" if tf_min <= 5 else "SMA 20"
    s200 = c.rolling(200).mean()
    o1, h1, l1, c1 = (float(d[x].iloc[-1]) for x in ("open", "high", "low", "close"))
    o0, c0 = float(d["open"].iloc[-2]), float(d["close"].iloc[-2])
    m, s = float(ma.iloc[-1]), float(s200.iloc[-1])
    cuerpo, rango = abs(c1 - o1), h1 - l1
    if rango <= 0:
        diag["Estado"] = "Vela sin rango"
        return diag, None
    if c1 > s and m > s:
        bias = 1
        toca = l1 <= m <= h1
        martillo = (min(o1, c1) - l1) >= 2 * cuerpo and c1 >= l1 + 0.66 * rango
        envolvente = c1 > o1 and c0 < o0 and c1 >= o0 and o1 <= c0
    elif c1 < s and m < s:
        bias = -1
        toca = l1 <= m <= h1
        martillo = (h1 - max(o1, c1)) >= 2 * cuerpo and c1 <= h1 - 0.66 * rango
        envolvente = c1 < o1 and c0 > o0 and c1 <= o0 and o1 >= c0
    else:
        diag["Estado"] = "Sin tendencia clara vs SMA 200"
        return diag, None
    diag["Dir"] = "LONG" if bias == 1 else "SHORT"
    if not (toca and (martillo or envolvente)):
        diag["Estado"] = f"Esperando retroceso a la {nombre_ma} + vela de confirmación"
        return diag, None
    buf = 0.1 * float(atr(d).iloc[-1])
    sl = l1 - buf if bias == 1 else h1 + buf
    r = abs(c1 - sl)
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, c1)
    diag["Estado"] = "🚨 SEÑAL"
    return diag, {"estrategia": "Rebote en medias (Hyenuk Chu)", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": c1, "sl": sl, "tp1": c1 + bias * 2 * r, "tp2": None, "tp_r": 2, "r1": 2,
                  "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"rebote en {nombre_ma} · {'martillo' if martillo else 'envolvente'} · "
                                  f"{'sobre' if bias == 1 else 'bajo'} SMA 200",
                  "kz": killzone_actual(ahora) or "-", "vela": d.index[-1],
                  "id": f"MEDIAS|{nombre}|{diag['Dir']}|{d.index[-1]}"}


def evaluar_gap(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Operativa de gaps (Hyenuk Chu) en la apertura de NY: gap = apertura 9:30 vs cierre de las 16:00 del dia
    anterior (minimo 0,3%). Se observan los primeros 15 minutos:
      - si van EN CONTRA del gap -> se apuesta al cierre del gap (objetivo: el cierre anterior, minimo 1R);
      - si van A FAVOR -> continuacion, objetivo 2R.
    Stop en el extremo opuesto de esos 15 minutos.
    """
    diag = {"Estrategia": "Gap", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 30:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    cierre, t0, tf_min = _apertura_ny(df, ahora)
    t_r = t0 + pd.Timedelta(minutes=15)
    if cierre.weekday() >= 5 or cierre != t_r or tf_min > 15:
        diag["Estado"] = "Esperando las 9:45 NY"
        return diag, None
    t16 = t0.normalize() - pd.Timedelta(days=1) + pd.Timedelta(hours=16)
    for _ in range(3):                                   # lunes -> viernes
        if t16.weekday() < 5:
            break
        t16 -= pd.Timedelta(days=1)
    prev = df[df.index < t16.tz_convert("UTC")]
    r15 = df[(df.index >= t0.tz_convert("UTC")) & (df.index < t_r.tz_convert("UTC"))]
    if prev.empty or len(r15) < 15 // tf_min or prev.index[-1] < (t16 - pd.Timedelta(hours=1)).tz_convert("UTC"):
        diag["Estado"] = "Sin cierre del día anterior"
        return diag, None
    c_ant, ap = float(prev["close"].iloc[-1]), float(r15["open"].iloc[0])
    gap = ap / c_ant - 1
    if abs(gap) < 0.003:
        diag["Estado"] = f"Sin gap ({100 * gap:.2f}%)"
        return diag, None
    c15, h15, l15 = float(r15["close"].iloc[-1]), float(r15["high"].max()), float(r15["low"].min())
    a_favor = (c15 - ap) * np.sign(gap) > 0
    if a_favor:
        bias = int(np.sign(gap))
        sl = l15 if bias == 1 else h15
        r = abs(c15 - sl)
        tp, tipo_op = c15 + bias * 2 * r, "continuación"
    else:
        bias = -int(np.sign(gap))
        sl = h15 if bias == -1 else l15
        r = abs(c15 - sl)
        tp, tipo_op = c_ant, "cierre del gap"
    if r <= 0 or (tp - c15) * bias < r:
        diag["Estado"] = f"Gap {100 * gap:+.2f}%: objetivo < 1R"
        return diag, None
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, c15)
    diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
    return diag, {"estrategia": "Gap de apertura (Hyenuk Chu)", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": c15, "sl": sl, "tp1": tp, "tp2": None, "tp_r": (tp - c15) * bias / r,
                  "r1": round((tp - c15) * bias / r, 1), "max_barras": int(6 * 60 / tf_min),
                  "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"gap {100 * gap:+.2f}% · {tipo_op}", "kz": killzone_actual(ahora) or "-",
                  "vela": df.index[-1], "id": f"GAP|{nombre}|{t0:%Y-%m-%d}"}


# ================================================================= ESTRATEGIAS 20-22: DR. INVERSOR
def _tf_min(df):
    return max(int(df.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)


def _bloqueado(d1, px, tp, bias):
    """True si hay una resistencia (LONG) / soporte (SHORT) de las ultimas 24 velas 1H entre la entrada y el TP."""
    if d1 is None or len(d1) < 24:
        return False
    w = d1.tail(24)
    if bias == 1:
        nivel = w["high"][w["high"] > px]
        return bool(len(nivel)) and float(nivel.min()) < tp
    nivel = w["low"][w["low"] < px]
    return bool(len(nivel)) and float(nivel.max()) > tp


def _senal_di(nombre, tipo, p, ahora, d, clave, titulo, bias, px, sl, conf, ident):
    r = abs(px - sl)
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, px)
    return {"estrategia": titulo, "activo": nombre, "tipo": tipo, "dir": "LONG" if bias == 1 else "SHORT",
            "bias": bias, "entrada": px, "sl": sl, "tp1": px + bias * 2 * r, "tp2": None, "tp_r": 2, "r1": 2,
            "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
            "confluencias": conf, "kz": killzone_actual(ahora) or "-", "vela": d.index[-1],
            "id": f"{clave}|{nombre}|{ident}"}


def evaluar_di_ema(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Tendencia con EMA 20 / EMA 200 (Dr. Inversor):
      Sesgo   : precio sobre la EMA 200 de 15m -> solo compras (debajo -> solo ventas). La EMA 200 de 15m
                se aproxima con la EMA 50 de 1H (mismo horizonte: 50 horas).
      Gatillo : retroceso que toca la EMA 20 de la temporalidad de entrada y vela de confirmacion con
                cuerpo fuerte (>= 60% del rango) a favor, cerrando sobre/bajo el maximo/minimo anterior.
      Gestion : stop tras el minimo/maximo del retroceso (3 velas); TP 2R; no entra si una resistencia /
                soporte de las ultimas 24 h bloquea el objetivo.
    """
    diag = {"Estrategia": "DI_EMA", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or d1 is None or len(df) < 40 or len(d1) < 60:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    d = df.tail(VENTANA)
    e200 = float(d1["close"].ewm(span=50, adjust=False).mean().iloc[-1])
    px = float(d["close"].iloc[-1])
    bias = 1 if px > e200 else -1
    diag["Sesgo 1H"] = "Alcista" if bias == 1 else "Bajista"
    e20 = d["close"].ewm(span=20, adjust=False).mean()
    o1, h1, l1 = (float(d[x].iloc[-1]) for x in ("open", "high", "low"))
    h0, l0 = float(d["high"].iloc[-2]), float(d["low"].iloc[-2])
    toca = ((d["low"].iloc[-3:] <= e20.iloc[-3:]) if bias == 1 else (d["high"].iloc[-3:] >= e20.iloc[-3:])).any()
    fuerte = (h1 > l1) and abs(px - o1) >= 0.6 * (h1 - l1) and (px - o1) * bias > 0
    rompe = px > h0 if bias == 1 else px < l0
    lado = (px - float(e20.iloc[-1])) * bias > 0
    if not (toca and fuerte and rompe and lado):
        diag["Estado"] = "Esperando retroceso a la EMA 20 + vela fuerte"
        return diag, None
    buf = 0.1 * float(atr(d).iloc[-1])
    sl = float(d["low"].tail(3).min()) - buf if bias == 1 else float(d["high"].tail(3).max()) + buf
    if (px - sl) * bias <= 0:
        diag["Estado"] = "SL invalido"
        return diag, None
    if _bloqueado(d1, px, px + bias * 2 * abs(px - sl), bias):
        diag["Estado"] = "Objetivo bloqueado por resistencia/soporte cercano"
        return diag, None
    diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
    return diag, _senal_di(nombre, tipo, p, ahora, d, "DIEMA", "EMA 20/200 (Dr. Inversor)", bias, px, sl,
                           f"{'sobre' if bias == 1 else 'bajo'} EMA 200 (15m) · rebote en EMA 20 · vela fuerte",
                           f"{diag['Dir']}|{d.index[-1]}")


def evaluar_di_ruptura(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Soportes/resistencias + ruptura con volumen + pullback (Dr. Inversor):
      Niveles : maximo y minimo de la sesion anterior (dia previo, velas 1H).
      Ruptura : una vela cierra fuera del nivel con volumen > 1,5x su media de 20 (si el mercado tiene volumen).
      Entrada : en el retroceso que vuelve a tocar el nivel roto y cierra a favor.
      Gestion : stop tras el minimo/maximo del pullback; TP 2R; descarta si el objetivo esta bloqueado.
    """
    diag = {"Estrategia": "DI_Ruptura", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or d1 is None or len(df) < 40 or len(d1) < 30:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    niv = niveles_liquidez(d1, ahora)
    if not niv:
        diag["Estado"] = "Sin sesión anterior"
        return diag, None
    d = df.tail(VENTANA)
    hoy = _ts_utc(ahora).tz_convert(NY).normalize().tz_convert("UTC")
    s = d[d.index >= hoy]
    if len(s) < 3:
        diag["Estado"] = "Inicio de sesión"
        return diag, None
    c, o, h, l, v = (s[x].to_numpy() for x in ("close", "open", "high", "low", "volume"))
    vm = d["volume"].rolling(20).mean().reindex(s.index).to_numpy()
    con_vol = d["volume"].tail(40).sum() > 0
    for bias, nivel, nombre_n in ((1, niv["PDH"], "máximo"), (-1, niv["PDL"], "mínimo")):
        fuera = (c > nivel) if bias == 1 else (c < nivel)
        if con_vol:
            fuera = fuera & (v > 1.5 * np.nan_to_num(vm, nan=np.inf))
        idx = np.where(fuera[:-1])[0]
        if len(idx) == 0:
            continue
        b0 = int(idx[0])
        tras = slice(b0 + 1, len(c))
        dentro = (c[tras] < nivel) if bias == 1 else (c[tras] > nivel)
        toca = (l[tras] <= nivel) if bias == 1 else (h[tras] >= nivel)
        ok = toca & ~dentro & ((c[tras] > o[tras]) if bias == 1 else (c[tras] < o[tras]))
        if dentro.any() and (not ok.any() or dentro.argmax() < ok.argmax()):
            continue
        if not ok.any() or ok.argmax() != len(ok) - 1:
            continue
        px = float(c[-1])
        buf = 0.1 * float(atr(d).iloc[-1])
        sl = float(l[b0 + 1:].min()) - buf if bias == 1 else float(h[b0 + 1:].max()) + buf
        if (px - sl) * bias <= 0 or _bloqueado(d1, px, px + bias * 2 * abs(px - sl), bias):
            continue
        diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
        return diag, _senal_di(nombre, tipo, p, ahora, d, "DIRUP", "Ruptura + pullback (Dr. Inversor)", bias, px,
                               sl, f"rompió el {nombre_n} de ayer ({fmt(nivel)})" + (" con volumen" if con_vol else "")
                               + " y re-testeó", f"{diag['Dir']}|{hoy:%Y-%m-%d}")
    diag["Estado"] = "Esperando ruptura con volumen + pullback"
    return diag, None


def _rsi(c, n=14):
    dlt = c.diff()
    up = dlt.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-dlt.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def evaluar_di_rsi(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Divergencia RSI(14) en 15m + quiebre de estructura (Dr. Inversor):
      Bajista: en 15m el precio hace un maximo mas alto pero el RSI un maximo mas bajo (ultimos 2 swings);
               gatillo: la vela de entrada cierra bajo el minimo de las 5 velas anteriores. Alcista en espejo.
      Stop tras el extremo del swing; TP 2R; descarta si el objetivo esta bloqueado.
    """
    diag = {"Estrategia": "DI_RSI", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 120:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    d = df.tail(VENTANA)
    m15 = d if _tf_min(d) >= 15 else remuestrear(d, "15m")
    if len(m15) < 40:
        diag["Estado"] = "Sin datos de 15m"
        return diag, None
    rsi = _rsi(m15["close"]).to_numpy()
    sh, sl_ = swings(m15, 3)
    hh, ll = m15["high"].to_numpy(), m15["low"].to_numpy()
    n15 = len(m15)
    c = d["close"].to_numpy()
    px = float(c[-1])
    previo_lo, previo_hi = float(d["low"].iloc[-6:-1].min()), float(d["high"].iloc[-6:-1].max())
    buf = 0.1 * float(atr(d).iloc[-1])
    cand = []
    if len(sh) >= 2 and sh[-1] >= n15 - 12:
        a, b = sh[-2], sh[-1]
        if hh[b] > hh[a] and rsi[b] < rsi[a] and c[-1] < previo_lo and c[-2] >= float(d["low"].iloc[-7:-2].min()):
            cand.append((-1, float(hh[b]) + buf, m15.index[b]))
    if len(sl_) >= 2 and sl_[-1] >= n15 - 12:
        a, b = sl_[-2], sl_[-1]
        if ll[b] < ll[a] and rsi[b] > rsi[a] and c[-1] > previo_hi and c[-2] <= float(d["high"].iloc[-7:-2].max()):
            cand.append((1, float(ll[b]) - buf, m15.index[b]))
    for bias, sl, t_sw in cand:
        if (px - sl) * bias <= 0 or _bloqueado(d1, px, px + bias * 2 * abs(px - sl), bias):
            continue
        diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
        return diag, _senal_di(nombre, tipo, p, ahora, d, "DIRSI", "Divergencia RSI (Dr. Inversor)", bias, px, sl,
                               f"divergencia {'alcista' if bias == 1 else 'bajista'} RSI 15m · quiebre de estructura",
                               f"{diag['Dir']}|{t_sw}")
    diag["Estado"] = "Sin divergencia RSI + quiebre"
    return diag, None


# ================================================================= ESTRATEGIA 23: JUDAS SWING + FVG (modelo ICT)
# Ventanas en hora de Colombia (UTC-5 fijo): Londres 2:00-4:30 COT = 07:00-09:30 UTC,
# solapamiento Londres-NY 7:00-10:30 COT = 12:00-15:30 UTC.
VENTANAS_JUDAS = (("Londres", 7.0, 9.5), ("Nueva York", 12.0, 15.5))


def _redondos(px, nombre, tipo):
    """Numeros redondos institucionales cercanos (cada 50 pips; JPY cada 0,50). Solo forex."""
    if tipo != "forex":
        return []
    paso = 0.50 if "JPY" in nombre else 0.0050
    base = np.floor(px / paso) * paso
    return [float(base - paso), float(base), float(base + paso), float(base + 2 * paso)]


def _judas_long(d, ini, lows, ref=5):
    """LONG: barrido de un nivel inferior (mecha bajo el nivel y cierre de vuelta arriba), luego quiebre de
    estructura con CUERPO por encima del ultimo maximo que impulso el barrido y un FVG alcista en el
    desplazamiento. Dispara solo en la vela en que se completan ambas confirmaciones."""
    o, h, l, c = (d[x].to_numpy() for x in ("open", "high", "low", "close"))
    n = len(c)
    if n - ini < 4 or not lows:
        return None
    j = ini + int(np.argmin(l[ini:n - 1]))                     # extremo del barrido en la sesion
    if j < ref:
        return None
    barridos = [lv for lv in lows if l[j] < lv and max(c[j], c[min(j + 1, n - 1)]) > lv]
    if not barridos:
        return None
    mss = float(h[j - ref:j].max())

    def cond(t):
        if t <= j + 1:
            return None
        rompe = [m for m in range(j + 1, t + 1) if min(o[m], c[m]) > mss or c[m] > mss]
        if not rompe:
            return None
        fvgs = [q for q in range(j + 2, t + 1) if l[q] > h[q - 2]]
        return (rompe[0], fvgs[-1]) if fvgs else None

    ok = cond(n - 1)
    if ok is None or cond(n - 2) is not None:
        return None
    q = ok[1]
    entrada = (l[q] + h[q - 2]) / 2                            # 50% del FVG
    if not c[-1] > entrada:
        return None
    return {"extremo": float(l[j]), "entrada": float(entrada), "fvg": (float(h[q - 2]), float(l[q])),
            "nivel": float(max(barridos))}


def evaluar_judas(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Judas Swing / Barrido de liquidez de sesion + FVG (modelo ICT):
      Mapa     : maximo/minimo de Asia (00-07 UTC), maximo/minimo del dia anterior y numeros redondos.
      Ventanas : apertura de Londres (2:00-4:30 COT) y solapamiento Londres-NY (7:00-10:30 COT).
      Trampa   : el precio rompe un extremo y lo rechaza (cierra de vuelta).
      Gatillo  : quiebre de estructura con cuerpo + Fair Value Gap en el desplazamiento.
      Entrada  : orden LIMITE en el 50% del FVG. Stop tras el extremo del barrido.
      Objetivo : extremo opuesto del rango asiatico si da 2R o mas (max 4R); si no, 2R.
      Maximo 1 operacion por sesion (2 por dia).
    """
    diag = {"Estrategia": "Judas", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or d1 is None or len(df) < 40 or len(d1) < 30:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    tf_min = max(int(df.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
    cierre = df.index[-1] + pd.Timedelta(minutes=tf_min)
    hoy = cierre.normalize()
    hora = (cierre - hoy).total_seconds() / 3600
    ses = next(((nm, a, b) for nm, a, b in VENTANAS_JUDAS if a < hora <= b), None)
    if cierre.weekday() >= 5 or ses is None:
        diag["Estado"] = "Fuera de Londres (2:00-4:30 COT) y NY (7:00-10:30 COT)"
        return diag, None
    t_s, t_fin = hoy + pd.Timedelta(hours=ses[1]), hoy + pd.Timedelta(hours=ses[2])
    asia = df[(df.index >= hoy) & (df.index < hoy + pd.Timedelta(hours=7))]
    niv = niveles_liquidez(d1, ahora) or {}
    if len(asia) >= 6:
        niv["Asia H"], niv["Asia L"] = float(asia["high"].max()), float(asia["low"].min())
    if "Asia H" not in niv:
        diag["Estado"] = "Sin rango asiático"
        return diag, None
    d = df[df.index >= t_s - pd.Timedelta(hours=2)]
    ini = int(d.index.searchsorted(t_s))
    px0 = float(d["open"].iloc[min(ini, len(d) - 1)])
    red = _redondos(px0, nombre, tipo)
    lows = [v for k, v in niv.items() if k in ("PDL", "Asia L")] + [x for x in red if x < px0]
    highs = [v for k, v in niv.items() if k in ("PDH", "Asia H")] + [x for x in red if x > px0]
    s, bias = _judas_long(d, ini, lows), 1
    if s is None:
        s = _judas_long(_flip(d), ini, [-x for x in highs])
        if s is not None:
            s = {"extremo": -s["extremo"], "entrada": -s["entrada"], "fvg": (-s["fvg"][1], -s["fvg"][0]),
                 "nivel": -s["nivel"]}
            bias = -1
    diag["_niveles"] = {k: v for k, v in niv.items() if k in ("PDH", "PDL", "Asia H", "Asia L")}
    if s is None:
        diag["Estado"] = f"{ses[0]}: esperando barrido + quiebre + FVG"
        return diag, None
    pip = _pip(nombre) if tipo == "forex" else 0.1 * float(atr(df.tail(100)).iloc[-1])
    entrada, sl = s["entrada"], s["extremo"] - bias * pip
    r = abs(entrada - sl)
    if (entrada - sl) * bias <= 0:
        diag["Estado"] = "SL invalido"
        return diag, None
    opuesto = niv["Asia H"] if bias == 1 else niv["Asia L"]
    dist = (opuesto - entrada) * bias
    r_obj = min(dist / r, 4.0) if dist >= 2 * r else 2.0
    tp = entrada + bias * r_obj * r
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, entrada)
    espera = max(int(((t_fin - cierre).total_seconds() / 60 + 60) // tf_min), 2)
    diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
    lado = "COMPRA" if bias == 1 else "VENTA"
    pips = f" ({r / _pip(nombre):.1f} pips)" if tipo == "forex" else ""
    return diag, {"estrategia": "Judas Swing + FVG (ICT)", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": entrada, "sl": sl, "tp1": tp, "tp2": None, "orden": "limite",
                  "espera": espera, "max_barras": int(8 * 60 / tf_min),
                  "salida_txt": f"Orden: {lado} LIMIT en {fmt(entrada)} (50% del FVG {fmt(s['fvg'][0])}-"
                                f"{fmt(s['fvg'][1])}). Cancélala si no se llena antes de "
                                f"{(t_fin + pd.Timedelta(hours=1)).tz_convert(NY):%H:%M} NY.\n"
                                f"Stop{pips}: tras el barrido. TP ({r_obj:.1f}R): {fmt(tp)}",
                  "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"{ses[0]}: barrió {fmt(s['nivel'])} · quiebre de estructura · FVG",
                  "kz": ses[0], "vela": df.index[-1], "id": f"JUDAS|{nombre}|{hoy:%Y-%m-%d}|{ses[0]}"}


def simular_limite(o, h, l, c, k0, d, entrada, sl, tp, espera, max_barras):
    """Orden limite pendiente 'espera' velas: se llena si el precio vuelve a la entrada (si abre mas alla,
    a la apertura). Se cancela si antes toca el TP. Luego SL/TP (SL primero si ambos en la misma vela)."""
    n = len(c)
    k = None
    for b in range(k0, min(k0 + espera, n)):
        if (d == 1 and l[b] <= entrada) or (d == -1 and h[b] >= entrada):
            k = b
            break
        if (d == 1 and h[b] >= tp) or (d == -1 and l[b] <= tp):
            return None
    if k is None:
        return None
    e = min(o[k], entrada) if d == 1 else max(o[k], entrada)
    riesgo = (e - sl) * d
    if riesgo <= 0:
        return None
    for b in range(k, min(k + max_barras, n)):
        if (d == 1 and l[b] <= sl) or (d == -1 and h[b] >= sl):
            return (sl - e) * d / riesgo, b, "SL", e
        if (d == 1 and h[b] >= tp) or (d == -1 and l[b] <= tp):
            return (tp - e) * d / riesgo, b, "TP", e
    b = min(k + max_barras, n) - 1
    return (c[b] - e) * d / riesgo, b, "Tiempo", e


# ================================================================= NOTICIAS (calendario economico)
# Calendario semanal publico de Forex Factory (faireconomy). Se guarda en noticias.json y se renueva cada hora.
CAL_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
MONEDAS = {"EUR/USD": ["EUR", "USD"], "GBP/USD": ["GBP", "USD"], "USD/JPY": ["USD", "JPY"],
           "USD/CAD": ["USD", "CAD"], "XAU/USD (Oro)": ["USD"], "BTC/USDT": ["USD"],
           "NASDAQ 100 (NQ)": ["USD"], "S&P 500 (ES)": ["USD"], "DOW 30 (YM)": ["USD"], "DAX 40": ["EUR"],
           "FTSE 100": ["GBP"], "NIKKEI 225": ["JPY"], "EURO STOXX 50": ["EUR"], "CAC 40": ["EUR"],
           "XAG/USD (Plata)": ["USD"], "WTI (Petróleo)": ["USD"], "BRENT (Petróleo)": ["USD"]}
NOTICIAS_ANTES_MIN, NOTICIAS_DESPUES_MIN = 30, 15      # no avisar 30 min antes ni 15 min despues
_CAL = {"t": 0.0, "eventos": []}


def calendario(ruta="noticias.json"):
    """Eventos de ALTO impacto de la semana: [{'t': Timestamp UTC, 'moneda', 'titulo'}]. Cache 1 h."""
    if time.time() - _CAL["t"] < 3600 and _CAL["eventos"]:
        return _CAL["eventos"]
    datos = None
    try:
        with open(ruta, encoding="utf-8") as f:
            c = json.load(f)
        if time.time() - c.get("t", 0) < 3600:
            datos = c["datos"]
    except Exception:
        pass
    if datos is None:
        try:
            r = requests.get(CAL_URL, timeout=15, headers={"User-Agent": "bot-pro-calendario"})
            r.raise_for_status()
            datos = r.json()
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump({"t": time.time(), "datos": datos}, f)
        except Exception as e:
            print(f"  ! Calendario de noticias no disponible: {e}", flush=True)
            try:
                with open(ruta, encoding="utf-8") as f:
                    datos = json.load(f)["datos"]          # usa la copia vieja antes que nada
            except Exception:
                datos = []
    ev = []
    for x in datos or []:
        if str(x.get("impact", "")).lower() != "high":
            continue
        try:
            ev.append({"t": pd.Timestamp(x["date"]).tz_convert("UTC"), "moneda": x.get("country", ""),
                       "titulo": x.get("title", "")})
        except Exception:
            continue
    _CAL.update(t=time.time(), eventos=ev)
    return ev


def noticia_cercana(nombre, ahora=None):
    """Evento de alto impacto de las monedas del activo entre 30 min antes y 15 min despues de 'ahora'."""
    ahora = _ts_utc(ahora if ahora is not None else datetime.now(UTC))
    mon = MONEDAS.get(nombre, ["USD"])
    for e in calendario():
        if e["moneda"] in mon and -NOTICIAS_DESPUES_MIN <= (e["t"] - ahora).total_seconds() / 60 <= NOTICIAS_ANTES_MIN:
            return e
    return None


def proximas_noticias(horas=24, ahora=None):
    """Texto con las noticias de alto impacto de las proximas 'horas' para las monedas que opera el bot."""
    ahora = _ts_utc(ahora if ahora is not None else datetime.now(UTC))
    mon = {m for v in MONEDAS.values() for m in v}
    ev = sorted((e for e in calendario() if e["moneda"] in mon
                 and timedelta(0) <= e["t"] - ahora <= timedelta(hours=horas)), key=lambda e: e["t"])
    if not ev:
        return f"📰 Sin noticias de alto impacto en las próximas {horas} h."
    return f"📰 Noticias de ALTO impacto ({horas} h):\n" + "\n".join(
        f"• {e['t'].tz_convert(NY):%a %H:%M} NY · {e['moneda']} · {e['titulo']}" for e in ev[:12])


# ================================================================= LECTURA DE ESTRUCTURA (motor propio, idea tipo "Aura")
# Algoritmos deterministas leen la estructura del mercado y emiten un VEREDICTO para cada senal del bot.
# La explicacion se arma SOLO con numeros calculados (nada inventado). Conceptos publicos de SMC:
#   estructura HH/HL/LH/LL, BOS/CHoCH, zonas de oferta/demanda (fresca/testeada/rota), FVG, premium/descuento.
# El veredicto se registra en cada senal, en el backtest y en el diario para MEDIR si mejora los resultados.
def leer_estructura(df, k=3):
    """Tendencia por swings (+1 HH+HL, -1 LH+LL, 0 mixta), ultimo evento (BOS/CHoCH) y rango de negociacion."""
    n = len(df)
    h, l, c = df["high"].to_numpy(), df["low"].to_numpy(), df["close"].to_numpy()
    sh, sl = swings(df, k)
    out = {"tendencia": 0, "etiquetas": "", "evento": None, "evento_dir": 0, "evento_hace": None,
           "rango": None}
    if len(sh) < 2 or len(sl) < 2:
        return out
    ult_h = "HH" if h[sh[-1]] > h[sh[-2]] else "LH"
    ult_l = "HL" if l[sl[-1]] > l[sl[-2]] else "LL"
    out["etiquetas"] = f"{ult_h}/{ult_l}"
    out["tendencia"] = 1 if (ult_h, ult_l) == ("HH", "HL") else -1 if (ult_h, ult_l) == ("LH", "LL") else 0
    ev = []
    for idx_sw, d in ((sh, 1), (sl, -1)):
        for j in reversed(idx_sw[-4:]):
            nivel = h[j] if d == 1 else l[j]
            rompe = np.where((c[j + k + 1:] > nivel) if d == 1 else (c[j + k + 1:] < nivel))[0]
            if len(rompe):
                b = j + k + 1 + int(rompe[0])
                previos_h = [x for x in sh if x < j]
                previos_l = [x for x in sl if x < j]
                previa = 0
                if len(previos_h) >= 1 and len(previos_l) >= 1:
                    previa = 1 if (h[j] > h[previos_h[-1]] if d == 1 else l[j] > l[previos_l[-1]]) else -1
                tipo = "BOS" if (previa == d or previa == 0) else "CHoCH"
                ev.append((b, d, tipo, float(nivel)))
                break
    if ev:
        b, d, tipo, nivel = max(ev)
        out.update(evento=f"{tipo} {'alcista' if d == 1 else 'bajista'} en {fmt(nivel)}", evento_dir=d,
                   evento_hace=n - 1 - b)
    hi, lo = float(max(h[sh[-1]], h[sh[-1]:].max())), float(min(l[sl[-1]], l[sl[-1]:].min()))
    if hi > lo:
        out["rango"] = (lo, hi)
    return out


def zonas_oferta_demanda(df, mult=1.5, max_zonas=8):
    """Zonas: ultima vela contraria antes de un desplazamiento >= mult*ATR en 3 velas.
    Demanda = [minimo, maximo del cuerpo] de la ultima vela bajista antes del impulso alcista (oferta en espejo).
    Estado: fresca (no revisitada), testeada (n visitas sin cierre mas alla de la distal) o rota."""
    o, h, l, c = (df[x].to_numpy() for x in ("open", "high", "low", "close"))
    a = atr(df, 14).to_numpy()
    n, zonas, usadas = len(c), [], set()
    for i in range(4, n - 3):
        for d in (1, -1):
            mov = (c[i:i + 3].max() - o[i]) if d == 1 else (o[i] - c[i:i + 3].min())
            if not (a[i] > 0 and mov >= mult * a[i] and (c[i] - o[i]) * d > 0):
                continue
            j = next((q for q in range(i - 1, i - 4, -1) if (c[q] - o[q]) * d < 0), None)
            if j is None or (j, d) in usadas:
                continue
            usadas.add((j, d))
            prox = max(o[j], c[j]) if d == 1 else min(o[j], c[j])
            dist = l[j] if d == 1 else h[j]
            visitas, estado = 0, "fresca"
            dentro = False
            for b in range(i + 3, n):
                toca = l[b] <= prox if d == 1 else h[b] >= prox
                if (c[b] < dist) if d == 1 else (c[b] > dist):
                    estado = "rota"
                    break
                if toca and not dentro:
                    visitas += 1
                dentro = toca
            if estado != "rota" and visitas:
                estado = "testeada" if visitas < 3 else "consumida"
            if estado in ("fresca", "testeada"):
                zonas.append({"tipo": "demanda" if d == 1 else "oferta", "d": d, "prox": float(prox),
                              "dist": float(dist), "estado": estado, "visitas": visitas, "i": j})
    return sorted(zonas, key=lambda z: -z["i"])[:max_zonas]


def fvg_abiertos(df, ventana=60):
    """FVG sin rellenar en las ultimas 'ventana' velas: (d, desde, hasta)."""
    h, l = df["high"].to_numpy(), df["low"].to_numpy()
    n, res = len(h), []
    for q in range(max(2, n - ventana), n):
        if l[q] > h[q - 2] and (q + 1 >= n or l[q + 1:].min() > h[q - 2]):
            res.append((1, float(h[q - 2]), float(l[q])))
        if h[q] < l[q - 2] and (q + 1 >= n or h[q + 1:].max() < l[q - 2]):
            res.append((-1, float(h[q]), float(l[q - 2])))
    return res


def lectura_senal(s, df, d1):
    """Veredicto de estructura para una senal: CONFIRMA (>= +2), NEUTRAL o CONTRADICE (<= -1).
    Cada motivo usa solo numeros calculados."""
    d, px, sl = int(s["bias"]), float(s["entrada"]), float(s["sl"])
    r = abs(px - sl)
    tp = s.get("tp1") if s.get("tp1") is not None else px + d * 2 * r
    pts, mot = 0, []
    lado = {1: "alcista", -1: "bajista", 0: "mixta"}
    if d1 is not None and len(d1) >= 40:
        e1 = leer_estructura(d1.tail(200))
        if e1["tendencia"]:
            pts += 1 if e1["tendencia"] == d else -1
            mot.append(f"{'✓' if e1['tendencia'] == d else '✗'} estructura 1H {lado[e1['tendencia']]} ({e1['etiquetas']})")
    ee = leer_estructura(df.tail(200))
    if ee["tendencia"]:
        pts += 1 if ee["tendencia"] == d else -1
        mot.append(f"{'✓' if ee['tendencia'] == d else '✗'} estructura {lado[ee['tendencia']]} ({ee['etiquetas']})")
    if ee["evento"] and ee["evento_hace"] is not None and ee["evento_hace"] <= 30:
        pts += 1 if ee["evento_dir"] == d else -1
        mot.append(f"{'✓' if ee['evento_dir'] == d else '✗'} {ee['evento']} (hace {ee['evento_hace']} velas)")
    if ee["rango"]:
        lo, hi = ee["rango"]
        pos = (px - lo) / (hi - lo) if hi > lo else 0.5
        pos_d = pos if d == 1 else 1 - pos
        if pos_d <= 0.5:
            pts += 1
            mot.append(f"✓ precio en {'descuento' if d == 1 else 'premium'} ({100 * pos:.0f}% del rango)")
        elif pos_d >= 0.75:
            pts -= 1
            mot.append(f"✗ precio en {'premium' if d == 1 else 'descuento'} ({100 * pos:.0f}% del rango)")
    zonas = zonas_oferta_demanda(df.tail(200))
    contra = [z for z in zonas if z["d"] == -d and min(px, tp) < z["prox"] < max(px, tp)]
    if contra:
        z = min(contra, key=lambda z: abs(z["prox"] - px))
        pts -= 1
        mot.append(f"✗ {z['tipo']} {z['estado']} en {fmt(z['prox'])} antes del objetivo")
    apoyo = [z for z in zonas if z["d"] == d and min(sl, px) <= z["prox"] <= max(sl, px) + 0.25 * r]
    gaps = [g for g in fvg_abiertos(df.tail(200)) if g[0] == d and min(sl, px) <= (g[1] + g[2]) / 2 <= max(sl, px)]
    if apoyo:
        z = apoyo[0]
        pts += 1
        mot.append(f"✓ {z['tipo']} {z['estado']} en {fmt(z['prox'])} protege el stop")
    elif gaps:
        pts += 1
        mot.append(f"✓ FVG sin rellenar {fmt(gaps[-1][1])}-{fmt(gaps[-1][2])} protege el stop")
    ver = "CONFIRMA" if pts >= 2 else "CONTRADICE" if pts <= -1 else "NEUTRAL"
    return {"veredicto": ver, "puntos": pts, "motivos": mot}


def texto_lectura(lec):
    if not lec:
        return ""
    ic = {"CONFIRMA": "🟢", "NEUTRAL": "🟡", "CONTRADICE": "🔴"}[lec["veredicto"]]
    return (f"\n🔮 Lectura de estructura: {ic} {lec['veredicto']} ({lec['puntos']:+d})\n"
            + "\n".join("   " + m for m in lec["motivos"][:6]))


# ================================================================= ESTRATEGIA 24: RSI(2) DE LARRY CONNORS (reversion)
def evaluar_rsi2(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    RSI(2) de Larry Connors adaptado a intradia: a favor de la tendencia (SMA 200), compra cuando el RSI de
    2 periodos cae bajo 5 (venta sobre 95). Salida rapida tipo Connors: objetivo de 1 ATR, stop de 2 ATR,
    maximo 24 velas.
    """
    diag = {"Estrategia": "RSI2", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 210:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    d = df.tail(VENTANA)
    c = d["close"]
    s200, r2 = float(c.rolling(200).mean().iloc[-1]), float(_rsi(c, 2).iloc[-1])
    px = float(c.iloc[-1])
    if px > s200 and r2 < 5:
        bias = 1
    elif px < s200 and r2 > 95:
        bias = -1
    else:
        diag["Estado"] = f"RSI(2) {r2:.0f}: sin extremo a favor de la SMA 200"
        return diag, None
    a = float(atr(d).iloc[-1])
    sl = px - bias * 2 * a
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, 2 * a, px)
    tf_min = max(int(d.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
    diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
    return diag, {"estrategia": "RSI(2) Connors", "activo": nombre, "tipo": tipo, "dir": diag["Dir"], "bias": bias,
                  "entrada": px, "sl": sl, "tp1": px + bias * a, "tp2": None, "tp_r": 0.5, "r1": 0.5,
                  "max_barras": 24, "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt,
                  "salida_txt": f"TP (1 ATR): {fmt(px + bias * a)} · cierre a las {24 * tf_min // 60} h si no llega.",
                  "score": 1, "score_max": 1,
                  "confluencias": f"RSI(2) {r2:.0f} · {'sobre' if bias == 1 else 'bajo'} SMA 200",
                  "kz": killzone_actual(ahora) or "-", "vela": d.index[-1],
                  "id": f"RSI2|{nombre}|{diag['Dir']}|{d.index[-1]}"}


# ================================================================= ESTRATEGIA 25: TTM SQUEEZE (John Carter)
def evaluar_squeeze(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    TTM Squeeze de John Carter: las Bandas de Bollinger (20, 2) quedan DENTRO del canal de Keltner (20, 1,5 ATR)
    al menos 6 velas (compresion). Cuando salen (el squeeze "dispara"), entra en la direccion del momentum
    (cierre menos el punto medio del rango de 20 velas), si el momentum crece. Stop 1,5 ATR, objetivo 2R.
    """
    diag = {"Estrategia": "Squeeze", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 60:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    d = df.tail(VENTANA)
    c = d["close"]
    m20, sd = c.rolling(20).mean(), c.rolling(20).std()
    a20 = atr(d, 20)
    dentro = ((m20 + 2 * sd) < (m20 + 1.5 * a20)) & ((m20 - 2 * sd) > (m20 - 1.5 * a20))
    comp = dentro.iloc[-7:-1]
    if not (comp.all() and not bool(dentro.iloc[-1])):
        diag["Estado"] = "Comprimido" if bool(dentro.iloc[-1]) else "Sin squeeze reciente"
        return diag, None
    medio = ((d["high"].rolling(20).max() + d["low"].rolling(20).min()) / 2 + m20) / 2
    mom = c - medio
    m1, m0 = float(mom.iloc[-1]), float(mom.iloc[-2])
    if m1 == 0 or (m1 > 0) != (m1 > m0):
        diag["Estado"] = "Squeeze disparó sin momentum creciente"
        return diag, None
    bias = 1 if m1 > 0 else -1
    px, a = float(c.iloc[-1]), float(atr(d).iloc[-1])
    sl = px - bias * 1.5 * a
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, 1.5 * a, px)
    diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
    return diag, {"estrategia": "TTM Squeeze (Carter)", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": px, "sl": sl, "tp1": px + bias * 3 * a, "tp2": None, "tp_r": 2, "r1": 2,
                  "max_barras": 32, "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt,
                  "score": 1, "score_max": 1, "confluencias": f"squeeze de {int(dentro.iloc[-30:-1].sum())} velas disparó",
                  "kz": killzone_actual(ahora) or "-", "vela": d.index[-1],
                  "id": f"SQZ|{nombre}|{diag['Dir']}|{d.index[-1]}"}


# ================================================================= ESTRATEGIA 26: ZONA DEL BOS (escenario tipo "Aura")
def _zona_bos_long(d, buscar=40, k=3):
    """LONG: la ULTIMA vela cerrada confirma un BOS (cierre sobre el ultimo swing alto). La zona de demanda es la
    ultima vela bajista en el origen del impulso (minimo previo al BOS). Devuelve entrada (borde superior de la
    zona = cuerpo), stop (bajo la zona) y liquidez (maximo del tramo)."""
    o, h, l, c = (d[x].to_numpy() for x in ("open", "high", "low", "close"))
    n = len(c)
    sh, _ = swings(d, k)
    previos = [j for j in sh if j < n - 1 - k]
    if not previos:
        return None
    j = previos[-1]
    nivel = h[j]
    if not (c[-1] > nivel and c[j + 1:n - 1].max(initial=-np.inf) <= nivel):
        return None                                    # el BOS debe ser justo la ultima vela
    if n - 1 - j > buscar:
        return None
    m = j + int(np.argmin(l[j:n]))                     # origen del impulso
    z = next((q for q in range(m, max(m - 6, 0), -1) if c[q] < o[q]), m)
    prox = float(max(o[z], c[z]))
    dist = float(min(l[z], l[m]))
    if not (dist < prox < c[-1]):
        return None
    return {"entrada": prox, "dist": dist, "liquidez": float(h[j:n].max()), "bos": float(nivel)}


def evaluar_zona_bos(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Escenario de "zona del BOS" (la idea que dibuja Aura, programada con reglas propias y medible):
      1) BOS: la vela cierra por encima del ultimo maximo (venta: por debajo del ultimo minimo).
      2) Zona: la ultima vela contraria en el origen del impulso (demanda / oferta).
      3) Orden LIMITE en el borde de la zona; stop debajo de la zona (0,1 ATR de margen).
      4) Objetivo: la liquidez (maximo del tramo) si da >= 2R; si no, 2R. Maximo 5R. Orden valida 30 velas.
    """
    diag = {"Estrategia": "ZonaBOS", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 60:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    d = df.tail(VENTANA)
    s, bias = _zona_bos_long(d), 1
    if s is None:
        s = _zona_bos_long(_flip(d))
        if s is not None:
            s = {k_: -v for k_, v in s.items()}
            bias = -1
    if s is None:
        diag["Estado"] = "Esperando BOS"
        return diag, None
    buf = 0.1 * float(atr(d).iloc[-1])
    ent, sl = s["entrada"], s["dist"] - bias * buf
    r = abs(ent - sl)
    if r <= 0 or (ent - sl) * bias <= 0:
        diag["Estado"] = "Zona invalida"
        return diag, None
    dist_liq = (s["liquidez"] - ent) * bias
    r_obj = min(dist_liq / r, 5.0) if dist_liq >= 2 * r else 2.0
    tp = ent + bias * r_obj * r
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, ent)
    lado = "COMPRA" if bias == 1 else "VENTA"
    diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
    return diag, {"estrategia": "Zona del BOS (tipo Aura)", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": ent, "sl": sl, "tp1": tp, "tp2": None, "orden": "limite", "espera": 30,
                  "max_barras": 120, "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt,
                  "salida_txt": f"Orden: {lado} LIMIT en {fmt(ent)} (borde de la zona). Stop: {fmt(sl)} (debajo de "
                                f"la zona). TP ({r_obj:.1f}R): {fmt(tp)} (liquidez). Válida 30 velas.",
                  "score": 1, "score_max": 1, "confluencias": f"BOS en {fmt(s['bos'])} · zona {fmt(s['dist'])}-{fmt(ent)}",
                  "kz": killzone_actual(ahora) or "-", "vela": d.index[-1],
                  "id": f"ZBOS|{nombre}|{diag['Dir']}|{d.index[-1]}"}


def _fvg_ote_long(d, info, k=3):
    """Busca un FVG alcista en el impulso del BOS cuyo 50% quede dentro de la OTE (62%-79% de retroceso)."""
    h, l = d["high"].to_numpy(), d["low"].to_numpy()
    n = len(h)
    base, top = info["dist"], info["liquidez"]
    if top <= base:
        return None
    ote_hi, ote_lo = top - 0.62 * (top - base), top - 0.79 * (top - base)
    mejor = None
    for q in range(2, n):
        if l[q] > h[q - 2] and l[q] > base:
            mid = (l[q] + h[q - 2]) / 2
            if ote_lo <= mid <= ote_hi and mid < d["close"].iloc[-1]:
                if mejor is None or abs(mid - (ote_lo + ote_hi) / 2) < abs(mejor - (ote_lo + ote_hi) / 2):
                    mejor = float(mid)
    return mejor


def evaluar_bos_fvg(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Variante de Aura en 5m/15m: mismo BOS y misma zona, pero la orden LIMITE va en el 50% del FVG del impulso que
    cae dentro de la OTE (62%-79% de retroceso). Stop debajo de la zona; TP en la liquidez (>= 2R, max 5R).
    """
    diag = {"Estrategia": "BOSFVG", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 60:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    d = df.tail(VENTANA)
    bias, s, ent = 1, _zona_bos_long(d), None
    if s is not None:
        ent = _fvg_ote_long(d.iloc[-60:], s)
    if ent is None:
        f = _flip(d)
        s = _zona_bos_long(f)
        ent = _fvg_ote_long(f.iloc[-60:], s) if s is not None else None
        if ent is not None:
            s, ent, bias = {k_: -v for k_, v in s.items()}, -ent, -1
    if ent is None:
        diag["Estado"] = "Esperando BOS con FVG en la OTE"
        return diag, None
    buf = 0.1 * float(atr(d).iloc[-1])
    sl = s["dist"] - bias * buf
    r = abs(ent - sl)
    if r <= 0 or (ent - sl) * bias <= 0:
        diag["Estado"] = "Zona invalida"
        return diag, None
    dist_liq = (s["liquidez"] - ent) * bias
    r_obj = min(dist_liq / r, 5.0) if dist_liq >= 2 * r else 2.0
    tp = ent + bias * r_obj * r
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, ent)
    lado = "COMPRA" if bias == 1 else "VENTA"
    diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
    return diag, {"estrategia": "BOS + FVG en OTE (tipo Aura)", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": ent, "sl": sl, "tp1": tp, "tp2": None, "orden": "limite", "espera": 30,
                  "max_barras": 120, "riesgo_usd": riesgo_usd, "tamano": tam, "tamano_txt": tam_txt,
                  "salida_txt": f"Orden: {lado} LIMIT en {fmt(ent)} (50% del FVG en la OTE). Stop: {fmt(sl)} (debajo "
                                f"de la zona). TP ({r_obj:.1f}R): {fmt(tp)} (liquidez). Válida 30 velas.",
                  "score": 1, "score_max": 1, "confluencias": f"BOS en {fmt(s['bos'])} · FVG en OTE",
                  "kz": killzone_actual(ahora) or "-", "vela": d.index[-1],
                  "id": f"BFVG|{nombre}|{diag['Dir']}|{d.index[-1]}"}


def evaluar_aura_plus(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    "Aura+": el escenario de Aura (BOS -> limite en el 50% del FVG en OTE o, si no hay, en el borde de la zona ->
    stop bajo la zona -> TP liquidez) con los dos filtros que Aura muestra en pantalla:
      1) la estructura de 1H va en la misma direccion (HH/HL para compras, LH/LL para ventas);
      2) la entrada queda en DESCUENTO para compras (<= 50% del rango) o en PREMIUM para ventas (>= 50%).
    """
    diag = {"Estrategia": "AuraPlus", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if d1 is None or len(d1) < 40:
        diag["Estado"] = "Sin datos 1H"
        return diag, None
    d0, s = evaluar_bos_fvg(nombre, tipo, df, d1, p, ahora, dd)
    if s is None:
        d0, s = evaluar_zona_bos(nombre, tipo, df, d1, p, ahora, dd)
    if s is None:
        diag["Estado"] = d0.get("Estado", "Esperando BOS")
        return diag, None
    e1 = leer_estructura(d1.tail(200))
    diag["Sesgo 1H"] = {1: "Alcista", -1: "Bajista", 0: "Mixta"}[e1["tendencia"]]
    if e1["tendencia"] != s["bias"]:
        diag["Estado"] = "BOS contra la estructura 1H: descartado"
        return diag, None
    ee = leer_estructura(df.tail(200))
    if ee["rango"]:
        lo, hi = ee["rango"]
        pos = (s["entrada"] - lo) / (hi - lo) if hi > lo else 0.5
        if (s["bias"] == 1 and pos > 0.5) or (s["bias"] == -1 and pos < 0.5):
            diag["Estado"] = f"Entrada en {'premium' if s['bias'] == 1 else 'descuento'} ({100 * pos:.0f}%): descartada"
            return diag, None
        s["confluencias"] += f" · 1H {diag['Sesgo 1H'].lower()} · entrada al {100 * pos:.0f}% del rango"
    s["estrategia"] = "Aura+ (BOS + 1H + descuento)"
    s["salida_txt"] = s.get("salida_txt", "") + "\n💡 Solo rentable con cuenta de spread bajo (Raw/ECN) según el backtest."
    s["id"] = "AURAP|" + s["id"]
    diag["Dir"], diag["Estado"] = s["dir"], "🚨 SEÑAL"
    return diag, s


def evaluar_bos_mercado(nombre, tipo, df, d1, p, ahora, dd=None):
    """
    Variante "BOS a mercado": la direccion de Aura pero SIN esperar el retroceso (que muchas veces no llega y la
    orden limite nunca se llena). Al confirmarse el BOS se entra al cierre de esa vela; stop detras de la zona
    que origino el impulso; objetivo en la liquidez = el siguiente maximo (compras) / minimo (ventas) de swing
    pendiente, con un minimo de 1,5R (si no hay liquidez a la vista, 2R).
    """
    diag = {"Estrategia": "BOSMercado", "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-",
            "Score": 0, "Confluencias": ""}
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 60:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    d = df.tail(VENTANA)
    bias, dd_ = 1, d
    s = _zona_bos_long(d)
    if s is None:
        dd_ = _flip(d)
        s = _zona_bos_long(dd_)
        bias = -1
    if s is None:
        diag["Estado"] = "Esperando BOS"
        return diag, None
    px_f = float(dd_["close"].iloc[-1])                    # precio en el espacio (posiblemente espejado)
    buf = 0.1 * float(atr(d).iloc[-1])
    sl_f = s["dist"] - buf
    r = px_f - sl_f
    if r <= 0:
        diag["Estado"] = "Zona invalida"
        return diag, None
    sh, _ = swings(dd_, 3)
    hh = dd_["high"].to_numpy()
    objetivos = sorted(hh[j] for j in sh if hh[j] >= px_f + 1.5 * r)
    tp_f = float(objetivos[0]) if objetivos else px_f + 2 * r
    tp_f = min(tp_f, px_f + 5 * r)
    px, sl, tp = (px_f, sl_f, tp_f) if bias == 1 else (-px_f, -sl_f, -tp_f)
    r_obj = (tp_f - px_f) / r
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, px)
    diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
    return diag, {"estrategia": "BOS a mercado (dirección tipo Aura)", "activo": nombre, "tipo": tipo,
                  "dir": diag["Dir"], "bias": bias, "entrada": px, "sl": sl, "tp1": tp, "tp2": None, "tp_r": r_obj,
                  "r1": round(r_obj, 1), "max_barras": 120, "riesgo_usd": riesgo_usd, "tamano": tam,
                  "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                  "confluencias": f"BOS en {fmt(s['bos'] if bias == 1 else -s['bos'])} · stop tras la zona · TP en liquidez",
                  "kz": killzone_actual(ahora) or "-", "vela": d.index[-1],
                  "id": f"BOSM|{nombre}|{diag['Dir']}|{d.index[-1]}"}


# ================================================================= CAPITAL TRADING (SMC: estructura + liquidez)
# Reglas de las clases de CAPITAL TRADING (canal @CapitalTradingPE) programadas con criterios medibles:
#   1) Direccion en M15 por ruptura con CUERPO de vela (BOS). Una ruptura solo con mecha es toma de liquidez.
#   2) Rango operativo: del minimo que origino el impulso al maximo del impulso (venta en espejo).
#   3) Liquidez interna: minimos/maximos dentro del impulso (mechas, techos/pisos iguales). El precio DEBE tomarla
#      antes de reaccionar: el bloque valido esta DESPUES de esa liquidez (mas lejos que ella).
#   4) Bloque trampa: si por debajo del bloque quedan minimos iguales sin barrer, no se respeta: el rango "se estira".
#   5) Bloque valido: ultima vela contraria antes del desplazamiento, que tomo liquidez de la vela anterior, en
#      descuento (bajo el 50 % del rango) y con imbalance (FVG) que el precio debe llenar al 100 %.
#   6) Objetivo: la liquidez externa (maximo del impulso). Minimo 1:2.
# Dos entradas:  CT_Bloque   = orden LIMITE en el bloque de M15 (estilo bloque refinado).
#                CT_Confirma = en M5, tras tocar el bloque de M15, ruptura con cuerpo del ultimo maximo -> mercado.
CT = {"k": 3, "tol_iguales": 0.15, "rr_min": 2.0, "rr_max": 10.0, "espera": 40, "buscar_bos": 60}


def _ct_bloque_long(d, k=CT["k"]):
    """Setup alcista de CAPITAL TRADING sobre velas de M15 (d). Devuelve el bloque y el rango, o (None, motivo)."""
    o, h, l, c = (d[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    n = len(c)
    if n < 60:
        return None, "pocas velas"
    a = float(atr(d).iloc[-1])
    sh, sl_ = swings(d, k)
    # 1) ultimo BOS con cuerpo hacia arriba y hacia abajo
    def _ultimo_bos(idx, alto):
        mejor = None
        for j in idx[-8:]:
            nivel = h[j] if alto else l[j]
            rompe = np.where((c[j + k:] > nivel) if alto else (c[j + k:] < nivel))[0]
            if len(rompe):
                b = j + k + int(rompe[0])
                if mejor is None or b > mejor[0]:
                    mejor = (b, j)
        return mejor
    alc, baj = _ultimo_bos(sh, True), _ultimo_bos(sl_, False)
    if alc is None or (baj is not None and baj[0] > alc[0]):
        return None, "direccion no alcista"
    b, j = alc
    if n - 1 - b > CT["buscar_bos"]:
        return None, "BOS antiguo"
    # 2) rango operativo
    m = max(j - 15, 0) + int(np.argmin(l[max(j - 15, 0):b + 1]))   # minimo que origino el impulso
    lo, hi = float(l[m]), float(h[b:].max())
    if not (lo < c[-1] < hi) or hi - lo < 2 * a:
        return None, "fuera del rango"
    tol = CT["tol_iguales"] * a
    # rango trampa: el minimo del rango tiene un minimo igual antes (liquidez sin tomar bajo el rango)
    previos = [s for s in sl_ if s < m and m - s <= 40]
    if any(abs(l[s] - lo) <= tol and l[m:].min() >= l[s] - 1e-12 for s in previos if l[s] < lo + tol):
        return None, "rango con minimos iguales (trampa)"
    mitad = (lo + hi) / 2
    internos = [s for s in sl_ if m < s < n]                       # liquidez interna del impulso
    for q in range(b - 1, m - 1, -1):                              # bloques del mas cercano al mas profundo
        if not (c[q] < o[q] and q >= 1 and l[q] < l[q - 1]):       # vela contraria que tomo liquidez de la anterior
            continue
        prox, dist = float(max(o[q], c[q])), float(min(l[q], l[q + 1] if q + 1 < n else l[q]))
        if prox > mitad:                                           # debe estar en descuento
            continue
        if not any(l[r] > h[r - 2] for r in range(q + 1, min(b + 1, n)) if r >= 2):
            continue                                               # sin imbalance en el desplazamiento
        liq = [s for s in internos if l[s] > prox and s > q]       # liquidez antes del bloque
        if not liq:
            continue
        abajo = [s for s in internos + [m] if l[s] < dist]         # minimos iguales sin barrer bajo el bloque = trampa
        if any(abs(l[x] - l[y]) <= tol for i_, x in enumerate(abajo) for y in abajo[i_ + 1:]):
            continue
        sl_px = dist - 0.1 * a
        rr = (hi - prox) / (prox - sl_px) if prox > sl_px else 0
        t_hi = b + int(np.argmax(h[b:]))                           # el retroceso empieza en el maximo del impulso
        return {"q": q, "t_hi": t_hi, "entrada": prox, "dist": dist, "sl": sl_px, "tp": hi, "rr": rr, "lo": lo, "hi": hi,
                "bos": float(h[j]), "liq": float(max(l[s] for s in liq)), "liq_n": len(liq),
                "tocado": bool(l[t_hi + 1:].min() <= prox) if t_hi + 1 < n else False,
                "barrida": bool(l[max(liq):].min() < min(l[s] for s in liq)) if liq else False}, ""
    return None, "sin bloque válido tras la liquidez"


def _ct_diag(nombre, clave):
    return {"Estrategia": clave, "Activo": nombre, "Estado": "", "Sesgo 1H": "-", "Dir": "-", "Score": 0,
            "Confluencias": ""}


def _ct_espejo(s, bias):
    if bias == 1:
        return s
    return {k_: (-v if isinstance(v, float) else v) for k_, v in s.items()}


def evaluar_ct_bloque(nombre, tipo, df, d1, p, ahora, dd=None):
    """CAPITAL TRADING · bloque de M15: orden LIMITE en el bloque valido, stop tras el bloque, TP en la liquidez
    externa (maximo/minimo del impulso). Solo si el precio aun no ha tocado el bloque y el ratio es >= 1:2."""
    diag = _ct_diag(nombre, "CT_Bloque")
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 60:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    if _tf_min(df) != 15:
        diag["Estado"] = "Solo en 15m"
        return diag, None
    d = df.tail(VENTANA)
    s, bias, motivo = None, 1, ""
    for b_, dd_ in ((1, d), (-1, _flip(d))):
        s0, mot = _ct_bloque_long(dd_)
        if s0 and not s0["tocado"] and s0["rr"] >= CT["rr_min"]:
            s, bias = s0, b_
            break
        motivo = motivo or mot or ("ratio menor de 1:2" if s0 else "")
    if s is None:
        diag["Estado"] = f"Esperando setup ({motivo or 'bloque ya tocado'})"
        return diag, None
    rr = min(s["rr"], CT["rr_max"])
    s = _ct_espejo(s, bias)
    ent, sl = s["entrada"], s["sl"]
    tp = ent + (rr * abs(ent - sl)) * bias
    r = abs(ent - sl)
    riesgo_usd = p["banco"] * p["riesgo"] / 100
    tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, ent)
    lado = "COMPRA" if bias == 1 else "VENTA"
    diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
    return diag, {"estrategia": "Capital Trading · bloque M15", "activo": nombre, "tipo": tipo, "dir": diag["Dir"],
                  "bias": bias, "entrada": ent, "sl": sl, "tp1": tp, "tp2": None, "orden": "limite",
                  "espera": CT["espera"], "max_barras": 160, "riesgo_usd": riesgo_usd, "tamano": tam,
                  "tamano_txt": tam_txt,
                  "salida_txt": f"Orden: {lado} LIMIT en {fmt(ent)} (bloque válido). Stop: {fmt(sl)}. "
                                f"TP 1:{rr:.1f}: {fmt(tp)} (liquidez externa). Válida {CT['espera']} velas.",
                  "score": 1, "score_max": 1,
                  "confluencias": f"BOS con cuerpo en {fmt(s['bos'])} · {s['liq_n']} liquidez interna antes del "
                                  f"bloque · imbalance · bloque en descuento",
                  "kz": killzone_actual(ahora) or "-", "vela": d.index[-1],
                  "id": f"CTB|{nombre}|{diag['Dir']}|{d.index[s['q']]}"}


def evaluar_ct_confirma(nombre, tipo, df, d1, p, ahora, dd=None):
    """CAPITAL TRADING · confirmacion en M5: el precio barre la liquidez interna, llega al bloque de M15 y la
    ultima vela de M5 rompe CON CUERPO el ultimo maximo de M5 -> entrada a mercado, stop bajo el minimo del barrido,
    objetivo en la liquidez externa (>= 1:2)."""
    diag = _ct_diag(nombre, "CT_Confirma")
    if not mercado_abierto(tipo, ahora) or df is None or len(df) < 120:
        diag["Estado"] = "Mercado cerrado" if df is not None else "Sin datos"
        return diag, None
    if _tf_min(df) != 5:
        diag["Estado"] = "Solo en 5m"
        return diag, None
    d5 = df.tail(VENTANA * 3)
    m15 = remuestrear(d5, "15m")
    m15 = m15[m15.index + pd.Timedelta(minutes=15) <= d5.index[-1] + pd.Timedelta(minutes=5)]   # solo cerradas
    for bias, a5, a15 in ((1, d5, m15), (-1, _flip(d5), _flip(m15))):
        s, _ = _ct_bloque_long(a15)
        if s is None or not s["tocado"]:
            continue
        t_toque = a15.index[s["t_hi"] + 1:][a15["low"].to_numpy()[s["t_hi"] + 1:] <= s["entrada"]][0]
        tras = a5[a5.index >= t_toque]
        if len(tras) < 4 or tras["close"].min() < s["dist"] or len(tras) > 48:
            continue                                               # cerro bajo el bloque o el toque es viejo
        o5, h5, l5, c5 = (tras[x].to_numpy(float) for x in ("open", "high", "low", "close"))
        sh5, _ = swings(tras, 2)
        previos = [j for j in sh5 if j < len(c5) - 1]
        if not previos:
            continue
        nivel = h5[previos[-1]]
        if not (c5[-1] > nivel and c5[:-1][previos[-1] + 1:].max(initial=-np.inf) <= nivel and c5[-1] > o5[-1]):
            continue                                               # la ULTIMA vela de M5 rompe con cuerpo
        px = float(c5[-1])
        sl_f = float(l5.min()) - 0.1 * float(atr(a5).iloc[-1])
        r = px - sl_f
        if r <= 0 or (s["hi"] - px) / r < CT["rr_min"]:
            continue
        r_obj = min((s["hi"] - px) / r, CT["rr_max"])
        ent, sl, tp = (px, sl_f, px + r_obj * r) if bias == 1 else (-px, -sl_f, -(px + r_obj * r))
        riesgo_usd = p["banco"] * p["riesgo"] / 100
        tam, tam_txt = tamano(nombre, tipo, riesgo_usd, r, abs(ent))
        diag["Dir"], diag["Estado"] = ("LONG" if bias == 1 else "SHORT"), "🚨 SEÑAL"
        return diag, {"estrategia": "Capital Trading · confirmación M5", "activo": nombre, "tipo": tipo,
                      "dir": diag["Dir"], "bias": bias, "entrada": ent, "sl": sl, "tp1": tp, "tp2": None,
                      "tp_r": r_obj, "r1": round(r_obj, 1), "max_barras": 288, "riesgo_usd": riesgo_usd,
                      "tamano": tam, "tamano_txt": tam_txt, "score": 1, "score_max": 1,
                      "confluencias": f"bloque M15 tocado · ruptura con cuerpo en M5 de {fmt(nivel if bias == 1 else -nivel)}"
                                      f" · objetivo liquidez externa",
                      "kz": killzone_actual(ahora) or "-", "vela": d5.index[-1],
                      "id": f"CTC|{nombre}|{diag['Dir']}|{a15.index[s['q']]}"}
    diag["Estado"] = "Esperando toque del bloque M15 + ruptura con cuerpo en M5"
    return diag, None


ESTRATEGIAS = {"SMC": evaluar_smc, "Barrido": evaluar_barrido, "Tortugas": evaluar_tortugas,
               "Londres": evaluar_londres, "Setup91": evaluar_setup91, "ORB": evaluar_orb,
               "HolyGrail": evaluar_holygrail, "Gotobi": evaluar_gotobi, "VWAP": evaluar_vwap,
               "Ruido": evaluar_ruido, "HoraBTC": evaluar_hora_btc, "NocheOro": evaluar_noche_oro,
               "ORBRetest": evaluar_orb_retest, "AsiaSweep": evaluar_asia_sweep, "EMAVWAP": evaluar_ema_vwap,
               "ORB15": evaluar_orb15, "MaxHist": evaluar_max_hist, "Medias": evaluar_medias, "Gap": evaluar_gap,
               "DI_EMA": evaluar_di_ema, "DI_Ruptura": evaluar_di_ruptura, "DI_RSI": evaluar_di_rsi,
               "Judas": evaluar_judas, "RSI2": evaluar_rsi2, "Squeeze": evaluar_squeeze,
               "ZonaBOS": evaluar_zona_bos, "BOSFVG": evaluar_bos_fvg,
               "AuraPlus": evaluar_aura_plus, "BOSMercado": evaluar_bos_mercado,
               "CT_Bloque": evaluar_ct_bloque, "CT_Confirma": evaluar_ct_confirma}


def estrategias_de(nombre, p):
    propias = ESTRATEGIAS_ACTIVO.get(nombre, list(ESTRATEGIAS))
    return [e for e in p.get("estrategias", list(ESTRATEGIAS)) if e in propias]


def evaluar(nombre, tipo, df, d1, p, ahora, dd=None):
    """Corre las estrategias de ese mercado. Devuelve (diagnosticos por estrategia, lista de senales)."""
    diags, senales = {}, []
    for nm in estrategias_de(nombre, p):
        try:
            d, s = ESTRATEGIAS[nm](nombre, tipo, df, d1, p, ahora, dd)
        except Exception as e:
            d, s = {"Estrategia": nm, "Activo": nombre, "Estado": f"Error: {e}"}, None
        if s:
            s = viabilidad(s, p)
            if not s["viable"] and CUENTA["solo_operables"]:
                d = {**d, "Estado": "Señal descartada: " + s["aviso"]}
                s = None
        diags[nm] = d
        if s:
            s["clave"] = nm
            try:
                s["lectura"] = lectura_senal(s, df, d1)
            except Exception as e:
                s["lectura"] = {"veredicto": "NEUTRAL", "puntos": 0, "motivos": [f"lectura no disponible: {e}"]}
            senales.append(s)
    return diags, senales


def analizar(nombre, tf, p, ahora=None, cargar=obtener):
    """Analisis en vivo: descarga, quita la vela en formacion y evalua todas las estrategias."""
    ahora = _ts_utc(ahora if ahora is not None else datetime.now(UTC))
    meta = ACTIVOS[nombre]
    if p.get("solo_ganadoras"):
        p = dict(p, estrategias=GANADORAS.get((nombre, tf), []) + EXPERIMENTALES.get((nombre, tf), []))
        if not p["estrategias"]:
            return {}, []
    if not mercado_abierto(meta["tipo"], ahora):
        return {nm: {"Estrategia": nm, "Activo": nombre, "Estado": "Mercado cerrado"}
                for nm in estrategias_de(nombre, p)}, []
    df = solo_cerradas(cargar(nombre, tf), tf, ahora)
    d1 = solo_cerradas(cargar(nombre, "1h"), "1h", ahora)
    dd = solo_cerradas(cargar(nombre, "1d"), "1d", ahora) if {"Tortugas", "MaxHist"} & set(estrategias_de(nombre, p)) else None
    if df is not None and len(df) > 60:                 # detector de saltos anormales (cambio de contrato, hueco)
        tr = (df["high"] - df["low"]).tail(100)
        tfm = max(int(df.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
        salto = df["close"].diff().abs().tail(max(120 // tfm, 2)).max()   # solo las ultimas ~2 horas
        if tr.median() > 0 and salto > 7 * tr.median():
            msg = f"⚠️ Movimiento brusco ({fmt(salto)} en una vela): pausa de 2 h para no perseguir el pico"
            return {nm: {"Estrategia": nm, "Activo": nombre, "Estado": msg} for nm in estrategias_de(nombre, p)}, []
    diags, senales = evaluar(nombre, meta["tipo"], df, d1, p, ahora, dd)
    if senales and df is not None and len(df) > 20:   # freno de stops absurdos (> 4 ATR)
        rango = float((df["high"] - df["low"]).tail(100).median())   # mediana: no se infla con un salto
        diarias = ("Tortugas", "MaxHist", "HoraBTC", "NocheOro")
        malas = [s for s in senales if s.get("clave") not in diarias and rango > 0
                 and abs(s["entrada"] - s["sl"]) > 5 * rango]
        for s in malas:
            print(f"  ! {nombre} {s['estrategia']}: stop a {abs(s['entrada'] - s['sl']) / rango:.1f} velas medias, "
                  f"descartada", flush=True)
        senales = [s for s in senales if s not in malas]
    for s in senales:
        s["experimental"] = s.get("clave") in EXPERIMENTALES.get((nombre, tf), [])
        try:
            s["tm"] = maquina_del_tiempo(df, s)
        except Exception as e:
            print(f"  ! Maquina del tiempo {nombre}: {e}", flush=True)
    permitidos = {"sin_contradice": ("CONFIRMA", "NEUTRAL"), "solo_confirma": ("CONFIRMA",)}
    def _modo(s):
        return FILTRO_LECTURA.get((nombre, tf, s.get("clave")), CUENTA.get("filtro_estructura", "anotar"))
    if senales:
        fuera = [s for s in senales if _modo(s) in permitidos
                 and s.get("lectura", {}).get("veredicto") not in permitidos[_modo(s)]]
        for s in fuera:
            print(f"  🔮 {nombre} {s['estrategia']}: descartada por lectura ({s['lectura']['veredicto']})", flush=True)
        senales = [s for s in senales if s not in fuera]
    if senales and CUENTA.get("filtro_noticias"):
        e = noticia_cercana(nombre, ahora)
        if e is not None:
            aviso = f"Bloqueada por noticia: {e['moneda']} {e['titulo']} ({e['t'].tz_convert(NY):%H:%M} NY)"
            for d in diags.values():
                if d.get("Estado") == "🚨 SEÑAL":
                    d["Estado"] = aviso
            print(f"  ! {nombre}: {aviso}", flush=True)
            senales = []
    return diags, senales


def _nota_noticias(nombre, horas=3):
    try:
        ahora = pd.Timestamp.now("UTC")
        ev = [e for e in calendario() if e["moneda"] in MONEDAS.get(nombre, ["USD"])
              and timedelta(0) <= e["t"] - ahora <= timedelta(hours=horas)]
        if ev:
            e = min(ev, key=lambda x: x["t"])
            return f"\n📰 Ojo: {e['moneda']} {e['titulo']} a las {e['t'].tz_convert(NY):%H:%M} NY. Cierra o protege antes."
    except Exception:
        pass
    return ""


VERSION_BOT = "v8 · todas las alertas con imagen"


def etiqueta_prueba(s):
    peso = s.get("peso")
    if peso is None:
        peso = peso_estrategia(s.get("clave"), s["activo"], s.get("tf"))
    return {3: "✅ PROBADA a 2 años en este mercado", 2: "🧪 EXPERIMENTAL (positiva a 2 años, sin todas las pruebas)"} \
        .get(peso, "⚠️ SIN VENTAJA PROBADA (en medición en vivo)")


def texto_linea_obs(s, tf):
    """Una linea compacta para las senales que solo son de observacion."""
    etq = {3: "✅", 2: "🧪"}.get(s.get("peso"), "⚠️")
    tp = fmt(s["tp1"]) if s.get("tp1") is not None else "salida propia"
    return (f"{etq} {s['activo']} {tf} · {s['estrategia']} · {s['dir']} · entrada {fmt(s['entrada'])} · "
            f"SL {fmt(s['sl'])} · TP {tp} · {s.get('motivo_obs') or '-'}")


def texto_alerta_corto(s, tf):
    """Mensaje RESUMIDO (igual que Ballena EMAs): direccion, mercado y TF · estrategia, confianza y nivel ·
    entrada · stop · objetivos. Los avisos de cartera, si los hay, van en una linea mas."""
    compra = s["dir"] == "LONG"
    minutos = TF_MIN[tf]
    hora = pd.Timestamp(s["vela"]).tz_convert(NY) + pd.Timedelta(minutes=minutos)
    lado = "COMPRA" if compra else "VENTA"
    if s.get("orden") == "limite":
        entrada = f"{fmt(s['entrada'])} (orden {lado} LÍMITE)"
    elif s.get("orden") in ("stop", "stop_tp"):
        entrada = f"{fmt(s['entrada'])} (orden {lado} STOP)"
    else:
        entrada = f"{fmt(s['entrada'])} ({hora:%H:%M} NY)"
    if s.get("tp1") is not None:
        tps = f"✅ TP1: {fmt(s['tp1'])}" + (f" · TP2: {fmt(s['tp2'])}" if s.get("tp2") is not None else "")
    else:
        tps = "✅ Salida: según la estrategia"
    etq = etiqueta_prueba(s).split(" (")[0].replace(" en este mercado", "")
    nivel = f" · nivel {letra_nivel(s['puntaje'])}" if s.get("puntaje") is not None else ""
    avisos = "".join("\n" + a for a in s.get("avisos", []))
    return (f"🚨 {'🟢' if compra else '🔴'} {lado} {s['activo']} · {minutos}M\n"
            f"📐 {s['estrategia']} · {etq}{nivel}\n"
            f"🎯 Entrada: {entrada}\n"
            f"🛑 SL: {fmt(s['sl'])}\n"
            f"{tps}{avisos}")


def texto_alerta(s, tf):
    if CUENTA.get("formato") == "corto":
        return texto_alerta_corto(s, tf)
    ic = "🟢 LONG" if s["dir"] == "LONG" else "🔴 SHORT"
    hora = pd.Timestamp(s["vela"]).tz_convert(NY) + pd.Timedelta(minutes=TF_MIN[tf])
    if s.get("puntaje") is not None:
        niv, riesgo = nivel_comite(s["puntaje"])
        rr = ratio_rr(s)
        votos_txt = f" ({s['puntaje']:+d} votos)" if CUENTA.get("modo") in ("comite", "todas") else ""
        nivel = (f"{etiqueta_prueba(s)}\n{niv}{votos_txt} · sugerido: {riesgo}"
                 + (f" · ratio 1:{rr:.1f}" if rr else "")
                 + "\n🗳️ " + " · ".join(s.get("votos", [])[:6]) + "\n")
    else:
        nivel = ("🧪 NIVEL B · experimental (positiva a 2 años, sin pasar todas las pruebas: tamaño mínimo)\n"
                 if s.get("experimental") else "🅰️ NIVEL A · robusta a 2 años\n")
    conf = "" if s.get("puntaje") is not None else (f"⭐ CONFLUENCIA: {len(s['confluye']) + 1} estrategias de acuerdo "
            f"({', '.join([s['estrategia']] + s['confluye'])})\n" if s.get("confluye") else "")
    avisos = "".join(a + "\n" for a in s.get("avisos", []))
    return (avisos + conf + nivel
            + f"{ic} {s['activo']} ({tf}) · {s['estrategia']}\n"
            f"Entrada: {fmt(s['entrada'])}\nSL: {fmt(s['sl'])}\n"
            + (f"{s['salida_txt']}\n" if s.get("salida_txt") else
               f"TP1 ({s.get('r1', 2):g}R): {fmt(s['tp1'])}\n"
               + (f"TP2 (3R): {fmt(s['tp2'])}\n" if s.get("tp2") is not None else ""))
            + f"Riesgo: ${s['riesgo_usd']:.2f} | Tamaño: {s['tamano_txt']}\n"
            f"Score: {s['score']}/{s['score_max']} ({s['confluencias']})\n"
            f"Killzone: {s['kz']} | Vela cerrada: {hora:%a %H:%M} NY"
            + (f"\n{s['aviso']}" if s.get("aviso") else "") + texto_lectura(s.get("lectura")) + texto_tm(s.get("tm"))
            + _nota_noticias(s["activo"]) + f"\n🤖 Bot Pro {VERSION_BOT}")


# ================================================================= ESTADO / ANTI-SPAM
class Estado:
    """Memoria persistente en JSON (sirve para el panel, el bucle 24/7 y GitHub Actions)."""

    def __init__(self, ruta="estado.json"):
        self.ruta = ruta
        self.cola = []
        self.d = {"enviadas": {}, "ids": [], "log": []}
        try:
            with open(ruta, encoding="utf-8") as f:
                self.d.update(json.load(f))
        except Exception:
            pass

    def guardar(self):
        self.d["ids"] = self.d["ids"][-500:]
        self.d["log"] = self.d["log"][-200:]
        tmp = self.ruta + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.d, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.ruta)

    agrupar = False        # True = las alertas esperan en la cola y salen juntas con vaciar_cola()

    @staticmethod
    def _clave(s, tf):
        return f"{s['estrategia']}|{s['activo']}|{s['dir']}|{tf}"

    def es_nueva(self, s, tf):
        """Nunca dos veces el mismo setup y una alerta por estrategia+activo+direccion cada CUENTA['pausa_min']."""
        k = self._clave(s, tf)
        en_cola = any(x["s"]["id"] == s["id"] or self._clave(x["s"], x["tf"]) == k for x in getattr(self, "cola", []))
        return not (en_cola or s["id"] in self.d["ids"]
                    or time.time() - self.d["enviadas"].get(k, 0) < CUENTA.get("pausa_min", 60) * 60)

    def _confirmar(self, s, tf, ok, msg):
        if ok:
            self.d["enviadas"][self._clave(s, tf)] = time.time()
            self.d["ids"].append(s["id"])
        self.d["log"].append({"Hora NY": f"{datetime.now(NY):%d/%m %H:%M}", "TF": tf, "Estrategia": s["estrategia"],
                              "Activo": s["activo"], "Dir": s["dir"], "Entrada": fmt(s["entrada"]),
                              "SL": fmt(s["sl"]), "TP1": fmt(s["tp1"]) if s.get("tp1") else "canal",
                              "Score": f"{s['score']}/{s['score_max']}", "Nivel": s.get("nivel", "-"),
                              "Telegram": "OK" if ok else msg})

    def _registrar(self, s, tf):
        try:
            if s.get("registrar", True):
                registrar_senal(self, s, tf)          # el diario en vivo la seguira hasta su cierre
                return True
        except Exception as e:
            print(f"  ! No se pudo registrar en el diario: {e}", flush=True)
        return False

    def procesar(self, s, tf, enviar=True):
        """Envia (o deja en la cola si agrupar=True) una alerta nueva. El cooldown solo se activa si Telegram
        confirmo el envio. En la cola la senal se registra ya, para que los cupos de la cartera la cuenten."""
        if not self.es_nueva(s, tf):
            return False
        if self.agrupar and enviar:
            self.cola = getattr(self, "cola", [])
            self.cola.append({"s": s, "tf": tf, "registrada": self._registrar(s, tf)})
            return True
        ok, msg = enviar_telegram(texto_alerta(s, tf)) if enviar else (False, "Envio desactivado")
        if not ok and enviar:
            print(f"  ! Alerta NO enviada ({s['activo']} {s['estrategia']}): {explicar_error_telegram(msg)}",
                  flush=True)
        if ok:
            self._registrar(s, tf)
        self._confirmar(s, tf, ok, msg)
        self.guardar()
        return ok

    def vaciar_cola(self, cabecera=None):
        """Manda la cola del escaneo:
          - cada alerta OPERABLE: foto del grafico con entrada/stop/objetivo + su texto (si imagen_alertas)
          - las de OBSERVACION (modo todas): una lista compacta en el menor numero de mensajes
        Si un envio falla, esas senales se borran del diario y podran volver a enviarse."""
        cola, self.cola = getattr(self, "cola", []), []
        if not cola:
            return 0
        llenas = [x for x in cola if not x["s"].get("compacta")]
        compactas = [x for x in cola if x["s"].get("compacta")]
        enviadas = 0

        def _resultado(grupo, ok, msg):
            if not ok:
                print(f"  ! {len(grupo)} alertas NO enviadas: {explicar_error_telegram(msg)}", flush=True)
                ids = {x["s"]["id"] for x in grupo if x["registrada"]}
                self.d["abiertas"] = [o for o in self.d.get("abiertas", []) if o.get("id") not in ids]
            for x in grupo:
                self._confirmar(x["s"], x["tf"], ok, msg)
            return len(grupo) if ok else 0

        if llenas and CUENTA.get("imagen_alertas", True):
            for x in llenas:                               # una foto + texto por alerta operable
                txt = texto_alerta(x["s"], x["tf"])
                png = imagen_alerta(x["s"], x["tf"])
                ok, msg = (enviar_foto(png, txt) if png else enviar_telegram(txt))
                enviadas += _resultado([x], ok, msg)
        elif llenas:
            cab = cabecera or (f"🚨 {len(llenas)} señal{'es' if len(llenas) > 1 else ''} nueva"
                               f"{'s' if len(llenas) > 1 else ''} · {datetime.now(NY):%a %H:%M} NY")
            sep = "\n\n━━━━━━━━━━\n\n"
            lotes, actual, largo = [], [], len(cab)
            for x in llenas:
                x["txt"] = texto_alerta(x["s"], x["tf"])
                if actual and largo + len(sep) + len(x["txt"]) > TG_MAX:
                    lotes.append(actual)
                    actual, largo = [], len(cab)
                actual.append(x)
                largo += len(sep) + len(x["txt"])
            lotes.append(actual)
            for i_, lote in enumerate(lotes):
                pie = f" ({i_ + 1}/{len(lotes)})" if len(lotes) > 1 else ""
                ok, msg = enviar_telegram(cab + pie + sep + sep.join(x["txt"] for x in lote))
                enviadas += _resultado(lote, ok, msg)
        if compactas:                                      # lista 👀 de observacion
            cab = (f"👀 {len(compactas)} señales en observación · {datetime.now(NY):%a %H:%M} NY\n"
                   f"(no operar: nivel C, ratio bajo o sin hueco en la cartera · ✅ probada · 🧪 experimental · "
                   f"⚠️ sin ventaja probada)")
            lotes, actual, largo = [], [], len(cab)
            for x in compactas:
                x["txt"] = texto_linea_obs(x["s"], x["tf"])
                if actual and largo + len(x["txt"]) + 1 > TG_MAX:
                    lotes.append(actual)
                    actual, largo = [], len(cab)
                actual.append(x)
                largo += len(x["txt"]) + 1
            lotes.append(actual)
            for lote in lotes:
                if CUENTA.get("solo_senales"):           # solo senales operables: la observacion no se envia
                    _resultado(lote, True, "Omitido (solo señales)")
                    continue
                ok, msg = enviar_telegram(cab + "\n" + "\n".join(x["txt"] for x in lote))
                enviadas += _resultado(lote, ok, msg)
        self.guardar()
        return enviadas

    def observar(self, s, tf, motivo):
        """Senal que NO se envia sola (nivel C, ratio bajo, cupo lleno...): va al resumen diario de observacion."""
        if s["id"] in self.d.setdefault("ids_obs", []):
            return False
        self.d["ids_obs"] = (self.d["ids_obs"] + [s["id"]])[-500:]
        rr = ratio_rr(s)
        self.d.setdefault("observadas", []).append(
            {"t": f"{datetime.now(NY):%Y-%m-%d %H:%M}", "activo": s["activo"], "tf": tf, "estrategia": s["estrategia"],
             "dir": s["dir"], "puntaje": s.get("puntaje"), "rr": round(rr, 2) if rr else None, "motivo": motivo})
        self.d["observadas"] = self.d["observadas"][-300:]
        return True


# ================================================================= BACKTEST
COSTE_DEFAULT = {"cripto": 0.10, "forex": 0.01, "oro": 0.02, "indice": 0.01}   # % por lado: AJUSTALO


def simular(o, h, l, c, k, d, sl, gestion, max_barras, s=None, canal_lo=None, canal_hi=None):
    """Simula una operacion desde la vela k (entrada a la apertura). Devuelve (R bruto, idx salida, motivo).
    s['salida']=='canal' -> Tortugas: stop que solo se acerca, en el minimo/maximo de 10 dias.
    s['tp_r']            -> objetivo unico a ese multiplo de R (Ruptura de Londres: 1.5R)."""
    s = s or {}
    e = o[k]
    riesgo = (e - sl) * d
    if riesgo <= 0:
        return None
    tp1, tp2 = e + d * 2 * riesgo, e + d * 3 * riesgo
    objetivo = {"tp1": tp1, "tp2": tp2, "parcial": tp1}[gestion]
    if s.get("tp_r"):
        gestion, objetivo = "unico", e + d * s["tp_r"] * riesgo
    canal = s.get("salida") == "canal" and canal_lo is not None
    if canal:
        gestion, objetivo = "canal", (np.inf if d == 1 else -np.inf)
    stop, resto, r_acum = sl, 1.0, 0.0
    fin = min(k + max_barras, len(c))
    for b in range(k, fin):
        if canal:
            nivel = canal_lo[b] if d == 1 else canal_hi[b]
            if np.isfinite(nivel):
                stop = max(stop, nivel) if d == 1 else min(stop, nivel)
        toca_sl = (l[b] <= stop) if d == 1 else (h[b] >= stop)
        toca_tp = (h[b] >= objetivo) if d == 1 else (l[b] <= objetivo)
        if toca_sl:                                     # conservador: SL primero
            motivo = "BE" if stop == e else ("Canal 10d" if canal and stop != sl else "SL")
            return r_acum + resto * (stop - e) * d / riesgo, b, motivo
        if toca_tp:
            if gestion == "parcial" and resto == 1.0:
                r_acum, resto, stop, objetivo = 0.5 * 2, 0.5, e, tp2
                continue
            return r_acum + resto * (objetivo - e) * d / riesgo, b, "TP"
    b = fin - 1
    return r_acum + resto * (c[b] - e) * d / riesgo, b, "Tiempo"


def backtest_activo(nombre, tipo, df, tf, p, ctx_tf="1h", gestion="parcial", coste_pct=None,
                    max_barras=None, progreso=None, votos=None):
    """Recorre df vela a vela con la MISMA funcion evaluar() del modo en vivo.
    El contexto se construye remuestreando df (solo velas de contexto ya cerradas).
    Si se pasa la lista 'votos', guarda TODAS las senales de cada vela (aunque no se operen): son los votos
    del comite para puntuar despues cada operacion (ver puntuar_comite)."""
    coste_pct = COSTE_DEFAULT[tipo] if coste_pct is None else coste_pct
    max_barras = max_barras or int(24 * 60 / TF_MIN[tf])
    df = df.sort_index()
    df = df[~df.index.duplicated()]
    ctx = remuestrear(df, ctx_tf)
    ctx_cierre = ctx.index + pd.Timedelta(minutes=TF_MIN[ctx_tf])
    dia = remuestrear(df, "1d")
    dia_cierre = dia.index + pd.Timedelta(days=1)
    # canal de salida de las Tortugas: minimo/maximo de los 10 dias COMPLETOS previos a cada vela
    nd_vela = dia_cierre.searchsorted(df.index, side="right")
    lo10 = np.r_[np.nan, dia["low"].rolling(10).min().to_numpy()][nd_vela]
    hi10 = np.r_[np.nan, dia["high"].rolling(10).max().to_numpy()][nd_vela]
    o, h, l, c = (df[x].to_numpy() for x in ("open", "high", "low", "close"))
    ema9 = df["close"].ewm(span=9, adjust=False).mean().to_numpy()
    paso = pd.Timedelta(minutes=TF_MIN[tf])
    ops, ultimo, ids, libre = [], {}, set(), {}
    n = len(df)
    inicio = max(VENTANA, 150)
    for idx in range(inicio, n - 1):
        if progreso and idx % 200 == 0:
            progreso((idx - inicio) / max(n - 1 - inicio, 1))
        ahora = df.index[idx] + paso
        nc = int(ctx_cierre.searchsorted(ahora, side="right"))
        if nc < 60:
            continue
        nd = int(dia_cierre.searchsorted(ahora, side="right"))
        _, senales = evaluar(nombre, tipo, df.iloc[idx - VENTANA + 1: idx + 1],
                             ctx.iloc[max(0, nc - VENTANA_CTX): nc], p, ahora, dia.iloc[max(0, nd - 260): nd])
        if votos is not None:
            for s in senales:
                votos.append({"t": ahora, "estrategia": s["estrategia"], "bias": int(s["bias"])})
        for s in senales:
            clave = f"{s['estrategia']}|{s['dir']}"
            if idx < libre.get(s["estrategia"], 0):          # una posicion a la vez por estrategia
                continue
            if s["id"] in ids or (ahora - ultimo.get(clave, pd.Timestamp(0, tz="UTC"))) < \
                    pd.Timedelta(hours=COOLDOWN_H):
                continue
            mb = max_barras * 60 if s.get("salida") == "canal" else max_barras   # Tortugas: hasta 60 dias
            mb = s.get("max_barras") or mb                    # ORB / Gotobi: salida por tiempo propia
            if s.get("orden") == "ruido":                     # Noise Area: stop dinamico cada 30 min
                r = simular_ruido(df, idx + 1, s, paso)
                if r is None:
                    continue
                r_bruto, salida, motivo, e_px = r
            elif s.get("orden") == "limite":                    # Judas: orden limite en el 50% del FVG
                r = simular_limite(o, h, l, c, idx + 1, s["bias"], s["entrada"], s["sl"], s["tp1"],
                                   s.get("espera", 12), mb)
                if r is None:
                    continue
                r_bruto, salida, motivo, e_px = r
            elif s.get("orden") == "stop_tp":                   # Holy Grail: orden stop con TP fijo
                r = simular_stop(o, h, l, c, idx + 1, s["bias"], s["entrada"], s["sl"], s["tp1"], mb)
                if r is None:
                    continue
                r_bruto, salida, motivo, e_px = r
            elif s.get("orden") == "stop":                      # Setup 9.1: orden stop pendiente
                r = simular_91(o, h, l, c, ema9, idx + 1, s["bias"], s["entrada"], s["sl"], mb)
                if r is None:
                    continue
                r_bruto, salida, motivo, e_px = r
            else:
                r = simular(o, h, l, c, idx + 1, s["bias"], s["sl"], gestion, mb, s, lo10, hi10)
                if r is None:
                    continue
                (r_bruto, salida, motivo), e_px = r, o[idx + 1]
            riesgo_px = abs(e_px - s["sl"])
            r_coste = 2 * coste_pct / 100 * e_px / riesgo_px
            ultimo[clave] = ahora
            ids.add(s["id"])
            ops.append({"estrategia": s["estrategia"], "activo": nombre,
                        "senal_NY": ahora.tz_convert(NY).strftime("%Y-%m-%d %H:%M"), "dir": s["dir"],
                        "score": s["score"], "confluencias": s["confluencias"], "killzone": s["kz"],
                        "entrada": e_px, "sl": s["sl"],
                        "salida_NY": (df.index[salida] + paso).tz_convert(NY).strftime("%Y-%m-%d %H:%M"),
                        "motivo": motivo, "R_bruto": round(r_bruto, 3), "coste_R": round(r_coste, 3),
                        "R": round(r_bruto - r_coste, 3), "barras": salida - idx,
                        "lectura": (s.get("lectura") or {}).get("veredicto", "-"),
                        "lectura_pts": (s.get("lectura") or {}).get("puntos", 0),
                        "clave": s.get("clave"), "bias": int(s["bias"]), "t_utc": ahora.isoformat(),
                        "salida_utc": (df.index[salida] + paso).isoformat(),
                        "rr": round(ratio_rr(s), 3) if ratio_rr(s) else None})
            libre[s["estrategia"]] = salida + 1
    if progreso:
        progreso(1.0)
    return pd.DataFrame(ops)


def metricas(ops, riesgo_pct=2.0):
    if ops is None or ops.empty:
        return {"Operaciones": 0}
    R = ops["R"].to_numpy()
    eq_R = np.r_[0, np.cumsum(R)]
    dd_R = float((np.maximum.accumulate(eq_R) - eq_R).max())
    eq = np.r_[1.0, np.cumprod(1 + riesgo_pct / 100 * R)]
    dd_pct = float(((np.maximum.accumulate(eq) - eq) / np.maximum.accumulate(eq)).max() * 100)
    gan, per = R[R > 0].sum(), -R[R < 0].sum()
    racha = max((len(x) for x in "".join("L" if r < 0 else "W" for r in R).split("W")), default=0)
    return {"Operaciones": len(R), "Winrate %": round(100 * (R > 0).mean(), 1),
            "R promedio": round(R.mean(), 3), "R total": round(R.sum(), 2),
            "Profit factor": round(gan / per, 2) if per > 0 else float("inf"),
            "Max DD (R)": round(dd_R, 2), "Max DD %": round(dd_pct, 1),
            "Retorno %": round((eq[-1] - 1) * 100, 1), "Peor racha": racha}


def desglose(ops, col):
    if ops is None or ops.empty:
        return pd.DataFrame()
    g = ops.groupby(col)["R"]
    return pd.DataFrame({"ops": g.size(), "winrate %": g.apply(lambda r: (r > 0).mean() * 100).round(1),
                         "R prom": g.mean().round(3), "R total": g.sum().round(2)})


# ================================================================= BACKTEST DEL COMITE (v6)
def puntuar_comite(ops, votos, activo, tf):
    """Da a cada operacion del backtest su puntaje de comite con las MISMAS reglas que en vivo (votar):
    peso propio + 1 por aliado en la misma vela y direccion + lectura (+1/-1) - 2 si hay voto contrario.
    La maquina del tiempo no vota aqui (con deriva neutra su voto es ~0). 'puntaje_sin_peso' quita el peso
    propio para ver si los votos ayudan por si solos (el peso sale de estos mismos backtests)."""
    if ops is None or ops.empty:
        return ops
    por_t = {}
    for v in votos:
        por_t.setdefault(pd.Timestamp(v["t"]).isoformat(), []).append(v)
    filas = []
    for _, op in ops.iterrows():
        vs = por_t.get(op["t_utc"], [])
        aliados = sorted({v["estrategia"] for v in vs if v["bias"] == op["bias"] and v["estrategia"] != op["estrategia"]})
        contraria = any(v["bias"] == -op["bias"] for v in vs)
        peso = peso_estrategia(op.get("clave"), activo, tf)
        lect = {"CONFIRMA": COMITE["lectura"], "CONTRADICE": -COMITE["lectura"]}.get(op.get("lectura"), 0)
        sin_peso = COMITE["aliado"] * len(aliados) + lect + (COMITE["conflicto"] if contraria else 0)
        filas.append({"peso": peso, "aliados": len(aliados), "contraria": contraria,
                      "puntaje": peso + sin_peso, "puntaje_sin_peso": sin_peso,
                      "nivel": letra_nivel(peso + sin_peso)})
    return pd.concat([ops.reset_index(drop=True), pd.DataFrame(filas)], axis=1)


def tabla_robustez(ops, col):
    """Por cada valor de 'col': operaciones, aciertos, R medio, PF, con costes x2 y por mitades del periodo."""
    filas = []
    for k, g in ops.groupby(col):
        g = g.sort_values("t_utc" if "t_utc" in g else "senal_NY")
        R = g["R"].to_numpy(dtype=float)
        gan, per = R[R > 0].sum(), -R[R < 0].sum()
        mitad = len(g) // 2
        x2 = (g["R_bruto"] - 2 * g["coste_R"]).mean() if {"R_bruto", "coste_R"} <= set(g) else np.nan
        filas.append({col: k, "Ops": len(g), "Aciertos%": round(100 * (R > 0).mean(), 1),
                      "R prom": round(R.mean(), 3), "R total": round(R.sum(), 1),
                      "PF": round(gan / per, 2) if per > 0 else np.inf, "Costes x2": round(x2, 3),
                      "1a mitad": round(R[:mitad].mean(), 3) if mitad else np.nan,
                      "2a mitad": round(R[mitad:].mean(), 3)})
    return pd.DataFrame(filas)


def simular_cartera(ops):
    """Reproduce la cartera v6 sobre las operaciones del backtest de TODOS los mercados juntos, en orden de
    tiempo: nivel C fuera, ratio minimo, una por mercado, cupos por nivel, tope de riesgo total y exposicion.
    Cada operacion aceptada gana/pierde R x riesgo% de su nivel. Devuelve (resumen, operaciones tomadas)."""
    ops = ops.sort_values("t_utc").reset_index(drop=True)
    abiertas, tomadas, rechazo = [], [], {}
    for _, op in ops.iterrows():
        t = op["t_utc"]
        abiertas = [o for o in abiertas if o["salida_utc"] > t]
        motivo = None
        nivel = op["nivel"]
        rr = op.get("rr")
        riesgo = CUENTA["riesgo_nivel"].get(nivel, 0)
        expo = exposicion(op["activo"], int(op["bias"]))
        if nivel == "C":
            motivo = "nivel C"
        elif rr is not None and not pd.isna(rr) and rr < CUENTA.get("rr_min", 0) - 1e-9:
            motivo = "ratio bajo"
        elif len(abiertas) >= CUENTA.get("max_abiertas", 15):
            motivo = "cartera llena"
        elif CUENTA.get("una_por_mercado", True) and any(o["activo"] == op["activo"] for o in abiertas):
            motivo = "ya abierta en el mercado"
        elif sum(o["nivel"] == nivel for o in abiertas) >= CUENTA.get("cupos", {}).get(nivel, 99):
            motivo = "cupo del nivel"
        elif sum(o["riesgo"] for o in abiertas) + riesgo > CUENTA.get("riesgo_total_max_pct", 1e9) + 1e-9:
            motivo = "tope de riesgo total"
        elif CUENTA.get("max_por_exposicion") and any(
                sum(e in o["expo"] for o in abiertas) >= CUENTA["max_por_exposicion"] for e in expo):
            motivo = "exposicion repetida"
        if motivo:
            rechazo[motivo] = rechazo.get(motivo, 0) + 1
            continue
        abiertas.append({"activo": op["activo"], "nivel": nivel, "riesgo": riesgo, "expo": expo,
                         "salida_utc": op["salida_utc"]})
        tomadas.append({**op.to_dict(), "riesgo_pct": riesgo, "pnl_pct": op["R"] * riesgo})
    tm = pd.DataFrame(tomadas)
    if tm.empty:
        return {"Operaciones": 0, "Rechazadas": rechazo}, tm
    tm = tm.sort_values("salida_utc").reset_index(drop=True)
    eq = np.r_[0, np.cumsum(tm["pnl_pct"].to_numpy())]
    dd = float((eq - np.maximum.accumulate(eq)).min())
    comp = np.r_[1, np.cumprod(1 + tm["pnl_pct"].to_numpy() / 100)]
    dd_comp = float(((comp - np.maximum.accumulate(comp)) / np.maximum.accumulate(comp)).min() * 100)
    mes = tm["salida_utc"].str[:7]
    por_mes = tm.groupby(mes)["pnl_pct"].sum()
    mitad = len(tm) // 2
    res = {"Operaciones": len(tm), "Aciertos%": round(100 * (tm["R"] > 0).mean(), 1),
           "R prom": round(tm["R"].mean(), 3), "Retorno % (suma)": round(eq[-1], 1),
           "Retorno % (compuesto)": round(100 * (comp[-1] - 1), 1), "Max DD % (suma)": round(dd, 1),
           "Max DD % (compuesto)": round(dd_comp, 1), "Meses +": f"{(por_mes > 0).sum()}/{len(por_mes)}",
           "Peor mes %": round(por_mes.min(), 1), "Mejor mes %": round(por_mes.max(), 1),
           "Retorno 1a mitad %": round(tm["pnl_pct"].iloc[:mitad].sum(), 1),
           "Retorno 2a mitad %": round(tm["pnl_pct"].iloc[mitad:].sum(), 1), "Rechazadas": rechazo}
    return res, tm


def informe_comite(ops):
    """Texto del backtest del comite: ¿un A+ gana mas que un B? ¿y la cartera v6 completa?"""
    orden = {"A+": 0, "A": 1, "B": 2, "C": 3}
    niv = tabla_robustez(ops, "nivel")
    niv = niv.sort_values("nivel", key=lambda s: s.map(orden))
    sp = ops.assign(votos=ops["puntaje_sin_peso"].clip(-2, 3)).pipe(tabla_robustez, "votos")
    cart, _ = simular_cartera(ops)
    lin = ["=== COMITE · resultado por NIVEL (todas las senales, sin limites de cartera) ===", niv.to_string(index=False),
           "\n=== Solo los VOTOS (sin el peso propio, que sale de estos mismos backtests) ===", sp.to_string(index=False),
           "\n=== CARTERA v6 (cupos, tope de riesgo, exposicion, ratio minimo) ==="]
    lin += [f"{k}: {v}" for k, v in cart.items()]
    return "\n".join(lin), niv, sp, cart


def correr_backtest(a, p):
    os.makedirs(a.salida, exist_ok=True)
    trabajos = []
    if a.csv:
        d = pd.read_csv(a.csv, index_col=0, parse_dates=True)
        d.columns = [x.lower() for x in d.columns]
        if "volume" not in d:
            d["volume"] = 0.0
        idx = pd.to_datetime(d.index.astype(str), utc=False, format="mixed")
        if getattr(idx, "tz", None) is None:
            try:
                idx = idx.tz_localize(a.csv_tz)
            except TypeError:                      # mezcla de zonas: normalizar a UTC
                idx = pd.to_datetime(d.index.astype(str), utc=True, format="mixed")
        d.index = idx.tz_convert("UTC")
        trabajos.append((a.nombre, a.tipo, d[["open", "high", "low", "close", "volume"]].astype(float)))
    for nm in a.activos or ([] if a.csv else list(ACTIVOS)):
        desde = a.desde or (pd.Timestamp.now("UTC") - pd.Timedelta(days=58)).strftime("%Y-%m-%d")
        print(f"Descargando {nm} {a.tf} desde {desde}...", flush=True)
        d = historico(nm, a.tf, desde, a.hasta)
        if d is None or len(d) < 500:
            print(f"  ! Sin datos suficientes para {nm}")
            continue
        trabajos.append((nm, ACTIVOS[nm]["tipo"], d))
    resumen, todas = [], []
    for nm, tipo, d in trabajos:
        t0 = time.time()
        print(f"\n=== {nm} ({tipo}) {a.tf}/{a.ctx} · {len(d)} velas · "
              f"{d.index[0]:%Y-%m-%d} -> {d.index[-1]:%Y-%m-%d}", flush=True)
        votos = [] if getattr(a, "comite", False) else None
        ops = backtest_activo(nm, tipo, d, a.tf, p, a.ctx, a.gestion, a.coste, votos=votos)
        if ops.empty:
            print("Sin operaciones.")
            continue
        if votos is not None:
            ops = puntuar_comite(ops, votos, nm, a.tf)
            print(f"  🗳️ {len(votos)} votos en {ops['t_utc'].nunique()} velas con operacion", flush=True)
        todas.append(ops)
        for est, g in ops.groupby("estrategia"):
            m = metricas(g, p["riesgo"])
            resumen.append({"Estrategia": est, "Activo": nm, **m})
            print(f"\n--- {est}\n" + pd.Series(m).to_string())
            print("Por score:\n" + desglose(g, "score").to_string())
            print("Por killzone:\n" + desglose(g, "killzone").to_string())
        print(f"({time.time() - t0:.0f}s)")
    if todas:
        allops = pd.concat(todas, ignore_index=True)
        allops.to_csv(os.path.join(a.salida, "operaciones.csv"), index=False)
        pd.DataFrame(resumen).to_csv(os.path.join(a.salida, "resumen.csv"), index=False)
        if getattr(a, "comite", False):
            txt, *_ = informe_comite(allops)
            print("\n" + txt)
        print("\n=== RESUMEN ===\n" + pd.DataFrame(resumen).to_string(index=False))
        print(f"\nCSV guardados en {a.salida}/")


# ================================================================= DIARIO EN VIVO + FRENO DE RIESGO
# El bot sigue cada senal que envia (como si se hubiera tomado) con las MISMAS reglas del backtest,
# registra el resultado en R y aplica dos protecciones:
#   - Freno diario: si el dia acumula <= -3R o hay 4 perdidas seguidas, pausa las alertas hasta manana (NY).
#   - Apagado de estrategias: con 20+ operaciones en vivo y promedio < -0,2R, la estrategia se desactiva sola.
FRENO = {"max_perdida_dia_R": -3.0, "max_racha_perdidas": 4, "min_ops_apagado": 20, "r_min_apagado": -0.2}
_CAMPOS_SEG = ("estrategia", "activo", "tipo", "dir", "bias", "entrada", "sl", "tp1", "tp_r", "orden", "espera",
               "max_barras", "salida", "id")


def registrar_senal(estado, s, tf):
    """Guarda la senal enviada para seguirla hasta su cierre."""
    op = {k: s.get(k) for k in _CAMPOS_SEG}
    op["tf"], op["t"] = tf, str(pd.Timestamp(s["vela"]) + pd.Timedelta(minutes=TF_MIN[tf]))
    op["enviada"] = f"{datetime.now(NY):%Y-%m-%d %H:%M}"
    op["lectura"] = (s.get("lectura") or {}).get("veredicto", "-")
    op["maquina"] = veredicto_tm(s.get("tm"))
    op["nivel"] = s.get("nivel")
    op["riesgo_pct"] = s.get("riesgo_pct")
    op["exposicion"] = list(exposicion(s["activo"], int(s["bias"])) or []) or None
    op["operable"] = bool(s.get("operable", True))
    estado.d.setdefault("abiertas", []).append(op)


def resultado_senal(op, cargar=obtener, ahora=None):
    """Evalua una senal abierta con los simuladores del backtest. Devuelve None si aun no termina,
    o {'R', 'motivo', 'salida'} (R=None si la orden pendiente no se activo)."""
    ahora = _ts_utc(ahora if ahora is not None else datetime.now(UTC))
    canal = op.get("salida") == "canal"
    tf = "1d" if canal else op["tf"]
    df = solo_cerradas(cargar(op["activo"], tf), tf, ahora)
    if df is None or df.empty:
        return None
    t_ent = pd.Timestamp(op["t"])
    t_ent = t_ent.tz_localize("UTC") if t_ent.tzinfo is None else t_ent.tz_convert("UTC")
    k = int(df.index.searchsorted(t_ent))
    n = len(df)
    if k >= n:
        return None
    o, h, l, c = (df[x].to_numpy() for x in ("open", "high", "low", "close"))
    d, sl, ent = int(op["bias"]), float(op["sl"]), float(op["entrada"])
    mb = 60 if canal else int(op.get("max_barras") or 24 * 60 / TF_MIN[tf])
    orden = op.get("orden")
    r, e_px = None, None
    if orden == "limite":
        r = simular_limite(o, h, l, c, k, d, ent, sl, float(op["tp1"]), int(op.get("espera") or 12), mb)
    elif orden == "stop_tp":
        r = simular_stop(o, h, l, c, k, d, ent, sl, float(op["tp1"]), mb)
    elif orden == "stop":
        ema9 = df["close"].ewm(span=9, adjust=False).mean().to_numpy()
        r = simular_91(o, h, l, c, ema9, k, d, ent, sl, mb)
    elif orden == "ruido":
        return {"R": None, "motivo": "Sin seguimiento automático", "salida": f"{datetime.now(NY):%Y-%m-%d %H:%M}"}
    else:
        lo10 = df["low"].rolling(10).min().shift(1).to_numpy() if canal else None
        hi10 = df["high"].rolling(10).max().shift(1).to_numpy() if canal else None
        r0 = simular(o, h, l, c, k, d, sl, "parcial", mb, op, lo10, hi10)
        r = (r0[0], r0[1], r0[2], o[k]) if r0 else None
    if r is None:
        espera = int(op.get("espera") or (3 if orden == "stop_tp" else 10))
        if orden in ("limite", "stop_tp", "stop") and k + espera <= n:
            return {"R": None, "motivo": "No se activó", "salida": f"{df.index[-1].tz_convert(NY):%Y-%m-%d %H:%M}"}
        return None
    r_bruto, b, motivo, e_px = r
    if motivo == "Tiempo" and k + mb > n:          # se acabaron los datos, no el tiempo de la operacion
        return None
    riesgo = abs(e_px - sl)
    coste = 2 * COSTE_DEFAULT.get(op.get("tipo"), 0.02) / 100 * e_px / riesgo if riesgo > 0 else 0
    paso = pd.Timedelta(days=1) if canal else pd.Timedelta(minutes=TF_MIN[tf])
    return {"R": round(float(r_bruto - coste), 2), "motivo": motivo,
            "salida": f"{(df.index[b] + paso).tz_convert(NY):%Y-%m-%d %H:%M}"}


def seguir_abiertas(estado, cargar=obtener, enviar=True, ahora=None):
    """Revisa las senales abiertas, cierra las terminadas en el diario y avisa por Telegram."""
    abiertas, quedan, cerradas, lineas = estado.d.get("abiertas", []), [], 0, []
    for op in abiertas:
        try:
            res = resultado_senal(op, cargar, ahora)
        except Exception as e:
            print(f"  ! Seguimiento {op.get('activo')} {op.get('estrategia')}: {e}", flush=True)
            res = None
        viejo = (pd.Timestamp.now("UTC") - pd.Timestamp(op["t"]).tz_convert("UTC")) > pd.Timedelta(days=75)
        if res is None and not viejo:
            quedan.append(op)
            continue
        res = res or {"R": None, "motivo": "Caducada", "salida": ""}
        estado.d.setdefault("diario", []).append({**{k: op.get(k) for k in ("estrategia", "activo", "dir", "tf",
                                                                             "enviada", "lectura", "maquina",
                                                                             "nivel", "operable")}, **res})
        cerradas += 1
        if res["R"] is None:
            lineas.append(f"⚪ {op['activo']} ({op['tf']}) · {op['estrategia']}: {res['motivo']}.")
        else:
            ic = "✅" if res["R"] > 0 else ("❌" if res["R"] < 0 else "➖")
            lineas.append(f"{ic} {op['activo']} ({op['tf']}) · {op['estrategia']} · {op['dir']}: "
                          f"{res['motivo']} · {res['R']:+.2f}R · {res['salida']} NY")
    if enviar and lineas:                          # UN mensaje con todos los cierres de esta pasada
        avisar("📒 Diario: operaciones cerradas\n" + "\n".join(lineas))
    estado.d["abiertas"] = quedan
    estado.d["diario"] = estado.d.get("diario", [])[-1000:]
    return cerradas


def _hoy_ny():
    return f"{datetime.now(NY):%Y-%m-%d}"


def revisar_freno(estado, enviar=True):
    """Activa el freno diario y apaga estrategias que pierden en vivo. Devuelve el motivo del freno o None."""
    todo_diario = [x for x in estado.d.get("diario", []) if x.get("R") is not None]
    diario = [x for x in todo_diario if x.get("operable", True)]   # el freno del dia mira solo las operables
    hoy = _hoy_ny()
    if estado.d.get("freno_hasta") and estado.d["freno_hasta"] < hoy:
        estado.d.pop("freno_hasta", None)
        estado.d.pop("freno_motivo", None)
    if not estado.d.get("freno_hasta"):
        r_hoy = sum(x["R"] for x in diario if str(x.get("salida", "")).startswith(hoy))
        racha = 0
        for x in reversed(diario):
            if x["R"] < 0:
                racha += 1
            else:
                break
        motivo = None
        if r_hoy <= FRENO["max_perdida_dia_R"]:
            motivo = f"el día va en {r_hoy:+.1f}R (límite {FRENO['max_perdida_dia_R']:+.0f}R)"
        elif racha >= FRENO["max_racha_perdidas"] and diario and str(diario[-1].get("salida", "")).startswith(hoy):
            motivo = f"{racha} pérdidas seguidas"
        if motivo:
            estado.d["freno_hasta"], estado.d["freno_motivo"] = hoy, motivo
            if enviar:
                avisar(f"🛑 FRENO ACTIVADO: {motivo}.\nNo envío más señales hoy. "
                                f"Mañana empezamos de cero. Protege tu capital y tu cabeza 🧠")
    apagadas = estado.d.setdefault("apagadas", {})
    for est in CUENTA.get("reactivar", []):              # reactivacion manual desde el codigo
        if apagadas.pop(est, None) is not None:
            estado.d["diario"] = [x for x in estado.d.get("diario", []) if x.get("estrategia") != est]
            if enviar:
                avisar(f"♻️ Estrategia reactivada: {est} (su historial en vivo empieza de cero).")
    for est in {x["estrategia"] for x in todo_diario}:            # el apagado mide TODAS las senales
        rs = [x["R"] for x in todo_diario if x["estrategia"] == est]
        if est not in apagadas and len(rs) >= FRENO["min_ops_apagado"] and np.mean(rs[-30:]) < FRENO["r_min_apagado"]:
            apagadas[est] = hoy
            if enviar:
                avisar(f"🧯 Estrategia APAGADA: {est}\nEn vivo lleva {len(rs)} operaciones con "
                                f"{np.mean(rs[-30:]):+.2f}R de promedio (últimas 30). Ya no enviaré sus señales.\n"
                                f"Para reactivarla: agrega \"{est}\" a CUENTA['reactivar'] en bot_pro.py.")
    return estado.d.get("freno_motivo") if estado.d.get("freno_hasta") == hoy else None


def ventaja_o_suerte(rs):
    """¿Ventaja o suerte? (idea tipo 'Gemelo'): prueba t sobre el R medio. Devuelve una etiqueta corta."""
    rs = np.asarray(rs, dtype=float)
    n = len(rs)
    if n < 10:
        return f"🎲 muy pocas ops ({n}/20 para opinar)"
    sd = rs.std(ddof=1)
    t = rs.mean() / (sd / np.sqrt(n)) if sd > 0 else 0.0
    if t >= 2:
        return f"✅ ventaja probable (t={t:.1f})"
    if t >= 1:
        faltan = int(np.ceil((2 * sd / rs.mean()) ** 2)) - n if rs.mean() > 0 else 0
        return f"🟡 posible ventaja (t={t:.1f}; ~{max(faltan, 1)} ops más para confirmar)"
    if t > -1:
        return f"🎲 parece suerte (t={t:.1f})"
    return f"🔴 desventaja (t={t:.1f})"


def informe_diario(estado, dias=None):
    """Resumen del diario en vivo por estrategia (todo o los ultimos 'dias')."""
    diario = [x for x in estado.d.get("diario", []) if x.get("R") is not None]
    if dias:
        desde = f"{datetime.now(NY) - timedelta(days=dias):%Y-%m-%d}"
        diario = [x for x in diario if str(x.get("salida", "")) >= desde]
    if not diario:
        return "Sin operaciones cerradas todavía."
    filas = []
    for est in sorted({x["estrategia"] for x in diario}):
        rs = np.array([x["R"] for x in diario if x["estrategia"] == est])
        filas.append(f"• {est}: {len(rs)} ops · {100 * (rs > 0).mean():.0f}% aciertos · "
                     f"{rs.mean():+.2f}R prom · {rs.sum():+.1f}R total\n   ¿Ventaja o suerte? {ventaja_o_suerte(rs)}")
    todo = np.array([x["R"] for x in diario])
    lect = []
    for v in ("CONFIRMA", "NEUTRAL", "CONTRADICE"):
        rs = np.array([x["R"] for x in diario if x.get("lectura") == v])
        if len(rs):
            lect.append(f"   🔮 {v}: {len(rs)} ops · {rs.mean():+.2f}R prom")
    maq = []
    for v, nombre_v in (("CON_VENTAJA", "✅ con ventaja"), ("MONEDA", "🎲 moneda"), ("EN_CONTRA", "🔴 en contra")):
        rs = np.array([x["R"] for x in diario if x.get("maquina") == v])
        if len(rs):
            maq.append(f"   ⏳ {nombre_v}: {len(rs)} ops · {rs.mean():+.2f}R prom")
    return ("\n".join(filas) + f"\nTOTAL: {len(todo)} ops · {todo.sum():+.1f}R"
            + ("\nSegún la lectura de estructura:\n" + "\n".join(lect) if lect else "")
            + ("\nSegún la máquina del tiempo:\n" + "\n".join(maq) if maq else ""))


def informe_semanal(estado):
    ab = len(estado.d.get("abiertas", []))
    ap = ", ".join(estado.d.get("apagadas", {})) or "ninguna"
    return (f"📊 Informe semanal del bot · {datetime.now(NY):%d/%m}\n\n"
            f"Últimos 7 días:\n{informe_diario(estado, 7)}\n\nDesde el inicio:\n{informe_diario(estado)}\n\n"
            f"Abiertas ahora: {ab} · Estrategias apagadas: {ap}\n"
            f"(Resultados si se hubieran tomado todas las señales, con costes estimados.)")


# ================================================================= ESCANER 24/7
def escanear(tf, p, estado, verbose=True, cargar=obtener):
    nuevas, filas = 0, []
    for nm in mercados_vivos():
        try:
            diags, senales = analizar(nm, tf, p, cargar=cargar)
        except Exception as e:
            diags, senales = {"-": {"Estrategia": "-", "Activo": nm, "Estado": f"Error: {e}"}}, []
        for d in diags.values():
            d["TF"] = tf
            filas.append(d)
            if verbose:
                print(f"  {nm:<16} {d.get('Estrategia', '-'):<8} {d.get('Dir', '-'):<5} "
                      f"score {d.get('Score', 0)}  {d['Estado']}")
        # ⭐ confluencia: varias estrategias en el mismo mercado y direccion -> UNA alerta reforzada
        grupos = {}
        for s in senales:
            grupos.setdefault(s["dir"], []).append(s)
        senales = []
        for dir_, g in grupos.items():
            g.sort(key=lambda x: (bool(x.get("experimental")), -(x.get("lectura") or {}).get("puntos", 0)))
            lider = g[0]
            lider["confluye"] = [x["estrategia"] for x in g[1:]]
            senales.append(lider)
        for s in senales:
            s["tf"] = tf
            if estado is None:
                continue
            # Nivel de una GANADORA: robusta + otra que confirma = A+ · robusta sola = A · experimental = B.
            # Pasa por las mismas protecciones de la v6 (ratio, cupos, tope de riesgo, exposicion, freno).
            robusta = s.get("clave") in GANADORAS.get((nm, tf), [])
            nivel = ("A+" if s.get("confluye") else "A") if robusta else "B"
            s["puntaje"] = {"A+": 5, "A": 3, "B": 2}[nivel]
            s["votos"] = ["robusta a 2 años" if robusta else "🧪 experimental (positiva a 2 años, sin todas las pruebas)"] \
                + ([f"confirman: {', '.join(s['confluye'])}"] if s.get("confluye") else [])
            if decidir_senal(s, tf, p, estado) == "enviar":
                nuevas += 1
    return nuevas, filas


def escanear_varios(tfs, p, estado, verbose=True, cargar=obtener):
    """Escanea cada temporalidad (p. ej. 5m y 15m). Cada alerta dice de que temporalidad viene."""
    total, filas = 0, []
    for tf in tfs:
        if verbose:
            print(f"  --- {tf} ---", flush=True)
        n, f = escanear(tf, p, estado, verbose, cargar)
        total += n
        filas += f
    return total, filas


# ================================================================= MAQUINA DEL TIEMPO (idea de trader-timemachine, MIT)
# Antes de arriesgar, repite el resto del trade 10.000 veces. Cada vela futura se toma de las velas REALES del mismo
# mercado a esa misma hora del dia (ultimas semanas): su retorno y sus mechas relativas a la apertura. En cada
# simulacion se mira que toca primero: TP, SL (si ambos en la misma vela, cuenta SL) o ninguno al final del horizonte.
TM = {"simulaciones": 10000, "max_pasos": 96, "min_por_hora": 5, "semilla": 19, "voto_ev": 0.10}


def _sim_tm(ret, up, dn, buckets, todos, minuto0, tf_min, d, ent, sl, tp, riesgo, pasos, n, semilla):
    """Un bloque de n simulaciones con los retornos dados. Devuelve (resultado, vivo, muestras de la 1a vela)."""
    rng = np.random.default_rng(semilla)
    precio = np.full(n, ent)
    vivo = np.ones(n, bool)
    resultado = np.zeros(n)                  # +R al TP, -1 al SL, R flotante si sigue abierta
    t = minuto0
    muestras = None
    for _ in range(pasos):
        m = t.hour * 60 + t.minute
        pool = np.array(buckets.get(m, []))
        if len(pool) < TM["min_por_hora"]:
            pool = todos
        if muestras is None:
            muestras = len(pool)
        idx = pool[rng.integers(0, len(pool), n)]
        hi, lo = precio * (1 + up[idx]), precio * (1 + dn[idx])
        toca_sl = vivo & ((lo <= sl) if d == 1 else (hi >= sl))
        toca_tp = vivo & ~toca_sl & ((hi >= tp) if d == 1 else (lo <= tp))
        resultado[toca_sl] = -1.0
        resultado[toca_tp] = (tp - ent) * d / riesgo
        vivo &= ~(toca_sl | toca_tp)
        precio = np.where(vivo, precio * (1 + ret[idx]), precio)
        t += pd.Timedelta(minutes=tf_min)
        if not vivo.any():
            break
    resultado[vivo] = (precio[vivo] - ent) * d / riesgo
    return resultado, vivo, muestras


def maquina_del_tiempo(df, s, n=None, pasos=None, semilla=None):
    """Simula el trade n veces. Devuelve proporciones (tp, sl, abierta), el R esperado con DERIVA NEUTRA ('ev', la
    geometria del trade: stop, objetivo y horizonte) y el R esperado con la tendencia reciente ('ev_tend'), o None
    si faltan datos. El comite vota solo con 'ev' para no premiar perseguir la ultima tendencia."""
    if df is None or len(df) < 150 or s.get("sl") is None:
        return None
    n = n or TM["simulaciones"]
    o, h, l, c = (df[x].to_numpy(dtype=float) for x in ("open", "high", "low", "close"))
    ok = o > 0
    ret = np.where(ok, c / np.where(ok, o, 1) - 1, 0.0)
    up = np.where(ok, h / np.where(ok, o, 1) - 1, 0.0)
    dn = np.where(ok, l / np.where(ok, o, 1) - 1, 0.0)
    deriva = float(ret.mean())
    tf_min = max(int(df.index.to_series().diff().tail(30).min().total_seconds() // 60), 1)
    minuto = (df.index.hour * 60 + df.index.minute).to_numpy()
    buckets = {}
    for i, m in enumerate(minuto):
        buckets.setdefault(m, []).append(i)
    todos = np.arange(len(df))
    d, ent, sl = int(s["bias"]), float(s["entrada"]), float(s["sl"])
    riesgo = abs(ent - sl)
    if riesgo <= 0:
        return None
    tp = s.get("tp1")
    tp = float(tp) if tp is not None else ent + d * 2 * riesgo
    pasos = int(pasos or min(s.get("max_barras") or 24 * 60 // tf_min, TM["max_pasos"]))
    sem = TM["semilla"] if semilla is None else semilla
    t0 = df.index[-1] + pd.Timedelta(minutes=tf_min)
    # 1) deriva neutra: a cada vela se le resta la deriva media de SU hora del dia (o la global si hay pocas muestras).
    #    Se conserva la volatilidad de cada hora, pero no su direccion: con ~20 velas por hora, esa media es ruido.
    medias = {m: float(ret[ix].mean()) for m, ix in buckets.items() if len(ix) >= TM["min_por_hora"]}
    der_i = np.array([medias.get(m, deriva) for m in minuto])
    res_n, vivo_n, muestras = _sim_tm(ret - der_i, up - der_i, dn - der_i, buckets, todos, t0, tf_min, d, ent, sl,
                                      tp, riesgo, pasos, n, sem)
    # 2) con la tendencia reciente (solo informativo)
    res_t, _, _ = _sim_tm(ret, up, dn, buckets, todos, t0, tf_min, d, ent, sl, tp, riesgo, pasos, n, sem)
    return {"tp": float(((res_n > 0) & ~vivo_n).mean()), "sl": float((res_n == -1.0).mean()),
            "abierta": float(vivo_n.mean()), "ev": float(res_n.mean()), "ev_tend": float(res_t.mean()), "n": n,
            "pasos": pasos, "horas": round(pasos * tf_min / 60, 1), "muestras": int(muestras or 0),
            "velas": len(df)}


def veredicto_tm(tm):
    if not tm:
        return "-"
    return "CON_VENTAJA" if tm["ev"] >= TM["voto_ev"] else "EN_CONTRA" if tm["ev"] <= -TM["voto_ev"] else "MONEDA"


def texto_tm(tm):
    if not tm:
        return ""
    v = veredicto_tm(tm)
    ic = {"CON_VENTAJA": "✅ con ventaja", "EN_CONTRA": "🔴 en contra", "MONEDA": "🎲 moneda al aire"}[v]
    pocas = " ⚠️ pocas velas de esa hora" if tm.get("muestras", 99) < 10 else ""
    return (f"\n⏳ Máquina del tiempo ({tm['n']:,} simulaciones, {tm['horas']:g} h): "
            f"TP primero {100 * tm['tp']:.0f}% · SL primero {100 * tm['sl']:.0f}% · abierta {100 * tm['abierta']:.0f}%"
            f"\n   R esperado sin tendencia: {tm['ev']:+.2f}R {ic} · con la tendencia reciente: {tm['ev_tend']:+.2f}R"
            f"{pocas}").replace(",", ".")


# ================================================================= COMITE DE ESTRATEGIAS (todas votan)
# Todas las estrategias vigilan todos los mercados (5m y 15m), pero cada una vota con un PESO segun lo que
# demostro en los backtests. Las debiles solo generan alerta si otras las respaldan.
#   3 = robusta a 2 anos en ese mercado (GANADORAS)   2 = experimental (EXPERIMENTALES)
#   1 = funciono en algun mercado/periodo (EVIDENCIA)  0 = nunca gano sola (solo apoya)
EVIDENCIA = {"Londres", "Barrido", "DI_RSI", "HolyGrail", "Tortugas", "MaxHist", "BOSFVG", "AuraPlus", "Judas",
             "VWAP", "ORB", "ORBRetest", "DI_EMA", "NocheOro"}
COMITE = {"umbral": 2, "aliado": 1, "conflicto": -2, "lectura": 1}


def peso_estrategia(clave, activo, tf):
    if clave in GANADORAS.get((activo, tf), []):
        return 3
    if clave in EXPERIMENTALES.get((activo, tf), []):
        return 2
    return 1 if clave in EVIDENCIA else 0


def votar(senales, activo):
    """Da a CADA senal de un mercado su puntaje de comite: su peso + 1 por cada otra estrategia en la misma
    direccion (cualquier temporalidad) + lectura 🔮 (+1/-1) - 2 si hay estrategias en la direccion contraria.
    Devuelve TODAS las senales (cada estrategia individual tiene su alerta), ordenadas por puntaje."""
    for s in senales:
        s["peso"] = peso_estrategia(s.get("clave"), activo, s.get("tf"))
    for s in senales:
        aliados = sorted({x["estrategia"] + f" ({x['tf']})" for x in senales
                          if x is not s and x["bias"] == s["bias"] and x["estrategia"] != s["estrategia"]})
        contrarias = [x for x in senales if x["bias"] == -s["bias"]]
        puntos, motivos = s["peso"], [f"peso propio {s['peso']}"]
        if aliados:
            puntos += COMITE["aliado"] * len(aliados)
            motivos.append(f"+{len(aliados)} aliados: {', '.join(aliados[:4])}")
        ver = (s.get("lectura") or {}).get("veredicto")
        if ver == "CONFIRMA":
            puntos += COMITE["lectura"]
            motivos.append("+1 lectura 🔮 confirma")
        elif ver == "CONTRADICE":
            puntos -= COMITE["lectura"]
            motivos.append("−1 lectura 🔮 contradice")
        tm = s.get("tm")
        if tm and tm["ev"] >= TM["voto_ev"]:
            puntos += 1
            motivos.append(f"+1 máquina del tiempo ({tm['ev']:+.2f}R)")
        elif tm and tm["ev"] <= -TM["voto_ev"]:
            puntos -= 1
            motivos.append(f"−1 máquina del tiempo ({tm['ev']:+.2f}R)")
        if contrarias:
            puntos += COMITE["conflicto"]
            motivos.append(f"−2 conflicto con {contrarias[0]['estrategia']} ({contrarias[0]['tf']})")
        s["puntaje"], s["votos"], s["confluye"] = puntos, motivos, aliados
        s["experimental"] = s["peso"] < 3
    return sorted(senales, key=lambda x: -x["puntaje"])


def letra_nivel(puntos):
    if puntos < COMITE["umbral"]:
        return "C"
    return "A+" if puntos >= 5 else "A" if puntos >= 3 else "B"


def nivel_comite(puntos):
    letra = letra_nivel(puntos)
    if letra == "C":
        return "🅲 NIVEL C · señal individual sin respaldo suficiente", "solo demo / observar"
    pct = CUENTA["riesgo_nivel"][letra]
    nombre = {"A+": "⭐ NIVEL A+ · muy fuerte (riesgo bajo)", "A": "🅰️ NIVEL A · fuerte (riesgo medio)",
              "B": "🅱️ NIVEL B · moderada (riesgo alto)"}[letra]
    return nombre, f"arriesgar {pct:g}% del capital"


def ratio_rr(s):
    """Beneficio:riesgo del TP1 (None si la salida no tiene objetivo fijo, p. ej. canal o media movil)."""
    if s.get("tp1") is None or s.get("sl") is None:
        return None
    riesgo = abs(float(s["entrada"]) - float(s["sl"]))
    return abs(float(s["tp1"]) - float(s["entrada"])) / riesgo if riesgo > 0 else None


INDICES_USA = {"NASDAQ 100 (NQ)", "S&P 500 (ES)", "DOW 30 (YM)"}


def exposicion(activo, bias):
    """A que apuesta realmente una operacion. Dos operaciones con la misma etiqueta son la MISMA apuesta:
    EUR/USD LONG y GBP/USD LONG = 'USD-' (las dos ganan si cae el dolar)."""
    tipo = ACTIVOS.get(activo, {}).get("tipo")
    sg = "+" if bias > 0 else "-"
    inv = "-" if bias > 0 else "+"
    if tipo == "forex" and "/" in activo:
        base, cot = activo.split("/")[:2]
        if base == "USD":
            return [f"USD{sg}"]
        if cot == "USD":
            return [f"USD{inv}"]
        return [f"{base}{sg}", f"{cot}{inv}"]
    if tipo == "indice":
        return [f"INDICES_USA{sg}" if activo in INDICES_USA else f"INDICES_EUR_ASIA{sg}"]
    if tipo == "oro":
        return [f"METALES{sg}"]
    if tipo == "cripto":
        return [f"CRIPTO{sg}"]
    return [f"{activo}{sg}"]


def guardas_cartera(estado, s):
    """Protecciones antes de operar. Devuelve la lista de motivos para NO operarla (vacia = adelante)."""
    avisos = []
    abiertas = [o for o in estado.d.get("abiertas", []) if o.get("operable", True)]
    nivel = s.get("nivel")
    if estado.d.get("freno_hasta") == _hoy_ny():
        avisos.append(f"🛑 freno activo hoy ({estado.d.get('freno_motivo')})")
    if s["estrategia"] in estado.d.get("apagadas", {}):
        avisos.append("🧯 estrategia apagada por resultados en vivo")
    if len(abiertas) >= CUENTA.get("max_abiertas", 15):
        avisos.append(f"🛡️ cartera llena ({len(abiertas)} abiertas)")
    if CUENTA.get("una_por_mercado", True) and any(o.get("activo") == s["activo"] for o in abiertas):
        avisos.append(f"🛡️ ya hay una operación abierta en {s['activo']}")
    cupo = CUENTA.get("cupos", {}).get(nivel)
    if cupo is not None and sum(o.get("nivel") == nivel for o in abiertas) >= cupo:
        avisos.append(f"🛡️ cupo del nivel {nivel} lleno ({cupo})")
    en_juego = sum(float(o.get("riesgo_pct") or CUENTA["riesgo_pct"]) for o in abiertas)
    tope = CUENTA.get("riesgo_total_max_pct")
    if tope and en_juego + float(s.get("riesgo_pct") or 0) > tope + 1e-9:
        avisos.append(f"🛡️ riesgo total {en_juego:g}% + {s.get('riesgo_pct', 0):g}% supera el tope de {tope:g}%")
    mx = CUENTA.get("max_por_exposicion")
    if mx:
        for e in exposicion(s["activo"], int(s["bias"])):
            n = sum(e in (o.get("exposicion") or []) for o in abiertas)
            if n >= mx:
                avisos.append(f"🛡️ ya hay {n} operaciones apostando {e} (máx. {mx})")
                break
    return avisos


def texto_observadas(estado, maximo=12):
    """Resumen compacto de las senales que se quedaron en observacion (no se enviaron una a una)."""
    obs = estado.d.get("observadas", [])
    if not obs:
        return ""
    motivos = {}
    for o in obs:
        m = str(o.get("motivo", "-")).split(" (")[0]
        motivos[m] = motivos.get(m, 0) + 1
    top = sorted(obs, key=lambda o: -(o.get("puntaje") or -99))[:maximo]
    lin = [f"• {o['activo']} {o['tf']} · {o['estrategia']} {o['dir']}"
           + (f" · {o['puntaje']:+d} votos" if o.get("puntaje") is not None else "")
           + (f" · 1:{o['rr']:g}" if o.get("rr") else "") for o in top]
    return (f"🔭 En observación desde el último resumen: {len(obs)} señales (no enviadas una a una)\n"
            + " · ".join(f"{m}: {n}" for m, n in sorted(motivos.items(), key=lambda x: -x[1])) + "\n"
            + "\n".join(lin))


def escanear_comite(tfs, p, estado, verbose=True, cargar=obtener):
    """Modo comite: corre TODAS las estrategias en todos los mercados y temporalidades, vota y envia solo lo que
    pasa el umbral (con las protecciones de siempre: noticias, stops absurdos, freno, cartera, apagadas)."""
    p = dict(p, solo_ganadoras=False)
    nuevas, filas, n_senales = 0, [], 0
    for nm in mercados_vivos():
        brutas = []
        for tf in tfs:
            try:
                diags, senales = analizar(nm, tf, p, cargar=cargar)
            except Exception as e:
                diags, senales = {"-": {"Estrategia": "-", "Activo": nm, "Estado": f"Error: {e}"}}, []
            for d in diags.values():
                d["TF"] = tf
                filas.append(d)
            for s in senales:
                s["tf"] = tf
            brutas += senales
        n_senales += len(brutas)
        todas = votar(brutas, nm)
        if verbose and brutas:
            print(f"  🗳️ {nm}: " + "; ".join(f"{s['clave']} {s['dir']} {s['puntaje']:+d}" for s in todas), flush=True)
        for s in todas:
            if estado is not None and decidir_senal(s, s["tf"], p, estado) == "enviar":
                nuevas += 1
    if verbose:
        print(f"  🗳️ Comite: {n_senales} votos en total, {nuevas} alertas nuevas", flush=True)
    return nuevas, filas


def decidir_senal(s, tf, p, estado):
    """Ruta de cada senal votada: 'enviar', 'observar' (al resumen diario) o 'repetida'.
    Modo normal: solo se envian A+/A/B con ratio suficiente y hueco en la cartera.
    Modo 'todas': se envian TODAS; las que no cumplen van marcadas 👀 (solo observar) en una lista compacta."""
    todas = CUENTA.get("modo") == "todas"
    s["nivel"] = letra_nivel(s["puntaje"])
    if not estado.es_nueva(s, tf):                    # ya enviada (o en cooldown): ni se envia ni se observa
        return "repetida"
    rr = ratio_rr(s)
    s["rr"] = rr
    motivo = None
    if s["nivel"] == "C":
        motivo = "nivel C"
    elif rr is not None and rr < CUENTA.get("rr_min", 0) - 1e-9:
        motivo = f"ratio bajo (1:{rr:.2f})"
    if motivo and not todas:
        return "observar" if estado.observar(s, tf, motivo) else "repetida"
    if not motivo:
        s["riesgo_pct"] = CUENTA["riesgo_nivel"][s["nivel"]]
        s["riesgo_usd"] = p["banco"] * s["riesgo_pct"] / 100
        viabilidad(s, p)                              # recalcula el tamano con el riesgo de su nivel
        avisos = guardas_cartera(estado, s)
        if avisos and not todas:
            return "observar" if estado.observar(s, tf, avisos[0]) else "repetida"
        motivo = avisos[0] if avisos else None
    s["operable"] = motivo is None
    s["compacta"] = not s["operable"]
    s["motivo_obs"] = motivo
    s["avisos"], s["registrar"] = [], True            # el diario sigue TODAS para medirlas en vivo
    return "enviar" if estado.procesar(s, tf) else "repetida"


def resumen_comite(filas):
    """📋 compacto: por mercado, cuantas estrategias vigilan y las que ya dieron voto."""
    por = {}
    for f in filas:
        a = f.get("Activo", "-")
        x = por.setdefault(a, {"n": 0, "votos": [], "cerrado": False})
        x["n"] += 1
        est = str(f.get("Estado", ""))
        if "SEÑAL" in est:
            x["votos"].append(f"{f.get('Estrategia')} {f.get('Dir', '')} ({f.get('TF')})")
        if "Mercado cerrado" in est:
            x["cerrado"] = True
    lin = []
    for a, x in por.items():
        if x["cerrado"] and not x["votos"]:
            lin.append(f"• {a}: mercado cerrado")
        else:
            lin.append(f"• {a}: {x['n']} vigilando · " + (", ".join(x["votos"]) if x["votos"] else "sin votos"))
    return "\n".join(lin)


def explicar_error_telegram(msg):
    """Traduce los errores tipicos de la API de Telegram a una causa y su solucion."""
    m = msg.lower()
    if "401" in m or "unauthorized" in m:
        return "TOKEN invalido o revocado: crea uno nuevo con @BotFather y ponlo en TELEGRAM_TOKEN."
    if "chat not found" in m:
        return "Ese chat no existe para el bot: la persona debe abrir el bot en Telegram y pulsar Iniciar (/start)."
    if "blocked" in m or "403" in m:
        return "El usuario bloqueo el bot o no lo ha iniciado: abre el bot y pulsa Iniciar (/start)."
    if "timed out" in m or "connection" in m:
        return "Sin conexion con api.telegram.org desde este servidor."
    return msg


def revisar_telegram():
    """Comprueba el token (getMe) y que cada chat reciba mensajes. Imprime la causa exacta si algo falla."""
    token = secreto("TELEGRAM_TOKEN")
    try:
        r = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=15).json()
        if r.get("ok"):
            print(f"Telegram: token OK, bot @{r['result'].get('username')}", flush=True)
        else:
            print(f"Telegram: TOKEN INVALIDO -> {r.get('description')}", flush=True)
            return False
    except Exception as e:
        print(f"Telegram: sin conexion -> {e}", flush=True)
        return False
    return True


def resumen_estado(filas):
    """Texto corto para Telegram: que esta haciendo cada estrategia en cada mercado."""
    lineas = []
    for f in filas:
        lineas.append(f"• {f.get('TF', '')} {f.get('Activo')} · {f.get('Estrategia', '-')}: {f.get('Estado', '-')}")
    return "\n".join(lineas)


def texto_perfil(p):
    """Que vigila el bot de verdad: el perfil ganador (o todas las estrategias con --todas)."""
    if p.get("solo_ganadoras") and CUENTA.get("modo") == "todas":
        n_est = len({e for m in ACTIVOS for e in ESTRATEGIAS_ACTIVO.get(m, [])})
        return (f"📡 MODO TODAS: {n_est} estrategias en {len(ACTIVOS)} mercados, 24 h (5m y 15m).\n"
                f"Cada alerta dice si está ✅ probada a 2 años, 🧪 experimental o ⚠️ sin ventaja probada.\n"
                f"Las operables (A+/A/B, ratio ≥ 1:{CUENTA.get('rr_min', 0):g}, hueco en la cartera) llegan con su "
                f"gráfico 📈; el resto en una lista 👀 de observación. El diario mide TODAS en vivo y apaga las que pierden.")
    if p.get("solo_ganadoras") and CUENTA.get("modo") == "comite":
        n_est = len({e for m in MIS_MERCADOS for e in ESTRATEGIAS_ACTIVO.get(m, [])})
        return (f"🗳️ MODO COMITÉ: {n_est} estrategias votan en {len(MIS_MERCADOS)} mercados (5m y 15m).\n"
                f"Peso: 3 = robusta 2 años · 2 = experimental · 1 = con evidencia · 0 = solo apoya.\n"
                f"+1 por aliado · ±1 lectura 🔮 · ±1 máquina del tiempo ⏳ (10.000 simulaciones) · −2 si hay señal contraria.\n"
                f"Llegan juntas en UN mensaje por escaneo las A+/A/B con ratio ≥ 1:{CUENTA.get('rr_min', 0):g} y hueco en "
                f"la cartera (cupos {'/'.join(str(v) for v in CUENTA.get('cupos', {}).values())}, riesgo total ≤ "
                f"{CUENTA.get('riesgo_total_max_pct', 0):g}%). Las C y las que no caben van al resumen diario 🔭.\n"
                f"Mercados: {', '.join(sorted(MIS_MERCADOS))}")
    if not p.get("solo_ganadoras"):
        return f"Modo TODAS las estrategias · mercados: {', '.join(ACTIVOS)}"
    lin = []
    for (act, tf), ests in GANADORAS.items():
        nombres = [e + (" 🔮" if (act, tf, e) in FILTRO_LECTURA else "") for e in ests]
        lin.append(f"• {act} {tf}: {', '.join(nombres)}")
    exp = [f"• {act} {tf}: {', '.join(ests)}" for (act, tf), ests in EXPERIMENTALES.items()]
    return ("Vigilo (probadas 2 años):\n" + "\n".join(lin) + "\n🔮 = con filtro de lectura de estructura"
            + ("\n🧪 Experimentales (vigiladas):\n" + "\n".join(exp) if exp else ""))


_VERSION = {"ultima": 0.0}


def hay_version_nueva(cada_min=10):
    """En GitHub Actions: True si la rama tiene un commit mas nuevo que el que esta corriendo (se mira cada
    'cada_min' minutos). Asi una mejora subida a main entra en vivo en <= 10 min sin esperar al fin del bucle."""
    sha, repo, rama = os.environ.get("GITHUB_SHA"), os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_REF_NAME")
    if not (sha and repo and rama) or time.time() - _VERSION["ultima"] < cada_min * 60:
        return False
    _VERSION["ultima"] = time.time()
    try:
        r = requests.get(f"https://api.github.com/repos/{repo}/commits/{rama}",
                         headers={"Accept": "application/vnd.github.sha"}, timeout=10)
        return r.ok and len(r.text.strip()) == 40 and r.text.strip() != sha
    except Exception:
        return False


def correr_bot(a, p):
    if not CUENTA.get("activo", True):
        print("🔌 Bot Pro APAGADO (CUENTA['activo'] = False): no escanea ni envía mensajes.", flush=True)
        return
    estado = Estado(a.estado)
    estado.agrupar = bool(CUENTA.get("agrupar_alertas", True))
    t_ini = time.time()
    ping = getattr(a, "ping", False)
    if ping:
        revisar_telegram()
        ok, msg = enviar_telegram(f"✅ Bot Pro {VERSION_BOT} activo (GitHub) · {datetime.now(NY):%a %d/%m %H:%M} NY\n"
                                  + texto_perfil(p))
        print(f"Ping a Telegram: {'OK' if ok else explicar_error_telegram(msg)}", flush=True)
    print(f"🏛️ BOT PRO {VERSION_BOT} iniciado · {texto_perfil(p).replace(chr(10), ' ')} · "
          f"{'una pasada' if a.una_vez else 'bucle 24/7'}", flush=True)
    while True:
        print(f"\n[{datetime.now(NY):%Y-%m-%d %H:%M:%S} NY] Escaneando {len(ACTIVOS)} activos", flush=True)
        try:                                       # diario en vivo + freno de riesgo
            c = seguir_abiertas(estado)
            freno = revisar_freno(estado)
            print(f"  📒 Diario: {c} cerradas · {len(estado.d.get('abiertas', []))} abiertas"
                  + (f" · 🛑 freno: {freno}" if freno else ""), flush=True)
        except Exception as e:
            print(f"  ! Diario/freno: {e}", flush=True)
        try:
            if CUENTA.get("modo") in ("comite", "todas") and p.get("solo_ganadoras"):
                n, filas = escanear_comite(a.tf, p, estado)
            else:
                n, filas = escanear_varios(a.tf, p, estado)
            if estado.agrupar:
                n = estado.vaciar_cola()
            print(f"  -> {n} alertas nuevas enviadas", flush=True)
            if ping:                                   # en la prueba manual: manda tambien el diagnostico
                ok, msg = avisar(f"📋 Estado del escaner ({' + '.join(a.tf)}) · {n} señales nuevas\n"
                                          + (resumen_comite(filas) if CUENTA.get("modo") in ("comite", "todas")
                                             else resumen_estado(filas))[:3000] + "\n\n" + proximas_noticias())
                print(f"Resumen a Telegram: {'OK' if ok else explicar_error_telegram(msg)}", flush=True)
                ping = False
        except Exception as e:                     # el bot nunca se cae por un error puntual
            print(f"  ! Error en el escaneo: {e}", flush=True)
        try:                                       # resumen diario de noticias (una vez al dia, desde las 6:00 NY)
            hoy = f"{datetime.now(NY):%Y-%m-%d}"
            semana = f"{datetime.now(NY):%G-%V}"
            if datetime.now(NY).weekday() == 0 and datetime.now(NY).hour >= 6 and estado.d.get("informe_sem") != semana:
                ok, _ = avisar(informe_semanal(estado))
                if ok:
                    estado.d["informe_sem"] = semana
            if datetime.now(NY).hour >= 6 and estado.d.get("noticias_dia") != hoy:
                obs = texto_observadas(estado)
                ok, _ = avisar(f"🗓️ Buenos días · {datetime.now(NY):%a %d/%m}\n" + proximas_noticias()
                                        + (f"\n\n{obs}" if obs else ""))
                if ok:
                    estado.d["noticias_dia"] = hoy
                    estado.d["observadas"] = []
        except Exception as e:
            print(f"  ! Resumen de noticias: {e}", flush=True)
        estado.guardar()
        if a.una_vez:
            break
        seg = min(TF_MIN[t] for t in a.tf) * 60
        if getattr(a, "minutos", 0) and time.time() - t_ini + seg > a.minutos * 60:
            print(f"Fin del bucle de {a.minutos:g} min: me relanzo.", flush=True)
            break
        if getattr(a, "minutos", 0) and hay_version_nueva():
            print("Hay una versión nueva del bot en GitHub: termino para relanzarme con ella.", flush=True)
            break
        fin = time.time() + seg - (time.time() % seg) + 20   # 20 s despues del cierre de la siguiente vela
        while True:                                # mientras espera, contesta el chat cada ~15 s
            try:
                if atender_telegram(estado):
                    estado.guardar()
            except Exception as e:
                print(f"  ! Chat: {e}", flush=True)
            if time.time() >= fin:
                break
            time.sleep(min(15, max(fin - time.time(), 0)))


# ================================================================= ANALISTA EN TELEGRAM (motor propio)
# Responde en el chat de Telegram con analisis calculados (nada inventado, todo sale de las velas):
#   /lectura ORO 15m   -> las 5 lineas: que manda, que implica, que espera, riesgo, que vigilar
#   /figuras EURUSD    -> figuras chartistas vigentes (doble techo/suelo, HCH, triangulos, canales)
#   /escenarios BTC    -> escenario principal y alternativo con niveles
#   /plan SP500        -> plan por temporalidades (5m, 15m, 1h): veredicto, entrada, stop, objetivo, gestion
#   /posicion ORO long 4050 [stop]  -> "estoy comprado desde X, ¿que hago?"
#   /diario            -> diagnostico del diario en vivo, patrones y contrato de la semana
# Tambien entiende texto libre: "¿pa donde va el oro?", "¿hay un doble techo en el euro?", "dame los escenarios de BTC".
ALIAS_ACTIVOS = {
    "oro": "XAU/USD (Oro)", "xau": "XAU/USD (Oro)", "xauusd": "XAU/USD (Oro)", "gold": "XAU/USD (Oro)",
    "btc": "BTC/USDT", "bitcoin": "BTC/USDT", "btcusd": "BTC/USDT", "btcusdt": "BTC/USDT",
    "eur": "EUR/USD", "eurusd": "EUR/USD", "euro": "EUR/USD", "gbp": "GBP/USD", "gbpusd": "GBP/USD",
    "libra": "GBP/USD", "jpy": "USD/JPY", "usdjpy": "USD/JPY", "yen": "USD/JPY", "cad": "USD/CAD",
    "usdcad": "USD/CAD", "sp": "S&P 500 (ES)", "sp500": "S&P 500 (ES)", "spx": "S&P 500 (ES)", "us500": "S&P 500 (ES)",
    "es": "S&P 500 (ES)", "nasdaq": "NASDAQ 100 (NQ)", "nq": "NASDAQ 100 (NQ)", "nas100": "NASDAQ 100 (NQ)",
    "us100": "NASDAQ 100 (NQ)", "dow": "DOW 30 (YM)", "us30": "DOW 30 (YM)", "dj30": "DOW 30 (YM)",
    "ym": "DOW 30 (YM)", "dax": "DAX 40", "ger40": "DAX 40", "de40": "DAX 40", "plata": "XAG/USD (Plata)",
    "xag": "XAG/USD (Plata)", "wti": "WTI (Petróleo)", "petroleo": "WTI (Petróleo)", "brent": "BRENT (Petróleo)",
    "usoil": "WTI (Petróleo)", "ukoil": "BRENT (Petróleo)", "xagusd": "XAG/USD (Plata)", "silver": "XAG/USD (Plata)",
    "ftse": "FTSE 100", "uk100": "FTSE 100", "nikkei": "NIKKEI 225", "jp225": "NIKKEI 225", "nk225": "NIKKEI 225",
    "eurostoxx": "EURO STOXX 50", "stoxx": "EURO STOXX 50", "eu50": "EURO STOXX 50", "sx5e": "EURO STOXX 50",
    "cac": "CAC 40", "fra40": "CAC 40", "f40": "CAC 40",
}


def _norm(txt):
    import unicodedata
    t = unicodedata.normalize("NFKD", str(txt).lower())
    return "".join(ch for ch in t if not unicodedata.combining(ch))


def buscar_activo(texto):
    t = _norm(texto).replace("/", "").replace("&", "").replace("-", " ")
    for pal in t.replace("?", " ").replace("¿", " ").replace(",", " ").split():
        if pal in ALIAS_ACTIVOS:
            return ALIAS_ACTIVOS[pal]
    for k, v in ALIAS_ACTIVOS.items():
        if len(k) >= 4 and k in t.replace(" ", ""):
            return v
    return None


def buscar_tf(texto, defecto="15m"):
    t = _norm(texto)
    for tf, pals in (("5m", ("5m", "m5", "5 min")), ("15m", ("15m", "m15", "15 min")),
                     ("1h", ("1h", "h1", "1 hora", "60m")), ("1d", ("diario 1d", "1d", "d1"))):
        if any(p in t.split() or p in t for p in pals):
            return tf
    return defecto


def _velas(nombre, tf, cargar=obtener):
    df = solo_cerradas(cargar(nombre, tf), tf)
    if df is None or len(df) < 60:
        raise ValueError(f"no hay velas suficientes de {nombre} en {tf}")
    return df


def _pendiente(xs, ys):
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    m, b = np.polyfit(xs, ys, 1)
    return float(m), float(b)


def figuras_chartistas(df, k=3, ventana=150):
    """Figuras clasicas sobre los swings de las ultimas 'ventana' velas. Cada una con cuello (nivel que la
    confirma), objetivo (altura proyectada), invalidacion y estado (formandose / confirmada)."""
    d = df.tail(ventana)
    h, l, c = d["high"].to_numpy(), d["low"].to_numpy(), d["close"].to_numpy()
    a = float(atr(d).iloc[-1])
    sh, sl = swings(d, k)

    def _agrupar(idx, vals, mayor):                   # swings pegados (< k velas) = un solo extremo
        out = []
        for i in idx:
            if out and i - out[-1] < k:
                if (vals[i] >= vals[out[-1]]) if mayor else (vals[i] <= vals[out[-1]]):
                    out[-1] = i
            else:
                out.append(i)
        return out

    sh, sl = _agrupar(sh, h, True), _agrupar(sl, l, False)
    px, n, figs = float(c[-1]), len(d), []
    tol = 0.6 * a

    def _fig(nombre, dir_, cuello, objetivo, inval, confirmada):
        figs.append({"figura": nombre, "dir": dir_, "cuello": float(cuello), "objetivo": float(objetivo),
                     "invalidacion": float(inval), "estado": "confirmada" if confirmada else "formándose"})

    # Doble techo / doble suelo (dos ultimos extremos parecidos con un valle/pico entre medias)
    if len(sh) >= 2:
        i1, i2 = sh[-2], sh[-1]
        valle = [j for j in sl if i1 < j < i2]
        if abs(h[i1] - h[i2]) <= tol and valle and i2 - i1 >= 2 * k:
            cu = float(l[min(valle, key=lambda j: l[j])])
            alto = max(h[i1], h[i2])
            if px > cu - 2 * (alto - cu):                    # aun vigente
                _fig("Doble techo", -1, cu, cu - (alto - cu), alto + 0.2 * a, px < cu)
    if len(sl) >= 2:
        i1, i2 = sl[-2], sl[-1]
        pico = [j for j in sh if i1 < j < i2]
        if abs(l[i1] - l[i2]) <= tol and pico and i2 - i1 >= 2 * k:
            cu = float(h[max(pico, key=lambda j: h[j])])
            bajo = min(l[i1], l[i2])
            if px < cu + 2 * (cu - bajo):
                _fig("Doble suelo", 1, cu, cu + (cu - bajo), bajo - 0.2 * a, px > cu)
    # Hombro-cabeza-hombro (y su version invertida)
    if len(sh) >= 3:
        a1, cab, a2 = sh[-3], sh[-2], sh[-1]
        if h[cab] > max(h[a1], h[a2]) + 0.3 * a and abs(h[a1] - h[a2]) <= 1.2 * a:
            vs = [min((j for j in sl if x < j < y), key=lambda j: l[j], default=None) for x, y in ((a1, cab), (cab, a2))]
            if None not in vs:
                cu = float(np.mean([l[j] for j in vs]))
                if px > cu - 2 * (h[cab] - cu):
                    _fig("Hombro-cabeza-hombro", -1, cu, cu - (h[cab] - cu), h[a2] + 0.2 * a, px < cu)
    if len(sl) >= 3:
        a1, cab, a2 = sl[-3], sl[-2], sl[-1]
        if l[cab] < min(l[a1], l[a2]) - 0.3 * a and abs(l[a1] - l[a2]) <= 1.2 * a:
            ps = [max((j for j in sh if x < j < y), key=lambda j: h[j], default=None) for x, y in ((a1, cab), (cab, a2))]
            if None not in ps:
                cu = float(np.mean([h[j] for j in ps]))
                if px < cu + 2 * (cu - l[cab]):
                    _fig("HCH invertido", 1, cu, cu + (cu - l[cab]), l[a2] - 0.2 * a, px > cu)
    # Triangulos, canales y rangos: rectas por los ultimos 3 maximos y 3 minimos
    if len(sh) >= 3 and len(sl) >= 3:
        mh, bh = _pendiente(sh[-3:], h[sh[-3:]])
        ml, bl = _pendiente(sl[-3:], l[sl[-3:]])
        techo, suelo = mh * (n - 1) + bh, ml * (n - 1) + bl
        ini = min(sh[-3], sl[-3])
        altura = (mh * ini + bh) - (ml * ini + bl)
        plano = 0.05 * a                                   # pendiente "plana" por vela
        if techo > suelo and altura > 0:
            if abs(mh) <= plano and abs(ml) <= plano:
                nombre, dir_ = "Rango lateral", 0
            elif mh < -plano and ml > plano:
                nombre, dir_ = "Triángulo simétrico", 0
            elif abs(mh) <= plano and ml > plano:
                nombre, dir_ = "Triángulo ascendente", 1
            elif mh < -plano and abs(ml) <= plano:
                nombre, dir_ = "Triángulo descendente", -1
            elif mh > plano and ml > plano and abs(mh - ml) <= 0.5 * max(abs(mh), abs(ml)):
                nombre, dir_ = "Canal alcista", 1
            elif mh < -plano and ml < -plano and abs(mh - ml) <= 0.5 * max(abs(mh), abs(ml)):
                nombre, dir_ = "Canal bajista", -1
            else:
                nombre, dir_ = None, 0
            if nombre:
                fuera_arriba, fuera_abajo = px > techo, px < suelo
                if dir_ >= 0 or fuera_arriba:
                    _fig(f"{nombre} (ruptura arriba)", 1, techo, techo + altura, suelo, fuera_arriba)
                if dir_ <= 0 or fuera_abajo:
                    _fig(f"{nombre} (ruptura abajo)", -1, suelo, suelo - altura, techo, fuera_abajo)
    return figs


def fibonacci(df, k=3, ventana=150):
    """Retrocesos y extensiones del ultimo impulso entre swings."""
    d = df.tail(ventana)
    h, l = d["high"].to_numpy(), d["low"].to_numpy()
    sh, sl = swings(d, k)
    if not sh or not sl:
        return None
    if sh[-1] > sl[-1]:                                   # ultimo impulso alcista: de minimo a maximo
        lo_i = max([j for j in sl if j < sh[-1]] or [sl[-1]])
        a0, a1, dir_ = l[lo_i], h[sh[-1]], 1
    else:
        hi_i = max([j for j in sh if j < sl[-1]] or [sh[-1]])
        a0, a1, dir_ = h[hi_i], l[sl[-1]], -1
    rng = a1 - a0
    niveles = {f"{x:g}": float(a1 - x * rng) for x in (0.382, 0.5, 0.618, 0.786)}
    ext = {f"{x:g}": float(a0 + x * rng) for x in (1.272, 1.618)}
    return {"dir": dir_, "desde": float(a0), "hasta": float(a1), "retrocesos": niveles, "extensiones": ext}


def indicadores(df):
    c = df["close"]
    e20, e50 = c.ewm(span=20, adjust=False).mean(), c.ewm(span=50, adjust=False).mean()
    e200 = c.ewm(span=200, adjust=False).mean()
    return {"px": float(c.iloc[-1]), "ema20": float(e20.iloc[-1]), "ema50": float(e50.iloc[-1]),
            "ema200": float(e200.iloc[-1]), "rsi": float(_rsi(c).iloc[-1]), "adx": float(adx(df).iloc[-1]),
            "atr": float(atr(df).iloc[-1])}


def _sesgo_txt(t):
    return "alcista" if t > 0 else "bajista" if t < 0 else "lateral"


def analisis_mercado(nombre, tf="15m", cargar=obtener):
    """Todo lo que el motor detecta en un mercado y temporalidad (base de los comandos del chat)."""
    df = _velas(nombre, tf, cargar)
    try:
        d1 = _velas(nombre, "1h", cargar) if tf != "1h" else df
    except Exception:
        d1 = df
    est, est1 = leer_estructura(df), leer_estructura(d1)
    ind = indicadores(df)
    zonas = zonas_oferta_demanda(df)
    px, a = ind["px"], ind["atr"]
    dem = sorted([z for z in zonas if z["d"] == 1 and z["prox"] <= px], key=lambda z: px - z["prox"])
    ofe = sorted([z for z in zonas if z["d"] == -1 and z["prox"] >= px], key=lambda z: z["prox"] - px)
    fv = fvg_abiertos(df)
    sesgo = est1["tendencia"] or est["tendencia"]
    if not sesgo:
        sesgo = 1 if ind["px"] > ind["ema200"] and ind["ema20"] > ind["ema50"] else \
            -1 if ind["px"] < ind["ema200"] and ind["ema20"] < ind["ema50"] else 0
    return {"activo": nombre, "tf": tf, "df": df, "est": est, "est1": est1, "ind": ind, "dem": dem, "ofe": ofe,
            "fvg": fv, "figs": figuras_chartistas(df), "fib": fibonacci(df), "sesgo": sesgo, "px": px, "atr": a,
            "noticia": noticia_cercana(nombre) if nombre in MONEDAS else None}


def _zona_txt(z):
    return f"{z['tipo']} {fmt(min(z['prox'], z['dist']))}-{fmt(max(z['prox'], z['dist']))} ({z['estado']})"


def escenarios_de(m):
    """Escenario principal (a favor del sesgo) y alternativo (si se rompe la invalidacion), con niveles."""
    px, a, s = m["px"], m["atr"], m["sesgo"] or (1 if m["est"]["evento_dir"] >= 0 else -1)
    rng = m["est"].get("rango") or (px - 3 * a, px + 3 * a)
    if s > 0:
        zona = m["dem"][0] if m["dem"] else None
        entrada = zona["prox"] if zona else max(rng[0], px - a)
        inval = (zona["dist"] if zona else rng[0]) - 0.2 * a
        obj = m["ofe"][0]["prox"] if m["ofe"] else max(rng[1], px + 2 * a)
        obj = max(obj, entrada + 2 * (entrada - inval))
        alt_obj = m["dem"][1]["prox"] if len(m["dem"]) > 1 else inval - 2 * a
    else:
        zona = m["ofe"][0] if m["ofe"] else None
        entrada = zona["prox"] if zona else min(rng[1], px + a)
        inval = (zona["dist"] if zona else rng[1]) + 0.2 * a
        obj = m["dem"][0]["prox"] if m["dem"] else min(rng[0], px - 2 * a)
        obj = min(obj, entrada - 2 * (inval - entrada))
        alt_obj = m["ofe"][1]["prox"] if len(m["ofe"]) > 1 else inval + 2 * a
    return {"dir": s, "entrada": float(entrada), "invalidacion": float(inval), "objetivo": float(obj),
            "zona": zona, "alt_objetivo": float(alt_obj), "rr": abs(obj - entrada) / max(abs(entrada - inval), 1e-12)}


def texto_lectura_mercado(m):
    """Las 5 lineas: que manda, que implica, que espera, riesgo y que vigilar (+ detalle)."""
    e, e1, ind, esc = m["est"], m["est1"], m["ind"], escenarios_de(m)
    dir_txt = "compras" if esc["dir"] > 0 else "ventas"
    figs = [f for f in m["figs"] if f["estado"] == "confirmada"] or m["figs"]
    lin = [f"🧭 LECTURA {m['activo']} ({m['tf']}) · precio {fmt(m['px'])}",
           f"1️⃣ Qué manda: estructura 1H {_sesgo_txt(e1['tendencia'])} ({e1['etiquetas'] or '-'}), "
           f"{m['tf']} {_sesgo_txt(e['tendencia'])} ({e['etiquetas'] or '-'})"
           + (f" · último {e['evento']} hace {e['evento_hace']} velas" if e.get("evento") else ""),
           f"2️⃣ Qué implica: sesgo de {dir_txt}; precio "
           + ("sobre" if ind["px"] > ind["ema200"] else "bajo") + f" la EMA200 ({fmt(ind['ema200'])}), "
           f"RSI {ind['rsi']:.0f}, ADX {ind['adx']:.0f} ({'con tendencia' if ind['adx'] >= 25 else 'sin tendencia clara'})",
           f"3️⃣ Qué espera: retroceso a {fmt(esc['entrada'])}"
           + (f" ({_zona_txt(esc['zona'])})" if esc["zona"] else "") + f" para buscar {dir_txt} hacia {fmt(esc['objetivo'])}",
           f"4️⃣ Riesgo: invalidación en {fmt(esc['invalidacion'])} · ATR {fmt(m['atr'])}"
           + (f" · 📰 {m['noticia']['moneda']} {m['noticia']['titulo']}" if m.get("noticia") else ""),
           "5️⃣ Vigilar: " + " · ".join(
               ([f"{figs[0]['figura']} ({figs[0]['estado']}, cuello {fmt(figs[0]['cuello'])})"] if figs else [])
               + ([f"oferta {fmt(m['ofe'][0]['prox'])}"] if m["ofe"] else [])
               + ([f"demanda {fmt(m['dem'][0]['prox'])}"] if m["dem"] else [])
               + ([f"FVG {fmt(m['fvg'][-1][1])}-{fmt(m['fvg'][-1][2])}"] if m["fvg"] else [])) or "sin niveles cercanos"]
    if m["fib"]:
        f = m["fib"]
        lin.append("📐 Fibonacci del último impulso " + ("alcista" if f["dir"] > 0 else "bajista") + ": "
                   + " · ".join(f"{k} {fmt(v)}" for k, v in f["retrocesos"].items()))
    return "\n".join(lin)


def texto_capital(nombre, cargar=obtener):
    """Estado del setup de CAPITAL TRADING (estructura + liquidez) en M15 y del gatillo en M5."""
    p = dict(PARAMS_DEFAULT)
    ahora = _ts_utc(datetime.now(UTC))
    tipo = ACTIVOS[nombre]["tipo"]
    lin = [f"🏦 CAPITAL TRADING · {nombre}"]
    for tf, fn in (("15m", evaluar_ct_bloque), ("5m", evaluar_ct_confirma)):
        try:
            df = solo_cerradas(cargar(nombre, tf), tf, ahora)
            d, s = fn(nombre, tipo, df, None, p, ahora)
        except Exception as e:
            d, s = {"Estado": f"sin datos ({e})"}, None
        nom = "Bloque M15 (orden límite)" if tf == "15m" else "Confirmación M5 (a mercado)"
        if s:
            lin.append(f"✅ {nom}: {s['dir']} · entrada {fmt(s['entrada'])} · stop {fmt(s['sl'])} · objetivo "
                       f"{fmt(s['tp1'])}\n   {s['confluencias']}")
        else:
            lin.append(f"⏳ {nom}: {d.get('Estado', '-')}")
    lin.append("ℹ️ En pruebas: aún no envía alertas automáticas hasta pasar el backtest a 2 años.")
    return "\n".join(lin)


def texto_figuras(m):
    if not m["figs"]:
        return f"🔺 {m['activo']} ({m['tf']}): no veo figuras chartistas claras en las últimas 150 velas."
    lin = [f"🔺 Figuras en {m['activo']} ({m['tf']}) · precio {fmt(m['px'])}"]
    for f in m["figs"]:
        ic = "🟢" if f["dir"] > 0 else "🔴"
        lin.append(f"{ic} {f['figura']} · {f['estado']}\n   cuello {fmt(f['cuello'])} → objetivo {fmt(f['objetivo'])}"
                   f" · invalidación {fmt(f['invalidacion'])}")
    return "\n".join(lin)


def texto_escenarios(m):
    esc = escenarios_de(m)
    pr = "ALCISTA 🟢" if esc["dir"] > 0 else "BAJISTA 🔴"
    al = "BAJISTA 🔴" if esc["dir"] > 0 else "ALCISTA 🟢"
    cond = "cierre por debajo" if esc["dir"] > 0 else "cierre por encima"
    return (f"🗺️ Escenarios {m['activo']} ({m['tf']}) · precio {fmt(m['px'])}\n"
            f"Principal {pr}: zona de entrada {fmt(esc['entrada'])} → objetivo {fmt(esc['objetivo'])} "
            f"(ratio 1:{esc['rr']:.1f}), mientras no haya {cond} de {fmt(esc['invalidacion'])}.\n"
            f"Alternativo {al}: si hay {cond} de {fmt(esc['invalidacion'])}, el siguiente nivel es "
            f"{fmt(esc['alt_objetivo'])}.")


def plan_operativo(nombre, cargar=obtener):
    """Plan por temporalidades: 1h da la direccion, 15m la estructura, 5m el gatillo."""
    ms = {}
    for tf in ("5m", "15m", "1h"):
        try:
            ms[tf] = analisis_mercado(nombre, tf, cargar)
        except Exception:
            pass
    if "15m" not in ms:
        return f"No hay datos de {nombre} ahora mismo."
    votos = [m["sesgo"] for m in ms.values()]
    acuerdo = sum(v == ms["15m"]["sesgo"] for v in votos)
    esc = escenarios_de(ms["15m"])
    px = ms["15m"]["px"]
    if esc["dir"] == 0 or acuerdo < 2 or esc["rr"] < CUENTA.get("rr_min", 1.5):
        ver, nivel = "ESPERAR ⏸️", "C"
    else:
        ver = "BUSCAR COMPRAS 🟢" if esc["dir"] > 0 else "BUSCAR VENTAS 🔴"
        nivel = "A" if acuerdo == 3 else "B"
    pct = CUENTA["riesgo_nivel"].get(nivel, 0)
    lin = [f"🧠 PLAN {nombre} · precio {fmt(px)}",
           "Temporalidades: " + " · ".join(f"{tf} {_sesgo_txt(m['sesgo'])}" for tf, m in ms.items()),
           f"Veredicto: {ver} · nivel {nivel}" + (f" (arriesgar {pct:g}%)" if pct else " (no operar)"),
           f"Entrada: {fmt(esc['entrada'])} · Stop: {fmt(esc['invalidacion'])} · Objetivo: {fmt(esc['objetivo'])} "
           f"(1:{esc['rr']:.1f})",
           f"Condición: esperar en 5m una vela que cierre a favor dentro de la zona; si cierra más allá de "
           f"{fmt(esc['invalidacion'])}, el plan se cancela.",
           "Gestión: al llegar a 1R mueve el stop a la entrada; cierra la mitad en 2R y deja correr el resto."]
    return "\n".join(lin)


def consejo_posicion(nombre, lado, entrada, stop=None, cargar=obtener):
    """'Estoy comprado/vendido desde X, ¿que hago?': R actual, estructura y que hacer."""
    m = analisis_mercado(nombre, "15m", cargar)
    d = 1 if lado > 0 else -1
    px, a = m["px"], m["atr"]
    stop = stop if stop is not None else (escenarios_de(m)["invalidacion"] if m["sesgo"] == d else entrada - d * 1.5 * a)
    if (entrada - stop) * d <= 0:                      # stop del lado equivocado: uno tecnico de 1,5 ATR
        stop = entrada - d * 1.5 * a
    riesgo = abs(entrada - stop) or a
    r_act = (px - entrada) * d / riesgo
    a_favor = m["sesgo"] == d
    if (px - stop) * d <= 0:
        acc = "el precio ya pasó tu stop: cierra la operación y no promedies a la contra."
    elif r_act <= -0.8:
        acc = "estás cerca del stop: respétalo, no lo muevas en contra."
    elif not a_favor and r_act > 0:
        acc = "la estructura ya no te acompaña: asegura (cierra parcial o stop a la entrada)."
    elif not a_favor:
        acc = "la estructura va en contra: reduce o cierra si se confirma un cierre más allá de tu stop."
    elif r_act >= 2:
        acc = "ya vas en 2R o más: toma parcial y sube el stop bajo el último mínimo." if d > 0 else \
            "ya vas en 2R o más: toma parcial y baja el stop sobre el último máximo."
    elif r_act >= 1:
        acc = "vas en 1R+: mueve el stop a la entrada (break-even) y deja correr."
    else:
        acc = "la estructura te acompaña: mantén con el stop original."
    obj = m["ofe"][0]["prox"] if d > 0 and m["ofe"] else m["dem"][0]["prox"] if d < 0 and m["dem"] else entrada + d * 2 * riesgo
    return (f"📍 POSICIÓN {'LARGA' if d > 0 else 'CORTA'} {nombre} desde {fmt(entrada)}\n"
            f"Precio {fmt(px)} · stop {fmt(stop)} · vas en {r_act:+.2f}R\n"
            f"Estructura 15m {_sesgo_txt(m['est']['tendencia'])}, 1H {_sesgo_txt(m['est1']['tendencia'])} → "
            f"{'a favor' if a_favor else 'en contra'}\n"
            f"Siguiente objetivo: {fmt(obj)}\n👉 Qué haría: {acc}")


def informe_diario_pro(estado):
    """Radiografia del diario en vivo: diagnostico, patrones y contrato para la semana."""
    dia = [x for x in estado.d.get("diario", []) if x.get("R") is not None]
    if len(dia) < 5:
        return "📒 Aún hay pocas operaciones cerradas en el diario (menos de 5) para un diagnóstico serio."
    df = pd.DataFrame(dia)
    df["hora"] = pd.to_datetime(df["enviada"], errors="coerce").dt.hour
    R = df["R"]
    lin = [f"🩻 INFORME DEL DIARIO · {len(df)} operaciones · {R.sum():+.1f}R · aciertos {100 * (R > 0).mean():.0f}% · "
           f"media {R.mean():+.2f}R"]
    pat = []
    for col, nom in (("estrategia", "Estrategia"), ("activo", "Mercado"), ("nivel", "Nivel"), ("hora", "Hora NY")):
        if col not in df or df[col].isna().all():
            continue
        g = df.groupby(col)["R"].agg(["size", "mean", "sum"])
        g = g[g["size"] >= 3]
        if g.empty:
            continue
        mejor, peor = g["mean"].idxmax(), g["mean"].idxmin()
        lin.append(f"• {nom}: mejor {mejor} ({g.loc[mejor, 'mean']:+.2f}R, {int(g.loc[mejor, 'size'])} ops) · "
                   f"peor {peor} ({g.loc[peor, 'mean']:+.2f}R, {int(g.loc[peor, 'size'])} ops)")
        if g.loc[peor, "mean"] < -0.2:
            pat.append((nom, peor, g.loc[peor, "mean"]))
    racha = 0
    for r in R[::-1]:
        if r < 0:
            racha += 1
        else:
            break
    if racha >= 3:
        lin.append(f"⚠️ Vienes de {racha} pérdidas seguidas: baja el riesgo a nivel B hasta cortar la racha.")
    lin.append("\n📜 CONTRATO DE LA SEMANA")
    reglas = [f"No operar {nom.lower()} {val} (media {m:+.2f}R)" for nom, val, m in pat[:3]]
    reglas.append(f"Máximo {FRENO['max_racha_perdidas']} pérdidas seguidas o {abs(FRENO['max_perdida_dia_R']):g}R al día y paro.")
    reglas.append(f"Solo señales con ratio ≥ 1:{CUENTA.get('rr_min', 1.5):g} y riesgo total ≤ {CUENTA.get('riesgo_total_max_pct', 6):g}%.")
    lin += [f"{i + 1}. {r}" for i, r in enumerate(reglas)]
    return "\n".join(lin)


AYUDA_CHAT = ("🤖 Puedo analizar cualquier mercado que vigilo. Escríbeme así:\n"
              "• /lectura oro 15m — las 5 líneas (qué manda, implica, espera, riesgo, vigilar)\n"
              "• /figuras eurusd — figuras chartistas con cuello, objetivo e invalidación\n"
              "• /escenarios btc — principal y alternativo con niveles\n"
              "• /plan sp500 — plan por temporalidades con entrada, stop, objetivo y gestión\n"
              "• /posicion oro long 4050 4030 — ¿qué hago con mi operación? (stop opcional)\n"
              "• /grafico oro 15m — solo el gráfico con zonas, figuras y niveles dibujados\n"
              "• /capital oro — setup de Capital Trading (bloque M15 + confirmación M5)\n"
              "• /diario — radiografía del diario y contrato de la semana\n"
              "• /estado — operaciones abiertas y riesgo en juego\n"
              "También vale texto libre: «¿pa dónde va el oro?», «¿hay un doble techo en el euro?», "
              "«dame los escenarios de btc». Los análisis llegan con su gráfico 📈 "
              "(añade «solo texto» si no lo quieres).")


# ----------------------------------------------------------------- GRAFICO CON LOS NIVELES DIBUJADOS
COLORES_GRAF = {"fondo": "#0f1419", "panel": "#151b23", "texto": "#c9d1d9", "rejilla": "#232b36",
                "sube": "#26a69a", "baja": "#ef5350", "demanda": "#26a69a", "oferta": "#ef5350",
                "fvg": "#8b949e", "ema20": "#f2cc60", "ema50": "#58a6ff", "ema200": "#bc8cff",
                "entrada": "#58a6ff", "stop": "#ef5350", "objetivo": "#26a69a", "cuello": "#f2cc60"}


def grafico_mercado(m, niveles=None, figuras=True, velas=120, titulo=None):
    """PNG (bytes) con las ultimas velas, EMAs, zonas, FVG, figuras chartistas y los niveles del plan.
    'niveles' = lista de (etiqueta, precio, clave_de_color). Devuelve None si matplotlib no esta instalado."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Rectangle
    except Exception:
        return None
    import io
    C = COLORES_GRAF
    df = m["df"].tail(velas)
    n = len(df)
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    cierre = m["df"]["close"]
    emas = {k: cierre.ewm(span=s, adjust=False).mean().tail(velas).to_numpy() for k, s in
            (("ema20", 20), ("ema50", 50), ("ema200", 200))}
    fig, ax = plt.subplots(figsize=(11, 6), dpi=110)
    fig.patch.set_facecolor(C["fondo"])
    ax.set_facecolor(C["panel"])
    x = np.arange(n)
    ancho = 0.6
    for i in range(n):                                   # velas
        col = C["sube"] if c[i] >= o[i] else C["baja"]
        ax.vlines(i, l[i], h[i], color=col, linewidth=0.8)
        ax.add_patch(Rectangle((i - ancho / 2, min(o[i], c[i])), ancho, max(abs(c[i] - o[i]), 1e-12),
                               color=col, linewidth=0))
    for k in ("ema20", "ema50", "ema200"):
        ax.plot(x, emas[k], color=C[k], linewidth=1.1, label=k.upper())
    y_min, y_max = float(l.min()), float(h.max())
    margen = (y_max - y_min) * 0.06
    xmax = n + 14                                        # espacio a la derecha para las etiquetas

    def _zona(z):
        a, b = sorted((z["prox"], z["dist"]))
        ax.add_patch(Rectangle((max(n - 60, 0), a), xmax - max(n - 60, 0), b - a, color=C[z["tipo"]], alpha=0.16,
                               linewidth=0))
        ax.text(xmax - 0.5, (a + b) / 2, f"{z['tipo']} ({z['estado']})", color=C[z["tipo"]], fontsize=7.5,
                ha="right", va="center")

    for z in (m["dem"][:2] + m["ofe"][:2]):
        if y_min - 4 * margen < z["prox"] < y_max + 4 * margen:
            _zona(z)
    for d, a, b in m["fvg"][-3:]:
        ax.add_patch(Rectangle((n - 25, a), 25 + 6, b - a, color=C["fvg"], alpha=0.22, linewidth=0))
    if figuras:
        for f in m["figs"][:3]:
            col = C["sube"] if f["dir"] > 0 else C["baja"]
            ax.hlines(f["cuello"], n - 50, xmax, colors=C["cuello"], linestyles="--", linewidth=1)
            ax.text(n - 50, f["cuello"], f"  {f['figura']} · cuello", color=C["cuello"], fontsize=7.5, va="bottom")
            ax.annotate("", xy=(n + 6, f["objetivo"]), xytext=(n + 6, f["cuello"]),
                        arrowprops=dict(arrowstyle="->", color=col, lw=1.4))
            ax.text(n + 7, f["objetivo"], f"obj. {fmt(f['objetivo'])}", color=col, fontsize=7.5, va="center")
    for etiqueta, precio, clave in (niveles or []):
        if precio is None:
            continue
        ax.hlines(precio, 0, xmax, colors=C.get(clave, C["texto"]), linewidth=1.3)
        ax.text(xmax - 0.5, precio, f"{etiqueta} {fmt(precio)}", color=C.get(clave, C["texto"]), fontsize=8.5,
                ha="right", va="bottom", fontweight="bold")
    todos = [y_min, y_max] + [p for _, p, _ in (niveles or []) if p is not None]
    if figuras:
        todos += [f["objetivo"] for f in m["figs"][:3]]
    lo, hi = min(todos), max(todos)
    rango = hi - lo
    ax.set_ylim(lo - 0.05 * rango, hi + 0.05 * rango)
    ax.set_xlim(-1, xmax)
    px = m["px"]
    ax.axhline(px, color=C["texto"], linewidth=0.6, linestyle=":")
    ax.text(-0.5, px, f" {fmt(px)}", color=C["texto"], fontsize=8, va="bottom")
    paso = max(n // 6, 1)
    ax.set_xticks(x[::paso])
    ax.set_xticklabels([t.tz_convert(NY).strftime("%d/%m %H:%M") for t in df.index[::paso]], fontsize=7.5)
    ax.tick_params(colors=C["texto"], labelsize=7.5)
    for s in ax.spines.values():
        s.set_color(C["rejilla"])
    ax.grid(color=C["rejilla"], linewidth=0.5)
    ax.yaxis.tick_right()
    ax.set_title(titulo or f"{m['activo']} · {m['tf']} · hora NY", color=C["texto"], fontsize=11, loc="left")
    ax.legend(loc="upper left", fontsize=7.5, facecolor=C["panel"], edgecolor=C["rejilla"], labelcolor=C["texto"])
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()


def _niveles_escenario(m):
    esc = escenarios_de(m)
    return [("Entrada", esc["entrada"], "entrada"), ("Stop", esc["invalidacion"], "stop"),
            ("Objetivo", esc["objetivo"], "objetivo")]


def imagen_alerta(s, tf):
    """Grafico de la operacion de una alerta: velas, zonas y lineas de entrada, stop y objetivo(s)."""
    try:
        m = analisis_mercado(s["activo"], tf, obtener)
    except Exception as e:
        print(f"  ! Imagen de la alerta {s['activo']}: {e}", flush=True)
        return None
    niv = [("Entrada", float(s["entrada"]), "entrada"), ("Stop", float(s["sl"]), "stop")]
    if s.get("tp1") is not None:
        niv.append(("TP1", float(s["tp1"]), "objetivo"))
    if s.get("tp2") is not None:
        niv.append(("TP2", float(s["tp2"]), "objetivo"))
    try:
        return grafico_mercado(m, niv, figuras=False,
                               titulo=f"{'🟢 LONG' if s['bias'] > 0 else '🔴 SHORT'} {s['activo']} · {tf} · "
                                      f"{s['estrategia']}".replace("🟢 ", "").replace("🔴 ", ""))
    except Exception as e:
        print(f"  ! Grafico de la alerta {s['activo']}: {e}", flush=True)
        return None


def enviar_foto(png, texto):
    """Foto + texto a todos los chats. Si el texto cabe en el pie (1024) va junto; si no, foto y luego el texto."""
    token = secreto("TELEGRAM_TOKEN")
    ids = [i.strip() for i in secreto("TELEGRAM_CHAT_IDS").replace(";", ",").split(",") if i.strip()]
    if not token or not ids:
        return False, "Faltan TELEGRAM_TOKEN / TELEGRAM_CHAT_IDS"
    errores = []
    texto = con_encabezado(texto)
    for chat_id in ids:
        try:
            pie = texto if len(texto) <= 1024 else texto.split("\n")[0]
            r = enviar_foto_telegram(token, chat_id, png, pie)
            if not r.ok:
                errores.append(f"{chat_id}: {r.status_code} {r.text[:120]}")
                continue
            if len(texto) > 1024:
                for parte in trozos_telegram(texto):
                    r2 = _post_telegram(token, chat_id, parte)
                    if not r2.ok:
                        errores.append(f"{chat_id}: {r2.status_code} {r2.text[:120]}")
                        break
        except Exception as e:
            errores.append(f"{chat_id}: {e}")
    return (not errores), ("; ".join(errores) or "Enviado")


def enviar_foto_telegram(token, chat_id, png, pie=""):
    """Manda una imagen al chat (sendPhoto). El pie se limita a 1024 caracteres."""
    espera = TG_PAUSA - (time.time() - _TG["ultimo"])
    if espera > 0:
        _dormir(espera)
    r = requests.post(f"https://api.telegram.org/bot{token}/sendPhoto", data={"chat_id": chat_id, "caption": pie[:1024]},
                      files={"photo": ("grafico.png", png, "image/png")}, timeout=30)
    _TG["ultimo"] = time.time()
    return r


def responder(texto, estado=None, cargar=obtener):
    """Convierte un mensaje del chat en (texto, imagen PNG o None). Los analisis de mercado llevan su grafico."""
    t = _norm(texto).strip()
    if not t:
        return None, None
    if t.startswith(("/start", "/ayuda", "/help")) or t in ("hola", "ayuda", "que sabes hacer", "que sabes hacer?"):
        return AYUDA_CHAT, None
    if t.startswith("/diario") or "informe del diario" in t or "como voy" in t:
        return (informe_diario_pro(estado) if estado else "Sin diario disponible."), None
    if t.startswith("/estado"):
        ab = estado.d.get("abiertas", []) if estado else []
        en_juego = sum(float(o.get("riesgo_pct") or CUENTA["riesgo_pct"]) for o in ab)
        return (f"📊 {len(ab)} operaciones abiertas · riesgo en juego {en_juego:g}% de "
                f"{CUENTA.get('riesgo_total_max_pct', 6):g}%\n"
                + "\n".join(f"• {o['activo']} {o['dir']} · {o['estrategia']} · nivel {o.get('nivel') or '-'}"
                            for o in ab)), None
    nombre = buscar_activo(t)
    if not nombre:
        return ("No reconozco el mercado. Prueba con: oro, plata, btc, eurusd, gbpusd, usdjpy, usdcad, sp500, nasdaq, "
                "dow, dax, ftse, nikkei, eurostoxx, cac, wti, brent.\n\n"
                + AYUDA_CHAT), None
    tf = buscar_tf(t)
    sin_foto = "sin grafico" in t or "solo texto" in t

    def _foto(m, niveles=None, figuras=True, titulo=None):
        if sin_foto:
            return None
        try:
            return grafico_mercado(m, niveles, figuras, titulo=titulo)
        except Exception as e:
            print(f"  ! Grafico {nombre}: {e}", flush=True)
            return None

    try:
        if t.startswith("/posicion") or "comprado" in t or "vendido" in t:
            import re
            limpio = re.sub(r"\b(\d+m|m\d+|\d+h|h\d+|sp500|us500|us100|us30|dj30|ger40|de40|nas100)\b", " ", t)
            nums = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", limpio)]
            if not nums:
                return "Dime el precio de entrada, p. ej.: /posicion oro long 4050 4030", None
            lado = -1 if any(w in t for w in ("short", "vend", "corto")) else 1
            txt = consejo_posicion(nombre, lado, nums[0], nums[1] if len(nums) > 1 else None, cargar)
            m = analisis_mercado(nombre, "15m", cargar)
            stop = nums[1] if len(nums) > 1 else None
            niv = [("Tu entrada", nums[0], "entrada")] + ([("Tu stop", stop, "stop")] if stop else [])
            return txt, _foto(m, niv, figuras=False, titulo=f"{nombre} · tu posición · 15m")
        if t.startswith("/capital") or "capital trading" in t:
            return texto_capital(nombre, cargar), None
        if t.startswith("/plan") or any(w in t for w in ("plan", "entro", "compro", "vendo", "compara")):
            m = analisis_mercado(nombre, "15m", cargar)
            return plan_operativo(nombre, cargar), _foto(m, _niveles_escenario(m), figuras=False,
                                                         titulo=f"{nombre} · plan · 15m")
        if t.startswith("/grafico") or "grafico" in t or "dibuja" in t or "traza" in t:
            m = analisis_mercado(nombre, tf, cargar)
            return f"📈 {nombre} ({tf}) · precio {fmt(m['px'])}", _foto(m, _niveles_escenario(m))
        m = analisis_mercado(nombre, tf, cargar)
        if t.startswith("/figuras") or any(w in t for w in ("figura", "chartist", "doble", "hch", "hombro",
                                                            "triangulo", "canal")):
            return texto_figuras(m), _foto(m, figuras=True)
        if t.startswith("/escenario") or any(w in t for w in ("escenario", "si rompe", "que pasa si")):
            return texto_escenarios(m), _foto(m, _niveles_escenario(m), figuras=False)
        return texto_lectura_mercado(m), _foto(m, _niveles_escenario(m))
    except Exception as e:
        return f"No pude analizar {nombre} ahora mismo ({e}). Inténtalo en unos minutos.", None


def responder_chat(texto, estado=None, cargar=obtener):
    """Solo el texto de la respuesta (sin grafico)."""
    return responder(texto, estado, cargar)[0]


def atender_telegram(estado, cargar=obtener):
    """Lee los mensajes nuevos del chat (getUpdates) y responde con texto y grafico. Solo chats autorizados."""
    token = secreto("TELEGRAM_TOKEN")
    permitidos = {i.strip() for i in secreto("TELEGRAM_CHAT_IDS").replace(";", ",").split(",") if i.strip()}
    if not token or not permitidos:
        return 0
    try:
        r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates",
                         params={"offset": estado.d.get("tg_offset", 0), "timeout": 0}, timeout=15).json()
    except Exception:
        return 0
    n = 0
    for u in r.get("result", []):
        estado.d["tg_offset"] = u["update_id"] + 1
        msg = u.get("message") or u.get("edited_message") or {}
        chat = str((msg.get("chat") or {}).get("id", ""))
        if chat not in permitidos or not msg.get("text"):
            continue
        txt, png = responder(msg["text"], estado, cargar)
        txt = con_encabezado(txt) if txt else txt
        if png:
            try:
                enviar_foto_telegram(token, chat, png, ENCABEZADO)
            except Exception as e:
                print(f"  ! Foto al chat: {e}", flush=True)
        if txt:
            for parte in trozos_telegram(txt):
                try:
                    _post_telegram(token, chat, parte)
                except Exception:
                    pass
            n += 1
    return n


# ================================================================= PANEL STREAMLIT
def panel():
    import plotly.graph_objects as go
    import streamlit as st

    st.set_page_config(page_title="Bot Pro · Quant Terminal", page_icon="🏛️", layout="wide")
    try:                                       # st.secrets tiene prioridad sobre el codigo
        for k in ("TELEGRAM_TOKEN", "TELEGRAM_CHAT_IDS"):
            if k in st.secrets:
                v = st.secrets[k]
                os.environ[k] = ",".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v)
    except Exception:
        pass

    @st.cache_data(ttl=120, show_spinner=False)
    def cargar(nombre, tf):
        return obtener(nombre, tf)

    @st.cache_data(ttl=3600, show_spinner=False)
    def cargar_hist(nombre, tf, desde):
        return historico(nombre, tf, desde)

    @st.cache_resource
    def memoria():
        return Estado("estado.json")

    @st.cache_resource
    def motor_fondo():
        """Motor 24/7 dentro del servidor de Streamlit: arranca UNA vez y sigue escaneando aunque
        nadie tenga la pagina abierta (mientras el servidor este despierto)."""
        import threading
        info = {"inicio": datetime.now(NY), "ultimo": None, "senales": 0, "error": ""}

        def bucle():
            mem = memoria()
            ok, msg = enviar_telegram(f"✅ Bot Pro activo (motor 24/7 en Streamlit) · "
                                      f"{datetime.now(NY):%a %d/%m %H:%M} NY\nMercados: {', '.join(ACTIVOS)}\n"
                                      f"Temporalidades: {' y '.join(CUENTA['tfs'])}")
            info["error"] = "" if ok else explicar_error_telegram(msg)
            primera = True
            while True:
                try:
                    try:
                        seguir_abiertas(mem)
                        revisar_freno(mem)
                    except Exception as e:
                        info["error"] = f"Diario: {e}"
                    n, filas = escanear_varios(CUENTA["tfs"], dict(PARAMS_DEFAULT), mem, verbose=False)
                    info["ultimo"], info["senales"] = datetime.now(NY), info["senales"] + n
                    if primera:
                        enviar_telegram(f"📋 Estado del escaner ({' + '.join(CUENTA['tfs'])})\n"
                                        + resumen_estado(filas)[:3800])
                        primera = False
                except Exception as e:
                    info["error"] = str(e)
                mem.guardar()
                seg = min(TF_MIN[t] for t in CUENTA["tfs"]) * 60
                time.sleep(seg - (time.time() % seg) + 20)    # 20 s despues de cada cierre de vela

        threading.Thread(target=bucle, daemon=True, name="motor-24-7").start()
        return info

    fondo = motor_fondo() if CUENTA.get("motor_streamlit") else {
        "inicio": datetime.now(NY), "ultimo": None, "senales": 0,
        "error": "Motor apagado: las alertas las envía GitHub Actions (CUENTA['motor_streamlit'] = False)"}

    sb = st.sidebar
    sb.title("🌐 Configuración")
    estrategias = sb.multiselect("Estrategias", list(ESTRATEGIAS), list(ESTRATEGIAS),
                                 help="SMC = Order Block + OTE + FVG + POC · Barrido = liquidez PDH/PDL/Asia + "
                                      "cambio de estructura, sin indicadores")
    activo = sb.selectbox("Activo (gráfico):", list(ACTIVOS))
    tf = sb.selectbox("Temporalidad del gráfico y la tabla:", ["5m", "15m"])
    min_score = sb.slider("Score mínimo SMC (de 4)", 0, 4, PARAMS_DEFAULT["min_score"])
    banco = sb.number_input("Bank ($)", 1.0, 1_000_000.0, float(PARAMS_DEFAULT["banco"]))
    riesgo = sb.number_input("Riesgo por operación (%)", 0.1, 10.0, float(PARAMS_DEFAULT["riesgo"]))
    fib = sb.slider("Zona OTE Fibonacci", 0.30, 1.00, PARAMS_DEFAULT["fib"], 0.01)
    sb.markdown("**Killzones (hora NY)** · vacío = sin filtro")
    kz = {t: sb.multiselect(t.capitalize(), list(KILLZONES), KZ_DEFAULT[t], key=f"kz_{t}") for t in KZ_DEFAULT}
    sb.caption(" · ".join(f"{k} {a:02.0f}-{b:02.0f}h" for k, (a, b) in KILLZONES.items()))
    auto = sb.checkbox("Auto-escaneo cada 5 min", True)
    enviar = sb.checkbox("Enviar también desde el panel (con tus ajustes)", False,
                         help="El motor 24/7 ya envía las alertas con los ajustes por defecto. Actívalo solo si "
                              "quieres alertas con los ajustes de esta barra lateral.")
    if sb.button("🔔 Probar Telegram ahora"):
        ok, msg = enviar_telegram("✅ Prueba de Bot Pro")
        (sb.success if ok else sb.error)(msg if ok else f"No se pudo enviar: {msg}")
    if sb.button("⚡ Forzar escaneo ahora"):
        cargar.clear()
    p = dict(PARAMS_DEFAULT, min_score=min_score, banco=banco, riesgo=riesgo, fib=fib, kz=kz,
             estrategias=estrategias or list(ESTRATEGIAS))

    st.markdown("# 🏛️ BOT PRO · QUANT TERMINAL")
    st.caption("SMC · Barrido · Tortugas · Ruptura de Londres · contexto 1H → entrada 5m · solo velas cerradas")
    ult = f"{fondo['ultimo']:%H:%M}" if fondo["ultimo"] else "escaneando..."
    (st.error if fondo["error"] else st.success)(
        f"🟢 Motor 24/7 activo desde {fondo['inicio']:%d/%m %H:%M} NY · último escaneo {ult} · "
        f"{fondo['senales']} señales enviadas" + (f" · ⚠️ Telegram: {fondo['error']}" if fondo["error"] else ""))
    t1, t2 = st.tabs(["📡 Escáner", "🧪 Backtest"])

    with t1:
        @st.fragment(run_every=300 if auto else None)
        def escaner():
            mem = memoria()
            with st.spinner("Escaneando mercados..."):
                n, filas = escanear(tf, p, mem if enviar else None, verbose=False, cargar=cargar)
            ahora = datetime.now(NY)
            st.info(f"⚡ {ahora:%a %H:%M} NY · Killzone: {killzone_actual(ahora) or 'ninguna'} · "
                    f"{len(ACTIVOS)} activos · {n} alertas nuevas")
            st.dataframe(pd.DataFrame([{k: v for k, v in f.items() if not k.startswith("_")} for f in filas]),
                         width="stretch", hide_index=True)
            df = cargar(activo, tf)
            if df is not None:
                d = df.tail(150)
                fig = go.Figure(go.Candlestick(x=d.index.tz_convert(NY), open=d["open"], high=d["high"],
                                               low=d["low"], close=d["close"], name=activo))
                for f in filas:
                    if f.get("Activo") != activo:
                        continue
                    if f.get("_vp"):
                        for k, col in (("poc", "#facc15"), ("vah", "#a78bfa"), ("val", "#a78bfa")):
                            fig.add_hline(y=f["_vp"][k], line_dash="dot", line_color=col,
                                          annotation_text=k.upper())
                    if f.get("_ote"):
                        fig.add_hrect(y0=f["_ote"][0], y1=f["_ote"][1], fillcolor="rgba(34,197,94,0.10)",
                                      line_width=0, annotation_text="OTE", annotation_position="top left")
                    if f.get("_ob"):
                        fig.add_hrect(y0=f["_ob"][0], y1=f["_ob"][1], fillcolor="rgba(56,189,248,0.25)",
                                      line_width=0, annotation_text="OB")
                    for nm_, v in (f.get("_niveles") or {}).items():
                        fig.add_hline(y=v, line_dash="dash", line_color="#f97316", annotation_text=nm_)
                fig.update_layout(template="plotly_dark", height=460, xaxis_rangeslider_visible=False,
                                  margin=dict(l=10, r=10, t=30, b=10))
                st.plotly_chart(fig, width="stretch")
            with st.expander("📜 Registro de alertas"):
                log = memoria().d["log"]
                if log:
                    st.dataframe(pd.DataFrame(log[-30:][::-1]), width="stretch", hide_index=True)
                else:
                    st.write("Aún no hay alertas.")
        escaner()

    with t2:
        c1, c2, c3 = st.columns(3)
        activos = c1.multiselect("Activos", list(ACTIVOS), ["BTC/USDT"])
        dias = c2.number_input("Días hacia atrás", 7, 730, 58,
                               help="Forex, oro y Nasdaq vienen de Yahoo: 5m/15m solo últimos 60 días")
        gestion = c3.selectbox("Gestión", ["parcial", "tp1", "tp2"], help="parcial = 50% en 2R + BE, resto 3R")
        if st.button("▶️ Ejecutar backtest"):
            desde = (datetime.now(UTC) - timedelta(days=int(dias))).strftime("%Y-%m-%d")
            todas = []
            for nm in activos:
                with st.status(f"{nm}: descargando y simulando...") as stt:
                    d = cargar_hist(nm, tf, desde)
                    if d is None or len(d) < 500:
                        stt.update(label=f"{nm}: sin datos suficientes", state="error")
                        continue
                    barra = st.progress(0.0)
                    ops = backtest_activo(nm, ACTIVOS[nm]["tipo"], d, tf, p, "1h", gestion,
                                          progreso=lambda x: barra.progress(min(x, 1.0)))
                    if not ops.empty:
                        todas.append(ops)
                    stt.update(label=f"{nm}: {len(ops)} operaciones en {len(d)} velas", state="complete")
            if todas:
                ops = pd.concat(todas, ignore_index=True)
                res = [{"Estrategia": e, "Activo": a_, **metricas(g, riesgo)}
                       for (e, a_), g in ops.groupby(["estrategia", "activo"])]
                st.subheader("Resumen")
                st.dataframe(pd.DataFrame(res), width="stretch", hide_index=True)
                fig = go.Figure()
                for e, g in ops.groupby("estrategia"):
                    fig.add_trace(go.Scatter(y=g["R"].cumsum().to_numpy(), mode="lines", name=e))
                fig.update_layout(template="plotly_dark", height=300, title="R acumulado por estrategia",
                                  margin=dict(l=10, r=10, t=40, b=10))
                st.plotly_chart(fig, width="stretch")
                a1, a2 = st.columns(2)
                a1.markdown("**Por score**")
                a1.dataframe(desglose(ops, ["estrategia", "score"]), width="stretch")
                a2.markdown("**Por killzone**")
                a2.dataframe(desglose(ops, ["estrategia", "killzone"]), width="stretch")
                st.dataframe(ops, width="stretch", hide_index=True)
                st.download_button("⬇️ Descargar operaciones (CSV)", ops.to_csv(index=False), "operaciones.csv")
            else:
                st.warning("No hubo operaciones con estos parámetros.")
    st.caption("Herramienta educativa. No es asesoría financiera. Prueba primero en demo.")


# ================================================================= GITHUB ACTIONS
WORKFLOW_YML = """name: Bot Pro

# El bot se queda encendido ~5,5 h revisando cada 5 min con precision (el horario de GitHub se retrasa en horas
# de mucha carga) y al terminar se relanza solo. El horario de cada hora es solo un respaldo.
on:
  schedule:
    - cron: "23 * * * *"           # respaldo: si la cadena se corta, vuelve a arrancar en menos de 1 h
  workflow_dispatch:
    inputs:
      ping:
        description: "Enviar el mensaje de prueba (✅ y 📋) al arrancar"
        type: boolean
        default: true

concurrency:
  group: bot-pro
  cancel-in-progress: false

permissions:
  contents: read
  actions: write                   # para relanzarse solo al terminar

jobs:
  escanear:
    runs-on: ubuntu-latest
    timeout-minutes: 350
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install pandas numpy requests ccxt yfinance
      - name: Restaurar memoria anti-spam
        uses: actions/cache/restore@v4
        with:
          path: |
            estado.json
            noticias.json
          key: estado-${{ github.run_id }}
          restore-keys: estado-
      - name: Escanear en bucle (~5,5 h)
        env:
          TELEGRAM_TOKEN: ${{ secrets.TELEGRAM_TOKEN }}
          TELEGRAM_CHAT_IDS: ${{ secrets.TELEGRAM_CHAT_IDS }}
        run: python bot_pro.py --tf 5m 15m --minutos 330 ${{ (github.event_name == 'workflow_dispatch' && inputs.ping) && '--ping' || '' }}
      - name: Guardar memoria anti-spam
        if: always()
        uses: actions/cache/save@v4
        with:
          path: |
            estado.json
            noticias.json
          key: estado-${{ github.run_id }}
      - name: Relanzarse
        if: always()
        env:
          GH_TOKEN: ${{ github.token }}
        run: gh workflow run bot.yml --ref ${{ github.ref_name }} -f ping=false
"""


def crear_github():
    ruta = os.path.join(".github", "workflows", "bot.yml")
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(WORKFLOW_YML)
    print(f"Creado {ruta}. Subelo a tu repositorio junto con bot_pro.py.")


# ================================================================= ARRANQUE
def cli():
    ap = argparse.ArgumentParser(description="Bot Pro: escaner 24/7 + backtest (panel: streamlit run bot_pro.py)")
    ap.add_argument("modo", nargs="?", default="bot", choices=["bot", "backtest"])
    ap.add_argument("--una-vez", action="store_true", help="Una sola pasada (cron / GitHub Actions)")
    ap.add_argument("--minutos", type=float, default=0, help="Bucle durante N minutos y salir (GitHub Actions)")
    ap.add_argument("--crear-github", action="store_true", help="Crea .github/workflows/bot.yml")
    ap.add_argument("--ping", action="store_true", help="Envia '✅ Bot activo' a Telegram al arrancar")
    ap.add_argument("--tf", nargs="+", default=list(CUENTA["tfs"]), choices=["1m", "5m", "15m", "1h"],
                    help="Una o varias temporalidades, p. ej. --tf 5m 15m")
    ap.add_argument("--estrategias", nargs="*", default=list(ESTRATEGIAS), choices=list(ESTRATEGIAS))
    ap.add_argument("--min-score", type=int, default=PARAMS_DEFAULT["min_score"])
    ap.add_argument("--banco", type=float, default=PARAMS_DEFAULT["banco"])
    ap.add_argument("--riesgo", type=float, default=PARAMS_DEFAULT["riesgo"])
    ap.add_argument("--todas", action="store_true", help="Avisar de TODAS las estrategias, no solo las ganadoras")
    ap.add_argument("--sin-kz", action="store_true", help="Sin filtro de killzone")
    ap.add_argument("--cripto-24h", action="store_true", help="Cripto sin filtro de killzone")
    ap.add_argument("--estado", default="estado.json")
    # backtest
    ap.add_argument("--activos", nargs="*", default=[])
    ap.add_argument("--ctx", default="1h", choices=["1h", "4h"])
    ap.add_argument("--desde", default=None)
    ap.add_argument("--hasta", default=None)
    ap.add_argument("--csv", default=None)
    ap.add_argument("--csv-tz", default="UTC")
    ap.add_argument("--nombre", default="CSV")
    ap.add_argument("--tipo", default="forex", choices=["cripto", "forex", "oro", "indice"])
    ap.add_argument("--gestion", default="parcial", choices=["parcial", "tp1", "tp2"])
    ap.add_argument("--coste", type=float, default=None)
    ap.add_argument("--salida", default="resultados_backtest")
    ap.add_argument("--comite", action="store_true", help="Backtest del comite: puntua cada operacion y simula la cartera v6")
    a = ap.parse_args()
    if a.crear_github:
        return crear_github()

    kz = {k: list(v) for k, v in KZ_DEFAULT.items()}
    if a.sin_kz:
        kz = {k: [] for k in kz}
    if a.cripto_24h:
        kz["cripto"] = []
    if CUENTA.get("modo") == "todas":                # alertas a cualquier hora (si el mercado esta abierto)
        kz = {k: [] for k in kz}
    p = dict(PARAMS_DEFAULT, min_score=a.min_score, banco=a.banco, riesgo=a.riesgo, kz=kz,
             estrategias=a.estrategias, solo_ganadoras=(a.modo == "bot" and not a.todas))
    if a.modo == "backtest":
        base_salida = a.salida
        for tf in a.tf:
            a.tf, a.salida = tf, os.path.join(base_salida, tf)
            correr_backtest(a, p)
            a.tf = None
    else:
        correr_bot(a, p)


def _en_streamlit():
    try:
        from streamlit import runtime
        return runtime.exists()
    except Exception:
        return False


if __name__ == "__main__":
    panel() if _en_streamlit() else cli()
