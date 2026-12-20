"""% de días por régimen, mercado y año (2010-2022; el examen no se toca) + solapes + días en régimen (para E1)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from multiprocessing import Pool
from base import MERCADOS, cargar, diarias, indicadores_diarios, etiquetas, RES, TRAB


def uno(m):
    d = cargar(m); D = diarias(d, m); I = indicadores_diarios(D)
    dias = D["dia"]                                  # días con vela (>= 300 min)
    k = np.searchsorted(dias, dias) - 1
    val, ten, ran, com = etiquetas(I, k)
    kk = np.maximum(k, 0)
    nr7 = I["nr7"][kk] & (k >= 0)
    anio = pd.to_datetime(dias * 86400, unit="s").year
    df = pd.DataFrame({"mkt": m, "anio": anio, "val": val, "TEN": ten, "RAN": ran, "COM": com,
                       "COM_NR7": com & nr7, "NR7": val & nr7})
    wd = (dias + 3) % 7
    df = df[(wd < 5) & (df.anio >= 2010) & (df.anio <= 2022)]
    return df


if __name__ == "__main__":
    with Pool(4) as p:
        df = pd.concat(p.map(uno, MERCADOS))
    v = df[df.val]
    t = v.groupby(["mkt", "anio"])[["TEN", "RAN", "COM"]].mean().mul(100).round(1)
    t.to_csv(f"{RES}/regimen_pct_mercado_anio.csv")
    g = v.groupby("anio")[["TEN", "RAN", "COM"]].mean().mul(100).round(1)
    print("% de días laborables (con régimen) por año, todos los mercados:\n", g.to_string())
    print("\nGlobal 2010-2022:", v[["TEN", "RAN", "COM"]].mean().mul(100).round(1).to_dict())
    print("\nPor mercado (2010-2022):\n", v.groupby("mkt")[["TEN", "RAN", "COM"]].mean().mul(100).round(1).T.to_string())
    sol = {"TEN y COM": (v.TEN & v.COM).mean(), "RAN y COM": (v.RAN & v.COM).mean(),
           "COM sin TEN ni RAN": (v.COM & ~v.TEN & ~v.RAN).mean(), "TEN y RAN": (v.TEN & v.RAN).mean()}
    print("\nSolapes (% días):", {k: round(100 * x, 1) for k, x in sol.items()})
    ext = t[(t < 3).any(axis=1) | (t > 70).any(axis=1)]
    print(f"\nmercado-años con algún régimen < 3 % o > 70 %: {len(ext)} de {len(t)}")
    dec = v[v.anio <= 2018]
    dd = dec.groupby("mkt")[["TEN", "RAN", "COM_NR7", "COM"]].sum()
    dd.to_csv(f"{TRAB}/dias_regimen_decidir.csv")
    print("\nDías en régimen DECIDIR (suma de mercados):", dd.sum().to_dict())
