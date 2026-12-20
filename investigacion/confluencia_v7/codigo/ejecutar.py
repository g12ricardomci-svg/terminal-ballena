"""Ejecución con 1m y costes de Vantage de una señal del port (prerregistro §2.4 y §5).
 - entrada: apertura del primer minuto >= cierre de la vela de señal (si llega en <= 60 min; si no, 'sin_precio').
   Compras en el ask (bid + spread) + desliz; ventas en el bid - desliz.
 - SL y TP son los NIVELES del indicador (no se recalculan desde el precio de llenado).
 - SL y TP de compras se disparan con el bid; los de ventas con el ask (= bid + spread).
 - SL "dentro del spread" (el lado que dispara el SL ya está en o más allá del SL al entrar): MT5 rechaza la orden
   (stops inválidos) -> 'sl_invalido', no se opera (corrección v2 de indec.py, 19-dic).
 - SL y TP en el mismo minuto -> SL (prudente). Hueco más allá del SL -> apertura del minuto (peor). TP nunca mejora.
 - desliz doble en las salidas por SL.
 - noche: cada 21:00 UTC cruzada con un tercio abierto cuesta 1 spread a ese tercio.
 - vela que cierra en la ventana de rollover [21:55, 23:00) UTC -> la entrada se retrasa a la apertura de las 23:00 UTC
   (misma regla que tres regímenes); se marca 'rollover_23'. SL/TP inválidos se comprueban en ese minuto.
 - sin salida por tiempo (el Pine no tiene). Si sigue abierta al final del tramo: cierre al último minuto ('fin_tramo').
 - tres tercios: TP1, TP2, TP3 con el MISMO SL para lo que quede abierto (el SL no se mueve).
 - R = riesgo del indicador = |entrada (cierre de la vela) - SL|.
"""
import numpy as np
from comun import spread, desliz

CHUNK = 20000


def _primero(mask_fn, a, b):
    """Primer índice i en [a, b) con mask_fn(i0, i1)[i - i0] verdadero, por bloques. -1 si no hay."""
    i = a
    while i < b:
        j = min(b, i + CHUNK)
        mk = mask_fn(i, j)
        if mk.any():
            return i + int(np.argmax(mk))
        i = j
    return -1


def noches(t0, t1):
    return int((t1 - 1260) // 1440 - (t0 - 1260) // 1440)


def simular(d1, m, target, d, SL, TPs, R, fin_tramo):
    """d1: dict 1m (t,o,h,l,c). target: minuto de cierre de la vela de señal. fin_tramo: minuto (excl.) fin del tramo.
    Devuelve dict con el estado y, si se opera, el resultado de cada tercio en R (neto y bruto)."""
    t, o, h, l, c = d1["t"], d1["o"], d1["h"], d1["l"], d1["c"]
    n = len(t)
    mod = target % 1440
    roll = 1315 <= mod < 1380
    if roll:
        target = target - mod + 1380
    f = int(np.searchsorted(t, target, side="left"))
    if f >= n or t[f] - target > 60:
        return {"estado": "sin_precio"}
    spr = spread(m)
    sd = desliz(m, o[f])
    if (d > 0 and o[f] <= SL) or (d < 0 and o[f] + spr >= SL):
        return {"estado": "sl_invalido", "f": f}
    fill = o[f] + spr + sd if d > 0 else o[f] - sd
    b = int(np.searchsorted(t, fin_tramo, side="left"))
    if d > 0:
        ksl = _primero(lambda i, j: l[i:j] <= SL, f, b)
        ktp = [_primero(lambda i, j, T=T: h[i:j] >= T, f, b) for T in TPs]
    else:
        ksl = _primero(lambda i, j: h[i:j] + spr >= SL, f, b)
        ktp = [_primero(lambda i, j, T=T: l[i:j] + spr <= T, f, b) for T in TPs]
    piernas = []
    for T, kt in zip(TPs, ktp):
        if kt >= 0 and (ksl < 0 or kt < ksl):
            x = kt; motivo = "TP"; slx = sd
            sal = T - sd if d > 0 else T + sd
        elif ksl >= 0:
            x = ksl; motivo = "SL"; slx = 2 * sd
            if d > 0:
                ref = min(SL, o[x]) if x > f else SL
                sal = ref - slx
            else:
                ref = max(SL, o[x] + spr) if x > f else SL
                sal = ref + slx
        else:
            x = b - 1; motivo = "fin_tramo"; slx = sd
            sal = c[x] - sd if d > 0 else c[x] + spr + sd
        nn = noches(int(t[f]), int(t[x]))
        neto = (d * (sal - fill) - nn * spr) / R
        coste = (spr + sd + slx + nn * spr) / R
        piernas.append({"x": int(x), "t_sal": int(t[x]), "motivo": motivo, "sal": float(sal), "noches": nn,
                        "neto_R": float(neto), "bruto_R": float(neto + coste), "coste_R": float(coste)})
    return {"estado": "operada", "rollover_23": roll, "f": f, "t_ent": int(t[f]), "fill": float(fill), "spr": spr, "sd": sd,
            "piernas": piernas,
            "tercios_neto_R": float(np.mean([p["neto_R"] for p in piernas])),
            "tercios_bruto_R": float(np.mean([p["bruto_R"] for p in piernas]))}
