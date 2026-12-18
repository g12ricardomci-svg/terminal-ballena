# -*- coding: utf-8 -*-
"""Diario de forex armado desde 1H con corte a las 22:00 UTC (FX_DIARIO_DE_1H). Sin red: datos sinteticos."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ballena_dorada as bd  # noqa: E402
import bot_pro as b  # noqa: E402

FUNCIONES = [bd.diario_fx_de_1h, b.diario_fx_de_1h]


def h1(inicio, fin, semilla=1):
    """Velas 1H de forex en UTC entre inicio y fin (incluidos), con el finde cerrado (vie 22 -> dom 22 UTC)."""
    idx = pd.date_range(inicio, fin, freq="1h", tz="UTC")
    wd, hr = idx.dayofweek, idx.hour
    abierto = ~((wd == 5) | ((wd == 4) & (hr >= 22)) | ((wd == 6) & (hr < 22)))
    idx = idx[abierto]
    rng = np.random.default_rng(semilla)
    c = 1.10 + np.cumsum(rng.normal(0, 0.0005, len(idx)))
    o = np.r_[1.10, c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) + 0.0002, "low": np.minimum(o, c) - 0.0002,
                         "close": c, "volume": 0.0}, index=idx)


@pytest.mark.parametrize("f", FUNCIONES)
def test_corte_22_utc(f):
    # mar 16-dic-2025 20:00 UTC a mié 17-dic 23:00 UTC
    df = h1("2025-12-16 20:00", "2025-12-17 23:00")
    d = f(df)
    t21 = pd.Timestamp("2025-12-16 21:00", tz="UTC")
    t22 = pd.Timestamp("2025-12-16 22:00", tz="UTC")
    D, D1 = pd.Timestamp("2025-12-16", tz="UTC"), pd.Timestamp("2025-12-17", tz="UTC")
    assert d.loc[D, "close"] == df.loc[t21, "close"]          # la de las 21 UTC cierra el día D
    assert d.loc[D1, "open"] == df.loc[t22, "open"]           # la de las 22 UTC abre el día D+1
    assert d.loc[D1, "close"] == df.loc[pd.Timestamp("2025-12-17 21:00", tz="UTC"), "close"]
    # la de las 22 y 23 UTC del 17 ya son del 18
    assert d.index[-1] == pd.Timestamp("2025-12-18", tz="UTC")


@pytest.mark.parametrize("f", FUNCIONES)
def test_ohlc_correcto(f):
    df = h1("2025-12-01 00:00", "2025-12-20 00:00", semilla=7)
    d = f(df)
    for dia, fila in d.iterrows():
        # día D = [D-1 22:00 UTC, D 22:00 UTC); el lunes empieza el domingo a las 22 UTC
        sel = df[(df.index >= dia - pd.Timedelta(hours=2)) & (df.index < dia + pd.Timedelta(hours=22))]
        assert fila["open"] == sel["open"].iloc[0]
        assert fila["high"] == sel["high"].max()
        assert fila["low"] == sel["low"].min()
        assert fila["close"] == sel["close"].iloc[-1]
        assert fila["volume"] == sel["volume"].sum()


@pytest.mark.parametrize("f", FUNCIONES)
def test_sin_sabados_ni_domingos(f):
    df = h1("2025-11-01 00:00", "2025-12-20 00:00")
    # vela suelta de sábado (Yahoo a veces deja alguna) y apertura de domingo a las 21 UTC (horario de verano)
    extra = pd.DataFrame({"open": [1.2, 1.3], "high": [1.21, 1.31], "low": [1.19, 1.29], "close": [1.2, 1.3],
                          "volume": [0.0, 0.0]},
                         index=pd.DatetimeIndex(["2025-12-06 12:00", "2025-12-07 21:00"], tz="UTC"))
    d = f(pd.concat([df, extra]).sort_index())
    assert not (d.index.dayofweek == 5).any()
    assert not (d.index.dayofweek == 6).any()
    lunes = pd.Timestamp("2025-12-08", tz="UTC")
    assert d.loc[lunes, "open"] == 1.3          # la hora del domingo se suma al lunes
    assert pd.Timestamp("2025-12-06", tz="UTC") not in d.index


@pytest.mark.parametrize("f", FUNCIONES)
def test_formato_igual_que_yahoo(f):
    d = f(h1("2025-12-01 00:00", "2025-12-10 00:00"))
    assert list(d.columns) == ["open", "high", "low", "close", "volume"]
    assert str(d.index.tz) == "UTC"
    assert (d.index == d.index.normalize()).all()
    assert all(d[c].dtype == np.float64 for c in d.columns)
    assert d.index.is_monotonic_increasing
    # mismo formato que _limpiar_yf con un diario de Yahoo
    yahoo = pd.DataFrame({"Open": [1.0], "High": [1.1], "Low": [0.9], "Close": [1.05], "Adj Close": [1.05],
                          "Volume": [0]}, index=pd.DatetimeIndex(["2025-12-01"], name="Date"))
    ref = bd._limpiar_yf(yahoo)
    assert list(ref.columns) == list(d.columns)
    assert ref.index.dtype == d.index.dtype


@pytest.mark.parametrize("f", FUNCIONES)
def test_vacio(f):
    assert f(None) is None
    assert f(h1("2025-12-01", "2025-12-02").iloc[:0]) is None


# ----------------------------------------------------------------- ballena_dorada.velas_yf
class YFFalso:
    def __init__(self, h1_df=None, d1_df=None, falla_1h=False):
        self.h1_df, self.d1_df, self.falla_1h, self.llamadas = h1_df, d1_df, falla_1h, []

    def download(self, ticker, interval=None, period=None, start=None, **kw):
        self.llamadas.append((ticker, interval, period, start))
        if interval == "1h":
            if self.falla_1h:
                raise RuntimeError("429")
            return self.h1_df if self.h1_df is not None else pd.DataFrame()
        return self.d1_df


def _yahoo_diario():
    return pd.DataFrame({"Open": [1.0, 1.1], "High": [1.2, 1.2], "Low": [0.9, 1.0], "Close": [1.1, 1.15],
                         "Adj Close": [1.1, 1.15], "Volume": [0, 0]},
                        index=pd.DatetimeIndex(["2025-12-01", "2025-12-02"], name="Date"))


def test_velas_yf_fx_usa_1h(monkeypatch):
    falso = YFFalso(h1_df=h1("2025-12-01 00:00", "2025-12-12 00:00"), d1_df=_yahoo_diario())
    monkeypatch.setattr(bd, "yf", falso)
    d = bd.velas_yf("EURUSD=X", "1d", desde=pd.Timestamp("2010-01-01", tz="UTC"))
    assert falso.llamadas[0][1] == "1h"
    assert len(falso.llamadas) == 1
    assert len(d) > 5 and str(d.index.tz) == "UTC"
    # el pedido de 2010 se recorta al limite de 1H de Yahoo
    ini = pd.Timestamp(falso.llamadas[0][3])
    assert ini > pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=bd.YF_LIMITE_DIAS["1h"] + 1)
    # el primer día (posiblemente a medias) se descarta
    assert d.index[0] > pd.Timestamp("2025-12-01", tz="UTC")


@pytest.mark.parametrize("modo", ["vacio", "falla"])
def test_velas_yf_fx_fallback(monkeypatch, modo):
    falso = YFFalso(h1_df=None, d1_df=_yahoo_diario(), falla_1h=(modo == "falla"))
    monkeypatch.setattr(bd, "yf", falso)
    d = bd.velas_yf("EURUSD=X", "1d")
    assert [x[1] for x in falso.llamadas] == ["1h", "1d"]
    assert len(d) == 2 and d["close"].iloc[-1] == 1.15


def test_velas_yf_flag_apagado_y_no_fx(monkeypatch):
    falso = YFFalso(h1_df=h1("2025-12-01", "2025-12-12"), d1_df=_yahoo_diario())
    monkeypatch.setattr(bd, "yf", falso)
    bd.velas_yf("GC=F", "1d")
    monkeypatch.setattr(bd, "FX_DIARIO_DE_1H", False)
    bd.velas_yf("EURUSD=X", "1d")
    assert [x[1] for x in falso.llamadas] == ["1d", "1d"]


# ----------------------------------------------------------------- bot_pro._obtener_red
def test_bot_pro_forex_1d_desde_1h(monkeypatch):
    base = h1("2025-09-01 00:00", "2025-12-12 00:00")
    monkeypatch.setattr(b, "historico_yf", lambda tk, tf, desde=None, hasta=None: base if tf == "1h" else None)
    monkeypatch.setattr(b, "ohlcv_yf", lambda tk, tf: pytest.fail("no debe usar el diario de Yahoo"))
    d = b._obtener_red("USD/JPY", "1d")
    esperado = b.diario_fx_de_1h(base).iloc[1:]
    pd.testing.assert_frame_equal(d, esperado)
    # solo_cerradas no cuenta la vela del día en curso
    ahora = pd.Timestamp("2025-12-11 15:00", tz="UTC")
    cerr = b.solo_cerradas(d, "1d", ahora)
    assert cerr.index[-1] == pd.Timestamp("2025-12-10", tz="UTC")


@pytest.mark.parametrize("modo", ["none", "excepcion"])
def test_bot_pro_forex_fallback(monkeypatch, modo):
    def hist(tk, tf, desde=None, hasta=None):
        if modo == "excepcion":
            raise RuntimeError("429")
        return None
    yahoo = bd._limpiar_yf(_yahoo_diario())
    monkeypatch.setattr(b, "historico_yf", hist)
    monkeypatch.setattr(b, "obtener", lambda n, tf: None)
    monkeypatch.setattr(b, "ohlcv_yf", lambda tk, tf: yahoo if tf == "1d" else None)
    d = b._obtener_red("EUR/USD", "1d")
    pd.testing.assert_frame_equal(d, yahoo)


def test_bot_pro_no_forex_sin_cambios(monkeypatch):
    yahoo = bd._limpiar_yf(_yahoo_diario())
    monkeypatch.setattr(b, "historico_yf", lambda *a, **k: pytest.fail("no debe pedir 1H"))
    monkeypatch.setattr(b, "ohlcv_ccxt", lambda s, tf: None)
    monkeypatch.setattr(b, "ohlcv_yf", lambda tk, tf: yahoo)
    assert b._obtener_red("S&P 500 (ES)", "1d") is yahoo
    monkeypatch.setattr(b, "FX_DIARIO_DE_1H", False)
    assert b._obtener_red("EUR/USD", "1d") is yahoo
