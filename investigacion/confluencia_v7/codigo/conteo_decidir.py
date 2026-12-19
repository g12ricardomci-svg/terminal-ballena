"""Recuento de señales del port A en el tramo DECIDIR (2010-01-01 -> 2018-12-21; cripto desde que hay datos +
calentamiento) para 24 pares + BTC/ETH en 15m, 1H y 4H. Solo RECUENTOS (nº de señales, gatillos, estado de
ejecución sin resultado). Guarda las señales (con la foto del mapa) para la revisión visual 4b.
Los datos se cargan con corte duro en el fin de DECIDIR: ni VALIDAR ni EXAMEN se tocan."""
import sys, pickle
from multiprocessing import Pool
import numpy as np
import pandas as pd
from comun import preparar, minuto, MERCADOS, TFS, FIN_DEC, ini_dec, TRAB, CRIPTO
import v7, ejecutar


def una(args):
    m, tf = args
    desde = minuto("2009-01-01") if m not in CRIPTO else None
    d, V = preparar(m, tf, desde=desde, hasta=FIN_DEC)
    k0 = int(np.searchsorted(V["fin"], ini_dec(m)))
    S, A = v7.correr(V, desde_barra=max(1000, k0))
    est = {}
    for s in S:
        r = ejecutar.simular(d, m, s["t_fin"], s["dir"], s["sl"], [s["tp1"], s["tp2"], s["tp3"]], s["risk"], FIN_DEC)
        s["estado"] = r["estado"]
        est[r["estado"]] = est.get(r["estado"], 0) + 1
        if r.get("rollover_23"):
            est["rollover_23"] = est.get("rollover_23", 0) + 1
        s["m"] = m; s["tf"] = tf
    w = np.arange(len(V["C"])) >= max(1000, k0)
    fila = {"mercado": m, "tf": tf, "velas": int(w.sum()), "incompletas": V["incompletas"],
            "primera": str(pd.Timestamp(int(V["fin"][max(1000, k0)]) * 60, unit="s")) if w.any() else "-",
            "gatillos": int(A["trigL"][w].sum() + A["trigS"][w].sum()), "senales": len(S),
            "compras": sum(s["dir"] == 1 for s in S), "p3": sum(s["score"] == 3 for s in S),
            "p4": sum(s["score"] == 4 for s in S), "p5": sum(s["score"] == 5 for s in S),
            "tp3_todo_R": sum(s["src"][2] == "R" for s in S), **{f"ej_{k}": v for k, v in est.items()}}
    print(m, tf, fila["senales"], flush=True)
    return fila, S


if __name__ == "__main__":
    tareas = [(m, tf) for m in MERCADOS for tf in TFS]
    with Pool(4) as p:
        res = p.map(una, tareas)
    tabla = pd.DataFrame([r[0] for r in res]).fillna(0)
    tabla.to_csv(f"{TRAB}/conteo_decidir.csv", index=False)
    with open(f"{TRAB}/senales_decidir.pkl", "wb") as f:
        pickle.dump([s for r in res for s in r[1]], f)
    pd.set_option("display.width", 250)
    print(tabla.to_string())
