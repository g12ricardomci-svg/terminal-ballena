# -*- coding: utf-8 -*-
"""
🔍 ¿GANARON los avisos de patrones de velas que mandó la jefa? (pedido 11-dic-2026). Lista copiada de los registros
del bot. Para cada aviso: baja el 1H y el 15m reales de Yahoo, recalcula el patrón con la vela YA COMPLETA (los avisos
de hoy se calcularon con una vela de 1H incompleta, el error que se arregló en el PR 208) y sigue el precio desde la
hora del aviso: ✅ si toca la 1ª zona (y si llega a la 2ª) · ❌ si CIERRA más allá del nivel que lo anula · ⏳ si sigue.
No envía nada.
"""
import pandas as pd

import ballena_dorada as bd
import velas_japonesas as vj

# (hora del aviso UTC, mercado, ticker de Yahoo, patrón y dirección del aviso, cierre, zona1, zona2, anula — como llegó)
AVISOS = [
    ("2026-12-11 10:01", "NASDAQ 100", "NQ=F", "Gap con 3 métodos bajista", -1, 25776.75, 25575.50, 25374.25, 25839.50),
    ("2026-12-11 11:01", "EUR/USD", "EURUSD=X", "Envolvente bajista", -1, None, None, None, None),
    ("2026-12-11 11:01", "USD/JPY", "JPY=X", "Doji libélula", 1, 161.23, 161.50, 161.77, 160.98),
    ("2026-12-11 12:01", "EUR/USD", "EURUSD=X", "3 por fuera bajista", -1, None, None, None, None),
    ("2026-12-11 12:01", "USD/CAD", "CAD=X", "Envolvente alcista", 1, None, None, None, None),
    ("2026-12-11 14:01", "USD/CHF", "CHF=X", "Envolvente alcista", 1, 0.86025, 0.86291, 0.86557, 0.85798),
]


def seguir(h1, m15, ta, d, z1, z2, anula):
    """Estricto: solo velas que EMPIEZAN después del aviso. Zonas con máximos/mínimos de 15m. Se anula con el CIERRE
    de una vela de 1H (como dice el aviso). Lo que pase primero manda."""
    m = m15[m15.index >= ta.ceil("15min")]
    h = h1[h1.index >= ta.ceil("h")]
    fin_anula = {t + pd.Timedelta(hours=1): r.close for t, r in h.iterrows()}   # hora en que cierra cada vela 1H
    llego1 = None
    for t, r in m.iterrows():
        cierre_15 = t + pd.Timedelta(minutes=15)
        for tc, cc in fin_anula.items():                       # ¿cerró antes una vela 1H más allá del nivel?
            if tc <= cierre_15 and ((cc > anula) if d < 0 else (cc < anula)) and llego1 is None:
                return f"❌ ANULADO: la vela 1H cerró {'sobre' if d < 0 else 'bajo'} {anula:.5g} a las {tc.tz_convert('America/Bogota'):%H:%M}"
        if llego1 is None and ((r.low <= z1) if d < 0 else (r.high >= z1)):
            llego1 = t
        if llego1 is not None and ((r.low <= z2) if d < 0 else (r.high >= z2)):
            return f"✅✅ LLEGÓ a la 1ª ({llego1.tz_convert('America/Bogota'):%H:%M}) y a la 2ª zona ({t.tz_convert('America/Bogota'):%H:%M})"
    if llego1 is not None:
        return f"✅ LLEGÓ a la 1ª zona a las {llego1.tz_convert('America/Bogota'):%H:%M} (2ª aún no)"
    if m.empty:
        return "⏳ sin datos después del aviso"
    ult, mejor = m.close.iloc[-1], (m.low.min() if d < 0 else m.high.max())
    return f"⏳ SIGUE ABIERTO · último {ult:.5g} · lo mejor que fue {mejor:.5g} · aún no toca la 1ª zona"


def parcial(h1, m15, vela):
    """La vela de 1H como la vio el bot ANTES del arreglo: sin su último cuarto de hora."""
    q = m15[(m15.index >= vela) & (m15.index < vela + pd.Timedelta(minutes=45))]
    if q.empty:
        return None
    hh = h1[h1.index < vela].copy()
    hh.loc[vela] = dict(open=q.open.iloc[0], high=q.high.max(), low=q.low.min(), close=q.close.iloc[-1],
                        **({"volume": q.volume.sum()} if "volume" in hh.columns else {}))
    return hh


def main():
    print("━━━━━━━━ 🔍 ¿GANARON LOS AVISOS DE PATRONES DE HOY? ━━━━━━━━", flush=True)
    cache = {}
    for hora, mer, tk, pat, d, e, z1, z2, an in AVISOS:
        if tk not in cache:
            desde = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=59)
            cache[tk] = (bd.velas_yf(tk, "1h", desde=desde), bd.velas_yf(tk, "15m", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=5)))
        h1, m15 = cache[tk]
        ta = pd.Timestamp(hora, tz="UTC")
        vela = ta.floor("h") - pd.Timedelta(hours=1)               # la vela de 1H que el aviso decía "cerrada"
        print(f"\n▶ {mer} · aviso {ta.tz_convert('America/Bogota'):%H:%M} hora Colombia · {pat} {'▲' if d > 0 else '▼'}",
              flush=True)
        if h1 is None or m15 is None or vela not in h1.index:
            print("   sin datos de Yahoo", flush=True)
            continue
        hh = h1[h1.index <= vela]
        P = vj.analizar(hh)
        real = f"{P['nom']} {'▲' if P['d'] > 0 else '▼' if P['d'] < 0 else '◆'}" if P else "ningún patrón"
        print(f"   vela {vela.tz_convert('America/Bogota'):%H:%M}-{(vela + pd.Timedelta(hours=1)).tz_convert('America/Bogota'):%H:%M}"
              f" COMPLETA: {real}  (el aviso decía: {pat})", flush=True)
        v = hh.iloc[-1]
        print(f"   vela completa: apertura {v.open:.5g} · máx {v.high:.5g} · mín {v.low:.5g} · cierre {v.close:.5g}", flush=True)
        pp = parcial(h1, m15, vela)
        Pp = vj.analizar(pp) if pp is not None else None
        print(f"   la misma vela SIN su último cuarto de hora (como la vio el bot antes del arreglo): "
              f"{Pp['nom'] if Pp else 'ningún patrón'}", flush=True)
        if e is None:                                              # los de Forex llegaron redondeados: se recalculan
            e = float(hh.close.iloc[-1])
            if P and P["d"] == d:
                hi, lo, at = P["hi"], P["lo"], P["atr"]
            else:                                                  # patrón distinto: se mide con la vela completa
                hi, lo, at = float(hh.high.iloc[-1]), float(hh.low.iloc[-1]), float(bd.atr(hh).iloc[-1])
            alto = max(hi - lo, at)
            z1, z2, an = e + d * alto, e + d * 2 * alto, (lo if d > 0 else hi)
        print(f"   cierre {e:.5g} · 1ª zona {z1:.5g} · 2ª zona {z2:.5g} · se anula {an:.5g}", flush=True)
        print(f"   RESULTADO: {seguir(h1, m15, ta, d, z1, z2, an)}", flush=True)


if __name__ == "__main__":
    main()
