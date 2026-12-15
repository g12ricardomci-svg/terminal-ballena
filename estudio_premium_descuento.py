# 💗💙 Premium y Descuento (idea del indicador Dynamic Premium & Discount Zones de AlgoNorth, CC BY-NC-SA) + gatillo 3m.
# Rango como el indicador (15m): último alto y bajo de swing (8 velas a cada lado), los bordes se estiran con el precio;
# equilibrio (EQ) = 50 % suavizado (media de media de 6). "Profundo" = más allá del 75 % del camino del EQ al borde (◆).
# Regla: 4h ALCISTA y una vela de 15m cierra en DESCUENTO PROFUNDO → se baja a 3m (≤ 20 velas de 3m, 1 hora):
#   vela verde de 3m cierra sobre el máximo de las 3 anteriores → COMPRA. SL bajo el mínimo hecho desde el ◆ (−0,05 ATR).
#   TP: 2R, 3R y "vuelta al EQ" del ◆. Venta al revés (4h bajista + premium profundo). Un ◆ por ciclo (como el indicador).
# Comparado con: sin filtro, 4h en contra, y entrar sin gatillo al cierre de la vela de 15m del ◆.
# Uso: python3 estudio_premium_descuento.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf
g = {"__file__": __file__.replace("estudio_premium_descuento.py", "estudio_masteryoel.py"), "__name__": "mod"}
exec(open(g["__file__"]).read().split("YF = {k")[0], g)
esc, atr, clean, sale, yf3, kuc3 = (g[k] for k in ("esc", "atr", "clean", "sale", "yf3", "kuc3"))
estado = esc["estado"]
SW, EQL, KD, HZ = 8, 6, 0.75, 20
def ph_pl(x, hi):
    n = len(x); out = np.full(n, np.nan)
    for i in range(2 * SW, n):
        c = i - SW; w = x[c - SW:i + 1]
        if (hi and x[c] == w.max()) or (not hi and x[c] == w.min()): out[i] = x[c]
    return out
def sale_tp(H, Lo, e, sl, tp, d_, j0, maxv=2000):
    R = (e - sl) * d_
    if R <= 0 or (tp - e) * d_ <= 0: return None
    for j in range(j0, min(len(H), j0 + maxv)):
        if (Lo[j] <= sl) if d_ > 0 else (H[j] >= sl): return -1
        if (H[j] >= tp) if d_ > 0 else (Lo[j] <= tp): return (tp - e) * d_ / R
    return None
def estudiar(nom, d, d1h, m3):
    H, Lo, C, O = d.high.values, d.low.values, d.close.values, d.open.values; A = atr(d).values; n = len(d)
    ph, pl = ph_pl(H, True), ph_pl(Lo, False)
    winLo = pd.Series(Lo).rolling(SW + 1).min().values; winHi = pd.Series(H).rolling(SW + 1).max().values
    d4 = d1h.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    e4 = pd.Series(estado(d4), index=d4.index).shift(1).reindex(d.index.floor("4h")).values
    rT = rB = np.nan; mid = np.full(n, np.nan); top = np.full(n, np.nan); bot = np.full(n, np.nan)
    for i in range(n):
        if not np.isnan(ph[i]):
            rT = ph[i]
            if not np.isnan(rB) and rB >= rT: rB = winLo[i]
        if not np.isnan(pl[i]):
            rB = pl[i]
            if not np.isnan(rT) and rT <= rB: rT = winHi[i]
        if not np.isnan(rT) and H[i] > rT: rT = H[i]
        if not np.isnan(rB) and Lo[i] < rB: rB = Lo[i]
        if not np.isnan(rT) and not np.isnan(rB) and rT > rB: top[i], bot[i], mid[i] = rT, rB, (rT + rB) / 2
    eq = pd.Series(mid).rolling(EQL).mean().rolling(EQL).mean().values
    eq = np.minimum(np.maximum(eq, bot), top)
    H3, L3, C3, O3 = m3.high.values, m3.low.values, m3.close.values, m3.open.values; ix3 = m3.index
    out = []; armado = True; ent = None; paso = pd.Timedelta(minutes=15)
    for i in range(n):
        if np.isnan(eq[i]) or np.isnan(A[i]): continue
        prem = C[i] >= eq[i]; hU, hD = top[i] - eq[i], eq[i] - bot[i]
        prof = min((C[i] - eq[i]) / hU if prem else (eq[i] - C[i]) / hD, 1.0) if (hU > 0 and hD > 0) else 0
        if not armado:
            bi, side, eqE = ent
            if ((Lo[i] <= eqE) if side == 1 else (H[i] >= eqE)) or i - bi >= HZ: armado = True
        if armado and prof >= KD:
            armado = False; side = 1 if prem else -1; ent = (i, side, eq[i])
            d_ = -side                                    # premium profundo → venta; descuento profundo → compra
            t4 = int(e4[i]) if not np.isnan(e4[i]) else 0
            # sin gatillo: entra al cierre de la vela de 15m, SL detrás del borde del rango
            sl0 = (bot[i] - 0.1 * A[i]) if d_ > 0 else (top[i] + 0.1 * A[i])
            fila = dict(m=nom, t=d.index[i], dir=d_, t4=t4, r2_15=sale(H, Lo, C[i], sl0, d_, i + 1, 2, 400),
                        rEQ_15=sale_tp(H, Lo, C[i], sl0, eq[i], d_, i + 1, 400), g3=False, r2=None, r3=None, rEQ=None)
            # gatillo 3m dentro de la hora siguiente al cierre de la vela del ◆
            t0 = d.index[i] + paso; j0 = ix3.searchsorted(t0); ext = None
            for j in range(max(j0, 3), min(len(C3), j0 + 20)):
                ext = (L3[j] if ext is None else min(ext, L3[j])) if d_ > 0 else (H3[j] if ext is None else max(ext, H3[j]))
                pr = H3[j - 3:j].max() if d_ > 0 else L3[j - 3:j].min()
                if (C3[j] > pr and C3[j] > O3[j]) if d_ > 0 else (C3[j] < pr and C3[j] < O3[j]):
                    lo_ = min(ext, Lo[i]) if d_ > 0 else max(ext, H[i])
                    sl = lo_ - d_ * 0.05 * A[i]
                    fila.update(g3=True, r2=sale(H3, L3, C3[j], sl, d_, j + 1, 2, 2000), r3=sale(H3, L3, C3[j], sl, d_, j + 1, 3, 2000),
                                rEQ=sale_tp(H3, L3, C3[j], sl, eq[i], d_, j + 1)); break
            if j0 < len(C3) and d.index[i] >= ix3[0]: out.append(fila)
    return out
filas = []
YF = {k: v for k, v in esc["YF"].items() if k != "DAX DE40"}
for nom, fuente, tk in [(n_, "yf", t) for n_, t in YF.items()] + [(n_, "cx", s) for n_, s in esc["CX"].items()]:
    try:
        if fuente == "yf":
            m3 = yf3(tk); d1h = clean(yf.download(tk, interval="1h", period="200d", progress=False, auto_adjust=False)).iloc[:-1]
            d15 = clean(yf.download(tk, interval="15m", period="60d", progress=False, auto_adjust=False)).iloc[:-1]
        else:
            m3 = kuc3(tk); d1h = esc["kuc"](tk, "1h", 4800).iloc[:-1]; d15 = esc["kuc"](tk, "15m", 5760).iloc[:-1]
        filas += estudiar(nom, d15, d1h, m3)
    except Exception as ex: print("ERR", nom, ex, file=sys.stderr)
df = pd.DataFrame(filas); df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
def ln(nombre, y, x):
    y = y.dropna()
    if len(y) == 0: return f"{nombre:<52} sin casos"
    m = x.t.sort_values().iloc[len(x) // 2]; k = y.name
    a, b = x[x.t < m][k].dropna().mean(), x[x.t >= m][k].dropna().mean()
    return f"{nombre:<52} n={len(y):4d} gana {(y>0).mean()*100:3.0f}%  {y.mean():+.2f}R/op  mitades {a:+.2f}/{b:+.2f}"
f4, c4 = df.t4 == df.dir, df.t4 == -df.dir
for nf, s in (("4h a favor", f4), ("4h en contra", c4), ("sin filtro", df.t4 > -9)):
    x = df[s]; print(f"\n=== ◆ zona profunda · {nf} · {len(x)} casos ===")
    print(ln("gatillo 3m · TP 2R", x[x.g3].r2, x[x.g3])); print(ln("gatillo 3m · TP 3R", x[x.g3].r3, x[x.g3]))
    print(ln("gatillo 3m · TP vuelta al EQ", x[x.g3].rEQ, x[x.g3]))
    print(ln("sin gatillo (cierre 15m, SL tras el borde) · TP 2R", x.r2_15, x)); print(ln("sin gatillo · TP vuelta al EQ", x.rEQ_15, x))
