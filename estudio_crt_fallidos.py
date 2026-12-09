# -*- coding: utf-8 -*-
"""
¿COMO podria funcionar el CRT donde NO funciona? (pedido del usuario, 9-dic-2026). Forex, cripto, plata y petroleo.
PRECIOS REALES 1H, spread descontado. No envia nada.
VARIANTES de entrada (sobre las mismas senales CRT):
  base · AL REVES (operar la direccion contraria) · solo sesion Londres+NY (7-16 UTC) · solo rangos Diario/2 Dias ·
  a favor de la tendencia diaria (EMA 50) · en contra de la tendencia diaria · CONFIRMACION (la vela siguiente cierra
  mas alla del extremo de la vela de la senal) · objetivo cerca (< 2R)
SALIDAS: TP 2R · trailing desde +1R · mitad en +1R y resto a 2R (BE)
HONESTO: la mejor combinacion de cada grupo se ELIGE solo con datos HASTA 2025 y luego se mira en 2026 (nunca vista).
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_crt as ecrt
import estudio_crt_salidas as cs
import estudio_crt2 as c2
import estudio_tabla as et
from estudio_mercados import CANDIDATOS
from estudio_scalping import mercados_usuario

GRUPOS = {
    "FOREX": ["EUR/USD", "GBP/USD", "USD/JPY", "GBP/JPY", "USD/CAD", "AUD/USD", "NZD/USD", "USD/CHF"],
    "CRIPTO": ["Ethereum (ETH)", "Bitcoin (BTC)"],
    "PLATA Y PETRÓLEO": ["Plata (XAG)", "Petróleo WTI"],
}
SALIDAS = {"TP 2R": dict(tp_r=2), "trailing": dict(trail=True), "mitad+2R": dict(tp_r=2, mitad=True)}


def filas_mercado(nombre, h1, sp):
    h, l, c = (h1[k].to_numpy(float) for k in ("high", "low", "close"))
    a = bd.atr(h1).to_numpy()
    hora = h1.index.hour.to_numpy()
    d1 = ecrt.velas(h1, 24, 17)
    tend_d = np.sign(d1.close - d1.close.ewm(span=50, adjust=False).mean()).shift(1)
    td = tend_d.reindex(h1.index, method="ffill").to_numpy()
    out = []
    for i, d, e, R, obj, fuente in cs.entradas(h1):
        if i + 2 >= len(c):
            continue
        marcas = {"base": True, "solo Londres+NY": 7 <= hora[i] < 16, "solo Diario/2 Días": fuente != "H12",
                  "a favor tendencia D": td[i] == d, "en contra tendencia D": td[i] == -d,
                  "objetivo cerca (<2R)": abs(obj - e) < 2 * R}
        for var, ok in marcas.items():
            if ok:
                for s, kw in SALIDAS.items():
                    r = cs.gestionar(h, l, c, i, d, e, R, **kw) - sp / R
                    out.append((nombre, h1.index[i], var, s, r))
        for s, kw in SALIDAS.items():                       # AL REVES: misma vela, direccion contraria
            r = cs.gestionar(h, l, c, i, -d, e, R, **kw) - sp / R
            out.append((nombre, h1.index[i], "AL REVÉS", s, r))
        conf = (c[i + 1] > h[i]) if d > 0 else (c[i + 1] < l[i])
        if conf:                                            # CONFIRMACION: entra al cierre de la vela siguiente
            e2 = c[i + 1]
            sl = (l[i] - 0.1 * a[i]) if d > 0 else (h[i] + 0.1 * a[i])
            R2 = max(abs(e2 - sl), 0.2 * a[i])
            for s, kw in SALIDAS.items():
                r = cs.gestionar(h, l, c, i + 1, d, e2, R2, **kw) - sp / R2
                out.append((nombre, h1.index[i], "CONFIRMACIÓN", s, r))
    return out


def main():
    filas = []
    todos = {m: (v[0], v[1], v[3]) for m, v in CANDIDATOS.items()}
    todos.update({m: (yf, None, sp) for m, (yf, sp) in mercados_usuario().items() if m not in todos
                  and yf not in {v[0] for v in CANDIDATOS.values()}})
    for g, ms in GRUPOS.items():
        for m in ms:
            if m not in todos:
                print(f"{m}: no está", flush=True)
                continue
            yf_t, ex, sp = todos[m]
            h1 = et.datos(yf_t, ex, "1h")
            if h1 is None or len(h1) < 500:
                continue
            f = filas_mercado(m, h1, sp)
            filas += [(g, *x) for x in f]
            print(f"{g} · {m}: {len(f)} filas", flush=True)
    T = pd.DataFrame(filas, columns=["g", "m", "t", "var", "sal", "r"])
    for g in GRUPOS:
        x = T[T.g == g]
        print(f"\n================ {g}: todas las variantes ================")
        for (v, s), y in x.groupby(["var", "sal"], sort=False):
            c2.linea(y, f"{v} · {s}")
        entreno = x[x.t < ecrt.C1].groupby(["var", "sal"]).r.mean().sort_values(ascending=False)
        (v, s), mejor = entreno.index[0], entreno.iloc[0]
        y = x[(x["var"] == v) & (x.sal == s)]
        print(f"\n   🎯 ELEGIDA SOLO CON DATOS HASTA 2025: {v} · {s} ({mejor:+.3f}R). ¿Y en 2026 (nunca vista)?")
        c2.linea(y, f"   {v} · {s}")
        for m, z in y.groupby("m"):
            c2.linea(z, f"      {m}")


if __name__ == "__main__":
    main()
