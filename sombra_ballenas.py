# -*- coding: utf-8 -*-
"""
MARCADOR EN SOMBRA DE LAS BALLENAS: la jefa une a todas las ballenas y aprende a cual creerle.
Cada senal de cada ballena (con su entrada, TP y SL) se sigue en silencio hasta que toca el TP, el SL o pasan
3 dias, aunque la jefa no la opere. Asi la jefa sabe, mercado por mercado, que ballena gana dinero de verdad.
Peso de cada ballena = 1 + 1,5 x (R medio con contraccion bayesiana: suma de R / (n + 10)), entre 0,25 y 2.
Con pocas senales el peso se queda cerca de 1 (no se deja enganar por una racha corta); con muchas, manda el
resultado. Por mercado si ya hay 8 senales seguidas ahi; si no, el total de la ballena (desde 5).
"""
import numpy as np
import pandas as pd

PRIOR = 10            # senales "imaginarias" con R = 0 (contraccion bayesiana)
MIN_MERCADO, MIN_TOTAL = 8, 5
PLAZO_H = 72
MAX_PEND = 400


def _valida(v):
    e, tp, sl, d = v.get("entrada"), v.get("tp"), v.get("sl"), v.get("dir")
    return None not in (e, tp, sl) and d in (1, -1) and (tp - e) * d > 0 and (e - sl) * d > 0


def anotar(mem, nombre, votos, ahora=None):
    """Guarda las senales nuevas de las ballenas para seguirlas en silencio."""
    s = mem.d.setdefault("sombra", {"pend": [], "vistos": []})
    vistos = set(s["vistos"])
    t = pd.Timestamp(ahora) if ahora is not None else pd.Timestamp.now(tz="UTC")
    t = t.tz_convert("UTC") if t.tzinfo else t.tz_localize("UTC")
    n = 0
    for v in votos:
        clave = f"{nombre}|{v.get('id')}"
        if clave in vistos or not _valida(v):
            continue
        s["pend"].append({"mercado": nombre, "ballena": v["ballena"], "dir": int(v["dir"]), "entrada": v["entrada"],
                          "tp": v["tp"], "sl": v["sl"], "t": str(t)})
        s["vistos"].append(clave)
        vistos.add(clave)
        n += 1
    s["pend"] = s["pend"][-MAX_PEND:]
    s["vistos"] = s["vistos"][-5000:]
    return n


def _resultado(op, df):
    """('tp'|'sl'|'expira', R) o (None, None) si sigue viva."""
    t0 = pd.Timestamp(op["t"])
    nuevas = df[df.index > t0]
    e, d = op["entrada"], op["dir"]
    riesgo = abs(e - op["sl"])
    if riesgo <= 0:
        return "expira", 0.0
    for idx, v in nuevas.iterrows():
        if (v["low"] <= op["sl"]) if d > 0 else (v["high"] >= op["sl"]):
            return "sl", -1.0
        if (v["high"] >= op["tp"]) if d > 0 else (v["low"] <= op["tp"]):
            return "tp", abs(op["tp"] - e) / riesgo
        if idx - t0 >= pd.Timedelta(hours=PLAZO_H):
            return "expira", d * (float(v["close"]) - e) / riesgo
    return None, None


def seguir(mem, velas_de):
    """Revisa las senales en sombra con las velas de cada mercado (velas_de(nombre) -> DataFrame)."""
    s = mem.d.setdefault("sombra", {"pend": [], "vistos": []})
    st = mem.d.setdefault("sombra_stats", {})
    vivas, cerradas, cache = [], 0, {}
    for op in s["pend"]:
        m = op["mercado"]
        if m not in cache:
            try:
                cache[m] = velas_de(m)
            except Exception as e:  # noqa: BLE001
                print(f"  ! sombra {m}: {e}", flush=True)
                cache[m] = None
        df = cache[m]
        res, r = (None, None) if df is None or df.empty else _resultado(op, df)
        if res is None:
            vivas.append(op)
            continue
        r = float(np.clip(r, -1.0, 10.0))
        for k in (f"{op['ballena']}|{m}", f"{op['ballena']}|*"):
            x = st.setdefault(k, {"n": 0, "g": 0, "r": 0.0})
            x["n"], x["g"], x["r"] = x["n"] + 1, x["g"] + (r > 0), round(x["r"] + r, 3)
        cerradas += 1
    s["pend"] = vivas
    return cerradas


def _peso(x):
    return float(np.clip(1 + 1.5 * x["r"] / (x["n"] + PRIOR), 0.25, 2.0))


def pesos(mem, nombre):
    """{"ballena X": peso} para este mercado (lo usa la jefa al sumar los votos)."""
    st = mem.d.get("sombra_stats", {})
    out = {}
    for k, x in st.items():
        b, m = k.split("|", 1)
        if m == nombre and x["n"] >= MIN_MERCADO:
            out[f"ballena {b}"] = _peso(x)
    for k, x in st.items():
        b, m = k.split("|", 1)
        if m == "*" and x["n"] >= MIN_TOTAL:
            out.setdefault(f"ballena {b}", _peso(x))
    return out


def ranking(mem):
    """Texto: que ballena gana de verdad (para el resumen semanal)."""
    st = [(k.split("|")[0], x) for k, x in mem.d.get("sombra_stats", {}).items() if k.endswith("|*") and x["n"] >= 3]
    if not st:
        return ""
    st.sort(key=lambda z: -_peso(z[1]))
    pend = len(mem.d.get("sombra", {}).get("pend", []))
    return ("🐋 RANKING DE LAS BALLENAS (todas sus señales seguidas en silencio)\n" + "\n".join(
        f"{'🟢' if x['r'] > 0 else '🔴'} {b}: {x['n']} señales · gana {100 * x['g'] / x['n']:.0f}% · "
        f"{x['r'] / x['n']:+.2f}R por señal → peso {_peso(x):.2f}".replace(".", ",") for b, x in st)
        + f"\n({pend} señales siguiéndose ahora)")
