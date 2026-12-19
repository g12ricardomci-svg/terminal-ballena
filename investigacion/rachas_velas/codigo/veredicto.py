"""Aplica los criterios del EXAMEN (§7) a las combinaciones congeladas. Uso: python3 -I veredicto.py"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from comun import *

t1 = pd.read_csv(f"{RES}/EXAMEN_p1.csv"); t2 = pd.read_csv(f"{RES}/EXAMEN_p2.csv")
sup = json.load(open(f"{RES}/VALIDAR_resumen.json"))["supervivientes"]
out = {"P1": [], "P2": []}
for tf, N in sup["p1_pasan"]:
    r = t1[(t1.tf == tf) & (t1.N == N)].iloc[0]
    anios = [float(x.split(":")[1]) for x in r.anios_detalle.split(";")]
    c = {"1_efecto>=1pp_y_p": bool(r.efecto_pp >= 1.0 and r.p < 0.05 / 8),
         "2_mercados70_y_anios3de4": bool(r.pct_mercados_pos >= 0.7 and sum(a > 0 for a in anios) >= 3),
         "3_sin_grupo_que_mas_aporta>0": bool(r.efecto_sin_ese_grupo_pp > 0)}
    etiqueta = "PASA (descriptivo)" if all(c.values()) else "NO PASA"
    if all(c.values()) and r.efecto_solo_forex_pp <= 0:
        etiqueta = "posible efecto del dato (solo cripto)"
    la_racha = bool(r.dif_vs_N1_pp >= 1.0 and r.p_vs_N1 < 0.05)
    out["P1"].append(dict(tf=tf, N=N, criterios=c, veredicto=etiqueta, la_racha_importa=la_racha,
                          informativo_efecto_vs_azar_pp=float(r.efecto_vs_azar_pp), informativo_p_vs_azar=float(r.p_vs_azar)))
for N, tf, V, D in sup["p2_pasan"]:
    r = t2[(t2.N == N) & (t2.tf == tf) & (t2["var"] == V) & (t2.dir == D)].iloc[0]
    if r.ops < 300:
        out["P2"].append(dict(combo=[N, tf, V, D], veredicto="sin veredicto (<300 ops)")); continue
    anios = [float(x.split(":")[1]) for x in r.anios_detalle.split(";")]
    hb = [r.signo_Londres, r.signo_NY, r.signo_resto]
    p99 = r.gemela_p99_real if np.isfinite(r.gemela_p99_real) else r.gemela_p99
    c = {"2_media>0_p": bool(r.media_neta_R > 0 and r.p < 0.05 / 48), "3_DSR>=0.95": bool(r.DSR >= 0.95),
         "4_coste_doble>0": bool(r.media_coste_doble_R > 0), "5_sin_5_mejores>0": bool(r.media_sin_5_mejores > 0),
         "6_anios3de4": bool(sum(a > 0 for a in anios) >= 3),
         "7_mercados60_y_cuota<=40": bool(r.pct_mercados_pos >= 0.6 and (r.max_cuota_mercado <= 0.4)),
         "8_sobre_p99_azar": bool(r.media_neta_R > p99), "9_mejor_que_control_0.03": bool(r.dif_vs_control >= 0.03),
         "10_mismo_signo_horas": bool(all(np.sign(h) == np.sign(r.media_neta_R) for h in hb))}
    out["P2"].append(dict(combo=[N, tf, V, D], criterios=c, veredicto="PASA" if all(c.values()) else "NO PASA"))
json.dump(out, open(f"{RES}/EXAMEN_veredicto.json", "w"), indent=1)
print(json.dumps(out, indent=1))
