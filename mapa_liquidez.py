#!/usr/bin/env python3
"""Mapa de liquidez multimercado y multitemporalidad, para LEER el grafico (no es senal; leccion 26).

Capa A (todos): niveles de stops alrededor del precio, dentro de +-3 ATR de referencia.
  Niveles de marcos superiores (dia, semana, mes anterior; maximo/minimo de Asia y Londres de hoy),
  EQH/EQL en la temporalidad elegida y en la superior (2+ extremos dentro de 0,1 ATR),
  numeros redondos, y barridos recientes. Fuerza 1-3 = tipos distintos que coinciden (tope 3).
  La temporalidad (--tf) cambia las velas, los niveles y el ATR de referencia:
    1m  -> dia anterior + sesiones, EQ 1m y 5m,  ATR 1h
    5m  -> dia anterior + sesiones, EQ 5m y 15m, ATR 1h
    15m -> dia y semana anteriores + sesiones, EQ 15m y 1h, ATR 4h
    1h  -> dia y semana anteriores + sesiones, EQ 1h y 4h, ATR diario   (= modo clasico, sin argumentos)
    4h  -> dia, semana y mes anteriores, EQ 4h y diario, ATR diario
    1d  -> semana y mes anteriores, EQ diario y semanal, ATR semanal
Capa B (cripto: BTC, ETH, SOL, XRP): liquidaciones ESTIMADAS con apalancamiento 10/25/50/100x.
  Principal: Hyperliquid (OI, mark y funding de metaAndAssetCtxs + velas 5m de 24 h); el OI actual
  se reparte por volumen de cada vela (modelo "por volumen"). Respaldo: Kraken Futures (historial de
  OI 5m + ratio largo/corto + velas 5m) con el modelo del preregistro (aumentos de OI).
  En ambos: se borra lo ya cruzado, cubos de 0,1 %, ventana +-3 % en el texto.
  Forex, oro e indices no tienen capa B: son OTC, no hay mapa real de liquidaciones.

Fuentes: Yahoo chart v8 (el diario/semanal se agrega de velas intradia; el cierre diario de
Yahoo en forex esta roto). Solo biblioteca estandar + pandas + numpy.
Uso:
  python3 mapa_liquidez.py                       # modo clasico (1h), igual que antes
  python3 mapa_liquidez.py --tf 5m               # otra temporalidad
  python3 mapa_liquidez.py --tf all --json mapa_datos.json   # todas las tf, JSON para la pagina
"""
import argparse
import json
import math
import sys
import time
import urllib.request
from datetime import datetime, timezone

import numpy as np
import pandas as pd

UA = {"User-Agent": "Mozilla/5.0"}
ATR_N = 14
VENTANA_ATR = 3.0
TOL_EQ = 0.10      # EQH/EQL: extremos dentro de 0,1 ATR
TOL_ZONA = 0.10    # niveles a menos de 0,1 ATR se funden en una zona
VELAS_JSON = 200   # velas por temporalidad que se guardan en el JSON (para dibujar)

# nombre, ticker Yahoo, paso redondo, decimales, convencion de dia ("ny" = cierre 17:00 NY, "utc")
MERCADOS = [
    ("Oro", "GC=F", 25, 1, "ny"),
    ("BTC", "BTC-USD", 1000, 0, "utc"),
    ("ETH", "ETH-USD", 50, 1, "utc"),
    ("SOL", "SOL-USD", 1, 2, "utc"),
    ("XRP", "XRP-USD", 0.01, 4, "utc"),
    ("S&P", "ES=F", 50, 2, "ny"),
    ("Nasdaq", "NQ=F", 250, 2, "ny"),
    ("EUR", "EURUSD=X", 0.0050, 4, "ny"),
    ("GBP", "GBPUSD=X", 0.0050, 4, "ny"),
    ("AUD", "AUDUSD=X", 0.0050, 4, "ny"),
    ("NZD", "NZDUSD=X", 0.0050, 4, "ny"),
]
# capa B: nombre -> (moneda en Hyperliquid, simbolo en Kraken Futures)
CRIPTO = {"BTC": ("BTC", "PF_XBTUSD"), "ETH": ("ETH", "PF_ETHUSD"),
          "SOL": ("SOL", "PF_SOLUSD"), "XRP": ("XRP", "PF_XRPUSD")}
HL_INFO = "https://api.hyperliquid.xyz/info"
KRAKEN = "https://futures.kraken.com"

# Sesiones de hoy (UTC)
ASIA = (0, 7)
LONDRES = (7, 12)

# Configuracion por temporalidad.
#   yahoo: (intervalo, rango) de las velas base     grafico: vela que se dibuja (None = la base)
#   atr: marco del ATR de referencia                eq: [(nombre, fuente, lookback)] (1.o = la tf elegida)
#   niv: niveles de marcos superiores               red: multiplicador del paso redondo
#   barrido_h: horas hacia atras para contar un barrido como reciente
TF_CFG = {
    "1m": {"yahoo": ("1m", "5d"), "grafico": None, "atr": "1h",
           "eq": [("1m", "base", 240), ("5m", "5min", 240)], "niv": ("PD", "SES"), "red": 0.2, "barrido_h": 4},
    "5m": {"yahoo": ("5m", "15d"), "grafico": None, "atr": "1h",
           "eq": [("5m", "base", 240), ("15m", "15min", 240)], "niv": ("PD", "SES"), "red": 0.2, "barrido_h": 8},
    "15m": {"yahoo": ("15m", "30d"), "grafico": None, "atr": "4h",
            "eq": [("15m", "base", 240), ("1H", "1h", 120)], "niv": ("PD", "PW", "SES"), "red": 0.5,
            "barrido_h": 24},
    "1h": {"yahoo": ("1h", "60d"), "grafico": None, "atr": "1d",
           "eq": [("1H", "base", 120), ("4H", "4h", 120)], "niv": ("PD", "PW", "SES"), "red": 1, "barrido_h": 24},
    "4h": {"yahoo": ("1h", "60d"), "grafico": "4h", "atr": "1d",
           "eq": [("4H", "4h", 120), ("1D", "dia", 60)], "niv": ("PD", "PW", "PM"), "red": 1, "barrido_h": 72},
    "1d": {"yahoo": ("1h", "1y"), "grafico": "dia", "atr": "1w",
           "eq": [("1D", "dia", 120), ("1W", "semana", 52)], "niv": ("PW", "PM"), "red": 2, "barrido_h": 168},
}
TF_VALIDAS = list(TF_CFG)
ATR_NOMBRE = {"1h": "1h", "4h": "4h", "1d": "diario", "1w": "semanal"}

# categoria de cada tipo de nivel (la fuerza cuenta categorias distintas)
CATEGORIA = {"PDH": "PD", "PDL": "PD", "PWH": "PW", "PWL": "PW", "PMH": "PM", "PML": "PM",
             "AsiaH": "SES", "AsiaL": "SES", "LonH": "SES", "LonL": "SES", "redondo": "RED"}

AVISO = ("Herramienta visual. El 'iman de liquidez' se midio y no mostro ventaja (leccion 26). "
         "Forex/oro/indices no tienen mapa real de liquidaciones (son OTC): solo zonas de stops por precio.")


def categoria(tipo):
    return "EQ" if tipo.startswith("EQ") else CATEGORIA[tipo]


def etiqueta(tipo, base="1H"):
    """EQ de la tf elegida se muestra como EQH/EQL; el de la superior lleva su marco (EQH4H)."""
    if tipo in ("EQH" + base, "EQL" + base):
        return tipo[:3]
    return tipo


# ----------------------------------------------------------------- utilidades
def get_json(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def post_json(url, cuerpo, timeout=20):
    req = urllib.request.Request(url, data=json.dumps(cuerpo).encode(),
                                 headers={**UA, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def fmt(x, dec):
    """Numero con coma decimal y punto de miles (estilo espanol)."""
    s = f"{x:,.{dec}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt_signed(x, dec=1):
    s = fmt(abs(x), dec)
    return ("+" if x >= 0 else "\u2212") + s


# ----------------------------------------------------------------- datos Yahoo
def velas_yahoo(ticker, intervalo="1h", rango="60d"):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
           f"?interval={intervalo}&range={rango}&includePrePost=true")
    j = get_json(url)["chart"]["result"][0]
    q = j["indicators"]["quote"][0]
    df = pd.DataFrame({"o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"]},
                      index=pd.to_datetime(j["timestamp"], unit="s", utc=True))
    df = df.dropna()
    df = df[(df.h > 0) & (df.l > 0)]
    return df[~df.index.duplicated(keep="last")].sort_index()


def velas_1h(ticker, rango="60d"):
    return velas_yahoo(ticker, "1h", rango)


def clave_dia(idx, conv):
    """Fecha de sesion de cada vela. 'ny': el dia cambia a las 17:00 de Nueva York."""
    if conv == "ny":
        return (idx.tz_convert("America/New_York") + pd.Timedelta(hours=7)).date
    return idx.date


def agregar(df, claves):
    """Agrega velas por clave (dia). Columnas o,h,l,c + ini/fin (primera y ultima vela)."""
    d = df[["o", "h", "l", "c"]].assign(ts=df.index)
    g = d.groupby(list(claves))
    return pd.DataFrame({"o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last(),
                         "ini": g.ts.first(), "fin": g.ts.last()})


def remuestrear(df, regla):
    return df.resample(regla, origin="epoch").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()


def atr_de(marco):
    """ATR simple de 14 velas completas (sin la vela en curso)."""
    d = marco.iloc[:-1]
    pc = d.c.shift(1)
    tr = pd.concat([d.h - d.l, (d.h - pc).abs(), (d.l - pc).abs()], axis=1).max(axis=1)
    return float(tr.iloc[-ATR_N:].mean())


def atr_diario(dia):
    """ATR simple de 14 dias con velas diarias completas (sin el dia en curso)."""
    return atr_de(dia)


def semanal(dia):
    """Velas semanales (ISO, lunes) a partir de las diarias; indice = inicio de la semana."""
    fechas = pd.to_datetime(pd.Series(dia.index))
    iso = fechas.dt.isocalendar()
    claves = (iso.year.astype(int) * 100 + iso.week.astype(int)).values   # 202651 = semana 51 de 2026
    d = dia.reset_index(drop=True)
    g = d.groupby(claves)
    w = pd.DataFrame({"o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last(),
                      "ini": g.ini.first(), "fin": g.fin.last()})
    return w.set_index("ini", drop=False)


# ----------------------------------------------------------------- deteccion
def pivotes(h, l, n=2):
    """Fractales: maximo (minimo) mayor (menor) que las n velas a cada lado."""
    hs, ls = [], []
    H, L = h.values, l.values
    for i in range(n, len(H) - n):
        if H[i] == max(H[i - n:i + n + 1]) and H[i] > max(np.r_[H[i - n:i], H[i + 1:i + n + 1]]):
            hs.append(i)
        if L[i] == min(L[i - n:i + n + 1]) and L[i] < min(np.r_[L[i - n:i], L[i + 1:i + n + 1]]):
            ls.append(i)
    return hs, ls


def iguales(valores, posiciones, tol):
    """Agrupa extremos a menos de `tol` entre si. Devuelve [(nivel_medio, [pos...])] con 2+ miembros."""
    orden = sorted(zip(valores, posiciones))
    grupos, act = [], []
    for v, p in orden:
        if act and v - act[0][0] > tol:
            grupos.append(act)
            act = []
        act.append((v, p))
    if act:
        grupos.append(act)
    return [(float(np.mean([v for v, _ in g])), [p for _, p in g]) for g in grupos if len(g) >= 2]


def detectar_eq(df, atr, nombre, lookback):
    """EQH/EQL en un marco temporal. Devuelve niveles: dict(tipo, precio, t_form, alto)."""
    d = df.iloc[-lookback:]
    hs, ls = pivotes(d.h, d.l)
    out = []
    for vals, pos, tipo, alto in ((d.h.values, hs, "EQH" + nombre, True),
                                  (d.l.values, ls, "EQL" + nombre, False)):
        for nivel, miembros in iguales([vals[i] for i in pos], pos, TOL_EQ * atr):
            ext = max(vals[i] for i in miembros) if alto else min(vals[i] for i in miembros)
            out.append({"tipo": tipo, "precio": ext, "t_form": d.index[max(miembros)], "alto": alto,
                        "posterior": d.iloc[max(miembros) + 1:]})
    return out


def redondos(precio, atr, paso, ventana=VENTANA_ATR):
    lo, hi = precio - ventana * atr, precio + ventana * atr
    k0, k1 = int(np.ceil(lo / paso - 1e-9)), int(np.floor(hi / paso + 1e-9))
    return [round(k * paso, 10) for k in range(k0, k1 + 1)]


def zonas(niveles, precio, atr, base="1H"):
    """Funde niveles cercanos (<0,1 ATR) y puntua por categorias distintas (1-3)."""
    nv = sorted(niveles, key=lambda n: n["precio"])
    grupos, act = [], []
    for n in nv:
        if act and n["precio"] - act[0]["precio"] > TOL_ZONA * atr:   # ancho maximo de zona 0,1 ATR
            grupos.append(act)
            act = []
        act.append(n)
    if act:
        grupos.append(act)
    res = []
    for g in grupos:
        no_red = [n for n in g if n["tipo"] != "redondo"]
        p = np.mean([n["precio"] for n in (no_red or g)])
        cats = {categoria(n["tipo"]) for n in g}
        tipos = []
        for n in g:
            e = etiqueta(n["tipo"], base)
            if e not in tipos:
                tipos.append(e)
        res.append({"precio": float(p), "fuerza": min(3, len(cats)), "tipos": tipos,
                    "d_atr": (p - precio) / atr})
    return res


# ----------------------------------------------------------------- capa A
def analizar(df, tf, conv, ahora, paso):
    """Capa A sobre velas base `df` (o,h,l,c; indice UTC) para la temporalidad `tf`.
    Con tf='1h' reproduce exactamente el mapa clasico."""
    cfg = TF_CFG[tf]
    base = cfg["eq"][0][0]
    precio = float(df.c.iloc[-1])
    claves = clave_dia(df.index, conv)
    dia = agregar(df, claves)
    fechas = pd.to_datetime(pd.Series(dia.index))
    iso = fechas.dt.isocalendar()
    sem_clave = list(zip(iso.year, iso.week))
    mes_clave = list(zip(fechas.dt.year, fechas.dt.month))
    dia_t = dia.set_index("ini", drop=False)          # diarias con indice de tiempo (inicio del dia)

    marcos = {}

    def marco(fuente):
        if fuente not in marcos:
            if fuente == "base":
                marcos[fuente] = df
            elif fuente == "dia":
                marcos[fuente] = dia_t
            elif fuente == "semana":
                marcos[fuente] = semanal(dia)
            else:
                marcos[fuente] = remuestrear(df, fuente)
        return marcos[fuente]

    ref = cfg["atr"]
    atr = {"1h": lambda: atr_de(marco("1h")), "4h": lambda: atr_de(marco("4h")),
           "1d": lambda: atr_diario(dia), "1w": lambda: atr_de(marco("semana"))}[ref]()

    niveles = []
    # dia anterior
    if "PD" in cfg["niv"] and len(dia) >= 2:
        pd_ = dia.iloc[-2]
        claves_arr = np.array(claves)
        post_pd = df[claves_arr == dia.index[-1]]
        niveles += [{"tipo": "PDH", "precio": pd_.h, "alto": True, "posterior": post_pd},
                    {"tipo": "PDL", "precio": pd_.l, "alto": False, "posterior": post_pd}]
    # semana y mes anteriores
    for cod, claves_per in (("PW", sem_clave), ("PM", mes_clave)):
        if cod not in cfg["niv"]:
            continue
        previas = [s for s in dict.fromkeys(claves_per) if s != claves_per[-1]]
        if not previas:
            continue
        w = dia[[s == previas[-1] for s in claves_per]]
        post = df[df.index > w.fin.iloc[-1]]
        niveles += [{"tipo": cod + "H", "precio": w.h.max(), "alto": True, "posterior": post},
                    {"tipo": cod + "L", "precio": w.l.min(), "alto": False, "posterior": post}]
    # sesiones de hoy (UTC)
    if "SES" in cfg["niv"]:
        hoy = ahora.date()
        for etq, (a, b) in (("Asia", ASIA), ("Lon", LONDRES)):
            ses = df[(df.index.date == hoy) & (df.index.hour >= a) & (df.index.hour < b)]
            if len(ses) == 0:
                continue
            post = df[df.index > ses.index[-1]] if ahora.hour >= b else df.iloc[0:0]
            niveles += [{"tipo": etq + "H", "precio": ses.h.max(), "alto": True, "posterior": post},
                        {"tipo": etq + "L", "precio": ses.l.min(), "alto": False, "posterior": post}]
    # EQH/EQL en la tf elegida y en la superior
    for nombre, fuente, lookback in cfg["eq"]:
        niveles += detectar_eq(marco(fuente), atr, nombre, lookback)

    # barridos: nivel de stops cruzado despues de formarse
    t_bar = df.index[-1] - pd.Timedelta(hours=cfg["barrido_h"])
    vivos, barridos = [], []
    for n in niveles:
        post = n.pop("posterior")
        cruz = post[post.h > n["precio"]] if n["alto"] else post[post.l < n["precio"]]
        if len(cruz) == 0:
            vivos.append(n)
        elif cruz.index[0] >= t_bar:
            barridos.append(etiqueta(n["tipo"], base))
        # cruzado antes de la ventana: liquidez ya tomada, se descarta
    vivos += [{"tipo": "redondo", "precio": r, "alto": None}
              for r in redondos(precio, atr, paso * cfg["red"])]
    vivos = [n for n in vivos if abs(n["precio"] - precio) <= VENTANA_ATR * atr]
    zs = zonas(vivos, precio, atr, base)
    arriba = sorted([z for z in zs if z["precio"] > precio], key=lambda z: z["d_atr"])
    abajo = sorted([z for z in zs if z["precio"] < precio], key=lambda z: -z["d_atr"])
    g = cfg["grafico"]
    velas = df if g is None else (dia_t if g == "dia" else marco(g))
    return {"precio": precio, "atr": atr, "atr_tf": ref, "arriba": arriba, "abajo": abajo,
            "barridos": list(dict.fromkeys(barridos)), "ult": df.index[-1], "velas": velas}


def capa_a(nombre, ticker, paso, dec, conv, ahora, tf="1h", cache=None):
    intervalo, rango = TF_CFG[tf]["yahoo"]
    clave = (ticker, intervalo, rango)
    if cache is not None and clave in cache:
        df = cache[clave]
    else:
        df = velas_yahoo(ticker, intervalo, rango)
        if cache is not None:
            cache[clave] = df
    return analizar(df, tf, conv, ahora, paso)


def elegir(lista):
    """La zona de stops mas cercana y, si existe, la mas fuerte mas lejos.
    Un redondo solo (fuerza 1, sin stops) no se muestra: solo suma confluencia."""
    lista = [z for z in lista if z["tipos"] != ["redondo"]]
    if not lista:
        return []
    sel = [lista[0]]
    fuerte = max(lista, key=lambda z: (z["fuerza"], -abs(z["d_atr"])))
    if fuerte is not lista[0] and fuerte["fuerza"] > lista[0]["fuerza"]:
        sel.append(fuerte)
    return sel


def txt_zona(z, dec):
    return (f"{fmt(z['precio'], dec)} {'+'.join(z['tipos'])} "
            f"(fuerza {z['fuerza']}, {fmt_signed(z['d_atr'])} ATR)")


# ----------------------------------------------------------------- capa B (modelos)
LEVS = np.array([10, 25, 50, 100.0])
BIN = np.log(1.001)   # cubos de 0,1 %


def _cubos(lv, wt):
    """Agrupa niveles de liquidacion en cubos logaritmicos de 0,1 %. Devuelve [(centro, volumen)]."""
    if not lv:
        return []
    lv, wt = np.array(lv), np.array(wt)
    b = np.floor(np.log(lv) / BIN).astype(np.int64)
    ub, inv = np.unique(b, return_inverse=True)
    vol = np.bincount(inv, weights=wt)
    centro = np.exp((ub + 0.5) * BIN)
    return list(zip(centro, vol))


def mapa_liquidaciones(oi, ls, kl, ahora_ms=None):
    """Modelo del preregistro (aumentos de OI). oi/ls: listas de dict estilo Binance
    (timestamp, sumOpenInterest / longShortRatio); kl: velas 5m [t, o, h, l, c].
    Devuelve (precio, lista de cubos (centro, volumen))."""
    FIVE = 300_000
    W = 288
    k = pd.DataFrame([[int(r[0]), float(r[2]), float(r[3]), float(r[4])] for r in kl],
                     columns=["t", "h", "l", "c"]).drop_duplicates("t").set_index("t").sort_index()
    oi_s = pd.Series({(int(r["timestamp"]) // FIVE) * FIVE: float(r["sumOpenInterest"]) for r in oi}).sort_index()
    ls_s = pd.Series({(int(r["timestamp"]) // FIVE) * FIVE: float(r["longShortRatio"]) for r in ls}).sort_index()
    oi_s = oi_s[oi_s > 0]
    precio = float(k.c.iloc[-1])
    marcas = oi_s.index[-W:]
    lv, wt = [], []
    for t in marcas:
        prev = t - FIVE
        if prev not in oi_s.index:
            continue
        d = oi_s[t] - oi_s[prev]
        if d <= 0:
            continue
        if prev not in k.index:          # precio en t = cierre de la vela que empieza en t-5m
            continue
        p = k.c[prev]
        r = ls_s.get(t, 1.0)
        la, sa = d * r / (1 + r), d / (1 + r)
        post = k[k.index >= t]            # velas desde la creacion hasta ahora (incluye la vela en curso)
        if len(post) == 0:
            continue
        mn, mx = post.l.min(), post.h.max()
        for L in LEVS:
            ll, sl = p * (1 - 1 / L), p * (1 + 1 / L)
            if ll < mn:
                lv.append(ll); wt.append(la / 4)
            if sl > mx:
                lv.append(sl); wt.append(sa / 4)
    return precio, _cubos(lv, wt)


def mapa_liq_volumen(velas, oi, ratio=1.0, precio=None):
    """Modelo "por volumen" (Hyperliquid solo da el OI actual, sin historial).
    velas: [(t, h, l, c, v)] 5m de las ultimas 24 h. El OI actual se reparte entre las velas en
    proporcion a su volumen; la entrada es el cierre de la vela; largos/cortos segun `ratio`
    (largos/cortos). Cada parte se liquida a 10/25/50/100x (1/4 cada una) y se borra si el precio
    ya cruzo ese nivel despues de la vela. Devuelve (precio, cubos). Replicado en docs/mapa.html."""
    vs = sorted(velas, key=lambda x: x[0])
    if not vs:
        return precio, []
    if precio is None:
        precio = float(vs[-1][3])
    tot = sum(float(x[4]) for x in vs)
    if tot <= 0 or oi <= 0:
        return precio, []
    # minimo / maximo desde cada vela hasta ahora (velas posteriores + precio actual)
    n = len(vs)
    mn_post, mx_post = [0.0] * n, [0.0] * n
    mn, mx = precio, precio
    for i in range(n - 1, -1, -1):
        mn_post[i], mx_post[i] = mn, mx
        mn, mx = min(mn, float(vs[i][2])), max(mx, float(vs[i][1]))
    r = ratio if ratio and ratio > 0 else 1.0
    lv, wt = [], []
    for i, (t, h, l, c, v) in enumerate(vs):
        w = oi * float(v) / tot
        if w <= 0:
            continue
        la, sa = w * r / (1 + r), w / (1 + r)
        p = float(c)
        for L in LEVS:
            ll, sl = p * (1 - 1 / L), p * (1 + 1 / L)
            if ll < mn_post[i]:
                lv.append(ll); wt.append(la / 4)
            if sl > mx_post[i]:
                lv.append(sl); wt.append(sa / 4)
    return precio, _cubos(lv, wt)


# ----------------------------------------------------------------- capa B (fuentes)
def hl_contextos():
    """Hyperliquid metaAndAssetCtxs -> {moneda: {mark, oi, funding}} (oi en monedas)."""
    meta, ctxs = post_json(HL_INFO, {"type": "metaAndAssetCtxs"}, timeout=15)
    out = {}
    for u, c in zip(meta["universe"], ctxs):
        try:
            out[u["name"]] = {"mark": float(c["markPx"]), "oi": float(c["openInterest"]),
                              "funding": float(c["funding"])}
        except (KeyError, TypeError, ValueError):
            continue
    return out


def hl_velas(moneda, intervalo="5m", horas=24, ahora_ms=None):
    ahora_ms = ahora_ms or int(time.time() * 1000)
    j = post_json(HL_INFO, {"type": "candleSnapshot", "req": {
        "coin": moneda, "interval": intervalo, "startTime": ahora_ms - horas * 3_600_000, "endTime": ahora_ms}},
        timeout=15)
    return [(int(x["t"]), float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"])) for x in j]


def kraken_datos(simbolo, ahora_s=None):
    """Kraken Futures: ticker (OI, mark, funding) + historial 24 h (OI 5m, ratio L/S, velas 5m)."""
    ahora_s = ahora_s or int(time.time())
    desde = ahora_s - 86_400 - 600
    tk = [t for t in get_json(KRAKEN + "/derivatives/api/v3/tickers", timeout=15)["tickers"]
          if t.get("symbol") == simbolo]
    if not tk:
        raise ValueError(f"{simbolo} no esta en Kraken")
    tk = tk[0]
    a = "/api/charts/v1/analytics/" + simbolo
    oi_h = get_json(f"{KRAKEN}{a}/open-interest?interval=300&since={desde}", timeout=15)["result"]
    try:
        ls_h = get_json(f"{KRAKEN}{a}/long-short-ratio?interval=300&since={desde}", timeout=15)["result"]
    except Exception:  # noqa: BLE001  (el ratio es opcional: sin el, 1:1)
        ls_h = {"timestamp": [], "data": []}
    velas = get_json(f"{KRAKEN}/api/charts/v1/trade/{simbolo}/5m?from={desde}&to={ahora_s}",
                     timeout=15)["candles"]
    oi = [{"timestamp": int(t) * 1000, "sumOpenInterest": float(d[3])}
          for t, d in zip(oi_h["timestamp"], oi_h["data"])]
    ls = [{"timestamp": int(t) * 1000, "longShortRatio": float(d)}
          for t, d in zip(ls_h["timestamp"], ls_h["data"])]
    kl = [[int(x["time"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"])]
          for x in velas]
    return {"mark": float(tk.get("markPrice") or tk.get("last")), "oi": float(tk.get("openInterest") or 0),
            "funding": tk.get("relativeFundingRate"), "oi_hist": oi, "ls": ls, "kl": kl}


_HL_CACHE = {}


def capa_b_datos(nombre):
    """Liquidaciones estimadas de un cripto. Devuelve dict con fuente, precio, oi, funding, cubos."""
    moneda, simbolo = CRIPTO[nombre]
    errores = []
    try:
        if "ctx" not in _HL_CACHE:
            _HL_CACHE["ctx"] = hl_contextos()
        ctx = _HL_CACHE["ctx"][moneda]
        velas = hl_velas(moneda)
        precio, cubos = mapa_liq_volumen(velas, ctx["oi"], 1.0, precio=ctx["mark"])
        return {"fuente": "Hyperliquid", "modelo": "volumen", "precio": precio, "oi": ctx["oi"],
                "funding": ctx["funding"], "ratio": None, "cubos": cubos}
    except Exception as e:  # noqa: BLE001
        errores.append(f"Hyperliquid: {type(e).__name__} {str(e)[:50]}")
    try:
        k = kraken_datos(simbolo)
        ls = k["ls"]
        if ls:   # el ratio de Kraken puede venir con otra marca de tiempo: se arrastra el ultimo conocido
            serie = sorted((r["timestamp"], r["longShortRatio"]) for r in ls)
            ls, j, ult = [], 0, None
            for r in sorted(k["oi_hist"], key=lambda r: r["timestamp"]):
                while j < len(serie) and serie[j][0] <= r["timestamp"]:
                    ult = serie[j][1]
                    j += 1
                if ult is not None:
                    ls.append({"timestamp": r["timestamp"], "longShortRatio": ult})
        _, cubos = mapa_liquidaciones(k["oi_hist"], ls, k["kl"])
        return {"fuente": "Kraken Futures", "modelo": "aumentos de OI", "precio": k["mark"], "oi": k["oi"],
                "funding": k["funding"], "ratio": ls[-1]["longShortRatio"] if ls else None, "cubos": cubos}
    except Exception as e:  # noqa: BLE001
        errores.append(f"Kraken: {type(e).__name__} {str(e)[:50]}")
    raise RuntimeError("; ".join(errores))


def capa_b(nombre, atr, dec, datos=None):
    """Linea de texto de la capa B. `datos`: resultado ya calculado de capa_b_datos (o la excepcion)."""
    try:
        d = capa_b_datos(nombre) if datos is None else datos
        if isinstance(d, Exception):
            raise d
    except Exception as e:  # noqa: BLE001
        return f"   liquidaciones: NO DISPONIBLE ({str(e)[:110]}); sigue solo la capa A"
    precio, cubos = d["precio"], d["cubos"]
    if not cubos:
        return f"   liquidaciones ({d['fuente']}): sin cumulos en 24 h"
    tot = sum(v for c, v in cubos if abs(c / precio - 1) <= 0.03) or 1.0
    partes = []
    for lado, filtro in (("arriba", lambda c: 0 < c / precio - 1 <= 0.03),
                         ("abajo", lambda c: -0.03 <= c / precio - 1 < 0)):
        top = sorted([(c, v) for c, v in cubos if filtro(c)], key=lambda x: -x[1])[:3]
        s = ", ".join(f"{fmt(c, dec)} ({fmt_signed(100 * (c / precio - 1), 2)} %, "
                      f"{fmt_signed((c - precio) / atr)} ATR, {100 * v / tot:.0f} %)" for c, v in top)
        partes.append(lado + ": " + (s or "\u2014"))
    extra = ""
    if d.get("funding") is not None:
        extra = f", funding {fmt_signed(100 * float(d['funding']), 4)} %/h"
    return (f"   liquidaciones est. ({d['fuente']} {fmt(precio, dec)}{extra}, \u00b13 %) \u00b7 "
            + " \u00b7 ".join(partes))


# ----------------------------------------------------------------- JSON
def _num(x, dec):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return None
    return round(float(x), dec)


def resultado_json(r, dec):
    """Resultado de capa A -> dict serializable (zonas, barridos y ultimas velas)."""
    elegidas = {id(z) for lado in ("arriba", "abajo") for z in elegir(r[lado])}
    zs = []
    for lado in ("arriba", "abajo"):
        for z in r[lado]:
            zs.append({"precio": _num(z["precio"], dec + 2), "fuerza": int(z["fuerza"]), "tipos": z["tipos"],
                       "d_atr": _num(z["d_atr"], 2), "lado": lado, "destacada": id(z) in elegidas})
    v = r["velas"].iloc[-VELAS_JSON:]
    velas = [[int(t.timestamp()), _num(o, dec + 2), _num(h, dec + 2), _num(l, dec + 2), _num(c, dec + 2)]
             for t, o, h, l, c in zip(v.index, v.o, v.h, v.l, v.c)]
    return {"precio": _num(r["precio"], dec + 2), "atr": _num(r["atr"], dec + 3), "atr_tf": r["atr_tf"],
            "ult": r["ult"].isoformat(), "zonas": zs, "barridos": r["barridos"], "velas": velas}


def liq_json(d, dec, rango=0.12):
    """Capa B -> dict: cubos dentro de +-12 % en % del total de esa ventana."""
    precio = d["precio"]
    cub = [(c, v) for c, v in d["cubos"] if abs(c / precio - 1) <= rango]
    tot = sum(v for _, v in cub) or 1.0
    return {"fuente": d["fuente"], "modelo": d["modelo"], "precio": _num(precio, dec + 2),
            "oi": _num(d["oi"], 2), "funding": _num(d["funding"], 8) if d.get("funding") is not None else None,
            "ratio": d.get("ratio"),
            "cubos": [[_num(c, dec + 2), round(100 * v / tot, 3)] for c, v in cub]}


# ----------------------------------------------------------------- main
def linea_texto(nombre, r, dec, ahora, horas_barrido=24):
    edad = (ahora - r["ult"].to_pydatetime()).total_seconds() / 3600
    linea = [f"{nombre} {fmt(r['precio'], dec)}"]
    for lado in ("arriba", "abajo"):
        sel = elegir(r[lado])
        linea.append(f"{lado}: " + (" / ".join(txt_zona(z, dec) for z in sel) if sel else "\u2014"))
    linea.append(f"barrido {horas_barrido}h: " + (", ".join(r["barridos"]) if r["barridos"] else "ninguno"))
    if edad > 3:
        linea.append(f"(ultima vela hace {edad:.0f} h, mercado cerrado)")
    return " \u00b7 ".join(linea)


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Mapa de liquidez (zonas de stops + liquidaciones estimadas).")
    ap.add_argument("--tf", default=None,
                    help="temporalidad: 1m,5m,15m,1h,4h,1d, varias separadas por coma, o 'all' (por defecto 1h)")
    ap.add_argument("--json", metavar="RUTA", default=None, help="escribe un JSON con todos los mercados y tf")
    ap.add_argument("--mercados", default=None, help="filtra mercados, p. ej. 'BTC,EUR' (por defecto todos)")
    a = ap.parse_args(argv)
    if a.tf is None:
        a.tfs = ["1h"]
    elif a.tf.strip().lower() == "all":
        a.tfs = list(TF_VALIDAS)
    else:
        a.tfs = [t.strip() for t in a.tf.split(",") if t.strip()]
        malas = [t for t in a.tfs if t not in TF_CFG]
        if malas:
            ap.error(f"temporalidad no valida: {', '.join(malas)} (usa {', '.join(TF_VALIDAS)} o all)")
    return a


def main(argv=None):
    a = parse_args(sys.argv[1:] if argv is None else argv)
    clasico = a.tf is None
    ahora = datetime.now(timezone.utc)
    mercados = MERCADOS
    if a.mercados:
        pedidos = {s.strip().lower() for s in a.mercados.split(",")}
        mercados = [m for m in MERCADOS if m[0].lower() in pedidos]
    cache, liq, salida = {}, {}, {}
    for i_tf, tf in enumerate(a.tfs):
        if clasico:
            print(f"MAPA DE LIQUIDEZ \u00b7 {ahora:%Y-%m-%d %H:%M} UTC")
            print("(zonas dentro de \u00b13 ATR diario; fuerza = tipos que coinciden, 1-3)")
        else:
            if i_tf:
                print()
            print(f"MAPA DE LIQUIDEZ \u00b7 tf {tf} \u00b7 {ahora:%Y-%m-%d %H:%M} UTC")
            print(f"(zonas dentro de \u00b13 ATR {ATR_NOMBRE[TF_CFG[tf]['atr']]}; "
                  "fuerza = tipos que coinciden, 1-3)")
        for nombre, tk, paso, dec, conv in mercados:
            m = salida.setdefault(nombre, {"nombre": nombre, "ticker": tk, "dec": dec,
                                           "tipo": "cripto" if nombre in CRIPTO else "otc", "tf": {}})
            try:
                r = capa_a(nombre, tk, paso, dec, conv, ahora, tf=tf, cache=cache)
                m["tf"][tf] = resultado_json(r, dec)
            except Exception as e:  # noqa: BLE001
                print(f"{nombre}: error ({type(e).__name__}: {str(e)[:60]})")
                m["tf"][tf] = {"error": f"{type(e).__name__}: {str(e)[:80]}"}
                continue
            print(linea_texto(nombre, r, dec, ahora, TF_CFG[tf]["barrido_h"]))
            if nombre in CRIPTO and nombre not in liq:
                try:
                    liq[nombre] = capa_b_datos(nombre)
                except Exception as e:  # noqa: BLE001
                    liq[nombre] = e
                print(capa_b(nombre, r["atr"], dec, liq[nombre]))
            time.sleep(0.3)
    print("Mapa para leer, no es se\u00f1al (lecci\u00f3n 26)")
    if a.json:
        for nombre, d in liq.items():
            dec = salida[nombre]["dec"]
            salida[nombre]["liq"] = ({"error": str(d)[:160]} if isinstance(d, Exception) else liq_json(d, dec))
        doc = {"version": 1, "generado": ahora.isoformat(timespec="seconds"), "tfs": a.tfs, "aviso": AVISO,
               "mercados": salida}
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        print(f"JSON escrito en {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
