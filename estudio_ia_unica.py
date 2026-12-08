# -*- coding: utf-8 -*-
"""
UNA SOLA IA QUE MIRA TODO (1H, 15m y 5m).
Junta en un solo cerebro (LightGBM regularizado) TODO lo que hemos medido:
  - las 16 casillas de la tabla + la Formula F + los numeros crudos (Lectura, Reversion, Enjambre, z20, volatilidad)
  - las 8 huellas institucionales (barridos, Judas, FVG, VWAP, rangos, desplazamiento)
  - el ⭐ COMBO y el consenso entre mercados
  - macro del dia anterior (VIX, dolar, bono), volumen relativo, vela de ayer, fin de mes, hora
  - el flujo de ordenes BVC (compras/ventas agresivas) y el "grafico" de las ultimas 24 velas
  - CHRONOS-BOLT (Transformer de series de tiempo de Amazon, ultima tecnologia): su pronostico de 16 velas
La IA elige SOLA la direccion en cualquier vela (TP 2 ATR, SL 1 ATR).
1H: aprende hasta 2025 y se re-entrena cada mes en 2026 (examen 2026-1 | 2026-2).
15m y 5m: Yahoo solo da ~59 dias -> aprende con el primer 60 % de los dias y se examina con el ultimo 40 %.
No envia nada.
"""
import time
import warnings

import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_combo as ec
import estudio_combo2 as c2
import estudio_combo3 as c3
import estudio_huellas as eh
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

warnings.filterwarnings("ignore")
CANDIDATOS.setdefault("Russell 2000 (US2000)", ("RTY=F", None, 0.01, 0.4))
MERC = ec.MERC + ["Russell 2000 (US2000)"] + ec.CONTROL
TP, SL = 2.0, 1.0
_CHR = {}


# ---------------------------------------------------------------- Chronos-Bolt
def chronos():
    if "pipe" not in _CHR:
        try:
            from chronos import BaseChronosPipeline
            _CHR["pipe"] = BaseChronosPipeline.from_pretrained("amazon/chronos-bolt-tiny", device_map="cpu")
            print("Chronos-Bolt cargado", flush=True)
        except Exception as e:  # noqa: BLE001
            print("Chronos no disponible:", type(e).__name__, e)
            _CHR["pipe"] = None
    return _CHR["pipe"]


def rasgos_chronos(c, a, H, ctx=128, lote=512):
    """Pronostico de Chronos para cada vela (solo con el pasado): mediana a H velas y ancho 10-90 %, en ATR."""
    n = len(c)
    med, ancho = np.zeros(n), np.zeros(n)
    pipe = chronos()
    if pipe is None:
        return med, ancho
    import torch
    t0 = time.time()
    idx = np.arange(ctx, n)
    for k in range(0, len(idx), lote):
        ii = idx[k:k + lote]
        grupo = torch.tensor(np.stack([c[i - ctx + 1:i + 1] for i in ii]).astype(np.float32))
        q, _ = pipe.predict_quantiles(grupo, prediction_length=H, quantile_levels=[0.1, 0.5, 0.9])
        q = q[:, -1, :].numpy()
        at = np.maximum(a[ii], 1e-9)
        med[ii] = (q[:, 1] - c[ii]) / at
        ancho[ii] = (q[:, 2] - q[:, 0]) / at
    print(f"   Chronos: {len(idx)} pronósticos en {time.time() - t0:.0f}s", flush=True)
    return med, ancho


# ---------------------------------------------------------------- todos los datos de cada vela
def construir(nombre, df, sup, mac, H):
    import ballena_analista as ba
    cas, fF, a = et.casillas(df, sup)
    raw = {k: np.asarray(v, float) for k, v in et.CRUDO.items()}
    a = np.asarray(a, float)
    x = {"df": df, "cas": cas, "raw": raw, "a": a}
    c2.extras(x, mac)
    F = c3.por_vela({nombre: x}, nombre)
    F["es oro"] = float(nombre == "Oro (XAU)")
    for col in cas.columns:
        F["casilla · " + col] = cas[col].to_numpy(float)
    hu = eh.huellas(df, a)
    for col in hu.columns:
        F["huella · " + col] = hu[col].to_numpy(float)
    F["Fórmula F"] = np.nan_to_num(np.asarray(fF, float)) / 100
    F["flujo BVC"] = np.nan_to_num(ba.flujo_bvc(df))
    hr = df.index.hour + df.index.minute / 60
    F["hora_sin"], F["hora_cos"] = np.sin(2 * np.pi * hr / 24), np.cos(2 * np.pi * hr / 24)
    lec, rev = cas["Lectura (score)"].to_numpy(), cas["Reversión (▲ vs ▼)"].to_numpy()
    base = np.where((lec != 0) & (lec == rev), lec, 0).astype(float)
    F["⭐ COMBO"] = base
    med, ancho = rasgos_chronos(df["close"].to_numpy(float), a, H)
    F["Chronos pronóstico"], F["Chronos incertidumbre"] = med, ancho
    return F.fillna(0), a, base


def direccionales(F):
    fijo = {"volatilidad", "hora", "viernes", "es oro", "VIX", "VIX 5d", "volumen rel", "cierre ayer en rango",
            "fin de mes", "hora_sin", "hora_cos", "Chronos incertidumbre"}
    return [c for c in F.columns if c not in fijo]


def filas(M, H, horas=None):
    """Cada vela, en las dos direcciones, con su resultado (triple barrera) y el consenso entre mercados."""
    tabla = pd.DataFrame({m: pd.Series(x["base"], x["df"].index) for m, x in M.items()}).fillna(0)
    out = []
    for m, x in M.items():
        df, F, a = x["df"], x["F"], x["a"]
        o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        otros = tabla.drop(columns=[m]).reindex(df.index).fillna(0).to_numpy()
        ok = np.ones(len(df), bool) if horas is None else np.isin(df.index.hour, horas)
        idx = np.nonzero(ok)[0]
        idx = idx[(idx >= 200) & (idx + H < len(df)) & (a[idx] > 0)]
        dcols = direccionales(F)
        for d in (1, -1):
            G = F.iloc[idx].copy()
            G[dcols] = G[dcols] * d
            G["cierre ayer en rango"] = F["cierre ayer en rango"].iloc[idx] if d > 0 else 1 - F["cierre ayer en rango"].iloc[idx]
            G["consenso"] = (otros[idx] == d).sum(axis=1).astype(float) if otros.size else 0.0
            R = np.array([ec.operar(o, h, l, c, a, i, d, TP, SL, H, 0, False, x["sp"]) for i in idx], float)
            G["R"], G["gana"], G["d"], G["i"], G["mercado"], G["t"] = R, (R > 0).astype(float), d, idx, m, df.index[idx]
            out.append(G)
    T = pd.concat(out).reset_index(drop=True)
    return T


META = ("R", "gana", "d", "i", "mercado", "t", "tramo", "p")


def cols_de(T):
    return [c for c in T.columns if c not in META]


def operar_sel(T, p, corte, H):
    """Elige en cada vela la direccion con mas nota; una operacion a la vez por mercado."""
    T = T.assign(p=p)
    T = T[T.p >= corte]
    if T.empty:
        return T
    T = T.loc[T.groupby(["mercado", "i"]).p.idxmax()].sort_values(["mercado", "i"])
    keep, libre = [], {}
    for k, f in zip(T.index, T[["mercado", "i"]].itertuples(index=False)):
        if f.i >= libre.get(f.mercado, -1):
            keep.append(k)
            libre[f.mercado] = f.i + H
    return T.loc[keep]


def txt(R):
    R = np.asarray(R, float)
    return f"{100 * (R > 0).mean():3.0f}% {R.mean():+.3f}R (n{len(R):4d})" if len(R) else "      sin casos      "


# ---------------------------------------------------------------- 1H
def una_hora(mac):
    print("\n================ 1H: UNA SOLA IA (aprende hasta 2025, re-entrena cada mes en 2026) ================")
    M = {}
    for m in MERC:
        yf_t, ex, _v, sp = CANDIDATOS[m]
        try:
            df = et.datos(yf_t, ex, "1h")
            sup = [et.superior(yf_t, ex, r, None) for r in et.SUPERIOR["1h"]]
            if df is None or any(s is None for s in sup):
                continue
            print(f"{m}: {len(df)} velas 1H", flush=True)
            F, a, base = construir(m, df, sup, mac, 16)
            M[m] = {"df": df, "F": F, "a": a, "base": base, "sp": sp}
        except Exception as e:  # noqa: BLE001
            print(m, "error", e)
    T = filas(M, 16)
    T["tramo"] = [ec.tramo(t) for t in T.t]
    cols = cols_de(T)
    print(f"filas (velas × 2 direcciones): {len(T)} · datos por vela: {len(cols)}")
    X, Y = T[cols].to_numpy(float), T.gana.to_numpy()
    tr = (T.tramo == 0).to_numpy()
    mod = c3.lgbm().fit(X[tr], Y[tr])
    p = mod.predict_proba(X)[:, 1]
    imp = sorted(zip(cols, mod.booster_.feature_importance("gain")), key=lambda z: -z[1])
    tot = sum(v for _, v in imp)
    print("lo que MÁS mira la IA:", ", ".join(f"{c} {100 * v / tot:.0f}%" for c, v in imp[:15]))
    t_ = T.t.dt.tz_convert(None)
    mes = t_.dt.to_period("M")
    for per in mes[~tr].unique():
        ent = (t_ < per.to_timestamp() - pd.Timedelta(days=1)).to_numpy()
        sel = (mes == per).to_numpy()
        p[sel] = c3.lgbm().fit(X[ent], Y[ent]).predict_proba(X[sel])[:, 1]
    T["p"] = p
    print(f"\nal azar (cualquier vela, cualquier lado): {txt(T.R)}")
    pmax = T.groupby(["mercado", "i"]).p.transform("max")
    for nom, horas in (("todas las horas", None), ("solo 20-23 UTC", [20, 21, 22, 23]),
                       ("solo 07-19 UTC", list(range(7, 20)))):
        sub = T if horas is None else T[T.t.dt.hour.isin(horas)]
        for q in (80, 90, 95, 98):
            corte = np.percentile(pmax[(T.tramo == 0) & T.index.isin(sub.index)], q)
            S = operar_sel(sub, sub.p, corte, 16)
            print(f"  IA sola · {nom:16s} · top {100 - q:2d}%: hasta 2025 {txt(S.R[S.tramo == 0])} · "
                  f"2026-1 {txt(S.R[S.tramo == 1])} · 2026-2 {txt(S.R[S.tramo == 2])}")
    # el campeon (COMBO 20-23 + LightGBM + consenso) pero ahora con TODOS los datos
    cb = T[(T.t.dt.hour >= 20) & (T["⭐ COMBO"] > 0)].copy()   # COMBO a favor de esa direccion
    print(f"\n  ⭐ COMBO 20-23 (todas sus operaciones):     {_tr(cb)}")
    cb["p"] = _wf(cb, cols_de(cb))
    trc = cb.tramo == 0
    for q, k in ((50, 0), (50, 2), (70, 0), (70, 2)):
        m_ = (cb.p >= np.percentile(cb.p[trc], q)) & (cb.consenso >= k)
        print(f"  ⭐ COMBO + IA con TODO · top {100 - q}% · consenso≥{k}: {_tr(operar_sel(cb[m_], cb.p[m_], -1, 16))}")


def _tr(S):
    return (f"hasta 2025 {txt(S.R[S.tramo == 0])} · 2026-1 {txt(S.R[S.tramo == 1])} · "
            f"2026-2 {txt(S.R[S.tramo == 2])}")


def _wf(T, cols):
    X, Y = T[cols].to_numpy(float), T.gana.to_numpy()
    tr = (T.tramo == 0).to_numpy()
    p = c3.lgbm().fit(X[tr], Y[tr]).predict_proba(X)[:, 1]
    t_ = T.t.dt.tz_convert(None)
    mes = t_.dt.to_period("M")
    for per in mes[~tr].unique():
        ent = (t_ < per.to_timestamp() - pd.Timedelta(days=1)).to_numpy()
        sel = (mes == per).to_numpy()
        p[sel] = c3.lgbm().fit(X[ent], Y[ent]).predict_proba(X[sel])[:, 1]
    return p


# ---------------------------------------------------------------- 15m y 5m
def corto(tf, mac):
    H = 16 if tf == "15m" else 24
    print(f"\n================ {tf}: UNA SOLA IA (59 días: aprende 60 % · examen 40 %, plazo {H} velas) ================")
    M = {}
    ahora = pd.Timestamp.now(tz="UTC")
    for m in MERC:
        yf_t, ex, _v, sp = CANDIDATOS[m]
        try:
            if tf == "15m":
                df = et.datos(yf_t, ex, "15m")
                sup = [et.superior(yf_t, ex, r, None) for r in et.SUPERIOR["15m"]]
            else:
                df = bd.velas_yf(yf_t, "5m", desde=ahora - pd.Timedelta(days=59))
                h1 = et.datos(yf_t, ex, "1h")
                m15 = et.datos(yf_t, ex, "15m")
                sup = [None if h1 is None else et._rs(h1, "4h"), h1, m15]
            if df is None or len(df) < 1500 or any(s is None for s in sup):
                print(m, "sin datos")
                continue
            print(f"{m}: {len(df)} velas {tf} desde {df.index[0]:%Y-%m-%d}", flush=True)
            F, a, base = construir(m, df, sup, mac, H)
            M[m] = {"df": df, "F": F, "a": a, "base": base, "sp": sp}
        except Exception as e:  # noqa: BLE001
            print(m, "error", e)
    if not M:
        return
    T = filas(M, H)
    dias = np.sort(T.t.dt.floor("D").unique())
    corte_t = dias[int(len(dias) * 0.6)]
    T["tramo"] = np.where(T.t < corte_t, 0, np.where(T.t >= corte_t + pd.Timedelta(days=1), 1, -1))
    T = T[T.tramo >= 0]
    cols = cols_de(T)
    X, Y = T[cols].to_numpy(float), T.gana.to_numpy()
    tr = (T.tramo == 0).to_numpy()
    print(f"aprende hasta {pd.Timestamp(corte_t):%Y-%m-%d} · filas {len(T)} · datos por vela {len(cols)}")
    mod = c3.lgbm().fit(X[tr], Y[tr])
    T["p"] = mod.predict_proba(X)[:, 1]
    imp = sorted(zip(cols, mod.booster_.feature_importance("gain")), key=lambda z: -z[1])
    tot = sum(v for _, v in imp) or 1
    print("lo que MÁS mira la IA:", ", ".join(f"{c} {100 * v / tot:.0f}%" for c, v in imp[:12]))
    print(f"al azar: aprendizaje {txt(T.R[tr])} · examen {txt(T.R[~tr])}")
    pmax = T.groupby(["mercado", "i"]).p.transform("max")
    for q in (80, 90, 95, 98):
        S = operar_sel(T, T.p, np.percentile(pmax[tr], q), H)
        print(f"  IA sola top {100 - q:2d}%: aprendizaje {txt(S.R[S.tramo == 0])} · EXAMEN {txt(S.R[S.tramo == 1])}")
        if q == 95:
            for m, g in S[S.tramo == 1].groupby("mercado"):
                print(f"       {m:24s} examen {txt(g.R)}")
    cb = T[T["⭐ COMBO"] > 0]
    print(f"  ⭐ COMBO (en {tf}, todas las horas): aprendizaje {txt(cb.R[cb.tramo == 0])} · EXAMEN {txt(cb.R[cb.tramo == 1])}")


def main():
    mac = c2.macro_diario()
    print("macro:", ", ".join(f"{k} {len(v)}" for k, v in mac.items()))
    for tf in ("1h", "15m", "5m"):
        try:
            una_hora(mac) if tf == "1h" else corto(tf, mac)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print(tf, "error", e)


if __name__ == "__main__":
    main()
