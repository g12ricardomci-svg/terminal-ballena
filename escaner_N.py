# 🔎 Escáner EN VIVO de la N (la pelea), con la misma lógica que estudio_N_v3.py y el indicador "La pelea · N":
# estructura corregida · ruptura con cuerpo · filtro 4h a favor. Muestra las señales de las últimas 24 h y las N que están
# armadas ahora mismo esperando la ruptura. Solo lee precios (Yahoo y KuCoin). Uso: python3 escaner_N.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf
src = open(__file__.replace("escaner_N.py", "estudio_N_v3.py")).read()
src = src.split("\ntodas = []")[0].replace("    return ops\n", "    return ops, armC, armV, armCi, armVi, eH4[-1], C[-1], av[-1]\n")
src = src.replace('__file__.replace("estudio_N_v3.py", "escaner_3er_toque.py")', '__file__.replace("escaner_N.py", "escaner_3er_toque.py")')
g = {"__file__": __file__}; exec(src, g)
esc, estudiar = g["esc"], g["estudiar"]
ahora = pd.Timestamp.now(tz="UTC"); señales, armadas = [], []
def revisa(nom, d15, d1h):
    ops, armC, armV, armCi, armVi, e4, close, atr = estudiar(nom, d15, d1h)
    for o in ops:
        if ahora - o["t"] <= pd.Timedelta("24h") and o["cuerpo"] and not o["rapida"]:
            señales.append((o["t"], nom, o["dir"], o["h4"], o["h4c"]))
    for dir_, arm, ai in ((1, armC, armCi), (-1, armV, armVi)):
        if arm is not None:
            b, c, a = arm
            armadas.append((nom, dir_, b, c, close, atr, e4 == dir_, e4 == -dir_))
for nom, tk in esc["YF"].items():
    try:
        g15 = esc["clean"](yf.download(tk, interval="15m", period="10d", progress=False, auto_adjust=False)).iloc[:-1]
        g1h = esc["clean"](yf.download(tk, interval="1h", period="200d", progress=False, auto_adjust=False))
        revisa(nom, g15, g1h)
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
for nom, s_ in esc["CX"].items():
    try: revisa(nom, esc["kuc"](s_, "15m", 960).iloc[:-1], esc["kuc"](s_, "1h", 4800))
    except Exception as e: print("ERR", nom, e, file=sys.stderr)
print(f"Escaneo {ahora:%Y-%m-%d %H:%M} UTC · 15m · {len(esc['YF']) + len(esc['CX'])} mercados")
print("\n── Señales de N (últimas 24 h, ruptura con cuerpo) ──")
for t, nom, d, h4, h4c in sorted(señales):
    tipo = "✅ REAL (4h a favor)" if h4 else "🪤 trampa (4h en contra)" if h4c else "⚪ 4h sin dirección"
    print(f"  {t:%m-%d %H:%M} UTC  {nom:10s} {'🟢 COMPRA' if d > 0 else '🔴 VENTA '}  {tipo}")
print("\n── N armadas ahora (esperando que una vela cierre más allá de B) ──")
for nom, d, b, c, close, atr, fav, con in armadas:
    sl = c - d * 0.1 * atr; R = abs(b - sl)
    tipo = "✅ 4h a favor" if fav else "🪤 4h en contra" if con else "⚪ 4h sin dirección"
    print(f"  {nom:10s} {'🟢 compra si cierra SOBRE' if d > 0 else '🔴 venta si cierra BAJO'} {b:.5g} · SL {sl:.5g} · TP≈{b + d*2*R:.5g} · precio {close:.5g} ({abs(b-close)/atr:.1f} ATR) · {tipo}")
