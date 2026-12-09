# -*- coding: utf-8 -*-
"""
🧭 BRUJULA de la jefa (lo mismo que la de TradingView, en el bot): TODO unido en una sola direccion por temporalidad
(15m, 1H, 4H y 1D), con su % de acierto REAL medido en el propio historial y hasta donde llega (+1 / +2 ATR).
Votos (las piezas que pasaron el examen con precios reales):
  ⭐ COMBO abierto (3, solo 1H) · Mil ojos: EMA 50 de esta temporalidad y de las mayores (1) ·
  Ruptura real de ~1 dia (1) · Efecto noche en indices y oro (0,5, intradia)
+ 🚦 semaforo de sensores (sensores_combo) para esa direccion.
El % no es inventado: con el historial se mira, cada 4 velas, que direccion daba la brujula y si a H velas el precio
habia ido hacia ese lado (por fuerza: debil / media / fuerte), y cuantas velas tardo en tocar +1 ATR.
Avisa por Telegram cada vez que un mercado/temporalidad pasa a ✅ DIRECCION CORRECTA (igual que el grafico).
"""
import time

import numpy as np
import pandas as pd

import ballena_dorada as bd
import sensores_combo as sc

TFS = {  # tf: (velas a examinar H, velas de la ruptura, temporalidades mayores)
    "15m": (32, 96, ("1h", "4h", "1D")),
    "1h": (8, 24, ("4h", "1D", "W-MON")),
    "4h": (2, 6, ("1D", "W-MON")),
    "1d": (5, 20, ("W-MON",)),
}
NOMBRE_TF = {"15m": "15m", "1h": "1H", "4h": "4H", "1d": "1D"}
CADA_H = 4


def _atr(df, n=14):
    h, l, c = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return pd.Series(tr, index=df.index).rolling(n, min_periods=5).mean().to_numpy()


def _rs(df, regla):
    return df.resample(regla, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def _tend(df, regla, idx):
    """Tendencia (cierre sobre/bajo la EMA 50) de la temporalidad mayor YA CERRADA, en el indice de la base."""
    hi = _rs(df, regla)
    if hi is None or len(hi) < 20:
        return np.zeros(len(idx))
    s = np.sign(hi["close"] - hi["close"].ewm(span=50).mean()).shift(1)
    return s.reindex(s.index.union(idx)).ffill().reindex(idx).fillna(0).to_numpy()


def votos(df, tf, fam, d1=None):
    """Suma de votos por vela (sin el COMBO) y su maximo posible."""
    H, N, mayores = TFS[tf]
    c = df["close"].astype(float)
    idx = df.index
    ojos = np.sign(c - c.ewm(span=50).mean()).to_numpy()
    for regla in mayores:
        base = d1 if (regla in ("1D", "W-MON") and d1 is not None and len(d1)) else df
        ojos = ojos + _tend(base, regla, idx)
    v_ojos = np.sign(ojos)
    hi = df["high"].rolling(N).max().shift(1).to_numpy()
    lo = df["low"].rolling(N).min().shift(1).to_numpy()
    cc = c.to_numpy()
    rup = np.zeros(len(cc))
    d, ini = 0.0, -10 ** 9
    for i in range(len(cc)):
        if cc[i] > hi[i]:
            d, ini = 1.0, i
        elif cc[i] < lo[i]:
            d, ini = -1.0, i
        rup[i] = d if i - ini <= N else 0.0
    intradia = tf != "1d"
    noche = np.zeros(len(cc))
    if intradia and fam in ("indice", "oro"):
        h_ = idx.hour
        noche = ((h_ >= 20) | (h_ < 14)).astype(float)
    S = v_ojos + rup + 0.5 * noche
    W = 2.0 + (0.5 if intradia and fam in ("indice", "oro") else 0.0)
    return S, W


def examen(df, S, W, H, paso=4):
    """Acierto real por fuerza (0 debil, 1 media, 2 fuerte) y velas hasta +1 ATR."""
    c, h, l = (df[k].to_numpy(float) for k in ("close", "high", "low"))
    a = _atr(df)
    st = {b: dict(n=0, hit=0, llega=0, velas=0) for b in range(3)}
    for i in range(60, len(c) - max(H, 4 * H), paso):
        if abs(S[i]) < 1 or not a[i] > 0:
            continue
        d = np.sign(S[i])
        f = abs(S[i]) / W * 100
        b = 2 if f >= 55 else (1 if f >= 30 else 0)
        st[b]["n"] += 1
        st[b]["hit"] += d * (c[i + H] - c[i]) > 0
        meta = c[i] + d * a[i]
        for k in range(i + 1, i + 4 * H + 1):
            if (h[k] >= meta) if d > 0 else (l[k] <= meta):
                st[b]["llega"] += 1
                st[b]["velas"] += k - i
                break
    return st


def leer(df, tf, fam, nombre, d1=None, combo_dir=0, ahora=None):
    """Lectura de la brujula en la ultima vela cerrada de esta temporalidad."""
    if df is None or len(df) < 120:
        return None
    H = TFS[tf][0]
    S, W = votos(df, tf, fam, d1)
    st = examen(df, S, W, H)
    s_ult = S[-1] + (3 * combo_dir if tf == "1h" else 0)
    W_ult = W + (3 if tf == "1h" and combo_dir else 0)
    d = int(np.sign(s_ult)) if abs(s_ult) >= 1 else 0
    fza = abs(s_ult) / W_ult * 100
    b = 2 if fza >= 55 else (1 if fza >= 30 else 0)
    e = st[b]
    acierto = 100 * e["hit"] / e["n"] if e["n"] >= 20 else None
    velas1 = e["velas"] / e["llega"] if e["llega"] else None
    llega = 100 * e["llega"] / e["n"] if e["n"] else None
    c = float(df["close"].iloc[-1])
    a = float(_atr(df)[-1])
    pts = n_sen = None
    if d:
        try:
            pts, n_sen, _t = sc.semaforo(d, nombre, df.index[-1])
        except Exception:  # noqa: BLE001
            pts = None
    frena = pts is not None and pts < sc.MINIMO
    correcta = bool(d) and b >= 1 and not frena and (acierto is None or acierto > 50)
    return dict(tf=tf, dir=d, fza=fza, b=b, acierto=acierto, n=e["n"], velas1=velas1, llega=llega, c=c, atr=a,
                m1=c + d * a, m2=c + 2 * d * a, st=c - d * a, sensores=pts, correcta=correcta, frena=frena)


def linea(L):
    if L is None:
        return "sin datos"
    if not L["dir"]:
        return "· sin dirección"
    fl = "▲" if L["dir"] > 0 else "▼"
    ac = f"{L['acierto']:.0f}%" if L["acierto"] is not None else "midiendo"
    return f"{fl} {ac}" + (" ✅" if L["correcta"] else "")


def texto_mercado(nombre, lect):
    partes = [f"{NOMBRE_TF[tf]} {linea(lect.get(tf))}" for tf in TFS]
    buenas = [lect[tf] for tf in ("1h", "4h", "15m", "1d") if lect.get(tf) and lect[tf]["correcta"]]
    t = f"• {nombre}: " + " · ".join(partes)
    if buenas:
        L = buenas[0]
        pc = lambda x: f"{100 * (x / L['c'] - 1):+.2f}%".replace(".", ",")
        t += (f"\n   🎯 {NOMBRE_TF[L['tf']]} {'SUBE' if L['dir'] > 0 else 'BAJA'}: llega a {bd.fmt(L['m1'])} ({pc(L['m1'])})"
              + (f" en ~{L['velas1']:.0f} velas" if L["velas1"] else "")
              + f" · meta 2 {bd.fmt(L['m2'])} ({pc(L['m2'])}) · 🛑 se equivoca si cruza {bd.fmt(L['st'])}"
              + (f" · 🚦 {L['sensores']}/6" if L["sensores"] is not None else ""))
    return t


def texto_aviso(nombre, L, valor_001=None):
    """Aviso para operar cuando la brujula marca ✅ DIRECCION CORRECTA (igual que en TradingView)."""
    pc = lambda x: f"{100 * (x / L['c'] - 1):+.2f}%".replace(".", ",")
    d = L["dir"]
    t = (f"🧭 BRÚJULA ✅ DIRECCIÓN CORRECTA · {'🟢 COMPRA' if d > 0 else '🔴 VENTA'} {nombre} ({NOMBRE_TF[L['tf']]})\n"
         f"Precio {bd.fmt(L['c'])}\n"
         f"🎯 Meta 1: {bd.fmt(L['m1'])} ({pc(L['m1'])})" + (f" en ~{L['velas1']:.0f} velas" if L["velas1"] else "") + "\n"
         f"🎯🎯 Meta 2: {bd.fmt(L['m2'])} ({pc(L['m2'])})\n"
         f"🛑 SL: {bd.fmt(L['st'])} ({pc(L['st'])}) · si cruza aquí se equivocó\n")
    t += (f"📊 Acertó {L['acierto']:.0f}% de {L['n']} veces en su historial" if L["acierto"] is not None
          else "📊 Acierto: midiendo")
    t += (f" · fuerza {L['fza']:.0f}%" + (f" · 🚦 {L['sensores']}/6" if L["sensores"] is not None else ""))
    if valor_001:
        try:
            r = abs(L["c"] - L["st"]) * valor_001(nombre)
            t += f"\n💵 Con 0,01 lotes arriesgas ${r:.2f} y la meta 1 paga ${r:.2f}"
        except Exception:  # noqa: BLE001
            pass
    return t + "\nEs la misma brújula del gráfico. Vale más cuando coincide con el ⭐ COMBO."


SEG_TF = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}


def seguir(mem, nombre, h15, enviar, mandar=True):
    """Sigue cada aviso ✅ con las velas cerradas de 15m y avisa cuando SE CUMPLE: meta 1, meta 2 o SL.
    Si en la misma vela toca la meta y el SL, cuenta el SL (lo prudente)."""
    vivas = mem.d.setdefault("brujula_vivas", [])
    marc = mem.d.setdefault("brujula_marcador", {"n": 0, "m1": 0, "m2": 0, "sl": 0, "nada": 0})
    if h15 is None or not len(h15):
        return 0
    n_env, quedan = 0, []
    for v in vivas:
        if v["nombre"] != nombre:
            quedan.append(v)
            continue
        d, tfn = v["dir"], NOMBRE_TF[v["tf"]]
        cab = f"{'🟢 COMPRA' if d > 0 else '🔴 VENTA'} {nombre} ({tfn}) · aviso a {bd.fmt(v['c'])}"
        nuevas = h15[h15.index > pd.Timestamp(v["t"], unit="s", tz="UTC")]
        fin = None
        for ts, x in nuevas.iterrows():
            hi, lo = float(x["high"]), float(x["low"])
            toca = (lambda nivel: hi >= nivel) if d > 0 else (lambda nivel: lo <= nivel)
            contra = (lambda nivel: lo <= nivel) if d > 0 else (lambda nivel: hi >= nivel)
            velas = max(1, round((ts.timestamp() + 900 - v["t"]) / SEG_TF[v["tf"]]))
            if not v.get("m1_ok"):
                if contra(v["st"]):
                    fin = ("sl", f"🛑 NO SE CUMPLIÓ · {cab}\nTocó el SL {bd.fmt(v['st'])}: esta vez se equivocó. Si entraste, ya "
                                 f"saliste con la pérdida pequeña que estaba prevista.")
                    break
                if toca(v["m1"]):
                    v["m1_ok"] = True
                    marc["m1"] += 1
                    enviar(f"🎯 ¡SE CUMPLIÓ! · {cab}\nLlegó a la META 1 {bd.fmt(v['m1'])} en ~{velas} velas de {tfn}.\n"
                           f"👉 Si entraste: cobra la mitad o sube el SL a la entrada ({bd.fmt(v['c'])}) y deja correr "
                           f"a la meta 2 {bd.fmt(v['m2'])}.", mandar)
                    n_env += 1
            if v.get("m1_ok"):
                if toca(v["m2"]):
                    marc["m2"] += 1
                    fin = ("m2", f"🎯🎯 ¡META 2 CUMPLIDA! · {cab}\nLlegó a {bd.fmt(v['m2'])} en ~{velas} velas de {tfn}. "
                                 f"Cierra lo que te quede: operación completa ✅")
                    break
                if contra(v["c"]):
                    fin = ("ok", None)                  # volvio a la entrada tras la meta 1: sale sin riesgo, sin mensaje
                    break
        if fin is None and h15.index[-1].timestamp() + 900 - v["t"] > 4 * TFS[v["tf"]][0] * SEG_TF[v["tf"]]:
            fin = ("nada", None if v.get("m1_ok") else
                   f"⌛ SE ACABÓ EL PLAZO · {cab}\nNo llegó ni a la meta 1 ni al SL. Si sigue abierta, ciérrala.")
        if fin is None:
            quedan.append(v)
            continue
        if fin[0] == "sl":
            marc["sl"] += 1
        elif fin[0] == "nada" and not v.get("m1_ok"):
            marc["nada"] += 1
        if fin[1]:
            ac = 100 * marc["m1"] / marc["n"] if marc["n"] else 0
            enviar(fin[1] + f"\n📊 Marcador en vivo de la brújula: {marc['m1']} de {marc['n']} llegaron a la meta 1 "
                            f"({ac:.0f}%) · {marc['m2']} a la meta 2 · {marc['sl']} SL", mandar)
            n_env += 1
    mem.d["brujula_vivas"] = quedan
    return n_env


def ronda(mem, enviar, mandar=True, ahora=None, registrar=None, mercados=None, diario=None, nombres=None,
          resumen=False, valor_001=None, cada_min=15, tfs_aviso=("15m", "1h")):
    """Cada 15 min: avisa por Telegram cuando un mercado/temporalidad pasa a ✅ DIRECCION CORRECTA (una vez por
    cambio). `resumen=True` manda ademas el resumen de todas las temporalidades cada 4 horas."""
    t = time.time() if ahora is None else pd.Timestamp(ahora).timestamp()
    tramo = int(t // (cada_min * 60))
    if mem.d.get("brujula_r") == tramo:
        return 0
    mem.d["brujula_r"] = tramo
    combo = mem.d.get("combo", {})
    if mem.d.get("brujula_v") != 2:              # Riki pidio recibir YA las senales activas: se mandan una vez
        mem.d["brujula_ok"] = {}
        mem.d["brujula_v"] = 2
    estado = mem.d.setdefault("brujula_ok", {})
    lineas, n_av = [], 0
    for nombre in nombres or list(mercados):
        if nombre not in mercados:
            continue
        _ref, yf_t, _ex, fam = mercados[nombre]
        if not bd.mercado_abierto(fam, ahora):
            continue
        try:
            clave = registrar(nombre)
            h15 = bd.solo_cerradas(bd.historial(clave, "15m"), "15m", ahora)
            h1 = bd.solo_cerradas(bd.historial(clave, "1h"), "1h", ahora)
            d1 = diario(yf_t) if diario else None
            h4 = _rs(h1, "4h") if h1 is not None and len(h1) else None
            if h4 is not None and len(h4) > 1:
                h4 = h4.iloc[:-1]                       # la vela de 4H en curso aun no cerro
            if d1 is not None and len(d1) > 1:
                d1 = d1.iloc[:-1]
            cd = combo.get(nombre, {}).get("dir", 0)
            datos = {"15m": (h15, 0), "1h": (h1, cd), "4h": (h4, 0), "1d": (d1, 0)}
            lect = {tf: (leer(datos[tf][0], tf, fam, nombre, d1, datos[tf][1], ahora) if (resumen or tf in tfs_aviso)
                         else None) for tf in TFS}          # Riki: solo avisos de 15m y 1H
            lineas.append(texto_mercado(nombre, lect))
            n_av += seguir(mem, nombre, h15, enviar, mandar)
            est = estado.setdefault(nombre, {})
            for tf, L in lect.items():
                if L is None or tf not in tfs_aviso:
                    continue
                ok = L["dir"] if L["correcta"] else 0
                if ok and est.get(tf) != ok:
                    enviar(texto_aviso(nombre, L, valor_001), mandar)
                    n_av += 1
                    if h15 is not None and len(h15):             # lo sigo para avisar cuando se cumpla
                        mem.d.setdefault("brujula_vivas", []).append(
                            {"nombre": nombre, "tf": tf, "dir": L["dir"], "c": L["c"], "m1": L["m1"], "m2": L["m2"],
                             "st": L["st"], "t": h15.index[-1].timestamp()})
                        mem.d.setdefault("brujula_marcador", {"n": 0, "m1": 0, "m2": 0, "sl": 0, "nada": 0})["n"] += 1
                est[tf] = ok
        except Exception as e:  # noqa: BLE001
            print(f"  ! brújula {nombre}: {e}", flush=True)
    if resumen and lineas and mem.d.get("brujula_t") != int(t // (CADA_H * 3600)):
        mem.d["brujula_t"] = int(t // (CADA_H * 3600))
        enviar("🧭 BRÚJULA DE LA JEFA (todas las temporalidades)\n" + "\n".join(lineas) +
               "\n\n▲ sube · ▼ baja · % = cuántas veces acertó esa dirección en su historial · ✅ = dirección correcta "
               "(fuerza suficiente, sensores a favor y acierta más del 50 %).", mandar)
    else:
        print("\n".join(lineas), flush=True)
    mem.guardar()
    return n_av
