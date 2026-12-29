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
    monkeypatch.setattr(t3, "TFS", ["15m"])
    for k in ("AVISO_FIN", "AVISO_SEMAFORO", "AVISO_GATILLO", "AVISO_PREPARATE"):
        monkeypatch.setattr(t3, k, True)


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


def test_ronda_manda_cada_senal_una_vez(monkeypatch):
    monkeypatch.setattr(t3, "MENSAJE_MINI", False)          # aquí se revisa el mensaje con los 3 puntos
    df, mem, msgs = velas(), Mem(), []
    for k in range(600, 900):
        correr(df, mem, k, lambda m, x: msgs.append(m) or True)
        correr(df, mem, k, lambda m, x: msgs.append(m) or True)
    esperadas = [e for e in t3.calcular(df)["sucesos"] if e["tipo"] == "senal" and e["i"] >= 600]
    senales = [m for m in msgs if "BUY" in m or "SELL" in m]
    assert len(senales) == len(esperadas) > 0
    assert all("· Bitcoin 15M" in m.split("\n")[0] and len(m.split("\n")) <= 8 for m in msgs)
    assert all(" 15m" in m and " 5m" in m and " 1m" in m and "🧭" in m and "📏" in m and "👉" in m for m in senales)
    assert all(m.split("\n")[0].count("⭐") == m.count("✅") for m in senales)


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
    monkeypatch.setattr(ba, "SOLO_SENCILLO", False)
    monkeypatch.setattr(ba, "SOLO_4EN1", False)              # el 3 en 1 está guardado: aquí se prende para probarlo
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
    msgs = [m for m in msgs if not m.startswith("📍")]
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


def test_tres_puntos_dicen_lo_mismo_que_el_gatillo():
    """Si el bot da la ENTRADA en una vela de 1m, los tres puntos tienen que pasar en esa misma vela."""
    m1 = _mercado_1m()
    m5, m15 = _agrupar(m1, "5min"), _agrupar(m1, "15min")
    r = t3.calcular(m15)
    giros, vistos = t3.chandelier(*(m1[k].to_numpy(float) for k in ("high", "low", "close"))), 0
    for i in range(6014, len(m1), 15):                        # cierres de 15m
        d5, d1, k = m5.iloc[:(i + 1) // 5], m1.iloc[:i + 1], (i + 1) // 15 - 1
        for d in (1, -1):
            p = t3.tres_puntos(d, r, k, d5, d1.iloc[-900:], str)
            assert p[0][1] == (int(r["decision"][k]) == d)
            if t3.buscar_gatillo(int(r["decision"][k]), d5, d1, i, giros) and r["decision"][k] == d:
                vistos += 1
                assert p[0][1] and p[2][1] and (p[1][1] or "se alejó" in p[1][2])
            if p[2][1]:
                assert giros[i] == d


def test_tres_puntos_sin_datos_no_se_cae():
    r = t3.calcular(velas())
    p = t3.tres_puntos(1, r, 800, None, None, str)
    assert p[1][1] is None and p[2][1] is None and "❔" in t3._puntos_txt(p)


def test_spread_dice_si_la_entrada_sirve():
    assert t3._spread_txt("Bitcoin", 95.4).startswith("❌") and "18 %" in t3._spread_txt("Bitcoin", 95.4)
    assert t3._spread_txt("Bitcoin", 180).startswith("✅")
    assert "no entres" in t3._spread_txt("Oro (XAU)", 9)      # sin su spread todavía


def test_si_ya_se_alejo_del_piso_no_hay_estrella():
    n = 120
    c = np.full(n, 100.0)
    v = np.full(n, 1.0)
    c[60:71], c[70:81], v[70] = np.linspace(100, 90, 11), np.linspace(90, 100, 11), 9
    df = pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c, "volume": v},
                      index=pd.date_range("2026-12-01", periods=n, freq="5min", tz="UTC"))
    df.iloc[-1, df.columns.get_loc("low")] = 89.5             # la mecha tocó el piso (89-90) y el precio se fue
    r = {"azul": [1], "cortas": [1], "chand": [1], "fuerza": [1], "adx": [30.0]}
    lejos = t3.tres_puntos(1, r, 0, df, None, str)[1]
    assert lejos[0] == "5m" and lejos[1] is False and "se alejó" in lejos[2]
    df.iloc[-1, df.columns.get_loc("close")] = 90.5
    assert t3.tres_puntos(1, r, 0, df, None, str)[1][1] is True


def test_dice_si_llegamos_tarde():
    p = {"d": 1, "e": 110.0, "sl": 100.0, "tp": 125.0, "min": 6}
    assert "A tiempo" in t3._tarde_txt({**p, "mov": 3.0}, str) and "Un poco tarde" in t3._tarde_txt({**p, "mov": 7.5}, str)
    assert "⏱ Tarde: ya subió 14.00 en 6 min" in t3._tarde_txt({**p, "mov": 14.0}, str)
    m1 = _mercado_1m()
    msgs = []
    _simular(m1, 8000, lambda m, x: msgs.append(m) or True)
    assert all("⏱" in m for m in msgs if m.startswith("⚡"))


def test_preparate_llega_antes_del_gatillo_y_sin_repetir():
    m1, msgs = _mercado_1m(), []
    _simular(m1, 7000, lambda m, x: msgs.append(m) or True)
    assert any(m.startswith("📍") for m in msgs)
    assert any(a.startswith("📍") and b.startswith("⚡") for a, b in zip(msgs, msgs[1:]))
    assert all("NO entres" in m for m in msgs if m.startswith("📍"))


def test_senales_de_una_hora(monkeypatch):
    monkeypatch.setattr(t3, "MENSAJE_MINI", False)          # aquí se revisa el mensaje con los 3 puntos
    monkeypatch.setattr(t3, "TFS", ["15m", "1h"])
    h1, mem, msgs = velas(900, freq="1h"), Mem(), []
    otros = velas(900)
    for k in range(600, 760):
        ahora = h1.index[k - 1] + pd.Timedelta(hours=1, seconds=5)
        t3.ronda(mem, lambda m, x: msgs.append(m) or True, True, lambda n: n,
                 lambda c, tf: h1.iloc[:k] if tf == "1h" else otros.iloc[:600], ahora=ahora)
    esperadas = [e for e in t3.calcular(h1)["sucesos"] if e["tipo"] == "senal" and 600 <= e["i"] < 759]
    senales = [m for m in msgs if "BUY" in m or "SELL" in m]
    assert len(senales) == len(esperadas) > 0
    assert all("· Bitcoin 1H" in m and " 1h" in m and " 15m" in m and " 5m" in m and "🧭" in m for m in senales)


def test_solo_llegan_buy_y_sell(monkeypatch):
    for k in ("AVISO_FIN", "AVISO_SEMAFORO", "AVISO_GATILLO", "AVISO_PREPARATE"):
        monkeypatch.setattr(t3, k, False)
    df, mem, msgs = velas(), Mem(), []
    for k in range(600, 900):
        correr(df, mem, k, lambda m, x: msgs.append(m) or True)
    esperadas = [e for e in t3.calcular(df)["sucesos"] if e["tipo"] == "senal" and 600 <= e["i"] < 899]
    assert len(msgs) == len(esperadas) > 0 and all(" BUY" in m or " SELL" in m for m in msgs)
    assert t3.ronda_gatillo(mem, lambda m, x: 1 / 0, True, None) == 0


def test_conclusion_sigue_el_orden_de_la_clase():
    si = [("15m", True, "todo apunta a compra"), ("5m", True, "en un piso"), ("1m", True, "giró a compra")]
    b = {"15m": 1, "1h": 0, "1D": 1}
    assert t3.conclusion(1, si, b, True) == "👉 POSIBLE COMPRA en demo"
    assert "1D en contra" in t3.conclusion(1, si, {**b, "1D": -1}, True)
    assert "van en contra" in t3.conclusion(1, si, {"15m": 1, "1h": -1, "1D": -1}, True)
    assert "poco espacio" in t3.conclusion(1, si, b, False)
    assert "falta fuerza" in t3.conclusion(1, [("15m", False, "falta fuerza (ADX 12, pide 20)")] + si[1:], b, True)
    assert "ESPERA: 5m lejos" in t3.conclusion(1, [si[0], ("5m", False, "lejos del piso (1 – 2)"), si[2]], b, True)


def test_espacio_mide_hacia_el_lado_de_la_senal():
    e = (121.0, 280.0, 240.0, 330.0)
    assert t3._espacio(1, e) == ("📏 Techo a 121.00 · SL a 280.00 → poco espacio", False)
    assert t3._espacio(-1, (100.0, 280.0, 600.0, 330.0))[1] is True
    assert t3._espacio(1, (None, 280.0, 240.0, None))[1] is True


def test_precio_estirado_solo_avisa():
    n = 60
    plano = pd.DataFrame({"open": [100.0] * n, "high": [101.0] * n, "low": [99.0] * n, "close": [100.0] * n})
    assert abs(t3.estirado(plano)) < 0.01
    sube = plano.copy()
    sube.iloc[-1] = [100.0, 110.0, 100.0, 110.0]
    assert t3.estirado(sube) > t3.ESTIRADO
    baja = plano.copy()
    baja.iloc[-1] = [100.0, 100.0, 90.0, 90.0]
    assert t3.estirado(baja) < -t3.ESTIRADO
    si = [("15m", True, "a"), ("5m", True, "b"), ("1m", True, "c")]
    b = {"15m": 1, "1h": 0, "1D": -1}
    assert t3.conclusion(1, si, b, True, True) == "👉 POSIBLE COMPRA en demo (ojo: 1D en contra y precio estirado)"


def test_si_el_calculo_de_un_mercado_falla_siguen_los_demas(monkeypatch):
    monkeypatch.setattr(t3, "MERCADOS", ["Oro (XAU)", "Bitcoin", "Ethereum"])
    vistos = []

    def falla(st, nombre, *a):
        vistos.append(nombre)
        if nombre == "Bitcoin":
            raise ValueError("dato raro")
        return 0
    monkeypatch.setattr(t3, "_ronda_tf", falla)
    t3.ronda(Mem(), lambda m, x: True, True, lambda n: n, lambda c, tf: None)
    assert vistos == ["Oro (XAU)", "Bitcoin", "Ethereum"]


def test_avisa_una_vez_si_no_hay_datos():
    mem, msgs, t = Mem(), [], pd.Timestamp("2026-12-23 12:00", tz="UTC")

    def r(minutos, velas_=lambda c, tf: None, abierto=True):
        t3.ronda(mem, lambda m, x: msgs.append(m) or True, True, lambda n: n, velas_,
                 ahora=t + pd.Timedelta(minutes=minutos), abierto=lambda m: abierto)
    for k in (0, 30, 55):
        r(k)
    assert not msgs
    for k in (60, 65, 300):
        r(k)
    assert len(msgs) == 1 and "SIN DATOS · Bitcoin" in msgs[0]
    r(305, abierto=False)                                     # cerró: la cuenta empieza de cero
    r(310)
    assert len(msgs) == 1 and mem.d[t3.CLAVE]["Bitcoin"]["sin"] == str(t + pd.Timedelta(minutes=310))


def test_noticia_fuerte_sale_en_el_mensaje(monkeypatch):
    import ballena_analista as ba
    t = pd.Timestamp("2026-12-23 13:18", tz="UTC")
    monkeypatch.setattr(ba, "_EVENTOS_3EN1", [{"titulo": "CPI", "pais": "USD", "hora": t + pd.Timedelta(minutes=12)}])
    assert ba.noticia_3en1("Bitcoin", t) == "Noticia fuerte en 12 min: CPI (USD) → mejor esperar"
    assert ba.noticia_3en1("Bitcoin", t - pd.Timedelta(hours=1)) is None
    df = velas()
    i = [e for e in t3.calcular(df)["sucesos"] if e["tipo"] == "senal" and e["i"] > 600][0]["i"]
    mem, msgs = Mem(), []
    for k in (i, i + 1):
        t3.ronda(mem, lambda m, x: msgs.append(m) or True, True, lambda n: n, lambda c, tf, k=k: df.iloc[:k],
                 ahora=df.index[k - 1] + pd.Timedelta(minutes=15, seconds=5), noticia=lambda m: "Noticia fuerte ahora: CPI")
    assert any("\n📰 Noticia fuerte ahora: CPI" in m for m in msgs)
