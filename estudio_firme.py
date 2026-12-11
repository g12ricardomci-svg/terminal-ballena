# -*- coding: utf-8 -*-
"""🛡️ ¿El filtro de PATRÓN FIRME está bien hecho? Toma TODOS los avisos que el bot mandaría sin filtro (últimos 20 días,
mismos mercados, mismo código) y, para cada versión del filtro, mide:
  · cuántos deja pasar · % de aciertos de los que deja pasar y de los que BOTA (¿bota ganadoras?)
  · si otro gráfico real ve el mismo patrón (mismo nombre / misma dirección) → ¿evita la confusión?
Versiones: la actual (ruido independiente ±0.1 ATR, mismo nombre, 12/12) y otras más realistas. No envía nada."""
import os

import ccxt
import numpy as np
import pandas as pd

import ballena_analista as ba
import ballena_torneo as bt
import fuente_spot as fs
import velas_japonesas as vj
from revisar_avisos_velas import seguir
from revisar_patrones_hoy import bajar, tend_1h, TODOS

DIAS = int(os.environ.get("DIAS", "20"))
hl = ccxt.hyperliquid({"enableRateLimit": True})
COLS = ["open", "high", "low", "close"]


def cx(ex, sym, tf, dias):
    out, since = [], int((pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=dias)).timestamp() * 1000)
    while True:
        raw = ex.fetch_ohlcv(sym, tf, since=since, limit=1000)
        if not raw:
            break
        out += raw
        if len(raw) < 2 or raw[-1][0] <= since:
            break
        since = raw[-1][0] + 1
    d = pd.DataFrame(out, columns=["t"] + COLS + ["volume"]).drop_duplicates("t")
    d.index = pd.to_datetime(d.t, unit="ms", utc=True)
    d = d[COLS + ["volume"]].astype(float)
    return d[d.index + pd.Timedelta(tf) <= pd.Timestamp.now(tz="UTC")]


def pruebas(df, P, modo, tol, n=12, semilla=7):
    """Fracciones (mismo nombre, misma dirección) en n versiones movidas de las últimas 5 velas."""
    x = df.iloc[-120:]
    base = x[COLS].to_numpy(float)
    rng = np.random.default_rng(semilla)
    s = tol * P["atr"]
    nom = dire = 0
    for _ in range(n):
        y = base.copy()
        if modo == "indep":                              # la ACTUAL: cada precio por su lado
            y[-5:] += rng.uniform(-s, s, size=(5, 4))
        else:                                            # REALISTA: cierres con poco ruido, la apertura = cierre anterior
            dc = rng.normal(0, s / 2, size=6)            # (continuidad), y las mechas son lo que más cambia
            y[-5:, 3] += dc[1:]
            y[-5:, 0] += dc[:-1]
            y[-5:, 1] += np.abs(rng.normal(0, s, 5)) * rng.choice([-1, 1], 5)
            y[-5:, 2] += np.abs(rng.normal(0, s, 5)) * rng.choice([-1, 1], 5)
        y[-5:, 1] = np.maximum(y[-5:, 1], y[-5:, [0, 3]].max(axis=1))
        y[-5:, 2] = np.minimum(y[-5:, 2], y[-5:, [0, 3]].min(axis=1))
        q = vj.analizar(pd.DataFrame(y, index=x.index, columns=COLS))
        nom += bool(q and q["nom"] == P["nom"])
        dire += bool(q and q["d"] == P["d"])
    return nom / n, dire / n


def datos(nombre, spec):
    """(fuente del bot por tf, referencia por tf o None)."""
    if nombre in fs.FUENTES:                              # oro, S&P, NASDAQ: Hyperliquid como el bot
        sym = fs.FUENTES[nombre][0][1]
        d = {tf: cx(hl, sym, tf, {"1h": 60, "15m": 15, "5m": 5}[tf]) for tf in ("1h", "15m", "5m")}
        if nombre == "Oro (XAU)":
            bg = ccxt.bitget()
            ref = {tf: cx(bg, "XAU/USDT:USDT", tf, {"1h": 60, "15m": 15}[tf]) for tf in ("1h", "15m")}
        else:
            tk = fs.CONTADO[nombre][0]
            ref = {tf: bajar(("", tk, None, "indice"), tf) for tf in ("1h", "15m")}
        return d, ref
    d = {tf: bajar(spec, tf) for tf in ("1h", "15m", "5m")}
    ref = None
    if nombre in ("Bitcoin", "Ethereum"):
        sym = "BTC/USDC:USDC" if nombre == "Bitcoin" else "ETH/USDC:USDC"
        ref = {tf: cx(hl, sym, tf, {"1h": 60, "15m": DIAS + 3}[tf]) for tf in ("1h", "15m")}
    return d, ref


def main():
    ahora = pd.Timestamp.now(tz="UTC")
    desde = ahora - pd.Timedelta(days=DIAS)
    filas = []
    for nombre in ba.ESCANER_MERCADOS:
        try:
            d, ref = datos(nombre, TODOS.get(nombre))
        except Exception as ex:  # noqa: BLE001
            print(f"  {nombre}: sin datos ({str(ex)[:100]})", flush=True)
            continue
        h1 = d["1h"]
        for tf, sub in (("1h", "15m"), ("15m", "5m")):
            dv, dm = d[tf], d[sub]
            if dv is None or dm is None or len(dv) < 320:
                continue
            paso = pd.Timedelta(tf)
            ini = max(desde, dm.index[0])
            rr = ref.get(tf) if ref else None
            n0 = len(filas)
            for t in dv.index[(dv.index >= ini) & (dv.index + paso <= ahora)]:
                hist = dv[dv.index <= t]
                if len(hist) < 300:
                    continue
                tend = tend_1h(hist) if tf == "1h" else bt.tend_triple(hist, h1[h1.index <= t])
                pl = []
                if not vj.aviso(hist.iloc[-300:], nombre, tf.upper(), tend=tend, solo_tend=True, vela_t=t,
                                tf_delta=paso, plan=pl) or not pl:
                    continue
                p = pl[0]
                P = vj.analizar(hist.iloc[-300:])
                r = seguir(dv, dm, t + paso, p["d"], p["z1"], p["z2"], p["sl"], tf)
                res = "gana" if r.startswith("✅") else "pierde" if r.startswith("❌") else "abierto"
                f = dict(m=nombre, tf=tf, t=t, nom=P["nom"], res=res, est=p["ctx"])
                for modo, tol in (("indep", 0.1), ("indep", 0.05), ("real", 0.1), ("real", 0.05)):
                    f[f"{modo}{tol}_n"], f[f"{modo}{tol}_d"] = pruebas(hist.iloc[-300:], P, modo, tol)
                f["ref_nom"] = f["ref_dir"] = np.nan
                if rr is not None and t in rr.index:
                    hr = rr[rr.index <= t]
                    if len(hr) >= 60:
                        Q = vj.analizar(hr.iloc[-300:])
                        f["ref_nom"] = float(bool(Q and Q["nom"] == P["nom"]))
                        f["ref_dir"] = float(bool(Q and Q["d"] == P["d"]))
                filas.append(f)
            print(f"  {nombre} {tf}: {len(filas) - n0} avisos sin filtro", flush=True)
    df = pd.DataFrame(filas)
    df.to_csv("estudio_firme.csv", index=False)
    cer = df[df.res != "abierto"]
    print(f"\n━━━━━━━━ 🛡️ FILTRO DE PATRÓN FIRME · {DIAS} días · {len(df)} avisos sin filtro · {len(cer)} cerrados ━━━━━━━━",
          flush=True)
    reglas = {
        "SIN FILTRO": pd.Series(True, index=df.index),
        "ACTUAL (indep 0.1, nombre 12/12)": df["indep0.1_n"] >= 1.0,
        "indep 0.05, nombre 12/12": df["indep0.05_n"] >= 1.0,
        "indep 0.1, nombre ≥ 9/12": df["indep0.1_n"] >= 0.75,
        "indep 0.1, dirección 12/12": df["indep0.1_d"] >= 1.0,
        "real 0.1, nombre 12/12": df["real0.1_n"] >= 1.0,
        "real 0.1, nombre ≥ 9/12": df["real0.1_n"] >= 0.75,
        "real 0.1, dirección 12/12": df["real0.1_d"] >= 1.0,
        "real 0.1, dirección ≥ 11/12": df["real0.1_d"] >= 11 / 12,
        "real 0.05, nombre 12/12": df["real0.05_n"] >= 1.0,
        "real 0.05, nombre ≥ 9/12": df["real0.05_n"] >= 0.75,
        "real 0.05, dirección 12/12": df["real0.05_d"] >= 1.0,
        "real 0.1 nombre ≥9/12 + dir 12/12": (df["real0.1_n"] >= 0.75) & (df["real0.1_d"] >= 1.0),
    }
    print(f"{'regla':38s} {'pasan':>6s} {'acierto pasan':>14s} {'acierto botados':>16s} {'otro gráfico: mismo nombre':>27s} {'misma dirección':>16s}",
          flush=True)
    for et, m in reglas.items():
        k, b = cer[m.loc[cer.index]], cer[~m.loc[cer.index]]
        kk = df[m]
        wk = (k.res == "gana").mean() * 100 if len(k) else float("nan")
        wb = (b.res == "gana").mean() * 100 if len(b) else float("nan")
        rn, rd = kk.ref_nom.mean() * 100, kk.ref_dir.mean() * 100
        nref = int(kk.ref_nom.notna().sum())
        print(f"{et:38s} {int(m.sum()):6d} {wk:9.1f}% ({len(k):3d}) {wb:10.1f}% ({len(b):3d}) {rn:20.0f}% (n={nref:3d}) {rd:14.0f}%",
              flush=True)
    print("\n▶ por temporalidad (SIN FILTRO vs ACTUAL vs real 0.1 dir 12/12)", flush=True)
    for tf in ("15m", "1h"):
        for et in ("SIN FILTRO", "ACTUAL (indep 0.1, nombre 12/12)", "real 0.1, dirección 12/12", "real 0.1, nombre ≥ 9/12"):
            m = reglas[et] & (df.tf == tf)
            k = cer[m.loc[cer.index]]
            print(f"  {tf} · {et:36s} pasan {int(m.sum()):4d} · acierto {(k.res == 'gana').mean() * 100:5.1f}% ({len(k)})", flush=True)


if __name__ == "__main__":
    main()
