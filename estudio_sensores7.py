# -*- coding: utf-8 -*-
"""
SENSORES 7 — INTRADIA / SCALPING: se leen en la MISMA vela de 1H del ⭐ COMBO (ya cerrada, sin mirar el futuro).
  volumen relativo (vs la misma hora de los ultimos 20 dias) · ATR del momento vs su ultimo ano · posicion en el
  rango del dia · precio vs VWAP de la sesion de Nueva York · impulso de las ultimas 3 h · la sesion de NY (14-20 UTC)
  a favor · Bitcoin 1 h y 4 h · VIX 1 h · dolar DXY 1 h · indice hermano (ES/NQ/YM/RTY) en la misma hora ·
  tamano de la vela de senal · mecha en contra
Cada uno: a favor vs en contra (o alto vs bajo, corte = mediana hasta 2025) en los 3 tramos, y si SUMA al 🚦.
No envia nada.
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_combo as ec
import estudio_combo2 as c2
import estudio_sensores as es
import estudio_tabla as et
import sensores_combo as sc

HERMANO = {"NASDAQ 100 (NAS100)": "ES=F", "S&P 500 (US500)": "NQ=F", "Dow Jones (US30)": "ES=F",
           "Russell 2000 (US2000)": "ES=F", "Oro (XAU)": "SI=F"}


def h1(t):
    d = et.datos(t, None, "1h")
    return None if d is None else d["close"].astype(float)


def al_hora(s, idx):
    """Ultimo valor con hora <= la vela de senal (la vela ya cerro)."""
    s = s[~s.index.duplicated(keep="last")].sort_index()
    k = s.index.searchsorted(idx, side="right") - 1
    v = s.to_numpy()
    return np.where(k >= 0, v[np.clip(k, 0, None)], np.nan)


def main():
    M = {m: x for m in es.MERC if (x := ec.cargar(m)) is not None}
    ec.candidatos(M)
    mac = c2.macro_diario()
    for x in M.values():
        c2.extras(x, mac)
    D = c2.tabla_ops(M, list(M))
    D = D[[not (t.days_in_month - t.day <= 2) for t in D.t]].reset_index(drop=True)
    D["dir"] = [int(np.sign(M[m]["base"][M[m]["df"].index.get_loc(t)])) for m, t in zip(D.mercado, D.t)]
    idx = pd.DatetimeIndex(D.t)
    R = D.R.to_numpy(float)
    T = [(D.tramo == k).to_numpy() for k in range(3)]
    S = {t: es.diario(t) for t in ("BTC-USD", "ETH-USD", "HYG", "IEF", "^VVIX")}
    S["FG"] = es.miedo_cripto()
    verde = np.array([(p or 0) >= sc.MINIMO for p in (sc.semaforo(d, m, t, S)[0] for d, m, t in zip(D.dir, D.mercado, D.t))])
    d_ = D.dir.to_numpy()
    lado = np.where(D.mercado.str.contains("Oro|Plata").to_numpy(), -1, 1) * d_     # riesgo-on a favor

    F = {k: np.full(len(D), np.nan) for k in ("rvol", "atr_pct", "pos_dia", "vwap", "mom3", "ny", "vela", "mecha", "hermano")}
    ext = {}
    for m, x in M.items():
        df, a = x["df"], x["a"]
        o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        v = df["volume"].to_numpy(float) if "volume" in df else np.ones(len(df))
        hora = df.index.hour
        dia = df.index.floor("D")
        atr_s = pd.Series(a, df.index)
        atr_rank = atr_s.rolling(250 * 23, min_periods=500).rank(pct=True).to_numpy()
        herm = HERMANO.get(m)
        if herm and herm not in ext:
            ext[herm] = h1(herm)
        for j in np.nonzero((D.mercado == m).to_numpy())[0]:
            i = df.index.get_loc(D.t[j])
            d = d_[j]
            misma = np.nonzero(hora[:i] == hora[i])[0][-20:]
            if len(misma) >= 10 and np.median(v[misma]) > 0:
                F["rvol"][j] = v[i] / np.median(v[misma])
            F["atr_pct"][j] = atr_rank[i]
            hoy = np.nonzero(dia[: i + 1] == dia[i])[0]
            rg = h[hoy].max() - l[hoy].min()
            if rg > 0:
                p = (c[i] - l[hoy].min()) / rg
                F["pos_dia"][j] = p if d > 0 else 1 - p
            ses = [k for k in hoy if 14 <= hora[k] <= hora[i]]
            if ses and v[ses].sum() > 0:
                vw = (c[ses] * v[ses]).sum() / v[ses].sum()
                F["vwap"][j] = d * (c[i] - vw) / a[i]
            F["mom3"][j] = d * (c[i] - c[i - 3]) / a[i]
            ny = [k for k in hoy if 14 <= hora[k] <= 19]
            if ny:
                F["ny"][j] = d * (c[ny[-1]] - o[ny[0]]) / a[i]
            F["vela"][j] = abs(c[i] - o[i]) / a[i]
            F["mecha"][j] = ((h[i] - max(o[i], c[i])) if d > 0 else (min(o[i], c[i]) - l[i])) / a[i]
            if herm and ext[herm] is not None:
                s_ = ext[herm]
                k = s_.index.searchsorted(D.t[j], side="right") - 1
                if k > 0:
                    F["hermano"][j] = np.sign(s_.iloc[k] - s_.iloc[k - 1]) * (-d if "Oro" in m else d) * (1 if "Oro" not in m else -1)
    for t, n, on in (("BTC-USD", "btc1h", True), ("^VIX", "vix1h", False), ("DX-Y.NYB", "dxy1h", False)):
        s_ = h1(t)
        if s_ is None:
            print(t, "sin datos 1H")
            continue
        r1 = np.log(s_).diff(1) * (1 if on else -1)
        F[n] = np.sign(al_hora(r1, idx)) * lado
        if t == "BTC-USD":
            F["btc4h"] = np.sign(al_hora(np.log(s_).diff(4), idx)) * lado

    lin = lambda m_: " · ".join(f"{n} {es.txt(R[T[k] & m_])}" for k, n in enumerate(("hasta 2025", "2026-1", "2026-2")))
    med = lambda m_: [R[T[k] & m_].mean() if (T[k] & m_).sum() >= 15 else np.nan for k in range(3)]
    print(f"\n🚦 semáforo instalado ≥3: {lin(verde)}")
    buenos = []
    for n, x in F.items():
        x = np.asarray(x, float)
        if n in ("btc1h", "btc4h", "vix1h", "dxy1h", "hermano"):
            si, no, et_ = x > 0, x < 0, "a favor / en contra"
        else:
            corte = np.nanmedian(x[T[0]])
            si, no, et_ = x > corte, x <= corte, f"alto / bajo (corte {corte:.2f})"
        si, no = np.nan_to_num(si).astype(bool), np.nan_to_num(no).astype(bool)
        for nombre, a_, b_ in ((n, si, no), (n + " (al revés)", no, si)):
            ok1 = all(p > q for p, q in zip(med(a_), med(b_)))
            ok2 = all(p > q for p, q in zip(med(a_ & verde), med(b_ & verde)))
            if ok1:
                print(f"\n{nombre} [{et_}] {'✅✅ PASA y SUMA' if ok2 else '✅ pasa solo'}\n  sí        {lin(a_)}\n"
                      f"  no        {lin(b_)}\n  sí + 🚦   {lin(a_ & verde)}\n  no + 🚦   {lin(b_ & verde)}")
                if ok2:
                    buenos.append(nombre)
        if not any(all(p > q for p, q in zip(med(a_), med(b_))) for a_, b_ in ((si, no), (no, si))):
            print(f"\n{n}: no pasa\n  sí {lin(si)}\n  no {lin(no)}")
    print("\n================ RESUMEN INTRADÍA: pasan los 3 tramos Y suman al semáforo ================")
    print("\n".join(buenos) if buenos else "ninguno")
    print(f"(probados {2 * len(F)} lados; por azar se esperaría ~{2 * len(F) / 64:.1f})")


if __name__ == "__main__":
    main()
