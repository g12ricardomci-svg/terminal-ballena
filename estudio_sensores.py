# -*- coding: utf-8 -*-
"""
SENSORES NUEVOS para el ⭐ COMBO (todos con datos reales del dia ANTERIOR, sin mirar el futuro):
  VIX9D/VIX (miedo de muy corto plazo) · VIX/VIX3M (curva del miedo) · VVIX (miedo del miedo) · SKEW (miedo a
  caidas extremas) · Bitcoin/Ethereum/ETH-BTC/miedo cripto · MOVE (volatilidad de bonos) · credito HYG/IEF 5d · amplitud RSP/SPY 5d (sube todo o solo
  unas pocas) · cobre/oro 5d (termometro de la economia) · Bitcoin 1d (apetito de riesgo) · USD/JPY 5d (carry).
Para cada sensor: COMBOs con el sensor ALTO vs BAJO (corte = mediana hasta 2025), y los de cambio tambien
"a favor / en contra" de la operacion. Examen 2025 | 2026-1 | 2026-2. No envia nada.
"""
import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_combo2 as c2
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

CANDIDATOS.setdefault("Russell 2000 (US2000)", ("RTY=F", None, 0.01, 0.4))
MERC = ec.MERC + ["Russell 2000 (US2000)"]
TICKERS = ["^VIX", "^VIX9D", "^VIX3M", "^VVIX", "^SKEW", "^MOVE", "HYG", "IEF", "RSP", "SPY", "HG=F", "GC=F",
           "BTC-USD", "ETH-USD", "JPY=X"]


def diario(t):
    d = et.superior(t, None, "1d", None)
    if d is None or len(d) < 50:
        return None
    c = d["close"].astype(float)
    c.index = (c.index.tz_convert("UTC") if c.index.tz is not None else c.index.tz_localize("UTC")).floor("D")
    return c[~c.index.duplicated(keep="last")]


def sensores():
    S = {}
    for t in TICKERS:
        try:
            S[t] = diario(t)
            print(f"{t}: {0 if S[t] is None else len(S[t])} días", flush=True)
        except Exception as e:  # noqa: BLE001
            print(t, "error", e)
            S[t] = None
    out = {}
    ok = lambda *k: all(S.get(x) is not None for x in k)
    if ok("^VIX9D", "^VIX"):
        out["VIX9D/VIX (miedo corto plazo)"] = (S["^VIX9D"] / S["^VIX"]).dropna(), False
    if ok("^VIX", "^VIX3M"):
        out["VIX/VIX3M (curva del miedo)"] = (S["^VIX"] / S["^VIX3M"]).dropna(), False
    for t, n in (("^VVIX", "VVIX (miedo del miedo)"), ("^SKEW", "SKEW (miedo a desplomes)"),
                 ("^MOVE", "MOVE (volatilidad de bonos)")):
        if ok(t):
            out[n] = S[t], False
    if ok("HYG", "IEF"):
        out["crédito HYG/IEF 5d"] = np.log(S["HYG"] / S["IEF"]).dropna().diff(5), True
    if ok("RSP", "SPY"):
        out["amplitud RSP/SPY 5d"] = np.log(S["RSP"] / S["SPY"]).dropna().diff(5), True
    if ok("HG=F", "GC=F"):
        out["cobre/oro 5d"] = np.log(S["HG=F"] / S["GC=F"]).dropna().diff(5), True
    if ok("BTC-USD"):
        out["Bitcoin 1d"] = np.log(S["BTC-USD"]).diff(1), True
    if ok("BTC-USD"):
        b = np.log(S["BTC-USD"])
        out["Bitcoin 5d"] = b.diff(5), True
        out["Bitcoin volatilidad 10d"] = b.diff().rolling(10).std(), False
    if ok("ETH-USD"):
        out["Ethereum 1d"] = np.log(S["ETH-USD"]).diff(1), True
    if ok("ETH-USD", "BTC-USD"):
        out["ETH/BTC 5d (apetito cripto)"] = np.log(S["ETH-USD"] / S["BTC-USD"]).dropna().diff(5), True
    fg = miedo_cripto()
    if fg is not None:
        out["Miedo y codicia cripto"] = fg, False
        out["Miedo y codicia cripto 5d"] = fg.diff(5), True
    if ok("JPY=X"):
        out["USD/JPY 5d (carry)"] = np.log(S["JPY=X"]).diff(5), True
    return out


def miedo_cripto():
    """Indice real de miedo y codicia cripto (alternative.me), valor diario 0-100."""
    try:
        import requests
        j = requests.get("https://api.alternative.me/fng/?limit=0&format=json", timeout=30).json()["data"]
        s = pd.Series({pd.Timestamp(int(x["timestamp"]), unit="s", tz="UTC").floor("D"): float(x["value"])
                       for x in j}).sort_index()
        print(f"miedo y codicia cripto: {len(s)} días", flush=True)
        return s
    except Exception as e:  # noqa: BLE001
        print("miedo cripto error", e)
        return None


def txt(R):
    R = np.asarray(R, float)
    return f"{100 * (R > 0).mean():3.0f}% {R.mean():+.3f}R (n{len(R):3d})" if len(R) else "     sin casos     "


def main():
    M = {}
    for m in MERC:
        x = ec.cargar(m)
        if x is not None:
            M[m] = x
    ec.candidatos(M)
    mac = c2.macro_diario()
    for x in M.values():
        c2.extras(x, mac)
    D = c2.tabla_ops(M, list(M))
    D = D[[not (t.days_in_month - t.day <= 2) for t in D.t]].reset_index(drop=True)
    D["dir"] = [int(np.sign(M[m]["base"][M[m]["df"].index.get_loc(t)])) for m, t in zip(D.mercado, D.t)]
    tr = (D.tramo == 0).to_numpy()
    lin = lambda m_: (f"hasta 2025 {txt(D.R[tr & m_])} · 2026-1 {txt(D.R[(D.tramo == 1).to_numpy() & m_])} · "
                      f"2026-2 {txt(D.R[(D.tramo == 2).to_numpy() & m_])}")
    print(f"\nREFERENCIA todos los ⭐ COMBO: {lin(np.ones(len(D), bool))}")
    oro = (D.mercado == "Oro (XAU)").to_numpy()
    for nombre, (serie, cambio) in sensores().items():
        v = c2.al_dia(serie, pd.DatetimeIndex(D.t))
        print(f"\n{nombre}")
        med = np.nanmedian(v[tr])
        for etq, m_ in ((f"alto (> {med:.3g})", v > med), (f"bajo (≤ {med:.3g})", v <= med)):
            print(f"  {etq:22s} {lin(np.nan_to_num(m_).astype(bool))}")
        if cambio:   # riesgo-on a favor de comprar indices (en oro, al reves)
            signo = np.where(oro, -1, 1) * D.dir.to_numpy()
            af = np.sign(v) * signo
            print(f"  {'a favor de la operación':22s} {lin(af > 0)}")
            print(f"  {'en contra':22s} {lin(af < 0)}")


if __name__ == "__main__":
    main()
