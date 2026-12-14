# ⏱️ ¿Con qué temporalidad acierta más la N? (pedido del usuario: "pruébala con todas").
# A cada N real ya medida (estudio_N_trampa_resultados.csv) se le añade el orden de las medias 30/50/100 (misma mezcla
# EMA/SMA) de la última vela YA CERRADA en 15m, 30m, 1h, 2h, 4h, diario y semanal. Se mide el resultado a 2R con cada filtro.
# Uso: python3 estudio_N_temporalidades.py
import warnings, sys, itertools; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf, requests
src = open(__file__.replace("estudio_N_temporalidades.py", "escaner_3er_toque.py")).read().split("todas, estados = [], []")[0]
esc = {}; exec(src, esc)
df = pd.read_csv(__file__.replace("estudio_N_temporalidades.py", "estudio_N_trampa_resultados.csv"), parse_dates=["t"])
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}
def kuc_d(s):
    r = requests.get("https://api.kucoin.com/api/v1/market/candles", params={"type": "1day", "symbol": s.replace("/", "-")}, timeout=20).json()["data"]
    d = pd.DataFrame(r, columns=["t","open","close","high","low","v","a"]).astype(float)
    d.index = pd.to_datetime(d.t.astype(int), unit="s", utc=True); return d.sort_index()[["open","high","low","close"]]
def estados(d15, d1h, dd):
    tfs = {"15m": (d15, "15min"), "30m": (d15.resample("30min").agg(AGG).dropna(), "30min"), "1h": (d1h, "1h"),
           "2h": (d1h.resample("2h").agg(AGG).dropna(), "2h"), "4h": (d1h.resample("4h").agg(AGG).dropna(), "4h"),
           "D": (dd, "1D"), "W": (dd.resample("W-MON", label="left", closed="left").agg(AGG).dropna(), "7D")}
    out = {}
    for k, (d, per) in tfs.items():
        e = pd.Series(esc["estado"](d), index=d.index + pd.Timedelta(per))   # indexado por la hora de CIERRE
        out[k] = e[~e.index.duplicated()].sort_index()
    return out
datos = {}
for nom, tk in esc["YF"].items():
    try:
        g = lambda i, p: esc["clean"](yf.download(tk, interval=i, period=p, progress=False, auto_adjust=False))
        datos[nom] = estados(g("15m", "60d"), g("1h", "700d"), g("1d", "3y"))
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
for nom, s_ in esc["CX"].items():
    try: datos[nom] = estados(esc["kuc"](s_, "15m", 5760), esc["kuc"](s_, "1h", 8000), kuc_d(s_))
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
TFS = ["15m", "30m", "1h", "2h", "4h", "D", "W"]
for k in TFS:
    v = []
    for _, r in df.iterrows():
        e = datos.get(r.m, {}).get(k)
        x = e.asof(r.t + pd.Timedelta("15min")) if e is not None else np.nan   # la N se decide al cierre de su vela de 15m
        v.append(x * r.dir if pd.notna(x) else np.nan)
    df[k] = v
df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
m = df.t.sort_values().iloc[len(df)//2]
filas = []
def mide(et, x):
    y = x.r2.dropna()
    if len(y) < 60: return
    a, b = x[x.t < m].r2.dropna().mean(), x[x.t >= m].r2.dropna().mean()
    filas.append((et, len(y), (y > 0).mean() * 100, y.mean(), y.sum(), a, b))
mide("sin filtro", df)
for k in TFS: mide(f"{k} a favor", df[df[k] == 1])
for k in TFS: mide(f"{k} en contra", df[df[k] == -1])
for n in (2, 3):
    for c in itertools.combinations(TFS, n):
        mide(" + ".join(c), df[(df[list(c)] == 1).all(axis=1)])
for c in itertools.combinations(TFS, 2):
    mide(f"{c[0]}+{c[1]} y D no en contra", df[(df[list(c)] == 1).all(axis=1) & (df.D != -1)])
t = pd.DataFrame(filas, columns=["filtro", "N", "gana%", "R_op", "R_total", "mitad1", "mitad2"])
t["estable"] = (t.mitad1 > 0) & (t.mitad2 > 0)
pd.set_option("display.width", 200)
print("── cada temporalidad sola ──"); print(t[t.filtro.str.endswith(("a favor", "en contra")) | (t.filtro == "sin filtro")].round(2).to_string(index=False))
print("\n── las 15 mejores combinaciones estables (positivas en las dos mitades, ≥ 60 N) ──")
print(t[t.estable & ~t.filtro.str.endswith(("a favor", "en contra"))].sort_values("R_op", ascending=False).head(15).round(2).to_string(index=False))
