"""E0: reconstrucción 'a mano' (Python puro, bucles minuto a minuto, sin numpy vectorizado ni el motor)
de 3 operaciones por hipótesis base (primera, última y una al azar de DECIDIR). Compara al pip con el motor.
Uso: python3 -I e0_mano.py ETIQUETA_OPS"""
import sys, os, math, random, datetime as dt
import numpy as np
import pandas as pd

SP = "/tmp/claude-0/-home-user/731f5f26-ec21-529d-8962-1daacd4b30b5/scratchpad"
TRAB = SP + "/regimenes/trabajo"
RES = SP + "/regimenes/res"
CRIPTO = ("BTCUSDT", "ETHUSDT")
MAY = ("EURUSD", "GBPUSD", "AUDUSD", "NZDUSD", "USDJPY", "USDCHF", "USDCAD")
CRU = ("EURGBP", "EURJPY", "EURCHF", "EURAUD", "EURCAD", "GBPJPY", "GBPCHF", "GBPAUD", "AUDJPY", "AUDNZD",
       "CADJPY", "NZDJPY")


def ts(mn):
    return dt.datetime.fromtimestamp(mn * 60, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")


def pipv(m):
    return 0.01 if "JPY" in m else 0.0001


def spr_de(m):
    t = {"EURUSD": 1.2, "GBPUSD": 1.5, "USDJPY": 1.5, "AUDUSD": 1.8, "NZDUSD": 1.8, "USDCAD": 1.8, "USDCHF": 1.8,
         "USDSGD": 4, "USDNOK": 30, "USDSEK": 30, "USDMXN": 60, "USDZAR": 100}
    if m == "BTCUSDT": return 20.0
    if m == "ETHUSDT": return 2.0
    if m in t: return t[m] * pipv(m)
    return (3.0 if "JPY" in m else 2.5) * pipv(m)


def sl_de(m, p):
    if m in CRIPTO: return 0.0002 * p
    return (0.2 if m in MAY else 0.5) * pipv(m)


def dia_de(mn, m):
    d = (mn + 120) // 1440
    if m not in CRIPTO:
        w = (d + 3) % 7
        if w == 5: d += 2
        elif w == 6: d += 1
    return d


class Datos:
    def __init__(self, m, corte):
        z = np.load(f"{SP}/camino/trabajo/m1/{m}.npz")
        t = z["t"].tolist()
        import bisect
        n = bisect.bisect_left(t, corte)
        self.t = t[:n]; self.o = z["o"][:n].tolist(); self.h = z["h"][:n].tolist()
        self.l = z["l"][:n].tolist(); self.c = z["c"][:n].tolist()
        self.m = m
        self.pos = {x: i for i, x in enumerate(self.t)}
        # diarias
        dd = {}
        for i, x in enumerate(self.t):
            k = dia_de(x, m)
            if k not in dd:
                dd[k] = [self.o[i], self.h[i], self.l[i], self.c[i], 1]
            else:
                r = dd[k]; r[1] = max(r[1], self.h[i]); r[2] = min(r[2], self.l[i]); r[3] = self.c[i]; r[4] += 1
        self.dias = [(k, *v) for k, v in sorted(dd.items()) if v[4] >= 300]
        # 4H completas
        bb = {}
        for i, x in enumerate(self.t):
            k = (x + 120) // 240
            if k not in bb:
                bb[k] = [self.o[i], self.h[i], self.l[i], self.c[i], 1, i, i]
            else:
                r = bb[k]; r[1] = max(r[1], self.h[i]); r[2] = min(r[2], self.l[i]); r[3] = self.c[i]; r[4] += 1; r[6] = i
        self.b4 = [(k * 240 - 120, *v) for k, v in sorted(bb.items()) if v[4] >= 192]
        # ATR(4H) Wilder
        self.atr4 = []
        a = None
        for j, b in enumerate(self.b4):
            H, L = b[2], b[3]
            tr = H - L if j == 0 else max(H - L, abs(H - self.b4[j - 1][4]), abs(L - self.b4[j - 1][4]))
            a = tr if a is None else a + (tr - a) / 14.0
            self.atr4.append(a)
        self.reg = self._regimen()

    def _regimen(self):
        C = [x[4] for x in self.dias]; H = [x[2] for x in self.dias]; L = [x[3] for x in self.dias]
        n = len(C)
        atr = []; pdi_s = None; adx = []
        a = sp = sm = ax = None
        for k in range(n):
            if k == 0:
                tr = H[0] - L[0]; pdm = mdm = 0.0
            else:
                tr = max(H[k] - L[k], abs(H[k] - C[k - 1]), abs(L[k] - C[k - 1]))
                up = H[k] - H[k - 1]; dn = L[k - 1] - L[k]
                pdm = up if (up > dn and up > 0) else 0.0
                mdm = dn if (dn > up and dn > 0) else 0.0
            a = tr if a is None else a + (tr - a) / 14
            sp = pdm if sp is None else sp + (pdm - sp) / 14
            sm = mdm if sm is None else sm + (mdm - sm) / 14
            pdi = 100 * sp / a; mdi = 100 * sm / a
            dx = 100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi > 0 else 0.0
            ax = dx if ax is None else ax + (dx - ax) / 14
            atr.append(a); adx.append(ax)
        out = {}
        for k in range(n):
            r = {"valido": k >= 249, "adx": adx[k], "atr": atr[k]}
            if k >= 20:
                den = sum(abs(C[i] - C[i - 1]) for i in range(k - 19, k + 1))
                r["er"] = abs(C[k] - C[k - 20]) / den if den > 0 else 0.0
                r["dir"] = (C[k] > C[k - 20]) - (C[k] < C[k - 20])
            if k >= 249:
                x = atr[k] / C[k]
                r["pct"] = 100.0 * sum(1 for i in range(k - 249, k + 1) if atr[i] / C[i] <= x) / 250
            if k >= 6:
                r["nr7"] = (H[k] - L[k]) <= min(H[i] - L[i] for i in range(k - 6, k + 1))
            r["H"], r["L"], r["dia"] = H[k], L[k], self.dias[k][0]
            out[k] = r
        return out

    def reg_de_dia(self, D):
        k = None
        for j, x in enumerate(self.dias):
            if x[0] < D: k = j
            else: break
        return self.reg[k]

    def primer_ge(self, target):
        import bisect
        return bisect.bisect_left(self.t, target)

    def lineas(self, i, marca):
        s = []
        for j in range(max(i - 1, 0), min(i + 2, len(self.t))):
            s.append(f"{'>' if j == i else ' '} {ts(self.t[j])}  O {self.o[j]:.6g} H {self.h[j]:.6g} L {self.l[j]:.6g} "
                     f"C {self.c[j]:.6g}{'   (' + marca + ')' if j == i else ''}")
        return s


def viernes_2055(tf):
    dn = tf // 1440
    w = (dn + 3) % 7
    return (dn + (4 - w) % 7) * 1440 + 1255


def forzada(Dt, target, motivo):
    e = Dt.primer_ge(target)
    if e < len(Dt.t) and Dt.t[e] - target <= 60:
        return (e, e, Dt.o[e], motivo)
    return (e, e - 1, Dt.c[e - 1], motivo)


def recorrer(Dt, m, f, d, fill, sli, SL, TP, forz, solo_sl_primer=False):
    spr = spr_de(m); sd = sl_de(m, fill)
    fz = min(forz, key=lambda z: z[0])
    for x in range(f, max(fz[0], f + 1)):
        if d > 0:
            hsl = Dt.l[x] <= SL; htp = TP is not None and Dt.h[x] >= TP
        else:
            hsl = Dt.h[x] + spr >= SL; htp = TP is not None and Dt.l[x] + spr <= TP
        if solo_sl_primer and x == f:
            htp = False
        if hsl:
            if d > 0:
                sal = (min(SL, Dt.o[x]) if x > f else SL) - 2 * sd
            else:
                sal = (max(SL, Dt.o[x] + spr) if x > f else SL) + 2 * sd
            return x, sal, "SL", 2 * sd
        if htp:
            return x, (TP - sd if d > 0 else TP + sd), "TP", sd
    _, x, pb, mot = fz
    return x, (pb - sd if d > 0 else pb + spr + sd), mot, sd


def rehacer(Dt, m, op):
    """Rehace la operación desde cero y devuelve dict + texto."""
    spr = spr_de(m)
    txt = []
    if op.variante.startswith("HV"):
        D = int(op.i)
        r = Dt.reg_de_dia(D)
        Hy, Ly = r["H"], r["L"]
        txt.append(f"Día D {ts(D * 1440)[:10]}: régimen a D-1 ({ts(r['dia'] * 1440)[:10]}): pctATR={r['pct']:.1f} "
                   f"NR7={r['nr7']} -> COMPRESIÓN={r['pct'] <= 20} ; H(D-1)={Hy} L(D-1)={Ly}")
        w = (D + 3) % 7
        ini = D * 1440 - 60 if w != 0 else D * 1440
        fin = D * 1440 + 1255
        f = None
        for x in range(Dt.primer_ge(ini), Dt.primer_ge(fin)):
            tl = Dt.h[x] + spr >= Hy; tsh = Dt.l[x] <= Ly
            if tl or tsh:
                f = x
                d = (1 if (Hy - (Dt.o[x] + spr)) <= (Dt.o[x] - Ly) else -1) if (tl and tsh) else (1 if tl else -1)
                break
        sd = sl_de(m, Dt.o[f])
        fill = max(Hy, Dt.o[f] + spr) + 2 * sd if d > 0 else min(Ly, Dt.o[f]) - 2 * sd
        SL = Ly if d > 0 else Hy
        R = Hy - Ly + spr
        TP = fill + d * 2 * R
        x, sal, mot, slo = recorrer(Dt, m, f, d, fill, 2 * sd, SL, TP, [forzada(Dt, fin, "tiempo")], True)
        sli = 2 * sd
        Rp = R
    else:
        # vela de señal
        # se busca la 4H cuyo cierre (o 23:00 si cierra a las 22:00) lleva al minuto de entrada
        cand = [q for q, b in enumerate(Dt.b4) if
                Dt.primer_ge(b[0] + 240 + (60 if (b[0] + 240) % 1440 == 1320 else 0)) == int(op.f)]
        j = cand[0]
        b = Dt.b4[j]
        C = b[4]
        prev = Dt.b4[j - 20:j]
        hi20 = max(x[2] for x in prev); lo20 = min(x[3] for x in prev)
        sma = sum(x[4] for x in Dt.b4[j - 19:j + 1]) / 20
        atr = Dt.atr4[j]
        D = dia_de(b[0], m)
        r = Dt.reg_de_dia(D)
        if op.variante.startswith("HT"):
            d = 1 if C > hi20 else -1
            txt.append(f"Vela 4H {ts(b[0])} (n={b[5]} min): C={C} hi20={hi20} lo20={lo20} ATR14={atr:.6g}")
            txt.append(f"Régimen a D-1 ({ts(r['dia'] * 1440)[:10]}): ER20={r['er']:.3f} ADX14={r['adx']:.1f} dir={r['dir']} "
                       f"-> TENDENCIA={r['er'] >= .35 and r['adx'] >= 25}; señal {'COMPRA' if d > 0 else 'VENTA'}")
            dist = 2 * atr; TP = None; nmax = 30
        else:
            z = (C - sma) / atr
            d = 1 if z <= -2 else -1
            txt.append(f"Vela 4H {ts(b[0])} (n={b[5]} min): C={C} SMA20={sma:.6g} ATR14={atr:.6g} z={z:.3f}")
            txt.append(f"Régimen a D-1 ({ts(r['dia'] * 1440)[:10]}): ER20={r['er']:.3f} ADX14={r['adx']:.1f} "
                       f"-> RANGO={r['er'] <= .2 and r['adx'] <= 20}; señal {'COMPRA' if d > 0 else 'VENTA'}")
            dist = 1.5 * atr; TP = sma; nmax = 12
        f = int(op.f)
        sd = sl_de(m, Dt.o[f])
        fill = Dt.o[f] + spr + sd if d > 0 else Dt.o[f] - sd
        SL = fill - dist if d > 0 else fill + dist
        forz = [forzada(Dt, viernes_2055(Dt.t[f]), "viernes")]
        if j + nmax < len(Dt.b4):
            e = Dt.b4[j + nmax][7] + 1
            forz.append((e, e - 1, Dt.c[e - 1], "tiempo"))
        if op.variante.startswith("HT"):
            for q in range(j + 1, min(j + nmax, len(Dt.b4))):
                lo10 = min(x[3] for x in Dt.b4[q - 10:q]); hi10 = max(x[2] for x in Dt.b4[q - 10:q])
                if (d > 0 and Dt.b4[q][4] < lo10) or (d < 0 and Dt.b4[q][4] > hi10):
                    e = Dt.b4[q][7] + 1
                    forz.append((e, e, Dt.o[e], "canal"))
                    break
        x, sal, mot, slo = recorrer(Dt, m, f, d, fill, sd, SL, TP, forz)
        sli = sd
        Rp = dist
    nn = (Dt.t[x] - 1260) // 1440 - (Dt.t[f] - 1260) // 1440
    neto = d * (sal - fill) - nn * spr
    coste = spr + sli + slo + nn * spr
    txt.append(f"Entrada {ts(Dt.t[f])} {'compra' if d > 0 else 'venta'} a {fill:.6f} | SL {SL:.6f} | "
               f"TP {('-' if TP is None else f'{TP:.6f}')} | 1R = {Rp:.6g}")
    txt += Dt.lineas(f, "entrada")
    txt.append(f"Salida {ts(Dt.t[x])} por {mot} a {sal:.6f}; noches {nn}")
    txt += Dt.lineas(x, "salida")
    txt.append(f"Bruto {(neto + coste) / Rp:+.4f} R ; coste {coste / Rp:.4f} R ({coste / pipv(m) if m not in CRIPTO else coste:.2f} "
               f"{'pips' if m not in CRIPTO else '$'}) ; neto {neto / Rp:+.4f} R")
    return {"f": f, "x": x, "d": d, "ent": fill, "sal": sal, "neto_p": neto, "coste_p": coste, "motivo": mot}, txt


if __name__ == "__main__":
    et = sys.argv[1]
    ops = pd.read_pickle(f"{TRAB}/ops_{et}.pkl")
    ops = ops[ops.t_ent >= 21038400]          # 2010-01-01 (los días pre-2010 son calentamiento)
    rnd = random.Random(20261219)
    lineas = ["# E0 · Reconstrucción a mano (3 por hipótesis base) — motor vs Python puro", ""]
    tot = ok = 0
    for v in ("HT_base", "HR_base", "HV_base"):
        o = ops[ops.variante == v].sort_values(["t_ent", "mkt"])
        lineas.append(f"## {v}: {len(o)} operaciones en DECIDIR; primera {ts(int(o.t_ent.iloc[0]))} {o.mkt.iloc[0]}, "
                      f"última {ts(int(o.t_ent.iloc[-1]))} {o.mkt.iloc[-1]}")
        elegidas = [("primera", o.iloc[0]), ("última", o.iloc[-1]), ("al azar", o.iloc[rnd.randrange(len(o))])]
        cache = {}
        for nom, op in elegidas:
            m = op.mkt
            if m not in cache:
                cache[m] = Datos(m, 25781760)   # corte 2019-01-08 00:00 UTC (igual que la corrida DECIDIR)
            r, txt = rehacer(cache[m], m, op)
            dif = max(abs(r["ent"] - op.ent), abs(r["sal"] - op.sal), abs(r["neto_p"] - op.neto_p),
                      abs(r["coste_p"] - op.coste_p))
            igual = (r["f"] == op.f and r["x"] == op.x and r["d"] == op.dir and r["motivo"] == op.motivo and
                     dif < 1e-9 * max(1, abs(op.ent)))
            tot += 1; ok += igual
            lineas.append(f"### {nom}: {m} — {'COINCIDE' if igual else 'NO COINCIDE'} (máx dif {dif:.2e})")
            lineas.append(f"Motor: entrada {ts(int(op.t_ent))} dir {op.dir:+d} a {op.ent:.6f}, salida {ts(int(op.t_sal))} "
                          f"{op.motivo} a {op.sal:.6f}, neto {op.neto_p / op.R_p:+.4f} R, coste {op.coste_p / op.R_p:.4f} R")
            lineas.append("```")
            lineas += txt
            lineas.append("```")
        lineas.append("")
    lineas.insert(1, f"**Resultado: {ok}/{tot} operaciones coinciden al pip (dif < 1e-9).**")
    open(f"{RES}/e0_mano.md", "w").write("\n".join(lineas) + "\n")
    print(f"{ok}/{tot}")
