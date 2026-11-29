# -*- coding: utf-8 -*-
"""
¿LA COMPRA NECESITA OTRA TECNICA? - 6 formas de confirmar un giro, medidas en COMPRA y en VENTA (no envia nada)
  A) basica: piso de 30 velas + cierre sobre el ultimo maximo de la bajada (lo que hay hoy)
  B) desplazamiento: la vela que rompe tiene cuerpo >= 1 ATR (fuerza real)
  C) reprueba: despues de romper, entrar cuando el precio vuelve al nivel roto (orden limite) en <= 10 velas
  D) segundo piso mas alto (doble piso): tras romper, retrocede sin perder el piso y vuelve a romper el maximo
  E) spring (Wyckoff): la vela perfora el minimo anterior de 30 velas y CIERRA de vuelta encima con cuerpo alcista
  F) A + tendencia de fondo a favor (momentum de 30 dias del mismo lado)
SL bajo el piso (+0,1 ATR), TP 2R, maximo 30 velas, spread de Vantage. Resultado en R por operacion (comparable
entre mercados), juntando BTC, NASDAQ, Oro y Dow Jones en 5M, 15M y 1H, y por mitades del periodo.
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
from estudio_giros import MERC, DIAS

NV, RR = 30, 2.0


def espejo(df):
    return pd.DataFrame({"open": -df["open"], "high": -df["low"], "low": -df["high"], "close": -df["close"]},
                        index=df.index)


def resultado(h, l, c, t, e, sl, sp):
    r = e - sl
    if r <= 0 or t + NV >= len(c):
        return None
    H, L = h[t + 1:t + 1 + NV], l[t + 1:t + 1 + NV]
    fav, adv = np.maximum.accumulate(H - e) / r, np.maximum.accumulate(e - L) / r
    t_sl = int(np.argmax(adv >= 1)) if (adv >= 1).any() else 10 ** 6
    t_tp = int(np.argmax(fav >= RR)) if (fav >= RR).any() else 10 ** 6
    R = -1.0 if (t_sl < NV and t_sl <= t_tp) else RR if t_tp < NV else (c[t + NV] - e) / r
    return R - abs(sp) / r


def tecnicas(df, sp, mom):
    """Devuelve {tecnica: [R, ...]} para COMPRAS en df (para ventas se pasa el espejo)."""
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    a = bd.atr(df).to_numpy()
    n = len(c)
    out = {k: [] for k in "ABCDEF"}
    libre = {k: 0 for k in "ABCDEF"}

    def apuntar(k, t, e, sl):
        if t < libre[k]:
            return
        R = resultado(h, l, c, t, e, sl, sp)
        if R is not None:
            out[k].append(R)
            libre[k] = t + 1
    for j in range(30, n - 3):
        if l[j] != l[j - 30:j + 1].min() or l[j] != l[j - 3:j + 4].min():
            continue
        lh = h[j - 5:j].max()
        sl = l[j] - 0.1 * a[j]
        for t in range(j + 3, min(j + 16, n)):
            if l[t] < l[j]:
                break
            if c[t] > lh:
                apuntar("A", t, c[t], sl)
                if mom[t] > 0:
                    apuntar("F", t, c[t], sl)
                if c[t] - o[t] >= a[t]:
                    apuntar("B", t, c[t], sl)
                for u in range(t + 1, min(t + 11, n)):           # C: reprueba del nivel roto
                    if l[u] < l[j]:
                        break
                    if l[u] <= lh:
                        apuntar("C", u, lh, sl)
                        break
                piso2, ok = None, False                         # D: segundo piso mas alto y nueva ruptura
                for u in range(t + 1, min(t + 21, n)):
                    if l[u] < l[j]:
                        break
                    piso2 = l[u] if piso2 is None else min(piso2, l[u])
                    if piso2 is not None and piso2 > l[j] and u > t + 2 and c[u] > h[t]:
                        apuntar("D", u, c[u], piso2 - 0.1 * a[u])
                        break
                break
    for t in range(31, n):                                       # E: spring de Wyckoff
        prev = l[t - 30:t].min()
        if l[t] < prev and c[t] > prev and c[t] > o[t] and (c[t] - o[t]) >= 0.5 * a[t]:
            apuntar("E", t, c[t], l[t] - 0.1 * a[t])
    return out


NOMBRES = {"A": "A básica (lo de hoy)", "B": "B desplazamiento (cuerpo ≥ 1 ATR)", "C": "C reprueba del nivel roto",
           "D": "D segundo piso más alto", "E": "E spring de Wyckoff", "F": "F básica + tendencia de fondo a favor"}


def main():
    filas = []
    for nombre, (yf_t, ex, valor, sp) in MERC.items():
        for tf in ("5m", "15m", "1h"):
            desde = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=DIAS[tf])
            df = bd.velas_ccxt(ex, tf, desde=desde) if ex else None
            if df is None or len(df) < 500:
                df = bd.velas_yf(yf_t, tf, desde=desde)
            if df is None or len(df) < 500:
                continue
            df = bd.solo_cerradas(df, tf)
            d1 = df["close"].resample("1D").last().dropna()
            m = np.sign(d1 - d1.shift(30)).shift(1)
            pos = np.clip(m.index.searchsorted(df.index, side="right") - 1, 0, None)
            mom = np.nan_to_num(m.to_numpy()[pos])
            for lado, dfx, momx in (("COMPRA", df, mom), ("VENTA", espejo(df), -mom)):
                for k, rs in tecnicas(dfx, sp, momx).items():
                    if len(rs) >= 5:
                        mid = len(rs) // 2
                        filas.append({"lado": lado, "tec": k, "mtf": f"{nombre} {tf}", "n": len(rs),
                                      "suma": sum(rs), "m1": sum(rs[:mid]), "m2": sum(rs[mid:])})
            print(f"listo {nombre} {tf}", flush=True)
    t = pd.DataFrame(filas)
    print("\n===== RESULTADO POR TECNICA (R por operacion, TP 2R, juntando 4 mercados x 3 temporalidades) =====")
    for lado in ("COMPRA", "VENTA"):
        print(f"\n  {lado}")
        g = t[t["lado"] == lado].groupby("tec").agg(n=("n", "sum"), suma=("suma", "sum"), m1=("m1", "sum"),
                                                     m2=("m2", "sum"), pos=("suma", lambda x: int((x > 0).sum())),
                                                     total=("suma", "size"))
        for k, r in g.sort_values("suma", ascending=False).iterrows():
            marca = "✅" if r["m1"] > 0 and r["m2"] > 0 else "  "
            print(f"   {marca} {NOMBRES[k]:<40} {int(r['n']):>5} ops · {r['suma'] / r['n']:+.3f} R/op · total "
                  f"{r['suma']:+.1f}R · mitades {r['m1']:+.1f}/{r['m2']:+.1f}R · positiva en {int(r['pos'])}/"
                  f"{int(r['total'])} mercado-temporalidad")
    print("\n===== DONDE GANA CADA TECNICA DE COMPRA (>= 10 ops y positiva en las 2 mitades) =====")
    c = t[(t["lado"] == "COMPRA") & (t["n"] >= 10) & (t["m1"] > 0) & (t["m2"] > 0)].sort_values("suma", ascending=False)
    for _, r in c.iterrows():
        print(f"   {NOMBRES[r['tec']]:<40} {r['mtf']:<22} {int(r['n']):>4} ops · {r['suma'] / r['n']:+.2f} R/op · "
              f"mitades {r['m1']:+.1f}/{r['m2']:+.1f}R")


if __name__ == "__main__":
    main()
