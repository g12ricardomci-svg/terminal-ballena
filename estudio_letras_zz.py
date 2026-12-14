# 🔤 Abecedario v2 · mide las letras del detector nuevo (letras_zz.py, por TRAMOS grandes) con datos reales.
# 15m (Yahoo 60 días + KuCoin) y 1h (≈ 2 años). Tabla: letra × compra/venta × tendencia del 4h. TP 2R/3R, SL primero.
# Uso: python3 estudio_letras_zz.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf
base = __file__.replace("estudio_letras_zz.py", "")
g = {"__file__": base + "estudio_abecedario.py", "__name__": "mod"}
exec(open(base + "estudio_abecedario.py").read().split('def estudiar')[0], g)
esc, sale = g["esc"], g["sale"]
from letras_zz import detecta
def estudiar(nom, d, d1h, tf):
    H, Lo, C, O = d.high.values, d.low.values, d.close.values, d.open.values
    av = esc["atr"](d).values; _, eH4 = esc["mayor"](d, d1h); out = []
    for let, i, dir_, sl in detecta(H, Lo, C, O, av):
        if i + 1 >= len(C): continue
        out.append(dict(tf=tf, m=nom, t=d.index[i], letra=let, dir=dir_, tend=int(eH4[i]),
                        r2=sale(H, Lo, C[i], sl, dir_, i + 1, 2), r3=sale(H, Lo, C[i], sl, dir_, i + 1, 3)))
    return out
todas = []
for nom, tk in esc["YF"].items():
    try:
        d15 = esc["clean"](yf.download(tk, interval="15m", period="60d", progress=False, auto_adjust=False)).iloc[:-1]
        d1 = esc["clean"](yf.download(tk, interval="1h", period="700d", progress=False, auto_adjust=False)).iloc[:-1]
        todas += estudiar(nom, d15, d1, "15m"); todas += estudiar(nom, d1, d1, "1h")
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
for nom, s_ in esc["CX"].items():
    try:
        d15 = esc["kuc"](s_, "15m", 5760).iloc[:-1]; d1 = esc["kuc"](s_, "1h", 12000).iloc[:-1]
        todas += estudiar(nom, d15, d1, "15m"); todas += estudiar(nom, d1, d1, "1h")
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
df = pd.DataFrame(todas); df["t"] = pd.to_datetime(df.t, utc=True)
df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
filas = []
for (tf, let, d_, te), x in df.groupby(["tf", "letra", "dir", "tend"]):
    m = x.t.sort_values().iloc[len(x) // 2]
    y = x.r2.dropna()
    if len(y) < 20: continue
    a, b = x[x.t < m].r2.dropna().mean(), x[x.t >= m].r2.dropna().mean()
    filas.append(dict(tf=tf, letra=let, lado="COMPRA" if d_ > 0 else "VENTA", t4h={1: "alcista", -1: "bajista", 0: "lateral"}[te],
                      n=len(y), gana=round((y > 0).mean() * 100), R2=round(y.mean(), 2), R3=round(x.r3.dropna().mean(), 2),
                      m1=round(a, 2), m2=round(b, 2), estable=bool(a > 0 and b > 0)))
t = pd.DataFrame(filas).sort_values(["letra", "lado", "t4h", "tf"]); t.to_csv(__file__.replace(".py", "_tabla.csv"), index=False)
pd.set_option("display.width", 220); pd.set_option("display.max_rows", 300)
print(t.to_string(index=False))
