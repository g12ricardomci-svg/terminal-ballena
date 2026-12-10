import numpy as np
import pandas as pd

import escaner_naturaleza as en


def _serie(r):
    c = 100 * np.exp(np.cumsum(r))
    return c * 1.001, c * 0.999, c


def test_azar_da_neutro():
    g = np.random.default_rng(0)
    x = en.medir_arrays(*_serie(g.standard_normal(2000) * 0.001))
    assert abs(x["hurst"]) < 0.1 and abs(x["vr"] - 1) < 0.2 and abs(x["ac"]) < 0.2
    assert x["ent"] > 0.95


def test_rebote_y_tendencia_se_distinguen():
    g = np.random.default_rng(1)
    e = g.standard_normal(2001) * 0.001
    rebote = e[1:] - 0.7 * e[:-1]            # memoria negativa
    tend = np.zeros(2000)
    for k in range(1, 2000):
        tend[k] = 0.6 * tend[k - 1] + e[k]  # memoria positiva
    xr, xt = en.medir_arrays(*_serie(rebote)), en.medir_arrays(*_serie(tend))
    assert xr["hurst"] < 0 < xt["hurst"]
    assert xr["vr"] < 1 < xt["vr"]
    assert xr["ac"] < 0 < xt["ac"]
    assert en.votos_rebote(xr) > en.votos_rebote(xt)
    assert "Naturaleza" in en.texto(xr)


def test_pocas_velas_y_sin_futuro():
    g = np.random.default_rng(2)
    h, l, c = _serie(g.standard_normal(600) * 0.001)
    assert en.medir_arrays(h[:300], l[:300], c[:300]) is None
    df = pd.DataFrame({"high": h, "low": l, "close": c})
    assert en.medir(df) == en.medir_arrays(h, l, c)
