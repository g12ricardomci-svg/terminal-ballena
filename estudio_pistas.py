# -*- coding: utf-8 -*-
"""
🔎 EXAMEN CIEGO DE 3 PISTAS (10-dic-2026). Salieron del BLOQUE VIEJO (2024 → abr-2026) de los 4 sistemas del usuario
(estudio_4sistemas): cada sistema ganaba en UN mercado concreto. Se prerregistran AHORA, sin tocar ninguna regla, y se
examinan UNA sola vez en lo nuevo (abr-2026 → hoy), con costes al doble. Bonferroni: 3 pistas → p < 0,0167.
  1 BARRIDO de liquidez en ORO        (bloque viejo: 367 ops · +0,185R · PF 1,33 · p=0,0099)
  2 VWAP snapback en BITCOIN          (bloque viejo: 120 ops · +0,176R · PF 1,27 · p=0,0136)
  3 APERTURA Nueva York en ETHEREUM   (bloque viejo: 138 ops · +0,179R · PF 1,28 · p=0,0182)
No envía nada.
"""
import numpy as np
import pandas as pd

import estudio_15m as e15
import estudio_4sistemas as s4

PISTAS = [("3 BARRIDO de liquidez", "Oro (XAU)"), ("4 VWAP snapback", "Bitcoin"), ("2 APERTURA Nueva York", "Ethereum")]


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    umbral = 0.05 / len(PISTAS)
    print(f"Bonferroni: p < {umbral:.4f}")
    for sis, m in PISTAS:
        fn, base, grid = s4.SISTEMAS[sis]
        df = bd.velas_ccxt(merc[m][2], "15m", desde=ahora - pd.Timedelta(days=950))
        M = s4.preparar(df, usu.get(m, (None, 0.0))[1] or 0.0)
        o = [(m,) + x for x in e15.correr(M, fn(M, *base))]
        viejo = [x for x in o if x[1] < s4.CORTE]
        nuevo = [x for x in o if x[1] >= s4.CORTE]
        print(f"\n━━ {sis} en {m} · regla tal cual {base}")
        print(f"   📘 bloque viejo (de donde salió la pista): {e15.linea(viejo)}")
        print(f"   📝 EXAMEN CIEGO (abr-2026 → hoy):          {e15.linea(nuevo)}")
        if nuevo:
            _, p = e15.p_gemela(nuevo)
            ok = np.mean([x[2] for x in nuevo]) > 0 and p < umbral
            print("   " + ("✅✅ PASA el examen ciego" if ok else "❌ no pasa"))
        # hermanas en este mercado, en lo nuevo (¿meseta?)
        r = []
        for v in grid:
            on = [x for x in e15.correr(M, fn(M, *v)) if x[0] >= s4.CORTE]
            if len(on) >= 20:
                r.append(np.mean([x[1] for x in on]))
        if r:
            print(f"   🏔️ sus 27 hermanas en el examen: ganan {np.mean(np.array(r) > 0) * 100:.0f}% · mediana {np.median(r):+.3f}R")


if __name__ == "__main__":
    main()
