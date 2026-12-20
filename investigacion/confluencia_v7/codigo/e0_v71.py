"""E0 v7.1 (20-dic-2026): prueba de humo de los 8 filtros v7.1 (Pine v7.1, grupo "05 - FILTROS v7.1").
1) cruce port A (v7.py, v71=True) contra port B (v7_b.py, v71=True): lista de señales idéntica en
   EURUSD 1H 2011-2013, GBPJPY 15m 2011-2013 y BTCUSDT 4H DECIDIR (y de paso v7.0 sigue idéntico);
2) truncado: 10 cortes al azar (semilla 20261220) en EURUSD 1H: las señales v7.1 anteriores al corte no cambian;
3) volcado de la primera y la última señal v7.1 de EURUSD 1H con los números de los 8 filtros, recalculando desde la
   1m cruda con pandas (velas, rango de 50 velas, velas [1] y [2], hora de cierre).
SIN ejecución ni resultados: no se llama a ejecutar.simular y no se mira ninguna vela posterior a la señal."""
import numpy as np
import pandas as pd
from comun import preparar, minuto, spread, FIN_DEC, CRIPTO
import v7, v7_b

SEM_TRUNC = 20261220
ts = lambda x: str(pd.Timestamp(int(x) * 60, unit="s"))
P71 = {"v71": True}


def clave_a(S):
    return [(s['barra'], s['dir'], s['score'], round(s['sl'], 9), round(s['tp1'], 9), round(s['tp2'], 9),
             round(s['tp3'], 9)) for s in S]


def clave_b(SB):
    return [(x[0], x[1], x[2], round(x[3], 9), round(x[4], 9), round(x[5], 9), round(x[6], 9)) for x in SB]


def cruce(m, tf, desde, hasta):
    d, V = preparar(m, tf, desde=desde, hasta=hasta)
    k0 = 1000
    S0, _ = v7.correr(V, desde_barra=k0)
    SB0, _ = v7_b.correr_b(d, m, V, desde_barra=k0)
    S1, _ = v7.correr(V, P71, desde_barra=k0)
    SB1, _ = v7_b.correr_b(d, m, V, desde_barra=k0, v71=True)
    a0, b0, a1, b1 = clave_a(S0), clave_b(SB0), clave_a(S1), clave_b(SB1)
    print(f"{m} {tf} {ts(desde) if desde else 'inicio'} -> {ts(hasta)}: v7.0 A={len(a0)} B={len(b0)} "
          f"idénticas={a0 == b0} | v7.1 A={len(a1)} B={len(b1)} idénticas={a1 == b1}")
    if a1 != b1:
        sa, sb = set(a1), set(b1)
        print("   solo A:", sorted(sa - sb)[:5]); print("   solo B:", sorted(sb - sa)[:5])
    return d, V, S1


def main():
    d, V, S = cruce("EURUSD", "1H", minuto("2011-01-01"), minuto("2014-01-01"))
    cruce("GBPJPY", "15m", minuto("2011-01-01"), minuto("2014-01-01"))
    cruce("BTCUSDT", "4H", None, FIN_DEC)
    print("EURUSD 1H v7.1: señales", len(S), "compras", sum(s['dir'] == 1 for s in S), "ventas",
          sum(s['dir'] == -1 for s in S), "fuentes TP", [s['src'] for s in S])
    # truncado
    rng = np.random.default_rng(SEM_TRUNC)
    cortes = sorted(rng.integers(1200, len(V["C"]) - 1, 10))
    ok = 0
    for c in cortes:
        hasta = int(V["fin"][c])
        d2, V2 = preparar("EURUSD", "1H", desde=minuto("2011-01-01"), hasta=hasta)
        S2, _ = v7.correr(V2, P71, desde_barra=1000)
        a = [(s['t_fin'], s['dir'], round(s['sl'], 9), round(s['tp1'], 9), round(s['tp3'], 9)) for s in S
             if s['t_fin'] <= hasta]
        b = [(s['t_fin'], s['dir'], round(s['sl'], 9), round(s['tp1'], 9), round(s['tp3'], 9)) for s in S2]
        ok += a == b
        print("  corte", ts(hasta), "señales v7.1 hasta el corte", len(a), "iguales" if a == b else "DISTINTAS", len(b))
    print(f"truncado v7.1: {ok}/10")
    # volcado para la comprobación a mano (solo hasta la vela de la señal)
    t1 = pd.DataFrame({"t": d["t"], "o": d["o"], "h": d["h"], "l": d["l"], "c": d["c"]})
    spr = spread("EURUSD")
    for idx in (0, len(S) - 1):
        s = S[idx]
        b = s["barra"]
        ini = int(V["ini"][b])
        print(f"\n==== señal v7.1 {idx + 1} de {len(S)} ====")
        # velas 1H independientes desde la 1m (pandas), las 50 que acaban en la de la señal
        g = t1[(t1.t >= ini - 60 * 400) & (t1.t < ini + 60)].copy()
        g["slot"] = g.t // 60
        hb = g.groupby("slot").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), n=("o", "size"))
        hb = hb[hb.n >= 48]
        last50 = hb.iloc[-50:]
        print("vela", ts(ini), "->", ts(ini + 60), "(cierre", ts(V["fin"][b]), "día semana",
              pd.Timestamp(int(V["fin"][b]) * 60, unit="s").day_name(), ") port OHLC", s["O"], s["H"], s["L"], s["entry"],
              "| pandas", tuple(hb.iloc[-1][["o", "h", "l", "c"]]))
        print("dir", s["dir"], "puntos", s["score"], "ck v7.0", s["ck"], "f71", s["f71"])
        print("ATR14", s["atr"], "riesgo", s["risk"], "riesgo/ATR", s["risk"] / s["atr"], "zona", s["zona"], "SL", s["sl"])
        print("último barrido a favor en vela", s["ult_barrido"], ts(V["ini"][s["ult_barrido"]]) if s["ult_barrido"]
              is not None else "-", "hace", b - s["ult_barrido"] if s["ult_barrido"] is not None else None)
        lado = s["bsl"] if s["dir"] == 1 else s["ssl"]
        for z in sorted(lado, key=lambda z: z[0] * s["dir"]):
            print("  liquidez viva", z[2], z[0], "confirmada", ts(V["fin"][z[3]]), "R =",
                  s["dir"] * (z[0] - s["entry"]) / s["risk"])
        print("TP", s["tp1"], s["tp2"], s["tp3"], s["src"], "en R:",
              [s["dir"] * (x - s["entry"]) / s["risk"] for x in (s["tp1"], s["tp2"], s["tp3"])])
        print("50 velas pandas: desde", ts(last50.index[0] * 60), "hasta", ts(last50.index[-1] * 60), "máx H",
              last50.h.max(), "mín L", last50.l.min(), "mitad", (last50.h.max() + last50.l.min()) / 2,
              "| port H/L 50:", V["H"][b - 49:b + 1].max(), V["L"][b - 49:b + 1].min())
        for k in (1, 2):
            print(f"  vela [{k}]", ts(V["ini"][b - k]), "O", V["O"][b - k], "C", V["C"][b - k], "cuerpo",
                  V["C"][b - k] - V["O"][b - k], "cuerpo/ATR", abs(V["C"][b - k] - V["O"][b - k]) / s["atr"],
                  "| pandas O/C", hb.iloc[-1 - k].o, hb.iloc[-1 - k].c)
        print("spread", spr, "8 x spread", 8 * spr)


if __name__ == "__main__":
    main()
