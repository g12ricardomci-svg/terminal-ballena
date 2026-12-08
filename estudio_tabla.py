# -*- coding: utf-8 -*-
"""
PRUEBA DE CADA CASILLA DE LA TABLA (indicador TradingView jefa_ballena.pine) haciendole caso sola.
Para cada casilla: % de acierto de la direccion 8 velas despues y resultado en R (TP 1,5 ATR / SL 1 ATR, con spread),
en la parte vieja (60 %) y la reciente (40 %, con 24 velas de separacion). Sin mirar el futuro.
La "Lectura" aqui va sin los macros (DXY, bonos, VIX): solo tendencias 1D/4H/1H, momentum diario y estiramiento 4H.
"""
import sys

import numpy as np
import pandas as pd

import ballena_dorada as bd
from estudio_mercados import CANDIDATOS

H = 8  # velas hacia adelante (igual que horizF)
DIAS = {"15m": 59, "1h": 700}
DIAS_CCXT = {"15m": 240, "1h": 900}
SUPERIOR = {"15m": ("1d", "4h", "1h"), "1h": ("1wk", "1d", "4h")}


def _rs(df, regla):
    return df.resample(regla, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def datos(yf_t, ex, tf):
    desde = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=DIAS_CCXT[tf] if ex else DIAS[tf])
    df = bd.velas_ccxt(ex, tf, desde=desde) if ex else None
    if df is None or len(df) < 500:
        df = bd.velas_yf(yf_t, tf, desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=DIAS[tf]))
    return df


def superior(yf_t, ex, regla, base):
    """Velas del TF mayor. 1h/4h desde 1h; 1d y 1wk de Yahoo (mas historia para la EMA 50)."""
    if regla in ("1h", "4h"):
        h1 = datos(yf_t, ex, "1h")
        return None if h1 is None else (h1 if regla == "1h" else _rs(h1, "4h"))
    d = bd.velas_yf(yf_t, "1d", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=3000))
    if (d is None or len(d) < 60) and ex:
        d = bd.velas_ccxt(ex, "1d", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=1500))
    if d is None:
        return None
    return d if regla == "1d" else _rs(d, "W-MON")


def al_base(serie_sup, idx):
    """Valor de la vela superior YA CERRADA (como [1] con lookahead_on en Pine)."""
    s = serie_sup.shift(1)
    return s.reindex(idx.union(s.index)).ffill().reindex(idx)


def rsi(c, n):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def mom_z(c, n):
    lr = np.log(c / c.shift())
    vol = lr.rolling(120).std() * np.sqrt(n)
    return (np.log(c / c.shift(n)) / vol).fillna(0)


def pivotes(x, izq, der, alto):
    """pivothigh/pivotlow(izq, der): valor confirmado 'der' velas despues."""
    n, out = len(x), np.full(len(x), np.nan)
    for t in range(izq + der, n):
        c = t - der
        v = x[c]
        ven = x[c - izq:t + 1]
        if (alto and v == ven.max() and (ven == v).sum() == 1) or (not alto and v == ven.min() and (ven == v).sum() == 1):
            out[t] = v
    return out


def estructura(h, l, c):
    ph, pl = pivotes(h, 3, 2, True), pivotes(l, 3, 2, False)
    n = len(c)
    estr, barA, barB = np.zeros(n), np.zeros(n, bool), np.zeros(n, bool)
    alto = bajo = np.nan
    eA = eB = 0
    ult, eU = 0, 10 ** 6
    for t in range(n):
        if not np.isnan(ph[t]):
            alto, eA = ph[t], 0
        if not np.isnan(pl[t]):
            bajo, eB = pl[t], 0
        eA += 1
        eB += 1
        eU += 1
        if eA > 35:
            alto = np.nan
        if eB > 35:
            bajo = np.nan
        barA[t] = not np.isnan(bajo) and l[t] < bajo < c[t]
        barB[t] = not np.isnan(alto) and h[t] > alto > c[t]
        if t > 0 and not np.isnan(alto) and c[t] > alto >= c[t - 1]:
            ult, eU, alto = 1, 0, np.nan
        if t > 0 and not np.isnan(bajo) and c[t] < bajo <= c[t - 1]:
            ult, eU, bajo = -1, 0, np.nan
        estr[t] = ult if eU <= 35 else 0
    return estr, barA, barB


def orden(c):
    a, b, z = c.shift(2), c.shift(1), c
    pat = np.select([(a < b) & (b < z), (a < z) & (z < b), (z < a) & (a < b), (b < a) & (a < z), (b < z) & (z < a),
                     (z < b) & (b < a)], [0, 1, 2, 3, 4, 5], -1)
    oh = pd.DataFrame({k: (pat == k).astype(float) for k in range(6)}, index=c.index).rolling(30).sum()
    tot = oh.sum(axis=1)
    p = oh.div(tot.replace(0, np.nan), axis=0)
    ent = -(p * np.log(p.where(p > 0))).sum(axis=1)
    return (1 - ent / np.log(6)).where(tot >= 15)


CRUDO = {}


def casillas(df, sup):
    """Todas las casillas de la tabla, vela a vela (al cierre de cada vela)."""
    o, h, l, c = (df[k] for k in ("open", "high", "low", "close"))
    a = bd.atr(df)
    e20, e50, e200 = (bd.ema(c, n) for n in (20, 50, 200))
    tA, tB, tC = (al_base(np.sign(s["close"] - bd.ema(s["close"], 50)), df.index) for s in sup)
    dd = sup[0] if len(sup[0]) else None
    m20 = al_base(mom_z(dd["close"], 20), df.index).fillna(0)
    m60 = al_base(mom_z(dd["close"], 60), df.index).fillna(0)
    s4 = sup[1]["close"]
    z4h = al_base((s4 - s4.rolling(20).mean()) / s4.rolling(20).std(ddof=0), df.index).fillna(0)
    num = 2 * tA.fillna(0) + 1.5 * tB.fillna(0) + tC.fillna(0) + np.where(m20.abs() >= .5, np.sign(m20), 0) \
        + np.where(m60.abs() >= .5, np.sign(m60), 0)
    den = 6.5 + (z4h.abs() >= 2)
    num = num - (z4h >= 2) + (z4h <= -2)
    score = 100 * num / den

    fondo = np.where((e50 > e200) & (c > e200), 1, np.where((e50 < e200) & (c < e200), -1, 0))
    estr, barA, barB = estructura(h.to_numpy(), l.to_numpy(), c.to_numpy())
    ef = (c - c.shift(20)).abs() / (c - c.shift()).abs().rolling(20).sum()
    ordn = orden(c)
    lr = np.log(c / c.shift())
    vr = lr.rolling(4).sum().rolling(64).var(ddof=0) / (4 * lr.rolling(64).var(ddof=0))
    r14, r2 = rsi(c, 14), rsi(c, 2)
    sma20 = c.rolling(20).mean()
    z20 = ((c - sma20) / c.rolling(20).std(ddof=0)).fillna(0)
    atrMed = a.rolling(100).median()
    bA5 = pd.Series(barA, df.index).rolling(5).sum() > 0
    bB5 = pd.Series(barB, df.index).rolling(5).sum() > 0
    pend = e20 - e20.shift(4)

    def enj(d):
        si = (estr == d).astype(float) + (bA5 if d > 0 else bB5).astype(float) + (ef.fillna(0) >= .18) \
            + (ordn.fillna(0) >= .075) + (vr.fillna(0) >= .92) + (pend * d > 0) + ((r14 - 50) * d > 0) \
            + ((c - sma20) * d > 0) + (a >= atrMed)
        return 100 * si / 9
    enjA, enjB = enj(1), enj(-1)

    hi48, lo48 = h.rolling(48).max(), l.rolling(48).min()
    pos = ((c - lo48) / (hi48 - lo48).replace(0, np.nan) * 100).fillna(50)
    prevL, prevH = l.rolling(8).min().shift(), h.rolling(8).max().shift()
    prevZL, prevZH = z20.rolling(8).min().shift(), z20.rolling(8).max().shift()
    arr, aba = (z20 <= -1.5) | (r2 <= 30), (z20 >= 1.5) | (r2 >= 70)
    v1 = np.where(arr & ~aba, 1, np.where(aba & ~arr, -1, 0))
    v2 = np.where(pos <= 35, 1, np.where(pos >= 65, -1, 0))
    v3 = np.where(barA, 1, np.where(barB, -1, 0))
    v4 = np.where((l < prevL) & (z20 > prevZL) & (z20 < -.8), 1, np.where((h > prevH) & (z20 < prevZH) & (z20 > .8), -1, 0))
    rv = lambda k: (1.5 * (v1 == k) + (v2 == k) + 2 * (v3 == k) + 1.5 * (v4 == k)) / 6 * 100
    revA, revB = pd.Series(rv(1), df.index), pd.Series(rv(-1), df.index)
    revDir = np.where((revA >= 55) & (c > o) & (sma20 - c >= 1.2 * a), 1,
                      np.where((revB >= 55) & (c < o) & (c - sma20 >= 1.2 * a), -1, 0))
    fF = (enjA - enjB + revA - revB) / 2

    sg = lambda x, u: np.where(np.abs(x) >= u, np.sign(x), 0)
    cas = pd.DataFrame({
        "Lectura (score)": sg(score, 10),
        "Lectura fuerte (|score|≥25)": sg(score, 25),
        "Tendencia general (1D)": tA.fillna(0),
        "Tendencia 4H": tB.fillna(0),
        "Tendencia 1H": tC.fillna(0),
        "Tendencia 15M (EMA50/200)": fondo,
        "Enjambre (▲ vs ▼)": sg(enjA - enjB, 10),
        "Enjambre fuerte (≥30 de diferencia)": sg(enjA - enjB, 30),
        "Reversión (▲ vs ▼)": sg(revA - revB, 10),
        "Reversión de verdad (≥55 %, vela y 1,2 ATR)": revDir,
        "Fórmula F (±20)": np.where(fF >= 20, 1, np.where(fF <= -20, -1, 0)),
        "Impulso (8 velas)": np.sign(c - c.shift(H)).fillna(0),
        "Pendiente EMA20": np.sign(pend).fillna(0),
        "EMA 200": np.where(c > e200, 1, -1),
        "Regresa a la media (SMA20)": np.sign(sma20 - c).fillna(0),
    }, index=df.index)
    cas["🧭 Dirección"] = direccion(cas[["Lectura (score)", "Tendencia 15M (EMA50/200)", "Enjambre (▲ vs ▼)",
                                       "Reversión (▲ vs ▼)", "Impulso (8 velas)", "Pendiente EMA20", "EMA 200",
                                       "Tendencia 1H"]].to_numpy(float), c.to_numpy())
    CRUDO.clear()
    CRUDO.update(score=np.asarray(score, float), rev=(revA - revB).to_numpy(), enj=(enjA - enjB).to_numpy(),
                 z20=z20.to_numpy(), atr_rel=(a / atrMed).to_numpy())
    return cas, fF.to_numpy(), a.to_numpy()


def direccion(S, c):
    """La 🧭 Dirección del indicador: aprende en linea el acierto de cada pieza (memoria 0,998) y calibra la suma."""
    n, k = S.shape
    hit, cnt = np.zeros(k), np.zeros(k)
    bN, bUp = np.zeros(5), np.zeros(5)
    dirD, out = np.zeros(n), np.zeros(n)
    binD = lambda x: 0 if x <= -.5 else 1 if x <= -.15 else 2 if x < .15 else 3 if x < .5 else 4
    for t in range(n):
        if t > H + 10:
            mov = np.sign(c[t] - c[t - H])
            if mov != 0:
                p = S[t - H]
                m = p != 0
                cnt[m] = cnt[m] * .998 + 1
                hit[m] = hit[m] * .998 + (p[m] == mov)
                b = binD(dirD[t - H])
                bN[b] += 1
                bUp[b] += mov > 0
        w = np.where(cnt >= 30, hit / np.maximum(cnt, 1e-9) - .5, 0)
        ws = np.abs(w).sum()
        dirD[t] = (w * S[t]).sum() / ws if ws > 0 else 0
        b = binD(dirD[t])
        pUp = 100 * bUp[b] / bN[b] if bN[b] else 50
        out[t] = (1 if pUp >= 55 else -1 if pUp <= 45 else 0) if bN[b] >= 50 else 0
    return out


def resultado_R(df, a, i, d, sp, tp=1.5, sl=1.0):
    """Entra al cierre de i en la direccion d; TP 1,5 ATR, SL 1 ATR, cierra a las H velas. En R, con spread."""
    c0, at = df["close"].iat[i], a[i]
    if not at > 0:
        return None
    hh, ll, cc = df["high"].to_numpy(), df["low"].to_numpy(), df["close"].to_numpy()
    for k in range(i + 1, min(i + H, len(cc) - 1) + 1):
        if (ll[k] <= c0 - sl * at) if d > 0 else (hh[k] >= c0 + sl * at):
            return -1 - sp / at
        if (hh[k] >= c0 + tp * at) if d > 0 else (ll[k] <= c0 - tp * at):
            return tp - sp / at
    return d * (cc[min(i + H, len(cc) - 1)] - c0) / at - sp / at


def medir(df, cas, a, sp):
    c = df["close"].to_numpy()
    n = len(c)
    ini = 300
    corte = ini + int((n - H - ini) * .6)
    fil = {}
    for nom in cas.columns:
        s = cas[nom].to_numpy()
        r = {}
        for parte, (x0, x1) in (("vieja", (ini, corte)), ("reciente", (corte + 24, n - H))):
            idx = [i for i in range(x0, x1) if s[i] != 0 and c[i + H] != c[i]]
            if not idx:
                r[parte] = (0, np.nan, np.nan)
                continue
            ac = np.mean([np.sign(c[i + H] - c[i]) == s[i] for i in idx]) * 100
            # R sin solapar operaciones: una cada H velas
            rr, libre = [], 0
            for i in idx:
                if i >= libre:
                    v = resultado_R(df, a, i, int(s[i]), sp)
                    if v is not None:
                        rr.append(v)
                        libre = i + H
            r[parte] = (len(idx), ac, np.mean(rr) if rr else np.nan)
        fil[nom] = r
    return fil


def llega(df, fF, a):
    """¿Cuantas veces el precio toca la linea 'llega ▲' y 'llega ▼' en las 8 velas? (niveles aprendidos por zona F)."""
    h, l, c = (df[k].to_numpy() for k in ("high", "low", "close"))
    zona = np.where(fF >= 20, 2, np.where(fF <= -20, 0, 1))
    sS, sB, nZ = np.zeros(3), np.zeros(3), np.zeros(3)
    toqS = toqB = tot = 0
    for t in range(len(c)):
        if t >= H and a[t - H] > 0:
            z = zona[t - H]
            sS[z] += (h[t - H + 1:t + 1].max() - c[t - H]) / a[t - H]
            sB[z] += (c[t - H] - l[t - H + 1:t + 1].min()) / a[t - H]
            nZ[z] += 1
        if t + H < len(c) and t > 300 and nZ[zona[t]] >= 30:
            z = zona[t]
            toqS += h[t + 1:t + H + 1].max() >= c[t] + sS[z] / nZ[z] * a[t]
            toqB += l[t + 1:t + H + 1].min() <= c[t] - sB[z] / nZ[z] * a[t]
            tot += 1
    return (100 * toqS / tot, 100 * toqB / tot) if tot else (np.nan, np.nan)


def main():
    tfs = sys.argv[1:] or ["15m", "1h"]
    total = {}
    for tf in tfs:
        print(f"\n{'=' * 100}\nTEMPORALIDAD {tf}  (acierto de direccion a {H} velas · R con TP 1,5 ATR / SL 1 ATR y spread)\n{'=' * 100}")
        for mercado, (yf_t, ex, _valor, sp) in CANDIDATOS.items():
            try:
                df = datos(yf_t, ex, tf)
                if df is None or len(df) < 800:
                    print(f"\n{mercado}: sin datos suficientes")
                    continue
                sup = [superior(yf_t, ex, r, df) for r in SUPERIOR[tf]]
                if any(s is None or len(s) < 60 for s in sup):
                    print(f"\n{mercado}: sin datos del TF mayor")
                    continue
                cas, fF, a = casillas(df, sup)
                fil = medir(df, cas, a, sp)
                ls, lb = llega(df, fF, a)
            except Exception as e:
                print(f"\n{mercado}: error {e}")
                continue
            print(f"\n── {mercado} [{tf}] {len(df)} velas · llega▲ tocada {ls:.0f}% · llega▼ tocada {lb:.0f}%")
            print(f"   {'casilla':46s} {'n vieja':>7s} {'acierto':>8s} {'R':>6s} | {'n rec.':>6s} {'acierto':>8s} {'R':>6s}")
            for nom, r in sorted(fil.items(), key=lambda kv: -np.nan_to_num(kv[1]['reciente'][1])):
                (n0, a0, r0), (n1, a1, r1) = r["vieja"], r["reciente"]
                ok = "✅" if a0 >= 52 and a1 >= 52 and r0 > 0 and r1 > 0 else "  "
                print(f" {ok}{nom:46s} {n0:7d} {a0:7.1f}% {r0:+6.2f} | {n1:6d} {a1:7.1f}% {r1:+6.2f}")
                t = total.setdefault((tf, nom), [])
                t.append((a0, a1, r0, r1))
        print(f"\n{'#' * 100}\nRANKING {tf}: promedio de todos los mercados (las 2 mitades)\n{'#' * 100}")
        filas = []
        for (t_, nom), v in total.items():
            if t_ != tf:
                continue
            v = np.array(v, float)
            filas.append((nom, np.nanmean(v[:, 0]), np.nanmean(v[:, 1]), np.nanmean(v[:, 2]), np.nanmean(v[:, 3]),
                          int(np.sum((v[:, 0] >= 52) & (v[:, 1] >= 52) & (v[:, 2] > 0) & (v[:, 3] > 0))), len(v)))
        for nom, a0, a1, r0, r1, g, m in sorted(filas, key=lambda x: -(x[1] + x[2])):
            print(f"  {nom:46s} acierto vieja {a0:5.1f}% · reciente {a1:5.1f}% · R {r0:+.3f}/{r1:+.3f} · gana en las 2 mitades: {g}/{m} mercados")


if __name__ == "__main__":
    main()
