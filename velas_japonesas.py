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
    for fn in (lv.patrones_alcistas, mv.patrones_manual):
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
