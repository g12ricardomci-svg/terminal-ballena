# -*- coding: utf-8 -*-
"""⭐ ¿Cuánto aciertan los avisos de patrones según sus ESTRELLAS de contexto? Repite con datos reales, vela por vela,
el aviso del bot (mismo código, a favor de la tendencia, patrón firme ±0.1 ATR) en los mercados del escáner, 1H y 15m,
y sigue cada uno: acierto = llega al TP1 antes de que una vela cierre más allá del stop. No envía nada."""
import os
from collections import defaultdict

import pandas as pd

import ballena_analista as ba
import ballena_torneo as bt
import velas_japonesas as vj
from revisar_avisos_velas import seguir
from revisar_patrones_hoy import bajar, tend_1h, TODOS

DIAS = int(os.environ.get("DIAS", "20"))
HOY = os.environ.get("HOY", "")              # "1" → solo hoy (desde las 00:00 hora Colombia), con la lista de cada aviso
FIRME = os.environ.get("FIRME", "1") == "1"


def main():
    ahora = pd.Timestamp.now(tz="UTC")
    desde = ahora - pd.Timedelta(days=DIAS)
    if HOY:
        desde = ahora.tz_convert("America/Bogota").normalize().tz_convert("UTC")
    filas = []
    for nombre in ba.ESCANER_MERCADOS:
        spec = TODOS.get(nombre)
        try:
            d = {tf: bajar(spec, tf) for tf in ("1h", "15m", "5m")}
        except Exception as ex:  # noqa: BLE001
            print(f"  {nombre}: sin datos ({ex})", flush=True)
            continue
        h1 = d["1h"]
        for tf, sub in (("1h", "15m"), ("15m", "5m")):
            dv, dm = d[tf], d[sub]
            if dv is None or dm is None or len(dv) < 320:
                continue
            paso = pd.Timedelta(tf)
            ini = max(desde - paso, dm.index[0])         # el aviso sale al CIERRE de la vela
            n0 = len(filas)
            for t in dv.index[(dv.index >= ini) & (dv.index + paso >= desde) & (dv.index + paso <= ahora)]:
                hist = dv[dv.index <= t]
                if len(hist) < 300:
                    continue
                tend = tend_1h(hist) if tf == "1h" else bt.tend_triple(hist, h1[h1.index <= t])
                pl = []
                m = vj.aviso(hist.iloc[-300:], nombre, tf.upper(), tend=tend, solo_tend=True, vela_t=t, tf_delta=paso,
                             plan=pl, firme_tol=bt.VELAS_FIRME_TOL if FIRME else None)
                if not m or not pl:
                    continue
                p = pl[0]
                r = seguir(dv, dm, t + paso, p["d"], p["z1"], p["z2"], p["sl"], tf)
                res = "tp2" if r.startswith("✅✅") else "tp1" if r.startswith("✅") else "sl" if r.startswith("❌") else "abierto"
                filas.append(dict(m=nombre, tf=tf, t=t, est=p["ctx"], de=p["ctx_de"], res=res, nom=p["nom"]))
            print(f"  {nombre} {tf}: {len(filas) - n0} avisos", flush=True)
    df = pd.DataFrame(filas)
    if HOY and len(df):
        ic = {"tp2": "✅✅ TP2", "tp1": "✅ TP1", "sl": "❌ stop", "abierto": "⏳ abierto"}
        print(f"\n━━━━ 📋 AVISOS DE HOY ({'con' if FIRME else 'sin'} filtro de patrón firme) ━━━━", flush=True)
        for f in sorted(filas, key=lambda f: f["t"]):
            hora = (f["t"] + pd.Timedelta(f["tf"])).tz_convert("America/Bogota")
            print(f"  {hora:%H:%M} · {f['m']} · {f['tf'].upper()} · {f['nom']} · {'⭐' * f['est']} ({f['est']}/{f['de']}) → {ic[f['res']]}",
                  flush=True)
    print(f"\n━━━━━━━━ ⭐ ACIERTOS POR ESTRELLAS · {'HOY' if HOY else f'últimos {DIAS} días'} · {len(df)} avisos ━━━━━━━━", flush=True)
    if df.empty:
        return
    df["gana"] = df.res.isin(["tp1", "tp2"])
    cer = df[df.res != "abierto"]

    def linea(g, etiqueta):
        n, w = len(g), int(g.gana.sum())
        tp2 = int((g.res == "tp2").sum())
        print(f"  {etiqueta:14s} {n:4d} cerrados · aciertos {w:4d} ({w / n * 100:5.1f}%) · llegaron al TP2 {tp2} · stops {n - w}",
              flush=True)

    for tf in ("15m", "1h", None):
        g = cer if tf is None else cer[cer.tf == tf]
        print(f"\n▶ {'TODO JUNTO' if tf is None else tf.upper()}", flush=True)
        for e in sorted(g.est.unique()):
            linea(g[g.est == e], "⭐" * int(e) if e else "0 ⭐")
        for lo, hi, et in ((0, 3, "0-3 ⭐"), (4, 4, "4 ⭐"), (5, 9, "5+ ⭐")):
            x = g[(g.est >= lo) & (g.est <= hi)]
            if len(x):
                linea(x, "· " + et)
        if len(g):
            linea(g, "TOTAL")
    print(f"\n  abiertos (sin resultado aún): {int((df.res == 'abierto').sum())}", flush=True)
    print("\n▶ por mercado (todas las estrellas)", flush=True)
    for m_, g in cer.groupby("m"):
        linea(g, m_[:14])


if __name__ == "__main__":
    main()
