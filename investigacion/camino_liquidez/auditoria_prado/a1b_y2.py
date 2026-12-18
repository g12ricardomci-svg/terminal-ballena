"""Auditoria Prado (independiente): rehace etiquetas Y1/Y2/Y3 y variables clave desde el 1m,
con datos CORTADOS en el instante para las variables, y zonas con mapa_liquidez.analizar sobre 1H
remuestreado por mi (pandas). No importa codigo de Aronson (salvo leer sus tablas para comparar)."""
import sys, pickle, math
import numpy as np, pandas as pd
sys.path.insert(1, "/home/user/terminal-ballena")
import mapa_liquidez as ML
ML.clave_dia = lambda idx, conv: (idx + pd.Timedelta(hours=2)).date   # corte 22:00 UTC (preregistro)

CAM = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/camino"
OUT = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad/camino_auditoria"
MERC = sys.argv[1:] or ["EURUSD", "USDJPY", "GBPAUD", "USDZAR", "BTCUSDT", "EURCHF"]
NPER = 60
rng = np.random.default_rng(777)


def paso(m, cprev):
    if m in ("BTCUSDT", "ETHUSDT"):
        x = 0.01 * cprev; e = math.floor(math.log10(x))
        c = np.array([1, 2, 5, 10]) * 10.0 ** e
        return float(c[np.argmin(np.abs(np.log(c) - math.log(x)))])
    if m in ("USDMXN", "USDZAR"): return 0.10
    if m in ("USDNOK", "USDSEK"): return 0.05
    if "JPY" in m: return 0.50
    return 0.0050


def ema_last(x, k):
    a = 2 / (k + 1); y = x[0]
    for v in x[1:]:
        y = a * v + (1 - a) * y
    return y


filas = []
for m in MERC:
    z = np.load(f"{CAM}/trabajo/m1/{m}.npz"); t, o, h, l, c = (z[k] for k in "tohlc")
    X = pickle.load(open(f"{CAM}/trabajo/inst/{m}.pkl", "rb"))["X"]
    fecha = pd.to_datetime((X["T"].values + 60) * 60, unit="s")
    ex = np.nonzero((fecha >= "2023-01-02") & ((X.Y2_A.values != -9) | (X.Y2_B.values != -9)))[0]
    va = np.nonzero((fecha >= "2019-01-02") & (fecha < "2022-12-22"))[0]
    sel = np.r_[rng.choice(ex, NPER, replace=False), rng.choice(va, 10, replace=False)]
    hid = t // 60
    uh = np.unique(hid)                                   # velas 1H existentes
    for q in sel:
        r = X.iloc[q]
        T0 = int(r["T"]); P0 = r.P0; atr = r.atr; ZA = r.ZA; ZB = r.ZB
        cierre = T0 + 60
        # ---------- datos cortados: solo minutos < cierre
        k1 = np.searchsorted(t, cierre, "left")
        f = {"mkt": m, "T": T0, "fecha": str(pd.Timestamp(cierre * 60, unit="s"))}
        # 1H propias desde 1m cortado (ultimos ~400 dias)
        k0 = np.searchsorted(t, cierre - 400 * 1440, "left")
        idx = pd.to_datetime(t[k0:k1] * 60, unit="s", utc=True)
        d1 = pd.DataFrame({"o": o[k0:k1], "h": h[k0:k1], "l": l[k0:k1], "c": c[k0:k1]}, index=idx)
        H1 = d1.resample("1h").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
        f["P0_ok"] = abs(H1.c.iloc[-1] - P0) < 1e-12
        # diarias con corte 22:00
        dk = (H1.index + pd.Timedelta(hours=2)).date
        D = H1.groupby(dk).agg(h=("h", "max"), l=("l", "min"), c=("c", "last"), o=("o", "first"))
        Dc = D.iloc[:-1]                                  # dias completos
        pc = Dc.c.shift(1)
        tr = pd.concat([Dc.h - Dc.l, (Dc.h - pc).abs(), (Dc.l - pc).abs()], axis=1).max(axis=1)
        atr_mio = tr.iloc[-14:].mean()
        f["atr_ok"] = abs(atr_mio - atr) <= 1e-9 * atr
        C1 = H1.c.values; Hh = H1.h.values; Ll = H1.l.values; Oo = H1.o.values
        chk = {}
        chk["mom1"] = (C1[-1] - C1[-2]) / atr_mio
        chk["mom4"] = (C1[-1] - C1[-5]) / atr_mio
        chk["mom24"] = (C1[-1] - C1[-25]) / atr_mio
        chk["compresion"] = (Hh[-24:].max() - Ll[-24:].min()) / atr_mio
        rg = Hh[-1] - Ll[-1]
        chk["vela_cuerpo"] = (C1[-1] - Oo[-1]) / rg if rg > 0 else 0.0
        hoy = D.iloc[-1]
        chk["pos_dia"] = (P0 - hoy.l) / (hoy.h - hoy.l) if hoy.h > hoy.l else 0.5
        chk["hora"] = (cierre // 60) % 24
        tr1 = np.maximum.reduce([Hh[1:] - Ll[1:], np.abs(Hh[1:] - C1[:-1]), np.abs(Ll[1:] - C1[:-1])])
        chk["vol1H"] = tr1[-14:].mean() / tr1[-100:].mean()
        chk["volD"] = atr_mio / tr.iloc[-100:].mean()
        chk["tend1D_20"] = (P0 - ema_last(Dc.c.values, 20)) / atr_mio   # aprox: EMA desde 400 dias
        for v, val in chk.items():
            ref = r[v]
            tol = 2e-3 if v == "tend1D_20" else 1e-6
            f[v + "_ok"] = bool(abs(val - ref) <= tol * max(1, abs(ref)))
            if not f[v + "_ok"]:
                f[v + "_dif"] = f"{val:.6g} vs {ref:.6g}"
        # ---------- zonas con mapa_liquidez.analizar sobre mis 1H cortadas (ultimos 200 dias)
        df = H1[H1.index >= H1.index[-1] - pd.Timedelta(days=200)]
        ahora = pd.Timestamp(cierre * 60, unit="s", tz="UTC")
        ref = ML.analizar(df, "1h", "utc", ahora, paso(m, Dc.c.iloc[-1]))
        arr = [zz for zz in ref["arriba"] if zz["tipos"] != ["redondo"]]
        abj = [zz for zz in ref["abajo"] if zz["tipos"] != ["redondo"]]
        f["ZA_ok"] = bool(arr) and abs(arr[0]["precio"] - ZA) <= 1e-9 * ZA
        f["ZB_ok"] = bool(abj) and abs(abj[0]["precio"] - ZB) <= 1e-9 * ZB
        if not (f["ZA_ok"] and f["ZB_ok"]):
            f["Z_dif"] = f"{arr[0]['precio'] if arr else None}/{ZA} {abj[0]['precio'] if abj else None}/{ZB}"
        # ---------- etiquetas (bucle minuto a minuto, datos completos)
        j = np.searchsorted(uh, T0 // 60)
        nxt = uh[j + 1:j + 25]                            # 24 velas 1H siguientes que existen
        a = np.searchsorted(t, nxt[0] * 60, "left"); b = np.searchsorted(t, (nxt[-1] + 1) * 60, "left")
        def primero(a, b, nivel, arriba):
            for u in range(a, b):
                if (h[u] >= nivel) if arriba else (l[u] <= nivel):
                    return u
            return -1
        tA = primero(a, b, ZA, True); tB = primero(a, b, ZB, False)
        if tA < 0 and tB < 0: y1 = 2
        elif tA >= 0 and tA == tB: y1 = -1
        elif tA >= 0 and (tB < 0 or tA < tB): y1 = 0
        else: y1 = 1
        f["Y1_ok"] = y1 == r.Y1
        rr = 0.5 * atr
        for lado, tS, tR in (("A", tA, primero(a, b, P0 - rr, False)), ("B", tB, primero(a, b, P0 + rr, True))):
            if tS < 0: y3 = 2
            elif tS == tR: y3 = -1
            elif tR < 0 or tS < tR: y3 = 0
            else: y3 = 1
            f[f"Y3_{lado}_ok"] = y3 == r[f"Y3_{lado}"]
        # Y2 (sin deduplicar): toque en la vela siguiente
        fin1 = np.searchsorted(t, (nxt[0] + 1) * 60, "left")
        for lado, tS, Z, sg in (("A", tA, ZA, 1), ("B", tB, ZB, -1)):
            if not (0 <= tS < fin1):
                f[f"Y2_{lado}_ok"] = r[f"Y2_{lado}"] == -9; continue
            jh = np.searchsorted(uh, t[tS] // 60)
            if jh + 24 >= len(uh):
                f[f"Y2_{lado}_ok"] = r[f"Y2_{lado}"] == -2; continue
            bars = uh[jh:jh + 25]                          # vela del toque + 24 (como Aronson); ver informe
            bb = np.searchsorted(t, (bars[-1] + 1) * 60, "left")
            x = 0.5 * atr
            tOut = primero(tS, bb, Z + sg * x, sg > 0); tIn = primero(tS, bb, Z - sg * x, sg < 0)
            cerr = False
            for hh_ in uh[jh:jh + 3]:
                cc = c[np.searchsorted(t, (hh_ + 1) * 60, "left") - 1]
                cerr |= (cc < Z) if sg > 0 else (cc > Z)
            if tOut >= 0 and tOut == tIn: y2 = -1
            elif tOut >= 0 and (tIn < 0 or tOut < tIn): y2 = 0
            elif tIn >= 0 and cerr: y2 = 1
            else: y2 = 2
            f[f"Y2_{lado}_ok"] = y2 == r[f"Y2_{lado}"]
            # variante literal "24 h desde el toque" (24 velas incluida la del toque)
            bb2 = np.searchsorted(t, (uh[jh + 23] + 1) * 60, "left")
            tO2 = primero(tS, bb2, Z + sg * x, sg > 0); tI2 = primero(tS, bb2, Z - sg * x, sg < 0)
            if tO2 >= 0 and tO2 == tI2: y2b = -1
            elif tO2 >= 0 and (tI2 < 0 or tO2 < tI2): y2b = 0
            elif tI2 >= 0 and cerr: y2b = 1
            else: y2b = 2
            f[f"Y2_{lado}_24velas_igual"] = y2b == y2
        filas.append(f)
    print(m, "hecho", flush=True)

R = pd.DataFrame(filas)
R.to_csv(f"{OUT}/a1y2_{'_'.join(MERC)}.csv", index=False)
oks = [c_ for c_ in R.columns if c_.endswith("_ok") or c_.endswith("_igual")]
print(len(R), "instantes")
for c_ in oks:
    s = R[c_].dropna()
    print(f"{c_:22s} {int(s.sum())}/{len(s)}")
for c_ in [c_ for c_ in R.columns if c_.endswith("_dif")]:
    print(c_, R[c_].dropna().head(5).tolist())
