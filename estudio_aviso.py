# -*- coding: utf-8 -*-
"""
🔬 LABORATORIO DEL AVISO DEL BALLENA ESCÁNER (pedido del usuario, 10-dic-2026: "como un científico, prueba y error
millones de veces hasta encontrar lo que buscamos"). PRECIOS REALES, los 15 mercados del escáner, 1H y 15m.

Para CADA vela cerrada se mide el escáner EXACTAMENTE como el bot (be.medir_como_tv: escáner con la vela anterior,
precio y vela de giro con la que cierra). Después se prueban MUCHAS VARIANTES de las reglas (filtros, entrada, SL, TP)
y cada operación se sigue vela a vela: primero TP o SL (si una vela toca los dos = SL), máximo 96 velas. Resultado en R
(1R = lo que se arriesga), con el spread y el SLIPPAGE restados (0,05 ATR; 0,15 ATR con velas agitadas).
MÉTRICAS (guía de backtesting confiable, pedido del usuario): expectativa, win rate, R:R real, profit factor, drawdown
máximo, peor racha, y todo separado por RÉGIMEN (tendencia / rango / mixto × volatilidad alta / normal / baja).

REGLAS CONTRA EL AUTOENGAÑO (lo que separa a un científico de un apostador):
  - ENTRENAMIENTO = velas antes del 2026-07-01. Ahí se elige la mejor variante.
  - EXAMEN CIEGO = desde el 2026-07-01. La ganadora se mide UNA vez ahí, sin tocar nada.
  - CONTROL DEL AZAR: mismas velas de entrada, mismo SL/TP, dirección a la suerte (2.000 veces). Para pasar, la variante
    tiene que ganarle al azar con p < 0,05 / número de variantes probadas (Bonferroni).
  - CORDURA: todo se repite en PASEOS AL AZAR. Ahí ninguna variante debería ganar; si gana, el método está roto.
No envía nada a Telegram.
"""
import itertools
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import ballena_escaner as be

CORTE = pd.Timestamp("2026-07-01", tz="UTC")
VENTANA = be.N_ESC + be.N_BASE + 42 + 520          # lo que necesita medir_tv (+500 velas del techo/piso)
MAX_VELAS = 96
RNG = np.random.default_rng(1012)


# ─────────── 1) MEDIR cada vela como el bot
def medir_serie(df):
    """Una fila por vela cerrada i: el escáner medido como el bot en ese momento (sin mirar el futuro)."""
    filas = []
    for i in range(VENTANA, len(df)):
        try:
            x = be.medir_como_tv(df.iloc[i - VENTANA:i + 1])
        except Exception:  # noqa: BLE001
            x = None
        if not x:
            continue
        filas.append(dict(i=i, conf=be.confianza(x), riesgo=be.riesgo(x), votos=be.votos(x), modo=be.modo(x),
                          indice=be.indice(x), **{k: x[k] for k in ("close", "atr", "media50", "dist_m", "dir_t", "max50",
                                                                    "min50", "max20", "min20", "techo", "piso",
                                                                    "giro_up", "giro_dn", "panico", "vol")}))
    return pd.DataFrame(filas)


def _medir(args):
    nombre, tf, df = args
    return nombre, tf, medir_serie(df)


# ─────────── 2) VARIANTES de las reglas
def lado(F, conf_min, solo_verde, votos_reb=3):
    ok = (F.conf >= conf_min) & ((F.riesgo == 0) if solo_verde else (F.riesgo < 2))
    reb = ok & (F.votos >= votos_reb) & (F.modo == 1)
    ten = ok & (F.votos <= 4 - votos_reb) & (F.modo == -1) & (F.dir_t != 0)
    return np.where(reb, 1, np.where(ten, -1, 0))


def plan(F, ld, tp_modo, sl_modo):
    """Dirección, SL y TP para cada vela (NaN si no hay plan). tp_modo: 'bot' (media/zona/límite) | '1R' | '2R' | '3R'.
    sl_modo: 'bot' (extremo 20 velas, 1-3 ATR) | '1ATR' | '2ATR'."""
    c, a = F.close.to_numpy(), F.atr.to_numpy()
    dm = F.dist_m.to_numpy()
    d = np.where(ld == 1, np.where(np.abs(dm) < 0.5, 0, -np.sign(dm)), np.where(ld == -1, F.dir_t.to_numpy(), 0))
    ext_sl = np.where(d > 0, F.min20.to_numpy(), F.max20.to_numpy())
    if sl_modo == "bot":
        r = np.clip(np.abs(c - ext_sl) + 0.1 * a, a, 3 * a)
    else:
        r = a * (1.0 if sl_modo == "1ATR" else 2.0)
    sl = c - d * r
    if tp_modo == "bot":
        ext = np.where(d > 0, F.max50.to_numpy(), F.min50.to_numpy())
        z1 = np.where((ext - c) * d > 0.3 * a, ext, c + d * 2 * a)
        lim = np.where(d > 0, F.techo.to_numpy(), F.piso.to_numpy())
        tp_t = np.where((lim - z1) * d > 0, z1, lim)
        tp = np.where(ld == 1, F.media50.to_numpy(), tp_t)
        sin_rec = (ld == -1) & ((lim - c) * d < a)
        d = np.where(sin_rec, 0, d)
    else:
        tp = c + d * r * float(tp_modo[0])
    d = np.where((tp - c) * d > 0, d, 0)                 # TP del lado correcto
    return d.astype(int), sl, tp


def episodios(ld, d, giro_ok, espera=24):
    """Un aviso por episodio, con espera mínima (como el bot). Devuelve las posiciones de entrada."""
    ent, lado_ep, hecho, ult = [], 0, False, -10 ** 9
    for k in range(len(ld)):
        if ld[k] == 0:
            lado_ep, hecho = 0, False
            continue
        if ld[k] != lado_ep:
            lado_ep, hecho = ld[k], False
        if hecho or d[k] == 0 or not giro_ok[k] or k - ult < espera:
            continue
        hecho, ult = True, k
        ent.append(k)
    return np.array(ent, int)


def simular(h, l, c, i, d, sl, tp, sp):
    """Resultado en R de entrar al cierre de la vela i. Primero SL o TP (vela con los dos = SL). Spread restado."""
    r = abs(c[i] - sl)
    if not r > 0:
        return np.nan
    fin = min(len(c), i + 1 + MAX_VELAS)
    for j in range(i + 1, fin):
        if (l[j] <= sl) if d > 0 else (h[j] >= sl):
            return -1.0 - sp / r
        if (h[j] >= tp) if d > 0 else (l[j] <= tp):
            return abs(tp - c[i]) / r - sp / r
    if fin - i - 1 < MAX_VELAS:
        return np.nan                                     # todavía abierta: no cuenta
    return d * (c[fin - 1] - c[i]) / r - sp / r


VARIANTES = list(itertools.product(
    [2, 1],                    # confianza mínima (2 = 🟢 ALTA, la del bot)
    [True, False],             # solo riesgo verde (bot) / también amarillo
    [3, 4],                    # votos de rebote mínimos (3 = bot) / 4 de 4
    ["giro", "giro fuerte", "sin giro"],   # vela de giro (bot) / giro FUERTE (cierra arriba, con cuerpo) / entrar ya
    ["bot", "1R", "2R", "3R"],  # TP
    ["bot", "1ATR", "2ATR"],   # SL
    ["ambos", "rebote", "tendencia"],
))
BOT = (2, True, 3, "giro", "bot", "bot", "ambos")

# 🕯️ PATRONES DE VELAS (pedido del usuario, 10-dic-2026: "usa todo el material que tenemos"): la biblioteca de
# patrones del repo (12, en compra y en espejo para venta) + los 61 patrones japoneses de TA-Lib (bd.velas_japonesas).
NOMBRES_BIB = ["barrido + envolvente (la foto)", "envolvente clásica", "pin bar / martillo (rechazo)",
               "fakey (falsa ruptura de inside bar)", "ruptura de inside bar", "outside bar alcista",
               "2B de Sperandeo (falso nuevo mínimo)", "estrella de la mañana", "tres soldados blancos",
               "ruptura NR7 (compresión de Crabel)", "three line strike (envuelve 3 bajistas)",
               "mínimos iguales (matching low)"]
GATILLOS = (["giro sin japonesa en contra", "giro fuerte sin japonesa en contra", "japonesa a favor (TA-Lib)",
             "giro o cualquier patrón"] + ["patrón: " + n for n in NOMBRES_BIB])
VARIANTES += [(cm, True, 3, g, tp, "bot", cual) for g in GATILLOS for cm in (2, 1) for tp in ("bot", "2R")
              for cual in ("ambos", "rebote", "tendencia")]
_CACHE = {}


def velas_patron(df):
    """Máscaras por vela: compra/venta de cada patrón de la biblioteca y TA-Lib a favor/en contra."""
    k = id(df)
    if k not in _CACHE:
        import ballena_dorada as bd
        import biblioteca_patrones as bib
        d2 = df.assign(volume=1.0)
        pc, pv = bib.patrones(d2), bib.patrones(bib.espejo(d2))
        J = bd.velas_japonesas(d2)
        alc = (J > 0).any(1) if J is not None else np.zeros(len(df), bool)
        baj = (J < 0).any(1) if J is not None else np.zeros(len(df), bool)
        _CACHE[k] = dict(pc={n: pc[n][0] for n in NOMBRES_BIB}, pv={n: pv[n][0] for n in NOMBRES_BIB}, alc=alc, baj=baj)
    return _CACHE[k]


def operaciones(F, df, sp, v, dir_azar=None):
    conf_min, verde, vr, giro, tpm, slm, cual = v
    ld = lado(F, conf_min, verde, vr)
    if cual == "rebote":
        ld = np.where(ld == 1, 1, 0)
    elif cual == "tendencia":
        ld = np.where(ld == -1, -1, 0)
    d, sl, tp = plan(F, ld, tpm, slm)
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    o = df.open.to_numpy(float)
    ii = F.i.to_numpy()
    gok = np.where(d > 0, F.giro_up, np.where(d < 0, F.giro_dn, False)) if giro != "sin giro" else np.ones(len(F), bool)
    if giro == "giro fuerte":
        # 🕯️ calidad de la vela de giro (observación del usuario, 10-dic-2026: un doji con mecha larga es RECHAZO):
        # compra = cierra en el 40 % de arriba de la vela · venta = en el 40 % de abajo · y cuerpo >= 30 % del rango
        rng_ = np.maximum(h[ii] - l[ii], 1e-12)
        pos = (c[ii] - l[ii]) / rng_
        cuerpo = np.abs(c[ii] - o[ii]) / rng_
        fuerte = (cuerpo >= 0.3) & np.where(d > 0, pos >= 0.6, np.where(d < 0, pos <= 0.4, False))
        gok = gok & fuerte
    if giro not in ("giro", "giro fuerte", "sin giro"):
        P = velas_patron(df)
        gu, gd = F.giro_up.to_numpy(bool), F.giro_dn.to_numpy(bool)
        giro_b = np.where(d > 0, gu, np.where(d < 0, gd, False))
        en_contra = np.where(d > 0, P["baj"][ii], np.where(d < 0, P["alc"][ii], True))
        a_favor = np.where(d > 0, P["alc"][ii], np.where(d < 0, P["baj"][ii], False))
        rng_ = np.maximum(h[ii] - l[ii], 1e-12)
        pos, cuerpo = (c[ii] - l[ii]) / rng_, np.abs(c[ii] - o[ii]) / rng_
        fuerte = (cuerpo >= 0.3) & np.where(d > 0, pos >= 0.6, np.where(d < 0, pos <= 0.4, False))
        alguno_c = np.any([P["pc"][n][ii] for n in NOMBRES_BIB], axis=0)
        alguno_v = np.any([P["pv"][n][ii] for n in NOMBRES_BIB], axis=0)
        if giro == "giro sin japonesa en contra":
            gok = giro_b & ~en_contra
        elif giro == "giro fuerte sin japonesa en contra":
            gok = giro_b & fuerte & ~en_contra
        elif giro == "japonesa a favor (TA-Lib)":
            gok = a_favor
        elif giro == "giro o cualquier patrón":
            gok = giro_b | a_favor | np.where(d > 0, alguno_c, np.where(d < 0, alguno_v, False))
        else:
            n = giro[len("patrón: "):]
            gok = np.where(d > 0, P["pc"][n][ii], np.where(d < 0, P["pv"][n][ii], False))
    ent = episodios(ld, d, gok)
    atr_k, vol_k, modo_k = F.atr.to_numpy(), F.vol.to_numpy(), F.modo.to_numpy()
    out = []
    for k in ent:
        dd = d[k]
        if dir_azar is not None:                          # control del azar: misma vela, dirección a la suerte
            dd = dir_azar[len(out) % len(dir_azar)]
            r = abs(c[ii[k]] - sl[k])
            tp_k = c[ii[k]] + dd * abs(tp[k] - c[ii[k]])
            sl_k = c[ii[k]] - dd * r
        else:
            tp_k, sl_k = tp[k], sl[k]
        # 💸 SLIPPAGE (deslizamiento, ida y vuelta): 0,05 ATR normal · 0,15 ATR con velas agitadas (volatilidad > 1,5)
        slip = SLIP * atr_k[k] * (3.0 if vol_k[k] > 1.5 else 1.0)
        res = simular(h, l, c, ii[k], dd, sl_k, tp_k, sp + slip)
        if res == res:
            out.append((df.index[ii[k]], res, regimen(modo_k[k], vol_k[k])))
    return out


SLIP = 0.05


def regimen(m, vol):
    """🌦️ El tipo de mercado al entrar: carácter (tendencia / rango) y volatilidad (alta / normal / baja)."""
    car = "tendencia" if m == -1 else "rango (rebote)" if m == 1 else "mixto"
    vo = "vol. ALTA" if vol > 1.5 else "vol. BAJA" if vol < 0.7 else "vol. normal"
    return car + " · " + vo


def informe(ops, etq=""):
    """📊 Las métricas de un backtest confiable: expectativa, win rate, R:R, profit factor, drawdown y rachas."""
    if not ops:
        return f"   {etq}sin operaciones"
    ops = sorted(ops, key=lambda x: x[0])
    r = np.array([x[1] for x in ops])
    g, p_ = r[r > 0], r[r <= 0]
    pf = g.sum() / -p_.sum() if p_.sum() < 0 else float("inf")
    curva = np.cumsum(r)
    dd = float((np.maximum.accumulate(np.r_[0, curva]) - np.r_[0, curva]).max())
    racha, peor = 0, 0
    for x in r:
        racha = racha + 1 if x <= 0 else 0
        peor = max(peor, racha)
    rr = (g.mean() / -p_.mean()) if len(g) and len(p_) and p_.mean() < 0 else float("nan")
    return (f"   {etq}n={len(r)} · expectativa {r.mean():+.3f}R · gana {len(g) / len(r) * 100:.0f}% · "
            f"ganancia media {g.mean() if len(g) else 0:+.2f}R vs pérdida media {p_.mean() if len(p_) else 0:+.2f}R (R:R real 1:{rr:.2f}) · "
            f"profit factor {pf:.2f} · drawdown máx {dd:.1f}R · peor racha {peor} pérdidas seguidas · total {r.sum():+.1f}R")


def por_regimen(ops):
    out = []
    for reg in sorted({x[2] for x in ops}):
        sub = [x for x in ops if x[2] == reg]
        if len(sub) >= 10:
            r = np.array([x[1] for x in sub])
            g, p_ = r[r > 0].sum(), -r[r <= 0].sum()
            out.append(f"      {reg:<32} n={len(r):<5} expectativa {r.mean():+.3f}R · gana {(r > 0).mean() * 100:.0f}% · PF {g / p_ if p_ > 0 else float('inf'):.2f}")
    return "\n".join(out) if out else "      (muy pocas operaciones por régimen)"


def paseo_azar(n, semilla, pasos=60):
    g = np.random.default_rng(semilla)
    x = 1000 + np.cumsum(g.standard_normal(n * pasos) * 2.4 / np.sqrt(pasos)).reshape(n, pasos)
    idx = pd.date_range("2024-12-01", periods=n, freq="1h", tz="UTC")
    return pd.DataFrame({"open": x[:, 0], "high": x.max(1), "low": x.min(1), "close": x[:, -1]}, index=idx)


def resumen(ops):
    if not ops:
        return 0, np.nan, np.nan
    r = np.array([x[1] for x in ops])
    return len(r), r.mean(), (r > 0).mean()


def main():
    import estudio_tabla as et
    from estudio_scalping import mercados_usuario
    import ballena_analista as ba
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    tfs = sys.argv[1:] or ["1h", "15m"]
    tareas, datos = [], {}
    for nombre in ba.ESCANER_MERCADOS:
        yf_t, ex = merc[nombre][1], merc[nombre][2]
        sp = usu.get(nombre, (None, 0.0))[1] or 0.0
        for tf in tfs:
            try:
                df = et.datos(yf_t, ex, tf)
            except Exception as e:  # noqa: BLE001
                print(f"! {nombre} {tf}: {e}", flush=True)
                df = None
            if df is None or len(df) < VENTANA + 300:
                print(f"  {nombre} {tf}: sin datos suficientes", flush=True)
                continue
            df = df[["open", "high", "low", "close"]].astype(float)  # open: para la calidad de la vela
            print(f"  {nombre} {tf}: {len(df)} velas desde {df.index[0]:%Y-%m-%d} · spread {sp}", flush=True)
            datos[(nombre, tf)] = (df, sp)
            tareas.append((nombre, tf, df))
    for s in range(1, 7):                                  # cordura: paseos al azar (1H)
        df = paseo_azar(12000, s)
        datos[(f"AZAR{s}", "1h")] = (df, 0.0)
        tareas.append((f"AZAR{s}", "1h", df))

    print(f"\nMidiendo el escáner vela a vela en {len(tareas)} series (como el bot)...", flush=True)
    medidas = {}
    with ProcessPoolExecutor() as px:
        for nombre, tf, F in px.map(_medir, tareas):
            medidas[(nombre, tf)] = F
            print(f"  medido {nombre} {tf}: {len(F)} velas", flush=True)

    reales = [k for k in medidas if not k[0].startswith("AZAR")]
    azar_k = [k for k in medidas if k[0].startswith("AZAR")]

    def correr(v, claves, tramo):
        ops = []
        for k in claves:
            F = medidas[k]
            if F.empty:
                continue
            df, sp = datos[k]
            o = operaciones(F, df, sp, v)
            ops += [x for x in o if (x[0] < CORTE) == (tramo == "train")] if tramo else o
        return ops

    print(f"\n================ ENTRENAMIENTO (antes de {CORTE:%Y-%m-%d}) · {len(VARIANTES)} variantes ================",
          flush=True)
    tabla = []
    for v in VARIANTES:
        for tf in sorted({k[1] for k in reales}):
            ops = correr(v, [k for k in reales if k[1] == tf], "train")
            n, m, w = resumen(ops)
            tabla.append(dict(tf=tf, v=v, n=n, R=m, gana=w))
    T = pd.DataFrame(tabla)
    for tf in T.tf.unique():
        t = T[(T.tf == tf) & (T.n >= 40)].sort_values("R", ascending=False)
        print(f"\n--- {tf}: la regla ACTUAL del bot ---")
        print(T[(T.tf == tf) & (T.v == BOT)][["n", "R", "gana"]].round(3).to_string(index=False))
        print(f"--- {tf}: las 12 mejores variantes (mín. 40 operaciones) ---")
        print("   (conf_min, solo_verde, votos, giro, TP, SL, tipo)")
        for _, r in t.head(12).iterrows():
            print(f"   {str(r.v):<60} n={r.n:<5} R={r.R:+.3f}  gana {r.gana * 100:.0f}%")
        print(f"--- {tf}: las 5 peores ---")
        for _, r in t.tail(5).iterrows():
            print(f"   {str(r.v):<60} n={r.n:<5} R={r.R:+.3f}  gana {r.gana * 100:.0f}%")

    n_pruebas = len(VARIANTES) * T.tf.nunique()
    print(f"\n================ EXAMEN CIEGO (desde {CORTE:%Y-%m-%d}) de la mejor de cada TF y de la del bot ================")
    print(f"   Bonferroni: hay que ganarle al azar con p < {0.05 / n_pruebas:.6f} ({n_pruebas} pruebas)")
    for tf in T.tf.unique():
        t = T[(T.tf == tf) & (T.n >= 40)].sort_values("R", ascending=False)
        cand = [("MEJOR del entrenamiento", t.iloc[0].v)] if len(t) else []
        cand.append(("REGLA ACTUAL del bot", BOT))
        for etq, v in cand:
            claves = [k for k in reales if k[1] == tf]
            ops = correr(v, claves, "test")
            n, m, w = resumen(ops)
            if not n:
                print(f"   {tf} {etq}: sin operaciones en el examen")
                continue
            sims = []
            for _ in range(2000):
                o2 = []
                for k in claves:
                    F = medidas[k]
                    if F.empty:
                        continue
                    df, sp = datos[k]
                    da = RNG.choice([-1, 1], size=500)
                    o2 += [x for x in operaciones(F, df, sp, v, dir_azar=da) if x[0] >= CORTE]
                sims.append(np.mean([x[1] for x in o2]) if o2 else 0.0)
                if len(sims) >= 200 and n < 15:
                    break
            sims = np.array(sims)
            p = (np.sum(sims >= m) + 1) / (len(sims) + 1)
            ok = m > 0 and p < 0.05 / n_pruebas
            print(f"   {tf} {etq} {v}: n={n} · R medio {m:+.3f} · gana {w * 100:.0f}% · azar {sims.mean():+.3f} · p={p:.4f}"
                  + ("   ✅✅ PASA" if ok else "   ❌ no pasa"))
            print(informe(correr(v, claves, "train"), "📊 ENTRENAMIENTO: "))
            print(informe(ops, "📊 EXAMEN CIEGO:  "))
            print("   🌦️ examen ciego por RÉGIMEN (¿gana solo en algún tipo de mercado?):")
            print(por_regimen(ops))
            print("   🌦️ entrenamiento por RÉGIMEN:")
            print(por_regimen(correr(v, claves, "train")))

    print("\n================ CORDURA: PASEOS AL AZAR (aquí nada debería ganar) ================")
    za = []
    for v in VARIANTES:
        n, m, w = resumen(correr(v, azar_k, None))
        if n >= 40:
            za.append((m, n, v))
    za.sort(reverse=True)
    print(f"   regla del bot en el azar: n={resumen(correr(BOT, azar_k, None))[0]} R={resumen(correr(BOT, azar_k, None))[1]:+.3f}")
    print("   mejores 5 variantes en el AZAR (lo que da la pura suerte al elegir la mejor entre muchas):")
    for m, n, v in za[:5]:
        print(f"   {str(v):<60} n={n:<5} R={m:+.3f}")


if __name__ == "__main__":
    main()
