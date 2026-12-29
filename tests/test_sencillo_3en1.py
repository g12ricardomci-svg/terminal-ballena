import argparse
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cuatro_en_uno as c4  # noqa: E402
import sencillo_3en1 as s3  # noqa: E402
import tres_en_uno as t3  # noqa: E402


@pytest.fixture(autouse=True)
def _limpio(monkeypatch):
    monkeypatch.setattr(s3, "MERCADOS", ["Bitcoin"])
    monkeypatch.setattr(s3, "TFS", ["15m"])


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
    return c4.ronda(mem, enviar, True, lambda c, tf: corte, fmt=lambda x: f"{x:.2f}", ahora=ahora, regla=s3)


def test_todos_los_cambios_del_chandelier_y_no_repinta():
    df = velas()
    todo = s3.calcular(df)
    alto, bajo, cierre, _ = s3.heikin(*(df[k].to_numpy() for k in ("open", "high", "low", "close")))
    assert (alto >= df["high"]).all() and (bajo <= df["low"]).all()
    d = t3.chandelier(alto, bajo, cierre)
    assert [s["i"] for s in todo] == [i for i in range(s3.DESDE, len(d)) if d[i] != d[i - 1]]
    assert all(a["d"] == -b["d"] for a, b in zip(todo, todo[1:]))
    c, azul = df["close"].to_numpy(), t3._ema(df["close"], 200)
    assert all(s["favor"] == ((c[s["i"]] - azul[s["i"]]) * s["d"] > 0) for s in todo)
    for s in todo:
        assert (s["e"] - s["sl"]) * s["d"] > 0 and s["tp"] - s["e"] == pytest.approx(2 * (s["e"] - s["sl"]))
    for k in (600, 900, 1300):
        assert s3.calcular(df.iloc[:k]) == [s for s in todo if s["i"] < k]


def test_manda_cada_senal_una_vez_y_reintenta():
    df, mem, msgs = velas(), Mem(), []
    i = next(s["i"] for s in s3.calcular(df) if s["i"] > 600)
    assert correr(df, mem, i, lambda m, x: msgs.append(m) or True) == 0 and not msgs      # primera vez: nada viejo
    assert correr(df, mem, i + 1, lambda m, x: False) == 0                                # falló Telegram
    assert correr(df, mem, i + 1, lambda m, x: msgs.append(m) or True) == 1               # se reintenta
    assert correr(df, mem, i + 1, lambda m, x: msgs.append(m) or True) == 0 and len(msgs) == 1
    assert ("BUY" in msgs[0] or "SELL" in msgs[0]) and "🎯 TP" in msgs[0] and "🛑 SL" in msgs[0] and "Heikin Ashi" in msgs[0]
    assert set(mem.d) == {s3.CLAVE}


def test_senal_vieja_no_se_manda():
    df, mem, msgs = velas(), Mem(), []
    i = next(s["i"] for s in s3.calcular(df) if s["i"] > 600)
    correr(df, mem, i, lambda m, x: True)
    assert correr(df, mem, i + 1, lambda m, x: msgs.append(m) or True, tarde=30 * 60) == 0 and not msgs


def test_frase():
    s = {"d": 1, "e": 50000.0, "sl": 49800.0, "tp": 50400.0, "favor": True, "ha": 2}
    assert s3.frase("Bitcoin", s) == "A favor de la línea azul"
    assert "CONTRA" in s3.frase("Bitcoin", {**s, "favor": False})
    assert "$9.00" in s3.frase("Bitcoin", {**s, "sl": 49100.0})
    assert "no acompaña" in s3.frase("Bitcoin", {**s, "ha": -1})


def test_la_jefa_corre_solo_el_sencillo(monkeypatch):
    import ballena_analista as ba
    llamadas = []
    monkeypatch.setattr(ba, "ronda_sencillo", lambda *x, **k: llamadas.append("sencillo"))
    for otra in ("ronda_4en1", "ronda_3en1", "ronda_gatillo_3en1", "ronda_jefa"):
        monkeypatch.setattr(ba, otra, lambda *x, otra=otra, **k: llamadas.append(otra))
    ba.correr_jefa(argparse.Namespace(estado="/tmp/no-existe-sencillo.json", estado_riki="", ping=False, enviar=False, una_vez=True, minutos=0))
    assert ba.SOLO_SENCILLO and llamadas == ["sencillo"]
