"""Lista que archivo se usa por par y anio, y cobertura de minutos por anio en los npz. No mira colores ni rachas."""
import sys, os, glob, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from comun import *

CARP = [SP + "/revalida_x1/hd", SP + "/revision_fx_diario/hd_extra", SP + "/hd"]
out = {}
for m in MERCADOS:
    fich = {}
    if m in CRIPTO:
        for a in sorted(glob.glob(SP + f"/camino/datos/binance/{m}-1m-*.zip")):
            y = os.path.basename(a).split("-")[2]
            fich.setdefault(y, []).append(os.path.relpath(a, SP))
    else:
        for c in CARP:
            for a in sorted(glob.glob(f"{c}/{m.lower()}_*.zip")):
                y = os.path.basename(a).split("_")[1][:4]
                if int(y) >= 2009:
                    fich.setdefault(y, []).append(os.path.relpath(a, SP))
    z = np.load(f"{M1}/{m}.npz")
    t = z["t"]
    yrs = (t // 1440).astype("datetime64[D]").astype("datetime64[Y]").astype(int) + 1970
    u, n = np.unique(yrs, return_counts=True)
    cob = {int(a): int(b) for a, b in zip(u, n)}
    out[m] = {"archivos": {y: v for y, v in sorted(fich.items())}, "minutos_por_anio": cob,
              "primero": str(np.datetime64(int(t[0]), "m")), "ultimo": str(np.datetime64(int(t[-1]), "m"))}
    faltan = [y for y in range(2010, 2027) if cob.get(y, 0) < 100000 and not (m in CRIPTO and y < 2018)]
    print(m, out[m]["primero"], out[m]["ultimo"], "anios con <100k min:", faltan,
          "| multi-archivo:", {y: len(v) for y, v in fich.items() if len(v) > 1 and not y.startswith("2026") and m not in CRIPTO})
json.dump(out, open(RES + "/inventario_datos.json", "w"), indent=1)
