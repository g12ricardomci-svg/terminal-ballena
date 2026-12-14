# 🔎 Escáner del 3.er toque en la línea de tendencia (misma lógica que tradingview/emas_30_50_100.pine, video 5).
# Uso: python3 escaner_3er_toque.py   (solo cripto: python3 escaner_3er_toque.py cx). Solo lee precios, no opera.
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf, ccxt
PIV, TOL, SLM, L = 5, 0.3, 1.0, (30, 50, 100)
YF = {"NAS100": "NQ=F", "US30": "YM=F", "SP500": "ES=F", "Oro XAU": "GC=F", "Plata": "SI=F", "Petróleo": "CL=F",
      "EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X", "USD/JPY": "USDJPY=X", "AUD/USD": "AUDUSD=X", "USD/CAD": "USDCAD=X",
      "GBP/JPY": "GBPJPY=X", "EUR/JPY": "EURJPY=X", "DAX DE40": "^GDAXI"}
CX = {"Bitcoin": "BTC/USDT", "Ethereum": "ETH/USDT", "Solana": "SOL/USDT", "XRP": "XRP/USDT"}
kc = ccxt.kucoin({"enableRateLimit": True, "timeout": 20000})

def clean(d):
    if isinstance(d.columns, pd.MultiIndex): d.columns = d.columns.get_level_values(0)
    d = d.rename(columns=str.lower)[["open", "high", "low", "close"]].astype(float).dropna()
    d.index = pd.to_datetime(d.index, utc=True); return d
import requests
def kuc(s, tf, n):
    tipo = {"15m": "15min", "1h": "1hour"}[tf]; sec = {"15m": 900, "1h": 3600}[tf]
    fin = int(pd.Timestamp.now(tz="UTC").timestamp()); ini = fin - n*sec; rows = []
    while fin > ini:
        r = requests.get("https://api.kucoin.com/api/v1/market/candles", params={"type": tipo, "symbol": s.replace("/", "-"), "startAt": max(ini, fin-1500*sec), "endAt": fin}, timeout=20).json()["data"]
        if not r: break
        rows += r; fin = int(r[-1][0]) - 1
    d = pd.DataFrame(rows, columns=["t","open","close","high","low","v","a"]).drop_duplicates("t")
    d.index = pd.to_datetime(d.t.astype(int), unit="s", utc=True); d = d.sort_index()
    return d[["open","high","low","close"]].astype(float)
def _kuc_viejo(s, tf, n):
    out, t = [], None
    ms = {"15m": 9e5, "1h": 3.6e6}[tf]; since = int(pd.Timestamp.now(tz="UTC").timestamp()*1000 - n*ms)
    while True:
        r = kc.fetch_ohlcv(s, tf, since=since, limit=1500)
        if not r: break
        out += r; since = r[-1][0] + 1
        if len(r) < 2 or r[-1][0] > pd.Timestamp.now(tz="UTC").timestamp()*1000 - ms: break
    d = pd.DataFrame(out, columns=["t","open","high","low","close","v"]).drop_duplicates("t")
    d.index = pd.to_datetime(d.t, unit="ms", utc=True); return d[["open","high","low","close"]]
def atr(d, n=14):
    tr = pd.concat([d.high-d.low, (d.high-d.close.shift()).abs(), (d.low-d.close.shift()).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1/n, adjust=False).mean()
def medias(d):
    a = atr(d); w = (1.5 - (a / a.rolling(100).mean()).fillna(1)).clip(0, 1)
    return [w*d.close.ewm(span=n, adjust=False).mean() + (1-w)*d.close.rolling(n).mean() for n in L]
def estado(d):
    m1, m2, m3 = medias(d)
    return np.where((m1>m2)&(m2>m3), 1, np.where((m1<m2)&(m2<m3), -1, 0))
def mayor(d15, d1h):
    d4 = d1h.resample("4h", offset="0h").agg({"open":"first","high":"max","low":"min","close":"last"}).dropna()
    res = {}
    for nom, d, f in (("H1", d1h, "1h"), ("H4", d4, "4h")):
        e = pd.Series(estado(d), index=d.index)
        # valor de la vela anterior ya cerrada, aplicado a todas las velas de 15m de la vela en curso
        e_prev = e.shift(1); key = d15.index.floor(f) if f == "1h" else d15.index.floor("4h")
        res[nom] = e_prev.reindex(key).values
    return res["H1"], res["H4"]
def piv(x, hi):
    n = len(x); out = np.full(n, np.nan)
    for i in range(2*PIV, n):
        c = i - PIV; w = x[c-PIV:i+1]
        if (hi and x[c] == w.max() and (w == x[c]).sum() == 1) or (not hi and x[c] == w.min() and (w == x[c]).sum() == 1):
            out[i] = x[c]
    return out
def escanear(nombre, d, d1h):
    H, Lo, C, O = d.high.values, d.low.values, d.close.values, d.open.values
    av = atr(d).values; eH1, eH4 = mayor(d, d1h)
    phL, plL = piv(H, True), piv(Lo, False)
    a1=ai1=a2=ai2=b1=bi1=b2=bi2=np.nan; hImp=hImpI=lImp=lImpI=np.nan
    usA = usB = True; entA = entB = False; sen = []; ult = None
    for i in range(len(d)):
        ok = lambda s: eH1[i] == s and eH4[i] == s
        vA = a2+(a2-a1)/(ai2-ai1)*(i-PIV-ai2) if not np.isnan(a1) and ai2 != ai1 else np.nan
        vB = b2+(b2-b1)/(bi2-bi1)*(i-PIV-bi2) if not np.isnan(b1) and bi2 != bi1 else np.nan
        plA = np.nan if (not np.isnan(plL[i]) and entA and not np.isnan(vA) and abs(plL[i]-vA) <= (TOL+.5)*av[i]) else plL[i]
        phB = np.nan if (not np.isnan(phL[i]) and entB and not np.isnan(vB) and abs(phL[i]-vB) <= (TOL+.5)*av[i]) else phL[i]
        if not np.isnan(plL[i]) and np.isnan(plA): lImp, lImpI = plL[i], i-PIV
        if not np.isnan(phL[i]) and np.isnan(phB): hImp, hImpI = phL[i], i-PIV
        if not np.isnan(plA):
            a1, ai1, a2, ai2 = a2, ai2, plA, i-PIV; lImp, lImpI = plA, i-PIV
            usA = not (a2 > a1); entA = False
        if not np.isnan(phB):
            b1, bi1, b2, bi2 = b2, bi2, phB, i-PIV; hImp, hImpI = phB, i-PIV
            usB = not (b2 < b1); entB = False
        lA = a2+(a2-a1)/(ai2-ai1)*(i-ai2) if (not usA and ai2 != ai1) else np.nan
        lB = b2+(b2-b1)/(bi2-bi1)*(i-bi2) if (not usB and bi2 != bi1) else np.nan
        estA = estB = None
        if not np.isnan(lA):
            if C[i] < lA - TOL*av[i]: usA = True
            elif hImpI > ai2 and Lo[i] <= lA+TOL*av[i] and C[i] > lA and C[i] > O[i] and ok(1):
                usA = True; entA = True; imp = hImp - a2
                sen.append(dict(m=nombre, t=d.index[i], dir="🟢 COMPRA", E=C[i], SL=lA-SLM*av[i], TP1=hImp, F61=C[i]+.618*imp, F100=C[i]+imp))
            else: estA = (lA, hImpI > ai2)
        if not np.isnan(lB):
            if C[i] > lB + TOL*av[i]: usB = True
            elif lImpI > bi2 and H[i] >= lB-TOL*av[i] and C[i] < lB and C[i] < O[i] and ok(-1):
                usB = True; entB = True; imp = b2 - lImp
                sen.append(dict(m=nombre, t=d.index[i], dir="🔴 VENTA", E=C[i], SL=lB+SLM*av[i], TP1=lImp, F61=C[i]-.618*imp, F100=C[i]-imp))
            else: estB = (lB, lImpI > bi2)
    i = len(d)-1
    ult = dict(m=nombre, precio=C[i], atr=av[i], H1=eH1[i], H4=eH4[i], A=estA, B=estB, t=d.index[i])
    return sen, ult

todas, estados = [], []
for nom, tk in ({} if "cx" in sys.argv else YF).items():
    try:
        d15 = clean(yf.download(tk, interval="15m", period="60d", progress=False, auto_adjust=False))
        d1h = clean(yf.download(tk, interval="1h", period="200d", progress=False, auto_adjust=False))
        d15 = d15.iloc[:-1]  # solo velas cerradas
        s, u = escanear(nom, d15, d1h); todas += s; estados.append(u)
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
for nom, s_ in CX.items():
    try:
        d15 = kuc(s_, "15m", 4000).iloc[:-1]; d1h = kuc(s_, "1h", 4800)
        s, u = escanear(nom, d15, d1h); todas += s; estados.append(u)
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
ahora = pd.Timestamp.now(tz="UTC"); print("AHORA UTC", ahora)
print("\n== SEÑALES 3.er TOQUE (últimas 24 h) ==")
for s in sorted(todas, key=lambda x: x["t"]):
    if ahora - s["t"] < pd.Timedelta(hours=24):
        print({k: (round(v, 5) if isinstance(v, float) else v) for k, v in s.items()}, "hace", ahora - s["t"])
print("\n== ESTADO AHORA ==")
for u in estados:
    f = lambda x: None if x is None else (round(x[0], 5), "esperando 3.er toque" if x[1] else "esperando impulso")
    dA = None if u["A"] is None else round((u["precio"]-u["A"][0])/u["atr"], 2)
    dB = None if u["B"] is None else round((u["B"][0]-u["precio"])/u["atr"], 2)
    print(u["m"], "| precio", round(u["precio"], 5), "| H1", u["H1"], "H4", u["H4"], "| alcista", f(u["A"]), "dist ATR", dA, "| bajista", f(u["B"]), "dist ATR", dB, "| última vela", u["t"])
