import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import maquina_tiempo as mt  # noqa: E402
import tres_en_uno as t3  # noqa: E402


def velas(n=5000, semilla=3):
    g = np.random.default_rng(semilla)
    c = 50000 + np.cumsum(g.normal(0, 60, n))
    o = np.r_[c[0], c[:-1]]
    h, l = np.maximum(o, c) + g.uniform(5, 60, n), np.minimum(o, c) - g.uniform(5, 60, n)
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": g.uniform(1, 30, n)},
                        index=pd.date_range("2026-10-01", periods=n, freq="15min", tz="UTC"))


@pytest.fixture(autouse=True)
def limpio():
    mt._CASOS.clear()
    mt._INTENTO.clear()


def test_sl_igual_al_plan_del_bot():
    df = velas(3000)
    planes = {df.index[s["i"]]: s["plan"] for s in t3.calcular(df)["sucesos"] if s["tipo"] == "senal" and s.get("plan")}
    vistos = [(k, planes[k["t"]]) for k in mt.casos(df) if k["t"] in planes]
    assert len(vistos) > 5 and all(k["sl"] == pytest.approx(p["sl"]) for k, p in vistos)


def test_escenarios_diez_mil_repetibles_y_en_orden():
    sube = [(1.0, 1.1, -0.1)] * 100
    po, ps, media, fin = mt.simular(sube, 1, 1.0, 3.0)
    assert (po, ps, media, len(fin)) == (100, 0, 3.0, 10000) and fin[0] == pytest.approx(10)
    assert mt.simular(sube, -1, 1.0, 3.0)[:3] == (0, 100, -1.0)
    assert mt.simular([(0.0, 5.0, -5.0)], 1, 1.0, 3.0)[1] == 100        # toca los dos: cuenta el SL
    mezcla = [(1.0, 1.2, -0.3), (-1.0, 0.3, -1.2)] * 50
    assert mt.simular(mezcla, 1, 2.0, 6.0)[:3] == mt.simular(mezcla, 1, 2.0, 6.0)[:3]


def test_no_mira_el_futuro_y_sin_historia_no_frena():
    df = velas()
    s = [x for x in t3.calcular(df)["sucesos"] if x["tipo"] == "senal"][-3]
    corte = df.iloc[:s["i"] + 1]
    assert mt.texto("Bitcoin", "15m", s["d"], s["favor"], corte) is None
    assert mt.preparar(["Bitcoin"], ["15m"], lambda n, tf, limite=None: corte) == ("Bitcoin", "15m")
    a = mt.leer("Bitcoin", "15m", s["d"], s["favor"], corte)
    assert a["obj"] + a["sl"] > 5 and a["p5"] < a["p50"] < a["p95"]
    assert mt.preparar(["Bitcoin"], ["15m"], None) is None               # ya está al día


def test_sale_en_el_mensaje_y_si_falla_sale_igual(monkeypatch):
    monkeypatch.setattr(t3, "MERCADOS", ["Bitcoin"])
    monkeypatch.setattr(t3, "TFS", ["15m"])
    df = velas(900)
    i = [e for e in t3.calcular(df)["sucesos"] if e["tipo"] == "senal" and e["i"] > 600][0]["i"]

    def falla(*a):
        raise ValueError("x")
    for maquina, esta in ((lambda *a: "⏳ PRUEBA", True), (falla, False)):
        mem, msgs = type("M", (), {"d": {}})(), []
        for k in (i, i + 1):
            t3.ronda(mem, lambda m, x: msgs.append(m) or True, True, lambda n: n, lambda c, tf, k=k: df.iloc[:k],
                     ahora=df.index[k - 1] + pd.Timedelta(minutes=15, seconds=5), maquina=maquina)
        assert len(msgs) == 1 and ("⏳ PRUEBA" in msgs[0]) is esta


def test_porcentaje_proyeccion_y_margen_de_suerte():
    df = velas()
    s = [x for x in t3.calcular(df)["sucesos"] if x["tipo"] == "senal"][-3]
    corte = df.iloc[:s["i"] + 1]
    mt.preparar(["Bitcoin"], ["15m"], lambda n, tf, limite=None: corte)
    k = mt._CASOS["Bitcoin", "15m"][1]
    iguales = [x for x in k if x["d"] == s["d"] and x["favor"] == s["favor"] and x["t"] < corte.index[-1]]
    assert len(iguales) >= 26
    for i, x in enumerate(iguales):                    # 9 de 26 (+0,38R) con 3R puede ser suerte
        x["res"] = 0 if i >= 26 else 1 if i < 9 else -1
    r = mt.leer("Bitcoin", "15m", s["d"], s["favor"], corte)
    assert r["real"] > 0.2 and r["que"].startswith("moneda al aire") and 0 <= r["sube"] <= 100
    tx = mt.texto("Bitcoin", "15m", s["d"], s["favor"], corte)
    assert "Sube" in tx and "Baja" in tx and "Proyección en 15 horas" in tx
    for x in iguales:
        x["res"] = -1
    assert mt.leer("Bitcoin", "15m", s["d"], s["favor"], corte)["que"].startswith("en contra")
