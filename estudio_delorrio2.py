# -*- coding: utf-8 -*-
"""
⚡ EXAMEN 2 DE DELORRIO: la versión de la clase "La Estrategia de Scalping Más Sencilla" (entrada SOLO en el 3er toque,
impulsos que rompen con cuerpo, invalidación por cuerpo más allá de la EMA50 o mecha en la EMA100), con datos reales.
(El examen 1, estudio_delorrio.py, midió la versión de la web con toques 1, 2 y 3.)
Reglas en delorrio.py (las mismas del bot y del Pine). Mercados: Bitcoin, Ethereum, Solana en 5m y 15m (desde 2021)
+ Oro en 15m. HERMANAS (6): TP 1,5R / 2R / 3R × sin filtro / solo a favor de la tendencia triple.
PROTOCOLO de siempre: bloque viejo (2024-05 → 2026-04) ≥ 60 % de hermanas ganando → la mejor gana en ≥ 3 de 4 trozos
→ EXAMEN CIEGO (≥ 2026-04) y PASADO LEJANO (2021 → 2024-05), una sola vez. Costes al doble. Gemela al azar.
No envía nada.
"""
import numpy as np
import pandas as pd

import delorrio as dl
import estudio_15m as e15
import estudio_retroceso as er

CORTE, INICIO_VIEJO, LEJOS = er.CORTE, er.INICIO_VIEJO, er.LEJOS
HERMANAS = [(tp, f) for tp in (1.5, 2.0, 3.0) for f in ("sin filtro", "a favor de la tendencia triple")]


def ops(M, sen, tp, f):
    ent = []
    for i, d, sl, _ in sen:
        if f.startswith("a favor") and M["T_triple"][i] != d:
            continue
        r = abs(M["c"][i] - sl)
        ent.append((i, d, sl, M["c"][i] + d * tp * r, 96, None, None))
    return [("m",) + tuple(x) for x in e15.correr(M, ent)]      # (mercado, t, R, R_gemela)


def media(o):
    return np.mean([x[2] for x in o]) if o else np.nan


def examinar(etq, df, sp, finalistas):
    M = er.preparar(df, sp)
    sen = dl.senales(df.open, df.high, df.low, df.close, 1.0)
    viejo = lambda o: [x for x in o if INICIO_VIEJO <= x[1] < CORTE]
    res = {k: ops(M, sen, *k) for k in HERMANAS}
    tab = [(media(viejo(o)) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), k) for k, o in res.items()]
    e_ = np.array([t[0] for t in tab])
    if not np.isfinite(e_).any():
        print(f"   {etq}: pocas operaciones ({len(sen)} señales)", flush=True)
        return
    gana = np.nanmean(e_ > 0) * 100
    tab.sort(key=lambda t: -np.nan_to_num(t[0], nan=-9))
    e0, n0, k0 = tab[0]
    linea = (f"   {'✅' if gana >= 60 else '  '} {etq:<22} hermanas ganan {gana:3.0f}% · mediana {np.nanmedian(e_):+.3f}R · "
             f"mejor {e0:+.3f}R n={n0} [TP {k0[0]}R · {k0[1]}]")
    for k in HERMANAS:
        linea += f"\n        TP {k[0]}R · {k[1]:<32} {e15.linea(viejo(res[k]))}"
    if gana >= 60:
        fr = pd.date_range(INICIO_VIEJO, CORTE, periods=5)
        tr = [media([x for x in res[k0] if a <= x[1] < b]) for a, b in zip(fr[:-1], fr[1:])]
        buenos = sum(1 for r in tr if r == r and r > 0)
        linea += f"\n        trozos {buenos}/4"
        if buenos >= 3:
            finalistas.append((etq, k0, res[k0]))
            linea += " → FINALISTA"
    print(linea, flush=True)


def main():
    import ballena_dorada as bd
    import estudio_oro2 as o2
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    desde = pd.Timestamp("2020-12-01", tz="UTC")
    fin = []
    print("━━━━━━━━ ⚡ DELORRIO · 3er toque EMA 30/50/100 · 6 hermanas ━━━━━━━━", flush=True)
    solo5 = "--5m" in __import__("sys").argv
    # 5m: la descarga tiene un tope (~400.000 velas) → se empieza en 2023-06 para cubrir el examen ciego (2026)
    desde5 = pd.Timestamp("2023-06-01", tz="UTC")
    for m, sym in (("Bitcoin", "BTC/USDT"), ("Ethereum", "ETH/USDT"), ("Solana", "SOL/USDT"), ("Oro", "PAXG/USDT")):
        for tf in (("5m",) if solo5 else ("5m", "15m")):
            if m == "Oro" and tf == "15m":
                continue
            df = bd.velas_ccxt(sym, tf, desde=desde5 if tf == "5m" else desde)
            if df is not None:
                print(f"   ({m} {tf}: velas de {df.index[0]:%Y-%m-%d} a {df.index[-1]:%Y-%m-%d})", flush=True)
            if df is None or len(df) < 50000:
                print(f"   {m} {tf}: sin datos", flush=True)
                continue
            sp = 0.3 if m == "Oro" else usu.get(m, (None, None))[1] or 0.0004 * float(df.close.iloc[-1])
            print(f"\n━━━━ {m} · {tf} · {len(df)} velas desde {df.index[0]:%Y-%m-%d} ━━━━", flush=True)
            try:
                examinar(f"{m} {tf}", df, sp, fin)
            except Exception as e:  # noqa: BLE001
                print(f"   error: {type(e).__name__}: {e}", flush=True)
    df = None if solo5 else o2.oro_largo(desde, log=lambda t: None)
    if df is not None and len(df) > 50000:
        print(f"\n━━━━ Oro · 15m · {len(df)} velas desde {df.index[0]:%Y-%m-%d} ━━━━", flush=True)
        examinar("Oro 15m", df, 0.3, fin)
    print(f"\n━━━━━━━━ 📝 EXAMEN (una vez) · {len(fin)} finalistas ━━━━━━━━", flush=True)
    for etq, k, o in fin:
        a = [x for x in o if x[1] >= CORTE]
        b = [x for x in o if LEJOS <= x[1] < INICIO_VIEJO]
        ok = media(a) > 0 and media(b) > 0 and len(a) >= 20 and len(b) >= 30
        print(f"   {'🏆' if ok else '❌'} {etq} · TP {k[0]}R · {k[1]}\n      EXAMEN ciego  {e15.linea(a)}\n"
              f"      PASADO lejano {e15.linea(b)}", flush=True)


if __name__ == "__main__":
    main()
