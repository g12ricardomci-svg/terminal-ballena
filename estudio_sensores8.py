# -*- coding: utf-8 -*-
"""
SENSORES 8 — PARA OPERAR EN 15 MINUTOS, en TODOS los mercados de la 🧭 brujula. Avisos de 15m de la brujula (mismo
codigo que estudio_brujula) y su resultado (meta 1 = +1 ATR antes que el SL). Sin mirar el futuro.
  - Bitcoin, Ethereum y Oro (PAXG): ~2 anos de 15m REALES de Binance -> examen de 3 tramos (2025 | 2026-1 | 2026-2)
  - resto de mercados (indices y forex): Yahoo solo da ~59 dias de 15m -> confirmacion reciente (sin tramos)
Sensores en la vela del aviso: 🚦 semaforo y 🚦🚦 adaptado · sesion · fin de semana · volumen relativo · ATR del momento ·
impulso 1 h · VWAP del dia · posicion en el rango del dia · tendencia de 1H · Bitcoin 1 h. No envia nada.
"""
import numpy as np
import pandas as pd

import ballena_analista as ba
import ballena_dorada as bd
import combo_estrella as ce
import estudio_brujula as eb
import estudio_sensores as es
import sensores_combo as sc

CRIPTO = {"Bitcoin": ("BTC/USDT", "BTC-USD", "cripto"), "Ethereum": ("ETH/USDT", "ETH-USD", "cripto"),
          "Oro (XAU)": ("PAXG/USDT", "GC=F", "oro")}
DESDE = pd.Timestamp("2024-11-01", tz="UTC")
NOM = ["hasta 2025", "2026-1", "2026-2", "resto mercados 59d"]


def filas_de(nombre, df, fam, d1, sp, S, reciente):
    out = []
    av = eb.avisos(df, "15m", fam, d1, sp)
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    v = df["volume"].to_numpy(float)
    a = bd.atr(df).to_numpy()
    rank = pd.Series(a, df.index).rolling(96 * 30, min_periods=300).rank(pct=True).to_numpy()
    e1h = df["close"].resample("1h").last().dropna().ewm(span=50).mean()
    dia = df.index.floor("D")
    slot = df.index.hour * 4 + df.index.minute // 15
    for x in av:
        i = df.index.get_loc(x["t"])
        d = x["dir"]
        f = {"t": x["t"], "m": nombre, "r": x["r"], "m1": x["m1"], "dir": d, "reciente": reciente}
        hr = x["t"].hour
        f["sesion"] = "Asia 0-7" if hr < 7 else "Londres 7-13" if hr < 13 else "NY 13-20" if hr < 20 else "noche 20-24"
        f["finde"] = x["t"].dayofweek >= 5
        i0 = max(0, i - 96 * 21)
        base = v[i0:i][slot[i0:i] == slot[i]]
        f["rvol"] = v[i] / np.median(base) if len(base) >= 10 and np.median(base) > 0 else np.nan
        f["atr_pct"] = rank[i]
        f["mom1h"] = d * (c[i] - c[i - 4]) / a[i]
        j0 = max(0, i - 100)
        hoy = np.nonzero(dia[j0:i + 1] == dia[i])[0] + j0
        f["vwap"] = d * (c[i] - (c[hoy] * v[hoy]).sum() / v[hoy].sum()) / a[i] if v[hoy].sum() > 0 else np.nan
        rg = h[hoy].max() - l[hoy].min()
        p = (c[i] - l[hoy].min()) / rg if rg > 0 else np.nan
        f["pos_dia"] = p if d > 0 else 1 - p
        k = e1h.index.searchsorted(x["t"], side="right") - 2            # ultima vela de 1H ya cerrada
        f["tend1h"] = d * np.sign(c[i] - e1h.iloc[k]) if k >= 0 else np.nan
        f["semaforo"] = sc.semaforo(d, nombre, x["t"], S)[0]
        f["adaptado"] = sc.adaptado(d, nombre, x["t"], S)[0]
        out.append(f)
    return out


def main():
    S = {t: es.diario(t) for t in ("BTC-USD", "ETH-USD", "HYG", "IEF", "^VVIX")}
    S["FG"] = es.miedo_cripto()
    filas, btc15 = [], None
    for nombre, (sym, yf_t, fam) in CRIPTO.items():
        df = bd.velas_ccxt(sym, "15m", desde=DESDE)
        if df is None or len(df) < 5000:
            print(f"{nombre}: sin datos 15m de exchange")
            continue
        df = df.iloc[:-1]
        if nombre == "Bitcoin":
            btc15 = df["close"]
        sp = float(bd.MERCADOS.get(ba.registrar(nombre), {}).get("spread", 0.0) or 0.0)
        fs = filas_de(nombre, df, fam, ce.diario(yf_t), sp, S, False)
        print(f"=== {nombre}: {len(df)} velas 15m {df.index[0]:%Y-%m-%d} → {df.index[-1]:%Y-%m-%d} · {len(fs)} avisos", flush=True)
        filas += fs
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    for nombre in ba.BRUJULA_MERCADOS:
        if nombre in CRIPTO:
            continue
        _ref, yf_t, _ex, fam = merc[nombre]
        df = bd.velas_yf(yf_t, "15m", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=59))
        if df is None or len(df) < 800:
            print(f"{nombre}: sin datos 15m")
            continue
        df = df.iloc[:-1]
        sp = float(bd.MERCADOS.get(ba.registrar(nombre), {}).get("spread", 0.0) or 0.0)
        fs = filas_de(nombre, df, fam, ce.diario(yf_t), sp, S, True)
        print(f"=== {nombre} (Yahoo 59d): {len(df)} velas · {len(fs)} avisos", flush=True)
        filas += fs
    D = pd.DataFrame(filas)
    if btc15 is not None:
        r1 = np.log(btc15).diff(4)
        k = r1.index.searchsorted(pd.DatetimeIndex(D.t), side="right") - 1
        val = np.where(k >= 0, r1.to_numpy()[np.clip(k, 0, None)], np.nan)
        lado = np.where(D.m.str.contains("Oro|Plata").to_numpy(), -1, 1) * D.dir.to_numpy()
        D["btc1h"] = np.where(D.m == "Bitcoin", np.nan, np.sign(val) * lado)
    else:
        D["btc1h"] = np.nan
    D["tramo"] = np.where(D.reciente, 3, [eb.tramo(t) for t in D.t])
    R = D.r.to_numpy(float)
    T = [(D.tramo == k).to_numpy() for k in range(4)]

    def lin(m_):
        m_ = np.nan_to_num(np.asarray(m_, float)).astype(bool)
        return " · ".join(f"{n} {100 * D.m1[T[k] & m_].mean():3.0f}% meta1 {R[T[k] & m_].mean():+.2f}R (n{(T[k] & m_).sum()})"
                          if (T[k] & m_).sum() else f"{n} —" for k, n in enumerate(NOM))

    med = lambda m_, ks=range(4): [R[T[k] & m_].mean() if (T[k] & m_).sum() >= 20 else np.nan for k in ks]
    print(f"\nTODOS los avisos 15m: {lin(np.ones(len(D)))}")
    for m in D.m.unique():
        print(f"  {m:18s} {lin(D.m == m)}")
    pruebas = {"🚦 semáforo ≥3": D.semaforo >= 3, "🚦🚦 adaptado ≥4": D.adaptado >= 4, "fin de semana": D.finde,
               "tendencia 1H a favor": D.tend1h > 0, "Bitcoin 1h a favor": D.btc1h > 0}
    for s_ in ("Asia 0-7", "Londres 7-13", "NY 13-20", "noche 20-24"):
        pruebas[f"sesión {s_}"] = D.sesion == s_
    for n in ("rvol", "atr_pct", "mom1h", "vwap", "pos_dia"):
        corte = np.nanmedian(D[n][T[0]])
        pruebas[f"{n} alto (> {corte:.2f})"] = D[n] > corte
    buenos = []
    for n, si in pruebas.items():
        si = np.nan_to_num(si.to_numpy(float)).astype(bool)
        valido = D.btc1h.notna().to_numpy() if "Bitcoin 1h" in n else np.ones(len(D), bool)
        no = ~si & valido
        for etq, a_, b_ in ((n, si, no), (n + " → al revés", no, si)):
            ma, mb = med(a_), med(b_)
            if all(p > q for p, q in zip(ma[:3], mb[:3])):
                conf = "✅ se confirma en el resto de mercados" if ma[3] > mb[3] else "❌ NO se confirma en el resto"
                buenos.append(f"{etq} · {conf}\n    sí {lin(a_)}\n    no {lin(b_)}")
        print(f"\n{n}\n  sí  {lin(si)}\n  no  {lin(no)}")
    print("\n================ RESUMEN 15m: mejoran en los 3 tramos (cripto+oro) ================")
    print("\n".join(buenos) if buenos else "ninguno")
    print(f"(probados {2 * len(pruebas)} lados; por azar se esperaría ~{len(pruebas) / 4:.0f} con 3 de 3)")


if __name__ == "__main__":
    main()
