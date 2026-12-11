# -*- coding: utf-8 -*-
"""
📕 EL LIBRO DE VELAS JAPONESAS (D-Trading, "Velas Japonesas: patrones simples y combinados"), PATRÓN POR PATRÓN
(pedido del usuario, 11-dic-2026: envió el PDF). Cada patrón con la regla del libro y su espejo bajista:
  Individuales de giro ... Doji libélula / Lápida · Martillo / Estrella fugaz · Martillo invertido / Hombre colgado
  Individuales de continuidad ... Marubozu blanca / negra · Elefante verde / rojo
  Combinados de giro ... Pauta penetrante / Nube oscura · Envolvente · 3 soldados / 3 cuervos · Harami ·
                         3 estrellas en el sur · Estrella de la mañana / vespertina · Bebé abandonado · Toro / Oso 180
  Combinados de continuidad ... Triple formación alcista / bajista
  (Doji y Peonza son de "indecisión": el libro no les da dirección → no se pueden operar solos.)
Tres formas de usarlos (las HERMANAS):
  · contexto: "libro" (giro al final de un movimiento en contra · continuidad dentro del movimiento) ·
              "a favor de la tendencia triple" (lo que funcionó en el Oro) · "sin filtro"
  · entrada: al cierre del patrón · o con la VELA DE CONFIRMACIÓN que pide el libro
  · riesgo: SL detrás del patrón y TP 2R · o SL 2 ATR y TP 3R
Mercados: Oro, Bitcoin, Ethereum, Solana en 15m y 1H (desde 2021) + 24 pares de Forex en DIARIO (desde 2004).
PROTOCOLO (el que aprobó al Oro), mercado por mercado: bloque viejo ≥ 60 % de hermanas ganando → la mejor gana en
≥ 3 de 4 trozos → EXAMEN CIEGO y PASADO LEJANO, una sola vez. Costes al doble. Gemela al azar. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15
import estudio_retroceso as er

CORTE = er.CORTE
INICIO_VIEJO = er.INICIO_VIEJO
LEJOS = er.LEJOS
FX_PER = (pd.Timestamp("2010-01-01", tz="UTC"), pd.Timestamp("2020-01-01", tz="UTC"), pd.Timestamp("2004-01-01", tz="UTC"))


def _sh(x, k):
    return np.r_[np.full(k, np.nan), x[:-k]] if k else x


def patrones_alcistas(o, h, l, c):
    """{nombre: (bool array en la ÚLTIMA vela del patrón, nº de velas, tipo 'giro'/'continuidad')} versión alcista."""
    cu = np.abs(c - o)
    rg = np.maximum(h - l, 1e-12)
    sup = h - np.maximum(o, c)
    inf = np.minimum(o, c) - l
    verde, roja = c > o, c < o
    med = pd.Series(cu).rolling(20).mean().shift(1).to_numpy()
    grande = cu >= med
    elef = cu >= 2 * med
    S = lambda x, k: _sh(x, k)
    o1, h1, l1, c1, cu1, rj1, gr1 = S(o, 1), S(h, 1), S(l, 1), S(c, 1), S(cu, 1), S(roja, 1) == 1, S(grande, 1) == 1
    P = {}
    P["Doji libélula / Lápida"] = (cu <= 0.1 * rg) & (inf >= 0.6 * rg) & (sup <= 0.1 * rg), 1, "giro"
    P["Martillo / Estrella fugaz"] = (cu > 0.1 * rg) & (inf >= 2 * cu) & (sup <= 0.3 * cu + 0.05 * rg), 1, "giro"
    P["Martillo invertido / Hombre colgado"] = (cu > 0.1 * rg) & (sup >= 2 * cu) & (inf <= 0.3 * cu + 0.05 * rg), 1, "giro"
    P["Marubozu blanca / negra"] = verde & (cu >= 0.95 * rg) & grande, 1, "continuidad"
    P["Elefante verde / rojo"] = verde & elef, 1, "continuidad"
    P["Pauta penetrante / Nube oscura"] = (rj1 & gr1 & verde & (o <= c1) & (c > (o1 + c1) / 2) & (c < o1)), 2, "giro"
    P["Envolvente"] = rj1 & verde & (o <= c1) & (c >= o1) & (cu > cu1), 2, "giro"
    ver = lambda k: S(verde.astype(float), k) == 1
    s3 = verde & ver(1) & ver(2) & (c > c1) & (c1 > S(c, 2)) & (o > o1) & (o < c1) & (o1 > S(o, 2)) & (o1 < S(c, 2)) \
        & (sup <= 0.3 * rg) & (S(sup, 1) <= 0.3 * S(rg, 1))
    P["3 soldados / 3 cuervos"] = s3, 3, "giro"
    P["Harami"] = rj1 & gr1 & verde & (o > c1) & (c < o1) & (cu < 0.6 * cu1), 2, "giro"
    rj = lambda k: S(roja.astype(float), k) == 1
    e3s = rj(2) & rj(1) & roja & (S(inf, 2) >= S(cu, 2)) & (cu1 < S(cu, 2)) & (l1 > S(l, 2)) \
        & (cu >= 0.9 * rg) & (h <= h1) & (l >= l1)
    P["3 estrellas en el sur"] = e3s, 3, "giro"
    em = rj(2) & (S(grande, 2) == 1) & (cu1 <= 0.3 * S(cu, 2)) & verde & (c > (S(o, 2) + S(c, 2)) / 2)
    P["Estrella de la mañana / vespertina"] = em, 3, "giro"
    ba = rj(2) & (S(grande, 2) == 1) & (cu1 <= 0.1 * S(rg, 1)) & (h1 < S(l, 2)) & verde & (l > h1)
    P["Bebé abandonado"] = ba, 3, "giro"
    P["Toro 180 / Oso 180"] = rj1 & (S(cu, 1) >= 1.5 * S(med, 1)) & verde & (cu >= 1.5 * med) & (c >= o1), 2, "giro"
    peq = lambda k: (S(roja.astype(float), k) == 1) & (S(cu, k) < 0.5 * S(cu, 4)) & (S(l, k) > S(l, 4))
    tf = (S(verde.astype(float), 4) == 1) & (S(elef, 4) == 1) & peq(3) & peq(2) & peq(1) & verde & (cu >= med * 1.5) \
        & (c > S(c, 4))
    P["Triple formación"] = tf, 5, "continuidad"
    return {k: (np.nan_to_num(v[0].astype(float)) > 0, v[1], v[2]) for k, v in P.items()}


def patrones(M):
    """{nombre: (dir array +1/−1/0, nº velas, tipo)} con su espejo bajista."""
    o, h, l, c = M["o"], M["h"], M["l"], M["c"]
    A = patrones_alcistas(o, h, l, c)
    B = patrones_alcistas(-o, -l, -h, -c)
    return {k: (np.where(A[k][0], 1, np.where(B[k][0], -1, 0)), A[k][1], A[k][2]) for k in A}


def preparar(df, sp):
    M = er.preparar(df, sp)
    cs = pd.Series(M["c"])
    e20 = cs.ewm(span=20, adjust=False).mean()
    M["mov"] = np.where((cs < e20) & (e20 < e20.shift(5)), -1, np.where((cs > e20) & (e20 > e20.shift(5)), 1, 0))
    M["P"] = patrones(M)
    return M


CONTEXTOS = ("libro", "a favor de la tendencia triple", "sin filtro")
ENTRADAS = ("al cierre", "con confirmación")
RIESGOS = ("SL tras el patrón · TP 2R", "SL 2 ATR · TP 3R")


def ops(M, nom, ctx, ent, rg):
    D, n, tipo = M["P"][nom]
    c, h, l, a, o = M["c"], M["h"], M["l"], M["atr"], M["o"]
    N = len(c)
    out = []
    for i in np.nonzero(D)[0]:
        d = int(D[i])
        ini = i - n + 1
        if ini < 6:
            continue
        if ctx == "libro":
            antes = M["mov"][ini - 1]
            if (tipo == "giro" and antes != -d) or (tipo == "continuidad" and antes != d):
                continue
        elif ctx.startswith("a favor") and M["T_triple"][i] != d:
            continue
        j = i
        if ent == "con confirmación":
            j = i + 1
            if j >= N or not ((c[j] - o[j]) * d > 0):
                continue
        if rg.startswith("SL tras"):
            ext = l[ini:j + 1].min() if d > 0 else h[ini:j + 1].max()
            sl = ext - d * 0.1 * a[j]
            r = (c[j] - sl) * d
            if not (0.3 * a[j] < r < 4 * a[j]):
                continue
            tp = c[j] + d * 2 * r
        else:
            sl, tp = c[j] - d * 2 * a[j], c[j] + d * 6 * a[j]
        out.append((j, d, sl, tp, 96, None, None))
    return e15.correr(M, out)


def media(o):
    return np.mean([x[2] for x in o]) if o else np.nan       # (mercado, t, R, R_gemela)


def examinar(etq, datos, per, finalistas):
    """datos: {mercado: M} (varios = cartera). per = (inicio viejo, corte ciego, lejos)."""
    ini, corte, lejos = per
    viejo = lambda o: [x for x in o if ini <= x[1] < corte]
    noms = list(next(iter(datos.values()))["P"])
    for nom in noms:
        res = {}
        for ctx, ent, rg in itertools.product(CONTEXTOS, ENTRADAS, RIESGOS):
            o = []
            for m, M in datos.items():
                o += [(m,) + tuple(x) for x in ops(M, nom, ctx, ent, rg)]
            res[(ctx, ent, rg)] = sorted(o, key=lambda x: x[1])
        tab = [(media(viejo(o)) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), k) for k, o in res.items()]
        e_ = np.array([t[0] for t in tab])
        if not np.isfinite(e_).any():
            print(f"      {nom:<38} pocas operaciones", flush=True)
            continue
        gana = np.nanmean(e_ > 0) * 100
        tab.sort(key=lambda t: -np.nan_to_num(t[0], nan=-9))
        e0, n0, k0 = tab[0]
        linea = (f"   {'✅' if gana >= 60 else '  '} {nom:<38} hermanas ganan {gana:3.0f}% · mediana {np.nanmedian(e_):+.3f}R · "
                 f"mejor {e0:+.3f}R n={n0} [{k0[0]} · {k0[1]} · {k0[2]}]")
        if gana >= 60:
            fr = pd.date_range(ini, corte, periods=5)
            tr = [media([x for x in res[k0] if a <= x[1] < b]) for a, b in zip(fr[:-1], fr[1:])]
            buenos = sum(1 for r in tr if r == r and r > 0)
            linea += f" · trozos {buenos}/4"
            if buenos >= 3:
                finalistas.append((etq, nom, k0, res[k0], per))
                linea += " → FINALISTA"
        print(linea, flush=True)


def main(titulo="📕 EL LIBRO DE VELAS JAPONESAS · 15 patrones (con su espejo) · 12 hermanas cada uno"):
    import ballena_dorada as bd
    import estudio_forex2 as f2
    import estudio_oro2 as o2
    import datos_fx  # noqa: F401  (mismo entorno que los otros estudios)
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    desde = pd.Timestamp("2020-10-01", tz="UTC")
    finalistas = []
    print(f"━━━━━━━━ {titulo} ━━━━━━━━", flush=True)
    for m, sym in (("Oro (XAU)", None), ("Bitcoin", "BTC/USDT"), ("Ethereum", "ETH/USDT"), ("Solana", "SOL/USDT")):
        df = o2.oro_largo(desde, log=lambda t: None) if sym is None else bd.velas_ccxt(sym, "15m", desde=desde)
        if df is None or len(df) < 50000:
            print(f"\n  {m}: sin datos", flush=True)
            continue
        sp = 0.3 if sym is None else usu.get(m, (None, None))[1] or 0.0004 * float(df.close.iloc[-1])
        for tf, regla in (("15m", None), ("1H", "1h")):
            d = df if regla is None else df.resample(regla).agg({"open": "first", "high": "max", "low": "min",
                                                                 "close": "last", "volume": "sum"}).dropna()
            print(f"\n━━━━ {m} · {tf} · {len(d)} velas desde {d.index[0]:%Y-%m-%d} ━━━━", flush=True)
            try:
                examinar(f"{m} · {tf}", {m: preparar(d, sp)}, (INICIO_VIEJO, CORTE, LEJOS), finalistas)
            except Exception as e:  # noqa: BLE001
                print(f"   error: {type(e).__name__}: {e}", flush=True)
    fx = {}
    for par, t in {**f2.VISTOS, **f2.NUEVOS}.items():
        d = f2.diario(t)
        if d is not None:
            fx[par] = preparar(d, 0.00025 * float(d.close.iloc[-1]))
    print(f"\n━━━━ 💱 FOREX DIARIO · cartera de {len(fx)} pares · viejo 2010-19 · ciego 2020-hoy · lejano 2004-09 ━━━━",
          flush=True)
    if fx:
        examinar("Forex diario (cartera)", fx, FX_PER, finalistas)
    print(f"\n━━━━━━━━ 📝 EXAMEN (una vez) · {len(finalistas)} finalistas · aprueba si gana en el examen ciego Y en el "
          "pasado lejano ━━━━━━━━", flush=True)
    aprob = []
    for etq, nom, k, o, (ini, corte, lejos) in finalistas:
        a = [x for x in o if x[1] >= corte]
        b = [x for x in o if lejos <= x[1] < ini]
        ok = media(a) > 0 and media(b) > 0 and len(a) >= 20 and len(b) >= 30
        print(f"   {'🏆' if ok else '❌'} {etq} · {nom} · {k}\n"
              f"      viejo         {e15.linea([x for x in o if ini <= x[1] < corte])}\n"
              f"      EXAMEN ciego  {e15.linea(a)}\n      PASADO lejano {e15.linea(b)}", flush=True)
        if ok:
            aprob.append((etq, nom, k))
    print(f"\n   🏆 APROBADAS: {len(aprob)}")
    for x in aprob:
        print(f"      {x}")


if __name__ == "__main__":
    main()
