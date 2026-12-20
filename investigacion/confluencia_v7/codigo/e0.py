"""E0 (prueba de humo): EURUSD 1H, tramo DECIDIR 2011-01-01 -> 2013-12-31 (las 1.000 primeras velas son calentamiento).
1) recuento de señales del port A; 2) cruce con el port B (vela a vela: gatillo y puntos; y lista de señales);
3) prueba de truncado (10 cortes al azar, semilla 20261219): las señales anteriores al corte no cambian;
4) volcado de las 2 primeras y 2 últimas señales con todos los números para comprobarlas a mano (log_e0.md),
   recalculando desde la 1m cruda con pandas lo que se puede (velas, hueco del FVG, riesgo, TP, ejecución).
Solo recuentos y mecánica: ninguna estadística de resultado."""
import sys, json
import numpy as np
import pandas as pd
from comun import preparar, minuto, spread, desliz, SEMILLA, FIN_DEC
import v7, v7_b, ejecutar

M, TF = "EURUSD", "1H"
DESDE, HASTA = minuto("2011-01-01"), minuto("2014-01-01")
ts = lambda x: str(pd.Timestamp(int(x) * 60, unit="s"))


def main():
    d, V = preparar(M, TF, desde=DESDE, hasta=HASTA)
    S, A = v7.correr(V, desde_barra=1000)
    SB, B = v7_b.correr_b(d, M, V, desde_barra=1000)
    w = np.arange(len(V["C"])) >= 1000
    print(f"velas {len(V['C'])} (incompletas quitadas {V['incompletas']}); primera vela con señal posible: "
          f"{ts(V['fin'][1000])}")
    print("señales A:", len(S), " compras", sum(s['dir'] == 1 for s in S), " ventas", sum(s['dir'] == -1 for s in S))
    print("por puntos:", {k: sum(s['score'] == k for s in S) for k in (3, 4, 5)})
    print("gatillos (vela con retesteo, sin filtros):", int(A['trigL'][w].sum()), "alcistas,",
          int(A['trigS'][w].sum()), "bajistas")
    for k in ("trigL", "trigS", "scoreL", "scoreS"):
        print("cruce A/B", k, "velas distintas:", int(((A[k].astype(int) != B[k].astype(int)) & w).sum()))
    ta = [(s['barra'], s['dir'], s['score'], round(s['sl'], 9), round(s['tp1'], 9), round(s['tp2'], 9),
           round(s['tp3'], 9)) for s in S]
    tb = [(x[0], x[1], x[2], round(x[3], 9), round(x[4], 9), round(x[5], 9), round(x[6], 9)) for x in SB]
    print("cruce A/B lista de señales idéntica:", ta == tb, len(ta), len(tb))
    # truncado
    rng = np.random.default_rng(SEMILLA)
    cortes = sorted(rng.integers(1200, len(V["C"]) - 1, 10))
    ok = 0
    for c in cortes:
        hasta = int(V["fin"][c])
        d2, V2 = preparar(M, TF, desde=DESDE, hasta=hasta)
        S2, _ = v7.correr(V2, desde_barra=1000)
        a = [(s['t_fin'], s['dir'], round(s['sl'], 9), round(s['tp3'], 9)) for s in S if s['t_fin'] <= hasta]
        b = [(s['t_fin'], s['dir'], round(s['sl'], 9), round(s['tp3'], 9)) for s in S2]
        ok += a == b
        print("  corte", ts(hasta), "señales hasta el corte", len(a), "iguales" if a == b else "DISTINTAS", len(b))
    print(f"truncado: {ok}/10")
    # ejecución de todas (solo estados, para el recuento)
    est = {}
    for s in S:
        r = ejecutar.simular(d, M, s["t_fin"], s["dir"], s["sl"], [s["tp1"], s["tp2"], s["tp3"]], s["risk"], HASTA)
        s["ej"] = r
        est[r["estado"]] = est.get(r["estado"], 0) + 1
        if r.get("rollover_23"):
            est["rollover_23 (entrada retrasada a las 23:00)"] = est.get("rollover_23 (entrada retrasada a las 23:00)", 0) + 1
    print("estados de ejecución:", est)
    # volcado de 4 señales
    t1 = pd.DataFrame({"t": d["t"], "o": d["o"], "h": d["h"], "l": d["l"], "c": d["c"]})
    t1["ts"] = pd.to_datetime(t1.t * 60, unit="s")
    for idx in (0, 1, len(S) - 2, len(S) - 1):
        s = S[idx]
        b = s["barra"]
        print("\n==== señal", idx + 1, "de", len(S), "====")
        ini = int(V["ini"][b])
        q = t1[(t1.t >= ini) & (t1.t < ini + 60)]
        print("vela", ts(ini), "->", ts(ini + 60), "minutos", len(q), "OHLC desde 1m crudo:",
              q.o.iloc[0], q.h.max(), q.l.min(), q.c.iloc[-1], "| port:", s["O"], s["H"], s["L"], s["entry"])
        print("dir", s["dir"], "puntos", s["score"], "checklist Int,EMA,IA,Barr,HTF =", s["ck"])
        print("ATR14", s["atr"], "EMA144", s["ema144"], "rápida", s["fast"], "lenta", s["slow"],
              "HTF close[1]", s["htfC"], "HTF EMA50[1]", s["htfE"], "intención", s["intent"], "FVG vivos ▲/▼",
              s["nUp"], s["nDn"])
        print("último barrido a favor en la vela", s["ult_barrido"], "(" + (ts(V["ini"][s["ult_barrido"]])
              if s["ult_barrido"] is not None else "-") + ") = hace", (b - s["ult_barrido"]) if s["ult_barrido"]
              is not None else None, "velas")
        for z in s["fvg"]:
            bo = z[3]
            print("  FVG vivo dir", z[2], "top", z[0], "bot", z[1], "nacido", ts(V["ini"][bo]),
                  "| vela-2 H/L", V["H"][bo - 2], V["L"][bo - 2], "vela-1 O/C", V["O"][bo - 1], V["C"][bo - 1],
                  "cuerpo/ATR", abs(V["C"][bo - 1] - V["O"][bo - 1]) / V["atr"][bo], "vela0 H/L", V["H"][bo], V["L"][bo])
        lado = s["bsl"] if s["dir"] == 1 else s["ssl"]
        for z in sorted(lado, key=lambda z: z[0] * s["dir"]):
            print("  liquidez", "BSL" if s["dir"] == 1 else "SSL", "nivel", z[0], "tipo", z[2], "desde", ts(V["ini"][z[1]]),
                  "confirmada", ts(V["fin"][z[3]]), "a R =", s["dir"] * (z[0] - s["entry"]) / s["risk"])
        print("zona tocada", s["zona"], "riesgo", s["risk"], "SL", s["sl"], "TP1", s["tp1"], "TP2", s["tp2"], "TP3",
              s["tp3"], s["src"], "TP3 en R", s["dir"] * (s["tp3"] - s["entry"]) / s["risk"])
        r = s["ej"]
        print("ejecución:", json.dumps(r, default=float))
        if r["estado"] == "operada":
            f = r["f"]
            print("  minuto de entrada", ts(d["t"][f]), "apertura bid", d["o"][f], "spread", spread(M), "desliz",
                  desliz(M, d["o"][f]))
            for p, T in zip(r["piernas"], [s["tp1"], s["tp2"], s["tp3"]]):
                x = p["x"]
                print("   tercio TP", T, "->", p["motivo"], ts(p["t_sal"]), "1m de salida OHLC", d["o"][x], d["h"][x],
                      d["l"][x], d["c"][x], "noches", p["noches"])
            # comprobación independiente con pandas: primer minuto que toca SL y cada TP
            g = t1[(t1.t >= d["t"][f]) & (t1.t < HASTA)]
            spr = spread(M)
            if s["dir"] == 1:
                fsl = g[g.l <= s["sl"]].ts.min()
                ftp = [g[g.h >= T].ts.min() for T in (s["tp1"], s["tp2"], s["tp3"])]
            else:
                fsl = g[g.h + spr >= s["sl"]].ts.min()
                ftp = [g[g.l + spr <= T].ts.min() for T in (s["tp1"], s["tp2"], s["tp3"])]
            print("  pandas: primer toque SL", fsl, "| TP1/2/3", ftp)


if __name__ == "__main__":
    main()
