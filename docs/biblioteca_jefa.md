# Biblioteca de la jefa

La jefa no "lee" PDFs: aprende de los datos reales de cada mercado. Lo que sí hace es aplicar los MÉTODOS de los mejores
libros y estudios, y cada uno pasa por su examen fuera de muestra antes de tocar dinero.

| Fuente | Idea | Dónde vive en la jefa |
|---|---|---|
| Ernest P. Chan, *Quantitative Trading* | Probar antes de operar; tamaño con Kelly | `examen_piezas`, `kelly_x` (medio Kelly: baja el riesgo si la ventaja es pequeña) |
| Ernest P. Chan, *Algorithmic Trading* | Reversión a la media y momentum; Hurst / razón de varianzas | modo REVERSIÓN, `fisica()` (persistencia) |
| Marcos López de Prado, *Advances in Financial ML* | Triple barrera (TP, SL, tiempo); validación sin fuga con EMBARGO; cuidado con probar muchas ideas | `simular`, embargo de 24 velas en `examen_piezas`, doble validación (pasado y reciente) |
| Guía de iniciación al trading cuantitativo | Hipótesis → prueba → riesgo | todo pasa por el examen; 2 % de riesgo; 3 stops al día |
| Oosterlee, Grzelak, Leitao, *Métodos numéricos en finanzas* | Modelos de precio y simulación | `simular` con spread, resultados en R |
| John Hull, *Options, Futures and Other Derivatives* | Volatilidad implícita y opciones | DVOL y put/call de Deribit en `opciones_btc` |
| Bouchaud, Bonart, Donier, Gould, *Trades, Quotes and Prices* | Microestructura: liquidez, barridos, impacto | barridos de liquidez, `llega_tarde`, spread en el examen |
| Baltussen, Da y otros; Gao, Han, Li, Zhou | Momentum intradía (la mañana predice el cierre) | `examen_intradia` |
| Bandt y Pompe; Kaufman; Lo y MacKinlay | Entropía, eficiencia fractal, persistencia | `fisica()`, `examen_fisica` |
| Rosenberg (Swarm AI); Numin (ICAIF 2024) | Inteligencia de enjambre, voto ponderado | `examen_enjambre` (10 agentes + ritmo horario) |

## Libros de trading 2026 (psicología, riesgo y price action)

| Libro | Lección | En la jefa |
|---|---|---|
| Reminiscences of a Stock Operator (Lefèvre/Livermore) | "El dinero se hace en la espera"; no recuperar pérdidas a la fuerza | `res["calma"]`: sin revancha 16 velas tras un stop (solo donde gana el examen) |
| Trading in the Zone / The Disciplined Trader (Douglas) | Pensar en probabilidades; reglas externas contra el tilt | Examen fuera de muestra, máx. 3 stops al día, sin revancha |
| Market Wizards (Schwager) | Riesgo ≤ 1-2 % y una ventaja definida | Riesgo 2 % por operación, cada pieza con su ventaja medida en R |
| Technical Analysis (Murphy) | Tendencia mayor e intermercado | Tendencias 1H/4H/1D, intermercado VIX/DXY/bonos |
| Reading Price Charts Bar by Bar (Brooks) | 5M filtrado por 60M; breakout pullback | Modo alineado 5M→1H, gatillo de retroceso que reanuda |
| One Good Trade (Bellafiore) | Proceso antes que resultado; revisión honesta | Cada señal explica sus pro/contra; aprende de sus resultados |
| Trade Like a Stock Market Wizard (Minervini) | VCP: el rango se comprime antes de la ruptura | `fisica()["contraccion"]`, solo si el examen la aprueba |
| Trade Your Way to Financial Freedom (Tharp) | Todo en R-múltiplos; tamaño por riesgo | Examen en R/op, medio Kelly, lotes por riesgo |
| Algorithmic Trading (Chan) | Backtest sin sobreajuste; régimen | Validación 60/40 con embargo, régimen tendencia/rango |
| Cuentas de fondeo (prop firms) | Límite de pérdida diaria | `limite_diario`: si hoy pierde el 5 % no abre más |
| Mastering the Trade (Carter) | TTM Squeeze: Bollinger dentro de Keltner | `squeeze_ttm`, `res["squeeze"]` |
| Japanese Candlestick Charting (Nison) / Encyclopedia of Chart Patterns (Bulkowski) | Velas de giro, con su tasa de éxito real | `vela_giro`, `res["velas"]` |
| Stock Trader's Almanac (Hirsch) | Estacionalidad | `res["estacional"]`: días buenos aprendidos del pasado de cada mercado |
| The Best Loser Wins (Hougaard) | Perder poco cuando te equivocas | SL siempre fijo, sin promediar, stop dinámico en examen |
| The Art and Science of Technical Analysis (Grimes) / A Random Walk (Malkiel) | El mercado es casi todo ruido: probar todo | Ninguna pieza se usa sin ganar fuera de muestra |
| The Man Who Solved the Market (Zuckerman, Simons) | Datos y disciplina sobre intuición | Todo el diseño de la jefa |

## Cerebros especialistas por mercado

Cada mercado tiene su cerebro (`ESPECIALISTAS`) con los impulsores que vigilan los especialistas de ese mercado.
Cada impulsor se examina con 2 años de datos diarios (`examen_impulsor`): solo vota si acertó ≥ 55 % la dirección
de los 5 días siguientes; si no, solo informa.

| Cerebro | Impulsores |
|---|---|
| 🥇 Oro | plata, mineras GDX vs oro, relación oro/plata (+ rendimiento real TIPS, dólar, COT) |
| 📈 NASDAQ / S&P / Dow | amplitud RSP vs SPY, crédito HYG, pequeñas IWM, semiconductores / bancos / transportes (+ DIX/GEX, VIX, gigantes) |
| 🇩🇪 DAX | Euro Stoxx 50, futuros del S&P, euro |
| ₿ Bitcoin | Ethereum vs BTC, ETF IBIT, mineras WGMI (+ funding, stablecoins, flujo de órdenes) |
| 💶 EUR/USD | Europa vs EE. UU. (EWG vs SPY), libra, oro (+ bonos 2 años, VIX) |
| 💷 GBP/USD | FTSE 100, euro, oro |
| 💴 USD/JPY | Nikkei 225, bono 10 años EE. UU., S&P futuros |
| 🍁 USD/CAD | petróleo, Canadá vs EE. UU. (EWC vs SPY), dólar (UUP) |
| 🦘 AUD/USD | cobre, BHP, China (FXI) |
| 🥈 Plata | oro, cobre, mineras de plata (SIL) |
| 🛢 Petróleo WTI | Brent, petroleras (XLE), gasolina |

Los impulsores que aciertan al revés (≤ 45 %) también votan, con el signo invertido. Un mercado nuevo solo opera
en 15M si gana su examen o si un filtro aprobado deja un grupo de entradas ganador (`quince_aprobada`); si no, la
jefa lo vigila sin operar.
