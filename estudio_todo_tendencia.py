# -*- coding: utf-8 -*-
"""
📈 TODAS LAS ESTRATEGIAS, OBLIGADAS A IR A FAVOR DE LA TENDENCIA (pedido del usuario, 10-dic-2026: "haz la prueba con
todos con la tendencia").
Se toman TODAS las familias examinadas hasta hoy y a cada señal se le exige ir a favor de la tendencia:
  · 15m: ORB apertura · Asia barrido · PDH/PDL barrido · VWAP vuelta · Donchian · RSI2 · Squeeze
  · los 4 sistemas del usuario: Squeeze · Apertura NY · Barrido de liquidez · VWAP snapback
  · el profesor: CRT (bias diario + 4H + BOS) y Zonas de 4H + barrida
  · la cauchera de Kotegawa · las 6 velas japonesas
Cada hermana se prueba con:
  TENDENCIA  A) diaria: cierre de ayer vs EMA50 diaria y su pendiente (el "clima" de F6)
             B) diaria + 4H: además la vela de 4H cerrada sobre/bajo su EMA50 y la EMA50 a favor
  RIESGO     a) el original de la estrategia
             b) AMPLIO como F6: SL 2 ATR · TP 3R (6 ATR) · máximo 96 velas (el descubrimiento: el stop pegado lo comen
                las comisiones)
PROTOCOLO: Oro, Bitcoin, Ethereum y EUR/USD en 15m · costes al doble · BLOQUE VIEJO (→ abr-2026) · si menos del 60 %
de las hermanas de una familia gana, se descarta sin mirar el examen · si pasa: la mejor hermana y las 10 mejores UNA vez
en lo nuevo. Gemela al azar. No envía nada.
"""
import itertools

import numpy as np
import pandas as pd

import estudio_15m as e15
import estudio_4sistemas as e4
import estudio_crt_profe as crt
import estudio_velas as ev
import estudio_zonas as ez
from estudio_tendencia import tend_diaria

CORTE = pd.Timestamp("2026-04-01", tz="UTC")
MERCADOS = ("Oro (XAU)", "Bitcoin", "Ethereum")
TENDS = ("diaria", "diaria + 4H")
RIESGOS = ("original", "amplio (SL 2ATR · TP 3R)")


def tend_4h(df):
    H = df["close"].resample("4h").last().dropna()
    e = H.ewm(span=50, adjust=False).mean()
    t = np.where((H > e) & (e > e.shift(6)), 1, np.where((H < e) & (e < e.shift(6)), -1, 0))
    t = pd.Series(t, index=H.index).shift(1)                       # la vela de 4H ya cerrada
    return t.reindex(df.index.floor("4h")).fillna(0).to_numpy()


def preparar(df, sp):
    M = e4.preparar(df, sp)
    for extra in (crt.preparar(df, sp), ez.preparar(df, sp)):
        for k, v in extra.items():
            M.setdefault(k, v)
    ev.con_medias(M)
    td = tend_diaria(df)
    t4 = tend_4h(df)
    M["T_diaria"] = td
    M["T_diaria + 4H"] = np.where(td == t4, td, 0)
    M["ZZ"] = {w: ez.zonas(M, w) for w in (2, 3)}
    return M


def familias():
    F = {}
    for fam, (fn, grid) in e15.FAMILIAS.items():
        if fam.startswith("8"):
            continue
        F["15m · " + fam] = ((lambda M, v, fn=fn: fn(M, *v)), grid)
    for nom, (fn, _base, grid) in e4.SISTEMAS.items():
        F["usuario · " + nom] = ((lambda M, v, fn=fn: fn(M, *v)), grid)
    F["profesor · CRT"] = ((lambda M, v: crt.senales(M, *v)), crt.GRID)
    gz = [v for v in ez.GRID if v[1] == "ninguno"]
    F["profesor · ZONAS 4H + barrida"] = ((lambda M, v: ez.senales(M, M["ZZ"][v[2]], *v[:2], *v[3:])), gz)
    gb = [v for v in ev.BNF_GRID if v[3] == "sin filtro"]
    F["cauchera de Kotegawa"] = ((lambda M, v: ev.senales_bnf(M, *v)), gb)
    gv = [v for v in ev.GRID if v[0] == "sin filtro"]
    for p in ev.PATRONES:
        F["vela japonesa · " + p] = ((lambda M, v, p=p: ev.senales(M, M["PAT"][p], *v)), gv)
    return F


def filtrar(M, ent, tnom, riesgo):
    T = M["T_" + tnom]
    a, c = M["atr"], M["c"]
    out = []
    for i, d, sl, tp, maxb, sL, sC in ent:
        if T[i] != d:
            continue
        if riesgo != "original":
            sl, tp, maxb, sL, sC = c[i] - d * 2 * a[i], c[i] + d * 6 * a[i], 96, None, None
        out.append((i, d, sl, tp, maxb, sL, sC))
    out.sort(key=lambda x: x[0])
    return out


def main():
    import ballena_analista as ba
    import ballena_dorada as bd
    import datos_fx
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    ahora = pd.Timestamp.now(tz="UTC")
    datos = {}
    for m in MERCADOS:
        df = bd.velas_ccxt(merc[m][2], "15m", desde=ahora - pd.Timedelta(days=950))
        if df is not None and len(df) > 20000:
            datos[m] = preparar(df, usu.get(m, (None, 0.0))[1] or 0.0)
            print(f"  {m}: {len(df)} velas desde {df.index[0]:%Y-%m-%d}", flush=True)
    fx = datos_fx.fx_15m("EUR/USD", log=lambda t: print(t, flush=True))
    if fx is not None:
        datos["EUR/USD"] = preparar(fx, usu.get("EUR/USD", (None, 0.00012))[1])
    for M in datos.values():
        M["PAT"] = {p: ev.patron(M, p) for p in ev.PATRONES}
    viejo = lambda o: [x for x in o if x[1] < CORTE]
    nuevo = lambda o: [x for x in o if x[1] >= CORTE]
    resumen = []
    for fam, (gen, grid) in familias().items():
        res = {}
        for v in grid:
            ents = {m: gen(M, v) for m, M in datos.items()}
            for tn, rg in itertools.product(TENDS, RIESGOS):
                res[(v, tn, rg)] = [(m,) + x for m, M in datos.items() for x in e15.correr(M, filtrar(M, ents[m], tn, rg))]
        tabla = [(np.mean([x[2] for x in viejo(o)]) if len(viejo(o)) >= 30 else np.nan, len(viejo(o)), k)
                 for k, o in res.items()]
        exps = np.array([t[0] for t in tabla])
        if not np.isfinite(exps).any():
            print(f"\n   {fam}: pocas operaciones a favor de la tendencia")
            continue
        gana = np.nanmean(exps > 0) * 100
        tabla.sort(key=lambda t: -np.nan_to_num(t[0], nan=-9))
        print(f"\n━━━━ 📈 {fam} · a favor de la tendencia ━━━━")
        print(f"   {len(res)} hermanas · {np.isfinite(exps).sum()} con ≥30 ops · ganan en el bloque viejo {gana:.0f}% · "
              f"mediana {np.nanmedian(exps):+.3f}R")
        for tn, rg in itertools.product(TENDS, RIESGOS):
            e_ = np.array([t[0] for t in tabla if t[2][1] == tn and t[2][2] == rg])
            if np.isfinite(e_).any():
                print(f"      tendencia {tn:<12} · riesgo {rg:<25} ganan {np.nanmean(e_ > 0) * 100:3.0f}% · "
                      f"mediana {np.nanmedian(e_):+.3f}R")
        e0, n0, k0 = tabla[0]
        print(f"   mejor del viejo: {k0} n={n0} {e0:+.3f}R")
        for m in datos:
            em = [np.mean([x[2] for x in viejo(o) if x[0] == m] or [np.nan]) for o in res.values()]
            print(f"      {m:<12} hermanas que ganan: {np.nanmean(np.array(em) > 0) * 100:.0f}%")
        if gana < 60:
            print("   ❌ DESCARTADA antes del examen (menos del 60 % de hermanas gana).")
            resumen.append((fam, gana, None, None))
            continue
        te = nuevo(res[k0])
        print(f"   📝 EXAMEN CIEGO · mejor hermana: {e15.linea(te)}")
        for m in datos:
            print(f"         {m:<12} {e15.linea([x for x in te if x[0] == m])}")
        r10 = [np.mean([x[2] for x in nuevo(res[t[2]])] or [np.nan]) for t in tabla[:10]]
        print(f"   🏔️ las 10 mejores en el examen: media {np.nanmean(r10):+.3f}R · ganan {np.mean(np.array(r10) > 0) * 100:.0f}%")
        resumen.append((fam, gana, np.mean([x[2] for x in te]) if te else np.nan, np.nanmean(r10)))
    print("\n━━━━━━━━ 📋 RESUMEN · TODO A FAVOR DE LA TENDENCIA ━━━━━━━━")
    for fam, g, t, t10 in sorted(resumen, key=lambda x: -x[1]):
        estado = "descartada" if t is None else f"EXAMEN mejor {t:+.3f}R · 10 mejores {t10:+.3f}R"
        print(f"   {fam:<42} hermanas ganan {g:3.0f}% · {estado}")


if __name__ == "__main__":
    main()
