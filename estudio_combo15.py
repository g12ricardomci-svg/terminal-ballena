# -*- coding: utf-8 -*-
"""
⭐ COMBO en grafico de 15 MINUTOS.
Yahoo solo da ~59 dias de velas de 15m (el Oro, por PAXG, ~240 dias): todo es examen (la regla ya estaba fija,
elegida en 1H con datos hasta 2025), pero la muestra es corta. Se compara con el COMBO de 1H en las MISMAS fechas.
Regla en 15m: Lectura (1D/4H/1H) y Reversion de acuerdo. Se prueban franjas horarias y plazos (4h, 8h, 16h).
No envia nada.
"""
import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

CANDIDATOS.setdefault("Russell 2000 (US2000)", ("RTY=F", None, 0.01, 0.4))
MERC = ec.MERC + ["Russell 2000 (US2000)"] + ec.CONTROL
FRANJAS = {"20-23 UTC (como 1H)": (20, 24), "00-06 Asia": (0, 7), "07-12 Londres": (7, 13), "13-15 apertura NY": (13, 16),
           "16-19 tarde NY": (16, 20), "todo el día": (0, 24)}


def combo(df, sup):
    cas, _f, a = et.casillas(df, sup)
    lec, rev = cas["Lectura (score)"].to_numpy(), cas["Reversión (▲ vs ▼)"].to_numpy()
    return np.where((lec != 0) & (lec == rev), lec, 0), np.asarray(a, float)


def medir(df, s, a, sp, h0, h1, H, desde):
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    hora = df.index.hour
    ok = (hora >= h0) & (hora < h1) & (df.index >= desde) & (s != 0)
    R, libre = [], 0
    for i in np.nonzero(ok)[0]:
        if i < max(libre, 200):
            continue
        r = ec.operar(o, h, l, c, a, i, int(s[i]), 2.0, 1.0, H, 0, False, sp)
        if r is None:
            continue
        libre = i + H
        R.append(r)
    return np.array(R)


def txt(R):
    return f"{100 * (R > 0).mean():3.0f}% {R.mean():+.3f}R (n{len(R):3d})" if len(R) else "     sin casos     "


def main():
    total = {}
    for m in MERC:
        yf_t, ex, _v, sp = CANDIDATOS[m]
        try:
            d15 = et.datos(yf_t, ex, "15m")
            sup15 = [et.superior(yf_t, ex, r, None) for r in et.SUPERIOR["15m"]]
            h1 = et.datos(yf_t, ex, "1h")
            sup1 = [et.superior(yf_t, ex, r, None) for r in et.SUPERIOR["1h"]]
        except Exception as e:  # noqa: BLE001
            print(m, "error", e)
            continue
        if d15 is None or len(d15) < 400 or h1 is None or any(x is None for x in sup15 + sup1):
            print(m, "sin datos de 15m")
            continue
        desde = d15.index[200]
        print(f"\n{m}: 15m desde {d15.index[0]:%Y-%m-%d} ({len(d15)} velas) · examen desde {desde:%Y-%m-%d}", flush=True)
        s15, a15 = combo(d15, sup15)
        s1, a1 = combo(h1, sup1)
        r1 = medir(h1, s1, a1, sp, 20, 24, 16, desde)
        print(f"  1H  COMBO actual 20-23 UTC (16 velas)        {txt(r1)}")
        total.setdefault(("1H", "20-23 UTC (como 1H)", 16), []).extend(r1)
        for fr, (a_, b_) in FRANJAS.items():
            for H in (16, 32, 64):
                r = medir(d15, s15, a15, sp, a_, b_, H, desde)
                total.setdefault(("15m", fr, H), []).extend(r)
                print(f"  15m {fr:22s} plazo {H:2d} velas ({H // 4:2d}h) {txt(r)}")
    print("\nTODOS LOS MERCADOS JUNTOS (mismas fechas)")
    for (tf, fr, H), R in total.items():
        print(f"  {tf:3s} {fr:22s} plazo {H:2d} velas  {txt(np.array(R))}")


if __name__ == "__main__":
    main()
