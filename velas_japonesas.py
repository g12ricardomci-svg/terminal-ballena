# -*- coding: utf-8 -*-
"""
🕯️ TODOS LOS PATRONES DE VELAS JAPONESAS de los PDF del usuario, para el escáner (pedido 11-dic-2026: "Integra todos
los patrones de velas en escáner y en el código de TradingView"). Las MISMAS reglas que el Ballena Escáner (Pine):
  · 15 del libro de D-Trading (estudio_libro_velas.patrones_alcistas + su espejo)
  · 27 del Manual de Candlestick (estudio_manual_velas.patrones_manual + su espejo)
  · 3 de DB Investing: pin bar en soporte/resistencia · vela grande que sale de la consolidación · vela gigante
    (extenuación)
  · 5 sin dirección: Doji · Doji de patas largas · Peonza · High Wave · Contracción NR7 (se prepara una ruptura)
Probados con datos reales: NINGUNO pasa el examen solo → aquí son INFORMACIÓN (una línea en los avisos de las reglas
validadas), nunca un aviso por sí mismos.
"""
import numpy as np
import pandas as pd

# nombre alcista / bajista cuando la clave del estudio no se puede partir por " / "
_NOMBRES = {
    "Doji libélula / Lápida": ("Doji libélula", "Lápida doji"),
    "Marubozu blanca / negra": ("Marubozu blanca", "Marubozu negra"),
    "Elefante verde / rojo": ("Elefante verde", "Elefante rojo"),
    "Envolvente": ("Envolvente alcista", "Envolvente bajista"),
    "3 soldados / 3 cuervos": ("3 soldados blancos", "3 cuervos negros"),
    "Estrella de la mañana / vespertina": ("Estrella de la mañana", "Estrella vespertina"),
    "Triple formación": ("Triple formación alcista", "Triple formación bajista"),
    "Deliberación": ("Deliberación (suelo)", "Deliberación"),
    "Líneas separadas": ("Líneas separadas alcistas", "Líneas separadas bajistas"),
    "Líneas de encuentro": ("Líneas de encuentro alcistas", "Líneas de encuentro bajistas"),
    "Cuello (On / In neck)": ("Cuello alcista", "Cuello bajista (On/In neck)"),
    "Sombra inferior / superior larga": ("Sombra inferior larga", "Sombra superior larga"),
    "Mínimo / máximo igual (Matching)": ("Mínimo igual", "Máximo igual"),
    "3 estrellas en el sur": ("3 estrellas en el sur", "3 estrellas (bajista)"),
    "Bebé abandonado": ("Bebé abandonado", "Bebé abandonado bajista"),
    "Golondrina escondida": ("Golondrina escondida", "Golondrina escondida bajista"),
    "Paloma mensajera": ("Paloma mensajera", "Halcón descendente"),
    "Río único (Unique Three River)": ("Río único (suelo)", "Tres montañas (techo)"),
    "Escalera (Ladder Bottom)": ("Escalera alcista", "Escalera bajista"),
    "Bloque de descenso / avance": ("Bloque de descenso", "Bloque de avance"),
    "Dos conejos / cuervos": ("Dos conejos", "Dos cuervos"),
    "Pinzas (Tweezers)": ("Pinzas de suelo", "Pinzas de techo"),
    "Líneas blancas lado a lado": ("Líneas blancas lado a lado", "Líneas negras lado a lado"),
}


import velas_mundo as vm  # noqa: E402  (🌍 los que faltaban: TA-Lib + Bulkowski)

_NOMBRES.update(vm.NOMBRES)


def nombre(clave, d):
    if clave in _NOMBRES:
        return _NOMBRES[clave][0 if d > 0 else 1]
    if " / " in clave:
        a, b = clave.split(" / ", 1)
        return a if d > 0 else b
    base = clave.split(" (")[0]
    return f"{base} {'alcista' if d > 0 else 'bajista'}"


def extras(o, h, l, c):
    """{nombre: (dir array +1/−1/0, tipo)} de DB Investing (con dirección) e indecisión (dir 0 → marca aparte)."""
    rg = np.maximum(h - l, 1e-12)
    sup = h - np.maximum(o, c)
    inf = np.minimum(o, c) - l
    R = pd.Series(rg)
    P = {}
    P["Pin bar en soporte / resistencia"] = np.where((inf >= 2 / 3 * rg) & (l < pd.Series(l).rolling(20).min().shift(1)), 1,
                                                     np.where((sup >= 2 / 3 * rg) & (h > pd.Series(h).rolling(20).max().shift(1)), -1, 0))
    g50 = rg > R.rolling(50).max().shift(1).to_numpy()
    P["Vela gigante (extenuación)"] = np.where(g50 & (c < o), 1, np.where(g50 & (c > o), -1, 0))
    g20 = (rg > R.rolling(20).max().shift(1).to_numpy()) & ~g50
    pos = (c - l) / rg
    P["Vela grande que sale de la consolidación"] = np.where(g20 & (pos >= 0.75), 1, np.where(g20 & (pos <= 0.25), -1, 0))
    return {k: np.nan_to_num(v).astype(int) for k, v in P.items()}


def indecision(o, h, l, c):
    """Nombre de la vela de indecisión (sin dirección) en cada vela, o ''."""
    cu = np.abs(c - o)
    rg = np.maximum(h - l, 1e-12)
    sup = h - np.maximum(o, c)
    inf = np.minimum(o, c) - l
    mr = pd.Series(rg).rolling(20).mean().shift(1).to_numpy()
    doji = cu <= 0.1 * rg
    nr7 = (rg == pd.Series(rg).rolling(7).min().to_numpy()) & (rg < np.r_[np.nan, rg[:-1]])
    out = np.full(len(c), "", dtype=object)
    out[nr7] = "Contracción (NR7): se prepara una ruptura"
    peon = (cu > 0.1 * rg) & (cu <= 0.3 * rg) & (sup >= cu) & (inf >= cu)
    out[peon] = "Peonza"
    out[peon & (sup >= 2 * cu) & (inf >= 2 * cu) & (rg >= 1.3 * mr)] = "High Wave"
    out[doji & (sup > 0.1 * rg) & (inf > 0.1 * rg)] = "Doji"
    out[doji & (sup >= 0.3 * rg) & (inf >= 0.3 * rg) & (rg >= 1.3 * mr)] = "Doji de patas largas"
    mitad = np.abs((o + c) / 2 - (h + l) / 2) <= 0.1 * rg
    out[doji & (sup >= 0.3 * rg) & (inf >= 0.3 * rg) & (rg >= 1.3 * mr) & mitad] = "Rickshaw man (indecisión total)"
    return out


def detectar(df, k=-1):
    """(nombre, dir) del patrón en la vela k (por defecto la última cerrada). dir = 0 → indecisión. None si no hay.
    Prioridad: libro → manual → DB Investing → indecisión (como el Pine)."""
    import estudio_libro_velas as lv                    # importación tardía (evita la importación circular)
    import estudio_manual_velas as mv
    x = df.iloc[-80:] if k == -1 else df.iloc[max(0, len(df) + k - 79): len(df) + k + 1]
    o, h, l, c = (x[n].to_numpy(float) for n in ("open", "high", "low", "close"))
    if len(c) < 30:
        return None
    for fn in (lv.patrones_alcistas, mv.patrones_manual, vm.patrones_mundo):
        A, B = fn(o, h, l, c), fn(-o, -l, -h, -c)
        for clave in A:
            if A[clave][0][-1]:
                return nombre(clave, 1), 1
            if B[clave][0][-1]:
                return nombre(clave, -1), -1
    for clave, d in extras(o, h, l, c).items():
        if d[-1]:
            return clave, int(d[-1])
    n0 = indecision(o, h, l, c)[-1]
    return (n0, 0) if n0 else None


def linea(df, d_op=0):
    """Texto para los avisos: '🕯️ Vela: Martillo ▲ ✅ a favor' · '' si no hay patrón o falla algo."""
    try:
        r = detectar(df)
    except Exception:  # noqa: BLE001
        return ""
    if not r:
        return ""
    nom, d = r
    if d == 0:
        return f"🕯️ Vela: {nom} ◆ (indecisión)"
    fav = "" if not d_op else (" ✅ a favor" if d == d_op else " ⚠️ en contra")
    return f"🕯️ Vela: {nom} {'▲' if d > 0 else '▼'}{fav} (solo referencia)"


# ─────────── 🔔 aviso de cada patrón (pedido 11-dic-2026: "que den la alarma diciendo la naturaleza del patrón, si va
# para arriba y hasta dónde sube o dónde baja"). Medida clásica del patrón: la ALTURA del patrón (máximo − mínimo de
# sus velas, mínimo 1 ATR) proyectada desde el cierre = 1ª zona; el doble = 2ª zona. Se anula si cierra más allá del
# extremo del patrón. Filtro "como dice el libro": los de giro solo al final de un movimiento en contra (EMA20) y los
# de continuidad dentro del movimiento — así no avisa de cualquier vela suelta.
_EXTRA_TIPO = {"Pin bar en soporte / resistencia": "giro", "Vela gigante (extenuación)": "giro",
               "Vela grande que sale de la consolidación": "continuidad"}


def analizar(df):
    """dict del patrón en la última vela cerrada (nom, d, n, tipo, hi, lo, atr, ok_libro) · indecisión → d=0 · o None."""
    import estudio_libro_velas as lv
    import estudio_manual_velas as mv
    x = df.iloc[-120:]
    o, h, l, c = (x[n].to_numpy(float) for n in ("open", "high", "low", "close"))
    if len(c) < 40:
        return None
    tr = np.maximum(h - l, np.maximum(np.abs(h - np.r_[np.nan, c[:-1]]), np.abs(l - np.r_[np.nan, c[:-1]])))
    a = float(pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])
    hallado = None
    for fn in (lv.patrones_alcistas, mv.patrones_manual, vm.patrones_mundo):
        A, B = fn(o, h, l, c), fn(-o, -l, -h, -c)
        for clave in A:
            for d, P in ((1, A), (-1, B)):
                if P[clave][0][-1]:
                    hallado = (nombre(clave, d), d, P[clave][1], P[clave][2])
                    break
            if hallado:
                break
        if hallado:
            break
    if not hallado:
        for clave, D in extras(o, h, l, c).items():
            if D[-1]:
                hallado = (clave, int(D[-1]), 1, _EXTRA_TIPO[clave])
                break
    if not hallado:
        n0 = indecision(o, h, l, c)[-1]
        return dict(nom=n0, d=0, n=1, tipo="indecisión", hi=h[-1], lo=l[-1], atr=a, ok_libro=False) if n0 else None
    nom, d, n, tipo = hallado
    cs = pd.Series(c)
    e20 = cs.ewm(span=20, adjust=False).mean()
    mov = np.where((cs < e20) & (e20 < e20.shift(5)), -1, np.where((cs > e20) & (e20 > e20.shift(5)), 1, 0))
    antes = mov[-n - 1]
    ok = (antes == -d) if tipo == "giro" else (antes == d)
    return dict(nom=nom, d=d, n=n, tipo=tipo, hi=float(h[-n:].max()), lo=float(l[-n:].min()), atr=a, ok_libro=bool(ok))


# mercados cuyos datos NO son el precio que ve el usuario en su bróker (CFD al contado): ahí mandan las distancias
FUENTE_DISTINTA = {"Oro (XAU)": "PAXG (oro tokenizado)", "Plata (XAG)": "futuros de plata", "Petróleo WTI": "futuros del WTI",
                   "NASDAQ 100": "futuros del NASDAQ", "S&P 500": "futuros del S&P 500", "Dow Jones (US30)": "futuros del Dow",
                   "Russell 2000": "futuros del Russell"}


VELAS_CONFIRMA = True     # ✅ (11-dic-2026, pedido del usuario) tras cada aviso, mensaje aparte cuando la vela siguiente
                          # cierra más allá del extremo del patrón. Estudio de 50 días (415 avisos reales): con esa
                          # confirmación el acierto sube de 56 % a 81 % (+0.23R/op); los no confirmados aciertan 35 %.
VELAS_MEDIDAS = True      # 📏 el aviso trae las medidas exactas de las velas del patrón (para comparar con el bróker)


def _px(x):
    """Precio con los decimales que hacen falta: Forex 1,08453 → 5 · USD/JPY 161,234 → 3 · índices y oro → 2."""
    a = abs(x)
    return f"{x:,.2f}" if a >= 1000 else f"{x:,.3f}" if a >= 20 else f"{x:.5f}"


def contexto(df, P, d, tend, e, z1, anula):
    """📋 Todo el contexto del patrón, como lo leen los libros: [(True/False/None, texto)]. None = sin dato."""
    x = df.iloc[-260:]
    o, h, l, c = (x[n].to_numpy(float) for n in ("open", "high", "low", "close"))
    n, a = int(P["n"]), float(P["atr"])
    cs = pd.Series(c)
    e50 = float(cs.ewm(span=50, adjust=False).mean().iloc[-n - 1])
    e200 = float(cs.ewm(span=200, adjust=False).mean().iloc[-n - 1])
    antes_h, antes_l = h[-n - 50:-n], l[-n - 50:-n]
    out = []
    out.append((tend == d if tend else None, "Tendencia mayor a favor" if tend == d else
                ("Tendencia mayor en contra" if tend else "Tendencia mayor sin dirección")))
    out.append((bool(P["ok_libro"]), ("Venía de una bajada (giro en su sitio)" if d > 0 else "Venía de una subida (giro en su sitio)")
                if P["tipo"] == "giro" else "Dentro del movimiento (continuidad)"))
    # ubicación: en soporte / resistencia (extremo de 50 velas) o tocando la media 50 / 200
    if d > 0:
        niveles = {"soporte (mínimo de 50 velas)": float(antes_l.min()) if len(antes_l) else np.nan, "la media 50": e50,
                   "la media 200": e200}
        cerca = [k for k, v in niveles.items() if np.isfinite(v) and abs(P["lo"] - v) <= 0.5 * a]
    else:
        niveles = {"resistencia (máximo de 50 velas)": float(antes_h.max()) if len(antes_h) else np.nan, "la media 50": e50,
                   "la media 200": e200}
        cerca = [k for k, v in niveles.items() if np.isfinite(v) and abs(P["hi"] - v) <= 0.5 * a]
    out.append((bool(cerca), f"En {' y '.join(cerca)}" if cerca else
                f"Lejos de {'soporte' if d > 0 else 'resistencia'} y de las medias 50/200"))
    pos = (c[-1] - l[-1]) / max(h[-1] - l[-1], 1e-12)
    fuerte = pos >= 0.6 if d > 0 else pos <= 0.4
    out.append((bool(fuerte), "Cierre fuerte de la vela" if fuerte else "Cierre débil de la vela"))
    # camino libre: ningún techo (o piso) de 50 velas entre la entrada y el TP1
    if d > 0:
        tope = float(antes_h.max()) if len(antes_h) else e
        libre = tope <= e or tope >= z1
    else:
        tope = float(antes_l.min()) if len(antes_l) else e
        libre = tope >= e or tope <= z1
    out.append((bool(libre), "Camino libre hasta el TP1" if libre else
                f"{'Techo' if d > 0 else 'Piso'} en {_px(tope)} antes del TP1"))
    if "volume" in x.columns and float(x["volume"].iloc[-21:].sum()) > 0:
        v = x["volume"].to_numpy(float)
        alto_v = v[-1] > np.nanmean(v[-21:-1])
        out.append((bool(alto_v), "Volumen por encima de lo normal" if alto_v else "Volumen bajo"))
    else:
        out.append((None, "Volumen: sin dato en este mercado"))
    rr = abs(z1 - e) / abs(e - anula) if e != anula else 0
    out.append((rr >= 1, f"Beneficio/riesgo {rr:.1f} {'(bueno)' if rr >= 1 else '(menos de 1)'}"))
    return out


def firme(df, tol_atr=0.1, n=12, semilla=7, modo="real", detalle=False):
    """🛡️ ¿El patrón de la última vela AGUANTA las pequeñas diferencias entre brókers? Mueve las últimas 5 velas n veces
    y devuelve la fracción de veces que sale el MISMO patrón (0..1); con detalle=True, (mismo nombre, misma dirección).
    modo "real" (desde 11-dic-2026): como difieren de verdad dos brókers → los cierres con poco ruido (±tol/2), la
    apertura = cierre anterior (continuidad) y las mechas son lo que más cambia (±tol). modo "indep": cada precio por su
    lado ±tol (el primero; botaba ganadoras: estudio_firme.py)."""
    P = analizar(df)
    if not P:
        return (0.0, 0.0) if detalle else 0.0
    x = df.iloc[-120:].copy()
    rng = np.random.default_rng(semilla)
    tol = tol_atr * P["atr"]
    cols = ["open", "high", "low", "close"]
    base = x[cols].to_numpy(float)
    nom = dire = 0
    for _ in range(n):
        y = base.copy()
        if modo == "indep":
            y[-5:] += rng.uniform(-tol, tol, size=(5, 4))
        else:
            dc = rng.normal(0, tol / 2, size=6)
            y[-5:, 3] += dc[1:]
            y[-5:, 0] += dc[:-1]
            y[-5:, 1] += np.abs(rng.normal(0, tol, 5)) * rng.choice([-1, 1], 5)
            y[-5:, 2] += np.abs(rng.normal(0, tol, 5)) * rng.choice([-1, 1], 5)
        y[-5:, 1] = np.maximum(y[-5:, 1], y[-5:, [0, 3]].max(axis=1))
        y[-5:, 2] = np.minimum(y[-5:, 2], y[-5:, [0, 3]].min(axis=1))
        q = analizar(pd.DataFrame(y, index=x.index, columns=cols))
        nom += bool(q and q["nom"] == P["nom"])
        dire += bool(q and q["d"] == P["d"])
    return (nom / n, dire / n) if detalle else nom / n


# 🛡️ regla del patrón firme (estudio_firme.py, 20 días, 722 avisos): mismo nombre en ≥ 9 de 12 y MISMA DIRECCIÓN en 12/12.
# Pasan 277 (antes 119) con 60,5 % de aciertos (antes 59,5 %); los que bota aciertan 54 %. Otro gráfico real ve la misma
# dirección el 95 % de las veces.
FIRME_MIN_NOMBRE = 0.75
FIRME_MIN_DIR = 1.0


def medidas(df, n=1, atr=None, tf_delta=None):
    """📏 Las medidas exactas de las velas del patrón (las últimas n, máximo 3), para compararlas con el gráfico del bróker:
    apertura, máximo, mínimo, cierre, color, cuerpo y mechas (y cuántas veces el cuerpo mide cada mecha)."""
    x = df.iloc[-min(max(int(n), 1), 3):]
    dec = lambda v: 2 if abs(v) >= 1000 else 3 if abs(v) >= 20 else 5
    out = []
    for t, r in x.iterrows():
        o, h, l, c = (float(r[k]) for k in ("open", "high", "low", "close"))
        k = dec(c)
        rg = max(h - l, 1e-12)
        cu, ms, mi = abs(c - o), h - max(o, c), min(o, c) - l
        veces = lambda m: f"{m / cu:.1f}× el cuerpo" if cu > rg * 0.02 else "cuerpo casi nulo"
        try:
            tt = pd.Timestamp(t)
            # hora del gráfico de Vantage (MetaTrader): Nueva York + 7 h (GMT+2 en invierno, GMT+3 en verano)
            hh = (f"{tt.tz_convert('America/Bogota'):%H:%M} Colombia · "
                  f"{(tt.tz_convert('America/New_York') + pd.Timedelta(hours=7)):%H:%M} en Vantage")
        except Exception:  # noqa: BLE001
            hh = str(t)[11:16]
        color = "🟢 verde" if c > o else "🔴 roja" if c < o else "⚪ sin cuerpo"
        out.append(f"📏 Vela de las {hh} ({color})\n"
                   f"   Apertura {o:,.{k}f} · Máx {h:,.{k}f} · Mín {l:,.{k}f} · Cierre {c:,.{k}f}\n"
                   f"   Tamaño total {rg:,.{k}f}" + (f" ({rg / atr:.1f}× lo normal)" if atr else "") + "\n"
                   f"   Cuerpo {cu:,.{k}f} ({cu / rg * 100:.0f}% de la vela) · mecha ↑ {ms:,.{k}f} ({veces(ms)}) · "
                   f"mecha ↓ {mi:,.{k}f} ({veces(mi)})")
    return "\n".join(out) + "\n"


def aviso(df, mercado, tf, tend=0, solo_libro=True, solo_tend=False, vela_t=None, tf_delta=None, plan=None,
          nota_fuente=None, firme_tol=None):
    """Mensaje de Telegram del patrón de la última vela cerrada, o '' (sin patrón, indecisión o fuera de contexto)."""
    try:
        P = analizar(df)
    except Exception:  # noqa: BLE001
        return ""
    if not P or P["d"] == 0 or (solo_libro and not P["ok_libro"]) or (solo_tend and tend != P["d"]):
        return ""
    fn_, fd_ = firme(df, firme_tol, detalle=True) if firme_tol else (1.0, 1.0)
    if fn_ < FIRME_MIN_NOMBRE or fd_ < FIRME_MIN_DIR:   # 🛡️ patrón frágil: en otro bróker podría no verse → no se avisa
        print(f"  🛡️ {mercado} {tf}: {P['nom']} es frágil (cambia con diferencias de bróker): no se avisa", flush=True)
        return ""
    d, e = P["d"], float(df.close.iloc[-1])
    alto = max(P["hi"] - P["lo"], P["atr"])
    z1, z2 = e + d * alto, e + d * 2 * alto
    anula = P["lo"] if d > 0 else P["hi"]
    pct = lambda x: f"{(x / e - 1) * 100:+.2f}%"
    if P["tipo"] == "giro":
        nat = (f"GIRO {'ALCISTA ▲' if d > 0 else 'BAJISTA ▼'}: tras una {'caída' if d > 0 else 'subida'}, los "
               f"{'compradores' if d > 0 else 'vendedores'} toman el control → el precio suele {'subir' if d > 0 else 'bajar'}")
    else:
        nat = (f"CONTINUIDAD {'ALCISTA ▲' if d > 0 else 'BAJISTA ▼'}: el movimiento sigue → el precio suele "
               f"seguir {'subiendo' if d > 0 else 'bajando'}")
    fav = "" if not tend else ("\n✅ A favor de la tendencia (lo que mejor funcionó)" if tend == d
                               else "\n⚠️ En contra de la tendencia: más riesgo")
    hora = ""
    if vela_t is not None:
        t0 = pd.Timestamp(vela_t)
        t0 = t0.tz_localize("UTC") if t0.tzinfo is None else t0
        t1 = t0 + (tf_delta if tf_delta is not None else pd.Timedelta(hours=1))
        ny = lambda t: t.tz_convert("America/Bogota").strftime("%H:%M")
        hora = f"🕐 Vela de {ny(t0)} a {ny(t1)} (hora Colombia) · el aviso sale al cerrar\n"
    try:
        ctx = contexto(df, P, d, tend, e, z1, anula)
    except Exception:  # noqa: BLE001
        ctx = []
    si = sum(1 for ok, _ in ctx if ok)
    medibles = sum(1 for ok, _ in ctx if ok is not None)
    if plan is not None:                                        # para seguir el aviso y el resumen de la noche
        plan.append(dict(d=int(d), e=e, sl=float(anula), z1=float(z1), z2=float(z2), nom=P["nom"], ctx=si,
                         ctx_de=medibles))
    try:
        med = medidas(df, P["n"], P["atr"]) if VELAS_MEDIDAS else ""
    except Exception:  # noqa: BLE001
        med = ""
    lado = "COMPRA ▲" if d > 0 else "VENTA ▼"
    dec = 2 if abs(e) >= 1000 else 3 if abs(e) >= 20 else 5          # mismos decimales que el precio
    dist = lambda x: ("+" if x >= e else "−") + f"{abs(x - e):,.{dec}f}"
    fuente = FUENTE_DISTINTA.get(mercado) if nota_fuente is None else nota_fuente   # "" = precio como el bróker
    nota = (f"⚠️ Precios de {fuente}: tu bróker puede marcar otro precio. Usa las DISTANCIAS desde TU precio de entrada "
            f"(stop {dist(anula)} · TP1 {dist(z1)} · TP2 {dist(z2)}). Se anula si una vela cierra "
            f"{'bajo' if d > 0 else 'sobre'} el stop.\n" if fuente else
            f"Se anula si una vela cierra {'bajo' if d > 0 else 'sobre'} el stop.\n")
    nota += "👀 Antes de entrar: mira en tu gráfico que esa vela tenga la MISMA forma. Si no, no entres.\n"
    if VELAS_CONFIRMA:
        nota += ("⏳ Mejor espera el mensaje ✅ CONFIRMADO: llega si la próxima vela cierra "
                 f"{'por encima del máximo' if d > 0 else 'por debajo del mínimo'} de esta vela.\n")
    rr = abs(z1 - e) / abs(e - anula) if e != anula else 0
    return (f"🕯️ PATRÓN: {P['nom'].upper()}\n"
            f"{lado} · {mercado} · {tf}\n"
            f"{hora}"
            f"📖 {nat}\n"
            f"{med}"
            f"━━━━━━━━━━━━\n"
            f"👉 ENTRADA: {_px(e)}  (cierre de la vela)\n"
            f"🛑 STOP: {_px(anula)} = entrada {dist(anula)} ({pct(anula)})\n"
            f"🎯 TP1: {_px(z1)} = entrada {dist(z1)} ({pct(z1)}) · beneficio/riesgo {rr:.1f}\n"
            f"🎯 TP2: {_px(z2)} = entrada {dist(z2)} ({pct(z2)})\n"
            f"{nota}"
            f"━━━━━━━━━━━━"
            + (f"\n📋 CONTEXTO {si}/{medibles} {'⭐' * min(si, 7)}\n"
               + "\n".join(f"{'✅' if ok else '❌' if ok is False else '➖'} {t}" for ok, t in ctx) if ctx else fav))


def confirmacion(av, dv, dm, ahora=None):
    """✅ ¿La vela SIGUIENTE al patrón cerró más allá de su extremo (máximo en compras, mínimo en ventas)?
    La vela se arma con sus velas menores YA CERRADAS (dm). Devuelve (estado, mensaje):
    'esperando' (aún no cierra) · 'confirmado' (con el mensaje para Telegram) · 'no' (no confirmó) ·
    'tarde' (confirmó pero ya pasó el momento) · 'ya llegó' (confirmó pero ya tocó el TP1)."""
    t0, paso = pd.Timestamp(av["t"]), pd.Timedelta(av["tf"])
    t1 = t0 + paso
    if dm is None or not len(dm):
        return "esperando", ""
    q = dm[(dm.index >= t0) & (dm.index < t1)]
    sub = (dm.index[-1] - dm.index[-2]) if len(dm) > 1 else pd.Timedelta("5min")
    if not len(q) or dm.index[-1] < t1 - sub:
        return "esperando", ""
    d, vh, vl = av["d"], av.get("vh"), av.get("vl")
    if vh is None or vl is None:
        return "no", ""
    c, hi, lo = float(q.close.iloc[-1]), float(q.high.max()), float(q.low.min())
    ext = vh if d > 0 else vl
    if not ((c > ext) if d > 0 else (c < ext)):
        return "no", ""
    if (av["z1"] - c) * d <= 0:
        return "ya llegó", ""
    ahora = pd.Timestamp(ahora or pd.Timestamp.now(tz="UTC"))
    ahora = ahora.tz_localize("UTC") if ahora.tzinfo is None else ahora
    if ahora - t1 > pd.Timedelta(minutes=20 if av["tf"] == "1h" else 7):
        return "tarde", ""
    e, sl, z1, z2 = c, av["sl"], av["z1"], av["z2"]
    dec = 2 if abs(e) >= 1000 else 3 if abs(e) >= 20 else 5
    dist = lambda x: ("+" if x >= e else "−") + f"{abs(x - e):,.{dec}f}"
    rr = abs(z1 - e) / abs(e - sl) if e != sl else 0
    col = lambda t: t.tz_convert("America/Bogota").strftime("%H:%M")
    van = lambda t: (t.tz_convert("America/New_York") + pd.Timedelta(hours=7)).strftime("%H:%M")
    hp = col(t0 - paso)
    return "confirmado", (
        f"✅ CONFIRMADO: {av['nom'].upper()}\n"
        f"{'COMPRA ▲' if d > 0 else 'VENTA ▼'} · {av['mercado']} · {av['tf'].upper()}\n"
        f"🕐 El patrón de las {hp} (Colombia) se confirmó: la vela de {col(t0)} a {col(t1)} "
        f"({van(t0)} en Vantage) cerró en {_px(c)}, {'por encima del máximo' if d > 0 else 'por debajo del mínimo'} "
        f"del patrón ({_px(ext)}).\n"
        f"━━━━━━━━━━━━\n"
        f"👉 ENTRADA: {_px(e)}  (cierre de la vela de confirmación)\n"
        f"🛑 STOP: {_px(sl)} = entrada {dist(sl)}\n"
        f"🎯 TP1: {_px(z1)} = entrada {dist(z1)} · beneficio/riesgo {rr:.1f}\n"
        f"🎯 TP2: {_px(z2)} = entrada {dist(z2)}\n"
        f"Se anula si una vela cierra {'bajo' if d > 0 else 'sobre'} el stop.\n"
        f"📊 En 50 días reales, los avisos confirmados así acertaron 81 % (sin confirmar: 56 %).")


def seguir_plan(av, dv, dm):
    """Cómo va un aviso ya enviado: 'TP2', 'TP1', 'SL' o 'abierto', y el último precio. Solo velas posteriores al
    aviso: objetivos con máximos/mínimos de las velas menores (dm), stop con el CIERRE de una vela de su temporalidad
    (dv), lo que pase primero. Igual que revisar_avisos_velas.py."""
    t0 = pd.Timestamp(av["t"])
    d, sl, z1, z2 = av["d"], av["sl"], av["z1"], av["z2"]
    paso = pd.Timedelta(av["tf"])
    m = dm[dm.index >= t0] if dm is not None else None
    if m is None or not len(m):
        return "abierto", None
    paso_m = m.index[1] - m.index[0] if len(m) > 1 else pd.Timedelta("5min")
    h = dv[dv.index >= t0] if dv is not None else dv
    cierres = [] if h is None else [(t + paso, float(c)) for t, c in zip(h.index, h.close)]
    tp1 = False
    for t, r in m.iterrows():
        fin = t + paso_m
        if not tp1 and any(tc <= fin and ((c < sl) if d > 0 else (c > sl)) for tc, c in cierres):
            return "SL", float(r.close)
        if not tp1 and ((r.high >= z1) if d > 0 else (r.low <= z1)):
            tp1 = True
        if tp1 and ((r.high >= z2) if d > 0 else (r.low <= z2)):
            return "TP2", float(r.close)
    return ("TP1" if tp1 else "abierto"), float(m.close.iloc[-1])


def resumen_noche(avisos, dia):
    """Mensaje de la noche con los avisos de patrones del día (hora Colombia)."""
    ico = {"TP2": "✅✅", "TP1": "✅", "SL": "❌", "abierto": "⏳"}
    n = {k: sum(1 for a in avisos if a.get("estado") == k) for k in ico}
    lin = []
    for a in sorted(avisos, key=lambda a: a["t"]):
        hora = pd.Timestamp(a["t"]).tz_convert("America/Bogota").strftime("%H:%M")
        extra = ""
        if a.get("estado") == "abierto" and a.get("ult") is not None:
            extra = " · va a favor" if (a["ult"] - a["e"]) * a["d"] > 0 else " · va en contra"
        lin.append(f"{ico.get(a.get('estado'), '⏳')} {hora} {a['mercado']} {a['tf'].upper()} · "
                   f"{'▲' if a['d'] > 0 else '▼'} {a['nom']}{extra}"
                   + (" · ✔️ confirmado" if a.get("conf") == "confirmado" else ""))
    cerr = n["TP2"] + n["TP1"] + n["SL"]
    pct = f" · acierto {100 * (n['TP2'] + n['TP1']) / cerr:.0f}% de los cerrados" if cerr else ""
    return (f"🌙 RESUMEN DE PATRONES · {dia}\n"
            f"✅✅ TP2: {n['TP2']} · ✅ TP1: {n['TP1']} · ❌ Stop: {n['SL']} · ⏳ Abiertos: {n['abierto']}{pct}\n"
            f"━━━━━━━━━━━━\n" + "\n".join(lin))
