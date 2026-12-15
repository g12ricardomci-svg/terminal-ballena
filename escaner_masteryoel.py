# 🎯 Escáner EN VIVO tipo MasterYoel · 2.º TOQUE de la línea de tendencia + gatillo en 3 minutos (idea del usuario).
# Tendencia: medias 30/50/100 del 4h (vela anterior cerrada). Medido: el 4h solo gana más que H1+4h (estudio_masteryoel_2toque.py).
# 2.º toque (alcista): 1.er toque = último bajo confirmado (pivote de 15m) L1 → impulso hace un alto nuevo H → el precio
#   vuelve a bajar hacia la línea que sale de L1: zona del 2.º toque = entre el 50 % y el 100 % del retroceso, sin perder L1.
#   Gatillo 3m: vela verde de 3m cierra sobre el máximo de las 3 velas de 3m anteriores. SL bajo el mínimo del toque. Bajista al revés.
# Solo lee precios (Yahoo y KuCoin), no opera. Uso: python3 escaner_masteryoel.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf, requests
src = open(__file__.replace("escaner_masteryoel.py", "escaner_3er_toque.py")).read().split("def escanear")[0]
esc = {}; exec(src, esc)
clean, atr, piv, estado = esc["clean"], esc["atr"], esc["piv"], esc["estado"]
def m3_yf(tk): return clean(yf.download(tk, interval="1m", period="2d", progress=False, auto_adjust=False)).resample("3min").agg({"open":"first","high":"max","low":"min","close":"last"}).dropna()
def m3_cx(s):
    r = requests.get("https://api.kucoin.com/api/v1/market/candles", params={"type": "3min", "symbol": s.replace("/", "-")}, timeout=20).json()["data"]
    d = pd.DataFrame(r, columns=["t","open","close","high","low","v","a"]); d.index = pd.to_datetime(d.t.astype(int), unit="s", utc=True)
    return d.sort_index()[["open","high","low","close"]].astype(float)
def tend(d1h):
    d4 = d1h.resample("4h").agg({"open":"first","high":"max","low":"min","close":"last"}).dropna()
    return int(estado(d1h.iloc[:-1])[-1]), int(estado(d4.iloc[:-1])[-1])
filas = []
for nom, fuente, tk in [(n, "yf", t) for n, t in esc["YF"].items()] + [(n, "cx", s) for n, s in esc["CX"].items()]:
    try:
        if fuente == "yf":
            d1h = clean(yf.download(tk, interval="1h", period="200d", progress=False, auto_adjust=False))
            d15 = clean(yf.download(tk, interval="15m", period="30d", progress=False, auto_adjust=False)); m3 = m3_yf(tk)
        else:
            d1h = esc["kuc"](tk, "1h", 4800); d15 = esc["kuc"](tk, "15m", 2000); m3 = m3_cx(tk)
        h1, h4 = tend(d1h); P = d15.close.iloc[-1]; A = atr(d15.iloc[:-1]).iloc[-1]
        if h4 == 0:
            filas.append(dict(m=nom, tend="—", estado=f"sin tendencia clara (1h {h1:+d} · 4h {h4:+d})", P=P)); continue
        d_ = h4; c = d15.iloc[:-1]; H, Lo = c.high.values, c.low.values
        pv = piv(Lo, False) if d_ > 0 else piv(H, True)
        idx = np.where(~np.isnan(pv))[0]
        if len(idx) == 0: continue
        i1 = idx[-1] - esc["PIV"]; L1 = Lo[i1] if d_ > 0 else H[i1]
        tras = c.iloc[i1:]; ext = tras.high.max() if d_ > 0 else tras.low.min()
        imp = (ext - L1) * d_; ret = (ext - P) * d_ / imp if imp > 0 else np.nan
        e = dict(m=nom, tend="🟢 alcista" if d_ > 0 else "🔴 bajista", P=P, L1=L1, extremo=ext, impulsoATR=round(imp / A, 1), retroceso=f"{ret*100:.0f}%" if ret == ret else "—")
        if imp < 2 * A: e["estado"] = "impulso todavía pequeño: esperar"
        elif (P - L1) * d_ <= 0: e["estado"] = "perdió el 1.er toque: la línea se rompió"
        elif ret < 0.5: e["estado"] = f"aún lejos del 2.º toque (zona {ext - d_*0.5*imp:.5g} a {L1:.5g})"
        else:
            # gatillo 3m en las últimas 10 velas de 3m
            H3, L3, C3, O3 = m3.high.values, m3.low.values, m3.close.values, m3.open.values; g = None
            for j in range(len(C3) - 10, len(C3)):
                pr = H3[j-3:j].max() if d_ > 0 else L3[j-3:j].min()
                if (C3[j] > pr and C3[j] > O3[j]) if d_ > 0 else (C3[j] < pr and C3[j] < O3[j]): g = j
            if g is not None:
                sl = (L3[g-10:g+1].min() if d_ > 0 else H3[g-10:g+1].max())
                e["estado"] = f"🎯 EN ZONA DEL 2.º TOQUE + GATILLO 3m ({m3.index[g]:%H:%M} UTC) · E {C3[g]:.5g} · SL {sl:.5g} · TP2R {C3[g] + 2*(C3[g]-sl):.5g}"
            else: e["estado"] = "👀 EN ZONA DEL 2.º TOQUE: esperar gatillo en 3m"
        filas.append(e)
    except Exception as ex: print("ERR", nom, ex, file=sys.stderr)
print("AHORA UTC", pd.Timestamp.now(tz="UTC"))
for f in filas: print(f)
