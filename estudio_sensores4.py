# -*- coding: utf-8 -*-
"""
SENSORES 4: ¿mejora el 🚦 semaforo si sus sensores se ADAPTAN? Datos reales, sin mirar el futuro. No envia nada.
  A) instalado: cortes fijos (medianas hasta 2025) y 3 de 6 puntos
  B) cortes moviles: cada umbral = mediana de los ultimos 250 dias (se adapta a la volatilidad del momento)
  C) momentum con fuerza: Bitcoin/credito/miedo cripto cuentan solo si el cambio de 5 dias supera 0,25 desviaciones
  D) pesos que aprenden: cada sensor pesa segun cuanto ayudo en los ultimos 60 COMBO YA CERRADOS
  E) exigencia segun el regimen: con VIX por encima de su mediana de 1 año pide 4 puntos, si no 3
  F) noticias: dia de la Fed / viernes de empleo (NFP) / IPC (CPI, 2.a semana miercoles aprox.) fuera
Examen: hasta 2025 | 2026-1 | 2026-2 (los COMBO que ENTRAN con cada version).
"""
import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_combo2 as c2
import estudio_sensores as es
import estudio_sensores3 as s3
import sensores_combo as sc


def main():
    M = {}
    for m in es.MERC:
        x = ec.cargar(m)
        if x is not None:
            M[m] = x
    ec.candidatos(M)
    mac = c2.macro_diario()
    for x in M.values():
        c2.extras(x, mac)
    D = c2.tabla_ops(M, list(M))
    D = D[[not (t.days_in_month - t.day <= 2) for t in D.t]].sort_values("t").reset_index(drop=True)
    D["dir"] = [int(np.sign(M[m]["base"][M[m]["df"].index.get_loc(t)])) for m, t in zip(D.mercado, D.t)]
    idx = pd.DatetimeIndex(D.t)
    T = [(D.tramo == k).to_numpy() for k in range(3)]
    R = D.R.to_numpy(float)
    lado = np.where(D.mercado.str.contains("Oro|Plata").to_numpy(), -1, 1) * D.dir.to_numpy()

    S = {t: es.diario(t) for t in ("BTC-USD", "ETH-USD", "HYG", "IEF", "^VVIX", "^VIX")}
    S["FG"] = es.miedo_cripto()
    lb = np.log(S["BTC-USD"])
    serie = {
        "btc5": lb.diff(5), "fg5": S["FG"].diff(5), "cr5": np.log(S["HYG"] / S["IEF"]).dropna().diff(5),
        "vvix": S["^VVIX"], "btcvol": lb.diff().rolling(10).std(),
        "ethbtc": np.log(S["ETH-USD"] / S["BTC-USD"]).dropna().diff(5), "vix": S["^VIX"],
    }
    V = {k: c2.al_dia(s, idx) for k, s in serie.items()}
    med250 = {k: c2.al_dia(s.rolling(250, min_periods=120).median(), idx) for k, s in serie.items()}
    sd250 = {k: c2.al_dia(s.rolling(250, min_periods=120).std(), idx) for k, s in serie.items()}

    # A) instalado (su propio codigo)
    ptsA = np.array([np.nan if p is None else p for p in
                     (sc.semaforo(d, m, t, {**S}) [0] for d, m, t in zip(D.dir, D.mercado, D.t))], float)

    def marcas(movil=False, fuerza=0.0):
        o = {}
        for k in ("btc5", "fg5", "cr5"):
            v = V[k]
            u = fuerza * sd250[k] if fuerza else 0
            o[k] = np.sign(v) * lado > 0 if not fuerza else (v * lado > u)
        o["vvix"] = V["vvix"] <= (med250["vvix"] if movil else sc.VVIX_MAX)
        o["btcvol"] = V["btcvol"] <= (med250["btcvol"] if movil else sc.BTC_VOL_MAX)
        o["ethbtc"] = V["ethbtc"] > (med250["ethbtc"] if movil else sc.ETHBTC_MIN)
        return {k: np.nan_to_num(v).astype(bool) for k, v in o.items()}

    mB = marcas(movil=True)
    mC = marcas(movil=True, fuerza=0.25)
    ptsB = sum(v.astype(int) for v in mB.values())
    ptsC = sum(v.astype(int) for v in mC.values())

    # D) pesos que aprenden con los COMBO ya cerrados (16 h despues de la entrada)
    mA = marcas()
    nombres = list(mA)
    fin = idx + pd.Timedelta(hours=32)
    scoreD = np.full(len(D), np.nan)
    for i in range(len(D)):
        prev = np.nonzero(fin[:i] < idx[i])[0][-60:]
        if len(prev) < 30:
            continue
        w = []
        for k in nombres:
            s_, r_ = mA[k][prev], R[prev]
            w.append(max(0.0, (r_[s_].mean() if s_.any() else 0) - (r_[~s_].mean() if (~s_).any() else 0)))
        w = np.array(w)
        scoreD[i] = (w * np.array([mA[k][i] for k in nombres])).sum() / w.sum() if w.sum() > 0 else 0.5

    # E) regimen
    vix_alto = np.nan_to_num(V["vix"] > med250["vix"]).astype(bool)
    entraE = np.where(vix_alto, ptsA >= 4, ptsA >= 3)

    # F) noticias
    dia = idx.tz_convert("UTC").normalize().tz_localize(None)
    fomc = pd.DatetimeIndex(pd.to_datetime(s3.FOMC))
    nfp = (idx.dayofweek == 4) & (idx.day <= 7)
    cpi = (idx.dayofweek == 2) & (idx.day >= 10) & (idx.day <= 16)
    noticia = np.isin(dia, fomc) | np.isin(dia, fomc - pd.Timedelta(days=1)) | nfp | cpi

    def lin(m_):
        m_ = np.nan_to_num(m_).astype(bool)
        return " · ".join(f"{n} {es.txt(R[T[k] & m_])}" for k, n in enumerate(("hasta 2025", "2026-1", "2026-2")))

    todos = np.ones(len(D), bool)
    print(f"\nTODOS los COMBO (sin semáforo): {lin(todos)}")
    print(f"A instalado ≥3        ENTRA  {lin(ptsA >= 3)}\n                      fuera  {lin(ptsA < 3)}")
    for k in (3, 4):
        print(f"B cortes móviles ≥{k}   ENTRA  {lin(ptsB >= k)}\n                      fuera  {lin(ptsB < k)}")
        print(f"C móvil + fuerza ≥{k}   ENTRA  {lin(ptsC >= k)}\n                      fuera  {lin(ptsC < k)}")
    for c in (0.4, 0.5, 0.6):
        print(f"D pesos que aprenden ≥{c}  ENTRA  {lin(scoreD >= c)}\n                      fuera  {lin(scoreD < c)}")
    print(f"E régimen VIX (4 si VIX alto) ENTRA  {lin(entraE)}\n                      fuera  {lin(~entraE)}")
    print(f"F A + sin noticias    ENTRA  {lin((ptsA >= 3) & ~noticia)}\n   días de noticia (A≥3) {lin((ptsA >= 3) & noticia)}")
    print(f"\nVIX alto (todos)      {lin(vix_alto)}\nVIX bajo (todos)      {lin(~vix_alto)}")
    print("\nCada sensor por separado, instalado vs móvil (ENTRA cuando el sensor está a favor):")
    for k in nombres:
        print(f"  {k:7s} fijo  {lin(mA[k])}\n          móvil {lin(mB[k])}")


if __name__ == "__main__":
    main()
