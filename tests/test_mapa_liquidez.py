"""Tests sin red, con datos sinteticos: EQH/EQL, redondos, zonas, temporalidades (--tf),
JSON, modelos de liquidaciones y paridad de la logica JS de docs/mapa.html con Python."""
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

import mapa_liquidez as m

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(RAIZ, "docs", "mapa.html")


def serie(highs, lows):
    idx = pd.date_range("2026-12-01", periods=len(highs), freq="h", tz="UTC")
    h, l = np.array(highs, float), np.array(lows, float)
    return pd.DataFrame({"o": (h + l) / 2, "h": h, "l": l, "c": (h + l) / 2}, index=idx)


def test_eq():
    # dos maximos 110,00 y 110,05 (ATR 1 -> tolerancia 0,1): EQH ; un tercero 112 no entra
    H = [100, 101, 110.00, 101, 100, 101, 110.05, 101, 100, 101, 112, 101, 100]
    L = [99, 95, 99, 98, 95.03, 98, 99, 98, 95, 98, 99, 98, 97]
    eq = m.detectar_eq(serie(H, L), atr=1.0, nombre="1H", lookback=100)
    eqh = [e for e in eq if e["tipo"] == "EQH1H"]
    eql = [e for e in eq if e["tipo"] == "EQL1H"]
    assert len(eqh) == 1 and abs(eqh[0]["precio"] - 110.05) < 1e-9, eqh
    assert len(eql) == 1 and abs(eql[0]["precio"] - 95.0) < 1e-9, eql   # 95 / 95,03 / 95
    # con ATR 0,2 (tol 0,02) 110,00 y 110,05 ya NO son iguales
    eq2 = m.detectar_eq(serie(H, L), atr=0.2, nombre="1H", lookback=100)
    assert not [e for e in eq2 if e["tipo"] == "EQH1H"]


def test_iguales():
    g = m.iguales([1.0, 1.05, 2.0, 3.0, 3.08, 3.09], [0, 1, 2, 3, 4, 5], tol=0.1)
    assert [len(p) for _, p in g] == [2, 3]


def test_redondos():
    assert m.redondos(1.0712, 0.0010, 0.0050) == [1.0700]               # +-0,0030
    assert m.redondos(1.0712, 0.0020, 0.0050) == [1.0700, 1.0750]   # 1,0652..1,0772
    assert m.redondos(1.0712, 0.0025, 0.0050) == [1.0650, 1.0700, 1.0750]
    assert m.redondos(3668, 20, 25) == [3625, 3650, 3675, 3700, 3725]          # 3608..3728
    assert m.redondos(45500, 300, 1000) == [45000, 46000]
    assert m.redondos(7350, 10, 50) == [7350]                              # el propio nivel cuenta


def test_zonas_fuerza():
    nv = [{"tipo": "PDH", "precio": 1.0748}, {"tipo": "EQH1H", "precio": 1.0749},
          {"tipo": "EQH4H", "precio": 1.0750}, {"tipo": "redondo", "precio": 1.0750},
          {"tipo": "AsiaH", "precio": 1.0751}, {"tipo": "PDL", "precio": 1.0667}]
    z = m.zonas(nv, precio=1.0712, atr=0.0050)
    assert len(z) == 2
    assert z[1]["fuerza"] == 3                 # PD+EQ+RED+SES = 4 -> tope 3
    assert z[0]["fuerza"] == 1 and z[0]["tipos"] == ["PDL"]
    assert m.fmt(1.0712, 4) == "1,0712" and m.fmt(45467, 0) == "45.467"


def test_liquidaciones():
    # OI sube 100 en t1 con precio 100 y ratio 3 (75 largos / 25 cortos); luego el precio baja a 98,5
    F = 300_000
    t = [i * F for i in range(10)]
    kl = [[ti, 100, 100.2, 99.8, 100] for ti in t[:5]] + [[ti, 99, 99.2, 98.5, 99] for ti in t[5:]]
    oi = [{"timestamp": ti, "sumOpenInterest": 1000 + (100 if i >= 1 else 0)} for i, ti in enumerate(t)]
    ls = [{"timestamp": ti, "longShortRatio": 3.0} for ti in t]
    p, cubos = m.mapa_liquidaciones(oi, ls, kl)
    niveles = sorted(round(c, 1) for c, v in cubos)
    # largos 100x (99,0) cruzado por el minimo 98,5 -> borrado; quedan 98,0 (50x), 96,0, 90,0
    assert not any(abs(c - 99.0) < 0.1 for c in niveles), niveles
    assert any(abs(c - 98.0) < 0.1 for c in niveles)
    vol = {round(c, 0): v for c, v in cubos}
    assert abs(vol[98.0] - 75 / 4) < 1e-6 and abs(vol[101.0] - 25 / 4) < 1e-6
    assert len(cubos) == 7


# ----------------------------------------------------------------- temporalidades
def paseo(n, freq, inicio="2026-09-01", semilla=1, precio=100.0, vol=0.002):
    """Paseo aleatorio OHLC reproducible (precios a 2 decimales para que haya extremos iguales)."""
    rng = np.random.default_rng(semilla)
    c = precio * np.exp(np.cumsum(rng.normal(0, vol, n)))
    o = np.r_[precio, c[:-1]]
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, vol / 2, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, vol / 2, n)))
    idx = pd.date_range(inicio, periods=n, freq=freq, tz="UTC")
    return pd.DataFrame({"o": o.round(2), "h": h.round(2), "l": l.round(2), "c": c.round(2)}, index=idx)


# (tf, frecuencia base, velas) parecido a lo que baja el script de Yahoo
CASOS_TF = [("1m", "1min", 3 * 1440), ("5m", "5min", 12 * 288), ("15m", "15min", 30 * 96),
            ("1h", "1h", 60 * 24), ("4h", "1h", 60 * 24), ("1d", "1h", 200 * 24)]


def ahora_de(df):
    return (df.index[-1] + pd.Timedelta(minutes=1)).to_pydatetime()


@pytest.mark.parametrize("tf,freq,n", CASOS_TF)
def test_analizar_todas_tf(tf, freq, n):
    df = paseo(n, freq, semilla=7)
    r = m.analizar(df, tf, "utc", ahora_de(df), paso=1.0)
    assert r["atr"] > 0 and r["atr_tf"] == m.TF_CFG[tf]["atr"]
    assert r["arriba"] or r["abajo"]
    for z in r["arriba"]:
        assert z["precio"] > r["precio"] and 0 < z["d_atr"] <= m.VENTANA_ATR + 1e-9 and 1 <= z["fuerza"] <= 3
    for z in r["abajo"]:
        assert z["precio"] < r["precio"] and -m.VENTANA_ATR - 1e-9 <= z["d_atr"] < 0
    assert [z["d_atr"] for z in r["arriba"]] == sorted(z["d_atr"] for z in r["arriba"])
    tipos = {t for z in r["arriba"] + r["abajo"] for t in z["tipos"]}
    permitidos = {"redondo", "EQH", "EQL"} | {e + m.TF_CFG[tf]["eq"][1][0] for e in ("EQH", "EQL")}
    niv = m.TF_CFG[tf]["niv"]
    for cod in ("PD", "PW", "PM"):
        if cod in niv:
            permitidos |= {cod + "H", cod + "L"}
    if "SES" in niv:
        permitidos |= {"AsiaH", "AsiaL", "LonH", "LonL"}
    assert tipos <= permitidos, tipos - permitidos
    # vela del grafico: 4h remuestrea, 1d agrega dias
    paso_grafico = {"4h": pd.Timedelta(hours=4), "1d": pd.Timedelta(days=1)}.get(tf)
    if paso_grafico is not None:
        assert (r["velas"].index[1:] - r["velas"].index[:-1]).min() >= paso_grafico


def test_niveles_superiores_tf():
    """PDH/PDL en 1h, PWH en 15m, PMH en 4h y 1d, nunca PDH en 1d."""
    # 3 dias de 1h: ayer con maximo 120 y minimo 80; hoy dentro del rango
    idx = pd.date_range("2026-12-14", periods=60, freq="h", tz="UTC")   # lunes 00:00 -> miercoles 11:00
    h = np.full(60, 101.0); l = np.full(60, 99.0)
    h[30], l[34] = 120.0, 80.0          # martes
    df = pd.DataFrame({"o": 100.0, "h": h, "l": l, "c": 100.0}, index=idx)
    ahora = datetime(2026, 12, 16, 11, 30, tzinfo=timezone.utc)
    r = m.analizar(df, "1h", "utc", ahora, paso=1000)
    todos = [t for z in r["arriba"] + r["abajo"] for t in z["tipos"]]
    assert "PDH" in todos and "PDL" in todos
    r1d = m.analizar(paseo(200 * 24, "1h", semilla=3), "1d", "utc", ahora_de(paseo(200 * 24, "1h", semilla=3)), 1.0)
    assert not any(t.startswith("PD") for z in r1d["arriba"] + r1d["abajo"] for t in z["tipos"])


def test_semanal_y_categorias():
    df = paseo(21 * 24, "1h", inicio="2026-11-30", semilla=2)       # 30-nov es lunes: 3 semanas justas
    dia = m.agregar(df, m.clave_dia(df.index, "utc"))
    w = m.semanal(dia)
    assert len(w) == 3 and w.h.iloc[0] == dia.h.iloc[:7].max() and w.l.iloc[2] == dia.l.iloc[14:].min()
    assert m.categoria("EQH5m") == "EQ" and m.categoria("PMH") == "PM" and m.categoria("LonL") == "SES"
    assert m.etiqueta("EQH15m", "15m") == "EQH" and m.etiqueta("EQH1H", "15m") == "EQH1H"
    assert m.etiqueta("EQH1H") == "EQH" and m.etiqueta("EQL4H") == "EQL4H"   # como el mapa clasico


def test_parse_args():
    assert m.parse_args([]).tfs == ["1h"] and m.parse_args([]).tf is None
    assert m.parse_args(["--tf", "all"]).tfs == m.TF_VALIDAS
    assert m.parse_args(["--tf", "5m,1d", "--json", "x.json"]).tfs == ["5m", "1d"]
    with pytest.raises(SystemExit):
        m.parse_args(["--tf", "2h"])


def test_resultado_json_serializable():
    df = paseo(15 * 288, "5min", semilla=5)
    r = m.analizar(df, "5m", "utc", ahora_de(df), paso=1.0)
    j = m.resultado_json(r, 2)
    json.dumps(j, allow_nan=False)
    assert len(j["velas"]) == min(m.VELAS_JSON, len(df)) and len(j["velas"][0]) == 5
    assert {z["lado"] for z in j["zonas"]} <= {"arriba", "abajo"}
    assert sum(z["destacada"] for z in j["zonas"]) >= 1
    liq = m.liq_json({"fuente": "x", "modelo": "volumen", "precio": 100.0, "oi": 10.0, "funding": 1e-5,
                      "cubos": [(95.0, 1.0), (105.0, 3.0), (150.0, 9.0)]}, 2)
    assert liq["cubos"] == [[95.0, 25.0], [105.0, 75.0]]          # 150 queda fuera de +-12 %


def test_liq_volumen():
    # dos velas de igual volumen (entrada 100 y 110) y luego el precio cae a 91 (OI 80 -> 40 por vela)
    velas = [(0, 100.5, 99.5, 100.0, 5.0), (1, 110.5, 109.5, 110.0, 5.0), (2, 110.0, 91.0, 92.0, 0.0)]
    p, cubos = m.mapa_liq_volumen(velas, oi=80.0, ratio=1.0)
    assert p == 92.0
    vol = {round(c, 1): v for c, v in cubos}
    # largos de 100: solo vive el 10x (90); 96/98/99 los cruzo el minimo 91
    # largos de 110: todos cruzados (99 > 91). Cortos de 100: cruzados por el maximo 110,5.
    # cortos de 110: 121 / 114,4 / 112,2 / 111,1 viven (despues el maximo fue 110)
    assert sorted(vol) == [90.0, 111.1, 112.2, 114.4, 121.0], sorted(vol)
    assert all(abs(v - 40 / 2 / 4) < 1e-9 for v in vol.values())      # mitad largos/cortos, 1/4 por apalancamiento
    p3, c3 = m.mapa_liq_volumen(velas, oi=80.0, ratio=3.0)               # 3 largos por cada corto
    assert abs(dict((round(c, 1), v) for c, v in c3)[90.0] - 40 * 0.75 / 4) < 1e-9
    assert m.mapa_liq_volumen([], 10.0)[1] == [] and m.mapa_liq_volumen(velas, 0.0)[1] == []


def test_capa_b_sin_red(monkeypatch):
    """Hyperliquid cae -> Kraken; ambos caen -> mensaje 'NO DISPONIBLE' sin romper."""
    def falla(*a, **k):
        raise OSError("sin red")
    monkeypatch.setattr(m, "post_json", falla)
    monkeypatch.setattr(m, "get_json", falla)
    m._HL_CACHE.clear()
    txt = m.capa_b("BTC", 500.0, 0)
    assert "NO DISPONIBLE" in txt and "Hyperliquid" in txt and "Kraken" in txt
    F = 300_000
    kr = {"mark": 100.0, "oi": 50.0, "funding": 1e-5,
          "oi_hist": [{"timestamp": i * F, "sumOpenInterest": 1000 + (100 if i >= 1 else 0)} for i in range(10)],
          "ls": [{"timestamp": 0, "longShortRatio": 3.0}],
          "kl": [[i * F, 100, 100.2, 99.8, 100] for i in range(5)] + [[i * F, 99, 99.2, 98.5, 99] for i in range(5, 10)]}
    monkeypatch.setattr(m, "kraken_datos", lambda s: kr)
    d = m.capa_b_datos("BTC")
    assert d["fuente"] == "Kraken Futures" and d["ratio"] == 3.0 and len(d["cubos"]) == 7
    assert "Kraken Futures" in m.capa_b("BTC", 1.0, 1, d)


# ----------------------------------------------------------------- paridad JS (docs/mapa.html) vs Python
NODO = r"""
const fs = require('fs'), vm = require('vm');
const html = fs.readFileSync(process.argv[2], 'utf8');
const js = html.match(/<script id="logica">([\s\S]*?)<\/script>/)[1];
vm.runInThisContext(js);
const casos = JSON.parse(fs.readFileSync(0, 'utf8'));
const out = casos.map(c => {
  if (c.liq) {
    const r = ML.mapaLiqVolumen(c.velas.map(v => ({t: v[0], h: v[1], l: v[2], c: v[3], v: v[4]})), c.oi, 1.0, c.precio);
    return {cubos: r[1]};
  }
  const v = c.velas.map(x => ({t: x[0], o: x[1], h: x[2], l: x[3], c: x[4]}));
  const r = ML.analizar(v, c.tf, c.ahora, c.paso);
  return {atr: r.atr, arriba: r.arriba, abajo: r.abajo, barridos: r.barridos, nvelas: r.velas.length,
          elegidas: ML.elegir(r.arriba).concat(ML.elegir(r.abajo)).map(z => z.precio)};
});
process.stdout.write(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None or not os.path.exists(HTML), reason="sin node o sin docs/mapa.html")
def test_js_igual_python(tmp_path):
    casos, esperado = [], []
    for k, (tf, freq, n) in enumerate(CASOS_TF):
        for semilla in (11 + k, 40 + k):
            df = paseo(n, freq, semilla=semilla)
            ahora = ahora_de(df)
            r = m.analizar(df, tf, "utc", ahora, paso=1.0)
            casos.append({"tf": tf, "paso": 1.0, "ahora": int(ahora.timestamp() * 1000),
                          "velas": [[int(t.value // 1_000_000), o, h, l, c]
                                    for t, o, h, l, c in zip(df.index, df.o, df.h, df.l, df.c)]})
            esperado.append(r)
    velas5 = [(i * 300_000, *row) for i, row in enumerate(
        zip(*(lambda d: (d.h, d.l, d.c, d.o * 0 + np.arange(len(d)) % 7 + 1))(paseo(288, "5min", semilla=9))))]
    p_liq, cub = m.mapa_liq_volumen(velas5, 1234.5, 1.0, precio=100.7)
    casos.append({"liq": True, "velas": [list(map(float, v)) for v in velas5], "oi": 1234.5, "precio": 100.7})
    script = tmp_path / "paridad.js"
    script.write_text(NODO)
    res = subprocess.run(["node", str(script), HTML], input=json.dumps(casos), capture_output=True,
                         text=True, timeout=120)
    assert res.returncode == 0, res.stderr
    js = json.loads(res.stdout)
    for c, r, j in zip(casos, esperado, js):
        assert abs(j["atr"] - r["atr"]) <= 1e-9 * r["atr"], (c["tf"], j["atr"], r["atr"])
        assert j["barridos"] == r["barridos"], c["tf"]
        assert j["nvelas"] == len(r["velas"]), c["tf"]
        for lado in ("arriba", "abajo"):
            assert len(j[lado]) == len(r[lado]), (c["tf"], lado)
            for zj, zp in zip(j[lado], r[lado]):
                assert abs(zj["precio"] - zp["precio"]) <= 1e-9 * abs(zp["precio"]), (c["tf"], zj, zp)
                assert zj["fuerza"] == zp["fuerza"] and zj["tipos"] == zp["tipos"], (c["tf"], zj, zp)
        sel = [z["precio"] for z in m.elegir(r["arriba"]) + m.elegir(r["abajo"])]
        assert np.allclose(j["elegidas"], sel, rtol=1e-12), c["tf"]
    cj = js[-1]["cubos"]
    assert len(cj) == len(cub)
    assert np.allclose([x[0] for x in cj], [x[0] for x in cub], rtol=1e-12)
    assert np.allclose([x[1] for x in cj], [x[1] for x in cub], rtol=1e-9)


if __name__ == "__main__":
    for f in [test_eq, test_iguales, test_redondos, test_zonas_fuerza, test_liquidaciones]:
        f()
        print("ok", f.__name__)
