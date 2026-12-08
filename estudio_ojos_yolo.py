# -*- coding: utf-8 -*-
"""
OJOS DE VERDAD: IA de VISION (YOLOv8 entrenada con capturas de pantalla de graficos, foduucom/
stockmarket-pattern-detection-yolov8) que MIRA la imagen del grafico como un trader y detecta figuras:
hombro-cabeza-hombro (techo / suelo), doble techo (M), doble suelo (W), triangulos y lineas.
Se dibuja el grafico REAL de 1H (ultimas 100 velas) de cada mercado cada 4 horas y en cada vela COMBO, y se mide
con precios reales si lo que "ve" acierta (TP 2 ATR / SL 1 ATR / 16 velas). La IA no se entrena con nuestros
datos: todo es examen (2025, 2026-1, 2026-2). No envia nada.
"""
import io
import time

import numpy as np
import pandas as pd

import estudio_combo as ec
from estudio_mercados import CANDIDATOS

CANDIDATOS.setdefault("Russell 2000 (US2000)", ("RTY=F", None, 0.01, 0.4))
MERC = ec.MERC + ["Russell 2000 (US2000)"]
VENT = 100
ALCISTA = ("Head and shoulders bottom", "W_Bottom")
BAJISTA = ("Head and shoulders top", "M_Head")


def modelo():
    from huggingface_hub import HfApi, hf_hub_download
    from ultralytics import YOLO
    repo = "foduucom/stockmarket-pattern-detection-yolov8"
    pts = [f for f in HfApi().list_repo_files(repo) if f.endswith(".pt")]
    print("pesos disponibles:", pts)
    m = YOLO(hf_hub_download(repo, pts[0]))
    print("clases:", m.names)
    return m


def dibujar(df):
    """Velas japonesas como en una pantalla (fondo blanco, verdes y rojas), 640x640."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection, PolyCollection
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    x = np.arange(len(c))
    fig = plt.figure(figsize=(6.4, 6.4), dpi=100)
    ax = fig.add_axes([0.02, 0.02, 0.96, 0.96])
    col = np.where(c >= o, "#26a69a", "#ef5350")
    ax.add_collection(LineCollection([[(i, l[i]), (i, h[i])] for i in x], colors=col, linewidths=0.8))
    cuerpos = [[(i - 0.35, o[i]), (i - 0.35, c[i]), (i + 0.35, c[i]), (i + 0.35, o[i])] for i in x]
    ax.add_collection(PolyCollection(cuerpos, facecolors=col, edgecolors=col))
    ax.set_xlim(-1, len(c))
    ax.set_ylim(l.min() - 0.02 * (h.max() - l.min()), h.max() + 0.02 * (h.max() - l.min()))
    ax.set_xticks([])
    ax.set_yticks([])
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    from PIL import Image
    return Image.open(buf).convert("RGB")


def ver(m, img):
    """Figuras que ve (clase, confianza, centro x relativo: 1 = a la derecha, lo mas reciente)."""
    r = m.predict(img, verbose=False, conf=0.25)[0]
    out = []
    for b in r.boxes:
        x0, _y0, x1, _y1 = b.xyxy[0].tolist()
        out.append((m.names[int(b.cls)], float(b.conf), (x0 + x1) / 2 / img.width, x1 / img.width))
    return out


def txt(R):
    R = np.asarray(R, float)
    return f"{100 * (R > 0).mean():3.0f}% {R.mean():+.3f}R (n{len(R):4d})" if len(R) else "      sin casos      "


def main():
    t0 = time.time()
    yolo = modelo()
    M = {}
    for nombre in MERC:
        x = ec.cargar(nombre)
        if x is not None:
            M[nombre] = x
    ec.candidatos(M)
    filas = []
    for nombre, x in M.items():
        df, a = x["df"], x["a"]
        o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        hora = df.index.hour
        combo = (hora >= 20) & (x["base"] != 0)
        idx = sorted(set(range(300, len(df) - 17, 4)) | set(np.nonzero(combo)[0]))
        idx = [i for i in idx if 300 <= i < len(df) - 17 and a[i] > 0]
        print(f"{nombre}: {len(idx)} gráficos a mirar", flush=True)
        for i in idx:
            figs = ver(yolo, dibujar(df.iloc[i - VENT + 1:i + 1]))
            RL = ec.operar(o, h, l, c, a, i, 1, 2.0, 1.0, 16, 0, False, x["sp"])
            RS = ec.operar(o, h, l, c, a, i, -1, 2.0, 1.0, 16, 0, False, x["sp"])
            filas.append({"m": nombre, "i": i, "t": df.index[i], "tramo": ec.tramo(df.index[i]), "RL": RL, "RS": RS,
                          "combo": int(x["base"][i]) if combo[i] else 0, "cons": x["consenso"][i], "figs": figs})
        print(f"   listo ({time.time() - t0:.0f}s)", flush=True)
    F = pd.DataFrame(filas).dropna(subset=["RL", "RS"])
    print(f"\n{len(F)} gráficos mirados en {time.time() - t0:.0f}s · con alguna figura: "
          f"{100 * (F.figs.str.len() > 0).mean():.0f}%")
    clases = sorted({f[0] for fs in F.figs for f in fs})
    print("\n1) CADA FIGURA QUE VE, operada en su dirección clásica (suelo/W = compra · techo/M = venta)")
    for cl in clases:
        for nom, cond in (("en cualquier parte", lambda f: True), ("recién formada (a la derecha)", lambda f: f[3] >= 0.9),
                          ("con confianza ≥ 0,5", lambda f: f[1] >= 0.5)):
            m_ = F.figs.apply(lambda fs: any(f[0] == cl and cond(f) for f in fs))
            S = F[m_]
            for dnom, R in (("COMPRA", S.RL), ("VENTA", S.RS)):
                if cl in ALCISTA and dnom == "VENTA" or cl in BAJISTA and dnom == "COMPRA":
                    continue
                print(f"  {cl:26s} {nom:30s} {dnom:6s} hasta 2025 {txt(R[S.tramo == 0])} · "
                      f"2026-1 {txt(R[S.tramo == 1])} · 2026-2 {txt(R[S.tramo == 2])}")
    print("\n2) ⭐ COMBO + lo que ven los ojos")
    C = F[F.combo != 0].copy()
    C["R"] = np.where(C.combo > 0, C.RL, C.RS)
    def lado(fs, d):
        return any((f[0] in ALCISTA and d > 0) or (f[0] in BAJISTA and d < 0) for f in fs)
    def contra(fs, d):
        return any((f[0] in ALCISTA and d < 0) or (f[0] in BAJISTA and d > 0) for f in fs)
    for nom, m_ in (("todos los COMBO", np.ones(len(C), bool)),
                    ("los ojos ven figura A FAVOR", C.apply(lambda r: lado(r.figs, r.combo), axis=1)),
                    ("los ojos ven figura EN CONTRA", C.apply(lambda r: contra(r.figs, r.combo), axis=1)),
                    ("sin figura en contra", ~C.apply(lambda r: contra(r.figs, r.combo), axis=1)),
                    ("sin figura en contra + consenso≥2", ~C.apply(lambda r: contra(r.figs, r.combo), axis=1) & (C.cons >= 2)),
                    ("consenso≥2 (referencia)", C.cons >= 2)):
        S = C[np.asarray(m_, bool)]
        print(f"  {nom:36s} hasta 2025 {txt(S.R[S.tramo == 0])} · 2026-1 {txt(S.R[S.tramo == 1])} · "
              f"2026-2 {txt(S.R[S.tramo == 2])}")
    print("  (cuenta cada vela COMBO; sirve para comparar filtros entre sí)")


if __name__ == "__main__":
    main()
