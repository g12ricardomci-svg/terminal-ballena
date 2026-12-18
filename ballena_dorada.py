# -*- coding: utf-8 -*-
"""
BALLENA DORADA - el indicador "CRT Madre · % de cuerpo" (version completa) convertido en bot de Telegram
======================================================================================================
En cada vela de 5M, 15M y 1H de Oro, BTC y NASDAQ 100 (24/7):

  1) VELA MADRE: rango >= 1 x ATR(14) y cuerpo >= 30 % de su rango.
  2) VELA SIGUIENTE medida SOLO con cuerpos: DENTRO (% de su cuerpo dentro del de la madre), OCUPA (% del cuerpo
     de la madre que tapa) y LADO (dentro / sale por arriba / por abajo / por los dos).
  3) APRENDE del historial que carga (como TradingView): en cada grupo mira si 5 velas despues el precio cerro
     mas arriba o mas abajo y hasta donde subio y bajo (en ATR). Usa los casos con el MISMO CONTEXTO
     (tendencia por ADX + EMA 50 y volatilidad contra lo normal de ESE mercado).
  4) PLAN: direccion, TP (altura a la que llego el 60 % de los casos), SL (solo el 20 % fue mas alla), R:R y la
     prueba del plan en esos casos (gana / no operar), con el spread de Vantage descontado.
  5) 🎯 OBJETIVO cuando la senal sale con 60 % o mas.
  6) NOTICIAS: velas de 2,5 x ATR (⚡) y horarios de noticias de Nueva York (8:30, 10:00, 14:00).
  7) BUSCADOR DE PATRONES ★: 22 rasgos, combinaciones de 1 a 4 condiciones, confirmadas con el 30 % mas
     reciente. Si la ultima madre cumple uno, MANDA el patron (y avisa si su grupo decia lo contrario).

Sin examen que la frene: cada madre con direccion manda su mensaje. Herramienta educativa, no es asesoria.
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
    import talib            # diccionario de 61 patrones de velas japonesas (TA-Lib)
except Exception:  # pragma: no cover
    talib = None
try:
    import yfinance as yf
except Exception:  # pragma: no cover
    yf = None

NY = ZoneInfo("America/New_York")
UTC = timezone.utc
VERSION = "v1 · CRT madre · % de cuerpo · patrones ★"

# ----------------------------------------------------------------- CONFIGURACION (EDITA AQUI)
MERCADOS = {   # oro, BTC y Nasdaq 100 (nombre -> tipo, ticker de Yahoo, simbolo de exchange y spread de Vantage)
    "XAU/USD (Oro)": {"tipo": "oro", "yf": "GC=F", "ccxt": "PAXG/USDT", "spread": 0.30},
    "BTC/USD": {"tipo": "cripto", "yf": "BTC-USD", "ccxt": "BTC/USDT", "spread": 20.0},
    "NASDAQ 100": {"tipo": "indice", "yf": "NQ=F", "spread": 1.35},
    "Dow Jones (US30)": {"tipo": "indice", "yf": "YM=F", "spread": 2.0},
}
CONFIG = {
    "temporalidades": {"5m": "1h", "15m": "1h", "1h": "4h"},   # temporalidad -> vela mayor (CRT de la mayor)
    "dias_historial": {"5m": 45, "15m": 60, "1h": 365},       # historial que "carga" cada temporalidad
    "atr_madre": 1.0, "cuerpo_min": 30.0,       # 1) vela madre
    "velas_adelante": 5, "min_casos": 20,       # 2-3) direccion 5 velas despues · minimo de casos para fiarse
    "alcance_tp": 60, "alcance_sl": 80,         # 4) TP: 60 % llego · SL: solo el 20 % fue mas alla
    "objetivo_min": 60,                         # 5) 🎯 objetivo si el % es >= 60
    "adx_min": 20,                              # tendencia si ADX >= 20 (si no, LATERAL)
    "noticia_atr": 2.5, "horarios_noticias": [("08:25", "08:45"), ("09:55", "10:10"), ("13:55", "14:15")],
    # 7) buscador de patrones
    "patrones": True, "pat_min_casos": 30, "pat_min_pct": 60.0, "pat_min_prueba": 20, "pat_haz": 20,
    "pat_max_casos": 4500,
    # las madres 50/50 o con pocos casos no tienen plan y no mandan mensaje
    # ⚡ BARRIDO + ENVOLVENTE (Turtle Soup / CRT de reversion), en compra y en venta
    # 📦 ESTRATEGIA ACTIVA: RANGO DE LA VELA MADRE (las demas quedan guardadas, apagadas)
    "rango_madre": True, "rm_pct_dentro": 50.0, "rm_velas": 20, "rm_margen_sl": 0.1,
    "rm_min_rr": 0.5,             # si el TP queda a menos de la mitad del riesgo, no se opera
    # 💵 dolares con 0,01 lotes en Vantage (BTC 0,01 BTC · Oro 1 onza · NAS100 $0,01 por punto) y riesgo maximo
    # 🧭 ANALISIS ESTILO VANTAGE AI (4H): 4 EMAs + 6 osciladores votan; solo se manda lo que va a favor del voto
    "filtro_vantage": True, "vantage_tf": "4h", "vantage_margen": 2,
    # ₿ BTC: el rango de la madre SOLO en 15M y con 3 filtros (Vantage 4H + momentum 30 dias + SL >= 10 x spread)
    "reglas_mercado": {"BTC/USD": {"rango_tfs": ["15m"], "pivote_tfs": ["5m", "15m", "1h"], "spread_x": 10,
                                   "momentum": 30}},
    # ₿ BTC TENDENCIA (libros): Larry Williams k=0,7 + EMA 50 diaria · Donchian 20/10 y Tortugas 55/20 en 4H + EMA 200
    "btc_tendencia": True, "williams_k": 0.7,
    # 📍 PIVOTES por temporalidad (vela mayor anterior): 5M -> 1H · 15M -> 4H · 1H -> dia. Entrada en el PP a favor
    # del voto Vantage 4H (venta: rebota al PP y cierra debajo · compra: retrocede al PP y cierra encima)
    "pivote": True, "pivote_tf": {"5m": "1h", "15m": "4h", "1h": "1D"}, "pv_min_rr": 1.0,
    # 🔄 PIVOTES DE GIRO (techo/piso de 30 velas + cambio de estructura) SOLO A FAVOR DE LA TENDENCIA DE 30 DIAS:
    # mercado bajando -> solo giros en techo (venta) · subiendo -> solo giros en piso (compra). TP 2R.
    "giros": {"activo": True, "tfs": ["5m", "15m", "1h"], "momentum": 30, "rr": 2,
              "compras_probadas": ["Dow Jones (US30)"],
              "estudio_venta": "venta a favor de la tendencia: +0,12 R por operación · 180 giros · gana en las 2 mitades",
              "estudio_compra": "compra en Dow Jones: +0,30 R por operación en 1H · +0,12 en 15M · gana en las 2 mitades",
              "estudio_prueba": "🧪 compra EN PRUEBA: en el estudio todavía no ganó fuera del Dow Jones (-0,13 R por "
                                "operación, 117 casos) · tómala solo en Demo"},
    "giro_ventana": 30, "giro_k": 3, "giro_conf": 15, "giro_prev": 5, "giro_velas": 30,
    "valor_001": {"XAU/USD (Oro)": 1.0, "BTC/USD": 0.01, "NASDAQ 100": 0.01, "Dow Jones (US30)": 0.01}, "riesgo_usd": 1.0,
    "madre_pct": False,
    "envolvente": False, "env_cuerpo_atr": 1.0, "env_rr": 2.0, "env_velas": 20,
    # 🎌 DICCIONARIO DE VELAS JAPONESAS (61 patrones de TA-Lib), cada uno aprendido como la vela madre
    "japonesas": False, "jp_min_casos": 20, "jp_min_pct": 55.0,
    "jp_contexto": True,          # como dicen Nison y Bulkowski: CONFIRMADA + en soporte/resistencia + a favor de la tendencia
    # FILTRO ESTRICTO: solo llega lo que gana en el historial, a favor de la tendencia, con R:R >= 1 y sin noticia
    "filtro_estricto": True, "min_ev": 0.10, "min_rr": 1.0,
    "pausa_min": 0,                             # cada madre manda su mensaje
    "tfs": ["5m"],                              # el bucle pasa al cierre de cada vela de 5m (mira 5m, 15m y 1h)
    "imagen": False,
}
COSTE = {"cripto": 0.10, "forex": 0.01, "oro": 0.02, "indice": 0.01}   # % por lado (spread + comision)
TF_MIN = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240, "12h": 720, "1d": 1440}
YF_CFG = {"1m": ("1m", "5d"), "5m": ("5m", "10d"), "15m": ("15m", "30d"), "1h": ("1h", "60d"), "1d": ("1d", "1y")}
YF_LIMITE_DIAS = {"1m": 7, "5m": 59, "15m": 59, "1h": 729, "1d": 3650}
EXCHANGES = ["kucoin", "okx", "bybit", "binance"]


# ----------------------------------------------------------------- TELEGRAM
TG = {"ultimo": 0.0}
_dormir = time.sleep


# Si creas los secretos TELEGRAM_TOKEN / TELEGRAM_CHAT_IDS en GitHub, tienen prioridad sobre estos valores.
DEFAULT_SECRETS = {      # repositorio PUBLICO: sin credenciales en el codigo. Se leen de los secretos de GitHub
    "TELEGRAM_TOKEN": "",  # (Settings -> Secrets and variables -> Actions: TELEGRAM_TOKEN y TELEGRAM_CHAT_IDS)
    "TELEGRAM_CHAT_IDS": "",
}


def secreto(n):
    """Secreto de GitHub (variable de entorno) o, si no hay, la misma configuracion de Telegram que usa el bot
    Terminal Ballena (bot_pro.py, en este mismo repositorio)."""
    valor = os.environ.get(n) or DEFAULT_SECRETS.get(n, "")
    if not valor:
        try:
            import bot_pro
            valor = bot_pro.DEFAULT_SECRETS.get(n, "")
        except Exception:
            valor = ""
    return str(valor).strip()


RIKI_CHATS = "1496321437"   # Ballena Dorada manda SOLO a este chat (el mismo que Ballena Riki)


def _chats():
    ids = os.environ.get("RIKI_CHAT_IDS") or RIKI_CHATS
    return [i.strip() for i in ids.replace(";", ",").split(",") if i.strip()]


def _pausa_tg():
    espera = 1.1 - (time.time() - TG["ultimo"])
    if espera > 0:
        _dormir(espera)


ENCABEZADO = "🐋🟡 BALLENA DORADA"


def _post_tg(url, intentos=4, **kw):
    """POST a Telegram que REINTENTA si se corta la conexión, si Telegram pide esperar (429) o si falla su servidor (5xx).
    (11-dic-2026: 2 avisos se perdieron por 'Connection reset by peer'.)"""
    ultimo = None
    for k in range(intentos):
        try:
            r = requests.post(url, **kw)
            if r.status_code == 429 or r.status_code >= 500:
                espera = 3 * (k + 1)
                try:
                    espera = max(espera, int(r.json().get("parameters", {}).get("retry_after", 0)) + 1)
                except Exception:  # noqa: BLE001
                    pass
                ultimo = r
                time.sleep(min(espera, 30))
                continue
            return r
        except (requests.ConnectionError, requests.Timeout) as e:
            ultimo = e
            time.sleep(2 * (k + 1))
    if isinstance(ultimo, Exception):
        raise ultimo
    return ultimo


def enviar_telegram(texto, png=None, chats=None):
    """Texto (o foto con el texto como pie si cabe en 1024) a todos los chats, con el nombre del bot arriba.
    `chats` cambia los destinos solo para este mensaje (la jefa manda a sus dos chats)."""
    if os.environ.get("SOLO_HABLA_LA_JEFA") == "1" and not chats:      # la jefa SI habla (pasa sus chats)
        return True, "en silencio: solo habla la jefa (ella lee a esta ballena)"
    texto = f"{ENCABEZADO}\n{texto}"
    token, ids = secreto("TELEGRAM_TOKEN"), chats or _chats()
    if not token or not ids:
        return False, "Faltan TELEGRAM_TOKEN / TELEGRAM_CHAT_IDS"
    errores = []
    for chat in ids:
        try:
            if png:
                _pausa_tg()
                r = _post_tg(f"https://api.telegram.org/bot{token}/sendPhoto",
                                  data={"chat_id": chat, "caption": texto[:1024] if len(texto) <= 1024 else
                                        texto.split("\n")[0]},
                                  files={"photo": ("ballena.png", png, "image/png")}, timeout=30)
                TG["ultimo"] = time.time()
                if not r.ok:
                    errores.append(f"{chat}: {r.status_code} {r.text[:100]}")
                    continue
                if len(texto) <= 1024:
                    continue
            for i in range(0, len(texto), 3900):
                _pausa_tg()
                r = _post_tg(f"https://api.telegram.org/bot{token}/sendMessage",
                                  json={"chat_id": chat, "text": texto[i:i + 3900]}, timeout=15)
                TG["ultimo"] = time.time()
                if not r.ok:
                    errores.append(f"{chat}: {r.status_code} {r.text[:100]}")
                    break
        except Exception as e:
            errores.append(f"{chat}: {e}")
    return not errores, "; ".join(errores) or "Enviado"


# ----------------------------------------------------------------- HORARIOS
def _ny(ahora=None):
    a = ahora or datetime.now(UTC)
    if isinstance(a, pd.Timestamp):
        a = a.to_pydatetime()
    if a.tzinfo is None:
        a = a.replace(tzinfo=UTC)
    return a.astimezone(NY)


def mercado_abierto(tipo, ahora=None):
    """Cripto 24/7 · forex dom 17:00 a vie 17:00 NY · oro e indices CME dom 18:00 a vie 17:00 con pausa 17-18."""
    if tipo == "cripto":
        return True
    n = _ny(ahora)
    h, wd = n.hour + n.minute / 60, n.weekday()
    if wd == 5:
        return False
    if tipo == "forex":
        return not ((wd == 4 and h >= 17) or (wd == 6 and h < 17))
    if wd == 6:
        return h >= 18
    if wd == 4 and h >= 17:
        return False
    return not (17 <= h < 18)


# ----------------------------------------------------------------- DATOS
_EX, _CACHE = {}, {}


def _ex(nombre):
    if nombre not in _EX:
        _EX[nombre] = getattr(ccxt, nombre)({"enableRateLimit": True, "timeout": 15000})
    return _EX[nombre]


def _df_ccxt(raw):
    d = pd.DataFrame(raw, columns=["t", "open", "high", "low", "close", "volume"])
    d.index = pd.to_datetime(d["t"], unit="ms", utc=True)
    return d[["open", "high", "low", "close", "volume"]].astype(float)


def velas_ccxt(simbolo, tf, desde=None, limite=1000):
    if ccxt is None:
        return None
    for ex in EXCHANGES:
        try:
            if desde is None:
                return _df_ccxt(_ex(ex).fetch_ohlcv(simbolo, tf, limit=limite))
            partes, t = [], int(pd.Timestamp(desde).timestamp() * 1000)
            for _ in range(400):
                raw = _ex(ex).fetch_ohlcv(simbolo, tf, since=t, limit=1000)
                if not raw:
                    break
                partes.append(_df_ccxt(raw))
                t = raw[-1][0] + 1
                if len(raw) < 2:
                    break
            if partes:
                d = pd.concat(partes)
                return d[~d.index.duplicated()].sort_index()
        except Exception:
            continue
    return None


def _limpiar_yf(d):
    if d is None or d.empty:
        return None
    if isinstance(d.columns, pd.MultiIndex):
        d.columns = d.columns.get_level_values(0)
    d = d.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].astype(float).dropna()
    d.index = pd.to_datetime(d.index, utc=True)
    return d


# 💱 Pedido de la dueña (18-dic-2026): el diario de forex de Yahoo (tickers "=X", intervalo 1d) trae desde ~2011 el
# CIERRE del día anterior (apertura, máximo y mínimo están bien; ver investigacion/audita_fx_yahoo/propuesta.md).
# Con True, el diario de forex se arma con las velas de 1H de Yahoo, cortando el día a las 22:00 UTC (17:00 de NY en
# invierno, como HistData). Yahoo solo da ~729 días de 1H: si se pide más historia, se recorta. Si la 1H falla, se usa
# el diario de Yahoo de siempre para no dejar al bot sin datos. Con False vuelve al diario de Yahoo tal cual.
FX_DIARIO_DE_1H = True
FX_CORTE_UTC = 22       # hora UTC en la que cierra el día de forex


def diario_fx_de_1h(df_1h, corte_utc=FX_CORTE_UTC):
    """Velas diarias de forex a partir de velas de 1H (función pura, sin red).
    El día D va de las 22:00 UTC de D-1 a las 22:00 UTC de D y se etiqueta D 00:00 UTC (mismo formato que el diario
    de Yahoo tras _limpiar_yf). La vela de 1H de las 21 UTC cae en D; la de las 22 UTC, en D+1. Las horas que caen en
    domingo (apertura del domingo en verano) se suman al lunes; los sábados y los días sin datos se quitan."""
    if df_1h is None or len(df_1h) == 0:
        return None
    d = df_1h[["open", "high", "low", "close", "volume"]].astype(float).sort_index()
    idx = pd.DatetimeIndex(pd.to_datetime(d.index, utc=True))
    dia = (idx + pd.Timedelta(hours=24 - corte_utc)).floor("D")
    dia = dia.where(dia.dayofweek != 6, dia + pd.Timedelta(days=1))   # domingo -> lunes
    ok = np.asarray(dia.dayofweek != 5)                               # sin sábados
    d, dia = d[ok], dia[ok]
    if d.empty:
        return None
    out = d.groupby(dia).agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    out = out.dropna(subset=["open", "high", "low", "close"])
    out.index = pd.DatetimeIndex(out.index).tz_convert("UTC")
    out.index.name = "Date"
    return out if len(out) else None


def _fx_diario_yf(ticker, desde=None):
    """Diario de forex armado desde 1H de Yahoo (ver FX_DIARIO_DE_1H). None si la descarga falla o queda vacía."""
    ahora = pd.Timestamp(datetime.now(UTC))
    lim = ahora - pd.Timedelta(days=YF_LIMITE_DIAS["1h"])
    if desde is None:
        ini = ahora - pd.Timedelta(days=365)       # lo mismo que pide YF_CFG["1d"] ("1y")
    else:
        ini = pd.Timestamp(desde)
        ini = ini.tz_localize("UTC") if ini.tzinfo is None else ini.tz_convert("UTC")
    ini = max(ini, lim)
    h = _limpiar_yf(yf.download(ticker, interval="1h", start=ini.to_pydatetime(), progress=False,
                                auto_adjust=False, threads=False))
    d = diario_fx_de_1h(h)
    if d is None or len(d) < 2:
        return None
    return d.iloc[1:]                              # el primer día puede venir a medias (empieza a mitad de sesión)


def velas_yf(ticker, tf, desde=None):
    if yf is None:
        return None
    if FX_DIARIO_DE_1H and tf == "1d" and str(ticker).endswith("=X"):
        try:
            d = _fx_diario_yf(ticker, desde)
        except Exception:
            d = None
        if d is not None and len(d):
            return d
    try:
        if desde is None:
            iv, per = YF_CFG[tf]
            return _limpiar_yf(yf.download(ticker, interval=iv, period=per, progress=False, auto_adjust=False,
                                           threads=False))
        lim = datetime.now(UTC) - timedelta(days=YF_LIMITE_DIAS[tf])
        ini = max(pd.Timestamp(desde, tz="UTC") if pd.Timestamp(desde).tzinfo is None else pd.Timestamp(desde),
                  pd.Timestamp(lim))
        return _limpiar_yf(yf.download(ticker, interval=tf, start=ini.to_pydatetime(), progress=False,
                                       auto_adjust=False, threads=False))
    except Exception:
        return None


def _sigue_valida(t_descarga, tf, ahora=None):
    """La cache vale mientras no haya cerrado una vela nueva de ese TF desde la descarga."""
    ahora = ahora or time.time()
    seg = TF_MIN.get(tf, 5) * 60
    return ahora - t_descarga < seg and int(ahora // seg) == int(t_descarga // seg)


def obtener(nombre, tf):
    """Velas recientes; H4 se construye desde H1. Cada TF se vuelve a descargar solo al cerrar una vela nueva."""
    if tf == "4h":
        h1 = obtener(nombre, "1h")
        return None if h1 is None else h1.resample("4h", label="left", closed="left").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    return _obtener_red(nombre, tf)


def _obtener_red(nombre, tf):
    """Velas recientes con cache de 2 minutos."""
    v = _CACHE.get((nombre, tf))
    if v is not None and _sigue_valida(v[0], tf):
        return v[1]
    m = MERCADOS[nombre]
    df = velas_ccxt(m["ccxt"], tf) if m.get("ccxt") else None
    if df is None:
        df = velas_yf(m["yf"], tf)
    if df is not None:
        _CACHE[(nombre, tf)] = (time.time(), df)
    return df


def solo_cerradas(df, tf, ahora=None):
    if df is None or df.empty:
        return df
    ahora = pd.Timestamp(ahora or datetime.now(UTC))
    ahora = ahora.tz_localize("UTC") if ahora.tzinfo is None else ahora.tz_convert("UTC")
    return df[df.index + pd.Timedelta(minutes=TF_MIN[tf]) <= ahora]


# ----------------------------------------------------------------- INDICADORES
def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def atr(df, n=14):
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def fmt(x):
    x = float(x)
    return f"{x:,.2f}" if abs(x) >= 100 else (f"{x:.3f}" if abs(x) >= 10 else f"{x:.5f}")



# ----------------------------------------------------------------- ESTRATEGIA: CRT MADRE · % DE CUERPO
NOMBRE_TF = {"5m": "5M", "15m": "15M", "1h": "1H", "4h": "H4"}
DENTRO_TXT = ["100%", "67-99%", "34-66%", "1-33%", "0%"]
OCUPA_TXT = ["0-24%", "25-49%", "50-74%", "75-100%"]
LADO_TXT = ["cuerpo dentro", "sale por arriba", "sale por abajo", "sale por los dos lados"]
TENDENCIA_TXT = ["LATERAL", "TENDENCIA ▲", "TENDENCIA ▼"]
VOL_TXT = ["BAJA", "NORMAL", "ALTA"]
RASGOS = ["grupo", "lado", "tendencia", "volatilidad", "mayor", "rango50", "barrido", "sesion", "venia", "madre_color",
          "previas", "color", "cierre_madre", "mecha", "tam_madre", "ema50", "rsi", "volumen", "crt_mayor", "fvg",
          "eficiencia", "nr7"]
CARD = [20, 4, 3, 3, 2, 3, 3, 4, 2, 2, 8, 2, 3, 3, 3, 3, 3, 3, 3, 3, 3, 2]
OFF = np.cumsum([0] + CARD[:-1])
NOMBRES_VALOR = {
    1: LADO_TXT, 2: ["lateral", "tendencia ▲", "tendencia ▼"], 3: ["volatilidad baja", "volatilidad normal", "volatilidad alta"],
    4: ["vela mayor ▼", "vela mayor ▲"], 5: ["abajo del rango", "en medio del rango", "arriba del rango"],
    6: ["sin barrido", "barrió el máximo", "barrió el mínimo"],
    7: ["sesión Asia", "sesión Londres", "sesión Nueva York", "cierre de NY"], 8: ["venía bajando", "venía subiendo"],
    9: ["madre bajista", "madre alcista"], 11: ["vela medida bajista", "vela medida alcista"],
    12: ["cierra abajo de la madre", "cierra en medio de la madre", "cierra arriba de la madre"],
    13: ["sin mecha larga", "mecha larga arriba (rechazo)", "mecha larga abajo (rechazo)"],
    14: ["madre normal", "madre grande (1,5-2,5 ATR)", "madre enorme (+2,5 ATR)"],
    15: ["muy debajo de la EMA 50", "cerca de la EMA 50", "muy encima de la EMA 50"],
    16: ["RSI bajo 30", "RSI normal", "RSI sobre 70"], 17: ["volumen bajo", "volumen normal", "volumen alto"],
    18: ["sin barrido de la vela mayor", "barrió el máximo de la vela mayor", "barrió el mínimo de la vela mayor"],
    19: ["sin hueco", "dejó hueco alcista (FVG)", "dejó hueco bajista (FVG)"],
    20: ["mercado caótico (eficiencia baja)", "eficiencia normal", "movimiento limpio (eficiencia alta)"],
    21: ["sin compresión", "compresión antes de la madre (NR7)"]}


def nombre_rasgo(f, v):
    if f == 0:
        return f"Dentro {DENTRO_TXT[v // 4]} · Ocupa {OCUPA_TXT[v % 4]}"
    if f == 10:
        return "3 velas antes: " + "".join("▲" if v & b else "▼" for b in (4, 2, 1))
    return NOMBRES_VALOR[f][v]


def _wilder(s, n):
    return s.ewm(alpha=1 / n, adjust=False).mean()


def rsi(c, n=14):
    d = c.diff()
    up, dn = _wilder(d.clip(lower=0), n), _wilder((-d).clip(lower=0), n)
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def adx(df, n=14):
    h, l, c = df["high"], df["low"], df["close"]
    up, dn = h.diff(), -l.diff()
    mas = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    menos = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    a = _wilder(tr, n)
    pdi, mdi = 100 * _wilder(mas, n) / a, 100 * _wilder(menos, n) / a
    return _wilder(100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan), n)


def _vela_mayor_anterior(df, tf):
    """Para cada vela: la vela MAYOR anterior ya cerrada (no repinta): alcista?, maximo y minimo."""
    mayor = CONFIG["temporalidades"][tf]
    h = df.resample(mayor, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().shift(1)
    pos = h.index.searchsorted(df.index, side="right") - 1
    ok = pos >= 0
    pos = np.clip(pos, 0, None)
    alc = np.where(ok, (h["close"] > h["open"]).to_numpy()[pos], False)
    return alc, np.where(ok, h["high"].to_numpy()[pos], np.nan), np.where(ok, h["low"].to_numpy()[pos], np.nan)


def preparar(df, tf):
    """Todas las columnas del indicador para cada vela i (la vela MEDIDA; la madre es i-1)."""
    o, h, l, c = (df[x] for x in ("open", "high", "low", "close"))
    v = df["volume"] if "volume" in df else pd.Series(1.0, index=df.index)
    a = atr(df)
    a1 = a.shift()
    mH, mL = np.maximum(o.shift(), c.shift()), np.minimum(o.shift(), c.shift())
    cH, cL = np.maximum(o, c), np.minimum(o, c)
    m_cuerpo, m_rango, c_cuerpo = mH - mL, h.shift() - l.shift(), cH - cL
    solape = (np.minimum(mH, cH) - np.maximum(mL, cL)).clip(lower=0)
    dentro = np.where(c_cuerpo > 0, 100 * solape / c_cuerpo.replace(0, np.nan), np.where((cH >= mL) & (cH <= mH), 100.0, 0.0))
    ocupa = np.where(m_cuerpo > 0, 100 * solape / m_cuerpo.replace(0, np.nan), 0.0)
    madre = ((m_cuerpo > 0) & (m_rango >= CONFIG["atr_madre"] * a1) & (m_cuerpo >= m_rango * CONFIG["cuerpo_min"] / 100)
             ).fillna(False).to_numpy()
    lado = np.where((cH > mH) & (cL < mL), 3, np.where(cH > mH, 1, np.where(cL < mL, 2, 0)))
    b_in = np.select([dentro >= 99.95, dentro >= 66.67, dentro >= 33.33, dentro > 0.05], [0, 1, 2, 3], 4)
    b_oc = np.select([ocupa < 25, ocupa < 50, ocupa < 75], [0, 1, 2], 3)
    g = b_in * 4 + b_oc
    e50 = ema(c, 50)
    ad = adx(df).fillna(0)
    tend = np.where(ad < CONFIG["adx_min"], 0, np.where(c > e50, 1, 2))
    vol_r = (a / a.rolling(100, min_periods=20).mean()).fillna(1.0)
    vola = np.where(vol_r < 0.8, 0, np.where(vol_r > 1.25, 2, 1))
    alc_m, hH, hL = _vela_mayor_anterior(df, tf)
    hi50, lo50 = h.rolling(50).max().shift(), l.rolling(50).min().shift()
    r_pos = ((c - lo50) / (hi50 - lo50).replace(0, np.nan)).fillna(0.5)
    hny = df.index.tz_convert(NY).hour
    m_r = (h.shift() - l.shift())
    c_pos = ((c - l.shift()) / m_r.replace(0, np.nan)).fillna(0.5)
    rng0, up_w, dn_w = h - l, h - cH, cL - l
    m_atr = (m_rango / a1.replace(0, np.nan)).fillna(1.0)
    e_dst = ((c - e50) / a.replace(0, np.nan)).fillna(0)
    rs = rsi(c).fillna(50)
    v_rat = (v / v.rolling(20).mean().replace(0, np.nan)).fillna(1.0)
    er_net = (c.shift() - c.shift(11)).abs()
    er_sum = c.diff().abs().rolling(10).sum().shift()
    er_v = (er_net / er_sum.replace(0, np.nan)).fillna(0)
    rngs = h - l
    X = np.column_stack([
        g, lado, tend, vola, alc_m.astype(int),
        np.where(r_pos < 0.33, 0, np.where(r_pos > 0.67, 2, 1)),
        np.where((h > h.shift()) & (c < h.shift()), 1, np.where((l < l.shift()) & (c > l.shift()), 2, 0)),
        np.where((hny >= 19) | (hny < 3), 0, np.where(hny < 8, 1, np.where(hny < 17, 2, 3))),
        (c.shift() > c.shift(4)).astype(int), (c.shift() > o.shift()).astype(int),
        (c.shift(2) > o.shift(2)).astype(int) + 2 * (c.shift(3) > o.shift(3)).astype(int)
        + 4 * (c.shift(4) > o.shift(4)).astype(int),
        (c > o).astype(int),
        np.where(c_pos < 0.33, 0, np.where(c_pos > 0.67, 2, 1)),
        np.where((rng0 > 0) & (up_w >= 0.5 * rng0) & (up_w >= 2 * c_cuerpo), 1,
                 np.where((rng0 > 0) & (dn_w >= 0.5 * rng0) & (dn_w >= 2 * c_cuerpo), 2, 0)),
        np.where(m_atr < 1.5, 0, np.where(m_atr < 2.5, 1, 2)),
        np.where(e_dst < -2, 0, np.where(e_dst > 2, 2, 1)),
        np.where(rs < 30, 0, np.where(rs > 70, 2, 1)),
        np.where(v_rat < 0.7, 0, np.where(v_rat > 1.5, 2, 1)),
        np.where((h > hH) & (c < hH), 1, np.where((l < hL) & (c > hL), 2, 0)),
        np.where(l > h.shift(2), 1, np.where(h < l.shift(2), 2, 0)),
        np.where(er_v < 0.3, 0, np.where(er_v > 0.6, 2, 1)),
        (rngs.shift(2) <= rngs.rolling(7).min().shift(2)).astype(int),
    ]).astype(int)
    # resultado de cada caso: hasta donde subio / bajo y donde cerro N velas despues (en ATR)
    n = CONFIG["velas_adelante"]
    hi_n = h[::-1].rolling(n).max()[::-1].shift(-1)
    lo_n = l[::-1].rolling(n).min()[::-1].shift(-1)
    a_v = a.replace(0, np.nan)
    sube = ((hi_n - c).clip(lower=0) / a_v).to_numpy()
    baja = ((c - lo_n).clip(lower=0) / a_v).to_numpy()
    cierre = ((c.shift(-n) - c) / a_v).to_numpy()
    sh_x = (rngs / a1.replace(0, np.nan)).fillna(0).to_numpy()
    return {"madre": madre, "X": X, "dentro": np.nan_to_num(dentro), "ocupa": np.nan_to_num(ocupa), "lado": lado,
            "sube": sube, "baja": baja, "cierre": cierre, "atr": a.to_numpy(), "c": c.to_numpy(),
            "tend": tend, "vola": vola, "vol_r": vol_r.to_numpy(), "adx": ad.to_numpy(), "hny": hny, "choque": sh_x,
            "idx": df.index, "fkey": g * 4 + lado}


def _rango_cercano(x, p):
    """percentile_nearest_rank de Pine."""
    s = np.sort(np.asarray(x, float))
    return float(s[max(int(np.ceil(p / 100 * len(s))) - 1, 0)])


def tp_sl(ups, dns, cls, d, atr_ahora, coste):
    """TP / SL (en ATR) y la prueba del plan en esos casos: gana si llega al TP sin tocar el SL."""
    if d == 0 or len(cls) == 0:
        return None
    fav, adv = (ups, dns) if d == 1 else (dns, ups)
    tp, sl = _rango_cercano(fav, 100 - CONFIG["alcance_tp"]), _rango_cercano(adv, CONFIG["alcance_sl"])
    if sl <= 0:
        return None
    ca = coste / atr_ahora if atr_ahora > 0 else 0.0
    r_a = np.where(adv >= sl, -sl, np.where(fav >= tp, tp, d * cls))
    gana = (fav >= tp) & (adv < sl)
    return {"tp": tp, "sl": sl, "ev": float(np.mean((r_a - ca) / sl)), "acierto": float(100 * gana.mean())}


def plan_grupo(P, casos, i, coste):
    """Direccion, % y TP/SL con los casos de su grupo y el MISMO contexto (como f_ctx del indicador)."""
    mc = CONFIG["min_casos"]
    fk, gk = P["fkey"][i], P["X"][i, 0]
    en_f = casos[(P["fkey"][casos] == fk)]
    usa_f = np.count_nonzero(np.sign(P["cierre"][en_f])) >= mc
    sel = en_f if usa_f else casos[P["X"][casos, 0] == gk]
    misma_t = sel[P["tend"][sel] == P["tend"][i]]
    misma_tv = misma_t[P["vola"][misma_t] == P["vola"][i]]
    nivel = 2 if len(misma_tv) >= mc else 1 if len(misma_t) >= mc else 0
    sel = [sel, misma_t, misma_tv][nivel] if len(sel) >= mc else sel
    cl = P["cierre"][sel]
    nu, nd = int((cl > 0).sum()), int((cl < 0).sum())
    d = (1 if nu > nd else -1) if len(sel) >= mc and nu != nd else 0
    pct = 100 * max(nu, nd) / (nu + nd) if nu + nd else 0.0
    plan = tp_sl(P["sube"][sel], P["baja"][sel], cl, d, P["atr"][i], coste) if d else None
    return {"dir": d, "pct": pct, "casos": len(sel), "nivel": nivel, "plan": plan}


NIVEL_TXT = ["todo su grupo", "misma tendencia", "misma tendencia y volatilidad"]


def _sc(u, d):
    n = u + d
    p = np.where(n > 0, np.maximum(u, d) / np.maximum(n, 1), 0.0)
    return np.where(n > 0, p - np.sqrt(p * (1 - p) / np.maximum(n, 1)), 0.0)


def buscar_patrones(P, casos):
    """22 rasgos · combinaciones de 1 y 2 condiciones y busqueda en haz a 3 y 4. Busca en el 70 % viejo y
    confirma con el 30 % reciente. Devuelve la lista de patrones confirmados (codigos, direccion, %, puntuacion)."""
    casos = casos[-CONFIG["pat_max_casos"]:]
    dd = np.sign(P["cierre"][casos])
    casos, dd = casos[dd != 0], dd[dd != 0]
    n = len(casos)
    if n < 2 * CONFIG["pat_min_casos"]:
        return [], 0
    codes = P["X"][casos] + OFF                                   # codigo global de cada rasgo
    M = np.zeros((n, int(sum(CARD))), dtype=np.int32)
    M[np.arange(n)[:, None], codes] = 1
    te = np.arange(n) >= int(n * 0.7)
    grupos = {"tu": M[~te & (dd > 0)], "td": M[~te & (dd < 0)], "eu": M[te & (dd > 0)], "ed": M[te & (dd < 0)]}
    cand = {}                                                     # tupla de codigos -> (tu, td, eu, ed)
    s = {k: v.sum(0) for k, v in grupos.items()}
    for cdg in np.nonzero(s["tu"] + s["td"] >= CONFIG["pat_min_casos"])[0]:
        cand[(int(cdg),)] = tuple(int(s[k][cdg]) for k in ("tu", "td", "eu", "ed"))
    pares = {k: v.T @ v for k, v in grupos.items()}
    tot = pares["tu"] + pares["td"]
    for c1, c2 in zip(*np.nonzero(np.triu(tot >= CONFIG["pat_min_casos"], 1))):
        cand[(int(c1), int(c2))] = tuple(int(pares[k][c1, c2]) for k in ("tu", "td", "eu", "ed"))
    rasgo_de = np.repeat(np.arange(len(CARD)), CARD)
    for nivel in (3, 4):
        prev = [k for k in cand if len(k) == nivel - 1]
        prev.sort(key=lambda k: -float(_sc(np.array(cand[k][0]), np.array(cand[k][1]))))
        for k in prev[:CONFIG["pat_haz"]]:
            mask = M[:, list(k)].all(1)
            usados = set(rasgo_de[list(k)])
            cu = {g: M[mask & sel].sum(0) for g, sel in
                  (("tu", ~te & (dd > 0)), ("td", ~te & (dd < 0)), ("eu", te & (dd > 0)), ("ed", te & (dd < 0)))}
            for c3 in np.nonzero(cu["tu"] + cu["td"] >= CONFIG["pat_min_casos"])[0]:
                if rasgo_de[c3] not in usados:
                    cand.setdefault(tuple(sorted(k + (int(c3),))), tuple(int(cu[g][c3]) for g in ("tu", "td", "eu", "ed")))
    confirmados = []
    for k, (u1, d1, u2, d2) in cand.items():
        dr = 1 if u1 >= d1 else -1
        n1, n2 = u1 + d1, u2 + d2
        p2 = (u2 if dr > 0 else d2) / n2 if n2 else 0.0
        pa = (u1 + u2 if dr > 0 else d1 + d2) / (n1 + n2)
        if n2 >= CONFIG["pat_min_prueba"] and p2 >= CONFIG["pat_min_pct"] / 100 and pa >= CONFIG["pat_min_pct"] / 100:
            lcb = pa - 1.96 * np.sqrt(pa * (1 - pa) / (n1 + n2))
            lcb2 = p2 - 1.96 * np.sqrt(p2 * (1 - p2) / n2)
            confirmados.append({"codigos": k, "dir": dr, "pct": 100 * pa, "prueba": 100 * p2, "n": n1 + n2,
                                "n_prueba": n2, "score": 1 + min(lcb, lcb2)})
    confirmados.sort(key=lambda p: -p["score"])
    return confirmados, len(cand)


def nombre_patron(codigos):
    rasgo_de = np.repeat(np.arange(len(CARD)), CARD)
    return " + ".join(nombre_rasgo(int(rasgo_de[c]), int(c - OFF[rasgo_de[c]])) for c in codigos)


def noticia(P, i, tf):
    """Huella de noticia: vela >= 2,5 ATR (hasta 4h) en las ultimas 3 velas o horario de noticias NY (hasta 1h)."""
    if TF_MIN[tf] > 240:
        return ""
    for k in range(max(i - 3, 0), i + 1):
        if P["choque"][k] >= CONFIG["noticia_atr"]:
            return (f"⚡ posible noticia {'ahora' if k == i else f'hace {i - k} velas'} "
                    f"(vela {P['choque'][k]:.1f}× ATR)")
    if TF_MIN[tf] <= 60:
        t = P["idx"][i].tz_convert(NY)
        hm = f"{t:%H:%M}"
        if any(a <= hm <= b for a, b in CONFIG["horarios_noticias"]):
            return "⏰ horario de noticias"
    return ""


def senal_dorada(nombre, tf, df):
    """La ULTIMA vela cerrada: si es la vela siguiente a una madre, arma el plan completo del indicador."""
    if df is None or len(df) < 150:
        return None, "sin datos suficientes"
    P = preparar(df, tf)
    i = len(df) - 1
    if not P["madre"][i]:
        return None, "la vela anterior no es madre"
    nv = CONFIG["velas_adelante"]
    casos = np.nonzero(P["madre"][:i - nv + 1])[0]               # solo casos ya terminados (no mira el futuro)
    casos = casos[np.isfinite(P["cierre"][casos]) & np.isfinite(P["sube"][casos])]
    coste = MERCADOS[nombre]["spread"]
    gp = plan_grupo(P, casos, i, coste)
    pat, probados, conflicto = None, 0, ""
    if CONFIG["patrones"]:
        confirmados, probados = buscar_patrones(P, casos)
        cod = P["X"][i] + OFF
        pat = next((p for p in confirmados if all(c in cod for c in p["codigos"])), None)
    if pat:
        match = casos[np.isin(P["X"][casos] + OFF, pat["codigos"]).sum(1) >= len(pat["codigos"])]
        plan = tp_sl(P["sube"][match], P["baja"][match], P["cierre"][match], pat["dir"], P["atr"][i], coste)
        if plan:
            if gp["dir"] and gp["dir"] != pat["dir"]:
                conflicto = (f"⚔ SEÑALES EN CONFLICTO: su grupo decía {'▲ SUBE' if gp['dir'] > 0 else '▼ BAJA'} "
                             f"{gp['pct']:.0f}% ({gp['casos']} casos), manda el ★ patrón")
            d, pct, n_c, fuente = pat["dir"], pat["pct"], pat["n"], "★ patrón"
        else:
            pat = None
    if not pat:
        d, pct, n_c, plan, fuente = gp["dir"], gp["pct"], gp["casos"], gp["plan"], NIVEL_TXT[gp["nivel"]]
    if d == 0 or not plan:
        return None, f"madre sin dirección clara ({gp['casos']} casos, 50/50 o pocos)"
    px, a = float(P["c"][i]), float(P["atr"][i])
    tp, sl = px + d * plan["tp"] * a, px - d * plan["sl"] * a
    s = {"activo": nombre, "tipo": MERCADOS[nombre]["tipo"], "tf": tf, "estrategia": f"dorada_{tf}", "dir": d,
         "bias": d, "pct": pct, "casos": n_c, "fuente": fuente, "entrada": px, "tp": tp, "sl": sl,
         "rr": plan["tp"] / plan["sl"], "ev": plan["ev"], "acierto": plan["acierto"], "dentro": float(P["dentro"][i]),
         "ocupa": float(P["ocupa"][i]), "lado": int(P["lado"][i]), "patron": pat and nombre_patron(pat["codigos"]),
         "patron_prueba": pat and pat["prueba"], "probados": probados, "conflicto": conflicto,
         "noticia": noticia(P, i, tf), "tendencia": TENDENCIA_TXT[P["tend"][i]], "vola": VOL_TXT[P["vola"][i]],
         "tend_num": [0, 1, -1][P["tend"][i]], "vol_r": float(P["vol_r"][i]), "adx": float(P["adx"][i]),
         "vela": P["idx"][i], "id": f"dorada|{tf}|{nombre}|{P['idx'][i]}"}
    return s, ""


# ----------------------------------------------------------------- ⚡ BARRIDO + ENVOLVENTE
def envolventes(df):
    """Arrays (compra, venta) por vela: barre la liquidez de las 2 velas anteriores y envuelve el cuerpo de la
    anterior con cuerpo grande, despues de venir en contra (compra tras bajada, venta tras subida)."""
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    a = atr(df).to_numpy()
    n = len(c)
    compra, venta = np.zeros(n, bool), np.zeros(n, bool)
    if n < 8:
        return compra, venta
    i = np.arange(6, n)
    grande = np.abs(c[i] - o[i]) >= CONFIG["env_cuerpo_atr"] * a[i]
    compra[i] = ((c[i - 1] < c[i - 5]) & (c[i - 1] < o[i - 1]) & (l[i] < np.minimum(l[i - 1], l[i - 2]))
                 & (c[i] > o[i]) & (c[i] > o[i - 1]) & grande)
    venta[i] = ((c[i - 1] > c[i - 5]) & (c[i - 1] > o[i - 1]) & (h[i] > np.maximum(h[i - 1], h[i - 2]))
                & (c[i] < o[i]) & (c[i] < o[i - 1]) & grande)
    return compra, venta


def _r_envolvente(df, idx, d, spread):
    """Resultado en R de cada caso pasado: SL detras de la mecha (+0,1 ATR), TP a env_rr R, max env_velas velas."""
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    a = atr(df).to_numpy()
    nv, rr = CONFIG["env_velas"], CONFIG["env_rr"]
    idx = idx[idx + nv < len(c)]
    if len(idx) == 0:
        return np.array([])
    off = np.arange(1, nv + 1)
    H, L, C = h[idx[:, None] + off], l[idx[:, None] + off], c[idx[:, None] + off]
    e = c[idx]
    sl = ((e - l[idx]) if d > 0 else (h[idx] - e)) + 0.1 * a[idx]
    fav = np.maximum.accumulate((H - e[:, None]) if d > 0 else (e[:, None] - L), axis=1)
    adv = np.maximum.accumulate((e[:, None] - L) if d > 0 else (H - e[:, None]), axis=1)
    t_sl = np.where((adv >= sl[:, None]).any(1), (adv >= sl[:, None]).argmax(1), 10 ** 6)
    t_tp = np.where((fav >= rr * sl[:, None]).any(1), (fav >= rr * sl[:, None]).argmax(1), 10 ** 6)
    fin = (C[:, -1] - e) * d / sl
    return np.where((t_sl < nv) & (t_sl <= t_tp), -1.0, np.where(t_tp < nv, rr, fin)) - spread / sl


def tendencia_mayor(df, tf):
    """+1 / -1: la ultima vela MAYOR cerrada (H1 o H4) cierra sobre / bajo su EMA 50."""
    mayor = CONFIG["temporalidades"][tf]
    h = df["close"].resample(mayor, label="left", closed="left").last().dropna()
    h = h[h.index + pd.Timedelta(minutes=TF_MIN[mayor]) <= df.index[-1] + pd.Timedelta(minutes=TF_MIN[tf])]
    if len(h) < 60:
        return 0
    return 1 if h.iloc[-1] > ema(h, 50).iloc[-1] else -1


def senal_envolvente(nombre, tf, df):
    if not CONFIG["envolvente"] or df is None or len(df) < 120:
        return None, "sin datos"
    compra, venta = envolventes(df)
    i = len(df) - 1
    d = 1 if compra[i] else -1 if venta[i] else 0
    if d == 0:
        return None, "sin barrido + envolvente"
    o, h, l, c = (float(df[x].iloc[i]) for x in ("open", "high", "low", "close"))
    a = float(atr(df).iloc[-1])
    sl = (l - 0.1 * a) if d > 0 else (h + 0.1 * a)
    riesgo = abs(c - sl)
    pasados = np.nonzero(compra if d > 0 else venta)[0]
    r = _r_envolvente(df, pasados[pasados < i], d, MERCADOS[nombre]["spread"])
    tm = tendencia_mayor(df, tf)
    return {"activo": nombre, "tipo": MERCADOS[nombre]["tipo"], "tf": tf, "estrategia": f"envolvente_{tf}",
            "dir": d, "bias": d, "entrada": c, "sl": sl, "riesgo": riesgo,
            "tp1": c + d * riesgo, "tp2": c + d * CONFIG["env_rr"] * riesgo, "tp3": c + d * 3 * riesgo,
            "nivel": l if d > 0 else h, "cuerpo_atr": abs(c - o) / a if a > 0 else 0.0,
            "a_favor": tm == d, "tendencia": tm, "casos": len(r),
            "ev": float(r.mean()) if len(r) else None, "gana": float(100 * (r > 0).mean()) if len(r) else None,
            "vela": df.index[i], "id": f"envolvente|{tf}|{nombre}|{df.index[i]}"}, ""


def texto_envolvente(s):
    compra = s["dir"] > 0
    hora = pd.Timestamp(s["vela"]).tz_convert(NY) + pd.Timedelta(minutes=TF_MIN[s["tf"]])
    mayor = NOMBRE_TF[CONFIG["temporalidades"][s["tf"]]].replace("1H", "H1")
    hist = (f"📊 En el historial ({s['casos']} casos): TP {CONFIG['env_rr']:g}R {s['ev']:+.2f} R por operación · "
            f"gana {s['gana']:.0f}%" if s.get("casos") else "📊 Primer caso en el historial cargado")
    return "\n".join([
        f"🟡 ⚡ {'🟢 COMPRA' if compra else '🔴 VENTA'} {s['activo']} · BARRIDO + ENVOLVENTE {NOMBRE_TF[s['tf']]}",
        f"🧹 Barrió el {'mínimo' if compra else 'máximo'} {fmt(s['nivel'])} y envolvió la vela anterior "
        f"(cuerpo {s['cuerpo_atr']:.1f} ATR)",
        f"🎯 Entrada: {fmt(s['entrada'])} ({hora:%H:%M} NY)",
        f"🛑 SL: {fmt(s['sl'])} (detrás de la mecha del barrido · {fmt(s['riesgo'])})",
        f"✅ TP {CONFIG['env_rr']:g}R: {fmt(s['tp2'])} · TP 1R: {fmt(s['tp1'])} · TP 3R: {fmt(s['tp3'])}",
        (f"📈 Tendencia {mayor}: A FAVOR ✅" if s["a_favor"] else
         f"⚠ Tendencia {mayor}: EN CONTRA (en la medición, a favor de la tendencia funcionó mejor)"),
        hist])


# ----------------------------------------------------------------- 🎌 DICCIONARIO DE VELAS JAPONESAS
JAPONESAS = {
    "CDL2CROWS": "Dos cuervos", "CDL3BLACKCROWS": "Tres cuervos negros", "CDL3INSIDE": "Tres dentro",
    "CDL3LINESTRIKE": "Three line strike", "CDL3OUTSIDE": "Tres fuera", "CDL3STARSINSOUTH": "Tres estrellas en el sur",
    "CDL3WHITESOLDIERS": "Tres soldados blancos", "CDLABANDONEDBABY": "Bebé abandonado",
    "CDLADVANCEBLOCK": "Bloque de avance", "CDLBELTHOLD": "Belt hold (cinturón)", "CDLBREAKAWAY": "Breakaway (ruptura)",
    "CDLCLOSINGMARUBOZU": "Marubozu de cierre", "CDLCONCEALBABYSWALL": "Golondrina bebé oculta",
    "CDLCOUNTERATTACK": "Contraataque", "CDLDARKCLOUDCOVER": "Nube oscura", "CDLDOJI": "Doji",
    "CDLDOJISTAR": "Estrella doji", "CDLDRAGONFLYDOJI": "Doji libélula", "CDLENGULFING": "Envolvente",
    "CDLEVENINGDOJISTAR": "Estrella doji del atardecer", "CDLEVENINGSTAR": "Estrella del atardecer",
    "CDLGAPSIDESIDEWHITE": "Huecos laterales blancos", "CDLGRAVESTONEDOJI": "Doji lápida", "CDLHAMMER": "Martillo",
    "CDLHANGINGMAN": "Hombre colgado", "CDLHARAMI": "Harami", "CDLHARAMICROSS": "Harami cruz",
    "CDLHIGHWAVE": "Ola alta", "CDLHIKKAKE": "Hikkake", "CDLHIKKAKEMOD": "Hikkake modificado",
    "CDLHOMINGPIGEON": "Paloma mensajera", "CDLIDENTICAL3CROWS": "Tres cuervos idénticos",
    "CDLINNECK": "En el cuello (in-neck)", "CDLINVERTEDHAMMER": "Martillo invertido", "CDLKICKING": "Patada (kicking)",
    "CDLKICKINGBYLENGTH": "Patada por longitud", "CDLLADDERBOTTOM": "Escalera inferior",
    "CDLLONGLEGGEDDOJI": "Doji de piernas largas", "CDLLONGLINE": "Vela larga", "CDLMARUBOZU": "Marubozu",
    "CDLMATCHINGLOW": "Mínimos iguales", "CDLMATHOLD": "Mat hold", "CDLMORNINGDOJISTAR": "Estrella doji de la mañana",
    "CDLMORNINGSTAR": "Estrella de la mañana", "CDLONNECK": "Sobre el cuello (on-neck)", "CDLPIERCING": "Pauta penetrante",
    "CDLRICKSHAWMAN": "Hombre del rickshaw", "CDLRISEFALL3METHODS": "Tres métodos",
    "CDLSEPARATINGLINES": "Líneas separadas", "CDLSHOOTINGSTAR": "Estrella fugaz", "CDLSHORTLINE": "Vela corta",
    "CDLSPINNINGTOP": "Peonza (spinning top)", "CDLSTALLEDPATTERN": "Patrón estancado",
    "CDLSTICKSANDWICH": "Sándwich", "CDLTAKURI": "Takuri", "CDLTASUKIGAP": "Hueco tasuki",
    "CDLTHRUSTING": "Empuje (thrusting)", "CDLTRISTAR": "Tri-estrella", "CDLUNIQUE3RIVER": "Tres ríos",
    "CDLUPSIDEGAP2CROWS": "Dos cuervos con hueco", "CDLXSIDEGAP3METHODS": "Tres métodos con hueco"}


def velas_japonesas(df):
    """Matriz vela x patron: +1 version alcista, -1 version bajista, 0 nada (reglas oficiales de TA-Lib)."""
    if talib is None:
        return None
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    return np.column_stack([np.sign(getattr(talib, f)(o, h, l, c)) for f in JAPONESAS]).astype(int)


def plan_casos(P, sel, i, coste):
    """Como la vela madre: direccion, % y TP/SL con esos casos del historial y, si alcanza, el MISMO contexto."""
    mc = CONFIG["min_casos"]
    misma_t = sel[P["tend"][sel] == P["tend"][i]]
    misma_tv = misma_t[P["vola"][misma_t] == P["vola"][i]]
    nivel = 2 if len(misma_tv) >= mc else 1 if len(misma_t) >= mc else 0
    sel = [sel, misma_t, misma_tv][nivel]
    cl = P["cierre"][sel]
    nu, nd = int((cl > 0).sum()), int((cl < 0).sum())
    d = (1 if nu > nd else -1) if len(sel) >= mc and nu != nd else 0
    pct = 100 * max(nu, nd) / (nu + nd) if nu + nd else 0.0
    plan = tp_sl(P["sube"][sel], P["baja"][sel], cl, d, P["atr"][i], coste) if d else None
    return {"dir": d, "pct": pct, "casos": len(sel), "nivel": nivel, "plan": plan}


def contexto_japones(df, tf):
    """Ubicacion (Nison/Bulkowski): soporte = minimo de 20 velas, PDL o minimo de la vela mayor (a 0,5 ATR) o tercio
    bajo del rango de 100 velas; resistencia = lo mismo arriba."""
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    a = atr(df).to_numpy()
    s = pd.Series
    min20, max20 = s(l).rolling(20).min().shift(1).to_numpy(), s(h).rolling(20).max().shift(1).to_numpy()
    d = df.resample("1D").agg({"high": "max", "low": "min"}).shift(1)
    pdh = d["high"].reindex(df.index.floor("1D")).to_numpy()
    pdl = d["low"].reindex(df.index.floor("1D")).to_numpy()
    _, hH, hL = _vela_mayor_anterior(df, tf)
    with np.errstate(invalid="ignore"):
        cerca = lambda x, nivel: np.abs(x - nivel) <= 0.5 * a
        hi100, lo100 = s(h).rolling(100).max().to_numpy(), s(l).rolling(100).min().to_numpy()
        pos = (c - lo100) / np.where(hi100 > lo100, hi100 - lo100, np.nan)
        soporte = cerca(l, min20) | cerca(l, pdl) | cerca(l, hL) | (l < min20) | (pos < 1 / 3)
        resistencia = cerca(h, max20) | cerca(h, pdh) | cerca(h, hH) | (h > max20) | (pos > 2 / 3)
    return soporte, resistencia


def senal_japonesa(nombre, tf, df):
    if CONFIG.get("jp_contexto"):
        return senal_japonesa_contexto(nombre, tf, df)
    return senal_japonesa_cruda(nombre, tf, df)


def senal_japonesa_contexto(nombre, tf, df):
    """La vela ANTERIOR forma un patron japones en su sitio (alcista en soporte, bajista en resistencia), la ULTIMA lo
    CONFIRMA (cierra sobre su maximo / bajo su minimo) y va a favor de la tendencia. El %, el TP y el SL salen solo
    de los casos del historial con ese MISMO patron y ese MISMO contexto."""
    if not CONFIG["japonesas"] or talib is None or df is None or len(df) < 150:
        return None, "sin diccionario o sin datos"
    J = velas_japonesas(df)
    P = preparar(df, tf)
    sop, res = contexto_japones(df, tf)
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    i, nv = len(df) - 1, CONFIG["velas_adelante"]
    tend = np.array([0, 1, -1])[P["tend"]]
    hechos = np.nonzero(J[i - 1])[0]
    if not len(hechos):
        return None, "sin patrón japonés en la vela anterior"
    validos = np.isfinite(P["cierre"]) & np.isfinite(P["sube"])
    validos[i - nv + 1:] = False
    k = np.arange(1, len(c))
    coste, lista = MERCADOS[nombre]["spread"], []
    for f in hechos:
        d = int(J[i - 1, f])
        def en_contexto(j):                                          # j = vela de confirmacion
            conf = (c[j] > h[j - 1]) if d > 0 else (c[j] < l[j - 1])
            sitio = sop[j - 1] if d > 0 else res[j - 1]
            return conf & sitio & (tend[j] == d)
        if not en_contexto(i):
            continue
        sel = k[(J[k - 1, f] == d) & en_contexto(k) & validos[k]]
        if len(sel) < CONFIG["jp_min_casos"]:
            continue
        cl = P["cierre"][sel]
        pct = 100 * ((cl * d) > 0).sum() / max(np.count_nonzero(cl), 1)
        plan = tp_sl(P["sube"][sel], P["baja"][sel], cl, d, P["atr"][i], coste)
        if plan:
            lista.append({"dir": d, "pct": pct, "casos": len(sel), "nivel": 0, "plan": plan,
                          "patron": JAPONESAS[list(JAPONESAS)[f]], "version": "alcista" if d > 0 else "bajista"})
    if not lista:
        return None, "patrón sin confirmación, fuera de su sitio, contra la tendencia o con pocos casos"
    lista.sort(key=lambda x: (-x["plan"]["ev"], -x["casos"]))
    b = lista[0]
    if b["pct"] < CONFIG["jp_min_pct"]:
        return None, f"mejor patrón {b['patron']} {b['pct']:.0f}% (< {CONFIG['jp_min_pct']:.0f}%)"
    px, a, d = float(P["c"][i]), float(P["atr"][i]), b["dir"]
    return {"activo": nombre, "tipo": MERCADOS[nombre]["tipo"], "tf": tf, "estrategia": f"japonesa_{tf}", "dir": d,
            "bias": d, "pct": b["pct"], "casos": b["casos"], "patron": b["patron"], "version": b["version"],
            "fuente": "confirmada · " + ("en soporte" if d > 0 else "en resistencia") + " · a favor de la tendencia",
            "entrada": px, "tp": px + d * b["plan"]["tp"] * a, "sl": px - d * b["plan"]["sl"] * a,
            "rr": b["plan"]["tp"] / b["plan"]["sl"], "ev": b["plan"]["ev"], "acierto": b["plan"]["acierto"],
            "otros": lista[1:4], "noticia": noticia(P, i, tf), "tendencia": TENDENCIA_TXT[P["tend"][i]],
            "vola": VOL_TXT[P["vola"][i]], "vol_r": float(P["vol_r"][i]), "tend_num": [0, 1, -1][P["tend"][i]],
            "adx": float(P["adx"][i]), "vela": P["idx"][i], "id": f"japonesa|{tf}|{nombre}|{P['idx'][i]}"}, ""


def senal_japonesa_cruda(nombre, tf, df):
    """En la ULTIMA vela cerrada: que patrones japoneses hay, que hizo el precio con cada uno en el historial y,
    si el mejor da >= jp_min_pct, el plan completo (entrada, TP inteligente, SL, prueba en el historial)."""
    if not CONFIG["japonesas"] or talib is None or df is None or len(df) < 150:
        return None, "sin diccionario o sin datos"
    J = velas_japonesas(df)
    P = preparar(df, tf)
    i, nv = len(df) - 1, CONFIG["velas_adelante"]
    hechos = np.nonzero(J[i])[0]
    if not len(hechos):
        return None, "sin patrón japonés en la vela"
    validos = np.isfinite(P["cierre"]) & np.isfinite(P["sube"])
    validos[i - nv + 1:] = False                                     # solo casos ya terminados
    coste, lista = MERCADOS[nombre]["spread"], []
    for f in hechos:
        sel = np.nonzero(validos & (J[:, f] == J[i, f]))[0]
        if len(sel) < CONFIG["jp_min_casos"]:
            continue
        gp = plan_casos(P, sel, i, coste)
        if gp["dir"] and gp["plan"]:
            codigo = list(JAPONESAS)[f]
            lista.append({**gp, "patron": JAPONESAS[codigo], "version": "alcista" if J[i, f] > 0 else "bajista"})
    if not lista:
        return None, "patrones sin casos suficientes"
    lista.sort(key=lambda x: (-x["pct"], -x["casos"]))
    b = lista[0]
    if b["pct"] < CONFIG["jp_min_pct"]:
        return None, f"mejor patrón {b['patron']} {b['pct']:.0f}% (< {CONFIG['jp_min_pct']:.0f}%)"
    px, a, d = float(P["c"][i]), float(P["atr"][i]), b["dir"]
    return {"activo": nombre, "tipo": MERCADOS[nombre]["tipo"], "tf": tf, "estrategia": f"japonesa_{tf}", "dir": d,
            "bias": d, "pct": b["pct"], "casos": b["casos"], "fuente": NIVEL_TXT[b["nivel"]], "patron": b["patron"],
            "version": b["version"], "entrada": px, "tp": px + d * b["plan"]["tp"] * a,
            "sl": px - d * b["plan"]["sl"] * a, "rr": b["plan"]["tp"] / b["plan"]["sl"], "ev": b["plan"]["ev"],
            "acierto": b["plan"]["acierto"], "otros": lista[1:4], "noticia": noticia(P, i, tf),
            "tendencia": TENDENCIA_TXT[P["tend"][i]], "vola": VOL_TXT[P["vola"][i]], "vol_r": float(P["vol_r"][i]),
            "tend_num": [0, 1, -1][P["tend"][i]], "adx": float(P["adx"][i]), "vela": P["idx"][i],
            "id": f"japonesa|{tf}|{nombre}|{P['idx'][i]}"}, ""


def texto_japonesa(s):
    compra = s["dir"] > 0
    hora = pd.Timestamp(s["vela"]).tz_convert(NY) + pd.Timedelta(minutes=TF_MIN[s["tf"]])
    nv, flecha = CONFIG["velas_adelante"], "▲" if compra else "▼"
    lineas = [
        f"🟡 🎌 {'🟢 COMPRA' if compra else '🔴 VENTA'} {s['activo']} · VELAS JAPONESAS {NOMBRE_TF[s['tf']]} · "
        f"{flecha}{s['pct']:.0f}%",
        f"🕯 {s['patron']} ({s['version']}) · {s['casos']} casos ({s['fuente']}): "
        f"{'subió' if compra else 'bajó'} el {s['pct']:.0f}% de las veces en {nv} velas",
        f"🎯 Entrada: {fmt(s['entrada'])} ({hora:%H:%M} NY)",
        (f"🎯 OBJETIVO: {fmt(s['tp'])} · lo alcanzó el {CONFIG['alcance_tp']}% de los casos en {nv} velas"
         if s["pct"] >= CONFIG["objetivo_min"] else
         f"✅ TP: {fmt(s['tp'])} · el {CONFIG['alcance_tp']}% de los casos llegó en {nv} velas"),
        f"🛑 SL: {fmt(s['sl'])} · solo el {100 - CONFIG['alcance_sl']}% fue más allá · R:R 1:{s['rr']:.1f}",
        (f"✓ GANA en el historial: {s['ev']:+.2f} R por operación · acierta {s['acierto']:.0f}%" if s["ev"] > 0 else
         f"⚠ NO OPERAR: en el historial pierde {s['ev']:.2f} R por operación · acierta {s['acierto']:.0f}%")]
    if s.get("otros"):
        lineas.append("📚 También en esta vela: " + " · ".join(
            f"{o['patron']} {'▲' if o['dir'] > 0 else '▼'}{o['pct']:.0f}% ({o['casos']})" for o in s["otros"]))
    if s.get("noticia"):
        lineas.append(f"⚡ NOTICIA: mejor NO operar ahora ({s['noticia']})")
    lineas.append(f"📊 {s['tendencia']} (ADX {s['adx']:.0f}) · volatilidad {s['vola']} ({s['vol_r']:.1f}× lo normal)")
    return "\n".join(lineas)


# ----------------------------------------------------------------- DATOS (historial + velas recientes)
_HIST = {}


def historial(nombre, tf):
    """El historial que 'carga' cada temporalidad (como TradingView), refrescado cada hora y unido a lo reciente."""
    v = _HIST.get((nombre, tf))
    if v is None or time.time() - v[0] > 3600:
        m = MERCADOS[nombre]
        desde = datetime.now(UTC) - timedelta(days=CONFIG["dias_historial"][tf])
        df = velas_ccxt(m["ccxt"], tf, desde=desde) if m.get("ccxt") else None
        if df is None or len(df) < 300:
            df = velas_yf(m["yf"], tf, desde=desde)
        if df is not None:
            _HIST[(nombre, tf)] = v = (time.time(), df)
    base = v[1] if v else None
    rec = obtener(nombre, tf)
    if base is None:
        return rec
    if rec is None:
        return base
    d = pd.concat([base, rec])
    return d[~d.index.duplicated(keep="last")].sort_index()


def pasa_filtro(s):
    """Solo senales con ventaja medida: gana en el historial (>= min_ev R), a favor de la tendencia, R:R >= min_rr
    y sin noticia. Devuelve (True/False, motivo)."""
    if not CONFIG["filtro_estricto"] or s.get("estrategia", "").startswith(("rango_madre", "pivote")):
        return True, ""                                               # el rango de la madre manda siempre
    if s.get("noticia"):
        return False, "noticia"
    if s.get("estrategia", "").startswith("envolvente"):
        if not s["a_favor"]:
            return False, "envolvente en contra de la tendencia"
        if s.get("ev") is None or s["ev"] < CONFIG["min_ev"]:
            return False, "envolvente sin ventaja en el historial"
        return True, ""
    if s.get("tend_num", 0) != s["dir"]:
        return False, f"en contra de la tendencia ({s.get('tendencia', '')})"
    if s["ev"] < CONFIG["min_ev"]:
        return False, f"sin ventaja en el historial ({s['ev']:+.2f} R)"
    if s["rr"] < CONFIG["min_rr"]:
        return False, f"R:R 1:{s['rr']:.1f} < 1:{CONFIG['min_rr']:g}"
    return True, ""


# ----------------------------------------------------------------- 📦 RANGO DE LA VELA MADRE
def rango_madre(df):
    """Por vela (la SIGUIENTE a la madre): +1 si es VERDE con > rm_pct_dentro % de su cuerpo dentro del rango de la
    madre (maximo-minimo, con mechas) y aun no llego al maximo; -1 si es ROJA y aun no llego al minimo; 0 nada."""
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    a = atr(df).to_numpy()
    n = len(c)
    out = np.zeros(n, int)
    if n < 20:
        return out
    mH, mL = np.r_[np.nan, h[:-1]], np.r_[np.nan, l[:-1]]
    mO, mC, a1 = np.r_[np.nan, o[:-1]], np.r_[np.nan, c[:-1]], np.r_[np.nan, a[:-1]]
    rango = mH - mL
    with np.errstate(invalid="ignore", divide="ignore"):
        madre = (rango >= CONFIG["atr_madre"] * a1) & (np.abs(mC - mO) >= CONFIG["cuerpo_min"] / 100 * rango)
        top, bot = np.maximum(o, c), np.minimum(o, c)
        cuerpo = top - bot
        dentro = np.clip(np.minimum(top, mH) - np.maximum(bot, mL), 0, None) / np.where(cuerpo > 0, cuerpo, np.nan)
        ok = madre & (dentro * 100 > CONFIG["rm_pct_dentro"])
    out[ok & (c > o) & (c < mH)] = 1
    out[ok & (c < o) & (c > mL)] = -1
    # MADRE AL REVES: la vela siguiente es del color contrario y ENVUELVE todo el cuerpo de la madre (y es grande):
    # el precio sigue su color, rompe el rango y recorre su tamaño. Se marca con +2 / -2.
    with np.errstate(invalid="ignore"):
        mtop, mbot = np.maximum(mO, mC), np.minimum(mO, mC)
        envuelve = (top >= mtop) & (bot <= mbot) & (cuerpo > mtop - mbot) & ((h - l) >= CONFIG["atr_madre"] * a)
    out[envuelve & (c > o) & (mC < mO)] = 2
    out[envuelve & (c < o) & (mC > mO)] = -2
    return out


def _plan_rango(o, h, l, c, a, i, d, reves=False):
    """DENTRO: entrada al cierre de la vela siguiente, TP en el extremo del rango de la madre, SL al otro lado.
    AL REVES: TP = entrada + el tamaño del rango (madre + vela que envuelve), SL al otro lado del rango.
    El SL queda al menos a 0,3 ATR de la entrada."""
    hi, lo = max(h[i], h[i - 1]), min(l[i], l[i - 1])
    if reves:
        tp = c[i] + d * (hi - lo)
    else:
        tp = h[i - 1] if d > 0 else l[i - 1]
    sl = (lo - CONFIG["rm_margen_sl"] * a[i]) if d > 0 else (hi + CONFIG["rm_margen_sl"] * a[i])
    if abs(c[i] - sl) < 0.3 * a[i]:
        sl = c[i] - d * 0.3 * a[i]
    return c[i], tp, sl


def historial_rango(df, senal, d, mismo_color_madre, coste, hasta):
    """Casos pasados con la misma direccion (y el mismo color de madre): llego al objetivo antes que al SL?"""
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    a = atr(df).to_numpy()
    nv = CONFIG["rm_velas"]
    idx = np.nonzero(senal == d)[0]
    idx = idx[(idx + nv < hasta) & (idx > 15)]
    reves, d = abs(d) == 2, int(np.sign(d))
    if mismo_color_madre is not None:
        idx = idx[np.sign(c[idx - 1] - o[idx - 1]) == mismo_color_madre]
    rs, gana, velas = [], 0, []
    for i in idx:
        e, tp, sl = _plan_rango(o, h, l, c, a, i, d, reves)
        riesgo = abs(e - sl)
        if riesgo <= 0 or abs(tp - e) / riesgo < CONFIG["rm_min_rr"]:
            continue
        r = None
        for k in range(i + 1, i + 1 + nv):
            if (l[k] <= sl) if d > 0 else (h[k] >= sl):
                r = -1.0
                break
            if (h[k] >= tp) if d > 0 else (l[k] <= tp):
                r = abs(tp - e) / riesgo
                gana += 1
                velas.append(k - i)
                break
        if r is None:
            r = (c[i + nv] - e) * d / riesgo
        rs.append(r - coste / riesgo)
    n = len(rs)
    return {"n": n, "llega": 100 * gana / n if n else 0.0, "ev": float(np.mean(rs)) if n else 0.0,
            "velas": float(np.median(velas)) if velas else None}


def senal_rango_madre(nombre, tf, df):
    if not CONFIG["rango_madre"] or df is None or len(df) < 60:
        return None, "sin datos"
    reglas = CONFIG.get("reglas_mercado", {}).get(nombre, {})
    if reglas.get("rango_tfs") and tf not in reglas["rango_tfs"]:
        return None, f"rango madre de {nombre} solo en {', '.join(reglas['rango_tfs'])}"
    senal = rango_madre(df)
    i = len(df) - 1
    tipo = int(senal[i])
    if tipo == 0:
        return None, "sin madre con vela siguiente dentro de su rango ni madre al revés"
    d, reves = int(np.sign(tipo)), abs(tipo) == 2
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    a = atr(df).to_numpy()
    e, tp, sl = _plan_rango(o, h, l, c, a, i, d, reves)
    riesgo = abs(e - sl)
    if riesgo <= 0 or abs(tp - e) / riesgo < CONFIG["rm_min_rr"]:
        return None, f"TP demasiado cerca (R:R 1:{abs(tp - e) / max(riesgo, 1e-9):.1f})"
    if reglas.get("spread_x") and riesgo < reglas["spread_x"] * MERCADOS[nombre]["spread"]:
        return None, f"SL chico frente al spread (< {reglas['spread_x']}× spread)"
    if reglas.get("momentum"):
        d1 = df["close"].resample("1D").last().dropna()
        d1 = d1[d1.index < df.index[i].floor("1D")]                     # solo dias ya cerrados
        if len(d1) <= reglas["momentum"]:
            return None, "sin historial para el momentum"
        if int(np.sign(d1.iloc[-1] - d1.iloc[-1 - reglas["momentum"]])) != d:
            return None, f"contra el momentum de {reglas['momentum']} días"
    top, bot = max(o[i], c[i]), min(o[i], c[i])
    dentro = 100 * max(0.0, min(top, h[i - 1]) - max(bot, l[i - 1])) / (top - bot) if top > bot else 0.0
    color_madre = int(np.sign(c[i - 1] - o[i - 1]))
    coste = MERCADOS[nombre]["spread"]
    hist = historial_rango(df, senal, tipo, color_madre, coste, i)
    if hist["n"] < CONFIG["min_casos"]:                                 # pocos casos con ese color de madre
        hist = {**historial_rango(df, senal, tipo, None, coste, i), "todas": True}
    if hist["n"] >= CONFIG["min_casos"] and hist["ev"] <= 0:
        return None, f"sin ventaja en su propio historial ({hist['ev']:+.2f} R por operación)"
    return {"activo": nombre, "tipo": MERCADOS[nombre]["tipo"], "tf": tf, "estrategia": f"rango_madre_{tf}",
            "dir": d, "bias": d, "entrada": e, "tp": tp, "sl": sl, "riesgo": riesgo,
            "rr": abs(tp - e) / riesgo if riesgo > 0 else 0.0, "madre_h": h[i - 1], "madre_l": l[i - 1],
            "madre_color": color_madre, "dentro": dentro, "hist": hist, "vela": df.index[i], "reves": reves,
            "rango_h": max(h[i], h[i - 1]), "rango_l": min(l[i], l[i - 1]),
            "id": f"rango_madre|{tf}|{nombre}|{df.index[i]}"}, ""


def texto_rango_madre(s):
    compra = s["dir"] > 0
    hora = pd.Timestamp(s["vela"]).tz_convert(NY) + pd.Timedelta(minutes=TF_MIN[s["tf"]])
    hst = s["hist"]
    if s.get("reves"):
        cab = [f"🟡 🔄 {'🟢 COMPRA' if compra else '🔴 VENTA'} {s['activo']} · MADRE AL REVÉS {NOMBRE_TF[s['tf']]}",
               f"🕯 Madre {'alcista' if s['madre_color'] > 0 else 'bajista'} envuelta por una vela "
               f"{'verde' if compra else 'roja'} · rango {fmt(s['rango_l'])} – {fmt(s['rango_h'])} → va "
               f"{'para ARRIBA' if compra else 'para ABAJO'} el tamaño del rango",
               f"🎯 Entrada: {fmt(s['entrada'])} ({hora:%H:%M} NY)",
               f"✅ TP (tamaño del rango): {fmt(s['tp'])} · {fmt(abs(s['tp'] - s['entrada']))}"]
    else:
        cab = [f"🟡 📦 {'🟢 COMPRA' if compra else '🔴 VENTA'} {s['activo']} · RANGO MADRE {NOMBRE_TF[s['tf']]}",
               f"🕯 Madre {'alcista' if s['madre_color'] > 0 else 'bajista'} {fmt(s['madre_l'])} – {fmt(s['madre_h'])} · "
               f"vela {'verde' if compra else 'roja'} con {s['dentro']:.0f}% del cuerpo dentro → busca el "
               f"{'MÁXIMO' if compra else 'MÍNIMO'} del rango",
               f"🎯 Entrada: {fmt(s['entrada'])} ({hora:%H:%M} NY)",
               f"✅ TP ({'máximo' if compra else 'mínimo'} de la madre): {fmt(s['tp'])} · "
               f"{fmt(abs(s['tp'] - s['entrada']))}"]
    lineas = cab + [
        f"🛑 SL: {fmt(s['sl'])} ({'bajo' if compra else 'sobre'} el rango · {fmt(s['riesgo'])}) · R:R 1:{s['rr']:.1f}"]
    if s.get("pivotes"):
        lineas.append(linea_pivotes(s["pivotes"], s.get("pivote_htf", "1D"), s["dir"]))
    if s.get("vantage"):
        lineas.append(linea_vantage(s["vantage"]) + " ✅ a favor")
    v = CONFIG["valor_001"].get(s["activo"])
    if v:
        sp = MERCADOS[s["activo"]]["spread"]
        sl_usd, tp_usd = (s["riesgo"] + sp) * v, max(abs(s["tp"] - s["entrada"]) - sp, 0) * v
        lineas.append(f"💵 Con 0,01 lotes: SL ${sl_usd:.2f} · TP ${tp_usd:.2f} · "
                      + (f"✅ cabe en ${CONFIG['riesgo_usd']:g}" if sl_usd <= CONFIG["riesgo_usd"] else
                         f"⛔ no cabe en ${CONFIG['riesgo_usd']:g}"))
    if hst["n"]:
        lineas.append(
            f"📊 Historial ({hst['n']} casos{', todas las madres' if hst.get('todas') else ', misma madre'}): llegó al "
            f"objetivo antes que al SL el {hst['llega']:.0f}%"
            + (f" · tardó ~{hst['velas']:.0f} velas" if hst.get("velas") else "")
            + f" · {hst['ev']:+.2f} R por operación {'✓' if hst['ev'] > 0 else '⚠'}")
    return "\n".join(lineas)


# ----------------------------------------------------------------- 🧭 ANALISIS ESTILO VANTAGE AI
def origen_vantage(df):
    """Las velas de 4H y diarias del broker arrancan a las 17:00 de Nueva York (cierre del dia de mercado). Devuelve
    ese origen (en UTC) para que nuestras velas mayores coincidan con las de Vantage."""
    t = pd.Timestamp(df.index[-1]).tz_convert(NY)
    o = t.normalize() + pd.Timedelta(hours=17)
    if o > t:
        o -= pd.Timedelta(days=1)
    return o.tz_convert("UTC")


def mayor(df, tf, agg):
    """Resample a la temporalidad mayor alineado con el broker (4H y diario desde las 17:00 NY)."""
    if tf in ("1h", "60min", "1H"):
        return df.resample(tf, label="left", closed="left").agg(agg)
    freq = "24h" if tf in ("1D", "D", "1d") else tf          # "24h" para que el origen de las 17:00 NY aplique
    return df.resample(freq, label="left", closed="left", origin=origen_vantage(df)).agg(agg)


def vantage_series(df):
    """Para cada vela: el voto de la ultima vela de 4H CERRADA, como el medidor de Vantage AI.
    EMA 5/20/50/100 (precio encima = comprar) + RSI, StochRSI, Williams %R, MACD, CCI y Momentum.
    Devuelve DataFrame con compra, venta, neutral, emas_venta, emas_compra y dir (+1 comprar, -1 vender, 0 neutral)."""
    v_tf = CONFIG["vantage_tf"]
    h4 = mayor(df, v_tf, {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    c, h, l = h4["close"], h4["high"], h4["low"]
    votos = [np.sign(c - ema(c, n)) for n in (5, 20, 50, 100)]
    r = rsi(c)
    votos.append(np.where(r < 30, 1, np.where(r > 70, -1, 0)))
    st = (r - r.rolling(14).min()) / (r.rolling(14).max() - r.rolling(14).min()).replace(0, np.nan) * 100
    k = st.rolling(3).mean()
    votos.append(np.where(k < 20, 1, np.where(k > 80, -1, 0)))
    wr = -100 * (h.rolling(14).max() - c) / (h.rolling(14).max() - l.rolling(14).min()).replace(0, np.nan)
    votos.append(np.where(wr < -80, 1, np.where(wr > -20, -1, 0)))
    macd = ema(c, 12) - ema(c, 26)
    votos.append(np.sign(macd - ema(macd, 9)))
    tp = (h + l + c) / 3
    md = tp.rolling(20).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    cci = (tp - tp.rolling(20).mean()) / (0.015 * md.replace(0, np.nan))
    votos.append(np.where(cci < -100, 1, np.where(cci > 100, -1, 0)))
    votos.append(np.sign(c - c.shift(10)))
    V = np.nan_to_num(np.column_stack([np.asarray(x, float) for x in votos]))
    compra, venta = (V > 0).sum(1), (V < 0).sum(1)
    emas_c, emas_v = (V[:, :4] > 0).sum(1), (V[:, :4] < 0).sum(1)
    m = CONFIG["vantage_margen"]
    d = np.where(compra - venta >= m, 1, np.where(venta - compra >= m, -1, 0))
    cierre = h4.index + pd.Timedelta(minutes=TF_MIN.get(v_tf, 240))
    tf_min = int(round((df.index[1] - df.index[0]).total_seconds() / 60)) if len(df) > 1 else 5
    pos = cierre.searchsorted(df.index + pd.Timedelta(minutes=tf_min), side="right") - 1
    ok = pos >= 0
    pos = np.clip(pos, 0, None)
    col = lambda x: np.where(ok, np.asarray(x)[pos], 0)
    return pd.DataFrame({"compra": col(compra), "venta": col(venta), "neutral": col(V.shape[1] - compra - venta),
                         "emas_compra": col(emas_c), "emas_venta": col(emas_v), "dir": col(d)}, index=df.index)


def pivotes(df):
    """Pivotes clasicos del dia anterior (PP, R1, R2, S1, S2), con el dia del broker (cierre 17:00 NY)."""
    d = mayor(df, "1D", {"high": "max", "low": "min", "close": "last"}).dropna()
    if len(d) < 2:
        return None
    H, L, C = (float(d[x].iloc[-2]) for x in ("high", "low", "close"))
    pp = (H + L + C) / 3
    return {"PP": pp, "R1": 2 * pp - L, "S1": 2 * pp - H, "R2": pp + (H - L), "S2": pp - (H - L)}


def analisis_vantage(df):
    v = vantage_series(df).iloc[-1]
    total = int(v["compra"] + v["venta"])
    return {"dir": int(v["dir"]), "compra": int(v["compra"]), "venta": int(v["venta"]), "neutral": int(v["neutral"]),
            "emas_compra": int(v["emas_compra"]), "emas_venta": int(v["emas_venta"]),
            "bajista": 100 * v["venta"] / total if total else 50.0, "pivotes": pivotes(df)}


def linea_vantage(va):
    txt = {1: "COMPRAR", -1: "VENDER", 0: "NEUTRAL"}[va["dir"]]
    p = va.get("pivotes")
    piv = f" · PP {fmt(p['PP'])} · R1 {fmt(p['R1'])} · S1 {fmt(p['S1'])}" if p else ""
    return (f"🧭 Estilo Vantage 4H: {txt} (vender {va['venta']} · neutral {va['neutral']} · comprar {va['compra']}) · "
            f"EMAs {va['emas_venta']}/4 venden{piv}")


# ----------------------------------------------------------------- 🔄 PIVOTES DE GIRO
def casos_giro(df, d):
    """(i_giro, t_confirmacion, entrada, sl, extremo, nivel_roto) de cada giro confirmado. d=1 piso (compra),
    d=-1 techo (venta, se calcula en espejo)."""
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    sg = 1 if d > 0 else -1
    if d < 0:
        h, l, c = -l, -h, -c
    a = atr(df).to_numpy()
    n, V, K = len(c), CONFIG["giro_ventana"], CONFIG["giro_k"]
    out = []
    for j in range(V, n - K):
        if l[j] != l[j - V:j + 1].min() or l[j] != l[j - K:j + K + 1].min():
            continue
        lh = h[j - CONFIG["giro_prev"]:j].max()
        for t in range(j + 1, min(j + CONFIG["giro_conf"] + 1, n)):
            if l[t] < l[j]:
                break
            if c[t] > lh:                                   # PRIMER cierre sobre el nivel (cambio de estructura)
                if t >= j + K:                              # el piso/techo ya estaba confirmado: entrada valida
                    out.append((j, t, c[t] * sg, (l[j] - 0.1 * a[t]) * sg, l[j] * sg, lh * sg))
                break
    return out


def medicion_giro(df, casos, d, rr, coste, hasta):
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    nv = CONFIG["giro_velas"]
    rs, l1, l2, l3, mfe = [], [], [], [], []
    for j, t, e, sl, *_ in casos:
        if t + nv >= hasta:
            continue
        r = abs(e - sl)
        if r <= 0:
            continue
        H, L = h[t + 1:t + 1 + nv], l[t + 1:t + 1 + nv]
        fav = np.maximum.accumulate((H - e) if d > 0 else (e - L)) / r
        adv = np.maximum.accumulate((e - L) if d > 0 else (H - e)) / r
        t_sl = int(np.argmax(adv >= 1)) if (adv >= 1).any() else 10 ** 6
        t_tp = int(np.argmax(fav >= rr)) if (fav >= rr).any() else 10 ** 6
        R = -1.0 if (t_sl < nv and t_sl <= t_tp) else float(rr) if t_tp < nv else (c[t + nv] - e) * d / r
        rs.append(R - coste / r)
        l1.append((fav >= 1).any())
        l2.append((fav >= 2).any())
        l3.append((fav >= 3).any())
        mfe.append(fav.max())
    n = len(rs)
    return {"n": n, "ev": float(np.mean(rs)) if n else 0.0, "gana": 100 * np.mean(np.array(rs) > 0) if n else 0.0,
            "r1": 100 * np.mean(l1) if n else 0.0, "r2": 100 * np.mean(l2) if n else 0.0,
            "r3": 100 * np.mean(l3) if n else 0.0, "mfe": float(np.median(mfe)) if n else 0.0}


def momentum_dir(df, dias=30):
    """+1 si el ultimo dia cerrado esta mas arriba que hace `dias` dias, -1 si mas abajo, 0 sin datos."""
    d1 = df["close"].resample("1D").last().dropna()
    d1 = d1[d1.index < df.index[-1].floor("1D")]
    if len(d1) <= dias:
        return 0
    return int(np.sign(d1.iloc[-1] - d1.iloc[-1 - dias]))


def senal_giro(nombre, tf, df):
    cfg = CONFIG.get("giros", {})
    if not cfg.get("activo") or tf not in cfg.get("tfs", []) or df is None or len(df) < 150:
        return None, "sin giros activos aquí"
    i = len(df) - 1
    d = momentum_dir(df, cfg["momentum"])
    if d == 0:
        return None, "sin tendencia de fondo (30 días) clara"
    rr = cfg["rr"]
    probada = d < 0 or nombre in cfg["compras_probadas"]
    estudio = cfg["estudio_venta"] if d < 0 else cfg["estudio_compra"] if probada else cfg["estudio_prueba"]
    for _ in (0,):
        casos = casos_giro(df, d)
        ult = [x for x in casos if x[1] == i]
        if not ult:
            return None, f"sin giro confirmado a favor de la tendencia de 30 días ({'sube' if d > 0 else 'baja'})"
        j, t, e, sl, extremo, roto = ult[-1]
        riesgo = abs(e - sl)
        if riesgo <= 0:
            continue
        reglas_m = CONFIG.get("reglas_mercado", {}).get(nombre, {})
        if reglas_m.get("spread_x") and riesgo < reglas_m["spread_x"] * MERCADOS[nombre]["spread"]:
            return None, "SL chico frente al spread"
        med = medicion_giro(df, casos, d, rr, MERCADOS[nombre]["spread"], i)
        if med["n"] >= 15 and med["ev"] <= 0:
            return None, f"giro sin ventaja en su propia medición ({med['ev']:+.2f} R por operación)"
        if int(vantage_series(df)["dir"].iloc[-1]) == -d:
            return None, "giro contra el voto Vantage 4H"
        return {"activo": nombre, "tipo": MERCADOS[nombre]["tipo"], "tf": tf, "estrategia": f"giro_{tf}", "dir": d,
                "bias": d, "entrada": e, "sl": sl, "riesgo": riesgo, "tp": e + d * rr * riesgo, "rr": float(rr),
                "tp1": e + d * riesgo, "tp3": e + d * 3 * riesgo, "extremo": extremo, "roto": roto,
                "t_giro": df.index[j], "estudio": estudio, "med": med, "vela": df.index[i], "prueba": not probada,
                "id": f"giro|{tf}|{nombre}|{df.index[i]}"}, ""
    return None, "sin giro confirmado en la última vela"


def texto_giro(s):
    compra = s["dir"] > 0
    hora = pd.Timestamp(s["vela"]).tz_convert(NY) + pd.Timedelta(minutes=TF_MIN[s["tf"]])
    hg = pd.Timestamp(s["t_giro"]).tz_convert(NY)
    m = s["med"]
    lineas = [
        f"🟡 🔄 {'🟢 COMPRA' if compra else '🔴 VENTA'} {s['activo']} · GIRO CONFIRMADO {NOMBRE_TF[s['tf']]}"
        + (" · 🧪 EN PRUEBA" if s.get("prueba") else ""),
        f"📈 Tendencia de fondo (30 días): {'SUBIENDO → solo compras' if compra else 'BAJANDO → solo ventas'}",
        (f"⛰ Piso en {fmt(s['extremo'])} ({hg:%H:%M} NY) · rompió el último máximo de la bajada {fmt(s['roto'])}"
         if compra else
         f"🏔 Techo en {fmt(s['extremo'])} ({hg:%H:%M} NY) · rompió el último mínimo de la subida {fmt(s['roto'])}")
        + " → cambio de estructura",
        f"🎯 Entrada: {fmt(s['entrada'])} ({hora:%H:%M} NY)",
        f"✅ TP {s['rr']:g}R: {fmt(s['tp'])} · (1R {fmt(s['tp1'])} · 3R {fmt(s['tp3'])})",
        f"🛑 SL ({'bajo el piso' if compra else 'sobre el techo'}): {fmt(s['sl'])} · {fmt(s['riesgo'])}"]
    if m["n"]:
        lineas.append(f"📏 Medición {NOMBRE_TF[s['tf']]} ({m['n']} giros): llegó a 1R el {m['r1']:.0f}% · 2R el "
                      f"{m['r2']:.0f}% · 3R el {m['r3']:.0f}% · recorrido típico {m['mfe']:.1f}R · "
                      f"{m['ev']:+.2f} R por operación {'✓' if m['ev'] > 0 else '⚠'}")
    if s.get("vantage"):
        lineas.append(linea_vantage(s["vantage"]))
    v = CONFIG["valor_001"].get(s["activo"])
    if v:
        sp = MERCADOS[s["activo"]]["spread"]
        sl_usd, tp_usd = (s["riesgo"] + sp) * v, max(abs(s["tp"] - s["entrada"]) - sp, 0) * v
        lineas.append(f"💵 Con 0,01 lotes: SL ${sl_usd:.2f} · TP ${tp_usd:.2f} · "
                      + (f"✅ cabe en ${CONFIG['riesgo_usd']:g}" if sl_usd <= CONFIG["riesgo_usd"] else
                         f"⛔ no cabe en ${CONFIG['riesgo_usd']:g}"))
    lineas.append(f"📊 Estudio: {s['estudio']}")
    return "\n".join(lineas)


# ----------------------------------------------------------------- 📍 PIVOTES POR TEMPORALIDAD
NOMBRE_PIVOTE = {"1h": "H1", "4h": "H4", "1D": "diario", "1W": "semanal"}


def pivotes_series(df, tf):
    """Pivotes clasicos (PP, R1, R2, S1, S2) de la vela MAYOR anterior ya cerrada, para cada vela."""
    htf = CONFIG["pivote_tf"].get(tf, "1D")
    g = mayor(df, htf, {"high": "max", "low": "min", "close": "last"}).dropna()
    prev = g.shift(1)
    pos = g.index.searchsorted(df.index, side="right") - 1
    ok = pos >= 0
    pos = np.clip(pos, 0, None)
    H, L, C = (np.where(ok, prev[x].to_numpy()[pos], np.nan) for x in ("high", "low", "close"))
    pp = (H + L + C) / 3
    return {"PP": pp, "R1": 2 * pp - L, "S1": 2 * pp - H, "R2": pp + (H - L), "S2": pp - (H - L), "htf": htf}


def _plan_pivote(h, l, c, a, P, i, d):
    """SL detras de la mecha que rechazo el PP (+ margen, minimo 0,3 ATR). TP en S1 / R1, o S2 / R2 si el primero
    no da el R:R minimo."""
    e, m = c[i], CONFIG["rm_margen_sl"] * a[i]
    if d < 0:
        sl = max(h[i], P["PP"][i]) + m
        sl = max(sl, e + 0.3 * a[i])
        riesgo = sl - e
        tp = P["S1"][i] if P["S1"][i] < e and (e - P["S1"][i]) >= CONFIG["pv_min_rr"] * riesgo else P["S2"][i]
    else:
        sl = min(l[i], P["PP"][i]) - m
        sl = min(sl, e - 0.3 * a[i])
        riesgo = e - sl
        tp = P["R1"][i] if P["R1"][i] > e and (P["R1"][i] - e) >= CONFIG["pv_min_rr"] * riesgo else P["R2"][i]
    return e, tp, sl


def senales_pivote(df, tf, vdir=None):
    """+1 / -1 por vela: rechazo del PP a favor del voto Vantage 4H."""
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    P = pivotes_series(df, tf)
    if vdir is None:
        vdir = vantage_series(df)["dir"].to_numpy()
    pp, pc = P["PP"], np.r_[np.nan, c[:-1]]
    with np.errstate(invalid="ignore"):
        venta = (vdir == -1) & (h >= pp) & (c < pp) & (c < o) & (pc < pp)
        compra = (vdir == 1) & (l <= pp) & (c > pp) & (c > o) & (pc > pp)
    return np.where(venta, -1, np.where(compra, 1, 0)), P


def historial_pivote(df, senal, P, d, coste, hasta):
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    a = atr(df).to_numpy()
    nv = CONFIG["rm_velas"]
    rs, gana, velas = [], 0, []
    lleg1, lleg2, fav, adv = [], [], [], []
    for i in np.nonzero(senal == d)[0]:
        if i + nv >= hasta or i < 15:
            continue
        # medicion del recorrido despues del rechazo (S1/S2 en ventas, R1/R2 en compras)
        hh, ll = h[i + 1:i + 1 + nv], l[i + 1:i + 1 + nv]
        n1, n2 = (P["S1"][i], P["S2"][i]) if d < 0 else (P["R1"][i], P["R2"][i])
        if np.isfinite(n1) and np.isfinite(n2):
            lleg1.append(bool((ll <= n1).any()) if d < 0 else bool((hh >= n1).any()))
            lleg2.append(bool((ll <= n2).any()) if d < 0 else bool((hh >= n2).any()))
            fav.append(max(0.0, (c[i] - ll.min()) if d < 0 else (hh.max() - c[i])))
            adv.append(max(0.0, (hh.max() - c[i]) if d < 0 else (c[i] - ll.min())))
        e, tp, sl = _plan_pivote(h, l, c, a, P, i, d)
        riesgo = abs(e - sl)
        if not np.isfinite(riesgo) or riesgo <= 0 or (tp - e) * d <= 0 or abs(tp - e) / riesgo < CONFIG["pv_min_rr"]:
            continue
        r = None
        for k in range(i + 1, i + 1 + nv):
            if (l[k] <= sl) if d > 0 else (h[k] >= sl):
                r = -1.0
                break
            if (h[k] >= tp) if d > 0 else (l[k] <= tp):
                r, gana = abs(tp - e) / riesgo, gana + 1
                velas.append(k - i)
                break
        if r is None:
            r = (c[i + nv] - e) * d / riesgo
        rs.append(r - coste / riesgo)
    n = len(rs)
    m = len(lleg1)
    return {"n": n, "llega": 100 * gana / n if n else 0.0, "ev": float(np.mean(rs)) if n else 0.0,
            "velas": float(np.median(velas)) if velas else None, "n_med": m,
            "nivel1": 100 * np.mean(lleg1) if m else 0.0, "nivel2": 100 * np.mean(lleg2) if m else 0.0,
            "recorrido": float(np.median(fav)) if m else 0.0, "contra80": float(np.percentile(adv, 80)) if m else 0.0}


def senal_pivote(nombre, tf, df):
    if not CONFIG.get("pivote") or df is None or len(df) < 120:
        return None, "sin datos"
    reglas = CONFIG.get("reglas_mercado", {}).get(nombre, {})
    tfs_ok = reglas.get("pivote_tfs", reglas.get("rango_tfs"))
    if tfs_ok and tf not in tfs_ok:
        return None, f"pivote de {nombre} solo en {', '.join(tfs_ok)}"
    senal, P = senales_pivote(df, tf)
    i = len(df) - 1
    d = int(senal[i])
    if d == 0:
        return None, "sin rechazo del pivote a favor de la tendencia"
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    a = atr(df).to_numpy()
    e, tp, sl = _plan_pivote(h, l, c, a, P, i, d)
    riesgo = abs(e - sl)
    if not np.isfinite(riesgo) or riesgo <= 0 or (tp - e) * d <= 0 or abs(tp - e) / riesgo < CONFIG["pv_min_rr"]:
        return None, "pivote con R:R bajo"
    if reglas.get("spread_x") and riesgo < reglas["spread_x"] * MERCADOS[nombre]["spread"]:
        return None, "SL chico frente al spread"
    hist = historial_pivote(df, senal, P, d, MERCADOS[nombre]["spread"], i)
    if hist["n"] >= 15 and hist["ev"] <= 0:
        return None, f"sin ventaja en su propio historial ({hist['ev']:+.2f} R por operación)"
    niveles = {k: float(P[k][i]) for k in ("R2", "R1", "PP", "S1", "S2")}
    return {"activo": nombre, "tipo": MERCADOS[nombre]["tipo"], "tf": tf, "estrategia": f"pivote_{tf}", "dir": d,
            "bias": d, "entrada": e, "tp": tp, "sl": sl, "riesgo": riesgo, "rr": abs(tp - e) / riesgo,
            "niveles": niveles, "htf": P["htf"], "hist": hist, "vela": df.index[i],
            "id": f"pivote|{tf}|{nombre}|{df.index[i]}"}, ""


def linea_pivotes(niveles, htf, d=0):
    zona = (f" → zona de VENTA {fmt(niveles['PP'])}–{fmt(niveles['R1'])}" if d < 0 else
            f" → zona de COMPRA {fmt(niveles['S1'])}–{fmt(niveles['PP'])}" if d > 0 else "")
    return (f"📍 Pivotes {NOMBRE_PIVOTE.get(htf, htf)}: R2 {fmt(niveles['R2'])} · R1 {fmt(niveles['R1'])} · "
            f"PP {fmt(niveles['PP'])} · S1 {fmt(niveles['S1'])} · S2 {fmt(niveles['S2'])}{zona}")


def texto_pivote(s):
    compra = s["dir"] > 0
    hora = pd.Timestamp(s["vela"]).tz_convert(NY) + pd.Timedelta(minutes=TF_MIN[s["tf"]])
    nv = s["niveles"]
    lineas = [
        f"🟡 📍 {'🟢 COMPRA' if compra else '🔴 VENTA'} {s['activo']} · {'COMPRA' if compra else 'VENTA'} EN PIVOTE "
        f"{NOMBRE_TF[s['tf']]}",
        linea_pivotes(nv, s["htf"], s["dir"]),
        (f"🔁 Retrocedió hasta el PP {fmt(nv['PP'])} y cerró encima con vela verde · tendencia 4H COMPRAR" if compra else
         f"🔁 Rebotó hasta el PP {fmt(nv['PP'])} y cerró debajo con vela roja · tendencia 4H VENDER"),
        f"🎯 Entrada: {fmt(s['entrada'])} ({hora:%H:%M} NY)",
        f"✅ TP ({'R1' if compra and abs(s['tp'] - nv['R1']) < 1e-9 else 'R2' if compra else 'S1' if abs(s['tp'] - nv['S1']) < 1e-9 else 'S2'}): "
        f"{fmt(s['tp'])} · {fmt(abs(s['tp'] - s['entrada']))}",
        f"🛑 SL ({'bajo' if compra else 'sobre'} la mecha del rechazo): {fmt(s['sl'])} · {fmt(s['riesgo'])} · "
        f"R:R 1:{s['rr']:.1f}"]
    if s.get("vantage"):
        lineas.append(linea_vantage(s["vantage"]) + " ✅ a favor")
    v = CONFIG["valor_001"].get(s["activo"])
    if v:
        sp = MERCADOS[s["activo"]]["spread"]
        sl_usd, tp_usd = (s["riesgo"] + sp) * v, max(abs(s["tp"] - s["entrada"]) - sp, 0) * v
        lineas.append(f"💵 Con 0,01 lotes: SL ${sl_usd:.2f} · TP ${tp_usd:.2f} · "
                      + (f"✅ cabe en ${CONFIG['riesgo_usd']:g}" if sl_usd <= CONFIG["riesgo_usd"] else
                         f"⛔ no cabe en ${CONFIG['riesgo_usd']:g}"))
    hst = s["hist"]
    if hst.get("n_med"):
        n1, n2 = ("R1", "R2") if compra else ("S1", "S2")
        lineas.append(f"📏 Medición {NOMBRE_TF[s['tf']]} ({hst['n_med']} rechazos del PP a favor de la tendencia): "
                      f"llegó a {n1} el {hst['nivel1']:.0f}% · a {n2} el {hst['nivel2']:.0f}% · "
                      f"{'subida' if compra else 'caída'} típica {fmt(hst['recorrido'])} · en contra (80%) "
                      f"{fmt(hst['contra80'])}")
    if hst["n"]:
        lineas.append(f"📊 Historial ({hst['n']} casos): llegó al TP antes que al SL el {hst['llega']:.0f}%"
                      + (f" · tardó ~{hst['velas']:.0f} velas" if hst.get("velas") else "")
                      + f" · {hst['ev']:+.2f} R por operación {'✓' if hst['ev'] > 0 else '⚠'}")
    return "\n".join(lineas)


def analizar_todas(nombre, tf=None, cargar=historial, ahora=None):
    meta = MERCADOS[nombre]
    if not mercado_abierto(meta["tipo"], ahora):
        return [], {t: "mercado cerrado" for t in CONFIG["temporalidades"]}
    senales, motivos = [], {}
    for t in CONFIG["temporalidades"]:
        try:
            df = solo_cerradas(cargar(nombre, t), t, ahora)
            s, motivo = senal_dorada(nombre, t, df) if CONFIG["madre_pct"] else (None, "apagada")
            e, motivo_e = senal_envolvente(nombre, t, df)
            j, motivo_j = senal_japonesa(nombre, t, df)
            r, motivo_r = senal_rango_madre(nombre, t, df)
            pv, motivo_p = senal_pivote(nombre, t, df)
            gi, motivo_g = senal_giro(nombre, t, df)
            if r is not None and CONFIG.get("pivote"):
                Pr = pivotes_series(df, t)
                r["pivotes"] = {k: float(Pr[k][-1]) for k in ("R2", "R1", "PP", "S1", "S2")}
                r["pivote_htf"] = Pr["htf"]
        except Exception as ex:
            s, motivo, e, motivo_e, j, motivo_j, r, motivo_r = None, f"error: {ex}", None, "", None, "", None, ""
            pv, motivo_p, gi, motivo_g = None, "", None, ""
        motivos[NOMBRE_TF[t]] = motivo
        motivos[f"⚡{NOMBRE_TF[t]}"] = motivo_e
        motivos[f"🎌{NOMBRE_TF[t]}"] = motivo_j
        motivos[f"📦{NOMBRE_TF[t]}"] = motivo_r
        motivos[f"📍{NOMBRE_TF[t]}"] = motivo_p
        motivos[f"🔄{NOMBRE_TF[t]}"] = motivo_g
        if CONFIG["filtro_vantage"] and any((s, e, j, r, pv, gi)):
            try:
                va = analisis_vantage(df)
            except Exception:
                va = None
            for x in (s, e, j, r, pv, gi):
                if x and va:
                    x["vantage"] = va
        for x in (s, e, j, r, pv, gi):
            if x and x.get("estrategia", "").startswith("giro"):
                senales.append(x)                       # el giro usa sus propias reglas del estudio
                continue
            if x and CONFIG["filtro_vantage"] and x.get("vantage") and x["vantage"]["dir"] != x["dir"]:
                motivos[f"filtro {x['estrategia']}"] = (
                    f"contra el análisis estilo Vantage 4H ({ {1: 'comprar', -1: 'vender', 0: 'neutral'}[x['vantage']['dir']] })")
                continue
            if x:
                ok, por = pasa_filtro(x)
                if ok:
                    senales.append(x)
                else:
                    motivos[f"filtro {x['estrategia']}"] = por
    return senales, motivos


# ----------------------------------------------------------------- MENSAJE
def imagen_alerta(s, df):
    return None


def texto_alerta(s):
    if s.get("estrategia", "").startswith("envolvente"):
        return texto_envolvente(s)
    if s.get("estrategia", "").startswith("japonesa"):
        return texto_japonesa(s)
    if s.get("estrategia", "").startswith("rango_madre"):
        return texto_rango_madre(s)
    if s.get("estrategia", "").startswith("pivote"):
        return texto_pivote(s)
    if s.get("estrategia", "").startswith("giro"):
        return texto_giro(s)
    compra = s["dir"] > 0
    hora = pd.Timestamp(s["vela"]).tz_convert(NY) + pd.Timedelta(minutes=TF_MIN[s["tf"]])
    nv, flecha = CONFIG["velas_adelante"], "▲" if compra else "▼"
    fuerte = s["pct"] >= CONFIG["objetivo_min"]
    lineas = [
        f"🟡 {'🟢 COMPRA' if compra else '🔴 VENTA'} {s['activo']} · DORADA {NOMBRE_TF[s['tf']]} · "
        f"{flecha}{s['pct']:.0f}%{' ★' if s.get('patron') else ''}",
        f"🕯 Dentro {s['dentro']:.0f}% · Ocupa {s['ocupa']:.0f}% · {LADO_TXT[s['lado']]} · {s['casos']} casos "
        f"({s['fuente']})",
        f"🎯 Entrada: {fmt(s['entrada'])} ({hora:%H:%M} NY)",
        (f"🎯 OBJETIVO: {fmt(s['tp'])} · lo alcanzó el {CONFIG['alcance_tp']}% de los casos en {nv} velas" if fuerte else
         f"✅ TP: {fmt(s['tp'])} · el {CONFIG['alcance_tp']}% de los casos llegó en {nv} velas"),
        f"🛑 SL: {fmt(s['sl'])} · solo el {100 - CONFIG['alcance_sl']}% fue más allá · R:R 1:{s['rr']:.1f}",
        (f"✓ GANA en el historial: {s['ev']:+.2f} R por operación · acierta {s['acierto']:.0f}%" if s["ev"] > 0 else
         f"⚠ NO OPERAR: en el historial pierde {s['ev']:.2f} R por operación · acierta {s['acierto']:.0f}%"),
    ]
    if s.get("patron"):
        lineas.append(f"★ Patrón: {s['patron']} (prueba reciente {s['patron_prueba']:.0f}%)")
    if s.get("conflicto"):
        lineas.append(s["conflicto"])
    if s.get("noticia"):
        lineas.append(f"⚡ NOTICIA: mejor NO operar ahora ({s['noticia']})")
    lineas.append(f"📊 {s['tendencia']} (ADX {s['adx']:.0f}) · volatilidad {s['vola']} ({s['vol_r']:.1f}× lo normal)")
    return "\n".join(lineas)


# ----------------------------------------------------------------- MEMORIA (anti-repeticion)
class Estado:
    def __init__(self, ruta="estado.json"):
        self.ruta, self.d = ruta, {"ids": [], "enviadas": {}}
        try:
            with open(ruta, encoding="utf-8") as f:
                self.d.update(json.load(f))
        except Exception:
            pass

    def guardar(self):
        self.d["ids"] = self.d["ids"][-500:]
        tmp = self.ruta + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.d, f, ensure_ascii=False)
        os.replace(tmp, self.ruta)

    def es_nueva(self, s):
        k = f"{s.get('estrategia', 'cruce')}|{s['activo']}|{s['tf']}|{s['dir']}"
        return s["id"] not in self.d["ids"] and time.time() - self.d["enviadas"].get(k, 0) >= CONFIG["pausa_min"] * 60

    def marcar(self, s):
        self.d["ids"].append(s["id"])
        self.d["enviadas"][f"{s.get('estrategia', 'cruce')}|{s['activo']}|{s['tf']}|{s['dir']}"] = time.time()


def escanear(estado, cargar=obtener, ahora=None, enviar=True, verbose=True):
    """Una pasada por todos los mercados y temporalidades. Devuelve el numero de alertas enviadas."""
    nuevas = 0
    for nombre in MERCADOS:
        for tf in CONFIG["tfs"]:
            try:
                senales, motivos = analizar_todas(nombre, tf, cargar, ahora)
            except Exception as e:
                senales, motivos = [], {"error": str(e)}
            if verbose:
                lista = [f"🚨 {s['estrategia']} {s['dir']}" for s in senales] or [f"{k}: {v}" for k, v in motivos.items()]
                print(f"  {nombre:<14} {tf:<4} " + " · ".join(lista), flush=True)
            for s in senales:
                nuevas += _enviar_senal(s, estado, cargar, ahora, enviar)
    estado.guardar()
    return nuevas


def _enviar_senal(s, estado, cargar, ahora, enviar):
    """Envia una senal nueva (texto + imagen). Devuelve 1 si salio, 0 si no."""
    nombre, tf = s["activo"], s["tf"]
    if not estado.es_nueva(s):
        return 0
    txt, png = texto_alerta(s), None
    if CONFIG["imagen"]:
        try:
            png = imagen_alerta(s, solo_cerradas(cargar(nombre, tf), tf, ahora))
        except Exception as e:
            print(f"  ! imagen {nombre}: {e}", flush=True)
    ok, msg = enviar_telegram(txt, png) if enviar else (True, "sin envio")
    if ok:
        estado.marcar(s)
        return 1
    print(f"  ! Alerta NO enviada {nombre} {tf}: {msg}", flush=True)
    return 0



# ----------------------------------------------------------------- BUCLE
def hay_version_nueva(cada_min=10, _ult={"t": 0.0}):
    sha, repo, rama = os.environ.get("GITHUB_SHA"), os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_REF_NAME")
    if not (sha and repo and rama) or time.time() - _ult["t"] < cada_min * 60:
        return False
    _ult["t"] = time.time()
    try:
        r = requests.get(f"https://api.github.com/repos/{repo}/commits/{rama}",
                         headers={"Accept": "application/vnd.github.sha",
                                  **({"Authorization": f"Bearer {os.environ['GH_TOKEN']}"}
                                     if os.environ.get("GH_TOKEN") else {})}, timeout=10)
        return r.ok and len(r.text.strip()) == 40 and r.text.strip() != sha
    except Exception:
        return False


# ----------------------------------------------------------------- ₿ BTC TENDENCIA (Williams, Donchian, Tortugas)
SISTEMAS_4H = {"donchian": {"nombre": "DONCHIAN 20/10 4H + EMA 200 + VANTAGE", "entrar": 20, "salir": 10,
                            "estudio": "+$179 en 1 año · 43 ops · gana 33% · caída máx $183"},
               "tortugas": {"nombre": "TORTUGAS 55/20 4H + EMA 200 + VANTAGE", "entrar": 55, "salir": 20,
                            "estudio": "+$220 en 1 año · 21 ops · gana 33% · caída máx $156"}}
ESTUDIO_WILLIAMS = "+$139 en 1 año · 93 ops · gana 49% · caída máx $90"


def velas_4h(h1):
    h4 = h1.resample("4h", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return h4[h4.index + pd.Timedelta(hours=4) <= h1.index[-1] + pd.Timedelta(hours=1)]     # solo cerradas


def donchian_estado(h4, n_in, n_out):
    """Senal de la ULTIMA vela 4H cerrada: entrada (+1/-1 si rompe el canal de n_in a favor de la EMA 200),
    y niveles de salida (canal de n_out)."""
    h, l, c = h4["high"], h4["low"], h4["close"]
    i = len(h4) - 1
    hi, lo = h.iloc[i - n_in:i].max(), l.iloc[i - n_in:i].min()
    e200 = float(ema(c, 200).iloc[i])
    entra = 1 if c.iloc[i] > hi and c.iloc[i] > e200 else -1 if c.iloc[i] < lo and c.iloc[i] < e200 else 0
    return {"entra": entra, "precio": float(c.iloc[i]), "nivel": float(hi if entra > 0 else lo),
            "sal_largo": float(l.iloc[i - n_out:i].min()), "sal_corto": float(h.iloc[i - n_out:i].max()),
            "vela": str(h4.index[i])}


def williams_hoy(h1, k):
    """Larry Williams: hoy, ¿el precio supero la apertura + k x rango de ayer (a favor de la EMA 50 diaria)?"""
    d = h1.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    if len(d) < 52:
        return None
    hoy = h1.index[-1].floor("1D")
    prev = d[d.index < hoy]
    rango = prev["high"].iloc[-1] - prev["low"].iloc[-1]
    tend = 1 if prev["close"].iloc[-1] > ema(prev["close"], 50).iloc[-1] else -1
    velas = h1[h1.index >= hoy]
    if velas.empty:
        return None
    ap = float(velas["open"].iloc[0])
    gatillo = ap + tend * k * rango
    toca = velas["high"] >= gatillo if tend > 0 else velas["low"] <= gatillo
    return {"dia": str(hoy.date()), "dir": tend, "gatillo": float(gatillo), "apertura": ap, "rango": float(rango),
            "disparo": bool(toca.any()), "hora": str(velas.index[toca.to_numpy().argmax()]) if toca.any() else None}


def _usd(px):
    return px * CONFIG["valor_001"].get("BTC/USD", 0.01)


def tendencia_btc(estado, cargar=historial, ahora=None, enviar=True):
    """Revisa los 3 sistemas de tendencia de BTC: avisa ENTRADAS y SALIDAS (guarda la posicion en el estado)."""
    if not CONFIG.get("btc_tendencia") or "BTC/USD" not in MERCADOS:
        return 0
    h1 = solo_cerradas(cargar("BTC/USD", "1h"), "1h", ahora)
    if h1 is None or len(h1) < 24 * 60:
        return 0
    st = estado.d.setdefault("btc_tendencia", {})
    mandar = (lambda txt: enviar_telegram(txt)[0]) if enviar else (lambda txt: True)
    n = 0
    h4 = velas_4h(h1)
    vser = vantage_series(h1)["dir"] if CONFIG.get("filtro_vantage") else None          # voto 4H estilo Vantage
    va_ok = lambda d, ts=None: vser is None or int(vser.loc[ts] if ts is not None else vser.iloc[-1]) == d
    try:
        va_txt = "\n" + linea_vantage(analisis_vantage(h1)) + " ✅ a favor" if vser is not None else ""
    except Exception:
        va_txt = ""
    for clave, cfg in SISTEMAS_4H.items():
        s = donchian_estado(h4, cfg["entrar"], cfg["salir"])
        pos = st.get(clave)
        if st.get(f"{clave}_vela") == s["vela"]:
            continue
        st[f"{clave}_vela"] = s["vela"]
        if pos:
            sale = s["precio"] < s["sal_largo"] if pos["dir"] > 0 else s["precio"] > s["sal_corto"]
            if sale:
                g = (s["precio"] - pos["entrada"]) * pos["dir"] - MERCADOS["BTC/USD"]["spread"]
                if mandar(f"🟡 🐢 {cfg['nombre']}: CERRAR la {'COMPRA' if pos['dir'] > 0 else 'VENTA'} de BTC/USD "
                          f"(entrada {fmt(pos['entrada'])}) → salida {fmt(s['precio'])} · con 0,01 lotes "
                          f"{_usd(g):+.2f}$\nYa puede llegar la siguiente señal de este sistema."):
                    st[clave] = None
                    n += 1
            continue
        if s["entra"] and va_ok(s["entra"]):
            d = s["entra"]
            salida = s["sal_largo"] if d > 0 else s["sal_corto"]
            txt = (f"🟡 🐢 {'🟢 COMPRA' if d > 0 else '🔴 VENTA'} BTC/USD · {cfg['nombre']}\n"
                   f"📈 Cerró {'sobre el máximo' if d > 0 else 'bajo el mínimo'} de {cfg['entrar']} velas de 4H "
                   f"({fmt(s['nivel'])}) y {'sobre' if d > 0 else 'bajo'} la EMA 200\n"
                   f"🎯 Entrada: {fmt(s['precio'])}\n"
                   f"🚪 Salida: cuando una vela 4H cierre {'bajo el mínimo' if d > 0 else 'sobre el máximo'} de "
                   f"{cfg['salir']} velas (hoy {fmt(salida)}) · te aviso\n"
                   f"💵 Con 0,01 lotes: hasta la salida de hoy ${_usd(abs(s['precio'] - salida)):.2f}\n"
                   f"📊 Estudio: {cfg['estudio']} · ⚠ SL ancho: pensado para bank de $300 o más{va_txt}")
            if mandar(txt):
                st[clave] = {"dir": d, "entrada": s["precio"], "t": s["vela"]}
                n += 1
    w = williams_hoy(h1, CONFIG["williams_k"])
    wp = st.get("williams")
    if wp and w and wp["dia"] != w["dia"]:
        g = (w["apertura"] - wp["entrada"]) * wp["dir"] - MERCADOS["BTC/USD"]["spread"]
        if mandar(f"🟡 ⚡ LARRY WILLIAMS: CERRAR la {'COMPRA' if wp['dir'] > 0 else 'VENTA'} de BTC/USD "
                  f"(entrada {fmt(wp['entrada'])}) en la apertura de hoy {fmt(w['apertura'])} · con 0,01 lotes "
                  f"{_usd(g):+.2f}$"):
            st["williams"] = None
            n += 1
    elif w and w["disparo"] and not wp and st.get("williams_dia") != w["dia"] and \
            va_ok(w["dir"], pd.Timestamp(w["hora"])):
        d = w["dir"]
        txt = (f"🟡 ⚡ {'🟢 COMPRA' if d > 0 else '🔴 VENTA'} BTC/USD · LARRY WILLIAMS (ruptura de volatilidad)\n"
               f"📈 Superó apertura {fmt(w['apertura'])} {'+' if d > 0 else '−'} 0,7 × rango de ayer "
               f"({fmt(w['rango'])}) = {fmt(w['gatillo'])} · EMA 50 diaria a favor\n"
               f"🎯 Entrada: {fmt(w['gatillo'])}\n"
               f"🚪 Salida: en la apertura de mañana (00:00 UTC · 19:00 NY) · te aviso\n"
               f"📊 Estudio: {ESTUDIO_WILLIAMS} · ⚠ sin SL en el estudio: pensado para bank de $300 o más{va_txt}")
        if mandar(txt):
            st["williams"] = {"dir": d, "entrada": w["gatillo"], "dia": w["dia"]}
            st["williams_dia"] = w["dia"]
            n += 1
    return n


# ----------------------------------------------------------------- UNA OPERACION A LA VEZ + RESULTADO
def _resultado(op, df):
    """¿La operacion activa ya llego al TP, toco el SL o se acabo su tiempo? Devuelve (texto, R) o None."""
    vela = pd.Timestamp(op["vela"])
    desp = df[df.index > vela]
    if desp.empty:
        return None
    d, tp, sl, e = op["dir"], op["tp"], op["sl"], op["entrada"]
    riesgo = abs(e - sl) or 1e-9
    for _, v in desp.iterrows():
        if (v["low"] <= sl) if d > 0 else (v["high"] >= sl):
            return f"🛑 tocó el SL {fmt(sl)}", -1.0
        if (v["high"] >= tp) if d > 0 else (v["low"] <= tp):
            return f"✅ llegó al TP {fmt(tp)}", abs(tp - e) / riesgo
    if len(desp) >= CONFIG["rm_velas"]:
        px = float(desp["close"].iloc[CONFIG["rm_velas"] - 1])
        return f"⌛ {CONFIG['rm_velas']} velas sin llegar · cerrar en {fmt(px)}", (px - e) * d / riesgo
    return None


def escanear(estado, cargar=historial, ahora=None, enviar=True, verbose=True):
    """Como el escaneo general, pero con UNA operacion a la vez por mercado y temporalidad: mientras la anterior
    siga abierta no se manda otra; cuando termina se avisa como termino."""
    activas = estado.d.setdefault("activas", {})
    nuevas = 0
    for clave, op in list(activas.items()):
        try:
            df = solo_cerradas(cargar(op["activo"], op["tf"]), op["tf"], ahora)
            res = _resultado(op, df) if df is not None else None
        except Exception:
            res = None
        if res:
            txt, r = res
            msg = (f"🟡 {'🟢 COMPRA' if op['dir'] > 0 else '🔴 VENTA'} {op['activo']} {NOMBRE_TF[op['tf']]} "
                   f"(entrada {fmt(op['entrada'])}): {txt} · {r:+.1f} R\nYa puede llegar la siguiente señal.")
            if not enviar or enviar_telegram(msg)[0]:
                del activas[clave]
    for nombre in MERCADOS:
        for tf in CONFIG["tfs"]:
            try:
                senales, motivos = analizar_todas(nombre, tf, cargar, ahora)
            except Exception as e:
                senales, motivos = [], {"error": str(e)}
            if verbose:
                lista = [f"🚨 {s['estrategia']} {s['dir']}" for s in senales] or [f"{k}: {v}" for k, v in motivos.items()]
                print(f"  {nombre:<14} {tf:<4} " + " · ".join(lista), flush=True)
            for s in senales:
                clave = f"{s['activo']}|{s['tf']}"
                if clave in activas:
                    if verbose:
                        print(f"    (espera: ya hay una operación abierta en {clave})", flush=True)
                    continue
                if _enviar_senal(s, estado, cargar, ahora, enviar):
                    nuevas += 1
                    activas[clave] = {k: (str(v) if k == "vela" else v) for k, v in s.items()
                                      if k in ("activo", "tf", "dir", "entrada", "tp", "sl", "vela")}
    try:
        nuevas += tendencia_btc(estado, cargar, ahora, enviar)
    except Exception as e:
        print(f"  ! tendencia BTC: {e}", flush=True)
    estado.guardar()
    return nuevas


def mensaje_prueba():
    s = {"activo": "XAU/USD (Oro)", "tf": "15m", "dir": 1, "pct": 63.0, "casos": 142, "fuente": "misma tendencia",
         "entrada": 2650.40, "tp": 2658.90, "sl": 2645.10, "rr": 1.6, "ev": 0.12, "acierto": 52.0, "dentro": 100.0,
         "ocupa": 40.0, "lado": 0, "patron": None, "conflicto": "", "noticia": "", "tendencia": "TENDENCIA ▲",
         "vola": "NORMAL", "vol_r": 1.0, "adx": 26.0, "vela": pd.Timestamp.now("UTC").floor("15min")}
    return "🧪 MENSAJE DE PRUEBA (no operar) · así llegarán las señales\n" + texto_alerta(s)


def diagnostico(n_velas=24):
    """Sin enviar nada: datos que llegan y que dice el bot en las ultimas velas de cada mercado y temporalidad."""
    for nombre in MERCADOS:
        for tf in CONFIG["temporalidades"]:
            try:
                df = solo_cerradas(historial(nombre, tf), tf)
                if df is None or df.empty:
                    print(f"{nombre:<14} {tf:<4} SIN DATOS", flush=True)
                    continue
                va = analisis_vantage(df)
                pv = va.get("pivotes") or {}
                if tf == "1h" and pv:
                    print(f"{nombre:<14} PRECIO {fmt(df['close'].iloc[-1])} · pivotes del día (17:00 NY): "
                          f"R2 {fmt(pv['R2'])} · R1 {fmt(pv['R1'])} · PP {fmt(pv['PP'])} · S1 {fmt(pv['S1'])} · "
                          f"S2 {fmt(pv['S2'])} · momentum 30d {momentum_dir(df):+d}", flush=True)
                print(f"{nombre:<14} {tf:<4} {len(df)} velas · {df.index[0]:%m-%d %H:%M} -> {df.index[-1]:%m-%d %H:%M} UTC"
                      f" · voto 4H {va['dir']:+d} (vender {va['venta']} · comprar {va['compra']})", flush=True)
                sen_p, _ = senales_pivote(df, tf)
                print(f"    rechazos del PP a favor (ultimas {n_velas} velas): {int((sen_p[-n_velas:] != 0).sum())}", flush=True)
                for k in range(n_velas, 0, -1):
                    sub = df.iloc[:len(df) - k + 1]
                    partes = []
                    for tipo, fn in (("rango madre", senal_rango_madre), ("pivote", senal_pivote), ("giro", senal_giro),
                                     ("envolvente", senal_envolvente), ("japonesa", senal_japonesa)):
                        s, m = fn(nombre, tf, sub)
                        if not s and m.startswith(("pivote con", "SL chico", "sin ventaja", "giro contra", "giro sin",
                                                   "TP demasiado", "contra el momentum")):
                            partes.append(f"{tipo}: ⛔ {m}")
                        if s and tipo != "giro" and CONFIG["filtro_vantage"]:
                            vd = int(vantage_series(sub)["dir"].iloc[-1])
                            if vd != s["dir"]:
                                partes.append(f"{tipo}: {'COMPRA' if s['dir'] > 0 else 'VENTA'} ⛔ filtrada "
                                              f"(contra el voto Vantage 4H {vd:+d})")
                                continue
                        if s:
                            ok, por = pasa_filtro(s)
                            partes.append(f"{tipo}: {'COMPRA' if s['dir'] > 0 else 'VENTA'} "
                                          + ("✅ SE ENVÍA" if ok else f"⛔ filtrada ({por})"))
                    print(f"    {sub.index[-1]:%m-%d %H:%M} " + (" | ".join(partes) or "nada"), flush=True)
            except Exception as e:
                print(f"{nombre:<14} {tf:<4} ERROR {type(e).__name__}: {e}", flush=True)


def correr_bot(a):
    estado = Estado(a.estado)
    t0 = time.time()
    if a.ping:
        ok, msg = enviar_telegram(f"🟡 Ballena Dorada {VERSION} activa · {datetime.now(NY):%a %d/%m %H:%M} NY\n"
                                  f"CRT madre · % de cuerpo · TP inteligente · patrones ★ · 5M, 15M y 1H · 24/7\n"
                                  f"Mercados: {', '.join(MERCADOS)}")
        print(f"Ping: {msg}", flush=True)
    while True:
        print(f"\n[{datetime.now(NY):%Y-%m-%d %H:%M:%S} NY] Escaneando {len(MERCADOS)} mercados", flush=True)
        try:
            print(f"  -> {escanear(estado, historial)} alertas enviadas", flush=True)
        except Exception as e:
            print(f"  ! Error en el escaneo: {e}", flush=True)
        if a.una_vez:
            break
        seg = min(TF_MIN[t] for t in CONFIG["tfs"]) * 60
        if a.minutos and time.time() - t0 + seg > a.minutos * 60:
            print("Fin del bucle: me relanzo.", flush=True)
            break
        if a.minutos and hay_version_nueva():
            print("Versión nueva en GitHub: me relanzo con ella.", flush=True)
            break
        time.sleep(seg - (time.time() % seg) + 20)


def cli():
    ap = argparse.ArgumentParser(description="Ballena Dorada: CRT madre · % de cuerpo, alertas a Telegram 24/7")
    ap.add_argument("modo", nargs="?", default="bot", choices=["bot"])
    ap.add_argument("--una-vez", action="store_true")
    ap.add_argument("--ping", action="store_true")
    ap.add_argument("--minutos", type=float, default=0, help="bucle durante N minutos (GitHub Actions)")
    ap.add_argument("--estado", default="estado.json")
    ap.add_argument("--prueba", action="store_true", help="envia un mensaje de prueba a Telegram y termina")
    ap.add_argument("--avisar-estado", action="store_true", help="envia '✅ activo y analizando' a Telegram y termina")
    ap.add_argument("--diagnostico", action="store_true", help="analiza las ultimas velas sin enviar nada y lo explica")
    a = ap.parse_args()
    if a.avisar_estado:
        ok, msg = enviar_telegram(f"✅ ACTIVO Y ANALIZANDO · {VERSION}\n5M, 15M y 1H · 24/7 · escaneo cada 5 minutos\n"
                                  f"Mercados: {', '.join(MERCADOS)}\nTe aviso en cada vela madre con dirección.")
        print(f"Estado a Telegram: {'OK' if ok else msg}", flush=True)
        raise SystemExit(0 if ok else 1)
    if a.diagnostico:
        diagnostico()
        return
    if a.prueba:
        ok, msg = enviar_telegram(mensaje_prueba())
        print(f"Prueba de Telegram: {'OK' if ok else msg}", flush=True)
        raise SystemExit(0 if ok else 1)
    correr_bot(a)


if __name__ == "__main__":
    cli()
