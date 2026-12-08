# -*- coding: utf-8 -*-
"""
SENSORES 3: mercados que hablan entre si + calendario, contra el ⭐ COMBO, con datos reales. No envia nada.
Ademas mira si cada sensor SUMA por encima del 🚦 semaforo ya instalado (sensores_combo.py, calculado con su
mismo codigo y datos reales): solo vale lo que mejora a los COMBO que el semaforo ya deja pasar.
  Europa (DAX del dia) · Japon (Nikkei) · petroleo 5d · bono 10 anos 5d · dolar 1d · bonos largos TLT 5d
  semiconductores SOXX/SPY 5d (los que lideran) · consumo XLY/XLP 5d (apetito) · pequenas IWM/SPY 5d
  alta beta SPHB/SPLV 5d · plata/oro 5d · VIX 1d · dia de la Fed (FOMC) y vispera · dia del empleo (NFP) · dia semana
"""
import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_combo2 as c2
import estudio_sensores as es
import sensores_combo as sc

FOMC = """2019-01-30 2019-03-20 2019-05-01 2019-06-19 2019-07-31 2019-09-18 2019-10-30 2019-12-11 2020-01-29 2020-03-03
2020-03-15 2020-04-29 2020-06-10 2020-07-29 2020-09-16 2020-11-05 2020-12-16 2021-01-27 2021-03-17 2021-04-28 2021-06-16
2021-07-28 2021-09-22 2021-11-03 2021-12-15 2022-01-26 2022-03-16 2022-05-04 2022-06-15 2022-07-27 2022-09-21 2022-11-02
2022-12-14 2023-02-01 2023-03-22 2023-05-03 2023-06-14 2023-07-26 2023-09-20 2023-11-01 2023-12-13 2024-01-31 2024-03-20
2024-05-01 2024-06-12 2024-07-31 2024-09-18 2024-11-07 2024-12-18 2025-01-29 2025-03-19 2025-05-07 2025-06-18 2025-07-30
2025-09-17 2025-10-29 2025-12-10 2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28
2026-12-09""".split()
PARES = {  # nombre: (ticker, ticker_divisor o None, dias, riesgo_on)
    "DAX del día": ("^GDAXI", None, 1, True), "Nikkei 1d": ("^N225", None, 1, True),
    "petróleo 5d": ("CL=F", None, 5, True), "bono 10 años 5d (tipos)": ("^TNX", None, 5, False),
    "dólar 1d": ("DX-Y.NYB", None, 1, False), "bonos largos TLT 5d": ("TLT", None, 5, False),
    "semis SOXX/SPY 5d": ("SOXX", "SPY", 5, True), "consumo XLY/XLP 5d": ("XLY", "XLP", 5, True),
    "pequeñas IWM/SPY 5d": ("IWM", "SPY", 5, True), "alta beta SPHB/SPLV 5d": ("SPHB", "SPLV", 5, True),
    "plata/oro 5d": ("SI=F", "GC=F", 5, True), "VIX 1d": ("^VIX", None, 1, False),
}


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
    D = D[[not (t.days_in_month - t.day <= 2) for t in D.t]].reset_index(drop=True)
    D["dir"] = [int(np.sign(M[m]["base"][M[m]["df"].index.get_loc(t)])) for m, t in zip(D.mercado, D.t)]
    idx = pd.DatetimeIndex(D.t)
    T = [(D.tramo == k).to_numpy() for k in range(3)]

    # semaforo instalado, con su propio codigo, sobre datos reales
    S = {}
    for t in ("BTC-USD", "ETH-USD", "HYG", "IEF", "^VVIX"):
        S[t] = es.diario(t)
    S["FG"] = es.miedo_cripto()
    pts = np.array([np.nan if p is None else p for p in
                    (sc.semaforo(d, m, t, S)[0] for d, m, t in zip(D.dir, D.mercado, D.t))], float)
    verde = pts >= sc.MINIMO

    def lin(m_, base=None):
        b = np.ones(len(D), bool) if base is None else base
        return " · ".join(f"{n} {es.txt(D.R[T[k] & b & m_])}" for k, n in enumerate(("hasta 2025", "2026-1", "2026-2")))

    print(f"\nREFERENCIA todos:            {lin(np.ones(len(D), bool))}")
    print(f"🚦 semáforo instalado ≥3:     {lin(verde)}")
    print(f"🚦 semáforo <3 (no entra):    {lin(~verde)}")

    def informe(nombre, si, no):
        si, no = np.nan_to_num(si).astype(bool), np.nan_to_num(no).astype(bool)
        print(f"\n{nombre}")
        print(f"  sí        {lin(si)}\n  no        {lin(no)}")
        print(f"  sí + 🚦   {lin(si, verde)}\n  no + 🚦   {lin(no, verde)}")

    oro = (D.mercado == "Oro (XAU)").to_numpy()
    signo = np.where(oro, -1, 1) * D.dir.to_numpy()
    for nombre, (t, div, n, on) in PARES.items():
        try:
            a = es.diario(t)
            if a is None:
                print(f"\n{nombre}: sin datos")
                continue
            if div:
                b = es.diario(div)
                a = (a / b).dropna()
            s = np.log(a).diff(n) * (1 if on else -1)          # positivo = riesgo-on
            v = c2.al_dia(s, idx)
            af = np.sign(v) * signo
            informe(f"{nombre} a favor (riesgo-on si compras índices)", af > 0, af < 0)
        except Exception as e:  # noqa: BLE001
            print(f"\n{nombre}: error {e}")
    dia = idx.tz_convert("UTC").normalize().tz_localize(None)
    fomc = pd.DatetimeIndex(pd.to_datetime(FOMC))
    es_fomc = np.isin(dia, fomc)
    vispera = np.isin(dia, fomc - pd.Timedelta(days=1))
    informe("Día de la Fed (FOMC, vela tras el anuncio)", es_fomc, ~es_fomc)
    informe("Víspera de la Fed", vispera, ~vispera)
    nfp = (idx.dayofweek == 4) & (idx.day <= 7)
    informe("Viernes de empleo (NFP)", nfp, ~nfp)
    for k, n in enumerate(("lunes", "martes", "miércoles", "jueves", "viernes", "domingo")):
        dw = 6 if n == "domingo" else k
        informe(f"Día: {n}", idx.dayofweek == dw, idx.dayofweek != dw)


if __name__ == "__main__":
    main()
