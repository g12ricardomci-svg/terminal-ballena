# -*- coding: utf-8 -*-
"""
🔬 ESCANER DE LA NATURALEZA como FILTRO del CRT (pedido del usuario, 10-dic-2026). PRECIOS REALES 1H, 19 mercados.
Para cada entrada CRT (reversion H12 -> Diario -> 2 Dias, barre y cierra de vuelta, SL tras la mecha) se mide el
escaner con las velas YA CERRADAS hasta la entrada (Hurst DFA corregido, Variance Ratio, autocorrelacion, eficiencia
de Kaufman, entropia de permutacion, volatilidad relativa). Salidas: trailing (la que sobrevivio) y TP 2R (la del bot).
REGLAS CONTRA EL AUTOENGANO:
  - el corte de cada medidor es su MEDIANA con datos hasta 2025, y el lado (arriba/abajo) se elige SOLO con hasta 2025;
    2026-1 y 2026-2 son examen ciego. "Modo rebote" (>= 3 de 4 votos) va por TEORIA, sin ajustar nada.
  - CONTROL DEL AZAR: en 2026 se quitan al azar las mismas operaciones que quita el filtro (2.000 veces). Pasa solo si
    el filtro le gana al azar con p < 0,05 / numero de pruebas (Bonferroni), gana en los 3 tramos Y mejora al CRT
    sin filtro en 2026-1 y en 2026-2 por separado.
  - CORDURA: todo se repite en 8 mercados de PASEO AL AZAR (600 pasos por hora). Ahi ningun filtro deberia ganar.
No envia nada.
"""
import numpy as np
import pandas as pd

import escaner_naturaleza as en
import estudio_crt_montecarlo as mc
import estudio_crt_salidas as cs
import estudio_crt2 as c2
import estudio_tabla as et
from estudio_mercados import CANDIDATOS
from estudio_scalping import mercados_usuario

RNG = np.random.default_rng(1210)
SALIDAS = {"trailing": dict(trail=True), "TP 2R": dict(tp_r=2)}
MEDIDORES = ["hurst", "vr", "ac", "er", "ent", "vol"]
NOMBRE = {"hurst": "Hurst", "vr": "Variance Ratio", "ac": "autocorrelación", "er": "eficiencia Kaufman",
          "ent": "entropía", "vol": "volatilidad"}
CUATRO = ["Oro (XAU)", "NASDAQ 100 (NAS100)", "S&P 500 (US500)", "Russell 2000"]


def filas_mercado(m, h1, sp):
    h, l, c = (h1[k].to_numpy(float) for k in ("high", "low", "close"))
    out = []
    for i, d, e, R, _obj, _f in cs.entradas(h1):
        x = en.medir_arrays(h[: i + 1], l[: i + 1], c[: i + 1])
        if x is None or any(np.isnan(v) for v in x.values()):
            continue
        fila = dict(m=m, t=h1.index[i], votos=en.votos_rebote(x), **x)
        for s, kw in SALIDAS.items():
            fila[s] = cs.gestionar(h, l, c, i, d, e, R, **kw) - sp / R
        out.append(fila)
    return out


def paseo_azar(n_horas, semilla, pasos=600):
    """Paseo al azar con 600 pasos por hora (caminos finos: con pasos gruesos el SL se "salta" y el azar parece ganar)."""
    g = np.random.default_rng(semilla)
    x = 1000 + np.cumsum(g.standard_normal(n_horas * pasos) * 2.4 / np.sqrt(pasos)).reshape(n_horas, pasos)
    idx = pd.date_range("2023-01-02", periods=n_horas, freq="1h", tz="UTC")
    return pd.DataFrame({"open": x[:, 0], "high": x.max(1), "low": x.min(1), "close": x[:, -1], "volume": 1.0},
                        index=idx)


def reglas(T, s):
    """Lista de (nombre, mascara). Cortes y lados elegidos SOLO con hasta 2025."""
    k = mc.tramo(T.t)
    ent = T[k == 0]
    out = [("🔄 modo rebote (≥3 de 4, teoría)", T.votos >= 3), ("📈 modo tendencia (≤1 de 4, teoría)", T.votos <= 1)]
    for med in MEDIDORES:
        corte = ent[med].median()
        arriba = ent.loc[ent[med] > corte, s].mean() > ent.loc[ent[med] <= corte, s].mean()
        out.append((f"{NOMBRE[med]} {'>' if arriba else '≤'} {corte:.3f} (elegido con ≤2025)",
                    T[med] > corte if arriba else T[med] <= corte))
    return out


def evaluar(T, s, n_pruebas, etq=""):
    k = mc.tramo(T.t)
    y26 = T.loc[k > 0, s].to_numpy()
    base = T.assign(r=T[s])
    c2.linea(base, f"{etq}SIN filtro · {s}")
    pasan = []
    for nom, mask in reglas(T, s):
        x = T[mask].assign(r=T.loc[mask, s])
        c2.linea(x, f"{etq}{nom}")
        mk = mask.to_numpy()[k > 0]
        n_keep = int(mk.sum())
        if n_keep < 20 or n_keep == len(y26):
            continue
        real = y26[mk].mean()
        azar = np.array([y26[RNG.choice(len(y26), n_keep, replace=False)].mean() for _ in range(2000)])
        p = (azar >= real).mean()
        kk = mc.tramo(x.t)
        tres = all((kk == j).sum() >= 15 and x.r[kk == j].mean() > 0 for j in range(3))
        mejora = all(x.r[kk == j].mean() > base.r[k == j].mean() for j in (1, 2))    # mejora al CRT en CADA tramo 2026
        ok = tres and mejora and p < 0.05 / n_pruebas
        print(f"      azar: filtro 2026 {real:+.3f}R vs quitar al azar {azar.mean():+.3f}R · p={p:.3f}"
              + ("   ✅✅ PASA EL EXAMEN COMPLETO" if ok else ""))
        if ok:
            pasan.append(nom)
    return pasan


def main():
    merc = {m: (v[0], v[1], v[3]) for m, v in CANDIDATOS.items()}
    vistos = {v[0] for v in CANDIDATOS.values()}
    merc.update({m: (yf, None, sp) for m, (yf, sp) in mercados_usuario().items() if yf not in vistos})
    en.hurst_azar(en.VENTANA)
    print(f"Hurst DFA de un paseo al azar de {en.VENTANA} velas = {en.hurst_azar(en.VENTANA):.3f} "
          "(la vara de medir; por eso se resta)", flush=True)

    filas = []
    for m, (yf_t, ex, sp) in merc.items():
        h1 = et.datos(yf_t, ex, "1h")
        if h1 is None or len(h1) < 800:
            continue
        f = filas_mercado(m, h1, sp)
        print(f"{m}: {len(f)} entradas CRT con escáner", flush=True)
        filas += f
    T = pd.DataFrame(filas)
    n_pruebas = 2 * (2 + len(MEDIDORES))

    print("\n================ 0) ¿CÓMO ES LA NATURALEZA DE CADA MERCADO? (medianas en las entradas CRT) ================")
    print(T.groupby("m")[MEDIDORES + ["votos"]].median().round(3).to_string())

    ganadores = {}
    for s in SALIDAS:
        print(f"\n================ 1) TODOS LOS MERCADOS · salida {s} ================")
        ganadores[s] = evaluar(T, s, n_pruebas)
    for s in SALIDAS:
        print(f"\n================ 2) LOS 4 DEL CRT (Oro, Nasdaq, S&P, Russell) · salida {s} ================")
        ganadores[s + " (4 merc.)"] = evaluar(T[T.m.isin(CUATRO)].reset_index(drop=True), s, n_pruebas)

    print("\n================ 3) CORDURA: 8 mercados de PASEO AL AZAR (aquí nada debería pasar) ================")
    R = []
    for sem in range(1, 9):
        R += filas_mercado(f"azar{sem}", paseo_azar(24 * 700, sem), 0.0)
    if R:
        Z = pd.DataFrame(R)
        ini, fin = Z.t.min(), Z.t.max()
        a0, a1 = c2.ecrt.C1 - pd.Timedelta(days=700), c2.ecrt.C2 + pd.Timedelta(days=180)
        Z["t"] = a0 + (Z.t - ini) / (fin - ini) * (a1 - a0)                       # reparte en los 3 tramos
        print(f"   paseo al azar SIN filtro: trailing {Z.trailing.mean():+.3f}R · TP 2R {Z['TP 2R'].mean():+.3f}R "
              "(lo que da la pura suerte: el CRT real tiene que superar esto)")
        for s in SALIDAS:
            evaluar(Z, s, n_pruebas, etq="[AZAR] ")

    print("\n================ VEREDICTO ================")
    for s, g in ganadores.items():
        print(f"   {s:<22} " + (" · ".join(g) if g else "ningún filtro pasa el examen completo"))


if __name__ == "__main__":
    main()
