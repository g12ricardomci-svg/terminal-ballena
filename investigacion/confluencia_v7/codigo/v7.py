"""Port A (fiel, vela a vela) del modo "Confluencia (mapa completo)" de tradingview/mapa_institucional_senales.pine v7.0
con TODOS los inputs por defecto. Cada bloque cita la sección del Pine. Sin mirar al futuro:
 - el pivote de la vela t-L solo existe en la vela t (ta.pivothigh(high, L, L));
 - la temporalidad mayor es la vela mayor anterior ya cerrada (comun.htf_up);
 - todo lo demás usa solo velas <= t.

v7.1 (20-dic-2026): con p={"v71": True} aplica los 8 filtros del Pine v7.1 (ver f71); con v71=False es v7.0 tal cual
(el código v7.0 no se ha borrado; a las señales v7.0 solo se les añade el diagnóstico "f71" para el embudo).

IMPL (declaradas en el prerregistro §2.3):
 - ta.pivothigh con empates: la vela pivote debe ser ESTRICTAMENTE mayor que las L de la izquierda y MAYOR O IGUAL que
   las L de la derecha (con techos iguales gana el de la izquierda). ta.pivotlow simétrico. No se puede comprobar sin
   TradingView: pregunta abierta.
 - barstate.isconfirmed = siempre verdadero en histórico.
 - el seguimiento de la operación (sección 9 del Pine) es el del propio indicador (velas del gráfico, sin spread); solo se
   usa para "una operación a la vez". La ejecución con costes se hace aparte con 1m (ejecutar.py).
"""
import numpy as np

DEF = dict(autoTF=True, eqTolerance=0.15, maxPools=12, maxFVG=6, minScore=3, minRR=2.0, minRiskAtr=0.5,
           sweepLook=20, oneAtATime=True, tp1R=1.0,
           # v7.1 (20-dic-2026, Pine v7.1 grupo "05 - FILTROS v7.1"). v71=False -> v7.0 exacto (código v7.0 intacto).
           v71=False, maxTpR=5.0, spread=None, useKZ=True, filtros=(1, 2, 3, 4, 5, 6, 7, 8))
# NOTA v7.1: en Python el filtro 6 usa el spread de la tabla de Vantage del prerregistro (comun.spread(m)); en el Pine
# es el input "Spread típico" (por defecto 0 = filtro apagado). Diferencia declarada.
# `filtros` = qué filtros v7.1 se aplican (para el embudo acumulado 1..k); por defecto los 8.


def kz_ok(fin):
    """Filtro 8: minutos UTC del CIERRE de la vela en (07:00, 10:00] o (12:00, 15:00]."""
    mc = int(fin) % 1440
    return (420 < mc <= 600) or (720 < mc <= 900)


def viernes_tarde(fin):
    """Filtro 7: el cierre de la vela cae en viernes (UTC) a las 16:00 o más tarde."""
    fin = int(fin)
    return ((fin // 1440) + 3) % 7 == 4 and fin % 1440 >= 960


def piv_len(tfmin):
    """Sección 1: autoPiv."""
    return 8 if tfmin <= 5 else 10 if tfmin <= 15 else 12 if tfmin <= 60 else 10 if tfmin <= 240 else \
        8 if tfmin <= 1440 else 5


def pivotes(H, L, n):
    """ph[t] = H[t-n] si es pivote confirmado en t; si no, nan. (Ver IMPL de empates.)"""
    N = len(H)
    ph = np.full(N, np.nan)
    pl = np.full(N, np.nan)
    for t in range(2 * n, N):
        c = t - n
        hc = H[c]
        if hc > H[c - n:c].max() and hc >= H[c + 1:t + 1].max():
            ph[t] = hc
        lc = L[c]
        if lc < L[c - n:c].min() and lc <= L[c + 1:t + 1].min():
            pl[t] = lc
    return ph, pl


def correr(V, p=None, guardar_foto=True, desde_barra=0):
    """Recorre las velas V (de comun.preparar). Devuelve (lista de señales, arrays por vela para el cruce)."""
    p = dict(DEF, **(p or {}))
    O, H, L, C = V["O"], V["H"], V["L"], V["C"]
    atr = V["atr"]
    fast, slow, e144, htfUp = V["fast"], V["slow"], V["ema144"], V["htfUp"]
    vol = V.get("V")
    avgVol = V.get("avgVol")
    N = len(C)
    pl_n = piv_len(V["tf"])
    ph, pl = pivotes(H, L, pl_n)
    spr = p["spread"]
    if spr is None and "m" in V:
        from comun import spread as _spread
        spr = _spread(V["m"])
    FIN = V["fin"]

    def f71(d, t, entry, risk, src_pools, sweep_ok):
        """Los 8 filtros v7.1 para la dirección d en la vela t (Pine v7.1, líneas okV71L/okV71S).
        Devuelve (tupla de 8 booleanos, (tp1, tp2, tp3, fuentes, n_candidatos)) con la escalera v7.1."""
        a = atr[t]
        cap = p["maxTpR"]
        cand = sorted([z[0] for z in src_pools if 0.8 <= d * (z[0] - entry) / risk <= cap], reverse=(d == -1))
        n = len(cand)
        tope = entry + d * risk * cap
        a1 = cand[0] if n > 0 else entry + d * risk * p["tp1R"]
        a2 = cand[1] if n > 1 else (min(a1 + risk, tope) if d == 1 else max(a1 - risk, tope))
        a3 = cand[2] if n > 2 else (min(a2 + risk, tope) if d == 1 else max(a2 - risk, tope))
        rng = H[t] - L[t]
        if d == 1:
            vela = rng > 0 and C[t] >= L[t] + rng * 2.0 / 3.0
        else:
            vela = rng > 0 and C[t] <= H[t] - rng * 2.0 / 3.0
        if t >= 49:
            mid = (H[t - 49:t + 1].max() + L[t - 49:t + 1].min()) / 2
            zona = (C[t] <= mid) if d == 1 else (C[t] >= mid)
        else:
            zona = False                                   # ta.highest con < 50 velas = na -> falso
        b1 = abs(C[t - 1] - O[t - 1]) >= 0.8 * a
        b2 = abs(C[t - 2] - O[t - 2]) >= 0.8 * a
        if d == 1:
            dos = C[t - 1] < O[t - 1] and C[t - 2] < O[t - 2] and b1 and b2
        else:
            dos = C[t - 1] > O[t - 1] and C[t - 2] > O[t - 2] and b1 and b2
        sprok = (spr is None or spr <= 0) or risk >= 8 * spr
        ck = (bool(sweep_ok), n > 0 and d * (a3 - entry) / risk >= p["minRR"], bool(vela), bool(zona), not dos,
              bool(sprok), not viernes_tarde(FIN[t]), (not p["useKZ"]) or kz_ok(FIN[t]))
        return ck, (a1, a2, a3, ("LIQ" if n > 0 else "R", "LIQ" if n > 1 else "R", "LIQ" if n > 2 else "R"), n)

    def pasa71(ck):
        return all(ck[k - 1] for k in p["filtros"])

    # estado (variables `var` del Pine)
    lastPH = np.nan; lastPHBar = -1; lastPL = np.nan; lastPLBar = -1
    bsl = []        # [nivel, barra_inicio, tipo, barra_confirmacion]
    ssl = []
    fvg = []        # [top, bot, dir, born]
    lastFvgDir = 0
    lastBullSweep = None; lastBearSweep = None
    sigDir = 0; sigBar = -1; slLvl = tp1 = tp2 = tp3 = np.nan; tpMax = 0; cerrada = False
    senales = []
    A = {k: np.zeros(N, np.int8) for k in ("trigL", "trigS", "scoreL", "scoreS", "intent", "sweepL", "sweepS")}
    A["zonaL"] = np.full(N, np.nan); A["zonaS"] = np.full(N, np.nan)

    for t in range(N):
        a = atr[t]
        # ---------------- sección 5: pools de liquidez
        if not np.isnan(ph[t]):
            v = ph[t]
            isEQH = (not np.isnan(lastPH)) and abs(v - lastPH) <= a * p["eqTolerance"]
            top = max(v, lastPH) if isEQH else v
            bsl.append([top, lastPHBar if isEQH else t - pl_n, "EQH" if isEQH else "BSL", t])
            if len(bsl) > p["maxPools"]:
                bsl.pop(0)
            lastPH = v; lastPHBar = t - pl_n
        if not np.isnan(pl[t]):
            v = pl[t]
            isEQL = (not np.isnan(lastPL)) and abs(v - lastPL) <= a * p["eqTolerance"]
            bot = min(v, lastPL) if isEQL else v
            ssl.append([bot, lastPLBar if isEQL else t - pl_n, "EQL" if isEQL else "SSL", t])
            if len(ssl) > p["maxPools"]:
                ssl.pop(0)
            lastPL = v; lastPLBar = t - pl_n
        # ---------------- sección 6: FVG con desplazamiento
        if t >= 2:
            body = abs(C[t - 1] - O[t - 1])
            if vol is None:
                volok = True
            else:
                volok = np.isnan(vol[t - 1]) or np.isnan(avgVol[t - 1]) or vol[t - 1] > avgVol[t - 1]
            strong = body > a * 0.8 and volok          # con a = nan -> False (como Pine)
            if L[t] > H[t - 2] and C[t - 1] > O[t - 1] and strong:
                lastFvgDir = 1
                fvg.append([L[t], H[t - 2], 1, t])
            if H[t] < L[t - 2] and C[t - 1] < O[t - 1] and strong:
                lastFvgDir = -1
                fvg.append([L[t - 2], H[t], -1, t])
        if fvg:
            fvg = [z for z in fvg if not ((L[t] <= z[1]) if z[2] == 1 else (H[t] >= z[0]))]
        while len(fvg) > p["maxFVG"]:
            fvg.pop(0)
        nUp = sum(1 for z in fvg if z[2] == 1)
        nDn = len(fvg) - nUp
        intent = 1 if nUp > nDn else -1 if nDn > nUp else lastFvgDir
        bullZoneBot = np.nan; bearZoneTop = np.nan
        for z in fvg:
            if z[3] < t:
                zt, zb = z[0], z[1]
                if z[2] == 1 and L[t] <= zt and C[t] > zb and C[t] > O[t]:
                    bullZoneBot = zb if np.isnan(bullZoneBot) else max(bullZoneBot, zb)
                if z[2] == -1 and H[t] >= zb and C[t] < zt and C[t] < O[t]:
                    bearZoneTop = zt if np.isnan(bearZoneTop) else min(bearZoneTop, zt)
        # ---------------- sección 7: barridos
        nb = []
        for z in bsl:
            if H[t] >= z[0]:
                if C[t] < z[0]:
                    lastBearSweep = t
            else:
                nb.append(z)
        bsl = nb
        ns = []
        for z in ssl:
            if L[t] <= z[0]:
                if C[t] > z[0]:
                    lastBullSweep = t
            else:
                ns.append(z)
        ssl = ns
        # ---------------- sección 8: puntos
        sweepUpOk = lastBullSweep is not None and t - lastBullSweep <= p["sweepLook"]
        sweepDnOk = lastBearSweep is not None and t - lastBearSweep <= p["sweepLook"]
        c1L = intent == 1; c2L = C[t] > e144[t]; c3L = fast[t] > slow[t]; c4L = sweepUpOk; c5L = bool(htfUp[t])
        c1S = intent == -1; c2S = C[t] < e144[t]; c3S = fast[t] < slow[t]; c4S = sweepDnOk; c5S = not bool(htfUp[t])
        scoreL = int(c1L) + int(c2L) + int(c3L) + int(c4L) + int(c5L)
        scoreS = int(c1S) + int(c2S) + int(c3S) + int(c4S) + int(c5S)
        riskL = a; riskS = a
        if not np.isnan(bullZoneBot):
            riskL = max(C[t] - (min(bullZoneBot, L[t]) - 0.1 * a), p["minRiskAtr"] * a)
        if not np.isnan(bearZoneTop):
            riskS = max((max(bearZoneTop, H[t]) + 0.1 * a) - C[t], p["minRiskAtr"] * a)
        A["trigL"][t] = not np.isnan(bullZoneBot); A["trigS"][t] = not np.isnan(bearZoneTop)
        A["scoreL"][t] = scoreL; A["scoreS"][t] = scoreS; A["intent"][t] = intent
        A["sweepL"][t] = sweepUpOk; A["sweepS"][t] = sweepDnOk
        A["zonaL"][t] = bullZoneBot; A["zonaS"][t] = bearZoneTop

        def tps(d, entry, risk):
            src = bsl if d == 1 else ssl
            cand = sorted([z[0] for z in src if d * (z[0] - entry) / risk >= 0.8], reverse=(d == -1))
            n = len(cand)
            a1 = cand[0] if n > 0 else entry + d * risk * p["tp1R"]
            a2 = cand[1] if n > 1 else a1 + d * risk
            a3 = cand[2] if n > 2 else a2 + d * risk
            return a1, a2, a3, ("LIQ" if n > 0 else "R", "LIQ" if n > 1 else "R", "LIQ" if n > 2 else "R")
        # ---------------- sección 9: seguimiento de la operación abierta
        if sigDir != 0 and not cerrada and t > sigBar:
            hitSL = L[t] <= slLvl if sigDir == 1 else H[t] >= slLvl
            hit3 = H[t] >= tp3 if sigDir == 1 else L[t] <= tp3
            hit2 = H[t] >= tp2 if sigDir == 1 else L[t] <= tp2
            hit1 = H[t] >= tp1 if sigDir == 1 else L[t] <= tp1
            if hitSL:
                cerrada = True
            else:
                tpMax = 3 if hit3 else max(tpMax, 2) if hit2 else max(tpMax, 1) if hit1 else tpMax
                if tpMax == 3:
                    cerrada = True
            if cerrada and senales:
                senales[-1]["cierre_pine"] = t
        # ---------------- sección 10: señales
        if t < desde_barra or np.isnan(a):
            continue
        libre = (not p["oneAtATime"]) or sigDir == 0 or cerrada
        if not libre:
            continue
        buy = sell = False
        ckL = ckS = None
        if not p["v71"]:
            # ---- v7.0 (sin cambios)
            if not np.isnan(bullZoneBot) and scoreL >= p["minScore"]:
                l1, l2, l3, srcL = tps(1, C[t], riskL)
                buy = (l3 - C[t]) / riskL >= p["minRR"]
                if buy:
                    ckL, _ = f71(1, t, C[t], riskL, bsl, sweepUpOk)      # solo diagnóstico (embudo)
            if not buy and not np.isnan(bearZoneTop) and scoreS >= p["minScore"]:
                s1, s2, s3, srcS = tps(-1, C[t], riskS)
                sell = (C[t] - s3) / riskS >= p["minRR"]
                if sell:
                    ckS, _ = f71(-1, t, C[t], riskS, ssl, sweepDnOk)
        else:
            # ---- v7.1: confBuy = gatillo y puntos >= min y (l3 - close)/riskL >= minRR y okV71L (escalera v7.1)
            if not np.isnan(bullZoneBot) and scoreL >= p["minScore"]:
                ckL, (l1, l2, l3, srcL, _n) = f71(1, t, C[t], riskL, bsl, sweepUpOk)
                fl = list(ckL)
                if 2 not in p["filtros"]:      # embudo sin el filtro 2: escalera v7.0
                    l1, l2, l3, srcL = tps(1, C[t], riskL)
                buy = (l3 - C[t]) / riskL >= p["minRR"] and pasa71(fl)
            if not buy and not np.isnan(bearZoneTop) and scoreS >= p["minScore"]:
                ckS, (s1, s2, s3, srcS, _n) = f71(-1, t, C[t], riskS, ssl, sweepDnOk)
                if 2 not in p["filtros"]:
                    s1, s2, s3, srcS = tps(-1, C[t], riskS)
                sell = (C[t] - s3) / riskS >= p["minRR"] and pasa71(ckS)
        if buy or sell:
            d = 1 if buy else -1
            rk = riskL if buy else riskS
            sigDir = d; sigBar = t
            slLvl = C[t] - d * rk
            tp1, tp2, tp3, src = (l1, l2, l3, srcL) if buy else (s1, s2, s3, srcS)
            tpMax = 0; cerrada = False
            s = {"barra": t, "t_fin": int(V["fin"][t]), "dir": d, "score": scoreL if buy else scoreS,
                 "ck": (c1L, c2L, c3L, c4L, c5L) if buy else (c1S, c2S, c3S, c4S, c5S),
                 "entry": float(C[t]), "sl": float(slLvl), "tp1": float(tp1), "tp2": float(tp2), "tp3": float(tp3),
                 "src": src, "risk": float(rk), "atr": float(a), "zona": float(bullZoneBot if buy else bearZoneTop),
                 "O": float(O[t]), "H": float(H[t]), "L": float(L[t]), "intent": intent, "nUp": nUp, "nDn": nDn,
                 "ema144": float(e144[t]), "fast": float(fast[t]), "slow": float(slow[t]),
                 "htfC": float(V["htfC"][t]), "htfE": float(V["htfE"][t]),
                 "ult_barrido": (lastBullSweep if buy else lastBearSweep), "cierre_pine": None,
                 "f71": tuple(bool(x) for x in (ckL if buy else ckS)), "v71": bool(p["v71"])}
            if guardar_foto:
                s["fvg"] = [list(z) for z in fvg]
                s["bsl"] = [list(z) for z in bsl]
                s["ssl"] = [list(z) for z in ssl]
            senales.append(s)
    return senales, A
