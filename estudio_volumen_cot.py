# -*- coding: utf-8 -*-
"""
VOLUMEN y CONTRATOS (COT de la CFTC) contra el ⭐ COMBO, con datos reales. No envia nada.
VOLUMEN (futuros reales NQ/ES/YM/GC/RTY, 1H, solo velas ya cerradas):
  volumen relativo de la vela (vs la misma hora de los 20 dias anteriores) · volumen de las ultimas 24 h vs su media
  presion compradora 24 h (volumen de velas verdes - rojas) a favor/en contra · OBV 24 h a favor/en contra
CONTRATOS (informe COT oficial de la CFTC, legacy futures-only; disponible desde el sabado siguiente al martes):
  especuladores netos / interes abierto (nivel y su cambio semanal a favor/en contra)
  indice COT de 3 anos de especuladores y de comerciales (0-100) · interes abierto 4 semanas
Para cada uno: alto vs bajo (mediana hasta 2025) y, si tiene lado, a favor vs en contra. Examen 2025 | 2026-1 | 2026-2.
"""
import numpy as np
import pandas as pd
import requests

import estudio_combo as ec
import estudio_combo2 as c2
import estudio_sensores as es

COT = {"NASDAQ 100 (NAS100)": "209742", "S&P 500 (US500)": "13874A", "Dow Jones (US30)": "12460P",
       "Oro (XAU)": "088691", "Russell 2000 (US2000)": "239742"}
URL = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"


def cot(codigo):
    r = requests.get(URL, params={"$where": f"cftc_contract_market_code='{codigo}'", "$limit": 5000,
                                  "$order": "report_date_as_yyyy_mm_dd"}, timeout=60)
    j = r.json()
    if not j:
        return None
    df = pd.DataFrame(j)
    t = pd.to_datetime(df["report_date_as_yyyy_mm_dd"]).dt.tz_localize("UTC") + pd.Timedelta(days=4)  # sabado
    f = lambda k: pd.to_numeric(df[k], errors="coerce").to_numpy()
    out = pd.DataFrame({"spec": f("noncomm_positions_long_all") - f("noncomm_positions_short_all"),
                        "com": f("comm_positions_long_all") - f("comm_positions_short_all"),
                        "oi": f("open_interest_all")}, index=t)
    out = out[~out.index.duplicated(keep="last")].sort_index()
    out["spec_oi"] = out.spec / out.oi
    out["spec_1s"] = out.spec_oi.diff()
    rng = lambda s: (s - s.rolling(156, min_periods=52).min()) / (
        s.rolling(156, min_periods=52).max() - s.rolling(156, min_periods=52).min()) * 100
    out["idx_spec"] = rng(out.spec)
    out["idx_com"] = rng(out.com)
    out["oi_4s"] = np.log(out.oi).diff(4)
    return out


def diaria(s):
    d = pd.date_range(s.index.min().floor("D"), pd.Timestamp.now(tz="UTC").floor("D"), freq="1D")
    return s.reindex(s.index.union(d)).ffill().reindex(d)


def volumen(x):
    df = x["df"]
    v = df["volume"].astype(float).replace(0, np.nan)
    o, c = df["open"].to_numpy(float), df["close"].to_numpy(float)
    hora = df.index.hour
    mismo = pd.Series(v.to_numpy(), index=df.index).groupby(hora).transform(
        lambda s: s.shift(1).rolling(20, min_periods=8).median())
    s24 = v.rolling(24, min_periods=12).sum()
    sg = np.sign(c - o)
    pres = (pd.Series(sg * v.to_numpy(), index=df.index).rolling(24, min_periods=12).sum() / s24)
    obv = pd.Series(np.nancumsum(sg * np.nan_to_num(v.to_numpy())), index=df.index)
    return {"vol_rel": (v / mismo).to_numpy(),
            "vol_24h": (s24 / s24.shift(24).rolling(20 * 24, min_periods=24 * 5).mean()).to_numpy(),
            "presion": pres.to_numpy(),
            "obv": ((obv - obv.shift(24)) / s24).to_numpy()}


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
    pos = [M[m]["df"].index.get_loc(t) for m, t in zip(D.mercado, D.t)]
    D["dir"] = [int(np.sign(M[m]["base"][i])) for m, i in zip(D.mercado, pos)]
    tr = (D.tramo == 0).to_numpy()
    lin = lambda m_: (f"hasta 2025 {es.txt(D.R[tr & m_])} · 2026-1 {es.txt(D.R[(D.tramo == 1).to_numpy() & m_])} · "
                      f"2026-2 {es.txt(D.R[(D.tramo == 2).to_numpy() & m_])}")
    print(f"\nREFERENCIA todos los ⭐ COMBO: {lin(np.ones(len(D), bool))}")
    dr = D.dir.to_numpy()

    def informe(nombre, v, lado):
        v = np.asarray(v, float)
        print(f"\n{nombre}  (con dato: {np.isfinite(v).mean():.0%})")
        med = np.nanmedian(v[tr])
        if not np.isfinite(med):
            print("  sin datos")
            return
        print(f"  {'alto (> %.3g)' % med:24s} {lin(np.nan_to_num(v > med).astype(bool))}")
        print(f"  {'bajo (≤ %.3g)' % med:24s} {lin(np.nan_to_num(v <= med).astype(bool))}")
        for q in (0.2, 0.8):
            k = np.nanquantile(v[tr], q)
            m_ = (v <= k) if q < 0.5 else (v > k)
            print(f"  {('quinto bajo' if q < 0.5 else 'quinto alto') + ' (%.3g)' % k:24s} {lin(np.nan_to_num(m_).astype(bool))}")
        if lado:
            af = np.sign(v) * dr
            print(f"  {'a favor de la operación':24s} {lin(af > 0)}")
            print(f"  {'en contra':24s} {lin(af < 0)}")

    # VOLUMEN
    V = {m: volumen(M[m]) for m in M}
    for k, n, lado in (("vol_rel", "VOLUMEN relativo de la vela (misma hora)", False),
                       ("vol_24h", "VOLUMEN 24 h vs media de 20 días", False),
                       ("presion", "PRESIÓN compradora 24 h (volumen verde - rojo)", True),
                       ("obv", "OBV 24 h", True)):
        informe(n, [V[m][k][i] for m, i in zip(D.mercado, pos)], lado)
    # CONTRATOS
    C = {}
    for m, cod in COT.items():
        try:
            C[m] = cot(cod)
            print(f"COT {m}: {0 if C[m] is None else len(C[m])} semanas", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"COT {m} error {e}", flush=True)
            C[m] = None
    idx = pd.DatetimeIndex(D.t)
    for k, n, lado in (("spec_oi", "COT especuladores netos / interés abierto", True),
                       ("spec_1s", "COT cambio semanal de especuladores", True),
                       ("idx_spec", "COT índice 3 años especuladores (0-100)", False),
                       ("idx_com", "COT índice 3 años comerciales (0-100)", False),
                       ("oi_4s", "COT interés abierto 4 semanas", False)):
        v = np.full(len(D), np.nan)
        for m in set(D.mercado):
            if C.get(m) is None:
                continue
            sel = (D.mercado == m).to_numpy()
            v[sel] = c2.al_dia(diaria(C[m][k]), idx[sel])
        informe(n, v, lado)
        if k in ("idx_spec", "idx_com"):     # extremos con lado: alto = muy comprados
            ext = np.where(v >= 80, 1, np.where(v <= 20, -1, 0)) * dr
            print(f"  {'extremo a favor':24s} {lin(ext > 0)}")
            print(f"  {'extremo en contra':24s} {lin(ext < 0)}")
            print(f"  {'sin extremo':24s} {lin(np.nan_to_num(ext) == 0)}")


if __name__ == "__main__":
    main()
