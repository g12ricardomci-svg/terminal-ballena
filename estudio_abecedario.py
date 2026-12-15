# 🔤 Código ABECEDARIO (idea del usuario): cada "letra" del gráfico se usa SOLO en la tendencia (4h) donde es efectiva.
# Este estudio mide las letras nuevas W, M y L con datos reales de 15m (Yahoo 60 días + KuCoin) en 18 mercados, y junta
# todo con N (estudio_N_v3) y U/V (estudio_UV) en una tabla: letra × compra/venta × tendencia del 4h (alcista/bajista/lateral).
# W: dos bajos parecidos (≤ 0,5 ATR) con un alto en medio (≥ 1,5 ATR) → cierre con cuerpo sobre ese alto → compra. M al revés.
# L: subida/caída fuerte (≥ 3 ATR en ≤ 10 velas) → base de 8 velas en ≤ 1,5 ATR → rompe la base A FAVOR del impulso con cuerpo.
# SL: detrás del doble suelo/techo o de la base · TP 2R y 3R. Uso: python3 estudio_abecedario.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf
src = open(__file__.replace("estudio_abecedario.py", "escaner_3er_toque.py")).read().split("todas, estados = [], []")[0]
esc = {}; exec(src, esc)
PV, LB = 3, 8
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
    def cuerpo(i, dir_):
        r = H[i] - Lo[i]; return r > 0 and abs(C[i] - O[i]) >= 0.5 * r and (C[i] - O[i]) * dir_ > 0
    def anota(let, i, dir_, sl):
        ops.append(dict(m=nombre, t=d.index[i], letra=let, dir=dir_, tend=int(eH4[i]), r2=sale(H, Lo, C[i], sl, dir_, i + 1, 2), r3=sale(H, Lo, C[i], sl, dir_, i + 1, 3)))
    altos, bajos = [], []; armW = armM = None; finL = {1: -999, -1: -999}
    for i in range(30, n):
        if not np.isnan(ph[i]): altos.append((i - PV, H[i - PV]))
        if not np.isnan(pl[i]): bajos.append((i - PV, Lo[i - PV]))
        # ── W: al confirmarse un bajo, mira el bajo anterior y el alto entre los dos
        if not np.isnan(pl[i]) and len(bajos) >= 2:
            (i1, l1), (i2, l2) = bajos[-2], bajos[-1]
            mid = [a for a in altos if i1 < a[0] < i2]
            if mid and i2 - i1 <= 60:
                hm = max(x[1] for x in mid)
                if abs(l2 - l1) <= 0.5 * av[i] and hm - max(l1, l2) >= 1.5 * av[i] and not (C[i2 + 1:i + 1] > hm).any():
                    armW = (hm, min(l1, l2), i)
        if not np.isnan(ph[i]) and len(altos) >= 2:
            (i1, h1), (i2, h2) = altos[-2], altos[-1]
            mid = [b for b in bajos if i1 < b[0] < i2]
            if mid and i2 - i1 <= 60:
                lm = min(x[1] for x in mid)
                if abs(h2 - h1) <= 0.5 * av[i] and min(h1, h2) - lm >= 1.5 * av[i] and not (C[i2 + 1:i + 1] < lm).any():
                    armM = (lm, max(h1, h2), i)
        if armW:
            hm, piso, i0 = armW
            if C[i] < piso or i - i0 > 30: armW = None
            elif i > i0 and C[i] > hm and C[i - 1] <= hm:
                if cuerpo(i, 1): anota("W", i, 1, piso - 0.1 * av[i])
                armW = None
        if armM:
            lm, techo, i0 = armM
            if C[i] > techo or i - i0 > 30: armM = None
            elif i > i0 and C[i] < lm and C[i - 1] >= lm:
                if cuerpo(i, -1): anota("M", i, -1, techo + 0.1 * av[i])
                armM = None
        # ── L: impulso fuerte, base corta y ruptura a favor del impulso
        b0 = i - LB
        bH, bL = H[b0:i].max(), Lo[b0:i].min()
        if bH - bL <= 1.5 * av[i]:
            for dir_ in (1, -1):
                if i - finL[dir_] < LB: continue
                w0 = b0 - 10
                imp = (H[b0 - 1] - Lo[w0:b0].min()) if dir_ > 0 else (H[w0:b0].max() - Lo[b0 - 1])
                if imp >= 3 * av[i]:
                    nivel = bH if dir_ > 0 else bL
                    if ((C[i] > nivel and C[i - 1] <= nivel) if dir_ > 0 else (C[i] < nivel and C[i - 1] >= nivel)) and cuerpo(i, dir_):
                        anota("L", i, dir_, (bL if dir_ > 0 else bH) - dir_ * 0.1 * av[i]); finL[dir_] = i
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
    nuevas = pd.DataFrame(todas)
    # N (estudio_N_v3: ruptura con cuerpo, sin V rápida) y U/V (estudio_UV)
    nN = pd.read_csv(__file__.replace("estudio_abecedario.py", "estudio_N_v3_resultados.csv"), parse_dates=["t"])
    nN = nN[nN.cuerpo & ~nN.rapida]
    nN = pd.DataFrame(dict(m=nN.m, t=nN.t, letra="N", dir=nN.dir, tend=np.where(nN.h4, nN.dir, np.where(nN.h4c, -nN.dir, 0)), r2=nN.r2, r3=nN.r3))
    uv = pd.read_csv(__file__.replace("estudio_abecedario.py", "estudio_UV_resultados.csv"), parse_dates=["t"])
    uv = pd.DataFrame(dict(m=uv.m, t=uv.t, letra=uv.pat, dir=uv.dir, tend=np.where(uv.h4, uv.dir, np.where(uv.h4c, -uv.dir, 0)), r2=uv.r2, r3=uv.r3))
    df = pd.concat([nuevas, nN, uv], ignore_index=True)
    df["t"] = pd.to_datetime(df.t, utc=True)
    df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
    m = df.t.sort_values().iloc[len(df) // 2]
    filas = []
    for (let, d_, te), x in df.groupby(["letra", "dir", "tend"]):
        for k in ("r2", "r3"):
            y = x[k].dropna()
            if len(y) < 30: continue
            a, b = x[x.t < m][k].dropna().mean(), x[x.t >= m][k].dropna().mean()
            filas.append(dict(letra=let, lado="COMPRA" if d_ > 0 else "VENTA", tendencia_4h={1: "alcista", -1: "bajista", 0: "lateral"}[te],
                              obj=k[1] + "R", n=len(y), gana=round((y > 0).mean() * 100, 1), R_op=round(y.mean(), 2), total=round(y.sum()),
                              mitad1=round(a, 2), mitad2=round(b, 2), estable=bool(a > 0 and b > 0)))
    t = pd.DataFrame(filas).sort_values(["letra", "lado", "tendencia_4h", "obj"])
    t.to_csv(__file__.replace(".py", "_tabla.csv"), index=False)
    pd.set_option("display.width", 220); pd.set_option("display.max_rows", 200)
    print(t[t.obj == "2R"].to_string(index=False))
    print("\n── GANADORAS (estables en las dos mitades, ≥ 30 casos), ordenadas por R por operación ──")
    print(t[t.estable].sort_values("R_op", ascending=False).to_string(index=False))
