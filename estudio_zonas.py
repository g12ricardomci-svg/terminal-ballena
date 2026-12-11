# -*- coding: utf-8 -*-
"""
🎓 VIDEO 2 DEL PROFESOR (zonas de 4H + toma de liquidez + confirmación en 15m), transcripción del usuario, 10-dic-2026:
  ZONA    · Marco superior 4H. Zona de OFERTA = la vela de 4H que hizo un máximo de swing (fractal): de su cuerpo a su
            mecha. Zona de DEMANDA = al revés con un mínimo de swing. Se conoce solo cuando el fractal ya cerró (sin mirar
            el futuro). Muere si una vela de 4H CIERRA más allá de la zona (rota) o si pasan N días.
  LIQUIDEZ· No se vende al tocar la oferta: se ESPERA a que el precio SUPERE el máximo de la zona (barre los stops de
            los que vendieron temprano). En demanda: espera a que perfore el mínimo.
  CONFIRMA· Cambio de estructura en 15m en contra de la barrida: una vela de 15m cierra por debajo del mínimo de las
            K velas anteriores (en compras: por encima del máximo). Entrada al cierre.
  DIRECCIÓN· Estructura semanal: semana con máximo y mínimo más altos que la anterior = alcista (y al revés). La prioridad
            es a favor de la semanal; lo de contra-tendencia es solo retroceso.
  RIESGO  · SL más allá del extremo de la barrida (+0,1 ATR) · TP 3R · intradía: se cierra a las 17:00 de Nueva York.
PROTOCOLO (el del usuario): Oro, Bitcoin, Ethereum y EUR/USD en 15m · costes al doble · BLOQUE VIEJO (→ abr-2026) con
192 hermanas · si menos del 60 % gana, se descarta sin mirar el examen · si pasa: la regla TAL CUAL y la mejor
hermana, UNA vez en lo nuevo. Gemela al azar. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15

CORTE = pd.Timestamp("2026-04-01", tz="UTC")
MERCADOS = ("Oro (XAU)", "Bitcoin", "Ethereum")


def preparar(df, sp):
    M = e15.preparar(df, sp)
    ny = df.index.tz_convert("America/New_York").tz_localize(None)
    M["ny_hm"] = ny.hour.values * 60 + ny.minute.values
    # velas de 4H (UTC) y su última vela de 15m
    g4 = df.index.floor("4h")
    M["fin4"] = np.r_[g4[1:] != g4[:-1], True]
    H4 = df.groupby(g4).agg(o=("open", "first"), h=("high", "max"), l=("low", "min"), c=("close", "last"))
    M["H4"], M["pos4"] = H4, pd.Series(np.arange(len(df)), index=df.index).groupby(g4).max()   # último índice 15m
    # estructura semanal de la ÚLTIMA semana cerrada
    W = df.resample("W-SUN").agg({"high": "max", "low": "min"})
    est = np.where((W.high > W.high.shift(1)) & (W.low > W.low.shift(1)), 1,
                   np.where((W.high < W.high.shift(1)) & (W.low < W.low.shift(1)), -1, 0))
    est = pd.Series(est, index=W.index).shift(1)                   # la semana en curso usa la anterior, ya cerrada
    M["sem"] = est.reindex(df.index, method="ffill").fillna(0).to_numpy()
    return M


def zonas(M, w):
    """→ lista (k0, d, bot, top): k0 = primer índice 15m en que la zona ya se conoce. d=+1 demanda (compras), −1 oferta."""
    H = M["H4"]
    o, h, l, c = (H[k].to_numpy() for k in "ohlc")
    pos = M["pos4"].to_numpy()
    out = []
    for i in range(w, len(H) - w):
        if h[i] > h[i - w:i].max() and h[i] >= h[i + 1:i + w + 1].max():
            out.append((pos[i + w] + 1, -1, max(o[i], c[i]), h[i]))
        if l[i] < l[i - w:i].min() and l[i] <= l[i + 1:i + w + 1].min():
            out.append((pos[i + w] + 1, 1, l[i], min(o[i], c[i])))
    return out


def senales(M, Z, barrido, filtro, kk, tpm, edad, salida):
    h, l, c, a, sem, fin4 = M["h"], M["l"], M["c"], M["atr"], M["sem"], M["fin4"]
    n = len(c)
    L = edad * 96
    hi_k = pd.Series(h).rolling(kk).max().shift(1).to_numpy()     # máximo de las K velas anteriores
    lo_k = pd.Series(l).rolling(kk).min().shift(1).to_numpy()
    ent = []
    for k0, d, bot, top in Z:
        if k0 >= n:
            continue
        if filtro == "a favor semanal" and sem[k0] != d:
            continue
        if filtro == "no contra la semanal" and sem[k0] == -d:
            continue
        e = min(n, k0 + L)
        hs, ls, cs = h[k0:e], l[k0:e], c[k0:e]
        # muerte: una vela de 4H cierra más allá de la zona
        muere = fin4[k0:e] & ((cs > top) if d < 0 else (cs < bot))
        fin = np.argmax(muere) if muere.any() else e - k0
        toca = (hs >= bot) if d < 0 else (ls <= top)
        toca[fin:] = False
        if not toca.any():
            continue
        t = int(np.argmax(toca))
        # extremo acumulado desde el toque
        ext = np.maximum.accumulate(hs[t:fin + 1]) if d < 0 else np.minimum.accumulate(ls[t:fin + 1])
        if len(ext) == 0:
            continue
        ok = np.ones(len(ext), bool)
        if barrido:
            ok &= (ext > top) if d < 0 else (ext < bot)
        jj = np.arange(t, t + len(ext)) + k0
        jj = jj[jj < n]
        ok = ok[:len(jj)]
        bos = (c[jj] < lo_k[jj]) if d < 0 else (c[jj] > hi_k[jj])
        ok &= bos
        # el giro debe nacer cerca del extremo (≤ 12 velas = 3 h) y la entrada seguir cerca de la zona
        if not ok.any():
            continue
        q = int(np.argmax(ok))
        j = jj[q]
        seg = hs[t:t + q + 1] if d < 0 else ls[t:t + q + 1]
        j_ext = t + (int(np.argmax(seg)) if d < 0 else int(np.argmin(seg))) + k0
        if j - j_ext > 12:
            continue
        x = ext[q]
        sl = x - d * 0.1 * a[j]
        r = abs(c[j] - sl)
        if r <= 0:
            continue
        tp = c[j] + d * (3 if tpm == "3R" else 2) * r
        if salida == "fin del día NY":
            maxb = max(int(((17 * 60 - M["ny_hm"][j]) % (24 * 60)) // 15), 1)
        else:
            maxb = 96
        ent.append((j, d, sl, tp, maxb, None, None))
    ent.sort(key=lambda x: x[0])
    return ent


BASE = (True, "a favor semanal", 2, 3, "3R", 10, "fin del día NY")
# (barrido, filtro semanal, ancho fractal, K del BOS, TP, edad de la zona en días, salida)
GRID = [(b, f, w, k, t, e, s) for b, f, w, k, t, e, s in itertools.product(
    [True, False], ["a favor semanal", "no contra la semanal", "ninguno"], [2, 3], [3, 6], ["3R", "2R"], [10, 30],
    ["fin del día NY", "96 velas"])]


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    import datos_fx
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    datos = {}
    for m in MERCADOS:
        df = bd.velas_ccxt(merc[m][2], "15m", desde=ahora - pd.Timedelta(days=950))
        if df is not None and len(df) > 20000:
            datos[m] = preparar(df, usu.get(m, (None, 0.0))[1] or 0.0)
            print(f"  {m}: {len(df)} velas desde {df.index[0]:%Y-%m-%d}", flush=True)
    fx = datos_fx.fx_15m("EUR/USD", log=lambda t: print(t, flush=True))
    if fx is not None:
        datos["EUR/USD"] = preparar(fx, usu.get("EUR/USD", (None, 0.00012))[1])
    ZZ = {(m, w): zonas(M, w) for m, M in datos.items() for w in (2, 3)}
    viejo = lambda o: [x for x in o if x[1] < CORTE]
    nuevo = lambda o: [x for x in o if x[1] >= CORTE]
    res = {}
    for v in GRID:
        res[v] = [(m,) + x for m, M in datos.items() for x in e15.correr(M, senales(M, ZZ[(m, v[2])], *v[:2], *v[3:]))]
    print("\n━━━━━━━━ 🎓 VIDEO 2: ZONAS DE 4H + TOMA DE LIQUIDEZ + CONFIRMACIÓN EN 15m ━━━━━━━━")
    print("   regla TAL CUAL: zona de 4H (fractal 2) · espera la barrida del extremo · BOS de 3 velas · a favor de la"
          " estructura semanal · TP 3R · zona viva 10 días · cierre 17:00 NY")
    print(f"   📘 BLOQUE VIEJO: {e15.linea(viejo(res[BASE]))}")
    for m in datos:
        print(f"      {m:<12} {e15.linea([x for x in viejo(res[BASE]) if x[0] == m])}")
    tabla = [(np.mean([x[2] for x in viejo(o)]) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), v) for v, o in res.items()]
    exps = np.array([t[0] for t in tabla])
    gana = np.nanmean(exps > 0) * 100
    print(f"   🏔️ {len(GRID)} hermanas en el bloque viejo: {np.isfinite(exps).sum()} con ≥30 operaciones · ganan {gana:.0f}% · "
          f"mediana {np.nanmedian(exps):+.3f}R")
    tabla.sort(key=lambda t: -np.nan_to_num(t[0], nan=-9))
    print("   10 mejores hermanas del bloque viejo:")
    for e, nn, v in tabla[:10]:
        print(f"      {str(v):<90} n={nn:<5} {e:+.3f}R")
    print("   por pieza (media de las hermanas en el bloque viejo):")
    for k, nom in enumerate(["barrida", "filtro semanal", "ancho fractal", "K del BOS", "TP", "edad zona", "salida"]):
        g = pd.DataFrame([(str(t[2][k]), t[0]) for t in tabla if t[0] == t[0]], columns=["k", "R"]).groupby("k").R.mean()
        print(f"      {nom}: " + " · ".join(f"{i}={r:+.3f}R" for i, r in g.items()))
    for m in datos:
        em = [np.mean([x[2] for x in viejo(o) if x[0] == m] or [np.nan]) for o in res.values()]
        print(f"   🏔️ {m:<12} hermanas que ganan en el bloque viejo: {np.nanmean(np.array(em) > 0) * 100:.0f}%")
    if gana < 60:
        print("   ❌ DESCARTADA antes del examen (protocolo: menos del 60 % de hermanas gana).")
        print("   (solo como información, SIN valor de examen: la regla tal cual en lo nuevo → "
              f"{e15.linea(nuevo(res[BASE]))})")
        return
    mejor = tabla[0][2]
    for etq, v in (("regla TAL CUAL", BASE), (f"mejor hermana {mejor}", mejor)):
        te = nuevo(res[v])
        print(f"   📝 EXAMEN CIEGO · {etq}: {e15.linea(te)}")
        for m in datos:
            print(f"         {m:<12} {e15.linea([x for x in te if x[0] == m])}")
    r10 = [np.mean([x[2] for x in nuevo(res[t[2]])] or [np.nan]) for t in tabla[:10]]
    print(f"   🏔️ las 10 mejores en el examen: media {np.nanmean(r10):+.3f}R · ganan {np.mean(np.array(r10) > 0) * 100:.0f}%")


if __name__ == "__main__":
    main()
