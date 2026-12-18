"""Constantes y utilidades comunes del estudio 'camino hacia la liquidez' (preregistro 66fffdc)."""
import os
import numpy as np

SP = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad"
CAM = SP + "/camino"
TRAB = CAM + "/trabajo"
RES = CAM + "/res"
SEED = 20261218

MAYORES = ["EURUSD", "GBPUSD", "AUDUSD", "NZDUSD", "USDJPY", "USDCHF", "USDCAD"]
CRUCES = ["EURGBP", "EURJPY", "EURCHF", "EURAUD", "EURCAD", "GBPJPY", "GBPCHF", "GBPAUD",
          "AUDJPY", "AUDNZD", "CADJPY", "NZDJPY"]
EXOTICOS = ["USDMXN", "USDZAR", "USDNOK", "USDSEK", "USDSGD"]
CRIPTO = ["BTCUSDT", "ETHUSDT"]
MERCADOS = MAYORES + CRUCES + EXOTICOS + CRIPTO          # oro FUERA (no hay 2009-2026 completo)
GRUPO = {**{m: 0 for m in MAYORES}, **{m: 1 for m in CRUCES}, **{m: 2 for m in EXOTICOS},
         **{m: 4 for m in CRIPTO}}                        # 3 = oro (no entra)
MID = {m: i for i, m in enumerate(MERCADOS)}


def es_cripto(m):
    return m in CRIPTO


def paso_redondo(m, cierre_dia_prev=None):
    if m in CRIPTO:
        # serie 1-2-5 mas cercana (log) al 1 % del cierre diario anterior
        x = 0.01 * cierre_dia_prev
        e = np.floor(np.log10(x))
        cands = np.array([1, 2, 5, 10]) * 10.0 ** e
        return float(cands[np.argmin(np.abs(np.log(cands) - np.log(x)))])
    if m in ("USDMXN", "USDZAR"):
        return 0.10
    if m in ("USDNOK", "USDSEK"):
        return 0.05
    if "JPY" in m:
        return 0.50
    return 0.0050


def pip(m):
    return 0.01 if "JPY" in m else 0.0001


def spread(m, precio=None):
    """Spread de Vantage del preregistro (valor fijado; no se pudo revisar MT5 -> se usa este)."""
    p = pip(m)
    tabla = {"EURUSD": 1.2, "GBPUSD": 1.5, "AUDUSD": 1.8, "NZDUSD": 1.8, "USDCAD": 1.8, "USDCHF": 1.8,
             "USDJPY": 1.5, "USDSGD": 4, "USDNOK": 30, "USDSEK": 30, "USDMXN": 60, "USDZAR": 100}
    if m == "BTCUSDT":
        return 20.0
    if m == "ETHUSDT":
        return 2.0
    if m in tabla:
        return tabla[m] * p
    if m in CRUCES:
        return (3.0 if "JPY" in m else 2.5) * p
    raise KeyError(m)


def desliz(m, precio):
    """Deslizamiento por lado."""
    if m in CRIPTO:
        return 0.0002 * precio
    return (0.2 if m in MAYORES else 0.5) * pip(m)
