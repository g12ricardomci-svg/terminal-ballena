# -*- coding: utf-8 -*-
"""
TODO en 5 MINUTOS y en 15 MINUTOS, con PRECIOS REALES. No envia nada.
  A) El PLAN de 10 checks: ⭐ COMBO (Lectura + Reversion de acuerdo) en 20-23 UTC, no ultimos 2 dias del mes,
     🚦 >=3 y ⚡ 2+ (leidos con datos de 1H hasta la senal), SL 1 ATR, meta 2 ATR, spread descontado.
     Se compara con el COMBO de 1H en las MISMAS fechas.
  B) CRT (reversion con cadena H12 -> D -> 2D y continuacion), entrando en la vela de 5m / 15m.
Yahoo solo da ~59 dias de 5m y 15m: todo es examen (las reglas ya estaban fijas), pero la muestra es corta.
Los 3 tramos son los 3 tercios de esos ~59 dias (mismas fechas para todos los mercados).
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_combo as ec
import estudio_crt2 as crt2
import estudio_sensores as es
import estudio_tabla as et
import sensores_combo as sc
import sensores_intradia as si
from estudio_mercados import CANDIDATOS

CANDIDATOS.setdefault("Russell 2000 (US2000)", ("RTY=F", None, 0.01, 0.4))
et.DIAS["5m"], et.DIAS_CCXT["5m"] = 59, 59
et.DIAS_CCXT["15m"] = 59
et.SUPERIOR["5m"] = et.SUPERIOR["15m"]
MERC = es.MERC + ec.CONTROL
VELAS_HORA = {"5m": 12, "15m": 4, "1h": 1}
AHORA = pd.Timestamp.now(tz="UTC")
INI = AHORA - pd.Timedelta(days=58)
CORTES = [INI + (AHORA - INI) * k / 3 for k in (1, 2)]


def tramo(t):
    return np.where(t < CORTES[0], 0, np.where(t < CORTES[1], 1, 2))


def linea(R, T, etq):
    R, T = np.asarray(R, float), np.asarray(T)
    partes, ok = [], True
    for k in range(3):
        x = R[T == k]
        partes.append(f"tramo {k + 1} {x.mean():+.2f}R ({100 * (x > 0).mean():.0f}% n{len(x)})" if len(x)
                      else f"tramo {k + 1} —")
        ok &= len(x) > 0 and x.mean() > 0
    tot = f"total {R.mean():+.2f}R n{len(R)}" if len(R) else "total —"
    print(f"   {etq:<40} " + " | ".join(partes) + f" | {tot}" + ("   ✅ PASA" if ok else ""))


def combo_ops(m, tf, S, h1, a1):
    yf_t, ex, _v, sp = CANDIDATOS[m]
    df = h1 if tf == "1h" else et.datos(yf_t, ex, tf)
    if df is None or len(df) < 400:
        return None
    sup = [et.superior(yf_t, ex, r, None) for r in et.SUPERIOR[tf]]
    if any(x is None for x in sup):
        return None
    cas, _f, a = et.casillas(df, sup)
    lec, rev = cas["Lectura (score)"].to_numpy(), cas["Reversión (▲ vs ▼)"].to_numpy()
    s = np.where((lec != 0) & (lec == rev), lec, 0)
    a = np.asarray(a, float)
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    H = 16 * VELAS_HORA[tf]                                   # 16 horas, como el COMBO de 1H
    idx = df.index
    ok = (idx.hour >= 20) & (idx >= INI) & (s != 0) & np.array([t.days_in_month - t.day > 2 for t in idx])
    out, libre = [], 0
    for i in np.nonzero(ok)[0]:
        if i < max(libre, 200):
            continue
        d = int(s[i])
        r = ec.operar(o, h, l, c, a, i, d, 2.0, 1.0, H, 0, False, sp)
        if r is None:
            continue
        libre = i + H
        t = idx[i]
        p = sc.semaforo(d, m, t, S)[0]
        j = h1.index.searchsorted(t, side="right") - 1      # ultima vela de 1H que ya existe en t
        rayo = si.lectura(h1.iloc[:j + 1], d, a1[:j + 1])[0] if j > 0 else None
        out.append((t, r, (p or 0) >= sc.MINIMO, (rayo or 0) >= 2))
    return pd.DataFrame(out, columns=["t", "r", "verde", "rayo"])


def main():
    S = {t: es.diario(t) for t in ("BTC-USD", "ETH-USD", "HYG", "IEF", "^VVIX")}
    S["FG"] = es.miedo_cripto()
    print(f"Ventana de examen: {INI:%Y-%m-%d} → {AHORA:%Y-%m-%d} · tramos cortan en "
          f"{CORTES[0]:%Y-%m-%d} y {CORTES[1]:%Y-%m-%d}")

    print("\n######## A) PLAN ⭐ COMBO (20-23 UTC) + 🚦 + ⚡ ########")
    tot = {}
    for m in MERC:
        yf_t, ex, _v, _sp = CANDIDATOS[m]
        h1 = et.datos(yf_t, ex, "1h")
        if h1 is None or len(h1) < 600:
            print(f"\n{m}: sin datos de 1H")
            continue
        a1 = bd.atr(h1).to_numpy()
        print(f"\n=== {m}", flush=True)
        for tf in ("1h", "15m", "5m"):
            try:
                D = combo_ops(m, tf, S, h1, a1)
            except Exception as e:  # noqa: BLE001
                print(f"   {tf}: error {e}")
                continue
            if D is None or not len(D):
                print(f"   {tf}: sin datos / sin casos")
                continue
            tot.setdefault(tf, []).append(D)
            T = tramo(D.t)
            linea(D.r, T, f"{tf} COMBO solo")
            linea(D.r[D.verde], T[D.verde], f"{tf} COMBO + 🚦≥3")
            linea(D.r[D.verde & D.rayo], T[D.verde & D.rayo], f"{tf} COMBO + 🚦≥3 + ⚡2+ (plan)")
    print("\n================ A) TODOS JUNTOS ================")
    for tf in ("1h", "15m", "5m"):
        if tf not in tot:
            continue
        D = pd.concat(tot[tf])
        T = tramo(D.t)
        linea(D.r, T, f"{tf} COMBO solo")
        linea(D.r[D.verde], T[D.verde], f"{tf} COMBO + 🚦≥3")
        linea(D.r[D.verde & D.rayo], T[D.verde & D.rayo], f"{tf} COMBO + 🚦≥3 + ⚡2+ (plan)")

    print("\n######## B) CRT entrando en 5m / 15m ########")
    crt = {}
    for nombre, (yf_t, ex, _v, sp) in CANDIDATOS.items():
        for tf in ("15m", "5m"):
            try:
                df = et.datos(yf_t, ex, tf)
                if df is None or len(df) < 600:
                    continue
                crt2.H = 16 * VELAS_HORA[tf]
                X = crt2.operaciones(df, sp)
            except Exception as e:  # noqa: BLE001
                print(f"  {nombre} {tf}: error {e}")
                continue
            X = X[X.t >= INI]
            if len(X):
                crt.setdefault(tf, []).append(X)
        print(f"  {nombre}: listo", flush=True)
    print("\n================ B) CRT TODOS JUNTOS ================")
    for tf in ("15m", "5m"):
        if tf not in crt:
            continue
        X = pd.concat(crt[tf])
        for be in (False, True):
            x = X[X.be == be]
            g = " + BE tiempo" if be else ""
            for etq, mk in ((f"{tf} reversión H12→D→2D{g}", x.modelo == "reversión"),
                            (f"{tf} continuación{g}", x.modelo.str.startswith("continuación")),
                            (f"{tf} continuación + dir. a favor{g}", x.modelo == "continuación + dirección a favor")):
                y = x[mk]
                linea(y.r, tramo(y.t), etq)


if __name__ == "__main__":
    main()
