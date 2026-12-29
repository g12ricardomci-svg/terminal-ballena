"""🤖 BOT 3 EN 1 en la jefa (pedido del usuario, 26-dic-2026): "este codigo … lo metas como bot que se llamará 3 en uno,
que la jefa lo corra y me lleguen mensajes a mi Telegram … las señales que aparecen en la temporalidad 15".

Misma lógica que el indicador 3EN1 v1.6 de TradingView, en velas CERRADAS de 15m (escrita aquí desde cero en Python):
  · Señal: el Chandelier Exit (ATR 22 × 3, sobre cierres) cambia de lado → Buy / Sell.
  · Color: a favor si la EMA 200 y las EMA 9/20 (vela anterior) van del mismo lado; si no, sale GRIS (solo mirar).
  · Semáforo: EMA 200, EMA 9/20, Chandelier y fuerza (ADX 14 ≥ 20 + momentum 20). Los cuatro iguales o ESPERO.
  · Plan (solo con color): SL detrás del último giro (10/10) y de 20 velas + 0,1 ATR · objetivo 3 veces el riesgo.
    Se cancela si el Chandelier o el semáforo se dan la vuelta.
  · Curso: estructura, SMA 50, MACD 3-10-16, 1D, 1h y 5m a favor (x de 6).
  · Mapa: order blocks, zona dorada (0,5-0,618 de 100 velas) e imanes (liquidaciones estimadas).
Ideas de: Chandelier Exit (everget), 3 EMA (Jesus Mercado), Order Block Detector (LuxAlgo), Squeeze Momentum (LazyBear).

AVISO: medido en gatillos de 1m con un año de Bitcoin, el método NO ganó. Solo demo. Apagar: ACTIVO = False.
"""
import math
import re

import numpy as np
import pandas as pd

ACTIVO = True
MERCADOS = ["Oro (XAU)", "Bitcoin", "Ethereum", "EUR/USD", "GBP/USD", "USD/JPY"]     # pedidos del usuario, 26-dic-2026
TF, MINUTOS = "15m", 15
TFS = ["15m", "1h"]             # 26-dic-2026: "que podamos mirar en una hora". Para quitar 1h: TFS = ["15m"]
MIN_TF = {"1m": 1, "5m": 5, "15m": 15, "1h": 60}
CLASE = {"15m": ("5m", "1m"), "1h": ("15m", "5m")}      # dirección → (lugar, gatillo)
AVISO_SEMAFORO = False          # 26-dic-2026: avisa también cuando el semáforo se prende (BUSCO COMPRA / BUSCO VENTA)
# 26-dic-2026: "solo quiero que me lleguen los mensajes de una hora y 15 minutos cuando se dé la señal de sell y buy"
# → a Telegram SOLO van Buy y Sell. Lo demás queda guardado y apagado (para volver: True).
AVISO_FIN = False               # el plan tocó el SL, el objetivo o se canceló
AVISO_PREPARATE = False         # 26-dic-2026: "no llegar tarde" → avisa al tocar la zona, antes del gatillo
PREPARATE_MIN = 30              # minutos mínimos entre dos avisos 📍 del mismo mercado
AVISO_GATILLO = False           # 26-dic-2026: "el 5 min buscas el dónde y en el 1 el gatillo" → ronda_gatillo
RR_GATILLO, TOQUE_MIN = 1.5, 15 # objetivo del gatillo · minutos que vale el toque de la zona de 5m
MENSAJE_CORTO = True            # 26-dic-2026: "sencillo y entendible, no tan largo". False = el mensaje completo
MENSAJE_MINI = True             # 27-dic-2026: "quiero un mensaje corto". False = con los 3 puntos y la Máquina del Tiempo
TOPE_USD = 5.0                  # lo máximo que el usuario acepta perder en una operación
CLAVE = "tres_en_uno"
ETIQUETA = "3 EN 1"
CUENTA, RIESGO_PCT, LOTE_MIN, RR = 10.0, 2.0, 0.01, 3.0
UNIDADES = {"Oro (XAU)": 100.0, "Bitcoin": 1.0, "Ethereum": 1.0,
            "EUR/USD": 100000.0, "GBP/USD": 100000.0, "USD/JPY": 100000.0}     # unidades en 1 lote
PIP = {"EUR/USD": 0.0001, "GBP/USD": 0.0001, "USD/JPY": 0.01}
SPREAD = {"Bitcoin": 17.10, "Ethereum": 2.50}     # el de Vantage del usuario (fotos del 26-dic-2026); falta el del oro
SPREAD_MAX = 0.10               # regla de la clase: el spread no pasa del 10 % del SL
PIV, MIN_VELAS = 10, 400
ESTIRADO = 2.0                  # bandas de Keltner: a más de 2 ATR de la EMA 20 el precio está estirado (solo avisa)
SIN_DATOS_MIN = 60              # avisa UNA vez si un mercado abierto lleva esto sin velas nuevas (0 = apagado)
TARDE_MIN = 20                  # una señal con más minutos que esto ya no se manda


def _ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def _rma(x, n):
    return pd.Series(x).ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def _tr(h, l, c):
    pc = np.r_[c[0], c[:-1]]
    return np.maximum(h, pc) - np.minimum(l, pc)


def _max(x, n):
    return pd.Series(x).rolling(n, min_periods=1).max().to_numpy()


def _min(x, n):
    return pd.Series(x).rolling(n, min_periods=1).min().to_numpy()


def _sma(x, n):
    return pd.Series(x).rolling(n, min_periods=1).mean().to_numpy()


def _signo(x):
    return 1 if x > 0 else -1 if x < 0 else 0


def chandelier(h, l, c, n=22, k=3.0, lineas=False):
    a = k * _rma(_tr(h, l, c), n)
    larga, corta = _max(c, n) - a, _min(c, n) + a
    d, dirs = 1, np.ones(len(c), int)
    for i in range(1, len(c)):
        pl, pc = larga[i - 1], corta[i - 1]
        if c[i - 1] > pl:
            larga[i] = max(larga[i], pl)
        if c[i - 1] < pc:
            corta[i] = min(corta[i], pc)
        d = 1 if c[i] > pc else -1 if c[i] < pl else d
        dirs[i] = d
    return (dirs, larga, corta) if lineas else dirs


def _linreg(y, n):
    """Valor final de la recta de mínimos cuadrados de las últimas n (ta.linreg con offset 0)."""
    x = np.arange(n) - (n - 1) / 2
    pesos = 1 / n + x * x[-1] / (x ** 2).sum()
    out = np.zeros(len(y))
    if len(y) >= n:
        out[n - 1:] = np.convolve(y, pesos[::-1], "valid")
    return out


def _pivote(x, i, n, alto=True):
    """¿La vela i-n es un giro confirmado (n velas a cada lado)?"""
    j = i - n
    if j < n:
        return None
    v = x[j]
    izq, der = x[j - n:j], x[j + 1:i + 1]
    ok = (v >= izq.max() and v > der.max()) if alto else (v <= izq.min() and v < der.min())
    return float(v) if ok else None


def calcular(df):
    """Todo el historial de 15m → lecturas por vela y lista de sucesos (señales y finales de plan)."""
    o, h, l, c, v = (df[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    n = len(c)
    tr = _tr(h, l, c)
    e200, e9, e20 = _ema(c, 200), _ema(c, 9), _ema(c, 20)
    azul = np.sign(c - e200).astype(int)
    cortas = np.sign(e9 - e20).astype(int)
    chand = chandelier(h, l, c)
    sube, baja = np.r_[0, np.diff(h)], np.r_[0, -np.diff(l)]
    mas = np.where((sube > baja) & (sube > 0), sube, 0.0)
    men = np.where((baja > sube) & (baja > 0), baja, 0.0)
    a14 = np.maximum(_rma(tr, 14), 1e-12)
    dp, dm = 100 * _rma(mas, 14) / a14, 100 * _rma(men, 14) / a14
    adx = _rma(100 * np.abs(dp - dm) / np.where(dp + dm == 0, 1, dp + dm), 14)
    base = ((_max(h, 20) + _min(l, 20)) / 2 + _sma(c, 20)) / 2
    fuerza = np.where(adx >= 20, np.sign(_linreg(c - base, 20)), 0).astype(int)
    iguales = (azul == cortas) & (azul == chand) & (azul == fuerza)
    decision = np.where(iguales, azul, 0)
    sma50 = _sma(c, 50)
    macd = _ema(c, 3) - _ema(c, 10)
    macs = _ema(macd, 16)
    min20, max20 = _min(l, 20), _max(h, 20)

    ul_h = ul_l = None
    t_h = t_l = 0
    estr = np.zeros(n, int)
    plan, sucesos = None, []
    for i in range(1, n):
        ph, pl = _pivote(h, i, PIV), _pivote(l, i, PIV, False)
        if ph is not None:
            t_h, ul_h = (0 if ul_h is None else 1 if ph > ul_h else -1), ph
        if pl is not None:
            t_l, ul_l = (0 if ul_l is None else 1 if pl > ul_l else -1), pl
        estr[i] = t_h if t_h == t_l else 0
        gira = chand[i] != chand[i - 1]
        d = int(chand[i])
        favor = gira and azul[i - 1] == d and cortas[i - 1] == d
        if gira:
            s = {"tipo": "senal", "i": i, "d": d, "favor": bool(favor), "precio": float(c[i])}
            sucesos.append(s)
        if favor:
            if d == 1:
                sl = (min(ul_l, min20[i]) if ul_l is not None and ul_l < c[i] else min20[i]) - 0.1 * a14[i]
            else:
                sl = (max(ul_h, max20[i]) if ul_h is not None and ul_h > c[i] else max20[i]) + 0.1 * a14[i]
            plan = {"i": i, "d": d, "e": float(c[i]), "sl": float(sl), "tp": float(c[i] + (c[i] - sl) * RR)}
            s["plan"] = plan
        elif plan:
            p, fin = plan, None
            if (l[i] <= p["sl"]) if p["d"] == 1 else (h[i] >= p["sl"]):
                fin = "SL"
            elif (h[i] >= p["tp"]) if p["d"] == 1 else (l[i] <= p["tp"]):
                fin = "OBJETIVO"
            elif d == -p["d"] or decision[i - 1] == -p["d"]:
                fin = "CANCELADO"
            if fin:
                sucesos.append({"tipo": "fin", "i": i, "fin": fin, "plan": p, "precio": float(c[i])})
                plan = None
        if not gira and decision[i] != 0 and decision[i] != decision[i - 1]:      # con Buy/Sell ya va en ese mensaje
            sucesos.append({"tipo": "semaforo", "i": i, "d": int(decision[i]), "precio": float(c[i])})
    return {"azul": azul, "cortas": cortas, "chand": chand, "fuerza": fuerza, "adx": adx, "decision": decision,
            "estr": estr, "sma50": np.sign(c - sma50).astype(int), "macd": np.sign(macd - macs).astype(int),
            "sucesos": sucesos, "plan": plan}


def marco(df):
    """Curso IA: precio contra la SMA 50 y su inclinación en la última vela CERRADA. None si faltan datos."""
    if df is None or len(df) < 65:
        return None
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    s, a = _sma(c, 50), _rma(_tr(h, l, c), 14)[-1] or 1e-12
    inc = (s[-1] - s[-11]) / a
    return 1 if c[-1] > s[-1] and inc > 0.3 else -1 if c[-1] < s[-1] and inc < -0.3 else 0


def zonas(df):
    """Order blocks vivos: hasta 3 pisos y 3 techos, cada uno (arriba, abajo)."""
    h, l, v = (df[k].to_numpy(float) for k in ("high", "low", "volume"))
    n, m = len(h), 5
    pisos, techos, lado = [], [], None
    for i in range(2 * m, n):
        j = i - m
        hi, lo = h[j + 1:i + 1].max(), l[j + 1:i + 1].min()
        lado = 0 if h[j] > hi else 1 if l[j] < lo else lado
        if _pivote(v, i, m) is not None and lado is not None:
            med = (h[j] + l[j]) / 2
            (pisos if lado else techos).insert(0, (med, l[j]) if lado else (h[j], med))
        pisos = [z for z in pisos if lo >= z[1]]
        techos = [z for z in techos if hi <= z[0]]
    return pisos[:3], techos[:3]


def mapa(df):
    """Dónde está el precio: order blocks vivos, zona dorada e imanes, en la última vela cerrada."""
    h, l, c, v = (df[k].to_numpy(float) for k in ("high", "low", "close", "volume"))
    n = len(c)
    pisos, techos = zonas(df)
    p = c[-1]
    r = {"piso": max(pisos[:3], key=lambda z: z[0], default=None), "techo": min(techos[:3], key=lambda z: z[1], default=None)}
    ha, la = h[-100:], l[-100:]
    mx, mn = ha.max(), la.min()
    imx, imn = len(ha) - 1 - ha[::-1].argmax(), len(la) - 1 - la[::-1].argmin()
    r["dorada"] = None
    if imx != imn and mx - mn >= 3 * _rma(_tr(h, l, c), 14)[-1]:
        sube = imn < imx
        z = [mx - (mx - mn) * k if sube else mn + (mx - mn) * k for k in (0.5, 0.618)]
        r["dorada"] = (max(z), min(z), "piso" if sube else "techo", bool(p < z[1] if sube else p > z[1]))
    vm = _sma(v, 50)
    ab, ar = [], []
    for i in range(max(50, n - 500), n):
        ab = [x for x in ab if l[i] > x[0]]
        ar = [x for x in ar if h[i] < x[0]]
        if v[i] > 1.5 * vm[i]:
            med = (h[i] + l[i]) / 2
            ab = (ab + [(med * (1 - k), v[i]) for k in (0.006, 0.016, 0.036)])[-240:]
            ar = (ar + [(med * (1 + k), v[i]) for k in (0.006, 0.016, 0.036)])[-240:]
    paso = 10 ** math.floor(math.log10(p)) * 0.005
    for clave, niveles in (("iman_ab", [x for x in ab if x[0] < l[-1]]), ("iman_ar", [x for x in ar if x[0] > h[-1]])):
        cubos = {}
        for x, vol in niveles:
            k = math.floor(x / paso)
            cubos[k] = cubos.get(k, 0) + vol
        r[clave] = (max(cubos, key=cubos.get) + 0.5) * paso if cubos else None
    return r


# ─────────────────────────────── mensajes ───────────────────────────────
def _pal(x):
    return "sin dato" if x is None else "ALZA 🟢" if x == 1 else "BAJA 🔴" if x == -1 else "LATERAL ⚪"


def _hora(ts):
    return f"{ts.tz_convert('America/Bogota'):%d/%m %H:%M} Colombia"


def _semaforo(r, i):
    dec = int(r["decision"][i])
    return "\n".join([
        f"🚦 DECISIÓN: {'BUSCO COMPRA 🟢' if dec == 1 else 'BUSCO VENTA 🔴' if dec == -1 else 'ESPERO ⚪'}",
        f"· Azul: {_pal(int(r['azul'][i]))}",
        f"· Amarilla/naranja: {_pal(int(r['cortas'][i]))}",
        f"· Chandelier: {_pal(int(r['chand'][i]))}",
        f"· Fuerza (ADX {r['adx'][i]:.0f}): {_pal(int(r['fuerza'][i])) if r['fuerza'][i] else 'SIN FUERZA ⚪'}"])


def _curso(r, i, d, marcos):
    filas = [("Estructura", int(r["estr"][i])), ("SMA 50", int(r["sma50"][i])), ("MACD", int(r["macd"][i]))]
    filas += [(k, marcos.get(k)) for k in ("1D", "1h", "5m")]
    return (f"📚 Curso a favor: {sum(x == d for _, x in filas)} de 6\n"
            + " · ".join(f"{'✔' if x == d else '✘'} {k}" for k, x in filas))


def _mapa_txt(m, fmt):
    t = ["🗺 Mapa"]
    if m["techo"]:
        t.append(f"· Techo: {fmt(m['techo'][1])} – {fmt(m['techo'][0])}")
    if m["piso"]:
        t.append(f"· Piso: {fmt(m['piso'][1])} – {fmt(m['piso'][0])}")
    if m["dorada"]:
        a, b, que, pasada = m["dorada"]
        t.append(f"· Zona dorada ({'atravesada' if pasada else que}): {fmt(b)} – {fmt(a)}")
    im = [f"{s} {fmt(m[k])}" for s, k in (("▲", "iman_ar"), ("▼", "iman_ab")) if m[k]]
    if im:
        t.append("· Imanes: " + " · ".join(im))
    return "\n".join(t) if len(t) > 1 else ""


def _plan_txt(nombre, p, fmt):
    riesgo = _usd(nombre, p)
    tope = CUENTA * RIESGO_PCT / 100
    return (f"📋 Plan\n· Entrada: {fmt(p['e'])}\n· SL: {fmt(p['sl'])}\n· Objetivo: {fmt(p['tp'])} ({RR:g} veces el riesgo)\n"
            f"· Riesgo con {LOTE_MIN:g}: ${riesgo:.2f} + spread"
            + (f" → NO CABE en ${CUENTA:g} (máximo ${tope:.2f})" if riesgo > tope else ""))


def tres_puntos(d, r, i, df5, df1, fmt, tf="15m"):
    """Los 3 puntos de la clase para la dirección d: [(título, pasa, por qué)]. `pasa` es None si no hay datos.
    En 15m: lugar en 5m (df5) y gatillo en 1m (df1). En 1h: lugar en 15m y gatillo en 5m."""
    t2, t3 = CLASE[tf]
    lado, zona = ("compra", "piso") if d == 1 else ("venta", "techo")
    contra = [n for n, k in (("la azul", "azul"), ("amarilla/naranja", "cortas"), ("Chandelier", "chand")) if int(r[k][i]) != d]
    fza = int(r["fuerza"][i])
    if contra:
        uno = (False, "en contra: " + ", ".join(contra))
    elif fza != d:
        uno = (False, "la fuerza va en contra" if fza else f"falta fuerza (ADX {r['adx'][i]:.0f}, pide 20)")
    else:
        uno = (True, f"todo apunta a {lado}")
    dos = tres = (None, "sin datos ahora")
    if df5 is not None and len(df5) >= 100:
        c = float(df5["close"].iloc[-1])
        z = zonas(df5)[0 if d == 1 else 1]
        cerca = df5.iloc[-3:]                                  # el toque vale 3 velas
        toca = [x for x in z if (cerca["low"].min() <= x[0] and c > x[1] if d == 1 else cerca["high"].max() >= x[1] and c < x[0])]
        libres = [x for x in z if (x[0] <= c if d == 1 else x[1] >= c)]
        lejos = _rma(_tr(*(df5[k].to_numpy(float) for k in ("high", "low", "close"))), 14)[-1]      # 1 ATR del marco del lugar
        if toca and (min(c - x[0] for x in toca) if d == 1 else min(x[1] - c for x in toca)) > lejos:
            dos = (False, f"ya se alejó del {zona} ({fmt(toca[0][1])} – {fmt(toca[0][0])}), no lo persigas")
        elif toca:
            dos = (True, f"en un {zona}: {fmt(toca[0][1])} – {fmt(toca[0][0])}")
        elif libres:
            x = max(libres) if d == 1 else min(libres)
            dos = (False, f"lejos del {zona} ({fmt(x[1])} – {fmt(x[0])})")
        else:
            dos = (False, f"no hay {zona} cerca")
    if df1 is not None and len(df1) >= 100:
        g = chandelier(*(df1[k].to_numpy(float) for k in ("high", "low", "close")))
        if g[-1] != d:
            tres = (False, f"el {t3} todavía no gira a {lado}")
        else:
            hace = int(np.argmax(g[::-1] != d)) - 1 if (g != d).any() else len(g)
            cuando = "ahora mismo" if hace == 0 else f"hace {hace * MIN_TF[t3]} min"
            tres = (True, f"giró a {lado} {cuando}") if hace <= TOQUE_MIN else (False, f"ya giró {cuando}: es tarde")
    return [(tf, *uno), (t2, *dos), (t3, *tres)]


def zonas_impulso(df):
    """Demanda y oferta: la zona de donde salió una vela con cuerpo de más de 1,8 ATR. Se borra si el precio cierra al otro
    lado. Hasta 6 de cada una, (arriba, abajo)."""
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    a = _rma(_tr(h, l, c), 14)
    dem, ofe = [], []
    for i in range(14, len(c)):
        dem = [z for z in dem if c[i] >= z[1]]
        ofe = [z for z in ofe if c[i] <= z[0]]
        if c[i] - o[i] > 1.8 * a[i]:
            dem = [(l[i], l[i] - 0.6 * a[i])] + dem[:5]
        elif o[i] - c[i] > 1.8 * a[i]:
            ofe = [(h[i] + 0.6 * a[i], h[i])] + ofe[:5]
    return dem, ofe


def espacio(df):
    """Distancia del último cierre al techo y al piso más cercanos: (hasta el borde del techo, hasta detrás del piso,
    hasta el borde del piso, hasta detrás del techo). None donde no hay zona."""
    c = float(df["close"].iloc[-1])
    (p1, t1), (p2, t2) = zonas(df), zonas_impulso(df)
    piso = max((z for z in p1 + p2 if z[1] < c), key=lambda z: z[0], default=None)
    techo = min((z for z in t1 + t2 if z[0] > c), key=lambda z: z[1], default=None)
    return (max(techo[1] - c, 0.0) if techo else None, c - piso[1] if piso else None,
            max(c - piso[0], 0.0) if piso else None, techo[0] - c if techo else None)


def brujula(velas, clave, tf, r):
    """Hacia dónde apuntan 15m y 1h (semáforo) y 1D (SMA 50), siempre con velas cerradas."""
    b = {}
    for k in ("15m", "1h"):
        q = r if k == tf else None
        if q is None:
            df = _bajar(velas, clave, k)
            q = calcular(df) if df is not None and len(df) >= MIN_VELAS else None
        b[k] = int(q["decision"][-1]) if q else None
    b["1D"] = marco(_bajar(velas, clave, "1d"))
    return b


def _brujula_txt(d, b):
    contra, falta = [k for k, v in b.items() if v == -d], [k for k, v in b.items() if v == 0]
    fin = "en contra: " + ", ".join(contra) if contra else "falta " + ", ".join(falta) if falta else "todos a favor"
    return "🧭 " + " · ".join(f"{k} {'🟢' if v == 1 else '🔴' if v == -1 else '❔' if v is None else '⚪'}" for k, v in b.items()) + f" → {fin}"


def _usd(nombre, p):
    """Dólares en juego entre la entrada y el SL con el lote mínimo. USD/JPY da yenes: se pasan a dólares."""
    x = abs(p["e"] - p["sl"]) * UNIDADES.get(nombre, 1.0) * LOTE_MIN
    return x / p["e"] if nombre.startswith("USD/") else x


def _fmt(nombre, fmt):
    """El forex lleva 5 decimales (3 con el yen), como en el bróker."""
    if nombre not in PIP:
        return fmt
    n = 3 if nombre.endswith("JPY") else 5
    return lambda x: f"{float(x):.{n}f}"


def _dist(x, pip=None):
    return f"{x / pip:,.1f} pips" if pip else f"{x:,.2f}"


def _espacio(d, e, pip=None):
    """(texto, alcanza). Regla de la clase: el camino libre debe ser 1,5 veces lo que se arriesga."""
    libre, riesgo = (e[0], e[1]) if d == 1 else (e[2], e[3])
    meta, atras = ("Techo", "Piso") if d == 1 else ("Piso", "Techo")
    if libre is None:
        return f"📏 Sin {meta.lower()} cerca → camino libre", True
    if riesgo is None:
        return f"📏 {meta} a {_dist(libre, pip)} · sin {atras.lower()} para el SL", False
    ok = libre >= 1.5 * riesgo
    return f"📏 {meta} a {_dist(libre, pip)} · SL a {_dist(riesgo, pip)} → {'hay espacio' if ok else 'poco espacio'}", ok


def _corto(x):
    return re.sub(r" \([^)]*\)", "", x).replace(", no lo persigas", "").replace(": es tarde", "")


def estirado(df):
    """Cuántos ATR está el último cierre por encima (+) o por debajo (−) de la EMA 20."""
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    a = float(_rma(_tr(h, l, c), 14)[-1])
    return float(c[-1] - _ema(c, 20)[-1]) / a if a > 0 else 0.0


def conclusion(d, puntos, b, alcanza, lejos=False):
    """Una sola frase: qué hacer y por qué. Va en el orden de la clase."""
    meta = "techo" if d == 1 else "piso"
    contra = [k for k, v in b.items() if v == -d]
    if puntos[0][1] is not True:
        return "👉 ESPERA: " + _corto(puntos[0][2]).replace("en contra: ", "va en contra de ")
    if len(contra) >= 2:
        return f"👉 ESPERA: {' y '.join(contra)} van en contra"
    if not alcanza:
        return f"👉 ESPERA: poco espacio hasta el {meta}"
    for t, p, x in puntos[1:]:
        if p is not True:
            return f"👉 ESPERA: {t} {_corto(x).removeprefix(f'el {t} ')}"
    ojo = [f"{k} en contra" for k in contra] + (["precio estirado"] if lejos else [])
    return f"👉 POSIBLE {'COMPRA' if d == 1 else 'VENTA'} en demo" + (f" (ojo: {' y '.join(ojo)})" if ojo else "")


def _estrellas(puntos):
    n = sum(p is True for _, p, _ in puntos)
    return "⭐" * n + "☆" * (3 - n)


def _puntos_txt(puntos):
    return " · ".join(f"✅ {t}" if p else f"{'❔' if p is None else '❌'} {t} {_corto(x).removeprefix(f'el {t} ')}" for t, p, x in puntos)


def texto_mini(nombre, ev, r, ts, fmt, df5, df1, tf, bruj, esp, tira, plan=None, freno=None):
    """Lo que pidió el usuario: BUY o SELL, TP y SL. Más el precio y una frase de qué hacer."""
    d, p = ev["d"], ev.get("plan")
    puntos = tres_puntos(d, r, ev["i"], df5, df1, fmt, tf)
    que = conclusion(d, puntos, bruj, _espacio(d, esp, PIP.get(nombre))[1], tira is not None and tira * d >= ESTIRADO)
    if freno and (freno.startswith("NO") or "ESPERA" not in que):
        que = f"👉 {freno}"
    if not plan and p:
        plan = f"🎯 Objetivo {fmt(p['tp'])}\n🛑 SL {fmt(p['sl'])}"
    cab = f"{('🟩' if d == 1 else '🟥') if ev['favor'] else '⬜'} {'BUY' if d == 1 else 'SELL'}{'' if ev['favor'] else ' gris'}"
    abre = (ts - pd.Timedelta(minutes=MIN_TF[tf])).tz_convert("America/Bogota")
    return "\n".join(x for x in (f"{cab} · {nombre.split(' (')[0]} {tf.upper()} {_estrellas(puntos)}",
                                 f"Entrada {fmt(ev['precio'])} · vela {abre:%H:%M}", plan, que) if x)


def texto_corto(nombre, ev, r, ts, fmt, df5=None, df1=None, tf="15m", bruj=None, esp=None, tira=None, plan=None):
    """Lo justo para decidir y aprender. La hora de la vela es la que muestra TradingView (cuando abre)."""
    corto, marca = nombre.split(" (")[0], tf.upper()
    if ev["tipo"] == "fin":
        p = ev["plan"]
        que = {"SL": "🛑 TOCÓ EL SL", "OBJETIVO": "🎯 TOCÓ EL OBJETIVO", "CANCELADO": "✋ PLAN CANCELADO"}[ev["fin"]]
        return f"{que} · {corto} {marca}\nEra {'COMPRA' if p['d'] == 1 else 'VENTA'} desde {fmt(p['e'])}\nPrecio: {fmt(ev['precio'])}"
    d = ev["d"]
    abre = ts - pd.Timedelta(minutes=MIN_TF[tf])
    if ev["tipo"] == "semaforo":
        cab = f"🚦 {'BUSCO COMPRA' if d == 1 else 'BUSCO VENTA'}"
    else:
        cab = f"{('🟩' if d == 1 else '🟥') if ev['favor'] else '⬜'} {'BUY' if d == 1 else 'SELL'}{'' if ev['favor'] else ' gris'}"
    puntos = tres_puntos(d, r, ev["i"], df5, df1, fmt, tf)
    t = [f"{cab} · {corto} {marca} {_estrellas(puntos)}",
         f"{fmt(ev['precio'])} · vela {abre.tz_convert('America/Bogota'):%H:%M} · demo"] + ([plan] if plan else []) + [_puntos_txt(puntos)]
    if bruj is not None and esp is not None:
        esp_txt, alcanza = _espacio(d, esp, PIP.get(nombre))
        lejos = tira is not None and tira * d >= ESTIRADO
        t += [_brujula_txt(d, bruj), esp_txt]
        if lejos:
            t.append(f"🎈 Precio estirado: {abs(tira):.1f} ATR de la naranja → puede devolverse")
        t.append(conclusion(d, puntos, bruj, alcanza, lejos))
    if ev.get("plan") and not plan:                          # con la Máquina del Tiempo, el TP y el SL ya van arriba
        p = ev["plan"]
        riesgo = _usd(nombre, p)
        t.append(f"📋 SL {fmt(p['sl'])} · Objetivo {fmt(p['tp'])} · Riesgo ${riesgo:.2f}"
                 + (" ⚠️" if riesgo > CUENTA * RIESGO_PCT / 100 else ""))
    return "\n".join(t)


def texto(nombre, ev, r, ts, marcos, m, fmt, tf="15m"):
    i = ev["i"]
    if ev["tipo"] == "fin":
        p = ev["plan"]
        que = {"SL": "🛑 TOCÓ EL SL", "OBJETIVO": "🎯 TOCÓ EL OBJETIVO",
               "CANCELADO": "✋ PLAN CANCELADO: la señal se dio la vuelta"}[ev["fin"]]
        return (f"{ETIQUETA} · {nombre} · {tf.upper()}\n{que}\nEra {'COMPRA' if p['d'] == 1 else 'VENTA'} desde {fmt(p['e'])} · "
                f"precio {fmt(ev['precio'])}\n🕒 {_hora(ts)}")
    d = ev["d"]
    if ev["favor"]:
        cab = "🟩🟩🟩 BUY · COMPRA A FAVOR" if d == 1 else "🟥🟥🟥 SELL · VENTA A FAVOR"
    else:
        cab = f"⬜⬜⬜ {'BUY' if d == 1 else 'SELL'} GRIS · en contra de la dirección, SOLO MIRAR"
    partes = [f"{ETIQUETA} · {nombre} · {tf.upper()}\n{cab}\nPrecio: {fmt(ev['precio'])}\n🕒 {_hora(ts)}", _semaforo(r, i),
              _curso(r, i, d, marcos)]
    if ev.get("plan"):
        partes.append(_plan_txt(nombre, ev["plan"], fmt))
    partes += [_mapa_txt(m, fmt), "🧪 Solo demo: en las pruebas este método todavía no ganó."]
    return "\n\n".join(x for x in partes if x)


def _marcos(velas, clave):
    out = {}
    for k, tf in (("1D", "1d"), ("1h", "1h"), ("5m", "5m")):
        try:
            out[k] = marco(velas(clave, tf))
        except Exception as e:  # noqa: BLE001
            print(f"  ! 🤖 3 en 1, {tf}: {e}", flush=True)
            out[k] = None
    return out


def _bajar(velas, clave, tf):
    """Que falle un mercado no frena a los otros."""
    try:
        return velas(clave, tf)
    except Exception as e:  # noqa: BLE001
        print(f"  ! 🤖 3 en 1 · {clave} {tf}: {type(e).__name__}: {str(e)[:120]}", flush=True)
        return None


def resumen(registrar, velas, fmt=str, abierto=lambda m: True):
    """Mensaje de arranque: que está activo y cómo está el semáforo ahora."""
    base = fmt
    t = [f"✅ BOT {ETIQUETA} ACTIVO\nMercados: {', '.join(MERCADOS)}\nTe aviso cada Buy y Sell de {' y '.join(x.upper() for x in TFS)} cuando la vela cierra."]
    for nombre in MERCADOS:
        df = _bajar(velas, registrar(nombre), TF)
        if df is None or len(df) < MIN_VELAS:
            t.append(f"{nombre}: sin datos ahora, sigo intentando.")
            continue
        r = calcular(df)
        fmt = _fmt(nombre, base)
        cerrado = "" if abierto(nombre) else " · mercado cerrado, avisa cuando abra"
        t.append(f"{nombre}: {fmt(float(df['close'].iloc[-1]))}{cerrado}\n{_semaforo(r, len(df) - 1)}")
    return "\n\n".join(t + ["🧪 Solo demo: en las pruebas este método todavía no ganó."])


def _vigila(st, nombre, ahora, enviar, mandar):
    """El silencio no debe engañar: si el mercado está abierto y no llegan velas de 15m, un solo aviso."""
    if "ult" in st and ahora < pd.Timestamp(st["ult"]) + 3 * pd.Timedelta(minutes=MINUTOS):
        st.pop("sin", None)
        st.pop("sin_aviso", None)
        return
    desde = pd.Timestamp(st.setdefault("sin", str(ahora)))
    if SIN_DATOS_MIN and not st.get("sin_aviso") and ahora - desde >= pd.Timedelta(minutes=SIN_DATOS_MIN):
        st["sin_aviso"] = bool(enviar(f"⚠️ SIN DATOS · {nombre.split(' (')[0]}\nLlevo más de {SIN_DATOS_MIN} min sin velas nuevas. "
                                      "Puede ser feriado o una falla.\nMira tu gráfico: por ahora no te puedo avisar de este mercado.", mandar))


def ronda(mem, enviar, mandar, registrar, velas, fmt=str, ahora=None, abierto=lambda m: True, noticia=None, maquina=None):
    """Revisa la última vela cerrada de cada mercado y manda lo nuevo. `enviar(msg, mandar)` devuelve True si salió."""
    if not ACTIVO:
        return 0
    ahora = pd.Timestamp(ahora) if ahora is not None else pd.Timestamp.now(tz="UTC")
    total, memoria = 0, mem.d.setdefault(CLAVE, {})
    for nombre in MERCADOS:
        if not abierto(nombre):
            for k in ("sin", "sin_aviso"):
                memoria.get(nombre, {}).pop(k, None)
            continue
        for tf in TFS:
            st = memoria.setdefault(nombre if tf == TF else f"{nombre}|{tf}", {})
            try:                                              # que falle un mercado no deja a los demás sin revisar
                total += _ronda_tf(st, nombre, registrar(nombre), tf, enviar, mandar, velas, fmt, ahora, noticia, maquina)
            except Exception as e:  # noqa: BLE001
                print(f"  ! 🤖 3 en 1 · {nombre} {tf}: {type(e).__name__}: {str(e)[:160]}", flush=True)
            if tf == TF:
                _vigila(st, nombre, ahora, enviar, mandar)
    return total


def _ronda_tf(st, nombre, clave, tf, enviar, mandar, velas, fmt, ahora, noticia=None, maquina=None):
    paso, total = pd.Timedelta(minutes=MIN_TF[tf]), 0
    if "ult" in st and ahora < pd.Timestamp(st["ult"]) + 2 * paso:
        return 0                                              # todavía no cierra otra vela
    df = _bajar(velas, clave, tf)
    if df is None or len(df) < MIN_VELAS:
        print(f"  ! 🤖 3 en 1 · {nombre} {tf}: sin velas suficientes ({0 if df is None else len(df)})", flush=True)
        return 0
    if "ult" not in st:                                       # primera vez: no manda señales viejas
        st["ult"] = str(df.index[-1])
        return 0
    ult = pd.Timestamp(st["ult"])
    if df.index[-1] <= ult:
        return 0
    r, fmt = calcular(df), _fmt(nombre, fmt)
    marcos = m = lugar = gatillo = bruj = esp = tira = None
    for ev in r["sucesos"]:
        ts = df.index[ev["i"]]
        if ts <= ult:
            continue
        cierre = ts + paso
        if ev["tipo"] == "fin":
            if st.get("plan") != str(df.index[ev["plan"]["i"]]):
                continue                                      # ese plan nunca se avisó
        elif ahora - cierre > pd.Timedelta(minutes=TARDE_MIN):
            print(f"  -> 🤖 3 en 1 · {nombre} {tf}: señal de {ts} vieja, no se manda", flush=True)
            continue
        if ev["tipo"] == "semaforo" and not AVISO_SEMAFORO or ev["tipo"] == "fin" and not AVISO_FIN:
            continue
        k = f"{ts}|{ev['tipo']}"
        if k in st.setdefault("hechos", []):
            continue                                          # ya salió (se reintentaba otro de la misma vela)
        if MENSAJE_CORTO or ev["tipo"] == "semaforo":
            if ev["tipo"] != "fin" and gatillo is None:
                lugar, gatillo = (_bajar(velas, clave, x) for x in CLASE[tf])
                bruj, esp, tira = brujula(velas, clave, tf, r), espacio(df), estirado(df)
            tm = None
            if maquina and ev["tipo"] == "senal":
                try:
                    tm = maquina(nombre, tf, ev["d"], ev["favor"], df.iloc[:ev["i"] + 1], fmt)
                except Exception as e:  # noqa: BLE001
                    print(f"  ! ⏳ {nombre} {tf}: {type(e).__name__}: {str(e)[:120]}", flush=True)
            plan, lectura, freno = tm or (None, None, None)  # con una falla, el mensaje sale igual
            if MENSAJE_MINI and ev["tipo"] == "senal":
                msg = texto_mini(nombre, ev, r, cierre, fmt, lugar, gatillo, tf, bruj, esp, tira, plan, freno)
            else:
                msg = texto_corto(nombre, ev, r, cierre, fmt, lugar, gatillo, tf, bruj, esp, tira, plan)
                msg += f"\n{lectura}" if lectura else ""
            aviso = noticia(nombre) if noticia and ev["tipo"] == "senal" else None
            if aviso:
                msg += f"\n📰 {aviso}"
        else:
            if marcos is None:
                marcos, m = _marcos(velas, clave), mapa(df)
            msg = texto(nombre, ev, r, cierre, marcos, m, fmt, tf)
        if not enviar(msg, mandar):
            return total                                      # falló Telegram: se reintenta en la próxima vuelta
        total += 1
        st["hechos"] = (st["hechos"] + [k])[-20:]
        if ev["tipo"] == "fin":
            st["plan"] = None
        elif ev.get("plan"):
            st["plan"] = str(ts)
    st["ult"] = str(df.index[-1])
    dec = int(r["decision"][-1])
    print(f"  🤖 3 en 1 · {nombre} {tf} {df.index[-1]} · {'COMPRA' if dec == 1 else 'VENTA' if dec == -1 else 'ESPERO'}", flush=True)
    return total


# ─────────────────────────────── entrada: zona de 5m + gatillo de 1m ───────────────────────────────
def buscar_gatillo(d, df5, df1, i, giros=None):
    """¿La vela i de 1m da la entrada? Dirección d (semáforo de 15m), toque de una zona de 5m en los últimos 15 minutos y
    Chandelier de 1m girando a favor. SL detrás de toda la zona + 0,1 ATR de 5m. None si falta algo."""
    h, l, c = (df1[k].to_numpy(float) for k in ("high", "low", "close"))
    g = chandelier(h, l, c) if giros is None else giros
    if not d or i < 1 or g[i] == g[i - 1] or g[i] != d:
        return None
    pisos, techos = zonas(df5)
    des = max(0, i + 1 - TOQUE_MIN)
    colchon = 0.1 * _rma(_tr(*(df5[k].to_numpy(float) for k in ("high", "low", "close"))), 14)[-1]
    if d == 1:
        z = [x for x in pisos if l[des:i + 1].min() <= x[0] and c[i] > x[1]]
    else:
        z = [x for x in techos if h[des:i + 1].max() >= x[1] and c[i] < x[0]]
    if not z:
        return None
    sl = min(x[1] for x in z) - colchon if d == 1 else max(x[0] for x in z) + colchon
    e = float(c[i])
    tramo = l[des:i + 1] if d == 1 else -h[des:i + 1]         # desde el punto más bajo (o alto) de los últimos 15 min
    k = int(tramo.argmin())
    return {"d": int(d), "e": e, "sl": float(sl), "tp": float(e + (e - sl) * RR_GATILLO),
            "mov": float(abs(e - abs(tramo[k]))), "min": int(len(tramo) - 1 - k)}


def _spread_txt(nombre, dist):
    s = SPREAD.get(nombre)
    if s is None:
        return f"Si el spread pasa de {dist * SPREAD_MAX:,.2f}, no entres"
    pct = f"tu spread ({s:,.2f}) es el {100 * s / dist:.0f} % del SL"
    return f"✅ Sirve: {pct}" if s <= dist * SPREAD_MAX else f"❌ Solo mirar: {pct} (máximo {100 * SPREAD_MAX:.0f} %)"


def _tarde_txt(p, fmt):
    """Cuánto se había movido ya el precio al dar el gatillo, comparado con lo que falta al objetivo."""
    if "mov" not in p:
        return ""
    pct = 100 * p["mov"] / (abs(p["tp"] - p["e"]) or 1e-9)
    que = "⏱ A tiempo" if pct <= 33 else "⏱ Un poco tarde" if pct <= 66 else "⏱ Tarde"
    return (f"\n{que}: ya {'subió' if p['d'] == 1 else 'bajó'} {p['mov']:,.2f} en {p['min']} min; "
            f"faltan {abs(p['tp'] - p['e']):,.2f} al objetivo")


def texto_gatillo(nombre, p, cierre, fmt):
    corto, compra = nombre.split(" (")[0], p["d"] == 1
    riesgo = _usd(nombre, p)
    return (f"⚡ ENTRADA {'COMPRA 🟢' if compra else 'VENTA 🔴'} · {corto}\n"
            f"✅ 15m · ✅ {'piso' if compra else 'techo'} en 5m · ✅ gatillo en 1m\n\n"
            f"Entrada: {fmt(p['e'])}\nSL: {fmt(p['sl'])} (a {abs(p['e'] - p['sl']):,.2f})\n"
            f"Objetivo: {fmt(p['tp'])} (a {abs(p['tp'] - p['e']):,.2f})\n"
            f"Riesgo con {LOTE_MIN:g}: ${riesgo:.2f}" + (" ⚠️ alto para tu cuenta" if riesgo > CUENTA * RIESGO_PCT / 100 else "")
            + "\n" + _spread_txt(nombre, abs(p["e"] - p["sl"])) + _tarde_txt(p, fmt)
            + f"\n{cierre.tz_convert('America/Bogota'):%H:%M} · solo demo")


def buscar_zona(d, df5, df1, i):
    """📍 ¿La vela i de 1m está tocando una zona de 5m a favor de d? Devuelve (arriba, abajo, SL) o None."""
    lo, hi, c = (float(df1[k].iloc[i]) for k in ("low", "high", "close"))
    pisos, techos = zonas(df5)
    z = [x for x in pisos if lo <= x[0] and c > x[1]] if d == 1 else [x for x in techos if hi >= x[1] and c < x[0]]
    if not z:
        return None
    colchon = 0.1 * _rma(_tr(*(df5[k].to_numpy(float) for k in ("high", "low", "close"))), 14)[-1]
    sl = min(x[1] for x in z) - colchon if d == 1 else max(x[0] for x in z) + colchon
    return float(z[0][0]), float(z[0][1]), float(sl)


def texto_preparate(nombre, d, zona, c, fmt):
    arriba, abajo, sl = zona
    compra = d == 1
    return (f"📍 PREPÁRATE · {nombre.split(' (')[0]} · {'COMPRA 🟢' if compra else 'VENTA 🔴'}\n"
            f"Tocó el {'piso' if compra else 'techo'} de 5m: {fmt(abajo)} – {fmt(arriba)}\n"
            f"Precio {fmt(c)} · el SL iría en {fmt(sl)}\n"
            f"⏳ Abre el 1m y espera la ⚡. Todavía NO entres")


def ronda_gatillo(mem, enviar, mandar, velas, fmt=str, ahora=None, abierto=lambda m: True):
    """Cada minuto: si el semáforo de 15m está prendido, busca la entrada; si hay una abierta, avisa SL u objetivo.
    Una entrada a la vez por mercado."""
    if not (ACTIVO and AVISO_GATILLO):
        return 0
    ahora = pd.Timestamp(ahora) if ahora is not None else pd.Timestamp.now(tz="UTC")
    todo, total, un_min = mem.d.setdefault(CLAVE + "_gatillo", {}), 0, pd.Timedelta(minutes=1)
    for nombre in MERCADOS:
        if not abierto(nombre):
            continue
        st = todo.setdefault(nombre, {})
        df15 = _bajar(velas, nombre, TF)
        if df15 is None or len(df15) < MIN_VELAS or ahora - df15.index[-1] > pd.Timedelta(minutes=2 * MINUTOS + 5):
            continue                                          # sin 15m al día no hay dirección
        d = int(calcular(df15)["decision"][-1])
        if not d and not st.get("op"):
            continue
        df1 = _bajar(velas, nombre, "1m")
        if df1 is None or len(df1) < 100:
            continue
        ult = pd.Timestamp(st["ult"]) if "ult" in st else df1.index[-1] - un_min
        giros = chandelier(*(df1[k].to_numpy(float) for k in ("high", "low", "close")))
        for i in range(1, len(df1)):
            t = df1.index[i]
            if t <= ult:
                continue
            op = st.get("op")
            if op:
                lo, hi = float(df1["low"].iloc[i]), float(df1["high"].iloc[i])
                sl = lo <= op["sl"] if op["d"] == 1 else hi >= op["sl"]
                tp = hi >= op["tp"] if op["d"] == 1 else lo <= op["tp"]
                if sl or tp:
                    dia = f"{(t + un_min).tz_convert('America/Bogota'):%Y-%m-%d}"
                    cuenta = todo.get("_sl", {}).get(dia, 0) + (1 if sl else 0)
                    msg = (f"{'🛑 TOCÓ EL SL' if sl else '🎯 TOCÓ EL OBJETIVO'} · {nombre.split(' (')[0]}\n"
                           f"Era la ENTRADA {'COMPRA' if op['d'] == 1 else 'VENTA'} desde {fmt(op['e'])}")
                    if sl and cuenta >= 2:
                        msg += f"\n✋ Van {cuenta} SL hoy. Regla de la clase: con 2, paras por hoy."
                    if not enviar(msg, mandar):
                        break
                    todo["_sl"], st["op"] = {dia: cuenta}, None
                    total += 1
            elif d and ahora - (t + un_min) <= pd.Timedelta(minutes=3):
                gira = giros[i] != giros[i - 1] and giros[i] == d
                pausa = "pre" in st and t - pd.Timestamp(st["pre"]) < pd.Timedelta(minutes=PREPARATE_MIN)
                avisa = AVISO_PREPARATE and not gira and giros[i] != d and not pausa      # si el 1m ya giró, ya no es "antes"
                df5 = _bajar(velas, nombre, "5m") if gira or avisa else None
                if df5 is not None and len(df5) < 100:
                    df5 = None
                zona = buscar_zona(d, df5, df1, i) if avisa and df5 is not None else None
                if zona:
                    if not enviar(texto_preparate(nombre, d, zona, float(df1["close"].iloc[i]), fmt), mandar):
                        break
                    st["pre"] = str(t)
                    total += 1
                p = buscar_gatillo(d, df5, df1, i, giros) if gira and df5 is not None else None
                if p:
                    if not enviar(texto_gatillo(nombre, p, t + un_min, fmt), mandar):
                        break
                    st["op"] = p
                    total += 1
            st["ult"] = str(t)
    return total
