# -*- coding: utf-8 -*-
"""
💱 ESTRATEGIAS PARA FOREX (pedido del usuario, 11-dic-2026: "Busca estrategias para forex hazlo busca y Dáme").
Lo que ya sabemos: en el Oro funciona "comprar el cansancio DENTRO de la tendencia" (O1/O2/O3, aprobadas en 3 periodos).
En EUR/USD de 15m nada pasó hasta hoy. Aquí se prueba TODO, PAR POR PAR, en los 7 pares grandes y en 3 temporalidades:
  · 15m  (exchanges validados contra Yahoo, desde 2021 si hay)   → bloque viejo + examen ciego + pasado lejano
  · 1H   (Yahoo, últimos 2 años)                                  → bloque viejo + examen ciego
  · 1D   (Yahoo, desde 2004)                                      → bloque viejo 2010-2020 + ciego 2020-hoy + lejano 2004-2010
Familias:
  A) CANSANCIO a favor de la tendencia (las 6 hermanas de O1: RSI, Estocástico, Williams %R, cierres seguidos,
     Bollinger, IBS)
  B) SEGUIR la tendencia (las 10 de estudio_tendencia2: rebote EMA, cruces, MACD, Supertrend, ADX, rupturas,
     1-2-3, Ichimoku, Heikin Ashi)
  C) RUPTURA DE LONDRES (rango asiático 00-07 UTC, se rompe entre 07 y 11 UTC), clásica del Forex
Tendencia "triple" (EMA200 + diaria + 4H) o "diaria + 4H". Costes AL DOBLE (spread + 0,10 ATR). Gemela al azar.
PROTOCOLO, par por par (igual que el que aprobó al Oro):
  1. BLOQUE VIEJO: ≥ 60 % de las hermanas de la familia ganan
  2. ESTABILIDAD: la mejor hermana gana en ≥ 3 de 4 trozos del bloque viejo
  3. EXAMEN CIEGO una sola vez (y PASADO LEJANO cuando hay historia): aprueba si gana en todos los que tenga
No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15
import estudio_retroceso as er
import estudio_tendencia2 as t2

CORTE = er.CORTE
PERIODOS = {   # tf: (inicio viejo, corte ciego, lejos desde)
    "15m": (pd.Timestamp("2024-05-01", tz="UTC"), CORTE, pd.Timestamp("2021-01-01", tz="UTC")),
    "1H": (None, CORTE, None),
    "1D": (pd.Timestamp("2010-01-01", tz="UTC"), pd.Timestamp("2020-01-01", tz="UTC"),
           pd.Timestamp("2004-01-01", tz="UTC")),
}
LONDRES = [0.0, 0.2]


def preparar(df, sp):
    M = er.preparar(df, sp)
    t2.indicadores(M)
    idx = pd.DatetimeIndex(M["t"])
    dia = idx.floor("D")
    asia = (idx.hour < 7)
    hi = pd.Series(np.where(asia, M["h"], np.nan), index=idx).groupby(dia).max()
    lo = pd.Series(np.where(asia, M["l"], np.nan), index=idx).groupby(dia).min()
    M["asia_h"], M["asia_l"] = hi.reindex(dia).to_numpy(), lo.reindex(dia).to_numpy()
    M["dia_id"] = dia.asi8
    return M


def señal_londres(M, p):
    c, a, hr = M["c"], M["atr"], pd.DatetimeIndex(M["t"]).hour
    ven = (hr >= 7) & (hr < 11)
    D = np.where(ven & (c > M["asia_h"] + p * a), 1, np.where(ven & (c < M["asia_l"] - p * a), -1, 0))
    prim = pd.DataFrame({"g": M["dia_id"], "d": D}).groupby(["g", "d"]).cumcount().to_numpy() == 0
    return np.nan_to_num(np.where(prim, D, 0)).astype(int)


def hermanas(M, tf):
    """{(familia, hermana): ops} de UN par."""
    out = {}
    for fam, params in er.FAMS.items():
        for p, tn, rg in itertools.product(params, er.TENDS, er.RIESGOS):
            out[("A " + fam, (p, tn, rg))] = er.ops(M, fam, p, tn, rg)
    fams_b = {k: v for k, v in t2.FAMS.items() if not (tf == "1D" and k.startswith(("6 ", "10 ")))}
    for fam, params in fams_b.items():
        for p in params:
            D = t2.señales(M, fam, p)
            for slm, tpm, tn in itertools.product(t2.SLS, t2.TPS, er.TENDS):
                T = M["T_" + tn]
                ent = [t2.riesgo(M, i, D[i], slm, tpm) for i in np.nonzero((D != 0) & (D == T))[0]]
                out[("B " + fam, (p, slm, tpm, tn))] = e15.correr(M, [x for x in ent if x is not None])
    if tf != "1D":
        for p in LONDRES:
            D = señal_londres(M, p)
            for slm, tpm, tn in itertools.product(t2.SLS, t2.TPS, er.TENDS + ("sin filtro",)):
                T = D if tn == "sin filtro" else M["T_" + tn]
                ent = [t2.riesgo(M, i, D[i], slm, tpm) for i in np.nonzero((D != 0) & (D == T))[0]]
                out[("C Ruptura de Londres", (p, slm, tpm, tn))] = e15.correr(M, [x for x in ent if x is not None])
    return out


def media(o):
    return np.mean([x[1] for x in o]) if o else np.nan


def cuatro_trozos(a, b):
    f = pd.date_range(a, b, periods=5)
    return list(zip(f[:-1], f[1:]))


def examinar(par, tf, M, finalistas):
    ini, corte, lejos = PERIODOS[tf]
    ini = ini or pd.Timestamp(M["t"][0])
    viejo = lambda o: [x for x in o if ini <= x[0] < corte]
    res = hermanas(M, tf)
    por_fam = {}
    for (fam, k), o in res.items():
        por_fam.setdefault(fam, []).append((k, o))
    for fam, lista in sorted(por_fam.items()):
        tab = [(media(viejo(o)) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), k, o) for k, o in lista]
        e_ = np.array([t[0] for t in tab])
        if not np.isfinite(e_).any():
            continue
        gana = np.nanmean(e_ > 0) * 100
        tab.sort(key=lambda t: -np.nan_to_num(t[0], nan=-9))
        e0, n0, k0, o0 = tab[0]
        linea = f"   {'✅' if gana >= 60 else '  '} {fam:<34} hermanas ganan {gana:3.0f}% · mediana {np.nanmedian(e_):+.3f}R · mejor {e0:+.3f}R n={n0}"
        if gana >= 60:
            tr = [media([x for x in o0 if a <= x[0] < b]) for a, b in cuatro_trozos(ini, corte)]
            buenos = sum(1 for r in tr if r == r and r > 0)
            linea += f" · trozos {buenos}/4"
            if buenos >= 3:
                finalistas.append((par, tf, fam, k0, o0))
                linea += " → FINALISTA"
        print(linea, flush=True)


def datos_par(par, t_yf, usu, log):
    import ballena_dorada as bd
    import datos_fx
    sp = usu.get(par, (None, 0.0002))[1]
    out = {}
    try:
        d15 = datos_fx.fx_15m(par, dias=2000, log=log)
    except Exception as e:  # noqa: BLE001
        log(f"    {par} 15m: {type(e).__name__}")
        d15 = None
    if d15 is not None and len(d15) > 50000:
        out["15m"] = (d15, sp)
    ahora = pd.Timestamp.now(tz="UTC")
    d1h = bd.velas_yf(t_yf, "1h", desde=ahora - pd.Timedelta(days=728))
    if d1h is not None and len(d1h) > 5000:
        out["1H"] = (d1h, sp)
    try:
        import yfinance as yf
        dd = bd._limpiar_yf(yf.download(t_yf, interval="1d", start="2003-06-01", progress=False, auto_adjust=False,
                                        threads=False))
    except Exception as e:  # noqa: BLE001
        log(f"    {par} 1D: {type(e).__name__}")
        dd = None
    if dd is not None and len(dd) > 3000:
        dd = dd[(dd.high > dd.low) | (dd.high > 0)]
        out["1D"] = (dd, sp)
    return out


def main():
    import datos_fx
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    log = lambda t: print(t, flush=True)
    finalistas = []
    print("━━━━━━━━ 💱 FOREX · TODAS LAS FAMILIAS · PAR POR PAR · 15m / 1H / 1D ━━━━━━━━", flush=True)
    for par, (t_yf, _, _) in datos_fx.PARES.items():
        datos = datos_par(par, t_yf, usu, log)
        for tf in ("15m", "1H", "1D"):
            if tf not in datos:
                print(f"\n━━━━ {par} · {tf}: sin datos ━━━━", flush=True)
                continue
            df, sp = datos[tf]
            print(f"\n━━━━ {par} · {tf} · {len(df)} velas desde {df.index[0]:%Y-%m-%d} ━━━━", flush=True)
            try:
                examinar(par, tf, preparar(df, sp), finalistas)
            except Exception as e:  # noqa: BLE001
                print(f"   error: {type(e).__name__}: {e}", flush=True)
    print(f"\n━━━━━━━━ 📝 EXAMEN (una vez) · {len(finalistas)} finalistas · aprueba si gana en el examen ciego "
          "Y en el pasado lejano (si lo hay) ━━━━━━━━", flush=True)
    lin = lambda o: e15.linea([("x",) + tuple(x) for x in o])
    aprobadas = []
    for par, tf, fam, k, o in finalistas:
        ini, corte, lejos = PERIODOS[tf]
        ini = ini or o[0][0]
        a = [x for x in o if x[0] >= corte]
        b = [x for x in o if lejos is not None and lejos <= x[0] < ini]
        ok = media(a) > 0 and len(a) >= 20 and (lejos is None or (media(b) > 0 and len(b) >= 30))
        txt = (f"   {'🏆' if ok else '❌'} {par} · {tf} · {fam} · {k}\n"
               f"      viejo         {lin([x for x in o if ini <= x[0] < corte])}\n"
               f"      EXAMEN ciego  {lin(a)}")
        if lejos is not None:
            txt += f"\n      PASADO lejano {lin(b)}"
        print(txt, flush=True)
        if ok:
            aprobadas.append((par, tf, fam, k, "3 periodos" if lejos is not None else "2 periodos"))
    print(f"\n   🏆 APROBADAS: {len(aprobadas)}")
    for x in aprobadas:
        print(f"      {x}")


if __name__ == "__main__":
    main()
