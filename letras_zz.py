# 🔤 Detector de LETRAS v2 (corrige "no se detectan bien las letras", 14-dic-2026).
# Primero se trazan los TRAMOS grandes del precio (zigzag: un tramo cambia de sentido cuando el precio se devuelve
# ≥ ZZ × ATR desde el extremo). Las letras se leen de esos tramos, como las ve el ojo. Todo vela a vela, sin mirar al futuro.
# Sobre el último tramo de BAJADA (de alto H0 a bajo LX, tamaño D ≥ KD × ATR):
#   V ↑  rebote rápido: en ≤ 6 velas desde el bajo, una vela verde cierra sobre la mitad de la bajada.
#   U ↑  suelo plano: ≥ 5 velas sin hacer otro bajo, todo dentro del 35 % inferior → vela verde con cuerpo rompe ese techo.
#   L ↓  la misma base plana abajo, pero rompe HACIA ABAJO (vela roja con cuerpo cierra bajo el bajo) → sigue la caída.
# Sobre el último tramo de SUBIDA, lo mismo al revés: Λ ↓, ∩ ↓, L ↑ (base plana arriba que rompe hacia arriba).
# Con los últimos 3 puntos de giro (bajo L1, alto H1, bajo L2, con H1−L1 ≥ KD × ATR):
#   W ↑  L2 parecido a L1 (± 25 % del tramo) → vela verde con cuerpo cierra sobre H1.
#   N ↑  L2 claramente más alto que L1 → vela verde con cuerpo cierra sobre H1.   (M ↓ y N ↓ al revés)
import numpy as np
ZZ, KD = 1.5, 3.0
def detecta(H, Lo, C, O, av):
    n = len(C); ops = []
    def cuerpo(i, d_):
        r = H[i] - Lo[i]; return r > 0 and abs(C[i] - O[i]) >= 0.5 * r and (C[i] - O[i]) * d_ > 0
    zdir, ext, ix, inicio = 0, np.nan, 0, np.nan
    otro = np.nan                      # extremo contrario visto desde el bajo/alto (techo/piso de la base)
    hecho = set()                      # (letra, ix) ya disparadas
    piv = []                           # puntos de giro confirmados: (tipo, precio, índice)
    armN = {1: None, -1: None}
    base = {1: None, -1: None}       # (inicio del tramo, extremo, índice del extremo, extremo contrario desde entonces)
    for i in range(1, n):
        A = av[i]
        if np.isnan(A): continue
        # ── 1) señales con lo que se sabía ANTES de esta vela (sobre la base del último tramo grande de cada lado)
        for d_ in (1, -1):                  # d_=+1: base ABAJO tras una bajada · d_=-1: base ARRIBA tras una subida
            b = base[d_]
            if b is None: continue
            ini, ex, bx, otr = b; D = abs(ini - ex); since = i - bx
            if since < 1: continue
            mitad = ex + d_ * 0.5 * D; banda = ex + d_ * 0.35 * D
            dentro = np.isnan(otr) or (otr - banda) * d_ <= 0
            if since <= 6 and (C[i] - mitad) * d_ > 0 and (C[i] - O[i]) * d_ > 0 and ("V", d_, bx) not in hecho:
                hecho.add(("V", d_, bx)); ops.append(("V", i, d_, ex - d_ * 0.1 * A))
            if since >= 5 and dentro:
                if (C[i] - banda) * d_ > 0 and cuerpo(i, d_) and ("U", d_, bx) not in hecho:
                    hecho.add(("U", d_, bx)); ops.append(("U", i, d_, ex - d_ * 0.1 * A))
                elif (ex - C[i]) * d_ > 0 and cuerpo(i, -d_) and ("L", d_, bx) not in hecho:
                    hecho.add(("L", d_, bx)); techo = otr if not np.isnan(otr) else ex
                    ops.append(("L", i, -d_, techo + d_ * 0.1 * A))
        for d_ in (1, -1):
            a = armN[d_]
            if a is None: continue
            nivel, sl, i0, let = a
            if (C[i] - sl) * d_ < 0 or i - i0 > 40: armN[d_] = None
            elif (C[i] - nivel) * d_ > 0 and (C[i - 1] - nivel) * d_ <= 0:
                if cuerpo(i, d_): ops.append((let, i, d_, sl - d_ * 0.1 * A))
                armN[d_] = None
        # ── 2) actualizar el zigzag con esta vela
        if zdir == 0:
            zdir, ext, ix = 1, H[i], i; otro = np.nan; continue
        if zdir == -1:
            if Lo[i] < ext: ext, ix, otro = Lo[i], i, np.nan
            else:
                otro = H[i] if np.isnan(otro) else max(otro, H[i])
                if H[i] >= ext + ZZ * A:
                    piv.append(("L", ext, ix)); inicio, zdir, ext, ix, otro = ext, 1, H[i], i, np.nan
                    if len(piv) >= 3 and piv[-2][0] == "H":
                        (_, l1, _), (_, h1, _), (_, l2, _) = piv[-3:]
                        if h1 - l1 >= KD * A and l2 > l1 - 0.25 * (h1 - l1) and C[i] <= h1:
                            armN[1] = (h1, min(l1, l2) if abs(l2 - l1) <= 0.25 * (h1 - l1) else l2, i, "W" if abs(l2 - l1) <= 0.25 * (h1 - l1) else "N")
        else:
            if H[i] > ext: ext, ix, otro = H[i], i, np.nan
            else:
                otro = Lo[i] if np.isnan(otro) else min(otro, Lo[i])
                if Lo[i] <= ext - ZZ * A:
                    piv.append(("H", ext, ix)); inicio, zdir, ext, ix, otro = ext, -1, Lo[i], i, np.nan
                    if len(piv) >= 3 and piv[-2][0] == "L":
                        (_, h1, _), (_, l1, _), (_, h2, _) = piv[-3:]
                        if h1 - l1 >= KD * A and h2 < h1 + 0.25 * (h1 - l1) and C[i] >= l1:
                            armN[-1] = (l1, max(h1, h2) if abs(h2 - h1) <= 0.25 * (h1 - l1) else h2, i, "M" if abs(h2 - h1) <= 0.25 * (h1 - l1) else "N")
        # ── 3) bases: mientras el tramo grande sigue, la base empieza en su extremo; después se vigila aunque haya un rebote
        for d_ in (1, -1):
            tramo = (zdir == -d_)                       # bajada en curso para d_=+1, subida en curso para d_=-1
            if tramo and not np.isnan(inicio) and abs(inicio - ext) >= KD * A and ix == i:
                base[d_] = (inicio, ext, i, np.nan)     # nuevo extremo del tramo grande: la base arranca aquí
            elif base[d_] is not None:
                ini, ex, bx, otr = base[d_]
                if (ex - (Lo[i] if d_ > 0 else H[i])) * d_ > 0:          # el precio pasó el extremo: esa base terminó
                    base[d_] = None
                else:
                    otr = (H[i] if d_ > 0 else Lo[i]) if np.isnan(otr) else (max(otr, H[i]) if d_ > 0 else min(otr, Lo[i]))
                    if i - bx > 40 or (otr - (ex + d_ * 0.6 * abs(ini - ex))) * d_ > 0: base[d_] = None   # muy vieja o ya rebotó > 60 %
                    else: base[d_] = (ini, ex, bx, otr)
    return ops
