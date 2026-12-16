# 🎯 Escáner EN VIVO tipo MasterYoel · 2.º TOQUE de la línea de tendencia + gatillo en 3 minutos (idea del usuario).
# Tendencia: medias 30/50/100 del 4h (vela anterior cerrada). Medido: el 4h solo gana más que H1+4h (estudio_masteryoel_2toque.py).
# 2.º toque (alcista): 1.er toque = último bajo confirmado (pivote de 15m) L1 → impulso hace un alto nuevo H → el precio
#   vuelve a bajar hacia la línea que sale de L1: zona del 2.º toque = entre el 50 % y el 100 % del retroceso, sin perder L1.
#   Gatillo 3m: vela verde de 3m cierra sobre el máximo de las 3 velas de 3m anteriores. SL bajo el mínimo del toque. Bajista al revés.
# Solo lee precios (Yahoo y KuCoin), no opera. Uso: python3 escaner_masteryoel.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf, requests
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
import segundo_toque as st
src = open(__file__.replace("escaner_masteryoel.py", "escaner_3er_toque.py")).read().split("def escanear")[0]
esc = {}; exec(src, esc)
clean, atr, piv, estado = esc["clean"], esc["atr"], esc["piv"], esc["estado"]
esc["YF"].pop("Oro XAU", None); esc["CX"]["Oro XAU"] = "PAXG/USDT"      # ⚡ Oro al instante (GC=F llega 10 min tarde)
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
            d15 = clean(yf.download(tk, interval="15m", period="30d", progress=False, auto_adjust=False))
            m3 = st.velas_3m({"yf": tk}); d15 = st.completar_15m(d15, {"yf": tk})   # ⚡ al instante (índices)
        else:
            d1h = esc["kuc"](tk, "1h", 4800); d15 = esc["kuc"](tk, "15m", 2000); m3 = st.velas_3m({"ccxt": tk})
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
            # 🎯 MISMAS reglas que la jefa (segundo_toque.py): gatillo de 3m solo en la 1.ª hora tras tocar la zona,
            # solo el primero, y con datos frescos por el reloj real (nada de entradas tardías).
            ahora = pd.Timestamp.now(tz="UTC")
            atraso = (ahora - (m3.index[-1] + pd.Timedelta(minutes=3))).total_seconds() / 60
            c15 = d15[d15.index + pd.Timedelta(minutes=15) <= ahora]
            s_ = st.senal_ultima(c15, m3, d1h[d1h.index + pd.Timedelta(hours=1) <= ahora], recientes=2, ahora=ahora)
            a_ = st.armado(c15, d_, len(c15) - 1)
            if atraso > st.FRESCO_MIN:
                e["estado"] = f"⚠️ datos con {atraso:.0f} min de atraso: no sirve para entrar (míralo en tu gráfico)"
            elif s_:
                d2, sl2, tp2, x2 = s_
                e["estado"] = (f"🎯 GATILLO 2.º TOQUE AHORA ({pd.Timestamp(x2['t_gatillo']).tz_convert('America/Bogota'):%H:%M} "
                               f"Colombia) · E {x2['e']:.5g} · SL {sl2:.5g} · TP2R {x2['tp2']:.5g} · TP3R {tp2:.5g}")
            elif a_ is not None and (ahora - c15.index[a_[4]]) > pd.Timedelta(hours=1, minutes=15):
                e["estado"] = (f"⌛ tocó la zona a las {c15.index[a_[4]].tz_convert('America/Bogota'):%H:%M} Colombia: "
                               "pasó la hora del gatillo, este 2.º toque ya venció (no entrar)")
            else:
                e["estado"] = "👀 EN ZONA DEL 2.º TOQUE: esperar gatillo en 3m (la jefa avisa al momento)"
        filas.append(e)
    except Exception as ex: print("ERR", nom, ex, file=sys.stderr)
print("AHORA UTC", pd.Timestamp.now(tz="UTC"))
for f in filas: print(f)
