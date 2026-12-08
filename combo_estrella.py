# -*- coding: utf-8 -*-
"""
⭐ COMBO de la jefa (salio de la busqueda de millones de reglas y paso el examen con datos de 2026).
Regla (grafico de 1H): vela que abre entre las 20:00 y las 23:59 UTC con la LECTURA de tendencias (1S/1D/4H, momentum
y estiramiento) y la REVERSION apuntando al MISMO lado. Plan: TP 2 ATR, SL 1 ATR y cierre a las 16 velas.
Examen 2026 (ene-jun | jul-hoy): Dow +0,31R | +0,45R · S&P +0,39R | +0,38R · NASDAQ +0,45R | +0,14R · Oro +0,12R | +0,12R.
Va aparte de las operaciones normales de la jefa y lleva su propio marcador.
"""
import time

import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_tabla as et

MERCADOS_COMBO = ("NASDAQ 100", "Dow Jones (US30)", "S&P 500", "Oro (XAU)")
HORA_DESDE = 20
TP_ATR, SL_ATR, VELAS = 2.0, 1.0, 16
_DIARIO = {}


def diario(yf_t, dias=3000):
    """Velas diarias largas (para la tendencia semanal y el momentum), una vez cada 6 horas."""
    v = _DIARIO.get(yf_t)
    if v is None or time.time() - v[0] > 6 * 3600:
        d = bd.velas_yf(yf_t, "1d", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=dias))
        if d is not None and len(d):
            _DIARIO[yf_t] = v = (time.time(), d)
    return v[1] if v else None


def senal(h1, d1):
    """(direccion, cierre, ATR) de la ULTIMA vela cerrada de 1H; direccion 0 si no hay COMBO."""
    if h1 is None or d1 is None or len(h1) < 300 or len(d1) < 60:
        return 0, None, None
    sup = [et._rs(d1, "W-MON"), d1, et._rs(h1, "4h")]
    cas, _f, a = et.casillas(h1, sup)
    lec = float(cas["Lectura (score)"].iloc[-1])
    rev = float(cas["Reversión (▲ vs ▼)"].iloc[-1])
    c, at = float(h1["close"].iloc[-1]), float(a[-1])
    print(f"  ⭐ COMBO vela {h1.index[-1]:%Y-%m-%d %H:%M}Z · Lectura {lec:+.0f} · Reversión {rev:+.0f}"
          f" · {'ENTRA' if h1.index[-1].hour >= HORA_DESDE and lec != 0 and lec == rev else 'espera'}", flush=True)
    if h1.index[-1].hour < HORA_DESDE or lec == 0 or lec != rev or not at > 0:
        return 0, c, at
    return int(lec), c, at


def plan(d, c, at):
    return {"dir": d, "entrada": c, "sl": c - d * SL_ATR * at, "tp": c + d * TP_ATR * at, "atr": at}


def seguir(op, h1):
    """Revisa las velas de 1H cerradas despues de la entrada: 'tp', 'sl', 'expira' (con su R) o None."""
    t0 = pd.Timestamp(op["t_vela"])
    nuevas = h1[h1.index > t0]
    for i, (_, v) in enumerate(nuevas.iterrows(), 1):
        if (v["low"] <= op["sl"]) if op["dir"] > 0 else (v["high"] >= op["sl"]):
            return "sl", -SL_ATR
        if (v["high"] >= op["tp"]) if op["dir"] > 0 else (v["low"] <= op["tp"]):
            return "tp", TP_ATR
        if i >= VELAS:
            return "expira", op["dir"] * (float(v["close"]) - op["entrada"]) / op["atr"]
    return None, None


def marcador(mem):
    s = mem.d.get("combo_stats") or {}
    n = s.get("n", 0)
    return f"⭐ Marcador del COMBO: {n} ops · gana {100 * s.get('g', 0) / n:.0f}% · {s.get('r', 0.0) / n:+.2f}R por op" if n else ""


def ronda_combo(mem, enviar, mandar=True, ahora=None, registrar=None, mercados=None, valor_001=None, sin_capital=None,
                lotes_para=None):
    """Una pasada: sigue los COMBO abiertos y busca uno nuevo al cerrar cada vela de 1H."""
    est = mem.d.setdefault("combo", {})
    ult = mem.d.setdefault("combo_ult", {})
    n_env = 0
    for nombre in MERCADOS_COMBO:
        if nombre not in mercados:
            continue
        ref, yf_t, _ex, fam = mercados[nombre]
        if not bd.mercado_abierto(fam, ahora) and nombre not in est:
            continue
        try:
            clave = registrar(nombre)
            h1 = bd.solo_cerradas(bd.historial(clave, "1h"), "1h", ahora)
            if h1 is None or h1.empty:
                continue
            op = est.get(nombre)
            if op:
                res, r = seguir(op, h1)
                if res:
                    s = mem.d.setdefault("combo_stats", {"n": 0, "g": 0, "r": 0.0})
                    s["n"], s["g"], s["r"] = s["n"] + 1, s["g"] + (r > 0), round(s["r"] + r, 3)
                    usd = r * op["atr"] * valor_001(nombre)
                    txt = {"tp": "✅ LLEGÓ AL TP", "sl": "🛑 TOCÓ EL SL", "expira": "⌛ 16 horas cumplidas: ciérrala"}[res]
                    enviar(f"⭐ COMBO · {txt} · {'COMPRA' if op['dir'] > 0 else 'VENTA'} {nombre} (1H)\n"
                           f"Entrada {bd.fmt(op['entrada'])} · TP {bd.fmt(op['tp'])} · SL {bd.fmt(op['sl'])}\n"
                           f"Resultado {r:+.2f}R (≈ {usd:+.2f} $ con 0,01 lotes)\n{marcador(mem)}", mandar)
                    est.pop(nombre, None)
                    n_env += 1
                mem.guardar()
                continue
            t_ult = str(h1.index[-1])
            if ult.get(nombre) == t_ult:
                continue
            ult[nombre] = t_ult
            print(f"  ⭐ COMBO {nombre}:", flush=True)
            d, c, at = senal(h1, diario(yf_t))
            if d == 0:
                continue
            p = plan(d, c, at)
            r001 = SL_ATR * at * valor_001(nombre)
            nota = sin_capital(mem, nombre, r001) if sin_capital else ""
            lot = lotes_para(mem.d.get("capital", 10.0), r001) if lotes_para else 0.01
            enviar(f"⭐ COMBO · {'🟢 COMPRA' if d > 0 else '🔴 VENTA'} {nombre} (1H)\n"
                   f"Entrada {bd.fmt(c)} · TP {bd.fmt(p['tp'])} (2 ATR) · SL {bd.fmt(p['sl'])} (1 ATR)\n"
                   f"Si no toca ninguno, ciérrala en 16 horas.\n"
                   f"Por qué: tendencias y reversión apuntan al mismo lado en la franja de 20-23 UTC "
                   f"(examinado en 2026: ganó en Nasdaq, Dow, S&P y Oro).\n"
                   f"💵 {lot:.2f} lotes · arriesgas ${r001 * lot / 0.01:.2f} → ganas ${2 * r001 * lot / 0.01:.2f}"
                   + (f"\n⚠️ {nota} Úsala solo para mirar o en demo." if nota else "")
                   + (f"\n{marcador(mem)}" if marcador(mem) else ""), mandar)
            est[nombre] = {**p, "t_vela": t_ult, "t": time.time()}
            mem.guardar()
            n_env += 1
        except Exception as e:
            print(f"  ! COMBO {nombre}: {e}", flush=True)
    return n_env
