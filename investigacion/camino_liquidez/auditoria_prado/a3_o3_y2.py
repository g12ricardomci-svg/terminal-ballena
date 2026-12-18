"""Auditoria Prado: (a) por que O3 no opera (distribucion de P(retroceso)); (b) de donde sale la mejora de Y2
(clase 'indefinido' = volatilidad vs direccion vuelta/ruptura), real y niveles vacios; (c) O2: aciertos."""
import pickle
import numpy as np, pandas as pd

CAM = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/camino"
OUT = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/camino_auditoria"

class Estandar: pass
class U(pickle.Unpickler):
    def find_class(self, mod, name):
        return Estandar if name == "Estandar" else super().find_class(mod, name)
def cargar(n): return U(open(f"{CAM}/trabajo/{n}", "rb")).load()

V = ["d_A", "d_B", "log_dA_dB", "fuerza_A", "fuerza_B",
     "A_PD", "A_PW", "A_SES", "A_EQ1H", "A_EQ4H", "A_RED", "B_PD", "B_PW", "B_SES", "B_EQ1H", "B_EQ4H", "B_RED",
     "probada_A", "probada_B", "edad_A", "edad_B", "seg_A", "seg_B", "dens_A", "dens_B",
     "tend1H_20", "tend1H_50", "tend1H_200", "tend4H_20", "tend4H_50", "tend4H_200",
     "tend1D_20", "tend1D_50", "tend1D_200", "pend1H", "pend4H", "pend1D",
     "vol1H", "volD", "compresion", "asia", "hora", "dia", "barr_up", "barr_dn", "h_barr_up", "h_barr_dn",
     "mom1", "mom4", "mom24", "pos_dia", "pos_sem", "vela_cuerpo", "vela_mecha_sup", "vela_mecha_inf",
     "gap", "grupo", "mercado"]
cong = pickle.load(open(f"{CAM}/trabajo/congelado.pkl", "rb"))
el = cong["elegidos"]
print("elegidos", el)

# ---------------- (a) O3
m3 = cargar("modelos_Y3.pkl")[el["Y3"]["ctx"]]
y3 = pd.read_pickle(f"{CAM}/trabajo/conj_Y3.pkl")
for per in ("VALIDAR", "EXAMEN"):
    d = y3[y3.periodo == per]
    p = m3.predict_proba(d[V + ["lado", "d_S", "d_opp", "r"]].values.astype(np.float32))[:, 1]
    print(f"O3 {per}: frecuencia real 'retroceso' {np.mean(d.y.values == 1):.3f}; clases {np.bincount(d.y.values.astype(int)) / len(d)}; "
          f"P(retroceso) p50 {np.median(p):.3f} p99 {np.quantile(p, .99):.3f} p99.99 {np.quantile(p, .9999):.3f} max {p.max():.3f}; "
          f"n>=0.50 {int((p >= .5).sum())}, >=0.45 {int((p >= .45).sum())}, >=0.40 {int((p >= .40).sum())}")
    del d
del y3

# ---------------- (b) Y2: descomposicion
EPS = 1e-15
def ll(P, y): return -np.log(np.clip(P[np.arange(len(y)), y], EPS, 1))
def base_logit_X(df):
    return np.column_stack([df.lado.values, np.log(df.mas_alla.values.astype(float)), np.log(df.contraria.values.astype(float))])
def base_hgb_X(df): return df[["lado", "mas_alla", "contraria"]].values.astype(float)
for pre, nb in (("", el["Y2"]["base"]), ("v", el["Y2"].get("base_vacio", "base_logit"))):
    mm = cargar(f"modelos_{pre}Y2.pkl")
    df = pd.read_pickle(f"{CAM}/trabajo/conj_{pre}Y2.pkl")
    for per in ("VALIDAR", "EXAMEN"):
        d = df[df.periodo == per].reset_index(drop=True)
        y = d.y.values.astype(int)
        Pb = mm[nb].predict_proba(base_logit_X(d) if nb == "base_logit" else base_hgb_X(d))
        Pc = mm[el["Y2"]["ctx"]].predict_proba(d[V + ["lado", "mas_alla", "contraria"]].values.astype(np.float32))
        tot = 1 - ll(Pc, y).mean() / ll(Pb, y).mean()
        # binaria: indefinido (2) vs definido
        yi = (y == 2).astype(int)
        bi = lambda P: np.column_stack([1 - P[:, 2], P[:, 2]])
        r_ind = 1 - ll(bi(Pc), yi).mean() / ll(bi(Pb), yi).mean()
        # direccion: solo definidos, P(vuelta | definido)
        k = y != 2
        dirP = lambda P: np.column_stack([P[k, 0], P[k, 1]]) / (P[k, 0] + P[k, 1])[:, None]
        r_dir = 1 - ll(dirP(Pc), y[k]).mean() / ll(dirP(Pb), y[k]).mean()
        from sklearn.metrics import roc_auc_score
        auc_b = roc_auc_score(y[k], dirP(Pb)[:, 1]); auc_c = roc_auc_score(y[k], dirP(Pc)[:, 1])
        print(f"Y2{'(vacio)' if pre else ''} {per}: n {len(y)} clases {np.round(np.bincount(y) / len(y), 3)} | mejora LL total {tot:.4f} | "
              f"solo 'indefinido si/no' {r_ind:.4f} | solo direccion vuelta-vs-ruptura (definidos) {r_dir:.4f}; "
              f"AUC dir base {auc_b:.4f} ctx {auc_c:.4f}")

# ---------------- (c) O2 en el examen: aciertos y coste medio
o = pd.read_csv(f"{CAM}/res/examen_operaciones.csv.gz", low_memory=False)
o2 = o[o.variante == "O2"]
print("O2 examen: n", len(o2), "salidas", o2.salida.value_counts(normalize=True).round(3).to_dict(),
      "clases", o2.clase.value_counts().to_dict(), "media R por clase", o2.groupby("clase").R_mult.mean().round(4).to_dict())
o1 = o[o.variante == "O1"]
print("O1 examen: R_alt (gemela espejo) media", round(o1.R_alt.mean(), 4), "| O1 media", round(o1.R_mult.mean(), 4))
