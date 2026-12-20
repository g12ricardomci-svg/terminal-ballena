"""🪤 LA TRAMPA en la jefa (pedido del usuario, 20-dic-2026): "cómo ganarle a alguien que ya sabe dónde colocamos
SL y TP" → "lo incrustas en la jefa y lo llamas la trampa y que me envíes mensajes al Telegram y haces el script para
TradingView". Sin test previo (como Mapa Divino y Vela Mecha). Pine: tradingview/la_trampa.pine (misma lógica).

Idea: no pelear contra el que caza stops, sino entrar DESPUÉS de la cacería, de su lado.
  1) MONTONES de stops (donde la gente pone el SL): máximo/mínimo de AYER, máximo/mínimo de la SEMANA PASADA y
     TECHOS/SUELOS IGUALES (2 pivotes 5/5 sin tocar a menos de 0,1 ATR: los "stops iguales").
  2) CACERÍA: la vela CERRADA mete la mecha más allá de un montón intacto y CIERRA DE VUELTA del lado de dentro.
     Arriba = cazaron stops de compra → SHORT. Abajo = cazaron stops de venta → LONG.
  3) PLAN: entrada al cierre · SL detrás de la mecha + 0,3 ATR y fuera de cualquier otro montón cercano ·
     TP1 = 1R (luego SL a la entrada) · TP2 = justo ANTES del montón contrario (0,1 ATR antes).
     Si ningún montón contrario da R:R ≥ 1,5 → no se manda.
Se sigue la operación (TP1 → SL a la entrada, TP2 o SL). Una a la vez por mercado/TF.

AVISO: no validado con dinero. Lote mínimo. Apagar: ACTIVO = False (no se borra nada).
"""
import numpy as np
import pandas as pd

ACTIVO = True
TFS = ["5m", "15m", "1h"]
CLAVE = "la_trampa"
ETIQUETA = "🪤 LA TRAMPA"

ATR_LEN, PIV, EQ_TOL, SL_BUF, TP_BUF, MIN_RR, MAX_PIV = 14, 5, 0.10, 0.30, 0.10, 1.5, 30
FUERZA = {"pw": 3, "pd": 2, "eq": 1}
NOMBRE = {("pd", 1): "el máximo de ayer", ("pd", -1): "el mínimo de ayer",
          ("pw", 1): "el máximo de la semana pasada", ("pw", -1): "el mínimo de la semana pasada",
          ("eq", 1): "los techos iguales", ("eq", -1): "los suelos iguales"}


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


def _atr(H, L, C, n=ATR_LEN):
    pc = np.r_[np.nan, C[:-1]]
    tr = np.nanmax(np.vstack([H - L, np.abs(H - pc), np.abs(L - pc)]), axis=0)
    tr[0] = H[0] - L[0]
    return _rma(tr, n)


def _periodos(df, h1, cripto):
    """Por vela: máximo/mínimo del día y semana ANTERIORES y máximo/mínimo del día/semana en curso ANTES de la vela.
    Día cripto = UTC; resto = día de 22:00 UTC (como Vantage/TradingView). Semana = lunes a domingo de ese día."""
    off = pd.Timedelta(0) if cripto else pd.Timedelta(hours=2)
    d = h1.copy()
    d.index = d.index + off
    D = d.resample("1D").agg({"high": "max", "low": "min"}).dropna()
    W = d.resample("W-SUN").agg({"high": "max", "low": "min"}).dropna()
    dia = (df.index + off).floor("1D")
    sem = dia + pd.to_timedelta((6 - dia.weekday) % 7, unit="D")
    def prev(S, idx, c):
        pos = S.index.get_indexer(idx)
        arr = S[c].to_numpy(float)
        return np.where(pos >= 1, arr[np.clip(pos - 1, 0, None)], np.nan)
    out = {"pdh": prev(D, dia, "high"), "pdl": prev(D, dia, "low"),
           "pwh": prev(W, sem, "high"), "pwl": prev(W, sem, "low")}
    H, L = df["high"].to_numpy(float), df["low"].to_numpy(float)
    for nom, clave in (("d", dia), ("w", sem)):
        hi, lo = np.full(len(H), np.nan), np.full(len(H), np.nan)
        mh = ml = np.nan
        for t in range(len(H)):
            if t == 0 or clave[t] != clave[t - 1]:
                mh = ml = np.nan
            hi[t], lo[t] = mh, ml                                 # extremo del periodo ANTES de esta vela
            mh = H[t] if np.isnan(mh) else max(mh, H[t])
            ml = L[t] if np.isnan(ml) else min(ml, L[t])
        out[nom + "hi"], out[nom + "lo"] = hi, lo
    return out


def analizar(df, h1, cripto):
    """Recorre las velas y devuelve (lista de cacerías, montones vivos en la última vela).
    Cacería: dict(t, side, nivel, tipo, H, L, c, e, sl, tp1, tp2, rr, destino, barridos)."""
    O, H, L, C = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    N = len(C)
    A = _atr(H, L, C)
    P = _periodos(df, h1, cripto)
    piv_h, piv_l = [], []                      # pivotes sin tocar: [nivel, barra]
    eq_h, eq_l = [], []                        # techos/suelos iguales vivos: nivel
    caz = []

    def montones(t, lado):
        """Montones intactos al empezar la vela t. lado 1 = arriba (stops de compra), -1 = abajo."""
        m = []
        if lado == 1:
            if not np.isnan(P["pdh"][t]) and not (P["dhi"][t] >= P["pdh"][t]):
                m.append((P["pdh"][t], "pd"))
            if not np.isnan(P["pwh"][t]) and not (P["whi"][t] >= P["pwh"][t]):
                m.append((P["pwh"][t], "pw"))
            m += [(x, "eq") for x in eq_h]
        else:
            if not np.isnan(P["pdl"][t]) and not (P["dlo"][t] <= P["pdl"][t]):
                m.append((P["pdl"][t], "pd"))
            if not np.isnan(P["pwl"][t]) and not (P["wlo"][t] <= P["pwl"][t]):
                m.append((P["pwl"][t], "pw"))
            m += [(x, "eq") for x in eq_l]
        return m

    for t in range(N):
        a = A[t]
        if not np.isnan(a) and a > 0:
            arriba, abajo = montones(t, 1), montones(t, -1)
            for lado, mont in ((1, arriba), (-1, abajo)):
                if lado == 1:
                    bar = [(x, k) for x, k in mont if H[t] > x and C[t] < x]     # mecha arriba, cierre debajo
                else:
                    bar = [(x, k) for x, k in mont if L[t] < x and C[t] > x]     # mecha abajo, cierre encima
                if not bar:
                    continue
                nivel, tipo = max(bar, key=lambda z: (FUERZA[z[1]], z[0] * lado))
                side = "SHORT" if lado == 1 else "LONG"
                e = C[t]
                sl = (H[t] + SL_BUF * a) if lado == 1 else (L[t] - SL_BUF * a)
                for x, _k in mont:                                  # SL fuera de otro montón que quede justo detrás
                    if lado == 1 and sl - SL_BUF * a <= x <= sl + SL_BUF * a and x > H[t]:
                        sl = x + SL_BUF * a
                    if lado == -1 and sl - SL_BUF * a <= x <= sl + SL_BUF * a and x < L[t]:
                        sl = x - SL_BUF * a
                r = abs(e - sl)
                contra = sorted([(x, k) for x, k in (abajo if lado == 1 else arriba)
                                 if (x < e if lado == 1 else x > e)], key=lambda z: abs(e - z[0]))
                dest = None
                for x, k in contra:
                    tp2 = x + TP_BUF * a if lado == 1 else x - TP_BUF * a
                    if r > 0 and abs(e - tp2) / r >= MIN_RR:
                        dest = (x, k, tp2)
                        break
                if dest is None:
                    continue
                tp1 = e - r if lado == 1 else e + r
                caz.append(dict(t=t, side=side, nivel=nivel, tipo=tipo, H=H[t], L=L[t], c=C[t], e=e, sl=sl,
                                tp1=tp1, tp2=dest[2], rr=abs(e - dest[2]) / r, destino=(dest[0], dest[1]),
                                barridos=[(x, k) for x, k in bar]))
        # la vela t consume montones (tocados = ya no tienen stops)
        piv_h = [p for p in piv_h if H[t] <= p[0]]
        piv_l = [p for p in piv_l if L[t] >= p[0]]
        eq_h = [x for x in eq_h if H[t] <= x]
        eq_l = [x for x in eq_l if L[t] >= x]
        # pivote 5/5 confirmado en t (barra t-PIV), igual que ta.pivothigh
        c = t - PIV
        if c - PIV >= 0 and not np.isnan(a):
            if H[c] > H[c - PIV:c].max() and H[c] >= H[c + 1:t + 1].max():
                for p in piv_h:
                    if abs(p[0] - H[c]) <= EQ_TOL * a:
                        eq_h.append(max(p[0], H[c]))
                        piv_h.remove(p)
                        break
                else:
                    piv_h.append([H[c], c])
            if L[c] < L[c - PIV:c].min() and L[c] <= L[c + 1:t + 1].min():
                for p in piv_l:
                    if abs(p[0] - L[c]) <= EQ_TOL * a:
                        eq_l.append(min(p[0], L[c]))
                        piv_l.remove(p)
                        break
                else:
                    piv_l.append([L[c], c])
            piv_h, piv_l = piv_h[-MAX_PIV:], piv_l[-MAX_PIV:]
    vivos = {"arriba": sorted(montones(N - 1, 1)) if N else [], "abajo": sorted(montones(N - 1, -1),
                                                                                reverse=True) if N else []}
    # montones vivos DESPUÉS de la última vela (sin los que tocó ella)
    vivos["arriba"] = [(x, k) for x, k in vivos["arriba"] if H[-1] <= x]
    vivos["abajo"] = [(x, k) for x, k in vivos["abajo"] if L[-1] >= x]
    return caz, vivos


# ------------------------------------------------------------------ mensajes
def _f(x, fmt):
    return "—" if x is None or (isinstance(x, float) and np.isnan(x)) else (fmt(x) if fmt else f"{x:,.2f}")


def _riesgo(mercado, e, sl):
    try:
        import williams as wl
        return wl.linea_riesgo(mercado, e, sl)
    except Exception:
        return None


def _montones_txt(vivos, fmt):
    up = ", ".join(f"{_f(x, fmt)} ({NOMBRE[(k, 1)]})" for x, k in vivos["arriba"][:2]) or "—"
    dn = ", ".join(f"{_f(x, fmt)} ({NOMBRE[(k, -1)]})" for x, k in vivos["abajo"][:2]) or "—"
    return f"📍 Montones de stops vivos · arriba: {up} · abajo: {dn}"


def mensaje(mercado, tf, z, vivos=None, fmt=None):
    corto = z["side"] == "SHORT"
    lado = 1 if corto else -1
    lin = [f"{'🟥' if corto else '🟩'} {ETIQUETA} · {z['side']} · {mercado} · {tf.upper()}",
           f"Cazaron los stops de {'COMPRA sobre' if corto else 'VENTA bajo'} {NOMBRE[(z['tipo'], lado)]} "
           f"{_f(z['nivel'], fmt)} (mecha a {_f(z['H'] if corto else z['L'], fmt)}) y cerró de vuelta "
           f"{'debajo' if corto else 'encima'} ({_f(z['c'], fmt)}).",
           f"👉 Entramos DESPUÉS de la cacería, del lado del cazador: {z['side']} al cierre {_f(z['e'], fmt)}",
           f"🛡 SL {_f(z['sl'], fmt)} (detrás de la mecha + colchón, fuera del montón)",
           f"🎯 TP1 {_f(z['tp1'], fmt)} (1R → luego SL a la entrada) · TP2 {_f(z['tp2'], fmt)} (antes del montón de "
           f"{NOMBRE[(z['destino'][1], -lado)]} {_f(z['destino'][0], fmt)}) · R:R {z['rr']:.2f}"]
    rl = _riesgo(mercado, z["e"], z["sl"])
    if rl:
        lin.append(rl)
    if vivos:
        lin.append(_montones_txt(vivos, fmt))
    lin.append("⚠️ Sin validar con dinero: lote mínimo. Si el riesgo pasa tu tope, no se opera.")
    return "\n".join(lin).replace(" de el ", " del ")


def mensaje_evento(mercado, op, ev, fmt=None):
    cab = f"{ETIQUETA} · {op['side']} {mercado} · {op['tf'].upper()}"
    if ev == "sl":
        if op.get("tp_max"):
            return f"⚪ {cab}\nVolvió a la entrada {_f(op['e'], fmt)} después del TP1: sale en cero (el TP1 ya se cobró)."
        return f"🛑 {cab}\nTocó el SL {_f(op['sl'], fmt)}."
    if ev == "tp2":
        return f"✅ {cab}\nLlegó al TP2 {_f(op['tp2'], fmt)} (antes del montón contrario). Operación cerrada."
    return f"🎯 {cab}\nTocó el TP1 {_f(op['tp1'], fmt)} (1R). Pasa el SL a la entrada {_f(op['e'], fmt)}: ya sin riesgo."


def seguir(op, df):
    evs = []
    d = 1 if op["side"] == "LONG" else -1
    for t, v in df[df.index > pd.Timestamp(op["t_ult"])].iterrows():
        op["t_ult"] = str(t)
        sl = op["e"] if op.get("tp_max") else op["sl"]
        if (v["low"] <= sl) if d > 0 else (v["high"] >= sl):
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
    """Una pasada por nombres x TFS con velas cerradas. Devuelve los mensajes enviados."""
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
                est[k] = t_last
                caz, vivos = analizar(df, h1, familia(mercado) == "cripto")
                z = caz[-1] if caz and caz[-1]["t"] == len(df) - 1 else None
                if z is None or (op and not op.get("cerrada")):
                    continue                                   # solo la vela recién cerrada · una a la vez
                enviar(mensaje(mercado, tf, z, vivos, fmt), mandar)
                n += 1
                est[k + "|op"] = {"t_ult": t_last, "side": z["side"], "tf": tf, "e": z["e"], "sl": z["sl"],
                                  "tp1": z["tp1"], "tp2": z["tp2"], "tp_max": 0, "cerrada": False}
            except Exception as e:  # noqa: BLE001
                print(f"  ! {ETIQUETA} {mercado} {tf}: {e}", flush=True)
    return n
