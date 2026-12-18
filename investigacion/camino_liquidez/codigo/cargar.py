"""Carga velas 1m (HistData bid EST fijo -> UTC = +5h; Binance spot) y guarda npz por mercado.
Uso: python3 -I cargar.py MERCADO"""
import sys, os, glob, zipfile, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from comun import SP, CAM, TRAB, CRIPTO

CARPETAS = [SP + "/revalida_x1/hd", SP + "/revision_fx_diario/hd_extra", SP + "/hd"]


def leer_histdata(m):
    archivos = []
    for c in CARPETAS:
        archivos += glob.glob(f"{c}/{m.lower()}_*.zip")
    # solo desde 2009 (calentamiento para empezar en 2010)
    archivos = sorted(a for a in archivos if int(os.path.basename(a).split("_")[1][:4]) >= 2009)
    partes = []
    for a in archivos:
        with zipfile.ZipFile(a) as z:
            n = [x for x in z.namelist() if x.endswith(".csv")]
            if not n:
                continue
            d = pd.read_csv(io.BytesIO(z.read(n[0])), sep=";", header=None,
                            names=["t", "o", "h", "l", "c", "v"], dtype={"t": str})
        partes.append(d)
    d = pd.concat(partes, ignore_index=True)
    ts = pd.to_datetime(d.t, format="%Y%m%d %H%M%S") + pd.Timedelta(hours=5)   # EST fijo -> UTC
    mins = (ts.values.astype("datetime64[m]").astype(np.int64))
    return mins, d.o.values, d.h.values, d.l.values, d.c.values, [os.path.basename(a) for a in archivos]


def leer_binance(m):
    archivos = sorted(glob.glob(f"{CAM}/datos/binance/{m}-1m-*.zip"))
    partes = []
    for a in archivos:
        with zipfile.ZipFile(a) as z:
            n = [x for x in z.namelist() if x.endswith(".csv")][0]
            d = pd.read_csv(io.BytesIO(z.read(n)), header=None, usecols=[0, 1, 2, 3, 4])
        if not np.issubdtype(d[0].dtype, np.number):   # cabecera
            d = d.iloc[1:].astype(float)
        t = d[0].values.astype(np.int64)
        t = np.where(t > 10**14, t // 1000, t)            # 2025+: microsegundos
        partes.append(pd.DataFrame({"t": t // 60000, "o": d[1].values.astype(float), "h": d[2].values.astype(float),
                                    "l": d[3].values.astype(float), "c": d[4].values.astype(float)}))
    d = pd.concat(partes, ignore_index=True)
    return d.t.values, d.o.values, d.h.values, d.l.values, d.c.values, [os.path.basename(a) for a in archivos]


def main(m):
    t, o, h, l, c, arch = (leer_binance if m in CRIPTO else leer_histdata)(m)
    t = np.asarray(t, dtype=np.int64)
    orden = np.argsort(t, kind="stable")
    t, o, h, l, c = t[orden], o[orden], h[orden], l[orden], c[orden]
    # duplicados: se queda el ultimo
    keep = np.r_[t[1:] != t[:-1], True]
    ndup = int((~keep).sum())
    t, o, h, l, c = t[keep], o[keep], h[keep], l[keep], c[keep]
    ok = (h >= l) & (l > 0) & np.isfinite(o + h + l + c)
    nbad = int((~ok).sum())
    t, o, h, l, c = t[ok], o[ok], h[ok], l[ok], c[ok]
    os.makedirs(f"{TRAB}/m1", exist_ok=True)
    np.savez(f"{TRAB}/m1/{m}.npz", t=t, o=o, h=h, l=l, c=c)
    print(m, len(t), "dup", ndup, "malas", nbad, pd.Timestamp(t[0] * 60, unit="s"), pd.Timestamp(t[-1] * 60, unit="s"),
          "archivos", len(arch), arch[0], arch[-1])


if __name__ == "__main__":
    main(sys.argv[1])
