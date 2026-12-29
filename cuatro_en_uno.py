# -*- coding: utf-8 -*-
"""🤖 BOT 4 EN 1 (pedido 29-dic-2026: "apaga todo en el bot y deja solo este cuatro en uno, que nos lleguen las señales").
Mismas flechas que el indicador "Cuatro en Uno PRO v1.0" de TradingView, en velas CERRADAS (escrito aquí desde cero):
  · Tendencia: cierre y EMA 20 del mismo lado de la EMA 200. Alcista: solo compras. Bajista: solo ventas. Si no, nada.
  · Flecha: el precio toca un order block (última vela contraria antes de un impulso de 1 ATR que rompe un giro 5/5) y una
    vela cierra otra vez fuera, a favor. Una sola flecha por zona; se guardan las 8 zonas más nuevas.
  · Estrellas, una por cada ayuda: Chandelier a favor, EMA 9/20 a favor y bloque de volumen del mismo lado en la zona.
  · Plan: SL detrás de la zona y de la vela + 0,1 ATR · objetivo 2 veces el riesgo.
  · Máquina del Tiempo: casos pasados del mismo lado y 10.000 escenarios. Solo decide la frase final.
Ideas de: ORDER BLOCKS (nico66fx), Chandelier Exit (everget), 3 EMA (Jesus Mercado), Order Block Detector (LuxAlgo).

AVISO: todavía no hay prueba de que gane. Solo demo. Apagar: ACTIVO = False.
"""
import sys

import numpy as np
import pandas as pd

import maquina_tiempo as mt
import tres_en_uno as t3

ACTIVO = True
MERCADOS = list(t3.MERCADOS)
TFS = ["15m", "1h"]
CLAVE, ETIQUETA = "cuatro_en_uno", "4 EN 1"
PIV, ATRAS, IMPULSO, MAX_ZONAS, RR = 5, 14, 1.0, 8, 2.0
VOL_PIV = 5
DESDE = 250                     # las primeras velas solo sirven para calentar la EMA 200


def calcular(df):
    """Lista de flechas: {i, d, estrellas, falta, e, sl, tp, atr}. Cada vela usa solo lo que ya se sabía en ella."""
    o, h, l, c, v = (df[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    v = np.nan_to_num(v)
    tr = t3._tr(h, l, c)
    a14, atr = pd.Series(tr).rolling(14).mean().to_numpy(), t3._rma(tr, 14)
    e9, e20, e200 = t3._ema(c, 9), t3._ema(c, 20), t3._ema(c, 200)
    ce = t3.chandelier(h, l, c)
    tend = np.where((c > e200) & (e20 > e200), 1, np.where((c < e200) & (e20 < e200), -1, 0))
    hh, ll = t3._max(h, VOL_PIV), t3._min(l, VOL_PIV)
    zonas, vol, lado_vol = [], {1: [], -1: []}, 0
    nivel, ultima, out = {1: None, -1: None}, {1: -1, -1: -1}, []
    for i in range(14, len(c)):
        # Bloques de volumen: el pico de volumen de hace 5 velas, del lado en que giró el precio
        j = i - VOL_PIV
        lado_vol = -1 if h[j] > hh[i] else 1 if l[j] < ll[i] else lado_vol
        if t3._pivote(v, i, VOL_PIV):
            mitad = (h[j] + l[j]) / 2
            if lado_vol == 1:
                vol[1].append((mitad, l[j]))
            else:
                vol[-1].append((h[j], mitad))
        vol[1] = [q for q in vol[1] if ll[i] >= q[1]]
        vol[-1] = [q for q in vol[-1] if hh[i] <= q[0]]
        # Zonas que ya existen, de la más nueva a la más vieja
        colchon, nuevas = 0.1 * a14[i], {}
        for z in zonas[::-1]:
            d, top, bot = z["d"], z["top"], z["bot"]
            toca = l[i] <= top if d == 1 else h[i] >= bot
            rota = cumplio = False
            if z["sl"] is None and toca:
                ent = min(o[i], top) if d == 1 else max(o[i], bot)
                z["sl"] = bot - colchon if d == 1 else top + colchon
                z["tp"] = ent + 2 * (ent - z["sl"])
                rota = (ent - z["sl"]) * d <= 0 or (l[i] <= z["sl"] if d == 1 else h[i] >= z["sl"])
            elif z["sl"] is not None:
                rota = l[i] <= z["sl"] if d == 1 else h[i] >= z["sl"]
                cumplio = not rota and (h[i] >= z["tp"] if d == 1 else l[i] <= z["tp"])
            fuera = c[i] > top and c[i] > o[i] if d == 1 else c[i] < bot and c[i] < o[i]
            if not rota and not z["dio"] and toca and fuera:
                z["dio"] = True
                if tend[i] == d and d not in nuevas:
                    sl = min(bot, l[i]) - colchon if d == 1 else max(top, h[i]) + colchon
                    nuevas[d] = (float(sl), any(q[0] >= bot and q[1] <= top for q in vol[d]))
            z["fuera"] = rota or cumplio
        zonas = [z for z in zonas if not z["fuera"]]
        # Giros confirmados y rotura con cierre: la última vela contraria es la zona nueva
        for d, x in ((1, h), (-1, l)):
            p = t3._pivote(x, i, PIV, d == 1)
            nivel[d] = p if p is not None else nivel[d]
        for d in (-1, 1):
            if nivel[d] is None or not (c[i] > nivel[d] if d == 1 else c[i] < nivel[d]):
                continue
            nivel[d] = None
            k = next((k for k in range(i - 1, max(i - ATRAS, 0) - 1, -1) if (c[k] - o[k]) * d < 0), None)
            if k is not None and abs(c[i] - c[k]) > IMPULSO * a14[i] and k != ultima[d]:
                ultima[d] = k
                zonas.append({"d": d, "top": h[k], "bot": l[k], "sl": None, "tp": None, "dio": False, "fuera": False})
        zonas = zonas[-MAX_ZONAS:]
        if len(nuevas) == 1 and i >= DESDE:
            (d, (sl, con_vol)), = nuevas.items()
            if (c[i] - sl) * d > 0:
                falta = [n for n, ok in (("Chandelier", ce[i] == d), ("EMA 9/20", (e9[i] - e20[i]) * d > 0), ("volumen", con_vol)) if not ok]
                e = float(c[i])
                out.append({"i": i, "d": d, "estrellas": 3 - len(falta), "falta": falta, "e": e, "sl": sl,
                            "tp": e + (e - sl) * RR, "atr": float(atr[i])})
    return out


def casos(df):
    """Las flechas pasadas con su final real (1 objetivo, -1 SL, 0 abierta) y sus 10 pedazos de 6 velas, en ATR."""
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    out, n = [], mt.VELAS
    for s in calcular(df):
        i, d, a = s["i"], s["d"], s["atr"]
        malo = l[i + 1:] <= s["sl"] if d == 1 else h[i + 1:] >= s["sl"]
        bueno = h[i + 1:] >= s["tp"] if d == 1 else l[i + 1:] <= s["tp"]
        m = int(malo.argmax()) if malo.any() else None
        b = int(bueno.argmax()) if bueno.any() else None
        res = 0 if m is None and b is None else -1 if b is None or (m is not None and m <= b) else 1
        trozos = None
        if i + n * mt.PASOS < len(c):
            trozos = [((c[j + n] - c[j]) / a, (h[j + 1:j + n + 1].max() - c[j]) / a, (l[j + 1:j + n + 1].min() - c[j]) / a)
                      for j in range(i, i + n * mt.PASOS, n)]
        out.append({"t": df.index[i], "d": d, "res": res, "trozos": trozos})
    return out


def frase(nombre, tf, s, ts):
    """La misma decisión del cuadro de TradingView: primero lo que prohíbe entrar, después lo que dice la Máquina."""
    dist, spread = abs(s["e"] - s["sl"]), t3.SPREAD.get(nombre, mt.SPREAD.get(nombre, 0.0))
    riesgo = t3._usd(nombre, {"e": s["e"], "sl": s["sl"] - spread * s["d"]})
    guardados = mt._CASOS.get((nombre, tf))
    iguales = [k for k in guardados[1] if k["d"] == s["d"] and k["t"] < ts and k["trozos"]] if guardados else []
    cerrados = np.array([k["res"] for k in iguales if k["res"]], float)
    n, coste, bien, mal = len(cerrados), spread / dist, False, False
    if n >= 20:
        r = np.where(cerrados > 0, RR, -1.0) - coste
        margen = max(0.05 * (1 + RR), 1.64 * float(r.std(ddof=1)) / n ** 0.5)
        mal = r.mean() <= -margen
        if r.mean() >= margen:
            trozos = [x for k in iguales for x in k["trozos"]]
            bien = mt.simular(trozos, s["d"], dist / s["atr"], RR * dist / s["atr"])[2] - coste >= 0.05 * (1 + RR)
    if mal:
        return "NO ENTRES: los casos iguales perdieron"
    if riesgo > t3.TOPE_USD:
        return f"NO ENTRES: con {t3.LOTE_MIN:g} arriesgas ${riesgo:.2f}"
    if coste > t3.SPREAD_MAX:
        return "NO ENTRES: el spread se come el SL"
    if bien:
        return f"POSIBLE {'COMPRA' if s['d'] == 1 else 'VENTA'} en demo"
    if not guardados:
        return "ESPERA: la Máquina del Tiempo está cargando"
    return "ESPERA: pocos casos para decidir" if n < 20 else "ESPERA: la Máquina no ve ventaja"


def texto(nombre, tf, s, ts, fmt=str):
    """BUY o SELL con sus estrellas, TP, SL y qué hacer. La hora es la que muestra TradingView (cuando abre la vela)."""
    n = s["estrellas"]
    return (f"{'🟩 BUY' if s['d'] == 1 else '🟥 SELL'} · {nombre.split(' (')[0]} {tf.upper()} {'⭐' * n + '☆' * (3 - n)}\n"
            f"Entrada {fmt(s['e'])} · vela {ts.tz_convert('America/Bogota'):%H:%M}\n🎯 TP {fmt(s['tp'])}\n🛑 SL {fmt(s['sl'])}\n"
            + (f"Falta: {', '.join(s['falta'])}\n" if s["falta"] else "") + f"👉 {frase(nombre, tf, s, ts)}")


def ronda(mem, enviar, mandar, velas, fmt=str, ahora=None, abierto=lambda m: True, noticia=None, regla=None):
    """Revisa la última vela cerrada de cada mercado y manda las flechas nuevas, una sola vez.
    `regla`: módulo con ACTIVO, MERCADOS, TFS, CLAVE, ETIQUETA, calcular y texto (por defecto, este)."""
    regla = regla or sys.modules[__name__]
    if not regla.ACTIVO:
        return 0
    ahora = pd.Timestamp(ahora) if ahora is not None else pd.Timestamp.now(tz="UTC")
    total, memoria = 0, mem.d.setdefault(regla.CLAVE, {})
    for nombre in regla.MERCADOS:
        if not abierto(nombre):
            for k in ("sin", "sin_aviso"):
                memoria.get(f"{nombre}|15m", {}).pop(k, None)
            continue
        for tf in regla.TFS:
            st = memoria.setdefault(f"{nombre}|{tf}", {})
            try:                                              # que falle un mercado no deja a los demás sin revisar
                total += _ronda_tf(st, nombre, tf, enviar, mandar, velas, fmt, ahora, noticia, regla)
            except Exception as e:  # noqa: BLE001
                print(f"  ! 🤖 {regla.ETIQUETA} · {nombre} {tf}: {type(e).__name__}: {str(e)[:160]}", flush=True)
            if tf == "15m":
                t3._vigila(st, nombre, ahora, enviar, mandar)
    return total


def _ronda_tf(st, nombre, tf, enviar, mandar, velas, fmt, ahora, noticia, regla):
    paso, total = pd.Timedelta(minutes=t3.MIN_TF[tf]), 0
    if "ult" in st and ahora < pd.Timestamp(st["ult"]) + 2 * paso:
        return 0                                              # todavía no cierra otra vela
    df = t3._bajar(velas, nombre, tf)
    if df is None or len(df) < t3.MIN_VELAS:
        print(f"  ! 🤖 {regla.ETIQUETA} · {nombre} {tf}: sin velas suficientes ({0 if df is None else len(df)})", flush=True)
        return 0
    if "ult" not in st:                                       # primera vez: no manda señales viejas
        st["ult"] = str(df.index[-1])
        return 0
    ult, fmt = pd.Timestamp(st["ult"]), t3._fmt(nombre, fmt)
    if df.index[-1] <= ult:
        return 0
    for s in regla.calcular(df):
        ts = df.index[s["i"]]
        if ts <= ult:
            continue
        if ahora - (ts + paso) > pd.Timedelta(minutes=t3.TARDE_MIN):
            print(f"  -> 🤖 {regla.ETIQUETA} · {nombre} {tf}: señal de {ts} vieja, no se manda", flush=True)
            continue
        msg = regla.texto(nombre, tf, s, ts, fmt)
        aviso = noticia(nombre) if noticia else None
        if not enviar(msg + (f"\n📰 {aviso}" if aviso else ""), mandar):
            return total                                      # falló Telegram: se reintenta en la próxima vuelta
        total += 1
        st["ult"] = str(ts)                                   # ya salió: si falla la siguiente, esta no se repite
    st["ult"] = str(df.index[-1])
    print(f"  🤖 {regla.ETIQUETA} · {nombre} {tf} {df.index[-1]} · revisado", flush=True)
    return total


def resumen(abierto=lambda m: True):
    """Mensaje de arranque."""
    cerrados = [m.split(" (")[0] for m in MERCADOS if not abierto(m)]
    return (f"✅ BOT {ETIQUETA} ACTIVO\n{', '.join(m.split(' (')[0] for m in MERCADOS)}\n"
            f"Te aviso cada BUY y SELL de {' y '.join(x.upper() for x in TFS)}, solo a favor de la tendencia.\n"
            "⭐ Chandelier · ⭐ EMA 9/20 · ⭐ volumen\n"
            + (f"Cerrados ahora: {', '.join(cerrados)}\n" if cerrados else "") + "🧪 Solo demo")
