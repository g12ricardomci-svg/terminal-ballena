# -*- coding: utf-8 -*-
"""
SENSORES 8 — PARA OPERAR EN 15 MINUTOS. Avisos de 15m de la 🧭 brujula (mismo codigo que el estudio de la brujula)
con ~2 anos de velas REALES de 15m de Binance (Bitcoin, Ethereum y Oro via PAXG): asi si hay 3 tramos.
(Yahoo solo da 60 dias de 15m para indices y forex: ahi no se puede hacer el examen de 3 tramos.)
Sensores en la misma vela del aviso (sin mirar el futuro): 🚦 semaforo y 🚦🚦 adaptado · sesion (Asia/Londres/NY/
noche) · volumen relativo · ATR del momento · impulso 1 h · VWAP del dia · posicion en el rango del dia ·
tendencia de 1H · Bitcoin 1 h (para ETH y oro) · fin de semana. Resultado: el de la brujula (meta 1 = +1 ATR antes
que el SL). Tramos: hasta 2025 | 2026-1 | 2026-2. No envia nada.
"""
import numpy as np
import pandas as pd

import ballena_analista as ba
import ballena_dorada as bd
import combo_estrella as ce
import estudio_brujula as eb
import estudio_sensores as es
import sensores_combo as sc

MERC = {"Bitcoin": ("BTC/USDT", "BTC-USD", "cripto"), "Ethereum": ("ETH/USDT", "ETH-USD", "cripto"),
        "Oro (XAU)": ("PAXG/USDT", "GC=F", "oro")}
DESDE = pd.Timestamp("2024-11-01", tz="UTC")


def main():
    S = {t: es.diario(t) for t in ("BTC-USD", "ETH-USD", "HYG", "IEF", "^VVIX")}
    S["FG"] = es.miedo_cripto()
    btc15 = None
    filas = []
    for nombre, (sym, yf_t, fam) in MERC.items():
        df = bd.velas_ccxt(sym, "15m", desde=DESDE)
        if df is None or len(df) < 5000:
            print(f"{nombre}: sin datos 15m")
            continue
        df = df.iloc[:-1]
        if nombre == "Bitcoin":
            btc15 = df["close"]
        clave = ba.registrar(nombre)
        sp = float(bd.MERCADOS.get(clave, {}).get("spread", 0.0) or 0.0)
        d1 = ce.diario(yf_t)
        print(f"=== {nombre}: {len(df)} velas 15m {df.index[0]:%Y-%m-%d} → {df.index[-1]:%Y-%m-%d} · spread {sp}", flush=True)
        av = eb.avisos(df, "15m", fam, d1, sp)
        o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        v = df["volume"].to_numpy(float)
        a = bd.atr(df).to_numpy()
        rank = pd.Series(a, df.index).rolling(96 * 30, min_periods=500).rank(pct=True).to_numpy()
        e1h = df["close"].resample("1h").last().ewm(span=50).mean()
        dia = df.index.floor("D")
        slot = df.index.hour * 4 + df.index.minute // 15
        for x in av:
            i = df.index.get_loc(x["t"])
            d = x["dir"]
            f = {"t": x["t"], "m": nombre, "r": x["r"], "m1": x["m1"], "dir": d}
            hr = x["t"].hour
            f["sesion"] = "Asia 0-7" if hr < 7 else "Londres 7-13" if hr < 13 else "NY 13-20" if hr < 20 else "noche 20-24"
            f["finde"] = x["t"].dayofweek >= 5
            misma = np.nonzero(slot[max(0, i - 96 * 21):i] == slot[i])[0]
            base = v[max(0, i - 96 * 21):i][misma]
            f["rvol"] = v[i] / np.median(base) if len(base) >= 10 and np.median(base) > 0 else np.nan
            f["atr_pct"] = rank[i]
            f["mom1h"] = d * (c[i] - c[i - 4]) / a[i]
            hoy = np.nonzero(dia[max(0, i - 100):i + 1] == dia[i])[0] + max(0, i - 100)
            vw = (c[hoy] * v[hoy]).sum() / v[hoy].sum() if v[hoy].sum() > 0 else np.nan
            f["vwap"] = d * (c[i] - vw) / a[i]
            rg = h[hoy].max() - l[hoy].min()
            p = (c[i] - l[hoy].min()) / rg if rg > 0 else np.nan
            f["pos_dia"] = p if d > 0 else 1 - p
            k = e1h.index.searchsorted(x["t"], side="right") - 2           # EMA de la ultima vela de 1H YA cerrada
            f["tend1h"] = d * np.sign(c[i] - e1h.iloc[k]) if k >= 0 else np.nan
            p1, _n, _t = sc.semaforo(d, nombre, x["t"], S)
            p2, _t2 = sc.adaptado(d, nombre, x["t"], S)
            f["semaforo"], f["adaptado"] = p1, p2
            filas.append(f)
    D = pd.DataFrame(filas)
    if btc15 is not None:
        r1 = np.log(btc15).diff(4)
        k = r1.index.searchsorted(D.t, side="right") - 1
        lado = np.where(D.m.str.contains("Oro"), -1, 1) * D.dir
        D["btc1h"] = np.where(D.m == "Bitcoin", np.nan, np.sign(r1.to_numpy()[k]) * lado)
    D["tramo"] = [eb.tramo(t) for t in D.t]
    R, T = D.r.to_numpy(float), [(D.tramo == k).to_numpy() for k in range(3)]

    def lin(m_):
        m_ = np.nan_to_num(np.asarray(m_, float)).astype(bool)
        return " · ".join(f"{n} {100 * D.m1[T[k] & m_].mean():3.0f}% meta1 {R[T[k] & m_].mean():+.2f}R (n{(T[k] & m_).sum()})"
                          if (T[k] & m_).sum() else f"{n} —" for k, n in enumerate(eb.TRAMOS))

    med = lambda m_: [R[T[k] & m_].mean() if (T[k] & m_).sum() >= 20 else np.nan for k in range(3)]
    print(f"\nTODOS los avisos 15m: {lin(np.ones(len(D)))}")
    for m in MERC:
        print(f"  {m:10s} {lin(D.m == m)}")
    pruebas = {
        "🚦 semáforo ≥3": D.semaforo >= 3, "🚦🚦 adaptado ≥4": D.adaptado >= 4, "fin de semana": D.finde,
        "tendencia 1H a favor": D.tend1h > 0, "Bitcoin 1h a favor (ETH/oro)": D.btc1h > 0,
    }
    for s in ("Asia 0-7", "Londres 7-13", "NY 13-20", "noche 20-24"):
        pruebas[f"sesión {s}"] = D.sesion == s
    for n in ("rvol", "atr_pct", "mom1h", "vwap", "pos_dia"):
        corte = np.nanmedian(D[n][T[0]])
        pruebas[f"{n} alto (> {corte:.2f})"] = D[n] > corte
    buenos = []
    for n, si in pruebas.items():
        si = np.nan_to_num(si.to_numpy(float)).astype(bool)
        valido = D.btc1h.notna().to_numpy() if "Bitcoin 1h" in n else np.ones(len(D), bool)
        no = ~si & valido
        for etq, a_, b_ in ((n, si, no), (n + " → al revés", no, si)):
            if all(p > q for p, q in zip(med(a_), med(b_))):
                buenos.append(f"{etq}: {lin(a_)}")
        print(f"\n{n}\n  sí  {lin(si)}\n  no  {lin(no)}")
    print("\n================ RESUMEN 15m: mejoran en los 3 tramos ================")
    print("\n".join(buenos) if buenos else "ninguno")
    print(f"(probados {2 * len(pruebas)} lados; por azar se esperaría ~{2 * len(pruebas) / 8:.0f} de ellos con 3 de 3 a favor)")


if __name__ == "__main__":
    main()
