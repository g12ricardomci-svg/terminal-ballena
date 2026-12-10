# -*- coding: utf-8 -*-
"""
🔬 LABORATORIO 15m: OTRAS FAMILIAS DE REGLAS (10-dic-2026, pedido del usuario: "busca otro tipo de reglas que se puedan
operar en 15 minutos, de todas las formas posibles, en los mercados que me gustan... debe haber una regla").
8 familias clásicas, cada una con su rejilla de parámetros, en 15m con ~2,5 años de velas reales (ccxt):
  1 ORB · ruptura del rango de apertura (Londres 07:00 UTC / Nueva York 13:30 UTC)
  2 ASIA · barrido del rango asiático (00-06 UTC) en Londres y vuelta adentro (Judas swing)
  3 PDH/PDL · barrido del máximo/mínimo del día anterior y vuelta adentro (liquidez)
  4 VWAP · estirado a k desviaciones del VWAP del día y vela de giro → vuelta al VWAP
  5 DONCHIAN · ruptura del máximo/mínimo de N velas a favor de la tendencia
  6 RSI2 · retroceso corto dentro de la tendencia (Connors), salida cuando cierra sobre la EMA 5
  7 SQUEEZE · Bollinger comprimido y ruptura
  8 HORA · la hora del día con sesgo (aprendido SOLO en el entrenamiento)
DISCIPLINA: se elige la mejor variante de cada familia SOLO antes del corte (2025-12-01) y se examina UNA vez después.
Bonferroni sobre 8 familias (p < 0,00625) contra la gemela al azar (misma vela, dirección contraria, mismo cierre).
¿Meseta? las 10 mejores de cada familia en el examen. CORDURA: lo mismo en 3 paseos al azar (lo que da la suerte de
elegir). Costes: spread del bróker + slippage 0,10 ATR (el doble del torneo). No envía nada.
"""
import itertools
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import ballena_torneo as bt
import estudio_torneo as et

CORTE = pd.Timestamp("2025-12-01", tz="UTC")
SLIP = 0.10
PREFERIDOS = ("Oro (XAU)", "Bitcoin", "Ethereum")
OTRAS = ["SOL/USDT", "XRP/USDT", "BNB/USDT", "DOGE/USDT", "ADA/USDT", "AVAX/USDT", "LINK/USDT", "LTC/USDT",
         "DOT/USDT", "TRX/USDT", "BCH/USDT", "ATOM/USDT"]
RNG = np.random.default_rng(1512)


# ─────────── simulación (una operación abierta a la vez por mercado y variante)
def sim(h, l, c, i, d, sl, tp, coste, maxb, salida=None):
    r = abs(c[i] - sl)
    if not r > 0:
        return None
    fin = min(len(c), i + 1 + maxb)
    for j in range(i + 1, fin):
        if (l[j] <= sl) if d > 0 else (h[j] >= sl):
            return -1.0 - coste / r, j
        if (h[j] >= tp) if d > 0 else (l[j] <= tp):
            return abs(tp - c[i]) / r - coste / r, j
        if salida is not None and salida[j]:
            return d * (c[j] - c[i]) / r - coste / r, j
    if fin - i - 1 < maxb:
        return None
    return d * (c[fin - 1] - c[i]) / r - coste / r, fin - 1


def correr(M, ent):
    """ent: lista (i, d, sl, tp, maxb, salida_largos, salida_cortos). → [(t, R, R_gemela)]"""
    h, l, c, a = M["h"], M["l"], M["c"], M["atr"]
    out, libre = [], -1
    for i, d, sl, tp, maxb, sL, sC in ent:
        if i <= libre or not np.isfinite(sl) or not np.isfinite(tp) or a[i] <= 0:
            continue
        coste = M["sp"] + SLIP * a[i]
        s = sim(h, l, c, i, d, sl, tp, coste, maxb, sL if d > 0 else sC)
        if s is None:
            continue
        r, j = s
        rr, rt = abs(c[i] - sl), abs(tp - c[i])
        z = sim(h, l, c, i, -d, c[i] + d * rr, c[i] - d * rt, coste, j - i)       # gemela: al revés, mismo cierre
        out.append((M["t"][i], r, r if z is None else z[0]))
        libre = j
    return out


# ─────────── preparación
def preparar(df, sp):
    df = df.copy()
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    v = df["volume"].to_numpy(float) if "volume" in df else np.ones(len(df))
    v = np.where(v > 0, v, 1.0)
    cs = pd.Series(c, index=df.index)
    e200 = cs.ewm(span=200, adjust=False).mean()
    pend = e200 - e200.shift(48)
    tend = np.where((cs > e200) & (pend > 0), 1, np.where((cs < e200) & (pend < 0), -1, 0))
    dia = df.index.floor("D")
    tp_ = (h + l + c) / 3
    g = pd.DataFrame({"pv": tp_ * v, "v": v, "pv2": tp_ * tp_ * v}, index=df.index).groupby(dia).cumsum()
    vwap = (g.pv / g.v).to_numpy()
    sd = np.sqrt(np.maximum(g.pv2 / g.v - vwap ** 2, 0)).to_numpy()
    D = df.resample("1D").agg({"high": "max", "low": "min", "open": "first", "close": "last"})
    pdh = D.high.shift(1).reindex(dia).to_numpy()
    pdl = D.low.shift(1).reindex(dia).to_numpy()
    delta = np.diff(c, prepend=c[0])
    up = pd.Series(np.maximum(delta, 0)).ewm(alpha=1 / 2, adjust=False).mean()
    dn = pd.Series(np.maximum(-delta, 0)).ewm(alpha=1 / 2, adjust=False).mean()
    rsi2 = (100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50).to_numpy()
    e5 = cs.ewm(span=5, adjust=False).mean().to_numpy()
    m20 = cs.rolling(20).mean()
    s20 = cs.rolling(20).std()
    bbw = (4 * s20 / m20)
    bbp = bbw.rolling(200).rank(pct=True).to_numpy()
    return dict(t=df.index, o=o, h=h, l=l, c=c, atr=bt.atr_w(df), tend=tend, vwap=vwap, sd=sd, pdh=pdh, pdl=pdl,
                rsi2=rsi2, e5=e5, m20=m20.to_numpy(), s20=s20.to_numpy(), bbp=bbp, hora=df.index.hour,
                minuto=df.index.minute, dia=dia, sp=sp)


def filtro_tend(M, i, d, modo):
    return modo == "no" or (modo == "con" and M["tend"][i] == d) or (modo == "contra" and M["tend"][i] == -d)


# ─────────── las 8 familias
def f_orb(M, ses, k, tpm, slm, fil):
    H, MI = (7, 0) if ses == "Londres" else (13, 30)
    h, l, c = M["h"], M["l"], M["c"]
    ini = np.nonzero((M["hora"] == H) & (M["minuto"] == MI))[0]
    ent = []
    for s in ini:
        if s + k + 16 >= len(c):
            break
        rh, rl = h[s:s + k].max(), l[s:s + k].min()
        for i in range(s + k, s + k + 16):
            d = 1 if c[i] > rh else -1 if c[i] < rl else 0
            if d == 0:
                continue
            if filtro_tend(M, i, d, fil):
                sl = (rl if d > 0 else rh) if slm == "opuesto" else (rl + rh) / 2
                ent.append((i, d, sl, c[i] + d * abs(c[i] - sl) * tpm, 16, None, None))
            break
    return ent


def f_asia(M, tpm, fil, fin_h):
    h, l, c, a = M["h"], M["l"], M["c"], M["atr"]
    ent = []
    for s in np.nonzero((M["hora"] == 7) & (M["minuto"] == 0))[0]:
        if s < 28:
            continue
        ah, al = h[s - 28:s].max(), l[s - 28:s].min()
        for i in range(s, min(len(c), s + 4 * (fin_h - 7))):
            d = -1 if (h[i] > ah and c[i] < ah) else 1 if (l[i] < al and c[i] > al) else 0
            if d == 0:
                continue
            if filtro_tend(M, i, d, fil):
                sl = (h[i] + 0.1 * a[i]) if d < 0 else (l[i] - 0.1 * a[i])
                tp = (ah + al) / 2 if tpm == "medio" else (al if d < 0 else ah) if tpm == "otro lado" else c[i] + d * abs(c[i] - sl) * 2
                if (tp - c[i]) * d > 0:
                    ent.append((i, d, sl, tp, 32, None, None))
            break
    return ent


def f_pd(M, tpm, horas, fil):
    h, l, c, a = M["h"], M["l"], M["c"], M["atr"]
    ok_h = np.ones(len(c), bool) if horas == "todas" else (M["hora"] >= 7) & (M["hora"] < 17)
    sw_h = (h > M["pdh"]) & (c < M["pdh"]) & ok_h
    sw_l = (l < M["pdl"]) & (c > M["pdl"]) & ok_h
    ent = []
    for i in np.nonzero(sw_h | sw_l)[0]:
        d = -1 if sw_h[i] else 1
        if not filtro_tend(M, i, d, fil):
            continue
        sl = (h[i] + 0.1 * a[i]) if d < 0 else (l[i] - 0.1 * a[i])
        tp = (M["pdh"][i] + M["pdl"][i]) / 2 if tpm == "medio día ant." else c[i] + d * abs(c[i] - sl) * float(tpm[0])
        if (tp - c[i]) * d > 0:
            ent.append((i, d, sl, tp, 48, None, None))
    return ent


def f_vwap(M, k, slm, fil):
    h, l, c, a, vw, sd, o = M["h"], M["l"], M["c"], M["atr"], M["vwap"], M["sd"], M["o"]
    lejos_arr = (h > vw + k * sd) & (c < o) & (sd > 0)
    lejos_aba = (l < vw - k * sd) & (c > o) & (sd > 0)
    ent = []
    for i in np.nonzero(lejos_arr | lejos_aba)[0]:
        d = -1 if lejos_arr[i] else 1
        if not filtro_tend(M, i, d, fil):
            continue
        sl = (h[i] + slm * a[i]) if d < 0 else (l[i] - slm * a[i])
        ent.append((i, d, sl, vw[i], 32, None, None))
    return ent


def f_donchian(M, n, slm, tpm, fil):
    h, l, c, a = M["h"], M["l"], M["c"], M["atr"]
    hh = pd.Series(h).rolling(n).max().shift(1).to_numpy()
    ll = pd.Series(l).rolling(n).min().shift(1).to_numpy()
    cu = (c > hh) & ~(np.r_[False, c[:-1] > hh[:-1]])
    cd = (c < ll) & ~(np.r_[False, c[:-1] < ll[:-1]])
    ent = []
    for i in np.nonzero(cu | cd)[0]:
        d = 1 if cu[i] else -1
        if filtro_tend(M, i, d, fil):
            sl = c[i] - d * slm * a[i]
            ent.append((i, d, sl, c[i] + d * slm * a[i] * tpm, 96, None, None))
    return ent


def f_rsi2(M, umbral, slm, maxb):
    c, a, r2, e5, t = M["c"], M["atr"], M["rsi2"], M["e5"], M["tend"]
    sL, sC = c > e5, c < e5
    ent = []
    for i in np.nonzero(((t == 1) & (r2 < umbral)) | ((t == -1) & (r2 > 100 - umbral)))[0]:
        d = int(t[i])
        ent.append((i, d, c[i] - d * slm * a[i], c[i] + d * 50 * a[i], maxb, sL, sC))
    return ent


def f_squeeze(M, pct, slm, tpm, fil):
    c, a, m, s, p = M["c"], M["atr"], M["m20"], M["s20"], M["bbp"]
    comp = np.r_[False, p[:-1] <= pct]
    ru = comp & (c > m + 2 * s)
    rd = comp & (c < m - 2 * s)
    ent = []
    for i in np.nonzero(ru | rd)[0]:
        d = 1 if ru[i] else -1
        if filtro_tend(M, i, d, fil):
            sl = m[i] if slm == "media" else c[i] - d * 1.5 * a[i]
            ent.append((i, d, sl, c[i] + d * abs(c[i] - sl) * tpm, 64, None, None))
    return ent


def f_hora(M, hold, tmin, sesgo):
    """sesgo: {(mercado, hora): dir} aprendido SOLO en el entrenamiento (se calcula afuera)."""
    c, a = M["c"], M["atr"]
    ent = []
    for i in np.nonzero(M["minuto"] == 0)[0]:
        d = sesgo.get((int(M["hora"][i]), hold, tmin), 0)
        if d:
            ent.append((i, d, c[i] - d * 1.5 * a[i], c[i] + d * 100 * a[i], hold, None, None))
    return ent


def sesgo_horas(M):
    """Dirección por hora del día según el ENTRENAMIENTO (t-estadístico del retorno de las próximas 'hold' velas)."""
    c = M["c"]
    tr = M["t"] < CORTE
    out = {}
    for hold in (4, 8):
        fut = np.r_[c[hold:] / c[:-hold] - 1, np.full(hold, np.nan)]
        for hh in range(24):
            sel = tr & (M["hora"] == hh) & (M["minuto"] == 0) & np.isfinite(fut)
            x = fut[sel]
            if len(x) < 100:
                continue
            tt = x.mean() / (x.std() / np.sqrt(len(x)))
            for tmin in (2.0, 3.0):
                if abs(tt) >= tmin:
                    out[(hh, hold, tmin)] = int(np.sign(tt))
    return out


FAMILIAS = {
    "1 ORB apertura": (f_orb, list(itertools.product(["Londres", "Nueva York"], [2, 4], [1.0, 1.5, 2.0], ["opuesto", "medio"], ["no", "con"]))),
    "2 ASIA barrido": (f_asia, list(itertools.product(["medio", "otro lado", "2R"], ["no", "con", "contra"], [10, 12]))),
    "3 PDH/PDL barrido": (f_pd, list(itertools.product(["1.5R", "2R", "3R", "medio día ant."], ["todas", "7-17 UTC"], ["no", "con", "contra"]))),
    "4 VWAP vuelta": (f_vwap, list(itertools.product([2.0, 2.5, 3.0], [0.5, 1.0], ["no", "contra"]))),
    "5 DONCHIAN ruptura": (f_donchian, list(itertools.product([20, 48, 96], [1.5, 2.0], [2.0, 3.0], ["no", "con"]))),
    "6 RSI2 retroceso": (f_rsi2, list(itertools.product([5, 10, 15], [2.0, 3.0], [12, 24]))),
    "7 SQUEEZE ruptura": (f_squeeze, list(itertools.product([0.1, 0.2], ["media", "1.5ATR"], [2.0, 3.0], ["no", "con"]))),
    "8 HORA del día": (f_hora, list(itertools.product([4, 8], [2.0, 3.0]))),
}


def todas_ops(args):
    nombre, M = args
    res = {}
    ses = sesgo_horas(M)
    for fam, (fn, grid) in FAMILIAS.items():
        for v in grid:
            ent = fn(M, *v, ses) if fam.startswith("8") else fn(M, *v)
            res[(fam, v)] = [(nombre,) + x for x in correr(M, ent)]
    return nombre, res


def p_gemela(o):
    r = np.array([x[2] for x in o])
    z = np.array([x[3] for x in o])
    sims = np.where(RNG.random((20000, len(r))) < 0.5, r, z).mean(1)
    return sims.mean(), (np.sum(sims >= r.mean()) + 1) / 20001


def linea(o):
    if not o:
        return "sin operaciones"
    r = np.array([x[2] for x in o])
    g, p_ = r[r > 0].sum(), -r[r <= 0].sum()
    curva = np.r_[0, np.cumsum(r)]
    zm, p = p_gemela(o)
    return (f"n={len(r)} · {r.mean():+.3f}R/op · gana {(r > 0).mean() * 100:.0f}% · PF {g / p_ if p_ > 0 else np.inf:.2f} · "
            f"drawdown {(np.maximum.accumulate(curva) - curva).max():.1f}R · total {r.sum():+.1f}R · gemela {zm:+.3f}R · p={p:.4f}")


def cargar():
    import ballena_analista as ba
    import ballena_dorada as bd
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    lista = [(n, merc[n][2], usu.get(n, (None, None))[1]) for n in PREFERIDOS] + [(s.split("/")[0], s, None) for s in OTRAS]
    out = {}
    for nombre, ex, sp in lista:
        try:
            df = bd.velas_ccxt(ex, "15m", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=950))
        except Exception as e:  # noqa: BLE001
            print(f"! {nombre}: {e}", flush=True)
            continue
        if df is None or len(df) < 20000:
            print(f"  {nombre}: sin datos", flush=True)
            continue
        if sp is None:
            sp = float(df.close.median()) * 0.0004
        print(f"  {nombre}: {len(df)} velas desde {df.index[0]:%Y-%m-%d} · spread {sp:.4g}", flush=True)
        out[nombre] = preparar(df, sp)
    import datos_fx
    print("💱 Buscando 15m largos de Forex (validados contra Yahoo 1H)...", flush=True)
    for par in datos_fx.PARES:
        d = datos_fx.fx_15m(par, log=lambda t: print(t, flush=True))
        if d is not None:
            out[par] = preparar(d, usu.get(par, (None, 0.0))[1] or 0.0)
    return out


def informe(res, mercados, etq):
    nfam = len(FAMILIAS)
    print(f"\n================ {etq} · {nfam} familias · elegir antes de {CORTE:%Y-%m-%d} · examen después · "
          f"Bonferroni p < {0.05 / nfam:.5f} ================")
    resumen = []
    for fam, (fn, grid) in FAMILIAS.items():
        filas = []
        for v in grid:
            o = [x for m in mercados for x in res[m][(fam, v)]]
            tr = [x for x in o if x[1] < CORTE]
            if len(tr) >= 100:
                filas.append((np.mean([x[2] for x in tr]), v, o))
        if not filas:
            print(f"\n━━ {fam}: sin variantes con ≥100 operaciones")
            continue
        filas.sort(key=lambda f: -f[0])
        _, v, o = filas[0]
        tr, te = [x for x in o if x[1] < CORTE], [x for x in o if x[1] >= CORTE]
        r10 = [np.mean([x[2] for x in f[2] if x[1] >= CORTE] or [np.nan]) for f in filas[:10]]
        print(f"\n━━ {fam} · elegida {v}")
        print(f"   📘 entrenamiento: {linea(tr)}")
        print(f"   📝 EXAMEN CIEGO:  {linea(te)}")
        print(f"   🏔️ las 10 mejores del entrenamiento en el examen: media {np.nanmean(r10):+.3f}R · ganan {np.mean(np.array(r10) > 0) * 100:.0f}%")
        for m in mercados:
            if m in PREFERIDOS or "/" in m:
                print(f"      {m:<12} examen: {linea([x for x in te if x[0] == m])}")
        if te:
            zm, p = p_gemela(te)
            rte = np.mean([x[2] for x in te])
            resumen.append((rte, fam, v, len(te), p, np.nanmean(r10)))
    print(f"\n   🏆 RANKING del examen ciego ({etq}):")
    for rte, fam, v, n, p, r10 in sorted(resumen, reverse=True):
        ok = rte > 0 and p < 0.05 / nfam and r10 > 0
        print(f"   {fam:<20} {rte:+.3f}R/op · n={n:<5} · p={p:.4f} · hermanas {r10:+.3f}R  " + ("✅✅ PASA" if ok else "❌"))


def main():
    datos = cargar()
    for s in range(3):
        z = et.paseo(90000, 900 + s, "15min")
        z = z.assign(open=z.close.shift(1).fillna(z.open), volume=1.0)
        z.index = pd.date_range("2024-05-01", periods=len(z), freq="15min", tz="UTC")
        datos[f"AZAR{s}"] = preparar(z, 0.0)
    print(f"\nProbando {sum(len(g) for _, g in FAMILIAS.values())} variantes × {len(datos)} series...", flush=True)
    res = {}
    with ProcessPoolExecutor() as px:
        for nombre, r in px.map(todas_ops, list(datos.items())):
            res[nombre] = r
            print(f"  listo {nombre}", flush=True)
    reales = [m for m in res if not m.startswith("AZAR")]
    informe(res, [m for m in reales if m in PREFERIDOS], "TUS MERCADOS (Oro, Bitcoin, Ethereum)")
    fxs = [m for m in reales if "/" in m and m.split("/")[1] in ("USD", "JPY", "CAD", "CHF")]
    if fxs:
        informe(res, fxs, "💱 FOREX (" + ", ".join(fxs) + ")")
        informe(res, [m for m in reales if m in PREFERIDOS] + fxs, "TUS MERCADOS + FOREX")
    informe(res, reales, "TODOS (tus 3 + Forex + 12 criptos)")
    informe(res, [m for m in res if m.startswith("AZAR")], "🧪 CORDURA: PASEOS AL AZAR (aquí nada debería pasar)")


if __name__ == "__main__":
    sys.exit(main())
