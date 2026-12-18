"""Construye, para un mercado, la tabla de instantes (cierres 1H) con las 58 variables, las etiquetas
Y1/Y2/Y3 (zonas reales y niveles vacios) y los motivos de exclusion. Uso: python3 -I instantes.py MERCADO"""
import os, sys, math, pickle, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from scipy.signal import lfilter
from comun import TRAB, SEED, GRUPO, MID, CRIPTO, es_cripto
from mapa_vec import Mercado
from etiquetas import Buscador

H_ = 24
X_ = 0.5
R_ = 0.5
K_ = 3
VAR_VENT = 480      # ventana de variables para picos (velas 1H hacia atras, = 120 velas 4H)
ETQ_VENT = 48       # ventana de etiqueta para picos (velas 1H hacia delante)
T2010 = int(pd.Timestamp("2010-01-01", tz="UTC").timestamp() // 60)

TIPOS = ["PD", "PW", "SES", "EQ1H", "EQ4H", "RED"]


def tipo_flags(tipos):
    s = set(tipos)
    return [int(("PDH" in s) or ("PDL" in s)), int(("PWH" in s) or ("PWL" in s)),
            int(bool(s & {"AsiaH", "AsiaL", "LonH", "LonL"})), int(("EQH" in s) or ("EQL" in s)),
            int(("EQH4H" in s) or ("EQL4H" in s)), int("redondo" in s)]


def ema(x, k):
    a = 2.0 / (k + 1)
    y, _ = lfilter([a], [1, -(1 - a)], x, zi=[(1 - a) * x[0]])
    return y


def zonas_utiles(lista):
    return [z for z in lista if z["tipos"] != ["redondo"]]


def picos(M):
    """1m pico: maximo o minimo a >1 ATR diario del cierre anterior y del siguiente."""
    m1 = M.m1
    c = m1["c"]; h = m1["h"]; l = m1["l"]
    hix = np.repeat(np.arange(M.n), M.mend - M.m0)
    atr = M.atr_d[M.D[hix]]
    cp = np.r_[np.nan, c[:-1]]; cn = np.r_[c[1:], np.nan]
    with np.errstate(invalid="ignore"):
        p = ((h - cp > atr) & (h - cn > atr)) | ((cp - l > atr) & (cn - l > atr))
    p = np.nan_to_num(p, nan=0).astype(bool)
    ph = np.zeros(M.n, np.int64)
    np.add.at(ph, hix[p], 1)
    return ph, int(p.sum())


def construir(m, hasta_min=None, solo=None, vacio_perm=True, con_etiquetas=True):
    """solo: lista de indices 1H a calcular (controles). hasta_min: datos cortados."""
    M = Mercado(m, hasta_min=hasta_min)
    n = M.n
    H, L, C, O, T = M.H, M.L, M.C, M.O, M.T
    D = M.D
    atrD = M.atr_d[D]
    # ---------------- vectoriales
    tr1 = np.maximum.reduce([H - L, np.abs(H - np.r_[np.nan, C[:-1]]), np.abs(L - np.r_[np.nan, C[:-1]])])
    tr1[0] = H[0] - L[0]
    cs = np.r_[0, np.cumsum(tr1)]
    idx = np.arange(n)
    atr1_14 = np.where(idx >= 13, (cs[idx + 1] - cs[np.maximum(idx - 13, 0)]) / 14, np.nan)
    atr1_100 = np.where(idx >= 99, (cs[idx + 1] - cs[np.maximum(idx - 99, 0)]) / 100, np.nan)
    e1 = {k: ema(C, k) for k in (20, 50, 200)}
    e4 = {k: ema(M.C4, k) for k in (20, 50, 200)}
    eD = {k: ema(M.dcl, k) for k in (20, 50, 200)}
    # 4H cerrada en el instante
    K = M.Q
    K4 = np.where(M.T4[K] + 240 <= T + 60, K, K - 1)
    Dc = D - 1                                       # ultimo dia cerrado (convencion del mapa)
    dtr = M.dtr
    csd = np.r_[0, np.cumsum(np.nan_to_num(dtr))]
    atrD100 = np.where(D >= 100, (csd[D] - csd[np.maximum(D - 100, 0)]) / 100, np.nan)
    # extremos acumulados del dia y de la semana
    dmax = np.empty(n); dmin = np.empty(n)
    for a, b in zip(M.d0, M.d1):
        dmax[a:b + 1] = np.maximum.accumulate(H[a:b + 1]); dmin[a:b + 1] = np.minimum.accumulate(L[a:b + 1])
    Wb = M.Wd[D]
    wc = np.r_[0, np.nonzero(np.diff(Wb))[0] + 1, n]
    wmax = np.empty(n); wmin = np.empty(n); primera_sem = np.zeros(n, bool)
    for a, b in zip(wc[:-1], wc[1:]):
        wmax[a:b] = np.maximum.accumulate(H[a:b]); wmin[a:b] = np.minimum.accumulate(L[a:b])
        primera_sem[a] = True
    ahora = T + 60
    hora = (ahora // 60) % 24
    wd = np.array([f.weekday() for f in M.fechas])[D]
    wd = np.minimum(wd, 5)                            # cripto: sabado y domingo juntos (5)
    # Asia de hoy (fecha UTC del cierre) hasta t
    hoy = ahora // 1440
    asia_r = np.zeros(n)
    fu = M.fecha_utc
    hr = M.hora
    es_asia = hr < 7
    # para cada vela, rango acumulado de las velas Asia con la misma fecha UTC
    amax = np.full(n, -np.inf); amin = np.full(n, np.inf)
    cur_f, mx, mn = None, -np.inf, np.inf
    for j in range(n):
        if fu[j] != cur_f:
            cur_f, mx, mn = fu[j], -np.inf, np.inf
        if es_asia[j]:
            mx = max(mx, H[j]); mn = min(mn, L[j])
        amax[j], amin[j] = mx, mn
    # la vela de las 23:00 cierra en el dia siguiente -> Asia de 'hoy' aun no empezo
    asia_ok = (fu == hoy) & np.isfinite(amax)
    asia_r = np.where(asia_ok, (amax - amin), 0.0)
    # ---------------- picos y dias incompletos
    if solo is not None:
        ph, npicos = np.zeros(n, np.int64), 0
    else:
        ph, npicos = picos(M)
    csp = np.r_[0, np.cumsum(ph)]
    a_ = np.maximum(idx - VAR_VENT + 1, 0); b_ = np.minimum(idx + ETQ_VENT, n - 1)
    con_pico = (csp[b_ + 1] - csp[a_]) > 0
    if es_cripto(m):
        dia_incomp = np.zeros(len(M.d0), bool)
    else:
        t1 = M.m1["t"]
        ini = M.dkey * 1440 + 7 * 60
        cnt = np.searchsorted(t1, ini + 600, "left") - np.searchsorted(t1, ini, "left")
        dia_incomp = cnt < 480
    # ---------------- seleccion de instantes
    base_ok = (D >= 200) & (ahora >= T2010) & np.isfinite(atrD) & (idx + H_ + 2 < n)
    cand = np.nonzero(base_ok)[0] if solo is None else np.asarray(solo)
    # ---------------- bucle del mapa
    F = []
    rows_i = []
    excl = {"dia_incompleto": 0, "pico": 0, "sin_zona_lado": 0}
    for i in cand:
        i = int(i)
        if solo is None:
            if dia_incomp[D[i]]:
                excl["dia_incompleto"] += 1; continue
            if con_pico[i]:
                excl["pico"] += 1; continue
        mp = M.mapa(i)
        arr = zonas_utiles(mp["arriba"]); abj = zonas_utiles(mp["abajo"])
        if not arr or not abj:
            excl["sin_zona_lado"] += 1; continue
        atr = mp["atr"]; P0 = mp["precio"]
        A, B = arr[0], abj[0]
        dA, dB = A["d_atr"], -B["d_atr"]
        A2 = arr[1]["d_atr"] if len(arr) > 1 else 3.0
        B2 = -abj[1]["d_atr"] if len(abj) > 1 else 3.0
        densA = sum(1 for z in arr if z["d_atr"] <= 1.0)
        densB = sum(1 for z in abj if -z["d_atr"] <= 1.0)
        lo = max(0, i - 119)
        hA = H[lo:i + 1]; lB = L[lo:i + 1]
        probA = int(((hA <= A["precio"]) & (hA >= A["precio"] - 0.1 * atr)).sum())
        probB = int(((lB >= B["precio"]) & (lB <= B["precio"] + 0.1 * atr)).sum())
        edadA = (ahora[i] - A["t_form"]) / 60.0
        edadB = (ahora[i] - B["t_form"]) / 60.0
        cz = mp["cruces"]
        t_bar = T[i] - 1440
        bar_up = [tc for alto, tc in cz if alto]
        bar_dn = [tc for alto, tc in cz if not alto]
        f_up = int(any(tc >= t_bar for tc in bar_up)); f_dn = int(any(tc >= t_bar for tc in bar_dn))
        h_up = min(120.0, (T[i] - max(bar_up)) / 60.0) if bar_up else 120.0
        h_dn = min(120.0, (T[i] - max(bar_dn)) / 60.0) if bar_dn else 120.0
        rng_ = H[i] - L[i]
        F.append([i, P0, atr, A["precio"], B["precio"],
                  dA, dB, math.log(dA / dB), A["fuerza"], B["fuerza"], *tipo_flags(A["tipos"]), *tipo_flags(B["tipos"]),
                  probA, probB, edadA, edadB, A2, B2, densA, densB, f_up, f_dn, h_up, h_dn,
                  (C[i] - O[i]) / rng_ if rng_ > 0 else 0.0,
                  (H[i] - max(O[i], C[i])) / rng_ if rng_ > 0 else 0.0,
                  (min(O[i], C[i]) - L[i]) / rng_ if rng_ > 0 else 0.0])
    cols = ["i", "P0", "atr", "ZA", "ZB", "d_A", "d_B", "log_dA_dB", "fuerza_A", "fuerza_B"] + \
           [f"A_{t}" for t in TIPOS] + [f"B_{t}" for t in TIPOS] + \
           ["probada_A", "probada_B", "edad_A", "edad_B", "seg_A", "seg_B", "dens_A", "dens_B",
            "barr_up", "barr_dn", "h_barr_up", "h_barr_dn", "vela_cuerpo", "vela_mecha_sup", "vela_mecha_inf"]
    X = pd.DataFrame(F, columns=cols)
    ii = X.i.values.astype(np.int64)
    X["i"] = ii
    atr = X.atr.values; P0 = X.P0.values
    for k in (20, 50, 200):
        X[f"tend1H_{k}"] = (P0 - e1[k][ii]) / atr
        X[f"tend4H_{k}"] = (P0 - e4[k][K4[ii]]) / atr
        X[f"tend1D_{k}"] = (P0 - eD[k][Dc[ii]]) / atr
    X["pend1H"] = (e1[50][ii] - e1[50][ii - 10]) / atr
    X["pend4H"] = (e4[50][K4[ii]] - e4[50][K4[ii] - 10]) / atr
    X["pend1D"] = (eD[50][Dc[ii]] - eD[50][Dc[ii] - 10]) / atr
    X["vol1H"] = atr1_14[ii] / atr1_100[ii]
    X["volD"] = atr / atrD100[ii]
    X["compresion"] = (np.array([H[max(0, i - 23):i + 1].max() - L[max(0, i - 23):i + 1].min() for i in ii])) / atr
    X["asia"] = asia_r[ii] / atr
    X["hora"] = hora[ii]
    X["dia"] = wd[ii]
    X["mom1"] = (C[ii] - C[ii - 1]) / atr
    X["mom4"] = (C[ii] - C[ii - 4]) / atr
    X["mom24"] = (C[ii] - C[ii - 24]) / atr
    rd = dmax[ii] - dmin[ii]
    X["pos_dia"] = np.where(rd > 0, (P0 - dmin[ii]) / np.where(rd > 0, rd, 1), 0.5)
    rw = wmax[ii] - wmin[ii]
    X["pos_sem"] = np.where(rw > 0, (P0 - wmin[ii]) / np.where(rw > 0, rw, 1), 0.5)
    if es_cripto(m):
        X["gap"] = 0.0
    else:
        X["gap"] = np.where(primera_sem[ii], (O[ii] - C[ii - 1]) / atr, 0.0)
    X["grupo"] = GRUPO[m]
    X["mercado"] = MID[m]
    X["T"] = T[ii]
    if not con_etiquetas:
        return X, None, M
    # ---------------- etiquetas
    BU = Buscador(M)
    eti = etiquetar(M, BU, ii, X.ZA.values, X.ZB.values, P0, atr, X.seg_A.values, X.seg_B.values)
    for k, v in eti.items():
        X[k] = v
    # ---------------- niveles vacios: (d_A, d_B) permutados dentro del mercado (semilla fija)
    if vacio_perm:
        rng = np.random.default_rng(SEED + MID[m])
        perm = rng.permutation(len(X))
        dAv = X.d_A.values[perm]; dBv = X.d_B.values[perm]
        ZAv = P0 + dAv * atr; ZBv = P0 - dBv * atr
        X["dv_A"] = dAv; X["dv_B"] = dBv
        ev = etiquetar(M, BU, ii, ZAv, ZBv, P0, atr, np.full(len(X), 3.0), np.full(len(X), 3.0))
        for k, v in ev.items():
            X["v_" + k] = v
    info = {"mercado": m, "n_velas_1h": n, "picos_1m": npicos, "candidatos": len(cand), **excl,
            "dias_incompletos": int(dia_incomp.sum())}
    return X, info, M


def etiquetar(M, BU, ii, ZA, ZB, P0, atr, segA, segB):
    """Y1, Y3 (por lado) y Y2 (eventos en la vela siguiente). -1 = excluido por empate."""
    n = len(ii)
    ini = M.m0[ii + 1]
    jfin = ii + H_
    tA = BU.primero(ini, jfin, ZA, True)
    tB = BU.primero(ini, jfin, ZB, False)
    y1 = np.where((tA < 0) & (tB < 0), 2, np.where((tA >= 0) & ((tB < 0) | (tA < tB)), 0, 1))
    y1 = np.where((tA >= 0) & (tA == tB), -1, y1)
    r = R_ * atr
    tRA = BU.primero(ini, jfin, P0 - r, False)        # retroceso en contra de A
    tRB = BU.primero(ini, jfin, P0 + r, True)
    def y3(tS, tR):
        y = np.where(tS < 0, 2, np.where((tR < 0) | (tS < tR), 0, 1))
        return np.where((tS >= 0) & (tS == tR), -1, y)
    out = {"tA": tA, "tB": tB, "Y1": y1, "Y3_A": y3(tA, tRA), "Y3_B": y3(tB, tRB)}
    # Y2
    fin1 = M.mend[ii + 1]
    for lado, tS, Z, sg in (("A", tA, ZA, 1), ("B", tB, ZB, -1)):
        ev = (tS >= 0) & (tS < fin1)
        y2 = np.full(n, -9, np.int64)             # -9 = no hay evento
        k = np.nonzero(ev)[0]
        if len(k):
            tm = tS[k]; j0 = BU.hix[tm]
            x = X_ * atr[k]; z = Z[k]
            jf = j0 + H_
            okh = jf < M.n
            jf = np.minimum(jf, M.n - 1)
            tOut = BU.primero(tm, jf, z + sg * x, sg > 0)
            tIn = BU.primero(tm, jf, z - sg * x, sg < 0)
            cerr = np.zeros(len(k), bool)
            for q in range(K_):
                jq = np.minimum(j0 + q, M.n - 1)
                cerr |= (M.C[jq] < z) if sg > 0 else (M.C[jq] > z)
            yy = np.where((tOut >= 0) & ((tIn < 0) | (tOut < tIn)), 0,
                          np.where((tIn >= 0) & cerr, 1, 2))
            yy = np.where((tOut >= 0) & (tOut == tIn), -1, yy)
            yy = np.where(okh, yy, -2)                  # horizonte incompleto
            y2[k] = yy
            j0full = np.full(n, -1, np.int64); j0full[k] = j0
            out[f"j0_{lado}"] = j0full
        else:
            out[f"j0_{lado}"] = np.full(n, -1, np.int64)
        out[f"Y2_{lado}"] = y2
    # sin repetidos: misma zona (<=0,1 ATR) con evento contado en las 24 velas 1H anteriores
    keepA = np.zeros(n, bool); keepB = np.zeros(n, bool)
    hist = []   # (j0, Z)
    for q in range(n):
        for lado, keep in (("A", keepA), ("B", keepB)):
            if out[f"Y2_{lado}"][q] == -9:
                continue
            j0 = out[f"j0_{lado}"][q]; z = (ZA if lado == "A" else ZB)[q]
            dup = False
            for (jj, zz) in reversed(hist):
                if j0 - jj > 24:
                    break
                if abs(z - zz) <= 0.1 * atr[q]:
                    dup = True; break
            if not dup:
                keep[q] = True
                hist.append((j0, z))
    out["Y2ev_A"] = keepA; out["Y2ev_B"] = keepB
    return out


def main(m):
    X, info, M = construir(m)
    os.makedirs(f"{TRAB}/inst", exist_ok=True)
    with open(f"{TRAB}/inst/{m}.pkl", "wb") as f:
        pickle.dump({"X": X, "info": info}, f)
    print(info, len(X), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
