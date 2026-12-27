# -*- coding: utf-8 -*-
"""
⏳ MÁQUINA DEL TIEMPO del 3 en 1 (pedido 27-dic-2026: "instálale Time Machine al bot"). Igual que en TradingView (TODO1 v3.1):
  · Casos: las señales pasadas con el mismo patrón (mismo lado y mismo color) en ese mercado y temporalidad, y su final real.
  · 10.000 escenarios de 60 velas, armados con pedazos reales de 6 velas de esos casos, medidos en ATR.
  · Proyección (camino del medio y franja donde quedan 9 de cada 10) y una sugerencia.
La historia se baja en ratos libres con `preparar`: nunca retrasa un mensaje. Si aún no está, el mensaje sale sin estas líneas.
"""
import time

import numpy as np
import pandas as pd

import tres_en_uno as t3

ACTIVO = True
ESCENARIOS, VELAS, PASOS, SEMILLA = 10000, 6, 10, 19
PAGINAS = 10                       # de 1000 velas cada una
CADA_H = 24                        # horas entre dos actualizaciones de la historia
SPREAD = {"EUR/USD": 0.00013, "GBP/USD": 0.00015, "USD/JPY": 0.015, "Oro (XAU)": 0.30}     # estimados; cripto: t3.SPREAD
_CASOS, _INTENTO = {}, {}


def historia(nombre, tf, paginas=PAGINAS, limite=None):
    """Velas cerradas hacia atrás. Oro y forex: FXOpen. Cripto: Bitstamp. Se corta al llegar a `limite` (hora en segundos)."""
    import fuente_bitstamp as fb
    import fuente_fxopen as fx
    paso, fin, partes = t3.MIN_TF[tf] * 60, time.time(), []
    corte = pd.Timestamp(int(fin // paso * paso), unit="s", tz="UTC")
    for _ in range(paginas):
        if limite and time.time() > limite:
            raise TimeoutError("se acerca el cierre de la vela, sigo después")
        if nombre in fb.PARES:
            d = fb._bajar(fb.PARES[nombre], paso, int(fin))
        else:
            d = fx._bajar(fx.PARES.get(nombre, "XAUUSD"), fx.TFS[tf][0], fin)
        if d is None or not len(d):
            break
        partes.append(d)
        nuevo = d.index[0].timestamp() - 1
        if nuevo >= fin:
            break
        fin = nuevo
    d = pd.concat(partes).sort_index()
    return d[~d.index.duplicated(keep="last") & (d.index < corte)]


def _niveles(h, l, c, a, i, d, ul_h, ul_l):
    """SL detrás del último giro, igual que el plan del 3 en 1 (aquí también para las señales grises)."""
    mn, mx = l[max(0, i - 19):i + 1].min(), h[max(0, i - 19):i + 1].max()
    if d == 1:
        return (min(ul_l, mn) if ul_l is not None and ul_l < c[i] else mn) - 0.1 * a[i]
    return (max(ul_h, mx) if ul_h is not None and ul_h > c[i] else mx) + 0.1 * a[i]


def casos(df):
    """Todas las señales con su SL, su final real (1 objetivo, -1 SL, 0 abierta) y sus 10 pedazos (None si faltan velas)."""
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    a = t3._rma(t3._tr(h, l, c), 14)
    senales = {s["i"]: s for s in t3.calcular(df)["sucesos"] if s["tipo"] == "senal"}
    ul_h = ul_l = None
    out = []
    for i in range(1, len(c)):
        ph, pl = t3._pivote(h, i, t3.PIV), t3._pivote(l, i, t3.PIV, False)
        ul_h, ul_l = ph if ph is not None else ul_h, pl if pl is not None else ul_l
        if i not in senales or i < 250:
            continue
        d = senales[i]["d"]
        sl = _niveles(h, l, c, a, i, d, ul_h, ul_l)
        obj = c[i] + (c[i] - sl) * t3.RR
        malo = l[i + 1:] <= sl if d == 1 else h[i + 1:] >= sl
        bueno = h[i + 1:] >= obj if d == 1 else l[i + 1:] <= obj
        m = int(malo.argmax()) if malo.any() else None
        b = int(bueno.argmax()) if bueno.any() else None
        res = 0 if m is None and b is None else -1 if b is None or (m is not None and m <= b) else 1
        trozos = None
        if i + VELAS * PASOS < len(c):
            trozos = [((c[j + VELAS] - c[j]) / a[i], (h[j + 1:j + VELAS + 1].max() - c[j]) / a[i],
                       (l[j + 1:j + VELAS + 1].min() - c[j]) / a[i]) for j in range(i, i + VELAS * PASOS, VELAS)]
        out.append({"t": df.index[i], "d": d, "favor": senales[i]["favor"], "e": float(c[i]), "sl": float(sl),
                    "atr": float(a[i]), "res": res, "trozos": trozos})
    return out


def preparar(mercados, tfs, descargar=historia, limite=None):
    """Baja la historia de UN mercado y temporalidad que falte o esté vieja. Se llama entre rondas."""
    if not ACTIVO:
        return None
    ahora = time.time()
    for tf in tfs:
        for nombre in mercados:
            k = (nombre, tf)
            if (k in _CASOS and ahora - _CASOS[k][0] < CADA_H * 3600) or ahora - _INTENTO.get(k, 0) < 1800:
                continue
            _INTENTO[k] = ahora
            try:
                cs = casos(descargar(nombre, tf, limite=limite))
                _CASOS[k] = (ahora, cs)
                print(f"  ⏳ {nombre} {tf}: {len(cs)} casos en la Máquina del Tiempo", flush=True)
            except TimeoutError as e:
                _INTENTO.pop(k)
                print(f"  ⏳ {nombre} {tf}: {str(e)[:80]}", flush=True)
                return None
            except Exception as e:  # noqa: BLE001
                print(f"  ! ⏳ {nombre} {tf}: {type(e).__name__}: {str(e)[:120]}", flush=True)
            return k
    return None


def simular(trozos, d, a_sl, a_obj, n=ESCENARIOS, semilla=SEMILLA):
    """(% objetivo, % SL, media en R, precios finales en ATR). Si un pedazo toca los dos, cuenta el SL."""
    b = np.asarray(trozos, float)[np.random.default_rng(semilla).integers(0, len(trozos), (n, PASOS))]
    fin = b[:, :, 0].cumsum(1)
    antes = fin - b[:, :, 0]
    alto, bajo = antes + b[:, :, 1], antes + b[:, :, 2]
    peor, mejor = (-bajo, alto) if d == 1 else (alto, -bajo)
    s, o = peor >= a_sl, mejor >= a_obj
    ps, po = (np.where(x.any(1), x.argmax(1), PASOS) for x in (s, o))
    es_sl, es_obj = (ps < PASOS) & (ps <= po), po < ps
    r = np.where(es_sl, -1.0, np.where(es_obj, a_obj / a_sl, fin[:, -1] * d / a_sl))
    return 100 * es_obj.mean(), 100 * es_sl.mean(), float(r.mean()), fin[:, -1]


def leer(nombre, tf, d, favor, df):
    """Lectura completa para la señal de la última vela de df, o None si todavía no hay historia."""
    if not ACTIVO or (nombre, tf) not in _CASOS:
        return None
    ts = df.index[-1]
    todos = [k for k in _CASOS[nombre, tf][1] if k["t"] < ts and k["d"] == d]
    iguales = [k for k in todos if k["favor"] == favor]
    ganan, pierden = (sum(k["res"] == x for k in iguales) for x in (1, -1))
    completos = [k for k in iguales if k["trozos"]]
    fuente = completos if len(completos) >= 10 else [k for k in todos if k["trozos"]]
    trozos = [x for k in fuente for x in k["trozos"]]
    ult = casos(df)[-1:]
    if len(trozos) < 100 or not ult or ult[0]["t"] != ts:
        return None
    u = ult[0]
    dist = abs(u["e"] - u["sl"])
    coste = t3.SPREAD.get(nombre, SPREAD.get(nombre, 0.0)) / dist
    po, ps, media, fin = simular(trozos, d, dist / u["atr"], t3.RR * dist / u["atr"])
    n = ganan + pierden
    real = (ganan * t3.RR - pierden) / n - coste if n else None
    p5, p50, p95 = (u["e"] + x * u["atr"] for x in np.percentile(fin, [5, 50, 95]))
    # Margen de suerte: con pocos casos la media engaña; hay que ganar o perder por más que ese margen
    p = (ganan + 1) / (n + 2)
    corte = max(0.05 * (1 + t3.RR), 1.64 * (1 + t3.RR) * (p * (1 - p) / max(n, 1)) ** 0.5)
    if n < 20:
        que = "pocos casos, no alcanza para decidir"
    elif real <= -corte:
        que = "en contra: mejor NO entrar"
    elif real >= corte and media - coste >= 0.05 * (1 + t3.RR):
        que = "a favor: busca la entrada"
    else:
        que = "moneda al aire: ESPERA"
    return {"obj": ganan, "sl": pierden, "real": real, "po": po, "ps": ps, "media": media - coste,
            "sube": 100 * float((fin > 0).mean()), "cambio": 100 * (p50 / u["e"] - 1), "p5": p5, "p50": p50, "p95": p95, "que": que}


def texto(nombre, tf, d, favor, df, fmt=str):
    r = leer(nombre, tf, d, favor, df)
    if not r:
        return None
    horas = VELAS * PASOS * t3.MIN_TF[tf] / 60
    return (f"⏳ MÁQUINA DEL TIEMPO ({ESCENARIOS:,} escenarios)\n"
            f"· 📈 Sube {r['sube']:.0f}% · 📉 Baja {100 - r['sube']:.0f}%\n"
            f"· 🎯 Proyección en {horas:.0f} horas: {fmt(r['p50'])} ({r['cambio']:+.2f}%)\n"
            f"· Rango: {fmt(r['p5'])} a {fmt(r['p95'])}\n"
            f"· Llega al objetivo {r['po']:.0f}% · al SL {r['ps']:.0f}% · sigue abierta {100 - r['po'] - r['ps']:.0f}%\n"
            f"· Casos reales iguales: {r['obj']} objetivo, {r['sl']} SL\n· {r['que']}")
