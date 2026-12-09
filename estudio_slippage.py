# -*- coding: utf-8 -*-
"""
AUDITORIA con SLIPPAGE (deslizamiento): ¿siguen ganando el ⭐ COMBO y la 🥇 ruptura de oro si la ejecucion es peor?
Ademas del spread que ya se descuenta, se castiga cada operacion con:
  +1 spread extra  ·  +2 spreads extra  ·  +5 % del riesgo  ·  +10 % del riesgo  ·  PEOR CASO: +2 spreads y +10 %
Examen con precios reales: hasta 2025 | 2026-1 | 2026-2. Pasa si sigue > 0 en los 3 tramos. No envia nada.
"""
import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_combo2 as c2
import estudio_sensores as es
import oro_ruptura as orr
import sensores_combo as sc
import sensores_intradia as si

C1, C2 = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")
CASTIGOS = (("solo spread (como antes)", 0, 0.0), ("+1 spread extra", 1, 0.0), ("+2 spreads extra", 2, 0.0),
            ("+5 % del riesgo", 0, 0.05), ("+10 % del riesgo", 0, 0.10), ("PEOR CASO +2 spreads +10 %", 2, 0.10))


def fila(R, T):
    partes, ok = [], True
    for k, n in enumerate(("hasta 2025", "2026-1", "2026-2")):
        x = R[T[k]]
        partes.append(f"{n} {x.mean():+.3f}R ({100 * (x > 0).mean():.0f}% n{len(x)})" if len(x) else f"{n} —")
        ok &= len(x) > 0 and x.mean() > 0
    return " · ".join(partes) + ("   ✅" if ok else "   ❌")


def main():
    M = {m: x for m in es.MERC if (x := ec.cargar(m)) is not None}
    ec.candidatos(M)
    mac = c2.macro_diario()
    for x in M.values():
        c2.extras(x, mac)
    D = c2.tabla_ops(M, list(M))
    D = D[[not (t.days_in_month - t.day <= 2) for t in D.t]].reset_index(drop=True)
    D["dir"] = [int(np.sign(M[m]["base"][M[m]["df"].index.get_loc(t)])) for m, t in zip(D.mercado, D.t)]
    D["sp_r"] = [M[m]["sp"] / M[m]["a"][M[m]["df"].index.get_loc(t)] for m, t in zip(D.mercado, D.t)]  # 1 spread en R (riesgo = 1 ATR)
    S = {t: es.diario(t) for t in ("BTC-USD", "ETH-USD", "HYG", "IEF", "^VVIX")}
    S["FG"] = es.miedo_cripto()
    verde = np.array([(p or 0) >= sc.MINIMO for p in (sc.semaforo(d, m, t, S)[0] for d, m, t in zip(D.dir, D.mercado, D.t))])
    rayo = []
    for m, t, d in zip(D.mercado, D.t, D.dir):
        df, a = M[m]["df"], M[m]["a"]
        i = df.index.get_loc(t)
        rayo.append(si.lectura(df.iloc[:i + 1], d, a[:i + 1])[0] or 0)
    rayo = np.array(rayo) >= 2
    T = [(D.tramo == k).to_numpy() for k in range(3)]
    print(f"\nspread medio en R por COMBO: {D.sp_r.mean():.3f}R (mediana {D.sp_r.median():.3f}R)")
    for titulo, m_ in (("⭐ COMBO todos", np.ones(len(D), bool)), ("⭐ COMBO con 🚦 ≥3", verde),
                       ("⭐ COMBO con 🚦 ≥3 y ⚡ 2+/3", verde & rayo)):
        print(f"\n=== {titulo}")
        for n, k, f in CASTIGOS:
            R = (D.R - k * D.sp_r - f).to_numpy(float)
            print(f"  {n:28s} " + fila(R, [t & m_ for t in T]))

    x = ec.cargar("Oro (XAU)")
    df, sp = x["df"], x["sp"]
    print(f"\n=== 🥇 RUPTURA DE ORO (código instalado) · spread {sp}")
    for n, k, f in CASTIGOS:
        ops = pd.DataFrame(orr.historial(df, sp * (1 + k)), columns=["t", "d", "r", "mot"])
        R = ops.r.to_numpy(float) - f
        Tt = [(ops.t < C1).to_numpy(), ((ops.t >= C1) & (ops.t < C2)).to_numpy(), (ops.t >= C2).to_numpy()]
        print(f"  {n:28s} " + fila(R, Tt))


if __name__ == "__main__":
    main()
