# 🕧 ¿Gana operar la "apertura de media hora más fuerte"? (idea del indicador Opening Price Strength de AlgoNorth, CC BY-NC-SA)
# 1) Cada media hora del día (hora de Nueva York) tiene su precio de apertura P. Prueba igual que el indicador: ventana de 6 h,
#    "aguantó" = el precio se quedó de un lado y ninguna vela cerró de vuelta al otro lado.
# 2) Cada día se escoge la apertura que MÁS aguantó en los días ANTERIORES (≥ 10 días de prueba), sin mirar al futuro.
# 3) Operación: P se imprime → el precio se va a un lado ≥ 1 ATR → vuelve a tocar P (± 0,15 ATR) sin cerrar al otro lado →
#    vela a favor cierra → ENTRADA. SL = P ∓ 0,3 ATR (al otro lado de la apertura). TP 2R y 3R. Solo dentro de las 6 h. 1 por día.
# Comparado con: la apertura de las 09:30 fija, y cualquier apertura (para ver si escoger la "más fuerte" ayuda).
# Filtro: tendencia del 4h (medias 30/50/100, vela anterior cerrada). Uso: python3 estudio_apertura_media_hora.py
import warnings, sys; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf, requests
src = open(__file__.replace("estudio_apertura_media_hora.py", "escaner_3er_toque.py")).read().split("def escanear")[0]
esc = {}; exec(src, esc)
clean, atr, estado = esc["clean"], esc["atr"], esc["estado"]
NY = "America/New_York"
def kuc(s, tipo, seg, dias):
    fin = int(pd.Timestamp.now(tz="UTC").timestamp()); ini = fin - dias * 86400; rows = []
    while fin > ini:
        r = requests.get("https://api.kucoin.com/api/v1/market/candles", params={"type": tipo, "symbol": s.replace("/", "-"), "startAt": max(ini, fin - 1500 * seg), "endAt": fin}, timeout=20).json()["data"]
        if not r: break
        rows += r; fin = int(r[-1][0]) - 1
    d = pd.DataFrame(rows, columns=["t", "open", "close", "high", "low", "v", "a"]).drop_duplicates("t")
    d.index = pd.to_datetime(d.t.astype(int), unit="s", utc=True); return d.sort_index()[["open", "high", "low", "close"]].astype(float)
def sale(H, Lo, e, sl, d_, j0, k, maxv=400):
    R = (e - sl) * d_
    if R <= 0: return None
    for j in range(j0, min(len(H), j0 + maxv)):
        if (Lo[j] <= sl) if d_ > 0 else (H[j] >= sl): return -1
        if (H[j] >= e + k * R) if d_ > 0 else (Lo[j] <= e - k * R): return k
    return None
def estudiar(nom, d, d1h, tf_min):
    win = int(6 * 60 / tf_min)
    H, Lo, C, O = d.high.values, d.low.values, d.close.values, d.open.values; av = atr(d).values
    loc = d.index.tz_convert(NY); slot = (loc.hour * 2 + (loc.minute >= 30)).values; dia = loc.date
    d4 = d1h.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    e4 = pd.Series(estado(d4), index=d4.index).shift(1).reindex(d.index.floor("4h")).values
    # aperturas: primera vela de cada media hora de cada día
    prints = [i for i in range(1, len(d)) if (slot[i] != slot[i - 1] or dia[i] != dia[i - 1])]
    held = {s: [] for s in range(48)}          # (día, aguantó) por apertura, en orden
    out = []
    dias = sorted(set(dia)); hechoDia = {}
    for i in prints:
        s, P = slot[i], O[i]; fin = min(len(d), i + win); A = av[i]
        if np.isnan(A): continue
        # ── prueba "aguantó" (como el indicador): lado = primer cierre a un lado; rompe si cierra al otro lado
        sd, brk = 0, False
        for j in range(i, fin):
            if sd == 0: sd = 1 if C[j] > P else -1 if C[j] < P else 0
            elif (sd == 1 and C[j] < P) or (sd == -1 and C[j] > P): brk = True; break
        res = None if sd == 0 else (not brk)
        # ── ranking con días ANTERIORES
        def tasa(x): 
            v = [h for (dd, h) in held[x] if dd < dia[i]]; return (np.mean(v), len(v)) if v else (np.nan, 0)
        cand = {x: tasa(x) for x in range(48)}
        val = {x: r for x, (r, n) in cand.items() if n >= 10}
        mejor = max(val, key=val.get) if val else None
        tasaS, nS = cand[s]
        # ── operación de rebote en P
        op = None
        sd2, ext = 0, None
        for j in range(i, fin):
            if sd2 == 0:
                sd2 = 1 if C[j] > P else -1 if C[j] < P else 0; ext = C[j]; continue
            if (C[j] - P) * sd2 < 0: break                                 # cerró al otro lado: se acabó
            ext = max(ext, H[j]) if sd2 > 0 else min(ext, Lo[j])
            if (ext - P) * sd2 >= 1.0 * A:
                toca = (Lo[j] <= P + 0.15 * A) if sd2 > 0 else (H[j] >= P - 0.15 * A)
                if toca and (C[j] - O[j]) * sd2 > 0 and (C[j] - P) * sd2 > 0 and j + 1 < len(d):
                    sl = P - sd2 * 0.3 * A
                    op = dict(dir=sd2, r2=sale(H, Lo, C[j], sl, sd2, j + 1, 2), r3=sale(H, Lo, C[j], sl, sd2, j + 1, 3), j=j); break
        if op:
            out.append(dict(m=nom, tf=f"{tf_min}m", t=d.index[op["j"]], dia=dia[i], slot=s, dir=op["dir"], es_mejor=(s == mejor),
                            es_0930=(s == 19), tasa=tasaS, n=nS, t4=int(e4[i]) if not np.isnan(e4[i]) else 0, r2=op["r2"], r3=op["r3"], aguanto=res))
        if res is not None: held[s].append((dia[i], res))
    return out
filas = []
for nom, tk in esc["YF"].items():
    try:
        d1h = clean(yf.download(tk, interval="1h", period="200d", progress=False, auto_adjust=False))
        for tf, itv in ((15, "15m"), (5, "5m")):
            d = clean(yf.download(tk, interval=itv, period="60d", progress=False, auto_adjust=False)).iloc[:-1]
            filas += estudiar(nom, d, d1h, tf)
    except Exception as ex: print("ERR", nom, ex, file=sys.stderr)
for nom, s_ in esc["CX"].items():
    try:
        d1h = esc["kuc"](s_, "1h", 6000)
        filas += estudiar(nom, kuc(s_, "15min", 900, 180).iloc[:-1], d1h, 15)
        filas += estudiar(nom, kuc(s_, "5min", 300, 60).iloc[:-1], d1h, 5)
    except Exception as ex: print("ERR", nom, ex, file=sys.stderr)
df = pd.DataFrame(filas); df.to_csv(__file__.replace(".py", "_resultados.csv"), index=False)
def ln(nombre, x):
    y2, y3 = x.r2.dropna(), x.r3.dropna()
    if len(y2) == 0: return f"{nombre:<44} sin casos"
    m = x.t.sort_values().iloc[len(x) // 2]; a, b = x[x.t < m].r2.dropna().mean(), x[x.t >= m].r2.dropna().mean()
    return f"{nombre:<44} n={len(y2):5d} gana {(y2>0).mean()*100:3.0f}%  2R {y2.mean():+.2f}  3R {y3.mean():+.2f}  mitades {a:+.2f}/{b:+.2f}"
for tf in ("15m", "5m"):
    x = df[df.tf == tf]; f4 = x.t4 == x.dir; c4 = x.t4 == -x.dir
    print(f"\n===== Rebote en la apertura de media hora · {tf} =====")
    for nombre, s in (("La MÁS FUERTE del día", x.es_mejor), ("Apertura 09:30 NY", x.es_0930), ("Cualquier apertura", x.slot >= 0)):
        print(ln(nombre, x[s])); print(ln("   + 4h a favor", x[s & f4])); print(ln("   + 4h en contra", x[s & c4]))
    print("\n  ¿Escoger la que más aguantó ayuda? Por tasa pasada de aguantar (cualquier apertura, 4h a favor):")
    for lo, hi in ((0, .5), (.5, .6), (.6, .7), (.7, 1.01)):
        print(ln(f"   tasa pasada {int(lo*100)}–{int(min(hi,1)*100)}%", x[f4 & (x.tasa >= lo) & (x.tasa < hi) & (x.n >= 10)]))
