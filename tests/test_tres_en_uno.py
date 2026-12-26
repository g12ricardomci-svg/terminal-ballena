import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tres_en_uno as t3  # noqa: E402


@pytest.fixture(autouse=True)
def _un_mercado(monkeypatch):
    monkeypatch.setattr(t3, "MERCADOS", ["Bitcoin"])


def velas(n=900, semilla=3, freq="15min"):
    g = np.random.default_rng(semilla)
    c = 50000 + np.cumsum(g.normal(0, 60, n)) + 1500 * np.sin(np.arange(n) / 45)
    o = np.r_[c[0], c[:-1]]
    h, l = np.maximum(o, c) + g.uniform(5, 60, n), np.minimum(o, c) - g.uniform(5, 60, n)
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": g.uniform(1, 30, n)},
                        index=pd.date_range("2026-12-01", periods=n, freq=freq, tz="UTC"))


class Mem:
    def __init__(self):
        self.d = {}


def correr(df, mem, k, enviar):
    corte = df.iloc[:k]
    ahora = corte.index[-1] + pd.Timedelta(minutes=15, seconds=5)
    return t3.ronda(mem, enviar, True, lambda n: n, lambda c, tf: corte, ahora=ahora)


def test_no_repinta():
    df = velas()
    todo = [(e["i"], e["tipo"], e.get("favor"), e.get("fin")) for e in t3.calcular(df)["sucesos"]]
    for k in (600, 700, 850):
        parte = [(e["i"], e["tipo"], e.get("favor"), e.get("fin")) for e in t3.calcular(df.iloc[:k])["sucesos"]]
        assert parte == [x for x in todo if x[0] < k]


def test_plan_solo_con_color_y_bien_puesto():
    ev = [e for s in range(6) for e in t3.calcular(velas(semilla=s))["sucesos"] if e["tipo"] == "senal"]
    assert any(e["favor"] for e in ev) and any(not e["favor"] for e in ev)
    for e in ev:
        assert ("plan" in e) == e["favor"]
        if e["favor"]:
            p = e["plan"]
            assert (p["e"] - p["sl"]) * e["d"] > 0
            assert (p["tp"] - p["e"]) == pytest.approx(3 * (p["e"] - p["sl"]))


def test_ronda_manda_cada_senal_una_vez():
    df, mem, msgs = velas(), Mem(), []
    for k in range(600, 900):
        correr(df, mem, k, lambda m, x: msgs.append(m) or True)
        correr(df, mem, k, lambda m, x: msgs.append(m) or True)
    esperadas = [e for e in t3.calcular(df)["sucesos"] if e["tipo"] == "senal" and e["i"] >= 600]
    senales = [m for m in msgs if "BUY" in m or "SELL" in m]
    assert len(senales) == len(esperadas) > 0
    assert all("· Bitcoin 15M" in m.split("\n")[0] and len(m.split("\n")) <= 9 for m in msgs)


def test_mensaje_largo_sigue_guardado(monkeypatch):
    monkeypatch.setattr(t3, "MENSAJE_CORTO", False)
    df, mem, msgs = velas(), Mem(), []
    for k in range(600, 900):
        correr(df, mem, k, lambda m, x: msgs.append(m) or True)
    msgs = [m for m in msgs if not m.startswith("🚦")]
    assert msgs and all(m.startswith("3 EN 1 · Bitcoin · 15M") for m in msgs)


def test_semaforo_avisa_cada_vez_que_se_prende():
    df, mem, msgs = velas(), Mem(), []
    for k in range(600, 900):
        correr(df, mem, k, lambda m, x: msgs.append(m) or True)
    r = t3.calcular(df)
    d, ch = r["decision"], r["chand"]
    prende = [i for i in range(600, 899) if d[i] and d[i] != d[i - 1] and ch[i] == ch[i - 1]]
    assert len([m for m in msgs if m.startswith("🚦")]) == len(prende) > 0


def test_si_telegram_falla_se_reintenta():
    df = velas()
    i = [e for e in t3.calcular(df)["sucesos"] if e["tipo"] == "senal" and e["i"] > 600][0]["i"]
    mem, msgs = Mem(), []
    correr(df, mem, i, lambda m, x: True)
    assert correr(df, mem, i + 1, lambda m, x: False) == 0
    assert correr(df, mem, i + 1, lambda m, x: msgs.append(m) or True) >= 1 and msgs


def test_senal_vieja_no_se_manda():
    df = velas()
    i = [e for e in t3.calcular(df)["sucesos"] if e["tipo"] == "senal" and e["i"] > 600][0]["i"]
    mem, msgs = Mem(), []
    correr(df, mem, i, lambda m, x: True)
    t3.ronda(mem, lambda m, x: msgs.append(m) or True, True, lambda n: n, lambda c, tf: df.iloc[:i + 1],
             ahora=df.index[i] + pd.Timedelta(hours=2))
    assert not msgs


def test_la_jefa_corre_solo_el_3en1(monkeypatch):
    import argparse
    import ballena_analista as ba
    vistos = []
    monkeypatch.setattr(ba, "ronda_3en1", lambda *a, **k: vistos.append("3en1"))
    for f in ("ronda_jefa", "ronda_estrella", "ronda_mapa_divino", "ronda_vela_mecha", "ronda_la_trampa", "preparar_riki"):
        monkeypatch.setattr(ba, f, lambda *a, _f=f, **k: vistos.append(_f))
    ba.correr_jefa(argparse.Namespace(estado="/tmp/no-existe-3en1.json", estado_riki="", ping=False, enviar=False,
                                      una_vez=True, minutos=0, panel=0))
    assert vistos == ["3en1"]


def test_un_mercado_caido_no_frena_a_los_otros(monkeypatch):
    monkeypatch.setattr(t3, "MERCADOS", ["Oro (XAU)", "Bitcoin", "Ethereum"])
    df = velas()
    i = [e for e in t3.calcular(df)["sucesos"] if e["tipo"] == "senal" and e["i"] > 600][0]["i"]
    mem, msgs = Mem(), []

    def fuente(c, k):
        if c == "Oro (XAU)":
            raise RuntimeError("caida")
        return df.iloc[:k]
    for k in (i, i + 1):
        t3.ronda(mem, lambda m, x: msgs.append(m) or True, True, lambda n: n, lambda c, tf, k=k: fuente(c, k),
                 ahora=df.index[k - 1] + pd.Timedelta(minutes=16))
    assert any("Bitcoin" in m for m in msgs) and any("Ethereum" in m for m in msgs)


def test_oro_sin_velas_de_fin_de_semana(monkeypatch):
    import ballena_analista as ba
    import fuente_spot as fs
    monkeypatch.setattr(fs, "velas", lambda n, tf, ahora=None: velas(1500))
    df = ba.velas_3en1("Oro (XAU)", "15m", ahora="2026-12-20")
    assert 0 < len(df) < 1500 and not (df.index.tz_convert("America/New_York").weekday == 5).any()


def test_riesgo_del_oro_usa_100_onzas():
    p = {"e": 3640.0, "sl": 3630.0, "tp": 3670.0, "d": 1, "i": 0}
    assert "$10.00" in t3._plan_txt("Oro (XAU)", p, str) and "$0.10" in t3._plan_txt("Ethereum", p, str)
