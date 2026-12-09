# -*- coding: utf-8 -*-
"""Revisa con precios reales un COMBO que no se envio: Dow, vela 2026-12-08 23:00Z, COMPRA. No envia nada."""
import pandas as pd

import ballena_dorada as bd
import combo_estrella as ce

T, D, TICK = pd.Timestamp("2026-12-08 23:00", tz="UTC"), 1, "YM=F"
h1 = bd.velas_yf(TICK, "1h", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=40))
h1 = bd.solo_cerradas(h1, "1h")
hasta = h1[h1.index <= T]
d, c, at = ce.senal(hasta, ce.diario(TICK))
print(f"Señal recalculada en {hasta.index[-1]}: dir {d} · entrada {c} · ATR {at:.1f}")
p = ce.plan(D, c, at)
op = {**p, "t_vela": str(T), "persigue": True, "sl0": p["sl"]}
print(f"Plan: COMPRA {c:.0f} · SL {p['sl']:.0f} · TP {p['tp']:.0f}")
res, r = ce.seguir(op, h1)
print("Resultado:", res, None if r is None else f"{r:+.2f}R", "· SL actual", round(op["sl"]))
print(h1[h1.index > T].head(34)[["open", "high", "low", "close"]].round(0).to_string())
