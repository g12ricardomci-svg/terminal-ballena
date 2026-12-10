# -*- coding: utf-8 -*-
"""
📐 MENSAJE CRT por Telegram (pedido del usuario, 9-dic-2026). Lo mismo que dibuja "Jefa · Decision" en TradingView:
  DIRECCION: el primer RANGO ACTIVO buscando en orden H12 -> Diario -> 2 Dias (velas en hora de Nueva York:
             H12 abre 5:00 y 17:00, el dia 17:00-17:00). Rango activo = la vela anterior barrio un extremo de su vela
             madre y cerro dentro; el objetivo es el extremo opuesto de la madre.
  ACTIVACION: una vela (15m, la del grafico) barre el extremo de la anterior a favor (compra: hace minimo mas bajo y cierra por encima
             del minimo anterior) con el objetivo todavia por delante. Entrada al cierre.
  SL detras del barrido (0,1 ATR, minimo 0,2 ATR) · TP a 1:2 · y el objetivo del rango.
  Un solo mensaje por rango y despues el resultado (TP, SL o 24 horas). Temporalidad: 15m (como el grafico).
OJO: en el examen con precios reales (estudio_crt2.py) el CRT NO paso (-0,11R | -0,14R | -0,19R): es CONTEXTO,
por eso el mensaje lo dice y sugiere lote minimo. El que gano es el ⭐ COMBO.
"""
import numpy as np
import pandas as pd

import ballena_dorada as bd
import estudio_crt as ecrt

BANDA = "🟪🟪🟪🟪🟪🟪🟪🟪"
TF = "15m"                      # igual que el grafico de TradingView donde se ven las marcas ↩
HORAS_MAX = 24
BARRAS_HORA = {"5m": 12, "15m": 4, "1h": 1}


def cadena(h1):
    """Direccion, objetivo y fuente del primer rango activo (H12 -> Diario -> 2 Dias) para la ULTIMA vela."""
    for nom, horas, desf in (("H12", 12, 5), ("Diario", 24, 17), ("2 Días", 48, 17)):
        r = ecrt.rango(ecrt.velas(h1, horas, desf))
        p = r.index.searchsorted(h1.index[-1], side="right") - 1
        if p >= 2 and r.d.iloc[p] != 0:
            return int(r.d.iloc[p]), float(r.obj.iloc[p]), nom, str(r.index[p])
    return 0, np.nan, "", ""


def activacion(h1):
    """Si la ultima vela cerrada (15m) activa el CRT: (dir, entrada, sl, tp, objetivo, fuente, clave_rango)."""
    d, obj, fuente, clave = cadena(h1)
    if not d or len(h1) < 30:
        return None
    o, h, l, c = (h1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    a = float(bd.atr(h1).iloc[-1])
    manip = (l[-1] < l[-2] and c[-1] > l[-2]) if d > 0 else (h[-1] > h[-2] and c[-1] < h[-2])
    if not (manip and a > 0 and (obj - c[-1]) * d > 0):
        return None
    e = c[-1]
    riesgo = max((e - (l[-1] - 0.1 * a)) if d > 0 else ((h[-1] + 0.1 * a) - e), 0.2 * a)
    return d, e, e - d * riesgo, e + 2 * d * riesgo, obj, fuente, f"{fuente}|{clave}"


def pct(x, ref):
    return f"{100 * (x / ref - 1):+.2f}%"


ESCANER = True        # 🐋🔬 Ballena Escáner (10-dic-2026): añade la naturaleza del mercado al mensaje. Apagar: False.


def naturaleza(h1, d, tf="", d1h=None):
    """Bloque 🔬 del escáner (mismas fórmulas que el indicador de TradingView), o "" si no se puede medir."""
    if not ESCANER:
        return ""
    try:
        import ballena_escaner as be
        x = be.medir_tv(h1)
        if not x:
            return ""
        base = d1h if d1h is not None else (h1 if tf == "1h" else None)      # 🕐 15m · 1H · 4H
        dfs = {"15m": h1 if tf == "15m" else None, "1h": base, "4h": be.a_4h(base)} if tf else {}
        return be.texto(x, d, be.multi_tf({k: v for k, v in dfs.items() if v is not None}) if dfs else "")
    except Exception as ex:  # noqa: BLE001
        print(f"  ! 🔬 escáner: {ex}", flush=True)
        return ""


def texto(nombre, d, e, sl, tp, obj, fuente, tend="", tf=TF, natur=""):
    lado = "🟢 COMPRA" if d > 0 else "🔴 VENTA"
    titulo = "🐋🔬 BALLENA ESCÁNER · 📐 CRT" if ESCANER else "📐 MENSAJE CRT"
    return (f"{BANDA}\n{titulo} · {lado}\n{nombre.upper()} ({tf})\n{BANDA}\n"
            f"⚡ ACTIVACIÓN: {bd.fmt(e)} ({'barrió el mínimo y cerró arriba' if d > 0 else 'barrió el máximo y cerró abajo'})\n"
            f"🛑 SL: {bd.fmt(sl)} ({pct(sl, e)})\n"
            f"🎯 TP: {bd.fmt(tp)} (1:2, {pct(tp, e)})\n"
            f"🎯🎯 Objetivo del rango {fuente}: {bd.fmt(obj)} ({pct(obj, e)})\n"
            + (f"📈 {tend}\n" if tend else "")
            + (f"{natur}\n" if natur else "")
            + "ℹ️ CRT = contexto: no pasó el examen con precios reales. Lote mínimo (0,01).")


def tendencias(df, fuente, d5=None, d1h=None, tf=TF):
    """Como el cuadro de TradingView: 5m · 15m · 1H · 12H, y 1D / 2D solo si el rango salio ahi. EMA 50 de la vela
    ya cerrada. Al final, cuantas van a favor del rango.
    Las temporalidades grandes salen del historial de 1H (365 dias): con solo 60 dias de 15m no hay 50 velas de 1D/2D."""
    base = d1h if d1h is not None and len(d1h) > 0 else df
    if len(df) == 0:
        return []
    fin = df.index[-1] + pd.Timedelta(minutes=bd.TF_MIN.get(tf, 15))   # cierre de la ultima vela del grafico
    base = base[base.index < fin]
    marcos = [("5m", d5, 0), ("15m", df, 0), ("1H", ecrt.velas(df, 1, 0), 1), ("12H", ecrt.velas(base, 12, 5), 12)]
    if fuente != "H12":
        marcos.append(("1D", ecrt.velas(base, 24, 17), 24))
    if fuente in ("2 Días", ""):
        marcos.append(("2D", ecrt.velas(base, 48, 17), 48))
    out = []
    for nom, x, horas in marcos:
        if x is None or len(x) == 0:
            continue
        if horas:                                   # solo velas grandes YA cerradas (como [1] en TradingView)
            x = x[x.index + pd.Timedelta(hours=horas) <= fin]
        if len(x) < 55:
            continue
        cl = x.close
        out.append((nom, 1 if cl.iloc[-1] > cl.ewm(span=50, adjust=False).mean().iloc[-1] else -1))
    return out


def tend_txt(t, d):
    si = sum(1 for _n, v in t if v == d)
    return " ".join(f"{n} {'▲' if v > 0 else '▼'}" for n, v in t) + (f" · {si}/{len(t)} a favor" if t else "")


def seguir(op, h1):
    """Resultado de un CRT abierto: ('tp'|'sl'|'expira', R) o (None, None)."""
    desp = h1[h1.index > pd.Timestamp(op["t"])]
    d, e, sl, tp = op["dir"], op["entrada"], op["sl"], op["tp"]
    riesgo = abs(e - sl)
    for k, (_t, v) in enumerate(desp.iterrows(), 1):
        if (v.low <= sl) if d > 0 else (v.high >= sl):
            return "sl", -1.0
        if (v.high >= tp) if d > 0 else (v.low <= tp):
            return "tp", 2.0
        if k >= HORAS_MAX * BARRAS_HORA.get(op.get("tf", "1h"), 1):
            return "expira", d * (v.close - e) / riesgo
    return None, None


def ronda(mem, enviar, mandar=True, ahora=None, registrar=None, nombres=(), mercados=None, tf=TF):
    """Una pasada: sigue los CRT avisados y busca activaciones nuevas al cerrar cada vela (15m)."""
    est = mem.d.setdefault("crt", {})
    ult = mem.d.setdefault("crt_ult", {})
    usados = mem.d.setdefault("crt_rangos", {})
    n_env = 0
    for nombre in nombres:
        if nombre not in mercados:
            continue
        fam = mercados[nombre][3]
        if not bd.mercado_abierto(fam, ahora) and nombre not in est:
            continue
        try:
            clave_m = registrar(nombre)
            h1 = bd.solo_cerradas(bd.historial(clave_m, tf), tf, ahora)
            if h1 is None or len(h1) < 120:
                continue
            op = est.get(nombre)
            if op:
                res, r = seguir(op, h1)
                if res:
                    txt = {"tp": "✅ LLEGÓ AL TP", "sl": "🛑 TOCÓ EL SL", "expira": "⌛ 24 horas: ciérrala"}[res]
                    enviar(f"📐 CRT · {txt} · {'COMPRA' if op['dir'] > 0 else 'VENTA'} {nombre}\n"
                           f"Entrada {bd.fmt(op['entrada'])} · resultado {r:+.2f}R", mandar)
                    est.pop(nombre, None)
                    n_env += 1
                mem.guardar()
                continue
            t_ult = str(h1.index[-1])
            if ult.get(nombre) == t_ult:
                continue
            ult[nombre] = t_ult
            x = activacion(h1)
            if not x:
                continue
            d, e, sl, tp, obj, fuente, clave = x
            if usados.get(nombre) == clave:           # un solo mensaje por rango
                continue
            usados[nombre] = clave
            try:
                d5 = bd.solo_cerradas(bd.historial(clave_m, "5m"), "5m", ahora) if tf != "5m" else None
            except Exception:  # noqa: BLE001
                d5 = None
            try:
                d1h = bd.solo_cerradas(bd.historial(clave_m, "1h"), "1h", ahora) if tf != "1h" else None
            except Exception:  # noqa: BLE001
                d1h = None
            enviar(texto(nombre, d, e, sl, tp, obj, fuente, tend_txt(tendencias(h1, fuente, d5, d1h, tf), d), tf,
                         naturaleza(h1, d, tf, d1h)), mandar)
            est[nombre] = {"dir": d, "entrada": e, "sl": sl, "tp": tp, "t": t_ult, "tf": tf}
            mem.guardar()
            n_env += 1
        except Exception as ex:  # noqa: BLE001
            print(f"  ! 📐 CRT {nombre}: {ex}", flush=True)
    return n_env
