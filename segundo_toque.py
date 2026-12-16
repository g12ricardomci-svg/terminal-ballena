# 🎯 2.º TOQUE (estrategia tipo MasterYoel que el usuario operó en vivo con éxito, 15-dic-2026).
# Las MISMAS reglas que escaner_masteryoel.py y estudio_masteryoel_2toque.py, con el gatillo en velas de 3 MINUTOS
# (pedido del usuario 15-dic-2026: "que descargue de 3 min para que el gatillo sea de 3"):
#   · Tendencia: medias 30/50/100 del 4H (mezcla EMA/SMA según volatilidad), vela de 4H ANTERIOR ya cerrada.
#   · 1.er toque (compra): último bajo confirmado de 15m L1 (5 velas a cada lado) → impulso ≥ 2 ATR(15m) con alto nuevo.
#   · 2.º toque: el precio vuelve a la zona 50 %–100 % del retroceso sin cerrar bajo L1.
#   · Gatillo (3m, ≤ 20 velas = 1 hora desde que tocó la zona): vela verde cierra sobre el máximo de las 3 anteriores.
#     Solo el PRIMER gatillo de cada toque. Se cancela si una vela de 3m cierra bajo L1.
#   · Velas de 3m: cripto en KuCoin (3min) · resto en Yahoo 1m agrupado de a 3 (mismas fuentes que el estudio).
#   · SL bajo el mínimo hecho desde el toque − 0,05 ATR(15m) · TP 3R (aviso con la mitad en 2R). Venta al revés.
# Datos reales (60 días, 18 mercados, 15m + gatillo 5m, 4h a favor): TP 2R +0,11R/op · TP 3R +0,15R/op (n=1.866);
# con gatillo de 3m (30 días): +0,14R / +0,21R (n=1.273). En contra del 4h pierde (−0,12R) → solo a favor.
import time

import numpy as np
import pandas as pd

PIV, IMP, ZONA, VENTANA, TPR = 5, 2.0, 0.5, 20, 3.0
RECIENTES = 2          # la jefa mira cada 5 min: vale un gatillo en las 2 últimas velas de 3m (≤ 6 min)
_C3 = {}


def _atr(d, n=14):
    tr = pd.concat([d.high - d.low, (d.high - d.close.shift()).abs(), (d.low - d.close.shift()).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def _estado(d):
    a = _atr(d)
    w = (1.5 - (a / a.rolling(100).mean()).fillna(1)).clip(0, 1)
    m1, m2, m3 = [w * d.close.ewm(span=n, adjust=False).mean() + (1 - w) * d.close.rolling(n).mean() for n in (30, 50, 100)]
    return pd.Series(np.where((m1 > m2) & (m2 > m3), 1, np.where((m1 < m2) & (m2 < m3), -1, 0)), index=d.index)


def tendencia_4h(h1, t):
    """+1/−1/0 de la vela de 4H ANTERIOR a la que contiene t (sin mirar al futuro)."""
    d4 = h1.resample("4h", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    e = _estado(d4)
    e = e[e.index < pd.Timestamp(t).floor("4h")]          # la última vela de 4H YA cerrada (aunque la actual no exista)
    return int(e.iloc[-1]) if len(e) else 0


def _pivote(x, hi):
    """Índices de los pivotes confirmados (PIV velas a cada lado, único extremo)."""
    out = []
    for c in range(PIV, len(x) - PIV):
        w = x[c - PIV:c + PIV + 1]
        if (hi and x[c] == w.max() and (w == x[c]).sum() == 1) or (not hi and x[c] == w.min() and (w == x[c]).sum() == 1):
            out.append(c)
    return out


def armado(d15, d_, hasta):
    """El 1.er toque vigente en la dirección d_ con lo que se sabía al cierre de la vela de 15m `hasta` (índice):
    (nivel L1, extremo del impulso, zona, atr, índice de la vela de 15m que tocó la zona o None)."""
    H, Lo, C = d15.high.values[:hasta + 1], d15.low.values[:hasta + 1], d15.close.values[:hasta + 1]
    a = _atr(d15.iloc[:hasta + 1]).values
    piv = _pivote(Lo if d_ > 0 else H, d_ < 0)
    piv = [c for c in piv if c + PIV <= hasta]           # confirmado a tiempo
    if not piv:
        return None
    i1 = piv[-1]
    nivel = Lo[i1] if d_ > 0 else H[i1]
    ext, tocada = nivel, None
    for i in range(i1 + 1, hasta + 1):
        if (Lo[i] <= nivel) if d_ > 0 else (H[i] >= nivel):
            return None                                   # perdió el 1.er toque
        imp = (ext - nivel) * d_
        if imp >= IMP * a[i] and ((Lo[i] <= ext - ZONA * imp) if d_ > 0 else (H[i] >= ext + ZONA * imp)):
            tocada = i
            break
        ext = max(ext, H[i]) if d_ > 0 else min(ext, Lo[i])
    if tocada is None:
        return None
    imp = (ext - nivel) * d_
    return nivel, ext, ext - d_ * ZONA * imp, float(a[tocada]), tocada


# ⚡ DATOS AL INSTANTE (pedido del usuario 15-dic-2026: "la solución es buscar datos en vivo al momento"). Los futuros de
# Yahoo (NQ=F, ES=F, YM=F) llegan con ~10 min de atraso; el índice (^NDX, ^GSPC, ^DJI) llega al instante en horario de
# Nueva York. Se usa el futuro para la historia y el índice para los últimos minutos, corrido por la diferencia
# futuro − índice medida en los minutos que coinciden: mismos precios que el CFD de Vantage (que sigue al futuro).
# El Oro va por KuCoin (PAXG, al instante y pegado al oro spot) porque GC=F también llega con ~10 min de atraso.
AL_INSTANTE = {"NQ=F": "^NDX", "ES=F": "^GSPC", "YM=F": "^DJI"}
_C1 = {}


def _yf_1m(tk):
    import yfinance as yf
    x = yf.download(tk, interval="1m", period="2d", progress=False, auto_adjust=False, threads=False)
    if isinstance(x.columns, pd.MultiIndex):
        x.columns = x.columns.get_level_values(0)
    x = x.rename(columns=str.lower)[["open", "high", "low", "close"]].astype(float).dropna()
    x.index = pd.to_datetime(x.index, utc=True)
    return x


def unir_al_instante(fut, cash):
    """Velas de 1m del futuro + los minutos más nuevos del índice en vivo, corridos por la diferencia mediana de los
    últimos 60 minutos comunes. Devuelve (velas, diferencia) o (fut, None) si no se puede."""
    if cash is None or cash.empty or fut is None or fut.empty:
        return fut, None
    comunes = fut.index.intersection(cash.index)[-60:]
    if len(comunes) < 15:
        return fut, None
    base = float((fut.close[comunes] - cash.close[comunes]).median())
    nuevo = cash[cash.index > fut.index[-1]] + base
    if nuevo.empty:
        return fut, base
    return pd.concat([fut, nuevo]).sort_index(), base


def completar_15m(d15, m):
    """Agrega a las velas de 15m las ya CERRADAS que se pueden armar con los minutos al instante (índices)."""
    x = _C1.get(m.get("ccxt") or m.get("yf"))
    if d15 is None or x is None or x.empty:
        return d15
    q = x.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    q = q[(q.index + pd.Timedelta(minutes=15) <= x.index[-1]) & (q.index > d15.index[-1])]
    return d15 if q.empty else pd.concat([d15, q[d15.columns.intersection(q.columns)]]).sort_index()


def velas_3m(m, bd=None):
    """Velas de 3 minutos CERRADAS del mercado m (dict de MERCADOS: 'ccxt' o 'yf'). Cache hasta la próxima vela."""
    clave = m.get("ccxt") or m.get("yf")
    v = _C3.get(clave)
    if v is not None and int(time.time() // 180) == int(v[0] // 180):
        return v[1]
    d = None
    if m.get("ccxt"):
        try:
            import requests
            r = requests.get("https://api.kucoin.com/api/v1/market/candles",
                             params={"type": "3min", "symbol": m["ccxt"].replace("/", "-"),
                                     "startAt": int(time.time()) - 86400, "endAt": int(time.time())}, timeout=20).json()["data"]
            d = pd.DataFrame(r, columns=["t", "open", "close", "high", "low", "v", "a"]).drop_duplicates("t")
            d.index = pd.to_datetime(d.t.astype(int), unit="s", utc=True)
            d = d.sort_index()[["open", "high", "low", "close"]].astype(float)
        except Exception:  # noqa: BLE001
            d = None
        if (d is None or len(d) < 50) and bd is not None:
            try:
                d = bd.velas_ccxt(m["ccxt"], "3m", limite=500)
            except Exception:  # noqa: BLE001
                d = None
    if (d is None or len(d) < 50) and m.get("yf"):
        try:
            x = _yf_1m(m["yf"])
            if m["yf"] in AL_INSTANTE:
                try:
                    x, _ = unir_al_instante(x, _yf_1m(AL_INSTANTE[m["yf"]]))
                except Exception:  # noqa: BLE001
                    pass
            _C1[clave] = x
            d = x.resample("3min").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
            d = d[d.index + pd.Timedelta(minutes=3) <= x.index[-1]]   # completa: ya existe el minuto siguiente
        except Exception:  # noqa: BLE001
            d = None
    if d is None or d.empty:
        return None
    d = d[d.index + pd.Timedelta(minutes=3) <= pd.Timestamp.now(tz="UTC")]       # solo velas cerradas
    _C3[clave] = (time.time(), d)
    return d


FRESCO_MIN = 6          # en vivo: la vela del gatillo tiene que haber cerrado hace ≤ 6 min por el reloj real


def senal_ultima(d15, dg, h1, tpr=TPR, recientes=RECIENTES, ahora=None):
    """(d, sl, tp, extra) si el PRIMER gatillo del 2.º toque (velas dg de 3m) a favor del 4H cayó en las `recientes`
    últimas velas cerradas y desde entonces no tocó ni el SL ni el TP 2R; si no, None.
    ahora (en vivo): si la vela del gatillo cerró hace más de FRESCO_MIN minutos (datos atrasados), NO se avisa."""
    if d15 is None or dg is None or h1 is None or len(d15) < 120 or len(dg) < 20:
        return None
    tg = dg.index[-1]
    d_ = tendencia_4h(h1, tg)
    if d_ == 0:
        return None
    i15 = int(d15.index.searchsorted(tg, side="right")) - 1
    if i15 < 0:
        return None
    Hg, Lg, Cg, Og = dg.high.values, dg.low.values, dg.close.values, dg.open.values
    fin = len(dg) - 1
    for hasta in range(i15, max(i15 - 6, 0), -1):
        cerrada = d15.index[hasta] + pd.Timedelta(minutes=15) <= tg + pd.Timedelta(minutes=3)
        a = armado(d15, d_, hasta if cerrada else hasta - 1)          # la vela de 15m en curso aún no está cerrada
        if a is None:
            continue
        nivel, ext, zona, atr15, tocada = a
        ini = d15.index[tocada]
        lado = next((g for g in range(int(dg.index.searchsorted(ini)), fin + 1)
                     if ((Lg[g] <= zona) if d_ > 0 else (Hg[g] >= zona))), None)
        if lado is None:
            continue
        for g in range(lado, min(lado + VENTANA, fin) + 1):
            if (Cg[g] < nivel) if d_ > 0 else (Cg[g] > nivel):
                return None                               # cerró pasando el 1.er toque
            if g < 3:
                continue
            prev = Hg[g - 3:g].max() if d_ > 0 else Lg[g - 3:g].min()
            if not ((Cg[g] > prev and Cg[g] > Og[g]) if d_ > 0 else (Cg[g] < prev and Cg[g] < Og[g])):
                continue
            if fin - g >= recientes:
                return None                               # el primer gatillo ya pasó: no se persigue
            if ahora is not None and dg.index[g] + pd.Timedelta(minutes=3) < pd.Timestamp(ahora) - pd.Timedelta(minutes=FRESCO_MIN):
                return None                               # datos atrasados (ej. Yahoo en índices): nunca un aviso tardío
            extremo = Lg[lado:g + 1].min() if d_ > 0 else Hg[lado:g + 1].max()
            sl = extremo - d_ * 0.05 * atr15
            e = float(Cg[g])
            R = (e - sl) * d_
            if R <= 0:
                return None
            tp2 = e + d_ * 2 * R
            for j in range(g + 1, fin + 1):              # desde el gatillo no puede haber tocado el SL ni el 2R
                if ((Lg[j] <= sl) or (Hg[j] >= tp2)) if d_ > 0 else ((Hg[j] >= sl) or (Lg[j] <= tp2)):
                    return None
            return d_, float(sl), float(e + d_ * tpr * R), dict(
                nivel=float(nivel), ext=float(ext), zona=float(zona), tp2=float(tp2), e=e,
                t_gatillo=str(dg.index[g]), segundo_toque=True)
        return None
    return None
