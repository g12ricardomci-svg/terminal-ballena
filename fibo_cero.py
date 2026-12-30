# -*- coding: utf-8 -*-
"""📐 FIBO (pedido 30-dic-2026: "que me llegue el mensaje, solo a un Telegram, y se llame FIBO, cuando sea el cero para agarrar
desde ahí la operación" · 15 minutos · "en todos los mercados que opero").
  · El CERO es un giro: el mínimo (o máximo) más extremo de 4 velas a cada lado. Se confirma 4 velas después (1 hora en 15m).
  · El 1 es el último giro contrario ya confirmado. BUY si el cero es un mínimo; SELL si es un máximo.
  · Entrada: el cierre de la vela que confirma. SL: detrás del cero, con 0.1 ATR de aire. TP: el nivel 1. Meta larga: 1.618.
  · A FAVOR DE 4 HORAS (30-dic-2026: "importante que 4 horas tenga la misma tendencia"): BUY solo si la última vela de 4h
    cerrada está sobre su EMA 50; SELL solo si está debajo. Es el mismo "mercado grande" del indicador. Quitar: A_FAVOR_4H = False.
  · Solo sale si el spread es máximo el 10 % del SL y con el lote mínimo se arriesga menos de TOPE_USD.

AVISO: medido con spread PIERDE en casi todos los mercados (15m: -0,20R de promedio; oro +0,03R). Solo demo, para aprender.
Apagar: ACTIVO = False.
"""
import pandas as pd

import tres_en_uno as t3

ACTIVO = True                   # encendido otra vez 30-dic-2026: coincide con el cero del indicador v6.4
MERCADOS = list(t3.MERCADOS)
TFS = ["15m"]
CLAVE, ETIQUETA = "fibo_cero", "FIBO"
LADO = 4                        # velas a cada lado del giro (igual que el Fibonacci del indicador Wyckoff v6.1)
AIRE = 0.1                      # aire del SL detrás del cero, en ATR
DESDE = 250
A_FAVOR_4H = True
MANDAR_TODOS = True             # 30-dic-2026: "que me mandes el mensaje cuando aparezca un cero". Llegan todos; el que no cumple dice "Espera" y por qué
EMA_4H = 50
# Bitcoin y Ethereum: el spread real de Vantage. Los demás son aproximados.
SPREAD = {"Oro (XAU)": 0.30, "EUR/USD": 0.00015, "GBP/USD": 0.00015, "USD/JPY": 0.015, **t3.SPREAD}


def calcular(df):
    """Lista de ceros confirmados: {i, d, e, sl, tp, meta, cero}. Cada vela usa solo lo que ya se sabía en ella."""
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    atr, alto, bajo, out = t3._rma(t3._tr(h, l, c), 14), None, None, []
    for i in range(2 * LADO, len(c)):
        p, v = i - LADO, slice(i - 2 * LADO, i + 1)
        es_bajo, es_alto = l[p] == l[v].min(), h[p] == h[v].max()
        if es_bajo:
            bajo = float(l[p])
        if es_alto:
            alto = float(h[p])
        if es_bajo == es_alto or alto is None or bajo is None or i < DESDE:
            continue                                          # sin giro, o una vela que es las dos cosas a la vez
        d, cero, uno, e = (1, bajo, alto, float(c[i])) if es_bajo else (-1, alto, bajo, float(c[i]))
        sl = cero - d * AIRE * float(atr[i])
        if (e - sl) * d > 0 and (uno - e) * d > 0:
            out.append({"i": i, "d": d, "e": e, "sl": sl, "tp": uno, "meta": cero + (uno - cero) * 1.618, "cero": cero})
    return out


def pasa(nombre, s):
    """Spread de máximo el 10 % del SL y riesgo por debajo del tope del usuario."""
    return SPREAD.get(nombre, 0.0) <= t3.SPREAD_MAX * abs(s["e"] - s["sl"]) and t3._usd(nombre, s) < t3.TOPE_USD


def motivos(nombre, s):
    """Lo mismo que pasa(), pero dicho en palabras para el mensaje."""
    out = ["el spread es caro"] if SPREAD.get(nombre, 0.0) > t3.SPREAD_MAX * abs(s["e"] - s["sl"]) else []
    return out + ([f"pasa de tu límite de ${t3.TOPE_USD:g}"] if t3._usd(nombre, s) >= t3.TOPE_USD else [])


def tendencia_4h(nombre, h1):
    """1 sube, -1 baja, en cada cierre de vela de 4h (índice = la hora del cierre). Oro y forex cortan el día a las 17:00 de NY."""
    c = h1["close"] if nombre in ("Bitcoin", "Ethereum") else h1["close"].tz_convert("America/New_York")
    c = c.resample("4h", offset="0h" if nombre in ("Bitcoin", "Ethereum") else "1h").last().dropna()
    m = c.ewm(span=EMA_4H, adjust=False).mean()
    t = (c >= m).map({True: 1, False: -1})
    t.index = t.index.tz_convert("UTC") + pd.Timedelta(hours=4)
    return t.iloc[EMA_4H * 2:]


def a_favor(nombre, s, cierre, tend):
    """¿La última vela de 4h ya cerrada va para el mismo lado? Sin datos frescos avisa con error: la ronda lo reintenta."""
    t = tend[tend.index <= cierre]
    if not len(t) or cierre - t.index[-1] > pd.Timedelta(days=4):
        raise ValueError("sin tendencia de 4h")
    return int(t.iloc[-1]) == s["d"]


class Mercado:
    """Lo que pide cuatro_en_uno._ronda_tf, con las condiciones de este mercado."""
    ETIQUETA, texto = ETIQUETA, staticmethod(lambda *a: texto(*a))

    def __init__(self, nombre, velas=None):
        self.nombre, self.velas = nombre, velas

    def todos(self, df):
        """Todos los ceros nuevos, cada uno con los motivos para esperar. Que falten las 4 horas no frena el aviso: lo dice."""
        out = [s for s in calcular(df) if s["i"] >= len(df) - 8]
        t = None
        if out and A_FAVOR_4H:
            try:
                h1 = self.velas(self.nombre, "1h")
                t = tendencia_4h(self.nombre, h1) if h1 is not None and len(h1) >= 400 else None
            except Exception as e:  # noqa: BLE001
                print(f"  ! 📐 FIBO · 4 horas de {self.nombre}: {type(e).__name__}: {str(e)[:100]}", flush=True)
        for s in out:
            s["espera"] = motivos(self.nombre, s)
            if A_FAVOR_4H:
                try:
                    if not a_favor(self.nombre, s, df.index[s["i"]] + pd.Timedelta(minutes=15), t if t is not None else pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC"))):
                        s["espera"].insert(0, "4 horas va al revés")
                except ValueError:
                    s["espera"].insert(0, "no pude leer 4 horas")
        return out

    def calcular(self, df):
        if MANDAR_TODOS:
            return self.todos(df)
        out = [s for s in calcular(df) if pasa(self.nombre, s) and s["i"] >= len(df) - 8]      # las viejas no se mandan
        if not A_FAVOR_4H or not out:
            return out
        h1 = self.velas(self.nombre, "1h")                    # solo se piden cuando hay un cero nuevo
        if h1 is None or len(h1) < 400:
            raise ValueError("sin velas de 1h para la tendencia de 4h")
        t = tendencia_4h(self.nombre, h1)
        return [s for s in out if a_favor(self.nombre, s, df.index[s["i"]] + pd.Timedelta(minutes=15), t)]


def texto(nombre, tf, s, ts, fmt=str):
    """Mensaje corto. La hora es la que muestra TradingView (cuando abre la vela)."""
    gana = abs(s["tp"] - s["e"]) / abs(s["e"] - s["sl"])
    espera, lado = s.get("espera") or [], "BUY" if s["d"] == 1 else "SELL"
    return (f"{('🟨 CERO ' if espera else '🟩 ' if s['d'] == 1 else '🟥 ') + lado} · {nombre.split(' (')[0]} {tf.upper()}\n"
            f"Entrada {fmt(s['e'])} · vela {ts.tz_convert('America/Bogota'):%H:%M}\n🎯 TP {fmt(s['tp'])} (nivel 1)\n"
            f"🛑 SL {fmt(s['sl'])} (detrás del cero {fmt(s['cero'])})\nMeta larga 1.618: {fmt(s['meta'])}\n"
            f"👉 Arriesgas ${t3._usd(nombre, s):.2f} con {t3.LOTE_MIN:g} · por cada $1 buscas ${gana:.1f}\n"
            f"{'✋ ESPERA: ' + ' · '.join(espera) + chr(10) if espera else '✅ 4 horas a favor' + chr(10) if A_FAVOR_4H else ''}🧪 Solo demo")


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
    return (f"✅ FIBO ACTIVO · {', '.join(m.split(' (')[0] for m in MERCADOS)}\nTe aviso cada cero del Fibonacci en "
            f"{' y '.join(x.upper() for x in TFS)}, 4 velas después del giro{', solo a favor de 4 horas' if A_FAVOR_4H and not MANDAR_TODOS else ''}.\n{'🟩🟥 = cumple todo · 🟨 = espera, y te digo por qué' + chr(10) if MANDAR_TODOS else ''}🧪 Solo demo: todavía no hay prueba de que gane")
