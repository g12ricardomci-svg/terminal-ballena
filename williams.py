"""📉📈 Williams %R en 30m, a favor del 4H (pedido del usuario, 16-dic-2026).

Idea del usuario: "si el %R está en lo más alto y la tendencia es bajista, señal de venta; y al revés".
Entrar justo al TOCAR el extremo pierde (−0,08R a −0,25R por op, el precio aún empuja y barre el SL).
Lo que sí funcionó (velas reales + spread de Vantage, 5m/15m/30m/1h probados):
  🟡 aviso "prepárate"  → el %R(14) TOCA el extremo a favor del 4H (≥ −20 en bajista · ≤ −80 en alcista)
  ✅ entrada            → en las 12 velas siguientes el %R SALE del extremo Y hay vela de giro
                          (venta: vela roja que cierra bajo el mínimo de la anterior · compra: al revés)
  SL tras el extremo de las últimas 14 velas ∓ 0,1 ATR · TP 3R.
  30m: +0,29R por op (gana 34 %, mitades +0,17R / +0,46R). Gana en 9 de 12 mercados; USD/CAD, USD/CHF y
  USD/JPY pierden y quedan fuera. Solo 2 meses de datos de 30m: se mide en vivo, lote mínimo.
"""
import numpy as np
import pandas as pd

N, ARRIBA, ABAJO, VENTANA, TPR = 14, -20.0, -80.0, 12, 3.0
# 🕐 Filtro del %R en 4H (pedido 16-dic: "Añadir filtro 4H"). Compra solo si el %R(14) del 4H (última vela de 4H
# cerrada) está ≥ −30; venta solo si está ≤ −70. Examen ciego con velas reales + spread (9 mercados):
# 30m 37 %→49 % ganadoras (+0,45R→+0,92R) · 15m 29 %→38 % (+0,11R→+0,48R) · 1h 2 años 26 %→36 % (−0,02R→+0,41R).
# Para apagarlo: FILTRO_4H = False
FILTRO_4H, UMBRAL_4H = True, 30.0
# 📅 Filtro del %R DIARIO "no agotado" (pedido 16-dic: "integra los dos"). %R(10) del último día cerrado:
#   pasa  → compra con diario ≤ −12 · venta con diario ≥ −88   (nivel 12)
#   ⭐ FUERTE → compra con diario ≤ −20 · venta con diario ≥ −80 (nivel 20)
# Examen (encima del filtro 4H, velas reales + spread, 9 mercados, gana en las dos mitades):
#   nivel 12: 30m 61 % · 15m 47 % · 1h 43 % ganadoras · nivel 20: 30m 67 % · 15m 52 % · 1h 44 %.
# Para apagarlo: FILTRO_DIARIO = False
FILTRO_DIARIO, UMBRAL_DIARIO, UMBRAL_DIARIO_FUERTE, N_DIARIO = True, 12.0, 20.0, 10
# 5️⃣ Confirmación en 5m (pedido 16-dic: "Añadir EMA50 5m", idea del modelo de 3 temporalidades). Al cierre de la
# vela de entrada, la última vela de 5m cerrada debe estar del lado bueno de su EMA 50 (compra: cierre ≥ EMA50).
# 2 años de velas reales de 5m (KuCoin: BTC, ETH, oro PAXG), 30m con 4H + diario: +0,11R → +0,25R por op
# (29 % → 33 % ganadoras; +0,26R y +0,25R en cada año). Sin dato de 5m → no entra. Para apagarlo: FILTRO_EMA5 = False
FILTRO_EMA5, EMA5_N = True, 50
# 🔔 Aviso al CRUZAR el nivel (pedido 16-dic: "envíame la señal cuando pase −20 con tendencia bajista y pase −80 con
# tendencia alcista"): %R(14) 30m baja de −20 con tendencia bajista / sube de −80 con alcista. Usa los mismos filtros
# de 4H y diario que la entrada (para no llenar el chat). La entrada ✅ sigue esperando vela de giro + EMA50 5m.
AVISO_CRUCE = True
# 🎯 OPS = Opening Price Strength [AlgoNorth] reconstruido: aperturas de cada media hora del día de Nueva York, con
# puntaje = % de veces que el precio las respetó en los 60 días previos; se usan las 3 mejores del día. Si el extremo
# del retroceso está a ≤ 0,5 ATR de una, la entrada lleva "🧲 En nivel OPS". 2 años reales (KuCoin BTC/ETH/oro, 30m):
# +0,25R → +0,43R por op (37 % ganadoras, +0,43/+0,44R por año). Marca, no filtro. Para quitarla: MARCA_OPS = False
MARCA_OPS, OPS_DIST_ATR, OPS_DIAS = True, 0.5, 60
# 📏 AYUDA Bollinger apretado (pedido 16-dic: "indicadores que sirvieran como ayuda, no como filtro"). Se revisaron
# ~115 indicadores (clásicos, comunidad, familia Larry Williams, ATR) en 545 variantes con 2 años de velas reales
# (KuCoin BTC/ETH/oro). La que mejor marca las buenas entradas en las 6 pruebas (30m y 15m, cada año y la jefa hoy):
# ancho de Bollinger(20,2) ≤ 0,51 × su promedio de 100 velas (mercado comprimido). Jefa hoy 30m: con ayuda 43 %
# ganadoras (+0,64R) vs 30 % (+0,13R) sin ella · 15m: 37 % (+0,36R) vs 30 % (+0,08R). Marca, no filtro.
# Para quitarla: MARCA_BB = False
MARCA_BB, BB_UMBRAL = True, 0.51
# 📐 RECORRIDO al cruzar −20/−80 (pedido 16-dic: "cuando cruza −20 dime según el comportamiento anterior hasta dónde baja").
# Con los cruces del mismo tipo del historial (≈60 días de 30m) mide cuánto fue el precio a favor y en contra en las
# 24 h siguientes (en ATR) y lo pasa a precios de hoy. Validado con 2 años reales (KuCoin): cuando dice 7/5/3 de 10,
# llegó 68 % / 48 % / 29 %; y "en contra 5 de 10" se cumplió 50 %. Para quitarlo: RECORRIDO = False
RECORRIDO, REC_VELAS, REC_MIN = True, 48, 30
# Pedido 16-dic: "que tome los datos de siete días atrás". Validado 2 años: con 7 días (~19 cruces) llega al promedio
# 48 % de las veces (con 60 días 50 %). REC_DIAS = None vuelve a usar todo el historial cargado.
REC_DIAS, REC_MIN = 7, 8
# Pedido 16-dic: "suma los tres niveles (7, 5 y 3 de 10) y saca el promedio". Validado 2 años con 7 días: llega
# el 46 % de las veces (la mediana sola, 48 %). REC_PROMEDIO_3 = False vuelve a la mediana.
REC_PROMEDIO_3 = True
# Pedido 16-dic: "mídelo en distancia: cuánto % del precio baja desde que cruzó". True = cada cruce pasado se mide en
# % de su precio y se aplica al precio de ahora; el mensaje muestra el % y el precio. False = en ATR (como antes).
REC_EN_PCT = True
# 🎯 TP EN EL DOL (pedido 17-dic: "el DOL es mi punto a llegar"). Compra: el precio baja al mínimo (Williams en −80),
# gira y va a buscar la liquidez de arriba: el máximo MÁS LEJANO del gráfico de 30m (swing de 5 velas a cada lado) en las
# últimas 50 velas que nadie ha tocado todavía. Venta al revés. Si no hay DOL a ≥ 0,5R se usa 3R.
# 2 años reales (KuCoin): gana 44 % (vs 32 %) · +0,22R por op (vs +0,28R con 3R) · positivo los 2 años y los 3 mercados.
# Para volver al TP 3R: TP_DOL = False
# 🧹 PLAN LIMPIO (17-dic, la dueña: "cambiar ya"): con datos limpios (sin duplicados, oro sin fin de semana, SL ≥ 0,5 ATR)
# el TP 3R gana al DOL: examen 16 mercados +0,39R vs +0,23R (IC95 −0,00…+0,26; Prado: acepto con reservas).
# El 3R solo vale con el SL mínimo de 0,5 ATR. Para volver al DOL: TP_DOL = True (y SL_MIN_ATR = 0 para quitar el suelo).
TP_DOL, DOL_VELAS, DOL_PIVOTE, DOL_MIN_R = False, 50, 5, 0.5
SL_MIN_ATR = 0.5
# 📖 LECTURA DEL GRÁFICO (pedido 17-dic: "no lo implementes como filtro, utilízalo para leer el gráfico"). Solo informa,
# NO quita señales: apertura del día de Nueva York (Power of 3), vela de 4H que barrió la anterior (CRT/manipulación)
# y objetivo diario pendiente (continuación) o ya cumplido (ojo reversión). Para quitarla: LECTURA = False
LECTURA = True
# 📆 Tendencia 4H + diario: Williams solo opera cuando la tendencia del 4H y la del DÍA van para el mismo lado
#    (2 años reales BTC/ETH/oro, 30m: solo 4H +0,36R · 43 % · 0,8/sem; 4H+diario +0,61R · 45 % · 0,4/sem;
#    positivo los 2 años y los 3 mercados). False = vuelve a solo 4H.
TEND_DIARIO = True
# 📈 Filtro de régimen (podcast de Andrea Cimi: "no forzar operaciones cuando el régimen no está"): Williams solo opera
#    si el ADX(14) de la última vela de 4H YA cerrada es ≥ ADX_MIN (hay tendencia). 2 años reales, 30m 4H + diario:
#    4H en rango (ADX < 20) −0,13R (31 ops, pierde los 2 años) · ADX 20–30 +0,80R · ADX > 30 +0,95R. False = sin filtro.
REGIMEN, ADX_MIN = True, 20.0
# 🔵 Número redondo (clase de números institucionales): marca de AYUDA, no filtra. Sale cuando la mecha del extremo
#    de Williams atravesó un número redondo y el precio volvió (rechazo). 2 años reales, 30m con 4H + diario:
#    con 🔵 +1,16R (44 ops) · sin 🔵 +0,28R; sobre todo en oro. Solo probado en oro, Bitcoin y Ethereum.
REDONDO = True
# 〰️ W / M: marca de AYUDA, no filtra. El extremo de Williams es el 2.º suelo (W) o 2.º techo (M) a la misma altura
#    (±0,5 ATR) que un suelo/techo de las 60 velas anteriores. 2 años reales, 30m 4H + diario (BTC/ETH/oro):
#    con W/M +0,71R (72 ops, positivo 2 años y 3 mercados) · sin W/M +0,45R. La W sola como aviso aparte en
#    los 9 mercados (1h) dio solo +0,07R → no se avisa aparte.
MARCA_WM, WM_VELAS, WM_PIV, WM_ATR = True, 60, 3, 0.5
# 🅰️🅱️©️ Calidad (idea de Fabio Valentini: más riesgo en el mejor setup). Cuenta las ayudas: 〰️ W/M, 🔵 redondo, ⭐ fuerte.
#    2 años reales, 30m 4H + diario: A (2+) +1,43R · gana 55 % (80 ops, 2 años y 3 mercados +) · B (1) +0,18R · C (0) −0,09R.
#    Solo informa el tamaño del lote: no quita señales. CALIDAD = False la apaga.
CALIDAD = True
RIESGO_IGUAL = True   # plan limpio 17-dic: con datos limpios la A no es mejor → 0,5 % para todas hasta que haya prueba
PASO_REDONDO = {"Oro (XAU)": 50, "Bitcoin": 1000, "Ethereum": 100, "NASDAQ 100": 500, "Dow Jones (US30)": 1000,
                "S&P 500": 100, "DAX (GER40)": 500, "Russell 2000": 100, "FTSE 100 (UK100)": 100,
                "Plata (XAG)": 1, "Petróleo WTI": 5, "USD/JPY": 1, "EUR/USD": 0.01, "GBP/USD": 0.01,
                "USD/CAD": 0.01, "AUD/USD": 0.01, "NZD/USD": 0.01, "USD/CHF": 0.01}
# 💵 Tope de riesgo (pedido 17-dic: "máximo 5 dólares, pero la idea no es llegar a eso").
# $ que mueve 1,0 de precio con 0,01 lote · contratos estándar, APROX.: confirmar en Vantage.
# 🏦 Precio de Vantage en los índices (pedido del usuario, 17-dic-2026): el bot analiza el FUTURO (ES=F, NQ=F...),
# que cotiza ~24 h, pero Vantage usa el CONTADO (cash), unos puntos más abajo (S&P ≈ −61, Nasdaq ≈ −284).
# Los avisos muestran el precio corrido a Vantage: contado − futuro (mediana de las últimas 12 velas de 5m comunes).
# El análisis no cambia. Para volver al precio del futuro: BASE_VANTAGE = False
BASE_VANTAGE = True
CONTADO = {"S&P 500": ("ES=F", "^GSPC"), "NASDAQ 100": ("NQ=F", "^NDX"),
           "Dow Jones (US30)": ("YM=F", "^DJI"), "Russell 2000": ("RTY=F", "^RUT")}
_BASE = {}


def base_vantage(mercado):
    """Puntos a sumar al precio del futuro para tener el de Vantage (contado), o None si no aplica / sin datos."""
    if not BASE_VANTAGE or mercado not in CONTADO:
        return None
    import time
    v = _BASE.get(mercado)
    if v is not None and time.time() - v[0] < 3600:
        return v[1]
    b = None
    try:
        import ballena_dorada as bd
        from datetime import datetime, timedelta, timezone
        desde = datetime.now(timezone.utc) - timedelta(days=5)
        fut, con = CONTADO[mercado]
        f, c = bd.velas_yf(fut, "5m", desde=desde), bd.velas_yf(con, "5m", desde=desde)
        j = f["close"].to_frame("f").join(c["close"].to_frame("c"), how="inner").dropna()
        if len(j) >= 12:
            b = float(np.median((j["c"] - j["f"]).iloc[-12:]))
    except Exception:
        b = None
    _BASE[mercado] = (time.time(), b)
    return b


def a_vantage(mercado, x):
    """El precio x (del futuro) llevado al de Vantage; igual si no aplica."""
    b = base_vantage(mercado)
    return x if b is None or x is None else float(x) + b


def nota_vantage(mercado):
    """🏦 línea corta que avisa que los precios son de Vantage (o None)."""
    b = base_vantage(mercado)
    return None if b is None else f"🏦 Precios de Vantage (contado = futuro {b:+.1f})"


TOPE_RIESGO, CUENTA_USD, TOPE_USD = True, 10.0, 5.0
VALOR_001 = {"Oro (XAU)": 1.0, "Plata (XAG)": 50.0, "Bitcoin": 0.01, "Ethereum": 0.01, "Petróleo WTI": 10.0,
             "EUR/USD": 1000.0, "GBP/USD": 1000.0, "AUD/USD": 1000.0, "NZD/USD": 1000.0,
             "USD/JPY": "1000/px", "USD/CAD": "1000/px", "USD/CHF": "1000/px",
             "S&P 500": 0.01, "NASDAQ 100": 0.01, "Dow Jones (US30)": 0.01, "DAX (GER40)": 0.01,
             "Russell 2000": 0.01, "FTSE 100 (UK100)": 0.01}
REC_DETALLE = False   # pedido 16-dic: "dame el promedio" → una sola línea (mediana). True = ver 7/5/3 de 10
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}


def velas_30m(d15):
    """30m armadas con velas de 15m CERRADAS (solo las de 30m completas)."""
    if d15 is None or d15.empty:
        return d15
    d = d15.resample("30min", label="left", closed="left").agg(AGG).dropna()
    fin = d15.index[-1] + pd.Timedelta(minutes=15)
    return d[d.index + pd.Timedelta(minutes=30) <= fin]


def wr(d, n=N):
    hh, ll = d.high.rolling(n).max(), d.low.rolling(n).min()
    return (-100 * (hh - d.close) / (hh - ll)).values


def _atr(d, n=14):
    tr = pd.concat([d.high - d.low, (d.high - d.close.shift()).abs(), (d.low - d.close.shift()).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean().values


def wr_4h(h1, t_cierre, n=N):
    """%R(14) de la última vela de 4H YA cerrada en t_cierre (velas de 4H armadas con las de 1h)."""
    if h1 is None or h1.empty:
        return np.nan
    d4 = h1.resample("4h", label="left", closed="left").agg(AGG).dropna()
    w = pd.Series(wr(d4, n), index=d4.index + pd.Timedelta(hours=4))     # índice = hora de cierre
    w = w[w.index <= pd.Timestamp(t_cierre)].dropna()
    return float(w.iloc[-1]) if len(w) else np.nan


def estado_diario(h1):
    """Tendencia (+1/−1/0) de cada vela diaria (UTC, armada con las de 1h), con la misma regla del 4H."""
    import segundo_toque as st2
    if h1 is None or h1.empty:
        return pd.Series(dtype=int)
    return st2._estado(h1.resample("1D").agg(AGG).dropna())


def adx_4h(h1, t, n=14):
    """ADX(n) de Wilder de la última vela de 4H YA cerrada antes de t (velas de 4H armadas con las de 1h)."""
    if h1 is None or h1.empty:
        return np.nan
    d = h1.resample("4h", label="left", closed="left").agg(AGG).dropna()
    d = d[d.index < pd.Timestamp(t).floor("4h")]
    if len(d) < 3 * n:
        return np.nan
    up, dn = d.high.diff(), -d.low.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=d.index)
    ndm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=d.index)
    tr = pd.concat([d.high - d.low, (d.high - d.close.shift()).abs(), (d.low - d.close.shift()).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / n, adjust=False).mean()
    pdi = 100 * pdm.ewm(alpha=1 / n, adjust=False).mean() / atr
    ndi = 100 * ndm.ewm(alpha=1 / n, adjust=False).mean() / atr
    dx = 100 * (pdi - ndi).abs() / (pdi + ndi)
    return float(dx.ewm(alpha=1 / n, adjust=False).mean().iloc[-1])


def tendencia(h1, t, ed=None):
    """La tendencia que usa Williams en la vela que empieza en t (30m): la del 4H, y si TEND_DIARIO,
    solo cuando el último día YA cerrado va en la misma dirección (si no, 0 = no opera)."""
    import segundo_toque as st2
    t = pd.Timestamp(t) + pd.Timedelta(minutes=30)
    t4 = st2.tendencia_4h(h1, t)
    if not t4:
        return 0
    if REGIMEN and not adx_4h(h1, t) >= ADX_MIN:       # 😴 4H en rango: no se opera
        return 0
    if not TEND_DIARIO:
        return t4
    ed = estado_diario(h1) if ed is None else ed
    ed = ed[ed.index < t.floor("1D")]
    return t4 if len(ed) and int(ed.iloc[-1]) == t4 else 0


def _adx_serie(d, n=14):
    """ADX(n) de Wilder de cada vela de d."""
    up, dn = d.high.diff(), -d.low.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=d.index)
    ndm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=d.index)
    tr = pd.concat([d.high - d.low, (d.high - d.close.shift()).abs(), (d.low - d.close.shift()).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / n, adjust=False).mean()
    pdi = 100 * pdm.ewm(alpha=1 / n, adjust=False).mean() / atr
    ndi = 100 * ndm.ewm(alpha=1 / n, adjust=False).mean() / atr
    return (100 * (pdi - ndi).abs() / (pdi + ndi)).ewm(alpha=1 / n, adjust=False).mean()


# 🧪 W30H · "presente manda, pasado acompaña" (pedido del usuario 17-dic-2026: "mirar desde donde estoy y hacia donde va
# el precio en el presente sin olvidar el pasado" → "Medir en papel"). Misma entrada de William, pero el terreno es:
# tendencia de 30m (medias 30/50/100) con ADX 30m ≥ 20 Y la del 4H Y la diaria en la misma dirección. Sin filtros de
# %R 4H / diario (sí EMA 50 de 5m). Estudio con velas reales (Aronson + Prado, investigacion/REGISTRO.md): limpio
# +0,43R / +0,31R pero NO le gana al azar en su terreno → solo papel silencioso. Prerregistro:
# investigacion/preregistro_w30h.md. Para apagarlo: quitar "W30H" de REGLAS en ballena_torneo.py.
def tend_presente(d30, h1, adx_min=ADX_MIN):
    """Devuelve f(t) → +1/−1/0 con el terreno de W30H en la vela de 30m que empieza en t (solo velas ya cerradas)."""
    import segundo_toque as st2
    e30 = pd.Series(st2._estado(d30).values, index=d30.index + pd.Timedelta("30min"))
    a30 = pd.Series(_adx_serie(d30).values, index=d30.index + pd.Timedelta("30min"))
    h4 = h1.resample("4h", label="left", closed="left").agg(AGG).dropna()
    e4 = pd.Series(st2._estado(h4).values, index=h4.index + pd.Timedelta("4h"))
    d1 = h1.resample("1D").agg(AGG).dropna()
    eD = pd.Series(st2._estado(d1).values, index=d1.index + pd.Timedelta("1D"))

    def ult(s, t):
        s = s[s.index <= t]
        return s.iloc[-1] if len(s) else np.nan

    def f(t):
        t = pd.Timestamp(t)
        x, a = ult(e30, t), ult(a30, t)
        if np.isnan(x) or np.isnan(a) or x == 0 or a < adx_min:
            return 0
        return int(x) if ult(e4, t) == x and ult(eD, t) == x else 0
    return f


def wr_diario(h1, t_cierre, n=N_DIARIO):
    """%R(10) del último día YA cerrado en t_cierre (velas diarias armadas con las de 1h, en UTC)."""
    if h1 is None or h1.empty:
        return np.nan
    d1 = h1.resample("1D").agg(AGG).dropna()
    w = pd.Series(wr(d1, n), index=d1.index + pd.Timedelta(days=1))
    w = w[w.index <= pd.Timestamp(t_cierre)].dropna()
    return float(w.iloc[-1]) if len(w) else np.nan


def nivel_diario(dd, wd):
    """📅 0 = el diario ya está agotado a favor (no entra) · 1 = pasa (nivel 12) · 2 = ⭐ fuerte (nivel 20)."""
    if not FILTRO_DIARIO:
        return 1
    if wd is None or np.isnan(wd):
        return 0
    x = -wd if dd > 0 else wd + 100                        # distancia al extremo a favor
    return 2 if x >= UMBRAL_DIARIO_FUERTE else 1 if x >= UMBRAL_DIARIO else 0


def ema5_ok(d5, dd, t_cierre, n=EMA5_N):
    """5️⃣ ¿La última vela de 5m cerrada en t_cierre está del lado bueno de su EMA 50?"""
    if not FILTRO_EMA5:
        return True
    if d5 is None or len(d5) < n + 5:
        return False
    x = d5[d5.index + pd.Timedelta(minutes=5) <= pd.Timestamp(t_cierre)]
    if len(x) < n + 5:
        return False
    em = x.close.ewm(span=n, adjust=False).mean().iloc[-1]
    return bool(x.close.iloc[-1] >= em) if dd > 0 else bool(x.close.iloc[-1] <= em)


def cruce_ahora(d, tend):
    """🔔 ¿La ÚLTIMA vela cerrada cruzó −20 hacia abajo (bajista) o −80 hacia arriba (alcista)? → dirección o 0."""
    if tend == 0 or d is None or len(d) < N + 2:
        return 0
    w = wr(d)
    if np.isnan(w[-2]) or np.isnan(w[-1]):
        return 0
    if tend < 0 and w[-1] < ARRIBA <= w[-2]:
        return -1
    if tend > 0 and w[-1] > ABAJO >= w[-2]:
        return 1
    return 0


def recorrido(d, dd):
    """📐 Tras los cruces anteriores del mismo tipo: precios a los que llegó a favor 7, 5 y 3 de cada 10 veces
    (y en contra 5 de 10) en las 24 h siguientes, escalados al ATR de ahora. None si hay pocos cruces."""
    if not RECORRIDO or d is None or len(d) < 200:
        return None
    w, a = wr(d), _atr(d)
    H, L, C = d.high.values, d.low.values, d.close.values
    fav, con = [], []
    desde = d.index[-1] - pd.Timedelta(days=REC_DIAS) if REC_DIAS else None
    for j in range(N + 1, len(d) - REC_VELAS - 1):        # solo cruces que ya cumplieron sus 24 h
        if desde is not None and d.index[j] < desde:
            continue
        if np.isnan(w[j - 1]) or np.isnan(w[j]) or not a[j] > 0:
            continue
        if (dd < 0 and w[j] < ARRIBA <= w[j - 1]) or (dd > 0 and w[j] > ABAJO >= w[j - 1]):
            hi, lo = H[j + 1:j + 1 + REC_VELAS].max(), L[j + 1:j + 1 + REC_VELAS].min()
            base = C[j] / 100 if REC_EN_PCT else a[j]          # en % del precio (o en ATR)
            fav.append(((C[j] - lo) if dd < 0 else (hi - C[j])) / base)
            con.append(((hi - C[j]) if dd < 0 else (C[j] - lo)) / base)
    if len(fav) < REC_MIN:
        return None
    q70, q50, q30 = np.quantile(fav, [0.3, 0.5, 0.7])
    e = float(C[-1]); x = e / 100 if REC_EN_PCT else float(a[-1])
    return dict(n=len(fav), pct=(q70 + q50 + q30) / 3 * x / e * 100, pct_contra=float(np.median(con)) * x / e * 100,
                prom=e + dd * (q70 + q50 + q30) / 3 * x, p70=e + dd * q70 * x, p50=e + dd * q50 * x, p30=e + dd * q30 * x,
                contra=e - dd * float(np.median(con)) * x)


def _px_vantage(mercado, px):
    """El texto de precio llevado a Vantage en los índices (el resto, igual)."""
    if base_vantage(mercado) is None:
        return px
    try:
        x = a_vantage(mercado, float(str(px).replace(",", "")))
        return f"{x:,.2f} en Vantage"
    except ValueError:
        return px


def mensaje_cruce(mercado, dd, px, rec=None, fmt=str):
    px = _px_vantage(mercado, px)
    txt = (f"🔔 WILLIAMS %R · {mercado} · 30m\n"
           f"{'↗️ Subió de −80 · tendencia alcista' if dd > 0 else '↘️ Bajó de −20 · tendencia bajista'} ({px})\n")
    if rec:
        v = "subió" if dd > 0 else "bajó"
        if not REC_DETALLE:
            obj = rec['prom'] if REC_PROMEDIO_3 and 'prom' in rec else rec['p50']
            pc = f" {rec['pct']:.1f} %".replace(".", ",") if "pct" in rec else ""
            pcc = f" {rec['pct_contra']:.1f} %".replace(".", ",") if "pct_contra" in rec else ""
            return txt + (f"🎯 En promedio {'sube' if dd > 0 else 'baja'}{pc} → {fmt(obj)}\n"
                          f"⚠️ Antes puede ir en contra{pcc} → {fmt(rec['contra'])}\n"
                          "Espera la vela de giro: te aviso.")
        txt += (f"📐 Últimos {rec['n']} cruces, en 24 h {v}:\n"
                f"• 7 de 10 → {fmt(rec['p70'])}\n• 5 de 10 → {fmt(rec['p50'])}\n• 3 de 10 → {fmt(rec['p30'])}\n"
                f"⚠️ 5 de 10 antes fue en contra hasta {fmt(rec['contra'])}\n")
    return txt + "Espera la vela de giro: te aviso."


def doble_wm(d, dd, j=-1, ventana=15):
    """〰️ True si el extremo (de las últimas `ventana` velas hasta j) repite un suelo (dd>0, W) o techo (dd<0, M)."""
    if not MARCA_WM or d is None or len(d) < WM_VELAS + ventana:
        return False
    j = j % len(d)
    X = (d.low if dd > 0 else d.high).to_numpy(float)
    a = float(np.asarray(_atr(d), float)[j])
    if not a > 0:
        return False
    w = X[j - ventana + 1:j + 1]
    kx = j - ventana + 1 + int(np.argmin(w) if dd > 0 else np.argmax(w))
    ex, n = X[kx], WM_PIV
    for q in range(max(n, kx - WM_VELAS), kx - 4):
        seg = X[q - n:q + n + 1]
        piv = X[q] == (seg.min() if dd > 0 else seg.max())
        if not piv or abs(X[q] - ex) > WM_ATR * a:
            continue
        medio = X[q + 1:kx]
        if (medio.min() > min(ex, X[q])) if dd > 0 else (medio.max() < max(ex, X[q])):
            return True
    return False


def calidad(x):
    """🅰️/🅱️/©️ la calidad de una señal según sus ayudas (dict extra de senal_ultima), o None si CALIDAD está apagada."""
    if not CALIDAD or not x:
        return None
    pts = int(bool(x.get("wm"))) + int(x.get("redondo") is not None) + int(bool(x.get("fuerte")))
    if RIESGO_IGUAL:
        return f"{'🅰️ Calidad A' if pts >= 2 else '🅱️ Calidad B' if pts == 1 else '©️ Calidad C'} · riesgo 0,5 % (igual para todas)"
    return ("🅰️ Calidad A · lote normal (1 %)" if pts >= 2 else
            "🅱️ Calidad B · medio lote (0,5 %)" if pts == 1 else "©️ Calidad C · medio lote (0,5 %)")


def riesgo_usd(mercado, e, sl):
    """$ que se pierden si salta el SL con 0,01 lote (aprox.), o None si no se conoce el contrato."""
    v = VALOR_001.get(mercado)
    if v is None or e is None or sl is None or not e:
        return None
    v = 1000.0 / float(e) if v == "1000/px" else float(v)
    return abs(float(e) - float(sl)) * v


def linea_riesgo(mercado, e, sl):
    """💵 / ⛔ línea del mensaje con lo que está en juego con el lote mínimo, o None."""
    usd = riesgo_usd(mercado, e, sl)
    if not TOPE_RIESGO or usd is None:
        return None
    if usd > TOPE_USD:
        return f"⛔ Con 0,01 lote arriesgas ${usd:.2f}: pasa tu tope de ${TOPE_USD:g} → NO operar"
    return f"💵 En juego con 0,01 lote: ${usd:.2f} ({usd / CUENTA_USD:.0%} de ${CUENTA_USD:g}) · aprox."


def redondo(mercado, dd, ext, e):
    """🔵 El número redondo que la mecha del extremo atravesó antes de volver (entre el extremo y la entrada), o None."""
    paso = PASO_REDONDO.get(mercado)
    if not REDONDO or not paso or ext is None or e is None:
        return None
    lv = (np.floor(e / paso + 1e-9) if dd > 0 else np.ceil(e / paso - 1e-9)) * paso
    lv = round(float(lv), 6)
    return lv if ((ext < lv <= e) if dd > 0 else (e <= lv < ext)) else None


def con_lectura(txt, lec):
    """Añade la 📖 lectura al final del mensaje (si hay)."""
    return txt + ("\n📖 " + "\n📖 ".join(lec) if lec else "")


def ops_niveles(d5, t, top=3, dias=OPS_DIAS):
    """🎯 Las `top` aperturas de media hora (Nueva York) del día de t más respetadas en los `dias` previos."""
    if d5 is None or len(d5) < 500:
        return []
    x = d5[d5.index < pd.Timestamp(t)]
    ny = x.index.tz_convert("America/New_York")
    dia = ny.normalize()
    slot = ny.hour * 2 + ny.minute // 30
    H, L, C, O = x.high.values, x.low.values, x.close.values, x.open.values
    hoy = dia[-1]
    resp, abiertas = {}, {}
    for dd_, idx in pd.Series(np.arange(len(x))).groupby(dia).groups.items():
        idx = np.asarray(idx)
        sl = slot[idx]
        for s_ in np.unique(sl):
            k = idx[sl == s_]
            lvl = O[k[0]]
            if dd_ == hoy:
                abiertas[s_] = lvl
                continue
            if (hoy - dd_).days > dias:
                continue
            resto = idx[idx > k[-1]]
            if len(resto) < 6:
                continue
            lado = np.sign(C[k[-1]] - lvl)
            if lado == 0:
                continue
            toca = np.where((L[resto] <= lvl) & (H[resto] >= lvl))[0]
            if len(toca):
                q = resto[toca[0]]
                resp.setdefault(s_, []).append(float(np.sign(C[q] - lvl) == lado))
    pts = sorted(((np.mean(v), s_) for s_, v in resp.items() if len(v) >= 10 and s_ in abiertas), reverse=True)
    return [abiertas[s_] for _, s_ in pts[:top]]


def cerca_ops(d5, t, extremo, atr):
    """🎯 ¿El extremo del retroceso está a ≤ 0,5 ATR de un nivel OPS fuerte del día?"""
    if not MARCA_OPS or not atr or np.isnan(atr):
        return False
    try:
        niv = ops_niveles(d5, t)
    except Exception:  # noqa: BLE001
        return False
    return any(abs(v - extremo) <= OPS_DIST_ATR * atr for v in niv)


def bollinger_apretado(d, j=-1):
    """📏 ¿El ancho de Bollinger(20,2) de la vela j está a ≤ 0,51 de su promedio de 100 velas?"""
    if not MARCA_BB or d is None or len(d) < 125:
        return False
    ma, sd = d.close.rolling(20).mean(), d.close.rolling(20).std()
    bw = 4 * sd / ma
    x = (bw / bw.rolling(100).mean()).iloc[j]
    return bool(x <= BB_UMBRAL) if not np.isnan(x) else False


def ok_4h(dd, w4):
    """🕐 El 4H acompaña: compra con %R 4H ≥ −30 · venta con %R 4H ≤ −70 (sin dato → no)."""
    if not FILTRO_4H:
        return True
    if w4 is None or np.isnan(w4):
        return False
    return w4 >= -UMBRAL_4H if dd > 0 else w4 <= -100 + UMBRAL_4H


def _extremo(dd, w):
    return (w >= ARRIBA) if dd < 0 else (w <= ABAJO)


def toque_ahora(d, tend, w4_en=None, wd_en=None):
    """🟡 ¿La ÚLTIMA vela cerrada acaba de entrar al extremo a favor de la tendencia? → dirección o 0."""
    if tend == 0 or d is None or len(d) < N + 2:
        return 0
    w = wr(d)
    if np.isnan(w[-2]) or np.isnan(w[-1]):
        return 0
    if not (_extremo(tend, w[-1]) and not _extremo(tend, w[-2])):
        return 0
    if w4_en is not None and not ok_4h(tend, w4_en(d.index[-1] + (d.index[-1] - d.index[-2]))):
        return 0                                           # 🕐 el 4H no acompaña: ni siquiera "prepárate"
    if wd_en is not None and not nivel_diario(tend, wd_en(d.index[-1] + (d.index[-1] - d.index[-2]))):
        return 0                                           # 📅 el diario ya está agotado
    return tend


def dol(d, dd, j=-1, n=DOL_PIVOTE, velas=DOL_VELAS):
    """🎯 DOL: el swing (n velas a cada lado, ya confirmado) más lejano a favor en las últimas `velas`, que el precio
    no ha vuelto a tocar hasta la vela j. Compra → máximos de arriba · venta → mínimos de abajo. None si no hay."""
    H, L, C = d.high.values, d.low.values, d.close.values
    j = len(d) - 1 if j < 0 else j
    e, vivos = C[j], []
    for k in range(max(n, j - velas), j + 1 - n):
        if dd > 0 and H[k] == H[k - n:k + n + 1].max() and H[k] > e and H[k + 1:j + 1].max() < H[k]:
            vivos.append(H[k])
        if dd < 0 and L[k] == L[k - n:k + n + 1].min() and L[k] < e and L[k + 1:j + 1].min() > L[k]:
            vivos.append(L[k])
    return float(max(vivos) if dd > 0 else min(vivos)) if vivos else None


def lectura(d, dd):
    """📖 Lectura corta del gráfico (lista de líneas) para el lado dd, con las velas cerradas de d (30m)."""
    if not LECTURA or d is None or len(d) < 60 or not dd:
        return []
    try:
        ny = d.tz_convert("America/New_York")
        hoy = ny.index[-1].normalize()
        dia, ant = ny[ny.index.normalize() == hoy], ny[ny.index.normalize() < hoy]
        ant = ant[ant.index.normalize() == ant.index[-1].normalize()] if len(ant) else ant
        e, out = float(d.close.iloc[-1]), []
        if len(dia):
            ap = float(dia.open.iloc[0])
            abajo = e < ap
            out.append(f"🕛 {'Debajo' if abajo else 'Encima'} de la apertura del día ({_fmt(ap)}) → "
                       + ("a favor ✔" if (abajo and dd < 0) or (not abajo and dd > 0) else "en contra ⚠️"))
        v4 = d.resample("4h", offset="2h").agg(dict(open="first", high="max", low="min", close="last")).dropna()
        if len(v4) >= 2:
            p, c = v4.iloc[-2], v4.iloc[-1]
            if dd > 0 and c.low < p.low and e > p.low:
                out.append("🕯️ La vela de 4H barrió el mínimo anterior y volvió (manipulación) ✔")
            elif dd < 0 and c.high > p.high and e < p.high:
                out.append("🕯️ La vela de 4H barrió el máximo anterior y volvió (manipulación) ✔")
        if len(ant) and len(dia):
            obj = float(ant.high.max()) if dd > 0 else float(ant.low.min())
            hecho = (dia.high.max() > obj) if dd > 0 else (dia.low.min() < obj)
            out.append(f"🎯 Objetivo diario ({_fmt(obj)}) " + ("ya cumplido → ojo, posible reversión" if hecho
                                                                  else "pendiente → continuación ✔"))
        return out
    except Exception:  # noqa: BLE001
        return []


def _fmt(v):
    return f"{v:,.5f}" if abs(v) < 10 else (f"{v:,.2f}" if abs(v) < 100000 else f"{v:,.0f}")


def senal_ultima(d, tend_en, tpr=TPR, w4_en=None, wd_en=None, e5_en=None):
    """✅ Entrada en la ÚLTIMA vela cerrada: (d, sl, tp, extra) o None.

    tend_en(t) da la tendencia del 4H (+1/−1/0) en el momento del toque.
    w4_en(t_cierre) da el %R del 4H (filtro 🕐); None = sin filtro.
    wd_en(t_cierre) da el %R diario (filtro 📅) · e5_en(dd, t_cierre) confirma en 5m (filtro 5️⃣).
    """
    if d is None or len(d) < N + VENTANA + 3:
        return None
    H, L, O, C = d.high.values, d.low.values, d.open.values, d.close.values
    w, a, j = wr(d), _atr(d), len(d) - 1
    for i in range(j - 1, max(N, j - VENTANA) - 1, -1):      # el toque más reciente dentro de las 12 velas
        if np.isnan(w[i - 1]) or np.isnan(w[i]):
            continue
        for dd in (1, -1):
            if not (_extremo(dd, w[i]) and not _extremo(dd, w[i - 1])):
                continue
            if tend_en(d.index[i]) != dd:
                continue
            sale = vela = None
            for k in range(i + 1, min(j + 1, i + VENTANA + 1)):
                if sale is None and not _extremo(dd, w[k]):
                    sale = k
                if vela is None and ((C[k] < O[k] and C[k] < L[k - 1]) if dd < 0 else (C[k] > O[k] and C[k] > H[k - 1])):
                    vela = k
            if sale is None or vela is None or max(sale, vela) != j:
                continue                                         # la entrada es SOLO en la vela que completa todo
            if w4_en is not None and not ok_4h(dd, w4_en(d.index[j] + (d.index[j] - d.index[j - 1]))):
                return None                                  # 🕐 el 4H no acompaña
            niv = nivel_diario(dd, wd_en(d.index[j] + (d.index[j] - d.index[j - 1]))) if wd_en is not None else 1
            if not niv:
                return None                                  # 📅 el diario ya está agotado a favor
            if e5_en is not None and not e5_en(dd, d.index[j] + (d.index[j] - d.index[j - 1])):
                return None                                  # 5️⃣ el 5m no confirma (lado malo de la EMA 50)
            ext = H[i - 13:j + 1].max() if dd < 0 else L[i - 13:j + 1].min()
            e = float(C[j])
            sl = float(ext - dd * 0.1 * a[j])
            if SL_MIN_ATR and (e - sl) * dd < SL_MIN_ATR * a[j]:
                sl = float(e - dd * SL_MIN_ATR * a[j])   # 🧹 suelo del SL: nunca a menos de 0,5 ATR
            r = (e - sl) * dd
            if not r > 0 or r > 4 * a[j]:
                return None
            tp, es_dol = e + dd * tpr * r, False
            if TP_DOL:                                   # 🎯 el punto a llegar: la liquidez del gráfico
                lv = dol(d, dd, j)
                if lv is not None and (lv - e) * dd >= DOL_MIN_R * r:
                    tp, es_dol = lv, True
            return dd, sl, tp, dict(williams=True, t_toque=str(d.index[i]), wr=float(w[j]), dol=es_dol,
                                                     fuerte=niv == 2, ext=float(ext), atr=float(a[j]),
                                                     bb=bollinger_apretado(d, j), wm=doble_wm(d, dd, j))
    return None


def mensaje_preparate(mercado, dd, px):
    px = _px_vantage(mercado, px)
    return (f"🟡 WILLIAMS %R · {mercado} · 30m\n"
            f"Prepárate para {'COMPRAR 🟢' if dd > 0 else 'VENDER 🔴'} (precio {px})\n"
            f"Espera la vela de giro: te aviso.")
