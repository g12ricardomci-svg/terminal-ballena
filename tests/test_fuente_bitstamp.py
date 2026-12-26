import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fuente_bitstamp as fb  # noqa: E402

AHORA = pd.Timestamp("2026-12-26 21:00:07", tz="UTC")


def _df(fin, n=5):
    i = pd.date_range(end=fin, periods=n, freq="15min", tz="UTC")
    return pd.DataFrame({k: [float(x) for x in range(n)] for k in ("open", "high", "low", "close", "volume")}, index=i)


@pytest.fixture(autouse=True)
def limpio(monkeypatch):
    fb._CACHE.clear()
    fb._PAUSA["hasta"] = 0.0
    monkeypatch.setattr(fb.time, "sleep", lambda s: None)


def test_entrega_solo_velas_cerradas(monkeypatch):
    monkeypatch.setattr(fb, "_bajar", lambda p, s: _df("2026-12-26 21:00"))
    assert fb.velas("Bitcoin", "15m", AHORA).index[-1] == pd.Timestamp("2026-12-26 20:45", tz="UTC")


def test_si_falta_la_vela_recien_cerrada_no_usa_la_vieja(monkeypatch):
    d = _df("2026-12-26 21:00").drop(pd.Timestamp("2026-12-26 20:45", tz="UTC"))
    monkeypatch.setattr(fb, "_bajar", lambda p, s: d)
    assert fb.velas("Bitcoin", "15m", AHORA) is None


def test_espera_a_que_aparezca_la_vela(monkeypatch):
    lleno = _df(pd.Timestamp.now(tz="UTC").floor("15min").tz_localize(None))
    listas = [lleno.drop(lleno.index[-2]), lleno]
    monkeypatch.setattr(fb, "_bajar", lambda p, s: listas.pop(0))
    assert fb.velas("Ethereum", "15m").index[-1] == lleno.index[-2]


def test_si_falla_descansa_y_el_bot_usa_la_de_respaldo(monkeypatch):
    n = []

    def cae(p, s):
        n.append(1)
        raise OSError("403")
    monkeypatch.setattr(fb, "_bajar", cae)
    assert fb.velas("Bitcoin", "15m") is None and fb.velas("Bitcoin", "1h") is None
    assert len(n) == 2
    assert fb.velas("Oro (XAU)", "15m") is None
