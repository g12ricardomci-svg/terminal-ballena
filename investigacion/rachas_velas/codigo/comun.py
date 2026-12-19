"""Constantes del estudio 'velas seguidas' (preregistro 0a3e0c6, sha256 005800d8...a8674)."""
import numpy as np

SP = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad"
RA = SP + "/rachas"
TRAB = RA + "/trabajo"
RES = RA + "/res"
M1 = SP + "/camino/trabajo/m1"          # npz 1m ya cargados (camino/codigo/cargar.py): HistData bid EST+5h=UTC; Binance spot
SEED = 20261219

MAYORES = ["EURUSD", "GBPUSD", "AUDUSD", "NZDUSD", "USDJPY", "USDCHF", "USDCAD"]
CRUCES = ["EURGBP", "EURJPY", "EURCHF", "EURAUD", "EURCAD", "GBPJPY", "GBPCHF", "GBPAUD",
          "AUDJPY", "AUDNZD", "CADJPY", "NZDJPY"]
EXOTICOS = ["USDMXN", "USDZAR", "USDNOK", "USDSEK", "USDSGD"]
CRIPTO = ["BTCUSDT", "ETHUSDT"]
MERCADOS = MAYORES + CRUCES + EXOTICOS + CRIPTO
GRUPO = {**{m: "mayores" for m in MAYORES}, **{m: "cruces" for m in CRUCES},
         **{m: "exoticos" for m in EXOTICOS}, **{m: "cripto" for m in CRIPTO}}
TFS = [1, 3, 5, 15]
NS = [3, 4]
VARS = ["V1", "V2", "V3"]
DIRS = ["CONTRA", "FAVOR"]

def dia_num(y, mo, d):
    return int(np.datetime64(f"{y:04d}-{mo:02d}-{d:02d}", "D").astype(np.int64))

# bloques por FECHA UTC de la entrada (dias desde 1970), extremos incluidos
BLOQUES = {
    "DECIDIR": (dia_num(2010, 1, 1), dia_num(2018, 12, 21)),
    "VALIDAR": (dia_num(2019, 1, 2), dia_num(2022, 12, 21)),
    "EXAMEN": (dia_num(2023, 1, 2), dia_num(2026, 11, 30)),   # forex termina en los datos el 13-nov
}
INICIO_CRIPTO = dia_num(2017, 9, 1)
FIN_FOREX_EXAMEN = dia_num(2026, 11, 13)
MIN_FIN = {"DECIDIR": dia_num(2019, 1, 1) * 1440, "VALIDAR": dia_num(2023, 1, 1) * 1440,
           "EXAMEN": dia_num(2026, 12, 1) * 1440}     # se cargan datos SOLO hasta aqui
MIN_INI = dia_num(2009, 1, 1) * 1440


def pip(m):
    return 0.01 if "JPY" in m else 0.0001


def spread(m):
    """Spread Vantage del preregistro (§5). NO revisado en MT5 (desviacion declarada)."""
    tabla = {"EURUSD": 1.2, "GBPUSD": 1.5, "USDJPY": 1.5, "AUDUSD": 1.8, "NZDUSD": 1.8, "USDCAD": 1.8,
             "USDCHF": 1.8, "USDSGD": 4, "USDNOK": 30, "USDSEK": 30, "USDMXN": 60, "USDZAR": 100}
    if m == "BTCUSDT":
        return 20.0
    if m == "ETHUSDT":
        return 2.0
    if m in tabla:
        return tabla[m] * pip(m)
    return (3.0 if "JPY" in m else 2.5) * pip(m)


def desliz(m, precio):
    """Deslizamiento POR LADO (§5). Salida por SL paga el doble."""
    if m in CRIPTO:
        return 0.0003 * precio
    return (0.3 if m in MAYORES else 0.6) * pip(m)


def bloque_hora(h):
    """0: 00-07, 1: 07-12, 2: 12-17, 3: 17-21, 4: 21-24 (no se abre)."""
    return np.select([h < 7, h < 12, h < 17, h < 21], [0, 1, 2, 3], 4)
