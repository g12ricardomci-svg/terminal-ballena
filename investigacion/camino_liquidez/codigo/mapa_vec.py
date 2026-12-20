"""Mapa de zonas de mapa_liquidez.analizar(tf='1h') reescrito para correr en cada cierre de 1H.
Corte diario 22:00 UTC (preregistro §1). Sesiones por dia UTC de 'ahora' (= cierre de la vela).
Reproduce el orden de niveles de analizar para que 'tipos' salga identico."""
import os, sys, math, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from comun import TRAB, paso_redondo

ATR_N = 14
VENT = 3.0
TOL_EQ = 0.10
TOL_ZONA = 0.10
CAT = {"PDH": "PD", "PDL": "PD", "PWH": "PW", "PWL": "PW", "AsiaH": "SES", "AsiaL": "SES",
       "LonH": "SES", "LonL": "SES", "redondo": "RED"}


def cat(t):
    return "EQ" if t.startswith("EQ") else CAT[t]


def etq(t):
    return t[:3] if t in ("EQH1H", "EQL1H") else t


class SparseMax:
    def __init__(self, a, fn):
        self.fn = fn
        self.t = [a.copy()]
        k = 1
        while (1 << k) <= len(a):
            p = self.t[-1]
            h = 1 << (k - 1)
            self.t.append(fn(p[:-h], p[h:]))
            k += 1

    def q(self, i, j):     # inclusive i..j, i<=j
        k = (j - i + 1).bit_length() - 1
        t = self.t[k]
        return self.fn(t[i], t[j - (1 << k) + 1])


def pivotes_glob(H, L):
    n = len(H)
    ph = np.zeros(n, bool)
    pl = np.zeros(n, bool)
    if n >= 5:
        oh = np.maximum.reduce([H[0:n - 4], H[1:n - 3], H[3:n - 1], H[4:n]])
        ol = np.minimum.reduce([L[0:n - 4], L[1:n - 3], L[3:n - 1], L[4:n]])
        ph[2:n - 2] = H[2:n - 2] > oh
        pl[2:n - 2] = L[2:n - 2] < ol
    return ph, pl


class Mercado:
    def __init__(self, m, m1=None, hasta_min=None):
        self.m = m
        if m1 is None:
            z = np.load(f"{TRAB}/m1/{m}.npz")
            m1 = {k: z[k] for k in "tohlc"}
        t = m1["t"]
        if hasta_min is not None:          # datos cortados (para los controles)
            k = np.searchsorted(t, hasta_min, side="right")
            m1 = {kk: v[:k] for kk, v in m1.items()}
            t = m1["t"]
        self.m1 = m1
        hid = t // 60
        cortes = np.r_[0, np.nonzero(np.diff(hid))[0] + 1, len(t)]
        self.m0 = cortes[:-1]
        self.mend = cortes[1:]                       # minutos de la vela j: m0[j]..mend[j]-1
        self.T = hid[self.m0] * 60                   # apertura (minutos epoch)
        self.O = m1["o"][self.m0]
        self.H = np.maximum.reduceat(m1["h"], self.m0)
        self.L = np.minimum.reduceat(m1["l"], self.m0)
        self.C = m1["c"][self.mend - 1]
        n = len(self.T)
        self.n = n
        # dia (corte 22:00 UTC)
        dk = (self.T + 120) // 1440
        self.dk = dk
        dc = np.r_[0, np.nonzero(np.diff(dk))[0] + 1, n]
        self.d0, self.d1 = dc[:-1], dc[1:] - 1          # primera / ultima vela 1H del dia
        self.D = np.repeat(np.arange(len(self.d0)), np.diff(dc))
        self.dkey = dk[self.d0]
        self.dh = np.maximum.reduceat(self.H, self.d0)
        self.dl = np.minimum.reduceat(self.L, self.d0)
        self.do = self.O[self.d0]
        self.dcl = self.C[self.d1]
        nd = len(self.d0)
        # TR diario como pandas (max con skipna)
        pc = np.r_[np.nan, self.dcl[:-1]]
        tr = np.nanmax(np.vstack([self.dh - self.dl, np.abs(self.dh - pc), np.abs(self.dl - pc)]), axis=0)
        self.dtr = tr
        atr = np.full(nd, np.nan)
        for D in range(1, nd):
            a = max(0, D - ATR_N)
            atr[D] = float(np.mean(tr[a:D])) if True else 0
        self.atr_d = atr                              # ATR conocido durante el dia D (dias completos < D)
        # semana ISO de la fecha del dia
        fechas = [dt.date(1970, 1, 1) + dt.timedelta(days=int(k)) for k in self.dkey]
        iso = [f.isocalendar() for f in fechas]
        self.wkey = np.array([y * 100 + w for y, w, _ in iso])
        self.fechas = fechas
        # semanas: indice de semana por dia
        wc = np.r_[0, np.nonzero(np.diff(self.wkey))[0] + 1, nd]
        self.w0d, self.w1d = wc[:-1], wc[1:] - 1      # primer/ultimo dia de cada semana
        self.Wd = np.repeat(np.arange(len(self.w0d)), np.diff(wc))
        self.wh = np.array([self.dh[a:b + 1].max() for a, b in zip(self.w0d, self.w1d)])
        self.wl = np.array([self.dl[a:b + 1].min() for a, b in zip(self.w0d, self.w1d)])
        # tablas de maximos/minimos 1H
        self.smax = SparseMax(self.H, np.maximum)
        self.smin = SparseMax(self.L, np.minimum)
        self.ph, self.pl = pivotes_glob(self.H, self.L)
        # 4H (origen epoch)
        b4 = self.T // 240
        c4 = np.r_[0, np.nonzero(np.diff(b4))[0] + 1, n]
        self.q0, self.q1 = c4[:-1], c4[1:] - 1        # primera/ultima 1H del bloque 4H
        self.Q = np.repeat(np.arange(len(self.q0)), np.diff(c4))
        self.T4 = b4[self.q0] * 240
        self.H4 = np.maximum.reduceat(self.H, self.q0)
        self.L4 = np.minimum.reduceat(self.L, self.q0)
        self.C4 = self.C[self.q1]
        self.ph4, self.pl4 = pivotes_glob(self.H4, self.L4)
        # sesiones: hora y fecha UTC de cada vela
        self.hora = (self.T // 60) % 24
        self.fecha_utc = self.T // 1440
        # extremos acumulados del dia hasta cada vela (para PD y posicion)
        self.Hlist = self.H.tolist(); self.Llist = self.L.tolist()
        self.Tlist = self.T.tolist()

    # --------------------------------------------------------------- utilidades
    def primer_cruce(self, a, i, nivel, alto):
        """primera vela 1H j en [a, i] con H>nivel (alto) o L<nivel; None si no hay."""
        if a > i:
            return None
        if alto:
            if self.smax.q(a, i) <= nivel:
                return None
            seg = self.H[a:i + 1] > nivel
        else:
            if self.smin.q(a, i) >= nivel:
                return None
            seg = self.L[a:i + 1] < nivel
        return a + int(np.argmax(seg))

    def paso(self, i):
        D = self.D[i]
        return paso_redondo(self.m, self.dcl[D - 1] if D >= 1 else self.C[i])

    # --------------------------------------------------------------- niveles
    def niveles(self, i):
        """Lista de niveles en el orden de analizar. Cada nivel: [tipo, precio, alto, t_cruce(o None), t_form]."""
        D = int(self.D[i])
        atr = float(self.atr_d[D])
        H, L, T = self.H, self.L, self.T
        out = []
        # PD
        if D >= 1:
            a = int(self.d0[D])
            ph_, pl_ = float(self.dh[D - 1]), float(self.dl[D - 1])
            pa, pb = int(self.d0[D - 1]), int(self.d1[D - 1])
            jf_h = pa + int(np.argmax(H[pa:pb + 1] == ph_))
            jf_l = pa + int(np.argmax(L[pa:pb + 1] == pl_))
            jc = self.primer_cruce(a, i, ph_, True)
            out.append(["PDH", ph_, True, jc, T[jf_h]])
            jc = self.primer_cruce(a, i, pl_, False)
            out.append(["PDL", pl_, False, jc, T[jf_l]])
        # PW: semana previa presente en los datos
        W = int(self.Wd[D])
        if W >= 1:
            wa, wb = int(self.w0d[W - 1]), int(self.w1d[W - 1])
            fa, fb = int(self.d0[wa]), int(self.d1[wb])
            whh, wll = float(self.wh[W - 1]), float(self.wl[W - 1])
            jf_h = fa + int(np.argmax(H[fa:fb + 1] == whh))
            jf_l = fa + int(np.argmax(L[fa:fb + 1] == wll))
            a = fb + 1
            out.append(["PWH", whh, True, self.primer_cruce(a, i, whh, True), T[jf_h]])
            out.append(["PWL", wll, False, self.primer_cruce(a, i, wll, False), T[jf_l]])
        # sesiones de hoy (fecha UTC de 'ahora' = cierre de la vela i)
        ahora = int(T[i]) + 60
        hoy = ahora // 1440
        hora_ahora = (ahora // 60) % 24
        for nom, (s0, s1) in (("Asia", (0, 7)), ("Lon", (7, 12))):
            ini = hoy * 1440 + s0 * 60
            fin = hoy * 1440 + s1 * 60
            ja = int(np.searchsorted(T, ini, "left"))
            jb = min(int(np.searchsorted(T, fin, "left")) - 1, i)
            if ja > jb:
                continue
            sh = float(self.smax.q(ja, jb)); sl = float(self.smin.q(ja, jb))
            jf_h = ja + int(np.argmax(H[ja:jb + 1] == sh))
            jf_l = ja + int(np.argmax(L[ja:jb + 1] == sl))
            if hora_ahora >= s1:
                ch = self.primer_cruce(jb + 1, i, sh, True)
                cl = self.primer_cruce(jb + 1, i, sl, False)
            else:
                ch = cl = None
            out.append([nom + "H", sh, True, ch, T[jf_h]])
            out.append([nom + "L", sl, False, cl, T[jf_l]])
        # EQ 1H (120 velas)
        tol = TOL_EQ * atr
        lo = max(0, i - 119)
        nwin = i - lo + 1
        cand = range(lo + 2, i - 1) if nwin >= 5 else range(0)
        hs = [j for j in cand if self.ph[j]] if nwin >= 5 else []
        ls = [j for j in cand if self.pl[j]] if nwin >= 5 else []
        # nota: en la ventana, la posicion p es pivote si 2<=p<=len-3 -> j en [lo+2, i-2]
        for alto, pos, nom in ((True, hs, "EQH1H"), (False, ls, "EQL1H")):
            vals = H if alto else L
            for grupo in self._iguales([float(vals[j]) for j in pos], pos, tol):
                ext = max(float(vals[j]) for j in grupo) if alto else min(float(vals[j]) for j in grupo)
                jm = max(grupo)
                jc = self.primer_cruce(jm + 1, i, ext, alto)
                out.append([nom, ext, alto, jc, T[jm]])
        # EQ 4H (120 velas 4H, la ultima parcial)
        K = int(self.Q[i])
        lo4 = max(0, K - 119)
        n4 = K - lo4 + 1
        a4 = int(self.q0[K])
        h4K = float(self.smax.q(a4, i)); l4K = float(self.smin.q(a4, i))
        H4 = self.H4; L4 = self.L4
        def h4(q):
            return h4K if q == K else float(H4[q])
        def l4(q):
            return l4K if q == K else float(L4[q])
        hs4, ls4 = [], []
        if n4 >= 5:
            for q in range(lo4 + 2, K - 1):
                if q <= K - 3:
                    if self.ph4[q]:
                        hs4.append(q)
                    if self.pl4[q]:
                        ls4.append(q)
                else:  # q == K-2: vecino K parcial
                    v = float(H4[q]); o = max(float(H4[q - 2]), float(H4[q - 1]), float(H4[q + 1]), h4K)
                    if v > o:
                        hs4.append(q)
                    v = float(L4[q]); o = min(float(L4[q - 2]), float(L4[q - 1]), float(L4[q + 1]), l4K)
                    if v < o:
                        ls4.append(q)
        for alto, pos, nom in ((True, hs4, "EQH4H"), (False, ls4, "EQL4H")):
            for grupo in self._iguales([h4(q) if alto else l4(q) for q in pos], pos, tol):
                ext = max(h4(q) for q in grupo) if alto else min(l4(q) for q in grupo)
                qm = max(grupo)
                # cruce en velas 4H posteriores (incluida la parcial) -> se busca en 1H y se lleva al bloque 4H
                if qm + 1 <= K:
                    j = self.primer_cruce(int(self.q0[qm + 1]), i, ext, alto)
                    jc = None if j is None else ("4H", int(self.Q[j]))
                else:
                    jc = None
                out.append([nom, ext, alto, jc, int(self.T4[qm])])
        return out, atr

    @staticmethod
    def _iguales(valores, posiciones, tol):
        orden = sorted(zip(valores, posiciones))
        grupos, act = [], []
        for v, p in orden:
            if act and v - act[0][0] > tol:
                grupos.append(act)
                act = []
            act.append((v, p))
        if act:
            grupos.append(act)
        return [[p for _, p in g] for g in grupos if len(g) >= 2]

    def t_cruce(self, jc):
        if jc is None:
            return None
        if isinstance(jc, tuple):
            return int(self.T4[jc[1]])
        return int(self.T[jc])

    def mapa(self, i):
        """Devuelve dict como analizar: precio, atr, arriba, abajo (zonas con precio, fuerza, tipos, d_atr)
        y extras: niveles vivos con t_form, barridos con su lado y hora."""
        niv, atr = self.niveles(i)
        precio = float(self.C[i])
        t_bar = int(self.T[i]) - 24 * 60
        vivos, barridos, cruces = [], [], []
        for n in niv:
            tc = self.t_cruce(n[3])
            if tc is None:
                vivos.append(n)
            else:
                cruces.append((n[2], tc))
                if tc >= t_bar:
                    barridos.append(etq(n[0]))
        paso = self.paso(i)
        lo_, hi_ = precio - VENT * atr, precio + VENT * atr
        k0, k1 = int(np.ceil(lo_ / paso - 1e-9)), int(np.floor(hi_ / paso + 1e-9))
        vivos += [["redondo", round(k * paso, 10), None, None, None] for k in range(k0, k1 + 1)]
        vivos = [n for n in vivos if abs(n[1] - precio) <= VENT * atr]
        nv = sorted(vivos, key=lambda n: n[1])
        grupos, act = [], []
        for n in nv:
            if act and n[1] - act[0][1] > TOL_ZONA * atr:
                grupos.append(act)
                act = []
            act.append(n)
        if act:
            grupos.append(act)
        zs = []
        for g in grupos:
            no_red = [n for n in g if n[0] != "redondo"]
            p = np.mean([n[1] for n in (no_red or g)])
            cats = {cat(n[0]) for n in g}
            tipos = []
            for n in g:
                e = etq(n[0])
                if e not in tipos:
                    tipos.append(e)
            tf = [n[4] for n in no_red]
            zs.append({"precio": float(p), "fuerza": min(3, len(cats)), "tipos": tipos,
                       "d_atr": (p - precio) / atr, "t_form": min(tf) if tf else None})
        arriba = sorted([z for z in zs if z["precio"] > precio], key=lambda z: z["d_atr"])
        abajo = sorted([z for z in zs if z["precio"] < precio], key=lambda z: -z["d_atr"])
        return {"precio": precio, "atr": atr, "arriba": arriba, "abajo": abajo,
                "barridos": list(dict.fromkeys(barridos)), "cruces": cruces, "paso": paso}
