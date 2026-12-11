# -*- coding: utf-8 -*-
"""
🎓 LA ESTRATEGIA DEL PROFESOR (video CRT, transcripción del usuario, 10-dic-2026), en reglas exactas:
  PASO 1 · BIAS DIARIO (día de Nueva York, 17:00 → 17:00): la vela A es alcista y la vela B (ayer) CIERRA con el cuerpo
           por ENCIMA del máximo de A → hoy solo COMPRAS, objetivo = el máximo de B. (Ventas: al revés.) Nunca contra el bias.
  PASO 2 · TIMING DE LA VELA DE 4H (hora de Nueva York: 01:00-05:00 Londres, 05:00-09:00, 09:00-13:00 Nueva York): la vela
           de 4H "abre bajista" (el precio cae bajo su apertura) y MANIPULA el mínimo de la vela de 4H anterior. Esa es la
           zona de las mejores compras (bajo la apertura y bajo el mínimo anterior): Power of 3 (acumulación,
           manipulación, distribución).
  PASO 3 · CONFIRMACIÓN EN 15m (M15 confirma la vela de 4H): cambio de estructura (BOS) = una vela de 15m cierra por
           encima del máximo de las velas que hicieron el mínimo. Entrada al cierre de esa vela.
  RIESGO  · SL bajo el mínimo de la manipulación (−0,1 ATR) · TP = el objetivo diario si da al menos 1:3 (el profesor
           busca 1:3) · se cierra al final del día de Nueva York (17:00) si no tocó nada.
PROTOCOLO (el mismo de los 4 sistemas del usuario): Oro, Bitcoin, Ethereum y EUR/USD (el par del video) en 15m ·
costes al doble · BLOQUE VIEJO (2024 → abr-2026) con 192 hermanas · si menos del 60 % gana, se descarta sin mirar el
examen · si pasa: la regla TAL CUAL (prerregistrada) y la mejor hermana, UNA vez en lo nuevo (abr-2026 → hoy).
Gemela al azar. No envía nada.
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
    dia = (ny - pd.Timedelta(hours=17)).floor("D")                 # día de Nueva York 17:00 → 17:00
    h4 = (ny - pd.Timedelta(hours=1)).floor("4h") + pd.Timedelta(hours=1)   # bloques 21-01, 01-05, 05-09, 09-13...
    D = df.assign(dia=dia.values).groupby("dia").agg(o=("open", "first"), h=("high", "max"), l=("low", "min"), c=("close", "last"))
    A, B = D.shift(2), D.shift(1)
    D["sube"] = (B.c > A.h)
    D["sube_a"] = D.sube & (A.c > A.o)
    D["baja"] = (B.c < A.l)
    D["baja_a"] = D.baja & (A.c < A.o)
    D["obj_up"], D["obj_dn"] = B.h, B.l
    for k in ("sube", "sube_a", "baja", "baja_a", "obj_up", "obj_dn"):
        M[k] = D[k].reindex(dia).to_numpy()
    M["h4"], M["dia_ny"] = h4.values, dia.values
    M["h4_hora"] = h4.hour.values
    M["ny_hm"] = ny.hour.values * 60 + ny.minute.values
    return M


def senales(M, vela_a, bloques, ventana, barrido, conf, tpm):
    h, l, c, o, a = M["h"], M["l"], M["c"], M["o"], M["atr"]
    n = len(c)
    ids = M["h4"]
    cambio = np.r_[True, ids[1:] != ids[:-1]]
    ini = np.nonzero(cambio)[0]
    fin = np.r_[ini[1:], n]
    ent = []
    for q in range(1, len(ini)):
        s, e = ini[q], fin[q]
        if M["h4_hora"][s] not in bloques or e - s < 4:
            continue
        up = M["sube_a" if vela_a else "sube"][s]
        dn = M["baja_a" if vela_a else "baja"][s]
        if up is True or up == 1:
            d = 1
        elif dn is True or dn == 1:
            d = -1
        else:
            continue
        obj = M["obj_up"][s] if d > 0 else M["obj_dn"][s]
        if not np.isfinite(obj):
            continue
        ps, pe = ini[q - 1], s
        prev_ext = l[ps:pe].min() if d > 0 else h[ps:pe].max()
        open4 = o[s]
        ext, j_ext = (np.inf, -1) if d > 0 else (-np.inf, -1)
        for k in range(s, min(e, s + ventana)):
            if (l[k] < ext) if d > 0 else (h[k] > ext):
                ext, j_ext = (l[k], k) if d > 0 else (h[k], k)
                continue
            if j_ext < 0:
                continue
            manip = (ext < open4) if d > 0 else (ext > open4)
            if barrido:
                manip = manip and ((ext < prev_ext) if d > 0 else (ext > prev_ext))
            if not manip:
                continue
            ref = (h[max(s, j_ext - 2):j_ext + 1].max() if d > 0 else l[max(s, j_ext - 2):j_ext + 1].min()) if conf == "BOS 3 velas" \
                else (h[j_ext] if d > 0 else l[j_ext])
            if not ((c[k] > ref) if d > 0 else (c[k] < ref)):
                continue
            if (obj - c[k]) * d <= 0:
                break                                          # el objetivo del día ya se cumplió
            sl = ext - d * 0.1 * a[k]
            r = abs(c[k] - sl)
            if tpm == "3R":
                tp = c[k] + d * 3 * r
            elif tpm == "objetivo diario (si da 1:3)":
                if abs(obj - c[k]) < 3 * r:
                    break
                tp = obj
            else:
                tp = obj
            # cierre a las 17:00 de Nueva York (fin del día)
            hm = M["ny_hm"][k]
            faltan = ((17 * 60 - hm) % (24 * 60)) // 15
            ent.append((k, d, sl, tp, max(int(faltan), 1), None, None))
            break
    return ent


BASE = (True, (1, 5, 9), 8, True, "BOS 3 velas", "objetivo diario (si da 1:3)")
GRID = list(itertools.product([True, False], [(1,), (5,), (9,), (1, 5, 9)], [4, 8], [True, False],
                              ["BOS 3 velas", "cierre sobre la vela del mínimo"],
                              ["objetivo diario (si da 1:3)", "3R", "objetivo diario"]))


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
    viejo = lambda o: [x for x in o if x[1] < CORTE]
    nuevo = lambda o: [x for x in o if x[1] >= CORTE]
    res = {}
    for v in GRID:
        res[v] = [(m,) + x for m, M in datos.items() for x in e15.correr(M, senales(M, *v))]
    print("\n━━━━━━━━ 🎓 LA ESTRATEGIA DEL PROFESOR (CRT + timing de 4H + confirmación en 15m) ━━━━━━━━")
    print("   regla TAL CUAL: vela A alcista · bloques 01/05/09 NY · confirmación en las primeras 2 horas · barre el mínimo"
          " de la 4H anterior · BOS de 3 velas · TP = objetivo diario si da 1:3")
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
        print(f"      {str(v):<110} n={nn:<5} {e:+.3f}R")
    print("   por pieza (media de las hermanas en el bloque viejo):")
    for k, nom in enumerate(["vela A alcista", "bloques", "ventana", "barrido 4H previo", "confirmación", "TP"]):
        g = pd.DataFrame([(str(t[2][k]), t[0]) for t in tabla if t[0] == t[0]], columns=["k", "R"]).groupby("k").R.mean()
        print(f"      {nom}: " + " · ".join(f"{i}={r:+.3f}R" for i, r in g.items()))
    # por mercado: ¿en cuál funciona? (bloque viejo, todas las hermanas)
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
