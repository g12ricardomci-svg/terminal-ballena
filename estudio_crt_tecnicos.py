# -*- coding: utf-8 -*-
"""
¿Los "DATOS TÉCNICOS" de TradingView (resumen, osciladores, medias móviles y pivotes) ayudan al CRT?
Pedido del usuario (9-dic-2026, capturas de GBPUSD). Con PRECIOS REALES, 3 tramos, no envia nada.
  Base: la REVERSIÓN CRT de estudio_crt2 (cadena H12 -> Diario -> 2 Días, entrada al barrer y cerrar de vuelta, 1:2).
  Filtros (cada uno se exige A FAVOR de la operacion CRT):
    - Medias móviles (SMA/EMA 10-20-30-50-100-200, Ichimoku, VWMA 20, Hull 9) en 1H y en Diario
    - Osciladores (RSI, Estocástico, CCI, ADX, AO, Momentum, MACD, StochRSI, Williams, Bull Bear, Último) en 1H y Diario
    - Resumen (medias + osciladores) en 1H y Diario, y la version "fuerte" (> 0,5)
    - Pivotes clásicos del dia anterior: comprar por debajo de P / vender por encima de P
  Tambien al reves (en contra), por si el dato sirve como contrario.
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_crt as ecrt
import estudio_crt2 as c2
import estudio_tabla as et
from estudio_mercados import CANDIDATOS


def _sma(s, n):
    return s.rolling(n).mean()


def _ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def _rma(s, n):
    return s.ewm(alpha=1 / n, adjust=False).mean()


def _wma(s, n):
    w = np.arange(1, n + 1)
    return s.rolling(n).apply(lambda x: np.dot(x, w) / w.sum(), raw=True)


def _rsi(s, n):
    d = s.diff()
    up, dn = _rma(d.clip(lower=0), n), _rma((-d).clip(lower=0), n)
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def _stoch(c, h, l, n):
    return 100 * (c - l.rolling(n).min()) / (h.rolling(n).max() - l.rolling(n).min()).replace(0, np.nan)


def calificacion(df):
    """Calificacion tecnica estilo TradingView para cada vela: (medias, osciladores, resumen) en [-1, 1]."""
    c, h, l = df.close, df.high, df.low
    v = df["volume"] if "volume" in df else pd.Series(1.0, index=df.index)
    v = v.fillna(0).replace(0, 1.0)
    votos_m = []
    for n in (10, 20, 30, 50, 100, 200):
        for ma in (_sma(c, n), _ema(c, n)):
            votos_m.append(np.sign(c - ma).where(ma.notna()))
    tenkan = (h.rolling(9).max() + l.rolling(9).min()) / 2
    kijun = (h.rolling(26).max() + l.rolling(26).min()) / 2
    sa = ((tenkan + kijun) / 2).shift(26)
    sb = ((h.rolling(52).max() + l.rolling(52).min()) / 2).shift(26)
    ich = np.where((c > np.maximum(sa, sb)) & (tenkan > kijun), 1, np.where((c < np.minimum(sa, sb)) & (tenkan < kijun), -1, 0))
    votos_m.append(pd.Series(ich, index=df.index).where(sb.notna()))
    vwma = (c * v).rolling(20).sum() / v.rolling(20).sum()
    votos_m.append(np.sign(c - vwma).where(vwma.notna()))
    hull = _wma(2 * _wma(c, 4) - _wma(c, 9), 3)
    votos_m.append(np.sign(c - hull).where(hull.notna()))
    med = pd.concat(votos_m, axis=1).mean(axis=1)

    o = []
    r = _rsi(c, 14)
    o.append(np.where((r < 30) & (r > r.shift()), 1, np.where((r > 70) & (r < r.shift()), -1, 0)))
    k = _sma(_stoch(c, h, l, 14), 3)
    d = _sma(k, 3)
    o.append(np.where((k < 20) & (k > d), 1, np.where((k > 80) & (k < d), -1, 0)))
    tp = (h + l + c) / 3
    md = tp.rolling(20).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    cci = (tp - _sma(tp, 20)) / (0.015 * md.replace(0, np.nan))
    o.append(np.where((cci < -100) & (cci > cci.shift()), 1, np.where((cci > 100) & (cci < cci.shift()), -1, 0)))
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    upm, dnm = h.diff(), -l.diff()
    pdm = pd.Series(np.where((upm > dnm) & (upm > 0), upm, 0.0), index=df.index)
    ndm = pd.Series(np.where((dnm > upm) & (dnm > 0), dnm, 0.0), index=df.index)
    atr = _rma(tr, 14)
    pdi, ndi = 100 * _rma(pdm, 14) / atr, 100 * _rma(ndm, 14) / atr
    adx = _rma(100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan), 14)
    o.append(np.where((adx > 20) & (pdi > ndi) & (adx > adx.shift()), 1, np.where((adx > 20) & (ndi > pdi) & (adx > adx.shift()), -1, 0)))
    mid = (h + l) / 2
    ao = _sma(mid, 5) - _sma(mid, 34)
    o.append(np.where((ao > 0) & (ao > ao.shift()), 1, np.where((ao < 0) & (ao < ao.shift()), -1, 0)))
    mom = c - c.shift(10)
    o.append(np.sign(mom - mom.shift()))
    macd = _ema(c, 12) - _ema(c, 26)
    o.append(np.sign(macd - _ema(macd, 9)))
    sr = _stoch(r, r, r, 14)
    sk = _sma(sr, 3)
    sd = _sma(sk, 3)
    o.append(np.where((sk < 20) & (sk > sd), 1, np.where((sk > 80) & (sk < sd), -1, 0)))
    wr = -100 * (h.rolling(14).max() - c) / (h.rolling(14).max() - l.rolling(14).min()).replace(0, np.nan)
    o.append(np.where((wr < -80) & (wr > wr.shift()), 1, np.where((wr > -20) & (wr < wr.shift()), -1, 0)))
    e13 = _ema(c, 13)
    bbp = (h - e13) + (l - e13)
    o.append(np.where((e13 > e13.shift()) & (bbp < 0) & (bbp > bbp.shift()), 1,
                      np.where((e13 < e13.shift()) & (bbp > 0) & (bbp < bbp.shift()), -1, 0)))
    bp = c - np.minimum(l, c.shift())
    trr = np.maximum(h, c.shift()) - np.minimum(l, c.shift())
    uo = 100 * (4 * bp.rolling(7).sum() / trr.rolling(7).sum() + 2 * bp.rolling(14).sum() / trr.rolling(14).sum()
                + bp.rolling(28).sum() / trr.rolling(28).sum()) / 7
    o.append(np.where(uo > 70, 1, np.where(uo < 30, -1, 0)))
    osc = pd.DataFrame(np.column_stack(o), index=df.index).astype(float).mean(axis=1)
    osc[c.index[:200]] = np.nan
    return pd.DataFrame({"med": med, "osc": osc, "res": (med + osc) / 2}, index=df.index)


def con_tecnicos(h1, sp):
    """Operaciones de reversion CRT con los datos tecnicos de 1H (vela de entrada) y del dia anterior ya cerrado."""
    T = c2.operaciones(h1, sp)
    T = T[(T.modelo == "reversión") & (~T.be)].copy()
    if T.empty:
        return T
    o, h, l, c = (h1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    q1 = calificacion(h1)
    dia = ecrt.velas(h1, 24, 17)
    qd = calificacion(dia)
    piv = (dia.high + dia.low + dia.close) / 3
    pos = h1.index.get_indexer(T.t)
    pdd = dia.index.searchsorted(T.t, side="right") - 2          # dia anterior YA cerrado
    ok = pdd >= 0
    T, pos, pdd = T[ok], pos[ok], pdd[ok]
    dirc, _obj, _f = c2.cadena(h1)
    T["d"] = dirc[pos]
    T["e"] = c[pos]
    for k in ("med", "osc", "res"):
        T[f"{k}1h"] = q1[k].to_numpy()[pos]
        T[f"{k}D"] = qd[k].to_numpy()[pdd]
    T["piv"] = piv.to_numpy()[pdd]
    return T


def main():
    todo = []
    for nombre, (yf_t, ex, _v, sp) in CANDIDATOS.items():
        h1 = et.datos(yf_t, ex, "1h")
        if h1 is None or len(h1) < 500:
            print(f"{nombre}: sin datos")
            continue
        T = con_tecnicos(h1, sp)
        print(f"{nombre}: {len(T)} reversiones CRT", flush=True)
        if len(T):
            todo.append(T.assign(mercado=nombre))
    T = pd.concat(todo)
    T = T[T.d != 0]
    print("\n================ CRT (reversión H12→D→2D) + DATOS TÉCNICOS · TODOS LOS MERCADOS ================")
    c2.linea(T, "CRT solo (base)")
    for k, nom in (("res", "Resumen"), ("med", "Medias móviles"), ("osc", "Osciladores")):
        for tf in ("1h", "D"):
            x = T[f"{k}{tf}"] * T.d
            c2.linea(T[x > 0.1], f"{nom} {tf} A FAVOR (>0,1)")
            c2.linea(T[x > 0.5], f"{nom} {tf} FUERTE a favor (>0,5)")
            c2.linea(T[x < -0.1], f"{nom} {tf} EN CONTRA (<-0,1)")
    ambos = (T.res1h * T.d > 0.1) & (T.resD * T.d > 0.1)
    c2.linea(T[ambos], "Resumen 1H y Diario a favor")
    lado = (T.piv - T.e) * T.d
    c2.linea(T[lado > 0], "Pivote: compra bajo P / venta sobre P")
    c2.linea(T[lado < 0], "Pivote: al reves")
    c2.linea(T[(lado > 0) & (T.resD * T.d > 0.1)], "Pivote a favor + Resumen Diario a favor")

    print("\n================ POR MERCADO: CRT solo vs + Resumen Diario a favor ================")
    for m, x in T.groupby("mercado"):
        c2.linea(x, f"{m} · CRT solo")
        c2.linea(x[x.resD * x.d > 0.1], f"{m} · + Resumen D a favor")


if __name__ == "__main__":
    main()
