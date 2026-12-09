# -*- coding: utf-8 -*-
"""
ESTUDIO: % de acierto REAL de los avisos de la 🧭 BRUJULA (los mismos que llegan por Telegram), con precios reales.
Reproduce la brujula vela a vela SIN mirar el futuro:
  - votos (tendencias, ruptura, noche) con datos ya cerrados;
  - el % de acierto de cada fuerza se mide solo con los casos ya resueltos ANTES de esa vela;
  - aviso cuando un mercado pasa a ✅ DIRECCION CORRECTA (fuerza >= media y acierto previo > 50 %), una vez por cambio.
Resultado de cada aviso: META 1 (+1 ATR) antes que el SL (-1 ATR) = acierto; META 2 (+2 ATR); o plazo (4H velas).
Si en la misma vela toca meta y SL, cuenta SL. Se resta el spread. Sin el semaforo de sensores (no hay su historia).
Tramos: hasta 2025 · 2026-1 · 2026-2. 1H: ~2 años (yfinance). 15m: solo los ultimos ~60 dias (limite de yfinance).
"""
import numpy as np
import pandas as pd

import ballena_analista as ba
import ballena_dorada as bd
import brujula as bj
import combo_estrella as ce

C1, C2 = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")
TRAMOS = ("hasta 2025", "2026-1", "2026-2")


def tramo(t):
    return 0 if t < C1 else (1 if t < C2 else 2)


def avisos(df, tf, fam, d1, spread):
    H = bj.TFS[tf][0]
    S, W = bj.votos(df, tf, fam, d1)
    c, h, l = (df[k].to_numpy(float) for k in ("close", "high", "low"))
    a = bj._atr(df)
    n = len(c)
    # resultado a H velas de cada muestra (cada 4 velas, como la brujula) -> acierto por fuerza, conocido en i+H
    hit = {b: [0, 0] for b in range(3)}
    pend = []
    prev, out = 0, []
    for i in range(60, n):
        while pend and pend[0][0] + H <= i:                 # ya resuelto: lo sumo al acierto conocido
            j, d, b = pend.pop(0)
            hit[b][0] += 1
            hit[b][1] += d * (c[j + H] - c[j]) > 0
        if not a[i] > 0:
            continue
        d = int(np.sign(S[i])) if abs(S[i]) >= 1 else 0
        f = abs(S[i]) / W * 100
        b = 2 if f >= 55 else (1 if f >= 30 else 0)
        if d and i % 4 == 0:
            pend.append((i, d, b))
        ac = hit[b][1] / hit[b][0] if hit[b][0] >= 20 else None
        ok = d if (d and b >= 1 and (ac is None or ac > 0.5)) else 0
        if ok and ok != prev:
            st, m1, m2 = c[i] - d * a[i], c[i] + d * a[i], c[i] + 2 * d * a[i]
            res, r = "plazo", None
            m1ok = False
            for k in range(i + 1, min(i + 4 * H + 1, n)):
                toca = (lambda x: h[k] >= x) if d > 0 else (lambda x: l[k] <= x)
                contra = (lambda x: l[k] <= x) if d > 0 else (lambda x: h[k] >= x)
                if not m1ok:
                    if contra(st):
                        res, r = "sl", -1.0
                        break
                    if toca(m1):
                        m1ok = True
                if m1ok:
                    if toca(m2):
                        res, r = "m2", 1.5                       # mitad en meta 1 (+0,5) y mitad en meta 2 (+1)
                        break
                    if contra(c[i]):
                        res, r = "m1", 0.5                       # mitad en meta 1, resto sale a la entrada
                        break
            if r is None:
                if i + 4 * H >= n:
                    prev = ok
                    continue                                     # aun abierto al final de los datos: no cuenta
                fin = c[min(i + 4 * H, n - 1)]
                r = (0.5 + 0.5 * d * (fin - m1) / a[i]) if m1ok else d * (fin - c[i]) / a[i]
                res = "m1" if m1ok else "plazo"
            out.append({"t": df.index[i], "dir": d, "res": res, "m1": m1ok or res in ("m1", "m2"),
                        "r": r - spread / a[i], "ac_prev": ac})
        prev = ok
    return out


def resumen(filas, titulo):
    if not filas:
        print(f"  {titulo:<34} sin avisos")
        return
    x = pd.DataFrame(filas)
    partes = []
    for k, nom in enumerate(TRAMOS):
        y = x[x["tramo"] == k]
        if len(y):
            partes.append(f"{nom} {100 * y['m1'].mean():3.0f}% meta1 · {100 * (y['res'] == 'sl').mean():3.0f}% SL · "
                          f"{y['r'].mean():+.2f}R (n {len(y)})")
    print(f"  {titulo:<34} " + " | ".join(partes), flush=True)


def main():
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    todos = {"15m": [], "1h": []}
    for nombre in ba.BRUJULA_MERCADOS:
        _ref, yf_t, _ex, fam = merc[nombre]
        clave = ba.registrar(nombre)
        sp = float(bd.MERCADOS.get(clave, {}).get("spread", 0.0) or 0.0)
        d1 = ce.diario(yf_t)
        if d1 is not None and len(d1) > 1:
            d1 = d1.iloc[:-1]
        print(f"\n=== {nombre} (spread {sp:g})", flush=True)
        for tf, iv, dias in (("1h", "1h", 729), ("15m", "15m", 59)):
            try:
                df = bd.velas_yf(yf_t, iv, desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=dias))
            except Exception as e:  # noqa: BLE001
                print(f"  {tf}: sin datos ({e})")
                continue
            if df is None or len(df) < 300:
                print(f"  {tf}: sin datos suficientes")
                continue
            df = df.iloc[:-1]
            av = avisos(df, tf, fam, d1, sp)
            for x in av:
                x["tramo"], x["merc"] = tramo(x["t"]), nombre
            todos[tf].extend(av)
            resumen(av, f"{bj.NOMBRE_TF[tf]} ({df.index[0]:%Y-%m-%d} → {df.index[-1]:%m-%d})")
    print("\n==================== TOTAL (todos los mercados) ====================")
    for tf in ("1h", "15m"):
        resumen(todos[tf], f"{bj.NOMBRE_TF[tf]} todos")
        x = pd.DataFrame(todos[tf])
        if len(x):
            print(f"     → acierto real meta 1 antes que SL: {100 * x['m1'].mean():.1f}% de {len(x)} avisos · "
                  f"SL {100 * (x['res'] == 'sl').mean():.1f}% · media {x['r'].mean():+.3f}R por aviso")
            pm = x.groupby("merc").agg(n=("r", "size"), meta1=("m1", "mean"), r=("r", "mean")).sort_values("r")
            pm["meta1"] = (100 * pm["meta1"]).round(0)
            print(pm.round(3).to_string())


if __name__ == "__main__":
    main()
