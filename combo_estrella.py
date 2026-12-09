# -*- coding: utf-8 -*-
"""
⭐ COMBO de la jefa (salio de la busqueda de millones de reglas y paso el examen con datos de 2026).
Regla (grafico de 1H): vela que abre entre las 20:00 y las 23:59 UTC con la LECTURA de tendencias (1S/1D/4H, momentum
y estiramiento) y la REVERSION apuntando al MISMO lado. Plan: TP 2 ATR, SL 1 ATR y cierre a las 16 velas.
Examen 2026 (ene-jun | jul-hoy): Dow +0,31R | +0,45R · S&P +0,39R | +0,38R · NASDAQ +0,45R | +0,14R · Oro +0,12R | +0,12R.
Va aparte de las operaciones normales de la jefa y lleva su propio marcador.

Mejoras de la segunda ronda (examen 2026, estudio_combo2.py):
  - Russell 2000 como quinto mercado (gano en 2025, 2026-1 y 2026-2).
  - No opera los 2 ultimos dias del mes (en 2026-1 solo gano el 20 %).
  - Nota de la IA (LightGBM regularizado que se re-entrena solo cada dia con el ultimo ano; estudio_combo3.py)
    + consenso entre mercados: ⭐⭐⭐ ALTA = nota en la mitad de arriba Y el COMBO sale en 2 mercados mas a la vez
    (examen 2026 con re-entreno: 60 % / 59 % ganadas, +0,65R / +0,64R por operacion).
  - Tamano segun la nota: 0,5x (tercio bajo) · 1x · 1,5x (tercio alto): mas ganancia y menos caida que siempre igual.
  - 🚦 Semaforo de 6 sensores (Bitcoin, miedo cripto, credito, VVIX, ETH/BTC; sensores_combo.py): solo entra con 3 o
    mas puntos. Examen con precios reales: +0,30R | +0,46R | +0,34R por operacion frente a ~0R cuando hay menos de 3.
"""
import time

import numpy as np
import pandas as pd

import ballena_dorada as bd
import sensores_combo as sc
import sensores_intradia as si
import estudio_tabla as et

MERCADOS_COMBO = ("NASDAQ 100", "Dow Jones (US30)", "S&P 500", "Oro (XAU)", "Russell 2000")
HORA_DESDE = 20
TP_ATR, SL_ATR, VELAS = 2.0, 1.0, 16
# SALIDA QUE PERSIGUE (estudio_combo4, precios reales): tras ir +1 ATR a favor el SL sigue al precio a 1 ATR del
# mejor punto (nunca por debajo de la entrada), sin techo, hasta 32 velas. Acierto 56 % / 56 % / 57 % (2025 / 2026-1 /
# 2026-2) frente a 45-47 % con TP fijo, ganando lo mismo por operacion. La jefa vigila cada vela y avisa al mover el SL.
TRAIL_ATR, VELAS_TRAIL = 1.0, 32
DIAS_FIN_MES = 2          # no opera si quedan 2 dias o menos para acabar el mes
_DIARIO = {}
ULTIMO = {}               # datos de la ultima senal (para la nota de la IA)
_IA = {}                  # el modelo vive en memoria del proceso y se re-entrena cada dia
_MACRO = {}


def fin_de_mes(t):
    t = pd.Timestamp(t)
    return t.days_in_month - t.day <= DIAS_FIN_MES


def _sup(h1, d1):
    return [et._rs(d1, "W-MON"), d1, et._rs(h1, "4h")]


def _resultado(o, h, l, c, a, i, d, sp):
    """R de una operacion COMBO (TP 2, SL 1, 16 velas) con el spread."""
    riesgo = SL_ATR * a[i]
    stop, meta = c[i] - d * riesgo, c[i] + d * TP_ATR * a[i]
    for k in range(i + 1, i + VELAS + 1):
        if (l[k] <= stop) if d > 0 else (h[k] >= stop):
            return -1.0 - sp / riesgo
        if (h[k] >= meta) if d > 0 else (l[k] <= meta):
            return TP_ATR / SL_ATR - sp / riesgo
    return d * (c[i + VELAS] - c[i]) / riesgo - sp / riesgo


def macro():
    """VIX, dolar y bono a 10 anos (diario), una vez cada 6 horas."""
    if not _MACRO or time.time() - _MACRO.get("t", 0) > 6 * 3600:
        import estudio_combo2 as c2
        _MACRO.clear()
        _MACRO.update(t=time.time(), m=c2.macro_diario())
    return _MACRO["m"]


def tabla_rasgos(nombre, h1, cas, raw, a, mac):
    """Los mismos datos que paso el examen de 2026 (estudio_combo3: tendencias, reversion, macro, volumen, ayer...)."""
    import estudio_combo2 as c2
    import estudio_combo3 as c3
    x = {"df": h1, "cas": cas, "raw": raw, "a": np.asarray(a, float)}
    c2.extras(x, mac)
    F = c3.por_vela({nombre: x}, nombre)
    F["es oro"] = float(nombre == "Oro (XAU)")
    return F


def columnas(F):
    return [c for c in F.columns if not (c[0] == "v" and c[1:].isdigit())]


def fila(F, i, d, consenso):
    import estudio_combo3 as c3
    g = c3.dirigir(F.iloc[[i]], d)
    return np.r_[np.nan_to_num(g[columnas(F)].to_numpy(float)[0]), float(consenso)]


def fabrica():
    """LightGBM regularizado (el mejor del examen 2026); si no esta instalado, regresion logistica."""
    try:
        import lightgbm as lgb
        return lgb.LGBMClassifier(n_estimators=250, learning_rate=0.03, num_leaves=7, min_child_samples=40,
                                  subsample=0.8, subsample_freq=1, colsample_bytree=0.6, reg_lambda=5.0, verbose=-1,
                                  random_state=7), "LightGBM"
    except Exception:
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        return make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=2000)), "logística"


def entrenar(series, mac=None):
    """Re-entrena la IA con el historial de 1H de cada mercado: {nombre: (h1, d1, spread)} -> modelo o None."""
    mac = {} if mac is None else mac
    base, info = {}, {}
    for nombre, (h1, d1, sp) in series.items():
        if h1 is None or d1 is None or len(h1) < 600 or len(d1) < 60:
            continue
        cas, _f, a = et.casillas(h1, _sup(h1, d1))
        raw = {k: np.asarray(v, float) for k, v in et.CRUDO.items()}
        lec, rev = cas["Lectura (score)"].to_numpy(), cas["Reversión (▲ vs ▼)"].to_numpy()
        s = np.where((h1.index.hour >= 19) & (lec != 0) & (lec == rev), lec, 0)
        base[nombre] = pd.Series(s, h1.index)
        info[nombre] = (h1, tabla_rasgos(nombre, h1, cas, raw, a, mac), np.asarray(a, float), sp)
    if not base:
        return None
    tabla = pd.DataFrame(base).fillna(0)
    X, Y = [], []
    for nombre, (h1, F, a, sp) in info.items():
        o, h, l, c = (h1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        otros = tabla.drop(columns=[nombre]).reindex(h1.index).fillna(0).to_numpy()
        s = base[nombre].to_numpy()
        libre = 0
        for i in np.nonzero((h1.index.hour >= HORA_DESDE) & (s != 0))[0]:
            if i < max(libre, 300) or i + VELAS >= len(h1) or not a[i] > 0 or fin_de_mes(h1.index[i]):
                continue
            d = int(s[i])
            libre = i + VELAS
            cons = float((otros[i] == d).sum()) if otros.size else 0.0
            X.append(fila(F, i, d, cons))
            Y.append(float(_resultado(o, h, l, c, a, i, d, sp) > 0))
    if len(X) < 80:
        return None
    X, Y = np.array(X), np.array(Y)
    mod, tipo = fabrica()
    mod.fit(X, Y)
    p = mod.predict_proba(X)[:, 1]
    q33, q50, q67 = np.percentile(p, [33, 50, 67])
    return {"mod": mod, "tipo": tipo, "q33": float(q33), "q50": float(q50), "q67": float(q67), "n": int(len(Y)),
            "gana": float(Y.mean()), "t": time.time()}


def nota(modelo, f):
    if not modelo or modelo.get("mod") is None or f is None:
        return None
    return float(modelo["mod"].predict_proba(np.asarray(f, float)[None, :])[:, 1][0])


def grado(p, consenso, modelo):
    """(estrellas, multiplicador del tamano, texto)."""
    alta = p is not None and p >= modelo["q50"]
    if alta and consenso >= 2:
        g = "⭐⭐⭐ ALTA"
    elif alta or consenso >= 2:
        g = "⭐⭐ BUENA"
    else:
        g = "⭐ NORMAL"
    if p is None:
        return g, 1.0, f"{g} · consenso: {consenso} mercado(s) más (IA aún sin entrenar)"
    x = 1.5 if p >= modelo["q67"] else 1.0 if p >= modelo["q33"] else 0.5
    return g, x, (f"{g} · nota de la IA ({modelo.get('tipo', 'IA')}) {100 * p:.0f}% "
                  f"(su media {100 * modelo['gana']:.0f}%) · "
                  f"consenso: {consenso} mercado(s) más · tamaño {x:g}×".replace(".", ","))


def diario(yf_t, dias=3000):
    """Velas diarias largas (para la tendencia semanal y el momentum), una vez cada 6 horas."""
    v = _DIARIO.get(yf_t)
    if v is None or time.time() - v[0] > 6 * 3600:
        d = bd.velas_yf(yf_t, "1d", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=dias))
        if d is not None and len(d):
            _DIARIO[yf_t] = v = (time.time(), d)
    return v[1] if v else None


def senal(h1, d1):
    """(direccion, cierre, ATR) de la ULTIMA vela cerrada de 1H; direccion 0 si no hay COMBO."""
    if h1 is None or d1 is None or len(h1) < 300 or len(d1) < 60:
        return 0, None, None
    ULTIMO.clear()
    cas, _f, a = et.casillas(h1, _sup(h1, d1))
    lec = float(cas["Lectura (score)"].iloc[-1])
    rev = float(cas["Reversión (▲ vs ▼)"].iloc[-1])
    c, at = float(h1["close"].iloc[-1]), float(a[-1])
    print(f"  ⭐ COMBO vela {h1.index[-1]:%Y-%m-%d %H:%M}Z · Lectura {lec:+.0f} · Reversión {rev:+.0f}"
          f" · {'ENTRA' if h1.index[-1].hour >= HORA_DESDE and lec != 0 and lec == rev else 'espera'}", flush=True)
    if h1.index[-1].hour < HORA_DESDE or lec == 0 or lec != rev or not at > 0:
        return 0, c, at
    if fin_de_mes(h1.index[-1]):
        print("  ⭐ COMBO: fin de mes, no opera (en 2026 perdía esos días)", flush=True)
        return 0, c, at
    raw = {k: np.asarray(v, float) for k, v in et.CRUDO.items()}
    ULTIMO.update(cas=cas, raw=raw, a=np.asarray(a, float), h1=h1)
    return int(lec), c, at


def _flecha_tf(df):
    """Lo que dice el grafico en esa temporalidad: precio sobre/bajo la EMA 50 y la EMA 20 subiendo/bajando."""
    if df is None or len(df) < 60:
        return 0
    c = df["close"].astype(float)
    e20, e50 = c.ewm(span=20, adjust=False).mean(), c.ewm(span=50, adjust=False).mean()
    arriba, sube = c.iloc[-1] > e50.iloc[-1], e20.iloc[-1] > e20.iloc[-4]
    return 1 if arriba and sube else -1 if not arriba and not sube else 0


def mil_ojos(clave, h1, d1, d, ahora=None):
    """👁️ Las 6 temporalidades a la vez (5m, 15m, 1H, 4H, 1D, 1S). Solo informa: no cambia la decision."""
    tfs = {}
    for tf in ("5m", "15m"):
        try:
            tfs[tf] = bd.solo_cerradas(bd.historial(clave, tf), tf, ahora)
        except Exception:
            tfs[tf] = None
    tfs.update({"1H": h1, "4H": et._rs(h1, "4h") if h1 is not None else None, "1D": d1,
                "1S": et._rs(d1, "W-MON") if d1 is not None else None})
    marcas = {tf: _flecha_tf(df) for tf, df in tfs.items()}
    fav = sum(1 for v in marcas.values() if v == d)
    txt = " · ".join(f"{tf} {'▲' if v > 0 else '▼' if v < 0 else '↔'}" for tf, v in marcas.items())
    return f"👁️ Mil ojos: {txt} ({fav} de 6 a favor)"


def plan(d, c, at):
    return {"dir": d, "entrada": c, "sl": c - d * SL_ATR * at, "tp": c + d * TP_ATR * at, "atr": at}


def seguir(op, h1):
    """Revisa las velas de 1H cerradas despues de la entrada. Devuelve ('tp'|'sl'|'persigue'|'expira', R) o
    (None, None) si sigue viva; con la salida que persigue actualiza op['sl'] (el stop de ahora)."""
    t0 = pd.Timestamp(op["t_vela"])
    nuevas = h1[h1.index > t0]
    d, e, at = op["dir"], op["entrada"], op["atr"]
    if not op.get("persigue"):                      # operaciones abiertas antes del cambio: TP fijo
        for i, (_, v) in enumerate(nuevas.iterrows(), 1):
            if (v["low"] <= op["sl"]) if d > 0 else (v["high"] >= op["sl"]):
                return "sl", -SL_ATR
            if (v["high"] >= op["tp"]) if d > 0 else (v["low"] <= op["tp"]):
                return "tp", TP_ATR
            if i >= VELAS:
                return "expira", d * (float(v["close"]) - e) / at
        return None, None
    stop, mejor, activo = op.get("sl0", op["sl"]), e, False
    for i, (_, v) in enumerate(nuevas.iterrows(), 1):
        if (v["low"] <= stop) if d > 0 else (v["high"] >= stop):
            r = d * (stop - e) / at
            return ("persigue" if r >= 0 else "sl"), r
        mejor = max(mejor, float(v["high"])) if d > 0 else min(mejor, float(v["low"]))
        if d * (mejor - e) >= at:
            activo = True
        if activo:
            nuevo = mejor - d * TRAIL_ATR * at
            stop = max(stop, nuevo, e) if d > 0 else min(stop, nuevo, e)
        if i >= VELAS_TRAIL:
            return "expira", d * (float(v["close"]) - e) / at
    op["sl"] = float(stop)
    return None, None


def marcador(mem):
    s = mem.d.get("combo_stats") or {}
    n = s.get("n", 0)
    return f"⭐ Marcador del COMBO: {n} ops · gana {100 * s.get('g', 0) / n:.0f}% · {s.get('r', 0.0) / n:+.2f}R por op" if n else ""


def modelo_del_dia(mercados, registrar, ahora=None):
    """La IA se re-entrena sola una vez al dia con el ultimo ano de 1H de los mercados del COMBO."""
    m = _IA.get("m")
    if _IA.get("t") and time.time() - _IA["t"] < 24 * 3600:
        return m
    _IA["t"] = time.time() - (0 if m is None else 23 * 3600)     # si falla, reintenta en 1 hora
    series = {}
    for nombre in MERCADOS_COMBO:
        if nombre not in mercados:
            continue
        try:
            clave = registrar(nombre)
            h1 = bd.solo_cerradas(bd.historial(clave, "1h"), "1h", ahora)
            sp = float((bd.MERCADOS.get(clave) or {}).get("spread", 0.0))
            series[nombre] = (h1, diario(mercados[nombre][1]), sp)
        except Exception as e:
            print(f"  ! IA COMBO {nombre}: {e}", flush=True)
    if not any(v[0] is not None and len(v[0]) >= 600 for v in series.values()):
        return m
    try:
        nuevo = entrenar(series, macro())
    except Exception as e:
        print(f"  ! IA COMBO entrenar: {e}", flush=True)
        nuevo = None
    if nuevo:
        _IA.update(m=nuevo, t=time.time())
        print(f"  ⭐ IA del COMBO ({nuevo['tipo']}) re-entrenada: {nuevo['n']} operaciones · gana "
              f"{100 * nuevo['gana']:.0f}%", flush=True)
        return nuevo
    return m


def ronda_combo(mem, enviar, mandar=True, ahora=None, registrar=None, mercados=None, valor_001=None, sin_capital=None,
                lotes_para=None, capital=None):
    """Una pasada: sigue los COMBO abiertos y busca uno nuevo al cerrar cada vela de 1H."""
    est = mem.d.setdefault("combo", {})
    ult = mem.d.setdefault("combo_ult", {})
    sen = mem.d.setdefault("combo_sen", {})       # ultima senal de cada mercado (para el consenso)
    cap = capital if capital else mem.d.get("capital", 10.0)
    modelo = None
    n_env = 0
    for nombre in MERCADOS_COMBO:
        if nombre not in mercados:
            continue
        ref, yf_t, _ex, fam = mercados[nombre]
        if not bd.mercado_abierto(fam, ahora) and nombre not in est:
            continue
        try:
            clave = registrar(nombre)
            h1 = bd.solo_cerradas(bd.historial(clave, "1h"), "1h", ahora)
            if h1 is None or h1.empty:
                continue
            op = est.get(nombre)
            if op:
                antes = op.get("sl_avisado", op.get("sl0", op["sl"]))
                res, r = seguir(op, h1)
                if not res and op.get("persigue") and abs(op["sl"] - antes) >= 0.25 * op["atr"]:
                    asegura = op["dir"] * (op["sl"] - op["entrada"]) / op["atr"]
                    enviar(f"⭐ COMBO · 🔒 MUEVE TU SL · {'COMPRA' if op['dir'] > 0 else 'VENTA'} {nombre} (1H)\n"
                           f"Nuevo SL {bd.fmt(op['sl'])} (antes {bd.fmt(antes)}) · ya aseguras {asegura:+.2f}R "
                           f"(≈ {asegura * op['atr'] * valor_001(nombre):+.2f} $ con 0,01 lotes)\n"
                           f"El precio va a tu favor: el SL lo persigue a 1 ATR del mejor punto.", mandar)
                    op["sl_avisado"] = op["sl"]
                    n_env += 1
                if res:
                    s = mem.d.setdefault("combo_stats", {"n": 0, "g": 0, "r": 0.0})
                    s["n"], s["g"], s["r"] = s["n"] + 1, s["g"] + (r > 0), round(s["r"] + r, 3)
                    usd = r * op["atr"] * valor_001(nombre)
                    txt = {"tp": "✅ LLEGÓ AL TP", "sl": "🛑 TOCÓ EL SL", "persigue": "✅ CERRADA CON GANANCIA (SL que persigue)",
                           "expira": f"⌛ {VELAS_TRAIL if op.get('persigue') else VELAS} horas cumplidas: ciérrala"}[res]
                    enviar(f"⭐ COMBO · {txt} · {'COMPRA' if op['dir'] > 0 else 'VENTA'} {nombre} (1H)\n"
                           f"Entrada {bd.fmt(op['entrada'])} · SL final {bd.fmt(op['sl'])}\n"
                           f"Resultado {r:+.2f}R (≈ {usd:+.2f} $ con 0,01 lotes)\n{marcador(mem)}", mandar)
                    est.pop(nombre, None)
                    n_env += 1
                mem.guardar()
                continue
            t_ult = str(h1.index[-1])
            if ult.get(nombre) == t_ult:
                continue
            ult[nombre] = t_ult
            print(f"  ⭐ COMBO {nombre}:", flush=True)
            d, c, at = senal(h1, diario(yf_t))
            if d == 0:
                continue
            sen[nombre] = [t_ult, d]
            try:
                pts, _n, luz = sc.semaforo(d, nombre, h1.index[-1])   # mismo dia que en el examen (hora de la vela)
            except Exception as e:
                print(f"  ! semáforo {nombre}: {e}", flush=True)
                pts, luz = None, ""
            try:
                _pa, luz2 = sc.adaptado(d, nombre, h1.index[-1])
            except Exception as e:
                print(f"  ! sensores adaptados {nombre}: {e}", flush=True)
                luz2 = ""
            try:
                _pi, _ni, luz3 = si.lectura(h1, d, bd.atr(h1).to_numpy())
            except Exception as e:
                print(f"  ! sensores intradía {nombre}: {e}", flush=True)
                luz3 = ""
            frena = pts is not None and pts < sc.MINIMO     # pedido de Riki: avisar IGUAL, con el semaforo a la vista
            if frena:
                print(f"  ⭐ COMBO {nombre}: {luz} → aviso igual, con lote mínimo", flush=True)
            cons = sum(1 for k, v in sen.items() if k != nombre and v[0] == t_ult and v[1] == d)
            if modelo is None:
                modelo = modelo_del_dia(mercados, registrar, ahora) or {}
            f = None
            if ULTIMO and modelo.get("mod") is not None:
                try:
                    F = tabla_rasgos(nombre, ULTIMO["h1"], ULTIMO["cas"], ULTIMO["raw"], ULTIMO["a"], macro())
                    f = fila(F, len(F) - 1, d, cons)
                except Exception as e:
                    print(f"  ! IA COMBO nota {nombre}: {e}", flush=True)
            pr = nota(modelo, f)
            g, mult, gtxt = grado(pr, cons, modelo or {"q50": 1, "q33": 1, "q67": 1, "gana": 0})
            p = plan(d, c, at)
            try:
                ojos = mil_ojos(clave, h1, diario(yf_t), d, ahora)
            except Exception as e:
                print(f"  ! mil ojos {nombre}: {e}", flush=True)
                ojos = ""
            r001 = SL_ATR * at * valor_001(nombre)
            aviso = sin_capital(mem, nombre, r001) if sin_capital else ""
            lot = lotes_para(cap, r001) if lotes_para else 0.01
            lot = 0.01 if frena else max(0.01, round(lot * mult, 2))
            riesgo = r001 * lot / 0.01
            enviar(f"{g} · ⭐ COMBO · {'🟢 COMPRA' if d > 0 else '🔴 VENTA'} {nombre} (1H)\n"
                   f"Entrada {bd.fmt(c)} · SL {bd.fmt(p['sl'])} (1 ATR) · sin TP fijo\n"
                   f"Cuando vaya +1 ATR a favor ({bd.fmt(c + d * at)}) te aviso para subir el SL: lo persigo a 1 ATR "
                   f"del mejor precio. Si sigue abierta, ciérrala en {VELAS_TRAIL} horas.\n"
                   f"🎯 {gtxt}\n"
                   + (f"{ojos}\n" if ojos else "") + (f"{luz}\n" if luz else "") + (f"{luz2}\n" if luz2 else "") + (f"{luz3}\n" if luz3 else "")
                   + (f"⚠️ Semáforo en contra ({pts}/6): con menos de {sc.MINIMO} puntos el COMBO casi no ganaba en "
                      f"el examen. Te aviso igual: si entras, usa el lote mínimo (0,01).\n" if frena else "") +
                   f"Por qué: tendencias y reversión apuntan al mismo lado en la franja de 20-23 UTC "
                   f"(examinado en 2026: ganó en Nasdaq, Dow, S&P, Oro y Russell).\n"
                   f"💵 {lot:.2f} lotes · arriesgas ${riesgo:.2f} ({100 * riesgo / cap:.0f}% de tu cuenta de "
                   f"${cap:.0f}) → si llega a +2 ATR ganas ${2 * riesgo:.2f} (el SL que persigue puede dar más o menos)"
                   + (f"\n⚠️ {aviso} Úsala solo para mirar o en demo." if aviso else "")
                   + (f"\n{marcador(mem)}" if marcador(mem) else ""), mandar)
            est[nombre] = {**p, "t_vela": t_ult, "t": time.time(), "grado": g, "nota": pr, "persigue": True,
                           "sl0": p["sl"]}
            mem.guardar()
            n_env += 1
        except Exception as e:
            print(f"  ! COMBO {nombre}: {e}", flush=True)
    return n_env
