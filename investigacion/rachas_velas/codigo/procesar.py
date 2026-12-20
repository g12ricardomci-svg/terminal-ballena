"""Procesa UN mercado en UN bloque. Uso: python3 -I procesar.py MERCADO BLOQUE
Salida: trabajo/<BLOQUE>/<MERCADO>.pkl (P1 por dia, operaciones P2, gemelas al azar, exclusiones, controles)."""
import os, sys, pickle, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from comun import *
from nucleo import cargar, diario, velas, ventana_any, simular

FIN_DIA = 20 * 60 + 55          # cierre forzoso 20:55 UTC


def guardas(bloque, m):
    if bloque == "VALIDAR" and not os.path.exists(f"{TRAB}/VALIDAR_ABIERTO"):
        sys.exit("VALIDAR no esta abierto (falta congelar el codigo)")
    if bloque == "EXAMEN":
        if not os.path.exists(f"{TRAB}/EXAMEN_ABIERTO"):
            sys.exit("EXAMEN no esta abierto")
        if os.path.exists(f"{TRAB}/EXAMEN/{m}.pkl") or os.path.exists(f"{TRAB}/EXAMEN/{m}.enmarcha"):
            sys.exit("EXAMEN de este mercado ya se proceso: prohibida la segunda apertura")
        open(f"{TRAB}/EXAMEN/{m}.enmarcha", "x").close()


def fecha_ok(m, bloque, dia):
    lo, hi = BLOQUES[bloque]
    ok = (dia >= lo) & (dia <= hi)
    if m in CRIPTO:
        ok &= dia >= INICIO_CRIPTO
    return ok


def anio(dia):
    return dia.astype("datetime64[D]").astype("datetime64[Y]").astype(int) + 1970


def main(m, bloque):
    os.makedirs(f"{TRAB}/{bloque}", exist_ok=True)
    guardas(bloque, m)
    t0 = time.time()
    rng = np.random.default_rng([SEED, MERCADOS.index(m), list(BLOQUES).index(bloque)])
    t, o, h, l, c = cargar(m, bloque)
    dk, pico, malo, _ = diario(m, t, h, l, c)
    s = spread(m)
    out = {"mercado": m, "bloque": bloque, "p1": {}, "p1_estratos": {}, "ops": {}, "gem": {}, "excl": [],
           "ctrl_azar_real": [], "ctrl_futuro": [], "ctrl_velas": []}
    for tf in TFS:
        V = velas(t, o, h, l, c, tf, pico, malo)
        nb = len(V["col"])
        k = np.arange(nb - 1)
        nx = k + 1
        hay = V["adj"][nx]                                     # la siguiente existe, pegada y completa
        te = np.where(hay, t[V["ini"][np.minimum(nx, nb - 1)]], 0)
        dia = te // 1440
        mod = te % 1440
        hb = bloque_hora(mod // 60)
        fok = hay & fecha_ok(m, bloque, dia)
        yr = anio(dia)
        col = V["col"]; run = V["run"]
        pk = V["pico"]; ml = V["malo"]
        # ---------------- P1 ----------------
        opp = (col[nx] == -col[k])
        dj = (col[nx] == 0)
        base_ok = fok & (col[k] != 0) & (hb < 4) & ~ventana_any(pk, k, 0, 1) & ~ventana_any(ml, k, 0, 1)
        dkey = (te + 120) // 1440
        filas = []
        for r in range(0, 9):
            if r == 0:
                sel = base_ok
            else:
                cand = fok & (run[k] == r) & (hb < 4)
                exp_ = ventana_any(pk, k, -(r - 1), 1)
                exm = ventana_any(ml, k, -(r - 1), 1)
                sel = cand & ~exp_ & ~exm
                if r in (2, 3, 4):
                    out["excl"].append(dict(tf=tf, r=r, que="P1", candidatas=int(cand.sum()),
                                            pico=int((cand & exp_).sum()), dia_incompleto=int((cand & ~exp_ & exm).sum()),
                                            quedan=int(sel.sum())))
            ii = np.flatnonzero(sel)
            key = pd.DataFrame({"dk": dkey[ii], "hb": hb[ii], "yr": yr[ii], "n": 1, "opp": opp[ii].astype(int),
                                "dj": dj[ii].astype(int)})
            g = key.groupby(["dk", "hb", "yr"], sort=True)[["n", "opp", "dj"]].sum().reset_index()
            g["r"] = r
            filas.append(g)
        out["p1"][tf] = pd.concat(filas, ignore_index=True)
        # control "momento al azar" con codigo independiente (1 sorteo real por N)
        p1t = out["p1"][tf]
        for N in NS:
            sg = p1t[p1t.r == N].groupby(["yr", "hb"]).n.sum()
            bs = p1t[p1t.r == 0].groupby(["yr", "hb"])[["n", "opp"]].sum()
            esper = 0.0; ntot = 0; hits = 0
            for (y_, h_), n_s in sg.items():
                pool = np.flatnonzero(base_ok & (yr == y_) & (hb == h_))
                if len(pool) == 0:
                    continue
                pick = rng.choice(pool, n_s, replace=True)
                bt = V["bt"][pick]
                a1 = np.searchsorted(t, bt); b1 = np.searchsorted(t, bt + tf)
                a2 = np.searchsorted(t, bt + tf); b2 = np.searchsorted(t, bt + 2 * tf)
                c1 = np.sign(c[b1 - 1] - o[a1]); c2 = np.sign(c[b2 - 1] - o[a2])
                hits += int((c2 == -c1).sum()); ntot += n_s
                esper += n_s * bs.loc[(y_, h_), "opp"] / bs.loc[(y_, h_), "n"]
            out["ctrl_azar_real"].append(dict(tf=tf, N=N, n=ntot, azar_real=hits / max(ntot, 1),
                                              base_mismos_estratos=esper / max(ntot, 1)))
        # ---------------- P2 ----------------
        e0_all = V["O"][np.minimum(nx, nb - 1)]
        i0_all = V["ini"][np.minimum(nx, nb - 1)]
        atr = V["atr"]
        for N in NS:
            cand = fok & (run[k] == N) & (mod < FIN_DIA)
            exp_ = ventana_any(pk, k, -(N - 1), 1); exm = ventana_any(ml, k, -(N - 1), 1)
            okatr = np.isfinite(atr[k])
            sel = cand & ~exp_ & ~exm & okatr
            ex = dict(tf=tf, r=N, que="P2", candidatas=int(cand.sum()), pico=int((cand & exp_).sum()),
                      dia_incompleto=int((cand & ~exp_ & exm).sum()), sin_atr=int((cand & ~exp_ & ~exm & ~okatr).sum()),
                      quedan=int(sel.sum()))
            ks = np.flatnonzero(sel)
            c0 = col[ks].astype(int)
            maxH = np.max([V["H"][ks - j] for j in range(N)], axis=0)
            minL = np.min([V["L"][ks - j] for j in range(N)], axis=0)
            e0 = e0_all[ks]; i0 = i0_all[ks]; a = atr[ks]
            tes = te[ks]; dfin = (tes // 1440) * 1440 + FIN_DIA
            bt1 = V["bt"][ks + 1]
            slip = desliz(m, e0) if m in CRIPTO else np.full(len(ks), desliz(m, 1.0))
            for Vn in VARS:
                L = tf if Vn == "V1" else 10 * tf
                tend = np.minimum(bt1 + L, dfin)
                for D in DIRS:
                    d = -c0 if D == "CONTRA" else c0
                    if Vn == "V2":
                        slp = np.where(d > 0, minL, maxH)
                        R = np.where(d > 0, e0 - slp, slp - e0)
                        tpp = e0 + d * R
                    else:
                        R = a.copy()
                        slp = e0 - d * R
                        tpp = e0 + d * R if Vn == "V3" else np.full(len(ks), np.nan)
                    okR = R > 0
                    ex[f"hueco_{Vn}_{D}"] = int((~okR).sum())
                    w = np.flatnonzero(okR)
                    n1, tipo1, tfin1, pkw = simular(t, o, h, l, c, pico, i0[w], tend[w], d[w], e0[w], slp[w], tpp[w],
                                                    s, slip[w], L)
                    ex[f"pico_op_{Vn}_{D}"] = int(pkw.sum())
                    w2 = np.flatnonzero(~pkw)
                    # una sola posicion por mercado y temporalidad (dentro de esta combinacion)
                    keep = np.zeros(len(w2), bool); libre = -1
                    tes_w = tes[w][w2]; tf_w = tfin1[w2]
                    for j in range(len(w2)):
                        if tes_w[j] >= libre:
                            keep[j] = True; libre = tf_w[j]
                    ex[f"ignoradas_{Vn}_{D}"] = int((~keep).sum())
                    wk = w[w2[keep]]
                    sel_w = w2[keep]
                    n2, tipo2, _, _ = simular(t, o, h, l, c, pico, i0[wk], tend[wk], d[wk], e0[wk], slp[wk], tpp[wk],
                                              2 * s, 2 * slip[wk], L)
                    n0, tipo0, _, _ = simular(t, o, h, l, c, pico, i0[wk], tend[wk], d[wk], e0[wk], slp[wk], tpp[wk],
                                              0.0, 0 * slip[wk], L)
                    Rk = R[wk]
                    tipo = tipo1[sel_w]
                    coste = (s + slip[wk] * np.where(tipo == 1, 3, 2)) / Rk
                    ops = dict(te=tes[wk].astype(np.int64), dk=((tes[wk] + 120) // 1440).astype(np.int32),
                               yr=yr[ks][wk].astype(np.int16), hb=hb[ks][wk].astype(np.int8),
                               net=(n1[sel_w] / Rk).astype(np.float32), net2=(n2 / Rk).astype(np.float32),
                               bruto=(n0 / Rk).astype(np.float32), coste=coste.astype(np.float32),
                               tipo=tipo, R=Rk.astype(np.float64), Ratr=(Rk / a[wk]).astype(np.float32),
                               e0=e0[wk].astype(np.float64), k=ks[wk].astype(np.int64))
                    out["ops"][(N, tf, Vn, D)] = ops
            out["excl"].append(ex)
        # ---------------- gemelas al azar (P2 criterio 8) ----------------
        elig = hay & fecha_ok(m, bloque, dia) & (mod < FIN_DIA) & ~ventana_any(pk, k, 0, 1) & \
            ~ventana_any(ml, k, 0, 1) & np.isfinite(atr[k])
        est_all = (yr * 10 + hb)
        for key, ops in out["ops"].items():
            if key[1] != tf or len(ops["net"]) == 0:
                continue
            N_, _, Vn, D = key
            L = tf if Vn == "V1" else 10 * tf
            est = ops["yr"].astype(int) * 10 + ops["hb"]
            picks, ratios, estp = [], [], []
            for e in np.unique(est):
                n_s = int((est == e).sum())
                pool = np.flatnonzero(elig & (est_all == e))
                if len(pool) == 0:
                    continue
                picks.append(rng.choice(pool, 2 * n_s, replace=True))
                ratios.append(rng.choice(ops["Ratr"][est == e], 2 * n_s, replace=True) if Vn == "V2"
                              else np.ones(2 * n_s))
                estp.append(np.full(2 * n_s, e))
            pk_ = np.concatenate(picks); rt = np.concatenate(ratios).astype(float); ep = np.concatenate(estp)
            d = np.where(rng.random(len(pk_)) < 0.5, 1, -1)
            e0 = e0_all[pk_]; R = rt * atr[pk_]
            tes = te[pk_]; dfin = (tes // 1440) * 1440 + FIN_DIA
            tend = np.minimum(V["bt"][pk_ + 1] + L, dfin)
            slp = e0 - d * R
            tpp = np.full(len(pk_), np.nan) if Vn == "V1" else e0 + d * R
            slip = desliz(m, e0) if m in CRIPTO else np.full(len(pk_), desliz(m, 1.0))
            nn, _, _, pkw = simular(t, o, h, l, c, pico, i0_all[pk_], tend, d, e0, slp, tpp, s, slip, L)
            out["gem"][key] = dict(net=(nn / R)[~pkw].astype(np.float32), est=ep[~pkw].astype(np.int32))
        # ---------------- controles (solo DECIDIR) ----------------
        if bloque == "DECIDIR":
            if tf > 1:      # velas agregadas con otro codigo (pandas)
                df = pd.DataFrame({"o": o, "h": h, "l": l, "c": c}, index=pd.Index(t, name="t"))
                comp = np.flatnonzero(V["comp"])
                for kk in rng.choice(comp, 8, replace=False):
                    btk = int(V["bt"][kk])
                    sub = df.loc[btk:btk + tf - 1]
                    ref = (sub.o.iloc[0], sub.h.max(), sub.l.min(), sub.c.iloc[-1])
                    mio = (V["O"][kk], V["H"][kk], V["L"][kk], V["C"][kk])
                    out["ctrl_velas"].append(dict(tf=tf, bt=btk, igual=bool(ref == mio)))
            for N in NS:
                key = (N, tf, "V2", "CONTRA")
                ops = out["ops"][key]
                if len(ops["k"]) == 0:
                    continue
                for j in rng.choice(len(ops["k"]), 5, replace=False):
                    kk = int(ops["k"][j])
                    cut = int(V["bt"][kk]) + tf
                    nc = np.searchsorted(t, cut)
                    W = velas(t[:nc], o[:nc], h[:nc], l[:nc], c[:nc], tf)
                    q = len(W["col"]) - 1
                    ok = (W["bt"][q] == V["bt"][kk]) and (W["run"][q] == N) and \
                         np.array_equal(W["col"][q - N + 1:q + 1], col[kk - N + 1:kk + 1]) and \
                         (W["atr"][q] == atr[kk]) and \
                         (W["H"][q - N + 1:q + 1].max() == V["H"][kk - N + 1:kk + 1].max()) and \
                         (W["L"][q - N + 1:q + 1].min() == V["L"][kk - N + 1:kk + 1].min())
                    R_ = ops["R"][j]
                    d_ = -int(col[kk])
                    sl_ = (W["H"][q - N + 1:q + 1].max() if d_ < 0 else W["L"][q - N + 1:q + 1].min())
                    ok = ok and (abs(abs(ops["e0"][j] - sl_) - R_) == 0)
                    out["ctrl_futuro"].append(dict(tf=tf, N=N, k=kk, igual=bool(ok)))
        del V
    out["seg"] = time.time() - t0
    with open(f"{TRAB}/{bloque}/{m}.pkl.tmp", "wb") as f:
        pickle.dump(out, f, protocol=4)
    os.replace(f"{TRAB}/{bloque}/{m}.pkl.tmp", f"{TRAB}/{bloque}/{m}.pkl")
    if bloque == "EXAMEN":
        os.remove(f"{TRAB}/EXAMEN/{m}.enmarcha")
    print(m, bloque, f"{out['seg']:.0f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
