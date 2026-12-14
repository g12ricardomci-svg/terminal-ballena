# 🔄 Estudio del GIRO de la pelea (idea del usuario, cajón amarillo): la pelea se "gana" (vela roja cierra bajo la apertura
# de la vela verde fuerte → venta), pero el precio NO baja: una vela CIERRA por encima del alto de la pelea → el vendedor
# falló → el comprador se vuelve ganador → COMPRA. SL detrás del bajo que alcanzó el vendedor · TP 2R. Al revés igual.
# Datos reales de Yahoo/KuCoin. Uso: python3 estudio_pelea_giro.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf
src = open(__file__.replace("estudio_pelea_giro.py", "escaner_3er_toque.py")).read().split("todas, estados = [], []")[0]
esc = {}; exec(src, esc)
PV, FUERTE, MAXV, MAXG = 3, 0.8, 30, 30   # el giro vale hasta 30 velas después de la señal original
def estudiar(nombre, d, tf, d1h):
    H, Lo, C, O = d.high.values, d.low.values, d.close.values, d.open.values
    av = esc["atr"](d).values; n = len(d); esc["PIV"] = PV
    eH1, eH4 = esc["mayor"](d, d1h)
    ph, pl = esc["piv"](H, True), esc["piv"](Lo, False); ops = []
    armV = armC = None
    def resultado(i, dir_, sl):
        R = (C[i] - sl) * dir_
        if R <= 0: return None, R
        for j in range(i + 1, min(n, i + 300)):
            if (H[j] >= sl) if dir_ < 0 else (Lo[j] <= sl): return -1, R
            if (Lo[j] <= C[i] - 2 * R) if dir_ < 0 else (H[j] >= C[i] + 2 * R): return 2, R
        return None, R
    for i in range(n):
        if not np.isnan(ph[i]):
            ip = i - PV
            for j in range(ip, max(ip - 8, 0), -1):
                if C[j] > O[j] and C[j] - O[j] >= FUERTE * av[j]:
                    armV = dict(nivel=O[j], ext=H[ip], i0=i); break
        if not np.isnan(pl[i]):
            ip = i - PV
            for j in range(ip, max(ip - 8, 0), -1):
                if C[j] < O[j] and O[j] - C[j] >= FUERTE * av[j]:
                    armC = dict(nivel=O[j], ext=Lo[ip], i0=i); break
        for dir_ in (-1, 1):
            a = armV if dir_ < 0 else armC
            if a is None: continue
            if (dir_ < 0 and H[i] > a["ext"]) or (dir_ > 0 and Lo[i] < a["ext"]) or i - a["i0"] > MAXV:
                if dir_ < 0: armV = None
                else: armC = None
                continue
            if (dir_ < 0 and C[i] < O[i] and C[i] < a["nivel"]) or (dir_ > 0 and C[i] > O[i] and C[i] > a["nivel"]):
                if dir_ < 0: armV = None
                else: armC = None
                r0, _ = resultado(i, dir_, a["ext"] - dir_ * 0.1 * av[i])
                ok0 = eH1[i] == dir_ and eH4[i] == dir_
                # buscar el GIRO: una vela cierra más allá del alto/bajo de la pelea
                extremo = Lo[i] if dir_ < 0 else H[i]
                for g in range(i + 1, min(n, i + MAXG + 1)):
                    extremo = min(extremo, Lo[g]) if dir_ < 0 else max(extremo, H[g])
                    if (dir_ < 0 and C[g] > a["ext"]) or (dir_ > 0 and C[g] < a["ext"]):
                        dg = -dir_
                        sl = extremo - dg * 0.1 * av[g]
                        r, R = resultado(g, dg, sl)
                        if R > 0:
                            ops.append(dict(m=nombre, tf=tf, t=d.index[g], dir=dg, r=r, R_atr=R / av[g], velas=g - i,
                                            orig_ok=ok0, h1=eH1[g] == dg, h4=eH4[g] == dg, cuerpo=abs(C[g]-O[g])/av[g]))
                        break
    return ops
todas = []
for nom, tk in esc["YF"].items():
    for tf, per in (("15m", "60d"), ("1h", "700d")):
        try:
            d = esc["clean"](yf.download(tk, interval=tf, period=per, progress=False, auto_adjust=False)).iloc[:-1]
            d1h = d if tf == "1h" else esc["clean"](yf.download(tk, interval="1h", period="200d", progress=False, auto_adjust=False))
            todas += estudiar(nom, d, tf, d1h)
        except Exception as e: print("ERR", nom, tf, e, file=sys.stderr)
for nom, s_ in esc["CX"].items():
    try:
        d1h = esc["kuc"](s_, "1h", 12000).iloc[:-1]
        todas += estudiar(nom, esc["kuc"](s_, "15m", 5760).iloc[:-1], "15m", d1h)
        todas += estudiar(nom, d1h, "1h", d1h)
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
df = pd.DataFrame(todas); df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
def linea(txt, x):
    y = x.r.dropna()
    if len(y): print(f"  {txt:38s} {len(y):5d} giros · gana {(y>0).mean()*100:5.1f}% · {y.mean():+.2f}R por op · total {y.sum():+.0f}R")
for tf, x in df.groupby("tf"):
    print(tf)
    linea("todos los giros", x)
    linea("H1+H4 a favor del giro", x[x.h1 & x.h4])
    linea("la señal original era 'trampa'", x[~x.orig_ok])
    linea("original trampa + H1/H4 a favor giro", x[~x.orig_ok & x.h1 & x.h4])
    linea("la original tenía H1/H4 a favor", x[x.orig_ok])
    linea("giro rápido (≤5 velas)", x[x.velas <= 5])
    linea("giro rápido + H1/H4 a favor", x[(x.velas <= 5) & x.h1 & x.h4])
    linea("vela del giro fuerte (≥1 ATR)", x[x.cuerpo >= 1])
    linea("vela fuerte + H1/H4 a favor", x[(x.cuerpo >= 1) & x.h1 & x.h4])
