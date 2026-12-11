# -*- coding: utf-8 -*-
"""
🔍 ¿CÓMO VAN LOS PATRONES DE HOY? Repite con datos reales, vela por vela, lo que hace la jefa desde la versión nueva
(14:15 UTC): en cada mercado, en 1H y 15m, el aviso de patrón (mismo código, mismo filtro "a favor de la tendencia")
y sigue cada uno: ✅ TP1 / ✅✅ TP2 · ❌ stop (cierre de una vela de su temporalidad más allá) · ⏳ abierto.
No envía nada. (Sirve porque los registros del bot de esas horas no se pueden leer.)
"""
import re
import sys

import pandas as pd

import ballena_analista as ba
import ballena_dorada as bd
import ballena_torneo as bt
import velas_japonesas as vj
from revisar_avisos_velas import seguir

DESDE = pd.Timestamp(sys.argv[1] if len(sys.argv) > 1 else "2026-12-11 14:15", tz="UTC")
TODOS = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
SIN_15M = ("FTSE 100 (UK100)", "DAX (GER40)")                     # Yahoo los da con ~15 min de retraso: no salen


def bajar(spec, tf):
    ahora = pd.Timestamp.now(tz="UTC")
    if spec[2] and spec[3] == "cripto":
        return bd.velas_ccxt(spec[2], tf, desde=ahora - pd.Timedelta(days=59 if tf == "1h" else 12 if tf == "15m" else 4))
    return bd.velas_yf(spec[1], tf, desde=ahora - pd.Timedelta(days=59 if tf in ("1h", "15m") else 5))


def tend_1h(dv):
    cv = dv.close.astype(float)
    e2 = cv.ewm(span=200, adjust=False).mean()
    t2 = 1 if (cv.iloc[-1] > e2.iloc[-1] and e2.iloc[-1] > e2.iloc[-49]) else (
        -1 if (cv.iloc[-1] < e2.iloc[-1] and e2.iloc[-1] < e2.iloc[-49]) else 0)
    return t2 if t2 and bt._tend_htf(cv, "1D", 50, 5, dv.index[-1]) == t2 else 0


def main():
    ahora = pd.Timestamp.now(tz="UTC")
    print(f"━━━━━━━━ 🔍 PATRONES DE VELAS DESDE {DESDE.tz_convert('America/Bogota'):%H:%M} HORA COLOMBIA ━━━━━━━━", flush=True)
    tot = {"✅✅": 0, "✅": 0, "❌": 0, "⏳": 0}
    for nombre in ba.ESCANER_MERCADOS:
        spec = TODOS.get(nombre)
        if not spec:
            continue
        try:
            d = {tf: bajar(spec, tf) for tf in ("1h", "15m", "5m")}
        except Exception as ex:  # noqa: BLE001
            print(f"  {nombre}: sin datos ({ex})", flush=True)
            continue
        h1 = d["1h"]
        for tf, sub in (("1h", "15m"), ("15m", "5m")):
            if tf == "15m" and nombre in SIN_15M:
                continue
            dv, dm = d[tf], d[sub]
            if dv is None or dm is None or len(dv) < 320:
                continue
            paso = pd.Timedelta(tf)
            for t in dv.index[(dv.index + paso >= DESDE) & (dv.index + paso <= ahora)]:
                x = dv[dv.index <= t].iloc[-300:]
                tend = tend_1h(dv[dv.index <= t]) if tf == "1h" else bt.tend_triple(dv[dv.index <= t], h1[h1.index <= t])
                m = vj.aviso(x, nombre, tf.upper(), tend=tend, solo_tend=True, vela_t=t, tf_delta=paso)
                if not m:
                    continue
                num = lambda k: float(re.split(r"\s", m.split(k)[1].strip())[0].replace(",", ""))
                e, sl, z1, z2 = num("ENTRADA: "), num("STOP: "), num("TP1: "), num("TP2: ")
                dd = 1 if "COMPRA" in m else -1
                r = seguir(dv, dm, t + paso, dd, z1, z2, sl, tf)
                tot[next(k for k in ("✅✅", "✅", "❌", "⏳") if r.startswith(k))] += 1
                pat = m.split("\n")[0].replace("🕯️ PATRÓN: ", "")
                print(f"\n▶ {(t + paso).tz_convert('America/Bogota'):%H:%M} · {nombre} · {tf.upper()} · "
                      f"{'COMPRA ▲' if dd > 0 else 'VENTA ▼'} · {pat}\n   entrada {e:g} · stop {sl:g} · TP1 {z1:g} · TP2 {z2:g}"
                      f"\n   {r}", flush=True)
    print(f"\n━━━━ RESUMEN: ✅✅ TP2 {tot['✅✅']} · ✅ TP1 {tot['✅']} · ❌ stop {tot['❌']} · ⏳ abiertos {tot['⏳']} ━━━━", flush=True)


if __name__ == "__main__":
    main()
