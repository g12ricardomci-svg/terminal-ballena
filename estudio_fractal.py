# -*- coding: utf-8 -*-
"""
🧭 LABORATORIO FRACTAL (pedido del usuario, 10-dic-2026): "prueba el fractal en el examen, como un científico".
Lectura de VARIAS pantallas a la vez, cada una con UN trabajo (igual que el panel del Ballena Escáner):
   CLIMA (2 temporalidades grandes) · ZONA · PLAN (índice del escáner) · PUERTA (tipo de vela que acaba de cerrar).
Dos escaleras:
   A) EXACTA:   puerta 15m · plan 1H · zona 12H · clima D y 2D   (Oro, BTC, ETH: los que tienen 15m largos)
   B) ESCALADA: puerta 1H  · plan 4H · zona 2D  · clima 4D y 8D  (los 15 mercados, ~2 años)   ← el fractal es ×4
Todas las pantallas se leen con su última vela YA CERRADA al cierre de la vela de entrada (como Pine con [1]).
Se prueban ~1.300 variantes (qué tan estricto es cada trabajo, TP y SL). Disciplina contra el autoengaño:
   ENTRENAMIENTO antes del corte → se elige la mejor · EXAMEN CIEGO después · CONTROL DEL AZAR (dirección a la suerte,
   misma vela, mismo SL/TP) con Bonferroni · CORDURA en PASEOS AL AZAR. No envía nada.
"""
import itertools
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import ballena_escaner as be
from estudio_aviso import paseo_azar, resumen, simular

RNG = np.random.default_rng(2012)
ESCALERAS = {
    "A exacta (15m·1H·12H·D·2D)": dict(base="15min", plan="1h", zona="12h", clima=("1D", "2D"),
                                       corte=pd.Timestamp("2026-09-15", tz="UTC")),
    "B escalada ×4 (1H·4H·2D·4D·8D)": dict(base="1h", plan="4h", zona="2D", clima=("4D", "8D"),
                                           corte=pd.Timestamp("2026-07-01", tz="UTC")),
}


def rs(df, regla):
    kw = dict(origin="epoch") if regla.endswith(("h", "min")) else {}
    return df.resample(regla, label="left", closed="left", **kw).agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


def tipo_vela(df):
    """Igual que velaTF() del Pine: ±1 giro fuerte · ±2 envolvente · ±3 rechazo con mecha · ±4 giro débil · 9 doji · 0."""
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    o1, h1, l1, c1 = (np.r_[np.nan, x[:-1]] for x in (o, h, l, c))
    rg, cu = h - l, np.abs(c - o)
    with np.errstate(invalid="ignore", divide="ignore"):
        pos = np.where(rg > 0, (c - l) / rg, 0.5)
        ms, mi = h - np.maximum(o, c), np.minimum(o, c) - l
        conds = [rg <= 0,
                 (l < l1) & (c > l1) & (pos >= 0.6) & (cu >= 0.3 * rg),
                 (h > h1) & (c < h1) & (pos <= 0.4) & (cu >= 0.3 * rg),
                 (c > o) & (c1 < o1) & (o <= c1) & (c >= o1),
                 (c < o) & (c1 > o1) & (o >= c1) & (c <= o1),
                 (mi >= 2 * cu) & (mi >= 0.6 * rg), (ms >= 2 * cu) & (ms >= 0.6 * rg),
                 cu <= 0.1 * rg, (l < l1) & (c > l1), (h > h1) & (c < h1)]
    return np.select(conds, [0, 1, -1, 2, -2, 3, -3, 9, 4, -4], 0)


def vdir(t):
    return np.where((t == 0) | (t == 9), 0, np.sign(t))


def ema_dir(df):
    c = df.close
    e = c.ewm(span=50, adjust=False).mean()
    d = np.where((c > e) & (e >= e.shift(10)), 1, np.where((c < e) & (e <= e.shift(10)), -1, 0))
    d[:60] = 0                                               # sin calentar la media: neutro
    return e.to_numpy(), d


def atr_w(df):
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    tr = np.maximum(h - l, np.maximum(np.abs(h - np.r_[np.nan, c[:-1]]), np.abs(l - np.r_[np.nan, c[:-1]])))
    return pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()


def indice_serie(df):
    """Índice del escáner en cada vela cerrada de la pantalla del PLAN (be.medir_tv con las velas hasta ahí)."""
    W = be.N_ESC + be.N_BASE + 45
    ix = np.full(len(df), np.nan)
    for j in range(W, len(df)):
        try:
            x = be.medir_tv(df.iloc[j - W + 1:j + 1], )
        except Exception:  # noqa: BLE001
            x = None
        if x:
            ix[j] = be.indice(x)
    return ix


def alinear(base_cierre, df_htf, delta, cols):
    """Valores de la última vela YA CERRADA de la pantalla grande al cierre de cada vela base."""
    R = pd.DataFrame({"t": df_htf.index + delta, **cols}).sort_values("t")
    L = pd.DataFrame({"t": base_cierre})
    return pd.merge_asof(L, R, on="t", direction="backward")


def preparar(args):
    """Tabla por vela de entrada con las 4 pantallas (sin mirar el futuro)."""
    nombre, esc, df_base, df_plan = args
    E = ESCALERAS[esc]
    db = df_base                                                        # velas de la PUERTA (entrada)
    dp = df_plan if df_plan is not None else rs(df_base, E["plan"])     # A: el 1H real · B: 4H armado del 1H
    fuente_htf = df_plan if df_plan is not None else df_base           # zona y clima salen del 1H (más historia)
    cierre = db.index + pd.Timedelta(E["base"])
    T = pd.DataFrame({"t": cierre})
    T["close"], T["high"], T["low"] = db.close.to_numpy(), db.high.to_numpy(), db.low.to_numpy()
    T["vela"], T["atr"] = tipo_vela(db), atr_w(db)
    # PLAN
    e, d = ema_dir(dp)
    P = alinear(cierre, dp, pd.Timedelta(E["plan"]), dict(ix=indice_serie(dp), e50=e, dT=d, atr=atr_w(dp),
                                                          c=dp.close.to_numpy()))
    T["p_ix"], T["p_e50"], T["p_dT"], T["p_atr"], T["p_c"] = P.ix, P.e50, P.dT, P.atr, P.c
    # ZONA
    dz = rs(fuente_htf, E["zona"])
    Z = alinear(cierre, dz, pd.Timedelta(E["zona"]), dict(v=tipo_vela(dz), l20=dz.low.rolling(20).min().to_numpy(),
                                                          h20=dz.high.rolling(20).max().to_numpy(), atr=atr_w(dz)))
    T["z_v"], T["z_l20"], T["z_h20"], T["z_atr"] = Z.v, Z.l20, Z.h20, Z.atr
    # CLIMA
    for k, regla in enumerate(E["clima"]):
        dc = rs(fuente_htf, regla)
        _, dd = ema_dir(dc)
        C = alinear(cierre, dc, pd.Timedelta(regla), dict(d=dd, v=tipo_vela(dc)))
        T[f"c{k}_d"], T[f"c{k}_v"] = C.d, C.v
    T.index = db.index
    return nombre, esc, T.dropna(subset=["p_ix", "z_atr"]), db


VARIANTES = list(itertools.product(
    ["pine", "a favor", "no contra"],               # CLIMA: pine (contra solo permite rebote corto) / obligatorio a favor / no en contra
    ["pine", "obligatoria"],                         # ZONA: pine (zona o clima a favor) / zona obligatoria
    ["fuerte o envolvente", "cualquier vela a favor", "cualquier giro"],   # PUERTA
    ["ambos", "rebote", "tendencia", "solo clima (sin escáner)"],           # PLAN
    [20, 40],                                       # fuerza mínima del índice
    ["plan", "2R", "3R"],                           # TP
    ["pine", "1ATR", "2ATR"],                       # SL
))
PINE = ("pine", "pine", "fuerte o envolvente", "ambos", 20, "plan", "pine")


def senales(T, v):
    clima_r, zona_r, puerta_r, plan_r, thr, tp_r, sl_r = v
    ix, c = T.p_ix.to_numpy(), T.close.to_numpy()
    dm = (T.p_c.to_numpy() - T.p_e50.to_numpy()) / np.where(T.p_atr > 0, T.p_atr, np.nan)
    d0, d1 = T.c0_d.to_numpy(), T.c1_d.to_numpy()
    clima = np.where(d0 == d1, d0, np.where((d0 != 0) & (d1 == 0), d0, np.where((d1 != 0) & (d0 == 0), d1, 0)))
    reb = ix <= -thr
    ten = (ix >= thr) & (T.p_dT.to_numpy() != 0)
    if plan_r == "rebote":
        ten = np.zeros_like(ten)
    elif plan_r == "tendencia":
        reb = np.zeros_like(reb)
    tipo = np.where(reb, 1, np.where(ten, -1, 0))
    d = np.where(reb, np.where(np.abs(dm) < 0.5, 0, -np.sign(dm)), np.where(ten, T.p_dT.to_numpy(), 0))
    if plan_r == "solo clima (sin escáner)":
        tipo, d = np.where(clima != 0, -1, 0), clima
    d = np.nan_to_num(d).astype(int)
    cok = np.where(d == 0, 0, np.where(clima == d, 1, np.where(clima == 0, 0, -1)))
    zv = vdir(T.z_v.to_numpy())
    zona = (d != 0) & ((zv == d) | (vdir(T.c0_v.to_numpy()) == d) | (vdir(T.c1_v.to_numpy()) == d)
                       | np.where(d > 0, c - T.z_l20.to_numpy() <= T.z_atr.to_numpy(),
                                  T.z_h20.to_numpy() - c <= T.z_atr.to_numpy()))
    tq = T.vela.to_numpy()
    if puerta_r == "fuerte o envolvente":
        puerta = (tq == d) | (tq == 2 * d)
    elif puerta_r == "cualquier vela a favor":
        puerta = vdir(tq) == d
    else:
        puerta = (tq == d) | (tq == 4 * d)
    puerta &= d != 0
    ok = puerta & ~((tipo == -1) & (cok == -1))
    ok &= (zona | (cok == 1)) if zona_r == "pine" else zona
    if clima_r == "a favor":
        ok &= cok == 1
    elif clima_r == "no contra":
        ok &= cok >= 0
    nuevo = ok & ~np.r_[False, ok[:-1]]                     # aviso cuando se ALINEA (como el diamante del Pine)
    a = T.atr.to_numpy()
    if sl_r == "pine":
        sl = np.where(d > 0, np.minimum(T.low.to_numpy() - 0.1 * a, c - 0.5 * a), np.maximum(T.high.to_numpy() + 0.1 * a, c + 0.5 * a))
    else:
        sl = c - d * a * (1.0 if sl_r == "1ATR" else 2.0)
    r = np.abs(c - sl)
    if tp_r == "plan":
        tp = np.where(tipo == 1, T.p_e50.to_numpy(), c + d * 2 * T.p_atr.to_numpy())
    else:
        tp = c + d * r * float(tp_r[0])
    nuevo &= (tp - c) * d > 0
    return np.nonzero(nuevo)[0], d, sl, tp


def operaciones(T, db, sp, v, azar=False):
    ent, d, sl, tp = senales(T, v)
    h, l, c = (db[k].to_numpy(float) for k in ("high", "low", "close"))
    pos = db.index.get_indexer(T.index)
    out = []
    for k in ent:
        i, dd = pos[k], d[k]
        s_, t_ = sl[k], tp[k]
        if azar:
            nd = RNG.choice([-1, 1])
            s_, t_ = c[i] - nd * abs(c[i] - s_), c[i] + nd * abs(t_ - c[i])
            dd = nd
        res = simular(h, l, c, i, dd, s_, t_, sp)
        if res == res:
            out.append((db.index[i], res))
    return out


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    import estudio_tabla as et
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    tareas = []
    for nombre in ba.ESCANER_MERCADOS:
        yf_t, ex = merc[nombre][1], merc[nombre][2]
        sp = usu.get(nombre, (None, 0.0))[1] or 0.0
        h1 = et.datos(yf_t, ex, "1h")
        if h1 is None or len(h1) < 3000:
            print(f"  {nombre}: sin 1H suficiente", flush=True)
            continue
        h1 = h1[["open", "high", "low", "close"]].astype(float)
        print(f"  {nombre} 1H: {len(h1)} velas desde {h1.index[0]:%Y-%m-%d}", flush=True)
        tareas.append((nombre, "B escalada ×4 (1H·4H·2D·4D·8D)", h1, None, sp))
        if ex:                                                # 15m largos solo con ccxt (cripto y oro PAXG)
            m15 = bd.velas_ccxt(ex, "15m", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=240))
            if m15 is not None and len(m15) > 5000:
                m15 = m15[["open", "high", "low", "close"]].astype(float)
                print(f"  {nombre} 15m: {len(m15)} velas desde {m15.index[0]:%Y-%m-%d}", flush=True)
                tareas.append((nombre, "A exacta (15m·1H·12H·D·2D)", m15, h1, sp))
    for s in range(1, 7):
        z = paseo_azar(16000, 100 + s)
        z = z.assign(open=z.close.shift(1).fillna(z.open))
        tareas.append((f"AZAR{s}", "B escalada ×4 (1H·4H·2D·4D·8D)", z, None, 0.0))

    sp_de = {(t[0], t[1]): t[4] for t in tareas}
    print(f"\nPreparando {len(tareas)} series (todas las pantallas, sin mirar el futuro)...", flush=True)
    datos = {}
    with ProcessPoolExecutor() as px:
        for nombre, esc, T, db in px.map(preparar, [(a, b, c, d) for a, b, c, d, _ in tareas]):
            datos[(nombre, esc)] = (T, db, sp_de[(nombre, esc)])
            print(f"  listo {nombre} · {esc}: {len(T)} velas", flush=True)

    n_pruebas = len(VARIANTES) * len(ESCALERAS)
    print(f"\nBonferroni: {n_pruebas} pruebas → para pasar hay que ganarle al azar con p < {0.05 / n_pruebas:.6f}")
    for esc, E in ESCALERAS.items():
        reales = [k for k in datos if k[1] == esc and not k[0].startswith("AZAR")]
        azar_k = [k for k in datos if k[1] == esc and k[0].startswith("AZAR")]
        if not reales:
            continue

        def correr(v, claves, tramo, azar=False):
            ops = []
            for k in claves:
                T, db, sp = datos[k]
                o = operaciones(T, db, sp, v, azar)
                ops += o if tramo is None else [x for x in o if (x[0] < E["corte"]) == (tramo == "train")]
            return ops

        print(f"\n==================== {esc} · {len(reales)} mercados · corte {E['corte']:%Y-%m-%d} ====================")
        filas = []
        for v in VARIANTES:
            n, m, w = resumen(correr(v, reales, "train"))
            filas.append(dict(v=v, n=n, R=m, gana=w))
        F = pd.DataFrame(filas)
        nmin = 30 if esc.startswith("A") else 60
        F2 = F[F.n >= nmin].sort_values("R", ascending=False)
        print("--- la regla del PANEL (Pine) en entrenamiento ---")
        print(F[F.v == PINE][["n", "R", "gana"]].round(3).to_string(index=False))
        print(f"--- las 12 mejores (mín. {nmin} operaciones) · (clima, zona, puerta, plan, fuerza, TP, SL) ---")
        for _, r in F2.head(12).iterrows():
            print(f"   {str(r.v):<92} n={r.n:<5} R={r.R:+.3f} gana {r.gana * 100:.0f}%")
        print("--- cómo le va a cada PIEZA (promedio de todas las variantes que la usan) ---")
        for j, nom in enumerate(["clima", "zona", "puerta", "plan", "fuerza", "TP", "SL"]):
            g = F2.assign(x=F2.v.map(lambda t: t[j])).groupby("x").R.mean().round(3)
            print(f"   {nom:<7} " + " · ".join(f"{a}: {b:+.3f}" for a, b in g.items()))
        cand = [("MEJOR del entrenamiento", F2.iloc[0].v)] if len(F2) else []
        cand.append(("REGLA DEL PANEL (Pine)", PINE))
        print("--- EXAMEN CIEGO + CONTROL DEL AZAR ---")
        for etq, v in cand:
            ops = correr(v, reales, "test")
            n, m, w = resumen(ops)
            if not n:
                print(f"   {etq}: sin operaciones en el examen")
                continue
            sims = np.array([np.mean([x[1] for x in correr(v, reales, "test", azar=True)] or [0]) for _ in range(1000)])
            p = (np.sum(sims >= m) + 1) / (len(sims) + 1)
            ok = m > 0 and p < 0.05 / n_pruebas
            print(f"   {etq} {v}: n={n} · R {m:+.3f} · gana {w * 100:.0f}% · azar {sims.mean():+.3f} · p={p:.4f}"
                  + ("   ✅✅ PASA" if ok else "   ❌ no pasa"))
        if azar_k:
            za = sorted(((resumen(correr(v, azar_k, None))[1], v) for v in VARIANTES[::7]), key=lambda x: -np.nan_to_num(x[0], nan=-9))
            nP, mP, _ = resumen(correr(PINE, azar_k, None))
            print(f"--- CORDURA en paseos al azar: regla del panel n={nP} R={mP:+.3f} · mejor de 1/7 de las variantes "
                  f"R={za[0][0]:+.3f} (lo que da la suerte al elegir) ---")


if __name__ == "__main__":
    main()
