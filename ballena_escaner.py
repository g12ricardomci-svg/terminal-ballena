# -*- coding: utf-8 -*-
"""
🐋🔬 BALLENA ESCÁNER en el bot (pedido del usuario, 10-dic-2026): lo MISMO que el indicador de TradingView
"🐋 Ballena Escáner" (tradingview/crt_naturaleza.pine), para que llegue a Telegram sin crear alertas.
  - medir_tv(df): los medidores con las mismas fórmulas del indicador (ventana 256, lo "normal" = 200 velas):
      Hurst por varianza agregada (2..32) menos el del azar (0,466) · Variance Ratio q=4 · autocorrelación (199 pares)
      · eficiencia 20 contra su promedio de 200 · entropía de permutación (198 ventanas) · volatilidad ATR14/promedio
      · RÉGIMEN: HMM de 2 estados filtrado hacia adelante (calma 0,7σ / pánico 2,2σ).
  - modo / votos de rebote (3-4 🔄 REBOTE · 2 ⚖️ MIXTO · 0-1 📈 TENDENCIA) y el consejo (qué hacer).
  - ronda_panico: aviso cuando un mercado ENTRA en pánico (≥70 %) o vuelve a la calma (<50 %, con histéresis).
OJO: en el examen con precios reales ningún medidor mejoró al CRT: describe el mercado, no es una señal.
"""
import math

import numpy as np
import pandas as pd

import escaner_naturaleza as en

N_ESC = 256
N_BASE = 200
P_PANICO = 0.70
P_CALMA = 0.50            # histéresis: para decir "volvió la calma" tiene que bajar de 50 %
HURST_AZAR = {256: 0.466, 512: 0.484}


def _var(x):
    x = np.asarray(x, float)
    return float(x.var()) if len(x) else float("nan")


def panico_serie(ret, n=N_ESC):
    """Probabilidad de pánico vela a vela (HMM filtrado, solo pasado), igual que el indicador."""
    r = pd.Series(ret, dtype=float)
    sig = r.rolling(n).var(ddof=0).pow(0.5).to_numpy()
    p, out = 0.1, np.full(len(r), np.nan)
    rv = r.to_numpy()
    for i in range(len(rv)):
        s = sig[i]
        if not (s > 0) or np.isnan(rv[i]):
            continue
        s1, s2 = 0.7 * s, 2.2 * s
        prior = p * 0.97 + (1 - p) * 0.01
        l1 = math.exp(-rv[i] ** 2 / (2 * s1 * s1)) / s1
        l2 = math.exp(-rv[i] ** 2 / (2 * s2 * s2)) / s2
        den = prior * l2 + (1 - prior) * l1
        p = prior * l2 / den if den > 0 else p
        out[i] = p
    return out


def medir_tv(df, n=N_ESC, base=N_BASE):
    """Medidores del indicador sobre velas YA cerradas (la última fila es la última vela cerrada)."""
    c = df.close.to_numpy(float)
    if len(c) < n + base + 40:
        return None
    ret = np.diff(np.log(c))
    v1 = _var(ret[-n:])
    if not v1 > 0:
        return None
    rs = pd.Series(ret)
    y = {q: math.log(_var(rs.rolling(q).sum().to_numpy()[-n:]) / (q * v1)) for q in (2, 4, 8, 16, 32)}
    pend = (-2 * y[2] - y[4] + y[16] + 2 * y[32]) / (10 * math.log(2))
    cs = pd.Series(c)
    er = ((cs - cs.shift(20)).abs() / cs.diff().abs().rolling(20).sum()).to_numpy()
    h, l = df.high.to_numpy(float), df.low.to_numpy(float)
    tr = np.maximum(h[1:] - l[1:], np.maximum(np.abs(h[1:] - c[:-1]), np.abs(l[1:] - c[:-1])))
    atr = pd.Series(tr).rolling(14).mean()
    vol = float(atr.iloc[-1] / atr.rolling(base).mean().iloc[-1])
    pp = panico_serie(ret, n)
    atr_w = pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean()   # ATR de Wilder = ta.atr(14) de TradingView
    ema = cs.ewm(span=50, adjust=False).mean()
    m50, m50_10 = float(ema.iloc[-1]), float(ema.iloc[-11])
    dir_t = 1 if c[-1] > m50 and m50 >= m50_10 else (-1 if c[-1] < m50 and m50 <= m50_10 else 0)
    return {"hurst": 0.5 + 0.5 * pend - HURST_AZAR.get(n, 0.466), "vr": math.exp(y[4]), "ac": en.autocorr(ret[-200:]),
            "er": float(er[-1]), "er_med": float(np.nanmean(er[-base:])), "ent": en.entropia(ret[-200:]),
            "vol": vol, "panico": float(pp[-1]), "panico_ant": float(pp[-2]),
            "media50": m50, "dir_t": dir_t, "dist_m": float((c[-1] - m50) / atr_w.iloc[-1]) if atr_w.iloc[-1] > 0 else 0.0,
            "close": float(c[-1]), "atr": float(atr_w.iloc[-1]), "max50": float(h[-50:].max()), "min50": float(l[-50:].min()),
            "max20": float(h[-20:].max()), "min20": float(l[-20:].min()),
            # 📏 TECHO / PISO DEL ATR: media 50 ± K ATR, K = percentil 95 de la distancia a la media (últimas 500 velas)
            **_techo(cs, ema, atr_w),
            # 🔁 VELA DE GIRO de la última vela cerrada: barre el extremo de la anterior y cierra de vuelta
            "giro_up": bool(l[-1] < l[-2] and c[-1] > l[-2]), "giro_dn": bool(h[-1] > h[-2] and c[-1] < h[-2])}


PCT_ATR = 95


def _techo(cs, ema, atr_w, n=500, pct=PCT_ATR):
    """Hasta dónde suele estirarse el precio (igual que el indicador): K = percentil de |close − media50| / ATR."""
    a = atr_w.to_numpy()                                  # el ATR tiene una vela menos: se alinea por el final
    c, e = cs.to_numpy()[-len(a):], ema.to_numpy()[-len(a):]
    dm = np.abs(c - e) / np.where(a > 0, a, np.nan)
    k = float(np.nanpercentile(dm[-n:], pct)) if np.isfinite(dm[-n:]).any() else float("nan")
    m, at = float(ema.iloc[-1]), float(atr_w.iloc[-1])
    return {"k_atr": k, "techo": m + k * at, "piso": m - k * at}


def votos(x):
    return int(x["hurst"] < 0) + int(x["vr"] < 1) + int(x["ac"] < 0) + int(x["er"] < x["er_med"])


def _corta(v):
    return max(-1.0, min(1.0, v))


def puntos(x):
    """PASO 1 (pedido del usuario, 10-dic-2026): cada medidor a la misma escala, −100 rebote … +100 tendencia.
    ±100 = 2 veces lo que se mueve en un paseo al azar de 256 velas (Hurst 0,075 · VR 0,114 · autocorr 0,069 ·
    eficiencia/normal 0,72), igual que el indicador de TradingView."""
    return {"hurst": 100 * _corta(x["hurst"] / 0.15), "vr": 100 * _corta((x["vr"] - 1) / 0.23),
            "ac": 100 * _corta(x["ac"] / 0.14), "er": 100 * _corta((x["er"] / x["er_med"] - 1) / 1.45)}


def indice(x):
    """PASO 3: el promedio de los 4 medidores de carácter (−100..+100)."""
    return sum(puntos(x).values()) / 4


def confianza(x):
    i = abs(indice(x))
    return min(2, (2 if i >= 40 else 1 if i >= 20 else 0) + (1 if x["ent"] < 0.987 else 0))


def riesgo(x):
    return 2 if x["panico"] >= P_PANICO or x["vol"] > 1.5 else (1 if x["vol"] < 0.7 else 0)


def modo(x):
    i = indice(x)
    return 1 if i <= -20 else (-1 if i >= 20 else 2)


def modo_txt(x):
    i = indice(x)
    return ("🔄 REBOTE FUERTE" if i <= -40 else "🔄 REBOTE" if i <= -20 else "📈 TENDENCIA FUERTE" if i >= 40
            else "📈 TENDENCIA" if i >= 20 else "⚖️ MIXTO")


MODO_TXT = {1: "🔄 REBOTE", -1: "📈 TENDENCIA", 2: "⚖️ MIXTO"}
CONF_TXT = {2: "🟢 ALTA", 1: "🟡 MEDIA", 0: "⚪ BAJA"}
RIES_TXT = {2: "🔴 ALTO", 1: "🟡 COMPRIMIDO", 0: "🟢 NORMAL"}


def consejo(m, d, pan):
    if pan:
        return "😰 Régimen de PÁNICO: el riesgo manda. Si operas, lote mínimo y SL más amplio; mejor esperar la calma."
    if d == 0:
        return "⏳ Sin rango CRT activo. " + ("Naturaleza en TENDENCIA: es terreno del ⭐ COMBO." if m == -1 else "Espera.")
    return {1: "🔄 La naturaleza REBOTA y el CRT busca reversión: van de acuerdo. Lote mínimo.",
            -1: "📈 La naturaleza SIGUE TENDENCIA: el CRT va contra la corriente. Mejor no entrar; si entras, lote mínimo.",
            2: "⚖️ Naturaleza MIXTA: solo si la vela ↩ es clara, lote mínimo."}[m]


TEND_TXT = {1: "▲ ALCISTA", -1: "▼ BAJISTA", 0: "↔ LATERAL"}


def direccion(x):
    """Hacia dónde va la tendencia y, en modo rebote, hacia dónde sería el rebote (vuelta a la media 50)."""
    m, dt, dm = modo(x), x.get("dir_t", 0), x.get("dist_m", 0.0)
    mt = f"{x.get('media50', float('nan')):.5g}"
    if m == 1:
        return ("🔄 pegado a la media: rebota en ambos lados" if abs(dm) < 0.5 else
                f"🔄 arriba de la media → rebote ▼ hacia {mt}" if dm > 0 else f"🔄 abajo de la media → rebote ▲ hacia {mt}")
    if m == -1:
        return {1: "📈 sigue ▲ SUBIENDO", -1: "📉 sigue ▼ BAJANDO", 0: "↔ sin rumbo claro"}[dt]
    return f"⚖️ tendencia {TEND_TXT[dt]}, sin fuerza clara"


def hasta(x):
    """🎯 HASTA DÓNDE: zona probable del movimiento (estimación con la media 50, el ATR y los extremos recientes)."""
    if "close" not in x or not x.get("atr", 0) > 0:
        return ""
    f = lambda v: f"{v:.5g}"
    c, a, m, dt, dm = x["close"], x["atr"], modo(x), x.get("dir_t", 0), x.get("dist_m", 0.0)
    if m == 1:
        if abs(dm) < 0.5:
            return f"🎯 Hasta dónde: rebota dentro de {f(c - a)} – {f(c + a)} (±1 ATR alrededor de la media)"
        return f"🎯 Hasta dónde: la media 50 en {f(x['media50'])} (a {abs(dm):.1f} ATR)"
    if m == -1 and dt != 0:
        ext = x["max50"] if dt > 0 else x["min50"]
        z1 = ext if (ext - c) * dt > 0.3 * a else c + dt * 2 * a
        z2 = max(z1, c + 2 * a) + a if dt > 0 else min(z1, c - 2 * a) - a
        nom = ("máximo" if dt > 0 else "mínimo") + " reciente" if z1 == ext else "+2 ATR" if dt > 0 else "−2 ATR"
        return f"🎯 Hasta dónde: 1ª zona {f(z1)} ({nom}) · 2ª zona {f(z2)}"
    return f"🎯 Hasta dónde: sin rumbo, se mueve entre {f(x['min20'])} y {f(x['max20'])} (20 velas)"


def texto(x, d=0, multi=""):
    """Bloque del escáner para el mensaje (d = dirección del CRT, 0 si no hay): todo resumido en el índice."""
    m, pan, p = modo(x), x["panico"] >= P_PANICO, puntos(x)
    return (f"🧠 Escáner: {modo_txt(x)} (índice {indice(x):+.0f}) · confianza {CONF_TXT[confianza(x)]} · "
            f"riesgo {RIES_TXT[riesgo(x)]}\n"
            f"➡️ {TEND_TXT[x.get('dir_t', 0)]} · {direccion(x)}\n"
            + (f"{hasta(x)}\n" if hasta(x) else "")
            + (f"{multi}\n" if multi else "")
            + f"   Hurst {p['hurst']:+.0f} · VR {p['vr']:+.0f} · autocorr {p['ac']:+.0f} · eficiencia {p['er']:+.0f} · "
            f"entropía {x['ent']:.3f} · vol ×{x['vol']:.2f} · pánico {100 * x['panico']:.0f}%\n"
            f"🧭 {consejo(m, d, pan)}")


def mov_txt(x):
    """Hacia dónde fue el movimiento brusco (distancia a la media 50 en ATR)."""
    dm = x.get("dist_m", 0.0)
    return "▼ el precio CAE con fuerza" if dm <= -1 else "▲ el precio SUBE con fuerza" if dm >= 1 else "↕️ sacudidas fuertes en ambos sentidos"


def aviso_panico(x, entra, nombre="", multi=""):
    """Mensaje claro de pánico / calma: qué pasa y QUÉ HACER, paso a paso."""
    pp = 100 * x["panico"]
    if entra:
        return (f"😰 Entró el PÁNICO (prob. {pp:.0f}%)\n"
                f"📍 Qué pasa: las velas se volvieron mucho más grandes de lo normal · {mov_txt(x)}.\n"
                f"🧭 QUÉ HACER:\n"
                f"1️⃣ No abras operaciones nuevas en {nombre or 'este mercado'} por ahora.\n"
                f"2️⃣ Si ya tienes una abierta: no le sumes lotes ni alejes el SL. Si va ganando, asegura "
                f"(SL a la entrada o cierra la mitad).\n"
                f"3️⃣ Espera el aviso 😌 VOLVIÓ LA CALMA para operar normal otra vez.\n"
                f"⚠️ Si igual entras: lote mínimo y SL más amplio (las velas son más grandes).\n"
                f"🧠 {modo_txt(x)} (índice {indice(x):+.0f}) · ➡️ {direccion(x)}" + (f"\n{hasta(x)}" if hasta(x) else "")
                + (f"\n{multi}" if multi else ""))
    return (f"😌 Volvió la CALMA (prob. de pánico {pp:.0f}%)\n"
            f"🧭 QUÉ HACER: ya puedes operar normal con tus señales (⭐ COMBO), con tu lote de siempre.\n"
            f"🧠 {modo_txt(x)} (índice {indice(x):+.0f}) · ➡️ {direccion(x)}" + (f"\n{hasta(x)}" if hasta(x) else "")
                + (f"\n{multi}" if multi else ""))


# ─────────── 🕐 VARIAS TEMPORALIDADES: la misma lectura en 15m, 1H y 4H (se adapta a cada una)
TF_NOM = {"5m": "5m", "15m": "15m", "1h": "1H", "4h": "4H", "1d": "D"}


def a_4h(df):
    """Velas de 4H armadas con las de 1H (solo velas de 4H ya cerradas)."""
    if df is None or df.empty:
        return None
    g = df.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    if len(g) and df.index[-1] + pd.Timedelta(hours=1) < g.index[-1] + pd.Timedelta(hours=4):
        g = g.iloc[:-1]                               # la de 4H en curso todavía no cerró
    return g


def mini(x):
    """Lectura corta de una temporalidad, con hacia dónde y hasta dónde: 🔄 −32 rebote ▼ hasta 2650 (+😰 si hay pánico)."""
    if not x:
        return "— (pocas velas)"
    i, dt, f = indice(x), x.get("dir_t", 0), (lambda v: f"{v:.5g}")
    c, a, dm = x.get("close"), x.get("atr", 0), x.get("dist_m", 0.0)
    pan = " 😰" if x["panico"] >= P_PANICO else ""
    if c is None or not a > 0:
        return ("🔄" if i <= -20 else "📈" if i >= 20 else "⚖️") + f" {i:+.0f}" + pan
    if i <= -20:
        r = (f"rebota entre {f(c - a)} y {f(c + a)}" if abs(dm) < 0.5 else
             f"rebote {'▼' if dm > 0 else '▲'} hasta {f(x['media50'])}")
        return f"🔄 {i:+.0f} {r}{pan}"
    if i >= 20 and dt != 0:
        ext = x["max50"] if dt > 0 else x["min50"]
        z = ext if (ext - c) * dt > 0.3 * a else c + dt * 2 * a
        return f"{'📈' if dt > 0 else '📉'} {i:+.0f} sigue {'▲' if dt > 0 else '▼'} hasta {f(z)}{pan}"
    return f"⚖️ {i:+.0f} {TEND_TXT[dt][0]} sin fuerza · entre {f(x['min20'])} y {f(x['max20'])}{pan}"


def multi_tf(dfs):
    """🕐 Línea con la lectura de cada temporalidad y si están de acuerdo. dfs = {"15m": df, "1h": df, "4h": df}."""
    xs = {}
    for tf, df in dfs.items():
        try:
            xs[tf] = medir_tv(df) if df is not None else None
        except Exception:  # noqa: BLE001
            xs[tf] = None
    ok = [x for x in xs.values() if x]
    if not ok:
        return ""
    modos = [modo(x) for x in ok]
    acuerdo = ("✅ todas dicen REBOTE" if all(m == 1 for m in modos) else "✅ todas dicen TENDENCIA" if all(m == -1 for m in modos)
               else "⚠️ no están de acuerdo: más cuidado")
    return "🕐 Por temporalidad:\n" + "\n".join(f"   {TF_NOM.get(tf, tf)}: {mini(x)}" for tf, x in xs.items()) + f"\n   → {acuerdo}"


def ronda_panico(mem, enviar, mandar=True, ahora=None, registrar=None, nombres=(), mercados=None, tf="1h"):
    """😰 Aviso cuando un mercado entra en pánico o vuelve a la calma (al cierre de cada vela de 1H)."""
    import ballena_dorada as bd
    est = mem.d.setdefault("escaner_panico", {})
    ult = mem.d.setdefault("escaner_ult", {})
    n_env = 0
    for nombre in nombres:
        if nombre not in mercados or not bd.mercado_abierto(mercados[nombre][3], ahora):
            continue
        try:
            df = bd.solo_cerradas(bd.historial(registrar(nombre), tf), tf, ahora)
            if df is None or len(df) < N_ESC + N_BASE + 40 or ult.get(nombre) == str(df.index[-1]):
                continue
            ult[nombre] = str(df.index[-1])
            x = medir_tv(df)
            if not x:
                continue
            if nombre not in est:                     # primera vez: solo anota el estado, sin avisar
                est[nombre] = x["panico"] >= P_PANICO
                mem.guardar()
                continue
            antes = est[nombre]
            ahora_pan = x["panico"] >= P_PANICO if not antes else x["panico"] >= P_CALMA
            if ahora_pan != antes:
                est[nombre] = ahora_pan
                try:
                    d15 = bd.solo_cerradas(bd.historial(registrar(nombre), "15m"), "15m", ahora)
                except Exception:  # noqa: BLE001
                    d15 = None
                multi = multi_tf({"15m": d15, "1h": df, "4h": a_4h(df)})
                enviar(f"🐋🔬 BALLENA ESCÁNER · {nombre.upper()} ({tf})\n" + aviso_panico(x, ahora_pan, nombre, multi), mandar)
                n_env += 1
            mem.guardar()
        except Exception as ex:  # noqa: BLE001
            print(f"  ! 🔬 Escáner {nombre}: {ex}", flush=True)
    return n_env


# ─────────── 🟢 LECTURAS DE CONFIANZA ALTA (pedido del usuario, 10-dic-2026)
# En TODOS los mercados y en 5m, 15m y 1H: avisa SOLO cuando la confianza es 🟢 ALTA y los votos son claros
# (3/4 o 4/4 de rebote · 1/4 o 0/4 = tendencia) y el índice dice lo mismo. Un aviso por episodio, con espera mínima.
TF_LECTURAS = ("5m", "15m", "1h")   # 5m vuelto a poner a pedido del usuario (10-dic-2026)
ESPERA_VELAS = 24          # mínimo de velas entre dos avisos del mismo mercado y temporalidad
CONF_MIN = 2               # pedido del usuario (10-dic-2026): SOLO confianza 🟢 ALTA (1 = también MEDIA)
SOLO_RIESGO_VERDE = True   # pedido del usuario (10-dic-2026): solo avisar con riesgo 🟢 NORMAL (sin pánico ni vol. rara)


def lectura_clara(x):
    """1 = rebote claro · -1 = tendencia clara · 0 = no avisar."""
    if not x or confianza(x) < CONF_MIN or (SOLO_RIESGO_VERDE and riesgo(x) != 0):
        return 0
    v, m = votos(x), modo(x)
    if v >= 3 and m == 1:
        return 1
    if v <= 1 and m == -1 and x.get("dir_t", 0) != 0:
        return -1
    return 0


def que_hacer_lectura(x, lado):
    if x["panico"] >= P_PANICO:
        return "😰 Hay PÁNICO: mejor esperar; si entras, lote mínimo y SL más amplio."
    if lado == 1:
        dm = x.get("dist_m", 0.0)
        if abs(dm) < 0.5:
            return "🔄 Pegado a la media: espera que se aleje y entra a favor del regreso. Lote mínimo."
        return (f"🔄 Busca entrar {'en VENTA ▼' if dm > 0 else 'en COMPRA ▲'} con una vela de giro (que cierre de vuelta). "
                f"SL detrás del último extremo · TP en la media 50 ({x['media50']:.5g}). Lote mínimo.")
    return (f"📈 Busca entrar {'en COMPRA ▲' if x['dir_t'] > 0 else 'en VENTA ▼'} a favor de la tendencia, en un retroceso "
            "(no persigas la vela grande). SL detrás del último retroceso · TP en la 1ª zona. Lote mínimo.")


def _px(v):
    v = float(v)
    return f"{v:,.2f}" if abs(v) >= 100 else (f"{v:.3f}" if abs(v) >= 10 else f"{v:.5f}")


def plan_lectura(x, lado):
    """📍 Entrada, SL y TP del aviso. Rebote: TP = media 50 · tendencia: TP = 1ª zona (TP2 = 2ª zona).
    SL detrás del extremo de las últimas 20 velas (+0,1 ATR), entre 1 y 3 ATR. None si no hay lado claro."""
    c, a = x.get("close"), x.get("atr", 0)
    if c is None or not a > 0:
        return None
    if lado == 1:
        dm = x.get("dist_m", 0.0)
        if abs(dm) < 0.5:
            return None                                   # pegado a la media: no hay lado
        d = -1 if dm > 0 else 1
        tp, tp2 = x["media50"], None
    else:
        d = x.get("dir_t", 0)
        if d == 0:
            return None
        ext = x["max50"] if d > 0 else x["min50"]
        tp = ext if (ext - c) * d > 0.3 * a else c + d * 2 * a
        tp2 = max(tp, c + 2 * a) + a if d > 0 else min(tp, c - 2 * a) - a
        lim = x.get("techo") if d > 0 else x.get("piso")
        if lim is not None and lim == lim:                # 🏁 límite de la tendencia (techo/piso del ATR)
            if (lim - c) * d < 1.0 * a:
                return None                               # sin recorrido: ya está cerca del techo, no perseguir
            tp2 = lim if (lim - tp) * d > 0 else None
            tp = tp if (lim - tp) * d > 0 else lim
    ext_sl = x["min20"] if d > 0 else x["max20"]
    riesgo_ = min(max(abs(c - ext_sl) + 0.1 * a, 1.0 * a), 3.0 * a)
    sl = c - d * riesgo_
    lim = (x.get("techo") if d > 0 else x.get("piso")) if lado == -1 else None
    return {"dir": d, "entrada": c, "sl": sl, "tp": tp, "tp2": tp2, "rr": abs(tp - c) / riesgo_,
            "limite": lim if lim is not None and lim == lim else None}


def plan_txt(p):
    if not p:
        return "📍 Sin entrada todavía: el precio está pegado a la media; espera que se aleje."
    c = p["entrada"]
    pct = lambda v: f"{(v / c - 1) * 100:+.2f}%"
    t = (f"📍 {'🟢 COMPRA ▲' if p['dir'] > 0 else '🔴 VENTA ▼'}\n"
         f"   Entrada {_px(c)}\n"
         f"   🛑 SL {_px(p['sl'])} ({pct(p['sl'])})\n"
         f"   ✅ TP {_px(p['tp'])} ({pct(p['tp'])}) · R:R 1:{p['rr']:.1f}")
    if p.get("tp2") is not None:
        t += f"\n   ✅ TP2 {_px(p['tp2'])} ({pct(p['tp2'])})"
    if p["rr"] < 1:
        t += "\n   ⚠️ El TP queda más cerca que el SL: mejor esperar un precio mejor."
    return t


def medir_como_tv(df):
    """📐 EXACTAMENTE como el indicador de TradingView (pedido del usuario, 10-dic-2026): el escáner, la media 50, el ATR,
    los extremos y el techo/piso se miden con la vela ANTERIOR ya cerrada (en Pine: valor[1] con lookahead_on), y el
    precio de entrada y la vela de giro con la vela que ACABA de cerrar."""
    if df is None or len(df) < N_ESC + N_BASE + 42:
        return None
    x = medir_tv(df.iloc[:-1])
    if not x:
        return None
    h, l, c = df.high.to_numpy(float), df.low.to_numpy(float), df.close.to_numpy(float)
    x = dict(x, close=float(c[-1]), giro_up=bool(l[-1] < l[-2] and c[-1] > l[-2]),
             giro_dn=bool(h[-1] > h[-2] and c[-1] < h[-2]))
    x["dist_m"] = (x["close"] - x["media50"]) / x["atr"] if x["atr"] > 0 else 0.0
    return x


def giro(x, d):
    """🔁 ¿La última vela cerrada es una vela de giro a favor de d? (compra: barre el mínimo anterior y cierra arriba
    de él · venta: barre el máximo anterior y cierra abajo). Es el "DESDE DÓNDE": se entra al cierre de esa vela."""
    return bool(x.get("giro_up") if d > 0 else x.get("giro_dn") if d < 0 else False)


def corto(x):
    """Icono corto de una temporalidad: 🔄▲ rebote al alza · 🔄▼ · 📈▲ / 📉▼ tendencia · ⚖️ sin fuerza."""
    if not x:
        return "—"
    i, dt, dm = indice(x), x.get("dir_t", 0), x.get("dist_m", 0.0)
    if i <= -20:
        return "🔄" + ("↔" if abs(dm) < 0.5 else "▼" if dm > 0 else "▲")
    if i >= 20 and dt:
        return "📈▲" if dt > 0 else "📉▼"
    return "⚖️"


def mensaje_lectura(nombre, tf, x, lado, p, xs=None):
    """📲 Mensaje CORTO y ordenado (pedido del usuario, 10-dic-2026)."""
    c = p["entrada"]
    pct = lambda v: f"{(v / c - 1) * 100:+.2f}%"
    v, flecha = votos(x), "▲" if p["dir"] > 0 else "▼"
    t = (f"🐋 {nombre.upper()} · {TF_NOM.get(tf, tf)} · CONFIANZA {CONF_TXT[confianza(x)]}\n"
         + (f"🔄 REBOTE {flecha} · {v}/4 votos" if lado == 1 else f"📈 TENDENCIA {flecha} · {4 - v}/4 votos") + "\n"
         f"📍 {'🟢 COMPRA' if p['dir'] > 0 else '🔴 VENTA'} ahora {_px(c)} (vela de giro ✅)\n"
         f"🛑 SL {_px(p['sl'])} ({pct(p['sl'])})\n"
         f"✅ TP {_px(p['tp'])} ({pct(p['tp'])}) · R:R 1:{p['rr']:.1f}")
    if p.get("tp2") is not None:
        t += f"\n✅ TP2 {_px(p['tp2'])} ({pct(p['tp2'])})"
    if p.get("limite") is not None:
        t += f"\n🏁 Límite {_px(p['limite'])}: más allá se suele devolver (cierra o asegura)"
    if xs:
        t += "\n🕐 " + " · ".join(f"{TF_NOM.get(k, k)} {corto(y)}" for k, y in xs.items())
    if p["rr"] < 1:
        t += "\n⚠️ TP más cerca que el SL: mejor lote mínimo o esperar"
    return t + "\n⚠️ Lote mínimo (el índice aún no pasó el examen)"


CADUCA_VELAS = 96          # si en 96 velas no tocó ni TP ni SL, se cierra el seguimiento


def revisar_abierto(ab, df):
    """✅/❌ Seguimiento de un aviso enviado: mira las velas cerradas DESPUÉS del aviso, en orden.
    Toca TP → cumplido · toca SL → fallado (si una vela toca los dos, cuenta como fallado: lo prudente).
    Devuelve ("tp"|"sl"|"caduca", precio, velas) o None si sigue abierto."""
    post = df[df.index > pd.Timestamp(ab["t"])]
    d = ab["dir"]
    for i, (h, l) in enumerate(zip(post.high.to_numpy(float), post.low.to_numpy(float)), 1):
        sl_hit = l <= ab["sl"] if d > 0 else h >= ab["sl"]
        tp_hit = h >= ab["tp"] if d > 0 else l <= ab["tp"]
        if sl_hit:
            return "sl", ab["sl"], i
        if tp_hit:
            return "tp", ab["tp"], i
    if len(post) >= CADUCA_VELAS:
        return "caduca", float(post.close.iloc[-1]), len(post)
    return None


def mensaje_resultado(nombre, tf, ab, r, marcador):
    res, px, n = r
    pct = (px / ab["entrada"] - 1) * 100 * ab["dir"]
    lado = "COMPRA" if ab["dir"] > 0 else "VENTA"
    cab = {"tp": "✅ SE CUMPLIÓ", "sl": "❌ FALLÓ", "caduca": "⏳ SIN RESULTADO"}[res]
    det = {"tp": f"Tocó el TP {_px(px)}", "sl": f"Tocó el SL {_px(px)}",
           "caduca": f"En {n} velas no tocó ni TP ni SL · precio {_px(px)}"}[res]
    g, p_ = marcador.get("g", 0), marcador.get("p", 0)
    tasa = f" ({g / (g + p_) * 100:.0f}% aciertos)" if g + p_ else ""
    return (f"{cab} · {nombre.upper()} · {TF_NOM.get(tf, tf)}\n"
            f"📍 {lado} de {_px(ab['entrada'])} ({ab['cuando']})\n"
            f"🎯 {det} · {pct:+.2f}% en {n} velas\n"
            f"📊 Marcador del escáner: {g} ✅ · {p_} ❌{tasa}")


def ronda_lecturas(mem, enviar, mandar=True, ahora=None, registrar=None, nombres=(), mercados=None, tfs=TF_LECTURAS):
    """🟢 Avisos de lectura clara con confianza ALTA, por mercado y temporalidad (velas cerradas)."""
    import ballena_dorada as bd
    est = mem.d.setdefault("escaner_alta", {})
    n_env = 0
    for nombre in nombres:
        if nombre not in mercados or not bd.mercado_abierto(mercados[nombre][3], ahora):
            continue
        dfs = {}
        for tf in tfs:
            try:
                dfs[tf] = bd.solo_cerradas(bd.historial(registrar(nombre), tf), tf, ahora)
            except Exception as ex:  # noqa: BLE001
                print(f"  ! 🟢 Escáner {nombre} {tf}: {ex}", flush=True)
                dfs[tf] = None
        for tf in tfs:
            df = dfs[tf]
            try:
                if df is None or len(df) < N_ESC + N_BASE + 42:
                    continue
                k = f"{nombre}|{tf}"
                e = est.setdefault(k, {"ult": "", "lado": 0, "n": 0, "env": -10 ** 9})
                t = str(df.index[-1])
                if e["ult"] == t:
                    continue
                e["ult"] = t
                e["n"] += 1                               # contador de velas vistas
                ab = e.get("abierto")
                if ab:                                    # ✅/❌ ¿se cumplió o falló el último aviso?
                    r = revisar_abierto(ab, df)
                    if r:
                        mc = est.setdefault("_marcador", {"g": 0, "p": 0})
                        if r[0] == "tp":
                            mc["g"] += 1
                        elif r[0] == "sl":
                            mc["p"] += 1
                        e["abierto"] = None
                        enviar(mensaje_resultado(nombre, tf, ab, r, mc), mandar)
                        n_env += 1
                x = medir_como_tv(df)                    # las mismas velas y reglas que TradingView
                lado = lectura_clara(x)
                if lado == 0:
                    e["lado"], e["hecho"] = 0, False
                    continue
                if lado != e["lado"]:                     # empieza un episodio nuevo
                    e["lado"], e["hecho"] = lado, False
                if e.get("hecho"):                        # ya se avisó en este episodio
                    continue
                p = plan_lectura(x, lado)
                # 📍 DESDE DÓNDE: solo se avisa al cierre de una VELA DE GIRO a favor (y con espera mínima)
                # espera mínima contada con las velas reales del gráfico (como bar_index en TradingView)
                desde = int((df.index > pd.Timestamp(e["env_t"])).sum()) if e.get("env_t") else 10 ** 9
                if not p or not giro(x, p["dir"]) or desde < ESPERA_VELAS:
                    continue
                e["hecho"], e["env"], e["env_t"] = True, e["n"], str(df.index[-1])
                e["abierto"] = {"t": str(df.index[-1]), "dir": p["dir"], "entrada": p["entrada"], "sl": p["sl"],
                                "tp": p["tp"], "cuando": pd.Timestamp(df.index[-1]).strftime("%d-%b %H:%M")}
                xs = {}
                for t2 in tfs:
                    try:
                        xs[t2] = medir_como_tv(dfs[t2])
                    except Exception:  # noqa: BLE001
                        xs[t2] = None
                enviar(mensaje_lectura(nombre, tf, x, lado, p, xs), mandar)
                n_env += 1
            except Exception as ex:  # noqa: BLE001
                print(f"  ! 🟢 Escáner {nombre} {tf}: {ex}", flush=True)
        mem.guardar()
    return n_env
