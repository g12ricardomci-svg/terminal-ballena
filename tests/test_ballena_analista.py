# -*- coding: utf-8 -*-
"""Tests de Ballena Analista (sin red ni Telegram)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ballena_analista as ba  # noqa: E402


def velas(n=6000, semilla=3, deriva=0.0, freq="1h", base=20000.0):
    rng = np.random.default_rng(semilla)
    c = base + np.cumsum(rng.normal(deriva, 10, n))
    o = np.r_[c[0], c[:-1]] + rng.normal(0, 2, n)
    return pd.DataFrame(dict(open=o, high=np.maximum(o, c) + rng.exponential(5, n),
                             low=np.minimum(o, c) - rng.exponential(5, n), close=c, volume=rng.uniform(50, 150, n)),
                        index=pd.date_range("2025-11-01", periods=n, freq=freq, tz="UTC"))


def externos():
    return {k: velas(700, semilla=i + 10, freq="1D", base=b) for i, (k, b) in
            enumerate((("VIX", 200.0), ("DXY", 1000.0), ("BONO10", 400.0), ("NAS", 20000.0)))}


def test_eficiencia_y_memoria():
    assert ba.eficiencia(np.arange(30.0)) == 1.0
    assert ba.eficiencia(np.tile([0.0, 1.0], 20)) < 0.1
    rng = np.random.default_rng(0)
    tendencia = np.exp(np.cumsum(np.convolve(rng.normal(0, 0.01, 3000), np.ones(10) / 10, "same")))
    reversion = 100 + np.tile([0.0, 1.0], 1500) + rng.normal(0, 0.01, 3000)
    assert ba.cociente_varianzas(tendencia) > 1.5 and ba.cociente_varianzas(reversion) < 0.5


def test_momentum_z():
    sube = np.exp(np.linspace(0, 0.5, 300) + np.random.default_rng(1).normal(0, 0.01, 300))
    assert ba.momentum_z(sube, 20) > 0 and ba.momentum_z(sube[::-1], 60) < 0


def test_walk_forward_no_inventa_ventaja_en_ruido():
    h1 = velas()
    wf = ba.walk_forward(ba.rasgos(h1), ba.objetivo(h1))
    assert wf["n"] > 1000 and not wf["ventaja"]


def test_walk_forward_detecta_ventaja_real():
    h1 = velas()
    F = ba.rasgos(h1)
    y = (F["r4"] + np.random.default_rng(5).normal(0, 0.5, len(F)) > 0).astype(float).where(F["r4"].notna())
    wf = ba.walk_forward(F, y)
    assert wf["ventaja"] and wf["acierto"] > 0.7


def test_niveles_ordenados():
    h1 = velas()
    n = ba.niveles(h1)
    p = n["precio"]
    assert all(x > p for _, x in n["resistencias"]) and all(x < p for _, x in n["soportes"])
    r = [x for _, x in n["resistencias"]]
    assert r == sorted(r)


def test_sesgo_alcista_cuando_todo_sube():
    tend = {"tf": {"1D": 1, "4H": 1, "1H": 1}, "mom20": 1.5, "mom60": 2.0, "z4h": 0.5}
    inter = [{"favorece": 1}, {"favorece": 1}]
    s = ba.sesgo(tend, inter, {"ventaja": False, "prob": 0.5}, {"tipo": "TENDENCIA"})
    assert s["dir"] == 1 and s["score"] >= 50 and s["acuerdo"] == s["votos"]
    s2 = ba.sesgo({**tend, "tf": {"1D": -1, "4H": -1, "1H": -1}, "mom20": -1, "mom60": -1}, [],
                  {"ventaja": True, "prob": 0.3}, {"tipo": "RANGO"})
    assert s2["dir"] == -1


def test_lectura_completa_y_mensaje():
    h1 = velas(deriva=1.0)
    diario = velas(700, semilla=9, deriva=5.0, freq="1D")
    for familia in ("indice", "oro", "cripto"):
        L = ba.leer("NASDAQ 100", h1, diario, externos(), familia)
        t = ba.texto(L)
        for clave in ("SESGO", "Régimen", "Volatilidad", "Tendencia", "Intermercado", "Próximas horas",
                      "Modelo cuantitativo", "Escenario principal", "Qué encaja hoy"):
            assert clave in t, clave
        assert len(L["inter"]) == 3


def test_horario_de_envio():
    assert ba.toca_enviar(pd.Timestamp("2026-12-07 13:45", tz="UTC"))       # lunes 08:45 NY
    assert ba.toca_enviar(pd.Timestamp("2026-12-07 07:45", tz="UTC"))       # lunes 02:45 NY
    assert not ba.toca_enviar(pd.Timestamp("2026-12-07 16:45", tz="UTC"))
    assert not ba.toca_enviar(pd.Timestamp("2026-12-06 13:45", tz="UTC"))   # domingo
