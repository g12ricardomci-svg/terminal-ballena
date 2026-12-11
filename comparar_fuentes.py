# -*- coding: utf-8 -*-
"""🔎 ¿En qué mercados el precio del bot NO es el del bróker (CFD al contado)? Compara, a la misma hora, la fuente del bot
con los perpetuos de Hyperliquid (siguen al contado, como el oro XYZ-GOLD que coincidió con Vantage) y otras. No envía nada."""
import pandas as pd
import yfinance as yf
import ccxt

import ballena_analista as ba
import ballena_dorada as bd

hl = ccxt.hyperliquid({"enableRateLimit": True})


def ult_15m_yf(tk):
    d = yf.download(tk, period="2d", interval="15m", progress=False, auto_adjust=False, multi_level_index=False)
    d.columns = [str(c).lower() for c in d.columns]
    d.index = pd.to_datetime(d.index, utc=True)
    return d


def ult_15m_cx(ex, sym):
    raw = ex.fetch_ohlcv(sym, "15m", since=int((pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=2)).timestamp() * 1000), limit=300)
    d = pd.DataFrame(raw, columns=["t", "open", "high", "low", "close", "volume"])
    d.index = pd.to_datetime(d.t, unit="ms", utc=True)
    return d


def main():
    mk = hl.load_markets()
    xyz = sorted(s for s in mk if s.startswith("XYZ-") or s.startswith("FLX-") or s.startswith("KM-"))
    print("Hyperliquid (contado):", xyz, flush=True)
    todos = {**ba.MERCADOS, **ba.COMBO_EXTRA, **ba.BRUJULA_EXTRA}
    for nombre in ba.ESCANER_MERCADOS:
        ref, tk, cx, fam = todos[nombre]
        try:
            if cx and fam in ("cripto", "oro"):
                bot = bd.velas_ccxt(cx, "15m", desde=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=2))
                fuente = f"ccxt {cx}"
            else:
                bot = ult_15m_yf(tk)
                fuente = f"yahoo {tk}"
            print(f"\n▶ {nombre} · el bot usa {fuente}", flush=True)
            T = bot.index[-2]
            print(f"   bot     vela {T:%H:%M} UTC cierre {bot.close.iloc[-2]:.5g}", flush=True)
            alts = []
            base = nombre.split(" (")[0].upper().replace("/", "").replace(" ", "")
            claves = {"Oro (XAU)": ["GOLD"], "Plata (XAG)": ["SILVER"], "Petróleo WTI": ["CL", "OIL", "WTI"],
                      "NASDAQ 100": ["XYZ100", "NDX", "NAS", "NASDAQ"], "S&P 500": ["SP500", "SPX", "US500"],
                      "Dow Jones (US30)": ["DJI", "US30", "DOW"], "DAX (GER40)": ["DAX", "GER"], "FTSE 100 (UK100)": ["FTSE", "UK100"],
                      "Russell 2000": ["RUT", "RUSSELL", "RTY"], "EUR/USD": ["EUR"], "GBP/USD": ["GBP"], "USD/JPY": ["JPY"],
                      "USD/CAD": ["CAD"], "AUD/USD": ["AUD"], "NZD/USD": ["NZD"], "USD/CHF": ["CHF"], "Bitcoin": ["BTC/USDC:USDC"],
                      "Ethereum": ["ETH/USDC:USDC"]}.get(nombre, [base])
            for s in xyz + ["BTC/USDC:USDC", "ETH/USDC:USDC"]:
                if any(k in s.upper() for k in claves):
                    alts.append(("hyperliquid", s))
            if nombre in ("NASDAQ 100", "S&P 500", "Dow Jones (US30)"):
                alts.append(("yahoo", {"NASDAQ 100": "^NDX", "S&P 500": "^GSPC", "Dow Jones (US30)": "^DJI"}[nombre]))
            for src, s in alts[:6]:
                try:
                    d = ult_15m_cx(hl, s) if src == "hyperliquid" else ult_15m_yf(s)
                    v = d[d.index == T]
                    if len(v):
                        dif = v.close.iloc[0] - bot.close.iloc[-2]
                        print(f"   {src:11s} {s:28s} cierre {v.close.iloc[0]:.5g}  dif {dif:+.5g} ({dif / bot.close.iloc[-2] * 100:+.3f}%)",
                              flush=True)
                except Exception as e:  # noqa: BLE001
                    print(f"   {src} {s}: {str(e)[:80]}", flush=True)
        except Exception as ex:  # noqa: BLE001
            print(f"\n▶ {nombre}: {str(ex)[:120]}", flush=True)


if __name__ == "__main__":
    main()


def probar_ajuste():
    import fuente_spot as fs
    print("\n━━━ 📈 AJUSTE FUTUROS → CONTADO ━━━", flush=True)
    for m, (cash, fut) in fs.CONTADO.items():
        off = fs.ajuste(m)
        c, f = ult_15m_yf(cash), ult_15m_yf(fut)
        comun = c.index.intersection(f.index)
        if off is None or not len(comun):
            print(f"  {m}: sin ajuste", flush=True)
            continue
        t = comun[-1]
        print(f"  {m}: ajuste {off:+.2f} · vela {t:%H:%M} UTC: contado {c.close[t]:.2f} · futuros {f.close[t]:.2f} → "
              f"corregido {f.close[t] + off:.2f} (error {f.close[t] + off - c.close[t]:+.2f})", flush=True)


if __name__ == "__main__":
    probar_ajuste()
