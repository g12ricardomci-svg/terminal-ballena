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


def probar_bot():
    import ballena_torneo as bt
    import fuente_spot as fs
    import velas_japonesas as vj
    print("━━━ 💱 LA FUENTE NUEVA EN EL BOT ━━━", flush=True)
    d = {tf: fs.velas("Oro (XAU)", tf) for tf in ("1h", "15m", "5m")}
    for tf, v in d.items():
        print(f"  {tf}: {None if v is None else len(v)} velas · {None if v is None else v.index[0]} → "
              f"{None if v is None else v.index[-1]}", flush=True)
    if any(v is None for v in d.values()):
        return
    v18 = d["15m"][d["15m"].index == REF_T]
    if len(v18):
        print(f"  vela 18:00 UTC: apertura {v18.open.iloc[0]:.2f} máx {v18.high.iloc[0]:.2f} mín {v18.low.iloc[0]:.2f} "
              f"cierre {v18.close.iloc[0]:.2f} (Vantage máx 3726.99)", flush=True)
    for tf in ("1h", "15m"):
        dv = d[tf]
        for t in dv.index[dv.index >= pd.Timestamp("2026-12-11 12:00", tz="UTC")]:
            x = dv[dv.index <= t]
            tend = bt.tend_triple(x, d["1h"][d["1h"].index <= t]) if tf == "15m" else 0
            if tf == "1h":
                cv = x.close
                e2 = cv.ewm(span=200, adjust=False).mean()
                t2 = 1 if (cv.iloc[-1] > e2.iloc[-1] and e2.iloc[-1] > e2.iloc[-49]) else (
                    -1 if (cv.iloc[-1] < e2.iloc[-1] and e2.iloc[-1] < e2.iloc[-49]) else 0)
                tend = t2 if t2 and bt._tend_htf(cv, "1D", 50, 5, t) == t2 else 0
            m = vj.aviso(x.iloc[-300:], "Oro (XAU)", tf.upper(), tend=tend, solo_tend=True, vela_t=t,
                         tf_delta=pd.Timedelta(tf), nota_fuente="")
            if m:
                print("\n" + m.split("━━━━━━━━━━━━\n📋")[0], flush=True)


if __name__ == "__main__":
    probar_bot()
