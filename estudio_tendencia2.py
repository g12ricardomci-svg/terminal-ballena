# -*- coding: utf-8 -*-
"""
📈 MÁS ESTRATEGIAS DE TENDENCIA EN 15m (pedido del usuario, 11-dic-2026: "busca más que sean con la tendencia";
el usuario opera en 15m). Todas SOLO a favor de la tendencia (diaria, o diaria + 4H, como en estudio_todo_tendencia).
FAMILIAS NUEVAS (clásicas de seguir tendencia):
   1 Rebote en la EMA20 / EMA50 (toca la media y cierra de vuelta a favor)
   2 Cruce de EMAs rápidas (9/21, 20/50)
   3 MACD (el histograma cambia a favor)
   4 Supertrend (gira a favor)
   5 ADX + DI (DI+ cruza DI− con ADX fuerte)
   6 Ruptura del máximo de la vela de 1H anterior
   7 Retroceso 1-2-3 (2-3 velas en contra y la siguiente rompe su máximo)
   8 Ichimoku (Goichi Hosoda): Tenkan cruza Kijun con el precio fuera de la nube
   9 Heikin Ashi (japonés): cambia de color a favor después de velas en contra
  10 Ruptura del máximo/mínimo del día anterior (continuación, no barrido)
Cada hermana: parámetros × SL (estructura de 5 velas / 2 ATR) × TP (2R / 3R) × tendencia (diaria / diaria + 4H).
Máximo 96 velas. Costes al doble. Oro, Bitcoin, Ethereum, EUR/USD.
PROTOCOLO: BLOQUE VIEJO (→ abr-2026) · si menos del 60 % de las hermanas gana, se descarta · si pasa: la mejor hermana y
las 10 mejores UNA vez en lo nuevo.
ADEMÁS · 📝 EXAMEN CIEGO PRERREGISTRADO (pistas del estudio anterior, la versión se elige SOLO con el bloque viejo de ese
mercado): Oro → Barrido de liquidez, RSI2, Donchian, Cauchera · BTC+ETH → Apertura Nueva York. 5 pruebas: p<0,01.
No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15
import estudio_todo_tendencia as tt

CORTE = tt.CORTE


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def rma(x, n):
    return pd.Series(x).ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def cruza(x):
    """+1 donde x pasa de ≤0 a >0, −1 al revés."""
    s = np.sign(np.nan_to_num(x))
    p = np.r_[0, s[:-1]]
    return np.where((s > 0) & (p <= 0), 1, np.where((s < 0) & (p >= 0), -1, 0))


def indicadores(M):
    o, h, l, c, a = M["o"], M["h"], M["l"], M["c"], M["atr"]
    n = len(c)
    X = {}
    for k in (9, 20, 21, 50):
        X[f"e{k}"] = ema(c, k)
    m = ema(c, 12) - ema(c, 26)
    X["macd_h"] = m - ema(m, 9)
    # Supertrend
    for mult in (2.0, 3.0):
        a10 = rma(np.maximum.reduce([h - l, np.abs(h - np.r_[c[0], c[:-1]]), np.abs(l - np.r_[c[0], c[:-1]])]), 10)
        mid = (h + l) / 2
        up, dn = mid - mult * a10, mid + mult * a10
        st = np.ones(n)
        fu, fd = up.copy(), dn.copy()
        for i in range(1, n):
            fu[i] = max(up[i], fu[i - 1]) if c[i - 1] > fu[i - 1] else up[i]
            fd[i] = min(dn[i], fd[i - 1]) if c[i - 1] < fd[i - 1] else dn[i]
            st[i] = 1 if c[i] > fd[i - 1] else (-1 if c[i] < fu[i - 1] else st[i - 1])
        X[f"st{mult}"] = st
    # ADX / DI
    up_m, dn_m = h - np.r_[h[0], h[:-1]], np.r_[l[0], l[:-1]] - l
    pdm = np.where((up_m > dn_m) & (up_m > 0), up_m, 0.0)
    ndm = np.where((dn_m > up_m) & (dn_m > 0), dn_m, 0.0)
    tr = np.maximum.reduce([h - l, np.abs(h - np.r_[c[0], c[:-1]]), np.abs(l - np.r_[c[0], c[:-1]])])
    atr14 = rma(tr, 14)
    pdi, ndi = 100 * rma(pdm, 14) / atr14, 100 * rma(ndm, 14) / atr14
    X["di"] = pdi - ndi
    X["adx"] = rma(100 * np.abs(pdi - ndi) / np.maximum(pdi + ndi, 1e-9), 14)
    # 1H anterior y día anterior
    idx = pd.DatetimeIndex(M["t"])
    for regla, nom in (("1h", "h1"), ("1D", "d1")):
        g = idx.floor(regla)
        H = pd.Series(h, index=idx).groupby(g).max().shift(1)
        L = pd.Series(l, index=idx).groupby(g).min().shift(1)
        X[f"{nom}_h"], X[f"{nom}_l"] = H.reindex(g).to_numpy(), L.reindex(g).to_numpy()
        X[f"{nom}_id"] = g.asi8
    # Ichimoku
    hs, ls = pd.Series(h), pd.Series(l)
    ten = ((hs.rolling(9).max() + ls.rolling(9).min()) / 2).to_numpy()
    kij = ((hs.rolling(26).max() + ls.rolling(26).min()) / 2).to_numpy()
    sa = pd.Series((ten + kij) / 2).shift(26).to_numpy()
    sb = ((hs.rolling(52).max() + ls.rolling(52).min()) / 2).shift(26).to_numpy()
    X["tk"], X["nube_hi"], X["nube_lo"] = ten - kij, np.fmax(sa, sb), np.fmin(sa, sb)
    # Heikin Ashi
    hc = (o + h + l + c) / 4
    ho = np.empty(n)
    ho[0] = (o[0] + c[0]) / 2
    for i in range(1, n):
        ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    X["ha_dir"] = np.sign(hc - ho)
    X["ha_sin_mecha"] = np.where(hc > ho, (ho - l) <= 0.05 * a, (h - ho) <= 0.05 * a)   # vela HA "llena": sin mecha en contra
    M["X"] = X


def riesgo(M, i, d, slm, tpm):
    c, a, l, h = M["c"], M["atr"], M["l"], M["h"]
    if slm == "estructura":
        ext = l[max(0, i - 4):i + 1].min() if d > 0 else h[max(0, i - 4):i + 1].max()
        sl = ext - d * 0.1 * a[i]
        r = (c[i] - sl) * d
        if not (0.3 * a[i] < r < 4 * a[i]):
            return None
    else:
        sl = c[i] - d * 2 * a[i]
        r = 2 * a[i]
    return (i, d, sl, c[i] + d * (3 if tpm == "3R" else 2) * r, 96, None, None)


def señales(M, fam, p):
    X, o, h, l, c = M["X"], M["o"], M["h"], M["l"], M["c"]
    n = len(c)
    D = np.zeros(n, int)
    if fam == "1 Rebote en la EMA":
        e = X[f"e{p}"]
        D = np.where((l <= e) & (c > e) & (c > o), 1, np.where((h >= e) & (c < e) & (c < o), -1, 0))
    elif fam == "2 Cruce de EMAs":
        f, s = p
        D = cruza(X[f"e{f}"] - X[f"e{s}"])
    elif fam == "3 MACD":
        D = cruza(X["macd_h"])
    elif fam == "4 Supertrend":
        st = X[f"st{p}"]
        D = np.where((st == 1) & (np.r_[1, st[:-1]] == -1), 1, np.where((st == -1) & (np.r_[-1, st[:-1]] == 1), -1, 0))
    elif fam == "5 ADX + DI":
        D = cruza(X["di"]) * (X["adx"] > p)
    elif fam == "6 Ruptura 1H anterior":
        hi, lo, gid = X["h1_h"], X["h1_l"], X["h1_id"]
        up, dn = c > hi + p * M["atr"], c < lo - p * M["atr"]
        D = np.where(up, 1, np.where(dn, -1, 0))
        # una sola por hora y dirección
        prim = pd.DataFrame({"g": gid, "d": D}).groupby(["g", "d"]).cumcount().to_numpy() == 0
        D = np.where(prim, D, 0)
    elif fam == "7 Retroceso 1-2-3":
        k = p
        roja = np.all([np.r_[[False] * j, (c < o)[:n - j]] for j in range(1, k + 1)], axis=0)
        verde = np.all([np.r_[[False] * j, (c > o)[:n - j]] for j in range(1, k + 1)], axis=0)
        hk = pd.Series(h).rolling(k).max().shift(1).to_numpy()
        lk = pd.Series(l).rolling(k).min().shift(1).to_numpy()
        D = np.where(roja & (c > hk), 1, np.where(verde & (c < lk), -1, 0))
    elif fam == "8 Ichimoku":
        x = cruza(X["tk"])
        fuera = np.where(x > 0, c > X["nube_hi"], np.where(x < 0, c < X["nube_lo"], False)) if p == "fuera de la nube" \
            else np.ones(n, bool)
        D = np.where(fuera, x, 0)
    elif fam == "9 Heikin Ashi":
        k, fuerte = p
        hd = X["ha_dir"]
        ant = np.all([np.r_[[0] * j, hd[:n - j]] == -1 for j in range(1, k + 1)], axis=0)
        ant_v = np.all([np.r_[[0] * j, hd[:n - j]] == 1 for j in range(1, k + 1)], axis=0)
        ok = X["ha_sin_mecha"] if fuerte else np.ones(n, bool)
        D = np.where((hd == 1) & ant & ok, 1, np.where((hd == -1) & ant_v & ok, -1, 0))
    elif fam == "10 Ruptura del día anterior":
        hi, lo, gid = X["d1_h"], X["d1_l"], X["d1_id"]
        D = np.where(c > hi + p * M["atr"], 1, np.where(c < lo - p * M["atr"], -1, 0))
        prim = pd.DataFrame({"g": gid, "d": D}).groupby(["g", "d"]).cumcount().to_numpy() == 0
        D = np.where(prim, D, 0)
    return np.nan_to_num(D).astype(int)


FAMS = {
    "1 Rebote en la EMA": [20, 50],
    "2 Cruce de EMAs": [(9, 21), (20, 50)],
    "3 MACD": ["cualquiera"],
    "4 Supertrend": [2.0, 3.0],
    "5 ADX + DI": [20, 25, 30],
    "6 Ruptura 1H anterior": [0.0, 0.2],
    "7 Retroceso 1-2-3": [2, 3],
    "8 Ichimoku": ["fuera de la nube", "sin nube"],
    "9 Heikin Ashi": [(2, False), (3, False), (2, True), (3, True)],
    "10 Ruptura del día anterior": [0.0, 0.2],
}
SLS, TPS = ("estructura", "2 ATR"), ("2R", "3R")


def ops_fam(datos, fam):
    res = {}
    for p in FAMS[fam]:
        D = {m: señales(M, fam, p) for m, M in datos.items()}
        for slm, tpm, tn in itertools.product(SLS, TPS, tt.TENDS):
            o = []
            for m, M in datos.items():
                T = M["T_" + tn]
                ent = [riesgo(M, i, D[m][i], slm, tpm) for i in np.nonzero((D[m] != 0) & (D[m] == T))[0]]
                o += [(m,) + x for x in e15.correr(M, [x for x in ent if x is not None])]
            res[(p, slm, tpm, tn)] = o
    return res


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    import datos_fx
    import estudio_velas as ev
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    datos = {}
    for m in tt.MERCADOS:
        df = bd.velas_ccxt(merc[m][2], "15m", desde=ahora - pd.Timedelta(days=950))
        if df is not None and len(df) > 20000:
            datos[m] = tt.preparar(df, usu.get(m, (None, 0.0))[1] or 0.0)
            print(f"  {m}: {len(df)} velas desde {df.index[0]:%Y-%m-%d}", flush=True)
    fx = datos_fx.fx_15m("EUR/USD", log=lambda t: print(t, flush=True))
    if fx is not None:
        datos["EUR/USD"] = tt.preparar(fx, usu.get("EUR/USD", (None, 0.00012))[1])
    for M in datos.values():
        M["PAT"] = {p: ev.patron(M, p) for p in ev.PATRONES}
        indicadores(M)
    viejo = lambda o: [x for x in o if x[1] < CORTE]
    nuevo = lambda o: [x for x in o if x[1] >= CORTE]

    # ─────────── 📝 examen ciego prerregistrado (las pistas del estudio anterior)
    print("\n━━━━━━━━ 📝 EXAMEN CIEGO PRERREGISTRADO · pistas por mercado (versión elegida SOLO con el bloque viejo) ━━━━━━━━")
    print("   5 pruebas → para contar como hallazgo hace falta p<0.01 (Bonferroni)")
    F = tt.familias()
    for fam, mercs in (("usuario · 3 BARRIDO de liquidez", ("Oro (XAU)",)), ("15m · 6 RSI2 retroceso", ("Oro (XAU)",)),
                       ("15m · 5 DONCHIAN ruptura", ("Oro (XAU)",)), ("cauchera de Kotegawa", ("Oro (XAU)",)),
                       ("usuario · 2 APERTURA Nueva York", ("Bitcoin", "Ethereum"))):
        gen, grid = F[fam]
        sub = {m: datos[m] for m in mercs if m in datos}
        mejor, me = None, -9
        res = {}
        for v in grid:
            ents = {m: gen(M, v) for m, M in sub.items()}
            for tn, rg in itertools.product(tt.TENDS, tt.RIESGOS):
                o = [(m,) + x for m, M in sub.items() for x in e15.correr(M, tt.filtrar(M, ents[m], tn, rg))]
                res[(v, tn, rg)] = o
                vv = viejo(o)
                if len(vv) >= 30 and np.mean([x[2] for x in vv]) > me:
                    mejor, me = (v, tn, rg), np.mean([x[2] for x in vv])
        print(f"\n   🎯 {fam} en {' + '.join(mercs)}")
        print(f"      elegida con el viejo: {mejor} → viejo {e15.linea(viejo(res[mejor]))}")
        print(f"      📝 EXAMEN CIEGO: {e15.linea(nuevo(res[mejor]))}")

    # ─────────── 📈 familias nuevas de tendencia
    resumen = []
    for fam in FAMS:
        res = ops_fam(datos, fam)
        tabla = [(np.mean([x[2] for x in viejo(o)]) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), k)
                 for k, o in res.items()]
        exps = np.array([t[0] for t in tabla])
        if not np.isfinite(exps).any():
            continue
        gana = np.nanmean(exps > 0) * 100
        tabla.sort(key=lambda t: -np.nan_to_num(t[0], nan=-9))
        print(f"\n━━━━ 📈 {fam} · a favor de la tendencia · 15m ━━━━")
        print(f"   {len(res)} hermanas · ganan en el bloque viejo {gana:.0f}% · mediana {np.nanmedian(exps):+.3f}R")
        for k, nom in enumerate(["parámetro", "SL", "TP", "tendencia"]):
            g = pd.DataFrame([(str(t[2][k]), t[0]) for t in tabla if t[0] == t[0]], columns=["k", "R"]).groupby("k").R.mean()
            print(f"      {nom}: " + " · ".join(f"{i}={r:+.3f}R" for i, r in g.items()))
        e0, n0, k0 = tabla[0]
        print(f"   mejor del viejo: {k0} n={n0} {e0:+.3f}R")
        pm = {}
        for m in datos:
            em = [np.mean([x[2] for x in viejo(o) if x[0] == m] or [np.nan]) for o in res.values()]
            pm[m] = np.nanmean(np.array(em) > 0) * 100
            print(f"      {m:<12} hermanas que ganan: {pm[m]:.0f}%")
        if gana < 60:
            print("   ❌ DESCARTADA antes del examen (menos del 60 % de hermanas gana).")
            resumen.append((fam, gana, None, None, pm))
            continue
        te = nuevo(res[k0])
        print(f"   📝 EXAMEN CIEGO · mejor hermana: {e15.linea(te)}")
        for m in datos:
            print(f"         {m:<12} {e15.linea([x for x in te if x[0] == m])}")
        r10 = [np.mean([x[2] for x in nuevo(res[t[2]])] or [np.nan]) for t in tabla[:10]]
        print(f"   🏔️ las 10 mejores en el examen: media {np.nanmean(r10):+.3f}R · ganan {np.mean(np.array(r10) > 0) * 100:.0f}%")
        resumen.append((fam, gana, np.mean([x[2] for x in te]) if te else np.nan, np.nanmean(r10), pm))
    print("\n━━━━━━━━ 📋 RESUMEN · MÁS ESTRATEGIAS DE TENDENCIA EN 15m ━━━━━━━━")
    for fam, g, t, t10, pm in sorted(resumen, key=lambda x: -x[1]):
        estado = "descartada" if t is None else f"EXAMEN mejor {t:+.3f}R · 10 mejores {t10:+.3f}R"
        merc_s = " ".join(f"{m.split()[0]}={v:.0f}%" for m, v in pm.items())
        print(f"   {fam:<30} hermanas ganan {g:3.0f}% · {estado} · por mercado: {merc_s}")


if __name__ == "__main__":
    main()
