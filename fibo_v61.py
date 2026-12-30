# -*- coding: utf-8 -*-
"""📐 FIBO como el indicador v6.1 (pedido 30-dic-2026: "quiero que el bot fibo quede como este código"). Velas de 15m, 6 mercados,
solo al Telegram principal. Los cálculos están en wyckoff_v61.py y dan lo mismo que el código de TradingView. Avisa cuando:
  1) el indicador dibuja un Fibonacci nuevo (una vela cierra más allá del nivel 1), a favor de 4 horas;
  2) sale COMPRA o VENDE de Wyckoff (el código ya exige que el mercado grande vaya para el mismo lado).
Con el mismo cartel del indicador, y dice si pasa del límite de pérdida. Quitar la regla de 4 horas: A_FAVOR_4H = False.

AVISO: medido con spread, seguir la ruptura hasta 1.618 a favor de 4 horas pierde un poco (-0,06R). Solo demo. Apagar: ACTIVO = False.
"""
import numpy as np
import pandas as pd

import fibo_cero as f0
import tres_en_uno as t3
import wyckoff_v61 as w

ACTIVO = False                  # apagado 30-dic-2026: el usuario pidió volver al último código (fibo_cero.py)
MERCADOS, TFS = list(t3.MERCADOS), ["15m"]
CLAVE, ETIQUETA = "fibo_v61", "FIBO"
A_FAVOR_4H = True
# Paso 2 del indicador: contra quién se compara la fuerza
COMPARA = {"Bitcoin": "Ethereum", "Ethereum": "Bitcoin", "EUR/USD": "GBP/USD", "GBP/USD": "EUR/USD", "USD/JPY": "USD/CHF", "Oro (XAU)": "Plata (XAG)"}
CRIPTO = ("Bitcoin", "Ethereum")
TIPOS = {1: ("Spring", "Upthrust"), 2: ("Test", "Test"), 3: ("LPS", "LPSY")}


def ayer(nombre, df):
    """Máximo y mínimo del día anterior para cada vela. El día del oro y del forex cambia a las 17:00 de Nueva York."""
    t = df.index if nombre in CRIPTO else df.index.tz_convert("America/New_York") + pd.Timedelta(hours=7)
    dia = pd.Series([x.date() for x in t], index=df.index)
    hi, lo = df["high"].groupby(dia.values).max().shift(1), df["low"].groupby(dia.values).min().shift(1)
    return dia.map(hi).to_numpy(float), dia.map(lo).to_numpy(float)


def fuerza(df, otro):
    """Cuánto se movió en 30 velas menos lo que se movió el comparado. Sin comparado, esa prueba no suma (como en el indicador)."""
    if otro is None or len(otro) < 60:
        return np.full(len(df), np.nan)
    c, k = df["close"], otro["close"]
    return (c / c.shift(w.VELAS_R)).to_numpy() - (k / k.shift(w.VELAS_R)).reindex(df.index, method="ffill").to_numpy()


def fotos(nombre, df, h1, otro):
    t = f0.tendencia_4h(nombre, h1)
    if not len(t) or df.index[-1] - t.index[-1] > pd.Timedelta(days=4):
        raise ValueError("sin tendencia de 4h")
    grande = t.reindex(df.index, method="ffill").fillna(0).to_numpy()
    return w.correr(*(df[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume")), grande, fuerza(df, otro), *ayer(nombre, df))


def senales(nombre, F):
    """De las fotos, solo las velas que mandan mensaje."""
    out = []
    for s in F:
        if s["sen"]:
            out.append({**s, "clase": "wyckoff", "d": s["sen"], "e": s["c"], "sl": s["sl"], "tp": s["t1"]})
        elif s["nace"] and not s["toco"] and (not A_FAVOR_4H or s["grande"] == s["fD"]):
            out.append({**s, "clase": "fibo", "d": s["fD"], "e": s["c"], "sl": s["f0"], "tp": w.meta_fibo(s)})
    return out


def _comparado(nombre, velas):
    """Que falle el comparado no frena el aviso."""
    try:
        if nombre == "Oro (XAU)":
            import fuente_spot as fs
            return fs.velas(COMPARA[nombre], "15m")
        return velas(COMPARA[nombre], "15m")
    except Exception as e:  # noqa: BLE001
        print(f"  ! 📐 FIBO · comparado de {nombre}: {type(e).__name__}: {str(e)[:100]}", flush=True)
        return None


class Mercado:
    """Lo que pide cuatro_en_uno._ronda_tf."""
    ETIQUETA, texto = ETIQUETA, staticmethod(lambda *a: texto(*a))

    def __init__(self, nombre, velas):
        self.nombre, self.velas = nombre, velas

    def calcular(self, df):
        h1 = self.velas(self.nombre, "1h")
        if h1 is None or len(h1) < 400:
            raise ValueError("sin velas de 1h para la tendencia de 4h")
        F = fotos(self.nombre, df, h1, _comparado(self.nombre, self.velas))
        return [s for s in senales(self.nombre, F) if s["i"] >= len(df) - 8]      # las viejas no se mandan


def texto(nombre, tf, s, ts, fmt=str):
    """Mensaje corto con lo mismo que muestra el indicador. La hora es la de TradingView (cuando abre la vela)."""
    d, usd, corto = s["d"], t3._usd(nombre, s), nombre.split(" (")[0]
    gana = abs(s["tp"] - s["e"]) / abs(s["e"] - s["sl"])
    if s["clase"] == "wyckoff":
        t = (f"{'🟢 COMPRA' if d == 1 else '🔴 VENDE'} · {corto} {tf.upper()}\n{TIPOS[s['tipo']][0 if d == 1 else 1]} {s['cal']}/9 · vela "
             f"{ts.tz_convert('America/Bogota'):%H:%M}\nEntrada {fmt(s['e'])}\n🛑 SL {fmt(s['sl'])}\n🎯 TP1 {fmt(s['tp'])} · Meta {fmt(s['t2'])}\n")
    else:
        t = (f"{w.titulo(s)} · {corto} {tf.upper()}\nFibo {'▲ nuevo' if d == 1 else '▼ nuevo'} · vela {ts.tz_convert('America/Bogota'):%H:%M} · precio {fmt(s['e'])}\n"
             f"🛑 0: {fmt(s['f0'])}\n1: {fmt(s['f1'])}\n🎯 1.618: {fmt(s['tp'])}\nPruebas: compra {s['nC']}/9 · venta {s['nV']}/9\n👉 {w.que_hago(s, fmt)}\n")
    t += f"Con {t3.LOTE_MIN:g} arriesgas ${usd:.2f} · por cada $1 buscas ${gana:.1f}\n"
    if usd >= t3.TOPE_USD:
        t += f"⚠️ Pasa de tu límite de ${t3.TOPE_USD:g}: no entres\n"
    return t + (f"✅ 4 horas también {'▲' if d == 1 else '▼'} · " if s["grande"] == d else "") + "🧪 Solo demo"


def ronda(mem, enviar, mandar, velas, fmt=str, ahora=None, abierto=lambda m: True):
    import cuatro_en_uno as c4
    if not ACTIVO:
        return 0
    ahora = pd.Timestamp(ahora) if ahora is not None else pd.Timestamp.now(tz="UTC")
    total, memoria = 0, mem.d.setdefault(CLAVE, {})
    for nombre in MERCADOS:
        if not abierto(nombre):
            continue
        for tf in TFS:
            try:                                              # que falle un mercado no deja a los demás sin revisar
                total += c4._ronda_tf(memoria.setdefault(f"{nombre}|{tf}", {}), nombre, tf, enviar, mandar, velas, fmt, ahora, None, Mercado(nombre, velas))
            except Exception as e:  # noqa: BLE001
                print(f"  ! 📐 FIBO · {nombre} {tf}: {type(e).__name__}: {str(e)[:160]}", flush=True)
    return total


def resumen():
    return (f"✅ FIBO ahora va igual que tu indicador v6.1\n{', '.join(m.split(' (')[0] for m in MERCADOS)} · 15M\n"
            "Te aviso cuando se dibuja un Fibonacci nuevo a favor de 4 horas, y cada COMPRA o VENDE.\n🧪 Solo demo: todavía no hay prueba de que gane")
