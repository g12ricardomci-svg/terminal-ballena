# -*- coding: utf-8 -*-
"""
📅 ¿CÓMO LE FUE A LA BALLENA EN 2026? (pedido del usuario, 11-dic-2026: "Verifica ballena análisis en este año")
Cada señal de la Ballena, con las MISMAS reglas que el bot y el panel, de 1-ene-2026 a hoy, mes a mes, con costes y
su gemela al azar:
  · 🐋 lecturas de "BALLENA ANALISTA" (E1 1H y E2 15m: la regla actual del bot) y las otras del torneo (F1-F6, E3, E4)
  · 🥇 Oro cansancio (O1 RSI2 · O2 Williams %R · O3 Bollinger, y las tres juntas como UNA idea)
  · 💱 Forex IBS diario (X1) en sus 21 pares
No envía nada.
"""
import numpy as np
import pandas as pd

import ballena_torneo as bt
import estudio_15m as e15
import estudio_retroceso as er

DESDE = pd.Timestamp("2026-01-01", tz="UTC")


def informe(nom, o):
    """o: lista (mercado, t, R, R_gemela)."""
    o = sorted([x for x in o if x[1] >= DESDE], key=lambda x: x[1])
    print(f"\n━━ {nom}")
    if not o:
        print("   sin operaciones en 2026")
        return None
    print(f"   2026 TOTAL  {e15.linea(o)}")
    df = pd.DataFrame({"mes": [pd.Timestamp(x[1]).strftime("%Y-%m") for x in o], "r": [x[2] for x in o],
                       "m": [x[0] for x in o]})
    meses = df.groupby("mes").r.agg(["count", "mean", "sum"])
    print("   por mes: " + " · ".join(f"{k[5:]} {v['sum']:+.1f}R ({int(v['count'])})" for k, v in meses.iterrows()))
    pm = df.groupby("m").r.agg(["count", "sum"]).sort_values("sum", ascending=False)
    print("   por mercado: " + " · ".join(f"{k} {v['sum']:+.1f}R ({int(v['count'])})" for k, v in pm.iterrows()))
    r = df.r.to_numpy()
    return nom, len(r), r.mean(), r.sum(), (meses["sum"] > 0).sum(), len(meses)


def torneo():
    import estudio_torneo as et_
    from concurrent.futures import ProcessPoolExecutor
    datos = et_.cargar()
    with ProcessPoolExecutor() as px:
        for nombre, tf, F in px.map(et_._medir, [(k[0], k[1], v["df"]) for k, v in datos.items()]):
            datos[(nombre, tf)]["F"] = F
    res = {}
    for clave, R in bt.REGLAS.items():
        if R["tipo"] not in ("fractal", "escaner"):
            continue
        tf = R.get("tf") or bt.ESCALERAS[R["esc"]]["tf"]
        o = []
        for (nombre, tf_d), D in datos.items():
            if tf_d != tf or (R["tipo"] == "fractal" and R["esc"] == "A" and not D["ccxt"]):
                continue
            try:
                if R["tipo"] == "fractal":
                    h1 = datos.get((nombre, "1h"), {}).get("df")
                    if h1 is None:
                        continue
                    x = et_.ops_fractal(R, D["df"], h1, D.get("F"), D["sp"])
                else:
                    if D.get("F") is None or D["F"].empty:
                        continue
                    x = et_.ops_escaner(R, D["df"], D["F"], D["sp"])
            except Exception as e:  # noqa: BLE001
                print(f"  ! {clave} {nombre}: {e}", flush=True)
                continue
            o += [(nombre, t, r, z) for t, r, _reg, z in x]
        res[clave] = o
    return res


def oro():
    import estudio_oro2 as o2
    df = o2.oro_largo(pd.Timestamp("2024-10-01", tz="UTC"), log=lambda t: None)
    if df is None:
        return {}
    M = er.preparar(df, 0.3)
    out = {}
    for k, fam, p in (("O1", "RSI", (2, 5)), ("O2", "Williams %R(10)", 10), ("O3", "Fuera de la Bollinger", None)):
        out[k] = [("Oro (XAU)",) + tuple(x) for x in er.ops(M, fam, p, "triple", (2.0, 3.0))]
    # las tres como UNA idea: cualquiera de los gatillos, una operación a la vez
    D = np.zeros(len(M["c"]), int)
    for fam, p in (("RSI", (2, 5)), ("Williams %R(10)", 10), ("Fuera de la Bollinger", None)):
        s = np.nan_to_num(er.señal(M, fam, p)).astype(int)
        D = np.where(D == 0, s, D)
    T, c, a = M["T_triple"], M["c"], M["atr"]
    ent = [(i, int(D[i]), c[i] - D[i] * 2 * a[i], c[i] + D[i] * 6 * a[i], 96, None, None)
           for i in np.nonzero((D != 0) & (D == T))[0]]
    out["O*"] = [("Oro (XAU)",) + tuple(x) for x in e15.correr(M, ent)]
    return out


def forex():
    import yfinance as yf

    import ballena_dorada as bd
    o = []
    for par, t in bt.FX_PARES.items():
        try:
            d = bd._limpiar_yf(yf.download(t, interval="1d", start="2024-01-01", progress=False, auto_adjust=False,
                                           threads=False))
        except Exception:  # noqa: BLE001
            continue
        if d is None or len(d) < 300:
            continue
        d = d[d.high > d.low]
        M = er.preparar(d, 0.00025 * float(d.close.iloc[-1]))
        o += [(par,) + tuple(x) for x in er.ops(M, "IBS", 0.1, "triple", (2.0, 3.0))]
    return o


def main():
    filas = []
    print("━━━━━━━━ 📅 LA BALLENA EN 2026 (1-ene → hoy) · mismas reglas del bot · costes · gemela al azar ━━━━━━━━",
          flush=True)
    try:
        X = forex()
        filas.append(informe("💱 X1 Forex IBS diario (VALIDADA) · 21 pares", X))
    except Exception as e:  # noqa: BLE001
        print(f"! Forex: {e}", flush=True)
    try:
        O = oro()
        nombres = {"O1": "🥇 O1 Oro RSI2", "O2": "🥇 O2 Oro Williams %R", "O3": "🥇 O3 Oro Bollinger",
                   "O*": "🥇 ORO las tres como UNA idea (lo que avisa el bot)"}
        for k, o in O.items():
            filas.append(informe(nombres[k] + " (VALIDADA)", o))
    except Exception as e:  # noqa: BLE001
        print(f"! Oro: {e}", flush=True)
    try:
        TR = torneo()
        for k, o in TR.items():
            filas.append(informe(f"{k} · {bt.REGLAS[k]['nom']}", o))
    except Exception as e:  # noqa: BLE001
        print(f"! Torneo: {e}", flush=True)
    print("\n━━━━━━━━ 🏁 RESUMEN 2026 ━━━━━━━━")
    for f in [f for f in filas if f]:
        print(f"   {'✅' if f[2] > 0 else '❌'} {f[0]:<62} n={f[1]:<4} {f[2]:+.3f}R/op · total {f[3]:+.1f}R · "
              f"meses en verde {f[4]}/{f[5]}")


if __name__ == "__main__":
    main()
