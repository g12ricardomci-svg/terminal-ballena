# -*- coding: utf-8 -*-
"""EXAMEN del codigo INSTALADO (oro_ruptura.py) con precios reales: debe repetir el +0,24R · +0,25R · +0,15R."""
import numpy as np
import pandas as pd

import estudio_combo as ec
import oro_ruptura as orr

C1, C2 = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")


def main():
    x = ec.cargar("Oro (XAU)")
    df, sp = x["df"], x["sp"]
    print(f"Oro 1H {df.index[0]:%Y-%m-%d} → {df.index[-1]:%Y-%m-%d} · {len(df)} velas · spread {sp}")
    ops = orr.historial(df, sp)
    t = pd.DataFrame(ops, columns=["t", "d", "r", "mot"])
    t["tramo"] = np.where(t.t < C1, "hasta 2025", np.where(t.t < C2, "2026-1", "2026-2"))
    for k in ("hasta 2025", "2026-1", "2026-2"):
        y = t[t.tramo == k]
        print(f"  {k:<11} {y.r.mean():+.3f}R · gana {100 * (y.r > 0).mean():.0f}% · n {len(y)} · "
              f"TP {100 * (y.mot == 'tp').mean():.0f}% SL {100 * (y.mot == 'sl').mean():.0f}%")
    print(f"  TOTAL {t.r.mean():+.3f}R por operación · n {len(t)} · peor racha "
          f"{(t.r.cumsum() - t.r.cumsum().cummax()).min():.1f}R")


if __name__ == "__main__":
    main()

