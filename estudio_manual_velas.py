# -*- coding: utf-8 -*-
"""
📗 EL "MANUAL DE CANDLESTICK" (segundo PDF del usuario, 11-dic-2026), LOS PATRONES QUE EL PRIMER LIBRO NO TENÍA.
Los 15 del primer libro ya pasaron el examen (estudio_libro_velas.py: 0 aprobados). Aquí van los NUEVOS del manual,
cada uno con su regla y su espejo bajista (la versión alcista se define; la bajista sale sola dándole la vuelta):
  Giro ....... Sombra inferior/superior larga · Cinturón (Belt Hold) · Líneas de encuentro · 3 por fuera · 3 por dentro ·
               Harami cruz · Patada (Kicking) · Paloma mensajera · Mínimo/Máximo igual (Matching) · Pinzas (Tweezers) ·
               Estrella doji · Tri estrella · Sándwich · Bloque de descenso/avance · Deliberación · Río único ·
               Escalera (Ladder) · Ruptura (Breakaway) · Dos conejos/cuervos · Golondrina escondida
  Continuidad  Líneas separadas · Ventana (gap) · Tasuki · Cuello (On/In neck) · Líneas blancas lado a lado ·
               Gap con 3 métodos · Golpe de 3 líneas (Three Line Strike)
Mismas 12 hermanas, mismos mercados (Oro/BTC/ETH/SOL 15m y 1H + 24 pares Forex diario) y MISMO PROTOCOLO que el primer
libro: bloque viejo ≥ 60 % de hermanas ganando → trozos 3/4 → examen ciego Y pasado lejano, una sola vez. Costes al
doble. Gemela al azar. No envía nada.
"""
import numpy as np
import pandas as pd

import estudio_libro_velas as lv


def patrones_manual(o, h, l, c):
    """{nombre: (bool en la ÚLTIMA vela, nº velas, 'giro'/'continuidad')} versión alcista."""
    S = lv._sh
    cu = np.abs(c - o)
    rg = np.maximum(h - l, 1e-12)
    sup = h - np.maximum(o, c)
    inf = np.minimum(o, c) - l
    top, bot = np.maximum(o, c), np.minimum(o, c)
    verde, roja = c > o, c < o
    med = pd.Series(cu).rolling(20).mean().shift(1).to_numpy()
    grande = cu >= med
    doji = cu <= 0.1 * rg
    maru = cu >= 0.9 * rg
    b = lambda x, k: S(x.astype(float), k) == 1        # booleano desplazado
    s = lambda x, k: S(x, k)                           # número desplazado
    V, R, G, D, M = (lambda k: b(verde, k)), (lambda k: b(roja, k)), (lambda k: b(grande, k)), \
        (lambda k: b(doji, k)), (lambda k: b(maru, k))
    o1, h1, l1, c1, cu1 = s(o, 1), s(h, 1), s(l, 1), s(c, 1), s(cu, 1)
    o2, h2, l2, c2, cu2 = s(o, 2), s(h, 2), s(l, 2), s(c, 2), s(cu, 2)
    envolv = lambda k: R(k + 1) & V(k) & (s(o, k) <= s(c, k + 1)) & (s(c, k) >= s(o, k + 1)) & (s(cu, k) > s(cu, k + 1))
    harami = lambda k: R(k + 1) & G(k + 1) & V(k) & (s(o, k) > s(c, k + 1)) & (s(c, k) < s(o, k + 1)) \
        & (s(cu, k) < 0.6 * s(cu, k + 1))
    P = {}
    # ── giro ──
    P["Sombra inferior / superior larga"] = (inf >= 2 / 3 * rg) & (rg >= med), 1, "giro"
    P["Cinturón (Belt Hold)"] = verde & grande & (inf <= 0.03 * rg) & (sup <= 0.25 * rg), 1, "giro"
    P["Líneas de encuentro"] = R(1) & G(1) & verde & grande & (np.abs(c - c1) <= 0.1 * cu1), 2, "giro"
    P["3 por fuera (Three Outside)"] = envolv(1) & verde & (c > c1), 3, "giro"
    P["3 por dentro (Three Inside)"] = harami(1) & verde & (c > o2), 3, "giro"
    P["Harami cruz"] = R(1) & G(1) & doji & (top < o1) & (bot > c1), 2, "giro"
    P["Patada (Kicking)"] = R(1) & M(1) & verde & maru & (o > o1), 2, "giro"
    P["Paloma mensajera"] = R(1) & G(1) & roja & (o < o1) & (c > c1) & (cu < 0.6 * cu1), 2, "giro"
    P["Mínimo / máximo igual (Matching)"] = R(1) & G(1) & roja & (np.abs(c - c1) <= 0.05 * cu1), 2, "giro"
    P["Pinzas (Tweezers)"] = R(1) & verde & (np.abs(l - l1) <= 0.05 * np.maximum(rg, s(rg, 1))), 2, "giro"
    P["Estrella doji"] = R(1) & G(1) & doji & (top < c1), 2, "giro"
    P["Tri estrella"] = D(2) & D(1) & doji & (s(top, 1) < s(bot, 2)) & (bot > s(top, 1)), 3, "giro"
    P["Sándwich (Stick Sandwich)"] = R(2) & V(1) & (c1 > o2) & roja & (np.abs(c - c2) <= 0.05 * rg), 3, "giro"
    P["Bloque de descenso / avance"] = R(2) & R(1) & roja & (c < c1) & (c1 < c2) & (cu < cu1) & (cu1 < cu2) \
        & (inf > s(inf, 1)) & (s(inf, 1) > s(inf, 2)), 3, "giro"
    P["Deliberación"] = R(2) & G(2) & R(1) & G(1) & (c1 < c2) & (cu <= 0.3 * cu1) & (top <= c1), 3, "giro"
    P["Río único (Unique Three River)"] = R(2) & G(2) & R(1) & (o1 < o2) & (c1 > c2) & (l1 < l2) \
        & (s(inf, 1) >= cu1) & verde & (cu <= 0.5 * cu1) & (c < c1) & (l > l1), 3, "giro"
    esc = R(4) & R(3) & R(2) & (s(c, 3) < s(c, 4)) & (s(c, 2) < s(c, 3)) & R(1) & (s(sup, 1) >= cu1) & (c1 < s(c, 2)) \
        & verde & (o > o1) & (c > h1)
    P["Escalera (Ladder Bottom)"] = esc, 5, "giro"
    brk = R(4) & G(4) & R(3) & (s(top, 3) < s(c, 4)) & (s(c, 2) < s(c, 3)) & (c1 < s(c, 2)) & verde & grande \
        & (c > s(top, 3)) & (c < s(c, 4))
    P["Ruptura (Breakaway)"] = brk, 5, "giro"
    P["Dos conejos / cuervos"] = R(2) & G(2) & V(1) & (s(top, 1) < c2) & verde & (o > o1) & (o < c1) \
        & (c > c2) & (c < o2), 3, "giro"
    gol = R(3) & M(3) & R(2) & M(2) & R(1) & (o1 < s(c, 2)) & (h1 > s(c, 2)) & roja & (o >= h1) & (c <= l1)
    P["Golondrina escondida"] = gol, 4, "giro"
    # ── continuidad ──
    P["Líneas separadas"] = R(1) & verde & grande & (np.abs(o - o1) <= 0.1 * cu1) & (inf <= 0.1 * rg), 2, "continuidad"
    P["Ventana (gap)"] = (l > h1) & verde, 2, "continuidad"
    P["Tasuki"] = V(2) & V(1) & (s(bot, 1) > s(top, 2)) & roja & (o < c1) & (o > o1) & (c < o1) \
        & (c > s(top, 2)), 3, "continuidad"
    P["Cuello (On / In neck)"] = V(1) & G(1) & roja & (o > h1) & (c >= c1 - 0.15 * cu1) & (c <= h1), 2, "continuidad"
    P["Líneas blancas lado a lado"] = V(2) & V(1) & (s(bot, 1) > s(top, 2)) & verde & (np.abs(o - o1) <= 0.1 * cu1) \
        & (np.abs(cu - cu1) <= 0.3 * cu1), 3, "continuidad"
    P["Gap con 3 métodos"] = V(2) & V(1) & (s(bot, 1) > s(top, 2)) & roja & (o < c1) & (o > o1) & (c < s(top, 2)) \
        & (c > o2), 3, "continuidad"
    P["Golpe de 3 líneas"] = V(3) & V(2) & V(1) & (s(c, 2) > s(c, 3)) & (c1 > s(c, 2)) & roja & (o >= c1) \
        & (c < s(o, 3)), 4, "continuidad"
    return {k: (np.nan_to_num(v[0].astype(float)) > 0, v[1], v[2]) for k, v in P.items()}


if __name__ == "__main__":
    lv.patrones_alcistas = patrones_manual
    lv.main(titulo="📗 EL MANUAL DE CANDLESTICK · 27 patrones nuevos (con su espejo) · 12 hermanas cada uno")
