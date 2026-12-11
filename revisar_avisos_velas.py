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
]


def seguir(m15, desde, d, z1, z2, anula):
    post = m15[m15.index >= desde]
    for t, r in post.iterrows():
        if (r.close > anula) if d < 0 else (r.close < anula):
            return f"❌ ANULADO a las {t.tz_convert('America/Bogota'):%H:%M} (cerró {'sobre' if d < 0 else 'bajo'} {anula:.5g})"
        if (r.low <= z1) if d < 0 else (r.high >= z1):
            p2 = post[post.index >= t]
            llega2 = ((p2.low <= z2) if d < 0 else (p2.high >= z2)).any()
            return f"✅ LLEGÓ a la 1ª zona a las {t.tz_convert('America/Bogota'):%H:%M}" + (" y también a la 2ª 🎯🎯" if llega2 else "")
    if post.empty:
        return "⏳ sin datos después del aviso"
    ult = post.close.iloc[-1]
    return f"⏳ SIGUE ABIERTO · último {ult:.5g} · {'a favor' if (ult - post.open.iloc[0]) * d > 0 else 'en contra'}"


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
        if e is None:                                              # los de Forex llegaron redondeados: se recalculan
            e = float(hh.close.iloc[-1])
            if P and P["d"] == d:
                hi, lo, at = P["hi"], P["lo"], P["atr"]
            else:                                                  # patrón distinto: se mide con la vela completa
                hi, lo, at = float(hh.high.iloc[-1]), float(hh.low.iloc[-1]), float(bd.atr(hh).iloc[-1])
            alto = max(hi - lo, at)
            z1, z2, an = e + d * alto, e + d * 2 * alto, (lo if d > 0 else hi)
        print(f"   cierre {e:.5g} · 1ª zona {z1:.5g} · 2ª zona {z2:.5g} · se anula {an:.5g}", flush=True)
        print(f"   RESULTADO: {seguir(m15, ta.floor('15min'), d, z1, z2, an)}", flush=True)


if __name__ == "__main__":
    main()
