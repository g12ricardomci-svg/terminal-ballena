"""🕯 VELA MECHA en la jefa (pedido del usuario, 20-dic-2026): "Y este también móntalo a la jefa para que llegue al
Telegram y se va a llamar vela mecha" + "en todos los mercados que uso". Sin test previo (como el Mapa Divino).

Es el indicador tradingview/vela_mecha.pine (= "1D Range Pro v4.10: IFC Tape", inputs por defecto), reescrito en
Python con la misma semántica de Pine (ATR/EMA de Pine, pivotes ta.pivothigh, rango del día ANTERIOR, cierre de hace
3 días de la vela diaria). Solo velas CERRADAS.

Qué manda a Telegram (lo accionable del panel "Sesgo"; las marcas que salen casi en cada vela —cruces del 50%,
continuidad— NO se mandan para no llenar el chat):
  🔁 RE LONG / RE SHORT (vuelve a entrar al rango de ayer, régimen Rango) -> plan del indicador: entrada al cierre,
     SL, TP1 = 50% del rango de ayer, TP2 = el otro extremo. Se sigue hasta TP2 o SL.
  🧹 SWEEP L / SWEEP S (barre el mínimo/máximo de ayer y cierra dentro, régimen Rango) -> aviso con 50% y extremo.
  🚀 PB LONG / PB SHORT (primer cierre fuera del rango de ayer a favor de la tendencia 3D) -> orden limitada en ENT
     (el extremo de ayer) con SL, TP1 y TP2 del indicador.
Cada mensaje lleva la convicción 0-100 y la "Lectura" del panel.

AVISO: no validado con dinero. Lote mínimo. Apagar: ACTIVO = False (no se borra nada).
"""
import numpy as np
import pandas as pd

ACTIVO = True
TFS = ["5m", "15m", "1h"]                # 20-dic: "en 5M, 15M y una hora"
TF_MIN = {"5m": 5, "15m": 15, "1h": 60}
CLAVE = "vela_mecha"
ETIQUETA = "🕯 VELA MECHA"

# inputs por defecto del Pine
LOOKBACK_3D, SWEEP_TOL, INVAL_K, RVOL_T, VOL_LEN, ATR_LEN = 3, 0.0015, 1.75, 1.15, 20, 14
DUEL_LEN, WICK_W, EFF_W, PA_LEN, WICK_K_PA, SWING = 80, 0.5, 0.3, 6, 0.6, 5
MIN_BODY, INDEC_MAX, WICK_REJ = 0.58, 0.32, 0.55
SL_K, TP1_K, TP2_K, RANGE_EXT_K, MIN_RR, TP_MODE = 1.0, 3.2, 5.8, 0.30, 1.2, "Extensión 1D"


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
    if len(x) < n:
        return out
    a, s = 2.0 / (n + 1), x[:n].mean()
    out[n - 1] = s
    for i in range(n, len(x)):
        s = a * x[i] + (1 - a) * s
        out[i] = s
    return out


def _sum(x, n):
    return pd.Series(x).rolling(n, min_periods=1).sum().to_numpy()


def _pivotes(H, L, n):
    N = len(H)
    ph, pl = np.full(N, np.nan), np.full(N, np.nan)
    for t in range(2 * n, N):
        c = t - n
        if H[c] > H[c - n:c].max() and H[c] >= H[c + 1:t + 1].max():
            ph[t] = H[c]
        if L[c] < L[c - n:c].min() and L[c] <= L[c + 1:t + 1].min():
            pl[t] = L[c]
    return ph, pl


def _diario(h1, cripto):
    """Velas diarias desde 1H: cripto día UTC; resto día de 22:00 UTC (17:00 NY, como Vantage/TradingView)."""
    off = pd.Timedelta(0) if cripto else pd.Timedelta(hours=2)
    d = h1.copy()
    d.index = d.index + off
    D = d.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return D, off


def analizar(df, h1, cripto):
    """Calcula el indicador en todas las velas de df. Devuelve un dict con las series que usan los mensajes."""
    O, H, L, C = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    V = df["volume"].to_numpy(float) if "volume" in df else np.zeros(len(df))
    N = len(C)
    tick = max(float(np.nanmedian(np.abs(np.diff(C)))) * 1e-3, 1e-9)
    # ---- 1D: high/low/close[1] del día anterior y close[3] (lookahead_off)
    D, off = _diario(h1, cripto)
    dias = (df.index + off).floor("1D")
    pos = D.index.get_indexer(dias)                           # posición del día en curso en la serie diaria
    def col(c, k):
        arr = D[c].to_numpy(float)
        p = pos - k
        return np.where((pos >= 0) & (p >= 0), arr[np.clip(p, 0, None)], np.nan)
    h1d, l1d, c3 = col("high", 1), col("low", 1), col("close", LOOKBACK_3D)
    has = ~np.isnan(h1d) & ~np.isnan(l1d)
    mid = (h1d + l1d) / 2
    rng1d = np.maximum(h1d - l1d, tick)
    # ---- régimen
    ema_f, ema_s = _ema(C, 50), _ema(C, 200)
    vol_ma = pd.Series(V).rolling(VOL_LEN).mean().to_numpy()
    rvol = np.where((vol_ma > 0) & (V > 0), V / np.where(vol_ma > 0, vol_ma, 1), np.nan)
    Cp = np.r_[np.nan, C[:-1]]
    tr = np.maximum(H - L, np.maximum(np.abs(H - Cp), np.abs(L - Cp)))
    tr[0] = H[0] - L[0]
    atr = _rma(tr, ATR_LEN)
    ret3 = np.where(~np.isnan(c3) & (c3 > 0), (C - c3) / np.where(c3 > 0, c3, 1), 0.0)
    trend_up = (ret3 > 0.025) & (ema_f > ema_s)
    trend_dn = (ret3 < -0.025) & (ema_f < ema_s)
    is_range = ~trend_up & ~trend_dn
    vol_ok = ~np.isnan(rvol) & (rvol > 0.1)
    high_vol = vol_ok & (np.nan_to_num(rvol) >= RVOL_T)
    hl = np.maximum(H - L, tick)
    body = np.abs(C - O)
    upw = H - np.maximum(O, C)
    low_w = np.minimum(O, C) - L
    br, upr, lor = body / hl, upw / hl, low_w / hl
    cr = ((C - L) - (H - C)) / hl
    cum = np.cumsum(np.nan_to_num(V) * cr)
    d12 = cum - np.r_[np.full(12, np.nan), cum[:-12]]
    d12 = np.where(np.isnan(d12), 0.0, d12)
    # ---- regla 50% de la vela anterior (lectura de la vela cerrada)
    m50 = np.r_[np.nan, (H[:-1] + L[:-1]) / 2]
    dec_down = (C < m50) & (O >= m50)
    dec_up = (C > m50) & (O <= m50)
    dec_wick = (L < m50) & (C >= m50)
    # densidad + duelo
    bb = np.where(C > O, (C - O) / hl, 0.0); bs = np.where(C < O, (O - C) / hl, 0.0)
    dbuy = _sum(bb, DUEL_LEN) + WICK_W * _sum(lor, DUEL_LEN)
    dsell = _sum(bs, DUEL_LEN) + WICK_W * _sum(upr, DUEL_LEN)
    dtot = np.maximum(dbuy + dsell, 1e-9)
    bpts, spts = np.zeros(N), np.zeros(N)
    pend, phi, plo, pmid = 0, np.nan, np.nan, np.nan
    for t in range(2, N):
        pm = m50[t]
        if C[t] > pm and O[t] <= pm:
            bpts[t] += 1.5
        elif C[t] < pm and O[t] >= pm:
            spts[t] += 1.5
        if L[t] < pm and C[t] >= pm:
            bpts[t] += 1.0
        elif H[t] > pm and C[t] <= pm:
            spts[t] += 1.0
        if pend != 0:
            ok = (L[t] < plo or C[t] < pmid) if pend == -1 else (H[t] > phi or C[t] > pmid) if pend == 1 \
                else (H[t] > phi or C[t] >= pmid)
            if pend == -1:
                spts[t] += 2.0 if ok else 0; bpts[t] += 0 if ok else 0.5
            else:
                bpts[t] += 2.0 if ok else 0; spts[t] += 0 if ok else 0.5
            pend = 0
        cd, cu = C[t] < pm and O[t] >= pm, C[t] > pm and O[t] <= pm
        cw = not cd and not cu and L[t] < pm and C[t] >= pm
        if cd or cu or cw:
            pend, phi, plo, pmid = (-1 if cd else 1 if cu else 2), H[t], L[t], pm
    bsc, ssc = _sum(bpts, DUEL_LEN), _sum(spts, DUEL_LEN)
    tot = bsc + ssc
    effb = np.where(tot > 0, bsc / np.where(tot > 0, tot, 1) * 100, 50.0)
    effs = np.where(tot > 0, ssc / np.where(tot > 0, tot, 1) * 100, 50.0)
    buy_dom = (1 - EFF_W) * dbuy / dtot * 100 + EFF_W * effb
    sell_dom = (1 - EFF_W) * dsell / dtot * 100 + EFF_W * effs
    # ---- motor IFC
    bar_net = (C - O) / hl + WICK_K_PA * (lor - upr)
    tramo = _sum(bar_net, PA_LEN)
    ph, pl = _pivotes(H, L, SWING)
    sbias = np.zeros(N, int)
    lsh = lsl = np.nan
    b = 0
    for t in range(N):
        if not np.isnan(ph[t]):
            if not np.isnan(lsh):
                b = 1 if ph[t] > lsh else -1 if ph[t] < lsh else b
            lsh = ph[t]
        if not np.isnan(pl[t]):
            if not np.isnan(lsl):
                b = 1 if pl[t] > lsl else -1 if pl[t] < lsl else b
            lsl = pl[t]
        sbias[t] = b
    bull_rej = (low_w > 0) & (lor >= WICK_REJ) & (C >= O)
    bear_rej = (upw > 0) & (upr >= WICK_REJ) & (C <= O)
    bull_f = (C > O) & (br >= MIN_BODY) & (hl >= atr * 0.85)
    bear_f = (C < O) & (br >= MIN_BODY) & (hl >= atr * 0.85)
    indec = (br <= INDEC_MAX) | (bull_rej & bear_rej) | (~bull_f & ~bear_f & (np.abs(cr) < 0.25))
    sh = lambda x, k: np.r_[np.full(k, np.nan), x[:-k]]                          # noqa: E731
    pbull = ((sh(C, 1) > sh(O, 1)) & (sh(br, 1) >= MIN_BODY)) | ((sh(C, 2) > sh(O, 2)) & (sh(br, 2) >= MIN_BODY))
    pbear = ((sh(C, 1) < sh(O, 1)) & (sh(br, 1) >= MIN_BODY)) | ((sh(C, 2) < sh(O, 2)) & (sh(br, 2) >= MIN_BODY))
    bull_c = (C > O) & pbull & (L >= sh(L, 1) - atr * 0.25) & ((sbias >= 0) | (has & (C > h1d)))
    bear_c = (C < O) & pbear & (H <= sh(H, 1) + atr * 0.25) & ((sbias <= 0) | (has & (C < l1d)))
    up_s, dn_s = np.zeros(N, int), np.zeros(N, int)
    for t in range(N):
        for k in range(5):
            if t - k >= 0 and C[t - k] > O[t - k]:
                up_s[t] += 1
            else:
                break
        for k in range(5):
            if t - k >= 0 and C[t - k] < O[t - k]:
                dn_s[t] += 1
            else:
                break
    low_rv = vol_ok & (np.nan_to_num(rvol, nan=9) < 0.75)
    bull_ex = (up_s >= 3) & (bear_rej | low_rv)
    bear_ex = (dn_s >= 3) & (bull_rej | low_rv)
    weak_rv = vol_ok & (np.nan_to_num(rvol, nan=9) < 0.4)
    up_weak = (C > O) & ((d12 < 0) | weak_rv)
    dn_weak = (C < O) & ((d12 > 0) | weak_rv)
    # ---- eventos 1D
    sweep_h = has & (H > h1d) & (C < h1d) & (sh(H, 1) <= h1d)
    sweep_l = has & (L < l1d) & (C > l1d) & (sh(L, 1) >= l1d)
    re_h = has & (C < h1d) & (sh(C, 1) > h1d)
    re_l = has & (C > l1d) & (sh(C, 1) < l1d)
    above, below = has & (C > h1d), has & (C < l1d)
    return dict(O=O, H=H, L=L, C=C, h1d=h1d, l1d=l1d, mid=mid, rng1d=rng1d, atr=atr, trend_up=trend_up,
                trend_dn=trend_dn, is_range=is_range, high_vol=high_vol, dec_down=dec_down, dec_up=dec_up,
                dec_wick=dec_wick, buy_dom=buy_dom, sell_dom=sell_dom, tramo=tramo, sbias=sbias, bull_f=bull_f,
                bear_f=bear_f, indec=indec, bull_c=bull_c, bear_c=bear_c, bull_ex=bull_ex, bear_ex=bear_ex,
                up_weak=up_weak, dn_weak=dn_weak, sweep_h=sweep_h, sweep_l=sweep_l, re_h=re_h, re_l=re_l,
                above=above, below=below, ret3=ret3)


def sesgo(A, t):
    """Sección 7 del Pine: sesgo, plan (entrada, SL, TP1, TP2), R:R, convicción y lectura en la vela t."""
    g = lambda k: A[k][t]                                                         # noqa: E731
    above, below, tu, td, rg = g("above"), g("below"), g("trend_up"), g("trend_dn"), g("is_range")
    s = ("PB LONG" if above and tu else "PB SHORT" if below and td else "RE SHORT" if g("re_h") and rg else
         "RE LONG" if g("re_l") and rg else "SWEEP S" if g("sweep_h") and rg else "SWEEP L" if g("sweep_l") and rg
         else "ESPERAR")
    h1d, l1d, mid, a, c = g("h1d"), g("l1d"), g("mid"), g("atr"), g("C")
    inval = a * INVAL_K
    side, e = "", np.nan
    sl = tp1 = tp2 = np.nan
    if not np.isnan(h1d) and not np.isnan(a):
        ext = g("rng1d") * RANGE_EXT_K
        tup = h1d + ext if TP_MODE == "Extensión 1D" else h1d + a * TP1_K
        tdn = l1d - ext if TP_MODE == "Extensión 1D" else l1d - a * TP1_K
        if above and tu:
            side, e, sl = "LONG", h1d, h1d - a * SL_K
            tp1 = max(c + a * 1.2, tup); tp2 = max(tp1 + a * 1.8, h1d + a * TP2_K)
        elif below and td:
            side, e, sl = "SHORT", l1d, l1d + a * SL_K
            tp1 = min(c - a * 1.2, tdn); tp2 = min(tp1 - a * 1.8, l1d - a * TP2_K)
        elif g("re_h") and rg:
            side, e, sl, tp1, tp2 = "SHORT", c, h1d + inval * 0.6, mid, l1d
        elif g("re_l") and rg:
            side, e, sl, tp1, tp2 = "LONG", c, l1d - inval * 0.6, mid, h1d
    rr_m = abs(tp1 - c) / abs(c - sl) if side and abs(c - sl) > 0 else np.nan
    rr_p = abs(tp1 - e) / abs(e - sl) if side and abs(e - sl) > 0 else np.nan
    mk_ok, pb_ok = (not np.isnan(rr_m) and rr_m >= MIN_RR), (not np.isnan(rr_p) and rr_p >= MIN_RR)
    dd, du, dw = g("dec_down"), g("dec_up"), g("dec_wick")
    conv = 45
    if side == "LONG":
        conv += (15 if tu else -10) + (10 if g("sbias") == 1 else -10) + (15 if pb_ok else -15) \
            + (10 if g("high_vol") else -10) + (10 if g("bull_c") else 0) + (8 if (dw or du) else 0) \
            + (5 if g("buy_dom") >= 55 else 0) + (5 if g("tramo") > 0.35 else 0) - (12 if dd else 0) \
            - (20 if g("bull_ex") else 0)
    elif side == "SHORT":
        conv += (15 if td else -10) + (10 if g("sbias") == -1 else -10) + (15 if pb_ok else -15) \
            + (10 if g("high_vol") else -10) + (10 if g("bear_c") else 0) + (8 if dd else 0) \
            + (5 if g("sell_dom") >= 55 else 0) + (5 if g("tramo") < -0.35 else 0) - (10 if (dw or du) else 0) \
            - (20 if g("bear_ex") else 0)
    else:
        conv = 25
    conv = max(0, min(100, conv))
    bf, sf, bc, sc = g("bull_f"), g("bear_f"), g("bull_c"), g("bear_c")
    lect = ("Cruza 50% hacia abajo ↓: manda la caída." if dd else
            "Cruza 50% hacia arriba ↑: manda el rebote." if du else
            "Mecha bajo 50% defendida: sube." if dw else
            "Manos quietas: no hay historia clara." if side == "" else
            "Indecisión en la vela: deja que rompa o absorba." if g("indec") else
            "No persigas: arriba huele a cansancio. Espera ENT." if side == "LONG" and (g("bull_ex") or g("up_weak")) else
            "Continuidad sana, mal precio: alerta en ENT." if side == "LONG" and bc and pb_ok and not mk_ok else
            "Buen plan, mal precio: alerta en ENT y deja que baje." if side == "LONG" and not mk_ok and pb_ok else
            "Fuerza y continuidad: LONG con SL disciplinado." if side == "LONG" and (bf or bc) and mk_ok and g("high_vol") else
            "No persigas: abajo hay rebote latente. Espera ENT." if side == "SHORT" and (g("bear_ex") or g("dn_weak")) else
            "Continuidad bajista, mal precio: alerta en ENT." if side == "SHORT" and sc and pb_ok and not mk_ok else
            "Buen plan, mal precio: alerta en ENT y mide reacción." if side == "SHORT" and not mk_ok and pb_ok else
            "Fuerza y continuidad: SHORT con SL disciplinado." if side == "SHORT" and (sf or sc) and mk_ok and g("high_vol") else
            "Mira la cinta: falta volumen para comprometerte.")
    reg = "Alcista 3D" if tu else "Bajista 3D" if td else "Rango"
    return dict(sesgo=s, side=side, e=e, sl=sl, tp1=tp1, tp2=tp2, rr_m=rr_m, rr_p=rr_p, conv=conv, lectura=lect,
                regimen=reg, h1d=h1d, l1d=l1d, mid=mid, c=c, H=g("H"), L=g("L"))


# ------------------------------------------------------------------ mensajes
def _f(x, fmt):
    return "—" if x is None or (isinstance(x, float) and np.isnan(x)) else (fmt(x) if fmt else f"{x:,.2f}")


def _riesgo(mercado, e, sl):
    try:
        import williams as wl
        return wl.linea_riesgo(mercado, e, sl)
    except Exception:
        return None


def mensaje(mercado, tf, P, fmt=None):
    s, tfx = P["sesgo"], tf.upper()
    pie = f"Convicción {P['conv']}/100 · {P['regimen']}\n📖 {P['lectura']}"
    if s.startswith("SWEEP"):
        arriba = s == "SWEEP S"
        return (f"{'🟥' if arriba else '🟩'} {ETIQUETA} · 🧹 BARRIDO {'del MÁXIMO' if arriba else 'del MÍNIMO'} de ayer · "
                f"{mercado} · {tfx}\n"
                f"Mecha a {_f(P['H'] if arriba else P['L'], fmt)} y cerró de vuelta {'bajo el máximo' if arriba else 'sobre el mínimo'} "
                f"({_f(P['c'], fmt)}).\n"
                f"Rango de ayer: H {_f(P['h1d'], fmt)} · 50% {_f(P['mid'], fmt)} · L {_f(P['l1d'], fmt)}\n"
                f"Objetivos del indicador: 50% y luego {'el mínimo' if arriba else 'el máximo'} de ayer.\n"
                f"👀 Aviso: espera la vuelta al rango (🔁 RE) para el plan con SL.\n{pie}")
    larga = P["side"] == "LONG"
    rr = P["rr_p"] if s.startswith("PB") else P["rr_m"]
    lin = []
    if s.startswith("PB"):
        lin.append(f"{'🟩' if larga else '🟥'} {ETIQUETA} · 🚀 {s} · {mercado} · {tfx}")
        lin.append(f"Cerró {'sobre el máximo' if larga else 'bajo el mínimo'} de ayer a favor de la tendencia 3D.")
        lin.append(f"Orden LIMITADA en ENT {_f(P['e'], fmt)} (retroceso) · SL {_f(P['sl'], fmt)}")
    else:
        lin.append(f"{'🟩' if larga else '🟥'} {ETIQUETA} · 🔁 {s} · {mercado} · {tfx}")
        lin.append(f"Volvió a entrar al rango de ayer. Entrada {_f(P['e'], fmt)} · SL {_f(P['sl'], fmt)}")
    lin.append(f"TP1 {_f(P['tp1'], fmt)} · TP2 {_f(P['tp2'], fmt)} · R:R {rr:.2f}" + ("" if rr >= MIN_RR else " (bajo)"))
    rl = _riesgo(mercado, P["e"], P["sl"])
    if rl:
        lin.append(rl)
    lin.append(pie)
    lin.append("⚠️ Sin validar con dinero: lote mínimo.")
    return "\n".join(lin)


def mensaje_evento(mercado, op, ev, fmt=None):
    cab = f"{ETIQUETA} · {op['sesgo']} {mercado} · {op['tf'].upper()}"
    if ev == "sl":
        return f"🛑 {cab}\nTocó el SL {_f(op['sl'], fmt)}" + (" (ya había tocado TP1)." if op.get("tp_max") else ".")
    if ev == "tp2":
        return f"✅ {cab}\nLlegó al TP2 {_f(op['tp2'], fmt)}. Operación cerrada."
    return f"🎯 {cab}\nTocó el TP1 {_f(op['tp1'], fmt)} (50% de ayer). Sigue hacia el TP2 {_f(op['tp2'], fmt)}."


def seguir(op, df):
    evs = []
    for t, v in df[df.index > pd.Timestamp(op["t_ult"])].iterrows():
        d = 1 if op["side"] == "LONG" else -1
        op["t_ult"] = str(t)
        if (v["low"] <= op["sl"]) if d > 0 else (v["high"] >= op["sl"]):
            evs.append("sl"); op["cerrada"] = True
            break
        h1 = v["high"] >= op["tp1"] if d > 0 else v["low"] <= op["tp1"]
        h2 = v["high"] >= op["tp2"] if d > 0 else v["low"] <= op["tp2"]
        nuevo = 2 if h2 else 1 if h1 else 0
        for k in range(op.get("tp_max", 0) + 1, nuevo + 1):
            evs.append(f"tp{k}")
        op["tp_max"] = max(op.get("tp_max", 0), nuevo)
        if op["tp_max"] == 2:
            op["cerrada"] = True
            break
    return evs


# ------------------------------------------------------------------ la ronda
def ronda(mem, enviar, mandar, registrar, velas, nombres, familia, fmt=None, abierto=None):
    """Una pasada por nombres x TFS. `velas(clave, tf)` = velas cerradas; familia(nombre) = 'cripto', 'forex'...;
    abierto(nombre) = mercado abierto. Devuelve los mensajes enviados."""
    if not ACTIVO:
        return 0
    est = mem.d.setdefault(CLAVE, {})
    n = 0
    for mercado in nombres:
        try:
            if abierto is not None and not abierto(mercado):
                continue
            clave = registrar(mercado)
            h1 = velas(clave, "1h")
            if h1 is None or len(h1) < 300:
                continue
        except Exception as e:  # noqa: BLE001
            print(f"  ! {ETIQUETA} {mercado}: {e}", flush=True)
            continue
        for tf in TFS:
            k = f"{mercado}|{tf}"
            try:
                df = h1 if tf == "1h" else velas(clave, tf)
                if df is None or len(df) < 300:
                    continue
                op = est.get(k + "|op")
                if op and not op.get("cerrada"):
                    for ev in seguir(op, df):
                        enviar(mensaje_evento(mercado, op, ev, fmt), mandar)
                        n += 1
                t_last = str(df.index[-1])
                if est.get(k) == t_last:
                    continue
                A = analizar(df, h1, familia(mercado) == "cripto")
                P = sesgo(A, len(df) - 1)
                est[k] = t_last
                s = P["sesgo"]
                if s == "ESPERAR":
                    continue
                if s.startswith("PB") and sesgo(A, len(df) - 2)["sesgo"] == s:
                    continue                                   # PB: solo el primer cierre fuera del rango
                if s.startswith("RE") and op and not op.get("cerrada"):
                    continue                                   # una operación RE a la vez por mercado/TF
                enviar(mensaje(mercado, tf, P, fmt), mandar)
                n += 1
                if s.startswith("RE"):
                    est[k + "|op"] = {"t_ult": t_last, "sesgo": s, "side": P["side"], "tf": tf, "e": P["e"],
                                      "sl": P["sl"], "tp1": P["tp1"], "tp2": P["tp2"], "tp_max": 0, "cerrada": False}
            except Exception as e:  # noqa: BLE001
                print(f"  ! {ETIQUETA} {mercado} {tf}: {e}", flush=True)
    return n
