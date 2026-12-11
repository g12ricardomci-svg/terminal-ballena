# -*- coding: utf-8 -*-
"""
⚡ SCALPING DEL TERCER TOQUE (clase "La Estrategia de Scalping Más Sencilla", Delorrio Capital; pedido del usuario
11-dic-2026: "Intégralo, que me avise cuando se cumpla, en 5 minutos, y en el código de TradingView").
Reglas (versión alcista; la bajista es el espejo):
  · EMAs 30 / 50 / 100 en armonía: EMA30 > EMA50 > EMA100.
  · TOQUE = el precio vuelve a la EMA30 (mínimo ≤ EMA30 viniendo de arriba). Mientras dura el toque NO puede cerrar
    bajo la EMA50 (cuerpo) ni tocar la EMA100 con la mecha → si pasa, se anula todo y se empieza de cero.
  · Entre un toque y el siguiente tiene que haber un IMPULSO que rompa con CUERPO el máximo anterior (cierre sobre el
    máximo que había antes del toque). Si no lo rompe, ese toque pasa a ser el nuevo toque 1.
  · Toques 1 y 2 válidos → en el TOQUE 3 se busca la entrada: una vela que cierra sobre el máximo de la vela anterior
    y sobre la EMA30 (rompimiento con cuerpo). Máximo 10 velas desde que empezó el toque 3.
  · SL detrás del mínimo del toque 3 (−0,1 ATR) · TP 2R.
Las MISMAS reglas que el Ballena Escáner (Pine) y que el bot (ballena_torneo, reglas D5 y D15).
"""
import numpy as np
import pandas as pd

ESPERA_T3 = 10


def senales(o, h, l, c, tpr=2.0):
    """Lista de (i, d, sl, tp): entrada al cierre de la vela i."""
    o, h, l, c = (np.asarray(x, float) for x in (o, h, l, c))
    N = len(c)
    cs = pd.Series(c)
    e30, e50, e100 = (cs.ewm(span=n, adjust=False).mean().to_numpy() for n in (30, 50, 100))
    tr = np.maximum(h - l, np.maximum(np.abs(h - np.r_[np.nan, c[:-1]]), np.abs(l - np.r_[np.nan, c[:-1]])))
    atr = pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
    out = []
    for d in (1, -1):
        H, L, C, O = (h, l, c, o) if d > 0 else (-l, -h, -c, -o)
        E30, E50, E100 = (e30, e50, e100) if d > 0 else (-e30, -e50, -e100)
        n, ref, rompio, en_toque, ini, top_ep = 0, np.nan, False, False, 0, -np.inf
        maxi = -np.inf                                     # máximo desde el último toque
        for i in range(101, N):
            if not (E30[i] > E50[i] > E100[i]):
                n, en_toque, rompio, maxi = 0, False, False, -np.inf
                continue
            toca = L[i] <= E30[i]
            if toca and not en_toque:                      # empieza un toque
                en_toque, ini = True, i
                if n == 0 or not rompio:
                    n, ref = 1, max(maxi, H[i - 20:i].max())
                else:
                    n, ref = n + 1, maxi
                rompio, maxi = False, -np.inf
            if en_toque:
                if C[i] < E50[i] or L[i] <= E100[i]:      # cuerpo bajo la 50 o mecha en la 100 → se anula
                    n, en_toque, rompio, maxi = 0, False, False, -np.inf
                    continue
                if n >= 3 and i - ini <= ESPERA_T3 and C[i] > H[i - 1] and C[i] > E30[i]:
                    sl = L[ini:i + 1].min() - 0.1 * atr[i]
                    r = C[i] - sl
                    if r > 0:
                        out.append((i, d, d * sl, d * (C[i] + tpr * r)))
                    n, en_toque, rompio, maxi = 0, False, False, -np.inf
                    continue
                if not toca:                               # salió del toque
                    en_toque = False
            maxi = max(maxi, H[i])
            if not en_toque and C[i] > ref:
                rompio = True
    out.sort()
    return out


def senal_ultima(df, tpr=2.0):
    """(d, sl, tp) si la ÚLTIMA vela cerrada de df es una entrada, o None."""
    if len(df) < 300:
        return None
    x = df.iloc[-1500:]
    s = senales(x.open, x.high, x.low, x.close, tpr)
    if s and s[-1][0] == len(x) - 1:
        _, d, sl, tp = s[-1]
        return d, sl, tp
    return None
