# -*- coding: utf-8 -*-
"""
SCALPING en 15 MINUTOS y 5 MINUTOS: las estrategias mas usadas del mundo por nuestro examen (pedido del usuario,
9-dic-2026). PRECIOS REALES, spread + medio spread de deslizamiento, UNA operacion a la vez. No envia nada.
  A) Cripto y oro tokenizado (BTC, ETH, PAXG) por ccxt: ~2,5 anos -> tramos hasta 2025 | 2026-1 | 2026-2
  B) TODOS LOS MERCADOS QUE USA EL USUARIO (los 16 del bot + DAX y Russell) por Yahoo: ultimos ~58 dias -> 3 tercios
ESTRATEGIAS (entrada al cierre de la vela de la senal; SL/TP en ATR de esa temporalidad salvo que se diga):
  1. Cruce EMA 9/21 a favor de la EMA 200                  (SL 1 ATR, TP 1,5 ATR)
  2. Rebote en el VWAP del dia a favor de la tendencia      (SL 1 ATR, TP 1,5 ATR)
  3. Vuelta al VWAP desde 2,5 ATR de distancia               (TP el VWAP, SL 1 ATR)
  4. Connors RSI-2 a favor de la EMA 200                     (sale al cruzar la EMA 5, SL 2 ATR, max 12 velas)
  5. Rebote de Bollinger (cierra fuera y vuelve a entrar)    (TP la media, SL 1 ATR)
  6. Rango de apertura de Nueva York (9:30-10:00 NY)         (SL otro lado, TP 2R, cierra 16:00 NY)
  7. Rango de apertura de Londres (8:00-8:30 Londres)        (SL otro lado, TP 2R, cierra 12:00 NY)
  8. Estocastico 5-3-3 sale de sobreventa a favor de EMA 50  (SL 1 ATR, TP 1,5 ATR)
  9. MACD cruza bajo cero a favor de la EMA 200              (SL 1 ATR, TP 1,5 ATR)
 10. FVG (hueco de valor justo): vuelve al hueco a favor EMA 50 (SL 1 ATR, TP 2 ATR)
 11. Silver Bullet (ICT): FVG entre 10 y 11 NY, entra al volver (SL 1 ATR, TP 2 ATR)
 12. Barrido del maximo/minimo de la hora anterior y cierra dentro (SL tras la mecha, TP 2R)
 13. Supertrend (10,3) gira                                   (SL 1 ATR, TP 2 ATR)
 14. Heikin Ashi: 2 velas fuertes tras cambio de color a favor EMA 50 (SL 1 ATR, TP 1,5 ATR)
 15. Ruptura de 20 velas con volumen 1,5x                     (SL 1 ATR, TP 2 ATR)
Maximo 24 velas por operacion. R = ganancia / riesgo (distancia al SL).
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_crt as ecrt
from estudio_mercados import CANDIDATOS

NY = "America/New_York"
MAXV = 24
CRIPTO = {"Bitcoin (BTC)": ("BTC/USDT", 20.0), "Ethereum (ETH)": ("ETH/USDT", 2.0), "Oro (PAXG)": ("PAXG/USDT", 0.3)}


# ----------------------------------------------------------------- motor
def simular(df, senales, sp):
    """senales: lista de (i, d, sl, tp, salida_bool_array_o_None). Una a la vez. Devuelve [(t, R)]."""
    h, l, c = df.high.to_numpy(), df.low.to_numpy(), df.close.to_numpy()
    coste = 1.5 * sp
    out, libre = [], -1
    for i, d, sl, tp, sal in sorted(senales, key=lambda x: x[0]):
        if i <= libre or i + 1 >= len(c):
            continue
        e = c[i]
        r_ = abs(e - sl)
        if not r_ > 0 or not np.isfinite(r_):
            continue
        res, k = None, i
        for k in range(i + 1, min(i + 1 + MAXV, len(c))):
            if (l[k] <= sl) if d > 0 else (h[k] >= sl):
                res = (sl - e) * d
                break
            if tp is not None and ((h[k] >= tp) if d > 0 else (l[k] <= tp)):
                res = (tp - e) * d
                break
            if sal is not None and sal[k]:
                res = (c[k] - e) * d
                break
        if res is None:
            res = (c[k] - e) * d
        out.append((df.index[i], (res - coste) / r_))
        libre = k
    return out


def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def base(df):
    c = df.close
    a = bd.atr(df)
    loc = df.index.tz_convert(NY)
    dia = (loc - pd.Timedelta(hours=17)).normalize()
    v = df.volume.replace(0, np.nan).fillna(1.0)
    pv = (c * v).groupby(dia).cumsum()
    vv = v.groupby(dia).cumsum()
    return {"c": c, "a": a, "e9": ema(c, 9), "e21": ema(c, 21), "e50": ema(c, 50), "e200": ema(c, 200),
            "vwap": pv / vv, "loc": loc, "dia": dia}


def fijo(i, d, c, a, ksl, ktp):
    return (i, d, c - d * ksl * a, c + d * ktp * a, None)


# ----------------------------------------------------------------- estrategias
def s_ema(df, B):
    c, a = B["c"].to_numpy(), B["a"].to_numpy()
    x = np.sign(B["e9"] - B["e21"]).to_numpy()
    t = np.sign(B["c"] - B["e200"]).to_numpy()
    return [fijo(i, int(x[i]), c[i], a[i], 1, 1.5) for i in range(201, len(c))
            if x[i] != x[i - 1] and x[i] == t[i] and a[i] > 0]


def s_vwap_rebote(df, B):
    c, a, w = B["c"].to_numpy(), B["a"].to_numpy(), B["vwap"].to_numpy()
    h, l = df.high.to_numpy(), df.low.to_numpy()
    t = np.sign(B["e50"] - B["e200"]).to_numpy()
    out = []
    for i in range(201, len(c)):
        if not a[i] > 0:
            continue
        if t[i] > 0 and l[i] <= w[i] < c[i] and c[i - 1] > w[i - 1]:
            out.append(fijo(i, 1, c[i], a[i], 1, 1.5))
        elif t[i] < 0 and h[i] >= w[i] > c[i] and c[i - 1] < w[i - 1]:
            out.append(fijo(i, -1, c[i], a[i], 1, 1.5))
    return out


def s_vwap_vuelta(df, B):
    c, a, w = B["c"].to_numpy(), B["a"].to_numpy(), B["vwap"].to_numpy()
    out = []
    for i in range(201, len(c)):
        if not a[i] > 0:
            continue
        dist = (c[i] - w[i]) / a[i]
        if abs(dist) >= 2.5 and abs((c[i - 1] - w[i - 1]) / a[i]) < 2.5:
            d = -1 if dist > 0 else 1
            out.append((i, d, c[i] - d * a[i], w[i], None))
    return out


def s_rsi2(df, B):
    c, a = B["c"], B["a"].to_numpy()
    d_ = c.diff()
    up = d_.clip(lower=0).ewm(alpha=0.5, adjust=False).mean()
    dn = (-d_).clip(lower=0).ewm(alpha=0.5, adjust=False).mean()
    r = (100 - 100 / (1 + up / dn.replace(0, np.nan))).to_numpy()
    cc, e5, e200 = c.to_numpy(), ema(c, 5).to_numpy(), B["e200"].to_numpy()
    sal_l, sal_c = cc > e5, cc < e5
    out = []
    for i in range(201, len(cc)):
        if not a[i] > 0:
            continue
        if cc[i] > e200[i] and r[i] < 5:
            out.append((i, 1, cc[i] - 2 * a[i], None, sal_l))
        elif cc[i] < e200[i] and r[i] > 95:
            out.append((i, -1, cc[i] + 2 * a[i], None, sal_c))
    return out


def s_bollinger(df, B):
    c = B["c"]
    m, s = c.rolling(20).mean().to_numpy(), c.rolling(20).std().to_numpy()
    cc, a = c.to_numpy(), B["a"].to_numpy()
    out = []
    for i in range(22, len(cc)):
        if not a[i] > 0:
            continue
        if cc[i - 1] < m[i - 1] - 2 * s[i - 1] and cc[i] > m[i] - 2 * s[i]:
            out.append((i, 1, cc[i] - a[i], m[i], None))
        elif cc[i - 1] > m[i - 1] + 2 * s[i - 1] and cc[i] < m[i] + 2 * s[i]:
            out.append((i, -1, cc[i] + a[i], m[i], None))
    return out


def s_orb(df, B, zona, h0, m0, minutos, h_ent, h_cierre):
    """Rango de apertura en hora local de 'zona'; primer cierre fuera antes de h_ent (hora NY); cierra a h_cierre NY."""
    loc = df.index.tz_convert(zona)
    ny = B["loc"]
    mins = (loc.hour * 60 + loc.minute).to_numpy()
    hny = (ny.hour + ny.minute / 60).to_numpy()
    fecha = loc.normalize()
    h, l, c = df.high.to_numpy(), df.low.to_numpy(), df.close.to_numpy()
    sal = hny >= h_cierre
    out = []
    ini = h0 * 60 + m0
    for _f, idx in pd.Series(np.arange(len(c)), index=fecha).groupby(level=0):
        ix = idx.to_numpy()
        r = ix[(mins[ix] >= ini) & (mins[ix] < ini + minutos)]
        if len(r) == 0:
            continue
        H, L = h[r].max(), l[r].min()
        for i in ix[(mins[ix] >= ini + minutos) & (hny[ix] < h_ent)]:
            d = 1 if c[i] > H else (-1 if c[i] < L else 0)
            if d:
                sl = L if d > 0 else H
                out.append((i, d, sl, c[i] + 2 * d * abs(c[i] - sl), sal))
                break
    return out


def s_stoch(df, B):
    c, h, l = B["c"], df.high, df.low
    k = (100 * (c - l.rolling(5).min()) / (h.rolling(5).max() - l.rolling(5).min()).replace(0, np.nan)).rolling(3).mean()
    dd = k.rolling(3).mean()
    k, dd, cc, a, e50 = k.to_numpy(), dd.to_numpy(), c.to_numpy(), B["a"].to_numpy(), B["e50"].to_numpy()
    out = []
    for i in range(60, len(cc)):
        if not a[i] > 0:
            continue
        if cc[i] > e50[i] and k[i - 1] < 20 and k[i] > dd[i] and k[i - 1] <= dd[i - 1]:
            out.append(fijo(i, 1, cc[i], a[i], 1, 1.5))
        elif cc[i] < e50[i] and k[i - 1] > 80 and k[i] < dd[i] and k[i - 1] >= dd[i - 1]:
            out.append(fijo(i, -1, cc[i], a[i], 1, 1.5))
    return out


def s_macd(df, B):
    c = B["c"]
    mc = ema(c, 12) - ema(c, 26)
    sg = ema(mc, 9)
    mc, sg, cc, a, e200 = mc.to_numpy(), sg.to_numpy(), c.to_numpy(), B["a"].to_numpy(), B["e200"].to_numpy()
    out = []
    for i in range(201, len(cc)):
        if not a[i] > 0:
            continue
        if cc[i] > e200[i] and mc[i] < 0 and mc[i] > sg[i] and mc[i - 1] <= sg[i - 1]:
            out.append(fijo(i, 1, cc[i], a[i], 1, 1.5))
        elif cc[i] < e200[i] and mc[i] > 0 and mc[i] < sg[i] and mc[i - 1] >= sg[i - 1]:
            out.append(fijo(i, -1, cc[i], a[i], 1, 1.5))
    return out


def s_fvg(df, B, ventana=None):
    h, l = df.high.to_numpy(), df.low.to_numpy()
    cc, a, e50 = B["c"].to_numpy(), B["a"].to_numpy(), B["e50"].to_numpy()
    hny = (B["loc"].hour + B["loc"].minute / 60).to_numpy()
    out = []
    for j in range(52, len(cc) - 1):
        if ventana and not (ventana[0] <= hny[j] < ventana[1]):
            continue
        if l[j] > h[j - 2]:
            d, borde = 1, h[j - 2]
        elif h[j] < l[j - 2]:
            d, borde = -1, l[j - 2]
        else:
            continue
        if not ventana and (cc[j] - e50[j]) * d <= 0:
            continue
        for i in range(j + 1, min(j + 21, len(cc))):
            if (l[i] <= borde) if d > 0 else (h[i] >= borde):
                if a[i] > 0 and (cc[i] - borde) * d > -0.5 * a[i]:
                    out.append(fijo(i, d, cc[i], a[i], 1, 2))
                break
    return out


def s_barrido_hora(df, B):
    h1 = ecrt.velas(df, 1, 0)
    ph = h1.high.shift(1).reindex(df.index, method="ffill").to_numpy()
    pl = h1.low.shift(1).reindex(df.index, method="ffill").to_numpy()
    h, l, cc, a = df.high.to_numpy(), df.low.to_numpy(), B["c"].to_numpy(), B["a"].to_numpy()
    out = []
    for i in range(30, len(cc)):
        if not a[i] > 0 or not np.isfinite(ph[i]):
            continue
        if h[i] > ph[i] and cc[i] < ph[i]:
            sl = h[i] + 0.1 * a[i]
            out.append((i, -1, sl, cc[i] - 2 * (sl - cc[i]), None))
        elif l[i] < pl[i] and cc[i] > pl[i]:
            sl = l[i] - 0.1 * a[i]
            out.append((i, 1, sl, cc[i] + 2 * (cc[i] - sl), None))
    return out


def s_supertrend(df, B):
    h, l, c = df.high.to_numpy(), df.low.to_numpy(), df.close.to_numpy()
    a = bd.atr(df, 10).to_numpy()
    mid = (h + l) / 2
    up, dn = mid - 3 * a, mid + 3 * a
    fu, fd = up.copy(), dn.copy()
    tr = np.ones(len(c), int)
    for i in range(1, len(c)):
        if not (np.isfinite(fu[i - 1]) and np.isfinite(fd[i - 1])):
            continue
        fu[i] = max(up[i], fu[i - 1]) if c[i - 1] > fu[i - 1] else up[i]
        fd[i] = min(dn[i], fd[i - 1]) if c[i - 1] < fd[i - 1] else dn[i]
        tr[i] = 1 if c[i] > fd[i - 1] else (-1 if c[i] < fu[i - 1] else tr[i - 1])
    aa = B["a"].to_numpy()
    return [fijo(i, int(tr[i]), c[i], aa[i], 1, 2) for i in range(30, len(c)) if tr[i] != tr[i - 1] and aa[i] > 0]


def s_heikin(df, B):
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    hc = (o + h + l + c) / 4
    ho = np.empty(len(c))
    ho[0] = (o[0] + c[0]) / 2
    for i in range(1, len(c)):
        ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    hl, hh = np.minimum(l, np.minimum(ho, hc)), np.maximum(h, np.maximum(ho, hc))
    col = np.sign(hc - ho)
    a, e50 = B["a"].to_numpy(), B["e50"].to_numpy()
    out = []
    for i in range(55, len(c)):
        if not a[i] > 0:
            continue
        if col[i] > 0 and col[i - 1] > 0 and col[i - 2] < 0 and hl[i] >= min(ho[i], hc[i]) and c[i] > e50[i]:
            out.append(fijo(i, 1, c[i], a[i], 1, 1.5))
        elif col[i] < 0 and col[i - 1] < 0 and col[i - 2] > 0 and hh[i] <= max(ho[i], hc[i]) and c[i] < e50[i]:
            out.append(fijo(i, -1, c[i], a[i], 1, 1.5))
    return out


def s_ruptura_vol(df, B):
    h, l = df.high.rolling(20).max().shift().to_numpy(), df.low.rolling(20).min().shift().to_numpy()
    v = df.volume.to_numpy()
    vm = df.volume.rolling(20).mean().shift().to_numpy()
    cc, a = B["c"].to_numpy(), B["a"].to_numpy()
    out = []
    for i in range(25, len(cc)):
        if not a[i] > 0 or not vm[i] > 0 or v[i] < 1.5 * vm[i]:
            continue
        if cc[i] > h[i]:
            out.append(fijo(i, 1, cc[i], a[i], 1, 2))
        elif cc[i] < l[i]:
            out.append(fijo(i, -1, cc[i], a[i], 1, 2))
    return out


ESTRATEGIAS = {
    "1. Cruce EMA 9/21 + EMA200": s_ema,
    "2. Rebote en VWAP": s_vwap_rebote,
    "3. Vuelta al VWAP": s_vwap_vuelta,
    "4. Connors RSI-2": s_rsi2,
    "5. Rebote Bollinger": s_bollinger,
    "6. Apertura Nueva York (30 min)": lambda d, B: s_orb(d, B, NY, 9, 30, 30, 12, 16),
    "7. Apertura Londres (30 min)": lambda d, B: s_orb(d, B, "Europe/London", 8, 0, 30, 8, 12),
    "8. Estocástico 5-3-3": s_stoch,
    "9. MACD + EMA200": s_macd,
    "10. FVG a favor EMA50": s_fvg,
    "11. Silver Bullet (10-11 NY)": lambda d, B: s_fvg(d, B, ventana=(10, 11)),
    "12. Barrido hora anterior": s_barrido_hora,
    "13. Supertrend": s_supertrend,
    "14. Heikin Ashi": s_heikin,
    "15. Ruptura 20 velas + volumen": s_ruptura_vol,
}


# ----------------------------------------------------------------- examen
def tramos_fecha(t):
    t = pd.DatetimeIndex(t)
    return np.where(t < ecrt.C1, 0, np.where(t < ecrt.C2, 1, 2))


def linea(ops, etq, cortes=None, min_n=20):
    if not ops:
        print(f"   {etq:<44} sin operaciones")
        return False
    T = pd.DataFrame(ops, columns=["t", "r"])
    k = tramos_fecha(T.t) if cortes is None else np.where(T.t < cortes[0], 0, np.where(T.t < cortes[1], 1, 2))
    nombres = ("hasta 2025", "2026-1", "2026-2") if cortes is None else ("tercio 1", "tercio 2", "tercio 3")
    partes, ok = [], True
    for j, n in enumerate(nombres):
        y = T.r[k == j]
        partes.append(f"{n} {y.mean():+.2f}R ({100 * (y > 0).mean():.0f}% n{len(y)})" if len(y) else f"{n} —")
        ok &= len(y) >= min_n and y.mean() > 0
    print(f"   {etq:<44} " + " | ".join(partes) + ("   ✅ PASA" if ok else ""), flush=True)
    return ok


def correr(datos, cortes, titulo):
    """datos: {mercado: (df, spread)}."""
    print(f"\n================ {titulo} ================", flush=True)
    todo, por_m, pasan = {k: [] for k in ESTRATEGIAS}, {}, []
    for m, (df, sp) in datos.items():
        B = base(df)
        for k, fn in ESTRATEGIAS.items():
            try:
                ops = simular(df, fn(df, B), sp)
            except Exception as e:  # noqa: BLE001
                print(f"  ! {k} {m}: {e}", flush=True)
                continue
            todo[k] += ops
            por_m[(k, m)] = ops
    for k, ops in todo.items():
        if linea(ops, k, cortes, min_n=30):
            pasan.append(k)
    for k in todo:
        mejores = [m for m in datos if por_m.get((k, m)) and linea_silenciosa(por_m[(k, m)], cortes)]
        if mejores:
            print(f"      {k}: pasa en {', '.join(mejores)}")
            for m in mejores:
                linea(por_m[(k, m)], f"         {m}", cortes, min_n=20)
    print(f"   -> pasan con todos juntos: {', '.join(pasan) if pasan else 'ninguna'}", flush=True)


def linea_silenciosa(ops, cortes):
    T = pd.DataFrame(ops, columns=["t", "r"])
    k = tramos_fecha(T.t) if cortes is None else np.where(T.t < cortes[0], 0, np.where(T.t < cortes[1], 1, 2))
    return all((k == j).sum() >= 20 and T.r[k == j].mean() > 0 for j in range(3))


def mercados_usuario():
    """Los mercados del bot (brujula + jefa + COMBO) con su ticker de Yahoo y su spread."""
    import ballena_analista as ba
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    noms = list(dict.fromkeys(ba.BRUJULA_MERCADOS + list(ba.MERCADOS) + list(ba.COMBO_EXTRA)))
    yf2sp = {v[0]: v[3] for v in CANDIDATOS.values()}
    out = {}
    for n in noms:
        yf_t, ref = merc[n][1], merc[n][0] or n
        sp = yf2sp.get(yf_t) or ba.EXTRA_DORADA.get(ref, {}).get("spread") or {"^FTSE": 1.0}.get(yf_t)
        if sp:
            out[n] = (yf_t, sp)
    return out


def main():
    ahora = pd.Timestamp.now(tz="UTC")
    for tf in ("15m", "5m"):
        dias = 1000 if tf == "15m" else 900
        datos = {}
        for m, (sym, sp) in CRIPTO.items():
            df = bd.velas_ccxt(sym, tf, desde=ahora - pd.Timedelta(days=dias))
            print(f"{tf} {m}: {0 if df is None else len(df)} velas desde {None if df is None else df.index[0]}", flush=True)
            if df is not None and len(df) > 5000:
                datos[m] = (df, sp)
        if datos:
            correr(datos, None, f"A) {tf} · CRIPTO Y ORO (PAXG) · ~2,5 años · hasta 2025 | 2026-1 | 2026-2")
        ini = ahora - pd.Timedelta(days=58)
        cortes = [ini + (ahora - ini) * j / 3 for j in (1, 2)]
        datos = {}
        for m, (yf_t, sp) in mercados_usuario().items():
            df = bd.velas_yf(yf_t, tf, desde=ini)
            if df is not None and len(df) > 500:
                datos[m] = (df, sp)
        print(f"{tf} Yahoo: {len(datos)} mercados", flush=True)
        if datos:
            correr(datos, cortes, f"B) {tf} · TUS {len(datos)} MERCADOS · últimos 58 días en tercios")


if __name__ == "__main__":
    main()
