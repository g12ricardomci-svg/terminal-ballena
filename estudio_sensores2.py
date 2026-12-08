# -*- coding: utf-8 -*-
"""
SEMAFORO de 6 sensores que pasaron por separado en estudio_sensores (2025, 2026-1, 2026-2):
  Bitcoin 5d a favor · miedo-y-codicia cripto 5d a favor · credito HYG/IEF 5d a favor · VVIX bajo ·
  volatilidad de Bitcoin baja · ETH/BTC 5d alto. Cortes = medianas hasta 2025 (sin mirar 2026).
Puntos 0..6 por COMBO y examen por puntos y por cortes (>=k). Comprueba que no fue casualidad. No envia nada.
"""
import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_combo2 as c2
import estudio_sensores as es


def main():
    M = {}
    for m in es.MERC:
        x = ec.cargar(m)
        if x is not None:
            M[m] = x
    ec.candidatos(M)
    mac = c2.macro_diario()
    for x in M.values():
        c2.extras(x, mac)
    D = c2.tabla_ops(M, list(M))
    D = D[[not (t.days_in_month - t.day <= 2) for t in D.t]].reset_index(drop=True)
    D["dir"] = [int(np.sign(M[m]["base"][M[m]["df"].index.get_loc(t)])) for m, t in zip(D.mercado, D.t)]
    tr = (D.tramo == 0).to_numpy()
    lin = lambda m_: (f"hasta 2025 {es.txt(D.R[tr & m_])} · 2026-1 {es.txt(D.R[(D.tramo == 1).to_numpy() & m_])} · "
                      f"2026-2 {es.txt(D.R[(D.tramo == 2).to_numpy() & m_])}")
    S = es.sensores()
    idx = pd.DatetimeIndex(D.t)
    signo = np.where((D.mercado == "Oro (XAU)").to_numpy(), -1, 1) * D.dir.to_numpy()
    v = lambda n: c2.al_dia(S[n][0], idx)
    P = {
        "Bitcoin 5d a favor": np.sign(v("Bitcoin 5d")) * signo > 0,
        "miedo cripto 5d a favor": np.sign(v("Miedo y codicia cripto 5d")) * signo > 0,
        "crédito a favor": np.sign(v("crédito HYG/IEF 5d")) * signo > 0,
    }
    for n, alto in (("VVIX (miedo del miedo)", False), ("Bitcoin volatilidad 10d", False),
                    ("ETH/BTC 5d (apetito cripto)", True)):
        x = v(n)
        med = np.nanmedian(x[tr])
        P[n + (" alto" if alto else " bajo")] = (x > med) if alto else (x <= med)
    pts = sum(np.nan_to_num(p).astype(int) for p in P.values())
    print(f"\nREFERENCIA todos: {lin(np.ones(len(D), bool))}")
    for n, p in P.items():
        print(f"  {n:32s} {lin(np.nan_to_num(p).astype(bool))}")
    print("\nPUNTOS del semáforo (0-6):")
    for k in range(7):
        print(f"  {k} pts {lin(pts == k)}")
    print("\nCORTES:")
    for k in range(1, 6):
        print(f"  ≥{k} pts {lin(pts >= k)}   |   <{k} pts {lin(pts < k)}")
    # cripto solo (los 2 de bitcoin + miedo cripto)
    cr = P["Bitcoin 5d a favor"].astype(int) + P["miedo cripto 5d a favor"].astype(int)
    print("\nSOLO CRIPTO (Bitcoin 5d + miedo cripto 5d a favor):")
    for k in range(3):
        print(f"  {k} de 2 {lin(cr == k)}")
    # suma con el COMBO por mercado (ultimo tramo), para ver que no es un solo mercado
    print("\nPOR MERCADO, ≥3 pts vs <3 pts (2026 completo):")
    t26 = (D.tramo >= 1).to_numpy()
    for m in sorted(set(D.mercado)):
        mm = (D.mercado == m).to_numpy() & t26
        print(f"  {m:24s} ≥3 {es.txt(D.R[mm & (pts >= 3)])} | <3 {es.txt(D.R[mm & (pts < 3)])}")


if __name__ == "__main__":
    main()
