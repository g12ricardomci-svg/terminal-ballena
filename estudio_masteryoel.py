# 🎯 Estrategia tipo MasterYoel (Yoel Montes): LÍNEA DE TENDENCIA + 3.er TOQUE en temporalidad mayor, GATILLO en 3 minutos.
# La línea y el toque se marcan en 15m o en 1h (misma lógica que escaner_3er_toque.py). Filtro: tendencia del 4h (y H1).
# Cuando el precio toca la línea (3.er toque) se baja a 3m:
#   gatillo 3m (compra): una vela verde de 3m cierra sobre el máximo de las 3 velas de 3m anteriores y sobre la línea,
#   en ≤ 20 velas de 3m (1 hora) desde el toque. Se cancela si una vela de 3m cierra bajo la línea − 0,3 ATR.
#   SL: bajo el mínimo hecho desde el toque (−0,05 ATR de la temporalidad de la línea) · TP 2R y 3R. Venta al revés.
# Comparado con la entrada "normal" del escáner (cierre de la vela de 15m/1h a favor tras tocar la línea, SL línea − 1 ATR).
# Datos reales: Yahoo 1m (últimos ~30 días, agrupado a 3m) y KuCoin 3min (60 días). Uso: python3 estudio_masteryoel.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf, requests
src = open(__file__.replace("estudio_masteryoel.py", "escaner_3er_toque.py")).read().split("def escanear")[0]
esc = {}; exec(src, esc)
atr, piv, mayor, clean = esc["atr"], esc["piv"], esc["mayor"], esc["clean"]
TOL, SLM, PIV = esc["TOL"], esc["SLM"], esc["PIV"]
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}

def kuc3(s, dias=60):
    fin = int(pd.Timestamp.now(tz="UTC").timestamp()); ini = fin - dias * 86400; rows = []
    while fin > ini:
        r = requests.get("https://api.kucoin.com/api/v1/market/candles", params={"type": "3min", "symbol": s.replace("/", "-"),
                         "startAt": max(ini, fin - 1500 * 180), "endAt": fin}, timeout=20).json()["data"]
        if not r: break
        rows += r; fin = int(r[-1][0]) - 1
    d = pd.DataFrame(rows, columns=["t", "open", "close", "high", "low", "v", "a"]).drop_duplicates("t")
    d.index = pd.to_datetime(d.t.astype(int), unit="s", utc=True); return d.sort_index()[["open", "high", "low", "close"]].astype(float)
def yf3(tk):
    hoy = pd.Timestamp.now(tz="UTC").normalize() + pd.Timedelta(days=1); partes = []
    for k in range(4):
        fin = hoy - pd.Timedelta(days=7 * k); ini = fin - pd.Timedelta(days=7)
        try: partes.append(clean(yf.download(tk, interval="1m", start=ini.strftime("%Y-%m-%d"), end=fin.strftime("%Y-%m-%d"), progress=False, auto_adjust=False)))
        except Exception: pass
    d = pd.concat(partes).sort_index(); d = d[~d.index.duplicated()]
    return d.resample("3min").agg(AGG).dropna()

def sale(H, Lo, e, sl, d_, j0, k, maxv):
    R = (e - sl) * d_
    if R <= 0: return None
    for j in range(j0, min(len(H), j0 + maxv)):
        if (Lo[j] <= sl) if d_ > 0 else (H[j] >= sl): return -1
        if (H[j] >= e + k * R) if d_ > 0 else (Lo[j] <= e - k * R): return k
    return None

def toques(d, d1h, tf):
    """Eventos de 3.er toque en la línea de tendencia (misma construcción que escaner_3er_toque)."""
    H, Lo, C, O = d.high.values, d.low.values, d.close.values, d.open.values
    av = atr(d).values; eH1, eH4 = mayor(d, d1h); phL, plL = piv(H, True), piv(Lo, False)
    a1 = ai1 = a2 = ai2 = b1 = bi1 = b2 = bi2 = np.nan; hImpI = lImpI = np.nan; usA = usB = True; ev = []
    for i in range(len(d)):
        if not np.isnan(plL[i]):
            a1, ai1, a2, ai2 = a2, ai2, plL[i], i - PIV; lImpI = i - PIV; usA = not (a2 > a1)
        if not np.isnan(phL[i]):
            b1, bi1, b2, bi2 = b2, bi2, phL[i], i - PIV; hImpI = i - PIV; usB = not (b2 < b1)
        lA = a2 + (a2 - a1) / (ai2 - ai1) * (i - ai2) if (not usA and ai2 != ai1) else np.nan
        lB = b2 + (b2 - b1) / (bi2 - bi1) * (i - bi2) if (not usB and bi2 != bi1) else np.nan
        if not np.isnan(lA):
            if hImpI > ai2 and Lo[i] <= lA + TOL * av[i]:
                usA = True; normal = C[i] > lA and C[i] > O[i]
                ev.append(dict(i=i, t=d.index[i], dir=1, linea=lA, pend=(a2 - a1) / (ai2 - ai1), av=av[i], h1=eH1[i], h4=eH4[i], normal=normal,
                               rN=sale(H, Lo, C[i], lA - SLM * av[i], 1, i + 1, 2, 300) if normal else None))
            elif C[i] < lA - TOL * av[i]: usA = True
        if not np.isnan(lB):
            if lImpI > bi2 and H[i] >= lB - TOL * av[i]:
                usB = True; normal = C[i] < lB and C[i] < O[i]
                ev.append(dict(i=i, t=d.index[i], dir=-1, linea=lB, pend=(b2 - b1) / (bi2 - bi1), av=av[i], h1=eH1[i], h4=eH4[i], normal=normal,
                               rN=sale(H, Lo, C[i], lB + SLM * av[i], -1, i + 1, 2, 300) if normal else None))
            elif C[i] > lB + TOL * av[i]: usB = True
    return ev

def gatillo3(ev, m3, paso):
    """Baja a 3m dentro de la vela del toque y busca el gatillo."""
    H, Lo, C, O = m3.high.values, m3.low.values, m3.close.values, m3.open.values; ix = m3.index
    out = []
    for e in ev:
        t0 = e["t"]; j0 = ix.searchsorted(t0); j1 = ix.searchsorted(t0 + paso)
        if j0 >= len(ix) or j1 - j0 < 2: continue
        d_, A = e["dir"], e["av"]
        linea = lambda j: e["linea"] + e["pend"] * (ix[j] - t0) / paso   # la línea sigue inclinada
        jt = next((j for j in range(j0, j1) if ((Lo[j] <= linea(j) + TOL * A) if d_ > 0 else (H[j] >= linea(j) - TOL * A))), None)
        if jt is None: continue
        ext = Lo[jt] if d_ > 0 else H[jt]; r = None
        for j in range(jt + 1, min(len(C), jt + 21)):
            ext = min(ext, Lo[j]) if d_ > 0 else max(ext, H[j])
            if (C[j] < linea(j) - TOL * A) if d_ > 0 else (C[j] > linea(j) + TOL * A): break
            if j - 3 < 0: continue
            prev = H[j - 3:j].max() if d_ > 0 else Lo[j - 3:j].min()
            if ((C[j] > prev and C[j] > O[j] and C[j] > linea(j)) if d_ > 0 else (C[j] < prev and C[j] < O[j] and C[j] < linea(j))):
                sl = ext - d_ * 0.05 * A
                r = dict(r2=sale(H, Lo, C[j], sl, d_, j + 1, 2, 2000), r3=sale(H, Lo, C[j], sl, d_, j + 1, 3, 2000),
                         riesgoATR=abs(C[j] - sl) / A); break
        if r: out.append({**e, **r})
    return out

YF = {k: v for k, v in esc["YF"].items() if k != "DAX DE40"}
filas = []
mercados = [(n, "yf", tk) for n, tk in YF.items()] + [(n, "cx", s) for n, s in esc["CX"].items()]
for nom, fuente, tk in mercados:
    try:
        if fuente == "yf":
            m3 = yf3(tk); d1h = clean(yf.download(tk, interval="1h", period="200d", progress=False, auto_adjust=False)).iloc[:-1]
            d15 = clean(yf.download(tk, interval="15m", period="60d", progress=False, auto_adjust=False)).iloc[:-1]
        else:
            m3 = kuc3(tk); d1h = esc["kuc"](tk, "1h", 4800).iloc[:-1]; d15 = esc["kuc"](tk, "15m", 5760).iloc[:-1]
        for tf, d, paso in (("15m", d15, pd.Timedelta(minutes=15)), ("1h", d1h, pd.Timedelta(hours=1))):
            ev = [e for e in toques(d, d1h, tf) if e["t"] >= m3.index[0]]
            g = {e["i"]: e for e in gatillo3(ev, m3, paso)}
            for e in ev:
                x = g.get(e["i"], {})
                filas.append(dict(m=nom, tf=tf, t=e["t"], dir=e["dir"], h1=e["h1"] == e["dir"], h4=e["h4"] == e["dir"],
                                  normal=e["normal"], rN=e["rN"], g3=bool(x), r2=x.get("r2"), r3=x.get("r3"), riesgoATR=x.get("riesgoATR")))
        print("ok", nom, len(m3), "velas 3m desde", m3.index[0].date(), file=sys.stderr)
    except Exception as ex: print("ERR", nom, ex, file=sys.stderr)
df = pd.DataFrame(filas); df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
def linea(nombre, y):
    y = y.dropna()
    return f"{nombre:<46} n={len(y):4d}  gana {0 if len(y)==0 else (y>0).mean()*100:3.0f}%  {0 if len(y)==0 else y.mean():+.2f}R/op  total {y.sum():+.0f}R"
for tf in ("15m", "1h"):
    x = df[df.tf == tf]; print(f"\n=== Línea en {tf} · {len(x)} toques ===")
    for filt, nomf in ((x.h4, "4h a favor"), (x.h4 & x.h1, "H1 y 4h a favor"), (~x.h4, "4h NO a favor"), (x.h4 | True, "sin filtro")):
        s = x[filt]
        print(linea(f"[{nomf}] entrada normal (cierre {tf})", s[s.normal].rN))
        print(linea(f"[{nomf}] gatillo 3m · TP 2R", s[s.g3].r2))
        print(linea(f"[{nomf}] gatillo 3m · TP 3R", s[s.g3].r3))
