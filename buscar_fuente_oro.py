# -*- coding: utf-8 -*-
"""🔎 ¿Qué fuente de datos del oro coincide con Vantage (XAUUSD al contado)? Referencia del usuario (11-dic-2026):
vela de 15m de 18:00 UTC (20:00 en Vantage) con máximo 3,726.99 · precio a las 18:36 UTC 3,724.18/3,724.39.
También busca los índices al contado. No envía nada."""
import pandas as pd
import yfinance as yf

import ballena_dorada as bd

REF_T, REF_MAX = pd.Timestamp("2026-12-11 18:00", tz="UTC"), 3726.99


def ver(nombre, df):
    if df is None or not len(df):
        print(f"  {nombre:32s} sin datos", flush=True)
        return
    df = df.copy()
    df.index = pd.to_datetime(df.index, utc=True)
    v = df[df.index == REF_T]
    u = df.close.iloc[-1]
    if len(v):
        print(f"  {nombre:32s} máx vela 18:00 UTC {v.high.iloc[0]:10.2f} (Vantage 3726.99 → dif {v.high.iloc[0] - REF_MAX:+.2f})"
              f" · último {u:.2f} ({df.index[-1]:%H:%M} UTC)", flush=True)
    else:
        print(f"  {nombre:32s} sin la vela 18:00 · último {u:.2f} ({df.index[-1]:%H:%M} UTC)", flush=True)


def main():
    print("━━━ ORO: Yahoo ━━━", flush=True)
    for tk in ("XAUUSD=X", "GC=F", "XAU=X", "MGC=F"):
        try:
            d = yf.download(tk, period="5d", interval="15m", progress=False, auto_adjust=False, multi_level_index=False)
            d.columns = [str(c).lower() for c in d.columns]
            ver(f"yahoo {tk}", d)
        except Exception as ex:  # noqa: BLE001
            print(f"  yahoo {tk}: {ex}", flush=True)
    print("━━━ ORO: exchanges (ccxt) ━━━", flush=True)
    import ccxt
    for ex_id in ("binanceusdm", "bybit", "okx", "bitget", "kucoinfutures", "mexc", "gateio", "bingx", "hyperliquid"):
        try:
            ex = getattr(ccxt, ex_id)({"enableRateLimit": True})
            mk = ex.load_markets()
            cands = [s for s in mk if ("XAU" in s.upper() or "GOLD" in s.upper()) and "USD" in s.upper()]
            print(f"  {ex_id}: {cands[:8]}", flush=True)
            for s in cands[:4]:
                try:
                    raw = ex.fetch_ohlcv(s, "15m", since=int((REF_T - pd.Timedelta(hours=2)).timestamp() * 1000), limit=200)
                    d = pd.DataFrame(raw, columns=["t", "open", "high", "low", "close", "volume"])
                    d.index = pd.to_datetime(d.t, unit="ms", utc=True)
                    ver(f"{ex_id} {s}", d)
                except Exception as e2:  # noqa: BLE001
                    print(f"    {s}: {str(e2)[:120]}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  {ex_id}: {str(e)[:120]}", flush=True)
    print("━━━ ÍNDICES al contado (Yahoo) ━━━", flush=True)
    for tk in ("^NDX", "NQ=F", "^GSPC", "ES=F", "^DJI", "YM=F"):
        try:
            d = yf.download(tk, period="5d", interval="15m", progress=False, auto_adjust=False, multi_level_index=False)
            d.columns = [str(c).lower() for c in d.columns]
            ver(f"yahoo {tk}", d)
        except Exception as ex:  # noqa: BLE001
            print(f"  yahoo {tk}: {ex}", flush=True)


if __name__ == "__main__":
    main()
