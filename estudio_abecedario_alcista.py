# 🐂 Abecedario en TEMPORADAS ALCISTAS (pedido del usuario): ¿qué letras sirven para COMPRAR cuando el mercado sube?
# Usa las señales de la prueba larga en 1h (estudio_abecedario_1h_resultados.csv, ≈ 2 años, 18 mercados) y marca cada día:
#  · "temporada alcista" (mirando atrás y adelante, solo para estudiar): el precio subió ≥ +X % en los 60 días alrededor.
#  · "diario alcista" (sí se puede usar en vivo): medias 30/50/100 del DIARIO en orden alcista (vela diaria anterior).
# Uso: python3 estudio_abecedario_alcista.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf, requests
src = open(__file__.replace("estudio_abecedario_alcista.py", "escaner_3er_toque.py")).read().split("todas, estados = [], []")[0]
esc = {}; exec(src, esc)
df = pd.read_csv(__file__.replace("estudio_abecedario_alcista.py", "estudio_abecedario_1h_resultados.csv"), parse_dates=["t"])
def kuc_d(s):
    r = requests.get("https://api.kucoin.com/api/v1/market/candles", params={"type": "1day", "symbol": s.replace("/", "-")}, timeout=20).json()["data"]
    d = pd.DataFrame(r, columns=["t","open","close","high","low","v","a"]).astype(float)
    d.index = pd.to_datetime(d.t.astype(int), unit="s", utc=True); return d.sort_index()[["open","high","low","close"]]
dia = {}
for nom, tk in esc["YF"].items():
    try: dia[nom] = esc["clean"](yf.download(tk, interval="1d", period="5y", progress=False, auto_adjust=False))
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
for nom, s_ in esc["CX"].items():
    try: dia[nom] = kuc_d(s_)
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
temp, dtend = [], []
for _, r in df.iterrows():
    d = dia.get(r.m)
    if d is None: temp.append(np.nan); dtend.append(np.nan); continue
    c = d.close; idx = c.index.normalize(); dd = r.t.normalize()
    pos = idx.searchsorted(dd)
    a, b = max(pos - 30, 0), min(pos + 30, len(c) - 1)
    temp.append(c.iloc[b] / c.iloc[a] - 1 if b > a else np.nan)
    e = pd.Series(esc["estado"](d), index=idx); prev = e[idx < dd]
    dtend.append(prev.iloc[-1] if len(prev) else np.nan)
df["cambio60"] = temp; df["diario"] = dtend
# umbral por mercado: el tercio de días más alcista de cada mercado (así sirve igual para forex y para cripto)
df["alcista"] = df.groupby("m").cambio60.transform(lambda x: x >= x.quantile(2/3))
df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
def tabla(x, et):
    print(f"\n── {et} ──")
    m = x.t.sort_values().iloc[len(x) // 2]
    for (let, d_), g in x.groupby(["letra", "dir"]):
        y = g.r2.dropna()
        if len(y) < 30: continue
        a, b = g[g.t < m].r2.dropna().mean(), g[g.t >= m].r2.dropna().mean()
        print(f"  {let} {'COMPRA' if d_ > 0 else 'VENTA '} {len(y):5d} · gana {(y>0).mean()*100:4.0f}% · {y.mean():+.2f}R (2R) · 3R {g.r3.dropna().mean():+.2f}R · mitades {a:+.2f}/{b:+.2f} {'✅' if a > 0 and b > 0 else ''}")
tabla(df[df.alcista], "Temporadas alcistas (el tercio más alcista de cada mercado)")
tabla(df[df.alcista & (df.tend == 1)], "Temporadas alcistas + 4h alcista")
tabla(df[df.diario == 1], "DIARIO alcista (se puede usar en vivo)")
tabla(df[(df.diario == 1) & (df.tend == 1)], "DIARIO alcista + 4h alcista")
