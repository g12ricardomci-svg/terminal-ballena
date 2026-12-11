# -*- coding: utf-8 -*-
"""
🌍 PATRONES DE VELAS QUE FALTABAN (pedido 11-dic-2026: "busca en la web si faltan más velas y patrones que existen en
el mundo" · "las que utiliza el algoritmo de las bolsas para dibujar los gráficos"). Se compararon nuestros 45
patrones con las dos listas de referencia:
  · TA-Lib (61 funciones CDL…: la librería que usan casi todas las plataformas y brókers para detectarlos solas)
  · Bulkowski, "Encyclopedia of Candlestick Charts" (103 patrones con estadística)
  · los ~40 que TradingView detecta solo ("All Candlestick Patterns": ya estaban todos)
Faltaban estos (versión alcista; la bajista es el espejo, como en el resto):
  TA-Lib     Hikkake · Mat hold · Thrusting (penetración) · Upside gap two crows · Identical three crows ·
             Closing marubozu · Rickshaw man (indecisión, va en velas_japonesas.indecision)
  Bulkowski  Above / below the stomach · Last engulfing · Tower bottom / top · Eight new price lines ·
             Two black gapping · Island reversal · Key reversal
  🏦 Bancos  Lo que mira el dinero institucional (liquidez): Barrido de liquidez (stop hunt) · Hueco de valor justo
             (Fair Value Gap). El CRT del escáner ya es un barrido de la vela madre.
Mismo formato que estudio_manual_velas.patrones_manual: {nombre: (bool en la ÚLTIMA vela, nº velas, tipo)}.
"""
import numpy as np
import pandas as pd


def _sh(x, k):
    x = np.asarray(x, dtype=float)
    if not k:
        return x
    if k >= len(x):
        return np.full(len(x), np.nan)
    return np.r_[np.full(k, np.nan), x[:-k]]


def patrones_mundo(o, h, l, c):
    cu = np.abs(c - o)
    rg = np.maximum(h - l, 1e-12)
    sup = h - np.maximum(o, c)
    inf = np.minimum(o, c) - l
    top, bot = np.maximum(o, c), np.minimum(o, c)
    verde, roja = c > o, c < o
    med = pd.Series(cu).rolling(20).mean().shift(1).to_numpy()
    grande = cu >= med
    s = _sh
    b = lambda x, k: s(x.astype(float), k) == 1
    V, R, G = (lambda k: b(verde, k)), (lambda k: b(roja, k)), (lambda k: b(grande, k))
    o1, h1, l1, c1, cu1 = s(o, 1), s(h, 1), s(l, 1), s(c, 1), s(cu, 1)
    o2, h2, l2, c2, cu2 = s(o, 2), s(h, 2), s(l, 2), s(c, 2), s(cu, 2)
    h3, l3 = s(h, 3), s(l, 3)
    P = {}
    # ── giro ──
    # Hikkake: vela interior (2), la siguiente rompe su mínimo (trampa) y ahora cierra sobre el máximo de la interior
    P["Hikkake"] = (h2 < h3) & (l2 > l3) & (l1 < l2) & (h1 < h2) & (c > h2), 4, "giro"
    # Upside gap two crows (espejo): roja grande, verde con gap abajo, verde que la envuelve sin pasar el cierre de la 1ª
    P["Dos conejos con gap"] = R(2) & G(2) & V(1) & (s(top, 1) < c2) & verde & (o < o1) & (c > c1) & (c < c2), 3, "giro"
    # Identical three crows (espejo): 3 verdes, cada una abre en el cierre de la anterior
    tol = 0.1 * np.maximum(cu1, 1e-12)
    P["3 soldados idénticos"] = V(2) & V(1) & verde & (np.abs(o1 - c2) <= 0.1 * np.maximum(cu2, 1e-12)) \
        & (np.abs(o - c1) <= tol) & (c > c1) & (c1 > c2) & G(2), 3, "giro"
    # Above the stomach: tras una roja, la verde abre y cierra por encima de la mitad de su cuerpo
    mid1 = (o1 + c1) / 2
    P["Sobre el estómago"] = R(1) & G(1) & verde & (o >= mid1) & (c > o1), 2, "giro"
    # Last engulfing bottom (Bulkowski): en bajada, verde y luego una roja que la envuelve → suele girar al alza
    P["Última envolvente (suelo)"] = V(1) & roja & (o >= c1) & (c <= o1) & (cu > cu1), 2, "giro"
    # Tower bottom: roja alta, 3 velas pequeñas, verde alta que cierra sobre todas
    peq = lambda k: s(cu, k) <= 0.5 * s(cu, 4)
    P["Torre (suelo)"] = R(4) & (s(cu, 4) >= 1.5 * s(med, 4)) & peq(3) & peq(2) & peq(1) & verde \
        & (cu >= 0.8 * s(cu, 4)) & (c > np.fmax(np.fmax(s(top, 1), s(top, 2)), s(top, 3))), 5, "giro"
    # Eight new price lines (espejo): 8 mínimos nuevos seguidos → agotamiento de la bajada
    nl = l < l1
    ocho = nl.copy()
    for k in range(1, 8):
        ocho &= b(nl, k)
    P["8 mínimos nuevos (agotamiento)"] = ocho, 8, "giro"
    # Island reversal: una o dos velas aisladas por un gap abajo y luego un gap arriba
    isla1 = (h1 < l2) & (l > h1)
    isla2 = (np.fmax(h1, h2) < l3) & (l > np.fmax(h1, h2))
    P["Isla de giro (suelo)"] = isla1 | isla2, 3, "giro"
    # Key reversal: marca un mínimo de 20 velas y cierra por encima del máximo anterior
    mn20 = pd.Series(l).rolling(20).min().shift(1).to_numpy()
    P["Giro clave (key reversal)"] = (l < mn20) & (c > h1) & verde, 2, "giro"
    # ── continuidad ──
    # Mat hold: verde grande, gap arriba, 3 pequeñas que no pierden el cuerpo de la 1ª, verde que cierra sobre todo
    pq = lambda k: s(cu, k) < 0.5 * s(cu, 4)
    P["Mat hold (alcista)"] = V(4) & (s(cu, 4) >= s(med, 4)) & (s(bot, 3) > s(c, 4)) & pq(3) & pq(2) & pq(1) \
        & (np.fmin(np.fmin(s(l, 3), l2), l1) > s(o, 4) + 0.5 * s(cu, 4)) & verde \
        & (c > np.fmax(np.fmax(s(h, 3), h2), h1)), 5, "continuidad"
    # Thrusting (espejo): verde grande, roja que abre sobre su máximo y cierra dentro del cuerpo sin pasar la mitad
    P["Penetración (thrusting)"] = V(1) & G(1) & roja & (o > h1) & (c < c1 - 0.15 * cu1) & (c > mid1), 2, "continuidad"
    # Closing marubozu: verde grande que cierra en su máximo
    P["Marubozu de cierre"] = verde & grande & (sup <= 0.02 * rg) & (cu >= 0.7 * rg) & (inf > 0.05 * rg), 1, "continuidad"
    # Two black gapping (espejo): gap arriba y dos verdes que siguen subiendo
    P["Dos verdes con gap"] = (s(bot, 1) > h2) & V(1) & verde & (c > c1) & (h > h1), 3, "continuidad"
    # ── 🏦 institucionales (lo que miran los bancos: liquidez) ──
    # Barrido de liquidez: perfora el mínimo de 20 velas (salta los stops) y cierra de vuelta arriba, en su mitad alta
    P["Barrido de liquidez (suelo)"] = (l < mn20) & (c > mn20) & ((c - l) / rg >= 0.5), 1, "giro"
    # Hueco de valor justo (FVG): vela de empuje grande que deja un hueco entre el máximo de 2 velas atrás y el mínimo
    P["Hueco de valor justo (FVG)"] = (l > h2) & V(1) & (cu1 >= 1.5 * s(med, 1)) & (c > c1 - 0.5 * cu1), 3, "continuidad"
    return {k: (np.nan_to_num(v[0].astype(float)) > 0, v[1], v[2]) for k, v in P.items()}


# nombre alcista / bajista (espejo)
NOMBRES = {
    "Hikkake": ("Hikkake alcista", "Hikkake bajista"),
    "Dos conejos con gap": ("Dos conejos con gap", "Dos cuervos con gap (upside gap two crows)"),
    "3 soldados idénticos": ("3 soldados idénticos", "3 cuervos idénticos"),
    "Sobre el estómago": ("Sobre el estómago", "Bajo el estómago"),
    "Última envolvente (suelo)": ("Última envolvente (suelo)", "Última envolvente (techo)"),
    "Torre (suelo)": ("Torre (suelo)", "Torre (techo)"),
    "8 mínimos nuevos (agotamiento)": ("8 mínimos nuevos (agotamiento)", "8 máximos nuevos (agotamiento)"),
    "Isla de giro (suelo)": ("Isla de giro (suelo)", "Isla de giro (techo)"),
    "Giro clave (key reversal)": ("Giro clave alcista (key reversal)", "Giro clave bajista (key reversal)"),
    "Mat hold (alcista)": ("Mat hold alcista", "Mat hold bajista"),
    "Penetración (thrusting)": ("Penetración alcista (thrusting)", "Penetración bajista (thrusting)"),
    "Marubozu de cierre": ("Marubozu de cierre alcista", "Marubozu de cierre bajista"),
    "Dos verdes con gap": ("Dos verdes con gap", "Dos negras con gap (two black gapping)"),
    "Barrido de liquidez (suelo)": ("🏦 Barrido de liquidez (suelo)", "🏦 Barrido de liquidez (techo)"),
    "Hueco de valor justo (FVG)": ("🏦 Hueco de valor justo alcista (FVG)", "🏦 Hueco de valor justo bajista (FVG)"),
}
