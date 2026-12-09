# -*- coding: utf-8 -*-
"""
CRT con CONFIRMACION + MITAD en +1R: prueba completa en LOS 19 MERCADOS del usuario (9-dic-2026). PRECIOS REALES 1H.
REGLA: senal CRT (rango activo H12 -> Diario -> 2 Dias, la vela barre el extremo de la anterior y cierra de vuelta) ->
       se ESPERA a que la vela siguiente CIERRE mas alla del extremo de la vela de la senal -> entrada al cierre ->
       SL detras del barrido (0,1 ATR, minimo 0,2 ATR) -> en +1R se cierra la MITAD y el SL va a la entrada ->
       el resto a 2R (maximo 24 velas). Spread descontado. No envia nada.
1) mercado por mercado y todos juntos (hasta 2025 | 2026-1 | 2026-2) · 2) bootstrap · 3) CONTROL DEL AZAR: 30 veces con la
direccion echada a la suerte (y la confirmacion exigida en esa direccion) · 4) MONTECARLO de 100 operaciones con 2026.
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_crt_montecarlo as mc
import estudio_crt_salidas as cs
import estudio_crt2 as c2
import estudio_tabla as et
from estudio_mercados import CANDIDATOS
from estudio_scalping import mercados_usuario

RNG = np.random.default_rng(91)


SALIDAS = {"mitad+2R": dict(tp_r=2, mitad=True), "trailing": dict(trail=True), "TP 2R": dict(tp_r=2)}


def operaciones(h1, sp, azar=False, salida="mitad+2R"):
    h, l, c = (h1[k].to_numpy(float) for k in ("high", "low", "close"))
    a = bd.atr(h1).to_numpy()
    out = []
    for i, d, _e, _R, _obj, _f in cs.entradas(h1):
        if azar:
            d = int(RNG.choice((-1, 1)))
        if i + 2 >= len(c):
            continue
        if not ((c[i + 1] > h[i]) if d > 0 else (c[i + 1] < l[i])):
            continue
        e = c[i + 1]
        sl = (l[i] - 0.1 * a[i]) if d > 0 else (h[i] + 0.1 * a[i])
        R = max(abs(e - sl), 0.2 * a[i])
        r = cs.gestionar(h, l, c, i + 1, d, e, R, **SALIDAS[salida]) - sp / R
        out.append((h1.index[i + 1], r))
    return out


def main():
    merc = {m: (v[0], v[1], v[3]) for m, v in CANDIDATOS.items()}
    vistos = {v[0] for v in CANDIDATOS.values()}
    merc.update({m: (yf, None, sp) for m, (yf, sp) in mercados_usuario().items() if yf not in vistos})
    datos, filas = {}, []
    for m, (yf_t, ex, sp) in merc.items():
        h1 = et.datos(yf_t, ex, "1h")
        if h1 is None or len(h1) < 500:
            continue
        datos[m] = (h1, sp)
        filas += [(m, t, r) for t, r in operaciones(h1, sp)]
    print("\n================ 0) LAS 3 SALIDAS, TODOS LOS MERCADOS (tras corregir el error de la mitad en ventas) ================")
    for sal in SALIDAS:
        x = pd.DataFrame([(m, t, r) for m, (h1, sp) in datos.items() for t, r in operaciones(h1, sp, salida=sal)],
                         columns=["m", "t", "r"])
        c2.linea(x, f"confirmación · {sal}")
    T = pd.DataFrame(filas, columns=["m", "t", "r"])
    print(f"\n================ 1) CRT + CONFIRMACIÓN + MITAD · {len(datos)} MERCADOS ================")
    for m, y in T.groupby("m", sort=False):
        c2.linea(y, m)
    c2.linea(T, "TODOS JUNTOS")
    print("\n================ 2) BOOTSTRAP ================")
    for etq, y in (("todo", T), ("solo 2026", T[mc.tramo(T.t) > 0])):
        p, lo, hi = mc.bootstrap(y.r)
        print(f"   {etq:<10} media {y.r.mean():+.3f}R · P(gana de verdad) {100 * p:.1f}% · rango 90% [{lo:+.3f}, {hi:+.3f}] n{len(y)}")
    print("\n================ 3) CONTROL DEL AZAR (30 veces, dirección a la suerte) ================")
    real = T.r.mean()
    az = []
    for k in range(30):
        rr = [r for m, (h1, sp) in datos.items() for _t, r in operaciones(h1, sp, azar=True)]
        az.append(np.mean(rr))
        print(f"   azar {k + 1:2d}: media {az[-1]:+.3f}R", flush=True)
    az = np.array(az)
    print(f"   CRT REAL {real:+.3f}R · AZAR media {az.mean():+.3f}R (máximo {az.max():+.3f}R) · "
          f"el azar iguala o supera al real {100 * (az >= real).mean():.0f}% de las veces")
    print("   -> " + ("HAY VENTAJA REAL" if (az >= real).mean() < 0.05 else "NO se distingue del azar"))
    print("\n================ 4) MONTECARLO: próximas 100 operaciones (con 2026) ================")
    y = T[mc.tramo(T.t) > 0]
    p, med, p10, cai, cai95, rac, rac95 = mc.futuros(y.r)
    print(f"   P(terminar ganando) {100 * p:.1f}% · típico {med:+.1f}R · malo (10%) {p10:+.1f}R · caída típica {cai:.1f}R "
          f"(peor 5%: {cai95:.1f}R) · racha de pérdidas {rac:.0f} (peor 5%: {rac95:.0f})")
    dias = (T.t.max() - T.t.min()).days
    print(f"   frecuencia: {len(T)} operaciones en {dias} días en {len(datos)} mercados ≈ {len(T) / dias * 7:.1f} por semana")


if __name__ == "__main__":
    main()
