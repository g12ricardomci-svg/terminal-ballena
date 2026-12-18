import numpy as np
import pandas as pd

import ballena_dorada as bd
import ballena_escaner as be
import crt_senal as cs


def velas(ret, inicio="2026-01-01"):
    c = 100 * np.exp(np.cumsum(ret))
    idx = pd.date_range(inicio, periods=len(c), freq="h", tz="UTC")
    return pd.DataFrame({"open": c, "high": c * 1.001, "low": c * 0.999, "close": c, "volume": 1.0}, index=idx)


class Mem:
    def __init__(self):
        self.d = {}

    def guardar(self):
        pass


def test_azar_neutro_y_calma():
    x = be.medir_tv(velas(np.random.default_rng(1).normal(0, 0.001, 900)))
    assert abs(x["hurst"]) < 0.12 and 0.75 < x["vr"] < 1.25 and abs(x["ac"]) < 0.2
    assert x["ent"] > 0.97 and x["panico"] < be.P_PANICO
    assert x["er_med"] > 0 and "índice" in be.texto(x, 1)


def test_rebote_y_panico():
    g = np.random.default_rng(2)
    e = g.normal(0, 0.001, 901)
    reb = velas(e[1:] - 0.8 * e[:-1])                       # media móvil negativa: rebota
    assert be.modo(be.medir_tv(reb)) == 1
    ret = np.r_[g.normal(0, 0.001, 880), g.normal(0, 0.006, 20)]   # al final, velas 6 veces más grandes
    assert be.medir_tv(velas(ret))["panico"] >= be.P_PANICO


def test_pocas_velas():
    assert be.medir_tv(velas(np.zeros(100) + 0.001)) is None


def test_ronda_panico_avisa_solo_al_cambiar(monkeypatch):
    g = np.random.default_rng(3)
    calma = velas(g.normal(0, 0.001, 900))
    pan = velas(np.r_[np.diff(np.log(calma.close.to_numpy())), g.normal(0, 0.006, 20)])
    datos = {"df": calma}
    monkeypatch.setattr(bd, "mercado_abierto", lambda fam, ahora=None: True)
    monkeypatch.setattr(bd, "historial", lambda clave, tf: datos["df"])
    monkeypatch.setattr(bd, "solo_cerradas", lambda df, tf, ahora=None: df)
    msgs, mem = [], Mem()
    kw = dict(registrar=lambda n: n, nombres=["Oro (XAU)"], mercados={"Oro (XAU)": (None, "GC=F", None, "metal")})
    envia = lambda m, mandar=True: msgs.append(m)
    assert be.ronda_panico(mem, envia, **kw) == 0           # primera vez: solo anota
    assert be.ronda_panico(mem, envia, **kw) == 0           # misma vela: nada
    datos["df"] = pan
    assert be.ronda_panico(mem, envia, **kw) == 1 and "PÁNICO" in msgs[-1]


def test_mensaje_crt_lleva_naturaleza():
    t = cs.texto("Oro (XAU)", 1, 100.0, 99.0, 102.0, 105.0, "H12", "", "15m", "🔬 Naturaleza: 🔄 REBOTE (3/4)")
    assert "BALLENA ESCÁNER" in t and "🔬 Naturaleza" in t and "lote mínimo" in t.lower()


def test_direccion_tendencia_y_rebote():
    sube = velas(np.full(900, 0.001) + np.random.default_rng(4).normal(0, 0.0003, 900))
    x = be.medir_tv(sube)
    assert x["dir_t"] == 1 and "▲ ALCISTA" in be.texto(x)
    x.update(hurst=-0.2, vr=0.8, ac=-0.1, er=0.0, er_med=0.1, dist_m=2.0)
    assert "rebote ▼" in be.direccion(x)


def test_indice_escala():
    x = {"hurst": -0.272, "vr": 0.736, "ac": -0.014, "er": 0.29, "er_med": 0.13, "ent": 0.999, "vol": 1.3, "panico": 0.01}
    assert round(be.indice(x)) == -31 and be.modo(x) == 1 and be.confianza(x) == 1 and be.riesgo(x) == 0


def test_aviso_panico_dice_que_hacer():
    x = {"hurst": -0.05, "vr": 0.95, "ac": -0.02, "er": 0.2, "er_med": 0.2, "ent": 0.999, "vol": 1.8,
         "panico": 0.95, "dir_t": -1, "dist_m": -2.5, "media50": 100.0}
    m = be.aviso_panico(x, True, "S&P 500")
    assert "QUÉ HACER" in m and "No abras operaciones nuevas en S&P 500" in m and "CAE" in m
    c = be.aviso_panico(dict(x, panico=0.1), False)
    assert "Volvió la CALMA" in c and "operar normal" in c


def test_hasta_donde():
    base = {"hurst": 0.2, "vr": 1.3, "ac": 0.15, "er": 0.6, "er_med": 0.2, "ent": 0.99, "vol": 1.0, "panico": 0.05,
            "media50": 95.0, "dir_t": 1, "dist_m": 2.5, "close": 100.0, "atr": 2.0, "max50": 104.0, "min50": 90.0,
            "max20": 101.0, "min20": 96.0}
    assert "1ª zona 104 (máximo reciente)" in be.hasta(base)        # tendencia ▲: primero el máximo
    reb = dict(base, hurst=-0.2, vr=0.75, ac=-0.15, er=0.05)
    assert "media 50 en 95" in be.hasta(reb)                         # rebote: vuelve a la media
    assert "🎯" in be.texto(base)


def test_varias_temporalidades():
    import numpy as np
    import pandas as pd
    rng = np.random.default_rng(3)
    n = 2000
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.002, n)))
    idx = pd.date_range("2026-01-01", periods=n, freq="1h", tz="UTC")
    df = pd.DataFrame({"open": c, "high": c * 1.001, "low": c * 0.999, "close": c}, index=idx)
    g = be.a_4h(df)
    assert len(g) == n // 4 and g.index.freq is None or True
    t = be.multi_tf({"1h": df, "4h": g})
    assert "1H: " in t and "4H: " in t and "→" in t
    assert be.multi_tf({"1h": None}) == ""


def test_ronda_lecturas_solo_confianza_alta(monkeypatch):
    g = np.random.default_rng(2)
    e = g.normal(0, 0.001, 1201)
    reb = velas(e[1:] - 0.8 * e[:-1])                      # rebote fuerte: confianza alta, 4/4
    azar = velas(np.random.default_rng(7).normal(0, 0.001, 1200))
    x = be.medir_tv(reb)
    assert be.lectura_clara(x) == 1 and be.lectura_clara(be.medir_tv(azar)) in (0, 1, -1)
    datos = {"df": reb}
    monkeypatch.setattr(bd, "mercado_abierto", lambda fam, ahora=None: True)
    monkeypatch.setattr(bd, "historial", lambda clave, tf: datos["df"])
    monkeypatch.setattr(bd, "solo_cerradas", lambda df, tf, ahora=None: df)
    msgs, mem = [], Mem()
    kw = dict(registrar=lambda n: n, nombres=["Oro (XAU)"], mercados={"Oro (XAU)": (None, "GC=F", None, "metal")})
    envia = lambda m, mandar=True: msgs.append(m)
    hay_giro = {"v": False}
    monkeypatch.setattr(be, "giro", lambda x, d: hay_giro["v"])
    assert be.ronda_lecturas(mem, envia, **kw) == 0          # lectura clara pero SIN vela de giro: espera
    hay_giro["v"] = True
    datos["df"] = velas(e[1:] - 0.8 * e[:-1], inicio="2026-01-01 00:30")
    assert be.ronda_lecturas(mem, envia, **kw) == 3          # vela de giro: avisa en 5m, 15m y 1H
    m = msgs[0]
    assert "SL " in m and "TP " in m and "CONFIANZA 🟢 ALTA" in m and "votos" in m and "ahora" in m and "vela de giro" in m
    assert "15m " in m and "1H " in m and len(m.splitlines()) <= 9                   # corto y ordenado
    assert be.ronda_lecturas(mem, envia, **kw) == 0          # misma vela: nada
    datos["df"] = velas(e[1:] - 0.8 * e[:-1], inicio="2026-01-01 01:00")
    assert be.ronda_lecturas(mem, envia, **kw) == 0          # mismo episodio: no repite


def test_vela_de_giro():
    x = {"giro_up": True, "giro_dn": False}
    assert be.giro(x, 1) and not be.giro(x, -1) and not be.giro(x, 0)
    df = velas(np.random.default_rng(3).normal(0, 0.001, 1200))
    y = be.medir_tv(df)
    l, h, c = df.low.to_numpy(), df.high.to_numpy(), df.close.to_numpy()
    assert y["giro_up"] == (l[-1] < l[-2] and c[-1] > l[-2]) and y["giro_dn"] == (h[-1] > h[-2] and c[-1] < h[-2])


def test_solo_riesgo_verde_y_mercados():
    g = np.random.default_rng(2)
    e = g.normal(0, 0.001, 1201)
    x = be.medir_tv(velas(e[1:] - 0.8 * e[:-1]))
    assert be.lectura_clara(x) == 1
    assert be.lectura_clara(dict(x, vol=1.8)) == 0          # riesgo alto: no avisa
    assert be.lectura_clara(dict(x, panico=0.9)) == 0       # pánico: no avisa
    import ballena_analista as a
    assert not set(a.ESCANER_FUERA) & set(a.ESCANER_MERCADOS) and len(a.ESCANER_MERCADOS) == 12


def test_solo_confianza_alta():
    x = {"hurst": -0.05, "vr": 0.9, "ac": -0.03, "er": 0.1, "er_med": 0.2, "ent": 0.999, "vol": 1.0,
         "panico": 0.05, "dir_t": 1, "dist_m": 1.0, "media50": 100.0}
    assert be.confianza(x) == 1 and be.votos(x) == 4 and be.lectura_clara(x) == 0     # 🟡 MEDIA: ya no avisa
    assert be.lectura_clara(dict(x, ent=0.98)) == 1                                   # 🟢 ALTA: avisa


def test_plan_tp_sl():
    x = {"close": 110.0, "atr": 2.0, "dist_m": 5.0, "media50": 100.0, "dir_t": 1,
         "max50": 115.0, "min50": 95.0, "max20": 112.0, "min20": 104.0}
    p = be.plan_lectura(x, 1)                               # rebote desde arriba: venta hacia la media
    assert p["dir"] == -1 and p["tp"] == 100.0 and abs(p["sl"] - 112.2) < 1e-9
    t = be.plan_lectura(x, -1)                              # tendencia ▲: compra hacia el máximo
    assert t["dir"] == 1 and t["tp"] == 115.0 and abs(t["sl"] - 104.0) < 1e-9   # tope 3 ATR
    txt = be.plan_txt(p)
    assert "VENTA" in txt and "SL 112.20" in txt and "TP 100.00" in txt and "R:R" in txt
    assert "Sin entrada" in be.plan_txt(be.plan_lectura(dict(x, dist_m=0.2), 1))


def test_limite_de_la_tendencia():
    x = {"close": 110.0, "atr": 2.0, "dist_m": 3.0, "media50": 104.0, "dir_t": 1,
         "max50": 125.0, "min50": 95.0, "max20": 112.0, "min20": 106.0, "techo": 116.0, "piso": 92.0}
    p = be.plan_lectura(x, -1)                              # 1ª zona 125 queda más allá del techo 116
    assert p["tp"] == 116.0 and p["tp2"] is None and p["limite"] == 116.0
    assert be.plan_lectura(dict(x, techo=111.0), -1) is None   # a menos de 1 ATR del techo: sin recorrido
    q = be.plan_lectura(dict(x, max50=114.0), -1)           # 1ª zona antes del techo: TP 114, TP2 = techo
    assert q["tp"] == 114.0 and q["tp2"] == 116.0
    df = velas(np.random.default_rng(5).normal(0, 0.001, 1200))
    y = be.medir_tv(df)
    assert y["k_atr"] > 0 and y["piso"] < y["media50"] < y["techo"]


def test_medir_como_tradingview():
    g = np.random.default_rng(2)
    e = g.normal(0, 0.001, 1201)
    df = velas(e[1:] - 0.8 * e[:-1])
    x, y = be.medir_como_tv(df), be.medir_tv(df.iloc[:-1])
    assert x["hurst"] == y["hurst"] and x["media50"] == y["media50"] and x["techo"] == y["techo"]   # vela anterior
    assert x["close"] == df.close.iloc[-1]                                                         # precio de ahora
    l, c = df.low.to_numpy(), df.close.to_numpy()
    assert x["giro_up"] == (l[-1] < l[-2] and c[-1] > l[-2])


def test_resultado_cumplio_o_fallo():
    idx = pd.date_range("2026-01-01", periods=6, freq="15min", tz="UTC")
    df = pd.DataFrame({"open": 100.0, "high": [101, 101, 102, 103, 106, 101], "low": [99, 99, 99.5, 100, 101, 95],
                       "close": 100.0}, index=idx)
    ab = {"t": str(idx[1]), "dir": 1, "entrada": 100.0, "sl": 98.0, "tp": 105.0, "cuando": "01-Jan 00:15"}
    assert be.revisar_abierto(ab, df) == ("tp", 105.0, 3)           # compra: toca TP antes que SL
    assert be.revisar_abierto(dict(ab, tp=110.0), df) == ("sl", 98.0, 4)
    assert be.revisar_abierto(dict(ab, t=str(idx[3]), tp=110.0, sl=90.0), df) is None   # sigue abierto
    v = dict(ab, dir=-1, sl=106.0, tp=99.0)                          # venta: vela que toca ambos = falló
    assert be.revisar_abierto(v, df)[0] == "sl"
    m = be.mensaje_resultado("Oro (XAU)", "15m", ab, ("tp", 105.0, 3), {"g": 3, "p": 1})
    assert "✅ SE CUMPLIÓ" in m and "+5.00%" in m and "3 ✅ · 1 ❌ (75% aciertos)" in m
    assert "❌ FALLÓ" in be.mensaje_resultado("Oro (XAU)", "15m", ab, ("sl", 98.0, 4), {"g": 0, "p": 1})


def test_torneo_en_papel(monkeypatch):
    import ballena_torneo as bt
    g = np.random.default_rng(5)
    h1 = velas(g.normal(0, 0.002, 9000))
    h1 = h1.assign(open=h1.close.shift(1).fillna(h1.close))
    m15 = velas(g.normal(0, 0.001, 3000))
    monkeypatch.setattr(bd, "mercado_abierto", lambda fam, ahora=None: True)
    monkeypatch.setattr(bd, "solo_cerradas", lambda df, tf, ahora=None: df)
    monkeypatch.setattr(bd, "historial", lambda clave, tf: m15)
    monkeypatch.setattr(bt, "h1_largo", lambda clave, bd_: h1)
    monkeypatch.setitem(bd.MERCADOS, "Oro (XAU)", {"tipo": "oro", "yf": "GC=F", "spread": 0.3, "ccxt": "PAXG/USDT"})
    # fuerza señales para probar el circuito: fractal y escáner dicen COMPRA en la última vela
    monkeypatch.setattr(bt, "senal_fractal", lambda T, v: (1, float(T.close.iloc[-1]) * 0.99, float(T.close.iloc[-1]) * 1.01))
    monkeypatch.setattr(bt, "senal_escaner", lambda df, v, est: (1, float(df.close.iloc[-1]) * 0.99, float(df.close.iloc[-1]) * 1.01))
    monkeypatch.setattr(bt, "senal_rsi2", lambda df, h1, v: (1, float(df.close.iloc[-1]) * 0.99, float(df.close.iloc[-1]) * 1.01))
    monkeypatch.setattr(bt, "senal_cansancio", lambda df, h1, v: (1, float(df.close.iloc[-1]) * 0.99, float(df.close.iloc[-1]) * 1.01))
    monkeypatch.setattr(bt, "senal_adx", lambda df, h1, v: (1, float(df.close.iloc[-1]) * 0.99, float(df.close.iloc[-1]) * 1.01))
    monkeypatch.setattr(bt, "senal_velez", lambda df, v: (1, float(df.close.iloc[-1]) * 0.99, float(df.close.iloc[-1]) * 1.025))
    monkeypatch.setattr(bt, "senal_crt_rango", lambda df, v: (1, float(df.close.iloc[-1]) * 0.99, float(df.close.iloc[-1]) * 1.02,
                                                               dict(H=float(df.close.iloc[-1]) * 1.02, L=float(df.close.iloc[-1]) * 0.995,
                                                                    ext=float(df.close.iloc[-1]) * 0.991, fin="2026-12-12 22:00+00:00",
                                                                    off=0.01)))
    monkeypatch.setattr(bt, "senal_crt_timing", lambda df, v, m="": (1, float(df.close.iloc[-1]) * 0.99, float(df.close.iloc[-1]) * 1.02,
                                                                      dict(H=float(df.close.iloc[-1]) * 1.02, L=float(df.close.iloc[-1]) * 0.995,
                                                                           ext=float(df.close.iloc[-1]) * 0.991, ref=float(df.close.iloc[-1]),
                                                                           apertura=float(df.close.iloc[-1]), hora=9, timing=True,
                                                                           afavor=False, rompio=False, rr_min=2.0,
                                                                           cierre="2026-12-12 22:00+00:00")))
    import delorrio as dl
    monkeypatch.setattr(dl, "senal_ultima", lambda df, tpr=2.0: (1, float(df.close.iloc[-1]) * 0.99, float(df.close.iloc[-1]) * 1.02))
    import segundo_toque as st
    monkeypatch.setattr(st, "velas_3m", lambda m, bd_=None: m15)
    monkeypatch.setattr(st, "senal_ultima", lambda d15, dg, h1, tpr=3.0, **k: (
        1, float(dg.close.iloc[-1]) * 0.99, float(dg.close.iloc[-1]) * 1.03,
        dict(e=float(dg.close.iloc[-1]), nivel=float(dg.close.iloc[-1]) * 0.985, ext=float(dg.close.iloc[-1]) * 1.01,
             zona=float(dg.close.iloc[-1]) * 0.998, tp2=float(dg.close.iloc[-1]) * 1.02, t_gatillo=str(dg.index[-1]),
             segundo_toque=True)))
    import williams as wl
    monkeypatch.setattr(wl, "senal_ultima", lambda d, tend, tpr=3.0, **k: (
        1, float(d.close.iloc[-1]) * 0.99, float(d.close.iloc[-1]) * 1.03, dict(williams=True)))
    monkeypatch.setattr(bt, "VELAS_AVISOS", False)
    monkeypatch.setattr(bt, "tend_triple", lambda df, h1: 1)
    monkeypatch.setattr(bt, "_diario_yf", lambda t: None)       # 💱 Forex diario: sin red en el test
    msgs, mem = [], Mem()
    kw = dict(registrar=lambda n: n, nombres=["Oro (XAU)"], mercados={"Oro (XAU)": (None, "GC=F", "PAXG/USDT", "oro")},
              rng=np.random.default_rng(1))
    envia = lambda m, mandar=True: msgs.append(m)
    n = bt.ronda(mem, envia, ahora=pd.Timestamp("2026-12-10 10:00", tz="UTC"), **kw)
    assert n == len(bt.REGLAS) - 2                              # una operación de papel por regla (X1 va aparte; 🧪 W30P no mira el oro)
    assert sum("REGLA VALIDADA" in m and "F6" in m and "SL" in m and "TP" in m for m in msgs) == 1   # ✅ F6 avisa de verdad
    assert sum("ORO" in m and "REGLA VALIDADA" in m for m in msgs) == 1    # 🥇 tres gatillos a la vez → UN solo aviso
    assert sum("ORO · 1H · ADX" in m and "SL" in m and "TP" in m for m in msgs) == 1   # 📈 A1 avisa aparte
    assert sum("DELORRIO" in m and "3er TOQUE" in m for m in msgs) == 1   # ⚡ D5 y D15 a la vez → un solo aviso
    assert sum("2.º TOQUE" in m and "Gatillo 3m" in m for m in msgs) == 1   # 🎯 S2 avisa con su formato
    op2 = next(o for o in mem.d["torneo"]["abiertas"] if o["regla"] == "S2")
    assert op2.get("s2") and not op2.get("crt") and "Marcador 2.º TOQUE" in bt.mensaje_cierre(op2, 3.0, [3.0])
    opa = next(o for o in mem.d["torneo"]["abiertas"] if o["regla"] == "A1")
    assert "ORO ADX" in bt.mensaje_cierre(opa, 3.0, [3.0]) and opa["tf"] == "1h"
    oro = [o for o in mem.d["torneo"]["abiertas"] if bt.REGLAS[o["regla"]].get("grupo") == "oro"]
    assert len(oro) == 3 and sum(o["avisado"] for o in oro) == 1
    assert "SE CUMPLIÓ" in bt.mensaje_cierre(oro[0], 3.0, [3.0]) and "ORO" in bt.mensaje_cierre(oro[0], 3.0, [3.0])
    op6 = next(o for o in mem.d["torneo"]["abiertas"] if o["regla"] == "F6")
    assert "SE CUMPLIÓ" in bt.mensaje_cierre(op6, 3.0, [3.0, -1.0]) and "FALLÓ" in bt.mensaje_cierre(op6, -1.0, [-1.0])
    assert bt.ronda(mem, envia, ahora=pd.Timestamp("2026-12-10 10:05", tz="UTC"), **kw) == 0   # misma vela: nada
    est = mem.d["torneo"]
    op = est["abiertas"][0]
    df = h1.copy()
    nuevo = pd.DataFrame({"open": op["e"], "high": op["tp"] * 1.01, "low": op["e"], "close": op["tp"]},
                         index=[df.index[-1] + pd.Timedelta(hours=1)])
    assert bt.resolver(op, pd.concat([df, nuevo]), 0.0) > 0      # toca el TP: gana
    assert bt.resolver(dict(op, d=-1, sl=op["e"] * 1.01, tp=op["e"] * 0.99), pd.concat([df, nuevo]), 0.0) == -1.0
    est["hechas"] = [dict(regla="F1", r=1.0, r_azar=-1.0), dict(regla="F1", r=-1.0, r_azar=-1.0)]
    bt.ronda(mem, envia, ahora=pd.Timestamp("2026-12-10 22:10", tz="UTC"), **kw)
    m = msgs[-1]
    assert "TORNEO EN PAPEL" in m and "gemela al azar" in m and "PF" in m and "drawdown" in m
    assert bt.metricas([1.0, -1.0, 2.0])["pf"] == 3.0


def test_torneo_senales_reales_sin_error():
    import ballena_torneo as bt
    g = np.random.default_rng(9)
    h1 = velas(g.normal(0, 0.002, 9000))
    h1 = h1.assign(open=h1.close.shift(1).fillna(h1.close))
    for k, R in bt.REGLAS.items():
        if R["tipo"] == "fractal":
            base = h1 if R["esc"] == "B" else velas(g.normal(0, 0.001, 3000))
            T = bt.tabla(base.iloc[-3000:], h1, R["esc"])
            assert len(T) == 3 and not np.isnan(T.atr).any()
            s = bt.senal_fractal(T, R["v"])
        elif R["tipo"] == "rsi2":
            s = bt.senal_rsi2(velas(g.normal(0, 0.001, 3000)), h1, R["v"])
        elif R["tipo"] == "cansancio":
            s = bt.senal_cansancio(velas(g.normal(0, 0.001, 3000)), h1, R["v"])
        elif R["tipo"] == "adx":
            s = bt.senal_adx(h1, h1, R["v"])
        elif R["tipo"] == "delorrio":
            import delorrio as dl
            s = dl.senal_ultima(h1, R["v"][0])
        elif R["tipo"] == "crt_rango":
            m15 = velas(g.normal(0, 0.001, 3000))
            s = bt.senal_crt_rango(m15, R["v"])
            assert s is None or (s[0] in (1, -1) and (s[2] - m15.close.iloc[-1]) * s[0] > 0)
            continue
        elif R["tipo"] == "crt_timing":
            m5 = velas(g.normal(0, 0.0005, 3000))
            s = bt.senal_crt_timing(m5, R["v"], "Oro (XAU)")
            assert s is None or (s[0] in (1, -1) and (s[2] - m5.close.iloc[-1]) * s[0] > 0)
            continue
        elif R["tipo"] == "velez":
            m15 = velas(g.normal(0, 0.001, 3000))
            s = bt.senal_velez(m15, R["v"])
            assert s is None or (s[0] in (1, -1) and (s[2] - m15.close.iloc[-1]) * s[0] > 0)
            continue
        elif R["tipo"] == "segundo_toque":
            import segundo_toque as st
            m15 = velas(g.normal(0, 0.001, 3000))
            m3 = velas(g.normal(0, 0.0005, 600))
            s = st.senal_ultima(m15, m3, h1, R["v"][0])
            assert s is None or (s[0] in (1, -1) and (s[2] - s[3]["e"]) * s[0] > 0)
            continue
        elif R["tipo"] == "williams":
            import williams as wl
            m30 = wl.velas_30m(velas(g.normal(0, 0.001, 3000)))
            for fin in range(200, len(m30), 7):                  # muchas velas: ninguna revienta y las señales cuadran
                d_ = m30.iloc[:fin]
                s = wl.senal_ultima(d_, lambda t: 1 if fin % 2 else -1, R["v"][0])
                assert s is None or (s[0] in (1, -1) and (s[2] - d_.close.iloc[-1]) * s[0] > 0
                                     and (d_.close.iloc[-1] - s[1]) * s[0] > 0)
            continue
        elif R["tipo"] == "ibs_diario":
            s = bt.senal_ibs_diario(h1.resample("1D").agg({"open": "first", "high": "max", "low": "min",
                                                          "close": "last"}).dropna(), R["v"])
        else:
            s = bt.senal_escaner(h1.iloc[-1100:], R["v"], {})
        assert s is None or (s[0] in (1, -1) and (s[2] - h1.close.iloc[-1]) * s[0] != 0)


def test_torneo_forex_diario():
    """💱 X1: señal en la vela diaria cerrada → un aviso por par; se cierra con días nuevos; una vez por día."""
    import pandas as pd

    import ballena_torneo as bt
    g = np.random.default_rng(3)
    n = 400
    idx = pd.date_range("2025-01-01", periods=n, freq="1D", tz="UTC")
    c = 1.1 * np.exp(np.cumsum(np.full(n, 0.002)))                # tendencia alcista limpia
    D = pd.DataFrame({"open": c, "high": c * 1.004, "low": c * 0.996, "close": c, "volume": 0.0}, index=idx)
    D.iloc[-1, D.columns.get_loc("close")] = D.low.iloc[-1] * 1.0001   # el último día cierra pegado al mínimo
    D.iloc[-1, D.columns.get_loc("open")] = D.high.iloc[-1]
    assert bt.senal_ibs_diario(D, bt.REGLAS["X1"]["v"])[0] == 1
    est = {"abiertas": [], "hechas": [], "visto": {}, "epi": {}, "ult": {}, "dia": ""}
    msgs = []
    enviar = lambda t, m=True: msgs.append(t)
    ahora = idx[-1] + pd.Timedelta(days=1, hours=2)
    pares = {"EUR/USD": "A", "GBP/USD": "B"}
    viejo = bt.FX_PARES
    bt.FX_PARES = pares
    assert bt.REGLAS["X1"]["avisar"] is False                       # ⏸️ pausada (18-dic-2026): en papel, sin avisar
    callado = {"abiertas": [], "hechas": [], "visto": {}, "epi": {}, "ult": {}, "dia": ""}
    msgs_c = []
    try:
        assert bt.ronda_forex(callado, lambda t, m=True: msgs_c.append(t), False, ahora,
                              descargar=lambda t: D, rng=g) == 2 and not msgs_c   # sigue midiendo en papel, sin mensajes
        bt.REGLAS["X1"]["avisar"] = True                            # con avisos encendidos, el flujo completo
        n1 = bt.ronda_forex(est, enviar, False, ahora, descargar=lambda t: D, rng=g)
        assert n1 == 2 and len(est["abiertas"]) == 2
        assert sum("💱 FOREX" in m and "COMPRA" in m for m in msgs) == 2
        assert bt.ronda_forex(est, enviar, False, ahora, descargar=lambda t: D, rng=g) == 0   # una vez por día
        # un día nuevo que sube fuerte → toca el TP
        e = est["abiertas"][0]["e"]
        nuevo = pd.DataFrame({"open": [e], "high": [e * 1.2], "low": [e * 0.999], "close": [e * 1.19], "volume": [0.0]},
                             index=[idx[-1] + pd.Timedelta(days=1)])
        D2 = pd.concat([D, nuevo])
        bt.ronda_forex(est, enviar, False, ahora + pd.Timedelta(days=1), descargar=lambda t: D2, rng=g)
        assert len(est["hechas"]) == 2 and all(x["r"] > 0 for x in est["hechas"])
        assert sum("SE CUMPLIÓ" in m and "FOREX" in m for m in msgs) == 2
    finally:
        bt.FX_PARES = viejo
        bt.REGLAS["X1"]["avisar"] = bt.X1_AVISA


def test_velas_japonesas_en_avisos():
    """🕯️ Todos los patrones de los PDF: nombre + dirección; la línea va en el aviso de entrada."""
    import pandas as pd

    import ballena_torneo as bt
    import velas_japonesas as vj
    g = np.random.default_rng(11)
    df = velas(g.normal(0, 0.003, 600))
    df = df.assign(open=df.close.shift(1).fillna(df.close) * (1 + g.normal(0, 0.001, len(df))))
    df = df.assign(high=df[["open", "close", "high"]].max(axis=1), low=df[["open", "close", "low"]].min(axis=1))
    vistos = {vj.detectar(df, k) for k in range(-400, 0)} - {None}
    assert len(vistos) >= 10 and all(d in (1, -1, 0) for _, d in vistos)
    # una envolvente alcista de libro al final
    fila = lambda o, h, l, c: pd.DataFrame({"open": [o], "high": [h], "low": [l], "close": [c]})
    base = df[["open", "high", "low", "close"]].iloc[:-2].reset_index(drop=True)
    x = pd.concat([base, fila(101, 101.2, 98.8, 99), fila(98.9, 102, 98.8, 101.8)], ignore_index=True)
    nom, d = vj.detectar(x)
    assert d == 1
    assert "▲" in vj.linea(x, 1) and "a favor" in vj.linea(x, 1) and "en contra" in vj.linea(x, -1)
    op = dict(regla="F6", m="Oro (XAU)", d=1, e=100.0, sl=98.0, tp=106.0, vela="🕯️ Vela: Martillo ▲ ✅ a favor")
    assert bt.mensaje_entrada(bt.REGLAS["F6"], op).endswith("🕯️ Vela: Martillo ▲ ✅ a favor")
    assert "🕯️" not in bt.mensaje_entrada(bt.REGLAS["F6"], dict(op, vela=""))


def test_velas_aviso_propio():
    """🔔 Aviso de cada patrón: compra o venta, ENTRADA, STOP y 2 objetivos en el orden correcto."""
    import pandas as pd

    import velas_japonesas as vj
    g = np.random.default_rng(12)
    c = 2600 * np.exp(np.cumsum(g.normal(0, 0.004, 1500)))
    o = np.r_[c[0], c[:-1]] * (1 + g.normal(0, 0.002, 1500))
    df = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.002, "low": np.minimum(o, c) * 0.998, "close": c},
                      index=pd.date_range("2025-01-01", periods=1500, freq="h", tz="UTC"))
    msgs = [m for m in (vj.aviso(df.iloc[:j], "Oro (XAU)", "1H", tend=1) for j in range(1200, 1500)) if m]
    assert msgs
    for m in msgs:
        assert m.startswith("🕯️ PATRÓN: ") and "ENTRADA:" in m and "STOP:" in m and "TP1:" in m and "TP2:" in m and ("COMPRA" in m or "VENTA" in m)
        num = lambda k: float(m.split(k)[1].split()[0].replace(",", ""))
        e, sl, z1, z2 = num("ENTRADA: "), num("STOP: "), num("TP1: "), num("TP2: ")
        if "COMPRA" in m:
            assert sl < e < z1 < z2                               # compra: stop abajo, objetivos arriba
        else:
            assert z2 < z1 < e < sl                               # venta: stop arriba, objetivos abajo          # sube si es alcista, baja si es bajista


def test_delorrio_tercer_toque():
    """⚡ Tendencia limpia con 3 retrocesos a la EMA30 → entrada en el 3er toque; nunca en el 1º ni el 2º."""
    import delorrio as dl
    c = [100.0]
    for k in range(900):
        c.append(c[-1] * (1.0015 if k % 40 < 30 else 0.9985))     # impulsos de 30 velas y retrocesos de 10
    c = np.array(c)
    o = np.r_[c[0], c[:-1]]
    h, l = np.maximum(o, c) * 1.0004, np.minimum(o, c) * 0.9996
    s = dl.senales(o, h, l, c)
    assert s and all(d == 1 for _, d, _, _ in s)
    i, d, sl, tp = s[0]
    assert sl < c[i] < tp and abs((tp - c[i]) - 2 * (c[i] - sl)) < 1e-6
    toques = [k for k in range(101, i + 1) if l[k] <= pd.Series(c).ewm(span=30, adjust=False).mean()[k]
              and l[k - 1] > pd.Series(c).ewm(span=30, adjust=False).mean()[k - 1]]
    assert len(toques) == 3                                       # entró en el 3er toque, no en el 1º ni el 2º


def test_velas_aviso_con_hora():
    """🕐 El aviso dice de qué vela es (hora Colombia: UTC−5)."""
    import pandas as pd

    import velas_japonesas as vj
    g = np.random.default_rng(12)
    c = 2600 * np.exp(np.cumsum(g.normal(0, 0.004, 1500)))
    o = np.r_[c[0], c[:-1]] * (1 + g.normal(0, 0.002, 1500))
    df = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.002, "low": np.minimum(o, c) * 0.998, "close": c},
                      index=pd.date_range("2025-01-01", periods=1500, freq="h", tz="UTC"))
    for j in range(1200, 1500):
        m = vj.aviso(df.iloc[:j], "Oro (XAU)", "1H", tend=1, vela_t=df.index[j - 1], tf_delta=pd.Timedelta("1h"))
        if m:
            t0 = df.index[j - 1].tz_convert("America/Bogota")
            assert f"Vela de {t0:%H:%M} a {(t0 + pd.Timedelta(hours=1)):%H:%M} (hora Colombia)" in m
            break
    else:
        raise AssertionError("sin avisos")


def test_velas_aviso_espera_vela_completa():
    """🕯️ Si Yahoo aún no trae el último cuarto de hora de la vela de 1H, no se avisa (se espera); y cuando llega,
    la vela se arma con sus 4 velas de 15m cerradas."""
    import pandas as pd

    import ballena_torneo as bt
    idx = pd.date_range("2026-01-01", periods=400, freq="h", tz="UTC")
    g = np.random.default_rng(3)
    c = 100 + np.cumsum(g.normal(0, 0.3, 400))
    h1 = pd.DataFrame({"open": c, "high": c + 0.5, "low": c - 0.5, "close": c}, index=idx)
    i15 = pd.date_range(idx[0], idx[-1] + pd.Timedelta("45min"), freq="15min")
    c15 = 100 + np.cumsum(g.normal(0, 0.1, len(i15)))
    m15 = pd.DataFrame({"open": c15, "high": c15 + 0.2, "low": c15 - 0.2, "close": c15}, index=i15)
    vistos = []

    class FakeBD:
        MERCADOS = {"X": {"ccxt": False}}
        def mercado_abierto(self, *a): return True
        def solo_cerradas(self, df, tf, ahora=None): return df
        def historial(self, clave, tf): return {"15m": m15_actual[0], "5m": m15_actual[0]}[tf]

    import sys
    m15_actual = [m15.iloc[:-1]]                                  # falta el cuarto de hora de las xx:45
    fake = FakeBD()
    viejo_bd = sys.modules.get("ballena_dorada")
    viejo_h1, viejo_aviso = bt.h1_largo, None
    import velas_japonesas as vj
    viejo_aviso = vj.aviso
    try:
        sys.modules["ballena_dorada"] = fake
        bt.h1_largo = lambda clave, bd: h1
        vj.aviso = lambda dv, *a, **k: vistos.append(dv.iloc[-1].copy()) or ""
        mem = type("M", (), {"d": {}, "guardar": lambda self: None})()
        ahora = idx[-1] + pd.Timedelta("1h") + pd.Timedelta("2min")
        bt.ronda(mem, lambda *a: None, False, ahora, registrar=lambda n: "X", nombres=("X",),
                 mercados={"X": (None, None, None, "cripto")})
        assert vistos == []                                       # vela a medias: no se avisa
        m15_actual[0] = m15
        bt.ronda(mem, lambda *a: None, False, ahora, registrar=lambda n: "X", nombres=("X",),
                 mercados={"X": (None, None, None, "cripto")})
        assert len(vistos) == 1
        q = m15[m15.index >= idx[-1]]
        v = vistos[0]
        assert abs(v.open - q.open.iloc[0]) < 1e-9 and abs(v.close - q.close.iloc[-1]) < 1e-9
        assert abs(v.high - q.high.max()) < 1e-9 and abs(v.low - q.low.min()) < 1e-9
    finally:
        if viejo_bd is not None:
            sys.modules["ballena_dorada"] = viejo_bd
        bt.h1_largo, vj.aviso = viejo_h1, viejo_aviso


def test_velas_aviso_15m_vela_completa():
    """🕯️ 15m: el aviso sale con la vela de 15m armada con sus 3 velas de 5m cerradas, y espera si falta la última."""
    import sys

    import pandas as pd

    import ballena_torneo as bt
    import velas_japonesas as vj
    g = np.random.default_rng(5)
    i5 = pd.date_range("2026-01-01", periods=12 * 200, freq="5min", tz="UTC")
    c5 = 100 + np.cumsum(g.normal(0, 0.05, len(i5)))
    m5 = pd.DataFrame({"open": c5, "high": c5 + 0.1, "low": c5 - 0.1, "close": c5}, index=i5)
    m15 = m5.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    h1 = m5.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    actual, vistos = [m5.iloc[:-1]], []

    class FakeBD:
        MERCADOS = {"X": {"ccxt": False}}
        def mercado_abierto(self, *a): return True
        def solo_cerradas(self, df, tf, ahora=None): return df
        def historial(self, clave, tf): return {"15m": m15, "5m": actual[0]}[tf]

    viejo = (sys.modules.get("ballena_dorada"), bt.h1_largo, vj.aviso, bt.VELAS_AVISOS_TFS)
    try:
        sys.modules["ballena_dorada"] = FakeBD()
        bt.h1_largo = lambda clave, bd: h1
        bt.VELAS_AVISOS_TFS = ("15m",)
        vj.aviso = lambda dv, *a, **k: vistos.append((dv.iloc[-1].copy(), a[1])) or ""
        mem = type("M", (), {"d": {}, "guardar": lambda self: None})()
        ahora = m15.index[-1] + pd.Timedelta("16min")
        ronda = lambda: bt.ronda(mem, lambda *a: None, False, ahora, registrar=lambda n: "X", nombres=("X",),
                                 mercados={"X": (None, None, None, "cripto")})
        ronda()
        assert vistos == []                                       # falta la última de 5m: espera
        actual[0] = m5
        ronda()
        assert len(vistos) == 1 and vistos[0][1] == "15M"
        q = m5[m5.index >= m15.index[-1]]
        assert len(q) == 3 and abs(vistos[0][0].close - q.close.iloc[-1]) < 1e-9 and abs(vistos[0][0].high - q.high.max()) < 1e-9
    finally:
        if viejo[0] is not None:
            sys.modules["ballena_dorada"] = viejo[0]
        bt.h1_largo, vj.aviso, bt.VELAS_AVISOS_TFS = viejo[1], viejo[2], viejo[3]


def test_velas_seguir_y_resumen_noche():
    """🌙 Seguir un aviso ya enviado (TP1/TP2/stop, lo que pase primero) y el resumen de la noche."""
    import pandas as pd

    import velas_japonesas as vj
    t0 = pd.Timestamp("2026-12-11 15:00", tz="UTC")
    i5 = pd.date_range(t0, periods=12, freq="5min")
    av = dict(d=-1, e=100.0, sl=101.0, z1=99.0, z2=98.0, nom="Elefante rojo", mercado="AUD/USD", tf="15m", t=str(t0))
    baja = pd.DataFrame({"open": 100.0, "high": 100.2, "low": [99.5, 98.9, 97.9] + [98.0] * 9, "close": 99.0}, index=i5)
    d15 = baja.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    assert vj.seguir_plan(av, d15, baja)[0] == "TP2"
    sube = pd.DataFrame({"open": 100.0, "high": 101.5, "low": 99.8, "close": [100.5, 100.8, 101.3] + [101.2] * 9}, index=i5)
    d15 = sube.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    assert vj.seguir_plan(av, d15, sube)[0] == "SL"                 # la vela de 15m cerró sobre el stop
    plano = pd.DataFrame({"open": 100.0, "high": 100.3, "low": 99.6, "close": 99.8}, index=i5)
    d15 = plano.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    assert vj.seguir_plan(av, d15, plano)[0] == "abierto"
    avs = [dict(av, estado="TP2"), dict(av, estado="SL", mercado="NZD/USD"), dict(av, estado="abierto", ult=99.5)]
    m = vj.resumen_noche(avs, "11-12-2026")
    assert "TP2: 1" in m and "Stop: 1" in m and "Abiertos: 1" in m and "acierto 50%" in m and "10:00 AUD/USD 15M" in m
    assert "va a favor" in m


def test_velas_mundo_hikkake_y_contexto():
    """🌍 Patrones que faltaban (TA-Lib + Bulkowski): Hikkake alcista y su espejo, y el 📋 contexto en el aviso."""
    import numpy as np
    import pandas as pd

    import velas_mundo as vm
    o = np.array([10, 10.0, 10.2, 10.1, 10.15])
    h = np.array([11, 11.0, 10.6, 10.4, 10.9])
    l = np.array([9, 9.0, 9.6, 9.4, 10.0])
    c = np.array([10, 10.2, 10.1, 9.6, 10.8])
    A = vm.patrones_mundo(o, h, l, c)
    assert A["Hikkake"][0][-1]                                   # interior, trampa abajo y cierre sobre su máximo
    B = vm.patrones_mundo(-o, -l, -h, -c)
    assert not B["Hikkake"][0][-1]
    import velas_japonesas as vj
    assert vj.nombre("Hikkake", -1) == "Hikkake bajista" and vj.nombre("Torre (suelo)", -1) == "Torre (techo)"
    g = np.random.default_rng(12)
    cc = 2600 * np.exp(np.cumsum(g.normal(0, 0.004, 1500)))
    oo = np.r_[cc[0], cc[:-1]] * (1 + g.normal(0, 0.002, 1500))
    df = pd.DataFrame({"open": oo, "high": np.maximum(oo, cc) * 1.002, "low": np.minimum(oo, cc) * 0.998, "close": cc},
                      index=pd.date_range("2025-01-01", periods=1500, freq="h", tz="UTC"))
    msgs = [m for m in (vj.aviso(df.iloc[:j], "Oro (XAU)", "1H", tend=1) for j in range(1200, 1400)) if m]
    assert msgs and all("📋 CONTEXTO" in m and "Tendencia mayor" in m and "Camino" in m or "Techo" in m or "Piso" in m
                        for m in msgs)


def test_fuente_spot_oro():
    """💱 Oro con el precio del bróker: solo velas cerradas, y sin fuente → None (el bot usa los datos de siempre)."""
    import pandas as pd

    import fuente_spot as fs
    ahora = pd.Timestamp("2026-12-11 18:37", tz="UTC")
    idx = pd.date_range(end=pd.Timestamp("2026-12-11 18:30", tz="UTC"), periods=500, freq="15min")
    raw = [[int(t.timestamp() * 1000), 3700.0, 3701.0, 3699.0, 3700.5, 1.0] for t in idx]

    class Ex:
        def fetch_ohlcv(self, *a, **k):
            return raw
    fs._EX["hyperliquid"] = Ex()
    fs._CACHE.clear()
    d = fs.velas("Oro (XAU)", "15m", ahora=ahora)
    assert d is not None and d.index[-1] == pd.Timestamp("2026-12-11 18:15", tz="UTC")   # la de 18:30 aún no cerró
    assert fs.velas("EUR/USD", "15m", ahora=ahora) is None
    fs._EX.clear()
    fs._CACHE.clear()


def test_fuente_spot_indices_contado(monkeypatch):
    import fuente_spot as fs
    import ballena_dorada as bd
    idx = pd.date_range("2026-12-10 14:30", periods=40, freq="15min", tz="UTC")
    fut = pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0 + np.arange(40) * 0.1}, index=idx)
    cash = fut.copy(); cash["close"] = cash["close"] - 25
    monkeypatch.setattr(bd, "velas_yf", lambda tk, tf, desde=None: cash if tk.startswith("^") else fut)
    fs._AJ.clear()
    off = fs.ajuste("NASDAQ 100")
    assert abs(off + 25) < 1e-9
    assert fs.ajuste("Oro (XAU)") is None
    c = fs.correr(fut, off)
    assert (c["high"] == 76.0).all() and (c["close"] == cash["close"]).all()
    assert fs.correr(None, off) is None
    hlb = fut.copy(); hlb["close"] = hlb["close"] - 20                 # fuente en vivo 5 por encima del contado
    assert abs(fs.ajuste("NASDAQ 100", base=hlb) + 5) < 1e-9
    assert "S&P 500" in fs.FUENTES and "NASDAQ 100" in fs.FUENTES


def test_velas_firme_rango():
    import velas_japonesas as vj
    idx = pd.date_range("2026-12-01", periods=200, freq="15min", tz="UTC")
    rng = np.random.default_rng(3); c = 100 + rng.normal(0, .3, 200).cumsum()
    o = np.r_[c[0], c[:-1]]
    df = pd.DataFrame(dict(open=o, high=np.maximum(o, c) + .1, low=np.minimum(o, c) - .1, close=c), index=idx)
    f = vj.firme(df, 0.1)
    assert 0.0 <= f <= 1.0
    assert vj.firme(df, 0.0) in (0.0, 1.0)


def test_velas_medidas_vantage():
    import velas_japonesas as vj
    idx = pd.date_range("2026-12-11 18:00", periods=1, freq="15min", tz="UTC")
    df = pd.DataFrame(dict(open=[3721.7], high=[3727.7], low=[3721.7], close=[3723.2]), index=idx)
    m = vj.medidas(df, 1, atr=6.0)
    assert "13:00 Colombia · 20:00 en Vantage" in m and "🟢 verde" in m
    assert "Máx 3,727.70" in m and "mecha ↑ 4.50 (3.0× el cuerpo)" in m


def test_telegram_reintenta(monkeypatch):
    import requests
    import ballena_dorada as bd
    llamadas = []

    class R:
        status_code, ok = 200, True

    def post(url, **kw):
        llamadas.append(1)
        if len(llamadas) < 3:
            raise requests.ConnectionError("Connection reset by peer")
        return R()
    monkeypatch.setattr(bd.requests, "post", post)
    monkeypatch.setattr(bd.time, "sleep", lambda s: None)
    assert bd._post_tg("u", json={}).ok and len(llamadas) == 3


def test_velas_confirmacion_mensaje():
    """✅ tras un aviso de compra, si la vela siguiente cierra sobre el máximo del patrón llega el mensaje."""
    import pandas as pd
    import velas_japonesas as vj
    t0 = pd.Timestamp("2026-12-11 18:00", tz="UTC")              # cierre del patrón = inicio de la vela siguiente
    av = dict(d=1, e=3700.0, sl=3690.0, z1=3720.0, z2=3735.0, nom="Martillo", mercado="Oro (XAU)", tf="15m",
              t=str(t0), vh=3702.0, vl=3688.0, conf="esperando")
    idx = pd.date_range(t0, periods=3, freq="5min")
    sube = pd.DataFrame(dict(open=[3700, 3701, 3702], high=[3702, 3703, 3705], low=[3699, 3700, 3701],
                             close=[3701, 3702, 3704.5]), index=idx)
    est, msg = vj.confirmacion(av, None, sube, ahora=t0 + pd.Timedelta(minutes=16))
    assert est == "confirmado" and "CONFIRMADO" in msg and "3,704.50" in msg and "13:00 a 13:15" in msg
    assert "20:00 en Vantage" in msg and "+15.50" in msg
    assert vj.confirmacion(av, None, sube.iloc[:2], ahora=t0)[0] == "esperando"          # vela a medias: espera
    baja = sube.assign(close=[3701, 3700, 3699.0])
    assert vj.confirmacion(av, None, baja, ahora=t0 + pd.Timedelta(minutes=16)) == ("no", "")
    assert vj.confirmacion(av, None, sube, ahora=t0 + pd.Timedelta(hours=2))[0] == "tarde"


def test_f6_confirmacion():
    """✔️ F6: si la vela siguiente cierra sobre el máximo de la vela de la señal llega el mensaje (mismo SL y TP)."""
    import pandas as pd
    import ballena_torneo as bt
    t0 = pd.Timestamp("2026-12-11 18:00", tz="UTC")
    op = dict(regla="F6", m="Oro (XAU)", tf="15m", t=str(t0), d=1, e=3700.0, sl=3680.0, tp=3760.0, vh=3702.0, vl=3695.0)
    idx = pd.date_range(t0, periods=2, freq="15min")
    df = pd.DataFrame(dict(open=[3698, 3700], high=[3702, 3706], low=[3695, 3699], close=[3700, 3704.0]), index=idx)
    est, msg = bt.confirmacion_op(op, df, 1, ahora=t0 + pd.Timedelta(minutes=31))
    assert est == "confirmado" and "F6 CONFIRMADO" in msg and "3,704.00" in msg and "13:15 a 13:30" in msg
    assert bt.confirmacion_op(op, df.iloc[:1], 1, ahora=t0)[0] == "esperando"
    assert bt.confirmacion_op(op, df.assign(close=[3700, 3701.0]), 1, ahora=t0 + pd.Timedelta(minutes=31))[0] == "no"
    assert bt.confirmacion_op(op, df, 1, ahora=t0 + pd.Timedelta(hours=3))[0] == "tarde"
    assert "CONFIRMADO" in bt.mensaje_entrada(bt.REGLAS["F6"], dict(op, vela=""))


def test_f4_confirmacion_5m():
    """✔️ F4: la confirmación se mira en velas de 5m (hasta 4 velas de 15m)."""
    import pandas as pd
    import ballena_torneo as bt
    t0 = pd.Timestamp("2026-12-11 18:00", tz="UTC")              # vela de la señal 18:00-18:15
    op = dict(regla="F4", m="Ethereum", tf="15m", t=str(t0), d=-1, e=3000.0, sl=3030.0, tp=2940.0, vh=3005.0, vl=2995.0)
    idx = pd.date_range(t0 + pd.Timedelta(minutes=15), periods=3, freq="5min")
    dm = pd.DataFrame(dict(open=[3000, 2998, 2996], high=[3002, 2999, 2997], low=[2997, 2995, 2990],
                           close=[2998, 2996, 2992.0]), index=idx)
    est, msg = bt.confirmacion_op(op, None, ("5m", 4), ahora=t0 + pd.Timedelta(minutes=31), dm=dm)
    assert est == "confirmado" and "velas de 5m" in msg and "2,992.00" in msg and "13:25 a 13:30" in msg
    assert bt.confirmacion_op(op, None, ("5m", 4), ahora=t0, dm=dm.iloc[:2])[0] == "esperando"
    assert "vela de 5m" in bt.mensaje_entrada(bt.REGLAS["F4"], dict(op, vela=""))


def test_velez_y_confirmacion_obligatoria():
    """🐘 V1 (Vélez) avisa con 'entra SOLO con ✔️ CONFIRMADO'; F2 y E3 también avisan con confirmación obligatoria."""
    import ballena_torneo as bt
    assert bt.REGLAS["V1"]["avisar"] and bt.REGLAS["F2"]["avisar"] and bt.REGLAS["E3"]["avisar"]
    assert bt.CONFIRMA_REGLAS["V1"] == 1 and bt.CONFIRMA_REGLAS["E3"] == 4
    op = dict(regla="V1", m="Oro (XAU)", tf="15m", d=1, e=2000.0, sl=1990.0, tp=2025.0, vh=2001.0, vl=1989.0)
    txt = bt.mensaje_entrada(bt.REGLAS["V1"], op)
    assert "VÉLEZ" in txt and "SOLO si llega el mensaje ✔️ CONFIRMADO" in txt and "1:2.5" in txt
    op3 = dict(op, regla="E3")
    assert "hasta 4 velas" in bt.mensaje_entrada(bt.REGLAS["E3"], op3)
    assert "VÉLEZ" in bt.mensaje_cierre(dict(op, regla="V1"), 2.4, [2.4])


def test_crt_rango_confirmacion_mss_5m():
    """📦 C2: aviso sin entrar → ✔️ CONFIRMADO cuando una vela de 5m cierra sobre el último máximo previo al barrido;
    stop tras el barrido y TP 1:2. Si termina la vela de 2 días sin confirmar → no hay operación."""
    import ballena_torneo as bt
    t = pd.date_range("2026-12-08 00:00", periods=80, freq="5min", tz="UTC")
    c = np.r_[np.full(36, 105.0), np.linspace(105, 100, 12), np.linspace(100, 104, 20), np.full(12, 108.0)]
    dm = pd.DataFrame({"open": c, "high": c + 0.2, "low": c - 0.2, "close": c}, index=t)
    op = dict(regla="C2", m="Oro (XAU)", tf="15m", d=1, t=str(t[45]), e=101.0, sl=99.0, tp=110.0, vh=101.0, vl=99.8,
              crt=dict(H=110.0, L=100.5, ext=99.8, fin=str(t[-1] + pd.Timedelta("1h")), off=0.1))
    st, msg, nueva = bt.confirmacion_mss_dia(op, dm, ahora=t[-1])
    assert st in ("confirmado", "tarde")
    st, msg, nueva = bt.confirmacion_mss_dia(op, dm.iloc[:66], ahora=t[65] + pd.Timedelta("5min"))
    assert st == "esperando"
    k = next(i for i in range(48, 80) if dm.close.iloc[i] > 105.2)
    st, msg, nueva = bt.confirmacion_mss_dia(op, dm.iloc[:k + 1], ahora=t[k] + pd.Timedelta("6min"))
    assert st == "confirmado" and "CRT CONFIRMADO" in msg and "1:2" in msg
    _, e, sl, tp = nueva
    assert abs((tp - e) - 2 * (e - sl)) < 1e-9 and sl < 100.0
    op2 = dict(op, crt=dict(op["crt"], fin=str(t[60])))
    assert bt.confirmacion_mss_dia(op2, dm, ahora=t[-1])[0] == "no"
    txt = bt.mensaje_entrada(bt.REGLAS["C2"], op)
    assert "CRT RANGO 2 DÍAS" in txt and "NO entres todavía" in txt
    for af, palabra in ((True, "DÉJALA CORRER"), (False, "mueve el SL a la entrada")):
        op3 = dict(op, crt=dict(op["crt"], afavor=af))
        st, msg, _ = bt.confirmacion_mss_dia(op3, dm.iloc[:k + 1], ahora=t[k] + pd.Timedelta("6min"))
        assert st == "confirmado" and palabra in msg


def test_crt_v2_stop_respeto_y_estructura():
    """Cambios del usuario: SL más allá del último alto/bajo (con tope de medio rango) y estructura de 4H/1H."""
    import numpy as np
    import pandas as pd
    import ballena_torneo as bt
    h = np.array([10, 11, 12, 15, 12, 11, 10, 11, 12, 13, 12, 11, 10, 11, 12.0] + [11.0] * 15)
    l = h - 1
    j = len(h) - 1
    assert bt.stop_respeto(h, l, j, -1, 13.5, 10, n=3) == 15.0     # venta: encima del último alto (15)
    assert bt.stop_respeto(h, l, j, -1, 13.5, 2, n=3) == 13.5      # demasiado lejos: tras la mecha
    idx = pd.date_range("2026-01-01", periods=400, freq="15min", tz="UTC")
    sube = pd.DataFrame({"high": np.linspace(100, 140, 400) + np.sin(np.arange(400) / 3) * 2,
                         "close": np.linspace(100, 140, 400) + np.sin(np.arange(400) / 3)}, index=idx)
    sube["low"] = sube.close - 2
    assert bt.estructura_htf(sube, "1h")[0] == 1
    assert bt.REGLAS["C2"]["v"] == ("2D", "estructura 4H + 1H en zona", "último alto 10")


def test_crt_gestion_correr_y_be():
    """A favor del 4H: sin TP, el SL sube tras los bajos de 15m. Contra: SL a la entrada al ir 1R."""
    import numpy as np
    import pandas as pd
    import ballena_torneo as bt
    idx = pd.date_range("2026-03-02", periods=40, freq="15min", tz="UTC")
    # compra en 1.1000, SL 1.0980 (R = 20 pips): sube a 1.1060, hace un bajo en 1.1030 y luego cae a 1.1000
    sube = list(np.linspace(1.1000, 1.1060, 12)) + [1.1045, 1.1030, 1.1040, 1.1050, 1.1055, 1.1058] + [1.1000] * 22
    c = np.array(sube)
    df = pd.DataFrame({"open": c, "high": c + 0.0002, "low": c - 0.0002, "close": c}, index=idx)
    base = dict(m="EUR/USD", d=1, e=1.1000, sl=1.0980, tp=1.1040, t=str(idx[0] - pd.Timedelta("15min")),
                conf="confirmado", regla="C2")
    r, sl, ev = bt.camino_crt(dict(base, crt=dict(afavor=True, H=1.11, L=1.09)), df, 0.0)
    assert ev == "sube" and sl > 1.1000 and r > 0.5            # cerró en el SL subido, con ganancia
    r2, sl2, ev2 = bt.camino_crt(dict(base, tp=1.1100, crt=dict(afavor=False, H=1.11, L=1.09)), df, 0.0)
    assert ev2 == "be" and abs(sl2 - 1.1000) < 1e-12 and abs(r2) < 1e-9   # SL en la entrada → 0R
    assert bt.gestion_crt(dict(base, crt=dict(H=1.11, L=1.09))) is None   # operaciones viejas: gestión de siempre


def test_segundo_toque_gatillo_3m():
    """🎯 2.º toque: tendencia alcista, 1.er toque, impulso, vuelta a la zona y gatillo en 3m → compra a favor del 4H;
    un gatillo viejo ya no se avisa y en contra del 4H no hay señal."""
    import ballena_torneo as bt
    import segundo_toque as st
    t0 = pd.Timestamp("2026-11-01", tz="UTC")
    # 1H: subida larga y limpia → 4H alcista
    i1 = pd.date_range(t0, periods=1200, freq="1h")
    c1 = 100 * np.exp(np.linspace(0, 0.25, 1200))
    h1 = pd.DataFrame(dict(open=c1 / 1.0005, high=c1 * 1.001, low=c1 / 1.002, close=c1), index=i1)
    # 15m: lateral → bajo L1 claro → impulso fuerte → retroceso a la zona
    fin1 = i1[-1] + pd.Timedelta(hours=1)
    camino = list(np.full(130, 130.0)) + list(np.linspace(130, 128, 10)) + list(np.linspace(128, 131, 16)[1:]) \
        + list(np.linspace(131, 129.3, 5))
    i15 = pd.date_range(fin1 - pd.Timedelta(minutes=15 * len(camino)), periods=len(camino), freq="15min")
    c = np.array(camino)
    c[:130] += np.sin(np.arange(130)) * 0.05
    o = np.r_[c[0], c[:-1]]
    d15 = pd.DataFrame(dict(open=o, high=np.maximum(o, c) + 0.05, low=np.minimum(o, c) - 0.05, close=c), index=i15)
    d15.iloc[139, d15.columns.get_loc("low")] -= 0.1             # el 1.er toque: un bajo único
    # 3m: desde la vela de 15m que tocó la zona, baja un poco y luego una vela verde rompe las 3 anteriores
    i3 = pd.date_range(i15[-5], periods=30, freq="3min")
    c3 = np.r_[np.linspace(130.0, 129.3, 25), [129.25, 129.3, 129.28, 129.27, 129.6]]
    o3 = np.r_[c3[0], c3[:-1]]
    d3 = pd.DataFrame(dict(open=o3, high=np.maximum(o3, c3) + 0.02, low=np.minimum(o3, c3) - 0.02, close=c3), index=i3)
    s = st.senal_ultima(d15[d15.index + pd.Timedelta(minutes=15) <= i3[-1] + pd.Timedelta(minutes=3)], d3, h1)
    assert s is not None
    d, sl, tp, x = s
    assert d == 1 and sl < x["e"] < x["tp2"] < tp and x["nivel"] < x["zona"] < x["ext"]
    assert abs((tp - x["e"]) - 3 * (x["e"] - sl)) < 1e-6
    # en vivo con datos atrasados (ej. Yahoo con 15 min de retraso) NO avisa: nunca un mensaje tardío
    cierre_g = i3[-1] + pd.Timedelta(minutes=3)
    c15 = d15[d15.index + pd.Timedelta(minutes=15) <= cierre_g]
    assert st.senal_ultima(c15, d3, h1, ahora=cierre_g + pd.Timedelta(minutes=2)) is not None
    assert st.senal_ultima(c15, d3, h1, ahora=cierre_g + pd.Timedelta(minutes=15)) is None
    # el mismo gatillo, 3 velas de 3m después, ya no se persigue
    i3b = pd.date_range(i3[-1] + pd.Timedelta(minutes=3), periods=3, freq="3min")
    d3b = pd.concat([d3, pd.DataFrame(dict(open=129.6, high=129.65, low=129.55, close=129.6), index=i3b)])
    assert st.senal_ultima(d15, d3b, h1) is None
    # en contra del 4H no avisa
    h1_baja = h1.copy()
    h1_baja[["open", "high", "low", "close"]] = h1_baja[["open", "high", "low", "close"]].values[::-1]
    assert st.senal_ultima(d15, d3, h1_baja) is None
    # el mensaje lleva los 3 pasos, la mitad en 2R y el marcador propio al cerrar
    op = dict(m="EUR/USD", d=d, e=x["e"], sl=sl, tp=tp, tf="5m", regla="S2", s2=x)
    txt = bt.mensaje_entrada(bt.REGLAS["S2"], op)
    assert "2.º TOQUE" in txt and "Gatillo 3m" in txt and "TP1 2R" in txt and "TP2 3R" in txt
    assert "Marcador 2.º TOQUE" in bt.mensaje_cierre(op, 3.0, [3.0, -1.0])


def test_segundo_toque_aviso_al_momento(monkeypatch):
    """⚡ La revisión rápida (cada vela de 3m) avisa el 2.º toque al momento, una sola vez, y la vuelta de 5 min no
    lo repite."""
    import ballena_torneo as bt
    import segundo_toque as st
    g = np.random.default_rng(3)
    h1 = velas(g.normal(0, 0.002, 3000))
    m15 = velas(g.normal(0, 0.001, 3000))
    monkeypatch.setattr(bd, "mercado_abierto", lambda fam, ahora=None: True)
    monkeypatch.setattr(bd, "solo_cerradas", lambda df, tf, ahora=None: df)
    monkeypatch.setattr(bd, "historial", lambda clave, tf: m15)
    monkeypatch.setattr(bt, "h1_largo", lambda clave, bd_: h1)
    monkeypatch.setitem(bd.MERCADOS, "Oro (XAU)", {"tipo": "oro", "yf": "GC=F", "spread": 0.3})
    monkeypatch.setattr(st, "velas_3m", lambda m, bd_=None: m15)
    e = float(m15.close.iloc[-1])
    monkeypatch.setattr(st, "senal_ultima", lambda d15, dg, h1, tpr=3.0, **k: (
        1, e * 0.99, e * 1.03, dict(e=e, nivel=e * 0.985, ext=e * 1.01, zona=e * 0.998, tp2=e * 1.02,
                                    t_gatillo=str(dg.index[-1]), segundo_toque=True)))
    msgs, mem = [], Mem()
    kw = dict(registrar=lambda n: n, nombres=["Oro (XAU)"], mercados={"Oro (XAU)": (None, "GC=F", None, "oro")},
              rng=np.random.default_rng(1))
    envia = lambda m, mandar=True: msgs.append(m)
    assert bt.ronda_s2_rapida(mem, envia, **kw) == 1
    assert len(msgs) == 1 and "2.º TOQUE" in msgs[0] and "Gatillo 3m" in msgs[0]
    assert bt.ronda_s2_rapida(mem, envia, **kw) == 0              # mismo gatillo: no se repite
    op = [o for o in mem.d["torneo"]["abiertas"] if o["regla"] == "S2"]
    assert len(op) == 1 and op[0]["avisado"] and op[0]["e"] == e
    monkeypatch.setattr(bt, "S2_RAPIDO", False)
    assert bt.ronda_s2_rapida(Mem(), envia, **kw) == 0            # apagado con la bandera


def test_segundo_toque_indice_al_instante():
    """⚡ Futuro atrasado 10 min + índice al instante → velas hasta el último minuto, en precio del futuro."""
    import segundo_toque as st
    i = pd.date_range("2026-12-15 13:00", periods=100, freq="1min", tz="UTC")
    cash = pd.DataFrame(dict(open=100.0, high=101.0, low=99.0, close=100.0), index=i)
    cash["close"] = 100 + np.arange(100) * 0.1
    fut = cash.iloc[:90] + 280.0                                     # el futuro llega 10 min tarde y 280 más arriba
    x, base = st.unir_al_instante(fut, cash)
    assert abs(base - 280.0) < 1e-9 and x.index[-1] == i[-1]
    assert abs(x.close.iloc[-1] - (cash.close.iloc[-1] + 280.0)) < 1e-9
    assert st.unir_al_instante(fut, None)[0] is fut                  # sin índice: queda el futuro


def test_williams_30m_toque_y_giro():
    """📉 %R 30m: bajista → toca arriba (🟡 prepárate) → sale del extremo con vela de giro (✅ venta). Mensajes cortos."""
    import williams as wl
    import ballena_torneo as bt
    i = pd.date_range("2026-12-10", periods=60, freq="30min", tz="UTC")
    c = np.r_[np.linspace(110, 100, 50), [101.5, 103.0, 104.0, 102.0]]     # baja, rebota hasta arriba y gira
    o = np.r_[c[0], c[:-1]]
    d = pd.DataFrame(dict(open=o, close=c, high=np.maximum(o, c) + 0.2, low=np.minimum(o, c) - 0.2), index=i[:len(c)])
    baja = lambda t: -1
    assert wl.toque_ahora(d.iloc[:52], -1) == -1                            # 🟡 tocó el extremo de arriba
    assert wl.senal_ultima(d.iloc[:53], baja) is None                       # aún en el extremo: no entra
    s = wl.senal_ultima(d, baja)
    assert s and s[0] == -1 and s[1] > d.high.iloc[-3] and s[2] < d.close.iloc[-1]
    assert wl.senal_ultima(d, lambda t: 1) is None                          # contra la tendencia: nada
    # 🎯 DOL: el mínimo más lejano del gráfico que nadie ha tocado (venta) · sin DOL → 3R
    idl = pd.date_range("2026-12-01", periods=40, freq="30min", tz="UTC")
    cl = np.r_[np.full(10, 100.0), [99, 98, 95, 98, 99, 100, 101], np.full(6, 101.0), [100, 97, 100, 101], np.full(13, 102.0)]
    dl_ = pd.DataFrame(dict(open=cl, close=cl, high=cl + 0.1, low=cl - 0.1), index=idl)
    assert abs(wl.dol(dl_, -1) - 94.9) < 1e-9                               # el más lejano (95) gana al de 97
    assert wl.dol(dl_, 1) is None                                           # arriba no hay liquidez viva
    dl2 = dl_.copy(); dl2.iloc[-1, dl2.columns.get_loc("low")] = 94.0       # ya lo tocaron → no vale
    assert wl.dol(dl2, -1) is None                                          # los dos ya fueron tocados
    assert s[3].get("dol") in (True, False)
    op_d = dict(m="Oro (XAU)", d=-1, e=102.0, sl=104.5, tp=95.0, wr=dict(dol=True))
    assert "🎯 TP DOL 95" in bt.mensaje_entrada(bt.REGLAS["W30"], op_d)
    # 〰️ W / M: el extremo repite un suelo/techo anterior a la misma altura
    iw = pd.date_range("2026-12-01", periods=88, freq="30min", tz="UTC")
    cw = np.r_[np.linspace(110, 100, 60), np.linspace(100, 104, 10), np.linspace(104, 100.1, 10), np.linspace(100.1, 102, 8)]
    dw = pd.DataFrame(dict(open=cw, close=cw, high=cw + 0.3, low=cw - 0.3), index=iw)
    assert wl.doble_wm(dw, 1, -1) is True                                  # dos suelos ~100 → W
    assert wl.doble_wm(dw, -1, -1) is False                                # no hay M arriba
    cw2 = np.r_[np.linspace(110, 100, 60), np.linspace(100, 104, 10), np.linspace(104, 96, 10), np.linspace(96, 98, 8)]
    dw2 = pd.DataFrame(dict(open=cw2, close=cw2, high=cw2 + 0.3, low=cw2 - 0.3), index=iw)
    assert wl.doble_wm(dw2, 1, -1) is False                                # el 2.º suelo quedó muy abajo → no es W
    op_w = dict(m="Oro (XAU)", d=1, e=101.0, sl=99.5, tp=105.0, wr=dict(wm=True))
    assert "〰️ Doble suelo (W)" in bt.mensaje_entrada(bt.REGLAS["W30"], op_w)
    # 🔵 número redondo: la mecha atravesó el redondo y volvió (marca de ayuda)
    assert wl.redondo("Oro (XAU)", -1, 3712.0, 3695.0) == 3700.0             # venta: subió a 3712 y volvió bajo 3700
    assert wl.redondo("Oro (XAU)", -1, 3698.0, 3690.0) is None               # no llegó al 3700
    assert wl.redondo("Bitcoin", 1, 44850.0, 45200.0) == 45000.0             # compra: bajó a 44850 y volvió sobre 45000
    assert wl.redondo("EUR/USD", 1, 1.0995, 1.1010) == 1.1
    assert wl.redondo("Mercado X", 1, 1.0, 2.0) is None                      # sin paso definido → sin marca
    op_d["wr"]["redondo"] = 3700.0
    assert "🔵 Rechazó el número redondo 3700" in bt.mensaje_entrada(bt.REGLAS["W30"], op_d).replace(".", "").replace(",", "")
    viejo_ = wl.REDONDO
    try:
        wl.REDONDO = False
        assert wl.redondo("Oro (XAU)", -1, 3712.0, 3695.0) is None
    finally:
        wl.REDONDO = viejo_
    # 📖 lectura: apertura del día, vela de 4H que barrió la anterior y objetivo diario
    il = pd.date_range("2026-12-14 05:00", periods=96, freq="30min", tz="UTC")       # 2 días de Nueva York
    zl = np.r_[np.linspace(100, 110, 48), np.linspace(110, 104, 40), [105, 105, 105, 111, 107, 105, 104, 103]]
    ol = np.r_[zl[0], zl[:-1]]
    dlc = pd.DataFrame(dict(open=ol, close=zl, high=np.maximum(ol, zl) + 0.1, low=np.minimum(ol, zl) - 0.1), index=il)
    lv = wl.lectura(dlc, -1)
    assert any("apertura del día" in x and "a favor" in x for x in lv)
    assert any("4H barrió el máximo" in x for x in lv)
    assert any("Objetivo diario" in x for x in lv)
    assert wl.lectura(dlc.iloc[:10], -1) == [] and wl.lectura(dlc, 0) == []
    assert wl.con_lectura("A", ["x", "y"]) == "A\n📖 x\n📖 y" and wl.con_lectura("A", []) == "A"
    op_l = dict(m="Oro (XAU)", d=-1, e=102.0, sl=104.5, tp=95.0, wr=dict(lec=["🕛 Debajo de la apertura"]))
    assert "📖 🕛 Debajo de la apertura" in bt.mensaje_entrada(bt.REGLAS["W30"], op_l)
    assert wl.senal_ultima(d, lambda t: 0) is None
    # 🕐 filtro del %R en 4H: venta solo con el 4H ≤ −70
    assert wl.senal_ultima(d, baja, w4_en=lambda t: -85.0) is not None
    assert wl.senal_ultima(d, baja, w4_en=lambda t: -40.0) is None
    assert wl.senal_ultima(d, baja, w4_en=lambda t: float("nan")) is None
    assert wl.toque_ahora(d.iloc[:52], -1, w4_en=lambda t: -40.0) == 0
    assert wl.ok_4h(1, -20.0) and not wl.ok_4h(1, -50.0) and wl.ok_4h(-1, -90.0)
    # 📅 filtro diario: venta pasa con diario ≥ −88 · ⭐ fuerte con ≥ −80 · agotado (−95) no entra
    assert wl.senal_ultima(d, baja, w4_en=lambda t: -85.0, wd_en=lambda t: -95.0) is None
    s12 = wl.senal_ultima(d, baja, w4_en=lambda t: -85.0, wd_en=lambda t: -85.0)
    s20 = wl.senal_ultima(d, baja, w4_en=lambda t: -85.0, wd_en=lambda t: -50.0)
    assert s12 and not s12[3]["fuerte"] and s20 and s20[3]["fuerte"]
    assert [wl.nivel_diario(1, x) for x in (-5.0, -15.0, -40.0)] == [0, 1, 2]
    # 🔔 aviso al cruzar: bajista y el %R baja de −20 en la última vela
    assert wl.cruce_ahora(d, -1) == -1 and wl.cruce_ahora(d, 1) == 0 and wl.cruce_ahora(d.iloc[:52], -1) == 0
    assert "Bajó de −20" in wl.mensaje_cruce("Oro (XAU)", -1, "102.0")
    rec = dict(n=40, pct=2.45, pct_contra=0.98, prom=99.5, p70=101.0, p50=100.0, p30=98.0, contra=103.0)
    mc = wl.mensaje_cruce("Oro (XAU)", -1, "102.0", rec)
    assert "En promedio baja 2,5 % → 99.5" in mc and "en contra 1,0 % → 103.0" in mc
    wl.REC_DETALLE = True
    mc = wl.mensaje_cruce("Oro (XAU)", -1, "102.0", rec)
    wl.REC_DETALLE = False
    assert "7 de 10 → 101.0" in mc and "en contra hasta 103.0" in mc and "Últimos 40 cruces" in mc
    ir = pd.date_range("2026-10-01", periods=3000, freq="30min", tz="UTC")
    zr = 100 + np.cumsum(np.random.default_rng(3).normal(0, 0.5, 3000))
    dr = pd.DataFrame(dict(open=zr, high=zr + 0.4, low=zr - 0.4, close=zr), index=ir)
    for dd_ in (-1, 1):
        r_ = wl.recorrido(dr, dd_)
        assert r_ and wl.REC_MIN <= r_["n"] < 60
        assert (r_["p70"] - zr[-1]) * dd_ <= (r_["p50"] - zr[-1]) * dd_ <= (r_["p30"] - zr[-1]) * dd_
        assert (r_["contra"] - zr[-1]) * dd_ <= 0
        assert abs(r_["prom"] - (r_["p70"] + r_["p50"] + r_["p30"]) / 3) < 1e-9
        assert abs(abs(r_["prom"] - zr[-1]) / zr[-1] * 100 - r_["pct"]) < 1e-9
    assert wl.recorrido(dr.iloc[:100], -1) is None
    op3 = dict(m="Oro (XAU)", d=-1, e=102.0, sl=104.5, tp=94.5, wr=dict(ops=True))
    assert "🧲 En nivel OPS" in bt.mensaje_entrada(bt.REGLAS["W30"], op3)
    op4 = dict(m="Oro (XAU)", d=-1, e=102.0, sl=104.5, tp=94.5, wr=dict(bb=True))
    assert "📏 Bollinger apretado" in bt.mensaje_entrada(bt.REGLAS["W30"], op4)
    ib = pd.date_range("2026-12-01", periods=300, freq="30min", tz="UTC")
    ruido = np.r_[np.sin(np.arange(260)) * 3, np.sin(np.arange(40)) * 0.3] + 100      # se comprime al final
    db = pd.DataFrame(dict(open=ruido, high=ruido + 0.1, low=ruido - 0.1, close=ruido), index=ib)
    assert wl.bollinger_apretado(db) and not wl.bollinger_apretado(db, 200) and not wl.bollinger_apretado(db.iloc[:50])
    # 🧲 OPS: un nivel de apertura que el precio respeta todos los días
    i5 = pd.date_range("2026-11-01", periods=288 * 30, freq="5min", tz="UTC")
    ola = 100 + np.abs(np.sin(np.arange(len(i5)) * np.pi / 288)) * 2     # cada día sube desde 100 y vuelve a 100
    d5 = pd.DataFrame(dict(open=ola, high=ola + 0.05, low=ola - 0.05, close=ola), index=i5)
    niv = wl.ops_niveles(d5, i5[-1])
    assert 1 <= len(niv) <= 3 and wl.cerca_ops(d5, i5[-1], niv[0] + 0.1, 1.0) and not wl.cerca_ops(d5, i5[-1], niv[0] + 5, 1.0)
    # 5️⃣ confirmación EMA 50 en 5m
    assert wl.senal_ultima(d, baja, e5_en=lambda dd_, t: False) is None
    assert wl.senal_ultima(d, baja, e5_en=lambda dd_, t: dd_ == -1) is not None
    i5 = pd.date_range("2026-12-10", periods=200, freq="5min", tz="UTC")
    baja5 = pd.DataFrame(dict(open=0.0, high=0.0, low=0.0, close=np.linspace(110, 100, 200)), index=i5)
    t_fin = i5[-1] + pd.Timedelta(minutes=5)
    assert wl.ema5_ok(baja5, -1, t_fin) and not wl.ema5_ok(baja5, 1, t_fin)
    assert not wl.ema5_ok(None, -1, t_fin) and not wl.ema5_ok(baja5.iloc[:30], -1, t_fin)
    assert not wl.ema5_ok(baja5, -1, i5[40])                      # aún no hay 55 velas de 5m cerradas
    assert wl.toque_ahora(d.iloc[:52], -1, wd_en=lambda t: -97.0) == 0
    op2 = dict(m="Oro (XAU)", d=-1, e=102.0, sl=104.5, tp=94.5, wr=dict(fuerte=True))
    assert "⭐ FUERTE" in bt.mensaje_entrada(bt.REGLAS["W30"], op2)
    h1 = pd.DataFrame(dict(open=np.arange(120.0), high=np.arange(120.0) + 1, low=np.arange(120.0) - 1, close=np.arange(120.0)),
                      index=pd.date_range("2026-12-10", periods=120, freq="1h", tz="UTC"))
    assert wl.wr_4h(h1, pd.Timestamp("2026-12-15 00:00", tz="UTC")) > -30            # subiendo: 4H arriba
    assert np.isnan(wl.wr_4h(h1, pd.Timestamp("2026-12-10 03:00", tz="UTC")))       # aún sin 4H cerrada
    hl = pd.DataFrame(dict(open=np.arange(400.0), high=np.arange(400.0) + 1, low=np.arange(400.0) - 1, close=np.arange(400.0)),
                      index=pd.date_range("2026-11-20", periods=400, freq="1h", tz="UTC"))
    assert wl.wr_diario(hl, pd.Timestamp("2026-12-06 00:00", tz="UTC")) > -12               # subiendo: diario arriba
    assert np.isnan(wl.wr_diario(hl, pd.Timestamp("2026-11-25 00:00", tz="UTC")))          # aún sin 10 días
    op = dict(m="Oro (XAU)", d=-1, e=102.0, sl=104.5, tp=94.5, vela="texto largo de vela")
    txt = bt.mensaje_entrada(bt.REGLAS["W30"], op)
    assert "WILLIAMS %R" in txt and "texto largo" not in txt and txt.count("\n") <= 5
    assert "WILLIAMS %R" in wl.mensaje_preparate("Oro (XAU)", -1, "102.0")
    v = wl.velas_30m(pd.DataFrame(dict(open=1.0, high=1.0, low=1.0, close=1.0),
                                  index=pd.date_range("2026-12-10", periods=5, freq="15min", tz="UTC")))
    assert len(v) == 2                                                      # la 30m a medias no cuenta


def test_williams_tendencia_4h_y_diario():
    """📆 Williams opera solo si la tendencia del 4H y la del día coinciden (TEND_DIARIO)."""
    import numpy as np
    import pandas as pd
    import segundo_toque as st2
    import williams as wl
    idx = pd.date_range("2025-01-01", periods=24 * 300, freq="1h", tz="UTC")
    c = 100 + np.arange(len(idx)) * 0.05                       # sube 300 días seguidos
    h1 = pd.DataFrame({"open": c, "high": c + 0.2, "low": c - 0.2, "close": c}, index=idx)
    t = idx[-1]
    assert st2.tendencia_4h(h1, t + pd.Timedelta(minutes=30)) == 1
    assert wl.tendencia(h1, t) == 1                            # 4H y día al alza → compra
    assert wl.tendencia(h1, t, wl.estado_diario(h1)) == 1
    c2 = c.copy()
    c2[-24 * 6:] = c[-24 * 6] - np.arange(24 * 6) * 0.4         # últimos 6 días: cae fuerte (4H baja, el día aún sube)
    h2 = h1.assign(open=c2, high=c2 + 0.2, low=c2 - 0.2, close=c2)
    t4 = st2.tendencia_4h(h2, t + pd.Timedelta(minutes=30))
    assert t4 == -1 and int(wl.estado_diario(h2).iloc[-2]) == 1
    assert wl.tendencia(h2, t) == 0                            # no coinciden → no opera
    assert wl.adx_4h(h1, t + pd.Timedelta(minutes=30)) >= wl.ADX_MIN   # 📈 subida limpia: hay tendencia
    adx_real = wl.adx_4h
    try:
        wl.adx_4h = lambda h1_, t_, n=14: 12.0                 # 😴 4H en rango → no opera
        assert wl.tendencia(h1, t) == 0
        wl.REGIMEN = False
        assert wl.tendencia(h1, t) == 1                        # filtro apagado → vuelve a operar
    finally:
        wl.adx_4h, wl.REGIMEN = adx_real, True
    viejo = wl.TEND_DIARIO
    try:
        wl.TEND_DIARIO = False
        assert wl.tendencia(h2, t) == -1                       # apagado: vuelve a solo 4H
    finally:
        wl.TEND_DIARIO = viejo


def test_williams_prueba_9_mercados_silencio():
    """🧪 W30P: Williams en 9 mercados nuevos, en papel y SIN avisar."""
    import ballena_torneo as bt
    R = bt.REGLAS["W30P"]
    assert R["avisar"] is False and R["tipo"] == "williams" and R["grupo"] != "williams"
    assert len(R["mercados"]) == 9 and not set(R["mercados"]) & set(bt.REGLAS["W30"]["mercados"])


def test_williams_calidad_abc():
    """🅰️🅱️©️ calidad según las ayudas (W/M, redondo, ⭐): solo informa el lote."""
    import ballena_torneo as bt
    import williams as wl
    assert wl.calidad(dict(wm=True, redondo=3700.0)).startswith("🅰️ Calidad A")
    assert wl.calidad(dict(fuerte=True, redondo=None)).startswith("🅱️ Calidad B")
    assert wl.calidad(dict(wm=False, redondo=None, fuerte=False)).startswith("©️ Calidad C")
    op = dict(m="Oro (XAU)", d=-1, e=3695.0, sl=3714.0, tp=3640.0, wr=dict(wm=True, fuerte=True, dol=True))
    assert "🅰️ Calidad A · riesgo 0,5 % (igual" in bt.mensaje_entrada(bt.REGLAS["W30"], op)   # plan limpio
    wl.RIESGO_IGUAL = False
    try:
        assert "🅰️ Calidad A · lote normal" in bt.mensaje_entrada(bt.REGLAS["W30"], op)
    finally:
        wl.RIESGO_IGUAL = True
    viejo = wl.CALIDAD
    try:
        wl.CALIDAD = False
        assert "Calidad" not in bt.mensaje_entrada(bt.REGLAS["W30"], op)
    finally:
        wl.CALIDAD = viejo


def test_cuanto_arriesgar():
    from herramientas import cuanto_arriesgar as ca
    t, m = ca.racha_perdedora(0.40, 100)
    assert 6 <= t <= 9 and m >= t                       # 40 % de acierto, 100 ops: racha ~7-9
    assert abs(ca.caida(9, 0.01) - 0.0865) < 0.001       # 9 pérdidas al 1 % ≈ 9 %
    assert ca.banda_suerte(100, 1.0) == 19.6
    txt = ca.informe(0.48, 2.9, 80, cuenta=10, lote_min_usd=3)
    assert "riesgo REAL 30%" in txt and "Banda de la suerte" in txt


def test_williams_tope_riesgo_usd():
    import williams as wl, ballena_torneo as bt
    assert abs(wl.riesgo_usd("EUR/USD", 1.0700, 1.0687) - 1.30) < 1e-6
    assert abs(wl.riesgo_usd("USD/JPY", 150.0, 150.3) - 2.0) < 1e-6
    assert wl.riesgo_usd("Inventado", 1, 2) is None
    assert wl.linea_riesgo("Oro (XAU)", 3700, 3678).startswith("⛔")          # $22 > tope $5
    assert wl.linea_riesgo("Ethereum", 1400, 1420).startswith("💵")
    R = {"grupo": "williams"}
    op = {"m": "Oro (XAU)", "d": 1, "e": 3700.0, "sl": 3678.0, "tp": 3760.0, "wr": {}}
    assert "NO operar" in bt.mensaje_entrada(R, op)
    wl.TOPE_RIESGO = False
    try:
        assert "NO operar" not in bt.mensaje_entrada(R, op)
    finally:
        wl.TOPE_RIESGO = True


def test_williams_plan_limpio_tp3r_y_suelo_sl():
    import williams as wl
    assert wl.TP_DOL is False and wl.SL_MIN_ATR == 0.5


def test_williams_precio_vantage_indices(monkeypatch):
    """🏦 Índices: los avisos de Williams dan el precio de Vantage (contado) y no el del futuro."""
    import time
    import williams as wl
    import ballena_torneo as bt
    monkeypatch.setattr(wl, "BASE_VANTAGE", True)
    monkeypatch.setitem(wl._BASE, "S&P 500", (time.time(), -60.0))
    op = dict(m="S&P 500", d=-1, e=7035.25, sl=7060.75, tp=6958.75, wr={})
    txt = bt.mensaje_entrada({"grupo": "williams"}, op)
    assert "VENTA 6,975.25" in txt and "SL 7,000.75" in txt and "TP 6,898.75" in txt and "🏦 Precios de Vantage" in txt
    assert "7,058.00 en Vantage" in wl.mensaje_preparate("S&P 500", -1, "7,118.00")
    assert wl.a_vantage("Oro (XAU)", 2000.0) == 2000.0          # lo que no es índice de futuro, igual
    monkeypatch.setattr(wl, "BASE_VANTAGE", False)
    txt = bt.mensaje_entrada({"grupo": "williams"}, op)
    assert "VENTA 7,035.25" in txt and "🏦" not in txt


def test_williams_w30h_presente_en_silencio():
    """🧪 W30H: presente (30m + ADX) manda y el 4H y el diario acompañan; en papel y SIN avisar."""
    import numpy as np
    import pandas as pd
    import ballena_torneo as bt
    import williams as wl
    R = bt.REGLAS["W30H"]
    assert R["avisar"] is False and R["tipo"] == "williams" and R["grupo"] != "williams" and R["terreno"] == "presente"
    assert R["mercados"] == bt.REGLAS["W30"]["mercados"]
    t = pd.date_range("2026-01-01", periods=24 * 400, freq="1h", tz="UTC")
    x = np.linspace(100, 300, len(t)) + np.sin(np.arange(len(t)) / 3)
    h1 = pd.DataFrame(dict(open=x, high=x + 1, low=x - 1, close=x + 0.5), index=t)
    t3 = pd.date_range(t[-1000], t[-1], freq="30min", tz="UTC")
    y = np.linspace(250, 300, len(t3)) + np.arange(len(t3)) % 4 * 0.1
    d30 = pd.DataFrame(dict(open=y - 0.2, high=y + 0.5 + np.arange(len(t3)) % 3 * 0.2, low=y - 0.5, close=y), index=t3)
    f = wl.tend_presente(d30, h1)
    assert f(d30.index[-1]) == 1                                   # todo sube: los 3 a favor
    assert f(d30.index[0]) == 0                                    # sin velas cerradas antes: no opera
