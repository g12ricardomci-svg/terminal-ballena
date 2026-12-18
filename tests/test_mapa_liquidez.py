"""Test minimo con datos sinteticos: EQH/EQL, redondos, zonas y modelo de liquidaciones."""
import numpy as np
import pandas as pd

import mapa_liquidez as m


def serie(highs, lows):
    idx = pd.date_range("2026-12-01", periods=len(highs), freq="h", tz="UTC")
    h, l = np.array(highs, float), np.array(lows, float)
    return pd.DataFrame({"o": (h + l) / 2, "h": h, "l": l, "c": (h + l) / 2}, index=idx)


def test_eq():
    # dos maximos 110,00 y 110,05 (ATR 1 -> tolerancia 0,1): EQH ; un tercero 112 no entra
    H = [100, 101, 110.00, 101, 100, 101, 110.05, 101, 100, 101, 112, 101, 100]
    L = [99, 95, 99, 98, 95.03, 98, 99, 98, 95, 98, 99, 98, 97]
    eq = m.detectar_eq(serie(H, L), atr=1.0, nombre="1H", lookback=100)
    eqh = [e for e in eq if e["tipo"] == "EQH1H"]
    eql = [e for e in eq if e["tipo"] == "EQL1H"]
    assert len(eqh) == 1 and abs(eqh[0]["precio"] - 110.05) < 1e-9, eqh
    assert len(eql) == 1 and abs(eql[0]["precio"] - 95.0) < 1e-9, eql   # 95 / 95,03 / 95
    # con ATR 0,2 (tol 0,02) 110,00 y 110,05 ya NO son iguales
    eq2 = m.detectar_eq(serie(H, L), atr=0.2, nombre="1H", lookback=100)
    assert not [e for e in eq2 if e["tipo"] == "EQH1H"]


def test_iguales():
    g = m.iguales([1.0, 1.05, 2.0, 3.0, 3.08, 3.09], [0, 1, 2, 3, 4, 5], tol=0.1)
    assert [len(p) for _, p in g] == [2, 3]


def test_redondos():
    assert m.redondos(1.0712, 0.0010, 0.0050) == [1.0700]               # +-0,0030
    assert m.redondos(1.0712, 0.0020, 0.0050) == [1.0700, 1.0750]   # 1,0652..1,0772
    assert m.redondos(1.0712, 0.0025, 0.0050) == [1.0650, 1.0700, 1.0750]
    assert m.redondos(3668, 20, 25) == [3625, 3650, 3675, 3700, 3725]          # 3608..3728
    assert m.redondos(45500, 300, 1000) == [45000, 46000]
    assert m.redondos(7350, 10, 50) == [7350]                              # el propio nivel cuenta


def test_zonas_fuerza():
    nv = [{"tipo": "PDH", "precio": 1.0748}, {"tipo": "EQH1H", "precio": 1.0749},
          {"tipo": "EQH4H", "precio": 1.0750}, {"tipo": "redondo", "precio": 1.0750},
          {"tipo": "AsiaH", "precio": 1.0751}, {"tipo": "PDL", "precio": 1.0667}]
    z = m.zonas(nv, precio=1.0712, atr=0.0050)
    assert len(z) == 2
    assert z[1]["fuerza"] == 3                 # PD+EQ+RED+SES = 4 -> tope 3
    assert z[0]["fuerza"] == 1 and z[0]["tipos"] == ["PDL"]
    assert m.fmt(1.0712, 4) == "1,0712" and m.fmt(45467, 0) == "45.467"


def test_liquidaciones():
    # OI sube 100 en t1 con precio 100 y ratio 3 (75 largos / 25 cortos); luego el precio baja a 98,5
    F = 300_000
    t = [i * F for i in range(10)]
    kl = [[ti, 100, 100.2, 99.8, 100] for ti in t[:5]] + [[ti, 99, 99.2, 98.5, 99] for ti in t[5:]]
    oi = [{"timestamp": ti, "sumOpenInterest": 1000 + (100 if i >= 1 else 0)} for i, ti in enumerate(t)]
    ls = [{"timestamp": ti, "longShortRatio": 3.0} for ti in t]
    p, cubos = m.mapa_liquidaciones(oi, ls, kl)
    niveles = sorted(round(c, 1) for c, v in cubos)
    # largos 100x (99,0) cruzado por el minimo 98,5 -> borrado; quedan 98,0 (50x), 96,0, 90,0
    assert not any(abs(c - 99.0) < 0.1 for c in niveles), niveles
    assert any(abs(c - 98.0) < 0.1 for c in niveles)
    vol = {round(c, 0): v for c, v in cubos}
    assert abs(vol[98.0] - 75 / 4) < 1e-6 and abs(vol[101.0] - 25 / 4) < 1e-6
    assert len(cubos) == 7


if __name__ == "__main__":
    for f in [test_eq, test_iguales, test_redondos, test_zonas_fuerza, test_liquidaciones]:
        f()
        print("ok", f.__name__)
