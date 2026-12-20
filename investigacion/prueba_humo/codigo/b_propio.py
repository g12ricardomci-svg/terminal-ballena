"""(b) Simulador propio, desde cero, minuto a minuto, sin reutilizar nada del estudio."""
import sys
import numpy as np, pandas as pd
OUT = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/humo"
NPZ = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/camino/trabajo/m1/EURUSD.npz"
PIP = 0.0001; SPREAD = 1.2 * PIP; SLIP = 0.2 * PIP; SLP = 20 * PIP; TPP = 40 * PIP
FILTRO = len(sys.argv) > 1 and sys.argv[1] == "con_filtro"

z = np.load(NPZ)
m = pd.DataFrame({k: z[k] for k in "tohlc"})
m = m[(m.t >= pd.Timestamp("2017-10-01").value // 60_000_000_000) & (m.t < pd.Timestamp("2019-04-01").value // 60_000_000_000)].reset_index(drop=True)
m["ts"] = pd.to_datetime(m.t * 60, unit="s")
m["hora"] = m.ts.dt.floor("h")
H = m.groupby("hora").agg(c=("c", "last"), pos=("t", lambda s: s.index[0])).reset_index()
H["s10"] = H.c.rolling(10).mean(); H["s30"] = H.c.rolling(30).mean()
arr = H.s10 > H.s30
mo, mh, ml, mc, mts = m.o.values, m.h.values, m.l.values, m.c.values, m.ts.values

def noches(t0, t1):   # 21:00 UTC cruzadas en (t0, t1]
    n = 0; d = pd.Timestamp(t0).normalize() + pd.Timedelta(hours=21)
    while d <= pd.Timestamp(t1):
        if d > pd.Timestamp(t0): n += 1
        d += pd.Timedelta(days=1)
    return n

trades = []; libre_desde = -1
for j in range(1, len(H) - 1):
    if H.hora[j].year != 2018 or pd.isna(H.s30[j - 1]): continue
    if arr[j] and not arr[j - 1]: d = 1
    elif (not arr[j]) and arr[j - 1] and H.s10[j] < H.s30[j]: d = -1
    else: continue
    k = int(H.pos[j + 1])                      # primer minuto de la vela siguiente
    if k <= libre_desde: continue              # posicion abierta: se ignora el cruce
    if FILTRO and pd.Timestamp(mts[k]).hour >= 21: continue
    o = mo[k]
    sl = o - d * SLP; tp = o + d * TPP         # niveles en el grafico bid
    ent = o + SPREAD + SLIP if d == 1 else o - SLIP
    motivo = None
    x = k
    while True:
        if d == 1:
            if ml[x] <= sl:
                sal = (min(sl, mo[x]) if x > k else sl) - SLIP; motivo = "SL"
            elif mh[x] >= tp:
                sal = tp - SLIP; motivo = "TP"
        else:
            if mh[x] >= sl:
                sal = (max(sl, mo[x]) if x > k else sl) + SPREAD + SLIP; motivo = "SL"
            elif ml[x] <= tp:
                sal = tp + SPREAD + SLIP; motivo = "TP"
        if motivo: break
        x += 1
    nn = noches(mts[k], mts[x])
    bruto = d * ((sl if motivo == "SL" else tp) - o) / PIP
    if motivo == "SL" and x > k and (mo[x] < sl if d == 1 else mo[x] > sl):
        bruto = d * (mo[x] - o) / PIP           # hueco
    neto = (d * (sal - ent) - nn * SPREAD) / PIP
    trades.append(dict(senal=H.hora[j], dir=d, t_ent=pd.Timestamp(mts[k]), o_ent=o, ent=ent, sl_graf=sl, tp_graf=tp,
                       t_sal=pd.Timestamp(mts[x]), sal=sal, motivo=motivo, noches=nn, bruto_pips=round(bruto, 4),
                       coste_pips=round(bruto - neto, 4), neto_pips=round(neto, 4), neto_R=round(neto / 20, 5)))
    libre_desde = x
t = pd.DataFrame(trades)
t.to_csv(f"{OUT}/trades_b{'_con_filtro' if FILTRO else ''}.csv", index=False)
print(len(t), t.motivo.value_counts().to_dict())
