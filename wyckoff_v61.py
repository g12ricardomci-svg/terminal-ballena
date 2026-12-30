# -*- coding: utf-8 -*-
"""Los cálculos del indicador WYCKOFF + FIBONACCI v6.1 de TradingView, en Python (pedido 30-dic-2026: "quiero que el bot fibo
quede como este código"). Va vela por vela, en el mismo orden que el código de Pine, y cada vela usa solo lo que ya se sabía.
No lleva la huella (compras y ventas por dentro de la vela): en el indicador solo se muestra, no decide señales.
Si se cambia algo aquí, hay que cambiarlo también en el indicador.
"""
import math

import numpy as np

import tres_en_uno as t3

MIN_PRUEBAS, MIN_TOQUES, MIN_META, VUELTA, VELAS_R = 5, 3, 3.0, 3, 30


def _ult(x, n, f):
    """Máximo o mínimo de las últimas n velas, con la actual incluida."""
    r = np.full(len(x), np.nan)
    if len(x) >= n:
        r[n - 1:] = f(np.lib.stride_tricks.sliding_window_view(x, n), axis=1)
    return r


def _rango(x, n=500):
    """ta.percentrank: % de las n velas anteriores que son menores o iguales a la actual."""
    r = np.full(len(x), np.nan)
    if len(x) > n:
        v = np.lib.stride_tricks.sliding_window_view(x, n + 1)
        r[n:] = (v[:, :-1] <= v[:, -1:]).sum(axis=1) / n * 100
    return r


class _Op:
    def __init__(self):
        self.d, self.viva, self.x = 0, False, None
        self.e = self.s = self.t1 = self.t2 = math.nan

    def revisa(self, hi, lo):
        if self.viva:
            if (lo <= self.s if self.d == 1 else hi >= self.s) or (hi >= self.t1 if self.d == 1 else lo <= self.t1):
                self.viva = False

    def abre(self, d, e, s, t1, t2, i):
        if self.viva and self.d == d:
            return False
        self.d, self.e, self.s, self.t1, self.t2, self.x, self.viva = d, e, s, t1, t2, i, True
        return True


class _PyF:
    """Punto y figura: cuenta las columnas dentro de la caja."""
    def __init__(self, b=1.0, x=0.0):
        self.b, self.x, self.d, self.n = b, x, 0, 0

    def avanza(self, c):
        if self.d == 0:
            if abs(c - self.x) >= self.b:
                self.d, self.x, self.n = (1 if c > self.x else -1), c, 1
        elif (c - self.x) * self.d > 0:
            self.x = c
        elif (self.x - c) * self.d >= 3 * self.b:
            self.d, self.x, self.n = -self.d, c, self.n + 1


def _corto(l, d):
    """Empuje corto: 3 o 4 empujes seguidos y el último avanza menos."""
    n = 1
    for k in range(len(l) - 1):
        if (l[k][1] - l[k + 1][1]) * d <= 0:
            break
        n += 1
    return n in (3, 4) and abs(l[0][1] - l[1][1]) < abs(l[1][1] - l[2][1])


def _rompio(l, d, i, c):
    """¿Ya se rompió la línea que une los dos últimos picos (o valles)?"""
    if len(l) < 2:
        return False
    a, b = l[0], l[1]
    if (a[1] - b[1]) * d >= 0:
        return True
    return a[3] > b[3] and (c - (a[1] + (a[1] - b[1]) / (a[3] - b[3]) * (i - a[3]))) * d > 0


def correr(o, h, l, c, v, grande, fuerza, pdh, pdl):
    """Una foto por vela: {etapa, origen, nC, nV, act, piso, techo, toques, sen, tipo, sl, t1, t2, fD, f0, f1, toco, nace, hago...}.
    grande: 1/-1/0 de la temporalidad mayor. fuerza: diferencia contra el comparado (nan si falta). pdh/pdl: máximo y mínimo de ayer."""
    N = len(c)
    v = np.nan_to_num(v)
    atr = t3._rma(t3._tr(h, l, c), 14)
    atr100 = t3._rma(t3._tr(h, l, c), 100)
    atrB = np.maximum(atr, np.where(np.isnan(atr100), atr, atr100))
    volP = np.nan_to_num(_rango(atr / c * 100), nan=50.0)
    volN = np.full(N, np.nan)
    if N >= 20:
        volN[19:] = np.lib.stride_tricks.sliding_window_view(v, 20).mean(axis=1)
    prev = np.nan_to_num(np.r_[np.nan, volN[:-1]])
    vr = np.where(prev > 0, v / np.where(prev > 0, prev, 1), 1.0)
    min50, max50 = _ult(l, 50, np.min), _ult(h, 50, np.max)
    ven = [(n, _ult(h, n, np.max), _ult(l, n, np.min)) for n in (25, 40, 60)]
    ven = [(n, a, b, _rango((a - b) / atrB)) for n, a, b in ven]
    fotos = []
    ondas, oD, oX, oXi, oV, oE = [], 1, None, None, 0.0, 0.0
    act, piso, techo, ini, fuera, origen, toques, zona, finC = False, math.nan, math.nan, 0, 0, 0, 0, 0, 0
    bajoI = altoI = None
    bajo = altoB = math.nan
    pf = _PyF()
    ops = [_Op() for _ in range(4)]
    cD, cP, cI, cPaso, frenoC, frenoV = 0, math.nan, 0, 0, None, None
    objA = objB = math.nan
    hechoA = hechoB = False
    lado = dirT = 0
    sD, sX, sI, sPico, sRet, sVol, sN, sHecho, sPiso, sTecho = 0, math.nan, 0, math.nan, math.nan, 0.0, 0, False, math.nan, math.nan
    rD, rB, rW, rI, rPico, rRet, rVol, rN = 0, math.nan, math.nan, 0, math.nan, math.nan, 0.0, 0
    maduro = tendencia = False
    uH = uL = None
    uHi = uLi = fI = 0
    fD, f0, f1, fToco = 0, math.nan, math.nan, False
    lejos_ = lambda a, b, d: (max if d == 1 else min)(a, b)  # noqa: E731
    for i in range(N):
        O, H, L, C, A, A1 = o[i], h[i], l[i], c[i], atr[i], atr[i - 1] if i else math.nan
        hayVol, tramo = v[i] > 0, H - L
        aire = 0.4 if volP[i] < 25 else 0.5 if volP[i] < 75 else 0.75
        climaxV = hayVol and vr[i] >= 2.5 and tramo >= 1.8 * A1 and C < O and L <= min50[i]
        climaxC = hayVol and vr[i] >= 2.5 and tramo >= 1.8 * A1 and C > O and H >= max50[i]
        # ── ondas
        giro, giroP, giroI, giroD = False, math.nan, 0, 0
        if i > 20:
            if oX is None:
                oX, oXi = H, i
            oE += v[i]
            if (H >= oX) if oD == 1 else (L <= oX):
                oX, oXi, oV, oE = (H if oD == 1 else L), i, oV + oE, 0.0
            elif (L <= oX - 2 * A) if oD == 1 else (H >= oX + 2 * A):
                ondas.append((oD, oX, oV, oXi))
                ondas = ondas[-14:]
                giro, giroP, giroI, giroD = True, oX, oXi, oD
                oD = -oD
                oX, oXi, oV, oE = (H if oD == 1 else L), i, oE, 0.0
        # ── caja, trampa y salida
        spring = upth = rompeA = rompeB = nace = False
        barrido = math.nan
        if act:
            finC = i
            pf.avanza(C)
            q5, mitad = (techo - piso) / 5, (piso + techo) / 2
            z = -1 if L <= piso + q5 else 1 if H >= techo - q5 else 0
            if z and z != zona:
                if L >= piso and H <= techo:
                    toques += 1
                zona = z
            elif z == 0 and L <= mitad <= H:
                zona = 0
            if L < piso:
                if bajoI is None:
                    bajoI, bajo = i, L
                bajo = min(bajo, L)
            if bajoI is not None and C > piso:
                if i - bajoI <= VUELTA:
                    spring, barrido = True, bajo
                bajoI = None
            if H > techo:
                if altoI is None:
                    altoI, altoB = i, H
                altoB = max(altoB, H)
            if altoI is not None and C < techo:
                if i - altoI <= VUELTA and not spring:
                    upth, barrido = True, altoB
                altoI = None
            fuera = fuera + 1 if C < piso or C > techo else 0
            if fuera > VUELTA or C < piso - 1.5 * A or C > techo + 1.5 * A:
                rompeA, rompeB, act = C > techo, C < piso, False
        if not act and not rompeA and not rompeB and i > 140:
            for n, mx, mn, p in reversed(ven):                # gana la caja más larga que cumpla
                if p[i] <= 40 and abs(C - c[i - n + 1]) <= (mx[i] - mn[i]) / 2 and i - n + 1 > finC:
                    act = nace = True
                    piso, techo, ini, fuera, bajoI, altoI = mn[i], mx[i], i - n + 1, 0, None, None
                    antes, medio = c[i - 2 * n + 1], (mn[i] + mx[i]) / 2
                    origen = 1 if medio > antes + 2 * A else -1 if medio < antes - 2 * A else 0
                    toques = zona = 0
                    pf, q5 = _PyF(0.5 * atrB[i], c[i - n + 1]), (techo - piso) / 5
                    for k in range(i - n + 1, i + 1):
                        pf.avanza(c[k])
                        z = -1 if l[k] <= piso + q5 else 1 if h[k] >= techo - q5 else 0
                        if z and z != zona:
                            toques, zona = toques + 1, z
                        elif z == 0 and l[k] <= medio <= h[k]:
                            zona = 0
                    break
        for x in ops:
            x.revisa(H, L)
        mia = ops[3]
        # ── cómo se frenó la tendencia
        if climaxV or climaxC:
            if cD == 0 or cPaso > 0 or ((cD != 1 or L < cP) if climaxV else (cD != -1 or H > cP)):
                cD, cP, cI, cPaso = (1, L, i, 0) if climaxV else (-1, H, i, 0)
        if giro and cD:
            if i - cI > 100:
                cD = 0
            elif cPaso == 0 and giroD == cD and giroI > cI:
                cPaso = 1
                if cD == 1:
                    frenoC = i
                else:
                    frenoV = i
            elif cPaso == 1 and giroD == -cD:
                cD = 0
        # ── causa y meta
        meta = lambda d: piso + pf.n * pf.b * 3 if d == 1 else techo - pf.n * pf.b * 3  # noqa: E731, B023
        if rompeA:
            objA, hechoA, objB, hechoB = max(techo + (techo - piso) * 0.5, meta(1)), False, math.nan, False
        if rompeB:
            objB, hechoB, objA, hechoA = min(piso - (techo - piso) * 0.5, meta(-1)), False, math.nan, False
        hechoA, hechoB = hechoA or H >= objA, hechoB or L <= objB
        # ── las nueve pruebas
        viva = (oD, oX, oV, i)
        picos, valles = [w for w in reversed(ondas) if w[0] == 1][:6], [w for w in reversed(ondas) if w[0] == -1][:6]
        subs, bajs = ([viva] + picos)[:6] if oD == 1 else picos, ([viva] + valles)[:6] if oD == -1 else valles
        hayO = len(picos) > 1 and len(valles) > 1
        pk0, pk1, vl0, vl1 = (picos[0][1], picos[1][1], valles[0][1], valles[1][1]) if hayO else (math.nan,) * 4
        vSub, vBaj = subs[0][2] if subs else 0.0, bajs[0][2] if bajs else 0.0

        def nueve(d):
            fr = frenoC if d == 1 else frenoV
            r = [hechoB if d == 1 else hechoA, fr is not None and i - fr <= 200,
                 hayVol and (vSub > vBaj if d == 1 else vBaj > vSub),
                 _rompio(picos, 1, i, C) if d == 1 else _rompio(valles, -1, i, C),
                 vl0 > vl1 if d == 1 else pk0 < pk1, pk0 > pk1 if d == 1 else vl0 < vl1,
                 fuerza[i] * d > 0, act and toques >= MIN_TOQUES, False]
            if act:
                rg = (C - piso if d == 1 else techo - C) + aire * A
                r[8] = rg > 0 and (lejos_(techo if d == 1 else piso, meta(d), d) - C) * d >= 3 * rg
            return int(sum(map(bool, r)))
        nC, nV = nueve(1), nueve(-1)
        # ── las 4 etapas
        if nace:
            lado = 1 if origen == -1 else -1 if origen == 1 else 1 if nC >= nV else -1
        if act and nC - nV >= 2:
            lado = 1
        if act and nV - nC >= 2:
            lado = -1
        if rompeA:
            dirT = 1
        elif rompeB:
            dirT = -1
        elif not act and hayO:
            if pk0 > pk1 and vl0 > vl1 and C > vl0:
                dirT = 1
            elif pk0 < pk1 and vl0 < vl1 and C < pk0:
                dirT = -1
        etapa = (1 if lado == 1 else 3) if act else 2 if dirT == 1 else 4 if dirT == -1 else 0
        # ── las tres entradas
        senal, tipo, cal, es_mia = 0, 0, 0, False
        redondo = 10.0 ** (math.floor(math.log10(C)) - 2)

        def aparta(sl, nivel, d):
            x = (nivel - sl) * d
            return nivel - d * 0.5 * A if -0.1 * A <= x < 0.35 * A else sl

        def plan(d, extremo, a, b):
            sl = extremo - d * aire * A
            sl = C - d * A if (C - sl) * d < A else sl
            sl = aparta(sl, math.floor(sl / redondo + 0.5) * redondo, d)
            sl = aparta(sl, pdl[i] if d == 1 else pdh[i], d)
            rg = max((C - sl) * d, 1e-9)
            return sl, (a - C) * d / rg, (b - C) * d / rg

        def intenta(k, d, extremo, a, b):
            """Si pasa las condiciones, abre la operación de su libreta y la del usuario."""
            nonlocal senal, tipo, cal, es_mia
            sl, r1, r2 = plan(d, extremo, a, b)
            q, otro = (nC, nV) if d == 1 else (nV, nC)
            if grande[i] == d and q >= MIN_PRUEBAS and q > otro and r1 >= 1 and r2 >= MIN_META and ops[k].abre(d, C, sl, a, b, i):
                senal, tipo, cal, es_mia = d, k + 1, q, mia.abre(d, C, sl, a, b, i)

        def gira(d):
            return i > 0 and (C > h[i - 1] and C > O if d == 1 else C < l[i - 1] and C < O)
        if nace:
            rD, sD, tendencia = 0, 0, False
        if tendencia and i - rI > VELAS_R * 3:
            tendencia = False
        if sD and ((C - sX) * sD < 0 or i - sI > VELAS_R):
            sD = 0
        if sD:                                                # entrada 2: el test
            d = sD
            if (H - sPico if d == 1 else sPico - L) > 0:
                sPico, sRet, sVol, sN = (H, L, 0.0, 0) if d == 1 else (L, H, 0.0, 0)
            else:
                sRet, sVol, sN = (min(sRet, L) if d == 1 else max(sRet, H)), sVol + vr[i], sN + 1
            largo = (sPico - sX) * d
            cerca = (sPico - sRet) * d >= 0.5 * largo and (sRet - sX) * d > 0
            if act and not sHecho and largo >= A and sN >= 2 and cerca and gira(d) and (not hayVol or sVol / sN <= 1.0):
                sHecho = True
                a = sTecho if d == 1 else sPiso
                intenta(1, d, sX, a, lejos_(a, meta(d), d))
        if spring or upth:                                    # entrada 1: la trampa
            d = 1 if spring else -1
            maduro = toques >= MIN_TOQUES
            if maduro:
                sD, sX, sI, sVol, sN, sHecho, sPiso, sTecho = d, barrido, i, 0.0, 0, False, piso, techo
                sPico, sRet = (H, L) if d == 1 else (L, H)
            fuerte = tramo >= A1 and (C >= H - 0.3 * tramo if d == 1 else C <= L + 0.3 * tramo)
            if senal == 0 and maduro and fuerte:
                a = techo if d == 1 else piso
                intenta(0, d, barrido, a, lejos_(a, meta(d), d))
        if rompeA or rompeB:                                  # entrada 3: el retroceso después de salir
            sD = 0
            fuerza_v = not hayVol or max(vr[max(0, i - 3):i + 1]) >= 1.2
            rD = (1 if rompeA else -1) if fuerza_v and toques >= MIN_TOQUES else 0
            rB, rW, rI, rVol, rN = (techo if rompeA else piso), techo - piso, i, 0.0, 0
            rPico, rRet = (H, L) if rompeA else (L, H)
        elif rD:
            d = rD
            if (H - rPico if d == 1 else rPico - L) > 0:
                rPico, rRet, rVol, rN = (H, L, 0.0, 0) if d == 1 else (L, H, 0.0, 0)
            else:
                rRet, rVol, rN = (min(rRet, L) if d == 1 else max(rRet, H)), rVol + vr[i], rN + 1
            if (C - rB) * d < -0.5 * A or i - rI > VELAS_R:
                rD = 0
            elif (rPico - rB) * d >= rW:
                rD, tendencia = 0, True
            else:
                cerca = (rRet - rB) * d <= max(0.5 * A, 0.5 * (rPico - rB) * d)
                if rN >= 2 and cerca and gira(d) and (not hayVol or rVol / rN <= 1.0) and (C - rB) * d > 0:
                    a, ob, punta = rB + d * rW, objA if d == 1 else objB, min(rRet, rB) if d == 1 else max(rRet, rB)
                    b = a if ob != ob else lejos_(a, ob, d)
                    rD, tendencia = 0, True
                    if senal == 0:
                        intenta(2, d, punta, a, b)
        # ── Fibonacci del último tramo
        fNace, m = False, f0 + (f1 - f0) * 1.618
        if fD:
            if (L <= f0) if fD == 1 else (H >= f0):
                fD = 0
            elif not fToco and ((H >= m) if fD == 1 else (L <= m)):
                fToco = True
        hay = i > 0 and uH is not None and uL is not None and uL < uH
        sube, baja = hay and C > uH and c[i - 1] <= uH, hay and C < uL and c[i - 1] >= uL
        if (sube and (fD != 1 or fToco and uH != f1)) or (baja and (fD != -1 or fToco and uL != f1)):
            fD, f0, f1, fI = (1, uL, uH, uLi) if sube else (-1, uH, uL, uHi)
            fToco, fNace = (C - (f0 + (f1 - f0) * 1.618)) * fD >= 0, True
        if i >= 8:
            # Si hay empate manda la vela más nueva, como en TradingView
            if h[i - 4] >= h[i - 8:i - 4].max() and h[i - 4] > h[i - 3:i + 1].max():
                uH, uHi = h[i - 4], i - 4
            if l[i - 4] <= l[i - 8:i - 4].min() and l[i - 4] < l[i - 3:i + 1].min():
                uL, uLi = l[i - 4], i - 4
        quiero = 1 if etapa in (1, 2) else -1 if etapa else 0
        fotos.append(dict(i=i, c=C, etapa=etapa, origen=origen, nC=nC, nV=nV, act=act, piso=piso, techo=techo, toques=toques, volP=volP[i],
                          sen=senal if es_mia else 0, tipo=tipo, cal=cal, sl=mia.s, t1=mia.t1, t2=mia.t2, grande=int(grande[i]),
                          fD=fD, f0=f0, f1=f1, toco=fToco, nace=fNace, quiero=quiero, sD=sD, sHecho=sHecho, rD=rD, rB=rB,
                          cansa=_corto(subs, 1) if quiero == 1 else _corto(bajs, -1)))
    return fotos


def meta_fibo(s, k=1.618):
    return s["f0"] + (s["f1"] - s["f0"]) * k


def titulo(s):
    """El título del cartel del indicador."""
    return {1: "🟡 REACUMULACIÓN" if s["origen"] == 1 else "🟡 ACUMULACIÓN", 2: "🟢 SUBIDA", 4: "🔴 BAJADA",
            3: "🟠 REDISTRIBUCIÓN" if s["origen"] == -1 else "🟠 DISTRIBUCIÓN"}.get(s["etapa"], "⚪ SIN DATOS")


def que_hago(s, fmt=str):
    """La segunda línea del cartel del indicador."""
    q = s["quiero"]
    if q and s["grande"] != q:
        return "Espera: el mercado grande va al revés"
    if s["act"]:
        if s["sD"] == q:
            return "Espera la salida de la caja" if s["sHecho"] else "Barrió el borde: espera el test"
        return "Espera: la caja está verde" if s["toques"] < MIN_TOQUES else f"Espera la barrida en {fmt(s['piso'] if q == 1 else s['techo'])}"
    if s["rD"] and s["rD"] == q:
        return f"Espera el retroceso a {fmt(s['rB'])}"
    return f"Busca {'comprar' if q == 1 else 'vender'}, pero no persigas"
