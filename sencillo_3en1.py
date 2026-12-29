# -*- coding: utf-8 -*-
"""🤖 BOT 3 EN 1 SENCILLO (pedido 29-dic-2026: "que el bot me envíe las señales del 3 en 1 como el de este código, los otros apágalos").
Mismos Buy y Sell que el indicador "Tres en Uno sencillo v1.2" de TradingView, en velas HEIKIN ASHI ya cerradas ("recuerda, ese
código da señal en velas Heikin Ashi"). La entrada, el SL y el TP se miden con el precio real:
  · Buy / Sell: el Chandelier Exit (22, 3 ATR, cierres) de las velas Heikin Ashi cambia de lado. Salen TODOS, también contra la tendencia, y el mensaje lo dice.
  · EMA 200 (la azul): dice si la señal va a favor.
  · Color Heikin Ashi de la vela: fuerte o débil. Solo informa.
  · SL: la línea del Chandelier. Si queda a menos de medio ATR o del lado equivocado (pasa pocas veces), detrás de las
    últimas 5 velas. TP: 2 veces el riesgo (el indicador no trae TP).

AVISO: no hay prueba de que gane. Solo demo. Apagar: ACTIVO = False.
"""
import numpy as np

import tres_en_uno as t3

ACTIVO = True
MERCADOS = list(t3.MERCADOS)
TFS = ["15m", "1h"]
CLAVE, ETIQUETA = "sencillo_3en1", "3 EN 1"
RR = 2.0
EN_HEIKIN = True                # False: Buy y Sell con velas normales
DESDE = 250                     # las primeras velas solo sirven para calentar la EMA 200


def heikin(o, h, l, c):
    """Máximo, mínimo y cierre Heikin Ashi, y su color: 2 verde fuerte, 1 verde débil, -1 rojo débil, -2 rojo fuerte."""
    hc = (o + h + l + c) / 4
    ha = np.empty(len(c))
    ha[0] = (o[0] + c[0]) / 2
    for i in range(1, len(c)):
        ha[i] = (ha[i - 1] + hc[i - 1]) / 2
    return np.maximum(h, np.maximum(ha, hc)), np.minimum(l, np.minimum(ha, hc)), hc, np.where(hc >= ha, np.where(l >= ha, 2, 1), np.where(h <= ha, -2, -1))


def calcular(df):
    """Lista de señales: {i, d, e, sl, tp, favor, ha}. Cada vela usa solo lo que ya se sabía en ella."""
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    ah, al, ac, ha = heikin(o, h, l, c)
    d, larga, corta = t3.chandelier(*((ah, al, ac) if EN_HEIKIN else (h, l, c)), lineas=True)
    azul, atr, out = t3._ema(c, 200), t3._rma(t3._tr(h, l, c), 14), []
    for i in range(DESDE, len(c)):
        if d[i] != d[i - 1]:
            e, sl = float(c[i]), float(larga[i] if d[i] == 1 else corta[i])
            if (e - sl) * d[i] < 0.5 * atr[i]:
                sl = float(l[i - 4:i + 1].min() - 0.1 * atr[i] if d[i] == 1 else h[i - 4:i + 1].max() + 0.1 * atr[i])
            out.append({"i": i, "d": int(d[i]), "e": e, "sl": sl, "tp": e + (e - sl) * RR,
                        "favor": bool((c[i] - azul[i]) * d[i] > 0), "ha": int(ha[i])})
    return out


def frase(nombre, s):
    if not s["favor"]:
        return "CONTRA la línea azul: mejor no entrar"
    riesgo = t3._usd(nombre, s)
    if riesgo > t3.TOPE_USD:
        return f"A favor de la azul, pero con {t3.LOTE_MIN:g} arriesgas ${riesgo:.2f}: solo demo"
    if s["ha"] * s["d"] < 0:
        return "A favor de la azul, pero la vela no acompaña: espera"
    return "A favor de la línea azul"


def texto(nombre, tf, s, ts, fmt=str):
    """Mensaje corto. La hora es la que muestra TradingView (cuando abre la vela)."""
    vela = {2: "verde fuerte", 1: "verde débil", -1: "roja débil", -2: "roja fuerte"}[s["ha"]]
    return (f"{'🟩 BUY' if s['d'] == 1 else '🟥 SELL'} · {nombre.split(' (')[0]} {tf.upper()}\n"
            f"Entrada {fmt(s['e'])} · vela {ts.tz_convert('America/Bogota'):%H:%M}\n🎯 TP {fmt(s['tp'])}\n🛑 SL {fmt(s['sl'])}\n"
            f"🕯 Heikin Ashi {vela}\n👉 {frase(nombre, s)}")


def resumen(abierto=lambda m: True):
    """Mensaje de arranque."""
    cerrados = [m.split(" (")[0] for m in MERCADOS if not abierto(m)]
    return (f"✅ BOT {ETIQUETA} SENCILLO ACTIVO\n{', '.join(m.split(' (')[0] for m in MERCADOS)}\n"
            f"Te aviso cada Buy y Sell de {' y '.join(x.upper() for x in TFS)}, en velas Heikin Ashi, igual que tu código de TradingView.\n"
            + (f"Cerrados ahora: {', '.join(cerrados)}\n" if cerrados else "") + "🧪 Solo demo")
