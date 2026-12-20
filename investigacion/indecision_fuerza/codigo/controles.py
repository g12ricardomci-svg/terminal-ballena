"""§9 controles antes de mirar resultados: humo del detector (reconstrucción a mano con bucles Python), mirada al futuro
(1000 señales con datos cortados al cierre de F), velas agregadas (200 por tf con pandas.resample), lista de datos.
Uso: python3 -I controles.py"""
import sys, os, pickle, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from multiprocessing import Pool
from indec import *

M1D = SP + "/camino/trabajo/m1"
TFN = {v: k for k, v in TFS.items()}


def cargar_crudo(m):
    z = np.load(f"{M1D}/{m}.npz")
    t = z["t"].astype(np.int64)
    k = int(np.searchsorted(t, CORTE_NO_EXAMEN))
    return {x: z[x][:k] for x in ("t", "o", "h", "l", "c")} | {"t": t[:k]}


def ops_todas():
    fs = []
    for m in MERCADOS:
        o = pickle.load(open(f"{TRAB}/m_base_{m}.pkl", "rb"))
        for tfn, x in o["tf"].items():
            if len(x["P2"]):
                fs.append(x["P2"])
    return pd.concat(fs, ignore_index=True)


def fmt(t):
    return str(pd.to_datetime(int(t) * 60, unit="s"))


# --------------------------------------------------------------- humo: reconstrucción a mano
def vela_mano(d, ini, tf):
    t = d["t"]
    sel = [j for j in range(int(np.searchsorted(t, ini)), int(np.searchsorted(t, ini + tf)))]
    O = d["o"][sel[0]]; C = d["c"][sel[-1]]
    H = max(d["h"][j] for j in sel); L = min(d["l"][j] for j in sel)
    return O, H, L, C, len(sel)


def atr_mano(d, tf, hasta_ini):
    """ATR14 Wilder con un bucle sobre las velas completas cuyo inicio <= hasta_ini (agrupación con pandas)."""
    off = 120 if tf == 240 else 0
    t = d["t"]
    k = int(np.searchsorted(t, hasta_ini + tf))
    s = pd.DataFrame({"g": (t[:k] + off) // tf, "o": d["o"][:k], "h": d["h"][:k], "l": d["l"][:k], "c": d["c"][:k]})
    g = s.groupby("g").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), n=("o", "size"))
    g = g[g.n >= MINC[tf]]
    atr = None; cp = None
    for r in g.itertuples():
        tr = r.h - r.l if cp is None else max(r.h - r.l, abs(r.h - cp), abs(r.l - cp))
        atr = tr if atr is None else atr + (tr - atr) / 14.0
        cp = r.c
    return atr


def sim_mano(d, m, f, dr, fill, SL, TP, t_tiempo, t_forzada, tf, limitada):
    """Bucle minuto a minuto. t_tiempo: fin (excl) de la 12.ª vela; t_forzada: 20:55 o viernes 20:55."""
    t, o, h, l, c = d["t"], d["o"], d["h"], d["l"], d["c"]
    spr = spread(m); sd = desliz(m, fill)
    j = f
    while True:
        tj = t[j]
        if tj >= t_forzada:
            # forzada: apertura del primer minuto >= objetivo si llega en <= 60 min; si no, cierre del anterior
            if tj - t_forzada <= 60:
                pb = o[j]; xi = j
            else:
                pb = c[j - 1]; xi = j - 1
            sal = pb - sd if dr > 0 else pb + spr + sd
            return sal, xi, "forzada"
        if tj >= t_tiempo:
            pb = c[j - 1]
            sal = pb - sd if dr > 0 else pb + spr + sd
            return sal, j - 1, "tiempo"
        if dr > 0:
            hsl = l[j] <= SL; htp = h[j] >= TP
        else:
            hsl = h[j] + spr >= SL; htp = l[j] + spr <= TP
        if limitada and j == f:
            htp = False
        if hsl:
            if dr > 0:
                ref = SL if j == f else min(SL, o[j]); return ref - 2 * sd, j, "SL"
            ref = SL if j == f else max(SL, o[j] + spr); return ref + 2 * sd, j, "SL"
        if htp:
            return (TP - sd if dr > 0 else TP + sd), j, "TP"
        j += 1


def humo_una(d, r, V_i0_next):
    m, tf = r.mkt, int(r.tf)
    e = int(r.e)
    iniF = e - tf; iniI = iniF - tf
    OI, HI, LI, CI, nI = vela_mano(d, iniI, tf)
    OF, HF, LF, CF, nF = vela_mano(d, iniF, tf)
    atr = atr_mano(d, tf, iniI)
    rI = HI - LI; rF = HF - LF
    condI = [abs(CI - OI) <= 0.25 * rI, HI - max(OI, CI) >= 0.2 * rI, min(OI, CI) - LI >= 0.2 * rI,
             rI >= 0.3 * atr, rI <= 1.5 * atr, nI >= MINC[tf]]
    dr = 1 if CF > OF else -1
    condF = [abs(CF - OF) >= 0.6 * rF, abs(CF - OF) >= atr,
             (HF - CF <= 0.2 * rF) if dr > 0 else (CF - LF <= 0.2 * rF),
             (CF > HI) if dr > 0 else (CF < LI), nF >= MINC[tf]]
    spr = spread(m)
    t = d["t"]
    SL = min(LI, LF) if dr > 0 else max(HI, HF)
    limitada = r["var"].startswith("R")
    kR = 1.0 if r["var"].endswith("1R") else 2.0
    if not limitada:
        f = int(np.searchsorted(t, e))
        sd = desliz(m, d["o"][f])
        fill = d["o"][f] + spr + sd if dr > 0 else d["o"][f] - sd
    else:
        lvl = 0.5 * (OF + CF)
        f = None
        for j in range(int(np.searchsorted(t, e)), int(np.searchsorted(t, e + 3 * tf))):
            ok_h = permitido(t[j], tf)
            if ok_h and ((dr > 0 and d["l"][j] + spr <= lvl) or (dr < 0 and d["h"][j] >= lvl)):
                f = j; break
        fill = lvl
    R = dr * (fill - SL)
    TP = fill + dr * kR * R
    # 12.ª vela completa contando la de entrada: se recorre la lista de velas completas
    off = 120 if tf == 240 else 0
    b0 = (t[f] + off) // tf
    cnt = 0; bb = b0; fin12 = None
    while cnt < 12:
        a_ = bb * tf - off
        n_ = int(np.searchsorted(t, a_ + tf)) - int(np.searchsorted(t, a_))
        if n_ >= MINC[tf]:
            cnt += 1
            if cnt == 12:
                fin12 = int(t[int(np.searchsorted(t, a_ + tf)) - 1]) + 1
        bb += 1
        if bb - b0 > 5000:
            break
    if tf < 240:
        tforz = (int(t[f]) // 1440) * 1440 + 1255
    else:
        dn = int(t[f]) // 1440; wd = (dn + 3) % 7
        tforz = (dn + (4 - wd) % 7) * 1440 + 1255
    sal, xi, mot = sim_mano(d, m, f, dr, fill, SL, TP, fin12, tforz, tf, limitada)
    noches = (int(t[xi]) - 1260) // 1440 - (int(t[f]) - 1260) // 1440   # cada 21:00 UTC cruzada = 1 spread
    neto = dr * (sal - fill) - noches * spr
    chk = {"I_ok": all(condI), "F_ok": all(condF), "dir": dr == r.dir, "ent": abs(fill - r.ent) < 1e-9,
           "SL": abs(SL - r.SL) < 1e-9, "TP": abs(TP - r.TP) < 1e-9, "sal": abs(sal - r.sal) < 1e-9,
           "t_ent": int(t[f]) == int(r.t_ent), "t_sal": int(t[xi]) == int(r.t_sal), "neto": abs(neto - r.neto_p) < 1e-9}
    log = (f"{m} {TFN[tf]} {r['var']} I {fmt(iniI)} O/H/L/C {OI:.5f}/{HI:.5f}/{LI:.5f}/{CI:.5f} | F {fmt(iniF)} "
           f"{OF:.5f}/{HF:.5f}/{LF:.5f}/{CF:.5f} | ATR {atr:.5f} dir {dr:+d} | entrada {fmt(t[f])} {fill:.5f} SL {SL:.5f} "
           f"TP {TP:.5f} R {R:.5f} | salida {fmt(t[xi])} {sal:.5f} {mot} (motor: {r.motivo}) | coste {r.coste_p:.5f} "
           f"({r.coste_p / r.R_p:.3f} R) neto {neto / R:+.3f} R")
    return chk, log


def humo():
    ops = ops_todas()
    IF = ops[(ops.grupo == "IF")]
    rng = np.random.default_rng(SEMILLA)
    lineas = []; todo_ok = True
    por_m = {}
    elegidas = []
    for tf in TFS.values():
        x = IF[(IF.tf == tf) & (IF["var"] == "C-1R")].sort_values("e")
        lineas.append(f"\n## {TFN[tf]}: operaciones I+F C-1R = {len(x)} (C-2R {len(IF[(IF.tf == tf) & (IF['var'] == 'C-2R')])}, "
                      f"R-1R {len(IF[(IF.tf == tf) & (IF['var'] == 'R-1R')])}, R-2R {len(IF[(IF.tf == tf) & (IF['var'] == 'R-2R')])})")
        elegidas += [("primera", x.iloc[0]), ("última", x.iloc[-1]), ("azar", x.iloc[int(rng.integers(len(x)))])]
        y = IF[(IF.tf == tf) & (IF["var"] == "R-1R")]
        elegidas += [("limitada", y.iloc[int(rng.integers(len(y)))]) for _ in range(2)]
    for nom, r in elegidas:
        if r.mkt not in por_m:
            por_m[r.mkt] = cargar_crudo(r.mkt)
        chk, log = humo_una(por_m[r.mkt], r, None)
        ok = all(chk.values()); todo_ok &= ok
        lineas.append(f"- [{nom}] {'OK' if ok else 'FALLO ' + str({a: bool(b) for a, b in chk.items()})} :: {log}")
    return todo_ok, lineas, IF


# --------------------------------------------------------------- mirada al futuro
def trunc_mercado(args):
    m, filas = args
    d = cargar_crudo(m)
    malos = []
    for r in filas:
        tf = int(r["tf"]); e = int(r["e"])
        k = int(np.searchsorted(d["t"], e))
        dc = {x: d[x][:k] for x in d}
        V = velas({"t": dc["t"], "o": dc["o"].astype(float), "h": dc["h"].astype(float), "l": dc["l"].astype(float),
                   "c": dc["c"].astype(float)}, tf)
        isI, Fd, cons = etiquetas(V, PARAM["base"])
        kk = len(V["C"]) - 1
        dr = int(Fd[kk])
        ok = {"F_ultima": int(V["ini"][kk]) == e - tf, "I": bool(isI[kk - 1]), "F": dr == int(r["dir"]), "cons": bool(cons[kk])}
        atrI = V["atr"][kk - 1]
        SL = min(V["L"][kk - 1], V["L"][kk]) if dr > 0 else max(V["H"][kk - 1], V["H"][kk])
        ok["SL"] = abs(SL - r["SL"]) < 1e-9
        ok["ATR"] = abs(atrI - r["atrI"]) < 1e-12 * max(1, abs(atrI))
        spr = spread(m)
        if r["var"].startswith("C"):
            f = k  # primer minuto >= e en datos completos
            sd = desliz(m, float(d["o"][f]))
            fill = d["o"][f] + spr + sd if dr > 0 else d["o"][f] - sd
        else:
            fill = 0.5 * (V["O"][kk] + V["C"][kk])
        ok["ent"] = abs(fill - r["ent"]) < 1e-9
        R = dr * (fill - SL); kR = 1.0 if r["var"].endswith("1R") else 2.0
        ok["TP"] = abs(fill + dr * kR * R - r["TP"]) < 1e-9
        if not all(ok.values()):
            malos.append({"mkt": m, "tf": tf, "e": e, "var": r["var"], **{a: bool(b) for a, b in ok.items()}})
    return len(filas), malos


def agreg_mercado(args):
    m, pedidos = args
    d = cargar_crudo(m)
    df = pd.DataFrame({"o": d["o"], "h": d["h"], "l": d["l"], "c": d["c"]},
                      index=pd.to_datetime(d["t"] * 60, unit="s"))
    malos = 0; n = 0
    for tf, inis in pedidos.items():
        rs = df.resample(f"{tf}min", offset=("2h" if tf == 240 else None), label="left", closed="left").agg(
            {"o": "first", "h": "max", "l": "min", "c": "last"})
        cnt = df.o.resample(f"{tf}min", offset=("2h" if tf == 240 else None), label="left", closed="left").size()
        V = velas({"t": d["t"], "o": d["o"].astype(float), "h": d["h"].astype(float), "l": d["l"].astype(float),
                   "c": d["c"].astype(float)}, tf)
        pos = {int(a): j for j, a in enumerate(V["ini"])}
        for a in inis:
            j = pos[int(a)]
            ts = pd.to_datetime(int(a) * 60, unit="s")
            row = rs.loc[ts]
            n += 1
            if not (abs(row.o - V["O"][j]) < 1e-12 and abs(row.h - V["H"][j]) < 1e-12 and abs(row.l - V["L"][j]) < 1e-12
                    and abs(row.c - V["C"][j]) < 1e-12 and int(cnt.loc[ts]) == int(V["n"][j]) and cnt.loc[ts] >= MINC[tf]):
                malos += 1
    return n, malos


if __name__ == "__main__":
    out = []
    ok_h, lin, IF = humo()
    out.append(f"# E0 · Humo del detector — {'PASA' if ok_h else 'FALLA'}")
    out += lin
    if len(sys.argv) > 1 and sys.argv[1] == "solo_humo":
        open(f"{RES}/controles_humo.md", "w").write("\n".join(out) + "\n")
        print("\n".join(out)); sys.exit(0)
    # mirada al futuro: 1000 operaciones I+F al azar (todas las tf y variantes)
    rng = np.random.default_rng(SEMILLA)
    allm = []
    for m in MERCADOS:
        o = pickle.load(open(f"{TRAB}/m_base_{m}.pkl", "rb"))
        for tfn, x in o["tf"].items():
            V = None
            P2 = x["P2"]
            if len(P2):
                allm.append(P2[P2.grupo == "IF"])
    A = pd.concat(allm, ignore_index=True)
    S = A.iloc[rng.choice(len(A), 1000, replace=False)].copy()
    # ATR de I guardado: se recalcula con los datos completos
    atrs = []
    cache = {}
    for r in S.itertuples():
        key = (r.mkt, r.tf)
        if key not in cache:
            cache[key] = velas(cargar(r.mkt), int(r.tf))
        V = cache[key]
        atrs.append(V["atr"][int(r.k) - 1])
        if len(cache) > 6:
            cache.pop(next(iter(cache)))
    S["atrI"] = atrs
    trabajos = [(m, g.to_dict("records")) for m, g in S.groupby("mkt")]
    with Pool(4) as p:
        rr = p.map(trunc_mercado, trabajos, chunksize=1)
    ntot = sum(a for a, _ in rr); malos = [b for _, bb in rr for b in bb]
    out.append(f"\n# Mirada al futuro (datos cortados al cierre de F): {ntot - len(malos)}/{ntot} coinciden")
    out += [json.dumps(x) for x in malos[:20]]
    # velas agregadas: 200 por tf (al azar entre todas las velas completas de todos los mercados)
    sel = {}
    for tf in TFS.values():
        ms = rng.choice(MERCADOS, 200)
        for m in ms:
            sel.setdefault(m, {}).setdefault(tf, 0)
            sel[m][tf] += 1
    pedidos = []
    for m, dd in sel.items():
        d = cargar(m)
        q = {}
        for tf, nn in dd.items():
            V = velas(d, tf)
            q[tf] = V["ini"][rng.choice(len(V["ini"]), nn, replace=False)].tolist()
        pedidos.append((m, q))
    with Pool(4) as p:
        rr = p.map(agreg_mercado, pedidos, chunksize=1)
    n = sum(a for a, _ in rr); mal = sum(b for _, b in rr)
    out.append(f"\n# Velas agregadas contra pandas.resample: {n - mal}/{n} coinciden (200 por tf)")
    open(f"{RES}/controles.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))
