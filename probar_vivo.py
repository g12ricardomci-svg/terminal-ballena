# -*- coding: utf-8 -*-
"""⏱️ ¿Qué fuente entrega la vela de 15m de los índices SEGUNDOS después del cierre? Espera dos cierres de 15m y, a los
5 s, mira si la vela recién cerrada ya está en cada fuente (Hyperliquid y Yahoo). No envía nada."""
import time
import ccxt
import pandas as pd
import yfinance as yf

hl = ccxt.hyperliquid({"enableRateLimit": True})


def ultima_hl(sym, tf):
    raw = hl.fetch_ohlcv(sym, tf, since=int((pd.Timestamp.now(tz="UTC") - pd.Timedelta(hours=3)).timestamp() * 1000), limit=100)
    return pd.Timestamp(raw[-1][0], unit="ms", tz="UTC"), raw[-1]


def ultima_yf(tk, tf):
    d = yf.download(tk, period="1d", interval=tf, progress=False, auto_adjust=False, multi_level_index=False)
    d.index = pd.to_datetime(d.index, utc=True)
    return d.index[-1], d.iloc[-1].to_dict()


def probar_bot():
    import fuente_spot as fs
    import ballena_dorada as bd
    print("\n━━━ 🤖 LO QUE VERÁ EL BOT (índices en vivo corridos al contado) ━━━", flush=True)
    for m, (cash_tk, _) in fs.CONTADO.items():
        if m not in fs.FUENTES:
            continue
        v = fs.velas(m, "15m")
        off = fs.ajuste(m, base=v)
        cash = bd.velas_yf(cash_tk, "15m", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=2))
        print(f"  {m}: {len(v)} velas · última cerrada {v.index[-1]:%m-%d %H:%M} · ajuste {off:+.2f}", flush=True)
        comun = v.index.intersection(cash.index)[-6:-1]
        for t in comun:
            print(f"     {t:%H:%M} bot O {v.open[t] + off:.2f} H {v.high[t] + off:.2f} L {v.low[t] + off:.2f} "
                  f"C {v.close[t] + off:.2f} | contado O {cash.open[t]:.2f} H {cash.high[t]:.2f} L {cash.low[t]:.2f} C {cash.close[t]:.2f}",
                  flush=True)


def main():
    probar_bot()
    return
    mk = hl.load_markets()
    claves = ("SP", "500", "100", "NAS", "TECH", "DJ", "DOW", "US30", "30", "DAX", "GER", "DE", "FTSE", "UK", "JP225")
    cand = sorted(s for s in mk if "-" in s.split("/")[0] and any(k in s.split("/")[0].upper() for k in claves))
    print("Hyperliquid índices:", cand, flush=True)
    fuentes = [("hl", s) for s in cand if s.split("/")[0] in ("XYZ-SP500", "XYZ-XYZ100", "KM-US500", "KM-USTECH",
                                                               "FLX-USA500", "FLX-USA100")
               or any(k in s.upper() for k in ("DJ", "US30", "DOW", "DAX", "GER", "FTSE", "UK100"))]
    fuentes += [("yf", "ES=F"), ("yf", "NQ=F"), ("yf", "YM=F"), ("yf", "^GDAXI"), ("yf", "^FTSE")]
    for ciclo in range(2):
        ahora = pd.Timestamp.now(tz="UTC")
        cierre = ahora.ceil("15min")
        espera = (cierre - ahora).total_seconds() + 5
        print(f"\n⏳ espero al cierre de las {cierre:%H:%M} UTC ({espera:.0f} s)", flush=True)
        time.sleep(espera)
        vela = cierre - pd.Timedelta(minutes=15)
        for tipo, s in fuentes:
            for tf in ("15m", "5m"):
                try:
                    t, _ = ultima_hl(s, tf) if tipo == "hl" else ultima_yf(s, tf)
                    falta = vela + pd.Timedelta(minutes=10 if tf == "5m" else 0)   # última sub-vela necesaria
                    ok = t > falta if tipo == "hl" else t >= falta + pd.Timedelta(minutes=5 if tf == "5m" else 15)
                    estado = "✅ ya está (y la siguiente abierta)" if ok else ("✅ cerrada lista" if t >= falta else "❌ atrasada")
                    print(f"  {tipo} {s:24s} {tf}: última vela {t:%H:%M} → {estado}", flush=True)
                except Exception as ex:  # noqa: BLE001
                    print(f"  {tipo} {s} {tf}: {str(ex)[:80]}", flush=True)


if __name__ == "__main__":
    main()
