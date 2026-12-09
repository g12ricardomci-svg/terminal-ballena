# -*- coding: utf-8 -*-
"""
SENSORES 6 — MUNDIALES, contra el ⭐ COMBO con precios reales (dia ANTERIOR, sin mirar el futuro). No envia nada.
Cada sensor: 'a favor' = riesgo-on si el COMBO compra indices (al reves en oro / ventas), en 1 y 5 dias.
Solo sirve si: (1) a favor gana mas que en contra en los 3 tramos y (2) SUMA sobre el 🚦 semaforo instalado
(los COMBO que el semaforo deja pasar ganan mas con el sensor a favor, en los 3 tramos).
"""
import numpy as np
import pandas as pd

import estudio_combo as ec
import estudio_combo2 as c2
import estudio_sensores as es
import sensores_combo as sc

PARES = {  # nombre: (ticker, divisor o None, riesgo_on)
    # Asia y Europa
    "Hang Seng (Hong Kong)": ("^HSI", None, True), "Shanghai (China)": ("000001.SS", None, True),
    "KOSPI (Corea)": ("^KS11", None, True), "Taiwán": ("^TWII", None, True), "India Nifty": ("^NSEI", None, True),
    "Australia ASX": ("^AXJO", None, True), "Euro Stoxx 50": ("^STOXX50E", None, True), "FTSE 100": ("^FTSE", None, True),
    "CAC 40": ("^FCHI", None, True), "Brasil Bovespa": ("^BVSP", None, True), "México IPC": ("^MXX", None, True),
    # emergentes y China
    "emergentes EEM/SPY": ("EEM", "SPY", True), "China FXI/SPY": ("FXI", "SPY", True), "bonos emergentes EMB/IEF": ("EMB", "IEF", True),
    # divisas de riesgo
    "AUD/JPY (barómetro de riesgo)": ("AUDJPY=X", None, True), "yuan USD/CNY": ("CNY=X", None, False),
    "franco suizo USD/CHF": ("CHF=X", None, True), "EUR/USD": ("EURUSD=X", None, True), "peso mexicano USD/MXN": ("MXN=X", None, False),
    # tipos, inflacion, bancos y ciclo
    "curva 10a-3m (^TNX/^IRX)": ("^TNX", "^IRX", True), "inflación esperada TIP/IEF": ("TIP", "IEF", True),
    "bancos regionales KRE/SPY": ("KRE", "SPY", True), "financieras XLF/SPY": ("XLF", "SPY", True),
    "transportes IYT/SPY (Dow)": ("IYT", "SPY", True), "materias primas DBC": ("DBC", None, True),
    "cobre": ("HG=F", None, True), "gas natural": ("NG=F", None, True), "uranio URA": ("URA", None, True),
    "defensivas XLU/SPY": ("XLU", "SPY", False), "oro GLD/SPY": ("GLD", "SPY", False),
    "volatilidad Europa VSTOXX": ("^V2TX", None, False), "Nasdaq/Dow (crecimiento vs valor)": ("^NDX", "^DJI", True),
}


def main():
    M = {m: x for m in es.MERC if (x := ec.cargar(m)) is not None}
    ec.candidatos(M)
    mac = c2.macro_diario()
    for x in M.values():
        c2.extras(x, mac)
    D = c2.tabla_ops(M, list(M))
    D = D[[not (t.days_in_month - t.day <= 2) for t in D.t]].reset_index(drop=True)
    D["dir"] = [int(np.sign(M[m]["base"][M[m]["df"].index.get_loc(t)])) for m, t in zip(D.mercado, D.t)]
    idx = pd.DatetimeIndex(D.t)
    R = D.R.to_numpy(float)
    T = [(D.tramo == k).to_numpy() for k in range(3)]
    S = {t: es.diario(t) for t in ("BTC-USD", "ETH-USD", "HYG", "IEF", "^VVIX")}
    S["FG"] = es.miedo_cripto()
    verde = np.array([(p or 0) >= sc.MINIMO for p in (sc.semaforo(d, m, t, S)[0] for d, m, t in zip(D.dir, D.mercado, D.t))])
    signo = np.where(D.mercado.str.contains("Oro|Plata").to_numpy(), -1, 1) * D.dir.to_numpy()
    med = lambda m_: [R[T[k] & m_].mean() if (T[k] & m_).sum() >= 15 else np.nan for k in range(3)]
    lin = lambda m_: " · ".join(f"{n} {es.txt(R[T[k] & m_])}" for k, n in enumerate(("hasta 2025", "2026-1", "2026-2")))
    print(f"\n🚦 semáforo instalado ≥3: {lin(verde)}")
    buenos = []
    for nombre, (t, div, on) in PARES.items():
        try:
            a = es.diario(t)
            if a is None:
                print(f"\n{nombre}: sin datos")
                continue
            if div:
                b = es.diario(div)
                a = (a / b).dropna()
            for n in (1, 5):
                v = c2.al_dia(np.log(a).diff(n) * (1 if on else -1), idx)
                af = np.nan_to_num(np.sign(v) * signo > 0).astype(bool)
                ec_ = np.nan_to_num(np.sign(v) * signo < 0).astype(bool)
                f1, c1 = med(af), med(ec_)
                f2, c2_ = med(af & verde), med(ec_ & verde)
                ok1 = all(x > y for x, y in zip(f1, c1))
                ok2 = all(x > y for x, y in zip(f2, c2_))
                marca = "✅✅ PASA y SUMA" if ok1 and ok2 else ("✅ pasa solo" if ok1 else "")
                print(f"\n{nombre} {n}d {marca}\n  a favor   {lin(af)}\n  en contra {lin(ec_)}\n"
                      f"  a favor + 🚦  {lin(af & verde)}\n  contra + 🚦   {lin(ec_ & verde)}")
                if ok1 and ok2:
                    buenos.append(f"{nombre} {n}d")
        except Exception as e:  # noqa: BLE001
            print(f"\n{nombre}: error {e}")
    print("\n================ RESUMEN: pasan los 3 tramos Y suman al semáforo ================")
    print("\n".join(buenos) if buenos else "ninguno")
    print(f"(probados {2 * len(PARES)}; por azar se esperaría que ~{2 * len(PARES) // 64} pasen las 6 comparaciones)")


if __name__ == "__main__":
    main()
