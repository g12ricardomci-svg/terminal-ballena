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


# ----------------------------------------------------------------- la jefa, noticias y capital
def voto(ballena="Dorada", d=1, ev=0.2, tf="15m", e=100.0, tp=110.0, sl=95.0, practica=False, k=0):
    return ba.normalizar(ballena, {"dir": d, "entrada": e, "tp": tp, "sl": sl, "tf": tf, "estrategia": f"x_{tf}",
                                   "hist": {"ev": ev}, "practica": practica, "id": f"id{k}", "vela": "t"})


def test_normalizar_entiende_todas_las_ballenas():
    v = ba.normalizar("EMAs", {"dir": "SHORT", "entrada": 10.0, "tp1": 8.0, "sl": 11.0, "tf": "5m", "id": "a"})
    assert v["dir"] == -1 and v["tp"] == 8.0 and v["peso"] == 1.0
    r = ba.normalizar("Riki CRT", {"dir": 1, "entrada": 10.0, "tp": 12.0, "sl": 9.0, "practica": True,
                                    "plan": {"tp": 13.0, "sl": 9.5}})
    assert r["tp"] == 13.0 and r["sl"] == 9.5 and r["peso"] == 0.6


def test_decidir():
    fuerte = ba.decidir([voto(), voto("Riki CRT", k=1)], {"dir": 1})
    assert fuerte["tipo"] == "decision" and fuerte["estrellas"] == 3 and fuerte["plan"]["ballena"] == "Dorada"
    assert ba.decidir([voto()], {"dir": 1})["estrellas"] == 2
    assert ba.decidir([voto()], {"dir": 0})["tipo"] == "descartada"                 # sola y sin contexto
    assert ba.decidir([voto(), voto("EMAs", k=1)], {"dir": -1})["tipo"] == "descartada"   # contra la lectura
    assert ba.decidir([voto(), voto("EMAs", d=-1, e=100, tp=90, sl=105, k=1)], {"dir": 1})["tipo"] == "descartada"
    assert ba.decidir([voto(tp=90.0)], {"dir": 1})["tipo"] == "descartada"         # TP del lado equivocado
    assert ba.decidir([], {"dir": 1}) is None


def test_seguir_operacion():
    idx = pd.date_range("2026-12-07 14:00", periods=4, freq="5min", tz="UTC")
    v = pd.DataFrame({"high": [101, 104, 111, 100], "low": [99, 98, 103, 90], "close": [100, 103, 110, 95]}, index=idx)
    ab = {"dir": 1, "tp": 110.0, "sl": 95.0, "t": str(idx[0])}
    assert ba.seguir(ab, v) == "tp"
    assert ba.seguir({**ab, "sl": 98.5}, v) == "sl"
    assert ba.seguir({**ab, "tp": 200.0, "sl": 50.0}, v) is None


def test_sentimiento_de_titulares():
    assert ba.puntuar("Nasdaq surges to record high as Fed signals rate cut", "indice") == 1
    assert ba.puntuar("Stocks plunge as recession fears grow", "indice") == -1
    assert ba.puntuar("Stocks plunge as war fears grow", "oro") == 1                # refugio
    lista = [{"titulo": t, "hora": pd.Timestamp.now("UTC")} for t in
             ["Bitcoin surges", "Bitcoin jumps to record high", "Bitcoin rallies", "Bitcoin gains", "Bitcoin falls"]]
    s = ba.sentimiento("Bitcoin", "cripto", lista)
    assert s["dir"] == 1 and s["alcistas"] == 4 and s["bajistas"] == 1
    assert ba.es_importante("Powell says Fed will hold rates") and not ba.es_importante("Apple launches a phone")


def test_bloqueo_por_noticia_fuerte():
    ahora = pd.Timestamp("2026-12-07 13:20", tz="UTC")
    ev = [{"titulo": "CPI", "pais": "USD", "hora": pd.Timestamp("2026-12-07 13:30", tz="UTC")},
          {"titulo": "ZEW", "pais": "EUR", "hora": pd.Timestamp("2026-12-07 15:00", tz="UTC")}]
    b, prox = ba.noticia_cerca("NASDAQ 100", ev, ahora)
    assert b["titulo"] == "CPI" and prox["titulo"] == "CPI"
    b, prox = ba.noticia_cerca("NASDAQ 100", ev, pd.Timestamp("2026-12-07 14:00", tz="UTC"))
    assert b is None and prox is None                                                  # el ZEW es de Europa
    assert ba.noticia_cerca("DAX (GER40)", ev, pd.Timestamp("2026-12-07 14:50", tz="UTC"))[0]["titulo"] == "ZEW"


def test_lotes_con_interes_compuesto():
    assert ba.lotes_para(50, 0.5) == 0.02          # 2 % de 50 = $1 -> 0,02 lotes si 0,01 arriesga $0,50
    assert ba.lotes_para(100, 0.5) == 0.04         # la cuenta crece -> crecen los lotes
    assert ba.lotes_para(50, 3.0) == 0.01          # minimo 0,01


def test_ronda_jefa_completa(tmp_path, monkeypatch):
    enviados = []
    monkeypatch.setattr(ba, "enviar", lambda m, mandar=True: enviados.append(m))
    monkeypatch.setattr(ba, "calendario", lambda: [])
    monkeypatch.setattr(ba.bd, "mercado_abierto", lambda tipo, ahora=None: True)
    monkeypatch.setattr(ba, "MERCADOS", {"NASDAQ 100": ba.MERCADOS["NASDAQ 100"]})
    monkeypatch.setattr(ba, "recolectar", lambda n, ahora=None: ([voto(), voto("Riki CRT", k=1)], {}))
    L = {"sesgo": {"dir": 1, "etiqueta": "ALCISTA", "score": 40}, "reg": {"tipo": "TENDENCIA"},
         "vol": {"nivel": "normal"}, "estrategia": "giros", "noticias": None, "proxima": None}
    monkeypatch.setattr(ba, "lectura_cacheada", lambda n, max_min=60: L)
    mem = ba.Memoria(str(tmp_path / "e.json"))
    assert ba.ronda_jefa(mem) == 1 and "DECISIÓN FUERTE" in enviados[-1] and "Capital $50.00" in enviados[-1]
    assert ba.ronda_jefa(mem) == 0                  # una operacion a la vez y sin repetir
    idx = pd.date_range(pd.Timestamp.now("UTC").floor("5min") + pd.Timedelta(minutes=5), periods=2, freq="5min")
    monkeypatch.setattr(ba.bd, "obtener", lambda c, tf: pd.DataFrame(
        {"open": [100, 100], "high": [101, 111], "low": [99, 99], "close": [100, 110], "volume": [1, 1]}, index=idx))
    monkeypatch.setattr(ba.bd, "solo_cerradas", lambda df, tf, ahora=None: df)
    ba.ronda_jefa(mem)
    assert "LLEGÓ AL TP" in enviados[-1] and mem.d["capital"] > 50


def test_palabras_completas_no_dentro_de_otras():
    assert ba.puntuar("Warren Buffett paid only one dividend", "indice") == 0
    assert ba.puntuar("Gold Rate Today in Kanpur Urban", "oro") == 0
    assert not ba.es_importante("In 1967, Warren Buffett paid Berkshire shareholders 10 cents")
    assert ba.puntuar("Stocks fell as Nasdaq tumbles", "indice") == -1
    assert ba.puntuar("Bitcoin rallied after ETF approval", "cripto") == 1
    assert ba.es_importante("Fed holds rates steady") and ba.es_importante("Hackers drain exchange")
