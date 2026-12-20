"""Reglas operables §7 (O1, O2, O3) con costes de Vantage, simuladas minuto a minuto sobre el bid 1m.
Supuestos fijados (declarados en el informe):
 - una sola posicion por mercado; mientras hay orden pendiente u operacion abierta no se coloca otra.
 - no se abre (ni se llena una pendiente) entre 21:00 y 23:59 UTC.
 - mismo minuto TP y SL -> SL. En el minuto de llenado de una pendiente solo cuenta el SL.
 - stops con hueco se llenan al peor precio (apertura); los limites al nivel (sin mejora).
 - noche: cada 21:00 UTC cruzada con la operacion abierta cuesta 1 spread.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from comun import TRAB, spread, desliz
from mapa_vec import Mercado


class Sim:
    def __init__(self, m):
        self.m = m
        self.M = Mercado(m)
        z = self.M.m1
        self.t = z["t"]; self.o = z["o"]; self.h = z["h"]; self.l = z["l"]; self.c = z["c"]
        self.hix = np.repeat(np.arange(self.M.n), self.M.mend - self.M.m0)
        self.spr = spread(m)

    def noches(self, t0, t1):
        # numero de 21:00 UTC en (t0, t1]
        return int((t1 - 1260) // 1440 - (t0 - 1260) // 1440)

    def una(self, od, cm):
        """od: dict con i, tipo('mkt','lim','stp'), dir, nivel, val_hasta (vela), cancel (nivel,arriba) o None,
        sl, tp (None = calcular al llenar para O1), barras_salida, slipx, R (None = |entrada-sl|).
        Devuelve (estado, f, x, R_mult, entrada, salida) con estado 'ok','no_llena','descartada'."""
        M = self.M; m = self.m
        spr = cm * self.spr
        i = od["i"]
        if i + 1 >= M.n:
            return ("descartada", -1, -1, np.nan)
        a = M.m0[i + 1]
        d = od["dir"]
        sl_ = cm * desliz(m, self.c[a]) * od.get("slipx", 1)
        if od["tipo"] == "mkt":
            f = a
            ent = self.o[f] + spr + sl_ if d > 0 else self.o[f] - sl_
        else:
            b = M.mend[min(od["val_hasta"], M.n - 1)]
            L = od["nivel"]
            h = self.h[a:b]; l = self.l[a:b]
            if od["tipo"] == "lim":
                trig = (l <= L - spr) if d > 0 else (h >= L)
            else:
                trig = (h >= L - spr) if d > 0 else (l <= L)
            if od.get("cancel") is not None:
                cl, arriba = od["cancel"]
                canc = (h >= cl) if arriba else (l <= cl)
            else:
                canc = np.zeros(len(h), bool)
            ev = trig | canc
            if not ev.any():
                return ("no_llena", -1, b - 1, np.nan)
            k = int(np.argmax(ev))
            if canc[k]:
                return ("no_llena", -1, a + k, np.nan)
            f = a + k
            if od["tipo"] == "lim":
                ent = L + sl_ if d > 0 else L - sl_
            else:
                ent = (max(L, self.o[f] + spr) + sl_) if d > 0 else (min(L, self.o[f]) - sl_)
        hh = (self.t[f] // 60) % 24
        if hh >= 21:
            return ("descartada", -1, f, np.nan)
        SL, TP = od["sl"], od["tp"]
        R = od["R"] if od.get("R") is not None else d * (ent - SL)
        if od.get("min_R") is not None and R < od["min_R"]:
            return ("descartada", -1, f, np.nan)
        jx = (i + od["barras_salida"]) if od["tipo"] == "mkt" else (self.hix[f] + od["barras_salida"])
        jx = min(jx, M.n - 1)
        e = M.mend[jx]
        h = self.h[f:e]; l = self.l[f:e]
        if d > 0:
            hsl = l <= SL; htp = h >= TP
        else:
            hsl = h >= SL - spr; htp = l <= TP - spr
        if od["tipo"] != "mkt":
            htp = htp.copy(); htp[0] = False
        ev = hsl | htp
        if ev.any():
            k = int(np.argmax(ev)); x = f + k
            if hsl[k]:
                if d > 0:
                    sal = (min(SL, self.o[x]) if k > 0 else SL) - sl_
                else:
                    sal = (max(SL, self.o[x] + spr) if k > 0 else SL) + sl_
                tipo = "SL"
            else:
                sal = TP - sl_ if d > 0 else TP + sl_
                tipo = "TP"
        else:
            x = e - 1
            sal = self.c[x] - sl_ if d > 0 else self.c[x] + spr + sl_
            tipo = "tiempo"
        pnl = d * (sal - ent) - self.noches(int(self.t[f]), int(self.t[x])) * spr
        return ("ok", f, x, pnl / R, ent, sal, tipo, R)

    def correr(self, ordenes, cm=1.0, alternativas=None):
        """ordenes: lista ordenada por i. Una posicion/orden a la vez. Devuelve lista de operaciones."""
        ocup = -1   # minuto hasta el que el mercado esta ocupado
        ops = []
        for k, od in enumerate(ordenes):
            a = self.M.m0[od["i"] + 1] if od["i"] + 1 < self.M.n else None
            if a is None or a <= ocup:
                continue
            r = self.una(od, cm)
            if r[0] == "ok":
                ocup = r[2]
                fila = {"i": od["i"], "f": r[1], "x": r[2], "R_mult": r[3], "salida": r[6], "R_precio": r[7],
                        **od.get("meta", {})}
                if alternativas is not None:
                    ra = self.una(alternativas[k], cm)
                    fila["R_alt"] = ra[3] if ra[0] == "ok" else 0.0
                ops.append(fila)
            elif r[0] == "no_llena":
                ocup = r[2]
        return ops


# --------------------------------------------------------------------- construccion de ordenes
def ordenes_O1(d, pA, pB, pstar):
    """d: filas de instantes de un mercado (ordenadas). pA, pB: probabilidades."""
    ods, alts = [], []
    i = d.i.values; ZA = d.ZA.values; ZB = d.ZB.values; atr = d.atr.values
    compra = (pA >= pstar) & (pA > pB)
    venta = (pB >= pstar) & (pB > pA)
    for k in np.nonzero(compra | venta)[0]:
        base = {"i": int(i[k]), "tipo": "mkt", "barras_salida": 24, "min_R": 0.25 * atr[k],
                "meta": {"k": int(k)}}
        if compra[k]:
            od = {**base, "dir": 1, "sl": ZB[k], "tp": ZA[k]}
            alt = {**base, "dir": -1, "sl": None, "tp": None, "espejo": True}
        else:
            od = {**base, "dir": -1, "sl": ZA[k], "tp": ZB[k]}
            alt = {**base, "dir": 1, "sl": None, "tp": None, "espejo": True}
        ods.append(od); alts.append(alt)
    return ods, alts


def espejo_O1(sim, od, alt, P0):
    """Gemela al azar en O1: misma geometria (distancias a TP y SL desde P0) con la direccion opuesta."""
    dtp = abs(od["tp"] - P0); dsl = abs(od["sl"] - P0)
    if alt["dir"] > 0:
        alt["tp"] = P0 + dtp; alt["sl"] = P0 - dsl
    else:
        alt["tp"] = P0 - dtp; alt["sl"] = P0 + dsl
    return alt


def ordenes_O2(d, pvA, prA, pvB, prB, pstar):
    i = d.i.values; ZA = d.ZA.values; ZB = d.ZB.values; atr = d.atr.values
    dA = d.d_A.values; dB = d.d_B.values
    ods, alts = [], []
    for k in range(len(d)):
        cand = []
        for lado, pv, Z, dd in (("A", pvA[k], ZA[k], dA[k]), ("B", pvB[k], ZB[k], dB[k])):
            if pv >= pstar:
                cand.append((dd, lado, "vuelta", Z))
        if not cand:
            for lado, pr, Z, dd in (("A", prA[k], ZA[k], dA[k]), ("B", prB[k], ZB[k], dB[k])):
                if pr >= pstar:
                    cand.append((dd, lado, "ruptura", Z))
        if not cand:
            continue
        dd, lado, clase, Z = min(cand)
        x = 0.5 * atr[k]
        ods.append(_o2(int(i[k]), lado, clase, Z, x, k))
        alts.append(_o2(int(i[k]), lado, "ruptura" if clase == "vuelta" else "vuelta", Z, x, k))
    return ods, alts


def _o2(i, lado, clase, Z, x, k):
    arriba = lado == "A"
    if clase == "vuelta":
        d = -1 if arriba else 1
        tipo, slipx = "lim", 1
    else:
        d = 1 if arriba else -1
        tipo, slipx = "stp", 2
    return {"i": i, "tipo": tipo, "dir": d, "nivel": Z, "val_hasta": i + 1, "sl": Z - d * x, "tp": Z + d * x,
            "barras_salida": 24, "slipx": slipx, "R": x, "meta": {"k": int(k), "clase": clase, "lado": lado}}


def ordenes_O3(d, prA, prB, pstar):
    i = d.i.values; ZA = d.ZA.values; ZB = d.ZB.values; atr = d.atr.values; P0 = d.P0.values
    ods, alts = [], []
    for k in range(len(d)):
        r = 0.5 * atr[k]
        cand = []
        if prA[k] >= pstar and not (P0[k] - r < ZB[k] < P0[k]):
            cand.append((prA[k], "A"))
        if prB[k] >= pstar and not (P0[k] < ZA[k] < P0[k] + r):
            cand.append((prB[k], "B"))
        if not cand:
            continue
        p, lado = max(cand)
        ods.append(_o3(int(i[k]), lado, P0[k], r, ZA[k] - P0[k] if lado == "A" else P0[k] - ZB[k], k))
        alts.append(_o3(int(i[k]), "B" if lado == "A" else "A", P0[k], r,
                        ZA[k] - P0[k] if lado == "A" else P0[k] - ZB[k], k))   # espejo: misma geometria
    return ods, alts


def _o3(i, lado, P0, r, dist, k):
    if lado == "A":      # espera retroceso abajo y compra; TP en la zona de arriba
        ent = P0 - r
        return {"i": i, "tipo": "lim", "dir": 1, "nivel": ent, "val_hasta": i + 24, "cancel": (P0 + dist, True),
                "sl": ent - r, "tp": P0 + dist, "barras_salida": 24, "R": r, "meta": {"k": int(k), "lado": "A"}}
    ent = P0 + r
    return {"i": i, "tipo": "lim", "dir": -1, "nivel": ent, "val_hasta": i + 24, "cancel": (P0 - dist, False),
            "sl": ent + r, "tp": P0 - dist, "barras_salida": 24, "R": r, "meta": {"k": int(k), "lado": "B"}}


def simular_regla(regla, inst, probs, pstar, cm=1.0, con_alt=True):
    """regla: 'O1','O2','O3'. inst: instantes del periodo (todos los mercados). probs: dict de arrays alineados.
    Devuelve DataFrame de operaciones."""
    todas = []
    for m, d in inst.groupby("mkt", sort=False):
        idx = d.index.values
        d = d.reset_index(drop=True)
        sim = Sim(m)
        if regla == "O1":
            ods, alts = ordenes_O1(d, probs["pA"][idx], probs["pB"][idx], pstar)
            P0 = d.P0.values
            alts = [espejo_O1(sim, o, a, P0[o["meta"]["k"]]) for o, a in zip(ods, alts)]
        elif regla == "O2":
            ods, alts = ordenes_O2(d, probs["pvA"][idx], probs["prA"][idx], probs["pvB"][idx], probs["prB"][idx], pstar)
        else:
            ods, alts = ordenes_O3(d, probs["p3A"][idx], probs["p3B"][idx], pstar)
        ops = sim.correr(ods, cm=cm, alternativas=alts if con_alt else None)
        if ops:
            o = pd.DataFrame(ops)
            o["mkt"] = m
            kk = o.k.values
            for c in ("semana", "anio", "hora", "T", "atr", "P0"):
                o[c] = d[c].values[kk]
            # cuenta de 10 $: valor de 1R con 0,01 lote
            o["R_usd"] = valor_R_usd(m, o.R_precio.values, d.P0.values[kk], d["T"].values[kk])
            todas.append(o)
    return pd.concat(todas, ignore_index=True) if todas else pd.DataFrame()


_CONV = {}


def _cierre_diario(par):
    if par not in _CONV:
        z = np.load(f"{TRAB}/m1/{par}.npz")
        t = z["t"]; c = z["c"]
        dk = (t + 120) // 1440
        u, ix = np.unique(dk[::-1], return_index=True)
        _CONV[par] = (u, c[::-1][ix])
    return _CONV[par]


def _tasa(par, T):
    u, c = _cierre_diario(par)
    k = np.clip(np.searchsorted(u, (T + 120) // 1440, side="left") - 1, 0, len(u) - 1)
    return c[k]


def valor_R_usd(m, Rp, P0, T):
    """1R en USD para 0,01 lote (1.000 unidades de la base; 0,01 BTC/ETH)."""
    if m in ("BTCUSDT", "ETHUSDT"):
        return Rp * 0.01
    base, quote = m[:3], m[3:]
    q = Rp * 1000.0          # en moneda cotizada
    if quote == "USD":
        return q
    if base == "USD":
        return q / P0
    a_usd = {"JPY": ("USDJPY", True), "CHF": ("USDCHF", True), "CAD": ("USDCAD", True),
             "GBP": ("GBPUSD", False), "AUD": ("AUDUSD", False), "NZD": ("NZDUSD", False)}[quote]
    r = _tasa(a_usd[0], T)
    return q / r if a_usd[1] else q * r
