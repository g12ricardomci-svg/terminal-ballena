"""¿Cuánto debo arriesgar?  (herramienta del equipo; NO cambia el bot)

Con 3 números de tu sistema (acierto, ganancia media en R, operaciones al año) te dice:
  · la racha de pérdidas seguidas que es NORMAL esperar en un año (típica y mala, p95),
  · la caída de la cuenta que supondría esa racha arriesgando 0,5 %, 1 % o 2 % por operación,
  · la "banda de la suerte": cuánto puede ganar o perder un sistema SIN ventaja con ese
    número de operaciones (si tu resultado cae dentro, todavía no se distingue de la suerte),
  · y, si das la cuenta y el riesgo en $ del lote mínimo, qué % arriesgas de verdad.

Uso:  python herramientas/cuanto_arriesgar.py --gana 0.48 --ratio 2.9 --ops 80 [--cuenta 10 --lote_min_usd 1.5]
Solo usa matemática de rachas (lanzar la moneda con tu % de acierto); no inventa precios.
"""
import argparse
import numpy as np


def racha_perdedora(gana, ops, sims=20000, semilla=7):
    """Racha más larga de pérdidas seguidas en `ops` operaciones: (típica = mediana, mala = p95)."""
    rng = np.random.default_rng(semilla)
    pierde = rng.random((sims, int(ops))) >= gana
    mejor = np.zeros(sims, int); act = np.zeros(sims, int)
    for k in range(int(ops)):
        act = np.where(pierde[:, k], act + 1, 0)
        mejor = np.maximum(mejor, act)
    return int(np.median(mejor)), int(np.percentile(mejor, 95))


def caida(racha, riesgo):
    """Caída de la cuenta tras `racha` pérdidas seguidas de `riesgo` (0.01 = 1 %) cada una."""
    return 1 - (1 - riesgo) ** racha


def banda_suerte(ops, sd_r):
    """± R totales que un sistema sin ventaja puede sumar por pura suerte (95 %)."""
    return 1.96 * sd_r * np.sqrt(ops)


def sd_r(gana, ratio):
    """Desviación de R por operación si las ganadoras dan `ratio` R y las perdedoras −1 R."""
    media = gana * ratio - (1 - gana)
    return float(np.sqrt(gana * (ratio - media) ** 2 + (1 - gana) * (-1 - media) ** 2))


def informe(gana, ratio, ops, cuenta=None, lote_min_usd=None):
    t, m = racha_perdedora(gana, ops)
    esp = gana * ratio - (1 - gana)
    L = [f"Acierto {gana:.0%} · ganadora media {ratio:.1f}R · {ops:.0f} ops/año → esperanza {esp:+.2f}R por operación",
         f"Racha de pérdidas normal en un año: {t} seguidas (típica) · {m} (año malo, p95)"]
    for r in (0.005, 0.01, 0.02):
        L.append(f"  riesgo {r*100:.1f} % → caída con racha típica {caida(t, r):.0%} · con racha mala {caida(m, r):.0%}")
    b = banda_suerte(ops, sd_r(gana, ratio))
    L.append(f"Banda de la suerte en {ops:.0f} ops: ±{b:.0f}R. Tu esperanza suma {esp*ops:+.0f}R → "
             + ("FUERA de la banda: no parece solo suerte." if abs(esp * ops) > b else "DENTRO de la banda: aún no se distingue de la suerte."))
    if cuenta and lote_min_usd:
        rr = lote_min_usd / cuenta
        L.append(f"Con ${cuenta:g} y el lote mínimo arriesgando ${lote_min_usd:g}: riesgo REAL {rr:.0%} por operación → "
                 f"racha típica = caída {caida(t, min(rr, 1)):.0%}")
    return "\n".join(L)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--gana", type=float, required=True, help="acierto, p.ej. 0.48")
    a.add_argument("--ratio", type=float, required=True, help="ganancia media de las ganadoras en R, p.ej. 2.9")
    a.add_argument("--ops", type=float, required=True, help="operaciones al año")
    a.add_argument("--cuenta", type=float); a.add_argument("--lote_min_usd", type=float)
    x = a.parse_args(); print(informe(x.gana, x.ratio, x.ops, x.cuenta, x.lote_min_usd))
