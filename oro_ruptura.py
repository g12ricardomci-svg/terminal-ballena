# -*- coding: utf-8 -*-
"""
🥇 RUPTURA REAL DE 24h EN ORO (1H) — la regla que paso el examen de millones de combinaciones con precios reales:
  la vela de 1H CIERRA por encima del maximo (o por debajo del minimo) de las 24 velas anteriores
  y va A FAVOR de la tendencia diaria (EMA 20 de los cierres diarios, del dia anterior).
  SL a 1,5 ATR · TP 2R (= 3 ATR) · si no toca ninguno, se cierra a las 24 velas (24 h). Una operacion a la vez.
Examen (spread incluido): hasta 2025 +0,24R (n 261) · 2026-1 +0,25R (n 105) · 2026-2 +0,15R (n 92).
Funciona a cualquier hora del dia.
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd

NOMBRE = "Oro (XAU)"
N, SL_ATR, TP_R, H = 24, 1.5, 2.0, 24


def _atr(df, n=14):
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return pd.Series(tr, index=df.index).rolling(n, min_periods=5).mean().to_numpy()


def senales(h1):
    """Direccion de la senal en cada vela (0 si no hay), el SL y el ATR."""
    h, l, c = (h1[k].to_numpy(float) for k in ("high", "low", "close"))
    a = _atr(h1)
    hi = pd.Series(h).rolling(N).max().shift(1).to_numpy()
    lo = pd.Series(l).rolling(N).min().shift(1).to_numpy()
    cs = pd.Series(c, index=h1.index)
    d1 = cs.resample("1D").last().dropna()
    tend = np.sign(d1.ewm(span=20).mean().diff()).shift(1).reindex(h1.index.floor("D")).to_numpy()
    tend = np.nan_to_num(tend)
    d = np.where(c > hi, 1, np.where(c < lo, -1, 0))
    d = np.where((d != 0) & (d == tend) & (a > 0), d, 0)
    return d.astype(int), c - d * SL_ATR * a, a


def resultado(h, l, c, i, d, stop, sp=0.0):
    """(R, vela de salida, motivo) — mismo calculo que el examen."""
    riesgo = abs(c[i] - stop)
    meta = c[i] + d * TP_R * riesgo
    for k in range(i + 1, min(i + H + 1, len(c))):
        if (l[k] <= stop) if d > 0 else (h[k] >= stop):
            return -1.0 - sp / riesgo, k, "sl"
        if (h[k] >= meta) if d > 0 else (l[k] <= meta):
            return TP_R - sp / riesgo, k, "tp"
    if i + H >= len(c):
        return None, None, None
    return d * (c[i + H] - c[i]) / riesgo - sp / riesgo, i + H, "plazo"


def historial(h1, sp=0.0):
    """Todas las operaciones del historial (una a la vez), para examinar el codigo instalado."""
    d, st, _a = senales(h1)
    h, l, c = (h1[k].to_numpy(float) for k in ("high", "low", "close"))
    out, libre = [], -1
    for i in np.nonzero(d)[0]:
        if i <= libre:
            continue
        r, fin, mot = resultado(h, l, c, i, int(d[i]), st[i], sp)
        if r is None:
            break
        out.append((h1.index[i], int(d[i]), r, mot))
        libre = fin
    return out


def ronda(mem, enviar, mandar=True, ahora=None, registrar=None, mercados=None, valor_001=None, lotes_para=None,
          capital=None):
    """Una pasada: sigue la operacion abierta y busca una nueva al cerrar cada vela de 1H."""
    if mercados is None or NOMBRE not in mercados:
        return 0
    fam = mercados[NOMBRE][3]
    est = mem.d.get("oro_rup")
    if not bd.mercado_abierto(fam, ahora) and not est:
        return 0
    clave = registrar(NOMBRE)
    h1 = bd.solo_cerradas(bd.historial(clave, "1h"), "1h", ahora)
    if h1 is None or len(h1) < 24 * 30:
        return 0
    t_ult = h1.index[-1].timestamp()
    if mem.d.get("oro_rup_ult") == t_ult:
        return 0
    mem.d["oro_rup_ult"] = t_ult
    f = bd.fmt
    n_env = 0
    h, l, c = (h1[k].to_numpy(float) for k in ("high", "low", "close"))
    if est:                                                    # seguir la operacion abierta
        nuevas = np.nonzero(h1.index > pd.Timestamp(est["t"], unit="s", tz="UTC"))[0]
        d, sl, tp = est["dir"], est["sl"], est["tp"]
        fin = None
        for k in nuevas:
            if (l[k] <= sl) if d > 0 else (h[k] >= sl):
                fin = ("🛑 SL", -1.0)
                break
            if (h[k] >= tp) if d > 0 else (l[k] <= tp):
                fin = ("🎯 TP", TP_R)
                break
        if fin is None and len(nuevas) >= H:
            r = d * (c[nuevas[H - 1]] - est["entrada"]) / abs(est["entrada"] - sl)
            fin = ("⌛ 24 h", r)
        if fin:
            s = mem.d.setdefault("oro_rup_stats", {"n": 0, "g": 0, "r": 0.0})
            s["n"] += 1
            s["g"] += fin[1] > 0
            s["r"] += fin[1]
            enviar(f"🥇 RUPTURA ORO · CIERRA {'COMPRA' if d > 0 else 'VENTA'} · {fin[0]} ({fin[1]:+.2f}R)\n"
                   f"Entrada {f(est['entrada'])} · salida por {fin[0]}" + ("" if fin[0] != "⌛ 24 h" else
                                                                          f" a {f(c[-1])}: ciérrala ya") + "\n"
                   f"📊 Marcador en vivo: {s['g']} de {s['n']} ganadas · {s['r']:+.2f}R en total", mandar)
            mem.d["oro_rup"] = None
            n_env += 1
        else:
            return n_env
    if not bd.mercado_abierto(fam, ahora):
        return n_env
    dirs, st, a = senales(h1)
    d = int(dirs[-1])
    if d == 0:
        print(f"  🥇 Ruptura oro vela {h1.index[-1]:%Y-%m-%d %H:%M}Z · espera", flush=True)
        return n_env
    e, sl = float(c[-1]), float(st[-1])
    riesgo = abs(e - sl)
    tp = e + d * TP_R * riesgo
    v = valor_001(NOMBRE) if valor_001 else 1.0
    r001 = riesgo * v
    lot = lotes_para(capital, r001) if (lotes_para and capital) else 0.01
    mem.d["oro_rup"] = {"dir": d, "entrada": e, "sl": sl, "tp": tp, "t": t_ult}
    enviar(f"🥇 RUPTURA ORO (1H) · {'🟢 COMPRA' if d > 0 else '🔴 VENTA'} XAUUSD\n"
           f"Entrada {f(e)} · SL {f(sl)} (1,5 ATR) · TP {f(tp)} (2R)\n"
           f"Si no toca ninguno, ciérrala en 24 horas (te aviso).\n"
           f"Por qué: la vela de 1H cerró {'por encima del máximo' if d > 0 else 'por debajo del mínimo'} de las "
           f"últimas 24 h y va a favor de la tendencia diaria.\n"
           f"Examen con precios reales: ganó en los 3 tramos (+0,24R · +0,25R · +0,15R por operación).\n"
           f"💵 {lot:.2f} lotes · arriesgas ${r001 * lot / 0.01:.2f} → si llega al TP ganas ${2 * r001 * lot / 0.01:.2f}",
           mandar)
    return n_env + 1
