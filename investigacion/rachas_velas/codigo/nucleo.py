"""Nucleo: carga, limpieza, velas, rachas, ATR y simulacion minuto a minuto (preregistro 0a3e0c6)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.signal import lfilter
from comun import *

NECESITA = {1: 1, 3: 3, 5: 4, 15: 12}       # minutos minimos para vela completa (>= 80 %)


def cargar(m, bloque):
    z = np.load(f"{M1}/{m}.npz")
    t = z["t"].astype(np.int64)
    sel = (t >= MIN_INI) & (t < MIN_FIN[bloque])
    return t[sel], z["o"][sel].astype(float), z["h"][sel].astype(float), z["l"][sel].astype(float), z["c"][sel].astype(float)


def wilder(tr, n=14):
    """ATR de Wilder: primera = media de los 14 primeros TR; luego atr = atr*(13/14) + tr/14. Causal."""
    out = np.full(len(tr), np.nan)
    if len(tr) < n:
        return out
    a0 = tr[:n].mean()
    out[n - 1] = a0
    if len(tr) > n:
        y, _ = lfilter([1.0 / n], [1.0, -(n - 1.0) / n], tr[n:], zi=[a0 * (n - 1.0) / n])
        out[n:] = y
    return out


def diario(m, t, h, l, c):
    """Clave de dia (corte 22:00 UTC), ATR diario(14) del dia anterior, picos y dias incompletos por minuto."""
    dk = (t + 120) // 1440                                  # 22:00 UTC -> dia siguiente
    cambio = np.r_[True, dk[1:] != dk[:-1]]
    ini = np.flatnonzero(cambio)
    fin = np.r_[ini[1:], len(t)] - 1
    dH = np.maximum.reduceat(h, ini); dL = np.minimum.reduceat(l, ini); dC = c[fin]
    pc = np.r_[np.nan, dC[:-1]]
    tr = np.where(np.isnan(pc), dH - dL, np.maximum(dH - dL, np.maximum(np.abs(dH - pc), np.abs(dL - pc))))
    atr = wilder(tr)
    atr_prev = np.r_[np.nan, atr[:-1]]                      # ATR hasta el dia anterior
    gid = np.cumsum(cambio) - 1
    A = atr_prev[gid]
    # pico: maximo o minimo a mas de 1 ATR diario del cierre anterior Y del siguiente
    cp = np.r_[np.nan, c[:-1]]; cn = np.r_[c[1:], np.nan]
    with np.errstate(invalid="ignore"):
        pico = (((h - cp) > A) & ((h - cn) > A)) | (((cp - l) > A) & ((cn - l) > A))
    pico &= ~np.isnan(A)
    # dia incompleto (solo forex): faltan > 20 % de los minutos 07-17 UTC del dia
    malo_d = np.zeros(len(ini), bool)
    if m not in CRIPTO:
        hora = (t % 1440) // 60
        en = (hora >= 7) & (hora < 17)
        cnt = np.bincount(gid, weights=en, minlength=len(ini))
        malo_d = cnt < 480
    return dk, pico, malo_d[gid], A


def velas(t, o, h, l, c, tf, pico=None, malo=None):
    b = t // tf
    cambio = np.r_[True, b[1:] != b[:-1]]
    ini = np.flatnonzero(cambio)
    fin = np.r_[ini[1:], len(t)] - 1
    V = {"b": b[ini], "bt": b[ini] * tf, "ini": ini, "fin": fin, "cnt": fin - ini + 1,
         "O": o[ini], "C": c[fin], "H": np.maximum.reduceat(h, ini), "L": np.minimum.reduceat(l, ini)}
    comp = V["cnt"] >= NECESITA[tf]
    col = np.sign(V["C"] - V["O"]).astype(np.int8)
    col[~comp] = 0
    V["comp"] = comp
    V["col"] = col
    adj = np.r_[False, (V["b"][1:] - V["b"][:-1] == 1) & comp[1:] & comp[:-1]]
    V["adj"] = adj                                          # vela k pegada a k-1, ambas completas
    same = adj & (col != 0) & np.r_[False, col[1:] == col[:-1]]
    k = np.arange(len(col))
    st = np.maximum.accumulate(np.where(~same, k, 0))
    run = (k - st + 1).astype(np.int32)
    run[col == 0] = 0
    V["run"] = run
    # ATR(14) de Wilder sobre velas completas
    ic = np.flatnonzero(comp)
    Hc, Lc, Cc = V["H"][ic], V["L"][ic], V["C"][ic]
    pc = np.r_[np.nan, Cc[:-1]]
    tr = np.where(np.isnan(pc), Hc - Lc, np.maximum(Hc - Lc, np.maximum(np.abs(Hc - pc), np.abs(Lc - pc))))
    atr = np.full(len(col), np.nan)
    atr[ic] = wilder(tr)
    V["atr"] = atr
    if pico is not None:
        cs = np.r_[0, np.cumsum(pico)]
        V["pico"] = (cs[fin + 1] - cs[ini]) > 0
        cm = np.r_[0, np.cumsum(malo)]
        V["malo"] = (cm[fin + 1] - cm[ini]) > 0
    return V


def ventana_any(flag, k, a, b):
    """True si flag es True en alguna vela de k+a .. k+b (indices de vela)."""
    cs = np.r_[0, np.cumsum(flag)]
    lo = np.clip(k + a, 0, len(flag)); hi = np.clip(k + b + 1, 0, len(flag))
    return (cs[hi] - cs[lo]) > 0


def simular(t, o, h, l, c, pico, i0, tend, d, e0, slp, tpp, s, slip, L):
    """Simula operaciones minuto a minuto (1m bid). d=+1 compra (entra al ask), -1 venta.
    Venta: SL/TP saltan cuando el ASK (bid+s) los toca. SL y TP en el mismo minuto = SL.
    Devuelve neto en precio (por unidad), tipo (0 tiempo, 1 SL, 2 TP), minuto de fin, pico en ventana."""
    n = len(t)
    jj = np.arange(L)
    idx = i0[:, None] + jj[None, :]
    dentro = idx < n
    idx = np.minimum(idx, n - 1)
    valid = dentro & (t[idx] < tend[:, None])
    H = h[idx]; Lw = l[idx]; O = o[idx]; C = c[idx]
    compra = (d > 0)[:, None]
    sl_ = slp[:, None]; tp_ = tpp[:, None]; s_ = s[:, None] if np.ndim(s) else s
    with np.errstate(invalid="ignore"):
        slhit = np.where(compra, Lw <= sl_, H + s_ >= sl_)
        tphit = np.where(compra, H >= tp_, Lw + s_ <= tp_)
    tphit &= ~np.isnan(tp_)
    hit = (slhit | tphit) & valid
    algun = hit.any(1)
    first = np.argmax(hit, 1)
    last = valid.sum(1) - 1
    r = np.arange(len(i0))
    es_sl = algun & slhit[r, first]
    es_tp = algun & ~es_sl
    ss = s if np.ndim(s) else np.full(len(i0), s)
    ent = np.where(d > 0, e0 + ss + slip, e0 - slip)
    Of = O[r, first]
    x_sl = np.where(d > 0, np.minimum(slp, Of) - 2 * slip, np.maximum(slp, Of + ss) + 2 * slip)
    x_tp = np.where(d > 0, tpp - slip, tpp + slip)
    Cl = C[r, last]
    x_t = np.where(d > 0, Cl - slip, Cl + ss + slip)
    x = np.where(es_sl, x_sl, np.where(es_tp, x_tp, x_t))
    neto = d * (x - ent)
    tipo = np.where(es_sl, 1, np.where(es_tp, 2, 0)).astype(np.int8)
    jfin = np.where(algun, first, last)
    tfin = t[idx[r, jfin]] + 1
    pk = (pico[idx] & valid & (jj[None, :] <= jfin[:, None])).any(1)
    return neto, tipo, tfin, pk
