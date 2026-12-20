"""Indecisión -> fuerza -> continuidad (preregistro 6578861, sha256 6adbdfd0...).
Detector I/F, P1 (continuidad, controles, base, azar) y P2 (4 variantes con el motor validado de tres regímenes).
Tiempos: minutos UTC desde 1970. Nada >= 2023-01-01 se carga (corte de base.cargar).
IMPL (decisiones de implementación, declaradas):
 - velas: slots de reloj UTC; solo las completas (>= 80 % de minutos) forman la serie; I y F consecutivas = slots contiguos.
 - ATR14 Wilder sobre la serie de velas completas (TR con el cierre de la vela completa anterior).
 - base P1: C1 firmado con su color y dividido por el ATR de la vela ANTERIOR (misma convención que F, cuyo ATR es el de I).
 - horario de entrada (P1 y P2): 5m/15m/1H: minuto de entrada < 20:55 UTC; 4H: ni 21:00-23:59, ni sáb/dom, ni vie >= 20:55
   (la 4H que cierra a las 22:00 NO abre; no se retrasa a las 23:00).
 - salida por tiempo: cierre de la 12.ª vela COMPLETA contando la vela de entrada (C: F+12; R: vela del llenado + 11).
 - orden limitada R: válida desde el cierre de F durante 3 slots de reloj; solo llena en minutos con horario permitido;
   mientras está pendiente ocupa el mercado (una posición u orden por mercado/tf/variante). En el minuto de llenado solo cuenta el SL.
 - bloque: por la hora de cierre de F (= entrada C). DECIDIR [2010-01-01 (cripto 2017-09-01), 2018-12-22);
   VALIDAR cada año Y de 2019-2022: [Y-01-02, Y-12-22) (embargo 22-dic..1-ene en cada frontera de año).
"""
import sys, os
COD_TR = "/home/user/terminal-ballena/investigacion/tres_regimenes/codigo"
sys.path.insert(0, COD_TR)
import numpy as np, pandas as pd
from base import (CRIPTO, MAYORES, CRUCES, EXOTICOS, MERCADOS, cargar, clave_dia, spread, desliz, wilder, minuto,
                  CORTE_NO_EXAMEN, SEMILLA, SP)
from motor import Mercado, usd_por_unidad_precio

RAIZ = SP + "/indecision"
TRAB = RAIZ + "/trabajo"
RES = RAIZ + "/res"
TFS = {"5m": 5, "15m": 15, "1H": 60, "4H": 240}
MINC = {5: 4, 15: 12, 60: 48, 240: 192}
PARAM = {"base": dict(i_cuerpo=0.25, i_mecha=0.20, i_rmin=0.3, i_rmax=1.5, f_cuerpo=0.60, f_atr=1.0, f_mecha=0.20)}
PARAM["RL1"] = dict(PARAM["base"], i_cuerpo=0.35)
PARAM["RL2"] = dict(PARAM["base"], f_atr=0.7)
VARS = {"C-1R": ("C", 1.0), "C-2R": ("C", 2.0), "R-1R": ("R", 1.0), "R-2R": ("R", 2.0)}
FIN_DEC = minuto("2018-12-22")


def ini_dec(m):
    return minuto("2017-09-01") if m in CRIPTO else minuto("2010-01-01")


def periodo(e, m):
    """0 = fuera, 1 = DECIDIR, 2 = VALIDAR."""
    e = np.asarray(e)
    out = np.zeros(e.shape, np.int8)
    out[(e >= ini_dec(m)) & (e < FIN_DEC)] = 1
    for Y in (2019, 2020, 2021, 2022):
        out[(e >= minuto(f"{Y}-01-02")) & (e < minuto(f"{Y}-12-22"))] = 2
    return out


def anio(e):
    return pd.to_datetime(np.asarray(e) * 60, unit="s").year.values


def bloque_h(e):
    h = (np.asarray(e) % 1440) // 60
    return np.select([h < 7, h < 12, h < 17, h < 21], [0, 1, 2, 3], 4)


def permitido(t, tf):
    t = np.asarray(t)
    mod = t % 1440
    if tf < 240:
        return mod < 1255
    wd = ((t // 1440) + 3) % 7
    return (mod < 1260) & (wd < 5) & ~((wd == 4) & (mod >= 1255))


def dia_grupo(e):
    """Grupo para el error estándar: día de mercado con corte 22 UTC, igual para todos los mercados."""
    return (np.asarray(e) + 120) // 1440


def velas(d, tf):
    t = d["t"]
    off = 120 if tf == 240 else 0
    b = (t + off) // tf
    u, i0, n = np.unique(b, return_index=True, return_counts=True)
    i1 = i0 + n
    V = {"u": u, "ini": u * tf - off, "O": d["o"][i0], "H": np.maximum.reduceat(d["h"], i0),
         "L": np.minimum.reduceat(d["l"], i0), "C": d["c"][i1 - 1], "n": n, "i0": i0, "i1": i1}
    ok = n >= MINC[tf]
    nincompl = int((~ok).sum())
    V = {k: v[ok] for k, v in V.items()}
    C, H, L = V["C"], V["H"], V["L"]
    Cp = np.r_[np.nan, C[:-1]]
    tr = np.maximum(H - L, np.maximum(np.abs(H - Cp), np.abs(L - Cp)))
    tr[0] = H[0] - L[0]
    V["atr"] = wilder(tr)
    V["incompletas"] = nincompl
    return V


def etiquetas(V, p):
    """isI[j]: vela j es indecisión (ATR de j). Fd[k]: dirección de F en k respecto a k-1 (ATR de k-1), 0 si no.
    cons[k]: k-1 y k son slots contiguos."""
    O, H, L, C, atr = V["O"], V["H"], V["L"], V["C"], V["atr"]
    rng = H - L
    body = np.abs(C - O)
    uw = H - np.maximum(O, C)
    lw = np.minimum(O, C) - L
    isI = ((rng > 0) & (body <= p["i_cuerpo"] * rng) & (uw >= p["i_mecha"] * rng) & (lw >= p["i_mecha"] * rng)
           & (rng >= p["i_rmin"] * atr) & (rng <= p["i_rmax"] * atr))
    atrp = np.r_[np.nan, atr[:-1]]
    Hp = np.r_[np.nan, H[:-1]]; Lp = np.r_[np.nan, L[:-1]]
    comun = (body >= p["f_cuerpo"] * rng) & (body >= p["f_atr"] * atrp) & (rng > 0)
    bull = comun & (C > O) & ((H - C) <= p["f_mecha"] * rng) & (C > Hp)
    bear = comun & (C < O) & ((C - L) <= p["f_mecha"] * rng) & (C < Lp)
    Fd = np.where(bull, 1, np.where(bear, -1, 0)).astype(np.int8)
    cons = np.r_[False, V["u"][1:] == V["u"][:-1] + 1]
    return isI, Fd, cons


# ============================================================================ P1
def p1_mercado(M, V, tf, p, rng):
    m = M.m
    isI, Fd, cons = etiquetas(V, p)
    nb = len(V["C"])
    O, C, atr, u, i0, i1 = V["O"], V["C"], V["atr"], V["u"], V["i0"], V["i1"]
    k = np.arange(1, nb - 1)
    e = V["ini"][k] + tf
    cn = u[k + 1] == u[k] + 1
    blk = periodo(e, m)
    perm = permitido(e, tf)
    malo = np.zeros(len(k), bool)
    if not M.cripto:
        malo = np.isin(clave_dia(e, m), np.fromiter(M.malos, np.int64))
    atrp = atr[k - 1]
    rec = {}
    filas = []
    k3 = np.minimum(k + 3, nb - 1)
    c3ok = (k + 3 < nb) & (u[k3] == u[k] + 3)
    for grupo, sel in (("IF", (Fd[k] != 0) & isI[k - 1] & cons[k]), ("CTL", (Fd[k] != 0) & ~isI[k - 1] & cons[k])):
        r = {"patron": int(sel.sum())}
        s = sel & (blk > 0); r["en_periodo"] = int(s.sum())
        s2 = s & perm; r["fuera_horario"] = int((s & ~perm).sum())
        s3 = s2 & ~malo; r["dia_malo"] = int((s2 & malo).sum())
        s4 = s3 & cn; r["sin_vela_siguiente"] = int((s3 & ~cn).sum())
        kk = k[s4]
        pk = M.cpk[i1[kk + 1]] - M.cpk[i0[kk - 1]] > 0
        r["pico"] = int(pk.sum())
        kk = kk[~pk]
        r["validas"] = len(kk)
        rec[grupo] = r
        d = Fd[kk].astype(float)
        a = atr[kk - 1]
        C1 = d * (C[kk + 1] - C[kk]) / a
        kk3 = np.minimum(kk + 3, nb - 1)
        ok3 = c3ok[kk - 1] & ~(M.cpk[i1[kk3]] - M.cpk[i0[kk - 1]] > 0)
        C3 = np.where(ok3, d * (C[kk3] - C[kk]) / a, np.nan)
        mismo = np.sign(C[kk + 1] - O[kk + 1]) == d
        ee = V["ini"][kk] + tf
        filas.append(pd.DataFrame({"mkt": m, "tf": tf, "grupo": grupo, "k": kk, "e": ee, "dir": Fd[kk], "C1": C1, "C3": C3,
                                   "mismo": mismo, "blk": periodo(ee, m), "anio": anio(ee), "hb": bloque_h(ee),
                                   "dia": dia_grupo(ee)}))
    # base incondicional
    body = C[k] - O[k]
    bsel = (body != 0) & cn & (blk > 0) & perm & ~malo
    kb = k[bsel]
    pkb = M.cpk[i1[kb + 1]] - M.cpk[i0[kb]] > 0
    kb = kb[~pkb]
    eb = V["ini"][kb] + tf
    C1b = np.sign(C[kb] - O[kb]) * (C[kb + 1] - C[kb]) / atr[kb - 1]
    B = pd.DataFrame({"blk": periodo(eb, m), "anio": anio(eb), "hb": bloque_h(eb), "dia": dia_grupo(eb), "C1": C1b})
    rec["BASE"] = {"validas": len(B), "pico": int(pkb.sum())}
    base_dia = B.groupby(["blk", "dia"]).C1.agg(["size", "sum"]).reset_index()
    base_dia["mkt"] = m; base_dia["tf"] = tf
    base_est = B.groupby(["blk", "anio", "hb"]).C1.agg(["size", "sum", "mean"]).reset_index()
    base_est["mkt"] = m; base_est["tf"] = tf
    # momentos al azar: para cada señal I+F, 1000 sorteos del mismo mercado, tf, año, bloque y bloque horario
    S = filas[0]
    azar = {}
    for b in (1, 2):
        Sb = S[S.blk == b]
        tot = np.zeros(1000); n = 0; espera = 0.0
        if len(Sb):
            Bg = {key: g.C1.values for key, g in B[B.blk == b].groupby(["anio", "hb"])}
            for key, g in Sb.groupby(["anio", "hb"]):
                pool = Bg.get(key)
                if pool is None or len(pool) == 0:
                    continue
                ns = len(g)
                idx = rng.integers(0, len(pool), size=(1000, ns))
                tot += pool[idx].sum(axis=1)
                n += ns
                espera += ns * pool.mean()
        azar[b] = {"suma_sorteos": tot, "n": n, "suma_esperada": espera}
    return pd.concat(filas, ignore_index=True), base_dia, base_est, azar, rec


# ============================================================================ P2
def operar(M, V, tf, ks, dirs, var, cont, gemela):
    tipo, kR = VARS[var]
    t, o, h, l, c = M.t, M.o, M.h, M.l, M.c
    O, H, L, C, i0, i1, ini = V["O"], V["H"], V["L"], V["C"], V["i0"], V["i1"], V["ini"]
    nb = len(C)
    spr = M.spr
    malos = M.malos
    ocup = -1
    ops = []
    for k, d in zip(ks, dirs):
        k = int(k); d = int(d)
        e = int(ini[k] + tf)
        cont["senales"] += 1
        SL = min(L[k - 1], L[k]) if d > 0 else max(H[k - 1], H[k])
        if tipo == "C":
            f = M.idx_objetivo(e)
            if f < 0:
                cont["sin_precio"] += 1; continue
            if f <= ocup:
                cont["ocupado"] += 1; continue
            if not permitido(t[f], tf):
                cont["horario"] += 1; continue
            if (not M.cripto) and int(clave_dia(t[f], M.m)) in malos:
                cont["dia_malo"] += 1; continue
            fill, sdi = M.fill_mercado(f, d)
            # corrección 19-dic (v2): si el lado que dispara el SL (bid compras / ask ventas) ya está en o más allá del SL
            # al entrar, la entrada queda "más allá del SL" (MT5 la rechaza: stops inválidos) -> se cuenta y no se opera.
            if (d > 0 and o[f] <= SL) or (d < 0 and o[f] + spr >= SL):
                cont["entrada_tras_sl"] += 1; continue
            jx = k + 12
        else:
            a = int(np.searchsorted(t, e, side="left"))
            b = int(np.searchsorted(t, e + 3 * tf, side="left"))
            if a <= ocup:
                cont["ocupado"] += 1; continue
            if a >= b:
                cont["sin_precio"] += 1; continue
            lvl = 0.5 * (O[k] + C[k])
            toca = (l[a:b] + spr <= lvl) if d > 0 else (h[a:b] >= lvl)
            toca &= permitido(t[a:b], tf)
            if not toca.any():
                cont["no_llena"] += 1
                ocup = b - 1
                continue
            f = a + int(np.argmax(toca))
            if (not M.cripto) and int(clave_dia(t[f], M.m)) in malos:
                cont["dia_malo"] += 1; ocup = f; continue
            fill, sdi = lvl, 0.0
            if (d > 0 and lvl - spr <= SL) or (d < 0 and lvl + spr >= SL):     # corrección 19-dic (v2), ver arriba
                cont["entrada_tras_sl"] += 1; ocup = f; continue
            jx = int(np.searchsorted(i0, f, side="right")) - 1 + 11
        R = d * (fill - SL)
        if R <= 0:
            cont["entrada_tras_sl"] += 1; continue
        TP = fill + d * kR * R
        if jx < nb:
            ex = int(i1[jx]); forz = [(ex, ex - 1, c[ex - 1], "tiempo")]
        else:
            forz = [(M.n, M.n - 1, c[M.n - 1], "fin_datos")]
        if tf < 240:
            forz.append(M.salida_forzada_en(int(t[f] // 1440) * 1440 + 1255, "2055"))
        else:
            forz.append(M.viernes(int(t[f])))
        res = M.simular(f, d, fill, sdi, SL, TP, forz, solo_sl_primer_min=(tipo == "R"))
        ocup = res["x"]
        if M.tiene_pico(int(i0[k - 1]), res["x"]):
            cont["pico"] += 1; continue
        cont["operaciones"] += 1
        res.update({"k": k, "dir": d, "e": e, "R_p": R, "kR": kR, "sd": desliz(M.m, fill)})
        if gemela:
            for dg in (1, -1):
                fg, sg = M.fill_mercado(f, dg)
                SLg = fg - dg * R
                TPg = fg + dg * kR * R
                if (dg > 0 and o[f] <= SLg) or (dg < 0 and o[f] + spr >= SLg):
                    # corrección 19-dic (v2): SL de la gemela ya cruzado al entrar -> sale YA al precio real
                    # (bid/ask de la apertura) con desliz doble; antes el motor salía al nivel del SL (mejor que el mercado).
                    sal = o[f] - 2 * sg if dg > 0 else o[f] + spr + 2 * sg
                    ne = dg * (sal - fg)
                    rg = {"neto_p": ne, "bruto_p": ne + spr + 3 * sg}
                else:
                    rg = M.simular(f, dg, fg, sg, SLg, TPg, forz)
                res[f"gem{'L' if dg > 0 else 'S'}_b"] = rg["bruto_p"] / R
                res[f"gem{'L' if dg > 0 else 'S'}_n"] = rg["neto_p"] / R
        ops.append(res)
    return ops


def p2_mercado(M, V, tf, p, regla):
    m = M.m
    isI, Fd, cons = etiquetas(V, p)
    nb = len(V["C"])
    k = np.arange(1, nb)
    e = V["ini"][k] + tf
    blk = periodo(e, m)
    out = []
    rec = {}
    for grupo, sel in (("IF", (Fd[k] != 0) & isI[k - 1] & cons[k] & (blk > 0)),
                       ("CTL", (Fd[k] != 0) & ~isI[k - 1] & cons[k] & (blk > 0))):
        ks = k[sel]; ds = Fd[ks]
        for var in VARS:
            cont = {x: 0 for x in ("senales", "sin_precio", "ocupado", "horario", "dia_malo", "no_llena",
                                   "entrada_tras_sl", "pico", "operaciones")}
            ops = operar(M, V, tf, ks, ds, var, cont, gemela=(grupo == "IF"))
            rec[f"{regla}|{grupo}|{var}"] = cont
            if ops:
                df = pd.DataFrame(ops)
                df["grupo"] = grupo; df["var"] = var; df["regla"] = regla
                out.append(df)
    if out:
        df = pd.concat(out, ignore_index=True)
        df["mkt"] = m; df["tf"] = tf
        df["t_ent"] = M.t[df.f.values]; df["t_sal"] = M.t[df.x.values]
        df["blk"] = periodo(df.e.values, m)
        df["anio"] = anio(df.e.values)
        df["dia"] = dia_grupo(df.e.values)
        df["usd_unidad"] = [usd_por_unidad_precio(m, en, dd, CORTE_NO_EXAMEN) for en, dd in
                            zip(df.ent.values, clave_dia(df.t_ent.values, m))]
    else:
        df = pd.DataFrame()
    return df, rec
