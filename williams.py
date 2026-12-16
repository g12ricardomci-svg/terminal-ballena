"""📉📈 Williams %R en 30m, a favor del 4H (pedido del usuario, 16-dic-2026).

Idea del usuario: "si el %R está en lo más alto y la tendencia es bajista, señal de venta; y al revés".
Entrar justo al TOCAR el extremo pierde (−0,08R a −0,25R por op, el precio aún empuja y barre el SL).
Lo que sí funcionó (velas reales + spread de Vantage, 5m/15m/30m/1h probados):
  🟡 aviso "prepárate"  → el %R(14) TOCA el extremo a favor del 4H (≥ −20 en bajista · ≤ −80 en alcista)
  ✅ entrada            → en las 12 velas siguientes el %R SALE del extremo Y hay vela de giro
                          (venta: vela roja que cierra bajo el mínimo de la anterior · compra: al revés)
  SL tras el extremo de las últimas 14 velas ∓ 0,1 ATR · TP 3R.
  30m: +0,29R por op (gana 34 %, mitades +0,17R / +0,46R). Gana en 9 de 12 mercados; USD/CAD, USD/CHF y
  USD/JPY pierden y quedan fuera. Solo 2 meses de datos de 30m: se mide en vivo, lote mínimo.
"""
import numpy as np
import pandas as pd

N, ARRIBA, ABAJO, VENTANA, TPR = 14, -20.0, -80.0, 12, 3.0
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}


def velas_30m(d15):
    """30m armadas con velas de 15m CERRADAS (solo las de 30m completas)."""
    if d15 is None or d15.empty:
        return d15
    d = d15.resample("30min", label="left", closed="left").agg(AGG).dropna()
    fin = d15.index[-1] + pd.Timedelta(minutes=15)
    return d[d.index + pd.Timedelta(minutes=30) <= fin]


def wr(d, n=N):
    hh, ll = d.high.rolling(n).max(), d.low.rolling(n).min()
    return (-100 * (hh - d.close) / (hh - ll)).values


def _atr(d, n=14):
    tr = pd.concat([d.high - d.low, (d.high - d.close.shift()).abs(), (d.low - d.close.shift()).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean().values


def _extremo(dd, w):
    return (w >= ARRIBA) if dd < 0 else (w <= ABAJO)


def toque_ahora(d, tend):
    """🟡 ¿La ÚLTIMA vela cerrada acaba de entrar al extremo a favor de la tendencia? → dirección o 0."""
    if tend == 0 or d is None or len(d) < N + 2:
        return 0
    w = wr(d)
    if np.isnan(w[-2]) or np.isnan(w[-1]):
        return 0
    return tend if _extremo(tend, w[-1]) and not _extremo(tend, w[-2]) else 0


def senal_ultima(d, tend_en, tpr=TPR):
    """✅ Entrada en la ÚLTIMA vela cerrada: (d, sl, tp, extra) o None.

    tend_en(t) da la tendencia del 4H (+1/−1/0) en el momento del toque.
    """
    if d is None or len(d) < N + VENTANA + 3:
        return None
    H, L, O, C = d.high.values, d.low.values, d.open.values, d.close.values
    w, a, j = wr(d), _atr(d), len(d) - 1
    for i in range(j - 1, max(N, j - VENTANA) - 1, -1):      # el toque más reciente dentro de las 12 velas
        if np.isnan(w[i - 1]) or np.isnan(w[i]):
            continue
        for dd in (1, -1):
            if not (_extremo(dd, w[i]) and not _extremo(dd, w[i - 1])):
                continue
            if tend_en(d.index[i]) != dd:
                continue
            sale = vela = None
            for k in range(i + 1, min(j + 1, i + VENTANA + 1)):
                if sale is None and not _extremo(dd, w[k]):
                    sale = k
                if vela is None and ((C[k] < O[k] and C[k] < L[k - 1]) if dd < 0 else (C[k] > O[k] and C[k] > H[k - 1])):
                    vela = k
            if sale is None or vela is None or max(sale, vela) != j:
                continue                                         # la entrada es SOLO en la vela que completa todo
            ext = H[i - 13:j + 1].max() if dd < 0 else L[i - 13:j + 1].min()
            e = float(C[j])
            sl = float(ext - dd * 0.1 * a[j])
            r = (e - sl) * dd
            if not r > 0 or r > 4 * a[j]:
                return None
            return dd, sl, e + dd * tpr * r, dict(williams=True, t_toque=str(d.index[i]), wr=float(w[j]))
    return None


def mensaje_preparate(mercado, dd, px):
    return (f"🟡 WILLIAMS %R · {mercado} · 30m\n"
            f"Prepárate para {'COMPRAR 🟢' if dd > 0 else 'VENDER 🔴'} (precio {px})\n"
            f"Espera la vela de giro: te aviso.")
