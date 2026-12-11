# -*- coding: utf-8 -*-
"""
✅ TODAS LAS ESTRATEGIAS CON CONFIRMACIÓN (pedido del usuario, 11-dic-2026: "hazle prueba a todo con la confirmación
adecuada de cada estrategia"). Mismas señales y mismas hermanas de cada estudio, pero NO se entra en la señal: se ESPERA
a que la vela siguiente confirme y se entra a su cierre (stop el mismo; objetivo: el mismo múltiplo de R, o el mismo
nivel en el CRT). Dos confirmaciones:
  · SUAVE  : la vela siguiente cierra a favor, más allá del cierre de la vela de la señal
  · FUERTE : la vela siguiente cierra más allá del EXTREMO de la vela de la señal (su máximo en compras, su mínimo en ventas)
Si la vela siguiente toca el stop, no hay operación. Estudios (variable ESTUDIO): crt_amd · velez · dennis · tortugas · profe · zonas · familias15\n(las tres últimas: pedido 'las otras también').
PROTOCOLO (el de siempre): costes al doble · gemela al azar · BLOQUE VIEJO con todas las hermanas (≥ 60 % deben ganar)
· si pasa: regla tal cual y mejor hermana UNA vez en lo nuevo. No envía nada.
"""
import os

import numpy as np
import pandas as pd

import estudio_15m as e15

ESTUDIO = os.environ.get("ESTUDIO", "velez")


def confirmar(M, ent, modo):
    h, l, c = M["h"], M["l"], M["c"]
    out = []
    for x in ent:
        i, d, sl = x[0], x[1], x[2]
        j = i + 1
        if j >= len(c):
            continue
        ref = c[i] if modo == "suave" else (h[i] if d > 0 else l[i])
        if not ((c[j] > ref) if d > 0 else (c[j] < ref)):
            continue
        if (l[j] <= sl) if d > 0 else (h[j] >= sl):
            continue
        if isinstance(x[-1], str):                                     # CRT AMD: (k, d, sl, mitad, opuesto, maxb, salida)
            _, _, _, mid, lejos, maxb, tpm = x
            if (mid - c[j]) * d <= 0:
                continue
            out.append((j, d, sl, mid, lejos, max(maxb - 1, 1), tpm))
        else:                                                          # (i, d, sl, tp, maxb, salida_l, salida_c)
            _, _, _, tp, maxb, sL, sC = x
            r0, r1 = abs(c[i] - sl), abs(c[j] - sl)
            if r0 <= 0 or r1 <= 0:
                continue
            out.append((j, d, sl, c[j] + d * abs(tp - c[i]) / r0 * r1, max(maxb - 1, 1), sL, sC))
    return out


def examen(nombre, datos, grid, base, fsen, fcorrer, corte, piezas, modo, minimo=30):
    viejo = lambda o: [x for x in o if pd.Timestamp(x[1]) < corte]
    nuevo = lambda o: [x for x in o if pd.Timestamp(x[1]) >= corte]
    res = {}
    for v in grid:
        res[v] = []
        for m, M in datos.items():
            e = fsen(M, *v)
            if modo != "sin confirmación":
                e = confirmar(M, e, modo)
            res[v] += [(m,) + x for x in fcorrer(M, e)]
    tabla = [(np.mean([x[2] for x in viejo(o)]) if len(viejo(o)) >= minimo else np.nan, len(viejo(o)), v) for v, o in res.items()]
    exps = np.array([x[0] for x in tabla])
    gana = np.nanmean(exps > 0) * 100 if np.isfinite(exps).any() else 0.0
    print(f"\n▶ {nombre} · {modo.upper()}")
    if base is not None:
        print(f"   📘 viejo · regla tal cual: {e15.linea(viejo(res[base]))}")
    print(f"   🏔️ {len(grid)} hermanas: {np.isfinite(exps).sum()} con ≥{minimo} operaciones · ganan {gana:.0f}% · "
          f"mediana {np.nanmedian(exps):+.3f}R")
    tabla.sort(key=lambda x: -np.nan_to_num(x[0], nan=-9))
    for e, nn, v in tabla[:3]:
        print(f"      {str(v):<90} n={nn:<5} {e:+.3f}R")
    if gana < 60:
        print(f"   ❌ DESCARTADA (menos del 60 % de hermanas gana) · sin valor de examen, tal cual en lo nuevo → "
              f"{e15.linea(nuevo(res[base if base is not None else tabla[0][2]]))}")
        return gana
    mejor = tabla[0][2]
    for et, v in ((("regla TAL CUAL", base),) if base is not None else ()) + ((f"mejor hermana {mejor}", mejor),):
        print(f"   📝 EXAMEN CIEGO · {et}: {e15.linea(nuevo(res[v]))}")
        if len(datos) > 1:
            for m in datos:
                print(f"         {m:<10} {e15.linea([x for x in nuevo(res[v]) if x[0] == m])}")
    return gana


def datos_15m(preparar):
    import ballena_analista as ba
    import ballena_dorada as bd
    import datos_fx
    from estudio_crt_amd import MERCADOS
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    out = {}
    for m in MERCADOS:
        df = bd.velas_ccxt(merc[m][2], "15m", desde=ahora - pd.Timedelta(days=950))
        if df is not None and len(df) > 20000:
            out[m] = preparar(df, usu.get(m, (None, 0.0))[1] or float(df.close.median()) * 0.0004)
    fx = datos_fx.fx_15m("EUR/USD", log=lambda t: None)
    if fx is not None:
        out["EUR/USD"] = preparar(fx, usu.get("EUR/USD", (None, 0.00012))[1] or 0.00012)
    print("  mercados: " + ", ".join(out), flush=True)
    return out


def main():
    modos = ("sin confirmación", "suave", "fuerte")
    print(f"━━━━━━━━ ✅ {ESTUDIO.upper()} CON CONFIRMACIÓN ━━━━━━━━", flush=True)
    if ESTUDIO == "crt_amd":
        import estudio_crt_amd as ca
        datos = datos_15m(ca.preparar)
        for modo in modos:                              # el estudio original lo junta todo
            examen("CRT AMD (todos los mercados juntos)", datos, ca.GRID, ca.BASE, ca.senales, ca.correr, ca.CORTE,
                   ca.PIEZAS, modo)
    elif ESTUDIO in ("velez", "dennis"):
        mod = __import__("estudio_velez" if ESTUDIO == "velez" else "estudio_dennis")
        datos = datos_15m(mod.preparar)
        base = mod.BASE if ESTUDIO == "velez" else mod.BASES["A · ruptura con elefante (Dennis)"]
        bases_extra = [] if ESTUDIO == "velez" else [mod.BASES["B · trampa (CRT)"]]
        for m, M in datos.items():
            for modo in modos:
                examen(m, {m: M}, mod.GRID, base, mod.senales, e15.correr, mod.CORTE, [], modo)
                if bases_extra:
                    viejo = [x for x in e15.correr(M, mod.senales(M, *bases_extra[0]) if modo == "sin confirmación"
                                                   else confirmar(M, mod.senales(M, *bases_extra[0]), modo))]
                    vv = [("x",) + x for x in viejo]
                    print(f"   (opción B · trampa tal cual, todo el periodo: {e15.linea(vv)})")
    elif ESTUDIO == "profe":
        import estudio_crt_profe as cp
        datos = datos_15m(cp.preparar)
        for modo in modos:
            examen("CRT DEL PROFESOR (todos los mercados juntos)", datos, cp.GRID, cp.BASE, cp.senales, e15.correr,
                   cp.CORTE, [], modo)
    elif ESTUDIO == "zonas":
        import estudio_zonas as ez
        datos = datos_15m(ez.preparar)
        zz = {}

        def fsen(M, *v):
            k = (id(M), v[2])
            if k not in zz:
                zz[k] = ez.zonas(M, v[2])
            return ez.senales(M, zz[k], *v[:2], *v[3:])
        for modo in modos:
            examen("ZONAS 4H + LIQUIDEZ (todos los mercados juntos)", datos, ez.GRID, ez.BASE, fsen, e15.correr,
                   ez.CORTE, [], modo)
    elif ESTUDIO == "familias15":                          # las 8 familias clásicas de 15m (ORB, Asia, PDH/PDL, VWAP...)
        datos = datos_15m(e15.preparar)
        ses = {id(M): e15.sesgo_horas(M) for M in datos.values()}
        for fam, (fn, grid) in e15.FAMILIAS.items():
            fsen = (lambda M, *v, fn=fn: fn(M, *v, ses[id(M)])) if fam.startswith("8") else fn
            for modo in modos:
                examen(f"{fam} (todos los mercados juntos)", datos, grid, None, fsen, e15.correr, e15.CORTE, [], modo)
    elif ESTUDIO == "tortugas":
        import ballena_dorada as bd
        import estudio_dennis as ed
        ahora = pd.Timestamp.now(tz="UTC")
        dd = {}
        for m, tk in ed.DIARIO.items():
            d = bd.velas_yf(tk, "1d", desde=ahora - pd.Timedelta(days=3650))
            if d is not None and len(d) > 1000:
                if "volume" not in d:
                    d["volume"] = 1.0
                dd[m] = ed.preparar_d(d, float(d.close.median()) * 0.0002)
        print("  mercados: " + ", ".join(dd), flush=True)
        for modo in modos:
            examen("TORTUGAS · cartera completa", dd, ed.GRID_T, ed.BASE_T, ed.senales_t, e15.correr, ed.CORTE_T, [], modo)
        for m in ("Bitcoin", "Ethereum", "Oro", "NASDAQ"):
            if m in dd:
                for modo in modos:
                    examen(f"TORTUGAS · {m}", {m: dd[m]}, ed.GRID_T, ed.BASE_T, ed.senales_t, e15.correr, ed.CORTE_T, [],
                           modo, minimo=15)


if __name__ == "__main__":
    main()
