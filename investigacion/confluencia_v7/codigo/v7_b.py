"""Port B: segunda implementación INDEPENDIENTE y mínima (para el cruce del E0). Escrita con otra lógica que v7.py:
 - EMAs y ATR con pandas.ewm (semilla SMA inyectada), velas mayores con pandas.resample + merge_asof;
 - pivotes con ventanas rodantes de pandas;
 - cada FVG lleva precalculada su vela de relleno y cada zona de liquidez su vela de toma (búsqueda hacia delante en
   bloque); luego un recorrido por eventos aplica los topes (6 FVG, 12 zonas por lado), los barridos y las señales.
Solo usa de comun.py la carga 1m y las velas del gráfico (mismos datos, otra lógica).
v7.1 (20-dic-2026): correr_b(..., v71=True) añade los 8 filtros con otra lógica (filtros71_b vectorizado con pandas,
escalera71_b en unidades de R). De comun.py solo toma además la tabla de spreads (dato, no lógica)."""
import numpy as np
import pandas as pd
from comun import clave_dia


def ema_b(x, n):
    s = pd.Series(np.asarray(x, float))
    out = pd.Series(np.nan, index=s.index)
    v = s.dropna()
    if len(v) < n:
        return out.values
    seed_i = v.index[n - 1]
    y = v.loc[seed_i:].copy()
    y.iloc[0] = v.iloc[:n].mean()
    out.loc[seed_i:] = y.ewm(alpha=2.0 / (n + 1), adjust=False).mean().values
    return out.values


def rma_b(x, n):
    s = pd.Series(np.asarray(x, float))
    out = np.full(len(s), np.nan)
    y = s.iloc[n - 1:].copy()
    y.iloc[0] = s.iloc[:n].mean()
    out[n - 1:] = y.ewm(alpha=1.0 / n, adjust=False).mean().values
    return out


def htf_b(d, m, V, tf):
    """Vela mayor anterior ya cerrada: close y EMA50, con pandas."""
    t = pd.to_datetime(d["t"] * 60, unit="s")
    s = pd.Series(d["c"], index=t)
    if tf in (15, 60):
        g = s.resample("240min", offset="22h").last().dropna()             # 4H alineada a 22 UTC
        cnt = s.resample("240min", offset="22h").count()
        g = g[cnt.reindex(g.index) >= 192]
        fin = g.index + pd.Timedelta(minutes=240)
        cont = pd.to_datetime(V["ini"] * 60, unit="s").floor("240min")
        # floor de 4H en época UTC cae en 0,4,8..; queremos 22,2,6..: desplazar 2 h
        cont = (pd.to_datetime(V["ini"] * 60, unit="s") + pd.Timedelta(hours=2)).floor("240min") - pd.Timedelta(hours=2)
    else:
        k = clave_dia(d["t"], m)
        df = pd.DataFrame({"k": k, "c": d["c"]})
        gg = df.groupby("k").agg(c=("c", "last"), n=("c", "size"))
        gg = gg[gg.n >= 300]
        g = pd.Series(gg.c.values, index=pd.to_datetime((gg.index.values * 1440 - 120) * 60, unit="s"))
        fin = g.index + pd.Timedelta(minutes=1440)
        cont = pd.to_datetime((clave_dia(V["ini"], m) * 1440 - 120) * 60, unit="s")
    e = ema_b(g.values, 50)
    tab = pd.DataFrame({"fin": np.asarray(fin, "datetime64[s]").astype(np.int64), "C1": g.values, "E1": e})
    tab = tab.sort_values("fin")
    q = pd.DataFrame({"cont": np.asarray(cont, "datetime64[s]").astype(np.int64)}).reset_index()
    r = pd.merge_asof(q.sort_values("cont"), tab, left_on="cont", right_on="fin", direction="backward")
    r = r.sort_values("index")
    up = (r.C1.values > r.E1.values)
    return np.where(np.isnan(r.C1.values) | np.isnan(r.E1.values), False, up)


def primer_desde(cond_fn, starts, N):
    """Para cada inicio s, primer índice >= s donde cond_fn(idx_array) es cierta (por bloques); N si no hay."""
    out = np.full(len(starts), N, dtype=np.int64)
    for k, s in enumerate(starts):
        i = s
        while i < N:
            j = min(N, i + 4096)
            mk = cond_fn(k, i, j)
            if mk.any():
                out[k] = i + int(np.argmax(mk)); break
            i = j
    return out


def filtros71_b(V, m, atr):
    """v7.1, port B: los filtros que no dependen del riesgo ni de la liquidez, vectorizados con pandas.
    Devuelve dict de arrays booleanos por vela (L = compra, S = venta)."""
    O, H, L, C = (pd.Series(np.asarray(V[k], float)) for k in ("O", "H", "L", "C"))
    rg = H - L
    f = {}
    f["velaL"] = ((rg > 0) & (C - L >= rg * 2.0 / 3.0)).values          # cierre en el tercio alto
    f["velaS"] = ((rg > 0) & (H - C >= rg * 2.0 / 3.0)).values          # cierre en el tercio bajo
    mid = (H.rolling(50).max() + L.rolling(50).min()) / 2.0
    f["zonaL"] = (C <= mid).values                                       # nan -> False
    f["zonaS"] = (C >= mid).values
    cuerpo = (C - O)
    fuerte = cuerpo.abs()
    a = pd.Series(atr)
    baj1 = (cuerpo.shift(1) < 0) & (fuerte.shift(1) >= 0.8 * a)
    baj2 = (cuerpo.shift(2) < 0) & (fuerte.shift(2) >= 0.8 * a)
    alc1 = (cuerpo.shift(1) > 0) & (fuerte.shift(1) >= 0.8 * a)
    alc2 = (cuerpo.shift(2) > 0) & (fuerte.shift(2) >= 0.8 * a)
    f["dosL"] = (baj1 & baj2).values
    f["dosS"] = (alc1 & alc2).values
    tc = pd.to_datetime(np.asarray(V["fin"], np.int64) * 60, unit="s")
    mins = tc.hour.values * 60 + tc.minute.values
    f["vie"] = (tc.dayofweek.values == 4) & (mins >= 16 * 60)
    f["kz"] = ((mins > 7 * 60) & (mins <= 10 * 60)) | ((mins > 12 * 60) & (mins <= 15 * 60))
    return f


def escalera71_b(dd, entry, rk, niveles, cap=5.0):
    """TP v7.1 (port B): niveles en R, filtro [0,8 ; 5], orden por distancia; huecos +1R topado a 5R."""
    x = np.asarray(niveles, float)
    rr = dd * (x - entry) / rk
    rr = np.sort(rr[(rr >= 0.8) & (rr <= cap)])
    tps_r = list(rr[:3])
    n = len(rr)
    if not tps_r:
        tps_r = [1.0]
    while len(tps_r) < 3:
        tps_r.append(min(tps_r[-1] + 1.0, cap))
    # niveles reales donde son LIQ (para no arrastrar redondeo), R donde se rellena
    lv = sorted((v for v in niveles if 0.8 <= dd * (v - entry) / rk <= cap), key=lambda v: dd * (v - entry))
    out = []
    for i in range(3):
        if i < len(lv):
            out.append(lv[i])
        elif i == 0:
            out.append(entry + dd * rk)
        else:
            prev = out[-1]
            out.append(min(prev + rk, entry + rk * cap) if dd == 1 else max(prev - rk, entry - rk * cap))
    return out, n


def correr_b(d, m, V, desde_barra=1000, v71=False):
    O, H, L, C = (np.asarray(V[k], float) for k in ("O", "H", "L", "C"))
    N = len(C); tf = V["tf"]
    n = {15: 10, 60: 12, 240: 10}[tf]
    Cp = np.r_[np.nan, C[:-1]]
    tr = np.nanmax(np.vstack([H - L, np.abs(H - Cp), np.abs(L - Cp)]), axis=0)
    atr = rma_b(tr, 14)
    fast = ema_b(ema_b(C, 13), 8); slow = ema_b(ema_b(C, 200), 2); e144 = ema_b(C, 144)
    hup = htf_b(d, m, V, tf)
    if v71:
        from comun import spread as _sp
        F = filtros71_b(V, m, atr)
        sprd = _sp(m)
    vol = V.get("V")
    avgv = pd.Series(vol).rolling(20).mean().values if vol is not None else None
    # pivotes
    sH = pd.Series(H); sL = pd.Series(L)
    leftH = sH.rolling(n).max().shift(n + 1).values      # max H[t-2n .. t-n-1]
    rightH = sH.rolling(n).max().values                   # max H[t-n+1 .. t]
    leftL = sL.rolling(n).min().shift(n + 1).values
    rightL = sL.rolling(n).min().values
    Hc = sH.shift(n).values; Lc = sL.shift(n).values
    isph = (Hc > leftH) & (Hc >= rightH)
    ispl = (Lc < leftL) & (Lc <= rightL)
    # FVG (vectorizado) + vela de relleno precalculada
    body = np.abs(np.r_[np.nan, C[:-1]] - np.r_[np.nan, O[:-1]])
    if vol is None:
        vok = np.ones(N, bool)
    else:
        v1 = np.r_[np.nan, vol[:-1]]; a1 = np.r_[np.nan, avgv[:-1]]
        vok = np.isnan(v1) | np.isnan(a1) | (v1 > a1)
    strong = (body > atr * 0.8) & vok
    H2 = np.r_[np.nan, np.nan, H[:-2]]; L2 = np.r_[np.nan, np.nan, L[:-2]]
    bull1 = np.r_[False, C[:-1] > O[:-1]]; bear1 = np.r_[False, C[:-1] < O[:-1]]
    fb = np.nonzero((L > H2) & bull1 & strong)[0]
    fs = np.nonzero((H < L2) & bear1 & strong)[0]
    ev = sorted([(b, 1, L[b], H[b - 2]) for b in fb] + [(b, -1, L[b - 2], H[b]) for b in fs])
    born = np.array([e[0] for e in ev], dtype=np.int64)
    fdir = np.array([e[1] for e in ev]); ftop = np.array([e[2] for e in ev]); fbot = np.array([e[3] for e in ev])
    fill = primer_desde(lambda k, i, j: (L[i:j] <= fbot[k]) if fdir[k] == 1 else (H[i:j] >= ftop[k]), born + 1, N)
    # zonas de liquidez (nivel decidido en la confirmación) + vela de toma
    pools = {1: [], -1: []}
    lastv = {1: np.nan, -1: np.nan}
    for t in range(N):
        if isph[t]:
            v = Hc[t]; eq = (not np.isnan(lastv[1])) and abs(v - lastv[1]) <= atr[t] * 0.15
            pools[1].append((t, max(v, lastv[1]) if eq else v)); lastv[1] = v
        if ispl[t]:
            v = Lc[t]; eq = (not np.isnan(lastv[-1])) and abs(v - lastv[-1]) <= atr[t] * 0.15
            pools[-1].append((t, min(v, lastv[-1]) if eq else v)); lastv[-1] = v
    toma = {}
    for s_ in (1, -1):
        st = np.array([p[0] for p in pools[s_]], dtype=np.int64)
        lv = np.array([p[1] for p in pools[s_]])
        toma[s_] = primer_desde(lambda k, i, j: (H[i:j] >= lv[k]) if s_ == 1 else (L[i:j] <= lv[k]), st, N)
    # recorrido por eventos
    alive = {1: [], -1: []}       # índices en pools[s]
    ptr = {1: 0, -1: 0}
    live = []                     # índices de FVG
    fp = 0
    lastdir = 0
    swU = swD = -10**9
    out = {"trigL": np.zeros(N, bool), "trigS": np.zeros(N, bool), "scoreL": np.zeros(N, int),
           "scoreS": np.zeros(N, int)}
    sig = []
    abierta = None
    for t in range(N):
        for s_ in (1, -1):
            while ptr[s_] < len(pools[s_]) and pools[s_][ptr[s_]][0] == t:
                alive[s_].append(ptr[s_]); ptr[s_] += 1
                if len(alive[s_]) > 12:
                    alive[s_].pop(0)
        while fp < len(born) and born[fp] == t:
            live.append(fp); lastdir = fdir[fp]; fp += 1
        live = [k for k in live if fill[k] != t]
        live = live[-6:]
        up_ = sum(1 for k in live if fdir[k] == 1); dn_ = len(live) - up_
        intent = 1 if up_ > dn_ else -1 if dn_ > up_ else lastdir
        zl = [fbot[k] for k in live if born[k] < t and fdir[k] == 1 and L[t] <= ftop[k] and C[t] > O[t]
              and C[t] > fbot[k]]
        zs = [ftop[k] for k in live if born[k] < t and fdir[k] == -1 and H[t] >= fbot[k] and C[t] < O[t]
              and C[t] < ftop[k]]
        for s_ in (1, -1):
            keep = []
            for k in alive[s_]:
                if toma[s_][k] == t:
                    lv = pools[s_][k][1]
                    if s_ == 1 and C[t] < lv:
                        swD = t
                    if s_ == -1 and C[t] > lv:
                        swU = t
                else:
                    keep.append(k)
            alive[s_] = keep
        sL = int(intent == 1) + int(C[t] > e144[t]) + int(fast[t] > slow[t]) + int(t - swU <= 20) + int(bool(hup[t]))
        sS = int(intent == -1) + int(C[t] < e144[t]) + int(fast[t] < slow[t]) + int(t - swD <= 20) + int(not hup[t])
        out["trigL"][t] = bool(zl); out["trigS"][t] = bool(zs); out["scoreL"][t] = sL; out["scoreS"][t] = sS
        if abierta is not None and t > abierta[1]:
            dd, _, slv, tp3 = abierta
            if (L[t] <= slv if dd == 1 else H[t] >= slv) or (H[t] >= tp3 if dd == 1 else L[t] <= tp3):
                abierta = None
        if t < desde_barra or np.isnan(atr[t]) or abierta is not None:
            continue
        for dd, zonas, sc in ((1, zl, sL), (-1, zs, sS)):
            if not zonas or sc < 3:
                continue
            a = atr[t]
            ext = min(max(zonas), L[t]) if dd == 1 else max(min(zonas), H[t])
            rk = max(dd * (C[t] - ext) + 0.1 * a, 0.5 * a)
            lv = sorted(dd * pools[dd][k][1] for k in alive[dd] if dd * (pools[dd][k][1] - C[t]) / rk >= 0.8)
            lv = [dd * x for x in lv]
            a1 = lv[0] if len(lv) > 0 else C[t] + dd * rk
            a2 = lv[1] if len(lv) > 1 else a1 + dd * rk
            a3 = lv[2] if len(lv) > 2 else a2 + dd * rk
            if v71:
                (a1, a2, a3), nliq = escalera71_b(dd, C[t], rk, [pools[dd][k][1] for k in alive[dd]])
                lado = "L" if dd == 1 else "S"
                ok71 = ((t - (swU if dd == 1 else swD) <= 20) and nliq > 0 and F["vela" + lado][t] and
                        F["zona" + lado][t] and not F["dos" + lado][t] and rk >= 8 * sprd and not F["vie"][t]
                        and F["kz"][t])
                if not ok71:
                    continue
            if dd * (a3 - C[t]) / rk >= 2.0:
                sig.append((t, dd, int(sc), C[t] - dd * rk, a1, a2, a3))
                abierta = (dd, t, C[t] - dd * rk, a3)
                break
    return sig, out
