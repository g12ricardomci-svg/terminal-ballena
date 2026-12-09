# -*- coding: utf-8 -*-
"""
LAS MEJORES IA DE PROYECCION DEL MERCADO (modelos fundacionales de series de tiempo, gratis y abiertos),
examinadas con PRECIOS REALES en todas las temporalidades: 15m, 1H, 4H y 1D.
  - Chronos-2 y Chronos-Bolt (Amazon)       - TimesFM 2.5 (Google)       - TiRex (NX-AI, xLSTM)
Son "zero-shot": no se entrenan con nuestros datos; solo leen las ultimas velas y proyectan las siguientes.
Para no premiar lo que ya pudieron ver al entrenarse, lo que cuenta es 2026 (posterior a su publicacion).
Senal: si la proyeccion a h velas queda por encima del precio, compra; por debajo, vende (y version "solo si la
proyeccion se separa >= 0,3 ATR"). Una operacion cada h velas (sin solapar), spread descontado, R = movimiento/ATR.
Comparacion con lo mas simple (seguir las ultimas h velas) para ver si la IA aporta algo. No envia nada.
"""
import os
import time

import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_tabla as et
from estudio_mercados import CANDIDATOS

os.environ.setdefault("TIREX_NO_CUDA", "1")
CANDIDATOS.setdefault("Russell 2000 (US2000)", ("RTY=F", None, 0.01, 0.4))
MERC = ["NASDAQ 100 (NAS100)", "Dow Jones (US30)", "S&P 500 (US500)", "Oro (XAU)", "Russell 2000 (US2000)",
        "EUR/USD", "Bitcoin (BTC)"]
CTX = 256
C1, C2 = pd.Timestamp("2026-01-01", tz="UTC"), pd.Timestamp("2026-07-01", tz="UTC")


# ------------------------------------------------------------------ modelos
def cargar_modelos():
    import torch
    M = {}
    for nombre, repo in (("Chronos-2", "amazon/chronos-2"), ("Chronos-Bolt", "amazon/chronos-bolt-small")):
        try:
            from chronos import BaseChronosPipeline
            p = BaseChronosPipeline.from_pretrained(repo, device_map="cpu", torch_dtype=torch.float32)

            def f(X, h, p=p):
                q, _ = p.predict_quantiles(torch.tensor(X, dtype=torch.float32), prediction_length=h,
                                           quantile_levels=[0.5])
                q = q if not isinstance(q, list) else torch.stack([x.squeeze(0) for x in q])
                return np.asarray(q[:, h - 1, 0] if q.ndim == 3 else q[:, h - 1], float)
            f(np.random.rand(2, CTX).astype(np.float32) + 1, 2)
            M[nombre] = f
            print(f"✅ {nombre} cargado", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"❌ {nombre}: {type(e).__name__} {e}", flush=True)
    try:
        import timesfm
        tm = timesfm.TimesFM_2p5_200M_torch.from_pretrained("google/timesfm-2.5-200m-pytorch")
        tm.compile(timesfm.ForecastConfig(max_context=CTX, max_horizon=16, normalize_inputs=True,
                                          use_continuous_quantile_head=False, force_flip_invariance=True,
                                          infer_is_positive=True, fix_quantile_crossing=True))

        def g(X, h):
            pt, _q = tm.forecast(horizon=h, inputs=[x for x in X])
            return np.asarray(pt)[:, h - 1]
        g(np.random.rand(2, CTX) + 1, 2)
        M["TimesFM 2.5"] = g
        print("✅ TimesFM 2.5 cargado", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"❌ TimesFM 2.5: {type(e).__name__} {e}", flush=True)
    try:
        from tirex import load_model
        tx = load_model("NX-AI/TiRex", device="cpu")

        def k(X, h):
            _q, mean = tx.forecast(context=torch.tensor(X, dtype=torch.float32), prediction_length=h)
            return np.asarray(mean)[:, h - 1]
        k(np.random.rand(2, CTX).astype(np.float32) + 1, 2)
        M["TiRex"] = k
        print("✅ TiRex cargado", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"❌ TiRex: {type(e).__name__} {e}", flush=True)
    return M


# ------------------------------------------------------------------ datos
def velas(m, tf):
    yf_t, ex, _v, _sp = CANDIDATOS[m]
    if tf == "15m":
        return bd.velas_yf(yf_t, "15m", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=58))
    if tf in ("1h", "4h"):
        return et.superior(yf_t, ex, tf, None)
    return et.superior(yf_t, ex, "1d", None)


def atr(df, n=14):
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    tr = np.maximum(h - l, np.maximum(abs(h - np.r_[c[0], c[:-1]]), abs(l - np.r_[c[0], c[:-1]])))
    return pd.Series(tr).rolling(n, min_periods=5).mean().to_numpy()


def tramo(t):
    return np.where(t < C1, 0, np.where(t < C2, 1, 2))


def txt(r):
    r = np.asarray(r, float)
    return f"{100 * (r > 0).mean():3.0f}% {r.mean():+.3f}R (n{len(r):5d})" if len(r) else "      sin casos      "


def main():
    modelos = cargar_modelos()
    if not modelos:
        print("ningún modelo disponible")
        return
    # (tf, h, maximo de pronosticos por mercado)
    planes = [("15m", 4, 1500), ("1h", 4, 3000), ("4h", 3, 1500), ("1d", 1, 1200), ("1d", 5, 600)]
    for tf, h, tope in planes:
        print(f"\n================ {tf.upper()} · proyección a {h} velas ================", flush=True)
        res = {n: [] for n in list(modelos) + ["simple (seguir últimas h velas)"]}
        for m in MERC:
            try:
                df = velas(m, tf)
            except Exception as e:  # noqa: BLE001
                print(f"  {m}: error {e}")
                continue
            if df is None or len(df) < CTX + 50:
                print(f"  {m}: pocas velas")
                continue
            c = df["close"].to_numpy(float)
            a = atr(df)
            sp = CANDIDATOS[m][3]
            puntos = np.arange(CTX, len(c) - h, h)[-tope:]
            X = np.stack([c[i - CTX + 1:i + 1] for i in puntos]).astype(np.float32)
            mov = (c[puntos + h] - c[puntos]) / a[puntos]
            coste = sp / a[puntos]
            tr = tramo(df.index[puntos])
            for n, f in modelos.items():
                t0 = time.time()
                try:
                    fc = np.concatenate([f(X[k:k + 256], h) for k in range(0, len(X), 256)])
                except Exception as e:  # noqa: BLE001
                    print(f"  {m} {n}: error {e}", flush=True)
                    continue
                sep = (fc - c[puntos]) / a[puntos]
                res[n].append((m, sep, mov, coste, tr))
                print(f"  {m:22s} {n:13s} {len(puntos)} proyecciones en {time.time() - t0:.0f}s", flush=True)
            simple = np.sign(c[puntos] - c[puntos - h])
            res["simple (seguir últimas h velas)"].append((m, simple, mov, coste, tr))
        for n, filas in res.items():
            if not filas:
                continue
            print(f"\n  ▶ {n}")
            for umbral in ((0.0, 0.3) if not n.startswith("simple") else (0.0,)):
                todo = {k: [] for k in range(3)}
                for m, sep, mov, coste, tr in filas:
                    ok = np.abs(sep) > umbral if umbral else sep != 0
                    r = np.sign(sep) * mov - coste
                    for k in range(3):
                        todo[k].append(r[ok & (tr == k)])
                    if umbral == 0.0:
                        print(f"     {m:22s} " + " · ".join(
                            f"{t} {txt(r[ok & (tr == k)])}" for k, t in enumerate(("≤2025", "2026-1", "2026-2"))))
                print(f"     {'TODOS' + (' (sep ≥0,3 ATR)' if umbral else ''):22s} " + " · ".join(
                    f"{t} {txt(np.concatenate(todo[k]))}" for k, t in enumerate(("≤2025", "2026-1", "2026-2"))))


if __name__ == "__main__":
    main()
