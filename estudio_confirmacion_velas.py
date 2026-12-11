# -*- coding: utf-8 -*-
"""✅ ¿Los avisos de patrones del bot ganan MÁS si se espera CONFIRMACIÓN? (pedido del usuario, 11-dic-2026)
Repite con datos reales, vela por vela, los avisos del bot de hoy (mismo código: a favor de la tendencia, patrón firme)
en los mercados del escáner, 1H y 15m, y compara tres maneras de entrar:
  · AL CIERRE de la vela del patrón (como hoy)
  · CONFIRMACIÓN SUAVE: la vela siguiente cierra a favor (sobre el cierre del patrón en compras)
  · CONFIRMACIÓN FUERTE: la vela siguiente cierra más allá del EXTREMO del patrón (sobre su máximo en compras)
Con confirmación se entra al cierre de la vela que confirma; stop y objetivos los mismos del aviso.
Resultado en R (TP1 = beneficio/riesgo, stop = −1) con un coste de 0,05 ATR por operación. No envía nada."""
import os

import numpy as np
import pandas as pd

import ballena_analista as ba
import ballena_torneo as bt
import velas_japonesas as vj
from revisar_avisos_velas import seguir
from revisar_patrones_hoy import bajar, tend_1h, TODOS

DIAS = int(os.environ.get("DIAS", "50"))


def resultado(dv, dm, t_ent, d, e, sl, z1, z2, tf, atr):
    if (e - sl) * d <= 0 or (z1 - e) * d <= 0:
        return None                                  # la confirmación ya pasó el stop o el objetivo
    r = seguir(dv, dm, t_ent, d, z1, z2, sl, tf)
    riesgo = abs(e - sl)
    coste = 0.05 * atr / riesgo
    if r.startswith("✅"):
        return abs(z1 - e) / riesgo - coste
    if r.startswith("❌"):
        return -1.0 - coste
    return None


def main():
    ahora = pd.Timestamp.now(tz="UTC")
    desde = ahora - pd.Timedelta(days=DIAS)
    filas = []
    for nombre in ba.ESCANER_MERCADOS:
        try:
            d = {tf: bajar(TODOS.get(nombre), tf) for tf in ("1h", "15m", "5m")}
        except Exception as ex:  # noqa: BLE001
            print(f"  {nombre}: sin datos ({ex})", flush=True)
            continue
        h1 = d["1h"]
        for tf, sub in (("1h", "15m"), ("15m", "5m")):
            dv, dm = d[tf], d[sub]
            if dv is None or dm is None or len(dv) < 320:
                continue
            paso = pd.Timedelta(tf)
            ini = max(desde, dm.index[0])
            idx = list(dv.index)
            n0 = len(filas)
            for t in dv.index[(dv.index >= ini) & (dv.index + 2 * paso <= ahora)]:
                hist = dv[dv.index <= t]
                if len(hist) < 300:
                    continue
                tend = tend_1h(hist) if tf == "1h" else bt.tend_triple(hist, h1[h1.index <= t])
                pl = []
                if not vj.aviso(hist.iloc[-300:], nombre, tf.upper(), tend=tend, solo_tend=True, vela_t=t, tf_delta=paso,
                                plan=pl, firme_tol=bt.VELAS_FIRME_TOL if bt.VELAS_FIRME else None) or not pl:
                    continue
                p = pl[0]
                dd, e, sl, z1, z2 = p["d"], p["e"], p["sl"], p["z1"], p["z2"]
                atr = float(vj.analizar(hist.iloc[-300:])["atr"])
                vela = dv.loc[t]
                sig = dv.iloc[idx.index(t) + 1]
                t_sig = dv.index[idx.index(t) + 1]
                f = dict(m=nombre, tf=tf, est=p["ctx"])
                f["cierre"] = resultado(dv, dm, t + paso, dd, e, sl, z1, z2, tf, atr)
                suave = (sig.close > e) if dd > 0 else (sig.close < e)
                fuerte = (sig.close > vela.high) if dd > 0 else (sig.close < vela.low)
                rc = resultado(dv, dm, t_sig + paso, dd, float(sig.close), sl, z1, z2, tf, atr)
                f["suave"] = rc if suave else np.nan
                f["fuerte"] = rc if fuerte else np.nan
                f["sin_conf"] = (not suave)
                filas.append(f)
            print(f"  {nombre} {tf}: {len(filas) - n0} avisos", flush=True)
    df = pd.DataFrame(filas)
    print(f"\n━━━━━━━━ ✅ ¿CONFIRMACIÓN? avisos de patrones del bot · últimos {DIAS} días · {len(df)} avisos ━━━━━━━━", flush=True)

    def linea(s, et):
        s = pd.to_numeric(s, errors="coerce").dropna()
        if not len(s):
            print(f"  {et:42s} sin operaciones", flush=True)
            return
        print(f"  {et:42s} n={len(s):4d} · acierto {(s > 0).mean() * 100:5.1f}% · {s.mean():+.3f}R por operación · "
              f"total {s.sum():+.1f}R", flush=True)

    for tf in ("15m", "1h", None):
        g = df if tf is None else df[df.tf == tf]
        print(f"\n▶ {'TODO JUNTO' if tf is None else tf.upper()}", flush=True)
        linea(g["cierre"], "AL CIERRE del patrón (como hoy)")
        linea(g["suave"], "CONFIRMACIÓN SUAVE (cierra a favor)")
        linea(g["fuerte"], "CONFIRMACIÓN FUERTE (cierra tras el extremo)")
        linea(g.loc[g.sin_conf, "cierre"], "· los que NO se confirmaron (al cierre)")
    print("\n▶ por mercado: al cierre → con confirmación fuerte", flush=True)
    for m, g in df.groupby("m"):
        a = pd.to_numeric(g["cierre"], errors="coerce").dropna()
        b = pd.to_numeric(g["fuerte"], errors="coerce").dropna()
        print(f"  {m:14s} {a.mean() if len(a) else float('nan'):+.3f}R (n={len(a)}) → {b.mean() if len(b) else float('nan'):+.3f}R (n={len(b)})",
              flush=True)


if __name__ == "__main__":
    main()
