# -*- coding: utf-8 -*-
"""Inside bar diario: ordenes pendientes -> activacion -> resultado, con velas de 1H fabricadas."""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import inside_nr7 as ib


class Mem:
    def __init__(self):
        self.d = {}

    def guardar(self):
        pass


def _h1():
    """10 dias de 1H (UTC). Dias 17:00-17:00 NY = 22:00-22:00 UTC en invierno. El dia 8 es inside bar del 7."""
    idx = pd.date_range("2026-11-30 22:00", periods=24 * 12, freq="1h", tz="UTC")
    n = len(idx)
    c = 100 + np.sin(np.arange(n) / 5.0) * 5        # cada dia ~ rango 90-110
    df = pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c}, index=idx)
    dia = (idx - pd.Timestamp("2026-11-30 22:00", tz="UTC")) // pd.Timedelta(hours=24)
    m8 = dia == 8
    df.loc[m8, ["open", "close"]] = 100.0
    df.loc[m8, "high"] = 101.0
    df.loc[m8, "low"] = 99.0                         # dia 8: 99-101, dentro del dia 7
    m9 = dia == 9
    sube = np.linspace(100, 110, m9.sum())
    df.loc[m9, ["open", "close"]] = sube[:, None]
    df.loc[m9, "high"] = sube + 0.2
    df.loc[m9, "low"] = sube - 0.2                   # dia 9: rompe 101 y llega al TP (101 + 2*2 = 105)
    return df


def test_inside_bar_flujo_completo(monkeypatch):
    h1 = _h1()
    monkeypatch.setattr(ib, "NR7_AVISOS", False)
    monkeypatch.setattr(bd, "historial", lambda clave, tf: h1)
    mem, msgs = Mem(), []
    env = lambda t, m=True: msgs.append(t)          # noqa: E731
    merc = {"Oro (XAU)": (None, "GC=F", None, "oro")}
    fin_d8 = pd.Timestamp("2026-11-30 22:00", tz="UTC") + pd.Timedelta(hours=24 * 9)
    ib.ronda(mem, env, False, fin_d8, registrar=lambda n: n, mercados=merc, nombres=["Oro (XAU)"])
    assert len(msgs) == 1 and "INSIDE BAR · ÓRDENES PENDIENTES" in msgs[0]
    assert "COMPRA STOP: 101" in msgs[0] and "VENTA STOP: 99" in msgs[0]
    ib.ronda(mem, env, False, fin_d8 + pd.Timedelta(hours=6), registrar=lambda n: n, mercados=merc, nombres=["Oro (XAU)"])
    assert "SE ACTIVÓ LA 🟢 COMPRA" in msgs[-1] and "BORRA la orden de venta" in msgs[-1]
    ib.ronda(mem, env, False, fin_d8 + pd.Timedelta(hours=24), registrar=lambda n: n, mercados=merc, nombres=["Oro (XAU)"])
    assert "LLEGÓ AL TP" in msgs[-1] and "+2.00R" in msgs[-1]
    assert "Oro (XAU)" not in mem.d["ib"]


def test_sin_madre_no_manda(monkeypatch):
    h1 = _h1()
    monkeypatch.setattr(bd, "historial", lambda clave, tf: h1)
    mem, msgs = Mem(), []
    fin_d5 = pd.Timestamp("2026-11-30 22:00", tz="UTC") + pd.Timedelta(hours=24 * 6)
    ib.ronda(mem, lambda t, m=True: msgs.append(t), False, fin_d5, registrar=lambda n: n,
             mercados={"Oro (XAU)": (None, "GC=F", None, "oro")}, nombres=["Oro (XAU)"])
    assert msgs == []
