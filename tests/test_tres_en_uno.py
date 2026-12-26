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
    monkeypatch.setattr(ba, "ronda_gatillo_3en1", lambda *a, **k: vistos.append("gatillo"))
    for f in ("ronda_jefa", "ronda_estrella", "ronda_mapa_divino", "ronda_vela_mecha", "ronda_la_trampa", "preparar_riki"):
        monkeypatch.setattr(ba, f, lambda *a, _f=f, **k: vistos.append(_f))
    ba.correr_jefa(argparse.Namespace(estado="/tmp/no-existe-3en1.json", estado_riki="", ping=False, enviar=False,
                                      una_vez=True, minutos=0, panel=0))
    assert vistos == ["3en1", "gatillo"]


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


# ───── entrada: 5m + 1m ─────
def _agrupar(df, regla):
    return df.resample(regla).agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def _mercado_1m(semilla=1, n=9000):
    g = np.random.default_rng(semilla)
    c = 50000 + np.cumsum(g.normal(0, 14, n)) + 900 * np.sin(np.arange(n) / 500)
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) + g.uniform(1, 12, n), "low": np.minimum(o, c) - g.uniform(1, 12, n),
                         "close": c, "volume": g.exponential(5, n)}, index=pd.date_range("2026-12-01", periods=n, freq="1min", tz="UTC"))


def _simular(m1, desde, enviar):
    mem = Mem()
    todo = {"1m": (m1, 1), "5m": (_agrupar(m1, "5min"), 5), "15m": (_agrupar(m1, "15min"), 15)}
    for k in range(desde, len(m1)):
        ahora = m1.index[k - 1] + pd.Timedelta(minutes=1, seconds=2)

        def velas(c, tf):
            d, m = todo[tf]
            return d.iloc[:d.index.searchsorted(ahora - pd.Timedelta(minutes=m), side="right")].iloc[-600:]
        t3.ronda_gatillo(mem, enviar, True, velas, ahora=ahora)
    return mem


def test_gatillo_entra_y_avisa_el_final_una_vez():
    m1, msgs = _mercado_1m(), []
    _simular(m1, 7600, lambda m, x: msgs.append(m) or True)
    entradas = [m for m in msgs if m.startswith("⚡")]
    finales = [m for m in msgs if m.startswith(("🛑", "🎯"))]
    assert entradas and len(entradas) - len(finales) in (0, 1)
    for a, b in zip(msgs, msgs[1:]):                          # nunca dos entradas seguidas sin cerrar la primera
        assert a.startswith("⚡") != b.startswith("⚡")


def test_gatillo_pide_direccion_zona_y_giro():
    idx = pd.date_range("2026-12-01", periods=120, freq="1min", tz="UTC")
    c = np.r_[np.full(100, 100.0), np.linspace(100, 90, 15), 92, 95, 99, 103, 106]
    df1 = pd.DataFrame({"open": c, "high": c + .2, "low": c - .2, "close": c, "volume": 1.0}, index=idx)
    g = t3.chandelier(df1.high.to_numpy(), df1.low.to_numpy(), df1.close.to_numpy())
    i = max(k for k in range(1, 120) if g[k] > g[k - 1])
    v = np.full(40, 1.0)
    v[20] = 9
    b = np.r_[np.linspace(110, 90, 21), np.linspace(91, 105, 19)]
    df5 = pd.DataFrame({"open": b, "high": b + 1, "low": b - 1, "close": b, "volume": v}, index=idx[:40])
    assert t3.zonas(df5)[0]                                   # hay un piso en 89-90
    p = t3.buscar_gatillo(1, df5, df1, i)
    assert p and p["sl"] < 89 and p["tp"] - p["e"] == pytest.approx(1.5 * (p["e"] - p["sl"]))
    assert t3.buscar_gatillo(0, df5, df1, i) is None and t3.buscar_gatillo(-1, df5, df1, i) is None
    assert t3.buscar_gatillo(1, df5, df1, i - 1) is None      # sin giro no hay gatillo
    df5["low"] -= 60
    df5["high"] -= 60
    assert t3.buscar_gatillo(1, df5, df1, i) is None          # sin tocar la zona no hay gatillo


def test_gatillo_si_telegram_falla_no_queda_abierta():
    mem = _simular(_mercado_1m(), 8000, lambda m, x: False)
    assert not mem.d["tres_en_uno_gatillo"]["Bitcoin"].get("op")
