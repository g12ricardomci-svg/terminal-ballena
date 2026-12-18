"""Auditoria Prado: O1 recalculado con simulador PROPIO en una muestra de mercados del EXAMEN.
Usa el modelo congelado (modelos_Y1.pkl, ctx_hgb_d5_i200) solo para las probabilidades."""
import sys, pickle, types
import numpy as np, pandas as pd

CAM = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/camino"
OUT = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/camino_auditoria"
MERC = sys.argv[1:] or ["EURUSD", "GBPJPY", "USDZAR", "BTCUSDT", "AUDNZD", "USDSEK"]
PSTAR = 0.60

class Estandar:  # para poder des-serializar (no se usa)
    pass
class U(pickle.Unpickler):
    def find_class(self, mod, name):
        if name == "Estandar":
            return Estandar
        return super().find_class(mod, name)
mods = U(open(f"{CAM}/trabajo/modelos_Y1.pkl", "rb")).load()
cong = pickle.load(open(f"{CAM}/trabajo/congelado.pkl", "rb"))
print("congelado:", cong["elegidos"]["Y1"], cong["pstar"])
mod = mods[cong["elegidos"]["Y1"]["ctx"]]

V = ["d_A", "d_B", "log_dA_dB", "fuerza_A", "fuerza_B",
     "A_PD", "A_PW", "A_SES", "A_EQ1H", "A_EQ4H", "A_RED", "B_PD", "B_PW", "B_SES", "B_EQ1H", "B_EQ4H", "B_RED",
     "probada_A", "probada_B", "edad_A", "edad_B", "seg_A", "seg_B", "dens_A", "dens_B",
     "tend1H_20", "tend1H_50", "tend1H_200", "tend4H_20", "tend4H_50", "tend4H_200",
     "tend1D_20", "tend1D_50", "tend1D_200", "pend1H", "pend4H", "pend1D",
     "vol1H", "volD", "compresion", "asia", "hora", "dia", "barr_up", "barr_dn", "h_barr_up", "h_barr_dn",
     "mom1", "mom4", "mom24", "pos_dia", "pos_sem", "vela_cuerpo", "vela_mecha_sup", "vela_mecha_inf",
     "gap", "grupo", "mercado"]
MAY = {"EURUSD", "GBPUSD", "AUDUSD", "NZDUSD", "USDJPY", "USDCHF", "USDCAD"}
SPR = {"EURUSD": 1.2, "GBPUSD": 1.5, "AUDUSD": 1.8, "NZDUSD": 1.8, "USDCAD": 1.8, "USDCHF": 1.8, "USDJPY": 1.5,
       "USDSGD": 4, "USDNOK": 30, "USDSEK": 30, "USDMXN": 60, "USDZAR": 100}

def costes(m, precio, cm):
    if m == "BTCUSDT": return 20.0 * cm, 0.0002 * precio * cm
    if m == "ETHUSDT": return 2.0 * cm, 0.0002 * precio * cm
    pip = 0.01 if "JPY" in m else 0.0001
    s = SPR.get(m, 3.0 if "JPY" in m else 2.5) * pip
    return s * cm, (0.2 if m in MAY else 0.5) * pip * cm

inst = pd.read_pickle(f"{CAM}/trabajo/conj_inst.pkl")
inst = inst.loc[:, ~inst.columns.duplicated()]
inst = inst[(inst.periodo == "EXAMEN") & inst.mkt.isin(MERC)].reset_index(drop=True)
P = mod.predict_proba(inst[V].values.astype(np.float32))
inst["pA"], inst["pB"] = P[:, 0], P[:, 1]
del P

def simular(m, d, cm=1.0, sin_costes=False):
    z = np.load(f"{CAM}/trabajo/m1/{m}.npz"); t, o, h, l, c = (z[k] for k in "tohlc")
    uh = np.unique(t // 60)
    ocup_t = -1
    ops = []
    for r in d.itertuples():
        compra = r.pA >= PSTAR and r.pA > r.pB
        venta = r.pB >= PSTAR and r.pB > r.pA
        if not (compra or venta):
            continue
        j = np.searchsorted(uh, r.T // 60)
        if j + 24 >= len(uh):
            continue
        a = np.searchsorted(t, uh[j + 1] * 60)          # primer minuto de la vela siguiente
        if t[a] <= ocup_t:
            continue
        spr, sl = costes(m, o[a], cm)
        if sin_costes: spr = sl = 0.0
        if (t[a] // 60) % 24 >= 21:
            continue
        dr = 1 if compra else -1
        SL = r.ZB if compra else r.ZA; TP = r.ZA if compra else r.ZB
        ent = o[a] + spr + sl if compra else o[a] - sl
        R = dr * (ent - SL)
        if R < 0.25 * r.atr:
            continue
        e = np.searchsorted(t, (uh[j + 24] + 1) * 60)    # fin de la vela i+24
        sal = None
        for u in range(a, e):
            if compra:
                hs = l[u] <= SL; ht = h[u] >= TP
            else:
                hs = h[u] + spr >= SL; ht = l[u] + spr <= TP
            if hs:
                if compra: sal = (min(SL, o[u]) if u > a else SL) - sl
                else: sal = (max(SL, o[u] + spr) if u > a else SL) + sl
                tipo = "SL"; break
            if ht:
                sal = TP - sl if compra else TP + sl; tipo = "TP"; break
        if sal is None:
            u = e - 1; tipo = "tiempo"
            sal = c[u] - sl if compra else c[u] + spr + sl
        noches = (t[u] - 1260) // 1440 - (t[a] - 1260) // 1440
        pnl = dr * (sal - ent) - noches * spr
        ops.append({"mkt": m, "T": r.T, "R_mult": pnl / R, "salida": tipo, "t_x": t[u]})
        ocup_t = t[u]
    return ops

res = []
todo = []
for m in MERC:
    d = inst[inst.mkt == m].sort_values("T")
    a = pd.DataFrame(simular(m, d)); b = pd.DataFrame(simular(m, d, cm=2.0)); g = pd.DataFrame(simular(m, d, sin_costes=True))
    res.append({"mkt": m, "n": len(a), "media_R": a.R_mult.mean(), "media_R_x2": b.R_mult.mean(),
                "media_R_sin_costes": g.R_mult.mean(), "frac_TP": (a.salida == "TP").mean()})
    todo.append(a.assign(cm=1))
    print(res[-1], flush=True)
R = pd.DataFrame(res)
A = pd.concat(todo)
A.to_csv(f"{OUT}/a2_o1_ops_{'_'.join(MERC)}.csv.gz", index=False)
ar = pd.read_csv(f"{CAM}/res/examen_operaciones.csv.gz", usecols=["variante", "mkt", "T", "R_mult"], low_memory=False)
ar = ar[(ar.variante == "O1") & ar.mkt.isin(MERC)]
cmp_ = ar.groupby("mkt").R_mult.agg(n_aronson="size", media_aronson="mean")
R = R.set_index("mkt").join(cmp_)
mg = A.merge(ar, on=["mkt", "T"], suffixes=("_prado", "_aronson"))
R["ops_comunes"] = mg.groupby("mkt").size()
R["max_dif_R_comunes"] = (mg.R_mult_prado - mg.R_mult_aronson).abs().groupby(mg.mkt).max()
print(R.round(4).to_string())
print("MEDIA GLOBAL muestra: prado", round(A.R_mult.mean(), 4), "n", len(A), "| aronson", round(ar.R_mult.mean(), 4), "n", len(ar))
R.to_csv(f"{OUT}/a2_o1_resumen.csv")
