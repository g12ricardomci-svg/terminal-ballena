"""(a) Regla trivial con el simulador del estudio (operables.Sim), adaptado minimamente.
Uso: python3 -I a_motor.py [con_filtro]"""
import sys, inspect, textwrap
CODIGO = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/camino/codigo"
sys.path.insert(0, CODIGO)
import numpy as np, pandas as pd
import operables
from operables import Sim
from comun import pip, spread, desliz

CON_FILTRO = len(sys.argv) > 1 and sys.argv[1] == "con_filtro"
OUT = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/humo"

if not CON_FILTRO:   # unica adaptacion: quitar el filtro de no abrir 21:00-23:59 UTC
    src = textwrap.dedent(inspect.getsource(Sim.una))
    assert src.count("if hh >= 21:") == 1
    src = src.replace("if hh >= 21:", "if False and hh >= 21:")
    ns = {}
    exec(src, operables.__dict__, ns)
    Sim.una = ns["una"]

m = "EURUSD"; P = pip(m)
S = Sim(m); M = S.M
spr = spread(m)
C = pd.Series(M.C)
s10 = C.rolling(10).mean().values; s30 = C.rolling(30).mean().values
y = pd.to_datetime(M.T * 60, unit="s").year
ods = []
for i in range(31, M.n - 1):
    if y[i] != 2018:
        continue
    d = 0
    if s10[i] > s30[i] and s10[i - 1] <= s30[i - 1]: d = 1
    elif s10[i] < s30[i] and s10[i - 1] >= s30[i - 1]: d = -1
    if d == 0: continue
    a = M.m0[i + 1]; o = S.o[a]                    # precio de grafico (bid) a la apertura de la vela siguiente
    sl = o - d * 20 * P; tp = o + d * 40 * P       # niveles en el grafico bid
    if d < 0:                                       # el motor compara/llena los cortos en ask: niveles + spread
        sl += spr; tp += spr
    ods.append(dict(i=i, tipo="mkt", dir=d, sl=sl, tp=tp, barras_salida=5000, R=20 * P,
                    meta=dict(dir=d, sl_graf=o - d * 20 * P, tp_graf=o + d * 40 * P, o_ent=o)))
ops = S.correr(ods)
f = pd.DataFrame(ops)
fe = lambda k: pd.to_datetime(S.t[k] * 60, unit="s")
f["senal"] = pd.to_datetime(M.T[f.i] * 60, unit="s")
f["t_ent"] = [fe(k) for k in f.f]; f["t_sal"] = [fe(k) for k in f.x]
f["neto_pips"] = f.R_mult * 20
f["noches"] = [S.noches(int(S.t[a]), int(S.t[b])) for a, b in zip(f.f, f.x)]
print("senales", len(ods), "operaciones", len(f), "salidas", f.salida.value_counts().to_dict())
f.to_csv(f"{OUT}/trades_a{'_con_filtro' if CON_FILTRO else ''}.csv", index=False)
