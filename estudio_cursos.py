# -*- coding: utf-8 -*-
"""
📘 DOS PDF MÁS DEL USUARIO (11-dic-2026), LAS REGLAS QUE SE PUEDEN MEDIR:
  "Manual Forex Trading - Velas Japonesas" (DB Investing) → 4 principios: contexto, localización, apertura/cierre, tamaño
     V1 Vela grande que sale de la consolidación (rango > los 20 anteriores, cierre en el extremo) → a favor
     V2 Pin bar en soporte/resistencia (mecha de 2/3 que barre el mínimo/máximo de 20 velas) → giro
     V3 Contracción de volatilidad (NR7 con rangos que bajan) → ruptura de esa vela, a favor
     V4 Vela muy grande (rango > las 50 anteriores) = extenuación → en contra
  "Curso de Trading: Nivel Avanzado" (InstaForex)
     C1 Cruce de medias 10/30 · C2 ADX: +DI sobre −DI con ADX subiendo y > 20 (al empezar) · C3 Histograma MACD cruza el cero ·
     C4 RSI(14) sale de 30/70 · C5 Ruptura del máximo/mínimo de 20 velas ·
     C6 Triple Pantalla de Elder: MACD de la pantalla mayor subiendo + estocástico de la pantalla media sale de 20/80
        (pantallas por múltiplos: 15m → 4H y 1H · 1H → 4H y 1H · diario → semanal y diario)
Mismo marco y MISMO PROTOCOLO que los libros de velas (estudio_libro_velas.py): 12 hermanas por regla, Oro/BTC/ETH/SOL
15m y 1H + 24 pares Forex diario, bloque viejo ≥ 60 % → trozos 3/4 → examen ciego Y pasado lejano, una sola vez.
Costes al doble. Gemela al azar. No envía nada.
"""
import numpy as np
import pandas as pd

import estudio_libro_velas as lv
import estudio_retroceso as er


def _ema(x, n):
    return x.ewm(span=n, adjust=False).mean()


def _cruce(a, b):
    """+1 cuando a cruza hacia arriba a b, −1 hacia abajo."""
    up = (a > b) & (a.shift(1) <= b.shift(1))
    dn = (a < b) & (a.shift(1) >= b.shift(1))
    return np.where(up, 1, np.where(dn, -1, 0))


def senales(df):
    o, h, l, c = df.open, df.high, df.low, df.close
    rg = (h - l).clip(lower=1e-12)
    inf = np.minimum(o, c) - l
    sup = h - np.maximum(o, c)
    pos = (c - l) / rg
    paso = df.index.to_series().diff().median()
    m1, m2 = (16, 4) if paso <= pd.Timedelta("15min") else (4, 1) if paso <= pd.Timedelta("1h") else (5, 1)
    P = {}
    g20 = rg > rg.rolling(20).max().shift(1)
    P["V1 Vela grande sale de la consolidación"] = np.where(g20 & (pos >= 0.75), 1, np.where(g20 & (pos <= 0.25), -1, 0)), 1, \
        "continuidad"
    pin_up = (inf >= 2 / 3 * rg) & (l < l.rolling(20).min().shift(1))
    pin_dn = (sup >= 2 / 3 * rg) & (h > h.rolling(20).max().shift(1))
    P["V2 Pin bar en soporte / resistencia"] = np.where(pin_up, 1, np.where(pin_dn, -1, 0)), 1, "giro"
    nr = ((rg == rg.rolling(7).min()) & (rg < rg.shift(1)) & (rg.shift(1) < rg.shift(2))).shift(1, fill_value=False)
    P["V3 Contracción de volatilidad → ruptura"] = np.where(nr & (c > h.shift(1)), 1, np.where(nr & (c < l.shift(1)), -1, 0)), 2, \
        "continuidad"
    g50 = rg > rg.rolling(50).max().shift(1)
    P["V4 Vela muy grande = extenuación"] = np.where(g50 & (c < o), 1, np.where(g50 & (c > o), -1, 0)), 1, "giro"
    P["C1 Cruce de medias 10/30"] = _cruce(c.rolling(10).mean(), c.rolling(30).mean()), 3, "continuidad"
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    up, dn = h.diff(), -l.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    ndm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
    pdi = 100 * pdm.ewm(alpha=1 / 14, adjust=False).mean() / atr
    ndi = 100 * ndm.ewm(alpha=1 / 14, adjust=False).mean() / atr
    adx = (100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)).ewm(alpha=1 / 14, adjust=False).mean()
    fuerte = (adx > 20) & (adx > adx.shift(1))
    cu_, cd_ = (pdi > ndi) & fuerte, (ndi > pdi) & fuerte
    P["C2 ADX: +DI arriba con ADX subiendo"] = np.where(cu_ & ~cu_.shift(1, fill_value=False), 1,
                                                       np.where(cd_ & ~cd_.shift(1, fill_value=False), -1, 0)), 3, "continuidad"
    macd = _ema(c, 12) - _ema(c, 26)
    hist = macd - _ema(macd, 9)
    P["C3 Histograma MACD cruza el cero"] = _cruce(hist, pd.Series(0.0, index=df.index)), 3, "continuidad"
    d = c.diff()
    rs = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean() / (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + rs)
    r30, r70 = _cruce(rsi, pd.Series(30.0, index=df.index)), _cruce(rsi, pd.Series(70.0, index=df.index))
    P["C4 RSI sale de 30 / 70"] = np.where(r30 == 1, 1, np.where(r70 == -1, -1, 0)), 3, "giro"
    hh, ll = h.rolling(20).max().shift(1), l.rolling(20).min().shift(1)
    P["C5 Ruptura del máximo / mínimo de 20"] = np.where((c > hh) & (c.shift(1) <= hh.shift(1)), 1,
                                                         np.where((c < ll) & (c.shift(1) >= ll.shift(1)), -1, 0)), 3, "continuidad"
    macdL = _ema(c, 12 * m1) - _ema(c, 26 * m1)
    histL = macdL - _ema(macdL, 9 * m1)
    sube = histL > histL.shift(m1)
    k = 100 * (c - l.rolling(14 * m2).min()) / (h.rolling(14 * m2).max() - l.rolling(14 * m2).min()).replace(0, np.nan)
    k = k.rolling(3 * m2).mean()
    s20, s80 = _cruce(k, pd.Series(20.0, index=df.index)), _cruce(k, pd.Series(80.0, index=df.index))
    P["C6 Triple Pantalla de Elder"] = np.where(sube & (s20 == 1), 1, np.where(~sube & (s80 == -1), -1, 0)), 2, "continuidad"
    return {k_: (np.nan_to_num(np.asarray(v[0], dtype=float)).astype(int), v[1], v[2]) for k_, v in P.items()}


def preparar(df, sp):
    M = er.preparar(df, sp)
    cs = pd.Series(M["c"])
    e20 = cs.ewm(span=20, adjust=False).mean()
    M["mov"] = np.where((cs < e20) & (e20 < e20.shift(5)), -1, np.where((cs > e20) & (e20 > e20.shift(5)), 1, 0))
    M["P"] = senales(df)
    return M


if __name__ == "__main__":
    lv.preparar = preparar
    lv.main(titulo="📘 DOS PDF MÁS · 4 reglas de velas (DB Investing) + 6 del curso avanzado (InstaForex) · 12 hermanas cada una")
