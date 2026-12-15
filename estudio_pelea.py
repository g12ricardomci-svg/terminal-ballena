# 🥊 Estudio de "la pelea" (regla del usuario, 14-dic-2026): los compradores empujan con una VELA VERDE FUERTE hasta el alto;
# si después una vela ROJA CIERRA por debajo de la APERTURA de esa vela verde → ganaron los vendedores → venta (y al revés).
# SL detrás del alto/bajo de la pelea · TP 2R. Datos reales de Yahoo/KuCoin. Uso: python3 estudio_pelea.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf
src = open(__file__.replace("estudio_pelea.py", "escaner_3er_toque.py")).read().split("todas, estados = [], []")[0]
esc = {}; exec(src, esc)
PV, FUERTE, MAXV = 3, 0.8, 30   # alto/bajo con 3 velas a cada lado · vela fuerte = cuerpo ≥ 0,8 ATR · se busca hasta 30 velas
def estudiar(nombre, d, tf, d1h):
    H, Lo, C, O = d.high.values, d.low.values, d.close.values, d.open.values
    av = esc["atr"](d).values; n = len(d); esc["PIV"] = PV
    eH1, eH4 = esc["mayor"](d, d1h)
    ph, pl = esc["piv"](H, True), esc["piv"](Lo, False); ops = []
    armV = armC = None
    for i in range(n):
        if not np.isnan(ph[i]):            # alto confirmado: busca la vela verde fuerte que empujó hasta ahí
            ip = i - PV
            for j in range(ip, max(ip - 8, 0), -1):
                if C[j] > O[j] and C[j] - O[j] >= FUERTE * av[j]:
                    armV = dict(nivel=O[j], ext=H[ip], i0=i, imp=(C[j]-O[j])/av[j]); break
        if not np.isnan(pl[i]):
            ip = i - PV
            for j in range(ip, max(ip - 8, 0), -1):
                if C[j] < O[j] and O[j] - C[j] >= FUERTE * av[j]:
                    armC = dict(nivel=O[j], ext=Lo[ip], i0=i, imp=(O[j]-C[j])/av[j]); break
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
                for slk, sl in (("alto", a["ext"] - dir_ * 0.1 * av[i]), ("vela", (H[i] if dir_ < 0 else Lo[i]) - dir_ * 0.1 * av[i])):
                    R = (C[i] - sl) * dir_
                    if R <= 0: continue
                    r = None
                    for j in range(i + 1, min(n, i + 300)):
                        if (H[j] >= sl) if dir_ < 0 else (Lo[j] <= sl): r = -1; break
                        if (Lo[j] <= C[i] - 2 * R) if dir_ < 0 else (H[j] >= C[i] + 2 * R): r = 2; break
                    ops.append(dict(m=nombre, tf=tf, t=d.index[i], dir=dir_, sl=slk, R_atr=R / av[i], r=r, cuerpo=abs(C[i]-O[i])/av[i], imp=a["imp"], velas=i-a["i0"]+PV, h1=eH1[i]==dir_, h4=eH4[i]==dir_))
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
for (tf, sl), x in df.groupby(["tf", "sl"]):
    y = x.r.dropna()
    print(f"{tf:4s} SL detrás del {'alto/bajo de la pelea' if sl=='alto' else 'la vela que gana     '} {len(y):5d} peleas · gana {(y>0).mean()*100:5.1f}% · {y.mean():+.2f}R por op · total {y.sum():+.0f}R")
