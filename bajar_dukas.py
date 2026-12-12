# -*- coding: utf-8 -*-
"""Baja y valida UN par de Dukascopy (15m y 5m) y lo guarda para el laboratorio. Uso: python bajar_dukas.py "EUR/USD" carpeta"""
import os
import sys

import pandas as pd

import datos_fx

par, carpeta = sys.argv[1], sys.argv[2]
os.makedirs(carpeta, exist_ok=True)
d15, d5 = datos_fx.fx_dukas(par, pd.Timestamp("2025-09-01", tz="UTC"))
if d15 is not None:
    pd.to_pickle((d15, d5), os.path.join(carpeta, datos_fx.DUKAS[par][0] + ".pkl"))
