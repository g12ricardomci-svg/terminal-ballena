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

Uso:  python ballena_analista.py            -> imprime la lectura (no envia nada)
      python ballena_analista.py --enviar   -> la manda al Telegram de la Ballena Dorada
Herramienta educativa, no es asesoria financiera.
"""
import argparse
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

import ballena_dorada as bd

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
}
EXTERNOS = {"VIX": "^VIX", "DXY": "DX-Y.NYB", "BONO10": "^TNX", "NAS": "NQ=F"}
# cada impulsor: (clave, signo esperado: +1 el mercado sube cuando sube el impulsor, -1 al reves, nombre)
IMPULSORES = {
    "oro": [("DXY", -1, "Dólar (DXY)"), ("BONO10", -1, "Bono 10 años"), ("VIX", +1, "VIX (miedo)")],
    "indice": [("VIX", -1, "VIX (miedo)"), ("BONO10", -1, "Bono 10 años"), ("DXY", -1, "Dólar (DXY)")],
    "cripto": [("NAS", +1, "NASDAQ"), ("DXY", -1, "Dólar (DXY)"), ("VIX", -1, "VIX (miedo)")],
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
        cambio = float(c.iloc[-1] - c.iloc[-6]) if clave == "BONO10" else float(100 * (c.iloc[-1] / c.iloc[-6] - 1))
        ri = (c.diff() if clave == "BONO10" else np.log(c).diff())
        ri.index = ri.index.tz_convert(NY).normalize().tz_localize(None) if ri.index.tz is not None else ri.index.normalize()
        ri = ri.groupby(level=0).last()
        j = pd.concat([rm, ri], axis=1, join="inner").dropna().iloc[-60:]
        corr = float(j.iloc[:, 0].corr(j.iloc[:, 1])) if len(j) > 20 else 0.0
        umbral = 0.03 if clave == "BONO10" else 0.5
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
def sesgo(tend, inter, mod, reg):
    votos = []                                          # (direccion, peso)
    for tf, peso in (("1D", 2.0), ("4H", 1.5), ("1H", 1.0)):
        votos.append((tend["tf"].get(tf, 0), peso))
    for m in (tend["mom20"], tend["mom60"]):
        votos.append((int(np.sign(m)) if abs(m) >= 0.5 else 0, 1.0))
    for x in inter:
        votos.append((x["favorece"], 0.75))
    if mod["ventaja"] and abs(mod["prob"] - 0.5) >= 0.03:
        votos.append((1 if mod["prob"] > 0.5 else -1, 2.0))
    if tend["z4h"] >= 2:
        votos.append((-1, 1.0 if reg["tipo"] != "TENDENCIA" else 0.5))
    elif tend["z4h"] <= -2:
        votos.append((1, 1.0 if reg["tipo"] != "TENDENCIA" else 0.5))
    total = sum(p for _, p in votos)
    score = 100 * sum(d * p for d, p in votos) / total if total else 0.0
    con = [d for d, _ in votos if d != 0]
    acuerdo = sum(1 for d in con if d == np.sign(score)) if score else 0
    etiqueta = ("ALCISTA FUERTE 🟢🟢" if score >= 50 else "ALCISTA 🟢" if score >= 20 else
                "BAJISTA FUERTE 🔴🔴" if score <= -50 else "BAJISTA 🔴" if score <= -20 else "NEUTRAL ⚪")
    return {"score": score, "etiqueta": etiqueta, "dir": int(np.sign(score)) if abs(score) >= 20 else 0,
            "acuerdo": acuerdo, "votos": len(con)}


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


def leer(nombre, h1, diario, ext, familia):
    reg, vol = regimen(h1), volatilidad(h1)
    tend = tendencias(h1, diario)
    inter = intermercado(familia, diario, ext)
    mod = modelo(h1)
    s = sesgo(tend, inter, mod, reg)
    niv = niveles(h1)
    return {"nombre": nombre, "familia": familia, "vela": h1.index[-1], "reg": reg, "vol": vol, "tend": tend,
            "inter": inter, "hora": estacionalidad(h1), "mod": mod, "sesgo": s, "niv": niv,
            "escenarios": escenarios(niv, s), "estrategia": estrategia_que_encaja(reg, vol, s)}


# ----------------------------------------------------------------- MENSAJE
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
                f"{x['nivel']:.2f}%" if x["clave"] == "BONO10" else f(x["nivel"]))
            cam = f"{x['cambio']:+.2f}" if x["clave"] == "BONO10" else f"{x['cambio']:+.1f}%"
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


def cargar_externos():
    return {k: _diario(t) for k, t in EXTERNOS.items()}


def cargar(nombre):
    ref, yf_t, ex, familia = MERCADOS[nombre]
    clave = ref or nombre
    if clave not in bd.MERCADOS:
        bd.MERCADOS[clave] = {"tipo": familia, "yf": yf_t, **({"ccxt": ex} if ex else {})}
    h1 = bd.solo_cerradas(bd.historial(clave, "1h"), "1h")
    return h1, _diario(yf_t)


def toca_enviar(ahora=None, horas=(2, 8)):
    """Lectura antes de Londres (02:45 NY) y antes de Nueva York (08:45 NY), de lunes a viernes."""
    n = bd._ny(ahora)
    return n.weekday() < 5 and n.hour in horas


def main():
    ap = argparse.ArgumentParser(description="Ballena Analista: lectura de mercado al estilo cuantitativo")
    ap.add_argument("--enviar", action="store_true", help="manda la lectura al Telegram de la Ballena Dorada")
    ap.add_argument("--programado", action="store_true", help="solo envia en los horarios de lectura (02 y 08 NY)")
    ap.add_argument("--mercados", default="", help="lista separada por comas (por defecto todos)")
    a = ap.parse_args()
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
            msg = texto(leer(nombre, h1, diario, ext, MERCADOS[nombre][3]))
        except Exception as e:
            print(f"{nombre}: ERROR {type(e).__name__}: {e}", flush=True)
            continue
        print("\n" + msg, flush=True)
        if a.enviar:
            ok, r = bd.enviar_telegram(msg)
            print(f"  -> Telegram: {'OK' if ok else r}", flush=True)


if __name__ == "__main__":
    main()
