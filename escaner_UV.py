# 🔎 Escáner EN VIVO de los patrones U y V (misma lógica que estudio_UV.py), 15m, 18 mercados.
# Muestra las señales de las últimas 6 h con el 4h a favor (las únicas con ventaja medida) y las que van en contra.
# Solo lee precios (Yahoo y KuCoin). Uso: python3 escaner_UV.py
import warnings, sys; warnings.filterwarnings("ignore")
import pandas as pd, yfinance as yf
g = {"__file__": __file__.replace("escaner_UV.py", "estudio_UV.py"), "__name__": "estudio_UV"}
exec(open(g["__file__"]).read(), g)
esc, estudiar = g["esc"], g["estudiar"]
ahora = pd.Timestamp.now(tz="UTC"); filas = []
def revisa(nom, d15, d1h):
    for o in estudiar(nom, d15, d1h):
        if ahora - o["t"] <= pd.Timedelta("6h"):
            c = d15.loc[o["t"], "close"]; sl = c - o["dir"] * o["R_atr"] * esc["atr"](d15).loc[o["t"]]
            filas.append((o["t"], nom, o["pat"], o["dir"], c, sl, c + o["dir"] * 2 * abs(c - sl), o["h4"], o["h4c"], o["r2"]))
for nom, tk in esc["YF"].items():
    try: revisa(nom, esc["clean"](yf.download(tk, interval="15m", period="10d", progress=False, auto_adjust=False)).iloc[:-1],
                esc["clean"](yf.download(tk, interval="1h", period="200d", progress=False, auto_adjust=False)))
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
for nom, s_ in esc["CX"].items():
    try: revisa(nom, esc["kuc"](s_, "15m", 960).iloc[:-1], esc["kuc"](s_, "1h", 4800))
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
print(f"Escaneo U/V {ahora:%Y-%m-%d %H:%M} UTC · señales de las últimas 6 h")
for t, nom, pat, d, e, sl, tp, h4, h4c, r in sorted(filas):
    tipo = "✅ 4h a favor" if h4 else "🪤 4h en contra" if h4c else "⚪ 4h sin dirección"
    est = "✅ ya tocó TP" if r == 2 else "❌ ya tocó SL" if r == -1 else "⏳ en curso"
    print(f"  {t:%H:%M} UTC {nom:10s} {pat} {'🟢 COMPRA' if d > 0 else '🔴 VENTA '} E {e:.5g} · SL {sl:.5g} · TP {tp:.5g} · {tipo} · {est}")
