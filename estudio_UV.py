# 📊 Estudio de los patrones U y V (pedido del usuario), con datos reales de 15m (Yahoo 60 días + KuCoin), 18 mercados.
# V de compra: caída fuerte y rápida (≥ VCAE ATR en ≤ 10 velas) hasta un bajo confirmado → una vela VERDE cierra por encima
#   de la MITAD de la caída (en ≤ 10 velas) → compra · SL bajo la punta de la V · se cancela si rompe la punta.
# U de compra: viene bajando (≥ 1 ATR por encima de la base) → BASE de UL velas en un rango ≤ 2 ATR con el bajo en el
#   medio (redondeada) → una vela rompe el techo de la base con cuerpo → compra · SL bajo la base.
# Venta: lo mismo al revés (Λ y U invertida). TP 2R y 3R. Se mide con el 4h a favor / en contra. Uso: python3 estudio_UV.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf
src = open(__file__.replace("estudio_UV.py", "escaner_3er_toque.py")).read().split("todas, estados = [], []")[0]
esc = {}; exec(src, esc)
PV, VCAE, UL = 3, 2.0, 10   # U: base de 10 velas en ≤ 2 ATR, viniendo de ≥ 1 ATR más lejos (la versión estricta daba solo 27 casos)
def sale(H, Lo, e, sl, dir_, j0, k):
    R = (e - sl) * dir_
    if R <= 0: return None
    for j in range(j0, min(len(H), j0 + 300)):
        if (Lo[j] <= sl) if dir_ > 0 else (H[j] >= sl): return -1
        if (H[j] >= e + k * R) if dir_ > 0 else (Lo[j] <= e - k * R): return k
    return None
def estudiar(nombre, d, d1h):
    H, Lo, C, O = d.high.values, d.low.values, d.close.values, d.open.values
    av = esc["atr"](d).values; n = len(d); esc["PIV"] = PV
    eH1, eH4 = esc["mayor"](d, d1h)
    ph, pl = esc["piv"](H, True), esc["piv"](Lo, False); ops = []
    def anota(pat, i, dir_, sl):
        rng = H[i] - Lo[i]
        ops.append(dict(m=nombre, t=d.index[i], pat=pat, dir=dir_, h4=eH4[i] == dir_, h4c=eH4[i] == -dir_, h1=eH1[i] == dir_,
                        R_atr=(C[i] - sl) * dir_ / av[i], cuerpo=rng > 0 and abs(C[i] - O[i]) >= 0.5 * rng,
                        r2=sale(H, Lo, C[i], sl, dir_, i + 1, 2), r3=sale(H, Lo, C[i], sl, dir_, i + 1, 3)))
    armV = []      # V armadas: (dir, punta, nivel mitad, índice de la punta)
    finU = {1: -999, -1: -999}
    for i in range(30, n):
        # ── V: al confirmarse un bajo (alto) con caída (subida) fuerte y rápida
        for dir_, piv in ((1, pl), (-1, ph)):
            if not np.isnan(piv[i]):
                p = i - PV
                if dir_ > 0:
                    w = H[max(p - 10, 0):p]; ext = w.max() if len(w) else np.nan; tam = ext - Lo[p]
                else:
                    w = Lo[max(p - 10, 0):p]; ext = w.min() if len(w) else np.nan; tam = H[p] - ext
                if tam >= VCAE * av[p]:
                    punta = Lo[p] if dir_ > 0 else H[p]
                    armV.append((dir_, punta, punta + dir_ * 0.5 * tam, p))
        quedan = []
        for dir_, punta, mitad, p in armV:
            if i - p > 10 or (Lo[i] < punta if dir_ > 0 else H[i] > punta): continue
            if (C[i] > mitad and C[i] > O[i]) if dir_ > 0 else (C[i] < mitad and C[i] < O[i]):
                if i > p + PV - 1: anota("V", i, dir_, punta - dir_ * 0.1 * av[i])
                continue
            quedan.append((dir_, punta, mitad, p))
        armV = quedan
        # ── U: base plana y redondeada después de venir bajando (subiendo), y ruptura con cuerpo
        b0, b1 = i - UL, i - 1
        bH, bL = H[b0:i].max(), Lo[b0:i].min()
        if bH - bL <= 2.0 * av[i]:
            for dir_ in (1, -1):
                if i - finU[dir_] < UL: continue
                antes = H[i - 30:b0].max() if dir_ > 0 else Lo[i - 30:b0].min()
                vino = (antes >= bH + 1.0 * av[i]) if dir_ > 0 else (antes <= bL - 1.0 * av[i])
                kx = int(np.argmin(Lo[b0:i])) if dir_ > 0 else int(np.argmax(H[b0:i]))
                redonda = 2 <= kx <= UL - 3
                techo = bH if dir_ > 0 else bL
                rompe = (C[i] > techo and C[i - 1] <= techo) if dir_ > 0 else (C[i] < techo and C[i - 1] >= techo)
                rng = H[i] - Lo[i]
                cuerpo = rng > 0 and abs(C[i] - O[i]) >= 0.5 * rng and (C[i] - O[i]) * dir_ > 0
                if vino and redonda and rompe and cuerpo:
                    anota("U", i, dir_, (bL if dir_ > 0 else bH) - dir_ * 0.1 * av[i]); finU[dir_] = i
    return ops
if __name__ == "__main__":
    todas = []
    for nom, tk in esc["YF"].items():
        try:
            d15 = esc["clean"](yf.download(tk, interval="15m", period="60d", progress=False, auto_adjust=False)).iloc[:-1]
            d1h = esc["clean"](yf.download(tk, interval="1h", period="200d", progress=False, auto_adjust=False))
            todas += estudiar(nom, d15, d1h)
        except Exception as e: print("ERR", nom, e, file=sys.stderr)
    for nom, s_ in esc["CX"].items():
        try: todas += estudiar(nom, esc["kuc"](s_, "15m", 5760).iloc[:-1], esc["kuc"](s_, "1h", 4800))
        except Exception as e: print("ERR", nom, e, file=sys.stderr)
    df = pd.DataFrame(todas); df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
    m = df.t.sort_values().iloc[len(df) // 2]
    def linea(et, x, k="r2"):
        y = x[k].dropna()
        if not len(y): return
        a, b = x[x.t < m][k].dropna().mean(), x[x.t >= m][k].dropna().mean()
        print(f"  {et:34s} {len(y):5d} · gana {(y>0).mean()*100:4.0f}% · {y.mean():+.2f}R · total {y.sum():+5.0f}R · mitades {a:+.2f}/{b:+.2f}")
    print("Desde", df.t.min(), "hasta", df.t.max())
    for pat in ("V", "U"):
        x = df[df.pat == pat]; print(f"\n{pat}")
        linea("todas (2R)", x); linea("4h a favor (2R)", x[x.h4]); linea("4h en contra (2R)", x[x.h4c])
        linea("4h a favor (3R)", x[x.h4], "r3"); linea("4h + H1 a favor (2R)", x[x.h4 & x.h1])
        linea("compras con 4h", x[x.h4 & (x.dir > 0)]); linea("ventas con 4h", x[x.h4 & (x.dir < 0)])
