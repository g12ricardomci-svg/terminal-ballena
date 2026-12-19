"""§9 revisión visual (hecha por Aronson, NO por la dueña): 10 señales I+F al azar de DECIDIR (mezcla de tf) y 5 del control.
Imprime OHLC de la vela previa, I (o previa), F y F+1, con cuerpo/mechas en % del rango y rango/cuerpo en ATR.
No imprime el resultado (C1 ni operación)."""
import sys, os, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from indec import *
rng = np.random.default_rng(SEMILLA + 4)
P = []
for m in MERCADOS:
    o = pickle.load(open(f"{TRAB}/m_base_{m}.pkl", "rb"))
    for tfn, x in o["tf"].items():
        P.append(x["P1"][x["P1"].blk == 1][["mkt", "tf", "grupo", "k", "e", "dir"]])
P = pd.concat(P, ignore_index=True)
sel = pd.concat([P[P.grupo == "IF"].sample(10, random_state=rng.integers(1e9)),
                 P[P.grupo == "CTL"].sample(5, random_state=rng.integers(1e9))])
lin = []
for n, r in enumerate(sel.itertuples(), 1):
    V = velas(cargar(r.mkt), int(r.tf))
    k = int(r.k)
    lin.append(f"\n### {n}. {r.grupo} {r.mkt} {r.tf}m  F cierra {pd.to_datetime(int(r.e)*60, unit='s')}  dir {r.dir:+d}  ATR(I)={V['atr'][k-1]:.5f}")
    for j, nom in ((k - 1, "I/prev"), (k, "F")):
        O, H, L, C = V["O"][j], V["H"][j], V["L"][j], V["C"][j]
        rg = H - L; a = V["atr"][k - 1]
        lin.append(f"  {nom:7s} {pd.to_datetime(int(V['ini'][j])*60, unit='s')}  O {O:.5f} H {H:.5f} L {L:.5f} C {C:.5f} | "
                   f"rango {rg/a:.2f} ATR, cuerpo {abs(C-O)/rg*100:.0f}% ({abs(C-O)/a:.2f} ATR), mecha sup {(H-max(O,C))/rg*100:.0f}%, "
                   f"mecha inf {(min(O,C)-L)/rg*100:.0f}%")
open(f"{RES}/revision_visual.md", "w").write("# Revisión visual (Aronson, no la dueña)\n" + "\n".join(lin) + "\n")
print("\n".join(lin))
