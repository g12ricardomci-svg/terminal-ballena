import pytest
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


def lectura_falsa(score=40, z4h=0.5):
    d = 1 if score > 0 else -1
    return {"sesgo": {"dir": d, "etiqueta": "ALCISTA", "score": score},
            "tend": {"tf": {"1D": d, "4H": d, "1H": 0}, "mom20": 1.0 * d, "mom60": 0.0, "z4h": z4h},
            "reg": {"tipo": "TENDENCIA", "adx": 30}, "vol": {"nivel": "normal", "compresion": False},
            "inter": [{"nombre": "VIX", "favorece": d}], "mod": {"ventaja": False, "prob": 0.5},
            "niv": {"precio": 100.0, "resistencias": [("R1", 100.5), ("R2", 104.0)], "soportes": [("S1", 96.0)]},
            "estrategia": "giros", "noticias": None, "analistas": None, "proxima": None}


def velas15(resume=True):
    """30 velas de 15M que suben, retroceden 3 velas y (si resume) una vela verde rompe el maximo anterior."""
    fin = pd.Timestamp.now(tz="UTC").floor("15min") - pd.Timedelta(minutes=15)   # siempre velas recientes
    idx = pd.date_range(end=fin, periods=30, freq="15min")
    o = np.linspace(90, 100, 30)
    c = o + 0.6
    o[-4:-1], c[-4:-1] = [100.6, 100.2, 99.8], [100.2, 99.8, 99.5]
    o[-1], c[-1] = (99.5, 101.0) if resume else (99.5, 99.2)
    h, l = np.maximum(o, c) + 0.1, np.minimum(o, c) - 0.1
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": 1.0}, index=idx)


def test_la_jefa_decide_con_lo_que_lee():
    dec = ba.decidir(lectura_falsa(40), [], velas15())
    assert dec["tipo"] == "decision" and dec["dir"] == 1 and dec["estrellas"] == 1 and dec["riesgo_x"] == 0.5
    p = dec["plan"]
    assert p["sl"] < p["entrada"] < p["tp"] and p["donde"] == "R2"            # R1 da poco R:R, salta a R2
    assert ba.decidir(lectura_falsa(65), [], velas15())["estrellas"] == 3
    assert ba.decidir(lectura_falsa(40), [], velas15(resume=False))["tipo"] == "descartada"   # sin momento
    assert ba.decidir(lectura_falsa(15), [], velas15())["tipo"] == "descartada"              # lectura floja
    assert ba.decidir(lectura_falsa(40, z4h=3), [], velas15())["tipo"] == "descartada"       # muy estirado
    # las ballenas solo suman o restan: dos en contra bajan el score pero no mandan
    dos_contra = [voto("EMAs", d=-1, k=1), voto("Pips CRT", d=-1, k=2)]
    assert ba.decidir(lectura_falsa(60), dos_contra, velas15())["score"] == 44
    assert ba.decidir(lectura_falsa(30), [voto(), voto("Riki CRT", k=1)], velas15())["estrellas"] == 2
    assert ba.decidir(None, [], velas15()) is None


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
    monkeypatch.setattr(ba, "enviar", lambda m, mandar=True, encabezado=None: enviados.append((encabezado or "") + m))
    monkeypatch.setattr(ba, "calendario", lambda: [])
    monkeypatch.setattr(ba.bd, "mercado_abierto", lambda tipo, ahora=None: True)
    monkeypatch.setattr(ba, "MERCADOS", {"NASDAQ 100": ba.MERCADOS["NASDAQ 100"]})
    monkeypatch.setattr(ba, "recolectar", lambda n, ahora=None: ([voto()], {}))
    monkeypatch.setattr(ba, "lectura_cacheada", lambda n, max_min=60: lectura_falsa(55))
    v15 = velas15()
    monkeypatch.setattr(ba.bd, "solo_cerradas", lambda df, tf, ahora=None: df)
    monkeypatch.setattr(ba.bd, "obtener", lambda c, tf: v15 if tf == "15m" else v15.iloc[:0])
    mem = ba.Memoria(str(tmp_path / "e.json"))
    assert ba.ronda_jefa(mem) == 1 and "DECISIÓN FUERTE" in enviados[-1] and "Capital $50.00" in enviados[-1]
    assert enviados[-1].startswith("🟩🟩🟩 ¡OPERA AHORA!")
    assert ba.ronda_jefa(mem) == 0                  # una operacion a la vez y sin repetir
    idx = pd.date_range(v15.index[-1] + pd.Timedelta(minutes=15), periods=2, freq="5min")
    v5 = pd.DataFrame({"open": [101, 101], "high": [101.5, 105], "low": [100.5, 100.5], "close": [101, 104.5],
                       "volume": [1, 1]}, index=idx)
    monkeypatch.setattr(ba.bd, "obtener", lambda c, tf: v5 if tf == "5m" else v15)
    ba.ronda_jefa(mem)
    assert "LLEGÓ AL TP" in enviados[-1] and mem.d["capital"] > 50


def test_palabras_completas_no_dentro_de_otras():
    assert ba.puntuar("Warren Buffett paid only one dividend", "indice") == 0
    assert ba.puntuar("Gold Rate Today in Kanpur Urban", "oro") == 0
    assert not ba.es_importante("In 1967, Warren Buffett paid Berkshire shareholders 10 cents")
    assert ba.puntuar("Stocks fell as Nasdaq tumbles", "indice") == -1
    assert ba.puntuar("Bitcoin rallied after ETF approval", "cripto") == 1
    assert ba.es_importante("Fed holds rates steady") and ba.es_importante("Hackers drain exchange")


# ----------------------------------------------------------------- mas lecturas y aprendizaje
def test_score_con_pesos_aprendidos():
    detalle = [("noticias", 1, 1.0), ("tendencia 1D", -1, 2.0)]
    assert round(ba.puntuar_votos(detalle)) == -33
    assert ba.puntuar_votos(detalle, {"tendencia 1D": 0.5, "noticias": 1.5}) > 0


def test_aprende_de_sus_resultados(tmp_path):
    mem = ba.Memoria(str(tmp_path / "m.json"))
    for _ in range(10):
        ba.aprender(mem, {"noticias": 1, "COT": -1}, 1)
    p = ba.pesos_aprendidos(mem)
    assert p["noticias"] > 1.3 and p["COT"] < 0.6
    assert "noticias: 100%" in ba.texto_aprendizaje(mem)


def test_lecturas_extra(monkeypatch):
    monkeypatch.setattr(ba, "_cache", lambda clave, minutos, fn: {
        "vix": {"vix": 30.0, "vix3m": 25.0, "ratio": 1.2},
        "fg_cripto": {"valor": 10, "texto": "Extreme Fear"},
        "fg_acciones": {"valor": 85, "texto": "extreme greed"},
        "derivados": {"funding": 0.0005, "largos_cortos": 2.5, "oi_cambio": 8.0},
        "gigantes": {"arriba": 6, "total": 6, "cambio5d": 2.0, "resultados": ["NVIDIA (09/12)"]},
        "polymarket_fed": {"evento": "Fed decision in December?", "recorte": 72.0, "cambio": 9.0},
        "opciones_btc": {"dvol": 80.0, "pct": 95.0, "put_call": 1.2},
        "stablecoins": {"total": 250e9, "cambio7d": -0.8},
    }.get(clave, {"neto": 1000.0, "cambio": 50.0, "fecha": "2026-12-01", "indice": 95.0}))
    btc = {x["fuente"]: x for x in ba.lecturas_extra("Bitcoin", "cripto")}
    assert btc["estructura del VIX"]["dir"] == -1 and btc["miedo y codicia"]["dir"] == 1
    assert btc["derivados BTC"]["dir"] == -1 and btc["COT"]["dir"] == -1
    assert btc["Polymarket (Fed)"]["dir"] == 1 and "recorte 72%" in btc["Polymarket (Fed)"]["texto"]
    assert btc["opciones BTC"]["dir"] == 1 and btc["opciones BTC"]["riesgo_mitad"]
    assert btc["liquidez stablecoins"]["dir"] == -1
    nas = {x["fuente"]: x for x in ba.lecturas_extra("NASDAQ 100", "indice")}
    assert nas["6 gigantes"]["dir"] == 1 and nas["miedo y codicia"]["dir"] == -1 and nas["resultados"]["riesgo_mitad"]
    oro = {x["fuente"]: x for x in ba.lecturas_extra("Oro (XAU)", "oro")}
    assert oro["estructura del VIX"]["dir"] == 1 and "miedo y codicia" not in oro
    L = lectura_falsa(65)
    L["extras"] = list(nas.values())
    dec = ba.decidir(L, [], velas15())
    assert dec["riesgo_x"] == 0.5 and any("NVIDIA" in c for c in dec["contra"])


# ----------------------------------------------------------------- panel de cada 5 minutos
def test_panel_dice_que_tan_cerca_esta(tmp_path, monkeypatch):
    monkeypatch.setattr(ba.bd, "mercado_abierto", lambda tipo, ahora=None: tipo == "cripto")
    v = velas15(resume=False)                                   # 3 velas en contra: retroceso listo
    lista = ba.ficha_mercado("Bitcoin", ba.decidir(lectura_falsa(40), [], v), lectura_falsa(40), v)
    assert lista["paso"] == 3 and "LISTA" in lista["falta"] and "por encima de" in lista["falta"]
    floja = ba.ficha_mercado("NASDAQ 100", ba.decidir(lectura_falsa(15), [], v), lectura_falsa(15), v)
    assert floja["paso"] == 0 and "±25" in floja["falta"]
    estirada = ba.ficha_mercado("Oro (XAU)", ba.decidir(lectura_falsa(40, z4h=3), [], v), lectura_falsa(40), v)
    assert estirada["paso"] == 1 and "estirado" in estirada["falta"]
    sin_retroceso = velas15().iloc[:-4]                          # todas verdes: falta retroceso
    f = ba.ficha_mercado("Bitcoin", {"tipo": "descartada", "dir": 1, "score": 40, "paso": 2}, None, sin_retroceso)
    assert f["paso"] == 2 and "0/2" in f["falta"]
    mem = ba.Memoria(str(tmp_path / "p.json"))
    mem.d["panel"] = {"Bitcoin": lista, "NASDAQ 100": floja}
    txt = ba.texto_panel(mem)
    assert "🥇 Bitcoin 🟢 100% · ⚡ falta la vela que rompe" in txt and "🥈 NASDAQ 100" not in txt and "⏸" in txt and "NASDAQ 100" in txt.split("⏸")[1]
    enviados = []
    monkeypatch.setattr(ba, "enviar", lambda m, mandar=True, encabezado=None: enviados.append((encabezado or "") + m))
    ahora = pd.Timestamp("2026-12-06 17:31", tz="UTC")
    ba.panel_periodico(mem, ahora=ahora)
    ba.panel_periodico(mem, ahora=ahora + pd.Timedelta(minutes=2))      # mismo bloque de 5 min: no repite
    ba.panel_periodico(mem, ahora=ahora + pd.Timedelta(minutes=5))
    assert len(enviados) == 2 and enviados[0].startswith("📡") and len(enviados[0].splitlines()) <= 6


# ----------------------------------------------------------------- piezas del Veredicto Consenso
def test_barrido_y_estructura():
    idx = pd.date_range("2026-12-07", periods=12, freq="15min", tz="UTC")
    lows = [10, 9, 8, 7, 8, 9, 10, 10.5, 10.2, 6.5, 8, 9]          # swing bajo en 7; la vela 9 lo barre y cierra dentro
    closes = [10.5, 9.5, 8.5, 7.5, 8.5, 9.5, 10.5, 11, 10.6, 8, 8.5, 9.5]
    df = pd.DataFrame({"open": closes, "high": np.array(closes) + 0.5, "low": lows, "close": closes, "volume": 1.0},
                      index=idx)
    est = ba.estructura(df)
    assert est["barrido_alc"][9] and not est["barrido_alc"][:9].any()
    sube = velas(300)
    assert ba.estructura(sube)["estr"][-60:].max() >= 0


def test_examen_en_linea_y_simular():
    o, h, l, c = (np.array(x, float) for x in ([10, 10, 10], [10, 12.5, 11], [10, 9.8, 9], [10, 12, 10]))
    r, k = ba.simular(o, h, l, c, 0, 1, 10.0, 9.0, 12.0, coste=0.0)
    assert r == 2.0 and k == 1                                       # llega al TP: +2R
    r, _ = ba.simular(o, h, l, c, 0, 1, 10.0, 9.0, 13.0, coste=0.0, parcial=True)
    assert r == 0.5                                                  # 50% en 1R y el resto sale en break-even
    ex = ba.examen_piezas(velas(900), coste=0.0)
    assert ex and {"barrido", "estructura", "parcial", "reversion"} <= set(ex)
    assert "🧪 Oro" in ba.texto_examen("Oro", ex) and len(ba.texto_examen("Oro", ex).splitlines()) == 2


def test_decide_con_piezas_aprobadas(monkeypatch):
    todo = {k: {"usa": True, "n": 20, "r": 0.3} for k in ("barrido", "estructura", "parcial", "reversion")}
    monkeypatch.setattr(ba, "piezas_vivas", lambda df, d: {"barrido": True, "estr": d, "reversion": None,
                                                            "rev_alc": 0, "rev_baj": 0, "z": 0})
    dec = ba.decidir(lectura_falsa(40), [], velas15(), examen=todo)
    assert dec["tipo"] == "decision" and dec["score"] == 58 and dec["plan"]["tp1"] is not None
    assert "barrido 15M" in dec["fuentes"] and any("barrido" in x for x in dec["pro"])
    # sin entrada de tendencia, la reversion aprobada entra (riesgo a la mitad, 75 min)
    monkeypatch.setattr(ba, "piezas_vivas", lambda df, d: {"barrido": False, "estr": 0, "rev_alc": 70, "rev_baj": 0,
                                                            "z": -2.1, "reversion": (1, 100.0, 98.5, 102.0)})
    r = ba.decidir(lectura_falsa(15), [], velas15(), examen=todo)
    assert r["modo"] == "REVERSIÓN" and r["riesgo_x"] == 0.5 and r["plan"]["expira_min"] == 75
    assert ba.decidir(lectura_falsa(-60), [], velas15(resume=False), examen=todo)["tipo"] == "descartada"  # muy en contra
    sin = {k: {"usa": False} for k in todo}
    assert ba.decidir(lectura_falsa(15), [], velas15(), examen=sin)["tipo"] == "descartada"


def test_tp1_y_break_even():
    idx = pd.date_range("2026-12-07 10:00", periods=3, freq="5min", tz="UTC")
    v = pd.DataFrame({"open": [100, 101, 100.5], "high": [101.2, 101.5, 100.6], "low": [99.8, 100.4, 99.9],
                      "close": [101, 100.5, 100]}, index=idx)
    ab = {"dir": 1, "entrada": 100.0, "tp": 103.0, "sl": 99.0, "tp1": 101.0, "t": "2026-12-07 09:59+00:00",
          "valor": 1.0, "lotes": 0.01}
    assert ba.seguir(ab, v) == "tp1" and ab["t_evento"] == str(idx[0])
    ab.update(tp1_ok=True, sl=100.0, t=ab.pop("t_evento"))
    assert ba.seguir(ab, v) == "sl"
    assert ba.resultado_usd(ab, "sl", v) == 0.5                      # gano el 50% en 1R; el resto en la entrada


def test_eurusd_integrado(monkeypatch):
    monkeypatch.setattr(ba.bd, "MERCADOS", dict(ba.bd.MERCADOS))
    monkeypatch.setitem(ba.bd.CONFIG, "valor_001", dict(ba.bd.CONFIG["valor_001"]))
    assert ba.MERCADOS["EUR/USD"][3] == "forex" and ba.registrar("EUR/USD") == "EUR/USD"
    assert ba.valor_001("EUR/USD") == 1000.0                         # 20 pips = $2 con 0,01 lotes
    assert ba.puntuar("Dollar surges after strong payrolls", "forex") == -1
    assert ba.puntuar("Euro rallies as ECB signals hikes", "forex") == 1
    assert ba.noticia_cerca("EUR/USD", [{"pais": "EUR", "titulo": "ECB", "hora": pd.Timestamp("2026-12-07 13:10", tz="UTC")}],
                            pd.Timestamp("2026-12-07 13:00", tz="UTC"))[0]
    assert {"BONO2", "VIX"} <= {c for c, _, _ in ba.IMPULSORES["forex"]}


def test_la_jefa_manda_a_sus_dos_chats(monkeypatch):
    monkeypatch.delenv("RIKI_CHAT_IDS", raising=False)
    monkeypatch.setenv("JEFA_CHAT_IDS", "777, 1496321437")
    assert ba.chats_jefa() == ["1496321437", "777", "5880373359"]
    monkeypatch.delenv("JEFA_CHAT_IDS")
    assert ba.chats_jefa() == ["1496321437", "5880373359"]


def test_panel_dice_como_va_la_operacion():
    ab = {"dir": -1, "entrada": 46481.9, "tp": 44817.12, "sl": 46923.25, "precio": 46000.0, "valor": 0.01, "lotes": 0.01}
    t = ba.texto_como_va(ab)
    assert t == "🟢 +4.82 $ (+1.09R) · 29% al TP · prob. TP 44%"
    assert "% al SL" in ba.texto_como_va({**ab, "precio": 46700.0})
    assert ba.preparacion_pct({"score": 40, "paso": 3, "contra": 2}) == 100
    assert ba.preparacion_pct({"score": 40, "paso": 2, "contra": 1}) == 80
    assert ba.preparacion_pct({"score": 10, "paso": 0}) == 16


def test_noticia_avisa_a_la_operacion_abierta():
    ab = {"dir": -1, "entrada": 46481.9, "tp": 44817.12, "sl": 46923.25}
    assert "En contra de tu VENTA" in ba.aviso_operacion(ab, 1)
    assert "A favor" in ba.aviso_operacion(ab, -1) and ba.aviso_operacion(None, 1) == ""


def test_gestion_del_examen_y_break_even(monkeypatch):
    # el TP en vivo es el que probo el examen (no un nivel a 3,8 R que nunca se probo)
    ex = {k: {"usa": False} for k in ("barrido", "estructura", "parcial", "reversion")}
    ex["gestion"] = {"tp_r": 1.5, "be": True, "r": 0.2, "acierto": 0.5}
    dec = ba.decidir(lectura_falsa(40), [], velas15(), examen=ex)
    p = dec["plan"]
    assert abs(abs(p["tp"] - p["entrada"]) - 1.5 * abs(p["entrada"] - p["sl"])) < 1e-6 and p["be"]
    # la venta de BTC: +1,14R a favor y luego al SL -> con BE sale en cero
    idx = pd.date_range("2026-12-06 18:00", periods=3, freq="5min", tz="UTC")
    v = pd.DataFrame({"open": [46480, 46100, 46500], "high": [46490, 46300, 46980], "low": [46300, 45978, 46100],
                      "close": [46350, 46200, 46950]}, index=idx)
    ab = {"dir": -1, "entrada": 46481.9, "tp": 44817.12, "sl": 46923.25, "t": "2026-12-06 17:59+00:00", "be": True}
    assert ba.seguir(ab, v) == "be"
    ab.update(be_ok=True, sl=ab["entrada"], t=ab.pop("t_evento"))
    assert ba.seguir(ab, v) == "sl" and ba.resultado_usd({**ab, "valor": 0.01, "lotes": 0.01}, "sl", v) == 0
    o, h, l, c = (np.array(x, float) for x in ([10, 10, 10], [10, 11.2, 10.1], [10, 10.5, 8.9], [10, 11, 9]))
    assert ba.simular(o, h, l, c, 0, 1, 10.0, 9.0, 13.0, 0.0, be=True)[0] == 0.0
    assert ba.simular(o, h, l, c, 0, 1, 10.0, 9.0, 13.0, 0.0)[0] == -1.0


def test_protege_el_capital_y_no_amontona_riesgo(tmp_path):
    mem = ba.Memoria(str(tmp_path / "c.json"))
    assert "solo" not in ba.motivo_sin_capital(mem, "NASDAQ 100", 1.0)            # $1 de $50 = 2 %: bien
    assert "8.8%" in ba.motivo_sin_capital(mem, "Bitcoin", 4.41)                  # la venta de BTC: demasiado
    mem.d["abiertas"] = {"NASDAQ 100": {}, "S&P 500": {}}
    assert "se mueven juntos" in ba.motivo_sin_capital(mem, "Dow Jones (US30)", 1.0)
    assert ba.motivo_sin_capital(mem, "Oro (XAU)", 1.0) == ""
    mem.d["abiertas"]["Bitcoin"] = {}
    assert "máximo 3" in ba.motivo_sin_capital(mem, "Oro (XAU)", 1.0)


def test_examen_valida_fuera_de_muestra_y_contra_tendencia():
    ex = ba.examen_piezas(velas(1500), coste=0.0)
    assert {"contra_ema", "gestion"} <= set(ex) and "r_reciente" in ex["gestion"]
    assert "Usa: TP" in ba.texto_examen("Oro", ex)
    # si el examen dice que contra la EMA pierde, la jefa no entra contra ella
    bloquea = {k: {"usa": False} for k in ("barrido", "estructura", "parcial", "reversion")}
    bloquea["contra_ema"] = {"bloquea": True}
    idx = pd.date_range("2026-12-01", periods=300, freq="15min", tz="UTC")
    c = np.linspace(200, 100, 300)                                   # tendencia bajista clara en 15M
    baja = pd.DataFrame({"open": c + 0.2, "high": c + 0.5, "low": c - 0.5, "close": c, "volume": 1.0}, index=idx)
    dec = ba.decidir(lectura_falsa(40), [], baja, examen=bloquea)  # la lectura dice COMPRA
    assert dec["tipo"] == "descartada" and "contra la tendencia de 15M" in dec["motivo"]


def test_no_decide_con_datos_viejos_ni_persigue():
    v = velas15()
    assert ba.datos_atrasados(v, v.index[-1] + pd.Timedelta(minutes=20)) == 0
    assert ba.datos_atrasados(v, v.index[-1] + pd.Timedelta(hours=3)) > 35
    plan = {"entrada": 100.0, "sl": 99.0}
    assert ba.llega_tarde(plan, 1, 100.2) == "" and ba.llega_tarde(plan, 1, None) == ""
    assert "a favor" in ba.llega_tarde(plan, 1, 100.5) and "en contra" in ba.llega_tarde(plan, 1, 99.4)
    assert "a favor" in ba.llega_tarde({"entrada": 100.0, "sl": 101.0}, -1, 99.5)


def test_noticias_importantes_sin_ruido():
    assert not ba.es_importante("Week Ahead for FX, Bonds : Fed to Lead Busy Week of Central Bank Decisions")
    assert not ba.es_importante("Stock Futures, 23-Hour Trading, the Fed, Nvidia's Huang, and Much More - Barron's")
    assert not ba.es_importante("BITO: Spot Bitcoin ETFs Have Made This Futures Fund Hard To Justify (NYSEARCA:BITO)")
    assert ba.es_importante("Fed cuts rates by 50 basis points") and ba.es_importante("Hackers drain exchange, Bitcoin plunges")
    assert ba.es_importante("SEC approves spot Ether ETF")


def test_franja_de_color():
    assert ba.franja(1).startswith("🟩") and "COMPRA" in ba.franja(1)
    assert ba.franja(-1).startswith("🟥") and "VENTA" in ba.franja(-1)
    assert ba.franja(1, operar=False).startswith("⬜")


def _sesiones(dias=40, sube=True):
    idx = pd.date_range("2026-10-01 00:00", periods=dias * 96, freq="15min", tz="America/New_York").tz_convert("UTC")
    loc = idx.tz_convert("America/New_York")
    rng = np.random.default_rng(1)
    paso = rng.normal(0, 0.05, len(idx))
    manana = np.array([(t.hour == 9 and t.minute >= 30) for t in loc])
    cierre = np.array([(t.hour == 15 and t.minute >= 30) for t in loc])
    signo = np.where(rng.random(dias) > 0.3, 1, -1).repeat(96)          # la manana manda... y la tarde la sigue
    paso += np.where(manana, 0.4 * signo, 0) + np.where(cierre, 0.4 * signo, 0)
    c = 100 + np.cumsum(paso)
    return pd.DataFrame({"open": c - paso, "high": np.maximum(c, c - paso) + 0.02,
                         "low": np.minimum(c, c - paso) - 0.02, "close": c, "volume": 1.0}, index=idx)


def test_momentum_intradia():
    df = _sesiones()
    ex = ba.examen_intradia(df, 0.0, ba.HORARIO_EEUU)
    assert ex["n"] >= 30 and ex["usa"] and ex["acierto"] > 0.6
    assert ba.horario_intradia("Bitcoin") is None and ba.horario_intradia("DAX (GER40)")[0] == "Europe/Berlin"
    loc = df.index.tz_convert("America/New_York")
    k = max(i for i, t in enumerate(loc) if t.hour == 15 and t.minute == 15)      # cierra a las 15:30: entra
    s = ba.senal_intradia(df.iloc[:k + 1], ba.HORARIO_EEUU)
    assert s and s[0] in (1, -1)
    assert ba.senal_intradia(df.iloc[:k], ba.HORARIO_EEUU) is None                 # otra hora: nada
    todo = {x: {"usa": False} for x in ("barrido", "estructura", "parcial", "reversion")}
    todo["intradia"] = {**ex}
    dec = ba.decidir(lectura_falsa(10), [], df.iloc[:k + 1], examen=todo)
    assert dec["modo"] == "INTRADÍA" and dec["plan"]["expira_min"] == 30 and dec["riesgo_x"] == 0.5


def test_fisica_medidas():
    n = 400
    recta = pd.DataFrame({"close": np.linspace(100, 140, n)})
    rng = np.random.default_rng(3)
    ruido = pd.DataFrame({"close": 100 + rng.normal(0, 1, n).cumsum() * 0.01 + rng.normal(0, 1, n)})
    fr, fz = ba.fisica(recta), ba.fisica(ruido)
    assert fr["eficiencia"][-1] > 0.99 and fz["eficiencia"][-1] < 0.5
    assert fr["orden"][-1] > 0.99 and fz["orden"][-1] < 0.3
    assert fz["persistencia"][-1] < 0.6                               # el ruido se devuelve: antipersistente


def test_examen_fisica_y_filtro_vivo():
    t = list(range(100))
    base = [1.0 if i % 2 else -1.0 for i in t]
    fis = {"eficiencia": np.array([1.0 if i % 2 else 0.0 for i in t])}           # la eficiencia separa ganadoras
    out = ba.examen_fisica(fis, t, base, 60, [r for r in base[:60]], [r for r in base[60:]])
    assert out["eficiencia"]["usa"] and out["eficiencia"]["umbral"] == 0.5
    df = _sesiones(10)
    todo = {x: {"usa": False} for x in ("barrido", "estructura", "parcial", "reversion")}
    todo["fisica"] = {"eficiencia": {"usa": True, "umbral": 2.0}}               # umbral imposible: bloquea
    ba_g = ba.gatillo
    try:
        ba.gatillo = lambda df, d: (float(df["close"].iloc[-1]), float(df["close"].iloc[-1]) - d)
        dec = ba.decidir(lectura_falsa(60), [], df, examen=todo)
    finally:
        ba.gatillo = ba_g
    assert dec["tipo"] == "descartada" and "física" in dec["motivo"]


def test_enjambre_consenso_y_examen():
    assert ba.consenso({"rsi": True, "media": False}, {"rsi": 3.0, "media": 1.0}) == 0.75
    assert ba.consenso({"rsi": True}, {"rsi": 0.0}) == 0.0
    df = _sesiones(10)
    ctx = ba.contexto_enjambre(df)
    v = ba.votos_agentes(ctx, 300, 1, {"eficiencia": 0.0}, {int(ctx["hora"][300])})
    assert set(v) == set(ba.AGENTES) and v["ritmo"] is True
    # examen: el agente rsi separa ganadoras -> peso > 0 y el filtro se usa
    n = 100
    t = list(range(200, 200 + n))
    ctx["rsi"] = np.array([60.0 if i % 2 else 40.0 for i in range(len(ctx["c"]))])
    base = [1.0 if i % 2 else -1.0 for i in t]
    out = ba.examen_enjambre(ctx, t, [1] * n, [i - 4 for i in t], base, 260, base[:60], base[60:], {})
    assert out["pesos"]["rsi"] > 0 and out["usa"]


def test_examen_piezas_trae_enjambre():
    ex = ba.examen_piezas(_sesiones(12), 0.0)
    assert ex and "enjambre" in ex and set(ex["enjambre"]["pesos"]) == set(ba.AGENTES)


def test_enjambre_bloquea_en_vivo():
    df = _sesiones(10)
    todo = {x: {"usa": False} for x in ("barrido", "estructura", "parcial", "reversion")}
    todo["enjambre"] = {"usa": True, "umbral": 1.01, "pesos": {"rsi": 1.0}, "horas": [], "umbrales": {}}
    g0 = ba.gatillo
    try:
        ba.gatillo = lambda df, d: (float(df["close"].iloc[-1]), float(df["close"].iloc[-1]) - d)
        dec = ba.decidir(lectura_falsa(60), [], df, examen=todo)
    finally:
        ba.gatillo = g0
    assert dec["tipo"] == "descartada" and "enjambre" in dec["motivo"]


def test_traducir_titular(monkeypatch):
    class R:
        def __init__(self, j):
            self._j = j

        def json(self):
            return self._j
    ba._TRADUCIDAS.clear()
    monkeypatch.setattr(ba, "_get", lambda url, timeout=12: R([[["La Fed recorta tipos", "Fed cuts rates", None]],
                                                              None, "en"]))
    assert ba.traducir("Fed cuts rates") == "La Fed recorta tipos"
    ba._TRADUCIDAS.clear()

    def falla(url, timeout=12):
        raise OSError("sin red")
    monkeypatch.setattr(ba, "_get", falla)
    assert ba.traducir("Gold jumps") == "Gold jumps"                   # sin red: el original, nunca se pierde


def test_tf_aprobada():
    ok = {"n": 40, "gestion": {"r": 0.2, "r_reciente": 0.1}}
    assert ba.tf_aprobada(ok)
    assert not ba.tf_aprobada({"n": 40, "gestion": {"r": 0.2, "r_reciente": -0.1}})     # pierde en lo reciente
    assert not ba.tf_aprobada({"n": 5, "gestion": {"r": 0.5, "r_reciente": 0.5}})      # pocas operaciones
    assert not ba.tf_aprobada(None)


def test_la_jefa_opera_en_1h_si_aprueba(tmp_path, monkeypatch):
    enviados = []
    monkeypatch.setattr(ba, "enviar", lambda m, mandar=True, encabezado=None: enviados.append((encabezado or "") + m))
    monkeypatch.setattr(ba, "calendario", lambda: [])
    monkeypatch.setattr(ba.bd, "mercado_abierto", lambda tipo, ahora=None: True)
    monkeypatch.setattr(ba, "MERCADOS", {"NASDAQ 100": ba.MERCADOS["NASDAQ 100"]})
    monkeypatch.setattr(ba, "recolectar", lambda n, ahora=None: ([voto()], {}))
    monkeypatch.setattr(ba, "lectura_cacheada", lambda n, max_min=60: lectura_falsa(55))
    monkeypatch.setattr(ba, "examen_cacheado", lambda *a, **k: None)
    aprobado = {"n": 40, "gestion": {"r": 0.3, "r_reciente": 0.2, "tp_r": 1.5, "be": False}}
    monkeypatch.setattr(ba, "examen_tf", lambda mem, n, c, tf, horas=12: aprobado if tf == "1h" else None)
    v = velas15()
    v1h = v.copy()
    v1h.index = pd.date_range(end=v.index[-1], periods=len(v), freq="1h")
    monkeypatch.setattr(ba.bd, "solo_cerradas", lambda df, tf, ahora=None: df)
    monkeypatch.setattr(ba.bd, "obtener", lambda c, tf: v1h if tf == "1h" else v.iloc[:0])
    monkeypatch.setattr(ba, "datos_atrasados", lambda *a, **k: 0)
    mem = ba.Memoria(str(tmp_path / "e.json"))
    assert ba.tfs_activos(mem, "NASDAQ 100", "x") == ["15m", "1h"]
    assert ba.ronda_jefa(mem) == 1 and "· 1H" in enviados[-1]
    ab = mem.d["abiertas"]["NASDAQ 100"]
    assert ab["tf"] == "1H" and ab["expira_min"] == 96 * 60
    assert mem.d["panel"]["NASDAQ 100"]["tf"] == "1h"


def test_tendencia_mayor_sin_futuro():
    idx = pd.date_range("2026-11-01", periods=24 * 12 * 10, freq="5min", tz="UTC")
    c = pd.Series(np.linspace(100, 200, len(idx)), index=idx)
    df = pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 1.0})
    tm = ba.tendencia_mayor(df)
    assert tm[-1] == 1 and set(np.unique(tm)) <= {-1, 0, 1}
    # cambiar el futuro no cambia lo de antes
    df2 = df.copy()
    df2.iloc[-50:, :4] = 1.0
    assert (ba.tendencia_mayor(df2)[:-60] == tm[:-60]).all()


def test_tf_modo_alineado():
    assert ba.tf_aprobada({"n": 40, "gestion": {"r": 0.2, "r_reciente": 0.1}}) == "todo"
    assert ba.tf_aprobada({"n": 40, "gestion": {"r": -0.1, "r_reciente": -0.1}, "alineado": {"usa": True}}) == "alineado"
    assert ba.tf_aprobada({"n": 40, "gestion": {"r": -0.1, "r_reciente": -0.1}, "alineado": {"usa": False}}) == ""


def test_alineado_pide_tres_estrellas(tmp_path, monkeypatch):
    enviados = []
    monkeypatch.setattr(ba, "enviar", lambda m, mandar=True, encabezado=None: enviados.append((encabezado or "") + m))
    monkeypatch.setattr(ba, "calendario", lambda: [])
    monkeypatch.setattr(ba.bd, "mercado_abierto", lambda tipo, ahora=None: True)
    monkeypatch.setattr(ba, "MERCADOS", {"NASDAQ 100": ba.MERCADOS["NASDAQ 100"]})
    monkeypatch.setattr(ba, "recolectar", lambda n, ahora=None: ([voto()], {}))
    monkeypatch.setattr(ba, "examen_cacheado", lambda *a, **k: None)
    alineado = {"n": 40, "gestion": {"r": -0.1, "r_reciente": -0.1}, "alineado": {"usa": True}}
    monkeypatch.setattr(ba, "examen_tf", lambda mem, n, c, tf, horas=12: alineado if tf == "5m" else None)
    v = velas15()
    v5 = v.copy()
    v5.index = pd.date_range(end=v.index[-1], periods=len(v), freq="5min")
    sube = pd.DataFrame({"close": np.linspace(50, 200, 80)},
                        index=pd.date_range(end=v.index[-1], periods=80, freq="1h"))
    monkeypatch.setattr(ba.bd, "solo_cerradas", lambda df, tf, ahora=None: df)
    monkeypatch.setattr(ba.bd, "obtener", lambda c, tf: v5 if tf == "5m" else sube if tf == "1h" else v.iloc[:0])
    monkeypatch.setattr(ba, "datos_atrasados", lambda *a, **k: 0)
    monkeypatch.setattr(ba, "lectura_cacheada", lambda n, max_min=60: lectura_falsa(30))      # solo 1 estrella
    mem = ba.Memoria(str(tmp_path / "e.json"))
    assert ba.ronda_jefa(mem) == 0 and "NASDAQ 100" not in mem.d["abiertas"]
    mem.d["usados"] = []
    monkeypatch.setattr(ba, "lectura_cacheada", lambda n, max_min=60: lectura_falsa(70))      # 3 estrellas
    assert ba.ronda_jefa(mem) == 1 and "· 5M" in enviados[-1] and "⭐⭐⭐" in enviados[-1]


def test_medio_kelly():
    assert ba.kelly_x(None) == 1.0
    assert ba.kelly_x({"gestion": {"acierto": 0.6, "tp_r": 2.0}}) == 1.0          # ventaja grande: 2 % completo
    assert abs(ba.kelly_x({"gestion": {"acierto": 0.42, "tp_r": 1.5}}) - 0.833) < 0.01   # f* = 0,033 -> x0,83
    assert ba.kelly_x({"gestion": {"acierto": 0.40, "tp_r": 1.5}}) == 0.25        # f* = 0: lo minimo
    assert ba.kelly_x({"gestion": {"acierto": 0.2, "tp_r": 1.5}}) == 0.25         # sin ventaja: lo minimo


def test_masa_stocktwits(monkeypatch):
    ahora = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    viejo = "2020-01-01T00:00:00Z"
    msgs = ([{"created_at": ahora, "entities": {"sentiment": {"basic": "Bearish"}}}] * 7
            + [{"created_at": ahora, "entities": {"sentiment": {"basic": "Bullish"}}}] * 3
            + [{"created_at": viejo, "entities": {"sentiment": {"basic": "Bullish"}}}] * 20)

    class R:
        def json(self):
            return {"messages": msgs}
    monkeypatch.setattr(ba, "_get", lambda url, timeout=12: R())
    m = ba.masa_stocktwits("SPY")
    assert m["n"] == 10 and m["pct_alc"] == 30.0                   # los mensajes viejos no cuentan


def test_puntuar_ia_traduce_al_mercado(monkeypatch):
    monkeypatch.setattr(ba, "polaridad_ia", lambda t, minimo=0.7: 1)          # la IA dice "noticia positiva"
    assert ba.puntuar_ia("Company reports record quarter", "indice") == 1
    assert ba.puntuar_ia("Economy shows resilience", "oro") == 0              # no habla del oro: no cuenta
    assert ba.puntuar_ia("Greenback firms on payrolls data", "forex") == -1   # dolar fuerte = EUR/USD baja
    assert ba.puntuar_ia("Stocks fell as Nasdaq tumbles", "indice") == -1     # el lexico manda si encuentra algo
    monkeypatch.setattr(ba, "polaridad_ia", lambda t, minimo=0.7: None)       # sin IA: solo el lexico
    assert ba.puntuar_ia("Company reports record quarter", "indice") == 0


def test_transformer_filtra_en_vivo(monkeypatch):
    df = _sesiones(10)
    todo = {x: {"usa": False} for x in ("barrido", "estructura", "parcial", "reversion")}
    todo["transformer"] = {"usa": True, "n": 30, "r": 0.3}
    g0 = ba.gatillo
    try:
        ba.gatillo = lambda df, d: (float(df["close"].iloc[-1]), float(df["close"].iloc[-1]) - d)
        monkeypatch.setattr(ba, "pronostico_ia", lambda ctx, h=4, lote=64: [-1])       # pronostica en contra
        dec = ba.decidir(lectura_falsa(60), [], df, examen=todo)
        assert dec["tipo"] == "descartada" and "Transformer" in dec["motivo"]
        monkeypatch.setattr(ba, "pronostico_ia", lambda ctx, h=4, lote=64: [1])        # a favor
        dec = ba.decidir(lectura_falsa(60), [], df, examen=todo)
        assert dec["tipo"] == "decision" and any("Chronos" in x for x in dec["pro"])
    finally:
        ba.gatillo = g0


def test_tasas_y_dolar_bien_traducidos():
    assert ba.puntuar("Fed cuts rates as inflation cools", "indice") == 1
    assert ba.puntuar("Fed cuts rates as inflation cools", "forex") == 1
    assert ba.puntuar("ECB hikes rates again", "indice") == -1
    assert ba.puntuar("Dollar rallies on strong payrolls", "oro") == -1
    assert ba.puntuar("Gold rallies to record", "oro") == 1


def test_flujo_ordenes_btc(monkeypatch):
    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return {"data": self.d}

    def falso(url, timeout=15, headers=None):
        if "books" in url:
            return R([{"bids": [["100", "5", "0", "1"], ["99.9", "5", "0", "1"]],
                       "asks": [["100.1", "2", "0", "1"], ["120", "50", "0", "1"]]}])
        return R([["t", "40", "60"]] * 12)                                       # [ts, venta, compra]
    monkeypatch.setattr(ba.bd.requests, "get", falso)
    f = ba.flujo_ordenes_btc()
    assert abs(f["delta"] - 0.2) < 1e-9 and f["libro"] > 0.6                   # el muro de 120 no cuenta (> 0,5 %)


def test_flujo_bvc():
    n = 300
    idx = pd.date_range("2026-11-01", periods=n, freq="15min", tz="UTC")
    rng = np.random.default_rng(5)
    dp = rng.normal(0, 1, n)
    dp[-4:] = 3.0                                                       # 4 velas subiendo fuerte con volumen
    c = 100 + np.cumsum(dp)
    df = pd.DataFrame({"open": c - dp, "high": c + 1, "low": c - 1, "close": c, "volume": 100.0}, index=idx)
    fl = ba.flujo_bvc(df)
    assert fl[-1] > 0.8 and np.isnan(fl[0])
    df["volume"] = 0.0
    assert np.isnan(ba.flujo_bvc(df)[-1])                                # sin volumen (forex): no opina


def test_simular_stop_dinamico():
    # sube 3R y luego cae: con stop dinamico (1R detras) sale en +2R; sin el, vuelve al SL
    c = np.array([100, 101, 102, 103, 102, 101, 100, 99, 98], float)
    h, l, o = c + 0.1, c - 0.1, c
    r_t, _ = ba.simular(o, h, l, c, 0, 1, 100.0, 99.0, 110.0, 0.0, trail=1.0)
    r_n, _ = ba.simular(o, h, l, c, 0, 1, 100.0, 99.0, 110.0, 0.0)
    assert r_t > 1.5 and r_n < 0


def test_segundo_cerebro_aprende():
    rng = np.random.default_rng(1)
    n = 600
    F = rng.normal(size=(n, len(ba.META_RASGOS)))
    t = np.arange(n)
    d = np.where(rng.random(n) > 0.5, 1, -1)
    r = np.where(F[:, 0] > 0, 1.0, -1.0) + rng.normal(0, 0.3, n)      # gana cuando la eficiencia es alta
    ex = ba.examen_meta(F, t, d, r, corte=360, emb=24)
    assert ex["usa"] and ex["r"] > ex["r_todas"]
    alto = ba.prob_meta(ex["modelo"], ba._x_meta(F, [int(np.argmax(F[:, 0]))], [1]))[0]
    assert alto > ex["umbral"]
    ruido = ba.examen_meta(F, t, d, rng.normal(0, 1, n), corte=360, emb=24)
    assert not ruido["usa"] or ruido["r"] > ruido["r_todas"]


def test_riesgo_correlado():
    ab = {"NASDAQ 100": {"dir": -1}, "S&P 500": {"dir": -1}, "Oro (XAU)": {"dir": 1}}
    assert ba.riesgo_correlado(ab, "Dow Jones (US30)", -1) == ["NASDAQ 100", "S&P 500"]
    assert ba.riesgo_correlado(ab, "Dow Jones (US30)", 1) == []
    assert ba.riesgo_correlado(ab, "EUR/USD", 1) == ["Oro (XAU)"]
    assert ba.riesgo_correlado(ab, "Bitcoin", 1) == []


def test_seguir_stop_dinamico():
    idx = pd.date_range("2026-12-01 10:00", periods=4, freq="5min", tz="UTC")
    velas = pd.DataFrame({"open": 100.0, "high": [100.5, 102.2, 102.5, 101], "low": [99.6, 100.4, 101.8, 100],
                          "close": [100.2, 102.2, 102.0, 101]}, index=idx)
    ab = {"dir": 1, "entrada": 100.0, "sl": 99.0, "tp": 105.0, "trail": 1.0, "r0": 1.0,
          "t": str(idx[0] - pd.Timedelta(minutes=1))}
    assert ba.seguir(ab, velas) == "trail" and ab["sl_nuevo"] == pytest.approx(101.2)


def test_vcp_contraccion():
    n = 120
    idx = pd.date_range("2026-11-01", periods=n, freq="15min", tz="UTC")
    amp = np.r_[np.full(n - 10, 5.0), np.full(10, 0.5)]                 # las ultimas 10 velas casi quietas
    c = 100 + np.sin(np.arange(n)) * amp
    df = pd.DataFrame({"open": c, "high": c + amp / 5, "low": c - amp / 5, "close": c, "volume": 1.0}, index=idx)
    f = ba.fisica(df)
    assert f["contraccion"][-1] > 0.7 and f["contraccion"][60] < 0.3


def test_limite_diario_fondeo():
    class M:
        d = {"capital": 95.0, "pnl_dia": {}}
    hoy = f"{ba.bd._ny(None):%Y-%m-%d}"
    M.d["pnl_dia"][hoy] = -5.0                                            # 5 % de 100
    assert ba.limite_diario(M)
    M.d["pnl_dia"][hoy] = -2.0
    assert not ba.limite_diario(M)


def test_vela_giro_y_squeeze():
    o = np.array([10.0, 10.5]); c = np.array([10.5, 9.8]); h = np.array([10.6, 10.6]); l = np.array([9.9, 9.7])
    assert ba.vela_giro(o, h, l, c, 1, -1) and not ba.vela_giro(o, h, l, c, 1, 1)     # envolvente bajista
    o2 = np.array([10.0, 10.0]); c2 = np.array([10.0, 10.1]); h2 = np.array([10.2, 10.15]); l2 = np.array([9.8, 9.5])
    assert ba.vela_giro(o2, h2, l2, c2, 1, 1)                                         # martillo
    n = 200
    idx = pd.date_range("2026-11-01", periods=n, freq="15min", tz="UTC")
    rng = np.random.default_rng(3)
    c = 100 + np.cumsum(rng.normal(0, 1, n))
    c[-30:] = c[-31] + rng.normal(0, 0.01, 30)                           # se queda quieto: squeeze
    df = pd.DataFrame({"open": c, "high": c + 0.6, "low": c - 0.6, "close": c}, index=idx)
    assert ba.squeeze_ttm(df)[-1]


def test_rendimiento_real(monkeypatch):
    class R:
        text = "DATE,DFII10\n" + "\n".join(f"2026-11-{d:02d},{1.9 - 0.02 * d:.2f}" for d in range(1, 11))
    monkeypatch.setattr(ba, "_get", lambda *a, **k: R())
    rr = ba.rendimiento_real()
    assert rr["cambio5d"] == pytest.approx(-0.10) and rr["nivel"] == pytest.approx(1.70)


def test_examen_impulsor_y_cerebro(monkeypatch):
    idx = pd.date_range("2024-01-01", periods=600, freq="D")
    rng = np.random.default_rng(2)
    imp = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, 600))), idx)
    precio = imp.shift(5).bfill()                          # el precio repite al impulsor 5 dias despues
    ex = ba.examen_impulsor(imp, precio, 1.0)
    assert ex["n"] >= 20 and ex["acierto"] > 0.8
    ruido = ba.examen_impulsor(imp, pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, 600))), idx), 1.0)
    assert ruido["acierto"] < 0.7
    monkeypatch.setattr(ba, "_serie_impulsor", lambda tk, base, dias=800: imp if tk != "GC=F" or base else precio)
    cm = ba.cerebro_mercado("Oro (XAU)")
    assert cm["titulo"].startswith("🥇") and len(cm["impulsores"]) == 3
    assert all(k in ba.ESPECIALISTAS for k in ba.MERCADOS)


def test_panel_dice_cuando_la_vela_rompio_y_se_freno():
    f = {"falta": "🚫 la vela rompió pero la frené: 🐝 el enjambre no la aprueba (40% < 63%)", "frenada": True}
    assert ba.falta_corto(f) == "🚫 frenada: el enjambre no la aprueba"
    df = velas15()
    fi = ba.ficha_mercado("NASDAQ 100", {"tipo": "descartada", "dir": 1, "score": 70, "paso": 2, "frenada": True,
                                         "motivo": "física: orden 0.04 bajo su umbral"}, None, df)
    assert fi["frenada"] and "frené" in fi["falta"] and "física" in ba.falta_corto(fi)


def test_mercados_nuevos_noticias_y_config():
    assert ba.puntuar("Dollar rallies on strong payrolls", "forex", "USD/JPY") == 1
    assert ba.puntuar("Dollar rallies on strong payrolls", "forex", "GBP/USD") == -1
    assert ba.puntuar("Fed cuts rates as inflation cools", "forex", "USD/CAD") == -1
    assert ba.puntuar("Fed cuts rates as inflation cools", "forex", "AUD/USD") == 1
    assert ba.puntuar("OPEC+ agrees to cut output again", "energia", "Petróleo WTI") == 1
    assert ba.puntuar("Crude inventories build for third week", "energia", "Petróleo WTI") == -1
    for n in ("GBP/USD", "USD/JPY", "USD/CAD", "AUD/USD", "Plata (XAG)", "Petróleo WTI"):
        assert n in ba.MERCADOS and n in ba.BUSQUEDAS and n in ba.CLAVES and n in ba.YAHOO and n in ba.ESPECIALISTAS
        assert ba.MERCADOS[n][3] in ba.IMPULSORES or n in ba.IMPULSORES
    assert ba.riesgo_correlado({"EUR/USD": {"dir": 1}}, "USD/JPY", -1) == ["EUR/USD"]


def test_quince_aprobada():
    assert ba.quince_aprobada(None)
    assert ba.quince_aprobada({"gestion": {"r": 0.1}})
    assert not ba.quince_aprobada({"gestion": {"r": -0.2}, "meta": {"usa": False}})
    assert ba.quince_aprobada({"gestion": {"r": -0.07}, "meta": {"usa": True, "r": 0.19}})
    assert ba.quince_aprobada({"gestion": {"r": -0.02}, "fisica": {"eficiencia": {"usa": True, "r": 0.1}}})


# ----------------------------------------------------------------- ⭐ COMBO
def test_combo_senal_plan_y_seguimiento():
    import combo_estrella as ce
    h1 = velas(3000, semilla=5)
    d1 = velas(700, semilla=6, freq="1D")
    d, c, at = ce.senal(h1, d1)
    assert d in (-1, 0, 1) and c == float(h1["close"].iloc[-1]) and at > 0
    p = ce.plan(1, 100.0, 2.0)
    assert p["tp"] == 104.0 and p["sl"] == 98.0
    op = {**p, "t_vela": str(pd.Timestamp("2026-01-01 20:00", tz="UTC"))}          # operacion antigua: TP fijo
    idx = pd.date_range("2026-01-01 21:00", periods=3, freq="1h", tz="UTC")
    toca_tp = pd.DataFrame(dict(open=[100, 101, 103], high=[101, 103, 104.5], low=[99.5, 100, 102], close=[101, 103, 104]), index=idx)
    assert ce.seguir(op, toca_tp) == ("tp", 2.0)
    toca_sl = toca_tp.assign(low=[97.5, 100, 102])
    assert ce.seguir(op, toca_sl) == ("sl", -1.0)
    quieto = pd.DataFrame(dict(open=100.0, high=100.5, low=99.5, close=100.4),
                          index=pd.date_range("2026-01-01 21:00", periods=16, freq="1h", tz="UTC"))
    res, r = ce.seguir(op, quieto)
    assert res == "expira" and abs(r - 0.2) < 1e-9
    assert ce.seguir(op, quieto.iloc[:5]) == (None, None)
    nueva = {**p, "t_vela": op["t_vela"], "persigue": True, "sl0": 98.0}             # SL que persigue
    assert ce.seguir(nueva, toca_tp) == (None, None) and nueva["sl"] == 102.5        # mejor 104,5 - 1 ATR(2)
    assert ce.seguir(nueva, toca_sl) == ("sl", -1.0)


def test_combo_ronda_avisa_y_cierra(monkeypatch):
    import combo_estrella as ce
    msgs = []

    class Mem:
        d = {"capital": 10.0}

        def guardar(self):
            pass

    h1 = velas(400, semilla=7)
    h1.index = pd.date_range("2026-03-01 05:00", periods=400, freq="1h", tz="UTC")   # ultima vela: 20:00 UTC
    monkeypatch.setattr(ce.bd, "mercado_abierto", lambda fam, ahora=None: True)
    monkeypatch.setattr(ce.bd, "historial", lambda clave, tf: h1)
    monkeypatch.setattr(ce.bd, "solo_cerradas", lambda df, tf, ahora=None: df)
    monkeypatch.setattr(ce, "diario", lambda yf_t: velas(700, semilla=8, freq="1D"))
    monkeypatch.setattr(ce, "senal", lambda a, b: (1, 100.0, 2.0))
    monkeypatch.setattr(ce.sc, "semaforo", lambda d, n, ahora=None: (4, 6, "🚦 Sensores 🟢 4/6: prueba"))
    mem = Mem()
    kw = dict(registrar=lambda n: n, mercados={"NASDAQ 100": (None, "NQ=F", None, "indice")}, valor_001=lambda n: 0.01,
              sin_capital=lambda m, n, r: "", lotes_para=lambda c, r: 0.01)
    assert ce.ronda_combo(mem, lambda m, mandar=True: msgs.append(m), False, **kw) == 1
    assert "⭐ COMBO" in msgs[0] and "COMPRA" in msgs[0] and "NASDAQ 100" in mem.d["combo"]
    assert "👁️ Mil ojos: 5m" in msgs[0] and "de 6 a favor" in msgs[0] and "🚦 Sensores 🟢 4/6" in msgs[0]
    assert ce.ronda_combo(mem, lambda m, mandar=True: msgs.append(m), False, **kw) == 0     # misma vela: no repite
    sube = pd.DataFrame(dict(open=100.0, high=105.0, low=99.5, close=104.0, volume=1.0),
                        index=[h1.index[-1] + pd.Timedelta(hours=1)])
    monkeypatch.setattr(ce.bd, "historial", lambda clave, tf: pd.concat([h1, sube]))
    assert ce.ronda_combo(mem, lambda m, mandar=True: msgs.append(m), False, **kw) == 1
    assert "MUEVE TU SL" in msgs[-1] and "NASDAQ 100" in mem.d["combo"]          # +2 ATR: el SL persigue
    assert mem.d["combo"]["NASDAQ 100"]["sl"] == 103.0
    cae = pd.DataFrame(dict(open=104.0, high=104.2, low=102.5, close=102.8, volume=1.0),
                       index=[h1.index[-1] + pd.Timedelta(hours=2)])
    monkeypatch.setattr(ce.bd, "historial", lambda clave, tf: pd.concat([h1, sube, cae]))
    assert ce.ronda_combo(mem, lambda m, mandar=True: msgs.append(m), False, **kw) == 1
    assert "CERRADA CON GANANCIA" in msgs[-1] and "+1.50R" in msgs[-1] and "NASDAQ 100" not in mem.d["combo"]
    assert mem.d["combo_stats"] == {"n": 1, "g": 1, "r": 1.5}


def test_semaforo_sensores_cripto_y_bloqueo(monkeypatch):
    import combo_estrella as ce
    import sensores_combo as sc
    dias = pd.date_range("2026-01-01", periods=40, freq="1D", tz="UTC")
    sube = pd.Series(np.linspace(100, 120, 40), index=dias)
    S = {"BTC-USD": sube * 1000, "ETH-USD": sube * 60, "HYG": sube, "IEF": pd.Series(100.0, index=dias),
         "^VVIX": pd.Series(90.0, index=dias), "FG": pd.Series(np.linspace(30, 70, 40), index=dias)}
    pts, n, txt = sc.semaforo(1, "NASDAQ 100", dias[-1] + pd.Timedelta(hours=21), S)
    assert n == 6 and pts == 6 and "🟢 6/6" in txt and "₿ 5d ✅" in txt
    pts, _n, txt = sc.semaforo(1, "Oro (XAU)", dias[-1] + pd.Timedelta(hours=21), S)   # oro: riesgo-on va en contra
    assert pts == 3 and "₿ 5d ❌" in txt and "crédito ❌" in txt
    pts, _n, _t = sc.semaforo(-1, "NASDAQ 100", dias[-1] + pd.Timedelta(hours=21), S)
    assert pts == 3 and pts >= sc.MINIMO
    assert sc.semaforo(1, "NASDAQ 100", dias[-1], {k: None for k in S})[0] is None   # sin datos: no filtra
    # vela de las 23 UTC (cierra a las 00): usa el dia de la vela, no el siguiente
    a = sc.semaforo(1, "NASDAQ 100", dias[-2] + pd.Timedelta(hours=23), S)
    b = sc.semaforo(1, "NASDAQ 100", dias[-2] + pd.Timedelta(hours=1), S)
    assert a == b
    # en la ronda: con menos de 3 puntos no entra
    msgs = []

    class Mem:
        d = {"capital": 10.0}

        def guardar(self):
            pass

    h1 = velas(400, semilla=7)
    h1.index = pd.date_range("2026-03-01 05:00", periods=400, freq="1h", tz="UTC")
    monkeypatch.setattr(ce.bd, "mercado_abierto", lambda fam, ahora=None: True)
    monkeypatch.setattr(ce.bd, "historial", lambda clave, tf: h1)
    monkeypatch.setattr(ce.bd, "solo_cerradas", lambda df, tf, ahora=None: df)
    monkeypatch.setattr(ce, "diario", lambda yf_t: velas(700, semilla=8, freq="1D"))
    monkeypatch.setattr(ce, "senal", lambda a, b: (1, 100.0, 2.0))
    monkeypatch.setattr(ce.sc, "semaforo", lambda d, n, ahora=None: (2, 6, "🚦 Sensores 🔴 2/6"))
    mem = Mem()
    kw = dict(registrar=lambda n: n, mercados={"NASDAQ 100": (None, "NQ=F", None, "indice")}, valor_001=lambda n: 0.01,
              sin_capital=lambda m, n, r: "", lotes_para=lambda c, r: 0.01)
    ce.ronda_combo(mem, lambda m, mandar=True: msgs.append(m), False, **kw)        # avisa igual (pedido de Riki)
    assert msgs and "Semáforo en contra" in msgs[0] and "0.01 lotes" in msgs[0]


def test_combo_ia_fin_de_mes_y_grado():
    import combo_estrella as ce
    assert ce.fin_de_mes(pd.Timestamp("2026-03-30 21:00", tz="UTC"))
    assert not ce.fin_de_mes(pd.Timestamp("2026-03-17 21:00", tz="UTC"))
    assert "Russell 2000" in ce.MERCADOS_COMBO
    mod = {"q33": 0.4, "q50": 0.5, "q67": 0.6, "gana": 0.45, "tipo": "LightGBM"}
    g, x, t = ce.grado(0.65, 2, mod)
    assert g == "⭐⭐⭐ ALTA" and x == 1.5 and "1,5×" in t
    assert ce.grado(0.65, 0, mod)[0] == "⭐⭐ BUENA" and ce.grado(0.3, 1, mod)[:2] == ("⭐ NORMAL", 0.5)
    assert ce.grado(None, 2, mod)[0] == "⭐⭐ BUENA"


def test_combo_ia_entrena_y_puntua():
    import combo_estrella as ce
    series = {}
    for k, nombre in enumerate(("NASDAQ 100", "S&P 500", "Oro (XAU)")):
        h1 = velas(4000, semilla=20 + k)
        h1.index = pd.date_range("2025-06-01", periods=4000, freq="1h", tz="UTC")
        d1 = velas(700, semilla=30 + k, freq="1D")
        d1.index = pd.date_range("2024-01-01", periods=700, freq="1D", tz="UTC")
        series[nombre] = (h1, d1, 0.0)
    m = ce.entrenar(series, {})
    assert m is not None and m["n"] >= 80 and 0 <= m["q33"] <= m["q50"] <= m["q67"] <= 1
    h1, d1, _ = series["NASDAQ 100"]
    cas, _f, a = ce.et.casillas(h1, ce._sup(h1, d1))
    raw = {k: np.asarray(v, float) for k, v in ce.et.CRUDO.items()}
    F = ce.tabla_rasgos("NASDAQ 100", h1, cas, raw, a, {})
    p = ce.nota(m, ce.fila(F, len(F) - 1, 1, 2))
    assert 0 <= p <= 1


def test_sombra_ballenas_aprende_a_cual_creer():
    import sombra_ballenas as sb

    class Mem:
        d = {}
    mem = Mem()
    t0 = pd.Timestamp("2026-03-02 10:00", tz="UTC")
    buena = {"ballena": "Riki CRT", "dir": 1, "entrada": 100.0, "tp": 102.0, "sl": 99.0, "id": "a"}
    mala = {"ballena": "Pips CRT", "dir": -1, "entrada": 100.0, "tp": 98.0, "sl": 101.0, "id": "b"}
    sube = pd.DataFrame(dict(open=100.0, high=[100.5, 102.5], low=[99.6, 100.2], close=[100.4, 102.2]),
                        index=[t0 + pd.Timedelta(minutes=15), t0 + pd.Timedelta(minutes=30)])
    for k in range(12):
        t = t0 + pd.Timedelta(days=k)
        assert sb.anotar(mem, "NASDAQ 100", [dict(buena, id=f"a{k}"), dict(mala, id=f"b{k}"), {"dir": 1}], t) == 2
        assert sb.anotar(mem, "NASDAQ 100", [dict(buena, id=f"a{k}")], t) == 0           # no repite
        df = sube.copy()
        df.index = df.index + pd.Timedelta(days=k)
        assert sb.seguir(mem, lambda m: df) == 2
    p = sb.pesos(mem, "NASDAQ 100")
    assert p["ballena Riki CRT"] > 1.5 and p["ballena Pips CRT"] < 0.5
    assert "Riki CRT" in sb.ranking(mem).split("\n")[1]


def test_brujula_todas_las_temporalidades(monkeypatch):
    import brujula as bj
    monkeypatch.setattr(bj.sc, "semaforo", lambda *a, **k: (4, 6, ""))
    from unittest import mock
    rng = np.random.default_rng(3)

    def velas(freq, n):
        idx = pd.date_range("2026-01-05", periods=n, freq=freq, tz="UTC")
        c = 100 + np.cumsum(rng.normal(0.02, 0.5, n))
        return pd.DataFrame({"open": c, "high": c + 0.4, "low": c - 0.4, "close": c, "volume": 1.0}, index=idx)
    h15, h1, d1 = velas("15min", 3000), velas("1h", 2000), velas("1D", 400)
    L = bj.leer(h1, "1h", "indice", "S&P 500", d1, combo_dir=1)
    assert L["dir"] in (-1, 0, 1) and L["n"] >= 0
    if L["dir"]:
        assert (L["m1"] - L["c"]) * L["dir"] > 0 and (L["st"] - L["c"]) * L["dir"] < 0
    assert bj.leer(h1.iloc[:50], "1h", "indice", "S&P 500") is None

    class Mem:
        d = {"combo": {"S&P 500": {"dir": 1}}}
        def guardar(self):
            pass
    enviados = []
    mem = Mem()
    with mock.patch.object(bj.bd, "historial", side_effect=lambda c, tf: h15 if tf == "15m" else h1), \
         mock.patch.object(bj.bd, "solo_cerradas", side_effect=lambda df, tf, a=None: df), \
         mock.patch.object(bj.bd, "mercado_abierto", return_value=True):
        n = bj.ronda(mem, lambda m, mandar=True: enviados.append(m), True, "2026-06-01 12:00",
                     registrar=lambda x: x, mercados={"S&P 500": (None, "ES=F", None, "indice")},
                     diario=lambda t: d1)
        assert n == sum("DIRECCIÓN CORRECTA" in m for m in enviados) and all("🛑 SL" in m for m in enviados)
        assert not any("(4H)" in m or "(1D)" in m for m in enviados)      # solo avisos de 15m y 1H
        assert bj.ronda(mem, lambda m, mandar=True: enviados.append(m), True, "2026-06-01 12:05",
                        registrar=lambda x: x, mercados={"S&P 500": (None, "ES=F", None, "indice")},
                        diario=lambda t: d1) == 0          # misma franja de 15 min: no repite
        k = len(enviados)
        bj.ronda(mem, lambda m, mandar=True: enviados.append(m), True, "2026-06-01 12:30",
                 registrar=lambda x: x, mercados={"S&P 500": (None, "ES=F", None, "indice")}, diario=lambda t: d1)
        assert len(enviados) == k                            # misma direccion correcta: no avisa dos veces
        mem.d["brujula_r"] = None
        bj.ronda(mem, lambda m, mandar=True: enviados.append(m), True, "2026-06-01 16:00",
                 registrar=lambda x: x, mercados={"S&P 500": (None, "ES=F", None, "indice")}, diario=lambda t: d1,
                 resumen=True)
        assert any("BRÚJULA DE LA JEFA" in m for m in enviados)


def test_brujula_avisa_cuando_se_cumple():
    import brujula as bj

    class Mem:
        def __init__(self):
            self.d = {}
    idx = pd.date_range("2026-06-01 10:00", periods=6, freq="15min", tz="UTC")
    #            aviso   sube a m1   sube a m2
    hi = [100.5, 100.5, 101.2, 101.5, 102.3, 102.0]
    lo = [99.5, 99.8, 100.2, 100.9, 101.6, 101.5]
    h15 = pd.DataFrame({"open": 100.0, "high": hi, "low": lo, "close": 100.0, "volume": 1.0}, index=idx)
    mem, msgs = Mem(), []
    mem.d["brujula_vivas"] = [{"nombre": "S&P 500", "tf": "15m", "dir": 1, "c": 100.0, "m1": 101.0, "m2": 102.0,
                               "st": 99.0, "t": idx[1].timestamp()}]
    mem.d["brujula_marcador"] = {"n": 1, "m1": 0, "m2": 0, "sl": 0, "nada": 0}
    bj.seguir(mem, "S&P 500", h15.iloc[:3], lambda m, mandar=True: msgs.append(m))
    assert len(msgs) == 1 and "SE CUMPLIÓ" in msgs[0] and mem.d["brujula_vivas"]
    bj.seguir(mem, "S&P 500", h15, lambda m, mandar=True: msgs.append(m))
    assert "META 2 CUMPLIDA" in msgs[-1] and not mem.d["brujula_vivas"] and "1 de 1" in msgs[-1]
    # venta que toca el SL antes que la meta
    mem.d["brujula_vivas"] = [{"nombre": "Oro (XAU)", "tf": "1h", "dir": -1, "c": 100.0, "m1": 99.0, "m2": 98.0,
                               "st": 101.0, "t": idx[1].timestamp()}]
    bj.seguir(mem, "Oro (XAU)", h15, lambda m, mandar=True: msgs.append(m))
    assert "NO SE CUMPLIÓ" in msgs[-1] and mem.d["brujula_marcador"]["sl"] == 1


def test_oro_ruptura_entrada_y_salida(monkeypatch):
    import oro_ruptura as orr
    n = 24 * 40
    idx = pd.date_range("2026-03-01", periods=n, freq="1h", tz="UTC")
    c = 2000 + np.arange(n) * 0.5                       # tendencia diaria al alza: cada vela rompe el maximo de 24 h
    h1 = pd.DataFrame({"open": c - 0.2, "high": c + 0.3, "low": c - 0.3, "close": c, "volume": 1.0}, index=idx)
    d, st, a = orr.senales(h1)
    assert d[-1] == 1 and st[-1] < c[-1]
    assert orr.historial(h1) and all(r > 0 for _t, _d, r, _m in orr.historial(h1))

    class Mem:
        d = {}
    msgs = []
    monkeypatch.setattr(orr.bd, "historial", lambda clave, tf: h1)
    monkeypatch.setattr(orr.bd, "solo_cerradas", lambda df, tf, a=None: df)
    monkeypatch.setattr(orr.bd, "mercado_abierto", lambda fam, a=None: True)
    kw = dict(registrar=lambda x: x, mercados={"Oro (XAU)": ("XAU", "GC=F", None, "oro")}, valor_001=lambda x: 1.0)
    assert orr.ronda(Mem, lambda m, mandar=True: msgs.append(m), **kw) == 1 and "COMPRA" in msgs[0]
    assert orr.ronda(Mem, lambda m, mandar=True: msgs.append(m), **kw) == 0          # misma vela: nada
    sube = h1.copy()
    sube.loc[idx[-1] + pd.Timedelta(hours=1)] = [c[-1], c[-1] + 50, c[-1], c[-1] + 40, 1.0]
    monkeypatch.setattr(orr.bd, "historial", lambda clave, tf: sube)
    orr.ronda(Mem, lambda m, mandar=True: msgs.append(m), **kw)
    assert any("🎯 TP" in m for m in msgs) and Mem.d["oro_rup_stats"]["g"] == 1


def test_solo_f4_y_segundo_toque(monkeypatch):
    """🔕 A Telegram solo llega 📉📈 Williams %R 30m; lo demás queda en el registro."""
    mandados = []
    monkeypatch.setattr(ba.bd, "enviar_telegram", lambda msg, chats=None: (mandados.append(msg), (True, ""))[1])
    monkeypatch.setattr(ba.bd, "ENCABEZADO", ba.bd.ENCABEZADO)    # enviar lo cambia: se restaura al terminar
    pasan = ["✅ WILLIAMS %R · Oro (XAU) · 30m\n🔴 VENTA 4318.2", "🟡 WILLIAMS %R · Bitcoin · 30m\nPrepárate"]
    no_pasan = ["🎯 2.º TOQUE · EUR/USD · 🟢 COMPRA\n3️⃣ Gatillo 3m", "🧭 F4 · Bitcoin · 15m · FRACTAL\n📍 VENTA", "✔️ F4 CONFIRMADO · Bitcoin · 15m",
                "✅ F6 · Oro (XAU) · 15m · REGLA VALIDADA", "❌ FALLÓ · 🥇 ORO cansancio · 15m · Williams %R(10)",
                "✅ SE CUMPLIÓ · ⏱️ CRT Timing · GBP/USD", "✅ SE CUMPLIÓ · USD/CAD · 15m",
                "🎯 ¡SE CUMPLIÓ! · 🔴 VENTA NZD/USD (15m) · aviso a 0.53485", "❌ FALLÓ · E3 · AUD/USD · 15m",
                "🏆 TORNEO EN PAPEL\nF4 · 3 operaciones", "✅ ACTIVA 24/7 · la jefa escucha",
                "🥇 ORO · 15m · REGLA VALIDADA\n📈 cansancio en contra: RSI(2) bajo 5",
                "✅ SE CUMPLIÓ · 🥇 ORO cansancio · 15m · RSI(2) bajo 5"]
    for m in pasan + no_pasan:
        ba.enviar(m)
    assert mandados == pasan
    monkeypatch.setattr(ba, "SOLO_F4_Y_2TOQUE", False)
    ba.enviar(no_pasan[0])
    assert mandados[-1] == no_pasan[0]                            # la bandera lo devuelve a como estaba
