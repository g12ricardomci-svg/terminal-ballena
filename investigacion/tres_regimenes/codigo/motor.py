"""Motor de señales y simulación minuto a minuto (preregistro 922966b, §2).
Convenciones (todas del preregistro salvo las marcadas IMPL = decisión de implementación declarada):
 - datos 1m = bid (cripto: último trade, se trata como bid y el spread se suma aparte).
 - compra: entra en ask (= bid + spread) + desliz; su SL/TP se disparan con el bid.
 - venta: entra en bid - desliz; su SL/TP se disparan con el ask (= bid + spread).
 - SL y TP en el mismo minuto -> SL. Hueco en SL -> apertura del minuto (peor). TP nunca mejora.
 - desliz doble en órdenes stop (entradas H-V) y en salidas por SL.
 - noche: cada 21:00 UTC cruzada con la posición abierta = 1 spread.
 - bruto = recorrido bid->bid con las mismas salidas; coste = spread + desliz entrada + desliz salida + noches.
 - IMPL: velas 4H incompletas (< 192 min) se quitan de la serie (no dan señal ni cuentan para indicadores ni
   para contar las 30/12 velas de salida por tiempo).
 - IMPL: entrada solo si hay precio <= 60 min después de la hora objetivo; si no, 'sin_precio'.
 - IMPL: sin entradas sábado/domingo (UTC) ni viernes >= 20:55.
"""
import numpy as np
import pandas as pd
from base import (CRIPTO, MAYORES, cargar, diarias, indicadores_diarios, velas4h, picos, dias_malos,
                  spread, desliz, dia_semana_min, clave_dia, etiquetas, TRAB, M1, CORTE_NO_EXAMEN)

VARIANTES = {
    # nombre: (hipótesis, parámetros, dentro_del_régimen)
    "HT_base": ("HT", dict(er_t=0.35, adx_t=25), True),
    "HT_R1": ("HT", dict(er_t=0.25, adx_t=25), True),
    "HT_R2": ("HT", dict(er_t=0.35, adx_t=20), True),
    "HT_ctrl": ("HT", dict(er_t=0.35, adx_t=25), False),
    "HR_base": ("HR", dict(er_r=0.20, adx_r=20, z=2.0), True),
    "HR_R1": ("HR", dict(er_r=0.20, adx_r=20, z=1.5), True),
    "HR_R2": ("HR", dict(er_r=0.30, adx_r=25, z=2.0), True),
    "HR_ctrl": ("HR", dict(er_r=0.20, adx_r=20, z=2.0), False),
    "HV_base": ("HV", dict(pct=20.0, nr7=True), True),
    "HV_R1": ("HV", dict(pct=35.0, nr7=True), True),
    "HV_R2": ("HV", dict(pct=20.0, nr7=False), True),
    "HV_ctrl": ("HV", dict(pct=20.0, nr7=True), False),
    # controles fuera de régimen de las relajaciones (solo diagnóstico de E2; no son pruebas nuevas)
    "HT_R1_fuera": ("HT", dict(er_t=0.25, adx_t=25), False),
    "HT_R2_fuera": ("HT", dict(er_t=0.35, adx_t=20), False),
    "HR_R1_fuera": ("HR", dict(er_r=0.20, adx_r=20, z=1.5), False),
    "HR_R2_fuera": ("HR", dict(er_r=0.30, adx_r=25, z=2.0), False),
    "HV_R1_fuera": ("HV", dict(pct=35.0, nr7=True), False),
    "HV_R2_fuera": ("HV", dict(pct=20.0, nr7=False), False),
}

CONV = {"JPY": ("USDJPY", True), "CHF": ("USDCHF", True), "CAD": ("USDCAD", True),
        "GBP": ("GBPUSD", False), "AUD": ("AUDUSD", False), "NZD": ("NZDUSD", False)}


class Mercado:
    def __init__(self, m, corte=CORTE_NO_EXAMEN):
        self.m = m
        d = cargar(m, corte)
        self.d = d
        self.t, self.o, self.h, self.l, self.c = d["t"], d["o"], d["h"], d["l"], d["c"]
        self.n = len(self.t)
        self.D = diarias(d, m)
        self.I = indicadores_diarios(self.D)
        self.V = velas4h(d, m)
        self.spr = spread(m)
        pk = picos(d, m, self.D, self.I)
        self.npicos = int(pk.sum())
        self.cpk = np.r_[0, np.cumsum(pk)]
        self.malos = set(dias_malos(d, m).tolist())
        self.cripto = m in CRIPTO

    # ---------------------------------------------------------------- utilidades
    def k_dia(self, dias):
        return np.searchsorted(self.D["dia"], dias, side="left") - 1

    def tiene_pico(self, f, x):
        return self.cpk[x + 1] - self.cpk[f] > 0

    def noches(self, t0, t1):
        return int((t1 - 1260) // 1440 - (t0 - 1260) // 1440)

    def idx_objetivo(self, target):
        """Primer minuto >= target, si llega en <= 60 min; si no, -1."""
        f = int(np.searchsorted(self.t, target, side="left"))
        if f >= self.n or self.t[f] - target > 60:
            return -1
        return f

    def finde(self, tf):
        wd = int(dia_semana_min(tf))
        return wd >= 5 or (wd == 4 and tf % 1440 >= 1255)

    def salida_forzada_en(self, target, motivo):
        """Cierre a la apertura del primer minuto >= target (si llega en <= 60 min) o, si no, al cierre del
        último minuto anterior. Devuelve (fin_escaneo_excl, idx_salida, precio_bid, motivo)."""
        e = int(np.searchsorted(self.t, target, side="left"))
        if e < self.n and self.t[e] - target <= 60:
            return (e, e, self.o[e], motivo)
        return (e, e - 1, self.c[e - 1], motivo)

    def viernes(self, tf):
        dn = tf // 1440
        wd = (dn + 3) % 7
        fri = (dn + (4 - wd) % 7) * 1440 + 1255
        return self.salida_forzada_en(fri, "viernes")

    # ---------------------------------------------------------------- una operación
    def simular(self, f, d, fill, slx_in, SL, TP, forzadas, solo_sl_primer_min=False):
        """f: minuto de entrada; d: +1/-1; fill: precio pagado (incluye spread y desliz de entrada);
        slx_in: desliz de entrada aplicado (para el desglose); SL/TP en el lado de salida (bid compras, ask ventas).
        forzadas: lista de (fin_escaneo_excl, idx_salida, precio_bid, motivo)."""
        m = self.m
        spr = self.spr
        fz = min(forzadas, key=lambda z: z[0])
        s_end = max(fz[0], f + 1)
        h = self.h[f:s_end]; l = self.l[f:s_end]
        if d > 0:
            hsl = l <= SL
            htp = (h >= TP) if TP is not None else np.zeros(len(h), bool)
        else:
            hsl = (h + spr) >= SL
            htp = ((l + spr) <= TP) if TP is not None else np.zeros(len(h), bool)
        if solo_sl_primer_min and len(htp):
            htp = htp.copy(); htp[0] = False
        ev = hsl | htp
        sd = desliz(m, fill)
        if ev.any():
            k = int(np.argmax(ev)); x = f + k
            if hsl[k]:
                slx_out = 2 * sd
                if d > 0:
                    ref = min(SL, self.o[x]) if k > 0 else SL
                    sal = ref - slx_out
                else:
                    ref = max(SL, self.o[x] + spr) if k > 0 else SL
                    sal = ref + slx_out
                motivo = "SL"
            else:
                slx_out = sd
                sal = TP - slx_out if d > 0 else TP + slx_out
                motivo = "TP"
        else:
            _, x, pb, motivo = fz
            slx_out = sd
            sal = pb - slx_out if d > 0 else pb + spr + slx_out
        x = int(x)
        nn = self.noches(int(self.t[f]), int(self.t[x]))
        neto = d * (sal - fill) - nn * spr
        coste = spr + slx_in + slx_out + nn * spr
        bruto = neto + coste
        return {"f": f, "x": x, "motivo": motivo, "ent": fill, "sal": sal, "SL": SL, "TP": TP,
                "noches": nn, "neto_p": neto, "coste_p": coste, "bruto_p": bruto}

    def fill_mercado(self, f, d):
        sd = desliz(self.m, self.o[f])
        return (self.o[f] + self.spr + sd, sd) if d > 0 else (self.o[f] - sd, sd)


# -------------------------------------------------------------------- conversión a USD (libro 10 $)
_CONVC = {}


def cierres_diarios(par, corte):
    key = (par, corte)
    if key not in _CONVC:
        d = cargar(par, corte)
        D = diarias(d, par)
        _CONVC[key] = (D["dia"], D["C"])
    return _CONVC[key]


def usd_por_unidad_precio(m, precio, dia, corte):
    """USD que vale un movimiento de 1,0 en el precio con 0,01 lote (1.000 u. base; 0,01 BTC/ETH)."""
    if m in CRIPTO:
        return 0.01
    base, quote = m[:3], m[3:]
    if quote == "USD":
        return 1000.0
    if base == "USD":
        return 1000.0 / precio
    par, div = CONV[quote]
    u, c = cierres_diarios(par, corte)
    k = max(int(np.searchsorted(u, dia, side="left")) - 1, 0)
    r = c[k]
    return 1000.0 / r if div else 1000.0 * r


# -------------------------------------------------------------------- señales y operaciones
def correr_mercado(m, hasta, corte, variantes=None):
    """Devuelve (DataFrame de operaciones de todas las variantes, dict de recuentos)."""
    M = Mercado(m, corte)
    V = M.V
    I = M.I
    variantes = variantes or list(VARIANTES)
    kV = M.k_dia(V["dia"])                    # régimen de cada 4H: diaria D-1
    filas = []
    rec = {"mercado": m, "picos_1m": M.npicos, "dias_malos": len(M.malos), "velas4h_incompletas": V["n_incompletas"],
           "velas4h": len(V["C"])}
    for nom in variantes:
        hip, p, dentro = VARIANTES[nom]
        cont = {"senales": 0, "ocupado": 0, "finde": 0, "sin_precio": 0, "tp_corto": 0, "pico": 0, "dia_malo": 0,
                "no_llena": 0, "ambas_mismo_min": 0, "rollover_23": 0, "fuera_periodo": 0}
        if hip in ("HT", "HR"):
            ops = _barras(M, hip, p, dentro, kV, hasta, cont)
        else:
            ops = _hv(M, p, dentro, hasta, cont)
        for o in ops:
            o["variante"] = nom
            o["mkt"] = m
        filas += ops
        rec[nom] = cont
    df = pd.DataFrame(filas)
    if len(df):
        df["t_ent"] = M.t[df.f.values]
        df["t_sal"] = M.t[df.x.values]
        df["usd_unidad"] = [usd_por_unidad_precio(m, e, dd, corte) for e, dd in
                            zip(df.ent.values, clave_dia(df.t_ent.values, m))]
    return df, rec


def _barras(M, hip, p, dentro, kV, hasta, cont):
    V = M.V; I = M.I; m = M.m
    nb = len(V["C"])
    val, ten, ran, com = etiquetas(I, kV, er_t=p.get("er_t", 0.35), adx_t=p.get("adx_t", 25),
                                   er_r=p.get("er_r", 0.20), adx_r=p.get("adx_r", 20))
    kk = np.maximum(kV, 0)
    if hip == "HT":
        dirn = I["dir"][kk]
        reg = ten if dentro else (val & ~ten)
        larga = reg & (dirn > 0) & (V["C"] > V["hi20"])
        corta = reg & (dirn < 0) & (V["C"] < V["lo20"])
    else:
        z = (V["C"] - V["sma"]) / V["atr"]
        reg = ran if dentro else (val & ~ran)
        larga = reg & (z <= -p["z"])
        corta = reg & (z >= p["z"])
    sen = np.nonzero(larga | corta)[0]
    ocup = -1
    ops = []
    for i in sen:
        if i < 20:
            continue
        d = 1 if larga[i] else -1
        target = int(V["fin"][i])
        roll = target % 1440 == 1320
        if roll:
            target += 60
        if target >= hasta:
            cont["fuera_periodo"] += 1
            continue
        cont["senales"] += 1
        f = M.idx_objetivo(target)
        if f < 0:
            cont["sin_precio"] += 1; continue
        if f <= ocup:
            cont["ocupado"] += 1; continue
        if M.finde(int(M.t[f])):
            cont["finde"] += 1; continue
        if (not M.cripto) and int(clave_dia(M.t[f], m)) in M.malos:
            cont["dia_malo"] += 1; continue
        atr = V["atr"][i]
        fill, sdi = M.fill_mercado(f, d)
        if hip == "HT":
            dist = 2.0 * atr
            TP = None
            tpd = None
            nmax = 30
        else:
            dist = 1.5 * atr
            TP = V["sma"][i]
            tpd = d * (TP - fill)
            if tpd < 0.5 * dist:
                cont["tp_corto"] += 1; continue
            nmax = 12
        res = _sim_barras(M, hip, i, f, d, fill, sdi, dist, TP, nmax)
        if M.tiene_pico(res["f"], res["x"]):
            cont["pico"] += 1
            ocup = res["x"]          # la posición existió; solo se excluye del recuento
            continue
        ocup = res["x"]
        cont["rollover_23"] += int(roll)
        res.update({"i": int(i), "dir": d, "R_p": dist, "atr4h": atr, "dist_sl": dist,
                    "dist_tp": (tpd if tpd is not None else np.nan)})
        # gemelas: misma entrada, misma geometría, ambas direcciones
        for dg in (1, -1):
            fg, sg = M.fill_mercado(f, dg)
            TPg = None if TP is None else fg + dg * tpd
            rg = _sim_barras(M, hip, i, f, dg, fg, sg, dist, TPg, nmax)
            res[f"gem{'L' if dg > 0 else 'S'}_bruto"] = rg["bruto_p"] / dist
            res[f"gem{'L' if dg > 0 else 'S'}_neto"] = rg["neto_p"] / dist
        ops.append(res)
    return ops


def _sim_barras(M, hip, i, f, d, fill, sdi, dist, TP, nmax):
    V = M.V
    nb = len(V["C"])
    SL = fill - dist if d > 0 else fill + dist
    forz = [M.viernes(int(M.t[f]))]
    j = i + nmax
    if j < nb:
        e = int(V["i1"][j])
        forz.append((e, e - 1, M.c[e - 1], "tiempo"))
    else:
        forz.append((M.n, M.n - 1, M.c[M.n - 1], "fin_datos"))
    if hip == "HT":
        jj = np.arange(i + 1, min(i + nmax, nb))
        if len(jj):
            if d > 0:
                sal = V["C"][jj] < V["lo10"][jj]
            else:
                sal = V["C"][jj] > V["hi10"][jj]
            if sal.any():
                j2 = int(jj[np.argmax(sal)])
                e = int(V["i1"][j2])
                if e < M.n:
                    forz.append((e, e, M.o[e], "canal"))
    r = M.simular(f, d, fill, sdi, SL, TP, forz)
    return r


def _hv(M, p, dentro, hasta, cont):
    I = M.I; D = M.D; m = M.m
    # días candidatos: claves de día con datos (después de la última diaria cuyo índice >= 249)
    dias = np.unique(clave_dia(M.t, m))
    k = M.k_dia(dias)
    val, ten, ran, com = etiquetas(I, k, pct_c=p["pct"])
    kk = np.maximum(k, 0)
    nr7 = I["nr7"][kk] & (k >= 0)
    if dentro:
        cond = com & (nr7 if p["nr7"] else True)
    else:
        cond = val & ~com & (nr7 if p["nr7"] else True)
    ops = []
    ocup = -1
    for di, ki in zip(dias[cond], k[cond]):
        di = int(di); ki = int(ki)
        wd = (di + 3) % 7
        if wd >= 5:                                   # sin entradas sábado/domingo
            cont["finde"] += 1; continue
        ini = di * 1440 - 60                          # 23:00 UTC del inicio del día D
        if wd == 0:
            ini = di * 1440                           # IMPL: lunes -> 00:00 (no hay entradas en domingo)
        fin = di * 1440 + 1255                        # 20:55 UTC del día D
        if fin >= hasta:
            cont["fuera_periodo"] += 1; continue
        cont["senales"] += 1
        if (not M.cripto) and di in M.malos:
            cont["dia_malo"] += 1; continue
        Hy, Ly = I["H"][ki], I["L"][ki]
        a = int(np.searchsorted(M.t, ini, side="left"))
        b = int(np.searchsorted(M.t, fin, side="left"))
        if a >= b:
            cont["sin_precio"] += 1; continue
        if a <= ocup:
            cont["ocupado"] += 1; continue
        spr = M.spr
        h = M.h[a:b]; l = M.l[a:b]
        tl = (h + spr) >= Hy                          # compra stop: el ask toca H(D-1)
        ts = l <= Ly                                  # venta stop: el bid toca L(D-1)
        ev = tl | ts
        if not ev.any():
            cont["no_llena"] += 1
            ocup = b - 1
            continue
        q = int(np.argmax(ev)); f = a + q
        if tl[q] and ts[q]:
            cont["ambas_mismo_min"] += 1
            # IMPL: se toma la orden cuyo nivel está más cerca de la apertura de ese minuto
            d = 1 if (Hy - (M.o[f] + spr)) <= (M.o[f] - Ly) else -1
        else:
            d = 1 if tl[q] else -1
        sd = desliz(m, M.o[f])
        sdi = 2 * sd
        if d > 0:
            fill = max(Hy, M.o[f] + spr) + sdi
            SL = Ly
        else:
            fill = min(Ly, M.o[f]) - sdi
            SL = Hy
        R = (Hy - Ly) + spr
        TP = fill + d * 2 * R
        forz = [M.salida_forzada_en(fin, "tiempo")]
        res = M.simular(f, d, fill, sdi, SL, TP, forz, solo_sl_primer_min=True)
        ocup = res["x"]
        if M.tiene_pico(res["f"], res["x"]):
            cont["pico"] += 1; continue
        dist_sl = d * (fill - SL)
        res.update({"i": di, "dir": d, "R_p": R, "atr4h": np.nan, "dist_sl": dist_sl, "dist_tp": 2 * R,
                    "H1": Hy, "L1": Ly})
        for dg in (1, -1):
            fg, sg = M.fill_mercado(f, dg)
            SLg = fg - dg * dist_sl
            TPg = fg + dg * 2 * R
            rg = M.simular(f, dg, fg, sg, SLg, TPg, forz)
            res[f"gem{'L' if dg > 0 else 'S'}_bruto"] = rg["bruto_p"] / R
            res[f"gem{'L' if dg > 0 else 'S'}_neto"] = rg["neto_p"] / R
        ops.append(res)
    return ops
