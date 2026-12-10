# -*- coding: utf-8 -*-
"""
🔍 F6 EN TODOS LADOS (10-dic-2026, pedido del usuario: "busca esa misma regla con otros mercados, en 15 minutos y una
hora... busca, busca, sigue buscando"). F6 se eligió SOLO con BTC, Oro y ETH en 15m. Aquí:
  PARTE 1 · F6 TAL CUAL (sin tocar nada) en 15m en más mercados (más criptos por ccxt; divisas e índices solo tienen
            ~59 días de 15m en Yahoo: pocas operaciones). Para estos mercados TODA la historia es examen ciego.
  PARTE 2 · F6 TAL CUAL en 1H, con dos escaleras de pantallas:
            "B" ×4 (plan 4H · zona 2D · clima 4D/8D) y "C" (plan 4H · zona D · clima D/2D, el mismo clima que F6).
  PARTE 3 · BÚSQUEDA LIMPIA en 1H (el mismo método que encontró F6): 72 hermanas de F6 en cada escalera, se elige la
            mejor SOLO antes del 2026-03-01 y se examina UNA vez después. + las 10 mejores en el examen (¿meseta?).
Costes: spread del bróker (criptos nuevas: 0,04 % del precio) + slippage 0,10 ATR (el doble del torneo).
Gemela al azar en todo y Bonferroni. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import ballena_torneo as bt
import estudio_f4 as f4
import estudio_torneo as et

bt.ESCALERAS["C"] = dict(base="1h", tf="1h", plan="4h", zona="1D", clima=("1D", "2D"))
F6 = bt.F6
CORTE = pd.Timestamp("2026-03-01", tz="UTC")
CRIPTOS = ["SOL/USDT", "XRP/USDT", "BNB/USDT", "DOGE/USDT", "ADA/USDT", "AVAX/USDT", "LINK/USDT", "LTC/USDT",
           "DOT/USDT", "TRX/USDT", "BCH/USDT", "ATOM/USDT"]
VECINAS = list(itertools.product(["pine", "a favor", "no contra"], ["pine"], ["cualquier giro", "fuerte o envolvente"],
                                 ["tendencia"], [20, 30, 40], ["3R", "plan"], ["2ATR", "pine"]))


def cargar():
    import ballena_analista as ba
    import ballena_dorada as bd
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    lista = [(n, merc[n][1], merc[n][2], usu.get(n, (None, None))[1]) for n in ba.ESCANER_MERCADOS]
    lista += [(s.split("/")[0], None, s, None) for s in CRIPTOS]
    out = {}
    for nombre, yf_t, ex, sp in lista:
        d = {}
        try:
            if ex:
                d["1h"] = bd.velas_ccxt(ex, "1h", desde=ahora - pd.Timedelta(days=1100))
                d["15m"] = bd.velas_ccxt(ex, "15m", desde=ahora - pd.Timedelta(days=950))
            if yf_t and (d.get("1h") is None or len(d["1h"]) < 3000):
                d["1h"] = bd.velas_yf(yf_t, "1h", desde=ahora - pd.Timedelta(days=710))
            if yf_t and (d.get("15m") is None or len(d["15m"]) < 3000):
                d["15m"] = bd.velas_yf(yf_t, "15m", desde=ahora - pd.Timedelta(days=59))
        except Exception as e:  # noqa: BLE001
            print(f"! {nombre}: {e}", flush=True)
        d = {k: v[["open", "high", "low", "close"]].astype(float) for k, v in d.items() if v is not None and len(v) > 1500}
        if "1h" not in d:
            print(f"  {nombre}: sin datos", flush=True)
            continue
        if sp is None:
            sp = float(d["1h"].close.median()) * 0.0004
        out[nombre] = dict(d, sp=sp)
        print(f"  {nombre}: " + " · ".join(f"{k} {len(v)} velas desde {v.index[0]:%Y-%m-%d}" for k, v in d.items())
              + f" · spread {sp:.4g}", flush=True)
    return out


def tablas_de(datos, tf, esc):
    out = {}
    for n, D in datos.items():
        if tf not in D:
            continue
        db, h1 = D[tf], D["1h"]
        try:
            T = bt.tabla(db, h1, esc, None).dropna(subset=["p_ix", "z_atr"])
        except Exception as e:  # noqa: BLE001
            print(f"  ! tabla {n} {tf} {esc}: {e}", flush=True)
            continue
        T = T[T.index >= h1.index[0] + pd.Timedelta(days=(130 if esc != "B" else 450))]   # calentamiento del clima
        if len(T) > 300:
            out[n] = (T, db, D["sp"])
    return out


def parte_fija(titulo, tabs):
    print(f"\n================ {titulo} ================")
    todo = []
    for n, (T, db, sp) in tabs.items():
        o = f4.ops(T, db, sp, F6)
        todo += o
        print(f"   {n:<16} {f4.linea(o)}")
    print(f"   {'➡️ TODOS JUNTOS':<16} {f4.linea(todo)}")
    return todo


def main():
    datos = cargar()
    nuevos = [n for n in datos if n not in ("Bitcoin", "Oro (XAU)", "Ethereum")]

    t15 = tablas_de(datos, "15m", "A")
    largos = {n: v for n, v in t15.items() if len(v[0]) > 20000}
    cortos = {n: v for n, v in t15.items() if len(v[0]) <= 20000}
    print(f"\nBonferroni (partes 1 y 2): 4 grupos → p < {0.05 / 4:.4f}")
    a = parte_fija("PARTE 1a · F6 tal cual · 15m · mercados con historia larga (los nuevos = examen ciego entero)",
                   {n: v for n, v in largos.items() if n in nuevos})
    print("   (referencia, donde se eligió: " + f4.linea(sum((f4.ops(*v[:2], v[2], F6) for n, v in largos.items() if n not in nuevos), [])) + ")")
    parte_fija("PARTE 1b · F6 tal cual · 15m · ~59 días de Yahoo (divisas, índices, plata...) · pocas operaciones", cortos)

    t1 = {esc: tablas_de(datos, "1h", esc) for esc in ("B", "C")}
    for esc in ("B", "C"):
        E = bt.ESCALERAS[esc]
        parte_fija(f"PARTE 2 · F6 tal cual · 1H · escalera {esc} (plan {E['plan']} · zona {E['zona']} · clima {'/'.join(E['clima'])})", t1[esc])

    for esc in ("B", "C"):
        print(f"\n================ PARTE 3 · BÚSQUEDA LIMPIA 1H · escalera {esc} · {len(VECINAS)} hermanas · "
              f"elegir antes de {CORTE:%Y-%m-%d}, examen después ================")
        res = {}
        for v in VECINAS:
            o = []
            for n, (T, db, sp) in t1[esc].items():
                o += f4.ops(T, db, sp, v)
            res[v] = o
        fil = []
        for v, o in res.items():
            tr = f4.tramo(o, None, CORTE)
            if len(tr) >= 60:
                fil.append((np.mean([x[1] for x in tr]), len(tr), v))
        fil.sort(reverse=True)
        if not fil:
            print("   sin variantes con suficientes operaciones")
            continue
        print("   5 mejores en el ENTRENAMIENTO:")
        for m, nn, v in fil[:5]:
            print(f"      {str(v):<80} n={nn:<5} {m:+.3f}R")
        mejor = fil[0][2]
        print(f"   🏆 elegida: {mejor}")
        print(f"   📘 entrenamiento: {f4.linea(f4.tramo(res[mejor], None, CORTE))}")
        print(f"   📝 EXAMEN CIEGO:  {f4.linea(f4.tramo(res[mejor], CORTE, None))}")
        r10 = [np.mean([x[1] for x in f4.tramo(res[f[2]], CORTE, None)] or [np.nan]) for f in fil[:10]]
        print(f"   las 10 mejores del entrenamiento en el examen: media {np.nanmean(r10):+.3f}R · ganan {np.mean(np.array(r10) > 0) * 100:.0f}%")
        print("   la elegida, mercado por mercado (examen ciego):")
        for n, (T, db, sp) in t1[esc].items():
            o = f4.tramo(f4.ops(T, db, sp, mejor), CORTE, None)
            if o:
                print(f"      {n:<16} {f4.linea(o)}")


if __name__ == "__main__":
    main()
