# -*- coding: utf-8 -*-
"""EXAMEN del codigo INSTALADO sensores_intradia.lectura sobre los ⭐ COMBO reales (debe repetir estudio_sensores7). No envia nada."""
import numpy as np

import estudio_combo as ec
import estudio_combo2 as c2
import estudio_sensores as es
import sensores_combo as sc
import sensores_intradia as si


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
    verde = np.array([(p or 0) >= sc.MINIMO for p in (sc.semaforo(d, m, t, S)[0] for d, m, t in zip(D.dir, D.mercado, D.t))])
    pts, marcas = [], {"volatilidad alta": [], "cerca del VWAP": [], "volumen bajo": []}
    for m, t, d in zip(D.mercado, D.t, D.dir):
        df, a = M[m]["df"], M[m]["a"]
        i = df.index.get_loc(t)
        p, _n, txt = si.lectura(df.iloc[:i + 1], d, a[:i + 1])
        pts.append(np.nan if p is None else p)
        for k in marcas:
            marcas[k].append(f"{k} ✅" in txt)
    pts = np.array(pts, float)
    R = D.R.to_numpy(float)
    T = [(D.tramo == k).to_numpy() for k in range(3)]
    lin = lambda m_: " · ".join(f"{n} {es.txt(R[T[k] & np.nan_to_num(m_).astype(bool)])}"
                                for k, n in enumerate(("hasta 2025", "2026-1", "2026-2")))
    print(f"\n🚦 ≥3 solo                 {lin(verde)}")
    for k, v in marcas.items():
        v = np.array(v)
        print(f"🚦 + {k:16s} sí  {lin(verde & v)}\n                         no  {lin(verde & ~v)}")
    for k in range(4):
        print(f"⚡ {k}/3 puntos             {lin(pts == k)}\n   {k}/3 + 🚦               {lin((pts == k) & verde)}")
    print(f"⚡ ≥2 + 🚦                 {lin((pts >= 2) & verde)}\n⚡ <2 + 🚦                 {lin((pts < 2) & verde)}")


if __name__ == "__main__":
    main()
