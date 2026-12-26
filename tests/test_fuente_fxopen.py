import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fuente_fxopen as fx  # noqa: E402
import tres_en_uno as t3  # noqa: E402

AHORA = pd.Timestamp("2026-12-23 21:00:07", tz="UTC")


def _df(fin, n=5):
    i = pd.date_range(end=fin, periods=n, freq="15min", tz="UTC")
    return pd.DataFrame({k: [1.0] * n for k in ("open", "high", "low", "close", "volume")}, index=i)


@pytest.fixture(autouse=True)
def limpio(monkeypatch):
    fx._CACHE.clear()
    fx._PAUSA["hasta"] = 0.0
    monkeypatch.setattr(fx.time, "sleep", lambda s: None)


def test_solo_velas_cerradas_y_nunca_una_vieja(monkeypatch):
    monkeypatch.setattr(fx, "_bajar", lambda p, t, s: _df("2026-12-23 21:00"))
    assert fx.velas("EUR/USD", "15m", AHORA).index[-1] == pd.Timestamp("2026-12-23 20:45", tz="UTC")
    fx._CACHE.clear()
    monkeypatch.setattr(fx, "_bajar", lambda p, t, s: _df("2026-12-23 20:30"))
    assert fx.velas("EUR/USD", "15m", AHORA) is None


def test_si_falla_descansa(monkeypatch):
    n = []

    def cae(*a):
        n.append(1)
        raise OSError("caida")
    monkeypatch.setattr(fx, "_bajar", cae)
    assert fx.velas("USD/JPY", "15m") is None and fx.velas("EUR/USD", "15m") is None
    assert len(n) == 2 and fx.velas("Bitcoin", "15m") is None


def test_pips_decimales_y_riesgo_en_dolares():
    assert t3._espacio(1, (0.0020, 0.0010, 0.0005, 0.0030), 0.0001) == ("📏 Techo a 20.0 pips · SL a 10.0 pips → hay espacio", True)
    assert t3._fmt("EUR/USD", str)(1.07) == "1.07000" and t3._fmt("USD/JPY", str)(161.7) == "161.700"
    assert t3._usd("EUR/USD", {"e": 1.0710, "sl": 1.0700}) == pytest.approx(1.0)
    assert t3._usd("USD/JPY", {"e": 160.0, "sl": 159.9}) == pytest.approx(0.625)
