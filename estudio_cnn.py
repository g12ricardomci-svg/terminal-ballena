# -*- coding: utf-8 -*-
"""
DEEP LEARNING QUE "VE" EL GRAFICO: red neuronal convolucional (CNN con dilataciones, tipo WaveNet/TCN)
que mira el dibujo de las ultimas 64 velas de 1H (apertura, maximo, minimo, cierre y volumen, en ATR) y la hora,
como lo haria un trader humano, y aprende si comprar o vender llega antes al TP (2 ATR) que al SL (1 ATR).
Aprende con datos hasta 2025 (y se re-entrena a mitad de 2026 solo con el pasado). Examen 2026-1 | 2026-2.
Se prueba sola y como filtro del ⭐ COMBO (con y sin consenso entre mercados). No envia nada.
"""
import time

import numpy as np
import pandas as pd

import estudio_combo as ec
from estudio_mercados import CANDIDATOS

CANDIDATOS.setdefault("Russell 2000 (US2000)", ("RTY=F", None, 0.01, 0.4))
MERC = ec.MERC + ["Russell 2000 (US2000)"] + ec.CONTROL
VENT, H = 64, 16


def ventanas(x):
    """(X [n, 5, 64] para LARGO, indices validos, resultados R largo y corto)."""
    df, a = x["df"], x["a"]
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    v = np.log1p(df["volume"].astype(float).fillna(0).to_numpy())
    v = (v - pd.Series(v).rolling(200, min_periods=20).mean().to_numpy()) / (
        pd.Series(v).rolling(200, min_periods=20).std().to_numpy() + 1e-9)
    idx = np.arange(max(300, VENT), len(df) - H - 1)
    idx = idx[a[idx] > 0]
    X = np.zeros((len(idx), 5, VENT), np.float32)
    for j, i in enumerate(idx):
        s = slice(i - VENT + 1, i + 1)
        X[j, 0], X[j, 1], X[j, 2], X[j, 3] = [(z[s] - c[i]) / a[i] for z in (o, h, l, c)]
        X[j, 4] = np.nan_to_num(v[s])
    RL = np.array([ec.operar(o, h, l, c, a, i, 1, 2.0, 1.0, H, 0, False, x["sp"]) for i in idx], float)
    RS = np.array([ec.operar(o, h, l, c, a, i, -1, 2.0, 1.0, H, 0, False, x["sp"]) for i in idx], float)
    return np.clip(X, -20, 20), idx, RL, RS


def espejo(X):
    """La misma ventana vista como VENTA: precios al reves (y maximo <-> minimo)."""
    Y = X.copy()
    Y[:, 0], Y[:, 3] = -X[:, 0], -X[:, 3]
    Y[:, 1], Y[:, 2] = -X[:, 2], -X[:, 1]
    return Y


def red():
    import torch.nn as nn

    class CNN(nn.Module):
        def __init__(self):
            super().__init__()
            capas, ch = [], 6
            for dil in (1, 2, 4, 8, 16):
                capas += [nn.Conv1d(ch, 32, 3, padding=dil, dilation=dil), nn.GELU(), nn.BatchNorm1d(32)]
                ch = 32
            self.conv = nn.Sequential(*capas)
            self.cab = nn.Sequential(nn.Dropout(0.3), nn.Linear(64, 32), nn.GELU(), nn.Linear(32, 1))

        def forward(self, x):
            z = self.conv(x)
            return self.cab(__import__("torch").cat([z.mean(-1), z[..., -1]], 1)).squeeze(-1)
    return CNN()


def entrenar(X, Y, epocas=8):
    import torch
    torch.manual_seed(7)
    m = red()
    opt = torch.optim.AdamW(m.parameters(), 1e-3, weight_decay=1e-3)
    n = len(X)
    corte = int(n * 0.9)                      # el ultimo 10 % (en el tiempo) para parar a tiempo
    Xt, Yt = torch.tensor(X), torch.tensor(Y, dtype=torch.float32)
    lossf = torch.nn.BCEWithLogitsLoss()
    mejor, estado, paciencia = 9e9, None, 0
    for ep in range(epocas):
        m.train()
        perm = torch.randperm(corte)
        for k in range(0, corte, 512):
            b = perm[k:k + 512]
            opt.zero_grad()
            lossf(m(Xt[b]), Yt[b]).backward()
            opt.step()
        m.eval()
        with torch.no_grad():
            val = float(lossf(m(Xt[corte:]), Yt[corte:]))
        if val < mejor - 1e-4:
            mejor, estado, paciencia = val, {k: v.clone() for k, v in m.state_dict().items()}, 0
        else:
            paciencia += 1
            if paciencia >= 2:
                break
    if estado:
        m.load_state_dict(estado)
    m.eval()
    return m


def predecir(m, X):
    import torch
    out = []
    with torch.no_grad():
        for k in range(0, len(X), 4096):
            out.append(torch.sigmoid(m(torch.tensor(X[k:k + 4096]))).numpy())
    return np.concatenate(out) if out else np.zeros(0)


def txt(R):
    R = np.asarray(R, float)
    return f"{100 * (R > 0).mean():3.0f}% {R.mean():+.3f}R (n{len(R):4d})" if len(R) else "      sin casos      "


def main():
    t0 = time.time()
    M = {}
    for m in MERC:
        try:
            x = ec.cargar(m)
        except Exception as e:  # noqa: BLE001
            print(m, "error", e)
            continue
        if x is not None:
            M[m] = x
    ec.candidatos(M)
    filas = []
    for m, x in M.items():
        X, idx, RL, RS = ventanas(x)
        t = x["df"].index[idx]
        hora = (t.hour.to_numpy() - 11.5) / 7
        X = np.concatenate([X, np.repeat(hora[:, None, None], VENT, 2).astype(np.float32)], 1)
        filas.append({"m": m, "X": X, "idx": idx, "RL": RL, "RS": RS, "t": t, "base": x["base"][idx],
                      "cons": x["consenso"][idx], "tr": np.array([ec.tramo(z) for z in t])})
        print(f"{m}: {len(idx)} ventanas", flush=True)
    todo = lambda k: np.concatenate([f[k] for f in filas])
    X, RL, RS, T, t = todo("X"), todo("RL"), todo("RS"), todo("tr"), pd.DatetimeIndex(np.concatenate([f["t"] for f in filas]))
    Xs = np.concatenate([espejo(X[:, :5]), X[:, 5:]], 1)
    orden = np.argsort(t.values)
    mitad = pd.Timestamp("2026-06-30", tz="UTC")
    pL, pS = np.zeros(len(X)), np.zeros(len(X))
    for nombre, hasta, usar in (("hasta 2025", ec.INI - pd.Timedelta(days=1), T <= 1),
                                ("hasta jun-2026", mitad, T == 2)):
        ent = orden[(t[orden] < hasta) & ~np.isnan(RL[orden]) & ~np.isnan(RS[orden])]
        XX = np.concatenate([X[ent], Xs[ent]])
        YY = np.concatenate([RL[ent] > 0, RS[ent] > 0]).astype(np.float32)
        o2 = np.argsort(np.concatenate([t.values[ent], t.values[ent]]), kind="stable")
        print(f"entreno CNN con {len(o2)} ejemplos ({nombre})...", flush=True)
        mod = entrenar(XX[o2], YY[o2])
        sel = np.nonzero(usar)[0]
        pL[sel], pS[sel] = predecir(mod, X[sel]), predecir(mod, Xs[sel])
        if nombre == "hasta 2025":
            ref = np.maximum(pL[T == 0], pS[T == 0])
    print(f"listo en {time.time() - t0:.0f}s")
    d = np.where(pL >= pS, 1, -1)
    p = np.maximum(pL, pS)
    R = np.where(d > 0, RL, RS)
    print("\nCNN SOLA (elige la dirección con más nota; una operación a la vez por mercado)")
    print(f"  al azar: 2026-1 {txt(RL[T == 1])} · 2026-2 {txt(RL[T == 2])}")
    off = np.cumsum([0] + [len(f["idx"]) for f in filas])
    for q in (80, 90, 95, 98):
        corte = np.percentile(ref, q)
        res = {0: [], 1: [], 2: []}
        for k, f in enumerate(filas):
            libre = -1
            for j in range(off[k], off[k + 1]):
                i = f["idx"][j - off[k]]
                if p[j] >= corte and i >= libre and not np.isnan(R[j]):
                    res[T[j]].append(R[j])
                    libre = i + H
        print(f"  top {100 - q:2d}%: hasta 2025 (aprendido) {txt(res[0])} · 2026-1 {txt(res[1])} · 2026-2 {txt(res[2])}")

    print("\n⭐ COMBO (20-23 UTC, 5 mercados) filtrado por la CNN")
    hora = t.hour.to_numpy()
    base, cons = todo("base"), todo("cons")
    cinco = np.concatenate([[f["m"] in ec.MERC + ["Russell 2000 (US2000)"]] * len(f["idx"]) for f in filas])
    es = cinco & (hora >= 20) & (base != 0)
    pc = np.where(base > 0, pL, pS)
    Rc = np.where(base > 0, RL, RS)
    rc = pc[es & (T == 0)]
    for nom, m_ in (("todos los COMBO", es), ("CNN a favor (mitad de arriba)", es & (pc >= np.median(rc))),
                    ("CNN top 30 %", es & (pc >= np.percentile(rc, 70))),
                    ("CNN mitad de arriba + consenso≥2", es & (pc >= np.median(rc)) & (cons >= 2)),
                    ("solo consenso≥2 (referencia)", es & (cons >= 2))):
        print(f"  {nom:34s} hasta 2025 {txt(Rc[m_ & (T == 0)])} · 2026-1 {txt(Rc[m_ & (T == 1)])} · "
              f"2026-2 {txt(Rc[m_ & (T == 2)])}")
    print("  (sin 'una a la vez': cuenta cada vela COMBO; sirve para comparar filtros entre sí)")


if __name__ == "__main__":
    main()
