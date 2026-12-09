# -*- coding: utf-8 -*-
"""
CRT parte 2 (video "CRT no te funciona por estos 3 errores", STREETPIPS), con PRECIOS REALES. No envia nada.
  1) DIRECCION en orden ASCENDENTE H12 -> Diario -> 2 Dias: te quedas con el PRIMER rango activo; si no hay, no operas.
  2) MODELO DE CONTINUACION: la vela diaria cierra con CUERPO mas alla del extremo de la anterior (a favor de la
     direccion) -> al dia siguiente esperas que el precio abra/manipule por DEBAJO del minimo de las velas de 4H de ese
     dia (compra; al reves en venta) y cierre de vuelta -> entras. Stop en la manipulacion, meta 1:2.
  3) MODELO DE REVERSION (el de antes) con la cadena H12 -> D -> 2D.
  4) GESTION POR TIEMPO: si a la siguiente apertura de vela de 1H la operacion va en ganancia, stop a break even.
Tramos: hasta 2025 | 2026-1 | 2026-2 (spread descontado). Al final: la DIRECCION CRT de HOY para cada mercado.
"""
import numpy as np
import pandas as pd

import ballena_analista as ba
import ballena_dorada as bd
import estudio_crt as ecrt
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

H = 24


def cadena(h1):
    """Para cada vela de 1H: direccion, objetivo y fuente (primer rango activo H12 -> D -> 2D)."""
    niveles = [("H12", ecrt.rango(ecrt.velas(h1, 12, 5))), ("Diario", ecrt.rango(ecrt.velas(h1, 24, 17))),
               ("2 Días", ecrt.rango(ecrt.velas(h1, 48, 17)))]
    idx = h1.index
    d = np.zeros(len(idx), int)
    obj = np.full(len(idx), np.nan)
    fuente = np.array([""] * len(idx), dtype=object)
    for nom, r in reversed(niveles):                    # el de mas abajo sobrescribe: gana el primero ascendente
        p = r.index.searchsorted(idx, side="right") - 1
        ok = p >= 2
        rd = np.where(ok, r.d.to_numpy()[np.clip(p, 0, None)], 0)
        ro = np.where(ok, r.obj.to_numpy()[np.clip(p, 0, None)], np.nan)
        m = rd != 0
        d[m], obj[m], fuente[m] = rd[m], ro[m], nom
    return d, obj, fuente


def salir(o, h, l, c, i, d, e, stop, meta, be):
    riesgo = (e - stop) * d
    for k in range(i + 1, min(i + H + 1, len(c))):
        if (l[k] <= stop) if d > 0 else (h[k] >= stop):
            return (stop - e) * d / riesgo
        if (h[k] >= meta) if d > 0 else (l[k] <= meta):
            return (meta - e) * d / riesgo
        if be and k == i + 1 and (c[k] - e) * d > 0:
            stop = e
    k = min(i + H, len(c) - 1)
    return d * (c[k] - e) / riesgo


def operaciones(h1, sp):
    o, h, l, c = (h1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    a = bd.atr(h1).to_numpy()
    idx = h1.index
    dirc, obj, fuente = cadena(h1)
    dia = ecrt.velas(h1, 24, 17)
    h4 = ecrt.velas(h1, 4, 17)
    pd_ = dia.index.searchsorted(idx, side="right") - 1
    out, usada_rev, usada_con = [], set(), set()
    for i in range(60, len(c) - H - 1):
        if not a[i] > 0 or pd_[i] < 2:
            continue
        # --- REVERSION con la cadena ascendente
        d = int(dirc[i])
        if d and (fuente[i], pd_[i]) not in usada_rev:
            manip = (l[i] < l[i - 1] and c[i] > l[i - 1]) if d > 0 else (h[i] > h[i - 1] and c[i] < h[i - 1])
            if manip and (obj[i] - c[i]) * d > 0:
                usada_rev.add((fuente[i], pd_[i]))
                e = c[i]
                stop = e - d * max(((e - (l[i] - 0.1 * a[i])) if d > 0 else ((h[i] + 0.1 * a[i]) - e)), 0.2 * a[i])
                riesgo = (e - stop) * d
                for be in (False, True):
                    r = salir(o, h, l, c, i, d, e, stop, e + 2 * d * riesgo, be)
                    out.append((idx[i], "reversión", fuente[i], be, r - sp / riesgo))
        # --- CONTINUACION: vela diaria anterior cerro con cuerpo mas alla del extremo de la previa
        ay, pre = dia.iloc[pd_[i] - 1], dia.iloc[pd_[i] - 2]
        dc = 1 if ay.close > pre.high else (-1 if ay.close < pre.low else 0)
        if dc and pd_[i] not in usada_con:
            ini, fin = dia.index[pd_[i] - 1], dia.index[pd_[i]]
            velas4 = h4[(h4.index >= ini) & (h4.index < fin)]
            if len(velas4) >= 3:
                nivel = velas4.low.iloc[-1] if dc > 0 else velas4.high.iloc[-1]   # minimo de 4H mas cercano
                manip = (l[i] < nivel and c[i] > nivel) if dc > 0 else (h[i] > nivel and c[i] < nivel)
                if manip:
                    usada_con.add(pd_[i])
                    e = c[i]
                    stop = (l[i] - 0.1 * a[i]) if dc > 0 else (h[i] + 0.1 * a[i])
                    riesgo = max((e - stop) * dc, 0.2 * a[i])
                    stop = e - dc * riesgo
                    alineado = dirc[i] == dc
                    for be in (False, True):
                        r = salir(o, h, l, c, i, dc, e, stop, e + 2 * dc * riesgo, be)
                        out.append((idx[i], "continuación" + (" + dirección a favor" if alineado else ""), "D", be,
                                    r - sp / riesgo))
    return pd.DataFrame(out, columns=["t", "modelo", "fuente", "be", "r"])


def linea(T, etq):
    T = T.assign(tramo=np.where(T.t < ecrt.C1, 0, np.where(T.t < ecrt.C2, 1, 2)))
    partes, ok = [], True
    for k, n in enumerate(("hasta 2025", "2026-1", "2026-2")):
        y = T[T.tramo == k]
        partes.append(f"{n} {y.r.mean():+.2f}R ({100 * (y.r > 0).mean():.0f}% n{len(y)})" if len(y) else f"{n} —")
        ok &= len(y) > 0 and y.r.mean() > 0
    print(f"   {etq:<44} " + " | ".join(partes) + ("   ✅ PASA" if ok else ""))


def informe(T):
    for be in (False, True):
        g = " + BE por tiempo" if be else ""
        x = T[T.be == be]
        linea(x[x.modelo == "reversión"], f"reversión (H12→D→2D){g}")
        for f in ("H12", "Diario", "2 Días"):
            linea(x[(x.modelo == "reversión") & (x.fuente == f)], f"   rango en {f}{g}")
        linea(x[x.modelo.str.startswith("continuación")], f"continuación (todas){g}")
        linea(x[x.modelo == "continuación + dirección a favor"], f"continuación + dirección a favor{g}")


def hoy(h1):
    d, obj, fuente = cadena(h1)
    return (int(d[-1]), obj[-1], fuente[-1])


def main():
    todo = []
    for nombre, (yf_t, ex, _v, sp) in CANDIDATOS.items():
        h1 = et.datos(yf_t, ex, "1h")
        if h1 is None or len(h1) < 500:
            print(f"\n{nombre}: sin datos")
            continue
        T = operaciones(h1, sp)
        print(f"\n=== {nombre} · {len(T) // 2} operaciones", flush=True)
        if len(T):
            informe(T)
            todo.append(T)
    print("\n================ TODOS LOS MERCADOS JUNTOS ================")
    informe(pd.concat(todo))

    print("\n================ DIRECCIÓN CRT DE HOY (H12 → Diario → 2 Días, el primero que aparece) ================")
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    for nombre in ba.BRUJULA_MERCADOS:
        yf_t = merc[nombre][1]
        h1 = bd.velas_yf(yf_t, "1h", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=30))
        if h1 is None or len(h1) < 100:
            print(f"  {nombre:20s} sin datos")
            continue
        h1 = bd.solo_cerradas(h1, "1h")
        d, ob, f = hoy(h1)
        sem = ecrt.velas(h1, 24 * 7, 17)
        txt = (f"{'🟢 COMPRAS' if d > 0 else '🔴 VENTAS'} · rango en {f} · objetivo {bd.fmt(ob)}" if d
               else "⚪ sin rango en H12 / Diario / 2 Días → NO operar")
        print(f"  {nombre:20s} precio {bd.fmt(float(h1.close.iloc[-1])):>10s} · {txt}")


if __name__ == "__main__":
    main()
