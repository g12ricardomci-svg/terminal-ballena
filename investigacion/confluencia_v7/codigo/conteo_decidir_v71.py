"""Recuento v7.1 en DECIDIR (2010-01-01 -> 2018-12-21; cripto desde que hay datos + calentamiento), 24 pares + BTC/ETH,
15m, 1H y 4H. SOLO RECUENTOS: nº de señales y estado de la ENTRADA (operable / SL dentro del spread / sin precio /
rollover), sin simular la salida (no se llama a ejecutar.simular; no se mira ninguna vela posterior a la entrada).
Embudo de filtros (diagnóstico de la regla, no de resultado), dos versiones:
 - estático: de las señales v7.0, cuántas pasan los filtros 1, 1-2, ..., 1-8 (evaluados en su propia vela);
 - acumulado: la regla re-ejecutada con los filtros 1..k (con "una a la vez", quitar señales libera la ocupación y pueden
   salir señales nuevas); k = 8 es v7.1.
Guarda las señales v7.1 (con la foto del mapa) para la revisión visual de casos_v71."""
import pickle
from multiprocessing import Pool
import numpy as np
import pandas as pd
from comun import preparar, minuto, MERCADOS, TFS, FIN_DEC, ini_dec, TRAB, CRIPTO, REPO, spread, desliz
import v7

NOMBRES = ["1_barrido", "2_tp_liq", "3_vela", "4_prem_desc", "5_dos_contra", "6_riesgo_8spr", "7_viernes", "8_killzone"]


def estado_entrada(d1, m, target, dd, SL):
    """Mismo criterio de entrada que ejecutar.simular, pero SOLO la entrada (ni SL ni TP posteriores)."""
    t, o = d1["t"], d1["o"]
    mod = target % 1440
    roll = 1315 <= mod < 1380
    if roll:
        target = target - mod + 1380
    f = int(np.searchsorted(t, target, side="left"))
    if f >= len(t) or t[f] - target > 60:
        return "sin_precio", roll
    spr = spread(m)
    if (dd > 0 and o[f] <= SL) or (dd < 0 and o[f] + spr >= SL):
        return "sl_invalido", roll
    return "operable", roll


def una(args):
    m, tf = args
    desde = minuto("2009-01-01") if m not in CRIPTO else None
    d, V = preparar(m, tf, desde=desde, hasta=FIN_DEC)
    k0 = max(1000, int(np.searchsorted(V["fin"], ini_dec(m))))
    S0, _ = v7.correr(V, desde_barra=k0, guardar_foto=False)
    S1, A = v7.correr(V, {"v71": True}, desde_barra=k0)
    acum = []
    for k in range(1, 8):
        Sk, _ = v7.correr(V, {"v71": True, "filtros": tuple(range(1, k + 1))}, desde_barra=k0, guardar_foto=False)
        acum.append(len(Sk))
    acum.append(len(S1))
    est = {"operable": 0, "sl_invalido": 0, "sin_precio": 0}
    roll = 0
    for s in S1:
        e, r = estado_entrada(d, m, s["t_fin"], s["dir"], s["sl"])
        s["estado"] = e; s["m"] = m; s["tf"] = tf
        est[e] += 1; roll += r
    fila = {"mercado": m, "tf": tf, "velas": int(len(V["C"]) - k0), "senales_v70": len(S0), "senales_v71": len(S1),
            "compras": sum(s["dir"] == 1 for s in S1), "ventas": sum(s["dir"] == -1 for s in S1),
            "p3": sum(s["score"] == 3 for s in S1), "p4": sum(s["score"] == 4 for s in S1),
            "p5": sum(s["score"] == 5 for s in S1),
            "tp2_R": sum(s["src"][1] == "R" for s in S1), "tp3_R": sum(s["src"][2] == "R" for s in S1),
            "ent_operable": est["operable"], "ent_sl_invalido": est["sl_invalido"], "ent_sin_precio": est["sin_precio"],
            "ent_rollover_23": roll}
    # embudo estático sobre las señales v7.0
    ck = np.array([s["f71"] for s in S0], bool).reshape(-1, 8)
    vivo = np.ones(len(S0), bool)
    for j, nm in enumerate(NOMBRES):
        vivo &= ck[:, j] if len(S0) else vivo
        fila[f"est_{nm}"] = int(vivo.sum())
        fila[f"solo_{nm}"] = int(ck[:, j].sum()) if len(S0) else 0       # pasan ese filtro solo
    for j, nm in enumerate(NOMBRES):
        fila[f"acum_{nm}"] = acum[j]
    print(m, tf, len(S0), "->", len(S1), flush=True)
    return fila, S1


if __name__ == "__main__":
    tareas = [(m, tf) for m in MERCADOS for tf in TFS]
    with Pool(4) as p:
        res = p.map(una, tareas, chunksize=1)
    tabla = pd.DataFrame([r[0] for r in res]).fillna(0)
    tabla.to_csv(f"{REPO}/conteo_senales_decidir_v71.csv", index=False)
    with open(f"{TRAB}/senales_decidir_v71.pkl", "wb") as f:
        pickle.dump([s for r in res for s in r[1]], f)
    pd.set_option("display.width", 300)
    print(tabla.to_string())
