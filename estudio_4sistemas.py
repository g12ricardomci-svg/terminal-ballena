# -*- coding: utf-8 -*-
"""
🧪 LOS 4 SISTEMAS PROPUESTOS POR EL USUARIO (10-dic-2026), con SU protocolo:
  1 SQUEEZE: EMA100 de 4H · Bollinger(20,2) dentro de Keltner(20,1.5) >= 6 velas · vela con cuerpo > 65 % que cierra
    fuera de la Bollinger a favor · SL 2 ATR · TP 3R.
  2 APERTURA NY: a favor de la apertura diaria y de la EMA50 de 4H · rango de 08:00-09:00 Nueva York (4 velas) menor a
    1,5 ATR(14) de 1H · ruptura con envolvente o cuerpo sólido · SL 2 ATR · TP 3R · cierre al final de la sesión (16:00 NY).
  3 BARRIDO: 4H con mínimos crecientes y RSI14 > 50 (ventas: al revés) · ADX14 de 1H > 22 · la vela (o la siguiente)
    barre el mínimo de 20 velas y cierra arriba con envolvente o martillo (mecha > 50 %) · SL 1,8 ATR bajo el barrido · TP 3R.
  4 VWAP: 4H sobre EMA50 y sobre el VWAP semanal · ATR14 > su media de 20 · el precio bajó del VWAP diario con RSI7 < 25
    y entra cuando lo recupera con vela verde fuerte · SL 2 ATR · TP 2,5R / 3R.
PROTOCOLO (el del usuario): cada uno por separado · Bitcoin, Oro, Ethereum y los pares de Forex en 15m · comisiones al doble · BLOQUE VIEJO
2024 → abr-2026 con 27 hermanas (SL 1,5/2/2,5 ATR × TP 2,5/3/3,5R × un parámetro propio). Si menos del 60 % de las
hermanas gana en el bloque viejo, se DESCARTA sin mirar el examen. Las que siguen: la regla tal cual la propuso el usuario
(prerregistrada) y la mejor hermana del bloque viejo se examinan UNA vez en lo nuevo (abr-2026 → hoy).
Gemela al azar y Bonferroni sobre 4 sistemas (p < 0,0125). Y la cartera junto a F6. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import ballena_torneo as bt
import estudio_15m as e15

CORTE = pd.Timestamp("2026-04-01", tz="UTC")
MERCADOS = ("Oro (XAU)", "Bitcoin", "Ethereum")


def htf(df, regla, cols):
    """Columnas de una temporalidad mayor, alineadas a cada vela de 15m SOLO con velas ya cerradas."""
    H = bt.rs(df.assign(volume=df.get("volume", 1.0)), regla)
    X = cols(H)
    X.index = X.index + pd.Timedelta(regla)                    # disponible al cierre de la vela mayor
    cierre15 = df.index + pd.Timedelta("15min")
    return X.reindex(X.index.union(cierre15)).ffill().reindex(cierre15).set_axis(df.index)


def rsi(c, n):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def adx(H, n=14):
    h, l, c = H.high, H.low, H.close
    up, dn = h.diff(), -l.diff()
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    ndm = np.where((dn > up) & (dn > 0), dn, 0.0)
    tr = np.maximum(h - l, np.maximum((h - c.shift()).abs(), (l - c.shift()).abs()))
    a = tr.ewm(alpha=1 / n, adjust=False).mean()
    pdi = 100 * pd.Series(pdm, index=H.index).ewm(alpha=1 / n, adjust=False).mean() / a
    ndi = 100 * pd.Series(ndm, index=H.index).ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False).mean()


def preparar(df, sp):
    M = e15.preparar(df, sp)
    c = df.close
    o, h, l = df.open, df.high, df.low
    rg = (h - l).replace(0, np.nan)
    M["cuerpo"] = ((c - o).abs() / rg).fillna(0).to_numpy()
    M["verde"] = (c > o).to_numpy()
    # 4H: EMA100, EMA50, RSI14, mínimos / máximos crecientes
    X4 = htf(df, "4h", lambda H: pd.DataFrame({
        "c4": H.close, "e100": H.close.ewm(span=100, adjust=False).mean(), "e50": H.close.ewm(span=50, adjust=False).mean(),
        "rsi4": rsi(H.close, 14),
        "minc": (H.low.rolling(6).min() > H.low.shift(6).rolling(6).min()).astype(float),
        "maxd": (H.high.rolling(6).max() < H.high.shift(6).rolling(6).max()).astype(float)}))
    for k in X4:
        M[k] = X4[k].to_numpy()
    X1 = htf(df, "1h", lambda H: pd.DataFrame({"adx1": adx(H), "atr1": pd.Series(bt.atr_w(H), index=H.index)}))
    M["adx1"], M["atr1"] = X1.adx1.to_numpy(), X1.atr1.to_numpy()
    # Bollinger (20,2) dentro de Keltner (20,1.5) · velas seguidas en compresión
    m20, s20 = c.rolling(20).mean(), c.rolling(20).std()
    tr = np.maximum(h - l, np.maximum((h - c.shift()).abs(), (l - c.shift()).abs()))
    e20, a20 = c.ewm(span=20, adjust=False).mean(), tr.ewm(alpha=1 / 20, adjust=False).mean()
    dentro = ((m20 + 2 * s20) < (e20 + 1.5 * a20)) & ((m20 - 2 * s20) > (e20 - 1.5 * a20))
    racha = dentro.groupby((~dentro).cumsum()).cumsum()
    M["sq_racha_prev"] = racha.shift(1).fillna(0).to_numpy()
    M["bbu"], M["bbl"] = (m20 + 2 * s20).to_numpy(), (m20 - 2 * s20).to_numpy()
    # VWAP semanal (desde el lunes UTC) y RSI7 · ATR sobre su media
    v = df["volume"].where(df["volume"] > 0, 1.0) if "volume" in df else pd.Series(1.0, index=df.index)
    tp_ = (h + l + c) / 3
    sem = df.index.to_period("W-SUN").start_time.tz_localize("UTC")
    gw = pd.DataFrame({"pv": tp_ * v, "v": v}, index=df.index).groupby(sem).cumsum()
    M["vwap_sem"] = (gw.pv / gw.v).to_numpy()
    M["rsi7"] = rsi(c, 7).fillna(50).to_numpy()
    at = pd.Series(M["atr"], index=df.index)
    M["atr_vivo"] = (at > at.rolling(20).mean()).to_numpy()
    # apertura del día y hora de Nueva York
    M["open_dia"] = df.open.groupby(df.index.floor("D")).transform("first").to_numpy()
    ny = df.index.tz_convert("America/New_York")
    M["ny_h"], M["ny_m"], M["ny_dia"] = ny.hour, ny.minute, ny.normalize()
    M["low20"] = l.rolling(20).min().shift(1).to_numpy()
    M["high20"] = h.rolling(20).max().shift(1).to_numpy()
    return M


# ─────────── los 4 sistemas (slm = SL en ATR, tpm = TP en R, extra = el parámetro propio de cada uno)
def s_squeeze(M, slm, tpm, min_velas=6, cuerpo=0.65):
    c, a = M["c"], M["atr"]
    ent = []
    sube = (M["c4"] > M["e100"])
    baja = (M["c4"] < M["e100"])
    ok = (M["sq_racha_prev"] >= min_velas) & (M["cuerpo"] > cuerpo)
    for i in np.nonzero(ok & ((sube & (c > M["bbu"]) & M["verde"]) | (baja & (c < M["bbl"]) & ~M["verde"])))[0]:
        d = 1 if c[i] > M["bbu"][i] else -1
        ent.append((i, d, c[i] - d * slm * a[i], c[i] + d * slm * a[i] * tpm, 96, None, None))
    return ent


def s_apertura(M, slm, tpm, lim=1.5):
    h, l, c, o, a = M["h"], M["l"], M["c"], M["o"], M["atr"]
    ent = []
    for s in np.nonzero((M["ny_h"] == 8) & (M["ny_m"] == 0))[0]:
        if s + 4 >= len(c):
            break
        rh, rl = h[s:s + 4].max(), l[s:s + 4].min()
        if not (M["atr1"][s + 3] > 0) or rh - rl >= lim * M["atr1"][s + 3]:
            continue
        fin = s + 4 + 28                                       # 09:00 → 16:00 NY
        for i in range(s + 4, min(fin, len(c))):
            d = 1 if c[i] > rh else -1 if c[i] < rl else 0
            if d == 0:
                continue
            env = (d > 0 and c[i] > o[i] and c[i - 1] < o[i - 1] and o[i] <= c[i - 1] and c[i] >= o[i - 1]) or \
                  (d < 0 and c[i] < o[i] and c[i - 1] > o[i - 1] and o[i] >= c[i - 1] and c[i] <= o[i - 1])
            solido = M["cuerpo"][i] >= 0.6 and (c[i] > o[i]) == (d > 0)
            tend = (c[i] - M["open_dia"][i]) * d > 0 and (M["c4"][i] - M["e50"][i]) * d > 0
            if (env or solido) and tend:
                ent.append((i, d, c[i] - d * slm * a[i], c[i] + d * slm * a[i] * tpm, fin - i, None, None))
            break
    return ent


def s_barrido(M, slm, tpm, adx_min=22):
    h, l, c, o, a = M["h"], M["l"], M["c"], M["o"], M["atr"]
    rg = np.maximum(h - l, 1e-12)
    mecha_inf = (np.minimum(o, c) - l) / rg
    mecha_sup = (h - np.maximum(o, c)) / rg
    env_alc = (c > o) & np.r_[False, c[:-1] < o[:-1]] & (o <= np.r_[np.nan, c[:-1]]) & (c >= np.r_[np.nan, o[:-1]])
    env_baj = (c < o) & np.r_[False, c[:-1] > o[:-1]] & (o >= np.r_[np.nan, c[:-1]]) & (c <= np.r_[np.nan, o[:-1]])
    pat_alc = env_alc | (mecha_inf > 0.5)
    pat_baj = env_baj | (mecha_sup > 0.5)
    L20, H20 = M["low20"], M["high20"]
    # barrido en esta vela o en la anterior, y esta cierra de vuelta con el patrón
    bar_l = (l < L20) | np.r_[False, (l[:-1] < L20[:-1])]
    bar_h = (h > H20) | np.r_[False, (h[:-1] > H20[:-1])]
    nivel_l = np.where(l < L20, L20, np.r_[np.nan, L20[:-1]])
    nivel_h = np.where(h > H20, H20, np.r_[np.nan, H20[:-1]])
    largo = bar_l & (c > nivel_l) & pat_alc & (M["minc"] == 1) & (M["rsi4"] > 50) & (M["adx1"] > adx_min)
    corto = bar_h & (c < nivel_h) & pat_baj & (M["maxd"] == 1) & (M["rsi4"] < 50) & (M["adx1"] > adx_min)
    ent = []
    for i in np.nonzero(largo | corto)[0]:
        d = 1 if largo[i] else -1
        ext = min(l[i], l[i - 1]) if d > 0 else max(h[i], h[i - 1])
        sl = ext - d * slm * a[i]
        ent.append((i, d, sl, c[i] + d * abs(c[i] - sl) * tpm, 96, None, None))
    return ent


def s_vwap(M, slm, tpm, rsi_min=25, ventana=8):
    c, a, vw = M["c"], M["atr"], M["vwap"]
    sube = (M["c4"] > M["e50"]) & (M["c4"] > M["vwap_sem"])
    baja = (M["c4"] < M["e50"]) & (M["c4"] < M["vwap_sem"])
    abajo = (c < vw) & (M["rsi7"] < rsi_min)
    arriba = (c > vw) & (M["rsi7"] > 100 - rsi_min)
    arm_l = pd.Series(abajo).rolling(ventana, min_periods=1).max().shift(1).fillna(0).to_numpy() > 0
    arm_c = pd.Series(arriba).rolling(ventana, min_periods=1).max().shift(1).fillna(0).to_numpy() > 0
    rec_l = (c > vw) & np.r_[False, c[:-1] <= vw[:-1]] & M["verde"] & (M["cuerpo"] >= 0.6)
    rec_c = (c < vw) & np.r_[False, c[:-1] >= vw[:-1]] & ~M["verde"] & (M["cuerpo"] >= 0.6)
    largo = sube & M["atr_vivo"] & arm_l & rec_l
    corto = baja & M["atr_vivo"] & arm_c & rec_c
    ent = []
    for i in np.nonzero(largo | corto)[0]:
        d = 1 if largo[i] else -1
        ent.append((i, d, c[i] - d * slm * a[i], c[i] + d * slm * a[i] * tpm, 96, None, None))
    return ent


SL_ = [1.5, 2.0, 2.5]
TP_ = [2.5, 3.0, 3.5]
SISTEMAS = {
    "1 SQUEEZE ruptura": (s_squeeze, (2.0, 3.0, 6), list(itertools.product(SL_, TP_, [4, 6, 8]))),
    "2 APERTURA Nueva York": (s_apertura, (2.0, 3.0, 1.5), list(itertools.product(SL_, TP_, [1.0, 1.5, 2.0]))),
    "3 BARRIDO de liquidez": (s_barrido, (1.8, 3.0, 22), list(itertools.product([1.3, 1.8, 2.3], TP_, [18, 22, 26]))),
    "4 VWAP snapback": (s_vwap, (2.0, 3.0, 25), list(itertools.product(SL_, TP_, [20, 25, 30]))),
}


def main():
    import estudio_f4 as f4
    import ballena_analista as ba
    import ballena_dorada as bd
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    datos, crudos = {}, {}
    import datos_fx
    fx = {}
    print("💱 Buscando 15m largos de Forex (validados contra Yahoo 1H)...", flush=True)
    for par in datos_fx.PARES:
        d = datos_fx.fx_15m(par, log=lambda t: print(t, flush=True))
        if d is not None:
            fx[par] = d
    for n in list(MERCADOS) + list(fx):
        df = fx[n] if n in fx else bd.velas_ccxt(merc[n][2], "15m", desde=ahora - pd.Timedelta(days=950))
        if df is None or len(df) < 20000:
            print(f"  {n}: sin datos", flush=True)
            continue
        sp = usu.get(n, (None, 0.0))[1] or 0.0
        print(f"  {n}: {len(df)} velas desde {df.index[0]:%Y-%m-%d} · spread {sp}", flush=True)
        datos[n] = preparar(df, sp)
        crudos[n] = (df, sp)
    umbral = 0.05 / len(SISTEMAS)
    viejo = lambda o: [x for x in o if x[1] < CORTE]
    nuevo = lambda o: [x for x in o if x[1] >= CORTE]
    cartera = {}
    for nom, (fn, base, grid) in SISTEMAS.items():
        print(f"\n━━━━━━━━ {nom} ━━━━━━━━")
        res = {}
        for v in sorted(set(grid) | {base}):
            res[v] = [(m,) + x for m, M in datos.items() for x in e15.correr(M, fn(M, *v))]
        tabla = [(np.mean([x[2] for x in viejo(o)]) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), v) for v, o in res.items() if v in grid]
        exps = np.array([t[0] for t in tabla])
        gana = np.nanmean(exps > 0) * 100 if np.isfinite(exps).any() else 0
        print(f"   🏔️ hermanas en el BLOQUE VIEJO (2024 → abr-2026): {np.isfinite(exps).sum()} con ≥30 operaciones · "
              f"ganan {gana:.0f}% · mediana {np.nanmedian(exps):+.3f}R")
        print(f"   📘 regla TAL CUAL en el bloque viejo: {e15.linea(viejo(res[base]))}")
        for m in datos:
            print(f"      {m:<12} {e15.linea([x for x in viejo(res[base]) if x[0] == m])}")
        if gana < 60:
            print(f"   ❌ DESCARTADA antes del examen (protocolo: menos del 60 % de hermanas gana). No se mira lo nuevo.")
            continue
        print("   ✅ pasa el filtro de meseta → EXAMEN CIEGO (abr-2026 → hoy), una vez:")
        tabla.sort(key=lambda t: -np.nan_to_num(t[0], nan=-9))
        mejor = tabla[0][2]
        for etq, v in (("regla TAL CUAL (prerregistrada)", base), (f"mejor hermana del bloque viejo {mejor}", mejor)):
            te = nuevo(res[v])
            ok = ""
            if te:
                _, p = e15.p_gemela(te)
                ok = "   ✅✅ PASA" if np.mean([x[2] for x in te]) > 0 and p < umbral else "   ❌ no pasa"
            print(f"   📝 {etq}: {e15.linea(te)}{ok}")
            for m in datos:
                print(f"         {m:<12} {e15.linea([x for x in te if x[0] == m])}")
            if v == base:
                cartera[nom] = res[base]
        r10 = [np.mean([x[2] for x in nuevo(res[t[2]])] or [np.nan]) for t in tabla[:10]]
        print(f"   🏔️ las 10 mejores hermanas en el examen: media {np.nanmean(r10):+.3f}R · ganan {np.mean(np.array(r10) > 0) * 100:.0f}%")

    # ✅ cartera junto a F6 (en lo nuevo): ¿baja el drawdown?
    f6 = []
    for n, (df, sp) in crudos.items():
        h1 = bt.rs(df, "1h") if n in fx else bd.velas_ccxt(merc[n][2], "1h", desde=ahora - pd.Timedelta(days=1100))
        T = bt.tabla(df[["open", "high", "low", "close"]].astype(float), h1[["open", "high", "low", "close"]].astype(float), "A", None)
        T = T.dropna(subset=["p_ix", "z_atr"])
        f6 += [(n,) + x for x in f4.ops(T, df[["open", "high", "low", "close"]].astype(float), sp, bt.F6)]
    print("\n━━━━━━━━ ✅ F6 TAL CUAL, mercado por mercado (lo nuevo = abr-2026 → hoy; en Forex TODO es examen ciego) ━━━━━━━━")
    for n in datos:
        o = [x for x in f6 if x[0] == n]
        print(f"   {n:<12} todo: {e15.linea(o)}")
        print(f"   {'':<12} nuevo: {e15.linea(nuevo(o))}")
    ofx = [x for x in f6 if x[0] in fx]
    if ofx:
        print(f"   💱 FOREX JUNTO: {e15.linea(ofx)}")
    print("\n━━━━━━━━ 💼 CARTERA en lo nuevo (abr-2026 → hoy) ━━━━━━━━")
    print(f"   ✅ F6 sola: {e15.linea(nuevo(f6))}")
    todo = nuevo(f6)
    for nom, o in cartera.items():
        todo = todo + nuevo(o)
        print(f"   + {nom}: {e15.linea(sorted(todo, key=lambda x: x[1]))}")


if __name__ == "__main__":
    main()
