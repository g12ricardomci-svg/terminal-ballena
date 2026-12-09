# -*- coding: utf-8 -*-
"""Lectura de los 6 sensores del COMBO con datos reales, ultimos 10 dias (solo imprime, no envia nada)."""
import pandas as pd

import sensores_combo as sc

S = sc.datos()
for k, v in S.items():
    print(f"{k}: ultimo dato {None if v is None or v.empty else (v.index[-1].date(), round(float(v.iloc[-1]), 4))}")
hoy = pd.Timestamp.now(tz="UTC").floor("D")
print("\nfecha       | compra indices | venta indices | compra oro | venta oro | detalle (lado compra indices)")
for i in range(9, -1, -1):
    dia = hoy - pd.Timedelta(days=i)
    r = {}
    for etq, d, nom in (("ci", 1, "S&P 500"), ("vi", -1, "S&P 500"), ("co", 1, "Oro"), ("vo", -1, "Oro")):
        pts, n, txt = sc.semaforo(d, nom, ahora=dia, S=S)
        r[etq] = (pts, txt)
    print(f"{dia.date()} | {r['ci'][0]}/6 | {r['vi'][0]}/6 | {r['co'][0]}/6 | {r['vo'][0]}/6 | {r['ci'][1]}")
