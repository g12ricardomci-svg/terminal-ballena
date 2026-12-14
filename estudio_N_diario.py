# 📅 ¿Pesa más la temporalidad DIARIA? (pregunta del usuario). Toma las N reales ya medidas (estudio_N_trampa_resultados.csv)
# y les añade el orden de las medias 30/50/100 del DIARIO (vela diaria anterior ya cerrada, misma mezcla EMA/SMA).
# Compara: H1+H4 · solo diario · diario + H1+H4 · diario en contra. Uso: python3 estudio_N_diario.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf, requests
src = open(__file__.replace("estudio_N_diario.py", "escaner_3er_toque.py")).read().split("todas, estados = [], []")[0]
esc = {}; exec(src, esc)
df = pd.read_csv(__file__.replace("estudio_N_diario.py", "estudio_N_trampa_resultados.csv"), parse_dates=["t"])
def kuc_d(s):
    r = requests.get("https://api.kucoin.com/api/v1/market/candles", params={"type": "1day", "symbol": s.replace("/", "-")}, timeout=20).json()["data"]
    d = pd.DataFrame(r, columns=["t","open","close","high","low","v","a"]).astype(float)
    d.index = pd.to_datetime(d.t.astype(int), unit="s", utc=True); return d.sort_index()[["open","high","low","close"]]
diario = {}
for nom, tk in esc["YF"].items():
    try: diario[nom] = esc["clean"](yf.download(tk, interval="1d", period="2y", progress=False, auto_adjust=False))
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
for nom, s_ in esc["CX"].items():
    try: diario[nom] = kuc_d(s_)
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
eD = []
for _, r in df.iterrows():
    d = diario.get(r.m)
    if d is None: eD.append(np.nan); continue
    e = pd.Series(esc["estado"](d), index=d.index.normalize())
    prev = e[e.index < r.t.normalize()]          # solo velas diarias ya cerradas antes de ese día
    eD.append(prev.iloc[-1] if len(prev) else np.nan)
df["diario"] = np.array(eD) * df.dir           # +1 a favor · −1 en contra · 0 sin dirección
df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
m = df.t.sort_values().iloc[len(df)//2]
def linea(et, x):
    y = x.r2.dropna(); a, b = x[x.t < m].r2.dropna(), x[x.t >= m].r2.dropna()
    print(f"{et:34s} {len(y):5d} N · gana {(y>0).mean()*100:4.0f}% · {y.mean():+.2f}R por op · total {y.sum():+5.0f}R · mitades {a.mean():+.2f} / {b.mean():+.2f}")
linea("todas", df)
linea("H1+H4 a favor (lo de ahora)", df[df.nH == 2])
linea("solo DIARIO a favor", df[df.diario == 1])
linea("DIARIO en contra", df[df.diario == -1])
linea("DIARIO + H1 + H4 a favor", df[(df.diario == 1) & (df.nH == 2)])
linea("H1+H4 a favor pero DIARIO en contra", df[(df.diario == -1) & (df.nH == 2)])
linea("DIARIO a favor + solo uno de H1/H4", df[(df.diario == 1) & (df.nH == 1)])
linea("DIARIO + al menos uno de H1/H4", df[(df.diario == 1) & (df.nH >= 1)])
linea("H1+H4 a favor y DIARIO NO en contra", df[(df.nH == 2) & (df.diario != -1)])
