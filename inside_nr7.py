# -*- coding: utf-8 -*-
"""
🟦 INSIDE BAR diario por Telegram (pedido del usuario, 9-dic-2026), SOLO en los 4 mercados que pasaron LAS DOS pruebas
con precios reales: estudio_mundo.py (velas diarias, ~10 anos) y estudio_insidebar.py (vela por vela de 1H, ordenes OCO,
spread + 1 de deslizamiento). Con todos los mercados juntos NO pasa, y el NR7 tampoco: por eso quedan apagados
(NR7_AVISOS = False). Ventaja pequena: lote pequeno.
  VELA MADRE (vela diaria 17:00-17:00 de Nueva York, como el broker):
    INSIDE BAR = su maximo es menor y su minimo mayor que los de la vela anterior
    NR7        = es la vela mas estrecha de las ultimas 7
  Al cerrar la madre: DOS ORDENES PENDIENTES (OCO) validas SOLO la vela diaria siguiente:
    🟢 compra stop en el maximo · 🔴 venta stop en el minimo · SL al otro lado de la madre · TP 2R · maximo 5 dias.
  Mensajes: 1) ordenes pendientes  2) se activo (y borra la otra) o no se activo (borra las dos)  3) resultado.
Solo en los mercados que se examinaron. Todo con velas de 1H YA cerradas.
"""
import pandas as pd

import ballena_dorada as bd
import estudio_crt as ecrt

BANDA = "🟦🟦🟦🟦🟦🟦🟦🟦"
DIAS_MAX = 5
# mercados examinados (estudio_mundo / estudio_insidebar)
# Inside bar 1H con deslizamiento: Oro +0,05 | +0,19 | +0,40R · Bitcoin +0,09 | +0,53 | +0,10R ·
# Ethereum +0,19 | +0,55 | +0,21R · USD/JPY +0,33 | +0,15 | +0,19R (y los cuatro ganan tambien con velas diarias)
MERCADOS_IB = ["Oro (XAU)", "Bitcoin", "Ethereum", "USD/JPY"]
NR7_AVISOS = False          # el NR7 no aguanto la prueba de 1H: apagado (no se borra)
EXAMEN = {"Oro (XAU)": "+0,05R | +0,19R | +0,40R", "Bitcoin": "+0,09R | +0,53R | +0,10R",
          "Ethereum": "+0,19R | +0,55R | +0,21R", "USD/JPY": "+0,33R | +0,15R | +0,19R"}


def diarias(h1):
    """Velas diarias 17:00-17:00 NY COMPLETAS (la de hoy, si no ha cerrado, se deja fuera)."""
    dia = ecrt.velas(h1, 24, 17)
    dia = dia[dia.high > dia.low]
    if len(dia) and dia.index[-1] + pd.Timedelta(hours=24) > h1.index[-1] + pd.Timedelta(hours=1):
        dia = dia.iloc[:-1]
    return dia


def tipo_madre(dia):
    """'INSIDE BAR', 'NR7', 'INSIDE BAR + NR7' o '' para la ULTIMA vela diaria completa."""
    if len(dia) < 8:
        return ""
    h, l = dia.high.to_numpy(), dia.low.to_numpy()
    rg = h - l
    ins = h[-1] < h[-2] and l[-1] > l[-2]
    nr7 = NR7_AVISOS and rg[-1] <= rg[-7:].min()
    return " + ".join(x for x, ok in (("INSIDE BAR", ins), ("NR7", nr7)) if ok)


def texto_ordenes(nombre, tipo, H, L):
    r = H - L
    return (f"{BANDA}\n📦 {tipo} · ÓRDENES PENDIENTES\n{nombre.upper()} (1D)\n{BANDA}\n"
            f"🟢 COMPRA STOP: {bd.fmt(H)} · 🛑 SL {bd.fmt(L)} · 🎯 TP {bd.fmt(H + 2 * r)}\n"
            f"🔴 VENTA STOP: {bd.fmt(L)} · 🛑 SL {bd.fmt(H)} · 🎯 TP {bd.fmt(L - 2 * r)}\n"
            f"⏳ Válidas solo hasta el cierre de la vela de mañana (17:00 Nueva York).\n"
            f"👉 La primera que se active gana: BORRA la otra. Máximo {DIAS_MAX} días.\n"
            f"📏 Riesgo = el rango de la vela ({bd.fmt(r)}): ajusta el lote a ese SL.\n"
            f"✅ Examen en {nombre} (hasta 2025 | 2026-1 | 2026-2): {EXAMEN.get(nombre, '—')}. Ventaja pequeña: lote pequeño.")


def paso(op, h1, dia):
    """Avanza una operacion con las velas de 1H nuevas. Devuelve (mensaje o None, terminada)."""
    H, L = op["H"], op["L"]
    madre = pd.Timestamp(op["t_madre"])
    sig = dia.index[dia.index > madre]
    if op["fase"] == "pendiente":
        if len(sig) == 0:
            return None, False
        ini = sig[0]
        fin = ini + pd.Timedelta(hours=24)
        x = h1[(h1.index >= ini) & (h1.index < fin)]
        for t, v in x.iterrows():
            arriba, abajo = v.high >= H, v.low <= L
            if arriba and abajo:
                return (f"📦 {op['tipo']} · ⚠️ {op['nombre']}: se tocaron las dos órdenes en la misma hora. "
                        f"Revisa en tu broker y cierra lo que quede abierto."), True
            if arriba or abajo:
                d = 1 if arriba else -1
                e = max(H, v.open) if d > 0 else min(L, v.open)
                sl = L if d > 0 else H
                op.update(fase="activa", dir=d, e=e, sl=sl, tp=e + 2 * d * abs(e - sl), t_ent=str(t), ini=str(ini))
                return (f"📦 {op['tipo']} · ⚡ SE ACTIVÓ LA {'🟢 COMPRA' if d > 0 else '🔴 VENTA'} · {op['nombre']}\n"
                        f"Entrada {bd.fmt(e)} · SL {bd.fmt(sl)} · TP {bd.fmt(op['tp'])}\n"
                        f"👉 BORRA la orden de {'venta' if d > 0 else 'compra'}."), False
        if len(h1) and h1.index[-1] + pd.Timedelta(hours=1) >= fin:
            return (f"📦 {op['tipo']} · ⏹ {op['nombre']}: no se activó ninguna. BORRA las dos órdenes pendientes."), True
        return None, False
    # activa
    d, e, sl, tp = op["dir"], op["e"], op["sl"], op["tp"]
    r_ = abs(e - sl)
    t_ent = pd.Timestamp(op["t_ent"])
    lim_dias = dia.index[dia.index >= pd.Timestamp(op["ini"])]
    lim = lim_dias[DIAS_MAX] if len(lim_dias) > DIAS_MAX else None
    x = h1[h1.index >= t_ent]
    res = None
    for t, v in x.iterrows():
        if lim is not None and t >= lim:
            res = ("⌛ 5 días cumplidos: ciérrala", d * (op.get("ultimo", e) - e) / r_)
            break
        toca_sl = (v.low <= sl) if d > 0 else (v.high >= sl)
        toca_tp = (v.high >= tp) if d > 0 else (v.low <= tp)
        if t == t_ent and toca_tp and not toca_sl:
            toca_tp = (v.close >= tp) if d > 0 else (v.close <= tp)
        if toca_sl:
            res = ("🛑 TOCÓ EL SL", -1.0)
            break
        if toca_tp:
            res = ("✅ LLEGÓ AL TP", 2.0)
            break
        op["ultimo"] = float(v.close)
    if not res:
        return None, False
    return (f"📦 {op['tipo']} · {res[0]} · {'COMPRA' if d > 0 else 'VENTA'} {op['nombre']}\n"
            f"Entrada {bd.fmt(e)} · resultado {res[1]:+.2f}R"), True


def ronda(mem, enviar, mandar=True, ahora=None, registrar=None, mercados=None, nombres=MERCADOS_IB):
    """Una pasada: sigue las ordenes/operaciones y busca velas madre nuevas al cerrar cada dia."""
    est = mem.d.setdefault("ib", {})
    vistas = mem.d.setdefault("ib_madres", {})
    n_env = 0
    for nombre in nombres:
        if nombre not in mercados:
            continue
        try:
            clave = registrar(nombre)
            h1 = bd.solo_cerradas(bd.historial(clave, "1h"), "1h", ahora)
            if h1 is None or len(h1) < 150:
                continue
            dia = diarias(h1)
            op = est.get(nombre)
            if op:
                txt, fin = paso(op, h1, ecrt.velas(h1, 24, 17))   # con la vela de hoy aunque no haya cerrado
                if txt:
                    enviar(txt, mandar)
                    n_env += 1
                if fin:
                    est.pop(nombre, None)
                mem.guardar()
                continue
            if len(dia) < 8:
                continue
            t_m = str(dia.index[-1])
            if vistas.get(nombre) == t_m:
                continue
            vistas[nombre] = t_m
            tipo = tipo_madre(dia)
            if not tipo:
                mem.guardar()
                continue
            H, L = float(dia.high.iloc[-1]), float(dia.low.iloc[-1])
            enviar(texto_ordenes(nombre, tipo, H, L), mandar)
            est[nombre] = {"nombre": nombre, "tipo": tipo, "H": H, "L": L, "t_madre": t_m, "fase": "pendiente"}
            mem.guardar()
            n_env += 1
        except Exception as ex:  # noqa: BLE001
            print(f"  ! 📦 Inside/NR7 {nombre}: {ex}", flush=True)
    return n_env
