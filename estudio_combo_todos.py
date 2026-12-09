# -*- coding: utf-8 -*-
"""
ESTUDIO: el ⭐ COMBO (1H, 20-23 UTC, Lectura + Reversion de acuerdo, sin fin de mes, TP 2 / SL 1 ATR, 16 velas)
en TODOS los mercados de Riki, con precios reales (yfinance ~2 años de 1H) y spread. Sin mirar el futuro.
Tramos: hasta 2025 · 2026-1 · 2026-2. Un mercado PASA si gana (media > 0) en los 3 tramos.
"""
import numpy as np
import pandas as pd

import ballena_analista as ba
import ballena_dorada as bd
import combo_estrella as ce
import estudio_tabla as et

C1, C2 = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")
TR = ("hasta 2025", "2026-1", "2026-2")


def ops(h1, d1, sp):
    cas, _f, a = et.casillas(h1, ce._sup(h1, d1))
    a = np.asarray(a, float)
    lec, rev = cas["Lectura (score)"].to_numpy(), cas["Reversión (▲ vs ▼)"].to_numpy()
    o, h, l, c = (h1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    s = np.where((h1.index.hour >= ce.HORA_DESDE) & (lec != 0) & (lec == rev), lec, 0)
    out, libre = [], 0
    for i in np.nonzero(s != 0)[0]:
        if i < max(libre, 300) or i + ce.VELAS >= len(h1) or not a[i] > 0 or ce.fin_de_mes(h1.index[i]):
            continue
        libre = i + ce.VELAS
        t = h1.index[i]
        out.append((0 if t < C1 else 1 if t < C2 else 2, ce._resultado(o, h, l, c, a, i, int(s[i]), sp)))
    return out


def main():
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    nombres = list(dict.fromkeys(ba.BRUJULA_MERCADOS + list(ce.MERCADOS_COMBO)))
    pasan, filas = [], []
    for nombre in nombres:
        _r, yf_t, _e, fam = merc[nombre]
        clave = ba.registrar(nombre)
        sp = float(bd.MERCADOS.get(clave, {}).get("spread", 0.0) or 0.0)
        h1 = bd.velas_yf(yf_t, "1h", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=729))
        d1 = ce.diario(yf_t)
        if h1 is None or d1 is None or len(h1) < 800:
            print(f"{nombre:<20} sin datos")
            continue
        h1 = h1.iloc[:-1]
        x = ops(h1, d1, sp)
        partes, ok = [], True
        for k, nom in enumerate(TR):
            r = [v for t, v in x if t == k]
            if len(r) < 5:
                partes.append(f"{nom} pocos ({len(r)})")
                ok = False
                continue
            m = float(np.mean(r))
            ok &= m > 0
            partes.append(f"{nom} {100 * np.mean([v > 0 for v in r]):3.0f}% {m:+.2f}R (n {len(r)})")
            filas.append({"m": nombre, "tramo": k, "n": len(r), "r": m})
        flag = "✅ PASA" if ok else "❌"
        if ok:
            pasan.append(nombre)
        print(f"{flag:<7} {nombre:<20} " + " | ".join(partes), flush=True)
    print("\nPASAN (ganan en los 3 tramos):", ", ".join(pasan) or "ninguno")


if __name__ == "__main__":
    main()
