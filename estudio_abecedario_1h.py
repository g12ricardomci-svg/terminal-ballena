# 🔤 Abecedario · prueba larga en 1h (≈ 2 años, con subidas y bajadas) para no depender de un solo régimen de mercado.
# Usa EXACTAMENTE las mismas funciones de detección de estudio_N_v3 (N), estudio_UV (U, V) y estudio_abecedario (W, M, L).
# Tendencia = orden de las medias 30/50/100 del 4h (vela anterior cerrada). Uso: python3 estudio_abecedario_1h.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf
base = __file__.replace("estudio_abecedario_1h.py", "")
def carga(nombre, corte):
    g = {"__file__": base + nombre, "__name__": "mod"}
    exec(open(base + nombre).read().split(corte)[0], g); return g
gN = carga("estudio_N_v3.py", "\ntodas = []")
gUV = carga("estudio_UV.py", 'if __name__ == "__main__":')
gA = carga("estudio_abecedario.py", 'if __name__ == "__main__":')
esc = gA["esc"]
def todo(nom, d):
    out = []
    for o in gN["estudiar"](nom, d, d):
        if o["cuerpo"] and not o["rapida"]:
            out.append(dict(m=nom, t=o["t"], letra="N", dir=o["dir"], tend=o["dir"] if o["h4"] else -o["dir"] if o["h4c"] else 0, r2=o["r2"], r3=o["r3"]))
    for o in gUV["estudiar"](nom, d, d):
        out.append(dict(m=nom, t=o["t"], letra=o["pat"], dir=o["dir"], tend=o["dir"] if o["h4"] else -o["dir"] if o["h4c"] else 0, r2=o["r2"], r3=o["r3"]))
    out += gA["estudiar"](nom, d, d)
    return out
todas = []
for nom, tk in esc["YF"].items():
    try: todas += todo(nom, esc["clean"](yf.download(tk, interval="1h", period="700d", progress=False, auto_adjust=False)).iloc[:-1])
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
for nom, s_ in esc["CX"].items():
    try: todas += todo(nom, esc["kuc"](s_, "1h", 12000).iloc[:-1])
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
df = pd.DataFrame(todas); df["t"] = pd.to_datetime(df.t, utc=True)
df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
m = df.t.sort_values().iloc[len(df) // 2]
filas = []
for (let, d_, te), x in df.groupby(["letra", "dir", "tend"]):
    for k in ("r2", "r3"):
        y = x[k].dropna()
        if len(y) < 30: continue
        a, b = x[x.t < m][k].dropna().mean(), x[x.t >= m][k].dropna().mean()
        filas.append(dict(letra=let, lado="COMPRA" if d_ > 0 else "VENTA", tendencia_4h={1: "alcista", -1: "bajista", 0: "lateral"}[te], obj=k[1] + "R",
                          n=len(y), gana=round((y > 0).mean() * 100, 1), R_op=round(y.mean(), 2), total=round(y.sum()), mitad1=round(a, 2), mitad2=round(b, 2), estable=bool(a > 0 and b > 0)))
t = pd.DataFrame(filas).sort_values(["letra", "lado", "tendencia_4h", "obj"]); t.to_csv(__file__.replace(".py", "_tabla.csv"), index=False)
pd.set_option("display.width", 220); pd.set_option("display.max_rows", 200)
print("Desde", df.t.min(), "hasta", df.t.max())
print(t[t.obj == "2R"].to_string(index=False))
