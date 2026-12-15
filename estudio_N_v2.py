# 📊 v2 (estructura corregida tras la revisión de 5 agentes). Estudio de la "N" (la pelea compradores vs vendedores), con datos reales de los últimos 60 días, en 15m.
# N de compradores: bajo A → alto B → bajo C más alto que A → el precio CIERRA sobre B = ganaron los compradores.
# N de vendedores: lo mismo al revés. SL detrás del bajo/alto C (estructura). Se mide si llega a 1R, 2R o 3R antes del SL.
# Filtros: temporalidad mayor (H1 y H4 a favor, como el indicador) y ruptura con cuerpo (≥ 50 % de la vela).
# Solo lee precios (Yahoo y KuCoin). Uso: python3 estudio_N.py
import warnings, sys, importlib.util; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf
spec = importlib.util.spec_from_file_location("esc", __file__.replace("estudio_N_v2.py", "escaner_3er_toque.py"))
src = open(spec.origin).read().split("todas, estados = [], []")[0]   # solo las funciones del escáner
esc = {}; exec(src, esc)
PV = 3; MAXEDAD = 40
def estudiar(nombre, d, d1h):
    H, Lo, C, O = d.high.values, d.low.values, d.close.values, d.open.values
    av = esc["atr"](d).values; eH1, eH4 = esc["mayor"](d, d1h); n = len(d)
    ph = esc["piv"](H, True) if False else None
    esc["PIV"] = PV; ph, pl = esc["piv"](H, True), esc["piv"](Lo, False)
    altos, bajos, ops = [], [], []
    armC = armV = None; armCi = armVi = (None, 0); muertaC = muertaV = -1
    for i in range(n):
        if not np.isnan(ph[i]): altos.append((i-PV, ph[i]))
        if not np.isnan(pl[i]): bajos.append((i-PV, pl[i]))
        # se arma la N de compradores al confirmarse el bajo C
        # v2: B = extremo real entre A y C · C = el más profundo después de B · sin cierre más allá de B al confirmar C
        #     · una N cancelada no se rearma con el mismo B · vence a las MAXEDAD velas
        if not np.isnan(pl[i]) and len(bajos) >= 2 and altos:
            iC, c = bajos[-1]; Bs = [a for a in altos if a[0] < iC]
            if Bs:
                iB0, _ = Bs[-1]; As = [x for x in bajos[:-1] if x[0] < iB0]
                if As and i - As[-1][0] <= 400:
                    iA, a = As[-1]; iB = iA + 1 + int(np.argmax(H[iA+1:iC])); b = H[iB]
                    ok = c > a and b > c and iB != muertaC and Lo[iB+1:iC].min(initial=np.inf) >= c and not (C[iC+1:i] > b).any()
                    if ok: armC = (b, c, a); armCi = (iB, i)
        if not np.isnan(ph[i]) and len(altos) >= 2 and bajos:
            iC, c = altos[-1]; Bs = [x for x in bajos if x[0] < iC]
            if Bs:
                iB0, _ = Bs[-1]; As = [a for a in altos[:-1] if a[0] < iB0]
                if As and i - As[-1][0] <= 400:
                    iA, a = As[-1]; iB = iA + 1 + int(np.argmin(Lo[iA+1:iC])); b = Lo[iB]
                    ok = c < a and b < c and iB != muertaV and H[iB+1:iC].max(initial=-np.inf) <= c and not (C[iC+1:i] < b).any()
                    if ok: armV = (b, c, a); armVi = (iB, i)
        for dir_ in (1, -1):
            arm = armC if dir_ > 0 else armV
            if arm is None: continue
            b, c, a = arm
            iBx, iArm = armCi if dir_ > 0 else armVi
            if (dir_ > 0 and C[i] < c) or (dir_ < 0 and C[i] > c) or i - iArm > MAXEDAD:   # C roto o N vencida: se cancela
                if dir_ > 0: armC = None; muertaC = iBx
                else: armV = None; muertaV = iBx
                continue
            if (dir_ > 0 and C[i] > b and C[i-1] <= b) or (dir_ < 0 and C[i] < b and C[i-1] >= b):
                sl = c - dir_ * 0.1 * av[i]; R = (C[i] - sl) * dir_
                if dir_ > 0: armC = None
                else: armV = None
                if R <= 0.1 * av[i]: continue
                rng = H[i] - Lo[i]
                cuerpo = rng > 0 and abs(C[i] - O[i]) >= 0.5 * rng and (C[i] - O[i]) * dir_ > 0
                mayor = eH1[i] == dir_ and eH4[i] == dir_
                res = {}
                for k in (1, 2, 3):
                    r = None
                    for j in range(i+1, min(n, i+300)):
                        if (Lo[j] <= sl) if dir_ > 0 else (H[j] >= sl): r = -1; break
                        if (H[j] >= C[i] + k*R) if dir_ > 0 else (Lo[j] <= C[i] - k*R): r = k; break
                    res[k] = r
                mecha = ((H[i] - max(C[i], O[i])) if dir_ > 0 else (min(C[i], O[i]) - Lo[i])) / rng if rng > 0 else 0
                def sale(e, j0, k=2):
                    Rr = (e - sl) * dir_
                    if Rr <= 0: return None
                    for j in range(j0, min(n, j0+300)):
                        if (Lo[j] <= sl) if dir_ > 0 else (H[j] >= sl): return -1
                        if (H[j] >= e + k*Rr) if dir_ > 0 else (Lo[j] <= e - k*Rr): return k
                    return None
                # 🪤 TRAMPA o REAL: 1) la vela siguiente también cierra afuera (no se devuelve = no es 2B)
                conf = i+1 < n and (C[i+1] - b) * dir_ > 0
                r_conf = sale(C[i+1], i+2) if conf else None
                # 2) retesteo: orden límite en el nivel B durante las 8 velas siguientes (si se llena, cuenta aunque cierre adentro)
                r_ret = None; ret = False
                for j in range(i+1, min(n, i+9)):
                    if (Lo[j] <= b) if dir_ > 0 else (H[j] >= b):
                        ret = True; r_ret = -1 if ((Lo[j] <= sl) if dir_ > 0 else (H[j] >= sl)) else sale(b, j+1); break
                ops.append(dict(m=nombre, t=d.index[i], dir=dir_, cuerpo=cuerpo, mayor=mayor, R_atr=R/av[i],
                                ruptura=(C[i]-b)*dir_/av[i], retro=(b-c)/(b-a) if b != a else np.nan,
                                impulso=abs(b-a)/av[i], mecha=mecha, hora=d.index[i].hour, conf=conf, r_conf=r_conf, r_corte=(res[2] if conf or i+1 >= n else ((C[i+1]-C[i])*dir_/R if not ((Lo[i+1] <= sl) if dir_ > 0 else (H[i+1] >= sl)) else -1)), ret=ret, r_ret=r_ret, **{f"r{k}": res[k] for k in res}))
    return ops

todas = []
for nom, tk in esc["YF"].items():
    try:
        d15 = esc["clean"](yf.download(tk, interval="15m", period="60d", progress=False, auto_adjust=False)).iloc[:-1]
        d1h = esc["clean"](yf.download(tk, interval="1h", period="200d", progress=False, auto_adjust=False))
        todas += estudiar(nom, d15, d1h)
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
for nom, s_ in esc["CX"].items():
    try:
        todas += estudiar(nom, esc["kuc"](s_, "15m", 5760).iloc[:-1], esc["kuc"](s_, "1h", 4800))
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
df = pd.DataFrame(todas)
df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
def resumen(x, et):
    out = [et.ljust(34), f"{len(x):5d} N"]
    for k in (1, 2, 3):
        y = x[f"r{k}"].dropna(); g = (y > 0).mean() * 100 if len(y) else np.nan
        out.append(f"| {k}R: gana {g:4.1f}% · esperanza {y.mean():+.2f}R")
    print(" ".join(out))
print("Desde", df.t.min(), "hasta", df.t.max(), "·", df.m.nunique(), "mercados")
resumen(df, "Todas las N")
resumen(df[df.cuerpo], "Con ruptura con cuerpo")
resumen(df[df.mayor], "Con H1 y H4 a favor")
resumen(df[df.cuerpo & df.mayor], "Cuerpo + H1 y H4 a favor")
resumen(df[~df.mayor], "Contra la temporalidad mayor")
print("\nPor mercado (cuerpo + H1/H4, objetivo 2R):")
f = df[df.cuerpo & df.mayor]
for m, x in f.groupby("m"):
    y = x.r2.dropna()
    if len(y): print(f"  {m:10s} {len(y):3d} N · gana {(y>0).mean()*100:5.1f}% · {y.sum():+.0f}R en total")
