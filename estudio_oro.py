# -*- coding: utf-8 -*-
"""
🥇 ESTUDIO A FONDO DEL ORO EN 15m, SIEMPRE A FAVOR DE LA TENDENCIA (pedido del usuario, 11-dic-2026: "hazlo").
El Oro es el mercado que mejor respeta la tendencia (F6 +0,27R y RSI2 +0,16R en datos nuevos). Aquí se prueban, SOLO en
el Oro y SOLO a favor de la tendencia (diaria / diaria + 4H), TODAS las familias examinadas hasta hoy:
  · las 7 de 15m · los 4 sistemas del usuario · CRT y Zonas del profesor · la cauchera · las 6 velas japonesas
    (riesgo original o amplio SL 2 ATR · TP 3R)
  · las 10 de tendencia: EMA, cruces, MACD, Supertrend, ADX, 1H, 1-2-3, Ichimoku, Heikin Ashi, día anterior
PROTOCOLO (el del usuario, aplicado al Oro):
  1. BLOQUE VIEJO (→ abr-2026): % de hermanas que ganan en cada familia. Pasan las de ≥ 60 %.
  2. ESTABILIDAD: la mejor hermana de cada familia que pasa debe ganar en al menos 3 de los 4 trozos del bloque viejo
     (2024-S2, 2025-S1, 2025-S2, 2026-T1): una regla buena no vive de un solo trimestre.
  3. EXAMEN CIEGO, una sola vez, de las que pasan 1 y 2 (Bonferroni por el número de finalistas).
  4. CARTERA: las finalistas juntas (una operación abierta por regla) en el examen: total, PF y drawdown.
Costes al doble. Gemela al azar. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15
import estudio_tendencia2 as t2
import estudio_todo_tendencia as tt

CORTE = tt.CORTE
TROZOS = [("2024-S2", "2024-01-01", "2025-01-01"), ("2025-S1", "2025-01-01", "2025-07-01"),
          ("2025-S2", "2025-07-01", "2026-01-01"), ("2026-T1", "2026-01-01", "2026-04-01")]


def todas(M):
    """{(familia, hermana): ops} solo con el Oro."""
    res = {}
    for fam, (gen, grid) in tt.familias().items():
        for v in grid:
            ent = gen(M, v)
            for tn, rg in itertools.product(tt.TENDS, tt.RIESGOS):
                res[(fam, (v, tn, rg))] = e15.correr(M, tt.filtrar(M, ent, tn, rg))
    for fam in t2.FAMS:
        for k, o in t2.ops_fam({"Oro": M}, fam).items():
            res[("tendencia · " + fam, k)] = [x[1:] for x in o]
    return res


def trozo(o, a, b):
    a, b = pd.Timestamp(a, tz="UTC"), pd.Timestamp(b, tz="UTC")
    return [x for x in o if a <= x[0] < b]


def lin(o):
    return e15.linea([("Oro",) + tuple(x) for x in o])


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    import estudio_velas as ev
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    df = bd.velas_ccxt(merc["Oro (XAU)"][2], "15m", desde=ahora - pd.Timedelta(days=950))
    print(f"  Oro: {len(df)} velas de 15m desde {df.index[0]:%Y-%m-%d}", flush=True)
    M = tt.preparar(df, usu.get("Oro (XAU)", (None, 0.3))[1] or 0.3)
    M["PAT"] = {p: ev.patron(M, p) for p in ev.PATRONES}
    t2.indicadores(M)
    res = todas(M)
    viejo = lambda o: [x for x in o if x[0] < CORTE]
    nuevo = lambda o: [x for x in o if x[0] >= CORTE]
    print(f"\n━━━━━━━━ 🥇 ORO 15m · A FAVOR DE LA TENDENCIA · {len(res)} hermanas en {len({k[0] for k in res})} familias ━━━━━━━━")
    fams = sorted({k[0] for k in res})
    filas = []
    for fam in fams:
        ks = [k for k in res if k[0] == fam]
        tab = [(np.mean([x[1] for x in viejo(res[k])]) if len(viejo(res[k])) >= 30 else np.nan, len(viejo(res[k])), k)
               for k in ks]
        e_ = np.array([t[0] for t in tab])
        if not np.isfinite(e_).any():
            continue
        gana = np.nanmean(e_ > 0) * 100
        tab.sort(key=lambda t: -np.nan_to_num(t[0], nan=-9))
        filas.append((gana, fam, tab))
    filas.sort(key=lambda f: -f[0])
    print("   1️⃣ BLOQUE VIEJO · % de hermanas que ganan en el Oro (pasan ≥60 %):")
    finalistas = []
    for gana, fam, tab in filas:
        e0, n0, k0 = tab[0]
        marca = "✅" if gana >= 60 else "  "
        print(f"   {marca} {fam:<44} {gana:3.0f}% · mejor {e0:+.3f}R n={n0}")
        if gana < 60:
            continue
        # 2️⃣ estabilidad de la mejor hermana
        tr = [np.mean([x[1] for x in trozo(res[k0], a, b)] or [np.nan]) for _, a, b in TROZOS]
        ntr = [len(trozo(res[k0], a, b)) for _, a, b in TROZOS]
        buenos = sum(1 for r in tr if r == r and r > 0)
        print("         2️⃣ por trozos: " + " · ".join(f"{nm} {r:+.2f}R (n={n})" for (nm, _, _), r, n in zip(TROZOS, tr, ntr))
              + f" → gana en {buenos}/4")
        if buenos >= 3:
            finalistas.append((fam, k0))
    print(f"\n   3️⃣ EXAMEN CIEGO (una vez) · {len(finalistas)} finalistas"
          + (f" → hace falta p<{0.05 / len(finalistas):.4f} (Bonferroni)" if finalistas else ""))
    cartera = []
    for fam, k in finalistas:
        te = nuevo(res[k])
        print(f"   📝 {fam}\n      {k[1]}\n      viejo  {lin(viejo(res[k]))}\n      EXAMEN {lin(te)}")
        cartera += [(fam,) + tuple(x) for x in te]
    if cartera:
        cartera.sort(key=lambda x: x[1])
        r = np.array([x[2] for x in cartera])
        curva = np.r_[0, np.cumsum(r)]
        g, p_ = r[r > 0].sum(), -r[r <= 0].sum()
        print(f"\n   4️⃣ CARTERA de finalistas en el examen: n={len(r)} · {r.mean():+.3f}R/op · total {r.sum():+.1f}R · "
              f"PF {g / p_ if p_ else float('inf'):.2f} · drawdown {(np.maximum.accumulate(curva) - curva).max():.1f}R")
        meses = pd.Series(r, index=pd.DatetimeIndex([x[1] for x in cartera])).resample("ME").sum()
        print("      por mes: " + " · ".join(f"{i:%b}={v:+.1f}R" for i, v in meses.items()))
    # 🥇 la regla O1 (ya en el torneo) por mes en lo nuevo, como referencia
    k1 = ("15m · 6 RSI2 retroceso", ((5, 2.0, 12), "diaria + 4H", "amplio (SL 2ATR · TP 3R)"))
    if k1 in res:
        o = nuevo(res[k1])
        meses = pd.Series([x[1] for x in o], index=pd.DatetimeIndex([x[0] for x in o])).resample("ME").agg(["sum", "count"])
        print("\n   🥇 O1 (RSI2 Oro, ya en el torneo) en lo nuevo por mes: "
              + " · ".join(f"{i:%b}={v['sum']:+.1f}R({int(v['count'])})" for i, v in meses.iterrows()))


if __name__ == "__main__":
    main()
