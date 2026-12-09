# -*- coding: utf-8 -*-
"""EXAMEN del codigo INSTALADO sc.adaptado (sensores que se adaptan): debe repetir estudio_sensores4 C>=4. No envia nada."""
import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_combo2 as c2
import estudio_sensores as es
import sensores_combo as sc


def main():
    M = {m: x for m in es.MERC if (x := ec.cargar(m)) is not None}
    ec.candidatos(M)
    mac = c2.macro_diario()
    for x in M.values():
        c2.extras(x, mac)
    D = c2.tabla_ops(M, list(M))
    D = D[[not (t.days_in_month - t.day <= 2) for t in D.t]].reset_index(drop=True)
    D["dir"] = [int(np.sign(M[m]["base"][M[m]["df"].index.get_loc(t)])) for m, t in zip(D.mercado, D.t)]
    S = {t: es.diario(t) for t in ("BTC-USD", "ETH-USD", "HYG", "IEF", "^VVIX")}
    S["FG"] = es.miedo_cripto()
    A = np.array([np.nan if p is None else p for p in (sc.semaforo(d, m, t, S)[0] for d, m, t in zip(D.dir, D.mercado, D.t))], float)
    P = np.array([np.nan if p is None else p for p in (sc.adaptado(d, m, t, S)[0] for d, m, t in zip(D.dir, D.mercado, D.t))], float)
    R = D.R.to_numpy(float)
    T = [(D.tramo == k).to_numpy() for k in range(3)]
    lin = lambda m_: " · ".join(f"{n} {es.txt(R[T[k] & np.nan_to_num(m_).astype(bool)])}"
                                for k, n in enumerate(("hasta 2025", "2026-1", "2026-2")))
    print(f"\nsin datos adaptado: {np.isnan(P).sum()} de {len(P)}")
    print(f"instalado ≥3           {lin(A >= 3)}")
    print(f"ADAPTADO FUERTE ≥4     {lin(P >= 4)}")
    print(f"adaptado <4            {lin(P < 4)}")
    print(f"instalado ≥3 y FUERTE  {lin((A >= 3) & (P >= 4))}")
    print(f"instalado ≥3 sin FUERTE {lin((A >= 3) & (P < 4))}")


if __name__ == "__main__":
    main()
