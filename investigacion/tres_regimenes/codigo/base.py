"""Base del estudio 'tres regímenes' (preregistro 922966b, sha256 f583cca7...).
Carga 1m (con corte duro de fecha), vela diaria 22:00 UTC, régimen a D-1, velas 4H, limpieza.
Tiempos: minutos desde 1970-01-01 UTC (enteros)."""
import os
import numpy as np
import pandas as pd

SP = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad"
M1 = SP + "/camino/trabajo/m1"
RAIZ = SP + "/regimenes"
TRAB = RAIZ + "/trabajo"
RES = RAIZ + "/res"
SEMILLA = 20261219

MAYORES = ["EURUSD", "GBPUSD", "AUDUSD", "NZDUSD", "USDJPY", "USDCHF", "USDCAD"]
CRUCES = ["EURGBP", "EURJPY", "EURCHF", "EURAUD", "EURCAD", "GBPJPY", "GBPCHF", "GBPAUD",
          "AUDJPY", "AUDNZD", "CADJPY", "NZDJPY"]
EXOTICOS = ["USDMXN", "USDZAR", "USDNOK", "USDSEK", "USDSGD"]
CRIPTO = ["BTCUSDT", "ETHUSDT"]
MERCADOS = MAYORES + CRUCES + EXOTICOS + CRIPTO      # orden de §5 (desempates del libro 10 $)


def minuto(s):
    return int(pd.Timestamp(s, tz="UTC").timestamp() // 60)


CORTE_NO_EXAMEN = minuto("2023-01-01")              # nada >= esto fuera del examen
INI_DECIDIR = minuto("2010-01-01")
INI_VALIDAR = minuto("2019-01-01")
INI_EXAMEN = CORTE_NO_EXAMEN


def pip(m):
    return 0.01 if "JPY" in m else 0.0001


def spread(m):
    """Spreads del preregistro §E2 (no revisados en MT5: desviación declarada)."""
    tabla = {"EURUSD": 1.2, "GBPUSD": 1.5, "USDJPY": 1.5, "AUDUSD": 1.8, "NZDUSD": 1.8, "USDCAD": 1.8,
             "USDCHF": 1.8, "USDSGD": 4, "USDNOK": 30, "USDSEK": 30, "USDMXN": 60, "USDZAR": 100}
    if m == "BTCUSDT":
        return 20.0
    if m == "ETHUSDT":
        return 2.0
    if m in tabla:
        return tabla[m] * pip(m)
    if m in CRUCES:
        return (3.0 if "JPY" in m else 2.5) * pip(m)
    raise KeyError(m)


def desliz(m, precio):
    """Deslizamiento por lado (sencillo). Doble en órdenes stop y salidas por SL."""
    if m in CRIPTO:
        return 0.0002 * precio
    return (0.2 if m in MAYORES else 0.5) * pip(m)


def dia_semana_min(t):
    """0 = lunes ... 6 = domingo, del minuto UTC."""
    return ((np.asarray(t) // 1440) + 3) % 7


def cargar(m, corte=CORTE_NO_EXAMEN):
    """Carga 1m con corte duro: solo minutos < corte."""
    z = np.load(f"{M1}/{m}.npz")
    t = z["t"].astype(np.int64)
    k = int(np.searchsorted(t, corte, side="left"))
    return {"t": t[:k].copy(), "o": z["o"][:k].astype(float), "h": z["h"][:k].astype(float),
            "l": z["l"][:k].astype(float), "c": z["c"][:k].astype(float)}


# ------------------------------------------------------------------ vela diaria (corte 22:00 UTC)
def clave_dia(t, m):
    """Día D al que pertenece el minuto: de D-1 22:00 a D 21:59 UTC. Forex: sábado/domingo -> lunes."""
    dk = (np.asarray(t) + 120) // 1440
    if m not in CRIPTO:
        wd = (dk + 3) % 7
        dk = np.where(wd == 5, dk + 2, np.where(wd == 6, dk + 1, dk))
    return dk


def diarias(d, m):
    t = d["t"]
    dk = clave_dia(t, m)
    u, i0, n = np.unique(dk, return_index=True, return_counts=True)
    i1 = i0 + n
    O = d["o"][i0]
    C = d["c"][i1 - 1]
    H = np.maximum.reduceat(d["h"], i0)
    L = np.minimum.reduceat(d["l"], i0)
    ok = n >= 300
    return {"dia": u[ok], "O": O[ok], "H": H[ok], "L": L[ok], "C": C[ok], "n": n[ok]}


def wilder(x, n=14):
    return pd.Series(x).ewm(alpha=1.0 / n, adjust=False).mean().values


def indicadores_diarios(D):
    """Indicadores a cada índice k (con datos hasta la vela k incluida)."""
    H, L, C = D["H"], D["L"], D["C"]
    nb = len(C)
    Cp = np.r_[np.nan, C[:-1]]
    tr = np.maximum(H - L, np.maximum(np.abs(H - Cp), np.abs(L - Cp)))
    tr[0] = H[0] - L[0]
    up = np.r_[0.0, H[1:] - H[:-1]]
    dn = np.r_[0.0, L[:-1] - L[1:]]
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    atr = wilder(tr)
    pdi = 100 * wilder(pdm) / atr
    mdi = 100 * wilder(mdm) / atr
    s = pdi + mdi
    dx = np.where(s > 0, 100 * np.abs(pdi - mdi) / np.where(s > 0, s, 1), 0.0)
    adx = wilder(dx)
    er = np.full(nb, np.nan)
    dirn = np.zeros(nb)
    if nb > 20:
        absd = np.abs(np.diff(C))                       # absd[j] = |C[j+1]-C[j]|
        cs = np.r_[0.0, np.cumsum(absd)]                 # cs[k] = sum_{j<k} absd[j]
        k = np.arange(20, nb)
        den = cs[k] - cs[k - 20]                         # sum_{i=k-19..k} |C(i)-C(i-1)|
        num = np.abs(C[k] - C[k - 20])
        er[k] = np.where(den > 0, num / np.where(den > 0, den, 1), 0.0)
        dirn[k] = np.sign(C[k] - C[k - 20])
    natr = atr / C
    pct = np.full(nb, np.nan)
    if nb >= 250:
        w = np.lib.stride_tricks.sliding_window_view(natr, 250)   # w[j] = natr[j..j+249]
        pct[249:] = 100.0 * (w <= natr[249:, None]).mean(axis=1)
    rng = H - L
    nr7 = np.zeros(nb, bool)
    if nb >= 7:
        w7 = np.lib.stride_tricks.sliding_window_view(rng, 7)
        nr7[6:] = rng[6:] <= w7.min(axis=1)
    valido = np.arange(nb) >= 249                       # 250 diarias hasta D-1 incluida
    return {"er": er, "adx": adx, "atr": atr, "pct": pct, "dir": dirn, "nr7": nr7, "valido": valido,
            "H": H, "L": L, "C": C, "rng": rng}


def regimen_para_dias(D, I, dias):
    """Para cada día D en 'dias': índice k de la última diaria cerrada con clave < D (D-1)."""
    k = np.searchsorted(D["dia"], dias, side="left") - 1
    return k


def etiquetas(I, k, er_t=0.35, adx_t=25, er_r=0.20, adx_r=20, pct_c=20.0):
    ok = (k >= 0)
    kk = np.where(ok, k, 0)
    val = ok & I["valido"][kk]
    er = I["er"][kk]; adx = I["adx"][kk]; pct = I["pct"][kk]
    ten = val & (er >= er_t) & (adx >= adx_t)
    ran = val & (er <= er_r) & (adx <= adx_r)
    com = val & (pct <= pct_c)
    return val, ten, ran, com


# ------------------------------------------------------------------ velas 4H (22,02,06,10,14,18 UTC)
def velas4h(d, m):
    t = d["t"]
    b = (t + 120) // 240
    u, i0, n = np.unique(b, return_index=True, return_counts=True)
    i1 = i0 + n
    V = {"ini": u * 240 - 120, "O": d["o"][i0], "H": np.maximum.reduceat(d["h"], i0),
         "L": np.minimum.reduceat(d["l"], i0), "C": d["c"][i1 - 1], "n": n, "i0": i0, "i1": i1}
    completa = n >= 192
    nincompl = int((~completa).sum())
    V = {k: v[completa] for k, v in V.items()}
    V["fin"] = V["ini"] + 240
    V["dia"] = clave_dia(V["ini"], m)
    C, H, L = V["C"], V["H"], V["L"]
    Cp = np.r_[np.nan, C[:-1]]
    tr = np.maximum(H - L, np.maximum(np.abs(H - Cp), np.abs(L - Cp)))
    tr[0] = H[0] - L[0]
    V["atr"] = wilder(tr)
    V["sma"] = pd.Series(C).rolling(20).mean().values
    # canales SIN la vela actual
    V["hi20"] = pd.Series(H).rolling(20).max().shift(1).values
    V["lo20"] = pd.Series(L).rolling(20).min().shift(1).values
    V["hi10"] = pd.Series(H).rolling(10).max().shift(1).values
    V["lo10"] = pd.Series(L).rolling(10).min().shift(1).values
    V["n_incompletas"] = nincompl
    return V


# ------------------------------------------------------------------ limpieza (§5)
def picos(d, m, D, I):
    """Minuto pico: H o L a > 1 ATR diario (a D-1) del cierre anterior Y del siguiente."""
    t, h, l, c = d["t"], d["h"], d["l"], d["c"]
    dk = clave_dia(t, m)
    k = np.searchsorted(D["dia"], dk, side="left") - 1
    atr = np.where(k >= 0, I["atr"][np.maximum(k, 0)], np.inf)
    cp = np.r_[c[0], c[:-1]]
    cn = np.r_[c[1:], c[-1]]
    arriba = (h - cp > atr) & (h - cn > atr)
    abajo = (cp - l > atr) & (cn - l > atr)
    return arriba | abajo


def dias_malos(d, m):
    """Forex: días (clave) a los que les falta > 20 % de las velas de 07:00-16:59 UTC (600 min)."""
    if m in CRIPTO:
        return np.array([], dtype=np.int64)
    t = d["t"]
    mod = t % 1440
    sel = (mod >= 420) & (mod < 1020)
    dk = clave_dia(t[sel], m)
    u, n = np.unique(dk, return_counts=True)
    malos = set(u[n < 480].tolist())
    # días laborables sin ninguna vela en 07-17 también son malos
    todos = np.unique(clave_dia(t, m))
    wd = (todos + 3) % 7
    lab = todos[wd < 5]
    malos |= set(np.setdiff1d(lab, u).tolist())
    return np.array(sorted(malos), dtype=np.int64)
