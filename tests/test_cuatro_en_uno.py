import argparse
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cuatro_en_uno as c4  # noqa: E402
import maquina_tiempo as mt  # noqa: E402
import tres_en_uno as t3  # noqa: E402


@pytest.fixture(autouse=True)
def _limpio(monkeypatch):
    monkeypatch.setattr(c4, "MERCADOS", ["Bitcoin"])
    monkeypatch.setattr(c4, "TFS", ["15m"])
    monkeypatch.setattr(mt, "_CASOS", {})
    monkeypatch.setattr(mt, "_INTENTO", {})


def velas(n=1500, semilla=3):
    g = np.random.default_rng(semilla)
    c = 50000 + np.cumsum(g.normal(0, 60, n)) + 1500 * np.sin(np.arange(n) / 45)
    o = np.r_[c[0], c[:-1]]
    h, l = np.maximum(o, c) + g.uniform(5, 60, n), np.minimum(o, c) - g.uniform(5, 60, n)
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": g.uniform(1, 30, n)},
                        index=pd.date_range("2026-12-01", periods=n, freq="15min", tz="UTC"))


class Mem:
    def __init__(self):
        self.d = {}


def correr(df, mem, k, enviar, tarde=5):
    corte = df.iloc[:k]
    ahora = corte.index[-1] + pd.Timedelta(minutes=15, seconds=tarde)
    return c4.ronda(mem, enviar, True, lambda c, tf: corte, fmt=lambda x: f"{x:.2f}", ahora=ahora)


def test_no_repinta_y_solo_a_favor():
    df = velas()
    todo = c4.calcular(df)
    assert {s["d"] for s in todo} == {1, -1}
    for k in (600, 900, 1300):
        assert c4.calcular(df.iloc[:k]) == [s for s in todo if s["i"] < k]
    c, e20, e200 = df["close"].to_numpy(), t3._ema(df["close"], 20), t3._ema(df["close"], 200)
    for s in todo:
        i, d = s["i"], s["d"]
        assert (c[i] - e200[i]) * d > 0 and (e20[i] - e200[i]) * d > 0
        assert (s["e"] - s["sl"]) * d > 0 and s["tp"] - s["e"] == pytest.approx(2 * (s["e"] - s["sl"]))
        assert s["estrellas"] == 3 - len(s["falta"])


def test_manda_cada_senal_una_vez_y_reintenta():
    df, mem, msgs = velas(), Mem(), []
    i = next(s["i"] for s in c4.calcular(df) if s["i"] > 600)
    assert correr(df, mem, i, lambda m, x: msgs.append(m) or True) == 0 and not msgs      # primera vez: nada viejo
    assert correr(df, mem, i + 1, lambda m, x: False) == 0                                # falló Telegram
    assert correr(df, mem, i + 1, lambda m, x: msgs.append(m) or True) == 1               # se reintenta
    assert correr(df, mem, i + 1, lambda m, x: msgs.append(m) or True) == 0 and len(msgs) == 1
    assert ("BUY" in msgs[0] or "SELL" in msgs[0]) and "🎯 TP" in msgs[0] and "🛑 SL" in msgs[0] and "👉" in msgs[0]


def test_senal_vieja_no_se_manda():
    df, mem, msgs = velas(), Mem(), []
    i = next(s["i"] for s in c4.calcular(df) if s["i"] > 600)
    correr(df, mem, i, lambda m, x: True)
    assert correr(df, mem, i + 1, lambda m, x: msgs.append(m) or True, tarde=30 * 60) == 0 and not msgs


def test_frase():
    ts = pd.Timestamp("2026-12-29", tz="UTC")
    s = {"d": 1, "e": 50000.0, "sl": 49700.0, "tp": 50600.0, "atr": 150.0}

    def con(res, sube):
        mt._CASOS["Bitcoin", "15m"] = (0, [{"t": ts - pd.Timedelta(days=k + 1), "d": 1, "res": r, "trozos": [(sube, sube + .1, sube - .1)] * 10}
                                           for k, r in enumerate(res)])
        return c4.frase("Bitcoin", "15m", s, ts)
    assert "cargando" in c4.frase("Bitcoin", "15m", s, ts)
    assert "pocos casos" in con([1] * 10, 1.0)
    assert con([1] * 25 + [-1] * 5, 1.0) == "POSIBLE COMPRA en demo"
    assert "no ve ventaja" in con([1, -1, -1] * 10, 0.0)
    assert con([-1] * 30, -1.0).startswith("NO ENTRES: los casos")
    con([1] * 30, 1.0)
    assert "arriesgas $10.17" in c4.frase("Bitcoin", "15m", {**s, "sl": 49000.0}, ts)
    assert "spread" in c4.frase("Bitcoin", "15m", {**s, "sl": 49900.0}, ts)


def test_la_historia_usa_las_senales_del_4en1():
    df = velas()
    mt.preparar(["Bitcoin"], ["15m"], descargar=lambda *a, **k: df, calc=c4.casos)
    guardados = mt._CASOS["Bitcoin", "15m"][1]
    assert [k["t"] for k in guardados] == [df.index[s["i"]] for s in c4.calcular(df)]


def test_la_jefa_corre_solo_el_4en1(monkeypatch):
    import ballena_analista as ba
    llamadas = []
    monkeypatch.setattr(ba, "ronda_4en1", lambda *a, **k: llamadas.append("4en1"))
    for otra in ("ronda_3en1", "ronda_gatillo_3en1", "ronda_jefa", "ronda_estrella", "ronda_mapa_divino", "ronda_vela_mecha", "ronda_la_trampa"):
        monkeypatch.setattr(ba, otra, lambda *a, _n=otra, **k: llamadas.append(_n))
    monkeypatch.setattr(ba, "SOLO_SENCILLO", False)          # el 4 en 1 está guardado: aquí se prende para probarlo
    ba.correr_jefa(argparse.Namespace(estado="/tmp/no-existe-4en1.json", estado_riki="", ping=False, enviar=False, una_vez=True, minutos=0))
    assert ba.SOLO_4EN1 and llamadas == ["4en1"]
