# -*- coding: utf-8 -*-
"""
🕯️ CRT · MODELO AMD COMPLETO (texto del usuario, 11-dic-2026), en reglas exactas y con PRECIOS REALES de 15m:
  VELA 1 (acumulación): la vela de temporalidad alta (4H de Nueva York: 21-01, 01-05, 05-09, 09-13, 13-17, 17-21, o 1H)
          marca el CRT High y el CRT Low.
  VELA 2 (manipulación / turtle soup): el precio perfora UN extremo de la vela 1 (no los dos).
  GATILLO en 15m (mientras la vela 2 hace la mecha): cambio de estructura (MSS) = una vela de 15m cierra más allá del
          extremo de las 3 velas que hicieron el barrido, DE VUELTA dentro del rango de la vela 1, y (si se pide) con un
          FVG (hueco de valor justo) en el movimiento de vuelta. Entrada al cierre de esa vela.
  STOP: detrás de la mecha del barrido (+0,1 ATR de 15m).
  OBJETIVO: el 50 % de la vela 1 (equilibrio) y el extremo opuesto de la vela 1. Gestión del texto: la mitad en el 50 %,
          stop a la entrada (break even) y el resto al extremo opuesto. Tiempo máximo: hasta el final de la vela 3.
  FILTROS: KILLZONES (hora Colombia 2:00-5:00 Londres y 7:00-10:00 Nueva York) · POI: el barrido toma también el
          máximo/mínimo del día anterior (día de Nueva York 17:00 → 17:00).
PROTOCOLO (el de siempre): costes al doble (spread + 0,10 ATR) · gemela al azar (misma vela, dirección contraria) ·
BLOQUE VIEJO (hasta abr-2026) con TODAS las hermanas (variantes de cada pieza): si menos del 60 % gana, se descarta
sin mirar el examen · si pasa: la regla TAL CUAL y la mejor hermana, UNA vez en lo nuevo (abr-2026 → hoy).
No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15

CORTE = pd.Timestamp("2026-04-01", tz="UTC")
MERCADOS = ("Oro (XAU)", "Bitcoin", "Ethereum")
SLIP = 0.10


def preparar(df, sp):
    M = e15.preparar(df, sp)
    ny = df.index.tz_convert("America/New_York").tz_localize(None)
    M["b4"] = ((ny - pd.Timedelta(hours=1)).floor("4h") + pd.Timedelta(hours=1)).values
    M["b1"] = ny.floor("1h").values
    dia = (ny - pd.Timedelta(hours=17)).floor("D")
    D = df.assign(dia=dia.values).groupby("dia").agg(h=("high", "max"), l=("low", "min"))
    M["pdh"] = D.h.shift(1).reindex(dia).to_numpy()
    M["pdl"] = D.l.shift(1).reindex(dia).to_numpy()
    col = df.index.tz_convert("America/Bogota")
    hc = col.hour.values
    M["kz"] = ((hc >= 2) & (hc < 5)) | ((hc >= 7) & (hc < 10))
    return M


def senales(M, htf, ventana, fvg, kz, poi, tpm):
    h, l, c, a = M["h"], M["l"], M["c"], M["atr"]
    n = len(c)
    ids = M["b4" if htf == "4H" else "b1"]
    cambio = np.r_[True, ids[1:] != ids[:-1]]
    ini = np.nonzero(cambio)[0]
    fin = np.r_[ini[1:], n]
    ent = []
    for q in range(1, len(ini) - 1):
        s1, e1 = ini[q - 1], fin[q - 1]                      # vela 1
        s2, e2 = ini[q], fin[q]                              # vela 2
        e3 = fin[q + 1]                                      # fin de la vela 3
        if e1 - s1 < 2 or e2 - s2 < 2:
            continue
        H1, L1 = h[s1:e1].max(), l[s1:e1].min()
        mid = (H1 + L1) / 2
        hasta = e2 if ventana == "vela 2" else e3
        ext_up, j_up, ext_dn, j_dn = -np.inf, -1, np.inf, -1
        for k in range(s2, hasta):
            if h[k] > H1 and h[k] > ext_up:
                ext_up, j_up = h[k], k
            if l[k] < L1 and l[k] < ext_dn:
                ext_dn, j_dn = l[k], k
            if j_up >= 0 and j_dn >= 0:
                break                                        # barrió los dos extremos: no es CRT
            for d, ext, j in ((-1, ext_up, j_up), (1, ext_dn, j_dn)):
                if j < 0 or k <= j:
                    continue
                ref = l[max(s2, j - 2):j + 1].min() if d < 0 else h[max(s2, j - 2):j + 1].max()
                vuelta = (c[k] < ref and c[k] < H1) if d < 0 else (c[k] > ref and c[k] > L1)
                if not vuelta:
                    continue
                if fvg:
                    xs = range(max(j + 2, s2 + 2), k + 1)
                    if not any((l[x - 2] > h[x]) if d < 0 else (h[x - 2] < l[x]) for x in xs):
                        continue
                if kz and not M["kz"][k]:
                    continue
                if poi and not ((ext > M["pdh"][k]) if d < 0 else (ext < M["pdl"][k])):
                    continue
                lejos = L1 if d < 0 else H1
                if (lejos - c[k]) * d <= 0 or (mid - c[k]) * d <= 0:
                    continue                                 # ya pasó el 50 %: no hay recorrido
                sl = ext - d * 0.1 * a[k]
                ent.append((k, d, sl, mid, lejos, max(e3 - k - 1, 1), tpm))
                break
            else:
                continue
            break
    return ent


def sim2(h, l, c, i, d, sl, mid, lejos, coste, maxb, tpm):
    """R de la operación (con costes) · tpm: '50 %' · 'opuesto' · 'mitad en el 50 % + BE + resto al opuesto'."""
    r = abs(c[i] - sl)
    if not r > 0:
        return None
    fin = min(len(c), i + 1 + maxb)
    tp = mid if tpm == "50 %" else lejos
    medio = tpm.startswith("mitad")
    asegurado, stop = 0.0, sl
    for j in range(i + 1, fin):
        if (l[j] <= stop) if d > 0 else (h[j] >= stop):
            resto = (stop - c[i]) * d / r
            return (asegurado + (0.5 if asegurado else 1.0) * resto) - coste / r, j
        if medio and not asegurado and ((h[j] >= mid) if d > 0 else (l[j] <= mid)):
            asegurado, stop = 0.5 * abs(mid - c[i]) / r, c[i]
            if (h[j] >= lejos) if d > 0 else (l[j] <= lejos):
                return asegurado + 0.5 * abs(lejos - c[i]) / r - coste / r, j
            continue
        if (h[j] >= tp) if d > 0 else (l[j] <= tp):
            return (asegurado + (0.5 if asegurado else 1.0) * abs(tp - c[i]) / r) - coste / r, j
    if fin - i - 1 < maxb:
        return None
    resto = d * (c[fin - 1] - c[i]) / r
    return asegurado + (0.5 if asegurado else 1.0) * resto - coste / r, fin - 1


def correr(M, ent):
    h, l, c, a = M["h"], M["l"], M["c"], M["atr"]
    out, libre = [], -1
    for i, d, sl, mid, lejos, maxb, tpm in ent:
        if i <= libre or not np.isfinite(sl) or a[i] <= 0:
            continue
        coste = M["sp"] + SLIP * a[i]
        s = sim2(h, l, c, i, d, sl, mid, lejos, coste, maxb, tpm)
        if s is None:
            continue
        r_, j = s
        rr = abs(c[i] - sl)
        z = sim2(h, l, c, i, -d, c[i] + d * rr, c[i] - (mid - c[i]), c[i] - (lejos - c[i]), coste, j - i, tpm)
        out.append((M["t"][i], r_, r_ if z is None else z[0]))
        libre = j
    return out


BASE = ("4H", "vela 2", True, True, True, "mitad en el 50 % + BE + resto al opuesto")
GRID = list(itertools.product(["4H", "1H"], ["vela 2", "vela 2 y 3"], [True, False], [True, False], [True, False],
                              ["mitad en el 50 % + BE + resto al opuesto", "50 %", "opuesto"]))
PIEZAS = ["temporalidad alta", "ventana de entrada", "FVG", "killzones", "POI día anterior", "salida"]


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
            datos[m] = preparar(df, usu.get(m, (None, 0.0))[1] or float(df.close.median()) * 0.0004)
            print(f"  {m}: {len(df)} velas desde {df.index[0]:%Y-%m-%d}", flush=True)
    for par in datos_fx.PARES:
        fx = datos_fx.fx_15m(par, log=lambda t: print(t, flush=True))
        if fx is not None:
            datos[par] = preparar(fx, usu.get(par, (None, 0.0))[1] or 0.0)
            print(f"  {par}: {len(fx)} velas desde {fx.index[0]:%Y-%m-%d}", flush=True)
    t = lambda x: pd.Timestamp(x[1])
    viejo = lambda o: [x for x in o if t(x) < CORTE]
    nuevo = lambda o: [x for x in o if t(x) >= CORTE]
    res = {v: [(m,) + x for m, M in datos.items() for x in correr(M, senales(M, *v))] for v in GRID}
    print("\n━━━━━━━━ 🕯️ CRT · MODELO AMD COMPLETO (vela 1 rango · vela 2 barrido · MSS + FVG en 15m) ━━━━━━━━")
    print("   regla TAL CUAL: rango 4H · entrada durante la vela 2 · MSS + FVG · killzones · POI del día anterior · "
          "mitad en el 50 % + BE + resto al extremo opuesto · costes al doble")
    print(f"   📘 BLOQUE VIEJO (hasta abr-2026): {e15.linea(viejo(res[BASE]))}")
    for m in datos:
        print(f"      {m:<12} {e15.linea([x for x in viejo(res[BASE]) if x[0] == m])}")
    tabla = [(np.mean([x[2] for x in viejo(o)]) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), v) for v, o in res.items()]
    exps = np.array([x[0] for x in tabla])
    gana = np.nanmean(exps > 0) * 100
    print(f"   🏔️ {len(GRID)} hermanas en el bloque viejo: {np.isfinite(exps).sum()} con ≥30 operaciones · ganan {gana:.0f}% · "
          f"mediana {np.nanmedian(exps):+.3f}R")
    tabla.sort(key=lambda x: -np.nan_to_num(x[0], nan=-9))
    print("   10 mejores hermanas del bloque viejo:")
    for e, nn, v in tabla[:10]:
        print(f"      {str(v):<100} n={nn:<5} {e:+.3f}R")
    print("   por pieza (media de las hermanas en el bloque viejo):")
    for k, nom in enumerate(PIEZAS):
        g = pd.DataFrame([(str(x[2][k]), x[0]) for x in tabla if x[0] == x[0]], columns=["k", "R"]).groupby("k").R.mean()
        print(f"      {nom}: " + " · ".join(f"{i}={r:+.3f}R" for i, r in g.items()))
    for m in datos:
        em = [np.mean([x[2] for x in viejo(o) if x[0] == m] or [np.nan]) for o in res.values()]
        print(f"   🏔️ {m:<12} hermanas que ganan en el bloque viejo: {np.nanmean(np.array(em) > 0) * 100:.0f}%")
    if gana < 60:
        print("   ❌ DESCARTADA antes del examen (protocolo: menos del 60 % de hermanas gana).")
        print(f"   (solo información, SIN valor de examen: la regla tal cual en lo nuevo → {e15.linea(nuevo(res[BASE]))})")
        return
    mejor = tabla[0][2]
    for etq, v in (("regla TAL CUAL", BASE), (f"mejor hermana {mejor}", mejor)):
        te = nuevo(res[v])
        print(f"   📝 EXAMEN CIEGO · {etq}: {e15.linea(te)}")
        for m in datos:
            print(f"         {m:<12} {e15.linea([x for x in te if x[0] == m])}")
    r10 = [np.mean([x[2] for x in nuevo(res[x[2]])] or [np.nan]) for x in tabla[:10]]
    print(f"   🏔️ las 10 mejores en el examen: media {np.nanmean(r10):+.3f}R · ganan {np.mean(np.array(r10) > 0) * 100:.0f}%")


if __name__ == "__main__":
    main()
