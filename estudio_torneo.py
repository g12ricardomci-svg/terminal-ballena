# -*- coding: utf-8 -*-
"""
🏆 BACKTEST DEL TORNEO (pedido del usuario, 10-dic-2026: "Back Testing" = no esperar semanas, correr el torneo YA con
la historia real). Las 9 reglas de ballena_torneo.py compiten con velas REALES, usando el MISMO código del torneo en vivo:
  - reglas 🧭 Fractal: bt.tabla(historia completa) + bt.senales_fractal (verificado: idénticas al laboratorio y al vivo).
  - reglas 🐋 Escáner: estudio_aviso.medir_serie (be.medir_como_tv vela a vela) + estudio_aviso.operaciones.
Como en vivo: una operación abierta por regla y mercado, 24 velas mínimas entre entradas, primero SL o TP (vela con
los dos = SL), máximo 96 velas, spread del bróker + slippage 0,05 ATR (×3 con velas agitadas).
Métricas de la guía de backtesting: expectativa, gana %, R:R real, profit factor, drawdown, peor racha, por régimen.
Contra el autoengaño: entrenamiento / EXAMEN CIEGO (desde el corte), GEMELA AL AZAR (misma vela, dirección a la suerte,
20.000 sorteos) con Bonferroni sobre las 9 reglas, y CORDURA en paseos al azar. No envía nada a Telegram.
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import ballena_torneo as bt
import estudio_aviso as ea

CORTE = {"1h": pd.Timestamp("2026-07-01", tz="UTC"), "15m": pd.Timestamp("2026-09-15", tz="UTC")}
RNG = np.random.default_rng(1210)
SORTEOS = 20000


def paseo(n, semilla, freq):
    g = np.random.default_rng(semilla)
    x = 1000 + np.cumsum(g.standard_normal(n * 60) * 2.4 / np.sqrt(60)).reshape(n, 60)
    idx = pd.date_range("2024-06-01", periods=n, freq=freq, tz="UTC")
    return pd.DataFrame({"open": x[:, 0], "high": x.max(1), "low": x.min(1), "close": x[:, -1]}, index=idx)


def simular(h, l, c, i, d, sl, tp, coste):
    """(R, vela de salida) entrando al cierre de i. None si sigue abierta al final de los datos."""
    r = abs(c[i] - sl)
    if not r > 0:
        return None
    fin = min(len(c), i + 1 + bt.MAX_VELAS)
    for j in range(i + 1, fin):
        if (l[j] <= sl) if d > 0 else (h[j] >= sl):
            return -1.0 - coste / r, j
        if (h[j] >= tp) if d > 0 else (l[j] <= tp):
            return abs(tp - c[i]) / r - coste / r, j
    if fin - i - 1 < bt.MAX_VELAS:
        return None
    return d * (c[fin - 1] - c[i]) / r - coste / r, fin - 1


def ops_fractal(R, db, h1, F, sp):
    """Operaciones de una regla fractal en toda la historia, con las reglas del torneo en vivo."""
    T = bt.tabla(db, h1, R["esc"], None).dropna(subset=["p_ix", "z_atr"])
    if len(T) < 50:
        return []
    pos, d, sl, tp, _ = bt.senales_fractal(T, R["v"])
    ii = db.index.get_indexer(T.index)
    h, l, c = (db[k].to_numpy(float) for k in ("high", "low", "close"))
    a = bt.atr_w(db)
    Fi = F.set_index("i") if F is not None and len(F) else None
    out, libre, ult = [], -1, -10 ** 9
    for k in pos:
        i = ii[k]
        if i <= libre or i - ult < bt.ESPERA:            # una abierta por regla y mercado · 24 velas entre entradas
            continue
        vol, modo = (float(Fi.vol.get(i, 1.0)), int(Fi.modo.get(i, 0))) if Fi is not None else (1.0, 0)
        coste = sp + bt.SLIP * a[i] * (3.0 if vol > 1.5 else 1.0)
        dd = int(d[k])
        s = simular(h, l, c, i, dd, sl[k], tp[k], coste)
        if s is None:
            continue
        # la gemela: MISMA vela y distancias, dirección contraria (el sorteo elige entre las dos)
        rr, rt = abs(c[i] - sl[k]), abs(tp[k] - c[i])
        s2 = simular(h, l, c, i, -dd, c[i] + dd * rr, c[i] - dd * rt, coste)
        out.append((db.index[i], s[0], ea.regimen(modo, vol), s[0] if s2 is None else s2[0]))
        libre, ult = s[1], i
    return out


def ops_escaner(R, df, F, sp):
    o = ea.operaciones(F, df, sp, R["v"])
    if not o:
        return []
    # gemela: dirección contraria en las mismas velas (ea.operaciones con dir_azar = -dir de cada operación)
    o_inv = {}
    for signo in (1, -1):
        for x in ea.operaciones(F, df, sp, R["v"], dir_azar=np.array([signo])):
            o_inv.setdefault(x[0], {})[signo] = x[1]
    out = []
    for t, r, reg in o:
        par = o_inv.get(t, {})
        otro = [v for v in par.values() if abs(v - r) > 1e-12]
        out.append((t, r, reg, otro[0] if otro else r))
    return out


def informe_p(ops):
    """Métricas + p-valor contra la gemela al azar (sorteo de dirección por operación)."""
    if not ops:
        return None, np.nan
    r = np.array([x[1] for x in ops])
    z = np.array([x[3] for x in ops])
    elige = RNG.random((SORTEOS, len(r))) < 0.5
    sims = np.where(elige, r, z).mean(1)
    return sims.mean(), (np.sum(sims >= r.mean()) + 1) / (SORTEOS + 1)


def _medir(args):
    nombre, tf, df = args
    return nombre, tf, ea.medir_serie(df)


def cargar():
    import ballena_analista as ba
    import ballena_dorada as bd
    import estudio_tabla as et
    from estudio_scalping import mercados_usuario
    usu = mercados_usuario()
    merc = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    datos = {}
    for nombre in ba.ESCANER_MERCADOS:
        yf_t, ex = merc[nombre][1], merc[nombre][2]
        sp = usu.get(nombre, (None, 0.0))[1] or 0.0
        try:
            h1 = bd.velas_ccxt(ex, "1h", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=900)) if ex else None
            if h1 is None or len(h1) < 3000:
                h1 = bd.velas_yf(yf_t, "1h", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=700))
            m15 = et.datos(yf_t, ex, "15m")
        except Exception as e:  # noqa: BLE001
            print(f"! {nombre}: {e}", flush=True)
            continue
        for tf, df in (("1h", h1), ("15m", m15)):
            if df is None or len(df) < ea.VENTANA + 300:
                print(f"  {nombre} {tf}: sin datos suficientes", flush=True)
                continue
            df = df[["open", "high", "low", "close"]].astype(float)
            print(f"  {nombre} {tf}: {len(df)} velas desde {df.index[0]:%Y-%m-%d} · spread {sp}", flush=True)
            datos[(nombre, tf)] = dict(df=df, sp=sp, ccxt=bool(ex))
    return datos


def main():
    datos = cargar()
    for s in range(1, 4):                                   # cordura: paseos al azar
        datos[(f"AZAR{s}", "1h")] = dict(df=paseo(9000, s, "1h"), sp=0.0, ccxt=True)
        datos[(f"AZAR{s}", "15m")] = dict(df=paseo(9000, 100 + s, "15min"), sp=0.0, ccxt=True)
    print(f"\nMidiendo el escáner vela a vela en {len(datos)} series (como el bot)...", flush=True)
    with ProcessPoolExecutor() as px:
        for nombre, tf, F in px.map(_medir, [(k[0], k[1], v["df"]) for k, v in datos.items()]):
            datos[(nombre, tf)]["F"] = F
            print(f"  medido {nombre} {tf}: {len(F)} velas", flush=True)

    todas = {}
    for clave, R in bt.REGLAS.items():
        tf = R.get("tf") or bt.ESCALERAS[R["esc"]]["tf"]
        for (nombre, tf_d), D in datos.items():
            if tf_d != tf:
                continue
            if R["tipo"] == "fractal" and R["esc"] == "A" and not D["ccxt"]:
                continue
            try:
                if R["tipo"] == "fractal":
                    h1 = datos.get((nombre, "1h"), {}).get("df")
                    if h1 is None:
                        continue
                    o = ops_fractal(R, D["df"], h1, D.get("F"), D["sp"])
                else:
                    if D.get("F") is None or D["F"].empty:
                        continue
                    o = ops_escaner(R, D["df"], D["F"], D["sp"])
            except Exception as e:  # noqa: BLE001
                print(f"  ! {clave} {nombre}: {e}", flush=True)
                continue
            todas.setdefault(clave, []).extend((nombre,) + x for x in o)

    n_reglas = len(bt.REGLAS)
    umbral = 0.05 / n_reglas
    print(f"\n================ 🏆 BACKTEST DEL TORNEO · {n_reglas} reglas · Bonferroni p < {umbral:.4f} ================")
    filas = []
    for clave, R in bt.REGLAS.items():
        tf = R.get("tf") or bt.ESCALERAS[R["esc"]]["tf"]
        corte = CORTE[tf]
        allo = todas.get(clave, [])
        real = [x[1:] for x in allo if not x[0].startswith("AZAR")]
        azar = [x[1:] for x in allo if x[0].startswith("AZAR")]
        tr = [x for x in real if x[0] < corte]
        te = [x for x in real if x[0] >= corte]
        print(f"\n━━ {clave} · {R['nom']} · {tf} · corte {corte:%Y-%m-%d}")
        print(ea.informe([x[:3] for x in tr], "📊 ENTRENAMIENTO: "))
        print(ea.informe([x[:3] for x in te], "📊 EXAMEN CIEGO:  "))
        print(ea.informe([x[:3] for x in real], "📊 TODO:          "))
        zt, pt = informe_p(te)
        za, pa = informe_p(real)
        if te:
            print(f"   🎲 gemela al azar en el examen: {zt:+.3f}R · p={pt:.4f}" + ("   ✅✅ PASA" if pt < umbral and np.mean([x[1] for x in te]) > 0 else "   ❌ no pasa"))
        if real:
            print(f"   🎲 gemela al azar en TODO:      {za:+.3f}R · p={pa:.4f}")
        print("   🌦️ examen ciego por régimen:")
        print(ea.por_regimen([x[:3] for x in te]))
        print("   🌦️ todo por régimen:")
        print(ea.por_regimen([x[:3] for x in real]))
        if azar:
            ra = np.array([x[1] for x in azar])
            print(f"   🧪 cordura (paseos al azar): n={len(ra)} · {ra.mean():+.3f}R")
        def m(o):
            if not o:
                return 0, np.nan, np.nan, np.nan
            r = np.array([x[1] for x in o])
            g, p_ = r[r > 0].sum(), -r[r <= 0].sum()
            return len(r), r.mean(), (r > 0).mean(), (g / p_ if p_ > 0 else np.inf)
        filas.append((clave, *m(tr), *m(te), pt, *m(real)[:2]))

    print("\n================ 🏆 RANKING (por expectativa en el EXAMEN CIEGO) ================")
    print(f"   {'regla':<5} {'train n':>7} {'train R':>8} {'test n':>7} {'test R':>8} {'gana%':>6} {'PF':>5} {'p azar':>7}  {'todo n':>6} {'todo R':>7}")
    for f in sorted(filas, key=lambda f: -(f[6] if f[6] == f[6] else -9)):
        print(f"   {f[0]:<5} {f[1]:>7} {f[2]:>+8.3f} {f[5]:>7} {f[6]:>+8.3f} {f[7] * 100 if f[7] == f[7] else 0:>5.0f}% {f[8]:>5.2f} {f[9]:>7.4f}  {f[10]:>6} {f[11]:>+7.3f}")
    print("\n(F2, F4, E3 y E4 se eligieron mirando el entrenamiento: para ellas solo vale el EXAMEN CIEGO.)")


if __name__ == "__main__":
    main()
