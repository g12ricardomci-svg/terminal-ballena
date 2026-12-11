# -*- coding: utf-8 -*-
"""
📈 TERCERA TANDA DE TENDENCIA EN 15m, CON EL PROTOCOLO POR MERCADO (pedido del usuario, 11-dic-2026: "hablo de más
estrategias que pasen"). Lo aprendido: cada mercado tiene sus reglas (lo del Oro no sirve en cripto), así que el
protocolo se aplica MERCADO POR MERCADO.
FAMILIAS NUEVAS (todas solo a favor de la tendencia diaria / diaria + 4H):
  1 Momentum de N horas: el precio avanzó más de k ATR en las últimas N horas → se sube al movimiento
  2 Santo Grial (Linda Raschke): ADX fuerte, retroceso a la EMA20 y ruptura del máximo de la vela anterior
  3 NR7 en 1H: la vela de 1H más estrecha de las últimas k → ruptura en 15m en las 4 horas siguientes
  4 Keltner: cierre fuera del canal EMA20 ± m ATR
  5 VWAP en tendencia: toca el VWAP del día y cierra de vuelta a favor con vela a favor
  6 Primera media hora de Nueva York (Gao y otros): la dirección de 9:30-10:00 NY se opera a las 10:00, cierre 16:00 NY
  7 Volumen fuerte: vela con volumen > m × su media de 20, cuerpo fuerte a favor
  8 Apertura semanal: el precio cruza la apertura de la semana a favor (la primera vez)
Hermanas: parámetros × SL (estructura de 5 velas / 2 ATR) × TP (2R / 3R) × tendencia (diaria / diaria + 4H).
Mercados: Oro, Bitcoin, Ethereum, Solana, EUR/USD.
PROTOCOLO POR MERCADO: BLOQUE VIEJO (→ abr-2026) ≥ 60 % de hermanas que ganan en ESE mercado · la mejor hermana gana en
≥ 3 de 4 trozos · EXAMEN CIEGO una vez (abr-2026 → hoy) con Bonferroni por el total de finalistas. Costes al doble.
Gemela al azar. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15
import estudio_oro as eo
import estudio_tendencia2 as t2
import estudio_todo_tendencia as tt

CORTE = tt.CORTE
MERCADOS = {"Oro (XAU)": None, "Bitcoin": None, "Ethereum": None, "Solana": "SOL/USDT"}


def extra(M, vol):
    """Indicadores propios de esta tanda."""
    idx = pd.DatetimeIndex(M["t"])
    c, h, l, o, a = M["c"], M["h"], M["l"], M["o"], M["atr"]
    X = M["X"]
    # NR-k en 1H, ya cerrada, con su máximo y mínimo
    g = idx.floor("1h")
    H1 = pd.DataFrame({"h": pd.Series(h, index=idx).groupby(g).max(), "l": pd.Series(l, index=idx).groupby(g).min()})
    rg = H1.h - H1.l
    for k in (4, 7):
        nr = (rg <= rg.rolling(k).min()).astype(float)
        # la vela NR más reciente (cerrada) y cuántas horas hace
        ult = pd.Series(np.where(nr > 0, np.arange(len(H1)), np.nan), index=H1.index).shift(1).ffill()
        pos_h = pd.Series(np.arange(len(H1)), index=H1.index)
        hace = (pos_h - ult).reindex(g).to_numpy()
        ih = ult.reindex(g).to_numpy()
        hh = np.where(np.isfinite(ih), H1.h.to_numpy()[np.nan_to_num(ih).astype(int)], np.nan)
        ll = np.where(np.isfinite(ih), H1.l.to_numpy()[np.nan_to_num(ih).astype(int)], np.nan)
        X[f"nr{k}"] = (hh, ll, hace, np.nan_to_num(ih, nan=-1))
    # primera media hora de Nueva York
    ny = idx.tz_convert("America/New_York")
    hm = ny.hour * 60 + ny.minute
    dny = pd.DatetimeIndex(ny.floor("D").tz_localize(None))
    ab = pd.Series(np.where(hm == 570, o, np.nan), index=idx).groupby(dny).transform("max").to_numpy()
    X["ny_hm"], X["ny_ab"] = hm, ab
    # apertura semanal (lunes 00:00 UTC)
    sem = idx.to_period("W-SUN").start_time.tz_localize("UTC")
    X["sem_ab"] = pd.Series(o, index=idx).groupby(sem).transform("first").to_numpy()
    X["sem_id"] = np.asarray(sem.asi8)
    X["vol"], X["vol20"] = vol, pd.Series(vol).rolling(20).mean().shift(1).to_numpy()
    cu = np.abs(c - o) / np.maximum(h - l, 1e-12)
    X["cuerpo"] = cu


def señales(M, fam, p):
    X, o, h, l, c, a = M["X"], M["o"], M["h"], M["l"], M["c"], M["atr"]
    n = len(c)
    maxb = None
    if fam == "1 Momentum de N horas":
        N, k = p
        ret = (c - np.r_[[np.nan] * (4 * N), c[:-4 * N]]) / a
        D = np.where(t2.cruza(ret - k) == 1, 1, np.where(t2.cruza(ret + k) == -1, -1, 0))
    elif fam == "2 Santo Grial (Raschke)":
        e20 = X["e20"]
        toco_up = pd.Series(l <= e20).rolling(3).max().to_numpy() > 0
        toco_dn = pd.Series(h >= e20).rolling(3).max().to_numpy() > 0
        h1, l1 = np.r_[np.nan, h[:-1]], np.r_[np.nan, l[:-1]]
        fuerte = X["adx"] > p
        D = np.where(fuerte & toco_up & (c > h1) & (c > e20), 1, np.where(fuerte & toco_dn & (c < l1) & (c < e20), -1, 0))
    elif fam == "3 NR en 1H":
        hh, ll, hace, ih = X[f"nr{p}"]
        ok = (hace >= 1) & (hace <= 4)
        D = np.where(ok & (c > hh), 1, np.where(ok & (c < ll), -1, 0))
        prim = pd.DataFrame({"g": ih, "d": D}).groupby(["g", "d"]).cumcount().to_numpy() == 0
        D = np.where(prim, D, 0)
    elif fam == "4 Keltner":
        e20 = X["e20"]
        D = np.where(t2.cruza(c - (e20 + p * a)) == 1, 1, np.where(t2.cruza(c - (e20 - p * a)) == -1, -1, 0))
    elif fam == "5 VWAP en tendencia":
        vw = M["vwap"]
        hora = pd.DatetimeIndex(M["t"]).hour
        ok = hora >= p
        D = np.where(ok & (l <= vw) & (c > vw) & (c > o), 1, np.where(ok & (h >= vw) & (c < vw) & (c < o), -1, 0))
    elif fam == "6 Primera media hora NY":
        hm, ab = X["ny_hm"], X["ny_ab"]
        en10 = hm == 585                                   # la vela 9:45-10:00 cierra a las 10:00
        mov = (c - ab) / a
        D = np.where(en10 & (mov > p), 1, np.where(en10 & (mov < -p), -1, 0))
        maxb = np.maximum((960 - hm) // 15, 1)
    elif fam == "7 Volumen fuerte":
        big = X["vol"] > p * X["vol20"]
        D = np.where(big & (c > o) & (X["cuerpo"] > 0.6), 1, np.where(big & (c < o) & (X["cuerpo"] > 0.6), -1, 0))
    else:  # "8 Apertura semanal"
        ab, sid = X["sem_ab"], X["sem_id"]
        D = np.where(t2.cruza(c - (ab + p * a)) == 1, 1, np.where(t2.cruza(c - (ab - p * a)) == -1, -1, 0))
        prim = pd.DataFrame({"g": sid, "d": D}).groupby(["g", "d"]).cumcount().to_numpy() == 0
        D = np.where(prim, D, 0)
    return np.nan_to_num(D).astype(int), maxb


FAMS = {
    "1 Momentum de N horas": [(4, 2.0), (8, 3.0), (24, 4.0)],
    "2 Santo Grial (Raschke)": [25, 30],
    "3 NR en 1H": [4, 7],
    "4 Keltner": [1.5, 2.0],
    "5 VWAP en tendencia": [0, 8],
    "6 Primera media hora NY": [0.0, 0.5],
    "7 Volumen fuerte": [2.0, 3.0],
    "8 Apertura semanal": [0.0, 0.3],
}


def ops(M, fam, p, slm, tpm, tn):
    D, maxb = señales(M, fam, p)
    T = M["T_" + tn]
    ent = []
    for i in np.nonzero((D != 0) & (D == T))[0]:
        x = t2.riesgo(M, i, int(D[i]), slm, tpm)
        if x is None:
            continue
        if maxb is not None:
            x = x[:4] + (int(maxb[i]),) + x[5:]
        ent.append(x)
    return e15.correr(M, ent)


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    import datos_fx
    import estudio_velas as ev
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    datos = {}
    crudos = {}
    for m, sym in MERCADOS.items():
        df = bd.velas_ccxt(sym or merc[m][2], "15m", desde=ahora - pd.Timedelta(days=950))
        if df is not None and len(df) > 20000:
            crudos[m] = (df, usu.get(m, (None, 0.0))[1] or (0.04e-2 * float(df.close.iloc[-1]) if sym else 0.0))
    fx = datos_fx.fx_15m("EUR/USD", log=lambda t: print(t, flush=True))
    if fx is not None:
        crudos["EUR/USD"] = (fx, usu.get("EUR/USD", (None, 0.00012))[1])
    for m, (df, sp) in crudos.items():
        M = tt.preparar(df, sp)
        M["PAT"] = {p: ev.patron(M, p) for p in ev.PATRONES}
        t2.indicadores(M)
        extra(M, df["volume"].to_numpy(float) if "volume" in df else np.ones(len(df)))
        datos[m] = M
        print(f"  {m}: {len(df)} velas desde {df.index[0]:%Y-%m-%d}", flush=True)
    viejo = lambda o: [x for x in o if x[0] < CORTE]
    nuevo = lambda o: [x for x in o if x[0] >= CORTE]
    lin = lambda o: e15.linea([("x",) + tuple(x) for x in o])
    finalistas = []
    print("\n━━━━━━━━ 📈 TERCERA TANDA DE TENDENCIA · PROTOCOLO POR MERCADO ━━━━━━━━")
    for fam, params in FAMS.items():
        print(f"\n━━━━ {fam} ━━━━")
        for m, M in datos.items():
            res = {(p, s, t, tn): ops(M, fam, p, s, t, tn)
                   for p, s, t, tn in itertools.product(params, t2.SLS, t2.TPS, tt.TENDS)}
            tab = [(np.mean([x[1] for x in viejo(o)]) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), k)
                   for k, o in res.items()]
            e_ = np.array([t[0] for t in tab])
            if not np.isfinite(e_).any():
                print(f"   {m:<12} pocas operaciones")
                continue
            gana = np.nanmean(e_ > 0) * 100
            tab.sort(key=lambda t: -np.nan_to_num(t[0], nan=-9))
            e0, n0, k0 = tab[0]
            linea = f"   {'✅' if gana >= 60 else '  '} {m:<12} hermanas ganan {gana:3.0f}% · mediana {np.nanmedian(e_):+.3f}R · mejor {e0:+.3f}R n={n0}"
            if gana >= 60:
                tr = [np.mean([x[1] for x in eo.trozo(res[k0], a_, b_)] or [np.nan]) for _, a_, b_ in eo.TROZOS]
                buenos = sum(1 for r in tr if r == r and r > 0)
                linea += f" · trozos {buenos}/4"
                if buenos >= 3:
                    finalistas.append((fam, m, k0, res[k0]))
                    linea += " → FINALISTA"
            print(linea)
    print(f"\n━━━━━━━━ 📝 EXAMEN CIEGO (una vez) · {len(finalistas)} finalistas"
          + (f" → hace falta p<{0.05 / len(finalistas):.4f} (Bonferroni) ━━━━━━━━" if finalistas else " ━━━━━━━━"))
    for fam, m, k, o in finalistas:
        print(f"   📝 {fam} · {m} · {k}\n      viejo  {lin(viejo(o))}\n      EXAMEN {lin(nuevo(o))}")


if __name__ == "__main__":
    main()
