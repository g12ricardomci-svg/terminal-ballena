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
    plan, lectura, _ = mt.texto("Bitcoin", "15m", s["d"], s["favor"], corte)
    assert "SL" in plan and "cargando" in plan and "Arriesgas" in lectura       # sin historia, el SL llega igual
    assert mt.preparar(["Bitcoin"], ["15m"], lambda n, tf, limite=None: corte) == ("Bitcoin", "15m")
    a = mt.leer("Bitcoin", "15m", s["d"], s["favor"], corte)
    assert a["p5"] < a["p50"] < a["p95"]
    assert mt.preparar(["Bitcoin"], ["15m"], None) is None               # ya está al día


def test_sale_en_el_mensaje_y_si_falla_sale_igual(monkeypatch):
    monkeypatch.setattr(t3, "MERCADOS", ["Bitcoin"])
    monkeypatch.setattr(t3, "TFS", ["15m"])
    monkeypatch.setattr(t3, "MENSAJE_MINI", False)
    df = velas(900)
    i = [e for e in t3.calcular(df)["sucesos"] if e["tipo"] == "senal" and e["i"] > 600][0]["i"]

    def falla(*a):
        raise ValueError("x")
    for maquina, esta in ((lambda *a: ("🎯 TP 9\n🛑 SL 1", "⏳ PRUEBA", None), True), (falla, False)):
        mem, msgs = type("M", (), {"d": {}})(), []
        for k in (i, i + 1):
            t3.ronda(mem, lambda m, x: msgs.append(m) or True, True, lambda n: n, lambda c, tf, k=k: df.iloc[:k],
                     ahora=df.index[k - 1] + pd.Timedelta(minutes=15, seconds=5), maquina=maquina)
        assert len(msgs) == 1 and ("⏳ PRUEBA" in msgs[0]) is esta
        if esta:                                       # el TP y el SL van arriba, y no sale el objetivo viejo
            assert msgs[0].split("\n")[2:4] == ["🎯 TP 9", "🛑 SL 1"] and "📋" not in msgs[0]


def preparada(sube, d=1, n=30):
    """Señal real de lado d, con n casos inventados que avanzan `sube` ATR por pedazo."""
    df = velas()
    s = [x for x in t3.calcular(df)["sucesos"] if x["tipo"] == "senal" and x["d"] == d and x["i"] > 1000][-1]
    corte = df.iloc[:s["i"] + 1]
    k = {"d": d, "favor": s["favor"], "t": df.index[0], "trozos": [(sube, max(sube, 0) + 0.1, min(sube, 0) - 0.1)] * 10}
    mt._CASOS["Bitcoin", "15m"] = (0, [k] * n)
    return s, corte


@pytest.mark.parametrize("d", [1, -1])
def test_tp_es_la_linea_amarilla_y_sl_del_otro_lado(d):
    s, corte = preparada(0.3 * d, d)
    r = mt.leer("Bitcoin", "15m", d, s["favor"], corte)
    atr = mt.casos(corte)[-1]["atr"]
    assert r["tp"] == pytest.approx(r["e"] + 3 * d * atr) and (r["e"] - r["sl"]) * d > 0
    assert (r["po"], r["ganan"], r["pierden"]) == (100, 30, 0) and r["que"].startswith("a favor")
    plan, lectura, freno = mt.texto("Bitcoin", "15m", d, s["favor"], corte)
    assert [x.split()[0] for x in plan.split("\n")] == ["🎯", "🛑"] and "Ganas" in lectura and (freno is None or "NO" in freno) and "Sube" in lectura and "15 horas" in lectura


@pytest.mark.parametrize("d", [1, -1])
def test_linea_en_contra_no_inventa_tp(d):
    s, corte = preparada(-0.3 * d, d)
    assert mt.leer("Bitcoin", "15m", d, s["favor"], corte)["tp"] is None
    plan, lectura, freno = mt.texto("Bitcoin", "15m", d, s["favor"], corte)
    assert "va en contra" in freno and "NO ENTRES" in freno and "Sin TP" in plan and "🛑 SL" in plan and "Toca primero" not in lectura


def test_casos_reales_en_orden_y_pocos_casos():
    k = lambda *t: {"trozos": list(t)}  # noqa: E731
    casos = [k((0, 2, 0)), k((0, 0, -1)), k((0, 2, -1)), k((0.5, 0.6, 0))]
    assert mt._reales(casos, 1, 1.0, 2.0) == [(True, False, 2.0), (False, True, -1.0), (False, True, -1.0), (False, False, 0.5)]
    s, corte = preparada(0.3, 1, 12)
    assert mt.leer("Bitcoin", "15m", 1, s["favor"], corte)["que"].startswith("pocos casos")


@pytest.mark.parametrize("freno", [None, "NO ENTRES: x", "ESPERA: y"])
def test_mensaje_corto_cinco_lineas(monkeypatch, freno):
    monkeypatch.setattr(t3, "MERCADOS", ["Bitcoin"])
    monkeypatch.setattr(t3, "TFS", ["15m"])
    df = velas(900)
    i = [e for e in t3.calcular(df)["sucesos"] if e["tipo"] == "senal" and e["i"] > 600][0]["i"]
    mem, msgs = type("M", (), {"d": {}})(), []
    for k in (i, i + 1):
        t3.ronda(mem, lambda m, x: msgs.append(m) or True, True, lambda n: n, lambda c, tf, k=k: df.iloc[:k],
                 ahora=df.index[k - 1] + pd.Timedelta(minutes=15, seconds=5), maquina=lambda *a: ("🎯 TP 9\n🛑 SL 1", "⏳ LARGO", freno))
    lin = msgs[0].split("\n")
    assert len(msgs) == 1 and len(lin) == 5 and "Entrada" in lin[1] and lin[2:4] == ["🎯 TP 9", "🛑 SL 1"] and lin[4].startswith("👉")
    if freno and freno.startswith("NO"):
        assert lin[4] == "👉 NO ENTRES: x"
    else:
        assert "NO ENTRES" not in lin[4]
