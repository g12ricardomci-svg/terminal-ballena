# -*- coding: utf-8 -*-
"""
LAS ESTRATEGIAS MAS FAMOSAS DEL MUNDO por nuestro examen (pedido del usuario, 9-dic-2026). Precios REALES, spread
descontado, 3 tramos: hasta 2025 | 2026-1 | 2026-2. Solo cuenta lo que gana en los tres. No envia nada.
DIARIO (Yahoo, ~10 anos):
  1. Tortugas 20/10 (Dennis): rompe maximo de 20 dias -> compra, sale al minimo de 10 (y al reves)
  2. Tortugas 55/20
  3. Connors RSI-2: sobre la SMA200 y RSI2 < 10 -> compra, sale al cerrar sobre la SMA5 (y al reves)
  4. Bollinger (20,2) reversion: cierra fuera de la banda -> a la media, maximo 10 dias
  5. Cruce dorado EMA50/EMA200: sigue el cruce hasta el cruce contrario
  6. MACD (12,26,9): sigue el cruce hasta el contrario
  7. Supertrend (10,3): sigue el giro hasta el contrario
  8. Momentum de 12 meses (Moskowitz, AQR): cada 21 dias, a favor del retorno de 252 dias
  9. Inside bar: ruptura de la vela madre al dia siguiente, SL al otro lado, TP 2R, 5 dias
 10. NR7 (Crabel): el dia mas estrecho de 7 -> ruptura al dia siguiente, SL al otro lado, TP 2R, 5 dias
1 HORA (~2 anos):
 11. Ruptura de Londres: rango de Asia (0-7 UTC), primer cierre fuera entre 7 y 12 UTC, SL al otro lado, TP 1R, sale 20 UTC
 12. Rango de apertura de Nueva York: vela de 14 UTC, primer cierre fuera hasta 19 UTC, SL al otro lado, TP 1R, sale 20 UTC
 13. Supertrend (10,3) en 1H, 14. Connors RSI-2 en 1H (EMA200), 15. MACD 1H a favor de la EMA200,
 16. Compresion de Bollinger en 1H (ancho minimo de 120 velas) -> ruptura, SL 1 ATR, TP 2 ATR, 24 velas
Resultado en R: con SL fijo, R = ganancia / riesgo; en las de "seguir hasta el contrario", R = ganancia / ATR de entrada.
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_crt as ecrt
import estudio_tabla as et
from estudio_mercados import CANDIDATOS


# ----------------------------------------------------------------- utilidades
def rsi(c, n):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d).clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def supertrend(df, n=10, m=3.0):
    h, l, c = df.high.to_numpy(), df.low.to_numpy(), df.close.to_numpy()
    a = bd.atr(df, n).to_numpy()
    mid = (h + l) / 2
    up, dn = mid - m * a, mid + m * a
    fu, fd = up.copy(), dn.copy()
    tr = np.ones(len(c), int)
    for i in range(1, len(c)):
        if not (np.isfinite(fu[i - 1]) and np.isfinite(fd[i - 1])):
            continue
        fu[i] = max(up[i], fu[i - 1]) if c[i - 1] > fu[i - 1] else up[i]
        fd[i] = min(dn[i], fd[i - 1]) if c[i - 1] < fd[i - 1] else dn[i]
        tr[i] = 1 if c[i] > fd[i - 1] else (-1 if c[i] < fu[i - 1] else tr[i - 1])
    return pd.Series(tr, index=df.index)


def seguir_estado(df, est, sp):
    """Sigue un estado +1/-1/0 (se decide al cierre de i, se entra al cierre de i): una operacion por tramo."""
    c = df.close.to_numpy()
    a = bd.atr(df).to_numpy()
    e = np.asarray(est, float)
    out, pos, ent, t0, a0 = [], 0, 0.0, None, 0.0
    for i in range(len(c)):
        s = 0 if np.isnan(e[i]) else int(e[i])
        if pos != 0 and s != pos:
            out.append((t0, (c[i] - ent) * pos / a0 - sp / a0))
            pos = 0
        if pos == 0 and s != 0 and a[i] > 0:
            pos, ent, t0, a0 = s, c[i], df.index[i], a[i]
    return out


def con_sl(df, i, d, e, sl, tp, maxb, sp, salida=None):
    """Entrada en e (vela i ya decidida), SL/TP fijos, maximo maxb velas o hasta la vela 'salida' (bool array)."""
    h, l, c = df.high.to_numpy(), df.low.to_numpy(), df.close.to_numpy()
    riesgo = abs(e - sl)
    if not riesgo > 0:
        return None
    for k in range(i + 1, min(i + 1 + maxb, len(c))):
        if (l[k] <= sl) if d > 0 else (h[k] >= sl):
            return (sl - e) * d / riesgo - sp / riesgo
        if (h[k] >= tp) if d > 0 else (l[k] <= tp):
            return (tp - e) * d / riesgo - sp / riesgo
        if salida is not None and salida[k]:
            return (c[k] - e) * d / riesgo - sp / riesgo
    k = min(i + maxb, len(c) - 1)
    if k <= i:
        return None
    return (c[k] - e) * d / riesgo - sp / riesgo


# ----------------------------------------------------------------- DIARIO
def tortugas(df, ent, sal, sp):
    c, h, l = df.close, df.high, df.low
    hi, lo = h.rolling(ent).max().shift(), l.rolling(ent).min().shift()
    shi, slo = h.rolling(sal).max().shift(), l.rolling(sal).min().shift()
    cc, a = c.to_numpy(), bd.atr(df).to_numpy()
    out, pos, e0, t0, a0 = [], 0, 0.0, None, 0.0
    for i in range(ent + 1, len(cc)):
        if pos > 0 and cc[i] < slo.iloc[i] or pos < 0 and cc[i] > shi.iloc[i]:
            out.append((t0, (cc[i] - e0) * pos / a0 - sp / a0))
            pos = 0
        if pos == 0 and a[i] > 0:
            if cc[i] > hi.iloc[i]:
                pos, e0, t0, a0 = 1, cc[i], df.index[i], a[i]
            elif cc[i] < lo.iloc[i]:
                pos, e0, t0, a0 = -1, cc[i], df.index[i], a[i]
    return out


def connors(df, sp, n_tend=200):
    c = df.close
    r2, m200, m5 = rsi(c, 2), c.rolling(n_tend).mean(), c.rolling(5).mean()
    cc, a = c.to_numpy(), bd.atr(df).to_numpy()
    out, pos, e0, t0, a0 = [], 0, 0.0, None, 0.0
    for i in range(n_tend, len(cc)):
        if pos > 0 and cc[i] > m5.iloc[i] or pos < 0 and cc[i] < m5.iloc[i]:
            out.append((t0, (cc[i] - e0) * pos / a0 - sp / a0))
            pos = 0
        if pos == 0 and a[i] > 0:
            if cc[i] > m200.iloc[i] and r2.iloc[i] < 10:
                pos, e0, t0, a0 = 1, cc[i], df.index[i], a[i]
            elif cc[i] < m200.iloc[i] and r2.iloc[i] > 90:
                pos, e0, t0, a0 = -1, cc[i], df.index[i], a[i]
    return out


def bollinger(df, sp):
    c = df.close
    m, s = c.rolling(20).mean(), c.rolling(20).std()
    cc, a, mm = c.to_numpy(), bd.atr(df).to_numpy(), m.to_numpy()
    out, i = [], 21
    while i < len(cc) - 1:
        d = 1 if cc[i] < mm[i] - 2 * s.iloc[i] else (-1 if cc[i] > mm[i] + 2 * s.iloc[i] else 0)
        if d and a[i] > 0:
            k = i + 1
            while k < min(i + 10, len(cc) - 1) and (cc[k] - mm[k]) * d < 0:
                k += 1
            out.append((df.index[i], (cc[k] - cc[i]) * d / a[i] - sp / a[i]))
            i = k
        i += 1
    return out


def cruce(df, sp, tipo):
    c = df.close
    if tipo == "dorado":
        est = np.sign(c.ewm(span=50, adjust=False).mean() - c.ewm(span=200, adjust=False).mean())
        est[:200] = np.nan
    elif tipo == "macd":
        mc = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
        est = np.sign(mc - mc.ewm(span=9, adjust=False).mean())
        est[:40] = np.nan
    elif tipo == "macd200":
        mc = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
        x = np.sign(mc - mc.ewm(span=9, adjust=False).mean())
        t = np.sign(c - c.ewm(span=200, adjust=False).mean())
        est = x.where(x == t, 0)
        est[:200] = np.nan
    else:
        est = supertrend(df).astype(float)
        est[:20] = np.nan
    return seguir_estado(df, est, sp)


def momentum12(df, sp):
    c = df.close.to_numpy()
    a = bd.atr(df).to_numpy()
    out = []
    for i in range(252, len(c) - 21, 21):
        d = int(np.sign(c[i] - c[i - 252]))
        if d and a[i] > 0:
            out.append((df.index[i], (c[i + 21] - c[i]) * d / a[i] - sp / a[i]))
    return out


def ruptura_madre(df, sp, nr7=False):
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    rg = h - l
    out = []
    for i in range(8, len(c) - 6):
        if nr7:
            ok = rg[i] <= rg[i - 6:i + 1].min()
        else:
            ok = h[i] < h[i - 1] and l[i] > l[i - 1]
        if not ok:
            continue
        hi, lo = h[i], l[i]
        j = i + 1
        if h[j] > hi and l[j] < lo:          # rompe por los dos lados el mismo dia: no se sabe cual primero
            continue
        if h[j] > hi:
            r = con_sl(df, j - 1, 1, max(hi, o[j]), lo, max(hi, o[j]) + 2 * (max(hi, o[j]) - lo), 5, sp)
        elif l[j] < lo:
            e = min(lo, o[j])
            r = con_sl(df, j - 1, -1, e, hi, e - 2 * (hi - e), 5, sp)
        else:
            continue
        if r is not None:
            out.append((df.index[i], r))
    return out


# ----------------------------------------------------------------- 1 HORA
def ruptura_sesion(h1, sp, ini, fin_rango, fin_entrada, cierre=20):
    """Rango de las velas [ini, fin_rango) UTC; primer cierre fuera hasta fin_entrada; SL otro lado; TP 1R; sale a 'cierre'."""
    hr = h1.index.hour.to_numpy()
    dia = h1.index.normalize()
    hi_, lo_, c = h1.high.to_numpy(), h1.low.to_numpy(), h1.close.to_numpy()
    salida = hr >= cierre
    out = []
    for _d, idx in pd.Series(np.arange(len(h1)), index=dia).groupby(level=0):
        ix = idx.to_numpy()
        r_ix = ix[(hr[ix] >= ini) & (hr[ix] < fin_rango)]
        if len(r_ix) < max(1, (fin_rango - ini) // 2):
            continue
        H, L = hi_[r_ix].max(), lo_[r_ix].min()
        for i in ix[(hr[ix] >= fin_rango) & (hr[ix] < fin_entrada)]:
            d = 1 if c[i] > H else (-1 if c[i] < L else 0)
            if d:
                sl = L if d > 0 else H
                r = con_sl(h1, i, d, c[i], sl, c[i] + d * abs(c[i] - sl), 24, sp, salida)
                if r is not None:
                    out.append((h1.index[i], r))
                break
    return out


def squeeze(h1, sp):
    c = h1.close
    m, s = c.rolling(20).mean(), c.rolling(20).std()
    ancho = (4 * s / m)
    bajo = ancho <= ancho.rolling(120).min() * 1.001
    up, dn = (m + 2 * s).to_numpy(), (m - 2 * s).to_numpy()
    cc, a = c.to_numpy(), bd.atr(h1).to_numpy()
    out, arm, i = [], -999, 150
    while i < len(cc) - 1:
        if bajo.iloc[i]:
            arm = i
        if i - arm <= 10 and a[i] > 0:
            d = 1 if cc[i] > up[i] else (-1 if cc[i] < dn[i] else 0)
            if d:
                r = con_sl(h1, i, d, cc[i], cc[i] - d * a[i], cc[i] + 2 * d * a[i], 24, sp)
                if r is not None:
                    out.append((h1.index[i], r))
                arm = -999
                i += 24
                continue
        i += 1
    return out


# ----------------------------------------------------------------- examen
def tramo(t):
    t = pd.Timestamp(t)
    t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
    return 0 if t < ecrt.C1 else (1 if t < ecrt.C2 else 2)


def linea(ops, etq, min_n=1):
    if not ops:
        print(f"   {etq:<46} sin operaciones")
        return False
    T = pd.DataFrame(ops, columns=["t", "r"]).dropna()
    T["k"] = [tramo(t) for t in T.t]
    partes, ok = [], True
    for k, n in enumerate(("hasta 2025", "2026-1", "2026-2")):
        y = T[T.k == k]
        partes.append(f"{n} {y.r.mean():+.2f}R ({100 * (y.r > 0).mean():.0f}% n{len(y)})" if len(y) else f"{n} —")
        ok &= len(y) >= min_n and y.r.mean() > 0
    print(f"   {etq:<46} " + " | ".join(partes) + ("   ✅ PASA" if ok else ""), flush=True)
    return ok


DIARIAS = {
    "1. Tortugas 20/10": lambda d, sp: tortugas(d, 20, 10, sp),
    "2. Tortugas 55/20": lambda d, sp: tortugas(d, 55, 20, sp),
    "3. Connors RSI-2": connors,
    "4. Bollinger reversión": bollinger,
    "5. Cruce dorado 50/200": lambda d, sp: cruce(d, sp, "dorado"),
    "6. MACD": lambda d, sp: cruce(d, sp, "macd"),
    "7. Supertrend": lambda d, sp: cruce(d, sp, "super"),
    "8. Momentum 12 meses": momentum12,
    "9. Inside bar": ruptura_madre,
    "10. NR7": lambda d, sp: ruptura_madre(d, sp, nr7=True),
}
HORARIAS = {
    "11. Ruptura de Londres": lambda h, sp: ruptura_sesion(h, sp, 0, 7, 12),
    "12. Rango apertura Nueva York": lambda h, sp: ruptura_sesion(h, sp, 14, 15, 19),
    "13. Supertrend 1H": lambda h, sp: cruce(h, sp, "super"),
    "14. Connors RSI-2 1H": lambda h, sp: connors(h, sp),
    "15. MACD 1H a favor EMA200": lambda h, sp: cruce(h, sp, "macd200"),
    "16. Compresión Bollinger 1H": squeeze,
}


def main():
    res = {k: [] for k in (*DIARIAS, *HORARIAS)}
    por_m = {}
    for nombre, (yf_t, ex, _v, sp) in CANDIDATOS.items():
        d1 = bd.velas_yf(yf_t, "1d", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=3700))
        h1 = et.datos(yf_t, ex, "1h")
        print(f"{nombre}: diario {0 if d1 is None else len(d1)} · 1H {0 if h1 is None else len(h1)}", flush=True)
        for est, fn, df in [(k, f, d1) for k, f in DIARIAS.items()] + [(k, f, h1) for k, f in HORARIAS.items()]:
            if df is None or len(df) < 300:
                continue
            try:
                ops = fn(df, sp)
            except Exception as e:  # noqa: BLE001
                print(f"  ! {est} {nombre}: {e}", flush=True)
                continue
            res[est] += ops
            por_m[(est, nombre)] = ops
    print("\n================ TODOS LOS MERCADOS JUNTOS (spread descontado) ================")
    pasan = []
    for est, ops in res.items():
        if linea(ops, est, min_n=30):
            pasan.append(est)
    print("\n================ POR MERCADO (solo cuenta con 20+ operaciones en cada tramo) ================")
    for est in res:
        print(f"\n--- {est}")
        for nombre in CANDIDATOS:
            ops = por_m.get((est, nombre))
            if ops:
                linea(ops, f"{nombre}", min_n=20)
    print("\nRESUMEN: pasan con todos los mercados juntos ->", ", ".join(pasan) if pasan else "ninguna")


if __name__ == "__main__":
    main()
