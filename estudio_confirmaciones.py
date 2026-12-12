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
# 2ª vuelta (pedido del usuario: "la confirmación a veces no es inmediata, a veces dura varias velas"): se ESPERA
MODOS = ("sin confirmación", "fuerte", "fuerte ≤4", "fuerte ≤12")
MODOS_CRT = MODOS + ("MSS ≤8", "MSS ≤16")
# 3ª vuelta (pedido del usuario: "con confirmación tiene que ser positivo, algo estás haciendo mal"): tras confirmar, el
# STOP va DETRÁS de las velas de confirmación (no el de la señal) y el objetivo es el MISMO → riesgo menor, más R por acierto
LTF = os.environ.get("LTF") == "1"
# 6ª vuelta (pedido del usuario, 12-dic-2026: "hazlo con datos de este año, todos; no me interesan los viejos porque el
# mercado cambió"): SOLO 2026. Las hermanas se juzgan en ENE-JUN 2026 y el examen ciego es JUL-HOY 2026.
SOLO_AÑO = os.environ.get("SOLO_2026") == "1"
INI_AÑO, MITAD_AÑO = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")
FIN_AÑO = pd.Timestamp.now(tz="UTC").normalize()      # "de enero hasta AYER": se corta a las 00:00 UTC de hoy
T_AÑO = [("2026 (1-ENE a AYER)", INI_AÑO, FIN_AÑO)]   # sin examen ciego (pedido: "quita examen a ciegas")
if LTF:                                               # 4ª vuelta: confirmación en 5m (señal 15m) / 15m (señal 1H)
    MODOS = ("sin confirmación", "LTF fuerte ≤4", "LTF fuerte ≤4 SL corto", "LTF MSS ≤4", "LTF MSS ≤4 SL corto")
    MODOS_CRT = MODOS
    if os.environ.get("R2") == "1":                   # 5ª vuelta (pedido: "el CRT con confirmación en temporalidad
        MODOS_CRT = ("sin confirmación", "sin confirmación 2R", "LTF fuerte ≤4 2R", "LTF MSS ≤4 2R",  # menor 1:2")
                     "LTF MSS ≤8 2R", "LTF MSS ≤4 SL corto 2R", "LTF MSS ≤8 SL corto 2R")
if os.environ.get("SOLO_2026") == "1":                 # 7ª vuelta (pedido: "todo tipo de confirmación de cada
    _B = (("LTF suave ≤1", "LTF fuerte ≤1", "LTF fuerte ≤4", "LTF fuerte ≤12", "LTF fuerte ≤1 SL corto",   # estrategia,
           "LTF fuerte ≤4 SL corto", "LTF fuerte ≤12 SL corto", "LTF MSS ≤4", "LTF MSS ≤8",              # de todas las
           "LTF MSS ≤4 SL corto", "LTF MSS ≤8 SL corto") if LTF else                                     # formas")
          ("suave", "fuerte", "fuerte ≤4", "fuerte ≤12", "fuerte ≤1 SL corto", "fuerte ≤4 SL corto",
           "fuerte ≤12 SL corto", "MSS ≤8", "MSS ≤16", "MSS ≤8 SL corto", "MSS ≤16 SL corto"))
    MODOS = MODOS_CRT = tuple(m + r for m in ("sin confirmación",) + _B for r in ("", " 2R"))
if os.environ.get("DIA") == "1":                       # 8ª vuelta (pedido 12-dic-2026: "el CRT esperando la
    MODOS = MODOS_CRT = ("sin confirmación", "DÍA fuerte", "DÍA MSS", "DÍA LTF fuerte", "DÍA LTF MSS",  # confirmación
                         "DÍA fuerte 2R", "DÍA MSS 2R", "DÍA LTF fuerte 2R", "DÍA LTF MSS 2R")         # durante el día")
elif os.environ.get("SL_CORTO") == "1":
    MODOS = ("sin confirmación", "fuerte ≤1 SL corto", "fuerte ≤4 SL corto", "fuerte ≤12 SL corto")
    MODOS_CRT = MODOS + ("MSS ≤8 SL corto", "MSS ≤16 SL corto")


def confirmar(M, ent, modo):
    """modo: 'suave' · 'fuerte' (la vela siguiente) · 'fuerte ≤N' (ESPERA hasta N velas a que una cierre más allá del
    extremo de la vela de la señal; si antes toca el stop, se cancela) · 'MSS ≤N' (CRT: espera hasta N velas a que el
    precio ROMPA LA ESTRUCTURA: cierre más allá del último mínimo/máximo que dejó antes de barrer)."""
    h, l, c = M["h"], M["l"], M["c"]
    espera = int(modo.split("≤")[1].split()[0]) if "≤" in modo else 1
    out = []
    for x in ent:
        i, d, sl = x[0], x[1], x[2]
        if modo.startswith("suave"):
            ref = c[i]
        elif modo.startswith("MSS"):
            j0 = max(0, i - 16)                       # el barrido: el extremo de las 16 velas previas
            js = j0 + (int(np.argmax(h[j0:i + 1])) if d < 0 else int(np.argmin(l[j0:i + 1])))
            a0 = max(0, js - 12)
            ref = (l[a0:js].min() if d < 0 else h[a0:js].max()) if js > a0 else (l[i] if d < 0 else h[i])
        else:
            ref = h[i] if d > 0 else l[i]
        j = None
        for k in range(i + 1, min(i + 1 + espera, len(c))):
            if (l[k] <= sl) if d > 0 else (h[k] >= sl):
                break
            if (c[k] > ref) if d > 0 else (c[k] < ref):
                j = k
                break
        if j is None:
            continue
        if "SL corto" in modo:                        # stop DETRÁS de las velas de confirmación (i..j) + 0,1 ATR
            a_ = M["atr"][j]
            sl = (l[i:j + 1].min() - 0.1 * a_) if d > 0 else (h[i:j + 1].max() + 0.1 * a_)
            if (c[j] - sl) * d <= 0.2 * a_:
                continue
            if isinstance(x[-1], str):
                _, _, _, mid, lejos, maxb, tpm = x
                if (mid - c[j]) * d <= 0:
                    continue
                out.append((j, d, sl, mid, lejos, max(maxb - (j - i), 1), tpm))
            else:                                     # el MISMO objetivo de la señal
                _, _, _, tp, maxb, sL, sC = x
                if (tp - c[j]) * d <= 0:
                    continue
                out.append((j, d, sl, tp, max(maxb - (j - i), 1), sL, sC))
            continue
        if isinstance(x[-1], str):                                     # CRT AMD: (k, d, sl, mitad, opuesto, maxb, salida)
            _, _, _, mid, lejos, maxb, tpm = x
            if (mid - c[j]) * d <= 0:
                continue
            out.append((j, d, sl, mid, lejos, max(maxb - (j - i), 1), tpm))
        else:                                                          # (i, d, sl, tp, maxb, salida_l, salida_c)
            _, _, _, tp, maxb, sL, sC = x
            r0, r1 = abs(c[i] - sl), abs(c[j] - sl)
            if r0 <= 0 or r1 <= 0:
                continue
            tpj = tp if TP_FIJO else c[j] + d * abs(tp - c[i]) / r0 * r1   # DOL: el objetivo es un NIVEL fijo
            if (tpj - c[j]) * d <= 0:
                continue
            out.append((j, d, sl, tpj, max(maxb - (j - i), 1), sL, sC))
    return out


def confirmar_ltf(MH, ML, ent, modo):
    """✅ CONFIRMACIÓN EN LA TEMPORALIDAD MENOR (pedido del usuario: "las confirmaciones se miran en 15 y 5"): señal en
    15m → se confirma en velas de 5m · señal en 1H → en velas de 15m. Al cerrar la vela de la señal se miran las velas
    menores siguientes (hasta N velas de la señal):
      'LTF fuerte ≤N'  una vela menor cierra más allá del extremo de la vela de la señal
      'LTF MSS ≤N'     ruptura de estructura en la menor: cierra más allá del último mínimo (venta) / máximo (compra)
                       que dejó antes de hacer su extremo
    Si antes toca el stop, se cancela. Se entra al cierre de esa vela menor y se sigue la operación en la menor.
    ' SL corto' → stop detrás de las velas menores desde el extremo hasta la confirmación (+0,1 ATR de la señal) y el
    MISMO objetivo; si no, el stop de la señal y el mismo múltiplo de R."""
    tH, tL = np.asarray(MH["t"].asi8 if hasattr(MH["t"], "asi8") else MH["t"]), np.asarray(ML["t"].asi8)
    hH, lH, aH = MH["h"], MH["l"], MH["atr"]
    hL, lL, cL = ML["h"], ML["l"], ML["c"]
    pasoH = int(np.median(np.diff(tH[:2000])))
    pasoL = int(np.median(np.diff(tL[:2000])))
    q = max(1, round(pasoH / pasoL))
    n_h = int(modo.split("≤")[1].split()[0]) if "≤" in modo else 4
    espera = n_h * q
    corto = "SL corto" in modo
    out = []
    for x in ent:
        i, d, sl = x[0], x[1], x[2]
        k0 = int(np.searchsorted(tL, tH[i] + pasoH))
        if k0 >= len(cL) or k0 < 40 or tL[k0] - (tH[i] + pasoH) > pasoL:
            continue
        if "MSS" in modo:
            w0 = max(0, k0 - 4 * q)
            js = w0 + (int(np.argmax(hL[w0:k0])) if d < 0 else int(np.argmin(lL[w0:k0])))
            a0 = max(0, js - 3 * q)
            if js <= a0:
                continue
            ref = lL[a0:js].min() if d < 0 else hL[a0:js].max()
            desde = js
        elif "suave" in modo:                         # una vela menor cierra más allá del CIERRE de la vela de la señal
            ref = MH["c"][i]
            desde = max(0, k0 - q)
        else:
            ref = hH[i] if d > 0 else lH[i]
            desde = max(0, k0 - q)
        j = None
        for k in range(k0, min(k0 + espera, len(cL))):
            if (lL[k] <= sl) if d > 0 else (hL[k] >= sl):
                break
            if (cL[k] > ref) if d > 0 else (cL[k] < ref):
                j = k
                break
        if j is None:
            continue
        e = cL[j]
        sl2 = ((lL[desde:j + 1].min() - 0.1 * aH[i]) if d > 0 else (hL[desde:j + 1].max() + 0.1 * aH[i])) if corto else sl
        if (e - sl2) * d <= 0.2 * aH[i] * (0.5 if corto else 0):
            continue
        if "2R" in modo:                              # objetivo FIJO 1:2 desde la entrada confirmada
            tp2 = e + d * 2.0 * abs(e - sl2)
            mb = max(x[5] if isinstance(x[-1], str) else x[4], 24) * q
            out.append((j, d, sl2, tp2, tp2, mb, "opuesto") if isinstance(x[-1], str) else (j, d, sl2, tp2, mb, None, None))
            continue
        if isinstance(x[-1], str):                                     # CRT AMD
            _, _, _, mid, lejos, maxb, tpm = x
            if (mid - e) * d <= 0:
                continue
            out.append((j, d, sl2, mid, lejos, max(maxb * q - (j - k0), 1), tpm))
        else:
            _, _, _, tp, maxb, _, _ = x
            if corto or TP_FIJO:
                tp2 = tp
            else:
                r0, r1 = abs(MH["c"][i] - sl), abs(e - sl)
                if r0 <= 0 or r1 <= 0:
                    continue
                tp2 = e + d * abs(tp - MH["c"][i]) / r0 * r1
            if (tp2 - e) * d <= 0:
                continue
            out.append((j, d, sl2, tp2, max(maxb * q - (j - k0), 1), None, None))
    return out


TP_FIJO = False          # True (estudio DOL): el objetivo es la liquidez (un nivel), no un múltiplo de R
RR_MIN = 1.0             # con TP_FIJO: tras confirmar, el DOL debe quedar al menos a 1:1


def confirmar_dia(MH, ML, ent, modo):
    """☀️ CONFIRMACIÓN DURANTE TODO EL DÍA (CRT): tras la señal se espera SIN límite de velas hasta que se acabe la
    operación posible (maxb de la señal = hasta las 17:00 de Nueva York en el CRT). Si el precio sigue barriendo (hace
    un extremo nuevo en contra), NO se cancela: el barrido se mueve a ese extremo y se sigue esperando. Confirma:
      'fuerte' → una vela cierra más allá del extremo de la vela que hizo el barrido
      'MSS'    → una vela cierra más allá del último máximo (compras) / mínimo (ventas) previo al barrido (12 velas)
    En velas de la señal o, con 'LTF', en la temporalidad menor. Stop: tras el extremo del barrido, a la misma distancia
    que tenía la señal · objetivo: el mismo nivel (DOL) o 1:2 con '2R'."""
    ltf = "LTF" in modo
    MC = ML if ltf else MH
    tH, tC = np.asarray(MH["t"].asi8), np.asarray(MC["t"].asi8)
    h, l, c = MC["h"], MC["l"], MC["c"]
    hH, lH, aH = MH["h"], MH["l"], MH["atr"]
    pasoH = int(np.median(np.diff(tH[:2000])))
    q = max(1, round(pasoH / int(np.median(np.diff(tC[:2000]))))) if ltf else 1
    mss = "MSS" in modo
    W = 12 * q
    out = []
    for x in ent:
        i, d, sl = x[0], x[1], x[2]
        crt = isinstance(x[-1], str)
        tp, maxb = (x[3], x[5]) if crt else (x[3], x[4])
        ext = lH[i] if d > 0 else hH[i]
        off = abs(ext - sl)                                   # distancia del stop tras el extremo
        k0 = int(np.searchsorted(tC, tH[i] + pasoH)) if ltf else i + 1
        if k0 >= len(c) or (ltf and (k0 < W or tC[k0] - (tH[i] + pasoH) > pasoH)):
            continue
        if ltf:                                               # el extremo del barrido en la menor
            w0 = max(0, k0 - q)
            jx = w0 + (int(np.argmin(l[w0:k0])) if d > 0 else int(np.argmax(h[w0:k0])))
        else:
            jx = i

        def referencia(jx):
            if mss:
                a0 = max(0, jx - W)
                return (h[a0:jx].max() if d > 0 else l[a0:jx].min()) if jx > a0 else (h[jx] if d > 0 else l[jx])
            return h[jx] if d > 0 else l[jx]
        ref = referencia(jx)
        fin = min(len(c), k0 + maxb * q)
        j = None
        for k in range(k0, fin):
            if (l[k] < ext) if d > 0 else (h[k] > ext):      # sigue barriendo: el barrido se mueve
                ext, jx = (l[k] if d > 0 else h[k]), k
                ref = referencia(jx)
                if (tp - ext) * d <= 0:
                    break
                continue
            if (c[k] > ref) if d > 0 else (c[k] < ref):
                j = k
                break
        if j is None:
            continue
        e = c[j]
        sl2 = ext - d * off
        if (e - sl2) * d <= 0:
            continue
        resto = max(fin - j, 1)
        if "2R" in modo:
            tp2 = e + d * 2.0 * abs(e - sl2)
            out.append((j, d, sl2, tp2, tp2, resto, "opuesto") if crt else (j, d, sl2, tp2, resto, None, None))
            continue
        if (tp - e) * d <= 0:
            continue
        out.append((j, d, sl2, tp, x[4], resto, x[6]) if crt else (j, d, sl2, tp, resto, None, None))
    return out


def a2r(M, e):
    """Objetivo FIJO 1:2 desde la entrada (misma temporalidad)."""
    c = M["c"]
    return [(x[0], x[1], x[2], c[x[0]] + x[1] * 2.0 * abs(c[x[0]] - x[2]), c[x[0]] + x[1] * 2.0 * abs(c[x[0]] - x[2]),
             max(x[5], 24), "opuesto") if isinstance(x[-1], str) else
            (x[0], x[1], x[2], c[x[0]] + x[1] * 2.0 * abs(c[x[0]] - x[2]), max(x[4], 24), None, None)
            for x in e if abs(c[x[0]] - x[2]) > 0]


def aplicar(M, e, modo):
    """Cualquier modo → (entradas, velas donde se simula)."""
    if modo.startswith("DÍA"):
        if "LTF" in modo and M.get("LTF") is None:        # sin velas menores (ej. Tortugas diario): no aplica
            return [], M
        ee = confirmar_dia(M, M.get("LTF"), e, modo)
        Mc = M["LTF"] if "LTF" in modo else M
        return (rr_min(Mc, ee) if TP_FIJO and "2R" not in modo else ee), Mc
    if modo.startswith("LTF"):
        ee = confirmar_ltf(M, M["LTF"], e, modo)
        return (rr_min(M["LTF"], ee) if TP_FIJO and "2R" not in modo else ee), M["LTF"]
    if not modo.startswith("sin confirmación"):
        e = confirmar(M, e, modo)
    if "2R" in modo:
        e = a2r(M, e)
    elif TP_FIJO:
        e = rr_min(M, e)
    return e, M


def rr_min(M, e):
    c = M["c"]
    return [x for x in e if abs(x[3] - c[x[0]]) >= RR_MIN * abs(c[x[0]] - x[2]) > 0]


def correr_conf(M, e, modo, fc=e15.correr):
    ee, Mc = aplicar(M, e, modo)
    return fc(Mc, ee)


def menor(df_l, MH, sp):
    """La temporalidad menor preparada para simular: mismo spread y el ATR de la temporalidad de la SEÑAL (los costes
    de deslizamiento no se achican por mirar velas más chicas)."""
    ML = e15.preparar(df_l if "volume" in df_l else df_l.assign(volume=1.0), sp)
    aH = pd.Series(MH["atr"], index=MH["t"]).reindex(df_l.index, method="ffill").bfill().to_numpy()
    ML["atr"] = aH
    return ML


def examen(nombre, datos, grid, base, fsen, fcorrer, corte, piezas, modo, minimo=30):
    viejo = lambda o: [x for x in o if pd.Timestamp(x[1]) < corte]
    nuevo = lambda o: [x for x in o if pd.Timestamp(x[1]) >= corte]
    if SOLO_AÑO:                                       # solo 2026, de enero a ayer, todo junto, sin examen ciego
        minimo = min(minimo, 15)
        viejo = lambda o: [x for x in o if INI_AÑO <= pd.Timestamp(x[1]) < FIN_AÑO]
        nuevo = lambda o: []
    res = {}
    for v in grid:
        res[v] = []
        for m, M in datos.items():
            e, Mc = aplicar(M, fsen(M, *v), modo)
            res[v] += [(m,) + x for x in fcorrer(Mc, e)]
    tabla = [(np.mean([x[2] for x in viejo(o)]) if len(viejo(o)) >= minimo else np.nan, len(viejo(o)), v) for v, o in res.items()]
    exps = np.array([x[0] for x in tabla])
    gana = np.nanmean(exps > 0) * 100 if np.isfinite(exps).any() else 0.0
    print(f"\n▶ {nombre} · {modo.upper()}")
    if base is not None:
        print(f"   📘 {'2026 (enero-ayer)' if SOLO_AÑO else 'viejo'} · regla tal cual: {e15.linea(viejo(res[base]))}")
    print(f"   🏔️ {len(grid)} hermanas: {np.isfinite(exps).sum()} con ≥{minimo} operaciones · ganan {gana:.0f}% · "
          f"mediana {np.nanmedian(exps):+.3f}R")
    tabla.sort(key=lambda x: -np.nan_to_num(x[0], nan=-9))
    for e, nn, v in tabla[:3]:
        print(f"      {str(v):<90} n={nn:<5} {e:+.3f}R")
    if SOLO_AÑO:                                       # sin examen ciego: veredicto y detalle por mercado
        print(f"   {'✅ PASA' if gana >= 60 else '❌ NO PASA'} (≥ 60 % de hermanas deben ganar en 2026)")
        for et, v in ((("regla tal cual", base),) if base is not None else ()) + ((f"mejor hermana {tabla[0][2]}",
                                                                                   tabla[0][2]),):
            if len(datos) > 1:
                print(f"   · {et}:")
                for m in datos:
                    print(f"         {m:<10} {e15.linea([x for x in viejo(res[v]) if x[0] == m])}")
        return gana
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
            sp = usu.get(m, (None, 0.0))[1] or float(df.close.median()) * 0.0004
            out[m] = preparar(df, sp)
            if LTF:
                d5 = bd.velas_ccxt(merc[m][2], "5m", desde=df.index[0])
                if d5 is None or len(d5) < 60000:
                    out.pop(m)
                    continue
                out[m]["LTF"] = menor(d5, out[m], sp)
                print(f"  {m}: 15m {len(df)} · 5m {len(d5)} velas", flush=True)
    fx = None if LTF else datos_fx.fx_15m("EUR/USD", log=lambda t: None)   # sin 5m largo de EUR/USD
    if fx is not None:
        out["EUR/USD"] = preparar(fx, usu.get("EUR/USD", (None, 0.00012))[1] or 0.00012)
    print("  mercados: " + ", ".join(out), flush=True)
    return out


def main():
    global TP_FIJO
    modos = MODOS
    print(f"━━━━━━━━ ✅ {ESTUDIO.upper()} CON CONFIRMACIÓN ━━━━━━━━", flush=True)
    if ESTUDIO == "crt_amd":
        import estudio_crt_amd as ca
        datos = datos_15m(ca.preparar)
        for modo in MODOS_CRT:                              # el estudio original lo junta todo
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
                    viejo = [x for x in correr_conf(M, mod.senales(M, *bases_extra[0]), modo)]
                    vv = [("x",) + x for x in viejo]
                    print(f"   (opción B · trampa tal cual, todo el periodo: {e15.linea(vv)})")
    elif ESTUDIO == "profe":
        import estudio_crt_profe as cp
        datos = datos_15m(cp.preparar)
        for modo in MODOS_CRT:
            examen("CRT DEL PROFESOR (todos los mercados juntos)", datos, cp.GRID, cp.BASE, cp.senales, e15.correr,
                   cp.CORTE, [], modo)
    elif ESTUDIO == "dol":                                  # CRT con BIAS + DOL (pedido 12-dic-2026)
        import estudio_crt_dol as cd
        TP_FIJO = True
        datos = datos_15m(cd.preparar)
        for modo in MODOS_CRT:
            examen("CRT BIAS + DOL (todos los mercados juntos)", datos, cd.GRID, cd.BASE, cd.senales, e15.correr,
                   cd.CORTE, [], modo)
    elif ESTUDIO == "rango":                                # CRT con el procedimiento del usuario (12-dic-2026)
        import estudio_crt_rango as cr
        TP_FIJO = True
        datos = datos_15m(cr.preparar)
        modos_r = ("sin confirmación", "fuerte ≤4", "MSS ≤8", "LTF fuerte ≤4", "LTF MSS ≤8", "DÍA fuerte", "DÍA MSS",
                   "DÍA LTF fuerte", "DÍA LTF MSS", "LTF MSS ≤8 2R", "DÍA LTF MSS 2R")
        for modo in modos_r:
            examen("CRT RANGO (4H·12H·1D·2D) → BIAS → ENTRADA → CONFIRMACIÓN (todos)", datos, cr.GRID, cr.BASE,
                   cr.senales, e15.correr, cr.CORTE, [], modo)
        for rg in cr.RANGOS:                               # y cada temporalidad del rango por separado
            g = [v for v in cr.GRID if v[0] == rg]
            for modo in modos_r:
                examen(f"CRT RANGO {rg}", datos, g, (rg,) + cr.BASE[1:], cr.senales, e15.correr, cr.CORTE, [], modo)
    elif ESTUDIO == "rango_fx":                             # el CRT rango en FOREX (pedido: "también en forex")
        import datos_fx
        import estudio_crt_rango as cr
        TP_FIJO = True
        datos = {}
        for par in datos_fx.PARES:
            lg = []
            if os.environ.get("FX_DUKAS") == "1":       # los 7 pares con velas reales de Dukascopy
                d15, d5 = datos_fx.fx_dukas(par, pd.Timestamp("2025-09-01", tz="UTC"), log=lg.append)
                print("\n".join(lg), flush=True)
                if d15 is None:
                    continue
                sp = float(d15.close.median()) * 0.0001
                M = cr.preparar(d15, sp)
                if LTF:
                    M["LTF"] = menor(d5, M, sp)
                datos[par] = M
                continue
            d15 = datos_fx.fx_15m(par, log=lg.append)
            print("\n".join(lg[-1:]), flush=True)
            if d15 is None:
                continue
            sp = float(d15.close.median()) * 0.0001
            M = cr.preparar(d15.assign(volume=1.0) if "volume" not in d15 else d15, sp)
            fuente = lg[-1].split("✅ ")[1].split(" · ")[0].split() if lg and "✅" in lg[-1] else None
            if LTF and fuente:
                try:
                    d5 = datos_fx._bajar(fuente[0], fuente[1], "5m", d15.index[0])
                    if d5 is not None and len(d5) > 60000:
                        M["LTF"] = menor(d5, M, sp)
                        print(f"  {par}: 5m {len(d5)} velas ({fuente[0]})", flush=True)
                except Exception as ex5:  # noqa: BLE001
                    print(f"  {par}: sin 5m ({type(ex5).__name__})", flush=True)
            datos[par] = M
        print("  pares: " + ", ".join(f"{k}{'' if 'LTF' in v else ' (sin 5m)'}" for k, v in datos.items()), flush=True)
        ganadora = ("2D", "barrido + tendencia", "regreso al rango", "opuesto (DOL)", "tras el barrido")
        modos_r = ("sin confirmación", "MSS ≤8", "DÍA MSS", "DÍA MSS 2R", "LTF MSS ≤8", "LTF MSS ≤8 2R", "DÍA LTF MSS",
                   "DÍA LTF MSS 2R")
        for rg in [r for r in cr.RANGOS if r in os.environ.get("RANGOS", ",".join(cr.RANGOS)).split(",")]:
            g = [v for v in cr.GRID if v[0] == rg]
            for modo in modos_r:
                examen(f"FOREX · CRT RANGO {rg} (regla = la ganadora en Oro/BTC/ETH, fijada ANTES de mirar)",
                       {k: v for k, v in datos.items() if "LTF" in v or "LTF" not in modo}, g,
                       (rg,) + ganadora[1:], cr.senales, e15.correr, cr.CORTE, [], modo)
    elif ESTUDIO == "crt_v2":                               # cambios del usuario: SL con respeto + estructura 4H/1H
        import datos_fx
        import estudio_crt_v2 as v2
        TP_FIJO = True
        grupos = {"ORO / CRIPTO": datos_15m(v2.preparar), "FOREX": {}}
        for par in datos_fx.PARES:
            lg = []
            d15, d5 = datos_fx.fx_dukas(par, pd.Timestamp("2025-09-01", tz="UTC"), log=lg.append)
            print("\n".join(lg), flush=True)
            if d15 is None:
                continue
            spr = float(d15.close.median()) * 0.0001
            M = v2.preparar(d15, spr)
            if LTF:
                M["LTF"] = menor(d5, M, spr)
            grupos["FOREX"][par] = M
        for gn, datos in grupos.items():
            if not datos:
                continue
            for modo in ("sin confirmación", "DÍA MSS 2R", "LTF MSS ≤8 2R", "DÍA LTF MSS 2R", "DÍA LTF MSS"):
                dd = {k: v for k, v in datos.items() if "LTF" in v or "LTF" not in modo}
                examen(f"{gn} · CRT v2 (SL con respeto + estructura 4H/1H)", dd, v2.GRID, v2.BASE, v2.senales,
                       e15.correr, v2.CORTE, [], modo)
                for et, regla in (("LO QUE CORRE HOY (C2)", v2.ACTUAL),
                                  ("solo SL con respeto", ("2D", "tendencia diaria", "opuesto (DOL)", "último alto 10")),
                                  ("solo estructura 4H + 1H", ("2D", "estructura 4H + 1H en zona", "opuesto (DOL)",
                                                               "tras el barrido"))):
                    tot = []
                    for m, M in dd.items():
                        e, Mc = aplicar(M, v2.senales(M, *regla), modo)
                        tot += [(m,) + x for x in e15.correr(Mc, e) if INI_AÑO <= pd.Timestamp(x[0]) < FIN_AÑO]
                    print(f"   ⚖️ {et}: {e15.linea(tot)}")
    elif ESTUDIO == "timing":                               # CRT "timing" del video de StreetPips (12-dic-2026)
        import datos_fx
        import estudio_crt_timing as tm
        grupos = {"ORO / CRIPTO": {}, "FOREX": {}}
        import estudio_crt_v2 as v2
        for m, M in datos_15m(v2.preparar).items():
            if "LTF" in M:
                grupos["ORO / CRIPTO"][m] = tm.preparar5(M.pop("LTF"), M)
        for par in datos_fx.PARES:
            lg = []
            d15, d5 = datos_fx.fx_dukas(par, pd.Timestamp("2025-09-01", tz="UTC"), log=lg.append)
            print("\n".join(lg), flush=True)
            if d15 is None:
                continue
            spr = float(d15.close.median()) * 0.0001
            M15 = v2.preparar(d15, spr)
            grupos["FOREX"][par] = tm.preparar5(menor(d5, M15, spr), M15)
        for gn, datos in grupos.items():
            if not datos:
                continue
            for vela in ("H1", "H4"):
                g = [v for v in tm.GRID if v[0] == vela]
                examen(f"{gn} · CRT TIMING (bias diario → apertura en contra → confirmación) · {vela}", datos, g,
                       (vela,) + tm.BASE[1:], tm.senales, tm.correr, tm.CORTE, [], "sin confirmación")
            examen(f"{gn} · CRT TIMING · todas juntas", datos, tm.GRID, tm.BASE, tm.senales, tm.correr, tm.CORTE, [],
                   "sin confirmación")
            for et, regla in (("VIDEO TAL CUAL", tm.BASE), ("MÁS SEÑALES (color de ayer, todo el día, 1:2)", tm.MAS),
                              ("UNIDO: CRT 2D de la jefa + timing del video (todo el día, 1:2)", tm.UNIDO),
                              ("CON LA TENDENCIA (EMA 200 1H y 4H manda la dirección, timing del video)", tm.TENDENCIA),
                              ("VIDEO + solo a favor de la EMA 200 de 1H y 4H", tm.BASE + (True,)),
                              ("MÁS SEÑALES + solo a favor de la EMA 200 de 1H y 4H", tm.MAS + (True,)),
                              ("UNIDO + solo a favor de la EMA 200 de 1H y 4H", tm.UNIDO + (True,))):
                print(f"   📅 {et} · operaciones por día:")
                for m, M in datos.items():
                    o = [x for x in tm.correr(M, tm.senales(M, *regla)) if INI_AÑO <= pd.Timestamp(x[0]) < FIN_AÑO]
                    print(f"         {m:<10} {tm.por_dia(o, M):.2f}/día · {e15.linea([(m,) + x for x in o])}")
    elif ESTUDIO == "streetpips":                           # CRT estilo StreetPips (killzones, vela 2 cierra dentro, FVG)
        import datos_fx
        import estudio_crt_sp as sp_
        TP_FIJO = True
        grupos = {"ORO / CRIPTO": datos_15m(sp_.preparar), "FOREX (7 pares)": {}}
        for par in datos_fx.PARES:
            lg = []
            d15, d5 = datos_fx.fx_dukas(par, pd.Timestamp("2025-09-01", tz="UTC"), log=lg.append)
            print("\n".join(lg), flush=True)
            if d15 is None:
                continue
            spr = float(d15.close.median()) * 0.0001
            M = sp_.preparar(d15, spr)
            if LTF:
                M["LTF"] = menor(d5, M, spr)
            grupos["FOREX (7 pares)"][par] = M
        modos_r = ("sin confirmación", "MSS ≤8", "DÍA MSS 2R", "LTF MSS ≤8", "LTF MSS ≤8 2R", "DÍA LTF MSS",
                   "DÍA LTF MSS 2R")
        for gn, datos in grupos.items():
            if not datos:
                continue
            for rg in sp_.RANGOS:
                g = [v for v in sp_.GRID if v[0] == rg]
                base = (rg,) + sp_.BASE[1:] if rg != "Asia" else (rg, "15m cierra dentro") + sp_.BASE[2:]
                for modo in modos_r:
                    examen(f"{gn} · CRT STREETPIPS · rango {rg}", {k: v for k, v in datos.items()
                                                                  if "LTF" in v or "LTF" not in modo},
                           g, base, sp_.senales, e15.correr, sp_.CORTE, [], modo)
    elif ESTUDIO == "zonas":
        import estudio_zonas as ez
        datos = datos_15m(ez.preparar)
        zz = {}

        def fsen(M, *v):
            k = (id(M), v[2])
            if k not in zz:
                zz[k] = ez.zonas(M, v[2])
            return ez.senales(M, zz[k], *v[:2], *v[3:])
        for modo in MODOS_CRT:
            examen("ZONAS 4H + LIQUIDEZ (todos los mercados juntos)", datos, ez.GRID, ez.BASE, fsen, e15.correr,
                   ez.CORTE, [], modo)
    elif ESTUDIO == "familias15":                          # las 8 familias clásicas de 15m (ORB, Asia, PDH/PDL, VWAP...)
        datos = datos_15m(e15.preparar)
        ses = {id(M): e15.sesgo_horas(M) for M in datos.values()}
        for fam, (fn, grid) in e15.FAMILIAS.items():
            fsen = (lambda M, *v, fn=fn: fn(M, *v, ses[id(M)])) if fam.startswith("8") else fn
            for modo in modos:
                examen(f"{fam} (todos los mercados juntos)", datos, grid, None, fsen, e15.correr, e15.CORTE, [], modo)
    elif ESTUDIO == "validadas":
        import estudio_f4 as f4
        CARGA_F4.update(f4.cargar())
        validadas_ltf() if LTF else validadas()
    elif ESTUDIO == "escaner":
        escaner()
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


# ─────────── las reglas que YA usa el bot (pedido: "¿las demás estrategias?"): misma regla, con y sin confirmación
def tramos_linea(etq, o, tramos):
    print(f"   {etq}")
    for nom, a, b in tramos:
        sel = [x for x in o if (a is None or x[1] >= a) and (b is None or x[1] < b)]
        print(f"      {nom:<26} {e15.linea(sel)}")


def validadas():
    import ballena_torneo as bt
    import estudio_retroceso as er
    import estudio_oro2 as o2
    modos = MODOS
    T3 = [("PASADO LEJANO 2021-abr24", er.LEJOS, er.INICIO_VIEJO), ("VIEJO may24-abr26", er.INICIO_VIEJO, er.CORTE),
          ("CIEGO abr26-hoy", er.CORTE, None)]
    if SOLO_AÑO:
        T3 = T_AÑO

    def ent_cansancio(M, fam, p, tn, rg):
        D = np.nan_to_num(er.señal(M, fam, p)).astype(int)
        T, c, a = M["T_" + tn], M["c"], M["atr"]
        return [(i, int(D[i]), c[i] - D[i] * rg[0] * a[i], c[i] + D[i] * rg[0] * rg[1] * a[i], 96, None, None)
                for i in np.nonzero((D != 0) & (D == T))[0]]

    # 🥇 O1 / O2 / O3 · Oro cansancio (15m, historia larga)
    df = o2.oro_largo(pd.Timestamp("2020-10-01", tz="UTC"), log=lambda t: None)
    if df is not None and len(df) > 50000:
        M = er.preparar(df, 0.3)
        print(f"\n━━━━━━━━ 🥇 ORO CANSANCIO (O1 · O2 · O3) · {len(df)} velas desde {df.index[0]:%Y-%m-%d} ━━━━━━━━", flush=True)
        for et, (fam, p) in (("O1 RSI2<5", ("RSI", (2, 5))), ("O2 Williams %R", ("Williams %R(10)", 10)),
                             ("O3 Bollinger", ("Fuera de la Bollinger", None))):
            e = ent_cansancio(M, fam, p, "triple", (2.0, 3.0))
            for modo in modos:
                tramos_linea(f"{et} · {modo.upper()}", [("Oro",) + x for x in correr_conf(M, e, modo)], T3)
    # 💱 X1 · Forex IBS diario (velas diarias de Yahoo, pares vistos + nuevos)
    import estudio_forex2 as f2
    pares = {}
    for m, t in {**f2.VISTOS, **f2.NUEVOS}.items():
        d = f2.diario(t)
        if d is not None:
            pares[m] = er.preparar(d, 0.00025 * float(d.close.iloc[-1]))
    print(f"\n━━━━━━━━ 💱 X1 FOREX IBS DIARIO · {len(pares)} pares ━━━━━━━━", flush=True)
    TF = [(n, pd.Timestamp(a, tz="UTC"), pd.Timestamp(b, tz="UTC")) for n, a, b in f2.PERIODOS]
    if SOLO_AÑO:
        TF = T_AÑO
    for modo in modos:
        o = []
        for m, M in pares.items():
            e = ent_cansancio(M, "IBS", 0.1, "triple", (2.0, 3.0))
            o += [(m,) + x for x in correr_conf(M, e, modo)]
        o.sort(key=lambda x: x[1])
        tramos_linea(f"X1 · {modo.upper()}", o, TF)
    # 🧭 F1…F6 · todos los fractales del torneo (F1-F3 en 1H, F4-F6 en 15m)
    import estudio_f4 as f4
    T2 = [("antes de abr-26", None, f4.LAB), ("abr26-sep26", f4.LAB, f4.CIEGO), ("CIEGO sep26-hoy", f4.CIEGO, None)]
    if SOLO_AÑO:
        T2 = T_AÑO
    for et, R in bt.REGLAS.items():
        if R["tipo"] != "fractal":
            continue
        res = {m: [] for m in modos}
        for n, (m15, h1, sp) in CARGA_F4.items():
            db = m15 if R["esc"] == "A" else h1
            try:
                T = bt.tabla(db, h1, R["esc"], None).dropna(subset=["p_ix", "z_atr"])
                T = T[T.index >= db.index[0] + pd.Timedelta(days=120)]
                pos, d, sl, tp, _ = bt.senales_fractal(T, R["v"])
            except Exception as ex:  # noqa: BLE001
                print(f"  ! {et} {n}: {ex}", flush=True)
                continue
            M = e15.preparar(db.assign(volume=1.0) if "volume" not in db else db, sp)
            ii = db.index.get_indexer(T.index)
            e = [(int(ii[k]), int(d[k]), float(sl[k]), float(tp[k]), 96, None, None) for k in pos
                 if np.isfinite(sl[k]) and np.isfinite(tp[k])]
            for modo in modos:
                res[modo] += [(n,) + x for x in correr_conf(M, e, modo)]
        print(f"\n━━━━━━━━ 🧭 {et} · {R['nom']} ━━━━━━━━", flush=True)
        for modo in modos:
            tramos_linea(f"{et} · {modo.upper()}", sorted(res[modo], key=lambda x: x[1]), T2)
    # 📈 A1 · Oro 1H ADX (la regla del bot YA espera una vela a favor: aquí se compara con más confirmación)
    oro = CARGA_F4.get("Oro (XAU)")
    if oro is not None:
        h1, sp = oro[1], oro[2]
        M = e15.preparar(h1.assign(volume=1.0), sp)
        c_ = h1.close
        e = []
        for i in range(400, len(h1)):
            s_ = bt.senal_adx(h1.iloc[max(0, i - 2999):i + 1], h1.iloc[:i + 1], bt.REGLAS["A1"]["v"])
            if s_:
                e.append((i, int(s_[0]), float(s_[1]), float(s_[2]), 96, None, None))
        print(f"\n━━━━━━━━ 📈 A1 ORO 1H ADX · {len(e)} señales ━━━━━━━━", flush=True)
        for modo in modos:
            tramos_linea(f"A1 · {'TAL CUAL (ya confirma con 1 vela)' if modo == 'sin confirmación' else modo.upper() + ' (una vela más)'}",
                         [("Oro",) + x for x in correr_conf(M, e, modo)], T3)
    # ⚡ D5 / D15 · Delorrio 3er toque (a favor de la tendencia triple, TP 2R)
    import ballena_dorada as bd
    import delorrio as dl
    for tf, desde in (("5m", pd.Timestamp("2023-06-01", tz="UTC")), ("15m", pd.Timestamp("2021-01-01", tz="UTC"))):
        res = {m: [] for m in modos}
        for m, sym in (("Bitcoin", "BTC/USDT"), ("Ethereum", "ETH/USDT"), ("Solana", "SOL/USDT"), ("Oro", "PAXG/USDT")):
            try:
                df = bd.velas_ccxt(sym, tf, desde=desde)
            except Exception:  # noqa: BLE001
                df = None
            if df is None or len(df) < 50000:
                continue
            sp = 0.3 if m == "Oro" else 0.0004 * float(df.close.iloc[-1])
            M = er.preparar(df, sp)
            e = [(i, d, sl, tp, 96, None, None) for i, d, sl, tp in dl.senales(df.open, df.high, df.low, df.close, 2.0)
                 if M["T_triple"][i] == d]
            for modo in modos:
                res[modo] += [(m,) + x for x in correr_conf(M, e, modo)]
        print(f"\n━━━━━━━━ ⚡ DELORRIO {tf} (D{tf[:-1]}) ━━━━━━━━", flush=True)
        for modo in modos:
            tramos_linea(f"D{tf[:-1]} · {modo.upper()}", sorted(res[modo], key=lambda x: x[1]), T3)


def escaner():
    """🐋 E1…E4: el escáner medido vela a vela como el bot (igual que estudio_torneo), con y sin confirmación."""
    from concurrent.futures import ProcessPoolExecutor

    import ballena_torneo as bt
    import estudio_aviso as ea
    import estudio_torneo as et
    modos = MODOS
    datos = et.cargar()
    with ProcessPoolExecutor() as px:
        for nombre, tf, F in px.map(et._medir, [(k[0], k[1], v["df"]) for k, v in datos.items()]):
            datos[(nombre, tf)]["F"] = F
            print(f"  medido {nombre} {tf}: {len(F)} velas", flush=True)
    cap = {}
    plan0, epi0 = ea.plan, ea.episodios

    def plan_(F, ld, tpm, slm):
        cap["plan"] = plan0(F, ld, tpm, slm)
        return cap["plan"]

    def epi_(*a, **k):
        cap["ent"] = epi0(*a, **k)
        return cap["ent"]
    ea.plan, ea.episodios = plan_, epi_
    T = [("antes jul-26", None, pd.Timestamp("2026-07-01", tz="UTC")), ("CIEGO jul26-hoy", pd.Timestamp("2026-07-01", tz="UTC"), None)]
    if SOLO_AÑO:
        T = T_AÑO
    for k_, R in bt.REGLAS.items():
        if R["tipo"] != "escaner":
            continue
        res = {m: [] for m in modos}
        for (nombre, tf), D in datos.items():
            if tf != R["tf"] or D.get("F") is None or D["F"].empty:
                continue
            try:
                ea.operaciones(D["F"], D["df"], D["sp"], R["v"])
            except Exception as ex:  # noqa: BLE001
                print(f"  ! {k_} {nombre}: {ex}", flush=True)
                continue
            d, sl, tp = cap["plan"]
            ii = D["F"].i.to_numpy()
            e = [(int(ii[k]), int(d[k]), float(sl[k]), float(tp[k]), 96, None, None) for k in cap["ent"]
                 if np.isfinite(sl[k]) and np.isfinite(tp[k]) and d[k] != 0]
            M = e15.preparar(D["df"].assign(volume=1.0), D["sp"])
            for modo in modos:
                res[modo] += [(nombre,) + x for x in correr_conf(M, e, modo)]
        print(f"\n━━━━━━━━ 🐋 {k_} · {R['nom']} ━━━━━━━━", flush=True)
        for modo in modos:
            tramos_linea(f"{k_} · {modo.upper()}", sorted(res[modo], key=lambda x: x[1]), T)
    ea.plan, ea.episodios = plan0, epi0

def validadas_ltf():
    """Las reglas del bot con la confirmación en la temporalidad MENOR: O1-O3 y F4-F6 (señal 15m → 5m) · F1-F3 y A1
    (señal 1H → 15m)."""
    import ballena_analista as ba
    import ballena_dorada as bd
    import ballena_torneo as bt
    import estudio_f4 as f4
    import estudio_retroceso as er
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    T3 = [("VIEJO may24-abr26", er.INICIO_VIEJO, er.CORTE), ("CIEGO abr26-hoy", er.CORTE, None)]
    T2 = [("antes de abr-26", None, f4.LAB), ("abr26-sep26", f4.LAB, f4.CIEGO), ("CIEGO sep26-hoy", f4.CIEGO, None)]
    if SOLO_AÑO:
        T3 = T2 = T_AÑO

    def correr_modo(M, e, modo, fc=e15.correr):
        return correr_conf(M, e, modo, fc)

    cinco = {}
    for n, (m15, h1, sp) in CARGA_F4.items():
        try:
            d5 = bd.velas_ccxt(merc[n][2], "5m", desde=m15.index[0])
        except Exception:  # noqa: BLE001
            d5 = None
        if d5 is not None and len(d5) > 60000:
            cinco[n] = d5[["open", "high", "low", "close"]].astype(float)
            print(f"  {n}: 5m {len(d5)} velas", flush=True)
    # 🥇 O1-O3 · Oro 15m → 5m
    if "Oro (XAU)" in CARGA_F4 and "Oro (XAU)" in cinco:
        m15, _, sp = CARGA_F4["Oro (XAU)"]
        M = er.preparar(m15.assign(volume=1.0), 0.3)
        M["LTF"] = menor(cinco["Oro (XAU)"], M, 0.3)
        print("\n━━━━━━━━ 🥇 ORO CANSANCIO · confirmación en 5m ━━━━━━━━", flush=True)
        for et, (fam, p) in (("O1 RSI2<5", ("RSI", (2, 5))), ("O2 Williams %R", ("Williams %R(10)", 10)),
                             ("O3 Bollinger", ("Fuera de la Bollinger", None))):
            D = np.nan_to_num(er.señal(M, fam, p)).astype(int)
            c, a = M["c"], M["atr"]
            e = [(i, int(D[i]), c[i] - D[i] * 2.0 * a[i], c[i] + D[i] * 6.0 * a[i], 96, None, None)
                 for i in np.nonzero((D != 0) & (D == M["T_triple"]))[0]]
            for modo in MODOS:
                tramos_linea(f"{et} · {modo.upper()}", [("Oro",) + x for x in correr_modo(M, e, modo)], T3)
    # 🧭 F1-F6 (F1-F3 señal 1H → 15m · F4-F6 señal 15m → 5m) y 📈 A1 (1H → 15m)
    for et, R in bt.REGLAS.items():
        if R["tipo"] != "fractal":
            continue
        res = {m: [] for m in MODOS}
        for n, (m15, h1, sp) in CARGA_F4.items():
            db, low = (m15, cinco.get(n)) if R["esc"] == "A" else (h1, m15)
            if low is None:
                continue
            try:
                T = bt.tabla(db, h1, R["esc"], None).dropna(subset=["p_ix", "z_atr"])
                T = T[T.index >= db.index[0] + pd.Timedelta(days=120)]
                pos, d, sl, tp, _ = bt.senales_fractal(T, R["v"])
            except Exception as ex:  # noqa: BLE001
                print(f"  ! {et} {n}: {ex}", flush=True)
                continue
            M = e15.preparar(db.assign(volume=1.0), sp)
            M["LTF"] = menor(low, M, sp)
            ii = db.index.get_indexer(T.index)
            e = [(int(ii[k]), int(d[k]), float(sl[k]), float(tp[k]), 96, None, None) for k in pos
                 if np.isfinite(sl[k]) and np.isfinite(tp[k])]
            for modo in MODOS:
                res[modo] += [(n,) + x for x in correr_modo(M, e, modo)]
        print(f"\n━━━━━━━━ 🧭 {et} · confirmación en {'5m' if R['esc'] == 'A' else '15m'} ━━━━━━━━", flush=True)
        for modo in MODOS:
            tramos_linea(f"{et} · {modo.upper()}", sorted(res[modo], key=lambda x: x[1]), T2)
    oro = CARGA_F4.get("Oro (XAU)")
    if oro is not None:
        m15, h1, sp = oro
        M = e15.preparar(h1.assign(volume=1.0), sp)
        M["LTF"] = menor(m15, M, sp)
        e = []
        for i in range(400, len(h1)):
            s_ = bt.senal_adx(h1.iloc[max(0, i - 2999):i + 1], h1.iloc[:i + 1], bt.REGLAS["A1"]["v"])
            if s_:
                e.append((i, int(s_[0]), float(s_[1]), float(s_[2]), 96, None, None))
        print("\n━━━━━━━━ 📈 A1 ORO 1H ADX · confirmación en 15m ━━━━━━━━", flush=True)
        for modo in MODOS:
            tramos_linea(f"A1 · {modo.upper()}", [("Oro",) + x for x in correr_modo(M, e, modo)], T3)


CARGA_F4 = {}


if __name__ == "__main__":
    main()
