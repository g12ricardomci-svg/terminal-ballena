# -*- coding: utf-8 -*-
"""🔎 ¿Sirve Dukascopy (banco suizo, precios al contado gratis) como fuente igual al bróker? Prueba el endpoint público
de sus gráficos: si responde, cuánto tarda la última vela y cuánto se parece a Hyperliquid y a la vela de Vantage
conocida (oro 15m 11-dic-2026 18:00 UTC: máximo 3726.99). No envía nada."""
import json
import time
import requests
import pandas as pd

URL = "https://freeserv.dukascopy.com/2.0/"
H = {"User-Agent": "Mozilla/5.0", "Referer": "https://freeserv.dukascopy.com/2.0/?path=chart/index"}
INSTR = ["XAU/USD", "EUR/USD", "GBP/USD", "USD/JPY", "USD/CAD", "AUD/USD", "NZD/USD", "USD/CHF",
         "USA500.IDX/USD", "USATECH.IDX/USD", "USA30.IDX/USD", "DEU.IDX/EUR", "GBR.IDX/GBP", "BTC/USD", "ETH/USD"]


def velas(instr, intervalo="15MIN", n=200):
    p = {"path": "chart/json3", "instrument": instr, "offer_side": "B", "interval": intervalo, "splits": "true",
         "stocks": "true", "limit": n, "time": int(time.time() * 1000), "jsonp": "_cb"}
    r = requests.get(URL, params=p, headers=H, timeout=20)
    t = r.text
    if "(" in t:
        t = t[t.index("(") + 1: t.rindex(")")]
    data = json.loads(t)
    if not hasattr(velas, "visto"):
        velas.visto = True
        print("   (crudo) " + r.text[:400], flush=True)
    data = [x for x in data if x]
    d = pd.DataFrame(data, columns=["t", "open", "high", "low", "close", "volume"][: len(data[0])])
    d.index = pd.to_datetime(d.t, unit="ms", utc=True)
    return d


def main():
    ahora = pd.Timestamp.now(tz="UTC")
    print(f"ahora {ahora:%Y-%m-%d %H:%M:%S} UTC", flush=True)
    for ins in INSTR:
        try:
            d = velas(ins)
            u = d.index[-1]
            print(f"✅ {ins:16s} {len(d)} velas · última {u:%m-%d %H:%M} (empieza hace {(ahora - u).total_seconds() / 60:.1f} min) "
                  f"O {d.open.iloc[-1]} H {d.high.iloc[-1]} L {d.low.iloc[-1]} C {d.close.iloc[-1]}", flush=True)
            if ins == "XAU/USD":
                v = d[d.index == pd.Timestamp("2026-12-11 18:00", tz="UTC")]
                if len(v):
                    print(f"   🎯 vela Vantage conocida 18:00 UTC: Dukascopy máx {v.high.iloc[0]} vs Vantage 3726.99 "
                          f"(dif {v.high.iloc[0] - 3726.99:+.2f})", flush=True)
        except Exception as ex:  # noqa: BLE001
            print(f"❌ {ins}: {str(ex)[:160]}", flush=True)
    for intento in range(3):                          # latencia real: ¿aparece la vela nueva justo al cerrar?
        time.sleep(60)
        d = velas("EUR/USD", "1MIN", 5)
        print(f"   ⏱️ {pd.Timestamp.now(tz='UTC'):%H:%M:%S}: última vela 1m de EUR/USD {d.index[-1]:%H:%M}", flush=True)


if __name__ == "__main__":
    main()
