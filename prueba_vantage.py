# -*- coding: utf-8 -*-
"""
PRUEBA (solo para mirar): Ballena Dorada en los mercados de Vantage con datos reales en vivo. No envia nada.
Para cada mercado y temporalidad (5M, 15M, 1H) mide las 3 estrategias de la Ballena Dorada con su propio historial,
igual que el bot: rango de la vela madre (n>=20), pivote (n>=15) y giro a favor de la tendencia de 30 dias (n>=15).
Una estrategia queda ACEPTADA si gana en su historial (EV > 0 en R, ya con el spread descontado).
Al final dice que mandaria el bot AHORA mismo en cada mercado (con todos los filtros del bot en vivo).
Valores de $ con 0,01 lotes y spreads: aproximados de una cuenta estandar de Vantage (revisalos en MT5).
"""
import numpy as np

import ballena_dorada as bd

# nombre: (tipo, Yahoo, simbolo exchange, spread en precio, $ por cada 1 de precio con 0,01 lotes)
VANTAGE = {
    # Forex
    "EUR/USD": ("forex", "EURUSD=X", None, 0.00012, 1000), "GBP/USD": ("forex", "GBPUSD=X", None, 0.00015, 1000),
    "USD/JPY": ("forex", "JPY=X", None, 0.015, 6.5), "AUD/USD": ("forex", "AUDUSD=X", None, 0.00014, 1000),
    "USD/CAD": ("forex", "CAD=X", None, 0.00018, 720), "USD/CHF": ("forex", "CHF=X", None, 0.00016, 1250),
    "NZD/USD": ("forex", "NZDUSD=X", None, 0.00018, 1000), "EUR/JPY": ("forex", "EURJPY=X", None, 0.02, 6.5),
    "GBP/JPY": ("forex", "GBPJPY=X", None, 0.03, 6.5), "EUR/GBP": ("forex", "EURGBP=X", None, 0.00015, 1270),
    # Metales y energia
    "Oro (XAU)": ("oro", "GC=F", "PAXG/USDT", 0.30, 1.0), "Plata (XAG)": ("oro", "SI=F", None, 0.025, 50),
    "Platino (XPT)": ("oro", "PL=F", None, 1.5, 1.0), "Cobre": ("oro", "HG=F", None, 0.004, 100),
    "Petróleo WTI": ("oro", "CL=F", None, 0.03, 10), "Petróleo Brent": ("oro", "BZ=F", None, 0.03, 10),
    "Gas natural": ("oro", "NG=F", None, 0.005, 100),
    # Indices
    "NASDAQ 100 (NAS100)": ("indice", "NQ=F", None, 1.35, 0.01), "Dow Jones (US30)": ("indice", "YM=F", None, 2.0, 0.01),
    "S&P 500 (SP500)": ("indice", "ES=F", None, 0.5, 0.01), "DAX (GER40)": ("indice", "^GDAXI", None, 1.2, 0.011),
    "FTSE (UK100)": ("indice", "^FTSE", None, 1.0, 0.013), "Nikkei (JP225)": ("indice", "^N225", None, 8.0, 0.0065),
    "CAC (FRA40)": ("indice", "^FCHI", None, 1.0, 0.011), "Euro Stoxx (EU50)": ("indice", "^STOXX50E", None, 1.5, 0.011),
    "Hang Seng (HK50)": ("indice", "^HSI", None, 8.0, 0.0013), "ASX (AUS200)": ("indice", "^AXJO", None, 1.0, 0.0065),
    # Cripto
    "Bitcoin (BTC)": ("cripto", "BTC-USD", "BTC/USDT", 20.0, 0.01), "Ethereum (ETH)": ("cripto", "ETH-USD", "ETH/USDT", 2.0, 0.01),
    "Solana (SOL)": ("cripto", "SOL-USD", "SOL/USDT", 0.3, 0.01), "XRP": ("cripto", "XRP-USD", "XRP/USDT", 0.003, 0.01),
    "Litecoin (LTC)": ("cripto", "LTC-USD", "LTC/USDT", 0.3, 0.01), "Cardano (ADA)": ("cripto", "ADA-USD", "ADA/USDT", 0.002, 0.01),
    "Dogecoin (DOGE)": ("cripto", "DOGE-USD", "DOGE/USDT", 0.0005, 0.01), "BNB": ("cripto", "BNB-USD", "BNB/USDT", 1.0, 0.01),
    "Bitcoin Cash (BCH)": ("cripto", "BCH-USD", "BCH/USDT", 1.0, 0.01), "Chainlink (LINK)": ("cripto", "LINK-USD", "LINK/USDT", 0.05, 0.01),
    # Acciones (CFD)
    "Apple": ("indice", "AAPL", None, 0.05, 0.01), "Tesla": ("indice", "TSLA", None, 0.15, 0.01),
    "NVIDIA": ("indice", "NVDA", None, 0.08, 0.01), "Amazon": ("indice", "AMZN", None, 0.08, 0.01),
    "Microsoft": ("indice", "MSFT", None, 0.1, 0.01), "Meta": ("indice", "META", None, 0.2, 0.01),
    "Google": ("indice", "GOOGL", None, 0.08, 0.01),
}
MIN_N = {"rango": 20, "pivote": 15, "giro": 15}


def medir(nombre, tf, df, sp):
    """[(estrategia, n, % llega, EV)] con el historial completo de esa temporalidad."""
    out = []
    sen = bd.rango_madre(df)
    for d, txt in ((1, "rango ▲"), (-1, "rango ▼"), (2, "madre al revés ▲"), (-2, "madre al revés ▼")):
        m = bd.historial_rango(df, sen, d, None, sp, len(df))
        out.append(("rango", txt, m["n"], m["llega"], m["ev"]))
    sp_, P = bd.senales_pivote(df, tf)
    for d, txt in ((1, "pivote ▲"), (-1, "pivote ▼")):
        m = bd.historial_pivote(df, sp_, P, d, sp, len(df))
        out.append(("pivote", txt, m["n"], m["llega"], m["ev"]))
    d = bd.momentum_dir(df, bd.CONFIG["giros"]["momentum"])
    if d:
        m = bd.medicion_giro(df, bd.casos_giro(df, d), d, bd.CONFIG["giros"]["rr"], sp, len(df))
        out.append(("giro", f"giro {'▲ (tendencia sube)' if d > 0 else '▼ (tendencia baja)'}", m["n"], m["gana"], m["ev"]))
    return out


def main():
    bd.CONFIG["reglas_mercado"] = {}           # sin reglas especiales: todos los mercados con las mismas reglas
    resumen = []
    for nombre, (tipo, yf_t, ex, sp, valor) in VANTAGE.items():
        bd.MERCADOS[nombre] = {"tipo": tipo, "yf": yf_t, "spread": sp, **({"ccxt": ex} if ex else {})}
        bd.CONFIG["valor_001"][nombre] = valor
        print(f"\n━━━ {nombre} ━━━", flush=True)
        aceptadas = []
        for tf in ("5m", "15m", "1h"):
            try:
                df = bd.solo_cerradas(bd.historial(nombre, tf), tf)
                if df is None or len(df) < 300:
                    print(f"  {tf:<4} sin datos suficientes", flush=True)
                    continue
                sl_usd = float(np.nanmedian(bd.atr(df).to_numpy()[-500:])) * valor
                va = bd.analisis_vantage(df)
                print(f"  {tf:<4} {len(df)} velas · precio {bd.fmt(df['close'].iloc[-1])} · voto 4H "
                      f"{ {1: 'COMPRAR', -1: 'VENDER', 0: 'neutral'}[va['dir']] } · 1 ATR ≈ ${sl_usd:.2f} con 0,01", flush=True)
                for est, txt, n, pct, ev in medir(nombre, tf, df, sp):
                    ok = n >= MIN_N[est] and ev > 0
                    if ok:
                        aceptadas.append(f"{txt} {tf}")
                    print(f"      {'✅' if ok else '⛔'} {txt:<26} casos {n:>4} · llegó {pct:>3.0f}% · EV {ev:+.2f}R"
                          + ("" if n >= MIN_N[est] else " (pocos casos)"), flush=True)
            except Exception as e:
                print(f"  {tf:<4} ERROR {type(e).__name__}: {e}", flush=True)
        try:
            senales, _ = bd.analizar_todas(nombre)
            ahora = [f"{'COMPRA' if s['dir'] > 0 else 'VENTA'} {s.get('estrategia')} {s.get('tf', '')}" for s in senales]
        except Exception as e:
            ahora = [f"error {e}"]
        abierto = bd.mercado_abierto(tipo)
        print(f"  👉 AHORA: {'mercado cerrado' if not abierto else (' | '.join(ahora) or 'sin señal en esta vela')}", flush=True)
        resumen.append((nombre, aceptadas))
    print("\n\n══════ RESUMEN: qué acepta la Ballena Dorada (gana en su propio historial) ══════")
    for nombre, ac in sorted(resumen, key=lambda x: -len(x[1])):
        print(f"{'✅' if len(ac) >= 3 else '🟡' if ac else '⛔'} {nombre:<22} {len(ac):>2} aceptadas: {', '.join(ac) or '-'}")


if __name__ == "__main__":
    main()
