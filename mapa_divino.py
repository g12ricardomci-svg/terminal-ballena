"""🔱 MAPA DIVINO en la jefa (pedido del usuario, 20-dic-2026): "lo montes a la jefa al bot y que me envíe mensajes
al Telegram". Sin test previo, a pedido del usuario ("no lo testees").

Es el indicador tradingview/mapa_divino.pine (= Mapa Institucional v7.0, modo "Confluencia (mapa completo)", todos
los inputs por defecto). La lógica NO se reescribe aquí: se usa el port fiel vela a vela que ya existe en
investigacion/confluencia_v7/codigo/v7.py (pasó el E0: port A = port B y 10/10 pruebas de truncado).

Qué manda a Telegram (solo velas CERRADAS, sin repintar):
  🔱 entrada BUY/SELL con puntos x/5, entrada, SL, TP1-TP3 y lo que está en juego con 0,01 lote
  🎯 TP1 / TP2 tocados · ✅ TP3 · 🛑 SL (el seguimiento del propio indicador: velas del gráfico, sin spread)

AVISO: herramienta visual NO validada con dinero (el E1 aún no se ha hecho). Lote mínimo.
Para apagarlo: ACTIVO = False (no se borra nada). Mercados y temporalidades: MERCADOS / TFS.
"""
import importlib.util
import os

import numpy as np
import pandas as pd

ACTIVO = True
# Por defecto los 4 del escáner del Pine; la jefa le pasa sus 12 mercados ("en todos los mercados que uso", 20-dic)
MERCADOS = ["Bitcoin", "Oro (XAU)", "Ethereum", "EUR/USD"]
TFS = ["5m", "15m", "1h"]                # 20-dic: "en 5M, 15M y una hora". Mayor (auto del Pine): 5m -> 1H, 15m/1H -> 4H
TF_MIN = {"5m": 5, "15m": 15, "1h": 60}
HTF_MIN = {"5m": 60, "15m": 240, "1h": 240}
CLAVE = "mapa_divino"                    # sitio en la memoria de la jefa
ETIQUETA = "🔱 MAPA DIVINO"              # va en todos los mensajes (filtro de avisos de la jefa)

_V7 = None


def _v7():
    """Carga el port v7.0 del estudio (una sola fuente de la lógica)."""
    global _V7
    if _V7 is None:
        ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "investigacion", "confluencia_v7", "codigo",
                            "v7.py")
        spec = importlib.util.spec_from_file_location("mapa_divino_v7", ruta)
        _V7 = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_V7)
    return _V7


# ------------------------------------------------------------------ indicadores con la semántica de Pine
def _rma(x, n):
    x = np.asarray(x, float)
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    a, s = 1.0 / n, x[:n].mean()
    out[n - 1] = s
    for i in range(n, len(x)):
        s = a * x[i] + (1 - a) * s
        out[i] = s
    return out


def _ema(x, n):
    x = np.asarray(x, float)
    out = np.full(len(x), np.nan)
    ok = np.nonzero(~np.isnan(x))[0]
    if len(ok) < n:
        return out
    i0, a = ok[0], 2.0 / (n + 1)
    s = x[i0:i0 + n].mean()
    out[i0 + n - 1] = s
    for i in range(i0 + n, len(x)):
        s = a * x[i] + (1 - a) * s
        out[i] = s
    return out


def _atr(H, L, C, n=14):
    Cp = np.r_[np.nan, C[:-1]]
    tr = np.maximum(H - L, np.maximum(np.abs(H - Cp), np.abs(L - Cp)))
    tr[0] = H[0] - L[0]
    return _rma(tr, n)


def _minutos(idx):
    idx = pd.DatetimeIndex(idx)
    idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    return ((idx - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(minutes=1)).to_numpy(np.int64)


def preparar(df, h4, tf, hmin=240):
    """Velas cerradas del gráfico (df) y de la temporalidad mayor (h4, de hmin minutos) -> el V de v7.correr."""
    O, H, L, C = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    ini = _minutos(df.index)                                                # minutos UTC
    V = {"O": O, "H": H, "L": L, "C": C, "ini": ini, "fin": ini + TF_MIN[tf], "tf": TF_MIN[tf]}
    V["atr"] = _atr(H, L, C, 14)
    V["fast"] = _ema(_ema(C, 13), 8)
    V["slow"] = _ema(_ema(C, 200), 2)
    V["ema144"] = _ema(C, 144)
    vol = df["volume"].to_numpy(float) if "volume" in df else None
    if vol is not None and np.nansum(vol) > 0:                               # forex sin volumen -> na (como Pine)
        V["V"] = vol
        V["avgVol"] = pd.Series(vol).rolling(20).mean().to_numpy()
    # temporalidad mayor: close[1] > ema(close,50)[1] de la 4H anterior a la que contiene la vela (lookahead_on)
    hc = h4["close"].to_numpy(float)
    he = _ema(hc, 50)
    hini = _minutos(h4.index)
    hfin = hini + hmin
    cont = ini // hmin * hmin
    j = np.searchsorted(hfin, cont, side="right") - 1
    V["htfC"] = np.where(j >= 0, hc[np.maximum(j, 0)], np.nan)
    V["htfE"] = np.where(j >= 0, he[np.maximum(j, 0)], np.nan)
    V["htfUp"] = V["htfC"] > V["htfE"]
    return V


# ------------------------------------------------------------------ mensajes
def _f(x, fmt):
    return fmt(x) if fmt else f"{x:,.2f}"


def _riesgo(mercado, e, sl):
    try:
        import williams as wl
        return wl.linea_riesgo(mercado, e, sl)
    except Exception:
        return None


def mensaje_entrada(mercado, tf, s, fmt=None):
    d = s["dir"]
    puntos = " ".join(("✔" if c else "✖") for c in s["ck"])
    r = lambda x: abs(x - s["entry"]) / s["risk"]                            # noqa: E731
    lin = [f"{'🟩' if d > 0 else '🟥'} {ETIQUETA} · {'BUY' if d > 0 else 'SELL'} {mercado} · {tf.upper()} · "
           f"{s['score']}/5",
           f"Entrada {_f(s['entry'], fmt)} · SL {_f(s['sl'], fmt)}",
           f"TP1 {_f(s['tp1'], fmt)} ({r(s['tp1']):.1f}R {s['src'][0]}) · TP2 {_f(s['tp2'], fmt)} "
           f"({r(s['tp2']):.1f}R {s['src'][1]}) · TP3 {_f(s['tp3'], fmt)} ({r(s['tp3']):.1f}R {s['src'][2]})",
           f"Int·EMA·IA·Barr·HTF: {puntos}"]
    rl = _riesgo(mercado, s["entry"], s["sl"])
    if rl:
        lin.append(rl)
    lin.append("⚠️ Sin validar con dinero: lote mínimo.")
    return "\n".join(lin)


def mensaje_evento(mercado, op, ev, fmt=None):
    lado = "BUY" if op["dir"] > 0 else "SELL"
    cab = f"{ETIQUETA} · {lado} {mercado} · {op['tf'].upper()}"
    if ev == "sl":
        extra = f" (ya había tocado TP{op['tp_max']})" if op.get("tp_max") else ""
        return f"🛑 {cab}\nTocó el SL {_f(op['sl'], fmt)}{extra}."
    if ev == "tp3":
        return f"✅ {cab}\nLlegó al TP3 {_f(op['tp3'], fmt)}. Operación cerrada."
    k = int(ev[-1])
    return f"🎯 {cab}\nTocó el TP{k} {_f(op['tp' + str(k)], fmt)}. Sigue hacia el TP3 {_f(op['tp3'], fmt)}."


# ------------------------------------------------------------------ seguimiento (sección 9 del Pine)
def seguir(op, df):
    """Revisa las velas cerradas después de la señal. Devuelve la lista de eventos nuevos (y actualiza op)."""
    evs = []
    nuevas = df[df.index > pd.Timestamp(op["t_ult"])]
    for t, v in nuevas.iterrows():
        d = op["dir"]
        hit_sl = v["low"] <= op["sl"] if d > 0 else v["high"] >= op["sl"]
        hit = [v["high"] >= op[f"tp{k}"] if d > 0 else v["low"] <= op[f"tp{k}"] for k in (1, 2, 3)]
        op["t_ult"] = str(t)
        if hit_sl:                                     # como el Pine: el SL manda en la misma vela
            evs.append("sl")
            op["cerrada"] = True
            break
        nuevo = 3 if hit[2] else 2 if hit[1] else 1 if hit[0] else 0
        for k in range(op.get("tp_max", 0) + 1, nuevo + 1):
            evs.append(f"tp{k}")
        op["tp_max"] = max(op.get("tp_max", 0), nuevo)
        if op["tp_max"] == 3:
            op["cerrada"] = True
            break
    return evs


# ------------------------------------------------------------------ la ronda
def ronda(mem, enviar, mandar, registrar, velas, fmt=None, ahora=None, nombres=None, abierto=None):
    """Una pasada por MERCADOS x TFS. `velas(clave, tf)` devuelve velas cerradas. Devuelve mensajes enviados."""
    if not ACTIVO:
        return 0
    est = mem.d.setdefault(CLAVE, {})
    n = 0
    for mercado in (nombres or MERCADOS):
        try:
            if abierto is not None and not abierto(mercado):
                continue
            clave = registrar(mercado)
            h1 = velas(clave, "1h")
            if h1 is None or len(h1) < 300:
                continue
            h4 = h1.resample("4h", label="left", closed="left").agg(
                {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
            h4 = h4[h4.index + pd.Timedelta(hours=4) <= h1.index[-1] + pd.Timedelta(hours=1)]   # solo 4H cerradas
        except Exception as e:  # noqa: BLE001
            print(f"  ! {ETIQUETA} {mercado}: {e}", flush=True)
            continue
        for tf in TFS:
            k = f"{mercado}|{tf}"
            try:
                df = h1 if tf == "1h" else velas(clave, tf)
                if df is None or len(df) < 300:
                    continue
                op = est.get(k)
                if op and not op.get("cerrada"):                 # 1) seguir la abierta (una a la vez, como el Pine)
                    for ev in seguir(op, df):
                        enviar(mensaje_evento(mercado, op, ev, fmt), mandar)
                        n += 1
                    if not op.get("cerrada"):
                        continue
                senales, _ = _v7().correr(preparar(df, h1 if HTF_MIN[tf] == 60 else h4, tf, HTF_MIN[tf]), {"spread": 0.0}, guardar_foto=False)
                if not senales:
                    continue
                s = senales[-1]
                t_sig = df.index[s["barra"]]
                if s["barra"] != len(df) - 1:                    # 2) solo la señal de la vela que ACABA de cerrar
                    continue
                if op and op.get("t_sig") == str(t_sig):
                    continue
                est[k] = {"t_sig": str(t_sig), "t_ult": str(t_sig), "dir": s["dir"], "tf": tf, "entry": s["entry"],
                          "sl": s["sl"], "tp1": s["tp1"], "tp2": s["tp2"], "tp3": s["tp3"], "tp_max": 0,
                          "cerrada": False, "score": s["score"]}
                enviar(mensaje_entrada(mercado, tf, s, fmt), mandar)
                n += 1
            except Exception as e:  # noqa: BLE001
                print(f"  ! {ETIQUETA} {mercado} {tf}: {e}", flush=True)
    return n
