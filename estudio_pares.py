# -*- coding: utf-8 -*-
"""
ARBITRAJE ESTADISTICO DE PARES (la matematica de los fondos cuantitativos y del HFT, a escala de 1H).
Dos mercados que se mueven juntos (Nasdaq-S&P, Dow-S&P, Russell-S&P, Oro-Plata, Nasdaq-Dow): cuando su
diferencia (spread, con cobertura calculada SOLO con el pasado) se aleja mucho de lo normal (z-score), se
compra el barato y se vende el caro, esperando que vuelvan a juntarse.
  - cobertura (beta) por minimos cuadrados con las ultimas 500 velas
  - z = (spread - media) / desviacion de las ultimas 200 velas
  - entra con |z| >= 1,5 / 2 / 2,5 · sale en z = 0 · stop en |z| = entrada + 2 · maximo 48 velas
  - filtro de Hurst (< 0,5 = el spread tiende a volver) y semivida de Ornstein-Uhlenbeck
R = ganancia en unidades del riesgo hasta el stop. Costes: spread de las dos patas.
Examen: 2025 | 2026-1 | 2026-2 (no se ajusta nada con 2026). No envia nada.
"""
import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

CANDIDATOS.setdefault("Russell 2000 (US2000)", ("RTY=F", None, 0.01, 0.4))
PARES = [("NASDAQ 100 (NAS100)", "S&P 500 (US500)"), ("Dow Jones (US30)", "S&P 500 (US500)"),
         ("Russell 2000 (US2000)", "S&P 500 (US500)"), ("NASDAQ 100 (NAS100)", "Dow Jones (US30)"),
         ("Oro (XAU)", "Plata (XAG)")]


def hurst(x):
    """Exponente de Hurst por rango de varianzas (< 0,5 revierte, > 0,5 tiende)."""
    x = np.asarray(x, float)
    lags = np.array([2, 4, 8, 16, 32])
    tau = [np.std(x[k:] - x[:-k]) for k in lags]
    if min(tau) <= 0:
        return 0.5
    return float(np.polyfit(np.log(lags), np.log(tau), 1)[0])


def semivida(s):
    ds, s1 = np.diff(s), s[:-1] - s[:-1].mean()
    b = np.dot(s1, ds) / max(np.dot(s1, s1), 1e-12)
    return -np.log(2) / b if b < 0 else np.inf


def preparar(a, b):
    ya, yb = (np.log(et.datos(*CANDIDATOS[m][:2], "1h")["close"]) for m in (a, b))
    df = pd.concat([ya.rename("a"), yb.rename("b")], axis=1).dropna()
    cA, cB = (CANDIDATOS[m][3] for m in (a, b))
    coste = (cA / np.exp(df["a"]) + cB / np.exp(df["b"])).to_numpy()   # coste de ida en log (las dos patas)
    xa, xb = df["a"].to_numpy(), df["b"].to_numpy()
    n = len(df)
    beta, H, HL = (np.full(n, np.nan) for _ in range(3))
    for i in range(500, n, 24):                    # cada dia, SOLO con las 500 velas anteriores
        bb = np.polyfit(xb[i - 500:i], xa[i - 500:i], 1)[0]
        sp = xa[i - 500:i] - bb * xb[i - 500:i]
        beta[i:i + 24], H[i:i + 24], HL[i:i + 24] = bb, hurst(sp), semivida(sp[-300:])
    return df.index, xa, xb, beta, coste, H, HL


def operar(idx, xa, xb, beta, coste, H, HL, ent, filtro):
    """La cobertura queda FIJA durante cada operacion (como en la vida real)."""
    R, T, i, n = [], [], 700, len(xa)
    while i < n - 50:
        b = beta[i]
        if np.isnan(b) or (filtro == "Hurst < 0,5" and not H[i] < 0.5) or \
                (filtro == "semivida < 48 velas" and not HL[i] < 48):
            i += 1
            continue
        ven = xa[i - 200:i] - b * xb[i - 200:i]
        mu, sd = ven.mean(), ven.std()
        e = xa[i] - b * xb[i]
        z = (e - mu) / sd if sd > 0 else 0.0
        if abs(z) < ent:
            i += 1
            continue
        d = -np.sign(z)                               # z alto: vende el spread
        riesgo = 2 * sd
        stop = e - d * riesgo
        for k in range(i + 1, min(i + 48, n - 1) + 1):
            sk = xa[k] - b * xb[k]
            if (sk - stop) * d <= 0 or (sk - mu) * np.sign(z) <= 0:
                break
        r = d * (sk - e) / riesgo - 2 * coste[i] / riesgo
        R.append(r)
        T.append(ec.tramo(idx[i]))
        i = k + 1
    return np.array(R), np.array(T)


def txt(R):
    return f"{100 * (R > 0).mean():3.0f}% {R.mean():+.3f}R (n{len(R):3d})" if len(R) else "     sin casos     "


def main():
    total = {}
    for a, b in PARES:
        try:
            idx, xa, xb, beta, coste, H, HL = preparar(a, b)
        except Exception as e:  # noqa: BLE001
            print(a, b, "error", e)
            continue
        print(f"\n{a} vs {b}: {len(idx)} velas · Hurst medio {np.nanmean(H):.2f} · semivida mediana "
              f"{np.nanmedian(HL[np.isfinite(HL)]) if np.isfinite(HL).any() else float('nan'):.0f} velas", flush=True)
        for ent in (1.5, 2.0, 2.5):
            for fil in ("sin filtro", "Hurst < 0,5", "semivida < 48 velas"):
                R, T = operar(idx, xa, xb, beta, coste, H, HL, ent, fil)
                total.setdefault((ent, fil), []).append((R, T))
                print(f"  |z|≥{ent} {fil:20s} hasta 2025 {txt(R[T == 0])} · 2026-1 {txt(R[T == 1])} · "
                      f"2026-2 {txt(R[T == 2])}")
    print("\nTODOS LOS PARES JUNTOS")
    for (ent, fil), L in total.items():
        R, T = np.concatenate([x[0] for x in L]), np.concatenate([x[1] for x in L])
        print(f"  |z|≥{ent} {fil:20s} hasta 2025 {txt(R[T == 0])} · 2026-1 {txt(R[T == 1])} · 2026-2 {txt(R[T == 2])}")


if __name__ == "__main__":
    main()
