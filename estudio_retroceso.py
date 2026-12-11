# -*- coding: utf-8 -*-
"""
🔁 HERMANAS DE O1: COMPRAR EL CANSANCIO DENTRO DE LA TENDENCIA (pedido del usuario, 11-dic-2026: "más estrategias que
pasen"). O1 (RSI2 del Oro a favor de la tendencia) es la única que aprobó TODO: bloque viejo, examen ciego Y el pasado
lejano 2021-2024. Aquí se buscan más reglas de la MISMA idea con otros medidores de "cansancio en contra":
  RSI(2/3/4) extremo · Estocástico(5) extremo · Williams %R(10) extremo · N cierres seguidos en contra ·
  cierre fuera de la Bollinger(20,2) · IBS (cierre pegado al mínimo de la vela)
Tendencia: "triple" (EMA200 de 15m + diaria + 4H, como O1) o "diaria + 4H". Riesgo: SL 2 ATR · TP 3R (el de O1) o
SL 1,5 ATR · TP 2R. Mercados: Oro, Bitcoin, Ethereum, Solana, EUR/USD, con historia desde 2021.
PROTOCOLO (más duro que nunca), mercado por mercado:
  1. BLOQUE VIEJO (may-2024 → abr-2026): ≥ 60 % de las hermanas de la familia ganan en ese mercado
  2. ESTABILIDAD: la mejor hermana gana en ≥ 3 de 4 trozos del bloque viejo
  3. DOBLE EXAMEN, una sola vez: el EXAMEN CIEGO (abr-2026 → hoy) Y el PASADO LEJANO (2021 → abr-2024, nunca usado).
     Aprueba solo si gana en los dos.
Costes al doble. Gemela al azar. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15
import estudio_oro as eo
import estudio_todo_tendencia as tt
from estudio_tendencia import tend_diaria

CORTE = tt.CORTE
INICIO_VIEJO = pd.Timestamp("2024-05-01", tz="UTC")
LEJOS = pd.Timestamp("2021-01-01", tz="UTC")


def preparar(df, sp):
    M = e15.preparar(df, sp)
    td, t4 = tend_diaria(df), tt.tend_4h(df)
    dh = np.where(td == t4, td, 0)
    M["T_diaria + 4H"] = dh
    M["T_triple"] = np.where(dh == M["tend"], dh, 0)
    c, h, l, o = M["c"], M["h"], M["l"], M["o"]
    cs = pd.Series(c)
    delta = np.diff(c, prepend=c[0])
    for n in (2, 3, 4):
        up = pd.Series(np.maximum(delta, 0)).ewm(alpha=1 / n, adjust=False).mean()
        dn = pd.Series(np.maximum(-delta, 0)).ewm(alpha=1 / n, adjust=False).mean()
        M[f"rsi{n}"] = (100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50).to_numpy()
    hh, ll = pd.Series(h).rolling(5).max(), pd.Series(l).rolling(5).min()
    M["stoch"] = (100 * (cs - ll) / (hh - ll).replace(0, np.nan)).fillna(50).to_numpy()
    h10, l10 = pd.Series(h).rolling(10).max(), pd.Series(l).rolling(10).min()
    M["wr"] = (-100 * (h10 - cs) / (h10 - l10).replace(0, np.nan)).fillna(-50).to_numpy()
    baja, sube = (c < np.r_[c[0], c[:-1]]).astype(int), (c > np.r_[c[0], c[:-1]]).astype(int)
    M["rachas_b"] = pd.Series(baja).groupby((baja == 0).cumsum()).cumsum().to_numpy()
    M["rachas_s"] = pd.Series(sube).groupby((sube == 0).cumsum()).cumsum().to_numpy()
    m20, s20 = cs.rolling(20).mean(), cs.rolling(20).std()
    M["bb_lo"], M["bb_hi"] = (m20 - 2 * s20).to_numpy(), (m20 + 2 * s20).to_numpy()
    M["ibs"] = (c - l) / np.maximum(h - l, 1e-12)
    return M


def señal(M, fam, p):
    """+1 = cansancio bajista (comprar si la tendencia es alcista), −1 = al revés."""
    if fam.startswith("RSI"):
        n, u = p
        r = M[f"rsi{n}"]
        return np.where(r < u, 1, np.where(r > 100 - u, -1, 0))
    if fam == "Estocástico(5)":
        s = M["stoch"]
        return np.where(s < p, 1, np.where(s > 100 - p, -1, 0))
    if fam == "Williams %R(10)":
        w = M["wr"]
        return np.where(w < -100 + p, 1, np.where(w > -p, -1, 0))
    if fam == "Cierres seguidos en contra":
        return np.where(M["rachas_b"] >= p, 1, np.where(M["rachas_s"] >= p, -1, 0))
    if fam == "Fuera de la Bollinger":
        c = M["c"]
        return np.where(c < M["bb_lo"], 1, np.where(c > M["bb_hi"], -1, 0))
    i = M["ibs"]                                           # IBS
    return np.where(i < p, 1, np.where(i > 1 - p, -1, 0))


FAMS = {
    "RSI": [(2, 5), (2, 10), (3, 10), (3, 15), (4, 15), (4, 20)],
    "Estocástico(5)": [5, 10, 20],
    "Williams %R(10)": [5, 10],
    "Cierres seguidos en contra": [3, 4, 5],
    "Fuera de la Bollinger": [None],
    "IBS": [0.1, 0.2],
}
TENDS = ("triple", "diaria + 4H")
RIESGOS = ((2.0, 3.0), (1.5, 2.0))


def ops(M, fam, p, tn, rg):
    D = np.nan_to_num(señal(M, fam, p)).astype(int)
    T = M["T_" + tn]
    c, a = M["c"], M["atr"]
    slm, tpr = rg
    ent = [(i, int(D[i]), c[i] - D[i] * slm * a[i], c[i] + D[i] * slm * tpr * a[i], 96, None, None)
           for i in np.nonzero((D != 0) & (D == T))[0]]
    return e15.correr(M, ent)


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    import datos_fx
    import estudio_oro2 as o2
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    desde = pd.Timestamp("2020-10-01", tz="UTC")
    datos = {}
    for m, sym in (("Oro (XAU)", None), ("Bitcoin", None), ("Ethereum", None), ("Solana", "SOL/USDT")):
        if m.startswith("Oro"):
            df = o2.oro_largo(desde, log=lambda t: None)
        else:
            df = bd.velas_ccxt(sym or merc[m][2], "15m", desde=desde)
        if df is None or len(df) < 50000:
            continue
        sp = usu.get(m, (None, 0.0))[1] or (0.0004 * float(df.close.iloc[-1]) if sym else 0.3 if m.startswith("Oro") else 0.0)
        datos[m] = preparar(df, sp)
        print(f"  {m}: {len(df)} velas desde {df.index[0]:%Y-%m-%d}", flush=True)
    fx = datos_fx.fx_15m("EUR/USD", dias=2000, log=lambda t: print(t, flush=True))
    if fx is not None:
        datos["EUR/USD"] = preparar(fx, usu.get("EUR/USD", (None, 0.00012))[1])
        print(f"  EUR/USD: {len(fx)} velas desde {fx.index[0]:%Y-%m-%d}", flush=True)
    lejos = lambda o: [x for x in o if LEJOS <= x[0] < INICIO_VIEJO]
    viejo = lambda o: [x for x in o if INICIO_VIEJO <= x[0] < CORTE]
    nuevo = lambda o: [x for x in o if x[0] >= CORTE]
    lin = lambda o: e15.linea([("x",) + tuple(x) for x in o])
    finalistas = []
    print("\n━━━━━━━━ 🔁 HERMANAS DE O1 · COMPRAR EL CANSANCIO DENTRO DE LA TENDENCIA ━━━━━━━━")
    for fam, params in FAMS.items():
        print(f"\n━━━━ {fam} ━━━━")
        for m, M in datos.items():
            res = {(p, tn, rg): ops(M, fam, p, tn, rg) for p, tn, rg in itertools.product(params, TENDS, RIESGOS)}
            tab = [(np.mean([x[1] for x in viejo(o)]) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), k)
                   for k, o in res.items()]
            e_ = np.array([t[0] for t in tab])
            if not np.isfinite(e_).any():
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
    print(f"\n━━━━━━━━ 📝 DOBLE EXAMEN (una vez) · {len(finalistas)} finalistas · aprueba si gana en el examen ciego Y en el "
          "pasado lejano ━━━━━━━━")
    aprobadas = []
    for fam, m, k, o in finalistas:
        a, b = nuevo(o), lejos(o)
        ra = np.mean([x[1] for x in a]) if a else np.nan
        rb = np.mean([x[1] for x in b]) if b else np.nan
        ok = ra > 0 and rb > 0 and len(a) >= 20 and len(b) >= 30
        print(f"   {'🏆' if ok else '❌'} {fam} · {m} · {k}\n      viejo         {lin(viejo(o))}\n"
              f"      EXAMEN ciego  {lin(a)}\n      PASADO lejano {lin(b)}")
        if ok:
            aprobadas.append((fam, m, k))
    print(f"\n   🏆 APROBADAS (ganan en los 3 periodos): {len(aprobadas)}")
    for x in aprobadas:
        print(f"      {x}")


if __name__ == "__main__":
    main()
