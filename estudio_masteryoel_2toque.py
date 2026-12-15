# 🎯 MasterYoel · 2.º TOQUE + gatillo 3m (lo que pidió el usuario: entrar en el 2.º toque, no en el 3.º).
# Misma definición que escaner_masteryoel.py: 1.er toque = último bajo confirmado L1 (pivote de la temporalidad de la
# línea) → impulso ≥ 2 ATR con alto nuevo → el precio vuelve: zona del 2.º toque = 50 %–100 % del retroceso sin perder L1.
# Gatillo 3m: en ≤ 20 velas de 3m desde que entra a la zona, vela verde de 3m cierra sobre el máximo de las 3 anteriores.
# Se cancela si una vela de 3m cierra bajo L1. SL bajo el mínimo hecho desde la entrada a la zona. TP 2R y 3R. Venta al revés.
# Uso: python3 estudio_masteryoel_2toque.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf
g = {"__file__": __file__.replace("estudio_masteryoel_2toque.py", "estudio_masteryoel.py"), "__name__": "mod"}
exec(open(g["__file__"]).read().split("YF = {k")[0], g)
esc, atr, piv, mayor, clean, sale, yf3, kuc3 = (g[k] for k in ("esc", "atr", "piv", "mayor", "clean", "sale", "yf3", "kuc3"))
PIV = esc["PIV"]
def eventos(d, d1h):
    H, Lo, C = d.high.values, d.low.values, d.close.values; av = atr(d).values; eH1, eH4 = mayor(d, d1h)
    pl, ph = piv(Lo, False), piv(H, True); ev = []; L = {1: None, -1: None}
    for i in range(len(d)):
        if not np.isnan(pl[i]): L[1] = [pl[i], i - PIV, -np.inf, False]          # nivel, índice, extremo desde, usado
        if not np.isnan(ph[i]): L[-1] = [ph[i], i - PIV, np.inf, False]
        for d_ in (1, -1):
            s = L[d_]
            if s is None or s[3]: continue
            if i > s[1]:
                pass
            nivel, i1, ext, _ = s
            if (Lo[i] <= nivel) if d_ > 0 else (H[i] >= nivel): s[3] = True; continue
            imp = (ext - nivel) * d_
            if imp >= 2 * av[i] and ((Lo[i] <= ext - 0.5 * imp) if d_ > 0 else (H[i] >= ext + 0.5 * imp)):
                s[3] = True
                ev.append(dict(t=d.index[i], dir=d_, nivel=nivel, zona=ext - d_ * 0.5 * imp, av=av[i], h1=eH1[i] == d_, h4=eH4[i] == d_))
                continue
            s[2] = max(ext, H[i]) if d_ > 0 else min(ext, Lo[i])
    return ev
def gatillo(ev, m3, paso):
    H, Lo, C, O = m3.high.values, m3.low.values, m3.close.values, m3.open.values; ix = m3.index; out = []
    for e in ev:
        j0, j1 = ix.searchsorted(e["t"]), ix.searchsorted(e["t"] + paso); d_ = e["dir"]
        jt = next((j for j in range(j0, j1) if ((Lo[j] <= e["zona"]) if d_ > 0 else (H[j] >= e["zona"]))), None)
        if jt is None: continue
        ext = Lo[jt] if d_ > 0 else H[jt]; r = None
        for j in range(max(jt, 3), min(len(C), jt + 21)):
            ext = min(ext, Lo[j]) if d_ > 0 else max(ext, H[j])
            if (C[j] < e["nivel"]) if d_ > 0 else (C[j] > e["nivel"]): break
            pr = H[j-3:j].max() if d_ > 0 else Lo[j-3:j].min()
            if (C[j] > pr and C[j] > O[j]) if d_ > 0 else (C[j] < pr and C[j] < O[j]):
                sl = ext - d_ * 0.05 * e["av"]
                r = dict(r2=sale(H, Lo, C[j], sl, d_, j + 1, 2, 2000), r3=sale(H, Lo, C[j], sl, d_, j + 1, 3, 2000)); break
        if r: out.append({**e, **r})
    return out
filas = []
YF = {k: v for k, v in esc["YF"].items() if k != "DAX DE40"}
for nom, fuente, tk in [(n, "yf", t) for n, t in YF.items()] + [(n, "cx", s) for n, s in esc["CX"].items()]:
    try:
        if fuente == "yf":
            m3 = yf3(tk); d1h = clean(yf.download(tk, interval="1h", period="200d", progress=False, auto_adjust=False)).iloc[:-1]
            d15 = clean(yf.download(tk, interval="15m", period="60d", progress=False, auto_adjust=False)).iloc[:-1]
        else:
            m3 = kuc3(tk); d1h = esc["kuc"](tk, "1h", 4800).iloc[:-1]; d15 = esc["kuc"](tk, "15m", 5760).iloc[:-1]
        for tf, d, paso in (("15m", d15, pd.Timedelta(minutes=15)), ("1h", d1h, pd.Timedelta(hours=1))):
            ev = [e for e in eventos(d, d1h) if e["t"] >= m3.index[0]]
            for x in gatillo(ev, m3, paso): filas.append(dict(m=nom, tf=tf, **{k: x[k] for k in ("t", "dir", "h1", "h4", "r2", "r3")}))
    except Exception as ex: print("ERR", nom, ex, file=sys.stderr)
df = pd.DataFrame(filas); df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
for tf in ("15m", "1h"):
    x = df[df.tf == tf]; m = x.t.sort_values().iloc[len(x) // 2]; print(f"\n=== 2.º toque con línea en {tf} ===")
    for f, nf in ((x.h4, "4h a favor"), (x.h4 & x.h1, "H1 y 4h a favor"), (~x.h4, "4h NO a favor"), (x.h4 | True, "sin filtro")):
        s = x[f]
        for k in ("r2", "r3"):
            y = s[k].dropna(); a, b = s[s.t < m][k].dropna().mean(), s[s.t >= m][k].dropna().mean()
            print(f"[{nf:<16}] TP {k[1]}R  n={len(y):4d}  gana {(y>0).mean()*100:3.0f}%  {y.mean():+.2f}R/op  mitades {a:+.2f} / {b:+.2f}")
