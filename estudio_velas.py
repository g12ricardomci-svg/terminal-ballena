# -*- coding: utf-8 -*-
"""
🕯️ LAS VELAS JAPONESAS, examinadas una por una (pedido del usuario, 10-dic-2026: "la estrategia cauchera… es japonesa").
Mientras llegan las reglas exactas de la "cauchera", se examinan los patrones clásicos de velas japonesas:
  envolvente · martillo / estrella fugaz · estrella de la mañana / tarde · tres soldados / tres cuervos ·
  pinzas (suelo/techo doble) · harami (vela dentro + ruptura)
Cada patrón con 24 hermanas: contexto (a favor de la tendencia EMA200 / contra ella / sin filtro) × entrada
(al cierre del patrón / con confirmación: la vela siguiente cierra más allá del patrón) × SL (bajo el patrón / 1,5 ATR)
× TP (2R / 3R). Salida máxima 48 velas. En 15m y en 1H.
PROTOCOLO (el del usuario): Oro, Bitcoin, Ethereum y EUR/USD · costes al doble · BLOQUE VIEJO (→ abr-2026) · si menos
del 60 % de las hermanas de un patrón gana, se descarta sin mirar el examen · si pasa: la mejor hermana UNA vez en lo
nuevo (abr-2026 → hoy). Gemela al azar. No envía nada.
También 🪃 LA CAUCHERA de Takashi Kotegawa (BNF): desviación de la media de 25 → vuelta a la media (15m, 1H, 4H).
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15

CORTE = pd.Timestamp("2026-04-01", tz="UTC")
MERCADOS = ("Oro (XAU)", "Bitcoin", "Ethereum")
PATRONES = ("envolvente", "martillo", "estrella mañana/tarde", "tres soldados", "pinzas", "harami + ruptura")


def patron(M, nom):
    """→ array d por vela (+1 alcista, −1 bajista, 0 nada) y extremo del patrón para el SL."""
    o, h, l, c, a = M["o"], M["h"], M["l"], M["c"], M["atr"]
    o1, h1, l1, c1 = (np.r_[np.nan, x[:-1]] for x in (o, h, l, c))
    o2, h2, l2, c2 = (np.r_[np.nan, np.nan, x[:-2]] for x in (o, h, l, c))
    cu, cu1, cu2 = np.abs(c - o), np.abs(c1 - o1), np.abs(c2 - o2)
    rg = np.maximum(h - l, 1e-12)
    up = np.zeros(len(c), bool)
    dn = np.zeros(len(c), bool)
    if nom == "envolvente":
        up = (c > o) & (c1 < o1) & (c >= o1) & (o <= c1) & (cu > cu1)
        dn = (c < o) & (c1 > o1) & (c <= o1) & (o >= c1) & (cu > cu1)
        ext_up, ext_dn = np.minimum(l, l1), np.maximum(h, h1)
    elif nom == "martillo":
        mi, ms = np.minimum(o, c) - l, h - np.maximum(o, c)
        up = (mi >= 2 * cu) & (ms <= 0.3 * rg) & (rg > 0.8 * a) & (l < l1)
        dn = (ms >= 2 * cu) & (mi <= 0.3 * rg) & (rg > 0.8 * a) & (h > h1)
        ext_up, ext_dn = l, h
    elif nom == "estrella mañana/tarde":
        up = (c2 < o2) & (cu2 > 0.6 * a) & (cu1 < 0.3 * cu2) & (c > o) & (c > (o2 + c2) / 2)
        dn = (c2 > o2) & (cu2 > 0.6 * a) & (cu1 < 0.3 * cu2) & (c < o) & (c < (o2 + c2) / 2)
        ext_up, ext_dn = np.minimum.reduce([l, l1, l2]), np.maximum.reduce([h, h1, h2])
    elif nom == "tres soldados":
        g = lambda oo, cc, hh, ll: (cc > oo) & (np.abs(cc - oo) > 0.5 * (hh - ll))
        r = lambda oo, cc, hh, ll: (cc < oo) & (np.abs(cc - oo) > 0.5 * (hh - ll))
        up = g(o, c, h, l) & g(o1, c1, h1, l1) & g(o2, c2, h2, l2) & (c > c1) & (c1 > c2)
        dn = r(o, c, h, l) & r(o1, c1, h1, l1) & r(o2, c2, h2, l2) & (c < c1) & (c1 < c2)
        ext_up, ext_dn = l2, h2
    elif nom == "pinzas":
        up = (np.abs(l - l1) < 0.1 * a) & (c1 < o1) & (c > o) & (l <= np.minimum(l1, l2) + 0.1 * a)
        dn = (np.abs(h - h1) < 0.1 * a) & (c1 > o1) & (c < o) & (h >= np.maximum(h1, h2) - 0.1 * a)
        ext_up, ext_dn = np.minimum(l, l1), np.maximum(h, h1)
    else:   # harami + ruptura: vela madre, vela dentro, y la tercera cierra fuera de la madre
        dentro = (h1 <= h2) & (l1 >= l2)
        up = dentro & (c > h2)
        dn = dentro & (c < l2)
        ext_up, ext_dn = np.minimum(l1, l), np.maximum(h1, h)
    d = np.where(up & ~dn, 1, np.where(dn & ~up, -1, 0))
    d[:3] = 0
    ext = np.where(d > 0, ext_up, ext_dn)
    return d, ext


def senales(M, P, contexto, entrada, slm, tpm):
    c, a, ten = M["c"], M["atr"], M["tend"]
    d, ext = P
    ids = np.nonzero(d)[0]
    ent = []
    for i in ids:
        di = d[i]
        if contexto == "a favor tendencia" and ten[i] != di:
            continue
        if contexto == "contra tendencia" and ten[i] != -di:
            continue
        j = i
        if entrada == "con confirmación":
            j = i + 1
            if j >= len(c):
                continue
            ref = M["h"][i] if di > 0 else M["l"][i]
            if not ((c[j] > ref) if di > 0 else (c[j] < ref)):
                continue
        sl = ext[i] - di * 0.1 * a[j] if slm == "bajo el patrón" else c[j] - di * 1.5 * a[j]
        r = (c[j] - sl) * di
        if not np.isfinite(r) or r <= 0.2 * a[j] or r > 4 * a[j]:
            continue
        tp = c[j] + di * (3 if tpm == "3R" else 2) * r
        ent.append((j, di, sl, tp, 48, None, None))
    return ent


GRID = list(itertools.product(["a favor tendencia", "contra tendencia", "sin filtro"], ["al cierre", "con confirmación"],
                              ["bajo el patrón", "1.5 ATR"], ["2R", "3R"]))


# ─────────── 🪃 LA CAUCHERA de Takashi Kotegawa (BNF): el precio se estira lejos de su media de 25 → se compra la vuelta
def senales_bnf(M, periodo, z, slm, contexto, entrada):
    h, l, c, o, a, ten = M["h"], M["l"], M["c"], M["o"], M["atr"], M["tend"]
    ma = M[f"ma{periodo}"]
    dev = (c - ma) / np.where(a > 0, a, np.nan)                 # desviación (kairi) medida en ATR
    lejos_aba, lejos_arr = dev < -z, dev > z
    if entrada == "con vela de giro":
        lejos_aba &= c > o
        lejos_arr &= c < o
    ent = []
    for i in np.nonzero(lejos_aba | lejos_arr)[0]:
        d = 1 if lejos_aba[i] else -1
        if contexto == "a favor tendencia" and ten[i] != d:
            continue
        if contexto == "contra tendencia" and ten[i] != -d:
            continue
        sl = c[i] - d * slm * a[i]
        ent.append((i, d, sl, c[i] + d * 20 * slm * a[i], 48, M[f"sL{periodo}"], M[f"sC{periodo}"]))
    return ent


BNF_BASE = (25, 3.0, 2.5, "sin filtro", "al tocar")
BNF_GRID = list(itertools.product([25, 50], [2.0, 3.0, 4.0, 5.0], [1.5, 2.5], ["a favor tendencia", "contra tendencia", "sin filtro"],
                                  ["al tocar", "con vela de giro"]))


def con_medias(M):
    for p in (25, 50):
        ma = pd.Series(M["c"]).rolling(p).mean().to_numpy()
        M[f"ma{p}"], M[f"sL{p}"], M[f"sC{p}"] = ma, M["c"] >= ma, M["c"] <= ma   # salida: vuelve a la media
    return M


def examinar_bnf(datos, etq):
    viejo = lambda o: [x for x in o if x[1] < CORTE]
    nuevo = lambda o: [x for x in o if x[1] >= CORTE]
    print(f"\n━━━━━━━━ 🪃 LA CAUCHERA DE KOTEGAWA (BNF: desviación de la media 25 → vuelta a la media) · {etq} ━━━━━━━━")
    res = {v: [(m,) + x for m, M in datos.items() for x in e15.correr(M, senales_bnf(M, *v))] for v in BNF_GRID}
    print("   regla TAL CUAL: media 25 · se aleja 3 ATR · entra al tocar · SL 2,5 ATR · sale al volver a la media")
    print(f"   📘 BLOQUE VIEJO: {e15.linea(viejo(res[BNF_BASE]))}")
    for m in datos:
        print(f"      {m:<12} {e15.linea([x for x in viejo(res[BNF_BASE]) if x[0] == m])}")
    tabla = [(np.mean([x[2] for x in viejo(o)]) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), v) for v, o in res.items()]
    exps = np.array([t[0] for t in tabla])
    gana = np.nanmean(exps > 0) * 100 if np.isfinite(exps).any() else 0
    print(f"   🏔️ {len(BNF_GRID)} hermanas: ganan {gana:.0f}% · mediana {np.nanmedian(exps):+.3f}R")
    tabla.sort(key=lambda t: -np.nan_to_num(t[0], nan=-9))
    for e, nn, v in tabla[:5]:
        print(f"      {str(v):<70} n={nn:<5} {e:+.3f}R")
    for k, nom in enumerate(["media", "desviación ATR", "SL ATR", "contexto", "entrada"]):
        g = pd.DataFrame([(str(t[2][k]), t[0]) for t in tabla if t[0] == t[0]], columns=["k", "R"]).groupby("k").R.mean()
        print(f"      {nom}: " + " · ".join(f"{i}={r:+.3f}R" for i, r in g.items()))
    for m in datos:
        em = [np.mean([x[2] for x in viejo(o) if x[0] == m] or [np.nan]) for o in res.values()]
        print(f"   🏔️ {m:<12} hermanas que ganan: {np.nanmean(np.array(em) > 0) * 100:.0f}%")
    if gana < 60:
        print("   ❌ DESCARTADA antes del examen (menos del 60 % de hermanas gana).")
        print(f"   (solo información, sin valor de examen: la regla tal cual en lo nuevo → {e15.linea(nuevo(res[BNF_BASE]))})")
        return
    for etq2, v in (("regla TAL CUAL", BNF_BASE), (f"mejor hermana {tabla[0][2]}", tabla[0][2])):
        te = nuevo(res[v])
        print(f"   📝 EXAMEN CIEGO · {etq2}: {e15.linea(te)}")
        for m in datos:
            print(f"         {m:<12} {e15.linea([x for x in te if x[0] == m])}")


def a_4h(df):
    return df.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def a_1h(df):
    return df.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def examinar(datos, etq):
    viejo = lambda o: [x for x in o if x[1] < CORTE]
    nuevo = lambda o: [x for x in o if x[1] >= CORTE]
    print(f"\n━━━━━━━━ 🕯️ VELAS JAPONESAS · {etq} ━━━━━━━━")
    resumen = []
    for p in PATRONES:
        PP = {m: patron(M, p) for m, M in datos.items()}
        res = {v: [(m,) + x for m, M in datos.items() for x in e15.correr(M, senales(M, PP[m], *v))] for v in GRID}
        tabla = [(np.mean([x[2] for x in viejo(o)]) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), v)
                 for v, o in res.items()]
        exps = np.array([t[0] for t in tabla])
        gana = np.nanmean(exps > 0) * 100 if np.isfinite(exps).any() else 0
        tabla.sort(key=lambda t: -np.nan_to_num(t[0], nan=-9))
        mej = tabla[0]
        print(f"\n   🕯️ {p}: hermanas que ganan en el bloque viejo {gana:.0f}% · mediana {np.nanmedian(exps):+.3f}R")
        print(f"      mejor del viejo: {mej[2]} n={mej[1]} {mej[0]:+.3f}R")
        for k, nom in enumerate(["contexto", "entrada", "SL", "TP"]):
            g = pd.DataFrame([(str(t[2][k]), t[0]) for t in tabla if t[0] == t[0]], columns=["k", "R"]).groupby("k").R.mean()
            print(f"      {nom}: " + " · ".join(f"{i}={r:+.3f}R" for i, r in g.items()))
        for m in datos:
            em = [np.mean([x[2] for x in viejo(o) if x[0] == m] or [np.nan]) for o in res.values()]
            print(f"      {m:<12} hermanas que ganan: {np.nanmean(np.array(em) > 0) * 100:.0f}%")
        if gana < 60:
            print("      ❌ DESCARTADO antes del examen (menos del 60 % de hermanas gana).")
            resumen.append((p, gana, None))
            continue
        te = nuevo(res[mej[2]])
        print(f"      📝 EXAMEN CIEGO · mejor hermana: {e15.linea(te)}")
        for m in datos:
            print(f"         {m:<12} {e15.linea([x for x in te if x[0] == m])}")
        resumen.append((p, gana, np.mean([x[2] for x in te]) if te else np.nan))
    print(f"\n   📋 RESUMEN {etq}:")
    for p, g, t in resumen:
        print(f"      {p:<24} hermanas ganan {g:3.0f}% · " + ("descartado" if t is None else f"examen ciego {t:+.3f}R"))


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    import datos_fx
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    crudo = {}
    for m in MERCADOS:
        df = bd.velas_ccxt(merc[m][2], "15m", desde=ahora - pd.Timedelta(days=950))
        if df is not None and len(df) > 20000:
            crudo[m] = (df, usu.get(m, (None, 0.0))[1] or 0.0)
            print(f"  {m}: {len(df)} velas desde {df.index[0]:%Y-%m-%d}", flush=True)
    fx = datos_fx.fx_15m("EUR/USD", log=lambda t: print(t, flush=True))
    if fx is not None:
        crudo["EUR/USD"] = (fx, usu.get("EUR/USD", (None, 0.00012))[1])
    d15 = {m: con_medias(e15.preparar(df, sp)) for m, (df, sp) in crudo.items()}
    d1h = {m: con_medias(e15.preparar(a_1h(df), sp)) for m, (df, sp) in crudo.items()}
    d4h = {m: con_medias(e15.preparar(a_4h(df), sp)) for m, (df, sp) in crudo.items()}
    examinar_bnf(d15, "15 MINUTOS")
    examinar_bnf(d1h, "1 HORA")
    examinar_bnf(d4h, "4 HORAS")
    examinar(d15, "15 MINUTOS")
    examinar(d1h, "1 HORA")


if __name__ == "__main__":
    main()
