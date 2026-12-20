"""§5: qué archivo usa cada par y año (nombres) + minutos por año en los npz (solo <= 2022)."""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from base import MERCADOS, CRIPTO, SP, cargar, RES
CARP = [SP + "/revalida_x1/hd", SP + "/revision_fx_diario/hd_extra", SP + "/hd"]
filas = []
for m in MERCADOS:
    d = cargar(m)
    an = pd.to_datetime(d["t"] * 60, unit="s").year
    cnt = pd.Series(an).value_counts().sort_index()
    for y in range(2009, 2023):
        if m in CRIPTO:
            arch = sorted(os.path.basename(a) for a in glob.glob(f"{SP}/camino/datos/binance/{m}-1m-{y}-*.zip"))
            src = f"{len(arch)} zips mensuales" if arch else "—"
        else:
            arch = [c.replace(SP + "/", "") + "/" + os.path.basename(a) for c in CARP for a in glob.glob(f"{c}/{m.lower()}_{y}*.zip")]
            src = ", ".join(sorted(arch)) or "—"
        filas.append({"mkt": m, "anio": y, "archivo": src, "minutos": int(cnt.get(y, 0))})
T = pd.DataFrame(filas)
T.to_csv(f"{RES}/datos_por_par_anio.csv", index=False)
falt = T[(T.anio >= 2010) & (T.minutos < 200000) & ~((T.mkt.isin(CRIPTO)) & (T.anio < 2018))]
print("par-años 2010-2022 con < 200.000 minutos (posible falta):")
print(falt.to_string(index=False))
print("\nusa varias fuentes:", T[T.archivo.str.count(",") > 0][["mkt", "anio", "archivo"]].head(20).to_string(index=False))
