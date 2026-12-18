"""Busqueda vectorizada del primer minuto que toca un nivel: primero en 1H (tabla dispersa), luego en 1m."""
import numpy as np


class Buscador:
    def __init__(self, M):
        self.M = M
        m1 = M.m1
        self.h1 = m1["h"]; self.l1 = m1["l"]
        self.nmin = len(self.h1)
        self.hix = np.repeat(np.arange(M.n), M.mend - M.m0)     # minuto -> vela 1H
        self.tabH = self._tabla(M.H)
        self.tabNL = self._tabla(-M.L)

    @staticmethod
    def _tabla(a):
        t = [a.copy()]
        k = 1
        while (1 << k) <= min(len(a), 64):
            p = t[-1]; h = 1 << (k - 1)
            t.append(np.maximum(p[:-h], p[h:]))
            k += 1
        return t

    def _min_en_hora(self, j, desde, lvl, up):
        """primer minuto de la vela j (>= desde) que toca; -1 si no."""
        M = self.M
        base = M.m0[j]
        idx = base[:, None] + np.arange(60)[None, :]
        ok = (idx < M.mend[j][:, None]) & (idx >= desde[:, None])
        idx = np.minimum(idx, self.nmin - 1)
        if up:
            hit = (self.h1[idx] >= lvl[:, None]) & ok
        else:
            hit = (self.l1[idx] <= lvl[:, None]) & ok
        any_ = hit.any(axis=1)
        return np.where(any_, base + hit.argmax(axis=1), -1)

    def primero(self, ini, jfin, lvl, up):
        """ini: minuto inicial (inclusivo); jfin: ultima vela 1H incluida. Devuelve minuto o -1."""
        M = self.M
        ini = np.asarray(ini, np.int64); jfin = np.asarray(jfin, np.int64); lvl = np.asarray(lvl, float)
        out = np.full(len(ini), -1, np.int64)
        if len(ini) == 0:
            return out
        j0 = self.hix[np.minimum(ini, self.nmin - 1)]
        r = self._min_en_hora(j0, ini, lvl, up)
        out[:] = r
        pend = (r < 0) & (j0 < jfin)
        if pend.any():
            ii = np.nonzero(pend)[0]
            lo = j0[ii] + 1; hi = jfin[ii]; L = lvl[ii]
            tab = self.tabH if up else self.tabNL
            Lc = L if up else -L
            pos = lo.copy()
            for k in range(len(tab) - 1, -1, -1):
                step = 1 << k
                cand = pos + step - 1
                okc = cand <= hi
                t = tab[k]
                v = t[np.minimum(pos, len(t) - 1)]
                mv = okc & (v < Lc)
                pos = np.where(mv, pos + step, pos)
            base = M.H if up else -M.L
            hitj = (pos <= hi) & (base[np.minimum(pos, M.n - 1)] >= Lc)
            jj = ii[hitj]
            if len(jj):
                out[jj] = self._min_en_hora(pos[hitj], np.zeros(len(jj), np.int64), L[hitj], up)
        return out
