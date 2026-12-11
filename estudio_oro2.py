# -*- coding: utf-8 -*-
"""
🥇 ORO 2 (pedido del usuario, 11-dic-2026: "sigue buscando más").
A) 🕰️ EXAMEN EN EL PASADO LEJANO (2021 → abr-2024): años que NUNCA se usaron para elegir nada. Las ganadoras del Oro se
   prueban TAL CUAL (prerregistradas, sin tocar un número):
      O1 · RSI2 retroceso (5, SL 2 ATR, TP 3R) a favor de la tendencia diaria + 4H
      O2 · Ruptura del máximo/mínimo del día anterior (SL 2 ATR, TP 3R) a favor de la tendencia diaria
      y la CARTERA de las 6 finalistas de estudio_oro. Si ganan también aquí, no eran suerte del periodo.
   Como información: las mismas reglas en Bitcoin y Ethereum en ese pasado.
B) 🚀 LA FAMILIA GANADORA AMPLIADA: romper un nivel a favor de la tendencia. Niveles: día anterior · semana anterior ·
   rango de Asia (00-07 UTC) · primera hora de Nueva York (9:30-10:30 NY) · vela de 4H anterior. Hermanas: ventana horaria ×
   margen × SL × TP × tendencia. Protocolo del usuario en el Oro: BLOQUE VIEJO (may-2024 → abr-2026) ≥ 60 % de hermanas,
   estabilidad 3/4 trozos, EXAMEN CIEGO una vez (abr-2026 → hoy).
Costes al doble. Gemela al azar. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15
import estudio_oro as eo
import estudio_tendencia2 as t2
import estudio_todo_tendencia as tt

CORTE = tt.CORTE
INICIO_VIEJO = pd.Timestamp("2024-05-01", tz="UTC")
O1 = ("15m · 6 RSI2 retroceso", ((5, 2.0, 12), "diaria + 4H", "amplio (SL 2ATR · TP 3R)"))
O2 = ("tendencia · 10 Ruptura del día anterior", (0.0, "2 ATR", "3R", "diaria"))
FINALISTAS = [O1, O2,
              ("usuario · 3 BARRIDO de liquidez", ((2.3, 3.5, 22), "diaria + 4H", "original")),
              ("cauchera de Kotegawa", ((50, 5.0, 1.5, "sin filtro", "con vela de giro"), "diaria", "original")),
              ("15m · 5 DONCHIAN ruptura", ((96, 1.5, 2.0, "con"), "diaria", "amplio (SL 2ATR · TP 3R)")),
              ("tendencia · 5 ADX + DI", (30, "estructura", "3R", "diaria + 4H"))]


def ops_clave(M, clave):
    fam, k = clave
    if fam.startswith("tendencia · "):
        f = fam[len("tendencia · "):]
        p, slm, tpm, tn = k
        D = t2.señales(M, f, p)
        T = M["T_" + tn]
        ent = [t2.riesgo(M, i, D[i], slm, tpm) for i in np.nonzero((D != 0) & (D == T))[0]]
        return e15.correr(M, [x for x in ent if x is not None])
    gen, _ = tt.familias()[fam]
    v, tn, rg = k
    return e15.correr(M, tt.filtrar(M, gen(M, v), tn, rg))


# ─────────── B) rupturas de niveles
NIVELES = ("día anterior", "semana anterior", "rango de Asia", "1ª hora de Nueva York", "4H anterior")


def niveles(M):
    idx = pd.DatetimeIndex(M["t"])
    h, l = pd.Series(M["h"], index=idx), pd.Series(M["l"], index=idx)
    N = {}
    for nom, regla in (("día anterior", "1D"), ("semana anterior", "W-SUN"), ("4H anterior", "4h")):
        g = idx.to_period(regla[0] if regla != "W-SUN" else "W-SUN").start_time.tz_localize("UTC") if regla == "W-SUN" \
            else idx.floor(regla)
        H, L = h.groupby(g).max().shift(1), l.groupby(g).min().shift(1)
        N[nom] = (H.reindex(g).to_numpy(), L.reindex(g).to_numpy(), np.asarray(g.asi8), np.ones(len(idx), bool))
    dia = idx.floor("D")
    asia = idx.hour < 7
    Ha = h.where(asia).groupby(dia).max().reindex(dia).to_numpy()
    La = l.where(asia).groupby(dia).min().reindex(dia).to_numpy()
    N["rango de Asia"] = (Ha, La, np.asarray(dia.asi8), ~asia)
    ny = idx.tz_convert("America/New_York")
    hm = ny.hour * 60 + ny.minute
    dny = ny.floor("D").tz_localize(None)
    r1 = (hm >= 570) & (hm < 630)
    Hn = h.where(r1).groupby(dny).max().reindex(dny).to_numpy()
    Ln = l.where(r1).groupby(dny).min().reindex(dny).to_numpy()
    N["1ª hora de Nueva York"] = (Hn, Ln, np.asarray(pd.DatetimeIndex(dny).asi8), (hm >= 630) & (hm < 960))
    M["NIV"] = N


def señales_niv(M, nivel, ventana, margen):
    H, L, gid, valido = M["NIV"][nivel]
    c, a = M["c"], M["atr"]
    hora = pd.DatetimeIndex(M["t"]).hour
    ok = valido & ((hora >= 7) & (hora < 20) if ventana == "7-20 UTC" else True)
    D = np.where(ok & (c > H + margen * a), 1, np.where(ok & (c < L - margen * a), -1, 0))
    D = np.nan_to_num(D).astype(int)
    prim = pd.DataFrame({"g": gid, "d": D}).groupby(["g", "d"]).cumcount().to_numpy() == 0
    return np.where(prim, D, 0)


def ops_niv(M, nivel, v):
    ventana, margen, slm, tpm, tn = v
    D = señales_niv(M, nivel, ventana, margen)
    T = M["T_" + tn]
    ent = []
    for i in np.nonzero((D != 0) & (D == T))[0]:
        d = int(D[i])
        r = slm * M["atr"][i]
        ent.append((i, d, M["c"][i] - d * r, M["c"][i] + d * {"2R": 2, "3R": 3, "4R": 4}[tpm] * r, 96, None, None))
    return e15.correr(M, ent)


GRID_NIV = list(itertools.product(["todas", "7-20 UTC"], [0.0, 0.2], [1.5, 2.0], ["2R", "3R", "4R"], tt.TENDS))


def preparar_todo(df, sp):
    import estudio_velas as ev
    M = tt.preparar(df, sp)
    M["PAT"] = {p: ev.patron(M, p) for p in ev.PATRONES}
    t2.indicadores(M)
    niveles(M)
    return M


def oro_largo(desde, log=print):
    """Oro tokenizado (PAXG / XAUT) con la historia MÁS larga de varios exchanges: si el exchange aún no lo listaba,
    avanza hasta encontrar la primera vela."""
    import ccxt
    from datos_fx import _bajar
    mejor = None
    for exn in ("binance", "kraken", "bitfinex", "okx", "kucoin", "gateio", "bybit", "htx"):
        try:
            ex = getattr(ccxt, exn)({"enableRateLimit": True, "timeout": 20000})
            ex.load_markets()
        except Exception as e:  # noqa: BLE001
            log(f"    {exn}: {type(e).__name__}")
            continue
        for sym in ("PAXG/USDT", "PAXG/USD", "XAUT/USDT", "XAUT/USD"):
            if sym not in ex.markets:
                continue
            t = desde
            try:
                while t < pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=400):
                    raw = ex.fetch_ohlcv(sym, "15m", since=int(t.timestamp() * 1000), limit=5)
                    if raw:
                        t = pd.Timestamp(raw[0][0], unit="ms", tz="UTC")
                        break
                    t += pd.Timedelta(days=60)
                d = _bajar(exn, sym, "15m", t)
            except Exception as e:  # noqa: BLE001
                log(f"    {exn} {sym}: {type(e).__name__}")
                continue
            if d is None or d.empty:
                continue
            log(f"    {exn} {sym}: {len(d)} velas desde {d.index[0]:%Y-%m-%d}")
            if mejor is None or d.index[0] < mejor.index[0] - pd.Timedelta(days=30) or \
                    (abs((d.index[0] - mejor.index[0]).days) <= 30 and len(d) > len(mejor)):
                mejor = d
    return mejor


def lin(o):
    return e15.linea([("x",) + tuple(x) for x in o])


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    datos = {}
    for m in ("Oro (XAU)", "Bitcoin", "Ethereum"):
        df = bd.velas_ccxt(merc[m][2], "15m", desde=pd.Timestamp("2020-10-01", tz="UTC"))
        if m.startswith("Oro") and (df is None or df.index[0] > pd.Timestamp("2022-01-01", tz="UTC")):
            print("  🥇 buscando la historia más larga del Oro tokenizado...", flush=True)
            df = oro_largo(pd.Timestamp("2020-10-01", tz="UTC"), log=lambda t: print(t, flush=True))
        if df is None or len(df) < 50000:
            print(f"  {m}: sin historia larga", flush=True)
            continue
        print(f"  {m}: {len(df)} velas de 15m desde {df.index[0]:%Y-%m-%d}", flush=True)
        datos[m] = preparar_todo(df, usu.get(m, (None, 0.0))[1] or (0.3 if m.startswith("Oro") else 0.0))
    lejos = lambda o: [x for x in o if pd.Timestamp("2021-01-01", tz="UTC") <= x[0] < INICIO_VIEJO]
    viejo = lambda o: [x for x in o if INICIO_VIEJO <= x[0] < CORTE]
    nuevo = lambda o: [x for x in o if x[0] >= CORTE]

    print("\n━━━━━━━━ 🕰️ A) EXAMEN EN EL PASADO LEJANO (2021 → abr-2024, nunca usado) · reglas TAL CUAL ━━━━━━━━")
    for m, M in datos.items():
        cart = []
        print(f"\n   {'🥇' if m.startswith('Oro') else 'ℹ️'} {m}")
        for clave in FINALISTAS:
            o = ops_clave(M, clave)
            et = "O1 RSI2" if clave == O1 else ("O2 Ruptura día anterior" if clave == O2 else clave[0])
            print(f"      {et:<36} pasado lejano {lin(lejos(o))}")
            if clave in (O1, O2):
                anual = pd.Series([x[1] for x in lejos(o)], index=pd.DatetimeIndex([x[0] for x in lejos(o)]))
                if len(anual):
                    a_ = anual.resample("YE").agg(["mean", "count"])
                    print("         por año: " + " · ".join(f"{i:%Y} {r['mean']:+.2f}R (n={int(r['count'])})"
                                                      for i, r in a_.iterrows()))
            cart += lejos(o)
        if cart:
            r = np.array([x[1] for x in sorted(cart)])
            curva = np.r_[0, np.cumsum(r)]
            print(f"      💼 CARTERA de las 6 en el pasado lejano: n={len(r)} · {r.mean():+.3f}R/op · total {r.sum():+.1f}R · "
                  f"drawdown {(np.maximum.accumulate(curva) - curva).max():.1f}R")

    if "Oro (XAU)" not in datos:
        return
    M = datos["Oro (XAU)"]
    print("\n━━━━━━━━ 🚀 B) ORO · ROMPER UN NIVEL A FAVOR DE LA TENDENCIA ━━━━━━━━")
    finalistas = []
    for nivel in NIVELES:
        res = {v: ops_niv(M, nivel, v) for v in GRID_NIV}
        tab = [(np.mean([x[1] for x in viejo(o)]) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), v) for v, o in res.items()]
        e_ = np.array([t[0] for t in tab])
        if not np.isfinite(e_).any():
            print(f"   {nivel}: pocas operaciones")
            continue
        gana = np.nanmean(e_ > 0) * 100
        tab.sort(key=lambda t: -np.nan_to_num(t[0], nan=-9))
        e0, n0, k0 = tab[0]
        print(f"\n   {'✅' if gana >= 60 else '  '} romper {nivel}: hermanas que ganan {gana:.0f}% · mediana {np.nanmedian(e_):+.3f}R · "
              f"mejor {k0} {e0:+.3f}R n={n0}")
        for k, nom in enumerate(["ventana", "margen ATR", "SL ATR", "TP", "tendencia"]):
            g = pd.DataFrame([(str(t[2][k]), t[0]) for t in tab if t[0] == t[0]], columns=["k", "R"]).groupby("k").R.mean()
            print(f"      {nom}: " + " · ".join(f"{i}={r:+.3f}R" for i, r in g.items()))
        print(f"      🕰️ (info) la mejor en el pasado lejano: {lin(lejos(res[k0]))}")
        if gana < 60:
            continue
        tr = [np.mean([x[1] for x in eo.trozo(res[k0], a, b)] or [np.nan]) for _, a, b in eo.TROZOS]
        buenos = sum(1 for r in tr if r == r and r > 0)
        print("      2️⃣ por trozos: " + " · ".join(f"{nm} {r:+.2f}R" for (nm, _, _), r in zip(eo.TROZOS, tr)) + f" → {buenos}/4")
        if buenos >= 3:
            finalistas.append((nivel, k0, res[k0]))
    print(f"\n   3️⃣ EXAMEN CIEGO (una vez) · {len(finalistas)} finalistas"
          + (f" → hace falta p<{0.05 / len(finalistas):.4f}" if finalistas else ""))
    for nivel, k, o in finalistas:
        print(f"   📝 romper {nivel} {k}\n      viejo  {lin(viejo(o))}\n      EXAMEN {lin(nuevo(o))}")


if __name__ == "__main__":
    main()
