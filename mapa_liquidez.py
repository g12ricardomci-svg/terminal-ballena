#!/usr/bin/env python3
"""Mapa de liquidez de 9 mercados, para LEER el grafico (no es senal; leccion 26).

Capa A (los 9): niveles de stops alrededor del precio, dentro de +-3 ATR diario.
  PDH/PDL, PWH/PWL, maximo/minimo de Asia y Londres de hoy, EQH/EQL en 1H y 4H
  (2+ extremos dentro de 0,1 ATR), numeros redondos, y barridos de las ultimas 24 h.
  Fuerza 1-3 = numero de tipos distintos que coinciden en la zona (tope 3).
Capa B (BTC, ETH): liquidaciones estimadas en vivo desde fapi.binance.com con el
  mismo modelo del preregistro del iman (10/25/50/100x, reparto por ratio largo/corto,
  24 h acumuladas, se borra lo ya cruzado, cubos de 0,1 %, ventana +-3 %).

Fuentes: Yahoo chart v8 1H (el diario/semanal se agrega de 1H; el cierre diario de
Yahoo en forex esta roto). Solo biblioteca estandar + pandas + numpy.
Uso: python3 mapa_liquidez.py
"""
import json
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

# nombre, ticker Yahoo, paso redondo, decimales, convencion de dia ("ny" = cierre 17:00 NY, "utc")
MERCADOS = [
    ("Oro", "GC=F", 25, 1, "ny"),
    ("BTC", "BTC-USD", 1000, 0, "utc"),
    ("ETH", "ETH-USD", 50, 1, "utc"),
    ("S&P", "ES=F", 50, 2, "ny"),
    ("Nasdaq", "NQ=F", 250, 2, "ny"),
    ("EUR", "EURUSD=X", 0.0050, 4, "ny"),
    ("GBP", "GBPUSD=X", 0.0050, 4, "ny"),
    ("AUD", "AUDUSD=X", 0.0050, 4, "ny"),
    ("NZD", "NZDUSD=X", 0.0050, 4, "ny"),
]
BINANCE = {"BTC": "BTCUSDT", "ETH": "ETHUSDT"}

# Sesiones de hoy (UTC)
ASIA = (0, 7)
LONDRES = (7, 12)

# categoria de cada tipo de nivel (la fuerza cuenta categorias distintas)
CATEGORIA = {"PDH": "PD", "PDL": "PD", "PWH": "PW", "PWL": "PW",
             "AsiaH": "SES", "AsiaL": "SES", "LonH": "SES", "LonL": "SES",
             "EQH1H": "EQ", "EQL1H": "EQ", "EQH4H": "EQ", "EQL4H": "EQ", "redondo": "RED"}
ETIQUETA = {"EQH1H": "EQH", "EQH4H": "EQH4H", "EQL1H": "EQL", "EQL4H": "EQL4H",
            "AsiaH": "AsiaH", "AsiaL": "AsiaL", "LonH": "LonH", "LonL": "LonL"}


# ----------------------------------------------------------------- utilidades
def get_json(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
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
def velas_1h(ticker, rango="60d"):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
           f"?interval=1h&range={rango}&includePrePost=true")
    j = get_json(url)["chart"]["result"][0]
    q = j["indicators"]["quote"][0]
    df = pd.DataFrame({"o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"]},
                      index=pd.to_datetime(j["timestamp"], unit="s", utc=True))
    df = df.dropna()
    df = df[(df.h > 0) & (df.l > 0)]
    return df[~df.index.duplicated(keep="last")].sort_index()


def clave_dia(idx, conv):
    """Fecha de sesion de cada vela. 'ny': el dia cambia a las 17:00 de Nueva York."""
    if conv == "ny":
        return (idx.tz_convert("America/New_York") + pd.Timedelta(hours=7)).date
    return idx.date


def agregar(df, claves):
    g = df.groupby(claves)
    return pd.DataFrame({"o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last(),
                         "fin": g.apply(lambda x: x.index[-1])})


def atr_diario(dia):
    """ATR simple de 14 dias con velas diarias completas (sin el dia en curso)."""
    d = dia.iloc[:-1]
    pc = d.c.shift(1)
    tr = pd.concat([d.h - d.l, (d.h - pc).abs(), (d.l - pc).abs()], axis=1).max(axis=1)
    return float(tr.iloc[-ATR_N:].mean())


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


def zonas(niveles, precio, atr):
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
        cats = {CATEGORIA[n["tipo"]] for n in g}
        tipos = []
        for n in g:
            e = ETIQUETA.get(n["tipo"], n["tipo"])
            if e not in tipos:
                tipos.append(e)
        res.append({"precio": float(p), "fuerza": min(3, len(cats)), "tipos": tipos,
                    "d_atr": (p - precio) / atr})
    return res


# ----------------------------------------------------------------- capa A
def capa_a(nombre, ticker, paso, dec, conv, ahora):
    df = velas_1h(ticker)
    precio = float(df.c.iloc[-1])
    claves = clave_dia(df.index, conv)
    dia = agregar(df, claves)
    atr = atr_diario(dia)
    fechas = pd.to_datetime(pd.Series(dia.index))
    iso = fechas.dt.isocalendar()
    sem_clave = list(zip(iso.year, iso.week))
    dia["semana"] = sem_clave
    sem_hoy = sem_clave[-1]
    semanas = [s for s in dict.fromkeys(sem_clave) if s != sem_hoy]

    niveles = []
    # dia anterior y semana anterior
    pd_ = dia.iloc[-2]
    claves_arr = np.array(claves)
    post_pd = df[claves_arr == dia.index[-1]]
    niveles += [{"tipo": "PDH", "precio": pd_.h, "alto": True, "posterior": post_pd},
                {"tipo": "PDL", "precio": pd_.l, "alto": False, "posterior": post_pd}]
    if semanas:
        w = dia[[s == semanas[-1] for s in dia["semana"]]]
        post_pw = df[df.index > w.fin.iloc[-1]]
        niveles += [{"tipo": "PWH", "precio": w.h.max(), "alto": True, "posterior": post_pw},
                    {"tipo": "PWL", "precio": w.l.min(), "alto": False, "posterior": post_pw}]
    # sesiones de hoy (UTC)
    hoy = ahora.date()
    for etq, (a, b) in (("Asia", ASIA), ("Lon", LONDRES)):
        ses = df[(df.index.date == hoy) & (df.index.hour >= a) & (df.index.hour < b)]
        if len(ses) == 0:
            continue
        post = df[df.index > ses.index[-1]] if ahora.hour >= b else df.iloc[0:0]
        niveles += [{"tipo": etq + "H", "precio": ses.h.max(), "alto": True, "posterior": post},
                    {"tipo": etq + "L", "precio": ses.l.min(), "alto": False, "posterior": post}]
    # EQH/EQL en 1H (5 dias) y 4H (20 dias)
    niveles += detectar_eq(df, atr, "1H", 120)
    h4 = df.resample("4h", origin="epoch").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
    niveles += detectar_eq(h4, atr, "4H", 120)

    # barridos: nivel de stops cruzado despues de formarse
    t24 = df.index[-1] - pd.Timedelta(hours=24)
    vivos, barridos = [], []
    for n in niveles:
        post = n.pop("posterior")
        cruz = post[post.h > n["precio"]] if n["alto"] else post[post.l < n["precio"]]
        if len(cruz) == 0:
            vivos.append(n)
        elif cruz.index[0] >= t24:
            barridos.append(ETIQUETA.get(n["tipo"], n["tipo"]).replace("1H", ""))
        # cruzado hace mas de 24 h: liquidez ya tomada, se descarta
    vivos += [{"tipo": "redondo", "precio": r, "alto": None} for r in redondos(precio, atr, paso)]
    vivos = [n for n in vivos if abs(n["precio"] - precio) <= VENTANA_ATR * atr]
    zs = zonas(vivos, precio, atr)
    arriba = sorted([z for z in zs if z["precio"] > precio], key=lambda z: z["d_atr"])
    abajo = sorted([z for z in zs if z["precio"] < precio], key=lambda z: -z["d_atr"])
    return {"precio": precio, "atr": atr, "arriba": arriba, "abajo": abajo,
            "barridos": list(dict.fromkeys(barridos)), "ult": df.index[-1]}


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


# ----------------------------------------------------------------- capa B
def fapi(path):
    return get_json("https://fapi.binance.com" + path, timeout=15)


def mapa_liquidaciones(oi, ls, kl, ahora_ms=None):
    """Modelo del preregistro. oi/ls: listas de dict de Binance; kl: klines 5m.
    Devuelve (precio, lista de cubos (centro, volumen))."""
    FIVE = 300_000
    W = 288
    LEVS = np.array([10, 25, 50, 100.0])
    BIN = np.log(1.001)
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
    if not lv:
        return precio, []
    lv, wt = np.array(lv), np.array(wt)
    b = np.floor(np.log(lv) / BIN).astype(np.int64)
    ub, inv = np.unique(b, return_inverse=True)
    vol = np.bincount(inv, weights=wt)
    centro = np.exp((ub + 0.5) * BIN)
    return precio, list(zip(centro, vol))


def capa_b(nombre, atr, dec):
    sym = BINANCE[nombre]
    try:
        oi = fapi(f"/futures/data/openInterestHist?symbol={sym}&period=5m&limit=500")
        ls = fapi(f"/futures/data/globalLongShortAccountRatio?symbol={sym}&period=5m&limit=500")
        kl = fapi(f"/fapi/v1/klines?symbol={sym}&interval=5m&limit=500")
        if not (isinstance(oi, list) and isinstance(ls, list) and isinstance(kl, list)):
            raise ValueError(str(oi)[:80])
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        if "451" in msg:
            msg = "HTTP 451, Binance bloquea esta ubicacion"
        return f"   liquidaciones (fapi): NO DISPONIBLE ({msg[:70]}); sigue solo la capa A"
    precio, cubos = mapa_liquidaciones(oi, ls, kl)
    if not cubos:
        return "   liquidaciones (fapi): sin cumulos en 24 h"
    tot = sum(v for c, v in cubos if abs(c / precio - 1) <= 0.03) or 1.0
    partes = []
    for lado, filtro in (("arriba", lambda c: 0 < c / precio - 1 <= 0.03),
                         ("abajo", lambda c: -0.03 <= c / precio - 1 < 0)):
        top = sorted([(c, v) for c, v in cubos if filtro(c)], key=lambda x: -x[1])[:3]
        s = ", ".join(f"{fmt(c, dec)} ({fmt_signed(100 * (c / precio - 1), 2)} %, "
                      f"{fmt_signed((c - precio) / atr)} ATR, {100 * v / tot:.0f} %)" for c, v in top)
        partes.append(lado + ": " + (s or "\u2014"))
    return "   liquidaciones est. (Binance " + fmt(precio, dec) + ", \u00b13 %) \u00b7 " + " \u00b7 ".join(partes)


# ----------------------------------------------------------------- main
def main():
    ahora = datetime.now(timezone.utc)
    print(f"MAPA DE LIQUIDEZ \u00b7 {ahora:%Y-%m-%d %H:%M} UTC")
    print("(zonas dentro de \u00b13 ATR diario; fuerza = tipos que coinciden, 1-3)")
    for nombre, tk, paso, dec, conv in MERCADOS:
        try:
            r = capa_a(nombre, tk, paso, dec, conv, ahora)
        except Exception as e:  # noqa: BLE001
            print(f"{nombre}: error ({type(e).__name__}: {str(e)[:60]})")
            continue
        edad = (ahora - r["ult"].to_pydatetime()).total_seconds() / 3600
        linea = [f"{nombre} {fmt(r['precio'], dec)}"]
        for lado in ("arriba", "abajo"):
            sel = elegir(r[lado])
            linea.append(f"{lado}: " + (" / ".join(txt_zona(z, dec) for z in sel) if sel else "\u2014"))
        linea.append("barrido 24h: " + (", ".join(r["barridos"]) if r["barridos"] else "ninguno"))
        if edad > 3:
            linea.append(f"(ultima vela hace {edad:.0f} h, mercado cerrado)")
        print(" \u00b7 ".join(linea))
        if nombre in BINANCE:
            print(capa_b(nombre, r["atr"], dec))
        time.sleep(0.3)
    print("Mapa para leer, no es se\u00f1al (lecci\u00f3n 26)")


if __name__ == "__main__":
    sys.exit(main())
