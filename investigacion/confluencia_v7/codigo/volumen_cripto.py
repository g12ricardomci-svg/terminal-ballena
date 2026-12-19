"""Volumen 1m de BTCUSDT/ETHUSDT (Binance, columna 5 = volumen en la moneda base), alineado con los minutos del npz.
Solo cripto: HistData (forex) trae volumen 0 en todas las filas -> en el port se trata como `na` (igual que Pine
cuando el símbolo no tiene volumen). Uso: python3 -I volumen_cripto.py"""
import sys, os, glob, zipfile, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from comun import SP, TRAB, M1

BIN = SP + "/camino/datos/binance"


def main(m):
    partes = []
    for a in sorted(glob.glob(f"{BIN}/{m}-1m-*.zip")):
        with zipfile.ZipFile(a) as z:
            n = [x for x in z.namelist() if x.endswith(".csv")][0]
            d = pd.read_csv(io.BytesIO(z.read(n)), header=None, usecols=[0, 5])
        if not np.issubdtype(d[0].dtype, np.number):
            d = d.iloc[1:].astype(float)
        t = d[0].values.astype(np.int64)
        t = np.where(t > 10**14, t // 1000, t) // 60000
        partes.append(pd.DataFrame({"t": t, "v": d[5].values.astype(float)}))
    d = pd.concat(partes, ignore_index=True).drop_duplicates("t", keep="last").sort_values("t")
    z = np.load(f"{M1}/{m}.npz")
    t = z["t"].astype(np.int64)
    s = pd.Series(d.v.values, index=d.t.values)
    v = s.reindex(t).values
    print(m, len(t), "sin volumen:", int(np.isnan(v).sum()))
    np.savez(f"{TRAB}/vol_{m}.npz", t=t, v=v)


if __name__ == "__main__":
    for m in ("BTCUSDT", "ETHUSDT"):
        main(m)
